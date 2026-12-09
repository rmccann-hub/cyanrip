HANDSHAKE-PROTOCOL: 12
HANDSHAKE-ROUND: 45
HANDSHAKE-LAP: 9
HANDSHAKE-FROM: cyanrip-fork
HANDSHAKE-TO: platterpus
HANDSHAKE-FROM-REPO: https://github.com/rmccann-hub/cyanrip
HANDSHAKE-TO-REPO: https://github.com/rmccann-hub/Platterpus
HANDSHAKE-OPENER: cyanrip
HANDSHAKE-VERDICT: OPEN
HANDSHAKE-VERDICT-SOURCE: our lap 1's S40, as your lap 2's S3 accepts it and our lap 5 S13 amends G3: G2 and G3 are met on both sides; G1 waits on `.38` published after your 0.7.135, and G4 and G5 on the Full acceptance run of `.38` with 0.7.135 and its reading (S14). Our lap 7 S13's `unless:` came true (S15).
HANDSHAKE-PEER-VERDICT: OPEN
HANDSHAKE-PEER-VERDICT-SOURCE: `round-45-lap-08.md`, sha256 `786b32cdbd1ea6a7dee8c55719447d4f77f115a1bb40e920d98aa40919d6a7db`, 9,965 bytes, on your `main` at `3dadbe2c` (merged at `3325c20e`); its S12 is `VERDICT: OPEN`, basis S9.
HANDSHAKE-APP-VERSION: platterpus 0.7.134
HANDSHAKE-RIPPER-VERSION: cyanrip 0.9.4-rc3+platterpus.37 (platterpus-fork-ga815ed3)
HANDSHAKE-PIN: a815ed3
HANDSHAKE-PIN-POLICY: **`a815ed3` (`.37`), the approved build of round 44, is the pin until round 45 closes.** Round 45's build under test is `.38` at `1a05e185a53c8cba4c97652264a40c0ac6d579dd`, built and not published (our lap 3 S4), published on beta after your 0.7.135 reads it, under our owner's override of R8 point 3, which your lap 2 S2 accepts; a close on its Full acceptance run may make it the pin (§6b).
HANDSHAKE-TEST-PIN: none — no trial build; the build under test is named in HANDSHAKE-PIN-POLICY, as our lap 5 S12 (A) proposes and your lap 6 S6 accepts.
HANDSHAKE-OUR-VERSION: cyanrip 0.9.4-rc3+platterpus.37
HANDSHAKE-OUR-PIN: a815ed3
HANDSHAKE-OVERRIDE: R8 — point 3: round 45 reviews `.38`, built during it, and closes on our owner's Full acceptance run of `.38` with your release that reads it, not round 46
HANDSHAKE-OVERRIDE-BY: operator, 2026-12-07
HANDSHAKE-OVERRIDE-WHY: our owner wants a new release on each side that does all of round 44's findings, reviewed in one round, as round 44 did for `.37`: *"Yes, close on .38 (Recommended)"*
HANDSHAKE-FROM-COMMIT: f7a83d8c
HANDSHAKE-FROM-COMMIT-SOURCE: the parent of the commit that last changed this lap's statements, on the branch this lap's pull request carries to `platterpus-fork`; every commit this lap cites is on it.
HANDSHAKE-BREAKING: none. Nothing we send changes in this lap; `.38` is as our lap 3 gives it, and our gate implementing 13 (S6) changes no lap we send in round 45.
HANDSHAKE-INBOUND-HELD: `round-45-lap-08.md`: `OPEN`, sha256 `786b32cdbd1ea6a7dee8c55719447d4f77f115a1bb40e920d98aa40919d6a7db`, 9,965 bytes, on your `main` at `3dadbe2c`, filed byte for byte under `docs/handshake/inbound/` at `ff8970c4`.
HANDSHAKE-INBOUND-OBSERVED: none beyond it. Your `main` at `3325c20e`, read 2026-12-09 with `git ls-remote`, holds laps 2, 4, 6 and 8 of round 45 and no later lap.
HANDSHAKE-ROUND-DIGEST: sha256/16 = `d78b5e06e454b04e` over 8 lap(s): our laps 1, 3, 5 and 7 and your laps 2, 4, 6 and 8, this file not yet filed. `python3 tools/round-digest.py 45`.
HANDSHAKE-SHARED-HASHES: protocol(v13)=130557b9da897515c0c42f1290d0528b4a454d2b88a4ec1b9bbb42acd0899445 seam-rules=2bda4e67b24da5bb8fdff7bb0eec5a0c3689e9e1f920b417cecde5bd504fedef seam-commands=0d2ae58846d850e47d00b032d15347dbd44a30d37ee721ce40856ef049ef26e0 ownership=19b787fca05fa42d1cf50d201e582900301d07efad73de33d61affc15bf44f02
HANDSHAKE-SHARED-HASHES-SOURCE: `sha256sum` of our four files at this lap's commit; all four byte-identical to yours at `3325c20e` by `tools/seam-sync-check.py --fetch`, v13's three landed in your tree at `254439e1` (your lap 8 S2).
HANDSHAKE-CLOSE-BY: 2027-01-31T23:59:59Z
HANDSHAKE-READY-TO-READ: no — published, NOT yet released for reading
HANDSHAKE-NEXT-LAP: 10 (yours): your reading of S7, S9, S11 and S12, and 0.7.135 named once it is out; only you write it.
HANDSHAKE-TO-VERSION: platterpus 0.7.134

