"""Synthetic character assets. Expectations are computed before invoking either driver."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json

# Columns under test. Keep constraints, collations and defaults in the engine's schema.
COLUMNS = {
    "characters": "guid account name level xp money online",
    "character_inventory": "item guid bag slot",
    "item_instance": "guid itemEntry owner_guid count",
    "guild": "guildid BankMoney",
    "guild_member": "guildid guid rank",
    "guild_bank_item": "item_guid guildid TabId SlotId",
    "mail": "id sender receiver money cod has_items",
    "mail_items": "item_guid mail_id receiver",
    "auctionhouse": "id itemguid itemowner buyguid lastbid deposit",
    "character_queststatus": "guid quest status",
    "character_pet": "id owner entry level",
    "character_spell": "guid spell specMask",
    "character_spell_cooldown": "guid spell time categoryEnd",
}
EXPIRES = 2100000000
STACK = 2589
BAG = 4500
SEED = 16


def snapshot(rows):
    return {key: sorted(list(row) for row in values) for key, values in rows.items()}


def digest(rows):
    return sha256(json.dumps(snapshot(rows), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fixture():
    data = {name: [] for name in COLUMNS}
    for guid, name, level in [(1, "Amber", 30), (2, "Birch", 30), (3, "Cedar", 1), (4, "Dahlia", 80)]:
        data["characters"].append([guid, 100 + guid, name, level, 0, 100000, 0])
    data["guild"] = [[1, 25000]]
    data["guild_member"] = [[1, guid, 0 if guid == 1 else 1] for guid in (1, 2, 4)]

    def place(item, owner, slot, count=1, bag=0, entry=STACK):
        data["item_instance"].append([item, entry, owner, count])
        data["character_inventory"].append([item, owner, bag, slot])

    for owner in (1, 2):
        for slot in range(23, 31):
            place(owner * 100 + slot - 23, owner, slot, 10)
    # Backpack, bank, four equipped bags and seven bank bags with sixteen slots each.
    for slot in range(23, 67):
        place(1000 + slot, 4, slot, 20)
    for slot in (*range(19, 23), *range(67, 74)):
        place(1000 + slot, 4, slot, entry=BAG)
        for sub in range(16):
            place(10000 + 16 * slot + sub, 4, sub, 20, 1000 + slot)
    data["item_instance"].extend([[500, STACK, 4, 5], [501, STACK, 4, 8], [502, STACK, 0, 7]])
    data["mail"] = [[1, 1, 4, 100, 0, 1]]
    data["mail_items"] = [[500, 1, 4]]
    data["auctionhouse"] = [[1, 501, 4, 2, 123, 10]]
    data["guild_bank_item"] = [[502, 1, 0, 0]]
    for owner, count in ((1, 5), (2, 5), (4, 25)):
        data["character_pet"].append([owner, owner, 416, 10])
        data["character_queststatus"].extend([owner, q, 1] for q in range(1, count + 1))
        data["character_spell"].extend([owner, spell, 1] for spell in range(100, 100 + count * 4))
        data["character_spell_cooldown"].extend([owner, spell, EXPIRES, 0] for spell in range(100, 100 + count))
    return data


def reconcile(expected, actual):
    for table, rows in expected.items():
        diff = Counter(map(tuple, rows))
        diff.subtract(map(tuple, actual[table]))
        if changes := [(row, count) for row, count in diff.items() if count]:
            raise ValueError(f"{table} expected minus actual {changes[:3]}")
    audit(actual)


def audit(rows):
    characters = {r[0] for r in rows["characters"]}
    guilds = {r[0] for r in rows["guild"]}
    if any(not 0 <= r[5] <= 0x7FFFFFFE for r in rows["characters"]):
        raise ValueError("Invalid character copper")
    if any(r[1] not in guilds for r in rows["guild_bank_item"]):
        raise ValueError("Unknown guild")
    bank_slots = [tuple(r[1:]) for r in rows["guild_bank_item"]]
    if len(set(bank_slots)) != len(bank_slots):
        raise ValueError("Duplicate bank slot")
    owners = {r[0]: r[2] for r in rows["item_instance"]}
    bags = {r[0] for r in rows["item_instance"] if r[1] == BAG}
    if len(owners) != len(rows["item_instance"]) or not set(owners.values()) <= characters | {0}:
        raise ValueError("Duplicate instance or unknown owner")
    inventory = {r[0]: r[1] for r in rows["character_inventory"]}
    mail = {r[0]: r[2] for r in rows["mail"]}
    seen = set()
    slots = set()
    for item, owner, bag, slot in rows["character_inventory"]:
        location = (owner, bag, slot)
        if (location in slots or owner not in characters or
                (bag and (bag not in bags or bag == item or inventory.get(bag) != owner or not 0 <= slot < 16))):
            raise ValueError(f"Invalid inventory location {location}")
        slots.add(location)
    for item, letter, receiver in rows["mail_items"]:
        if mail.get(letter) != receiver:
            raise ValueError(f"Missing or misdirected mail {letter} for {item}")
    locations = [(r[0], r[1]) for r in rows["character_inventory"]]
    locations += [(r[0], r[2]) for r in rows["mail_items"]]
    locations += [(r[1], r[2]) for r in rows["auctionhouse"]]
    locations += [(r[0], 0) for r in rows["guild_bank_item"]]
    for item, owner in locations:
        if item in seen or owners.get(item) != owner:
            raise ValueError(f"Duplicate, missing or misdirected item {item}")
        seen.add(item)
    if seen != owners.keys():
        raise ValueError(f"Unplaced items {seen ^ owners.keys()}")
    units = Counter()
    for item, entry, _, count in rows["item_instance"]:
        if not 0 < count <= (1 if entry == BAG else 20):
            raise ValueError(f"Bad stack {item}")
        units[entry] += count
    # Unpaid COD is a price. A live bid and a refundable deposit are escrow.
    copper = sum(r[5] for r in rows["characters"]) + sum(r[1] for r in rows["guild"])
    copper += sum(r[3] for r in rows["mail"]) + sum(r[4] + r[5] for r in rows["auctionhouse"])
    return copper, units


@dataclass
class Action:
    name: str
    statements: list
    after: dict
    sink: int


def instance(item, owner, count):
    return ("REP_ITEM_INSTANCE", STACK, owner, 0, 0, count, 0, "", 0, "", 0, 0, 0, "", item)


def mail(letter, sender, receiver, money, attachments=1, cod=0):
    return ("INS_MAIL", letter, 0, 41, 0, sender, receiver, "test", "", attachments, EXPIRES, 0, money, cod, 0)


def actions():
    """A deterministic trace. Model each transfer separately from its statement batch."""
    data = fixture()
    chars = data["characters"]
    inventory = data["character_inventory"]
    items = data["item_instance"]
    before = audit(data)

    def row(table, key):
        return next(r for r in table if r[0] == key)

    def step(name, *statements, sink=0):
        nonlocal before
        copper, units = audit(data)
        if (copper + sink, units) != before:
            raise ValueError(f"Unbalanced expectation for {name}")
        before = copper, units
        return Action(name, list(statements), deepcopy(data), sink)

    chars[0][5] -= 1030
    inventory.remove(row(inventory, 100))
    row(items, 100)[2] = 2
    data["mail"].append([2, 1, 2, 1000, 0, 1])
    data["mail_items"].append([100, 2, 2])
    yield step("mail.send", ("UDP_CHAR_MONEY", 98970, 1), ("DEL_CHAR_INVENTORY_BY_ITEM", 100),
               ("UPD_ITEM_OWNER", 2, 100), mail(2, 1, 2, 1000), ("INS_MAIL_ITEM", 2, 100, 2), sink=30)
    chars[1][5] += 1000
    inventory.append([100, 2, 0, 31])
    data["mail"].pop()
    data["mail_items"].pop()
    yield step("mail.collect", ("DEL_MAIL_ITEM", 100), ("DEL_MAIL_BY_ID", 2),
               ("REP_INVENTORY_ITEM", 2, 0, 31, 100), ("UDP_CHAR_MONEY", 101000, 2))

    chars[0][5] -= 10
    inventory.remove(row(inventory, 101))
    data["auctionhouse"].append([2, 101, 1, 0, 0, 10])
    yield step("auction.list", ("DEL_CHAR_INVENTORY_BY_ITEM", 101), ("UDP_CHAR_MONEY", 98960, 1),
               ("INS_AUCTION", 2, 1, 101, 1, 5000, EXPIRES, 0, 0, 1000, 10))
    chars[1][5] -= 1200
    data["auctionhouse"][-1][3:5] = [2, 1200]
    yield step("auction.bid", ("UDP_CHAR_MONEY", 99800, 2), ("UPD_AUCTION_BID", 2, 1200, 2))
    data["auctionhouse"].pop()
    data["mail"].extend([[3, 1, 2, 0, 0, 1], [4, 2, 1, 1150, 0, 0]])
    data["mail_items"].append([101, 3, 2])
    row(items, 101)[2] = 2
    yield step("auction.settle", ("DEL_AUCTION", 2), mail(3, 1, 2, 0), ("INS_MAIL_ITEM", 3, 101, 2),
               ("UPD_ITEM_OWNER", 2, 101), mail(4, 2, 1, 1150, 0), sink=60)

    chars[0][5] -= 400
    data["guild"][0][1] += 400
    inventory.remove(row(inventory, 102))
    row(items, 102)[2] = 0
    data["guild_bank_item"].append([102, 1, 0, 1])
    yield step("bank.deposit", ("UDP_CHAR_MONEY", 98560, 1), ("UPD_GUILD_BANK_MONEY", 25400, 1),
               ("DEL_CHAR_INVENTORY_BY_ITEM", 102), ("UPD_ITEM_OWNER", 0, 102),
               ("INS_GUILD_BANK_ITEM", 1, 0, 1, 102))
    data["guild_bank_item"].pop()
    data["guild"][0][1] -= 400
    chars[1][5] += 400
    row(items, 102)[2] = 2
    inventory.append([102, 2, 0, 32])
    yield step("bank.withdraw", ("UDP_CHAR_MONEY", 100200, 2), ("UPD_GUILD_BANK_MONEY", 25000, 1),
               ("DEL_GUILD_BANK_ITEM", 1, 0, 1), ("UPD_ITEM_OWNER", 2, 102),
               ("REP_INVENTORY_ITEM", 2, 0, 32, 102))

    chars[0][5] += 5
    chars[1][5] -= 5
    row(inventory, 103)[1:] = [2, 0, 23]
    row(inventory, 200)[1:] = [1, 0, 26]
    row(items, 103)[2] = 2
    row(items, 200)[2] = 1
    yield step("trade.exchange", ("UDP_CHAR_MONEY", 98565, 1), ("UDP_CHAR_MONEY", 100195, 2),
               ("DEL_CHAR_INVENTORY_BY_ITEM", 103), ("DEL_CHAR_INVENTORY_BY_ITEM", 200),
               ("UPD_ITEM_OWNER", 2, 103), ("UPD_ITEM_OWNER", 1, 200),
               ("REP_INVENTORY_ITEM", 2, 0, 23, 103), ("REP_INVENTORY_ITEM", 1, 0, 26, 200))

    row(items, 104)[3] -= 4
    items.append([300, STACK, 1, 4])
    inventory.append([300, 1, 0, 23])
    yield step("inventory.split", ("UPD_ITEM_COUNT", 6, 104), instance(300, 1, 4),
               ("REP_INVENTORY_ITEM", 1, 0, 23, 300))
    row(inventory, 300)[3] = 27
    row(inventory, 104)[3] = 23
    yield step("inventory.swap", ("REP_INVENTORY_ITEM", 1, 0, 27, 300),
               ("REP_INVENTORY_ITEM", 1, 0, 23, 104))
    row(items, 104)[3] += 4
    items.pop()
    inventory.pop()
    yield step("inventory.merge", ("DEL_CHAR_INVENTORY_BY_ITEM", 300), ("DEL_ITEM_INSTANCE", 300),
               ("UPD_ITEM_COUNT", 10, 104))
    chars[0][4] = 125
    yield step("character.save", ("UPD_XP_ACCUMULATIVE", 125, 1), ("UDP_CHAR_MONEY", 98565, 1))
    chars[0][1:3] = [0, ""]
    yield step("character.delete", ("UPD_DELETE_INFO", 1))
    chars[0][1:3] = [101, "Amber"]
    yield step("character.restore", ("UDP_RESTORE_DELETE_INFO", "Amber", 101, 1))
