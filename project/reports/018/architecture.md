# Review of character query ownership and recovery

Scope is Playerbots AzerothCore WotLK 3.3.5a. MySQL remains the default for every pool. The optional PostgreSQL build supports the login pool at this checkpoint. The character engine stays on MySQL until the gameplay and persistence checks pass.

## Draft review

Reviewed core `6b5e51055` and module `25a88a67` before changing the drafts. The original [character checkpoint](report.md), [concurrency schedules](concurrency.md) and [same-machine comparison](same-host/report.md) remain historical evidence for their recorded revisions. They do not measure the changes below.

| Finding | Change | What still needs proof |
| --- | --- | --- |
| Core owned module queries and a module compile flag | Paired core `596c97f20` and module `cd9c553b` move 63 character entries, two login entries and their two dialect overrides. Names, numeric IDs, binding order, flags and SQL were compared before subsequent cleanup edits. | Prepare on both builds and after reconnect. |
| A SQL prefix decided when a lock had to return a row | `REQUIRE_ONE` is part of each statement declaration. Overrides must preserve it. A guard requires a transaction. | Live rejection with a stale owner or count. |
| A failed commit and a lost reply had the same callback | `5a41f52ef` preserves committed, rejected and unknown outcomes. Only committed converts to true. The latest error controls every deadlock retry. | Exercise both drivers under fault conditions. |
| The login callbacks acknowledged queued writes | `ac9cc3b65` waits for the session key and online records, including headless login and reconnect. | The two pools commit independently. A failed second commit can leave the first marker set. Test failed writes, disconnect between commits, restart and relog. |
| Handlers changed spendable state before success | Stage mail and bank balances, daily allowances, bids, refunds and delivery. Reload balances on uncertain results. Inventory moves checkpoint before destructive stack merges. Unconfirmed moves fence gameplay and saves and require a fresh login. Bank items reload from durable slots. | Check live caches, prior saves, script hooks, missing reads, both trade participants and bot teardown. Reconcile every copper, stack and owner after relog and restart. |

## Integration boundaries

A module opts in through `data/queries/register.cmake`. A pool manifest binds names to stable numeric slots. The build embeds shared SQL and optional engine overrides. Startup checks ownership, duplicates, missing entries, flags and parameter counts. Reconnect uses the same catalogue. New slots must be coordinated with the pool's existing reservations. The supported pair must be built together. No other fork or CI matrix is required.

The fork supplies headless sessions, bot callbacks and the world-thread operation queue. Module `8ed5a7b2` resolves bot identities again on that queue. The core does not require those headers to register SQL. Cross-realm transfers and sidecar login use separate upstream paths and have no atomicity guarantee here.

## Release risks

- World-thread waits serialize inventory changes. Measure queue tails, login spikes and the extra full saves before promoting. A checkpoint failure can consume dirty tracking. Preserve earlier measurements separately.
- Rechecking positive orphan keys reduces races. Separate pools cannot guarantee that an external writer will not create a character after the last read. Recreate bots only in isolated startup maintenance with other writers stopped. A partial maintenance pass needs inspection before retry.
- A relog is part of recovery for inventory moves. A failed reload must leave affected bank moves unavailable. Hooks or queued writes outside the transaction can outlive the triggering request. SQL fixtures cannot validate those paths.
- Matching auth queries do not prove successful client login. Keep the drafts together and unmerged until the matched realm run and recovery checks have evidence.
