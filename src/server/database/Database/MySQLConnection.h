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

#ifndef _MYSQLCONNECTION_H
#define _MYSQLCONNECTION_H

#include "DatabaseEnvFwd.h"
#include "Define.h"
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <vector>

template <typename T>
class ProducerConsumerQueue;

class DatabaseWorker;
class DatabaseEngine;
class SQLOperation;

enum class StatementResult : uint8 { None, RequireOneRow };

enum ConnectionFlags
{
    CONNECTION_ASYNC = 0x1,
    CONNECTION_SYNCH = 0x2,
    CONNECTION_BOTH = CONNECTION_ASYNC | CONNECTION_SYNCH
};

struct AC_DATABASE_API MySQLConnectionInfo
{
    explicit MySQLConnectionInfo(std::string_view infoString);

    std::string engine = "mysql";
    std::string user;
    std::string password;
    std::string database;
    std::string host;
    std::string port_or_socket;
    std::string ssl;
};

class AC_DATABASE_API MySQLConnection
{
template <class T>
friend class DatabaseWorkerPool;

friend class ModuleDatabasePool;
friend class PingOperation;

public:
    MySQLConnection(MySQLConnectionInfo& connInfo);                               //! Constructor for synchronous connections.
    MySQLConnection(ProducerConsumerQueue<SQLOperation*>* queue, MySQLConnectionInfo& connInfo);  //! Constructor for asynchronous connections.
    virtual ~MySQLConnection();

    virtual uint32 Open();
    void Close();

    bool PrepareStatements();

    bool Execute(std::string_view sql);
    bool Execute(PreparedStatementBase* stmt);
    ResultSet* Query(std::string_view sql);
    PreparedResultSet* Query(PreparedStatementBase* stmt);
    int ExecuteTransaction(std::shared_ptr<TransactionBase> transaction);
    std::size_t EscapeString(char* to, char const* from, std::size_t length);
    void Ping();

    uint32 GetLastError();

protected:
    /// Tries to acquire lock. If lock is acquired by another thread
    /// the calling parent will just try another connection
    bool LockIfReady();

    /// Called by parent databasepool. Will let other threads access this connection
    void Unlock();

    [[nodiscard]] std::string_view EngineName() const;
    void PrepareStatement(uint32 index, std::string_view sql, ConnectionFlags flags, StatementResult result = StatementResult::None);

    virtual void DoPrepareStatements() = 0;

    // Empty slots belong to the other connection type. Zero is a valid parameter count.
    std::vector<std::optional<uint32>> m_stmts;
    bool m_prepareError = false;

private:
    std::unique_ptr<DatabaseEngine> _engine;
    ProducerConsumerQueue<SQLOperation*>* m_queue;      //! Queue shared with other asynchronous connections.
    std::unique_ptr<DatabaseWorker> m_worker;           //! Core worker task.
    MySQLConnectionInfo& m_connectionInfo;              //! Connection info (used for logging)
    ConnectionFlags m_connectionFlags;                  //! Connection flags (for preparing relevant statements)
    std::mutex m_Mutex;

    MySQLConnection(MySQLConnection const& right) = delete;
    MySQLConnection& operator=(MySQLConnection const& right) = delete;
};

#endif
