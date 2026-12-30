# Known issues — cyanrip fork

**What this is.** Every defect and gap in *our own* code and tools that we know
about and have not fixed, with the evidence for each and an honest status.
**The one list of every open item, of every kind, is `docs/OPEN-ITEMS.md`**, and
each defect here is a row there but four, whose rows closed as decided or as not
reachable on this rig while the behaviour stayed: track 9's pregap (HW-6),
`-H`'s 6.02 dB (US-3), the suite timeouts (US-4) and a contract's meaning
(US-6). Each says where and when its row closed, and stays here as the record
of what is not fixed. This file keeps what a row points to. Assembled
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
message, fixed in `.37`, moved to `docs/history/KNOWN-ISSUES-2026-12-03.md`.
On 2026-12-09, four closed items that the docs audit of 2026-12-05 found
under *Open* moved to `docs/history/KNOWN-ISSUES-2026-12-05.md`. The cache probe's section stays here although its defect is fixed, because its
table gains a row with every run on a drive, and
`cache_table_matches_the_transcripts` reads it from this file.

**Rules for this file.** An item leaves only when it is fixed and a test holds
it, or when it is shown never to have been real, and it leaves to a dated file
under `docs/history/`. An item that turns out to be
someone else's is moved, not deleted, with a note saying where. Nothing here may
say "probably" without saying what would settle it.

---

## Open, ours, and solvable

### One unreadable sector at the start of a track, and the whole disc is ripped byte-reversed (US-96, fixed in `.42`, released 2026-12-29)

**Found 2026-12-28, on a disc image with one sector made to fail, and on no drive.** With the
first sector of track 2 unreadable, `.41` ripped track 1, in which nothing was wrong, with each
of its 600 sectors byte-reversed, which plays as noise. The log does not call it a good rip:
it counts ripping errors and exits 1, and AccurateRip would match none of it.

**The cause is a guess the library gives up.** libcdio-paranoia guesses a drive's byte order as
it opens the disc, from the first five sectors of the audio tracks (`data_bigendianp()`,
`lib/cdda_interface/common_interface.c`). Where it cannot read one of them it says -1, and
`cdio_cddap_read_timed()` swaps what is not the host's order, so on a PC an unknown order is
swapped. It also asks for those sectors again before every read, which is where most of the
refused reads and most of the errors counted come from. A `/dev/sr0` opens by the same way
(`cddap_init_drive()`). The code is the same in 10.2+2.0.2, which our owner's computer has, and
on the library's master.

**What it takes on a drive** is a sector the drive refuses outright among the first five of a
track. No log on file shows one. Most damage a drive reads through, and returns something for.

**The fix** takes an order the library could not guess as the one the CD standard gives, low byte
first, as `ctx->drive->bigendianp` in `cyanrip_ctx_init()`. An order it did guess is left alone.
`sc_bad_sector_byte_order()` compares the audio with the image it came from.

### One unreadable sector at the start of a track, and the rip does not move on (US-94, fixed in `.42`, released 2026-12-29)

**Found the same day, the same way,** when our owner asked whether a fix's tests look for its
family as well as for itself. `tests/badsector.c` had only ever failed a sector in the middle of
a track, which costs 345 refused reads and 1.3 s. With the bad sector among a track's first
three, `.41` had not ended after 70 s, at LSN 600, 1800 and 12000 alike; over eleven positions
and ten sets of options, 14 cases of 31 did not end. One SIGTERM does not end it, since a stop is looked
for between frames and the frame never comes back; a second does. `-P 0` is not affected. **With the
disc's own first sector unreadable `.41` crashed.**

**The cause is where libcdio-paranoia fills in.** Each track, and each pass of `-Z`, starts with
a seek, which empties the audio paranoia has verified (its root). If the frame asked for then
cannot be placed within the retry limit, `verify_skip_case()` writes silence after the end of the
root, and takes the end of an empty one as the start of the disc (`lib/paranoia/paranoia.c:2411`,
the same in 10.2+2.0.1, 2.0.2 and on master). It adds two sectors a time, with the whole retry limit before each, until
it reaches the frame: by that reading 6,000 rounds at LSN 12000. At the start of the disc it takes a block
it has read as the root instead and copies half of it (`:2466`, fixed on master), and what follows
reads past the end. The `-P 0` hang under *Known external bugs* is the same line, met another way.

**What it takes on a drive** is a sector it refuses among a track's first few, or a drive that
stops answering between tracks without saying that the disc is gone. No log on file shows either:
of 2,036 filed logs, 10 name a sector that could not be read, and none within 10,000 sectors after
the start of a track.

**The fix** steps out of the read before the library fills in, since it calls back first and with a
position only an empty root gives, reads the frame once by itself, counts it as read with an error,
and seeks for the next (`status_cb()`, `crip_read_frame_unplaced()`). `sc_bad_sector_places()` holds
eleven places, on the settings an image gets and on a drive's, and six sets of options: each rip ends,
and what differs from the image is silence, at the bad sector and beside it.

### One bad sector takes up to nine good ones with it (US-97, fixed for `.43`, not released)

**Measured 2026-12-28, on a disc image taken for a drive, and on no drive.** One sector in the middle of
a track was made to fail, and ten came out as silence: it and the nine after it, each of which reads. A
build of upstream's `648b1dd` gives ten too. The log counts 4 errors (3 frame reads with errors, 1 paranoia
skip), so it says that audio was lost and not how much, about 0.13 s. On the smaller block an image
gets it is three, and at `-P 1`, which verifies nothing, 21 to 27.

**The cause, as we read the library, is the size of its skip:** it fills in two sectors a time after what it
has verified, and it verifies past a frame before it hands the frame back. Nothing asks for the good
sectors by themselves. US-94's fix does, for the one frame it steps out for.

**The fix:** the library tells its caller where it skips and which of its reads failed, so the places whose
silence may be its own are known. Each such frame is read once more by itself, without the library
(`crip_fill_silence()`, `src/cyanrip_main.c`). Only zeros that no two reads of the disc gave are replaced, and only
where the rest of the frame agrees with what the library had. A track that needed it says so, and nothing
else about the errors changes:

```text
    Filled in:   10 frames read without paranoia: 9 used, unverified; 1 not filled
```

*Not filled* is a frame the drive did not give, or gave with audio that does not fit what the library had of
it. It keeps the library's silence and can hold audio beside it, so the line does not call it silent: until
2026-12-29 it did, and `.43`'s reader found frames counted so that held most of their audio, on an image whose
reads were moved about by up to 150 samples: 1,048 words of 1,176 in one of eight such rips run again here.

- **Measured on the same image:** one bad sector now costs that sector and nothing else, at eleven places in a
  disc, at both block sizes and at `-P 1`, `-P 2`, `-r 3` and `-Z 2` (`sc_bad_sector_places()`).
- **Not verified:** the audio it gives back was read once, and the line says so.
- **What it costs where sectors stay bad:** the library that reads for it asks a drive nine times for a sector it
  will not give. So after eight in a row that stayed bad, each more is asked for once, until one reads: over a
  hundred bad sectors in a row that makes 1,750 failed reads and not 2,620, where `.42` makes 1,720 on the same
  disc. And near the start of a disc, where every read of the library's begins at the same sector, one bad
  sector costs more: 548 failed reads and 14 counted errors at sector 5, against 205 and 4 in `.42`, which
  lost eight good sectors there where this loses none.
