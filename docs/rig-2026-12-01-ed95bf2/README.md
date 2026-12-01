# Rig session 2026-12-01: `.36` beside `.35`, through Platterpus 0.7.132, on the reference disc

**What this is.** A Full acceptance run on the BDR-209D, run by the owner from 2026-12-01 09:27:52Z, on the reference disc: 14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`. It is the second run of `.36` at `ed95bf2`, and the first on this disc. The A/B sections ran `.35` at `1280aa4`, Platterpus's approved pin, beside it. It ran through Platterpus 0.7.132. It comes before round 44's opening lap, on the owner's word of 2026-12-01: *"will upload a full acceptance test of the reference disk before we move on to the next round."*

**Where it comes from.** One rig-harness bundle, uploaded by the owner on 2026-12-01: `platterpusbundle20261201t092752z.tar.gz`, sha256 `43355d7d4253cf375ea3ed27323f505308b60b59c04a37a760876f91c7f08962`, 7,626,636 bytes.
- **Integrity.** All 299 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 241 files:
  - each rip's cyanrip log, CUE sheet, EAC-compatible log and addendum;
  - the securing-pass logs, and Platterpus's four `platterpus-verified-read.txt` chase files;
  - all 111 `--diagnostics` records;
  - the session transcripts, `session/run/report.json` and the run's other text files;
  - `MANIFEST.txt`, `DIAGNOSTICS.txt` and `SOURCES.txt`.
- **Not filed,** 59, with their hashes in `SHA256SUMS`: 29 screenshots, 27 `.platterpus.json` reports, `COMPONENTS.json`, `SETTINGS.json` and `session/artifacts/03platterpus/config.toml`. The bundle carries no app log and no kernel log.

**Checks.**
- **Signatures.**
  - **The rip logs:** all 36 verify with `-Y`. That is 29 `.log` files and 7 securing-pass logs.
  - **The chase logs:** Platterpus's four chase files each join several whole cyanrip logs, one per attempt, so `-Y` cannot verify a file as a whole (exit 2). Split at each banner and `Log FUN512:` line, they hold 74 logs, and all 74 verify, checked by hand.
- **Personal details.** `tools/redact.py` replaced nothing. The owner's name was not checked, for want of a local list.

**Read the build, not the date.**
- **The builds.**
  - **104 logs on `.36`:** 30 rip logs and all 74 chase logs open `cyanrip 0.9.4-rc3+platterpus.36 (platterpus-fork-ged95bf2)`.
  - **6 logs on `.35`:** accuracy A1 to A4 and timing A1 and A2 open `cyanrip 0.9.4-rc3+platterpus.35 (platterpus-fork-g1280aa4)`.
  - **Every log** says `released build` beneath `Handshake:`, with `(declared at build time, not verified by cyanrip)` under it, and `Consumer: platterpus/0.7.132`.
- **Newest at the start.** The ingest reads 0.7.132, tagged 22:58:02Z on 2026-11-30, as the newest app. It names no single pair, because the run used two cyanrip builds by design.
- **The verdict.** `pass 656, fail 2, unreachable 1, info 23`, `ok: False` (`session/run/report.json`). **The run did not pass.**
  - **Both failures** are `expect-ctdb whole`, L786 on the whole-disc rip and L1389 on the secure re-read. Each says track 5 agrees only with a CTDB minority, 2 of 1,539 submissions, and differs in 3 samples at 02:24:59 from the 1,437-submission entry. Round 42's runs failed only on this step (`docs/rig-2026-11-23-1280aa4/`, `docs/rig-2026-11-24-1280aa4/`).
  - **The unreachable step** is `expect-offset-refusal`, as on every run on this drive.
- **The times.** From 09:27:52Z to 16:13:28Z at the earliest, the start plus the report's step times. Platterpus's own estimate was *about 2h 15m, up to 8h 40m*.

## What it establishes

1. **Every rip read cleanly, and Platterpus's audit passed on every one.**
   - **All 36 rip logs** end `Ripping errors: 0` and `Read stalls:    none (no read exceeded 10s)`, and every one ends with a signed footer.
   - **All 10 `expect-album-audit` steps reached ok.** Eight of them ran all 13 of the audit's checks, `ripper_build` among them. Round 43's eight failures were all on that step, over `-- NOT a released build` (R43-13).
   - **`cancel me`** ends `Rip completed:  no (interrupted by SIGTERM, 1 of 14 tracks)`, signed. Platterpus's `sigterm-world` step reads it as `FORWARDED, probably`.
2. **`.36`'s new lines on the reference disc:**
   - **`Drive speed:    5.7x to 14.0x declared by drive (GET PERFORMANCE), not measured`** is in all 30 `.36` rip logs (HW-12). The record's descriptor is the one the drive gave on 2026-11-17: LBA 0 at 1012 kB/s to LBA 268706 at 2469 kB/s. On 2026-11-30 the damaged disc's was LBA 0 at 2894 kB/s to LBA 262524 at 7056 kB/s, printed as `16.4x to 40.0x` (`docs/rig-2026-11-30-ed95bf2/`). So the drive's answer differs by disc. **Corrected 2026-12-01: it does not follow the disc.** This same reference disc drew 2894 to 7056 kB/s on 2026-11-25 and 26 (`docs/rig-2026-11-25-1280aa4/`, `docs/rig-2026-11-26-1280aa4/`). The drive's CD capabilities page (2Ah), kept in every record, moves with it: maximum and current read speed are 2469 kB/s (14x) in the runs of 2026-11-05, 11-10 to 11-24 and 12-01, and 7056 kB/s (40x) in 11-09's drive probe and the runs from 11-25 to 11-30. The value never changes within a run (HW-12).
   - **`Preemphasis:   none detected`**, the bare form, is on every track of every `.36` rip log. The `-E` rip, `r16deemphon`, prints `none detected (deemphasis forced)`: the same reading, with `-E`'s suffix (HW-23).
   - **`.35`'s six logs print the bare form too, and there it says less.** `.35` also read the sub-code wherever the TOC flag was clear, which is every track on this disc. But it printed the bare form whether or not that read answered (`1280aa4`'s `src/cyanrip_main.c:1382` and `src/cyanrip_log.c:699-706`). On `.36` the bare form says the read answered and reported none. A reader takes the form's meaning from the build.
   - **No `Pregap sample peak:` line:** track 1 starts at LSN 0 on this disc, as `.36` intends (HW-21 still waits for a disc where track 1 starts later).
   - **`Appended:    667 samples of silence (2 frames past the last audio sector, not read)`** is on track 14 of the whole-disc rip.
3. **`.36` beside `.35`, in Platterpus's A/B sections:**
   - **Timing,** over tracks 1 to 3: `.36` took 1.014 and 0.993 of `.35`'s time, which Platterpus reads as agreeing within its tolerance of 0.05. On this disc the two builds make the same sub-code reads, since `.36` adds one only where the TOC flags a track, and no track here is flagged. So this comparison does not time that read.
   - **Accuracy,** on track 3: AccurateRip verified neither build in 4 rips each, and all 8 match on frame 450 only. One of the CRCs, `3D8FCF0C`, came under both builds.
4. **Track 5: no read in this run matched AccurateRip, and `C96464AB` never appeared.**
   - **The reads:** 106 reads of track 5 across the 110 logs give three CRCs: `E0036697` 92 times, `6902BCF0` 13 times and `0B2B0A62` once. AccurateRip looks up only a kept read, and each kept read of each CRC matches its frame 450 only. The 74 records that kept a read of track 5 kept `E0036697` in 65, `6902BCF0` in 8 and `0B2B0A62` in 1.
   - **The loops:** all 8 `--reread-until-accuraterip` loops on track 5 ended at the repeat limit, each `agreement on E0036697 overruled by AccurateRip`. They are the seven securing passes and the secure re-read's own rip.
   - **The repair:** Platterpus's CTDB repair changed 3 samples of `E0036697` to give `C96464AB`, which AccurateRip v2 matches as `BCF4E815` at confidence 200. Their EAC-compatible logs say so, for example repeat rip 2's: `Copy CRC E0036697 before, C96464AB after, 3 samples corrected`.
   - **Against earlier runs on this disc,** all on `.35`:
     - 2026-11-25: `--reread-until-accuraterip` kept `C96464AB` in 5 of 8 loops;
     - 2026-11-26: it kept `C96464AB` in 7 of 7 loops;
     - 2026-11-24: repeat rip 4's securing pass read `C96464AB` once in 4 reads, and kept it.

     Here no read was `C96464AB` in 106.
5. **Track 3: AccurateRip matched `59D352DD` again.**
   - **The reads:** 52 reads give 16 CRCs.
     - `59D352DD`, matched by AccurateRip v1 at confidence 128 and v2 at 200, came 16 times. It was kept in 8 logs: the whole-disc rip, repeat rip 2, the secure re-read, timing A1 and B1, and the securing passes of repeat rips 3, 4 and 5.
     - `3D8FCF0C` also came 16 times, matching frame 450 only.
   - **Against 2026-11-26:** that run's 158 reads of track 3 gave 99 CRCs, and AccurateRip matched none of them (`docs/rig-2026-11-26-1280aa4/`).
6. **Track 9's pregap is undecided in every rip log:** `94 or 95 frames (undecided)` in all 36, and in 105 of all 110 logs. The other 5 are chase logs, which say `95`. Its CRC, `6F6E4A5F`, is verified wherever it was read (HW-6).
7. **The cache probe**, run separately by Platterpus: `Cache probe:    128 to 255 sectors (294.0 to 585.7 KiB, uncached read 363.0 ms, cached read 1.5 ms, 3 re-reads after a 256-sector run took 58.4 ms or more)`. Beside it, `cd-paranoia -A` reported `cache 140 sectors, defeated`. This is the cache table's fortieth row (`KNOWN-ISSUES.md`).
8. **Every record is accounted for.** The bundle holds 111 records:
   - **110 named:** each of the 36 rip logs and 74 chase logs names its own.
   - **One unnamed:** `cyanrip-diagnostics-20261201T095558Z.json`, `-l 1`, exit 0, which names no log in the bundle. Its album and `-D` are those of section H's `overwrite answers` rip, and it finished 8 s before that rip began. Section H re-rips the same title, so the second rip probably overwrote this one's log. That is inferred, not shown.

## What it does not establish

- **Why track 5 now reads `E0036697` every time.** The disc and drive are the ones round 43 read. This run read track 5 only on `.36`, since the A/B accuracy section reads track 3. So it cannot say whether the build or something else made the difference. **Corrected 2026-12-01:** the drive's speed state fits better than the build. In every filed run on this disc at 14x, `.35`'s and `.36`'s alike, track 5 read `C96464AB` in 0 to 2 of every 100 reads; at 40x, on 2026-11-25 and 26, in 20 and 41 (HW-25).
- **Why the drive declares a different read performance for each disc.** **Corrected 2026-12-01:** it is not per disc but per session, 14x or 40x (point 2). What moves it between sessions is not established. It is not `cd-paranoia -A`'s request for full speed, which every Full run sends: this run stayed at 14x after it (libcdio-paranoia `src/cachetest.c:444-449` resets to full at its end). Pioneer's quiet-mode bytes read `02 02` both on 2026-11-05 at 14x and on 2026-11-09 at 40x.
- **The drive's link during the run (HW-24).** The bundle carries no kernel log.

## Questions, gaps and next time

**Questioned:** track 5's reads. On `.35`, `--reread-until-accuraterip` reached `C96464AB` in 12 of 15 loops over 2026-11-25 and 26. On `.36` it reached it in 0 of 8. What would settle it: track 5 read alone on `.35` and on `.36`, alternately, in one session. Ours to ask, theirs to script.

**Possibly missing:**
- **A kernel log** covering the run, for HW-24.
- **The first `overwrite answers` rip's log,** which the second probably overwrote.

**To add next time:**
- **Track 5 in the A/B accuracy section,** beside track 3 (theirs).
- **A kernel log in every bundle** (theirs, HW-24).

**More than we asked:** 74 signed chase logs, each with its record. These are the reads behind every count of tracks 3 and 5 above.
