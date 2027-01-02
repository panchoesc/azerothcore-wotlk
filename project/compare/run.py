"""Run prepared statements in isolated local databases. Invoke via stack.sh."""
import argparse
from contextlib import ExitStack
import difflib
import getpass
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

import auth

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from query_sources import contents

SUITES = {"auth": auth}
AC = Path(os.environ["AC"]).resolve()
DB = "wow_compare_" + uuid.uuid4().hex
PG = ["psql", "-XqAt", "-F", "\t", "-P", "null=NULL", "-v", "ON_ERROR_STOP=1",
      "-h", AC / "run", "-U", getpass.getuser(), "-d"]
MY = ["mysql", "--no-defaults", "--protocol=socket", "-S", AC / "run/mysql.sock",
      "-uroot", "-NBr", "--binary-as-hex", "--default-character-set=utf8mb4"]


def execute(pg, sql, db=DB):
    command = (PG + [db]) if pg else MY + ([db] if db else [])
    result = subprocess.run(command, input=sql + "\n", capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return result.stdout.splitlines()


def literal(pg, value):
    if value is None:
        return "NULL"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, bytes):
        return f"decode('{value.hex()}','hex')" if pg else f"X'{value.hex()}'"
    if isinstance(value, float):
        return str(value)
    if not pg:
        value = value.replace("\\", "\\\\")
    return "'" + value.replace("'", "''") + "'"


def values(pg, args):
    return ", ".join(literal(pg, v) for v in args)


def initialize(suite, stack):
    if any(k in os.environ for k in ("PGHOSTADDR", "PGSERVICE", "PGOPTIONS")):
        raise ValueError("Use the project socket without service overrides")
    if (execute(True, "SHOW data_directory;", "postgres") != [str(AC / "pg")] or
            execute(False, "SELECT @@datadir;", "") != [str(AC / "mysql") + "/"]):
        raise ValueError("Expected project databases")
    for pg, admin in [(True, "postgres"), (False, "")]:
        options = "" if pg else " CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        execute(pg, f"CREATE DATABASE {DB}{options};", admin)
        stack.callback(execute, pg, f"DROP DATABASE {DB};", admin)
    execute(True, suite.postgres_schema.read_text())
    for folder in suite.mysql_dirs:
        for file in sorted(folder.glob("*.sql")):
            execute(False, file.read_text())
    tables = sorted(execute(False, "SHOW TABLES;"))
    other = execute(True, f"SELECT tablename FROM pg_tables WHERE schemaname='{suite.schema}';")
    if not tables or tables != sorted(other) or any(not re.fullmatch("[a-z_]+", t) for t in tables):
        raise ValueError(f"Check tables {set(tables) ^ set(other)}")
    for pg in (True, False):
        sql = [preamble(pg, suite)]
        if not pg:
            sql += ["SET FOREIGN_KEY_CHECKS=0"] + [f"DELETE FROM {t}" for t in tables]
            sql.append("SET FOREIGN_KEY_CHECKS=1")
        for target, rows in suite.rows.items():
            for row in rows:
                sql.append(f"INSERT INTO {target} VALUES ({values(pg, row)})")
        for table, next_id in suite.identities.items():
            action = f"ALTER COLUMN id RESTART WITH {next_id}" if pg else f"AUTO_INCREMENT={next_id}"
            sql.append(f"ALTER TABLE {table} {action}")
        execute(pg, ";\n".join(sql) + ";")
    return tables


def preamble(pg, suite):
    if pg:
        return f"SET search_path TO {suite.schema},pg_catalog; SET TIME ZONE 'UTC'"
    return "SET time_zone='+00:00'"


def catalog(path):
    result = {}
    for record in contents(path.name).split("\n\n"):
        header, sql = record.splitlines()
        name = header.split()[1]
        if name in result:
            raise ValueError(f"Duplicate {name}")
        result[name] = sql
    return result


def normalize(value):
    # Fixture text excludes CLI null/boolean markers, hex strings, tabs and newlines.
    if re.fullmatch(r"(?:0x|\\x)[0-9a-fA-F]*", value):
        return "hex:" + value[2:].lower()
    if re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\+00", value):
        return value[:-3]
    return {"t": "1", "f": "0"}.get(value, value)


