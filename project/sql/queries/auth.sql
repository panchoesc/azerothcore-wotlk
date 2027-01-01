-- LOGIN_SEL_REALMLIST SYNCH
SELECT id, name, address, localAddress, localSubnetMask, port, icon, flag, timezone, allowedSecurityLevel, population, gamebuild FROM realmlist WHERE flag <> 3 ORDER BY name

-- LOGIN_DEL_EXPIRED_IP_BANS ASYNC
DELETE FROM ip_banned WHERE unbandate<>bandate AND unbandate<=UNIX_TIMESTAMP()

-- LOGIN_UPD_EXPIRED_ACCOUNT_BANS ASYNC
UPDATE account_banned SET active = 0 WHERE active = 1 AND unbandate<>bandate AND unbandate<=UNIX_TIMESTAMP()

-- LOGIN_SEL_IP_INFO ASYNC
SELECT unbandate > UNIX_TIMESTAMP() OR unbandate = bandate AS banned, NULL as country FROM ip_banned WHERE ip = ?

-- LOGIN_SEL_IP_BANNED SYNCH
SELECT * FROM ip_banned WHERE ip = ?

-- LOGIN_INS_IP_AUTO_BANNED ASYNC
INSERT INTO ip_banned (ip, bandate, unbandate, bannedby, banreason) VALUES (?, UNIX_TIMESTAMP(), UNIX_TIMESTAMP()+?, 'realmd', 'Failed login autoban')

-- LOGIN_SEL_ACCOUNT_BANNED SYNCH
SELECT bandate, unbandate FROM account_banned WHERE id = ? AND active = 1

-- LOGIN_SEL_ACCOUNT_BANNED_ALL SYNCH
SELECT account.id, username FROM account, account_banned WHERE account.id = account_banned.id AND active = 1 GROUP BY account.id

-- LOGIN_SEL_ACCOUNT_BANNED_BY_USERNAME SYNCH
SELECT account.id, username FROM account, account_banned WHERE account.id = account_banned.id AND active = 1 AND username LIKE CONCAT('%%', ?, '%%') GROUP BY account.id

-- LOGIN_INS_ACCOUNT_AUTO_BANNED ASYNC
INSERT INTO account_banned VALUES (?, UNIX_TIMESTAMP(), UNIX_TIMESTAMP()+?, 'realmd', 'Failed login autoban', 1)

-- LOGIN_DEL_ACCOUNT_BANNED ASYNC
DELETE FROM account_banned WHERE id = ?

-- LOGIN_UPD_LOGON ASYNC
UPDATE account SET salt = ?, verifier = ? WHERE id = ?

-- LOGIN_UPD_LOGONPROOF ASYNC
UPDATE account SET session_key = ?, last_ip = ?, last_login = NOW(), locale = ?, failed_logins = 0, os = ? WHERE username = ?

-- LOGIN_SEL_LOGONCHALLENGE ASYNC
SELECT a.id, a.username, a.locked, a.lock_country, a.last_ip, a.Flags, a.failed_logins, ab.unbandate > UNIX_TIMESTAMP() OR ab.unbandate = ab.bandate, ab.unbandate = ab.bandate, ipb.unbandate > UNIX_TIMESTAMP() OR ipb.unbandate = ipb.bandate, ipb.unbandate = ipb.bandate, aa.gmlevel, a.totp_secret, a.salt, a.verifier FROM account a LEFT JOIN account_access aa ON a.id = aa.id LEFT JOIN account_banned ab ON ab.id = a.id AND ab.active = 1 LEFT JOIN ip_banned ipb ON ipb.ip = ? WHERE a.username = ?

-- LOGIN_SEL_RECONNECTCHALLENGE ASYNC
SELECT a.id, a.username, a.locked, a.lock_country, a.last_ip, a.Flags, a.failed_logins, ab.unbandate > UNIX_TIMESTAMP() OR ab.unbandate = ab.bandate, ab.unbandate = ab.bandate, ipb.unbandate > UNIX_TIMESTAMP() OR ipb.unbandate = ipb.bandate, ipb.unbandate = ipb.bandate, aa.gmlevel, a.session_key FROM account a LEFT JOIN account_access aa ON a.id = aa.id LEFT JOIN account_banned ab ON ab.id = a.id AND ab.active = 1 LEFT JOIN ip_banned ipb ON ipb.ip = ? WHERE a.username = ? AND a.session_key IS NOT NULL

