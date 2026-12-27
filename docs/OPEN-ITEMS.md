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
  Last full review: 2026-12-26, for round 48's opening lap, whose S17 to S34 give
  every row and Platterpus's 62. It found US-82's *not seen on any other run*
  false. An earlier review is in the opening lap it was made for.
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
| US-78 | **Round 48's laps declare protocol 14, once both sides have said their gate implements it** | `PROTOCOL.md` §22: both trees hold v14 from 2026-12-26 (Platterpus's `2096b7c1`). Our gate implements it, and has been fed the case of every row of the shared table, as our round 47 lap 5 S9 promised: six rows of 54 had no test that saw the gate's answer change, and five rows it did not enforce at all, now fixed | Both have said it: our round 48 lap 1 S2 and Platterpus's lap 2 S4, whose gate has it at `platterpus@824e18bc:scripts/handshake.py:1946`. Our lap 3 declares 14. Closes when a lap of theirs does too |
| US-82 | **Two sectors left undecided in a pregap search were not read again raw, only one** | `docs/KNOWN-ISSUES.md`, under track 9: one CD-R left LSN 21078 to 21079 of its track 2 undecided in a rip of 2026-12-04 and in one of 2026-12-25, where its other logs say 150 frames. The log was right as printed, and the track's audio is not touched by it. Built for `.41`: up to four undecided sectors are read again (`src/pregap.c`, `pregap_search_subq_then_pw()`), held on `tests/subq.c`'s simulated drive | Its wording is our round 48 lap 1 S5, accepted in Platterpus's lap 2 S8 and read on their `main`. Closes when `.41` is published, after their 0.7.143, which waits for our owner's word |
| US-83 | **A rip read on for about a minute after the tray opened** | `docs/rig-2026-12-26-9559c6f/`, point 4: the drive answered 490 reads with `2/3A/02`, *medium not present, tray open*, over 65 s before `Drive media changed, stopping!`, and the log carries 490 of libcdio's lines naming no cause. The rip ended as a failure, with no track claimed. Built for `.41`: the first read answered so ends the rip, on a line of its own that gives the drive's answer, and none of libcdio's lines is printed for it (`src/cyanrip_main.c`, `crip_read_audio_recording()`; `sc_no_disc_stops_the_read`) | Its wording is our round 48 lap 1 S6, accepted in Platterpus's lap 2 S8 and S10 and read on their `main`. Closes when `.41` is published, after their 0.7.143, which waits for our owner's word |
| US-84 | **A rip could read each track in the drive's better state, and the drive says it would help** | `docs/rig-2026-12-26c-9559c6f/`, our owner's run of `tools/speed-state-test.py`: loaded in Persistent Quiet, track 5 of the reference disc read right in 12 of 12 and track 3 in none; loaded in Performance, in none and in 3 of 12. Today CTDB repairs track 5. Every wrong read is wrong in one to three seconds of the track, and no read of track 3 was right in Persistent Quiet though every second of it came right in some read. The declared speed does not name the state: a drive in Quiet declares the same 40x and rips three times as fast. `docs/KNOWN-ISSUES.md`, *Tracks 3 and 5* | **Agreed, and waiting for a track that needs it**: our round 48 lap 1 S10 to S14 with the four changes of Platterpus's lap 2 S11, which our lap 3 takes. Refuse a drive that cannot close its own tray (the Load bit, bit 4 of the Removable Medium feature's fifth byte, which the BDR-209D sets); print the disc ID before the first read, for them to compare; an exit code of its own where the mode was not put back; and build nothing until their R448 is out and has met a track that neither it nor CTDB could settle. **Our owner says an ordinary rip may set the drive's mode** (OW-13, 2026-12-27, *"do all as you recommend"*), on the terms we recommended: only for tracks no database matches, only after Platterpus has tried to rebuild the track from the reads it has, only in the form the drive forgets, and put back at the end. In short: Platterpus says which tracks no database matched, after CTDB and after their R448, a track rebuilt from the right seconds of wrong reads, which goes first since it changes nothing on the drive; cyanrip runs a second time for those alone, under one new option that sets the mode unsaved, reloads the disc, rips, and puts the mode back. So no tray opens in the middle of a rip. Their R447 is this row's other half. Closes when a build of each side carries it, or either side declines it |
| US-85 | **`C2 errors:      not declared by drive (capabilities page, not measured)` was printed of a drive that declares C2 elsewhere** | Every record of the BDR-209D holds its CD Read feature, 001Eh, with the C2 Flags bit set, beside a page 2Ah that says no; the drive does return C2 pointers. Built for `.41`: where the page says no and the feature says yes, the line reads `declared supported by drive (CD Read feature, not the capabilities page), not used` (`src/drive_caps.c`, `crip_c2_text()`). Every other wording is `.40`'s | Its wording is our round 48 lap 1 S7, since Platterpus reads the line by its fixed wordings (`platterpus@73d12d05:src/platterpus/c2_declaration.py:122`); accepted in their lap 2 S8 and read on their `main`. Closes when `.41` is published, after their 0.7.143 |
| US-86 | **One folder for what both programs write, `Downloads/output-platterpus`** | Our owner's word to Platterpus of 2026-12-26, *"pick a spot, common for cyanrip fork to also save to if needed"*, and their KDD-54 (`platterpus@153c968c:PLANNING.md`): `bundles/`, `logs/` and `tests/`. Our `tools/platterpus-gather.sh`, `tools/rig-check.py` and `tools/speed-state-test.py` write to three folders of their own, and the gather script and `docs/OWNER-GUIDE.md` read their old ones | Ours, agreed in our round 47 lap 5 S15 and S26: read their new folders and their old, and write under `bundles/` and `tests/`, once the release that makes the folder is out, which they name in round 48; then the owner guide at that release's tag, and `CLAUDE.md`'s line on where test files go. It is 0.7.143 (Platterpus's round 48 lap 2 S35 and S36), and the folder is the desktop's own Downloads folder, asked of `XDG_DOWNLOAD_DIR`, never a written-out `~/Downloads`. The one UTC stamp and the nameless archives they asked for (S38, S39) are done |
| US-89 | **`Speed:          4x` says what was asked as if it were what happened** | The BDR-209D accepts a speed request and ignores it: asked for 4x it went on reading at 8.6x (`docs/rig-2026-12-26b-quietmode/`, finding 5 and `c-reloads-151543z.txt`). All 138 filed logs of a rip with `-S` are of that drive, asked for 1x, 4x, 24x, 40x or 48x, and the median `Extraction speed:` is 3.0x to 3.3x whichever was asked; the nine asked for 1x log `Speed: 1x` over tracks read at 2.9x to 3.0x. Counted on 2026-12-27. The wording is `crip_speed_text()`'s in `src/drive_caps.c` | Ours, for a build after `.41`. The wording, proposed in our round 48 lap 3: `4x asked of the drive, which reported no error`. Platterpus's reader already takes it, as any value that starts with a digit (`platterpus@e5189679:src/platterpus/parsers/cyanrip_log.py:2883`), and calls the drive's speed changeable, which on this drive is not so. Closes when a build that prints it is published |
| US-90 | **Version 15 of the shared texts, drafted and not landed** | `docs/handshake/draft-shared-v15/`, whose `CHANGES.md` gives each change and its source: five fields defined, C54, every row asked of both sides' files, `seam-rules.md`'s S-21 and S-22, and the old deferred list retired. Platterpus's R157 | Theirs to accept by hash or amend, from our round 48 lap 3. Then ours: C54 in our gate, and `tools/items-delta.py` to the headings S-22 names. Closes when both trees hold it, after round 48 closes |

