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

#include "AuthQueries.h"
#include <algorithm>
#include <gtest/gtest.h>

TEST(AuthQueries, AllNamesHaveSqlAndMatchingBindings)
{
    auto shared = ReadAuthQueries("shared");
    ASSERT_EQ(shared.size(), LOGIN_STATEMENT_COUNT);
    for (auto const& query : shared)
    {
        EXPECT_FALSE(query.Name.empty());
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
