# Open items: the one list

**Every item still open in this repository's work is a row here**: ours, what
waits on Platterpus, on the owner, on a drive, or on upstream. Detail stays
where it lives: a defect's evidence in `docs/KNOWN-ISSUES.md`, an exchange in
its lap, a run in its README. A row only names the item, where its detail is,
who owns it, and the next step.

- **`STATUS.md`'s `STATUS-OPEN` lines are the summary Platterpus reads.** They
  keep the shape its gate checks, and each names its row here.
- **A row leaves when its item closes,** in the commit that closes it, and the
  Changelog says so. A row that turns out not to be closed comes back.
- **The whole list is reviewed before each round's opening lap** (the owner's
  word of 2026-11-16), **and every lap lists it whole, with Platterpus's, for the
  other side to agree** (the owner's word of 2026-12-26; `tools/items-delta.py lap`).
  Last full review: 2026-12-26, for our round 47 lap 5, whose S19 to S35 give all six
  rows and Platterpus's 64; before it, 2026-12-24, on our owner's word to close as much as can
  close before round 47 does, which took nine rows to six; the runs of 2026-12-25 and 26 left five, our owner's drive tests of 2026-12-26 opened two, Platterpus's 0.7.142 closed two, and their lap 4 opened one; before it,
  2026-12-23, for round 47's opening
  lap, whose *Our open items* section names every row then open; before it,
  2026-12-16, for round 46's opening lap, whose S22 to S27 name every row then open, and the run of 2026-12-19
  closed nine of them; before it, 2026-12-07, for round 45's opening
  lap, whose S31 to S36 name every row then; before it, 2026-12-05, on our
  owner's word that day to resolve as much as we can; before it, 2026-12-03, after `.37`'s
  release and our round 44 lap 5, on our owner's word that each side review
  itself and the round's laps; before it, 2026-12-02, for round 44's opening
  lap, and 2026-11-25 and 2026-11-16 at `6b5b9dc7`.
- **Gaps in the documentation and in what a user meets are rows too**
  (our owner's word of 2026-12-05: *"if you have gaps, ui, ux, help files,
  documentation, procedures, readme, anything, get this done and on a list to
  keep updated"*). Each full review reads the README, `--help`, the man page,
  `docs/OWNER-GUIDE.md` and the procedures for them; the first, an audit of
  2026-12-05, fixed what needed no code and no round, and left US-60 to US-70, all of which have closed: US-68 on 2026-12-07, US-61, US-63 and US-65 on 2026-12-08, and the other seven on 2026-12-09, US-62's last part in the rebuilt `.38`.
- **Ids are stable.** `R41-n` was proposed for round 41's opening lap and `R43-n` for round 43's, `US-n` is
  ours, `PP-n` Platterpus's, `OW-n` the owner's, `HW-n` needs a drive, `UP-n` is
  upstream's. A source like `cyanrip:R38.L3.S17` is a lap statement: round 38,
  lap 3, statement 17.

## Ours

| Id | Item | Where the detail is | Next step |
|---|---|---|---|
| US-78 | **Three parts held for the next change to the shared texts** | Our round 46 lap 7 S5 and S6: `PROTOCOL.md`'s *Declaring N* paragraphs from v10 to v13 forbid a lap to declare N before both gates implement it, and each ends *"vN governs from round M"*, which `seam-rules.md`'s history copies (*"v11 binds from round 46"*); a round's first laps cannot follow both when the protocol steps. The three: (a) each *"vN governs from round M"* becomes *"round M's laps declare N once both gates implement it, and a lap is read under the protocol it declares"*; (b) each *"vK binds from round M"* in `seam-rules.md`'s history becomes *"vK binds a lap that declares protocol N, which names it"*; (c) `seam-rules.md` §5's example reads 11, as our round 46 lap 5 S6 agreed | **Drafted 2026-12-19** in `docs/handshake/draft-shared-v14/CHANGES.md`, both ways: (A) as S6 proposed, and (B) one new section stating the rule, since v13 §21 edits no word of §10 to §20. **Agreed in form (B)** by their round 46 lap 8 S3, and landed in neither tree. **Written out whole on 2026-12-24**, as `PROTOCOL.md` v14 (`3b11ae1d…`) and `seam-rules.md` v12 (`12c50cf1…`) in the same folder, with the rule both gates now run, that two closing laps name one build (our round 47 lap 3 S5, PP-28). **Accepted by hash, with no amendment, by their round 47 lap 4 S13.** Next: once round 47 is closed on both gates, each side lands both byte for byte, ours in our first pull request after it, and round 48's laps declare 14. Landing them before the close would have the two trees disagree at the moment both gates compare them. Before we declare 14, feed each row of the shared table to our gate and see its answer change (their lap 4 S14) |
| US-82 | **Two sectors left undecided in a pregap search are not read again raw, only one** | `docs/rig-2026-12-25b-9559c6f/`, point 10, and `docs/KNOWN-ISSUES.md`: a CD-R's first rip lists `pregap of track 2 unknown (sub-channel search bounds did not meet)` with LSN 21078 to 21079 undecided, where the disc's five other logs say 150 frames. The raw P-W re-read runs where one sector is left (`src/pregap.c`, `pregap_search_subq_then_pw()`), so it did not run. The log is right as printed, and the track's audio is not touched by it | Ours, for `.41`, and proposed in round 48's opening lap, since it can turn an `unknown` a reader parses into a length. It wants a test on `tests/subq.c`'s simulated drive with two sectors answering for a neighbor. Not seen on any other disc or run |
| US-83 | **A rip reads on for about a minute after the tray opens** | `docs/rig-2026-12-26-9559c6f/`, point 4: the drive answered 490 reads with `2/3A/02`, *medium not present, tray open*, over 65 s before `Drive media changed, stopping!`. cyanrip asks about the disc between frames, and libcdio-paranoia kept trying the frame in hand. The log carries 490 of libcdio's lines saying *unknown* or *unable to access* for a cause the drive had named. The rip ends as a failure either way, exit 74, no track claimed; on 2026-12-19 it took three refused reads | Ours, for `.41`, and proposed in round 48's opening lap, since the lines a reader meets change: stop at the first read refused with sense key 2, ASC `3Ah`, the way a SIGTERM stops a held read. Its test needs a shim that answers a read with that sense |
| US-84 | **A rip could read each track in the drive's better state, and the drive says it would help** | `docs/rig-2026-12-26c-9559c6f/`, our owner's run of `tools/speed-state-test.py`: loaded in Persistent Quiet, track 5 of the reference disc read right in 12 of 12 and track 3 in none; loaded in Performance, in none and in 3 of 12. Today CTDB repairs track 5. Every wrong read is wrong in one to three seconds of the track, and no read of track 3 was right in Persistent Quiet though every second of it came right in some read. The declared speed does not name the state: a drive in Quiet declares the same 40x and rips three times as fast. `docs/KNOWN-ISSUES.md`, *Tracks 3 and 5* | A design, for round 48's opening lap, and nothing before it: a track no database matches is read again in the other state. To settle there: who sets the mode, only ever unsaved, and puts it back; that it takes a tray reload in the middle of a rip; whether the whole track or only its disputed seconds are read again; whether a track may be put together from the seconds of several reads, kept only when a database matches the whole; and what the log says of it. It is a vendor command that changes a drive's setting, which Platterpus's test plan refuses in its saved form. Their R441 closed on the same run. Their R447 is this row's other half, and their R448, a track put together from the right seconds of wrong reads, goes first, since it changes nothing on the drive |
| US-85 | **`C2 errors:      not declared by drive (capabilities page, not measured)` is printed of a drive that declares C2 elsewhere** | Every record of the BDR-209D holds its CD Read feature, 001Eh, with `c2_flags: true`, beside a page 2Ah that says no; the drive does return C2 pointers. The line names its source and reads as if the drive had said nothing | Ours, for `.41`: read both and say which declares it. The line is one Platterpus reads, so the wording goes in round 48's opening lap |
| US-86 | **One folder for what both programs write, `Downloads/output-platterpus`** | Our owner's word to Platterpus of 2026-12-26, *"pick a spot, common for cyanrip fork to also save to if needed"*, and their KDD-54 (`platterpus@153c968c:PLANNING.md`): `bundles/`, `logs/` and `tests/`. Our `tools/platterpus-gather.sh`, `tools/rig-check.py` and `tools/speed-state-test.py` write to three folders of their own, and the gather script and `docs/OWNER-GUIDE.md` read their old ones | Ours, agreed in our round 47 lap 5 S15 and S26: read their new folders and their old, and write under `bundles/` and `tests/`, once the release that makes the folder is out, which they name in round 48; then the owner guide at that release's tag, and `CLAUDE.md`'s line on where test files go |

## Waiting on Platterpus

For information: their work, tracked in their `TASKS.md`. Each line names their
id.

| Id | Item | Source | State |
|---|---|---|---|
| — | None open: PP-29 and PP-30, the last, closed on 2026-12-26 with their 0.7.142 | | |

## The owner's decisions and actions

| Id | Item | Source | Next step |
|---|---|---|---|
| — | None open: OW-8, the last, closed on 2026-12-24 | | |

## Needs a drive

No CD drive exists here. **A change to drive I/O names the row it touches, and
a green suite never stands in for one** (`CLAUDE.md`). Date a rig session by
its build. This table replaces `CLAUDE.md`'s, `KNOWN-ISSUES.md`'s and the list
in `STATUS-OPEN hardware-unverified`, which disagreed.

| Id | On a drive | State |
|---|---|---|
| — | None open: HW-32, the last, closed on 2026-12-26, and the two-state test ran that day (US-84) | |

