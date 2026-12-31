# Engine interface on MySQL

Core 13fbbed67 with module 70432e11, Release, four CPU cores and 16 GiB. Existing configs have no
engine keys. Both servers used loopback, world on 18085 and auth on 3724.

| Run | Online samples | Observed seconds | Update windows | Mean / max ms |
|---|---|---:|---:|---:|
| [Baseline](../001/report.md) | 20 in 90 of 90 | 921 | 5 | 26.2 / 480 |
| Engine interface | 20 in 91 of 91 | 900.31 | 92 | 5.34 / 340 |
| Smoke | 0 bots | 21.44 | 3 | 2.67 / 110 |

Logged rolling windows cover different samples. No speedup can be inferred.
20 bots reached the target after 24.08 s, completed 12 quests and used 4,120,572 KiB peak world RSS.
Both stops were clean. Each run logged denied priority and a guild cache reset. The bot run also logged the
two known Eye of Dar'Khan missing paths. No new database error category.

- Database, authserver, worldserver and unit_tests built. Changes to precompiled headers invalidated the
  cached objects. Worldserver took 2,022 s (1,583 misses) and tests took 412 s to build (100 misses).
- 6,604 unit passes, 5,479 skips, one disabled, no failures. 20 project tests passed.
- Authserver rejected an isolated config with exit 1 and `Unsupported LoginDatabase.Engine 'nonsense'. Expected mysql.`
- `make -C e2e e2e-smoke` returned 0 with 8 passes and 174 tag exclusions across 40 packages.
- Native header search outside MySQL returned no matches. Both C++ linters passed. SQL lint initially
  failed fetching master. Fetching the remote default resolved to Playerbot f57e3dcc2 and passed all checks.
  Module clang-format 19 initially reported 187 existing violations. The formatted files passed and their
  concatenated string literals were unchanged.
- Self-review covered both pools, statement sizes, worker shutdown, result ownership and retry paths.
  No forced MySQL disconnect or manual game client run. Rebuild external modules that use the connection internals.
