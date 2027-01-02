from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

with mock.patch.dict(os.environ, AC="/unused"), mock.patch.object(
        sys, "path", [str(Path(__file__).parents[1]), *sys.path]):
    import character_ledger as ledger
    import character_workload as workload
    import db_timing as timing
    import stack


class TimingTest(unittest.TestCase):
    def test_off_control_and_trial(self):
        state = dict(auth="mysql", benchmark=True, trial="wow_trial_123", control=True)
        values = stack.database_env(state)
        self.assertIn("WOW_WORLD_TIMING", values)
        self.assertNotIn("WOW_DB_TIMING", values)
        self.assertNotIn("WOW_AUTH_TIMING_DB", values)
        self.assertTrue(values["AC_CHARACTER_DATABASE_INFO"].endswith(";wow_trial_123_characters"))
        state["control"] = False
        self.assertIn("WOW_DB_TIMING", stack.database_env(state))
        state["trial"] = "acore"
        with self.assertRaises(ValueError):
            stack.database_env(state)

    def test_regression_floor_and_tail(self):
        metrics = {key: timing.distribution(range(1, 1001)) for key in ("load_us", "save_us", "world_us", "wait_us")}
        metrics["ops_s"] = 100
        self.assertEqual(metrics["load_us"], dict(count=1000, mean=500.5, p50=500, p95=950, p99=990, max=1000))
        after = deepcopy(metrics)
        after["load_us"]["p95"] += 999
        after["save_us"] = timing.distribution([*range(1, 981), *([10000] * 20)])
        after["ops_s"] = 90
        self.assertEqual(timing.regressions(metrics, after), ["save_us.p99"])
        after["ops_s"] = 89
        self.assertIn("ops_s", timing.regressions(metrics, after))

    def test_control_order_and_overhead(self):
        trials = [dict(control=mode, requested=50, settings={}, world_us={"mean": mean})
                  for mode, mean in zip((False, True, True, False), (104, 100, 100, 104))]
        self.assertTrue(timing.overhead(trials)["within_budget"])
        trials[0]["world_us"]["mean"] = 108
        self.assertFalse(timing.overhead(trials)["within_budget"])
        with self.assertRaisesRegex(ValueError, "Expected timed"):
            timing.overhead(trials[:2])

    def test_control_has_no_attribution(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / "worldserver.out").write_text("WORLD_UPDATE 1000000 600000\n")
            update, = timing.measurements(directory, 1, 2)["slow"]
            self.assertIsNone(update["db_percent"])
            self.assertIsNone(update["wait_us"])

    def test_only_world_thread_is_charged(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / "worldserver.out").write_text(
                "DB_QUEUE 1200000 characters 200000 2\n"
                "DB_CALL 1300000 characters async -2 300000 0 0\n"
                "DB_CALL 1400000 characters sync 0 400000 0 0\n"
                "DB_CALL 1500000 characters sync 1 499000 1000 1000000\n"
                "WORLD_UPDATE 1000000 1000000\nWORLD_UPDATE 2100000 500000\n"
                "DB_CALL 4000000 auth sync 0 111 0 0\n")
            (directory / "counts").write_text("1 50\n13 50\n")
            report = timing.measurements(directory, 1, 3)
            self.assertEqual(report["world_us"]["count"], 2)
            self.assertEqual(report["over_ms"]["500"], 1)
            self.assertEqual(report["slow"][0]["db_percent"], 50)
            self.assertEqual(report["slow"][0]["slowest"][0][2], "CHAR_INS_QUEST_POOL_SAVE")
            self.assertEqual(report["pools"]["characters"]["transaction_us"]["max"], 300000)
            self.assertEqual(report["pools"]["characters"]["queue_us"]["max"], 200000)
            self.assertEqual(report["pools"]["auth"]["driver_us"]["count"], 0)
            self.assertEqual(report["gaps"], [12])
            with self.assertRaisesRegex(ValueError, "91 samples"):
                (directory / "run.json").write_text(json.dumps({}))
                timing.trial(directory)


    def test_queued_commit_wait_is_charged_to_the_world(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / "worldserver.out").write_text(
                "DB_CALL 1900000 characters async -2 1000 0 0\n"
                "DB_WAIT 1100000 characters 900000 1000000\nDB_WAIT 1200000 auth 5000 0\n"
                "WORLD_UPDATE 1000000 1000000\n")
            report = timing.measurements(directory, 1, 2)
            self.assertEqual(report["slow"][0]["db_percent"], 90)
            self.assertEqual(report["slow"][0]["slowest"], [(900000, "characters", "queued_commit")])
            self.assertEqual(report["pools"]["characters"]["wait_us"]["max"], 900000)
            # A wait outside a world update is recorded, but it did not hold the world.
            self.assertEqual(report["pools"]["auth"]["blocked_us"]["max"], 5000)
            self.assertEqual(report["pools"]["auth"]["wait_us"]["count"], 0)


