# Named auth statements

Core a5f851331 with module db778745. 110 existing IDs and 22 additional queries cover
30 former inline calls, including two maintenance operations handled by the driver.
The operator in the flag command now chooses one of two statements.

- Release database, authserver, tests and worldserver built incrementally (3, 11, 31 and 23 seconds).
  A socket-backed Warden test first crashed because its offline pool had no binding sizes.
  Initialized the fixture for both two-parameter session writes. All 14 Warden tests then passed,
  as did the catalogue test and full suite (6,605 passed, 5,479 skipped, one disabled, zero failed).
- MySQL smoke passed 8 with 174 tag exclusions. Update windows averaged 2 ms, max 17 ms.
- Worldserver populated empty login, characters and module databases with the existing world.
  Two fresh bot accounts supplied all 20 online characters. Two update windows averaged 1 ms,
  max 15 ms. The console created a test account and set GM level 2. A one-hour ban and unban
  changed the history from active Yes to No. SQL confirmed both transitions. Clean shutdown.
- No matches for `rg -U 'LoginDatabase\.(Query|AsyncQuery|Execute|DirectExecute)\(\s*"'`
  across core and module src. No raw SQL remains at application call sites.
  C++ and SQL lint, module format and all 20 project tests passed after formatting.
- Self-review checked query flags, binary reads, account prefix binding and driver actions.
  No manual game client. Next step is a second driver.
