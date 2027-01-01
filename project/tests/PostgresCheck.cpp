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

#include "AuthQueries.h"
#include "Field.h"
#include "Log.h"
#include "QueryResult.h"
#include <iostream>
#include <stdexcept>

namespace
{
    void Require(bool value, char const* description)
    {
        if (!value)
            throw std::runtime_error(description);
    }

    bool Realm(LoginDatabaseConnection& connection)
    {
        LoginDatabasePreparedStatement statement(LOGIN_SEL_REALMLIST, 0);
        std::unique_ptr<PreparedResultSet> result(connection.Query(&statement));
        return result && result->GetRowCount() && (*result)[5].Get<uint16>() == 18085;
    }

    // The controller supplies a private cluster and checks durable rows after each fault.
    void Fault(LoginDatabaseConnection& connection, std::string_view mode)
    {
        sLog->Initialize();
        std::cout << "Fault ready" << std::endl;
        std::string line;
        Require(bool(std::getline(std::cin, line)) && line == "go", "fault synchronization");
        if (mode == "write" || mode == "unknown-write")
        {
            LoginDatabasePreparedStatement statement(LOGIN_INS_AUTOBROADCAST, 3);
            statement.SetArguments(int32(1), uint8(1), std::string(mode));
            Require(connection.Execute(&statement) == (mode == "write"), "standalone write disposition");
        }
        else
        {
            auto transaction = std::make_shared<TransactionBase>();
            transaction->Append("INSERT INTO probe VALUES (1)");
            if (mode == "mid")
                transaction->Append("SELECT pg_sleep(CASE WHEN nextval('attempts') = 1 THEN 30 ELSE 0 END)");
            else if (mode == "limit")
                transaction->Append("SELECT pg_terminate_backend(pg_backend_pid()) WHERE nextval('attempts') > 0");
            else
                Require(mode == "unknown-commit", "unknown fault");

            transaction->Append("INSERT INTO probe VALUES (2)");
            Require((connection.ExecuteTransaction(transaction) == 0) == (mode == "mid"), "transaction disposition");
        }

        Require(Realm(connection), "prepared query on recovered connection");
        std::cout << "Fault complete" << std::endl;
    }
}

int main(int argc, char** argv)
{
    if (argc != 2 && argc != 3)
        return 2;

    MySQLConnectionInfo info(argv[1]);
    info.engine = "postgres";
    LoginDatabaseConnection connection(info);
    Require(!connection.Open() && connection.PrepareStatements(), "open and prepare");
    Require(Realm(connection), "realm before restart");

    if (argc == 3)
    {
        Fault(connection, argv[2]);
        return 0;
    }

    std::string const value = "O'Brien\\Paris";
    std::string escaped(2 * value.size() + 1, '\0');
    escaped.resize(connection.EscapeString(escaped.data(), value.data(), value.size()));
    std::unique_ptr<ResultSet> fields(connection.Query("SELECT '" + escaped +
        "', true, false, 4294967295::bigint, decode('00ff', 'hex'), NULL::timestamp"));
    Require(fields && fields->NextRow() && (*fields)[0].Get<std::string>() == value &&
        (*fields)[1].Get<bool>() && !(*fields)[2].Get<bool>() && (*fields)[3].Get<uint32>() == 4294967295u &&
        (*fields)[4].Get<Binary>() == Binary{0, 255} && (*fields)[5].IsNull(), "typed columns and escape");

    Require(connection.Execute("CREATE TEMP TABLE rollback_test(id int primary key)"), "temporary table");
    auto transaction = std::make_shared<TransactionBase>();
    transaction->Append("INSERT INTO rollback_test VALUES(1)");
    transaction->Append("INSERT INTO rollback_test VALUES(1)");
    Require(connection.ExecuteTransaction(transaction) != 0, "duplicate key must fail");
    std::unique_ptr<ResultSet> count(connection.Query("SELECT count(*) FROM rollback_test"));
    Require(count && count->NextRow() && !(*count)[0].Get<uint64>(), "transaction rollback and recovery");

    std::cout << "Restart ready" << std::endl;
    std::string line;
    Require(bool(std::getline(std::cin, line)) && line == "resumed", "restart synchronization");
    Require(Realm(connection), "prepared query after restart");
    std::cout << "PostgreSQL driver checks passed" << std::endl;
}
