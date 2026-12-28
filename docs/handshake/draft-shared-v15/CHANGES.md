# Shared texts, v15: what changes and why

**Accepted whole by both sides, and landed in neither tree: it lands in both once round 48 closes.** Platterpus's round 48 lap 4 S9 took the first drafts, with one cell of `seam-commands.md` as they give it; its lap 6 S6 and S8 took P11, R1, R3, R5, R6 and `lap-format.md`, and added R7, which our lap 7 took. Drafted 2026-12-27, the first three files from the three at `cyanrip@14753562`, each byte-identical to Platterpus's copy at `platterpus@824e18bc` by `tools/seam-sync-check.py --fetch`. `OWNERSHIP.md` stays v5. They land after round 48 closes, in both trees, and this folder goes with them.

Kinds: **(a)** text already agreed or proposed in a lap, in its words; **(b)** mechanical; **(d)** drafted here, for Platterpus to accept or amend.

## PROTOCOL.md, v14 to v15

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| P1 | line 1 | `v14` becomes `v15` | | b |
| P2 | §1's table | where each side stores rounds, as it is | their round 48 lap 2 S32 | b |
| P3 | §3, after the required fields | the five fields, defined and optional | our lap 1 S33, their lap 2 S31 | d |
| P4 | §5b step 5 | a lap whose source cannot be placed closes nothing | their lap 2 S7 | d |
| P5 | §6a-bis | round 7 ran 39 laps, not 37 | their lap 2 S32; `seam-rules.md` S-13 | b |
| P6 | §6b's end | the trial build's field is read by both gates, not *once both sides implement it* | their lap 2 S32 | b |
| P7 | §7 | `--consumer` loses `-u`, retired in `.23` | their lap 2 S32 | b |
| P8 | §8, after C36 | *That last row* is named, C16 | their lap 2 S32 | b |
| P9 | §8, after C53 | C54, and that every row about one file is asked of both sides' files | their lap 2 S5, S6 and S7 | d |
| P11 | §3's five fields | `HANDSHAKE-SHARED-HASHES` gives `lap-format=` too | our owner's word of 2026-12-27 | d |
| P10 | the end | §23, *Changes in v15*, with the five deferred entries retired | our lap 1 S33, their lap 2 S31 | a, d |

## seam-rules.md, v12 to v13

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| R1 | line 21, §5's example and count | 12 becomes 13, and twenty rules twenty-three | | b |
| R2 | after S-20 | S-21, one folder, in their words, with one paragraph of ours: it binds our fork's tools, since the ripper writes where its caller says | their lap 2 S40 | a, d |
| R3 | after S-21 | S-22, where everything stands in every lap, in the words they offer from 2026-12-27, not the ones we first drafted from their lap 2 S41 | `platterpus@d286a56e:docs/cyanrip-handshake.md`, §7.7n | a |
| R5 | S-22's end | where the checks are named, and the reading before a round opens | our owner's word of 2026-12-27; `tests/parity_rows.py` | d |
| R6 | after S-22 | S-23, one form for every lap, read by both sides' checkers before it is sent | our owner's word of 2026-12-27; `lap-format.md` | d |
| R7 | S-21, after its first paragraph | the one file with a second copy outside the folder, Platterpus's `problems.txt`, in their words | their lap 6 S8 | a |
| R4 | the history's end | v13's paragraph | | d |

## lap-format.md, new, v1

A fifth shared file, at `docs/lap-format.md` in both trees. Our owner asked for both sides to align on *"lap/round testing, formatting, language, etc."* before round 48 closes. What each side did was compared on 2026-12-27, over all 34 laps of rounds 45 to 48, and this is what the file settles.

| # | What | Each side by round 48 | The file says | Who moves |
|---|---|---|---|---|
| L1 | the language's text | in no shared file: a proposal of ours marked *not protocol* and an amendment of theirs, while both checkers gave one answer on every line of every lap | LSL 4 whole, its tables those of both checkers | neither |
| L2 | the header's order | the same, but for `HANDSHAKE-READY-TO-READ`: eighth of theirs, near the end of ours | theirs: near the top | cyanrip |
| L3 | the sections | theirs asks four of its laps that no lap of ours in those rounds had: Corrections, Confirmations, Questions, Explicitly not asking | theirs | cyanrip |
| L4 | where everything stands | on 2026-12-27 each side built the owner's word into its own checker, the two merged a minute apart: seven parts and eleven named checks in theirs, five parts and no names in ours, which also held parity, asks unanswered and the lap's own findings | theirs, with its names, and our three | cyanrip for the parts; Platterpus for the three |
| L5 | a statement's length | the text asked for one sentence; the middle statement of either side has about 60 words, and 15 of 1,230 ran past 200, the longest 465 | one claim, 200 words at most, counted by a checker | both |
| L6 | the terms | one list, the same words retired on both sides; neither checked a lap against it | a lap is checked | both |
| L7 | a lap's test before it is sent | ours read by both sides' checkers, by hand; we found no written step of theirs that runs ours | both checkers, and D7 names the other's commit | Platterpus |
| L8 | the reading of a run | ours in a README beside the run; theirs in its laps and `TASKS.md`, with no README in a run's folder since round 34 | a README with three named parts, from both | Platterpus |
| L9 | the handoff to our owner | the same block, whose turn it is on a line of its own in theirs | on the block's first line | Platterpus |

## seam-commands.md, by its hash

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| C1 | `--keep-every-read` | R448 will send it, not R134 | their lap 2 S32 | b |
| C2 | `--read-vendor-settings` | drive setup's probe sends it | their lap 2 S32; `platterpus@824e18bc:src/platterpus/adapters/drive_declarations_probe.py:63` | b |
| C3 | `--read-c2` | the Full acceptance run's own drive steps send it, and the damaged-disc script | their lap 2 S32, their lap 4 S9 | b |
| C4 | the title row | confirmed on the rig in round 47's run | their lap 2 S32 | b |
| C5 | §6 | one bullet, R333; the other two are done | their lap 2 S32 | b |

C1 to C5 are Platterpus's own cells, written here at their asking, so theirs is the last word on each.

## What it does not do

It requires no field that was not required, edits no sent lap, and reopens no round. Round 48 closes under v14. Round 49's laps declare 15 once both gates implement it. `lap-format.md` binds from then too; our laps are written to it from round 48 lap 5, and we ask the same of theirs.

## Hashes

| File | sha256 | Lines |
|---|---|---|
| `PROTOCOL.md` | `abcbc105e745ceba428f4d44e7aa55ae0891708edc914614398a0ba5959d91ed` | 2,231 |
| `seam-rules.md` | `a2910f5f4e68dc99f92f74302dacbc2ea5b0de571a25354c0b64e511be04b591` | 525 |
| `lap-format.md` | `ac5c627a938ed3f05c21f62585605c9d65b62827823d38cbbf663e2b39146cf5` | 347 |
| `seam-commands.md` | `f102897557c5c1db89a55f2cabc6764b9cb822a475404d625df49e6d0f7984da` | 641 |
