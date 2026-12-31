# MySQL timing calibration with 50 bots

**Failed the 5% timing budget.** Mean world update time rose from 10.638 ms to 11.943 ms
with database tracing enabled (+12.266% using equal weights per run).
Both orders exceeded the limit (+15.371% and +9.118%). Keep this evidence for comparison
when evaluating a lighter collector. The baseline remains provisional.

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
samples. Scripted workloads and the complete integrity checks remain outstanding.
