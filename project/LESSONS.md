# What the migration taught us

Read the [measurements](BENCHMARKS.md) before changing a threshold. These conclusions
apply to the tested revisions and hardware. Each open question has a cheaper next test.

| Observation | Decision | Next useful experiment |
| --- | --- | --- |
| Independent starts suggested +12.27% timing overhead. Matched direct logging measured −0.80%. | Keep direct logging opt-in. Preserve the failed result. | Compare more matched pairs and record bot activity by phase. Identical initial data does not fix pathfinding, scheduling or random behavior. |
| Memory-only measured +19.07% and buffered +5.92%. Memory mode lacks detailed attribution. | Do not assume fewer writes mean a faster server. Keep experimental collectors out of routine measurements. | If profiling overhead returns, compare per-event CPU, event counts, scheduling and file I/O at the same work rate. |
| A 4.458 s update has not recurred. Direct trials recorded 800.646 and 1,458.298 ms with zero measured database wait. | Preserve the unknown cause. A zero measures only instrumented synchronous waits. | Correlate world, map worker, scheduler and bot activity around the same timestamp before optimizing SQL. |
| Character queue p95 reached 51.872 and 75.385 ms in direct trials. | Keep queue delay distinct from world-thread wait. | Compare driver time, acquisition, queue depth and burst drain before changing the pool size. |
| With the characters queue held for 10 s, the world stood still for 10 s during trades, mail, bids and guild bank moves. Code review found this, no benchmark did. | Never wait for a queued commit on the world thread. Hold the queue on purpose in a test. | Run `project/waits/test.sh` after any change to a transfer. |
| Individual full-save p95 was 7.539–8.143 ms. Four-client bursts reached 63.980–67.390 ms. | Preserve per-character distributions. The burst included a 614-call save and a two-call save, while the single profile used 48. | Cross character size and concurrency independently. Compare four typical characters with one heavy character and a mixed group. |
| Load p99 rose by 1.365 ms in the first extraction pair and 0.639 ms in the second. Throughput rose both times. | Retain the first flag. The second was below the absolute floor. | Inspect both query plans and row counts if the same tail moves again. |
| The original scripted trials had 1,046 and 1,022 lock waits, zero deadlocks. | Record contention even on successful runs. | Keep MySQL idle outside the probe because the counters are instance-wide. |
| MySQL 8 did not expose the assumed deadlock status variable. | Read the enabled lock_deadlocks counter from INNODB_METRICS. Missing evidence fails the run. | Check availability before a long benchmark. |

## Correctness lessons

A passing SQL parser proves very little about a transfer. Check the sender, recipient,
asset location, escrow and unrelated rows. A global sum misses compensating errors.
A rollback can hide a retry. Count attempts outside the affected transaction.
A dropped connection after COMMIT can hide a success. Reconcile before manual action.

A barrier between two recovery-item inserts and their loot inserts revealed what the
test needs to protect. The two dedicated sessions retained their own IDs. This does
not prove arbitrary pooled calls will always share a session. Keep the connection
pinned and test again when changing pool behavior.

A synthetic worker can cover a large SQL surface cheaply. It does not prove that
the client protocol, trade acceptance, auction policy or crash recovery is correct.
Document the layer under test. Add cases for stale character caches, retries after
lost replies, simultaneous withdrawals, COD double collection and crashes between
acknowledgement and reload.

## Engineering practices worth repeating

- Generate mechanical changes, then verify them with an independent check. For the
  490-query move we compared extracted text and compiled inputs, reused the loader,
  and avoided shared header changes. Preserve a pinned pre-extraction revision in
  shallow environments or fetch it before running the checker.
- Reuse the warm build. A low lifetime cache hit rate after a cold build says little
  about an incremental build. Compare counters before and after. Check changed
  compiler paths, flags, generated headers and precompiled headers before retrying.
- Save scripts in the repository, not only in the working machine. Save sanitized
  metrics and exact commands alongside a short decision. Keep full logs locally.
  Summarize counts and the first actionable failure. Capture the real exit status
  when piping to tee. Avoid loading whole archives into a chat.
- Separate the controlled workload from development probes, negative controls,
  other tests and free play. Do not discard a slow sample or hide an aborted run.
- Keep changes narrow, keep formatting churn out of module reviews and commit
  independent milestones. Check both author and committer identities before publishing.

## Automation backlog

These are proposals. Check the current CLI before using them.

1. A read-only `project/stack.sh doctor` should report revision and checkout drift,
   tool versions, build/cache availability, free disk, project socket ownership,
   configured ports, service health, GitHub identity and eligible snapshots. Redact
   secrets and make no repairs by default.
2. Extend `project/stack.sh faults characters`. It covers deadlocks, retries,
   disconnects, crashes, outages and idle connections on a private MySQL instance.
   It does not run the game handlers.
3. Extend `compare characters` from the auth fixtures. Surface missing cases, row
   differences, generated IDs, null semantics and affected counts by statement.
4. A `regression characters` command should read immutable reference artifacts,
   validate matching inputs and produce a small per-pair table with all flags and
   missing measurements. Reuse the existing comparison scripts.

For every substantial change, update the relevant guide with a reproducible observation,
the decision it supports, its limits and the next discriminating test.
