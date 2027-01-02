"""Explain the historical and extracted workload on the same disposable MySQL fixture."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import character_queries
from character_workload import READS, encode, fixture, mysql, save, scratch, seed


def explain(db, sql, args):
    # Only the synthetic values accepted by the workload encoder can reach this helper.
    names = [f"@a{i}" for i in range(len(args))]
    values = ", ".join(f"{key}={value!r}" for key, value in zip(names, args))
    source = sql.replace("'", "''")
    out = mysql(f"SET {values}; PREPARE plan FROM 'EXPLAIN {source}'; EXECUTE plan USING "
                + ", ".join(names) + "; DEALLOCATE PREPARE plan", db)
    columns = "id type table partitions access possible key length ref rows filtered extra".split()
    result = [dict(zip(columns, row.split("\t"), strict=True)) for row in out]
    if not result:
        raise ValueError("Missing plan")
    return result


def compare():
    original = character_queries.original()
    current = {}
    for block in character_queries.CATALOG.read_text().strip().split("\n\n"):
        header, sql = block.split("\n")
        current[header.split()[1]] = sql
    rows = fixture()
    results = {}
    with scratch() as db:
        seed(db, rows)
        for guid in range(1, 5):
            statements = [(name, guid) for name in READS + ["SEL_CHARACTER_NAME_DATA"]]
            statements += [("UPD_XP_ACCUMULATIVE", 1, guid)] + save(rows, guid, 1)
            plans = {}
            for stmt in statements:
                name = "CHAR_" + stmt[0]
                if name in plans:
                    continue
                encode(stmt)
                before = explain(db, original[name][0], stmt[1:])
                after = explain(db, current[name], stmt[1:])
                plans[name] = dict(original=before, extracted=after, same=before == after)
            results[guid] = plans
    return results


if __name__ == "__main__":
    result = compare()
    print(json.dumps(result, indent=2))
    if not all(p["same"] for group in result.values() for p in group.values()):
        raise SystemExit("Plan differences found")
