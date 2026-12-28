# Running a test on the rig and sending the results

**For our owner, at the rig PC** (the Pioneer BDR-209D, with Platterpus
installed). Anything a session asks of our owner comes as numbered steps
(`CLAUDE.md`); these are the standing ones, so a session can point here instead
of writing them again. **Everything a test leaves goes into one file**, which
is our owner's word of 2026-12-05. Since Platterpus
0.7.135 the app makes that file itself, the test's **bundle**, in
`~/Downloads/output-platterpus/bundles/`, carrying the app's log and its drive-speed history.
The gather script below is for a test that leaves no bundle.

## Once: install the gather script, for a test that leaves no bundle

1. Open a terminal.
2. Run:

       mkdir -p ~/Downloads/output-platterpus && curl -fsSL https://raw.githubusercontent.com/rmccann-hub/cyanrip/platterpus-fork/tools/platterpus-gather.sh -o ~/Downloads/output-platterpus/platterpus-gather.sh && chmod +x ~/Downloads/output-platterpus/platterpus-gather.sh

3. Check it is the script this guide describes:

       echo "68696c4fab8404a7cbd2c65941455e37756ecd176a78a867826a94e694b3eea1  $HOME/Downloads/output-platterpus/platterpus-gather.sh" | sha256sum -c

   It prints `OK`. If it prints `FAILED`, do not run it; say so to the
   session, which gives you the right one.

The script only copies. It never moves or deletes the app's log or its
drive-speed history, so the history keeps building from test to test, which is
how Platterpus compares one test's read-speed cap with the last.

## Before a test: get the right pair

1. In Platterpus, open **Help → Check for updates…** and install what it offers.
   Do it on the day: a Full acceptance run stops in its first seconds when a
   newer release of either program is out.
2. Open **Settings → Change cyanrip build…**. The build the test needs is already
   selected. Click **Install**. While a round is open it is marked as a build
   under test, which is what the run is for.
3. Check it with **Help → About Platterpus…**: its *Installed* line and its
   *Build under test* line show the same commit. If a session asks for the
   version, `~/.local/bin/cyanrip --version` in a terminal prints it.

## Each test

1. Put in the disc the test names. Most tests use the **reference disc**, The
   Police, *Every Breath You Take: The Classics*. The damaged disc is the
   18-track one.
2. Open Platterpus and **wait until it knows the disc**. If *Pick a MusicBrainz
   release* opens, choose the album and click **Pick this release**; any row
   will do, since the test picks again for itself. Go on once the track titles
   are listed. A test started before that lost the disc and stopped on
   2026-12-25, 11 minutes in (`docs/rig-2026-12-25-9559c6f/`); from Platterpus
   0.7.142 the test waits for the disc by itself.
3. Open **Tools → Run tests…**, choose the test, and click **Run**.
4. Leave the disc alone unless the console asks you to change it, and leave the
   PC awake. The app holds off sleep and the screen lock while a test runs.
   Leave the test's folder, `tests/` in `~/Downloads/output-platterpus/`, alone
   too, until step 8 is done: on 2026-12-26 it went to the Trash with four hours left to read, and
   the test could not write its own report (`docs/rig-2026-12-25b-9559c6f/`).
   From Platterpus 0.7.142 a test whose folder goes says so and makes it again.
5. Follow any line in the console that starts with `>>>`: it is the test
   asking you to do something by hand. When it asks you to press the eject
   button on the front of the drive, press it once, then click **I pressed the
   eject button** in the console, which may sit behind other windows. Say in
   step 9 whether the tray opened.
6. Wait for **DONE**, or for the window saying the run stopped early.
7. Open the test's bundle folder: in Platterpus, **Help → Report a problem →
   Open the folder of files to send** opens `~/Downloads/output-platterpus/bundles/`. The
   newest file there, named for the test and the time it started (for example
   `platterpusFull20261219t130318z.tar.gz`), is this test's bundle.
