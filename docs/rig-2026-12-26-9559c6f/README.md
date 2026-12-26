# Rig session 2026-12-26: the drive's button pressed under `.40`'s tray lock

**What this is.** A ten-minute test of one thing, `Lock at exit:` after a press of the drive's own button (HW-32), which neither Full acceptance run of `.40` had. The owner ran it on the BDR-209D from 2026-12-26 14:48:36Z, with `.40` at `9559c6f` through Platterpus 0.7.141 (`12fe1075`), on the reference disc (DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`). The script, `drive-button-test.txt`, is ours, written that day from the steps of Platterpus's own X7 and run from its *Script file* tab; `session/run/report.json` holds its text. No close waits on it.

**The owner's account**, given with the upload: *"the drive opened when i pressed the button. the test closed it."*

**Where it comes from.** One bundle, `platterpusFiledrivebuttontest20261226t144836z.tar.gz`, sha256 `81ff1ba91594ab71f135a8ac7840570e66af841c7b77efcc723feef76f5b91cc`, 149,424 bytes.
- **Integrity.** All 22 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 18 files and `SHA256SUMS`: the rip's log, CUE sheet and EAC-compatible log, its `--diagnostics` record, the transcripts, `report.json`, the app's log, the drive-speed history and the files at the top.
- **Not filed,** 5, each with its hash in `SHA256SUMS`: `COMPONENTS.json`, `SETTINGS.json`, `config.toml`, the rip's `.platterpus.json` report and `drive-speed-history.svg`.

**Checks.** The rip's log verifies with `-Y`. The ingest replaced nothing: no home path, hostname or name, and the drive's serial came masked. The ingest reads both programs as the newest when the test began.

**The verdict.** `pass 29, fail 0, error 0, blocked 1, info 1`, `ok: False`. The blocked step, `record-accuracy` (L51), is our script's fault: it asks for the accuracy of a rip that a press of the button is meant to stop.

## What it establishes

1. **`Lock at exit:   NOT held (the drive's lock state read unlocked before cyanrip released it)`, for the first time on a drive (HW-32, US-79).** The same log's header says `Tray lock:      held by cyanrip (--lock-tray)`. The record agrees from its own source: at exit page 2Ah's byte 6 is `29h`, whose *Lock State* bit is 0. All three forms of the line are now seen on the drive.
2. **The tray opens under the lock when the drive's own button is pressed, two presses of two.** The *Your turn* window asked at 14:49:40Z; the first refused read, `2/3A/02` (medium not present, tray open), came at 14:50:06.5Z. That is what 2026-12-19 showed too (`docs/rig-2026-12-19-b01dfff/`, point 5). What fits is udev's rule for the button, which unlocks the drive and opens it; this test does not show it.
3. **The rip ended as a failure and said so.** `Drive media changed, stopping!`, `Partial files:  1 track (1), read not completed`, `Rip completed:  no (aborted, 0 of 14 tracks)`, exit 74, and a signed footer.
4. **It took 65 s to stop.** From 14:50:06.5Z to 14:51:11.2Z the drive refused 490 reads, every one `2/3A/02`, and cyanrip asks whether the disc changed only between frames, so it asked once libcdio-paranoia gave up on the frame in hand (`src/cyanrip_main.c`, the rip loop). The log prints `Read stalls:    1 read exceeded 10s; longest 67s (track 1, LSN 14312)`, and 490 lines from libcdio that say `Unknown, unrecoverable error` or `Unable to access sector` where the drive had said the tray was open. On 2026-12-19 three refused reads were enough. Nothing wrong is claimed; the fix is `docs/OPEN-ITEMS.md`'s US-83.
5. **Platterpus's step read it right (PP-21).** L49: *"a press reached the drive under the lock"*, *"the tray was first read open 2 s after the rip ended"*, and `Lock at exit:` read as *"NOT held at the end … the line does not say what, nor that the tray moved"*. Then it closed the tray. It still says no record was named for the rip, which their `main` has mended since (R424). Its report holds `lock_at_exit` as `not_held`, and counts point 4's lines among 492 it does not recognize.
6. **Track 9's pregap, once more:** 95 frames, from 207 failed reads each one bit from passing. That is 361 of `.40`'s 361 logs of this disc.

## Questions, gaps and next time

- **Questioned:** nothing left open about the line itself.
- **To add next time:** nothing for this test. X7 in the Full acceptance run covers it from here.
