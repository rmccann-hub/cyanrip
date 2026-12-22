# Rig session 2026-12-22: `.39` through Platterpus 0.7.139, Full acceptance, one disc

**What this is.** Platterpus's *Full acceptance, one disc* test (`test: fullonedisc`, `run_size: full`) of `.39` at `b01dfff`, through Platterpus 0.7.139 (`362d392d`, released 2026-12-21). The owner ran it on the BDR-209D from 2026-12-22 04:54:58Z, unattended, on the reference disc: 14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`. **It is not evidence toward a close, and Z9 did not run.** The report says `counts_as_evidence: False`, and its transcript opens *"NOT THE FULL TEST (fullonedisc): it is NOT evidence toward a version or a handshake close"*. Its last section, Z9, is round 46's *Close the console* test (our lap 1 S29, as Platterpus's lap 2 S19 amends G3), and it did not run (point 1). It is the first run of `.39` with 0.7.139, the newest pair since 2026-12-21.

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-22: `platterpusFullonedisc20261222t045458z.tar.gz`, sha256 `39065893f00c5fed009c4335106468be5dfff3d9cdae326682f5bb922ca12c01`, 11,915,172 bytes.
- **Integrity.** All 607 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 533 files and its `SHA256SUMS`:
  - 240 `--diagnostics` records;
  - 240 album files: 87 cyanrip logs and their 87 CUE sheets, 40 EAC-compatible logs, 10 securing-pass logs, 9 `platterpus-verified-read.txt` chase files and 7 addenda;
  - 46 session files: the transcripts, `session/run/report.json`, the kernel-log files, the rig check, the app's log and the drive-speed history;
  - 7 files at the top: `MANIFEST.txt`, `DIAGNOSTICS.txt`, `RIPLOGS.txt`, `SOURCES.txt`, `UNGRADED.txt`, `WINDOWS-TO-FRONT.txt` and `drive-report.txt`.
- **Not filed,** 75, each with its hash in `SHA256SUMS`: 40 `.platterpus.json` reports, 29 screenshots, `COMPONENTS.json`, `SETTINGS.json`, one CTDB submission (`session/run/ctdbsubmission1538.json`), `config.toml`, `drive-speed-history.svg`, and a rotated app log, `session/zz-applog-rotations/03platterpus/log.txt.1`.

**Checks.**
- **Signatures.** All 106 signed files verify with `-Y`: 87 rip logs, 10 securing-pass logs, and the 121 sections of the 9 chase files. Redaction changed no file, so the filed bytes are the delivered bytes, and every filed log verifies as filed. On 2026-12-18 153 did not (PP-20; point 2).
- **Personal details.** Checked by the ingest against the owner's names list: 0 home paths, 0 hostnames and 0 names replaced.
- **The drive's serial.** The first filing under our masking rule (`tools/redact.py`, from `42eae4dd`), and it masked nothing: 0.7.139 sends the serial already masked (Platterpus's R407). Feature 0108h reads `2A` in each of its 12 bytes in 281 of the bundle's files, 241 of them filed. A search of the bundle and of what is filed for the reference drive's serial, as hex and as text, finds none.

**Read the build, not the date.**
- **Two builds, as the test means.** 234 records are `cyanrip-diagnostics/17` from `0.9.4-rc3+platterpus.39`. The other 6 are `/16` from `.38`, the approved pin, which the build-comparison sections install for their A/B rips (`accuracy A1` to `A4`, `timing A1` and `A2`), then put `.39` back.
- **Newest at the start.** `.39` was published on beta at `30e7855e` on 2026-12-17 (ledger row 56). 0.7.139's tag dates from 2026-12-21T23:53:18Z. The ingest reads both as the newest when the run began.
- **The verdict.** `pass 1095, fail 0, error 0, skipped 0, blocked 0, unreachable 1, info 143`, `ok: True` (`session/run/report.json`). The one unreachable step is point 9.
- **The times.** From 04:54:58Z to 17:14:35Z at the earliest, the start plus the steps' times: 44,377 s. Platterpus's estimate was *about 9h 25m to 14h 10m*; its report says *"took 12–13 h (inside)"*.

## What it establishes

