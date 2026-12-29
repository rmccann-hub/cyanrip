# Shared texts, v16: what changes and why

**Drafted 2026-12-28 and 29 for round 49, accepted by neither side as a text yet, and landed in neither tree.** Each change was agreed in round 48 in the words of a lap, but for the four rows of `seam-commands.md`, which Platterpus's lap 10 S10 asked for; what is new here is where it stands and the sentences around it. Drafted from version 15 as both trees hold it since 2026-12-29. `OWNERSHIP.md` stays v5. This folder goes when they land.

Kinds: **(a)** text already agreed in a lap, in its words; **(b)** mechanical; **(d)** drafted here, for Platterpus to accept or amend.

## PROTOCOL.md, v15 to v16

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| P1 | line 1 | `v15` becomes `v16` | | b |
| P2 | §6a-bis R8 point 3 | a round may review a build made during it, if its lap 1 names it by version and it is published, or named by its commit, before the run that the round closes on begins | their round 48 lap 6 S10 (1), our lap 7 S7 (1) | a, d |
| P3 | §4a's end | *held*, *sent*, *released* and *owner*, each with one meaning | their S10 (2) | a, d |
| P4 | §5a, before *What a mismatch means* | the twelve records Platterpus edited on 2026-12-19, each with both hashes, from its `docs/handshake/README.md`, and what our tree holds of them | their S10 (3), our S7 (3) | a, d |
| P5 | §6c's block | `STATUS-NEWEST-LAP` and `STATUS-NEWEST-LAP-STATE`, first in it | their S10 (4) | a |
| P6 | §3a | `HANDSHAKE-TO-VERSION-CONFIRMED` is retired, and the recipient says only where the version was wrong | their S10 (5) | a, d |
| P7 | the end | §24, *Changes in v16* | | d |

## seam-rules.md, v13 to v14

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| R1 | line 21 | 13 becomes 14 | | b |
| R2 | S-11's last paragraph | the three counts are retired; each row still says what it rests on, and a lap names the tests its fixes added | their S10 (5) | a, d |
| R3 | the history's end | v14's paragraph | | d |

## lap-format.md, v1 to v2

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| L1 | the head | version 2, which binds laps that declare 16; version 1 binds those that declare 15 | | b |
| L2 | §5's table | `logged`, `living`, `read-again`, `sent-by` and `details`, which both sides' tools already hold | their S9, our S6 | a |
| L3 | §5, after the table | a fix is tested beyond the place it was found | our S8, their lap 8 S15 | a, d |
| L4 | §6 | what a failed step means is settled before the run starts | our S6, word for word | a |
| L5 | the history's end | v2's paragraph | | d |

## seam-commands.md, which has no version

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| C1 | §1b, `-P`, `-K` and `-A` | not sent for a rip, and sent by drive setup's speed check | their round 48 lap 10 S10, read at `platterpus@1e28da42:src/platterpus/adapters/speed_check_read.py:72` | d |
| C2 | §1b, `-C` | the cover is asked for while the disc is read, and embedded after it as before | their lap 10 S10, read at `platterpus@1e28da42:src/platterpus/adapters/cover_ahead.py:1-13` | d |

The column is Platterpus's, so the words are theirs to change.

## What it does not do

It adds no row to §8 and requires no field that was not required, edits no sent lap, and reopens no round. Round 49 is held under 15, and closes under it; a lap declares 16 once both gates implement it. P2 does not reach back to round 49, which reviews a build that its lap 1 names and that is published while the round is open, and so has the override, as rounds 45 to 48 had.

## Hashes

| File | sha256 | Lines |
|---|---|---|
| `PROTOCOL.md` | `b6424ec967c3f74d8f36d01199dcc5c5802707f33b3ef6e56f50ab5c9b87f88b` | 2,296 |
| `seam-rules.md` | `2aa9d9d27129b1e38a1b7daaaf2d2ebf41c3680668340495e8e110f8bd1ad350` | 533 |
| `lap-format.md` | `81d5969c54a424adb9e08599a9d36554d580ea28c1df9a960e3f75be2e6353d2` | 365 |
| `seam-commands.md` | `d93242ab2d8d885e383dc6f99e8dbe05114a2aa5a32305e65f3fce4f21e28072` | 641 |
