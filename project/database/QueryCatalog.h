#pragma once

#include "AuthQueries.h"
#include <utility>

using QueryFile = std::pair<std::string_view, std::string_view>;
AC_DATABASE_API std::vector<AuthQuery> ReadCharacterQueries(std::string_view engine);
AC_DATABASE_API std::vector<AuthQuery> ParseCharacterQueries(std::span<QueryFile const> files, std::string_view engine);
