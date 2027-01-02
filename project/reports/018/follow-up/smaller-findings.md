# Smaller findings of the ticket 18 review

Follows [the fix for the waiting world](world-waits.md), which has to be merged first. The bots part is in the module
branch of the same name.

| Finding | What happens now |
| --- | --- |
| Gold and trade logs were written before the commit, so a refused trade, buyout or cash on delivery was logged as done | The gold log is part of the same commit. The text logs follow it. |
| The auction log had lost the account, address and owner | They are back. Bids and buyouts are told apart. |
| Guild bank money and gold from mail were saved without the inventory. An item sold just before could come back after a crash. | Both are saved together, as for bids. If the save fails, the player is loaded again. |
| Bots no longer said whether a deposit worked, or that taking mail failed (module) | They report the result once it is saved, in the nine supported languages. |
| A bot's deposit was dropped while another member's change of the bank was being saved (module) | It waits for its turn. |

## Checks

| Check | Result |
| --- | --- |
| Unit tests | 6,612 passed |
| Queue held for 2 s, 9 cases | pass, no standstill over 1 s |
| Trade and guild suites | 9 passed |
| Trade and bid lines in the server log | present, with account, address and names |
| The new bot texts | applied by the updater, 4 rows |
| C++ code style, both repositories | passes |

No test covers a refused trade in the log, a crash between a sale and a deposit, or the bot messages in the game. The
translations were written by Claude and not checked by native speakers.

## Left as they are

- **Language columns.** The bot guild and arena name tables need every `name_<language>` column. The module ships them.
  Only a hand-made table without them stops the startup.
- **Late failures.** Sending mail and creating or cancelling an auction report success before the commit. This is older
  than ticket 18 and never stopped the world. It changes three handlers, so it needs its own ticket.
- **Inline SQL.** `CharacterDatabaseCleaner` and `PlayerDump` still build SQL in place. Ticket 22 covers them.
- **Arena teams.** `LoadArenaTeamFromDB` and `LoadMembersFromDB` take prepared results since ticket 18. Nothing outside
  the core calls them in this project.
