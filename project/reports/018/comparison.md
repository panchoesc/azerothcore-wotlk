| Phase | Pair | Calls/client | p95 ms | p99 ms | ops/s | Flags |
| --- | --- | --- | --- | --- | --- | --- |
| individual.load | 1 | 7 | 1.419 → 12.718 | 2.376 → 17.253 | 845.11 → 143.66 | load_us.p95, load_us.p99, ops_s |
| individual.sync_lookup | 1 | 1 | 0.208 → 3.653 | 0.328 → 4.938 | 4946.27 → 671.35 | wait_us.p95, wait_us.p99, ops_s |
| individual.dirty_save | 1 | 1 | 1.950 → 31.389 | 3.451 → 52.460 | 765.81 → 87.84 | save_us.p95, save_us.p99, ops_s |
| individual.full_save | 1 | 48 | 8.143 → 68.714 | 11.258 → 100.432 | 163.81 → 27.03 | save_us.p95, save_us.p99, ops_s |
| burst.load | 1 | 7/7/7/7 | 2.554 → 15.438 | 3.635 → 22.419 | 1711.1 → 303.95 | load_us.p95, load_us.p99, ops_s |
| burst.sync_lookup | 1 | 1/1/1/1 | 0.326 → 4.010 | 0.504 → 6.171 | 9343.89 → 1226.58 | wait_us.p95, wait_us.p99, ops_s |
| burst.dirty_save | 1 | 1/1/1/1 | 4.934 → 38.335 | 9.083 → 60.603 | 1249.29 → 215.44 | save_us.p95, save_us.p99, ops_s |
| burst.full_save | 1 | 48/48/2/614 | 67.390 → 425.176 | 76.220 → 543.773 | 65.78 → 11.06 | save_us.p95, save_us.p99, ops_s |
| individual.load | 2 | 7 | 1.291 → 11.717 | 1.729 → 16.340 | 938.6 → 148.61 | load_us.p95, load_us.p99, ops_s |
| individual.sync_lookup | 2 | 1 | 0.167 → 3.298 | 0.273 → 5.145 | 5688.38 → 813.0 | wait_us.p95, wait_us.p99, ops_s |
| individual.dirty_save | 2 | 1 | 1.482 → 25.599 | 2.672 → 42.734 | 858.32 → 100.19 | save_us.p95, save_us.p99, ops_s |
| individual.full_save | 2 | 48 | 7.539 → 72.816 | 9.821 → 98.874 | 184.64 → 26.12 | save_us.p95, save_us.p99, ops_s |
| burst.load | 2 | 7/7/7/7 | 2.502 → 15.871 | 3.762 → 22.263 | 1645.62 → 298.1 | load_us.p95, load_us.p99, ops_s |
| burst.sync_lookup | 2 | 1/1/1/1 | 0.369 → 4.121 | 0.565 → 6.002 | 8911.73 → 1246.94 | wait_us.p95, wait_us.p99, ops_s |
| burst.dirty_save | 2 | 1/1/1/1 | 3.579 → 39.938 | 4.968 → 57.472 | 1649.52 → 221.16 | save_us.p95, save_us.p99, ops_s |
| burst.full_save | 2 | 48/48/2/614 | 63.980 → 432.771 | 73.579 → 529.511 | 70.02 → 10.86 | save_us.p95, save_us.p99, ops_s |
