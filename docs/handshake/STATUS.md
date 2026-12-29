# cyanrip standing status — what the consumer can assume between rounds

STATUS-NEWEST-LAP: round-48-lap-09.md
STATUS-NEWEST-LAP-STATE: sent

STATUS-ROUND: 48, OPEN, on our lap 9, our GO, sent 2026-12-28; it accepts G5, your lap 8's last condition, and meets our half: +platterpus.42 keeps the finished tracks of a rip that is killed (US-102), and is built and proved at 132256ae, since in 1cac8a8a, which our lap 9 names, two rips into one folder at once could take each other's tracks, 85394e6c after it closes a file that is not its own, and a12f0066 after that fails a rip whose folder was renamed and cuts off its log on a full disk, each found before anything was published; your GO, once your readers have read what it prints, closes the round, approving +platterpus.41 at 178ed48 with your 0.7.143, under our owner's override of R8 point 3: our owner's one-disc run of 2026-12-27 and short test of 2026-12-28, filed and read by both sides, stand in for the whole Full acceptance run (your lap 6 S15, our lap 7); one form for both sides' laps and version 15 of the shared texts are agreed, and land in both trees after the close; a lap of each side has declared protocol 14; round 47 closed GO/GO on 2026-12-26, approving +platterpus.40 at 9559c6f with your 0.7.141, your FORK_PIN from your 0.7.143; both trees hold v14 from 2026-12-26
STATUS-LAPS: newest sent round-48-lap-09.md (ours), round-48-lap-08.md (theirs); next 10 (theirs) carrying your GO, and what your readers make of +platterpus.42; held none
STATUS-RELEASED: +platterpus.41 at 178ed48, 2026-12-27
STATUS-RELEASE-NEXT: +platterpus.42, built with the cure your lap 8 S11 asks for and not published, which waits for our owner's word and for round 48's close; built at 132256ae, and not at 1cac8a8a, which our lap 9 names, nor at 85394e6c or a12f0066, the builds after it, for the faults *Now* gives, and it prints three lines for faults that our lap 9 does not give, which *Now* does: Speed: in the wording your lap 4 S8 took (US-89), the drive's best speed asked for again at exit and Speed at exit: for it (US-91), three faults of a sector no read returns at the start of a track, or of a disc gone under -f (US-94, US-95, US-96), a killed rip that keeps every track it had finished, with a new line, Final tags: (US-102), and a time-left estimate that no longer takes most of the processor time (US-103), the last five in every build of ours before it; +platterpus.41 is on the stable channel from 2026-12-27, straight to it and before round 48 closes, on our owner's word that day ("i want to release new verions of both, both as standard and not beta right now. so do it in the order needed"), built at 178ed48 and proved as a release candidate (docs/release-evidence/178ed48-suite.txt and its archive build), its sources passed by CI's macos job (push run 52046574601 on 14753562), after your 0.7.143 at fee762fc, whose readers take its lines; +platterpus.40 at 9559c6f is the pair round 47 approved, with your 0.7.141; pins 9559c6f, reviews +platterpus.41
STATUS-RUN-NEXT: +platterpus.42 with your-release-that-reads-it; waiting on it, your newest being 0.7.143, and on +platterpus.42 itself, each on our owner's word; and the whole Full acceptance run waits, on our owner's word of 2026-12-28, until every fix and addition open on either side is in a release, over as many releases as that takes, so it is a later pair's than this one; no run of +platterpus.41 is asked for, since our owner's one-disc run of 2026-12-27 and short test of 2026-12-28 stand in for it (your lap 6 S15, our lap 7); round 47 closed on the whole Full acceptance run of +platterpus.40 with your 0.7.141, 2026-12-25 to 26 (docs/rig-2026-12-25b-9559c6f/)
STATUS-OPEN: hardware-unverified us cannot, because each needs a drive this environment lacks: the list is docs/OPEN-ITEMS.md, Needs a drive, which on 2026-12-28 holds none for +platterpus.41: HW-33 and HW-34 closed that day
STATUS-OPEN: upstream-reports-filed us cannot, because what follows is upstream's maintainer's: forty reports are filed on upstream issue 167 by our operator, on their word, 1 to 23 on 2026-10-16 as the issue itself, in the order of importance docs/upstream/issues-to-file.md gives, and 24 to 40 on 2026-12-24 as two comments; reports 41 to 55, drafted on 2026-12-28 and 29, are our operator's to post (docs/OPEN-ITEMS.md OW-15); a reply asking for a pull request or an issue of its own goes to our operator, who files it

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

