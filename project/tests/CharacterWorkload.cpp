// Local benchmark adapter. The input selects existing statement ids and binds
// synthetic values. It cannot submit raw SQL or select a production database.
#include "CharacterQueries.h"
#include "DatabaseEnv.h"
#include "Log.h"
#include "QueryHolder.h"
#include "QueryResult.h"
#include <chrono>
#include <iostream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace
{
    using namespace std::chrono_literals;
    using Statement = std::unique_ptr<CharacterDatabasePreparedStatement>;

    Statement ReadStatement(std::string const& input)
    {
        std::istringstream fields(input);
        unsigned id;
        if (!(fields >> id) || id >= CHAR_STATEMENT_COUNT)
            throw std::runtime_error("Invalid statement index");

        Statement result(CharacterDatabase.GetPreparedStatement(static_cast<CharacterDatabaseStatements>(id)));
        std::size_t index = 0;
        for (std::string value; fields >> value; ++index)
        {
            if (index >= result->GetParameters().size())
                throw std::runtime_error("Too many arguments");

            if (value.front() == '$')
                result->SetData(index, std::string_view(value).substr(1));
            else if (value == "null")
                result->SetData(index);
            else if (value.front() == '-')
                result->SetData(index, int64(std::stoll(value)));
            else
                result->SetData(index, uint64(std::stoull(value)));
        }

        if (index != result->GetParameters().size())
            throw std::runtime_error("Missing argument");

        return result;
    }

#ifdef CHARACTER_FAULT_TEST
    // The ad-hoc path needs its own check. The input selects this synthetic statement and never reaches the SQL.
    constexpr char RawWrite[] = "INSERT INTO recovery_item (Guid, ItemEntry, Count) VALUES (1, 2589, 1)";

    void DrainWorker()
    {
        auto marker = CharacterDatabase.DelayQueryHolder(std::make_shared<SQLQueryHolder<CharacterDatabaseConnection>>());
        if (marker.m_future.wait_for(30s) != std::future_status::ready)
            throw std::runtime_error("Queue timed out");
    }
#endif

    void Run(std::string const& line)
    {
        std::istringstream input(line.substr(1));
        std::vector<Statement> batch;
        for (std::string query; std::getline(input, query, ';');)
            batch.push_back(ReadStatement(query));

        if (batch.empty())
            throw std::runtime_error("Empty action");

        bool success = true;
        std::ostringstream counts;
        auto const start = std::chrono::steady_clock::now();
        if (line.front() == 'Q')
        {
            auto holder = std::make_shared<SQLQueryHolder<CharacterDatabaseConnection>>();
            holder->SetSize(batch.size());
            for (std::size_t i = 0; i < batch.size(); ++i)
                if (!holder->SetPreparedQuery(i, batch[i].release()))
                    throw std::runtime_error("Invalid load");

            auto result = CharacterDatabase.DelayQueryHolder(holder);
            if (result.m_future.wait_for(30s) != std::future_status::ready)
                throw std::runtime_error("Load timed out");

            result.m_future.get();
            for (std::size_t i = 0; i < batch.size(); ++i)
            {
                auto rows = holder->GetPreparedResult(i);
                counts << ' ' << (rows ? rows->GetRowCount() : 0);
            }
        }
        else if (line.front() == 'S')
        {
            for (auto& query : batch)
            {
                auto rows = CharacterDatabase.Query(query.release());
                counts << ' ' << (rows ? rows->GetRowCount() : 0);
            }
        }
        else if (line.front() == 'D')
        {
            for (auto& query : batch)
                CharacterDatabase.DirectExecute(query.release());
        }
#ifdef CHARACTER_FAULT_TEST
        else if (line.front() == 'R')
            CharacterDatabase.DirectExecute(RawWrite);
        else if (line.front() == 'r')
        {
            CharacterDatabase.Execute(RawWrite);
            DrainWorker();
        }
        else if (line.front() == 'd')
        {
            for (auto& query : batch)
                CharacterDatabase.Execute(query.release());

            DrainWorker();
        }
        else if (line.front() == 'K')
        {
            CharacterDatabase.KeepAlive();
            DrainWorker();
        }
#endif
        else if (line.front() == 'T')
        {
            auto transaction = CharacterDatabase.BeginTransaction();
            for (auto& query : batch)
                transaction->Append(query.release());

            auto result = CharacterDatabase.AsyncCommitTransaction(transaction);
            if (result.m_future.wait_for(30s) != std::future_status::ready)
                throw std::runtime_error("Commit timed out");

            success = result.m_future.get();
        }
        else
            throw std::runtime_error("Unknown action");

        auto const duration = std::chrono::steady_clock::now() - start;
        std::cout << "RESULT " << success << ' ' << std::chrono::duration_cast<std::chrono::microseconds>(duration).count()
            << counts.str() << std::endl;
    }
}

int main(int argc, char** argv)
{
    if (argc != 2)
        return 2;

    std::string name(argv[1]);
    if (!name.starts_with("wow_workload_") || name.size() != 45 ||
        name.find_first_not_of("0123456789abcdef", 13) != std::string::npos)
        return 2;

    sLog->Initialize();
#ifdef CHARACTER_FAULT_TEST
    // The harness creates a private socket-only MySQL instance in the working directory.
    CharacterDatabase.SetConnectionInfo(".;fault.sock;acore;acore;" + name, 1, 1);
#else
    CharacterDatabase.SetConnectionInfo("127.0.0.1;3306;acore;acore;" + name, 1, 1);
#endif
    if (CharacterDatabase.Open() || !CharacterDatabase.PrepareStatements())
        return 1;

    std::cout << "READY" << std::endl;
    for (std::string line; std::getline(std::cin, line) && !line.empty();)
        Run(line);

    CharacterDatabase.Close();
}