## Waiting on Platterpus

For information: their work, tracked in their `TASKS.md`. Each line names their
id.

| Id | Item | Source | State |
|---|---|---|---|
| — | None open: PP-29 and PP-30, the last, closed on 2026-12-26 with their 0.7.142 | | |

## The owner's decisions and actions

| Id | Item | Source | Next step |
|---|---|---|---|
| — | None open: OW-13 and OW-14, the last, closed on 2026-12-27 | | |

## On upstream

| Id | Item | Where the detail is | Next step |
|---|---|---|---|
| UP-1 | **Upstream's answer to the forty reports** | Upstream issue 167: reports 1 to 23 filed on 2026-10-16, 24 to 40 on 2026-12-24, by our owner; `docs/upstream/issues-to-file.md`. It is `STATUS.md`'s `upstream-reports-filed`, Platterpus's R29 and our round 48 lap 1 S26 | Upstream's. Closes when its maintainer answers. Our owner watches the page, and no session posts there |

## Needs a drive

No CD drive exists here. **A change to drive I/O names the row it touches, and
a green suite never stands in for one** (`CLAUDE.md`). Date a rig session by
its build. This table replaces `CLAUDE.md`'s, `KNOWN-ISSUES.md`'s and the list
in `STATUS-OPEN hardware-unverified`, which disagreed.

| Id | On a drive | State |
|---|---|---|
| HW-33 | **A raw re-read of more than one undecided sector** (US-82, `src/pregap.c`) | Not run on a drive. Closes on the first `.41` log that prints `Pregap re-read: raw P-W of LSN A to B`, whatever it ends in. The disc to use is the CD-R of disc ID `PKt4tUZ9zkm_5aEh6ButPQLlNs0-`, which left two sectors undecided in 2 of its rips on file |
| HW-34 | **A tray opened in the middle of a rip** (US-83, `src/cyanrip_main.c`) | Not run on a drive since the change. Closes when `.41`'s log of a rip whose button was pressed ends on `Drive answered a read with no disc present`, or on `Drive media changed, stopping!` where the check between frames came first. Platterpus's Full acceptance run presses it (its X7) |

