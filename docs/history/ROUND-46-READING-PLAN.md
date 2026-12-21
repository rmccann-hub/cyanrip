# Reading round 46's Full acceptance run of `.39` with Platterpus 0.7.138: checklist

**Read and filed 2026-12-21** (`docs/rig-2026-12-19-b01dfff/`, evidence `79dcb74f`). Every item is answered there but two: Platterpus's *Close the console* test, not in the bundle, which G3 still needs, and our lap reading the run against G1 to G4, which follows their round 46 lap 8. Where a box is ticked the answer may be *not reached*: the README says which.

Written 2026-12-19, before the run arrives, so its reading is held to a list fixed in advance (the handshake README's *Filing and reading a run*). Each item ends up in the run folder's README, as a finding under *What it establishes* or under *Questions, gaps and next time*. When the reading is filed, this file moves to `docs/history/`.

**The run round 46 closes on** is the whole Full acceptance run, with its disc swaps. The one-disc variant is not evidence (`docs/rig-2026-12-18-b01dfff/`). Platterpus's *Close the console* test is a separate short test, run after the Full acceptance run ends (their round 46 lap 2 S19).

## A. Identity and the pair

- [x] Fetch their tags, then `tools/ingest-bundle.py --verdict-only --peer`. Its pair line names `.39` at `b01dfff` as the newest release (release_seq 56) and 0.7.138 as the newest app. If the build comparison runs, `.38` is named as the A/B pin the run installed itself.
- [x] The report's `test` is the whole Full acceptance run, not `fullonedisc`, with `counts_as_evidence: True`.
- [x] The verdict: pass, fail, error, skipped, blocked, unreachable and `ok`. Every step that did not pass is explained by its own detail.
- [x] Every member matches the bundle's `MANIFEST.txt`.
- [x] Signatures, as delivered and as filed. If 0.7.138 still passes `--stop-track-file` under the home folder (PP-20), the filed app-rip logs will not verify; the README says how many.
- [x] Redaction runs with the owner's names list.

## B. Round 46's goal (our lap 1 S29, as their lap 2 S19 amends G3)

- [x] **G3, the run to its end.** On 2026-12-14 the run ended at Platterpus's 16-hour ceiling, during the securing pass after N3. This time it must reach its last section.
- [ ] **G3, *Close the console*.** Platterpus's separate test, run after the Full acceptance run, filed and read.
- [x] **G3, census disc 4's `Recordable:` on the rig** (US-74; see C).
- [x] **G3, no defect in `.39` that makes the pin unsafe.** If one is found, name it.
- [x] **G4.** Every row our lap 1 S22 names is closed, or has a next step after round 46.

## C. What `.39` changed, on the drive

- [x] **Z18, the per-track stop (US-76).** `read-run.py`'s *STOPS* section shows the stop on the damaged disc's track 18:
  - the `Done; (stopped on request …)` line, or `Track 18 not read whole: stopped on request before a whole read finished`;
  - the record's `stopped_on_request` and `stopped_read`;
  - the rip going on to the next track;
  - how long from the file naming the track to the stop. That is at most a second within a read, or as long as the drive holds a frame.
- [x] **Census disc 4 (US-74).** `read-run.py`'s *RECORDABLE* section shows disc 4's logs printing `yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)`, or the form where the two agree, beside records whose ATIP answered `CD-R`. A pressed disc prints `no, CD-ROM (drive's current profile)`.
- [x] **`Read libraries:`** is in every `.39` log, with the libcdio and libcdio-paranoia the rig loads.
- [x] **A repeated SIGTERM.** If a second one reaches a reader, the log has *"Still stopping after this read"*, exit 143, its footer and its record. If none reaches a reader, say the path was not reached.
- [x] **Per-read times.** Every `reads[]` entry carries `times`. Laid against `Extraction speed:`, the kept read's time gives that speed.

## D. The drive rows (our lap 1 S23 and S24)

Our owner agreed that HW-8, HW-9, HW-28 and HW-31 close after this run unless it reaches them (their lap 4 S20).

- [x] **HW-3, damaged media.** Z4's stop on the damaged disc, and a track whose `File(s):` names a file not written whole.
- [x] **HW-1 and US-14.** C2 under `--read-c2` on the damaged disc, and any refused read's sense data.
- [x] **HW-8.** `-P 0`'s salvage needs a sector the drive refuses. If none is refused, the row closes.
- [x] **HW-9.** A `-S` the drive refuses. If every `-S` is set, the row closes.
- [x] **HW-12 and HW-25.** The cap at each load of the census's alternation, and tracks 3 and 5 read at each cap.
- [x] **HW-24.** Every kernel capture; each link reset tied by `read-run.py`'s *KERNEL* section, and the count against the nine on file.
- [x] **HW-26.** Whether someone pressed the drive's eject button at X7 while the lock held, and whether the tray moved.
- [x] **HW-28.** Whether the drive lists page `0Dh`. If not, the row closes.
- [x] **HW-31.** Track 9's raw P-W re-read. If it is undecided again, the row closes.

## E. Platterpus's side, read and not judged

- [x] **US-58.** `RIPLOGS.txt` counts the chase re-reads (their R375), and the bundle carries the app log and the drive-speed history.
- [x] **US-59.** Every step the run added ran.
- [x] **PP-20.** The stop file's path: relative to the rip's folder, or still under the home folder.
- [x] **Their de-emphasis pair.** On 2026-12-10 and 2026-12-18 it was blocked because the app could not place the build in its fork release list. Whether 0.7.138 places `.39` now that it is published.
- [x] **N3 and its securing pass.** Their times against their ceiling.

## F. After the reading

- [x] The records the run moves: `KNOWN-ISSUES.md`'s cache table and its tally, `OPEN-ITEMS.md`'s rows, each parity row that cites a row the run closes, `STATUS.md`'s runs table and `STATUS-RUN-NEXT`, and the Changelog.
- [ ] Our lap reading the run against G1 to G4. Our lap 7 S19 pre-committed `GO` unless G3 or G4 is unmet, or the run shows a defect in `.39` that makes the pin unsafe.
- [x] Then this file moves to `docs/history/` and its README indexes it.
