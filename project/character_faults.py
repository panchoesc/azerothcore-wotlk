"""Exercise the MySQL character driver against a disposable, socket-only instance."""
import argparse
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess as sp
import tempfile
import threading
import time
import uuid

import character_workload as workload
from character_ledger import SEED, actions, digest, fixture, mail, reconcile
from character_scenarios import extra_actions
from character_workload import AC, encode, mysql, reload_rows, save, seed

PROBE = Path(os.environ.get("AC_BUILD", AC / "build")) / "src/server/database/character_faults"


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


class Instance:
    def __init__(self, directory):
        self.directory = directory
        self.db = "wow_workload_" + uuid.uuid4().hex
        self.socket = directory / "fault.sock"
        prefix = Path(shutil.which("mysqld")).resolve().parents[1]
        self.server = ["mysqld", "--no-defaults", f"--basedir={prefix}",
                       f"--datadir={directory}/data", f"--socket={self.socket}",
                       f"--pid-file={directory}/pid", f"--log-error={directory}/mysql.log",
                       "--secure-file-priv=NULL", f"--plugin-dir={prefix}/lib/mysql/plugin",
                       f"--lc-messages-dir={prefix}/share/mysql", "--skip-networking", "--mysqlx=OFF",
                       "--skip-log-bin", "--innodb-buffer-pool-size=64M"]
        if os.geteuid() == 0:
            self.server.append("--user=root")  # mysqld refuses root unless told
        self.process = None

    def start(self):
        self.process = sp.Popen(self.server, cwd=self.directory)
        for _ in range(600):
            require(self.process.poll() is None, "Disposable MySQL could not start")
            if self.socket.exists() and sp.run(["mysqladmin", *workload.CLIENT, "ping"],
                                                stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode == 0:
                require(mysql("SELECT @@datadir, @@socket") == [f"{self.directory}/data/\t{self.socket}"],
                        "Unexpected instance")
                return
            time.sleep(.1)
        raise TimeoutError("Disposable MySQL startup timed out")

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=60)

    def sql(self, text):
        return mysql(text, self.db)

    def reset(self, expected):
        self.sql(";".join(f"DELETE FROM `{table}`" for table in expected) + ";DELETE FROM recovery_item")
        seed(self.db, expected)


@contextmanager
def sandbox():
    # Read schema only from the installed stack. All writes and shutdowns use our own process and socket.
    schema = sp.check_output(["mysqldump", *workload.CLIENT, "--no-data", "--no-tablespaces",
                              "--skip-lock-tables", "--skip-add-drop-table", "--set-gtid-purged=OFF",
                              "acore_characters"], text=True, timeout=90)
    with tempfile.TemporaryDirectory(dir=AC, prefix="mysql-fault-") as path:
        server = Instance(Path(path))
        original = workload.CLIENT
        workload.CLIENT = ["--no-defaults", "--protocol=socket", "-S", str(server.socket), "-uroot"]
        try:
            sp.run(server.server + ["--initialize-insecure"], check=True, timeout=120)
            server.start()
            mysql(f"CREATE DATABASE {server.db} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
                  "CREATE USER 'acore'@'localhost' IDENTIFIED BY 'acore';"
                  f"GRANT SELECT, INSERT, UPDATE, DELETE ON {server.db}.* TO 'acore'@'localhost'")
            server.sql(schema)
            yield server
        finally:
            server.stop()
            workload.CLIENT = original


class Probe:
    def __init__(self, server, scenario="normal"):
        self.unknown = False
        self.events = []
        self.process = sp.Popen([PROBE, server.db], cwd=server.directory, env=dict(os.environ, WOW_FAULT=scenario),
                                stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, bufsize=1)
        self.read("READY")

    def read(self, marker):
        for line in self.process.stdout:
            if "outcome unknown" in line:
                self.unknown = True
            if line.startswith("TRACE "):
                event, attempt, writes = line.split()[1:]
                self.events.append([event, int(attempt), int(writes)])
            if line.startswith(marker):
                return line.strip()
        raise RuntimeError(f"Probe exited before {marker}: {self.process.poll()}, {self.events[-4:]}")

    def send(self, batch, mode="T"):
        self.unknown = False
        self.events = []
        print(mode + ";".join(map(encode, batch)), file=self.process.stdin, flush=True)

    def resume(self):
        print("continue", file=self.process.stdin, flush=True)

    def result(self):
        ok = bool(int(self.read("RESULT ").split()[1]))
        return dict(worker_success=ok, attempts=sum(e[0] in ("begin", "standalone") for e in self.events),
                    unknown_logged=self.unknown, trace=self.events)

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            self.process.wait(timeout=60)
        self.process.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if exc[0] and self.process.poll() is None:
            self.process.kill()
        self.close()


