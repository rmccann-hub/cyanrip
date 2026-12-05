# Rig session 2026-12-05: the Drive cap test, `.37` through Platterpus 0.7.133, on the reference disc

**What this is.** Platterpus's *Drive cap* test (`drivecap.txt`), run by the owner on the BDR-209D on 2026-12-05 from 15:36:38Z to 16:04:27Z, on the reference disc (DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`). It is one of the three runs round 44's G4 waits on (our lap 7 S12, their lap 8 S12). It carries our lap 1 S17's steps:
- probes with nothing running, five minutes apart;
- `cd-paranoia -A`;
- track 3, then track 5, ripped alone with `--read-c2`;
- a rip of track 5 stopped by the step's time limit 30 s in, with `--lock-tray`;
- three tray cycles with the disc in;
- the kernel's log;
- a whole-disc app rip stopped by closing the script console (PP-13).

**Where it comes from.**
- **The bundle,** uploaded by the owner on 2026-12-05: `platterpusbundle20261205t153638z.tar.gz`, sha256 `e10339c683cce6a1b3b0cdc98664217239d90d33bc9c2771e97337d27b19cdee`, 141,958 bytes.
  - **Integrity:** all 37 members its `MANIFEST.txt` hashes match.
  - **Filed:** 34 files, by `tools/ingest-bundle.py`.
  - **Not filed,** 4, with their hashes in `SHA256SUMS`: `COMPONENTS.json`, `SETTINGS.json`, the console-close rip's `.platterpus.json` report and `session/artifacts/03platterpus/config.toml`.
- **Under `owner-sent/`, two files the owner sent beside it.**
  - **The app log,** `log.txt`, 366 lines. The bundle's copy stops when packing began; this one has the five lines after it, among them *"SEND THIS ONE FILE"* naming this bundle.
  - **The drive-speed history,** filed as `drive-speed-history.jsonl.txt`, byte for byte. The filing tool files text by suffix.
  - They were filed through the same tool, with their own `owner-sent/SHA256SUMS`.
- **Personal details.** `tools/redact.py` replaced nothing in the bundle's files and 60 home-folder paths in `owner-sent/log.txt`. Checked against the owner's names list, no name.

**Checks.** All 4 cyanrip logs verify with `-Y`. Every one opens `cyanrip 0.9.4-rc3+platterpus.37 (platterpus-fork-ga815ed3)` with `released build`, and the ingest reads `.37` and 0.7.133 as the newest pair at the start.

**The verdict.** `ok: False`: pass 68, error 1, blocked 3, info 22. **None of the four is a defect.**
- **The error is section F's rip,** which the step's 30 s time limit stops by design: `cyanrip timed out after 30s`.
- **The three blocked steps are section J's,** which run only if the console is left open. The owner closed it, as the step asks, and the app says so: *"The run DID NOT COMPLETE — the console was closed. … The steps after the stop measured nothing."*

## What it establishes

1. **The drive's read-speed cap held 14x through every step (HW-12, HW-25).**
   - **The count:** Platterpus read the cap 23 times, 14.0x every time: *"the cap did not change within the run"*.
   - **The probes:** the history's ten probes give page 2Ah and GET PERFORMANCE at 2469 kB/s (14x) at the start, after five and ten idle minutes, after `cd-paranoia -A`, after tracks 3 and 5, after the stopped rip, and after each of the three tray cycles.
   - **So** nothing in the test moved it: not idle time, the cache probe, the hard tracks, a stopped rip, or reloading the disc three times.
   - **Against the census:** in the Disc census of 2026-12-04, this disc drew 40x when reloaded at 20:06Z (`docs/rig-2026-12-04b-census/`). Today it drew 14x at 15:36Z, with the same `boot_id` in the history, so no reboot fell between.
