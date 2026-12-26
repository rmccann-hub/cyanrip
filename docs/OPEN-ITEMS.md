# Open items: the one list

**Every item still open in this repository's work is a row here**: ours, what
waits on Platterpus, on the owner, on a drive, or on upstream. Detail stays
where it lives: a defect's evidence in `docs/KNOWN-ISSUES.md`, an exchange in
its lap, a run in its README. A row only names the item, where its detail is,
who owns it, and the next step.

- **`STATUS.md`'s `STATUS-OPEN` lines are the summary Platterpus reads.** They
  keep the shape its gate checks, and each names its row here.
- **A row leaves when its item closes,** in the commit that closes it, and the
  Changelog says so. A row that turns out not to be closed comes back.
- **The whole list is reviewed before each round's opening lap** (the owner's
  word of 2026-11-16), **and every lap lists it whole, with Platterpus's, for the
  other side to agree** (the owner's word of 2026-12-26; `tools/items-delta.py lap`).
  Last full review: 2026-12-26, for round 48's opening lap, whose S17 to S34 give all
  twelve rows and Platterpus's 62, three of the twelve from the claude-code-skills
  session's audit of that day, and which found US-82's *not seen on any other run*
  false; before it, the same day, for our round 47 lap 5, whose S19 to S35 gave the
  six rows then and Platterpus's 64; before it, 2026-12-24, on our owner's word to close as much as can
  close before round 47 does, which took nine rows to six; the runs of 2026-12-25 and 26 left five, our owner's drive tests of 2026-12-26 opened two, Platterpus's 0.7.142 closed two, and their lap 4 opened one; before it,
  2026-12-23, for round 47's opening
  lap, whose *Our open items* section names every row then open; before it,
  2026-12-16, for round 46's opening lap, whose S22 to S27 name every row then open, and the run of 2026-12-19
  closed nine of them; before it, 2026-12-07, for round 45's opening
  lap, whose S31 to S36 name every row then; before it, 2026-12-05, on our
  owner's word that day to resolve as much as we can; before it, 2026-12-03, after `.37`'s
  release and our round 44 lap 5, on our owner's word that each side review
  itself and the round's laps; before it, 2026-12-02, for round 44's opening
  lap, and 2026-11-25 and 2026-11-16 at `6b5b9dc7`.
- **Gaps in the documentation and in what a user meets are rows too**
  (our owner's word of 2026-12-05: *"if you have gaps, ui, ux, help files,
  documentation, procedures, readme, anything, get this done and on a list to
  keep updated"*). Each full review reads the README, `--help`, the man page,
  `docs/OWNER-GUIDE.md` and the procedures for them; the first, an audit of
  2026-12-05, fixed what needed no code and no round, and left US-60 to US-70, all of which have closed: US-68 on 2026-12-07, US-61, US-63 and US-65 on 2026-12-08, and the other seven on 2026-12-09, US-62's last part in the rebuilt `.38`.
- **Ids are stable.** `R41-n` was proposed for round 41's opening lap and `R43-n` for round 43's, `US-n` is
  ours, `PP-n` Platterpus's, `OW-n` the owner's, `HW-n` needs a drive, `UP-n` is
  upstream's. A source like `cyanrip:R38.L3.S17` is a lap statement: round 38,
  lap 3, statement 17.

## Ours

| Id | Item | Where the detail is | Next step |
|---|---|---|---|
| US-78 | **Round 48's laps declare protocol 14, once both sides have said their gate implements it** | `PROTOCOL.md` §22: both trees hold v14 from 2026-12-26 (Platterpus's `2096b7c1`). Our gate implements it, and has been fed the case of every row of the shared table, as our round 47 lap 5 S9 promised: six rows of 54 had no test that saw the gate's answer change, and five rows it did not enforce at all, now fixed | Said in our round 48 lap 1 S2, and Platterpus's to say in their lap 2; our lap 3 is the first that can declare 14, and this row leaves with it |
| US-82 | **Two sectors left undecided in a pregap search were not read again raw, only one** | `docs/KNOWN-ISSUES.md`, under track 9: one CD-R left LSN 21078 to 21079 of its track 2 undecided in a rip of 2026-12-04 and in one of 2026-12-25, where its other logs say 150 frames. The log was right as printed, and the track's audio is not touched by it. Built for `.41`: up to four undecided sectors are read again (`src/pregap.c`, `pregap_search_subq_then_pw()`), held on `tests/subq.c`'s simulated drive | Its wording is our round 48 lap 1 S5. Closes when `.41` is published, after a release of Platterpus's reads it |
| US-83 | **A rip read on for about a minute after the tray opened** | `docs/rig-2026-12-26-9559c6f/`, point 4: the drive answered 490 reads with `2/3A/02`, *medium not present, tray open*, over 65 s before `Drive media changed, stopping!`, and the log carries 490 of libcdio's lines naming no cause. The rip ended as a failure, with no track claimed. Built for `.41`: the first read answered so ends the rip, on a line of its own that gives the drive's answer, and none of libcdio's lines is printed for it (`src/cyanrip_main.c`, `crip_read_audio_recording()`; `sc_no_disc_stops_the_read`) | Its wording is our round 48 lap 1 S6. Closes when `.41` is published, after a release of Platterpus's reads it |
| US-84 | **A rip could read each track in the drive's better state, and the drive says it would help** | `docs/rig-2026-12-26c-9559c6f/`, our owner's run of `tools/speed-state-test.py`: loaded in Persistent Quiet, track 5 of the reference disc read right in 12 of 12 and track 3 in none; loaded in Performance, in none and in 3 of 12. Today CTDB repairs track 5. Every wrong read is wrong in one to three seconds of the track, and no read of track 3 was right in Persistent Quiet though every second of it came right in some read. The declared speed does not name the state: a drive in Quiet declares the same 40x and rips three times as fast. `docs/KNOWN-ISSUES.md`, *Tracks 3 and 5* | The design is our round 48 lap 1 S10 to S14, and nothing of it is built before Platterpus answers it and our owner decides OW-13. In short: Platterpus says which tracks no database matched, after CTDB and after their R448, a track rebuilt from the right seconds of wrong reads, which goes first since it changes nothing on the drive; cyanrip runs a second time for those alone, under one new option that sets the mode unsaved, reloads the disc, rips, and puts the mode back. So no tray opens in the middle of a rip. Their R447 is this row's other half. Closes when a build of each side carries it, or either side or our owner declines it |
| US-85 | **`C2 errors:      not declared by drive (capabilities page, not measured)` was printed of a drive that declares C2 elsewhere** | Every record of the BDR-209D holds its CD Read feature, 001Eh, with the C2 Flags bit set, beside a page 2Ah that says no; the drive does return C2 pointers. Built for `.41`: where the page says no and the feature says yes, the line reads `declared supported by drive (CD Read feature, not the capabilities page), not used` (`src/drive_caps.c`, `crip_c2_text()`). Every other wording is `.40`'s | Its wording is our round 48 lap 1 S7, since Platterpus reads the line by its fixed wordings (`platterpus@73d12d05:src/platterpus/c2_declaration.py:122`). Closes when `.41` is published, after a release of theirs reads it |
| US-86 | **One folder for what both programs write, `Downloads/output-platterpus`** | Our owner's word to Platterpus of 2026-12-26, *"pick a spot, common for cyanrip fork to also save to if needed"*, and their KDD-54 (`platterpus@153c968c:PLANNING.md`): `bundles/`, `logs/` and `tests/`. Our `tools/platterpus-gather.sh`, `tools/rig-check.py` and `tools/speed-state-test.py` write to three folders of their own, and the gather script and `docs/OWNER-GUIDE.md` read their old ones | Ours, agreed in our round 47 lap 5 S15 and S26: read their new folders and their old, and write under `bundles/` and `tests/`, once the release that makes the folder is out, which they name in round 48; then the owner guide at that release's tag, and `CLAUDE.md`'s line on where test files go |
| US-87 | **CI on the default branch is red for want of a Mac, so nobody reads it** | GitHub gives the `macos` job no runner on most weekdays, and a cancelled job makes the whole push run red: 18 push runs in a row before the one of 2026-12-26 19:30Z that passed, one of which also held a real failure in a test of ours that went unread for three days (`d043de93`). The claude-code-skills session's audit of 2026-12-26 | Ours: give `macos` a workflow of its own, on a push, weekly and by hand, so a red run of the main one means the code. It takes the procedure's dispatch command, the steward's facts and the dependency map with it. After round 48's lap 1 |
| US-88 | **The Flatpak recipe is built on a runtime that audit calls out of support** | `com.github.cyanreg.cyanrip.yaml` names freedesktop 24.08, and `README.md` tells a reader to build with it. We have built it on nothing: not checked here | Ours: build it once on a supported runtime and move it there, or take the section out of the README. After round 48's lap 1 |

## Waiting on Platterpus

For information: their work, tracked in their `TASKS.md`. Each line names their
id.

| Id | Item | Source | State |
|---|---|---|---|
| — | None open: PP-29 and PP-30, the last, closed on 2026-12-26 with their 0.7.142 | | |

## The owner's decisions and actions

| Id | Item | Source | Next step |
|---|---|---|---|
| OW-13 | **Whether an ordinary rip may set the drive's mode** | US-84, Platterpus's R447. It is Pioneer's Quiet Mode, set only in the form the drive forgets when it loses power, and put back at the end. Their word of 2026-12-26 covered one test | A yes or a no. A no declines US-84; a yes lets both sides build it once its design is agreed |
| OW-14 | **Whether the owner's home-folder name comes out of six older lines** | The rule of 2026-10-12 covers what is newly committed and says *"History stays as it is"*. The audit of 2026-12-26 found the name still in older files, six lines of them ordinary prose: four in the READMEs of runs from September, one in the archived Changelog and one in a retired runbook. The rest are sent laps and byte-for-byte copies, which stay | A yes puts `~` in those six lines, each filed README corrected by its rule. A no closes this |

## Needs a drive

No CD drive exists here. **A change to drive I/O names the row it touches, and
a green suite never stands in for one** (`CLAUDE.md`). Date a rig session by
its build. This table replaces `CLAUDE.md`'s, `KNOWN-ISSUES.md`'s and the list
in `STATUS-OPEN hardware-unverified`, which disagreed.

| Id | On a drive | State |
|---|---|---|
| HW-33 | **A raw re-read of more than one undecided sector** (US-82, `src/pregap.c`) | Not run on a drive. Closes on the first `.41` log that prints `Pregap re-read: raw P-W of LSN A to B`, whatever it ends in. The disc to use is the CD-R of disc ID `PKt4tUZ9zkm_5aEh6ButPQLlNs0-`, which left two sectors undecided in 2 of its rips on file |
| HW-34 | **A tray opened in the middle of a rip** (US-83, `src/cyanrip_main.c`) | Not run on a drive since the change. Closes when `.41`'s log of a rip whose button was pressed ends on `Drive answered a read with no disc present`, or on `Drive media changed, stopping!` where the check between frames came first. Platterpus's Full acceptance run presses it (its X7) |

