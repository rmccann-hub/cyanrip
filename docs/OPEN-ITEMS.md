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
  word of 2026-11-16). Last full review: 2026-12-24, on our owner's word to close as much as can
  close before round 47 does, which took nine rows to six, seven since the run of 2026-12-25; before it,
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
| US-78 | **Three parts held for the next change to the shared texts** | Our round 46 lap 7 S5 and S6: `PROTOCOL.md`'s *Declaring N* paragraphs from v10 to v13 forbid a lap to declare N before both gates implement it, and each ends *"vN governs from round M"*, which `seam-rules.md`'s history copies (*"v11 binds from round 46"*); a round's first laps cannot follow both when the protocol steps. The three: (a) each *"vN governs from round M"* becomes *"round M's laps declare N once both gates implement it, and a lap is read under the protocol it declares"*; (b) each *"vK binds from round M"* in `seam-rules.md`'s history becomes *"vK binds a lap that declares protocol N, which names it"*; (c) `seam-rules.md` §5's example reads 11, as our round 46 lap 5 S6 agreed | **Drafted 2026-12-19** in `docs/handshake/draft-shared-v14/CHANGES.md`, both ways: (A) as S6 proposed, and (B) one new section stating the rule, since v13 §21 edits no word of §10 to §20. **Agreed in form (B)** by their round 46 lap 8 S3, and landed in neither tree. **Written out whole on 2026-12-24**, as `PROTOCOL.md` v14 (`3b11ae1d…`) and `seam-rules.md` v12 (`12c50cf1…`) in the same folder, with the rule both gates now run, that two closing laps name one build (our round 47 lap 3 S5, PP-28). **Platterpus has read both whole** and says their round 47 lap 4 accepts them at those hashes (their standing status, `platterpus@59c88f57c`, R429). Next: that lap, after the run; then both sides land them, and this row closes |
| US-79 | **`Tray lock:` says what the lock came to at the open, and the tray can open after it** | `docs/rig-2026-12-19-b01dfff/`, point 5: a rip printing `Tray lock:      held by cyanrip (--lock-tray)` stopped when the tray opened 85 s after the open, our owner having pressed the drive's button (HW-26, closed 2026-12-21 on their word), and its record's page 2Ah *Lock State* reads 0 at exit. The record holds the state at exit (`drive_declared.declared_at_exit.capabilities_page`, byte 6, bit 1); the log does not say it, so a reader of the log alone is entitled to think the lock held throughout | Proposed in our round 46 lap 9 S10, a `Lock at exit:` line under `--lock-tray`, and read by Platterpus as a proposal for round 47 (their lap 10 S8). **Built for `.40`, 2026-12-23**, in the three forms our lap 9 S10 gave, `not read` with its reason among them, and tested on the rig's own page 2Ah of that run. **On the drive, 2026-12-23** (`docs/rig-2026-12-23-9559c6f/`, point 2): the line printed in all 151 logs whose lock was held, 146 `held` and 5 `not read (the run was stopped by a signal)`, and in no other. **The whole Full acceptance run of 2026-12-25** (`docs/rig-2026-12-25b-9559c6f/`, point 3) says the same over five discs: 194 of 194 locked logs, 187 `held` and 7 `not read`, and nobody pressed the button. Next: a press during an ordinary rip, about five minutes by hand, for `NOT held` (HW-32); round 47 does not wait on it |
| US-82 | **Two sectors left undecided in a pregap search are not read again raw, only one** | `docs/rig-2026-12-25b-9559c6f/`, point 10, and `docs/KNOWN-ISSUES.md`: a CD-R's first rip lists `pregap of track 2 unknown (sub-channel search bounds did not meet)` with LSN 21078 to 21079 undecided, where the disc's five other logs say 150 frames. The raw P-W re-read runs where one sector is left (`src/pregap.c`, `pregap_search_subq_then_pw()`), so it did not run. The log is right as printed, and the track's audio is not touched by it | Ours, for `.41`, and proposed in round 48's opening lap, since it can turn an `unknown` a reader parses into a length. It wants a test on `tests/subq.c`'s simulated drive with two sectors answering for a neighbor. Not seen on any other disc or run |

## Waiting on Platterpus

For information: their work, tracked in their `TASKS.md`. Each line names their
id.

