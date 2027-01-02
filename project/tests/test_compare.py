"""The parts of the query comparison that need no database."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

os.environ.setdefault("AC", "/tmp")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "compare"))
import characters  # noqa: E402
import run  # noqa: E402


class Compare(unittest.TestCase):
    def test_todo_names_exactly_the_failing_statements(self):
        self.assertEqual(run.check_todo({"A": "no"}, ["A"]), [])
        self.assertIn("A fails", run.check_todo({"A": "no"}, [])[0])
        self.assertIn("A works", run.check_todo({}, ["A"])[0])

    def test_numbered_bindings(self):
        self.assertEqual(run.numbered("a = ? AND b = ?"), "a = $1 AND b = $2")

    def test_table_names_are_quoted(self):
        self.assertEqual(run.quoted(True, "groups(leaderGuid, rank)"), '"groups"("leaderguid", "rank")')
        self.assertEqual(run.quoted(False, "groups"), "`groups`")

    def test_a_case_must_do_something(self):
        self.assertTrue(run.idle(["0 result", "0 state", "a\t1"], ["a\t1"]))
        self.assertFalse(run.idle(["0 result", "0 state", "a\t2"], ["a\t1"]))
        self.assertFalse(run.idle(["0 result", "x", "0 state", "a\t1"], ["a\t1"]))

    def test_areas_cannot_replace_each_other(self):
        area = SimpleNamespace(__name__="one", rows={}, cases={"A": [()]}, todo=["B"])
        self.assertEqual(characters.combine([area])[1:], ({"A": [()]}, ["B"]))
        with self.assertRaises(ValueError):
            characters.combine([area, area])

    def test_every_listed_statement_exists(self):
        names = run.catalog(Path("characters.sql"))
        self.assertEqual([n for n in [*characters.cases, *characters.todo] if n not in names], [])


if __name__ == "__main__":
    unittest.main()
