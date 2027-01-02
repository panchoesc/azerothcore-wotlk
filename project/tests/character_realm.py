"""Run a fresh MySQL bot checkpoint or test bot recreation in a new local trial."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import investigate
import stack


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def timed():
    stack.start(investigate.state(), 50, benchmark=True, fresh=True, collector="direct")
    try:
        time.sleep(30)
        investigate.sample(900)
    finally:
        stack.stop(investigate.state())
    result = investigate.summarize(stack.LIVE)
    require(len(result["samples"]) == 91, "Expected 91 samples")
    return result


def recreation():
    stack.start(investigate.state(), 20, benchmark=True, fresh=True)
    state = investigate.state()
    stack.stop(state)
    trial = state["trial"]
    require(re.fullmatch(r"wow_trial_\d+", trial) and state["benchmark"], "Expected a disposable MySQL trial")
    auth, chars = trial + "_auth", trial + "_characters"
    require(stack.sql("SELECT @@datadir") == str(stack.AC / "mysql") + "/", "Wrong local server")

    def population():
        query = f"""SELECT COUNT(DISTINCT a.id), COUNT(c.guid) FROM {auth}.account a
                    LEFT JOIN {chars}.characters c ON a.id=c.account WHERE a.username LIKE 'RNDBOT%'"""
        return list(map(int, stack.sql(query).split()))

    # No client credentials, real character data or copied rows. Test independent ownership explicitly.
    stack.sql(f"""INSERT INTO {auth}.account(id,username,salt,verifier) VALUES(910001,'SENTINEL',REPEAT('a',32),REPEAT('b',32));
        USE {chars};
        INSERT INTO characters(guid,account,name,race,class,gender,level,money,taximask,innTriggerId)
            VALUES(910001,910001,'Sentinel',1,1,0,20,34567,'',0);
        INSERT INTO guild(guildid,name,leaderguid,BankMoney) VALUES(910001,'Sentinels',910001,1234);
        INSERT INTO guild_member(guildid,guid,`rank`) VALUES(910001,910001,0);
        INSERT INTO guild_rank(guildid,rid,rname,rights) VALUES
            (910001,0,'Master',1044991),(910001,1,'Officer',0),(910001,2,'Veteran',0),
            (910001,3,'Member',0),(910001,4,'Initiate',0);
        INSERT INTO item_instance(guid,itemEntry,owner_guid,count,enchantments) VALUES(910001,2589,910001,7,'');
        INSERT INTO character_inventory(guid,bag,slot,item) VALUES(910001,0,23,910001);""")

    def sentinel():
        return stack.sql(f"""SELECT a.id,a.username,c.guid,c.name,c.money,g.guildid,g.name,g.BankMoney,
                    gm.guid,ci.item,ci.slot,i.owner_guid,i.itemEntry,i.count
                FROM {auth}.account a JOIN {chars}.characters c ON a.id=c.account
                JOIN {chars}.guild_member gm ON gm.guid=c.guid JOIN {chars}.guild g ON g.guildid=gm.guildid
                JOIN {chars}.character_inventory ci ON c.guid=ci.guid
                JOIN {chars}.item_instance i ON i.guid=ci.item WHERE a.id=910001""")

    before, expected = population(), sentinel()
    require(all(before) and expected, "Missing bots or sentinel")
    # Supply the disposable connection strings both in configuration and via the normal stack environment.
    with tempfile.TemporaryDirectory(dir=stack.AC) as tmp:
        folder = Path(tmp)
        (folder / "modules").mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AC_", "WOW_"))}
        env.update(stack.database_env(state))
        for pool in ("LOGIN", "CHARACTER", "PLAYERBOTS"):
            require(env[f"AC_{pool}_DATABASE_INFO"].endswith(trial + "_" + ("auth" if pool == "LOGIN" else
                    "characters" if pool == "CHARACTER" else "playerbots")), "Trial database required")
        env.update(AC_LOGS_DIR=str(folder), AC_DATA_DIR=str(stack.AC / "data"), AC_BIND_IP="127.0.0.1",
                   AC_SOURCE_DIRECTORY=str(stack.ROOT), AC_PLAYERBOTS_DELETE_RANDOM_BOT_ACCOUNTS="1",
                   AC_CONSOLE_ENABLE="0", AC_BEEP_AT_START="0")
        for path, pools in [("worldserver.conf", ("Login", "Character")), ("modules/playerbots.conf", ("Playerbots",))]:
            conf = (stack.ETC / path).read_text()
            for pool in pools:
                key = pool + "DatabaseInfo"
                value = env[f"AC_{pool.upper()}_DATABASE_INFO"]
                conf, changes = re.subn(rf"^{key}\s*=.*$", f'{key} = "{value}"', conf, flags=re.M)
                require(changes == 1, "Expected exactly one connection setting")
            (folder / path).write_text(conf)
        with (stack.STACK / f"{trial}-deletion.log").open("x") as log:
            subprocess.run([stack.BIN / "worldserver", "-c", folder / "worldserver.conf"], cwd=folder,
                           env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, timeout=1500,
                           check=True)
    deleted = population()
    require(deleted == [0, 0] and sentinel() == expected, "Unexpected ownership after bot deletion")
    stack.start(investigate.state(), 20, benchmark=True, restored=trial)
    stack.stop(investigate.state())
    restored = population()
    require(all(restored) and sentinel() == expected, "Unexpected ownership after recreation")
    return dict(before=before, deleted=deleted, restored=restored, unrelated_state_equal=True, online=20)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["timed", "recreation"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with (stack.STACK / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = investigate.state()
        require(not previous or previous.get("stopped"), "Stop the managed test realm first")
        result = timed() if args.mode == "timed" else recreation()
        args.output.write_text(json.dumps(result, indent=2) + "\n")
