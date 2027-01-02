#!/usr/bin/env bash
# Hold the characters queue back while players log in, trade, take mail, bid and use the guild bank.
# Needs a running local test realm without bots. `project/stack.sh waits` starts and stops one.
# WOW_WAITS_HOLD changes the 10 s hold, WOW_WAITS_MAX_GAP the 1 s that the world may stand still. Example: 500ms.
set -euo pipefail
cd "$(dirname "$0")/../../e2e"
exec go test -mod=readonly -count=1 -timeout 10m -v ../project/waits/waits_test.go "$@"
