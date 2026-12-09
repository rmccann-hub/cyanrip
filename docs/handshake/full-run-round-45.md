# Round 45's Full acceptance run: everything it can test, and what no run can

**A request, not a lap.** Our owner, 2026-12-05: *"make the full acceptance run
test for everything it can. if there are other things you need then spell them
out and why the full acceptance run will not do it"*. The rig and its scripts
are Platterpus's (`OWNERSHIP.md` §3), so this names what their Full acceptance run already
tests, what it could test and does not yet, what waits on a cyanrip build, and
what no run can do. Our round 45 opening lap asks for section 2 and carries
section 3; under our owner's rule of 2026-12-05 that lap carries all of it at
once.

**Read at** `platterpus@c051cb1bddab32d5bbf48190af6056eba7aaa661`, their
`main`, which is newer than their release 0.7.133 (`v0.7.133` at
`ca2576751976e3c6e1a77ccfa12d6c14c5341fc0`). The new Full acceptance run is on `main` only,
so it reaches the rig with their next release. Line numbers below are in
`src/platterpus/rig_scripts/fullacceptance.txt` at that commit.

## 1. Already in their new Full acceptance run

Their owner's word of 2026-12-04, *"Everything, one run"* (their R260), and our
`run-additions-round-44.md` (their R265) are built. A Full acceptance run is 14 to 23 hours
plus disc swaps (lines 9 to 37), and everything before the first swap runs
unattended:

- **The reference disc, as before:** identity, settings, refusals, dialogs, the
  whole-disc rips, verification, the overwrite prompt, the app's cancel, the
  derived formats, the secure re-read, the offset finder, the cache probe,
  `-H` de-emphasis, the timed and paired rips (P5, P6), and five whole-disc rips
  in a row (R, line 2014).
- **Heat and cold (T1, T2 in part):** thirty idle minutes, then tracks 3 and 5
  alone with `--read-c2` (R1, line 1966); the same after R's five rips (R2,
  line 2098). The drive's own standby timer stops it in the thirty minutes.
- **Drive mode, early against late** (W1 to W3, line 2122).
- **Drive speed, `drivespeed.txt` cut in** (Y1 to Y7, line 2267): no speed,
  `-S 4`, `-S 24`, `-S 48` above the declared 40x (HW-9), no speed after, and
  track 5 at `-Z 4 -r 12`.
- **The speed ends (S1, S2):** track 3 at `-S 1` and at `-S 40` (Y8, line 2579).
- **The read-speed cap, `drivecap.txt` cut in** (X1 to X7, line 2412): the cap
  idle, after `cd-paranoia -A`, tracks 3 and 5 alone, a rip killed 30 s in,
  three tray cycles, the kernel's log, and the tray asked to open under a live
  lock, with the drive's own button (X7, line 2538, which acts only over a lock
  that holds).
- **The damaged disc, `drivecapdamaged.txt` cut in** (Z1 to Z6, line 2796): the
  run opens the tray and waits up to 12 hours; an empty tray closed first; track
  17 at `-P 0` (HW-8, line 2831); one SIGTERM 60 s into track 18, timed (HW-22,
  line 2848); the log it left; the cap and the kernel's log after.
- **The Disc census:** every other disc, up to 20, one at a time (Z7, line 2905).
- **PP-13:** the console closed while a rip reads (Z9, line 2944).
- **The restarts, by hand after the run:** the console tells the owner to
  suspend, restart and power off, each followed by a Disc census (line 2799).

## 2. What a script could test, and theirs does not yet: asked of Platterpus

Each is a few minutes to an hour, and none needs a new cyanrip build.

