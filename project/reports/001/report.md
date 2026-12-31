# Run 001 · Local bot realm

**All 90 samples showed 20 bots. All 91 samples in the next run showed 50.**
Both populations played for over 15 minutes.
Both servers logged normal shutdowns after each run, including smoke. Worldserver recorded exit code 0
each time. Restarts reused the four databases. No game code changed.

| Run | Seconds observed | Quests completed / turned in | Zone changes¹ | Deaths¹ | Peak GiB | CPU² | Update ms³ |
|---|---:|---:|---:|---:|---:|---:|---:|
| 20 bots | 921 | 19 / 19 | 2 | 2 | 4.02 | 101% | 26.2 / 480 |
| 50 bots | 913 | 38 / 34 | 34 | 22 | 4.41 | 104% | 55.6 / 4,458 |
| Smoke, 0 bots | 96 | — | — | — | 2.94 | 86% | 10.3 / 682 |

¹ Saved character deltas. Initial bot placement affects the 50-bot count. Quest totals cover the whole run.
The first timed sample began after login. Both bot runs ended with six in combat in the last AI summary.
² Worldserver only. 100% uses one of four CPU cores. Memory limit was 16 GiB. Disk had 27.6 GiB free at the end.
³ Mean and maximum across logged windows. Sampling differed (5, 92 and 11 windows). Investigate the 4.458 s
stall before increasing population. These measurements cannot establish a safe capacity.

## Checks and findings

- Warm setup took 7.607 s and used 602 MiB of free space. Release build took 38.515 s and used 392 MiB.
  Cold provisioning remains untested. Unit tests had 6,604 passes, 5,479 skips, one disabled and zero failures.
- World initialization took 43, 29 and 33 s. Initial login timing was unavailable. The second run reached
  50 bots in 45.57 s. The console was disabled, so its startup beep code never ran.
- Cloud occupied 8085. The local realm used 18085. Smoke passed in 69 s with eight passes and 174 tag exclusions.
  The outer shell reported exit 1 after make returned 0. The log confirms 40 packages passed and zero failed.
  Six GM test accounts remain in the loopback-only test environment.
- Priority elevation was denied on all three starts. The first run reset an empty guild cache.
  Each bot run logged two missing waypoint errors for Eye of Dar'Khan. The later runs each logged 27 empty-data
  warnings. First-run warnings lacked severity labels.
- SQL lint failed with `fatal: couldn't find remote ref master`. Using the fork's Playerbot base passed.

[Run data and log examples](run.json) · [Method and commands](../../STACK.md)
