"""Interleave two dedicated sync connections before either can consume LAST_INSERT_ID()."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import sys
from threading import Barrier

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from character_workload import Worker, mysql, scratch


def main():
    with scratch() as db, ExitStack() as stack:
        workers = [Worker(stack, db) for _ in range(2)]
        barrier = Barrier(2, timeout=15)

        def insert(index):
            worker = workers[index]
            worker.run([("INS_RECOVERY_ITEM", index + 1, 2589, 100 + index, 1, 1, 0, 0, "", 0, 0)], mode="D")
            barrier.wait()
            worker.run([("INS_RECOVERY_ITEM_LOOT", 500 + index, 1)], mode="D")

        with ThreadPoolExecutor(2) as pool:
            list(pool.map(insert, range(2)))
        rows = mysql("SELECT r.ItemGuid,l.ItemEntry FROM recovery_item r LEFT JOIN recovery_item_loot l "
                     "ON l.RecoveryId=r.Id ORDER BY r.ItemGuid", db)
        if rows != ["100\t500", "101\t501"] or mysql("SELECT COUNT(*) FROM recovery_item_loot", db) != ["2"]:
            raise ValueError(f"Crossed or missing recovery loot: {rows}")
        print("Both recovery items retained their own loot")


if __name__ == "__main__":
    main()
