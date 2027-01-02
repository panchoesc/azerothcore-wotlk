"""Play a fresh realm with bots, stop it, then check that every item and coin has exactly one place."""
import argparse
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import investigate
import stack

PLACES = """SELECT item, guid AS owner FROM {db}.character_inventory
    UNION ALL SELECT item_guid, receiver FROM {db}.mail_items
    UNION ALL SELECT itemguid, NULL FROM {db}.auctionhouse
    UNION ALL SELECT item_guid, NULL FROM {db}.guild_bank_item"""
# Each query counts broken rows, so a healthy realm answers 0 to all of them.
AUDIT = {
    "items in two places": "SELECT COUNT(*) FROM (SELECT item FROM ({places}) p GROUP BY item HAVING COUNT(*) > 1) d",
    "items that do not exist": """SELECT COUNT(*) FROM ({places}) p LEFT JOIN {db}.item_instance i ON i.guid=p.item
        WHERE i.guid IS NULL""",
    "items with another owner": """SELECT COUNT(*) FROM {db}.character_inventory p
        JOIN {db}.item_instance i ON i.guid=p.item WHERE i.owner_guid<>p.guid""",
    "items of missing characters": """SELECT COUNT(*) FROM {db}.character_inventory p
        LEFT JOIN {db}.characters c ON c.guid=p.guid WHERE c.guid IS NULL""",
    "two items in one slot": """SELECT COUNT(*) FROM (SELECT 1 FROM {db}.character_inventory
        GROUP BY guid, bag, slot HAVING COUNT(*) > 1) d""",
    "characters with impossible gold": "SELECT COUNT(*) FROM {db}.characters WHERE money > 2147483646",
    "characters still online after the stop": "SELECT COUNT(*) FROM {db}.characters WHERE online<>0",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bots", type=int, default=20)
    parser.add_argument("--seconds", type=int, default=600)
    parser.add_argument("--standstill", type=float, default=5, help="longest world update allowed, in seconds")
    args = parser.parse_args()
    stack.start(investigate.state(), args.bots, benchmark=True, fresh=True)
    try:
        time.sleep(30)
        investigate.sample(args.seconds)
    finally:
        stack.stop(investigate.state())
    result = investigate.summarize(stack.LIVE)
    investigate.show(result)
    db = investigate.state()["trial"] + "_characters"
    problems = []
    for name, query in AUDIT.items():
        count = int(stack.sql(query.format(db=db, places=PLACES.format(db=db))))
        print(f"{name}: {count}")
        if count:
            problems.append(name)
    items = int(stack.sql(f"SELECT COUNT(*) FROM {db}.character_inventory"))
    print("items carried:", items)
    if not items:
        problems.append("no items to check")
    longest = result["world_us"]["max"] / 1e6
    if longest > args.standstill:
        problems.append(f"the world stood still for {longest:.1f} s")
    if problems:
        raise SystemExit("Failed: " + ", ".join(problems))


if __name__ == "__main__":
    main()
