"""Read each run's own logs and saved samples. No database access needed after shutdown."""
from collections import Counter
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import time

from db_timing import measurements


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def read(path):
    return path.read_text(errors="replace") if path.exists() else ""


def machine(ac):
    memory = int(re.search(r"MemTotal:\s+(\d+)", read(Path("/proc/meminfo")))[1]) * 1024
    limit = read(Path("/sys/fs/cgroup/memory.max")).strip()
    if limit.isdigit():
        memory = min(memory, int(limit))
    cpu = read(Path("/sys/fs/cgroup/cpu.max")).split()
    jobs = int(subprocess.check_output(["nproc"]))
    cores = min(jobs, int(cpu[0]) / int(cpu[1])) if cpu and cpu[0].isdigit() else jobs
    disk = shutil.disk_usage(ac)
    return dict(nproc=jobs, cpu_cores=cores, memory_bytes=memory, disk_bytes=disk.total, free_bytes=disk.free)


def snapshot(directory, pid, rows):
    proc = Path(f"/proc/{pid}")
    fields = read(proc / "stat").rsplit(") ", 1)[1].split()
    hz = os.sysconf("SC_CLK_TCK")
    used = (int(fields[11]) + int(fields[12])) / hz
    elapsed = float(read(Path("/proc/uptime")).split()[0]) - int(fields[19]) / hz
    peak = int(re.search(r"VmHWM:\s+(\d+)", read(proc / "status"))[1])
    return dict(time=time.time(), rows=rows, peak_rss_kib=peak, average_cpu_pct=round(100 * used / elapsed, 2),
                free_bytes=shutil.disk_usage(directory).free)


def stats(log):
    pattern = r"Random Bots Stats: (\d+) online"
    result = []
    for block in re.split(r"(?=Random Bots Stats: )", log)[1:]:
        online = re.match(pattern, block)
        counts = re.findall(r"\b(Active|Moving|In flight|On mount|In combat|In BG|In Rest|Dead): (\d+)", block)
        if online and len(counts) >= 8:
            result.append({"online": int(online[1]), **{key: int(value) for key, value in counts[:8]}})
    return result


def distribution(rows, state):
    return dict(levels=dict(sorted(Counter(row[1] for row in rows).items())),
                zones=dict(sorted(Counter(row[2] for row in rows).items())), states=state)


def activity(before, after):
    old = {row[0]: row[1:] for row in before}
    common = [row for row in after if row[0] in old]
    return dict(compared=len(common),
                gained_xp_or_level=sum(level > old[i][0] or xp > old[i][2] for i, level, _, xp, _ in common),
                changed_zone=sum(zone != old[i][1] for i, _, zone, _, _ in common),
                saved_deaths=sum(deaths - old[i][3] for i, _, _, _, deaths in common))


def issues(directory, recorded):
    # The first manual run predates severity prefixes. Its categories were verified against source.
    groups = recorded or {}
    # Count each event once in its primary file. Errors.log and console are mirrors.
    for filename in (() if recorded else ("Server.log", "Playerbots.log", "Auth.log")):
        for line in read(directory / filename).splitlines():
            match = re.search(r"\b(ERROR|FATAL|WARN) \[([^]]+)] (.+)", line)
            if not match:
                continue
            level, category, message = match.groups()
            group = groups.setdefault(level, {}).setdefault(category, {"count": 0, "examples": []})
            group["count"] += 1
            if len(group["examples"]) < 5 and message not in group["examples"]:
                group["examples"].append(message)
    for categories in groups.values():
        for group in categories.values():
            examples = [re.sub(r" \(GUID Full: [^)]+\)", "", message)[:100] for message in group["examples"]
                        if not re.search(r"(?i)password|credential|token|account|@tcp|;\d+;|secret", message)]
            group["examples"] = list(dict.fromkeys(examples))[:5]
    return groups


