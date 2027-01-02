"""Exercise the deployed PostgreSQL schema and the actual overrides in a rolled-back fixture."""
import os
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "project"))
from query_sources import contents
queries = {}
for filename in ["auth.sql", "auth.postgres.sql"]:
    text = contents(filename)
    for record in text.strip().split("\n\n"):
        header, sql = record.splitlines()
        numbers = iter(range(1, 256))
        queries[header.split()[1]] = re.sub(r"\?", lambda _: "$" + str(next(numbers)), sql)

commands = ["BEGIN", "SET LOCAL search_path TO wow_auth,pg_catalog", "SET LOCAL TIME ZONE 'UTC'"]
commands.extend(f"PREPARE {name} AS {sql}" for name, sql in queries.items())
commands.extend([
    "INSERT INTO account (id, username, salt, verifier, last_login) VALUES "
    "(4294967295, 'Éléonore', decode(repeat('00ff',16),'hex'), decode(repeat('ff',32),'hex'), NULL)",
    "EXECUTE LOGIN_SEL_ACCOUNT_ID_BY_NAME('éléonore')",
    "EXECUTE LOGIN_UPD_LOGONPROOF(decode(repeat('00ff',20),'hex'), '127.0.0.1', 'enUS', 'Win', 'ÉLÉONORE')",
    "SELECT length(session_key), last_login IS NOT NULL FROM account WHERE id=4294967295",
    "EXECUTE LOGIN_REP_REALM_CHARACTERS(1, 4294967295, 1)",
    "EXECUTE LOGIN_REP_REALM_CHARACTERS(255, 4294967295, 1)",
    "EXECUTE LOGIN_SEL_NUM_CHARS_ON_REALM(1,4294967295)",
    "INSERT INTO account_banned VALUES(4294967295, 1, 2, 'console', 'check', 1)",
    "EXECUTE LOGIN_SEL_BAN_HISTORY(4294967295)",
    "ROLLBACK",
])
if os.getenv("PGHOSTADDR") or os.getenv("PGSERVICE"):
    raise SystemExit("Use the local project socket")
rows = subprocess.check_output(
    ["psql", "-XqAt", "-h", Path(os.environ["AC"]) / "run", "-d", "wow_pg_auth", "-v", "ON_ERROR_STOP=1"],
    input=";\n".join(commands) + ";\n", text=True).splitlines()
expected = ["4294967295", "40|t", "255", "1970-01-01..00:00:01|1|1|2|check|console"]
if rows != expected:
    raise SystemExit(f"Unexpected fixture output {rows!r}")
print(f"Prepared {len(queries)} queries. Case, bytes, dates, unsigned limits and repeated upsert passed.")
