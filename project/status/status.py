#!/usr/bin/env python3
"""Read-only status page for the server and its bots. Usage: project/status/README.md."""
import argparse
import json
import os
import re
import signal
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from realm import bot_source, configured_port, profile

ENV = os.environ.get
HOST = ENV("WOW_STATUS_HOST", "127.0.0.1")
PORT = int(ENV("WOW_STATUS_PORT", "8090"))
RUN_DIR = Path(ENV("WOW_STATUS_DIR", "/tmp/wow-status"))
STATE_FILE = RUN_DIR / "state.json"
PID_FILE = RUN_DIR / "page.pid"
CLASSES = {1: "Warrior", 2: "Paladin", 3: "Hunter", 4: "Rogue", 5: "Priest", 6: "Death Knight", 7: "Shaman",
           8: "Mage", 9: "Warlock", 11: "Druid"}

# Database access. All SQL lives here so the later move to Postgres changes one place.
DB_HOST = ENV("WOW_STATUS_DB_HOST", "127.0.0.1")
DB_PORT = ENV("WOW_STATUS_DB_PORT", "3306")
DB_USER = ENV("WOW_STATUS_DB_USER", "wow_status")
DB_PASSWORD = ENV("WOW_STATUS_DB_PASSWORD", "wow_status")  # local test login that can only read
AUTH_DB = ENV("WOW_AUTH_DB", "acore_auth")
CHAR_DB = ENV("WOW_CHAR_DB", "acore_characters")
BOT_PREFIX = ENV("WOW_BOT_PREFIX", "rndbot")


def world_port():
    if ENV("WOW_WORLD_PORT"):
        return int(ENV("WOW_WORLD_PORT"))
    config = Path(ENV("AC", HERE.parents[2] / "ac")) / "dist/etc/worldserver.conf"
    if not config.exists():
        config = HERE.parents[1] / "src/server/apps/worldserver/worldserver.conf.dist"
    return configured_port(config, "WorldServerPort")


def online_bots_sql(mode="acore"):
    db, join, predicate = bot_source(mode, BOT_PREFIX, AUTH_DB, CHAR_DB)
    return (f"SELECT c.guid, c.name, c.class, c.level, c.zone, c.xp, c.totaltime, c.money, c.position_x, "
            f"c.position_y FROM {db}.characters c {join} WHERE c.online = 1 AND {predicate} ORDER BY c.name")


def current_profile():
    logs = ENV("WOW_LOGS_DIR")
    if logs:
        run = Path(logs) / "run.json"
        if run.exists():
            return profile(json.loads(run.read_text()))
    return "acore"


def setup_sql():
    mode = current_profile()
    char_db = CHAR_DB if mode == "acore" else mode + "_characters"
    auth_db = AUTH_DB if mode == "acore" else mode + "_auth"
    out = []
    for host in ("localhost", "127.0.0.1"):
        user = f"'{DB_USER}'@'{host}'"
        out += [f"CREATE USER IF NOT EXISTS {user} IDENTIFIED BY '{DB_PASSWORD}'",
                f"GRANT SELECT ON {char_db}.characters TO {user}"]
        if mode != "wow_pg":
            out.append(f"GRANT SELECT (id, username) ON {auth_db}.account TO {user}")
    return ";\n".join(out) + ";\n"


