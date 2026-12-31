"""Integration probe. Use only on an idle, project-owned PostgreSQL cluster."""
import fcntl
import getpass
import os
from pathlib import Path
import subprocess as sp

root = Path(os.environ["AC"]).resolve()
# Do not restart between two short-lived connections of stack.sh compare.
(root / "stack").mkdir(exist_ok=True)
lock = (root / "stack/lock").open("a")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    raise SystemExit("Another stack command is running")

data = root / "pg"
socket = root / "run"
port = os.environ.get("PGPORT", "5432")


def query(sql):
    return sp.check_output(["psql", "-XAt", "-h", socket, "-p", port, "-d", "wow_pg_auth",
                            "-v", "ON_ERROR_STOP=1", "-c", sql], text=True).strip()


if os.environ.get("PGHOSTADDR") or os.environ.get("PGSERVICE") or query("SHOW data_directory") != str(data):
    raise SystemExit("Expected the project socket and data directory")
if query("SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend' AND pid<>pg_backend_pid()") != "0":
    raise SystemExit("Other clients are connected. Stop the realm first.")

command = [root / "build/src/server/database/postgres_check", f"{socket};{port};{getpass.getuser()};;wow_pg_auth"]
with sp.Popen(command, stdin=sp.PIPE, stdout=sp.PIPE, text=True) as probe:
    try:
        for line in probe.stdout:
            print(line, end="")
            if line.strip() == "Restart ready":
                sp.run(["pg_ctl", "-D", data, "-m", "fast", "-l", root / "postgres.log", "-w", "restart"], check=True)
                probe.stdin.write("resumed\n")
                probe.stdin.flush()
        if probe.wait() != 0:
            raise SystemExit("PostgreSQL driver check failed")
    finally:
        if probe.poll() is None:
            probe.terminate()
