"""Reduce opt-in local database measurements. Never copy arbitrary log lines."""
from collections import Counter, defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
import re
import statistics

ROOT = Path(__file__).resolve().parents[1]
POOLS = ("auth", "characters", "world", "playerbots")
CALL = re.compile(r"DB_CALL (\d+) (\w+) (sync|async) (-?\d+) (\d+) (\d+) (\d+)")
QUEUE = re.compile(r"DB_QUEUE (\d+) (\w+) (\d+) (\d+)")
WAIT = re.compile(r"DB_WAIT (\d+) (\w+) (\d+) (\d+)")
UPDATE = re.compile(r"WORLD_UPDATE (\d+) (\d+)")


def distribution(values):
    """Nearest-rank percentiles over individual observations, including zeros."""
    ordered = sorted(values)
    if not ordered:
        return {"count": 0}
    return dict(count=len(ordered), mean=round(statistics.mean(ordered), 3), max=ordered[-1],
                **{f"p{p}": ordered[math.ceil(len(ordered) * p / 100) - 1] for p in (50, 95, 99)})


def regressions(before, after, *, metrics=("world_us", "wait_us", "load_us", "save_us")):
    flags = []
    for key in metrics:
        for percentile in ("p95", "p99"):
            a, b = before[key][percentile], after[key][percentile]
            if b > a * 1.2 and b - a >= 1000:
                flags.append(f"{key}.{percentile}")
    if after["ops_s"] < before["ops_s"] * 0.9:
        flags.append("ops_s")
    return flags


def names():
    directory = ROOT / "src/server/database/Database/Implementation"
    files = {"characters": [directory / "CharacterDatabase.h", directory / "CharacterQueries.h"],
             "auth": [directory / "LoginDatabase.h", directory / "AuthQueries.h"],
             "world": [directory / "WorldDatabase.h"],
             "playerbots": [ROOT / "modules/mod-playerbots/src/Db/PlayerbotsDatabase.h"]}
    from query_sources import extensions
    result = {}
    for pool, paths in files.items():
        ids = {-2: "transaction", -1: "adhoc"}
        index = 0
        for path in paths:
            if not path.exists():
                continue
            for name, value in re.findall(r"^    ((?:CHAR|LOGIN|WORLD|PLAYERBOTS)_[A-Z0-9_]+)(?: = (\w+))?,",
                                          path.read_text(), re.M):
                if value.isdigit():
                    index = int(value)
                if index in ids:
                    raise ValueError(f"Duplicate {pool} statement slot {index}")
                ids[index] = name
                index += 1
        for index, name in extensions(pool):
            if index in ids or name in ids.values():
                raise ValueError(f"Duplicate {pool} registration {name} at {index}")
            ids[index] = name
        result[pool] = ids
    return result


def lines(path):
    if path.exists():
        with path.open(errors="replace") as source:
            yield from source


