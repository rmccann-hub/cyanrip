# cyanrip standing status — what the consumer can assume between rounds

STATUS-NEWEST-LAP: round-49-lap-01.md
STATUS-NEWEST-LAP-STATE: sent

STATUS-ROUND: 49, OPEN, on our lap 1, sent 2026-12-29 on our owner's word, "yes, send round 49 lap 1 when its ready", which overrides R8 point 3 for it; it reviews +platterpus.43, built from +platterpus.42 and released by nothing yet, and closes on our owner's whole Full acceptance run of +platterpus.43 with your 0.7.145, which is to read it (its goal, G1 to G3); it declares protocol 14 and says our gate implements 15; round 48 closed GO/GO on 2026-12-29, approving +platterpus.41 at 178ed48 with your 0.7.143, and your FORK_PIN from your 0.7.144; both trees hold v15 from 2026-12-29
STATUS-LAPS: newest sent round-49-lap-01.md (ours), none (theirs); next 2 (theirs) carrying your word that your gate implements 15, whether your readers take each wording of +platterpus.43, version 16 of the shared texts, each open item, and the round's goal as given or amended; held none
STATUS-RELEASED: +platterpus.42 at 132256a, 2026-12-29
STATUS-RELEASE-NEXT: +platterpus.43, every other fix of ours that needs no drive, on our branch and going out on our owner's word once it is proved and your round 49 lap 2 has taken its words, your 0.7.144 reading already the two of them that change what you match: a frame paranoia did not deliver is read once more by itself, with a new line, Filled in: (US-97), one bad sector in a silence no longer moves the music after it, which every build before can do at the default -P 3 with the next track called clean (US-113), 1 read for one raw re-read (US-98), AccurateRip 450: for every track (US-101), -c past a release's discs refused (US-106), a quotation mark and a control character left out of file names in every mode of -T (US-107), a cover the server refused said as it was (US-108), nine characters that reorder text written as their names in the log (US-109), faults at -P 1 near either end of a disc and of a full disk (US-110, US-111, US-112), two tracks with one file name refused (US-114), a stop that ends the read in hand (US-115), and three faults that every build before has of audio lost or moved at the start of a track or after a silence, and of a crash in a drive whose reads move about (US-116, US-117, US-118), each wording given whole in our round 49 lap 1, and the commit to name as your build under test to be named here once it is proved; +platterpus.42 is on the beta channel from 2026-12-29, without a whole Full acceptance run, on our owner's word that day ("publish it now"), built at 132256ae and proved as a release candidate (docs/release-evidence/132256a-suite.txt and its archive build); CI's macos job had no runner in two tries, and our owner took it without one; +platterpus.41 at 178ed48, on stable from 2026-12-27, is the pair round 48 approved, with your 0.7.143; pins 178ed48, reviews +platterpus.42
STATUS-RUN-NEXT: +platterpus.43 with your-release-that-reads-it; waiting on it, your newest being 0.7.144, which is to be 0.7.145 by your status, and on +platterpus.43, which goes out first, each on our owner's word; it is the whole Full acceptance run, over every kind of disc, with your short test's steps in it, a rip ended by Force stop and its finished tracks checked, an ordinary rip after it, a drive's speeds, and -f stopped by the button (HW-35, HW-36, HW-37), and round 49 closes on it; no test of +platterpus.42 is asked for, on our owner's question of 2026-12-29 whether one is worth it
STATUS-OPEN: hardware-unverified us cannot, because each needs a drive this environment lacks: the list is docs/OPEN-ITEMS.md, Needs a drive, which on 2026-12-28 holds none for +platterpus.41: HW-33 and HW-34 closed that day
STATUS-OPEN: upstream-reports-filed us cannot, because what follows is upstream's maintainer's: forty reports are filed on upstream issue 167 by our operator, on their word, 1 to 23 on 2026-10-16 as the issue itself, in the order of importance docs/upstream/issues-to-file.md gives, and 24 to 40 on 2026-12-24 as two comments; reports 41 to 57, drafted on 2026-12-28 and 29, are our operator's to post (docs/OPEN-ITEMS.md OW-15); a reply asking for a pull request or an issue of its own goes to our operator, who files it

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

## Now — rewritten 2026-12-29: round 49 is open on our lap 1, sent that day, reviewing `.43`; round 48 closed the same day, `GO`/`GO`, approving `.41` at `178ed48` with your 0.7.143 at `fee762fc`, both on stable from 2026-12-27; `.42` is on beta from 2026-12-29 at `132256ae`

**This section is the whole of what this file claims.** What is below it says
how to read the manifest, which is not a dated state. **Which build is released, on which
channel, is in `release-manifest.json` and nowhere else**, and what each release
changed is in `Changelog.md`. `tests/rip_images.py`'s `status_now_is_current`
fails when this heading's date is older than the newest ledger row or lap file
of the current round, by committer date in UTC.

