# Checkpoints: frozen, proven-good pairs

A **checkpoint** is a release of this fork that was proven good with one release of
Platterpus, frozen so nobody can move or delete it, and kept as a place to rebuild from. The
owner, 2026-12-12: *"no deleted, no changed, its just there ... the rules may change, but no
bugs ... on major releases with no bugs known."* Platterpus keeps the other half: its R349 and
`docs/architecture.md` §6.3a (`platterpus@28f0f19c:docs/architecture.md`), which this file
follows.

## What qualifies

A pair qualifies only when all of these hold:

1. **A passing Full acceptance run.** The primary Full acceptance run of that exact
   Platterpus release with that exact cyanrip build passed with no `fail`, `error` or
   `blocked` step, and is filed on the `evidence` branch. A one-disc run does not count: its
   report says `counts_as_evidence: false`.
2. **A closed round.** Its handshake round is closed, both sides `GO`, on that build.
3. **A stable release of ours.** The build has a `stable` row in `docs/release-ledger.tsv`.
4. **No known bug.** No open defect of ours is against it in `docs/OPEN-ITEMS.md` or
   `docs/KNOWN-ISSUES.md`.
5. **The owner's word,** one word per checkpoint, as for a release.

**None qualifies yet.**
- **`.37` with 0.7.133.** Its `--lock-tray` never held the tray on the owner's drive (HW-26), a defect `.38` fixes.
- **`.38` with 0.7.135.** Its Full acceptance run of 2026-12-12 ended with 2 `fail` and 335 `blocked` steps on Platterpus's script (`docs/rig-2026-12-12-6366c07/`, point 1).
- **`.39` with 0.7.138.** Its Full acceptance run of 2026-12-19 ran to its end with 3 `fail`, 1 `error` and 1 `blocked` step, none of them `.39`'s (`docs/rig-2026-12-19-b01dfff/`).
- **`.40` with 0.7.141.** Its whole Full acceptance run of 2026-12-25 ran to its end with 5 `fail` and 5 `error` steps, every one from the run's own folder going to the Trash mid-run and none of them `.40`'s (`docs/rig-2026-12-25b-9559c6f/`, point 1). Points 2 and 3 are met from 2026-12-26: round 47 closed on it, and `.40` is on stable.
- **`.41` with 0.7.143.** On stable from 2026-12-27 on our owner's word, before its round closed. Point 1 is not met: the whole Full acceptance run of the pair has not been run. Point 2 is, from 2026-12-29, when round 48 closed on it. The one-disc test of 2026-12-27 ended with no `fail`, `error` or `blocked` step, and does not count toward it (`docs/rig-2026-12-27-178ed48/`). Nor is point 4: US-94, US-95 and US-96, found 2026-12-28, and US-113, found 2026-12-29, are in it.
- **`.42` with 0.7.143.** On beta from 2026-12-29 on our owner's word. Points 1 and 2 are not met: no Full acceptance run of it has been made and no round has approved it. Nor is point 4: US-97 and US-113, found 2026-12-28 and 29 and in every build before it, are in it.

**Next to be asked:** the first pair whose whole Full acceptance run ends with no `fail`, `error` or `blocked` step.

## How one is made

1. **Push the branch.** On the owner's word, push `checkpoint/vX.Y.Z`, named for the
   Platterpus release, at the full commit our ledger row names for the cyanrip build that
   release was proven with. A cloud session can push a new branch; it cannot push a tag.
2. **Add the row,** in the same pull request: one row below, which `tests/checkpoints.py`
   checks against the ledger, the evidence manifest and the round table.
3. **Nothing after that.** The ruleset *Checkpoint branches* refuses every later push to it
   and its deletion.

A fix to a checkpoint starts on a **new** branch made from it and ships as a new release;
the checkpoint itself never moves.

## The ruleset

Created by the owner at 2026-12-13T15:45:37Z in Settings, Rules, Rulesets, since a session cannot write a ruleset (Platterpus's §6.3a). Read back the same day with `gh api repos/rmccann-hub/cyanrip/rulesets/29417795`:
- **Name:** *Checkpoint branches*, enforcement `active`.
- **Target:** branches matching `refs/heads/checkpoint/*`.
- **Rules:** `deletion`, `update` and `non_fast_forward`.
- **Bypass actors:** none.

Creation is not restricted, or no checkpoint could be made. The suite does not read the
ruleset, since a check through the network is not evidence about this tree. Read it again
with the same command before each checkpoint.

## The record

One row per checkpoint, append only. Each column:
- **Platterpus:** the release's version, `vX.Y.Z`, which names the branch.
- **Fork release and commit:** our version, its `release_seq` and its full commit.
- **Evidence run:** the run folder under `docs/` and its evidence commit.
- **Verdict:** the run report's counts.
- **Round:** the round that closed `GO`/`GO` on the pair.
- **Made:** the date the branch was pushed.
- **Owner's word:** quoted.

| Platterpus | Fork release | release_seq | Fork commit | Evidence run | Evidence commit | Verdict | Round | Made | Owner's word |
|---|---|---|---|---|---|---|---|---|---|
