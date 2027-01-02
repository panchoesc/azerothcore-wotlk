-- CHAR_DEL_EXPIRED_BANS ASYNC
UPDATE character_banned SET active = 0 WHERE unbandate <= floor(extract(epoch from statement_timestamp()))::bigint AND unbandate <> bandate

-- CHAR_REP_INVENTORY_ITEM ASYNC
WITH new AS (SELECT ?::bigint AS guid, ?::bigint AS bag, ?::smallint AS slot, ?::bigint AS item), gone AS (DELETE FROM character_inventory old USING new WHERE old.item = new.item OR (old.guid = new.guid AND old.bag = new.bag AND old.slot = new.slot) RETURNING 1) INSERT INTO character_inventory (guid, bag, slot, item) SELECT new.guid, new.bag, new.slot, new.item FROM new WHERE (SELECT count(*) FROM gone) >= 0

-- CHAR_UPD_ARENA_TEAM_STATS ASYNC
UPDATE arena_team SET rating = ?, weekGames = ?, weekWins = ?, seasonGames = ?, seasonWins = ?, rank = ? WHERE arenaTeamId = ?

-- CHAR_INS_CHAR_ACTION ASYNC
INSERT INTO character_action (guid, spec, button, action, type) VALUES (?, ?, ?, ?, ?) ON CONFLICT (guid, spec, button) DO UPDATE SET action = excluded.action, type = excluded.type

-- CHAR_SEL_BANNED_ADDONS SYNCH
SELECT id, name, version, floor(extract(epoch from timestamp))::bigint FROM banned_addons
