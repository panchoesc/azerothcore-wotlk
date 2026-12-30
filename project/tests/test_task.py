"""Tests for project/task: python3 -m unittest discover project/tests

GitHub is replaced by a dictionary, and claims use a real git repository on disk.
"""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import re
import subprocess
import tempfile
import threading
import unittest

PATH = os.path.join(os.path.dirname(__file__), "..", "task")
loader = importlib.machinery.SourceFileLoader("task", PATH)
task = importlib.util.module_from_spec(importlib.util.spec_from_loader("task", loader))
import sys  # noqa: E402
sys.dont_write_bytecode = True
loader.exec_module(task)

BODY = "\n\n".join(f"## {name}\n" + ("- [ ] builds\n- [ ] runs" if name == "Checks" else "Text.")
                   for name in task.SECTIONS)
PR = "https://github.com/panchoesc/azerothcore-wotlk/pull/9"


class TaskTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        subprocess.run(["git", "init", "-q", "--bare", folder.name], check=True)
        self.issues, self.comments, self.merged, self.down = {}, {}, False, False
        saved = task.GIT_URL, task.api
        self.addCleanup(lambda: (setattr(task, "GIT_URL", saved[0]), setattr(task, "api", saved[1])))
        task.GIT_URL, task.api = folder.name, self.api

    def api(self, path, method="GET", data=None):
        if self.down:
            raise task.Unknown("GitHub is down")
        if "/pulls/" in path:
            return {"merged": self.merged}
        match = re.search(r"/issues(?:/(\d+))?(/labels|/comments)?(?:\?|$)", path)
        number, part = int(match[1] or 0), match[2]
        if not number and method == "POST":
            number = len(self.issues) + 1
            self.issues[number] = {"number": number, "title": data["title"], "body": data["body"], "state": "open",
                                   "labels": [{"name": n} for n in data["labels"]], "html_url": f"url/{number}"}
            self.comments[number] = []
            return self.issues[number]
        if not number:
            return [dict(i) for i in self.issues.values() if i["state"] == "open"]
        if part == "/labels":
            self.issues[number]["labels"] = [{"name": n} for n in data["labels"]]
        elif part == "/comments" and method == "POST":
            self.comments[number].append({"body": data["body"], "user": {"login": "x"}, "created_at": "now"})
            return {"html_url": "url"}
        elif part == "/comments":
            return self.comments[number]
        elif method == "PATCH":
            self.issues[number]["state"] = data["state"]
        return dict(self.issues[number])

    def call(self, *argv, session="A"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = task.main([*argv, "--session", session, "--agent", "Tester"])
        return code, out.getvalue()

    def ready(self):
        self.api("repos/x/issues", "POST", {"title": "T", "body": BODY, "labels": ["stage 1", "ready"]})

    def status(self):
        return task.status(self.issues[1])

    def test_new_reports_every_problem_at_once(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md") as file:
            file.write("## Goal\n<!-- hint -->\n")
            file.flush()
            code, out = self.call("new", "--file", file.name)
        self.assertEqual(code, 2)
        for text in ["--title", "--stage", "'## Goal'", "'## Checks'"]:
            self.assertIn(text, out)
        self.assertEqual(self.issues, {})

    def test_blank_template_is_refused(self):
        self.assertEqual(len(task.problems(task.TEMPLATE)), len(task.SECTIONS))

    def test_draft_needs_approval_before_start(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md") as file:
            file.write(BODY)
            file.flush()
            self.assertEqual(self.call("new", "--title", "T", "--stage", "1", "--file", file.name)[0], 0)
        self.assertEqual(self.call("start", "1")[0], 1)
        self.assertEqual(self.call("ready", "1", "--approved", " ")[0], 2)
        self.assertEqual(self.call("ready", "1", "--approved", "go")[0], 0)
        self.assertEqual(self.call("start", "1")[0], 0)

    def test_second_session_is_refused_and_first_resumes(self):
        self.ready()
        self.assertEqual(self.call("start", "1")[0], 0)
        code, out = self.call("start", "1", session="B")
        self.assertEqual(code, 1)
        self.assertIn("held by Tester, A", out)
        self.assertEqual(self.call("start", "1")[0], 0)
        self.assertEqual(sum("Started" in c["body"] for c in self.comments[1]), 1)

    def test_simultaneous_claims_have_one_winner(self):
        class Args:
            agent = "Tester"
        results = []

        def go(name):
            args = Args()
            args.session = name
            results.append(task.claim(1, args))
        threads = [threading.Thread(target=go, args=(f"s{n}",)) for n in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(results), [False] * 5 + [True])

    def test_ask_and_answer_keep_the_claim(self):
        self.ready()
        self.call("start", "1")
        self.assertEqual(self.call("ask", "1", "Which?", session="B")[0], 1)
        self.assertEqual(self.call("ask", "1", "Which?")[0], 0)
        self.assertEqual(self.status(), "waiting on Francisco")
        self.assertEqual(self.call("start", "1")[0], 1)
        self.call("ready", "1", "--approved", "the first")
        self.assertEqual(self.status(), "in progress")
        self.assertEqual(self.call("start", "1")[0], 0)

    def test_done_wants_a_result_per_check_then_closes_after_merge(self):
        self.ready()
        self.call("start", "1")
        self.assertEqual(self.call("done", "1", "--pr", PR, "--result", "ok")[0], 2)
        self.assertEqual(self.call("done", "1", "--pr", PR, "--result", "ok", "--result", "not run: no disk")[0], 0)
        self.assertEqual((self.status(), task.remote_claims()), ("in review", {}))
        self.assertEqual(self.call("done", "1", "--pr", PR)[0], 1)
        self.merged = True
        self.assertEqual(self.call("done", "1", "--pr", PR + "0")[0], 1)
        self.assertEqual(self.call("done", "1", "--pr", PR, session="B")[0], 0)
        self.assertEqual(self.status(), "closed")

    def test_only_francisco_releases_another_session(self):
        self.ready()
        self.call("start", "1")
        self.assertEqual(self.call("release", "1", "--why", "stuck", session="B")[0], 1)
        self.assertEqual(self.call("release", "1", "--why", "stuck", "--approved", "yes", session="B")[0], 0)
        self.assertEqual((self.status(), task.remote_claims()), ("ready", {}))

    def test_released_ticket_can_be_claimed_again(self):
        self.ready()
        self.call("start", "1")
        self.call("release", "1", "--why", "pausing")
        self.assertEqual(self.call("start", "1", session="B")[0], 0)
        self.assertEqual(task.claim_holder(1)[1]["session"], "B")

    def test_unreachable_is_not_empty(self):
        self.down = True
        code, out = self.call("list")
        self.assertEqual(code, 3)
        self.assertNotIn("No open tickets", out)
        self.down = False
        task.GIT_URL = "/nowhere"
        self.assertEqual(self.call("list")[0], 3)


if __name__ == "__main__":
    unittest.main()
