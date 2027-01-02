#!/usr/bin/env bash
# Manage the disposable local realm. See project/STACK.md.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export AC=${AC:-$(dirname "$PWD")/ac}
if [[ -f $AC/session.sh ]]; then
  source "$AC/session.sh"
fi
export WOW_BOTS=${WOW_BOTS:-$(dirname "$PWD")/mod-playerbots}
export CCACHE_DIR=$AC/cache DATAPATH=$AC/data
mkdir -p "$AC/stack"
# Progress reads only atomically published results, even while run owns the stack.
if [[ ${1:-} == investigate && ${2:-} == progress ]]; then
  exec python3 -B project/investigate.py progress "${@:3}"
fi
exec 9>"$AC/stack/lock"
flock -n 9 || { echo 'Another stack command is running' >&2; exit 1; }

setup() {
  if [[ ! -e modules/mod-playerbots ]]; then
    ln -sT "$WOW_BOTS" modules/mod-playerbots
  fi
  [[ -d $WOW_BOTS && modules/mod-playerbots -ef $WOW_BOTS ]] ||
    { echo 'Check WOW_BOTS and modules/mod-playerbots' >&2; exit 1; }
  if ! mysql -uroot -e 'SELECT 1' &>/dev/null; then
    if [[ -f ${WOW_ENV:-}/databases.sh ]]; then
      bash "$WOW_ENV/databases.sh" start 9>&-
    else
      service mysql start 9>&-
    fi
  fi
  for host in localhost 127.0.0.1; do
    mysql -uroot -e "CREATE USER IF NOT EXISTS 'acore'@'$host' IDENTIFIED BY 'acore'"
    for db in auth characters world playerbots; do
      mysql -uroot -e "CREATE DATABASE IF NOT EXISTS acore_$db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
        GRANT ALL ON acore_$db.* TO 'acore'@'$host'"
    done
  done
  MYSQL_PWD=acore mysql -h127.0.0.1 -uacore acore_playerbots -e 'SELECT VERSION()'
  ./acore.sh client-data
  for dir in dbc maps vmaps mmaps; do
    [[ -n $(find "$DATAPATH/$dir" -type f -size +0c -print -quit) ]] ||
      { echo "Missing client data in $dir" >&2; exit 1; }
  done
}

build() {
  local jobs
  jobs=$(nproc)
  [[ $jobs =~ ^[1-9][0-9]*$ ]] || exit 1
  cmake -S . -B "$AC/build" -DCMAKE_INSTALL_PREFIX="$AC/dist" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
    -DCMAKE_C_COMPILER_LAUNCHER=ccache -DCMAKE_CXX_COMPILER_LAUNCHER=ccache \
    -DSCRIPTS=static -DMODULES=static -DBUILD_TESTING=ON -DTOOLS_BUILD=none
  cmake --build "$AC/build" -j "$jobs" --target authserver worldserver unit_tests
  ccache -s
}

free_bytes() { df -B1 --output=avail "$AC" | tail -1; }

case ${1:-} in
  investigate)
    source project/status/logging.env
    exec python3 -B project/investigate.py "${@:2}" ;;
  faults) exec python3 -B project/character_faults.py "${@:2}" ;;
  benchmark|integrity) exec python3 -B project/character_workload.py "$@" ;;
  sample) exec python3 -B project/benchmark.py ;;
  compare)
    if ! mysql -uroot -e "SELECT 1" &>/dev/null; then bash "$WOW_ENV/databases.sh" start 9>&-; fi
    bash project/postgres.sh ready
    exec python3 -B project/compare/run.py "${@:2}" ;;
  postgres) bash project/postgres.sh "${2:-create}" ;;
  setup|build)
    before=$(free_bytes)
    begin=$(date +%s%N)
    "$1"
    printf '{"seconds":%s,"free_bytes_delta":%s}\n' \
      "$((($(date +%s%N) - begin) / 1000000))e-3" "$(($(free_bytes) - before))" | tee "$AC/stack/$1.json" ;;
  start|stop|status|report)
    source project/status/logging.env
    exec python3 -B project/stack.py "$@" ;;
  waits)
    source project/status/logging.env
    trap 'python3 -B project/stack.py stop' EXIT
    python3 -B project/stack.py start 0
    bash project/waits/test.sh "${@:2}" ;;
  *) echo "usage: $0 investigate --help|benchmark characters|integrity characters|faults characters|waits|compare auth|postgres create|reset|check|setup|build|start [bots] [--auth mysql|postgres] [--benchmark] [--console]|sample|status|stop|report" >&2; exit 2 ;;
esac