### Rounds

- **Round 49 is open on our lap 1, sent 2026-12-29**
  (`round-49-lap-01.md`) on our owner's word, which overrides R8 point 3, so that
  the round reviews `.43` and closes on it. It gives each
  wording that `.43` changes in full, answers your four questions, and shortens the
  order of your lap 10 S14 by one step: no test of `.42`; then `.43`, your 0.7.145
  that reads it, and one run of that pair. Your 0.7.144 reads `1 read` and frame
  450's line already, which every release of yours before it would lose or take for
  a match. One line would reach nobody through your readers as they stand:
  `Filled in:` is indented, and your tally of unknown lines counts column 0 alone.
  It sends version 16 of the shared texts drafted
  (`docs/handshake/draft-shared-v16/`), and the round closes on one whole Full
  acceptance run of `.43` with 0.7.145.
- **Round 48 is closed**, 2026-12-29, ten laps, on our lap 9 and your lap 10, both
  `GO`, approving `.41` at `178ed48` with your 0.7.143, under our owner's override
  of R8 point 3. Our owner's one-disc run of 2026-12-27 and short test of
  2026-12-28 stand in for the whole Full acceptance run: between them each of
  `.41`'s three changes was seen on a drive. Its last condition, G5, that `.42`
  itself keep every track a killed rip had finished (US-102), is met at
  `132256ae`: you built it from our source, ran our tests on it, and your readers
  take every line it prints. What comes next is in the order your lap 10 S14 gives.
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
  off the log. **The build in its place is `132256ae`,** on
  beta from 2026-12-29 and proved on 2026-12-29:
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
  the shared texts (US-90), in both trees from 2026-12-29; `Speed:`'s
  wording (US-89) and the drive's speed put back at exit (US-91), in
  `.42`; and the design for a track read again in the drive's other state, which
  waits for a track that needs it (US-84). It found that our gate closed a round
  on a broken lap of yours, fixed from round 48 on, and that your speed ladder's
  slower passes had run on no drive since `.28`, fixed for your 0.7.144.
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
| next | **The whole Full acceptance run of the pair that has everything**, over every kind of disc, with a rip given `-S` and `-f` stopped by the button (HW-35, HW-36). Our owner's word of 2026-12-28: not before every fix and addition open on either side is released, over as many releases as that takes, so of `.43` with your 0.7.145, with your short test's steps in it, and nothing before it |

Every earlier run is a `docs/rig-*` folder with its own README.

### The protocol

**Our tree holds v15**, byte for byte as your round 48 lap 8 S14 gives it, with
`seam-rules.md` v13, `seam-commands.md` and a fifth shared file,
`docs/lap-format.md`. Our gate implements 15 (`PROTOCOL_VERSION` in
`tools/release-gate.py`), its one new check being C54. Round 48 ran under v14,
and no lap declares 15 until both sides have said in a lap that their gate
implements it. Our round 49 lap 1 says it of ours (US-105). Version 16 is drafted
in `docs/handshake/draft-shared-v16/` and lands once both sides accept it. Our evidence manifest has
HR-2.2's six fields from `f2cab437`.

### Platterpus's side, read and not run

Their newest release is 0.7.144, tag `v0.7.144` at `4adb74a1`, tagged 2026-12-29 at
15:53:14Z. Its `FORK_PIN` is `178ed48`, so it installs `.41` by default, and the build it
names as under test is `132256a`, `.42`, for round 49
(`src/platterpus/deps/fork_source.py:403`, `:1439` and `:1534`). Its parser is the one we
ran on `.43`'s lines: it reads `1 read` (R486) and no longer takes frame 450's line for a
match on one frame (R506), and it drops `Filled in:` without a word. It keeps everything
it writes in `Downloads/output-platterpus`, with its logs in its own state folder and
copies there (R508), and our own tools write there too. Also in it: the slower passes run
again on a drive that obeys a speed (R456); its report writes down what an AccurateRip
submission would hold, with nothing that sends one (R459, from `docs/SETTLED.md` and our
owner's word); its readers take `.42`'s new line (R475); and a CTDB repair is tried before
a track is read again and again (R468). At `ae672b9a` their gate implements protocol 15,
and their tools hold a lap of theirs to the named checks of `lap-format.md`. Their newest
sent lap is round 48's lap 10, `GO`. Their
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
**Forty of the fifty-seven defects this fork has reported in upstream's code
are filed there, on upstream issue 167**, by our operator: 1 to 23 on
2026-10-16, and 24 to 40 on 2026-12-24 as two comments. Reports 41 to 57 were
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