-- LOGIN_UPD_FAILEDLOGINS ASYNC
UPDATE account SET failed_logins = failed_logins + 1 WHERE username = ?

-- LOGIN_SEL_FAILEDLOGINS SYNCH
SELECT id, failed_logins FROM account WHERE username = ?

-- LOGIN_SEL_ACCOUNT_ID_BY_NAME SYNCH
SELECT id FROM account WHERE username = ?

-- LOGIN_SEL_ACCOUNT_LIST_BY_NAME SYNCH
SELECT id, username FROM account WHERE username = ?

-- LOGIN_SEL_ACCOUNT_INFO_BY_NAME ASYNC
SELECT a.id, a.session_key, a.last_ip, a.locked, a.lock_country, a.expansion, a.Flags, a.mutetime, a.locale, a.recruiter, a.os, a.totaltime, aa.gmlevel, ab.unbandate > UNIX_TIMESTAMP() OR ab.unbandate = ab.bandate, r.id FROM account a LEFT JOIN account_access aa ON a.id = aa.id AND aa.RealmID IN (-1, ?) LEFT JOIN account_banned ab ON a.id = ab.id AND ab.active = 1 LEFT JOIN account r ON a.id = r.recruiter WHERE a.username = ? AND a.session_key IS NOT NULL ORDER BY aa.RealmID DESC LIMIT 1

-- LOGIN_SEL_ACCOUNT_LIST_BY_EMAIL SYNCH
SELECT id, username FROM account WHERE email = ?

-- LOGIN_SEL_NUM_CHARS_ON_REALM SYNCH
SELECT numchars FROM realmcharacters WHERE realmid = ? AND acctid= ?

-- LOGIN_SEL_REALM_CHARACTER_COUNTS ASYNC
SELECT realmid, numchars FROM realmcharacters WHERE acctid = ?

-- LOGIN_SEL_ACCOUNT_BY_IP SYNCH
SELECT id, username FROM account WHERE last_ip = ?

-- LOGIN_INS_IP_BANNED ASYNC
INSERT INTO ip_banned (ip, bandate, unbandate, bannedby, banreason) VALUES (?, UNIX_TIMESTAMP(), UNIX_TIMESTAMP()+?, ?, ?)

-- LOGIN_DEL_IP_NOT_BANNED ASYNC
DELETE FROM ip_banned WHERE ip = ?

-- LOGIN_SEL_IP_BANNED_ALL SYNCH
SELECT ip, bandate, unbandate, bannedby, banreason FROM ip_banned WHERE (bandate = unbandate OR unbandate > UNIX_TIMESTAMP()) ORDER BY unbandate

-- LOGIN_SEL_IP_BANNED_BY_IP SYNCH
SELECT ip, bandate, unbandate, bannedby, banreason FROM ip_banned WHERE (bandate = unbandate OR unbandate > UNIX_TIMESTAMP()) AND ip LIKE CONCAT('%%', ?, '%%') ORDER BY unbandate

-- LOGIN_SEL_ACCOUNT_BY_ID SYNCH
SELECT 1 FROM account WHERE id = ?

-- LOGIN_INS_ACCOUNT_BANNED ASYNC
INSERT INTO account_banned VALUES (?, UNIX_TIMESTAMP(), UNIX_TIMESTAMP()+?, ?, ?, 1)

-- LOGIN_UPD_ACCOUNT_NOT_BANNED ASYNC
UPDATE account_banned SET active = 0 WHERE id = ? AND active != 0

-- LOGIN_DEL_REALM_CHARACTERS ASYNC
DELETE FROM realmcharacters WHERE acctid = ?

-- LOGIN_REP_REALM_CHARACTERS ASYNC
REPLACE INTO realmcharacters (numchars, acctid, realmid) VALUES (?, ?, ?)

-- LOGIN_SEL_SUM_REALM_CHARACTERS ASYNC
SELECT SUM(numchars) FROM realmcharacters WHERE acctid = ?

-- LOGIN_INS_ACCOUNT ASYNC
INSERT INTO account(username, salt, verifier, expansion, reg_mail, email, joindate) VALUES(?, ?, ?, ?, ?, ?, NOW())

-- LOGIN_INS_REALM_CHARACTERS_INIT ASYNC
INSERT INTO realmcharacters (realmid, acctid, numchars) SELECT realmlist.id, account.id, 0 FROM realmlist, account LEFT JOIN realmcharacters ON acctid=account.id WHERE acctid IS NULL

