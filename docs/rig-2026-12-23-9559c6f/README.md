# Rig session 2026-12-23: `.40` through Platterpus 0.7.141, Full acceptance, one disc

**What this is.** Platterpus's *Full acceptance, one disc* test (`test: fullonedisc`, `run_size: full`) of `.40` at `9559c6f`, through Platterpus 0.7.141 (`12fe1075`, released the same day). The owner ran it on the BDR-209D from 2026-12-23 12:34:11Z, on the reference disc: 14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`. It is the first time `.40` has read a drive. **It is not evidence toward a close:** the report says `counts_as_evidence: False`, and round 47's G3 asks for the whole Full acceptance run (our lap 1 S23, as Platterpus's lap 2 S16 amends it). What it does show is what `.40` adds, on the drive it was built for (points 1 and 2).

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-23: `platterpusFullonedisc20261223t123411z.tar.gz`, sha256 `a7584de799e9ef5cdf7cdfd252757a1ea67700cd1c680721fd8f0a6e83af2dd4`, 11,164,997 bytes.
- **Integrity.** All 585 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 512 files and its `SHA256SUMS`:
  - 226 `--diagnostics` records;
  - 234 album files: 87 cyanrip logs and their 87 CUE sheets, 40 EAC-compatible logs, 8 securing-pass logs, 7 `platterpus-verified-read.txt` chase files and 5 addenda;
  - 45 session files: the transcripts, `session/run/report.json`, the kernel-log files, the rig check, the app's log and the drive-speed history;
  - 7 files at the top: `MANIFEST.txt`, `DIAGNOSTICS.txt`, `RIPLOGS.txt`, `SOURCES.txt`, `UNGRADED.txt`, `WINDOWS-TO-FRONT.txt` and `drive-report.txt`.
- **Not filed,** 74, each with its hash in `SHA256SUMS`: 40 `.platterpus.json` reports, 29 screenshots, `COMPONENTS.json`, `SETTINGS.json`, one CTDB submission (`session/run/ctdbsubmission1538.json`), `config.toml` and `drive-speed-history.svg`.

**Checks.**
- **Signatures.** All 102 signed files verify with `-Y`: 87 rip logs, 8 securing-pass logs, and the 108 sections of the 7 chase files. Redaction changed no file, so the filed bytes are the delivered bytes.
- **Personal details.** Checked by the ingest against the owner's names list: 0 home paths, 0 hostnames and 0 names replaced.
- **The drive's serial.** Nothing to mask: 0.7.141 sends it already masked.

**Read the build, not the date.**
- **Two builds, as the test means.** 220 records are `cyanrip-diagnostics/18` from `0.9.4-rc3+platterpus.40`. The other 6 are `/17` from `.39`, the approved pin, which the build-comparison sections install for their A/B rips (`accuracy A1` to `A4`, `timing A1` and `A2`), then put `.40` back.
- **Newest at the start.** `.40` was published on beta by `2bba2576`, merged at `cd9a7e50` on 2026-12-23 at 07:11Z (ledger row 58), and 0.7.141's tag dates from 06:52:26Z that day. The ingest reads both as the newest when the run began.
- **The verdict.** `pass 1093, fail 0, error 0, skipped 0, blocked 2, unreachable 1, info 143`, `ok: False` (`session/run/report.json`). The two blocked steps are why it is not `ok`, and neither is cyanrip's (point 10).
- **The times.** From 12:34:11Z to 2026-12-24 00:43:11Z, the last step's end: 43,577 s of steps, 12 h 6 min. Platterpus's report says *"Estimated 9–15 h; took 12–13 h (inside)"*.

## What it establishes

1. **`.40` decided track 9's pregap in every log it wrote, 197 of 197, at 95 frames (HW-32).** Its logs all list `95 frame pregap in track 9, merging into track 8`. The six logs `.39` wrote in the same run, on the same disc, all list `94 or 95 frames (undecided)`. How `.40` decided, by its own `Pregap re-reads:` block:
   - in 161 logs, `207 reads; 207 failed the CRC; 0 frames were another sector's; decided it from 207 failed reads, each one bit from passing the CRC`. In none was the count of one-bit reads below the count of reads, so every failing read of LSN 145567 in those logs is one bit from passing, which no log could say before;
   - in 6 logs a raw read passed its CRC, after 96, 103, 106, 122, 169 and 176 reads, and decided it as `.38` and `.39` would have;
   - in the other 30 the formatted-Q search decided it by itself, and no re-read ran.

   All three ways say 95. `drivecap console close`, `repeat rip 1` and the six other whole-disc rips print the new `Pregap source:`, *"raw P-W reads one bit from passing the CRC decided it"*, in track 9's own block.
2. **`Lock at exit:` printed wherever the lock was held, 151 of 151 logs, and nowhere else (US-79, HW-32).** 146 read `held (the drive's lock state, read before cyanrip released it)`. Five read `not read (the run was stopped by a signal)`, and they are the five runs a SIGTERM stopped (point 3). The 46 `.40` logs with no `Tray lock:      held` have no such line, nor do `.39`'s six. **`NOT held` did not occur**, since nobody pressed the drive's button (point 4), so that form is still seen only in tests.
3. **`.40`'s stops, each signed.** All five runs a SIGTERM stopped exit 143 with a signed footer: `cancel me`, `sigterm opening`, `sigterm after read`, `sigterm reread` and `dckilled`. In all four app cancels the cancel's own SIGTERM reached cyanrip, which finished the read in hand and signed its log (`sigterm-world`, L926, L999, L1009 and L1023). Of the 226 records, 218 exit 0, 5 exit 143, and three are refusals the script asked for: 2 exit 64 (`-D owrefusal`'s overwrite refusal, and `-t 99=title=forced`), and 1 exits 74, `-d /dev/sr99`, a drive that does not exist, whose record holds `Unable to open device: /dev/sr99` and `open(2) of /dev/sr99: No such file or directory`.
4. **The button was not pressed, so PP-21 is not settled.** In X7 the app's eject exited 1, *"eject: unable to eject"*, and the tray did not move (L2727). `press-eject-button 120` (L2728) now says what each half of it knows: *"nobody said they pressed the button within 120 s, the rip reported no media change, and the tray was not seen open"*, that whether the lock kept it shut *"is not determined"*, and *"cyanrip's Lock at exit: says the drive's lock state still read held at the end, before cyanrip released its own lock (the drive's state, not whose lock it is)"*. That is the line's first use by a reader. The rip verified all 3 tracks.
5. **Platterpus's 0.7.141 read every new line on real output.** Its 40 reports, schema 58, hold `rip.lock_at_exit` as `held` in 30, `not_read` in 4 and `not_present` in 6, and track 9's re-read as `decided_one_bit` with `one_bit_reads: 207` in 30. Nothing in any of them is marked unrecognised. Read from the bundle; the reports are not filed.
6. **The drive's read-speed cap moved inside one cyanrip run, with no disc loaded in between (HW-25).** After X5's third tray cycle, `-I` run `cyanrip-diagnostics-20261223T234949Z.json` found the drive idle and its GET PERFORMANCE answer at 40x (16.4x to 40.0x); at its exit, about 20 s later, the same query says 14x, and the next rip opened 14x a second after. **Two earlier filed runs hold the same thing, and our readings of them missed it:** 2026-12-14's `20261215T090141Z` and 2026-12-18's `20261219T042658Z`, each an `-I` after a tray cycle with the drive idle at its open. So the reading that the cap changes only across a load (2026-12-19, point 6) holds for that run and not for the drive. No track was read at 40x: the cap was 14.0x at every rip. What sets it is not established.
7. **`.40` reads as fast as `.39`.** Platterpus's timed A/B over tracks 1 to 3 gives `.40`/`.39` = 1.000 and 1.001 (`compare-timings`, L1893).
8. **Every rip read without a ripping error, and the SATA link was not reset (HW-24).** All 203 cyanrip logs, the chase sections among them, end `Ripping errors: 0`. 202 print `Read stalls:    none (no read exceeded 10s)`. The other is J3's `second reader`, read while a second `cyanrip -I` opened the drive: 17 reads over 10 s, the longest 21 s, at track 3, LSN 36356. `session/run/kernelfullrun.txt` holds no line about the drive, exit 0, and none of the 30 `--read-c2` runs records a refused C2 read.
9. **Tracks 3 and 5, all at 14x (HW-25).** Over the logs and chase sections (`tools/cross-rip.py`), track 3 reads `59D352DD`, which AccurateRip matches, in 32 of 89 reads, across 28 distinct CRCs. Track 5 reads `C96464AB` in none of 164: `E0036697` 115 times, `6902BCF0` 47 and `822AD005` twice, each matched on frame 450 only. The A/B reads track 3 right in 1 of 4 rips under `.39` and in none of 4 under `.40`, too few to tell the builds apart: elsewhere in the run `.40` read it right 30 times. Every other track agrees in every read, **track 1 in all 34**, so 2026-12-22's one wrong read of it after the cancel test did not recur. Platterpus's CTDB repair rewrote track 5 in 8 rips, toward entry 32115.
10. **The two blocked steps are the cover-art fetch, stopped by TLS on the way to coverartarchive.org.** L1285, 14:06:10Z: *"UNEXPECTED_EOF_WHILE_READING"*. L1545, 16:10:03Z: *"certificate verify failed: Hostname mismatch, certificate is not valid for 'coverartarchive.org'"*. Platterpus refused both, as it should, and fetched none. The bundle does not say what answered in that server's place.
11. **The rest of the verdict.** `expect-offset-refusal` (L485) is `unreachable`, as on every run on this drive, which AccurateRip lists at +667. `expect-deemphasis-pair` (L1811) passes: both arms read track 1 as `B0D122E7`, -20.7 LUFS forced. `expect-pregaps-agree` (L2852) reports track 9 as differing between rips, 95 frames against undecided: the undecided ones are `.39`'s six (point 1).
12. **The cache probe answers as on every run since 2026-09-17.** First probe: `128 to 255 sectors`, uncached read 362.6 ms, cached read 1.8 ms, three re-reads after a 256-sector run at 58.9 ms or more, beside `cd-paranoia -A`'s 144 sectors (`session/transcript.txt`).
13. **`Recordable:` and the ATIP.** All 203 logs print `Recordable:     no, CD-ROM (drive's current profile)`. This pressed disc answers no ATIP in any record that opened the drive.

## Not run in this test

The damaged disc, the Disc census, the unknown disc and the CD-R belong to the whole Full acceptance run, which round 47's close waits on. The last step, closing the console mid-rip, logged `PP-13 NOT RUN` with nobody at the console (L3027); round 47 does not need it. No track was named to `--stop-track-file`, so no record has `stopped_on_request`: 48 logs passed it.

## Questions, gaps and next time

- **Questioned:**
  - Why the cap reads 40x after some tray cycles and 14x once the drive has read (point 6). Ours to watch, under HW-25. The records already hold both ends, and `tools/read-run.py` does not compare them, which is how two runs went by.
  - What answered for coverartarchive.org at 16:10Z (point 10). Not cyanrip's. If the next run's fetch fails the same way, it is worth our owner's look at the network between.
- **Possibly missing:** a press of the drive's button at X7, for `NOT held` and PP-21.
- **To add next time:** the whole Full acceptance run, with someone at the drive for the button, minutes after the last disc change.
- **More than we asked:** how many of a rip's failing reads of LSN 145567 are the one-bit frame. All of them (point 1).
