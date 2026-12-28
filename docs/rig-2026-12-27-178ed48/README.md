# Rig session 2026-12-27: `.41` through Platterpus 0.7.143, Full acceptance, one disc

**What this is.** Platterpus's *Full acceptance, one disc* test (`test: fullonedisc`, `run_size: full`) of `.41` at `178ed48`, through Platterpus 0.7.143 (`fee762fc`), both released on 2026-12-27. The owner ran it on the BDR-209D from 2026-12-27 13:38:21Z, on the reference disc: 14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`. It is the first time `.41` has read a drive. **It is not the run round 48 closes on:** the report says `counts_as_evidence: False`, and G3 asks for the whole Full acceptance run, over every kind of disc. **Nothing failed and nothing was blocked, and we found no defect in `.41`.** Neither of the two things `.41` still has to show a drive was reached (points 3 and 4).

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-28: `platterpusFullonedisc20261227t133821z.tar.gz`, sha256 `ac00ec5c16083cc5967008fbba343cfcbcd8c0ec0d1a820826a7dc8d927cfae2`, 10,645,908 bytes.
- **Integrity.** All 584 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 511 files and its `SHA256SUMS`:
  - 221 `--diagnostics` records;
  - 236 album files: 87 cyanrip logs and their 87 CUE sheets, 40 EAC-compatible logs, 9 securing-pass logs, 7 `platterpus-verified-read.txt` chase files and 6 addenda;
  - 47 session files: the transcripts, `session/run/report.json`, the kernel-log files, the rig check, the app's log and the drive-speed history;
  - 7 files at the top: `MANIFEST.txt`, `DIAGNOSTICS.txt`, `RIPLOGS.txt`, `SOURCES.txt`, `UNGRADED.txt`, `WINDOWS-TO-FRONT.txt` and `drive-report.txt`.
- **Not filed,** 74, each with its hash in `SHA256SUMS`: 40 `.platterpus.json` reports, 29 screenshots, `COMPONENTS.json`, `SETTINGS.json`, one CTDB submission (`session/run/ctdbsubmission1535.json`), `config.toml` and `drive-speed-history.svg`.

**Checks.**
- **Signatures.** All 199 logs verify with `-Y`: 87 rip logs, 9 securing-pass logs, and the 103 sections of the 7 chase files. Every one reaches its signed footer. Redaction changed no file, so the filed bytes are the delivered bytes.
- **Personal details.** Checked by the ingest against the owner's names list: 0 home paths, 0 hostnames and 0 names replaced.
- **The drive's serial.** Nothing to mask: Platterpus sends it already masked.

**Read the build, not the date.**
- **Two builds, as the test means.** 193 logs and 215 records are `.41`'s. The other 6 of each are `.40`'s (`9559c6f`), which the build-comparison sections install for their A/B rips (`accuracy A1` to `A4`, `timing A1` and `A2`) and then replace with `.41`. All 221 records are `cyanrip-diagnostics/18`.
- **Newest at the start.** `.41` is release 60 in `docs/release-ledger.tsv`, its row of 05:59:18Z that day, and 0.7.143's tag dates from 05:56:56Z. The ingest reads both as the newest when the run began. No newer release of either came before it ended.
- **The verdict.** `pass 1095, fail 0, error 0, skipped 0, blocked 0, unreachable 1, info 143`, `ok: True` (`session/run/report.json`).
- **The times.** From 13:38:21Z to 2026-12-28 01:40:43Z at the earliest, which is the start plus the report's step times: 12 h 2 min. Platterpus's report says *"Estimated 9–14 h; took 12–13 h (inside)"*.

## What it establishes

