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
  close before round 47 does, which took nine rows to six; before it,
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
| US-59 | **The Full acceptance run tests everything it can, our owner's word of 2026-12-05** | `docs/handshake/full-run-round-45.md`: *"make the full acceptance run test for everything it can. if there are other things you need then spell them out and why the full acceptance run will not do it"*. Platterpus's new Full acceptance run, on their `main` after 0.7.133, already folds in the read-speed cap, damaged disc, drive speed, census and heat steps | Our round 45 opening lap asks Platterpus for the twelve steps a script could add (K1, K2, W, I1 to I3, Q, O, T3, T4, alternating discs, one bundle per test) and proposes what waits on `.38` (HW-26's lock, the ATIP under `-I`, their S17's measurements). What no run can do is listed there with who does it. Also for that lap: their in-app help gave the Full acceptance run as *"four to six hours"* in 0.7.133 (`platterpus@ca2576751976e3c6e1a77ccfa12d6c14c5341fc0:src/platterpus/help_content.py:547`); from 0.7.134 it says *"about 16 to 25 hours (17 to 27 while a newer cyanrip build is being tested"* (`platterpus@4faaa0e1b3b98e02807d7189c6fcb0b409376be2:src/platterpus/help_content.py:673-674`). **0.7.134's Full acceptance run, 2026-12-08, did not reach its damaged-disc steps** (`docs/rig-2026-12-08-a815ed3/`): their section X7 starts a rip and reads its accuracy with no `wait-for-rip` between (`platterpus@4faaa0e1:src/platterpus/rig_scripts/fullacceptance.txt:2657-2668`, and `blocks/drivecaptests.txt:134-145`), so the swap to the damaged disc and every later `cyanrip` step were refused while it read. **Fixed on Platterpus's `main` for 0.7.135** (`platterpus@c0bb0909`, their R312): X7 waits for its rip, and a new check refuses a script that reads a rip's result or the drive before the rip has ended. It was then set for round 45's Full acceptance run, whose damaged-disc steps it needed. **The one-disc run, 2026-12-10,** has no damaged-disc steps, and its one failure is X7 again in another form (`docs/rig-2026-12-10-6366c07/`, point 1): `press-eject-button 120` (L2446) waited 1,897.4 s for its rip to end, so the next step, `wait-for-rip 3600` (L2451), found no rip and failed. The verb waits for the rip whenever the lock held, pressed or not (`platterpus@e2d048ad:src/platterpus/uiscript/locked_eject_verbs.py:252-260`); R312's wait is right only where the lock is not held, as under `.37`. So X7 fails on every run of `.38`, attended or not. Platterpus's R347, for their 0.7.136 (`platterpus@597ed776:TASKS.md:223`), has the press step stop waiting when the rip ends and the wait accept a rip already ended, which mends both; its *"Nobody pressed the drive's button"* is narrower than the verb, which our next lap says. **The Full acceptance run, 2026-12-12, ended at Z4** (`docs/rig-2026-12-12-6366c07/`, point 1): `expect-drive-free 600` stands right after `cancel-rip` (`platterpus@e2d048ad:src/platterpus/rig_scripts/fullacceptance.txt:2985-2987`), where its own verb fails at once while a rip worker exists (`platterpus@e2d048ad:src/platterpus/uiscript/drive_free_verbs.py:94-100`), and `abort-if-failed` then blocked 335 steps: the damaged disc's secure re-read, the census and the unknown disc. Asked of Platterpus in our next lap. **The rerun, 2026-12-13** (`docs/rig-2026-12-13-6366c07/`, point 1): X7 and Z4 mended, and the de-emphasis pair passes; it ended at N3's `wait-for-rip 36000`, the damaged disc's secure re-read needing 10 to 12 h for track 18 alone, so the census, the unknown disc and Z9 did not run again; asked in our round 45 lap 11 S20, and decided as their R356. It was then set for round 46's Full acceptance run with Platterpus's 0.7.137, which carries the ten added steps (R355), runs the census and the unknown disc before the damaged disc, and gives N3 up to 16 hours (R356). **The run of 2026-12-14** (`docs/rig-2026-12-14-6366c07/`): every added step ran, but Z9; the census read two discs and the unknown disc ran; it ended at the 16-hour ceiling during Platterpus's securing pass after N3. **The whole run of 2026-12-19** (`docs/rig-2026-12-19-b01dfff/`): it ran to its end, and the census read four discs; the unknown disc's Z11 to Z13 did not run: the owner offered the census's CD-R, which 0.7.138's script could not use twice (Platterpus's round 46 lap 8 S32; our first reading said the disc was one MusicBrainz knows). Next: round 47's Full acceptance run, on Platterpus's newest release then; from 0.7.139 its script lets one disc fill every part it can (their lap 8 S14) |
| US-78 | **Three parts held for the next change to the shared texts** | Our round 46 lap 7 S5 and S6: `PROTOCOL.md`'s *Declaring N* paragraphs from v10 to v13 forbid a lap to declare N before both gates implement it, and each ends *"vN governs from round M"*, which `seam-rules.md`'s history copies (*"v11 binds from round 46"*); a round's first laps cannot follow both when the protocol steps. The three: (a) each *"vN governs from round M"* becomes *"round M's laps declare N once both gates implement it, and a lap is read under the protocol it declares"*; (b) each *"vK binds from round M"* in `seam-rules.md`'s history becomes *"vK binds a lap that declares protocol N, which names it"*; (c) `seam-rules.md` §5's example reads 11, as our round 46 lap 5 S6 agreed | **Drafted 2026-12-19** in `docs/handshake/draft-shared-v14/CHANGES.md`, both ways: (A) as S6 proposed, and (B) one new section stating the rule, since v13 §21 edits no word of §10 to §20. **Agreed in form (B)** by their round 46 lap 8 S3, and landed in neither tree. **Written out whole on 2026-12-24**, as `PROTOCOL.md` v14 (`3b11ae1d…`) and `seam-rules.md` v12 (`12c50cf1…`) in the same folder, with the rule both gates now run, that two closing laps name one build (our round 47 lap 3 S5, PP-28). Next: Platterpus accepts the two by hash in a lap of round 47, which need not wait for the run; both sides land them, and this row closes |
| US-79 | **`Tray lock:` says what the lock came to at the open, and the tray can open after it** | `docs/rig-2026-12-19-b01dfff/`, point 5: a rip printing `Tray lock:      held by cyanrip (--lock-tray)` stopped when the tray opened 85 s after the open, our owner having pressed the drive's button (HW-26, closed 2026-12-21 on their word), and its record's page 2Ah *Lock State* reads 0 at exit. The record holds the state at exit (`drive_declared.declared_at_exit.capabilities_page`, byte 6, bit 1); the log does not say it, so a reader of the log alone is entitled to think the lock held throughout | Proposed in our round 46 lap 9 S10, a `Lock at exit:` line under `--lock-tray`, and read by Platterpus as a proposal for round 47 (their lap 10 S8). **Built for `.40`, 2026-12-23**, in the three forms our lap 9 S10 gave, `not read` with its reason among them, and tested on the rig's own page 2Ah of that run. **On the drive, 2026-12-23** (`docs/rig-2026-12-23-9559c6f/`, point 2): the line printed in all 151 logs whose lock was held, 146 `held` and 5 `not read (the run was stopped by a signal)`, and in no other. Next: a press of the drive's button, for `NOT held`, in round 47's Full acceptance run (PP-21, HW-32) |

