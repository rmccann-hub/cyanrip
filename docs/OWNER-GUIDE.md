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

3. Check it is there: `ls -l ~/platterpus-gather.sh` shows one file.

The script only copies. It never moves or deletes the app's log or its
drive-speed history, so the history keeps building from test to test, which is
how Platterpus compares one test's read-speed cap with the last.

## Each test

1. Put in the disc the test names. Most tests use the **reference disc**, The
   Police, *Every Breath You Take: The Classics*. The damaged disc is the
   18-track one.
2. In Platterpus, open **Run tests…**, choose the test on the **Pre-built**
   tab, and click **Run**.
3. Leave the disc alone unless the console asks you to change it, and leave the
   PC awake. The app holds off sleep and the screen lock while a test runs.
4. Follow any line in the console that starts with `>>>`: it is the test
   asking you to do something by hand.
5. Wait for **DONE**, or for the window saying the run stopped early.
6. Open a terminal and run `~/platterpus-gather.sh`.
7. It prints `UPLOAD THIS ONE FILE:` and a path under `~/platterpus-send/`,
   and opens that folder. Upload that file to the cyanrip session and to the
   Platterpus session.

**Never move or delete** `~/.local/share/platterpus/log.txt` or
`~/.local/share/platterpus/drive-speed-history.jsonl`. Step 6 copies them.

## The tests round 44 still needs

| Test | Disc | Time | By hand |
|---|---|---|---|
| Drive cap, damaged disc | the damaged disc | 30 minutes to 2 hours | Nothing: it stops its own track 18 rip 60 seconds in |
| Drive speed | the reference disc | 40 to 60 minutes | Nothing |

The app states its own estimate when a test starts. Platterpus's `main`, for
their next release, calls the drive cap the *read-speed cap*.

## The Full run, from round 45

Platterpus's `main`, for their next release, folds every test above into one
Full run: about 14
to 23 hours, unattended until it asks for the damaged disc and then for each
other disc you have (`docs/handshake/full-run-round-45.md`). Start it first
thing in the day, after the drive has sat idle overnight, and leave it. When it
ends, run step 6 above once.

## When something goes wrong

- **The test stopped early, or the window was closed by mistake:** run step 6
  anyway and say what happened when you upload. A stopped test still teaches
  something.
- **The gather script says 0 test sessions:** it packs only sessions started
  since it last ran. Run the test first, then the script.
- **No `~/platterpus-send` folder opened:** the file is still there; the path
  is the line the script printed.