| # | Step | Settles or informs | Why it matters |
|---|---|---|---|
| K1 | `--read-c2` on Z3's `-P 0` rip of track 17 (line 2831 sends none) | HW-1, HW-8 | C2 pointers mean most on a damaged disc; every C2 read so far is on the reference disc |
| K2 | One damaged track at default paranoia with `--read-c2 --diagnostics -Z 2` | HW-1, HW-3 | Whether the flagged bytes fall where paranoia's errors and the re-reads disagree, and whether the drive refuses C2 mid-track |
| W | One damaged track with `--stall-secs 2` | HW-22 | How long the drive spends on one bad spot, which a SIGTERM's wait depends on |
| I1 | One SIGTERM in the first seconds, while `Opening drive...` | the stop's log | Each phase writes a different part of the log; only a stop mid-read has been run |
| I2 | One SIGTERM after a track's read, during the AccurateRip lookup or the encoder | the stop's log | The same; whether the log still ends signed (`-Y`) |
| I3 | One SIGTERM during a `-Z 2` re-read of track 3 | the stop's log | The same, for the re-read's own record |
| Q | A `cyanrip -I` on the drive while a one-track rip reads | HW-20 | How the second program fails, and whether the first is disturbed |
| O | A one-track rip twice into one folder: the second exits 64 and writes nothing; a third with `--overwrite-existing` replaces the files | our round 44 lap 3 S33 | cyanrip's own refusal has never run on a drive; section H tests the app's own prompt, not cyanrip's refusal |
| T3 | After R2, 60 minutes awake with nothing reading, then a probe and tracks 3 and 5 | HW-12, HW-25 | Whether cooling raises the cap with no sleep and no reset; R1's thirty minutes follow the run's earlier rips, and nothing follows R2's heat |
| T4 | A cache probe at R2's end | HW-12 | Whether the cache's measured behaviour changes with heat; P runs once, hours before the heat soak |
| A | Alternate discs in the census: another disc, the reference disc, the other again, the reference again, a probe each time | HW-12, HW-25 | On 2026-12-04 the cap moved between discs minutes apart, and the reference disc drew 40x after other discs had been in. On 2026-12-05 it held 14x through reloads of the reference disc alone, and through a suspend, a reboot and a power-off |
| B | One bundle per test, census included, carrying the app log and the drive-speed history, in one folder | US-58 | Our owner's word of 2026-12-05. Twice the history began afresh between tests, which cost a comparison |

## 3. What waits on a cyanrip build: `.38`, round 45

A run tests only what the binary does. These need `.38`, agreed in round 45's
laps and released before the run:

- **A tray lock that holds (HW-26).** `.37`'s lock is refused on the rig in
  every rip. Until it holds, X7 and the tray steps record "not measured", and
  L1 to L5 of `run-additions-round-44.md` cannot run: the button refused while
  held, the lock released on every exit, and the recovery after a SIGKILL
  (`eject`, then `sg_prevent --allow`, then a power-off).
- **The ATIP under `-I` (their round 44 lap 8 S10).** It would say whether the
  census's disc 4 is a CD-R, which `Recordable:` calls `no` (HW-5). Until then,
  only a separate read-only tool such as `cdrdao disk-info` can, which the rig
  may not have.
- **The six measurements of their lap 8 S17**, and the drive's temperature
  page if it answers LOG SENSE, which their R2 comment asks of us.

## 4. What no run can do, and why

| Item | Why a run cannot | Who, and when |
|---|---|---|
| The suspend, reboot and power-off | The app and the run end when the PC sleeps or restarts | Done by hand on 2026-12-05 (`docs/rig-2026-12-05b-census-restarts/`): the cap stayed at 14x. Repeat only if the cap moves again |
| A cold drive (T1: 8 hours idle) | A run can only wait; R1's thirty minutes stop the drive, they do not cool it overnight | Our owner starts the run first thing in the day, after the drive sat idle all night |
| CD-TEXT, an MCN, pre-emphasis, a data track or Enhanced CD, a track 1 that starts after LSN 0 | None of the discs our owner has carries them (the census of 2026-12-04) | Closed as not testable here; reopened if our owner finds such a disc, which the census then reads |
| The SATA cable, port and power connector (HW-24) | Physical | Our owner, once, with the PC off |
| Pulling the disc or pressing eject mid-read without a lock (D) | Our owner's rule of 2026-11-04 keeps the disc untouched during a run | Only if our owner wants it, by hand, last |
| A second drive, or a second PC and distribution | Hardware the rig does not have | Our owner, if one is ever available |
| Filing upstream items 24 to 39 (OW-8); the names file on the rip PC (OW-9) | Our owner's own acts | Our owner |

## 5. Order

1. Round 44 closes on the runs it named: Read-speed cap on the damaged disc and
   Drive speed, on `.37` through 0.7.133, which need nothing new.
2. Round 45 opens: our lap asks for section 2 and proposes section 3.
3. `.38` is built and published on beta; Platterpus releases the version that
   reads it, with this Full acceptance run.
4. Our owner runs it once, overnight, swapping discs when asked, then the
   restarts only if wanted, and sends the one file.
