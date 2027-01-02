/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "../../../../../project/database/QueryCatalog.h"
#include "CharacterQueries.h"
#include "../../../../../project/database/Timing.h"
#include <algorithm>
#include <stdexcept>
#include <unordered_map>

namespace
{
#include "AuthCatalog.inc"

    using Queries = std::unordered_map<std::string_view, AuthQuery>;

    std::string_view Take(std::string_view& text, std::string_view delimiter)
    {
        auto end = text.find(delimiter);
        auto value = text.substr(0, end);
        text.remove_prefix(end == text.npos ? text.size() : end + delimiter.size());
        return value;
    }

    Queries Parse(std::span<QueryFile const> files, std::string_view file)
    {
        Queries result;
        for (auto const& [name, contents] : files)
        {
            if (name != file)
                continue;

            auto text = contents;
            while (!text.empty())
            {
                auto line = Take(text, "\n");
                if (line.empty())
                    continue;

                if (!line.starts_with("-- "))
                    throw std::runtime_error("Bad query header in " + std::string(file));

                line.remove_prefix(3);
                auto id = Take(line, " ");
                auto sql = Take(text, "\n");
                auto const policy = line.ends_with(" REQUIRE_ONE") ? StatementResult::RequireOneRow : StatementResult::None;
                if (policy == StatementResult::RequireOneRow)
                    line.remove_suffix(std::string_view(" REQUIRE_ONE").size());
                if (sql.find_first_not_of(" \t") == sql.npos || (line != "ASYNC" && line != "SYNCH" && line != "BOTH"))
                    throw std::runtime_error("Missing SQL or invalid flags for " + std::string(id));

                auto flags = line == "ASYNC" ? CONNECTION_ASYNC : line == "SYNCH" ? CONNECTION_SYNCH : CONNECTION_BOTH;
                if (!result.emplace(id, AuthQuery{id, sql, flags, policy}).second)
                    throw std::runtime_error("Duplicate query " + std::string(id));
            }
        }

        return result;
    }

    template<std::size_t Size>
    std::vector<AuthQuery> Read(std::pair<uint32, std::string_view> const (&ids)[Size],
        std::size_t count, std::span<QueryFile const> files, std::string const& database, std::string_view engine)
    {
        auto shared = Parse(files, database + ".sql");
        auto overrides = Parse(files, database + "." + std::string(engine) + ".sql");
        // Slots reserved for a module that is not built stay empty.
        for (auto const& entry : ids)
            count = std::max<std::size_t>(count, entry.first + 1);

        std::vector<AuthQuery> queries(count);
        for (auto const& [index, name] : ids)
        {
            if (!queries[index].Name.empty())
                throw std::runtime_error("Invalid or duplicate statement slot for " + std::string(name));
            auto entry = shared.extract(name);
            if (!entry)
                throw std::runtime_error("Missing query " + std::string(name));

            auto& query = queries.at(index);
            query = entry.mapped();
            if (auto replacement = overrides.extract(name))
            {
                auto const& other = replacement.mapped();
                if (query.Flags != other.Flags || query.Result != other.Result || std::ranges::count(query.Sql, '?') != std::ranges::count(other.Sql, '?'))
                    throw std::runtime_error("Incompatible query " + std::string(name));

                query = other;
            }
        }

        for (auto const* entries : {&shared, &overrides})
            if (!entries->empty())
                throw std::runtime_error("Unknown query " + std::string(entries->begin()->first));

        return queries;
    }
}

std::vector<AuthQuery> ReadAuthQueries(std::string_view engine)
{
    return Read(Ids, LOGIN_STATEMENT_COUNT, Files, "auth", engine);
}

std::vector<AuthQuery> ParseCharacterQueries(std::span<QueryFile const> files, std::string_view engine)
{
    return Read(CharacterIds, CHAR_STATEMENT_COUNT, files, "characters", engine);
}

std::vector<AuthQuery> ReadCharacterQueries(std::string_view engine)
{
    return ParseCharacterQueries(Files, engine);
}

char const* DatabaseTiming::ModulePoolLabel(std::string_view database)
{
    return RegisteredPoolLabel(database);
}
