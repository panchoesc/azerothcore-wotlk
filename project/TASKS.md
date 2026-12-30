# Task list

Fallback only. These are tickets now, so follow [TICKETS.md](TICKETS.md). Use this list only if Francisco tells you to,
because `project/task` cannot reach GitHub. Delete it once Codex has claimed its first ticket.

| # | Stage | Task | Status |
| --- | --- | --- | --- |
| 001 | 1 | Run the full server with bots, and report | To do |
| 002 | 1 | Find how many bots the machine holds | To do, write after 001 |

## 001: Run the full server with bots, and report

**Goal:** one command builds the untouched server, one starts it with bots, one stops it, and one writes a report.
Do not change any game code.

### Deliver

`project/stack.sh` with these subcommands. Each is safe to run twice and exits non-zero on failure.

| Command | What it does |
| --- | --- |
| `setup` | Links the module, starts MySQL, creates users and databases, downloads client data |
| `build` | Configures and builds the servers and unit tests |
| `start [bots]` | Starts both servers and waits until they are ready. Default is 20 bots |
| `status` | Shows processes, ports, bots online and the last errors |
| `stop` | Stops both servers cleanly and confirms they exited |
| `report` | Writes `run.json` and `report.md` for the current or last run |

Keep build output, data, logs and process ids outside git, for example under `var/`.

### Facts checked in the code on 2026-12-30

These come from reading the repositories. Nobody has run them for this project, so trust the machine over this list.

- The module must be at `modules/mod-playerbots`. Module `master` pairs with core `Playerbot`.
- Build out of source, with the job count from `nproc`. Use `Release`, because debug builds may not fit the disk.
  `-DBUILD_TESTING=ON` adds the unit tests at `src/test/unit_tests`.
- `.github/workflows/e2e-live.yml` is a working recipe for grants, config, start order and waiting for ports. Follow it.
- There are four databases: `acore_auth`, `acore_characters`, `acore_world` and `acore_playerbots`. The upstream create
  script leaves out `acore_playerbots`, and its grants cover `localhost` only. Add both for `127.0.0.1`.
- The servers fill the databases on first start. The upstream workflow allows 15 minutes for this.
- Start worldserver first, then authserver. World listens on 8085 and auth on 3724.
- Client data comes from `./acore.sh client-data`, which downloads `v20.0` from the `wowgaming/client-data` releases.
  Set `DATAPATH` for the download and `AC_DATA_DIR` for the server.
- Any setting can be an environment variable: `AC_` plus the name in upper snake case. For example
  `Playerbots.MinRandomBots` is `AC_PLAYERBOTS_MIN_RANDOM_BOTS`.
- Both servers handle `SIGTERM`. Use it to stop them, and never `kill -9` except after a timeout that you report.

### Settings for this run

| Setting | Value | Why |
| --- | --- | --- |
| `Playerbots.MinRandomBots`, `Playerbots.MaxRandomBots` | The requested count | The default is 500 |
| `Playerbots.AddClassAccountPoolSize` | 0 | The default creates 50 extra accounts |
| `Playerbots.BotActiveAlone` | 100 | The default is 10, so most bots would idle with no player online |
| `Playerbots.botActiveAloneSmartScale` | 0 | Otherwise the server reduces bot activity under load |
| `Playerbots.RandomBotPrintStatsInterval` | 60 | Prints bot statistics every minute |
| `Warden.Enabled` | 0 | The e2e tests cannot log in otherwise |
| `BeepAtStart` | 0 | Not needed |

Confirm each one took effect. If a value is rejected, use the closest that works and note it.

### Steps

1. Run `setup` and `build`. Record the time and disk space each takes.
2. Run the unit tests. Record passed, failed and skipped. Failures in untouched code are a finding, not something to fix.
3. Start with 20 bots. Once all are online, let them play for 15 minutes.
4. Stop, then start again with 50 bots for another 15 minutes.
5. Stop. Confirm both processes exited and the logs show a normal shutdown.
6. Write the report and open the pull request.

If the e2e smoke tests can run in under 30 minutes (`make -C e2e e2e-smoke`), run them once after step 5 on a fresh
start with 0 bots, and record the result. They create GM accounts, so only run them against this disposable database.

### Report

`project/reports/001/run.json`, one entry per run:

- commit of both repositories, machine (CPUs, memory, disk), settings
- seconds to build, to first start and to later starts
- bots requested, bots online at the end, seconds until all were online
- bot activity: level, zone and state counts at the start and end, quests completed, deaths
- average and maximum server update time, peak memory, average CPU
- error and warning counts by log category, with up to five examples of each
- crashes, and whether the stop was clean

Use `null` with a reason for anything you cannot measure. Do not estimate.

`project/reports/001/report.md` says the same in under one page: did it work, what the bots did, what went wrong, and
how much room is left on the machine.

### Pass checks

- [ ] `project/stack.sh setup && project/stack.sh build` works from a fresh environment.
- [ ] 20 bots are online for 15 minutes, and at least one gained experience, moved zone or finished a quest.
- [ ] The same is tried with 50 bots, and the result is recorded even if it fails.
- [ ] `stop` exits cleanly, and a second `start` works without rebuilding the databases.
- [ ] `run.json` is valid JSON, and `report.md` lists every failure.
- [ ] No game code changed, and no secrets or client data are in the diff.