8. Upload that one file to the cyanrip session and to the Platterpus session.
   If the test left no bundle, run
   `~/Downloads/output-platterpus/platterpus-gather.sh` instead: it prints
   `UPLOAD THIS ONE FILE:` and a path in that same `bundles` folder, and opens
   the folder; upload that file.
9. Beside the upload, write a line or two: which discs went in, anything you
   did by hand, and anything odd you saw or heard. A session cannot know what
   happened at the PC unless you say.

**Never move or delete** `~/Downloads/output-platterpus/logs/`: the app's log and its
drive-speed history are there from 0.7.143, which moves them the first time it
starts. The bundle copies them.

**A session may also ask you to run one read-only command** and paste what it
prints, such as `cdrdao disk-info --device /dev/sr0` to read a disc's ATIP. It
always says what the command reads and that it
writes nothing.

## Round 48's short test

**Run this one first.** It takes about 35 minutes, and asks for the two things
`.41` has not yet shown a drive: the eject button pressed under a rip (HW-34), and
the CD-R whose track 2 leaves two sectors undecided (HW-33). It is Platterpus's
[`round48short.txt`](https://github.com/rmccann-hub/Platterpus/blob/main/docs/rig-scripts/round48short.txt),
and Platterpus's page on it is
[here](https://github.com/rmccann-hub/Platterpus/blob/main/docs/rig-session.md).

1. Put in a CD MusicBrainz knows, with five tracks or more. The reference disc will do.
2. In Platterpus choose **Tools → Run tests… → Script file**, then the file, then **Run**.
3. Within five minutes it asks you to press the drive's eject button. Press it
   once, then click **I pressed the eject button**. If the tray opens, leave it
   open: the test closes it.
4. When it asks for a disc, put in your home-burned CD-R. That is the last change.
5. When it ends, upload the bundle from `~/Downloads/output-platterpus/bundles/`.

It may end without showing the two sectors, since the disc leaves them in about
one look of six. That is not a fault. It is not the Full acceptance run, and
whether it can stand in for it is for both sides to agree in a lap.

## The Full acceptance run

Platterpus's whole **Full acceptance** test is the run a round closes on.

**Choose *Full acceptance*, not *Full acceptance, one disc*.** The second is the
part on the disc you start with, about 12 hours, and its report says it is not
evidence, so no round closes on it. It is still filed and read, as the runs of
2026-12-10, 12-18, 12-22, 12-23 and 12-27 were. Run it only when a session asks for it.

Round 47's was the run of 2026-12-25 to 26, which took 18 h 40 min on Platterpus
0.7.141, over five discs (`docs/rig-2026-12-25b-9559c6f/`). **Round 48 closes on the
next one, and it can start:** it is of cyanrip `.41` with Platterpus 0.7.143, both
released on 2026-12-27. For that run
have the CD-R of your own recordings that MusicBrainz does not know among the
discs (`OPEN-ITEMS.md` HW-33), and please press the eject button when the test
asks (HW-34).

0.7.143's in-app help puts it at about **5 to 17 hours** at this rig's recorded
speed with every kind of disc, says the rig's last four runs on one disc
alone took 11½ to 12½ hours, and adds about an hour while a newer cyanrip build is
being tested, plus the time you take to change discs and the damaged disc's
reads. Start it first thing in the day, after the drive has sat idle overnight.

**Your turns come first.** Stay for its first hour or two:

1. Put in the reference disc, open Platterpus, answer the album window and wait
   for the track titles. Only then start **Full acceptance**, as in *Each test*.
2. About two minutes in, the tray opens and the test window says what the run
   still wants: a disc MusicBrainz does not know, a CD-R you burned, a scratched
   or damaged disc, and two discs from the same set. Put in any disc you have,
   one at a time, in any order. One disc can fill several of these, so a CD-R of
   your own recordings is both of the first two.
3. For a scratched or damaged disc, click **This disc is damaged** in the test
   window before you close the tray on it.
4. When you have no more discs, close the tray with no disc in it. What is still
   wanted is declined, not failed.
5. Put the reference disc back when the run asks for it. That is your last disc
   change.
6. A few minutes later it may ask you to press the drive's eject button once.
   Press it, then click **I pressed the eject button**. **If the tray opens,
   leave it open:** the test looks for that, and closes it itself. Nothing in the
   run is lost if nobody presses it, but round 48 needs the press. The tray did open on 2026-12-26, and the log
   said the lock was not held (`docs/rig-2026-12-26-9559c6f/`).

Then leave it. It ends by itself, and leaves one bundle.

**Close the console mid-rip** is a separate test of about two minutes, in the
same list, with the reference disc in: when it asks, close the script console
with its own close button (the X), not Esc. Round 46 needed it, and it ran on
2026-12-22 (`docs/rig-2026-12-22b-console/`). *Full acceptance, one disc* ends
with the same step, some 12 hours in, and with nobody there it finishes the rip
and logs `PP-13 NOT RUN`, as it did on 2026-12-18, 12-22, 12-23 and 12-27. Round 48
has not asked for it. When a session asks for this step, run the two-minute test.

## Where test files go

In one folder, `~/Downloads/output-platterpus/`, for both programs: your words of
2026-12-26. `bundles/` holds the files to send, `tests/` one folder for each test,
and `logs/` Platterpus's log and its histories. Anything a session gives you to run
writes there too, and nowhere else. If your desktop calls Downloads something else,
both programs follow the desktop.

**If you installed the gather script before 2026-12-27,** install it again by the
steps at the top. The new one reads from the old folder when it last ran, so nothing
is packed twice. What older versions left is listed for you to throw away in
Platterpus, **Tools → Clean up old files…**: `~/platterpus-rig`, `~/platterpus-send`,
`~/platterpus-gather.sh`, and `output-gather` and the other `output-` folders in
Downloads.

## When something goes wrong

- **The test stopped early, or the window was closed by mistake:** run step 7
  anyway and say what happened when you upload. A stopped test still teaches
  something.
- **The gather script says 0 test sessions:** it packs only sessions started
  since it last ran. Run the test first, then the script.
- **No folder opened:** the file is still there; the path
  is the line the script printed.

## Sources

What this guide says about Platterpus is read from their release 0.7.143,
`platterpus@fee762fc986fe38054a10224326b6022cd7c4564`:
- **Getting the right pair:** `src/platterpus/rig_scripts/fullacceptance.txt:103`
  to `:114`,
  and the stop on an older pair, `src/platterpus/rig_scripts/fullacceptance.txt:402`
  to `:414`.
- **Tools → Run tests…, the sleep hold, the test's own folder and the one bundle:**
  their in-app help, `src/platterpus/help_content.py:831`
  to `:842`, and
  the folders, `src/platterpus/paths.py:170` and `:171`.
- **Help → Report a problem → Open the folder of files to send, and each bundle
  carrying the app log:** `src/platterpus/help_content.py:794`
  to `:799`.
- **The one folder, and Tools → Clean up old files…:** `src/platterpus/help_content.py:659`
  to `:677`.
- **The Full acceptance run's length, its disc needs and the order of your
  turns, and what the one-disc run is:** `src/platterpus/help_content.py:853`
  to `:889`.
- **Close the console mid-rip:** `src/platterpus/rig_scripts/blocks/closeconsolestart.txt:5`
  to `:11`.
- **The album window, *Pick a MusicBrainz release*:** its title,
  `src/platterpus/ui/release_picker.py:95`, and *Pick this release*, from a
  picture of it in the bundle of 2026-12-25. That a test now waits for the disc:
  `src/platterpus/rig_scripts/fullacceptance.txt:600`
  to `:609`.
- **The eject-button step and its *I pressed the eject button*:**
  `src/platterpus/uiscript/locked_eject.py:124`, and a tray that opened
  being closed by the test, `src/platterpus/rig_scripts/fullacceptance.txt:986`
  to `:988`.
- **The `>>>` lines:** the steps a test asks of you by hand, as in
  `src/platterpus/rig_scripts/drivecap.txt`.
