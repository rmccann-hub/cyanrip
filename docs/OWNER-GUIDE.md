# Running a test on the rig and sending the results

**For our owner, at the rig PC** (the Pioneer BDR-209D, with Platterpus
installed). Anything a session asks of our owner comes as numbered steps
(`CLAUDE.md`); these are the standing ones, so a session can point here instead
of writing them again. **Everything a test leaves goes into one file**, which
is our owner's word of 2026-12-05 (`OPEN-ITEMS.md` US-58).

## Once: install the gather script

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
2. In Platterpus, open **Tools → Advanced → Run tests…**, choose the test on
   the **Pre-built and yours** tab, and click **Run**.
3. Leave the disc alone unless the console asks you to change it, and leave the
   PC awake. The app holds off sleep and the screen lock while a test runs.
4. Follow any line in the console that starts with `>>>`: it is the test
   asking you to do something by hand.
5. Wait for **DONE**, or for the window saying the run stopped early.
6. Open a terminal and run `~/platterpus-gather.sh`. It lists each test
   session it found and what it took from it: the test's bundle, or, for a
   test that makes none, its text files.
7. It prints `UPLOAD THIS ONE FILE:` and a path under `~/platterpus-send/`,
   and opens that folder. Upload that file to the cyanrip session and to the
   Platterpus session.
8. Beside the upload, write a line or two: which discs went in, anything you
   did by hand, and anything odd you saw or heard. A session cannot know what
   happened at the PC unless you say.

**Never move or delete** `~/.local/share/platterpus/log.txt` or
`~/.local/share/platterpus/drive-speed-history.jsonl`. Step 6 copies them.

**A session may also ask you to run one read-only command** and paste what it
prints, such as `cdrdao disk-info --device /dev/sr0` to read a disc's ATIP
(`OPEN-ITEMS.md` HW-5). It always says what the command reads and that it
writes nothing.

## Round 44's two tests are in round 45's run

Round 44 closed on 2026-12-07. The two tests it still needed, the read-speed
cap on the damaged disc and Drive speed, were carried to round 45's Full
acceptance run on our owner's word of 2026-12-05, *"Carry both to round 45
(Recommended)"* (`OPEN-ITEMS.md` HW-9; `handshake/STATUS.md`, *Rounds*), so
neither needs a run of its own.

## The Full acceptance run, from round 45

Platterpus's 0.7.134, released 2026-12-07, folds both into one Full acceptance
run. Its in-app help puts the run at about 16 to 25 hours at this rig's
recorded speed, 17 to 27 while a newer cyanrip build is being tested, plus the
time you take to swap discs and the damaged disc's hard tracks. It runs
unattended until it asks for the damaged disc and then for each other disc you
have (`docs/handshake/full-run-round-45.md`). Round 45's run is of `.38` with
their next release, 0.7.135, which also fixes the step that stopped 0.7.134's
run of 2026-12-08 before the damaged disc (`OPEN-ITEMS.md` US-59). The app
states its own estimate when a test starts. Start it first thing in the day,
after the drive has sat idle overnight, and leave it. When it ends, run step 6
above once.

## When something goes wrong

- **The test stopped early, or the window was closed by mistake:** run step 6
  anyway and say what happened when you upload. A stopped test still teaches
  something.
- **The gather script says 0 test sessions:** it packs only sessions started
  since it last ran. Run the test first, then the script.
- **No `~/platterpus-send` folder opened:** the file is still there; the path
  is the line the script printed.

## Sources

What this guide says about Platterpus is read from their release 0.7.133,
`platterpus@ca2576751976e3c6e1a77ccfa12d6c14c5341fc0`:
- **Tools → Advanced → Run tests…, the *Pre-built and yours* tab, one session
  folder under `~/platterpus-rig/`, the sleep hold:** their in-app help,
  `src/platterpus/help_content.py:531` to `:548`.
- **The app log and its folder:** `src/platterpus/paths.py:57` and `:58`.
- **The drive-speed history:** `src/platterpus/drive_speed_compare.py:37`.
- **A test's bundle name, `platterpusbundle<stamp>.tar.gz`:**
  `src/platterpus/evidence_bundle.py:197`.
- **The `>>>` lines:** the steps a test asks of you by hand, as in
  `src/platterpus/rig_scripts/drivecap.txt`.

What it says of the Full acceptance run's length is read from their release
0.7.134, `platterpus@4faaa0e1b3b98e02807d7189c6fcb0b409376be2`: their in-app
help, `src/platterpus/help_content.py:672` to `:676`.
