"""Linux integration checks using only a new socket-only cluster under AC."""
import getpass
import os
from pathlib import Path
import resource
import signal
import subprocess as sp
import tempfile
import time

AC = Path(os.environ["AC"]).resolve()
AUTH = Path(__file__).resolve().parents[1] / "sql/postgres/auth"
PROBE = AC / "build/src/server/database/postgres_check"
ENV = {k: v for k, v in os.environ.items() if not k.startswith("PG")}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def exercise(directory):
    data = directory / "data"
    env = dict(ENV, PGHOST=str(directory), PGPORT="5432", PGDATABASE="postgres")

    def command(*args):
        return sp.check_output(args, env=env, text=True, timeout=45).strip()

    def sql(statement):
        return command("psql", "-XqAt", "-v", "ON_ERROR_STOP=1", "-c", statement)

    def start():
        command("pg_ctl", "-D", data, "-l", directory / "server.log", "-w", "start")

    def stop():
        command("pg_ctl", "-D", data, "-m", "fast", "-w", "stop")

    def run(mode, action="", expected=""):
        info = f"{directory};5432;{getpass.getuser()};;postgres"
        with sp.Popen([PROBE, info, mode], cwd=directory, env=env, stdin=sp.PIPE, stdout=sp.PIPE,
                      stderr=sp.STDOUT, text=True) as probe:
            try:
                for line in probe.stdout:
                    if line.strip() == "Fault ready":
                        break
                else:
                    raise RuntimeError(f"Probe failed before {mode} fault")
                backend = sql("SELECT pid FROM pg_stat_activity WHERE application_name='wow_auth'")
                require(backend.isdigit(), "Expected exactly one probe backend")
                if action == "kill":
                    require(sql(f"SELECT pg_terminate_backend({backend}, 5000)") == "t", "kill failed")
                if action in ("short", "long"):
                    stop()
                begin = time.monotonic()
                probe.stdin.write("go\n")
                probe.stdin.flush()
                if mode == "mid":
                    while sql(f"SELECT wait_event FROM pg_stat_activity WHERE pid={backend}") != "PgSleep":
                        require(time.monotonic() - begin < 10, "transaction never reached second statement")
                        time.sleep(0.05)
                    require(sql(f"SELECT pg_terminate_backend({backend}, 5000)") == "t", "kill failed")
                if action == "short":
                    time.sleep(4)
                    start()
                output, _ = probe.communicate(timeout=40)
                print(output, flush=True)
                require(expected in output, f"missing diagnostic: {expected}")
                if action == "long":
                    require(probe.returncode in (-signal.SIGABRT, -signal.SIGSEGV) and
                            "Failed to reconnect to PostgreSQL after 5 attempts" in output and
                            output.count("PostgreSQL reconnect attempt") == 5 and
                            time.monotonic() - begin >= 22, "wrong termination or retry limit")
                    start()
                else:
                    require(probe.returncode == 0 and "Fault complete" in output, mode)
                    if action == "short":
                        require(output.count("PostgreSQL reconnect attempt") >= 2, "missing reconnects")
            finally:
                if probe.poll() is None:
                    probe.kill()

    def rows(table, expected):
        actual = sql(f"SELECT id FROM wow_auth.{table} ORDER BY id").splitlines()
        require(actual == expected, f"{table} expected {expected}, got {actual}")
        print(table, actual, flush=True)

    command("initdb", "-D", data, "--auth-local=peer", "--auth-host=reject", "--encoding=UTF8", "--no-locale")
    with (data / "postgresql.conf").open("a") as conf:
        conf.write("\nlisten_addresses = ''\nunix_socket_directories = '" + str(directory).replace("'", "''") + "'\n")
    start()
    try:
        command("psql", "-Xq", "-v", "ON_ERROR_STOP=1", "-f", AUTH / "schema.sql", "-f", AUTH / "seed.sql")
        sql("CREATE TABLE wow_auth.probe(id int PRIMARY KEY); CREATE SEQUENCE wow_auth.attempts")
        run("write", "kill", "before sending")
        rows("autobroadcast", ["1"])
        run("mid", expected="lost before COMMIT")
        rows("probe", ["1", "2"])
        require(sql("SELECT last_value FROM wow_auth.attempts") == "2", "expected exactly one replay")

        sql("TRUNCATE wow_auth.probe; ALTER SEQUENCE wow_auth.attempts RESTART")
        run("limit", expected="failed after 3 attempts")
        rows("probe", [])
        require(sql("SELECT last_value FROM wow_auth.attempts") == "3", "expected three attempts")

        # A nontransactional sequence detects a replay even when both attempts roll back.
        sql("""CREATE FUNCTION wow_auth.disconnect() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                PERFORM nextval('wow_auth.attempts');
                PERFORM pg_terminate_backend(pg_backend_pid());
                RETURN NEW;
            END; $$;
            CREATE TRIGGER kill_write AFTER INSERT ON wow_auth.autobroadcast
                FOR EACH ROW EXECUTE FUNCTION wow_auth.disconnect();
            CREATE CONSTRAINT TRIGGER kill_commit AFTER INSERT ON wow_auth.probe
                DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION wow_auth.disconnect()""")
        for mode, diagnostic in [("unknown-write", "write outcome unknown"), ("unknown-commit", "COMMIT outcome unknown")]:
            sql("ALTER SEQUENCE wow_auth.attempts RESTART")
            run(mode, expected=diagnostic)
            require(sql("SELECT last_value FROM wow_auth.attempts") == "1", "ambiguous request replayed")
            rows("probe", [])
            rows("autobroadcast", ["1"])

        sql("DROP TRIGGER kill_write ON wow_auth.autobroadcast")
        run("write", "short", "before sending")
        rows("autobroadcast", ["1", "3"])  # 2 was consumed by the aborted trigger
        run("write", "long", "before sending")
        rows("autobroadcast", ["1", "3"])
        print("PostgreSQL outage checks passed")
    finally:
        if (data / "postmaster.pid").exists():
            stop()


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(prefix="pg-check-", dir=AC) as tmp:
        exercise(Path(tmp))
