"""Offline tests for policy.py: python3 -B -m unittest discover -s project/gate"""
from pathlib import Path
import tempfile
import unittest

import policy

HEAD = "0123456789abcdef0123456789abcdef01234567"
GOOD = f"""## Changes Proposed:
Keep a write.
## Tests Performed:
Unit tests pass. Untested: Windows.
## How to Test the Changes:
Run it.
## Known Issues and TODO List:
Next: ticket 2.
## Self-review
Reviewed commit: {HEAD}
"""
REPORT = f"# Self-review\n\n**Outcome**: 1 fixed\n\n**Reviewed**: `{HEAD}` a...b\n"


def description(body=GOOD, title="fix(Core/Database): Keep a write", comments=(REPORT,), head=HEAD):
    return list(policy.check_description("azerothcore-wotlk", title, body, head, list(comments)))


def commit(message, email="1+bot@users.noreply.github.com"):
    return list(policy.check_commit(dict(sha=HEAD, message=message, email=email)))


def files(path, *lines, status="M", repo="azerothcore-wotlk", long=0, **options):
    changes = {path: (status, list(enumerate(lines, 1)), long)}
    return [*policy.check_files(repo, changes, **options), *policy.check_code(changes)]


class Description(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(description(), [])

    def test_titles(self):
        for title in ("Bind inline character queries", "fix(core): Keep a write", "fix(Core): keep a write",
                      "fix(Core): Keep a write.", "fix(Core): " + "K" * 72):
            self.assertTrue(description(title=title), title)
        for title in ("docs(Project): Point core agents to rules", "fix(DB/SAI): Missing spell to NPC Hogger",
                      "refactor(Core/Database): Bind inline character queries by name"):
            self.assertEqual(description(title=title), [], title)

    def test_empty_or_commented_section(self):
        self.assertIn("Tests Performed", description(GOOD.replace("Unit tests pass. Untested: Windows.",
                                                                  "<!-- untested -->"))[0])

    def test_subheadings_and_unticked_boxes(self):
        steps = GOOD.replace("Run it.", "### Steps\n1. Run it.")
        self.assertEqual(description(steps), [])
        self.assertEqual(len(description(GOOD.replace("Run it.", "- [ ] This can be tested"))), 1)
        self.assertEqual(description(title='Revert "fix(Core/Database): Keep a write"'), [])

    def test_unfilled_template(self):
        for repo, path in policy.TEMPLATES.items():
            template = Path(__file__).with_name("none")
            for folder in Path(__file__).resolve().parents[2], Path(__file__).resolve().parents[2] / "modules" / repo:
                template = folder / path if (folder / path).exists() else template
            if template.exists():
                found = policy.sections(template.read_text(), template.read_text())
                self.assertEqual([name for name in policy.SECTIONS[repo] if found.get(name.lower())], [], repo)

    def test_new_commit_needs_new_review(self):
        self.assertEqual(len(description(head="f" * 40)), 2)

    def test_report(self):
        self.assertEqual(len(description(comments=())), 1)
        self.assertEqual(len(description(comments=(REPORT.replace("a...b", "unpinned"),))), 1)
        self.assertEqual(len(description(comments=("Looks good at " + HEAD,))), 1)


class Commits(unittest.TestCase):
    def test_format(self):
        self.assertEqual(commit("fix(Core): Keep a write\n\nIt was dropped."), [])
        self.assertEqual(len(commit("fix(Core): Keep a write")), 1)
        self.assertEqual(len(commit("fix(Core): Keep a write\n\nCo-Authored-By: A <a@b.c>")), 1)
        self.assertEqual(len(commit("Align formatting\n\nReason.")), 1)

    def test_personal_email(self):
        self.assertEqual(len(commit("fix(Core): Keep a write\n\nReason.", "someone@gmail.com")), 1)


class Files(unittest.TestCase):
    def test_protected_sql(self):
        for path in ("data/sql/base/db_auth/a.sql", "data/sql/updates/db_world/a.sql"):
            self.assertEqual(len(files(path)), 1)
            self.assertEqual(files(path, upstream=True), [])
        self.assertEqual(files("data/sql/updates/pending_db_world/a.sql"), [])
        self.assertEqual(len(files("data/sql/playerbots/base/a.sql", repo="mod-playerbots")), 1)
        self.assertEqual(files("data/sql/playerbots/updates/a.sql", repo="mod-playerbots"), [])

    def test_private_content(self):
        self.assertEqual(len(files("data/maps/0004331.map", status="A", upstream=True)), 1)
        self.assertEqual(len(files("a.md", "postgres://admin:" + "hunter2@db.example/x")), 1)
        self.assertEqual(files("a.md", "mysql://acore:" + "acore@localhost/x", "https://github.com/a/b:c"), [])
        self.assertEqual(len(files("a.md", "token gh" + "p_" + "a" * 36, upstream=True)), 1)

    def test_lines_and_header(self):
        self.assertEqual(len(files("src/a.cpp", "x" * 121)), 1)
        self.assertEqual(files("src/a.cpp", "x" * 121, long=1), [])
        self.assertEqual(files("a.md", "x" * 121), [])
        self.assertEqual(len(files("src/a.h", "#pragma once", status="A")), 1)
        self.assertEqual(files("src/a.h", "/* under the terms of the GNU", status="A"), [])

    def test_diff(self):
        names = "M\tsrc/a.cpp\nD\tgone.sql\n"
        diff = ("diff --git a/src/a.cpp b/src/a.cpp\n--- a/src/a.cpp\n+++ b/src/a.cpp\n@@ -1 +7,2 @@\n-" + "x" * 121 +
                "\n+one\n"
                "+++ two\ndiff --git a/gone.sql b/gone.sql\n--- a/gone.sql\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n")
        self.assertEqual(policy.parse_diff(names, diff), {
            
            "src/a.cpp": ["M", [(7, "one"), (8, "++ two")], 1], "gone.sql": ["D", [], 0]})

    def test_moved_file_counts_as_removed(self):
        with tempfile.TemporaryDirectory() as tree:
            def git(*args):
                return policy.git(tree, "-c", "user.name=t", "-c", "user.email=t@localhost", *args)
            git("init", "-q")
            Path(tree, "src").mkdir()
            Path(tree, "docs").mkdir()
            Path(tree, "src/a.cpp").write_text("int a;\n" * 50)
            git("add", ".")
            git("commit", "-qm", "one")
            git("mv", "src/a.cpp", "docs/a.cpp")
            Path(tree, "docs/b.bin").write_bytes(b"\0gh" + b"p_" + b"a" * 36)
            git("add", ".")
            git("commit", "-qm", "two")
            changes = policy.read_changes(tree, "HEAD~1", "HEAD")
            git("mv", "docs/a.cpp", "src/b.cpp")
            git("commit", "-qm", "three")
            renamed = policy.read_changes(tree, "HEAD~1", "HEAD", "-M")
        self.assertEqual(renamed, {"src/b.cpp": ["R", [], 0]})
        self.assertEqual(list(policy.check_code(renamed)), [])
        self.assertEqual({path: status for path, (status, *_) in changes.items()},
                         {"src/a.cpp": "D", "docs/a.cpp": "A", "docs/b.bin": "A"})
        self.assertFalse(policy.docs_only(changes))
        self.assertEqual(len(list(policy.check_files("azerothcore-wotlk", changes))), 1)

    def test_docs_only(self):
        self.assertTrue(policy.docs_only(["AGENTS.md", "project/reports/018/a.json"]))
        self.assertFalse(policy.docs_only(["AGENTS.md", "src/a.cpp"]))
        self.assertFalse(policy.docs_only([]))


if __name__ == "__main__":
    unittest.main()