- **What its first form did, in no release:** it read a frame again wherever a read had failed over a zero, and
  took what came. A bad sector in a silence, which reads as noise when it reads, put its noise there in 12 of 40
  imitated rips; and a frame of music with one silent sample, that the library had verified, was `not filled` when
  the one read more failed. `.43`'s second reader found both on 2026-12-29. Each read that succeeds is now
  remembered by where it was silent, a zero is the disc's once two of them gave it, and where the disc has been
  silent for 1,024 words before, what replaces the library's silence has to come twice, with the drive's cache
  emptied between (`sc_silence_a_read_gave()`). The third reader found the cure's own first form, in no release
  either, content with one read for both: a sector of sound that a drive once gave as silence and then refused was
  lost under `read with no error reported`, and after one bad spot in a track, noise got into its later silences. With a cache of 800 sectors
  imitated, nine bad sectors in a silence left noise in 36 of 40 rips without the emptying read and in none
  with it. With one of 1,200, as large as the library takes it to be, a single bad sector left noise in 2 of 40, and
  in as many with `.42`: there the library's own two reads agree on what the cache gives. No drive's was tried. The fourth reader found two
  more: one frame of noise that the library let by was taken for the end of the silence, so of a hundred bad sectors
  after it up to 67 came in as noise on one read each, where `.42` has one; and under `-Z` a sector that gave silence
  for its sound once in each of two reads was believed, under `0 not filled`. Audio that nothing verified no longer ends
  a silence, and each read of `-Z` starts its count anew. **The fifth reader found four faults in these cures,** in no
  release and fixed the same day:
  - Audio had to come twice *the same* to end a silence. A drive whose reads move about never gives that, so one bad
    sector at the end of a silence had the music after it written as silence, up to 267 frames; `.42` loses nine there.
    Now the same audio some samples off will do, or most of it in a worn sector. In 86 such rips 2 good frames were
    lost, for 659 in `.42`.
  - Bad sectors that begin less than 1,024 words into a silence had their noise taken on one read: 107 frames of it in
    fifteen rips, for 2 in `.42`. Now it gets in no oftener than in `.42`: 24 frames in 116 rips, for 245.
  - A frame that did come twice still did not end the silence, so the next had to as well: of thirty sectors that refuse
    85 reads in a hundred, from the end of a silence on, 826 frames were lost in 73 rips, where `.42` loses 2,335. Now it
    is 801 in 120 rips, where `.42` loses 3,855.
  - At `-P 1` an undamaged disc image could end at exit 1, for a frame that the library did not place and the image gave.
- **What is left:** where the only read of a sector that succeeds gives silence for sound, it is believed, and not
  counted. With one dead sector beside another whose first read is muted, 21 of 56 pairs lost the second so, taken for
  a drive, and 49 in `.42`. And noise that the library itself takes after a second skip in a track, from a read it did
  not verify, stays: the same sector has it in `.42`. A bad sector in a silence that comes back twice as the same steady
  level is believed, oftener than in `.42`: 720 frames in 132 imitated rips, for 429.
- **Not tried on a drive:** a scratched disc is the test, `docs/OPEN-ITEMS.md`'s *Needs a drive*.

### One bad sector in a silence moves the music after it (US-113, fixed for `.43`, not released)

**Found 2026-12-29 by the fresh reader of `.43`'s code and measured again here the same day,** on disc images, as
an image and taken for a drive, and on no drive. It needs a sector the drive will not give, in or near a silence.
Every build so far does it at the default `-P 3`, and so does a build of upstream's `648b1dd`.
- **Taken for a drive, the next track is out of place from its first sample to its last, and the log calls it
  clean.** One bad sector in the silence that ends track 3: track 4, which has no bad sector, came out 128 samples off
  under `Track 4 read with no error reported.`, and 256 on another disc. The exit is 1, for the track with the bad
  sector. Of 576 bad sectors tried in the
  silences of twelve discs laid out at random, 17 did it, on 8 of the 12.
- **As an image, the rest of the same track moves,** by 3,840 samples in one case. Of 60 bad sectors tried on a disc
  of one track, 46 did it. The track says `read with errors`, and its paranoia counts show skips and drifts.
- **At `-P 1` it takes no bad sector.** 711 good sectors of 1,460 came out of place on an undamaged disc of ours
  taken for a drive.

**The cause, read in the library's source and traced here, is a drift it teaches itself.** Where the audio will not
verify it puts in silence and goes on after it, takes the difference between that and what the drive gives next
for a drift of the drive's, and adds it to the place of every block it reads from then on
(`dyndrift`, `lib/paranoia/overlap.c:150` and `paranoia.c:2887` at 10.2+2.0.1). In a silence nothing contradicts the
new place. A seek empties what it has read and keeps the drift, so the next track starts from the wrong place.

**The fix** (`crip_place_lost`, `src/cyanrip_main.c`): once a drift is reported after a skip, the library's audio is
taken only up to the first skip, which it had verified. From there each frame is read by itself until the drive
gives one, and the library is started afresh after it. After any skip it is started afresh at the next seek. A drift
with no skip before it is left alone, since a drive can really drift. `sc_place_kept_after_a_skip()` holds 28
places and settings.
- **Measured:** none of the 576 moves anything, and of 1,224 more rips with one bad sector at `-P 2` and `-P 3`, as an
  image and as a drive, none has a good sector out of place, where 126 of 1,224 had.
- **A second gap closed with it:** a bad sector inside a silence came back as zeros with no `Filled in:` line, since
  the library takes up to 32 sectors between two silences it has verified for silence too, read or not
  (`i_silence_match()`, `lib/paranoia/paranoia.c`). Each that no read gave is counted now. This entry said until
  later the same day that two failed reads verify each other there, which they cannot: the library marks what
  it did not read and matches nothing with it.
- **A drive whose reads move about** was imitated by up to 30 and 100 samples, 60 rips each with the same damage: 675
  and 607 changes of place inside a track, where the build before had 789 and 737.
- **What is left:** at `-P 1`, where nothing is verified, a drive's audio can still be out of place with or without
  damage. Since US-118's fix it is seldom so: on 24 undamaged discs drawn at random one good sector was wrong, in a track
  `read with errors`, where `.42` had 2,897. An image's is right.
- **And a pure tone, at any level,** can still be put out of place by a bad sector with no skip and no drift reported,
  since it matches itself at each period. No music was found to do it.
- **Not tried on a drive.** Our owner's drive has refused no read inside a disc in 2,440 filed records; its damaged
  disc comes back different at each read instead. That was imitated here without finding a sector out of place, until the
  same evening, when it was found (US-118, sectors that read two ways).

### A track pays for the one before it, and a silence can hide a lost place (US-116, US-117, US-118, fixed for `.43`, not released)

**Found 2026-12-29 by the fourth reader of `.43`'s code and measured again here the same day,** on disc images taken for
a drive, and on no drive. `.42` does all three, and every build before it has the same code. Each is
libcdio-paranoia's, read at 10.2+2.0.2 and called the same way by upstream's program, which did all three on a build
of its `648b1dd` that day (upstream reports 58 and 59).
- **A clean track loses music to a bad sector in the track before it (US-116).** A seek empties what the library has
  verified and keeps the blocks it has read, the zeros of a failed read among them. With one dead sector in the
  silence that ends track 2, the first four sectors of track 3 came out wrong, music of theirs silent, under `Track 3
  read with no error reported.` Of 735 such discs the reader tried, 10 did it.
