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

#include "CharacterQueries.h"
#include "GuildMgr.h"
#include "Common.h"

GuildMgr::GuildMgr() : NextGuildId(1)
{ }

GuildMgr::~GuildMgr()
{
    for (GuildContainer::iterator itr = GuildStore.begin(); itr != GuildStore.end(); ++itr)
        delete itr->second;
}

GuildMgr* GuildMgr::instance()
{
    static GuildMgr instance;
    return &instance;
}

void GuildMgr::AddGuild(Guild* guild)
{
    GuildStore[guild->GetId()] = guild;
}

void GuildMgr::RemoveGuild(uint32 guildId)
{
    GuildStore.erase(guildId);
}

uint32 GuildMgr::GenerateGuildId()
{
    if (NextGuildId >= 0xFFFFFFFE)
    {
        LOG_ERROR("server.worldserver", "Guild ids overflow!! Can't continue, shutting down server.");
        World::StopNow(ERROR_EXIT_CODE);
    }
    return NextGuildId++;
}

// Guild collection
Guild* GuildMgr::GetGuildById(uint32 guildId) const
{
    GuildContainer::const_iterator itr = GuildStore.find(guildId);
    if (itr != GuildStore.end())
        return itr->second;

    return nullptr;
}

Guild* GuildMgr::GetGuildByName(std::string_view guildName) const
{
    for (auto const& [id, guild] : GuildStore)
        if (StringEqualI(guild->GetName(), guildName))
            return guild;

    return nullptr;
}

std::string GuildMgr::GetGuildNameById(uint32 guildId) const
{
    if (Guild* guild = GetGuildById(guildId))
        return guild->GetName();

    return "";
}

Guild* GuildMgr::GetGuildByLeader(ObjectGuid guid) const
{
    for (GuildContainer::const_iterator itr = GuildStore.begin(); itr != GuildStore.end(); ++itr)
        if (itr->second->GetLeaderGUID() == guid)
            return itr->second;

    return nullptr;
}

