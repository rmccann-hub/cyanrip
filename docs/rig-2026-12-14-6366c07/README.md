# Rig session 2026-12-14: `.38` through Platterpus 0.7.137, Full acceptance, reference, census, unknown and damaged discs

**What this is.** Platterpus's whole *Full acceptance* run (`run_size: full`) of `.38` at `6366c07`, the stable build round 45 approved (ledger row 55), through Platterpus 0.7.137 (tag of 2026-12-14T17:27:40Z, `4f051e26`). The owner ran it on the BDR-209D from 2026-12-14 22:53:52Z: the reference disc (DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`), a census of two more discs, the unknown disc, then the damaged disc (`zxtbw2JgJ.kZBiyIcKOQvn2ZTUM-`) overnight. Its report says `counts_as_evidence: True`. **It ended at its 16-hour wait for the damaged disc's secure re-read**, at 2026-12-16 02:19:10Z, while Platterpus's securing pass after cyanrip's own was still reading (point 4). So Z9, the console-close test, did not run.

**Where it comes from.** Two uploads by the owner on 2026-12-16:
- **The run's bundle,** `platterpusFull20261214t225352z.tar.gz`, sha256 `e4f493a09ca8d51eb60d561154a62eca9055249c61769e08c3941fc1766a881d`, 10,772,360 bytes. All 553 members its `MANIFEST.txt` hashes match the sender's hashes.
  - **Filed,** by `tools/ingest-bundle.py`, 489 files and its `SHA256SUMS`: 228 `--diagnostics` records, 80 cyanrip logs with their CUE sheets, 30 EAC-compatible logs, 12 securing-pass logs, the session's transcripts, `session/run/report.json`, 10 kernel-log files, the cache probes, the app's log and its drive-speed history.
  - **Not filed,** 65, each with its hash in `SHA256SUMS`: 31 screenshots, 32 JSON files (`COMPONENTS.json`, `SETTINGS.json` and 30 `.platterpus.json` reports), `config.toml`, and the rotated app log `session/zz-applog-rotations/03platterpus/log.txt.1` (8,367,628 bytes), the app log's lines up to 2026-12-15 01:12:48Z.
- **The damaged disc's report bundle,** `platterpusReportbundle20261216t021925z.tar.gz`, sha256 `ed5621e1cb50fe59a382ea6d57f32e3664d194eb77b666f5d4c76ad3808426bf`, 2,681,447 bytes; all 15 members match its `MANIFEST.txt`. **Not filed separately:** its N3 log, CUE sheet, both records, addendum and securing-pass log are byte for byte in the run's bundle; its `applog/log.txt` is a byte prefix of the run bundle's, 11 s shorter; its `applog/log.txt.1` is the run bundle's rotated log; and its `applog/log.txt.2` ends 2026-12-13 16:14:25Z, before this run began.

**Checks.**
- **Signatures.** All 92 signed files verify with `-Y`: 80 rip logs and 12 securing-pass logs, among them the five SIGTERM stops on the reference disc, the securing cancel on the unknown disc, Z4's on the damaged disc, and N3's securing pass, stopped at the ceiling.
- **Personal details.** Checked against the owner's names list by the ingest: nothing replaced.

**Read the build, not the date.**
- **One build.** All 228 records are `cyanrip-diagnostics/16` from `.38`. The `.37`/`.38` A/B sections are `unreachable` by design: the pin and the build under test are both `.38` now (`skip-if-same-build`, L2022).
- **Newest at the start.** The ingest reads `.38` (ledger row 55) and 0.7.137 as the newest pair when the run began.
- **The verdict.** `pass 1075, fail 2, error 0, skipped 176, blocked 37, unreachable 128, info 165`, `ok: False`. **The run did not pass.** The 176 skipped are the census's unused slots, 3 to 20 (point 7).
- **The times.** From 22:53:52Z to the ceiling's cancel at 02:19:10Z on 2026-12-16, about 27 h 25 min.

## What it establishes

