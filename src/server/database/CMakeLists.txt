#
# This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
#
# This file is free software; as a special exception the author gives
# unlimited permission to copy and/or distribute it, with or without
# modifications, as long as this notice is preserved.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY, to the extent permitted by law; without even the
# implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
#

CollectSourceFiles(
  ${CMAKE_CURRENT_SOURCE_DIR}
  PRIVATE_SOURCES
  # Exclude
  ${CMAKE_CURRENT_SOURCE_DIR}/PrecompiledHeaders)

if(USE_COREPCH)
  set(PRIVATE_PCH_HEADER PrecompiledHeaders/databasePCH.h)
endif()

# Group sources
GroupSources(${CMAKE_CURRENT_SOURCE_DIR})

add_library(database
  ${PRIVATE_SOURCES})

# Do NOT add any extra include directory unless it does not create unneeded extra dependencies,
# and specially, not add any dependency to neither of these: shared, game, scripts
# This way we ensure that if either a PR does that without modifying this file,
# a compile error will be generated, either this file will be modified so it
# is detected more easily.
# While it is OK to include files from other libs as long as they don't require
# linkage (enums, defines...) it is discouraged to do so unless necessary, as it will pullute
# include_directories leading to further unnoticed dependency aditions
# Linker Depencency requirements: common
CollectIncludeDirectories(
  ${CMAKE_CURRENT_SOURCE_DIR}
  PUBLIC_INCLUDES
  # Exclude
  ${CMAKE_CURRENT_SOURCE_DIR}/Database/MySQL
  ${CMAKE_CURRENT_SOURCE_DIR}/PrecompiledHeaders)

target_include_directories(database
  PUBLIC
    ${PUBLIC_INCLUDES}
  PRIVATE
    ${CMAKE_CURRENT_BINARY_DIR})

target_link_libraries(database
  PRIVATE
    acore-core-interface
    mysql
  PUBLIC
    common)

set_target_properties(database
  PROPERTIES
    FOLDER
      "server")

# Generate precompiled header
if(USE_COREPCH)
  add_cxx_pch(database ${PRIVATE_PCH_HEADER})
endif()

# Keep SQL out of public headers. Only the catalogue source consumes this generated file.
set(auth_dir "${CMAKE_SOURCE_DIR}/project/sql/queries")
set(auth_ids "")
set(character_ids "")
foreach(header LoginDatabase AuthQueries CharacterDatabase CharacterQueries)
  set(path "${CMAKE_CURRENT_SOURCE_DIR}/Database/Implementation/${header}.h")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${path}")
  file(STRINGS "${path}" ids REGEX "^    (LOGIN|CHAR)_[A-Z0-9_]+( = [A-Z0-9_]+)?,")
  foreach(entry IN LISTS ids)
    string(REGEX MATCH "(LOGIN|CHAR)_[A-Z0-9_]+" id "${entry}")
    if(id MATCHES "^CHAR_")
      string(APPEND character_ids "    { ${id}, \"${id}\" },\n")
    else()
      string(APPEND auth_ids "    { ${id}, \"${id}\" },\n")
    endif()
  endforeach()
endforeach()
file(GLOB auth_files CONFIGURE_DEPENDS "${auth_dir}/auth*.sql" "${auth_dir}/characters*.sql")
include("${CMAKE_SOURCE_DIR}/project/database/ModuleQueries.cmake")
set(module_pool_labels "")
file(GLOB registrars CONFIGURE_DEPENDS "${CMAKE_SOURCE_DIR}/modules/*/data/queries/register.cmake")
foreach(registrar IN LISTS registrars)
  get_filename_component(module "${registrar}/../../.." ABSOLUTE)
  get_filename_component(module "${module}" NAME)
  if(NOT module IN_LIST DISABLED_AC_MODULES)
    include("${registrar}")
  endif()
endforeach()
set(auth_files_cpp "")
foreach(path IN LISTS auth_files)
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${path}")
  get_filename_component(name "${path}" NAME)
  file(READ "${path}" sql)
  # Split at query headers before C++ translation, keeping each literal below MSVC's limit.
  string(REPLACE "\n-- " ")sql\" },\n    { \"${name}\", R\"sql(-- " sql "${sql}")
  string(APPEND auth_files_cpp "    { \"${name}\", R\"sql(${sql})sql\" },\n")
endforeach()
configure_file("${auth_dir}/catalog.inc.in" AuthCatalog.inc @ONLY)

option(WITH_POSTGRES "Enable local PostgreSQL login database support" OFF)
if(WITH_POSTGRES)
  find_package(PostgreSQL REQUIRED)
  target_sources(database PRIVATE "${CMAKE_SOURCE_DIR}/project/database/Postgres.cpp")
  target_link_libraries(database PRIVATE PostgreSQL::PostgreSQL)
  target_compile_definitions(database PRIVATE WITH_POSTGRES)
  if(BUILD_TESTING)
    add_executable(postgres_check EXCLUDE_FROM_ALL "${CMAKE_SOURCE_DIR}/project/tests/PostgresCheck.cpp")
    target_link_libraries(postgres_check PRIVATE database acore-core-interface)
  endif()
endif()

if(BUILD_TESTING)
  add_executable(timing_check EXCLUDE_FROM_ALL "${CMAKE_SOURCE_DIR}/project/tests/TimingCheck.cpp")
  target_link_libraries(timing_check PRIVATE database acore-core-interface)
  add_executable(character_workload EXCLUDE_FROM_ALL "${CMAKE_SOURCE_DIR}/project/tests/CharacterWorkload.cpp")
  target_link_libraries(character_workload PRIVATE database acore-core-interface)
  if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    add_executable(character_faults EXCLUDE_FROM_ALL
      "${CMAKE_SOURCE_DIR}/project/tests/CharacterWorkload.cpp"
      "${CMAKE_SOURCE_DIR}/project/tests/MySQLFaults.cpp")
    target_compile_definitions(character_faults PRIVATE CHARACTER_FAULT_TEST)
    target_link_libraries(character_faults PRIVATE database acore-core-interface mysql)
    target_link_options(character_faults PRIVATE -Wl,--wrap=mysql_query -Wl,--wrap=mysql_stmt_execute)
  endif()
endif()
