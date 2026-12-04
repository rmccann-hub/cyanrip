# Round 44's run: what it does not yet test, asked of Platterpus

**A request, not a lap.** Our owner, 2026-12-04, before the run: *"if you have a full
acceptance test, you might as well make it count right? get every test, edge case,
cool down, heat up, speed low hi, locking, unlocking, everything that i cant think of
that are firmware, programming, or odd hardware edge cases"*. The rig and its
scripts are Platterpus's (`OWNERSHIP.md` §3; our round 44 lap 1 S16), so this
names what the run does not test yet and how each step would read, for
Platterpus to build in, or to say why not. It changes no close condition of round
44 (our lap 1 S37): what it finds is read in our lap 7, and only a defect in
`.37` that makes the pin unsafe stops a `GO`.

**Already in the run, and not repeated here** (Platterpus's lap 6 S10 to S12 and
their scripts at `platterpus@e271f4b1`): `drivecap.txt` C to J (drift, the cache
probe, tracks 3 and 5 alone with `--read-c2`, a SIGKILLed `--lock-tray` rip,
three tray cycles, the kernel log, the console closed mid-rip);
`drivecapdamaged.txt` (track 17 at `-P 0`, one SIGTERM through the app's Cancel);
`drivespeed.txt` (eighteen fixed-speed rips, `-S 48` included); the Disc census;
and, by hand, a suspend, a reboot and a cold power-off.

**Never sent, by any step below:** a write of any kind, MODE SELECT, a firmware
or vendor write command, or overread (`-O`, which "may freeze if unsupported by
drive" and ran on 2026-11-17). Pioneer's settings stay a read
(`--read-vendor-settings`, READ BUFFER).

## T. Heat and cold: the step that matters most

**Why.** The drive's own read cap was 40x from 2026-11-25 and 14x from
2026-12-01 (our lap 1 S13 to S15). Our lap 1 S15 read that as *errors lower it,
a reset restores it*: it fell after the damaged disc's 3.5-hour read and rose
across two deep sleeps. **Heat fits the same history**: a long read heats the
drive and a sleep cools it. Nothing in the run tells the two apart, and
`drivecap.txt` C's two probes five minutes apart are too short to see heat.
Tracks 3 and 5 read right far more often at 40x (HW-25), so the cause decides
which state the reference disc is ripped in.

**The drive's temperature cannot be read.** An optical drive reports no
temperature to the host, so time spinning is the measure, and the room's
temperature, if the owner notes it, is the only other one.

- **T1, cold, before anything else that day.** The drive idle for 8 hours or
  more, the PC **awake the whole time**, since a sleep is a reset, and
  `journalctl -k` showing no SATA reset since the last read. One probe
  (`cyanrip -I --read-vendor-settings --diagnostics …`), then track 3 alone and
  track 5 alone with `--read-c2 --diagnostics`, each followed by a probe. This
  records the cap, the read rate and both checksums cold.
- **T2, hot, from error-free reads.** The reference disc ripped whole, three or
  four times back to back, about an hour of continuous reading, with a probe
  between rips and nothing set (`-S` unset). Then tracks 3 and 5 alone, as in
  T1. If the cap falls with no read error, no `-S` and no reset, **heat lowers
  it**. If it holds, heat is ruled out as the trigger at this length.
- **T3, cooled, awake.** The disc left in, nothing reading, the PC kept awake
  (`systemd-inhibit --what=sleep sleep 3600`), for 60 minutes; then a probe and
  tracks 3 and 5. If the cap rises with no sleep and no reset, **cooling raises
  it**, and the reset reading of S15 loses its only support.
- **T4, the cache, cold and hot.** `cyanrip -I --cache-probe` in T1 and again at
  T2's end: does the measured cache behaviour change with heat?
- Each T step keeps the boot ID and `journalctl -k` since T1, so a reset in
  between is seen rather than assumed absent.

**Costs:** about three hours, most of it idle; T1 must be the day's first read.

## L. The tray lock, released on every path (HW-26)

**Read first (2026-12-04, after the Full run):** on the rig the lock was
refused in all 132 `.37` rips that asked for it, each logging that libcdio
returned "driver operation not permitted", with no sense data
(`docs/rig-2026-12-04-a815ed3/`, point 2; HW-26). Until a lock holds there,
L1 to L5, `drivecap.txt` F and G, and any step that asks the tray to open
under `--lock-tray` measure the refusal, and an eject request during such a
rip will most likely open the tray.

`drivecap.txt` F SIGKILLs a locked rip, and G records the tray afterwards. Not
yet tested: that the lock **holds** while held, and that every exit cyanrip
runs **releases** it.

- **L1, held.** During a `--lock-tray -I` probe, press the drive's eject button,
  and run `eject /dev/sr0` from another shell: each should be refused while the
  lock is held. Once the probe exits normally, `eject` opens the tray.
- **L2 to L4, released.** A `--lock-tray` rip of one track stopped by **one
  Ctrl-C** (stop after this read), by **two** (quit at once), and by **one
  SIGTERM**, each through the path that reaches the reader in the container
  (`drivecapdamaged.txt` E explains why a host-side signal does not). After each,
  `eject /dev/sr0` should open the tray. The `Tray lock:` line and the exit
  code go in the bundle.
- **L5, recovery after F's SIGKILL**, which leaves the lock set with nothing to
  release it. First, `eject /dev/sr0`, expected to be refused. Then one
  `cyanrip --lock-tray -I`, run to its end, which sends Prevent = 0 as it exits:
  does `eject` then work? If not, `sg_prevent --allow /dev/sr0` (sg3-utils,
  PREVENT ALLOW MEDIUM REMOVAL with Prevent = 0, not a write), and as a last
  resort a power-off. This is the step that tells an owner how to free a locked
  tray.

**Costs:** about 15 minutes.

## I. Stopping a rip in each phase

`drivecapdamaged.txt` E stops a damaged read once. Not yet tested: a stop in
the other phases, each of which writes a different part of the log.

- **I1**, one SIGTERM while `Opening drive…` (the first seconds).
- **I2**, while the AccurateRip lookup or the encoder runs, after a track's read.
- **I3**, during a `-Z 2` re-read of track 3.

Each records the exit code, `Rip completed:`, whether the log ends signed (`-Y`
on it), and which files are left. Without `--lock-tray`, so L's results stand
apart.

**Costs:** about 20 minutes.

## K. C2 pointers on real errors (HW-1)

`--read-c2` runs in `drivecap.txt` E and F and in all eighteen
`drivespeed.txt` rips, all on the reference disc, where the drive reports few C2
bits. **The damaged disc is where they mean something**, and
`drivecapdamaged.txt` D reads track 17 without them.

- **K1.** `drivecapdamaged.txt` D's `-P 0` rip of track 17, with
  `--read-c2 --diagnostics`.
- **K2.** One damaged track at default paranoia, with `--read-c2 --diagnostics`
  and `-Z 2`. This shows whether the flagged offsets in `c2_reads` fall where
  paranoia's error positions and the re-reads disagree, and whether the drive
  refuses any C2 read mid-track (`c2_refused_reads`).

**Costs:** about 30 to 60 minutes, set by the damage.

## S. The speed range's two ends

`drivespeed.txt` asks for 4x, 24x and 48x. On track 3 alone, also ask for:

- **S1, `-S 1`**, the slowest a request can be;
- **S2, `-S 40`**, the cap the drive declares at its best.

Round 38 found no set speed taking effect, so each costs a few minutes, and a
refusal costs seconds and is the answer. Both are read with the declared cap
before and after (`record-drive-speed`).

**Costs:** about 10 minutes.

## Q. A second program on the drive

While a throwaway one-track rip reads, one `cyanrip -I` on the same drive. This
shows how the second fails, and whether the first is disturbed (`Read stalls:`,
errors, its checksum).

**Costs:** about 10 minutes.

## W. The stall watchdog on the damaged disc (HW-22)

One damaged track with `--stall-secs 2`, so `Read stalls:` counts each read
past two seconds and names the longest, with its track and LSN. This shows how
long the drive spends on one bad spot, which HW-22's SIGTERM wait depends on.

**Costs:** about 10 to 30 minutes.

## O. The overwrite refusal on the rig (`.37`, our lap 3 S33)

A one-track rip run twice into the same folder: the second, without
`--overwrite-existing`, exits 64 with `…; nothing was read.` or
`…; no track was read.` and writes nothing; a third, with the flag, replaces
the files.

**Costs:** about 5 minutes.

## D. Losing the drive mid-read: by hand, last, the owner's choice

The owner's rule of 2026-11-04 keeps the disc untouched during a run, so this
is the one deliberate exception, and only if the owner wants it. During a
throwaway rip **without** `--lock-tray`, press the eject button. cyanrip's stop
on a lost drive should print an I/O error, built in `.29` and never yet seen on
a drive. The log, the exit code and `journalctl -k` go in the bundle.

**Costs:** 5 minutes.

## Order, and what each settles

1. **T1** first, cold, before anything else that day.
2. Then **T2** and **T4**'s hot half.
3. Then L, I, S, Q and O on the reference disc. Running them hot keeps T3's
   cooling clean.
4. **T3**: the hour's cool-down.
5. The Full run and `drivecap.txt`, as planned.
6. The damaged disc: `drivecapdamaged.txt` with **K** and **W**.
7. **D** last, by hand, if wanted.
8. The suspend, the reboot and the power-off, as planned.

| Step | Settles or informs |
|---|---|
| T1 to T4 | HW-12 and HW-25 (what moves the cap), our lap 1 S15 and S19 |
| L1 to L5 | HW-26 |
| I1 to I3 | how each phase's stop is logged; the `-Y` signature on a stopped rip |
| K1, K2 | HW-1, HW-3 |
| S1, S2 | HW-9 |
| Q | HW-20 (what holds the drive) |
| W | HW-22 |
| O | lap 3 S33 on a drive |
| D | the drive-loss stop of `.29`, never run on a drive |
