-- CHAR_DEL_QUEST_POOL_SAVE ASYNC
DELETE FROM pool_quest_save WHERE pool_id = ?

-- CHAR_INS_QUEST_POOL_SAVE ASYNC
INSERT INTO pool_quest_save (pool_id, quest_id) VALUES (?, ?)

-- CHAR_DEL_NONEXISTENT_GUILD_BANK_ITEM ASYNC
DELETE FROM guild_bank_item WHERE guildid = ? AND TabId = ? AND SlotId = ?

-- CHAR_DEL_EXPIRED_BANS ASYNC
UPDATE character_banned SET active = 0 WHERE unbandate <= UNIX_TIMESTAMP() AND unbandate <> bandate

-- CHAR_SEL_DATA_BY_NAME BOTH
SELECT guid, account, name, gender, race, class, level FROM characters WHERE deleteDate IS NULL AND name = ?

-- CHAR_SEL_DATA_BY_GUID BOTH
SELECT guid, account, name, gender, race, class, level FROM characters WHERE deleteDate IS NULL AND guid = ?

-- CHAR_SEL_CHECK_NAME BOTH
SELECT 1 FROM characters WHERE name = ?

-- CHAR_SEL_CHECK_GUID SYNCH
SELECT 1 FROM characters WHERE guid = ?

-- CHAR_SEL_SUM_CHARS BOTH
SELECT COUNT(guid) FROM characters WHERE account = ?

-- CHAR_SEL_CHAR_CREATE_INFO ASYNC
SELECT level, race, class FROM characters WHERE account = ? LIMIT 0, ?

-- CHAR_INS_CHARACTER_BAN ASYNC
INSERT INTO character_banned VALUES (?, UNIX_TIMESTAMP(), UNIX_TIMESTAMP()+?, ?, ?, 1)

-- CHAR_UPD_CHARACTER_BAN ASYNC
UPDATE character_banned SET active = 0 WHERE guid = ? AND active != 0

-- CHAR_DEL_CHARACTER_BAN ASYNC
DELETE cb FROM character_banned cb INNER JOIN characters c ON c.guid = cb.guid WHERE c.account = ?

-- CHAR_SEL_BANINFO SYNCH
SELECT FROM_UNIXTIME(bandate, '%Y-%m-%d %H:%i:%s'), unbandate-bandate, active, unbandate, banreason, bannedby FROM character_banned WHERE guid = ? ORDER BY bandate ASC

-- CHAR_SEL_GUID_BY_NAME_FILTER SYNCH
SELECT guid, name FROM characters WHERE name LIKE CONCAT('%%', ?, '%%')

-- CHAR_SEL_BANINFO_LIST SYNCH
SELECT bandate, unbandate, bannedby, banreason FROM character_banned WHERE guid = ? ORDER BY unbandate

-- CHAR_SEL_BANNED_NAME SYNCH
SELECT characters.name FROM characters, character_banned WHERE character_banned.guid = ? AND character_banned.guid = characters.guid

-- CHAR_SEL_ENUM ASYNC
SELECT c.guid, c.name, c.race, c.class, c.gender, c.skin, c.face, c.hairStyle, c.hairColor, c.facialStyle, c.level, c.zone, c.map, c.position_x, c.position_y, c.position_z, gm.guildid, c.playerFlags, c.at_login, cp.entry, cp.modelid, cp.level, c.equipmentCache, cb.guid, c.extra_flags FROM characters AS c LEFT JOIN character_pet AS cp ON c.guid = cp.owner AND cp.slot = ? LEFT JOIN guild_member AS gm ON c.guid = gm.guid LEFT JOIN character_banned AS cb ON c.guid = cb.guid AND cb.active = 1 WHERE c.account = ? AND c.deleteInfos_Name IS NULL ORDER BY COALESCE(c.order, c.guid)

-- CHAR_SEL_ENUM_DECLINED_NAME ASYNC
SELECT c.guid, c.name, c.race, c.class, c.gender, c.skin, c.face, c.hairStyle, c.hairColor, c.facialStyle, c.level, c.zone, c.map, c.position_x, c.position_y, c.position_z, gm.guildid, c.playerFlags, c.at_login, cp.entry, cp.modelid, cp.level, c.equipmentCache, cb.guid, c.extra_flags, cd.genitive FROM characters AS c LEFT JOIN character_pet AS cp ON c.guid = cp.owner AND cp.slot = ? LEFT JOIN character_declinedname AS cd ON c.guid = cd.guid LEFT JOIN guild_member AS gm ON c.guid = gm.guid LEFT JOIN character_banned AS cb ON c.guid = cb.guid AND cb.active = 1 WHERE c.account = ? AND c.deleteInfos_Name IS NULL ORDER BY COALESCE(c.order, c.guid)

-- CHAR_SEL_FREE_NAME ASYNC
SELECT guid, name, at_login FROM characters WHERE guid = ? AND account = ? AND NOT EXISTS (SELECT NULL FROM characters WHERE name = ?)

-- CHAR_SEL_CHAR_ZONE SYNCH
SELECT zone FROM characters WHERE guid = ?

-- CHAR_SEL_CHARACTER_NAME_DATA SYNCH
SELECT race, class, gender, level FROM characters WHERE guid = ?

-- CHAR_SEL_CHAR_POSITION_XYZ SYNCH
SELECT map, position_x, position_y, position_z FROM characters WHERE guid = ?

-- CHAR_SEL_CHAR_POSITION SYNCH
SELECT position_x, position_y, position_z, orientation, map, taxi_path FROM characters WHERE guid = ?

-- CHAR_DEL_QUEST_STATUS_DAILY ASYNC
DELETE FROM character_queststatus_daily

-- CHAR_DEL_QUEST_STATUS_WEEKLY ASYNC
DELETE FROM character_queststatus_weekly

-- CHAR_DEL_QUEST_STATUS_MONTHLY ASYNC
DELETE FROM character_queststatus_monthly

-- CHAR_DEL_QUEST_STATUS_SEASONAL ASYNC
DELETE FROM character_queststatus_seasonal WHERE event = ?

-- CHAR_DEL_QUEST_STATUS_DAILY_CHAR ASYNC
DELETE FROM character_queststatus_daily WHERE guid = ?

-- CHAR_DEL_QUEST_STATUS_WEEKLY_CHAR ASYNC
DELETE FROM character_queststatus_weekly WHERE guid = ?

-- CHAR_DEL_QUEST_STATUS_MONTHLY_CHAR ASYNC
DELETE FROM character_queststatus_monthly WHERE guid = ?

-- CHAR_DEL_QUEST_STATUS_SEASONAL_CHAR ASYNC
DELETE FROM character_queststatus_seasonal WHERE guid = ?

-- CHAR_DEL_BATTLEGROUND_RANDOM ASYNC
DELETE FROM character_battleground_random

-- CHAR_INS_BATTLEGROUND_RANDOM ASYNC
INSERT INTO character_battleground_random (guid) VALUES (?)

-- CHAR_SEL_CHARACTER ASYNC
SELECT guid, account, name, race, class, gender, level, xp, money, skin, face, hairStyle, hairColor, facialStyle, bankSlots, restState, playerFlags, position_x, position_y, position_z, map, orientation, taximask, cinematic, totaltime, leveltime, rest_bonus, logout_time, is_logout_resting, resettalents_cost, resettalents_time, trans_x, trans_y, trans_z, trans_o, transguid, extra_flags, stable_slots, at_login, zone, online, death_expire_time, taxi_path, instance_mode_mask, arenaPoints, totalHonorPoints, todayHonorPoints, yesterdayHonorPoints, totalKills, todayKills, yesterdayKills, chosenTitle, knownCurrencies, watchedFaction, drunk, health, power1, power2, power3, power4, power5, power6, power7, instance_id, talentGroupsCount, activeTalentGroup, exploredZones, equipmentCache, ammoId, knownTitles, actionBars, grantableLevels, innTriggerId, extraBonusTalentCount, UNIX_TIMESTAMP(creation_date) FROM characters WHERE guid = ?

-- CHAR_SEL_CHARACTER_AURAS ASYNC
SELECT casterGuid, itemGuid, spell, effectMask, recalculateMask, stackCount, amount0, amount1, amount2, base_amount0, base_amount1, base_amount2, maxDuration, remainTime, remainCharges FROM character_aura WHERE guid = ?

-- CHAR_SEL_CHARACTER_SPELL ASYNC
SELECT spell, specMask FROM character_spell WHERE guid = ?

-- CHAR_SEL_CHARACTER_QUESTSTATUS ASYNC
SELECT quest, status, explored, timer, mobcount1, mobcount2, mobcount3, mobcount4, itemcount1, itemcount2, itemcount3, itemcount4, itemcount5, itemcount6, playercount FROM character_queststatus WHERE guid = ? AND status <> 0

-- CHAR_SEL_CHARACTER_DAILYQUESTSTATUS ASYNC
SELECT quest, time FROM character_queststatus_daily WHERE guid = ?

-- CHAR_SEL_CHARACTER_WEEKLYQUESTSTATUS ASYNC
SELECT quest FROM character_queststatus_weekly WHERE guid = ?

-- CHAR_SEL_CHARACTER_MONTHLYQUESTSTATUS ASYNC
SELECT quest FROM character_queststatus_monthly WHERE guid = ?

-- CHAR_SEL_CHARACTER_SEASONALQUESTSTATUS ASYNC
SELECT quest, event FROM character_queststatus_seasonal WHERE guid = ?

-- CHAR_INS_CHARACTER_DAILYQUESTSTATUS ASYNC
INSERT INTO character_queststatus_daily (guid, quest, time) VALUES (?, ?, ?)

-- CHAR_INS_CHARACTER_WEEKLYQUESTSTATUS ASYNC
INSERT INTO character_queststatus_weekly (guid, quest) VALUES (?, ?)

-- CHAR_INS_CHARACTER_MONTHLYQUESTSTATUS ASYNC
INSERT INTO character_queststatus_monthly (guid, quest) VALUES (?, ?)

-- CHAR_INS_CHARACTER_SEASONALQUESTSTATUS ASYNC
INSERT IGNORE INTO character_queststatus_seasonal (guid, quest, event) VALUES (?, ?, ?)

-- CHAR_SEL_CHARACTER_REPUTATION ASYNC
SELECT faction, standing, flags FROM character_reputation WHERE guid = ?

-- CHAR_SEL_CHARACTER_INVENTORY ASYNC
SELECT creatorGuid, giftCreatorGuid, count, duration, charges, flags, enchantments, randomPropertyId, durability, playedTime, text, bag, slot, item, itemEntry FROM character_inventory ci JOIN item_instance ii ON ci.item = ii.guid WHERE ci.guid = ? ORDER BY bag, slot

-- CHAR_SEL_CHARACTER_ACTIONS ASYNC
SELECT a.button, a.action, a.type FROM character_action as a, characters as c WHERE a.guid = c.guid AND a.spec = c.activeTalentGroup AND a.guid = ? ORDER BY button

-- CHAR_SEL_CHARACTER_MAILCOUNT_UNREAD ASYNC
SELECT COUNT(id) FROM mail WHERE receiver = ? AND (checked & 1) = 0 AND deliver_time <= ?

-- CHAR_SEL_CHARACTER_MAILCOUNT_UNREAD_SYNCH SYNCH
SELECT COUNT(id) FROM mail WHERE receiver = ? AND (checked & 1) = 0 AND deliver_time <= ?

-- CHAR_SEL_MAIL_SERVER_CHARACTER ASYNC
SELECT mailId from mail_server_character WHERE guid = ? and mailId = ?

-- CHAR_REP_MAIL_SERVER_CHARACTER ASYNC
REPLACE INTO mail_server_character (guid, mailId) values (?, ?)

