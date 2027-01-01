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
    import investigate as lab


def trial(mode, mean):
    return dict(mode=mode, world_us=dict(mean=mean), snapshot={"characters": "same"},
                binaries={"worldserver": "same"}, seconds=900, bots=50, settings={})


class InvestigationTest(unittest.TestCase):
    def test_mode_switches_do_not_disable_the_common_counter(self):
        for mode in lab.MODES:
            env = lab.stack.database_env(dict(benchmark=True, auth="mysql", collector=mode, control=mode == "off"))
            self.assertEqual(env["WOW_WORLD_TIMING"], "1")
            self.assertEqual(env.get("WOW_DB_TIMING", "off"), mode)

    def test_compare_preserves_both_pairs(self):
        rows = [trial("off", 100), trial("memory", 110), trial("memory", 210), trial("off", 200)]
        result = lab.compare(rows)["memory"]
        self.assertAlmostEqual(result["change_pct"], 100 * 20/300)
        self.assertAlmostEqual(result["pairs_pct"][0], 10)
        self.assertAlmostEqual(result["pairs_pct"][1], 5)
        with self.assertRaises(ValueError):
            lab.compare(rows[:3])
        for key in ("snapshot", "binaries", "settings", "seconds", "bots"):
            changed = deepcopy(rows)
            changed[1][key] = None
            with self.assertRaisesRegex(ValueError, key):
                lab.compare(changed)

    def test_progress_ignores_partial_writes_and_rejects_wrong_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            plan = dict(trial("off", 100), order=["off", "memory", "memory", "off"])
            (folder / "plan.json").write_text(json.dumps(plan))
            (folder / "trial-00.tmp").write_text("{")
            self.assertEqual(lab.saved(folder)[2], [])
            (folder / "trial-00.json").write_text(json.dumps(trial("memory", 100)))
            with self.assertRaisesRegex(ValueError, "does not match"):
                lab.saved(folder)

    def test_snapshot_refuses_non_trials(self):
        with mock.patch.object(lab, "sources", return_value=[]), mock.patch.object(lab, "dump") as dump:
            with self.assertRaises(ValueError):
                lab.snapshot("acore", Path("/unused"))
            dump.assert_not_called()

    def test_restore_rejects_data_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "characters").write_text("")
            with mock.patch.object(lab.stack, "sql") as sql, mock.patch.object(lab.subprocess, "run"), \
                    mock.patch.object(lab, "dump", return_value="different"):
                with self.assertRaisesRegex(ValueError, "characters snapshot mismatch"):
                    lab.restore(root, {"characters": "expected"})
                self.assertRegex(sql.call_args.args[0], "^CREATE DATABASE wow_trial_[0-9]+_characters ")

    def test_digest_keeps_values_and_collations(self):
        with tempfile.TemporaryDirectory() as tmp:
            def checksum(data):
                def write(*args, stdout, **kwargs):
                    stdout.write(data)
                with mock.patch.object(lab.subprocess, "run", side_effect=write):
                    return lab.dump("test", Path(tmp) / "dump")
            explicit = b"  `name` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin\n"
            implicit = explicit.replace(b" CHARACTER SET utf8mb4", b"")
            self.assertEqual(checksum(explicit), checksum(implicit))
            self.assertNotEqual(checksum(explicit), checksum(implicit.replace(b"_bin", b"_unicode_ci")))
            self.assertNotEqual(checksum(b"INSERT " + explicit), checksum(b"INSERT " + implicit))