1. **Z9, closing the console mid-rip, did not run (Platterpus's PP-13), so round 46's G3 is still unmet.** The script started a whole-disc rip of `drivecap console close` (L3019) and logged *">>> NOW: CLOSE THIS SCRIPT CONSOLE with its window's close button (the X)"* (L3021). Its `wait-for-rip` took 3,114 s, from about 16:23Z to 17:15Z. The rip finished all 14 tracks with the console still open, and the script logged *"PP-13 NOT RUN: the rip finished with the console still open"* (L3027). As on 2026-12-18, nobody was at the console. Platterpus's 0.7.139 runs the same step on its own, as *Close the console mid-rip* under *Tools → Run tests…*: about two minutes if the console is closed when asked (`platterpus@362d392d:src/platterpus/rig_scripts/closeconsole.txt:5-10`).
2. **PP-20 is fixed in 0.7.139.** Every app rip now passes `--stop-track-file` as a file under `/tmp`, `/tmp/platterpus-stop-track-…`, in 44 logs, made by `mkstemp` (Platterpus's R392). No `Invoked as:` line in any log holds a home folder, so redaction changes no signed header, and all 106 signed files verify as filed.
3. **`.39`'s stops, each signed.** All five runs a SIGTERM stopped exit 143 with a signed footer: `cancel me`, `sigterm opening`, `sigterm after read`, `sigterm reread` and `dckilled`. In all four app cancels the cancel's own SIGTERM reached cyanrip, which finished the read in hand, signed its log and let go of the drive; Platterpus's rescue sent nothing (`sigterm-world`, L926, L999, L1009 and L1023). `.39`'s second-signal path was not reached. Of the 240 records, 233 exit 0, 5 exit 143 (those stops), and 2 exit 64, both refusals the script asked for: `-D owrefusal`'s overwrite refusal, and `-t 99=title=forced` on a 14-track disc.
4. **`--lock-tray` held, and the button was not pressed (HW-26, closed).** In X7 the app's eject, `/usr/bin/eject -r /dev/sr0`, exited 1, *"eject: unable to eject"*, and the tray did not move (L2727). `press-eject-button 120` says *"not measured: nobody said they pressed the button within 120 s, the rip reported no media change, and the tray stayed shut"*, and the rip verified all 3 tracks (L2728). So neither PP-21 nor PP-22's case arose.
5. **Three SATA link resets, each a refused C2 read in track 3, tied by second and sector (HW-24, HW-1).** `session/run/kernelfullrun.txt` logs `hard resetting link` three times, each time back at 1.5 Gbps. They come at 15:13:58Z, 15:22:31Z and 15:30:33Z, on READ CD of 16 sectors at LBA 31171, 31346 and 31346, byte 9 = `12h`. Each is in a `-l 3 --read-c2` rip's record as a C2 refusal at that LSN, 0.8 to 1.4 s after the kernel's second: `dsnospeed2`, `dsspeedfour2` (`-S 4`) and `dsspeedtwentyfour1` (`-S 24`).
6. **The read-speed cap did not change within this run (HW-12, HW-25).** Platterpus read it 214 times, 14.0x each time, the cap the drive had at the end of 2026-12-19's run (`compare-drive-speed`, L2583). On 2026-12-10 and 2026-12-18 it moved to 40x and back at probes `afterkill` and `aftertray2`; here it did not. One run does not say why.
7. **`-S` set every speed asked (HW-9).** `-S 1`, `-S 4`, `-S 24`, `-S 40` and `-S 48` print `Speed:          1x`, `4x`, `24x`, `40x` and `48x`, none refused. With none asked, `Speed:          default (drive not asked whether it can change speed)` prints in 205 logs.
8. **Tracks 3 and 5, as before (HW-25).** Thirteen tracks reached the repeat limit, each track 3 or 5: twelve in nine securing passes, and one in the secure re-read itself. Track 5's reads split between `E0036697` and `6902BCF0`, and AccurateRip overruled every agreement on either. Track 3 kept `59D352DD`, verified at confidence 200, in two securing passes where at most two reads agreed; in two others AccurateRip overruled an agreement on `3D8FCF0C`. Platterpus's CTDB repair rewrote track 5 in 7 rips, toward entry 32115 (*"CTDB repair committed: entry 32115, tracks (5,)"* 7 times in `session/artifacts/02platterpus/log.txt`). Every repeat-limit `Done;` line that names a last read not kept prints its clause (`read-run.py`, REPEAT LIMIT).
9. **The rest of the verdict.** `expect-offset-refusal` (L485) is `unreachable`, as on every run on this drive, which AccurateRip lists at +667. `expect-deemphasis-pair` (L1811) now passes: both arms read track 1 as `B0D122E7`, and forcing de-emphasis delivered -20.7 LUFS against -19.9 LUFS disabled. On 2026-12-18 it was blocked, 0.7.138 having been built before `.39` was published.
10. **`.39` reads as fast as `.38`.** Platterpus's timed A/B over tracks 1 to 3 gives `.39`/`.38` = 0.999 and 0.997 (`compare-timings`, L1893).
11. **Every rip read without a ripping error.** All 218 cyanrip logs, the chase sections among them, end `Ripping errors: 0`. 217 print `Read stalls:    none (no read exceeded 10s)`. The other is J3's `second reader`, read while a second `cyanrip -I` opened the drive: longest 20 s, track 3, LSN 39980.
12. **Track 9's pregap stays undecided between 94 and 95 frames (HW-31).** `expect-pregaps-agree` (L2852) finds the 95 logs it compared differ only at track 9, some at 95 frames and others undecided, `94 or 95`.
13. **The cache probe answers as on every run since 2026-09-17.** First probe: `128 to 255 sectors`, uncached read 363.0 ms, cached read 1.2 ms, three re-reads after a 256-sector run at 59.1 ms or more, beside `cd-paranoia -A`'s 140 sectors (`session/transcript.txt`).
14. **`Recordable:` and the ATIP.** All 87 logs print `Recordable:     no, CD-ROM (drive's current profile)`, as do the 21 `-I` probes in the report. This pressed disc answers no ATIP in any record that opened the drive.

## Not run in this test

The damaged disc, the Disc census, the unknown disc and the CD-R belong to the whole Full acceptance run (*"this run did not reach the disc loop"*). So does `--measure-accurate-stream`. No track was named to `--stop-track-file`, so no record has `stopped_on_request`.

## Questions, gaps and next time

- **Questioned:**
  - X7's words still say *"the tray stayed shut"* from no press, no media change and no tray-open sense (L2728). Here the media-change half supports it, unlike PP-22's case, but the poll still sleeps while a rip holds the drive. Platterpus's, under PP-22.
  - The read-speed cap held at 14.0x through the whole run, where two earlier runs saw it move at the same two probes (point 6). Ours to watch, under HW-25, in the next run.
- **Possibly missing:** Z9 (point 1), the one part of round 46's goal left. Our owner's: run *Close the console mid-rip* on its own with the reference disc in, and close the console when it asks.
- **To add next time:** someone at the console for Z9, and at the drive for X7's button.
- **More than we asked:** 0.7.139 masks the drive's serial in what it sends (Checks), and its de-emphasis pair runs again (point 9).
