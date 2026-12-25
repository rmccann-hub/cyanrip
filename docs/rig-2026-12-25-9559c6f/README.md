# Rig session 2026-12-25: `.40` through Platterpus 0.7.141, Full acceptance, ended before its first rip

**What this is.** Platterpus's whole *Full acceptance* test (`test: full`, `run size: full`) of `.40` at `9559c6f`, through Platterpus 0.7.141 (`12fe1075`). The owner started it on the BDR-209D at 2026-12-25 04:53:32Z, on the reference disc, DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`. **It ended itself 11 minutes in, at section E, having ripped nothing.** Its script could not tell which album was in the drive, because a window it opened to test had closed the album picker (point 1). It is the run round 47's close was waiting for, and it says nothing about `.40`: **round 47 still waits on a whole Full acceptance run.**

**Where it comes from.** One bundle, uploaded by the owner on 2026-12-25: `platterpusFull20261225t045332z.tar.gz`, sha256 `84f5ec12b35c9d0e6eff25fafec23dbee399ed7ec63225e60d42117b6c704ca8`.
- **Integrity.** All 37 members its `MANIFEST.txt` hashes match the sender's hashes.
- **Filed,** by `tools/ingest-bundle.py`, 14 files and its `SHA256SUMS`: the two copies of the transcript, `session/run/report.json`, the app's log, the drive-speed history, the section times, one drive-setup record, and the seven files at the bundle's top.
- **Not filed,** 24, each with its hash in `SHA256SUMS`: 20 screenshots, `COMPONENTS.json`, `SETTINGS.json`, `config.toml` and `drive-speed-history.svg`.

**Checks.**
- **Signatures.** None to check: the bundle holds no cyanrip log.
- **Personal details.** Checked by the ingest against the owner's names list: 0 home paths, 0 hostnames and 0 names replaced.
- **The drive's serial.** Nothing to mask: 0.7.141 sends it already masked.

**Read the build, not the date.**
- **The pair.** The ingest reads both as the newest when the run began: `.40`, ledger row 58, and 0.7.141, tagged 2026-12-23T06:52:26Z.
- **The verdict.** `pass 152, fail 5, error 0, skipped 0, blocked 2579, unreachable 0, info 3`, `ok: False`; `counts_as_evidence` is `True`, which is said of the kind of test and not of how it went. The five failures are one event, and the 2,579 blocked steps are everything after it.

## What it establishes

1. **The run was started before Platterpus had looked the disc up, and its own `cancel` step closed the album picker.** From the app's log (`session/artifacts/02platterpus/log.txt`, times US Eastern) and the transcript:
   - 23:53:09.9, Platterpus opens and starts reading the disc. 23:53:32.1, the test starts, 22 s later.
   - 23:53:38.7, MusicBrainz answers the start-up read with 4 releases, and *Pick a MusicBrainz release* opens by itself (log line 53580).
   - 23:53:48.6, section D opens *Set up drive* to test it, and the `cancel` meant for it (L607) records `cancelled 'Pick a MusicBrainz release'`. The next (L610), meant for *Settings*, records `cancelled 'Set up drive'`. That *Settings* window was then never closed.
   - 23:54:27.8, section E's rescan gets the same 4 releases, and the app declines to ask: *"while its release picker is still open — not opening a second one"* (line 53705). The picker was already closed on screen; the app had not yet been told, and by the times below that waited on the *Settings* window opened over it.
   - 23:55:25.896, the 90 s guard closes *Settings*, and 4 ms later the app logs *"release picker: cancelled after 107.2s — the disc stays unidentified"* (line 53709). Nothing asks again.
   - 00:04:44.9, `pick-release` gives up after 600 s (L688), and `expect-tracks`, `expect-identified` and `start-disc` fail with it (L690, L698, L705).
2. **It is Platterpus's defect, and not `.40`'s, the drive's or the disc's.** Its `cancel` answers whichever window is on top and not the one it was written for (`platterpus@12fe1075f8b69775622c51635d07e8f135942fb6:src/platterpus/uiscript/runner.py:1775`), and records a pass. Its script knows the picker can be open under section D (`src/platterpus/rig_scripts/fullacceptance.txt:631-643`) and takes it that the picker stays there. Its main has not changed either, read at `platterpus@f6f19e4b8`.
3. **What the owner's other runs did differently.** The four Full acceptance runs filed from 2026-12-18 to 2026-12-23 each began with `dialog on top: (none)`, and each section D closed the windows it opened. This one's first snapshot reads `dialog on top: Pick a MusicBrainz release`. So answering the picker before pressing *Run* avoids it.
4. **L705's reason is wrong.** It says *"a disc MusicBrainz gave no answer about"* and *"MusicBrainz gave no answer in time"*. MusicBrainz answered twice, with 4 releases each time.
5. **The app's log also holds an attempt nobody has sent us, 2026-12-24 02:07:06Z** (2026-12-23, 9:07 PM EST; session `20261224T020706Z`), of the same pair. The picker had been answered at 21:02:23, nearly five minutes before it began, and its section E chose the release in 0.4 s. It read the cap as 14.0x, and `--measure-accurate-stream` lined up 4 of 4 re-reads. At 21:08:45 it opened the tray and asked for another disc. Nothing was put in, and at 22:31:57 the test console was closed *"from outside the app"*. Between 22:31:39 and 22:31:56 the log has the *Your turn* window shown 14 times, about once a second.

## Not run in this test

Everything from L732 on: every rip, the damaged disc, the census, the CD-R, the unknown disc, and the drive's button.

## Questions, gaps and next time

- **Questioned:**
  - Point 4's wording, Platterpus's.
  - Why the *Your turn* window was shown 14 times in 16 s (point 5). The code shows it again whenever it is not visible (`src/platterpus/ui/dialogs/run_notice_window.py:105-110`), so a person closing or hiding it would see it come back. What our owner did there is not in the log; asked of them.
- **Possibly missing:** the session of 2026-12-24 02:07:06Z has no bundle here. The two cyanrip runs it made each asked for a record, and neither is here.
- **To add next time:** before *Run*, answer the album picker and wait for the track titles. The owner guide says so from today.
- **More than we asked:** the drive-setup record of 2026-12-24 02:02:33Z, a `cyanrip-diagnostics/18` record of an `-I` with no `--lock-tray`: cap 14.0x at both ends, exit 0.