def run(pg, suite, tables, statement, cases, empty, ordered, timestamps):
    sql = [preamble(pg, suite), "BEGIN"]
    if empty:
        # Fixture order is parents first.
        for target in reversed(suite.rows):
            sql.append("DELETE FROM " + target.split("(")[0])
    if pg:
        indices = iter(range(1, 256))
        sql.append("PREPARE q AS " + re.sub(r"\?", lambda _: "$" + str(next(indices)), statement))
    else:
        sql.append("PREPARE q FROM " + literal(False, statement))
    for index, args in enumerate(cases):
        if len(args) != statement.count("?"):
            raise ValueError(f"Expected {statement.count('?')} bindings, got {len(args)}")
        if pg:
            sql.append("SELECT floor(extract(epoch from statement_timestamp()))::bigint")
            sql.append("EXECUTE q" + ("(" + values(pg, args) + ")" if args else ""))
        else:
            sql.append(f"SET timestamp={timestamps[index][0]}")
            variables = []
            for i, arg in enumerate(args):
                variables.append(f"@p{i}")
                sql.append(f"SET @p{i}={literal(False, arg)}")
            sql.append("EXECUTE q" + (" USING " + ",".join(variables) if args else ""))
        if pg:
            sql.append("SELECT '__clock__', floor(extract(epoch from statement_timestamp()))::bigint")
        sql.append("SELECT '__tables__'")
        sql.extend(f"SELECT '{t}', x.* FROM {t} x" for t in tables)
        sql.append("SELECT '__end__'")
    output = iter(execute(pg, ";\n".join(sql + ["ROLLBACK;"])))
    result = []
    for index in range(len(cases)):
        if pg:
            timestamps.append([int(next(output))])
        for label, marker, keep in [("result", "__tables__", ordered), ("state", "__end__", False)]:
            rows = []
            while (row := next(output)) != marker:
                if pg and row.startswith("__clock__\t"):
                    timestamps[-1].append(int(row.split()[1]))
                    continue
                rows.append("\t".join(map(normalize, row.split("\t"))))
            result.append(f"{index} {label}")
            result.extend(rows if keep else sorted(rows))
    if next(output, None) is not None:
        raise ValueError("Extra output")
    return result


def compare(key, suite):
    base = Path("project/sql/queries")
    mysql = catalog(base / f"{key}.sql")
    overrides = catalog(base / f"{key}.postgres.sql")
    extra = (overrides.keys() | suite.cases.keys()) - mysql.keys()
    if extra:
        raise ValueError(f"Unknown statements {extra}")
    passed = 0
    with ExitStack() as stack:
        tables = initialize(suite, stack)
        for name, sql in mysql.items():
            if name not in suite.cases:
                print(name, "not tested (missing inputs)")
                continue
            try:
                for empty in ([False, True] if sql.startswith("SELECT") else [False]):
                    ordered = bool(re.search(r"\bORDER BY\b", sql, re.I))
                    cases = suite.cases[name]
                    # Freeze MySQL at the PostgreSQL clock. A second boundary
                    # during EXECUTE makes the sample ambiguous. Repeat both
                    # sides together so generated IDs remain in sync.
                    for _ in range(3):
                        timestamps = []
                        right = run(True, suite, tables, overrides.get(name, sql), cases, empty, ordered, timestamps)
                        left = run(False, suite, tables, sql, cases, empty, ordered, timestamps)
                        if all(before == after for before, after in timestamps):
                            break
                    else:
                        raise RuntimeError("Could not synchronize clocks")
                    if left != right:
                        diff = difflib.unified_diff(left, right, "mysql", "postgres", n=0, lineterm="")
                        raise ValueError("\n".join(diff))
                passed += 1
                print(name, "same")
            except (ValueError, RuntimeError, StopIteration, subprocess.TimeoutExpired) as err:
                print(name, "different")
                print(name, err, file=sys.stderr)
    print(f"{passed}/{len(mysql)} same in {time.monotonic()-start:.2f}s")
    return passed == len(mysql) and passed > 0


if __name__ == "__main__":
    start = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("database", choices=SUITES)
    name = parser.parse_args().database
    sys.exit(0 if compare(name, SUITES[name]) else 1)
