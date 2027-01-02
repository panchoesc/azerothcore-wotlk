"""From CHAR_DEL_QUEST_POOL_SAVE up to CHAR_DEL_ARENA_TEAM_MEMBER. See ../README.md."""

# What PostgreSQL cannot run yet. Remove a name once characters.postgres.sql has a version of it.
todo = """
CHAR_SEL_CHAR_CREATE_INFO
CHAR_INS_CHARACTER_BAN
CHAR_DEL_CHARACTER_BAN
CHAR_SEL_BANINFO
CHAR_SEL_GUID_BY_NAME_FILTER
CHAR_SEL_CHARACTER
CHAR_INS_CHARACTER_SEASONALQUESTSTATUS
CHAR_REP_MAIL_SERVER_CHARACTER
CHAR_SEL_CHARACTER_SPELLCOOLDOWNS
CHAR_REP_BREW_OF_THE_MONTH
CHAR_DEL_ITEM_BOP_TRADE
CHAR_REP_ITEM_INSTANCE
CHAR_INS_GUILD_MEMBER
CHAR_SEL_GUILD_MEMBER_EXTENDED
CHAR_INS_GUILD_BANK_RIGHT
CHAR_UPD_GUILD_MEMBER_RANK
CHAR_INS_GUILD_MEMBER_WITHDRAW
CHAR_DEL_GUILD_MEMBER_WITHDRAW
CHAR_INS_CHANNEL
CHAR_UPD_CHANNEL
CHAR_UPD_CHANNEL_USAGE
CHAR_DEL_OLD_CHANNELS
CHAR_DEL_OLD_CHANNELS_BANS
CHAR_INS_CHANNEL_BAN
CHAR_REP_ACCOUNT_DATA
CHAR_REP_PLAYER_ACCOUNT_DATA
CHAR_DEL_PETITION_SIGNATURE
""".split()

# Rows for the tables that only these statements use. Shared players, items and guilds are in __init__.py.
rows = {
    "character_banned": [(1, 100, 100, "console", "", 1), (1, 200, 300, "gm", "old", 1),
                         (2, 100, 4294967295, "gm", "", 1)],
}

cases = {
    "CHAR_DEL_EXPIRED_BANS": [()],
    "CHAR_SEL_CHECK_NAME": [("Élène",), ("élène",), ("Nobody",)],
    "CHAR_SEL_SUM_CHARS": [(1,), (4294967295,)],
    # No conflict, the same item elsewhere, another item in an occupied slot, and both at once.
    # Slot 23 is also taken in bag 10 and by player 2. Then the same slot number in two bags, both ways.
    "CHAR_REP_INVENTORY_ITEM": [(1, 0, 25, 13), (1, 0, 26, 13), (1, 0, 26, 14), (1, 0, 23, 11), (2, 0, 23, 12),
                                (1, 10, 26, 16), (1, 10, 23, 17)],
}
