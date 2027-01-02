# Measuring performance and detecting asset loss

Use the [original MySQL reference](reports/016/report.md) and the
[prepared extraction](reports/017/report.md) as separate checkpoints, followed by the
[inline extraction](reports/018/report.md). Preserve all three.
The [runbook](RUNBOOK.md) lists commands. A diagnostic run cannot replace a missing
measurement in a release comparison.

## Choose the experiment

| Question | Design |
| --- | --- |
| Does timing itself change the server? | Same binaries, data and independent world timer. Compare database timing off and on in both orders. |
| Did a refactor change the database workload? | Replay fixed actions against the two original MySQL trials, one comparison per trial. |
| Did changing engines cause the difference? | On one final build compare A all MySQL, B only auth on PostgreSQL, C auth and characters on PostgreSQL. B vs A isolates auth, C vs B isolates characters, C vs A shows the combined result. |
| Did anything disappear or duplicate? | Predict the result first, exercise success and failure, then reload and reconcile through a fresh connection. |

Keep world and playerbots on MySQL. The third configuration is a future target.
For final engine trials use the planned repeated 30-minute 50-bot runs. Keep migration
tests, deliberate failures and free play separate. A 20-bot smoke or soak run answers
a different question.

## Reproducible timing

Record both Git revisions, binary and dump hashes, build type, host resources,
database versions, durability, pool sizes, seed, row counts, warm-up, run order, time
windows, action counts, concurrency and offered load. Use isolated schemas and the same
logical starting state. Confirm clean stops. Keep builds and unrelated tests out of
the window. Measure startup and time to population separately. Warm OS caches do not
constitute a cold disk test.

The matched calibration restored auth, character and bot schemas and reused the local
world data. Its order was off, memory, buffered, direct, direct, buffered, memory, off.
Each trial reached 50 bots, warmed up for 30 seconds and measured 900 seconds. Require
91 population observations ten seconds apart including both endpoints. Flag missing
samples, gaps and population drops. Eight windows yield two measured hours plus setup.
All 728 observations held 50 bots. The 741,502 individual updates are observations
within eight runs, not independent experimental replications.

| Mode | Equal-weight mean update | Difference from off | Forward / reverse |
| --- | ---: | ---: | ---: |
| Off | 8.942 ms | baseline | — |
| Memory | 10.648 ms | +19.07% | +19.67% / +18.44% |
| Buffered | 9.472 ms | +5.92% | +9.27% / +2.43% |
| Direct | 8.871 ms | −0.80% | −1.67% / +0.11% |

Calculate change as 100 × (mean of enabled trial means / mean of control trial means − 1).
Keep the absolute change within 5%. Direct passed. The full diagnostic command returned
1 because two modes failed. Preserve that exit status. The earlier independent starts
showed +12.266%. Matching the inputs reduced one source of variation. The results do
not identify the cause or establish a speedup.

## What to record

- Per phase, pool and action, report count, mean, p50, p95, p99 and maximum from raw
  observations or mergeable histograms. Do not average percentiles. Include zeros,
  sparse events, update counts over 50 / 100 / 500 ms, errors, timeouts and retries.
- Separate queue delay, depth, acquisition, driver, transaction, synchronous wait,
  end-to-end completion and group drain. A transaction can be one driver call containing
  many statements. Count calls and rows per action, completed operations per second,
  lock waits, deadlocks, CPU and peak RSS with their scope.
- Time a wait for a queued commit as a wait of the thread that blocks. `DB_WAIT` records
  these. Before it existed, a world update could stand still behind the characters queue
  while the recorded database wait was zero.
- For updates over 500 ms list duration, per-pool wait, slowest named statements and
  nearby bot population, login, save and map activity. Charge synchronous work to the
  world thread only while it blocks. Concurrent worker time can overlap.
- Replay the same new character, two trading partners and a heavily populated character.
  Include full bags and bank, stacks, mail, auctions, guild, pets, quests, spells and
  cooldowns. Check login, lookup, load, dirty and full save, logout and relogin.
  The reference uses ten warm-up loads per worker, one outstanding action per client,
  one or four clients, and a barrier between groups. Collect at least 1,000 observations
  per gated latency distribution. Show infrequent actions individually.

## Decide before looking at results

| Measure | Flag |
| --- | --- |
| p95 or p99 for world update, blocking wait, load or save | Increase over 20% **and** at least 1 ms |
| Completed operations/s for the same workload | Drop over 10% |
| Final engine comparison mean world update | Increase over 25% |
| Required measurement missing or work pending 60 seconds after submissions stop | Fail |
| Unexpected character, ownership, item quantity or copper change | Fail immediately |

For a performance flag, repeat in reverse order. For a historical comparison use both
original runs. A repeated breach fails. Keep both results and describe single flags.
Compare like workloads separately. The scripted comparison covers action latencies
and throughput. Inspect world, queue and synchronous driver measurements separately.
Never replace an unfavorable reference.

Verify the alarm with a separate scratch trigger adding 10 ms per dirty save. Original
p95 values 1.950 / 1.482 ms became 13.590 / 13.441 ms. Both pairs flagged latency
and throughput. Verify timing attribution with a known blocking query and a separately
queued worker. Check percentile boundaries with known samples.

## Integrity is independent of performance

Predict debits, credits, sources, sinks and item movements outside the tested database
before executing SQL. Compare every action, rejection and forced rollback after reload.
Drain saves and repeat after restart for persistence tests. Track acknowledged work
around disconnects and crashes. Two engines can make the same mistake.

1. Reconcile character IDs, account mappings, level, XP, quests, spells, cooldowns,
   pets, guild membership, soft deletion and restoration. Preserve unrelated rows.
2. Require one legal location per item instance across equipment, bags, bank, mail,
   auction and guild bank. Verify ownership, container, slot, stack bounds and total
   quantity by item type. Explain each new or removed GUID, split, merge or consumption.
3. Balance integer copper per character, guild, mail and escrow. Count fees, postage,
   deposits, refunds and loot once. Unpaid COD is a price. Exercise zero, insufficient
   funds, cap and overflow. Matching global totals can hide wrong owners.
4. Exercise mail and COD, partial and repeated collection, returns and expiry, bids,
   refunds and settlement, guild transfers, trades, full bags, inventory swaps, saves,
   deletion and restore. Expand race tests with independent sessions and barriers.
   Record which cases use gameplay code, driver transactions or copied SQL.

The current driver baseline covers 14 representative actions twice with forced
rejections and aborts. Four characters, 4,580 stackable units and 11 bags reconciled.
425,233 copper became 425,143 after 30 postage and 60 auction costs. Removing a placement,
deleting an instance and adding one copper all triggered the checker. Broader gameplay,
crash and race scenarios remain separate work. Preserve the seed, trace and first
differing rows privately if any loss is unresolved.