| Id | Item | Source | State |
|---|---|---|---|
| PP-21 | **X7's button step recorded the tray shut while it was open** | `docs/rig-2026-12-19-b01dfff/`, point 5: the drive refused reads as *tray open* at 16:25:43Z, and the app's own watcher logged `disc -> open` at 16:25:46Z and the disc back at 16:26:09Z, yet `press-eject-button` recorded *"not measured: nobody pressed the button within 120 s (the tray stayed shut)"*. It probes the tray only once the rip has ended and its time box is over (`platterpus@5c5deb5c:src/platterpus/uiscript/locked_eject_verbs.py:280-296`), and its *Your turn* prompt was lowered as it was shown (`WINDOWS-TO-FRONT.txt`, 16:25:19Z). **Our owner confirmed on 2026-12-21** that they pressed the button and pushed the tray back in, so the step's *"nobody pressed the button"* and *"the tray stayed shut"* are both wrong | Their 0.7.139 reads the tray from the rip's own record (R402, `platterpus@362d392db79bc045cf9557d293b2aeb03cf2a7b5:src/platterpus/uiscript/locked_eject_verbs.py:253-259`), but **on a real rip it never has, up to 0.7.141**: it calls a property as a method, so the step says *"no record was named for this rip"* of a rip whose record is in the bundle (`docs/rig-2026-12-23-9559c6f/`, the transcript's L2728, which our point 4 quoted without that line). Platterpus found it and fixed it on their `main` (R424, `platterpus@7712766ad34b36953041079bb6d7050ceba7e29a`). Nobody has pressed the button since 2026-12-19. **0.7.141 can still see a press without the record:** it checks the tray itself once the rip has ended, and an open one reads as *"a press reached the drive under the lock"* or *"THE TRAY WAS OPEN"*, then is closed for the person (`platterpus@12fe1075f8b69775622c51635d07e8f135942fb6:src/platterpus/uiscript/locked_eject.py:303-352`, `locked_eject_verbs.py`, its `waiting` and `probing` steps). So a tray that opens is best left open. The step is information either way and cannot fail a run. **In the whole run of 2026-12-25 nobody pressed it either** (`docs/rig-2026-12-25b-9559c6f/`, point 11). Next: a press during an ordinary rip, whose log and report say what the drive reported without this step; the row closes when Platterpus's next release reads the rip's record on a real rip |
| PP-29 | **A test started before Platterpus knows the disc closes the album picker by mistake, and stops** | `docs/rig-2026-12-25-9559c6f/`, points 1 to 4: our owner's Full acceptance run of 2026-12-25 04:53:32Z, started 22 s after the app opened. MusicBrainz's answer to the start-up read opened *Pick a MusicBrainz release* while the script's section D was opening windows to test, and the `cancel` meant for *Set up drive* closed the picker. `cancel` answers the window on top, not the one it was written for, and records a pass (`platterpus@12fe1075f8b69775622c51635d07e8f135942fb6:src/platterpus/uiscript/runner.py:1775`). The rescan's answer was then declined as already being asked, and the run ended at section E after 600 s, with no rip. Its last reason, *"MusicBrainz gave no answer in time"* (L705), is wrong: it answered twice | Theirs, on their `main` too at `f6f19e4b8`. **No release is needed before the run:** answering the picker and waiting for the track titles before *Run* avoids it, as the four runs before it did, and the owner guide says so from 2026-12-25. The next run, the same day, did so and ran to its end. **Fixed on their `main` the same day** (their R432, `platterpus@be91746ce`): a test waits for the lookup before it opens a window, and each step closes the window it opened or says it could not; and the reason is mended (their R434, `platterpus@6a39fafe6`). Next: it closes with the release that carries both, their 0.7.142 or after |
| PP-30 | **A test whose session folder is moved away runs on for hours with nowhere to write its report, and does not say so** | `docs/rig-2026-12-25b-9559c6f/`, point 1: the folder went to the Trash during `repeat rip 4`, and 0.7.141 read for nearly four hours more. Its rips went on being filed, since a rip makes its own folder, but `evidence/run/` was gone: five `record-kernel-log` steps and `cd-paranoia -A`'s saved output failed with `FileNotFoundError`, and `report.json` and the transcript were never written. The window's saved transcript and the app's log were all that was left of the verdict. The four steps after the rip said *"no rip log has been parsed in this session"*, of a session that had parsed dozens | Theirs. Nothing of cyanrip's was lost. Next: told to Platterpus in our round 47 lap 5: write the report to the bundle folder where the run's own is gone, or make the folder again, and say in the window that it went |

## The owner's decisions and actions

| Id | Item | Source | Next step |
|---|---|---|---|
| — | None open: OW-8, the last, closed on 2026-12-24 | | |

## Needs a drive

No CD drive exists here. **A change to drive I/O names the row it touches, and
a green suite never stands in for one** (`CLAUDE.md`). Date a rig session by
its build. This table replaces `CLAUDE.md`'s, `KNOWN-ISSUES.md`'s and the list
in `STATUS-OPEN hardware-unverified`, which disagreed.

| Id | On a drive | State |
|---|---|---|
| HW-32 | **What `.40` adds, on the rig: `Lock at exit:` after the tray opens under the lock** | Both of `.40`'s additions ran on 2026-12-23 (`docs/rig-2026-12-23-9559c6f/`), and all but one form of them is seen. **Track 9's pregap is decided in all 197 of its logs**, at 95 frames, 161 of them from 207 reads each one bit from passing (point 1), so that half is done. `Lock at exit:` printed `held` and `not read` as it should (point 2). `NOT held` did not occur: nobody pressed the drive's button, then or in the whole Full acceptance run of 2026-12-25 (`docs/rig-2026-12-25b-9559c6f/`, points 2, 3 and 11), where track 9 was decided in 163 of 163 logs. Next: `docs/OWNER-GUIDE.md`, *The drive's button, five minutes*, which should print `NOT held` |