-- LOGIN_UPD_EXPANSION ASYNC
UPDATE account SET expansion = ? WHERE id = ?

-- LOGIN_UPD_ACCOUNT_LOCK ASYNC
UPDATE account SET locked = ? WHERE id = ?

-- LOGIN_UPD_ACCOUNT_LOCK_COUNTRY ASYNC
UPDATE account SET lock_country = ? WHERE id = ?

-- LOGIN_UPD_EMAIL ASYNC
UPDATE account SET email = ? WHERE id = ?

-- LOGIN_UPD_USERNAME ASYNC
UPDATE account SET username = ? WHERE id = ?

-- LOGIN_UPD_MUTE_TIME ASYNC
UPDATE account SET mutetime = ? , mutereason = ? , muteby = ? WHERE id = ?

-- LOGIN_UPD_MUTE_TIME_LOGIN ASYNC
UPDATE account SET mutetime = ? WHERE id = ?

-- LOGIN_UPD_LAST_IP ASYNC
UPDATE account SET last_ip = ? WHERE username = ?

-- LOGIN_UPD_LAST_ATTEMPT_IP ASYNC
UPDATE account SET last_attempt_ip = ? WHERE username = ?

-- LOGIN_UPD_ACCOUNT_ONLINE ASYNC
UPDATE account SET online = ? WHERE id = ?

-- LOGIN_UPD_UPTIME_PLAYERS ASYNC
UPDATE uptime SET uptime = ?, maxplayers = ? WHERE realmid = ? AND starttime = ?

-- LOGIN_UPD_REALM_ONLINE ASYNC
UPDATE realmlist SET flag = flag & ~? WHERE id = ?

-- LOGIN_DEL_OLD_LOGS ASYNC
DELETE FROM logs WHERE (time + ?) < ?

-- LOGIN_DEL_ACCOUNT_ACCESS ASYNC
DELETE FROM account_access WHERE id = ?

-- LOGIN_DEL_ACCOUNT_ACCESS_BY_REALM ASYNC
DELETE FROM account_access WHERE id = ? AND (RealmID = ? OR RealmID = -1)

-- LOGIN_INS_ACCOUNT_ACCESS ASYNC
INSERT INTO account_access (id,gmlevel,RealmID) VALUES (?, ?, ?)

-- LOGIN_GET_ACCOUNT_ID_BY_USERNAME SYNCH
SELECT id FROM account WHERE username = ?

-- LOGIN_GET_ACCOUNT_ACCESS_GMLEVEL SYNCH
SELECT gmlevel FROM account_access WHERE id = ?

-- LOGIN_GET_GMLEVEL_BY_REALMID SYNCH
SELECT gmlevel FROM account_access WHERE id = ? AND (RealmID = ? OR RealmID = -1)

-- LOGIN_GET_USERNAME_BY_ID SYNCH
SELECT username FROM account WHERE id = ?

-- LOGIN_SEL_CHECK_PASSWORD SYNCH
SELECT salt, verifier FROM account WHERE id = ?

-- LOGIN_SEL_CHECK_PASSWORD_BY_NAME SYNCH
SELECT salt, verifier FROM account WHERE username = ?

-- LOGIN_SEL_ACCOUNT_FLAG SYNCH
SELECT Flags FROM account WHERE id = ?

-- LOGIN_UPD_SET_ACCOUNT_FLAG ASYNC
UPDATE account SET Flags = ? WHERE id = ?

-- LOGIN_SEL_PINFO SYNCH
SELECT a.username, aa.gmlevel, a.email, a.reg_mail, a.last_ip, DATE_FORMAT(a.last_login, '%Y-%m-%d %T'), a.mutetime, a.mutereason, a.muteby, a.failed_logins, a.locked, a.OS FROM account a LEFT JOIN account_access aa ON (a.id = aa.id AND (aa.RealmID = ? OR aa.RealmID = -1)) WHERE a.id = ?

-- LOGIN_SEL_PINFO_BANS SYNCH
SELECT unbandate, bandate = unbandate, bannedby, banreason FROM account_banned WHERE id = ? AND active ORDER BY bandate ASC LIMIT 1

