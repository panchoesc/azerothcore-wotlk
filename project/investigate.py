"""Investigate timing overhead on the local project realm. Invoke through stack.sh."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import signal
import statistics
import subprocess
import tempfile
import time

import db_timing
import stack
import stack_report

MODES = ("off", "memory", "buffered", "direct")
CLIENT = ["--no-defaults", "--protocol=socket", "-S", str(stack.AC / "run/mysql.sock"), "-uroot"]
ROOT = stack.AC / "investigations"


def state():
    return json.loads(stack.STATE.read_text()) if stack.STATE.exists() else None


def sources():
    for path in sorted(stack.STACK.glob("run-*/run.json")):
        run = json.loads(path.read_text())
        if (run.get("clean_stop") and run.get("auth") == "mysql" and run.get("benchmark")
                and re.fullmatch(r"wow_trial_[0-9]+", run.get("trial") or "")):
            yield run


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def dump(db, path):
    with path.open("wb") as target:
        subprocess.run(["mysqldump", *CLIENT, "--skip-comments", "--skip-dump-date",
                        "--no-tablespaces", "--set-gtid-purged=OFF", "--skip-add-drop-table",
                        "--order-by-primary", "--hex-blob", db], stdout=target, check=True)
    # MySQL expands an implicit character set on reload. An explicit
    # collation already determines it. Keep every row byte unchanged.
    h = hashlib.sha256()
    with path.open("rb") as lines:
        for line in lines:
            if line.startswith(b"  `"):
                line = re.sub(rb" CHARACTER SET (\w+) COLLATE \1_", rb" COLLATE \1_", line, count=1)
            h.update(line)
    return h.hexdigest()


def snapshot(source, directory):
    if source not in {run["trial"] for run in sources()}:
        raise ValueError("Select a stopped MySQL benchmark from investigate sources")
    if stack.sql("SELECT @@datadir, @@port") != f"{stack.AC}/mysql/\t3306":
        raise ValueError("Expected the local project MySQL instance")
    return {pool: dump(f"{source}_{pool}", directory / pool) for pool in ("auth", "characters", "playerbots")}


def restore(directory, hashes):
    prefix = f"wow_trial_{time.time_ns()}"
    for pool, expected in hashes.items():
        db = f"{prefix}_{pool}"
        stack.sql(f"CREATE DATABASE {db} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        with (directory / pool).open("rb") as data:
            subprocess.run(["mysql", *CLIENT, "--binary-mode", db], stdin=data, check=True)
        if dump(db, directory / "check") != expected:
            raise ValueError(f"{pool} snapshot mismatch before start")
    return prefix


def sample(duration):
    begin = time.monotonic()
    run = state()
    with (stack.LIVE / "counts").open("x", buffering=1) as log:
        for offset in range(0, duration + 1, 10):
            time.sleep(max(0, begin + offset - time.monotonic()))
            if not all(stack.health(run).values()):
                raise RuntimeError("Lost a server")
            count = len(stack.bots())
            print(time.time(), count, file=log)
            if count != run["requested"]:
                raise RuntimeError(f"Population fell to {count}")


def summarize(directory):
    run = json.loads((directory / "run.json").read_text())
    times = [float(line.split()[0]) for line in (directory / "counts").read_text().splitlines()]
    if len(times) < 2 or not run.get("clean_stop"):
        raise ValueError("Run incomplete")
    duration = (len(times) - 1) * 10
    metrics = db_timing.measurements(directory, times[0], times[0] + duration)
    if (metrics["gaps"] or abs(times[-1] - times[0] - duration) > 1 or
            any(n != run["requested"] for _, n in metrics["samples"]) or not metrics["world_us"]["count"]):
        raise ValueError("Missing population or timing measurements")
    mode = "off" if run["control"] else run.get("collector", "direct")
    if mode == "1":
        mode = "direct"
    totals = Counter()
    windows = {}
    for server in stack.SERVERS:
        for line in db_timing.lines(directory / (server + ".out")):
            if match := re.search(r"DB_TOTAL (\d+) (\d+)", line):
                totals["events"] += int(match[1])
            if match := db_timing.UPDATE.search(line):
                seconds = int(match[1]) / 1e6 - times[0]
                if 0 <= seconds < duration:
                    windows.setdefault(int(seconds // 60), []).append(int(match[2]))
    if bool(metrics["statements"]) != (mode in ("direct", "buffered")):
        raise ValueError("Driver trace does not match mode")
    if (mode == "memory") != bool(totals["events"]):
        raise ValueError("Missing or unexpected memory collector summary")
    activity = stack_report.stats(stack_report.read(directory / "Playerbots.log"))
    metrics.update(mode=mode, seconds=duration, bots=run["requested"], commits=run["commits"],
                   settings=run["settings"], startup_s=run["all_online_seconds"],
                   cpu_pct=run["end"]["average_cpu_pct"], peak_kib=run["end"]["peak_rss_kib"],
                   zones=len({r[2] for r in run["end"]["rows"]}), lifetime_events=totals["events"],
                   activity={key: round(statistics.mean(item[key] for item in activity), 2)
                             for key in ("Moving", "In combat", "In flight") if activity},
                   minutes={str(i): db_timing.distribution(v) for i, v in windows.items()})
    return metrics


def show(row, detail=False):
    world = row["world_us"]
    print(f'{row["mode"]:10} {row["seconds"]:4}s  {row["bots"]} bots  mean {world["mean"]/1000:.3f} ms'
          f'  p95 {world["p95"]/1000:.3f}  p99 {world["p99"]/1000:.3f}  max {world["max"]/1000:.3f}'
          f'  CPU {row["cpu_pct"]}%  zones {row["zones"]}', flush=True)
    if detail:
        print("Mean periodic bot counts", row["activity"])
        print("Mean ms by minute", [round(m["mean"]/1000, 2) for m in row["minutes"].values()])
        for update in row["slow"]:
            print("Slow update", update)
        if row["statements"]:
            for pool, metrics in row["pools"].items():
                print(pool, "queue p99 us", metrics["queue_us"].get("p99"), "world wait", metrics["wait_us"])
            for key, values in sorted(row["statements"].items(),
                                      key=lambda item: item[1]["mean"] * item[1]["count"], reverse=True)[:8]:
                print(key, "calls", values["count"], "total ms", round(values["mean"] * values["count"]/1000, 2))


def compare(rows):
    if not rows or len(rows) % 2 or [r["mode"] for r in rows] != [r["mode"] for r in reversed(rows)]:
        raise ValueError("Expected complete forward and reverse runs")
    for row in rows:
        for key in ("settings", "seconds", "bots", "snapshot", "binaries"):
            if row[key] != rows[0][key]:
                raise ValueError(f"Unmatched {key}")
    means = {}
    for row in rows:
        means.setdefault(row["mode"], []).append(row["world_us"]["mean"])
    if "off" not in means or len(means) < 2 or any(len(v) != 2 for v in means.values()):
        raise ValueError("Expected two trials per mode including off")
    return {mode: dict(change_pct=100 * (sum(values) / sum(means["off"]) - 1),
                       pairs_pct=[100 * (a/b - 1) for a, b in zip(values, means["off"])])
            for mode, values in means.items() if mode != "off"}


def saved(folder):
    if folder is None:
        plans = sorted(ROOT.glob("*/plan.json"))
        if not plans:
            raise ValueError("No saved investigations")
        folder = plans[-1].parent
    plan = json.loads((folder / "plan.json").read_text())
    rows = [json.loads(path.read_text()) for path in sorted(folder.glob("trial-*.json"))]
    for i, row in enumerate(rows):
        if (i >= len(plan["order"]) or row["mode"] != plan["order"][i] or
                any(row[k] != plan[k] for k in ("seconds", "bots", "snapshot", "binaries"))):
            raise ValueError("Trial does not match plan")
    return folder, plan["order"], rows


def progress(folder=None):
    folder, order, rows = saved(folder)
    print(folder)
    print(f"{len(rows)}/{len(order)} completed. Remaining modes", *order[len(rows):])
    for row in rows:
        show(row)
    return order, rows


def report(folder):
    order, rows = progress(folder)
    if len(rows) != len(order):
        raise ValueError("Incomplete matrix")
    changes = compare(rows)
    for mode, values in changes.items():
        print(f'{mode} vs off {values["change_pct"]:+.2f}%  pairs', [round(x, 2) for x in values["pairs_pct"]])
    if rows[0]["seconds"] != 900 or rows[0]["bots"] != 50:
        print("Diagnostic run only. No calibration verdict.")
        return 0
    return int(any(abs(v["change_pct"]) > 5 for v in changes.values()))


def binaries():
    return {name: digest(stack.BIN / name) for name in stack.SERVERS}


def run(args):
    if (args.seconds < 10 or args.seconds % 10 or args.bots < 1 or args.warmup < 0 or
            len(set(args.modes)) != len(args.modes) or "off" not in args.modes or len(args.modes) < 2):
        raise ValueError("Use positive bots, whole ten-second intervals and distinct modes including off")
    initial = state()
    if initial and not initial.get("stopped") and (initial.get("benchmark") or initial["requested"] != 20
                                                  or initial["auth"] != "mysql"):
        raise ValueError("Stop the non-default realm separately")
    with tempfile.TemporaryDirectory(dir=stack.AC) as tmp:
        directory = Path(tmp)
        hashes = snapshot(args.source, directory)
        order = args.modes + args.modes[::-1]
        folder = ROOT / str(time.time_ns())
        folder.mkdir(parents=True)
        print("Results", folder, flush=True)
        identity = binaries()
        stack_report.write_json(folder / "plan.json", dict(source=args.source, snapshot=hashes, order=order,
                                binaries=identity, bots=args.bots, seconds=args.seconds, warmup=args.warmup))
        stack.stop(initial)
        try:
            for index, mode in enumerate(order):
                if binaries() != identity:
                    raise ValueError("Binaries changed during investigation")
                print(f"{index+1}/{len(order)} {mode}", flush=True)
                prefix = restore(directory, hashes)
                stack.start(state(), args.bots, benchmark=True, console=True, restored=prefix,
                            collector=mode, control=mode == "off")
                time.sleep(args.warmup)
                sample(args.seconds)
                stack.stop(state())
                row = summarize(stack.LIVE)
                row.update(snapshot=hashes, binaries=identity, archive=f"run-{state()['started']}")
                stack_report.write_json(folder / f"trial-{index:02}.json", row)
                show(row)
        finally:
            stack.stop(state())
            stack.start(state(), 20)
        return report(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sources", help="list archived, cleanly stopped MySQL trials")
    launch = commands.add_parser("run", help="run a matched matrix and restore 20 bots")
    launch.add_argument("--source", required=True, help="wow_trial_... prefix from sources")
    launch.add_argument("--seconds", type=int, default=900)
    launch.add_argument("--warmup", type=int, default=30)
    launch.add_argument("--bots", type=int, default=50)
    launch.add_argument("--modes", choices=MODES, nargs="+", default=list(MODES))
    commands.add_parser("progress", help="show completed trials during a run").add_argument("folder", nargs="?", type=Path)
    commands.add_parser("report", help="compare saved trial summaries").add_argument("folder", nargs="?", type=Path)
    commands.add_parser("inspect", help="explain a single archived run").add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.command == "sources":
        for entry in sources():
            print(entry["trial"], entry["requested"], "bots")
    elif args.command == "inspect":
        show(summarize(args.folder), True)
    elif args.command == "progress":
        progress(args.folder)
    elif args.command == "report":
        return report(args.folder)
    else:
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
