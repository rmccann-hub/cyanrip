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
  Last full review: 2026-12-29, for round 49's opening lap, whose *Pending* and
  *Open* give every row and Platterpus's 56. It found `docs/OWNER-GUIDE.md` sending
  our owner into the long run on `.42`, and US-99 and US-100 not saying that their
  drafts were written. An earlier review is in the opening lap it was made for.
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
| US-97 | **One bad sector takes up to nine good ones with it** | `docs/KNOWN-ISSUES.md`, the entry of that name: measured 2026-12-28 on an image at a drive's settings, on `.42` and on upstream's build alike. The errors are counted and the silence is not. EAC, by its own page, re-reads a bad sector up to 82 times and flags its position (`docs/eac-parity.md` row 5); whether it loses the sectors beside it is not known | Built for `.43`: each sector the library silenced is read once more by itself, and the log says how many it filled in and how many not (`Filled in:`). It changes the audio of a damaged disc, so round 49 agrees the wording first. Closes when `.43` is published |
| US-98 | **`1 reads` in the raw pregap re-read's line** | `raw P-W of LSN 21078 to 21079: 1 reads; ...`, from the short test of 2026-12-28 (`docs/rig-2026-12-28-178ed48/`, point 2). `src/cyanrip_log.c`, six formats: five of a track's `Pregap re-read:` and the closing block's | Built for `.43`, which is out only once Platterpus's 0.7.144 is: that release takes both, and 0.7.143 would lose the line's counts (its round 48 lap 8 S7). Closes when a build that prints `1 read` is published |
| US-99 | **Version 2 of the lap format: five more checks and two sentences** | Platterpus's round 48 lap 6 S9 and S24: `logged`, `living`, `read-again`, `sent-by` and `details`, which both sides' tools hold already, a line in §6 on what a failed step means, and one in §5 on testing a fix's family. Our lap 7 took them and gives words for the two sentences, which Platterpus's lap 8 S15 took as they stand | Drafted 2026-12-29, `docs/handshake/draft-shared-v16/`, for Platterpus to accept or amend in round 49. Closes when both trees hold it |
| US-100 | **Five points for the protocol's version after 15** | Platterpus's round 48 lap 6 S10: R8 point 3 as rounds 45 to 48 did it, so that no round needs the override; the words *held*, *sent*, *released* and *owner*; §5a's twelve records with both hashes; `STATUS-NEWEST-LAP` and its state in §6c; and two rules neither side follows, retired. Our lap 7 took each, the first with one addition, which Platterpus's lap 8 S15 took | Drafted 2026-12-29, `docs/handshake/draft-shared-v16/`, for Platterpus to accept or amend in round 49. Closes when both trees hold it |
| US-101 | **`AccurateRip 450:` for every track** | Platterpus's round 48 lap 6 S11: cyanrip works out each track's checksum of frame 450 and prints it only where AccurateRip matched no whole track (`src/cyanrip_log.c`), so Platterpus's record of what a submission would say has a gap wherever a rip went well | Built for `.43`, which is out only once Platterpus's 0.7.144 is: every release of theirs before it takes such a line for a match on one frame alone (its round 48 lap 8 S8). The form is agreed: `(not looked up: the whole track matched)` (its S9). Closes when a build prints it for every track |
| US-110 | **At `-P 1`, a bad sector among the last few of the disc is lost and the log says no error** | `docs/KNOWN-ISSUES.md`, *Two faults of `-P 1` at the ends of a disc*: `Track 3 read with no error reported.`, `Ripping errors: 0` and exit 0 over seven silent frames, with a `READERR: 1` in the counts below. `.41` does the same. Found by `.42`'s second reader | Ours, for `.43`. **Built on 2026-12-29 and not released.** Closes when a build with it is published |
| US-111 | **At `-P 1`, a bad sector among the first six of a disc image moves the rest of the audio** | `docs/KNOWN-ISSUES.md`, *Two faults of `-P 1` at the ends of a disc*. In `.41` such a rip did not end within 20 s; since US-94 it ends, with errors and exit 1, and with other tracks' audio out of place. Taken for a drive too, on other images: US-113 | Ours, for `.43`. **Built on 2026-12-29 and not released.** Closes when a build with it is published |
| US-112 | **Under `-K`, a full disk can still cut off the log** | `-K` writes a track as it is read, so the file the disk has no room for is the one being read: its encoder ends the rip, the half file stays, and the log has what room is left. On a 5 MB disk the log was cut off there on 2026-12-29, unsigned and with no closing block, as with `.41`. The default has emptied such a file since `.42` (`crip_not_whole()`, `src/cyanrip_encode.c`). Emptying it was not enough: a line logged in the moment before it was lost, and 23 of 48 such logs were cut with room to spare, so what a log or a CUE sheet has no room for is now kept until it has (`src/owed_text.c`) | Ours, for `.43`. **Built on 2026-12-29 and not released.** Closes when a build with it is published |
| US-113 | **One bad sector in a silence moves the music after it, and the next track is called clean** | `docs/KNOWN-ISSUES.md`, the entry of that name: found 2026-12-29 by the fresh reader of `.43`'s code, on disc images and on no drive, at the default `-P 3`, in every build so far and in upstream's. 17 of 576 bad sectors moved the whole of the next track under `read with no error reported` | Ours, for `.43`. **Built on 2026-12-29 and not released.** Closes when a build with it is published |
| US-114 | **Two tracks whose file names are one are written over each other, and the log calls the rip whole** | Platterpus's round 48 lap 10 S18: with `-F "{title}"` and one title for both, `.42` prints a warning, writes the second over the first and ends `Rip completed:  yes (2 of 2 tracks)` at exit 0. Every build so far does it, and upstream's prints the same warning. No scheme of Platterpus's leaves the track's number out | Ours, for `.43`. **Built on 2026-12-29 and not released:** such a rip is refused at exit 64 before a track is read, or at the second track where the name takes the ISRC, or where the file system alone takes two names for one: `Intro.flac` and `intro.flac` on macOS and Windows, or a link. Closes when a build with it is published |
| US-115 | **A stop waits minutes for a frame that will not verify** | `docs/KNOWN-ISSUES.md`, the entry of that name: found 2026-12-29 by the second reader of `.43`'s code, on disc images and on no drive, in every build so far and in upstream's. 280 s from a SIGTERM to the end of the rip where one sector read differently each time. A signal and `--stop-track-file` alike | Ours, for `.43`. **Built on 2026-12-29 and not released.** Closes when a build with it is published |
| US-106 | **`-c` past a release's discs ripped on, untitled** | `src/musicbrainz.c`, `mb_metadata()`: what `mb_release()` returned was dropped for a release the DiscID found, so `-c 3` on a release of two discs ripped it with every track `Unknown track`, at exit 0. Found by our owner's session that keeps the skills, 2026-12-28, and measured the same day | Built for `.43`: exit 64 before any read, as for a release `-R` names. An exit code changes, so round 49 says so first; every rip of Platterpus's passes `-N` and asks nothing here. Closes when `.43` is published |
| US-107 | **A `"` or a line break in a title broke the CUE sheet under `-T os_simple` and `os_unicode`** | A CUE sheet cannot write either inside a quoted name, and those two modes kept both in the file's name on Linux and macOS: `FILE "1 - "Heroes".flac" WAVE`. Same source and day as US-106 | Built for `.43`: both are substituted in every mode, as the default mode has always done, but for what `-D` itself names in those two, where the rip has to go into the folder that is there. It changes P7c, P7f and names those two modes give, so round 49 agrees it first; Platterpus passes `-T unicode`, whose names do not change. Closes when `.43` is published |
| US-108 | **A cover the server refused was called `not found!`** | `src/coverart.c`, `fetch_image()`: every HTTP code from 400 up printed `Unable to get cover art "Front": not found!`, a busy server's 503 among them. Same source and day as US-106 | Built for `.43`: a 404 or a 410 is `not found!` as before, and any other code reads `the server answered with HTTP code 503!`. A new line, so round 49 agrees it first. Closes when `.43` is published |
| US-109 | **A title could show a log line in another order than it is stored** | `src/log_escape.c` wrote the nine characters that reorder text, U+202A to U+202E and U+2066 to U+2069, as they came, so one in a title changes how the rest of its line reads. Same source and day as US-106 | Built for `.43`, for the log: each is written `<U+202E>`, as a line break already is; tags keep the disc's own. Round 49 agrees it first, and asks whether file names should lose them too, which changes P7f and so Platterpus's prediction of our folder. Closes when `.43` is published and that is answered |
| US-105 | **Round 49's laps declare protocol 15, once both sides have said their gate implements it** | `PROTOCOL.md` §23: both trees hold v15. Our gate implements it, and its one new check, C54, is asked of both sides' closing laps (`tests/release_gate.py`) | Ours to say in round 49 lap 1 and Platterpus's in their lap 2; our lap 3 is the first that can declare 15, and this row leaves with it |