def context(directory):
    events = defaultdict(Counter)
    for file in ("Playerbots.log", "Server.log"):
        for line in lines(directory / file):
            if not re.match(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", line):
                continue
            for category, pattern in (("login", r"login|logged in"), ("save", r"\bsav(?:e|ed|ing)\b"),
                                      ("map_load", r"loading.*map|map.*loaded")):
                if re.search(pattern, line, re.I):
                    events[line[:19]][category] += 1
    return events


def measurements(directory, start, end):
    ids = names()
    calls = defaultdict(list)
    pools = {pool: defaultdict(list) for pool in POOLS}
    updates, waits, samples = {}, defaultdict(list), []
    for row in lines(directory / "counts"):
        stamp, online = row.split()
        samples.append((float(stamp), int(online)))
    for server in ("worldserver", "authserver"):
        for row in lines(directory / f"{server}.out"):
            if match := UPDATE.search(row):
                stamp, elapsed = map(int, match.groups())
                if start <= stamp / 1e6 <= end:
                    updates[stamp] = elapsed
            elif match := QUEUE.search(row):
                stamp, pool, delay, depth = match.groups()
                if start <= int(stamp) / 1e6 <= end:
                    pools[pool]["queue_us"].append(int(delay))
                    pools[pool]["depth"].append(int(depth))
            elif match := WAIT.search(row):
                stamp, pool, delay, tick = map(lambda v: int(v) if v.isdigit() else v, match.groups())
                if start <= (tick or stamp) / 1e6 <= end:
                    pools[pool]["blocked_us"].append(delay)
                    if tick and server == "worldserver":
                        waits[tick].append((delay, pool, "queued_commit"))
                        pools[pool]["wait_us"].append(delay)
            elif match := CALL.search(row):
                stamp, pool, kind, index, elapsed, acquisition, tick = match.groups()
                if not start <= (int(tick) or int(stamp)) / 1e6 <= end:
                    continue
                name = ids[pool].get(int(index), f"id_{index}")
                duration = int(elapsed)
                calls[f"{server}.{pool}.{kind}.{name}"].append(duration)
                pools[pool]["driver_us"].append(duration)
                if name == "transaction":
                    pools[pool]["transaction_us"].append(duration)
                if kind == "sync":
                    pools[pool]["acquire_us"].append(int(acquisition))
                    if int(tick) and server == "worldserver":
                        delay = duration + int(acquisition)
                        waits[int(tick)].append((delay, pool, name))
                        pools[pool]["wait_us"].append(delay)

    slow = []
    nearby = context(directory) if any(t > 500000 for t in updates.values()) else {}
    for tick, elapsed in updates.items():
        if elapsed <= 500000:
            continue
        blocked = Counter()
        for delay, pool, name in waits[tick]:
            blocked[pool] += delay
        at = tick / 1e6
        logged = Counter()
        for second in range(int(at) - 2, int(at + elapsed / 1e6) + 3):
            logged.update(nearby.get(datetime.fromtimestamp(second).strftime("%Y-%m-%d %H:%M:%S"), {}))
        closest = min(samples, key=lambda sample: abs(sample[0] - at), default=None)
        slow.append(dict(at=at, total_us=elapsed, wait_us={p: blocked[p] for p in POOLS},
                         db_percent=round(100 * sum(blocked.values()) / elapsed, 2),
                         slowest=sorted(waits[tick], reverse=True)[:5], nearby_log_mentions=dict(logged),
                         nearest_population=closest))
    if not calls:
        for update in slow:
            update.update(wait_us=None, db_percent=None, slowest=None)
    metrics = ("driver_us", "transaction_us", "queue_us", "depth", "acquire_us", "wait_us", "blocked_us")
    return dict(start=start, end=end, world_us=distribution(updates.values()),
                over_ms={str(t): sum(v > t * 1000 for v in updates.values()) for t in (50, 100, 500)},
                slow=slow, pools={p: {k: distribution(values[k]) for k in metrics} for p, values in pools.items()},
                statements={k: distribution(v) for k, v in sorted(calls.items())},
                samples=samples, gaps=[b[0] - a[0] for a, b in zip(samples, samples[1:]) if b[0] - a[0] > 11])


def trial(directory):
    state = json.loads((directory / "run.json").read_text())
    times = [float(row.split()[0]) for row in lines(directory / "counts")]
    if len(times) != 91 or times[-1] - times[0] < 899:
        raise ValueError("Expected 91 samples spanning 15 minutes")
    result = measurements(directory, times[0], times[0] + 900)
    if result["gaps"] or any(n != state["requested"] for _, n in result["samples"]):
        raise ValueError("Population or sampling failure")
    if not state.get("clean_stop") or not result["world_us"]["count"]:
        raise ValueError("Incomplete trial")
    if bool(result["statements"]) == state["control"]:
        raise ValueError("Incorrect instrumentation mode")
    result.update({k: state[k] for k in ("commits", "control", "all_online_seconds", "ready_seconds",
                                         "machine", "settings", "requested")})
    result.update({k: state["end"][k] for k in ("peak_rss_kib", "average_cpu_pct")})
    return result


def overhead(trials):
    """Equal weight per run. Preserve both orders so timing drift remains visible."""
    if [t["control"] for t in trials] != [False, True, True, False]:
        raise ValueError("Expected timed, control, control, timed runs")
    if any(t["requested"] != trials[0]["requested"] or t["settings"] != trials[0]["settings"] for t in trials):
        raise ValueError("Unmatched workload")
    timed, controls = [], []
    for run in trials:
        (controls if run["control"] else timed).append(run["world_us"]["mean"])
    percent = (statistics.mean(timed) / statistics.mean(controls) - 1) * 100
    return dict(controls_us=controls, timed_us=timed, change_pct=round(percent, 3),
                pairs_pct=[round(100 * (t / c - 1), 3) for t, c in zip(timed, controls)],
                within_budget=abs(percent) <= 5)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs=4, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = [trial(path) for path in args.runs]
    cost = overhead(results)
    args.output.write_text(json.dumps(dict(overhead=cost, runs=results), indent=2) + "\n")
    print(cost)
    raise SystemExit(0 if cost["within_budget"] else 1)