-- LOGIN_SEL_ACCOUNT_INFO_DETAILED SYNCH
SELECT a.username, aa.gmlevel, a.email, a.reg_mail, a.last_ip, DATE_FORMAT(a.last_login, '%Y-%m-%d %T'), a.mutetime, a.mutereason, a.muteby, a.failed_logins, a.locked, a.OS, a.expansion, a.Flags, DATE_FORMAT(a.joindate, '%Y-%m-%d %T'), a.totaltime, a.lock_country FROM account a LEFT JOIN account_access aa ON (a.id = aa.id AND (aa.RealmID = ? OR aa.RealmID = -1)) WHERE a.id = ? ORDER BY aa.RealmID DESC LIMIT 1

-- LOGIN_SEL_GM_ACCOUNTS SYNCH
SELECT a.username, aa.gmlevel FROM account a, account_access aa WHERE a.id=aa.id AND aa.gmlevel >= ? AND (aa.realmid = -1 OR aa.realmid = ?)

-- LOGIN_SEL_ACCOUNT_INFO SYNCH
SELECT a.username, a.last_ip, aa.gmlevel, a.expansion FROM account a LEFT JOIN account_access aa ON (a.id = aa.id) WHERE a.id = ? ORDER BY a.last_ip

-- LOGIN_SEL_ACCOUNT_ACCESS_GMLEVEL_TEST SYNCH
SELECT 1 FROM account_access WHERE id = ? AND gmlevel > ?

-- LOGIN_SEL_ACCOUNT_ACCESS SYNCH
SELECT a.id, aa.gmlevel, aa.RealmID FROM account a LEFT JOIN account_access aa ON (a.id = aa.id) WHERE a.username = ?

-- LOGIN_SEL_ACCOUNT_RECRUITER SYNCH
SELECT 1 FROM account WHERE recruiter = ?

-- LOGIN_SEL_BANS SYNCH
SELECT 1 FROM account_banned WHERE id = ? AND active = 1 UNION SELECT 1 FROM ip_banned WHERE ip = ?

-- LOGIN_SEL_ACCOUNT_WHOIS SYNCH
SELECT username, email, last_ip FROM account WHERE id = ?

-- LOGIN_SEL_REALMLIST_SECURITY_LEVEL SYNCH
SELECT allowedSecurityLevel from realmlist WHERE id = ?

-- LOGIN_UPD_REALMLIST_SECURITY_LEVEL ASYNC
UPDATE realmlist SET allowedSecurityLevel = ? WHERE id = ?

-- LOGIN_DEL_ACCOUNT ASYNC
DELETE FROM account WHERE id = ?

-- LOGIN_SEL_AUTOBROADCAST SYNCH
SELECT id, weight, text FROM autobroadcast WHERE realmid = ? OR realmid = -1

-- LOGIN_SEL_AUTOBROADCAST_LOCALIZED SYNCH
SELECT id, locale, text FROM autobroadcast_locale WHERE realmid = ? OR realmid = -1

-- LOGIN_INS_AUTOBROADCAST SYNCH
INSERT INTO autobroadcast (realmid, weight, text) VALUES (?, ?, ?)

-- LOGIN_DEL_AUTOBROADCAST SYNCH
DELETE FROM autobroadcast WHERE id = ? AND (realmid = ? OR realmid = -1)

-- LOGIN_INS_AUTOBROADCAST_LOCALE SYNCH
REPLACE INTO autobroadcast_locale (realmid, id, locale, text) VALUES (?, ?, ?, ?)

-- LOGIN_DEL_AUTOBROADCAST_LOCALE SYNCH
DELETE FROM autobroadcast_locale WHERE id = ? AND (realmid = ? OR realmid = -1)

-- LOGIN_SEL_AUTOBROADCAST_BY_ID SYNCH
SELECT 1 FROM autobroadcast WHERE id = ? AND (realmid = ? OR realmid = -1)

-- LOGIN_SEL_AUTOBROADCAST_LOCALE_BY_ID SYNCH
SELECT locale, text FROM autobroadcast_locale WHERE (realmid = ? OR realmid = -1) AND id = ?

-- LOGIN_SEL_AUTOBROADCAST_MAX_ID SYNCH
SELECT MAX(id) FROM autobroadcast WHERE realmid = ? OR realmid = -1

-- LOGIN_SEL_MOTD SYNCH
SELECT text FROM motd WHERE realmid = ? OR realmid = -1 ORDER BY realmid DESC

-- LOGIN_SEL_MOTD_LOCALE SYNCH
SELECT locale, text FROM motd_localized WHERE realmid = ? OR realmid = -1 ORDER BY realmid DESC

-- LOGIN_REP_MOTD ASYNC
REPLACE INTO motd (realmid, text) VALUES (?, ?)

