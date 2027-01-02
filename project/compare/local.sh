#!/usr/bin/env bash
# Compare queries on a private MySQL and PostgreSQL. Needs those two servers and Python, not a server build.
# Usage: project/compare/local.sh auth|characters [query name ...]     or: project/compare/local.sh stop
# Everything lives in $AC (default /tmp/wow-sql-<uid>). See README.md.
set -euo pipefail
cd "$(dirname "$0")/../.."
export AC=${AC:-/tmp/wow-sql-$(id -u)}
run=$AC/run
bin=$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1 || true)
PATH=$PATH:${bin:-}:/usr/sbin
export MYSQL_UNIX_PORT=$run/mysql.sock
mysqladmin=(mysqladmin --no-defaults -S "$MYSQL_UNIX_PORT" -uroot)

# PostgreSQL refuses to run as root.
postgres() {
  if (( EUID == 0 )); then runuser -u postgres -- env "PATH=$PATH" "$@"; else "$@"; fi
}

if [[ ${1:-} == stop ]]; then
  postgres pg_ctl -D "$AC/pg" -m fast -w stop || true
  "${mysqladmin[@]}" shutdown || true
  exit
fi
for program in initdb psql mysqld mysql python3; do
  command -v "$program" > /dev/null || { echo "Missing $program. Install postgresql and mysql-server." >&2; exit 2; }
done

mkdir -p "$run"
if (( EUID == 0 )); then chown postgres "$AC" "$run"; fi
# The servers have no password, so keep other users of this machine out of the default folder.
if [[ $AC == "/tmp/wow-sql-$(id -u)" ]]; then chmod 700 "$AC"; fi
if [[ ! -s $AC/pg/PG_VERSION ]]; then
  postgres initdb -D "$AC/pg" -U "$(id -un)" --locale=C.UTF-8 --auth=trust > "$AC/initdb.log"
fi
if ! postgres pg_ctl -D "$AC/pg" status > /dev/null; then
  postgres pg_ctl -D "$AC/pg" -l "$AC/pg.log" -o "-k $run -c listen_addresses='' -c fsync=off" -w start > /dev/null
fi
if ! "${mysqladmin[@]}" ping &> /dev/null; then
  options=(--no-defaults "--datadir=$AC/mysql" "--log-error=$AC/mysql.log")
  if (( EUID == 0 )); then options+=(--user=root); fi
  # Ubuntu's profile keeps mysqld out of other folders.
  if [[ -e /etc/apparmor.d/usr.sbin.mysqld ]] && command -v apparmor_parser > /dev/null; then
    sudo -n apparmor_parser -R /etc/apparmor.d/usr.sbin.mysqld 2> /dev/null || true
  fi
  [[ -d $AC/mysql/mysql ]] || mysqld "${options[@]}" --initialize-insecure
  nohup mysqld "${options[@]}" "--socket=$MYSQL_UNIX_PORT" --skip-networking --mysqlx=OFF --skip-log-bin \
    --innodb-flush-log-at-trx-commit=0 > /dev/null 2>&1 &
  for _ in $(seq 60); do
    "${mysqladmin[@]}" ping &> /dev/null && break
    sleep 1
  done
  "${mysqladmin[@]}" ping > /dev/null || { tail -20 "$AC/mysql.log" >&2; exit 1; }
fi
if [[ $* == characters ]]; then
  # Otherwise the queries would be compared on tables that the server no longer has.
  python3 -B project/sql/postgres/snapshot.py characters --check-schema ||
    { echo 'PROBLEM: the PostgreSQL tables are out of date. See project/sql/postgres/snapshot.py' >&2; exit 1; }
fi
python3 -B project/compare/run.py "$@"
