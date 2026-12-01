# Rig session 2026-11-30: `.36` through Platterpus 0.7.132 on the damaged disc

**What this is.** A Full acceptance run on the BDR-209D, run by the owner from 2026-11-30 23:16:46Z. It used the damaged disc of 2026-10-21 and 2026-11-29: disc 1 of a four-disc set, 18 tracks, DiscID `zxtbw2JgJ.kZBiyIcKOQvn2ZTUM-`, `AccurateRip ID: 00244e5e-01e6a7bd-000dac12`. It is the first run of `.36` and the first of Platterpus 0.7.132. It comes before round 44's opening lap, so it is outside any round's laps.

**Where it comes from.** One rig-harness bundle, uploaded by the owner on 2026-12-01: `platterpusbundle20261130t231646z.tar.gz`, sha256 `f1b53831292098d84d2b6d204b8d3f68f21bf329b9f807d7ef0e81f3970baee5`, 2,338,826 bytes.
- **Integrity.** All 32 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed** by `tools/ingest-bundle.py`:
  - the album folder's cyanrip log, CUE sheet, EAC-compatible log, addendum and securing-pass log;
  - both rips' `--diagnostics` records;
  - the session transcripts and report;
  - `MANIFEST.txt`, `DIAGNOSTICS.txt` and `SOURCES.txt`.
- **Not filed,** with their hashes in `SHA256SUMS`: 15 screenshots, Platterpus's `.platterpus.json` report, `COMPONENTS.json`, `SETTINGS.json` and `session/artifacts/03platterpus/config.toml`. The bundle carries no app log this time.

**Checks.**
- **Signatures.** The album's cyanrip log verifies with `-Y`. So does the securing-pass log, checked by hand with `.36`'s declared build, since the ingest reads only `.log` files.
- **Personal details.** `tools/redact.py` replaced nothing. The owner's name was not checked, for want of a local list.

**Read the build, not the date.**
- **The pair.** Both logs open `cyanrip 0.9.4-rc3+platterpus.36 (platterpus-fork-ged95bf2)`, with `-- released build` and `(declared at build time, not verified by cyanrip)` beneath `Handshake:`, and `Consumer: platterpus/0.7.132`.
- **Newest at the start.** The ingest reads `.36` (`release_seq` 51) and 0.7.132 (tagged 22:58:02Z) as the newest pair when the run began.
- **The verdict.** `pass 159, fail 1, blocked 518, unreachable 1, info 4`, `ok: False` (`session/run/report.json`). **The run did not pass.**
  - The failure is L718, `wait-for-rip 21600`: Platterpus's six-hour wait ran out while its securing pass was still reading, as on 2026-10-21 and 2026-11-29, and the 518 steps after it were blocked.
  - The unreachable step is `expect-offset-refusal`, as on every run on this drive.

## What it establishes

1. **The album pass read all 18 tracks, and its log ends signed.**
   - **The footer:** `Rip completed:  yes (18 of 18 tracks)`, `Ripping errors: 2160 (2160 paranoia skips)`, `Tracks ripped accurately: 10/18`, `Tracks matched on one frame only: 7/18`, `Read stalls:    227 reads exceeded 10s; longest 51s (track 18, LSN 253113)`.
   - **The record** (`cyanrip-diagnostics/14`, exit 0) puts the skips on track 17 (1) and track 18 (2,159: 1,000 positions listed and 1,159 counted in `error_positions_dropped`).
   - **The times:** from 23:18:01Z to 01:19:29Z.
2. **`.36`'s new lines, on a drive for the first time:**
   - **`Drive speed:    16.4x to 40.0x declared by drive (GET PERFORMANCE), not measured`**, in both logs (HW-12): the range form, from the drive's own answer.
   - **`Preemphasis:   none detected`** on all 18 tracks, and `preemphasis: none` in the record. On `.36` that bare form means the sub-code was read and reported none; a sub-code not read prints `(TOC; subcode not read)`. So the sub-code read `.36` makes on every track ran on all 18 here (HW-23). No track flagged pre-emphasis, so the `present` forms did not run.
   - **`Appended:    667 samples of silence (2 frames past the last audio sector, not read)`** on track 18.
   - **The `Handshake:` qualifier** reads as declared above.
   - **No `Pregap sample peak:` line:** track 1 starts at LSN 0 on this disc, so there is no span to measure, as `.36` intends. HW-21 still waits for a disc with one.
3. **The securing pass stopped mid-read and wrote its record.**
   - **What ran:** `-Z 2 -l 11,12,13,14,15,16,17,18`, from 01:19:30Z.
   - **Its log ends signed:**
     - `Secure re-reads: 7 tracks did not converge (tracks 11, 12, 13, 14, 15, 16, 17)`;
     - `Ripping errors: 4232 (4232 paranoia skips)`;
     - `Partial files:  1 track (18), read not completed; encoder failures: none`;
     - `Rip completed:  no (interrupted by SIGTERM, 7 of 18 tracks)`;
     - `Interrupted at: track 18, mid-read`;
     - `Ripping finished at 2026-12-01T00:18:03-05:00`.
   - **How to read `7 of 18`:** `Rip completed:` counts against the disc's 18 tracks by design (`src/cyanrip_log.c:1753`), while `Tracks ripped accurately: 1/8` counts the 8 asked. Both are true.
   - **Its record** (`cyanrip-diagnostics-20261201T011929Z-securingpass.json`) has `exit_code` 143, SIGTERM's, and `finished_at` 05:18:03Z.
   - **So** Platterpus 0.7.132 collected the log and record after cyanrip had written both, which is what our round 43 lap 5 S13 asked and their lap 6 S8 built (PP-16).
4. **Against the same disc on earlier builds:**

   | | `.26`, 2026-10-21 | `.35`, 2026-11-29 | `.36`, 2026-11-30 |
   |---|---|---|---|
   | Tracks ripped accurately | 10/18 | 11/18 | 10/18 |
   | Matched on one frame only | 8/18 | 7/18 | 7/18 |
   | Paranoia skips | 2,106 | 2,748 | 2,160 |
   | Reads over 10 s | 261, longest 77 s | 291, longest 57 s | 227, longest 51 s |

   The drive and disc are the same, and the builds differ. One run of each does not say which differences are the disc's and which the read's.

## What it does not establish

- **How long cyanrip took to stop.** The run's start plus its steps' times puts the run's end at 05:17:39Z at the earliest, and the record says cyanrip finished at 05:18:03Z. The bundle carries no app log, so the time the signal was sent is not in it (HW-22).
- **The `present` pre-emphasis forms and `Pregap sample peak:` on a drive.** This disc flags no pre-emphasis and has no span before track 1.

## Questions, gaps and next time

**Possibly missing:** the run's later sections, blocked by the six-hour wait, as on 2026-10-21 and 2026-11-29.

**To add next time:**
- **A wait sized for this disc,** or the securing pass left off for it, so the run's later sections run. Theirs (their R49).
- **The app log in the bundle,** so the stop can be timed.

**More than we asked:** the first drive run of `Drive speed:` and of the sub-code read on every track.
