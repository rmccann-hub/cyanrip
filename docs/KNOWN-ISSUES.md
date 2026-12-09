# Known issues — cyanrip fork

**What this is.** Every defect and gap in *our own* code and tools that we know
about and have not closed, with the evidence for each and an honest status.
**The one list of every open item, of every kind, is `docs/OPEN-ITEMS.md`**, and
each defect here is a row there; this file keeps what the row points to. Assembled
2026-08-13 by deriving from the tree — `grep` for `TODO`/`FIXME`, the handshake
laps' disposition tables, and the hardware list in `CLAUDE.md` — rather than from
memory.

**Why it exists.** The state was recoverable only by reading thirty append-only
lap files and reassembling their disposition tables. That is a real cost paid
every time anyone asks "what is still wrong?", and the answer was drifting
because each lap only knows about its own round.

**What it is not.** Not external bugs we work around — those are this file's
last section, kept apart from our own. Not designs we chose not to build —
those are `docs/history/CLAUDE-2026-10-21.md`, "Planned, not built". Not a
description of behaviour we *have* — that is `PROVIDER-CONTRACT.md`, and it is
generated.

**Where the closed items are.** Everything fixed, landed or decided by
2026-10-21 moved word for word to `docs/history/KNOWN-ISSUES-2026-10-21.md`,
which is not maintained, and five items fixed in a release and pinned by a test
moved the same way on 2026-11-04, to `docs/history/KNOWN-ISSUES-2026-11-04.md`.
On 2026-11-16, ten more fixed and pinned items, the closed parts of three
others, and the table of what has not run on a drive moved to
`docs/history/KNOWN-ISSUES-2026-11-16.md`; that table is now
`docs/OPEN-ITEMS.md`, *Needs a drive*. On 2026-12-03, paranoia's identify
message, fixed in `.37`, moved to `docs/history/KNOWN-ISSUES-2026-12-03.md`. The cache probe's section stays here although its defect is fixed, because its
table gains a row with every run on a drive, and
`cache_table_matches_the_transcripts` reads it from this file.

**Rules for this file.** An item leaves only when it is fixed and a test holds
it, or when it is shown never to have been real, and it leaves to a dated file
under `docs/history/`. An item that turns out to be
someone else's is moved, not deleted, with a note saying where. Nothing here may
say "probably" without saying what would settle it.

---

## Open, ours, and solvable

### A sub-channel pregap reads differently between rips, and the log states one value

**Found 2026-10-07, reading the run on `.21`** (`docs/rig-2026-10-07-ca3f3ea/`),
and as old as the filed record: section P3 ripped track 1 twice, minutes apart,
and one `Gaps:` list says `94 frame pregap in track 9` and the other `95`.
Counted again 2026-10-21 by `tools/cross-rip.py`, which since then compares
every log's `Gaps:` list, over the whole filed record (`python3 tools/evidence.py run -- python3 tools/cross-rip.py docs/rig-* docs/handshake/inbound/artifacts`): of 237
files it reads as cyanrip logs of the reference disc, all from the BDR-209D, a
log filed twice counted twice, track 9's pregap read 94 frames in 200, 95 in 36
and none in 1, and track 4's 158 in 230 and none in 7. No other track's varied.
On the 18-track disc the drive reads differently each time, track 15's read 98
or 109, track 16's 202 or 264, and track 18's none or 187. The TOC signals neither, so each value is our sub-channel
search's, and the track block says so (`Pregap source: sub-channel`). This
entry said *"no other track's does"* of track 9 for two weeks while track 4's
zeroes were counted in `STATUS.md`.

**What it costs**: under the default action the pregap merges into the track
before, which ends at the track's `INDEX 01` either way, so no audio byte
moves; the cue sheet's `INDEX 00` does, by a frame for track 9 and by dropping
it for track 4. With `-p` set to drop or to a track of its own, the audio would
move.

**Fixed in the code for `.26`, without a drive, and the drive has to confirm
it.** The search's answer was a function of the Q frames the drive returned, one
per sector asked for, each taken to belong to that sector, so two searches
could disagree only if a frame answered for another sector, or a corrupt frame
passed its CRC. `tests/subq.c` reproduces both symptoms with the old search on
a simulated drive: one read answered by the next sector's frame gives 95, and a
first read answered by the previous track's frame gives none. Each mode-1 frame
carries its own address, so the search now places each frame there, aims later
reads by how far off the drive answers once two frames agree, and asks again
for a sector answered by another's frame. On a drive whose frames all answer
for the sector asked the answer is unchanged, compared over 200,000 simulated
searches. It also removes an assert a stale frame of a third track could reach,
which ended the process with exit 134. The reasoning, the comparison and the
revert-proof are in `docs/pregap-carry.md`. **What only a drive can say** is
whether the BDR-209D's frames do answer for other sectors: from `.26` a
disagreement between the two searches is printed on `Pregap source:`, so rig
rips of the reference disc with that line absent, and `Gaps:` reading 94 and
158 throughout, are the confirmation. `STATUS.md`'s `subchannel-pregap-varies`
tracks it.

**The drive did not confirm it, 2026-10-21 and 2026-10-22**
(`docs/rig-2026-10-21-ca0f097/` and the three runs after it, `.26` with
Platterpus 0.7.112):
- **The reference disc's track 9.** `.25`'s two logs read 94 frames, the
  value EAC's rip of the disc on a BDR-209D gives: its cue puts track 9's
  `INDEX 00` at `03:44:11` in track 8's file, 94 frames before the end of
  track 8's 16,905 sectors, and its log's `Pre-gap length 0:00:01.25` is that
  in hundredths of a second. `.26`'s
  eight read 95 in three and `pregap of track 9 unknown (sub-channel CRC
  mismatches)` in five, and **none reads 94**.
- **Track 4 read 158 in all ten**, and the two-search clause printed in no
  log.
- **Disc 3 of the four-disc set.** Three of fifteen `.26` logs read track 16's
  pregap as unknown, where every other search on either build finds none.
- **Disc 4.** All thirteen `.26` logs list a 175-frame pregap on track 5 that
  both `.25` logs miss. That is the miss `tests/subq.c` reproduces, and no
  third source settles it.

So on this drive `.26`'s search is not the old one. It is worse on the one
disc an independent artifact settles. Its `unknown` names CRC mismatches as
the cause, but the search reaches that arm whenever its bounds fail to meet
(`cyanrip@ca0f097:src/pregap.c:663-673`). That includes frames that pass their
CRC and answer for another sector, which it asks for again up to five times
(`:654`). The log does not say which happened.

**Recorded for `.27`, and run on a drive on 2026-10-28.** Each track a sub-channel
search ran on gains a `Pregap search:` line. It gives:
- the sectors asked for;
- the reads whose frame failed its CRC, and the sectors that never gave a frame
  passing it;
- the frames placed at another sector, and the frames with no address;
- the shift the drive's frames settled on, and whether the 200-retry pass ran;
- for an `unknown`, the stretch the search left undecided.