1. **`C2 errors:` says on a drive which answer it read (US-85, new in `.41`).** 163 of `.41`'s 193 logs print `declared supported by drive (CD Read feature, not the capabilities page), not used`, and the 30 rips given `--read-c2` print `read with each sector (--read-c2)`. `.40`, on the same drive the same day, prints `not declared by drive (capabilities page, not measured)` in all six of its logs. That is the wrong impression US-85 was opened for, and `.41` no longer gives it.
2. **Track 9's pregap is 95 frames in all 199 logs (HW-32's fix, holding).** In `.41`'s 193, by its own `Pregap re-reads:` block: 158 were decided from 207 failed reads, each one bit from passing the CRC; 18 by a raw read that passed it, after 1 to 201 reads; 17 needed no re-read. `.40`'s six were all decided by the one-bit reads. Platterpus's own comparison agrees: `expect-pregaps-agree` (L2849), 94 logs, identical.
3. **HW-33 was not reached, and could not be on this disc.** One sector of it is left undecided, never two, so no log prints `raw P-W of LSN A to B`. The disc for it is the CD-R `PKt4tUZ9zkm_5aEh6ButPQLlNs0-`, in the whole run.
4. **HW-34 was not reached: the button was not pressed.** In X7 the app's eject exited 1, *"eject: unable to eject"*, and the tray did not move (L2724). `press-eject-button 120` (L2725) says *"nobody said they pressed the button within 120 s, the rip reported no media change, and the tray was not seen open"*. The rip verified all 3 tracks. In this test the step comes some 11 hours in; in the whole run it comes minutes after the last disc change.
5. **The change behind HW-34 raised no false alarm.** `.41` stops at the first read the drive answers with *medium not present*. No disc left the drive during a rip in this run, and none of `.41`'s 193 logs says `no disc present` or `media changed`.
6. **`Lock at exit:` printed wherever the lock was held, 153 of 153 logs, and nowhere else.** 148 read `held`, `.40`'s six among them. Five read `not read (the run was stopped by a signal)`, and they are the five runs a SIGTERM stopped (point 7). `NOT held` did not occur (point 4).
7. **Every stop is signed.** The five runs a SIGTERM stopped exit 143 with a signed footer. In all four app cancels the cancel's own SIGTERM reached cyanrip, which finished the read in hand and signed its log (`sigterm-world`, L925, L998, L1008 and L1022). Of the 221 records, 214 exit 0, 5 exit 143, and 2 exit 64, refusals the script asked for: `-D owrefusal`'s overwrite and `-t 99=title=forced`.
8. **The SATA link was reset once, the fourteenth on file, and it is the same thing again (HW-24).** At 23:50:20Z, a READ CD of 16 sectors asking for C2 pointers, at LBA 31396 in track 3 (`session/run/kernelfullrun.txt`). It falls on the sector the record `cyanrip-diagnostics-20261227T234951Z.json` says the drive refused, at 23:50:20.486Z. **That rip still read track 3 right:** `59D352DD`, matched by AccurateRip. No other of the 30 `--read-c2` rips records a refused read.
9. **Every rip read without a ripping error.** All 199 logs end `Ripping errors: 0`. The only stalls are J3's `second reader`, read while a second `cyanrip -I` opened the drive: 18 reads over 10 s, the longest 23 s, at track 3, LSN 36387.
10. **Tracks 3 and 5, all read at a 14x cap (HW-25).** Over the logs and chase sections (`tools/cross-rip.py`), track 3 reads `59D352DD`, which AccurateRip matches, in 45 of 76 reads, across 22 distinct CRCs. Track 5 reads `C96464AB`, the match, in **1 of 175**, a read of the chase after the first whole-disc rip; the others are `E0036697` 100 times, `6902BCF0` 71, `2FD37C54` twice and `4065BECC` once. Every other track agrees in every read, **track 1 in all 34**.
11. **The cap read 40x at one opening of the drive and 14x at every other.** After X5's first tray cycle the `-I` run `cyanrip-diagnostics-20261228T003624Z.json` reads 40x at its open and its exit; the next, after the second cycle, reads 14x. No track was read at 40x.
12. **`.41` reads as `.40` does.** Timed over tracks 1 to 3, `.41`/`.40` = 0.995 and 1.005 (`compare-timings`, L1890). Track 3 read right in 3 of 4 rips under each (`compare-accuracy`, L2026).
13. **The drive ignored every speed it was asked for, again (US-89).** The 13 logs of a rip with `-S`, at 1x, 4x, 24x, 40x and 48x, read their tracks at 2.9x to 3.4x whichever was asked, 1x among them at 3.0x.
14. **Platterpus's 0.7.143 read every line on real output.** Nothing in its 40 reports, schema 60, is marked unrecognised. Seven of its eight whole-disc rips had track 5 repaired from CTDB. Read from the bundle; the reports are not filed. *(This said six until 2026-12-28; Platterpus counted seven, its round 48 lap 6 S12, and the 40 reports say seven.)*
15. **The cache probe answers as on every run since 2026-09-17.** First probe: `128 to 255 sectors`, uncached read 363.0 ms, cached read 1.4 ms, three re-reads after a 256-sector run at 58.4 ms or more, beside `cd-paranoia -A`'s 140 sectors (`session/transcript.txt`). The offset search found +667 (confidence 14), and all 199 logs print `Recordable:     no, CD-ROM (drive's current profile)`.

## Not run in this test

The unknown disc, the CD-R, the damaged disc and the two discs from one set belong to the whole Full acceptance run: the report says of each *"not asked for: this run did not reach the disc loop"*. The last step, closing the console mid-rip, logged `PP-13 NOT RUN` with nobody at the console (L3024); round 48 has not asked for it. `expect-offset-refusal` (L484) is `unreachable`, as on every run on this drive, which AccurateRip lists at +667. No track was named to `--stop-track-file`, which 49 logs passed.

## Questions, gaps and next time

- **Questioned:**
  - Why a C2 read in this stretch of track 3 resets the link on some runs and not on others (point 8). Not known. HW-24 is closed and still watched, and `tools/read-run.py` ties each reset to its read by itself.
  - Platterpus's `expect-installed setup` (L2876) is `not determined`, *"no run of setup has been recorded on this machine"*. Platterpus's to say whether that is what it means to report after an update; the round needs nothing from it.
- **Possibly missing:** the button press at X7 and the CD-R, for HW-34 and HW-33.
- **To add next time:** the whole *Full acceptance* test, not the one on one disc, with the CD-R `PKt4tUZ9zkm_5aEh6ButPQLlNs0-` among its discs, and someone at the drive for the button.
- **More than we asked:** what one more run says of tracks 3 and 5 at the 14x cap (point 10), and `.41` beside `.40` on one drive in one day (points 1 and 12).
