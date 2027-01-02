// Live probe: hold the characters queue back and check that the world keeps running and every transfer finishes.
// Needs a local test realm with 0 bots. Run it with project/waits/test.sh.
package waits

import (
	"context"
	"database/sql"
	"encoding/binary"
	"fmt"
	"os"
	"sync/atomic"
	"testing"
	"time"

	_ "github.com/go-sql-driver/mysql"

	"github.com/azerothcore/AzerothGhost/client"
	"github.com/azerothcore/AzerothGhost/e2e/e2eharness"
)

const (
	guildEvent         uint16 = 0x092
	queryTime          uint16 = 0x1CE
	queryTimeResponse  uint16 = 0x1CF
	mailTakeMoney      uint16 = 0x245
	mailTakeItem       uint16 = 0x246
	mailResult         uint16 = 0x239
	auctionSell        uint16 = 0x256
	auctionBid         uint16 = 0x25A
	auctionResult      uint16 = 0x25B
	linen              uint32 = 2589
	auctioneer         uint32 = 8670
	guildVault         uint32 = 187290
	finishAfterRelease        = 5 * time.Second
)

func setting(name string, fallback time.Duration) time.Duration {
	value := os.Getenv(name)
	if value == "" {
		return fallback
	}
	d, err := time.ParseDuration(value)
	if err != nil {
		panic(name + ": " + err.Error())
	}
	return d
}

func holdTime() time.Duration { return setting("WOW_WAITS_HOLD", 10*time.Second) }

// The longest time that the world may stand still.
func worldGapAllowed() time.Duration { return setting("WOW_WAITS_MAX_GAP", time.Second) }

func words(values ...any) []byte {
	var data []byte
	for _, v := range values {
		switch v := v.(type) {
		case uint32:
			data = binary.LittleEndian.AppendUint32(data, v)
		case uint64:
			data = binary.LittleEndian.AppendUint64(data, v)
		default:
			panic(fmt.Sprintf("unsupported %T", v))
		}
	}
	return data
}

func send(t *testing.T, b *e2eharness.ScenarioBot, opcode uint16, data []byte) {
	t.Helper()
	if err := b.World.SendPacketRaw(opcode, data); err != nil {
		t.Fatalf("send 0x%X: %v", opcode, err)
	}
}

// signal reports the time of the first packet that matches, from now on.
func signal(w *client.WorldClient, opcode uint16, match func([]byte) bool) (<-chan time.Time, func()) {
	seen := make(chan time.Time, 1)
	cancel := w.AddPacketHook(func(op uint16, data []byte) {
		if op == opcode && match(data) {
			select {
			case seen <- time.Now():
			default:
			}
		}
	})
	return seen, cancel
}

func value(t *testing.T, db *sql.DB, query string, args ...any) int64 {
	t.Helper()
	var result sql.NullInt64
	if err := db.QueryRow(query, args...).Scan(&result); err != nil {
		t.Fatalf("%s: %v", query, err)
	}
	return result.Int64
}

func eventually(t *testing.T, what string, check func() bool) {
	t.Helper()
	for deadline := time.Now().Add(10 * time.Second); time.Now().Before(deadline); time.Sleep(50 * time.Millisecond) {
		if check() {
			return
		}
	}
	t.Fatalf("not true after 10 s: %s", what)
}

