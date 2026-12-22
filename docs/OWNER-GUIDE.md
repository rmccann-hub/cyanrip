# Running a test on the rig and sending the results

**For our owner, at the rig PC** (the Pioneer BDR-209D, with Platterpus
installed). Anything a session asks of our owner comes as numbered steps
(`CLAUDE.md`); these are the standing ones, so a session can point here instead
of writing them again. **Everything a test leaves goes into one file**, which
is our owner's word of 2026-12-05 (`OPEN-ITEMS.md` US-58). Since Platterpus
0.7.135 the app makes that file itself, the test's **bundle**, in
`~/platterpus-rig/bundles/`, carrying the app's log and its drive-speed history.
The gather script below is for a test that leaves no bundle.

## Once: install the gather script, for a test that leaves no bundle

1. Open a terminal.
2. Run:

       curl -fsSL https://raw.githubusercontent.com/rmccann-hub/cyanrip/platterpus-fork/tools/platterpus-gather.sh -o ~/platterpus-gather.sh && chmod +x ~/platterpus-gather.sh

3. Check it is the script this guide describes:

       echo "3508911522eae3e17d6484504214b78ed20fa2801caab2037458624d349a4c72  $HOME/platterpus-gather.sh" | sha256sum -c

   It prints `OK`. If it prints `FAILED`, do not run it; say so to the
   session, which gives you the right one.

The script only copies. It never moves or deletes the app's log or its
drive-speed history, so the history keeps building from test to test, which is
how Platterpus compares one test's read-speed cap with the last.

## Before a test: check the builds

1. In a terminal, run `~/.local/bin/cyanrip --version`.
2. It prints a `cyanrip` version with `+platterpus.` in it. Give it to the
   session if the session asked for a particular build; a test on the wrong
   build is a test of the wrong thing.

## Each test

1. Put in the disc the test names. Most tests use the **reference disc**, The
   Police, *Every Breath You Take: The Classics*. The damaged disc is the
   18-track one.
2. In Platterpus, open **Tools → Run tests…**, choose the test, and click
   **Run**.
3. Leave the disc alone unless the console asks you to change it, and leave the
   PC awake. The app holds off sleep and the screen lock while a test runs.
4. Follow any line in the console that starts with `>>>`: it is the test
   asking you to do something by hand. When it asks you to press the eject
   button on the front of the drive, press it once, then click **I pressed the
   eject button** in the console, which may sit behind other windows. Say in
   step 8 whether the tray opened.
5. Wait for **DONE**, or for the window saying the run stopped early.
6. Open the test's bundle folder: in Platterpus, **Help → Report a problem →
   Open the folder of files to send** opens `~/platterpus-rig/bundles/`. The
   newest file there, named for the test and the time it started (for example
   `platterpusFull20261219t130318z.tar.gz`), is this test's bundle.
7. Upload that one file to the cyanrip session and to the Platterpus session.
   If the test left no bundle, run `~/platterpus-gather.sh` instead: it prints
   `UPLOAD THIS ONE FILE:` and a path under `~/platterpus-send/`, and opens that
   folder; upload that file.
8. Beside the upload, write a line or two: which discs went in, anything you
   did by hand, and anything odd you saw or heard. A session cannot know what
   happened at the PC unless you say.

**Never move or delete** `~/.local/share/platterpus/log.txt` or
`~/.local/share/platterpus/drive-speed-history.jsonl`. The bundle copies them.

**A session may also ask you to run one read-only command** and paste what it
prints, such as `cdrdao disk-info --device /dev/sr0` to read a disc's ATIP
(`OPEN-ITEMS.md` HW-5). It always says what the command reads and that it
writes nothing.

## The Full acceptance run, then *Close the console*

The run round 46 closes on is Platterpus's whole **Full acceptance** test. Its
in-app help puts it at about 14 to 23 hours at this rig's recorded speed, 15 to
24 while a newer cyanrip build is being tested, plus the time you take to swap
discs. The run of 2026-12-19 took 14 h 34 min (`docs/rig-2026-12-19-b01dfff/`).
It asks for discs only near its start: each disc of the census, a disc
MusicBrainz does not know, and the damaged disc. Under Platterpus 0.7.138 a disc
the census has read cannot serve again, so the unknown-disc parts need a second
such disc; from 0.7.139 one disc fills every part it can, so the census's CD-R
serves. One
later step, after the damaged disc's tests, asks you to press the eject button; nothing
is lost if nobody does. It ends by itself. Start it first thing in the day, after the drive has sat
idle overnight, and leave it.

Then, with the reference disc still in, run **Close the console mid-rip** from
the same list. It takes about two minutes: when it asks, close the script
console with its own close button. It is its own test since Platterpus 0.7.138,
because closing the console ends a run. Each of the two leaves its own bundle;
upload both. *Full acceptance, one disc* ends with the same step, but some 12
hours in, and with nobody at the console it finishes the rip and logs `PP-13
NOT RUN`, as it did on 2026-12-18 and 2026-12-22. For round 46, run only the
two-minute test.

## When something goes wrong

- **The test stopped early, or the window was closed by mistake:** run step 6
  anyway and say what happened when you upload. A stopped test still teaches
  something.
- **The gather script says 0 test sessions:** it packs only sessions started
  since it last ran. Run the test first, then the script.
- **No `~/platterpus-send` folder opened:** the file is still there; the path
  is the line the script printed.

## Sources

What this guide says about Platterpus is read from their release 0.7.138,
`platterpus@5c5deb5c4c4d33b11b8094db06535747bb63e14f`:
- **Tools → Run tests…, the session folder under `~/platterpus-rig/`, the
  sleep hold, and the one bundle in `~/platterpus-rig/bundles/`:** their
  in-app help, `src/platterpus/help_content.py:786` to `:792`, and the folder's
  name, `src/platterpus/paths.py:118`.
- **Help → Report a problem → Open the folder of files to send, and each bundle
  carrying the app log:** `src/platterpus/help_content.py:753` to `:758`.
- **The Full acceptance run's length:** `src/platterpus/help_content.py:828`
  to `:832`.
- **Close the console mid-rip:** `src/platterpus/rig_scripts/blocks/closeconsolestart.txt:5`
  to `:11`.
- **The eject-button step and its *I pressed the eject button*:**
  `src/platterpus/uiscript/locked_eject.py:74` to `:79`.
- **The `>>>` lines:** the steps a test asks of you by hand, as in
  `src/platterpus/rig_scripts/drivecap.txt`.
