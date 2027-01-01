# Concurrent MySQL writes

[The original report](report.md) records the failure before this change.
The [paired observations](concurrency.json) retain all 64 runs, including the controls.
Both sets used seed 16, the same starting rows, expected hashes, two database sessions,
two orders, two repetitions and a confirmed InnoDB lock wait.
The test bypasses gameplay. It confirms durable state and worker responses only.

| Action | Original failures | With preconditions |
| --- | --- | --- |
| Repeated mail collection | 4/4 | 0/4 |
| Repeated withdrawal | 4/4 | 0/4 |
| Concurrent bank amounts | 4/4 | 0/4 |
| Ordered bank snapshots | 2/4 | 0/4 |
| Concurrent bids | 4/4 | 0/4 |
| Auction settlement | 0/4 | 0/4 |
| Trade and full snapshot | 2/4 | 0/4 |
| Split and full snapshot | 2/4 | 0/4 |

The original worker could report success even when another transaction had already
removed a row. Absolute bank writes could overwrite another debit. The new locking
reads require one matching row before proceeding. A mismatch rolls back the batch.
Bank changes now apply deltas. The auction test rebuilds a higher bid only after
a confirmed stale rejection and reload. Its ledger models immediate refund collection.

The game handlers check mail, guild and bid preconditions. The synthetic save adapter
also verifies every item in its full snapshot. The game saves a dirty item queue,
so that extra check is specific to the adapter. The game does not automatically
rebuild rejected bids. Verify cache reconciliation and client acknowledgement
before considering this a gameplay guarantee. The tests do not simulate network
failures or a restart in this run.

Reproduce with both test binaries built using the original report instructions.

```sh
project/stack.sh faults characters --concurrency-only --output ../concurrency.json
```
