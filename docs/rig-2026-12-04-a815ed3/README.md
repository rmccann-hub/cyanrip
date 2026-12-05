# Rig session 2026-12-04: `.37` beside `.35`, through Platterpus 0.7.133, on the reference disc

**What this is.** Round 44's Full acceptance run (our lap 1 S37 G4), run by the owner on the BDR-209D from 2026-12-04 00:19:18Z, on the reference disc: 14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`. It is the first rig run of `.37` at `a815ed3`, the pin round 44 closes on. The A/B sections ran `.35` at `1280aa4`, Platterpus's approved pin, beside it. It ran through Platterpus 0.7.133, released 2026-12-03 to read `.37`. **It is the Full run only:** the Drive cap tests (`drivecap.txt`, `drivecapdamaged.txt`), `drivespeed.txt` and the Disc census that G4 also names are not in this bundle.

**Where it comes from.** One rig-harness bundle, uploaded by the owner on 2026-12-04: `platterpusbundle20261204t001918z.tar.gz`, sha256 `5cd17aa3735042afd674040e4de999287df68d636a59373a97f04012c75c1b63`, 7,696,633 bytes, 338 members.
- **Corrected 2026-12-05:** this line named the bundle `platterpus-bundle-20261204T001918Z.tar.gz`. It was uploaded as `platterpusbundle20261204t001918z.tar.gz`, with the sha256 above, the name Platterpus 0.7.133 gives every bundle (`platterpus@ca2576751976e3c6e1a77ccfa12d6c14c5341fc0:src/platterpus/evidence_bundle.py:197`). The evidence branch keeps the README as filed.
- **Integrity.** All 337 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 279 files:
  - each rip's cyanrip log, CUE sheet, EAC-compatible log and addendum;
  - the 7 securing-pass logs, and Platterpus's six `platterpus-verified-read.txt` chase files;
  - all 144 `--diagnostics` records;
  - the session transcripts, `session/run/report.json`, the kernel-log step's `kernelfullrun.txt`, the cache probe's two files, the app's log and the run's other text files;
  - `MANIFEST.txt`, `DIAGNOSTICS.txt` and `SOURCES.txt`.
- **Not filed,** 59, with their hashes in `SHA256SUMS`: 29 screenshots, 27 `.platterpus.json` reports, `COMPONENTS.json`, `SETTINGS.json` and `session/artifacts/03platterpus/config.toml`.

**Checks.**
- **Signatures.**
  - **The rip logs:** all 36 verify with `-Y`: 29 `.log` files and 7 securing-pass logs.
  - **The chase logs:** each of the six chase files joins whole cyanrip logs, one per attempt, so `-Y` cannot verify a file as a whole. Split at each banner and `Log FUN512:` line, they hold 104 logs: 90 attempts at track 5 and 14 at track 3. All 104 verify. A copy of the first with `Ripping errors: 0` changed to `1` fails, exit 2, so the check can fire.
- **Personal details.** `tools/redact.py` replaced nothing, checked against the owner's names list. No file holds a home-folder path.

**Read the build, not the date.**
- **The builds.**
  - **134 logs on `.37`:** 23 rip logs, 7 securing passes and all 104 chase logs open `cyanrip 0.9.4-rc3+platterpus.37 (platterpus-fork-ga815ed3)`.
  - **6 logs on `.35`:** accuracy A1 to A4 and timing A1 and A2 open `cyanrip 0.9.4-rc3+platterpus.35 (platterpus-fork-g1280aa4)`.
  - **Every rip log** says `released build` beneath `Handshake:`, with `(declared at build time, not verified by cyanrip)` under it, and `Consumer: platterpus/0.7.133`. `.37`'s reads `round 44 lap 3 OPEN, verdict OPEN`, the last lap compiled into it; `.35`'s, `round 41 lap 5 OPEN, verdict GO`.
- **Newest at the start.** The ingest reads 0.7.133, tagged 2026-12-03 15:08:33Z, as the newest app. It names no single pair, because the run used two cyanrip builds by design.
- **The verdict.** `pass 672, fail 0, error 0, unreachable 1, info 27`, `ok: True` (`session/run/report.json`). **The run passed.**
  - **The unreachable step** is `expect-offset-refusal`, as on every run on this drive: the drive is in AccurateRip's list.
- **The times.** From 00:19:18Z to 07:59:38Z, when the closing drive probe's record finished. Platterpus's own estimate was *about 4h 5m, up to 16h 25m*.

## What it establishes