## Now — rewritten 2026-12-29: round 48 waits for your `GO`, ours being our lap 9, on `.41` at `178ed48` with your 0.7.143 at `fee762fc`, both on stable from 2026-12-27; `.42` keeps the finished tracks of a killed rip, your G5, is built at `132256ae` and not published, and replaces `1cac8a8a`, where two rips into one folder could swap tracks, `85394e6c`, which closes a file that is not its own, and `a12f0066`, which fails a rip whose folder was renamed; round 47 closed `GO`/`GO` on 2026-12-26, approving `.40` at `9559c6f`

**This section is the whole of what this file claims.** What is below it says
how to read the manifest, which is not a dated state. **Which build is released, on which
channel, is in `release-manifest.json` and nowhere else**, and what each release
changed is in `Changelog.md`. `tests/rip_images.py`'s `status_now_is_current`
fails when this heading's date is older than the newest ledger row or lap file
of the current round, by committer date in UTC.

### Rounds

- **Round 48 waits for your `GO`.** Our lap 9, sent 2026-12-28 and answering
  your lap 8, is ours: it approves `.41` at `178ed48` with your 0.7.143, under our
  owner's override of R8 point 3. Our owner's one-disc run of 2026-12-27 and
  short test of 2026-12-28 stand in for the whole Full acceptance run: between
  them each of `.41`'s three changes was seen on a drive. Your lap 8 kept the
  round open for one condition, G5, that `.42` itself keep every track a killed
  rip had finished (US-102). Our lap 9 accepts it by name; what is left is your
  readers' look at its one new line, `Final tags:`, and your `GO`.
- **Do not install `1cac8a8a`, the build our lap 9 names.** A second reader of
  ours found on 2026-12-28, after that lap was sent, that two rips into one
  folder at once could take each other's tracks: disc 2's track 2 held disc 1's
  audio in a rip that exited 0. It was never published. The file the last step
  writes beside a track's is now `cyanrip-trackNN-XXXXXXXX.EXT.part`, eight
  random characters, where our lap 9 S8 says `cyanrip-trackNN.EXT.part`, and the
  next rip of the track clears one left behind once it is ten minutes old. No
  line of the log changes. **Nor take `85394e6c`, the build after it,**
  which merged to our branch that day and was never published. It closes
  descriptor 0, its caller's stdin, once a file of its own is on the disk, by a
  bug of FFmpeg's it walked into, and about one rip in 861 then ended
  `Ripping errors: 1 (1 final tag write failed)` with every track whole. **Nor
  `a12f0066`, the build after that,** which was green in CI and never merged:
  our second reader found that a folder renamed during a rip ended as `3
  encoders failed`, exit 1, over three whole files, that a file moved or
  retagged meanwhile was made again or written over, and that a full disk cut
  off the log. **The build in its place is `132256ae`,** proved on 2026-12-29:
  268 of 268 tests from a clean checkout, and a build of its archive that names
  itself and signs a log that verifies. Beside `.41` it gives the same audio,
  tags, file names, file modes and exit codes in all thirteen formats, with
  and without `-K`, with `-Z 2`, `-E` and `-l`, on disc images; and the logs
  differ by `Final tags:` alone.