def auth_timings(directory, start, end):
    """Summarize only timing markers, without exposing console output."""
    pattern = r"AUTH_TIME (\d+) (sync|async) (-?\d+) (\d+)"
    events = []
    for server in ("authserver", "worldserver"):
        for stamp, kind, stmt, micros in re.findall(pattern, read(directory / f"{server}.out")):
            events.append((int(stamp) / 1000, server, kind, int(stmt), int(micros)))

    def stats(rows):
        if not rows:
            return {"count": 0}
        durations = sorted(row[-1] for row in rows)
        slowest = max(rows, key=lambda row: row[-1])
        return dict(count=len(rows), median_us=statistics.median(durations),
                    p95_us=durations[math.ceil(len(rows) * 0.95) - 1], max_us=slowest[-1],
                    slowest_id=slowest[3], slowest_server=slowest[1])

    sample = [row for row in events if start <= row[0] <= end]
    return dict(sample=stats(sample), before_sample=stats([row for row in events if row[0] < start]),
                world_sync=stats([row for row in sample if row[1:3] == ("worldserver", "sync")]),
                world_sync_before=stats([row for row in events if row[0] < start and
                                         row[1:3] == ("worldserver", "sync")]),
                statements={str(i): stats([row for row in sample if row[3] == i])
                            for i in sorted({row[3] for row in sample})})


def summarize(directory, state):
    result = {key: state[key] for key in ("commits", "machine", "ports", "settings", "preparation", "requested",
                                         "ready_seconds", "all_online_seconds")}
    result["started_utc"] = datetime.fromtimestamp(state["started"], timezone.utc).isoformat(timespec="seconds")
    result["auth"] = state.get("auth", "mysql")
    if state.get("benchmark") and state.get("baseline_time") and state.get("end"):
        if "control" in state:
            result["database_timings"] = measurements(directory, state["baseline_time"], state["end"]["time"])
        result["auth_timings"] = auth_timings(directory, state["baseline_time"], state["end"]["time"])
    missing = state.get("unavailable", {}).copy()
    server = read(directory / "Server.log")
    bot_log = read(directory / "Playerbots.log")
    initialized = re.search(r"World Initialized In (\d+) Minutes (\d+) Seconds", server)
    if initialized:
        result["world_initialization_seconds"] = int(initialized[1]) * 60 + int(initialized[2])
    else:
        result["world_initialization_seconds"] = None
        missing["world_initialization_seconds"] = "World initialization time not found in Server.log."
    result["confirmed_overrides"] = sorted(key for key in state["settings"]
                                           if f"from environment variable 'AC_{key}'" in server)
    samples = stats(bot_log)
    first = state.get("first_stats") or (samples[0] if samples else None)
    last = samples[-1] if samples else None
    if not samples:
        missing["states"] = "No periodic bot statistics logged."
    before = state.get("baseline")
    end = state.get("end")
    result["start"] = distribution(before, first) if before is not None else None
    if before is None:
        missing["start"] = "Startup did not reach the requested population."
    else:
        result["sample_start_utc"] = datetime.fromtimestamp(state["baseline_time"], timezone.utc).isoformat(
            timespec="seconds")
    if end:
        rows = end["rows"]
        result.update({k: v for k, v in end.items() if k not in ("time", "rows")})
        result.update(end=distribution(rows, last), online=len(rows))
        if before is not None:
            result.update(activity(before, rows))
            result["observed_seconds"] = round(end["time"] - state["baseline_time"], 2)
    else:
        result.update(end=None, online=None, average_cpu_pct=None, peak_rss_kib=None)
        missing["end, online, average_cpu_pct, peak_rss_kib"] = "Final process/database sample unavailable."
    completed = re.findall(r"Accepted: \d+, Completed: (\d+), Rewarded:", bot_log)
    result["quests_completed"] = int(completed[-1]) if completed else None
    if not completed:
        missing["quests_completed"] = "No cumulative RPG quest summary logged."
    result["quest_turn_ins"] = bot_log.count(" turned in quest ")
    result["bot_stats_samples"] = len(samples)
    observed = [int(line.split()[1]) for line in read(directory / "counts").splitlines() if len(line.split()) == 2]
    result["online_samples"] = dict(Counter(observed or [s["online"] for s in samples]))
    result["online_sample_source"] = "database" if observed else "bot log"
    means = [int(n) for n in re.findall(r"\|- Mean: (\d+)ms", server)]
    maxima = [int(n) for n in re.findall(r"Percentiles \(95, 99, max\): \d+ms, \d+ms, (\d+)ms", server)]
    result["update_windows"] = len(means)
    result["mean_update_ms"] = round(statistics.mean(means), 2) if means else None
    result["max_update_ms"] = max(maxima, default=None)
    if not means or not maxima:
        missing["update_ms"] = "No complete update summary in Server.log."
    result["issues"] = issues(directory, state.get("issues"))
    result["errors"] = sum(item["count"] for level in ("ERROR", "FATAL")
                           for item in result["issues"].get(level, {}).values())
    result["warnings"] = (None if "warnings" in missing else
                          sum(item["count"] for item in result["issues"].get("WARN", {}).values()))
    result["unexpected_exits"] = state.get("unexpected_exit", [])
    result["crashes"] = None if result["unexpected_exits"] else 0
    if result["unexpected_exits"]:
        missing["crashes"] = "Process disappeared before stop. Exit cause unknown."
    result["clean_stop"] = state.get("clean_stop")
    if "stopped" not in state:
        missing["clean_stop"] = "No stop recorded."
    if state.get("startup_failed"):
        result["startup_failed"] = True
        missing["ready_seconds, all_online_seconds"] = "Startup failed."
    result["unavailable"] = missing
    return result


