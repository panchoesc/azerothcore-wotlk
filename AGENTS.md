# AGENTS.md

AzerothCore is a C++ MMORPG server emulator for World of Warcraft 3.3.5a (WotLK), built with CMake, backed by MySQL.

## Agent rules

- **Do not configure or build unless explicitly asked.** Builds are slow and rarely needed for code changes.
- **Never edit SQL files outside `data/sql/updates/pending_db_*/` unless explicitly requested.** `data/sql/base/`,
  `data/sql/archive/` and `data/sql/updates/db_*/` are immutable.
- Formatting follows `.editorconfig`: UTF-8, LF, max 120 cols, trailing newline, no trailing whitespace; 4-space indent
  for C++ (tabs forbidden), 2-space for JSON/YAML/sh/ts/js.
- **Do not write live-stack e2e tests unless the user explicitly asks**, nor `e2e/local/` scratch tests to validate a
  fix; don't mention missing coverage unless asked. Existing `e2e/` tests that break after a change may be updated.
  Before writing or changing any `e2e/` test, read `e2e/README.md` and `.agents/docs/e2e-policy.md`.
- Planning docs go in `.agents/plans/<task-slug>/` (gitignored), named `<task-slug>.<TYPE>.md` (`PLAN`, `REQUIREMENTS`,
  `ANALYSIS`, …).
- **Credit upstream authors.** Code, a mechanism, or data mirrored from another core (TrinityCore, cMaNGOS, …) is
  committed with `--author` naming the original commit's author (extra sources as `Co-authored-by`), even when rewritten
  against AC or confirmed by own sniffs; find them in the upstream file's commit history.

## Repository layout

- `src/common/` — networking (Asio), crypto, config, logging, shared utilities.
- `src/server/game/` — core gameplay; compiled into worldserver.
- `src/server/scripts/` — content scripts grouped by region (`EasternKingdoms/`, `Northrend/`, …), class
  (`Spells/spell_mage.cpp`, …), and domain (`Commands/`, `Pet/`, `OutdoorPvP/`, `World/`).
- `src/server/database/` — DB abstraction and schema updater.
- `src/server/shared/` — code shared by auth and world servers.
- `src/server/apps/{authserver,worldserver}/` — entry points (ports 3724 and 8085).
- `src/test/` — unit tests + mocks.
- `e2e/` — live-stack Go e2e (AzerothGhost harness); see `e2e/README.md`.
- `data/sql/` — `base/` (historical schema), `updates/db_*/` (merged), `updates/pending_db_*/` (in-flight), `custom/`
  (gitignored).
- `modules/` — external modules (see below).
- `apps/` — helper scripts; `apps/codestyle/` holds the lint scripts.
- `conf/dist/` — distributed config templates; `conf/*.conf` is gitignored.
- `deps/` — vendored third-party dependencies.

## Modules

External modules live in `modules/`, each a subdir with its own `CMakeLists.txt`. Disable with
`-DDISABLED_AC_MODULES="mod1;mod2"`. See `modules/how_to_make_a_module.md`.

## Persisting lessons

When a user correction reveals a lesson that generalizes, offer to persist it into these docs (placement per
`.agents/docs/README.md`): use the `/self-improve` skill if installed, otherwise suggest the user to install it and read
this page: https://www.azerothcore.org/wiki/agentic-engineering

## Read also

BEFORE starting the task, and again once you know what you will change, read every doc whose trigger matches, then
follow each doc's own "Read also" list:

- Writing or modifying any C++ (`src/**`, `modules/**`) → `.agents/docs/cpp-guidelines.md`
- Any change under `src/server/scripts/**` → `.agents/docs/cpp-scripts.md`
- Creating or modifying any SQL (`*.sql`) → `.agents/docs/sql-guidelines.md`
- Any change under `src/server/scripts/**` or `data/sql/updates/pending_db_world/**`, or any `smart_scripts` SQL →
  `.agents/docs/retail-evidence.md`
