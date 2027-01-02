"""Run a single arm of a same-host ABBA comparison. Invoke in the selected source checkout."""
import argparse
from contextlib import ExitStack
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path.cwd() / 'project'))
import character_workload as workload
import investigate
import stack


def write(path, data):
    with path.open('x') as output:
        json.dump(data, output, indent=2)
        output.write('\n')


def measure(args):
    if investigate.state() and not investigate.state().get("stopped"):
        raise RuntimeError("Stop the managed realm before measurement")
    stack.BIN = args.build.resolve() / 'src/server/apps'
    workload.PROBE = args.build.resolve() / 'src/server/database/character_workload'
    if args.mode == 'snapshot':
        stack.start(investigate.state(), 50, benchmark=True, fresh=True, collector="direct")
        stack.stop(investigate.state())
        run = investigate.state()
        if not run.get("clean_stop"):
            raise RuntimeError("Snapshot requires a clean shutdown")
        # Only archived runs are eligible sources. Use the same archive
        # layout as stack.start while still holding the stack lock.
        stack.LIVE.rename(stack.STACK / f"run-{run['started']}")
        args.directory.mkdir()
        write(args.directory / "hashes.json", investigate.snapshot(run["trial"], args.directory))
        return
    if args.mode == 'world':
        hashes = json.loads((args.directory / 'hashes.json').read_text())
        trial = investigate.restore(args.directory, hashes)
        stack.start(investigate.state(), 50, benchmark=True, console=True, restored=trial, collector="direct")
        try:
            time.sleep(30)
            investigate.sample(900)
        finally:
            stack.stop(investigate.state())
        row = investigate.summarize(stack.LIVE)
        row.update(snapshot=hashes, binaries=investigate.binaries())
        if len(row["samples"]) != 91:
            raise ValueError("Incomplete world samples")
        write(args.output, row)
        return
    version, flush, sync = workload.mysql(
        "SELECT VERSION(), @@innodb_flush_log_at_trx_commit, @@sync_binlog")[0].split("\t")
    operation = workload.integrity if args.mode == 'integrity' else workload.benchmark
    with workload.scratch() as db, ExitStack() as pool:
        trial = operation(db, pool)
    if trial["final_expected"] != trial["final_actual"]:
        raise ValueError("Durable state mismatch")
    write(args.output, dict(suite=args.mode, engine="mysql", mysql_version=version, collector="direct",
                            warmup_loads_per_worker=10, workers=1 if args.mode == 'integrity' else 4,
                            flush_at_commit=flush, sync_binlog=sync, async_threads=1, sync_threads=1,
                            commits={k: subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"],
                                                                text=True).strip()
                                     for k, path in (("core", "."), ("module", "modules/mod-playerbots"))},
                            trials=[trial]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["integrity", "benchmark", "snapshot", "world"])
    parser.add_argument("build", type=Path)
    parser.add_argument("directory", type=Path, help="Private snapshot directory outside source control")
    parser.add_argument("output", type=Path)
    with (stack.STACK / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        measure(parser.parse_args())
