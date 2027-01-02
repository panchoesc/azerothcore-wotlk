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
#include "MySQLHacks.h"
#include "MySQLPreparedStatement.h"
#include "PreparedStatement.h"
#include "QueryResult.h"
#include "SQLOperation.h"
#include "StringConvert.h"
#include "Timer.h"
#include "Transaction.h"
#include <errmsg.h>
#include <mysql.h>
#include <mysqld_error.h>
#include <sstream>
#include <utility>
#ifdef _WIN32
#include <winsock2.h>
#else
#include <poll.h>
#endif

void DatabaseEngine::CheckClient()
{
    WPFatal(mysql_thread_safe(), "Used MySQL library isn't thread-safe.");

    bool isSupportClientDB = mysql_get_client_version() >= 80000u;
    bool isSameClientDB = mysql_get_client_version() == MYSQL_VERSION_ID;

    WPFatal(isSupportClientDB, "AzerothCore does not support MySQL versions below 8.0\n\nFound version: {} / {}. Server compiled with: {}.\nSearch the wiki for ACE00043 in Common Errors (https://www.azerothcore.org/wiki/common-errors#ace00043).",
        mysql_get_client_info(), mysql_get_client_version(), MYSQL_VERSION_ID);
    WPFatal(isSameClientDB, "Used MySQL library version ({} id {}) does not match the version id used to compile AzerothCore (id {}).\nSearch the wiki for ACE00046 in Common Errors (https://www.azerothcore.org/wiki/common-errors#ace00046).",
        mysql_get_client_info(), mysql_get_client_version(), MYSQL_VERSION_ID);
}

uint32 DatabaseEngine::UnknownError() { return CR_UNKNOWN_ERROR; }
bool DatabaseEngine::MissingDatabase(uint32 error) { return error == ER_BAD_DB_ERROR; }
bool DatabaseEngine::ConnectionFailed(uint32 error) { return error == CR_CONNECTION_ERROR; }
bool DatabaseEngine::Deadlock(int error) { return error == ER_LOCK_DEADLOCK; }

/**
* @brief Returns true if the version string given is incompatible
*
* Intended to be used with mysql_get_server_info()'s output as the source
*
* DatabaseIncompatibleVersion("8.0.35") => false
* DatabaseIncompatibleVersion("5.6.6") => true
*
* Adapted from stackoverflow response
* https://stackoverflow.com/a/2941508
*
* @param mysqlVersion The output from GetServerInfo()/mysql_get_server_info()
* @return Returns true if the Server version is incompatible
*/
bool DatabaseIncompatibleVersion(std::string const mysqlVersion)
{
    // anon func to turn a version string into an array of uint8
    // "1.2.3" => [1, 2, 3]
    auto parse = [](std::string const& input)
    {
        std::vector<uint8> result;
        std::istringstream parser(input);
        result.push_back(parser.get());
        for (int i = 1; i < 3; i++)
        {
            // Skip period
            parser.get();
            // Append int from parser to output
            result.push_back(parser.get());
        }
        return result;
    };

    // default to values for MySQL
    uint8 offset = 0;
    std::string minVersion = "8.0.0";

    auto parsedMySQLVersion = parse(mysqlVersion.substr(offset));
    auto parsedMinVersion = parse(minVersion);

    return std::lexicographical_compare(parsedMySQLVersion.begin(), parsedMySQLVersion.end(),
                                        parsedMinVersion.begin(), parsedMinVersion.end());
}

class MySQLEngine final : public DatabaseEngine
{
public:
    MySQLEngine(MySQLConnection& owner, MySQLConnectionInfo const& info, ConnectionFlags flags) :
        _owner(owner), m_connectionInfo(info), m_connectionFlags(flags) { }
    ~MySQLEngine() override
    {
        m_stmts.clear();
        if (m_Mysql)
            mysql_close(m_Mysql);
    }

    uint32 Open() override;
    bool Compatible() const override
    {
        if (!DatabaseIncompatibleVersion(mysql_get_server_info(m_Mysql)))
            return true;

        LOG_ERROR("sql.driver", "AzerothCore needs MySQL 8.0 or newer. Found {}. Compiled with {}.",
            mysql_get_server_info(m_Mysql), MYSQL_VERSION_ID);
        return false;
    }

