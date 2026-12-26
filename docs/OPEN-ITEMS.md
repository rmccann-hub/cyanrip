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
  close before round 47 does, which took nine rows to six; the runs of 2026-12-25 and 26 left five, and our owner's drive tests of 2026-12-26 opened two; before it,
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
| US-82 | **Two sectors left undecided in a pregap search are not read again raw, only one** | `docs/rig-2026-12-25b-9559c6f/`, point 10, and `docs/KNOWN-ISSUES.md`: a CD-R's first rip lists `pregap of track 2 unknown (sub-channel search bounds did not meet)` with LSN 21078 to 21079 undecided, where the disc's five other logs say 150 frames. The raw P-W re-read runs where one sector is left (`src/pregap.c`, `pregap_search_subq_then_pw()`), so it did not run. The log is right as printed, and the track's audio is not touched by it | Ours, for `.41`, and proposed in round 48's opening lap, since it can turn an `unknown` a reader parses into a length. It wants a test on `tests/subq.c`'s simulated drive with two sectors answering for a neighbor. Not seen on any other disc or run |
| US-83 | **A rip reads on for about a minute after the tray opens** | `docs/rig-2026-12-26-9559c6f/`, point 4: the drive answered 490 reads with `2/3A/02`, *medium not present, tray open*, over 65 s before `Drive media changed, stopping!`. cyanrip asks about the disc between frames, and libcdio-paranoia kept trying the frame in hand. The log carries 490 of libcdio's lines saying *unknown* or *unable to access* for a cause the drive had named. The rip ends as a failure either way, exit 74, no track claimed; on 2026-12-19 it took three refused reads | Ours, for `.41`, and proposed in round 48's opening lap, since the lines a reader meets change: stop at the first read refused with sense key 2, ASC `3Ah`, the way a SIGTERM stops a held read. Its test needs a shim that answers a read with that sense |
| US-84 | **A rip could read each track in the drive's better state, and nobody has tried** | `docs/rig-2026-12-26b-quietmode/` and `docs/KNOWN-ISSUES.md`, *Tracks 3 and 5*: the drive's Quiet Mode at a load chooses its 14x or 40x state. Track 3 of the reference disc reads right in a third to a half of its reads at 14x and almost never at 40x; track 5 in a fifth to a half at 40x and almost never at 14x, so today it is CTDB that repairs it | Our owner's two-state test (`tools/speed-state-test.py`; yes on 2026-12-26), about an hour with nobody needed. If the two tracks follow the state, round 48 is asked who sets the mode, unsaved, and when a rip reloads the disc: it is a vendor command that changes a drive's setting, which Platterpus's test plan refuses in its saved form |
| US-85 | **`C2 errors:      not declared by drive (capabilities page, not measured)` is printed of a drive that declares C2 elsewhere** | Every record of the BDR-209D holds its CD Read feature, 001Eh, with `c2_flags: true`, beside a page 2Ah that says no; the drive does return C2 pointers. The line names its source and reads as if the drive had said nothing | Ours, for `.41`: read both and say which declares it. The line is one Platterpus reads, so the wording goes in round 48's opening lap |

## Waiting on Platterpus

For information: their work, tracked in their `TASKS.md`. Each line names their
id.

| Id | Item | Source | State |
|---|---|---|---|
| PP-29 | **A test started before Platterpus knows the disc closes the album picker by mistake, and stops** | `docs/rig-2026-12-25-9559c6f/`, points 1 to 4: our owner's Full acceptance run of 2026-12-25 04:53:32Z, started 22 s after the app opened. MusicBrainz's answer to the start-up read opened *Pick a MusicBrainz release* while the script's section D was opening windows to test, and the `cancel` meant for *Set up drive* closed the picker. `cancel` answers the window on top, not the one it was written for, and records a pass (`platterpus@12fe1075f8b69775622c51635d07e8f135942fb6:src/platterpus/uiscript/runner.py:1775`). The rescan's answer was then declined as already being asked, and the run ended at section E after 600 s, with no rip. Its last reason, *"MusicBrainz gave no answer in time"* (L705), is wrong: it answered twice | Theirs, on their `main` too at `f6f19e4b8`. **No release is needed before the run:** answering the picker and waiting for the track titles before *Run* avoids it, as the four runs before it did, and the owner guide says so from 2026-12-25. The next run, the same day, did so and ran to its end. **Fixed on their `main` the same day** (their R432, `platterpus@be91746ce`): a test waits for the lookup before it opens a window, and each step closes the window it opened or says it could not; and the reason is mended (their R434, `platterpus@6a39fafe6`). Next: it closes with the release that carries both, their 0.7.142 or after |
| PP-30 | **A test whose session folder is moved away runs on for hours with nowhere to write its report, and does not say so** | `docs/rig-2026-12-25b-9559c6f/`, point 1: the folder went to the Trash during `repeat rip 4`, and 0.7.141 read for nearly four hours more. Its rips went on being filed, since a rip makes its own folder, but `evidence/run/` was gone: five `record-kernel-log` steps and `cd-paranoia -A`'s saved output failed with `FileNotFoundError`, and `report.json` and the transcript were never written. The window's saved transcript and the app's log were all that was left of the verdict. The four steps after the rip said *"no rip log has been parsed in this session"*, of a session that had parsed dozens | Theirs. Nothing of cyanrip's was lost. **Fixed on their `main` on 2026-12-26** (their R436, `platterpus@d0334384b`): a run makes its folder again, says so, and packs its bundle from both places. Next: it closes with the release that carries it, their 0.7.142 or after |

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
| — | None open that waits on a change of ours: HW-32, the last, closed on 2026-12-26. The two-state test, US-84, is a question for the drive | |

