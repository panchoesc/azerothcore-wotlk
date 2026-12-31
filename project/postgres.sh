#!/usr/bin/env bash
# Run from stack.sh. Keep all client traffic on the project socket.
set -euo pipefail
unset PGHOSTADDR PGSERVICE PGOPTIONS PGPASSWORD
export PGHOST="$AC/run" PGPORT="${PGPORT:-5432}" PGUSER="$(id -un)"
db=wow_pg_auth
dir=project/sql/postgres/auth
psql_local() { psql -XqAt -v ON_ERROR_STOP=1 -d "$db" "$@"; }

check_updates() {
  diff -u <(cut -c67- "$dir/updates.sha256") \
    <(find data/sql/updates/{db_auth,pending_db_auth} -name '*.sql' -type f | LC_ALL=C sort)
  sha256sum --quiet -c "$dir/updates.sha256"
}

check_updates
[[ $1 == check ]] && exit 0
[[ $1 == create || $1 == reset || $1 == ready ]] || { echo 'Expected postgres create|reset|check' >&2; exit 2; }
if ! pg_isready -q -d postgres; then
  [[ ${PGDATA:-} == "$AC/pg" && -s "$AC/pg/PG_VERSION" ]] || exit 1
  pg_ctl -l "$AC/postgres.log" -o "-k $PGHOST -h 127.0.0.1 -p $PGPORT" -w start 9>&-
fi
[[ $(psql -XAt -d postgres -c 'SHOW data_directory') == "$AC/pg" ]] || exit 1
[[ $1 == ready ]] && exit 0
if [[ $(psql -XAt -d postgres -c "SELECT 1 FROM pg_database WHERE datname='$db'") != 1 ]]; then
  createdb "$db"
fi
archive=''
if [[ $(psql_local -c "SELECT to_regnamespace('wow_auth') IS NOT NULL") == t ]]; then
  [[ $(psql_local -c "SELECT obj_description('wow_auth'::regnamespace,'pg_namespace')") == wow-stack ]] ||
    { echo 'Unmanaged auth schema' >&2; exit 1; }
  [[ $1 == create ]] && exit 0
  [[ $(psql_local -c "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid()") == 0 ]] ||
    { echo 'Stop active auth clients before reset' >&2; exit 1; }
  archive="wow_auth_saved_$(date +%s%N)"
fi
zone=$(readlink -f /etc/localtime)
zone=${zone#*/zoneinfo/}
[[ $zone =~ ^[a-zA-Z0-9_+/-]+$ ]] || zone=UTC
{
  if [[ -n $archive ]]; then echo "ALTER SCHEMA wow_auth RENAME TO $archive;"; fi
  cat "$dir/schema.sql" "$dir/seed.sql"
  echo "COMMENT ON SCHEMA wow_auth IS 'wow-stack';"
  echo "ALTER DATABASE $db SET timezone TO '$zone';"
  echo "ALTER DATABASE $db SET search_path TO wow_auth, pg_catalog;"
} | psql_local -1 -f -
echo "Ready: $db.wow_auth ${archive:+(previous schema $archive)}"
