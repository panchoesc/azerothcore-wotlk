# Run a local bot realm

Use a disposable Linux workspace with the core and mod-playerbots checked out side by side. The environment supplies
the compiler, MySQL 8 with local socket access for root, Python 3.10+, ccache and the other build dependencies.
Run from the core checkout. The default working directory for builds, client data, logs and local configuration is
`../ac`. The wrapper sources its `session.sh` when present. Set `AC` or `WOW_BOTS` to override those directories.

```bash
project/stack.sh setup
project/stack.sh build
(cd ../ac/build/src/test && ./unit_tests --gtest_brief=1)
project/stack.sh start          # default 20
project/stack.sh status
project/stack.sh stop
project/stack.sh start 50
project/stack.sh stop
project/stack.sh report
```

- Setup checks the module link, starts the local database service if needed, adds the four schemas and local
  grants and checks the client data. Startup runs the core's normal database updates. Stop leaves MySQL running.
- Set `WorldServerPort` in `$AC/dist/etc/worldserver.conf` if the default port is occupied. The first start creates
  missing configs from the distribution files and leaves existing ones alone. Both game servers bind to loopback.
  The runner updates realm 1 to the local address and port. Use that port as `WOW_WORLD_PORT` for the status page.
- Start waits for both listeners and the requested online count. Repeating it with the same count is safe.
  Stop before changing the count. Use `start 0` for the existing smoke suite on a disposable database.
  Warden and the interactive console are disabled for these runs. Never expose these services publicly.
- Live state and logs are under `$AC/stack/live`. On the next start they move to a separate run directory.
  Stop checks process identity before SIGTERM, waits up to 120 seconds and checks both shutdown markers.
- Reports default to `$AC/stack/report`. Use `project/stack.sh report --output PATH` for a different location.
  The command writes all recorded runs, including the current run. Inspect log examples before publishing.
  The committed [first run](reports/001/report.md) includes test results and context from the operator.

## Reading the measurements

Level, zone, XP and death counters come from saved random characters. Saves can lag by a minute. Only characters
present at both ends contribute to deltas. States overlap and come from periodic bot summaries. Quest completions
use the last cumulative RPG summary. Turn-ins count logged rewards and can include later events.

Worldserver CPU is process time divided by elapsed time through the last sample. Peak RSS comes from Linux VmHWM.
Update timings summarize the core's logged rolling windows. Their mean averages the reported means and their
maximum is the largest logged maximum. They do not cover every tick. Setup and build measure the change in free
filesystem bytes during each command, including concurrent writes. See `run.json` for missing values and reasons.

## Starting a prepared Cloud machine

A saved environment can supply a checkout, binaries and data. Every new machine needs fresh processes.
Keep the installation recipe separate from the Start skill. Include the merged runner and `project/status/`
in the prepared checkout. In a setup session, configure the local world port, grant the status reader access
once as described in [status/README.md](status/README.md), and save the ready configuration. Keep the game
and database listeners on loopback. Configure only port 8090 for HTTP preview.

For a machine intended to run the realm, have the Start skill perform these checks, in order, once per session.

1. Source `/workspace/ac/session.sh` and check the binaries, data, configs, module link, MySQL system schema
   and PostgreSQL `PG_VERSION`. If a database directory is incomplete, stop and investigate before running
   initialization tools. Use a single startup lock to serialize concurrent starts.
2. Use `bash "$WOW_ENV/start.sh"` for an existing installation. Verify both databases answer SQL.
   Use the database tools to check readiness. A saved socket or PID file alone proves nothing.
3. Check for unmanaged listeners before starting the game. For an existing managed run use
   `project/stack.sh status`. Otherwise run `project/stack.sh start 20`. Verify the requested count,
   the initialization line in Playerbots.log and both local ports. Investigate any unexpected process
   before attempting recovery. Keep the failed run directory and logs.