    std::optional<uint32> Prepare(uint32 index, std::string_view sql, StatementResult result) override;
    bool Execute(std::string_view sql) override;
    bool Execute(PreparedStatementBase* stmt) override;
    ResultSet* Query(std::string_view sql) override;
    PreparedResultSet* Query(PreparedStatementBase* stmt) override;
    int ExecuteTransaction(std::vector<SQLElementData> const& queries) override;
    std::size_t EscapeString(char* to, char const* from, std::size_t length) override;
    void Ping() override;
    uint32 GetLastError() override;

private:
    bool _Query(std::string_view sql, MySQLResult**, MySQLField**, uint64*, uint32*);
    bool _Query(PreparedStatementBase* stmt, MySQLPreparedStatement**, MySQLResult**, uint64*, uint32*);
    bool BeginTransaction();
    void RollbackTransaction();
    bool CommitTransaction();
    int ExecuteTransactionAttempt(std::vector<SQLElementData> const& queries, bool& lostBeforeCommit);
    int AbortTransaction(std::size_t queryCount, bool& lostBeforeCommit);
    MySQLPreparedStatement* GetPreparedStatement(uint32 index);
    bool EnsureConnected();
    bool _HandleMySQLErrno(uint32 errNo, char const* err = "", uint8 attempts = 5);

    MySQLConnection& _owner;
    MySQLConnectionInfo const& m_connectionInfo;
    ConnectionFlags m_connectionFlags;
    std::vector<std::unique_ptr<MySQLPreparedStatement>> m_stmts;
    std::vector<bool> m_requiredRows;
    MySQLHandle* m_Mysql = nullptr;
    bool m_reconnecting = false;
    bool m_inTransaction = false;
    uint32 m_lostTransactionError = 0;
};

std::unique_ptr<DatabaseEngine> MakeMySQL(MySQLConnection& owner, MySQLConnectionInfo const& info, ConnectionFlags flags)
{
    return std::make_unique<MySQLEngine>(owner, info, flags);
}

uint32 MySQLEngine::Open()
{
    MYSQL* mysqlInit = mysql_init(nullptr);
    if (!mysqlInit)
    {
        LOG_ERROR("sql.driver", "Could not initialize Mysql connection to database `{}`", m_connectionInfo.database);
        return CR_UNKNOWN_ERROR;
    }

    uint32 port;
    char const* unix_socket;
    char const* host = m_connectionInfo.host.c_str();

    mysql_options(mysqlInit, MYSQL_SET_CHARSET_NAME, "utf8");

#ifdef _WIN32
    if (m_connectionInfo.host == ".")                                           // named pipe use option (Windows)
    {
        unsigned int opt = MYSQL_PROTOCOL_PIPE;
        mysql_options(mysqlInit, MYSQL_OPT_PROTOCOL, (char const*)&opt);
        port = 0;
        unix_socket = 0;
    }
    else                                                    // generic case
    {
        port = *Acore::StringTo<uint32>(m_connectionInfo.port_or_socket);
        unix_socket = 0;
    }
#else
    if (m_connectionInfo.host == ".")                                           // socket use option (Unix/Linux)
    {
        unsigned int opt = MYSQL_PROTOCOL_SOCKET;
        mysql_options(mysqlInit, MYSQL_OPT_PROTOCOL, (char const*)&opt);
        host = "localhost";
        port = 0;
        unix_socket = m_connectionInfo.port_or_socket.c_str();
    }
    else                                                    // generic case
    {
        port = *Acore::StringTo<uint32>(m_connectionInfo.port_or_socket);
        unix_socket = nullptr;
    }
#endif

    if (m_connectionInfo.ssl != "")
    {
        mysql_ssl_mode opt_use_ssl = SSL_MODE_DISABLED;
        if (m_connectionInfo.ssl == "ssl")
        {
            opt_use_ssl = SSL_MODE_REQUIRED;
        }

        mysql_options(mysqlInit, MYSQL_OPT_SSL_MODE, (char const*)&opt_use_ssl);
    }

    m_Mysql = reinterpret_cast<MySQLHandle*>(mysql_real_connect(mysqlInit, host, m_connectionInfo.user.c_str(),
        m_connectionInfo.password.c_str(), m_connectionInfo.database.c_str(), port, unix_socket, 0));

    if (m_Mysql)
    {
        if (!m_reconnecting)
        {
            LOG_INFO("sql.sql", "MySQL client library: {}", mysql_get_client_info());
            LOG_INFO("sql.sql", "MySQL server ver: {} ", mysql_get_server_info(m_Mysql));
        }

        LOG_INFO("sql.sql", "Connected to MySQL database at {}", host);
        mysql_autocommit(m_Mysql, 1);

        // set connection properties to UTF8 to properly handle locales for different
        // server configs - core sends data in UTF8, so MySQL must expect UTF8 too
        mysql_set_character_set(m_Mysql, "utf8mb4");
        return 0;
    }
    else
    {
        LOG_ERROR("sql.driver", "Could not connect to MySQL database at {}: {}", host, mysql_error(mysqlInit));
        uint32 errorCode = mysql_errno(mysqlInit);
        mysql_close(mysqlInit);
        return errorCode;
    }
}

