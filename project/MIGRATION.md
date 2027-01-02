# Moving a database without changing gameplay

Use MySQL as the reference. Select the engine independently for each pool. The measured
configuration supports local PostgreSQL for auth. Characters, world and playerbots still
use MySQL. A passing auth test tells us nothing about character saves. Translating the
character queries to PostgreSQL has not started.

## Where to make a change

| Responsibility | Start here |
| --- | --- |
| Driver selection, dispatch and connection lifetime | `src/server/database/Database/` and `project/database/Postgres.cpp` |
| Name, SQL and connection flags | `project/sql/queries/` |
| Generated catalogue | `src/server/database/CMakeLists.txt` and `project/sql/queries/catalog.inc.in` |
| Shared loader and startup validation | `Database/Implementation/AuthQueries.cpp` under the database library and `project/database/QueryCatalog.h` |
| Fixture registration and differential checks | `project/compare/run.py` and `project/compare/auth.py` |
| Timing and synthetic state | `project/database/Timing.h`, `project/db_timing.py` and `project/character_ledger.py` |

Keep vendor includes and engine-specific behavior in implementation files. Use forward
declarations where practical. New statement IDs belong in a narrow header included by
callers. Keep existing IDs, numeric order and parameter order stable. A change to
DatabaseEnv.h, a prepared statement header or a precompiled header can rebuild most of
the server. Plan those changes together.

## Extract first, translate later

1. Freeze the initial MySQL workload, inputs and independent expected state. Record the
   revisions for both repositories and preserve the original measurements.
2. Inventory the prepared registrations and inline SQL separately. Include module code,
   transaction Append calls, formatted strings, utility functions and multiline literals.
   Classify dynamic table and column names separately. Parameters represent values.
3. Generate the mechanical extraction. Preserve whitespace inside SQL, flags, placeholder
   order, result columns and dependencies on connection-local state. Compare the original
   registration and the generated literal independently. Retain comments explaining
   special ordering or no-op statements. Review any expression the extractor cannot parse.
4. Reuse the shared catalogue. Each entry has a header such as
   `-- CHAR_SEL_CHARACTER BOTH` followed by a single SQL line. Use the actual flags.
   Keep shared statements in the base file. Put only necessary dialect differences in
   the engine file. Embed one short literal per query to avoid the MSVC string limit.
5. Validate before serving traffic. Missing, duplicate and unknown names must fail
   preparation with the offending name. Check flags and binding counts, then compare
   actual reads, mutations and failure results. Matching question-mark counts alone
   cannot detect swapped parameters.
6. Replay the same MySQL workload after each extraction. Only introduce a second
   engine once the MySQL checkpoint is reproducible. Keep the reports separate.

The [prepared extraction](reports/017/report.md) verified 490 registrations and the
generated catalogue. Its longest literal was 1,077 bytes. The
[inline extraction](reports/018/report.md) then moved the character SQL that was built in
place, in the core and in the bots module, and replaced the bot cleanup that read two
databases in one query. The module registers its own statements from its `data/queries/`
directory. `PlayerDump` and `CharacterDatabaseCleaner` still build SQL in place, because
their table names are dynamic. The character PostgreSQL file is a placeholder.

## Transactions and disconnections

Both drivers distinguish these cases. Verify the behavior again on every new driver and
pool before relying on it.

| Observation | Safe action |
| --- | --- |
| The connection failed before a write was sent | Reconnect, restore prepared statements, execute the pending write once. This includes a connection that died while idle and one that a failed keepalive ping closed. |
| A transaction lost its connection before COMMIT was sent | Retry the whole transaction from BEGIN, up to three total attempts. |
| A standalone write or COMMIT may have executed and the response was lost | Log the unknown outcome, reconnect and reconcile persisted state. Never replay blindly. |
| Reconnection fails persistently | Log each attempt. After five attempts three seconds apart, follow the ten-second fatal delay and terminate. |

Test killed connections, interruption between statements, short and prolonged outages.
Check rows after reconnect and use an independent attempt counter where rollback can
hide retries. Keep secrets and bound values out of diagnostic logs. Distinguish SQL
rejections, deadlocks, transport failures and lost acknowledgements. PostgreSQL aborts
a transaction after a statement error. MySQL may leave earlier changes pending.
Always verify rollback from a different session.

The client library reports the same error for a connection that died while idle and for a
reply that was lost. Look at the socket before sending to tell them apart. MySQL once
skipped this and [dropped the first write](reports/018/follow-up/idle-writes.md) after an
idle disconnect.

## Changes of ownership

Trades, mail, auction bids, guild bank moves and the online flag at login must not show
a result before it is saved. They must not wait for it either: every character commit goes
through one queue, and a wait on the world thread stops the whole world behind it.

- Stage the SQL and its guards in a `WorldTransfer`, then hand it to
  `PendingTransfers::Submit` with the players, a completion and, for a guild or an auction,
  the shared resource. `PendingTransfers::Update` runs the completion on the world thread.
- Until then the players' sessions handle no packets, save nothing and do not log out.
  A second change to the same guild or auction waits for the first.
- The completion looks up players, items, guilds and auctions again. They can be gone.
- Save dirty state in a checkpoint ahead of the change. If either commit fails, call
  `RequireTransferReload`, because the items in memory are already marked as saved.
- After that, the gold in memory can be wrong too. Check `TransferBlocked` before you read
  a balance for a change, also in a packet that had to wait.
- Never call `m_future.get()` in game code. `project/tests/test_world_waits.py` checks this.
- Start these changes on the world thread, not on a map thread.

## Traps in the next extraction

- Keep recovery item creation and its loot insert on the same connection.
  The loot query uses LAST_INSERT_ID(). Interleave two independent connections with
  a barrier between insert and attachment, then verify each parent and child.
- Use explicit driver actions for COMMIT and FLUSH TABLES, following auth. Preserve
  transaction boundaries and the connection used for the operation.
- To replace cross-database orphan cleanup, page through candidate bot rows. Look up
  the referenced character IDs in bounded batches. Delete only confirmed orphan keys
  from that page. A failed lookup must abort cleanup. Revalidate against concurrent
  changes or run under a maintenance boundary. Repeated NOT IN deletes against partial
  lists can remove valid rows. Compare exact survivors for empty, full, one-over,
  multiple, duplicate and missing ID sets.
- Review REPLACE, duplicate-key updates, ignored inserts, generated IDs, unsigned
  ranges, timestamp defaults, nulls and collations when translating. Compare the
  persisted effects, including triggers and affected rows. Extend the existing comparison
  tool with synthetic parent-first fixtures and explicit identity resets.

See [benchmark design](BENCHMARKS.md), [operating commands](RUNBOOK.md) and
[lessons](LESSONS.md).
