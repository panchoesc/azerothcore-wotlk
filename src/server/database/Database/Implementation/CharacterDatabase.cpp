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

#include "CharacterDatabase.h"
#include "CharacterQueries.h"

#include "../../../../../project/database/QueryCatalog.h"
#include "Log.h"
#include <stdexcept>

void CharacterDatabaseConnection::DoPrepareStatements()
{
    try
    {
        auto queries = ReadCharacterQueries(EngineName());
        m_stmts.resize(queries.size());
        for (uint32 i = 0; i < queries.size(); ++i)
        {
#ifndef MOD_PLAYERBOTS
            // The optional name tables are installed only with the module.
            if (queries[i].Name.starts_with("CHAR_SEL_BOT_"))
                continue;
#endif
            PrepareStatement(i, queries[i].Sql, queries[i].Flags, queries[i].Result);
            if (m_prepareError)
            {
                LOG_ERROR("sql.driver", "Cannot prepare {}", queries[i].Name);
                return;
            }
        }
    }
    catch (std::runtime_error const& error)
    {
        LOG_ERROR("sql.driver", "{}", error.what());
        m_prepareError = true;
    }
}

CharacterDatabaseConnection::CharacterDatabaseConnection(MySQLConnectionInfo& connInfo) : MySQLConnection(connInfo)
{
}

CharacterDatabaseConnection::CharacterDatabaseConnection(ProducerConsumerQueue<SQLOperation*>* q, MySQLConnectionInfo& connInfo) : MySQLConnection(q, connInfo)
{
}

CharacterDatabaseConnection::~CharacterDatabaseConnection()
{
}