- **The program can crash at the start of a track (US-117)** in a drive whose reads move about. The seek keeps what the
  library has learned of the drift as well, and reports it from a block that the seek has freed
  (`offset_adjust_settings()`, `lib/paranoia/overlap.c:149`). In 12 of 60 imitated rips with reads moved by up to 60
  samples it ended on a segfault, its log cut off.
- **The audio after a silence can be that of another place, with no error at all (US-118).** Where a read fails near a
  silence, the library can take the zeros it put in for that read for the silence, and go on with the audio after
  them. In one rip 208 sectors, to the end of the track, came 14,481 samples early under `read with no error reported`,
  `Ripping errors: 0` and exit 0, and with `-Z 2` each read agreed on it. Of 197 imitated discs with sectors
  that refuse most reads beside a silence, `.42` put other audio in 33. The build before this fix did it in 4 of 368 of the
  reader's.

**The fixes** (`src/cyanrip_main.c`). A seek starts the library afresh once it has reported anything a clean read does not
(`crip_seek()`), and always for the next read of `-Z`: until then two reads of a short track could agree because the second
had been compared with the first, and not with the disc. And what the library hands over is compared with what the
drive itself gave for that sector (`crip_given_denies()`): audio where each read that succeeded gave silence, or the
other way round, is not from there, and the frame is read by itself. **That was not enough** (the fifth reader): it cannot
tell one stretch of music from another. With a dead sector in a silence, 123 frames after it came 1,408 samples early, and
113 came 15 samples off, at the default level too, in `.42` as well and in the build before this fix.

**And it needs no refused read.** Three sectors at the end of a silence that read two ways, in turns, had the 152 sectors
after them out of place; so had four sectors of music that are silent at half their reads, and so, oftenest, do sectors that
come back as other music at some reads. Taken for a drive, `.42` did the first in 3 of 168 imitated discs, the second in 6 of
168 and the third in 192 of 307, 32,637 good sectors in all, and the log counted errors without a word that the rest was
wrong.

So what the drive gave is now remembered for the last 4,096 sectors read, for each word a mark for every value that any
read of it had. What the library hands over is made of those, however worn the sector is and however much its reads differ, or
it is not from there, and then the frame is read by itself (`crip_given_denies()`). A drive whose reads move about gives a word
at more than one place, and is told by the majority of its re-reads; there the frame has to be other audio some samples off
too (`crip_frame_alike()`). `sc_place_over_seeks_and_silences()` holds forty-one cases, each found by trying many, and `.42` fails
twenty-nine of them.

**The first forms of this comparison cost too much** (the fifth reader again, before any release). Against the last read alone,
a stretch of six hundred worn sectors cost 116,248 sectors read, where `.42` reads 6,773. Now it is 6,773 too.

- **Measured:** none of 240 discs like the first, none of 40 rips like the second and none of 202 like the third is wrong
  now.
- **Measured again on the last build,** each set of discs new: of 667 small ones made round short silences with a sector in
  or beside one that never reads, and of 256 with sectors that refuse most reads there, none has a sample from another
  place. Music of loops that repeat sample for sample, damaged: 1 good sector wrong in 199 rips, where `.42` has 17,355. And
  in the 307 rips with sectors that come back as other music, 3 good sectors.
- **What it costs:** on a clean disc in a drive that reads where it is asked, nothing, read once. Under `-Z` a track of 20
  seconds is read half as much again, and one of a minute or more no more than before. In a drive whose reads move about a
  whole disc in one track costs none more, one of many short tracks 1.6 times the sectors of `.42`, and damaged ones some
  1.3 times. A worn stretch costs exactly the reads it did, and so do sectors that are silent at some of theirs: our owner's
  damaged disc had 13,966 skips in a rip and no failed read. Scratches in music that the drive refuses in part, 255 rips of
  them, took 5 in a hundred more sectors and a third more refused reads, 49,485 for 36,796; 925 sectors of music were lost in
  them, where `.42` lost or misplaced 2,789. Sectors that come back as other music cost twice the reads, and that is the
  work of putting back what `.42` gets wrong.
- **What is left:** a drive that gives silence for what it cannot read, and says nothing, can still lose sectors under `read
  with no error reported`. And at `-P 1` on what is taken for a drive nothing verifies the place, as before.
- **Three faults of the library's own are as they were,** and any build can meet them on a damaged disc (*Known external
  bugs worked around here*, its first three): a null pointer within the first sectors of a disc; a read outside its buffers, which about once in a hundred rips of music that
  repeats itself exactly ends the program, `.42` and `.43` alike; and at `-P 1` a loop that no stop ends but a kill.
- **Not tried on a drive.** Our owner's has refused no read inside a disc in 2,440 filed records.


### Two faults of `-P 1` at the ends of a disc (US-110, US-111, fixed for `.43`, not released)

**Found 2026-12-28 by `.42`'s second reader and measured again here on 2026-12-29,** on a disc image of three
tracks of 1,500 frames, as an image and taken for a drive, and on no drive. `-P 1` is not the default, and
`.41` does both.
- **Near the end, an error is not counted.** Sector 4495 of 4500 unreadable: seven frames came out silent, six of
  them good on the disc, under `Track 3 read with no error reported.`, `Ripping errors: 0` and exit 0. The
  paranoia counts show `READERR: 1`. Sector 4498 is the same on an image, and on what is taken for a drive it is
  counted and exits 1.
- **Near the start of an image, audio moves.** With sector 3 unreadable, track 1 came out silent and all of
  track 2 out of place; with sector 5, tracks 2 and 3. The log counts 3,799 and 802 errors and the exit is 1.
  `.41` did not end within 20 s on either. Taken for a drive, the damage stayed within the first 30 frames of this
  image, and not of others: US-113, above.

At `-P 2` and above, neither was seen at the same places.

**The cause of the second is paranoia's record of drift.** At `-P 1` it verifies nothing, so after its own silence it
goes on from where that ended, takes the difference for a drift of the drive's, and keeps it: a seek empties
what it has read and not what it has learned. It is US-113's cause, and has its fix, which at `-P 1` takes a skip
alone for a lost place; and in an image, where a frame is where it says it is, each is compared with the image
there. And a frame that will not read by itself either is an error, where
the library reported none for the track. `sc_bad_sector_places()` holds eight more places at `-P 1`, as an image and
taken for a drive: the bad sector alone is lost, and it is counted.

This entry said until 2026-12-29 that what is left at a drive's settings is one or two good frames about 24 past the
bad one. That was three sectors of one image. On others it was whole tracks, which US-113's fix ends.

### A stop waits minutes for a frame that will not verify (US-115, fixed for `.43`, not released)

**Found 2026-12-29 by `.43`'s second reader and measured again here the same day,** on disc images taken for a drive,
and on no drive. A stop, whether a signal or `--stop-track-file`, was looked for between frames alone, and the
library that verifies retries the frame in hand. Where a sector does not read, that ends within a second. Where it
reads, and differently each time, as our owner's damaged disc does, it can take minutes: the rip ended about 280 s
after its SIGTERM in the reader's run, on `.42` and on this branch, and 42 s after it in ours. Upstream's `648b1dd`
takes 41 s from a Ctrl-C on the same disc.

