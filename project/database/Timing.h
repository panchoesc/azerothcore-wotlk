#ifndef PROJECT_DATABASE_TIMING_H
#define PROJECT_DATABASE_TIMING_H

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <string_view>
#include <unordered_map>

namespace DatabaseTiming
{
    using Clock = std::chrono::steady_clock;
    using Micros = std::chrono::microseconds;

    inline char const* const Auth = std::getenv("WOW_AUTH_TIMING_DB");
    inline bool const Enabled = std::getenv("WOW_DB_TIMING") != nullptr;
    inline bool const MeasureUpdates = std::getenv("WOW_WORLD_TIMING") != nullptr;
    inline thread_local long long Update = 0;
    inline thread_local long long Acquisition = 0;

    inline long long Timestamp()
    {
        return std::chrono::duration_cast<Micros>(std::chrono::system_clock::now().time_since_epoch()).count();
    }

    inline long long Elapsed(Clock::time_point start)
    {
        return std::chrono::duration_cast<Micros>(Clock::now() - start).count();
    }

    // Emit only a closed set of labels. Connection strings and SQL never enter the trace.
    inline char const* Pool(std::string_view database)
    {
        if (database.ends_with("_characters"))
            return "characters";
        if (database.ends_with("_auth"))
            return "auth";
        if (database.ends_with("_world"))
            return "world";
        if (database.ends_with("_playerbots"))
            return "playerbots";

        return "other";
    }

    struct Arrival
    {
        Clock::time_point Start;
        char const* Database;
        std::size_t Depth;
    };

    // A side table keeps the opt-in measurements out of every operation's layout.
    inline std::mutex PendingLock;
    inline std::unordered_map<void const*, Arrival> Pending;

    inline void Enqueue(void const* task, std::string_view database, std::size_t depth)
    {
        std::lock_guard lock(PendingLock);
        Pending.insert_or_assign(task, Arrival{Clock::now(), Pool(database), depth});
    }

    inline void Dequeue(void const* task)
    {
        auto const now = Clock::now();
        Arrival item;
        {
            std::lock_guard lock(PendingLock);
            auto entry = Pending.extract(task);
            if (!entry)
                return;

            item = entry.mapped();
        }

        long long delay = std::chrono::duration_cast<Micros>(now - item.Start).count();
        std::fprintf(stderr, "DB_QUEUE %lld %s %lld %zu\n", Timestamp(), item.Database, delay, item.Depth);
    }

    template<class Call>
    void WorldUpdate(Call call)
    {
        if (!MeasureUpdates)
        {
            call();
            return;
        }

        Update = Timestamp();
        auto const start = Clock::now();
        call();
        std::fprintf(stderr, "WORLD_UPDATE %lld %lld\n", Update, Elapsed(start));
        Update = 0;
    }
}
#endif
