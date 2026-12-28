# cyanrip (fork)

A CD ripper in C (meson), linking FFmpeg and libcdio-paranoia: a fork of
upstream `cyanreg/cyanrip` that feeds **Platterpus** (`rmccann-hub/Platterpus`),
which parses this program's log as an archival record.

**Only the rules a session needs on every task, each with what fails without
it**, capped at 300 lines and 32 KiB (`tests/claude_md_cap.py`; the operator's
review of 2026-10-19, item 3). The reasons and citations behind them are in
`docs/history/CLAUDE-2026-10-21.md`, this file as it stood before the cut.
**Read `docs/SETTLED.md` before deriving anything, and the handshake README's
*Procedures* before rebuilding a step from git history**: a re-derived fact can
come out wrong, and a rebuilt step is how one gets dropped.

**The first question, every session, in both repositories** (owner,
2026-11-12): *who released the last lap, and who holds the next?* Answer it
from both sides' `main`, ours under `docs/handshake/` and theirs under
`docs/handshake/outbound/`, each lap by its `HANDSHAKE-READY-TO-READ`, at a
session's start and before ending a turn (owner, 2026-10-19). Without it a
session busy elsewhere misses a turn that is ours, or acts on a lap still held.

## Build and test

    meson setup build && ninja -C build
    meson test -C build --print-errorlogs

A setup failure is almost always a missing `-dev` package. CI installs:

    apt-get install -y meson ninja-build pkg-config ffmpeg \
      libavcodec-dev libavformat-dev libavfilter-dev libavutil-dev \
      libswresample-dev libcdio-dev libcdio-cdda-dev libcdio-paranoia-dev \
      libmusicbrainz5-dev libcurl4-openssl-dev libqrencode-dev

`ffmpeg` is for the tests' `ffprobe`; `libchromaprint-dev` is optional, and in
one CI row. Minimum versions are pinned in `src/meson.build`.

**The full suite passes before every push** (the operator's rule, kept
2026-10-19): meson exit 0, `Fail: 0`, and exactly one `^Log of Meson test suite
run` header in `build/meson-logs/testlog.txt`. `git fetch origin master` first,
or Settled facts reads a staler upstream than CI's. Remove that log, check no
other run is going, by path or PID, and edit nothing while it runs: two runs on
one build directory write a log that is neither run.

Regenerate, never hand-edit, what is derived: `tools/gen-provider-contract.py >
PROVIDER-CONTRACT.md` after a `cyanrip_log()` call site or the option table
changes; `tools/gen-dependency-map.py` after a dependency, subprocess call or
URL; `tools/gen-man-page.py > cyanrip.1` after `--help` changes; the golden
reference after a lap or a log line. A stale one fails a check.

## Where things live

- `src/cyanrip_main.c`: argv, enumeration, the rip loop, `-Z` and its spool,
  pregap actions; `src/cyanrip_log.c` the log; `src/cue_writer.c` the CUE sheet.
- `src/pregap.c`, `src/cache_probe.c`, `src/stall_watchdog.c`,
  `src/diagnostics.c`: **read the header before changing one**: it says why.
- `tests/`: every test is registered in `tests/meson.build`, and a new
  `sc_<name>()` in `tests/rip_images.py` runs only once it is, so **register it
  in the same commit as the feature**, or that commit is not bisectable.
- **`docs/OPEN-ITEMS.md` is the one list of every open item** (owner,
  2026-11-16), **reviewed whole before each round's opening lap**; a row leaves
  in the commit that closes it. `docs/KNOWN-ISSUES.md`: the evidence behind our
  defects, and the external bugs worked around here. `docs/upstream/`: syncs
  and defect reports. `docs/history/`: finished plans, indexed in its README.

## No CD drive in this environment

The suite rips BIN/CUE, NRG and `.toc` images through libcdio's image drivers.
Before accepting "no fixture can reach this", try another image format or build
the state directly (`tests/subq.c`, `tests/logrender.c`). **Flag any change to
drive I/O as needing hardware verification, name the row of
`docs/OPEN-ITEMS.md`'s *Needs a drive* it touches, and never let a green suite
imply coverage.** Date a rig session by its build. That table replaced this
file's on 2026-11-16, with its rows: C2, `-f`, damaged media, CD-TEXT, and
`Accurate stream:`, `Recordable:` and the two-search clause.

## Say exactly what is true, and no more