**The fix** (`crip_stop_in_frame()`, `src/cyanrip_main.c`): once a stop is asked for, each further read of the frame in
hand is refused without asking the drive, the way a drive with no disc refuses it, which the library gives up on at
once. The loop then stops as it did between frames, and what was not read counts as no error.
- **Measured:** under a second, on the same disc, by SIGTERM at `-P 2` and `-P 3` and under `-Z 2`, by
  `--stop-track-file`, and in `-f`'s search (`sc_stop_within_a_frame()`, all but the last).
- **What it does not shorten:** the one command the drive is answering when the stop comes. No program can.
- **Not tried on a drive.** On ours, on 2026-12-19, `--stop-track-file` ended a read of the damaged disc 5.7 s after it
  was asked, when a frame it had held for 20 s came back (`docs/rig-2026-12-19-b01dfff/`, point 3).

### A sudden kill loses every track already ripped (US-102, fixed in `.42`, released 2026-12-29)

**Found 2026-12-28 by our owner's session that keeps the skills, and measured again here the same day,
on a disc image and on no drive.** A rip of four tracks was killed with SIGKILL in its fourth, with three
reported read. All four files were 0 bytes. With `-K` the three were whole, and played. A stop by SIGTERM
(exit 143) and a disc that goes (exit 74) each kept the three. So it took what cyanrip cannot catch:
SIGKILL, a crash, or the power.

**The cause was by design, and is upstream's too.** The ReplayGain tags of an album are known only when its
last track is read, so with them on, which is the default, each track's audio stayed in memory and every
file was written at the end (`separate_writeout`). AcoustID does the same.

**The fix, on our owner's word that it go in `.42`** (Platterpus's round 48 lap 8 S10 to S12): each track's
file is written as soon as its track is ripped, with the tags known by then, and again at the end with all of
them (`crip_write_final()`, `src/cyanrip_encode.c`). The second is written whole beside the first, as
`cyanrip-trackNN-XXXXXXXX.<extension>.part`, one at a time, and takes its name in one step, so no moment of that
step is without a whole file. It begins only when every finished track is whole on the disk. The eight characters
are chosen at random, and the file has the owner and mode of the one it replaces.
- **What a kill costs now:** the track being read, and one still being written if it comes in the moment after
  a track ends. `sc_killed_rip_keeps_tracks()` kills a rip in its last track, and
  `sc_killed_last_step_keeps_tracks()` kills it at six places in the step at the end.
- **What is the same:** the names, the audio, the tags and the exit codes, compared with the build before it in
  all thirteen formats, for a whole rip, one stopped by SIGTERM and one whose disc goes, with and without `-K`.
- **What is new:** the closing block's `Final tags:` line, which says how many files have the tags of the end, of
  those that can hold them; a failure of the last step alone, which leaves the file whole, is named, counted in
  `Ripping errors:` and exits 1; and the step writes the album a second time, so it needs room on the disk for one
  more track and a moment: 1.4 s for 277 MB on one machine's disk, two thirds of it asking whether each file is
  still the one the rip wrote. A format that
  can hold no such tag, `wav`, `pcm` and the MP4 and AAC ones, is written once.
- **A file moved or changed meanwhile** is left as it is. A track is on the disk while the rest of the disc is read,
  so its owner can rename the folder, move the file or add a tag. `Not written again with its final tags: PATH (no
  longer there)`, or `(changed since it was written)`, names it, and it is no error. It lacks the album's gain.
- **A full disk** costs the tracks it has no room for: each is emptied, so that the log stays whole, and named above
  the next track's block, `Not written whole: PATH (emptied, to leave room for the log)`. Under `-K` it ends the
  rip, as it always has, and from `.43` the half file is emptied and named there as well; until then it stayed,
  and the log's own last lines had what room was left.
- **Where it does not hold:** with `--overwrite-existing`, a track's name that is already a symbolic link, one of
  several hard links, a device or another person's file, or one in a folder that takes no new file. Its file is
  written over in place, as before.
- **What a kill can leave:** the `.part` file of the track in hand. The next rip of that track into that folder
  removes it once it is ten minutes old, and on Windows leaves it.
- **Two rips into one folder:** the first builds of this fix, `aee08b35` and `1cac8a8a`, neither of them published,
  named that file by the track's number alone, so an album's two discs ripped at once into one folder could take
  each other's: disc 2's track 2 held disc 1's audio, in a rip that exited 0. A second reader found it on
  2026-12-28; `sc_two_rips_one_folder()` rips two at once.
- **Closing a file that is not ours:** the build after those, `85394e6c`, not published either, listed the folder
  with FFmpeg's functions to find such a file, and FFmpeg closes descriptor 0 as it ends a listing (*Known external
  bugs*, below). That is the caller's stdin, and then the next file opened, so two threads could close each other's:
  a good rip ended `1 final tag write failed`, exit 1, with every track whole. CI's Fedora job met it once on
  2026-12-28, and 1 rip in 861 did here. `sc_closes_only_its_own_files()` watches every `close()` of eleven kinds
  of rip.
- **What the second reader found in the build after that,** `a12f0066`, not published either: a folder renamed in
  a rip was `3 encoders failed` over whole files, a renamed file came back beside itself, a tag added meanwhile was
  lost, a full disk cut off the log, read-only files failed the last step for anyone but root, and the last step of
  a 74-minute WAV took 24 s, where it takes 2. Each has a test that fails on that build.
- **Not tried:** a crash and a power cut. Each file is asked onto the disk (`fsync()`) before it counts as
  written, which is what a power cut needs, and no test here cuts the power. Two limits, from the documentation:
  under `-K` a file is closed and not asked, and on macOS `fsync()` leaves what it wrote in the drive's own memory.
  On Windows, where nothing of this was tried, a file that a player has open cannot be replaced: it is a failed
  final tag write, and the file is whole without the tags.

### The time-left estimate takes most of the processor time (US-103, fixed in `.42`, released 2026-12-29)

**Found and measured the same way.** For every frame read, `cr_sliding_win()` (`src/utils.c`) went through up
to 16,384 past ones twice. It is a ring with a running sum now, and an entry costs the same however many there
are: a disc image of eight minutes took 28.7 and 29.3 s before and 7.6 s twice after, on one machine, with the
same checksums. On a drive the reading is the slow part, so we expect it to save processor time there and
little else; that was not measured. Upstream's function is the old one. `tests/slidingwin.c` holds the new
one to a plain list over 81,920 entries.

### `-f` does not notice that the disc has gone (US-95, fixed in `.42`, released 2026-12-29)

**Found the same day, the same way.** The offset search reads through the same code as a rip
and has neither of a rip's two checks: whether the drive says no disc is present, which
`.41` gave a rip, and whether the disc has changed. With every read failing from the second track on, on a disc
image, `.41` made 1.1 million refused reads of one frame in two minutes, by US-94's fault, and
one SIGTERM did not end it. Without that fault it would go on through every track, and then,
with no offset found, again with twice the radius.