// Nothing has been sent yet, so a connection that died while idle can be replaced without the risk of running a
// write twice. Returns false when that loses the open transaction, or when there is no connection.
bool MySQLEngine::EnsureConnected()
{
    if (!m_Mysql)
        return false;

    // An idle server sends nothing. Data or EOF is its goodbye, or a TLS session ticket, and a ping tells them apart.
    // Without a vio, a failed ping has closed the socket, and the number in net.fd may belong to another connection.
#ifdef _WIN32
    WSAPOLLFD socket{ m_Mysql->net.fd, POLLRDNORM, 0 };
    if (m_Mysql->net.vio && WSAPoll(&socket, 1, 0) <= 0)
        return true;
#else
    pollfd socket{ m_Mysql->net.fd, POLLIN, 0 };
    if (m_Mysql->net.vio && poll(&socket, 1, 0) <= 0)
        return true;
#endif

    // An unread result is not a lost connection. The statement itself reports that error.
    if (!mysql_ping(m_Mysql) || mysql_errno(m_Mysql) == CR_COMMANDS_OUT_OF_SYNC)
        return true;

    LOG_ERROR("sql.sql", "MySQL connection was lost before sending a statement.");
    return _HandleMySQLErrno(CR_SERVER_LOST, mysql_error(m_Mysql));
}

bool MySQLEngine::Execute(std::string_view sql)
{
    if (!EnsureConnected())
        return false;

    {
        uint32 _s = getMSTime();

        if (mysql_query(m_Mysql, std::string(sql).c_str()))
        {
            uint32 lErrno = mysql_errno(m_Mysql);

            LOG_INFO("sql.sql", "SQL: {}", sql);
            LOG_ERROR("sql.sql", "[{}] {}", lErrno, mysql_error(m_Mysql));
            if (_HandleMySQLErrno(lErrno, mysql_error(m_Mysql)))
            {
                // A new connection can start a transaction. It cannot tell whether a write committed.
                if (sql == "START TRANSACTION")
                    return Execute(sql);

                LOG_ERROR("sql.sql", "MySQL write outcome unknown. Statement will not be replayed.");
            }

            return false;
        }
        else
            LOG_DEBUG("sql.sql", "[{} ms] SQL: {}", getMSTimeDiff(_s, getMSTime()), sql);
    }

    return true;
}

