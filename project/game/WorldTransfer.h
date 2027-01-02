#pragma once

#include "../database/Timing.h"
#include "DatabaseEnv.h"
#include "Player.h"
#include "WorldSession.h"
#include <functional>
#include <vector>

namespace Acore
{
    // Scoped to a single world-thread handler. The database worker only runs
    // SQL. The handler publishes the queued effects before returning, while
    // its players and auction entries are still valid.
    class WorldTransfer final : public Transaction<CharacterDatabaseConnection>
    {
    public:
        // The inventory routines merge and delete Item objects. Persist dirty
        // state first so a rejected move can discard the whole object graph
        // without an inverse move or a logout save of speculative ownership.
        static bool Checkpoint(Player* first, Player* second = nullptr)
        {
            auto transaction = CharacterDatabase.BeginTransaction();
            for (Player* player : { first, second })
            {
                if (!player)
                    continue;
                if (!player->IsInWorld() || player->IsBeingTeleported() || player->GetSession()->NeedsTransferReload())
                    return false;
            }
            first->SaveToDB(transaction, false, false);
            if (second)
                second->SaveToDB(transaction, false, false);

            return DatabaseTiming::Wait(CharacterDatabase.AsyncCommitTransaction(transaction).m_future, "_characters");
        }

        static void AfterCommit(CharacterDatabaseTransaction const& transaction, std::function<void()> action)
        {
            if (auto* transfer = dynamic_cast<WorldTransfer*>(transaction.get()))
                transfer->_pending.push_back(std::move(action));
            else
                action();
        }

        void Publish()
        {
            auto pending = std::move(_pending);
            for (auto& action : pending)
                action();
        }

    private:
        std::vector<std::function<void()>> _pending;
    };
}
