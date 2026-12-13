# Rig session 2026-12-12: `.38` through Platterpus 0.7.135, Full acceptance, reference and damaged discs

**What this is.** Platterpus's whole *Full acceptance* run (`run_size: full`) of `.38` at `6366c07` through Platterpus 0.7.135 (`e2d048a`), run by the owner on the BDR-209D from 2026-12-12 19:23:37Z: the reference disc (14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`), then the damaged disc (18 tracks, DiscID `zxtbw2JgJ.kZBiyIcKOQvn2ZTUM-`) from 07:17:57Z. This is the run round 45 was to close on. Its report says `counts_as_evidence: True`. **It ended early**, at 07:20:47Z, on Platterpus's script (point 1), so the damaged disc's secure re-read, the Disc census and the unknown disc did not run.

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-13: `platterpusFull20261212t192337z.tar.gz`, sha256 `fe0de7bff8be65825d85e9aa36bce1aac9b1e719db6afcf18c8c7a047f629b34`, 6,556,670 bytes.
- **Integrity.** All 385 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 349 files and its `SHA256SUMS`: 217 `--diagnostics` records; 87 album files (40 cyanrip logs and their 40 CUE sheets, 5 EAC-compatible logs, 1 securing-pass log and 1 `platterpus-verified-read.txt`); and the session files: the transcripts, `session/run/report.json`, five kernel-log files, the cache probes, the app's log and its drive-speed history.
- **Not filed,** 37, each with its hash in `SHA256SUMS`: 29 screenshots, 7 JSON files (`COMPONENTS.json`, `SETTINGS.json` and five `.platterpus.json` reports), `config.toml` and one `.gz`.

**Checks.**
- **Signatures.** All 40 signed logs verify with `-Y`: 39 rip logs and 1 securing-pass log. The 40th rip log, the damaged disc's SIGTERM test, has no footer (point 3).
- **Personal details.** Checked against the owner's names list by the ingest: nothing replaced.

