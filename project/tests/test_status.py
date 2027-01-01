import importlib.util
import json
import struct
import tempfile
import unittest
from unittest import mock
from pathlib import Path

spec = importlib.util.spec_from_file_location("status", Path(__file__).parents[1] / "status" / "status.py")
status = importlib.util.module_from_spec(spec)
spec.loader.exec_module(status)


class StatusTest(unittest.TestCase):
    def test_world_port_follows_config_unless_overridden(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(status.os.environ, {"AC": tmp}, clear=True):
            self.assertEqual(status.world_port(), 8085)
            config = Path(tmp) / "dist/etc/worldserver.conf"
            config.parent.mkdir(parents=True)
            config.write_text("WorldServerPort = 12345\n")
            self.assertEqual(status.world_port(), 12345)
            status.os.environ["WOW_WORLD_PORT"] = "18085"
            self.assertEqual(status.world_port(), 18085)

    def test_split_status_uses_account_ids_from_postgres(self):
        with mock.patch("realm.postgres", return_value="1\n9"):
            sql = status.online_bots_sql("wow_pg")
        self.assertIn("wow_pg_characters.characters", sql)
        self.assertIn("c.account IN (1,9)", sql)
        self.assertNotIn("acore_auth", sql)
        self.assertIn("wow_pair_auth.account", status.online_bots_sql("wow_pair"))
        self.assertIn("acore_auth.account", status.online_bots_sql())

    def test_redact_hides_connection_strings_and_passwords(self):
        self.assertNotIn("s3cret", status.redact("Could not connect to 127.0.0.1;3306;acore;s3cret;acore_world"))
        self.assertNotIn("s3cret", status.redact("password=s3cret"))
        self.assertEqual(status.redact("Access denied (using password: YES)"), "Access denied (using password: YES)")

    def test_zone_names_come_from_the_area_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = [12] + [0] * 10 + [1] + [0] * 24
            strings = b"\0Elwynn Forest\0"
            (Path(tmp) / "dbc").mkdir()
            (Path(tmp) / "dbc" / "AreaTable.dbc").write_bytes(
                struct.pack("<4s4i", b"WDBC", 1, 36, 144, len(strings)) + struct.pack("<36i", *record) + strings)
            self.assertEqual(status.zone_names(tmp), {12: "Elwynn Forest"})

    def test_down_server_shows_no_bots_and_does_not_ask_the_database(self):
        bots, error = status.bot_status({}, {"state": "down"}, "/nowhere")
        self.assertEqual((bots["online"], bots["list"], error), (0, [], None))

    def test_snapshot_data_cannot_break_out_of_its_script_tag(self):
        html = status.page({"x": "</script><b>"}, None)
        self.assertNotIn("</script><b>", html)
        embedded = html.split('id="snapshot">')[1].split("</script>")[0]
        self.assertEqual(json.loads(embedded)["data"]["x"], "</script><b>")


if __name__ == "__main__":
    unittest.main()