bool MySQLEngine::Execute(PreparedStatementBase* stmt)
{
    if (!EnsureConnected())
        return false;

    uint32 index = stmt->GetIndex();

    MySQLPreparedStatement* m_mStmt = GetPreparedStatement(index);
    ASSERT(m_mStmt); // Can only be null if preparation failed, server side error or bad query

    m_mStmt->BindParameters(stmt);

    MYSQL_STMT* msql_STMT = m_mStmt->GetSTMT();
    MYSQL_BIND* msql_BIND = m_mStmt->GetBind();

    uint32 _s = getMSTime();

#if MYSQL_VERSION_ID >= 80300
    if (mysql_stmt_bind_named_param(msql_STMT, msql_BIND, m_mStmt->GetParameterCount(), nullptr))
#else
    if (mysql_stmt_bind_param(msql_STMT, msql_BIND))
#endif
    {
        uint32 lErrno = mysql_errno(m_Mysql);
        LOG_ERROR("sql.sql", "SQL(p): {}\n [ERROR]: [{}] {}", m_mStmt->getQueryString(), lErrno, mysql_stmt_error(msql_STMT));

        if (_HandleMySQLErrno(lErrno, mysql_stmt_error(msql_STMT)))  // If it returns true, an error was handled successfully (i.e. reconnection)
            return Execute(stmt);       // Try again

        // Reconnected inside a transaction: m_mStmt was replaced by the new connection's statements
        if (m_lostTransactionError)
            return false;

        m_mStmt->ClearParameters();
        return false;
    }

    if (mysql_stmt_execute(msql_STMT))
    {
        uint32 lErrno = mysql_errno(m_Mysql);
        LOG_ERROR("sql.sql", "SQL(p): {}\n [ERROR]: [{}] {}", m_mStmt->getQueryString(), lErrno,
            mysql_stmt_error(msql_STMT));
        if (_HandleMySQLErrno(lErrno, mysql_stmt_error(msql_STMT)))
        {
            LOG_ERROR("sql.sql", "MySQL write outcome unknown. Statement {} will not be replayed.", index);
            return false;
        }

        // Reconnected inside a transaction: m_mStmt was replaced by the new connection's statements
        if (m_lostTransactionError)
            return false;

        m_mStmt->ClearParameters();
        return false;
    }

    // A named locking read is a transaction precondition. Consume its result on
    // this connection and reject stale work before any subsequent writes.
    if (m_requiredRows[index])
    {
        if (mysql_stmt_store_result(msql_STMT))
        {
            _HandleMySQLErrno(mysql_errno(m_Mysql), mysql_stmt_error(msql_STMT));
            return false;
        }
        bool const matched = mysql_stmt_num_rows(msql_STMT) == 1;
        mysql_stmt_free_result(msql_STMT);
        if (!matched || !m_inTransaction)
        {
            LOG_WARN("sql.sql", "Transaction precondition {} failed", index);
            m_mStmt->ClearParameters();
            return false;
        }
    }

    LOG_DEBUG("sql.sql", "[{} ms] SQL(p): {}", getMSTimeDiff(_s, getMSTime()), m_mStmt->getQueryString());

    m_mStmt->ClearParameters();
    return true;
}

bool MySQLEngine::_Query(PreparedStatementBase* stmt, MySQLPreparedStatement** mysqlStmt, MySQLResult** pResult, uint64* pRowCount, uint32* pFieldCount)
{
    if (!m_Mysql)
        return false;

    uint32 index = stmt->GetIndex();

    MySQLPreparedStatement* m_mStmt = GetPreparedStatement(index);
    ASSERT(m_mStmt);            // Can only be null if preparation failed, server side error or bad query

    m_mStmt->BindParameters(stmt);
    *mysqlStmt = m_mStmt;

    MYSQL_STMT* msql_STMT = m_mStmt->GetSTMT();
    MYSQL_BIND* msql_BIND = m_mStmt->GetBind();

    uint32 _s = getMSTime();

#if MYSQL_VERSION_ID >= 80300
    if (mysql_stmt_bind_named_param(msql_STMT, msql_BIND, m_mStmt->GetParameterCount(), nullptr))
#else
    if (mysql_stmt_bind_param(msql_STMT, msql_BIND))
#endif
    {
        uint32 lErrno = mysql_errno(m_Mysql);
        LOG_ERROR("sql.sql", "SQL(p): {}\n [ERROR]: [{}] {}", m_mStmt->getQueryString(), lErrno, mysql_stmt_error(msql_STMT));

        if (_HandleMySQLErrno(lErrno, mysql_stmt_error(msql_STMT)))  // If it returns true, an error was handled successfully (i.e. reconnection)
            return _Query(stmt, mysqlStmt, pResult, pRowCount, pFieldCount);       // Try again

        m_mStmt->ClearParameters();
        return false;
    }

    if (mysql_stmt_execute(msql_STMT))
    {
        uint32 lErrno = mysql_errno(m_Mysql);
        LOG_ERROR("sql.sql", "SQL(p): {}\n [ERROR]: [{}] {}", m_mStmt->getQueryString(), lErrno, mysql_stmt_error(msql_STMT));

        if (_HandleMySQLErrno(lErrno, mysql_stmt_error(msql_STMT)))  // If it returns true, an error was handled successfully (i.e. reconnection)
            return _Query(stmt, mysqlStmt, pResult, pRowCount, pFieldCount);      // Try again

        m_mStmt->ClearParameters();
        return false;
    }

    LOG_DEBUG("sql.sql", "[{} ms] SQL(p): {}", getMSTimeDiff(_s, getMSTime()), m_mStmt->getQueryString());

    m_mStmt->ClearParameters();

    *pResult = reinterpret_cast<MySQLResult*>(mysql_stmt_result_metadata(msql_STMT));
    *pRowCount = mysql_stmt_affected_rows(msql_STMT);
    *pFieldCount = mysql_stmt_field_count(msql_STMT);

    return true;
}

