# cyanrip standing status — what the consumer can assume between rounds

STATUS-NEWEST-LAP: round-48-lap-01.md
STATUS-NEWEST-LAP-STATE: held

STATUS-ROUND: 48, OPEN, on our lap 1, published and held for our owner's word because it asks them to override R8 point 3; it reviews +platterpus.41, built at 178ed48, and closes on our owner's Full acceptance run of +platterpus.41 with your release that reads it (lap 1 S37); it declares protocol 13 and says our gate implements 14; round 47 closed GO/GO on 2026-12-26, approving +platterpus.40 at 9559c6f with your 0.7.141, your FORK_PIN from your 0.7.143; both trees hold v14 from 2026-12-26
STATUS-LAPS: newest sent none (ours), none (theirs); next 1 (ours) carrying round 48's opening, sent once our owner releases it, then 2 (theirs); held 1 carrying +platterpus.41's wordings in full, a design to read a track again in the drive's other state, and every open item of both sides, published and not yet released for reading
STATUS-RELEASED: +platterpus.40 at 9559c6f, 2026-12-23
STATUS-RELEASE-NEXT: +platterpus.41, built at 178ed48 and proved as a release candidate (docs/release-evidence/178ed48-suite.txt and its archive build), not published: it goes on beta at that commit the day your release that reads it is out, which goes first on our round 48 lap 1's text (its S9), and once CI's macos job passes on its sources or our owner says without it; +platterpus.40 is on the beta channel from 2026-12-23 and on stable from 2026-12-26, moved on our owner's word, built at 9559c6f and proved as a release candidate (docs/release-evidence/9559c6f-suite.txt and its archive build), published after your 0.7.141 at 12fe1075, which reads what it adds, and without CI's macos job on our owner's word of 2026-12-23, GitHub having given that job no runner on its sources in two tries (push run 51254349173), and approved by round 47 on 2026-12-26; +platterpus.39, the pin round 46 approved, was on stable from 2026-12-23; pins 9559c6f, reviews +platterpus.41
STATUS-RUN-NEXT: +platterpus.41 with your-release-that-reads-it; waiting on it, your newest being 0.7.142, which does not read it, on round 48, whose lap 1 we hold for our owner's word, and then on +platterpus.41 on beta; the run round 47 closed on is of +platterpus.40 with your 0.7.141: our owner's whole Full acceptance run of that released pair ran to its end, 2026-12-25 15:36Z to 2026-12-26 10:16Z over five discs, is filed (docs/rig-2026-12-25b-9559c6f/), and met G3 on both sides' reading, with no defect in +platterpus.40, all ten steps that did not pass from the run's folder going to the Trash mid-run, and Lock at exit: and each whole-disc rip's Pregap re-read: read on the rig; our owner pressed the drive's button under the lock on 2026-12-26 (docs/rig-2026-12-26-9559c6f/), the tray opened, and the log says Lock at exit: NOT held, the last form of that line to be seen on the drive; the first try of 2026-12-25 (docs/rig-2026-12-25-9559c6f/) ended before its first rip and says nothing about either release; round 46 closed on our owner's Full acceptance run of +platterpus.39 with your 0.7.138 of 2026-12-19 (docs/rig-2026-12-19-b01dfff/) and your Close the console test of +platterpus.39 with your 0.7.139 of 2026-12-22 (docs/rig-2026-12-22b-console/)
STATUS-OPEN: hardware-unverified us cannot, because each needs a drive this environment lacks: the list is docs/OPEN-ITEMS.md, Needs a drive, which on 2026-12-26 holds two rows, both of +platterpus.41: HW-33, a raw re-read of more than one undecided pregap sector, and HW-34, a tray opened in the middle of a rip
STATUS-OPEN: upstream-reports-filed us cannot, because what follows is upstream's maintainer's: all forty reports are filed on upstream issue 167 by our operator, on their word, 1 to 23 on 2026-10-16 as the issue itself, in the order of importance docs/upstream/issues-to-file.md gives, and 24 to 40 on 2026-12-24 as two comments; a reply asking for a pull request or an issue of its own goes to our operator, who files it

**The block above is the proposal's D6, and it is checked, not trusted**
(`sc_status_block_is_current()`): the round and its state against the release
gate's own loader; the newest laps of each side, the next lap and our held lap
against the same loader; the next release against `release-manifest.json`, one
past its newest release, with the pin it would stand beside being one a closed
round agreed, since v8 E8 makes it the consumer's approved build and not our
stable commit, and the release it reviews being published or the next; the
run's provider build against a published release or the next one;
and every `STATUS-OPEN` against the shape D6 gives it, each id once. It is
rewritten in the same commit as any change to what it states. Platterpus keeps
the same block in their standing status, checked by their own code, so the
convention has two implementations.

**Those two lines are declarations, not wire headers.** They carry a `STATUS-`
prefix precisely so that no conforming enumerator counts this file as a lap —
the rule in the paragraph below is unchanged. They exist because on 2026-09-16
this document said round 20 lap 1 was *"published, NOT yet released"* and
*"waiting on the operator's word"* for part of a day **after** the operator had
released it at `6c86689`, and every check over this file passed, because none of
them looked at a lap. `sc_status_is_current()` now resolves the newest lap with
the release gate's own loader and its own `held` property, and compares these
two cells against it.

**Not a round, not a lap, and it must not be counted as one.** It carries no
`HANDSHAKE-*` wire headers for that reason, and `tests/handshake_wire.py` never
sees it because it is not named `round-NN-lap-LL.md`.

The convention is Platterpus's, adopted verbatim: they sent us one on 2026-08-21
for v0.6.21, explicitly outside the round mechanism, and it was the right shape.
Rounds are the *formal* channel and they cost something — S-13 fixes a round's
close conditions at lap 1, and an open round holds the consumer's approved build
(from v8 it no longer blocks a release). Between
rounds each side still needs somewhere to say where it is.

**Rewritten in place, never appended to.** A stale standing status is worse than
none. That is the opposite rule from the handshake correspondence, which is
append-only and must never be amalgamated — the difference is that a lap is a
record of what was said at a moment and this is a claim about *now*.

---

## Now — rewritten 2026-12-26: round 48 open on our lap 1, published and held for our owner's word, reviewing `.41`, built at `178ed48` and not published; round 47 closed `GO`/`GO` the same day on your lap 4 and our lap 5, approving `.40` at `9559c6f`, on stable; `.39` at `b01dfff` was the pin round 46 approved

**This section is the whole of what this file claims.** Everything below it is
either guidance on reading the manifest or the rig procedure the suite
checks, and neither is a dated state. **Which build is released, on which
channel, is in `release-manifest.json` and nowhere else**, and what each release
changed is in `Changelog.md`. `tests/rip_images.py`'s `status_now_is_current`
fails when this heading's date is older than the newest ledger row or lap file
of the current round, by committer date in UTC.

### Rounds

- **Round 44 opened on our lap 1, sent on our owner's word of 2026-12-02**
  (`docs/handshake/round-44-lap-01.md`). On our owner's word of 2026-12-01
  and 2 it settles every open row of both lists and leaves none for round 45:
  it approves `.36` on the run of 2026-12-01, we build `.37` with every row it
  agrees, and it closes on our owner's Full acceptance run of `.37` with Platterpus's
  release that reads it, under our owner's override of R8 point 3, recorded in
  the lap. Our gate implements protocol 11 from this lap.
- **No release of either side until round 44 could close** (our owner, 2026-12-02,
  after lap 1 was sent): *"No releases happen for either repo until the lap is
  easy to close, and does close, on all open times. Fork then Releases. then
  sends a lap to platterlus with info, platterpus then releases new version And
  round closes"*. So: every open row of round 44 settled in laps; then we
  release `.37` and our lap says what it carries; then Platterpus releases the
  version that reads it; then **our owner's Full acceptance run of that released pair
  closes the round** (our owner, asked again the same day: *"After both
  releases"*). **Corrected 2026-12-02:** this section first said the run was of
  the unreleased candidates, our owner's first answer to us, while Platterpus
  recorded *"After our release"* (`platterpus@0fc42528`); asked which both
  records should say, our owner chose after both releases. **`.37` may change
  wordings Platterpus reads** ahead of the Platterpus release that reads them,
  overriding for this round the rule that a removed string ships only after a
  release of theirs accepts both. `.36` stays on beta. Lap 1's S4, G3 and G4
  said the other order; our lap 3 amends them on this word.
- **Platterpus's lap 2 is filed**, released by their operator, byte for byte
  from their `main` at `f109c32f` (`inbound/round-44-lap-02.md`, 20,185 bytes,
  sha256 `4f18c34d…`). It meets G1 for `.36`, holds their `FORK_PIN` at
  `1280aa4` until the close, accepts S20 to S30, asks for an opt-in tray lock
  (S28), and its S2's rehearsal order is superseded by our owner's order above.
- **Our lap 3 is sent**, on our owner's word *"When done and ready release
  lap 3"* (2026-12-02). It gives every `.37` wording in full (S12 to S36),
  carries our owner's order and the override in one header field, accepts the
  tray lock as `--lock-tray`, corrects two of their lap 2's claims about the
  drive's cap, sends v12's text as `docs/handshake/draft-shared-v12/`, and
  drafts upstream reports 36 to 38. Next is their lap 4.
- **Platterpus's lap 4 is filed**, released by their operator, byte for byte
  from their `main` at `8ea22376` (`inbound/round-44-lap-04.md`, 12,815 bytes,
  sha256 `0b7ecea4…`). It accepts all of our lap 3: S12 to S18 as built or to
  be built, every wording of S19 to S35, and v12's `PROTOCOL.md` by its hash,
  which is our draft's. It asks nothing. Its S1 on our lap 3 (31,278 bytes,
  `60d8a188…`, at `e380074`) and S13's v12 hash both check against our tree.
  **Our lap 5 must amend S16**, which it accepted in S16's shape: `.37`'s
  record carries no `cdb`, since libcdio never hands back the command it
  built, and asks for sense on Linux only (`8ed0f079`). Next is our lap 5,
  naming `.37` once it is released.
