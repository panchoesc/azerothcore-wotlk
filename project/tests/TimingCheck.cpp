#include "../database/Timing.h"
#include "DatabaseEnv.h"
#include "Log.h"

int main()
{
    sLog->Initialize();
    CharacterDatabase.SetConnectionInfo("127.0.0.1;3306;acore;acore;wow_pair_characters", 1, 1);
    if (CharacterDatabase.Open())
        return 1;

    bool completed = false;
    CharacterDatabase.Execute("DO SLEEP(0.75)");
    CharacterDatabase.Execute("DO 1");
    DatabaseTiming::WorldUpdate([&] { completed = bool(CharacterDatabase.Query("SELECT SLEEP(1)")); });
    CharacterDatabase.Close();
    return completed ? 0 : 1;
}