def markdown(runs):
    lines = ["# Local realm runs", "",
             "| Bots online / requested | Seconds observed | Turn-ins | Changed zone | Peak KiB | CPU % | Clean stop |",
             "|---|---|---|---|---|---|---|"]
    for run in runs:
        stop = {True: "yes", False: "no", None: "pending"}[run["clean_stop"]]
        values = [run["online"], run.get("observed_seconds"), run["quest_turn_ins"],
                  run.get("changed_zone"), run["peak_rss_kib"], run["average_cpu_pct"], stop]
        cells = [str(value) if value is not None else "—" for value in values]
        cells[0] += f" / {run['requested']}"
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "CPU is worldserver's lifetime average. 100% uses one core.",
              "See [run.json](run.json) for per-run measurements and unavailable fields.", ""]
    for run in runs:
        prefix = f"Run {run['started_utc']}"
        if "free_bytes" in run:
            lines.append(f"- {prefix} ended its sample with {run['free_bytes'] / 2**30:.2f} GiB free on disk.")
        if run["online"] != run["requested"]:
            lines.append(f"- {prefix} did not confirm the requested bot count at the end.")
        if run.get("startup_failed") or run["clean_stop"] is False or run["unexpected_exits"]:
            lines.append(f"- {prefix} had a startup or shutdown failure.")
        for level, entries in run["issues"].items():
            for category, details in entries.items():
                noun = "event" if details["count"] == 1 else "events"
                lines.append(f"- {prefix} logged {details['count']} {level} {noun} in {category}.")
    return "\n".join(lines) + "\n"


def report(stack, current, output):
    if (output / "run.json").exists() and not isinstance(json.loads((output / "run.json").read_text()), list):
        raise ValueError(f"Refusing to overwrite non-report state in {output}")
    runs = [summarize(p.parent, json.loads(p.read_text())) for p in sorted(stack.glob("run-*/run.json"))]
    runs.append(summarize(stack / "live", current))
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "run.json", runs)
    (output / "report.md").write_text(markdown(runs))
    print(output)