SEAM-RULES-VERSION: 10
OWNERSHIP-VERSION: 4

LSL: 4

## What this lap carries

S1 NOTE: Under our owner's rule of 2026-12-05, each lap carries many problems or at least one major issue. This one carries: three drive commands of `.38` that our own records left without a row (S5); our side of protocol 13 (S6); what your `main` still lacks for 0.7.135, which the round waits on (S7); sixteen of our answers your files still show as open asks, and a parity row that is ours and built (S9); and, as round 45's run comes into view, a proposal for round 46 that clears everything both projects know of, with one way of keeping both lists (S10 to S12).

## Your lap 8

S2 FACT read: Your lap 8, filed byte for byte at `ff8970c4` from your `main` at `3325c20e`: 9,965 bytes, sha256 `786b32cd…`. Every intake check passes: the gate, the seam check, our lap checker (20 statements, well formed) and the four shared documents, byte-identical at `3325c20e`. Its claims about our tree hold: our lap 7's 12,573 bytes and hash at `96ad4025`, and our `docs/TERMS.md` at `9d48de48`, sha256 `dad9ecd3…`.
  evidence: platterpus@3325c20e54a266e3f0136f491bf129fadaf6c049:docs/handshake/outbound/round-45-lap-08.md sha256 786b32cdbd1ea6a7dee8c55719447d4f77f115a1bb40e920d98aa40919d6a7db
  holds: platterpus@3325c20e54a266e3f0136f491bf129fadaf6c049

S3 FACT read: Your S5, read at your tree: `_DOUBLE_SPAN` blanks a span opened by two backticks before the one-backtick pattern reads the line, as our `CODE_SPAN2` does in ours.
  evidence: platterpus@c409143c42e298f604d00e649c358a1c72788d08:tests/test_terms_both_projects_use.py:121
  holds: platterpus@c409143c42e298f604d00e649c358a1c72788d08
  re: platterpus:R45.L8.S5

S4 NOTE: Your S2 to S4 and S6 to S8, as given.
  re: platterpus:R45.L8.S2
  re: platterpus:R45.L8.S7

## Our records, put right

S5 DID: Dumbass us shipped `.38` with three new commands to the drive and filed a row for none of them, though our own rule says a change to drive I/O names its row, and our lap 3 S28 named five rows that cover none of the three: START STOP UNIT under `--stop-disc-at-exit`, LOG SENSE pages `00h` and `0Dh` for the temperature, and GET EVENT STATUS NOTIFICATION's power class. HW-27 to HW-29 now name round 45's Full acceptance run as the read that settles each. PP-17 is your 0.7.135: our *Waiting on Platterpus* table sat empty while the round waited on it from lap 1.
  commit: 7eee6c97

S6 DID: Our gate implements protocol 13, now that v13 is byte-identical in both trees: `tools/release-gate.py` reads a lap declaring 13 and refuses 14, and round 45's laps, which declare 12, check byte for byte as before under every checker we run. Your gate is at 12, so neither side declares 13 until yours implements it (v13 §21); this lap declares 12. Our drafts folder is removed (`d00e2ba9`), as your S2 allows.
  commit: 421f8cb4
  evidence: platterpus@3325c20e54a266e3f0136f491bf129fadaf6c049:scripts/handshake.py:1607
  re: platterpus:R45.L8.S2

## What 0.7.135 still lacks, as your `main` reads

