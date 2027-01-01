-- LOGIN_DEL_EXPIRED_IP_BANS ASYNC
DELETE FROM ip_banned WHERE unbandate<>bandate AND unbandate<=floor(extract(epoch from statement_timestamp()))::bigint

-- LOGIN_UPD_EXPIRED_ACCOUNT_BANS ASYNC
UPDATE account_banned SET active = 0 WHERE active = 1 AND unbandate<>bandate AND unbandate<=floor(extract(epoch from statement_timestamp()))::bigint

-- LOGIN_SEL_IP_INFO ASYNC
SELECT unbandate > floor(extract(epoch from statement_timestamp()))::bigint OR unbandate = bandate AS banned, NULL as country FROM ip_banned WHERE ip = ?

-- LOGIN_INS_IP_AUTO_BANNED ASYNC
INSERT INTO ip_banned (ip, bandate, unbandate, bannedby, banreason) VALUES (?, floor(extract(epoch from statement_timestamp()))::bigint, floor(extract(epoch from statement_timestamp()))::bigint+?, 'realmd', 'Failed login autoban')

-- LOGIN_SEL_ACCOUNT_BANNED_BY_USERNAME SYNCH
SELECT account.id, username FROM account, account_banned WHERE account.id = account_banned.id AND active = 1 AND account_pattern(username) COLLATE "default" ILIKE CONCAT('%%', account_pattern(?::text), '%%') GROUP BY account.id

-- LOGIN_INS_ACCOUNT_AUTO_BANNED ASYNC
INSERT INTO account_banned VALUES (?, floor(extract(epoch from statement_timestamp()))::bigint, floor(extract(epoch from statement_timestamp()))::bigint+?, 'realmd', 'Failed login autoban', 1)

-- LOGIN_UPD_LOGONPROOF ASYNC
UPDATE account SET session_key = ?, last_ip = ?, last_login = date_trunc('second', statement_timestamp()), locale = ?, failed_logins = 0, os = ? WHERE username = ?

-- LOGIN_SEL_LOGONCHALLENGE ASYNC
SELECT a.id, a.username, a.locked, a.lock_country, a.last_ip, a.Flags, a.failed_logins, ab.unbandate > floor(extract(epoch from statement_timestamp()))::bigint OR ab.unbandate = ab.bandate, ab.unbandate = ab.bandate, ipb.unbandate > floor(extract(epoch from statement_timestamp()))::bigint OR ipb.unbandate = ipb.bandate, ipb.unbandate = ipb.bandate, aa.gmlevel, a.totp_secret, a.salt, a.verifier FROM account a LEFT JOIN account_access aa ON a.id = aa.id LEFT JOIN account_banned ab ON ab.id = a.id AND ab.active = 1 LEFT JOIN ip_banned ipb ON ipb.ip = ? WHERE a.username = ?

-- LOGIN_SEL_RECONNECTCHALLENGE ASYNC
SELECT a.id, a.username, a.locked, a.lock_country, a.last_ip, a.Flags, a.failed_logins, ab.unbandate > floor(extract(epoch from statement_timestamp()))::bigint OR ab.unbandate = ab.bandate, ab.unbandate = ab.bandate, ipb.unbandate > floor(extract(epoch from statement_timestamp()))::bigint OR ipb.unbandate = ipb.bandate, ipb.unbandate = ipb.bandate, aa.gmlevel, a.session_key FROM account a LEFT JOIN account_access aa ON a.id = aa.id LEFT JOIN account_banned ab ON ab.id = a.id AND ab.active = 1 LEFT JOIN ip_banned ipb ON ipb.ip = ? WHERE a.username = ? AND a.session_key IS NOT NULL

-- LOGIN_SEL_ACCOUNT_INFO_BY_NAME ASYNC
SELECT a.id, a.session_key, a.last_ip, a.locked, a.lock_country, a.expansion, a.Flags, a.mutetime, a.locale, a.recruiter, a.os, a.totaltime, aa.gmlevel, ab.unbandate > floor(extract(epoch from statement_timestamp()))::bigint OR ab.unbandate = ab.bandate, r.id FROM account a LEFT JOIN account_access aa ON a.id = aa.id AND aa.RealmID IN (-1, ?) LEFT JOIN account_banned ab ON a.id = ab.id AND ab.active = 1 LEFT JOIN account r ON a.id = r.recruiter WHERE a.username = ? AND a.session_key IS NOT NULL ORDER BY aa.RealmID DESC LIMIT 1