ResultSet* MySQLEngine::Query(std::string_view sql)
{
    if (sql.empty())
        return nullptr;

    MySQLResult* result = nullptr;
    MySQLField* fields = nullptr;
    uint64 rowCount = 0;
    uint32 fieldCount = 0;

    if (!_Query(sql, &result, &fields, &rowCount, &fieldCount))
        return nullptr;

    return new ResultSet(result, fields, rowCount, fieldCount);
}

bool MySQLEngine::_Query(std::string_view sql, MySQLResult** pResult, MySQLField** pFields, uint64* pRowCount, uint32* pFieldCount)
{
    if (!m_Mysql)
        return false;

    {
        uint32 _s = getMSTime();

        if (mysql_query(m_Mysql, std::string(sql).c_str()))
        {
            uint32 lErrno = mysql_errno(m_Mysql);
            LOG_INFO("sql.sql", "SQL: {}", sql);
            LOG_ERROR("sql.sql", "[{}] {}", lErrno, mysql_error(m_Mysql));

            if (_HandleMySQLErrno(lErrno, mysql_error(m_Mysql))) // If it returns true, an error was handled successfully (i.e. reconnection)
                return _Query(sql, pResult, pFields, pRowCount, pFieldCount);    // We try again

            return false;
        }
        else
            LOG_DEBUG("sql.sql", "[{} ms] SQL: {}", getMSTimeDiff(_s, getMSTime()), sql);

        *pResult = reinterpret_cast<MySQLResult*>(mysql_store_result(m_Mysql));
        *pRowCount = mysql_affected_rows(m_Mysql);
        *pFieldCount = mysql_field_count(m_Mysql);
    }

    if (!*pResult)
        return false;

    if (!*pRowCount)
    {
        mysql_free_result(*pResult);
        return false;
    }

    *pFields = reinterpret_cast<MySQLField*>(mysql_fetch_fields(*pResult));

    return true;
}

bool MySQLEngine::BeginTransaction()
{
    return Execute("START TRANSACTION");
}

void MySQLEngine::RollbackTransaction()
{
    Execute("ROLLBACK");
}

bool MySQLEngine::CommitTransaction()
{
    return Execute("COMMIT");
}

int MySQLEngine::ExecuteTransaction(std::vector<SQLElementData> const& queries)
{
    if (queries.empty())
        return -1;

    // The server rolls back a transaction whose connection is lost, so one lost before COMMIT can run again
    static constexpr uint8 MAX_TRANSACTION_ATTEMPTS = 3;

    for (uint8 attempt = 1; ; ++attempt)
    {
        bool lostBeforeCommit = false;
        int errorCode = ExecuteTransactionAttempt(queries, lostBeforeCommit);

        if (!lostBeforeCommit)
            return errorCode;

        if (attempt == MAX_TRANSACTION_ATTEMPTS)
        {
            LOG_ERROR("sql.sql", "Transaction lost its connection {} times. {} queries not executed.",
                attempt, queries.size());
            return errorCode;
        }

        LOG_WARN("sql.sql", "Transaction lost its connection before COMMIT, running it again.");
    }
}