def transactions(server, sequence=actions):
    before = fixture()
    cases = []
    duplicate = mail(1, 1, 4, 100)
    trace = list(sequence())
    server.reset(before)
    with Probe(server) as probe:
        for action in trace:
            batch = action.statements
            if action.name == "character.save":
                batch = save(action.after, 1, action.after["characters"][0][4])
            for label, pos in [("first", 1), ("middle", max(1, len(batch) // 2)), ("last", len(batch)),
                               ("success", None)]:
                expected = before if pos else action.after
                probe.send(batch[:pos] + [duplicate] + batch[pos:] if pos else batch)
                result = probe.result()
                actual = reload_rows(server.db)
                reconcile(expected, actual)
                require(result["worker_success"] == (pos is None), action.name)
                if pos:
                    require(["sql-error", result["trace"][0][1], pos + 1] in result["trace"] and result["trace"][-1][0] == "rollback",
                            "Missing rollback")
                cases.append(dict(action=action.name, injection=label, writes_before_error=pos,
                                  expected=digest(expected), actual=digest(actual), **result))
            before = action.after
    server.stop()
    server.start()
    reconcile(before, reload_rows(server.db))
    return cases


def faults(server):
    results = {}
    batch = [("UDP_CHAR_MONEY_ACCUMULATIVE", 1, 1), ("UPD_XP_ACCUMULATIVE", 5, 1)]
    for case, attempts, durable in [("disconnect", 2, True), ("exhaust", 3, False),
                                    ("commit.absent", 1, False), ("commit.durable", 1, True),
                                    ("write.absent", 1, False), ("write.durable", 1, True)]:
        before = fixture()
        server.reset(before)
        standalone = case.startswith("write.")
        expected = deepcopy(before)
        if durable and not standalone:
            expected["characters"][0][4:6] = [5, 100001]
        with Probe(server, case) as probe:
            if standalone:
                probe.send([("INS_RECOVERY_ITEM", 1, 2589, 100, 1, 1, 0, 0, "", 0, 0)], "D")
            else:
                probe.send(batch)
            result = probe.result()
        actual = reload_rows(server.db)
        copies = int(server.sql("SELECT COUNT(*) FROM recovery_item")[0])
        require(any(e[0] in ("discarded-reply", "before-send", "precommit") for e in result["trace"]), case)
        safe = (digest(actual) == digest(expected) and result["attempts"] == attempts and
                copies == int(standalone and durable) and
                result["unknown_logged"] == case.startswith(("commit.", "write.")) and
                (standalone or result["worker_success"] == (case == "disconnect")))
        results[case] = dict(expected=digest(expected), actual=digest(actual), expected_attempts=attempts,
                             expected_copies=int(standalone and durable), copies=copies, safe=safe,
                             outcome=("void" if standalone else "success" if result["worker_success"] else "failure"),
                             **result)
    return results



def idle_losses(server):
    """A connection that dies between two writes must not cost the next write."""
    insert = [("INS_RECOVERY_ITEM", 1, 2589, 100, 1, 1, 0, 0, "", 0, 0)]
    copper = [("UDP_CHAR_MONEY_ACCUMULATIVE", 1, 1)]
    results = {}

    def kill():
        rows = server.sql("SELECT id FROM information_schema.processlist WHERE user='acore'")
        require(rows, "No driver connection to kill")
        server.sql(";".join(f"KILL {row}" for row in rows))
        for _ in range(100):
            if server.sql("SELECT COUNT(*) FROM information_schema.processlist WHERE user='acore'") == ["0"]:
                # The client socket sees the close just after the server drops the thread.
                time.sleep(.1)
                return
            time.sleep(.02)
        raise TimeoutError("Connections survived KILL")

    def outage():
        server.stop()
        timer = threading.Timer(2, server.start)
        timer.start()
        return timer

    for cause, rounds in (("kill", 3), ("restart", 1)):
        for path, mode, batch in (("raw", "R", insert), ("prepared", "D", insert), ("transaction", "T", copper)):
            server.reset(fixture())
            runs = []
            with Probe(server) as worker:
                for _ in range(rounds):
                    timer = kill() if cause == "kill" else outage()
                    worker.send(batch, mode)
                    runs.append(worker.result())
                    if timer:
                        timer.join()
            if path == "transaction":
                saved = int(server.sql("SELECT money FROM characters WHERE guid=1")[0]) - 100000
            else:
                saved = int(server.sql("SELECT COUNT(*) FROM recovery_item")[0])
            results[f"{cause}.{path}"] = dict(
                sent=rounds, saved=saved, runs=runs,
                safe=saved == rounds and not any(run["unknown_logged"] for run in runs) and
                all(run["worker_success"] for run in runs))

    # A failed keepalive closes the socket. The connection that reconnects first then gets its number, so the other
    # one must not mistake that healthy socket for its own.
    for path, modes in (("raw", "Rr"), ("prepared", "Dd"), ("transaction", "DT")):
        for order in (modes, modes[::-1]):
            server.reset(fixture())
            runs = []
            with Probe(server) as worker:
                for _ in range(3):
                    kill()
                    worker.send(copper, "K")
                    worker.result()
                    for mode in order:
                        worker.send(insert if mode == "D" else copper, mode)
                        runs.append(worker.result())
            saved = int(server.sql("SELECT COUNT(*) FROM recovery_item")[0])
            saved += int(server.sql("SELECT money FROM characters WHERE guid=1")[0]) - 100000
            results[f"keepalive.{path}.{order}"] = dict(
                sent=6, saved=saved, runs=runs,
                safe=saved == 6 and not any(run["unknown_logged"] for run in runs))
    return results


def cleanups(server):
    """Use the production statements on synthetic data. Compare exact ids and row multiplicity."""
    import re

    root = Path(__file__).resolve().parents[1]
    bots = root / "modules/mod-playerbots/src"
    factory = (bots / "Bot/Factory/RandomPlayerbotFactory.cpp").read_text()
    size = int(re.search(r"CleanupBatchSize = (\d+);", factory)[1])
    source = (bots / "Db/PlayerbotsDatabase.cpp").read_text()
    from query_sources import contents
    catalog = contents("characters.sql")
    missing = re.search(r"-- CHAR_SEL_MISSING_BOT_OWNERS SYNCH\n([^\n]+)", catalog)[1]

    def statement(name):
        match = re.search(r"PrepareStatement\(PLAYERBOTS_" + name + r",(.*?), CONNECTION_SYNCH\);", source, re.S)
        return "".join(re.findall(r'"([^"]+)"', match[1]))

    def execute(sql, values):
        require(sql.count("?") == 1, "Expected one array")
        return server.sql("PREPARE job FROM '" + sql.replace("'", "''") + "';"
                          f"SET @ids='{json.dumps(values)}'; EXECUTE job USING @ids")

    def positive_ids(rows):
        require(rows.count("NULL") == 1, "Missing successful lookup marker")
        return [int(value) for value in rows if value != "NULL"]

    results = []
    for table, field, suffix in [("playerbots_guild_tasks", "owner", "TASK_OWNERS"),
                                 ("playerbots_db_store", "guid", "STORE_OWNERS")]:
        server.sql(f"CREATE TABLE {table}(id INT PRIMARY KEY, {field} INT UNSIGNED)")
        for count in (0, size, size + 1, size * 3 + 9):
            server.sql(f"DELETE FROM {table}; DELETE FROM characters")
            ids = list(range(1, count + 1))
            owners = ids + ids[::9]
            live = ids[::3]
            if owners:
                server.sql(f"INSERT INTO {table} VALUES " + ",".join(f"({i},{v})" for i, v in enumerate(owners)))
                server.sql("INSERT INTO characters(guid,account,name,taximask,innTriggerId,race,class) VALUES " +
                           ",".join(f"({v},{v},'C{v}','',0,1,1)" for v in live))
            # The account deletes complete before these two filters. All remaining owners are non-bots.
            reference = server.sql(f"SELECT id FROM {table} WHERE {field} IN (SELECT guid FROM characters) ORDER BY id")
            candidates = positive_ids(server.sql(statement("SEL_" + suffix)))
            require(len(candidates) == count, "Unexpected distinct owner count")
            for i in range(0, count, size):
                orphans = positive_ids(execute(missing, candidates[i:i + size]))
                if orphans:
                    execute(statement("DEL_" + suffix), orphans)
            survivors = server.sql(f"SELECT id FROM {table} ORDER BY id")
            require(reference == survivors == [str(i) for i, owner in enumerate(owners) if owner in live], table)
            results.append(dict(table=table, distinct=count, rows=len(owners), batch_size=size,
                                survivor_ids=list(map(int, survivors)), exact_match=True))
    return results


def corruptions(server):
    checks = {}
    expected = fixture()
    server.reset(expected)
    for kind, query, repair in [
        ("duplicate", "INSERT INTO mail_items VALUES(1,100,4)", "DELETE FROM mail_items WHERE item_guid=100"),
        ("orphan", "DELETE FROM character_inventory WHERE item=100",
         "INSERT INTO character_inventory(item,guid,bag,slot) VALUES(100,1,0,23)"),
        ("owner", "UPDATE item_instance SET owner_guid=2 WHERE guid=100",
         "UPDATE item_instance SET owner_guid=1 WHERE guid=100"),
        ("offset", "UPDATE characters SET money=money+IF(guid=1,1,-1) WHERE guid IN (1,2)",
         "UPDATE characters SET money=100000 WHERE guid IN (1,2)"),
        ("stack", "UPDATE item_instance SET count=21 WHERE guid=100",
         "UPDATE item_instance SET count=10 WHERE guid=100"),
        ("character", "DELETE FROM characters WHERE guid=3", None)]:
        server.sql(query)
        try:
            reconcile(expected, reload_rows(server.db))
        except ValueError as error:
            checks[kind] = str(error)
        else:
            raise ValueError("Undetected corruption " + kind)
        if repair:
            server.sql(repair)
            reconcile(expected, reload_rows(server.db))
    return checks


def wait_for_lock(server):
    for _ in range(100):
        if server.sql("SELECT COUNT(*) FROM performance_schema.data_lock_waits") != ["0"]:
            return
        time.sleep(.05)
    raise TimeoutError("No overlapping row lock observed")


def deadlock(server):
    expected = fixture()
    server.reset(expected)
    with Probe(server, "pause") as worker, Probe(server, "pause") as peer:
        worker.send([("UDP_CHAR_MONEY_ACCUMULATIVE", 1, 1), ("UPD_XP_ACCUMULATIVE", 1, 2)])
        peer.send([("UDP_CHAR_MONEY_ACCUMULATIVE", 1, 2), ("UPD_XP_ACCUMULATIVE", 1, 1)])
        for client in (worker, peer):
            client.read("TRACE paused")
        worker.resume()
        wait_for_lock(server)
        peer.resume()
        runs = [worker.result(), peer.result()]
        require(sorted(row["attempts"] for row in runs) == [1, 2] and
                all(row["worker_success"] for row in runs), "Expected exactly one deadlock retry")
    for row in expected["characters"][:2]:
        row[4] += 1
        row[5] += 1
    reconcile(expected, reload_rows(server.db))
    return runs


def interruptions(server):
    batch = [("UDP_CHAR_MONEY_ACCUMULATIVE", 1, 1), ("UPD_XP_ACCUMULATIVE", 1, 1)]
    results = {}
    for mode in ("in_flight", "acknowledged", "short", "long"):
        expected = fixture()
        server.reset(expected)
        with Probe(server, "pause") as worker:
            worker.send(batch)
            worker.read("TRACE paused")
            if mode in ("short", "long"):
                server.stop()
                worker.resume()
                if mode == "short":
                    # The driver notices the dead connection before it sends the next statement.
                    worker.read("MySQL connection was lost before sending")
                    server.start()
                    result = worker.result()
                else:
                    fatal = False
                    reconnect_errors = 0
                    for line in worker.process.stdout:
                        if line.startswith("TRACE "):
                            event, attempt, writes = line.split()[1:]
                            worker.events.append([event, int(attempt), int(writes)])
                        reconnect_errors += "Could not connect to MySQL database" in line
                        fatal |= "Failed to reconnect to the MySQL server" in line
                    result = dict(exit_code=worker.process.wait(timeout=45), trace=worker.events,
                                  fatal_logged=fatal, failed_reconnects=reconnect_errors)
                    server.start()
            else:
                if mode == "acknowledged":
                    worker.resume()
                    result = worker.result()
                    require(result["worker_success"], "No acknowledgement")
                else:
                    result = dict(trace=worker.events)
                worker.process.kill()
                worker.process.wait(timeout=10)
                server.stop()
                server.start()
        if mode in ("acknowledged", "short"):
            expected["characters"][0][4:6] = [1, 100001]
        actual = reload_rows(server.db)
        results[mode] = dict(expected=digest(expected), actual=digest(actual), safe=(
            digest(actual) == digest(expected) and (mode != "short" or result["attempts"] == 2) and
            (mode != "long" or (result["exit_code"] == -signal.SIGABRT and result["fatal_logged"]
                                 and result["failed_reconnects"] == 5))), **result)
    return results



def guild_preconditions(server):
    """Every invalid guard must also undo the write preceding it."""
    cap = 0x7FFFFFFFFFFFF
    start = fixture()
    start["guild"][0][1] = cap - 400
    server.reset(start)
    probes = [
        ("over-cap", ("GUARD_GUILD_CAP", 1, cap - 401)),
        ("insufficient", ("GUARD_GUILD_FUNDS", 1, cap - 399)),
        ("missing", ("GUARD_GUILD_CAP", 2, cap)),
        ("wrong-slot", ("GUARD_GUILD_SLOT", 1, 0, 1, 502)),
        ("wrong-owner", ("GUARD_ITEM", 502, 1, 7)),
        ("wrong-size", ("GUARD_ITEM", 502, 0, 8)),
    ]
    evidence = {}
    with Probe(server) as worker:
        for name, precondition in probes:
            worker.send([("UDP_CHAR_MONEY_ACCUMULATIVE", -1, 1), precondition, ("CREDIT_GUILD", 1, 1)])
            result = worker.result()
            require(not result["worker_success"] and result["trace"][-1][0] == "rollback", name)
            reconcile(start, reload_rows(server.db))
            evidence[name] = result
        worker.send([("GUARD_GUILD_CAP", 1, cap - 400), ("CREDIT_GUILD", 400, 1),
                     ("UDP_CHAR_MONEY_ACCUMULATIVE", -400, 1),
                     ("GUARD_GUILD_SLOT", 1, 0, 0, 502), ("GUARD_ITEM", 502, 0, 7)])
        evidence["exact-cap"] = worker.result()
        require(evidence["exact-cap"]["worker_success"], "Valid deposit rejected")
        start["guild"][0][1] = cap
        start["characters"][0][5] -= 400
        reconcile(start, reload_rows(server.db))
    return evidence


def transfer_checks(server):
    """Exercise production statement order on the disposable database worker."""
    server.reset(fixture())
    server.sql("DELETE FROM guild_member_withdraw")
    evidence = {}
    with Probe(server) as worker:
        def attempt(name, batch, expected):
            worker.send(batch)
            result = worker.result()
            require(result["worker_success"] == expected, name)
            require(result["trace"][-1][0] == ("commit" if expected else "rollback"), name)
            evidence[name] = result

        login = ("UPD_CHAR_ONLINE", 1)
        attempt("wrong-account", [login, ("GUARD_ONLINE", 1, 102)], False)
        require(server.sql("SELECT online FROM characters WHERE guid=1") == ["0"], "Login escaped rollback")
        attempt("login", [login, ("GUARD_ONLINE", 1, 101)], True)
        attempt("relog", [login, ("GUARD_ONLINE", 1, 101)], True)
        bank = [("GUARD_BANK_BALANCE", 1, 25000), ("DEBIT_GUILD", 500, 1),
                ("UDP_CHAR_MONEY", 100500, 1), ("UPSERT_WITHDRAW_MONEY", 1, 500)]
        attempt("withdraw", bank, True)
        attempt("stale-withdraw", bank, False)
        attempt("withdraw-again", [("GUARD_BANK_BALANCE", 1, 24500), ("DEBIT_GUILD", 500, 1),
                                   ("UDP_CHAR_MONEY", 101000, 1), ("UPSERT_WITHDRAW_MONEY", 1, 1000)], True)
        cash = [("GUARD_MAIL_MONEY", 1, 4, 100), ("CLEAR_MAIL_MONEY", 1, 4), ("UDP_CHAR_MONEY", 100100, 4)]
        attempt("mail-take", cash, True)
        attempt("mail-replay", cash, False)
    server.stop()
    server.start()
    require(server.sql("SELECT online,money FROM characters WHERE guid=1") == ["1\t101000"], "Character restart")
    require(server.sql("SELECT BankMoney FROM guild WHERE guildid=1") == ["24000"], "Bank restart")
    require(server.sql("SELECT money FROM guild_member_withdraw WHERE guid=1") == ["1000"], "Allowance restart")
    require(server.sql("SELECT money FROM mail WHERE id=1") == ["0"], "Mail restart")
    server.sql("DELETE FROM guild_member_withdraw")
    return evidence


def competing_actions(server, *, guarded=True):
    """Force both orderings of stale submissions. The adapter bypasses gameplay preconditions."""
    trace = list(actions())
    steps = {a.name: a for a in trace}
    before = {a.name: previous for a, previous in zip(trace, [fixture()] + [a.after for a in trace])}

    def cases():
        for name in ("mail.collect", "bank.withdraw", "auction.settle"):
            act = steps[name]
            batch = act.statements
            if guarded and name == "mail.collect":
                batch = [("GUARD_MAIL_ITEM", 2, 100, 2), ("GUARD_MAIL_MONEY", 2, 2, 1000)] + batch
            if guarded and name == "bank.withdraw":
                batch = [("GUARD_GUILD_SLOT", 1, 0, 1, 102)] + batch
            yield name, before[name], batch, batch, act.after, True

        # Simultaneous withdrawals of the same amount by two members must debit the bank twice.
        start = before["bank.withdraw"]
        wanted = deepcopy(start)
        wanted["guild"][0][1] -= 800
        for index in (0, 1):
            wanted["characters"][index][5] += 400
        # Preserve the old absolute bank writes in the control. The new debit is relative.
        def withdrawal(index, balance):
            debit = [("UPD_GUILD_BANK_MONEY", balance, 1)]
            if guarded:
                debit = [("GUARD_GUILD_FUNDS", 1, 400), ("DEBIT_GUILD", 400, 1)]
            return debit + [("UDP_CHAR_MONEY", wanted["characters"][index][5], index + 1)]

        balance = start["guild"][0][1]
        first = withdrawal(0, balance - 400)
        yield "bank.balance", start, first, withdrawal(1, balance - 400), wanted, False
        # Build the snapshots in the right order, then let either worker acquire the lock first.
        yield "bank.ordered", start, first, withdrawal(1, balance - 800), wanted, False

        # A later bidder must leave the other bidder's original balance intact (refund included).
        start = before["auction.bid"]
        wanted = deepcopy(start)
        wanted["characters"][2][5] -= 1300
        wanted["auctionhouse"][-1][3:5] = [3, 1300]
        check = [("GUARD_AUCTION", 2, 0, 0)] if guarded else []
        yield "auction.bid", start, check + steps["auction.bid"].statements, check + [
            ("UDP_CHAR_MONEY", 98700, 3), ("UPD_AUCTION_BID", 3, 1300, 2)], wanted, False

        for name in ("trade.exchange", "inventory.split"):
            start = before[name]
            # Unlike the game's dirty queue this adapter rewrites every inventory row.
            # Require each persisted stack to still match the snapshot being overwritten.
            checks = [("GUARD_ITEM", item, owner, size) for item, _, owner, size in start["item_instance"]
                      if owner == 1] if guarded else []
            stale = checks + save(start, 1, 0)
            yield name + ".autosave", start, steps[name].statements, stale, steps[name].after, False

    results = []
    for name, start, left, right, wanted, single in cases():
        for order in ("left", "right"):
            first, second = (left, right) if order == "left" else (right, left)
            for repetition in range(2):
                server.reset(start)
                with Probe(server, "pause") as one, Probe(server) as two:
                    # Take an InnoDB row lock without changing copper. Confirm overlap before releasing it.
                    lock = [("UDP_CHAR_MONEY_ACCUMULATIVE", 0, 1)]
                    one.send(lock + first)
                    one.read("TRACE paused")
                    two.send(lock + second)
                    wait_for_lock(server)
                    one.resume()
                    runs = [one.result(), two.result()]
                    expected_success = [True, not single]
                    batches = [first, second]
                    if guarded and (name == "auction.bid" or (name.endswith(".autosave") and order == "left")):
                        expected_success[1] = False
                    if guarded and name == "auction.bid" and order == "left":
                        # Rebuild the higher bid only after confirmed rollback. Model immediate
                        # collection of the outbid refund, as required by the original ledger.
                        require(not runs[1]["worker_success"] and runs[1]["trace"][-1][0] == "rollback",
                                "Stale bid was not rejected")
                        reconcile(steps["auction.bid"].after, reload_rows(server.db))
                        replacement = [("GUARD_AUCTION", 2, 2, 1200),
                                       ("UDP_CHAR_MONEY_ACCUMULATIVE", 1200, 2)] + right[1:]
                        two.send(replacement)
                        runs.append(two.result())
                        expected_success.append(True)
                        batches.append(replacement)
                actual = reload_rows(server.db)
                diff = None
                try:
                    reconcile(wanted, actual)
                except ValueError as error:
                    diff = str(error)
                differing_rows = {}
                for table in wanted:
                    expected_rows = Counter(map(tuple, wanted[table]))
                    actual_rows = Counter(map(tuple, actual[table]))
                    if expected_rows != actual_rows:
                        differing_rows[table] = dict(missing=list((expected_rows - actual_rows).elements())[:3],
                                                     extra=list((actual_rows - expected_rows).elements())[:3])
                commits = sum(run["worker_success"] for run in runs)
                results.append(dict(action=name, first=order, repetition=repetition, lock_wait=True,
                                    attempts=[run["attempts"] for run in runs], completions=commits,
                                    initial=digest(start), expected=digest(wanted), actual=digest(actual),
                                    statements=[[op[0] for op in batch] for batch in batches],
                                    expected_success=expected_success, workers=runs,
                                    differing_rows=differing_rows, difference=diff,
                                    safe=diff is None and [r["worker_success"] for r in runs] == expected_success
                                    and all(r["worker_success"] or r["trace"][-1][0] == "rollback" for r in runs)))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", choices=["characters"])
    parser.add_argument("--output", required=True, type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--concurrency-only", action="store_true", help="Compare transaction schedules only")
    modes.add_argument("--recovery-only", action="store_true", help="Compare rollback and restart without outages")
    args = parser.parse_args()
    if args.concurrency_only or args.recovery_only:
        report = dict(seed=SEED)
        with sandbox() as server:
            if args.recovery_only:
                report["cleanup"] = cleanups(server)
            report["bank"] = guild_preconditions(server)
            report["guarded"] = competing_actions(server)
            report["control"] = competing_actions(server, guarded=False)
            if args.recovery_only:
                report["transactions"] = transactions(server)
                report["extra"] = transactions(server, extra_actions)
        if args.recovery_only:
            with sandbox() as server:
                report["transfers"] = transfer_checks(server)
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        if any(not row["safe"] for row in report["guarded"]):
            raise SystemExit("Concurrency check failed")
        return
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    report = dict(seed=SEED, engine="mysql", fixture=digest(fixture()), path="core driver, synthetic actions")
    with sandbox() as server:
        report["version"] = server.sql("SELECT VERSION()")[0]
        for name, run in [("idle", idle_losses), ("interruptions", interruptions), ("cleanups", cleanups),
                          ("faults", faults),
                          ("transactions", transactions), ("additional", lambda db: transactions(db, extra_actions)),
                          ("corruptions", corruptions), ("deadlock", deadlock),
                          ("transfers", transfer_checks), ("bank", guild_preconditions),
                          ("unguarded_controls", lambda db: competing_actions(db, guarded=False)),
                          ("races", competing_actions)]:
            report[name] = run(server)
            args.output.write_text(json.dumps(report, indent=2) + "\n")
            print(name, len(report[name]), flush=True)
    failures = [case for case, row in report["faults"].items() if not row["safe"]]
    failures.extend("idle." + k for k, row in report["idle"].items() if not row["safe"])
    failures.extend(k for k, row in report["interruptions"].items() if not row["safe"])
    failures.extend(sorted({row["action"] for row in report["races"] if not row["safe"]}))
    if failures:
        raise SystemExit(f"Unsafe or unconfirmed outcomes: {failures}")


if __name__ == "__main__":
    main()
