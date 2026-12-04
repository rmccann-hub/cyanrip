# Rig session 2026-12-04: the Disc census's app log and drive-speed history

**What this is.** Two files our owner sent on 2026-12-04, after the Disc census's sessions (`docs/rig-2026-12-04b-census/`), which carry neither:
- **Platterpus 0.7.133's app log** for that window, from the app's start at 19:52:16Z to its close at 20:06:24Z.
- **Its drive-speed history**, `drive-speed-history.jsonl`: one line per probe, six lines, one for each census disc.

**Where it comes from.** Two uploads, `log.txt` (sha256 `d74c2d4c9f8902760b6f108a35fdd5ff9a936f030dbe1e12d07bf9b50977def0`, 293 lines) and `drive-speed-history.jsonl` (sha256 `7e4a08924b4804e1a0efcb052154c612c3b526c56cbdb5e3fb18401dc98a07c7`). We put them in one archive, so that `tools/ingest-bundle.py` could file them, under `census-applog/`.
- **The history is filed as `drive-speed-history.jsonl.txt`**, byte for byte as delivered: the filing tool files text by its suffix, and `.jsonl` is not one of them.
- **No sender's hash:** `SHA256SUMS` gives each file's hash as filed.
- **Personal details:** `tools/redact.py` replaced 74 home-folder paths in `log.txt` and nothing in the history. Checked against the owner's names list, no name.

## What it adds to the census

1. **Each census disc was a fresh load.** For each disc after the first, the log has the drive report the tray open, `disc removed`, then `disc inserted … auto-rescanning`, 32 s to 2 minutes 5 s before that disc's census session began. The first disc was in the drive when the app started.
2. **The three box-set discs are media 1, 3 and 4 of 4** of *Roots Music: An American Journey*, by MusicBrainz's disc-ID match. The one that drew 14x is medium 3, read between media 1 and 4, which drew 40x.
3. **Platterpus's own comparison says the cap changed between runs:** at 19:56:10Z, *"CHANGED BETWEEN RUNS: 40.0x when last probed"*, and at 19:58:05Z the change back to 40.0x.
4. **The drive's SATA link at every probe (HW-24):** all six history lines give `port` `ata2`, `sata_spd` `1.5 Gbps`, `xfer_mode` `XFER_UDMA_5` and `spdn_cnt` `0`: the kernel had stepped the link's speed down no times since it came up. All six give one `boot_id`, so no reboot fell between them.

## What it does not establish

- **What sets the cap.** A fresh load came before every probe but the first, at 40x and at 14x alike, so this shows the cap can change at a load. It does not show that a load sets it, or why medium 3 drew 14x.

## Questions, gaps and next time

**Questioned:** none beyond the census README's.

**Possibly missing:** none.

**To add next time:** the drive-speed history in every bundle (Platterpus's), since it carries the SATA link and the boot at every probe, which no transcript does.

**More than we asked:** the app log's MusicBrainz medium numbers, which name the box-set discs.