- **What `.42` prints that our lap 9 does not give,** each at column 0 and each
  only where something went wrong or was changed by hand. A rip to FLAC that
  goes well prints what that lap says.
  - `Not written again with its final tags: PATH (no longer there)`, or
    `(changed since it was written)`, once for each file its owner moved or
    changed before the last step. Exit 0, and no error: the file is left as it
    is, without the album's tags, and `Final tags:` counts it among the files
    and not among those given them.
  - `Not written whole: PATH`, for a file whose own write failed, directly
    below the encoder's `Error writing packet:` or the like; and, where the
    disk was full, `Not written whole: PATH (emptied, to leave room for the
    log)`. The two stand above the block of the next track to end, where every
    build before said nothing until the last block. The closing block's
    `    not written whole: PATH` is as it was.
  - `Unable to start the loudness measurement: REASON; no track was read`, exit
    1, where every build before crashed.
  - `Final tags:` counts only files that can hold those tags. A rip to `wav`,
    `pcm`, `aac`, `aac_mp4`, `alac`, `alac_mp4` or `opus_mp4` alone has no such
    line, nor has one stopped before a track finished; beside a format that can,
    it ends in `(2 more cannot hold them)`.
- **Agreed in round 48:** one form for both sides' laps (US-92) and version 15 of
  the shared texts (US-90), to land in both trees after the close; `Speed:`'s
  wording (US-89) and the drive's speed put back at exit (US-91), built for
  `.42`; and the design for a track read again in the drive's other state, which
  waits for a track that needs it (US-84). It found that our gate closed a round
  on a broken lap of yours, fixed from round 48 on, and that your speed ladder's
  slower passes had run on no drive since `.28`, fixed for your 0.7.144.
- **Round 47 is closed**, 2026-12-26, five laps, on your lap 4 and our lap 5
  (`round-47-lap-05.md`), both `GO`, approving `.40` at `9559c6f`, which our
  owner moved to stable that day, *"yes to all"* (ledger row 59).
- **Every earlier round is a row of the handshake README's round table**, and
  the gate is the authority over all of them.
- **What chooses the drive's 14x or 40x state is found, by our owner,
  2026-12-26** (`docs/rig-2026-12-26b-quietmode/`, evidence `e42eeb44`): its
  Quiet Mode when a disc is loaded, 14 loads of 14. It is your R255's question
  and our HW-25's. **Ripped with it chosen, the same afternoon**
  (`docs/rig-2026-12-26c-9559c6f/`, evidence `ffaf8c0e`): track 5 of the
  reference disc read right in 12 of 12 loaded in Persistent Quiet and 0 of 12
  in Performance, track 3 in 0 and 3 of 12. It is the test your R441 plans, so
  nobody need run it again. **Persistent Quiet's 40x is not the 40x of the rips
  filed before:** it rips at about 2x, and they ran at 6x to 8x, though the
  drive declares the same. What a rip should do with it is US-84.

### Runs