4. Export the values below, using the configured world port. If port 8090 is free, run
   `project/status/status.py start`. Reuse a healthy page. Check both `/` and `/api/status` on this machine.
   Require an up server, no database error and the expected bot count. Get the preview URL for this instance.

```bash
export WOW_WORLD_PORT=$(awk '$1 == "WorldServerPort" {print $3}' "$AC/dist/etc/worldserver.conf")
export WOW_STATUS_HOST=0.0.0.0 WOW_STATUS_PORT=8090
export WOW_DATA_DIR="$AC/data" WOW_LOGS_DIR="$AC/stack/live"
export WOW_PLAYERBOTS_CONF="$AC/stack/live/status-playerbots.conf"
```

The last three paths let the page read the run when Linux restricts access to another process's environment.
A failed readiness check should leave a timestamped error in the startup log and return failure. Check the
same sequence again after a wake. Do not delete PID files, socket files or databases to force a restart.

### Local PostgreSQL auth

Use the project environment with its peer-authenticated cluster under `$AC/pg`,
socket under `$AC/run`, libpq headers and ICU-enabled PostgreSQL. Enable once
with `cmake -S . -B "$AC/build" -DWITH_POSTGRES=ON -DPostgreSQL_ROOT="$AC/root/usr"`
(adjust the package prefix if needed), then build the servers. OFF is the default.
Run `project/stack.sh postgres create` to install wow_pg_auth.wow_auth.
Use `postgres reset` only on an idle test database. It archives the previous
schema in the same database and installs the snapshot in one transaction.
No accounts are imported. To use it in both servers set LoginDatabase.Engine
to "postgres" and LoginDatabaseInfo to the expanded value of
`$AC/run;5432;$(id -un);;wow_pg_auth`. Other pools stay on mysql.

Run `project/stack.sh postgres check` to detect missing or changed upstream
updates. Assess each change, port it to schema.sql or seed.sql, and update the
manifest with sha256sum in C locale filename order. The server skips automatic
MySQL updates on this pool. Existing clusters need a separate reset or migration.
Use `python3 project/tests/postgres_auth.py` for SQL checks on a fresh schema.
On an idle disposable cluster, build target postgres_check and run
`python3 project/tests/postgres_restart.py` for the driver and restart test.
This restarts the entire project PostgreSQL cluster.

### Compare named queries

Run `project/stack.sh compare auth` with the local project databases initialized
and their clients on PATH. No server build is required. The command creates
uniquely named scratch databases on the project sockets, applies the current
schema and MySQL updates, loads identical fixtures, then drops only the scratch
databases it created. A missing case, error or difference fails the command.
Redirect stdout to save the list and stderr for row differences.

To add a database, register a fixture module like project/compare/auth.py in
project/compare/run.py. Define parent-first rows, identity restarts and parameter
sets keyed by statement name. Keep tabs, newlines, CLI markers, literal boolean
letters and hex-looking text out of string fixtures. The runner normalizes CLI
representations of binary, boolean and UTC timestamps. Only results without
ORDER BY are sorted. A second execution in one case sees the first one's writes.

### Run the split realm

Set WorldServerPort to 18085 and use RealmServerPort 3724. Start from the
prepared setup above. Stop an existing managed run first. The default
`project/stack.sh start 20` uses the original MySQL profile.

```bash
project/stack.sh start 50 --auth postgres --benchmark --console
project/stack.sh sample
project/stack.sh stop
project/stack.sh report
project/stack.sh start 50 --benchmark --console
project/stack.sh sample
project/stack.sh stop
project/stack.sh report
```

Each sample command holds the stack lock for 15 minutes and verifies both
ports and the number online every ten seconds. Run stop even if sample fails.
Use the last two entries in the report. The optional benchmark flag collects
microseconds in each auth driver call and times entire transactions as one
operation. This excludes waiting in the worker queue. The report separates
startup and synchronous world calls. Negative IDs denote raw calls (-1) and
transactions (-2). Positive and zero IDs follow LoginDatabase.h and AuthQueries.h.

