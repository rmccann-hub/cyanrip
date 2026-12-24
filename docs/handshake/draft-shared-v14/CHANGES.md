# Shared texts, v14: what changes and why

**Ready to accept by hash, and landed in neither tree.** Drafted 2026-12-24 from the two files at `cyanrip@74559fc9`, each byte-identical to Platterpus's copy at `platterpus@aa4bd85b` by `tools/seam-sync-check.py --fetch`:

- `PROTOCOL.md` v13: sha256 `130557b9…d0899445`, 2,103 lines;
- `seam-rules.md` v11: `2bda4e67…04fedef`, 451 lines.

`OWNERSHIP.md` stays v5 and `seam-commands.md` stays at `dc5a8a51…`. Neither tree's copy changes until both sides accept these two by hash, in a lap, as v13 was. When they land, this folder goes and US-78 closes.

## Where each part comes from

- **US-78's three parts**, agreed: our round 46 lap 7 S6 proposed them, and Platterpus's lap 8 S3 took form (B), one new section and no edit to an earlier one. The other form, amending seven sentences where they stand, is in this file's history at `cyanrip@74559fc9`.
- **One build in both closing laps**, built on both sides and not yet a shared rule: our round 47 lap 3 S4 and S5, `2977c075`, and Platterpus's `4a2b42cd` (their R422).

Kinds: **(a)** text already agreed in a lap, in its words; **(b)** mechanical; **(c)** a rule both gates run, written down for the first time; **(d)** drafted here, for Platterpus to accept or amend.

## PROTOCOL.md, v13 to v14

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| P1 | line 1 | `v13` becomes `v14` | | b |
| P2 | §5, after *"refusing without a reason"* | the paragraph *"Both closing laps name one build (v14)"* | our round 47 lap 3 S5 | c |
| P3 | §8, after C51 | *Rows added in v14*, C52 and C53 | the same, and what both gates' tests hold | c |
| P4 | the end | §22, *Changes in v14*: its first bullet on P2 and P3, and its second in our draft (B)'s words | our round 46 lap 7 S6; their lap 8 S3 | a, d |

Two of P4's sentences are ours to have checked: *"the only one of the 39 rounds"*, counted by both sides, and v12's sentence that it did not make a gate cross-check one closing file against the other, which is §20's last list.

## seam-rules.md, v11 to v12

| # | Where | What | Source | Kind |
|---|---|---|---|---|
| R1 | line 21 | version 11 becomes 12 | | b |
| R2 | §5's example | `SEAM-RULES-VERSION: 10` becomes `12` | our round 46 lap 5 S6 asked for 11, the version then; at v12 the same reason gives 12 | d |
| R3 | the history's end | v12's paragraph, in (B)'s words | their round 46 lap 8 S3 | a |

## What it does not do

It adds no field, edits no sent lap, and changes no check either gate runs today. Round 47 closes under v13. Round 48's laps declare 14 once both gates implement it.

## Hashes

| File | v14 sha256 | Lines |
|---|---|---|
| `PROTOCOL.md` | `3b11ae1de990b072e65ea7064c823519498f474f8a3072b027387ece2474eb37` | 2,160 |
| `seam-rules.md` | `12c50cf12bb8eb249a1545047b81ad5e479908e9a6a640f6baad2a2252415a0a` | 458 |
