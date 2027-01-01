# Same-host scripted MySQL comparison

All four integrity trials matched across 14 actions. All four workload trials completed
20,020 operations each with the expected final rows, query counts and row counts.
The [phase comparison](comparison.md) applies the original thresholds. The table
reads reference → candidate even when the candidate ran first. [Queue tails and drain](queues.md)
are separate from end-to-end latency. Synchronous lookups do not enqueue work.

The only first-pair flag was individual load throughput (168.72 → 146.77 operations/s).
In reverse order it fell by 6.1%, inside the 10% limit. Seven phases flagged in the
reverse pair, including individual load latency. No phase and metric breached twice.
The last reference trial completed in 395.0 s versus 464.3 s for the first, even though
both used the same binary. The candidate took 441.2 and 459.2 s. There is substantial
variation. A passing two-pair comparison does not rule out a smaller slowdown.

Both builds used Release and the same MySQL instance, four CPU equivalents and 16 GiB.
The compiler jobs and local realm were idle during timing. All arms used fresh schemas,
the original fixture, direct timing, four workers and ten warm-up loads per worker.
There were no deadlocks. See [reference integrity](16/integrity.json),
[reference workload](16/workload.json), [candidate integrity](18/integrity.json)
and [candidate workload](18/workload.json) for exact revisions, settings and samples.
This adds evidence to the [earlier cross-host result](../report.md) without replacing it.

## Reproduce

Use the core and module commits in each workload file with separate build directories.
Build the character_workload target in each. Set AC to the common local server directory.
Invoke the candidate's [pair runner](../../../tests/character_pair.py) from each arm's
own checkout. Run integrity first, then benchmark, each in order 16a, 18a, 18b, 16b.

```sh
python3 -B "$runner" "$mode" "$build" "$private_snapshot_directory" "$results/$mode-$arm.json"
```

Combine the two trials per revision in chronological order under the same metadata,
naming the benchmark file workload.json. Compare with the existing checker from the
candidate root. The command below reproduces comparison.md from the saved data.

```sh
PYTHONPATH=project/tests python3 -B - <<'PY'
from pathlib import Path
import compare_characters as check
folder = Path("project/reports/018/same-host")
check.BASE = folder / "16"
check.compare(folder / "18")
PY
```
