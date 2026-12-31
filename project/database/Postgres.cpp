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
#include "Log.h"
#include "PreparedStatement.h"
#include "QueryResult.h"
#include "StringFormat.h"
#include <cstdlib>
#include <libpq-fe.h>
#include <memory>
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

        std::optional<uint32> Prepare(uint32 id, std::string_view sql) override
        {
            if (id >= _sql.size())
                _sql.resize(id + 1);

            _sql[id] = BindMarkers(sql);
            if (!Register(id))
                return std::nullopt;

            Result description(PQdescribePrepared(_conn.get(), std::to_string(id).c_str()), PQclear);
            if (!Check(description.get()))
                return std::nullopt;

            return PQnparams(description.get());
        }

        bool Execute(std::string_view sql) override { return bool(Run(sql)); }
        bool Execute(PreparedStatementBase* stmt) override { return bool(Run(stmt)); }

        ResultSet* Query(std::string_view sql) override
        {
            auto result = Run(sql);
            return result && PQntuples(result.get()) ? new ResultSet(Buffer(result.get())) : nullptr;
        }

        PreparedResultSet* Query(PreparedStatementBase* stmt) override
        {
            auto result = Read(stmt);
            return result && PQntuples(result.get()) ? new PreparedResultSet(Buffer(result.get())) : nullptr;
        }

        int ExecuteTransaction(std::vector<SQLElementData> const& queries) override
        {
            if (queries.empty())
                return -1;

            if (!Execute("BEGIN"))
                return _error;

            _transaction = true;
            for (auto const& item : queries)
            {
                if (!std::visit([this](auto const& query) { return Execute(query); }, item.element))
                {
                    auto const error = _error;
                    if (Compatible())
                        Execute("ROLLBACK");

                    _transaction = false;
                    _error = error;
                    return error;
                }
            }

            // Loss of the commit reply is ambiguous. Never replay this transaction.
            bool committed = Execute("COMMIT");
            _transaction = false;
            return committed ? 0 : _error;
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

        void Ping() override { Execute("SELECT 1"); }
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

        bool Ready()
        {
            if (Compatible() && !_reset && PQconsumeInput(_conn.get()) && !PQisBusy(_conn.get()) && Compatible())
                return true;

            _error = UnknownError();
            if (_transaction)
                return false;

            PQreset(_conn.get());
            _reset = !Compatible() || !Initialize();
            if (!_reset)
                LOG_INFO("sql.driver", "Reconnected to local PostgreSQL and restored prepared statements");

            return !_reset;
        }

        // AsyncQuery also carries LOGIN_UPD_LOGONPROOF for its callback.
        // Only replay known catalogue reads after an ambiguous socket failure.
        Result Read(PreparedStatementBase* stmt)
        {
            auto result = Run(stmt);
            if (!result && !_transaction && _reset && _sql.at(stmt->GetIndex()).starts_with("SELECT "))
                return Run(stmt);

            return result;
        }

        Result Checked(PGresult* raw)
        {
            Result result(raw, PQclear);
            if (!Check(raw))
            {
                if (!Compatible() || PQtransactionStatus(_conn.get()) == PQTRANS_UNKNOWN)
                    _reset = true;

                result.reset();
            }

            return result;
        }

        Result Run(std::string_view sql)
        {
            if (!Ready())
                return Result(nullptr, PQclear);

            return Checked(PQexec(_conn.get(), std::string(sql).c_str()));
        }

        Result Run(PreparedStatementBase* stmt)
        {
            if (!Ready())
                return Result(nullptr, PQclear);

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

            return Checked(PQexecPrepared(_conn.get(), std::to_string(stmt->GetIndex()).c_str(), params.size(),
                values.data(), lengths.data(), formats.data(), 0));
        }

        MySQLConnectionInfo const& _info;
        Connection _conn{nullptr, PQfinish};
        std::vector<std::string> _sql;
        uint32 _error = 0;
        bool _transaction = false;
        bool _reset = false;
    };
}

std::unique_ptr<DatabaseEngine> MakePostgres(MySQLConnectionInfo const& info)
{
    return std::make_unique<Postgres>(info);
}