**The fix** asks both, after every frame, stops on a rip's own lines in exit 74, and claims no offset
(`crip_search_lost_disc()`, `sc_offset_search_lost_disc()`). Not shown on a drive (HW-36).

### A sub-channel pregap reads differently between rips, and the log states one value

**Where it stands, 2026-12-28.** The reference disc's track 9, which this entry
opened on, is settled on this drive: `.40` and `.41` have decided it in every log
of their runs, at 95 frames (below). `.40` read two discs of the four-disc set and the
18-track disc in round 47's Full acceptance run
(`docs/rig-2026-12-25b-9559c6f/`), and no pregap of theirs differed between its
records: disc 3's track 16 had none in both, disc 4's track 5 had 175 frames in
both, and the 18-track disc's tracks 15, 16 and 18 had 98, 202 and 187 in all
76. Two reads of a disc are too few to say it cannot happen, and discs 1 and 2
of the set have not been read. `.41`'s raw re-read has settled the CD-R whose two
sectors one search in fifteen leaves undecided (HW-33, closed 2026-12-28, at the
end of this entry).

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
158 throughout, are the confirmation.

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
two the disc has, only the drive could say, and from `.40` it does: 95.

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
makes it every time. Until `.40` weighed that one bit, `94 or 95 frames
(undecided)` was what the reads supported.

**Since `.29`, measured from the filed logs, 2026-11-16**: `pregap of track 9: 94
or 95 frames (undecided)` in 18 of the 19 `.29` logs of 2026-11-04
(`docs/rig-2026-11-04-8d2ca72/`), and in 26 of the 29 rip logs of 2026-11-14,
`.31` and `.32`, which give 95 in the other 3 (`docs/rig-2026-11-14-edb73dd/`),
and in 28 of the 29 rip logs of 2026-11-17, `.32` and `.34`, which give 95 in
the other 1 (`docs/rig-2026-11-17-fb28088/`), and in 1 of the 2 rips of the overread
probe that evening, `.34`, which gives 95 in the other, read from its transcript
(`docs/rig-2026-11-17b-overreadprobe/`). No log since `.29` has said 94, nor any of the 140 logs of round 44's Full acceptance run,
2026-12-04, on `.37` and `.35`: undecided in 133, 95 in 7 (`docs/rig-2026-12-04-a815ed3/`).
What would show whether the disc or the drive makes the bit is a raw read on a
second drive. HW-6, the row that asked for one, left `docs/OPEN-ITEMS.md` on
2026-12-02 as not reachable on a rig with one drive (our round 44 lap 1 S33).