- Compiling, configuring or running tests, plan-given commands included; editing CMake files, `deps/**`,
  `.github/workflows/**`, `.github/actions/**` or `.github/SECURITY.md` → `.agents/docs/build.md`
- Editing any `*.conf.dist` → `.agents/docs/systems/config.md`
- Reviewing a changeset or PR, or opening or updating a PR → `.agents/docs/code-review.md`
- Self-reviewing, or opening or updating a PR → also `.agents/docs/self-review-rules.md`
- Capturing a lesson or adding/updating agent docs → `.agents/docs/README.md`

## Project rules (panchoesc fork)

This fork is a private project with its own goals. Where this section differs from the rest of this file or from the
module's `AGENTS.md`, this section wins.

- **Start here.** In the three-repository workspace, read `../wow-tasks/AGENTS.md` from the core root before
  planning, editing or reviewing. Follow its shared development standards through validation and handoff.
  Keep private material out of this repository. Standalone contributors can use the local rules.
- For ticket work, read `project/TICKETS.md`, then run `project/task list` and start a ready ticket. Do one per session.
- **Building is allowed.** A ticket you have started counts as the explicit request to configure, build, run the
  servers and run existing tests. Do not add new `e2e/` tests unless the task says so.
- **Pull requests go to `panchoesc` forks only.** Never open a pull request, issue or comment on `mod-playerbots/*` or
  `azerothcore/*`. The module's rule that pull requests target `test-staging` does not apply here: target `Playerbot`
  in the core and `master` in the module.
- **Keep changes separate from upstream.** Put new files under `project/`. Edit an upstream file only when the task
  needs it, and keep the edit small, so upstream updates still merge.
- **These repositories are public.** Never commit passwords, connection strings, tokens or client data (`maps`,
  `vmaps`, `mmaps`, `dbc`). The local test database login `acore`/`acore` is fine.
- **Do not copy code from other projects** without checking the license and naming the source in the pull request.
- **Checks decide the merge.** Read `project/gate/README.md` before you open a pull request.
  Never weaken a check to pass.
- **Review your own work first.** The AI review is limited to a number per month. Before you ask for it, review the
  whole change yourself, fix what you find, and get `Rules` and `Build and tests` passing on the final commit.
  Fix what the AI review finds in one batch, not one review per commit.
- **Report honestly.** If a check fails or was skipped, say so with the output. Never disable or skip a test to pass.
- **Stop and ask** if a task needs a paid service, a secret, or a change to its own pass check.

End every task with a pull request that has: what changed, each pass check with its result, what is untested, and the
next suggested task. Keep it under 300 words and link to the report file.

## Database migration work

Start with [architecture](project/MIGRATION.md), [measurements](project/BENCHMARKS.md),
[runbook](project/RUNBOOK.md) and [lessons](project/LESSONS.md).
Use the project ticket workflow and its knowledge checklist.

Reuse the existing build and warm ccache. Check cache counters before and after major
builds. Keep compiler, build type and flags stable unless a documented change is
needed. Plan shared header edits together. Use narrow includes and keep driver code in
implementation files. Compile affected sources first, then the smallest useful target.
Build worldserver only when needed. Avoid editing files during compilation.
Keep builds and other tests outside timed windows. Automate mechanical work and
verify its output independently. Save verbose logs privately and report concise
results, including failures, skipped tests, elapsed build time and rebuild cause.

## Code Review Rules

For every reviewer of the panchoesc fork, Codex included. CI covers formatting and the description. Report as serious:

- Gold, items, mail, bids or saves that can be lost, doubled or left with two owners after a rejection, a lost
  connection, a crash or a relog. Retrying a write is safe only when it was certainly not sent.
- Success shown or logged before the database confirmed it, or an unknown outcome treated as a rejection.
- A database wait on the world thread or a map thread, or data shared between threads without protection.
- A removed, skipped or weakened test or check, or a claim in the description that the change does not support.
- SQL whose `WHERE` can catch other rows, values put into SQL as text, and secrets or player data.
- A second purpose in the same pull request.

Give the failing sequence and the line. Anything else is advice.
