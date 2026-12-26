# Drive tests 2026-12-26b: what the drive's Quiet Mode does to its read-speed state

**What this is.** Six logs of tests our owner ran on the BDR-209D (firmware 1.51) on 2026-12-26, from 14:58:43Z to 15:28:58Z, with a Python script of their own that sends the drive's commands itself. Neither cyanrip nor Platterpus is in them. They say what sets the state our records call the read-speed cap, 14x or 40x (HW-25): the drive's Quiet Mode when a disc is loaded.

**Where it comes from.** Our owner uploaded a reference document they had written with another session, `BDR-209D-complete-reference.md`, sha256 `65dad3eda0b0daf56f263d6a70953d7bb603086b0ab09a302cbd19cfed4b813e`, 96,402 bytes. Its appendices A to F are these logs. On their word of the same day only those are filed, each copied out of the document byte for byte. **They are the document's copies, not the script's own files.** The rest is not filed: parts of it were read out of Pioneer's settings app, and its script changes a drive setting.

| File | What it is |
|---|---|
| `a-read-152858z.txt` | Every read-only reply the drive gives |
| `b-mode-with-a-disc-in-145843z.txt` | Each mode set with a disc already loaded |
| `c-reloads-151543z.txt` | 13 reloads in four modes, then speed commands |
| `d-before-the-power-cut-152145z.txt`, `e-after-the-power-cut-152802z.txt` | An unsaved mode across a power cut |
| `f-saving-152818z.txt` | A mode saved, then the old one saved back |

**Checks.** `SHA256SUMS` is ours, made when they were copied. The drive's serial is masked in the document, and the serial our owner's own records hold is not in it. No home path, hostname or name is in the logs. The disc is not named; it is a pressed audio CD with 14 tracks.

## What it establishes

1. **The mode in force at a load chose the state in 14 of 14 loads.** 13 reloads in `c` and the cold start in `e`:

   | Mode at the load | Loads | Declared |
   |---|---|---|
   | Quiet | 5 | 40x in all 5 |
   | Persistent Quiet | 3 | 40x in all 3 |
   | Performance | 3 | 14x in all 3 |
   | Standard, Quiet Mode off | 3 | 14x in all 3 |

   Each was read within about a second of the disc being ready. The order was fixed, not random.
2. **The declared speed is not the speed.** Declaring 40x, the drive read the disc's outer edge at 8.6x; declaring 14x, the same place at 13.0x. A plain forward read, five seconds at a time, not a rip.
3. **Changing the mode with a disc already in changed nothing.** All four modes read 6.2x inside and 13.0x outside (`b`). It takes a load.
4. **The mode can be set without saving it.** An unsaved mode lasts through a reload and is forgotten at a power cut (`c`, `d`, `e`). Setting it needs the device open for writing and not root. `f` shows that saving works too, and saves Quiet back.
5. **Asking for 4x or 40x with SET CD SPEED changed nothing,** which agrees with every `-S` run on file. After the drive's best speed was asked for, the state went from 40x to 14x; the reads just before had already slowed from 8.6x to 6.5x, so the command is not shown to be the cause.
6. **The drive ended as it began:** Quiet now and Quiet saved, its settings page the same 256 bytes.

## What it does not say

- **Why our filed runs read 14x so often.** Every reply to `--read-vendor-settings` on file, 216 of them, says Quiet, now and saved, yet most of the runs declare 14x. Some of them read it well after the load, X5's probes two minutes after, and the state is known to fall while a disc is in: of the 2,115 filed records that hold it at both ends, 4 fell from 40x to 14x and none rose. When and why it falls is not known.
- **That a rip can use this.** Track 3 of the reference disc reads right far more often at 14x and track 5 almost only at 40x (`docs/KNOWN-ISSUES.md`). Nobody has yet ripped them with the state chosen: `tools/speed-state-test.py` is for that.
- **Anything about another drive,** or another disc in this one.