-- LOGIN_INS_IP_BANNED ASYNC
INSERT INTO ip_banned (ip, bandate, unbandate, bannedby, banreason) VALUES (?, floor(extract(epoch from statement_timestamp()))::bigint, floor(extract(epoch from statement_timestamp()))::bigint+?, ?, ?)

-- LOGIN_SEL_IP_BANNED_ALL SYNCH
SELECT ip, bandate, unbandate, bannedby, banreason FROM ip_banned WHERE (bandate = unbandate OR unbandate > floor(extract(epoch from statement_timestamp()))::bigint) ORDER BY unbandate

-- LOGIN_SEL_IP_BANNED_BY_IP SYNCH
SELECT ip, bandate, unbandate, bannedby, banreason FROM ip_banned WHERE (bandate = unbandate OR unbandate > floor(extract(epoch from statement_timestamp()))::bigint) AND ip COLLATE "default" ILIKE CONCAT('%%', ?::text, '%%') ORDER BY unbandate

-- LOGIN_INS_ACCOUNT_BANNED ASYNC
INSERT INTO account_banned VALUES (?, floor(extract(epoch from statement_timestamp()))::bigint, floor(extract(epoch from statement_timestamp()))::bigint+?, ?, ?, 1)

-- LOGIN_REP_REALM_CHARACTERS ASYNC
INSERT INTO realmcharacters (numchars, acctid, realmid) VALUES (?, ?, ?) ON CONFLICT (realmid, acctid) DO UPDATE SET numchars = EXCLUDED.numchars

-- LOGIN_INS_ACCOUNT ASYNC
INSERT INTO account(username, salt, verifier, expansion, reg_mail, email, joindate) VALUES(?, ?, ?, ?, ?, ?, date_trunc('second', statement_timestamp()))

-- LOGIN_UPD_REALM_ONLINE ASYNC
UPDATE realmlist SET flag = flag & ~?::bigint WHERE id = ?

-- LOGIN_SEL_PINFO SYNCH
SELECT a.username, aa.gmlevel, a.email, a.reg_mail, a.last_ip, to_char(a.last_login, 'YYYY-MM-DD HH24:MI:SS'), a.mutetime, a.mutereason, a.muteby, a.failed_logins, a.locked, a.OS FROM account a LEFT JOIN account_access aa ON (a.id = aa.id AND (aa.RealmID = ? OR aa.RealmID = -1)) WHERE a.id = ?

-- LOGIN_SEL_PINFO_BANS SYNCH
SELECT unbandate, bandate = unbandate, bannedby, banreason FROM account_banned WHERE id = ? AND active <> 0 ORDER BY bandate ASC LIMIT 1

-- LOGIN_SEL_ACCOUNT_INFO_DETAILED SYNCH
SELECT a.username, aa.gmlevel, a.email, a.reg_mail, a.last_ip, to_char(a.last_login, 'YYYY-MM-DD HH24:MI:SS'), a.mutetime, a.mutereason, a.muteby, a.failed_logins, a.locked, a.OS, a.expansion, a.Flags, to_char(a.joindate, 'YYYY-MM-DD HH24:MI:SS'), a.totaltime, a.lock_country FROM account a LEFT JOIN account_access aa ON (a.id = aa.id AND (aa.RealmID = ? OR aa.RealmID = -1)) WHERE a.id = ? ORDER BY aa.RealmID DESC LIMIT 1

-- LOGIN_INS_AUTOBROADCAST_LOCALE SYNCH
INSERT INTO autobroadcast_locale (realmid, id, locale, text) VALUES (?, ?, ?, ?) ON CONFLICT (realmid, id, locale) DO UPDATE SET locale = EXCLUDED.locale, text = EXCLUDED.text