**A second read form for the undecided sector, built for `.38` without a
drive** (Platterpus's ask F2). Our search reads formatted Q, READ CD
sub-channel selection `010b` (`src/pregap.c`, `read_audio_subq_sectors_mmc()`),
which is the drive's own rendering of the channel. Raw P-W, `001b`, is a
different read on this drive, not the same one twice: the reads of 2026-11-09
return 145566's frame for 145567 in the first form and 145567's own, failing
its CRC, in the second, and agree byte for byte on the other 15 sectors
(`tests/subq.c`, on copies of those reads). The record of 2026-12-02 closing
US-12, *"a second method on one drive reads the same Q"*, is wrong as worded:
the two forms returned different frames; what holds is that neither gave
145567 a frame of its own passing its CRC. From `.38`, where the search
leaves one sector undecided, that sector is read again as raw P-W, walked
with the search's own retries, and a `Pregap re-read:` line below `Pregap
search:` says what it came to; where it decided, `Pregap source:` says so too.
Until `.40` the re-read was recorded in a ripped track's block only, and the
search's record lost its undecided sector where the re-read decided it; `.40`
prints a `Pregap re-reads:` block for every track one ran on, and keeps the
sector. **On the BDR-209D it decides some rips and
not others** (HW-31, closed): on 2026-12-19 it decided track 9's pregap, at 95
frames, in 2 of 7 whole-disc rips, after 142 and 57 reads of LSN 145567, and
left it undecided in the other five, all 207 reads failing the CRC
(`docs/rig-2026-12-19-b01dfff/`, point 9); on 2026-12-22 it left it undecided
in all six logs that carry its line (`docs/rig-2026-12-22-b01dfff/`). So the
drive's raw P-W does read that sector's own frame clean, now and then, and
every time it has, the frame said 95 frames. How long its 207 reads take is not
in the log. Not on macOS, whose read path has no raw form written.

**The failing frame decides it too, from `.40`.** The raw
Q this drive gives for 145567 is one bit from passing its CRC, and only one bit
can make it pass (`tests/subq.c` counts every one-bit and two-bit error of two
frames). With that bit put back it is track 9's frame at 145567, 95 frames, the
length the reads that passed said. The frame says 95 a second way, which
Platterpus's round 47 lap 2 S10 found and we recomputed: its relative time, which
in a pregap counts down to index 1, reads 00:01:20, and the wrong bit is not in
that field. So where no raw read passes, `.40` decides
the sector if at least three reads are one bit from passing as that sector's own
frame and all name the same track, and the log says that is what decided it.
On the three filed raw reads of 2026-11-09, which are the same bytes, that gives
95. **On the drive it decides every rip** (HW-32), and all 207 reads are that
frame. On 2026-12-23 (`docs/rig-2026-12-23-9559c6f/`, point 1) every one of
`.40`'s 197 logs lists track 9's pregap at 95 frames: 161 from 207 failed reads,
each one bit from passing, 6 from a raw read that passed, and 30 from the
formatted-Q search alone. `.39`'s six logs in the same run all left it undecided.
On 2026-12-25 it was 163 of 163, and `.39`'s six undecided again
(`docs/rig-2026-12-25b-9559c6f/`, point 2).
On 2026-12-27 it was all 199 logs, 193 of `.41`'s and six of `.40`'s (`docs/rig-2026-12-27-178ed48/`,
point 2).
EAC's 94 is explained, not shown, by
the drive's formatted Q of 145567 being 145566's frame, which puts the sector
in track 8.

**Two undecided sectors were not read again, only one** (US-82, fixed in `.41`, released 2026-12-27).
On 2026-12-25 the first rip of a CD-R left track 2's pregap `unknown
(sub-channel search bounds did not meet)`: 217 of the frames its 221 asks drew
were another sector's, 35 reads failed their CRC, and LSN 21078 to 21079 stayed
undecided. The raw P-W re-read ran only where one sector was left, so it did not
run. The same disc's other five logs of that run say 150 frames after 3 asks
(`docs/rig-2026-12-25b-9559c6f/`, point 10). The log was right as printed. It was
not the first time: the census of 2026-12-04 left the same two sectors of the
same disc (`PKt4tUZ9zkm_5aEh6ButPQLlNs0-`) undecided under `.37`, with 217 frames
another sector's and no read failing its CRC
(`docs/rig-2026-12-04b-census/`). In every filed
log of a drive whose sub-channel answered, the stretch left was one sector or these two. Since
`.41` up to four are read again raw (`src/pregap.c`,
`pregap_search_subq_then_pw()`). **On the drive it settled them** (HW-33, closed
2026-12-28): one of 34 searches of the disc that day left the two undecided, and
one raw read of them passed its CRC and gave track 2's pregap as 150 frames, as the
other 33 did (`docs/rig-2026-12-28-178ed48/`, point 2). Over every search on file it is 3 of 47,
all three with the drive declaring 40x, as it did in 46 of them.

*One encoder write failure counts twice* and *Six drive answers an audit listed*, both fixed and held by a test, moved to `docs/history/KNOWN-ISSUES-2026-12-05.md` on 2026-12-09.

### `-H` on a disc without HDCD delivers a file 6.02 dB quieter, beside checksums of the read (the line fixed for `.29`)

**Measured on a drive 2026-10-06** (`docs/rig-2026-10-06-5704062/README.md`,
-6.5 against -0.5 dBFS) **and raised again by the review of 2026-11-03 (A6)**,
where P3's `-H` arm read `B0D122E7` and "accurately ripped" over a file 6 dB
below the plain arm's. Until now it was an aside in the closed loudness item
(`docs/history/KNOWN-ISSUES-2026-10-21.md`), never an open defect of its own.

**The cause, confirmed on an image 2026-11-03**: `-H` builds the graph
`hdcd` with its defaults (`src/cyanrip_encode.c`, the graph's `filter_desc`). libavfilter's
`hdcd` copies each 16-bit sample into s32 and shifts it by 15
(`af_hdcd.c` at FFmpeg n6.1.1, `hdcd_envelope`), leaving the top bit for peak
extension, so 16-bit full scale lands at 2^30, -6.02 dBFS. With no HDCD packets
nothing else changes. Ripping `tests/fixtures/basic.cue` with and without `-H`,
every one of the 352,800 samples per track of the `-H` file is the plain
file's shifted by 15; the EAC CRC32 and AccurateRip checksums are the same in
both logs, because they are taken on the read (`crip_process_checksums()` in
`src/cyanrip_main.c`); the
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
stays as the record of the behaviour; it is documented, not fixed. Its row,
US-3, left `docs/OPEN-ITEMS.md` on 2026-11-16 (`3718f12e`), when `--help`
said so for `.33`.

### `Lap commit list names its range` timed out in full parallel suites, the mechanism not established, and the call that hangs is now named

**Its row closed; the mechanism was never established.** US-4 left
`docs/OPEN-ITEMS.md` on 2026-12-02 (`08894d8a`), closed as decided on the
reading that no suite had timed out since 2026-09-30 (`Changelog.md`, `.37`,
*`docs/OPEN-ITEMS.md` reviewed whole*). An occurrence after that date is
recorded here, as every one before it was.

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

**FIXED for `.20`, 2026-10-05, released on beta 2026-10-06, and MEASURED IN
AGREEMENT ON EVERY FILED PROBE SINCE, ONE TABLE ROW EACH** (`394ab17`).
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
bracket. **It did, every time**: the 2026-10-06 run on `.20` printed `128 to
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
`docs/rig-2026-11-14-edb73dd/` and `docs/rig-2026-11-17-fb28088/`), and every
row of the table after those the same bracket beside 137, 140 or 144. One
drive, and the search can say no more than a power of two. This said
"eighteen" and named 2026-11-17 the table's last row from 2026-11-25 to
2026-12-09, while the seven rows of 2026-11-23 to 2026-12-08 went in under it,
so it keeps no count now; before that it said "twelve" and named 2026-10-29
the last row from 2026-11-03 to 2026-11-16, while five went in under it.
Everything below is the record of the defect, kept because the table is
checked against the transcripts.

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
session that produced a `Cache probe:` line is here now: fifty-two of them**, derived
by scanning `docs/rig-*/session/transcript.txt`, since round 42 an in-app bundle's
`scriptrun/transcript.txt`, and since 2026-12-26 a transcript our owner saved from the
app's window, `owner/platterpus-transcript.txt`, rather than by adding the ones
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
| 2026-12-10 `6366c07` | 383.0 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.7 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-12-12 `6366c07` | 362.7 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.7 ms or more, beside `cd-paranoia -A`'s 143 |
| 2026-12-13 `6366c07` | 244.1 ms | 1.6 ms | **6 ms** | 27%; `128 to 255 sectors`, three re-reads after 256 sectors at 32.5 ms or more, beside `cd-paranoia -A`'s 137 |
| 2026-12-14 `6366c07` | 362.9 ms | 1.2 ms | **6 ms** | 20%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.8 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-12-18 `b01dfff` | 362.8 ms | 1.6 ms | **6 ms** | 27%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.4 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-12-19 `b01dfff` | 363.0 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.3 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-12-22 `b01dfff` | 363.0 ms | 1.2 ms | **6 ms** | 20%; `128 to 255 sectors`, three re-reads after 256 sectors at 59.1 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-12-23 `9559c6f` | 362.6 ms | 1.8 ms | **6 ms** | 30%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.9 ms or more, beside `cd-paranoia -A`'s 144 |
| 2026-12-25b `9559c6f` | 363.1 ms | 1.1 ms | **6 ms** | 18%; `128 to 255 sectors`, three re-reads after 256 sectors at 59.1 ms or more, beside `cd-paranoia -A`'s 140 |
| 2026-12-27 `178ed48` | 363.0 ms | 1.4 ms | **6 ms** | 23%; `128 to 255 sectors`, three re-reads after 256 sectors at 58.4 ms or more, beside `cd-paranoia -A`'s 140 |

**Each row names its directory**, `docs/rig-<row>-<build>/` — so `2026-09-15` is
the `00:58` session and `2026-09-15b` the `12:01` one, which is how they are
filed. `sc_cache_table_matches_the_transcripts()` resolves every row that way
and fails on a row that names no session **and** on a session with no row; the
label read `2026-09-15a` until that test was written and pointed at nothing.

**Hundreds of ms uncached: confirmed, fifty-two times. "A cached read of a
few ms": FALSIFIED** by the first sixteen — 42 to 82, not 2.2 — and seen thirty-six
times, in the seventeenth to the fifty-second at 1.5, 1.7, 1.8, 1.6, 1.9, 1.7,
1.5, 1.3, 1.4, 1.7, 2.0, 1.3, 1.2, 1.4, 1.2, 1.3, 1.4, 1.3, 1.3, 1.4, 1.5, 1.6, 1.6, 1.5, 1.2, 1.4, 1.4, 1.4, 1.6, 1.2, 1.6, 1.4, 1.2, 1.8, 1.1 and 1.4 ms,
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

## What this rig's drive does, measured, and no code here changes

Each was a row of `docs/OPEN-ITEMS.md`, *Needs a drive*, and closed as measured,
with what is still not known said here. The row's whole text, run by run, is at the
commit each entry names.

### The SATA link resets on some C2 reads, and is not why reads differ (HW-24, closed 2026-12-24)

**Fourteen link resets are on file**, 2026-12-05 to 2026-12-27, and all fourteen are one
thing: a READ CD asking for C2 pointers (`--read-c2`), in the reference disc's track 3,
LBA 31171 to 49148. Each of the eleven from 2026-12-12 on falls on the sector our record
says the drive refused, within 1.5 s. No reading on file shows the link slowed after.

