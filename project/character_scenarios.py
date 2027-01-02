"""Additional synthetic driver actions. Preserve the original comparison trace unchanged."""
from copy import deepcopy

from character_ledger import Action, EXPIRES, STACK, audit, fixture, instance, mail


def extra_actions():
    rows = fixture()
    characters = rows["characters"]
    inventory = rows["character_inventory"]
    items = rows["item_instance"]
    letters = rows["mail"]
    attachments = rows["mail_items"]
    bank = rows["guild_bank_item"]
    copper, quantities = audit(rows)

    def find(table, key):
        return next(row for row in table if row[0] == key)

    def record(name, *batch, sink=0, created=0):
        nonlocal copper
        copper -= sink
        quantities[STACK] += created
        if audit(rows) != (copper, quantities):
            raise ValueError(f"Independent balance failed before {name}")
        return Action(name, list(batch), deepcopy(rows), sink)

    # Postage per attachment, no money created by an unpaid COD price.
    characters[0][5] -= 60
    letters.append([10, 1, 2, 0, 300, 1])
    send = [("UDP_CHAR_MONEY", 99940, 1), mail(10, 1, 2, 0, cod=300)]
    for item in (100, 101):
        inventory.remove(find(inventory, item))
        find(items, item)[2] = 2
        attachments.append([item, 10, 2])
        send += [("DEL_CHAR_INVENTORY_BY_ITEM", item), ("UPD_ITEM_OWNER", 2, item),
                 ("INS_MAIL_ITEM", 10, item, 2)]
    yield record("mail.cod.multiple", *send, sink=60)

    characters[1][5] -= 300
    find(letters, 10)[4] = 0
    letters.append([11, 2, 1, 300, 0, 0])
    attachments.remove(find(attachments, 100))
    inventory.append([100, 2, 0, 31])
    yield record("mail.cod.partial", ("UDP_CHAR_MONEY", 99700, 2), mail(11, 2, 1, 300, 0),
                 ("UPD_MAIL", 1, EXPIRES, 0, 0, 0, 0, 10), ("DEL_MAIL_ITEM", 100),
                 ("REP_INVENTORY_ITEM", 2, 0, 31, 100))
    find(letters, 10)[1:3] = [2, 1]
    find(attachments, 101)[2] = 1
    find(items, 101)[2] = 1
    yield record("mail.return", ("UPD_MAIL_RETURNED", 2, 1, EXPIRES, 0, 2, 10),
                 ("UPD_MAIL_ITEM_RECEIVER", 1, 101), ("UPD_ITEM_OWNER", 1, 101))
    letters.remove(find(letters, 10))
    attachments.remove(find(attachments, 101))
    inventory.append([101, 1, 0, 24])
    yield record("mail.collect_return", ("DEL_MAIL_ITEM", 101), ("DEL_MAIL_BY_ID", 10),
                 ("REP_INVENTORY_ITEM", 1, 0, 24, 101))
    letters.remove(find(letters, 11))
    characters[0][5] += 300
    yield record("mail.cod.proceeds", ("DEL_MAIL_BY_ID", 11), ("UDP_CHAR_MONEY", 100240, 1))
    find(letters, 1)[1:3] = [4, 1]
    find(attachments, 500)[2] = 1
    find(items, 500)[2] = 1
    yield record("mail.expiry_return", ("UPD_MAIL_RETURNED", 4, 1, EXPIRES, 0, 2, 1),
                 ("UPD_MAIL_ITEM_RECEIVER", 1, 500), ("UPD_ITEM_OWNER", 1, 500))

    # Explicit auction ledger. A bought-out listing returns its deposit, less the 5% fee.
    for auction, end in enumerate(("cancel", "expiry", "buyout"), 10):
        inventory.remove(find(inventory, 102))
        characters[0][5] -= 10
        rows["auctionhouse"].append([auction, 102, 1, 0, 0, 10])
        yield record("auction.list." + end, ("DEL_CHAR_INVENTORY_BY_ITEM", 102),
                     ("UDP_CHAR_MONEY_ACCUMULATIVE", -10, 1),
                     ("INS_AUCTION", auction, 1, 102, 1, 2000, EXPIRES, 0, 0, 1000, 10))
        if end != "buyout":
            rows["auctionhouse"].pop()
            inventory.append([102, 1, 0, 25])
            yield record("auction." + end + ".reclaim", ("DEL_AUCTION", auction),
                         ("REP_INVENTORY_ITEM", 1, 0, 25, 102), sink=10)
            continue
        characters[1][5] -= 1000
        rows["auctionhouse"][-1][3:5] = [2, 1000]
        yield record("auction.initial_bid", ("UDP_CHAR_MONEY", 98700, 2), ("UPD_AUCTION_BID", 2, 1000, auction))
        characters[2][5] -= 1300
        rows["auctionhouse"][-1][3:5] = [3, 1300]
        letters.append([12, 1, 2, 1000, 0, 0])
        yield record("auction.outbid", ("UDP_CHAR_MONEY", 98700, 3), ("UPD_AUCTION_BID", 3, 1300, auction),
                     mail(12, 1, 2, 1000, 0))
        letters.pop()
        characters[1][5] += 1000
        yield record("auction.refund", ("DEL_MAIL_BY_ID", 12), ("UDP_CHAR_MONEY", 99700, 2))
        characters[2][5] -= 700
        rows["auctionhouse"].pop()
        find(items, 102)[2] = 3
        letters.extend([[13, 1, 3, 0, 0, 1], [14, 3, 1, 1910, 0, 0]])
        attachments.append([102, 13, 3])
        yield record("auction.buyout", ("UDP_CHAR_MONEY", 98000, 3), ("DEL_AUCTION", auction),
                     mail(13, 1, 3, 0), ("INS_MAIL_ITEM", 13, 102, 3), ("UPD_ITEM_OWNER", 3, 102),
                     mail(14, 3, 1, 1910, 0), sink=100)
        characters[0][5] += 1910
        letters.pop()
        yield record("auction.proceeds", ("DEL_MAIL_BY_ID", 14), ("UDP_CHAR_MONEY", 102120, 1))

    bank[0][3] = 2
    yield record("bank.move", ("DEL_GUILD_BANK_ITEM", 1, 0, 0), ("INS_GUILD_BANK_ITEM", 1, 0, 2, 502))
    items.append([300, STACK, 1, 20])
    inventory.append([300, 1, 0, 23])
    yield record("inventory.loot", instance(300, 1, 20), ("REP_INVENTORY_ITEM", 1, 0, 23, 300), created=20)
    for slot in (39, 23):
        find(inventory, 300)[3] = slot
        yield record("inventory.personal_bank." + ("deposit" if slot == 39 else "withdraw"),
                     ("REP_INVENTORY_ITEM", 1, 0, slot, 300))

    # Synthetic bidirectional trade. Cancellation and disconnect use rollback injections.
    characters[0][5] -= 50
    characters[1][5] += 50
    find(items, 300)[2] = 2
    find(items, 200)[2] = 1
    find(inventory, 300)[1] = 2
    find(inventory, 200)[1] = 1
    yield record("trade.swap", ("UDP_CHAR_MONEY", 102070, 1), ("UDP_CHAR_MONEY", 99750, 2),
                 ("DEL_CHAR_INVENTORY_BY_ITEM", 300), ("DEL_CHAR_INVENTORY_BY_ITEM", 200),
                 ("UPD_ITEM_OWNER", 2, 300), ("UPD_ITEM_OWNER", 1, 200),
                 ("REP_INVENTORY_ITEM", 2, 0, 23, 300), ("REP_INVENTORY_ITEM", 1, 0, 23, 200))
