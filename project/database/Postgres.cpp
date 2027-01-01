/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "DatabaseEngine.h"
#include "Errors.h"
#include "Log.h"
#include "PreparedStatement.h"
#include "QueryResult.h"
#include "StringFormat.h"
#include <chrono>
#include <cstdlib>
#include <libpq-fe.h>
#include <memory>
#include <thread>
#include <type_traits>
#include <utility>

namespace
{
    using Result = std::unique_ptr<PGresult, decltype(&PQclear)>;
    using Connection = std::unique_ptr<PGconn, decltype(&PQfinish)>;

    std::string BindMarkers(std::string_view sql)
    {
        std::string result;
        unsigned index = 0;
        for (char c : sql)
        {
            if (c == '?')
                result += "$" + std::to_string(++index);
            else
                result += c;
        }

        return result;
    }

    DatabaseFieldTypes FieldType(Oid oid)
    {
        using Type = DatabaseFieldTypes;
        switch (oid)
        {
            case 16: return Type::Int8;
            case 17: return Type::Binary;
            case 20: return Type::Int64;
            case 21: return Type::Int16;
            case 23: return Type::Int32;
            case 700: return Type::Float;
            case 701: return Type::Double;
            case 1700: return Type::Decimal;
            case 1114:
            case 1184: return Type::Date;
            default: return Type::Null;
        }
    }

    BufferedRows Buffer(PGresult* result)
    {
        BufferedRows rows;
        int const count = PQnfields(result);
        for (int i = 0; i < count; ++i)
        {
            QueryResultFieldMetadata field;
            field.Name = field.Alias = PQfname(result, i);
            field.Index = i;
            field.Type = FieldType(PQftype(result, i));
            field.TypeName = std::to_string(PQftype(result, i));
            rows.Columns.push_back(std::move(field));
        }

        rows.Values.reserve(std::size_t(count) * PQntuples(result));
        for (int row = 0; row < PQntuples(result); ++row)
        {
            for (int i = 0; i < count; ++i)
            {
                if (PQgetisnull(result, row, i))
                {
                    rows.Values.emplace_back();
                    continue;
                }

                char const* value = PQgetvalue(result, row, i);
                if (PQftype(result, i) == 17)
                {
                    std::size_t length = 0;
                    std::unique_ptr<unsigned char, decltype(&PQfreemem)> bytes(
                        PQunescapeBytea(reinterpret_cast<unsigned char const*>(value), &length), PQfreemem);
                    if (!bytes)
                        throw std::bad_alloc();

                    rows.Values.emplace_back(std::in_place, reinterpret_cast<char const*>(bytes.get()), length);
                }
                else if (PQftype(result, i) == 16)
                    rows.Values.emplace_back(*value == 't' ? "1" : "0");
                else
                    rows.Values.emplace_back(std::in_place, value, PQgetlength(result, row, i));
            }
        }

        return rows;
    }

    class Postgres final : public DatabaseEngine
    {
    public:
        explicit Postgres(MySQLConnectionInfo const& info) : _info(info) { }

        uint32 Open() override
        {
            // Do not allow libpq to use a service, a remote host or a connection URI.
            if (!_info.host.starts_with('/') || _info.host.find(',') != std::string::npos ||
                std::getenv("PGHOSTADDR") || std::getenv("PGSERVICE") || !_info.password.empty())
            {
                LOG_ERROR("sql.driver", "LoginDatabaseInfo requires a local PostgreSQL socket and peer authentication");
                return UnknownError();
            }

            char const* keys[] = { "host", "port", "user", "dbname", "application_name", "connect_timeout", nullptr };
            char const* values[] = { _info.host.c_str(), _info.port_or_socket.c_str(), _info.user.c_str(),
                _info.database.c_str(), "wow_auth", "5", nullptr };
            _conn.reset(PQconnectdbParams(keys, values, 0));
            if (!Compatible() || !Initialize())
                return UnknownError();

            LOG_INFO("sql.driver", "Opened local PostgreSQL auth database {}", _info.database);
            return 0;
        }

        bool Compatible() const override { return _conn && PQstatus(_conn.get()) == CONNECTION_OK; }

        std::optional<uint32> Prepare(uint32 id, std::string_view sql, StatementResult policy) override
        {
            if (id >= _sql.size())
                _sql.resize(id + 1);

            _results.resize(_sql.size());
            _results[id] = policy;
            _sql[id] = BindMarkers(sql);
            if (!Register(id))
                return std::nullopt;

            Result description(PQdescribePrepared(_conn.get(), std::to_string(id).c_str()), PQclear);
            if (!Check(description.get()))
                return std::nullopt;

            return PQnparams(description.get());
        }

