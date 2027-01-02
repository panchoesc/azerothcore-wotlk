// Linked only into the disposable Linux test executable. Never modify the server or its client library.
#include <mysql.h>
#include <sys/socket.h>
#include <cstdlib>
#include <iostream>
#include <string_view>

extern "C" int __real_mysql_query(MYSQL*, char const*);
extern "C" int __real_mysql_stmt_execute(MYSQL_STMT*);

namespace
{
    thread_local unsigned Attempts;
    thread_local unsigned Writes;
    thread_local bool InTransaction;

    std::string_view Scenario()
    {
        char const* scenario = std::getenv("WOW_FAULT");
        return scenario ? scenario : "";
    }

    void Mark(std::string_view event)
    {
        std::cout << "TRACE " << event << ' ' << Attempts << ' ' << Writes << std::endl;
    }

    int LoseConnection(MYSQL* connection, std::string_view phase)
    {
        Mark(phase);
        if (shutdown(connection->net.fd, SHUT_RDWR))
            std::abort();

        // Force the real client to report the broken connection to the driver.
        return __real_mysql_query(connection, "DO 0");
    }
}

extern "C" int __wrap_mysql_query(MYSQL* connection, char const* sql)
{
    std::string_view query(sql);
    if (query == "START TRANSACTION")
    {
        ++Attempts;
        Writes = 0;
        InTransaction = true;
        Mark("begin");
    }
    if (query == "ROLLBACK")
    {
        InTransaction = false;
        Mark("rollback");
    }
    if (query != "COMMIT")
        return __real_mysql_query(connection, sql);

    InTransaction = false;
    Mark("commit");
    if (Attempts == 1 && Scenario() == "commit.absent")
        return LoseConnection(connection, "before-send");

    int status = __real_mysql_query(connection, sql);
    if (!status && Attempts == 1 && Scenario() == "commit.durable")
        return LoseConnection(connection, "discarded-reply");

    return status;
}

extern "C" int __wrap_mysql_stmt_execute(MYSQL_STMT* statement)
{
    ++Writes;
    if (!InTransaction)
    {
        ++Attempts;
        Mark("standalone");
        if (Attempts == 1 && Scenario() == "write.absent")
            return LoseConnection(statement->mysql, "before-send");
    }

    int status = __real_mysql_stmt_execute(statement);
    if (status)
    {
        Mark("sql-error");
        return status;
    }
    if (!InTransaction && Attempts == 1 && Scenario() == "write.durable")
        return LoseConnection(statement->mysql, "discarded-reply");

    if (InTransaction && Writes == 1)
    {
        if ((Attempts == 1 && Scenario() == "disconnect") || Scenario() == "exhaust")
            return LoseConnection(statement->mysql, "precommit");

        if (Attempts == 1 && Scenario() == "pause")
        {
            Mark("paused");
            std::string resume;
            if (!std::getline(std::cin, resume) || resume != "continue")
                std::abort();
        }
    }
    return status;
}