## Waiting on Platterpus

For information: their work, tracked in their `TASKS.md`. Each line names their
id.

| Id | Item | Source | State |
|---|---|---|---|
| PP-21 | **X7's button step recorded the tray shut while it was open** | `docs/rig-2026-12-19-b01dfff/`, point 5: the drive refused reads as *tray open* at 16:25:43Z, and the app's own watcher logged `disc -> open` at 16:25:46Z and the disc back at 16:26:09Z, yet `press-eject-button` recorded *"not measured: nobody pressed the button within 120 s (the tray stayed shut)"*. It probes the tray only once the rip has ended and its time box is over (`platterpus@5c5deb5c:src/platterpus/uiscript/locked_eject_verbs.py:280-296`), and its *Your turn* prompt was lowered as it was shown (`WINDOWS-TO-FRONT.txt`, 16:25:19Z). **Our owner confirmed on 2026-12-21** that they pressed the button and pushed the tray back in, so the step's *"nobody pressed the button"* and *"the tray stayed shut"* are both wrong | Their 0.7.139 reads the tray from the rip's own record (R402, `platterpus@362d392db79bc045cf9557d293b2aeb03cf2a7b5:src/platterpus/uiscript/locked_eject_verbs.py:253-259`), so this run's record would now say the tray was open; nobody has pressed the button since, on 2026-12-22 or 2026-12-23. Their 0.7.141's words on 2026-12-23 claim nothing they did not see, and quote our `Lock at exit:` beside it (`docs/rig-2026-12-23-9559c6f/`, point 4). Next: reported in our round 46 lap 13; it closes when a run with a press says what the drive reported |

