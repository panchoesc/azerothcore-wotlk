"""Compare two scripted MySQL replays with both original trials, retaining single-pair flags."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db_timing import regressions

BASE = Path(__file__).resolve().parents[1] / "reports/016"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def pairs(folder, suite):
    def load(path):
        return json.loads((path / (suite + ".json")).read_text())

    original, candidate = load(BASE), load(folder)
    for key in ("suite", "engine", "collector", "workers", "warmup_loads_per_worker", "mysql_version",
                "flush_at_commit", "sync_binlog", "async_threads", "sync_threads"):
        require(original[key] == candidate[key], key)
    require(len(original["trials"]) == len(candidate["trials"]) == 2, "Expected two trials")
    for left, right in zip(original["trials"], candidate["trials"]):
        for key in ("fixture", "seed", "final_actual", "final_expected"):
            require(left[key] == right[key], key)
        yield left, right


def compare(folder):
    for left, right in pairs(folder, "integrity"):
        require(left["initial"] == right["initial"] and left["detected"] == right["detected"], "fixture")
        require(list(left["actions"]) == list(right["actions"]), "action trace")
        for name, action in left["actions"].items():
            for key in ("calls", "expected", "actual", "copper", "quantities", "sink", "rejected", "rolled_back"):
                require(action[key] == right["actions"][name][key], name + "." + key)

    flags = []
    lines = ["| Phase | Pair | Calls/client | p95 ms | p99 ms | ops/s | Flags |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for index, (left, right) in enumerate(pairs(folder, "workload"), 1):
        require(left["row_counts"] == right["row_counts"], "row counts")
        require(list(left["phases"]) == list(right["phases"]), "phase order")
        flagged = set()
        for name, before in left["phases"].items():
            after = right["phases"][name]
            for key in ("calls", "clients", "repetitions", "expected", "errors", "rejected", "timeouts", "rows_read"):
                require(before[key] == after[key], name + "." + key)
            if before["repetitions"] == 1:
                continue
            kind = name.split(".")[1]
            metric = {"sync_lookup": "wait_us", "load": "load_us"}.get(kind, "save_us")
            samples = [before, after]
            for phase in samples:
                require(phase["end_to_end_us"]["count"] == phase["clients"] * 1000, name)
                require(phase["burst_drain_us"]["max"] < 60000000, "Queue drain " + name)
            checks = [{metric: p["end_to_end_us"], "ops_s": p["ops_s"]} for p in samples]
            changes = regressions(*checks, metrics=(metric,))
            flagged.update((name, change) for change in changes)
            calls = "/".join(map(str, after["calls"].values()))
            values = [" → ".join(f'{p[metric][key]/1000:.3f}' for p in checks) for key in ("p95", "p99")]
            rate = " → ".join(str(p["ops_s"]) for p in samples)
            lines.append(f"| {name} | {index} | {calls} | {values[0]} | {values[1]} | {rate} | {', '.join(changes)} |")
        flags.append(flagged)
    print("\n".join(lines))
    require(not flags[0] & flags[1], f"Repeated regressions: {sorted(flags[0] & flags[1])}")


if __name__ == "__main__":
    compare(Path(sys.argv[1]))