1. **Every rip read cleanly, and Platterpus's checks passed on every one.**
   - **All 36 rip logs** end `Ripping errors: 0` and `Read stalls:    none (no read exceeded 10s)`, and every one ends with a signed footer.
   - **All 10 `expect-album-audit` steps reached ok.**
   - **`cancel me`** ends `Rip completed:  no (interrupted by SIGTERM, 1 of 14 tracks)`, signed. Platterpus's `sigterm-world` step reads it as `FORWARDED, probably`.
   - **Both `expect-ctdb whole` steps passed** (script lines L812 and L1420). On 2026-12-01 both failed. 0.7.133's step grades the kept files after the app's CTDB repair, *"match, confidence 1438 of 1540"*, and reports the read before the repair beside it, which is the 2026-12-01 finding again: *"track 5 agrees only with a minority (2 of 1,540 submissions); track 5 differs in 3 samples @02:24:59 from the 1,438-submission entry"*. The reads did not change; the step's grading did.
2. **`--lock-tray` held the tray in no rip: 132 of 132 refused (HW-26).** 28 of the 30 `.37` rip logs and securing passes ran with `--lock-tray`, and so did all 104 chase logs. Every one of the 132 prints `Tray lock:      not held: libcdio returned "driver operation not permitted", with no sense data`. The 8 rips without the flag, the 6 on `.35` and the two de-emphasis rips on `.37`, print no `Tray lock:` line, as `.37` intends. The rips went on, as `.37` intends for a refused lock, and the line says what happened. **What `.37` was built for, holding the tray during a rip, was not achieved on this rig.**
   - **What fits, read from the sources and not shown on the rig.** libcdio sends a command to a Linux drive through the `CDROM_SEND_PACKET` ioctl and returns `DRIVER_OP_NOT_PERMITTED` when it fails with `EPERM` (libcdio 2.2.0, `lib/driver/gnu_linux.c:1287` and `:1309-1310`). Unless asked for an `MMC_RDWR` access mode, it opens the drive read-only (`:136`, `:1789-1795`). cyanrip asks for none (`src/cyanrip_main.c:513`, `cdio_open(dev_path, DRIVER_UNKNOWN)`). Linux lets a process without `CAP_SYS_RAWIO` send PREVENT ALLOW MEDIUM REMOVAL only on a device opened for writing, and refuses it with `EPERM` otherwise (v6.12, `drivers/scsi/scsi_ioctl.c:251-345`, the command at `:335`, `return open_for_write` at `:341`, `-EPERM` at `:357`, reached from `CDROM_SEND_PACKET` at `:820`). No sense data fits a command the kernel refused before it reached the drive.
   - **Not established:** that the rig runs those versions, or that this check, and not another, refused the command. The rig's `cd-paranoia` reports `libcdio 2.3.0` (`session/run/cacheprobe1515.txt`, line 1), whose source we did not read; the kernel's version is not in the bundle. The read path is not affected: READ CD is in the kernel's read-only list (`:289`), and `-S` goes through `CDROM_SELECT_SPEED` (libcdio 2.2.0 `lib/driver/gnu_linux.c:1427`), not this filter.
3. **The drive held one speed state the whole run: 14x (HW-12, HW-25).** Platterpus read the cap 146 times, at 14.0x every time (`compare-drive-speed`). At the start and at the end, page 2Ah gave a maximum and current read speed of 14.0x, GET PERFORMANCE 5.7x to 14.0x, and Pioneer's settings the same 256 bytes. `Drive speed:    5.7x to 14.0x declared by drive (GET PERFORMANCE), not measured` is in all 23 `.37` rip logs.
4. **Track 5: no read matched AccurateRip, and `C96464AB` never appeared (HW-25).**
   - **The reads:** 136 reads across the 36 rip logs and 104 chase logs give two CRCs: `E0036697` 98 times and `6902BCF0` 38 times. Counted by `tools/cross-rip.py`, over the chase files as filed and again over the 104 split logs, with the same counts.
   - **The loops:** all 8 `--reread-until-accuraterip` loops on track 5 ended at the repeat limit, with agreement overruled by AccurateRip: 6 on `E0036697`, 2 on `6902BCF0`.
   - **Against earlier runs at 14x,** track 5 read `C96464AB` in 0 to 2 of every 100 reads; here 0 of 136.
5. **Track 3: AccurateRip matched `59D352DD` in 15 of 56 reads (27%) (HW-25).**
   - **The reads:** 9 CRCs. `59D352DD`, matched by AccurateRip v1 at confidence 128 and v2 at 200, came 15 times; `3D8FCF0C`, matching frame 450 only, 26 times.
   - **The loops:** of 4 loops on track 3, 2 kept `59D352DD`, each read twice (the whole-disc rip's and the secure re-read's securing passes), and 2 ended overruled on `3D8FCF0C`.
   - **Against earlier runs at 14x:** 28% to 53%, so this run is just below that range. At 40x it was 2% and 0%.
