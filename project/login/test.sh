#!/usr/bin/env bash
# Exercise console actions and network logins on the local test realm.
set -euo pipefail
cd "$(dirname "$0")/../.."
export AC=${AC:-$(dirname "$PWD")/ac}
source "$AC/session.sh"
live=$AC/stack/live
project/stack.sh status
python3 - "$live/run.json" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
if (state.get("auth") != "postgres" or state.get("stopped") or not state["console"] or
        state["ports"] != {"authserver": 3724, "worldserver": 18085}):
    raise SystemExit("Start the PostgreSQL test realm with --console")
PY
[[ -p $live/console ]]
binary="$AC/stack/login-check"
(cd e2e && go build -mod=readonly -o "$binary" ../project/login/check.go)
console() { timeout 5 bash -c 'echo "$1" >"$2"' _ "$1" "$live/console"; }
wait_for() {
    for ((i=0; i<30; ++i)); do
        if [[ $(python3 -B -c 'import sys; sys.path.insert(0,"project"); from realm import postgres; print(postgres(sys.argv[1]))' "$1") == "$2" ]]; then
            return
        fi
        sleep 1
    done
    echo 'Console change not visible' >&2
    return 1
}
login() { timeout 55 "$binary" "$user" "$1"; }
if [[ $# == 1 && $1 =~ ^CHECK[0-9]+$ ]]; then
    user=$1
    login allow
    exit 0
fi
user=CHECK$(date +%s)
echo "Test account $user"
console "account create $user test"
wait_for "SELECT count(*) FROM wow_auth.account WHERE username='$user'" 1
login allow
login wrong
active="SELECT count(*) FROM wow_auth.account_banned b JOIN wow_auth.account a USING(id) WHERE a.username='$user' AND b.active=1"
trap 'console "unban account $user"' EXIT
console "ban account $user 1h check"
wait_for "$active" 1
login banned
console "unban account $user"
wait_for "$active" 0
trap - EXIT
login allow
