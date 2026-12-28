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
  other side to agree** (the owner's words of 2026-12-26 and 27; `tools/items-delta.py`
  refuses a lap that leaves one out, in the suite and in CI).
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
| US-84 | **A rip could read each track in the drive's better state, and the drive says it would help** | `docs/rig-2026-12-26c-9559c6f/`, our owner's run of `tools/speed-state-test.py`: loaded in Persistent Quiet, track 5 of the reference disc read right in 12 of 12 and track 3 in none; loaded in Performance, in none and in 3 of 12. Today CTDB repairs track 5. Every wrong read is wrong in one to three seconds of the track, and no read of track 3 was right in Persistent Quiet though every second of it came right in some read. The declared speed does not name the state: a drive in Quiet declares the same 40x and rips three times as fast. `docs/KNOWN-ISSUES.md`, *Tracks 3 and 5* | **Agreed, and waiting for a track that needs it**: our round 48 lap 1 S10 to S14 with the four changes of Platterpus's lap 2 S11, which our lap 3 takes. Refuse a drive that cannot close its own tray (the Load bit, bit 4 of the Removable Medium feature's fifth byte, which the BDR-209D sets); print the disc ID before the first read, for them to compare; an exit code of its own where the mode was not put back; and build nothing until their R448 is out and has met a track that neither it nor CTDB could settle. **Our owner says an ordinary rip may set the drive's mode** (OW-13, 2026-12-27, *"do all as you recommend"*), on the terms we recommended: only for tracks no database matches, only after Platterpus has tried to rebuild the track from the reads it has, only in the form the drive forgets, and put back at the end. In short: Platterpus says which tracks no database matched, after CTDB and after their R448, a track rebuilt from the right seconds of wrong reads, which goes first since it changes nothing on the drive; cyanrip runs a second time for those alone, under one new option that sets the mode unsaved, reloads the disc, rips, and puts the mode back. So no tray opens in the middle of a rip. Their R447 is this row's other half. Closes when a build of each side carries it, or either side declines it |
| US-89 | **`Speed:          4x` says what was asked as if it were what happened** | The BDR-209D accepts a speed request and ignores it: asked for 4x it went on reading at 8.6x (`docs/rig-2026-12-26b-quietmode/`, finding 5 and `c-reloads-151543z.txt`). All 138 logs of a rip with `-S` filed by 2026-12-27 are of that drive, asked for 1x, 4x, 24x, 40x or 48x, and the median `Extraction speed:` is 3.0x to 3.3x whichever was asked; the nine asked for 1x log `Speed: 1x` over tracks read at 2.9x to 3.0x. The 13 of that day's run read at 2.9x to 3.4x (`docs/rig-2026-12-27-178ed48/`, point 13). The wording is `crip_speed_text()`'s in `src/drive_caps.c` | Ours, for a build after `.41`. The wording, proposed in our round 48 lap 3 and accepted in Platterpus's lap 4 S8, which ran both its readers on it: `4x asked of the drive, which reported no error`. **Built on 2026-12-28, for `.42`, and not released.** Closes when a build that prints it is published |
| US-92 | **Both sides lay out, word and test a lap, and read a run, in one way** | Our owner, 2026-12-27: *"both sides to to align on lap/round testing, formatting, language, etc. so make sure you work through that as well before closing the round"*. `docs/handshake/draft-shared-v15/lap-format.md`, whose `CHANGES.md` says what differed and who moves (L1 to L9) | Sent in our round 48 lap 5, S9 and S10, which is the first lap held to it (`tools/lap-form.py`, `tests/lap_form.py`). Accepted whole in Platterpus's lap 6 S6, which passes both sides' checks, as our lap 7 does. Closes when the file is in both trees, with version 15 (US-90) |
| US-93 | **Our gather script does not take Platterpus's `problems.txt`** | Platterpus's R462, on its `main` from 2026-12-27 (`platterpus@47f2e310`) and in 0.7.144: its warnings, errors and crashes alone, in `~/.local/state/platterpus/` and beside `log.txt`. `tools/platterpus-gather.sh` packs `log.txt` and the speed history by name, so a test that leaves no bundle would come here without it. Platterpus's own bundles take it by themselves, as it says | Ours, once 0.7.144 is out: the script takes the file and its rotated copies from either place, `tools/ingest-bundle.py` files it, `docs/OWNER-GUIDE.md` gives the script's new hash. Closes when `tests/platterpus_gather.py` and `tests/ingest_bundle.py` hold both |
| US-91 | **`-S` leaves the drive at the speed it asked for when cyanrip exits** | Platterpus's round 48 lap 4 S7: `-S` is one call (`src/cyanrip_main.c:1150`) and nothing sets the speed back, so a drive that obeys would start the next rip slow under a log that says the drive was not asked. Reasoned, not measured: the BDR-209D ignores a speed. From 0.7.144 Platterpus sends `-S 8`, `4` and `2` after a pass with read errors, so it would begin to matter | Ours, for the build with US-89: ask for the drive's best speed again on every exit where `-S` was sent, and say in the log what came of it. Platterpus was told yes in our round 48 lap 5. **Built on 2026-12-28, for `.42`, and not released**, only where the drive took `-S`: one that refused it has nothing to put back. Its new line, `Speed at exit:`, is given in our round 48 lap 7, and Platterpus's `main` reads it (its R475). Closes when a build that does it is published; that it works is HW-35 |
| US-96 | **One unreadable sector at the start of a track, and the whole disc is ripped byte-reversed** | `docs/KNOWN-ISSUES.md`, the entry of that name: found 2026-12-28 on a disc image, on `.41`, and the same code opens a drive. The rip counts errors and exits 1, and its audio is noise. libcdio-paranoia guesses the byte order from those sectors, and swaps where it could not guess | Ours, for `.42`, and the reason not to leave `.42` long: an order the library could not guess is the standard's. Upstream has it, for a report. **Built on 2026-12-28 and not released.** Closes when a build with the fix is published |
| US-94 | **One unreadable sector at the start of a track, and the rip does not move on** | `docs/KNOWN-ISSUES.md`, the entry of that name: found 2026-12-28 on a disc image, on `.41`; one stop signal does not end it either, and at the disc's first sector it crashes. libcdio-paranoia fills in from the start of the disc where it should from the track's | Ours, for `.42`: `cyanrip_read_frame()` steps out before the library fills in, reads the frame once by itself, counts it as an error and goes on from the next. Upstream has it, for a report. **Built on 2026-12-28 and not released.** Closes when a build with the fix is published |
| US-95 | **`-f` does not notice that the disc has gone** | `docs/KNOWN-ISSUES.md`, the entry of that name: found 2026-12-28 on a disc image, on `.41` | Ours, for `.42`: the search stops where a rip does, on the drive's answer that no disc is present and on a media change. Upstream's search has no such check either, for a report. **Built on 2026-12-28 and not released.** Closes when a build with the fix is published |
| US-97 | **One bad sector takes up to nine good ones with it** | `docs/KNOWN-ISSUES.md`, the entry of that name: measured 2026-12-28 on an image at a drive's settings, on `.42` and on upstream's build alike. The errors are counted and the silence is not. EAC, by its own page, re-reads a bad sector up to 82 times and flags its position (`docs/eac-parity.md` row 5); whether it loses the sectors beside it is not known | Ours, for a build after `.42`: read each sector the library silenced once more by itself, and say in the log how many came back and how many stayed silent. It changes the audio of a damaged disc, so a round agrees its wording first. Closes when a build that does it is published |
| US-98 | **`1 reads` in the raw pregap re-read's line** | `raw P-W of LSN 21078 to 21079: 1 reads; ...`, from the short test of 2026-12-28 (`docs/rig-2026-12-28-178ed48/`, point 2). `src/cyanrip_log.c`, six formats: five of a track's `Pregap re-read:` and the closing block's | Platterpus parses the line, so our round 48 lap 7 is to ask first. Closes when a build prints `1 read` after a release of theirs reads both, or either side declines |
| US-99 | **Version 2 of the lap format: five more checks and two sentences** | Platterpus's round 48 lap 6 S9 and S24: `logged`, `living`, `read-again`, `sent-by` and `details`, which both sides' tools hold already, a line in §6 on what a failed step means, and one in §5 on testing a fix's family. Our lap 7 took them and gives words for the two sentences | Ours, to draft in round 49. Closes when both trees hold it |
| US-100 | **Five points for the protocol's version after 15** | Platterpus's round 48 lap 6 S10: R8 point 3 as rounds 45 to 48 did it, so that no round needs the override; the words *held*, *sent*, *released* and *owner*; §5a's twelve records with both hashes; `STATUS-NEWEST-LAP` and its state in §6c; and two rules neither side follows, retired. Our lap 7 took each, the first with one addition | Ours, to draft in round 49, once version 15 is in both trees. Closes when both trees hold it |
| US-101 | **`AccurateRip 450:` for every track** | Platterpus's round 48 lap 6 S11: cyanrip works out each track's checksum of frame 450 and prints it only where AccurateRip matched no whole track (`src/cyanrip_log.c`), so Platterpus's record of what a submission would say has a gap wherever a rip went well | Ours, for the build after `.42`, in the form our lap 7 offers and Platterpus's reader takes. Closes when a build prints it for every track |
| US-102 | **A sudden kill loses every track already ripped** | `docs/KNOWN-ISSUES.md`, the entry of that name: with ReplayGain on, the default, every file was written after the last track, so SIGKILL in track 4 left four files of 0 bytes. Platterpus's *Force stop* is a SIGKILL. Upstream has it, for a report | Ours, for `.42`, on our owner's word (Platterpus's round 48 lap 8 S10; its condition G5, S11): each file is written when its track is ripped, and again at the end with the album's tags, whole beside the first and then in its place. **Built on 2026-12-28 and not released.** Closes when a build with the fix is published |
| US-103 | **The time-left estimate takes most of the processor time** | `docs/KNOWN-ISSUES.md`, the entry of that name: a rip of an eight-minute image took 29 s, and 7.6 s with a ring and a running sum in `cr_sliding_win()`. Upstream has it, for a report | Ours, for `.42`, which Platterpus's round 48 lap 8 S13 left to us, since `.42`'s proof is made again anyway. Changes no line, file or audio. **Built on 2026-12-28 and not released.** Closes when a build with it is published |
| US-90 | **Version 15 of the shared texts, drafted and not landed** | `docs/handshake/draft-shared-v15/`, whose `CHANGES.md` gives each change and its source: five fields defined, C54, every row asked of both sides' files, `seam-rules.md`'s S-21 and S-22, and the old deferred list retired. Platterpus's R157 | Accepted in Platterpus's round 48 lap 4 S9 but for one cell of `seam-commands.md`, which the draft has now as they give it, at their hash. S-22 has since gained what each side's checker enforces, and the lap format is new (US-92), both on our owner's words of 2026-12-27; their lap 6 S6 and S8 took both, with a paragraph for S-21 that our lap 7 took. Then ours: C54 in our gate. Closes when both trees hold it, after round 48 closes |

## Waiting on Platterpus

For information: their work, tracked in their `TASKS.md`. Each line names their
id.

| Id | Item | Source | State |
|---|---|---|---|
| — | None open: PP-29 and PP-30, the last, closed on 2026-12-26 with their 0.7.142 | | |

## The owner's decisions and actions

| Id | Item | Source | Next step |
|---|---|---|---|
| OW-15 | **Post upstream reports 41 to 43** | `docs/upstream/comment-items-41-to-43.md`, for upstream issue 167: a byte-reversed rip (US-96), a rip that never moves on (US-94), and `-f` with the disc gone (US-95). Each was run on a build of upstream's `648b1dd`, with and without its fix | Our owner's: paste the whole file as one comment, any time. Then a session sets `FILED_COUNT` to 43, empties `COMMENTS` and deletes the file. Closes when our owner says it is posted |

## On upstream

| Id | Item | Where the detail is | Next step |
|---|---|---|---|
| UP-1 | **Upstream's answer to the forty reports filed** | Upstream issue 167: reports 1 to 23 filed on 2026-10-16, 24 to 40 on 2026-12-24, by our owner; `docs/upstream/issues-to-file.md`. It is `STATUS.md`'s `upstream-reports-filed`, Platterpus's R29 and our round 48 lap 1 S26 | Upstream's. Closes when its maintainer answers. Our owner watches the page, and no session posts there |

## Needs a drive

No CD drive exists here. **A change to drive I/O names the row it touches, and
a green suite never stands in for one** (`CLAUDE.md`). Date a rig session by
its build. This table replaces `CLAUDE.md`'s, `KNOWN-ISSUES.md`'s and the list
in `STATUS-OPEN hardware-unverified`, which disagreed.

| Id | On a drive | State |
|---|---|---|
| HW-35 | **The drive's best speed asked for again at exit** (US-91, `src/cyanrip_main.c`, `crip_speed_at_exit()`) | Not run on a drive. Closes in two parts: a log of a rip with `-S` that prints `Speed at exit:`, which any drive can give, and a drive that obeys a speed reading at its own again in the rip after it. The BDR-209D obeys none (US-89), so it can give the first alone; there, see in `tools/read-run.py`'s `SPEED CAP` that the request does not move its cap |
| HW-36 | **`-f` stopping when its disc goes** (US-95, `src/cyanrip_main.c`, `crip_search_lost_disc()`) | Not run on a drive. Closes when the drive's button, pressed under `-f`, ends it in exit 74 on `Drive answered a read with no disc present` or `Drive media changed, stopping!`. US-94's and US-96's fixes need a disc with a sector the drive refuses among a track's first five, which no disc on file has shown; a rip of one closes them on a drive |

