"""Sample a running --benchmark realm once every ten seconds for fifteen minutes."""
import json
import time

import stack


def main():
    state = json.loads(stack.STATE.read_text())
    if not (state.get("benchmark") and state.get("baseline_time") and not state.get("stopped")):
        raise SystemExit("Start a benchmark realm first")
    target = state["requested"]
    failures = 0
    begin = time.monotonic()
    with (stack.LIVE / "counts").open("x", buffering=1) as log:
        for index in range(91):
            time.sleep(max(0, begin + 10 * index - time.monotonic()))
            if not all(stack.health(state).values()):
                raise SystemExit("Server lost during observation")
            online = len(stack.bots())
            print(time.time(), online, file=log)
            if online != target:
                failures += 1
    print(f"{91 - failures}/91 samples reached {target} bots")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
