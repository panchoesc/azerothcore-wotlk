"""Write a pool's PostgreSQL snapshot from a fresh MySQL database, or check the committed one.

Run from the core root. project/compare/local.sh starts the databases:
    python3 -B project/sql/postgres/snapshot.py characters [--check | --check-schema]
Tables that a module adds go to that module's data/postgres/<pool> directory.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[3]
RANGES = {"tinyint": 8, "smallint": 16, "mediumint": 24, "int": 32, "bigint": 64}
RESERVED = set("""all analyse analyze and any array as asc asymmetric both case cast check collate column constraint
    create default deferrable desc distinct do else end except false fetch for foreign from grant group having in
    initially intersect into lateral leading limit not null offset on only or order placing primary references
    returning select some symmetric table then to trailing true union unique user using variadic when where window
    with""".split())


def files(pool):
    """Yield (owner, state, path) in the order of the server's updater. Owner is None for the core."""
    core = [(f"data/sql/base/db_{pool}", None), (f"data/sql/updates/db_{pool}", "RELEASED"),
            (f"data/sql/updates/pending_db_{pool}", "PENDING")]
    for folder, state in core:
        for path in sorted((ROOT / folder).glob("*.sql")):
            yield None, state, path
    for module in sorted(p.parent.parent for p in (ROOT / "modules").glob(f"*/data/sql/{pool}")):
        for folder in ("base", "updates"):
            for path in sorted((module / "sql" / pool / folder).glob("*.sql")):
                yield module.parent, "MODULE", path


def mysql(sql, database=""):
    folder = os.environ.get("AC", f"/tmp/wow-sql-{os.getuid()}")
    socket = os.environ.get("MYSQL_UNIX_PORT", f"{folder}/run/mysql.sock")
    command = ["mysql", "--no-defaults", "-S", socket, "-uroot", "-NBr",
               "--default-character-set=utf8mb4"] + ([database] if database else [])
    result = subprocess.run(command, input=sql, capture_output=True, text=True, timeout=300)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return result.stdout.splitlines()


def load(pool, run):
    """Fill an empty database like a first server start. Return the module that added each table."""
    applied, owners = None, {}
    for owner, state, path in files(pool):
        if state and applied is None:
            applied = set(run("SELECT name FROM updates;"))
        if state and path.name in applied:
            continue
        try:
            run(path.read_text())
        except RuntimeError as error:
            raise RuntimeError(f"{path}: {error}") from error
        # A file may also drop or rename a table.
        owners = {table: owners.get(table, owner) for table in run("SHOW TABLES;")}
        if state:
            digest = hashlib.sha1(path.read_bytes()).hexdigest().upper()
            run(f"INSERT INTO updates (name, hash, state, timestamp, speed) VALUES "
                f"('{path.name}', '{digest}', '{state}', '2000-01-01', 0);")
    return owners


def name(identifier):
    result = identifier.lower()
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", result):
        raise ValueError(f"Unsupported name {identifier}")
    return f'"{result}"' if result in RESERVED else result


def quote(value):
    return "'" + value.replace("'", "''") + "'"


def column_type(row):
    """Return the PostgreSQL type and the limits that MySQL's strict mode enforces."""
    kind, column = row["DATA_TYPE"], name(row["COLUMN_NAME"])
    if kind in RANGES:
        bits = RANGES[kind]
        unsigned = "unsigned" in row["COLUMN_TYPE"]
        low, high = (0, 2**bits - 1) if unsigned else (-2**(bits - 1), 2**(bits - 1) - 1)
        for target, size in (("smallint", 16), ("int", 32), ("bigint", 64), ("numeric(20)", 999)):
            if high < 2**(size - 1):
                break
        if size == 999 and "auto_increment" in row["EXTRA"]:
            # PostgreSQL has no larger counter. The lost upper half of the range is out of reach.
            return "bigint", f" CHECK ({column} >= 0)"
        check = "" if not unsigned and bits == size else f" CHECK ({column} BETWEEN {low} AND {high})"
        return target, check
    if kind == "bit" and row["COLUMN_TYPE"] == "bit(1)":
        return "smallint", f" CHECK ({column} BETWEEN 0 AND 1)"
    if kind in ("char", "varchar", "enum"):
        check = ""
        if kind == "enum":
            check = f" CHECK ({column} IN ({row['COLUMN_TYPE'][5:-1]}))"
        return f"varchar({row['CHARACTER_MAXIMUM_LENGTH']})" + collation(row), check
    simple = {"tinytext": "text", "text": "text", "mediumtext": "text", "longtext": "text",
              "tinyblob": "bytea", "blob": "bytea", "mediumblob": "bytea", "longblob": "bytea",
              "float": "real", "double": "double precision", "datetime": "timestamp(0)", "timestamp": "timestamptz(0)"}
    suffix = collation(row) if kind.endswith("text") else ""
    return simple[kind] + suffix, ""