-- CHAR_SEL_CHARACTER_SOCIALLIST ASYNC
SELECT friend, flags, note FROM character_social JOIN characters ON characters.guid = character_social.friend WHERE character_social.guid = ? AND deleteinfos_name IS NULL LIMIT 255

-- CHAR_SEL_CHARACTER_HOMEBIND BOTH
SELECT mapId, zoneId, posX, posY, posZ FROM character_homebind WHERE guid = ?

-- CHAR_SEL_CHARACTER_SPELLCOOLDOWNS ASYNC
SELECT spell, item, time, categoryId, categoryEnd FROM character_spell_cooldown WHERE guid = ? AND time > UNIX_TIMESTAMP()

-- CHAR_SEL_CHARACTER_DECLINEDNAMES ASYNC
SELECT genitive, dative, accusative, instrumental, prepositional FROM character_declinedname WHERE guid = ?

-- CHAR_SEL_CHARACTER_ACHIEVEMENTS ASYNC
SELECT achievement, date FROM character_achievement WHERE guid = ?

-- CHAR_SEL_CHARACTER_CRITERIAPROGRESS ASYNC
SELECT criteria, counter, date FROM character_achievement_progress WHERE guid = ?

-- CHAR_SEL_CHARACTER_EQUIPMENTSETS ASYNC
SELECT setguid, setindex, name, iconname, ignore_mask, item0, item1, item2, item3, item4, item5, item6, item7, item8, item9, item10, item11, item12, item13, item14, item15, item16, item17, item18 FROM character_equipmentsets WHERE guid = ? ORDER BY setindex

-- CHAR_SEL_CHARACTER_ENTRY_POINT ASYNC
SELECT joinX, joinY, joinZ, joinO, joinMapId, taxiPath0, taxiPath1, mountSpell FROM character_entry_point WHERE guid = ?

-- CHAR_SEL_CHARACTER_GLYPHS ASYNC
SELECT talentGroup, glyph1, glyph2, glyph3, glyph4, glyph5, glyph6 FROM character_glyphs WHERE guid = ?

-- CHAR_SEL_CHARACTER_TALENTS ASYNC
SELECT spell, specMask FROM character_talent WHERE guid = ?

-- CHAR_SEL_CHARACTER_SKILLS ASYNC
SELECT skill, value, max FROM character_skills WHERE guid = ?

-- CHAR_SEL_CHARACTER_RANDOMBG ASYNC
SELECT guid FROM character_battleground_random WHERE guid = ?

-- CHAR_SEL_CHARACTER_BANNED ASYNC
SELECT guid FROM character_banned WHERE guid = ? AND active = 1

-- CHAR_SEL_CHARACTER_QUESTSTATUSREW ASYNC
SELECT quest FROM character_queststatus_rewarded WHERE guid = ? AND active = 1

-- CHAR_SEL_ACCOUNT_INSTANCELOCKTIMES ASYNC
SELECT instanceId, releaseTime FROM account_instance_times WHERE accountId = ?

-- CHAR_SEL_BREW_OF_THE_MONTH ASYNC
SELECT lastEventId FROM character_brew_of_the_month WHERE guid = ?

-- CHAR_REP_BREW_OF_THE_MONTH ASYNC
REPLACE INTO character_brew_of_the_month (guid, lastEventId) VALUES (?, ?)

-- CHAR_SEL_CHARACTER_ACTIONS_SPEC ASYNC
SELECT button, action, type FROM character_action WHERE guid = ? AND spec = ? ORDER BY button

-- CHAR_SEL_MAILITEMS BOTH
SELECT creatorGuid, giftCreatorGuid, count, duration, charges, flags, enchantments, randomPropertyId, durability, playedTime, text, item_guid, itemEntry, ii.owner_guid, m.id FROM mail_items mi INNER JOIN mail m ON mi.mail_id = m.id LEFT JOIN item_instance ii ON mi.item_guid = ii.guid WHERE m.receiver = ?

-- CHAR_SEL_AUCTION_ITEMS SYNCH
SELECT creatorGuid, giftCreatorGuid, count, duration, charges, flags, enchantments, randomPropertyId, durability, playedTime, text, itemguid, itemEntry FROM auctionhouse ah JOIN item_instance ii ON ah.itemguid = ii.guid

-- CHAR_SEL_AUCTIONS SYNCH
SELECT id, houseid, itemguid, itemEntry, count, itemowner, buyoutprice, time, buyguid, lastbid, startbid, deposit FROM auctionhouse ah INNER JOIN item_instance ii ON ii.guid = ah.itemguid

-- CHAR_INS_AUCTION ASYNC
INSERT INTO auctionhouse (id, houseid, itemguid, itemowner, buyoutprice, time, buyguid, lastbid, startbid, deposit) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_AUCTION ASYNC
DELETE FROM auctionhouse WHERE id = ?

-- CHAR_UPD_AUCTION_BID ASYNC
UPDATE auctionhouse SET buyguid = ?, lastbid = ? WHERE id = ?

-- CHAR_INS_MAIL ASYNC
INSERT INTO mail(id, messageType, stationery, mailTemplateId, sender, receiver, subject, body, has_items, expire_time, deliver_time, money, cod, checked) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_MAIL_BY_ID ASYNC
DELETE FROM mail WHERE id = ?

-- CHAR_INS_MAIL_ITEM ASYNC
INSERT INTO mail_items(mail_id, item_guid, receiver) VALUES (?, ?, ?)

-- CHAR_DEL_MAIL_ITEM ASYNC
DELETE FROM mail_items WHERE item_guid = ?

-- CHAR_DEL_INVALID_MAIL_ITEM ASYNC
DELETE FROM mail_items WHERE item_guid = ?

-- CHAR_SEL_EXPIRED_MAIL SYNCH
SELECT id, messageType, sender, receiver, has_items, expire_time, stationery, checked, mailTemplateId FROM mail WHERE expire_time < ?

-- CHAR_SEL_EXPIRED_MAIL_ITEMS SYNCH
SELECT item_guid, itemEntry, mail_id FROM mail_items mi INNER JOIN item_instance ii ON ii.guid = mi.item_guid LEFT JOIN mail mm ON mi.mail_id = mm.id WHERE mm.id IS NOT NULL AND mm.expire_time < ?

-- CHAR_UPD_MAIL_RETURNED ASYNC
UPDATE mail SET sender = ?, receiver = ?, expire_time = ?, deliver_time = ?, cod = 0, checked = ? WHERE id = ?

-- CHAR_UPD_MAIL_ITEM_RECEIVER ASYNC
UPDATE mail_items SET receiver = ? WHERE item_guid = ?

-- CHAR_UPD_ITEM_OWNER ASYNC
UPDATE item_instance SET owner_guid = ? WHERE guid = ?

-- CHAR_SEL_ITEM_REFUNDS SYNCH
SELECT player_guid, paidMoney, paidExtendedCost FROM item_refund_instance WHERE item_guid = ? AND player_guid = ? LIMIT 1

-- CHAR_SEL_ITEM_BOP_TRADE SYNCH
SELECT allowedPlayers FROM item_soulbound_trade_data WHERE itemGuid = ? LIMIT 1

-- CHAR_DEL_ITEM_BOP_TRADE ASYNC
DELETE FROM item_soulbound_trade_data WHERE itemGuid = ? LIMIT 1

-- CHAR_INS_ITEM_BOP_TRADE ASYNC
INSERT INTO item_soulbound_trade_data VALUES (?, ?)

-- CHAR_REP_INVENTORY_ITEM ASYNC
REPLACE INTO character_inventory (guid, bag, slot, item) VALUES (?, ?, ?, ?)

-- CHAR_REP_ITEM_INSTANCE ASYNC
REPLACE INTO item_instance (itemEntry, owner_guid, creatorGuid, giftCreatorGuid, count, duration, charges, flags, enchantments, randomPropertyId, durability, playedTime, text, guid) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_UPD_ITEM_INSTANCE ASYNC
UPDATE item_instance SET itemEntry = ?, owner_guid = ?, creatorGuid = ?, giftCreatorGuid = ?, count = ?, duration = ?, charges = ?, flags = ?, enchantments = ?, randomPropertyId = ?, durability = ?, playedTime = ?, text = ? WHERE guid = ?

-- CHAR_UPD_ITEM_INSTANCE_ON_LOAD ASYNC
UPDATE item_instance SET duration = ?, flags = ?, durability = ? WHERE guid = ?

-- CHAR_UPD_ITEM_COUNT ASYNC
UPDATE item_instance SET count = ? WHERE guid = ?

-- CHAR_DEL_ITEM_INSTANCE ASYNC
DELETE FROM item_instance WHERE guid = ?

-- CHAR_DEL_ITEM_INSTANCE_BY_OWNER ASYNC
DELETE FROM item_instance WHERE owner_guid = ?

-- CHAR_UPD_GIFT_OWNER ASYNC
UPDATE character_gifts SET guid = ? WHERE item_guid = ?

-- CHAR_DEL_GIFT ASYNC
DELETE FROM character_gifts WHERE item_guid = ?

-- CHAR_SEL_CHARACTER_GIFT_BY_ITEM ASYNC
SELECT entry, flags FROM character_gifts WHERE item_guid = ?

-- CHAR_SEL_ACCOUNT_BY_NAME SYNCH
SELECT account FROM characters WHERE name = ?

-- CHAR_DEL_ACCOUNT_INSTANCE_LOCK_TIMES ASYNC
DELETE FROM account_instance_times WHERE accountId = ?

-- CHAR_INS_ACCOUNT_INSTANCE_LOCK_TIMES ASYNC
INSERT INTO account_instance_times (accountId, instanceId, releaseTime) VALUES (?, ?, ?)

-- CHAR_SEL_MATCH_MAKER_RATING SYNCH
SELECT matchMakerRating, maxMMR  FROM character_arena_stats WHERE guid = ? AND slot = ?

-- CHAR_SEL_CHARACTER_COUNT ASYNC
SELECT account, COUNT(guid) FROM characters WHERE account = ? GROUP BY account

-- CHAR_UPD_NAME_BY_GUID ASYNC
UPDATE characters SET name = ? WHERE guid = ?

-- CHAR_DEL_DECLINED_NAME ASYNC
DELETE FROM character_declinedname WHERE guid = ?

-- CHAR_INS_GUILD ASYNC
INSERT INTO guild (guildid, name, leaderguid, info, motd, createdate, EmblemStyle, EmblemColor, BorderStyle, BorderColor, BackgroundColor, BankMoney) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_GUILD ASYNC
DELETE FROM guild WHERE guildid = ?

-- CHAR_UPD_GUILD_NAME ASYNC
UPDATE guild SET name = ? WHERE guildid = ?

-- CHAR_INS_GUILD_MEMBER ASYNC
INSERT INTO guild_member (guildid, guid, `rank`, pnote, offnote) VALUES (?, ?, ?, ?, ?)

-- CHAR_DEL_GUILD_MEMBER ASYNC
DELETE FROM guild_member WHERE guid = ?

-- CHAR_DEL_GUILD_MEMBERS ASYNC
DELETE FROM guild_member WHERE guildid = ?

-- CHAR_SEL_GUILD_MEMBER_EXTENDED BOTH
SELECT g.guildid, g.name, gr.rname, gm.pnote, gm.offnote FROM guild g JOIN guild_member gm ON g.guildid = gm.guildid JOIN guild_rank gr ON g.guildid = gr.guildid AND gm.`rank` = gr.rid WHERE gm.guid = ?

-- CHAR_INS_GUILD_RANK ASYNC
INSERT INTO guild_rank (guildid, rid, rname, rights, BankMoneyPerDay) VALUES (?, ?, ?, ?, ?)

-- CHAR_DEL_GUILD_RANKS ASYNC
DELETE FROM guild_rank WHERE guildid = ?