6. **`.37` beside `.35`, in Platterpus's A/B sections:**
   - **Timing,** over tracks 1 to 3: `.37` took 1.000 and 0.999 of `.35`'s time, which Platterpus reads as agreeing within its tolerance of 0.05.
   - **Accuracy,** on track 3: AccurateRip verified neither build in 4 rips each, and all 8 match on frame 450 only. `3D8FCF0C` came under both builds.
7. **Track 9's pregap: undecided or 95, never 94.** `94 or 95 frames (undecided)` in 133 of the 140 logs; `95` in the other 7: the secure re-read's and `derived wavpack`'s rip logs, and 5 chase logs. Its CRC, `6F6E4A5F`, agrees in all 9 reads (HW-6, `KNOWN-ISSUES.md`).
8. **The cache probe**, run separately by Platterpus: `Cache probe:    128 to 255 sectors (294.0 to 585.7 KiB, uncached read 362.6 ms, cached read 1.2 ms, 3 re-reads after a 256-sector run took 58.7 ms or more)`. Beside it, `cd-paranoia -A` reported `cache 140 sectors, defeated`. This is the cache table's forty-first row (`KNOWN-ISSUES.md`).
9. **The disc's other fields (HW-19).** All 29 rip logs print `Disc MCN:       none (libcdio returned none)` and `CD-TEXT:        none reported by libcdio (absent, or unreadable by this driver)`.
10. **The kernel's log of the drive (HW-24):** `fullrun: 0 kernel line(s) about ata2 and /dev/sr0 since the run began: none`, from `journalctl -k` since the run's start, exit 0, no problem recorded (`session/run/kernelfullrun.txt`). The file keeps only the drive's lines, so it does not show how many the kernel logged in all. Platterpus's step records a problem when `journalctl` exits non-zero, or prints nothing with a message on stderr, as a reader without access would (`platterpus@ca257675:src/platterpus/kernel_log.py:181-190`). Neither happened.
11. **Every record is accounted for.** The bundle holds 144 records:
    - **140 named:** each of the 36 rip logs and 104 chase logs names its own.
    - **4 unnamed:**
      - the drive probes at the start and the end, `-I --read-vendor-settings`, from 00:21:30Z and 07:59:23Z;
      - one `-I` with `-t 99=title=forced`, exit 64, from 03:15:15Z, the run's forced error;
      - one `-l 1` rip, exit 0, from 01:18:47Z, with `--lock-tray` and the album of section H's `overwrite answers` rip. As on 2026-12-01, the second rip of the same title probably overwrote its log. That is inferred, not shown.

## What it does not establish

- **Why the tray lock was refused.** Point 2's reading fits, but it was read from the sources, not run on the rig.
- **What moves the drive's speed state.** The run held 14x throughout, so it shows tracks 3 and 5 at one state only. The steps that would separate heat from a reset are in `docs/handshake/run-additions-round-44.md` (T1 to T4), sent to Platterpus after this run started.
- **cyanrip's own overwrite refusal on a drive** (our round 44 lap 3 S33). Section H2 answers the app's overwrite prompt, which runs before cyanrip; no rip here reached cyanrip's refusal.
- **G4's other steps.** The Drive cap tests, `drivespeed.txt` and the Disc census are separate runs, and not in this bundle.

## Questions, gaps and next time

**Questioned:**
- **The tray lock**, point 2. What would settle it: on the rig, one `cyanrip -I --lock-tray` run as it is now, and one with the drive opened read-write, where the user may open `/dev/sr0` for writing. Opening the drive read-write is a change to drive I/O, and to what Platterpus could notice, so it is ours to propose in a lap and theirs to accept, and it needs the rig.
- **Track 3 at 27%**, point 5, just below the 28% to 53% of earlier 14x runs. One run, so no trend is claimed.

**Possibly missing:**
- **The Drive cap, damaged-disc, speed and census bundles** that G4 names.
- **The first `overwrite answers` rip's log**, overwritten as on 2026-12-01.
- **libcdio's own words for the refused command.** It prints them through `cdio_info()`, below the level cyanrip's handler keeps, so neither the log nor the record has them.

**To add next time:**
- **The libcdio version cyanrip runs with**, in the log or the record (ours). The run names `cd-paranoia`'s libcdio, which is not necessarily cyanrip's.
- **The kernel log's total line count beside the drive's lines** (theirs), so an empty file says whether the kernel logged nothing or nothing about the drive.
- **`run-additions-round-44.md`'s L1 to L5 wait for a lock that holds.** On this rig they would test a refusal, not a release. `drivecap.txt` F and G, a SIGKILLed `--lock-tray` rip and the tray afterwards, test the same lock, and would read the same way.

**More than we asked:** 104 signed chase logs, each with its record, which carry most of the reads of tracks 3 and 5 above; and Pioneer's settings, read at the start and the end, identical.
