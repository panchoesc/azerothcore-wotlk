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

#include "DatabaseEnv.h"
#include "MySQLConnection.h"
#include <span>
#include <string_view>

// Extend the upstream ID space without making every caller include this file.
enum AdditionalLoginStatements : uint32
{
    LOGIN_UPD_ALL_REALMS_OFFLINE = MAX_LOGINDATABASE_STATEMENTS,
    LOGIN_UPD_REALM_STARTING,
    LOGIN_UPD_REALM_READY,
    LOGIN_UPD_REALM_OFFLINE,
    LOGIN_UPD_CLEAR_ONLINE,
    LOGIN_SEL_REALM,
    LOGIN_SEL_PERMISSIONS,
    LOGIN_SEL_LINKED_PERMISSIONS,
    LOGIN_UPD_TOTAL_TIME,
    LOGIN_UPD_REALM_TYPE,
    LOGIN_UPD_REMOVE_FLAG,
    LOGIN_UPD_ADD_FLAG,
    LOGIN_SEL_BAN_HISTORY,
    LOGIN_SEL_IP_HISTORY,
    LOGIN_SEL_BANNED_NAME,
    LOGIN_SEL_BAN_DATES,
    LOGIN_SEL_PORT,
    LOGIN_SEL_LATEST_UPDATE,
    LOGIN_SEL_BUILD_INFO,
    LOGIN_SEL_TOTP_SECRETS,
    LOGIN_GUARD_SESSION_KEY = 132,
    LOGIN_GUARD_ONLINE,
    LOGIN_STATEMENT_COUNT
};

template<typename... Args>
LoginDatabasePreparedStatement* LoginStatement(uint32 id, Args const&... args)
{
    auto* statement = LoginDatabase.GetPreparedStatement(static_cast<LoginDatabaseStatements>(id));
    if constexpr (sizeof...(Args) > 0)
        statement->SetArguments(args...);

    return statement;
}

enum class LoginAction { Commit, FlushTables };
AC_DATABASE_API void LoginMaintenance(LoginAction action);

struct AuthQuery
{
    std::string_view Name;
    std::string_view Sql;
    ConnectionFlags Flags;
    StatementResult Result = StatementResult::None;
};

AC_DATABASE_API std::vector<AuthQuery> ReadAuthQueries(std::string_view engine);
