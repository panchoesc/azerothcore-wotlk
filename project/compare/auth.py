"""Deterministic auth data, bindings and extra executions for the parity runner."""
from pathlib import Path

schema = "wow_auth"
mysql_dirs = [Path("data/sql") / folder for folder in
              ("base/db_auth", "updates/db_auth", "updates/pending_db_auth")]
partial = False


def postgres_schemas():
    return [Path("project/sql/postgres/auth/schema.sql")]


def load_mysql(run):
    for folder in mysql_dirs:
        for file in sorted(folder.glob("*.sql")):
            run(file.read_text())


ip = "10.0.0.1"
new_ip = "10.0.0.2"
name = "élÈNE"
mail = "user@example.test"
note = "O'Brien\\café"
maximum = 4294967295
salt = bytes(range(32))
verifier = b"\xff\x00" * 16
key = b"\x00\xab" * 20
otp = b"\x00\xff" * 64

# Parents precede children. Explicit timestamps and IDs keep the fixture independent
# of server clocks and sequence allocation during schema installation.
rows = {
    "account(id,username,salt,verifier,session_key,totp_secret,email,joindate,last_ip,"
    "failed_logins,online,flags,recruiter,last_login)": [
        (1, "Élène", salt, verifier, key, otp, mail, "2020-01-01", ip, 3, 1, 4, 0, None),
        (2, "Recruited", verifier, salt, None, None, "", "2020-01-01", new_ip, 0, 0,
         maximum, 1, "2021-01-01")],
    "account_access(id,gmlevel,realmid)": [(1, 2, -1)],
    "account_banned": [(1, 100, 100, "console", note, 1), (2, 100, 200, "gm", "old", 1)],
    "account_muted": [(1, 200, 500, "console", note)],
    "autobroadcast": [(1, 1, 2, note)],
    "autobroadcast_locale": [(1, 1, "frFR", note)],
    "build_info(build,majorversion)": [(12340, 3)],
    "ip_banned": [(ip, 100, 100, "console", note), ("10.0.0.3", 100, 200, "gm", "old")],
    "logs": [(100, 1, "test", 1, note)],
    "motd": [(1, note)],
    "motd_localized": [(1, "frFR", note)],
    "rbac_permissions": [(1, "start"), (2, "end")],
    "rbac_account_permissions": [(1, 1, 1, -1)],
    "rbac_default_permissions": [(1, 1, -1)],
    "rbac_linked_permissions": [(1, 2)],
    "realmcharacters": [(1, 1, 5)],
    "realmlist(id,name,port,flag,population)": [(1, "Local", 18085, 2, 0.5)],
    "secret_digest": [(1, "test")],
    "updates(name,timestamp)": [("001", "2020-01-01")],
    "uptime(realmid,starttime)": [(1, 100)],
}
identities = {"account": 3, "autobroadcast": 2, "realmlist": 2, "logs_ip_actions": 1}

# Explicitly opt each statement in, including ones with no parameters.
cases = {}


def bind(names, *args):
    for suffix in names.split():
        key = "LOGIN_" + suffix
        if key in cases:
            raise ValueError(key)
        cases[key] = [args]


