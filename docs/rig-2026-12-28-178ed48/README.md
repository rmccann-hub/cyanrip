# Rig session 2026-12-28: `.41` through Platterpus 0.7.143, round 48's short test

**What this is.** Platterpus's `round48short.txt` (`test: file:round48short.txt`, `platterpus@92005306e:docs/rig-scripts/round48short.txt`), a test of the two things `.41` had not yet shown a drive: its eject button pressed under a rip (HW-34), and a pregap stretch of more than one undecided sector (HW-33). The owner ran it on the BDR-209D from 2026-12-28 03:20:20Z, with `.41` at `178ed48` and Platterpus 0.7.143 (`fee762fc`), on the reference disc `pNtImOkdBm9RMBIalzx0w9cfsYY-` and then the CD-R `PKt4tUZ9zkm_5aEh6ButPQLlNs0-`. **Both came up, and `.41` did what it was built to do in each** (points 1 and 2). It is not a Full acceptance run: the report says `counts_as_evidence: False`, and whether it can stand in for one in round 48's G3 is for both sides to agree in a lap.

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-28: `platterpusFileroundshort20261228t032020z.tar.gz`, sha256 `5981674dcc6ce77f600ee5705bfd9d03811e7f76801aa82625097490a015374b`, 1,196,955 bytes.
- **Integrity.** All 75 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 68 files and its `SHA256SUMS`: 35 `--diagnostics` records; 12 album files, 5 of them cyanrip logs; 14 session files; and 7 at the top.
- **Not filed,** 7, each with its hash in `SHA256SUMS`: 3 `.platterpus.json` reports, `COMPONENTS.json`, `SETTINGS.json`, `drive-speed-history.svg`, `config.toml` and the rotated app log `log.txt.1`.

**Checks.**
- **Signatures.** All 5 logs verify with `-Y` and reach their signed footer. Redaction changed no file, so the filed bytes are the delivered bytes.
- **Personal details.** Checked by the ingest against the owner's names list: 0 home paths, 0 hostnames and 0 names replaced.
- **The drive's serial.** Nothing to mask: Platterpus sends it already masked.

**Read the build, not the date.**
- **One build.** All 5 logs and 35 records are `.41`'s, `cyanrip-diagnostics/18`. It and 0.7.143 were both the newest released when the run began.
- **The verdict.** `pass 166, fail 1, error 0, blocked 14, info 7`, `ok: False` (`session/run/report.json`). The fail and all 14 blocked steps come from the button test and what followed it, and none is cyanrip's (point 4).
- **The times.** From 03:20:20Z to 03:40:36Z at the earliest: 20 min.

## What it establishes

1. **HW-34 is closed: a tray opened under a rip ends it at once (US-83).** The owner pressed the drive's button some 50 s into a rip under `--lock-tray`. The log ends on `Drive answered a read with no disc present (sense key 2h, ASC 3Ah, ASCQ 02h, tray open), stopping!`, exit 74, `Rip completed:  no (aborted, 0 of 14 tracks)`, no track claimed. **Two reads were refused, 0.2 s apart** (03:22:02.515Z and .727Z), where `.40` took 490 over 65 s on 2026-12-26. `Lock at exit:` says `NOT held`, as that press did. Platterpus read the line and gave it as the reason (`press-eject-button`, L108).
2. **HW-33 is closed: two undecided sectors were read again raw, and settled (US-82).** Record `cyanrip-diagnostics-20261228T033242Z.json`, the second look of part H: the search asked 223 times, 220 of the frames it drew were another sector's, and LSN 21078 to 21079 stayed undecided. `track 2: raw P-W of LSN 21078 to 21079: 1 reads; 0 failed the CRC; 0 frames were another sector's; decided it`. The pregap it gives, 150 frames, is what the disc's other 33 looks give.
3. **All 34 searches of the CD-R's pregaps agree,** 150 frames for each of tracks 2 to 16. One in 34 left the two sectors undecided; four more placed track 2 only after 154 to 174 asks. With those on file before, that is 3 in 47. All 34 were at a declared 40x.
4. **Why it says `ok: False`.** When the tray opened, the CD-R went in and not disc 1. Part D, a normal rip of disc 1 straight after the button, therefore found another disc (`pick-release started 600`, L113) and held back its 13 steps; the fourteenth blocked step, `record-accuracy`, had a log with no finished track to read. **A rip of the same disc straight after the button was made all the same,** in a first try of this test: from 03:13:51Z, ended by closing the window, so it left no bundle. The app's older log holds it, the `log.txt.1` this folder does not file; Platterpus filed it (`platterpus@2e065e04:docs/handshake/artifactsround48short1228/round48short1228platterpusapplog1.txt:56824-57483`, read here). The button ended a rip there too, exit 74, and `.41` then read tracks 1 and 2 of the same disc with no error reported, both matched by AccurateRip. *(This said it had not been shown until 2026-12-28; Platterpus's round 48 lap 8 S20 found it.)* The next rip in this run, two tracks of the CD-R 4 minutes later, passed every check.
5. **The CD-R, as an unknown album.** Tracks 1 and 2 read `6C6DA296` and `6D3DC9F2` in the rip and again in its securing pass. `Recordable:     yes, CD-R (the disc's ATIP; …)` in all four of its logs. AccurateRip does not know the disc.
6. **A cancel in the middle of a securing pass** exits 143 with a signed log, `Rip completed:  no (interrupted by SIGTERM, 0 of 16 tracks)`, and the drive was free at once (`expect-drive-free`, L205).
7. **The SATA link was not reset,** and every rip but the one whose disc was taken out ends `Ripping errors: 0`.

## Not run in this test

Part D's rip, which the first try made (point 4). The damaged disc, the two discs from one set and the timed comparison belong to the Full acceptance run.

## Questions, gaps and next time

- **Questioned:**
  - `1 reads`, in the line of point 2: one read is not *reads*. The words are read by Platterpus, so a change is for a lap (ours).
  - With the tray open the drive's GET PERFORMANCE answers 22,160 kB/s, which `tools/read-run.py` printed as a cap of `125.6x` (`SPEED CAP`). No CD was in the drive, so it is not a CD speed. Ours: the section says so from this reading on.
- **Possibly missing:** nothing: the rip of the same disc after the button is in the first try's log (point 4). Platterpus's script could still say, as the tray opens, to leave the disc where it is.
- **To add next time:** nothing for HW-33 or HW-34.
- **More than we asked:** four near misses of the two sectors in 34 looks (point 3), which show the search often lands beside them.
