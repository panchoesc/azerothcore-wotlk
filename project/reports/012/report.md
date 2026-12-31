# Local PostgreSQL auth

Tested with the named-query module db778745 and the existing Release build.
Both servers and unit_tests built with WITH_POSTGRES OFF and ON.
Each configuration passed 6,605 tests, with 5,479 skipped, one disabled and zero failures.
The final ON rerun passed after connection recovery changes. Core C++, SQL
and module lint and 20 project tests passed. Explicit MySQL smoke passed
8 cases with 174 tag exclusions. The process priority warning persists.

All 22 table counts match a fresh, updated MySQL after restoring the historical
uptime seed. The manifest rejected a simulated uncovered update and passed on
the real tree. PostgreSQL authserver prepared the catalogue and listed
127.0.0.1 port 18085. The SQL probe prepared 132 queries and exercised unsigned,
date, binary, case and upsert behavior. The driver probe verified escaping,
typed fields, transaction rollback after a duplicate, and a prepared read
after a real cluster restart. The first restart exposed a stale socket.
Reads now retry once after connection loss. Writes with ambiguous outcomes
are never replayed. Reviewed driver ownership and error logging.

Only fresh local installations are covered. No account migration.
The comparison and live world checks follow separately.