// held locks the characters table, so that the next queued write stops the queue, and runs the action. With first set,
// the queue is already stuck by then, as it is behind a long backlog.
// The world must answer the probe throughout, and done must fire only after the release.
func held(t *testing.T, probe *e2eharness.ScenarioBot, first bool, action func(), done func() (<-chan time.Time, func())) {
	t.Helper()
	ctx := context.Background()
	lock, err := probe.CharDB.Conn(ctx)
	if err != nil {
		t.Fatal(err)
	}
	defer lock.Close()
	if _, err := lock.ExecContext(ctx, "LOCK TABLES characters READ"); err != nil {
		t.Fatal(err)
	}
	unlock := func() {
		if _, err := lock.ExecContext(ctx, "UNLOCK TABLES"); err != nil {
			t.Fatal(err)
		}
	}
	released := false
	defer func() {
		if !released {
			unlock()
		}
	}()

	// The world loop answers this. Its longest silence is the longest time that the world stood still.
	var last, longest atomic.Int64
	last.Store(time.Now().UnixNano())
	cancel := probe.World.AddPacketHook(func(op uint16, _ []byte) {
		if op == queryTimeResponse {
			now := time.Now().UnixNano()
			if gap := now - last.Swap(now); gap > longest.Load() {
				longest.Store(gap)
			}
		}
	})
	defer cancel()
	stop := make(chan struct{})
	defer close(stop)
	go func() {
		for {
			select {
			case <-stop:
				return
			case <-time.After(50 * time.Millisecond):
				_ = probe.World.SendPacketRaw(queryTime, nil)
			}
		}
	}()

	if first {
		// A plain save is the write that the queue gets stuck on. Without it, the action's own first write is.
		if err := probe.World.SendGMCommand(".save"); err != nil {
			t.Fatal(err)
		}
		time.Sleep(500 * time.Millisecond)
	}
	seen, undo := done()
	defer undo()
	action()
	select {
	case <-seen:
		t.Error("finished before the commit")
	case <-time.After(holdTime()):
	}
	gap := time.Duration(max(longest.Load(), time.Now().UnixNano()-last.Load()))
	unlock()
	released = true
	release := time.Now()
	t.Logf("RESULT %s: world still for at most %d ms while the queue was held for %s",
		t.Name(), gap.Milliseconds(), holdTime())
	if gap > worldGapAllowed() {
		t.Errorf("the world stood still for %s", gap)
	}
	select {
	case at := <-seen:
		t.Logf("RESULT %s: finished %d ms after the release", t.Name(), at.Sub(release).Milliseconds())
	case <-time.After(finishAfterRelease + holdTime()):
		t.Fatal("never finished after the release")
	}
}

func money(t *testing.T, b *e2eharness.ScenarioBot) int64 {
	return value(t, b.CharDB, "SELECT money FROM characters WHERE guid=?", uint32(b.GUID))
}

func linenOf(t *testing.T, b *e2eharness.ScenarioBot) int64 {
	return value(t, b.CharDB, `SELECT SUM(i.count) FROM character_inventory c JOIN item_instance i ON i.guid=c.item
		WHERE c.guid=? AND i.itemEntry=?`, uint32(b.GUID), linen)
}

func mailWith(t *testing.T, b *e2eharness.ScenarioBot, condition string) uint32 {
	query := "SELECT MAX(id) FROM mail WHERE receiver=? AND " + condition
	eventually(t, "mail arrived: "+condition, func() bool { return value(t, b.CharDB, query, uint32(b.GUID)) != 0 })
	return uint32(value(t, b.CharDB, query, uint32(b.GUID)))
}

