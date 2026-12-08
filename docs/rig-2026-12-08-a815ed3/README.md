# Rig session 2026-12-08: `.37` through Platterpus 0.7.134, Full, on the reference disc, ended early

**What this is.** A Full acceptance run of `.37` at `a815ed3`, through Platterpus 0.7.134, run by the owner on the BDR-209D from 2026-12-08 01:12:04Z, on the reference disc: 14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`. 0.7.134 was tagged 2026-12-07 18:37:21Z. Its Full script carries both runs round 44 carried to round 45 (our round 44 lap 9 S7): the read-speed steps (its `drivespeedtests` block, sections W and Y) and the Drive cap test on the damaged disc (`damagedtests`, sections Z1 to Z6). It is not round 45's closing run, which needs `.38` (our round 45 lap 1). **It did not pass, and it ended early, at 10:33:10Z, before the damaged disc went in.**

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-08: `platterpusFull20261208t011203z.tar.gz`, sha256 `15cbf3c3ddf8a57db9940c9e6003454c02b1c599567ffefb6b79e9739b3c4d32`, 5,295,464 bytes.
- **Integrity.** All 344 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 308 files:
  - 40 album folders' cyanrip logs and CUE sheets, the 4 app rips' EAC-compatible logs, one securing-pass log and one `platterpus-verified-read.txt` chase file;
  - all 189 `--diagnostics` records;
  - the session transcripts, `session/run/report.json`, five kernel-log files, the two cache probes' four files, 12 tag dumps of ripped files, the rig check, and the app's log;
  - `MANIFEST.txt`, `DIAGNOSTICS.txt`, `SOURCES.txt` and `drive-report.txt`.
- **Not filed,** 37, with their hashes in `SHA256SUMS`: 29 screenshots, 4 `.platterpus.json` reports, `COMPONENTS.json`, `SETTINGS.json`, `session/artifacts/03platterpus/drive-speed-history.jsonl` and `session/artifacts/04platterpus/config.toml`.

**Checks.**
- **Signatures.**
  - **The rip logs:** all 41 verify with `-Y`: 40 `.log` files and the securing-pass log.
  - **The chase file** joins whole cyanrip logs, one per attempt, so `-Y` cannot verify it as a whole. Split at each banner and `Log FUN512:` line, it holds 15 logs, all of track 5. All 15 verify. A copy of the first with `Ripping errors: 0` changed to `1` fails, exit 2, so the check can fire.
- **Personal details.** `tools/redact.py` replaced nothing, checked against the owner's names list.

**Read the build, not the date.**
- **One build.** All 189 records name `0.9.4-rc3+platterpus.37` at `a815ed3`, and all 40 rip logs open `cyanrip 0.9.4-rc3+platterpus.37 (platterpus-fork-ga815ed3)`. Every one says `Handshake:      round 44 lap 3 OPEN, verdict OPEN -- released build` and `Consumer:       platterpus/0.7.134`.
- **Newest at the start.** The ingest reads `.37` (ledger row 53) and 0.7.134 as the newest pair when the run began.
- **The verdict.** `pass 858, fail 17, error 6, blocked 334, unreachable 128, info 110`, `ok: False` (`session/run/report.json`). **The run did not pass.**
  - **The unreachable steps:** `expect-offset-refusal`, as on every run on this drive, which is in AccurateRip's list; and 127 steps of sections P5 and P6, which compare a build with the approved pin and were skipped because the build under test is the pin (`skip-if-same-build`, L1876).
  - **The failed, errored and blocked steps** all follow one step, point 1.
- **The times.** From 01:12:04Z to 10:33:10Z, when the run's last step ended. Platterpus's own estimate was *about 16h 25m to 24h 35m*.

## What it establishes

1. **The run failed on a step missing from Platterpus's script, not on a read.**
   - **Section X7** (script lines L2657 to L2668, `platterpus@4faaa0e1:src/platterpus/rig_scripts/fullacceptance.txt:2657-2668`, and the same in `blocks/drivecaptests.txt:134-145`) starts an app rip of tracks 1 to 3 with `--lock-tray` (`rip`, L2661), waits 60 s, and then reads its accuracy (`record-accuracy`, L2665) with no `wait-for-rip` between. The step failed: *"no rip log has been parsed in this session ... Put it after a `rip` and its `wait-for-rip`."*
   - **From then on the rip held the drive.** Each later `cyanrip` step was refused, *"refusing to run the ripper while a rip is READING THE DISC"*: L2667, Y8's three rips (L2701, L2704, L2707), U2's closing probe (L2740), and Z2 and Z3's (L2940, L2955, L2959). Their `record-accuracy` steps and `compare-conditions 3` (L2702 to L2710, L2957) had nothing to read: 5 of the run's 6 errors. The sixth is X4's deliberate 30 s kill (L2581).
   - **The disc swap was refused:** *"a rip is reading the disc; the tray stays shut"* (Z1, L2924). The reference disc stayed in, so `expect-tracks 18+` failed (L2926), Z4 could not select track 18 or start its rip (L2974, L2976), and Z4's `abort-if-failed` ended the run (L2991).
   - **The X7 rip itself read cleanly.** Its log (`album/drivecap locked eject …/`) ends `Ripping errors: 0` and `Rip completed:  yes (3 of 14 tracks)`, signed, finished at 10:35:06Z, after the script had ended.
   - **Not run, so:** Y8 (track 3 at `-S 1` and `-S 40`), U2's closing cap, the damaged disc's Drive cap test (Z1 to Z6), its secure re-read (N2 to N5), the Disc census (Z7), the unknown disc (Z10) and closing the console mid-rip (Z9).
2. **The read-speed cap changed within a run for the first time on file, on reloads of one disc (HW-12, HW-25).** Section X5 opened and closed the tray three times with the reference disc in, each cycle taking 17.8 s to 18.1 s, and read the cap after each:
   - after the first, 14.0x (`aftertray1`, 10:25:39Z);
   - after the second, **40.0x**: page 2Ah's maximum and current read speed 40.0x, and GET PERFORMANCE 16.4x to 40.0x, in record `cyanrip-diagnostics-20261208T102758Z.json` and `aftertray2` (10:28:18Z);
   - after the third, 14.0x again, from record `…103037Z.json`.
   - Over the run, Platterpus read the cap 207 times: 14.0x every time but those two (`compare-drive-speed`, L2677). `Drive speed:    5.7x to 14.0x declared by drive (GET PERFORMANCE), not measured` is in all 40 rip logs. No rip read tracks 3 or 5 at 40x.
   - **Against the records:** on 2026-12-05 the Drive cap test's three tray cycles all read 14x (`docs/rig-2026-12-05-drivecap/`). HW-12 said of the cap *"within a run they never change"*; this run falsifies that. The same disc, in one boot, drew both caps, so the disc alone does not set it.
3. **One SATA link reset, on a C2 read in track 3 (HW-24, HW-1).**
   - **The kernel's lines** (`session/run/kernelfullrun.txt`, `journalctl -k` since the run's start, exit 0): at 09:30:59Z, `interface fatal error`, an `ATA bus error` on `Read cd be 04 00 00 7a a4 00 00 10 12`, and `hard resetting link`; at 09:31:00Z, `SATA link up 1.5 Gbps` and `configured for UDMA/100`. That command is READ CD of 16 sectors at LBA 31396 (`7AA4h`), byte 9 = `12h`: audio with C2 pointers, 2,646 bytes a sector, the `dma 42336` the kernel names. The file, taken at L2743 near the run's end, holds those 8 lines and no other about `ata2` or `/dev/sr0`.
   - **It fell inside one rip:** `dsnospeed3`, track 3 alone with `--read-c2`, from 09:30:35Z to 09:32:25Z (`cyanrip-diagnostics-20261208T093034Z.json`). LBA 31396 is in track 3 (LSN 28067 to 49919).
   - **That record counts one refused C2 read** (`c2_refused_reads: 1` on track 3), **the only one in all 189 records**. cyanrip reads a refused C2 read again without the flag (`src/cyanrip_main.c:1309-1316`); the record shows no failed read, and track 3 read `59D352DD`, which AccurateRip matched, v1 at confidence 128 and v2 at 200.
   - **Inferred, not shown:** that the refused read is the one the kernel reset. The record keeps a count, with no position or time, so only the window, the track and the command type tie them. A time and a position on each refused C2 read would settle it (our round 45 lap 1 S17).
   - **Against the records:** the two resets of 2026-12-05 were on the same command at LBA 31421, 25 sectors further on (HW-24). All three are in track 3, on a C2 read. All 26 of the run's link readings, before and after it, are 1.5 Gbps, `XFER_UDMA_5`, with no speed-down.
4. **`--lock-tray` held the tray in no rip (HW-26).** 136 of the 189 records' invocations carry `--lock-tray`. All 5 rip logs in the bundle that ran with it print `Tray lock:      not held: libcdio returned "driver operation not permitted", with no sense data`, as on 2026-12-04 and 12-05. So X7's eject steps measured nothing: *"the drive's lock was not held ... nothing was sent and nobody was asked"* (L2663, L2664). `.38` opens the drive for writing under `--lock-tray` (our round 45 lap 1 S6 to S10).
5. **Track 5: no read matched AccurateRip, and `C96464AB` never appeared (HW-25).** The records hold 135 reads of track 5: `E0036697` 84 times and `6902BCF0` 51. 105 of them are seven chases of 15 reads each.
6. **Track 3: `59D352DD`, matched by AccurateRip, in 18 of 34 reads (53%) (HW-25).** The others: `3D8FCF0C` 11 times, `52DFDF7D` twice, and `A0DC2DE2`, `2AC1F945` and `E45FCE56` once each. Earlier 14x runs gave 28% to 53%, and 2026-12-04 gave 27%.
   - **By condition,** from Platterpus's `compare-conditions` (L2228, L2301, L2522): no speed set, 2 of 3; `-S 4`, 0 of 3; `-S 24`, 2 of 3; `-S 48`, 0 of 1; no speed set after them, 1 of 1; early and late in a warm drive, 2 of 3 each; cold and hot, 0 of 1 each. One to three reads a condition, so no difference is claimed.
7. **Every rip read cleanly.** All 40 rip logs end `Ripping errors: 0` and `Read stalls:    none (no read exceeded 10s)`. Of the 189 records, 186 exit 0; the other three are the ones a run means to stop:
   - `cancel me` (section I, `…021207Z.json`), exit 143, interrupted by SIGTERM with 1 of its 3 tracks done, with `--lock-tray`. Platterpus's `sigterm-world` reads it as *"FORWARDED, probably"* (L1056).
   - `dckilled` (X4, `…102149Z.json`), exit 143, killed 30 s in, 0 tracks. Its log ends `Rip completed:  no (interrupted by SIGTERM, 0 of 14 tracks)`, signed.
   - the forced `-t 99=title=forced -I` refusal (section V, `…040928Z.json`), exit 64.
   - **Two records hold failed reads**, both the overread tests' reads outside the disc, sense key 5, ASC 21h (logical block address out of range): `overreadleadout` at LSN 268707 and 268708, and `overreadleadin` at LSN -1, with LSN -2 failing with no sense data.
8. **The cache probe:** `Cache probe:    128 to 255 sectors (294.0 to 585.7 KiB, uncached read 362.8 ms, cached read 1.4 ms, 3 re-reads after a 256-sector run took 58.4 ms or more)`, from `cyanrip -N --cache-probe -I` at L1656. Beside it, `cd-paranoia -A` reported `cache 144 sectors, defeated` (L1659); the second at L2549, 140. This is the cache table's forty-second row (`KNOWN-ISSUES.md`). `-f` found `+667` at confidence 14 (transcript line 1769), the drive's AccurateRip offset.
9. **The disc's other fields (HW-19).** All 40 rip logs print `Disc MCN:       none (libcdio returned none)` and `CD-TEXT:        none reported by libcdio (absent, or unreadable by this driver)`. Track 9's pregap is `94 or 95 frames (undecided)` in 35 of the 41 logs and 95 in the other 6, never 94; its CRC, `6F6E4A5F`, agrees in all 7 reads (HW-6). No other track's pregap differs between logs (`tools/read-run.py`).
10. **The bundle carries 56 of the run's 176 rip logs.** The 189 records are 64 rips, 105 chase reads, 7 securing passes and 13 drive probes. The bundle holds 40 of the 64 rips' logs, 1 of the 7 securing passes' and 15 of the 105 chase reads', in the one chase file. Not carried: the two `full acceptance` rips, of the whole disc and of tracks 1 and 2, H's two `overwrite answers` rips, I's `cancel me` and `after cancel`, J's permutation rip, K's seven derived-format rips, N's secure re-read, the two de-emphasis rips, the cold rips of tracks 3 and 5 and the hot rip of track 3, repeat rips 1 to 4, six of the seven chases and six of the seven securing passes. `MANIFEST.txt` lists 40 album folders. The app's log carries their output as it ran, not the signed files. Our round 45 lap 1 asks for every rip's log in the one bundle.

## What it does not establish

- **The damaged disc's Drive cap test, Y8's speed ends, the census and the unknown disc.** They did not run, point 1.
- **What moves the cap.** Point 2 shows a reload can move it on one disc in one boot, both ways; not what decides which.
- **That the link reset and the refused C2 read are one event.** Point 3's tie is the window, the track and the command type.
- **Why the bundle carries 40 album folders.** The missing logs are counted, not explained.

## Questions, gaps and next time

**Questioned:**
- **X7's missing `wait-for-rip`**, Platterpus's to fix in both script files before the next Full run. Until then the damaged-disc steps cannot run after it.
- **The cap on reload:** whether more reloads of one disc keep drawing 14x or 40x at random, and whether a rip at 40x reads track 3 and 5 differently. Round 45's Full run, with more tray cycles and a rip of tracks 3 and 5 after each.
- **The link:** three resets now, all on C2 reads in track 3. Whether a read without `--read-c2` over LBA 31396 to 31446 ever resets it; and the owner's cable, port and power-connector check (HW-24).

**Possibly missing:**
- **The 120 rip logs** point 10 lists.
- **`drive-speed-history.jsonl`**, in the bundle but not filed: `tools/ingest-bundle.py` files no `.jsonl` (`TEXT_SUFFIXES`). Its hash is in `SHA256SUMS`.

**To add next time:**
- **A `wait-for-rip` after every `rip`** a later step depends on, and a check before a run starts that refuses a `record-accuracy` or `cyanrip` step after a `rip` with none between (Platterpus's).
- **A position and a time on each refused C2 read** in the record, beside each failed and C2 read's time (ours, `.38`; round 45 lap 1 S17).
- **The drive-speed history filed** with each run, by filing `.jsonl` (ours, `tools/ingest-bundle.py`).

**More than we asked:**
- **31 `Cache probe:` lines**, from the cache probe step and the rips that ran `--cache-probe`: every one `128 to 255 sectors`, uncached 343.1 ms to 382.5 ms, cached 1.1 ms to 2.5 ms.
- **The securing pass's one repeat-limit case**, track 5: reads of `6902BCF0`, `E0036697`, `6902BCF0`, `E0036697` and `E0036697`, kept `E0036697` as the last read, so the log rightly names no last read not kept; `Other read:      6902BCF0, read 2 times, differs from the kept read in second 144 (02:24)`.
- **26 readings of the SATA link**, all 1.5 Gbps, `XFER_UDMA_5`, no speed-down, on one boot, `9d210ac1`.
