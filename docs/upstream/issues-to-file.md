# 59 upstream issues for cyanreg/cyanrip, ready to paste

**Generated, never edited.** `tools/gen-upstream-issues.py` renders it from `docs/upstream/defect-reports.md` and `docs/history/upstream-cachemodel-report.md`, whose combined sha256/16 is `81c34e390609d477`; `--check` fails when either has moved. Every `file:line` below is upstream's, at the commit its source file names, and each report's row in `docs/SETTLED.md` re-checks it against `master`. Every fork commit linked below is on `platterpus-fork`, which is public, and every upstream commit links to upstream.

**Links were resolved against upstream's `master` at `648b1dd`**, our mirror's tip when this was rendered: a commit it reaches links to upstream, and any other commit our history reaches links to the fork. `--check` renders against that commit, not against what a clone's `master` holds, so every clone holding it gives the same answer; `git fetch origin master` brings it.

**Items 1 to 23 were filed on 2026-10-16**, by the operator, as one issue combining them in the order of importance below: <https://github.com/cyanreg/cyanrip/issues/167>. **Items 24 to 40 were filed there on 2026-12-24**, by the operator, as two comments, 24 to 32 and 33 to 40, whose text is `comment-items-24-to-32.md` and `comment-items-33-to-40.md` at [`4e52cd80`](https://github.com/rmccann-hub/cyanrip/commit/4e52cd80). Both are the operator's word; this file's generator does not read upstream's tracker. An item asked for as an issue of its own is pasted from here. **Items 41 to 59 are not filed yet**: they go to the same issue as 2 comments, each a file here whose whole text is pasted: `comment-items-41-to-45.md`, `comment-items-46-to-59.md`. GitHub takes 65,536 characters in one comment.

**How to file one as an issue of its own**, if upstream asks: open <https://github.com/cyanreg/cyanrip/issues/new>, paste the **Title** line into the title box and everything between the two `BODY` markers into the body. An item named in another's text (*"item 4 of this set"*) is in the issue above. Before filing, a quick search of upstream's open issues for its title's key words avoids a duplicate; this list was not checked against their tracker.

**The order of importance** 1 to 23 were filed in: 6 (apostrophes corrupt metadata on real rips), 8 (disc images rip corrupted audio with `Ripping errors: 0`), 19 (with libcdio 2.3.0 or later, every image rip without `-s` stops at `Offset is unset!`), 1 and 2 (a hung or cut-off process with the drive held), 4 and 5 (`-H` silently drops de-emphasis and the log claims it), then the rest.

## Item 1 of 59

**Title:** The signal handler calls `cyanrip_log()`, which is not async-signal-safe

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1250-1258`, `on_quit_signal()`.

```c
static void on_quit_signal(int signo)
{
    if (quit_now) {
        cyanrip_log(NULL, 0, "Force quitting\n");
        exit(1);
    }
    cyanrip_log(NULL, 0, "\r\nTrying to quit\n");
    quit_now = 1;
}
```

**What happens:** `cyanrip_log()` takes the log mutex and writes with stdio, and
the second arm calls `exit()`, which runs `atexit` handlers and flushes stdio.
None of these is async-signal-safe. If the signal arrives while the main
thread holds the log mutex, the handler waits for a lock its own thread holds,
and the process hangs with the drive still held. This is from the source, not
from a reproduced hang.

**What the fork did:** the handler writes its two messages with `write(2)`,
records the signal and sets the flag, and the second arm calls `_exit()`, all
async-signal-safe ([`20c2f77`](https://github.com/rmccann-hub/cyanrip/commit/20c2f77), "Make cancellation work: an unsafe signal handler,
SIGTERM, and a -Z loop that ignored both").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 2 of 59

**Title:** SIGTERM is not handled at all

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1467`, the only signal installation:
`signal(SIGINT, on_quit_signal)`. `SIGTERM` occurs nowhere in the file.

**What happens:** a supervising process, a service manager or `kill` stops
cyanrip with the default disposition. The process dies where it stands: the log
is cut off mid-line with no completion footer and no checksum, so a stopped rip
cannot be told from a truncated or tampered log. Observed on this fork before
the fix, with the same code: a supervisor's timeout left exactly that.

**How to reproduce:** start a rip of any disc image with `-L log`, send
`kill -TERM` once `Ripping track` has printed, and read the logfile.