-- CHAR_DEL_GUILD_LOWEST_RANK ASYNC
DELETE FROM guild_rank WHERE guildid = ? AND rid >= ?

-- CHAR_INS_GUILD_BANK_TAB ASYNC
INSERT INTO guild_bank_tab (guildid, TabId) VALUES (?, ?)

-- CHAR_DEL_GUILD_BANK_TAB ASYNC
DELETE FROM guild_bank_tab WHERE guildid = ? AND TabId = ?

-- CHAR_DEL_GUILD_BANK_TABS ASYNC
DELETE FROM guild_bank_tab WHERE guildid = ?

-- CHAR_INS_GUILD_BANK_ITEM ASYNC
INSERT INTO guild_bank_item (guildid, TabId, SlotId, item_guid) VALUES (?, ?, ?, ?)

-- CHAR_DEL_GUILD_BANK_ITEM ASYNC
DELETE FROM guild_bank_item WHERE guildid = ? AND TabId = ? AND SlotId = ?

-- CHAR_DEL_GUILD_BANK_ITEMS ASYNC
DELETE FROM guild_bank_item WHERE guildid = ?

-- CHAR_INS_GUILD_BANK_RIGHT ASYNC
INSERT INTO guild_bank_right (guildid, TabId, rid, gbright, SlotPerDay) VALUES (?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE gbright = VALUES(gbright), SlotPerDay = VALUES(SlotPerDay)

-- CHAR_DEL_GUILD_BANK_RIGHTS ASYNC
DELETE FROM guild_bank_right WHERE guildid = ?

-- CHAR_DEL_GUILD_BANK_RIGHTS_FOR_RANK ASYNC
DELETE FROM guild_bank_right WHERE guildid = ? AND rid = ?

-- CHAR_INS_GUILD_BANK_EVENTLOG ASYNC
INSERT INTO guild_bank_eventlog (guildid, LogGuid, TabId, EventType, PlayerGuid, ItemOrMoney, ItemStackCount, DestTabId, TimeStamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_GUILD_BANK_EVENTLOG ASYNC
DELETE FROM guild_bank_eventlog WHERE guildid = ? AND LogGuid = ? AND TabId = ?

-- CHAR_DEL_GUILD_BANK_EVENTLOGS ASYNC
DELETE FROM guild_bank_eventlog WHERE guildid = ?

-- CHAR_INS_GUILD_EVENTLOG ASYNC
INSERT INTO guild_eventlog (guildid, LogGuid, EventType, PlayerGuid1, PlayerGuid2, NewRank, TimeStamp) VALUES (?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_GUILD_EVENTLOG ASYNC
DELETE FROM guild_eventlog WHERE guildid = ? AND LogGuid = ?

-- CHAR_DEL_GUILD_EVENTLOGS ASYNC
DELETE FROM guild_eventlog WHERE guildid = ?

-- CHAR_UPD_GUILD_MEMBER_PNOTE ASYNC
UPDATE guild_member SET pnote = ? WHERE guid = ?

-- CHAR_UPD_GUILD_MEMBER_OFFNOTE ASYNC
UPDATE guild_member SET offnote = ? WHERE guid = ?

-- CHAR_UPD_GUILD_MEMBER_RANK ASYNC
UPDATE guild_member SET `rank` = ? WHERE guid = ?

-- CHAR_UPD_GUILD_MOTD ASYNC
UPDATE guild SET motd = ? WHERE guildid = ?

-- CHAR_UPD_GUILD_INFO ASYNC
UPDATE guild SET info = ? WHERE guildid = ?

-- CHAR_UPD_GUILD_LEADER ASYNC
UPDATE guild SET leaderguid = ? WHERE guildid = ?

-- CHAR_UPD_GUILD_RANK_NAME ASYNC
UPDATE guild_rank SET rname = ? WHERE rid = ? AND guildid = ?

-- CHAR_UPD_GUILD_RANK_RIGHTS ASYNC
UPDATE guild_rank SET rights = ? WHERE rid = ? AND guildid = ?

-- CHAR_UPD_GUILD_EMBLEM_INFO ASYNC
UPDATE guild SET EmblemStyle = ?, EmblemColor = ?, BorderStyle = ?, BorderColor = ?, BackgroundColor = ? WHERE guildid = ?

-- CHAR_UPD_GUILD_BANK_TAB_INFO ASYNC
UPDATE guild_bank_tab SET TabName = ?, TabIcon = ? WHERE guildid = ? AND TabId = ?

-- CHAR_UPD_GUILD_BANK_MONEY ASYNC
UPDATE guild SET BankMoney = ? WHERE guildid = ?

-- CHAR_UPD_GUILD_BANK_EVENTLOG_TAB ASYNC
UPDATE guild_bank_eventlog SET TabId = ? WHERE guildid = ? AND TabId = ? AND LogGuid = ?

-- CHAR_UPD_GUILD_RANK_BANK_MONEY ASYNC
UPDATE guild_rank SET BankMoneyPerDay = ? WHERE rid = ? AND guildid = ?

-- CHAR_UPD_GUILD_BANK_TAB_TEXT ASYNC
UPDATE guild_bank_tab SET TabText = ? WHERE guildid = ? AND TabId = ?

-- CHAR_INS_GUILD_MEMBER_WITHDRAW ASYNC
INSERT INTO guild_member_withdraw (guid, tab0, tab1, tab2, tab3, tab4, tab5, money) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE tab0 = VALUES (tab0), tab1 = VALUES (tab1), tab2 = VALUES (tab2), tab3 = VALUES (tab3), tab4 = VALUES (tab4), tab5 = VALUES (tab5)

-- CHAR_DEL_GUILD_MEMBER_WITHDRAW ASYNC
TRUNCATE guild_member_withdraw

-- CHAR_SEL_CHAR_DATA_FOR_GUILD SYNCH
SELECT name, level, class, gender, zone, account FROM characters WHERE guid = ?

-- CHAR_INS_CHANNEL ASYNC
INSERT INTO channels(channelId, name, team, announce, lastUsed) VALUES (?, ?, ?, ?, UNIX_TIMESTAMP())

-- CHAR_UPD_CHANNEL ASYNC
UPDATE channels SET announce = ?, password = ?, lastUsed = UNIX_TIMESTAMP() WHERE channelId = ?

-- CHAR_DEL_CHANNEL ASYNC
DELETE FROM channels WHERE name = ? AND team = ?

-- CHAR_UPD_CHANNEL_USAGE ASYNC
UPDATE channels SET lastUsed = UNIX_TIMESTAMP() WHERE channelId = ?

-- CHAR_DEL_OLD_CHANNELS ASYNC
DELETE FROM channels WHERE lastUsed + ? < UNIX_TIMESTAMP()

-- CHAR_DEL_OLD_CHANNELS_BANS ASYNC
DELETE cb.* FROM channels_bans cb LEFT JOIN channels cn ON cb.channelId=cn.channelId WHERE cn.channelId IS NULL OR cb.banTime <= UNIX_TIMESTAMP()

-- CHAR_INS_CHANNEL_BAN ASYNC
REPLACE INTO channels_bans VALUES (?, ?, ?)

-- CHAR_DEL_CHANNEL_BAN ASYNC
DELETE FROM channels_bans WHERE channelId = ? AND playerGUID = ?

-- CHAR_UPD_EQUIP_SET ASYNC
UPDATE character_equipmentsets SET name=?, iconname=?, ignore_mask=?, item0=?, item1=?, item2=?, item3=?, item4=?, item5=?, item6=?, item7=?, item8=?, item9=?, item10=?, item11=?, item12=?, item13=?, item14=?, item15=?, item16=?, item17=?, item18=? WHERE guid=? AND setguid=? AND setindex=?

-- CHAR_INS_EQUIP_SET ASYNC
INSERT INTO character_equipmentsets (guid, setguid, setindex, name, iconname, ignore_mask, item0, item1, item2, item3, item4, item5, item6, item7, item8, item9, item10, item11, item12, item13, item14, item15, item16, item17, item18) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_EQUIP_SET ASYNC
DELETE FROM character_equipmentsets WHERE setguid=?

-- CHAR_INS_AURA ASYNC
INSERT INTO character_aura (guid, casterGuid, itemGuid, spell, effectMask, recalculateMask, stackcount, amount0, amount1, amount2, base_amount0, base_amount1, base_amount2, maxDuration, remainTime, remainCharges) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_SEL_ACCOUNT_DATA ASYNC
SELECT type, time, data FROM account_data WHERE accountId = ?

-- CHAR_REP_ACCOUNT_DATA ASYNC
REPLACE INTO account_data (accountId, type, time, data) VALUES (?, ?, ?, ?)

-- CHAR_DEL_ACCOUNT_DATA ASYNC
DELETE FROM account_data WHERE accountId = ?

-- CHAR_SEL_PLAYER_ACCOUNT_DATA ASYNC
SELECT type, time, data FROM character_account_data WHERE guid = ?

-- CHAR_REP_PLAYER_ACCOUNT_DATA ASYNC
REPLACE INTO character_account_data(guid, type, time, data) VALUES (?, ?, ?, ?)

-- CHAR_DEL_PLAYER_ACCOUNT_DATA ASYNC
DELETE FROM character_account_data WHERE guid = ?

-- CHAR_SEL_TUTORIALS ASYNC
SELECT tut0, tut1, tut2, tut3, tut4, tut5, tut6, tut7 FROM account_tutorial WHERE accountId = ?

-- CHAR_SEL_HAS_TUTORIALS SYNCH
SELECT 1 FROM account_tutorial WHERE accountId = ?

-- CHAR_INS_TUTORIALS ASYNC
INSERT INTO account_tutorial(tut0, tut1, tut2, tut3, tut4, tut5, tut6, tut7, accountId) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_UPD_TUTORIALS ASYNC
UPDATE account_tutorial SET tut0 = ?, tut1 = ?, tut2 = ?, tut3 = ?, tut4 = ?, tut5 = ?, tut6 = ?, tut7 = ? WHERE accountId = ?

-- CHAR_DEL_TUTORIALS ASYNC
DELETE FROM account_tutorial WHERE accountId = ?

-- CHAR_INS_INSTANCE_SAVE ASYNC
INSERT INTO instance (id, map, resettime, difficulty, completedEncounters, data) VALUES (?, ?, ?, ?, ?, ?)

-- CHAR_UPD_INSTANCE_SAVE_DATA ASYNC
UPDATE instance SET data=? WHERE id=?

-- CHAR_UPD_INSTANCE_SAVE_ENCOUNTERMASK ASYNC
UPDATE instance SET completedEncounters=? WHERE id=?

-- CHAR_DEL_GAME_EVENT_SAVE ASYNC
DELETE FROM game_event_save WHERE eventEntry = ?

-- CHAR_INS_GAME_EVENT_SAVE ASYNC
INSERT INTO game_event_save (eventEntry, state, next_start) VALUES (?, ?, ?)

-- CHAR_DEL_ALL_GAME_EVENT_CONDITION_SAVE ASYNC
DELETE FROM game_event_condition_save WHERE eventEntry = ?

-- CHAR_DEL_GAME_EVENT_CONDITION_SAVE ASYNC
DELETE FROM game_event_condition_save WHERE eventEntry = ? AND condition_id = ?

-- CHAR_INS_GAME_EVENT_CONDITION_SAVE ASYNC
INSERT INTO game_event_condition_save (eventEntry, condition_id, done) VALUES (?, ?, ?)

-- CHAR_SEL_GAME_EVENT_CONDITION_SAVE_DATA SYNCH
SELECT eventEntry, condition_id, done FROM game_event_condition_save

-- CHAR_SEL_GAME_EVENT_SAVE_DATA SYNCH
SELECT eventEntry, state, next_start FROM game_event_save

-- CHAR_DEL_ALL_PETITION_SIGNATURES ASYNC
DELETE FROM petition_sign WHERE playerguid = ?

-- CHAR_DEL_PETITION_SIGNATURE ASYNC
DELETE ps FROM petition_sign ps INNER JOIN petition p ON p.petition_id = ps.petition_id WHERE ps.playerguid = ? AND p.type = ?

-- CHAR_INS_ARENA_TEAM ASYNC
INSERT INTO arena_team (arenaTeamId, name, captainGuid, type, rating, backgroundColor, emblemStyle, emblemColor, borderStyle, borderColor) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_INS_ARENA_TEAM_MEMBER ASYNC
INSERT INTO arena_team_member (arenaTeamId, guid, weekGames, weekWins, seasonGames, seasonWins, personalRating) VALUES (?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_ARENA_TEAM ASYNC
DELETE FROM arena_team WHERE arenaTeamId = ?

-- CHAR_DEL_ARENA_TEAM_MEMBERS ASYNC
DELETE FROM arena_team_member WHERE arenaTeamId = ?

-- CHAR_UPD_ARENA_TEAM_CAPTAIN ASYNC
UPDATE arena_team SET captainGuid = ? WHERE arenaTeamId = ?

-- CHAR_DEL_ARENA_TEAM_MEMBER ASYNC
DELETE FROM arena_team_member WHERE arenaTeamId = ? AND guid = ?

-- CHAR_UPD_ARENA_TEAM_STATS ASYNC
UPDATE arena_team SET rating = ?, weekGames = ?, weekWins = ?, seasonGames = ?, seasonWins = ?, `rank` = ? WHERE arenaTeamId = ?

-- CHAR_UPD_ARENA_TEAM_MEMBER ASYNC
UPDATE arena_team_member SET personalRating = ?, weekGames = ?, weekWins = ?, seasonGames = ?, seasonWins = ? WHERE arenaTeamId = ? AND guid = ?

-- CHAR_REP_CHARACTER_ARENA_STATS ASYNC
REPLACE INTO character_arena_stats (guid, slot, matchMakerRating, maxMMR) VALUES (?, ?, ?, ?)

-- CHAR_SEL_PLAYER_ARENA_TEAMS SYNCH
SELECT arena_team_member.arenaTeamId FROM arena_team_member JOIN arena_team ON arena_team_member.arenaTeamId = arena_team.arenaTeamId WHERE guid = ?

-- CHAR_UPD_ARENA_TEAM_NAME ASYNC
UPDATE arena_team SET name = ? WHERE arenaTeamId = ?

-- CHAR_UPD_ARENA_TEAM_EMBLEM ASYNC
UPDATE arena_team SET backgroundColor = ?, emblemStyle = ?, emblemColor = ?, borderStyle = ?, borderColor = ? WHERE arenaTeamId = ?

-- CHAR_INS_PLAYER_ENTRY_POINT ASYNC
INSERT INTO character_entry_point (guid, joinX, joinY, joinZ, joinO, joinMapId, taxiPath0, taxiPath1, mountSpell) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_PLAYER_ENTRY_POINT ASYNC
DELETE FROM character_entry_point WHERE guid = ?

-- CHAR_INS_PLAYER_HOMEBIND ASYNC
INSERT INTO character_homebind (guid, mapId, zoneId, posX, posY, posZ) VALUES (?, ?, ?, ?, ?, ?)

-- CHAR_UPD_PLAYER_HOMEBIND ASYNC
UPDATE character_homebind SET mapId = ?, zoneId = ?, posX = ?, posY = ?, posZ = ? WHERE guid = ?

-- CHAR_DEL_PLAYER_HOMEBIND ASYNC
DELETE FROM character_homebind WHERE guid = ?

-- CHAR_SEL_CORPSES SYNCH
SELECT posX, posY, posZ, orientation, mapId, displayId, itemCache, bytes1, bytes2, guildId, flags, dynFlags, time, corpseType, instanceId, phaseMask, guid FROM corpse WHERE mapId = ? AND instanceId = ?

-- CHAR_INS_CORPSE ASYNC
INSERT INTO corpse (guid, posX, posY, posZ, orientation, mapId, displayId, itemCache, bytes1, bytes2, guildId, flags, dynFlags, time, corpseType, instanceId, phaseMask) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_CORPSE ASYNC
DELETE FROM corpse WHERE guid = ?

-- CHAR_DEL_CORPSES_FROM_MAP ASYNC
DELETE FROM corpse WHERE mapId = ? AND instanceId = ?

-- CHAR_SEL_CORPSE_LOCATION ASYNC
SELECT mapId, posX, posY, posZ, orientation FROM corpse WHERE guid = ?

-- CHAR_SEL_CREATURE_RESPAWNS SYNCH
SELECT guid, respawnTime FROM creature_respawn WHERE mapId = ? AND instanceId = ?

-- CHAR_REP_CREATURE_RESPAWN ASYNC
REPLACE INTO creature_respawn (guid, respawnTime, mapId, instanceId) VALUES (?, ?, ?, ?)

-- CHAR_DEL_CREATURE_RESPAWN ASYNC
DELETE FROM creature_respawn WHERE guid = ? AND mapId = ? AND instanceId = ?

-- CHAR_DEL_CREATURE_RESPAWN_BY_INSTANCE ASYNC
DELETE FROM creature_respawn WHERE mapId = ? AND instanceId = ?

-- CHAR_SEL_GO_RESPAWNS SYNCH
SELECT guid, respawnTime FROM gameobject_respawn WHERE mapId = ? AND instanceId = ?

-- CHAR_REP_GO_RESPAWN ASYNC
REPLACE INTO gameobject_respawn (guid, respawnTime, mapId, instanceId) VALUES (?, ?, ?, ?)

-- CHAR_DEL_GO_RESPAWN ASYNC
DELETE FROM gameobject_respawn WHERE guid = ? AND mapId = ? AND instanceId = ?

-- CHAR_DEL_GO_RESPAWN_BY_INSTANCE ASYNC
DELETE FROM gameobject_respawn WHERE mapId = ? AND instanceId = ?

-- CHAR_SEL_GM_TICKETS SYNCH
SELECT id, type, playerGuid, name, description, createTime, mapId, posX, posY, posZ, lastModifiedTime, closedBy, assignedTo, comment, response, completed, escalated, viewed, needMoreHelp, resolvedBy FROM gm_ticket

-- CHAR_REP_GM_TICKET ASYNC
REPLACE INTO gm_ticket (id, type, playerGuid, name, description, createTime, mapId, posX, posY, posZ, lastModifiedTime, closedBy, assignedTo, comment, response, completed, escalated, viewed, needMoreHelp, resolvedBy) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_GM_TICKET ASYNC
DELETE FROM gm_ticket WHERE id = ?

-- CHAR_DEL_PLAYER_GM_TICKETS ASYNC
DELETE FROM gm_ticket WHERE playerGuid = ?

-- CHAR_UPD_PLAYER_GM_TICKETS_ON_CHAR_DELETION ASYNC
UPDATE gm_ticket SET type = 2 WHERE playerGuid = ?

-- CHAR_INS_GM_SURVEY ASYNC
INSERT INTO gm_survey (guid, surveyId, mainSurvey, comment, createTime) VALUES (?, ?, ?, ?, UNIX_TIMESTAMP(NOW()))

-- CHAR_INS_GM_SUBSURVEY ASYNC
INSERT INTO gm_subsurvey (surveyId, questionId, answer, answerComment) VALUES (?, ?, ?, ?)

-- CHAR_INS_LAG_REPORT ASYNC
INSERT INTO lag_reports (guid, lagType, mapId, posX, posY, posZ, latency, createTime) VALUES (?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_REP_LFG_DATA ASYNC
REPLACE INTO lfg_data (guid, dungeon, state) VALUES (?, ?, ?)

-- CHAR_DEL_LFG_DATA ASYNC
DELETE FROM lfg_data WHERE guid = ?

-- CHAR_INS_CHARACTER ASYNC
INSERT INTO characters (guid, account, name, race, class, gender, level, xp, money, skin, face, hairStyle, hairColor, facialStyle, bankSlots, restState, playerFlags, map, instance_id, instance_mode_mask, position_x, position_y, position_z, orientation, trans_x, trans_y, trans_z, trans_o, transguid, taximask, cinematic, totaltime, leveltime, rest_bonus, logout_time, is_logout_resting, resettalents_cost, resettalents_time, extra_flags, stable_slots, at_login, zone, death_expire_time, taxi_path, arenaPoints, totalHonorPoints, todayHonorPoints, yesterdayHonorPoints, totalKills, todayKills, yesterdayKills, chosenTitle, knownCurrencies, watchedFaction, drunk, health, power1, power2, power3, power4, power5, power6, power7, latency, talentGroupsCount, activeTalentGroup, exploredZones, equipmentCache, ammoId, knownTitles, actionBars, grantableLevels, innTriggerId, extraBonusTalentCount) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, ?)

-- CHAR_UPD_CHARACTER ASYNC
UPDATE characters SET name=?,race=?,class=?,gender=?,level=?,xp=?,money=?,skin=?,face=?,hairStyle=?,hairColor=?,facialStyle=?,bankSlots=?,restState=?,playerFlags=?,map=?,instance_id=?,instance_mode_mask=?,position_x=?,position_y=?,position_z=?,orientation=?,trans_x=?,trans_y=?,trans_z=?,trans_o=?,transguid=?,taximask=?,cinematic=?,totaltime=?,leveltime=?,rest_bonus=?,logout_time=?,is_logout_resting=?,resettalents_cost=?,resettalents_time=?,extra_flags=?,stable_slots=?,at_login=?,zone=?,death_expire_time=?,taxi_path=?,arenaPoints=?,totalHonorPoints=?,todayHonorPoints=?,yesterdayHonorPoints=?,totalKills=?,todayKills=?,yesterdayKills=?,chosenTitle=?,knownCurrencies=?,watchedFaction=?,drunk=?,health=?,power1=?,power2=?,power3=?,power4=?,power5=?,power6=?,power7=?,latency=?,talentGroupsCount=?,activeTalentGroup=?,exploredZones=?,equipmentCache=?,ammoId=?,knownTitles=?,actionBars=?,grantableLevels=?,innTriggerId=?,extraBonusTalentCount=?,online=? WHERE guid=?

-- CHAR_UPD_ADD_AT_LOGIN_FLAG ASYNC
UPDATE characters SET at_login = at_login | ? WHERE guid = ?

-- CHAR_UPD_REM_AT_LOGIN_FLAG ASYNC
UPDATE characters set at_login = at_login & ~ ? WHERE guid = ?

-- CHAR_UPD_ALL_AT_LOGIN_FLAGS ASYNC
UPDATE characters SET at_login = at_login | ?

-- CHAR_INS_BUG_REPORT ASYNC
INSERT INTO bugreport (type, content) VALUES(?, ?)

-- CHAR_INS_SPAM_REPORT ASYNC
INSERT INTO spam_reports (SpamType, SpammerGuid, Unk1, MailIdOrMessageType, ChannelId, SecondsSinceMessage, Description, Time) VALUES (?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_UPD_PETITION_NAME ASYNC
UPDATE petition SET name = ? WHERE petition_id = ?

-- CHAR_INS_PETITION_SIGNATURE ASYNC
INSERT INTO petition_sign (ownerguid, petition_id, playerguid, player_account) VALUES (?, ?, ?, ?)

-- CHAR_UPD_ACCOUNT_ONLINE ASYNC
UPDATE characters SET online = 0 WHERE account = ?

-- CHAR_INS_GROUP ASYNC
INSERT INTO `groups` (guid, leaderGuid, lootMethod, looterGuid, lootThreshold, icon1, icon2, icon3, icon4, icon5, icon6, icon7, icon8, groupType, difficulty, raidDifficulty, masterLooterGuid) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_REP_GROUP_MEMBER ASYNC
REPLACE INTO group_member (guid, memberGuid, memberFlags, subgroup, roles) VALUES(?, ?, ?, ?, ?)

-- CHAR_DEL_GROUP_MEMBER ASYNC
DELETE FROM group_member WHERE memberGuid = ? AND guid = ?

-- CHAR_UPD_GROUP_LEADER ASYNC
UPDATE `groups` SET leaderGuid = ? WHERE guid = ?

-- CHAR_UPD_GROUP_TYPE ASYNC
UPDATE `groups` SET groupType = ? WHERE guid = ?

-- CHAR_UPD_GROUP_MEMBER_SUBGROUP ASYNC
UPDATE group_member SET subgroup = ? WHERE memberGuid = ?

-- CHAR_UPD_GROUP_MEMBER_FLAG ASYNC
UPDATE group_member SET memberFlags = ? WHERE memberGuid = ?

-- CHAR_UPD_GROUP_DIFFICULTY ASYNC
UPDATE `groups` SET difficulty = ? WHERE guid = ?

-- CHAR_UPD_GROUP_RAID_DIFFICULTY ASYNC
UPDATE `groups` SET raidDifficulty = ? WHERE guid = ?

-- CHAR_DEL_ALL_GM_TICKETS ASYNC
TRUNCATE TABLE gm_ticket

-- CHAR_DEL_INVALID_SPELL_TALENTS ASYNC
DELETE FROM character_talent WHERE spell = ?

-- CHAR_DEL_INVALID_SPELL_SPELLS ASYNC
DELETE FROM character_spell WHERE spell = ?

-- CHAR_UPD_DELETE_INFO ASYNC
UPDATE characters SET deleteInfos_Name = name, deleteInfos_Account = account, deleteDate = UNIX_TIMESTAMP(), name = '', account = 0 WHERE guid = ?

-- CHAR_UDP_RESTORE_DELETE_INFO ASYNC
UPDATE characters SET name = ?, account = ?, deleteDate = NULL, deleteInfos_Name = NULL, deleteInfos_Account = NULL WHERE deleteDate IS NOT NULL AND guid = ?

-- CHAR_UPD_ZONE ASYNC
UPDATE characters SET zone = ? WHERE guid = ?

-- CHAR_UPD_LEVEL ASYNC
UPDATE characters SET level = ?, xp = 0 WHERE guid = ?

-- CHAR_UPD_XP_ACCUMULATIVE ASYNC
UPDATE characters SET  xp = xp + ? WHERE guid = ?

-- CHAR_DEL_INVALID_ACHIEV_PROGRESS_CRITERIA ASYNC
DELETE FROM character_achievement_progress WHERE criteria = ?

-- CHAR_DEL_INVALID_ACHIEVMENT ASYNC
DELETE FROM character_achievement WHERE achievement = ?

-- CHAR_INS_ADDON ASYNC
INSERT IGNORE INTO addons (name, crc) VALUES (?, ?)

-- CHAR_DEL_INVALID_PET_SPELL ASYNC
DELETE FROM pet_spell WHERE spell = ?

-- CHAR_UPD_GLOBAL_INSTANCE_RESETTIME ASYNC
UPDATE instance_reset SET resettime = ? WHERE mapid = ? AND difficulty = ? AND resettime < ?

-- CHAR_UPD_CHAR_ONLINE ASYNC
UPDATE characters SET online = 1 WHERE guid = ?

-- CHAR_UPD_CHAR_NAME_AT_LOGIN ASYNC
UPDATE characters set name = ?, at_login = ? WHERE guid = ?

-- CHAR_UPD_WORLDSTATE ASYNC
UPDATE worldstates SET value = ? WHERE entry = ?

-- CHAR_INS_WORLDSTATE ASYNC
INSERT INTO worldstates (entry, value) VALUES (?, ?)

-- CHAR_DEL_CHAR_INSTANCE_BY_INSTANCE ASYNC
DELETE FROM character_instance WHERE instance = ?

-- CHAR_DEL_CHAR_INSTANCE_BY_INSTANCE_NOT_EXTENDED ASYNC
DELETE FROM character_instance WHERE instance = ? AND extended = 0

-- CHAR_UPD_CHAR_INSTANCE_SET_NOT_EXTENDED ASYNC
UPDATE character_instance SET extended = 0 WHERE instance = ?

-- CHAR_DEL_CHAR_INSTANCE_BY_INSTANCE_GUID ASYNC
DELETE FROM character_instance WHERE guid = ? AND instance = ?

-- CHAR_UPD_CHAR_INSTANCE ASYNC
UPDATE character_instance SET instance = ?, permanent = ?, extended = 0 WHERE guid = ? AND instance = ?

-- CHAR_UPD_CHAR_INSTANCE_EXTENDED ASYNC
UPDATE character_instance SET extended = ? WHERE guid = ? AND instance = ?

-- CHAR_INS_CHAR_INSTANCE ASYNC
INSERT INTO character_instance (guid, instance, permanent, extended) VALUES (?, ?, ?, 0)

-- CHAR_INS_ARENA_LOG_FIGHT ASYNC
INSERT INTO log_arena_fights VALUES (?, NOW(), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_INS_ARENA_LOG_MEMBERSTATS ASYNC
INSERT INTO log_arena_memberstats VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_UPD_GENDER_AND_APPEARANCE ASYNC
UPDATE characters SET gender = ?, skin = ?, face = ?, hairStyle = ?, hairColor = ?, facialStyle = ? WHERE guid = ?

-- CHAR_DEL_CHARACTER_SKILL ASYNC
DELETE FROM character_skills WHERE guid = ? AND skill = ?

-- CHAR_UPD_ADD_CHARACTER_SOCIAL_FLAGS ASYNC
UPDATE character_social SET flags = flags | ? WHERE guid = ? AND friend = ?

-- CHAR_UPD_REM_CHARACTER_SOCIAL_FLAGS ASYNC
UPDATE character_social SET flags = flags & ~ ? WHERE guid = ? AND friend = ?

-- CHAR_INS_CHARACTER_SOCIAL ASYNC
REPLACE INTO character_social (guid, friend, flags) VALUES (?, ?, ?)

-- CHAR_DEL_CHARACTER_SOCIAL ASYNC
DELETE FROM character_social WHERE guid = ? AND friend = ?

-- CHAR_UPD_CHARACTER_SOCIAL_NOTE ASYNC
UPDATE character_social SET note = ? WHERE guid = ? AND friend = ?

-- CHAR_UPD_CHARACTER_POSITION ASYNC
UPDATE characters SET position_x = ?, position_y = ?, position_z = ?, orientation = ?, map = ?, zone = ?, trans_x = 0, trans_y = 0, trans_z = 0, transguid = 0, taxi_path = '', cinematic = 1 WHERE guid = ?

-- CHAR_SEL_CHARACTER_AURA_FROZEN ASYNC
SELECT characters.name FROM characters LEFT JOIN character_aura ON (characters.guid = character_aura.guid) WHERE character_aura.spell = 9454

-- CHAR_SEL_CHARACTER_ONLINE SYNCH
SELECT name, account, map, zone FROM characters WHERE online > 0

-- CHAR_SEL_CHAR_DEL_INFO_BY_GUID SYNCH
SELECT guid, deleteInfos_Name, deleteInfos_Account, deleteDate, level FROM characters WHERE deleteDate IS NOT NULL AND guid = ?

-- CHAR_SEL_CHAR_DEL_INFO_BY_NAME SYNCH
SELECT guid, deleteInfos_Name, deleteInfos_Account, deleteDate, level FROM characters WHERE deleteDate IS NOT NULL AND deleteInfos_Name LIKE CONCAT('%%', ?, '%%') ORDER BY deleteDate DESC

-- CHAR_SEL_CHAR_DEL_INFO_BY_NAME_LIMIT SYNCH
SELECT guid, deleteInfos_Name, deleteInfos_Account, deleteDate, level FROM characters WHERE deleteDate IS NOT NULL AND deleteInfos_Name LIKE CONCAT('%%', ?, '%%') ORDER BY deleteDate DESC LIMIT 51

-- CHAR_SEL_CHAR_DEL_INFO SYNCH
SELECT guid, deleteInfos_Name, deleteInfos_Account, deleteDate, level FROM characters WHERE deleteDate IS NOT NULL ORDER BY deleteDate DESC LIMIT 51

-- CHAR_SEL_CHARS_BY_ACCOUNT_ID SYNCH
SELECT guid FROM characters WHERE account = ?

-- CHAR_SEL_ACCOUNT_INFO_CHARS SYNCH
SELECT guid, name, level, race, class, online FROM characters WHERE account = ? AND deleteDate IS NULL ORDER BY level DESC, name ASC

-- CHAR_SEL_CHAR_PINFO SYNCH
SELECT totaltime, level, money, account, race, class, map, zone, gender, health, playerFlags FROM characters WHERE guid = ?

-- CHAR_SEL_PINFO_BANS SYNCH
SELECT unbandate, bandate = unbandate, bannedby, banreason FROM character_banned WHERE guid = ? AND active ORDER BY bandate ASC LIMIT 1

-- CHAR_SEL_PINFO_MAILS SYNCH
SELECT SUM(CASE WHEN (checked & 1) THEN 1 ELSE 0 END) AS 'readmail', COUNT(*) AS 'totalmail' FROM mail WHERE `receiver` = ?

-- CHAR_SEL_PINFO_XP SYNCH
SELECT a.xp, b.guid FROM characters a LEFT JOIN guild_member b ON a.guid = b.guid WHERE a.guid = ?

-- CHAR_SEL_CHAR_HOMEBIND SYNCH
SELECT mapId, zoneId, posX, posY, posZ FROM character_homebind WHERE guid = ?

-- CHAR_SEL_CHAR_GUID_NAME_BY_ACC SYNCH
SELECT guid, name FROM characters WHERE account = ?

-- CHAR_SEL_POOL_QUEST_SAVE SYNCH
SELECT quest_id FROM pool_quest_save WHERE pool_id = ?

-- CHAR_SEL_CHARACTER_AT_LOGIN SYNCH
SELECT at_login FROM characters WHERE guid = ?

-- CHAR_SEL_CHAR_CLASS_LVL_AT_LOGIN SYNCH
SELECT class, level, at_login, knownTitles FROM characters WHERE guid = ?

-- CHAR_SEL_CHAR_CUSTOMIZE_INFO ASYNC
SELECT name, race, class, gender, at_login FROM characters WHERE guid = ?

-- CHAR_SEL_CHAR_RACE_OR_FACTION_CHANGE_INFOS ASYNC
SELECT at_login, knownTitles, money FROM characters WHERE guid = ?

-- CHAR_SEL_CHAR_AT_LOGIN_TITLES_MONEY SYNCH
SELECT at_login, knownTitles, money FROM characters WHERE guid = ?

-- CHAR_SEL_CHAR_COD_ITEM_MAIL SYNCH
SELECT id, messageType, mailTemplateId, sender, subject, body, money, has_items FROM mail WHERE receiver = ? AND has_items <> 0 AND cod <> 0

-- CHAR_SEL_CHAR_SOCIAL SYNCH
SELECT DISTINCT guid FROM character_social WHERE friend = ?

-- CHAR_SEL_CHAR_OLD_CHARS SYNCH
SELECT guid, deleteInfos_Account FROM characters WHERE deleteDate IS NOT NULL AND deleteDate < ?

-- CHAR_SEL_ARENA_TEAM_ID_BY_PLAYER_GUID SYNCH
SELECT arena_team_member.arenateamid FROM arena_team_member JOIN arena_team ON arena_team_member.arenateamid = arena_team.arenateamid WHERE guid = ? AND type = ? LIMIT 1

-- CHAR_SEL_MAIL ASYNC
SELECT id, messageType, sender, receiver, subject, body, expire_time, deliver_time, money, cod, checked, stationery, mailTemplateId, has_items FROM mail WHERE receiver = ? ORDER BY id DESC

-- CHAR_SEL_NEXT_MAIL_DELIVERYTIME SYNCH
SELECT MIN(deliver_time) FROM mail WHERE receiver = ? AND deliver_time > ? AND (checked & 1) = 0 LIMIT 1

-- CHAR_DEL_CHAR_AURA_FROZEN ASYNC
DELETE FROM character_aura WHERE spell = 9454 AND guid = ?

-- CHAR_SEL_CHAR_INVENTORY_COUNT_ITEM SYNCH
SELECT COUNT(itemEntry) FROM character_inventory ci INNER JOIN item_instance ii ON ii.guid = ci.item WHERE itemEntry = ?

-- CHAR_SEL_MAIL_COUNT_ITEM SYNCH
SELECT COUNT(itemEntry) FROM mail_items mi INNER JOIN item_instance ii ON ii.guid = mi.item_guid WHERE itemEntry = ?

-- CHAR_SEL_AUCTIONHOUSE_COUNT_ITEM SYNCH
SELECT COUNT(itemEntry) FROM auctionhouse ah INNER JOIN item_instance ii ON ii.guid = ah.itemguid WHERE itemEntry = ?

-- CHAR_SEL_GUILD_BANK_COUNT_ITEM SYNCH
SELECT COUNT(itemEntry) FROM guild_bank_item gbi INNER JOIN item_instance ii ON ii.guid = gbi.item_guid WHERE itemEntry = ?

-- CHAR_SEL_CHAR_INVENTORY_ITEM_BY_ENTRY SYNCH
SELECT ci.item, cb.slot AS bag, ci.slot, ci.guid, c.account, c.name FROM characters c INNER JOIN character_inventory ci ON ci.guid = c.guid INNER JOIN item_instance ii ON ii.guid = ci.item LEFT JOIN character_inventory cb ON cb.item = ci.bag WHERE ii.itemEntry = ? LIMIT ?

-- CHAR_SEL_CHAR_INVENTORY_ITEM_BY_ENTRY_AND_OWNER SYNCH
SELECT ci.item FROM character_inventory ci INNER JOIN item_instance ii ON ii.guid = ci.item WHERE ii.itemEntry = ? AND ii.owner_guid = ?

-- CHAR_SEL_CHAR_INVENTORY_STACKS_BY_ENTRY_AND_OWNER SYNCH
SELECT ci.item, ii.count, EXISTS (SELECT 1 FROM character_inventory cb WHERE cb.guid = ci.guid AND cb.bag = ci.item) FROM character_inventory ci INNER JOIN item_instance ii ON ii.guid = ci.item WHERE ii.itemEntry = ? AND ii.owner_guid = ?

-- CHAR_SEL_MAIL_ITEMS_BY_ENTRY SYNCH
SELECT mi.item_guid, m.sender, m.receiver, cs.account, cs.name, cr.account, cr.name FROM mail m INNER JOIN mail_items mi ON mi.mail_id = m.id INNER JOIN item_instance ii ON ii.guid = mi.item_guid INNER JOIN characters cs ON cs.guid = m.sender INNER JOIN characters cr ON cr.guid = m.receiver WHERE ii.itemEntry = ? LIMIT ?

-- CHAR_SEL_AUCTIONHOUSE_ITEM_BY_ENTRY SYNCH
SELECT  ah.itemguid, ah.itemowner, c.account, c.name FROM auctionhouse ah INNER JOIN characters c ON c.guid = ah.itemowner INNER JOIN item_instance ii ON ii.guid = ah.itemguid WHERE ii.itemEntry = ? LIMIT ?

-- CHAR_SEL_GUILD_BANK_ITEM_BY_ENTRY SYNCH
SELECT gi.item_guid, gi.guildid, g.name FROM guild_bank_item gi INNER JOIN guild g ON g.guildid = gi.guildid INNER JOIN item_instance ii ON ii.guid = gi.item_guid WHERE ii.itemEntry = ? LIMIT ?

-- CHAR_DEL_CHAR_ACHIEVEMENT ASYNC
DELETE FROM character_achievement WHERE guid = ?

-- CHAR_DEL_CHAR_ACHIEVEMENT_PROGRESS ASYNC
DELETE FROM character_achievement_progress WHERE guid = ?

-- CHAR_INS_CHAR_ACHIEVEMENT ASYNC
INSERT INTO character_achievement (guid, achievement, date) VALUES (?, ?, ?)

-- CHAR_DEL_CHAR_ACHIEVEMENT_PROGRESS_BY_CRITERIA ASYNC
DELETE FROM character_achievement_progress WHERE guid = ? AND criteria = ?

-- CHAR_INS_CHAR_ACHIEVEMENT_PROGRESS ASYNC
INSERT INTO character_achievement_progress (guid, criteria, counter, date) VALUES (?, ?, ?, ?)

-- CHAR_INS_CHAR_ACHIEVEMENT_OFFLINE_UPDATES ASYNC
INSERT INTO character_achievement_offline_updates (guid, update_type, arg1, arg2, arg3) VALUES (?, ?, ?, ?, ?)

-- CHAR_SEL_CHAR_ACHIEVEMENT_OFFLINE_UPDATES ASYNC
SELECT update_type, arg1, arg2, arg3 FROM character_achievement_offline_updates WHERE guid = ?

-- CHAR_DEL_CHAR_ACHIEVEMENT_OFFLINE_UPDATES ASYNC
DELETE FROM character_achievement_offline_updates WHERE guid = ?

-- CHAR_DEL_CHAR_REPUTATION_BY_FACTION ASYNC
DELETE FROM character_reputation WHERE guid = ? AND faction = ?

-- CHAR_INS_CHAR_REPUTATION_BY_FACTION ASYNC
INSERT INTO character_reputation (guid, faction, standing, flags) VALUES (?, ?, ? , ?)

-- CHAR_UPD_CHAR_ARENA_POINTS ASYNC
UPDATE characters SET arenaPoints = (arenaPoints + ?) WHERE guid = ?

-- CHAR_DEL_ITEM_REFUND_INSTANCE ASYNC
DELETE FROM item_refund_instance WHERE item_guid = ?

-- CHAR_DEL_ITEM_REFUND_INSTANCE_BY_OWNER ASYNC
DELETE FROM item_refund_instance WHERE player_guid = ?

-- CHAR_INS_ITEM_REFUND_INSTANCE ASYNC
INSERT INTO item_refund_instance (item_guid, player_guid, paidMoney, paidExtendedCost) VALUES (?, ?, ?, ?)

-- CHAR_DEL_GROUP ASYNC
DELETE FROM `groups` WHERE guid = ?

-- CHAR_DEL_GROUP_MEMBER_ALL ASYNC
DELETE FROM group_member WHERE guid = ?

-- CHAR_INS_CHAR_GIFT ASYNC
INSERT INTO character_gifts (guid, item_guid, entry, flags) VALUES (?, ?, ?, ?)

-- CHAR_DEL_INSTANCE_BY_INSTANCE ASYNC
DELETE FROM instance WHERE id = ?

-- CHAR_DEL_MAIL_ITEM_BY_ID ASYNC
DELETE FROM mail_items WHERE mail_id = ?

-- CHAR_INS_PETITION ASYNC
INSERT INTO petition (petition_id, ownerguid, petitionguid, name, type) VALUES (?, ?, ?, ?, ?)

-- CHAR_DEL_PETITION_BY_ID ASYNC
DELETE FROM petition WHERE petition_id = ?

-- CHAR_DEL_PETITION_SIGNATURE_BY_ID ASYNC
DELETE FROM petition_sign WHERE petition_id = ?

-- CHAR_DEL_CHAR_DECLINED_NAME ASYNC
DELETE FROM character_declinedname WHERE guid = ?

-- CHAR_INS_CHAR_DECLINED_NAME ASYNC
INSERT INTO character_declinedname (guid, genitive, dative, accusative, instrumental, prepositional) VALUES (?, ?, ?, ?, ?, ?)

-- CHAR_UPD_CHAR_RACE ASYNC
UPDATE characters SET race = ? WHERE guid = ?

-- CHAR_DEL_CHAR_SKILL_LANGUAGES ASYNC
DELETE FROM character_skills WHERE skill IN (98, 113, 759, 111, 313, 109, 115, 315, 673, 137) AND guid = ?

-- CHAR_INS_CHAR_SKILL_LANGUAGE ASYNC
INSERT INTO `character_skills` (guid, skill, value, max) VALUES (?, ?, 300, 300)

-- CHAR_UPD_CHAR_TAXI_PATH ASYNC
UPDATE characters SET taxi_path = '' WHERE guid = ?

-- CHAR_UPD_CHAR_TAXIMASK ASYNC
UPDATE characters SET taximask = ? WHERE guid = ?

-- CHAR_DEL_CHAR_QUESTSTATUS ASYNC
DELETE FROM character_queststatus WHERE guid = ?

-- CHAR_DEL_CHAR_SOCIAL_BY_GUID ASYNC
DELETE FROM character_social WHERE guid = ?

-- CHAR_DEL_CHAR_SOCIAL_BY_FRIEND ASYNC
DELETE FROM character_social WHERE friend = ?

-- CHAR_DEL_CHAR_ACHIEVEMENT_BY_ACHIEVEMENT ASYNC
DELETE FROM character_achievement WHERE achievement = ? AND guid = ?

-- CHAR_UPD_CHAR_ACHIEVEMENT ASYNC
UPDATE character_achievement SET achievement = ? WHERE achievement = ? AND guid = ?

-- CHAR_UPD_CHAR_INVENTORY_FACTION_CHANGE ASYNC
UPDATE item_instance ii, character_inventory ci SET ii.itemEntry = ? WHERE ii.itemEntry = ? AND ci.guid = ? AND ci.item = ii.guid

-- CHAR_DEL_CHAR_SPELL_BY_SPELL ASYNC
DELETE FROM character_spell WHERE guid = ? AND spell = ?

-- CHAR_UPD_CHAR_SPELL_FACTION_CHANGE ASYNC
UPDATE character_spell SET spell = ? WHERE spell = ? AND guid = ?

-- CHAR_SEL_CHAR_REP_BY_FACTION SYNCH
SELECT standing FROM character_reputation WHERE faction = ? AND guid = ?

-- CHAR_DEL_CHAR_REP_BY_FACTION ASYNC
DELETE FROM character_reputation WHERE faction = ? AND guid = ?

-- CHAR_UPD_CHAR_REP_FACTION_CHANGE ASYNC
UPDATE character_reputation SET faction = ?, standing = ? WHERE faction = ? AND guid = ?

-- CHAR_UPD_CHAR_TITLES_FACTION_CHANGE ASYNC
UPDATE characters SET knownTitles = ? WHERE guid = ?

-- CHAR_RES_CHAR_TITLES_FACTION_CHANGE ASYNC
UPDATE characters SET chosenTitle = 0 WHERE guid = ?

-- CHAR_DEL_CHAR_SPELL_COOLDOWN ASYNC
DELETE FROM character_spell_cooldown WHERE guid = ?

-- CHAR_INS_CHAR_SPELL_COOLDOWN ASYNC
INSERT INTO character_spell_cooldown (guid, spell, item, time, categoryId, categoryEnd) VALUES (?, ?, ?, ?, ?, ?)

-- CHAR_DEL_CHARACTER ASYNC
DELETE FROM characters WHERE guid = ?

-- CHAR_DEL_CHAR_ACTION ASYNC
DELETE FROM character_action WHERE guid = ?

-- CHAR_DEL_CHAR_AURA ASYNC
DELETE FROM character_aura WHERE guid = ?

-- CHAR_DEL_CHAR_GIFT ASYNC
DELETE FROM character_gifts WHERE guid = ?

-- CHAR_DEL_CHAR_INSTANCE ASYNC
DELETE FROM character_instance WHERE guid = ?

-- CHAR_DEL_CHAR_INVENTORY ASYNC
DELETE FROM character_inventory WHERE guid = ?

-- CHAR_DEL_CHAR_QUESTSTATUS_REWARDED ASYNC
DELETE FROM character_queststatus_rewarded WHERE guid = ?

-- CHAR_DEL_CHAR_REPUTATION ASYNC
DELETE FROM character_reputation WHERE guid = ?

-- CHAR_DEL_CHAR_SPELL ASYNC
DELETE FROM character_spell WHERE guid = ?

-- CHAR_DEL_MAIL ASYNC
DELETE FROM mail WHERE receiver = ?

-- CHAR_DEL_MAIL_ITEMS ASYNC
DELETE FROM mail_items WHERE receiver = ?

-- CHAR_DEL_CHAR_ACHIEVEMENTS ASYNC
DELETE FROM character_achievement WHERE guid = ? AND achievement NOT BETWEEN '456' AND '467' AND achievement NOT BETWEEN '1400' AND '1427' AND achievement NOT IN(1463, 3117, 3259)

-- CHAR_DEL_CHAR_EQUIPMENTSETS ASYNC
DELETE FROM character_equipmentsets WHERE guid = ?

-- CHAR_DEL_GUILD_EVENTLOG_BY_PLAYER ASYNC
DELETE FROM guild_eventlog WHERE PlayerGuid1 = ? OR PlayerGuid2 = ?

-- CHAR_DEL_GUILD_BANK_EVENTLOG_BY_PLAYER ASYNC
DELETE FROM guild_bank_eventlog WHERE PlayerGuid = ?

-- CHAR_DEL_CHAR_GLYPHS ASYNC
DELETE FROM character_glyphs WHERE guid = ?

-- CHAR_DEL_CHAR_TALENT ASYNC
DELETE FROM character_talent WHERE guid = ?

-- CHAR_DEL_CHAR_SKILLS ASYNC
DELETE FROM character_skills WHERE guid = ?

-- CHAR_UDP_CHAR_HONOR_POINTS ASYNC
UPDATE characters SET totalHonorPoints = ? WHERE guid = ?

-- CHAR_UDP_CHAR_HONOR_POINTS_ACCUMULATIVE ASYNC
UPDATE characters SET totalHonorPoints = totalHonorPoints + ? WHERE guid = ?

-- CHAR_UDP_CHAR_ARENA_POINTS ASYNC
UPDATE characters SET arenaPoints = ? WHERE guid = ?

-- CHAR_UDP_CHAR_ARENA_POINTS_ACCUMULATIVE ASYNC
UPDATE characters SET arenaPoints = arenaPoints + ? WHERE guid = ?

-- CHAR_UPD_ALL_HONOR_POINTS SYNCH
UPDATE characters SET totalHonorPoints = 0

-- CHAR_UPD_ALL_ARENA_POINTS SYNCH
UPDATE characters SET arenaPoints = 0

-- CHAR_UDP_CHAR_MONEY ASYNC
UPDATE characters SET money = ? WHERE guid = ?

-- CHAR_UDP_CHAR_MONEY_ACCUMULATIVE ASYNC
UPDATE characters SET money = money + ? WHERE guid = ?

-- CHAR_UPD_CHAR_REMOVE_GHOST ASYNC
UPDATE characters SET playerFlags = (playerFlags & (~16)) WHERE guid = ?

-- CHAR_INS_CHAR_ACTION ASYNC
INSERT INTO character_action (guid, spec, button, action, type) VALUES (?, ?, ?, ?, ?)ON DUPLICATE KEY UPDATE action = VALUES(action), type = VALUES(type)

-- CHAR_UPD_CHAR_ACTION ASYNC
UPDATE character_action SET action = ?, type = ? WHERE guid = ? AND button = ? AND spec = ?

-- CHAR_DEL_CHAR_ACTION_BY_BUTTON_SPEC ASYNC
DELETE FROM character_action WHERE guid = ? AND button = ? AND spec = ?

-- CHAR_DEL_CHAR_INVENTORY_BY_ITEM ASYNC
DELETE FROM character_inventory WHERE item = ?

-- CHAR_DEL_CHAR_INVENTORY_BY_BAG_SLOT ASYNC
DELETE FROM character_inventory WHERE bag = ? AND slot = ? AND guid = ?

-- CHAR_UPD_MAIL ASYNC
UPDATE mail SET has_items = ?, expire_time = ?, deliver_time = ?, money = ?, cod = ?, checked = ? WHERE id = ?

-- CHAR_REP_CHAR_QUESTSTATUS ASYNC
REPLACE INTO character_queststatus (guid, quest, status, explored, timer, mobcount1, mobcount2, mobcount3, mobcount4, itemcount1, itemcount2, itemcount3, itemcount4, itemcount5, itemcount6, playercount) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_CHAR_QUESTSTATUS_BY_QUEST ASYNC
DELETE FROM character_queststatus WHERE guid = ? AND quest = ?

-- CHAR_INS_CHAR_QUESTSTATUS_REWARDED ASYNC
INSERT IGNORE INTO character_queststatus_rewarded (guid, quest, active) VALUES (?, ?, 1)

-- CHAR_DEL_CHAR_QUESTSTATUS_REWARDED_BY_QUEST ASYNC
DELETE FROM character_queststatus_rewarded WHERE guid = ? AND quest = ?

-- CHAR_UPD_CHAR_QUESTSTATUS_REWARDED_FACTION_CHANGE ASYNC
UPDATE character_queststatus_rewarded SET quest = ? WHERE quest = ? AND guid = ?

-- CHAR_UPD_CHAR_QUESTSTATUS_REWARDED_ACTIVE ASYNC
UPDATE character_queststatus_rewarded SET active = 1 WHERE guid = ?

-- CHAR_UPD_CHAR_QUESTSTATUS_REWARDED_ACTIVE_BY_QUEST ASYNC
UPDATE character_queststatus_rewarded SET active = 0 WHERE quest = ? AND guid = ?

-- CHAR_SEL_CHAR_QUESTSTATUS_BY_QUEST SYNCH
SELECT status FROM character_queststatus WHERE guid = ? AND quest = ?

-- CHAR_SEL_CHAR_QUESTSTATUS_SEASONAL_BY_QUEST SYNCH
SELECT 1 FROM character_queststatus_seasonal WHERE guid = ? AND quest = ? AND event = ?

-- CHAR_SEL_CHAR_QUESTSTATUS_REWARDED_BY_QUEST SYNCH
SELECT 1 FROM character_queststatus_rewarded WHERE guid = ? AND quest = ? AND active = 1

-- CHAR_DEL_CHAR_SKILL_BY_SKILL ASYNC
DELETE FROM character_skills WHERE guid = ? AND skill = ?

-- CHAR_INS_CHAR_SKILLS ASYNC
INSERT INTO character_skills (guid, skill, value, max) VALUES (?, ?, ?, ?)ON DUPLICATE KEY UPDATE value = VALUES(value), max = VALUES(max)

-- CHAR_UDP_CHAR_SKILLS ASYNC
UPDATE character_skills SET value = ?, max = ? WHERE guid = ? AND skill = ?

-- CHAR_INS_CHAR_SPELL ASYNC
INSERT INTO character_spell (guid, spell, specMask) VALUES (?, ?, ?)ON DUPLICATE KEY UPDATE specMask = VALUES(specMask)

-- CHAR_DEL_CHAR_STATS ASYNC
DELETE FROM character_stats WHERE guid = ?

-- CHAR_INS_CHAR_STATS ASYNC
INSERT INTO character_stats (guid, maxhealth, maxpower1, maxpower2, maxpower3, maxpower4, maxpower5, maxpower6, maxpower7, strength, agility, stamina, intellect, spirit, armor, resHoly, resFire, resNature, resFrost, resShadow, resArcane, blockPct, dodgePct, parryPct, critPct, rangedCritPct, spellCritPct, attackPower, rangedAttackPower, spellPower, resilience) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_SEL_CHAR_STATS SYNCH
SELECT maxhealth, strength, agility, stamina, intellect, spirit, armor, attackPower, spellPower, resilience FROM character_stats WHERE guid = ?

-- CHAR_DEL_PETITION_BY_OWNER ASYNC
DELETE FROM petition WHERE ownerguid = ?

-- CHAR_DEL_PETITION_SIGNATURE_BY_OWNER ASYNC
DELETE FROM petition_sign WHERE ownerguid = ?

-- CHAR_DEL_PETITION_BY_OWNER_AND_TYPE ASYNC
DELETE FROM petition WHERE ownerguid = ? AND type = ?

-- CHAR_DEL_PETITION_SIGNATURE_BY_OWNER_AND_TYPE ASYNC
DELETE ps FROM petition_sign ps INNER JOIN petition p ON p.petition_id = ps.petition_id WHERE ps.ownerguid = ? AND p.type = ?

-- CHAR_INS_CHAR_GLYPHS ASYNC
INSERT INTO character_glyphs VALUES(?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_CHAR_TALENT_BY_SPELL ASYNC
DELETE FROM character_talent WHERE guid = ? AND spell = ?

-- CHAR_INS_CHAR_TALENT ASYNC
INSERT INTO character_talent (guid, spell, specMask) VALUES (?, ?, ?)ON DUPLICATE KEY UPDATE specMask = VALUES(specMask)

-- CHAR_DEL_CHAR_ACTION_EXCEPT_SPEC ASYNC
DELETE FROM character_action WHERE spec<>? AND guid = ?

-- CHAR_SEL_ITEMCONTAINER_ITEMS SYNCH
SELECT containerGUID, itemid, item_index, count, randomPropertyId, randomSuffix, follow_loot_rules, freeforall, is_blocked, is_counted, is_underthreshold, needs_quest, conditionLootId FROM item_loot_storage

-- CHAR_DEL_ITEMCONTAINER_SINGLE_ITEM ASYNC
DELETE FROM item_loot_storage WHERE containerGUID = ? AND itemid = ? AND count = ? AND item_index = ? LIMIT 1

-- CHAR_INS_ITEMCONTAINER_SINGLE_ITEM ASYNC
INSERT INTO item_loot_storage (containerGUID, itemid, item_index, count, randomPropertyId, randomSuffix, follow_loot_rules, freeforall, is_blocked, is_counted, is_underthreshold, needs_quest, conditionLootId) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_ITEMCONTAINER_CONTAINER ASYNC
DELETE FROM item_loot_storage WHERE containerGUID = ?

-- CHAR_REP_CALENDAR_EVENT ASYNC
REPLACE INTO calendar_events (id, creator, title, description, type, dungeon, eventtime, flags, time2) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_CALENDAR_EVENT ASYNC
DELETE FROM calendar_events WHERE id = ?

-- CHAR_REP_CALENDAR_INVITE ASYNC
REPLACE INTO calendar_invites (id, event, invitee, sender, status, statustime, `rank`, text) VALUES (?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_DEL_CALENDAR_INVITE ASYNC
DELETE FROM calendar_invites WHERE id = ?

-- CHAR_SEL_CHAR_PET_IDS SYNCH
SELECT id FROM character_pet WHERE owner = ?

-- CHAR_DEL_CHAR_PET_DECLINEDNAME_BY_OWNER ASYNC
DELETE FROM character_pet_declinedname WHERE owner = ?

-- CHAR_DEL_CHAR_PET_DECLINEDNAME ASYNC
DELETE FROM character_pet_declinedname WHERE id = ?

-- CHAR_ADD_CHAR_PET_DECLINEDNAME ASYNC
INSERT INTO character_pet_declinedname (id, owner, genitive, dative, accusative, instrumental, prepositional) VALUES (?, ?, ?, ?, ?, ?, ?)

-- CHAR_SEL_PET_DECLINED_NAME ASYNC
SELECT genitive, dative, accusative, instrumental, prepositional FROM character_pet_declinedname WHERE owner = ? AND id = ?

-- CHAR_SEL_PET_AURA ASYNC
SELECT casterGuid, spell, effectMask, recalculateMask, stackCount, amount0, amount1, amount2, base_amount0, base_amount1, base_amount2, maxDuration, remainTime, remainCharges FROM pet_aura WHERE guid = ?

-- CHAR_SEL_PET_SPELL ASYNC
SELECT spell, active FROM pet_spell WHERE guid = ?

-- CHAR_SEL_PET_SPELL_COOLDOWN ASYNC
SELECT spell, time, categoryId, categoryEnd FROM pet_spell_cooldown WHERE guid = ? AND time > UNIX_TIMESTAMP()

-- CHAR_DEL_PET_AURAS ASYNC
DELETE FROM pet_aura WHERE guid = ?

-- CHAR_DEL_PET_SPELLS ASYNC
DELETE FROM pet_spell WHERE guid = ?

-- CHAR_DEL_PET_SPELL_COOLDOWNS ASYNC
DELETE FROM pet_spell_cooldown WHERE guid = ?

-- CHAR_INS_PET_SPELL_COOLDOWN ASYNC
INSERT INTO pet_spell_cooldown (guid, spell, time, categoryId, categoryEnd) VALUES (?, ?, ?, ?, ?)

-- CHAR_INS_PET_SPELL ASYNC
INSERT INTO pet_spell (guid, spell, active) VALUES (?, ?, ?)

-- CHAR_INS_PET_AURA ASYNC
INSERT INTO pet_aura (guid, casterGuid, spell, effectMask, recalculateMask, stackCount, amount0, amount1, amount2, base_amount0, base_amount1, base_amount2, maxDuration, remainTime, remainCharges) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_SEL_PET_AUTOCAST ASYNC
SELECT entry, spell, active FROM character_pet_autocast WHERE guid = ?

-- CHAR_REP_PET_AUTOCAST ASYNC
INSERT INTO character_pet_autocast (guid, entry, spell, active) VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE active = VALUES(active)

-- CHAR_SEL_CHAR_PETS ASYNC
SELECT id, entry, modelid, level, exp, Reactstate, slot, name, renamed, curhealth, curmana, curhappiness, abdata, savetime, CreatedBySpell, PetType FROM character_pet WHERE owner = ?

-- CHAR_DEL_CHAR_PET_BY_OWNER ASYNC
DELETE FROM character_pet WHERE owner = ?

-- CHAR_DEL_CHAR_PET_AUTOCAST ASYNC
DELETE FROM character_pet_autocast WHERE guid = ?

-- CHAR_UPD_CHAR_PET_NAME ASYNC
UPDATE character_pet SET name = ?, renamed = 1 WHERE owner = ? AND id = ?

-- CHAR_UPD_CHAR_PET_SLOT_BY_ID ASYNC
UPDATE character_pet SET slot = ? WHERE owner = ? AND id = ?

-- CHAR_UPD_CHAR_PET_SLOT_BY_SLOT_EXCLUDE_ID ASYNC
UPDATE character_pet SET slot = ? WHERE owner = ? AND slot = ? AND id <> ?

-- CHAR_DEL_CHAR_PET_BY_ID ASYNC
DELETE FROM character_pet WHERE id = ?

-- CHAR_DEL_CHAR_PET_BY_SLOT ASYNC
DELETE FROM character_pet WHERE owner = ? AND (slot = ? OR slot > ?)

-- CHAR_REP_CHAR_PET ASYNC
REPLACE INTO character_pet (id, entry, owner, modelid, CreatedBySpell, PetType, level, exp, Reactstate, name, renamed, slot, curhealth, curmana, curhappiness, savetime, abdata) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_SEL_PVPSTATS_MAXID SYNCH
SELECT MAX(id) FROM pvpstats_battlegrounds

-- CHAR_INS_PVPSTATS_BATTLEGROUND ASYNC
INSERT INTO pvpstats_battlegrounds (id, winner_faction, bracket_id, type, date) VALUES (?, ?, ?, ?, NOW())

-- CHAR_INS_PVPSTATS_PLAYER ASYNC
INSERT INTO pvpstats_players (battleground_id, character_guid, winner, score_killing_blows, score_deaths, score_honorable_kills, score_bonus_honor, score_damage_done, score_healing_done, attr_1, attr_2, attr_3, attr_4, attr_5) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

-- CHAR_SEL_PVPSTATS_FACTIONS_OVERALL SYNCH
SELECT winner_faction, COUNT(*) AS count FROM pvpstats_battlegrounds WHERE DATEDIFF(NOW(), date) < 7 GROUP BY winner_faction ORDER BY winner_faction ASC

-- CHAR_SEL_PVPSTATS_BRACKET_MONTH SYNCH
SELECT character_guid, COUNT(character_guid) AS count, characters.name as character_name FROM pvpstats_players INNER JOIN pvpstats_battlegrounds ON pvpstats_players.battleground_id = pvpstats_battlegrounds.id AND bracket_id = ? AND MONTH(date) = MONTH(NOW()) AND YEAR(date) = YEAR(NOW()) INNER JOIN characters ON pvpstats_players.character_guid = characters.guid AND characters.deleteDate IS NULL WHERE pvpstats_players.winner = 1 GROUP BY character_guid ORDER BY count(character_guid) DESC LIMIT 0, ?

-- CHAR_INS_DESERTER_TRACK ASYNC
INSERT INTO battleground_deserters (guid, type, datetime) VALUES (?, ?, NOW())

-- CHAR_INS_QUEST_TRACK ASYNC
INSERT INTO quest_tracker (id, character_guid, quest_accept_time, core_hash, core_revision) VALUES (?, ?, NOW(), ?, ?)

-- CHAR_UPD_QUEST_TRACK_GM_COMPLETE ASYNC
UPDATE quest_tracker SET completed_by_gm = 1 WHERE id = ? AND character_guid = ? ORDER BY quest_accept_time DESC LIMIT 1

-- CHAR_UPD_QUEST_TRACK_COMPLETE_TIME ASYNC
UPDATE quest_tracker SET quest_complete_time = NOW() WHERE id = ? AND character_guid = ? ORDER BY quest_accept_time DESC LIMIT 1

-- CHAR_UPD_QUEST_TRACK_ABANDON_TIME ASYNC
UPDATE quest_tracker SET quest_abandon_time = NOW() WHERE id = ? AND character_guid = ? ORDER BY quest_accept_time DESC LIMIT 1

-- CHAR_INS_RECOVERY_ITEM SYNCH
INSERT INTO recovery_item (Guid, ItemEntry, ItemGuid, Count, Source, Money, RandomPropertyId, Enchantments, CreatorGuid, Bound, DeleteDate) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, UNIX_TIMESTAMP())

-- CHAR_INS_RECOVERY_ITEM_LOOT SYNCH
INSERT INTO recovery_item_loot (RecoveryId, ItemEntry, Count) VALUES (LAST_INSERT_ID(), ?, ?)

-- CHAR_SEL_RECOVERY_ITEM SYNCH
SELECT Id, Guid, ItemEntry, ItemGuid, Count, Source, Money, RandomPropertyId, Enchantments, CreatorGuid, Bound FROM recovery_item WHERE Id = ?

-- CHAR_SEL_RECOVERY_ITEM_LOOT SYNCH
SELECT ItemEntry, Count FROM recovery_item_loot WHERE RecoveryId = ?

-- CHAR_SEL_RECOVERY_ITEM_LIST SYNCH
SELECT Id, ItemEntry, Count, Source, Money FROM recovery_item WHERE Guid = ? ORDER BY Id DESC

-- CHAR_SEL_RECOVERY_ITEM_LOOT_BY_GUID SYNCH
SELECT ril.RecoveryId, ril.ItemEntry, ril.Count FROM recovery_item_loot ril INNER JOIN recovery_item ri ON ri.Id = ril.RecoveryId WHERE ri.Guid = ?

-- CHAR_DEL_RECOVERY_ITEM SYNCH
DELETE FROM recovery_item WHERE Guid = ? AND ItemEntry = ? AND ItemGuid = ? AND Source = ? ORDER BY Id DESC LIMIT 1

-- CHAR_DEL_RECOVERY_ITEM_BY_RECOVERY_ID ASYNC
DELETE FROM recovery_item WHERE Id = ?

-- CHAR_DEL_RECOVERY_ITEM_LOOT_BY_RECOVERY_ID ASYNC
DELETE FROM recovery_item_loot WHERE RecoveryId = ?

-- CHAR_DEL_RECOVERY_ITEM_BY_GUID ASYNC
DELETE FROM recovery_item WHERE Guid = ?

-- CHAR_DEL_RECOVERY_ITEM_LOOT_BY_GUID ASYNC
DELETE ril FROM recovery_item_loot ril INNER JOIN recovery_item ri ON ri.Id = ril.RecoveryId WHERE ri.Guid = ?

-- CHAR_SEL_RECOVERY_ITEM_OLD_ITEMS SYNCH
SELECT Id, Guid, ItemEntry FROM recovery_item WHERE DeleteDate IS NOT NULL AND DeleteDate < ?

-- CHAR_SEL_HONORPOINTS SYNCH
SELECT totalHonorPoints FROM characters WHERE guid = ?

-- CHAR_SEL_ARENAPOINTS SYNCH
SELECT arenaPoints FROM characters WHERE guid = ?

-- CHAR_INS_RESERVED_PLAYER_NAME ASYNC
INSERT IGNORE INTO reserved_name (name) VALUES (?)

-- CHAR_INS_PROFANITY_PLAYER_NAME ASYNC
INSERT IGNORE INTO profanity_name (name) VALUES (?)

-- CHAR_SEL_CHAT_FILTER SYNCH
SELECT ID, Word FROM chat_filter ORDER BY ID

-- CHAR_SEL_CHAT_FILTER_WORD SYNCH
SELECT ID FROM chat_filter WHERE Word = ?

-- CHAR_INS_CHAT_FILTER_WORD SYNCH
INSERT INTO chat_filter (Word) VALUES (?)

-- CHAR_DEL_CHAT_FILTER_WORD SYNCH
DELETE FROM chat_filter WHERE Word = ?

-- CHAR_SEL_CHAR_SETTINGS BOTH
SELECT source, data FROM character_settings WHERE guid = ?

-- CHAR_REP_CHAR_SETTINGS ASYNC
REPLACE INTO character_settings (guid, source, data) VALUES (?, ?, ?)

-- CHAR_DEL_CHAR_SETTINGS ASYNC
DELETE FROM character_settings WHERE guid = ?

-- CHAR_SELECT_INSTANCE_SAVED_DATA SYNCH
SELECT guid, state FROM instance_saved_go_state_data WHERE id = ?

-- CHAR_INSERT_INSTANCE_SAVED_DATA ASYNC
INSERT INTO instance_saved_go_state_data (id, guid, state) VALUES (?, ?, ?)ON DUPLICATE KEY UPDATE state = VALUES(state)

-- CHAR_DELETE_INSTANCE_SAVED_DATA ASYNC
DELETE FROM instance_saved_go_state_data WHERE id = ?

-- CHAR_SANITIZE_INSTANCE_SAVED_DATA ASYNC
DELETE FROM instance_saved_go_state_data WHERE id NOT IN (SELECT instance.id FROM instance)

-- CHAR_SEL_WORLD_STATE SYNCH
SELECT Id, Data FROM world_state

-- CHAR_REP_WORLD_STATE ASYNC
REPLACE INTO world_state (Id, Data) VALUES(?, ?)

-- CHAR_NO_OP_PROVIDE_REALM_CONTEXT ASYNC
SELECT ? AS no_op