PostgreSQL uses wow_pg_auth with dedicated MySQL wow_pg_characters and
wow_pg_playerbots. Benchmark MySQL uses wow_pair_auth, wow_pair_characters
and wow_pair_playerbots. Both use the same MySQL world. Profiles persist
across restarts. Only the first start on a new setup begins empty. Preserve
account IDs across all three databases. Resetting auth alone while keeping
characters can attach them to the wrong accounts.

For a client check, use `project/stack.sh start 0 --auth postgres --console`
and run `project/login/test.sh`. The console flag enables a private FIFO in
the live directory. Use only for local tests. The probe creates a disposable
account through that console, checks a real character list via AzerothGhost,
checks exact refusals for a wrong password and temporary ban, unbans and
logs in again. After stop and restart with the same options, pass the printed
CHECK account name to the script to check persistence. Stop the test realm
and start the original profile when finished.

### PostgreSQL connection faults

Build the `postgres_check` target with PostgreSQL enabled, then run
`python3 -B project/tests/postgres_outages.py` from the project environment.
The test creates its own temporary cluster under `$AC`, with a private Unix
socket and no TCP listener. It deliberately stops that cluster and checks
the probe process terminates after five failed connection attempts, three
seconds apart, followed by the same ten-second fatal delay as MySQL.

An unsent write runs on the restored connection. A transaction interrupted
before COMMIT starts over from BEGIN, up to three attempts in total. A lost
reply to a standalone write or COMMIT leaves an unknown outcome. The driver
logs it without replay. Check persisted state before retrying manually.
The test checks rows and uses a sequence to count attempts across rollbacks.

### Character database measurements

Use the existing Release build and local MySQL installation. Build the explicit test targets
`timing_check` and `character_workload` alongside the servers. No additional service is needed.

For a free-play trial stop the previous project realm and use the following commands. Keep port 18085
in the world configuration. No builds, probes or other tests should overlap the sample.

```bash
project/stack.sh start 50 --fresh --benchmark --console
sleep 30
project/stack.sh sample
project/stack.sh stop
```

The `--fresh` option allocates a new set of account, character and bot schemas. It leaves the populated
world schema in place. A plain start still selects the original realm. Record each run directory under
`$AC/stack` before starting another one. Each start archives the previous live directory as
`run-<started>`, using the timestamp from run.json. Run four trials in order. Add `--control` on
the middle two to turn off database tracing while retaining the same world update counter.

```bash
python3 -B project/db_timing.py "$timed1" "$control1" "$control2" "$timed2" --output trials.json
```

The trial report uses the first 900 seconds from the initial population sample. It rejects gaps over
11 seconds and missing population samples. The two orders have equal weight in the mean overhead calculation.
The general `project/stack.sh report` also includes warm-up and the end sample. Timings are microseconds.
A wait comprises connection acquisition and the synchronous call on the thread currently inside
`World::Update`. A transaction is a single driver call. Overlapping workers, time waiting for map jobs,
and startup work are excluded from that sum. Queue depth is sampled just before enqueue and includes
the submitting task. Prepared ids resolve against the headers for the measured revision. Raw statements
share the label `adhoc`. Nearby log activity counts mentions within two seconds of the slow update.

After the live trials run the instrument calibration and scripted database workloads separately.

```bash
python3 -B project/tests/timing_check.py
project/stack.sh integrity characters --output integrity.json
project/stack.sh benchmark characters --output workload.json
```

The calibration issues delay queries on the disposable MySQL benchmark schema `wow_pair_characters`
with a single worker. The other probes copy **only the schema** from the local character database to
a unique scratch database per run. Each connection worker uses the server's own prepared statements,
query holders and asynchronous transaction completion. Four synthetic characters represent a new player,
two trading partners and a developed character. Save and load here mean database batches. The scripts
supply the action order and expected balances without simulating the network protocol or game decisions.

