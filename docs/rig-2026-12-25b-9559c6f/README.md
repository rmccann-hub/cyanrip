# Rig session 2026-12-25b: `.40` through Platterpus 0.7.141, the whole Full acceptance run

**What this is.** Platterpus's whole *Full acceptance* test of `.40` at `9559c6f`, through Platterpus 0.7.141 (`12fe1075`). The owner ran it on the BDR-209D from 2026-12-25 15:36:22Z to 2026-12-26 10:16:41Z, 18 h 40 min, to its end, over five discs. It is the run round 47's G3 asks for (our lap 1 S23, as Platterpus's lap 2 S16 amends it): run to its end, filed here, with an ordinary rip's `Lock at exit:` and every whole-disc rip's `Pregap re-read:` read on the rig (points 2 and 3). **We found no defect in `.40` that makes the build under test unsafe.** All ten steps that did not pass share one cause outside cyanrip (point 1).

**Where it comes from.** The run's own folder was moved to the Trash while the run was reading, so its report and transcript could not be written there. The owner sent the record in four uploads on 2026-12-26, and together they hold it whole:

| Upload | sha256 | Bytes | Filed under |
|---|---|---|---|
| `platterpusFull20261225t153622z.tar.gz`, the app's bundle | `26bd3aac969afd9d939e4da748d4d2cd58165792682b2f26dc6e14a985ee6022` | 2,521,589 | here |
| `platterpus-recovered.tar.gz`, the folder's logs, CUE sheets, records and text files, taken from the Trash | `cbd9eeb8648662c58277b196a4193c6ca9f732b2bf418624734d084cc2abb12c` | 6,982,663 | `recovered/` |
| `platterpus-transcript.txt`, saved from the app's window | `e77d7891f27aa1895c558d7cb59fc4529d9f1bcc0afc5279340d38827c02a619` | 1,498,664 | `owner/` |
| `kernel-run.txt`, the kernel's lines about the drive over the whole run | `a182e5dcacd6d5238613377b402daa900450c2574ec3fd12b36c7e399bf7700e` | 156 | `owner/` |

- **Integrity.** All 191 members the bundle's `MANIFEST.txt` hashes match the sender's hashes. The other three came with no hashes of their own; what holds them together is point 1's last paragraph.
- **Filed,** 595 files, and a `SHA256SUMS` in each of the three parts:
  - the bundle's 183: 76 `--diagnostics` records, 45 cyanrip logs and their 45 CUE sheets, 3 EAC-compatible logs, `repeat rip 5`'s securing pass, chase file and addendum, the app's log, the drive-speed history and 9 files more;
  - the recovered folder's 410: 203 records, 52 cyanrip logs and their 52 CUE sheets, 43 EAC-compatible logs, 59 text files, among them 10 securing passes, 5 chase files and 7 addenda, and the rig check's `argv-probe.json`;
  - the transcript, with 312 home-folder paths masked (filed sha256 `87e8cd58f1a6…`, whole in `owner/SHA256SUMS`), and the kernel's lines as sent.
- **Not filed,** 55, each with its hash in the `SHA256SUMS` of its part: 9 of the bundle's and 46 of the recovered folder's, 44 of them `.platterpus.json` reports and 2 CTDB submissions.

**Checks.**
- **Signatures.** All 249 signed logs verify with `-Y`: 97 rip logs, 11 securing passes and the 141 sections of the 6 chase files. Redaction changed none of them. 243 are `.40`'s and 6 are `.39`'s.
- **Personal details.** Checked by the ingest against the owner's names list. Home-folder paths were masked in the recovered folder's text files and in the transcript.
- **The drive's serial.** Masked where the recovered folder's records held it; the bundle came with it masked.

**Read the build, not the date.**
- **Two builds, as the test means.** 273 records are `cyanrip-diagnostics/18` from `0.9.4-rc3+platterpus.40`. The other 6 are `/17` from `.39`, which the build-comparison sections install for their A/B rips and then replace.
- **Newest at the start.** Platterpus's `expect-newest-pair` (L421) passes: `.40` at `9559c6f` (release 58, beta) with 0.7.141.
- **The verdict.** `pass=1449 fail=5 error=5 skipped=1039 blocked=0 unreachable=1 info=239`, from the transcript's last lines, which match the app log's. The skips are the per-disc sections that do not fit the disc in the drive.

**The discs.** The reference disc (14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`); two from one set, discs 3 and 4 of 4 (`bkyFFk2LvIJXMj3E1Is2rA8Rj9U-`, `rBin7wC6wjdr7ZsrLr.6j6rYAkA-`); a CD-R MusicBrainz does not know (`PKt4tUZ9zkm_5aEh6ButPQLlNs0-`); and the rig's damaged disc (`zxtbw2JgJ.kZBiyIcKOQvn2ZTUM-`). Every kind of disc the test asks for was in it, for the first time in one run of `.40`.

## What it establishes

1. **All ten steps that did not pass come from the run's folder going away under it.**
   - **When.** Between 01:16:37 and 01:33:52 EST on 2026-12-26, during `repeat rip 4`, the session folder went to the Trash. Free space on the disk read the same before and after. We found nothing in 0.7.141 that moves it, and we have not established what did.
   - **cyanrip read on.** `repeat rip 4` finished all 14 tracks with `Ripping errors: 0` and signed its log, inside the folder where it then was, and exited 0. The app looked for that log at the old path, so four steps fail (L2633 to L2636, *"no rip log has been parsed in this session"*).
   - **The app put back part of the folder.** Later rips made `rips/` again, and nothing made `evidence/run/`. So five `record-kernel-log` steps error with `FileNotFoundError` (L2686, L2750, L3047, L3150, L3222), L3275 fails on those five tracebacks, and the run's `report.json` and transcript were never written.
   - **Nothing is missing of cyanrip's.** All 279 records the app's log names are filed, 76 from the bundle and 203 from the Trash. The transcript's tally is the app log's.
2. **`.40` decided track 9's pregap in every log of the reference disc, 163 of 163, at 95 frames (HW-32).** `.39`'s six logs in the same run all say `94 or 95 frames (undecided)`. In 138 logs 207 raw reads all failed their CRC, each one bit from passing; in 8 a raw read passed; in the other 17 the formatted-Q search decided it alone. All seven whole-disc rips print `Pregap re-read:` and decided it. Platterpus's `expect-pregaps-agree` (L3253) finds 46 logs identical. With 2026-12-23's 197 logs, that is 360 of 360.
3. **`Lock at exit:` printed in every `.40` log whose lock was held, 194 of 194, and in no other (US-79).** 187 read `held`; 7 read `not read (the run was stopped by a signal)`, the runs a SIGTERM stopped. **`NOT held` did not occur: nobody pressed the drive's button** (point 11).
4. **Every rip of an undamaged disc read without a ripping error, and the drive's link was not reset.** All 177 logs of the other four discs end `Ripping errors: 0`. The kernel wrote two lines about the drive in the whole run, both at 11:04:24 EST, a disc change (`ata2: SATA link up 1.5 Gbps`). Reads over 10 s came in one log of them, J3's `second reader`, read while a second `cyanrip -I` opened the drive: 15, the longest 20 s. None of the 32 `--read-c2` runs records a refused C2 read.
5. **The damaged disc did what it is for.**
   - 28 of its 72 logs report errors, every one a paranoia skip, and 6 hold reads over 10 s, the longest 34 s.
   - `damaged secure reread` read tracks 1 to 17 with 15 skips, all in tracks 11 to 17. Its first read matches AccurateRip on the whole of tracks 1 to 11, and Platterpus's report counts 12 tracks after the reads that follow. Tracks 1 to 10 read the same every time. From track 12 on almost no two reads agree: tracks 13, 14 and 15 gave 26 different checksums in 26 reads each.
   - Track 17 alone, with `--read-c2` and `-Z 2`, reported 73 skips and 8 long reads (`dcdamagedctwo`). With paranoia off (`dcdamagedpzero`) the same track reads in 12 s and reports none, because nothing then checks it: its log says `Paranoia level: none`, and AccurateRip matches frame 450 only.
   - `damaged stop track` was given track 18 in its `--stop-track-file` after two reads over 10 s, and the log says `Track 18 not read whole: stopped on request before a whole read finished`. Platterpus reads it as not ripped and not an error (`expect-stopped-on-request 18`).
   - `damaged sigterm` stopped in track 18 with a signed footer, `no (interrupted by SIGTERM, 0 of 18 tracks)`.
6. **Seven stops by signal and two refusals, each as asked.** Of the 279 records, 270 exit 0, 7 exit 143 with a signed footer, and 2 exit 64: `owrefusal`'s refusal to overwrite, and `-t 99=title=forced`.
7. **Track 1 of the reference disc read wrong once, with no error reported.** `full acceptance…`, the first whole-disc rip, begun at 18:42:30 EST, minutes after the last disc change and X7, reads it `64CA69D1`: `Track 1 read with no error reported.`, and AccurateRip matches frame 450 only. Its securing pass read it `B0D122E7` three times, as did every other read, 35 of 36, so the wrong read did not reach the finished album. The same wrong value is on file from 2026-09-28, 2026-11-17 and 2026-12-22: it differs in the track's second 162 only (our round 41 lap 5 S14), so this is one place on the disc that this drive now and then reads wrong the same way, without saying so.
8. **Tracks 3 and 5, all at 14x.** Track 3 reads `59D352DD`, which AccurateRip matches, in 35 of 70 reads, over 23 checksums. Track 5 matches the whole track in none of 137: `E0036697` 93 times, `6902BCF0` 43 and `2FD37C54` once, each matched on frame 450 only. CTDB repaired it in 6 rips, toward entry 32115. Over tracks 1 to 3 the A/B reads track 3 right in 2 of 4 rips under `.39` and 1 of 4 under `.40`, too few to tell the builds apart: elsewhere in the run `.40` read it right 31 times of 60.
9. **`.40` reads as fast as `.39`.** Platterpus's timed A/B gives 0.998 and 0.992 (L2358).
10. **The first rip of the CD-R could not place one pregap, and said so.** `securing cancel`, at 15:55:58Z, lists `pregap of track 2 unknown (sub-channel search bounds did not meet)`. The disc's other five logs say 150 frames, found by asking for 3 sectors. Its `Pregap searches:` line says why: of 221 sectors asked, 217 frames were another sector's and 35 reads failed their CRC, and the search was left with two sectors, LSN 21078 to 21079. The raw re-read runs only where one sector is left, so it did not run. The log is right as printed; the wider re-read is `docs/OPEN-ITEMS.md`'s US-82.
11. **The button step ran without a press.** X7 asked for one at 18:33 EST for 120 s (L999), and nobody pressed it. The app's eject under the lock was refused and the tray did not move. The step still says no record was named for the rip, the fault Platterpus fixed on their `main` after 0.7.141 (R424, PP-21).
12. **The speed cap.** 190 records read 14x at both ends and 81 read 40x at both. It rose to 40x across two of the disc changes, fell back once inside an `-I` run (`cyanrip-diagnostics-20261225T154005Z.json`) and once across the last disc change, and read 14x from there to the end. The CD-R and the damaged disc read at 40x. The other three discs read at 14x in every log.
13. **`Recordable:` is right on every disc.** All 6 logs of the CD-R print `yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)`. The other four discs print `no, CD-ROM`, and answer no ATIP.
14. **The other checks.** `-f` finds +667 at confidence 14. The cache probe says `128 to 255 sectors`, the first at 363.1 ms uncached and 1.1 ms cached, beside `cd-paranoia -A`'s 140, 144 and 140 sectors. `expect-deemphasis-pair` (L2276) passes: `B0D122E7` in both arms, -20.7 LUFS forced and -19.9 disabled. `expect-offset-refusal` (L756) is `unreachable`, as on every run of this drive. Platterpus's 47 reports, schema 58, hold no unrecognized line; read here, not filed.

## Not run in this test

The drive's button (point 11), and the by-hand tests after the run (closing the console mid-rip, and the census after a suspend, a restart and a power-off), which round 47 does not wait on.

## Questions, gaps and next time

- **Questioned:** what moved the session folder to the Trash (point 1). The owner has been asked.
- **Platterpus's to look at:** a run whose folder goes away keeps reading for hours with nowhere to write its report, and says so nowhere on screen (PP-30 in `docs/OPEN-ITEMS.md`).
- **Possibly missing:** a press of the drive's button, for `NOT held`. A five-minute rip by hand gives it (HW-32).
- **To add next time:** nothing for cyanrip.
- **More than we asked:** the disc's track 1 has a place that reads wrong the same way about once in thirty-six reads here (point 7).