def collation(row):
    return ' COLLATE "C"' if row["COLLATION_NAME"].endswith("_bin") else " COLLATE text_ci"


def default(row):
    value = row["COLUMN_DEFAULT"]
    if value is None:
        return ""
    if value.startswith("CURRENT_TIMESTAMP"):
        return " DEFAULT date_trunc('second', statement_timestamp())"
    if "DEFAULT_GENERATED" in row["EXTRA"]:
        raise ValueError(f"Translate the default of {row['TABLE_NAME']}.{row['COLUMN_NAME']}")
    numeric = row["DATA_TYPE"] in RANGES or row["DATA_TYPE"] in ("float", "double")
    return " DEFAULT " + (value if numeric else quote(value))


class Database:
    def __init__(self, database):
        self.name = database

    def rows(self, table, where, order):
        columns = mysql(f"SELECT column_name FROM information_schema.columns WHERE table_schema='information_schema' "
                        f"AND table_name='{table}';")
        pairs = ",".join(f"'{c}',{c}" for c in columns)
        return [json.loads(line) for line in
                mysql(f"SELECT JSON_OBJECT({pairs}) FROM information_schema.{table} WHERE {where} ORDER BY {order};")]

    def describe(self):
        here = f"table_schema='{self.name}'"
        self.columns, self.indexes, self.foreign = {}, {}, {}
        for row in self.rows("COLUMNS", here, "table_name, ordinal_position"):
            self.columns.setdefault(row["TABLE_NAME"], []).append(row)
        for row in self.rows("STATISTICS", here, "table_name, index_name, seq_in_index"):
            if row["SUB_PART"]:
                raise ValueError(f"Translate the prefix index {row['INDEX_NAME']}")
            key = row["NON_UNIQUE"], row["INDEX_NAME"]
            self.indexes.setdefault(row["TABLE_NAME"], {}).setdefault(key, []).append(row["COLUMN_NAME"])
        for row in self.rows("KEY_COLUMN_USAGE", here + " AND referenced_table_name IS NOT NULL", "constraint_name"):
            self.foreign.setdefault(row["TABLE_NAME"], []).append(row)
        self.rules = {row["CONSTRAINT_NAME"]: (row["UPDATE_RULE"], row["DELETE_RULE"]) for row in
                      self.rows("REFERENTIAL_CONSTRAINTS", f"constraint_schema='{self.name}'", "constraint_name")}
        self.checks = {}
        clauses = {row["CONSTRAINT_NAME"]: row["CHECK_CLAUSE"] for row in
                   self.rows("CHECK_CONSTRAINTS", f"constraint_schema='{self.name}'", "constraint_name")}
        for row in self.rows("TABLE_CONSTRAINTS", here + " AND constraint_type='CHECK'", "constraint_name"):
            clause = re.sub(r"`(\w+)`", lambda m: name(m[1]), clauses[row["CONSTRAINT_NAME"]])
            self.checks.setdefault(row["TABLE_NAME"], []).append(clause)
        if self.rows("TRIGGERS", f"trigger_schema='{self.name}'", "trigger_name"):
            raise ValueError("Translate the new trigger")

    def create(self, table):
        lines, after = [], []
        for row in self.columns[table]:
            target, check = column_type(row)
            identity = " GENERATED BY DEFAULT AS IDENTITY" if "auto_increment" in row["EXTRA"] else ""
            null = " NOT NULL" if row["IS_NULLABLE"] == "NO" else ""
            lines.append(f"{name(row['COLUMN_NAME'])} {target}{identity}{null}{default(row)}{check}")
            if "on update" in row["EXTRA"]:
                column = name(row["COLUMN_NAME"])
                after.append(f"CREATE TRIGGER touch BEFORE UPDATE ON {name(table)} FOR EACH ROW\n"
                             f"    WHEN (OLD.* IS DISTINCT FROM NEW.* AND OLD.{column} = NEW.{column})\n"
                             f"    EXECUTE FUNCTION touch_{column}();")
        for (loose, index), columns in self.indexes.get(table, {}).items():
            keys = ", ".join(map(name, columns))
            if index == "PRIMARY":
                lines.append(f"PRIMARY KEY ({keys})")
            elif not loose:
                lines.append(f"UNIQUE ({keys})")
            else:
                after.append(f"CREATE INDEX ON {name(table)} ({keys});")
        lines += [f"CHECK {clause}" for clause in self.checks.get(table, [])]
        for row in self.foreign.get(table, []):
            rules = zip(("UPDATE", "DELETE"), self.rules[row["CONSTRAINT_NAME"]])
            actions = "".join(f" ON {event} {rule}" for event, rule in rules if rule != "NO ACTION")
            lines.append(f"FOREIGN KEY ({name(row['COLUMN_NAME'])}) REFERENCES "
                         f"{name(row['REFERENCED_TABLE_NAME'])} ({name(row['REFERENCED_COLUMN_NAME'])}){actions}")
        body = ",\n    ".join(lines)
        return "\n".join([f"CREATE TABLE {name(table)} (\n    {body}\n);"] + after) + "\n"

    def seed(self, table, where="TRUE"):
        columns = self.columns[table]
        picks = []
        for row in columns:
            column = f"`{row['COLUMN_NAME']}`"
            if row["DATA_TYPE"] == "bit":
                column += "+0"
            binary = row["DATA_TYPE"].endswith("blob")
            picks.append(f"HEX({column})" if binary else f"CAST({column} AS CHAR)")
        keys = self.indexes.get(table, {}).get((0, "PRIMARY")) or [c["COLUMN_NAME"] for c in columns]
        order = ", ".join(f"`{key}`" for key in keys)
        found = mysql(f"SET time_zone='+00:00'; SELECT JSON_ARRAY({','.join(picks)}) FROM `{table}` "
                      f"WHERE {where} ORDER BY {order};", self.name)
        if not found:
            return ""
        records = []
        for line in found:
            values = []
            for row, value in zip(columns, json.loads(line)):
                if value is None:
                    values.append("NULL")
                elif row["DATA_TYPE"].endswith("blob"):
                    values.append(f"decode('{value}', 'hex')")
                elif row["DATA_TYPE"] in RANGES or row["DATA_TYPE"] in ("float", "double", "bit"):
                    values.append(value)
                else:
                    values.append(quote(value + ("+00" if row["DATA_TYPE"] == "timestamp" else "")))
            records.append("(" + ", ".join(values) + ")")
        text = f"INSERT INTO {name(table)} ({', '.join(name(c['COLUMN_NAME']) for c in columns)}) VALUES\n"
        text += ",\n".join(records) + ";\n"
        for row in columns:
            if "auto_increment" in row["EXTRA"]:
                column = name(row["COLUMN_NAME"])
                text += (f"SELECT setval(pg_get_serial_sequence('{name(table)}', '{column}'), "
                         f"(SELECT max({column}) FROM {name(table)}));\n")
        return text


