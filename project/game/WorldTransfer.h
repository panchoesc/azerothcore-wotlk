#pragma once

#include "DatabaseEnv.h"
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