int MySQLEngine::ExecuteTransactionAttempt(std::vector<SQLElementData> const& queries,
    bool& lostBeforeCommit)
{
    if (!BeginTransaction())
        return ER_UNKNOWN_ERROR;

    m_inTransaction = true;

    for (auto const& data : queries)
    {
        switch (data.type)
        {
            case SQL_ELEMENT_PREPARED:
            {
                PreparedStatementBase* stmt = nullptr;

                try
                {
                    stmt = std::get<PreparedStatementBase*>(data.element);
                }
                catch (std::bad_variant_access const& ex)
                {
                    LOG_FATAL("sql.sql", "> PreparedStatementBase not found in SQLElementData. {}", ex.what());
                    ABORT();
                }

                ASSERT(stmt);

                if (!Execute(stmt))
                    return AbortTransaction(queries.size(), lostBeforeCommit);
            }
            break;
            case SQL_ELEMENT_RAW:
            {
                std::string sql{};

                try
                {
                    sql = std::get<std::string>(data.element);
                }
                catch (std::bad_variant_access const& ex)
                {
                    LOG_FATAL("sql.sql", "> std::string not found in SQLElementData. {}", ex.what());
                    ABORT();
                }

                ASSERT(!sql.empty());

                if (!Execute(sql))
                    return AbortTransaction(queries.size(), lostBeforeCommit);
            }
            break;
        }
    }

    // we might encounter errors during certain queries, and depending on the kind of error
    // we might want to restart the transaction. So to prevent data loss, we only clean up when it's all done.
    // This is done in calling functions DatabaseWorkerPool<T>::DirectCommitTransaction and TransactionTask::Execute,
    // and not while iterating over every element.

    // COMMIT was never sent on a connection that is already gone, so the whole transaction can run again
    if (!EnsureConnected())
        return AbortTransaction(queries.size(), lostBeforeCommit);

    bool const committed = CommitTransaction();
    m_inTransaction = false;

    if (m_lostTransactionError)
    {
        LOG_ERROR("sql.sql", "MySQL COMMIT outcome unknown. Transaction will not be replayed.");
        m_lostTransactionError = 0;
        return CommitUnknown;
    }

    if (!committed)
    {
        RollbackTransaction();
        return ER_UNKNOWN_ERROR;
    }

    return 0;
}

int MySQLEngine::AbortTransaction(std::size_t queryCount, bool& lostBeforeCommit)
{
    // The server already rolled the transaction back when the connection was lost
    if (m_lostTransactionError)
    {
        lostBeforeCommit = true;
        return std::exchange(m_lostTransactionError, 0);
    }

    LOG_WARN("sql.sql", "Transaction aborted. {} queries not executed.", queryCount);
    int errorCode = GetLastError();
    m_inTransaction = false;
    RollbackTransaction();
    // An unmet precondition is not a MySQL protocol error, but still failed.
    return errorCode ? errorCode : ER_UNKNOWN_ERROR;
}

std::size_t MySQLEngine::EscapeString(char* to, char const* from, std::size_t length)
{
    return mysql_real_escape_string(m_Mysql, to, from, length);
}

void MySQLEngine::Ping()
{
    mysql_ping(m_Mysql);
}

uint32 MySQLEngine::GetLastError()
{
    return mysql_errno(m_Mysql);
}

MySQLPreparedStatement* MySQLEngine::GetPreparedStatement(uint32 index)
{
    ASSERT(index < m_stmts.size(), "Tried to access invalid prepared statement index {} (max index {}) on database `{}`, connection type: {}",
        index, m_stmts.size(), m_connectionInfo.database, (m_connectionFlags & CONNECTION_ASYNC) ? "asynchronous" : "synchronous");

    MySQLPreparedStatement* ret = m_stmts[index].get();

    if (!ret)
        LOG_ERROR("sql.sql", "Could not fetch prepared statement {} on database `{}`, connection type: {}.",
            index, m_connectionInfo.database, (m_connectionFlags & CONNECTION_ASYNC) ? "asynchronous" : "synchronous");

    return ret;
}

std::optional<uint32> MySQLEngine::Prepare(uint32 index, std::string_view sql, StatementResult result)
{
    if (index >= m_stmts.size())
        m_stmts.resize(index + 1);

    if (index >= m_requiredRows.size())
        m_requiredRows.resize(index + 1);
    m_requiredRows[index] = result == StatementResult::RequireOneRow;

    MYSQL_STMT* stmt = mysql_stmt_init(m_Mysql);
    if (!stmt)
    {
        LOG_ERROR("sql.sql", "In mysql_stmt_init() id: {}, sql: \"{}\"", index, sql);
        LOG_ERROR("sql.sql", "{}", mysql_error(m_Mysql));
        return std::nullopt;
    }
    else
    {
        if (mysql_stmt_prepare(stmt, std::string(sql).c_str(), static_cast<unsigned long>(sql.size())))
        {
            LOG_ERROR("sql.sql", "In mysql_stmt_prepare() id: {}, sql: \"{}\"", index, sql);
            LOG_ERROR("sql.sql", "{}", mysql_stmt_error(stmt));
            mysql_stmt_close(stmt);
            return std::nullopt;
        }
        else
            m_stmts[index] = std::make_unique<MySQLPreparedStatement>(reinterpret_cast<MySQLStmt*>(stmt), sql);
    }

    return m_stmts[index]->GetParameterCount();
}

