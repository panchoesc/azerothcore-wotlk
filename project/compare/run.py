"""Run prepared statements in isolated local databases. Invoke via stack.sh or local.sh. See README.md."""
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
import characters

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from query_sources import contents

SUITES = {"auth": auth, "characters": characters}
AC = Path(os.environ["AC"]).resolve()
DB = "wow_compare_" + uuid.uuid4().hex
PG = ["psql", "-XqAt", "-F", "\t", "-P", "null=NULL", "-v", "ON_ERROR_STOP=1",
      "-h", AC / "run", "-U", getpass.getuser(), "-d"]
MY = ["mysql", "--no-defaults", "--protocol=socket", "-S", AC / "run/mysql.sock",
      "-uroot", "-NBr", "--binary-as-hex", "--default-character-set=utf8mb4"]


def execute(pg, sql, db=DB, timeout=30):
    command = (PG + [db]) if pg else MY + ([db] if db else [])
    result = subprocess.run(command, input=sql + "\n", capture_output=True, text=True, timeout=timeout)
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
    for file in suite.postgres_schemas():
        execute(True, file.read_text())
    suite.load_mysql(lambda sql: execute(False, sql, timeout=300))
    tables = sorted(execute(False, "SHOW TABLES;"))
    other = execute(True, f"SELECT tablename FROM pg_tables WHERE schemaname='{suite.schema}';")
    if not tables or tables != sorted(other) or any(not re.fullmatch("[a-z_]+", t) for t in tables):
        raise ValueError(f"Check tables {set(tables) ^ set(other)}")
    for pg in (True, False):
        sql = [preamble(pg, suite)]
        if not pg:
            sql += ["SET FOREIGN_KEY_CHECKS=0"] + [f"DELETE FROM `{t}`" for t in tables]
            sql += ["SET FOREIGN_KEY_CHECKS=1"] + adapt_mysql()
        for target, rows in suite.rows.items():
            for row in rows:
                sql.append(f"INSERT INTO {quoted(pg, target)} VALUES ({values(pg, row)})")
        execute(pg, ";\n".join(sql) + ";")
        freeze(pg, suite)
    align_counters(suite)
    return tables


def adapt_mysql():
    """Let every table roll back after a case, which MyISAM cannot, and print BIT columns as numbers."""
    tables = execute(False, "SELECT table_name FROM information_schema.tables WHERE table_schema=DATABASE() "
                            "AND engine <> 'InnoDB';")
    bits = execute(False, "SELECT table_name, column_name, IF(is_nullable='YES', 'NULL', 'NOT NULL') "
                          "FROM information_schema.columns WHERE table_schema=DATABASE() AND data_type='bit';")
    sql = [f"ALTER TABLE `{table}` ENGINE=InnoDB ROW_FORMAT=DYNAMIC" for table in tables]
    for table, column, null in (row.split("\t") for row in bits):
        sql.append(f"ALTER TABLE `{table}` MODIFY `{column}` TINYINT UNSIGNED {null}")
    return sql


def quoted(pg, target):
    """Quote the names in "table(column,...)". MySQL reserves groups and rank, PostgreSQL keeps names in lower case."""
    mark = '"' if pg else "`"
    return re.sub(r"\w+", lambda name: mark + (name[0].lower() if pg else name[0]) + mark, target)


def align_counters(suite):
    """Continue every generated id after the highest starting row. PostgreSQL does not count rows that name their id."""
    found = execute(False, "SELECT table_name, column_name FROM information_schema.columns "
                           "WHERE table_schema=DATABASE() AND extra LIKE '%auto_increment%';")
    sql = {True: [preamble(True, suite)], False: [preamble(False, suite)]}
    for table, column in (row.split("\t") for row in found):
        next_id = int(execute(False, f"SELECT COALESCE(MAX(`{column}`), 0) + 1 FROM `{table}`;")[0])
        sql[True].append(f'ALTER TABLE "{table}" ALTER COLUMN "{column.lower()}" RESTART WITH {next_id}')
        sql[False].append(f"ALTER TABLE `{table}` AUTO_INCREMENT={next_id}")
    for pg, statements in sql.items():
        execute(pg, ";\n".join(statements) + ";")


def freeze(pg, suite):
    """Give both engines the same value where a starting row took the time of its insert."""
    owner = f"'{suite.schema}'" if pg else "DATABASE()"
    columns = execute(pg, "SELECT table_name, column_name FROM information_schema.columns "
                          f"WHERE table_schema={owner} AND data_type LIKE 'timestamp%' "
                          "AND (column_default LIKE '%statement_timestamp%' "
                          "OR column_default LIKE 'CURRENT_TIMESTAMP%');")
    sql, mark = [preamble(pg, suite)], '"' if pg else "`"
    for table, column in (row.split("\t") for row in columns):
        column = mark + column + mark
        sql.append(f"UPDATE {mark}{table}{mark} SET {column}='2020-01-01' WHERE {column} > '2026-01-01'")
    execute(pg, ";\n".join(sql) + ";")