        bool Execute(std::string_view sql) override { return bool(Run(sql)); }
        bool Execute(PreparedStatementBase* stmt) override
        {
            auto result = Run(stmt);
            if (!result)
                return false;
            if (_results.at(stmt->GetIndex()) == StatementResult::RequireOneRow && (!_transaction || PQntuples(result.get()) != 1))
            {
                _error = UnknownError();
                return false;
            }
            return true;
        }

        ResultSet* Query(std::string_view sql) override
        {
            auto result = Run(sql);
            return result && PQntuples(result.get()) ? new ResultSet(Buffer(result.get())) : nullptr;
        }

        PreparedResultSet* Query(PreparedStatementBase* stmt) override
        {
            auto result = Run(stmt);
            return result && PQntuples(result.get()) ? new PreparedResultSet(Buffer(result.get())) : nullptr;
        }

        int ExecuteTransaction(std::vector<SQLElementData> const& queries) override
        {
            if (queries.empty())
                return -1;

            // A disconnected session cannot commit its unfinished transaction.
            // Start from BEGIN on the replacement session, never from the failed item.
            constexpr unsigned MaxAttempts = 3;
            for (unsigned attempt = 1; attempt <= MaxAttempts; ++attempt)
            {
                _transaction = true;
                _lostBeforeCommit = false;
                bool success = Execute("BEGIN");
                if (success)
                {
                    for (auto const& item : queries)
                    {
                        success = std::visit([this](auto const& query) { return Execute(query); }, item.element);
                        if (!success)
                            break;
                    }
                }

                if (success)
                    success = bool(Run("COMMIT", Operation::Commit));

                if (!success && !_lostBeforeCommit && PQtransactionStatus(_conn.get()) != PQTRANS_IDLE)
                {
                    auto const error = _error;
                    Execute("ROLLBACK");
                    _error = error;
                    // The original statement failed for a known SQL reason.
                    _lostBeforeCommit = false;
                }

                _transaction = false;
                if (!_lostBeforeCommit)
                    return success ? 0 : _error;

                LOG_WARN("sql.sql", "PostgreSQL transaction lost before COMMIT on attempt {}/{}.", attempt, MaxAttempts);
            }

            LOG_ERROR("sql.sql", "PostgreSQL transaction failed after {} attempts. {} statements not committed.",
                MaxAttempts, queries.size());
            return _error;
        }

        std::size_t EscapeString(char* to, char const* from, std::size_t length) override
        {
            int error = 0;
            auto size = PQescapeStringConn(_conn.get(), to, from, length, &error);
            if (error)
            {
                LOG_ERROR("sql.driver", "PostgreSQL could not escape invalid input");
                *to = 0;
                return 0;
            }

            return size;
        }

        void Ping() override { Run("SELECT 1", Operation::Read); }
        uint32 GetLastError() override { return _error; }

    private:
        bool Check(PGresult* result)
        {
            auto status = PQresultStatus(result);
            if (status == PGRES_COMMAND_OK || status == PGRES_TUPLES_OK)
            {
                _error = 0;
                return true;
            }

            auto state = PQresultErrorField(result, PG_DIAG_SQLSTATE);
            _error = state && std::string_view(state) == "40P01" ? 1213 : UnknownError();
            // Error detail may contain passwords, session keys or account rows.
            LOG_ERROR("sql.driver", "PostgreSQL statement failed, SQLSTATE {}", state ? state : "connection lost");
            return false;
        }

        bool Register(uint32 id)
        {
            Result result(PQprepare(_conn.get(), std::to_string(id).c_str(), _sql[id].c_str(), 0, nullptr), PQclear);
            return Check(result.get());
        }

        bool Initialize()
        {
            Result result(PQexec(_conn.get(), "SET search_path TO wow_auth, pg_catalog; "
                "SET standard_conforming_strings = on; SET client_encoding TO 'UTF8'"), PQclear);
            if (!Check(result.get()))
                return false;

            for (uint32 id = 0; id < _sql.size(); ++id)
                if (!_sql[id].empty() && !Register(id))
                    return false;

            return true;
        }

        enum class Operation { Read, Write, Commit };

