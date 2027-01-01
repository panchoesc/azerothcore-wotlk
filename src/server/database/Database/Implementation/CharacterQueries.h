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
#include <string>

enum AdditionalCharacterStatements : uint32
{
    CHAR_SEL_MAX_PLAYER_GUID = MAX_CHARACTERDATABASE_STATEMENTS,
    CHAR_SEL_MAX_ITEM_GUID,
    CHAR_UPD_CLEAR_ONLINE = 493,
    CHAR_SEL_ACHIEVEMENT_IDS,
    CHAR_SEL_ALL_ADDONS,
    CHAR_SEL_BANNED_ADDONS,
    CHAR_INS_MONEY_LOG,
    CHAR_SEL_ACTIVE_SEASON,
    CHAR_UPD_CHANGE_SEASON,
    CHAR_UPD_SEASON_STATE,
    CHAR_DEL_ALL_ARENA_MEMBERS,
    CHAR_DEL_ALL_ARENA_TEAMS,
    CHAR_DEL_ALL_ARENA_STATS,
    CHAR_DEL_ORPHAN_ARENA_MEMBERS,
    CHAR_SEL_ARENA_TEAMS,
    CHAR_SEL_ARENA_MEMBERS,
    CHAR_SEL_CHARACTER_CACHE,
    CHAR_SEL_CHARACTER_CACHE_ENTRY,
    CHAR_SEL_CALENDAR_EVENTS,
    CHAR_SEL_CALENDAR_INVITES,
    CHAR_SEL_ALL_CHANNELS,
    CHAR_SEL_CHANNEL_BANS,
    CHAR_SEL_CHANNEL_RIGHTS,
    CHAR_DEL_PET_TALENTS,
    CHAR_DEL_INVALID_INVENTORY,
    CHAR_DEL_INVALID_MAIL_ITEMS,
    CHAR_DEL_INVALID_AUCTIONS,
    CHAR_DEL_INVALID_BANK_ITEMS,
    CHAR_SEL_MAX_AUCTION_ID,
    CHAR_SEL_MAX_MAIL_ID,
    CHAR_SEL_MAX_TEAM_ID,
    CHAR_SEL_MAX_FIGHT_ID,
    CHAR_SEL_MAX_SET_ID,
    CHAR_SEL_MAX_GUILD_ID,
    CHAR_SEL_MAX_PET_ID,
    CHAR_SEL_RESERVED_NAMES,
    CHAR_SEL_PROFANITY_NAMES,
    CHAR_SEL_MAX_GROUP_ID,
    CHAR_DEL_LEADERLESS_GROUPS,
    CHAR_DEL_EMPTY_GROUPS,
    CHAR_DEL_ORPHAN_LFG,
    CHAR_SEL_ALL_GROUPS,
    CHAR_DEL_UNGROUPED_MEMBERS,
    CHAR_DEL_MISSING_GROUP_MEMBERS,
    CHAR_SEL_ALL_GROUP_MEMBERS,
    CHAR_DEL_EMPTY_GUILDS,
    CHAR_SEL_ALL_GUILDS,
    CHAR_DEL_ORPHAN_RANKS,
    CHAR_SEL_ALL_RANKS,
    CHAR_DEL_ORPHAN_GUILD_MEMBERS,
    CHAR_DEL_ORPHAN_WITHDRAWALS,
    CHAR_SEL_ALL_GUILD_MEMBERS,
    CHAR_DEL_ORPHAN_BANK_RIGHTS,
    CHAR_SEL_ALL_BANK_RIGHTS,
    CHAR_DEL_EXCESS_GUILD_EVENTS,
    CHAR_SEL_ALL_GUILD_EVENTS,
    CHAR_DEL_EXCESS_BANK_EVENTS,
    CHAR_SEL_ALL_BANK_EVENTS,
    CHAR_DEL_ORPHAN_BANK_TABS,
    CHAR_SEL_ALL_BANK_TABS,
    CHAR_DEL_ORPHAN_BANK_ITEMS,
    CHAR_SEL_ALL_BANK_ITEMS,
    CHAR_TRU_WITHDRAWALS,
    CHAR_SEL_SOCIAL_FLAGS,
    CHAR_DEL_BY_PETITION,
    CHAR_DEL_BY_PETITION_SIGN,
    CHAR_DEL_BINDS_WITHOUT_OWNER,
    CHAR_DEL_EXPIRED_INSTANCES,
    CHAR_DEL_UNBOUND_INSTANCES,
    CHAR_DEL_ORPHAN_CREATURE_RESPAWNS,
    CHAR_DEL_ORPHAN_OBJECT_RESPAWNS,
    CHAR_DEL_ORPHAN_BINDS,
    CHAR_UPD_CORPSE_INSTANCE,
    CHAR_UPD_PLAYER_INSTANCE,
    CHAR_SEL_RESET_TIMES,
    CHAR_DEL_RESET_TIME,
    CHAR_INS_RESET_TIME,
    CHAR_SEL_ALL_INSTANCES,
    CHAR_SEL_ALL_BINDS,
    CHAR_SEL_MAP_INSTANCES,
    CHAR_SEL_MAP_BINDS,
    CHAR_SEL_MAIL_COUNTS,
    CHAR_SEL_RECEIVER_MAIL_COUNT,
    CHAR_SEL_SERVER_MAIL,
    CHAR_SEL_SERVER_MAIL_ITEMS,
    CHAR_SEL_SERVER_MAIL_CONDITIONS,
    CHAR_INS_ENCOUNTER_LOG,
    CHAR_SEL_MAX_INSTANCE_ID,
    CHAR_SEL_ALL_PETITIONS,
    CHAR_SEL_ALL_SIGNATURES,
    CHAR_SEL_MAX_SURVEY_ID,
    CHAR_SEL_WARDEN_ACTIONS,
    CHAR_DEL_MISSING_MAIL_ITEMS,
    CHAR_DEL_ORPHAN_MAIL_ITEMS,
    CHAR_UPD_EMPTY_MAIL,
    CHAR_SEL_WORLD_STATES,
    CHAR_SEL_HIGH_LEVEL_PLAYERS,
    CHAR_UPD_TRANSFER_ACCOUNT,
    CHAR_SEL_DESERTER_DURATION,
    CHAR_DEL_DESERTER_AURA,
    CHAR_SEL_SHORT_DESERTERS,
    CHAR_SEL_ALL_DESERTERS,
    CHAR_DEL_SHORT_DESERTERS,
    CHAR_DEL_ALL_DESERTERS,
    CHAR_SEL_GUILD_RANK_NAMES,
    CHAR_SEL_DELIVERED_MAIL,
    CHAR_SEL_MAIL_DETAIL,
    CHAR_SEL_MAIL_ATTACHMENTS,
    CHAR_SEL_PET_SUMMARY,
    CHAR_SEL_OWNER_PETS,
    CHAR_SEL_PET_NAME,
    CHAR_SEL_QUEST_EXISTS,
    CHAR_SEL_QUEST_COMPLETE,
    CHAR_SEL_LATEST_UPDATE,
    CHAR_SEL_POOL_QUEST,
    CHAR_GUARD_MAIL_ITEM = 668,
    CHAR_GUARD_MAIL_MONEY,
    CHAR_GUARD_GUILD_SLOT,
    CHAR_GUARD_GUILD_FUNDS,
    CHAR_GUARD_AUCTION,
    CHAR_GUARD_ITEM,
    CHAR_DEBIT_GUILD,
    CHAR_CREDIT_GUILD,
    CHAR_GUARD_GUILD_CAP,
    CHAR_GUARD_ONLINE,
    CHAR_CLEAR_MAIL_MONEY,
    CHAR_SEL_MAIL_BALANCES,
    CHAR_STATEMENT_COUNT
};

template<typename... Args>
CharacterDatabasePreparedStatement* CharacterStatement(AdditionalCharacterStatements id, Args const&... args)
{
    auto* statement = CharacterDatabase.GetPreparedStatement(static_cast<CharacterDatabaseStatements>(id));
    if constexpr (sizeof...(Args) > 0)
        statement->SetArguments(args...);

    return statement;
}

// Bind a single array so an empty list is valid and the statement shape stays fixed.
template<typename Range>
std::string CharacterIdArray(Range const& ids)
{
    std::string values = "[";
    for (uint32 id : ids)
    {
        if (values.size() > 1)
            values += ',';

        values += std::to_string(id);
    }

    return values + ']';
}

enum class CharacterAction { Commit, FlushTables };
AC_DATABASE_API void CharacterMaintenance(CharacterAction action);