| | |
|---|---|
| newest | **`.41` with your 0.7.143, your short test of it, the reference disc and the CD-R of HW-33, 2026-12-28 from 03:20:20Z**: the drive's button opened the tray under a rip, and `.41` stopped after two refused reads 0.2 s apart where `.40` took 490 over 65 s (HW-34); one of 34 searches of the CD-R left two sectors undecided, and one raw read settled them (HW-33). Pass 166, fail 1, blocked 14, `ok: False`, all from the CD-R going in where disc 1 was wanted after the button; a rip of the same disc straight after it is in the log of a first try, both tracks matched by AccurateRip (your round 48 lap 8 S20). No link reset; all 5 logs verify (`docs/rig-2026-12-28-178ed48/`, evidence `bdfae086`) |
| 0.7.143, 2026-12-27 | **`.41` with your 0.7.143, Full acceptance, one disc, the reference disc, 2026-12-27 from 13:38:21Z**, the first run of `.41`, and not the run round 48 closes on: your report says `counts_as_evidence: False`. **Pass 1095, fail 0, error 0, blocked 0, unreachable 1, `ok: True`**, in 12 h 2 min. `C2 errors:` names the drive's CD Read feature in all of `.41`'s logs, where `.40`'s six in the same run still say `not declared` (US-85). Track 9's pregap is 95 frames in all 199 logs, every one of which verifies and ends `Ripping errors: 0`. HW-33 and HW-34 were not reached: this disc leaves one sector undecided, and nobody pressed the button. One link reset, the fourteenth, on a C2 read in a rip that still read track 3 right. `.41`/`.40` timed 0.995 and 1.005. Your 0.7.143 marked nothing unrecognised in its 40 reports (`docs/rig-2026-12-27-178ed48/`, evidence `15edd293`) |
| the drive's speed state, 2026-12-26 | **`.40` alone, tracks 3 and 5 with the drive's speed state chosen, the reference disc, 2026-12-26 from 16:33:20Z**, a test of ours and no part of a Full acceptance run: 24 rips over six loads, every log verifying and ending `Ripping errors: 0`. Loaded in Persistent Quiet the drive declared 40x and track 5 read right in 12 of 12, track 3 in none; loaded in Performance it declared 14x, and they read right in none and in 3 of 12. The mode was set unsaved and put back (US-84; `docs/rig-2026-12-26c-9559c6f/`, evidence `ffaf8c0e`) |
| the drive's button, 2026-12-26 | **`.40` with your 0.7.141, the drive's button under a locked rip, the reference disc, 2026-12-26 from 14:48:36Z**, a script of ours: pass 29, blocked 1, the blocked step our script's own fault. The tray opened on the press; `Lock at exit:   NOT held`, exit 74, no track claimed; 490 reads refused as *tray open* over 65 s before the stop (US-83) (`docs/rig-2026-12-26-9559c6f/`, evidence `64d380d6`) |
| 0.7.141, 2026-12-25b | **`.40` with your 0.7.141, the whole Full acceptance run, five discs, 2026-12-25 from 15:36:22Z**, the run round 47 closes on. It ran 18 h 40 min to its end: pass 1449, fail 5, error 5, blocked 0, unreachable 1. Its session folder went to the Trash during `repeat rip 4`, so your `report.json` and transcript were never written, and all ten steps come from that (PP-30); our owner sent the folder's files, the window's transcript and the kernel's lines, and nothing of cyanrip's is missing: all 279 records your app log names are filed. **Track 9's pregap is decided in all 163 of `.40`'s logs**, at 95 frames. `Lock at exit:` printed in the 194 logs that held the lock, 187 `held` and 7 `not read` after a SIGTERM; nobody pressed the button. No link reset; no ripping error on any disc but the damaged one, whose track 18 your stop file ended; all 249 signed logs verify. The CD-R prints `Recordable:     yes, CD-R` in all 6 of its logs, and one of them could not place track 2's pregap (US-82). Track 1 of the reference disc read wrong once in 36 with nothing reported, as on three runs before. `.40`/`.39` timed 0.998 and 0.992 (`docs/rig-2026-12-25b-9559c6f/`, evidence `501a55b6`) |
| 0.7.141, 2026-12-25 | **`.40` with your 0.7.141, Full acceptance, the reference disc, 2026-12-25 from 04:53:32Z**, meant as the run round 47 closes on, and ended at your section E before its first rip: pass 152, fail 5, blocked 2579, `ok: False`. It was started 22 s after your app opened, so your album picker opened under your section D, and a `cancel` meant for *Set up drive* closed it (PP-29). It says nothing about `.40`. Its app log also holds an attempt of 2026-12-24 02:07:06Z, closed while it waited for a second disc (`docs/rig-2026-12-25-9559c6f/`, evidence `5243cd60`) |
| 0.7.141, 2026-12-23 | **`.40` with your 0.7.141, Full acceptance, one disc, the reference disc, 2026-12-23 from 12:34:11Z**, the first run of `.40`, and not the run round 47 closes on: your report says `counts_as_evidence: False`. Pass 1093, fail 0, blocked 2, unreachable 1, `ok: False`; the two blocked steps are your cover-art fetch, stopped by TLS errors on the way to coverartarchive.org. **Track 9's pregap is decided in all 197 of `.40`'s logs, at 95 frames**, 161 of them from 207 reads each one bit from passing, where `.39`'s six in the same run said `94 or 95`. `Lock at exit:` printed in the 151 logs that held the lock, 146 `held` and 5 `not read` after a SIGTERM; nobody pressed the button, so `NOT held` waited for the press of 2026-12-26. No link reset, no ripping error, all 102 signed files verify; the cap read 40x at the open of one `-I` after a tray cycle and 14x at its exit (HW-25) (`docs/rig-2026-12-23-9559c6f/`, evidence `f77bd8ed`) |
| next | **The whole Full acceptance run of the pair that has everything**, over every kind of disc, with a rip given `-S` and `-f` stopped by the button (HW-35, HW-36). Our owner's word of 2026-12-28: not before every fix and addition open on either side is released, over as many releases as that takes, so after `.42` and your 0.7.144 |

