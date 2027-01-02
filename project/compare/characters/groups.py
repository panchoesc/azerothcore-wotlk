"""From CHAR_UPD_ARENA_TEAM_STATS up to CHAR_UPD_CHAR_REMOVE_GHOST. See ../README.md."""

# What PostgreSQL cannot run yet. Remove a name once characters.postgres.sql has a version of it.
todo = """
CHAR_REP_CHARACTER_ARENA_STATS
CHAR_REP_CREATURE_RESPAWN
CHAR_REP_GO_RESPAWN
CHAR_REP_GM_TICKET
CHAR_INS_GM_SURVEY
CHAR_REP_LFG_DATA
CHAR_UPD_REM_AT_LOGIN_FLAG
CHAR_INS_GROUP
CHAR_REP_GROUP_MEMBER
CHAR_UPD_GROUP_LEADER
CHAR_UPD_GROUP_TYPE
CHAR_UPD_GROUP_DIFFICULTY
CHAR_UPD_GROUP_RAID_DIFFICULTY
CHAR_DEL_ALL_GM_TICKETS
CHAR_UPD_DELETE_INFO
CHAR_INS_ADDON
CHAR_UPD_REM_CHARACTER_SOCIAL_FLAGS
CHAR_INS_CHARACTER_SOCIAL
CHAR_SEL_CHAR_DEL_INFO_BY_NAME
CHAR_SEL_CHAR_DEL_INFO_BY_NAME_LIMIT
CHAR_SEL_PINFO_BANS
CHAR_SEL_PINFO_MAILS
CHAR_DEL_GROUP
CHAR_INS_CHAR_SKILL_LANGUAGE
CHAR_UPD_CHAR_INVENTORY_FACTION_CHANGE
""".split()

# Rows for the tables that only these statements use. Shared players, items and guilds are in __init__.py.
rows = {
    "arena_team(arenateamid,name,captainguid,type)": [(1, "Trio", 1, 3)],
    "groups(guid,leaderGuid,lootMethod,looterGuid,lootThreshold,icon1,icon2,icon3,icon4,icon5,icon6,icon7,icon8,"
    "groupType,masterLooterGuid)": [(1, 1, 3, 1, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
                                    (2, 3, 0, 3, 2, 0, 0, 0, 0, 0, 0, 0, 18446744073709551615, 2, 0)],
}

cases = {
    "CHAR_UPD_ARENA_TEAM_STATS": [(65535, 1, 2, 3, 4, 4294967295, 1), (1, 1, 1, 1, 1, 1, 9)],
}
