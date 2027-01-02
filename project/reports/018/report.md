# MySQL character extraction checkpoint

**Blocked.** Two database sessions can commit inconsistent balances or restore a stale stack.
The tests deliberately submit competing snapshots to the driver. They establish a persistence
risk under these schedules. They do not establish that a player can trigger the same schedules.
Keep the next port on hold until that distinction is resolved and the remaining checks pass.

## Reproduce

Use the core revision containing this report and the plan checker. The replay itself
used core `0ff6c5391f8a4f948ce6ce369c081b69885afc9d` and
[module `25a88a67`](https://github.com/panchoesc/mod-playerbots/commit/25a88a672d8170298ab74b6e9dbb1e5e70f1b30f).
Keep the [original measurements](../016/report.md) and the local MySQL 8 schema available.
Use the [stack setup](../../STACK.md) and its existing Release build with the module enabled.
The fault adapter requires Linux and a linker with `--wrap`. Use a local development instance
with no realm running during timing. Run the comparison and fault commands independently. Both returned 1.
The comparison flags timing regressions and the fault command flags unsafe or unconfirmed outcomes.

```sh
source ../ac/session.sh
out=project/reports/018/replay
mkdir -p "$out"
cmake --build "$AC/build" -j "$(nproc)" --target character_workload character_faults
python3 -B project/tests/character_queries.py
python3 -B -m unittest discover project/tests
python3 -B project/tests/recovery_items.py
python3 -B project/tests/character_plans.py > "$out/plans.json"
project/stack.sh compare auth
project/stack.sh integrity characters --output "$out/integrity.json"
project/stack.sh benchmark characters --output "$out/workload.json"
python3 -B project/tests/compare_characters.py "$out"
project/stack.sh faults characters --output "$out/faults.json"
```

## Concurrency and durable state

[Results and trace](faults.json) use seed 16. Rebuild each starting state by replaying
[the ledger](../../character_ledger.py) up to the named action.
[The test](../../character_faults.py) constructs the two batches independently of database results.
One session holds an InnoDB row lock. The test confirms a waiting second session before release.
Both orders run twice. The file records the first differing rows per table, attempts,
completion counts and state hashes. Of 32 runs, 14 differed in durable state and
eight more had two completions where the test required one. A worker completion means the driver reported success.
It is not a client acknowledgement.

| Schedule | Required result | Observed |
| --- | --- | --- |
| Two 400 copper withdrawals from 25,400, both using the same snapshot | 24,600 left | 25,000 left, both characters credited |
| Same withdrawals, balances calculated in order | 24,600 left | Correct in order. Reversing the writes leaves 25,000 |
| Two stale bids | Highest bid holds escrow, losing bid refunded or rejected | Both debits persist, last writer sets the bid |
| Save from before a trade | Preserve the trade | Writing the save last undoes part of the transfer |
| Save from before a split | Source stack stays at six | Saving last restores ten while the split remains |
| Repeated mail take or bank withdrawal | One completion | Final rows match, two successful worker returns |
| Repeated auction settlement | One completion | One success, one rejection, correct rows |

`Guild::_ModifyBankMoney` and `Player::SaveGoldToDB` bind absolute values. The ordered
control uses these two writes and omits log and limit updates. The auction probe omits
the game handler's outbid mail. The default test realm has one asynchronous character
worker. These two-session probes bypass its scheduling, gameplay validation and cache
updates. Check the real order across synchronous writes, queued saves and relog before
changing those handlers. Do not infer gameplay duplication from a second successful
SQL batch alone. Serializing already stale batches cannot repair their arguments.

## Failures and recovery

The real MySQL client and server run under a test-only adapter with a private socket,
a temporary data directory and schema only. Bind and dispatch use the core worker.
For the lost reply the adapter discards a successful client return before the driver
can observe it. For the other ambiguous outcome it severs the socket before sending.
These are controlled boundary injections, not packet captures.

- [Before the fix](before-recovery-fix.json), losing the response to a standalone
  recovery insert produced two rows. After removing blind replay, one attempt
  leaves zero or one row. Both outcomes log uncertainty. The standalone API is void.
  This affects the shared MySQL driver, including pools outside characters.
- A precommit disconnect restarts from BEGIN and commits once in two attempts.
  Repeated loss ends after three attempts with no durable effect. Both ambiguous
  COMMIT outcomes return failure after one attempt, log uncertainty and leave
  the expected zero or one effect. The deadlock victim took two attempts, the peer one.
  Each effect was present once.
- Killing the adapter before commit left no partial writes. Killing it after
  acknowledgement preserved the change across database restart. Short outage
  recovery took two attempts. The long outage ended the adapter with SIGABRT
  after five reconnect failures. No partial state survived. This is a fatal
  availability failure, even though the durable state matched.
- The original 14 and [additional 21 actions](../../character_scenarios.py)
  each ran with a duplicate key after the first write, at the midpoint and
  immediately before commit, then without injection. All 105 failures rolled
  back and all 35 successes matched on reload. Positions coincide in short
  batches. Each sequence was checked again after restarting MySQL.
  Six deliberately corrupted states were detected.
- Both bot tables matched the original survivor rule for 0, 256, 257 and 777
  distinct owners, including missing owners and repeated rows. This uses the
  extracted SQL and synthetic tables. It does not exercise the bot factory.

## Other checks

The source audit reported 178 additional statements, no active inline calls or transaction
literals outside the two deferred character tools and 490/490 unchanged names, SQL bytes,
flags and parameter counts. The generated catalogue matched, longest literal 1,077 bytes.
All 43 Python tests, the concurrent recovery-item check, core C++ and SQL style checks,
module C++ style checks and 132/132 auth comparisons passed.

## Replay against the original reference

Both [integrity trials](integrity.json) matched the original 14 actions, calls, balances,
quantities, rejected operations, rollbacks, first and last rows and corruption detections.
Both [scripted trials](workload.json) completed 20,020 operations each with identical
final hashes, per-action query counts and rows read. The four workers used one synchronous
and one asynchronous connection each, ten warm-up loads and one outstanding operation
per worker. MySQL 8.0.46, direct collection and both durability settings matched.
Compiler jobs were suspended, fault tests had finished and the realm was offline.

**Timing failed in both pairs.** The [comparison](comparison.md) and [queues](queues.md)
show original → candidate. In each of eight measured phases the p95 and p99 increase
exceeded 20% and at least 1 ms, and throughput fell more than 10%. Burst full save
throughput fell from 65.78 and 70.02 to 11.06 and 10.86 operations per second.
InnoDB reported 1,198 and 1,144 lock waits totalling 42,208 and 37,460 ms, zero deadlocks
and no retries. Maximum queue depth was one. The slowest group drained in 1.029477 s.
Synchronous lookup bypasses the async queue.

The candidate ran on a Xeon Platinum 8573C, the reference on an EPYC 9V74.
Both had a four CPU quota and 16 GiB limit. Child CPU rose from 38.315 to 177.606 s
across both runs. Even unchanged single-row lookups slowed down.
[EXPLAIN](plans.json) matched in all 59 comparisons on the same newly seeded schema,
one representative binding per distinct load, lookup or save statement per character.
This compares the original and current SQL today. Historical optimizer plans were
unavailable. Hardware and runtime differences prevent attributing the slowdown
to the patch. Keep the original thresholds and repeat both builds on one host.

## Still needed

- Trace the game handlers and queue ordering for each failed schedule. Check a client
  acknowledgement and a true world process crash, outage, restart and relog.
- Complete client-side cancellation, disconnect on acceptance, full bags, equipment,
  invalid slots and containers, insufficient funds, caps and overflow coverage.
  Driver rejections and synthetic rollback injections cover only part of this matrix.
- Finish the server and C++ unit build, run the unit and smoke suites, test bot
  deletion and recreation with unrelated data, and compare matched 50-bot runs,
  errors, world update and synchronous wait tails. No matching original realm snapshot
  was available here. A fresh run cannot establish that comparison.
- Do not start the next engine port on this evidence. Resolve the safety failures
  and verify the outstanding measurements first.

## Build status at publication

The Release build reused the existing object directory and compiler cache. Changed
C++ translation units either built or passed Clang syntax checks using the compilation
database. The world entry point initially rejected a stale precompiled header. It
passed with the same header included as source instead. The server build was still
running at publication. A startup of the previously cached binaries is excluded
from the candidate results.