def query(sql):
    done = subprocess.run(["mysql", f"-h{DB_HOST}", f"-P{DB_PORT}", f"-u{DB_USER}", "-N", "-B", "-e", sql],
                          env={**os.environ, "MYSQL_PWD": DB_PASSWORD}, capture_output=True, text=True, timeout=8)
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or "mysql failed")
    return [line.split("\t") for line in done.stdout.splitlines()]


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_text(path, limit=200_000):
    """The last `limit` bytes of a file, or "" when it cannot be read."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - limit))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def find_worldserver():
    for proc in Path("/proc").glob("[0-9]*"):
        if read_text(proc / "comm").strip() != "worldserver":
            continue
        fields = read_text(proc / "stat").rpartition(") ")[2].split()
        if fields and fields[0] != "Z":
            return int(proc.name), fields
    return None


def process_env(pid):
    try:
        raw = Path(f"/proc/{pid}/environ").read_bytes()
    except OSError:
        return {}
    return dict(item.split("=", 1) for item in raw.decode("utf-8", "replace").split("\0") if "=" in item)


def listening(port):
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        for line in read_text(table, 10_000_000).splitlines()[1:]:
            parts = line.split()
            if len(parts) > 3 and parts[3] == "0A" and int(parts[1].rsplit(":", 1)[1], 16) == port:
                return True
    return False


def server_status(state):
    out = {"observed_at": now(), "state": "down", "uptime_seconds": None, "memory_mb": None, "cpu_percent": None}
    found = find_worldserver()
    if not found:
        state.pop("cpu", None)
        return out, {}
    pid, fields = found
    tick = os.sysconf("SC_CLK_TCK")
    boot_uptime = float(read_text("/proc/uptime").split()[0])
    uptime = max(0.001, boot_uptime - int(fields[19]) / tick)
    used = (int(fields[11]) + int(fields[12])) / tick
    last = state.get("cpu")
    if last and last["pid"] == pid and boot_uptime - last["at"] >= 1:
        cpu = 100 * (used - last["used"]) / (boot_uptime - last["at"])
    else:
        cpu = 100 * used / uptime  # first sample: average since start
    state["cpu"] = {"pid": pid, "at": boot_uptime, "used": used}
    out.update(state="up" if listening(world_port()) else "starting", uptime_seconds=int(uptime),
               memory_mb=int(fields[21]) * os.sysconf("SC_PAGE_SIZE") // (1024 * 1024), cpu_percent=round(cpu, 1))
    env = process_env(pid)
    for key in ("AC_PLAYERBOTS_MAX_RANDOM_BOTS", "AC_LOGS_DIR", "AC_DATA_DIR"):
        if env.get(key):
            state[key] = env[key]
        else:
            state.pop(key, None)
    return out, env


def zone_names(data_dir, cache={}):
    """Area id to English name from the client's AreaTable.dbc. Empty when the file is missing."""
    if data_dir not in cache:
        try:
            raw = Path(data_dir, "dbc", "AreaTable.dbc").read_bytes()
            magic, count, _, size, _ = struct.unpack_from("<4s4i", raw)
            strings = raw[20 + count * size:]
            names = {}
            for i in range(count if magic == b"WDBC" else 0):
                area = struct.unpack_from("<i", raw, 20 + i * size)[0]
                offset = struct.unpack_from("<i", raw, 20 + i * size + 11 * 4)[0]
                names[area] = strings[offset:strings.index(b"\0", offset)].decode("utf-8", "replace")
            cache[data_dir] = names
        except (OSError, struct.error, ValueError):
            return {}
    return cache[data_dir]


def requested_bots(state):
    if state.get("AC_PLAYERBOTS_MAX_RANDOM_BOTS", "").isdigit():
        return int(state["AC_PLAYERBOTS_MAX_RANDOM_BOTS"])
    conf = read_text(ENV("WOW_PLAYERBOTS_CONF", "/opt/wow/server/etc/modules/playerbots.conf"))
    found = re.search(r"(?m)^AiPlayerbot\.MaxRandomBots\s*=\s*(\d+)", conf)
    return int(found.group(1)) if found else None


def bot_status(state, server, data_dir):
    at = now()
    out = {"observed_at": at, "requested": requested_bots(state), "online": None, "list": []}
    if server["state"] == "down":
        out["online"] = 0  # the database keeps online=1 after a crash, so it is not asked
        return out, None
    try:
        mode = current_profile()
        if state.get("profile") != mode:
            state["profile"] = mode
            state.pop("bots", None)
        rows = query(online_bots_sql(mode))
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        return out, redact(str(error))[:300]
    zones = zone_names(data_dir)
    seen = state.setdefault("bots", {})
    for guid, name, cls, level, zone, *saved in rows:
        mark = [level, zone, *saved]
        old = seen.get(guid)
        if not old:
            old = seen[guid] = {"mark": mark, "changed_at": None, "since": at}
        elif old["mark"] != mark:
            old.update(mark=mark, changed_at=at)
        out["list"].append({"name": name, "class": CLASSES.get(int(cls), f"Class {cls}"), "level": int(level),
                            "zone_id": int(zone), "zone": zones.get(int(zone), f"Zone {zone}"),
                            "saved_changed_at": old["changed_at"], "watched_since": old["since"],
                            "observed_at": at})
    out["online"] = len(rows)
    return out, None


def redact(text):
    """Hide database connection strings ("host;port;user;password;db") and password settings."""
    text = re.sub(r"[^\s;'\"]*;\d+;[^;\s]*;[^;\s]*;\w+", "<connection string>", text)
    return re.sub(r"(?i)(password\s*[=:]\s*)(?!YES\b|NO\b)\S+", r"\1<hidden>", text)


def error_status(state, logs_dir):
    at = now()
    seen = state.get("errors", {})
    items, fresh = [], {}
    lines = [line.strip() for line in read_text(Path(logs_dir, "Errors.log")).splitlines() if line.strip()]
    for line in lines[-20:]:
        stamp = re.match(r"(\d{4}-\d\d-\d\d)_(\d\d:\d\d:\d\d)\s+(.*)", line)
        fresh[line] = seen.get(line, at)
        items.append({"text": redact(stamp.group(3) if stamp else line)[:500],
                      "logged_at": f"{stamp.group(1)} {stamp.group(2)}" if stamp else None,
                      "first_seen_at": fresh[line]})
    state["errors"] = fresh
    return {"observed_at": at, "log_found": Path(logs_dir, "Errors.log").is_file(), "items": items[::-1]}


