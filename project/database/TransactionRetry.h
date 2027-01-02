#pragma once

namespace Acore
{
    // Callers retain their time/attempt limit and lock. Only the most recent
    // result authorizes another attempt, including after the first deadlock.
    template<class Retryable, class Budget, class Attempt>
    int RetryTransaction(int error, Retryable retryable, Budget available, Attempt attempt)
    {
        while (error && retryable(error) && available())
            error = attempt();
        return error;
    }
}
