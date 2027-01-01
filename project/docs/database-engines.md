# Database engines

Choose a driver for each pool in the server configuration. Both servers read
`LoginDatabase.Engine`. Worldserver also reads `WorldDatabase.Engine` and
`CharacterDatabase.Engine`. The module reads `PlayerbotsDatabase.Engine`.
Each defaults to `mysql`. Unsupported values fail startup and identify the setting.
Existing `DatabaseInfo` strings and worker counts still apply.

## Connection lifetime

The pool creates one connection per worker or synchronous slot. The existing
`MySQLConnection` class keeps its name for module compatibility. It owns the
worker, lock and statement registration, and delegates to one `DatabaseEngine`.
The worker stops before the engine releases its handles. Result sets outlive
the pool lock, so drivers must own buffered values and metadata until the last
reader releases them.

The MySQL implementation in `src/server/database/Database/MySQL/` owns the native
client, parameter binding, escaping, version checks and reconnect logic.
Reconnection runs the owning connection's statement registrations again.
Each registration returns a parameter count, including zero. A missing count
means either the other worker type owns that statement or preparation failed.
A failed preparation prevents startup.

## Adding a driver

Implement `DatabaseEngine`, wire validation and creation together, and restrict
the driver to pools with matching schemas and queries. Keep client headers
private. Classify errors for the loader and transaction retry path. A driver
must distinguish a rollback before commit from a lost commit response, where
replay could duplicate a write. The existing SQL updater uses the MySQL CLI.

## Add an auth query

1. Add an ID before `LOGIN_STATEMENT_COUNT` in `Implementation/AuthQueries.h`.
   Existing IDs stay in `LoginDatabase.h`. CMake reads both lists in order.
2. In `project/sql/queries/auth.sql`, add a header such as `-- LOGIN_SEL_PORT SYNCH`
   and one SQL line with a `?` for each value. Use SYNCH for immediate reads and writes,
   ASYNC for queued statements or BOTH. Reserve question marks for parameters.
3. Override only differing statements in `auth.<engine>.sql` with the same header,
   binding count and order. CMake embeds the files in the database library.
   Missing, duplicate and unknown entries stop startup.
4. Pass `LoginStatement(LOGIN_SEL_PORT, realmId)` to `LoginDatabase.Query` and read
   the result as a prepared result. Build and run `unit_tests --gtest_filter='AuthQueries.*'`.