-- LOGIN_REP_MOTD ASYNC
INSERT INTO motd (realmid, text) VALUES (?, ?) ON CONFLICT (realmid) DO UPDATE SET text = EXCLUDED.text

-- LOGIN_REP_MOTD_LOCALE ASYNC
INSERT INTO motd_localized (realmid, locale, text) VALUES (?, ?, ?) ON CONFLICT (realmid, locale) DO UPDATE SET locale = EXCLUDED.locale, text = EXCLUDED.text

-- LOGIN_INS_ALDL_IP_LOGGING ASYNC
INSERT INTO logs_ip_actions (account_id,character_guid,type,ip,systemnote,unixtime,time) VALUES (?, ?, ?, (SELECT last_ip FROM account WHERE id = ?), ?, floor(extract(epoch from statement_timestamp()))::bigint, date_trunc('second', statement_timestamp()))

-- LOGIN_INS_FACL_IP_LOGGING ASYNC
INSERT INTO logs_ip_actions (account_id,character_guid,type,ip,systemnote,unixtime,time) VALUES (?, ?, ?, (SELECT last_attempt_ip FROM account WHERE id = ?), ?, floor(extract(epoch from statement_timestamp()))::bigint, date_trunc('second', statement_timestamp()))

-- LOGIN_INS_CHAR_IP_LOGGING ASYNC
INSERT INTO logs_ip_actions (account_id,character_guid,type,ip,systemnote,unixtime,time) VALUES (?, ?, ?, ?, ?, floor(extract(epoch from statement_timestamp()))::bigint, date_trunc('second', statement_timestamp()))

-- LOGIN_INS_FALP_IP_LOGGING ASYNC
INSERT INTO logs_ip_actions (account_id,character_guid,type,ip,systemnote,unixtime,time) VALUES (?, 0, 1, ?, ?, floor(extract(epoch from statement_timestamp()))::bigint, date_trunc('second', statement_timestamp()))

-- LOGIN_INS_ACCOUNT_MUTE ASYNC
INSERT INTO account_muted VALUES (?, floor(extract(epoch from statement_timestamp()))::bigint, ?, ?, ?)

-- LOGIN_INS_RBAC_ACCOUNT_PERMISSION ASYNC
INSERT INTO rbac_account_permissions (accountId, permissionId, granted, realmId) VALUES (?, ?, ?, ?) ON CONFLICT (accountid, permissionid, realmid) DO UPDATE SET granted = EXCLUDED.granted

-- LOGIN_UPD_REALM_STARTING SYNCH
UPDATE realmlist SET flag = (flag & ~?::bigint) | ? WHERE id = ?

-- LOGIN_UPD_REALM_READY SYNCH
UPDATE realmlist SET flag = flag & ~?::bigint, population = 0 WHERE id = ?

-- LOGIN_UPD_REMOVE_FLAG ASYNC
UPDATE account SET Flags = Flags & ~?::bigint WHERE id = ?

-- LOGIN_SEL_BAN_HISTORY SYNCH
SELECT to_char(to_timestamp(bandate), 'YYYY-MM-DD..HH24:MI:SS') as bandate, unbandate-bandate, active, unbandate, banreason, bannedby FROM account_banned WHERE id = ? ORDER BY bandate ASC

-- LOGIN_SEL_IP_HISTORY SYNCH
SELECT ip, to_char(to_timestamp(bandate), 'YYYY-MM-DD HH24:MI:SS'), to_char(to_timestamp(unbandate), 'YYYY-MM-DD HH24:MI:SS'), greatest(unbandate - floor(extract(epoch from statement_timestamp()))::bigint, 0) AS timeRemaining, banreason, bannedby, (unbandate = bandate)::int AS permanent FROM ip_banned WHERE ip = ?

-- LOGIN_SEL_ACCOUNT_PREFIX_ORDERED SYNCH
SELECT id FROM account WHERE account_pattern(username) COLLATE "default" ILIKE CONCAT(account_pattern(?::text), '%') ORDER BY id

-- LOGIN_SEL_ACCOUNT_PREFIX SYNCH
SELECT id FROM account WHERE account_pattern(username) COLLATE "default" ILIKE CONCAT(account_pattern(?::text), '%')
