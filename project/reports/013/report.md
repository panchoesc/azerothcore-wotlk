# Prepared auth comparison

[All 132 statements](results.txt) matched in 6.80 seconds on MySQL 8.0 and
PostgreSQL 17. Each ran with a fixture and a complete 22-table snapshot after
each execution. SELECT also ran against empty tables. The comparison used
new databases on this machine. A separate fresh-machine install was not run.

The first pass exposed padding on CHAR, three accent-sensitive name searches
and two localized replacements retaining the old key spelling. Changed the
PostgreSQL snapshot and overrides, then retested. Latin combining accents are
covered. This sample cannot establish equivalence across all Unicode collations.
One binding count in the fixture was also corrected. No shared upstream bug
was identified. Review the SQL function before reusing it for indexed searches.

A deliberate id+1 change failed with exit 1 and named only
LOGIN_SEL_ACCOUNT_PREFIX_ORDERED (1 vs 2). Restored the original bytes and ran
the passing command again. Scratch DB cleanup, ordering and clock handling
were reviewed. PostgreSQL SQL probe, catalogue test, full unit suite
(6,605 passed, 5,479 skipped, one disabled), 20 project tests and core and
module lint passed. The next check runs the full server.