bind("""SEL_REALMLIST DEL_EXPIRED_IP_BANS UPD_EXPIRED_ACCOUNT_BANS SEL_ACCOUNT_BANNED_ALL
SEL_IP_BANNED_ALL INS_REALM_CHARACTERS_INIT SEL_PERMISSIONS SEL_LINKED_PERMISSIONS
SEL_LATEST_UPDATE SEL_BUILD_INFO SEL_TOTP_SECRETS""")
bind("""SEL_ACCOUNT_INFO SEL_ACCOUNT_BANNED DEL_ACCOUNT_BANNED SEL_REALM_CHARACTER_COUNTS SEL_ACCOUNT_BY_ID
UPD_ACCOUNT_NOT_BANNED DEL_REALM_CHARACTERS SEL_SUM_REALM_CHARACTERS DEL_ACCOUNT_ACCESS
GET_ACCOUNT_ACCESS_GMLEVEL GET_USERNAME_BY_ID SEL_CHECK_PASSWORD SEL_ACCOUNT_FLAG SEL_PINFO_BANS
SEL_ACCOUNT_RECRUITER SEL_ACCOUNT_WHOIS SEL_REALMLIST_SECURITY_LEVEL DEL_ACCOUNT SEL_AUTOBROADCAST
SEL_AUTOBROADCAST_LOCALIZED SEL_AUTOBROADCAST_MAX_ID SEL_MOTD SEL_MOTD_LOCALE SEL_LAST_ATTEMPT_IP
SEL_LAST_IP SEL_ACCOUNT_MUTE_INFO DEL_ACCOUNT_MUTED SEL_SECRET_DIGEST DEL_SECRET_DIGEST
SEL_ACCOUNT_TOTP_SECRET SEL_UPTIME_PREVIOUS SEL_UPTIME_MAXPLAYERS GET_EMAIL_BY_ID
SEL_RBAC_DEFAULT_PERMISSIONS UPD_ALL_REALMS_OFFLINE UPD_CLEAR_ONLINE SEL_REALM SEL_BAN_HISTORY
SEL_BANNED_NAME SEL_BAN_DATES SEL_PORT""", 1)
bind("""SEL_NUM_CHARS_ON_REALM UPD_ACCOUNT_LOCK DEL_ACCOUNT_ACCESS_BY_REALM GET_GMLEVEL_BY_REALMID
SEL_PINFO SEL_ACCOUNT_INFO_DETAILED SEL_GM_ACCOUNTS SEL_ACCOUNT_ACCESS_GMLEVEL_TEST
DEL_AUTOBROADCAST DEL_AUTOBROADCAST_LOCALE SEL_AUTOBROADCAST_BY_ID SEL_AUTOBROADCAST_LOCALE_BY_ID
SEL_RBAC_ACCOUNT_PERMISSIONS UPD_REALM_OFFLINE UPD_ADD_FLAG""", 1, 1)
bind("""UPD_FAILEDLOGINS SEL_FAILEDLOGINS SEL_ACCOUNT_ID_BY_NAME SEL_ACCOUNT_LIST_BY_NAME
GET_ACCOUNT_ID_BY_USERNAME SEL_CHECK_PASSWORD_BY_NAME SEL_ACCOUNT_ACCESS""", name)
bind("SEL_ACCOUNT_PREFIX SEL_ACCOUNT_PREFIX_ORDERED SEL_ACCOUNT_BANNED_BY_USERNAME", "el")
bind("SEL_IP_INFO SEL_IP_BANNED SEL_ACCOUNT_BY_IP DEL_IP_NOT_BANNED SEL_IP_BANNED_BY_IP SEL_IP_HISTORY", ip)
bind("INS_IP_AUTO_BANNED", new_ip, 300)
bind("INS_ACCOUNT_AUTO_BANNED", 1, 300)
bind("UPD_LOGON", verifier, salt, 1)
bind("UPD_LOGONPROOF", key[::-1], new_ip, "deDE", "Win", name)
bind("SEL_LOGONCHALLENGE SEL_RECONNECTCHALLENGE", ip, name)
bind("SEL_ACCOUNT_INFO_BY_NAME", 1, name)
bind("SEL_ACCOUNT_LIST_BY_EMAIL", mail.upper())
bind("INS_IP_BANNED", new_ip, 300, "admin", note)
bind("INS_ACCOUNT_BANNED", 1, 300, "admin", note)
bind("REP_REALM_CHARACTERS", 255, 1, 1)
bind("INS_ACCOUNT", note, salt, verifier, 2, mail, mail)
bind("UPD_EXPANSION UPD_REALM_ONLINE UPD_REALMLIST_SECURITY_LEVEL UPD_REALM_READY", 2, 1)
bind("UPD_ACCOUNT_LOCK_COUNTRY", "US", 1)
bind("UPD_EMAIL UPD_USERNAME", note, 1)
bind("UPD_MUTE_TIME", -500, note, "gm", 1)
bind("UPD_MUTE_TIME_LOGIN", 1234, 1)
bind("UPD_LAST_IP UPD_LAST_ATTEMPT_IP", new_ip, name)
bind("UPD_ACCOUNT_ONLINE", 0, 1)
bind("GUARD_ONLINE", 1, 1)
bind("GUARD_SESSION_KEY", 1, key)
bind("UPD_UPTIME_PLAYERS", maximum, 65535, 1, 100)
bind("DEL_OLD_LOGS", 10, 200)
bind("INS_ACCOUNT_ACCESS", 2, 3, -1)
bind("UPD_SET_ACCOUNT_FLAG UPD_TOTAL_TIME", maximum, 1)
bind("SEL_BANS", 1, ip)
bind("INS_AUTOBROADCAST", 1, 255, note)
bind("INS_AUTOBROADCAST_LOCALE", 1, 1, "frFR", "updated")
bind("REP_MOTD", 1, "updated")
bind("REP_MOTD_LOCALE", 1, "frFR", "updated")
bind("INS_ALDL_IP_LOGGING INS_FACL_IP_LOGGING", 1, maximum, 1, 1, note)
bind("INS_CHAR_IP_LOGGING", 1, maximum, 1, ip, note)
bind("INS_FALP_IP_LOGGING", 1, ip, note)
bind("INS_ACCOUNT_MUTE", 1, maximum, "gm", note)
bind("INS_LOG", maximum, 1, "type", 2, note)
bind("INS_SECRET_DIGEST", maximum, note)
bind("UPD_ACCOUNT_TOTP_SECRET", otp[::-1], 1)
bind("INS_UPTIME", 1, 300, note)
bind("UPD_UPTIME_SHUTDOWN", 300, 65535, 400, 1, 0, note, 1, 100)
bind("INS_RBAC_ACCOUNT_PERMISSION", 1, 1, 0, -1)
bind("DEL_RBAC_ACCOUNT_PERMISSION", 1, 1, -1)
bind("UPD_REALM_STARTING", 2, 4, 1)
bind("UPD_REALM_TYPE", 2, 3, 1)
bind("UPD_REMOVE_FLAG", 4, 1)

for suffix, second in {
    "REP_MOTD": (1, note), "REP_MOTD_LOCALE": (1, "FRfr", note),
    "INS_AUTOBROADCAST_LOCALE": (1, 1, "FRfr", note),
    "INS_RBAC_ACCOUNT_PERMISSION": (1, 1, 1, -1),
    "REP_REALM_CHARACTERS": (0, 1, 1), "SEL_PINFO": (1, 2),
    "SEL_ACCOUNT_ID_BY_NAME": ("ELENE",), "SEL_ACCOUNT_BY_ID": (maximum,),
}.items():
    cases["LOGIN_" + suffix].append(second)