- **`.37` is on beta from 2026-12-03**, at `a815ed3`, the merge of #161, on
  our owner's word of 2026-12-02, *"when done, finish up anything else needed
  for release. then release both the new version, then the next lap"*. Ledger
  row 52 puts it on beta under round 44; stable stays `.35`. It carries every
  row our lap 3 gives. Next is our lap 5, which says what it carries, then
  Platterpus's release that reads it.
- **Our lap 5 is sent**, on our owner's word of 2026-12-02, in #163. It
  names `.37`, published at `9b99446` (#162), derives what it carries with
  `tools/contract-delta.py`, gives the forms lap 3 did not, amends S16 (no
  `cdb`; sense on Linux only), and sends `seam-commands.md`'s `.37` text by its
  hash, `5c4978dc…`. Next is their lap 6, naming their release that reads `.37`.
- **Platterpus's lap 6 is filed**, released by their operator, byte for byte
  from their `main` at `04666caa` (`inbound/round-44-lap-06.md`, 16,015 bytes,
  sha256 `b3c432e1…`). It names their 0.7.133, tagged `v0.7.133` at
  `ca257675`, which reads every line `.37` rewords in both forms, and every
  shared document is byte-identical in both trees at `04666caa`. Its S6 is
  right: dumbass us sent lap 5 with its `HANDSHAKE-INBOUND-OBSERVED` field
  name overwritten, and both gates refuse it; lap 7 carries the field. Its S7
  asks to move three rows of `seam-commands.md` to §1. Next is our owner's
  census and Full acceptance run of `.37` with 0.7.133, then our lap 7.
- **Our owner's Full acceptance run of `.37` with 0.7.133 is filed**, 2026-12-04 from
  00:19:18Z (`docs/rig-2026-12-04-a815ed3/`, evidence `c5b374e5`): pass 672,
  fail 0, unreachable 1, so it passed. All 36 rip logs end `Ripping errors: 0`
  and verify, and both `expect-ctdb whole` steps passed, grading the files
  after your CTDB repair. The drive held 14x throughout; track 5 never read
  `C96464AB` in 136 reads, and track 3 read `59D352DD` in 15 of 56 (HW-25).
  **`--lock-tray` held in no rip:** all 132 `.37` rips run with it print
  `not held: libcdio returned "driver operation not permitted"` (HW-26).
  Next: the census, your Read-speed cap tests and `drivespeed.txt`, which G4 also
  names, then our lap 7.
- **Our owner's Disc census is filed**, six discs, 2026-12-04 from 19:53:37Z
  (`docs/rig-2026-12-04b-census/`, evidence `af171c0a`), every one a `.37`
  `-I` read through 0.7.133. A burned CD-R prints `Recordable: yes, CD-R`;
  a second disc our owner believes is a burned CD prints `no, CD-ROM`, while the
  drive's performance descriptor runs to 80 minutes as the CD-R's does
  (HW-5). No disc carries CD-TEXT, an MCN, pre-emphasis, a span before
  track 1, a data track or a non-ISO ISRC, so HW-4, HW-7, HW-11, HW-15,
  HW-19, HW-21 and HW-23 close as not testable here. The drive drew 40x on
  five discs and 14x on one, read between two at 40x (HW-12).
- **Our lap 7 is sent**, on our owner's word of 2026-12-04, *"when done, and no
  questions, and ready, release lap 7"*, after they chose to release it
  `OPEN` that day. It reads the Full acceptance run and the census, lands v12's
  `PROTOCOL.md` and the `seam-commands.md` your lap 6 S7 asks for, and is
  `OPEN`: G4 waits on your Read-speed cap tests, the damaged disc's and
  `drivespeed.txt`, and G5 on our owner's word for HW-26, whose fix, opening
  the drive for writing under `--lock-tray`, needs a build after `.37`. Next
  is your lap 8.
- **Platterpus's lap 8 is filed**, released by their operator, byte for byte
  from their `main` at `c051cb1b` (`inbound/round-44-lap-08.md`, 22,020 bytes,
  sha256 `af6f8e36…`). It files our lap 7 and lands v12's `PROTOCOL.md` and
  its `seam-commands.md` in the same commit (`platterpus@e3403068`), fills
  their cells, which we land byte for byte (`10fad76d…`), and confirms the
  Full acceptance run's reading and the lock finding from their own copies. It relays
  our owner's words of 2026-12-05: HW-26 is carried to round 45, which meets
  G5 for it, and the three drive runs run now. It is `OPEN` on G4, and asks
  six things for round 45 (US-57), one a fair correction: our lap 7 cited
  evidence-branch files by 8-character commits. Next is our lap 9, after
  the three runs are filed.
- **The Read-speed cap test is filed**, 2026-12-05 from 15:36:38Z
  (`docs/rig-2026-12-05-drivecap/`, evidence `631ede1b`): 14x through every
  step, the first C2 pointers read on this drive, the lock refused again, and
  the console-close log signed about 2 s after the close, which closes PP-13.
  Two runs are left, the damaged disc's and `drivespeed.txt`, with our owner's
  suspend, reboot and power-off probes.
- **The restart censuses are filed**, 2026-12-05 from 16:10:14Z
  (`docs/rig-2026-12-05b-census-restarts/`, evidence `414197f1`): the cap
  stayed at 14x after a suspend, a reboot and a power-off, with the
  reference disc in the drive, so a reset alone does not restore 40x here.
  Two runs are left, the damaged disc's and `drivespeed.txt`.
- **Our lap 9 is sent**, `GO`, on our owner's word of 2026-12-05, *"Release
  when ready (Recommended)"*. It reads the Read-speed cap test and the restart
  censuses, records our owner's word carrying Read-speed cap on the damaged disc
  and `drivespeed.txt` to round 45's Full acceptance run, *"Carry both to round 45
  (Recommended)"*, closes HW-20, answers your S19 and S22, and previews round
  45's releases on both sides. Round 44 closes on your lap 10's `GO`.
- **Round 44 is closed**, `GO`/`GO`, on our lap 9 and Platterpus's lap 10,
  released 2026-12-07 and filed byte for byte from their `main` at
  `36bd8659`, approving `.37` at `a815ed3`. Their lap 10 relays our owner's
  words of 2026-12-07, *"Yes, GO and close now (Recommended)"* and *"Yes,
  move stable to .37 (Recommended)"*, and `.37` is on stable from that day.
  It also files the owner's `drivespeedthencap.txt` run of 2026-12-05, whose
  kernel lines hold two SATA link resets during `--read-c2` reads (HW-24).
  Round 45 opens with our lap 1.
- **Round 45 opened with our lap 1**, sent 2026-12-07 on our owner's word,
  *"Release when ready (Recommended)"*, under their override of R8 point 3,
  *"Yes, close on .38 (Recommended)"*. It builds `.38` (a tray lock that
  holds, the ATIP and your S17's measurements in the record, a time on each
  failed and C2 read) and asks your release after 0.7.133 to read it, with
  the Full acceptance run's nine remaining additions. Our gate implements
  protocol 12. Your lap 2, released 2026-12-08, accepts it whole: the
  schedule, the goal, every `.38` row, all ten run additions in your 0.7.135,
  and your gate at protocol 12 (filed at `47514d05`).
- **Our lap 3 is released**, on our owner's word of 2026-12-08 (`docs/handshake/round-45-lap-03.md`):
  `.38` built at `1a05e18` and not published, the round's trial build, every
  wording it adds or changes in full, `--stop-disc-at-exit` as your S11 asks,
  the 2026-12-08 run's three findings, the v13 list, and protocol 12 declared.
  It was sent when #178 merged, at `27cc933c`.
- **Your lap 4, released 2026-12-08, reads every `.38` wording as intended**
  and accepts v13's list (filed at `9426bc06`); `seam-commands.md` with your
  cell is landed at `81f79d37`, so the four shared documents agree.
- **Our lap 5 is released** under our owner's standing word
  (`docs/handshake/round-45-lap-05.md`): v13's text in
  `docs/handshake/draft-shared-v13/` for both sides to accept by hash, our
  manifest at six fields (`f2cab437`), and three texts that read
  `HANDSHAKE-TEST-PIN` differently, our lap 3 among them, with a fix
  proposed. It was sent when #179 merged, at `18d0b4d2`.
- **Your lap 6, released 2026-12-08, accepts v13 by hash and our (A)**
  (filed at `3664d8df`): `HANDSHAKE-TEST-PIN` says `none`, the pin policy
  names `.38` as the build under test, and your manifest is at six fields,
  so G3 is met on both sides.
- **Our lap 7 is released** under our owner's standing word
  (`docs/handshake/round-45-lap-07.md`): v13 landed in our tree
  (`0d31782c`), the terms both projects use held in `docs/TERMS.md` with a
  test, 183 retired words reworded, and (A) taken. It was sent when #180
  merged, at `9d48de48`.
- **Your 0.7.134's Full acceptance run of `.37`, 2026-12-08, ended early** (`docs/rig-2026-12-08-a815ed3/`,
  evidence `4b07945f`). Your section X7 starts a rip and reads its accuracy
  with no `wait-for-rip` between
  (`platterpus@4faaa0e1:src/platterpus/rig_scripts/fullacceptance.txt:2657-2668`),
  so every later `cyanrip` step and the swap to the damaged disc were refused
  while that rip read, and Z4 aborted the run: Read-speed cap on the damaged disc,
  the census and the unknown disc did not run. It ran `drivespeed.txt`'s
  steps; the cap went 14x, 40x, 14x across three reloads of the reference
  disc (HW-12); and the kernel reset the SATA link once, on a C2 read in
  track 3 inside the run's only rip with a refused C2 read (HW-24, HW-1).