**They do not explain a read that differs.** In the one-disc runs of 2026-12-10 and
2026-12-23 there was no reset and no refused C2 read, and in the second track 3 still
read 28 different ways in 89 reads (`docs/rig-2026-12-23-9559c6f/`, points 6 and 8).
Nor was there one in the whole run of 2026-12-25, whose track 3 read 23 ways in 70
(`docs/rig-2026-12-25b-9559c6f/`, points 4 and 8).
And the one rip of 2026-12-27 whose link was reset read track 3 right, `59D352DD`
(`docs/rig-2026-12-27-178ed48/`, point 8).
That was the row's question: rule the link out before putting a difference down to
the disc.

**What is not known** is why a C2 read there makes the link reset. Reseating the drive's end
of both cables on 2026-12-09 did not stop it; whether the motherboard's end was
reseated is not recorded. It bears on `--read-c2` alone. The hourly drops off the link
relayed on 2026-12-01, from a capture of 2026-11-20 to 21, have not been seen in any
filed run.

**Still watched, with nobody asked to:** `tools/read-run.py`'s `KERNEL` section lays each reset
in a run's kernel log against the read our record refused. The row, at
`1a79d0c3:docs/OPEN-ITEMS.md`.

### Tracks 3 and 5 of the reference disc read differently with the drive's read-speed cap (HW-25, closed 2026-12-24)

**The drive declares a cap of 14x at some times and 40x at others, and the two tracks swap with it.**
AccurateRip matches track 3 as `59D352DD` and track 5 as `C96464AB`. How often each was
read right, as each run's README counts it (some count a chase's reads and some only a
rip's, so compare within a row and not the rows' sizes; *alone* is single-track rips):

| Run | Cap | Track 3 right | Track 5 right |
|---|---|---|---|
| 2026-11-10 to 11-24, and 12-01 | 14x | 28% to 53% of a run's reads | 0% to 2% |
| 2026-11-25 and 11-26 | 40x | 3 of 126, 0 of 158 | 10 of 50, 16 of 39 |
| 2026-12-04 | 14x | 15 of 56 | 0 of 136 |
| 2026-12-08 | 14x | 18 of 34 | 0 of 135 |
| 2026-12-12, bundled reads | 14x | 11 of 40 | 0 of 23 |
| 2026-12-13, alone | 40x | 0 of 16 | 6 of 11 |
| 2026-12-13, alone | 14x | 2 of 3 | none read |
| 2026-12-14, alone | 14x | 9 of 25 | 0 of 17 |
| 2026-12-18, alone | 14x | 11 of 21 | 0 of 16 |
| 2026-12-19 | 14x | 18 of 40 | 1 of 136 |
| 2026-12-22 | 14x | 39 of 83 | 1 of 187 |
| 2026-12-23 | 14x | 32 of 89 | 0 of 164 |
| 2026-12-25b | 14x | 35 of 70 | 0 of 137 |
| 2026-12-27 | 14x | 45 of 76 | 1 of 175 |
| 2026-12-26c, Performance chosen | 14x | 3 of 12 | 0 of 12 |
| 2026-12-26c, Persistent Quiet chosen | 40x, slow | 0 of 12 | 12 of 12 |

**What chooses it: the drive's Quiet Mode, set just before the load, 14 loads of 14** (our owner's own
tests, 2026-12-26, `docs/rig-2026-12-26b-quietmode/`), and 6 of 6 in ours that afternoon.
Loaded so in Quiet or Persistent Quiet the drive declared 40x, 11 of 11; loaded in Performance
or Standard, 14x, 9 of 9. **A mode that is only saved does not choose it,** which this entry
missed until 2026-12-28 and Platterpus did not (its R255): on 2026-12-27 three tray cycles with
Quiet saved, and nothing set, gave 40x, 14x and 14x, the drive's settings reply the same bytes
each time. By Platterpus's count 10 of the 33 cycles on file gave 40x
(`platterpus@92005306e:TASKS.md`, R255). The mode can be set without saving it, without root, and it takes
a reload to matter. **So a run at 40x can be asked for,** where this entry said until that
day that nobody could.

**And the choice decides track 5** (`docs/rig-2026-12-26c-9559c6f/`, evidence `ffaf8c0e`, our
owner's run of `tools/speed-state-test.py`, 24 rips over six loads in turned order): right in
12 of 12 reads when loaded in Persistent Quiet, in 0 of 12 when loaded in Performance. Track 3
came right only in Performance, 3 of 12, as the table leads one to expect; that run alone is
too small to show it. Whether it is the speed that does it, or something else the mode
changes, the drive does not say.

**The damage is a few seconds long, and agreeing reads can all be wrong.** Every wrong read
of that run differs from the right one in one to three one-second blocks: track 5 only in
second 144, track 3 in 244, 245, 251 and 252. At 40x second 251 gave one and the same wrong
value in 11 reads of 12. Nor is it proof when both states agree: on the reads filed before,
`66F3AA7F`, the commonest wrong value of second 144 at 14x, came at 40x too, 27 times.

**The names mislead, and "40x" is two behaviors** (found by our owner's other session on
2026-12-26, and checked here on every record filed that read a track once):

| Declared | Rip speed | Track 3 right | Track 5 right | Mode, where a record holds it |
|---|---|---|---|---|
| 14x, filed before | about 3x | 216 of 619 | 2 of 1,334 | Quiet |
| 40x, filed before | 5.9x to 7.8x | 4 of 354 | 13 of 40 | Quiet |
| 40x, Persistent Quiet | 2.0x to 2.3x | 0 of 12 | 12 of 12 | Persistent Quiet |

The capabilities page and GET PERFORMANCE give the same bytes in both kinds of 40x, so only a
timed read tells them apart. What fits is Pioneer's help, as that session quotes it: in Quiet
"The drive will adjust its spinning speed depending on the situation", and in Persistent Quiet
it "will keep spinning in low speed". Slower is not better or worse by itself: track 5 came
right at the slowest, almost never in the middle and a third of the time at the fastest. Our
lines say what the drive declares, *not measured*, and that stands.

**The right copy can be there when no read is right.** In Persistent Quiet no read of track 3
matched, and yet its 12 reads hold every second of it right at least once: of the 16 ways to
combine the seconds they disagree on, exactly one has the checksum AccurateRip matches, by
`crc32_combine` over `block_crcs`. For track 5 at 14x none does. Taking the commonest value
of each second gives a wrong track 3 in both states, and stopping at the first two reads that
agree would have kept a wrong read after 8 loads of 12, counting each track. Only a database
match of the whole track says which is right.

**Not established:** why a load with Quiet saved gives 14x two times in three. The state falls while a disc is in, 4 times in the 2,115 records that hold
it at both ends, and never rose; when and why is not known. A suspend, a reboot and a power-off left it at
14x (`docs/rig-2026-12-05b-census-restarts/`). Nor has anyone timed Quiet for longer than
five seconds after a load, to see it speed up. **What a rip should do with it** is US-84, for
round 48.

**What a rip says of it is right in either state:** a track whose reads disagree is
logged as such, and no read is called correct without a match. **Still watched:**
`tools/read-run.py`'s `SPEED CAP` section gives each record's cap at both its ends and
`tools/cross-rip.py` counts the reads, for every run filed; Platterpus's R255 keeps
looking for what moves it. The row, run by run, at `1a79d0c3:docs/OPEN-ITEMS.md`.

### The drive's own button opens the tray under `--lock-tray` (HW-26, HW-32, closed 2026-12-26)

**Three presses of three opened the tray under a lock the log reports held,** 2026-12-19
(`docs/rig-2026-12-19-b01dfff/`, point 5), 2026-12-26 (`docs/rig-2026-12-26-9559c6f/`) and
2026-12-28 (`docs/rig-2026-12-28-178ed48/`, point 1).
The software eject X7 sends while a rip reads was refused on 2026-12-19, 12-23 and 12-25. What fits is
udev's rule for the button (`60-cdrom_id.rules`), which unlocks the drive and then opens it;
no run shows that it is what acted. So on this host the flag guards against software and not
against a hand. **From `.40` the log says so where it happens:** `Lock at exit:   NOT held (the
drive's lock state read unlocked before cyanrip released it)`, seen on the drive on 2026-12-26,
page 2Ah agreeing.

**The stop after it could take a minute** (US-83, fixed in `.41`, released 2026-12-27): on 2026-12-26 the drive
refused 490 reads as *tray open* over 65 s before cyanrip, which asks about the disc between
frames, stopped. The rip ended as a failure, with no track claimed. `.41` stops at the first read
the drive answers with sense key 2, ASC `3Ah`, medium not present, and gives that answer as the
reason. It has raised no false alarm: none of its 193 logs of 2026-12-27 stopped on it
(`docs/rig-2026-12-27-178ed48/`, point 5). **On the drive it stopped after two refused reads, 0.2 s apart** (HW-34,
closed 2026-12-28; `docs/rig-2026-12-28-178ed48/`, point 1). In every record on file only the three presses of
the button drew that sense. A data track's reads, and every read on a platform other than
Linux, where the sense is not read, still stop at the check between frames. **`-f`'s offset
search stopped at neither** (US-95).

### Track 1 of the reference disc reads wrong the same way now and then, with nothing reported

**`64CA69D1` in place of `B0D122E7`, once in each of four runs:** 2026-09-28, 2026-11-17,
2026-12-22 and 2026-12-25 (1 of its 36 reads, `docs/rig-2026-12-25b-9559c6f/`, point 7). Each
time the log says `Track 1 read with no error reported.` and `Ripping errors: 0`, and AccurateRip
matches frame 450 only. The two values differ in the track's second 162 alone (our round 41
lap 5 S14), so it is one place on the disc that this drive returns wrong, the same bytes each
time, and paranoia reported nothing in any of the four.

