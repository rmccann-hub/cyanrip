# Rig session 2026-12-22b: `.39` through Platterpus 0.7.139, *Close the console mid-rip*

**What this is.** Platterpus's *Close the console mid-rip* test (`test: closeconsole`), on its own, of `.39` at `b01dfff` through Platterpus 0.7.139 (`362d392d`). The owner ran it on the BDR-209D from 2026-12-22 23:10:12Z, on the reference disc: 14 tracks, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`. It is Platterpus's Z9, their PP-13: a whole-disc rip, stopped by closing the script console with its close button. It is the one part of round 46's goal left after the Full acceptance run of 2026-12-19 (our lap 1 S29, as Platterpus's lap 2 S19 amends G3). **It ran.** It is filed as `docs/rig-2026-12-22b-console/`, beside the one-disc run of the same day, `docs/rig-2026-12-22-b01dfff/`.

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-22: `platterpusCloseconsole20261222t231011z.tar.gz`, sha256 `19c705c0ec80b0b86c617443cc0ea7548b68456a643400c6732fe32c8c2fc068`, 862,172 bytes.
- **Integrity.** All 23 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 19 files and its `SHA256SUMS`: the rip's log, EAC-compatible log and CUE sheet; its one `--diagnostics` record; the transcripts and `session/run/report.json`; the app's log, the drive-speed history, the section times and two drive-setup records; and the 8 files at the top.
- **Not filed,** 5, each with its hash in `SHA256SUMS`: the rip's `.platterpus.json` report, `COMPONENTS.json`, `SETTINGS.json`, `config.toml` and `drive-speed-history.svg`.

**Checks.**
- **Signature.** The rip's log verifies with `-Y`. Redaction changed no file, so it verifies as filed.
- **Personal details.** Checked by the ingest against the owner's names list: 0 home paths, 0 hostnames and 0 names replaced; 0.7.139 sends the drive's serial already masked, so ours found none to mask.
- **Newest at the start.** `.39` (ledger row 56) and 0.7.139 (tag of 2026-12-21T23:53:18Z), as the ingest reads them.
- **The verdict.** `pass 44, fail 0, blocked 4, info 2`, `ok: False`, `ended_reason: the console was closed`, `counts_as_evidence: False` (`session/run/report.json`). The four blocked steps come after the close, which ends the run: `wait-for-rip` (*"stopped after 140s while this step was still waiting"*), `expect-rip-complete`, the `PP-13 NOT RUN` line written for a rip that finishes with the console open, and `expect-verification`. As Platterpus's script says, the stop is judged from the log it left, read from the bundle afterwards (`platterpus@362d392d:src/platterpus/rig_scripts/closeconsole.txt:28-30`).

## What it establishes

1. **Z9 ran: the console was closed with its close button while the rip read.** The rip started at 23:10:18.312Z. At 23:13:08.626Z the app logged *"script console closing with a run in flight (the console was closed; from outside the app)"*, and *"ui script run ended with its rip still reading; cancelling it"* (`session/artifacts/02platterpus/log.txt`).
2. **One SIGTERM, and a signed footer about a second later: `.39` did what round 46 asked.** The app signalled *"the ripper to stop (SIGTERM, user cancel)"* at 23:13:08.626Z and armed its 5 s force-stop rescue. At 23:13:08.661Z it logged *"ripper stop already signalled — NOT sending a second SIGTERM"*. The log ends with a signed footer that verifies: `Rip completed:  no (interrupted by SIGTERM, 2 of 14 tracks)`, `Interrupted at: track 3, mid-read` and `Ripping finished at 2026-12-22T18:13:09-05:00`, which is 23:13:09Z. The app saw exit 143 at 23:13:09.876Z, 1.25 s after the signal. The record agrees: `interrupted: true`, `interrupted_by: SIGTERM`, `tracks_completed: 2`, `ripping_errors: 0`, `exit_code: 143`, `finished_at: 2026-12-22T18:13:09-05:00`. The app log shows the rescue arming and no later rescue line.
3. **What was read is kept and verified.** Tracks 1 and 2 verify (`Tracks ripped accurately: 2/14`), and the log ends `Ripping errors: 0`. It names track 3's file as partial: `Partial files:  1 track (3), read not completed; encoder failures: none`.

## Questions, gaps and next time

- **Questioned:** the app says the rip's folder *"holds 1 audio file(s) this rip did not write — excluding them from verification: 03 - Message in a Bottle.flac"* (app log, 23:13:10.606Z). This rip did write that file, in part, and its log says so (`Partial files:`). The same words came for the partial file of each interrupted rip in the one-disc run of the same day: `cancel me` and `sigterm after read`, each `02 - Can't Stand Losing You.flac`. Excluding it from verification is right; *"did not write"* is not. Platterpus's, our PP-23.
- **Possibly missing:** nothing round 46 asked for.
- **To add next time:** nothing.
- **More than we asked:** the app reports how long the stop took by its own clock: signal at 23:13:08.626Z, exit seen at 23:13:09.876Z.