1. **Every stop kept its footer, and HW-22 is measured three times on the damaged disc.**
   - **Platterpus's rescue changed in 0.7.137 (their R357).** It now signals only what still holds `/dev/sr0` after 120 s, and in this run it signalled nothing.
   - **Z4, the cancel 60 s into track 18:** SIGTERM at 10:18:25.813Z; the log ends `Rip completed:  no (interrupted by SIGTERM, 0 of 18 tracks)` and `Interrupted at: track 18, mid-read`, signed; the record's `finished_at` is 10:18:28Z, exit 143; the wrapper was reaped at 10:18:28.187Z. About 2.4 s.
   - **N3's securing pass, cancelled at the ceiling:** SIGTERM at 02:19:10.688Z, mid-read on track 18; signed, `finished_at` 02:19:23Z, exit 143; the app reported the rip finished at 02:19:24.877Z. About 12 s, inside a read on a track whose reads took up to 64 s.
   - **The other stops:** on the reference disc, `cancel me`, I1 (while the drive opens), I2 (after a track's read), I3 (during a `-Z 2` re-read of track 3), `dckilled` and the securing cancel on the unknown disc each end signed with exit 143.
   - **Round 45's rerun gave the third:** 1.35 s at N3's cancel (`docs/rig-2026-12-13-6366c07/`, point 4).
2. **Two of Platterpus's readings are wrong again.**
   - **The rescue's *"36s"* is another process.** For Z4 the app logs at 10:19:06.759Z that *"the reader holding /dev/sr0 let go of it on its own ... 36s into the rescue's wait"*. The reader had ended at 10:18:28Z. What held the drive from 10:18:31.146Z to 10:19:06Z was the script's own `aftersigterm` probe, `cyanrip -N -d /dev/sr0 -I --read-vendor-settings` (record `…20261215T101830Z`).
   - **`sigterm-world` still says *"no rescue"*** for Z4 (L3329), I2 (L1211) and I3 (L1225). For Z4 it read the app log at 10:18:29.455Z, and the rescue logged its first line at 10:18:30.688Z.
3. **HW-30 and HW-27 measured, for the first time.**
   - **Accurate stream** (`cyanrip -I --measure-accurate-stream`, L747): `Accurate stream measured: 4 of 4 re-reads lined up byte for byte with the first read (5 reads of 25 sectors, starting 0 to 4 sectors before LSN 212075, each after reading 1200 sectors from LSN 212100)`.
   - **The disc stop** (`cyanrip -I --stop-disc-at-exit`, L2413): `Disc stop:      sent at exit and accepted by the drive, without waiting for the disc to stop`; the record says `sent: true, accepted: true`.
   - **The next open, an hour later (HW-29):** the record `…20261215T073346Z` reads the power state `standby` at open.
4. **N3, the damaged disc's secure re-read, finished; Platterpus's securing pass after it did not.**
   - **cyanrip's pass,** `-Z 2 -r 5`, ran from 10:19:11Z to 22:40:28Z on 2026-12-15, 12 h 21 min: `Rip completed:  yes (18 of 18 tracks)`, `Tracks ripped accurately: 11/18`, `Secure re-reads: 7 tracks did not converge (tracks 12, 13, 14, 15, 16, 17, 18)`, `Ripping errors: 13966 (13966 paranoia skips)`, `Read stalls:    1443 reads exceeded 10s; longest 62s (track 18, LSN 257082)`. Signed.
   - **Platterpus's securing pass** of tracks 12 to 18, `--reread-time-limit 83842`, began at 22:40:29Z and was cancelled at the ceiling, on track 18. Its log: `Secure re-reads: 5 tracks did not converge (tracks 12, 13, 14, 15, 17)`, track 16 converged after 3 reads.
   - **Track 16 matches AccurateRip now.** Platterpus's addendum says the pass replaced its first read (`DFF0F2A3`) with `0B225E6A`, AccurateRip v1 confidence 12 and v2 confidence 29.
   - **The ceiling** (`wait-for-rip 57600 overnight`, L3428) counts from N3's start, so it held cyanrip's 12 h 21 min and 3 h 39 min of the securing pass.
5. **Two SATA link resets, both refused C2 reads in track 3, tied by second and sector (HW-24, HW-1).**
   - **08:07:36Z:** `interface fatal error`, `ATA bus error`, `hard resetting link` on a READ CD of 16 sectors with C2 pointers at LBA `0x7b08` (31496); rip `dsnospeed2` (`-l 3 --read-c2`, no `-S`) refused one C2 read at LSN 31496 at 08:07:37.290Z.
   - **08:26:03Z:** the same at LBA `0x7a40` (31296); rip `dsspeedtwentyfour2` (`-S 24`) refused one at LSN 31296 at 08:26:03.866Z.
   - **Both rips** read the sectors again without the flag and ended `Ripping errors: 0`.
   - **The run's C2 reads:** 32 tracks with `--read-c2`, 1,068 reads flagged bytes, 2 refused. On the damaged disc (our round 45 lap 1's K1 and K2), track 17 at `-P 0` and at `-r 3 -Z 2` refused none; the second's record kept its first flagged reads and dropped 472 past its cap.
   - **All eight resets on file** are C2 reads in track 3, between LBA 31246 and 49148. The app's own new per-rip check (their R254) logged *"no link error"* for its 13 rips; both resets came in the script's direct cyanrip rips.