void GuildMgr::LoadGuilds()
{
    // 1. Load all guilds
    LOG_INFO("server.loading", "Loading Guilds Definitions...");
    {
        uint32 oldMSTime = getMSTime();

        CharacterDatabase.DirectExecute(CharacterStatement(CHAR_DEL_EMPTY_GUILDS));

        //          0          1       2             3              4              5              6
        PreparedQueryResult result = CharacterDatabase.Query(CharacterStatement(CHAR_SEL_ALL_GUILDS));

        if (!result)
        {
            LOG_WARN("server.loading", ">> Loaded 0 guild definitions. DB table `guild` is empty.");
            LOG_INFO("server.loading", " ");
        }
        else
        {
            uint32 count = 0;
            do
            {
                Field* fields = result->Fetch();
                Guild* guild = new Guild();

                if (!guild->LoadFromDB(fields))
                {
                    delete guild;
                    continue;
                }

                AddGuild(guild);

                ++count;
            } while (result->NextRow());

            LOG_INFO("server.loading", ">> Loaded {} guild definitions in {} ms", count, GetMSTimeDiffToNow(oldMSTime));
            LOG_INFO("server.loading", " ");
        }
    }

    // 2. Load all guild ranks
    LOG_INFO("server.loading", "Loading Guild Ranks...");
    {
        uint32 oldMSTime = getMSTime();

        // Delete orphaned guild rank entries before loading the valid ones
        CharacterDatabase.DirectExecute(CharacterStatement(CHAR_DEL_ORPHAN_RANKS));

        //                                                         0    1      2       3                4
        PreparedQueryResult result = CharacterDatabase.Query(CharacterStatement(CHAR_SEL_ALL_RANKS));

        if (!result)
        {
            LOG_WARN("server.loading", ">> Loaded 0 guild ranks. DB table `guild_rank` is empty.");
            LOG_INFO("server.loading", " ");
        }
        else
        {
            uint32 count = 0;
            do
            {
                Field* fields = result->Fetch();
                uint32 guildId = fields[0].Get<uint32>();

                if (Guild* guild = GetGuildById(guildId))
                    guild->LoadRankFromDB(fields);

                ++count;
            } while (result->NextRow());

            LOG_INFO("server.loading", ">> Loaded {} guild ranks in {} ms", count, GetMSTimeDiffToNow(oldMSTime));
            LOG_INFO("server.loading", " ");
        }
    }

    // 3. Load all guild members
    LOG_INFO("server.loading", "Loading Guild Members...");
    {
        uint32 oldMSTime = getMSTime();

        // Delete orphaned guild member entries before loading the valid ones
        CharacterDatabase.DirectExecute(CharacterStatement(CHAR_DEL_ORPHAN_GUILD_MEMBERS));
        CharacterDatabase.DirectExecute(CharacterStatement(CHAR_DEL_ORPHAN_WITHDRAWALS));

        //           0        1         2     3      4        5       6       7       8       9       10
        PreparedQueryResult result = CharacterDatabase.Query(CharacterStatement(CHAR_SEL_ALL_GUILD_MEMBERS));

        if (!result)
        {
            LOG_WARN("server.loading", ">> Loaded 0 guild members. DB table `guild_member` is empty.");
            LOG_INFO("server.loading", " ");
        }
        else
        {
            uint32 count = 0;

            do
            {
                Field* fields = result->Fetch();
                uint32 guildId = fields[0].Get<uint32>();

                if (Guild* guild = GetGuildById(guildId))
                    guild->LoadMemberFromDB(fields);

                ++count;
            } while (result->NextRow());

            LOG_INFO("server.loading", ">> Loaded {} guild members int {} ms", count, GetMSTimeDiffToNow(oldMSTime));
            LOG_INFO("server.loading", " ");
        }
    }

    // 4. Load all guild bank tab rights
    LOG_INFO("server.loading", "Loading Bank Tab Rights...");
    {
        uint32 oldMSTime = getMSTime();

        // Delete orphaned guild bank right entries before loading the valid ones
        CharacterDatabase.DirectExecute(CharacterStatement(CHAR_DEL_ORPHAN_BANK_RIGHTS));

        //      0        1      2    3        4
        PreparedQueryResult result = CharacterDatabase.Query(CharacterStatement(CHAR_SEL_ALL_BANK_RIGHTS));

        if (!result)
        {
            LOG_WARN("server.loading", ">> Loaded 0 guild bank tab rights. DB table `guild_bank_right` is empty.");
            LOG_INFO("server.loading", " ");
        }
        else
        {
            uint32 count = 0;
            do
            {
                Field* fields = result->Fetch();
                uint32 guildId = fields[0].Get<uint32>();

                if (Guild* guild = GetGuildById(guildId))
                    guild->LoadBankRightFromDB(fields);

                ++count;
            } while (result->NextRow());

            LOG_INFO("server.loading", ">> Loaded {} bank tab rights in {} ms", count, GetMSTimeDiffToNow(oldMSTime));
            LOG_INFO("server.loading", " ");
        }
    }

    // 5. Load all event logs
    LOG_INFO("server.loading", "Loading Guild Event Logs...");
    {
        uint32 oldMSTime = getMSTime();

        CharacterDatabase.DirectExecute(
            CharacterStatement(CHAR_DEL_EXCESS_GUILD_EVENTS, sWorld->getIntConfig(CONFIG_GUILD_EVENT_LOG_COUNT)));

        //          0        1        2          3            4            5        6
        PreparedQueryResult result = CharacterDatabase.Query(CharacterStatement(CHAR_SEL_ALL_GUILD_EVENTS));

        if (!result)
        {
            LOG_WARN("server.loading", ">> Loaded 0 guild event logs. DB table `guild_eventlog` is empty.");
            LOG_INFO("server.loading", " ");
        }
        else
        {
            uint32 count = 0;
            do
            {
                Field* fields = result->Fetch();
                uint32 guildId = fields[0].Get<uint32>();

                if (Guild* guild = GetGuildById(guildId))
                    guild->LoadEventLogFromDB(fields);

                ++count;
            } while (result->NextRow());

            LOG_INFO("server.loading", ">> Loaded {} guild event logs in {} ms", count, GetMSTimeDiffToNow(oldMSTime));
            LOG_INFO("server.loading", " ");
        }
    }

    // 6. Load all bank event logs
    LOG_INFO("server.loading", "Loading Guild Bank Event Logs...");
    {
        uint32 oldMSTime = getMSTime();

        // Remove log entries that exceed the number of allowed entries per guild
        CharacterDatabase.DirectExecute(
            CharacterStatement(CHAR_DEL_EXCESS_BANK_EVENTS, sWorld->getIntConfig(CONFIG_GUILD_BANK_EVENT_LOG_COUNT)));

        //          0        1      2        3          4           5            6               7          8
        PreparedQueryResult result = CharacterDatabase.Query(CharacterStatement(CHAR_SEL_ALL_BANK_EVENTS));

        if (!result)
        {
            LOG_WARN("server.loading", ">> Loaded 0 guild bank event logs. DB table `guild_bank_eventlog` is empty.");
            LOG_INFO("server.loading", " ");
        }
        else
        {
            uint32 count = 0;
            do
            {
                Field* fields = result->Fetch();
                uint32 guildId = fields[0].Get<uint32>();

                if (Guild* guild = GetGuildById(guildId))
                    guild->LoadBankEventLogFromDB(fields);

                ++count;
            } while (result->NextRow());

            LOG_INFO("server.loading", ">> Loaded {} guild bank event logs in {} ms", count, GetMSTimeDiffToNow(oldMSTime));
            LOG_INFO("server.loading", " ");
        }
    }

    // 7. Load all guild bank tabs
    LOG_INFO("server.loading", "Loading Guild Bank Tabs...");
    {
        uint32 oldMSTime = getMSTime();

        // Delete orphaned guild bank tab entries before loading the valid ones
        CharacterDatabase.DirectExecute(CharacterStatement(CHAR_DEL_ORPHAN_BANK_TABS));

        //         0        1      2        3        4
        PreparedQueryResult result = CharacterDatabase.Query(CharacterStatement(CHAR_SEL_ALL_BANK_TABS));

        if (!result)
        {
            LOG_WARN("server.loading", ">> Loaded 0 guild bank tabs. DB table `guild_bank_tab` is empty.");
            LOG_INFO("server.loading", " ");
        }
        else
        {
            uint32 count = 0;
            do
            {
                Field* fields = result->Fetch();
                uint32 guildId = fields[0].Get<uint32>();

                if (Guild* guild = GetGuildById(guildId))
                    guild->LoadBankTabFromDB(fields);

                ++count;
            } while (result->NextRow());

            LOG_INFO("server.loading", ">> Loaded {} guild bank tabs in {} ms", count, GetMSTimeDiffToNow(oldMSTime));
            LOG_INFO("server.loading", " ");
        }
    }

    // 8. Fill all guild bank tabs
    LOG_INFO("server.loading", "Filling bank tabs with items...");
    {
        uint32 oldMSTime = getMSTime();

        // Delete orphan guild bank items
        CharacterDatabase.DirectExecute(CharacterStatement(CHAR_DEL_ORPHAN_BANK_ITEMS));

        //          0            1                2      3         4        5      6             7                 8           9           10
        PreparedQueryResult result = CharacterDatabase.Query(CharacterStatement(CHAR_SEL_ALL_BANK_ITEMS));

        if (!result)
        {
            LOG_WARN("server.loading", ">> Loaded 0 guild bank tab items. DB table `guild_bank_item` or `item_instance` is empty.");
            LOG_INFO("server.loading", " ");
        }
        else
        {
            uint32 count = 0;
            do
            {
                Field* fields = result->Fetch();
                uint32 guildId = fields[11].Get<uint32>();

                if (Guild* guild = GetGuildById(guildId))
                    guild->LoadBankItemFromDB(fields);

                ++count;
            } while (result->NextRow());

            LOG_INFO("server.loading", ">> Loaded {} guild bank tab items in {} ms", count, GetMSTimeDiffToNow(oldMSTime));
            LOG_INFO("server.loading", " ");
        }
    }

    // 9. Validate loaded guild data
    LOG_INFO("server.loading", "Validating data of loaded guilds...");
    {
        uint32 oldMSTime = getMSTime();

        for (GuildContainer::iterator itr = GuildStore.begin(); itr != GuildStore.end();)
        {
            Guild* guild = itr->second;
            ++itr;
            if (guild && !guild->Validate())
                delete guild;
        }

        LOG_INFO("server.loading", ">> Validated data of loaded guilds in {} ms", GetMSTimeDiffToNow(oldMSTime));
        LOG_INFO("server.loading", " ");
    }
}

void GuildMgr::ResetTimes()
{
    for (GuildContainer::const_iterator itr = GuildStore.begin(); itr != GuildStore.end(); ++itr)
        if (Guild* guild = itr->second)
            guild->ResetTimes();

    CharacterDatabase.DirectExecute(CharacterStatement(CHAR_TRU_WITHDRAWALS));
}
