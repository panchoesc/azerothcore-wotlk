"""Local test realm account lookup shared by the runner and status page."""
import getpass
import os
from pathlib import Path
import re
import subprocess


def configured_port(path, key):
    port = re.search(rf"^{key}\s*=\s*(\d+)\s*$", path.read_text(), re.M)
    if not port or not 0 < int(port[1]) < 65536:
        raise ValueError(f"Check {key} in {path}")
    return int(port[1])


def profile(state):
    if state.get("auth") == "postgres":
        return "wow_pg"
    if state.get("benchmark") and state.get("trial"):
        trial = state["trial"]
        if not re.fullmatch(r"wow_trial_[0-9]+", trial):
            raise ValueError("Invalid benchmark database prefix")
        return trial
    return "wow_pair" if state.get("benchmark") else "acore"


def postgres(query):
    root = Path(os.environ["AC"]).resolve()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    return subprocess.check_output(
        ["psql", "-XqAt", "-h", root / "run", "-p", os.getenv("PGPORT", "5432"),
         "-U", getpass.getuser(), "-d", "wow_pg_auth", "-v", "ON_ERROR_STOP=1", "-c", query],
        env=env, text=True, timeout=8).strip()


def accounts(prefix):
    if not re.fullmatch(r"[a-zA-Z0-9_]+", prefix):
        raise ValueError("Invalid bot prefix")
    rows = postgres(f"""BEGIN READ ONLY;
        SELECT id FROM wow_auth.account WHERE username COLLATE "default" ILIKE '{prefix}%';
        COMMIT;""")
    return ",".join(str(int(row)) for row in rows.splitlines()) or "NULL"


def bot_source(mode, prefix="RNDBOT", auth_db="acore_auth", char_db="acore_characters"):
    if mode == "wow_pg":
        return "wow_pg_characters", "", f"c.account IN ({accounts(prefix)})"
    if mode == "wow_pair" or re.fullmatch(r"wow_trial_[0-9]+", mode):
        auth_db, char_db = mode + "_auth", mode + "_characters"
    if not all(re.fullmatch(r"\w+", name) for name in (prefix, auth_db, char_db)):
        raise ValueError("Invalid database or prefix")
    return char_db, f"JOIN {auth_db}.account a ON a.id=c.account", f"a.username LIKE '{prefix.upper()}%'"