PreparedResultSet* MySQLEngine::Query(PreparedStatementBase* stmt)
{
    MySQLPreparedStatement* mysqlStmt = nullptr;
    MySQLResult* result = nullptr;
    uint64 rowCount = 0;
    uint32 fieldCount = 0;

    if (!_Query(stmt, &mysqlStmt, &result, &rowCount, &fieldCount))
        return nullptr;

    if (mysql_more_results(m_Mysql))
    {
        mysql_next_result(m_Mysql);
    }

    return new PreparedResultSet(mysqlStmt->GetSTMT(), result, rowCount, fieldCount);
}

bool MySQLEngine::_HandleMySQLErrno(uint32 errNo, char const* err, uint8 attempts /*= 5*/)
{
    std::string str = "";
    switch (errNo)
    {
        case CR_SERVER_GONE_ERROR:
        case CR_SERVER_LOST:
        case CR_SERVER_LOST_EXTENDED:
        {
            if (m_Mysql)
            {
                LOG_ERROR("sql.sql", "Lost the connection to the MySQL server!");

                mysql_close(m_Mysql);
                m_Mysql = nullptr;
            }
            [[fallthrough]];
        }
        case CR_CONNECTION_ERROR: // local socket unavailable
        case CR_CONN_HOST_ERROR:
        {
            LOG_INFO("sql.sql", "Attempting to reconnect to the MySQL server...");

            m_reconnecting = true;

            uint32 const lErrno = Open();
            if (!lErrno)
            {
                if (!_owner.PrepareStatements())
                {
                    str = "Could not re-prepare statements!";
                    LOG_FATAL("sql.sql", "{}", str);
                    std::this_thread::sleep_for(10s);
                    ABORT("{}\n\n[{}] {}", str, errNo, err);
                }

                LOG_INFO("sql.sql", "Successfully reconnected to {} @{}:{} ({}).",
                    m_connectionInfo.database, m_connectionInfo.host, m_connectionInfo.port_or_socket,
                        (m_connectionFlags & CONNECTION_ASYNC) ? "asynchronous" : "synchronous");

                m_reconnecting = false;

                // The server rolled back the open transaction, so its next statements must not run in autocommit
                if (m_inTransaction)
                {
                    m_inTransaction = false;
                    m_lostTransactionError = errNo;
                    return false;
                }

                return true;
            }

            if ((--attempts) == 0)
            {
                // Shut down the server when the mysql server isn't
                // reachable for some time
                str = "Failed to reconnect to the MySQL server, terminating the server to prevent data corruption!";
                LOG_FATAL("sql.sql", "{}", str);

                // We could also initiate a shutdown through using std::raise(SIGTERM)
                std::this_thread::sleep_for(10s);
                ABORT("{}\n\n[{}] {}", str, errNo, err);
            }
            else
            {
                // It's possible this attempted reconnect throws 2006 at us.
                // To prevent crazy recursive calls, sleep here.
                std::this_thread::sleep_for(3s); // Sleep 3 seconds
                return _HandleMySQLErrno(lErrno, "MySQL reconnect failed", attempts);
            }
            [[fallthrough]];
        }

        case ER_LOCK_DEADLOCK:
            return false; // Implemented in TransactionTask::Execute and DatabaseWorkerPool<T>::DirectCommitTransaction

        // Query related errors - skip query
        case ER_WRONG_VALUE_COUNT:
        case ER_DUP_ENTRY:
            return false;

        // Outdated table or database structure - terminate core
        case ER_BAD_FIELD_ERROR:
        case ER_NO_SUCH_TABLE:
            str = "Your database structure is not up to date. Please make sure you've executed all queries in the sql/updates folders.";
            LOG_FATAL("sql.sql", "{}", str);
            std::this_thread::sleep_for(10s);
            ABORT("{}\n\n[{}] {}", str, errNo, err);
            return false;
        case ER_PARSE_ERROR:
            str = "Error while parsing SQL. Core fix required.";
            LOG_FATAL("sql.sql", "{}", str);
            std::this_thread::sleep_for(10s);
            ABORT("{}\n\n[{}] {}", str, errNo, err);
            return false;
        default:
            LOG_ERROR("sql.sql", "Unhandled MySQL errno {}. Unexpected behaviour possible.", errNo);
            return false;
    }
}
