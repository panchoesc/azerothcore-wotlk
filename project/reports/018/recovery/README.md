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
