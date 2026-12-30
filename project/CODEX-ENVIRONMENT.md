# Codex cloud environment

Needs a computer: OpenAI's guide says environments are created on the web or in the desktop app.
Untested: nobody has run this setup yet, and OpenAI's screens may differ slightly.

1. In ChatGPT, start a new Codex task and choose **Work in**, then **Cloud**.
2. Open **Select environment**, then **Create environment**. Connect GitHub if it asks, and allow both forks
   and the private `wow-tasks` repository.
3. Pick those three repositories, then **Get started**.
4. If Codex accepts instructions during setup, paste the text below.
5. Keep internet access restricted. Turn on the package managers preset and add the domains below.
6. Read the setup report, then **Publish**.

No secrets are needed. Every database is local and disposable.

## Allowed domains

```text
github.com
api.github.com
codeload.github.com
raw.githubusercontent.com
objects.githubusercontent.com
release-assets.githubusercontent.com
proxy.golang.org
sum.golang.org
```

If setup reports another blocked site, check that it is an official source before adding it.

## Setup text

```text
Prepare this environment. Do not change or commit any source code.

Repositories: azerothcore-wotlk (branch Playerbot) is the server core. mod-playerbots (branch master) is a module that must appear at azerothcore-wotlk/modules/mod-playerbots. Link it there.

Install, following azerothcore-wotlk/.github/workflows and apps/installer:
- clang, cmake, make, ccache, git, GitHub CLI (gh), Python 3.10 or newer, curl, unzip, jq
- Boost, OpenSSL, bzip2, readline and ncurses development packages
- MySQL 8 server and client development package, running locally
- PostgreSQL server and libpq development package, for later work
- Go 1.26 or newer, for the e2e tests

Then:
1. Build the auth server, world server and unit tests in Release mode with ccache, so later tasks start warm. Use the job count from nproc, and use fewer jobs if memory runs out.
2. Download the client data with ./acore.sh client-data, outside git.
3. Make the start instructions start MySQL and PostgreSQL and check that both answer.

Report the build time, free disk space, free memory, and anything blocked, failed or skipped.
```

## First task

Once the rules are in the core fork and a ticket is ready, start a cloud task in this environment with:

```text
Read AGENTS.md, then start the next ready ticket.
```