## The owner's decisions and actions

| Id | Item | Source | Next step |
|---|---|---|---|
| OW-8 | File upstream items 24 to 40 as two comments on upstream issue 167 | `docs/upstream/comment-items-24-to-32.md` and `comment-items-33-to-40.md`, each the whole text of one comment. Until 2026-12-24 this row asked for one comment, which came to 86,000 characters where GitHub takes 65,536, so it could not have been posted. **UP-1 folded in here, 2026-11-25; UP-3 and UP-4 drafted as items 34 and 35, 2026-11-26; UP-5 to UP-7 as items 36 to 38, 2026-12-02, each run on a build of `648b1dd`; item 39, a cover's URL leaked at exit, which our `f0bcf346` fixed, 2026-12-09, run on a build of `648b1dd` with AddressSanitizer; item 40, a second Ctrl-C that kills by the signal because `signal()` is one-shot in upstream's own build, which our `cbe9be3f` fixed, 2026-12-19, run on a build of `648b1dd` with a read held.** Our `master`, which mirrors upstream, is still at `648b1dd` on 2026-12-09. | **Ready to file.** (1) Open upstream issue 167. (2) Paste the whole of the first file as a comment and post it. (3) The same with the second. (4) Tell a session it is done. `.37` was released on 2026-12-03, which our owner's answer of 2026-12-02 waited for (*"Hold until .37 ships"*). Upstream's `master` is still `648b1dd`, the commit each item was run on, read 2026-12-09 with `git ls-remote` through this session's proxy. UNPROBED: whether the maintainer has replied on the issue since, which this session's token cannot read |

## Needs a drive

No CD drive exists here. **A change to drive I/O names the row it touches, and
a green suite never stands in for one** (`CLAUDE.md`). Date a rig session by
its build. This table replaces `CLAUDE.md`'s, `KNOWN-ISSUES.md`'s and the list
in `STATUS-OPEN hardware-unverified`, which disagreed.

| Id | On a drive | State |
|---|---|---|
| HW-32 | **What `.40` adds, on the rig: `Lock at exit:` after the tray opens under the lock** | Both of `.40`'s additions ran on 2026-12-23 (`docs/rig-2026-12-23-9559c6f/`), and all but one form of them is seen. **Track 9's pregap is decided in all 197 of its logs**, at 95 frames, 161 of them from 207 reads each one bit from passing (point 1), so that half is done. `Lock at exit:` printed `held` and `not read` as it should (point 2). `NOT held` did not occur: nobody pressed the drive's button | Next: X7's button press in round 47's Full acceptance run, which should print `NOT held` (PP-21) |

