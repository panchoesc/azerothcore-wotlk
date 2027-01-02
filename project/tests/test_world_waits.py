from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
# Publishes results that are ready. It waits only while the server stops or an account is deleted.
ALLOWED = ROOT / "project/game/PendingTransfers.cpp"


class WorldWaitTest(unittest.TestCase):
    def test_gameplay_never_waits_for_a_queued_commit(self):
        found = []
        for directory in ("src/server/game", "src/server/scripts", "project/game"):
            for path in (ROOT / directory).rglob("*.*"):
                if path.suffix in (".cpp", ".h") and path != ALLOWED and re.search(
                        r"m_future\s*\.\s*(get|wait)\s*\(|DatabaseTiming::Wait\s*\(", path.read_text(errors="replace")):
                    found.append(str(path.relative_to(ROOT)))
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
