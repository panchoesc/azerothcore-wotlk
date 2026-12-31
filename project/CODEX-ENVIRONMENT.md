# Codex cloud environment

Create a cloud environment with the following sibling checkouts.

| Checkout under `/workspace` | Branch |
|---|---|
| `azerothcore-wotlk` | `Playerbot` |
| `mod-playerbots` | `master` |
| `wow-tasks` | `main` |

Grant the GitHub connection access to all three repositories, including the private one.
Keep Internet access restricted and enable the package managers preset for signed system
packages and Go downloads. GitHub authentication is provided by the environment.
No game credentials or client data belong in Git.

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

## Install and publish

Check that `wow-tasks/environment/install.sh` is present on the selected branch before
switching to these instructions. The shared scripts live there so changes can be reviewed
without editing game code. Use this install script in Codex.

```bash
bash /workspace/wow-tasks/environment/platforms/codex.sh
```

The installer links the module without replacing a different checkout. On Debian 13 amd64
it unpacks signed packages under `/workspace/ac/root` as the regular cloud user.
Ubuntu 24.04 also supports installation as root. Both use Ubuntu's MySQL 8.0
(`mysql-server`, `libmysqlclient-dev`). Avoid `./acore.sh install-deps`, which contacts
another package site. Install the Clang coverage runtime for the selected compiler
(`libclang-rt-18-dev` on Ubuntu, plus `libclang-rt-19-dev` for Debian's Clang 19).
The script checks Go 1.26+, GitHub CLI and Python 3.10+.

Allow about 100 minutes for an initial Release build. If the setup window is short,
append `--no-build`, then run `bash "$WOW_ENV/build.sh"` after activation in the first
task. This defers C++ compilation. Warm installs can reuse the existing binaries.
Both CMake compiler launchers use `ccache`. The cache configuration includes

```ini
sloppiness = pch_defines,time_macros,include_file_mtime,include_file_ctime
```

## Startup instructions

Keep the existing isolated checkouts. Source the activation file in each new Bash shell.
Start the local databases once per task and require a successful SQL query from each.

```bash
cd /workspace/azerothcore-wotlk
source /workspace/wow-tasks/environment/activate.sh
bash "$WOW_ENV/start.sh"
bash "$WOW_ENV/verify.sh"
project/task list
```

The full check expects the first build to have finished. Startup never compiles.
Use `bash "$WOW_ENV/build.sh"` for an incremental build and CTest when code changes.
Use `bash "$WOW_ENV/stop.sh"` to stop the databases. Game schemas and server processes
are separate from environment setup.

Review the [validation report](CLOUD-SETUP-REPORT.md) and publish the prepared environment.
Run the startup checks again in a fresh task to confirm the build, cache and client data
were restored. A running database process does not survive a snapshot.
