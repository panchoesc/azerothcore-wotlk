# The world waited for the save queue

Found in a review of ticket 18. Before: core `8fa75b14`, module `99deca8`. After: this change and the module branch of
the same name. MySQL 8.0, Release build, local test realm.

## Problem

Ticket 18 made logins, trades, mail, auction bids and guild bank moves wait for their commit, so that nobody sees a
change that is not saved. The wait was `m_future.get()` on the world thread. Every asynchronous character write goes
through one queue with one worker, so the whole world stood still until everything ahead of the change was saved. The
timing tool did not count these waits, so the measurements showed no database wait.

## Change

- The timing tool records a wait for a queued commit as `DB_WAIT`, reported as `blocked_us`.
- `PendingTransfers` keeps the submitted commits. Each world update publishes the ones that are finished, while no map
  is updating.
- The players involved are locked until then. They stay in the world, but their sessions handle no packets, save nothing
  and do not log out. The guild or auction is locked too, and a second change to it waits for the first.
- Gold and ownership still change only after the commit, and the inventory is still saved ahead of each transfer.
  Both commits are one operation in the queue, so nothing can run between them.
- The world still waits at shutdown, and when an account is deleted.

Four findings of the [ticket 18 review](report.md) are fixed by the same change:

| Finding | Now |
| --- | --- |
| A bid saved the gold but not the inventory. A sold item could come back after a crash. | Both are saved together. |
| A guild-paid repair waited on a map thread, once per item. | One commit for all items, from the world thread. |
| A failed save ahead of a transfer was ignored, and later saves skipped those items. | The player is loaded again. |
| A bot kept the discount of a trade that failed (module). | The discount counts only after the save. |

## Queue held for 10 s

`project/stack.sh waits` locks the `characters` table from another connection, so that the next write stops the queue.
A probe asks the world for the time every 50 ms. Its longest silence is the longest standstill.

| Action | Standstill before | Standstill now | Finished after the release, now |
| --- | ---: | ---: | ---: |
| Login, queue already stuck | 67 ms | 61 ms | 27 ms |
| Login, online flag is the stuck write | 10.0 s | 62 ms | 15 ms |
| Trade | 10.0 s | 54 ms | 11 ms |
| Take gold from mail | 10.0 s | 71 ms | 6 ms |
| Take an item from mail | 10.0 s | 58 ms | 8 ms |
| Auction bid | 10.0 s | 61 ms | 14 ms |
| Guild bank deposit | 10.0 s | 64 ms | 12 ms |
| Guild bank item move | 10.0 s | 56 ms | 13 ms |
| Trade, then a player disconnects | 11.0 s | 59 ms | 8 ms |

In every case the result was reported only after the commit, and the database held the right result afterwards.
In a trade, the item and gold fields of the two players change in memory first, as before, so their clients can show
them while the commit waits. Both players are locked until then, and a refused trade logs them out to reload.

## Other checks

| Check | Result |
| --- | --- |
| Unit tests | 6,612 passed, 5,479 skipped by the suite, 1 disabled. Before: 6,608 passed. |
| Project tests | 45 passed |
| Fault and race matrix, `project/character_faults.py` | passes. The unguarded controls fail on purpose. |
| Smoke | 8 passed, 174 skipped by tag |
| Guild and social suites, including trades | 21 passed |
| C++ code style | passes |
| 50 bots, three pairs | [one limit broken, not repeated](#50-bots) |

The short outage case of the fault matrix waited for an error that PR 16 replaced. It now waits for the new message.

## 50 bots

Three pairs on one machine, all from the same snapshot, 15 minutes each from the start of the server. Order: after,
before; before, after; after, before. Times are world updates in ms. All 50 bots stayed online in every run.

| Run | Build | Mean | p95 | p99 | Updates over 100 ms | Login phase p95 | Longest queue delay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | after | 9.4 | 33.7 | 45.0 | 2 | 24.1 | 2.1 s |
| 2 | before | 7.1 | 25.7 | 33.3 | 0 | 32.3 | 2.5 s |
| 3 | before | 7.4 | 27.3 | 34.4 | 0 | 20.2 | 1.9 s |
| 4 | after | 7.1 | 25.1 | 31.5 | 0 | 21.8 | 1.5 s |
| 5 | after | 6.2 | 22.1 | 30.1 | 1 | 37.1 | 1.0 s |
| 6 | before | 8.1 | 29.9 | 39.6 | 0 | 21.9 | 1.3 s |

The login phase is the first minute. The other columns cover the rest, except the queue delay, which covers the run.

- **The limit was broken once.** In the first pair p95 was 31% higher after the change, over the limit of 20% and 1 ms.
  The same pair in the other order did not repeat it, and neither did the third. In both, the new version was faster.
- The login phase broke the limit in the third pair, and was slower before the change in the first.
- The bots walk and fight differently in every run, which moves these numbers more than the change does. The cause of
  the slow first run was not looked for further.
- The world never waited for a queued commit after the change. Before it, the tool did not record such waits.
- The first two runs after the change used core `9befcd95`, the last one `c5b2cb98`, both with module `70e56d9`.

## Why the queue was 17 s long

There is one worker for asynchronous character writes, and MySQL flushes the disk for every commit. When many
characters are saved at the same time, every save waits for all the ones ahead of it. In these runs the longest delay
came about 45 s after the start, when all bots were saved together: 110 to 320 operations were waiting, a commit took
10 to 15 ms, and the last one waited 1 to 2.5 s.

Ticket 18 measured 18.9 s on another machine with a queue of 201, which works out at about 90 ms per commit there. So
the delay is the length of the burst times the cost of one commit. It is not caused by a slow query, and ticket 18
found it on the version before it too. The runs save every minute, where the default is 15, which makes bursts more
frequent.

Players no longer notice this as a freeze, but their trade still waits for the queue. Spreading the saves of a burst, or
more than one worker with a fixed worker per character, would shorten it. Neither is part of this change.

## Self-review

Claude Opus 5.6, against `.agents/docs/code-review.md` and `self-review-rules.md`.

- A completion runs later, so it looks up its auction, guild, mail and items again.
- The automatic reviewer found that a guild bank was not reloaded if its move failed after the player had been removed
  from the guild. Fixed. It has no test of its own.
- It also found that after a refused trade, a guild deposit that was waiting for the bank could still spend the gold of
  that trade, which the partner kept too. The waiting packet is now dropped, and no transfer starts from a balance that
  has to be reloaded. A unit test covers it.
- Members who opened a guild bank tab during a move that failed are sent its restored slots. This has no test.
- A disbanded guild, a player who disconnects and a shutdown in the middle of a transfer are handled. The first has a
  unit test, the second is in the table above.
- Auction expiry skips an auction that is locked by a bid, and takes it in a later round.
- After a failed bid the outcome is read with a blocking query. This is rare and short, and was there before.
- `CMSG_REPAIR_ITEM` moved from the map threads to the world thread. Guild repair has unit tests, and was not tried
  with a client.
- Sending mail and creating or cancelling an auction still report success before the commit. That is older than
  ticket 18 and never made the world wait.