func TestTransfersWhileTheQueueIsHeld(t *testing.T) {
	bots := e2eharness.NewScenario(t, e2eharness.ScenarioOpts{Prefix: "Wait", Count: 4, Level: 20})
	a, b, late, probe := bots[0], bots[1], bots[2], bots[3]
	pad := e2eharness.PackagePad(t)
	for i, bot := range bots {
		bot.Teleport(t, pad.X+float32(i), pad.Y, pad.Z, pad.Map)
		bot.CombatStop(t)
		bot.SetMoney(t, 5_000_000)
	}
	reply := func(w *client.WorldClient, opcode uint16, match func([]byte) bool) func() (<-chan time.Time, func()) {
		return func() (<-chan time.Time, func()) { return signal(w, opcode, match) }
	}
	tradeDone := func(data []byte) bool {
		info, err := client.ParseTradeStatus(data)
		return err == nil && info.Status == client.TradeStatusTradeComplete
	}
	// Opens a trade of 1 linen and 5000 copper from a to b and returns what accepts it.
	trade := func(t *testing.T) func() {
		bag, slot := a.AddItemWait(t, linen, 1)
		a.Save(t)
		eventually(t, "linen saved", func() bool { return linenOf(t, a) > 0 })
		var version atomic.Uint32
		version.Store(1)
		cancel := b.World.AddPacketHook(func(op uint16, data []byte) {
			if op == client.SmsgTradeStatusExt && len(data) >= 13 && data[0] == 1 {
				version.Store(binary.LittleEndian.Uint32(data[9:]))
			}
		})
		e2eharness.OpenTrade(t, a, b)
		a.SetTradeItem(t, 0, bag, slot)
		a.SetTradeGold(t, 5000)
		eventually(t, "b sees both offers", func() bool { return version.Load() >= 3 })
		cancel()
		return func() {
			send(t, a, client.CmsgAcceptTrade, words(uint32(1)))
			send(t, b, client.CmsgAcceptTrade, words(version.Load()))
		}
	}
	type holding struct{ gold, linen int64 }
	have := func(t *testing.T, bot *e2eharness.ScenarioBot) holding {
		return holding{money(t, bot), linenOf(t, bot)}
	}
	expect := func(t *testing.T, bot *e2eharness.ScenarioBot, want holding) {
		t.Helper()
		if got := have(t, bot); got != want {
			t.Errorf("saved %+v, want %+v", got, want)
		}
	}

	// A login reads the character and marks it online. A stuck queue can stop it before either of them.
	for name, first := range map[string]bool{"Login": true, "LoginOnlineFlag": false} {
		t.Run(name, func(t *testing.T) {
			if err := late.World.SendLogout(); err != nil {
				t.Fatal(err)
			}
			if err := late.World.WaitForLogout(30 * time.Second); err != nil {
				t.Fatal(err)
			}
			eventually(t, "logout saved", func() bool {
				return value(t, late.CharDB, "SELECT online FROM characters WHERE guid=?", uint32(late.GUID)) == 0
			})

			held(t, probe, first, func() {
				if err := late.World.LoginCharacter(late.GUID); err != nil {
					t.Fatal(err)
				}
			}, reply(late.World, 0x236, func([]byte) bool { return true })) // SMSG_LOGIN_VERIFY_WORLD
			if value(t, late.CharDB, "SELECT online FROM characters WHERE guid=?", uint32(late.GUID)) != 1 {
				t.Error("not marked online")
			}
		})
	}

	t.Run("Trade", func(t *testing.T) {
		accept := trade(t)
		fromA, fromB := have(t, a), have(t, b)
		held(t, probe, true, accept, reply(b.World, client.SmsgTradeStatus, tradeDone))
		expect(t, a, holding{fromA.gold - 5000, fromA.linen - 1})
		expect(t, b, holding{fromB.gold + 5000, fromB.linen + 1})
	})

	for _, kind := range []string{"Money", "Item"} {
		t.Run("Mail"+kind, func(t *testing.T) {
			var opcode uint16
			var body []byte
			before := have(t, a)
			if kind == "Money" {
				a.GM(t, fmt.Sprintf(`.send money %s "gold" "text" 777`, a.Name))
				opcode, body = mailTakeMoney, words(a.GUID, mailWith(t, a, "money=777"))
				before.gold += 777
			} else {
				a.GM(t, fmt.Sprintf(`.send items %s "item" "text" %d:3`, a.Name, linen))
				id := mailWith(t, a, "subject='item'")
				item := value(t, a.CharDB, "SELECT item_guid FROM mail_items WHERE mail_id=?", id)
				opcode, body = mailTakeItem, words(a.GUID, id, uint32(item))
				before.linen += 3
			}
			time.Sleep(time.Second) // the mail is delivered to the player after its commit
			held(t, probe, true, func() {
				send(t, a, opcode, body)
				send(t, a, opcode, body) // a second click must not take it twice
			}, reply(a.World, mailResult, func(data []byte) bool {
				return len(data) >= 12 && binary.LittleEndian.Uint32(data[8:]) == 0
			}))
			a.Save(t)
			time.Sleep(time.Second)
			expect(t, a, before)
		})
	}

	t.Run("AuctionBid", func(t *testing.T) {
		npc := a.Spawn(t, auctioneer, 10*time.Second)
		b.WaitUnit(t, auctioneer, 10*time.Second)
		a.AddItemWait(t, linen, 7)
		a.Save(t)
		var item int64
		eventually(t, "stack saved", func() bool {
			item = value(t, a.CharDB, `SELECT MAX(i.guid) FROM character_inventory c JOIN item_instance i ON i.guid=c.item
				WHERE c.guid=? AND i.itemEntry=?`, uint32(a.GUID), linen)
			return item != 0
		})
		count := uint32(value(t, a.CharDB, "SELECT count FROM item_instance WHERE guid=?", item))
		send(t, a, auctionSell, words(npc, uint32(1), 0x4000000000000000|uint64(item), count, uint32(1000), uint32(90000),
			uint32(720)))
		var auction uint32
		eventually(t, "auction created", func() bool {
			auction = uint32(value(t, a.CharDB, "SELECT MAX(id) FROM auctionhouse WHERE itemowner=?", uint32(a.GUID)))
			return auction != 0
		})
		before := have(t, b)
		accepted := func(data []byte) bool {
			return len(data) >= 12 && binary.LittleEndian.Uint32(data[8:]) == 0
		}
		held(t, probe, true, func() {
			send(t, b, auctionBid, words(npc, auction, uint32(2000)))
			send(t, a, queryTime, nil)
		}, reply(b.World, auctionResult, accepted))
		expect(t, b, holding{before.gold - 2000, before.linen})
		if got := value(t, b.CharDB, "SELECT lastbid FROM auctionhouse WHERE id=? AND buyguid=?", auction,
			uint32(b.GUID)); got != 2000 {
			t.Errorf("saved bid %d, want 2000", got)
		}
	})

	t.Run("GuildBank", func(t *testing.T) {
		name := e2eharness.UniqueGuildName("Waits")
		a.GM(t, fmt.Sprintf(`.guild create %s "%s"`, a.Name, name))
		var guild int64
		eventually(t, "guild created", func() bool {
			guild = value(t, a.CharDB, "SELECT MAX(guildid) FROM guild WHERE leaderguid=?", uint32(a.GUID))
			return guild != 0
		})
		a.GM(t, fmt.Sprintf(".gobject add temp %d 300", guildVault))
		vault := a.WaitGameObject(t, guildVault, 10*time.Second)
		check := func(err error) {
			t.Helper()
			if err != nil {
				t.Fatal(err)
			}
		}
		check(a.World.SendGuildBankBuyTab(vault, 0))
		eventually(t, "tab bought", func() bool {
			return value(t, a.CharDB, "SELECT COUNT(*) FROM guild_bank_tab WHERE guildid=?", guild) == 1
		})
		a.AddItemWait(t, linen, 1)
		a.Save(t)
		time.Sleep(time.Second)
		before := have(t, a)
		var bag, slot, stack int64
		row := a.CharDB.QueryRow(`SELECT c.bag, c.slot, i.count FROM character_inventory c JOIN item_instance i
			ON i.guid=c.item WHERE c.guid=? AND i.itemEntry=? AND c.bag=0 LIMIT 1`, uint32(a.GUID), linen)
		check(row.Scan(&bag, &slot, &stack))
		// The server sends bank changes to members who opened the bank.
		check(a.World.SendGuildBankerActivate(vault, true))
		time.Sleep(time.Second)

		t.Run("Deposit", func(t *testing.T) {
			held(t, probe, true, func() { check(a.World.SendGuildBankDepositMoney(vault, 3000)) },
				reply(a.World, guildEvent, func([]byte) bool { return true }))
			before.gold -= 3000
			expect(t, a, before)
			if got := value(t, a.CharDB, "SELECT BankMoney FROM guild WHERE guildid=?", guild); got != 3000 {
				t.Errorf("bank holds %d, want 3000", got)
			}
		})
		t.Run("MoveItem", func(t *testing.T) {
			held(t, probe, true, func() {
				check(a.World.SendGuildBankDepositItem(vault, 0, 0, 255, uint8(slot), linen, uint32(stack)))
			}, reply(a.World, client.SmsgGuildBankList, func([]byte) bool { return true }))
			before.linen -= stack
			expect(t, a, before)
			if got := value(t, a.CharDB, `SELECT SUM(i.count) FROM guild_bank_item g JOIN item_instance i
				ON i.guid=g.item_guid WHERE g.guildid=?`, guild); got != stack {
				t.Errorf("bank holds %d linen, want %d", got, stack)
			}
		})
	})

	// Last, because a does not come back. The trade must still be saved for both of them.
	t.Run("TradeThenDisconnect", func(t *testing.T) {
		accept := trade(t)
		fromA, fromB := have(t, a), have(t, b)
		held(t, probe, true, func() {
			accept()
			time.Sleep(time.Second)
			a.World.Close()
		}, reply(b.World, client.SmsgTradeStatus, tradeDone))
		expect(t, b, holding{fromB.gold + 5000, fromB.linen + 1})
		eventually(t, "a was saved and left", func() bool {
			return have(t, a) == holding{fromA.gold - 5000, fromA.linen - 1}
		})
	})
}
