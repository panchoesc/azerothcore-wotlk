# Checks before a merge

Every pull request in `panchoesc/azerothcore-wotlk` and `panchoesc/mod-playerbots` gets these checks, whoever
wrote it. Nobody approves a passing pull request by hand, so do not weaken a check to make one pass.

| Check | What it needs |
| --- | --- |
| Rules | The title, commits, description, files and style follow the written rules |
| Build and tests | Both forks build together and pass every test below. Skipped when only documentation changed |
| AI review | A separate model found nothing that must be fixed first. It runs outside this repository |

GitHub takes the workflows and `project/gate/` from `Playerbot`, not from the pull request. A change to them takes
effect after its own merge. To try one first, add your branch to `push` in `project-gate.yml`, and remove it again
before the merge. Such a run reports as `Build and tests of a branch`.

What the checks cannot stop, so a reviewer has to look for it:

- Tests and the build itself come from the pull request, so it can weaken a test.
- The AI review can miss a serious bug. Of two reviews of the same files, only the second found one. A pass does not
  replace the tests or reading the change.
- A new workflow in a branch could report under the name of a required check.
- A check is not repeated when the main branch moves. The same tests run again after each merge. If that run fails,
  fix or revert before anything else merges, except for the other half of a pair.

## Order of work

The AI review is limited to a number per month, and every new commit needs a new one, even if only a message changed.
So ask for it last:

1. Review the whole change yourself against the rules in `AGENTS.md`. Fix what you find, commit, and repeat until
   nothing is left that must be fixed.
2. Post the self-review for the final commit. Get `Rules` and `Build and tests` passing on it, in both pull requests
   of a pair.
3. Ask for the AI review, once for the pair. It does not start while either check is missing or red.
4. Fix all its findings in one batch. Then start again at step 1.

## Rules

Run it before you push, from the server checkout, with both commits fetched:

```bash
GITHUB_TOKEN=... python3 -B project/gate/policy.py azerothcore-wotlk <number> --tree .
```

- Title and commits: `type(Scope): Summary`, 72 characters at most, no final period. Each commit says why in its body.
- No personal email address as committer.
- Description: every section of the repository's template that `policy.py` lists, what is untested and the next task.
- Self-review: post the report as a comment, with its `Outcome` and `Reviewed` lines. Then put
  `Reviewed commit: <full commit>` under the self-review heading. A new commit needs a new review.
- No edits to SQL snapshots, no client data, nothing that looks like a common kind of secret. New source files have the licence header.
- Changed lines are at most 120 characters. The server's style scripts pass. They do not cover
  the SQL of mod-playerbots.

A branch that merges upstream is excused from the SQL, line length and header rules for the whole change.

## Build and tests

A server and a bots pull request with the same branch name are tested together, as they are at that moment. After
the last push to either, turn the other one into a draft and back, which tests it again with the final partner.
Merge only when both are green, right after each other, the server first.

To repeat the tests without a new commit, turn the pull request into a draft and back. Editing the description repeats
only the rules.

| Step | Fails when |
| --- | --- |
| Build, unit and project tests | Something does not compile or a test fails |
| Smoke, trade and item tests | A test player cannot log in, trade or recover items on a live realm |
| Dropped connections | A write is lost or saved twice when MySQL goes away, or two competing moves duplicate gold or items |
| Bot run | 20 bots do not stay online for 10 minutes, the world stands still for over 5 seconds, the server does not stop cleanly, or an item ends up in two places |

The dropped-connection tests run the real driver and statements with a test program, not with a live player.
Mail, auctions and logins during a lost connection have no live test yet. Windows and macOS are not built.

`run.sh` holds the steps. It expects the server in `./core` and the bots in `./bots`, and writes to `./ac`.
A change to a header that much of the server includes can take about 90 minutes to build. Most take far less.

## Other reviewers

Codex or a person may review too. Codex reads `Code Review Rules` in `AGENTS.md`. Their review is not required, but
every comment thread must be resolved before the merge. Fix it, or reply with why it does not apply, then resolve it.

## GitHub settings

GitHub blocks `pull_request_target` in public repositories unless the owner allows it. Without that, both checks end
in `startup_failure` with no jobs, which is not a pass. In each fork an owner adds a policy under Settings, Actions,
Policies. It targets `project-gate.yml` and `project-rules.yml`, and its "Restrict events" allows
`pull_request_target` and `push`.

`ruleset.json` makes GitHub enforce the checks: no direct push, no force push, no merge without all three checks
or with an unresolved comment thread, and nobody is exempt. An owner imports it in each
fork under Settings, Rules, Rulesets, New ruleset, Import a ruleset.
`15368` is the id of GitHub Actions, so a status set by hand cannot stand in for the first two checks.
