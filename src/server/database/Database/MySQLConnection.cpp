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

#include "MySQLConnection.h"
#include "../../../../project/database/Timing.h"
#include "DatabaseEngine.h"
#include "DatabaseWorker.h"
#include "Log.h"
#include "PreparedStatement.h"
#include "Tokenize.h"
#include "Transaction.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>

#ifdef WITH_POSTGRES
std::unique_ptr<DatabaseEngine> MakePostgres(MySQLConnectionInfo const& info);
#endif

MySQLConnectionInfo::MySQLConnectionInfo(std::string_view infoString)
{
    std::vector<std::string_view> tokens = Acore::Tokenize(infoString, ';', true);

    if (tokens.size() != 5 && tokens.size() != 6)
        return;

    host.assign(tokens.at(0));
    port_or_socket.assign(tokens.at(1));
    user.assign(tokens.at(2));
    password.assign(tokens.at(3));
    database.assign(tokens.at(4));

    if (tokens.size() == 6)
        ssl.assign(tokens.at(5));
}

MySQLConnection::MySQLConnection(MySQLConnectionInfo& info) : MySQLConnection(nullptr, info) { }

MySQLConnection::MySQLConnection(ProducerConsumerQueue<SQLOperation*>* queue, MySQLConnectionInfo& info) :
    m_queue(queue), m_connectionInfo(info), m_connectionFlags(queue ? CONNECTION_ASYNC : CONNECTION_SYNCH)
{
    if (queue)
        m_worker = std::make_unique<DatabaseWorker>(queue, this);
}

MySQLConnection::~MySQLConnection()
{
    Close();
}

void MySQLConnection::Close()
{
    m_worker.reset();
    m_stmts.clear();
    _engine.reset();
}

bool DatabaseEngine::Validate(std::string const& database, std::string const& engine)
{
    if (engine == "mysql")
        return true;

#ifdef WITH_POSTGRES
    if (engine == "postgres" && database == "Login")
        return true;
#endif

    LOG_ERROR("sql.driver", "Unsupported {}Database.Engine '{}'. Use mysql or enable local postgres for Login.", database, engine);
    return false;
}

std::string_view MySQLConnection::EngineName() const
{
    return m_connectionInfo.engine;
}

uint32 MySQLConnection::Open()
{
    if (EngineName() == "mysql")
        _engine = MakeMySQL(*this, m_connectionInfo, m_connectionFlags);

#ifdef WITH_POSTGRES
    else if (EngineName() == "postgres")
        _engine = MakePostgres(m_connectionInfo);
#endif

    if (!_engine)
        return DatabaseEngine::UnknownError();

    return _engine->Open();
}

bool MySQLConnection::PrepareStatements()
{
    m_prepareError = false;
    DoPrepareStatements();
    return !m_prepareError;
}

void MySQLConnection::PrepareStatement(uint32 index, std::string_view sql, ConnectionFlags flags, StatementResult result)
{
    ASSERT(index < m_stmts.size());
    if (!(m_connectionFlags & flags))
        return;

    m_stmts[index] = _engine->Prepare(index, sql, result);
    if (!m_stmts[index])
        m_prepareError = true;
}

namespace
{
    // Local profiling only. Never record SQL, arguments, connection data or results.
    template<typename Call>
    auto Measure(MySQLConnectionInfo const& info, ConnectionFlags flags, int id, Call call)
    {
        using namespace DatabaseTiming;
        if (!Enabled && !Auth)
            return call();

        bool const sync = flags == CONNECTION_SYNCH;
        auto const start = Clock::now();
        auto value = call();
        auto const elapsed = Elapsed(start);
        auto const timestamp = Timestamp();
        if (Enabled)
        {
            Trace(elapsed, "DB_CALL %lld %s %s %d %lld %lld %lld\n", timestamp, Pool(info.database),
                sync ? "sync" : "async", id, elapsed, sync ? Acquisition : 0LL, Update);
            Acquisition = 0;
        }

        if (Auth && info.database == Auth)
            Trace(elapsed, "AUTH_TIME %lld %s %d %lld\n", timestamp / 1000, sync ? "sync" : "async", id, elapsed);

        return value;
    }
}

bool MySQLConnection::Execute(std::string_view sql)
{
    return Measure(m_connectionInfo, m_connectionFlags, -1, [&] { return _engine->Execute(sql); });
}

bool MySQLConnection::Execute(PreparedStatementBase* stmt)
{
    return Measure(m_connectionInfo, m_connectionFlags, stmt->GetIndex(), [&] { return _engine->Execute(stmt); });
}

ResultSet* MySQLConnection::Query(std::string_view sql)
{
    return Measure(m_connectionInfo, m_connectionFlags, -1, [&] { return _engine->Query(sql); });
}

PreparedResultSet* MySQLConnection::Query(PreparedStatementBase* stmt)
{
    return Measure(m_connectionInfo, m_connectionFlags, stmt->GetIndex(), [&] { return _engine->Query(stmt); });
}

uint32 MySQLConnection::GetLastError() { return _engine->GetLastError(); }
void MySQLConnection::Ping() { _engine->Ping(); }

int MySQLConnection::ExecuteTransaction(std::shared_ptr<TransactionBase> transaction)
{
    return Measure(m_connectionInfo, m_connectionFlags, -2, [&] { return _engine->ExecuteTransaction(transaction->m_queries); });
}

std::size_t MySQLConnection::EscapeString(char* to, char const* from, std::size_t length)
{
    return _engine->EscapeString(to, from, length);
}

bool PingOperation::Execute()
{
    m_conn->Ping();
    return true;
}

bool MySQLConnection::LockIfReady()
{
    return m_Mutex.try_lock();
}

void MySQLConnection::Unlock()
{
    m_Mutex.unlock();
}