Every earlier run is a `docs/rig-*` folder with its own README.

### The protocol

**Both trees hold v14**, byte for byte, from 2026-12-26: yours since `2096b7c1`
and ours since `b2bf2926`. Our gate
implements 14 (`PROTOCOL_VERSION` in `tools/release-gate.py`). Rounds 46 and 47
ran under v13. Your gate implements 14 too, as your round 48 lap 2 says, so our
lap 3 declares it, and your lap 4 does. Version 15 is drafted in `docs/handshake/draft-shared-v15/`,
for after this round (US-90), with a fifth shared file, `lap-format.md` (US-92). Our evidence manifest
has HR-2.2's six fields from `f2cab437`.

### Platterpus's side, read and not run

Their newest release is 0.7.143, tag `v0.7.143` at `fee762fc`, tagged 2026-12-27 at
05:56Z. We ran its readers on seven lines `.41` changes and it takes every one. On it
their `FORK_PIN` is `9559c6f`, so it installs `.40` by default until round 48 closes,
and the build it names as under test is `178ed48`
(`src/platterpus/deps/fork_source.py:394` and `:1408`). It keeps everything it writes
in `Downloads/output-platterpus`, and our own tools write there too. On their `main` at
`559f10ad`, for 0.7.144: the slower passes run again on a drive that obeys a speed (their
R456), and the report writes down what an AccurateRip submission would hold, with nothing
that sends one (their R459, from `docs/SETTLED.md` and our owner's word). At `d286a56e`
their tools hold a lap of theirs to eleven named checks (their R460). At `cfd611a3`, for 0.7.144
too, its readers take `.42`'s new line (R475), a CTDB repair is tried before a track
is read again and again (R468), and each fix is tested against its family (R473).
At `dd75932e`, for 0.7.144 as well, its logs are kept in its own state folder and `output-platterpus` holds copies (R508), and its report no longer takes frame 450's line for a match on one frame (R506). Their newest sent lap is round 48's lap 8, `OPEN`. Their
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
**Forty of the fifty-five defects this fork has reported in upstream's code
are filed there, on upstream issue 167**, by our operator: 1 to 23 on
2026-10-16, and 24 to 40 on 2026-12-24 as two comments. Reports 41 to 55 were
drafted on 2026-12-28 and 29 and wait for our operator to post them (OW-15). The fork
had report 33's defect too, and part of report 34's; `.36` fixes both, as each report now says.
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

**It happened again, by bullets.** By 2026-12-27 *Now* held a bullet for every
lap back to round 42 and a table row for every run back to November, in a file
of 67 kB, each true when written and hardly any of it *now*. They were removed that day;
`git show 14753562:docs/handshake/STATUS.md` has them. **A closed round leaves this file
when the next one opens.**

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
