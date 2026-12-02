# Next shared-document version: what changed and why

Drafted 2026-12-02 from `PROTOCOL.md` v11 at `cyanrip@69c29ce9` (sha256 `31057b3c…90bfe8`, 1,924 lines), byte-identical to `platterpus@f109c32f:docs/handshake-protocol.md` by the proposal's own check. Neither repository was edited. One file changes: `PROTOCOL.md` v11 to v12. `seam-rules.md` (v10), `OWNERSHIP.md` (v4) and `seam-commands.md` have no change, so there is no copy of them.

The text is the round 44 proposal (`v12-draft.md`) applied as written. Scope: the three items of cyanrip's round 44 lap 1 S29, accepted in Platterpus's lap 2 S22. Item 1 takes **option A** (fill the column in place), the owners' choice of 2026-12-02. Option B's clauses are not in the text. Every `[SIDES]` question takes the draft's own pick. None of these is under `Not included` below.

Kinds: **(a)** agreed wording, quoted; **(b)** mechanical; **(c)** drafted for round 44, needs both sides' accept. "Draft §n" is the section of `v12-draft.md` that gives the text.

## PROTOCOL.md

| # | v11 | v12 | Old | New | Source | Kind |
|---|---|---|---|---|---|---|
| P1 | :1 | :1 | `# Handshake protocol v11` | `# Handshake protocol v12` | v11's own bump, `93422c96`; draft §8 | b |
| P2 | :221-223, §3 | :221-226 | the `HANDSHAKE-NEXT-LAP` paragraph ends at `…closing lap of a round.` | adds: *"**A gate reads only how the value opens** (v12)"*: `<n> (ours):`, `<n> (yours):` or `none`, and no gate grades what follows (C46) | KI-15, `platterpus:R30.L6.S23`, its `HANDSHAKE-NEXT-LAP` item (draft 15.1); `cyanrip:R44.L1.S29`, `platterpus:R44.L2.S22`; draft §15.1 | c |
| P3 | :306, §3b last bullet | :309-310 | `…as §19 says (v11).` | adds `and its manifest row names the correcting commit, as HR-2.2 in §20 says (v12).` | item 1, `cyanrip:R44.L1.S29`; the owners' option A, 2026-12-02; draft §1.4 | c |
| P4 | :440-441, §5 table | :444-445 | `**which two programs agreed.**`; `commit SHAs.` | the reviewed pair's two builds, which `HANDSHAKE-TESTED` names and the close approves, not the writer's newest release (that is `HANDSHAKE-FROM-VERSION`); the pins are those builds' commits | KI-14; `cyanrip:R44.L1.S29`; draft §3.2, its pick over §3.3 `[SIDES]` | c |
| P5 | after :507, §5b | :512-521 | steps 1 to 4 | step 5: the candidate lap's own source naming a lap of the gate's side is cross-checked against that lap's `HANDSHAKE-VERDICT`, refused on a mismatch; a source it cannot place is printed as not checked | KI-13 (round 28 close rehearsal, control X-c3); `cyanrip:R44.L1.S29`; draft §2.2, its pick over §2.4 `[SIDES]` | c |
| P6 | after :789, R6 | :804-807 | ends `…the failure this rule exists to prevent.` | one sentence appended to the paragraph: under `LSL: 4` the pre-commit is a `WILL`, `when:` exactly `our next lap`, X in `unless:` (v12) | KI-15, S23's smaller item on R6's example; draft §15.8e | c |
| P7 | :813-814, R8 point 1 | :831-833 | `**The build under review moves…opens** (v7, D2).` | `**The consumer's build under review moves…opens** (v7, D2), and the round's pin does not move with it (R4).` | KI-15, S23's item on a hotfix read as a pin move, in part; draft §15.5, whose `(R4, point 3)` named a point R4 does not have, corrected when the lap was written | c |
| P8 | :824, R8 point 1 | :843 | `tools/contract-delta.py --rows` | `--text` | KI-15, S23's smaller item on D9's flag; draft §15.8b | c |
| P9 | :870, R9 | :889 | `side whose text it is, and it is not argued across laps.` | `side whose text it is.` | KI-15, S23's item on R9's sentence §15 calls misleading; draft §15.2 | c |
| P10 | :1020-1021, §6c | :1039-1041 | `opens with these declarations at column 0` | `carries these declarations at column 0, outside any fence and in the order shown` | KI-15, S23's §6c item, *"opens with"* (draft 15.7a); draft §15.7 | c |
| P11 | :1038-1039, §6c | :1058-1060 | `` `STATUS-OPEN` repeats, once per open item, and each item… `` | adds `its <owner> us or them from the writer's side`; the three lines are rewrapped, see below | KI-15, S23's §6c item, `<owner>` (draft 15.7b); draft §15.7 | c |
| P12 | :1059, §6d `S2` | :1080 | `evidence: <the bundle reader's report, or the acceptance run's own check>` | says what checked the start and what checked the end: the bundle reader both (R8 point 3), the acceptance run's own check the start only | KI-15, S23's item on `S2`'s end of run against D3; draft §15.4 | c |
| P13 | :1064, §6d `NONE` | :1085 | `No defect in <build> in the run.` | `…in the run, other than each fixed below.` | KI-15, S23's smaller item on `DID` beside `NONE`; draft §15.8a | c |
| P14 | :1251, §8 C46 | :1272 | `one that is neither <n> (ours) or <n> (yours) followed by :, nor none` | `one whose value opens with none of <n> (ours):, <n> (yours): and the word none`; expected outcome unchanged | KI-15, S23's `HANDSHAKE-NEXT-LAP` item; draft §15.1, §7 | c |
| P15 | after :1262, §8 | :1285-1293 | none | `### Rows added in v12 — required once both gates implement 12`, its sentence in v8's form, and C50 (refuse on a mismatch, step 5) and C51 (an unplaceable source: no refusal, printed as not checked) | KI-13; draft §2.3, §7 | c |
| P16 | :1283-1290, Appendix A | :1314-1322 | `Three texts here still bind` | `Four texts`: adds HR-2.2, *"that README's row in the manifest, part of HR-2 from v12, which §20 quotes"*; the paragraph rewrapped | item 1; option A, 2026-12-02; draft §1.4 | c |
| P17 | after :1924 | :1957-2067 | none | `## 20. Changes in v12` in §19's shape: summary, seven bullets (the seventh, `seam-commands.md`'s changes for cyanrip's `.37`, added when the lap was written: §7's refusal rows quote the lines `.37` rewords, so the file cannot land unchanged), HR-2.2 (:2004-2033, option A, in a `text` fence as HR-2.1 is in §17), *The versions v12 names*, *Declaring 12*, *What v12 does not do* | all three items; `cyanrip:R44.L1.S29`, `platterpus:R44.L2.S22`; HR-2.2 option A, the owners, 2026-12-02; draft §6 and §1.4 | c |

