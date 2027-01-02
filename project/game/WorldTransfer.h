#ifndef PROJECT_GAME_WORLD_TRANSFER_H
#define PROJECT_GAME_WORLD_TRANSFER_H

#include "DatabaseEnv.h"
#include <functional>
#include <initializer_list>
#include <utility>
#include <vector>

class Player;

namespace Acore
{
    // A change of ownership that is published only after its commit. The handler stages the SQL and returns. The
    // queued effects run later, from PendingTransfers, so they must look up players and auctions again.
    class WorldTransfer final : public Transaction<CharacterDatabaseConnection>
    {
    public:
        // False while the player is between maps, has to be loaded again or still waits for an earlier commit.
        static bool Ready(Player const* player);

        // The inventory routines merge and delete Item objects. Save dirty state ahead of the change, so a rejected
        // move can discard the whole object graph without an inverse move or a save of speculative ownership.
        // Staging marks the items as saved: always submit the result. Null if a player is not ready.
        static CharacterDatabaseTransaction Checkpoint(std::initializer_list<Player*> players);

        static bool IsDeferred(CharacterDatabaseTransaction const& transaction)
        {
            return dynamic_cast<WorldTransfer*>(transaction.get()) != nullptr;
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
#endif
