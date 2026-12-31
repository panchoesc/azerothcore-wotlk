# Named character queries on MySQL

All 490 names, SQL strings, connection flags and binding counts match the original
C++ registrations at 085327f32. The generated catalogue has one literal per query
(longest 1,077 bytes). No shared statement header changed. Missing, duplicate and
unknown names throw during preparation. Two dedicated workers inserted recovery
items and synchronized before attaching loot. Both retained their own item ids.

## Scripted comparison

[Reference](../016/report.md) → [extracted](workload.json), in trial order.
Same Release build settings, MySQL server, durability, concurrency and direct logger.
Core 45334bfad and module 951a79c93. Both trials used fixture
`ec61282eaf984b29ea0f0833f47ab0bd1e6f1f961476b4c92d2be79d8b2b49fb`.
Each replay completed 20,020 actions and matched the reference state.
[Integrity](integrity.json) matched all 14 actions twice including rejection,
rollback, fresh reads, expected balances and corruption detection.

Each pair compares 1,000 observations per client. Sync lookup includes the adapter
round trip. Calls are listed per character in fixture order. Only individual
load p99 flagged in pair one (+1.365 ms). Pair two rose 0.639 ms, below the 1 ms
absolute floor. Throughput increased in both load trials. The cause of the tail
variation is unknown. No threshold was breached twice.

| Phase | Pair | Calls/client | p95 ms | p99 ms | ops/s | Flags |
| --- | --- | --- | --- | --- | --- | --- |
| individual.load | 1 | 7 | 1.419 → 1.868 | 2.376 → 3.741 | 845.11 → 867.74 | load_us.p99 |
| individual.sync_lookup | 1 | 1 | 0.208 → 0.178 | 0.328 → 0.220 | 4946.27 → 6162.91 |  |
| individual.dirty_save | 1 | 1 | 1.950 → 1.321 | 3.451 → 1.710 | 765.81 → 932.03 |  |
| individual.full_save | 1 | 48 | 8.143 → 6.878 | 11.258 → 12.015 | 163.81 → 209.36 |  |
| burst.load | 1 | 7/7/7/7 | 2.554 → 2.642 | 3.635 → 4.482 | 1711.1 → 1888.21 |  |
| burst.sync_lookup | 1 | 1/1/1/1 | 0.326 → 0.294 | 0.504 → 0.412 | 9343.89 → 11651.93 |  |
| burst.dirty_save | 1 | 1/1/1/1 | 4.934 → 3.830 | 9.083 → 9.731 | 1249.29 → 1663.59 |  |
| burst.full_save | 1 | 48/48/2/614 | 67.390 → 54.302 | 76.220 → 65.025 | 65.78 → 78.86 |  |
| individual.load | 2 | 7 | 1.291 → 1.348 | 1.729 → 2.368 | 938.6 → 971.35 |  |
| individual.sync_lookup | 2 | 1 | 0.167 → 0.185 | 0.273 → 0.222 | 5688.38 → 5952.68 |  |
| individual.dirty_save | 2 | 1 | 1.482 → 1.324 | 2.672 → 1.553 | 858.32 → 977.18 |  |
| individual.full_save | 2 | 48 | 7.539 → 6.007 | 9.821 → 6.810 | 184.64 → 212.15 |  |
| burst.load | 2 | 7/7/7/7 | 2.502 → 2.000 | 3.762 → 2.437 | 1645.62 → 2076.12 |  |
| burst.sync_lookup | 2 | 1/1/1/1 | 0.369 → 0.331 | 0.565 → 0.452 | 8911.73 → 11118.49 |  |
| burst.dirty_save | 2 | 1/1/1/1 | 3.579 → 3.086 | 4.968 → 5.166 | 1649.52 → 1842.05 |  |
| burst.full_save | 2 | 48/48/2/614 | 63.980 → 53.014 | 73.579 → 64.506 | 70.02 → 80.39 |  |

## Separate 20-bot run

All [91 ten-second samples](population.json) held 20 bots over 900 seconds on a fresh
MySQL realm. No new database errors. The existing priority warning and missing
waypoint logs recurred. This run is separate from the 50-bot calibration.

Unit suite 6,606 passed including the added catalogue test, 5,479 skipped, one disabled.
Project suite 43 passed. Smoke 8 passed and 174 skipped. C++ and SQL linters passed.

## Replay

Use the project environment and existing Release build with the reference commit
available in git. Stop the realm before the scripted measurements.

```bash
python3 -B project/tests/character_queries.py
python3 -B project/tests/recovery_items.py
mkdir -p "$AC/replay17"
project/stack.sh integrity characters --output "$AC/replay17/integrity.json"
project/stack.sh benchmark characters --output "$AC/replay17/workload.json"
python3 -B project/tests/compare_characters.py "$AC/replay17"
```