def report_path(given=None):
    if given or ENV("WOW_STATUS_REPORT"):
        return Path(given or ENV("WOW_STATUS_REPORT"))
    found = sorted((HERE.parent / "reports").glob("*/report.md"), key=lambda p: p.stat().st_mtime)
    return found[-1] if found else None


LOCK = threading.Lock()


def collect(report=None):
    with LOCK:
        RUN_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            state = json.loads(STATE_FILE.read_text())
        except (OSError, ValueError):
            state = {}
        server, _ = server_status(state)
        data_dir = ENV("WOW_DATA_DIR") or state.get("AC_DATA_DIR") or "/opt/wow/data"
        logs_dir = ENV("WOW_LOGS_DIR") or state.get("AC_LOGS_DIR") or "/opt/wow/run"
        bots, db_error = bot_status(state, server, data_dir)
        errors = error_status(state, logs_dir)
        path = report_path(report)
        data = {"schema": 1, "generated_at": now(), "server": server, "bots": bots,
                "database": {"observed_at": bots["observed_at"], "error": db_error}, "errors": errors,
                "report": {"observed_at": now(), "available": bool(path and path.is_file())}}
        temp = STATE_FILE.with_suffix(f".{os.getpid()}")
        temp.write_text(json.dumps(state))
        temp.replace(STATE_FILE)
        return data


def watch(seconds=10):
    """Collect even when nobody is looking, so "Save changed" has a history."""
    while True:
        try:
            collect()
        except Exception as error:  # keep watching; the next request shows the problem
            print(error, file=sys.stderr, flush=True)
        time.sleep(seconds)


def page(data=None, report_text=None):
    """The page. With data it is self-contained; without it, it polls /api/status."""
    embedded = json.dumps({"data": data, "report": report_text}).replace("<", "\\u003c")
    return (HERE / "page.html").read_text().replace("__SNAPSHOT__", embedded)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = self.path.split("?")[0]
        if route == "/":
            self.reply(200, "text/html", page())
        elif route == "/api/status":
            self.reply(200, "application/json", json.dumps(collect()))
        elif route == "/report" and (path := report_path()) and path.is_file():
            self.reply(200, "text/plain", redact(read_text(path)))
        else:
            self.reply(404, "text/plain", "not found")

    def reply(self, code, kind, body):
        raw = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


def running_pid():
    """The page's pid, only if that process is still this script serving."""
    try:
        pid = int(PID_FILE.read_text())
    except (OSError, ValueError):
        return None
    command = read_text(f"/proc/{pid}/cmdline").split("\0")
    return pid if str(HERE / "status.py") in command and "serve" in command else None


def start():
    if running_pid():
        sys.exit(f"already running, pid {running_pid()}")
    RUN_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(RUN_DIR / "page.log", "w") as log:
        child = subprocess.Popen([sys.executable, str(HERE / "status.py"), "serve"], stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=log, start_new_session=True)
    PID_FILE.write_text(str(child.pid))
    for _ in range(50):
        if child.poll() is not None:
            sys.exit("page did not start:\n" + read_text(RUN_DIR / "page.log")[-800:])
        if listening(PORT):
            print(f"status page on http://{HOST}:{PORT}/ (pid {child.pid})")
            return
        time.sleep(0.1)
    sys.exit("page did not open its port")


def stop():
    pid = running_pid()
    if not pid:
        PID_FILE.unlink(missing_ok=True)
        print("status page not running")
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        os.kill(pid, sig)
        for _ in range(50):
            if not running_pid():
                PID_FILE.unlink(missing_ok=True)
                print("status page stopped" + (" (needed SIGKILL)" if sig == signal.SIGKILL else ""))
                return
            time.sleep(0.1)
    sys.exit(f"pid {pid} is still running")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["start", "stop", "serve", "json", "snapshot", "setup-sql"])
    parser.add_argument("-o", "--output", default="status.html", help="file for snapshot")
    parser.add_argument("--report", help="run report to include in the snapshot")
    args = parser.parse_args()
    if args.command == "start":
        start()
    elif args.command == "stop":
        stop()
    elif args.command == "serve":
        web = ThreadingHTTPServer((HOST, PORT), Handler)
        threading.Thread(target=watch, daemon=True).start()
        web.serve_forever()
    elif args.command == "json":
        print(json.dumps(collect(args.report), indent=2))
    elif args.command == "snapshot":
        path = report_path(args.report)
        text = redact(read_text(path)) if path and path.is_file() else None
        Path(args.output).write_text(page(collect(args.report), text))
        print(args.output)
    else:
        print(setup_sql(), end="")


if __name__ == "__main__":
    main()