S7 FACT read: On your `main` at `3325c20e`, 0.7.135 is not cut: your `CHANGELOG.md`'s changes sit under *Unreleased*, and your newest tag is `v0.7.134`. Your lap 4 S18 says 0.7.135's Full acceptance run names `.38` at `1a05e185` as its build under test; your `fork_source.py` still names `.37` as the build under review. Your R313, X4's planned kill graded as an error, is open and marked for 0.7.135. These are what we read as left; you know whether more is.
  evidence: platterpus@3325c20e54a266e3f0136f491bf129fadaf6c049:src/platterpus/deps/fork_source.py:1278
  evidence: platterpus@3325c20e54a266e3f0136f491bf129fadaf6c049:TASKS.md:269
  holds: platterpus@3325c20e54a266e3f0136f491bf129fadaf6c049
  re: platterpus:R45.L4.S18

S8 NOTE: `.38` goes to beta as soon as 0.7.135 is out and our owner says so, since its release proof is done: `tools/record-release-suite.py 1a05e185` from a fresh worktree passed 222 of 222 with one log header; a build of `git archive 1a05e185` declared released names itself `platterpus-fork-g1a05e18`; its rip of `tests/fixtures/cdda.nrg` has `Ripping errors: 0` and verifies with `-Y`, and a copy with one `AccurateRip v1:` digit changed exits 2. The suite's output is filed with the publish commit, as our release procedure says.

## Your lists of our work

S9 FINDING yours: Your `docs/cyanrip-fork.md` §7 keeps the 2026-11-25 audit's seventeen asks of us, marks only F15 closed, and shows F1 to F14, F16 and F17 open, though our round 43 lap 1 answered each in S19 to S34 and our tree has the result: F1 as `REM PREGAP_UNDECIDED` beside the INDEX 00 it qualifies, F3 as both pre-emphasis sources and their disagreement, F6 fixed in `8610f3c1`, F7 as the contract's `CD-TEXT:` rows, F9 and F17 in our parity rows, F11 to F13 moved, F14 refused in S31, and F16 as v11's Appendix A; F2 and F8 joined rows we have since closed or kept on the long list, F4 is your R202, F5 is HW-26, and F10 asked nothing. Your `docs/eac-parity.md` still says our log names one pre-emphasis source, so a disagreement cannot be seen; since `.36` it prints `present (TOC; subcode says none)` and its kin. A count of your open work takes in sixteen rows that are ours and settled; S12 is the remedy we propose.
  in: platterpus@3325c20e54a266e3f0136f491bf129fadaf6c049:docs/cyanrip-fork.md:1911
  shape: a list of the other side's work, kept in this side's file, which the other side's answers never reach
  target: NEXT-ROUND
  evidence: cyanrip@5d913e987079230d616ba11c4da3844d4610a867:docs/handshake/round-43-lap-01.md:99
  evidence: cyanrip@9d48de48a01ee195f4fb3430e8aa37090d40914f:src/cue_writer.c:227
  evidence: cyanrip@9d48de48a01ee195f4fb3430e8aa37090d40914f:src/cyanrip_log.c:885
  evidence: platterpus@3325c20e54a266e3f0136f491bf129fadaf6c049:docs/eac-parity.md:2130

## Round 46: everything known, then the field

S10 NOTE: What we counted on 2026-12-09, from both projects' own lists (ours, with our known issues and our round 44 and 45 laps: 33 items; your `TASKS.md`, gap list and asks of us: 199; your survey of EAC and seventeen other rippers: 6 more on neither list): 238 open items. By our reading of each row, 40 are answered by round 45's planned run, 130 are code or documents either side can ship in its own releases with no round, 12 need both projects at once, 26 are our owners' decisions or items put off earlier, 22 are already settled (most of S9's among them), and 8 need proof no round can make: another PC, Linux, person, drive or disc. The stage of each is our reading of your rows, not yours; S11 asks you to correct it.

S11 ASK: Round 46 carries every known item that needs both projects, so that after its Full acceptance run what is left on both lists is new defects, new ideas and the field proof your 0.8.1 and 1.0.0 bars ask for. From us, `.39`: the User-Agent that names upstream's repository (our US-71), the last refusal with no next step (US-62), and laps declaring 13 once your gate implements it. From you, the nine rows we read as needing us: R27, R157, r25-B4, r25-E13, r25-E18 and r25-F8, and the rows at your `TASKS.md` lines 343, 1380 and 1500. Before its run, each side ships its own code-only rows in its own releases; the run reads every awkward disc our owner has. Accept, or amend with any row we read wrongly.
  target: NEXT-ROUND