## Waiting on Platterpus

For information: their work, tracked in their `TASKS.md`. Each line names their
id.

| Id | Item | Source | State |
|---|---|---|---|
| — | None open: PP-29 and PP-30, the last, closed on 2026-12-26 with their 0.7.142 | | |

## The owner's decisions and actions

| Id | Item | Source | Next step |
|---|---|---|---|
| OW-15 | **Post upstream reports 41 to 57** | Two files for upstream issue 167. `docs/upstream/comment-items-41-to-45.md`: a byte-reversed rip (US-96), a rip that never moves on (US-94), `-f` with the disc gone (US-95), a killed rip that loses its finished tracks (US-102), and an estimate that takes most of the processor time (US-103). `docs/upstream/comment-items-46-to-57.md`: twelve more, among them a bad sector that takes nine good ones with it, one that moves the whole next track under `successfully` (US-113), and a Ctrl-C that waits 41 seconds (US-115). Each was run on a build of upstream's `648b1dd`, with and without its fix, but 46, whose fix was run on ours alone | Our owner's: paste each file whole as a comment of its own, any time, the first one first. Then a session sets `FILED_COUNT` to 57, empties `COMMENTS` and deletes the files. Closes when our owner says it is posted |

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
| HW-36 | **`-f` stopping when its disc goes** (US-95, `src/cyanrip_main.c`, `crip_search_lost_disc()`) | Not run on a drive; Platterpus's script has the step, built and not yet run (its R507). Closes when the drive's button, pressed under `-f`, ends it in exit 74 on `Drive answered a read with no disc present` or `Drive media changed, stopping!`. US-94's and US-96's fixes need a disc with a sector the drive refuses among a track's first five, which no disc on file has shown; a rip of one closes them on a drive |
| HW-37 | **A frame the library gave no audio for, read once more by itself** (US-97, `src/cyanrip_main.c`, `crip_fill_silence()`) | Not run on a drive. Closes when a rip of a damaged disc on a build from `.43` on prints `Filled in:` with at least one frame used, and two such rips give those frames the same audio, or differ and the difference is looked into |