The first rule; the rest is machinery for it. A rip measures an object that may
never be measured again, and every log line is a claim someone will rely on
without re-checking. **A nearly true claim is a wrong claim**, worse than none:
a missing field prompts a question and a confident wrong one does not. The
failure is almost always a word: a label asserts even when its value disclaims
(`Cache model:`, not `Cache defeat:`); a name stops discriminating when a
sibling appears (`Sample peak level:` beside `True peak level:`); say what was
observed, not what you infer ("none reported by libcdio").

Before a claim ships, in the log or in prose: **name the artifact** ("EAC's log
reports N"); **check the verb** (model or defeat, detect or fail to find, verify
or not contradict); **check the scope** ("16/16 pass" is not "works on
hardware"); **check what an absence means** (`none` and `unknown (reason)` are
different claims); **check the age** (never one timestamp for data of two ages);
and ask what a reader would be entitled to conclude. A frozen imprecise word is
documented and its rename proposed in a round, never reworded silently.
**A burn writes a disc** (owner, 2026-11-11): a read is a rip, never a burn;
round 39's five rips are the five-rip run (`tests/burn_means_writing.py`).

**Tone, from round 37** (owner, 2026-10-28): when either side botches something
easy, say so with bite in laps, commits, pull requests, the Changelog and notes
to the operator: *"dumbass X left Y in Z, and A happened, so I fixed it by B"*.
The facts stay exact; the jab hits a side or a session, never a person, a wire
header, a statement's fields or anything sent upstream. Turned on ourselves it
is clever and specific, never generic self-abuse. Code and process don't change.

## The Platterpus seam: binding on both sides

**The log is an API.** Changing the text, indentation, field order or units of
a line Platterpus parses is a breaking change, and needs a handshake round
before it ships. The rules are `docs/handshake/PROTOCOL.md`. Five documents are
shared and owned by neither side (`tools/seam-sync-check.py`'s `SHARED` table;
Platterpus keeps the protocol at `docs/handshake-protocol.md`): a change to one
is a version both sides ship, never a local edit.

- **Run `tools/seam-sync-check.py --fetch` before acting on any lap of
  theirs** (1 disagreed, 2 could not check): two sides under different
  rulebooks agree about nothing, and every test still passes.
- **One file per exchange, and it is the lap**; the repository is the
  transport, and a lap is cited by commit SHA. A lap is sent when the operator
  releases it and says so in `HANDSHAKE-READY-TO-READ`: read the field, never a
  relay. A sent lap is never edited; an unsent one, held or released on an
  unmerged branch, may be changed (owner, 2026-11-25; `PROTOCOL.md` §4a).
- **Answer from the artifact.** Never state a mechanism in their code without
  citing `platterpus@<sha>:<path>:<line>` (their repository is public). Read
  their parser before announcing a change they must absorb: a renamed line may
  be a delimiter. A removed string ships only after a release of theirs accepts
  both wordings. Read to verify, never to write their side for them.
- **A correction gets the same scrutiny as a claim.** Compare a described
  behaviour, do not acknowledge it; separate the finding from the diagnosis.
- **cyanrip opens rounds** (`PROTOCOL.md` §1a); a blocker goes first whoever
  opened. **cyanrip owns what needs the disc in the drive; Platterpus what can
  be derived afterwards** (`docs/OWNERSHIP.md`). We report measurements with
  provenance and never a verdict on a rip's quality.
- **Every fatal path prints a diagnosable line before exiting**, at column 0, to
  a stream the caller captures. **Never prompt or block on stdin.**
- **Identify as `platterpus-fork`** (`PROJECT_FORK_ID`) in the banner and every
  log's first line. Never mint a version in upstream's namespace: upstream's
  version verbatim, plus `+platterpus.N`.
- Anything the other side could notice (log, cue, CLI, exit codes, files on
  disk, dependencies, timing) is handshake material. Limits are found by running
  the binary (S-9); a seam defect's regression test lands with its fix, naming
  the round (S-11).
