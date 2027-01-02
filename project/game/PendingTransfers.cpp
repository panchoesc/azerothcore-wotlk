#include "PendingTransfers.h"
#include "../database/Timing.h"
#include "Player.h"
#include "WorldSession.h"
#include "WorldTransfer.h"
#include <algorithm>
#include <chrono>

namespace Acore
{
    bool WorldTransfer::Ready(Player const* player)
    {
        auto const* session = player->GetSession();
        return player->IsInWorld() && !player->IsBeingTeleported() && !session->NeedsTransferReload() &&
            !session->TransferPending();
    }

    CharacterDatabaseTransaction WorldTransfer::Checkpoint(std::initializer_list<Player*> players)
    {
        if (!std::all_of(players.begin(), players.end(), Ready))
            return nullptr;

        auto checkpoint = CharacterDatabase.BeginTransaction();
        for (Player* player : players)
            player->SaveToDB(checkpoint, false, false);

        return checkpoint;
    }

    PendingTransfers& PendingTransfers::Instance()
    {
        static PendingTransfers instance;
        return instance;
    }

    void PendingTransfers::Submit(std::initializer_list<Player*> players, CharacterDatabaseTransaction checkpoint,
        CharacterDatabaseTransaction transfer, Completion complete, TransferResource resource)
    {
        std::vector<WorldSession*> sessions;
        for (Player* player : players)
        {
            WorldSession* session = player->GetSession();
            ASSERT(!session->TransferPending());
            session->SetTransferPending(true);
            sessions.push_back(session);
        }

        auto commit = checkpoint ? CharacterDatabase.AsyncCommitTransactions(checkpoint, transfer)
                                 : CharacterDatabase.AsyncCommitTransaction(transfer);
        _transfers.push_back({ std::move(commit.m_future), std::move(sessions), std::move(complete), resource });
    }

    bool PendingTransfers::Busy(TransferResource resource) const
    {
        return std::any_of(_transfers.begin(), _transfers.end(),
            [&](Transfer const& transfer) { return transfer.Locked == resource; });
    }

    void PendingTransfers::Update()
    {
        for (auto next = _transfers.begin(); next != _transfers.end();)
        {
            auto current = next++;
            if (current->Result.wait_for(std::chrono::seconds(0)) == std::future_status::ready)
                Publish(current);
        }
    }

    void PendingTransfers::Finish(WorldSession const* session)
    {
        for (auto next = _transfers.begin(); next != _transfers.end();)
        {
            auto current = next++;
            auto const& sessions = current->Sessions;
            if (std::find(sessions.begin(), sessions.end(), session) != sessions.end())
                Publish(current);
        }
    }

    void PendingTransfers::FinishAll()
    {
        while (!_transfers.empty())
            Publish(_transfers.begin());
    }

    void PendingTransfers::Publish(Transfers::iterator transfer)
    {
        // Unlock before the completion runs, so that it can save, change or log out its players.
        Transfers finished;
        finished.splice(finished.begin(), _transfers, transfer);
        auto& current = finished.front();
        auto const result = DatabaseTiming::Wait(std::move(current.Result), "_characters");
        for (WorldSession* session : current.Sessions)
            session->SetTransferPending(false);

        current.Complete(result);
        for (WorldSession* session : current.Sessions)
            session->SaveAfterTransfer();
    }
}