**Read the build, not the date.**
- **Two builds, as the test means.** 211 records are `cyanrip-diagnostics/16` from `0.9.4-rc3+platterpus.38`; 6 are `/15` from `.37`, the approved pin, which the A/B sections install and then put `.38` back.
- **Newest at the start.** The ingest reads `.38` (ledger row 54) and 0.7.135 (tag of 2026-12-10T01:10:02Z) as the newest pair when the run began.
- **The verdict.** `pass 984, fail 2, error 0, blocked 335, unreachable 1, info 132`, `ok: False` (`session/run/report.json`). **The run did not pass.**
- **The times.** From 19:23:37Z to the abort at 07:20:47Z (the app log's `ui script run ended`); the report's step times sum to 07:18:15Z. Platterpus's own estimate was *about 5h 55m to 8h 55m, plus the time you take to change discs*.

## What it establishes

1. **Both failures are Platterpus's script, and the second ended the run.**
   - **X7, as on 2026-12-10.** `press-eject-button 120` (L2664) waited 192.5 s for its rip to end; then `wait-for-rip 3600` (L2669) found no rip and failed. Platterpus's R347 mends it in their 0.7.136 (`docs/rig-2026-12-10-6366c07/`, point 1).
   - **Z4: a wait that can never pass where it stands.** Z4 starts an app rip of the damaged disc's track 18, waits 60 s, and cancels it. The very next step is `expect-drive-free 600` (`platterpus@e2d048ad:src/platterpus/rig_scripts/fullacceptance.txt:2985-2987`). That verb fails at once while any rip worker exists: *"a rip is reading the disc now; this step asks after a rip has ended, so put it after the cancel's own wait"* (`platterpus@e2d048ad:src/platterpus/uiscript/drive_free_verbs.py:94-100`). It failed 0.25 s after the cancel, at 07:20:47.320Z, without waiting.
   - **What the abort cost.** The section's `abort-if-failed` (L2996) then ended the run, as written for *"the reader still holds the drive after ten minutes"*, which is not what happened. The 335 blocked steps are Z5 and Z6 (the damaged disc's log and cap after the stop), N2 to N5 (the damaged disc's secure re-read, every track read at least twice), Z7 (the Disc census), Z10 (an unknown disc) and Z9 (closing the console mid-rip).
2. **Two SATA link resets, each a refused C2 read, now tied by time and sector (HW-24, HW-1).** `session/run/kernelfullrun.txt` (`journalctl -k` since the run's start, exit 0) logs two:
   - **04:46:13Z.** `interface fatal error`, `ATA bus error` and `hard resetting link` on a READ CD of 16 sectors with C2 pointers at LBA `0x7a0e` (31246), byte 9 = `12h`, 42,336 bytes. The link came back at 1.5 Gbps, UDMA/100.
   - **04:52:17Z.** The same lines at LBA `0x7a40` (31296); link back at 04:52:18Z.
   - **The records match them.** `.38`'s record now times each refused C2 read. Rip `dsspeedfour3` (`-S 4 -l 3 --read-c2`, record `…20261213T044548Z`) refused one read at LSN 31246 at 04:46:13.552Z. Rip `dsspeedtwentyfour1` (`-S 24`, record `…045152Z`) refused one at LSN 31296 at 04:52:18.048Z. Each sector and second matches its reset.
   - **How the rips ended.** Each read the refused sectors again without the flag and ended `Ripping errors: 0`. Neither track 3 matched AccurateRip: `3D8FCF0C` and `E5BEB068`.
   - **The run's other C2 reads.** 28 tracks were read with `--read-c2`, 17 of them track 3 and 11 track 5: 94 reads flagged bytes, none was dropped, and these 2 were refused.
   - **All five resets on file now share one pattern.** 2026-12-05's two at LBA 31421, 2026-12-08's at 31396 and these two: each is a C2 read in track 3, between LBA 31246 and 31421. The drive end of the cable was reseated on 2026-12-09, and the 2026-12-10 run had none in its 28 C2 tracks.
   - **One more kernel line.** `kernelemptytray.txt` adds `SATA link up 1.5 Gbps` and `configured for UDMA/100` at 07:16:53Z, with no reset line before them, in the second the app logged the damaged disc inserted (07:16:53.802Z).
3. **HW-22's stop on the damaged disc: still not measured, and now we know why.** The app log (`session/artifacts/02platterpus/log.txt`, times EST, here in UTC) gives the sequence:
   - **07:19:46.812Z.** The app's rip of track 18 starts. Its last output, at 07:20:47.078Z, is `Ripping and encoding track 18, progress - 4.30%, rest of rip read once - 12m, errors - 9`.
   - **07:20:47.072Z.** The app sends the cancel's SIGTERM, and notes that it will not send a second: *"A second signal makes cyanrip _exit(1) without writing its log's completion footer"*.
   - **07:20:52.256Z.** Platterpus's 5 s rescue sends SIGTERM to pid 368506, which still held `/dev/sr0`. It calls that pid *"not a process our cancel's signal reached in the last 108s"*.
   - **07:20:52.33Z.** The host-side wrapper is reaped, 74 ms after the rescue's signal. No footer is ever written (still none at 07:23:00Z), and no `--diagnostics` record is in the bundle.
   - **What that matches.** An immediate exit with no footer and no record is what cyanrip does on a second signal (`Quitting at once; the log is not finished.`, `src/cyanrip_main.c:3694-3698`). A first signal ends the current read, then writes both. So the cancel's SIGTERM most likely reached cyanrip through podman, and the rescue's was its second. On the reference disc, Platterpus's own `sigterm-world` (L1056) reads the same forwarding: *"FORWARDED, probably"*. There, the rip let go within 5 s, and its record exits 143.
   - **What is still open.** How long one SIGTERM takes mid-read on the damaged area. cyanrip was still in its read 5 s after the cancel, and the rescue cut it short. cyanrip's own stdout after a cancel is not in the app log on either disc, so the forwarding is inferred, not seen.
   - **Logs.** The log the bundle carries stops at `Tracks:` (85 lines), after `Tray lock:      held by cyanrip (--lock-tray)`.
4. **`--lock-tray` held (HW-26).** All 6 filed logs that asked print `Tray lock:      held by cyanrip (--lock-tray)`: 5 on the reference disc and the damaged disc's cut-off one. 155 records carry `--lock-tray`. In X7 the app's `/usr/bin/eject -r /dev/sr0` exited 1, *"eject: unable to eject"*, and the tray did not move. Nobody pressed the drive's button, so that half is again *not measured*.
5. **The raw P-W re-read, as on 2026-12-10 (HW-31).** `repeat rip 5`'s track 9 prints `Pregap re-read: raw P-W of LSN 145567: 207 reads; 207 failed the CRC; 0 frames were another sector's; left it undecided`, the same counts. Track 9's pregap is `94 or 95 frames (undecided)` in 39 of the 40 logs with a `Gaps:` list and 95 frames in 1.
6. **No temperature page, on either disc (HW-28).** LOG SENSE page `00h` returned `00000006000203060730`, at open and at exit, in all 208 `.38` records that ran to their exit: pages `00h`, `02h`, `03h`, `06h`, `07h` and `30h`, no `0Dh`. In the 2 a signal stopped it answered at open only, and the record that asked for `/dev/sr99` has none. Every temperature request is unanswered.
7. **The power state, and no ATIP on either disc (HW-29, HW-5).**
   - **At open:** `active` 196 times, `idle` 13, `standby` once, null once (`/dev/sr99`).
   - **At exit:** `active` 208 times, null 3 (`/dev/sr99` and the 2 SIGTERM tests).
   - **ATIP:** `"answered": false` in all 210 `.38` records that opened a drive, the damaged disc's 3 among them.
8. **The read-speed cap held 14x on the reference disc all run, and the damaged disc drew 40x (HW-12).** All 213 reference-disc records declare 5.7x to 14.0x. So do 24 of the run's probes, three tray cycles among them (`aftertray1` to `aftertray3`), where 2026-12-08's and 2026-12-10's runs read 40x after one or two. The damaged disc, loaded at 07:16:53Z, drew 40x (16.4x to 40.0x) in its 3 records and both of its probes, `damagedstart` and `afterpzero`.
9. **`-S` set every speed asked (HW-9).** `-S 1`, `-S 4` (6 rips), `-S 24` (4), `-S 40` and `-S 48` print `1x`, `4x`, `24x`, `40x` and `48x`, none refused. A `-S` the drive refuses is still not reached.
10. **Tracks 3 and 5, and `.38` against `.37` (HW-25).**
    - **Track 3.** In the 40 bundled logs it read `59D352DD`, which AccurateRip v1 and v2 match, 11 times in 40, with 10 other CRCs.
    - **Track 5.** Never `C96464AB`: `E0036697` 12 times and `6902BCF0` 11.
    - **The A/B blocks.** `compare-accuracy` (L2049) reads track 3 right in 4 of 4 rips under `.37` and 4 of 4 under `.38`. The timed A/B gives `.38`/`.37` = 0.995 and 0.995 (L1918).
    - **Nothing here separates `.38` from `.37`.**
11. **The damaged disc, as far as the run got.**
    - `-I` twice: `Retry limit: 10`, AccurateRip found.
    - Track 17 alone at `-P 0` (`dcdamagedpzero`, 30.1 s, exit 0): `Ripping errors: 0`, AccurateRip on frame 450 only (29 of 29), CRC32 `53705B56`.
    - Its two logs, `dcdamagedpzero` and point 3's, list the same 15 pregaps.
12. **Every rip that finished read cleanly.**
    - **Logs.** 39 of the 40 rip logs end `Ripping errors: 0` and `Read stalls:    none (no read exceeded 10s)`; the 40th is point 3's.
    - **Records.** Of the 217, 213 exit 0. The other four are the run's own: two SIGTERM tests at 143 (`cancel me` and `dckilled`), `-d /dev/sr99` at 74 and `-t 99=title=forced` at 64.
    - **Offset.** `-f` found `+667` (confidence 14); `expect-offset-refusal` (L673) is `unreachable` on this drive.
    - **De-emphasis.** `expect-deemphasis-pair` (L1836) is `blocked` again by 0.7.135's flag that does not place `.38`.
13. **The bundle keeps 40 of 80 rip folders (US-58).** The app log's packing step at 07:23:04Z: *"the album-folder scan found 80 rip folder(s) and the cap of 40 kept the newest 40 — 40 were dropped and are NOT in the bundle"*. All 217 records are here. Every rip's log in the bundle is in Platterpus's 0.7.136 (their round 45 lap 10 S7).

## Not run in this test

The abort (point 1) left out:
- **The damaged disc beyond its first two rips:** its secure re-read (N2 to N5) and its log and cap after the stop (Z5, Z6). Covers HW-3, HW-8, and HW-1's C2 reads on it, which 0.7.135 does not send anyway (K1 and K2 are in 0.7.136).
- **The Disc census:** HW-5's small-band disc and its ATIP.
- **The unknown disc.**
- **The console-close test.**

`--stop-disc-at-exit` (HW-27) and `--measure-accurate-stream` (HW-30) are sent from 0.7.136.

## Questions, gaps and next time

- **Questioned:**
  - **Platterpus's rescue at +5 s (point 3).** It reads a pid holding the drive as one the cancel's signal did not reach. Their own reference-disc reading says podman forwards that signal, and the rescue's SIGTERM is then a second signal, which their own comment says loses the footer. Platterpus's to settle (`main_window_rip`'s rescue).
  - **`E5BEB068`.** It is a track 3 CRC not seen before, from the `-S 24` rip with a refused C2 read (point 2).
- **Possibly missing:**
  - **cyanrip's output after a cancel.** It is in the app log on neither disc, so `Stopping after this read` is never seen. Platterpus's to keep.
  - **The damaged-disc SIGTERM rip's record.** It is absent because of the exit point 3 describes.
- **To add next time:**
  - **HW-22.** One SIGTERM mid-read on the damaged disc's track 18, with no rescue before 600 s, and `expect-drive-free` after the cancel's own wait.
  - **Everything point 1 left out**, run again.
  - **HW-24.** A run of track 3 with `--read-c2` at LBA 31200 to 31450 alone, before and after the motherboard end of the cable is reseated.
- **More than we asked:** `.38`'s record times a refused C2 read closely enough to name the kernel's link reset it caused, to the second and the sector (point 2). That is the first such tie on file.
