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

#include "CharacterQueries.h"
#include "AuthQueries.h"
#include "Transaction.h"
#include "../database/QueryCatalog.h"
#include <algorithm>
#include <gtest/gtest.h>

TEST(AuthQueries, AllNamesHaveSqlAndMatchingBindings)
{
    auto shared = ReadAuthQueries("shared");
    ASSERT_GE(shared.size(), LOGIN_STATEMENT_COUNT);
    for (auto const& query : shared)
    {
        // A slot reserved for a module is empty in a build without it.
        if (query.Name.empty())
            continue;

        EXPECT_FALSE(query.Sql.empty()) << query.Name;
    }

    auto postgres = ReadAuthQueries("postgres");
    ASSERT_EQ(postgres.size(), shared.size());
    auto mysql = ReadAuthQueries("mysql");
    ASSERT_EQ(mysql.size(), shared.size());
    for (std::size_t i = 0; i < shared.size(); ++i)
    {
        SCOPED_TRACE(shared[i].Name);
        EXPECT_EQ(postgres[i].Name, shared[i].Name);
        EXPECT_EQ(postgres[i].Flags, shared[i].Flags);
        EXPECT_EQ(std::ranges::count(postgres[i].Sql, '?'), std::ranges::count(shared[i].Sql, '?'));
        EXPECT_EQ(mysql[i].Name, shared[i].Name);
        EXPECT_EQ(mysql[i].Flags, shared[i].Flags);
        EXPECT_EQ(std::ranges::count(mysql[i].Sql, '?'), std::ranges::count(shared[i].Sql, '?'));
    }
}

TEST(CharacterQueries, ValidateNamesBeforePreparing)
{
    auto const rows = ReadCharacterQueries("mysql");
    ASSERT_GE(rows.size(), CHAR_STATEMENT_COUNT);
    std::string text;
    for (auto const& row : rows)
    {
        if (row.Name.empty())
            continue;

        text += "-- ";
        text += row.Name;
        text += " BOTH\nSELECT 1\n";
    }

    auto reject = [](std::string const& input, std::string_view expected)
    {
        QueryFile files[] = {{ "characters.sql", input }};
        try
        {
            ParseCharacterQueries(files, "mysql");
            FAIL() << "Invalid catalogue accepted";
        }
        catch (std::runtime_error const& error)
        {
            EXPECT_NE(std::string_view(error.what()).find(expected), std::string_view::npos);
        }
    };

    auto const first = text.find("-- ", 3);
    reject(text.substr(first), rows.front().Name);
    reject(text + text.substr(0, first), rows.front().Name);
    reject(text + "-- CHAR_UNKNOWN BOTH\nSELECT 1\n", "CHAR_UNKNOWN");
}

TEST(CharacterQueries, RowRequirementComesFromMetadata)
{
    auto rows = ReadCharacterQueries("mysql");
    std::string catalog;
    for (std::size_t i = 0; i < rows.size(); ++i)
    {
        if (rows[i].Name.empty())
            continue;

        catalog += "-- ";
        catalog += rows[i].Name;
        catalog += i == 0 ? " ASYNC REQUIRE_ONE\nSELECT 42\n" : " ASYNC\nSELECT 1 AS ac_required FROM guild\n";
    }
    QueryFile files[] = {{ "characters.sql", catalog }};
    auto parsed = ParseCharacterQueries(files, "mysql");
    EXPECT_EQ(parsed.at(0).Result, StatementResult::RequireOneRow);
    EXPECT_EQ(parsed.at(1).Result, StatementResult::None);
}

TEST(Transactions, AcknowledgeOnlyConfirmedCommits)
{
    for (auto status : { TransactionResult::Committed, TransactionResult::Rejected, TransactionResult::Unknown })
    {
        TransactionPromise promise;
        TransactionCallback callback(promise.get_future());
        bool invoked = false;
        callback.AfterComplete([&](TransactionResult result)
        {
            invoked = true;
            EXPECT_EQ(result.status, status);
            EXPECT_EQ(bool(result), status == TransactionResult::Committed);
        });
        EXPECT_FALSE(callback.InvokeIfReady());
        promise.set_value(TransactionResult{ status });
        EXPECT_TRUE(callback.InvokeIfReady());
        EXPECT_TRUE(invoked);
    }
}
