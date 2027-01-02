#include "../database/TransactionRetry.h"
#include <cassert>
#include <initializer_list>

namespace
{
    constexpr int Deadlock = 1213;
    constexpr int Rejection = 3819;
    constexpr int Unknown = 2013;

    void Check(int first, std::initializer_list<int> replies, int result, int calls)
    {
        int attempts = 0;
        int error = Acore::RetryTransaction(first,
            [](int code) { return code == Deadlock; },
            [&] { return attempts < 3; },
            [&]
            {
                assert(attempts < static_cast<int>(replies.size()));
                return replies.begin()[attempts++];
            });

        assert(error == result);
        assert(attempts == calls);
    }
}

int main()
{
    Check(0, {}, 0, 0);
    Check(Unknown, {}, Unknown, 0);
    Check(Deadlock, { 0 }, 0, 1);
    Check(Deadlock, { Rejection, 0 }, Rejection, 1);
    Check(Deadlock, { Deadlock, Unknown, 0 }, Unknown, 2);
    Check(Deadlock, { Deadlock, Deadlock, Deadlock, 0 }, Deadlock, 3);
}