**What the fork did:** `SIGTERM` gets the same handler as `SIGINT`, and the
footer names the signal (`Rip completed:  no (interrupted by SIGTERM, …)`), in
[`20c2f77`](https://github.com/rmccann-hub/cyanrip/commit/20c2f77).

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 3 of 59

**Title:** `cyanrip_log_finish_report()` sits above `end:`, so every `goto end` skips it

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:2473-2475`:

```c
    if (!ctx->settings.print_info_only)
        cyanrip_log_finish_report(ctx);
end:
```

Twenty-three `goto end` statements in `main()`, which starts at line 1456,
jump to the label below the report.

**What happens:** a run that takes any of them writes a log with no completion
report, and then `cyanrip_log_end()` signs that log as though it were whole.
Observed on this fork: a rip cancelled mid-track produced a signed log with no
footer, which a downstream program checking the log read as *"the log was cut off"*.

**What the fork did:** the footer is written on every route out, inside `end:`,
after the encoders are joined, and says which route it was ([`4cfbe4f`](https://github.com/rmccann-hub/cyanrip/commit/4cfbe4f), "Write
the completion footer on every route out, and give Rip completed: a third
state").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 4 of 59

**Title:** The filter graph is a ternary cascade, so `-H` discards de-emphasis

<!-- BODY START -->

**Where:** `src/cyanrip_encode.c:464-467`:

```c
    const char *filter_desc = hdcd ? "hdcd" :
                              deemphasis ? "aemphasis=type=cd" :
                              peak ? "ebur128=peak=true,anullsink" :
                              NULL;
```

**What happens:** exactly one filter is ever built. With `-H`, de-emphasis is
never in the graph, so a pre-emphasised disc ripped with `-H` keeps its
emphasis, and `-E` (force de-emphasis) and `-W` (no de-emphasis) have no effect.
The peak measurement is dropped whenever either of the first two is chosen.

**What the fork did:** the graph is composed from the filters that apply, in
order ([`b866900`](https://github.com/rmccann-hub/cyanrip/commit/b866900), "Compose the filter graph, so -H stops swallowing
de-emphasis").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 5 of 59

**Title:** `(deemphasis applied)` is printed from the settings, not from what happened

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:90-91`:

```c
        if (ctx->settings.deemphasis || ctx->settings.force_deemphasis)
            cyanrip_log(ctx, 0, " (deemphasis applied)\n");
```

**What happens:** under `-H`, the filter-graph issue (item 4 of this set) means de-emphasis is not applied, but the
log still says it was. The log is the only record of what was done to the audio,
and this line claims a step that did not run.

**What the fork did:** the line reports what the graph actually contained,
fixed with the filter-graph issue (item 4 of this set) in [`b866900`](https://github.com/rmccann-hub/cyanrip/commit/b866900).

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 6 of 59

**Title:** A bare apostrophe in `-a` or `-t` swallows every later field

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:2055` and `:2140`,
`av_dict_parse_string(…, "=", ":", 0)`.

**What happens:** `av_dict_parse_string()`'s tokeniser treats `'` as a quote.
A bare apostrophe opens a quoted run that never closes, so
`-t "1=title=Don't Stop:artist=A:isrc=I"` sets the title to `Dont
Stop:artist=A:isrc=I` and never sets `artist` or `isrc`, with no diagnostic.
The corrupted value is written into the files and the log as though it were
what was asked for. It is the defect in this list most likely to corrupt a real
rip, because apostrophes are common in titles.

**What the fork did:** a bare apostrophe is escaped before parsing, and an
already-escaped one is left alone, so a caller that escapes correctly is not
double-escaped ([`c59dea3`](https://github.com/rmccann-hub/cyanrip/commit/c59dea3), "Escape bare apostrophes in -a/-t, without
double-escaping the consumer's").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 7 of 59

**Title:** An invalid UTF-8 byte truncates a name, and can make `-D` absolute

<!-- BODY START -->

**Where:** `src/naming.c:121-123`:

```c
        ret = av_utf8_decode(&cp, (const uint8_t **)&str, end, AV_UTF8_FLAG_ACCEPT_ALL);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error parsing string: %s!\n", av_err2str(ret));
```

**What happens:** the name is cut at the first invalid byte, from a MusicBrainz
field, CD-TEXT or `-a`. A name that starts with one is cut to nothing, and an
empty leading component makes a multi-component `-D` scheme resolve to an
absolute path, so the rip is written outside the directory asked for.

**What the fork did:** an invalid sequence becomes U+FFFD and the rest of the
string is kept ([`c3482b0`](https://github.com/rmccann-hub/cyanrip/commit/c3482b0), "Substitute U+FFFD for invalid UTF-8 instead of
truncating and logging").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 8 of 59

**Title:** Ripping a disc image at any paranoia level above 0 returns corrupted audio and reports `Ripping errors: 0`

<!-- BODY START -->

Since [`c431d58`](https://github.com/cyanreg/cyanrip/commit/c431d58) ("Disable paranoia's drive cache modelling for disc images"),
ripping a BIN/CUE, NRG or CDRDAO image at the default paranoia level returns
audio that does not match the source, and reports success while doing it.

Real drives are unaffected — the code path is guarded on the image driver IDs —
and `-P 0` is byte-perfect either way. It is the default-paranoia image path
only.

### What happens

`src/cyanrip_main.c`:

```c
switch (cdio_get_driver_id(ctx->cdio)) {
case DRIVER_BINCUE:
case DRIVER_NRG:
case DRIVER_CDRDAO:
    cdio_paranoia_cachemodel_size(ctx->paranoia, 1);
    break;
```

The comment above it already identifies the coupling that causes this:

> *1, not 0, as the cachemodel size is also the c_block read chunk size, and 0
> never makes progress*

That is exactly right, and 1 is still inside the range where it goes wrong. The
cachemodel size being the read chunk size means a chunk of 1 sector leaves
paranoia's verification logic **no overlap between chunks to compare**, so it
emits zeroes rather than the sectors it read — and because nothing failed to
*read*, the error count stays 0.

### Reproduction

Any BIN/CUE image will do. With a 2-track synthetic image whose `.bin` is the
ground truth:

```sh
cyanrip -d image.cue -N -A -Q -s 0 -o pcm -D out -F '{track}'
cat out/1.pcm out/2.pcm | cmp - image.bin      # differs
cyanrip -d image.cue -N -A -Q -s 0 -o pcm -P 0 -D out0 -F '{track}'
cat out0/1.pcm out0/2.pcm | cmp - image.bin    # identical
```

`-o pcm` writes raw little-endian 16-bit stereo, so for an image with no
pregaps the tracks concatenated are the `.bin` byte for byte.

Sweeping the constant and comparing the decoded PCM against the source `.bin`
directly — not against another cyanrip build:

| `cachemodel_size` | matches source | non-zero samples | `Ripping errors:` |
|---|---|---|---|
| **1** (current) | **no** | **0.3 %** | **0** |
| **4** | **no** | 94.5 % | **0** |
| 5 | yes | 99.2 % | 0 |
| 16 | yes | 99.2 % | 0 |
| 512 | yes | — | 1 |
| 1200 (default) | yes | — | 2 |

Two things worth drawing out:

- **`Ripping errors: 0` throughout the corrupting range.** The failure is
  silent. A user has no signal that anything is wrong, which is what makes this
  worth fixing rather than documenting.
- **4 is corrupt too, and far less obviously.** At 1 the output is 99.7 %
  silence and unmistakable; at 4 it is 94.5 % non-zero and still does not match
  the source. Anyone testing a fix by ear, or by "is it mostly not silence",
  will pass a broken value.

The upper end is bounded by the original problem the commit fixed: at 512 and
above, the backseek probe over-reads the leadout and that gets counted as a read
error. So the workable window is roughly 5–256 for this image, and the upper
bound scales with the image's length.

### Suggested fix

One integer:

```c
cdio_paranoia_cachemodel_size(ctx->paranoia, 16);
```

16 sits an order of magnitude clear of the corruption boundary and an order of
magnitude below where over-reading the leadout starts costing errors. The margin
below the upper bound matters more than the exact figure, since that bound moves
with image size.

### Notes

- Affects `0.9.4-rc1` and anything after [`c431d58`](https://github.com/cyanreg/cyanrip/commit/c431d58), including `0.9.4-rc2`,
  `0.9.4-rc3` ([`e129ad9`](https://github.com/cyanreg/cyanrip/commit/e129ad9)) and `master` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), where the switch above is
  unchanged (`src/cyanrip_main.c:271-276`); measured on [`f8ebf48`](https://github.com/cyanreg/cyanrip/commit/f8ebf48) on
  2026-09-27.
- Upstream's own image tests all rip at `-P 0` (`tests/rip_images.py` at
  [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a)), which may be why it has not been seen there.
- Real drives were never affected; the guard is on the image drivers only.
- `-P 0` is byte-perfect on both, so a caller that always passes `-P 0` sees nothing.
- Found and fixed downstream in `rmccann-hub/cyanrip` (`platterpus-fork`), where
  the same table is recorded in a comment beside the constant. Happy to open a
  PR if the value is agreed — the reason it is not attached here is that the
  right number is a judgement about the margin, not a mechanical change.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 9 of 59

**Title:** `-r` reaches libcdio-paranoia unrounded, and `-r 3` never returns on a bad sector

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:486`, `cdio_paranoia_read_limited(ctx->paranoia,
&status_cb, …)` with the `-r` value as the per-frame retry limit.

**What happens:** `cdio_paranoia_read_limited()` compares its retry counter with
the limit only inside `if (retry_count % 5 == 0)` (`lib/paranoia/paranoia.c`,
read at libcdio-paranoia `384f4da`). A limit that is not a multiple of 5 is
never matched, so on a sector that will not read the call does not return.
Measured on this fork before the fix, with the same call and one sector of a disc
image made unreadable: at the default paranoia level `-r 3` did not finish in
90 s, and `-r 10` finished in about a second. Upstream's default, 10, is safe;
`-r 3`, `-r 0` and any other non-multiple of 5 are not.

**What the fork did:** the per-frame half of `-r` is rounded up to a multiple of
5, at least 5, and the log says both numbers when they differ ([`2af669e`](https://github.com/rmccann-hub/cyanrip/commit/2af669e), "Round
the per-frame retry limit up to a multiple of 5, which libcdio-paranoia needs").
The library's check is arguably a libcdio-paranoia defect too, and worth a report
there.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 10 of 59

**Title:** `media` is tagged from the `-H` setting, so every `-H` rip says HDCD

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1960`, `ctx->settings.decode_hdcd ? "HDCD" :
"CD"`, set before a sample is read. Related, not a duplicate: #50.

**What happens:** every file ripped with `-H` is tagged `media: HDCD`, whether or
not the disc carries HDCD, and the log reports `HDCD detected: no` for the same
rip. Observed on this fork on a real drive: every `-H` rip of a non-HDCD disc.

**What the fork did:** the tag is `CD`. Whether a disc is HDCD is a measurement
the log already reports, not a setting ([`ed4a377`](https://github.com/rmccann-hub/cyanrip/commit/ed4a377), "Tag media as CD whatever -H
says").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 11 of 59

**Title:** The AccurateRip tally counts a track whose read was interrupted

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:357`, in `cyanrip_log_finish_report()`, which
tests only `t->ar_db_status == CYANRIP_ACCUDB_FOUND`.

**What happens:** a SIGINT during a track's read still reaches the report. If the
read got past sector 450, the one-sector `Accurip 450` checksum can match the
database, so the disc's partial-match tally counts a track that was not ripped.
This is read from upstream's source, not run upstream; it was found on this fork
in a real rip.

**What the fork did:** the tally counts only tracks whose read completed
([`f26668b`](https://github.com/rmccann-hub/cyanrip/commit/f26668b), "Leave an interrupted track out of the AccurateRip tally").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 12 of 59

**Title:** A 450 lookup falls through to the whole-track checksum on a miss

<!-- BODY START -->

**Where:** `src/accurip.c:264-267`:

```c
        if (is_450 && e->checksum_450 == checksum)
            return e->confidence;
        else if (e->checksum == checksum)
            return e->confidence;
```

**What happens:** when a 450 lookup misses an entry's frame checksum, the
one-frame checksum is then compared with the entry's whole-track checksum. A
false match has one chance in 2^32 per entry, so no real rip has been seen to
show it. But it reaches the `Accurip 450` log line and the `-f` offset search,
which scans thousands of offsets per track. Found by Platterpus, reading this
fork's copy of the same code.

**What the fork did:** a 450 lookup compares only 450 checksums ([`10f36fe`](https://github.com/rmccann-hub/cyanrip/commit/10f36fe),
"Compare only 450 checksums on a 450 AccurateRip lookup").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 13 of 59

**Title:** The AccurateRip disc status can never read `mismatch`

<!-- BODY START -->

**Where:** `src/accurip.c:196`, in `crip_fill_accurip()`, before the loop over
the response's entries:

```c
    ctx->ar_db_status = CYANRIP_ACCUDB_FOUND;
```

and the arm it disables, `:213-214`:

```c
            if (ctx->ar_db_status != CYANRIP_ACCUDB_FOUND)
                ctx->ar_db_status = CYANRIP_ACCUDB_MISMATCH;
```

**What happens:** the status is already `FOUND` when the first entry is read,
so the `MISMATCH` assignment never runs. A response whose entries all carry
another disc's ids reads `AccurateRip:    found`. The report then prints `Tracks ripped accurately: 0/N`, which reads as a comparison
that found nothing, over a comparison that never happened. Read from the
source: no real response has been seen to have that shape, because a dBAR file
is named by the ids it holds.

Upstream's [`76dcd5d`](https://github.com/cyanreg/cyanrip/commit/76dcd5d) ("Don't trust AccurateRip and cover art replies to be
well formed") fixed part of this: a reply with no body is now taken as no
entry, and reads `not found` (`:177-180`). A response holding only another
disc's entries still reads `found`. Related, not a duplicate: #24.

**How to reproduce:** call the parse on any recorded dBAR response with one
disc id changed, and read the disc status.

**What the fork did:** the status starts at `NOT_FOUND` and becomes `FOUND`
only when an entry for this disc is read, so that response reads `mismatch`
and prints no tally ([`64642db`](https://github.com/rmccann-hub/cyanrip/commit/64642db), "Let the AccurateRip
disc status say mismatch and not found"). The fork first split the parse out
of the fetch, unchanged, so a recorded response can be tested with no network
([`5b7493c`](https://github.com/rmccann-hub/cyanrip/commit/5b7493c)).

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 14 of 59

**Title:** A one-frame AccurateRip entry under the threshold is logged as `(not found)`

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:180-187`, the `Accurip 450:` line, reached when
both whole-track checksums missed:

```c
            if (has_ar && (match_450 > (3*(t->ar_db_max_confidence+1)/4)) && (t->acurip_checksum_v1_450 == 0x0)) {
                ...
            } else if (has_ar && (match_450 > (3*(t->ar_db_max_confidence+1)/4))) {
                ...
            } else if (has_ar) {
                cyanrip_log(ctx, 0, " (not found)\n");
```

**What happens:** `crip_find_ar()` returns the matching entry's confidence, or
-1 when no entry carries the checksum. Every result at or below the threshold
falls to the last arm, so an entry that was found at a lower confidence is
logged as `(not found)`, the same words as a checksum no entry carries. The
log then denies a lookup result the program had. The threshold itself is not
in question; the words are. A zero checksum found under the threshold gets the
same `(not found)`, where above it the line says a zero is meaningless.

**How to reproduce:** any track whose whole-track checksums miss and whose
frame-450 checksum matches an entry at a confidence of at most
`3*(max+1)/4`, for example confidence 6 on a track whose top entry is 7.

**What the fork did:** the line says the entry was found, with its confidence
and the threshold it needed to pass, and a zero checksum's caveat holds at any
confidence ([`b1857d6`](https://github.com/rmccann-hub/cyanrip/commit/b1857d6), "Say a one-frame AccurateRip entry was found when the
threshold rejects it"). The tally of partial matches is unchanged.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 15 of 59

**Title:** A track's success line ignores paranoia's skips and a `-Z` repeat limit

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1227-1230`, at the end of `cyanrip_rip_track()`:

```c
        if (ctx->total_error_count - start_err)
            cyanrip_log(ctx, 0, "Track %i ripped and encoded with errors.\n", t->number);
        else
            cyanrip_log(ctx, 0, "Track %i ripped and encoded successfully!\n", t->number);
```

and the repeat limit at `:1174-1177`, which reaches the same lines:

```c
        if (total_repeats >= ctx->settings.max_retries) {
            cyanrip_log(ctx, 0, "\nDone; (no matches found, but hit repeat limit of %i)\n",
                        ctx->settings.max_retries);
            goto finalize_ripping;
```

**What happens:** `total_error_count` moves only when the drive reports an
error or returns no data. A stretch paranoia gave up verifying and skipped is
neither, so a track with thousands of skips prints `ripped and encoded
successfully!`. So does a `-Z` track whose reads never agreed. On a real
damaged disc in the fork's testing, one track printed the success line over
2,586 skips, and five tracks read five ways each printed it too.

Upstream's #70, closed in October 2023, reported the same symptom, and the
maintainer declined it. What is new here is where it shows: the success line
itself, which a reader takes as the verdict on the track, and the `-Z` repeat
limit, which reaches the same line over reads that never agreed.

**How to reproduce:** rip a disc paranoia has to skip on, and compare the
track's success line with the per-track `SKIP` counter; or rip with `-Z 2`
and a repeat limit on a disc that reads differently each time.

**What the fork did:** the line reads `with errors` when the track's last read
skipped ([`e5a0897`](https://github.com/rmccann-hub/cyanrip/commit/e5a0897), "Read a track with paranoia skips as read with errors")
or when `-Z` hit the repeat limit ([`4529810`](https://github.com/rmccann-hub/cyanrip/commit/4529810), "Read a -Z track that hit the
repeat limit as read with errors").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 16 of 59

**Title:** A failed track ends a rip of every track silently, and the album is finalised over it

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:2295-2296`, the loop over every track:

```c
                if (cyanrip_rip_track(ctx, t))
                    break;
```

against the loop over the tracks `-l` names, `:2425-2428`:

```c
            ret = cyanrip_rip_track(ctx, t);
            if (ret < 0) {
                cyanrip_log(ctx, 0, "Error ripping: %s\n", av_err2str(ret));
                goto end;
            }
```

**What happens:** with `-l`, a failed track prints `Error ripping:` and ends
the run. Without it, the same failure leaves the loop with no message and
carries on: the album's loudness is finalised (`:2303-2304`) and, with
ReplayGain on, the album tags are written (`:2306-2309`), over a disc whose
tracks were not all ripped. Any failure `cyanrip_rip_track()` returns reaches
it, a changed medium included.

**How to reproduce:** rip a disc without `-l` and make one track fail, for
example by changing the medium mid-rip, then compare with the same failure
under `-l`.

**What the fork did:** both loops print `Error ripping: %s` and end the run
([`c1e1ab1`](https://github.com/rmccann-hub/cyanrip/commit/c1e1ab1), "Abort the rip of every track on a failed track, as -l does").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 17 of 59

**Title:** A stopped `-f` search is retried with a larger radius

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:582-585`, where a stop during a track's read
leaves the search:

```c
            if (quit_now) {
                cyanrip_log(ctx, 0, "Stopping, offset finding incomplete!\n");
                goto end;
            }
```

and `:623-635`, which the `goto` lands in:

```c
    if (!offset_found) {
        if (!had_ar) {
            ...
        } else if (had_ar && !did_check) {
            cyanrip_log(ctx, 0, "No track was long enough, unable to find drive offset!\n");
        } else {
            cyanrip_log(ctx, 0, "Was not able to find drive offset with a radius of %i frames"
                        ", trying again with a larger radius...\n", range);
            return search_for_drive_offset(ctx, 2*range);
        }
```

**What happens:** nothing after `end:` asks whether the search was stopped.
A track is marked checked (`did_check`, `:568`) before the frame-read loop
that holds the stop, so a stop always reaches the last arm: it prints `trying
again with a larger radius`, reads a frame, stops again, and repeats until the
radius outgrows every track.

**How to reproduce:** run `-f` on a disc in AccurateRip and send SIGINT
during the search.

**What the fork did:** a stop ends the search, and every stopped search prints
`Stopping, offset finding incomplete!` ([`aa1f067`](https://github.com/rmccann-hub/cyanrip/commit/aa1f067), "Say what a -J or -f run
was, and end a -f search on a stop").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 18 of 59

**Title:** The footer can count a one-frame match the track's lines never printed

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:358-363`, the disc tally in
`cyanrip_log_finish_report()`:

```c
                if ((crip_find_ar(t, t->acurip_checksum_v1, 0) > 0) ||
                    (crip_find_ar(t, t->acurip_checksum_v2, 0) > 0))
                    accurip_verified++;
                else if (crip_find_ar(t, t->acurip_checksum_v1_450, 1) > (3*(t->ar_db_max_confidence+1)/4) &&
                         t->acurip_checksum_v1_450)
                    accurip_partial++;
```

against the gate on the track's own `Accurip 450:` line, `:176`:

```c
        if (!has_ar || ((match_v1 < 0) && (match_v2 < 0))) {
```

**What happens:** the track prints its 450 line only when both whole-track
lookups missed (`< 0`); the tally counts a partial match whenever neither
matched (`not > 0`). The two part on a confidence of exactly 0, which only a
malformed AccurateRip response carries: a track whose v1 matches such an entry
prints no 450 line, while the footer counts it in `Tracks ripped partially
accurately:` if another entry carries its frame checksum above the threshold.
Read from the source, not seen on a real response.

**How to reproduce:** feed the report a track whose v1 checksum matches an
entry of confidence 0, beside a second entry carrying the track's frame-450
checksum at a confidence over `3*(max+1)/4`.

**What the fork did:** the tally uses the per-track gate, so it counts exactly
the 450 lines that say `matches Accurip DB` ([`8ab9a8d`](https://github.com/rmccann-hub/cyanrip/commit/8ab9a8d), "Count a one-frame
match in the footer only where the track's line says so").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 19 of 59

**Title:** A disc image is taken for a drive with libcdio 2.3.0 or later

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1940-1945` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), the offset check:

```c
    if (!settings.offset && !offset_set && !settings.print_info_only &&
        !find_drive_offset_range && (ctx->rcap & CDIO_DRIVE_CAP_READ_ISRC)) {
        cyanrip_log(ctx, 0, "Offset is unset! To continue with an offset of 0, run with -s 0!\n");
        ctx->total_error_count++;
        goto end;
    }
```

and `:667`, the gate on the sub-channel pre-emphasis read:

```c
        if (!t->preemphasis && (ctx->rcap & CDIO_DRIVE_CAP_READ_ISRC)) {
```

**What happens:** both use `CDIO_DRIVE_CAP_READ_ISRC` to tell a drive from a
disc image. libcdio's `998d123` ("Image driver supports ISRC", 2025-03-29,
first released in 2.3.0) added that bit to the capabilities of all three image
drivers. So with libcdio 2.3.0 or later, ripping a CUE, NRG or TOC image
without `-s` stops at `Offset is unset!` and exits 1. With `-s 0`, every track
that lacks the TOC pre-emphasis flag logs `Unable to read track N subchannel
info!`, because no image driver implements `cdio_audio_read_subchannel()`
(read from libcdio's source at 2.4.0). It showed on macOS, against Homebrew's
libcdio 2.4.

**How to reproduce:** with libcdio 2.3.0 or later, `cyanrip -d disc.cue -N -A
-U -o flac` exits 1 at `Offset is unset!`; add `-s 0` and every track logs the
sub-channel failure. Run here on a build of [`b40c1f0`](https://github.com/cyanreg/cyanrip/commit/b40c1f0) against libcdio 2.1,
through an `LD_PRELOAD` shim that adds the bit for an image driver as 2.3.0
does. Without the shim, a two-track CUE image rips and exits 0. With it, the
same command exits 1 at `Offset is unset!`, and with `-s 0` both tracks log
`Unable to read track N subchannel info!`.

**What the fork did:** both checks ask the driver, with `cdio_get_driver_id()`
against the three image drivers, as upstream's own cache-model switch already
does (`:271-274`). The ISRC read at `:648` is left alone, because from 2.3.0
an image really does serve one ([`faec396`](https://github.com/rmccann-hub/cyanrip/commit/faec396), "Tell an image from a drive by its
driver, not by CDIO_DRIVE_CAP_READ_ISRC").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 20 of 59

**Title:** `-Y` on a directory overflows a signed length

<!-- BODY START -->

**Where:** `src/fun512.c:69-75` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), in `cyanrip_verify_log()`:

```c
    fseek(f, 0, SEEK_END);
    long int len = ftell(f);
    rewind(f);
    if (len <= 0 || !(data = av_mallocz(len + 1))) {
        fclose(f);
        return CRIP_LOG_IO_ERROR;
    }
```

**What happens:** `fopen()` on a directory succeeds, and on ext4 `ftell()`
then returns `LONG_MAX`. So `len <= 0` is false, and `len + 1` is signed
overflow, which C leaves undefined. A release build survives it only because
the wrapped value makes `av_mallocz()` fail, and the run then prints
`Couldn't read "<dir>"!`: the right answer, reached through undefined
behaviour.

**How to reproduce:** build with `-Db_sanitize=undefined` and run `cyanrip -Y
<a directory>` on ext4. Run here on a build of [`b40c1f0`](https://github.com/cyanreg/cyanrip/commit/b40c1f0): `fun512.c:72:45:
runtime error: signed integer overflow: 9223372036854775807 + 1 cannot be
represented in type 'long int'`, then `Couldn't read "adir"!`, exit 1.

**What the fork did:** the length is bounded before anything is added to it,
by a cap of 64 MiB, far above any rip log, and a file over the cap is an I/O
error ([`72975de`](https://github.com/rmccann-hub/cyanrip/commit/72975de), "Bound the FUN512 read, and run the teardown on the two
paths that skipped it").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 21 of 59

**Title:** A failed read in `-Y` is reported as a log with no checksum

<!-- BODY START -->

**Where:** `src/fun512.c:76-77` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), in `cyanrip_verify_log()`:

```c
    len = fread(data, 1, len, f);
    data[len] = '\0';
```

**What happens:** what `fread()` returns becomes the length, and is never
compared with what `ftell()` gave; `ferror()` is not asked either. A read that
fails leaves an empty buffer, which is parsed, holds no checksum line, and is
reported as `No FUN512 checksum found`: a read that did not happen, reported as
a fact about the log. On macOS, `fopen()` on a directory succeeds, `ftell()`
gives the directory's own small size, and `fread()` fails, so `cyanrip -Y <a
directory>` says the log has no checksum rather than that it could not be
read. A file that shrinks between `ftell()` and `fread()` is parsed short in
the same way.

**How to reproduce:** on macOS, `cyanrip -Y <a directory>`. Not run here: no
filesystem in this Linux container gives a directory a small positive size.
It was seen in the fork's CI on macOS, where this read was still upstream's
line for line.

**What the fork did:** a read that fails, or returns fewer bytes than
`ftell()` gave, is an I/O error ([`d109c56`](https://github.com/rmccann-hub/cyanrip/commit/d109c56), "Report a log that cannot be read
as an I/O error, not as one without a checksum").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 22 of 59

**Title:** The paranoia counters are printed with `%lu` from `uint64_t`

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:383` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), in the `PCHECK()` macro,
which `:387-402` use sixteen times:

```c
        cyanrip_log(ctx, 0, "%lu\n", paranoia_status[PARANOIA_CB_ ## PROP]);   \
```

with `paranoia_status` declared `uint64_t` (`src/cyanrip_main.h:316`,
`src/cyanrip_main.c:472`).

**What happens:** `%lu` takes an `unsigned long`. `uint64_t` is
`unsigned long` on 64-bit Linux, so the line is right there. On macOS it is
`unsigned long long`, and on Windows `long` is 32 bits, so there the
conversion does not match its argument, which C99 7.19.6.1p9 makes undefined
behaviour. No compiler says so, because `cyanrip_log()` has no format
attribute (`src/cyanrip_log.h:33`). What a build for either platform prints
was not run here.

**How to reproduce:** give `cyanrip_log()` a printf format attribute and build
for macOS or Windows with `-Wformat`; all sixteen lines warn. Checked here with
clang on a minimal file holding the same call, `uint64_t` through `%lu` to a
function with that attribute: `--target=arm64-apple-darwin`,
`x86_64-apple-darwin`, `x86_64-w64-windows-gnu` and `i686-w64-windows-gnu`
each warn `format specifies type 'unsigned long' but the argument has type
'uint64_t' (aka 'unsigned long long')`, and `x86_64-linux-gnu` does not.

**What the fork did:** each counter is cast to `unsigned long long` and
printed with `%llu`, which prints the same digits everywhere ([`09492a5`](https://github.com/rmccann-hub/cyanrip/commit/09492a5),
"Print the paranoia counters with %llu, which fits uint64_t everywhere"). The
fork's `cyanrip_log()` carries a format attribute, which is how its macOS
build found this.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 23 of 59

**Title:** Three start-up failures return without tearing the context down

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:218-225` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), in `cyanrip_ctx_init()`:

```c
    if (!(ctx->drive = cdio_cddap_identify_cdio(ctx->cdio, CDDA_MESSAGE_LOGIT, &msg))) {
        cyanrip_log(ctx, 0, "Unable to init cddap context!\n");
        if (msg) {
            cyanrip_log(ctx, 0, "cdio: \"%s\"\n", msg);
            cdio_cddap_free_messages(msg);
        }
        return AVERROR(EINVAL);
    }
```

and `:2082-2086`, in `main()`:

```c
    if (!ctx->settings.print_info_only) {
        if (!ctx->settings.generate_cue_only && cyanrip_log_init(ctx))
            return 1;
        if (cyanrip_cue_init(ctx))
            return 1;
```

**What happens:** the two failure paths before the first of these, in the same
function, call `cyanrip_ctx_end()`. These three return without it, so the
context is not freed and the device is not closed before the process exits.
Because the process exits straight after, what a user can see is small:
LeakSanitizer reports the context, and when the CUE sheet cannot be opened,
the logfile already created is left at 0 bytes, with nothing in it to say why.

**How to reproduce:** on a build of [`b40c1f0`](https://github.com/cyanreg/cyanrip/commit/b40c1f0) with `-Db_sanitize=address`, run
here:

- `cyanrip -d /dev/null -I`: `Unable to init cddap context!`, exit 1, and
  LeakSanitizer reports the 479,824-byte context.
- `cyanrip -d disc.cue -N -A -U -s 0 -o flac -D <a regular file>/out -L log`:
  `Couldn't open path ... Not a directory!`, exit 1, and 12,834,961 bytes
  leaked in 36 allocations.
- The same with `-D dir -M sheet`, where `dir/sheet.cue` is a directory: the
  CUE sheet fails the same way, with the same leak, and `dir/log.log` is left
  at 0 bytes.

**What the fork did:** all three call `cyanrip_ctx_end()` ([`3f0e161`](https://github.com/rmccann-hub/cyanrip/commit/3f0e161) for the
first, [`72975de`](https://github.com/rmccann-hub/cyanrip/commit/72975de) for the other two). The fork later sent the log and CUE
failures to `end:` instead, so the log that was opened carries the run's
completion footer ([`a79ac9e`](https://github.com/rmccann-hub/cyanrip/commit/a79ac9e), "Emit the completion footer on the last two
paths that skipped it").

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 24 of 59

**Title:** An argument that is only its separator crashes with no message

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1740-1741` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), for `-c`:

```c
        p = av_strtok(disc, "/", &p_save);
        discnumber = strtol(p, NULL, 10);
```

and `:1806-1807`, for `-p`:

```c
        p = av_strtok(pregap[i], "=", &p_save);
        idx = strtol(p, NULL, 10);
```

**What happens:** a string of nothing but delimiters yields no token, so `p`
is `NULL` and `strtol()` dereferences it. The second `av_strtok()` in each
block is checked for `NULL`; the first is not, because a non-empty string was
assumed to yield a token. The process dies by signal before printing anything,
so a caller sees a non-zero exit and not one line saying why.

**How to reproduce:** on a build of [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), with any disc image:

- `cyanrip -d disc.cue -I -N -A -U -s 0 -c /`: exit 139, no output.
- The same with `-c //`, `-p =` or `-p ==`: exit 139, no output.

**What the fork did:** both check the first token, and print `Missing
discnumber` or `Missing track idx for pregap` and exit 1 ([`58f5151`](https://github.com/rmccann-hub/cyanrip/commit/58f5151), "Fix two
NULL derefs on arguments that are only a separator"). Found on 2026-08-06 by
giving the fork's argument probe a malformed-shape axis; it had no report until
2026-10-19.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 25 of 59

**Title:** A number past `INT_MAX` wraps and is used

<!-- BODY START -->

**Where:** `src/cyanrip_main.c` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), six arguments genopt does not
parse, each read with `strtol()` straight into an `int`:

| line | argument | code |
|---|---|---|
| 1694 | `-P` | `settings.paranoia_level = (int)strtol(paranoia, NULL, 10);` |
| 1729 | `-R` | `mb_release_idx = strtol(release, &p, 10);` |
| 1741, 1748 | `-c` | `discnumber = strtol(p, NULL, 10);`, `totaldiscs = strtol(p, NULL, 10);` |
| 1807 | `-p` | `idx = strtol(p, NULL, 10);` |
| 1861 | `-C` | `idx = strtol(p, NULL, 10);` |
| 2119 | `-t` | `int u_nb = strtol(track_metadata_ptr[i], &end, 10);` |

**What happens:** on a 64-bit `long`, `strtol()` returns the whole value and
the assignment keeps its low 32 bits, so a value past `INT_MAX` becomes
whatever it wraps to, and the range check after it tests that instead. The
argument is then used, with exit 0, as a value the caller did not type.

**How to reproduce:** on a build of [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), with any disc image and `-d
disc.cue -I -N -A -U -s 0`:

- `-c 4294967297/4294967297`: exit 0, `Disc number:    1`, and the log and CUE
  names lose their `CD` suffix, because the total read as 1.
- `-c 1/4294967298`: exit 0, disc 1 of 2.
- `-P 4294967296`: exit 0, `Paranoia level: none`. `-P 4294967297`: level 1.
- `-t 4294967297=title=x` and `-p 4294967297=drop`: exit 0, applied to track 1.
- `-R 4294967297`: exit 0, release 1.
- `-c 2147483648/2147483648`: refused, but as `Invalid discnumber
  -2147483648`, a number the caller did not type.

And one shape beside them: `av_strtok()` skips a leading delimiter, so `-c /2`
reads its total as the disc number and gives exit 0 and `Disc number:    2`.

**What the fork did:** each is read with `strtoll()` into a `long long` and
range-checked before it is narrowed, and refused with the message a smaller bad
value always got, printed with `%lli`, so it names the number typed; every
message that rendered before renders the same. `-c /2` is refused as `Missing
discnumber`. All in [`716a99b`](https://github.com/rmccann-hub/cyanrip/commit/716a99b), "Refuse integer arguments past INT_MAX instead
of using what they wrap to". Found on 2026-10-19, adding boundary rows to the
fork's argument probe.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 26 of 59

**Title:** The AccurateRip tally divides by a count that includes data tracks

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:366` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), in
`cyanrip_log_finish_report()`:

```c
cyanrip_log(ctx, 0, "Tracks ripped accurately: %i/%i\n", accurip_verified, ctx->nb_tracks);
```

and the partial line beside it, which divides by `ctx->nb_tracks -
accurip_verified`. `ctx->nb_tracks` is `cdio_cddap_tracks()`, every track the
drive reports (`src/cyanrip_main.c:286`), with data tracks marked inside it
(`:307`); `crip_fill_accurip()` skips a data track (`src/accurip.c:224`), so
it never gets an AccurateRip status.

**What happens:** a data track can never be counted as verified, but it is
always counted in the total. On a mixed-mode or enhanced disc whose audio
tracks all verify, the footer reads `Tracks ripped accurately: 2/3`, and a
reader of that line alone sees a track left unverified. The partial line's
denominator counts the data track too. This is read from upstream's source,
not run upstream: no disc image is in AccurateRip's database. On the fork
before its fix, the footer printed `2/3` for a three-track disc whose track 1
is data and whose two audio tracks verify, a state built the way the fork's
`tests/logrender.c` builds the footer.

**What the fork did:** both lines divide by the disc's audio tracks, the tracks
the drive reports less those it reports as data ([`779549a`](https://github.com/rmccann-hub/cyanrip/commit/779549a), "Count the
footer's AccurateRip tally over the disc's audio tracks"). A rip of some
tracks with `-l` still divides by the disc's count. Found on 2026-10-21,
answering Platterpus's question.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 27 of 59

**Title:** A value the log echoes can start a line of its own

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:207` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a), in the track block's metadata
loop:

```c
cyanrip_log(ctx, 0, "%s\n", d->value);
```

and `cyanrip_log()` itself (`src/cyanrip_log.c:524-549`), which passes the
format and its arguments to `vfprintf()` for each logfile and to `vprintf()`
for stdout as they are. Every other line that prints a tag, a path or a
library's message through `%s` does the same.

**What happens:** a value carrying a line break is written as one, so the rest
of the value is a line of the log of the value's choosing. A title given with
`-t` as `Two`, a newline and `  Accurip\:       accurately ripped`, its colon
typed as `\:` so that `-t` does not split there, puts a line shaped like the
track block's own `  Accurip:` line into the log (run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd)
on 2026-11-16, exit 0), and a
logchecker or any tool that reads the log a line at a time takes it for the
program's. A newline is not the only way in: a CD-TEXT field that carries the
byte 0x85 arrives as U+0085, NEXT LINE, because libcdio reads a cdrdao `.toc`'s
CD-TEXT as ISO-8859-1, and Python's `str.splitlines()`, among others, ends a
line there; so do a vertical tab, a form feed and U+2028. This is read from
upstream's source. On the fork, whose metadata loop and log function were
upstream's until the fix, a `.toc` whose track 1 CD-TEXT title carries 0x85
followed by `Accurip: accurately ripped (forged)` gave the log a line reading
exactly that, and a `-t` title with a newline did the same.

**What the fork did:** the log function formats each message once and writes
every `%s` argument escaped: each control character but the tab, and U+2028
and U+2029, as `<U+XXXX>`, and each byte that is not well-formed UTF-8 as
`<0xHH>`; every other conversion is `printf()`'s, so a value without those
characters is written byte for byte ([`46cec2a`](https://github.com/rmccann-hub/cyanrip/commit/46cec2a), "Escape every value the log
writes, so none can start a line of its own"). The tags written to the files
keep the value as it came. Found on 2026-10-26 by a review of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `7dbe56a`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 28 of 59

**Title:** A path over 1,003 bytes is cut there, extension and all

<!-- BODY START -->

**Where:** `src/naming.c:410` at [`7dbe56a`](https://github.com/cyanreg/cyanrip/commit/7dbe56a) and at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in
`crip_get_path()`:

```c
av_bprint_init(&buf, 0, AV_BPRINT_SIZE_AUTOMATIC);
```

`AV_BPRINT_SIZE_AUTOMATIC` limits the buffer to the one inside the `AVBPrint`
structure itself, which FFmpeg pads to 1,024 bytes, and
`av_bprint_finalize()` (`:453`) returns whatever fitted without saying that
anything did not. Every path the program writes comes from this function:
each track, the log, the CUE sheet and the cover art.

**What happens:** a path longer than 1,003 bytes is cut at byte 1,003, so the
file loses its extension and the end of its name, and every file whose path
shares those 1,003 bytes goes to the same file. Each component can be within
the 255 bytes a filesystem allows, so nothing refuses it. Run on the fork
before its fix, whose `crip_get_path()` was upstream's here: `basic.cue`, two
audio tracks, ripped with `-o flac`, an album of 200 bytes and `-D
"<root>/{album}/{album}/{album}/{album}/{album}"` from a 90-byte root, left
one file on disk, 1,003 bytes of path with no extension, a FLAC stream with
the log's text written into it. The log, the CUE sheet and both tracks had
been written to it. The rip printed `WARNING: tracks 1 and 2 resolve to the
same file` and `Rip completed:  yes (2 of 2 tracks)`, and exited 0. Run on a
build of upstream's [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-11-16, with a 92-byte root, a 200-byte
album and five `{album}` components, `-o flac`: exit 0, the same warning,
both tracks `ripped and encoded successfully!`, `Ripping errors: 0`, and one
file on disk whose path is 1,003 bytes with no extension. Which file is
written last differs from the fork's run, and the cut is the same.

**What the fork did:** `crip_get_path()` renders with
`AV_BPRINT_SIZE_UNLIMITED` and returns `NULL` if the buffer could not be
completed, so a path is either whole or not given ([`cfd738e`](https://github.com/rmccann-hub/cyanrip/commit/cfd738e), "Render a
path whole, past the 1,003 bytes an AVBPrint holds"). The same rip leaves
the log, the CUE sheet and both tracks, each under its own name. Found on
2026-10-30.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 29 of 59

**Title:** `C2 errors: unsupported by drive` is printed for a disc image, and for a drive that returns C2 pointers

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:275-276` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `cyanrip_log_start_report()`:

```c
    cyanrip_log(ctx, 0, "C2 errors:      %s by drive\n", (ctx->rcap & CDIO_DRIVE_CAP_READ_C2_ERRS) ?
                "supported" : "unsupported");
```

`ctx->rcap` is what `cdio_get_drive_cap()` returned at start-up
(`src/cyanrip_main.c:215`). Nothing else in `src/` mentions C2. No read asks
the drive for C2 pointers.

**What happens:** the line turns one capability bit into a statement about
what the drive can do. In the fork's reading of libcdio, the bit is the C2
pointers bit of the drive's capabilities mode page, 2Ah: it says what the drive
declares, not what it can do. In three cases the line says something false:

- **A disc image** has no drive and no capabilities page. libcdio's BIN/CUE
  driver answers the query with a fixed set, and that set leaves the C2 bit
  clear. With libcdio 2.1.0 the read word is `0x0701e` and the misc word is
  `CDIO_DRIVE_CAP_MISC_FILE`, "drive is really a file". So a rip of a CUE image
  says `C2 errors:      unsupported by drive`, under `Drive used:     libcdio
  CDRWIN (revision 2.1.)`.
- **A drive can deny C2 in that page and still return C2 pointers when
  asked.** The fork measured its test drive, a PIONEER BD-RW BDR-209D (revision
  1.51):
  - Page 2Ah's byte 5 is `63h` under all four page controls, so its C2
    pointers bit is 0.
  - The CD Read feature (001Eh) of GET CONFIGURATION says `C2 flags=1`.
  - A READ CD with byte 9 = `12h`, which asks for C2 error pointers, returned
    them. In four reads of four, they flagged the same three bytes of one frame
    of track 5. That frame is where that disc's rips of track 5 differed from a
    CTDB entry by three samples.
  - Every log cyanrip writes on that drive says `unsupported by drive`.
- **A failed query.** In the fork's reading of libcdio at `68ea374`
  (`lib/driver/mmc/mmc.c:866-870`), a failed MODE SENSE sets every capability
  word to `CDIO_DRIVE_CAP_ERROR`. That leaves the C2 bit clear, so the line
  says `unsupported by drive` about a drive whose answer was never read.

The other arm also claims more than is true. `supported by drive` is printed on
a rip that never asks for C2 pointers, so a reader can take it that C2 was
used.

**How to reproduce:**

- **The image case**, on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) against libcdio 2.1.0:
  1. Make a two-track image:

     ```
     ffmpeg -f lavfi -i "sine=frequency=440:duration=8:sample_rate=44100" -ac 2 -f s16le -acodec pcm_s16le disc.bin
     ```

     and a CUE sheet with `FILE "disc.bin" BINARY`, two `AUDIO` tracks, and
     `INDEX 01` at `00:00:00` and `00:04:00`.
  2. Run `cyanrip -d disc.cue -I -N -A -U -B -s 0`. It prints `C2 errors:
     unsupported by drive` and exits 0.

  The NRG and cdrdao drivers and later libcdio releases were not run.
- **The failed-query case** was not run on a drive. A preloaded
  `cdio_get_drive_cap()` that sets all three words to `CDIO_DRIVE_CAP_ERROR`
  makes the same command print `unsupported by drive`.
- **The drive case** needs a drive whose page 2Ah clears byte 5 bit 4, and
  whose READ CD still answers byte 9 = `12h` with 2,352 bytes of audio and 294
  of C2 pointers a frame. The fork's measurements above were taken with
  sg3_utils on its rig, on 2026-11-05 and 2026-11-11, not with cyanrip. Without
  such a drive they cannot be reproduced, and the case rests on the code above:
  the line's only input is the declared bit.

**What the fork did:** three changes to this one line:

- [`8499890`](https://github.com/rmccann-hub/cyanrip/commit/8499890) (2026-07-31) added `, not used` to the supported arm.
- [`819c735`](https://github.com/rmccann-hub/cyanrip/commit/819c735) (2026-10-29) prints `unknown (capabilities query failed)` when the
  read word carries `CDIO_DRIVE_CAP_ERROR`.
- [`372706f`](https://github.com/rmccann-hub/cyanrip/commit/372706f) (2026-11-13, "Say what the capabilities page declares on the C2
  errors line") says what was asked:
  - `declared supported by drive (capabilities page), not used`;
  - `not declared by drive (capabilities page, not measured)`;
  - `unknown (image)` for a disc image. The fork tells an image from a drive by
    its driver, as in item 19 ([`faec396`](https://github.com/rmccann-hub/cyanrip/commit/faec396)).
  - A failed query decides first. Log text only; no read changed.

In upstream's code the fix is this line alone. It can use the driver test
upstream already applies to the cache model (`src/cyanrip_main.c:271-274`):

```c
    int is_image = 0;
    switch (cdio_get_driver_id(ctx->cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        is_image = 1;
        break;
    default:
        break;
    }
    cyanrip_log(ctx, 0, "C2 errors:      %s\n",
                (ctx->rcap & CDIO_DRIVE_CAP_ERROR) ? "unknown (capabilities query failed)" :
                is_image ? "unknown (disc image)" :
                (ctx->rcap & CDIO_DRIVE_CAP_READ_C2_ERRS) ?
                    "declared supported by drive (capabilities page), not used" :
                    "not declared by drive (capabilities page, not measured)");
```

The wordings are the fork's; any wording that says what was asked will do.
Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) and run, this prints `unknown (disc image)` for the image
above. It prints `unknown (capabilities query failed)` under the preloaded
failure, which unchanged [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) reports as `unsupported by drive`.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 30 of 59

**Title:** A disc change mid-rip is reported as `Error ripping: Invalid argument`

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1074-1078` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in the read loop of
`cyanrip_rip_track()`:

```c
        if (get_media_changed(ctx)) {
            cyanrip_log(ctx, 0, "\nDrive media changed, stopping!\n");
            ret = AVERROR(EINVAL);
            goto fail;
        }
```

and `:903-907`, the same code in `cyanrip_rip_data_track()` with `goto end`.
Under `-l`, the loop over the listed tracks prints what comes back
(`:2425-2429`):

```c
            ret = cyanrip_rip_track(ctx, t);
            if (ret < 0) {
                cyanrip_log(ctx, 0, "Error ripping: %s\n", av_err2str(ret));
                goto end;
            }
```

**What happens:** `AVERROR(EINVAL)` renders as `Invalid argument`. So a rip
under `-l` that loses its disc ends its log on `Drive media changed,
stopping!`, then `Error ripping: Invalid argument`. That names an argument
nobody passed as the cause, right below a line that blames the device. A data
track's stop (`:905`) reaches the same line, because `cyanrip_rip_track()`
returns it (`:1001-1003`).

Without `-l`, the loop over every track does not print the return value
(`:2295-2296`, item 16), so the log stops at `Drive media changed,
stopping!`. Once that loop prints `Error ripping:` as the `-l` loop does, it
will say `Invalid argument` too.

The same two lines follow a media-change query that failed.
`get_media_changed()` counts every answer except 0 and `DRIVER_OP_UNSUPPORTED`
as a change (`:91`). So when a drive stops answering, its `DRIVER_OP_ERROR` is
logged as a changed disc and then an invalid argument. On the fork's rig on
2026-11-03, a drive failed mid-rip while the fork's stop still returned
`EINVAL`, and the fork's log ended on `Error ripping: Invalid argument`.

**How to reproduce:** no image driver reports a changed medium, so a preloaded
library answers libcdio's query instead:

```c
/* mediachanged.c: cc -shared -fPIC -o mediachanged.so mediachanged.c */
#include <stdlib.h>
#include <cdio/cdio.h>

/* Every media-change query answers $MC_ANSWER, 1 (changed) by default */
int cdio_get_media_changed(CdIo_t *p_cdio)
{
    const char *a = getenv("MC_ANSWER");
    (void)p_cdio;
    return a ? atoi(a) : 1;
}
```

The image needs two tracks and two minutes of audio, made as in item 29 with
`duration=120` and track 2's `INDEX 01` at `01:00:00`. The rip has to outlast
the once-a-second limit on the query (`:83`, `:87-88`): an 8-second image rips
before the loop asks again, and completes. On a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), on Linux,
each run below uses `-N -A -U -B -s 0 -o flac`:

- With `-l 1` and `LD_PRELOAD=./mediachanged.so`: `Drive media changed,
  stopping!`, then `Error ripping: Invalid argument`, exit 1. The log file
  ends on the same two lines, then `Log FUN512:`.
- The same without `-l`: `Drive media changed, stopping!` and no `Error
  ripping:` line; `Ripping errors: 1`, exit 1.
- `MC_ANSWER=-1` (`DRIVER_OP_ERROR`) with `-l 1`: the same two lines as the
  first run.
- Without the library, the `-l 1` rip completes with exit 0.
- A mixed-mode image whose track 1 is data, with `-l 1`: `Track 1 is data:`,
  then the same two lines, exit 1. Its data track is too short for the
  once-a-second limit, so for this run the library slept 1.1 s in its first
  call.

Not run on a drive.

**What the fork did:** two commits:

- [`30f1646`](https://github.com/rmccann-hub/cyanrip/commit/30f1646) ("Stop a lost drive's rip with EIO, not EINVAL"): each stop
  returns `AVERROR(EIO)` instead. The line then reads `Error ripping:
  Input/output error`, glibc's text, which names the device rather than the
  caller's arguments.
- [`819c735`](https://github.com/rmccann-hub/cyanrip/commit/819c735) (2026-10-29) separated a failed query from a change, as `Drive
  media change query failed (libcdio error N), stopping!`.

In upstream's code:

- Return `AVERROR(EIO)` at `:905` and `:1076`.
- Have `get_media_changed()` return libcdio's code for a failed query, `ret ==
  DRIVER_OP_UNSUPPORTED ? 0 : ret > 0 ? 1 : ret`, so each caller can tell a
  change from a failure. That includes the two `-I` loops (`:2265`, `:2373`),
  which today print `Drive media changed, stopping!` for both.

Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) and run with the library above, the first run ends
`Error ripping: Input/output error`. With `MC_ANSWER=-1` the first line becomes
`Drive media change query failed (libcdio error -1), stopping!`.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 31 of 59

**Title:** `Embedded cover art:` names the cover that was asked for, not what the file holds

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:210` and `:229-234` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `cyanrip_log_track_end()`:

```c
    if (!ctx->settings.disable_coverart_embedding && (t->art.source_url || ctx->nb_cover_arts)) {
```

```c
        if (ctx->settings.print_info_only)
            cyanrip_log(ctx, 0, "\n  Embedded cover art:\n    %s: %s\n",
                        dict_get(art->meta, "title"), art->source_url);
        else
            cyanrip_log(ctx, 0, "\n  Embedded cover art:\n    %s: %ix%i %s\n",
                        dict_get(art->meta, "title"), art->params->width, art->params->height, codec_name);
```

Compare the test that decides whether a muxer is given the picture at all,
`src/cyanrip_encode.c:1158-1159`:

```c
    if (art->pkt && cfmt->coverart_supported &&
        !ctx->settings.disable_coverart_embedding) {
```

**What happens:** the block is printed whenever there is a cover and `-G` is
not given, and it consults no output. Here are three ways it is false. The
first two were run.

- **An output that embeds no cover.**
  - These outputs have `coverart_supported` 0 (`src/cyanrip_main.c:67-79`):
    Opus, Vorbis, WAV, TTA, WavPack, AAC in ADTS, ALAC in `.m4a` and PCM. No
    picture stream is added for them, yet each track's block lists the cover.
  - With `-o opus -C Front=art.png`, both tracks' blocks read `Embedded cover
    art:` and `Front: 8x8 PNG (Portable Network Graphics) image`, and the run
    exits 0. Neither `.opus` file holds a picture: one stream each, and no PNG
    signature anywhere in the file.
  - The same happens with `-o wav`. For a control, the same cover with `-o
    flac` is in both files.
  - With several outputs, the one block speaks for all of them.
- **A picture the muxer refuses.**
  - FFmpeg's FLAC muxer will not write a GIF (`GIF image support is not
    implemented.`) and fails the header.
  - With `-o flac -C Front=art.gif`, both blocks list `Front: 8x8 CompuServe
    GIF (Graphics Interchange Format)`, and both tracks print `ripped and
    encoded successfully!`.
  - After the album summary come `Couldn't write header: Not yet implemented
    in FFmpeg, patches welcome!` and `Error writing to file: Not yet
    implemented in FFmpeg, patches welcome!`, twice each. The footer says
    `Ripping errors: 0`, the exit code is 1, and both `.flac` files are 0
    bytes.
  - The blocks were printed before the files were written. With ReplayGain on,
    the default (`src/cyanrip_main.c:194-195`), each file is written only after
    every track has been ripped (`:2306-2331`).
- **A picture the muxer drops.**
  - FFmpeg 6.1.1's FLAC muxer drops an AV1 or WebP picture with a warning, `No
    mimetype is known for stream 1, cannot write an attached picture.`, and
    writes the file without it.
  - This was measured with `ffmpeg` alone. The fork before its fix, whose
    block was upstream's, listed an AVIF cover as `Front: 8x8 Alliance for
    Open Media AV1` while neither FLAC held a picture.
  - Upstream does not get that far with an AVIF cover. A build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd)
    aborts before the first track with `free(): double free detected in tcache
    2`, exit 134, with `-o flac` or `-o pcm`. That is a separate defect: the
    cover's codec parameters are copied with `memcpy` (`src/coverart.c:62`,
    `:278`, `src/cyanrip_encode.c:1166`), so the copies share one extradata
    buffer. The fork fixed it in [`af89fcc`](https://github.com/rmccann-hub/cyanrip/commit/af89fcc); it is report 32.

The same `ffmpeg` 6.1.1, muxing each 8x8 picture into each container that
embeds covers, gives:

- FLAC keeps PNG, JPEG, BMP and TIFF. It drops AV1 and WebP, and fails on GIF.
- MP4 keeps PNG, JPEG and BMP. It fails on GIF, TIFF, AV1 and WebP.
- MP3 keeps PNG, JPEG, BMP, TIFF and GIF. It fails on AV1 and WebP.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), with the two-track image from
item 29, make a cover with `ffmpeg -f lavfi -i color=c=red:s=8x8 -frames:v 1
art.png` (or `art.gif`). Then run `cyanrip -d disc.cue -N -A -U -B -s 0 -o opus
-C Front=art.png`, and check the `.opus` files with `ffprobe`. For the refused
case, use `-o flac -C Front=art.gif`.

**What the fork did:** [`443cbeb`](https://github.com/rmccann-hub/cyanrip/commit/443cbeb) ("Embed a cover only where the output holds
it, and say so"):

- A table records which picture formats each output's muxer keeps, measured
  against FFmpeg 6.1.1.
- A cover goes only to an output that holds it.
- A user's own cover that a cover-embedding output cannot hold is refused
  before the rip.
- The block lists the cover only for the files that hold it:
  - `none (the output cannot hold a GIF picture; saved as <file>)` when no file
    does;
  - `not in the <ext> file: ...` for each file that does not.
- `-I`, which rips nothing, still says what it would embed.

In upstream's code there are two steps.

1. Count the outputs the encoder gives the picture to, with the same test as
   `src/cyanrip_encode.c:1158`. Print `none` when there are none, and name the
   outputs that lack it when only some hold it. Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) and run:
   - `-o opus` reads `Embedded cover art: none (no output embeds cover art)`;
   - `-o flac,opus` lists the cover, then `not in the opus file: that output
     embeds no cover art`.
2. For a picture that a cover-embedding muxer refuses or drops, decide before
   the rip, either refusing the cover or leaving it out of that output, and say
   so in the block. The block is printed before the file is written, so the
   muxer's result is not yet known when the block is logged.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 32 of 59

**Title:** A cover whose codec parameters carry extradata, such as an AVIF, aborts the rip with a double free

<!-- BODY START -->

**Where:** `src/coverart.c:274-278` and `:319` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `demux_image()`:

```c
    art->params = av_calloc(1, sizeof(AVCodecParameters));
    if (!art->params)
        goto end;

    memcpy(art->params, avf->streams[0]->codecpar, sizeof(AVCodecParameters));
```

```c
    avformat_close_input(&avf);
```

Then the cover's parameters are copied the same way into the stream of each
muxer that is given the cover: `src/coverart.c:62`, in `crip_save_art()`, and
`src/cyanrip_encode.c:1166`, in `cyanrip_init_track_encoding()`:

```c
    memcpy(st->codecpar, art->params, sizeof(AVCodecParameters));
```

```c
        memcpy(s->st_img->codecpar, art->params, sizeof(AVCodecParameters));
```

Each of those streams is freed with its muxer's context:
`avformat_free_context(avf)` at `src/coverart.c:107`, and
`avformat_free_context(ctx->avf)` at `src/cyanrip_encode.c:918`, in
`cyanrip_end_track_encoding()`.

**What happens:** `memcpy` copies the `extradata` pointer, not the buffer it
points to. FFmpeg's header says the struct must not be handled this way:
*"sizeof(AVCodecParameters) is not a part of the public ABI, this struct must
be allocated with avcodec_parameters_alloc() and freed with
avcodec_parameters_free()"*, and `extradata` *"will be freed by
avcodec_parameters_free()"* (`libavcodec/codec_par.h`). So one buffer has
several owners:

1. `avformat_close_input()` at `coverart.c:319` frees it with the demuxer's
   stream, while `art->params->extradata` still points to it.
2. `crip_save_art()` writes the cover file for each output
   (`src/cyanrip_main.c:2208`) from the freed buffer, then frees it again at
   `:107`.
3. Each track muxer that embeds the cover frees it again at
   `cyanrip_encode.c:918`.

Of the 8x8 covers made for this report, the PNG, JPEG, BMP, TIFF, GIF and
WebP have no extradata, so every copy holds a null pointer and nothing is
freed twice. The AVIF, an AV1 still, has 7 bytes of it.

With an AVIF cover in `-C`, on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd):

- **An album cover aborts the rip before the first track.** After `Cover art
  destination(s):` and the cover's path, glibc prints `free(): double free
  detected in tcache 2`, and the exit code is 134 (SIGABRT). It did so in all
  15 runs: three each with `-o flac`, `-o pcm`, `-o mp3` and `-o opus`, and one
  each with `-o flac`, `-o mp3` and `-o flac -G`.
  - `-o opus` aborts too, though Opus embeds no cover: the cover file is saved
    for every output (`src/cyanrip_main.c:2197-2216`).
  - `-G`, which turns embedding off, aborts the same way, for the same reason.
  - `-I` exits 0. It saves nothing and opens no muxer.
- **A track's own cover aborts after the rip.** With `-C 1=art.avif -o flac`,
  no cover file is saved. Both tracks are written, the footer says `Ripping
  errors: 0` and `Ripping finished at ...`, and then glibc aborts, exit 134,
  in all four runs. Its message varied: `double free or corruption (out)` once
  and `corrupted size vs. prev_size in fastbins` three times. In two more runs
  under gdb, the abort was in `cyanrip_end_track_encoding()`, called at
  `src/cyanrip_main.c:2480`, once freeing the muxer's context
  (`cyanrip_encode.c:918`) and once the encoder's (`:914`). That is before the
  log is closed (`:2484`). The same cover with `-o opus`, which gives it to no
  muxer, exits 0.
- **The log file and the CUE sheet are 0 bytes** after every one of the 19
  aborted runs here. The log is written through stdio and closed in
  `cyanrip_log_end()` (`src/cyanrip_log.c:468`), which an abort never reaches.
  So the only record of the run is what reached the terminal.
- **The cover file saved before the abort is not the cover.** It is 312
  bytes, where the source is 316. Its `av1C` box is empty, 8 bytes of header,
  where the source's holds `81 00 0c 00`. Valgrind reports
  `avformat_write_header()`, called at `coverart.c:79`, reading the block that
  `coverart.c:319` freed.

Each of those seven covers was given to the same `-o mp3` rip: only the AVIF
aborts. The WebP exits 1 at `Error writing packet: Invalid argument!`, the MP3
muxer refusing that picture, as item 31 says; that is not this defect. The
other five exit 0.

Where the damage shows is not fixed. The album-cover command was run twice
under gdb, with its default settings, which turn off address randomisation.
Once it aborted as the plain runs do, with glibc's `free(): double free
detected in tcache 2` inside `avformat_free_context()`, called by
`crip_save_art()` at `coverart.c:107`. The other time it got past the cover's
save, printed `Tracks:`, and died of SIGSEGV in `free()`, called from
libavfilter's `avfilter_graph_create_filter()` by `init_filtering()`
(`src/cyanrip_encode.c:358`), for `cyanrip_initialize_ebur128()`
(`src/cyanrip_main.c:2256`), with no glibc message. So a run that does not
print `double free` has not escaped it.

Only a cover given as a file was run. A cover given as a URL, or fetched from
the Cover Art Archive, reaches the same `demux_image()` (`coverart.c:401`,
and `:433` for a track's cover), so the code is the same for those; they were
not run.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), with the two-track image from
item 29:

```
ffmpeg -f lavfi -i "sine=frequency=440:duration=8:sample_rate=44100" -ac 2 -f s16le -acodec pcm_s16le disc.bin
```

and a CUE sheet with `FILE "disc.bin" BINARY`, two `AUDIO` tracks, and `INDEX
01` at `00:00:00` and `00:04:00`. Make the cover with libaom, which this
`ffmpeg` has:

```
ffmpeg -f lavfi -i color=c=red:s=8x8 -frames:v 1 -c:v libaom-av1 -still-picture 1 art.avif
```

`ffprobe` gives its stream as `codec_name=av1`, `extradata_size=7`. Then:

```
cyanrip -d disc.cue -N -A -U -B -s 0 -o flac -C Front=art.avif
```

After the usual start-up report, its output ends:

```
Gaps:
    None signalled

Cover art destination(s):
    Unknown disc (ONPX) [FLAC]/Front.avif
free(): double free detected in tcache 2
```

and it exits 134. The same command with an 8x8 PNG cover rips both tracks and
exits 0.

To see every owner, `valgrind --freelist-vol=2000000000` on the same command
reports, among others:

```
Invalid read of size 2
   ...
   by 0x...: avformat_write_header (in .../libavformat.so.60.16.100)
   by 0x...: crip_save_art (coverart.c:79)
 Address 0x... is 0 bytes inside a block of size 71 free'd
   ...
   by 0x...: avformat_close_input (in .../libavformat.so.60.16.100)
   by 0x...: demux_image (coverart.c:319)
 Block was alloc'd at
   ...
   by 0x...: avformat_find_stream_info (in .../libavformat.so.60.16.100)
   by 0x...: demux_image (coverart.c:268)

Invalid free() / delete / delete[] / realloc()
   ...
   by 0x...: avformat_free_context (in .../libavformat.so.60.16.100)
   by 0x...: crip_save_art (coverart.c:107)
```

and three invalid frees in all (`-s`). Valgrind's allocator does not abort,
so that run completes with exit 0. On an unoptimized build
(`--buildtype=debug`) of the same tree, a gdb breakpoint on `free()` for that
one pointer, which returns without freeing, counts four frees in a two-track
FLAC rip: `demux_image` (`coverart.c:319`), `crip_save_art` (`:107`), and
`cyanrip_end_track_encoding` (`cyanrip_encode.c:918`) once for each track.

**What the fork did:** [`af89fcc`](https://github.com/rmccann-hub/cyanrip/commit/af89fcc) ("Give each cover art output its own codec
parameters", 2026-10-27):

- `demux_image()` allocates the cover's parameters with
  `avcodec_parameters_alloc()` and fills them with `avcodec_parameters_copy()`,
  a deep copy that owns its own extradata.
- `crip_save_art()` and `cyanrip_init_track_encoding()` copy into their
  stream's parameters with `avcodec_parameters_copy()`, and log an error and
  fail if the copy does.
- `crip_free_art()` frees them with `avcodec_parameters_free()`.
- A test rips with an 8x8 AVIF cover and checks that the saved cover keeps the
  source's packet and extradata hashes.

In upstream's code the change is the same three copies and the one free.
[`af89fcc`](https://github.com/rmccann-hub/cyanrip/commit/af89fcc)'s two source files apply to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) as they stand, with line
offsets only. Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) and run:

- The command above exits 0 with `-o flac`, `-o pcm` and `-o opus`, and with
  `-G`. The saved `Front.avif` is byte-identical to `art.avif`.
- `-C 1=art.avif -o flac` exits 0, with a 4,014-byte log.
- Valgrind reports `0 errors from 0 contexts` for the FLAC run.
- `-o mp3` exits 1 at `Error writing packet: Invalid argument!`. That is the
  MP3 muxer refusing an AV1 picture, which is item 31, not this defect.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 33 of 59

**Title:** A failed AccurateRip query can print a line holding only `!`, and log `AccurateRip: disabled`

<!-- BODY START -->

**Where:** `src/accurip.c:160-162` and `:168-173` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in
`crip_fill_accurip()`:

```c
        else
            cyanrip_log(ctx, 0, "Unable to get AccuRIP DB data: %s\n!\n",
                        curl_easy_strerror(res));
```

```c
    res = curl_easy_getinfo(curl_ctx, CURLINFO_CONTENT_TYPE, &content_type);
    if (res != CURLE_OK) {
        cyanrip_log(ctx, 0, "Unable to get AccuRIP DB data: %s\n!\n",
                    curl_easy_strerror(res));
        goto end;
    }
```

**What happens:** two things.

1. **Both formats end `\n!\n`**, so each prints libcurl's message as one line
   and then a line holding only `!`. The first is the branch for a failed
   transfer whose error buffer (`CURLOPT_ERRORBUFFER`, set at `:143`) is
   empty. libcurl's page for that option says it "initializes the contents
   of the error buffer to an empty string before performing a transfer", and
   its History section that before 7.60.0, "if an error code was returned but
   there was no error detail the buffer was untouched". Its example prints
   `curl_easy_strerror()` in that case, ending in one `\n`, which this branch
   follows but for the `!`. The second format prints whenever
   `curl_easy_getinfo()` fails.
2. **The second path leaves the status unset.** It returns without setting
   `ctx->ar_db_status`, which stays `CYANRIP_ACCUDB_DISABLED`, the zero the
   context starts with. So the log's start report (`src/cyanrip_log.c:326-330`)
   says `AccurateRip:    disabled`, as it does for a rip run with `-A`, though
   the query was made and failed. The first path sets
   `CYANRIP_ACCUDB_ERROR` (`:163`), and the log says `error`.

The query runs at `src/cyanrip_main.c:2029`, before the log file is opened at
`:2083`, so the `Unable to get AccuRIP DB data:` line and its `!` reach only
the terminal. The log file has only the `AccurateRip:` line.

Neither failure was caught from the network. This report names no real
failure for which libcurl 8.5.0 leaves the error buffer empty, nor one of
`curl_easy_getinfo()` for `CURLINFO_CONTENT_TYPE`. Both were run with a
preload library that makes libcurl answer as those failures would.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), with the two-track image from
item 29, as in item 32. The preload library overrides three functions:

- `curl_easy_setopt()` keeps the error buffer's pointer, and calls libcurl's.
- `curl_easy_perform()` empties that buffer, as libcurl does, and returns
  `CURLE_COULDNT_CONNECT`. For the second path, it instead gives the write
  callback an 8-byte body and returns `CURLE_OK`.
- `curl_easy_getinfo()`, for the second path, returns `CURLE_UNKNOWN_OPTION`
  for `CURLINFO_CONTENT_TYPE`, and calls libcurl's otherwise.

Then:

```
cyanrip -d disc.cue -N -U -s 0 -o flac
```

On the first path, the terminal's output begins:

```
Checking disc.bin for cdrom...

Opening drive...
Unable to get AccuRIP DB data: Couldn't connect to server
!
cyanrip 0.9.4-rc3 (release)
```

and the log file says `AccurateRip:    error`. The second path prints the
same, with `An unknown option was passed in to libcurl`, and its log file says
`AccurateRip:    disabled`. Both rip the two tracks and exit 0.

**What the fork did:** its `.36` changes both paths.
[`55bd3235`](https://github.com/rmccann-hub/cyanrip/commit/55bd3235) ("Print a failed AccurateRip lookup on one line, with no lone !")
prints the message on one line, and [`7a318ecb`](https://github.com/rmccann-hub/cyanrip/commit/7a318ecb) ("Log AccurateRip as error when
its Content-Type cannot be read") sets the status on the second path. Run the
same way on the fork's build, each path prints one line, `Unable to get
AccuRIP DB data: Couldn't connect to server` on the first and `... An unknown
option was passed in to libcurl` on the second, and each log file says
`AccurateRip:    error`. The `!` was found on 2026-11-17, while the fork
triaged an outside review of its interface, and the unset status the same
day, while this report was drafted.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 34 of 59

**Title:** A JPEG XL cover, and four other formats, are saved under an extension no muxer takes, stopping the rip before its first track

<!-- BODY START -->

**Where:** `src/coverart.c:280-302` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `demux_image()`, which
picks the extension the cover is saved under:

```c
    /* Output extension guesswork */
    av_freep(&art->extension);
    if (art->params->codec_id == AV_CODEC_ID_MJPEG) {
        art->extension = av_strdup("jpg");
    ...
    } else if (art->params->codec_id == AV_CODEC_ID_WEBP) {
        art->extension = av_strdup("webp");
    } else if (art->params->codec_id != AV_CODEC_ID_NONE) {
        art->extension = av_strdup(avcodec_get_name(art->params->codec_id));
    } else {
```

and `:49-53`, in `crip_save_art()`, which opens a muxer for that file:

```c
    ret = avformat_alloc_output_context2(&avf, NULL, NULL, ffpath);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Unable to init lavf context: %s!\n", av_err2str(ret));
        goto fail;
    }
```

**What happens:** a codec the list does not name is saved under its codec's
name, `jpegxl` for a JPEG XL cover. Given no format, as here,
`avformat_alloc_output_context2()` picks the muxer by the file's extension,
and FFmpeg 6.1.1 has none for `.jpegxl`. Of its 189 muxers, as `ffmpeg -h
muxer=<name>` lists their extensions, none lists `jpegxl`; the image muxer,
`image2`, lists `jxl`. So the call fails with `Invalid argument`.

- **The rip stops before its first track.** An album cover is saved for each
  output before any track is read (`src/cyanrip_main.c:2197-2216`), and a
  failed save goes to `end` (`:2210-2213`). So the rip exits 1 with no track
  written, whatever the output: `-o wav` too, though WAV embeds no cover.
- **The log has no footer.** The `goto end` skips it, as item 3 says, so the
  log file stops at `Unable to init lavf context: Invalid argument!`, with no
  `Ripping errors:` line.

JPEG XL is not the only one. The same fallback names a Targa cover
`Front.targa`, a JPEG 2000 cover `Front.jpeg2000`, a Sun Raster cover
`Front.sunrast` and a JPEG-LS cover `Front.jpegls`, and each of those rips
exits 1 the same way. An SGI and a PCX cover, whose codec names are
extensions `image2` lists, are saved, and the rip exits 0. One name in the
list itself, `heif` for an HEVC cover (`:292-293`), is listed by none of
FFmpeg 6.1.1's muxers either. No HEVC cover was made to try it.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), against FFmpeg 6.1.1 and
libcdio 2.1.0, with the two-track image from item 29 and the 8x8 PNG cover
from item 31. Make a JPEG XL cover from the PNG, which `ffprobe` then gives
as `codec_name=jpegxl`:

```
ffmpeg -v error -y -i art.png -frames:v 1 art.jxl
```

Then:

```
cyanrip -d disc.cue -N -A -U -s 0 -o wav -C Front=art.jxl
```

After the usual start-up report, its output ends:

```
Gaps:
    None signalled

Cover art destination(s):
    Unknown disc (ONPX) [WAV]/Front.jpegxl
Unable to init lavf context: Invalid argument!
```

and it exits 1. Its folder holds the log file and a CUE sheet that names no
track. `-o flac` stops the same way. The same command with `art.png` saves
`Front.png`, rips both tracks and exits 0. For the other four, make
`art.tga`, `art.j2k`, `art.ras` or `art.jls` from `art.png` the same way;
`ffprobe` gives them as `targa`, `jpeg2000`, `sunrast` and `jpegls`.

**What the fork did:** [`7eb7f28`](https://github.com/rmccann-hub/cyanrip/commit/7eb7f28) ("Save a JPEG XL cover as .jxl so the
rip no longer fails", 2026-11-16):

- It adds JPEG XL to the list, as `jxl`.
- The fork's cover test now rips with each picture it loads, under `-o wav`,
  and checks that one file is saved and reads back as the same codec. Its
  pictures are a PNG and an AVIF, and a JPEG, GIF, BMP, TIFF, WebP and JPEG
  XL where the test's `ffmpeg` can make them.
- Run as above, the fork saves `Front.jxl`, rips both tracks and exits 0.
  Under `-o flac` it refuses the cover before the rip, with exit 64. FFmpeg
  6.1.1's FLAC muxer does not keep a JPEG XL picture, and the fork's fix for
  item 31 ([`443cbeb`](https://github.com/rmccann-hub/cyanrip/commit/443cbeb)) refuses a cover an output cannot hold.

That fix reached JPEG XL alone. The other four were found while this report
was drafted, on 2026-11-26, and the fork's `.36` fixes them:

- [`21513c49`](https://github.com/rmccann-hub/cyanrip/commit/21513c49) ("Save Targa, JPEG 2000, Sun Raster and JPEG-LS covers as files")
  adds the four cases this report tries below. Each cover is saved
  byte-identical to its source, and the rip exits 0.
- [`85346ac1`](https://github.com/rmccann-hub/cyanrip/commit/85346ac1) ("Refuse at load a cover no muxer can save as a file") checks
  the name with `av_guess_format()` when the cover is loaded, as this
  report's last paragraph suggests. An HEVC cover, which would be saved as
  `Front.heif`, now stops with `Unsupported cover image: HEVC, which this
  build cannot save as a file!` before the log opens, as an XPM cover does.

In upstream's code, [`7eb7f28`](https://github.com/rmccann-hub/cyanrip/commit/7eb7f28)'s change is one more case in the list:

```c
    } else if (art->params->codec_id == AV_CODEC_ID_JPEGXL) {
        art->extension = av_strdup("jxl");
```

Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) and run:

- The command above saves `Front.jxl`, byte-identical to `art.jxl`, rips both
  tracks and exits 0.
- With `-o flac` it exits 0 too, but the FLAC file holds no picture while the
  track's block lists `Front: 8x8 JPEG XL`. That is item 31.
- With four more cases the same way, `tga` for `AV_CODEC_ID_TARGA`, `j2k` for
  `AV_CODEC_ID_JPEG2000`, `ras` for `AV_CODEC_ID_SUNRAST` and `jls` for
  `AV_CODEC_ID_JPEGLS`, each of the other four covers is saved byte-identical
  to its source, and the rip exits 0.

A codec missing from the list would still fall to its name. Checking the
name with `av_guess_format()` when the cover is loaded would refuse such a
cover before the rip; that was not tried.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 35 of 59

**Title:** `-f` never tests an offset of 0, and asks libcdio for each track by its position

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:513` and `:529` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in
`search_for_offset()`:

```c
    if (guess) {
        const uint8_t *start_addr = mem + guess*4;
```

```c
        int offset = dir * (byte_off >> 2);
        if (guess == offset)
            continue;
```

and `:557-560` and `:576`, in `search_for_drive_offset()`:

```c
        lsn_t start = cdio_get_track_lsn(ctx->cdio, t_idx + 1);
        lsn_t end = cdio_get_track_last_lsn(ctx->cdio, t_idx + 1);

        if (ctx->tracks[t_idx].ar_db_status != CYANRIP_ACCUDB_FOUND)
```

```c
        cyanrip_log(ctx, 0, "Loading data for track %i...\n", t_idx + 1);
```

**What happens:** two things.

1. **An offset of 0 is never tested.** Each track is searched one way, then,
   if that finds nothing, the other (`:593-597`). The first search's guess is
   the offset found so far, which is 0 until one is found; the second's is 0.
   A guess is tested only when it is not 0 (`:513`), and the scan skips the
   guess (`:529`), so neither search tests 0. When the
   offset that matches is 0, as it is for a drive that needs none, every track
   finds nothing. The radius then doubles from 6 frames (`:632-634`) until no
   track is long enough, and the search ends `No track was long enough, unable
   to find drive offset!`, exit 1.
2. **Each track is asked for by its position, not its number.** The track
   whose AccurateRip entry is compared, `ctx->tracks[t_idx]`, is the disc's
   track `first_track_nb + t_idx` (`:306`). Its sectors are asked for as track
   `t_idx + 1`, which is the same track only on a disc numbered from 1.
   - On a CUE sheet numbered from 3, whose numbers libcdio 2.1.0 keeps, the
     search passes over the first position without a line. It then prints
     `Loading data for track 2...`, a track the disc does not have, and reads
     from sector -44857. That is libcdio's `CDIO_INVALID_LSN`, -45301, plus
     the 444 that `:571` adds at a radius of 6.
   - libcdio-paranoia's cdda library adds `Unable to access sector -44857:
     skipping...` to its messages again and again, and the search prints
     nothing more.
   - A stop is checked only after a frame's read returns (`:582`), so a SIGINT
     prints `Trying to quit` and the search keeps running.
   - Read from the code, not reached here: the third position would read track
     3, the disc's first, against track 5's entry.
   - The lines that name a track (`:576`, `:600`, `:605`, `:610`, `:614`)
     give its position plus 1, not its number.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), against libcdio 2.1.0 and
libcdio-paranoia 10.2+2.0.1. No image is in AccurateRip's database, so a
preload library answers libcurl instead. It overrides three functions:

- `curl_easy_setopt()` keeps the write callback and its data, appends the URL
  to a file, and calls libcurl's.
- `curl_easy_perform()` hands the write callback the bytes of a file, and
  returns `CURLE_OK`; with no file, it returns `CURLE_HTTP_RETURNED_ERROR`.
- `curl_easy_getinfo()` answers `application/octet-stream` for
  `CURLINFO_CONTENT_TYPE`, and calls libcurl's otherwise.

The disc is three copies of one 8-second track of pink noise:

```
ffmpeg -f lavfi -i "anoisesrc=duration=8:color=pink:sample_rate=44100:seed=1" -ac 2 -f s16le -acodec pcm_s16le track.bin
cat track.bin track.bin track.bin > offset1.bin
```

`offset1.cue` has `FILE "offset1.bin" BINARY` and tracks 01 to 03, with
`INDEX 01` at `00:00:00`, `00:08:00` and `00:16:00`. `offset3.cue` is the same
numbered 03 to 05, over a copy named `offset3.bin`.

The entry comes from a rip. With the library loaded and no file to serve,
`cyanrip -d offset1.cue -N -U -s 0 -P 0 -o wav` asks for
`dBAR-003-00000e10-00002ee1-0c001803.bin` and prints `Accurip 450:
82EB50A3` for each track. The entry served is a file in that format, with
those three disc IDs and three track entries. Each has confidence 5, a
whole-track checksum no rip gives, and `82EB50A3`. The same rip at `-s 6`
prints `EF33BB38`, for a second entry.

Then, with the `-s 0` entry served:

```
cyanrip -d offset1.cue -f -P 0
```

It tries radii of 6, 12, 24, 48 and 96 frames, finds nothing for any track,
and ends:

```
Was not able to find drive offset with a radius of 96 frames, trying again with a larger radius...
No track was long enough, unable to find drive offset!
```

with exit 1. With the `-s 6` entry, the same command ends `Drive offset of +6
found (confidence: 3)!`, exit 0.

A gdb `dprintf` on `crip_find_ar()`, with the `-s 0` entry, shows that 0 is
never tested. It logged each 450-frame checksum the first pass over track 1
tested, at a radius of 6 frames: 7,054, 3,527 each way.

- Mapped back to the sample offset of the image's own frames that gives each,
  6,467 are every offset from -3527 to +2940 except 0, each once.
- Offset 0's checksum, `82EB50A3`, the entry's, is not among them.
- The other 587 are the first scan's offsets +2941 to +3527, by their place in
  the trace. They map to no offset because their reads run past the end of
  the buffer `:550` allocates, twice the radius in frames. valgrind reports
  them as invalid reads at `:535` into that block. That over-read is a
  separate defect, which the fork has too, and is not this report's.

With `offset3.cue` and either entry, `-f -P 0` prints:

```
Searching for drive offset, enabling AccuRip and disabling MusicBrainz and Cover art fetching...
Checking offset3.bin for cdrom...

Opening drive...
Loading data for track 2...
```

and nothing more. One SIGINT after 30 s printed `Trying to quit`, and the
process was still running 30 s later, when it was killed. A backtrace taken
30 s into another such run goes from `search_for_drive_offset()` at `:579`
through `cyanrip_read_frame()` at `:486`, `cdio_paranoia_read_limited()` and
`cdio_cddap_read_timed()` to `__strncat_chk()`, appending to the cdda
library's messages: `010: Unable to access sector -44857: skipping...`, over
and over. At the default paranoia level, the same command printed nothing
more in 120 s.

**The other runs of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) above used `-P 0`.** At the default paranoia level,
its rips of these images read frames 1 to 599 of each track as zeros, frame 0
alone matching the image. So each track's `Accurip 450:` is `00000000`, and
`-f` with the `-s 6` entry finds nothing. That is consistent with item 8,
paranoia's cache model of one sector on image drivers, but these runs did not
diagnose it.

**What the fork did:** [`8610f3c`](https://github.com/rmccann-hub/cyanrip/commit/8610f3c) ("Find an offset of 0, and each track by its
own number, in -f", 2026-11-16):

- `search_for_offset()` tests its guess whatever it is, 0 included.
- `search_for_drive_offset()` asks libcdio for `t->cd_track_number`, passes
  over a track whose start or end libcdio gives as `CDIO_INVALID_LSN`, and
  names each track by `t->number`.
- A test serves an entry through a preload library. It finds +0 and +6 on a
  disc numbered from 1, and +0 on one numbered from 3.

The fork's build of 2026-11-26 ([`759e736`](https://github.com/rmccann-hub/cyanrip/commit/759e736)), at its default paranoia level,
finds +0 and +6 from both sheets above, and loads tracks 3, 4 and 5 from
`offset3.cue`.

In upstream's code the change is the same:

- Test the guess at `:513` whatever it is.
- Ask for `t->cd_track_number` at `:557-558`.
- At `:565`, pass over a track whose start or end is `CDIO_INVALID_LSN`.
- Log `t->number` at `:576`, `:600`, `:605`, `:610` and `:614`.

Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) by hand and run at `-P 0`, it finds +0 and +6 from both
sheets, each with confidence 3 and exit 0, and loads tracks 3, 4 and 5 from
`offset3.cue`.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 36 of 59

**Title:** A metadata key reaches the CUE sheet as typed, so an `-a` key can break its `REM` line or start a line of its own

<!-- BODY START -->

**Where:** `src/cue_writer.c:98-102` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `cyanrip_cue_start()`:

```c
                char *tmp = av_strdup(d->key);
                char *val = cue_str(ctx, d->value);
                for (int i = 0; tmp[i]; i++)
                    tmp[i] = av_toupper(tmp[i]);
                fprintf(ctx->cuefile[Z], "REM %s \"%s\"\n", tmp, val);
```

The loop around it (`:93-96`) writes every album tag but six as a `REM`
line, so each key given with `-a` reaches this line. The value goes through
`cue_str()` (`:48-75`), which upstream's [`bc3002e`](https://github.com/cyanreg/cyanrip/commit/bc3002e) added for this purpose:
*"CUE sheets have no way of escaping a quote inside a quoted string, so
replace them the way file names get them, and keep values on one line"*.
The key, written on the same line, goes through `av_toupper()` alone.

**What happens:** every byte of the key is written between `REM ` and the
value's opening quote.

- **A line break ends the `REM` line.** The rest of the key starts a line of
  its own. With `-a` given `we"ird`, a newline, then `key=v1`, the sheet
  holds `REM WE"IRD`, then a line `KEY "v1"`, which is no CUE command.
- **So a key can write a command.** A key of `x`, a newline, `title
  "forged"`, a newline and `rem note`, with the value `v`, writes `REM X`,
  then `TITLE "FORGED"`, then `REM NOTE "v"`. The sheet then has two
  disc-level `TITLE` lines, and the first is the key's.
- **A space splits the key.** `my key=v3` writes `REM MY KEY "v3"`, whose
  first word after `REM` is `MY`.
- **A quote and a byte outside ASCII are kept.** The quote gives `REM
  WE"IRD`, and `clé=v2` gives `REM CLé "v2"`.

The rip exits 0 and gives no warning about the key. Each key upstream's own code
sets on the album's metadata is lowercase letters and `_`, read from its
`av_dict_set()` and `READ_MB()` calls, so a rip given no `-a` writes each
`REM` key as one word. Keys given with `-t` do not reach the sheet:
`cyanrip_cue_track()` writes only the tags it names. The log's metadata block
prints the same key across two lines as well (`    we"ird`, then `key:` and
`v1`); that is item 27's defect, not this one.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), against FFmpeg 6.1.1 and
libcdio 2.1.0, with the two-track image from item 29:

```
cyanrip -d disc.cue -N -A -U -B -s 0 -o flac -D keys -L log -M sheet -a $'we"ird\nkey=v1:clé=v2:my key=v3'
```

It exits 0, and `keys/sheet.cue` begins:

```
REM MUSICBRAINZ_ID "OnpX1oVWL7CypwcIA.ZsRybkaBw-"
REM DISCID "08000802"
REM MEDIA "CD"
REM COMMENT "cyanrip 0.9.4-rc3"
REM WE"IRD
KEY "v1"
REM CLé "v2"
REM MY KEY "v3"
TITLE "Unknown disc (ONPX)"
```

The same command with `-D title` and `-a $'x\ntitle "forged"\nrem note=v'`
exits 0 and writes `REM X`, `TITLE "FORGED"` and `REM NOTE "v"` before the
sheet's own `TITLE "Unknown disc (ONPX)"`. Run on disc images only, on
2026-12-02. No CUE reader was given these sheets, so what a player or tool
makes of them was not tried.

**What the fork did:** [`52ebaff`](https://github.com/rmccann-hub/cyanrip/commit/52ebaff) ("Write a metadata key's other bytes as _
in the cue's REM", 2026-11-30) writes each byte of a key that is a letter,
in capitals, a digit or `_` as it is, and any other byte as `_`, so a key is
one word on its line. Every key cyanrip sets itself is already in that set,
so a plain rip's sheet does not change. Found by an outside audit of the
fork, whose `cue_writer.c` was upstream's here, and fixed in the fork's
`+platterpus.36` release.

In upstream's code the change is the loop at `:100-101`, with one function:

```c
static char cue_key_byte(char c)
{
    if (c >= 'a' && c <= 'z')
        return c - 'a' + 'A';
    if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_')
        return c;
    return '_';
}
```

```c
                for (int i = 0; tmp[i]; i++)
                    tmp[i] = cue_key_byte(tmp[i]);
```

Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) by hand and run with the two commands above:

- The first sheet holds `REM WE_IRD_KEY "v1"`, `REM CL__ "v2"` and `REM
  MY_KEY "v3"`.
- The second key becomes the one line `REM X_TITLE__FORGED__REM_NOTE "v"`.
- A rip with no `-a` writes a sheet byte-identical to unpatched [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd)'s.

Two keys that differ only in such bytes, such as `my key` and `my_key`, both
become `REM MY_KEY`. Refusing such a key when `-a` is parsed would avoid
that; it was not tried. Any rule that keeps the key one word on its line
will do.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 37 of 59

**Title:** `Appended:` and `Prepended:` count frames and call them silence, so 667 samples of silence are logged as `2 frames of silence`

<!-- BODY START -->

**Where:** `src/cyanrip_log.c:51-52` and `:65-66` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `print_offsets()`:

```c
    if (t->frames_before_disc_start)
        cyanrip_log(ctx, 0, "    Prepended:   %i frames of silence\n", t->frames_before_disc_start);
```

```c
    if (t->frames_after_disc_end)
        cyanrip_log(ctx, 0, "    Appended:    %i frames of silence\n", t->frames_after_disc_end);
```

Both counts are set in `setup_track_lsn()` (`src/cyanrip_main.c:1282-1283`),
without `-O`: the sectors the offset-shifted read would reach before LSN 0,
or past the disc's last sector, which are not read. The silence written in
their place is decided elsewhere, by the two fill loops of
`cyanrip_rip_track()`
(`:1047-1054` and `:1138-1143`). Each writes a whole frame of silence for
every such sector but one. For that one, the first before the disc or the
last after it, it writes `offs` bytes (`:1298-1301`): the offset less a
whole frame for each of the other sectors, from 1 to 588 samples.

**What happens:** the line gives the number of sectors, in frames, and calls
them silence. Only when the offset is a whole number of frames is that the
silence written. At `-s 667`, one frame and 79 samples:

- The read reaches two sectors past the disc's end, so the last track's
  block says `Appended:    2 frames of silence`.
- The file ends in 667 samples of silence, not 1,176. Of the track's last
  two frames, the earlier holds 509 samples of disc audio and 79 of silence.
- A reader who takes the line at its word counts 509 samples of the disc's
  audio as silence. In general the line overstates the silence by up to 587
  samples, one frame less one sample.

At `-s 1` the line says `1 frames of silence` for a single sample. The same
holds before the disc with a negative offset, in `Prepended:`. The start
report's `Overread:` line, `+2 frames` at `-s 667`, is a separate line, and
this item does not look at it.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), against FFmpeg 6.1.1 and
libcdio 2.1.0. The image is item 29's two-track sheet over 8 seconds of pink
noise, made as item 35 makes `track.bin`, so that silence written by the rip
can be told from the disc's audio: the image holds no all-zero sample within
1,462 samples of its start or 12,059 of its end.

```
ffmpeg -v error -y -f lavfi -i 'anoisesrc=duration=8:color=pink:sample_rate=44100:seed=1' -ac 2 -f s16le -acodec pcm_s16le noise.bin
```

`noise.cue` has `FILE "noise.bin" BINARY` and tracks 01 and 02, with `INDEX
01` at `00:00:00` and `00:04:00`. Then:

```
cyanrip -d noise.cue -N -A -U -B -s 667 -P 0 -o pcm -D plus667 -F '{track}' -L log
```

It exits 0, and track 2's block in `plus667/log.log` says `Appended:    2
frames of silence`. This check, run beside the image, prints `True True
667`:

```python
img = open('noise.bin', 'rb').read(); pcm = open('plus667/2.pcm', 'rb').read()
start = (300 * 588 + 667) * 4   # track 2's first sample, plus the offset
inside = len(img) - start       # the bytes of it the image holds
print(pcm[:inside] == img[start:], pcm[inside:] == bytes(len(pcm) - inside), (len(pcm) - inside) // 4)
```

So the file is the disc's audio from track 2's start plus 667 samples, to
the disc's end, then 667 zero samples. The same way, each line below was
compared with the silence its file holds:

| `-s` | line | silence in the file |
|---|---|---|
| 667 | `Appended:    2 frames of silence` | the last 667 samples |
| 1 | `Appended:    1 frames of silence` | the last sample |
| 588 | `Appended:    1 frames of silence` | the last 588 samples |
| 1176 | `Appended:    2 frames of silence` | the last 1,176 samples |
| -667 | `Prepended:   2 frames of silence` | the first 667 samples |
| -1 | `Prepended:   1 frames of silence` | the first sample |
| -588 | `Prepended:   1 frames of silence` | the first 588 samples |

Every other sample of each file is the image's. `-P 0` lets the files be
compared with the image: item 35 found that at the default level [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd)
reads such images back as zeros. The line does not depend on it: at the default
level `-s 667` prints the same `Appended:    2 frames of silence`. Run on
disc images only, on 2026-12-02, and not on a drive. +667 is the offset the
fork's test drive is ripped at.

**What the fork did:** [`b7d0929`](https://github.com/rmccann-hub/cyanrip/commit/b7d0929) ("Count Appended and Prepended silence in
samples, not frames", 2026-11-30) works the silence out from the two fill
loops as they are written, and gives both counts:

```
    Appended:    667 samples of silence (2 frames past the last audio sector, not read)
    Prepended:   667 samples of silence (2 frames before LSN 0, not read)
```

with `sample` and `frame` for a count of 1. The fork's test rips at eight
offsets, four each way, and checks each file against the image, as above.
Found by an outside audit of the fork, whose lines were upstream's here, and
fixed in the fork's `+platterpus.36` release, with a wording agreed with the
fork's consumer, Platterpus. A tool that reads upstream's two lines would
have to take the new form.

In upstream's code the change is `print_offsets()` alone:

```c
static long crip_silence_samples(int frames, ptrdiff_t offs, int before)
{
    const long whole = CDIO_CD_FRAMESIZE_RAW;
    const long part = offs ? (before ? -offs : offs) : whole;
    return ((frames - 1) * whole + part) / 4;
}
```

```c
    if (t->frames_before_disc_start) {
        const long n = crip_silence_samples(t->frames_before_disc_start,
                                            t->partial_frame_byte_offs, 1);
        cyanrip_log(ctx, 0, "    Prepended:   %li %s of silence (%i %s before LSN 0, not read)\n",
                    n, n == 1 ? "sample" : "samples", t->frames_before_disc_start,
                    t->frames_before_disc_start == 1 ? "frame" : "frames");
    }
```

and the same for `Appended:`, with `0` for `before` and `past the last audio
sector`. Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) by hand and run, each row of the table prints
the silence its file holds: `667 samples of silence (2 frames past the last
audio sector, not read)`, `1 sample of silence (1 frame past ...)`, `588
samples ... (1 frame ...)`, `1176 samples ... (2 frames ...)`, and the same
counts `before LSN 0`. All 14 files of those seven rips are byte-identical
to unpatched [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd)'s. Any wording that counts the silence in samples will do.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 38 of 59

**Title:** `-f`'s scan reads up to 2,348 bytes past the end of its buffer

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:524` and `:532-535` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `search_for_offset()`:

```c
    for (int byte_off = ((dir < 0) * 4); byte_off < bytes; byte_off += 4) {
```

```c
        const uint8_t *start_addr = mem + dir * byte_off;
        uint32_t accurip_v1 = 0x0;
        for (int j = 0; j < (CDIO_CD_FRAMESIZE_RAW >> 2); j++)
            accurip_v1 += AV_RL32(&start_addr[j*4]) * (j + 1);
```

and the buffer it scans, allocated at `:550` in `search_for_drive_offset()`:

```c
    uint8_t *mem = av_malloc(2 * range * CDIO_CD_FRAMESIZE_RAW);
```

whose middle the calls at `:593-597` pass as `mem`, with half its size as
`bytes`:

```c
        found = search_for_offset(t, &offset, mem + (bytes >> 1), dir, offset_found_samples,
                                  range * CDIO_CD_FRAMESIZE_RAW);
```

**What happens:** each step of the scan checksums a window of one frame, 588
samples read forward from `start_addr`.

- **Forward** (`dir` is +1), `byte_off` runs to `bytes - 4`, so the last
  window starts 4 bytes before the buffer's end and reads 2,348 bytes past
  it. Every window for an offset above (radius - 1) x 588 samples crosses
  the end. At the first radius, 6 frames, the buffer is 28,224 bytes, and
  the windows for +2941 to +3527, 587 of them, cross it.
- **Backward**, every window ends at or before the middle, so that scan
  stays inside.

The forward scan reaches those windows whenever nothing before them matches.
Each track is scanned forward first unless a negative offset has already been
found (`:589`). So a search reads past the end at least once when the offset
it finds is negative, or lies past the first radius's last whole frame, and
at every radius when it is 0, which item 35 shows is never found. The search
for +6 below stays inside: its first scan matches before the edge.

Read from the code, not seen here: the checksum of a window that crosses the
end is taken partly over heap bytes that are not the disc's. In the runs
below no such window matched, nothing crashed, and each search found the
offset its entry was made at.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), against FFmpeg 6.1.1, libcdio
2.1.0, libcdio-paranoia 10.2+2.0.0 and valgrind 3.22.0, on x86-64, with
item 35's `offset1.cue` and its preload library standing in for libcurl. The
entry comes from a rip, as in item 35. With the library loaded and no entry
to serve,

```
cyanrip -d offset1.cue -N -U -s -6 -P 0 -o wav -D e_m6 -L log
```

prints `Accurip 450: 83895208` for each track. Served an entry with those
three disc IDs and three tracks, each at confidence 5 with that checksum:

```
valgrind --error-exitcode=1 cyanrip -d offset1.cue -f -P 0
```

exits 1. Its output, trimmed:

```
Loading data for track 1...
Data loaded, searching for offsets...
==16669== Invalid read of size 16
==16669==    at 0x11AE38: search_for_offset (cyanrip_main.c:535)
==16669==    by 0x11548F: search_for_drive_offset (cyanrip_main.c:593)
==16669==    by 0x11548F: main (cyanrip_main.c:2035)
==16669==  Address 0x148921b4 is 28,212 bytes inside a block of size 28,224 alloc'd
==16669==    at 0x484E366: posix_memalign (in /usr/libexec/valgrind/vgpreload_memcheck-amd64-linux.so)
==16669==    by 0x6DC4C14: av_malloc (in /usr/lib/x86_64-linux-gnu/libavutil.so.58.29.100)
==16669==    by 0x1148FC: search_for_drive_offset (cyanrip_main.c:550)
==16669==    by 0x1148FC: main (cyanrip_main.c:2035)
...
Offset of -6 found in track 1, trying to confirm with another track
...
Drive offset of -6 found (confidence: 3)!
...
==16669== ERROR SUMMARY: 86730 errors from 2 contexts (suppressed: 0 from 0)
```

The second context is a second 16-byte load at `:535`, at the same address.
The compiler vectorised the loop, so each load reads 16 bytes, and the first
reported starts 12 bytes before the block's end; memcheck prints only the
first error of each context.

- **An entry made at `-s 2941`** (`Accurip 450: 9281E7D8`): `Was not able to
  find drive offset with a radius of 6 frames, trying again with a larger
  radius...`, then `Drive offset of +2941 found (confidence: 3)!`, and
  `260190 errors from 2 contexts`, exit 1. That is three times the -6 count:
  at radius 6 each of the three tracks is scanned forward to its end, where
  the -6 search does that for track 1 alone.
- **An entry made at `-s 6`** (`Accurip 450: EF33BB38`, item 35's): `Drive
  offset of +6 found (confidence: 3)!` and `0 errors from 0 contexts`, exit
  0.
- **An AddressSanitizer build** (`meson setup build-asan
  -Db_sanitize=address -Db_lundef=false`), with the -6 entry, stops at the
  first read past the end, exit 1: `heap-buffer-overflow`, `READ of size 4`
  in `search_for_offset ../src/cyanrip_main.c:535`, called from `:593`,
  `located 0 bytes after 28224-byte region`. It stops at the same read at
  the default paranoia level, without `-P 0`.

`-P 0` is used so that the rip gives the entry's checksums, as in item 35;
the scan's bounds do not depend on what was read. Run on disc images only, on
2026-12-02, and not on a drive. The scan works on the buffer after its frames
are read, so a drive changes what the buffer holds, not where the scan reads;
that is read from the code.

**What the fork did:** [`80981d3`](https://github.com/rmccann-hub/cyanrip/commit/80981d3) ("Stop -f's scan where its frame would leave
the buffer", 2026-11-30) stops the forward scan at the last window inside the
buffer, `bytes - CDIO_CD_FRAMESIZE_RAW`. An offset in the last frame is then
found at the next radius, twice as wide, as it already was: at the smaller
radius its window was not wholly the disc's. The backward scan is unchanged,
and no read of the drive changes. The guess tested at `:513-517` is an offset
a scan at the same radius found, so its window is inside too. The fork's test
finds +2940 and -3527 at radius 6 and +2941 at radius 12, and runs the +2941
search under memcheck. Found on 2026-11-26 while item 35 was drafted: its
trace of the first scan mapped 587 checksums to no offset, and memcheck on a
build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) reported these reads. Fixed in the fork's
`+platterpus.36` release.

In upstream's code the change is the loop's bound at `:524`:

```c
    const int last = dir > 0 ? bytes - CDIO_CD_FRAMESIZE_RAW : bytes - 4;
    for (int byte_off = ((dir < 0) * 4); byte_off <= last; byte_off += 4) {
```

Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) by hand and run the same way, memcheck reports `0
errors from 0 contexts`, exit 0, for each of the three entries. Each search
finds the same offset as before, and +2941 is still found at radius 12, after
`Was not able to find drive offset with a radius of 6 frames`.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 39 of 59

**Title:** A cover fetched by URL leaks that URL, which LeakSanitizer reports at exit

<!-- BODY START -->

**Where:** `src/coverart.c:246` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `fetch_image()`:

```c
    art->source_url = av_strdup(final_url);
```

`final_url` is the URL the transfer ended at, from `CURLINFO_EFFECTIVE_URL`
(`:216-217`). For a cover `-C` names by URL, `art->source_url` already holds
a string of the art's own: `main()` copies each `-C` value into it, at
`src/cyanrip_main.c:2018` for an album cover and `:2186` for a track's,

```c
        ctx->cover_arts[i].source_url = av_strdup(cover_arts[i].source_url);
```

and `crip_fill_coverart()` (`coverart.c:394`) and
`crip_fill_track_coverart()` (`:426`) pass that string to `fetch_image()`
as `own_url`. Line 246 writes the new copy over it without freeing it, and
`crip_free_art()` (`coverart.c:120`) frees only the new one. The line is
upstream's [`3bfdd7d3`](https://github.com/cyanreg/cyanrip/commit/3bfdd7d3) (2020-11-01).

**What happens:** each cover named by a URL loses one allocation, the URL's
length plus one byte, held until the process exits.

- **Under LeakSanitizer**, which an AddressSanitizer build runs at exit by
  default on Linux, the rip ends with `Direct leak of 33 byte(s) in 1
  object(s)`, allocated at `cyanrip_main.c:2018`, and exits 1 where it would
  exit 0. The 33 bytes are `http://127.0.0.1:38080/front.png` and its
  terminating NUL.
- **One allocation per cover.** With `Front`, `Back` and track 1's cover each
  named by URL, it reports `95 byte(s) leaked in 3 allocation(s)`: 65 bytes in
  2 from `:2018` and 30 in 1 from `:2186`.
- **A build without a sanitizer shows nothing.** The same rip exits 0.
- **What the rip writes is the same.** In both builds the saved cover is the
  bytes the server sent, and the tracks' audio is the same.

A cover fetched from the Cover Art Archive loses nothing, read from the code
and not run: its art is the next unused entry of `ctx->cover_arts`
(`coverart.c:366`), whose `source_url` is still null in a context
`av_mallocz()` made.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) with AddressSanitizer (`meson
setup build-asan -Db_sanitize=address -Db_lundef=false`), with GCC 13.3.0 on
x86-64, against FFmpeg 6.1.1, libcdio 2.1.0 and libcurl 8.5.0, and the
two-track image from item 29. Serve an image over HTTP on the loopback: here
Python's `http.server`, on port 38080, answered every `GET` with an 8x8 PNG.
Then:

```
cyanrip -d disc.cue -N -A -U -B -s 0 -o flac -D out -F '{track}' -L log -C Front=http://127.0.0.1:38080/front.png
```

It asks the server once, rips both tracks with `Ripping errors: 0`, saves
`out/Front.png` byte for byte as served, and exits 1. Its output ends,
trimmed:

```
==23836==ERROR: LeakSanitizer: detected memory leaks

Direct leak of 33 byte(s) in 1 object(s) allocated from:
    #0 0x7f3ca18fc778 in realloc ../../../../src/libsanitizer/asan/asan_malloc_linux.cpp:85
    #1 0x7f3c9de60056 in av_strdup (/lib/x86_64-linux-gnu/libavutil.so.58+0x60056)
    #2 0x56293d934d77 in main ../src/src/cyanrip_main.c:2018
    ...

SUMMARY: AddressSanitizer: 33 byte(s) leaked in 1 allocation(s).
```

Frame `#2` needs `ASAN_OPTIONS=fast_unwind_on_malloc=0`; with ASan's
defaults the trace stops at `av_strdup`, and the rest is the same. Adding
`-C Back=http://127.0.0.1:38080/back.png -C 1=http://127.0.0.1:38080/t1.png`
gives the three allocations above. The same command on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd)
without the sanitizer exits 0 and prints no report. Each run set
`no_proxy='*'`, so libcurl asked the loopback server directly. Run on disc
images only, on 2026-12-09, and not on a drive; the cover's fetch does not
read the drive, which is read from the code.

**What the fork did:** [`f0bcf346`](https://github.com/rmccann-hub/cyanrip/commit/f0bcf346) ("Free a fetched cover's URL before
replacing it", 2026-12-09) frees the old URL first. The fork's test of it,
added in [`0d4d960b`](https://github.com/rmccann-hub/cyanrip/commit/0d4d960b), rips with `-C` naming a URL on a loopback server of its
own and checks for one request, exit 0 and the served bytes. In the fork's
AddressSanitizer build, without the free, the rip it runs reports `Direct
leak of 33 byte(s)` and ends by SIGABRT; with the free it exits 0. Found by the fork's sanitizer sweep of its tests,
when a test of the fork's User-Agent became the first to fetch a cover by
URL: every cover its tests had used was a file. Not yet in a published
release of the fork.

In upstream's code the change is one line, added before `:246`:

```c
    av_free(art->source_url);
    art->source_url = av_strdup(final_url);
```

A Cover Art Archive fetch's art has no URL, so there the free is of a null
pointer and does nothing. `own_url` points to the string freed and is not
read after `:246`, and neither caller reads its own copy of the pointer
after the call (`:387-404`, `:417-436`).

Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) by hand and run the same way under AddressSanitizer:

- The command above exits 0 with no LeakSanitizer report, after one request,
  and saves the same `Front.png`.
- With the three covers by URL, it exits 0 with no report, where unpatched
  [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) reports 95 bytes in 3 allocations.
- In both, each track's decoded audio, each saved cover and the CUE sheet
  are byte-identical to the unpatched build's. The logs differ only in the
  output folder's name, the times, and the `Log FUN512:` checksum over them.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 40 of 59

**Title:** A second Ctrl-C kills cyanrip by the signal: `signal()` gives a one-shot handler in upstream's own build

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1467` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), the only signal
installation:

```c
    if (signal(SIGINT, on_quit_signal) == SIG_ERR)
```

and the handler, `on_quit_signal()` at `:1250-1258`, whose first arm is
meant for the second Ctrl-C:

```c
    if (quit_now) {
        cyanrip_log(NULL, 0, "Force quitting\n");
        exit(1);
    }
```

Upstream builds with `c_std=c99` (`meson.build:3`) and passes
`-D_XOPEN_SOURCE=700` (`src/meson.build:2`). With a strict `-std=c99` and
`_XOPEN_SOURCE` defined, glibc does not define `_DEFAULT_SOURCE`, and its
`signal()` then has System V semantics: the handler is installed with
`SA_RESETHAND`, so the kernel puts back the default action as it delivers the
first signal.

**What happens:** the first Ctrl-C runs the handler, which prints `Trying to
quit` and sets `quit_now`, and SIGINT's disposition is then the default. The
second Ctrl-C never reaches the handler: it terminates cyanrip by the signal.
*"Force quitting"* never prints, `exit(1)` never runs, and a caller sees a
death by SIGINT where the code means an exit with status 1.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), with GCC 13.3.0 on x86-64,
against FFmpeg 6.1.1, libcdio 2.1.0 and libcdio-paranoia 10.2+2.0.0. A
two-signal race against a rip of an image is lost: a two-track image rips in
0.35 s. So a preloaded library held cyanrip's first read of the image for as
long as a file existed. It is the fork's `tests/badsector.c` with
`CRIP_READ_HOLD`, and it resumes its wait after a signal, so neither signal
cuts the read short. The image was the fork's `tests/fixtures/cdda.bin`
behind a one-track `cdda.cue`, and the command was:

```
cyanrip -d cdda.cue -N -A -U -B -s 0 -o flac -D out -F '{track}' -L log
```

With the read held, the process's `SigCgt` mask in `/proc/<pid>/status` had
SIGINT's bit set. After one `kill -INT`, cyanrip printed `Trying to quit` and
was still running, and SIGINT's bit was clear. A second `kill -INT` ended it
killed by SIGINT, with no `Force quitting` and no log file. Run on
2026-12-19, on disc images only; the disposition does not depend on the
drive.

**What the fork did:** [`cbe9be3f`](https://github.com/rmccann-hub/cyanrip/commit/cbe9be3f) ("Install the stop handlers with sigaction
so a second signal lands", 2026-12-13) installs the handlers with
`sigaction()`, with no `SA_RESETHAND` and, as before, no `SA_RESTART`;
Windows, which has no `sigaction()`, keeps `signal()`. The fork found it
reading why a stop on its rig left a log with no footer. Its test,
`sc_repeated_sigterm`, sends two Ctrl-Cs while the same preloaded library
holds a read and wants the second to quit at once with exit 1; with `signal()`
put back it gets a death by SIGINT and fails. The same harness as above, on
the fork's build: SIGINT's bit stays set after the first signal, and the
second ends the process with exit 1. In the fork since `+platterpus.39`,
released on its beta channel on 2026-12-17.

In upstream's code the change is at `:1467`:

```c
    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_handler = on_quit_signal;
    sigemptyset(&sa.sa_mask);
    if (sigaction(SIGINT, &sa, NULL) < 0)
        cyanrip_log(ctx, 0, "Can't init signal handler!\n");
```

Building with `_DEFAULT_SOURCE` would give BSD semantics too, with
`SA_RESTART`, which restarts an interrupted read instead of returning early.
The handler's own calls stay what report 1 says they are: `cyanrip_log()` and
`exit()` are not async-signal-safe, and this change does not make them so.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 41 of 59

**Title:** One unreadable sector at the start of a track, and tracks with nothing wrong are ripped byte-reversed

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:233` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `cyanrip_ctx_init()`:

```c
    int ret = cdio_cddap_open(ctx->drive);
```

which nothing afterwards checks for a byte order the library gave up on. As
it opens a disc, libcdio-paranoia guesses the drive's byte order from the
first five sectors of each audio track (`data_bigendianp()`, in its
`lib/cdda_interface/common_interface.c`). Where one of them cannot be read,
it leaves `bigendianp` at -1, unknown, and `cdio_cddap_read_timed()` then
swaps every sample whose order is not the host's. On a little-endian host, -1
is swapped like big-endian data.

**What happens:** one unreadable sector among the first five of any audio
track, and the audio read is byte-reversed, which plays as noise. The track
with the bad sector need not be the one ripped.

- **Track 1 alone, with track 2's first sector unreadable:** 599 of track 1's
  600 sectors are the disc's bytes with each pair swapped.
- **The disc's first sector unreadable:** tracks 2 and 3 are byte-reversed
  from end to end.
- The rip does count errors, and exits 1. Nothing says that the whole of a
  track is affected: `Ripping errors:` is a handful.

**How to reproduce:** on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), with GCC 13.3.0 on x86-64,
against FFmpeg 6.1.1, libcdio 2.1.0 and libcdio-paranoia 10.2+2.0.1. No disc
to hand has such a sector, so two preloaded libraries stood in for one: the
fork's `tests/badsector.c`, which fails every read of a named sector, and
`tests/imagecap.c`, which has the image taken for a drive, so that paranoia
keeps the settings a drive gets. The image is the fork's
`tests/fixtures/cdda.bin` three times over, behind a CUE sheet of three
600-sector tracks:

```
CRIP_IMAGE_AS_DRIVE=1 CRIP_BAD_PATH=o.bin CRIP_BAD_SECTOR=600 \
LD_PRELOAD=badsector.so:imagecap.so \
cyanrip -d o.cue -N -A -U -B -s 0 -l 1 -o pcm -D out -F '{track}' -L log
```

Compare `out/1.pcm` with the first 600 sectors of `o.bin`. With no bad
sector, all three tracks are byte for byte the image's. Run on 2026-12-28, on
disc images only. That a drive goes the same way is read from the library,
whose `cdio_cddap_open()` guesses for a drive as it does for an image. It
takes a sector the drive refuses outright; most damage a drive reads through.

**What the fork did:** [`5db2b41a`](https://github.com/rmccann-hub/cyanrip/commit/5db2b41a) ("Take an unknown byte order as the
standard's", 2026-12-28) sets an unknown order to 0, low byte first, which is
how `READ CD` returns a sample. An order the library did guess is left alone.
Its test, `sc_bad_sector_byte_order`, compares the audio with the image. In the fork's
`+platterpus.42`, released 2026-12-29.

In upstream's code the change goes after the drive is opened, for instance
after `cdio_cddap_verbose_set()` at `:240`:

```c
    if (ctx->drive->bigendianp == -1)
        ctx->drive->bigendianp = 0;
```

Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) by itself and run the same way, track 1 differs from the
image in one sector, its last, where all 600 differed; and with the
disc's first sector unreadable, tracks 2 and 3 are the image's bytes. With no
bad sector the output is unchanged. The library also asks for those five
sectors again before every read while the order is unknown, which this ends.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 42 of 59

**Title:** One unreadable sector among a track's first few, and the rip never moves on

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:474-487` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), `status_cb()` and the
read in `cyanrip_read_frame()`:

```c
    data = (void *)cdio_paranoia_read_limited(ctx->paranoia, &status_cb,
                                              ctx->settings.max_retries);
```

which does not return. The fault behind it is libcdio-paranoia's: a seek
empties the audio paranoia has verified, its root, and cyanrip seeks at the
start of every track (`:1028`). Where the frame then asked for cannot be
verified within the retry limit, `verify_skip_case()` writes silence after
the end of the root, and takes the end of an empty root as word 0, the start
of the disc (`lib/paranoia/paranoia.c:2411` in 10.2+2.0.1; the same in
10.2+2.0.2 and on its master on 2026-12-28). It adds two sectors a time from
there, with the whole retry limit before each, until it reaches the frame.

**What happens:** with one unreadable sector among the first three of a track
that does not start the disc, the rip stops making progress there. By that
reading it would end, thousands of rounds of retries later; it had not in the
45 seconds it was given, where a bad sector in the middle of the track costs
about two.

- **One Ctrl-C does not end it.** `quit_now` is looked at between frames, and
  the frame does not come back.
- **A drive that stops answering does the same**, if it does so where a track
  starts and does not say that its disc is gone.
- With the disc's own first sector unreadable the rip ends, and with item
  41's change applied the first 14 sectors of track 1 are wrong for the one
  that is bad. The library copies half of a block there (`:2466`, fixed on
  its master).

**How to reproduce:** as item 41, whole disc, with the first or the third
sector of track 2 unreadable:

```
CRIP_IMAGE_AS_DRIVE=1 CRIP_BAD_PATH=o.bin CRIP_BAD_SECTOR=602 \
LD_PRELOAD=badsector.so:imagecap.so \
cyanrip -d o.cue -N -A -U -B -s 0 -o pcm -D out -F '{track}' -L log
```

Both were still running after 45 s, and 1 s after one `kill -INT`. With no
bad sector the same command takes 2 to 3 s, and with sector 900, in the
middle of track 2, about 5. Run on 2026-12-28, on disc images only.

**What the fork did:** [`3d900a94`](https://github.com/rmccann-hub/cyanrip/commit/3d900a94) ("Go on past an unreadable sector at a
track's start", 2026-12-28). `verify_skip_case()` calls back before it
changes anything, and with position 0 only where the root is empty. So the
callback jumps out of the read there, and the frame is read once by itself,
counted as an error, and followed by a seek to the next. Its test,
`sc_bad_sector_places`, rips with one bad sector at each of eleven places and
compares the audio with the image. In the fork's
`+platterpus.42`, released 2026-12-29.

In upstream's code, with `<setjmp.h>`:

```c
static jmp_buf frame_unplaced;

static void status_cb(long int n, paranoia_cb_mode_t status)
{
    if (status >= PARANOIA_CB_READ && status <= PARANOIA_CB_FINISHED)
        paranoia_status[status]++;
    if (status == PARANOIA_CB_SKIP && !n)
        longjmp(frame_unplaced, 1);
}

/* NULL and *unplaced set where paranoia could not start from this frame */
static const uint8_t *paranoia_read_frame(cyanrip_ctx *ctx, int *unplaced)
{
    if (setjmp(frame_unplaced)) {
        *unplaced = 1;
        return NULL;
    }
    return (void *)cdio_paranoia_read_limited(ctx->paranoia, &status_cb,
                                              ctx->settings.max_retries);
}
```

and in `cyanrip_read_frame()`, which calls that, ahead of `if (!data)`:

```c
    if (unplaced) {
        static uint8_t frame[CDIO_CD_FRAMESIZE_RAW];
        lsn_t lsn = cdio_paranoia_seek(ctx->paranoia, 1, SEEK_CUR);
        data = cdio_cddap_read(ctx->drive, frame, lsn, 1) == 1 ? frame : silent_frame;
        char *again = cdio_cddap_errors(ctx->drive);
        if (again)
            cdio_cddap_free_messages(again);
        err = 1;
    } else if (!data) {
```

`cdio_paranoia_seek()` returns the position it left. Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd)
with item 41's change and run the same way, each of the six runs ends in 2 to
7 s. With track 2's first, track 2's third or the disc's first sector
unreadable, the audio differs from the image in that sector alone, and for
track 2's first also in the last sector of track 1, whose read runs over it.
With no bad sector the output is unchanged. Without item 41's change it ends
too, and what it writes is byte-reversed as item 41 says.

A fix in libcdio-paranoia would serve every program that uses it; this one
works with the versions already installed.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 43 of 59

**Title:** `-f` never asks whether the disc is still there

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:578-586` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), the read loop of
`search_for_drive_offset()`:

```c
        for (int i = 0; i < 2*range; i++) {
            const uint8_t *data = cyanrip_read_frame(ctx);
            memcpy(mem + bytes, data, CDIO_CD_FRAMESIZE_RAW);
            bytes += CDIO_CD_FRAMESIZE_RAW;
            if (quit_now) {
```

A rip asks `get_media_changed()` before each frame (`:1074`) and stops with
`Drive media changed, stopping!`. The offset search reads through the same
function and does not ask.

**What happens:** with the disc taken out during `-f`, every read fails and
the search goes on.

- On [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) as it is, the search does not end: a read does not come back,
  as in item 42.
- With items 41 and 42 fixed, it reads every track that is left, finds
  nothing, doubles its radius and starts again, from 6 frames to 96 on the
  image below, and ends `No track was long enough, unable to find drive
  offset!`, exit 1. That line is about the disc's length, and the disc was
  gone.
- If one track had already suggested an offset, the search would end by
  giving it as found, with a confidence of 1, which its user would then put
  after `-s`. That is read from `:639-641` and not run.

**How to reproduce:** the image and libraries of item 41, with the fork's
`tests/fakear.c` serving an AccurateRip entry that holds the image's own
checksums at frame 450, and with `CRIP_BAD_SECTOR=1050 CRIP_DISC_GONE=1
CRIP_MEDIA_CHANGED=1`: from the first read of sector 1050 on, every read
fails, and the drive answers that its disc has changed. `cyanrip -d o.cue -f`
was still running after 30 s, its last line `Loading data for track 1...`:
paranoia reads ahead of where it seeks, to defeat the drive's cache, so the
sector is reached while track 1 loads. With sector 1650 it was still running
after 12 s, its last line `Loading data for track 3...`. Run on 2026-12-28,
on disc images only.

**What the fork did:** [`310d81ba`](https://github.com/rmccann-hub/cyanrip/commit/310d81ba) ("Stop -f when its disc is gone",
2026-12-28) asks after every frame, stops on the line a rip gives, and claims
no offset. Its test is `sc_offset_search_lost_disc`. In the fork's
`+platterpus.42`, released 2026-12-29.

In upstream's code, after the `quit_now` check:

```c
            if (get_media_changed(ctx)) {
                cyanrip_log(ctx, 0, "\nDrive media changed, stopping!\n");
                av_free(mem);
                return 0;
            }
```

Returning there, and not at `end:`, is what keeps it from trying a larger
radius or claiming what one track suggested. Applied to [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) with items
41 and 42's changes, both runs above end in 1.3 s with that line and exit 1.
By itself it is not enough: item 42's read does not return, so the check is
not reached.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 44 of 59

**Title:** A rip that is killed loses every track it had finished

<!-- BODY START -->

**Where:** `src/cyanrip_encode.c:1060-1066` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), the end of
`cyanrip_track_encoding()`:

```c
        pthread_mutex_lock(&s->lock);
        pthread_mutex_unlock(&s->lock);

        if (atomic_load(&s->quit))
            goto fail;

        if ((ret = open_output(s->ctx, s)) < 0) {
```

With ReplayGain on, the default, or AcoustID, `separate_writeout` is set
(`src/cyanrip_main.c:194`), and each track's encoder holds its packets in
memory until this lock is let go. That happens after the last track is read
(`:2437-2467`), because the album's tags are known only then. Until then each
file exists and is empty.

**What happens:** a `SIGKILL` in the last track leaves nothing of the ones
before it. By the same reading so does anything else that ends the process at
once: the kernel short of memory, a crash, a power cut. A second Ctrl-C loses
what the first has not got to yet, since it ends the process there and then
(item 40). A single Ctrl-C does not: the finished tracks are written on the
way out.

**How to reproduce:** any disc or image of three tracks or more, FLAC, and
`kill -KILL` once track 3 is being read. On an image of three 60-second
tracks of noise, taken for a drive as in item 41:

| Ended in track 3 by | `1.flac` | `2.flac` |
|---|---|---|
| `kill -KILL` | 0 bytes | 0 bytes |
| `kill -INT` twice, 10 ms apart | 10,774,430 bytes | 0 bytes |
| `kill -KILL`, with `-K` | 10,774,092 bytes | 10,758,989 bytes |

`-K` writes each file as it is encoded, and is the way round it today. Run on
2026-12-28, on disc images only.

**What the fork did:** [`0b8df1d3`](https://github.com/rmccann-hub/cyanrip/commit/0b8df1d3) ("Write each track's file when it is ripped,
not at the end", 2026-12-28). A track's file is written when the track is
ripped, with the tags known by then, its own ReplayGain among them. Once the
album's are known it is written again beside the first, under a temporary
name, and put in its place by one rename. The packets are in memory already,
so it costs the writing alone. In the fork's
`+platterpus.42`, released 2026-12-29.

In upstream's code, a change of 123 lines in and 31 out does the same:
<https://github.com/rmccann-hub/cyanrip/blob/platterpus-fork/docs/upstream/report-44.diff>,
which `git apply` takes on [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd). With it both `kill -KILL` and two of
`kill -INT` leave both finished tracks whole. After `kill -KILL` their audio
was compared with the image and is the same. A rip that is not stopped gives
files with the same audio and tags as before, in FLAC, MP3, Opus, WAV, AAC,
TTA, WavPack and ALAC. It holds a second writing back by a second lock, and
takes each track's tags in the main thread before letting go of one, so that
adding the album's does not race with a file still being written. Three things
it leaves:

- **Killed in the last step, it can leave one `.part` file for each track
  being written**, beside the whole one.
- **`rename()` does not replace a file on Windows**, where it needs
  `MoveFileExW()` with `MOVEFILE_REPLACE_EXISTING`.
- **A file written over is a new file**, with this user's owner and mode and not
  the old one's. The fork gives it the old one's ([`c259b89d`](https://github.com/rmccann-hub/cyanrip/commit/c259b89d)).

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 45 of 59

**Title:** The time-left estimate takes most of a disc image's rip

<!-- BODY START -->

**Where:** `src/utils.c:23-61` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), `cr_sliding_win()`, which
`src/cyanrip_main.c:717` calls once for each frame read:

```c
    for (int i = 0; i < ctx->num_entries; i++) {
        last = &ctx->entries[i];
        int64_t test = av_add_stable(last->tb, last->pts, tb, len);
```

**What happens:** each call goes through every entry of the window twice, once
to drop what is too old and once to add up the rest. The window holds 20
minutes, up to 16,384 entries, so a rip's later frames each cost up to 32,768
steps. On an image of one eight-minute track, encoded to FLAC, it is most of
the processor time: 31.0 s to rip it, and 9.7 s with the change below, the two
run side by side, with the same audio. A drive takes minutes over the same
audio, so there it should cost processor time and not the rip's length; that
was not measured.

A second fault is in the same loop. Dropping an entry moves the rest down by
one, and `i` then steps over the one that took its place, so where several are
too old at once, every other one stays until the next call. After a long
stall the estimate still counts reads from before it.

**How to reproduce:** `time cyanrip -d image.cue -N -A -U -s 0 -o flac` on an
image of one eight-minute track. Run on 2026-12-28, on disc images only.

**What the fork did:** [`5a07fdf3`](https://github.com/rmccann-hub/cyanrip/commit/5a07fdf3) ("Keep a running sum for the time-left
estimate", 2026-12-28) makes the window a ring that keeps its sum. Its test, `tests/slidingwin.c`, compares every answer with one worked out from a list of
all that was added. In the fork's
`+platterpus.42`, released 2026-12-29.

In upstream's code, the whole change
(<https://github.com/rmccann-hub/cyanrip/blob/platterpus-fork/docs/upstream/report-45.diff>):

```diff
diff --git a/src/utils.c b/src/utils.c
index 3eb41657..10c40198 100644
--- a/src/utils.c
+++ b/src/utils.c
@@ -23,41 +23,25 @@
 int64_t cr_sliding_win(CRSlidingWinCtx *ctx, int64_t num, int64_t pts,
                        AVRational tb, int64_t len, int do_avg)
 {
-    struct CRSlidingWinEntry *top, *last;
-    int64_t sum = 0;
-
-    if (pts == INT64_MIN)
-        goto calc;
-
-    if (!ctx->num_entries)
-        goto add;
-
-    for (int i = 0; i < ctx->num_entries; i++) {
-        last = &ctx->entries[i];
-        int64_t test = av_add_stable(last->tb, last->pts, tb, len);
-
-        if (((ctx->num_entries + 1) > MAX_ROLLING_WIN_ENTRIES) ||
-            av_compare_ts(test, last->tb, pts, tb) < 0) {
+    if (pts != INT64_MIN) {
+        while (ctx->num_entries) {
+            const struct CRSlidingWinEntry *old = &ctx->entries[ctx->first];
+            const int64_t until = av_add_stable(old->tb, old->pts, tb, len);
+
+            if (ctx->num_entries < MAX_ROLLING_WIN_ENTRIES &&
+                av_compare_ts(until, old->tb, pts, tb) >= 0)
+                break;
+            ctx->sum -= old->num;
+            ctx->first = (ctx->first + 1) % MAX_ROLLING_WIN_ENTRIES;
             ctx->num_entries--;
-            memmove(last, last + 1, sizeof(*last) * ctx->num_entries);
         }
-    }
-
-add:
-    top = &ctx->entries[ctx->num_entries++];
-    top->num = num;
-    top->pts = pts;
-    top->tb  = tb;
 
-calc:
-    /* Calculate the average */
-    for (int i = 0; i < ctx->num_entries; i++)
-        sum += ctx->entries[i].num;
-
-    if (do_avg && ctx->num_entries)
-        sum /= ctx->num_entries;
+        ctx->entries[(ctx->first + ctx->num_entries++) % MAX_ROLLING_WIN_ENTRIES] =
+            (struct CRSlidingWinEntry){ .num = num, .pts = pts, .tb = tb };
+        ctx->sum += num;
+    }
 
-    return sum;
+    return do_avg && ctx->num_entries ? ctx->sum / ctx->num_entries : ctx->sum;
 }
 
 char *cr_ffmpeg_file_path(const char *path)
diff --git a/src/utils.h b/src/utils.h
index 0a3a01c6..b0a59702 100644
--- a/src/utils.h
+++ b/src/utils.h
@@ -27,14 +27,16 @@
 #include <libavutil/dict.h>
 
 /* Sliding window */
-#define MAX_ROLLING_WIN_ENTRIES 1024 * 16
+#define MAX_ROLLING_WIN_ENTRIES (1024 * 16)
 typedef struct CRSlidingWinCtx {
     struct CRSlidingWinEntry {
         int64_t num;
         int64_t pts;
         AVRational tb;
     } entries[MAX_ROLLING_WIN_ENTRIES];
+    int first;
     int num_entries;
+    int64_t sum;
 } CRSlidingWinCtx;
 
 int64_t cr_sliding_win(CRSlidingWinCtx *ctx, int64_t num, int64_t pts,
```

The parentheses around `MAX_ROLLING_WIN_ENTRIES` are part of it: without them
`% 1024 * 16` is not the ring's length. Built into [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), it passes the
fork's test, and [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) as it is does not, by the second fault.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 46 of 59

**Title:** One unreadable sector takes up to nine good ones into silence with it

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:486` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `cyanrip_read_frame()`, which
hands on what `cdio_paranoia_read_limited()` gives.

**What happens:** where paranoia cannot verify audio within the retry limit, it
skips: it fills in two sectors after what it has verified, or takes the audio of a
block it read, and where that read failed the whole of it is zeros. A read asks for
many sectors at once, so a single bad one comes out as up to ten silent sectors,
nine of which the drive reads. The log counts the errors and never the loss: 0.13 s
for one bad sector.

**How to reproduce:** no disc to hand has one bad sector alone, so two preloaded
libraries stood in for it, the fork's `tests/badsector.c`, which fails every read of
a named sector, and `tests/imagecap.c`, which has a disc image taken for a drive. Run
on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-28, with one sector in the middle of a track: ten
sectors of the track are silent. On the smaller block an image gets it is three.

**What the fork did:** [`2d08dc89`](https://github.com/rmccann-hub/cyanrip/commit/2d08dc89) ("Read a frame the library silenced once more by
itself"). Paranoia tells its callback where it skips and which reads failed, so each
frame whose silence may be its own is read once more with `cdio_cddap_read()`, and
its zeros are replaced where the rest agrees. The log says how many came back,
unverified. One bad sector then costs one sector, at eleven places in a disc and
with `-P 1`, `-P 2`, `-r 3` and `-Z 2`. Run on disc images, and on no drive.

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 47 of 59

**Title:** `-c` past a release's discs rips on, with every track untitled

<!-- BODY START -->

**Where:** `src/musicbrainz.c:475` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `mb_metadata()`:

```c
    mb_release(ctx, release, discid, discnumber);
```

What it returns is dropped, where `:346` keeps it for a release `-R` names by ID.

**What happens:** a release found by the disc's own ID, with `-c 3` and two discs in
it, prints `Invalid disc number 3, release only has 2 CDs`, and then the whole disc
is ripped with every track `Unknown track`, at exit 0.

**How to reproduce:** `cyanrip -d disc -c 3` on a disc MusicBrainz knows, whose
release has two. Run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-28, on a disc image, with a
local server answering for MusicBrainz through `http_proxy`.

**What the fork did:** [`ccf75c7b`](https://github.com/rmccann-hub/cyanrip/commit/ccf75c7b) ("Refuse -c past a release's discs however the
release was found"). In upstream's code, the whole change:

```diff
diff --git a/src/musicbrainz.c b/src/musicbrainz.c
index 662b3a8c..5f6a8609 100644
--- a/src/musicbrainz.c
+++ b/src/musicbrainz.c
@@ -472,7 +472,8 @@ static int mb_metadata(cyanrip_ctx *ctx, int manual_metadata_specified, int rele
         release = mb5_release_list_item(release_list, 0);
     }
 
-    mb_release(ctx, release, discid, discnumber);
+    if (mb_release(ctx, release, discid, discnumber))
+        ret = 1;
 
 end_meta:
     mb5_metadata_delete(metadata); /* This frees _all_ metadata */
```

With it the run ends at exit 1 before any read.

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 48 of 59

**Title:** A quotation mark or a line break in a title breaks the CUE sheet

<!-- BODY START -->

**Where:** `src/cue_writer.c:161` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), which writes a file's name between
quotation marks as it is:

```c
        fprintf(ctx->cuefile[Z], "FILE \"%s\" %s\n", name,
```

**What happens:** a CUE sheet has no way to write either character inside a quoted
name. `-T os_simple` and `-T os_unicode` keep a quotation mark in a file's name
outside Windows, so "Heroes" gives `FILE ""Heroes".flac" WAVE`. A line break in a
title is kept in every mode, so what follows it is a line of the sheet: the title
`two`, a line break and `  TRACK 09 AUDIO` puts a line there for a ninth track the disc does not have.

**How to reproduce:** `cyanrip -d image.cue -N -T os_unicode -F '{title}' -t
'1=title="Heroes"'`, and look at the sheet. Run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on
2026-12-28.

**What the fork did:** [`260b4086`](https://github.com/rmccann-hub/cyanrip/commit/260b4086) ("Keep out of every file name what a CUE sheet
cannot write"). In upstream's code, the whole change:

```diff
diff --git a/src/naming.c b/src/naming.c
index d6a53517..a86097ba 100644
--- a/src/naming.c
+++ b/src/naming.c
@@ -105,6 +105,8 @@ struct CRIPCharReplacement {
     { '\\', '_', "⧹", HAS_CH_BWDSLASH },
     { '"', '\'', "“", HAS_CH_QUOTES },
     { '"', '\'', "”", HAS_CH_QUOTES },
+    { '\n', '_', "␊", 0 },
+    { '\r', '_', "␍", 0 },
     { 0 },
 };
 
diff --git a/src/os_compat.h b/src/os_compat.h
index 9dfd88ab..2ee36038 100644
--- a/src/os_compat.h
+++ b/src/os_compat.h
@@ -83,7 +83,6 @@ typedef struct stat cyanrip_stat_t;
 #define HAS_CH_ANY 0
 #define HAS_CH_FWDSLASH 0
 #define HAS_CH_BWDSLASH 0
-#define HAS_CH_QUOTES 0
 #endif
 
 #ifndef HAS_CH_LESS
@@ -110,9 +109,8 @@ typedef struct stat cyanrip_stat_t;
 #ifndef HAS_CH_BWDSLASH
 #define HAS_CH_BWDSLASH 1
 #endif
-#ifndef HAS_CH_QUOTES
-#define HAS_CH_QUOTES 1
-#endif
+/* Kept in no name: a CUE sheet's FILE has no way to write one */
+#define HAS_CH_QUOTES 0
 #ifndef OS_DIR_CHAR
 #define OS_DIR_CHAR '/'
 #endif
```

The sheet then names the files on the disk. The cost is that the `os_` modes no
longer keep a quotation mark; writing the sheet's `FILE` another way would name a
file that is not there.

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 49 of 59

**Title:** A cover the server refused is reported as `not found!`

<!-- BODY START -->

**Where:** `src/coverart.c:176` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd): `CURLE_HTTP_RETURNED_ERROR` is every
HTTP code from 400 up.

**What happens:** a busy server's 503, or a 403, prints `Unable to get cover art
"Front": not found!`, as a release with no cover does, so nobody tries again.

**How to reproduce:** `-C Front=http://127.0.0.1:PORT/f.png` with a server there that
answers 503. Run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-28.

**What the fork did:** [`ad488c0c`](https://github.com/rmccann-hub/cyanrip/commit/ad488c0c) ("Say what a server answered when it refused a
cover"). In upstream's code, the whole change:

```diff
diff --git a/src/coverart.c b/src/coverart.c
index 0b4a5b13..c60935d5 100644
--- a/src/coverart.c
+++ b/src/coverart.c
@@ -174,7 +174,13 @@ static int fetch_image(cyanrip_ctx *ctx, CURL *curl_ctx, CRIPArt *art,
     if (res != CURLE_OK) {
         /* Filter out the majority of 404 errors here */
         if (res == CURLE_HTTP_RETURNED_ERROR) {
-            cyanrip_log(ctx, 0, "Unable to get cover art \"%s\": not found!\n", type);
+            long code = 0;
+            curl_easy_getinfo(curl_ctx, CURLINFO_RESPONSE_CODE, &code);
+            if (code == 404 || code == 410)
+                cyanrip_log(ctx, 0, "Unable to get cover art \"%s\": not found!\n", type);
+            else
+                cyanrip_log(ctx, 0, "Unable to get cover art \"%s\": the server answered "
+                            "with HTTP code %li!\n", type, code);
             crip_free_art(art);
             ret = own_url ? AVERROR(EINVAL) : 0;
             goto end;
```

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 50 of 59

**Title:** A track split off a pregap has no album ReplayGain

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:412` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), `crip_replaygain_meta_album()`,
which goes to `ctx->nb_cd_tracks`. A track that `-p N=track` makes is counted in
`ctx->nb_tracks` alone.

**What happens:** the last track of a rip with one pregap split off has no
`REPLAYGAIN_ALBUM_GAIN`, `_PEAK` or `_RANGE`, and no `R128_ALBUM_GAIN`, so a player
that levels by album plays it at another volume than the rest.

**How to reproduce:** `cyanrip -d disc -N -p 1=track` on a disc with a hidden track.
Run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-28, on a disc image: three of the four files
have the album's gain.

**What the fork did:** [`01607c7b`](https://github.com/rmccann-hub/cyanrip/commit/01607c7b) ("Fix the five smaller faults the second reader found
in .42"). In upstream's code, the whole change:

```diff
diff --git a/src/cyanrip_main.c b/src/cyanrip_main.c
index f118df84..cffac4d2 100644
--- a/src/cyanrip_main.c
+++ b/src/cyanrip_main.c
@@ -409,7 +409,7 @@ static int crip_replaygain_meta_album(cyanrip_ctx *ctx)
 {
     char temp[32];
 
-    for (int i = 0; i < ctx->nb_cd_tracks; i++) {
+    for (int i = 0; i < ctx->nb_tracks; i++) {
         cyanrip_track *t = &ctx->tracks[i];
 
         snprintf(temp, sizeof(temp), "%.2f dB", REPLAYGAIN_REF_LOUDNESS - ctx->ebu_integrated);
```

In the fork's
`+platterpus.42`, released 2026-12-29.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 51 of 59

**Title:** A write that `close()` reports lost is a file called written

<!-- BODY START -->

**Where:** `src/cyanrip_encode.c:917` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd): `cyanrip_end_track_encoding()`
drops what `avio_closep()` returns.

**What happens:** a network drive may say only as a file is closed that what was
written to it is lost, for a full disk or a quota. The rip then ends at exit 0 with
`Ripping errors: 0`, and the file is short.

**How to reproduce:** the fork's `tests/laststep.c`, preloaded, has the `close()` of a
named file fail with `EDQUOT`. Run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-28, with and
without `-K`; on no network drive.

**What the fork did:** [`01607c7b`](https://github.com/rmccann-hub/cyanrip/commit/01607c7b). In upstream's code, the whole change:

```diff
diff --git a/src/cyanrip_encode.c b/src/cyanrip_encode.c
index 29627e1b..b93a708b 100644
--- a/src/cyanrip_encode.c
+++ b/src/cyanrip_encode.c
@@ -913,8 +913,14 @@ int cyanrip_end_track_encoding(cyanrip_enc_ctx **s)
 
     avcodec_free_context(&ctx->out_avctx);
 
-    if (ctx->avf)
-        avio_closep(&ctx->avf->pb);
+    /* A network drive may say only here that a write was lost */
+    if (ctx->avf) {
+        int ret = avio_closep(&ctx->avf->pb);
+        if (ret < 0 && ctx->status >= 0) {
+            cyanrip_log(ctx->ctx, 0, "Error writing to file: %s!\n", av_err2str(ret));
+            ctx->status = ret;
+        }
+    }
     avformat_free_context(ctx->avf);
 
     av_buffer_unref(&ctx->fifo);
```

With it the reason is printed and the run exits 1.

In the fork's
`+platterpus.42`, released 2026-12-29.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 52 of 59

**Title:** A rip that is stopped loses its finished tracks' AcoustID fingerprints

<!-- BODY START -->

**Where:** `src/acoustid.c:320` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd): `crip_acoustid_finish()` returns at once
where `quit_now` is set, before the fingerprints go to the tags.

**What happens:** Ctrl-C in track 2 leaves track 1 whole and without its
`ACOUSTID_FINGERPRINT`, which it had been given; a rip that ends keeps them.

**How to reproduce:** a build with libchromaprint, and Ctrl-C in the second track. Run
on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-28, on a disc image.

**What the fork did:** [`01607c7b`](https://github.com/rmccann-hub/cyanrip/commit/01607c7b). In upstream's code, the whole change, which submits
nothing for a rip that was stopped:

```diff
diff --git a/src/acoustid.c b/src/acoustid.c
index 72dfd416..68da3c7d 100644
--- a/src/acoustid.c
+++ b/src/acoustid.c
@@ -317,10 +317,11 @@ end:
 
 void crip_acoustid_finish(cyanrip_ctx *ctx)
 {
-    if (!ctx->fingerprint || quit_now)
+    if (!ctx->fingerprint)
         return;
 
-    const char *reason = submission_blocker(ctx);
+    /* A rip that was stopped submits nothing, and its tracks keep theirs */
+    const char *reason = quit_now ? "the rip was stopped" : submission_blocker(ctx);
     if (!reason) {
         if (!submit_fingerprints(ctx))
             return;
```

In the fork's
`+platterpus.42`, released 2026-12-29.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 53 of 59

**Title:** Emptying a queue costs its length squared

<!-- BODY START -->

**Where:** `src/fifo_template.c:179` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `fifo_pop()`: each entry taken
moves everything behind it down one place.

**What happens:** with ReplayGain on, the default, a track's packets are all queued
before its file is written, so the end of a rip goes through a queue as long as the
track. For one track of 74 minutes to WAV that was 11.2 s, and 0.5 s with the change.

**How to reproduce:** rip an image of one 74-minute track with `-P 0 -o wav`, and time
from `Track 1 ripped and encoded successfully!` to the end. Measured on a build of
[`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-29, once each way, on one machine.

**What the fork did:** [`e14256fb`](https://github.com/rmccann-hub/cyanrip/commit/e14256fb) ("Take from a queue without moving what is behind it").
In upstream's code, the whole change:

```diff
diff --git a/src/fifo_template.c b/src/fifo_template.c
index e98fcedf..cff91357 100644
--- a/src/fifo_template.c
+++ b/src/fifo_template.c
@@ -1,7 +1,12 @@
 #include <libavutil/frame.h>
 
+/* What is queued starts at queued[head], and a pop moves only `head`. Until
+ * 2026-12-29 each pop moved everything behind it down one place, so emptying a
+ * queue cost its length squared: a 74-minute track's packets, all queued when
+ * its file is written, took 25 s to go through where they take 2 now. */
 typedef struct SNAME {
     TYPE **queued;
+    int head;
     int num_queued;
     int max_queued;
     FNAME block_flags;
@@ -18,7 +23,7 @@ static void PRIV_RENAME(fifo_destroy)(void *opaque, uint8_t *data)
     pthread_mutex_lock(&ctx->lock);
 
     for (int i = 0; i < ctx->num_queued; i++)
-        FREE_FN(&ctx->queued[i]);
+        FREE_FN(&ctx->queued[ctx->head + i]);
     av_freep(&ctx->queued);
 
     pthread_mutex_unlock(&ctx->lock);
@@ -135,9 +140,16 @@ int RENAME(fifo_push)(AVBufferRef *dst, TYPE *in)
         pthread_cond_wait(&ctx->cond_out, &ctx->lock);
     }
 
+    /* The front's free places are used again once they are at least as many
+     * as what would be moved, so a move is paid for by the pops before it */
+    if (ctx->head && ctx->head >= ctx->num_queued) {
+        memmove(&ctx->queued[0], &ctx->queued[ctx->head], ctx->num_queued*sizeof(TYPE *));
+        ctx->head = 0;
+    }
+
     unsigned int oalloc = ctx->queued_alloc_size;
     TYPE **fq = av_fast_realloc(ctx->queued, &ctx->queued_alloc_size,
-                                sizeof(TYPE *)*(ctx->num_queued + 1));
+                                sizeof(TYPE *)*((size_t)ctx->head + ctx->num_queued + 1));
     if (!fq) {
         ctx->queued_alloc_size = oalloc;
         err = AVERROR(ENOMEM);
@@ -146,7 +158,7 @@ int RENAME(fifo_push)(AVBufferRef *dst, TYPE *in)
     }
 
     ctx->queued = fq;
-    ctx->queued[ctx->num_queued++] = in_clone;
+    ctx->queued[ctx->head + ctx->num_queued++] = in_clone;
 
     pthread_cond_signal(&ctx->cond_in);
 
@@ -172,12 +184,10 @@ TYPE *RENAME(fifo_pop)(AVBufferRef *src)
         pthread_cond_wait(&ctx->cond_in, &ctx->lock);
     }
 
-    out = ctx->queued[0];
+    out = ctx->queued[ctx->head++];
     ctx->num_queued--;
     assert(ctx->num_queued >= 0);
 
-    memmove(&ctx->queued[0], &ctx->queued[1], ctx->num_queued*sizeof(TYPE *));
-
     if (ctx->max_queued > 0)
         pthread_cond_signal(&ctx->cond_out);
 
@@ -203,7 +213,7 @@ TYPE *RENAME(fifo_peek)(AVBufferRef *src)
         pthread_cond_wait(&ctx->cond_in, &ctx->lock);
     }
 
-    out = CLONE_FN(ctx->queued[0]);
+    out = CLONE_FN(ctx->queued[ctx->head]);
 
 unlock:
     pthread_mutex_unlock(&ctx->lock);
```

In the fork's
`+platterpus.42`, released 2026-12-29.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 54 of 59

**Title:** A rip with no memory for an encoder's queue crashes

<!-- BODY START -->

**Where:** `src/cyanrip_encode.c:1198`, `:1231`, `:1236` and `:1251` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in
`cyanrip_init_track_encoding()`: each goes to `fail` with `ret` as the last good call
left it, so the function says it succeeded and hands back no encoder.

**What happens:** a segmentation fault at the first frame, with nothing said.

**How to reproduce:** the fork's `tests/laststep.c`, preloaded with
`CRIP_NO_MEMORY=av_buffer_create`, has a queue's memory refused. Run on a build of
[`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-29: exit 139 each time. With the change it prints `Error
initializing encoder: Cannot allocate memory` and exits 1.

**What the fork did:** [`fbd470e5`](https://github.com/rmccann-hub/cyanrip/commit/fbd470e5) ("End a rip that has no memory to set up, not crash"),
which also checks `cyanrip_initialize_ebur128()`, whose answer nothing reads. In upstream's code, the encoder's part:

```diff
diff --git a/src/cyanrip_encode.c b/src/cyanrip_encode.c
index 29627e1b..3ddb279e 100644
--- a/src/cyanrip_encode.c
+++ b/src/cyanrip_encode.c
@@ -1197,6 +1197,7 @@ int cyanrip_init_track_encoding(cyanrip_ctx *ctx, cyanrip_enc_ctx **enc_ctx,
                                    ctx->settings.decode_hdcd, deemphasis);
     if (!s->out_avctx) {
         cyanrip_log(ctx, 0, "Unable to init output avctx!\n");
+        ret = AVERROR(ENOMEM);
         goto fail;
     }
 
@@ -1228,13 +1229,17 @@ int cyanrip_init_track_encoding(cyanrip_ctx *ctx, cyanrip_enc_ctx **enc_ctx,
     /* SWR */
     s->swr = setup_init_swr(ctx, s->out_avctx,
                             ctx->settings.decode_hdcd, deemphasis);
-    if (!s->swr)
+    if (!s->swr) {
+        ret = AVERROR(ENOMEM);
         goto fail;
+    }
 
     /* FIFO */
     s->fifo = cr_frame_fifo_create(-1, FRAME_FIFO_BLOCK_NO_INPUT);
-    if (!s->fifo)
+    if (!s->fifo) {
+        ret = AVERROR(ENOMEM);
         goto fail;
+    }
 
     /* File write lock */
     ret = pthread_mutex_init(&s->lock, NULL);
@@ -1248,8 +1253,10 @@ int cyanrip_init_track_encoding(cyanrip_ctx *ctx, cyanrip_enc_ctx **enc_ctx,
     /* Packet fifo */
     if (s->separate_writeout) {
         s->packet_fifo = cr_packet_fifo_create(-1, 0);
-        if (!s->packet_fifo)
+        if (!s->packet_fifo) {
+            ret = AVERROR(ENOMEM);
             goto fail;
+        }
     } else {
         ret = open_output(ctx, s);
         if (ret < 0)
```

In the fork's
`+platterpus.42`, released 2026-12-29.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 55 of 59

**Title:** At `-P 1`, a bad sector near the end of a disc is lost under `successfully`

<!-- BODY START -->

**Where:** `cyanrip_read_frame()` in `src/cyanrip_main.c` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), which counts an
error where `cdio_cddap_errors()` has a message, and not where paranoia's callback
reported a failed read.

**What happens:** on a disc of 4,500 sectors with sector 4495 unreadable, six frames
come out silent under `Track 3 ripped and encoded successfully!`, `Ripping errors: 0`
and exit 0. Sectors 4496 and 4499 end the same way, and 4498 is counted. The log's own
`READERR:` line, below, says that a read failed.

**How to reproduce:** a disc image of three tracks taken for a drive, with the fork's
`tests/badsector.c` and `tests/imagecap.c` preloaded, and `-P 1`. Run on a build of
[`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-29; on no drive. At the default level such a sector is counted.

**What the fork did:** [`1351bda3`](https://github.com/rmccann-hub/cyanrip/commit/1351bda3) ("Lose only the bad sector near either end of a disc at
-P 1"), which reads the frame by itself and counts it where that fails. In upstream's
code a smaller change counts it and no more:

```diff
diff --git a/src/cyanrip_main.c b/src/cyanrip_main.c
index f118df84..2240bfde 100644
--- a/src/cyanrip_main.c
+++ b/src/cyanrip_main.c
@@ -483,6 +483,7 @@ static const uint8_t *cyanrip_read_frame(cyanrip_ctx *ctx)
     char *msg = NULL;
 
     const uint8_t *data;
+    const uint64_t readerr = paranoia_status[PARANOIA_CB_READERR];
     data = (void *)cdio_paranoia_read_limited(ctx->paranoia, &status_cb,
                                               ctx->settings.max_retries);
 
@@ -501,6 +502,10 @@ static const uint8_t *cyanrip_read_frame(cyanrip_ctx *ctx)
         data = silent_frame;
     }
 
+    /* A read that failed, which the cdda layer has no message for */
+    if (paranoia_status[PARANOIA_CB_READERR] != readerr)
+        err = 1;
+
     ctx->total_error_count += err;
 
     return data;
```

With it each of the four exits 1 under `ripped and encoded with errors`, and a disc
with no bad sector still counts none.

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 56 of 59

**Title:** One bad sector in the silence that ends a track moves the whole next track, under `successfully`

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1028` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), where a track's read starts with
`cdio_paranoia_seek()` on the paranoia the track before it used, and libcdio-paranoia,
which a seek empties without clearing the drift it has learned
(`dyndrift`, `lib/paranoia/overlap.c:150` and `paranoia.c:2887` in 10.2+2.0.1).

**What happens:** where audio will not verify, paranoia skips: it puts in silence and
goes on after it. It can take the difference between that and what the drive gives next
for a drift of the drive's, and it adds the drift to the place of every block it reads
from then on. In a silence nothing contradicts it. So with one unreadable sector in the
silence at the end of track 3, track 4, which has no bad sector, came out 128 samples out
of place from its first sample to its last, under `Track 4 ripped and encoded
successfully!`, at the default level. The errors counted are given to tracks 2 and 3.

**How to reproduce:** a disc image of four tracks that each end in 0.8 to 1.5 s of
silence, taken for a drive, with one sector of track 3's silence made to fail: the
fork's `tests/badsector.c` and `tests/imagecap.c` preloaded, and the disc and sectors of
`sc_place_kept_after_a_skip()` in its `tests/rip_images.py`. All 400 sectors of track 4
differ from the image. Run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-29, with sectors 1016 and
1034; on no drive. In the fork, before its fix, 17 of 576 sectors tried in the silences
of twelve such discs did it, on 8 of the 12.

**What the fork did:** [`4d65b8cb`](https://github.com/rmccann-hub/cyanrip/commit/4d65b8cb) ("Keep the place of the audio after paranoia skips"), which
also stops the audio moving inside a track, where one read of a disc image as a single
track lost its place for the rest of the disc. In upstream's code a smaller change keeps
the next track in place: it starts a new paranoia for a track read after a skip.

```diff
diff --git a/src/cyanrip_main.c b/src/cyanrip_main.c
index f118df84..ad4a8016 100644
--- a/src/cyanrip_main.c
+++ b/src/cyanrip_main.c
@@ -471,8 +471,27 @@ static const uint8_t silent_frame[CDIO_CD_FRAMESIZE_RAW] = { 0 };
 
 uint64_t paranoia_status[PARANOIA_CB_FINISHED + 1] = { 0 };
 
+/* After a skip paranoia can take its own silence for a drift of the drive's,
+ * and a seek keeps what it has learned. So a track read after one starts with
+ * a new paranoia. */
+static int paranoia_skipped;
+
+static void seek_afresh(cyanrip_ctx *ctx, lsn_t lsn)
+{
+    cdrom_paranoia_t *p = paranoia_skipped ? cdio_paranoia_init(ctx->drive) : NULL;
+    if (p) {
+        cdio_paranoia_modeset(p, paranoia_level_map[ctx->settings.paranoia_level]);
+        cdio_paranoia_cachemodel_size(p, cdio_paranoia_cachemodel_size(ctx->paranoia, -1));
+        cdio_paranoia_free(ctx->paranoia);
+        ctx->paranoia = p;
+        paranoia_skipped = 0;
+    }
+    cdio_paranoia_seek(ctx->paranoia, lsn, SEEK_SET);
+}
+
 static void status_cb(long int n, paranoia_cb_mode_t status)
 {
+    paranoia_skipped |= status == PARANOIA_CB_SKIP;
     if (status >= PARANOIA_CB_READ && status <= PARANOIA_CB_FINISHED)
         paranoia_status[status]++;
 }
@@ -1025,7 +1044,7 @@ repeat_ripping:;
     const ptrdiff_t offs = t->partial_frame_byte_offs;
     start_frames_read = ctx->frames_read;
 
-    cdio_paranoia_seek(ctx->paranoia, t->start_lsn, SEEK_SET);
+    seek_afresh(ctx, t->start_lsn);
 
     int start_err = ctx->total_error_count;
 
```

With it all four tracks but for the bad sector are the image's, with the same two
sectors, and the errors counted are the same. It does nothing for the rest of the track
that holds the bad sector.

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 57 of 59

**Title:** Ctrl-C waits for a frame that will not verify, which can take minutes

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1105` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), where the rip loop looks at `quit_now`
between two frames, and `cyanrip_read_frame()` at `:480`, which hands the frame to
`cdio_paranoia_read_limited()`.

**What happens:** paranoia retries the frame in hand and does not look at `quit_now`.
Where a sector does not read at all that ends soon. Where it reads, and differently each
time, as on a worn disc, paranoia reads its whole block again at each try, so the stop
waits for the retry limit. A second Ctrl-C ends the program at once, and leaves the
track's file unfinished.

**How to reproduce:** a disc image of 1,800 sectors, taken for a drive, whose third sector
has its first byte changed at each read, with every read slowed to 3 ms a sector: the
fork's `tests/badsector.c` and `tests/imagecap.c` preloaded, and the disc of
`sc_stop_within_a_frame()` in its `tests/rip_images.py`. One SIGINT six seconds into the
rip. Run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-29: `Stopping, ripping incomplete!` came 41.4 s
later, and the sector was read 14 times. On no drive.

**What the fork did:** [`ba37c49f`](https://github.com/rmccann-hub/cyanrip/commit/ba37c49f) ("End the read of a frame when a stop is asked for"). paranoia
gives a frame up at once where a read fails with `ENOMEDIUM`, so once a stop is asked for,
each further read fails with it, without asking the drive. The same in upstream's code:

```diff
diff --git a/src/cyanrip_main.c b/src/cyanrip_main.c
index f118df84..b8a73996 100644
--- a/src/cyanrip_main.c
+++ b/src/cyanrip_main.c
@@ -63,6 +63,22 @@ static int genopt_nb_vals(GenOpt *opts_list, int n, const char *name)
 
 int quit_now = 0;
 
+static long (*cdda_read_audio)(cdrom_drive_t *d, void *p, lsn_t begin, long sectors);
+
+/* paranoia retries the frame in hand for as long as it likes, and gives it up
+ * at once only where a read says there is no disc. So does each read once a
+ * stop is asked for. */
+static long read_audio_unless_quit(cdrom_drive_t *d, void *p, lsn_t begin, long sectors)
+{
+#ifdef ENOMEDIUM
+    if (quit_now) {
+        errno = ENOMEDIUM;
+        return -1;
+    }
+#endif
+    return cdda_read_audio(d, p, begin, sectors);
+}
+
 const cyanrip_out_fmt crip_fmt_info[] = {
     [CYANRIP_FORMAT_FLAC]     = { "flac",     "FLAC", "flac",  "flac",  1, 11, 1, AV_CODEC_ID_FLAC,      },
     [CYANRIP_FORMAT_MP3]      = { "mp3",      "MP3",  "mp3",   "mp3",   1,  0, 0, AV_CODEC_ID_MP3,       },
@@ -254,6 +270,9 @@ static int cyanrip_ctx_init(cyanrip_ctx **s, cyanrip_settings *settings)
         }
     }
 
+    cdda_read_audio = ctx->drive->read_audio;
+    ctx->drive->read_audio = read_audio_unless_quit;
+
     ctx->paranoia = cdio_paranoia_init(ctx->drive);
     if (!ctx->paranoia) {
         cyanrip_log(ctx, 0, "Unable to init paranoia!\n");
@@ -494,7 +513,7 @@ static const uint8_t *cyanrip_read_frame(cyanrip_ctx *ctx)
     }
 
     if (!data) {
-        if (!msg) {
+        if (!msg && !quit_now) {
             cyanrip_log(ctx, 0, "\nFrame read failed!\n");
             err = 1;
         }
```

With it the same rip stops 0.01 s after the SIGINT, and a rip that is not stopped gives
the same audio. Where a platform has no `ENOMEDIUM` it changes nothing.

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 58 of 59

**Title:** A track pays for a bad sector in the one before it, and the program can crash at a track's start

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:1028` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), as in report 56: a track's read starts with
`cdio_paranoia_seek()` on the paranoia the track before it used. A seek empties what
libcdio-paranoia has verified, and keeps the blocks it has read and what it has learned of
the drive's drift.

**What happens:** two things.
- **Silence in a clean track.** The kept blocks include the zeros of a failed read. With one
  unreadable sector in the silence that ends track 2, the first four sectors of track 3, which
  has no bad sector, came out wrong, under `Track 3 ripped and encoded successfully!`. The
  errors counted are track 2's.
- **A crash.** The kept drift is worked out again from the block that the seek has freed
  (`offset_adjust_settings()`, `lib/paranoia/overlap.c:149` in 10.2+2.0.2). In a drive whose
  reads move about, the program ends on a segmentation fault at the start of a track, or of
  a `-Z` read of one, with its log cut off.

**How to reproduce:** disc images taken for a drive, with the fork's `tests/badsector.c` and
`tests/imagecap.c` preloaded, and the discs `carried` and `moving` of
`sc_place_over_seeks_and_silences()` in its `tests/rip_images.py`. Run on a build of
[`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-29: with sector 1372, 1373 or 1374 made to fail and `-l 2,3`, sectors 0
to 3 of track 3 differ from the image each time; and with each read moved by up to 40
samples, a rip of three tracks ends on signal 11 after its first. On no drive.

**What the fork did:** [`2aab5ceb`](https://github.com/rmccann-hub/cyanrip/commit/2aab5ceb) ("Keep a track's audio in its place over seeks and
silences"). In upstream's code a wider form of report 56's change does it, and is to be taken
in its place: a track read after anything but clean reads starts with a new paranoia.

```diff
diff --git a/src/cyanrip_main.c b/src/cyanrip_main.c
index f118df8..339383a 100644
--- a/src/cyanrip_main.c
+++ b/src/cyanrip_main.c
@@ -471,8 +471,27 @@ static const uint8_t silent_frame[CDIO_CD_FRAMESIZE_RAW] = { 0 };
 
 uint64_t paranoia_status[PARANOIA_CB_FINISHED + 1] = { 0 };
 
+/* A seek keeps the blocks paranoia has read, the zeros of a failed read among
+ * them, and the drift it has learned. So a track read after anything but clean
+ * reads starts with a new paranoia. */
+static int paranoia_reported;
+
+static void seek_afresh(cyanrip_ctx *ctx, lsn_t lsn)
+{
+    cdrom_paranoia_t *p = paranoia_reported ? cdio_paranoia_init(ctx->drive) : NULL;
+    if (p) {
+        cdio_paranoia_modeset(p, paranoia_level_map[ctx->settings.paranoia_level]);
+        cdio_paranoia_cachemodel_size(p, cdio_paranoia_cachemodel_size(ctx->paranoia, -1));
+        cdio_paranoia_free(ctx->paranoia);
+        ctx->paranoia = p;
+        paranoia_reported = 0;
+    }
+    cdio_paranoia_seek(ctx->paranoia, lsn, SEEK_SET);
+}
+
 static void status_cb(long int n, paranoia_cb_mode_t status)
 {
+    paranoia_reported |= status != PARANOIA_CB_READ && status != PARANOIA_CB_VERIFY;
     if (status >= PARANOIA_CB_READ && status <= PARANOIA_CB_FINISHED)
         paranoia_status[status]++;
 }
@@ -1025,7 +1044,7 @@ repeat_ripping:;
     const ptrdiff_t offs = t->partial_frame_byte_offs;
     start_frames_read = ctx->frames_read;
 
-    cdio_paranoia_seek(ctx->paranoia, t->start_lsn, SEEK_SET);
+    seek_afresh(ctx, t->start_lsn);
 
     int start_err = ctx->total_error_count;
 
```

With it track 3 is whole at each of the three sectors, and four rips with moving reads, three
of which had crashed, run to their end. It does not put moved reads back in their place: the
audio of those four is as far out as before.

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

## Item 59 of 59

**Title:** After an unreadable sector near a silence, the rest of a track can be audio from another place

<!-- BODY START -->

**Where:** `src/cyanrip_main.c:486` at [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd), in `cyanrip_read_frame()`, which hands on
what `cdio_paranoia_read_limited()` gives.

**What happens:** where a read fails near a silence, libcdio-paranoia can take the zeros it
put in for that read for the silence, and go on with the audio that follows a silence
elsewhere on the disc. It reports no skip. In the worst of three rips 205 of the track's 295 sectors,
to its end, were the audio of 11,839 samples earlier. The log counts two errors and says
`Track 1 ripped and encoded with errors.`, as it would for one bad sector, and nothing in it
says that the rest is not where it belongs.

**How to reproduce:** as in report 58, with the disc `unsaid` of the same scenario: one
track with two silences in it, sectors 58 and 59 given at one try in seven, and sector 105
never. Run on a build of [`648b1dd`](https://github.com/cyanreg/cyanrip/commit/648b1dd) on 2026-12-29: sectors 90 to 294 are
the image's from 11,839 samples before. On no drive.

**What the fork did:** [`2aab5ceb`](https://github.com/rmccann-hub/cyanrip/commit/2aab5ceb), the same commit. It keeps, for each sector, whether what
the drive itself gave was silence. Where paranoia hands over audio for a sector that every
good read gave as silence, or silence for one that never was, the frame is read by itself and
paranoia is started again after it. It is too long to quote, and leans on the change of
report 46. None of 202 imitated discs with refused reads beside a silence is wrong with it,
where 33 of 197 were before.

Not yet in a published release of the fork.

---
*Found in the fork `rmccann-hub/cyanrip` (branch `platterpus-fork`), which feeds the Platterpus ripper. Checked against `master` at `648b1dd`. The fix is linked above; happy to open a PR if it helps.*

<!-- BODY END -->

