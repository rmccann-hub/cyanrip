# Rig session 2026-11-29: `.35` through Platterpus 0.7.130 on the damaged disc

**What this is.** A Full acceptance run on the BDR-209D, run by the owner from 2026-11-29 02:13:25Z, on the damaged disc of 2026-10-21 (`docs/rig-2026-10-21b-ca0f097/`): disc 1 of a four-disc set, 18 tracks, DiscID `zxtbw2JgJ.kZBiyIcKOQvn2ZTUM-`, `AccurateRip ID: 00244e5e-01e6a7bd-000dac12`. It is outside round 43's laps: round 43's run was the reference disc's (`docs/rig-2026-11-25-1280aa4/`, `docs/rig-2026-11-26-1280aa4/`).

**Where it comes from.** One rig-harness bundle, uploaded by the owner on 2026-11-30: `platterpusbundle20261129t021325z.tar.gz`, sha256 `7a7b9b1efbe7f873db6160ddc279a393b9015953a693a17a7f50f84e2a645fc0`, 2,023,169 bytes.
- **Integrity.** All 30 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed** by `tools/ingest-bundle.py`: the album folder's cyanrip log, CUE sheet, EAC-compatible log and securing-pass log; the first rip's `--diagnostics` record; the session transcripts, report and app log; and `MANIFEST.txt`, `DIAGNOSTICS.txt` and `SOURCES.txt`.
- **Not filed,** with their hashes in `SHA256SUMS`: 15 screenshots, Platterpus's `.platterpus.json` report, `COMPONENTS.json`, `SETTINGS.json` and `session/artifacts/03platterpus/config.toml`.

**Checks.**
- **Signatures.** The album's cyanrip log verifies with `-Y`. The securing-pass log does not (exit 3): it has no signed footer (point 3).
- **Personal details.** `tools/redact.py` replaced nothing, and the owner's name was not checked, for want of a local list.

**Read the build, not the date.**
- **The pair.** Both logs open `cyanrip 0.9.4-rc3+platterpus.35 (platterpus-fork-g1280aa4)`, with `Consumer: platterpus/0.7.130`. The ingest reads `.35` (`release_seq` 50) and 0.7.130 as the newest pair when the run began.
- **The verdict.** `pass 159, fail 1, blocked 511, unreachable 1, info 4`, `ok: False` (`session/run/report.json`). **The run did not pass.** The failure is L718, `wait-for-rip 21600`: Platterpus's six-hour wait ran out while its securing pass was still reading, as on 2026-10-21, and the 511 steps after it were blocked. The unreachable step is `expect-offset-refusal` (L625), as on every run on this drive.
- **MusicBrainz was unreachable:** `DIAGNOSTICS.txt` gives `[Errno 101] Network is unreachable` at 01:21:21Z. The script supplied the metadata.

## What it establishes

1. **The rip read all 18 tracks and its log ends signed.**
   - **The footer.** `Rip completed:  yes (18 of 18 tracks)`, `Ripping errors: 2748 (including 2748 paranoia skips)`, `Tracks ripped accurately: 11/18`, `Tracks matched on one frame only: 7/18` (the log, lines 1568 to 1583).
   - **Stalls.** `Read stalls:    291 reads exceeded 10s; longest 57s (track 18, LSN 252983)`.
   - **Duration.** It read from 02:14Z to 04:44:14Z.
   - **AccurateRip.** Tracks 12 to 18 each match AccurateRip's frame 450 only.
2. **Against the same disc on `.26`, 2026-10-21:**

   | | `.26`, 2026-10-21 | `.35`, 2026-11-29 |
   |---|---|---|
   | Tracks ripped accurately | 10/18 | 11/18 |
   | Matched on one frame only | 8/18 | 7/18 |
   | Paranoia skips | 2,106: tracks 13 (1), 15 (1), 17 (28), 18 (2,076) | 2,748: tracks 12 (2), 17 (124), 18 (2,622) |
   | Reads over 10 s | 261, longest 77 s | 291, longest 57 s |

   The drive is the same and the builds differ. Which skips are the disc's and which the read's, one run of each does not say.
3. **The securing pass stopped mid-read, and Platterpus copied its log first.**
   - **What ran.** Platterpus's securing pass, `-Z 2 -l 12,13,14,15,16,17,18`. Each of tracks 12 to 17 ended `Done; (repeat limit of 5 reads reached; at most 1 read agreed)`, its four checksums before the last read all distinct.
   - **Where its log ends.** Mid-read on track 18: `Repeating ripping (0 out of 2 matches for current checksum BC193A4C)`, with no footer.
   - **The app log**, whose times carry their offset (−5):
     - `03:14:46` local: `signalling the ripper to stop (SIGTERM, user cancel)`.
     - `03:14:52`: a device-scoped SIGTERM to pid 45156, which held `/dev/sr0`.
     - `03:14:52`: `… has no completion footer yet — waiting up to 128s for the ripper to finish writing it`.
     - `03:17:00`: the log `still carried no completion footer 128.0s after the ripper's host-side wrapper exited, so whether the ripper finished writing it is NOT DETERMINED`, and `the securing pass's -j record is missing: … it was not there when the temporary folder was cleared`.
   - ~~`03:18:21`: `child terminated`.~~ ~~**So** the log and record were collected about 80 s before the process exited, and the record, written at exit, was never collected.~~ **Corrected 2026-11-30**, after filing at `77ec2f8`, on Platterpus's round 43 lap 6 S7: the `03:18:21` line is `platterpus.sleep_inhibit: sleep inhibitor: lock released (child terminated)` (`session/artifacts/02platterpus/log.txt:9614`), their sleep lock's child, not cyanrip. Dumbass filing read a line's last two words and not its logger.
   - **So** the log and record were collected at 03:17:00, after cyanrip's host-side wrapper exited and with the log still unfinished. No line says when cyanrip itself exited, so whether it wrote its footer or its record later is not known.
4. **The `-j` record's positions are as our round 43 lap 3 S11 says, on a drive.** The first rip's record (`cyanrip-diagnostics/14`):
   - **Track 18:** `SKIP` 2,622 in `paranoia_all_reads`, 1,000 `error_positions` on 337 distinct sectors, and `error_positions_dropped` 1,622. So 1,000 + 1,622 = 2,622.
   - **Track 17:** 124 skips, 124 positions on 63 distinct sectors: one entry per report.
   - **Track 12:** 2 and 2.

## What it does not establish

- **When cyanrip stopped, and why it took that long** (corrected 2026-11-30, as point 3). It had not finished its log 128 s after its wrapper exited. Whether that was a read it could not leave on this disc, or the two signals, needs the process's own log, which was not kept.
- **Whether the disc has changed** since 2026-10-21.

## Questions, gaps and next time

**Questioned:**
- **Platterpus collecting a ripper's log and clearing its record's folder before the ripper exits** (point 3). Theirs: wait for the process before collecting, as the record and footer are written at exit.
- **How long cyanrip takes to stop on SIGTERM mid-read on a damaged disc.** Ours to measure; it needs a drive and this disc.

**Possibly missing:**
- **The securing pass's `-j` record and its log's footer.** Both were written after collection, if at all.
- **The run's later sections,** blocked by the six-hour wait, as on 2026-10-21.

**To add next time:**
- **A wait sized for this disc,** or the securing pass left off for it, so the run's later sections run. Theirs.

**More than we asked:**
- **The first `-j` record of a damaged disc on a drive,** with 1,126 positions over three tracks.