        void Reconnect()
        {
            using namespace std::chrono_literals;
            constexpr unsigned MaxAttempts = 5;
            for (unsigned attempt = 1; attempt <= MaxAttempts; ++attempt)
            {
                LOG_INFO("sql.sql", "Reconnecting to PostgreSQL, attempt {}/{}.", attempt, MaxAttempts);
                PQreset(_conn.get());
                if (Compatible() && Initialize())
                {
                    LOG_INFO("sql.sql", "Reconnected to PostgreSQL and restored prepared statements.");
                    return;
                }

                LOG_ERROR("sql.sql", "PostgreSQL reconnect attempt {}/{} failed.", attempt, MaxAttempts);
                if (attempt < MaxAttempts)
                    std::this_thread::sleep_for(3s);
            }

            LOG_FATAL("sql.sql", "Failed to reconnect to PostgreSQL, terminating the server to prevent data loss!");
            std::this_thread::sleep_for(10s);
            ABORT("Failed to reconnect to PostgreSQL after {} attempts", MaxAttempts);
        }

        bool ConnectionLost(PGresult* result) const
        {
            if (!Compatible() || PQtransactionStatus(_conn.get()) == PQTRANS_UNKNOWN)
                return true;

            auto const code = PQresultErrorField(result, PG_DIAG_SQLSTATE);
            std::string_view state = code ? code : "";
            return state.starts_with("08") || state == "57P01" || state == "57P02" || state == "57P03";
        }

        template<typename Send>
        Result Dispatch(Operation operation, Send send)
        {
            // Drain an idle backend's shutdown notice and check for EOF before sending.
            // A new session has no open transaction, so its caller must restart at BEGIN.
            if (!Compatible() || !PQconsumeInput(_conn.get()) || PQisBusy(_conn.get()) ||
                !PQconsumeInput(_conn.get()) || !Compatible())
            {
                LOG_ERROR("sql.sql", "PostgreSQL connection lost before sending a statement.");
                Reconnect();
                if (_transaction)
                {
                    _lostBeforeCommit = true;
                    _error = UnknownError();
                    return Result(nullptr, PQclear);
                }
            }

            for (unsigned attempt = 1; ; ++attempt)
            {
                Result result(send(), PQclear);
                if (Check(result.get()))
                    return result;

                if (!ConnectionLost(result.get()))
                    return Result(nullptr, PQclear);

                if (operation == Operation::Commit)
                    LOG_ERROR("sql.sql", "PostgreSQL COMMIT outcome unknown. Transaction will not be replayed.");
                else if (_transaction)
                    _lostBeforeCommit = true;
                else if (operation == Operation::Write)
                    LOG_ERROR("sql.sql", "PostgreSQL write outcome unknown. Statement will not be replayed.");

                Reconnect();
                _error = UnknownError();
                if (_transaction || operation != Operation::Read || attempt >= 2)
                    return Result(nullptr, PQclear);
            }
        }

        Result Run(std::string_view sql, Operation operation = Operation::Write)
        {
            return Dispatch(operation, [&] { return PQexec(_conn.get(), std::string(sql).c_str()); });
        }

        Result Run(PreparedStatementBase* stmt)
        {
            auto const& params = stmt->GetParameters();
            std::vector<std::string> text(params.size());
            std::vector<char const*> values(params.size());
            std::vector<int> lengths(params.size()), formats(params.size());
            for (std::size_t i = 0; i < params.size(); ++i)
            {
                std::visit([&](auto const& value)
                {
                    using T = std::decay_t<decltype(value)>;
                    if constexpr (std::is_same_v<T, Binary>)
                    {
                        formats[i] = 1;
                        lengths[i] = value.size();
                        values[i] = value.empty() ? "" : reinterpret_cast<char const*>(value.data());
                    }
                    else if constexpr (std::is_same_v<T, std::string>)
                        values[i] = value.c_str();
                    else if constexpr (!std::is_same_v<T, std::nullptr_t>)
                    {
                        if constexpr (std::is_same_v<T, bool>)
                            text[i] = value ? "1" : "0";
                        else
                            text[i] = Acore::StringFormat("{}", value);

                        values[i] = text[i].c_str();
                    }
                }, params[i].data);
            }

            // AsyncQuery also carries login proof writes for their completion callbacks.
            auto operation = _sql.at(stmt->GetIndex()).starts_with("SELECT ") ? Operation::Read : Operation::Write;
            return Dispatch(operation, [&]
            {
                return PQexecPrepared(_conn.get(), std::to_string(stmt->GetIndex()).c_str(), params.size(),
                    values.data(), lengths.data(), formats.data(), 0);
            });
        }

        MySQLConnectionInfo const& _info;
        Connection _conn{nullptr, PQfinish};
        std::vector<std::string> _sql;
        std::vector<StatementResult> _results;
        uint32 _error = 0;
        bool _transaction = false;
        bool _lostBeforeCommit = false;
    };
}

std::unique_ptr<DatabaseEngine> MakePostgres(MySQLConnectionInfo const& info)
{
    return std::make_unique<Postgres>(info);
}
