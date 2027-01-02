#ifndef PROJECT_DATABASE_TIMING_H
#define PROJECT_DATABASE_TIMING_H

#include "Define.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <future>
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
    inline std::string_view const Mode = Enabled ? std::getenv("WOW_DB_TIMING") : "off";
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
    AC_DATABASE_API char const* ModulePoolLabel(std::string_view database);

    inline char const* Pool(std::string_view database)
    {
        if (database.ends_with("_characters"))
            return "characters";
        if (database.ends_with("_auth"))
            return "auth";
        if (database.ends_with("_world"))
            return "world";
        return ModulePoolLabel(database);
    }

    // Avoid a shared output lock for each event. Drain the last partial block
    // when the server joins its workers. The update timer is identical in every mode.
    struct TraceBuffer
    {
        char Data[16384];
        std::size_t Used = 0;

        void Flush()
        {
            if (Used)
                std::fwrite(Data, 1, Used, stderr);

            Used = 0;
        }

        ~TraceBuffer() { Flush(); }
    };

    struct Totals
    {
        long long Events = 0;
        long long Microseconds = 0;

        ~Totals()
        {
            std::fprintf(stderr, "DB_TOTAL %lld %lld\n", Events, Microseconds);
        }
    };

    template<typename... Args>
    inline void Trace(long long elapsed, char const* format, Args... args)
    {
        if (Mode == "memory")
        {
            static thread_local Totals totals;
            ++totals.Events;
            totals.Microseconds += elapsed;
            return;
        }

        if (Mode != "buffered")
        {
            std::fprintf(stderr, format, args...);
            return;
        }

        static thread_local TraceBuffer buffer;
        if (sizeof(buffer.Data) - buffer.Used < 256)
            buffer.Flush();

        auto const remaining = sizeof(buffer.Data) - buffer.Used;
        int const length = std::snprintf(buffer.Data + buffer.Used, remaining, format, args...);
        if (length > 0 && static_cast<std::size_t>(length) < remaining)
            buffer.Used += length;
        else
            std::fprintf(stderr, format, args...);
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
        Trace(delay, "DB_QUEUE %lld %s %lld %zu\n", Timestamp(), item.Database, delay, item.Depth);
    }

    // The driver only sees the worker's side of a future. Record the time that the caller spends blocked on it,
    // which includes everything queued ahead of its own work.
    template<class Result>
    Result Wait(std::future<Result>&& future, std::string_view database)
    {
        if (!Enabled)
            return future.get();

        auto const stamp = Timestamp();
        auto const start = Clock::now();
        future.wait();
        long long const elapsed = Elapsed(start);
        Trace(elapsed, "DB_WAIT %lld %s %lld %lld\n", stamp, Pool(database), elapsed, Update);
        return future.get();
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
