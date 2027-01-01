"""Explicit integration probe, never run in or against a timed game workload."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db_timing import measurements


def main():
    probe = Path(os.environ["AC"]) / "build/src/server/database/timing_check"
    env = {key: value for key, value in os.environ.items() if not key.startswith("WOW_")}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for enabled in (False, True):
            with (root / "worldserver.out").open("wb") as output:
                if enabled:
                    env.update(WOW_DB_TIMING="1", WOW_WORLD_TIMING="1")
                subprocess.run([probe], env=env, cwd=root, stderr=output, check=True, timeout=20)
            result = measurements(root, 0, float("inf"))
            if not enabled:
                if result["statements"] or result["world_us"]["count"]:
                    raise ValueError("Timing active without opt-in")
                continue
            update, = result["slow"]
            pool = result["pools"]["characters"]
            if (pool["queue_us"]["count"] != 2 or pool["queue_us"]["max"] < 700000 or
                    pool["wait_us"]["count"] != 1 or update["wait_us"]["characters"] < 950000 or
                    update["slowest"][0][1:] != ("characters", "adhoc") or
                    not 90 <= update["db_percent"] <= 100):
                raise ValueError(result)
            print(update, pool)


if __name__ == "__main__":
    main()