**What catches it is a checksum from outside the read,** AccurateRip's here, or reading the
track again: on 2026-12-25 the securing pass after the wrong read gave `B0D122E7` three times.
On a disc AccurateRip does not know, one read is not proof the bytes are right, and the log
claims no more than that nothing was reported. The last two came in the first rip after a
cancelled one and in the first after X7's eject test, which is not enough to call either the
cause.

## Open, joint — belongs to the seam, not to one side

*The four shared documents: three known gaps* and *A superseded track's read time*, both closed, moved to `docs/history/KNOWN-ISSUES-2026-12-05.md` on 2026-12-09.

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
Platterpus's lap 2 S22 said v9 would carry it, but v9 does not. Our round 48
lap 1 S33 proposes retiring it from the deferred list in v15. Its row, US-6, left `docs/OPEN-ITEMS.md` on 2026-12-02
(`08894d8a`), closed as decided: a derived contract records a surface's shape
and `docs/seam-commands.md` its meaning. The hazard above stands, and this
entry is its record.

---

## Known external bugs worked around here

Moved here from `CLAUDE.md` on 2026-10-21, word for word below this
paragraph, when that file was cut to its cap; `mmc_get_disctype()`'s bullet was
added on 2026-11-04 (`6a053feb`). These are defects in what we
link or run, not in our code; `tools/gen-dependency-map.py` reads each
bullet's bold lead into `docs/DEPENDENCIES.md` and `sbom.cdx.json`.

Record these rather than rediscovering them:

- **libcdio-paranoia reads outside its buffers where music repeats itself exactly,** and can end the program. Its source
  says so: *"This bug is not fixed yet"* (`i_analyze_rift_r()`, `lib/paranoia/gap.c:445` in 10.2+2.0.1): where it looks
  for a stutter it compares past the end of what it has. Not worked around here, since it is inside one call of ours.
  Measured 2026-12-29 on a copy of the library with the memory checker in, on imitated damaged discs at `-P 3`: 30 of 143
  rips of looped music with `.42` and 30 of 120 with `.43`, and 1 and 0 of 72 rips of music that does not repeat. Without
  the checker 2 of 183 crashed. With the comparison ended where the buffer ends, 0 of 110 and 1 of 89, that one at a
  second place (`paranoia.c:732`). The finished tracks of such a rip are kept from `.42` on (US-102).
- **libcdio-paranoia can crash within the first sectors of a disc.** When it corrects for a drift it drops each stretch that
  begins too near the disc's start, *"with a hammer"* by its own comment (`offset_adjust_settings()`,
  `lib/paranoia/overlap.c:160` in 10.2+2.0.1), and among them can be the one it is in the middle of joining, which it then
  reads through a null pointer (`i_stage2_each()`, `paranoia.c:1516`). Found 2026-12-30 and traced in one rip of
  `.42` and one of `.43`: with the first sectors of a disc coming back as other music at some reads, 3 of 123 imitated rips
  with `.43` crashed, and 2 with `.42`, one of those on US-117, which `.43` has not. Not worked around: the library says that
  it corrects before it does so, but leaving it there would count an error in each rip of a drive whose reads move about.
- **libcdio-paranoia can loop for ever in one call,** seen at `-P 1` alone. It takes a place 5,454 words before the start
  of its buffer (`i_stage2_each()`, `lib/paranoia/paranoia.c:1787` in 10.2+2.0.1) and goes round on what it finds there,
  reading nothing, so neither a stop nor SIGTERM reaches it: `Still reading track 2 - the read for LSN 182 has not returned
  after 10s`, and a second Ctrl-C or a kill ends it. Found 2026-12-29: one of some 125 imitated damaged discs at that level,
  on which `.43` sticks in about one try in four and `.42` in none of 123, and one of 84 of looped music. In some 3,000
  damaged rips at `-P 2` and `-P 3` that day, none. Platterpus never sends `-P 1`.
- **libcdio 2.4.0 opens no cdrdao `.toc` with an `ISRC` in the disc's own `CD_TEXT` block**, and gives no reason
  (`lib/driver/image/cdrdao.c:684` there, `not_in_global_section`); one in a track's block is fine. 2.1.0 takes it
  and, as we read `:670` there, stores it before the first of its tracks, in memory that is not the table's. Found
  2026-12-29, when CI's first macOS run of `.43` made `PROVIDER-CONTRACT.md` from an image of ours that had one. The
  image has none now. A person with such a `.toc` can delete the line. 2.2 and 2.3 were not looked at.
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
- **FFmpeg's `avio_close_dir()` closes descriptor 0.** A folder opened with
  `avio_open_dir()` is marked connected and its file number is never set, so
  the end of the listing closes number 0, whoever's it is: nine lines of C show
  it with FFmpeg 6.1.1, and its `master` of 2026-12-28 reads the same
  (`libavformat/avio.c`, `file.c`). cyanrip lists a folder itself
  (`crip_remove_left()`, `src/cyanrip_encode.c`) and calls neither.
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