- **Your lap 8, released 2026-12-09, lands v13 in your tree**
  (`platterpus@254439e1`) and closes our lap 7 S8's gap in your terms test
  (filed at `ff8970c4`). It is `OPEN`: G2 and G3 met on both sides, G1
  waiting on `.38` published after your 0.7.135, and G4 and G5 on the Full
  acceptance run of that pair.
- **Our lap 9 is released**, on our owner's word of 2026-12-09
  (`docs/handshake/round-45-lap-09.md`, in #181); it was held since it proposes round
  46's scope and names the rebuilt `.38`, at `6366c078`, with your status's
  parts A and B landed (its S7 to S16): `.38`'s three new drive commands given rows, our gate
  implementing protocol 13, what your `main` still lacks for 0.7.135,
  sixteen of our answers your files still show as open asks, and round 46's
  proposal. It is sent when the pull request carrying it merges; your lap 10
  is next.
- **Your lap 10, released 2026-12-10, is filed** (`inbound/round-45-lap-10.md`,
  byte for byte from your `main` at `0dd83e67`), `OPEN`: your 0.7.135 at
  `e2d048ad` reads the rebuilt `.38`, which went to beta the same day at
  `6366c07`, and your `seam-commands.md` cell landed in both trees at `a2d01a0d`.
  Our lap 11 is next, after our owner's Full acceptance run of the pair.
- **Your 0.7.135's one-disc Full acceptance run of `.38`, 2026-12-10, is filed**
  (`docs/rig-2026-12-10-6366c07/`, evidence `ff925cbe`). It is not the run the
  round closes on: your report says `counts_as_evidence: False`. Its one failure
  is your X7 again: `press-eject-button` waits for its rip whenever the lock
  holds, pressed or not, so the `wait-for-rip` your R312 put after it finds no
  rip on `.38`.
  `.38` held the tray, ran the raw P-W re-read and read the power state; the
  drive lists no temperature page. Your R347 takes X7 to your 0.7.136,
  and your lap 10 S7 every rip's log in the bundle, which kept 40 of this run's
  79 rip folders; our lap 11 adds that X7 fails pressed or not.
- **Your 0.7.135's Full acceptance run of `.38`, 2026-12-12, is filed, and ended
  early** (`docs/rig-2026-12-12-6366c07/`, evidence `747391ec`): pass 984, fail 2,
  blocked 335. Besides X7, your Z4 puts `expect-drive-free 600` straight after
  `cancel-rip`, where the verb fails at once while a rip worker exists, so
  `abort-if-failed` ended the run before the damaged disc's secure re-read, the
  census and the unknown disc. Your 5 s rescue most likely sent the damaged
  disc's reader its second SIGTERM, so HW-22 is still not measured. Two SATA
  link resets, each a refused C2 read in track 3, tied to the kernel's lines
  by `.38`'s record to the second and the sector (HW-24). `.38` itself did
  what it was built to do: the lock held, every finished rip read cleanly,
  and it reads track 3 as `.37` does. Our lap 11 carries it.
- **Your 0.7.136 is released**, tag `v0.7.136` at `99b7dae1`, 2026-12-13T14:31:46Z:
  your R354 mends Z4, R347 mends X7, and R343 places `.38` at release_seq 54.
  By your handoff of 2026-12-13 16:25 UTC, which our owner relayed, round 45
  closes on our owner's rerun of `.38` with it, and our lap 11 waits for that
  run. The ten added steps, every rip's log in the bundle and the sends of
  `--stop-disc-at-exit` and `--measure-accurate-stream` are in your 0.7.137
  (your R355), after the rerun.
- **Our owner's rerun of `.38` with your 0.7.136, 2026-12-13, is filed**
  (`docs/rig-2026-12-13-6366c07/`, evidence `8c0115a0`): pass 1020, fail 3,
  blocked 295. Your X7, Z4 and de-emphasis fixes work. It ended at N3's
  10-hour wait for the damaged disc's secure re-read, whose track 18 alone
  needs 10 to 12 h at `-Z 2 -r 5`, so the census and the unknown disc did
  not run. Z4's stop lost its footer to your rescue's second SIGTERM again,
  and N3's cap-out cancel timed one SIGTERM on the damaged disc at about
  1.3 s. One more link reset on a C2 read in track 3, tied by second and
  sector. Tracks 3 and 5 swap with the cap: at 40x track 3 never matched and
  track 5 did. Our lap 11 carries it, and wrongly calls that the first time on
  file: the runs of 2026-11-24 to 26 read track 5 right too.
- **Our lap 11, `GO` on `.38`, is released**, on our owner's word of 2026-12-14
  (`docs/handshake/round-45-lap-11.md`, in #189); it was held because a `GO`
  moves the pin. It finds
  G1 to G5 met, G5 once HW-1, HW-3, HW-8, HW-9 and HW-12 gained a step after
  round 45 and HW-8 recorded the `-P 0` reads both filings missed. It answers
  your Z5 question: cyanrip writes no footer from `atexit`, and N3's cancel
  stopped it mid-read on the damaged disc in 1.35 s, footer and record
  written, a SIGTERM the wrapper forwarded. Your rescue, whose predicate
  holds that no signal reached the reader, sent its second in both Z4s, and
  `.38`'s one-shot handlers died of it; that defect is in `.37` too, so it
  does not make the pin unsafe, and `.39` fixes it for round 46. It also
  finds your `sigterm-world` and `expect-drive-free` readings and your two
  `seam-commands.md` cells wrong against the run. It is sent when the pull
  request carrying it merges; your lap 12 is next.
- **Round 45 is closed**, `GO`/`GO`, on our lap 11 and Platterpus's lap 12,
  released 2026-12-14 and filed byte for byte from their `main` at
  `acbe1af7`, approving `.38` at `6366c07`. Their lap 12 relays their
  owner's word *"GO and close now (Recommended)"*, accepts our lap 11's
  S12, S18 and S19, each fixed in their 0.7.137, and moves the census, the
  unknown disc and Z9 to round 46's run. On our owner's word of 2026-12-14,
  *"yes, move stable to .38 when round 45 closes"*, `.38` is on stable from
  that day (ledger row 55). Round 46 opens with our lap 1.
- **Our owner's Full acceptance run of `.38` with your 0.7.137, 2026-12-14, is
  filed** (`docs/rig-2026-12-14-6366c07/`, evidence `decfeb69`). Every stop
  kept its footer, and HW-22, HW-27, HW-29 and HW-30 are measured and closed.
  It ended at your 16-hour ceiling during your securing pass after N3. It
  finds `Recordable:` wrong on a CD-R (our US-74), and six things for your
  0.7.138 (PP-19). What our tools left to be found by hand, US-75, both
  `tools/ingest-bundle.py` and `tools/read-run.py` now say, with tests.
- **Round 47 opened** 2026-12-23, on our lap 1 (`round-47-lap-01.md`). It
  gives every line `.40` adds in full: track 9's pregap decided from raw reads
  one bit from passing, `Lock at exit:`, `Pregap re-reads:` and a failed
  start's record that names the drive. It asks your 0.7.141 to read them and to
  name `9559c6f` its build under test, and orders the two releases, since each
  side's status had been waiting for the other's. Two findings of yours, your
  turn checker after a close and your R322.
  **Your lap 2** (`OPEN`, 2026-12-23) reads `.40` in your 0.7.141, accepts the
  goal with G3 amended, and finds a gap in our contract's failure list.
  **Our lap 3** (`round-47-lap-03.md`) says `.40` is on beta, closes that gap,
  accepts the amendment, and finds that round 46 closed on two `GO`s whose
  headers name two builds, which our gate now refuses and we ask yours to.
- **Round 47 is closed**, 2026-12-26, five laps, on your lap 4 and our lap 5
  (`round-47-lap-05.md`), both `GO`, approving `.40` at `9559c6f`. Our lap 5
  reads the run as you do, gives you tracks 3 and 5 ripped with the drive's
  state chosen, corrects two claims of ours, and lists every item open on
  either side, 6 of ours and 64 of yours: where it is, on whom and how it
  closes, on our owner's rule of that day, for you to answer one by one in
  round 48. Four of yours wait on something of ours that is done. On our owner's
  word of 2026-12-26, *"yes to all"*, to our question whether `.40` moves to
  stable on this close, `.40` is on stable from that day (ledger row 59).
- **What chooses the drive's 14x or 40x state is found, by our owner, 2026-12-26**
  (`docs/rig-2026-12-26b-quietmode/`, evidence `e42eeb44`): its Quiet Mode when a
  disc is loaded, 14 loads of 14. It is your R255's question and our HW-25's, and
  corrects our *"nobody can ask for a run at 40x"*. **Ripped with it chosen, the
  same afternoon** (`docs/rig-2026-12-26c-9559c6f/`, evidence `ffaf8c0e`): track 5
  of the reference disc read right in 12 of 12 loaded in Persistent Quiet and 0 of
  12 in Performance, track 3 in 0 and 3 of 12. It is the test your R441 plans, so
  nobody need run it again. **Persistent Quiet's 40x is not the 40x of the rips
  filed before:** it rips at about 2x, and they ran at 6x to 8x, though the drive
  declares the same. What a rip should do with it is US-84, for round 48.
- **Round 48 is open on our lap 1, published and held for our owner's word**
  (`round-48-lap-01.md`), because it asks them to override R8 point 3, so that
  the round reviews `.41` and closes on it. It gives each wording `.41` changes
  in full, and asks your release that reads them to go first: a pregap stretch
  of up to four undecided sectors read again raw, a rip that stops at the first
  read refused because no disc is present, and `C2 errors:` naming the drive's
  CD Read feature. Your X7 step looks for the old stop line alone. It brings the
  design for reading a track again in the drive's other state, by a second run
  of cyanrip that you ask for and never by a tray that opens mid-rip; nothing of
  it is built, and it waits on our owner's OW-13. It corrects your lap 4 S14:
  our gate had not been reading C21, C22 and C26 either.
- **Our owner pressed the drive's button under `.40`'s lock, 2026-12-26**
  (`docs/rig-2026-12-26-9559c6f/`, evidence `64d380d6`), in a ten-minute script of
  ours built from your X7. The tray opened, as on 2026-12-19, and the log says
  `Lock at exit:   NOT held`; your step read it right, so PP-21 closes, with US-79
  and HW-32. **`docs/OPEN-ITEMS.md`'s *Needs a drive* holds no row**, so
  `hardware-unverified` leaves the block above. The rip took 65 s to stop on the
  open tray (US-83, for `.41`), and your report counts 492 lines it does not
  recognize, 490 of them libcdio's from those reads.
- **Our owner's whole Full acceptance run of `.40` with your 0.7.141, 2026-12-25
  to 26, is filed** (`docs/rig-2026-12-25b-9559c6f/`, evidence `501a55b6`), and it
  is the run round 47 closes on. It ran to its end over five discs, which fill
  every disc the test asks for. **On our reading G3 is met:** track 9's pregap is
  decided in all 163 logs, `Lock at exit:` printed in all 194 logs that held the
  lock, no undamaged disc's rip has an error, and we found no defect in `.40`.
  All ten steps that did not pass come from the run's session folder going to
  the Trash between 06:16Z and 06:34Z on 2026-12-26, which cost your report and transcript and
  none of our logs (PP-30). Your lap 4, `GO`, reads it the same way.
- **Our owner's one-disc Full acceptance run of `.40` with your 0.7.141,
  2026-12-23, is filed** (`docs/rig-2026-12-23-9559c6f/`, evidence `f77bd8ed`). It
  is not the run round 47 closes on. No step failed. `.40` decided track 9's
  pregap in every log, at 95 frames, and `Lock at exit:` printed as built, with
  `NOT held` left for a press of the drive's button. Your 0.7.141 read each new
  line on real output.
- **Round 46 is closed**, 2026-12-23, thirteen laps, on your lap 12 and our lap
  13 (`round-46-lap-13.md`), both `GO`, approving `.39` at `b01dfff`. Your lap
  12, filed byte for byte from your `main` at `75edc17b`, reads your *Close the
  console* test and corrects your lap 10's two serial sentences. Our lap 13
  reads the test the same way, closes PP-22 on your R408, reports PP-21, PP-23
  and PP-24, relays our owner's word to release your 0.7.140 now, and asks, on
  their word, that your documentation be current before your next lap. On our
  owner's word of 2026-12-23, *"Yes, move .39 to stable (Recommended)"*, `.39`
  is on stable from that day (ledger row 57). Round 47 opens with our lap 1.
- **Your *Close the console mid-rip* test of `.39` with your 0.7.139 ran,
  2026-12-22, and is filed** (`docs/rig-2026-12-22b-console/`, evidence
  `ed917348`). The console was closed while the rip read track 3; your app
  sent one SIGTERM, and the log signed its footer about a second later and
  verifies. That was the part of round 46's G3 that was left.
- **Our owner's one-disc Full acceptance run of `.39` with your 0.7.139,
  2026-12-22, is filed** (`docs/rig-2026-12-22-b01dfff/`, evidence `023fff0a`).
  It is not the run round 46 closes on, and its Z9 did not run: the rip
  finished with the console open; your *Close the console* test ran on its own
  that evening (above). No step failed. Every signed file verifies as filed, your stop
  file now in `/tmp` (PP-20 closed), and three link resets came on refused C2
  reads in track 3 (HW-24).
- **Round 46 lap 11 is sent** (`round-46-lap-11.md`), answering your lap 10,
  filed. G1, G2 and G4 are met; G3 waits on your Close the console test, on
  `.39` with your 0.7.139. What we file now masks a drive's serial, as your S5
  asks; it finds your count of our files that hold it 348 too high, your X7
  words still saying the lock held where nothing shows it (PP-22), and fixes
  our lap checker (US-80).
- **Round 46 lap 9 is sent** (`round-46-lap-09.md`), answering your lap 8,
  filed with your `seam-commands.md` landed at `dc5a8a51…`. G1, G2 and G4
  are met; G3 waits on your Close the console test. It finds 26 of your lap
  8's citations on `evidence-purged`, where HR-2 6a lets none rest, answers
  your S10 as a change to the shared protocol that both owners decide,
  closes HW-26 on our owner's word, and proposes US-79's line for round 47.
- **Our owner's whole Full acceptance run of `.39` with your 0.7.138,
  2026-12-19, is filed** (`docs/rig-2026-12-19-b01dfff/`, evidence `79dcb74f`).
  It ran to its end, 14 h 34 min, N3 and its securing pass included, the first
  run of round 46's goal to do so. Z18 stopped a held read on the damaged
  disc's track 18 5.7 s after the file named it (US-76); the census's CD-R
  prints `yes, CD-R` (US-74); the raw P-W re-read decided track 9's pregap
  twice (HW-31). In X7 the tray opened under a lock cyanrip said it held, and
  your step recorded *"the tray stayed shut"* (HW-26, PP-21). Your *Close the
  console* test was not in the bundle; it ran on 2026-12-22 (above).
- **Your one-disc Full acceptance run of `.39` with 0.7.138, 2026-12-18, is
  filed** (`docs/rig-2026-12-18-b01dfff/`, evidence `6a3d85c4`). It is not the
  run round 46 closes on: your report says `counts_as_evidence: False`, it
  leaves out the damaged disc, the census and the unknown disc, and its Z9 did
  not run. No step failed; it found the ninth link reset on a refused C2 read
  in track 3, and that 0.7.138's stop-file path puts a home folder in every app
  rip's signed header (PP-20).
- **Round 46 opened with our lap 1**, sent on our owner's word of 2026-12-16,
  *"when you are fully done, release the next lap and give to them"*, and under
  their override of R8 point 3: round 46 reviews `.39`, built then at `ab41c79f`,
  and closes on our owner's Full acceptance run of `.39` with your 0.7.138, run to
  its end. It gives every new wording in full (the stop notice, `Recordable:`'s
  ATIP forms, `Read libraries:`), answers your status block's four items (the
  route accepted with our counts corrected, the link resets on our rips' C2
  reads, `--reread-time-limit` for track 18, our half of the self-checking
  bundles), finds four of yours (`RIPLOGS.txt`'s count, the rescue's *"36s"*,
  `sigterm-world`'s timing, your CD-R grade), asks for every stale row of your
  parity table by line, and proposes closing HW-8, HW-9, HW-28 and HW-31 as not
  reachable on this rig.
- **Round 42 is closed**, 2026-11-25, six laps, on our lap 5 and Platterpus's
  lap 6, both `GO`, approving `.35` at `1280aa4` with their 0.7.129. Their lap
  6, released by their operator and filed byte for byte from their `main` at
  `b628344e`, reads our G3 filing on our evidence branch (`c55c217`), finds G1
  to G4 met and no defect in `.35` that makes the pin unsafe. Their `FORK_PIN`
  moved to `1280aa4` in the commit that released it, `79ad1496`, and their
  0.7.130, tagged 2026-11-25, installs `.35` by default.
- **What round 42 found.** Each Full acceptance run's section F rip verifies 13 tracks
  from the read and track 5 by their labeled CTDB repair, as round 41's did,
  and the second run's repeat rip 4 verifies all 14 from `.35`'s own reads.
  `Disc MCN:` reads `none (libcdio returned none)` in all 56 `.35` logs. Their
  C2 probe finds C2 bits at track 5's LBA 83430 in 5 of 6 reads, which `C2
  errors:` does not measure (HW-1). Two defects are theirs, accepted for their
  next release: their app pruned the bundle a run told our owner to send
  (R42-1, their R200), and their in-app bundle carries no album folder (R42-2,
  their R197).
- **`.35` went to stable on 2026-11-25**, on our owner's word that day, *"yes
  move stable to .35"*. Ledger row 50 puts it on stable under round 42, and beta
  resolves to the same row, so beta stays on `.35`. Nothing was rebuilt.
  Stable had been `.34` since 2026-11-23.
- **Round 43's opening lap is sent**
  (`docs/handshake/round-43-lap-01.md`), released by our owner's word of
  2026-11-26, *"Do all recommended. Fold all into this round and release when
  ready"*, once our owner's drive checks of that day were read into it. It reviews `.35` with their 0.7.130,
  our owner's Full acceptance run on that pair being its run, and agrees everything `.36`
  will carry. We build `.36` during the round and publish it only after their
  release that reads its new wordings, so round 44 reviews it: our owner's
  schedule of 2026-11-25. The lap answers each of their audit's seventeen asks,
  sweeps our list from 82 rows to 72, and asks them to sweep theirs.
- **Their lap 2 accepts it all, and our lap 3 answers.** Their lap 2
  (`docs/handshake/inbound/round-43-lap-02.md`) accepts every `.36` wording,
  S4's order and S62 as given, and reads G1, G2 and G5 as met. Our lap 3
  (`docs/handshake/round-43-lap-03.md`) confirms the wordings, adds US-54 and
  US-55 for `.36`, and sends S18's version: `PROTOCOL.md` v11 and
  `seam-rules.md` v10 final by hash, and `seam-commands.md`, whose hash
  follows `.36`'s build. G3 waits on their 0.7.131, and G4 on that version
  landing in both trees.
- **`.36` is built, and their lap 4 and our lap 5 follow.** `.36` merged at
  `ed95bf2d` on 2026-11-30, with S18's version landed in our tree; it is not
  published. Their 0.7.131, published that day, meets G3. Their lap 4
  (`docs/handshake/inbound/round-43-lap-04.md`) reads G1, G2, G3 and G5 as met
  and moves round 44's run to their 0.7.132. Our lap 5
  (`docs/handshake/round-43-lap-05.md`) sends `seam-commands.md`'s hash, so G4
  waits only on their landing the three files, and our next lap is `GO` once
  they do.
- **Round 43 is closed**, 2026-11-30, seven laps, on our lap 7 and
  Platterpus's lap 6, both `GO`, approving `.35` at `1280aa4` with their
  0.7.131. Their lap 6 lands S18's version byte-identical to ours, which met
  G4, accepts lap 5's four `.36` forms for round 44, and corrects our reading
  of the damaged disc's securing pass: the `03:18:21` line was their sleep
  lock's child, not cyanrip (our README of that run is corrected). Round 44
  opens on `.36` with their 0.7.132.
- **`.36` was on beta from 2026-11-30 to 2026-12-03**, at `ed95bf2`, on our
  owner's word of 2026-11-30, *"yes publish .36 on beta"*. Ledger row 51 put it
  on beta under round 43.
- **Round 43's runs are filed and read in that lap**, before it was sent:
  our owner's two Full acceptance runs of `.35` through 0.7.130, on 2026-11-25 and 26
  (`docs/rig-2026-11-25-1280aa4/`, `docs/rig-2026-11-26-1280aa4/`, evidence
  `6451c5c` and `ebedeac`). Neither passed: in each, all eight failures are
  Platterpus's album audit failing a `.35` binary their production target built
  without our release declaration (R43-13). Nothing in either is a defect in
  `.35`.
- **Round 41 is closed**, 2026-11-18, approving `.34` at `fb28088`, and it and
  every earlier round is a row of the handshake README's round table; the gate
  is the authority over all of them.

### Runs

| | |
|---|---|
| newest | **`.40` alone, tracks 3 and 5 with the drive's speed state chosen, the reference disc, 2026-12-26 from 16:33:20Z**, a test of ours and no part of a Full acceptance run: 24 rips over six loads, every log verifying and ending `Ripping errors: 0`. Loaded in Persistent Quiet the drive declared 40x and track 5 read right in 12 of 12, track 3 in none; loaded in Performance it declared 14x, and they read right in none and in 3 of 12. The mode was set unsaved and put back (US-84; `docs/rig-2026-12-26c-9559c6f/`, evidence `ffaf8c0e`) |
| the drive's button, 2026-12-26 | **`.40` with your 0.7.141, the drive's button under a locked rip, the reference disc, 2026-12-26 from 14:48:36Z**, a script of ours: pass 29, blocked 1, the blocked step our script's own fault. The tray opened on the press; `Lock at exit:   NOT held`, exit 74, no track claimed; 490 reads refused as *tray open* over 65 s before the stop (US-83) (`docs/rig-2026-12-26-9559c6f/`, evidence `64d380d6`) |
| 0.7.141, 2026-12-25b | **`.40` with your 0.7.141, the whole Full acceptance run, five discs, 2026-12-25 from 15:36:22Z**, the run round 47 closes on. It ran 18 h 40 min to its end: pass 1449, fail 5, error 5, blocked 0, unreachable 1. Its session folder went to the Trash during `repeat rip 4`, so your `report.json` and transcript were never written, and all ten steps come from that (PP-30); our owner sent the folder's files, the window's transcript and the kernel's lines, and nothing of cyanrip's is missing: all 279 records your app log names are filed. **Track 9's pregap is decided in all 163 of `.40`'s logs**, at 95 frames. `Lock at exit:` printed in the 194 logs that held the lock, 187 `held` and 7 `not read` after a SIGTERM; nobody pressed the button. No link reset; no ripping error on any disc but the damaged one, whose track 18 your stop file ended; all 249 signed logs verify. The CD-R prints `Recordable:     yes, CD-R` in all 6 of its logs, and one of them could not place track 2's pregap (US-82). Track 1 of the reference disc read wrong once in 36 with nothing reported, as on three runs before. `.40`/`.39` timed 0.998 and 0.992 (`docs/rig-2026-12-25b-9559c6f/`, evidence `501a55b6`) |
| 0.7.141, 2026-12-25 | **`.40` with your 0.7.141, Full acceptance, the reference disc, 2026-12-25 from 04:53:32Z**, meant as the run round 47 closes on, and ended at your section E before its first rip: pass 152, fail 5, blocked 2579, `ok: False`. It was started 22 s after your app opened, so your album picker opened under your section D, and a `cancel` meant for *Set up drive* closed it (PP-29). It says nothing about `.40`. Its app log also holds an attempt of 2026-12-24 02:07:06Z, closed while it waited for a second disc (`docs/rig-2026-12-25-9559c6f/`, evidence `5243cd60`) |
| 0.7.141, 2026-12-23 | **`.40` with your 0.7.141, Full acceptance, one disc, the reference disc, 2026-12-23 from 12:34:11Z**, the first run of `.40`, and not the run round 47 closes on: your report says `counts_as_evidence: False`. Pass 1093, fail 0, blocked 2, unreachable 1, `ok: False`; the two blocked steps are your cover-art fetch, stopped by TLS errors on the way to coverartarchive.org. **Track 9's pregap is decided in all 197 of `.40`'s logs, at 95 frames**, 161 of them from 207 reads each one bit from passing, where `.39`'s six in the same run said `94 or 95`. `Lock at exit:` printed in the 151 logs that held the lock, 146 `held` and 5 `not read` after a SIGTERM; nobody pressed the button, so `NOT held` waits. No link reset, no ripping error, all 102 signed files verify; the cap read 40x at the open of one `-I` after a tray cycle and 14x at its exit (HW-25) (`docs/rig-2026-12-23-9559c6f/`, evidence `f77bd8ed`) |
| 0.7.139, 2026-12-22b | **`.39` with your 0.7.139, *Close the console mid-rip* on its own, the reference disc, 2026-12-22 from 23:10:12Z**, your Z9 (PP-13), the part of round 46's G3 left: `counts_as_evidence: False`, `ended_reason: the console was closed`; pass 44, blocked 4, `ok: False`, the four blocked steps being those after the close, which ends the run. The console was closed at 23:13:08.626Z; your app sent one SIGTERM then and no second; the log signed its footer, `Rip completed:  no (interrupted by SIGTERM, 2 of 14 tracks)`, at 23:13:09Z, and verifies; exit 143 seen at 23:13:09.876Z. Tracks 1 and 2 verify; track 3 is named partial. (`docs/rig-2026-12-22b-console/`, evidence `ed917348`) |
| 0.7.139, 2026-12-22 | **`.39` with your 0.7.139, Full acceptance, one disc, the reference disc, 2026-12-22 from 04:54:58Z**, not the run the round closes on: your report says `counts_as_evidence: False`. Pass 1095, fail 0, blocked 0, unreachable 1, `ok: True`. Z9, closing the console mid-rip, did not run: the rip finished with the console open, so G3 still waits on your *Close the console* test. All 106 signed files verify as filed, your stop file now under `/tmp` (PP-20 closed), and your serial masking leaves ours nothing to mask. Three SATA link resets, each a refused C2 read in track 3 (HW-24, the eleventh to thirteenth); the cap read 40x at one `-I` after a tray cycle and 14x everywhere else; your de-emphasis pair passes again. (`docs/rig-2026-12-22-b01dfff/`, evidence `023fff0a`) |
| 0.7.138, 2026-12-19 | **`.39` with your 0.7.138, Full acceptance, the reference disc, a census of four discs, then the damaged disc, 2026-12-19 from 13:03:18Z**, the run round 46 closes on: `counts_as_evidence: True`. It ran to its last step, Q, at 2026-12-20 03:37:17Z; pass 1219, fail 3, error 1, skipped 204, blocked 1, unreachable 1, so it did not pass, and no step that did not pass is `.39`'s: two disc swaps left a dialog no step answered, X7's accuracy step read a rip the tray's opening stopped, your de-emphasis pair is blocked a third time, and a *Quit Platterpus?* dialog came twice near the end. N3 took 2 h 48 min. Z18 stopped a held read 5.7 s after the stop file (US-76); the census's CD-R prints `yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)` (US-74); Z4 stopped with its footer, and no second SIGTERM reached a reader; the cap followed the disc at every load, 40x on the damaged disc and 14x on the reference disc but once (HW-12); the raw P-W re-read decided track 9 in 2 of 7 (HW-31); one link reset, the tenth, tied to a refused C2 read at LBA 31446 (HW-24). In X7 the drive refused three reads as *tray open* 25 s after the button was asked for, the record's lock state reads 0 at exit, and your step said the tray stayed shut (HW-26). 52 files do not verify as filed (PP-20) |
| 0.7.138, 2026-12-18 | **`.39` with your 0.7.138, Full acceptance, one disc, the reference disc, 2026-12-18 from 17:41:11Z**, not the run the round closes on: your report says `counts_as_evidence: False`. Pass 1076, fail 0, blocked 1, unreachable 1, so it did not pass; the blocked step is your de-emphasis pair, whose release list 0.7.138 cannot place `.39` in. Z9, closing the console mid-rip, did not run: the rip finished with the console open. One SATA link reset, at 2026-12-19 03:57:22Z, a refused C2 read at LBA 31271 in track 3 (HW-24), the ninth. `Read libraries:` in every `.39` log; `Recordable:` `no, CD-ROM (drive's current profile)` on this pressed disc; `--stop-track-file` on every app rip, naming no track. Its path is under the home folder, so 153 signed logs verify as delivered and not as filed once our redaction replaces it (PP-20). `.39`/`.38` timed 1.002 and 1.000 (`docs/rig-2026-12-18-b01dfff/`, evidence `6a3d85c4`) |
| 0.7.137, 2026-12-14 | **`.38` with your 0.7.137, Full acceptance, the reference disc, a census of two discs, the unknown disc, then the damaged disc, 2026-12-14 from 22:53:52Z**: ended at your `wait-for-rip 57600 overnight` (L3428) at 2026-12-16 02:19:10Z, during your securing pass after N3, so it did not pass; pass 1075, fail 2, skipped 176, blocked 37, unreachable 128. Every stop kept its footer: your rescue signalled nothing, Z4 stopped in about 2.4 s and the securing pass in about 12 s, mid-read on track 18 (HW-22 closed). N3's own pass finished, 18 of 18 tracks in 12 h 21 min, 11 accurate. First measured: accurate stream, 4 of 4 re-reads aligned; the disc stop, sent and accepted, and `standby` at the next open; ATIP, on census disc 4, a CD-R that `Recordable:` calls CD-ROM (US-74). Two SATA link resets, each a refused C2 read in track 3. The cap follows the load, not the disc (HW-12). The other fail is your L3191, an album audit an unknown disc cannot pass (`docs/rig-2026-12-14-6366c07/`) |
| 0.7.136, 2026-12-13 | **`.38` with your 0.7.136, Full acceptance rerun, the reference disc then the damaged disc, 2026-12-13 from 15:13:23Z**: ended at N3's `wait-for-rip 36000` at 2026-12-14 09:19:36Z, pass 1020, fail 3, blocked 295, unreachable 1, so it did not pass. X7, Z4 and the de-emphasis pair now pass. The fails are Z5's two on the damaged disc's stop log, which your rescue's second SIGTERM left without a footer, and N3's ceiling: track 18 alone needs 10 to 12 h at `-Z 2 -r 5`. One SATA link reset, at 20:19:39Z, a refused C2 read at LBA 49148 in track 3 (HW-24). N3's cap-out cancel stopped cyanrip in about 1.3 s mid-read on track 18, footer and record written (HW-22). The cap 40x until the first tray cycle, then 14x; tracks 3 and 5 swap with it, track 5 reading `C96464AB` (HW-12, HW-25). The bundle keeps 40 of 81 rip folders. The cache table's forty-fifth row (`docs/rig-2026-12-13-6366c07/`, evidence `8c0115a0`) |
| 0.7.135, 2026-12-12 | **`.38` with your 0.7.135, Full acceptance, the reference disc then the damaged disc, 2026-12-12 from 19:23:37Z**: ended early at 07:20:47Z on your Z4, pass 984, fail 2, blocked 335, unreachable 1, so it did not pass. One fail is X7 again (L2669); the other is `expect-drive-free 600` (L2987) right after `cancel-rip`, which fails at once while a rip worker exists, and `abort-if-failed` blocked the damaged disc's secure re-read, the census, the unknown disc and the console close. Two SATA link resets at 04:46:13Z and 04:52:17Z, each a refused C2 read in track 3 at the same second and LBA (31246, 31296) (HW-24, HW-1). The damaged disc's SIGTERM test lost its footer and record to your rescue's second SIGTERM, most likely; HW-22 not measured. `--lock-tray` held in all 6 filed logs that asked (HW-26); the cap 14x on the reference disc all run, three tray cycles included, and 40x on the damaged disc (HW-12); the A/B reads track 3 right 4 of 4 under each build, `.38`/`.37` 0.995 and 0.995. The bundle keeps 40 of 80 rip folders. The cache table's forty-fourth row (`docs/rig-2026-12-12-6366c07/`, evidence `747391ec`) |
| one disc, 2026-12-10 | **`.38` with your 0.7.135, Full acceptance, one disc, the reference disc, 2026-12-10 from 01:57:01Z**, not the run the round closes on: pass 973, fail 1, blocked 1, unreachable 1, so it did not pass. The fail is your X7's `wait-for-rip` (L2451) after `press-eject-button` (L2446) had waited 1,897.4 s for its rip, as it does whenever the lock holds; the block is `expect-deemphasis-pair`, your 0.7.135 built before `.38` was published. All 40 rip logs end `Ripping errors: 0` and all 43 signed logs verify. `--lock-tray` held in all 6 filed logs that asked, and your eject was refused (HW-26); `Pregap re-read:` left track 9 undecided after 207 raw P-W reads, as the filed reads predicted (HW-31); no temperature page (HW-28); the power state answered (HW-29); no SATA link reset (HW-24); the cap 14x but for 40x after two of three tray cycles (HW-12). `.38`/`.37` time 0.994 and 0.995. The bundle keeps 40 of the run's 79 rip folders, your cap of 40. The cache table's forty-third row (`docs/rig-2026-12-10-6366c07/`, evidence `ff925cbe`) |
| `.37` on 0.7.134 | **`.37` with your 0.7.134, Full, the reference disc, 2026-12-08 from 01:12:04Z**: ended early at 10:33:10Z, pass 858, fail 17, error 6, blocked 334, so it did not pass. Every failure follows your section X7, which starts a rip with no `wait-for-rip` after it (L2661 to L2665): later `cyanrip` steps and the swap to the damaged disc were refused while it read, and Z4 aborted the run. All 40 rip logs end `Ripping errors: 0`, verify, and say `released build`. The cap moved within a run for the first time on file: 14x, then 40x after the second of three tray cycles with the reference disc in, then 14x (HW-12). One SATA link reset, at 09:30:59Z, on a C2 read at LBA 31396 in track 3, inside the run's only rip with a refused C2 read (HW-24, HW-1). None of 135 reads of track 5 was `C96464AB`; track 3 read `59D352DD` in 18 of 34 (HW-25). `--lock-tray` held in none of the 5 filed logs that asked (HW-26). The bundle carries 56 of its 176 rips' logs. The cache table's forty-second row (`docs/rig-2026-12-08-a815ed3/`, evidence `4b07945f`) |
| the restart censuses | **`.37` with your 0.7.133, three Disc censuses after a suspend, a reboot and a power-off, the reference disc, 2026-12-05 from 16:10:14Z**: 14x at every probe, as through the Read-speed cap test before them, so 13 probes over an hour read 14x; a new boot ID after the reboot and after the power-off, and the Read-speed cap test's after the suspend; Pioneer's settings and the SATA link unchanged; every `-I` read answered, in 15 to 16 s (HW-12, HW-20, HW-24; `docs/rig-2026-12-05b-census-restarts/`, evidence `414197f1`) |
| the Read-speed cap test | **`.37` with your 0.7.133, the Read-speed cap test, the reference disc, 2026-12-05 from 15:36:38Z**: 14x at all 23 reads of the cap, through idle time, `cd-paranoia -A`, tracks 3 and 5 alone, a stopped rip and three tray cycles, on the boot that drew 40x at the census's reload; the first C2 pointers read on this drive, 42 flagged bytes on track 3 and 12 on track 5, none refused (HW-1); the lock not held in either rip that asked (HW-26); and the console-close rip's log signed about 2 s after the close (PP-13, closed). `ok: False` only for the stopped rip and the steps after the close, as designed (`docs/rig-2026-12-05-drivecap/`, evidence `631ede1b`) |
| the census | **`.37` with your 0.7.133, the Disc census, six discs, 2026-12-04 from 19:53:37Z**, one `-I` each: a burned CD-R prints `Recordable: yes, CD-R`, and a disc our owner believes burned prints `no, CD-ROM` while the drive's performance descriptor runs to 80 minutes, as on the CD-R (HW-5). None carries CD-TEXT, an MCN, pre-emphasis, a span before track 1, a data track or a non-ISO ISRC. The drive drew 40x on five and 14x on one, read between two at 40x (`docs/rig-2026-12-04b-census/`, evidence `af171c0a`) |
| round 44's Full acceptance run | **`.37` beside `.35`, with your 0.7.133, Full, the reference disc, 2026-12-04 from 00:19:18Z**, round 44's run: pass 672, fail 0, unreachable 1, so it passed. All 36 rip logs end `Ripping errors: 0`, verify, and say `released build`, and so do your 104 chase logs; your album audit reached ok all 10 times, and both `expect-ctdb whole` steps passed on the files after your CTDB repair. The drive held 14x all run (146 reads of its cap). None of 136 reads of track 5 was `C96464AB`; track 3 read `59D352DD` in 15 of 56 (HW-25). `--lock-tray` held in none of the 132 rips that asked: each prints `not held: libcdio returned "driver operation not permitted", with no sense data` (HW-26). The cache table's forty-first row (`docs/rig-2026-12-04-a815ed3/`, evidence `c5b374e5`) |
| `.36` on the reference disc | **`.36` beside `.35`, with Platterpus 0.7.132, Full, the reference disc, 2026-12-01 from 09:27:52Z**, before round 44's opening lap: pass 656, fail 2, unreachable 1, so it did not pass. Both failures are your `expect-ctdb whole` on track 5's CTDB minority entry, as in round 42's runs. All 36 rip logs end `Ripping errors: 0`, verify, and say `released build`, and your album audit reached ok all 10 times. `Drive speed:` reads `5.7x to 14.0x`, the drive's 14x state, which moves between sessions (HW-12). None of 106 reads of track 5 was `C96464AB`, and track 3 kept `59D352DD`, which AccurateRip matches, 8 times: in every filed run the two tracks follow that state (HW-25) (`docs/rig-2026-12-01-ed95bf2/`, evidence `0237474`) |
| the damaged disc on `.36` | **`.36` with Platterpus 0.7.132, Full, the damaged disc again, 2026-11-30 from 23:16:46Z**, the first run of `.36`, outside round 43's laps and before round 44's: the album pass read all 18 tracks, `Ripping errors: 2160` (all paranoia skips), 10 of 18 verified and 7 on one frame only; `Drive speed:` and the sub-code read on every track ran on a drive for the first time; your six-hour wait ran out on your securing pass, whose log now ends signed and whose record you collected after it exited (`docs/rig-2026-11-30-ed95bf2/`, evidence `6355850`) |
| the damaged disc on `.35` | **`.35` with Platterpus 0.7.130, Full, the damaged disc of 2026-10-21, 2026-11-29 from 02:13:25Z**, outside round 43's laps: the rip read all 18 tracks, `Ripping errors: 2748` (all paranoia skips), 11 of 18 verified and 7 on one frame only; your six-hour wait ran out on your securing pass, so the run did not pass (pass 159, fail 1, blocked 511), and its log and record were collected before the ripper exited (`docs/rig-2026-11-29-1280aa4/`, evidence `77ec2f8`) |
| second of round 43 | **`.35` with Platterpus 0.7.130, Full, the reference disc, a second time, 2026-11-26 from 00:58:46Z**, 17 rips: the first run's verdict step for step, pass 531, fail 8, unreachable 128, every failure your `expect-album-audit` on `-- NOT a released build` (R43-13). All 17 logs verify and end `Ripping errors: 0`. Track 3 differs: no read of 158, 112 of them your re-reads of it alone, is matched by AccurateRip v1 or v2, so your CTDB repair rewrote it in all seven whole-disc rips; `--reread-until-accuraterip` kept track 5's `C96464AB` in all 7 of its loops. Filed at `ebedeac` (`docs/rig-2026-11-26-1280aa4/`) |
| first of round 43 | **`.35` with Platterpus 0.7.130, Full, the reference disc, 2026-11-25 from 20:24:17Z**, round 43's run, 17 rips: pass 531, fail 8, unreachable 128, so it did not pass. Every failure is your `expect-album-audit` on `-- NOT a released build`: the binary on the rig was built without `-Ddeclare_released=true`, which your production target withholds (R43-13), where round 42's 42 `.35` logs say `released build`. 127 of the 128 unreachable steps are the A/B sections, skipped because your pin and build under test are both `1280aa4`, and the 128th is the offset refusal this drive cannot reach. All 17 logs verify and end `Ripping errors: 0` and `Read stalls:    none`; section F verifies 13 tracks from reads and track 3 by your labeled CTDB repair; repeat rips 2 and 3 verify all 14 from the drive's reads; `--reread-until-accuraterip` kept `C96464AB` for track 5 in 5 of 8 repeat loops; track 9's pregap is undecided in 4 of 24 `Gaps:` lists. Filed on our evidence branch at `6451c5c` (`docs/rig-2026-11-25-1280aa4/`) |
| before | **`.35` with Platterpus 0.7.129, Full, the reference disc, twice: 2026-11-23 from 23:49:48Z and 2026-11-24 from 09:38:25Z**, round 42's runs, each with 29 rips; the first pass 647, fail 2, unreachable 1, and the second pass 650, fail 1, unreachable 1, every failure your `expect-ctdb whole` on track 5's minority CTDB match. All 68 logs verify and end `Ripping errors: 0`; all 56 `.35` logs print `Disc MCN:       none (libcdio returned none)`. Each run's section F rip verifies 13 tracks from the read and track 5 by your labeled CTDB repair, as round 41's did, and the second run's repeat rip 4 verifies all 14 from the drive's reads, its securing pass keeping `C96464AB` for track 5 over three reads of `E0036697`. Filed on our evidence branch at `fa045e5` (`docs/rig-2026-11-23-1280aa4/`, from the session and rip folders, the bundle being pruned) and `c55c217` (`docs/rig-2026-11-24-1280aa4/`, from the bundle and rip folders) |
| next | None is asked of our owner |

Every earlier run is a `docs/rig-*` folder with its own README.

### The protocol

**Both trees hold v14**, byte for byte, from 2026-12-26: yours since `2096b7c1`,
which filed our round 47 lap 5, and ours since the commit after it. Our gate
implements 14 (`PROTOCOL_VERSION` in `tools/release-gate.py`). Rounds 46 and 47
ran under v13. Round 48 opens under 13 too: §22 lets a lap declare 14 only once
both sides have said, in a lap, that their gate implements it, so our lap 1 says
ours does and lap 3 can be the first to declare it (US-78). Our evidence manifest
has HR-2.2's six fields from `f2cab437`.

### Platterpus's side, read and not run

Their newest release is 0.7.142, tag `v0.7.142` at `a18a0e15`, of 2026-12-26. It
installs `.39` by default and offers `.40` for testing. On their `main` at
`73d12d05` their `FORK_PIN` is `9559c6f`, so 0.7.143, which waits on our owner's
word, installs `.40` (`src/platterpus/deps/fork_source.py:394`). Round 47 is
closed there on our lap 5, and their newest sent lap is its lap 4, `GO`; a lap 6
was withdrawn unsent, its points kept for round 48's lap 2. 0.7.143 also keeps
everything their app writes in `Downloads/output-platterpus`, which our US-86
waits for. Their
standing status is `docs/handshake/outbound/platterpusstatus.md` in their
tree. Seventeen of their earlier statuses are filed under
`docs/handshake/inbound/status-*.md`, each dated by the date it declares;
theirs are evidence and are never consolidated, and ours is a claim about now
and is rewritten.

### Open items

**Every open item is a row of `docs/OPEN-ITEMS.md`**, the one list, reviewed
before each round's opening lap. The block's `STATUS-OPEN` lines are the
summary Platterpus reads, in the shape their gate checks, and each names its
rows there. `docs/KNOWN-ISSUES.md` keeps the evidence behind our open defects.

### Upstream

Our `master` mirrors upstream at `648b1dd`, 0.9.4-rc3, merged into
`platterpus-fork` at `56da02eb` on 2026-11-03
(`docs/upstream/sync-2026-11-03-ci.md`); `git ls-remote` returned the same
commit on 2026-12-23, and `tools/upstream-delta.py` is how to check again.
**All forty defects this fork found in upstream's code are filed there, on
upstream issue 167**, by our operator: 1 to 23 on 2026-10-16, and 24 to 40 on
2026-12-24 as two comments. The fork had report 33's defect too, and part
of report 34's; `.36` fixes both, as each report now says.
Both are our operator's word: this session cannot open upstream's tracker.

## Earlier states of this file are in git history, not here

**This file held about twenty stacked "Rewritten…" sections** — from 2026-09-11
to 2026-09-22, each describing a moment as *now*: round 20 *"IS OPEN"*, round 21
*"IS OPEN"*, laps *"HELD"*, two of them annotated *"(wrong — see above)"*. Its own
rule is *"rewritten in place and never appended to"*, and for eleven days every
rewrite was a prepend. **A reader got twenty contradictory nows**, and on
2026-09-22 two of them still asserted that `.14` had not been cut after it had.

They were removed by the pre-round-24 audit, not lost: `git log -p --
docs/handshake/STATUS.md` has every version, and **the laps are the record** —
this file never was. Consolidation applies to documentation and never to
evidence.

### Round 16's hardware procedure, kept as a record, not today's test

**This is round 16's Run A, which settled that round's three clauses. It is not
the real test any more.** That is Platterpus's Full acceptance run, which
installs the build under test through their app. Run A's preflight accepts
only round 16's two builds (`tools/rig-round16.sh:103-126`) and exits 1 on any
other, so on `.16` it stops before the drive unless `ALLOW_ANY_BUILD=1`. **It
installs nothing and restores nothing**, and neither does any other tool here:
`tools/rig-check.py` only reads the installed build and names the channel it
matches, and `release-manifest.json` names one build per channel with no
rollback field. That is our answer to round 27 lap 3's question.

**Everything it creates lives under `~/cyanrip-rig`, so cleanup is one
`rm -rf`.** Operator's instruction, 2026-09-11, after a session left five
directories and a tarball loose in `$HOME`.

```sh
RIG=~/cyanrip-rig
rm -rf "$RIG/work" && mkdir -p "$RIG"
git clone -q https://github.com/rmccann-hub/cyanrip "$RIG/work" && cd "$RIG/work"
git checkout 5bbb5ae -- tools/rig-round16.sh tools/audio-checksums.py \
                       tools/round16-accept.py docs/rig-2026-08-05/cyanrip.log
OUT="$RIG/runA" DEV=/dev/sr0 OFFSET=667 CRIP="$HOME/.local/bin/cyanrip" \
    sh tools/rig-round16.sh
python3 tools/round16-accept.py --out "$RIG/runA"
```

**Three things in it are there because a previous version was broken**, each
found by running it rather than reading it: it **clones** (the block once began
at `git checkout` and produced `fatal: not a git repository` from a home
directory); it checks out **`docs/rig-2026-08-05/cyanrip.log`** (a fresh clone
lands on `master`, a clean upstream mirror with no `tools/` and no reference
log, and without it the grader exits 2 after all the drive time); and `OUT` is
named up front so no timestamp is transcribed off the screen at the end of a
long night. `sc_runa_block_is_complete` derives the required file list from the
tools' own source, so a new dependency fails the suite until the block names it.

**`CRIP` here is the host wrapper, and that is the one thing to change for a
release test.** `timeout -k` around `~/.local/bin/cyanrip` kills the **distrobox
wrapper** and leaves the containerized cyanrip running — measured on 2026-09-11
from the run's own mtimes, 23m20s between the script giving up and the log being
written, with `plain.json` recording `exit_code: 0`. Every rip completed; the
script was wrong about all five. Drive the real binary directly
(`distrobox enter ripping -- /usr/local/bin/cyanrip`) or accept that every step
will hit its ceiling.

## Releases — read the channel, never the version string

**Every `0.9.4-rcN+platterpus.N` the manifest calls stable IS stable.** The
`-rcN`, `-rc3` now, is upstream's own string, copied verbatim because we may not mint in `cyanreg/cyanrip`'s namespace;
the part that advances is `+platterpus.N`, which SemVer says MUST be ignored for
precedence. **A check that reads the shape of the version will call this a
pre-release, and it will be wrong.** Order by `release_seq`, read the `channel`
column of `release-manifest.json`.

**There is no tag.** Tag pushes are `HTTP 403` from the environment this is built
in, and `git ls-remote --tags origin` returns nothing. No release of this fork has
ever been reachable by tag. The commit SHA and the manifest row are the whole
identifier.

`beta` resolves to the newest row of *any* channel, so opting into pre-releases
can never move a user backwards.

**`+platterpus.8` (`796df32`, seq 18) is superseded and should not be installed.**
It is still in the ledger, because the ledger is append-only and a published build
is a fact, but no channel resolves to it any more.

Build command: `meson setup build -Ddeclare_released=true && ninja -C build`.

`release-manifest.json` is the only mechanism to install from, and the only
place a release is named.

**A release does not wait for a round** (`PROTOCOL.md` v8 §6b). `tools/release-gate.py
--release-gate` names every open round and permits; the suite on the release
commit from a clean checkout is what refuses one, and a round reviews the
released pair afterwards. Until v8 this paragraph said *"No release while any
round is open"*, and it outlived that rule by a release.