-- LOGIN_REP_MOTD_LOCALE ASYNC
REPLACE INTO motd_localized (realmid, locale, text) VALUES (?, ?, ?)

-- LOGIN_SEL_LAST_ATTEMPT_IP SYNCH
SELECT last_attempt_ip FROM account WHERE id = ?

-- LOGIN_SEL_LAST_IP SYNCH
SELECT last_ip FROM account WHERE id = ?

-- LOGIN_INS_ALDL_IP_LOGGING ASYNC
INSERT INTO logs_ip_actions (account_id,character_guid,type,ip,systemnote,unixtime,time) VALUES (?, ?, ?, (SELECT last_ip FROM account WHERE id = ?), ?, unix_timestamp(NOW()), NOW())

-- LOGIN_INS_FACL_IP_LOGGING ASYNC
INSERT INTO logs_ip_actions (account_id,character_guid,type,ip,systemnote,unixtime,time) VALUES (?, ?, ?, (SELECT last_attempt_ip FROM account WHERE id = ?), ?, unix_timestamp(NOW()), NOW())

-- LOGIN_INS_CHAR_IP_LOGGING ASYNC
INSERT INTO logs_ip_actions (account_id,character_guid,type,ip,systemnote,unixtime,time) VALUES (?, ?, ?, ?, ?, unix_timestamp(NOW()), NOW())

-- LOGIN_INS_FALP_IP_LOGGING ASYNC
INSERT INTO logs_ip_actions (account_id,character_guid,type,ip,systemnote,unixtime,time) VALUES (?, 0, 1, ?, ?, unix_timestamp(NOW()), NOW())

-- LOGIN_INS_ACCOUNT_MUTE ASYNC
INSERT INTO account_muted VALUES (?, UNIX_TIMESTAMP(), ?, ?, ?)

-- LOGIN_SEL_ACCOUNT_MUTE_INFO SYNCH
SELECT mutedate, mutetime, mutereason, mutedby FROM account_muted WHERE guid = ? ORDER BY mutedate ASC

-- LOGIN_DEL_ACCOUNT_MUTED ASYNC
DELETE FROM account_muted WHERE guid = ?

-- LOGIN_INS_LOG ASYNC
INSERT INTO logs (time, realm, type, level, string) VALUES (?, ?, ?, ?, ?)

-- LOGIN_SEL_SECRET_DIGEST SYNCH
SELECT digest FROM secret_digest WHERE id = ?

-- LOGIN_INS_SECRET_DIGEST ASYNC
INSERT INTO secret_digest (id, digest) VALUES (?,?)

-- LOGIN_DEL_SECRET_DIGEST ASYNC
DELETE FROM secret_digest WHERE id = ?

-- LOGIN_SEL_ACCOUNT_TOTP_SECRET SYNCH
SELECT totp_secret FROM account WHERE id = ?

-- LOGIN_UPD_ACCOUNT_TOTP_SECRET ASYNC
UPDATE account SET totp_secret = ? WHERE id = ?

-- LOGIN_INS_UPTIME SYNCH
INSERT INTO uptime (realmid, starttime, uptime, revision) VALUES (?, ?, 0, ?)

-- LOGIN_UPD_UPTIME_SHUTDOWN SYNCH
UPDATE uptime SET uptime = ?, maxplayers = ?, EndTime = ?, ShutdownType = ?, ExitCode = ?, ShutdownReason = ? WHERE realmid = ? AND starttime = ?

-- LOGIN_SEL_UPTIME_PREVIOUS SYNCH
SELECT starttime, uptime, EndTime, ShutdownType, ShutdownReason FROM uptime WHERE realmid = ? ORDER BY starttime DESC LIMIT 1

-- LOGIN_SEL_UPTIME_MAXPLAYERS SYNCH
SELECT MAX(maxplayers) FROM uptime WHERE realmid = ?

-- LOGIN_GET_EMAIL_BY_ID SYNCH
SELECT email FROM account WHERE id = ?

-- LOGIN_SEL_RBAC_ACCOUNT_PERMISSIONS BOTH
SELECT permissionId, granted FROM rbac_account_permissions WHERE accountId = ? AND (realmId = ? OR realmId = -1) ORDER BY permissionId, realmId

-- LOGIN_INS_RBAC_ACCOUNT_PERMISSION ASYNC
INSERT INTO rbac_account_permissions (accountId, permissionId, granted, realmId) VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE granted = VALUES(granted)

