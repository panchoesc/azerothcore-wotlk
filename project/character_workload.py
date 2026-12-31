"""Replay synthetic characters through the core's query holders and transaction worker."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import tempfile
import time
import uuid

from character_ledger import COLUMNS, SEED, actions, audit, digest, fixture, mail, reconcile, snapshot
from db_timing import QUEUE, distribution, names

AC = Path(os.environ["AC"]).resolve()
CLIENT = ["--no-defaults", "--protocol=socket", "-S", str(AC / "run/mysql.sock"), "-uroot"]
PROBE = AC / "build/src/server/database/character_workload"
IDS = {name.removeprefix("CHAR_"): index for index, name in names()["characters"].items() if index >= 0}
READS = ["SEL_CHARACTER", "SEL_CHARACTER_INVENTORY", "SEL_CHARACTER_SPELL", "SEL_CHARACTER_QUESTSTATUS",
         "SEL_CHARACTER_SPELLCOOLDOWNS", "SEL_CHAR_PETS", "SEL_MAIL"]
TABLES = ["characters", "character_inventory", "character_spell", "character_queststatus",
          "character_spell_cooldown", "character_pet", "mail"]


def mysql(query, db=""):
    client = ["mysql", *CLIENT, "-NBr", "--default-character-set=utf8mb4"]
    return subprocess.check_output(client + ([db] if db else []), input=query + "\n",
                                   text=True, timeout=60).splitlines()


@contextmanager
def scratch():
    if mysql("SELECT @@datadir, @@port") != [f"{AC}/mysql/\t3306"]:
        raise RuntimeError("Expected the project MySQL instance on port 3306")
    # Copy schema only. A random name and CREATE without IF NOT EXISTS protect existing data.
    schema = subprocess.check_output(["mysqldump", *CLIENT, "--no-data", "--no-tablespaces",
                                      "--skip-lock-tables", "--skip-add-drop-table",
                                      "--set-gtid-purged=OFF", "acore_characters"], text=True, timeout=60)
    db = "wow_workload_" + uuid.uuid4().hex
    mysql(f"CREATE DATABASE {db} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    granted = []
    try:
        mysql(schema, db)
        for host in ("localhost", "127.0.0.1"):
            mysql(f"GRANT SELECT,INSERT,UPDATE,DELETE ON {db}.* TO 'acore'@'{host}'")
            granted.append(host)
        yield db
    finally:
        for host in granted:
            mysql(f"REVOKE SELECT,INSERT,UPDATE,DELETE ON {db}.* FROM 'acore'@'{host}'")
        mysql(f"DROP DATABASE {db}")


def columns(table):
    return ",".join(f"`{key}`" for key in COLUMNS[table].split())


def seed(db, rows):
    queries = []
    extras = {"characters": (",taximask,innTriggerId,race,class,bankSlots", ",'',0,1,1,7"),
              "item_instance": (",enchantments", ",''")}
    for table, values in rows.items():
        if not values:
            continue
        fields, defaults = extras.get(table, ("", ""))
        # Constants from the synthetic fixture only.
        tuples = ["(" + ",".join(repr(v) for v in row) + defaults + ")" for row in values]
        queries.append(f"INSERT INTO {table} ({columns(table)}{fields}) VALUES " + ",".join(tuples))
    mysql(";\n".join(queries), db)
    reconcile(rows, reload_rows(db))


def reload_rows(db):
    rows = {table: [] for table in COLUMNS}
    queries = [f"SELECT '{t}', JSON_ARRAY({columns(t)}) FROM {t}" for t in rows]
    for line in mysql(";\n".join(queries), db):
        table, encoded = line.split("\t", 1)
        rows[table].append(json.loads(encoded))
    return rows


def encode(statement):
    name, *args = statement
    tokens = [str(IDS[name])]
    for value in args:
        if isinstance(value, str) and re.fullmatch("[a-zA-Z0-9]*", value):
            tokens.append("$" + value)
        elif isinstance(value, int):
            tokens.append(str(value))
        else:
            raise ValueError(f"Invalid fixture argument for {name}")
    return " ".join(tokens)


class Worker:
    def __init__(self, stack, db):
        env = {k: v for k, v in os.environ.items() if not k.startswith("WOW_")}
        self.trace = stack.enter_context(tempfile.TemporaryFile(dir=AC))
        env["WOW_DB_TIMING"] = "direct"
        self.process = stack.enter_context(subprocess.Popen(
            [PROBE, db], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            cwd=AC, stderr=self.trace, text=True, env=env, bufsize=1))
        stack.callback(self.close)
        self.receive("READY")

    def queue(self):
        self.trace.seek(0)
        for line in self.trace:
            if match := QUEUE.search(line.decode(errors="replace")):
                yield int(match[3]), int(match[4])
        self.trace.seek(0)
        self.trace.truncate()

    def close(self):
        if self.process.stdin.closed:
            return
        self.process.stdin.close()
        if self.process.wait(timeout=40):
            raise RuntimeError("Character worker failed")

    def receive(self, marker):
        for line in self.process.stdout:
            if line.startswith(marker):
                return line.strip().split()[1:]
        raise RuntimeError(f"Worker exited before {marker}")

    def run(self, statements, *, mode="T", success=True):
        request = mode + ";".join(map(encode, statements))
        begin = time.perf_counter_ns()
        print(request, file=self.process.stdin, flush=True)
        ok, driver, *counts = map(int, self.receive("RESULT "))
        elapsed = (time.perf_counter_ns() - begin) // 1000
        if bool(ok) != success:
            raise RuntimeError(f"Unexpected outcome for {statements[0][0]}")
        return elapsed, driver, counts

    def load(self, guid, expected):
        result = self.run([(read, guid) for read in READS], mode="Q")
        keys = [0, 1, 0, 0, 0, 1, 2]
        sizes = [sum(row[key] == guid for row in expected[table]) for table, key in zip(TABLES, keys)]
        if result[-1] != sizes:
            raise ValueError(f"Character {guid} expected {sizes}, loaded {result[-1]}")
        return result


def detect_corruption(db, expected):
    checks = []
    for operation, repair, table in [
        ("DELETE FROM character_inventory WHERE item=100",
         "INSERT INTO character_inventory(item,guid,bag,slot) VALUES(100,2,0,31)", "character_inventory"),
        ("DELETE FROM item_instance WHERE guid=100",
         "INSERT INTO item_instance(guid,itemEntry,owner_guid,count,enchantments) VALUES(100,2589,2,10,'')",
         "item_instance"),
        ("UPDATE characters SET money=money+1 WHERE guid=1",
         "UPDATE characters SET money=money-1 WHERE guid=1", "characters")]:
        mysql(operation, db)
        try:
            reconcile(expected, reload_rows(db))
        except ValueError as error:
            if not str(error).startswith(table + " "):
                raise
            checks.append(str(error))
        else:
            raise ValueError("Deliberate corruption was missed")
        mysql(repair, db)
        reconcile(expected, reload_rows(db))
    return checks


def integrity(db, stack):
    expected = fixture()
    trace = list(actions())
    seed(db, expected)
    worker = Worker(stack, db)
    results = {}
    for _ in range(10):
        worker.load(1, expected)
    # Mail 1 already exists. Its duplicate key forces the real transaction handler to abort.
    reject = mail(1, 1, 4, 100)
    for action in trace:
        batch = action.statements
        if action.name == "character.save":
            batch = save(action.after, 1, action.after["characters"][0][4])
        mid = max(1, len(batch) // 2)
        attempts = []
        for position in (0, mid):
            attempts.append(worker.run(batch[:position] + [reject] + batch[position:], success=False)[0])
            reconcile(expected, reload_rows(db))
        started = time.time()
        elapsed, driver, _ = worker.run(batch)
        ended = time.time()
        expected = action.after
        actual = reload_rows(db)
        reconcile(expected, actual)
        copper, units = audit(actual)
        results[action.name] = dict(start=started, end=ended, calls=len(batch), elapsed_us=elapsed,
                                    transaction_us=driver, copper=copper,
                                    sink=action.sink, quantities=units, expected=digest(expected), actual=digest(actual),
                                    rejection_us=attempts[0], rollback_us=attempts[1],
                                    rejected=True, rolled_back=True)
    for guid in range(1, 5):
        worker.load(guid, expected)
    worker.close()
    reconcile(expected, reload_rows(db))
    failures = detect_corruption(db, expected)
    return dict(seed=SEED, fixture=digest(fixture()), actions=results, detected=failures,
                initial=snapshot(fixture()),
                final_expected=snapshot(expected), final_actual=snapshot(reload_rows(db)))


def save(rows, guid, xp):
    """Character row plus the populated fixture's inventory, spell, cooldown and quest writes."""
    _, _, name, level, _, money, online = rows["characters"][guid - 1]
    fields = [
        name, 1, 1, 0, level, xp, money, 0, 0, 0, 0, 0, 7, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, "", 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0, "",
        0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, "",
        "", 0, "", 0, 0, 0, 0, online, guid,
    ]
    batch = [("UPD_CHARACTER", *fields)]
    stacks = {item: count for item, _, _, count in rows["item_instance"]}
    for item, owner, bag, slot in rows["character_inventory"]:
        if owner == guid:
            batch.extend([("UPD_ITEM_COUNT", stacks[item], item), ("REP_INVENTORY_ITEM", guid, bag, slot, item)])
    for owner, quest, status in rows["character_queststatus"]:
        if owner == guid:
            batch.append(("REP_CHAR_QUESTSTATUS", owner, quest, status, *([0] * 13)))
    for owner, spell, mask in rows["character_spell"]:
        if owner == guid:
            batch.append(("INS_CHAR_SPELL", owner, spell, mask))
    batch.append(("DEL_CHAR_SPELL_COOLDOWN", guid))
    for owner, spell, expires, category_end in rows["character_spell_cooldown"]:
        if owner == guid:
            batch.append(("INS_CHAR_SPELL_COOLDOWN", owner, spell, 0, expires, 0, category_end))
    return batch


