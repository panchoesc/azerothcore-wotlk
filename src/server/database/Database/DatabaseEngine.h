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

#pragma once

#include "MySQLConnection.h"
#include "SQLOperation.h"

class AC_DATABASE_API DatabaseEngine
{
public:
    virtual ~DatabaseEngine() = default;
    virtual uint32 Open() = 0;
    virtual bool Compatible() const = 0;
    virtual std::optional<uint32> Prepare(uint32 id, std::string_view sql, StatementResult result) = 0;
    virtual bool Execute(std::string_view sql) = 0;
    virtual bool Execute(PreparedStatementBase* stmt) = 0;
    // Ownership of non-null results passes to the pool or async operation.
    virtual ResultSet* Query(std::string_view sql) = 0;
    virtual PreparedResultSet* Query(PreparedStatementBase* stmt) = 0;
    virtual int ExecuteTransaction(std::vector<SQLElementData> const& queries) = 0;
    virtual std::size_t EscapeString(char* to, char const* from, std::size_t length) = 0;
    virtual void Ping() = 0;
    virtual uint32 GetLastError() = 0;

    static bool Validate(std::string const& database, std::string const& engine);
    static void CheckClient();
    // Distinct from a server error. The connection disappeared during COMMIT.
    static constexpr int CommitUnknown = 0x7ffffffe;
    static uint32 UnknownError();
    static bool MissingDatabase(uint32 error);
    static bool ConnectionFailed(uint32 error);
    static bool Deadlock(int error);
};

std::unique_ptr<DatabaseEngine> MakeMySQL(MySQLConnection& owner, MySQLConnectionInfo const& info, ConnectionFlags flags);