-- LOGIN_DEL_RBAC_ACCOUNT_PERMISSION ASYNC
DELETE FROM rbac_account_permissions WHERE accountId = ? AND permissionId = ? AND (realmId = ? OR realmId = -1)

-- LOGIN_SEL_RBAC_DEFAULT_PERMISSIONS SYNCH
SELECT secId, permissionId FROM rbac_default_permissions WHERE (realmId = ? OR realmId = -1) ORDER BY secId ASC

-- LOGIN_UPD_ALL_REALMS_OFFLINE SYNCH
UPDATE realmlist SET flag = flag | ?

-- LOGIN_UPD_REALM_STARTING SYNCH
UPDATE realmlist SET flag = (flag & ~?) | ? WHERE id = ?

-- LOGIN_UPD_REALM_READY SYNCH
UPDATE realmlist SET flag = flag & ~?, population = 0 WHERE id = ?

-- LOGIN_UPD_REALM_OFFLINE SYNCH
UPDATE realmlist SET flag = flag | ? WHERE id = ?

-- LOGIN_UPD_CLEAR_ONLINE SYNCH
UPDATE account SET online = 0 WHERE online = ?

-- LOGIN_SEL_REALM SYNCH
SELECT id, name, address, localAddress, localSubnetMask, port, icon, flag, timezone, allowedSecurityLevel, population, gamebuild FROM realmlist WHERE id = ?

-- LOGIN_SEL_PERMISSIONS SYNCH
SELECT id, name FROM rbac_permissions

-- LOGIN_SEL_LINKED_PERMISSIONS SYNCH
SELECT id, linkedId FROM rbac_linked_permissions ORDER BY id ASC

-- LOGIN_UPD_TOTAL_TIME ASYNC
UPDATE account SET totaltime = ? WHERE id = ?

-- LOGIN_UPD_REALM_TYPE ASYNC
UPDATE realmlist SET icon = ?, timezone = ? WHERE id = ?

-- LOGIN_UPD_REMOVE_FLAG ASYNC
UPDATE account SET Flags = Flags & ~? WHERE id = ?

-- LOGIN_UPD_ADD_FLAG ASYNC
UPDATE account SET Flags = Flags | ? WHERE id = ?

-- LOGIN_SEL_BAN_HISTORY SYNCH
SELECT FROM_UNIXTIME(bandate, '%Y-%m-%d..%H:%i:%s') as bandate, unbandate-bandate, active, unbandate, banreason, bannedby FROM account_banned WHERE id = ? ORDER BY bandate ASC

-- LOGIN_SEL_IP_HISTORY SYNCH
SELECT ip, FROM_UNIXTIME(bandate, '%Y-%m-%d %H:%i:%s'), FROM_UNIXTIME(unbandate, '%Y-%m-%d %H:%i:%s'), IF (unbandate > UNIX_TIMESTAMP(), unbandate - UNIX_TIMESTAMP(), 0) AS timeRemaining, banreason, bannedby, CAST(unbandate - bandate = 0 AS UNSIGNED) AS permanent FROM ip_banned WHERE ip = ?

-- LOGIN_SEL_BANNED_NAME SYNCH
SELECT account.username FROM account, account_banned WHERE account_banned.id=? AND account_banned.id=account.id

-- LOGIN_SEL_BAN_DATES SYNCH
SELECT bandate, unbandate, bannedby, banreason FROM account_banned WHERE id = ? ORDER BY unbandate

-- LOGIN_SEL_PORT SYNCH
SELECT port FROM realmlist WHERE id = ?

-- LOGIN_SEL_LATEST_UPDATE SYNCH
SELECT name FROM updates ORDER BY name DESC LIMIT 1

-- LOGIN_SEL_BUILD_INFO SYNCH
SELECT majorVersion, minorVersion, bugfixVersion, hotfixVersion, build, winChecksumSeed, macChecksumSeed FROM build_info ORDER BY build ASC

-- LOGIN_SEL_TOTP_SECRETS SYNCH
SELECT id, totp_secret FROM account

-- LOGIN_GUARD_SESSION_KEY ASYNC REQUIRE_ONE
SELECT id FROM account WHERE id = ? AND session_key = ? FOR UPDATE

-- LOGIN_GUARD_ONLINE ASYNC REQUIRE_ONE
SELECT id FROM account WHERE id = ? AND online = ? FOR UPDATE