def generate(pool):
    """Return {path: text} for the core and each module that changes this pool."""
    database = Database("snapshot_" + uuid.uuid4().hex)
    mysql(f"CREATE DATABASE {database.name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
    try:
        owners = load(pool, lambda sql: mysql(sql, database.name))
        database.describe()
        names = {owner: [p for o, _, p in files(pool) if o == owner]
                 for owner in [None, *set(owners.values()) - {None}]}
        result = {}
        for owner, paths in names.items():
            folder = owner / "data/postgres" / pool if owner else ROOT / "project/sql/postgres" / pool
            tables = sorted(t for t, o in owners.items() if o == owner)
            header = f"SET search_path = wow_{pool}, pg_catalog;\n"
            schema = "-- Written by the core's project/sql/postgres/snapshot.py. Do not edit.\n"
            if not owner:
                schema += f"CREATE SCHEMA wow_{pool};\n"
            schema += header
            if not owner:
                schema += ("-- Ignore case and accents like utf8mb4_unicode_ci.\n"
                           "CREATE COLLATION text_ci (provider = icu, locale = 'und-u-ks-level1', "
                           "deterministic = false);\n")
                for column in sorted({name(r["COLUMN_NAME"]) for t in tables for r in database.columns[t]
                                      if "on update" in r["EXTRA"]}):
                    schema += (f"CREATE FUNCTION touch_{column}() RETURNS trigger LANGUAGE plpgsql AS\n"
                               f"$$ BEGIN NEW.{column} = date_trunc('second', statement_timestamp()); "
                               f"RETURN NEW; END $$;\n")
            tables.sort(key=lambda t: (t in database.foreign, t))
            result[folder / "schema.sql"] = schema + "\n" + "\n".join(map(database.create, tables))
            seed = "-- Starting data and the MySQL updates it contains. Written by snapshot.py.\n" + header
            for table in tables:
                if text := database.seed(table, "state<>'MODULE'" if table == "updates" else "TRUE"):
                    seed += "\n" + text
            if owner:
                listed = ",".join(quote(p.name) for p in paths)
                seed += "\n" + database.seed("updates", f"name IN ({listed})")
            result[folder / "seed.sql"] = seed
            base = owner or ROOT
            result[folder / "updates.sha256"] = "".join(
                f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(base)}\n" for p in paths)
        return result
    finally:
        mysql(f"DROP DATABASE {database.name};")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pool", choices=["characters"])
    parser.add_argument("--check", action="store_true", help="fail if the committed files differ")
    parser.add_argument("--check-schema", action="store_true", help="the same, for the tables alone")
    args = parser.parse_args()
    stale = False
    for path, text in generate(args.pool).items():
        if args.check_schema and path.name != "schema.sql":
            continue
        if args.check or args.check_schema:
            if not path.exists() or path.read_text() != text:
                print("Stale:", path)
                stale = True
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            print("Wrote", path)
    return int(stale)


if __name__ == "__main__":
    sys.exit(main())