def preamble(pg, suite):
    if pg:
        return f"SET search_path TO {suite.schema},pg_catalog; SET TIME ZONE 'UTC'"
    return "SET time_zone='+00:00'"


def catalog(path):
    result = {}
    for record in contents(path.name).split("\n\n"):
        if record.count("\n") != 1 or not record.startswith("-- "):
            raise ValueError(f"{path.name} needs a name line, a query line and a blank line here: {record[:80]!r}")
        header, sql = record.splitlines()
        name = header.split()[1]
        if name in result:
            raise ValueError(f"Duplicate {name}")
        result[name] = sql
    return result


def numbered(statement):
    indices = iter(range(1, 256))
    return re.sub(r"\?", lambda _: "$" + str(next(indices)), statement)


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
            sql.append("DELETE FROM " + quoted(pg, target.split("(")[0]))
    if pg:
        sql.append("PREPARE q AS " + numbered(statement))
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
        mark = '"' if pg else "`"
        sql.extend(f"SELECT '{t}', x.* FROM {mark}{t}{mark} x" for t in tables)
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


def unprepared(queries, suite):
    """Return {name: error} for the statements that PostgreSQL refuses, checked as the C++ driver prepares them."""
    sql = [preamble(True, suite) + ";"]
    for name, statement in queries.items():
        sql.append(f"\\echo @{name}\nPREPARE q AS {numbered(statement)};\nDEALLOCATE ALL;")
    command = [part for part in PG if part not in ("-v", "ON_ERROR_STOP=1")] + [DB]
    output = subprocess.run(command, input="\n".join(sql) + "\n", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, timeout=60, check=True).stdout
    errors, seen = {}, []
    for line in output.splitlines():
        if line.startswith("@"):
            seen.append(line[1:])
        elif "ERROR:" in line:
            errors.setdefault(seen[-1], line.split("ERROR:")[1].strip())
    if seen != list(queries):
        raise RuntimeError("PostgreSQL stopped before the last statement")
    return errors


def check_todo(errors, todo):
    """The todo lists name exactly the statements that still need a PostgreSQL version."""
    problems = [f"{name} fails on PostgreSQL: {errors[name]}" for name in errors if name not in todo]
    problems += [f"{name} works or is gone. Remove it from its todo list" for name in todo if name not in errors]
    return problems


def idle(output, before):
    """A case proves nothing when a read returns no row and a write changes none."""
    parts, name = {}, None
    for line in output:
        if re.fullmatch(r"\d+ (?:result|state)", line):
            name = line
            parts[name] = []
        else:
            parts[name].append(line)
    return not any(rows if name.endswith("result") else rows != before for name, rows in parts.items())


def compare(key, suite, only=()):
    base = Path("project/sql/queries")
    mysql = catalog(base / f"{key}.sql")
    overrides = catalog(base / f"{key}.postgres.sql")
    extra = (overrides.keys() | suite.cases.keys()) - mysql.keys()
    if extra:
        raise ValueError(f"Unknown statements {extra}")
    if set(only) - mysql.keys():
        raise ValueError(f"Unknown statements {set(only) - mysql.keys()}")
    passed, problems = 0, []
    with ExitStack() as stack:
        tables = initialize(suite, stack)
        if suite.partial:
            errors = unprepared({name: overrides.get(name, sql) for name, sql in mysql.items()}, suite)
            problems = check_todo(errors, suite.todo)
            problems += [f"{name} has a PostgreSQL version without a case" for name in overrides
                         if name not in suite.cases]
            print(f"{len(mysql) - len(errors)}/{len(mysql)} prepare on PostgreSQL, {len(suite.todo)} in the todo lists")
            before = run(False, suite, tables, "SELECT 1", [()], False, False, [[0]])[3:]
            if only:
                problems = [line for line in problems if line.split()[0] in only]
                problems += [f"{name} has no case" for name in only if name not in suite.cases]
        for name, sql in mysql.items():
            if only and name not in only:
                continue
            if name not in suite.cases:
                if not suite.partial:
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
                    if suite.partial and not empty and idle(left, before):
                        raise ValueError("No case returns or changes a row")
                passed += 1
                print(name, "same")
            except (ValueError, RuntimeError, StopIteration, subprocess.TimeoutExpired) as err:
                print(name, "different")
                problems.append(f"{name} is different")
                print(name, err, file=sys.stderr)
    print(f"{passed}/{len(mysql)} same in {time.monotonic()-start:.2f}s")
    for line in problems:
        print("PROBLEM:", line)
    return not problems and passed > 0 and (suite.partial or bool(only) or passed == len(mysql))


if __name__ == "__main__":
    start = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("database", choices=SUITES)
    parser.add_argument("statement", nargs="*", help="compare only these")
    options = parser.parse_args()
    sys.exit(0 if compare(options.database, SUITES[options.database], options.statement) else 1)