2. **C2 pointers read on a drive for the first time (HW-1).**
   - **The rips:** track 3 and track 5, each ripped alone with `--read-c2 --diagnostics`.
   - **Track 3** recorded 7 reads whose pointers flagged bytes: 42 flagged bytes in those reads' 175 sectors.
   - **Track 5** recorded 4 such reads: 12 flagged bytes in 100 sectors.
   - **Neither** dropped a read or had one refused (`c2_reads_dropped` 0, `c2_refused_reads` 0).
   - **The drive's CD Read feature** declares C2 flags (`drive_declared.cd_read_feature.c2_flags` true).
3. **Tracks 3 and 5 read at 14x as before (HW-25).**
   - **Track 3** read `B6B83096`, which AccurateRip matches on frame 450 only.
   - **Track 5** read `6902BCF0`, also on frame 450 only, one of its two 14x reads (`docs/rig-2026-12-04-a815ed3/`).
4. **The tray lock held in neither rip that asked (HW-26).**
   - **The lines:** both print `Tray lock:      not held: libcdio returned "driver operation not permitted", with no sense data`. One is section F's rip with `(lock-tray)`, the other the console-close app rip.
   - **The tray:** each of section G's three cycles opened and closed it, and the disc was back within 0.1 s.
5. **Section F's stop reached cyanrip as a SIGTERM, not a SIGKILL.**
   - **The app log:** the time limit killed the host side, and since the reader in the container is not in that process group, the app freed `/dev/sr0` with SIGTERM. *"the reader let go of /dev/sr0 0.8s after SIGTERM; no SIGKILL was needed, so its log was allowed to finish"* (`owner-sent/log.txt`, lines 170 and 178).
   - **The rip:** its log ends `Rip completed:  no (interrupted by SIGTERM, 0 of 14 tracks)` and verifies; its record has exit code 143.
6. **PP-13: the log was signed about 2 s after the console closed.**
   - **The close:** the app logged the close at 16:04:22.663Z and one SIGTERM at 16:04:22.664Z.
   - **The rip's end:** its record finished at 16:04:24Z, and the app saw the rip end at 16:04:25.032Z.
   - **The log:** it ends `Rip completed:  no (interrupted by SIGTERM, 0 of 14 tracks)`, signed, and verifies. The bound asked was 8 s.
7. **The kernel's log** holds no line about `ata2` or `/dev/sr0` since the run began (`session/run/kerneldrivecap.txt`). The history gives the SATA link at every probe as 1.5 Gbps, `XFER_UDMA_5`, with no step-down (HW-24).
8. **Track 9's pregap** is `94 or 95 frames (undecided)` in all 4 logs.
9. **The cache:** `cd-paranoia -A` reported `cache 140 sectors, defeated`. No `Cache probe:` line was printed, so the cache table gains no row.

## What it does not establish

- **What moves the cap.** It moved overnight without a reboot (point 1), and nothing this test did moved it. The suspend, reboot and power-off steps that follow this test, and `drivespeed.txt`, are the remaining candidates.
- **A SIGKILL's effect on the lock.** Section F's stop was a SIGTERM (point 5), and the lock was never held (point 4), so neither a SIGKILLed rip nor a held lock was tested.

## Questions, gaps and next time

**Questioned:**
- **`C2 errors:     not declared by drive (capabilities page, not measured)`** is printed by the same build whose rips read C2 pointers from this drive. The line names its source, the capabilities page, and that page does not declare C2, while the drive's CD Read feature does (point 2). What would settle it: read the line with that in mind, and if the wording leads a reader astray, propose it in a lap. Ours.
- **What moved the cap overnight**, between the census's 40x at 20:06Z on 2026-12-04 and this test's 14x at 15:36Z, on one boot. What would settle it: the owner says whether the PC slept or the disc was ejected overnight, and the restart steps follow.

**Possibly missing:** nothing the test promised. Section F's SIGKILL was a SIGTERM by the app's design (point 5).

**To add next time:** a stop that reaches the reader as a SIGKILL, if HW-26's fix in round 45 needs that case (Platterpus's to script).

**More than we asked:** the first C2 reads on this drive, with every flagged position, in the two track records.
