"""Local Linux realm lifecycle. Invoke through stack.sh for locking and environment setup."""
import argparse
from contextlib import ExitStack
import getpass
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time

from realm import bot_source, configured_port, postgres, profile
from stack_report import machine, read, report, snapshot, write_json

ROOT = Path.cwd()
AC = Path(os.environ["AC"]).resolve()
STACK = AC / "stack"
LIVE = STACK / "live"
STATE = LIVE / "run.json"
ETC = AC / "dist/etc"
BIN = AC / "build/src/server/apps"
SERVERS = ("worldserver", "authserver")


def sql(query):
    return subprocess.check_output(["mysql", "-uroot", "-NBe", query], text=True, timeout=15).strip()


def bots():
    # WotLK criteria 111 tracks total deaths (achievement 60), excluding arena-specific counters.
    mode = profile(json.loads(STATE.read_text())) if STATE.exists() else "acore"
    db, join, predicate = bot_source(mode)
    rows = sql(f"""SELECT c.guid, c.level, c.zone, c.xp, COALESCE(p.counter,0)
        FROM {db}.characters c {join}
        LEFT JOIN {db}.character_achievement_progress p ON p.guid=c.guid AND p.criteria=111
        WHERE c.online=1 AND {predicate} ORDER BY c.guid""")
    return [list(map(int, line.split())) for line in rows.splitlines()]


def config():
    (ETC / "modules").mkdir(parents=True, exist_ok=True)
    files = {ETC / "modules/playerbots.conf": ROOT / "modules/mod-playerbots/conf/playerbots.conf.dist"}
    for name in SERVERS:
        files[ETC / f"{name}.conf"] = ROOT / f"src/server/apps/{name}/{name}.conf.dist"
    for target, source in files.items():
        if not target.exists():
            shutil.copyfile(source, target)
    return {"worldserver": configured_port(ETC / "worldserver.conf", "WorldServerPort"),
            "authserver": configured_port(ETC / "authserver.conf", "RealmServerPort")}


def settings(count):
    return {
        "PLAYERBOTS_MIN_RANDOM_BOTS": count, "PLAYERBOTS_MAX_RANDOM_BOTS": count,
        "PLAYERBOTS_RANDOM_BOT_AUTOLOGIN": int(count > 0), "PLAYERBOTS_ADD_CLASS_ACCOUNT_POOL_SIZE": 0,
        "PLAYERBOTS_BOT_ACTIVE_ALONE": 100, "PLAYERBOTS_BOT_ACTIVE_ALONE_SMART_SCALE": 0,
        "PLAYERBOTS_RANDOM_BOT_PRINT_STATS_INTERVAL": 60, "WARDEN_ENABLED": 0, "BEEP_AT_START": 0,
        "CONSOLE_ENABLE": 0, "PLAYER_SAVE_INTERVAL": 60000, "REALMS_STATE_UPDATE_DELAY": 1,
        "RECORD_UPDATE_TIME_DIFF_INTERVAL": 10000, "MIN_RECORD_UPDATE_TIME_DIFF": 0,
        "ITEM_DELETE_METHOD": 1, "ITEM_DELETE_VENDOR": 1, "ITEM_DELETE_DISENCHANT": 1,
    }


def process(pid):
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()
        return fields if fields[0] != "Z" else None
    except (FileNotFoundError, ProcessLookupError):
        return None


def running(info):
    fields = process(info["pid"])
    if not fields or fields[19] != info["start_ticks"]:
        return False
    return read(Path(f"/proc/{info['pid']}/comm")).strip() in SERVERS


