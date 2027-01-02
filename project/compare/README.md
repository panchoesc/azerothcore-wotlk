# Compare queries on MySQL and PostgreSQL

Each named query runs on both engines against the same small set of rows. Results and every table must match afterwards.
You need MySQL 8, PostgreSQL 16 or newer and Python 3.10. You do not need to build the server.

```bash
# Once, from the server checkout with mod-playerbots next to it
sudo apt-get install -y postgresql mysql-server
ln -sfn "$(realpath ../mod-playerbots)" modules/mod-playerbots

project/compare/local.sh characters                          # all, about 20 seconds
project/compare/local.sh characters CHAR_REP_INVENTORY_ITEM  # only this one
project/compare/local.sh stop                                # when you are done
```

The servers are private and live in `/tmp/wow-sql-<uid>`. On Ubuntu the script also unloads the AppArmor profile that
keeps `mysqld` out of that folder, until the next restart. MariaDB does not work.
On GitHub the check "Queries on both engines" runs the same command, so you can also push and read its log. It fails
when the PostgreSQL tables no longer match a fresh MySQL.

## Add a PostgreSQL version of a characters query

| File | What to change |
| --- | --- |
| `project/sql/queries/characters.sql` | Nothing. It holds the MySQL query, its name and its `?` order |
| `project/sql/queries/characters.postgres.sql` | Add the query under the same name line, in the order of `characters.sql` |
| `project/compare/characters/<area>.py` | Remove the name from `todo`, add `rows` if its tables are empty, add `cases` |

Queries of mod-playerbots live in that repository: `data/queries/characters.postgres.sql` and `characters_cases.py`.

- One name line, one query line, one blank line. Keep the number, order and meaning of the `?`, the column order and
  the type of every result column. Queries that PostgreSQL already runs need no second version.
- `REPLACE INTO` deletes every row that conflicts on any unique key, and columns left out go back to their defaults.
  With one unique key use `ON CONFLICT ... DO UPDATE` and reset the left-out columns. With more than one, follow
  `CHAR_REP_INVENTORY_ITEM`. That form is right for one writer at a time, which is the default
  (`CharacterDatabase.WorkerThreads = 1`). Of two writers on one key, the second fails.
- `INSERT IGNORE` also hides errors other than duplicates. Say in the pull request what each one hid.
- `DELETE a FROM a JOIN b` becomes `DELETE FROM a USING b` or `WHERE NOT EXISTS`.
- For the time use `floor(extract(epoch from statement_timestamp()))::bigint`, never `now()`.
- Text columns ignore case and accents, as on MySQL, but `LIKE` needs `COLLATE "default" ILIKE`. `auth.postgres.sql`
  has examples.
- PostgreSQL may need a type when a `?` stands alone, such as `?::bigint`.

## Write cases that can fail

A case is a list of bindings. All of them run in order in one transaction. Reads also run against empty tables.

- At least one case must return or change a row. The tool fails otherwise. Aim for that in every case but one.
- For a write with a conflict, cover no conflict and a conflict on each unique key.
- Add a row that must not change for each column of the `WHERE` or key: another player, another bag, another slot.
  Without it, a query that forgets that column still passes.
- Use `4294967295` for unsigned columns where it fits, and `bytes` with a zero byte for binary ones.
- Starting rows may name their generated id. Both engines continue after the highest one.
- A case that fails on both engines proves nothing. Never make a case weaker to get `same`.

The MySQL copy differs from the server in two ways: MyISAM tables become InnoDB, so that they roll back after each case,
and `BIT` columns become `TINYINT`, so that they print as numbers.

`same` covers the SQL only. It compares printed values, so a `numeric` passes where the server reads a `bigint`: check
the type of every calculated column yourself. It does not run the server's C++ drivers or two players at once.