The benchmark uses closed-loop traffic. Each client has one outstanding action, with a barrier between
bursts. Each worker warms up with ten loads. Worker latency covers submission to completion inside the
adapter, end-to-end latency includes transport to the adapter, and burst drain includes thread scheduling.
Counts of lock waits and deadlocks are changes in server-wide MySQL counters. Run on an otherwise idle
project server. All fixtures and balances are synthetic. Keep raw logs private.

### Investigate timing overhead

Run from the core checkout with the current authserver and worldserver binaries.
List archived, cleanly stopped MySQL benchmark realms, then choose a 50-bot source.
Use the same source for every comparison. The shell below selects the latest eligible
50-bot archive at the time you run it.

```bash
project/stack.sh investigate --help
project/stack.sh investigate sources
source_id=$(project/stack.sh investigate sources | awk '$2 == 50 {id=$1} END {print id}')
project/stack.sh investigate run --source "$source_id" --seconds 10 --warmup 2
```

For a full run, allow about 2 hours plus startup and restore time. The command stops the
default realm while it holds the stack lock. It restores the default 20-bot realm on exit.
Each mode runs once in forward order and once in reverse. To narrow the investigation,
choose two or three modes instead. Run these commands separately.

```bash
project/stack.sh investigate run --source "$source_id"
project/stack.sh investigate run --source "$source_id" --modes off memory
project/stack.sh investigate run --source "$source_id" --modes off buffered direct
```

| Mode | What remains in the database path |
| --- | --- |
| off | Independent world update timer only |
| memory | Queue tracking and timing with thread-local totals emitted on thread exit |
| buffered | Detailed event formatting and 16 KiB thread-local output buffers |
| direct | Original direct trace writes per event |

Compare memory with off to investigate timing and queue bookkeeping. Compare buffered
with memory for the cost of detailed events, and direct with buffered for the cost of
frequent writes. The memory collector reports lifetime event totals, without per-statement
attribution. Buffered traces may arrive out of order. Attribution uses event timestamps
and world update ids. Only use completed runs.

Each trial restores a temporary dump of auth, characters and playerbots into **new**
local schemas. The command verifies the restored dumps before launching, including row
values, keys and defaults. It ignores the redundant character set implied by an explicit
column collation. It checks the executable hashes before each trial. The world database
is shared. MySQL trial schemas and archived logs remain local for inspection. Allow disk
space for one additional copy per trial. Never publish the dumps or raw logs.

Use the printed results folder to compare again without restarting anything. Each trial
JSON identifies the corresponding archive. To inspect individual minutes, activity,
slow updates, per-pool waits and the most expensive statements, use the archive directory.

```bash
project/stack.sh investigate progress    # latest matrix, also works while running
project/stack.sh investigate report      # latest complete results or error if incomplete
results=$(project/stack.sh investigate progress | sed -n '1p')
project/stack.sh investigate report "$results"
archive=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["archive"])' "$results/trial-00.json")
project/stack.sh investigate inspect "${AC:-../ac}/stack/$archive"
```

A complete 50-bot matrix with 900 seconds per trial exits with status 1 when a mode's
mean differs from off by more than 5% in either direction. Inspect both paired differences.
Shorter runs are diagnostics only. Population gaps, mismatched snapshots or missing
measurements are errors. Results are saved after each clean stop. Gameplay still uses
per-thread random seeds and elapsed wall time. Matching initial state does not guarantee
the same route, combat or map activity. Check those differences before attributing cost.

To verify the save regression alarm, stop the realm, leave the project MySQL instance running,
and use the two completed trials from the benchmark command above.

```bash
python3 -B project/save_regression.py workload.json delayed.json
```

The probe repeats the individual prefix through dirty saves in two new disposable schemas.
A temporary trigger adds 10 ms to each character update. The probe requires a latency flag in
both comparisons and rejects mismatched fixtures, final balances or sample counts. Each comparison
flags p95 or p99 growth over 20% and at least 1 ms, or throughput loss over 10%. The normal
benchmark never installs the trigger. Keep the delayed measurements separate from the baseline.
