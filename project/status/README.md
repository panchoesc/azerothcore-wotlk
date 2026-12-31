# Status page

A read-only page for the server and its bots. Python 3.10, the `mysql` client and Linux only.

```bash
project/status/status.py setup-sql | mysql -uroot   # once: creates the login that can only read
source project/status/logging.env                   # before starting the world server
project/status/status.py start                      # http://127.0.0.1:8090/ and /api/status
project/status/status.py stop
project/status/status.py snapshot -o status.html    # one self-contained file to publish
```

- "Save changed" counts from the last change this page saw in a bot's database row. Servers save every 15 minutes by
  default; start a test run with `AC_PLAYER_SAVE_INTERVAL=60000` to see changes each minute.
- What a bot's AI is doing right now is not in the database, so it is not shown.
- The page listens on 127.0.0.1 only. `WOW_STATUS_HOST` and `WOW_STATUS_PORT` change that. It has no login, so do not
  open it to a network you do not trust.
- Other settings (database, data, logs and report paths) are `WOW_*` variables at the top of `status.py`.

For stack.sh runs, source the project session, set WOW_LOGS_DIR to
`$AC/stack/live` and configure the world port in `$AC/dist/etc/worldserver.conf`.
The page reads that port by default. `WOW_WORLD_PORT` overrides it. Run setup-sql once per profile
after the tables exist. The page follows the live run.json across restarts.
With PostgreSQL auth it reads only matching account IDs using a read-only
transaction on the local project socket, then looks up characters in MySQL.
The local psql client and AC environment variable are required in this mode.
