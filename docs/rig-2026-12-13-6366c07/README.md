# Rig session 2026-12-13: `.38` through Platterpus 0.7.136, Full acceptance rerun, reference and damaged discs

**What this is.** Platterpus's whole *Full acceptance* run (`run_size: full`) of `.38` at `6366c07` through Platterpus 0.7.136 (`99b7dae1`), the rerun round 45 closes on by Platterpus's handoff of 2026-12-13. The owner ran it on the BDR-209D from 2026-12-13 15:13:23Z: the reference disc (DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`), then the damaged disc (`zxtbw2JgJ.kZBiyIcKOQvn2ZTUM-`), inserted at 23:12:59Z. Its report says `counts_as_evidence: True`. **It ended at its 10-hour wait for the damaged disc's secure re-read**, at 2026-12-14 09:19:36Z (point 4), so the census, the unknown disc and the console-close test did not run.

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-14: `platterpusFull20261213t151322z.tar.gz`, sha256 `823a6dfd1f560902d14b5b2ccaa8ed199d84f90f857d657bd3cbbc99020e1055`, 7,683,466 bytes.
- **Integrity.** All 392 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 355 files and its `SHA256SUMS`: 220 `--diagnostics` records, 40 cyanrip logs with their CUE sheets and EAC-compatible logs, the session's transcripts, `session/run/report.json`, six kernel-log files, the cache probes, the app's log and its drive-speed history.
- **Not filed,** 38, each with its hash in `SHA256SUMS`: 28 screenshots, 8 JSON files, `config.toml`, one `.gz`, and the rotated app log `session/zz-applog-rotations/03platterpus/log.txt.1` (8,362,754 bytes), the app log's earlier lines.

**Checks.**
- **Signatures.** All 40 signed files verify with `-Y`: 39 rip logs and `repeat rip 5`'s securing-pass log. The 40th rip log, the damaged disc's SIGTERM test, has no footer (point 3).
- **Personal details.** Checked against the owner's names list by the ingest: nothing replaced.

**Read the build, not the date.**
- **Two builds, as the test means.** 214 records are `cyanrip-diagnostics/16` from `.38`; 6 are `/15` from `.37`, the A/B sections' pin.
- **Newest at the start.** The ingest reads `.38` (ledger row 54) and 0.7.136 (tag of 2026-12-13T14:31:46Z) as the newest pair when the run began.
- **The verdict.** `pass 1020, fail 3, error 0, blocked 295, unreachable 1, info 136`, `ok: False`. **The run did not pass.**
- **The times.** From 15:13:23Z to the wait's end at 09:19:36Z the next day, about 18 h 6 min. Platterpus's plan for the secure re-read alone estimated *"about 35m for 58m of audio"*.

## What it establishes

1. **Three of Platterpus's fixes worked; three failures remain, none cyanrip's code alone.**
   - **The fixes.** X7's `press-eject-button` waited 193 s and the step after it found no rip, as their R347 means. Z4's `expect-drive-free 600` now waits for the cancelled rip (their R354). `expect-deemphasis-pair` (L1836) now passes, since their R343 places `.38`: track 1 `B0D122E7` at -20.7 LUFS forced, -19.9 LUFS disabled, -0.8 LU against a 0.3 LU floor.
   - **The failures.** `expect-log-well-formed` (L3010) and `expect-album-audit` (L3011) fail on the damaged disc's stop log, which has no footer (point 3). `wait-for-rip 36000` (L3093) failed at its ceiling (point 4).
   - **What the last one cost.** It blocked N3's after-steps, N4 and N5, the Disc census (Z7), the unknown disc (Z10) and closing the console mid-rip (Z9).
2. **One SATA link reset, again a refused C2 read in track 3, tied by second and sector (HW-24, HW-1).**
   - **The kernel.** `kernelfullrun.txt` logs `interface fatal error`, `ATA bus error` and `hard resetting link` at 20:19:39Z, on a READ CD of 16 sectors with C2 pointers at LBA `0xbffc` (49148). The link came back at 1.5 Gbps.
   - **The record.** Rip `thheatthree` (the heat step's track 3, `--read-c2`, no `-S`) refused one C2 read, at LSN 49148 at 20:19:39.487Z. It ended `Ripping errors: 0`.
   - **The run's C2 reads.** 28 tracks were read with `--read-c2`, 17 of them track 3 and 11 track 5: 188 reads flagged bytes, none was dropped, and this one was refused.
   - **All six resets on file** are C2 reads in track 3, between LBA 31246 and 49148: 2026-12-05's two, 2026-12-08's, the 2026-12-12 run's two and this one.
   - **Not a reset.** `SATA link up` at 23:12:59Z with no reset line before it is the second in which the app logged the damaged disc inserted, as on 2026-12-12.
3. **HW-22's stop on the damaged disc, Z4: cut short by Platterpus's rescue again.** The app log, in UTC:
   - **23:16:37.672Z.** The cancel's SIGTERM, 60 s into track 18. cyanrip's last line then is `progress - 8.59%, ... errors - 7`.
   - **23:16:43.056Z.** The 5 s rescue's SIGTERM to pid 796555, *"not a process our cancel's signal reached in the last 108s"*.
   - **23:16:43.152Z.** The host wrapper is reaped, 96 ms later. No footer and no record are written.
   - **Why.** On `.38` every stop handler is one-shot: `signal()` resets it as it runs in our `-D_XOPEN_SOURCE=700` build. So a second signal takes the default action and kills cyanrip (fixed for `.39` in `cbe9be3f` and `c7db2eff`, HW-22's row).
   - **Two of Platterpus's readings are wrong.** `expect-drive-free`'s *"the cancelled rip ended 134s after this step began"* is their own 128 s wait for a footer, not the reader's stop. `sigterm-world` (L2994) says *"no rescue"*, though the app log records the rescue's SIGTERM.
4. **HW-22 measured once, by the cap's cancel: about 1.3 s, mid-read on track 18.** N3's rip was stopped by the run's own cancel when its wait ran out.
   - **The stop.** The SIGTERM went at 09:19:36.248Z. The record says `finished_at` 09:19:37, `exit_code` 143 and `interrupted_by` SIGTERM. The wrapper was reaped at 09:19:37.596Z, and the rescue's `fuser` found nothing holding the drive. The log is signed: `Rip completed:  no (interrupted by SIGTERM, 17 of 18 tracks)`, `Interrupted at: track 18, mid-read`.
   - **How long a stop can take.** The same rip logged `Read stalls:    1145 reads exceeded 10s; longest 81s (track 18, LSN 252686)`. A stop waits for the read in flight, so on this disc it can take up to that.
5. **The damaged disc's secure re-read needs more than 10 hours (N3).** `-Z 2 -r 5` read all 18 tracks once by 00:02Z, then only track 18 until the ceiling.
   - **Track 18's passes** began at 00:02Z, 02:20Z, 04:09Z and 06:46Z, so a pass took 1.8 to 2.6 h, and five reads of it need 10 to 12 h by themselves.
   - **The log** gives `Tracks ripped accurately: 10/18` and `Ripping errors: 9679 (9679 paranoia skips)`.
   - **The ceiling is Platterpus's,** the same class of limit as the securing passes of 2026-11-29 and 11-30.
6. **The read-speed cap moved with the tray, and tracks 3 and 5 moved with it (HW-12, HW-25).**
   - **The cap.** Platterpus's probes read 40x from the first (`cold`, 17:42:32Z) until the first tray cycle (`aftertray1`, 21:13:13Z), and 14x after it on the reference disc. The damaged disc drew 40x (`damagedstart`). By record: 205 reference-disc records at 40x and 9 at 14x; the damaged disc's 5 at 40x.
   - **Tracks 3 and 5,** single-track rips only, each with one CRC32:

     | Run | Cap | Track 3 `59D352DD` | Track 5 `C96464AB` |
     |---|---|---|---|
     | this one | 40x | 0 of 16 | 6 of 11 |
     | this one | 14x | 2 of 3 | none read |
     | 2026-12-12 | 14x | 10 of 19 | 0 of 12 |

   - **The A/B, at 40x.** `compare-accuracy` (L2049) reads track 3 right in 0 of 4 under `.37` and 0 of 4 under `.38`; on 2026-12-12, at 14x, it was 4 of 4 each.
   - **`C96464AB` in 13 of track 5's 25 reads,** across all bundled logs. **Corrected 2026-12-24:** this point called it the first on file, and it is not: the runs of 2026-11-24, 11-25 and 11-26 read it too (`docs/rig-2026-11-25-1280aa4/`). Track 3 read `59D352DD` 4 times in 42.
   - **So the two tracks swap with the drive's state.** That the state causes it, rather than something that moves with it, is still not established.
7. **Track 9's pregap is decided at 40x and not at 14x (HW-31).**
   - **The counts.** Of the reference disc's logs, those at 40x give `95 frame pregap in track 9` in 31 and leave it undecided in 2; those at 14x leave it undecided in all 4.
   - **The raw P-W re-read** ran once, in `repeat rip 5`, with the same line as on 2026-12-10 and 12-12 (`207 reads; 207 failed the CRC`).
8. **`--lock-tray` held (HW-26).** All 7 filed logs that asked print `Tray lock:      held by cyanrip (--lock-tray)`, of 157 records that carry it. In X7 the app's `eject -r` was refused and the tray did not move. Nobody pressed the button, so that half is again *not measured*.
9. **Drive declarations (HW-28, HW-29, HW-5).**
   - **LOG SENSE** page `00h` returned `00000006000203060730` in all 210 `.38` records that ran to their exit, at open and at exit, and every temperature request is unanswered.
   - **The power state:** at open `active` 199, `idle` 13, `standby` 1; at exit `active` 210. It is null only for `/dev/sr99` and, at exit, the three SIGTERM stops.
   - **ATIP** is unanswered in all 213 `.38` records that opened a disc, the damaged disc's 5 among them.
10. **`-S` and the timed A/B (HW-9).** `-S 1`, `-S 4` (6 rips), `-S 24` (4), `-S 40` and `-S 48` print their speeds, none refused. `.38`/`.37` time 0.984 and 0.986 over tracks 1 to 3 (L1918), 108 to 112 s at 40x.
11. **Every rip that finished read cleanly.**
    - **Logs.** 38 of the 40 rip logs end `Ripping errors: 0` and `Read stalls:    none (no read exceeded 10s)`. The other two are N3's, with 9,679 paranoia skips (point 5), and the damaged disc's cut-off stop (point 3).
    - **Records.** Of the 220, 215 exit 0. The other five: three SIGTERM stops at 143 (`cancel me`, `dckilled` and N3 at its ceiling), `/dev/sr99` at 74 and `-t 99=title=forced` at 64. The damaged disc's Z4 rip left no record (point 3).
    - **Offset.** `-f` found `+667` (confidence 14); `expect-offset-refusal` is `unreachable` on this drive.
    - **Cache probe.** The first read `uncached read 244.1 ms, cached read 1.6 ms, 3 re-reads after a 256-sector run took 32.5 ms or more`, at 40x, beside `cd-paranoia -A`'s 137 sectors.
12. **The bundle keeps 40 of 81 rip folders (US-58).** The app log: *"the album-folder scan found 81 rip folder(s) and the cap of 40 kept the newest 40 — 41 were dropped"*. All 220 records are here. Bundling every rip's log is in Platterpus's 0.7.137 (their R355).

## Not run in this test

What point 1's ceiling left out:
- **The damaged disc after its secure re-read:** N4's rig check and N5's restore.
- **The Disc census:** HW-5's small-band disc and its ATIP.
- **The unknown disc.**
- **The console-close test.**

What 0.7.136 does not send: `--read-c2` on the damaged disc (K1, K2), `--stall-secs` (W), `--stop-disc-at-exit` (HW-27) and `--measure-accurate-stream` (HW-30). No record carries either of the last two. All four are in Platterpus's 0.7.137 (R355).

## Questions, gaps and next time

- **Questioned (Platterpus's to settle):**
  - **The rescue's second SIGTERM** (point 3). Their check assumes the container wrapper does not forward the cancel (`platterpus@ad73b2b8:src/platterpus/drive_control.py:594`), and twice now it has. `.39` takes a repeated SIGTERM as the same request, but `.38` cannot.
  - **`sigterm-world`'s *"no rescue"*,** where the log shows one.
  - **`expect-drive-free`'s 134 s,** which is the footer wait, not the stop.
  - **N3's 10-hour ceiling,** against 10 to 12 h for track 18 alone.
- **Possibly missing:**
  - **The rotated app log,** not filed.
  - **41 rip folders,** dropped by the bundle.
  - **The Z4 rip's record,** never written (point 3).
- **To add next time:**
  - **HW-22.** A Z4 stop with no rescue before the reader lets go, or on `.39`.
  - **N3.** A ceiling sized to `-Z 2 -r 5` on this disc, or `--reread-time-limit`.
  - **What this run did not reach:** the census, the unknown disc, and C2 reads on the damaged disc.
  - **HW-24.** Whether the owner reseated the cable's motherboard end before this run, said with the run.
- **More than we asked:**
  - **Speed.** Tracks 3 and 5, and track 9's pregap, change with the drive's speed state, in one session, on one disc (points 6 and 7).
  - **Stop timing.** N3's cap-out stop times a single SIGTERM mid-read on the damaged disc for the first time (point 4).
