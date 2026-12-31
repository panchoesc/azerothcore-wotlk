# MySQL character reference

**Use direct logging for opt-in measurement.** In the matched trials its mean world update
was 8.871 ms against 8.942 ms with database timing off (−0.80%). Both comparisons
were inside ±5%. Ordinary realms still have timing off. Preserve the independent
fresh-start observations below as evidence of variability.

## Matched free play

[Eight trials](matched.json) used identical binary and initial schema hashes, 50 bots,
30 seconds of warm-up after population and 900 measured seconds each. All 728 samples
held 50 bots without gaps. The independent world counter recorded 741,502 updates.
Server readiness took 24.03–27.06 s from process start, population took 24.05–27.07 s
including startup. These are process starts with warm OS caches.
The JSON records the exact order, windows, population, CPU, peak RSS, per-minute
distributions, thresholds and pool and statement counts. A count of zero means
no observation. The two direct trials are the detailed reference.

| Collector | Mean ms | Change vs off | Forward | Reverse |
| --- | ---: | ---: | ---: | ---: |
| Off | 8.942 | — | — | — |
| Memory | 10.648 | +19.07% | +19.67% | +18.44% |
| Buffered | 9.472 | +5.92% | +9.27% | +2.43% |
| Direct | 8.871 | −0.80% | −1.67% | +0.11% |

The complete diagnostic matrix returned 1 because memory and buffered exceeded 5%.
Only the second direct trial exceeded 500 ms, at 800.646 and 1,458.298 ms.
Both had 50 bots, no nearby login, save or map markers, and zero measured synchronous
database wait in all four pools. The 4.458 s event did not recur. Its cause remains
unknown. Bot behavior varies even on identical data.

## Scripted reference

[Individual samples and distributions](workload.json) come from two sequential runs
of 20,020 completed actions each on isolated schemas. No other tests, builds or realm
ran during measurement. Seed 16 identifies fixed synthetic inputs. Each of four
workers has one sync and one async character connection, ten warm-up loads and
one outstanding action at a time. A barrier drains each group. Measurements include
the adapter round trip. See [method and commands](../../STACK.md#character-database-measurements).
Each row has 1,000 observations per run for one client or 4,000 for four clients.
Values in each pair follow run order.

| Action | p95 ms | p99 ms | Completed/s |
| --- | ---: | ---: | ---: |
| Load | 1.419 / 1.291 | 2.376 / 1.729 | 845 / 939 |
| Sync lookup | 0.208 / 0.167 | 0.328 / 0.273 | 4,946 / 5,688 |
| Dirty save | 1.950 / 1.482 | 3.451 / 2.672 | 766 / 858 |
| Full save | 8.143 / 7.539 | 11.258 / 9.821 | 164 / 185 |
| Burst load | 2.554 / 2.502 | 3.635 / 3.762 | 1,711 / 1,646 |
| Burst lookup | 0.326 / 0.369 | 0.504 / 0.565 | 9,344 / 8,912 |
| Burst dirty save | 4.934 / 3.579 | 9.083 / 4.968 | 1,249 / 1,650 |
| Burst full save | 67.390 / 63.980 | 76.220 / 73.579 | 66 / 70 |

Burst dirty saves varied most in throughput. Compare future results to both originals.
InnoDB recorded 1,046 / 1,022 lock waits (4,664 / 3,910 ms cumulative), zero deadlocks
and therefore zero deadlock retries. No timeouts or unexpected rejections. Maximum
observed queued depth was one per worker and the slowest group drained in 124.134 ms.
Child CPU was 38.315 s across both runs and peak child RSS was 21,888 KiB.
The two reloaded state hashes matched the model and one another.

[Integrity ledger](integrity.json) uses core prepared statements, query holders and
transaction workers, with synthetic driver inputs. Each run checks 14 actions covering
mail, auctions, guild bank, trade, stack changes, save, soft deletion and restore.
Each action faces a duplicate-key rejection first and a forced transaction abort
after writes, then succeeds. Each outcome is checked through a fresh connection.
All four characters, 4,580 stackable units and 11 bags reconciled. Copper was
425,233 initially and 425,143 finally after 30 postage and 60 auction costs.
Both runs detected an unplaced item, a removed instance and one extra copper.
These checks exercise persistence. Gameplay rules and concurrent crash scenarios
need separate tests.

[Delayed saves](delayed.json) repeated 1,000 individual dirty saves twice with a
10 ms MySQL trigger in separate scratch schemas. The p95 rose to 13.590 / 13.441 ms
and throughput fell to 81.74 / 82.11 per second. The p95, p99 and throughput
alarms fired in each pair. No delay was installed during normal measurement.

## Reproduction

Release on AMD EPYC 9V74 with four CPU equivalents and 16 GiB memory limit,
MySQL 8.0.46, flush-at-commit and sync-binlog both 1. See each JSON for revisions,
inputs, counters and exact intervals. The free-play binaries remained unchanged
through the scripted runs. With the project environment loaded and the realm stopped,
use the existing build and a separate output directory to preserve this reference.

```bash
cmake --build "$AC/build" --target character_workload timing_check
project/stack.sh integrity characters --output "$AC/stack/integrity.json"
project/stack.sh benchmark characters --output "$AC/stack/workload.json"
python3 -B project/save_regression.py "$AC/stack/workload.json" "$AC/stack/delayed.json"
python3 -B project/tests/timing_check.py
project/stack.sh investigate run --source wow_trial_1798725112217479481
```

The last command requires the archived local source listed by
`project/stack.sh investigate sources` and restores the default realm on exit.

## Earlier independent fresh starts

**Failed the 5% timing budget.** Mean world update time rose from 10.638 ms to 11.943 ms
with database tracing enabled (+12.266% using equal weights per run).
Both orders exceeded the limit (+15.371% and +9.118%). Keep this evidence for comparison
when evaluating a lighter collector. This was the initial provisional result.

| Trial in order | Samples at 50 | Updates | Mean ms | p95 ms | p99 ms | Max ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Timed 1 | 91/91 | 71,779 | 12.356 | 44.037 | 76.579 | 614.227 |
| Control 1 | 91/91 | 82,527 | 10.710 | 37.037 | 61.704 | 347.732 |
| Control 2 | 91/91 | 83,551 | 10.567 | 37.616 | 61.362 | 741.373 |
| Timed 2 | 91/91 | 76,746 | 11.531 | 39.173 | 65.685 | 424.601 |

The original 4.458 s stall did not recur. The 614 ms update included 12.504 ms
of direct database waits (2.04%, all in the playerbots pool). The 741 ms update
occurred in a control so its database share is unknown. Free play varies between
runs. These differences alone cannot identify how much time the collector adds.

Follow [the trial procedure](../../STACK.md#character-database-measurements).
All four used the same Release binaries, with an independent update timer, fresh
local schemas, 30 seconds of warm-up after reaching population and 900 seconds of
observations. Checkout revisions recorded at startup differ as test and reporting
scripts evolved. The server executables were unchanged. An interrupted attempt
at timed 2 held 50 bots for 79 samples and was excluded. Its replacement started
fresh. All four completed trials shut down cleanly.

[Measurements](trials.json) contain per-run timings, slow updates and population
samples.
