# Paired persistence checkpoint

Core `7adcfb654863a8ecaad47e0ff74b78117fc99837` with module `c420803dadac0e4252d0a51aaf89079084424b2b`, Linux Release, Clang, one host. [Draft review and remaining risks](../architecture.md).

[Paired result](paired.json) contains one copy of the synthetic results. The MySQL-default and PostgreSQL-enabled builds produced byte-identical transaction and restart traces, compared before consolidation. Both used the **MySQL character pool**. PostgreSQL support is limited to the login pool here.

| Check | Result per build |
| --- | --- |
| Original statements and generated catalogue | 490 original entries unchanged, 195 additional entries |
| Cleanup | 8 exact survivor sets across two tables at 0, 256, 257 and 777 distinct owners |
| Concurrency controls | 22 of 32 unsafe without guards |
| Guarded schedules | 32 of 32 safe |
| Bank row requirements | 6 expected rejections with rollback, 1 exact-limit commit |
| Scripted transaction results | 56 base and 84 additional cases matched the ledger after success or injected first, middle or last write failure |
| Restart | 8 login, mail and withdrawal cases with durable checks following a graceful restart |

The login and relog cases issue the prepared online statements. They do not connect a client. The tests exercise the worker, fixture and guard order. They cannot prove that game sessions, hooks and live inventories agree. Keep the live checks separate.

The login SQL comparison matched 134/134 on a quiet machine. The initial run missed one clock window while compilers ran. The isolated PostgreSQL outage probe passed, including ambiguous commit and reconnect checks. Four focused C++ tests and 43 Python tests passed.

## Reproduction

Use the paired source trees and configured local database environment. The comparison command below consolidates the same worker functions used in separate disposable instances for this report. Build paths refer to separate configured build trees.

```sh
for tree in "$AC/build-default" "$AC/build"; do
  cmake --build "$tree" --target character_workload character_faults authserver
  AC_BUILD="$tree" python3 -B project/tests/character_queries.py
  AC_BUILD="$tree" project/stack.sh faults characters --recovery-only --output "$tree/recovery.json"
done
cmp "$AC/build-default/recovery.json" "$AC/build/recovery.json"
project/stack.sh compare auth
cmake --build "$AC/build" --target postgres_check
python3 -B project/tests/postgres_outages.py
python3 -B -m unittest discover project/tests
```

Keep both generated files. Compare parsed JSON against the compact checked-in result. The separate [same-host timings](../same-host/report.md) predate this recovery work.

## Fault matrix and same-machine repeat

The [isolated MySQL run](faults.json) includes all four interruption cases, six connection and lost-reply outcomes, six corruption checks and deadlock evidence. The remaining sections matched [paired.json](paired.json) exactly. The full runner exited successfully. Use `project/stack.sh faults characters --output "$AC/build/faults.json"` on the isolated test machine.

The [reference](16/workload.json) uses the MySQL checkpoint from before extraction. The [candidate](18/workload.json) records core `92f62332a` and module `c420803d`. Only the comparison wrapper and evidence changed in core after the candidate probe was built. Both compilers were paused. Run order was reference, candidate, candidate, reference. Each arm ran 20,020 operations. All 80,080 operations and both sets of [reference](16/integrity.json) and [candidate](18/integrity.json) integrity trials reconciled. No workload deadlocks were recorded.

See [action timings](comparison.md) and [queue waits](queues.md). The first pair flagged individual dirty save p95, p99 and throughput, plus full save throughput. In reverse order dirty save p95 fell from 8.656 to 7.662 ms, p99 from 13.305 to 9.934 ms and throughput increased from 193.33 to 198.10 operations/s. Full save throughput increased from 40.76 to 42.84 operations/s. No phase and metric breached twice. These scripted calls do not measure the cost of the new inventory checkpoints or world-thread waits.

Repeat the [same-host procedure](../same-host/report.md#reproduce) with these revisions and a new output directory. Recreate the action comparison from the committed measurements with this command.

```sh
PYTHONPATH=project/tests python3 -B - <<'PY'
from pathlib import Path
import compare_characters as check
folder = Path("project/reports/018/recovery")
check.BASE = folder / "16"
check.compare(folder / "18")
PY
```

See [matched realm runs and bot recreation](realm.md) and [live rejection and recovery](live.md) for the client results.