6. **The census's disc 4 is a CD-R, and `Recordable:` says it is not (HW-5).**
   - **The unknown disc** (`PKt4tUZ9zkm_5aEh6ButPQLlNs0-`) is round 44's census disc 4, the small band's release our owner believed was a burned CD (`docs/rig-2026-12-04b-census/`).
   - **ATIP answers on it, the first ATIP on file:** 28 bytes, `disc_type: CD-R`, lead-in start 97:26:66, last lead-out start 79:59:71, in all 4 records from it.
   - **Every log of it prints** `Recordable:     no, CD-ROM (drive's current profile)`. The line reports the drive's current profile, `0008h`, and its label asserts more than the profile says. **A defect in our log line**, for `.39`.
   - **ATIP is unanswered** in the other 223 records that asked, on pressed discs.
7. **The census read two discs, and the alternating census shows the cap follows the load, not the disc (HW-12).**
   - **The census:** `bkyFFk2LvIJXMj3E1Is2rA8Rj9U-` at 14x and `rBin7wC6wjdr7ZsrLr.6j6rYAkA-` at 40x, two discs of the damaged disc's four-disc set; then the reference disc went back in and the census ended.
   - **Z14, alternating:** the reference disc at 14x, `rBin7wC6…` at 14x, then the reference disc at 40x.
   - **Tray cycles:** 40x after the first (`aftertray1`), 14x after the second and third.
   - **By record:** 211 at 14x, 16 at 40x; every one of the 73 reference-disc logs at 14x.
8. **At 14x, tracks 3, 5 and 9 read as before (HW-25, HW-31).**
   - **Track 3 alone:** `59D352DD` in 9 of 25 rips; track 5 alone: `C96464AB` in none of 17 (`E0036697` 11, `6902BCF0` 6).
   - **Track 9's pregap:** `94 or 95 frames (undecided)` in all 68 logs that print it; the raw P-W re-read ran 7 times, each `207 reads; 207 failed the CRC; ... left it undecided`.
9. **`-P 0` on track 18 read straight through (HW-8, W).** `dcdamagedstall`, `-P 0 -l 18 --stall-secs 2`: `Track 18 read with no error reported`, 17.03 s, `READ: 803`, `Read stalls:    none (no read exceeded 2s)`, AccurateRip frame 450 only (confidence 28), CRC32 `C90B07C2`. At paranoia max the same track took hours (point 4). The salvage path was not reached.
10. **The drive's first sense data on file, from the overread rips (US-14).**
    - **Past the lead-out:** `overreadleadout`'s record has two failed reads at LSN 268707 and 268708, sense `700005…21…`: sense key 5 (ILLEGAL REQUEST), ASC `21h`, ASCQ 0 (logical block address out of range).
    - **Before the lead-in:** `overreadleadin`'s, LSN −1 with the same sense, and LSN −2 with `sense_reason: libcdio returned none`.
    - **The damaged disc:** no failed read in any of its records; its errors are paranoia skips.
