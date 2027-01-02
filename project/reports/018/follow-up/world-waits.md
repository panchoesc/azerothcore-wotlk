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

In every case nothing was shown before the commit, and the database held the right result afterwards.

## Other checks

| Check | Result |
| --- | --- |
| Unit tests | 6,612 passed, 5,479 skipped by the suite, 1 disabled. Before: 6,608 passed. |
| Project tests | 45 passed |
| Fault and race matrix, `project/character_faults.py` | passes. The unguarded controls fail on purpose. |
| Smoke | 8 passed, 174 skipped by tag |
| Guild and social suites, including trades | 21 passed |
| C++ code style | passes |
| 50 bots, before and after | see [below](#50-bots) |

The short outage case of the fault matrix waited for an error that PR 16 replaced. It now waits for the new message.

## 50 bots

Not run yet.

## Self-review

Claude Opus 5.6, against `.agents/docs/code-review.md` and `self-review-rules.md`.

- A completion runs later, so it looks up its auction, guild, mail and items again.
- A disbanded guild, a player who disconnects and a shutdown in the middle of a transfer are handled. The first has a
  unit test, the second is in the table above.
- Auction expiry skips an auction that is locked by a bid, and takes it in a later round.
- After a failed bid the outcome is read with a blocking query. This is rare and short, and was there before.
- `CMSG_REPAIR_ITEM` moved from the map threads to the world thread. Guild repair has unit tests, and was not tried
  with a client.
- Sending mail and creating or cancelling an auction still report success before the commit. That is older than
  ticket 18 and never made the world wait.
