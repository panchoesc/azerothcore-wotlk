#ifndef PROJECT_GAME_PENDING_TRANSFERS_H
#define PROJECT_GAME_PENDING_TRANSFERS_H

#include "DatabaseEnv.h"
#include <functional>
#include <initializer_list>
#include <list>
#include <vector>

class Player;
class WorldSession;

namespace Acore
{
    // Shared state that a second change must not touch before the outcome of the first one is known.
    struct TransferResource
    {
        enum class Kind : uint8 { None, Guild, Auction };

        Kind Type = Kind::None;
        uint32 Id = 0;

        bool operator==(TransferResource const&) const = default;
    };

    // Commits that the world has submitted and not seen finish. The players involved stay in the world, but their
    // sessions handle no packets, save nothing and do not log out until the result arrives. World thread only,
    // except for the read of WorldSession::TransferPending, which cannot change while maps update.
    class PendingTransfers
    {
    public:
        using Completion = std::function<void(TransactionResult)>;

        static PendingTransfers& Instance();

        // Queue the commit and lock the players. If there is a checkpoint, it commits first, and a failed checkpoint
        // rejects the transfer. The completion must find its players, guild or auction again.
        void Submit(std::initializer_list<Player*> players, CharacterDatabaseTransaction checkpoint,
            CharacterDatabaseTransaction transfer, Completion complete, TransferResource resource = {});

        [[nodiscard]] bool Busy(TransferResource resource) const;

        // Publish every finished commit. Runs while no map updates.
        void Update();

        // Block until the transfers of a session, or all of them, are finished. Only for shutdown and for deleting an
        // account, which cannot leave a player behind.
        void Finish(WorldSession const* session);
        void FinishAll();

    private:
        struct Transfer
        {
            TransactionFuture Result;
            std::vector<WorldSession*> Sessions;
            Completion Complete;
            TransferResource Locked;
        };

        using Transfers = std::list<Transfer>;

        void Publish(Transfers::iterator transfer);

        Transfers _transfers;
    };
}
#endif
