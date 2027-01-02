# Database migration runbook

Run from the core checkout in an activated project shell. See [STACK.md](STACK.md)
for installation, database profiles, status-page variables and archived runs.
Commands below are separate procedures. Do not paste them as one unattended job.

## Preflight

```bash
git status -sb
git rev-parse HEAD
git -C modules/mod-playerbots status -sb
git -C modules/mod-playerbots rev-parse HEAD
test -n "$AC" && test -f "$AC/build/CMakeCache.txt"
df -h "$AC"
ccache -s
project/stack.sh status
```

Confirm the current project instance, active workload, server configuration,
project data paths, listeners and database sockets before changing anything.
Use only local project databases. Never stop an unknown listener. An absent realm
can be normal after a machine restart. A missing schema or partial data directory
needs investigation before initialization. A socket or PID file alone does not prove health.

## Incremental builds

Reuse the existing build folder, compiler, build type, flags and warm cache. Check
the configured source directory. Avoid a clean build. Rerun CMake only for added
sources, generated inputs or build changes that require it. Build the smallest target
that proves the change. Select the following commands as needed.

```bash
jobs=$(nproc) && test "$jobs" -gt 0 || exit 1
ccache -s
time cmake --build "$AC/build" --target database -j"$jobs"
time cmake --build "$AC/build" --target unit_tests -j"$jobs"
time cmake --build "$AC/build" --target character_workload timing_check -j"$jobs"
ccache -s
```

Use authserver for auth changes. Build worldserver when a server check needs it.
Build postgres_check only when PostgreSQL is enabled. Compile a few affected files
before a broad rebuild. Check for changed paths, flags and precompiled headers if
cache misses exceed expectations. Record build duration and cause. During long builds,
review the diff or prepare unrelated tests. Do not edit compiling sources.

## Fast checks and integration tests

```bash
git diff --check
python3 -B project/tests/character_queries.py
python3 -B -m unittest discover project/tests
(cd "$AC/build/src/test" && ./unit_tests --gtest_filter='AuthQueries.*:CharacterQueries.*')
(cd "$AC/build/src/test" && ./unit_tests --gtest_brief=1)
python3 apps/codestyle/codestyle-cpp.py
python3 apps/codestyle/codestyle-sql.py
```

The extraction verifier needs the historical source commit and generated catalogue.
Use the pinned extraction revision for the original comparison. Once more statements
are added, verify the original subset separately and validate every new registration.

For auth comparison, initialize the project databases and use
`project/stack.sh compare auth`. Capture both stdout and stderr. Missing fixtures,
errors and row differences fail the check. For recovery testing, read the exact
scope before starting. `python3 -B project/tests/postgres_outages.py` uses its own
temporary cluster. `project/tests/postgres_restart.py` restarts the whole project
cluster and requires it to be idle and disposable. Never fault a live realm.

For the existing smoke suite, first ensure the project realm is stopped and the
configured test data is disposable. Start with `project/stack.sh start 0`, verify
the realm address and run `make -C e2e e2e-smoke`. Record passed, failed, skipped
and disabled tests separately. Stop the managed test realm even after a failure.

## Faults and held queues

`project/stack.sh faults characters --output "$out/faults.json"` starts its own MySQL
instance and breaks it in different ways. It needs Linux and the `character_faults` target.

`project/waits/test.sh` needs a running disposable realm without bots and the `E2E_*`
settings of the smoke suite. It holds the characters queue for 10 s while test players log
in, trade, take mail, bid and use the guild bank. Each action must finish correctly, and no
world update may stand still. Set `WOW_WAITS_HOLD` for a shorter hold.

## Character replay

Use an idle local MySQL instance, with the project realm stopped and no overlapping
builds or tests. Use a fresh output directory. The following block stops on error.

```bash
(
  set -eu
  out=$(mktemp -d "$AC/replay.XXXXXXXX")
  printf 'Evidence in %s\n' "$out"
  python3 -B project/tests/timing_check.py
  python3 -B project/tests/recovery_items.py
  project/stack.sh integrity characters --output "$out/integrity.json"
  project/stack.sh benchmark characters --output "$out/workload.json"
  python3 -B project/tests/compare_characters.py "$out" >"$out/comparison.md"
  python3 -B project/save_regression.py "$out/workload.json" "$out/delayed.json"
)
```

Check prerequisites for the timing probe, including its disposable benchmark schema.
Failures in the comparison must be investigated before proceeding. The delayed test
is a separate negative control. Keep both trials and the original reference. Read
[the decision rules](BENCHMARKS.md) before declaring a pass.

## Full calibration

List verified archives with `project/stack.sh investigate sources`. Choose one cleanly
stopped 50-bot MySQL source and record its ID in the local run notes. Export it as
`source_id`. Do not guess an ID from another machine.

```bash
project/stack.sh investigate run --source "${source_id:?select a verified local source}"
```

The runner stops the default realm, runs eight trials and attempts to restore it.
From a second shell, use `project/stack.sh investigate progress`. After completion,
run `project/stack.sh investigate report` with the specific results directory when
several matrices exist. Use `project/stack.sh investigate inspect` with the archived
run path for individual diagnostics. Check plan, hashes, all trial summaries, gaps
and exit code. A complete matrix can fail the budget. An incomplete matrix has no
calibration verdict. A short run with `--seconds 10 --warmup 2` tests plumbing only.

## Recovery and closeout

1. Preserve the failure log and the first mismatched rows privately. Inspect the
   managed run state and locks before retrying. Never bypass a running stack lock.
2. Separate startup failures from workload failures. Review server, auth, bot and
   database logs. Compare error kinds to a known baseline. Never assume an old
   warning explains a new failure.
3. When the managed test realm is finished, stop it. If the default realm is absent
   and the ports are free, run `project/stack.sh start 20`. Verify
   `project/stack.sh status`, actual population and the configured status endpoints.
   Report any unavailable service rather than inferring success from an earlier run.
4. Keep versioned reports synthetic. Store raw traces, account data and connection
   settings privately. Pin the tested revisions and list skipped checks and limitations.