11. **Drive declarations (HW-28, HW-26, HW-9).**
    - **LOG SENSE** page `00h` returned `00000006000203060730` in all 227 records that asked; the temperature is unanswered in every one.
    - **The power state** at open: `active` 212, `idle` 13, `standby` 2.
    - **`--lock-tray` held** in all 31 filed logs that asked, of 149 records that carry it; at X7 nobody pressed the button (*"not measured"*), so that half is again not measured.
    - **`-S`:** `1x`, `4x` (6 rips), `24x` (4), `40x` and `48x` printed, none refused.
12. **Every rip that finished read cleanly.**
    - **Exits:** of the 228 records, 217 exit 0; 8 are SIGTERM stops at 143 (point 1), 2 exit 64 (the overwrite refusal `owrefusal`, and `-t 99=title=forced` under `-I`), and 1 exits 74 (`-d /dev/sr99`).
    - **Offset:** `-f` found `+667` (confidence 14).
    - **Cache probe:** the first read `uncached read 362.9 ms, cached read 1.2 ms, 3 re-reads after a 256-sector run took 58.8 ms or more`, at 14x, beside `cd-paranoia -A`'s 140 sectors.
    - **The bundle:** the app logged no folder cap this time (their R355). Of the 227 records of a rip, 80 have their log here, the 12 securing passes theirs, and the 105 chase re-reads theirs, one section each in the eight `<album>.platterpus-verified-read.txt` files, all 105 signed and each verifying with `-Y`. The rest are 27 `-I` runs, which write no log, and three of the overwrite test's, whose folder a later rip wrote over or whose refusal wrote none. **Corrected 2026-12-16:** this point first said the chase re-reads' logs were not in the bundle. Dumbass us read `*.log` and files opening with the banner only, so the sections went unread; Platterpus's round 46 lap 2 S12 said where they were, and `tools/read-run.py` now reads them (`SECTIONED LOGS`).
13. **The two failures are Platterpus's.**
    - **L3428:** the ceiling (point 4).
    - **L3191, the unknown disc's `expect-album-audit`:** *"medium verified nothing (which disc of a multi-disc release this is was not recorded — either an unknown-disc rip with no MusicBrainz release ...)"*. An unknown-disc rip has no medium to record, so this check cannot pass on the step it grades.

## Not run in this test

- **Z9, the console-close test,** and N4 and N5 after the damaged disc's re-read, blocked by the ceiling.
- **The `.37`/`.38` A/B and timing,** unreachable by design now that both are `.38`.

## Questions, gaps and next time

- **Questioned:**
  - **`Recordable:` on a CD-R** (point 6). Ours: the label says `no` where the disc's own ATIP says CD-R. `.39` should say what each source says, as `Pre-emphasis:` does, and round 46 gives the wording.
  - **The rescue's *"36s"*** (point 2). Platterpus's: it names the reader for whatever holds the drive, here their own probe. Had that probe held the drive for 120 s, the rescue would have signalled it.
  - **`sigterm-world`'s *"no rescue"*** (point 2). Platterpus's: it reads before the rescue writes.
  - **L3191** (point 13). Platterpus's: the audit wants a medium an unknown disc cannot have.
  - **The 16-hour ceiling** (point 4). Platterpus's: it measures cyanrip's pass and Platterpus's securing pass together, and the second's length is theirs to bound.
- **Possibly missing:**
  - **The rotated app logs,** not filed (point "Where it comes from").
  - **The securing pass's end:** tracks 12 to 15, 17 and 18 have no completed second read.
- **To add next time:**
  - **HW-8.** A disc whose reads the drive refuses; neither damaged track did.
  - **HW-26.** Someone at X7 to press the button.
  - **HW-24.** Whether the cable's motherboard end was reseated, said with the run.
- **More than we asked:**
  - **The cap.** The alternating census shows it moves with the load on the same disc (point 7).
  - **Sense data.** The first refused reads with sense, at both ends of the disc (point 10).
