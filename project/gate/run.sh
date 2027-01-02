#!/usr/bin/env bash
# The steps of "Build and tests". Each one fails on the first problem. See README.md.
# Usage: run.sh pair <repo> <base> [head] [branch] | merge | deps | data | database | build | unit | live | bots
# Expects the server in ./core and mod-playerbots in ./bots. Everything it makes goes in $AC (default ./ac).
set -euo pipefail
here=$PWD
export AC=${AC:-$here/ac} WOW_BOTS=$here/bots
export CCACHE_SLOPPINESS=pch_defines,time_macros,include_file_mtime,include_file_ctime CCACHE_MAXSIZE=3G
export MYSQL_UNIX_PORT=$AC/run/mysql.sock
owner=panchoesc
mkdir -p "$AC"

# Name the exact commits to test: this change, and an open pull request with the same branch name in the other fork.
pair() {
  local repo=$1 base=$2 head=${3:-} branch=${4:-} name dir main other tip
  for name in azerothcore-wotlk:core:Playerbot mod-playerbots:bots:master; do
    IFS=: read -r other dir main <<< "$name"
    if [[ $other == "$repo" ]]; then
      echo "${dir}_base=$base"; echo "${dir}_head=$head"
      continue
    fi
    tip=$(gh api "repos/$owner/$other/commits/$main" --jq .sha)
    echo "${dir}_base=$tip"
    tip=
    if [[ -n $branch ]]; then
      tip=$(gh api -X GET "repos/$owner/$other/pulls" -f state=open -f base="$main" -f head="$owner:$branch" \
        --jq '.[0].head.sha // ""')
    fi
    echo "${dir}_head=$tip"
  done
}

# Build the trees as they would be after the merge.
merge() {
  local dir repo base head
  for dir in core bots; do
    repo=azerothcore-wotlk; [[ $dir == core ]] || repo=mod-playerbots
    base=${dir}_base head=${dir}_head
    git init -q "$dir"
    git -C "$dir" fetch -q --filter=blob:none "https://github.com/$owner/$repo" "${!base}" ${!head}
    git -C "$dir" config remote.origin.url "https://github.com/$owner/$repo"
    git -C "$dir" config remote.origin.promisor true
    git -C "$dir" checkout -q --detach "${!base}"
    if [[ -n ${!head} ]]; then
      git -C "$dir" -c user.name=gate -c user.email=gate@localhost merge -q --no-edit "${!head}"
    fi
    git -C "$dir" log -1 --format="$dir %H %s"
  done
  ln -sfnT "$WOW_BOTS" core/modules/mod-playerbots
  git -C core diff --no-renames --name-only "$core_base" HEAD > "$AC/changed"
  git -C bots diff --no-renames --name-only "$bots_base" HEAD >> "$AC/changed"
}

deps() {
  sudo apt-get update -q > /dev/null
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q ccache clang libclang-rt-18-dev libreadline-dev \
    libbz2-dev libssl-dev libncurses-dev libboost-all-dev libmysqlclient-dev mysql-server > "$AC/apt.log" ||
    { tail -20 "$AC/apt.log"; exit 1; }
}

data() {
  [[ -f $AC/data/data-version ]] && return
  mkdir -p "$AC/data"
  curl -fsSL --retry 3 -o "$AC/data.zip" \
    https://github.com/wowgaming/client-data/releases/download/v20.0/data.zip
  python3 -I -m zipfile -e "$AC/data.zip" "$AC/data"
  rm "$AC/data.zip"
  echo INSTALLED_VERSION=v20.0 > "$AC/data/data-version"
}

# A private MySQL, so no password or system service is involved.
database() {
  mkdir -p "$AC/run"
  sudo systemctl stop mysql 2>/dev/null || true
  if [[ -e /etc/apparmor.d/usr.sbin.mysqld ]]; then
    sudo apparmor_parser -R /etc/apparmor.d/usr.sbin.mysqld || true
  fi
  local options=(--no-defaults "--datadir=$AC/mysql" "--log-error=$AC/mysql.log")
  [[ $(id -u) != 0 ]] || options+=(--user=root)
  [[ -d $AC/mysql ]] || mysqld "${options[@]}" --initialize-insecure
  nohup mysqld "${options[@]}" "--socket=$MYSQL_UNIX_PORT" --port=3306 --bind-address=127.0.0.1 --mysqlx=OFF \
    --skip-log-bin --innodb-flush-log-at-trx-commit=2 --innodb-buffer-pool-size=1G > /dev/null 2>&1 &
  for _ in $(seq 60); do
    mysql -uroot -e 'SELECT 1' &> /dev/null && return
    sleep 1
  done
  tail -20 "$AC/mysql.log"
  return 1
}

build() {
  cd core
  project/stack.sh build > "$AC/build.log" 2>&1 ||
    { grep -E 'error:|undefined reference|CMake Error' "$AC/build.log" | head -40; tail -5 "$AC/build.log"; exit 1; }
  cmake --build "$AC/build" -j "$(nproc)" --target character_faults character_workload
  tail -12 "$AC/build.log"
}

unit() {
  (cd "$AC/build/src/test" && ./unit_tests --gtest_brief=1)
  cd core
  python3 -B -m unittest discover -s project/tests
  python3 -B -m unittest discover -s project/gate
}

# A realm without bots: play through the smoke, trade and item tests, then break connections under the real queries.
live() {
  cd core
  project/stack.sh setup
  project/stack.sh start 0
  local db='acore:acore@tcp(127.0.0.1:3306)' failed=0
  export E2E_AUTH_ADDR=127.0.0.1:3724 E2E_AUTH_DSN="$db/acore_auth" E2E_CHAR_DSN="$db/acore_characters"
  export E2E_WORLD_DSN="$db/acore_world"
  {
    make -C e2e e2e-smoke || failed=1
    make -C e2e e2e-sub C=social/trade || failed=1
    make -C e2e e2e-sub C=items/recovery || failed=1
  } > "$AC/e2e.txt" 2>&1
  grep -E '^ *--- (PASS|FAIL)|^FAIL|^panic' "$AC/e2e.txt" || true
  # Go also answers ok when it skipped every test.
  if (( $(grep -c '^--- PASS' "$AC/e2e.txt") < 15 )); then
    echo 'Fewer than 15 tests ran and passed'
    failed=1
  fi
  project/stack.sh stop
  # Hold the save queue while players trade, mail, bid and log in. The world must keep running.
  if [[ -d project/waits ]]; then
    project/stack.sh waits || failed=1
  fi
  project/stack.sh integrity characters --output "$AC/integrity.json" || failed=1
  project/stack.sh faults characters --output "$AC/faults.json" || failed=1
  return $failed
}

bots() {
  cd core
  project/stack.sh setup
  source project/status/logging.env
  python3 -B project/gate/bots.py
}

"$@"
