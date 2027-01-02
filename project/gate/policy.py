"""Check a pull request against the written rules. Reads the change as data and never runs it. See README.md."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.request

OWNER = "panchoesc"
REPOS = {"azerothcore-wotlk": "Playerbot", "mod-playerbots": "master"}
TEMPLATES = {"azerothcore-wotlk": "pull_request_template.md", "mod-playerbots": "PULL_REQUEST_TEMPLATE.md"}
SUBJECT = re.compile(r"(feat|fix|refactor|style|docs|test|chore|ci|perf|build|revert)"
                     r"\([A-Z][\w-]*( [\w-]+)*(/[\w-]+( [\w-]+)*)*\): [A-Z0-9`].*[^.\s]")
TRAILER = re.compile(r"(co-authored-by|signed-off-by|claude-session|refs?|closes|fixes): ?\S", re.I)
SECTIONS = {
    "azerothcore-wotlk": ["Changes Proposed", "Tests Performed", "How to Test the Changes",
                          "Known Issues and TODO List", "Self-review"],
    "mod-playerbots": ["Pull Request Description", "How to Test", "Impact Assessment", "AI Use and Self-Review",
                       "Code Provenance", "Checklist"],
}
FROZEN = {
    "azerothcore-wotlk": r"data/sql/(base|archive)/|data/sql/updates/db_[^/]+/",
    "mod-playerbots": r"data/sql/[^/]+/base/|data/sql/playerbots/(create|archive)/",
}
CLIENT_DATA = re.compile(r"\.(dbc|db2|map|vmtree|vmtile|vmo|mmap|mmtile|mpq)$|(^|/)\.env(\.local)?$", re.I)
SECRETS = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30}|github_pat_\w{30}|sk-ant-[\w-]{20}"
                     r"|sk-proj-[\w-]{20}|AKIA[0-9A-Z]{16}|xox[abp]-[\w-]{20}"
                     r"|discord(app)?\.com/api/webhooks/\d"
                     r"|\b[a-z][a-z0-9+.-]{1,15}://[^\s/:@]{1,80}:(?!acore@)[^\s/@${<]{1,80}@\w")
PERSONAL = re.compile(r"@(gmail|googlemail|hotmail|outlook|live|icloud|me|yahoo|proton|protonmail)\.\w+$", re.I)
CODE = re.compile(r"\.(cpp|h|py|sh|cmake|sql)$")
DOCS = re.compile(r"\.md$|^docs?/|^\.agents/|^project/(docs|reports)/")


def docs_only(paths):
    return bool(paths) and all(DOCS.search(path) for path in paths)


def uncomment(text):
    return re.sub(r"<!--.*?-->", "", text or "", flags=re.S)


def sections(body, template=""):
    """The text under each heading, without the lines that the template already had."""
    given = {line.strip() for line in uncomment(template).splitlines() if not line.startswith("## ")}
    body = "\n".join(line for line in uncomment(body).splitlines() if line.strip() not in given)
    body = re.sub(r"^\s*[-*] *\[ \].*$", "", body, flags=re.M)  # a box nobody ticked says nothing
    parts = re.split(r"^## +(.+?)[ :]*$", body, flags=re.M)
    found = {}
    for name, text in zip(parts[1::2], parts[2::2]):
        found[name.strip().lower()] = text.strip()
    return found


def check_subject(what, text):
    if text.startswith('Revert "'):  # what git and GitHub write
        return
    if len(text) > 72:
        yield f"{what} is {len(text)} characters, the limit is 72: {text}"
    if not SUBJECT.fullmatch(text):
        yield f"{what} is not `type(Scope): Summary` without a final period: {text}"


def check_commit(commit):
    name = commit["sha"][:10]
    subject, _, body = commit["message"].partition("\n")
    yield from check_subject(f"Commit {name}", subject)
    if not any(line.strip() and not TRAILER.match(line) for line in body.splitlines()):
        yield f"Commit {name} does not say why in its body"
    if PERSONAL.search(commit["email"]):
        yield f"Commit {name} would publish a personal email address as committer"


def check_description(repo, title, body, head, comments, template=""):
    yield from check_subject("The title", title)
    found = sections(body, template)
    for name in SECTIONS[repo]:
        if not found.get(name.lower()):
            yield f"The description has no text under `## {name}`"
    text = uncomment(body)
    for word, meaning in (("untested", "what is untested"), ("next", "the next suggested task")):
        if not re.search(rf"\b{word}\b", text, re.I):
            yield f"The description does not say {meaning} (use the word \"{word}\")"
    if not re.search(rf"^\W*Reviewed commit\W+{head}\b", text, re.M | re.I):
        yield f"The description needs the line `Reviewed commit: {head}`. Every new commit needs a new self-review"
    reports = [note for note in [text, *comments] if re.search(rf"^\W*Reviewed\b(?! commit).*{head[:12]}", note, re.M)
               and re.search(r"^\W*Outcome\b", note, re.M) and "unpinned" not in note]
    if not reports:
        yield f"No self-review report for {head[:12]}. Post it as a comment with its Outcome and Reviewed lines"


def check_files(repo, changes, upstream=False):
    """Changes map a path to (git status, [added (line number, text)], number of removed lines that were too long)."""
    for path, (status, added, _) in changes.items():
        if re.search(r'["\\\x00-\x1f]', path):
            yield f"{path!r} has a file name that the checks cannot read"
        if re.match(FROZEN[repo], path) and not upstream:
            yield f"{path} is a protected SQL snapshot. Add a dated update instead"
        if CLIENT_DATA.search(path) and status != "D":
            yield f"{path} looks like client data or private settings. This repository is public"
        for number, line in added:
            if SECRETS.search(line):
                yield f"{path}:{number} looks like a secret. Remove it and replace the secret"


def check_code(changes):
    """Here a renamed file counts as edited, not as new."""
    for path, (status, added, already_long) in changes.items():
        if not CODE.search(path):
            continue
        # Editing a table row that was too long before is fine. Adding one is not.
        too_long = [(number, len(line)) for number, line in added if len(line) > 120]
        if not path.endswith(".sql") and len(too_long) > already_long:
            for number, length in too_long:
                yield f"{path}:{number} is {length} characters, the limit is 120"
        if (status == "A" and re.match(r"src/.*\.(h|cpp)$", path) and
                "GNU" not in "\n".join(line for _, line in added[:20])):
            yield f"{path} is a new source file without the licence header"


def parse_diff(names, diff):
    changes = {}
    for row in names.splitlines():
        status, *paths = row.split("\t")
        changes[paths[-1]] = [status[0], [], 0]
    path, number = None, 0
    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            path = None
        elif path is None and line.startswith("+++ "):
            path = line[6:].rstrip("\t") if line.startswith("+++ b/") else None
            path = path or ""
        elif line.startswith("@@ "):
            number = int(re.search(r"\+(\d+)", line)[1])
        elif path in changes and line.startswith("+"):
            changes[path][1].append((number, line[1:].rstrip("\r")))
            number += 1
        elif path in changes and line.startswith("-") and len(line.rstrip("\r")) > 121:
            changes[path][2] += 1
    return changes


def git(tree, *args):
    return subprocess.run(["git", "-c", "core.quotePath=false", "-C", tree, *args], check=True,
                          stdout=subprocess.PIPE).stdout.decode(errors="replace")


def read_changes(tree, base, head, renames="--no-renames"):
    span = f"{base}...{head}"
    options = ("--no-ext-diff", "--no-textconv", "--no-color", "--text", renames)
    return parse_diff(git(tree, "diff", *options, "--name-status", span), git(tree, "diff", *options, "-U0", span))


def read_commits(tree, base, head, *options):
    log = git(tree, "log", *options, "--format=%H%x1f%P%x1f%ce%x1f%B%x1e", f"{base}..{head}")
    for entry in log.split("\x1e"):
        if entry.strip():
            sha, parents, email, message = entry.strip().split("\x1f")
            yield dict(sha=sha, parents=parents.split(), email=email, message=message.strip())


def style(tree, rules, changes, upstream):
    """Run the trusted copy of the style scripts over the changed tree."""
    for script, prefix in (("codestyle-cpp.py", "src/"), ("codestyle-sql.py", "data/")):
        path = Path(rules).resolve() / "apps/codestyle" / script
        if script.endswith("sql.py") and upstream:
            continue  # it refuses changes to the snapshots that upstream maintains
        if path.exists() and any(name.startswith(prefix) for name in changes):
            run = subprocess.run([sys.executable, "-I", path], cwd=tree, text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if run.returncode:
                print(run.stdout)
                yield f"{script} failed, its output is above"


def api(path):
    request = urllib.request.Request("https://api.github.com/" + path)
    request.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.load(reply)


def from_upstream(repo, commits):
    """True when the branch merges a commit that the upstream project already has."""
    for commit in commits:
        for parent in commit["parents"][1:]:
            try:
                compared = api(f"repos/mod-playerbots/{repo}/compare/{REPOS[repo]}...{parent}?per_page=1")
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
                continue  # upstream has never seen this commit
            if compared["status"] in ("behind", "identical"):
                return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", choices=REPOS)
    parser.add_argument("number", type=int)
    parser.add_argument("--tree", required=True, help="checkout that holds the base and the pull request's head")
    parser.add_argument("--rules", default=".", help="trusted server checkout with apps/codestyle")
    args = parser.parse_args()
    pull = api(f"repos/{OWNER}/{args.repo}/pulls/{args.number}")
    head, base = pull["head"]["sha"], pull["base"]["sha"]
    if pull["base"]["ref"] != REPOS[args.repo] or (pull["head"]["repo"] or {}).get("full_name") != \
            f"{OWNER}/{args.repo}":
        raise SystemExit(f"Only branches of {OWNER}/{args.repo} that target {REPOS[args.repo]} can be checked")
    comments = [note["body"] for page in (1, 2, 3)
                for note in api(f"repos/{OWNER}/{args.repo}/issues/{args.number}/comments?per_page=100&page={page}")]
    commits = list(read_commits(args.tree, base, head))
    changes = read_changes(args.tree, base, head)
    upstream = from_upstream(args.repo, commits)
    if upstream:  # upstream's own commits follow upstream's rules
        commits = list(read_commits(args.tree, base, head, "--first-parent"))
    template = git(args.tree, "show", f"{base}:{TEMPLATES[args.repo]}")
    problems = list(check_description(args.repo, pull["title"], pull["body"], head, comments, template))
    for commit in commits:
        if len(commit["parents"]) == 1:
            problems += check_commit(commit)
    problems += check_files(args.repo, changes, upstream)
    if not upstream:
        problems += check_code(read_changes(args.tree, base, head, "-M"))
    problems += style(args.tree, args.rules, changes, upstream)
    if upstream:
        print("This branch merges upstream, so protected SQL, line length and licence headers were not checked.")
    for problem in problems:
        print("-", problem)
    print(f"{len(problems)} problems in {len(commits)} commits and {len(changes)} files at {head}")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
