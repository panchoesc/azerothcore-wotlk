# Local auth with 50 bots

Both setups held **50/50 in 91 of 91 samples** over 15 minutes. The status
page returned the same count on both interfaces. Both servers shut down
cleanly in each run. The 4.458 s maximum from the earlier baseline did
not recur. One run per engine cannot establish a performance advantage.

| Measurement | All MySQL | PostgreSQL auth |
|---|---:|---:|
| Time to 50 bots from start, s | 74.14 | 75.26 |
| Logged update windows during 900 s | 89 | 90 |
| Mean of window means, ms | 9.48 | 8.70 |
| Largest logged update, ms | 813 | 686 |
| Peak worldserver RSS, MiB | 4,482.6 | 4,426.6 |
| Lifetime worldserver CPU, % of one core | 94.23 | 93.67 |
| Auth driver calls in 900 s | 1,115 | 1,112 |
| Median / p95 / max auth call, ms | 0.467 / 0.679 / 14.428 | 0.215 / 0.642 / 5.134 |
| Synchronous world auth calls in 900 s | 0 | 0 |
| Longest synchronous world auth call before sampling, ms | 4.942 | 24.221 |
| Errors / warnings over run | 4 / 34 | 4 / 34 |

[Measurements by statement ID](metrics.json) include cold start and sample
totals separately. No driver or SQL execution errors. Each run logged a
denied process priority change, an empty guild cache reset, and two missing
Eye of Dar'Khan waypoint errors. The latter carry the sql.sql category and
also occurred in the earlier MySQL run. The warning counts reflect loader
diagnostics. No data repairs were made.

## Method

Used the same Release binaries, module and populated MySQL world. Ran
PostgreSQL first, then MySQL, each with fresh auth, character and playerbot
data. No server build during observation. Both used loopback, the
benchmark and console options, and a health and population check every
10 seconds. A workspace reconnect left the sampler running. Largest observed
interval was 10.06 s. Final process snapshots were taken 900.54 s after
reaching 50 bots for PostgreSQL and 917.82 s for MySQL. The latter shutdown
was issued separately after the sampler finished. Timing comparisons use
the first 900 s after reaching 50 bots, with server log timestamps resolved
to seconds. The full logs including startup and shutdown gave window means
of 8.55 ms and 9.33 ms respectively. Rolling 500-update summaries can overlap.
Sampling cannot exclude a brief disconnect between observations.

Most calls during play were realm list refreshes and IP checks, including
health probes. The largest call on each side was a realm list refresh in
authserver. Driver time excludes queueing. Memory is for worldserver alone.
The PostgreSQL startup outlier was the first synchronous account permission
lookup (statement 106). Its next four calls each took less than 0.5 ms.
The MySQL maximum at startup was a raw call, with no SQL text recorded.
This workload does not simulate 50 simultaneous client logins.

## Before moving characters

1. Instrument queue delays and transaction time in addition to driver calls.
   Separate blocking reads from worker operations. Check login and save
   bursts under load, especially cold permission reads.
2. Give each of the 490 prepared statements a fixture. Inventory has unique
   item and bag-slot keys. Test moving an item onto an occupied slot with
   two conflicting rows before translating the 20 REPLACE statements.
3. Verify complete transactions for mail attachments, auctions, guild bank
   transfers and character deletion and restoration. Inject a middle-write
   failure, reload, and verify ownership, balances and rollback.
4. Include null dates, binary account data with embedded zeros, cooldown
   boundaries, signed flags and unsigned limits. Preserve IDs across pools
   and test cross-engine account lookup after restart. Keep new statement
   IDs and native headers away from the server precompiled headers.

## Final checks

The timed runs used the same binaries. Review then found that authserver
submits the logon proof update through the asynchronous query API. Restricted
automatic replay on connection loss to prepared catalogue reads. Rebuilt the
driver, probe, both servers and tests. The timed runs were not repeated after
this recovery-only change. Did not force an ambiguous write failure.

- Real login via the pinned AzerothGhost client reached an empty character
  list on the local realm. Wrong password gave proof error 4. A one-hour
  console ban gave challenge error 12. Unban restored access. All six account
  IDs and names survived a stop and restart. The account logged in again.
- Final driver restart and typed SQL probes passed. Comparison returned
  132/132 in 6.91 seconds. Unit tests had 6,605 passes, 5,479 skips, one
  disabled and zero failures. All 24 project tests and all three lint commands
  passed. MySQL smoke had 8 passes and 174 tag exclusions. The existing smoke
  harness writes MySQL directly and was not run against PostgreSQL.
- Original MySQL profile reached 20 bots in 23.1 seconds. Status HTML and
  JSON passed on loopback and the machine interface, including population
  and absence of a database error. No external game client was used.
- The existing Release build and ccache were reused throughout. The shared
  connection and result header changes in the first ticket invalidated
  precompiled dependencies. Worldserver took 2,022 s (1,583 cache misses)
  and unit_tests 412 s (100 misses). The named-query change took 31 s for
  tests and 23 s for worldserver. Fixing the offline fixture took another
  27 s for tests. Later builds took at most 18 s each. Both PostgreSQL
  build modes used the same directory.
