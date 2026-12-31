# Cloud setup validation

Codex ran these checks on Debian 13 amd64 with five build jobs. The original server
revision was `9807cfc3f` with module `43b4ac64`. Repeating the build at `3d6a11994`
updated the revision object and relinked the binaries in 35 seconds.

| Check | Result |
|---|---|
| Toolchain | Git 2.56.1, gh 2.46.0, Clang 19.1.7, CMake 3.31.6, Go 1.27.5, Python 3.12.14 |
| Database readiness | MySQL 8.0.46 and PostgreSQL 17.12 answered SQL before and after restart |
| Release build | Auth, world with Playerbots, and unit tests built in 1 h 40 min 53 s including a Boost library retry |
| Storage | 51 GiB free after the initial build, 2.0 GiB build tree, 361 MiB compiler cache |
| Client data | v20.0, 3.1 GiB unpacked outside Git |
| Unit suite | 6,604 passed, 5,479 conditional skips, one disabled, zero failures |
| Go | Module verification, internal tests and compilation with the e2e tag passed |
| Ticket CLI | Listing and authenticated claim and note operations succeeded |
| Warm installation | Two consecutive installs preserved all three binaries |

The SQL style checker tried to fetch a missing `origin/master`. The fork uses
`Playerbot`. No SQL was changed. The C++ style check passed.

This verifies the setup machine. A fresh published task, an actual Claude Code session
and live gameplay remain separate checks. See [setup instructions](CODEX-ENVIRONMENT.md).