`tests/subq.c` drives the search on a simulated drive that answers one sector
with its neighbour's frame on every read. No CRC fails, yet the search ends in
the source the log words `sub-channel CRC mismatches`, and only these counts
tell it from a frame that never passes its CRC. `.28` words
it `sub-channel search bounds did not meet` (our round 37 lap 1 S6, which
Platterpus's lap 2 S4 accepted). The line is proposed in our round 36 lap 8.
The run of the reference disc on `.27`, 2026-10-28, is read below.

**What the run on `.27` showed, 2026-10-28** (`docs/rig-2026-10-28-5aeefc4/`,
with Platterpus 0.7.114):
- **Track 9 never read 94 on `.27`.** Its 23 logs list `unknown
  (sub-channel CRC mismatches)` in 21 and 95 in 2; the six `.25` logs list 94.
- **Where track 9 is ripped, the record says why.** The whole-disc rip and
  the `-Z 2` re-read print `267 sectors asked; 131 reads failed the CRC; 0
  sectors gave no frame passing it; 210 frames were another sector's; …;
  200-retry pass ran; LSN 145567 to 145567 undecided` (130 in the re-read).
  Track 9 starts at 145662, so the search put 145568 in its pregap and 145566
  in track 8, and the one sector it could not place decides between 94 and 95.
- **It was not a CRC failure.** Every sector asked gave a frame that passed
  its CRC; frames answered for another sector 210 times. So the `unknown`'s
  words name a cause its own record contradicts, the case `tests/subq.c`
  reproduces.
- **Where track 9 is not ripped, nothing says why.** The `Pregap search:`
  line is printed in a ripped track's block, and none of the other 21 `.27`
  logs rips track 9, including the two that list 95.

**The run of 2026-10-29 left the same sector undecided** (`docs/rig-2026-10-29-5aeefc4/`,
`.27` with Platterpus 0.7.115). Track 9 is `unknown` in 11 of its 12 logs and
95 in 1, never 94. Both logs that rip track 9 print `114 sectors asked; 201
reads failed the CRC; 1 sectors gave no frame passing it; 56 frames were another
sector's; …; LSN 145567 to 145567 undecided`. This time one sector gave no frame
passing its CRC, so the `unknown`'s words do not contradict the record. On two
runs, two causes in different proportions have left the same sector, 145567,
unplaced.

**Fixed in `.28`** (`14f9298`). A `Pregap searches:`
block after `Gaps:` gives every track a sub-channel search ran on, ripped or
not, its record word for word as its own block would (our round 36 lap 16 S10,
which Platterpus's lap 17 S4 accepted, fixed within the round on our
operator's word of 2026-10-28). `sc_pregap_search_record_listed()` holds it on
a rip of `basic.cue`'s track 1 alone, and fails with the fix reverted. Its
wording, and the `unknown`'s reason renamed `sub-channel search bounds did not
meet` (`b675efd`), went to Platterpus in our round 37 lap 1 S5 and S6; their
lap 2 S3 and S4 accepted both as given, and both shipped in `.28`.

**Shipped in `.29` (`2e3421b6`), released 2026-11-04 at `8d2ca72`: the one undecided sector is printed as such.**
Where the bounds narrowed to one sector, the track block says `Pregap LSN:
145567 or 145568 (undecided)` and `Pregap length: 94 or 95 frames
(undecided)`, the `Gaps:` row `pregap of track 9: 94 or 95 frames
(undecided)`, and the cue sheet places `INDEX 00` at the earlier bound, as our
round 38 lap 1 S8 proposed and Platterpus's lap 2 S5 accepted; a wider
stretch stays `unknown`. `tests/logrender.c` holds the block, the row and the
cue on track 9's own numbers, and fails with the fix reverted. Which of the
two the disc has, only the drive can say, and this entry stays until it does.

**This drive's own sub-channel for that sector, read on 2026-11-09**
(`docs/rig-2026-11-09-5cc1c6b/session/track9/`, phase 2 of round 38's drive
test). The phase ran READ CD over LSN 145560 to 145575, raw P-W and formatted Q,
three times each, with the cache flushed before each read; read here on
2026-11-11.
- **The three raw reads are byte for byte the same.** Every Q frame in them
  passes its CRC except 145567's.
- **145567's raw Q is `01090000012000722267c872` in all three, and fails its
  CRC.** Exactly one one-bit change makes it pass: the absolute minute, `72` to
  `32`. That frame says track 9, index 00, relative 00:01:20, absolute
  32:22:67, which is its own position and 95 frames before index 01 at 145662.
- **The formatted Q of 145567 is 145566's Q in all three**, with a passing
  CRC: track 8, index 01, relative 03:44:09, absolute 32:22:66. So the drive
  repeats the frame before. A search that reads formatted Q gets another
  sector's frame here, never a CRC failure, as the `.27` record of 2026-10-28
  counted.

So no read of 145567 on this drive gives a Q of its own that passes its CRC.
The one frame a single bit away that does pass says 95. A raw read of 145567
on a second drive would settle whether the disc carries that bit or this drive
makes it every time. Until then, `94 or 95 frames (undecided)` is what the
reads support.

**Since `.29`, measured from the filed logs, 2026-11-16**: `pregap of track 9: 94
or 95 frames (undecided)` in 18 of the 19 `.29` logs of 2026-11-04
(`docs/rig-2026-11-04-8d2ca72/`), and in 26 of the 29 rip logs of 2026-11-14,
`.31` and `.32`, which give 95 in the other 3 (`docs/rig-2026-11-14-edb73dd/`),
and in 28 of the 29 rip logs of 2026-11-17, `.32` and `.34`, which give 95 in
the other 1 (`docs/rig-2026-11-17-fb28088/`), and in 1 of the 2 rips of the overread
probe that evening, `.34`, which gives 95 in the other, read from its transcript
(`docs/rig-2026-11-17b-overreadprobe/`). No log since `.29` has said 94, nor any of the 140 logs of round 44's Full acceptance run,
2026-12-04, on `.37` and `.35`: undecided in 133, 95 in 7 (`docs/rig-2026-12-04-a815ed3/`).
What would settle it is a raw read on a second drive. HW-6, the row that
asked for one, left `docs/OPEN-ITEMS.md` on 2026-12-02 as not reachable on a
rig with one drive (our round 44 lap 1 S33), and this entry stays until a
second drive reads it.

### One encoder write failure counts twice in `Ripping errors:`, beside `Encoder errors: not applicable`

**Fixed in `.36`** by `b3c14fa1` ("Count one encoder failure under -K once"), as our round 43 lap 1 S9 words it. The same run now ends `Ripping errors: 1 (1 encoder failed)`, `Encoder errors: 1 track failed (1), read not completed; no whole track was encoded` and `Partial files:  1 track (1), read not completed; encoder failures: 1`, exit 1, and the record's `ripping_errors` is 1 (`encoder_failure_counted_once`). Upstream's has it still.

**Found 2026-11-18**, counting the sources of `Ripping errors:` for round 42 (`docs/OPEN-ITEMS.md` R41-3, US-41).

**Reproduced** on `71430d40`'s build with a two-track BIN/CUE image of 21,168,000 bytes, `-K -o flac` and a 64 KiB file-size limit (`RLIMIT_FSIZE`, `SIGXFSZ` ignored), which makes the first FLAC write fail. Among the log's lines, in order, are:

    Error writing packet: File too large!
    Error in decoding/sending frame: File too large
    Error ripping: File too large
    Ripping errors: 2
    Encoder errors: not applicable; no whole track was encoded
    Partial files:  1 track (1), read not completed; encoder failures: 1
    Rip completed:  no (aborted, 0 of 2 tracks)

The first filing of this entry left the `Partial files:` line out, because the filter that picked these lines out did not match it, and called the rest *the log*; it was corrected on 2026-11-18.

and `--diagnostics` agrees, `ripping_errors` 2. With no limit, the same command gives `Ripping errors: 0` and `Encoder errors: none; 2 tracks encoded`.

**Why two.** One write failure fails the track, and `cyanrip_rip_track()` adds one for a track not finished. Then, at the end of the rip, the encoder thread's status is read back through `cyanrip_end_track_encoding()`, and the loop that collects it adds another, once per output. This matches the code and the count. Neither site was instrumented. Without `-K`, ReplayGain holds the writes until after the read, and the same failure counts once.

**Why it matters.** `Ripping errors:` says 2 for one fault. `Encoder errors:` says *not applicable*, since it counts whole tracks only, and the failure is named one line below, on `Partial files:`, which Platterpus's parser ignores (`platterpus@0cb08891:src/platterpus/parsers/cyanrip_log.py:3461-3468`). Both lines are parsed, so the fix goes to a round, with R41-3's parts.

**Upstream.** Upstream's `src/cyanrip_main.c` at `648b1dd` has both increments, in `cyanrip_rip_track()`'s failure branch and in the end-of-rip loop over `cyanrip_end_track_encoding()`. That is read in the code and not run there.

### Six drive answers an audit listed, all real, and an MCN read skipped without a word

**What is left of *Four drive answers the log states that are libcdio's
defaults or its failure***, whose four were fixed in `.28` (`819c735b`, held by
`tests/drivecaps.c` and `tests/imagecap.c`) and moved to
`docs/history/KNOWN-ISSUES-2026-11-16.md` on 2026-11-16. Found by the
claude-code-skills session's review of 2026-10-26, item 3.3.

**Checked on 2026-11-16, and all six are real.** Five reproduce on images
made from `tests/fixtures/`, run on a build of `8b3174ae`. Each fix lands with
a scenario that reproduces it.

- **The CD-TEXT language.** A `.toc` whose `LANGUAGE_MAP` says German, and a
  CUE sheet with inline CD-TEXT, both logged `CD-TEXT: present (English, …)`:
  libcdio 2.1.0 assigns English on those two routes. A `CDTEXTFILE` gives
  German. Fixed for `.35`, as Platterpus's lap 4 S15 answered our lap 3 S23:
  those two routes log `unknown language`, and the record's
  `cdtext.language` is null; `cdtext` and `diag_record_v8` hold it, and
  `cdtext_isrc_checked` holds that a `CDTEXTFILE` keeps its language.
- **A TOC whose starts did not increase.** A CUE sheet whose track 1 started
  after track 2 ripped with exit 0, `Duration: 142840:54.21`, `Samples:
  18446744073709463416` and an empty track 1, and said `Rip completed: yes`.
  Paranoia repairs its own copy, and nothing read its note. Since 2026-11-16
  such a TOC, or one with two equal starts, is refused with exit 74 and
  `Invalid TOC: track N starts at LSN …, not after track M at LSN …!`;
  `toc_starts_increase` holds it.
- **An image's pregap outside the track's bounds.** An `INDEX 00` after `INDEX
  01` logged `Pregap length: -75 frames`. A pregap before the previous track's
  start, with `-p 2=merge`, left track 1 empty with `End LSN: 74` below
  `Start LSN: 150`, and exited 0. Refused for `.35` with exit 74 and
  `Invalid pregap: track N's pregap starts at LSN P, …`, naming the track and
  both positions, as Platterpus's lap 4 S16 answered our lap 3 S24; an image
  only. `image_pregap_inside_track` holds both cases.
- **CD-TEXT's ISRC skipped the ISO 3901 check, and still outranks the disc's.**
  A `CDTEXTFILE` carrying `not an isrc` reached the FLAC tag and the CUE sheet's
  `ISRC`; since 2026-11-16 only a code ISO 3901 allows is used, and
  `cdtext_isrc_checked` holds it. CD-TEXT filled the tags before the disc's
  own code was read, so a valid CD-TEXT code beat the disc's unless
  `--prefer-disc-isrc` was given, against `src/cdtext.c`'s own rule that
  CD-TEXT only fills gaps. Fixed for `.35`: our round 41 lap 3 S22 asked, and
  Platterpus's lap 4 S14 answered that the disc's checked code wins by
  default, the flag accepted as a no-op. The second rip of
  `cdtext_isrc_checked` holds it, and `disc_isrc_line` holds the same over
  `-t`.
- **A failed last-session query decides the CD-Extra cut.** Certain from the
  code: any answer but success takes the 11400-frame cut, and until `.35` no
  line said why. libcdio's macOS, FreeBSD and AIX drivers cannot answer it at
  all, so there every disc whose last track is data is cut. An image takes that
  arm by design. As Platterpus's lap 4 S17 answered our lap 3 S25, the cut is
  kept and the track block says `Session gap: not determined (the
  last-session query failed; 11400 frames cut by assumption)`;
  `session_gap_assumed` holds it on an image, and `docs/OPEN-ITEMS.md` HW-18
  is a drive's.
- **The offset search numbered tracks by position, and never tried an offset
  of 0.** With an AccurateRip answer served without the network, a CUE sheet
  numbered from 3, which libcdio before 2.2.1 keeps, read sectors -69427 to
  -20276 for a track the disc does not have, and ended `No track was long
  enough`; the same audio numbered from 1 was found. A true offset of 0 ended
  the same way, while the control at +6 was found. Fixed on 2026-11-16, and
  `offset_search` holds both.

**The MCN read a failed capabilities query skips is still skipped without a
word.** Our round 38 lap 3 S17 proposed `Disc MCN:` printed always, with its
reasons, and Platterpus's lap 4 S11 accepted it as given; built for `.35`,
held by `disc_mcn_always`. The other four are fixed for `.35` too, each
above with the scenario that holds it.

### `-H` on a disc without HDCD delivers a file 6.02 dB quieter, beside checksums of the read (the line fixed for `.29`)

**Measured on a drive 2026-10-06** (`docs/rig-2026-10-06-5704062/README.md`,
-6.5 against -0.5 dBFS) **and raised again by the review of 2026-11-03 (A6)**,
where P3's `-H` arm read `B0D122E7` and "accurately ripped" over a file 6 dB
below the plain arm's. Until now it was an aside in the closed loudness item
(`docs/history/KNOWN-ISSUES-2026-10-21.md`), never an open defect of its own.

**The cause, confirmed on an image 2026-11-03**: `-H` builds the graph
`hdcd` with its defaults (`src/cyanrip_encode.c:625-626`). libavfilter's
`hdcd` copies each 16-bit sample into s32 and shifts it by 15
(`af_hdcd.c` at FFmpeg n6.1.1, `hdcd_envelope`), leaving the top bit for peak
extension, so 16-bit full scale lands at 2^30, -6.02 dBFS. With no HDCD packets
nothing else changes. Ripping `tests/fixtures/basic.cue` with and without `-H`,
every one of the 352,800 samples per track of the `-H` file is the plain
file's shifted by 15; the EAC CRC32 and AccurateRip checksums are the same in
both logs, because they are taken on the read (`src/cyanrip_main.c:1680`); the
loudness, peak and ReplayGain lines differ by 6.0 dB, because they are taken on
the delivered audio (`measure_frame()`, since `.20`); and the log's
`HDCD detected: no` is the only hint.

**What it costs**: a reader takes the checksum and the AccurateRip verdict as
describing the file, and they describe the read. The audio is intact apart
from the level.

**Before `.29`**: the checksums are right where they are, so the fix is a line
saying when a filter changed the delivered audio, which is new log text and
goes in a lap first (round 38). Compensating the level is not offered: whether
the disc carried HDCD is known only when the graph is freed, after encoding.

**The line shipped in `.29`** (`f70763b0`, released 2026-11-04 at `8d2ca72`), and the level was decided on 2026-11-16, below: each track block a filter
ran on says `  Filtered:      hdcd; the checksums and AccurateRip verdicts
above are of the read, before the filter`, with `de-emphasis` or both, in the
order the graph runs them, joined by `, `, as our round 38 lap 1 S7 proposed
and Platterpus's lap 2 S4 accepted. `sc_deemph_with_hdcd` checks every
combination on every block and a plain rip's absence, and fails with the
line removed or joined otherwise.

**The level stays as libavfilter leaves it, by the owner's decision of
2026-11-16**, taking the recommendation to document it rather than
compensate: whether a disc carries HDCD is known only after encoding, so
compensating means encoding or reading twice, for an option Platterpus never
sends in a rip (`docs/seam-commands.md`, `-H`). The README says so from
2026-11-16, and `--help` from `.33`, announced in round 41's lap 1: `Enable HDCD
decoding; a disc without HDCD comes out 6.02 dB quieter`. This entry
stays as the record of the behaviour; it is documented, not fixed.

### `Lap commit list names its range` timed out in full parallel suites, the mechanism not established, and the call that hangs is now named

**THE HEADING USED TO PIN A COUNT — "FOUR times", then "FIVE" — and every
occurrence falsified it.** That is the number-incremented-rather-than-derived
defect, in the file that records it, and it is the same one that turned three
`SETTLED.md` rows stale on 2026-09-22. The dated occurrences below are the
record; the heading states the property. **Fourteenth occurrence 2026-09-26**, in
a fresh worktree at `e0471f4`, the first suite proving `.17`'s candidate, 91
tests: `Timeout: 1`, `30.02s`, and **1.38 s** alone straight afterwards; the
second proving suite passed. Which call hung was not captured.
**Thirteenth occurrence 2026-09-26**, with
`2e9884d`'s tree before its commit, in a full suite of 91 that ran at about half
speed throughout (the black-box sweep took 422 s against 217 s an hour earlier):
`Ok: 90  Timeout: 1`, `30.02s`, call #4 again after three calls took 2.09 s, and
**1.20 s** standalone straight afterwards, exit 0.
**Twelfth occurrence 2026-09-25** at
`2966369`, in a full suite of 90: `Ok: 89  Timeout: 1`, `30.01s`, call #4 again
after three calls took 2.03 s, and **0.82 s** standalone straight afterwards, exit 0.
**Eleventh occurrence 2026-09-25** at
`8825255`, in a full suite: `Ok: 88  Timeout: 1`, `30.02s`, call #4 again after
three calls took 2.23 s, and **1.04 s** standalone straight afterwards, exit 0.
**Tenth occurrence 2026-09-24** at
`0698258`, in a full suite: `Ok: 88  Timeout: 1`, `30.01s`, call #4 again after
three calls took 3.61 s, and **1.13 s** standalone straight afterwards.
**Ninth occurrence 2026-09-24** at
`eb29e6b`, in a full suite: `Ok: 88  Timeout: 1`, `30.09s`, call #4 again after
three calls took 3.29 s, and **1.20 s** standalone straight afterwards.
**Eighth occurrence 2026-09-24** at
`22dc7d7`, in a full suite: `Ok: 88  Timeout: 1`, `30.01s`, `SIGTERM`, and again
*"THE CALL THAT HUNG IS #4: 16 9 --head 59cb5a9"* after three calls took
2.22 s. **1.23 s** standalone immediately afterwards. **Seventh occurrence 2026-09-23** at
`9dccde7`, in a full suite: `Ok: 86  Timeout: 1`, `30.01s`, `SIGTERM`, and the
instrument named the hung call — *"killed by signal 15 after 3 completed
call(s) … THE CALL THAT HUNG IS #4: 16 9 --head 59cb5a9"*, the first three
taking 1.90 s together. **1.17 s** standalone immediately afterwards. Call #4
after three completed is the same stopping point `tests/lap_commits.py` records
for the 2026-09-18 occurrences. **Sixth occurrence 2026-09-22** at
`460599f`: `30.01s`, `SIGTERM`, **1.22 s** standalone immediately afterwards.
Same bimodality, nothing new.

**Fifth occurrence 2026-09-22**, at `11667d6`, in a full suite:
`Ok: 85  Fail: 1  Timeout: 1`, exit 1, `30.01s`, `SIGTERM`. Standalone
immediately afterwards: **1.12 s**. Same test, same limit, same
full-suite-only context, same bimodality — a 27-fold gap between the two
modes with nothing in between. Nothing new; recorded because a timeout is
neither a pass nor a fail, and an unrecorded one reads as a green suite.
The same run's other failure (`Settled facts`) was real and is fixed —
three rows pinned literals that a new rig session falsified.

**Second occurrence 2026-09-17**, at the tip `dcd6f95`, in a full suite:
`Ok: 85  Fail: 0  Timeout: 1`, exit 1.

```
23/86 cyanrip:Lap commit list names its range   TIMEOUT   30.01s  killed by signal 15 SIGTERM
```

**Identical to the first in every measured respect**: same test, same 30.01 s,
same `SIGTERM` at meson's default limit, same full-suite-only context.

**What the second occurrence rules OUT, measured rather than assumed.**
Standalone immediately afterwards: **0.88 s, 0.89 s, 0.88 s** — against 0.89,
0.89, 0.94 on 2026-09-16. **The test has not got slower**, although the tree has
gained laps, a 34-file rig session and three weeks of commits since. **Growth in
what it walks is not the cause.**

**And the distribution is bimodal, which is the sharpest thing we have.** Every
observation is either ~0.9 s or ≥30 s; nothing in between, across two timeouts
and a dozen normal runs. Ordinary CPU contention in an 86-test parallel suite
produces a spread, not a 34× cliff. **A bimodal time is the shape of waiting on
something, not of competing for something** — which is the direction to look next,
and is not yet evidence for any particular lock.

**Deliberately NOT given a wider `timeout:`.** It has no explicit one and takes
meson's default 30 s, so widening it is the available move and it is the wrong
one: it would convert the only signal we have into silence, and this file already
records that treatment as the defect. **The useful change is instrumentation, not
tolerance** — the test should record its own elapsed time per peer entry, so the
third occurrence says *where* the 30 seconds went instead of only that they went.

**THAT PREDICTION WAS MADE, THE INSTRUMENT SHIPPED AT `122af59`, AND THE THIRD
OCCURRENCE SCORED IT — 2026-09-18, in a full suite, same 30.01 s, same SIGTERM.**
For the first time the test said something on its way out:

```
killed by signal 15 after 3 completed call(s) -- the call in flight is the one
that hung, and is NOT in the list below
timings: 3 call(s), 1.40 s total
     1.18 s  --since 343ebd1 --head 59cb5a9
     0.12 s  --since 8880d8f --head 59cb5a9
     0.10 s  --since 8880d8f --head 59cb5a9
```

**What that establishes, against a complete passing run measured immediately
afterwards — 8 calls, 0.78 s total, three standalone runs at ~1 s each, all
exit 0:**

- **The test does 8 subprocess calls and they cost under a second together.**
  So roughly **28.6 s went into ONE call** whose siblings each take ~0.1 s.
- **It is not the test that waits, it is one subprocess.** The bimodal
  distribution recorded above now has a mechanism-shaped explanation rather than
  only a shape: a single `git` invocation that does not return.
- **A new datum nobody had:** the failing run's *first* call took **1.18 s
  against 0.16 s** in a normal run — **7× slower before anything hung at all**.
  Whatever the run was contending with was already visible in call one.

**FOURTH OCCURRENCE, 2026-09-18, AND IT REPEATED THE THIRD EXACTLY** — same
suite, `Ok: 86  Fail: 0  Timeout: 1`, three standalone re-runs at ~1 s
immediately afterwards. The dump:

```
killed by signal 15 after 3 completed call(s)
timings: 3 call(s), 2.75 s total
     2.53 s  --since 343ebd1 --head 59cb5a9
     0.11 s  --since 8880d8f --head 59cb5a9
     0.10 s  --since 8880d8f --head 59cb5a9
```

**Two occurrences, one shape, and it is sharper than "bimodal":** exactly **3**
completed calls both times; the **first** call abnormally slow both times
(1.18 s then 2.53 s, against 0.13 s normal — 9× and 19×); calls 2 and 3
ordinary at ~0.1 s; and the 4th never returning. **Whatever this contends with
is already visible in call one**, and it is not general slowness, because the
two calls after the slow one are normal.

**THE HANGING CALL IS #4, `16 9 --head 59cb5a9`** — derived, and say so: the
instrument now prints in call order, a clean run is
`#1 --since 343ebd1`, `#2 --since 8880d8f`, `#3 --since 8880d8f`,
`#4 16 9 --head 59cb5a9`, and **both timeout dumps match #1–#3 of that sequence
exactly.** So #4 is the next one. This is inference from two artifacts rather
than a direct observation; **the next occurrence will say it**, because
the handler now prints `THE CALL THAT HUNG IS #N: <args>`.

**And #4 is the first call of a different kind.** Calls 1–3 pass `--since
<sha>`; #4 is the first to use the **positional round/lap form**, which has to
resolve a lap's commit range out of the record rather than being handed one.
That is a direction to look and **not yet a cause** — no run has demonstrated
it, and the distinction between narrowing and establishing is the whole point
of this entry.

**The instrument's limit is fixed, and it was the identified next step.** It
sorted by duration, which reads well and destroys the one fact a hang needs:
what came next. It now prints in call order with an index, and holds the call
in flight. **Revert-proved**: SIGTERM at 0.30 s into a run printed
`killed by signal 15 after 2 completed call(s)` / `THE CALL THAT HUNG IS #3:
--since 8880d8f --head 59cb5a9`, which is exactly what occurrences 3 and 4
could not produce.

**What is still NOT established**, and it is now one question rather than two:
**why** #4 does not return.

**Superseded — what this entry said before the fourth occurrence.** Which
call hung. The dump is **sorted by duration, not by order**, so the three
survivors cannot be placed in sequence and the fourth cannot be named from a
passing run's list either. The instrument answered *how many completed* and not
*which one is next* — **a cheap fix, and the next one to make**: record the call
index alongside the duration. Recorded here rather than done now because round
21 is closing and this is not a regression in the build under test; R3 defaults
it to round 22.

**The pattern is worth naming because it has now happened twice in one day.**
Both this and the interrupted-probe race were entries that said *"the cause is
not established, and here is the cheap instrument that would settle the next
occurrence"*. Both instruments shipped. **Both fired on their first real
occurrence and both moved the entry forward** — one named the arm, this one named
the shape. *The cheap instrument first* is not a compromise; it is the thing that
turns an unreproducible failure into evidence.

**First occurrence, kept verbatim below, because two data points are the finding
and consolidating them would destroy it.**

**Measured 2026-09-16, one occurrence, immediately after round 20 closed.** The
suite reported `Ok: 84  Fail: 0  Timeout: 1`, exit 1 — and **84 + 0 is not 85**,
which is the only thing that made it visible. Read as the two lines the previous
runs trained the eye to look at, *"84 Ok, 0 Fail"* reads as a pass.

```
22/85 cyanrip:Lap commit list names its range   TIMEOUT   30.01s  killed by signal 15 SIGTERM
```

**What is measured:**

| | |
|---|---|
| standalone, three runs | **0.89 s, 0.89 s, 0.94 s** |
| in every earlier full suite that day | 0.98 s, 1.04 s, 1.12 s, 1.95 s |
| the one timeout | **30.01 s**, meson's default limit |
| the immediate re-run of the whole suite | **OK in 1.07 s**, and 85/85 green |

**What is ruled out**, checked rather than assumed: no `gc.pid`, no stale
`.git/*.lock`, and 1,926 loose objects — below git's auto-gc threshold. The
tempting hypothesis, a background `git gc` holding a lock, is **not supported**.

**What is narrowed but NOT established.** `tests/lap_commits.py` spawns a fresh
Python interpreter per peer entry in a loop and shells out to git, and until
2026-09-27 it had **no explicit `timeout:` in `tests/meson.build`**, so it got
meson's default 30 seconds. Meson runs tests in parallel, and its neighbours include `Sanitizer
sweep` — a full `meson setup` plus `ninja` build of a second tree — the
838-invocation black-box sweep, and the argv probe. Contention is a plausible
mechanism for a slowdown. **It is not a plausible mechanism for 30×, and saying
so is the point of this entry.**

**The timeout is now explicit, 120 s, and it is a declaration, not a fix.**
This paragraph said the flake would not be fixed by widening the timeout, and
that if it recurred an explicit `timeout:` would become a declaration rather
than a suppression. It recurred, fourteen times. Two things settled it on
2026-09-27. Platterpus's round 28 lap 2 S21–S22 named the shape from their own
tree: *a wall-clock limit set by a library default in a parallel run*. And one
run, the first after this container started, took **48.4 s wall over 0.73 s of
CPU**, while the next run's timed calls added up to **0.84 s**. So the test waits
rather than works, and the wait can outlast 30 s. With 120 s, a pass between
30 and 120 s says *slow*, and a kill at 120 s says *hung*. **The mechanism is
still not established**, and the settling runs this paragraph named, the suite
at `--num-processes 1` and this test under a deliberate parallel load, were done
on 2026-09-30 and reproduced nothing (below). Every other test still on meson's default was measured at 9.2 s
or under.

**A second test has now timed out the same way, and it is not waiting: it is
starved.** 2026-09-30, at `5a0dc2f`, in a full suite of 97 on 4 cores:
`Round 16 acceptance checker` (retired 2026-11-11, `085e394c`) `TIMEOUT 30.07s`, `Ok: 96  Timeout: 1`, in the
suite straight after another full suite and a fixture rip. Alone straight
afterwards: **3.02 s, 2.94 s, 2.91 s**, and one run measured **2.97 s wall over
2.63 s of CPU**. So unlike `Lap commit list`, which spent 48 s of wall over
0.73 s of CPU, this one computes for its whole run, so what it lost in the
suite was CPU share, not a wait. **Why it lost that much in this run is not
established**: that run's `Black-box sweep` took 300.8 s, and in the green suite
that ended nine minutes before it, by its output file's time, the sweep took
317.7 s and this test 3.82 s. So the load was no heavier than in a run where
this test passed. **Not widened**, for the reason above.

**THE TWO SETTLING RUNS ARE DONE, 2026-09-30, and neither reproduces a
timeout.** The whole suite at `--num-processes 1`, at `97e8c4d`: 100 of 100 in
8 min 40 s of wall time, one run header in its testlog, with `Round 16
acceptance checker` at 3.26 s and `Lap commit list names its range` at 1.81 s,
which is what each takes in a normal parallel run (3.46 to 3.82 s and 1.77 to
2.04 s in the three full suites of the same afternoon). And each test ten times
while `Black-box sweep` and `Sanitizer sweep` ran beside them: `Round 16` 2.99
to 4.21 s of wall over 2.75 to 3.62 s of CPU, `Lap commit list` 1.41 to 1.79 s,
every run exit 0. **So the load these experiments can make does not slow
either test near 30 s**, and the timeouts stay rare events whose mechanism is
not established. There is nothing to fix until one reproduces, and each
occurrence is recorded here with the run it happened in.

**Why it matters beyond one flake.** A gate that can fail for a reason unrelated
to the code is the exact disease `PROTOCOL.md` R2 names when it forbids
enforcing `HANDSHAKE-CLOSE-BY`: *enforcement lets a clock skew block a release*.
A 30-second default doing the same thing to a release is the same shape, one
layer down.

### The cache probe's calibration was wrong (fixed for `.20`)

**FIXED for `.20`, 2026-10-05, released on beta 2026-10-06, and MEASURED
EIGHTEEN TIMES, IN AGREEMENT, 2026-10-06 to 2026-11-17** (`394ab17`).
The probe now asks `cd-paranoia -A`'s question: a re-read is a hit when it is
faster than `MIN_SEEK_MS`, 6 ms (libcdio-paranoia `src/cachetest.c:41`, read at
`384f4da`), on its reasoning that no seek on a CD costs under ~10 ms. By that
criterion every "cached read" in the first sixteen rows below, 42 to 82 ms,
was a seek, which is how all sixteen sessions ran to the ceiling. A slow
re-read is tried three
times before it ends the search. `miss_cost` is still measured and printed, and
a drive whose full-stroke read beats 6 ms is refused as untimeable. The
`--diagnostics` record's `hit_ratio` is `hit_below_us` from
`cyanrip-diagnostics/7`.
`tests/cacheprobe.c` pins the decision against the table's own figures,
revert-proved. **What was not established was that it agrees with cd-paranoia on
a drive**: the first `-x` run on `.20`, beside section P's `cd-paranoia -A`, is
that measurement, and the doubling search can still only bracket the size
between two powers of two, so agreement means 137 to 140 falling inside the
bracket. **It did, eighteen times**: the 2026-10-06 run on `.20` printed `128 to
255 sectors`, with a 1.7 ms re-read after 128 sectors and three re-reads of at
least 32.6 ms after 256, and `cd-paranoia -A`, run straight after it, reported
137 (`docs/rig-2026-10-06-5704062/`); the 2026-10-07 run on `.21` printed the
same bracket beside 144, the 2026-10-12 run on `.21` the same again beside
137 (`docs/rig-2026-10-12-ca3f3ea/`), the 2026-10-13 run on `.22` the same
beside 144 (`docs/rig-2026-10-13-200530e/`), the 2026-10-16 run on `.23`
the same beside 137 (`docs/rig-2026-10-16-891c79e/`), the 2026-10-20 run
on `.25` the same beside 140 (`docs/rig-2026-10-20-5f1d036/`), four runs
on `.26` the same beside 140, 140, 137 and 137 (`docs/rig-2026-10-21-ca0f097/`,
`docs/rig-2026-10-22-ca0f097/`, `docs/rig-2026-10-22b-ca0f097/` and
`docs/rig-2026-10-26-ca0f097/`), and the 2026-10-28 and 2026-10-29 runs on
`.27` the same beside 140 each (`docs/rig-2026-10-28-5aeefc4/` and
`docs/rig-2026-10-29-5aeefc4/`); then the 2026-11-03 run on `.28` the same
beside 144, and the 2026-11-04, 2026-11-10, 2026-11-11, 2026-11-14 and
2026-11-17 runs on `.29` to `.32` and `.34` the same beside 140 each
(`docs/rig-2026-11-03-3f288fb/`, `docs/rig-2026-11-04-8d2ca72/`,
`docs/rig-2026-11-10-5cc1c6b/`, `docs/rig-2026-11-11-e531a33/`,
`docs/rig-2026-11-14-edb73dd/` and `docs/rig-2026-11-17-fb28088/`, the table's
last row). Eighteen runs on one drive, and the search can say no more than a
power of two. This said "twelve" and named 2026-10-29 the last row from
2026-11-03 to 2026-11-16, while those five went in under it. Everything below is the record of
the defect, kept because the table is checked against the transcripts.

**The seventeenth session, 2026-10-05 on `.19`, bracketed 128 to 255, and that
is the defect, not a fix.** Its calibration read was 304.2 ms, so `.19`'s
threshold was 76.05 ms, under the 81.3 to 82.2 ms classified reads of six
earlier rows. The search stopped at 256 sectors because the re-read there took
at least 76.05 ms, a figure the line does not print. Twelve rows calibrated
near 363 ms, and on any of them that re-read would have scored a hit. The same
row carries the first classified read under 6 ms in any filed transcript:
`cached read 1.5 ms`, after a 128-sector run, inside the cache `cd-paranoia -A`
measures. That is one sample in favour of `394ab17`'s premise and is not a test
of it (`docs/rig-2026-10-05-174a134/README.md`).

`-x` reports `at least 2048 sectors, upper bound unknown` on a drive
`cd-paranoia -A` measures at 137–140 sectors. The mechanism is known: `miss_cost`
is calibrated with a full-stroke seek (342.9 ms measured) while the test read is
a *short backseek* (2.22 ms/sector on the same drive). The threshold is
`miss_cost / 4` = 86 ms, so every short backseek scores as a hit and the search
runs to its ceiling.

**Diagnosis re-derived from the source 2026-08-13** rather than trusted from the
earlier claim, because both this file and lap 7 assert it: calibration is
`probe_read(end_lsn - 10)` then `time_one_read(start_lsn + 1000)` — a full
stroke — while the loop's test read is a short backseek, and the hit test is
`t * CACHE_HIT_RATIO < miss_cost` with the ratio at 4. It holds.

**Half-fixed 2026-08-13.** The line reported the calibration read and nothing
about the reads it *classified* — one side of a two-sided comparison, so a
reader saw a verdict with half its evidence missing. It now carries both, so
`uncached read 342.9 ms, cached read 2.2 ms` states its own implausibility in
the artifact instead of requiring someone to reason about the source.

**The calibration itself is still wrong and is deliberately not fixed.** It
needs a backseek-based `miss_cost`, there is no drive here to verify one
against, and the last prediction made about this exact code was falsified on
hardware. Shipping a second unverifiable probe would repeat the mistake.

**SETTLED IN DIRECTION, FALSIFIED IN MAGNITUDE — and the table below was
INCOMPLETE for two days.** It carried three rows, then four. **Every filed rig
session that produced a `Cache probe:` line is here now: forty-two of them**, derived
by scanning `docs/rig-*/session/transcript.txt`, and since round 42 an in-app bundle's
`scriptrun/transcript.txt`, rather than by adding the ones
anyone remembered. **This sentence said "eight" while the table held nine rows**
— written 2026-09-15 and never recounted when 09-17 was added, which is the same
stale-tally defect the section is about. The count is now taken from the table
and the table from the transcripts, and `sc_cache_table_matches_the_transcripts()`
prints both totals when they disagree. The prediction this section made was *"an
uncached read in the hundreds of milliseconds beside a cached read of a few."*

| session | uncached (`miss_cost`) | cached | threshold (`miss_cost / 4` to `.19`) | margin |
|---|---|---|---|---|
| 2026-09-03 `978f9b0` | 244.7 ms | 43.1 ms | 61.2 ms | 70% |
| 2026-09-05 `978f9b0` | 237.6 ms | 56.4 ms | 59.4 ms | **95%** |
| 2026-09-07 `978f9b0` | 245.3 ms | 42.4 ms | 61.3 ms | 69% |
| 2026-09-10 `ddc1e8c` | 363.2 ms | 82.0 ms | 90.8 ms | **90%** |
| 2026-09-11 `ddc1e8c` | 362.5 ms | 61.9 ms | 90.6 ms | 68% |
| 2026-09-12 `fe4d2c4` | 250.6 ms | 42.3 ms | 62.6 ms | 68% |
| 2026-09-15 `fe4d2c4` | 362.6 ms | 61.7 ms | 90.7 ms | 68% |
| 2026-09-15b `fe4d2c4` | 362.7 ms | 81.6 ms | 90.7 ms | **90%** |
| 2026-09-17 `fe4d2c4` | 362.8 ms | 62.2 ms | 90.7 ms | 69% |
| 2026-09-22 `2cce60d` | 251.4 ms | 42.1 ms | 62.9 ms | 67% |
| 2026-09-24 `df91ae7` | 382.7 ms | 82.2 ms | 95.7 ms | 86% |
| 2026-09-26 `221a1df` | 362.8 ms | 62.2 ms | 90.7 ms | 69% |
| 2026-09-28 `e0471f4` | 362.7 ms | 81.3 ms | 90.7 ms | **90%** |
| 2026-09-28b `e0471f4` | 362.6 ms | 62.4 ms | 90.7 ms | 69% |
| 2026-09-28c `51cc789` | 362.0 ms | 81.6 ms | 90.5 ms | **90%** |
| 2026-09-30b `174a134` | 363.0 ms | 82.0 ms | 90.8 ms | **90%** |
| 2026-10-05 `174a134` | 304.2 ms | 1.5 ms | 76.1 ms | 2%, and **not** the ceiling: `128 to 255 sectors` |
| 2026-10-06 `5704062` | 251.0 ms | 1.7 ms | **6 ms**, `.20`'s threshold, `cd-paranoia`'s `MIN_SEEK_MS` | 28%; `128 to 255 sectors`, three re-reads after 256 sectors at 32.6 ms or more |
| 2026-10-07 `ca3f3ea` | 243.5 ms | 1.8 ms | **6 ms** | 30%; `128 to 255 sectors`, three re-reads after 256 sectors at 31.8 ms or more, beside `cd-paranoia -A`'s 144 |
| 2026-10-12 `ca3f3ea` | 244.2 ms | 1.6 ms | **6 ms** | 27%; `128 to 255 sectors`, three re-reads after 256 sectors at 29.9 ms or more, beside `cd-paranoia -A`'s 137 |
| 2026-10-13 `200530e` | 244.7 ms | 1.9 ms | **6 ms** | 32%; `128 to 255 sectors`, three re-reads after 256 sectors at 32.4 ms or more, beside `cd-paranoia -A`'s 144 |
| 2026-10-16 `891c79e` | 244.5 ms | 1.7 ms | **6 ms** | 28%; `128 to 255 sectors`, three re-reads after 256 sectors at 31.9 ms or more, beside `cd-paranoia -A`'s 137 |
| 2026-10-20 `5f1d036` | 362.7 ms | 1.5 ms | **6 ms** | 25%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.7 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-10-21 `ca0f097` | 363.1 ms | 1.3 ms | **6 ms** | 22%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.8 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-10-22 `ca0f097` | 381.2 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 60.6 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-10-22b `ca0f097` | 253.6 ms | 1.7 ms | **6 ms** | 28%; `128 to 255 sectors`, three re-reads after 256 sectors at 34.4 ms or more, beside `cd-paranoia -A`'s 137 |
| 2026-10-26 `ca0f097` | 237.3 ms | 2.0 ms | **6 ms** | 33%; `128 to 255 sectors`, three re-reads after 256 sectors at 32.1 ms or more, beside `cd-paranoia -A`'s 137 |
| 2026-10-28 `5aeefc4` | 362.8 ms | 1.3 ms | **6 ms** | 22%; `128 to 255 sectors`, three re-reads after 256 sectors at 57.8 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-10-29 `5aeefc4` | 362.7 ms | 1.2 ms | **6 ms** | 20%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.6 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-11-03 `3f288fb` | 362.8 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.7 ms or more, beside `cd-paranoia -A`'s 144 |
| 2026-11-04 `8d2ca72` | 362.9 ms | 1.2 ms | **6 ms** | 20%; `128 to 255 sectors`, three re-reads after 256 sectors at 59.0 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-11-10 `5cc1c6b` | 362.3 ms | 1.3 ms | **6 ms** | 22%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.5 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-11-11 `e531a33` | 363.0 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.6 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-11-14 `edb73dd` | 362.9 ms | 1.3 ms | **6 ms** | 22%; `128 to 255 sectors`, three re-reads after 256 sectors at 78.5 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-11-17 `fb28088` | 362.8 ms | 1.3 ms | **6 ms** | 22%; `128 to 255 sectors`, three re-reads after 256 sectors at 59.1 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-11-23 `1280aa4` | 362.5 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.6 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-11-24 `1280aa4` | 362.6 ms | 1.5 ms | **6 ms** | 25%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.7 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-11-25 `1280aa4` | 237.8 ms | 1.6 ms | **6 ms** | 27%; `128 to 255 sectors`, three re-reads after 256 sectors at 32.3 ms or more, beside `cd-paranoia -A`'s 137 |
| 2026-11-26 `1280aa4` | 245.1 ms | 1.6 ms | **6 ms** | 27%; `128 to 255 sectors`, three re-reads after 256 sectors at 30.3 ms or more, beside `cd-paranoia -A`'s 137 |
| 2026-12-01 `ed95bf2` | 363.0 ms | 1.5 ms | **6 ms** | 25%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.4 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-12-04 `a815ed3` | 362.6 ms | 1.2 ms | **6 ms** | 20%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.7 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-12-08 `a815ed3` | 362.8 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.4 ms or more, beside `cd-paranoia -A`'s 144 |

**Each row names its directory**, `docs/rig-<row>-<build>/` — so `2026-09-15` is
the `00:58` session and `2026-09-15b` the `12:01` one, which is how they are
filed. `sc_cache_table_matches_the_transcripts()` resolves every row that way
and fails on a row that names no session **and** on a session with no row; the
label read `2026-09-15a` until that test was written and pointed at nothing.

**Hundreds of ms uncached: confirmed, forty-two times. "A cached read of a
few ms": FALSIFIED** by the first sixteen — 42 to 82, not 2.2 — and seen twenty-six
times, in the seventeenth to the forty-second at 1.5, 1.7, 1.8, 1.6, 1.9, 1.7,
1.5, 1.3, 1.4, 1.7, 2.0, 1.3, 1.2, 1.4, 1.2, 1.3, 1.4, 1.3, 1.3, 1.4, 1.5, 1.6, 1.6, 1.5, 1.2 and 1.4 ms,
each after a run inside the cache. This said "eighteen" and "twice" for five days after the
nineteenth row was added, the stale tally this section is about, found adding
the twentieth. It then said "twenty-two" and "six" from 2026-10-20, when the
twenty-third row was added, to 2026-10-28: five rows went in under it, and the
same tally went stale again, found adding the twenty-eighth. It said
"twenty-nine" and "thirteen" from 2026-11-03 to 2026-11-16, while the thirtieth
to the thirty-third went in under it: dumbass sessions, ours, added four rows
and recounted nothing, found adding the thirty-fourth. The first sixteen end
identically, at
`at least 2048 sectors … search ceiling reached`. The tenth, 2026-09-22, is the
first on `2cce60d` and the first taken inside a full acceptance session; it
changes nothing, which is the point — **ten runs, three builds, four calibration
clusters, one answer.** The eleventh, 2026-09-24 on `df91ae7`, round 26's real
test, calibrated `miss_cost` at 382.7 ms, higher than any row above, and ended
the same way. The twelfth, 2026-09-26 on `221a1df`, round 27's Full acceptance run,
read 362.8 ms and 62.2 ms, the same two figures as 2026-09-17 to the tenth of a
millisecond, and ended the same way again. The thirteenth, 2026-09-28 on
`e0471f4`, round 28's Full acceptance run, read 362.7 ms and 81.3 ms, a cached read at
90% of its threshold, and ended the same way. The fourteenth, 2026-09-28b, is
the same build on the same day through Platterpus 0.6.62: 362.6 ms and 62.4 ms,
a margin of 69%, and the same end. **Two runs of one build on one day
calibrated 0.1 ms apart and landed in different clusters of the four-run
control below**, 90% and 69%. The fifteenth, 2026-09-28c on `51cc789`, round
29's real test and the first on `.18`, read 362.0 ms and 81.6 ms, 90% of its
threshold, and ended the same way. The sixteenth, 2026-09-30b on `174a134`,
round 30's real test and the first on `.19`, read 363.0 ms and 82.0 ms, 90% of
its threshold, and ended the same way. **The seventeenth, 2026-10-05 on the same
build, did not**: a calibration read of 304.2 ms set the threshold under the
82 ms cluster, and the search stopped at 256 sectors, as the paragraph at the
head of this section says.

**THE FOUR-RUN CONTROL, which is what the missing rows were hiding.** Sessions
09-10, 09-11, 09-15 and 09-15b calibrated `miss_cost` at **363.2, 362.5, 362.6
and 362.7 ms** — a spread of **0.7 ms**, as close to one calibration as a
mechanical drive gets. Their *classified* reads split into two tight clusters,
**61.7–61.9 ms** and **81.6–82.0 ms**, giving margins of **68%** and **90%**.

**So the margin's variance does not come from the calibration.** Hold
`miss_cost` fixed to within a fifth of a percent and the verdict still lands in
one of two places 22 points apart. This was previously argued from the source —
`last_hit_us` is overwritten on every hit, so the figure printed is the re-read
after the longest forward run the search performed — and it is now measured over
four runs rather than inferred from two.

**And the closest call was in a row that had been left out.** 2026-09-05 sits at
**95% of its threshold**. A `CACHE_HIT_RATIO` of 3.8 instead of 4 would have
stopped that search, at a run length with no physical meaning — so the constant
does not merely swing the answer by a factor of sixteen on its third significant
figure, it comes within five percent of swinging it on noise. **The table was
understating its own case.**

Evidence: `docs/rig-*/session/transcript.txt`, one per row: this said *"all
eight"* from the day the table held eight until 2026-10-05, when it held
seventeen, and the test below checks the rows rather than the count. The
transcripts are on the `evidence` branch since HR-2's move; re-derive with
`tools/evidence.py fetch`, then `tools/evidence.py cat
docs/rig-<row>/session/transcript.txt | grep "Cache probe:"` per row — and note that
`cached read` must be matched with a guard, because **`uncached` contains
`cached`**: the first derivation of this table read the same number into both
columns and produced a margin of exactly 400% on every row, which is what a
pattern that nearly matches looks like when it is wrong in a plausible way.

The gap is structural rather than noise, and it changes the fix. `last_hit_us`
is overwritten on every hit, so the figure printed is the re-read after the
last run that hit: in the first sixteen rows the **2048-sector** forward run,
the longest backseek the search ever performs, and in the seventeenth the
128-sector one. The
2.22 ms figure came from a 1-sector run. **They were never the same
measurement**, and the earlier prediction compared them as though they were.

**So the fix is not "arithmetic", as this section previously claimed.** One
corrected `miss_cost` constant cannot be right at both ends: the test read's
cost grows with the run length — a backseek of 1 sector at the start, 2048 at
the ceiling — while the calibration is a single fixed full-stroke figure. The
comparison needs a baseline that **tracks the run length**, or the search must
seek away by a comparable distance before each timed re-read so that one
baseline is valid throughout. Which of those is right is not settled.

**The margin column is why retuning `CACHE_HIT_RATIO` is not the fix either.**
The `ddc1e8c` row sits at **90%** of its threshold: a ratio of 3.5 instead of 4
would have stopped that search, at a run length with no physical meaning. A
constant that swings the answer by a factor of sixteen on its third significant
figure is not calibrated, it is coincidental.

**Still deliberately not fixed, and now for a better-evidenced reason:** the
shape of the correct fix changed the moment the magnitude arrived, which is
precisely what shipping the "arithmetic" version on 2026-08-13 would have got
wrong. The evidence clause was added first so this could be seen rather than
argued, and it worked.

**Believe `cd-paranoia -A` — 137 sectors, then 140 — not our figure.** Note that
the reference moves between its own runs, which caps how precisely any of this
can ever be stated.

**Raising `PROBE_MAX_SECTORS` is not the fix and never was.** The search is
stopped by the comparison, not by the limit; raising the limit moves the number
the probe reports and changes nothing about whether it is right. Recorded
because the question keeps arising from the `search ceiling reached` wording,
which is accurate and reads like a complaint about the ceiling.

## Open, ours, and NOT solvable here — no drive in this environment

**The list of what needs a drive is `docs/OPEN-ITEMS.md`, *Needs a drive*.** On
2026-11-16 it replaced this file's table, `CLAUDE.md`'s and the list in
`STATUS-OPEN hardware-unverified`, which disagreed. This file's table, as it
stood, moved to `docs/history/KNOWN-ISSUES-2026-11-16.md`.

The six remaining `TODO`s in `src/pregap.c` are upstream's, carried with the
feature from upstream pull request 115, and are open questions rather than known defects: whether
libcdio can report a first track other than 1, whether `track_number - 1` is
always safe, whether the Q fields are always BCD, whether a cache defeat is
ever needed, finer error handling, and whether the macOS path can be
restored (it needs `cdio_get_device_fd()`, which is not in libcdio 2.1.0 —
verified against the installed headers *and* the `.so` export table).

---

## Open, joint — belongs to the seam, not to one side

### The four shared documents: three known gaps, for a version both sides ship

**What is left of the table of every known defect in the four shared
documents.** Rows 1 to 12 and 16 were fixed, in round 25 (`PROTOCOL.md` v6,
`OWNERSHIP.md` v3, `seam-rules.md` v6), round 30 (`seam-commands.md`) and v8
(`5cadca3b`), and the whole table, as it stood, moved to
`docs/history/KNOWN-ISSUES-2026-11-16.md` on 2026-11-16. Rows 13 to 15 are
gaps in the spec, not false statements, and none is fixed through v9: the
change lists of v6 to v9 (`PROTOCOL.md` §14 to §17) name none of them, and the
body text was not re-read for this note. None can be fixed from one side
(`OWNERSHIP.md` §4); they are for the shared-documents version proposed for
round 41 (`docs/OPEN-ITEMS.md` R41-5). **v12 settles all three** (its §20:
row 13 by §5b step 5 with C50 and C51, row 14 by §5's version and pin rows,
row 15 by the wordings of Platterpus's round 30 lap 6 S23). It is in our tree
from round 44 lap 7 and in theirs from their filing of that lap; the rows leave
this file once it is byte-identical in both.

| # | file | what it says | what is true | detail |
|---|---|---|---|---|
| 13 | `PROTOCOL.md` §5b, rows C39–C40 | step 2 cross-checks the closing file's transcription of the PEER's verdict against the lap its source names | **nothing asks a gate to check the peer's transcription of ITS OWN verdict**, so the two gates can split on one record. Rehearsed 2026-09-28 on copies of our record (control X-c3): our lap 6 `GO`, their lap 7 `GO`, released, at protocol 6, but transcribing our lap 6 as `OPEN`. **Our gate closes the round** on their lap 7 by step 3. **Theirs refuses it**: their closing file is their lap 7, its source names our lap 6, and the values disagree (`platterpus@785925a:scripts/handshake.py:2438-2447`, *"the transcription disagrees with its source"*). Their gate makes them correct their own file, so the split closes itself once they do; until then ours says CLOSED and theirs does not | found by a control in the round-28 close rehearsal, not by a real record. **For round 29, not round 28**: the candidate row is that a gate refuses when the newest peer lap's source names one of the gate's own laps and its `HANDSHAKE-PEER-VERDICT` disagrees with that lap's `HANDSHAKE-VERDICT` |
| 14 | `PROTOCOL.md` §5, `HANDSHAKE-OUR-VERSION` / `HANDSHAKE-PEER-VERSION` | *"which two programs agreed"* | **the two closing files of round 28 name different Platterpus builds as the party.** Our lap 8 names the build that was tested, `platterpus 0.6.61` at `59f4c00`. Their lap 9 names its own current release, `platterpus 0.6.62` at `9e96fa0` (their `v0.6.62` tag), while its `HANDSHAKE-APP-VERSION` and `HANDSHAKE-TESTED` say 0.6.61. Both are defensible readings. Neither gate cross-checks the two files, so one closed round quotes two different agreements | found 2026-09-28 filing their round 28 lap 9. For round 29: say whether the field names the build under test or the build declaring the verdict |
| 15 | `PROTOCOL.md` v7 and `seam-rules.md` v7 | nine wording items | each is a sentence v7 leaves imprecise, none a false rule: `HANDSHAKE-NEXT-LAP` with two grammars (§3, C46); R9 keeping the sentence §15 calls misleading; R8 point 2's unscoped *"the consumer follows a build on beta"*; §6d asking for the pair newest at the run's end where D3 checks only its start; a mid-round hotfix reading as a pin move against R4; §15 saying one v6 item was withdrawn; §6c's *"opens with"* and undefined `<owner>`; and five smaller | Platterpus's round 30 lap 6 S23, which gives each with its v7 line numbers at `09f39bc`. **R8 point 2's item is gone**: v8's E3 rewrote that point (`5cadca3b`); the others were not re-read against v8 or v9 |

### A superseded track's read time: carried since `.27`, and a superseded track's log is filed

**Closed 2026-11-25 (US-5): one is filed, from a drive, on `.35`.** Round 42's first Full acceptance run, repeat rip 1 (`docs/rig-2026-11-23-1280aa4/`, evidence `fa045e5`): Platterpus's securing pass replaced track 3. Their record says `replaced: true`, `kept_read: securing_pass`. The replacing read's own `Kept read began:    2026-11-24T03:07:14Z` is in the securing pass's log, filed beside it (`.platterpus-securing-pass.txt:115`), and their record embeds that log. The first pass had read track 3 at `02:47:25Z`. The record of the history below stands.

Our album log gives each track a `creation_time` describing the **first pass**.
Platterpus's addendum supersedes that track and carries **no timestamp at all**.
So for any re-read track, the only time on record belongs to audio that is no
longer on disk.

The datum is not missing, only uncarried — their re-read is a cyanrip invocation
and writes its own `creation_time`. Asked as round 8 `J14`. **Unrecoverable
after the fact**, which is why it is asked at all: a read time is not derivable
a month later from anything on disk.

**A CLAIM THAT THIS HAPPENED ON 2026-09-22 STOOD HERE AND WAS FALSE.** It read
that tracks 3 and 5 were superseded by an automatic re-rip whose log reached
neither project. Platterpus refuted it in round 23 lap 2 §A and the refutation
was verified rather than accepted: the session's own report carries
`retried_tracks: [{track 3, converged false, replaced false}, {track 5, ...}]`,
and a swap happens only on a **converged** re-read --
`platterpus@a0aed36:src/platterpus/workers/rip_worker.py:2705-2708`, read at
that SHA. Neither converged, nothing was swapped, the first pass's bytes are on
disk, and the album log describing them is the correct log. Their
`SupersededTrack` addendum exists (`:2673`) and was not due, so **its absence was
a correct negative** -- this file's own `none` versus `unknown (reason)` rule,
failed from the other direction.

**The cause was a filing decision.** The eight `.platterpus.json` records were
left out of `docs/rig-2026-09-22-2cce60d/` as the consumer's artifact, and then a
claim was made about a question one field in them answers. It is the second time
in four days that file has carried an answer nobody opened -- the 2026-09-19
bundle's `.log` showed no `-l` while its report showed `-l 3,5`. The one that
settles this is now filed at
`docs/rig-2026-09-22-2cce60d/rips/secure-reread.platterpus.json`.

**So this entry is still open and still ours, and the 2026-09-22 run is NOT
evidence for it.** It needs a case where a swap actually happened. Platterpus's
§E Q1 asks whether it stands on other evidence; it does -- round 8 `J14`, and the
2026-09-15b session, which filed a real `secure-reread.addendum.txt`. Their Q2
offers the sharper version: they will capture the discarded re-rip's log in their
own report, and would rather emit a marker we define than keep a private field.
**That is the round-24 item** -- not the superseded-timestamp complaint, but
whether our format grows a way to mark a superseded or abandoned read at all.

**Built for `.27`: the read time** (`5062bd5`). Our round 36 lap 4 S13 proposed,
and Platterpus's lap 3 S6 accepted as given, a track-block line directly below
`Elapsed:`, `    Kept read began:    2026-10-21T04:22:14Z`, the kept read's
start in UTC: the one read without `-Z`, and under `-Z` the newest read of the
spool kept. Marking a track superseded stays theirs, since only their second
invocation knows it supersedes; this gives the mark a time to stand on. The
line shipped in `.27`, released at `5aeefc4`, and the record's
`kept_read_began` is in `/11` since `bf010d72`, released in `.28`. This entry
closes when a superseded track's log is filed with it.

### A derived contract covers a surface's SHAPE and says nothing about its MEANING

Round 21's second breaking change — `Ripping errors:` now counting encoder
failures — **is invisible to a provider-contract diff by nature.** It changes no
format string, no message text, no exit code and no option; it changes what a
counted thing counts.

Platterpus measured it across the two contracts in their round-21 lap 2 §E:
**1 of 303** two-column format-string rows changed (the `Retry limit:` rename
only), **0 of 120** P5 message texts, **0 of 7** P5a, and one citation moved
(`diagnostics.c:572` → `:618`). A green argv-surface suite and a byte-clean
inventory regeneration say **nothing** about the semantic change.

`tools/gen-provider-contract.py` derives from format strings, the option table
and control flow, so there is no wording for it to notice. **The hazard is a
future round reading *"the contract diff was one line"* as *"nothing
happened"*** — which here would be exactly backwards. `CLAUDE.md` already states
the test as *"could the other side notice?"* rather than *"did I edit a
`cyanrip_log()` line"*; this is that rule with a measured example attached.

No mechanism is proposed yet, deliberately. R1 fixed round 21's conditions at
lap 1, and a semantic-change marker designed in a hurry would be a field nobody
can derive. It was left for round 22, and none of round 22's five laps filed
here mentions it. Protocol v6 deferred the marker to v7, v7 deferred it to v8
(*"Deferred to v8, not rejected"*), and v8 took nothing from that list; v9 is
v8 plus HR-2 and its clarifications, HR-2.1. Our round 32 lap 1 S29 asked for a draft for v9 and
Platterpus's lap 2 S22 said v9 would carry it, but v9 does not. No proposal is
open: nothing in this repository drafts the marker, and no `STATUS.md` line
tracks it.

---

## Known external bugs worked around here

Moved here from `CLAUDE.md` on 2026-10-21, word for word below this
paragraph, when that file was cut to its cap; `mmc_get_disctype()`'s bullet was
added on 2026-11-04 (`6a053feb`). These are defects in what we
link or run, not in our code; `tools/gen-dependency-map.py` reads each
bullet's bold lead into `docs/DEPENDENCIES.md` and `sbom.cdx.json`.

Record these rather than rediscovering them:

- **libcdio CDRDAO driver, relative `FILE` paths.** `lib/driver/image/cdrdao.c`
  computes the absolute path of a `.toc`'s `FILE` and then opens the *raw
  relative* one (`cdio_stdio_new(psz_field)` where it should pass
  `psz_filename`; `bincue.c` gets this right). A `.toc` therefore only loads
  when the process's working directory is the image's directory —
  `tests/rip_images.py` sets `cwd=` for exactly this.
- **libcdio-paranoia sniffs sample data to guess byte order.** `data_bigendianp()`
  votes on which interpretation looks more like audio. Real music votes
  correctly; a synthetic full-scale square wave is *smoother* byte-swapped, so
  it silently rips byte-reversed. Any synthetic test signal must be checked
  against its source bytes before conclusions are drawn from it.
- **Paranoia's cache model doubles as its read chunk size.** Setting it small
  enough to stop the backseek probe over-reading the leadout leaves the
  verification logic no overlap and it emits zeroes. On disc images the safe
  window measured 5-256 sectors; upstream ships 1. See the table in
  `cyanrip_main.c`.
- **`cdio_get_device_fd()` is not in libcdio 2.1.0.** Verified against the
  installed headers *and* the `.so` export table. Upstream PR #153's macOS
  sub-channel path calls it, which is why that PR's restructure is not carried
  and `pregap.c` keeps its copy-pasted-struct workaround.
- **libcdio does not distinguish "no CD-TEXT on disc" from "driver cannot read
  CD-TEXT".** `cdio_get_cdtext()` returns the same `NULL` for both. Report what
  was observed ("none reported by libcdio"), never the stronger claim.
- **EAC's `Pre-gap length` field is hundredths of a second, not CD frames.**
  Settled from a genuine EAC 1.8 log of the rig disc, which Platterpus opened
  and we cannot (round 7 lap 11 §B). Our `Pregap length: N frames` states its
  unit and is unaffected, but the two logs differ by design on every non-zero
  pregap and **that is not a defect in either**. The reasoning that made it look
  like one was sound and wrong: `0:00:01.96` cannot be a frame count, so we
  correctly inferred the field was not frames — and then had no artifact to say
  which of us matched EAC. Do not re-litigate this without opening an EAC log.
- **libcdio terminates the process from inside a library call.** Its default
  log handler `exit(EXIT_FAILURE)`s on `CDIO_LOG_ERROR` and `abort()`s on
  `CDIO_LOG_ASSERT`, printing straight to stderr. So `-d` on an unparseable CUE
  was a non-zero exit that cyanrip never saw and could not report the code of
  -- measured, not assumed: that run's diagnostics record read `exit_code:
  null`. `crip_cdio_log_handler()` now routes the message through ours first.
  **It must keep terminating**: libcdio's internal callers are written assuming
  `cdio_error()` does not return, so code after such a call runs in a state its
  author never intended it to reach.
- **libcdio-paranoia checks the per-frame retry limit only at multiples of 5.**
  `cdio_paranoia_read_limited()` tests `retry_count == max_retries` inside
  `if (retry_count % 5 == 0)` (`lib/paranoia/paranoia.c`, read at upstream
  `384f4da`). Any other limit is never matched, and on a sector that will not
  read the call does not return. Measured with one injected bad sector at the
  default level: `-r 3` hung past 90 s, and `-r 10` finished in a second.
  `crip_frame_retry_limit()` rounds up (minimum 5) and the `Retry limit:` line
  says both numbers when they differ. **The whole-track `-Z` ceiling is ours
  and keeps the value as given.**
- **And with paranoia disabled (`-P 0`), an unreadable sector never returned
  at any retry limit.** In disable mode every block read starts with
  `paranoia_resetall()`, so a block in which nothing reads leaves the root
  empty, and the skip then writes its zero frame at word 0 instead of at the
  cursor; the next read resets the root again. Measured at `-r 10` and `-r 1`,
  and traced 2026-10-05. **Worked around for `.20`** without leaving paranoia's
  read path: at level 0 the cdda layer's public `read_audio` hook is wrapped
  (`crip_read_audio_salvaging()`), so a short request is completed one sector
  at a time and only an unreadable sector is zeroed. Reads that succeed are
  untouched, so the counters and the golden reference do not move. Bypassing
  paranoia at level 0 was rejected, because every image scenario runs at
  `-P 0` and the counters it would have emptied are the ones the suite checks.
  Platterpus never passes `-P`.
- **genopt prints its own errors unless you take them.** `GEN_OPT_LOG` is
  documented in `genopt.h` and cyanrip did not define it, so every
  argument-parsing failure went to stdout via `vprintf` and reached no logfile
  and no record. That includes the exact message that once read to a consumer
  as "cyanrip is not installed".
- **libcdio's `mmc_get_disctype()` never reads the profile list's last
  descriptor, and answers `0xffff` when it finds nothing.** It sets the result
  to `CDIO_MMC_FEATURE_PROF_NON_CONFORM` before its search, starts at `p + 4`
  and stops at `p + profiles_list_length`, and returns success either way; the
  bound is the one it was added with in 2010 (libcdio `2d3b7d28`) and is the
  same at 2.1.1, 2.3.0, 2.4.0 and master `68ea374`. A BD drive lists CD-ROM
  last, so every `.26` log on the rig's drive read `Recordable: unknown
  (profile 0xffff is not a CD profile)`. Since `.27` cyanrip sends the same GET
  CONFIGURATION and takes the current profile from the reply's feature header,
  bytes 6 and 7 (`crip_current_profile_parse()`, `src/drive_caps.c`;
  `tests/drivecaps.c`). The entry it closed is in
  `docs/history/KNOWN-ISSUES-2026-11-04.md`.
- **libcdio's Linux driver leaks the name it makes up for a failed command
  it has no name for.** When `CDROM_SEND_PACKET` fails, `run_mmc_cmd_linux()`
  passes `mmc_cmd2str(opcode)` to `cdio_info()` (`lib/driver/gnu_linux.c:1263`
  at 2.1.0, `:1305` at 2.2.0 and 2.3.0), which evaluates it at every log
  level, and for an opcode outside its table `mmc_cmd2str()` returns
  `strdup("Unknown 0x4d")`, which nothing frees (`lib/driver/mmc/mmc.c:254`
  at 2.1.0, 2.2.0, 2.3.0 and `master` as read on 2026-12-08). LOG SENSE, 4Dh,
  is outside the table. `.38` as first built asked it of every device, and the
  sanitizer job's black-box sweep caught it on `-d /dev/null -I` and
  `-d /dev/zero -I`: 26 bytes in 2 allocations, the open's two refusals.
  Since the fix (`crip_read_drive_state()`, `src/cyanrip_main.c`), LOG SENSE
  goes only to a device that answered INQUIRY, as the vendor query already
  did, and its two record fields are null where it was not asked
  (`sc_drive_state_at_exit`). Not measured: a drive that answers INQUIRY and
  refuses LOG SENSE should fail the same ioctl and lose 13 bytes a refusal,
  four a run at most, which changes no output. Not reported to libcdio.
