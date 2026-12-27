# Shared texts, v15: what changes and why

**Accepted in Platterpus's round 48 lap 4 S9, with one cell of `seam-commands.md` as they give it, and landed in neither tree. R5 came after, and is for them to accept or amend in our round 48 lap 5.** Drafted 2026-12-27 from the three files at `cyanrip@14753562`, each byte-identical to Platterpus's copy at `platterpus@824e18bc` by `tools/seam-sync-check.py --fetch`. `OWNERSHIP.md` stays v5. They land after round 48 closes, in both trees, and this folder goes with them.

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
| P10 | the end | §23, *Changes in v15*, with the five deferred entries retired | our lap 1 S33, their lap 2 S31 | a, d |

## seam-rules.md, v12 to v13

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| R1 | line 21, §5's example and count | 12 becomes 13, and twenty rules twenty-two | | b |
| R2 | after S-20 | S-21, one folder, in their words, with one paragraph of ours: it binds our fork's tools, since the ripper writes where its caller says | their lap 2 S40 | a, d |
| R3 | after S-21 | S-22, every open item in every lap, in their words | their lap 2 S41 | a |
| R4 | the history's end | v13's paragraph | | d |
| R5 | S-22's end | each side's checker enforces it, what it asks for, and the reading before a round opens | our owner's word of 2026-12-27; `tools/items-delta.py`, `tests/parity_rows.py` | d |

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

It requires no field that was not required, edits no sent lap, and reopens no round. Round 48 closes under v14. Round 49's laps declare 15 once both gates implement it.

## Hashes

| File | sha256 | Lines |
|---|---|---|
| `PROTOCOL.md` | `6a0066a22d59bd98ff83b6b644f10ae9983c33b6891334d64ee57ba0b45a42fb` | 2,231 |
| `seam-rules.md` | `de5eb348ac1cfcdd3e61f5a2c572e4662832a72ea192e543bd29b3167f9773a8` | 516 |
| `seam-commands.md` | `f102897557c5c1db89a55f2cabc6764b9cb822a475404d625df49e6d0f7984da` | 641 |