def listening(port):
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def databases(auth, benchmark, trial=None):
    if subprocess.run(["mysql", "-uroot", "-e", "SELECT 1"], stdout=subprocess.DEVNULL).returncode:
        subprocess.run(["bash", Path(os.environ["WOW_ENV"]) / "databases.sh", "start"], check=True)
    if auth == "postgres":
        subprocess.run(["bash", "project/postgres.sh", "create"], check=True)
    if auth == "postgres" or benchmark:
        names = ["wow_pg_characters", "wow_pg_playerbots"] if auth == "postgres" else [
            (trial or "wow_pair") + "_" + pool for pool in ("auth", "characters", "playerbots")]
        for name in names:
            sql(f"CREATE DATABASE IF NOT EXISTS {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            for host in ("localhost", "127.0.0.1"):
                sql(f"GRANT ALL ON {name}.* TO 'acore'@'{host}'")


def database_env(state):
    mode = profile(state)
    env = {"AC_LOGIN_DATABASE_ENGINE": state["auth"]}
    if mode != "acore":
        for pool, suffix in (("CHARACTER", "characters"), ("PLAYERBOTS", "playerbots"), ("LOGIN", "auth")):
            env[f"AC_{pool}_DATABASE_INFO"] = f"127.0.0.1;3306;acore;acore;{mode}_{suffix}"
    if mode == "wow_pg":
        port = os.getenv("PGPORT", "5432")
        env["AC_LOGIN_DATABASE_INFO"] = f"{AC}/run;{port};{getpass.getuser()};;wow_pg_auth"
    if state["benchmark"]:
        env["WOW_WORLD_TIMING"] = "1"
        if not state.get("control"):
            env["WOW_AUTH_TIMING_DB"] = mode + "_auth"
            env["WOW_DB_TIMING"] = state.get("collector", "1")
    return env


def launch(name, state):
    env = {key: value for key, value in os.environ.items() if not key.startswith("AC_")}
    for key in ("WOW_AUTH_TIMING_DB", "WOW_DB_TIMING", "WOW_WORLD_TIMING"):
        env.pop(key, None)
    env.update(database_env(state))
    env.update(AC_LOGS_DIR=str(LIVE), AC_DATA_DIR=str(AC / "data"), AC_BIND_IP="127.0.0.1",
               AC_SOURCE_DIRECTORY=str(ROOT))
    if name == "worldserver":
        # Prefix primary logs with timestamp, severity and category. Keep the page's error format.
        env.update(AC_APPENDER_SERVER="2,5,7,Server.log,w", AC_APPENDER_PLAYERBOTS="2,5,7,Playerbots.log,w",
                   AC_LOGGER_SQL_SQL="2,Console Server Errors", AC_LOGGER_SPELLS_SCRIPTS="2,Console Server Errors")
        env.update({"AC_" + key: str(value) for key, value in state["settings"].items()})
        for key in ("AC_APPENDER_ERRORS", "AC_LOGGER_ROOT", "AC_LOGGER_PLAYERBOTS"):
            env[key] = os.environ[key]
    else:
        env["AC_APPENDER_AUTH"] = "2,5,7,Auth.log,w"
        env["AC_REALMS_STATE_UPDATE_DELAY"] = "1"

    output = LIVE / f"{name}.out"
    with ExitStack() as handles:
        log = handles.enter_context(output.open("wb"))
        source = subprocess.DEVNULL
        if name == "worldserver" and state["console"]:
            fifo = LIVE / "console"
            os.mkfifo(fifo, 0o600)
            source = os.open(fifo, os.O_RDWR)
            handles.callback(os.close, source)
        child = subprocess.Popen([BIN / name, "-c", ETC / f"{name}.conf"], cwd=LIVE, env=env,
                                 stdin=source, stdout=log, stderr=subprocess.STDOUT,
                                 start_new_session=True)
    fields = process(child.pid)
    if not fields:
        raise RuntimeError(f"{name} exited, see {output}")
    state["processes"][name] = {"pid": child.pid, "start_ticks": fields[19]}
    write_json(STATE, state)
    deadline = time.monotonic() + (1500 if name == "worldserver" else 300)
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise RuntimeError(f"{name} exited with {child.returncode}, see {output}")
        if listening(state["ports"][name]):
            print(name, "ready on", state["ports"][name], flush=True)
            return
        time.sleep(1)
    raise RuntimeError(f"{name} readiness timeout, see {output}")


def health(state):
    return {name: name in state["processes"] and running(state["processes"][name])
            and listening(port) for name, port in state["ports"].items()}


def start(state, count, auth="mysql", benchmark=False, console=False, fresh=False, control=False,
          *, restored=None, collector="1"):
    if restored is not None and (not benchmark or fresh or auth != "mysql" or
                                 profile(dict(benchmark=True, trial=restored)) != restored):
        raise ValueError("Invalid restored benchmark profile")
    if (fresh and (not benchmark or auth != "mysql")) or (control and not benchmark):
        raise ValueError("Fresh requires a MySQL benchmark and timing controls require --benchmark")
    if count < 0:
        raise ValueError("Bot count must be nonnegative")
    if state and not state.get("stopped") and any(map(running, state["processes"].values())):
        if (not fresh and not restored and state.get("control", False) == control and state["requested"] == count and state.get("auth", "mysql") == auth
                and state.get("benchmark", False) == benchmark and state.get("console", False) == console
                and all(health(state).values()) and len(bots()) == count):
            print("Already running with", count, "bots")
            return
        raise RuntimeError("Different settings or unhealthy stack. Check status and stop first.")
    if state and not state.get("stopped"):
        raise RuntimeError("Previous run exited unexpectedly. Run stop to record the failure before restarting.")
    ports = config()
    if len(set(ports.values())) != len(ports):
        raise ValueError("Auth and world require separate ports")
    for port in ports.values():
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", port))
    if not all(os.access(BIN / name, os.X_OK) for name in SERVERS):
        raise RuntimeError("Run setup and build first")
    trial = f"wow_trial_{time.time_ns()}" if fresh else restored
    databases(auth, benchmark, trial)
    sql("SELECT 1")
    preparation = {k: json.loads((STACK / f"{k}.json").read_text()) for k in ("setup", "build")
                   if (STACK / f"{k}.json").exists()}
    commits = {key: subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()
               for key, path in (("core", ROOT), ("module", ROOT / "modules/mod-playerbots"))}
    if LIVE.exists():
        if not state:
            raise RuntimeError(f"Unmanaged files in {LIVE}")
        LIVE.rename(STACK / f"run-{state['started']}")
    LIVE.mkdir()
    (LIVE / "status-playerbots.conf").write_text(f"AiPlayerbot.MaxRandomBots = {count}\n")
    state = dict(auth=auth, benchmark=benchmark, trial=trial, control=control, collector=collector,
                 console=console, requested=count, ports=ports, processes={}, settings=settings(count), machine=machine(AC),
                 preparation=preparation, commits=commits, started=time.time(),
                 ready_seconds=None, all_online_seconds=None)
    if console:
        state["settings"]["CONSOLE_ENABLE"] = 1
    write_json(STATE, state)
    try:
        for name in SERVERS:
            launch(name, state)
        world = ports["worldserver"]
        realm_sql = postgres if auth == "postgres" else sql
        table = "wow_auth.realmlist" if auth == "postgres" else profile(state) + "_auth.realmlist"
        realm = realm_sql(f"""UPDATE {table} SET address='127.0.0.1', localAddress='127.0.0.1',
                    port={world}, flag=0, gamebuild=12340 WHERE id=1;
                    SELECT port FROM {table} WHERE id=1 AND address='127.0.0.1' AND flag=0""")
        if realm != str(world):
            raise RuntimeError("Missing or invalid realm 1")
        time.sleep(3)  # allow the auth realm cache to refresh
        if not all(health(state).values()):
            raise RuntimeError("Server lost during startup")
        state["ready_seconds"] = round(time.time() - state["started"], 2)
        deadline = time.monotonic() + 600
        while True:
            rows = bots()
            if len(rows) == count:
                break
            if time.monotonic() >= deadline or not all(map(running, state["processes"].values())):
                raise RuntimeError(f"Only {len(rows)} of {count} requested bots online, see {LIVE}")
            time.sleep(2)
        state["baseline"] = rows
        state["baseline_time"] = time.time()
        state["all_online_seconds"] = round(state["baseline_time"] - state["started"], 2)
        write_json(STATE, state)
        print(count, "bots online after", state["all_online_seconds"], "seconds")
    except (Exception, KeyboardInterrupt):
        state["startup_failed"] = True
        write_json(STATE, state)
        try:
            stop(state)
        except RuntimeError as cleanup_error:
            print(cleanup_error, file=sys.stderr)
        raise


def stop(state):
    if not state or state.get("stopped"):
        print("Already stopped")
        return
    procs = state["processes"]
    if "end" not in state and "baseline" in state and running(procs["worldserver"]):
        try:
            state["end"] = snapshot(LIVE, procs["worldserver"]["pid"], bots())
        except (OSError, subprocess.SubprocessError) as error:
            print("End sample unavailable:", error, file=sys.stderr)
    state.setdefault("unexpected_exit", [name for name, info in procs.items() if not running(info)])
    write_json(STATE, state)
    for name, info in procs.items():
        if running(info):
            os.kill(info["pid"], signal.SIGTERM)
    deadline = time.monotonic() + 120
    while any(map(running, procs.values())):
        if time.monotonic() >= deadline:
            raise RuntimeError("Shutdown exceeded 120s, check status. No forced kill.")
        time.sleep(0.5)
    state["stopped"] = time.time()
    state["clean_stop"] = (len(procs) == 2 and not state["unexpected_exit"] and
                           all("Halting process..." in read(LIVE / f"{n}.log")
                               for n in ("Server", "Auth")))
    write_json(STATE, state)
    if not state["clean_stop"]:
        raise RuntimeError(f"Exited without both normal shutdown markers, check {LIVE}")
    print("Both servers exited cleanly")


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="action", required=True)
    launch_parser = actions.add_parser("start")
    launch_parser.add_argument("--auth", choices=("mysql", "postgres"), default="mysql")
    launch_parser.add_argument("--benchmark", action="store_true")
    launch_parser.add_argument("--fresh", action="store_true")
    launch_parser.add_argument("--control", action="store_true")
    launch_parser.add_argument("--console", action="store_true")
    launch_parser.add_argument("bots", type=int, nargs="?", default=20)
    actions.add_parser("report").add_argument("--output", type=Path, default=STACK / "report")
    actions.add_parser("stop")
    actions.add_parser("status")
    args = parser.parse_args()
    state = json.loads(STATE.read_text()) if STATE.exists() else None
    if args.action == "start":
        start(state, args.bots, args.auth, args.benchmark, args.console, args.fresh, args.control)
    elif args.action == "stop":
        stop(state)
    elif not state:
        raise RuntimeError("No run yet")
    elif args.action == "status":
        checks = health(state)
        for name, ok in checks.items():
            pid = state["processes"].get(name, {}).get("pid")
            print(name, "PID", pid, "port", state["ports"][name], "up" if ok else "down")
        online = len(bots()) if checks["worldserver"] else 0
        print(f"Bots online: {online}/{state['requested']}")
        for log in ("Server.log", "Auth.log", "Errors.log"):
            lines = [line for line in read(LIVE / log).splitlines()
                     if log == "Errors.log" or " ERROR [" in line or " FATAL [" in line]
            if lines:
                print(log, *lines[-5:], sep="\n")
        return int(not all(checks.values()) or online != state["requested"])
    else:
        if not state.get("stopped"):
            state["unexpected_exit"] = [name for name, info in state["processes"].items() if not running(info)]
            if all(health(state).values()):
                state["end"] = snapshot(LIVE, state["processes"]["worldserver"]["pid"], bots())
        report(STACK, state, args.output)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
