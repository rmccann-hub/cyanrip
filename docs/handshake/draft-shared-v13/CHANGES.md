# Next shared-document version: what changed and why

Drafted 2026-12-08 from the three files at `cyanrip@f2cab437`, each byte-identical to Platterpus's copy at `platterpus@2c21a423` by `tools/seam-sync-check.py --fetch`:

- `PROTOCOL.md` v12: sha256 `091e3863…6946a93f`, 2,067 lines;
- `seam-rules.md` v10: `505ba476…f39ac1fb1`, 441 lines;
- `OWNERSHIP.md` v4: `86f3750c…981515a8438`, 215 lines.

Neither repository's copy was edited. Three files change, to `PROTOCOL.md` v13, `seam-rules.md` v11 and `OWNERSHIP.md` v5. `seam-commands.md` is not in this folder: both trees already hold it at `0d2ae588…`, which v13 names by its hash.

Scope: cyanrip's round 45 lap 3 S18, (a) to (e), which Platterpus's lap 4 S16 accepted as given. Nothing else.

Kinds: **(a)** a word S18 names, replaced in place; **(b)** mechanical; **(c)** text S18 asks for in its own words; **(d)** drafted here, for Platterpus to accept or amend.

## PROTOCOL.md, v12 to v13

| # | v12 | v13 | Old | New | Source | Kind |
|---|---|---|---|---|---|---|
| P1 | :1 | :1 | `# Handshake protocol v12` | `# Handshake protocol v13` | S18 (e) | b |
| P2 | :233, §3a | :233 | `named the pin under review` | `named the build under test` | S18 (a) | a |
| P3 | :750, §6a-bis | :750 | `10 test pins` | `10 trial builds` | S18 (b) | a |
| P4 | :760, R1 | :760 | `regression in the pin under review` | `regression in the build under test` | S18 (a) | a |
| P5 | :988, §6a table | :988 | `**test pin** (`HANDSHAKE-TEST-PIN`)` | `**trial build** (`HANDSHAKE-TEST-PIN`)` | S18 (b) | a |
| P6 | :990, §6a | :990 | `A test pin is not a release` | `A trial build is not a release` | S18 (b) | a |
| P7 | :992, §6a | :992 | `only a test pin still refuses` | `only a trial build still refuses` | S18 (b) | a |
| P8 | :993, §6a | :993 | `so a test pin is needed only` | `so a trial build is needed only` | S18 (b) | a |
| P9 | :996, §6a | :996 | `the same test pin` | `the same trial build` | S18 (b) | a |
| P10 | :1001, §6a | :1001 | `agree the test pin` | `agree the trial build` | S18 (b) | a |
| P11 | :1203, C17 | :1203 | `a test pin is not a release` | `a trial build is not a release` | S18 (b) | a |
| P12 | :1204, C18 | :1204 | `the test pin must not be mistaken` | `the trial build must not be mistaken` | S18 (b) | a |
| P13 | after :2067 | :2068-2103 | none | `## 21. Changes in v13`, in §20's shape: summary, two bullets, the versions v13 names, declaring 13, and *What v13 does not do* | S18 (e) | d |

Lines 1325 to 2067 of v12 (§10 to §20) are byte-identical at v13:1325-2067. No line is rewrapped: each replacement changes a line's length and nothing else. Those are 11 of the 16 lines across the three files that held either term, and S18 lists all 16; the field `HANDSHAKE-TEST-PIN` keeps its name at every use.

## seam-rules.md, v10 to v11

| # | v10 | v11 | Old | New | Source | Kind |
|---|---|---|---|---|---|---|
| R1 | :21 | :21 | `Format version: **10** (`SEAM-RULES-VERSION: 10`)` | `**11**`, `SEAM-RULES-VERSION: 11` | S18 (e) | b |
| R2 | :202, S-13 | :202 | `regression in the pin under review.` | `regression in the build under test.` | S18 (a) | a |
| R3 | :210, S-13's table | :210 | `test pins declared` | `trial builds declared` | S18 (b) | a |
| R4 | :240, S-15 | :240 | `S-15 — An agreed test pin does not move for the rest of the round` | `S-15 — The agreed build under test does not move for the rest of the round` | S18 (c), its words | c |
| R5 | :243, S-15 | :243-244 | the rule's paragraph ends `…the next round reviews them.` | adds *"A trial build, when one is agreed, is named apart from it, in `HANDSHAKE-TEST-PIN`."* | S18 (c), its words | c |
| R6 | :246, S-15 | :247 | `ten test pins` | `ten trial builds` | S18 (b) | a |
| R7 | after :439 | :441-449 | none | the paragraph `**v11 corrects two names and S-15's heading, and changes no rule.**`, in the shape of v6 to v10's | S18 (e) | d |

## OWNERSHIP.md, v4 to v5

| # | v4 | v5 | Old | New | Source | Kind |
|---|---|---|---|---|---|---|
| O1 | :3 | :3 | `**OWNERSHIP-VERSION: 4**` | `**OWNERSHIP-VERSION: 5**` | S18 (e) | b |
| O2 | :98, §4 table | :98 | `The pin under review` | `The build under test` | S18 (a) | a |
| O3 | after :215 | :216-225 | none | `## 10. Changes in v5`, in §8 and §9's shape | S18 (e) | d |

## Placement and picks

- **R5** is appended to the rule's first paragraph with no blank line, as S18 says the rule *gains* the sentence. The paragraph's last line is split once, after *"A trial"*, so its lines stay within the 80 columns that paragraph wraps at; no other line moves.
- **When v13 governs** (P13, R7; kind d): *"Round 45 closes under v12; v13 governs from round 46"*, and seam-rules v11 *"binds from round 46"*, as v12's §20 said of round 44 and 45. S16 says only that neither side declares 13 until both gates implement it. The other choice would be declaring 13 inside round 45, once both gates implement it there.
- **Left as v12 has it** (P13's last bullet): *build under review*, in R8 point 1 (:831, :835, :867) and §6a (:998). Platterpus's round 44 lap 8 S16 retires it among the terms both projects use, but its list for the shared files names only *pin under review* and *test pin*, which S18 took and this text changes.

## Hashes

| File | v13 sha256 | Lines |
|---|---|---|
| `PROTOCOL.md` | `130557b9da897515c0c42f1290d0528b4a454d2b88a4ec1b9bbb42acd0899445` | 2,103 |
| `seam-rules.md` | `2bda4e67b24da5bb8fdff7bb0eec5a0c3689e9e1f920b417cecde5bd504fedef` | 451 |
| `OWNERSHIP.md` | `19b787fca05fa42d1cf50d201e582900301d07efad73de33d61affc15bf44f02` | 225 |