- **Our obligations are to any consumer.** A defect that exists upstream goes
  upstream (`docs/upstream/defect-reports.md`; filing is the operator's act). In
  commit messages and pull requests write *upstream issue 167*, never
  `cyanreg/cyanrip#167` or its URL: a commit with both posted a reference there.

## Rounds

A round decides one pin and must converge (round 7 took 39 laps).
- Close conditions are fixed in lap 1 and cannot grow; a finding needing no drive, no
  code of theirs and no operator's decision is fixed within the round. An agreed pin moves
  only on the operator's word. Pre-commit to the close: *"our next lap is `GO` unless X"*.
- No acknowledgement laps: **each lap carries many problems or one major issue**
  (owner, 2026-12-05); findings go in commits and the Changelog. **But an answer
  is not a settlement** (operator, 2026-09-30): ask for missing reasons.
- **Every lap is of one form** (`tools/lap-form.py`) and says each open item, parity too,
  where, on whom, how it closes; what closed; which documents moved; and asks the other
  to agree and enforce it (owner, 2026-12-26, 27; `tools/items-delta.py lap`, in CI).
- **Give what you know, wait for the test** (operator, 2026-10-15): a lap goes
  once it carries something established, naming what only the run can settle.
- A close needs both verdicts, both versions and pins, and `HANDSHAKE-TESTED`;
  transcribe their declared verdict, never read prose as a `GO`.

`SETTLED.md` and `STATUS.md` are rewritten in place; laps, filed statuses and evidence never are.

## The operator, and Platterpus

- **Times to the operator: US Eastern, 12-hour, with the zone** (`1:45 PM EDT`;
  owner, 2026-10-19); wire values (laps, commit dates, `STATUS.md`) stay UTC.
- Every lap ends with `## Diagnostics`, and a round's last lap carries
  `## Round summary` before it: the operator's items 2 and 3 of 2026-10-14, word
  for word in `docs/handshake/README.md`, *Writing our lap, held*.
- Item 4 of that message, word for word:

      4. A HANDOFF PROMPT AT THE END OF EVERY REPLY. Whenever you release a lap, push to evidence,
         merge a pull request the other side needs, or need something from anyone, end your reply to
         me with this block, filled in, and nothing after it. I copy it as-is to the other session
         and to the claude-code-skills session. Keep it to these lines:

         HANDOFF from <platterpus|fork>, <UTC time>
         DONE: <one line: what happened>
         READ: <repo> <branch> <path, PR or evidence commit> at <commit>
         NEXT: <one line: what the reader should do now, or "nothing, for information">
         ASK: <a question for the operator, or none>

         If a reply needs no handoff, end it with: HANDOFF: none

  Its first line gives both zones and whose turn it is (owner, 2026-11-13):
  `HANDOFF from fork, 2:35 PM EDT (18:35 UTC): my turn to wait. Round 39 lap 5
  went to Platterpus; expecting round 39 lap 6 back.`, or *my turn to send*.
- **A lap a standing release word covers is released in the pull request that
  publishes it**, sent when it merges green (operator, 2026-10-19); re-read
  their record before the merge. Standing since 2026-11-03 (owner): a lap that
  answers, files or announces and moves no pin. Otherwise it is published held.
- **A newer lap released to us** is the cue to file it (`tools/take-in-lap.py`)
  and answer. `ASK:` carries only what the owner keeps: hardware runs, releases
  no standing word covers, overrides, the second-read default, anything outside
  the two repositories. **Asks are numbered steps** (owner, 2026-12-05), **and
  their files go in `~/Downloads/output-platterpus/`, never `~`** (2026-12-26).

## Personal details stay out of what is committed

The owner's rule, 2026-10-12: *"keep personal details out of anything newly
committed: home-folder paths become ~, the hostname becomes host, and the
owner's real name isn't written. Apply this to new evidence and laps, through
the export or filing tools rather than by hand. Leave the shared protocol
document's wire values as they are unless both sides agree to change them.
History stays as it is."*

`tools/redact.py` is the one implementation; since 2026-12-22 it also masks a
drive's serial (`*` per byte; Platterpus's round 46 lap 10 S5). The name comes
only from a list outside the repository (`$CYANRIP_REDACT_NAMES` or
`~/.config/cyanrip/redact-names`); without one the tools say *not checked*,
not *not present*. Never rewrite a `HANDSHAKE-` line; in a lap write `~`/`host`.

## Run evidence lives on the `evidence` branch (HR-2)

Run folders are on the orphan `evidence` branch, which only gains commits;
`docs/evidence-manifest.tsv` has a row per file, and each folder's README stays
under `docs/`. **`tools/evidence.py` is the one place that knows where a file
is**, and nothing else may read an evidence path (`tests/evidence_readers.py`):
a test reads a copy under `tests/fixtures/evidence/`. Never fetch evidence into
the working clone with `--depth`. Filing a run, and keeping the branch out of
fetches where hooks do not run: the handshake README's *Procedures*.