### Placement

- **P6** is appended to the paragraph that ends at v11:789, with no blank line, since draft §0 calls it *"one sentence added"*. A blank line before it would make it a paragraph of its own and change no word.
- **P11.** Draft §15.7 says *"the landed text reflows the paragraph; the words are as above"*. The rewrap is limited to the three replaced lines. They end at `` `HANDSHAKE-*` `` as v11:1039 did, so v11:1040 onward is unchanged. The words are the draft's, checked token for token.
- **P5** goes after step 4 and before the blank line that precedes *"**What this does not do.**"*. **P15** goes after C49's table and before `## 9. Grandfathering`, with one blank line on each side, as the v5 to v8 blocks are.
- **P17**: the draft's placeholder `<HR-2.2's text block, from §1.4 of this draft>` is replaced by draft §1.4's block, fence included. Its header line in clause a holds literal tabs, as HR-2 point 4's does in §17. v12 has nine tabs where v11 had four.
- Lines 1292 to 1924 of v11 (§10 to §19) are byte-identical at v12:1324-1956.

### `[SIDES]` picks taken, as instructed

| Question | Taken (draft's text) | Left out |
|---|---|---|
| C51, an unplaceable source in step 5 (draft §2.4; notes Q5, Q6) | step 5 prints and does not refuse | refusing, as Platterpus's step 2 does |
| What the version fields name (draft §3.3; notes Q7) | the pair the round reviewed | the build declaring the verdict |
| §15's first sentence (draft §15.6; notes Q8) | corrected in §20; §15 unchanged | an edit to §15 |
| R229 (draft §5; notes Q9) | nothing taken; `seam-rules.md` stays v10 | S-21 and `seam-rules.md` v11 |
| Column name, HR-2.2 f's order (notes Q2, Q4) | `correcting_commit`; both readers first | `corrected_commit`, `readme_commit` |

## Not included, and why

- **Option B's clauses** (draft §1.5) and the paragraph after draft §6 saying how §20 would read under B: the owners chose A. §20 as drafted does not mention B, so no mention is carried.
- **Draft commentary**: the `[OWNER]`/`[SIDES]` marks, §1.2's and §2.1's evidence, every *Reason*, and the note that the last *does not do* bullet may be dropped. None is protocol text.
- **The last bullet of *What v12 does not do*** (:2056-2059, the two gates' difference on an unplaceable source under step 2) is **kept**. It is in the draft's §20, and no lap has asked to drop it. The draft offers dropping it if either side reads it as growing v12.
- **Anything beyond the three items**: no S-21, and none of notes' *Findings beyond the three items* except what §20 already carries.

## sha256

    091e386364bfedad305d7b16fe441fb36e3293e4fc021c63a3e3431c6946a93f  PROTOCOL.md

## seam-commands.md

It lands with this file as `.37`'s build writes it, as `seam-commands.md` landed with v11 for `.36`: §7's refusal rows regenerated from `.37` (cyanrip's round 44 lap 3 S20 and S27), §1b's three new options (S17, S18, S34) and §1's `--overwrite-existing` row (S33). Its text is sent when `.37` is built, by its hash.