def counters():
    result = mysql("SHOW GLOBAL STATUS WHERE Variable_name IN ('Innodb_row_lock_waits','Innodb_row_lock_time');"
                   "SELECT 'Innodb_deadlocks', COUNT FROM information_schema.INNODB_METRICS "
                   "WHERE NAME='lock_deadlocks' AND STATUS='enabled'")
    if len(result) != 3:
        raise RuntimeError("Incomplete InnoDB lock counters")
    return {key: int(number) for key, number in (line.split("\t") for line in result)}


def benchmark(db, stack, *, slow=False):
    rows = fixture()
    seed(db, rows)
    workers = [Worker(stack, db) for _ in range(4)]
    pool = stack.enter_context(ThreadPoolExecutor(max_workers=len(workers)))
    results = {}
    before = counters()
    # Fixed work with one outstanding request per client. Bursts start together
    # and drain before the next group, so a slow tail cannot disappear from the report.
    for guid, worker in enumerate(workers, 1):
        for _ in range(10):
            worker.load(guid, rows)
    if slow:
        mysql("CREATE TRIGGER slow_save BEFORE UPDATE ON characters FOR EACH ROW DO SLEEP(0.010)", db)
    for worker in workers:
        list(worker.queue())
    start = time.time()
    for phase, guids in (("individual", (1,)), ("burst", (1, 2, 3, 4))):
        for operation in ("login", "load", "sync_lookup", "dirty_save", "full_save", "logout", "relogin", "disconnect"):
            repeats = 1000 if operation in ("load", "sync_lookup", "dirty_save", "full_save") else 1
            batches = {}
            for guid in guids:
                character = rows["characters"][guid - 1]
                if operation in ("login", "relogin"):
                    character[6] = 1
                    batches[guid] = [[("UPD_CHAR_ONLINE", guid)]]
                elif operation in ("logout", "disconnect"):
                    character[6] = 0
                    batches[guid] = [[("UPD_ACCOUNT_ONLINE", character[1])]]
                elif operation == "sync_lookup":
                    batches[guid] = [[("SEL_CHARACTER_NAME_DATA", guid)]]
                elif operation == "dirty_save":
                    batches[guid] = [[("UPD_XP_ACCUMULATIVE", 1, guid)]]
                    character[4] += repeats
                elif operation == "full_save":
                    batches[guid] = [save(rows, guid, character[4] + value) for value in (1, 2)]
                    character[4] += 2
            sent, complete, processed, fetched = [], [], [], []
            by_guid = {guid: [] for guid in guids}

            def send(guid, index):
                worker = workers[guid - 1]
                if operation in ("login", "relogin"):
                    load_time, load_worker, counts = worker.load(guid, rows)
                    write_time, write_worker, _ = worker.run(batches[guid][0])
                    return load_time + write_time, load_worker + write_worker, counts
                if operation == "sync_lookup":
                    result = worker.run(batches[guid][0], mode="S")
                    if result[-1] != [1]:
                        raise ValueError("Expected one character")
                    return result
                if operation == "load":
                    return worker.load(guid, rows)
                batch = batches[guid]
                return worker.run(batch[index % len(batch)])

            initial = counters()
            phase_start = time.time()
            begin = time.perf_counter_ns()
            for i in range(repeats):
                sent_at = time.perf_counter_ns()
                futures = [(guid, pool.submit(send, guid, i)) for guid in guids]
                for guid, future in futures:
                    elapsed, driver, counts = future.result(timeout=35)
                    sent.append(elapsed)
                    by_guid[guid].append(elapsed)
                    processed.append(driver)
                    if counts:
                        fetched.append(sum(counts))
                complete.append((time.perf_counter_ns() - sent_at) // 1000)
            elapsed = (time.perf_counter_ns() - begin) / 1e9
            phase_end = time.time()
            changes = {key: value - initial[key] for key, value in counters().items()}
            queue = [entry for worker in workers for entry in worker.queue()]
            tasks = {"sync_lookup": 0, "login": 2, "relogin": 2}.get(operation, 1)
            if len(queue) != len(sent) * tasks:
                raise ValueError(f"Incomplete queue trace for {operation}: {len(queue)}")
            reconcile(rows, reload_rows(db))
            results[f"{phase}.{operation}"] = dict(
                counters=changes, start=phase_start, end=phase_end, samples_us=by_guid,
                queue_us=distribution([q for q, _ in queue]), depth=distribution([d for _, d in queue]),
                clients=len(guids), repetitions=repeats, ops_s=round(len(sent) / elapsed, 2),
                elapsed_s=round(elapsed, 4), end_to_end_us=distribution(sent),
                worker_us=distribution(processed), burst_drain_us=distribution(complete),
                per_character_us={guid: distribution(values) for guid, values in by_guid.items()},
                rows_read=distribution(fetched),
                calls={guid: (len(batches[guid][0]) if batches else 0) +
                       (len(READS) if operation in ("load", "login", "relogin") else 0) for guid in guids},
                expected=digest(rows), rejected=0, timeouts=0, errors=0,
                retries=0 if changes["Innodb_deadlocks"] == 0 else None)
            if slow and operation == "dirty_save":
                return dict(fixture=digest(fixture()), expected=digest(rows), save_us=distribution(sent),
                            ops_s=round(len(sent) / elapsed, 2))
    after = counters()
    return dict(seed=SEED, fixture=digest(fixture()), started=start, ended=time.time(),
                row_counts={t: len(records) for t, records in rows.items()},
                counters={k: after[k] - before[k] for k in after}, phases=results,
                final_expected=digest(rows), final_actual=digest(reload_rows(db)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("suite", choices=["benchmark", "integrity"])
    parser.add_argument("database", choices=["characters"])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not PROBE.is_file():
        parser.error("Build target character_workload in the existing build first")
    run = benchmark if args.suite == "benchmark" else integrity
    version, flush, sync = mysql("SELECT VERSION(), @@innodb_flush_log_at_trx_commit, @@sync_binlog")[0].split("\t")
    report = dict(suite=args.suite, engine="mysql", trials=[], mysql_version=version,
                  collector="direct", warmup_loads_per_worker=10, workers=4 if run == benchmark else 1,
                  flush_at_commit=flush, sync_binlog=sync, async_threads=1, sync_threads=1,
                  commits={key: subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()
                           for key, path in (("core", "."), ("module", "modules/mod-playerbots"))})
    for _ in range(2):
        with scratch() as db, ExitStack() as stack:
            result = run(db, stack)
            report["trials"].append(result)
    left, right = report["trials"]
    if run == integrity:
        if left["final_actual"] != right["final_actual"] or left["actions"].keys() != right["actions"].keys():
            raise ValueError("Integrity replays diverged")
    else:
        for key, phase in left["phases"].items():
            if any(phase[k] != right["phases"][key][k] for k in ("expected", "calls", "repetitions", "clients")):
                raise ValueError(f"Script diverged at {key}")
        if left["fixture"] != right["fixture"] or left["final_actual"] != right["final_actual"]:
            raise ValueError("Scripted runs diverged")
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    report["child_cpu_seconds"] = round(usage.ru_utime + usage.ru_stime, 3)
    report["peak_child_kib"] = usage.ru_maxrss
    output = args.output or AC / "stack" / (args.suite + "-characters.json")
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(output)


if __name__ == "__main__":
    main()