## Verifying your own work

Each of these is a confident wrong answer this repository has produced.

- **Revert-prove every behavioural fix, one at a time**: edit landed, build green,
  reverted binary behaves differently. **Then test its family** (owner, 2026-12-28):
  the same fault at other positions, readers and exits; say which were not tried.
- **Assert against an independent artifact**, not what you wrote or a sibling
  build (two builds with one bug agree). Silence equals silence: check the data
  is non-trivial.
- **Count what a pattern returned** and ask whether that is the number you
  expected. Assert against a position, not a whole file: `identifier in text` is
  satisfied by a sentence denying the claim. A pattern matching both branches
  asserts nothing. `grep -c` over a glob prints one count per file.
- **Look at a whole log once** before concluding from a filtered view. **Wait
  on a PID, never a pattern** your own command line contains. **Build the way
  the build builds** (`-D_XOPEN_SOURCE=700`).
- **A check that reaches the network is not evidence about this program**, nor
  one through this session's credentialed proxy about what strangers can read.
  A check that cannot fire is worse than none: print `UNPROBED`.
- **A re-check is independent only in elapsed time**: give the gap, not the
  dates. `git ls-remote` asks the remote; `git branch -r` is a cache.
- `tools/mutate.py` measures what the suite misses; a 100% sweep means nothing
  until its inert-edit probe has run.
- **Derive, do not list**: a generator classifies from structure, never from a
  list of wordings. **Stage files by name, never `git add -A`.**

## Branches, merges and tags

- `master` mirrors upstream and is never committed to; the owner syncs it with
  GitHub's *Sync fork*. `platterpus-fork` is the default branch, the only ref a
  consumer builds from, and only moves forward.
- Work lands by pull request, merged with a merge commit, each commit green on
  its own. Push a topic branch only to open its pull request, never after it
  merges: a session cannot delete one, and a stale tip looks current.
- Rulesets block deleting and force-pushing `platterpus-fork`, `master` and
  `evidence`, and moving or deleting a `checkpoint/*` branch, made only on the
  owner's word (`docs/CHECKPOINTS.md`). A release is the commit the manifest
  names; a tag, if wanted, comes only from `tag-release.yml`. Consumers pin a
  SHA, so never prune a ref a release can name: every log's build line dangles.
- Lap files are compiled in (`tools/gen-handshake-state.py`), so choose a pin
  with `git log -- src/ meson.build docs/handshake/round-*.md
  docs/handshake/inbound/round-*.md tools/gen-handshake-state.py
  tools/release-gate.py`; a file can never name a build containing itself.
- A generated artifact needs two commits named: *generated by X, committed at
  Y*. Commit it on its own, never with `--amend` (X becomes unreachable). Never
  rewrite pushed history.

## Releases

Cut one by the handshake README's *Cutting a release*. A release is published
when `release-manifest.json` names it; choose the released commit after the
artifacts agree, never at the bump. It does not wait for a round (v8 §6b).
**Never decide by parsing the version**: order by `release_seq`.

## Watching upstream

When syncing, diff the CLI surface and the log text, not only the code
(`tools/upstream-delta.py`; verdicts in `docs/upstream/sync-*.md`, written
before anything merges). Compare merged trees (`git show <ref>:<path>`), never
one commit of a series. **An option this fork adds is long-only and named by
what it does**; the retired letters `-j`, `-k`, `-u` and `-x` go to nothing
until a decision says otherwise (`tests/option_letters.py`).

## Known external bugs and code style

External bugs worked around here are in `docs/KNOWN-ISSUES.md`, *Known external
bugs worked around here*; read it before touching libcdio, paranoia or the
cache model. Two bite tests: a cdrdao `.toc` loads only from its own directory,
and a synthetic signal can rip byte-reversed, so check it against its source.

C11, K&R-ish, 4 spaces, no tabs; each source file opens with the LGPL-2.1+
header from `src/utils.c`; log lines are column-aligned `label: value` within
their block, so read the neighbours first; match the nearest existing code.
Commit subjects are plain and imperative, at most 72 characters, with no
full stop (`tools/check-commit-subjects.py`, in CI); one change per commit.
