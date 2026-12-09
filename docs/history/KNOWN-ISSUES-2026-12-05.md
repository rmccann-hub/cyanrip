# Known issues: the closed items moved on 2026-12-09, as they stood then

Moved here from `docs/KNOWN-ISSUES.md` at `ff8970c4`, word for word below this
header, under that file's rule that an item leaves only when it is fixed and a
test holds it, to a dated file under `docs/history/`. The docs audit of
2026-12-05 found all four still under *Open* (its finding 6,
`docs/OPEN-ITEMS.md` US-64), which named this file for that date; they moved on
2026-12-09. The table gives each item's fix, the release that shipped it and
what holds it; several items' own text still says "for `.35`" or "is in our
tree", as it stood. It is history and is not maintained; an item that turns
out not to be closed goes back.

| Item | Closed by | Held by |
|---|---|---|
| One encoder write failure counts twice in `Ripping errors:` | `b3c14fa1`, released in `.36` | `sc_encoder_failure_counted_once` |
| The CD-TEXT language libcdio assigns as English on two routes | `c099400f`, `.35` | `cdtext`, `diag_record_v8`, `cdtext_isrc_checked` |
| A TOC whose starts do not increase | `31203ad8`, `.34` | `toc_starts_increase` |
| An image's pregap outside its track's bounds | `cf944575`, `.35` | `image_pregap_inside_track` |
| CD-TEXT's ISRC: the ISO 3901 check, then the disc's code first | `30aab529`, `.34`; `0c43925f`, `.35` | `cdtext_isrc_checked`, `disc_isrc_line` |
| The CD-Extra cut after a failed last-session query | `5bbbf458`, `.35` | `session_gap_assumed` on an image |
| The offset search's numbering, and an offset of 0 | `8610f3c1`, `.34` | `offset_search` |
| The MCN read a failed capabilities query skips | `08c62b06`, `.35` | `disc_mcn_always` |
| The four shared documents' rows 13 to 15 | v12 (`PROTOCOL.md` §20): its `PROTOCOL.md` in our tree from `5fe8b803`, and byte for byte in Platterpus's from `platterpus@e3403068`; v13 since, all four documents byte-identical at `platterpus@3325c20` | `tools/seam-sync-check.py` |
| A superseded track's read time | `Kept read began:` (`5062bd5`), `.27`; a superseded track's log filed from a drive, `docs/rig-2026-11-23-1280aa4/` | `sc_kept_read_began` |

**The ids these entries cite are no longer rows of `docs/OPEN-ITEMS.md`**,
each found with `git log -S` on that file and read in `Changelog.md`. US-41
folded into R41-3 on 2026-11-25 (`584bceda`), and R41-3 left on 2026-11-30
when `.36` built it (`2fb9532b`). R41-5 left on 2026-11-18, when round 41
closed with v10 of the shared documents byte-identical in both trees
(`03050baf`). US-5 closed on 2026-11-25 (`efed8599`), as its entry below
says. HW-18, the `Session gap:` line on a drive, left on 2026-12-02 as not
reachable on this rig: Linux answers the last-session query, so the line
should never print there (`08894d8a`; our round 44 lap 1 S33).
`PROTOCOL.md` §20 cites rows 13 to 15 as cyanrip's known issues 13 to 15;
they are here.

---

## Moved from *Open, ours, and solvable*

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

---

## Moved from *Open, joint — belongs to the seam, not to one side*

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
