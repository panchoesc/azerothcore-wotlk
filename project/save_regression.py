"""Exercise the latency and throughput gates against real delayed MySQL commits."""
from contextlib import ExitStack
import json
from pathlib import Path
import sys

from character_workload import benchmark, scratch
from db_timing import regressions


def compare(reference, measured):
    if reference["fixture"] != measured["fixture"] or reference["expected"] != measured["expected"]:
        raise ValueError("Different fixtures or save outcomes")
    for sample in (reference, measured):
        if sample["save_us"]["count"] != 1000 or sample["ops_s"] <= 0:
            raise ValueError("Incomplete save workload")
    return regressions(reference, measured, metrics=("save_us",))


def delayed():
    with scratch() as db, ExitStack() as stack:
        return benchmark(db, stack, slow=True)


def main(source, output):
    report = json.loads(Path(source).read_text())
    first, second = report["trials"]
    results = []
    for trial in (first, second):
        phase = trial["phases"]["individual.dirty_save"]
        reference = dict(fixture=trial["fixture"], expected=phase["expected"],
                         save_us=phase["end_to_end_us"], ops_s=phase["ops_s"])
        measured = delayed()
        results.append(dict(reference=reference, delayed=measured, flags=compare(reference, measured)))
    Path(output).write_text(json.dumps(results, indent=2) + "\n")
    if not all(any(key.startswith("save_us.") for key in pair["flags"]) for pair in results):
        raise ValueError("Slowed save did not trip latency gate twice")
    print("Slowed saves detected in both pairs")


if __name__ == "__main__":
    main(*sys.argv[1:])
