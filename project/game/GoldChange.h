#ifndef PROJECT_GAME_GOLD_CHANGE_H
#define PROJECT_GAME_GOLD_CHANGE_H

#include "Player.h"
#include "ScriptMgr.h"
#include "World.h"
#include "WorldSession.h"
#include <algorithm>
#include <optional>

namespace Acore
{
    // Run the same hooks and caps for immediate and transaction-backed changes.
    // Leave coinage and achievement updates to the caller after validation.
    inline std::optional<uint32> GoldAfterChange(Player& player, int32 amount, bool sendError)
    {
        if (!amount)
            return player.GetMoney();

        sScriptMgr->OnPlayerMoneyChanged(&player, amount);
        uint32 const current = player.GetMoney();
        if (amount < 0)
        {
            uint32 const cost = uint32(-int64(amount));
            return current > cost ? current - cost : 0;
        }

        uint64 const next = uint64(current) + uint32(amount);
        uint32 const trialCap = sWorld->getIntConfig(CONFIG_TRIAL_MONEY_CAP);
        if (next >= MAX_MONEY_AMOUNT || (trialCap && player.GetSession()->IsTrialAccount() && next > trialCap))
        {
            if (sendError)
                player.SendEquipError(EQUIP_ERR_TOO_MUCH_GOLD, nullptr, nullptr);
            return std::nullopt;
        }

        return uint32(next);
    }

    // Publish a committed change. It is relative, because the player can gain or lose gold while the commit is queued.
    inline void PublishGold(Player& player, int64 change)
    {
        player.SetMoney(uint32(std::clamp<int64>(int64(player.GetMoney()) + change, 0, MAX_MONEY_AMOUNT)));
    }
}
#endif
