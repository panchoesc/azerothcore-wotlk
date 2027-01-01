import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

with mock.patch.dict(os.environ, AC="/unused"), mock.patch.object(
        sys, "path", [str(Path(__file__).parents[1]), *sys.path]):
    import stack
    import realm
    import stack_report as reports


class StackTest(unittest.TestCase):
    def test_split_accounts_are_numeric_and_do_not_join_mysql_auth(self):
        with mock.patch.object(realm, "postgres", return_value="2\n7"):
            db, join, condition = realm.bot_source("wow_pg")
            self.assertEqual((db, join, condition), ("wow_pg_characters", "", "c.account IN (2,7)"))
        with mock.patch.object(realm, "postgres", return_value=""):
            self.assertEqual(realm.bot_source("wow_pg")[2], "c.account IN (NULL)")
        with mock.patch.object(realm, "postgres", return_value="1) OR true"):
            with self.assertRaises(ValueError):
                realm.bot_source("wow_pg")

    def test_mysql_defaults_do_not_enable_profiling_or_require_postgres(self):
        state = dict(auth="mysql", benchmark=False)
        self.assertEqual(stack.database_env(state), {"AC_LOGIN_DATABASE_ENGINE": "mysql"})
        self.assertEqual(realm.profile(state), "acore")
        self.assertEqual(realm.profile(dict(auth="postgres", benchmark=True)), "wow_pg")
        self.assertEqual(realm.profile(dict(auth="mysql", benchmark=True)), "wow_pair")

    def test_timing_report_separates_world_and_preparation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "worldserver.out").write_text(
                "AUTH_TIME 500 sync 4 110\nAUTH_TIME 1100 async 3 800\nAUTH_TIME 1200 sync 1 105\n")
            (root / "authserver.out").write_text("AUTH_TIME 1300 sync 0 400\nAUTH_TIME 3000 sync 2 5000\n")
            times = reports.auth_timings(root, 1, 2)
            self.assertEqual(times["sample"]["count"], 3)
            self.assertEqual(times["sample"]["p95_us"], 800)
            self.assertEqual(times["sample"]["median_us"], 400)
            self.assertEqual(times["world_sync"]["max_us"], 105)
            self.assertEqual(times["before_sample"]["max_us"], 110)

    def test_zero_bots_disables_login(self):
        self.assertEqual(stack.settings(0)["PLAYERBOTS_RANDOM_BOT_AUTOLOGIN"], 0)
        self.assertEqual(stack.settings(50)["PLAYERBOTS_MIN_RANDOM_BOTS"], 50)

    def test_local_ports_survive_config_creation(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stack, "ETC", Path(tmp)):
            # The module checkout is optional when running offline tests.
            (Path(tmp) / "modules").mkdir()
            (Path(tmp) / "modules/playerbots.conf").touch()
            path = Path(tmp) / "worldserver.conf"
            path.write_text("WorldServerPort = 12345\n")
            self.assertEqual(stack.config()["worldserver"], 12345)
            self.assertEqual(stack.config()["worldserver"], 12345)

    def test_world_port_is_configurable_before_the_bind_check(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stack, "ETC", Path(tmp)):
            (Path(tmp) / "modules").mkdir()
            (Path(tmp) / "modules/playerbots.conf").touch()
            path = Path(tmp) / "worldserver.conf"
            path.write_text("WorldServerPort = 8085\n")
            self.assertEqual(stack.config()["worldserver"], 8085)
            path.write_text("WorldServerPort = 65536\n")
            with self.assertRaises(ValueError):
                stack.config()

    def test_pid_reuse_does_not_signal_a_different_process(self):
        info = {"pid": os.getpid(), "start_ticks": "-1"}
        with mock.patch.object(stack.os, "kill") as send:
            self.assertFalse(stack.running(info))
            with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stack, "STATE", Path(tmp) / "state"):
                with self.assertRaises(RuntimeError):
                    stack.stop({"processes": {"worldserver": info}})
            send.assert_not_called()

    def test_matching_start_is_a_no_op(self):
        state = {"processes": {"worldserver": {}, "authserver": {}},
                 "ports": {"worldserver": 12345, "authserver": 12346}, "requested": 0}
        with mock.patch.object(stack, "running", return_value=True), mock.patch.object(stack, "bots", return_value=[]):
            with mock.patch.object(stack, "launch") as launch, mock.patch.object(stack, "listening", return_value=True):
                stack.start(state, 0)
                with self.assertRaises(RuntimeError):
                    stack.start(state, 20)
                launch.assert_not_called()

    def test_activity_compares_the_same_characters_only(self):
        before = [[5, 3, 10, 500, 1], [7, 4, 20, 70, 0]]
        after = [[8, 60, 20, 800, 4], [5, 4, 11, 30, 2]]
        self.assertEqual(reports.activity(before, after),
                         dict(compared=1, gained_xp_or_level=1, changed_zone=1, saved_deaths=1))

    def test_report_counts_each_event_once_and_omits_private_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            live = root / "live"
            live.mkdir()
            (live / "Server.log").write_text(
                "ERROR [sql.sql] missing path\nWARN [other] password=example\n"
                "|- Mean: 19ms\n|- Percentiles (95, 99, max): 60ms, 70ms, 80ms\n")
            (live / "Errors.log").write_text("ERROR [sql.sql] missing path\n")
            (live / "Playerbots.log").write_text(
                "Random Bots Stats: 1 online\nActive: 1\nMoving: 1\nIn flight: 0\nOn mount: 1\n"
                "In combat: 0\nIn BG: 0\nIn Rest: 0\nDead: 0\nNon-combat: 0, Combat: 0, Dead: 1\n"
                "Accepted: 2, Completed: 1, Rewarded: 1, Dropped: 0\n")
            rows = [[12345678, 1, 2, 3, 0]]
            state = dict(requested=1, started=1, commits={}, machine={}, settings={}, preparation={}, ports={},
                         ready_seconds=2, all_online_seconds=3, baseline_time=4, baseline=rows,
                         end=dict(rows=rows, time=904, peak_rss_kib=128, average_cpu_pct=45))
            reports.report(root, state, root / "out")
            raw = (root / "out/run.json").read_text()
            self.assertNotIn("12345678", raw)
            self.assertNotIn("password", raw)
            run, = json.loads(raw)
            self.assertEqual((run["errors"], run["warnings"]), (1, 1))
            self.assertEqual(run["end"]["states"]["Dead"], 0)
            self.assertEqual(run["quests_completed"], 1)
            self.assertEqual(run["observed_seconds"], 900)
            self.assertEqual((run["mean_update_ms"], run["max_update_ms"]), (19, 80))
            self.assertIsNone(run["clean_stop"])
            self.assertIn("clean_stop", run["unavailable"])


if __name__ == "__main__":
    unittest.main()