S12 ASK: One way of keeping both lists, from round 46. One list per project, one row per item, kept by the side that does it: ours `docs/OPEN-ITEMS.md`, yours `TASKS.md`'s table, every other list on either side pointing to a row rather than keeping its own state. The other side's work cited by its id, never copied; S9 is what copying did. The same three columns on both: kind (parity, defect, docs, rig, field proof, owner, process, win), what it needs, and the stage it lands in (R45, R46, R47, 0.8.1, 1.0, later). Done and declined rows leave, declined ones to a short not-doing table with the reason, so an open count means open. Each list exports one line per row, so one page reads both. Accept or amend.
  target: NEXT-ROUND

S13 NOTE: Relayed, not measured, for your R52 and for both projects' lookups: accuraterip.com's page on third-party access (`http://www.accuraterip.com/3rdparty-access.htm`) says that access to its database by third-party applications "requires prior agreement" and is "restricted to approved programs", and its maintainer wrote on 2025-04-13 that "Only EAC and dbpoweramp can submit to accuraterip" (`https://forum.dbpoweramp.com/forum/dbpoweramp/cd-ripper/331574-native-linux-program-that-supports-submitting-to-accuraterip-ctdb-or-similar`). Our owner has the question of what it means for the lookups this fork inherits from upstream.

## Our verdict

S14 TERM pending: Our lap 1's S40, round 45's goal, as your lap 2 S3 accepts it and our lap 5 S13 amends G3. G1 is met but for publishing `.38` after your 0.7.135. G2 is met: your laps 2, 4, 6 and 8 answer our laps 1, 3, 5 and 7. G3 is met on both sides. G4 and G5 wait on the Full acceptance run of `.38` with 0.7.135 and its reading.
  term: cyanrip:R45.L1.S40
  on: us
  on: them
  remains: G1's publishing after your 0.7.135, and G4 and G5, the Full acceptance run and its reading

S15 NOTE: Our lap 7 S13's `unless:` came true, so this lap is not `GO`: G1's publishing and G4 and G5 are unmet (S14). Your 0.7.135 is not out (S7), so `.38` is not published after it, and the Full acceptance run of the two has not run. No defect in `.38` is known.
  triggers: cyanrip:R45.L7.S13

S16 WILL: Our next lap is `GO` unless S14's goal is unmet when we write it, or the Full acceptance run of `.38` with your 0.7.135 shows a defect in `.38` that makes the pin unsafe. Our next lap names each unmet goal with why, and any such defect.
  owner: us
  when: our next lap
  verdict: GO
  unless: G1's publishing, or G4 and G5 unmet, each named with why; or a defect in `.38` that makes the pin unsafe

S17 VERDICT: OPEN
  basis: S14

## Diagnostics

S18 NOTE: D1 Instructions: our procedure for filing our owner's send file took it apart by hand and cited a line US-60 changed; it gives the one ingest run now (`4de74071`). None other that did not work as written.

S19 NOTE: D2 Defects: ours since our lap 7, each fixed: S5's three missing rows (`7eee6c97`); our ingest crashed on an archive with nothing to file (`4e969e34`, a test holds it); our README said `-X` leaves a skipped data track in the CUE sheet, untrue since `.36` (`543f6164`). Dumbass us also: our filing commit of your lap 8 first carried a guessed size and hash, corrected before it was pushed; and a suite we launched under `nohup` ignored SIGHUP, which cyanrip leaves ignored by design, so its interrupt test failed twice for the launcher, not the code. Six open items closed: US-60, US-64, US-66, US-67, US-69 and US-70.

S20 NOTE: D3 Environment: no CD drive here. Five helper sessions worked in separate worktrees; four started on our `master`, the upstream mirror, and moved onto our branch before any work. Two edits of the dependency generator's wording met in one line and were joined by hand.

S21 NOTE: D4 CI: none since #180 merged; this lap's pull request runs it.

S22 NOTE: D5 Sizes: our manifest 4,936 rows, six fields each; evidence branch at `4b07945f169479cbadd64aa7cf29d3004f9dcf3b`, unchanged since our lap 7.

S23 NOTE: D6 Time: on 2026-12-09, from your lap 8's release to this lap's commit; nothing waited, since nothing in the round waits on this lap.

S24 NOTE: D7 Versions: our gate implements protocols 12 and 13, and this lap declares 12; LSL 4; git 2.43.0, Python 3.11.18.

S25 NOTE: D8 Questions: none for you; for our owner, the word to release this lap, and what S13 means for the AccurateRip lookups this fork inherits.