class LedgerTest(unittest.TestCase):
    def test_wrong_owner_and_offsetting_money_are_detected(self):
        expected = ledger.fixture()
        actual = deepcopy(expected)
        actual["characters"][0][5] -= 1
        actual["characters"][1][5] += 1
        self.assertEqual(ledger.audit(expected), ledger.audit(actual))
        with self.assertRaisesRegex(ValueError, "characters"):
            ledger.reconcile(expected, actual)
        actual = deepcopy(expected)
        actual["item_instance"][0][2] += 1
        with self.assertRaisesRegex(ValueError, "misdirected"):
            ledger.audit(actual)

    def test_ledger_rejects_duplicate_slot_orphan_and_stack_overflow(self):
        for field, column, value, problem in [
                ("character_inventory", 3, 24, "location"),
                ("character_inventory", 2, 999, "location"),
                ("item_instance", 3, 21, "stack")]:
            rows = ledger.fixture()
            rows[field][0][column] = value
            with self.assertRaisesRegex(ValueError, problem):
                ledger.audit(rows)
        rows = ledger.fixture()
        rows["mail_items"].append([500, 1, 4])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            ledger.audit(rows)
        rows = ledger.fixture()
        rows["character_inventory"].pop()
        with self.assertRaisesRegex(ValueError, "Unplaced"):
            ledger.audit(rows)

    def test_all_actions_are_balanced_before_sql(self):
        start, units = ledger.audit(ledger.fixture())
        cases = list(ledger.actions())
        self.assertEqual(len(cases), len({case.name for case in cases}))
        self.assertEqual({case.name.split(".")[0] for case in cases},
                         {"auction", "bank", "mail", "character", "inventory", "trade"})
        for case in cases:
            for query in case.statements:
                self.assertTrue(workload.encode(query))
            start -= case.sink
            self.assertEqual(ledger.audit(case.after), (start, units))
        self.assertEqual(sum(case.sink for case in cases), 90)
        self.assertEqual(ledger.digest(ledger.fixture()), ledger.digest(ledger.fixture()))

    def test_driver_input_is_bounded(self):
        with self.assertRaises(ValueError):
            workload.encode(("SEL_CHARACTER", "1;DROP"))
        with self.assertRaises(KeyError):
            workload.encode(("not-a-statement", 0))
        full = workload.save(ledger.fixture(), 4, 42)
        self.assertEqual(full[0][0], "UPD_CHARACTER")
        self.assertGreater(len(full), 500)
        self.assertIn(("REP_INVENTORY_ITEM", 4, 0, 19, 1019), full)

    def test_copper_boundaries_and_invalid_bags(self):
        rows = ledger.fixture()
        for value in (0, 0x7FFFFFFE):
            rows["characters"][0][5] = value
            ledger.audit(rows)
        for value in (-1, 0x7FFFFFFF, 2**32):
            rows["characters"][0][5] = value
            with self.assertRaisesRegex(ValueError, "copper"):
                ledger.audit(rows)
        rows = ledger.fixture()
        rows["character_inventory"][0][2:4] = [101, 0]
        with self.assertRaisesRegex(ValueError, "location"):
            ledger.audit(rows)

    def test_delayed_save_requires_complete_matched_samples(self):
        with mock.patch.object(sys, "path", [str(Path(__file__).parents[1]), *sys.path]):
            import save_regression
        trial = dict(fixture="a", expected="b", save_us=timing.distribution([500] * 1000), ops_s=100)
        self.assertEqual(save_regression.compare(trial, trial), [])
        for change in (dict(fixture="c"), dict(expected="c"), dict(save_us=timing.distribution([500]))):
            with self.assertRaises(ValueError):
                save_regression.compare(trial, dict(trial, **change))
        slower = dict(trial, save_us=timing.distribution([1500] * 1000), ops_s=89)
        self.assertEqual(save_regression.compare(trial, slower), ["save_us.p95", "save_us.p99", "ops_s"])
