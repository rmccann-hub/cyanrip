# Rig session 2026-12-05: three Disc censuses after a suspend, a reboot and a power-off, `.37` through Platterpus 0.7.133, on the reference disc

**What this is.** The restart probes that follow Platterpus's Drive cap test (`docs/rig-2026-12-05-drivecap/`), run by the owner on the BDR-209D on 2026-12-05. The reference disc (DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`) stayed in the drive throughout. After each of three restarts, one Platterpus `disccensus` session ran one `cyanrip -N -d /dev/sr0 -I --read-vendor-settings --diagnostics` on `.37` at `a815ed3`:

| # | Session | After | The read's record |
|---|---|---|---|
| 1 | `platterpustestsession20261205t161014z` | a suspend | 16:10:16Z to 16:10:32Z |
| 2 | `platterpustestsession20261205t161333z` | a reboot | 16:13:36Z to 16:13:51Z |
| 3 | `platterpustestsession20261205t163633z` | a power-off | 16:36:35Z to 16:36:50Z |

The restarts are the owner's steps; how each one shows in the files is in point 2.

**Where it comes from.**
- **The sessions,** one archive the owner packed and uploaded on 2026-12-05, `platterpustestsession20261205t16.tar.gz`, sha256 `9519b55cc25825367b6796515bcb6dc3564de717d75d618a11b188ae615c2214`, 32,562 bytes: three session folders, 12 files, all filed. A census session makes no bundle (*"nothing to send"*), so the archive has no `MANIFEST.txt`, and no file is checked against a hash Platterpus wrote. `SHA256SUMS` gives each file's hash as filed.
- **Under `owner-sent/`, two files the owner sent beside it.**
  - **The app log,** `log.txt`, 215 lines, from 16:09:23Z to 16:38:14Z: the three launches of the app and their sessions.
  - **The drive-speed history,** filed as `drive-speed-history.jsonl.txt`, byte for byte, 3 probes. The filing tool files text by suffix.
  - They were filed through the same tool, with their own `owner-sent/SHA256SUMS`.
- **Personal details.** `tools/redact.py` replaced 5 home-folder paths in each session's `transcript.txt` and `report.json`, 30 in all, and 42 in `owner-sent/log.txt`. Checked against the owner's names list, no name.

**Checks.** Each session's `report.json` reads `ok: True`, pass 18, fail 0, info 4. Each read opens `cyanrip 0.9.4-rc3+platterpus.37 (platterpus-fork-ga815ed3)`, says `released build`, and exits 0. The ingest reads `.37` and 0.7.133 as the newest pair at the start. An `-I` read writes no log, so there is no signature to verify.

## What it establishes

1. **The drive's read-speed cap stayed at 14x through all three restarts (HW-12).**
   - **Each probe:** page 2Ah gives maximum and current read speed 2469 kB/s (14.0x), and GET PERFORMANCE 1012 to 2469 kB/s (5.7x to 14.0x). Platterpus read the cap twice in each session: *"the cap did not change within the run"*.
   - **Before them:** the Drive cap test's ten probes, from 15:36:58Z to 16:02:26Z, read the same (`docs/rig-2026-12-05-drivecap/`).
   - **So,** on 2026-12-05, 13 probes over an hour read 14x: through idle time, the cache probe, tracks 3 and 5, a stopped rip, three tray cycles, a suspend, a reboot and a power-off.
   - **Unchanged too:** Pioneer's 256 settings bytes, the same at all 13 probes, and the SATA link, `ata2` at 1.5 Gbps, `XFER_UDMA_5`, no speed-down (`spdn_cnt` `0`), at all 13 (HW-24).
2. **The restarts, as the files show them.**
   - **The boot IDs:** probe 1 has `e9219d1d`, the boot of every Drive cap probe, so no reboot fell between that test and the suspend. Probe 2 has `bd648b50`, and probe 3 has `ca8d7b18`: a new boot each time.
   - **The app log:** the app got a SIGTERM at 16:11:13Z, after session 1, and started again at 16:13:14Z: that is the reboot's window. Its window was closed *"from outside the app"* at 16:14:14Z, after session 2, and the app started again at 16:35:43Z: that is the power-off's window, about 21 minutes.
   - **Not in the files:** the suspend itself. The app was started after it (16:09:23Z), and each session's kernel log begins at its own start, so a resume before it is not covered. That a suspend happened, and how long it lasted, is the owner's account.
   - **Which restart was the power-off:** the owner's account. A reboot and a power-off both give a new boot ID.
3. **No kernel line about the drive.** Each session's `kernelcensus.txt` holds `journalctl -k` from its start, exit 0, with no problem recorded and no line about `ata2` or `/dev/sr0`.
4. **Every `-I` read answered (HW-20).** All three printed their output and exited 0 in 15 to 16 s. With the Drive cap test's ten, that is 13 `-I` reads on `.37` on this drive, none silent.

## What it does not establish

- **What moves the cap (HW-12, HW-25).** None of the restarts raised it, so a reset alone does not restore 40x here. Our round 44 lap 1 S15 read the history as *errors lower it, a reset restores it*, and Platterpus's working reading (their round 44 lap 2 S9) as *a wake from deep sleep restores it*. A reboot and a cold power-off are resets, and neither restored it. Whether the suspend was a deep sleep is not recorded.
- **What happened on 2026-12-04.** There the cap moved between discs minutes apart, and the reference disc drew 40x when reloaded at 20:06Z after five other discs (`docs/rig-2026-12-04b-census/`). Today only the reference disc was loaded, in the Drive cap test's three tray cycles and here. Loading a different disc between the reference disc's reads is not yet tested.

## Questions, gaps and next time

**Questioned:**
- **The drive-speed history began afresh twice.** The Drive cap test's history begins at its first probe, 15:36:58Z, and this one at 16:10:32Z, so session 1's comparison says *"no earlier run's probe to compare the start with"*. The app log began afresh too, at 16:09:23Z. Platterpus deletes neither: at `platterpus@ca2576751976e3c6e1a77ccfa12d6c14c5341fc0`, the history keeps its newest 200 probes (`src/platterpus/drive_speed_compare.py:33` and `:195` to `:207`), and the log rotates only past 8 MiB (`src/platterpus/logging_setup.py:49`). So something outside the app moved or removed both files between the two tests. Point 1's comparison with the Drive cap test is made from the two filed histories.

**Possibly missing:** nothing the steps asked for.

**To add next time:**
- **The owner packs every test with one script** that copies the sessions, the app log and the history into one file, `~/platterpus-send/send-<time>.tar.gz`, and moves nothing, so the history keeps growing from test to test.
- **A census that alternates discs:** another disc, then the reference disc, then the other, then the reference again, a probe each time. It tests whether loading a different disc moves the cap, which 2026-12-04's census suggests and nothing has tested.
