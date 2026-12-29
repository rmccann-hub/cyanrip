# The Platterpus handshake

This fork feeds **Platterpus** (`rmccann-hub/Platterpus`), which parses this
program's log as an archival record. That makes the log an interface and the two
projects each other's dependency, so changes to what a consumer can observe go
through a **round**: we send a lap, they verify it against their real parser and
send one back. A round stays **OPEN** until a lap of each side says `GO`.
From round 32 a release does not wait for one (`PROTOCOL.md` v8 §6b): either
side releases when its own suite passes, and a round reviews the released pair;
its close moves the consumer's approved build. Until v8 neither side released
while a round was open.

The protocol itself — what a round must contain, and the rules both sides hold
to — is `PROTOCOL.md`, shared with Platterpus; `CLAUDE.md`'s *The Platterpus
seam* states what a session holds to on every task. This directory is the
record of the rounds themselves.

---

## What to build

**`release-manifest.json` names the release on each channel, and nothing in
this directory copies it.** Read it from `platterpus-fork`'s tip,
`https://raw.githubusercontent.com/rmccann-hub/cyanrip/platterpus-fork/release-manifest.json`,
and build the commit it names with
`meson setup build -Ddeclare_released=true && ninja -C build`. What each
release changed is in `Changelog.md`. This section used to carry a pin block per
channel, a hand-written copy of the manifest with a test to catch it going
stale; both were removed on the operator's word of 2026-10-07.

- **Order by `release_seq`, never by the version string.** `0.9.4-rc3` is
  upstream's, copied verbatim because we may not mint in `cyanreg/cyanrip`'s
  namespace, and the part that advances, `+platterpus.N`, is SemVer build
  metadata, which the spec says MUST be ignored for precedence. A check that
  reads the version's shape calls every release a pre-release.
- **`beta` resolves to the newest row of any channel**, so opting in can never
  move a user backwards.
- **Pin the commit, not a tag or a branch tip.** Tag pushes are `HTTP 403` from
  this environment and no tag of this fork has reached the remote.
- **Do not use a bare `0.9.4-rc3`, with no `+platterpus.N`.** Ours of that
  string was committed locally, never released, and withdrawn, because upstream
  could mint the same string (`round-07-lap-01.md` §2), and upstream has since
  minted it (`e129ad9`). Every fork release carries `+platterpus.N`.
- **Superseded, do not build:** `796df32` (`+platterpus.8`, seq 18, still in the
  append-only ledger), `2f950c8` (r2, whose read-liveness heartbeat never
  fired), and `ad65a24` and `e1d800e` (the disc-image silence defect).

### Branches on the remote

As reported by `git ls-remote --heads origin`, which asks the remote — not by
`git branch -r`, which prints a cache and once made this file list two branches
that did not exist.

| ref | what it is |
|---|---|
| `platterpus-fork` | integration branch — **build from this** |
| `master` | clean mirror of upstream `cyanreg/cyanrip`, never committed to |
| `evidence` | orphan branch of run evidence (HR-2, `PROTOCOL.md` §17), which only ever gains commits |

**These three are the long-lived ones.** A topic branch is on the remote too
while its pull request is open (`claude/pending-task-vg2afd` is the one this
file's sessions use), and is not a ref to build from. A session branch pushed
once is **permanent from inside a session** — branch delete is `HTTP 403` from
this git proxy, measured by trying it. GitHub deletes a pull request's branch
when the request merges (the repository's `delete_branch_on_merge`, read
2026-11-03), so only a branch whose request never merged needs the repository
owner to remove it. The same settings allow only merge commits:
squash and rebase merging are off (`allow_squash_merge` and
`allow_rebase_merge` false, read 2026-11-03). GitHub shows these settings only
to a caller with write access, so this paragraph is where they are on record.
The standing rule since 2026-10-12: push a topic branch only to open its pull
request into `platterpus-fork`, and never push to it again once that request
has merged, which would recreate it with a stale tip.

`platterpus-fork` is not a straight line: `1ee56fc`, the upstream `0.9.4-rc2`
sync, was the first merge commit, and since 2026-10-12 every pull request lands
with one, so the history a consumer bisects is the first-parent line
(`git bisect start --first-parent`).

## Round status

**Do not read this table as authoritative — run the gate.**
`python3 tools/release-gate.py` prints the live state from the declared verdicts
in `docs/handshake/`. Until v8 it blocked a release while a round was open; from
8 it prints the open rounds and blocks only on a fault in the record. This table went stale
once already, stopping at *"round 7 is open"* through five closed rounds.

| Round | State | Pin it settled on | Record |
|---|---|---|---|
| 5 | closed, GO | `e1d800e` *(superseded)* | `round-5.md` |
| 6 | closed from our side by round 7; verification file never received | `2f950c8` *(superseded)* | `round-6.md` |
| 7 | closed, GO/GO — 39 laps | `5bc654d` *(superseded)* | `round-07-lap-39.md` |
| 8 | closed, GO/GO | `ddf7ac3` *(superseded)* | `round-08-lap-17.md` |
| 9 | closed, GO/GO | *(no pin move)* | `round-09-lap-11.md` |
| 10 | closed, GO/GO | `56413d2` *(superseded)* | `round-10-lap-05.md` |
| 11 | closed, GO/GO | `beb9fba` *(superseded)* | `round-11-lap-03.md` |
| 12 | closed, GO/GO — 4 laps | `64ae7bc`, released as `237a4ff` | `round-12-lap-03.md` |
| 13 | closed, GO/GO — 8 laps | `9f8592e`, released as `796df32` (`beta`) | `round-13-lap-08.md` |
| 14 | closed, GO/GO — 19 laps | `d9c058c` (`+platterpus.10`), released on stable as `978f9b0` (`+platterpus.11`) | `round-14-lap-*.md` |
| 15 | closed, GO/GO | *(see the gate)* | `round-15-lap-*.md` |
| 16 | closed, GO/GO — 17 laps | `fe4d2c4` line; closed on Run A hardware | `round-16-lap-17.md` |
| 17 | closed, GO/GO — 3 laps | **`fe4d2c4`, released as `+platterpus.12`** | `round-17-lap-03.md` |
| 18 | closed, GO/GO — 3 laps | *(no pin move — a procedure round)* | `round-18-lap-03.md` |
| 19 | closed, GO/GO — 3 laps | *(no pin move — a procedure round)* | `round-19-lap-03.md` |
| 20 | closed, GO/GO — 3 laps | *(no pin move — a procedure round; `fe4d2c4`, under `0.6.48` then `0.6.49`)* | `round-20-lap-03.md` |
| 21 | **CLOSED `GO`/`GO`**, 2026-09-18, five laps, **32 days before the declared close-by**. §0.2 closed by their refusal; §0.1's three conditions answered from one whole-disc `fast_verified` rip on the trial build (`docs/rig-2026-09-17-3952c03/`) — **and item 2 was never satisfiable as worded, which is our defect** and is explained in lap 5 §2 rather than ticked. Two P2 changes shipped: `Frame retries:` → `Retry limit:`, and `Ripping errors:` now counting encoder failures. Their `verified/round-21-lap-06.md` is a verification record, **not a lap** — not sent, not filed here, not in any digest | *(pin `fe4d2c4` and trial build `3952c03` both unmoved all round; the trial build **does not become a release**, §6a)* | `round-21-lap-05.md` |
| 22 | **CLOSED `GO`/`GO`**, 2026-09-21, five laps, 27 days before the declared close-by. Opened 2026-09-18 on the new pin. Carries the **operator's goal for the round** — fix all known issues, release both applications by the close, then a full hardware acceptance test to **open round 23**. Two close conditions and **neither needs a drive**: §0.1 the two shared-protocol changes (their K1, our K3), §0.2 whether a Platterpus release can be cut inside this round. Declares `HANDSHAKE-PROTOCOL: 4` and proposes 5, because both sides must ship a version before either declares it. **A third condition, §0.3, was added while lap 1 was still HELD** — the per-track split, announced as two P2 lines and corrected by their lap 2 to a **P1**: the renamed line is their `_TRACK_START` block delimiter, so on the real `3952c03` log the rename takes 14 parsed tracks to **0** while the disc-level fields still read 14 of 14 and `No errors occurred`. **Not a veto** — their ask is the round-20 ordering, their both-wordings release before our `+platterpus.14`, agreed at `1dfd9fc`. Lap 2 closes §0.1 and §0.2; lap 3 is `GO` from our side and names a circularity in their own `GO` condition. **Their lap 4 resolves it by route (i)** — the one lap 3 recommended — conceding that the second clause of their own condition conflated a decision with an act, and declares `GO`/`GO` on `2cce60d` with no question and nothing that could reopen it. **Lap 5 is ours and is the close**, and it is a fifth lap for a reason worth the row: `PROTOCOL.md` §5 needs `HANDSHAKE-PEER-VERDICT: GO` **in a file of ours**, and lap 3 declared `OPEN` because that was the only honest value when it was written — so their lap 4 closed the round on their gate and could not on ours. That is `SETTLED.md` row 102, from round 17 with the roles reversed, and lap 5 §H1 proposes the v5 fix rather than making it | *(pin **`2cce60d`** = `+platterpus.13`, released on round 21's authority; **no trial build**, declared `none` as an answer)* | `round-22-lap-05.md` |
| 23 | **CLOSED `GO`/`GO`**, 2026-09-22, five laps by the measure `docs/history/CLAUDE-2026-10-21.md` states — the highest `HANDSHAKE-LAP` either side declared; four by Platterpus's own count — 30 days before the declared close-by. Opened the same day, the day after round 22 closed. **It reports hardware rather than demanding it** — the full acceptance session ran first, on 2026-09-22, 247 of 247 steps on `2cce60d` + Platterpus 0.6.52, filed at `docs/rig-2026-09-22-2cce60d/`; that is round 21's lesson applied, whose five laps came of naming a condition no desk lap could supply. Three close conditions, fixed at lap 1 and unable to grow (R1/S-13): **§0.1** `PROTOCOL.md` v5 — the close rule plus Platterpus's condition on it, that a lap count only once it declares `HANDSHAKE-READY-TO-READ: yes`; **§0.2** that a HELD lap's draft verdict reaches the compiled `Handshake:` line, which is a change to that line's value vocabulary and so a condition rather than a commit; **§0.3** that every non-pass in the acceptance run is dispositioned — fixed, filed with a named owner, or shown not to have been real — which is deliberately not *"zero failures"*, a finish line neither side controls. **We pre-commit to `GO`.** The run reached the two round-21 items `fe4d2c4` could not: `Retry limit:` on real logs, and `Ripping errors:` as the moved field on a real interrupted session. Two findings, neither a condition — tracks 3 and 5 were superseded by an automatic re-rip with no addendum written (**wrong, and retracted in lap 3; see below**), and every audio figure our log reports is measured upstream of the filter graph. `+platterpus.14` is **explicitly a non-condition**: it ships on round 22's authority, after Platterpus's both-wordings release. **Lap 2 is theirs and answers all three**: §0.2 assented after running four banner shapes through their real parser, §0.3 agreed on four of five rows, §0.1 assented in substance with the drafting left to us — plus a `partial` grade on their own script, because three of eight rips had post-rip checks dropped unfinished and no step could see it. **Their §A refutes our §0.3 row 2 and they are right**: `retried_tracks` records `replaced: false` on tracks 3 and 5, a swap happens only on a converged re-read, so nothing was superseded and the absent addendum was a correct negative. Retracted in lap 3 §A; the cause was filing the session without the `.platterpus.json` records and then reasoning about a question one field in them answers. **Lap 3 is ours and is `GO`**, discharging lap 1's pre-commitment, and it lands `PROTOCOL.md` **v5** — §5b the close rule, §5c their condition on it, `HANDSHAKE-PEER-VERDICT-SOURCE` their field, rows C37–C42. Implemented but inert: every path is gated on the FILE's declared version and nothing declares 5, so **round 23 still costs the extra lap v5 exists to remove**. Their gate reached 5 later that day, at `platterpus@c2f43d28` — and their question about §5b's *"enumerated"* then showed that, as written, step 3 cannot fire on a real record (`docs/KNOWN-ISSUES.md`), so v5's saving waits on v6 wording. **Lap 4 is theirs**: v5 committed byte-identical, `GO`/`GO`, and their gate closes it — but ours could not, because §0.1's condition names `seam-sync-check --fetch` and it still exited **1**: v5 was on their working branch and not on `main`, the default branch the tool reads and the one their own `FROM-COMMIT-SOURCE` calls *"the ref you can fetch"*. Held open one exchange rather than closed on a check that said no. **Lap 5 is ours and is the close**, once `main` carried v5 at `platterpus@48776b0` and the tool exited 0 on all four. **And §D2 happened**: the PR squash-merged and the branch was deleted four minutes later, orphaning both commits this round's citations name — one of them in a lap already sent. Recovered from a session clone before GitHub ran `gc`, which is luck and is filed as an event rather than a success. Lap 5 adopts their round-24 proposal early: **the sha256 is the anchor, the commit is a fetch hint** | *(pin **`2cce60d`**, unchanged from round 22 and it never moved (S-15) — that round reviewed this commit's contract, this one reviews its behaviour on a drive; **no trial build**, declared `none`)* | `round-23-lap-05.md` |
| 24 | **CLOSED `GO`/`GO`**, 2026-09-23, **three laps**, 13 days before the declared close-by. Opened 2026-09-22, the day round 23 closed and `+platterpus.14` shipped. **One close condition, on purpose**: Platterpus's verdict on `3e01bb3`, from their parser reading a log that commit wrote. It existed to end a window the operator opened knowingly: `.14` went to **stable** by the operator's instruction, over the plan's recommended beta, so Platterpus's app offered it stamped `unapproved` until their `FORK_PIN` rolled — and lap 1 §0 said so. Declared protocol 5 on both sides. **Our lap 1 declared `GO`**, so their lap 2 (`GO`, their 0.6.53 parser reading our golden reference with zero unrecognised lines, every footer arm covered by substitution) closed it on their gate, and our lap 3 closed it on ours. **Three laps is the lap-1 `GO`, not v5**: lap 1 §B3 found that §5b as written cannot save a lap, and their gate closed one lap earlier than ours on the decision-time reading, their round-25 item N1. Their `FORK_PIN` rolled to `3e01bb3` at `platterpus@86f0547`; users get it in 0.6.54. Lap 3 §F records the operator's decision on their N4: a strict release gate for `v0.*`. Round 25 takes the rest, chosen from their compiled agenda | *(pin **`3e01bb3`** = `+platterpus.14`, moved at the round boundary from `2cce60d` and never during the round; **no trial build**, declared `none`)* | `round-24-lap-03.md` |
| 25 | **CLOSED `GO`/`GO`**, 2026-09-23, **five laps**, 14 days before the close-by. Opened by our lap 1 on text: `PROTOCOL.md` v6, `OWNERSHIP.md` v3 and `seam-rules.md` v6 byte-identical in both trees. **Our lap 2 carries the operator's instructions of the same day**, in the operator's words: as few rounds as needed; fix as much as we can; physical CD rips, not arguing over bugs and language; and **every round ends on usable releases of both applications**, with the real test on the released pair opening the next round. It added that as close condition §0.3 by recorded override of R1, and v6 makes it permanent as **R8** and **R9**. Before lap 2 we fixed rather than filed, including **a hang**: `-r 3` never returned on one unreadable sector, because libcdio-paranoia checks the retry limit only at multiples of 5 (`2af669e`). **Their lap 2 crossed ours** and answered lap 1 only, which cost one lap. Our lap 3 proposed the one v6 both trees could hold, with R8 point 1 corrected because their `FORK_PIN` must be a closed round's pin. Their lap 4 (`GO`) landed it, parsed our golden reference and named 0.6.54. Our lap 5 (`GO`) landed it here, set our gate to 6, and closed the round. Next, under R8: `.15`, then their 0.6.54 pinning `3e01bb3`, then the real test, which opens round 26 | *(pin **`3e01bb3`**, never moved (S-15); **no trial build**)* | `round-25-lap-05.md` |
| 26 | **CLOSED `GO`/`GO`**, 2026-09-24, **six laps**, 27 days before the close-by. Opened 2026-09-23 by our lap 1 on `df91ae7`, the released `+platterpus.15`. **It opens before the real test, by the operator's override of v6 R8 point 3.** The reason is that Platterpus's acceptance run requires the installed ripper to be their `PIN_UNDER_REVIEW`, which tracks the newest `HANDSHAKE-PIN` we send, so the test can run on `.15` only after a lap names it. **Close conditions:** the real test on `.15`, installed through their app; each side's reading of the bundle; and R8's two releases, their `FORK_PIN` roll to `df91ae7` and our `.16`. Hardware is a close condition under R8 point 4's exception, because the round reviews a build on a drive. **Their lap 2** (`OPEN`) moved `PIN_UNDER_REVIEW` to `df91ae7` in 0.6.54. **Their lap 3** (`OPEN`) says 0.6.54's acceptance run refused `.15`, and names **0.6.55** as the fix. **The real test ran on 0.6.55 on 2026-09-24** and did not pass, 258 of 261, all three failures one container kill (`docs/rig-2026-09-24-df91ae7/`), which Platterpus's round 27 lap 2 traced to a container held by an earlier Platterpus window's unit; what struck it is not identified. **Our lap 4** (`GO`, released 2026-09-24) reads cyanrip's logs in it and names `.16`. **Their lap 5** (`GO`) closes it on their gate and rolls their `FORK_PIN` to `df91ae7`. **Our lap 6** (`GO`, released 2026-09-24) records it and closes it on ours, with one correction of lap 4 | *(pin **`df91ae7`**, set at the boundary (S-15); **no trial build**, because the pin is a released build)* | `round-26-lap-06.md` |
| 27 | **CLOSED `GO`/`GO`**, 2026-09-26, **six laps**, 26 days before the close-by. Opened 2026-09-24 by our lap 1 (marked released at `87facd5`, returned to held under the operator's override, revised to name Platterpus 0.6.59, and released again) on `221a1df`, the released `+platterpus.16`, before the real test, by the operator's override of R8 point 3, as round 26 was. **Close conditions:** the Full acceptance on `.16` installed through their app, from a release whose `PIN_UNDER_REVIEW` is `221a1df` (their 0.6.58 is not: its step A accepts only `df91ae7`); each side's reading of the bundle; and R8's releases, their `FORK_PIN` roll to `221a1df` and our `.17`. Carried, not conditions: the `Accurip 450` wording, album loudness, their three bug patterns, and proposed wording for R8 point 3. **Their lap 2** (`OPEN`) moved `PIN_UNDER_REVIEW` to `221a1df` in **0.6.59** (`183073b`). **Their lap 3** (`OPEN`) says 0.6.59's first Full attempt stopped at section A with `.15` installed, and names **0.6.60** (`88c09dd`) as the fix. **The operator then chose to close the round without a Full or Standard run**, and to test both projects' next releases together in round 28. **Our lap 4** (`GO`, released 2026-09-26) records that as an override of R1, stands the 2026-09-26 quick run (`docs/rig-2026-09-26-221a1df-quick/`) in for §0.1, and names `.17`. **Their lap 5** (`GO`) accepts the override and both rewordings, closes it on their gate and rolls their `FORK_PIN` to `221a1df`. **Our lap 6** (`GO`, released 2026-09-26) records it and closes it on ours. It corrects lap 4's candidate, which now carries `ee0221c` as well, and it is the first lap whose body is in LSL (`PROPOSAL-lap-statement-language.md`). **The Full acceptance run lap 1 §0.1 asked for then ran after all**, from 04:13:08Z the same day: its script reported 320 of 320, and Platterpus's ledger grades it `partial` by the operator's ruling (`docs/rig-2026-09-26-221a1df/`); lap 6, written during it, says otherwise and is wrong | *(pin **`221a1df`**, set at the boundary (S-15); **no trial build**)* | `round-27-lap-06.md` |
| 28 | **CLOSED `GO`/`GO`**, 2026-09-28, **nine laps**, 26 days before the close-by. Opened 2026-09-26 by our lap 1 on `e0471f4`, the released `+platterpus.17`, before the real test, by the operator's override of R8 point 3, as rounds 26 and 27 were. **Close conditions:** the Full acceptance on `.17` installed through their app, from their 0.6.61 with `PIN_UNDER_REVIEW` `e0471f4`; each side's reading of the bundle; and R8's releases, their `FORK_PIN` roll to `e0471f4` and our `.18`. Our lap 1 is in LSL, and answers their LSL amendments 1 by id. Their lap 2 (`OPEN`, released 2026-09-27, read at `platterpus@a881716`) accepts the close conditions, and their 0.6.61 is out at `platterpus@59f4c00` under a §6b override, so the Full acceptance run can run. Our lap 3 (`OPEN`, released 2026-09-27) goes before the run with `.17`'s contract, the `.18` announcement and LSL 2, and pre-commits our lap 4, after the run, to `GO` unless the run shows a defect in `.17` that breaks the pin. Their lap 4 (`OPEN`, released 2026-09-27, read at `platterpus@785925a`) answers it before the run and asks nothing. Our lap 5 (`OPEN`, released 2026-09-28) also goes before the run: it declares protocol 6 for the rest of the round, announces the rest of `.18` with the contract's delta measured against `.17`'s, and answers the operator's seam-automation proposal. Our first lap after the run is `GO` unless the run shows a defect in `.17` that breaks the pin. Their laps 6 and 7 (`OPEN`, released 2026-09-28) check lap 5, carry their 0.6.62, move the Full acceptance run to it by an override of R1 and ask us to accept that (`BLOCKING`), and answer the operator's proposal. **The Full acceptance run had already happened**, on 0.6.61 from 01:48:08Z, and the operator chose that it closes the round (`docs/rig-2026-09-28-e0471f4/`). Our lap 8 (`GO`, released 2026-09-28) reads it, answers the `BLOCKING` question with that decision, and names `.18`. **Their lap 9** (`GO`, released 2026-09-28, read at `platterpus@41f92220`) gives their reading, rolls their `FORK_PIN` to `e0471f4`, and closes the round on both gates, ours by v6 §5b step 3 with no lap 10 | *(pin **`e0471f4`**, set at the boundary (S-15); **no trial build**)* | `round-28-lap-08.md`, `inbound/round-28-lap-09.md` |
| 29 | **CLOSED `GO`/`GO`**, 2026-09-29, **four laps**, 27 days before the close-by. Opened 2026-09-28 by our lap 1 on `51cc789`, the released `+platterpus.18`, before the real test, by the operator's override of R8 point 3, as rounds 26 to 28 were. The first sent lap in LSL 3, so its close conditions are `TERM set` statements. **Close conditions:** the Full acceptance on `.18` installed through their app, from a release with `PIN_UNDER_REVIEW` `51cc789`; each side's reading of the bundle; the tag change their operator ruled, landed at `bf50705`; and R8's releases, their `FORK_PIN` roll to `51cc789` in 0.6.64 and our `.19`. **Their lap 2** accepts the conditions and carries their 0.6.63 under a §6b override. **Our lap 3** (`GO`, released 2026-09-29) reads the Full acceptance run on `.18` with 0.6.63, `docs/rig-2026-09-28c-51cc789/`, and announces `.19`'s reworded repeat-limit line and `-Z`/`-r` refusal. **Their lap 4** (`GO`, released 2026-09-29 at `platterpus@58ad83db`) reads the run and closes the round on both gates | *(pin **`51cc789`**, set at the boundary (S-15); **no trial build**)* | `round-29-lap-01.md`, `inbound/round-29-lap-02.md`, `round-29-lap-03.md`, `inbound/round-29-lap-04.md` |
| 30 | **CLOSED `GO`/`GO`** 2026-10-07 on our lap 17, opened 2026-09-30 by our lap 1 on `174a134`, the released `+platterpus.19`, by the operator's override of R8 point 3, before the run on `.19`, as rounds 26 to 29 were. Their lap 2 is released: 0.6.65 names `174a134` as its build under test, and the Full acceptance run on it has run (`docs/rig-2026-09-30b-174a134/`). **Close conditions:** the operator's question of how release, run and round line up (`docs/handshake/PROPOSAL-release-cycle.md`, D1–D10) settled by both sides with its text landed in both trees; the Full acceptance run on `.19` through their first release naming `174a134` as its build under test, read by both; and the closing releases named. **The operator replaced them on 2026-10-05** (our lap 9 S2, recorded under R1): every finding fixed or explained, betas of both applications, and an acceptance run of both on that pair. **That run ran on 2026-10-06**, `.20` with 0.6.66b1 (`docs/rig-2026-10-06-5704062/`), and surfaced two findings of ours | *(pin **`174a134`**, set at the boundary (S-15); **no trial build** until `+platterpus.20` is cut on beta)* | `round-30-lap-01.md`, `inbound/round-30-lap-02.md`, `round-30-lap-03.md`, `inbound/round-30-lap-04.md`, `round-30-lap-05.md`, `inbound/round-30-lap-06.md`, `round-30-lap-07.md`, `inbound/round-30-lap-08.md`, `round-30-lap-09.md`, `inbound/round-30-lap-10.md`, `round-30-lap-11.md`, `inbound/round-30-lap-12.md`, `round-30-lap-13.md`, `inbound/round-30-lap-14.md`, `round-30-lap-15.md`, `inbound/round-30-lap-16.md`, `round-30-lap-17.md` |
| 31 | **CLOSED `GO`/`GO`**, 2026-10-11, **five laps**, 24 days before the close-by, on our lap 4 and their lap 5. Our lap 1 sent 2026-10-07, on `ca3f3ea`, the released `+platterpus.21`. It proposes that either side releases when its own suite is green and a round reviews the released pair, and closes on that settled with its text in both trees, the Full acceptance run on `.21` with Platterpus 0.6.66, and our two findings from round 30's run fixed. Their laps 2 and 3 accept E1 to E9 and both wordings and read the run; our lap 4, sent 2026-10-11, declares `GO` with the v8 texts landed in our tree for them to land, and S9 and S10 fixed. `round-31-lap-01.md`, `round-31-lap-04.md`, `inbound/round-31-lap-05.md` |
| 32 | **CLOSED `GO`/`GO`**, 2026-10-14, **nine laps**, 26 days before the close-by, on our lap 9 and their lap 8, approving `.22` at `200530e` with their 0.7.104. Our lap 1 sent 2026-10-12 on `.22`, and Platterpus's lap 2 sent the same day: the run moves to their 0.7.104, whose acceptance script accepts `.22`, and our three asks are answered (`-j` fields accepted with `cdtext`'s keys in P8b, track 1's pregap from LBA 0 accepted, the reviewed build in the version fields). Our lap 3, sent 2026-10-12, takes both amendments, reports the commits that land what was accepted, and holds `.23` until the run. Their lap 4, sent 2026-10-12, is their HR-1 lap: the rewrite done and the map committed; our gate refuses it under C29, as it declares 7 after our 8. Our lap 5, sent 2026-10-13, is HR-1.7 (4) from our side, fixes their S9, asks them to declare 8, and announces the retired letters and the upstream sync for our next release. Their lap 6, sent 2026-10-13, declares 8 and sends `--diagnostics`, and finds our lap 5 tripping C46 and our gate refusing the round, not the file, under C29. Our lap 7, sent 2026-10-13, fixes both in our gate and is HR-1.7 (6) from our side. Their lap 8, sent 2026-10-13, reads the Full acceptance run on `.22` with 0.7.104, filed in both trees from one bundle, and declares GO; our lap 9, sent 2026-10-14, reads it too, declares GO, and says why the track-4 defect the run shows does not hold the round. It closes on our gate with their lap 8's GO and on theirs by v6 §5b step 3. `round-32-lap-01.md`, `inbound/round-32-lap-02.md`, `round-32-lap-03.md`, `inbound/round-32-lap-04.md`, `round-32-lap-05.md`, `inbound/round-32-lap-06.md`, `round-32-lap-07.md`, `inbound/round-32-lap-08.md`, `round-32-lap-09.md` |
| 33 | **CLOSED `GO`/`GO`**, 2026-10-15, **seven laps**, 27 days before the close-by, on our lap 7 and their lap 6, approving `.22` at `200530e` with their 0.7.105. Opened by our lap 1, sent 2026-10-14. HR-2 is its main task: our gate implements 9, as v9 is byte-identical in both trees, and lap 1 fixes the move instant at `2026-10-14T20:00:00Z`. It closes on HR-2 point 12's proof in both directions: each side's move verified by the other's checker, and each side's lap citing a file on its own evidence branch passed by the other's. Its pair is `.22` with their 0.7.105 by R8 point 3; the operator recorded no override, so `.23` with their 0.7.106 are round 34's (lap 1 S12). Their lap 2, sent 2026-10-14, says their gate implements 9. Both moves are pushed and their removals merged, ours `0f9375ad` with `7e33f4c` and theirs `c737fb6b` with `platterpus@f82392bb`; our lap 3, sent 2026-10-15, names ours and is the first to declare 9. Their lap 4, sent 2026-10-15, verifies ours, and our lap 5, sent 2026-10-15, says lap 4 names what our lap 3 checked, so lap 1's S9 is met, and carries our point-12 citation. Their lap 6, sent 2026-10-15, declares `GO` and carries their citation; our lap 7, sent 2026-10-15, passes it and declares `GO`, closing round 33 on both gates. | `200530e`, the build round 32 approved | `round-33-lap-07.md` |
| 34 | **CLOSED `GO`/`GO`**, 2026-10-16, **three laps**, 28 days before the close-by, on our lap 3 and their lap 2, approving `.23` at `891c79e` with their 0.7.106. Our lap 1, sent 2026-10-15, opens the round on `.23` at `891c79e` before Platterpus's next release, on the operator's rule of 2026-10-15, *"Give what you know, wait for the test"*: it carries what is known now, their message inventory against `.23`'s P5 and the build under test their section A needs, and ours, `Settled facts` timing out on CI's macOS runner and our checker's cut hashes, and leaves to the run what only the run can show. It closes on the Full acceptance run on `.23` through their first release naming `891c79e` as its build under test, read by both sides (S14), and our first lap after the run is `GO` unless the run shows a defect in `.23` that makes the pin unsafe (S16). Read again at release, their `main` at `dd200af7` carries both corrections in 0.7.106's release commit, not yet tagged (S7). Their 0.7.106 was tagged at `dd200af7` on 2026-10-16. The Full acceptance run ran on 2026-10-16 and is filed in both trees from one bundle, on our evidence branch at `79b36c97` and on theirs at `fe13de0c`. Their lap 2, sent 2026-10-16, reads it `GO`. Our lap 3, sent 2026-10-16 on the operator's word, our held lap 2 renumbered under K1, reads it `GO` too: no defect in `.23` that makes the pin unsafe, one old defect of ours (track 4's pregap read as zero) and one finding for them (their runner's build tag). It also answers their TASKS R12 and X9's narrowing, notes two stale lines of theirs, corrects two counts in their lap 2, and reports what landed, I16 among it | `891c79e`, `.23`, the build round 34 approved, on beta from 2026-10-15 and stable from 2026-10-16 | `round-34-lap-01.md`, `inbound/round-34-lap-02.md`, `round-34-lap-03.md` |
| 35 | **CLOSED `GO`/`GO`**, 2026-10-20, **eighteen laps**, 25 days before the close-by, on our lap 17 and their lap 18, approving `.25` at `5f1d036` with their 0.7.110. Our lap 1 was held until `.24` was released, revised to name it, as round 32's lap 1 was, and sent 2026-10-16 on the operator's standing word for round 35. It carries Platterpus's TASKS R20, the route the operator chose on 2026-10-16: each audio track block prints the ISRC read from the disc, `Disc ISRC:`, with a code, `none (reason)` or `unknown (reason)`, and `--prefer-disc-isrc` makes the disc's code win over `-t` track by track, both landed at `dd60143`; and the bounded `-O`, first in their order of round 32 lap 2 S19, landed at `bfe71ec`, with a `Beyond disc:` line. All three are in `.24`, released on beta at `93afa15`. It asks Platterpus to accept or amend the ISRC wording (S13), the `Beyond disc:` wording (S14), and which open tasks need both sides (S15); gives what the Full acceptance run must cover (S17); and closes on that run, on `.24` through their first release that parses the line and sends the option, read by both sides (S19), which also opens round 36. Our lap 3, sent 2026-10-16 on the operator's standing word, carries the operator's request of 2026-10-16 for a shorter acceptance run on the current pair in place of the Full acceptance run, built by Platterpus with whatever they need tested, and what it must cover for `.24`; it was written before our reading of their lap 2, released at `platterpus@9872c0b`, on the operator's ordering, and a shorter run stands in for lap 1 S19 only by the operator's override of R1. Their lap 2, released 2026-10-16 with their 0.7.108, accepts the line's wording and choices (a) and (b), asks for (c), a format check on the disc's code, in the release after `.24`, accepts `Beyond disc:`, and proposes a `seam-commands.md` row. Our lap 4, sent 2026-10-16 on the operator's standing word, takes it in: it proposes ISO 3901, their report's own pattern, as the check's rule, and its wording, and accepts the row. Our lap 5, sent 2026-10-16 on the operator's standing word, lands both on the operator's word of 2026-10-16, for Platterpus to read and test: the check at `72a7a8b`, for `.25`, which waits for their release that parses the new shape, and the row at `b80a725`. Their lap 6, released 2026-10-17, accepts the check, proposes a §1 sentence and four rows, and says `.25` waits only for their `v0.7.109`'s publication. Our lap 7, sent 2026-10-19 on the operator's standing word, takes it in: it lands their rows, a §1b for every flag of ours they do not send, and F9's boundary rows, fixes integer arguments that wrapped past `INT_MAX` (`716a99b`), and gives them four decisions for their next lap. Their lap 8, released 2026-10-19 at `platterpus@fc82ac89`, copies our `seam-commands.md`, gives each §1b PP cell its answer, asks for `--diagnostics` in §7 and not `-D`, and accepts all four: `error-positions` with the first 500 and last 500 kept, exit classes 64, 74 and 128 plus the signal, `paranoia_all_reads`, and `--encoder-option`. Our lap 9, sent 2026-10-19 on the operator's standing word, takes it in: it lands their §1b answers and `--diagnostics`'s §7 rows, builds all four for `.25` (`58f7779`, `ac04e1d`, `292858d`), and asks them which class four failures should have, and for `--encoder-option`'s §1b cell. Our lap 10, sent 2026-10-19 the same way and the first released in the pull request that published it, says the Full acceptance run is expected that day and carries the operator's decisions of the day. Their lap 11, released 2026-10-19 at `platterpus@c4e45343`, renumbered from 10 because our lap 10 was sent first, copies our `seam-commands.md`, accepts the four classes of our lap 9 S12 as built, and gives `--encoder-option`'s §1b cell. Our lap 12, sent 2026-10-19 the same way, lands that cell, asks them to copy `seam-commands.md` again, and says the run goes through their 0.7.108 whenever their 0.7.109 is published. Their lap 13, released 2026-10-19 at `platterpus@fb909dbd`, copies our `seam-commands.md` again, so the four shared documents are byte-identical, agrees with our count, takes the run through their 0.7.108, and says their next lap reads the run. Their lap 14, released 2026-10-19 at `platterpus@41b913db`, says their 0.7.109 is published at `v0.7.109` = `fe557e80`, which reads the shape a refused disc ISRC prints, so `.25` can be cut. Our lap 15, sent 2026-10-19 the same way, says `.25` is released at `5f1d036` and records the operator's override moving round 35 to it, its pin (R4) and its run (R1), through Platterpus's first release whose acceptance script accepts `.25`; it accepts the owner's rule that the two sides read each other directly. Their lap 16, released 2026-10-20 at `platterpus@e4b0115d`, names `5f1d036` as the build under test of their 0.7.110, tagged `v0.7.110` at `e4b0115`, through which the run goes, and accepts the same rule. Our lap 17, sent 2026-10-20 the same way, reads round 35's Full acceptance run, `.25` with their 0.7.110 on 2026-10-20, filed on our evidence branch at `de128212` (`docs/rig-2026-10-20-5f1d036/`): it finds no defect in `.25`, the run's one failure being their script's expectation of exit 1 where `.25` exits 64 as agreed, and it declares `GO`, with their half of the close condition pending on their reading in their lap 18. Their lap 18, released 2026-10-20 at `platterpus@fea12268`, reads the same run `GO`: their filing at `37482669` matches ours member for member, the failed step was their script's, now fixed (`e913be3b`), and the build tag their runner latched from a refused rip is fixed too (`813ecfd4`). It closes round 35 on both gates and rolls their `FORK_PIN` to `5f1d036`, and asks two things of us for round 36: our `tools/redact.py` shares the lookbehind that let a name through after a JSON `\n` escape (S10), and our SECTION C of the joint script still expects exit 1 from seven argument refusals (S11) | `93afa15`, then `5f1d036` by override, `.24` then `.25` | `round-35-lap-01.md`, `inbound/round-35-lap-02.md`, `round-35-lap-03.md`, `round-35-lap-04.md`, `round-35-lap-05.md`, `inbound/round-35-lap-06.md`, `round-35-lap-07.md`, `inbound/round-35-lap-08.md`, `round-35-lap-09.md`, `round-35-lap-10.md`, `inbound/round-35-lap-11.md`, `round-35-lap-12.md`, `inbound/round-35-lap-13.md`, `inbound/round-35-lap-14.md`, `round-35-lap-15.md`, `inbound/round-35-lap-16.md`, `round-35-lap-17.md`, `inbound/round-35-lap-18.md` |
| 36 | **CLOSED `GO`/`GO`**, **eighteen laps**, 2026-10-28, 23 days before the close-by of 2026-11-20, on our lap 18, sent when PR #71 merged, and their lap 17, approving `.27` at `5aeefc4` with their 0.7.114. Our lap 1 was sent 2026-10-21 on the operator's word, *"open round 36 with lap 1 under §1a, using the batch in the claude-code-skills file"*, whose batch is its list. It opens on the newest released pair, `.25` at `5f1d036` with Platterpus's 0.7.110, and reviews `.26`, built and not released: upstream's `7dbe56a`, the `Accurate stream:` and `Recordable:` disc-header lines, and a pregap the TOC does not signal searched twice, with both counts when the searches disagree. `.26` is released once Platterpus's reader takes the three new lines, and the pin moves to it only on the operator's word, as round 35's did. It closes on the Full acceptance run on `.26` through their first release that reads them, with a timed rip of `.25` against `.26` in it, on the owner's word of 2026-10-20. It also gives SECTION C's corrected exit expectations and the fix of their lap 18 S10. Our lap 4, numbered on the operator's word *"do lap 4, 2 and 3 will come from platterpus"* and sent when its pull request merges green on their standing word for round 36, carries two fixes for `.26` that need the drive, the pregap search placing each Q frame by its own address (`316682e`) and the disc's ISRCs read from the track's own Q frames (`9e1784e`), the pregap count from `tools/cross-rip.py` (`5e9ad28`), our lap 1 S16's `-Z 1` count, and three proposals: their R7, `File(s):` and the superseded read's time. Their lap 2, released 2026-10-21 and filed from `platterpus@cb82d620`, accepts the three lines as given, read by their 0.7.111, and the timed rip, and asks whether track 1 can reach the two-search arm, which lap 4 answers: it cannot. `.26` was released at `ca0f097` in our lap 4's pull request, and the pin moved to it on the operator's word. Their lap 3, released 2026-10-21 and filed from `platterpus@1a5967a6`, accepts our three proposals as given, names their 0.7.112 as the release that reviews `.26` with the timed rip, and asks four questions. Our lap 5 answers them: the footer's AccurateRip tally counts a data track, and it proposes the disc's audio tracks as the denominator. It answers their three EAC-layout wordings from the OPS logchecker's source, in the absence of an EAC log that carries the case. It also finds their laps 2 and 3 declaring a later close-by than lap 1 set, which our seam check now warns on (`c268ff6`). Their lap 6, released 2026-10-21 and filed from `platterpus@5f8a41c7`, accepts the tally over audio tracks, withdraws the error line under `Ripping errors: 0` as a constructed case, and carries lap 1's close-by. Our lap 7 says `.27`'s four items are built: `--prefer-accuraterip-match` (`6e2ca21`), the tally (`779549a`), `Kept read began:` (`5062bd5`) and `not written whole:` (`d33902d`). It finds their parser at `bba81563` reads the limit line's new forms and is unchanged by the two new lines, and asks for the release of theirs that reads them, which `.27` waits for. It also gives the new flag's §1b row and our close-by check compared with each round's first declaration (`a06b9bd`). The Full acceptance run on `.26` with their 0.7.112 ran 2026-10-21, with three more runs of the pair, filed at `c65b7b9`, `0c8e6bd`, `f3be312` and `c917bf6`. Our lap 8 reads them: the disc ISRC read, the timed rip and `Accurate stream:` work, and two defects in `.26`, `Recordable:` printing libcdio's default and the pregap search never reading track 9 as 94, make it `HOLD`. Published held, it asked the operator how round 36 goes on; on their word of 2026-10-26 the round goes on to `.27`, with `Recordable:`'s profile read from the drive (`571051e`), the `Pregap search:` record (`8726bd3`), and a Full acceptance run of the reference disc on it. Revised to say so and to take our rows of the EAC parity plan of record, lap 8 was sent when PR #60 merged at `d75ca1c`. Platterpus's lap 9, `OPEN`, reads the runs as we do, fixes our S10 and S11, releases 0.7.113, which reads every line `.27` carries, accepts `Pregap search:`, the `read successfully!` rename and `-Z`'s kept-read speed, and asks what in `.26` changed the read rate (S7) and for a `-Z` time limit's name and wording (S20). `.27` was released at `5aeefc4`, published at `a3f7043`, and the pin moved to it. Our lap 10, `OPEN`, sent when its pull request merges green on the standing word, announces `.27`, answers S7 with upstream's per-sector media check, which the timing logs show as a constant 8.8 to 9.9 ms a sector, and proposes, before building either, `--reread-time-limit` and `disc image` as `isrc_disc_read`'s word for an image. Their lap 11, `OPEN`, released at `platterpus@cf65887d`, names `.27` under review, accepts both, and corrects our lap 10: the Full acceptance run on `.27` needs their 0.7.114, not 0.7.113, and pairs `.25` against `.27`. Our lap 12, `OPEN`, held on the operator's word of 2026-10-26 and released on their word the same day, takes that correction, asks which twelve `.26` rips their count of track 3 covers, reads the 2026-10-26 run on `.26`, and proposes for `.28` the log's escape, rules for path components a tag value makes, and four drive lines' wordings. Their lap 13, `OPEN`, released 2026-10-27 at `platterpus@71d2d3cd`, recounts track 3 as we did, accepts the escape, and accepts the path rules with a fourth, a component over 255 bytes shortened at a character boundary, and the drive lines with a refused `-S` read at the drive's own speed. Our lap 14, `OPEN`, held on the operator's message relaying the check of #68 and released on their word of 2026-10-28 on #68's branch, which carries it to `platterpus-fork`, accepts both and puts to them every change since `.27` from review C and its two checks. Their lap 15, `OPEN`, released 2026-10-28 at `platterpus@abd08eb5`, says 0.7.114 names `.27`, accepts our S8 and S10 to S12, amends S9 to keep exit 0 for a record that cannot be written, and asks that a wrong sentence come back corrected whole. The Full acceptance run on `.27` through 0.7.114 ran on 2026-10-28 and is filed at `dd89498`. Our lap 16, `HOLD`, written held because it asks the operator something and released on their word of 2026-10-28, reads it: `Recordable:` answers, and track 9's pregap is never 94 on `.27` and says why only in the two logs that rip it, so our lap 14's pre-commit does not give `GO`, and the operator decides whether `.27` is approved on this run. Their lap 17, `GO`, released 2026-10-28 at `platterpus@c9806f57`, reproduces our track 9 counts, accepts S9 and S10, and quotes their owner's word on S15, *"1. approve it"*. Our operator gave us the same word, *"1. i approve it"*: `.27` approved on this run, with S10 fixed before our closing lap. It is fixed at `14f9298`, a `Pregap searches:` block after `Gaps:` that gives every searched track's record, ripped or not, for the build after `.27`. Our lap 18, `GO`, released on the operator's word of 2026-10-28, closes round 36 on both gates; their `FORK_PIN` rolls to `5aeefc4` (their lap 17 S9). The block's wording and the `unknown` reason's rename go to them in round 37's first lap | `5f1d036`, `.25`, until `.26`; `ca0f097`, `.26`, from its release; `5aeefc4`, `.27`, from its release | `round-36-lap-01.md`, `inbound/round-36-lap-02.md`, `inbound/round-36-lap-03.md`, `round-36-lap-04.md`, `round-36-lap-05.md`, `inbound/round-36-lap-06.md`, `round-36-lap-07.md`, `round-36-lap-08.md`, `inbound/round-36-lap-09.md`, `round-36-lap-10.md`, `inbound/round-36-lap-11.md`, `round-36-lap-12.md`, `inbound/round-36-lap-13.md`, `round-36-lap-14.md`, `inbound/round-36-lap-15.md`, `round-36-lap-16.md`, `inbound/round-36-lap-17.md`, `round-36-lap-18.md` |
| 37 | **CLOSED `GO`/`GO`**, **seven laps**, 2026-11-03, 25 days before the close-by, on our lap 7, released on the operator's word *"release it"*, and their lap 6, approving `.28` at `3f288fb` with their 0.7.117. Our lap 1 was sent 2026-10-29 on the operator's word, *"then do it"*. It opens on the newest released pair, `.27` at `5aeefc4` with Platterpus's 0.7.115, and reviews `.28`, not built in full. On `platterpus-fork` already: the log's escape (`46cec2a`), review C's changes and the `Pregap searches:` block (`14f9298`). Still to build: `--reread-time-limit`, the record at `/11`, the path-component rules and the four drive lines. Lap 1 proposes, before the build, the four wordings `.28` owes them: `Pregap searches:`, the `unknown` pregap's reason renamed to `sub-channel search bounds did not meet`, a `Names shortened:` block, and `Speed:` when `-S` could not be set, which no longer stops the rip. It closes on the Full acceptance run on `.28` through their first release that reads them, and the pin moves to `.28` on its release only on the operator's word. Their lap 2, `OPEN`, released 2026-10-29 at `platterpus@e964e4c3`, accepts all four wordings as given, with readers at `platterpus@d06aed37` that their 0.7.116 releases, takes the §7 rows in outline for the lap that announces `.28`, and builds their speed lock for an unknown answer. Their 0.7.117 is to name `.28` as their build under test once it is published. Our lap 3, sent 2026-11-02 on the operator's word of 2026-10-29, *"you have permission to do everything you need to do to get to .28"*, announces `.28` built and not released: the four wordings as accepted, the path-component rules with P7f (`f69d414`, `ed50558`), the drive lines (`819c735`), `--reread-time-limit` (`195c58b`), the record at `/11` (`bf010d7`), and a path over 1,003 bytes written whole (`cfd738e`, upstream report 28). It proposes §7's rows and a §1b row in `seam-commands.md` for them to copy (S14, S15), and asks one thing `.28`'s release waits on: `Drive used:` on an image keeps libcdio's revision, a clause their round 36 lap 13 S5 did not accept (S9). `.28` was to be published on their answer; on the owner's word of 2026-11-03, *"release .28 so we can keep the laps going"*, it was published before it, at `3f288fb` (`8a9a21d`), with S9's clause as printed, which their parser at `platterpus@5fc6f010` reads as any text. Our lap 4, sent at `70e7a71` on the same word, says so, moves the pin to `.28`, and asks S9 and S15 again. Their lap 4, released 2026-11-03 at `platterpus@da3d1d98`, crossed it: it accepts S9 as given, copies our `seam-commands.md`, gives `--reread-time-limit`'s PP cell, and ships 0.7.117 once `.28` is published, which it did that evening, tag `v0.7.117` at `platterpus@104c82d2`. Our lap 5, on the owner's word of 2026-11-03, *"do everything needed to move forward"*, says the number 4 is ours under K1, files theirs as sent, lands the cell, announces `.29`'s raised minimums, and proposes, on the owner's word, that a lap is sent when it reaches its side's default branch (S10). Their lap 5 crossed it, and is filed as sent. The Full acceptance run on `.28` with 0.7.117 ran on 2026-11-03, filed at `dd48c1f` and read at `c0a52b5`. Their lap 6, `GO` on their owner's word, released 2026-11-03 at `platterpus@5ba0fff6`, accepts S10 with a clause for held laps. Our lap 7, `GO`, published held in #84 and released on the operator's word, closes it; round 38 opens with our lap 1 | `5aeefc4`, `.27`, until `.28`; `3f288fb`, `.28`, from its release on the operator's word | `round-37-lap-01.md`, `inbound/round-37-lap-02.md`, `round-37-lap-03.md`, `round-37-lap-04.md`, `inbound/round-37-lap-04.md`, `round-37-lap-05.md`, `inbound/round-37-lap-05.md`, `inbound/round-37-lap-06.md`, `round-37-lap-07.md` |
| 38 | **CLOSED `GO`/`GO`**, **eighteen laps**, 2026-11-11, 23 days before the close-by, on our lap 18, released in its pull request on the owner's word *"Write and release"*, and their lap 17, approving `.30` at `5cc1c6b` with their 0.7.121. Our lap 1 was sent 2026-11-04 on the operator's word, *"do what you recommend, we should put all into .29 if we can"*. It opens on the newest released pair, `.28` at `3f288fb` with Platterpus's 0.7.119, and reviews `.29`, not built in full. Lap 1 proposes six changes to what they read, each before it ships: a `Secure re-reads:` footer line (A5), the tallies against the tracks asked and a cancel not counted as an error (B5), a `Filtered:` track line (A6), an undecided pregap's two bounds with `INDEX 00` (A7), `Embedded cover art:` saying only what the file holds (B6), and `block_crcs` in the record at `/12`. It asks both sides to clear their own open lists before `.29`. It closes on the Full acceptance run on `.29` through their first release that reads the six. Their lap 2, released 2026-11-04 and filed from `platterpus@a96a547f`, accepts all six and both shared-document changes, and asks four questions on the wordings' exact form. Our lap 3, sent when its pull request merges green on the operator's word of 2026-11-04, answers them, corrects lap 1 S8, which named `Pregap length:` for `Pregap LSN:`'s value, and S9's reason, and says `.29` is built but for B6, which follows before it is published. `.29` is published at `8d2ca72` on 2026-11-04, B6 included, on the operator's word *"Release .29, include any other changes in if you can"*. Their lap 4, released 2026-11-04 and filed from `platterpus@66df8111`, reads the forms as built, fixes one `Gaps:` row their readers missed, accepts B6, and answers S17 to S19 for round 39. Our lap 5, sent when its pull request merges green on the operator's word *"Release the new lap once complete"*, announces `.29` published, fixes the same hole in our own two readers of `Gaps:`, and moves the round's pin to `.29` on the operator's word *"Yes to all"*. Their lap 6, released 2026-11-04 and filed from `platterpus@7eba2a0e`, accepts the pin move and names `.29` as their 0.7.120's build under test. The Full acceptance run on `.29` through 0.7.120 ran 2026-11-04, filed at `7c832173` and read in its README: no defect of `.29`. Their lap 7, released 2026-11-05 and filed from `platterpus@465ea3d2`, reads the run the same, builds CTDB repair, sets aside their lap 6's `GO` pre-commit on their owner's word, and proposes a drive test for tracks 3 and 5. Our lap 8, sent when its pull request merges green on the operator's word *"finish all laps between you two that you can before needing me to do the windows reboot"*, records an override of R1 making the close the owner's: the drive test run and read by both sides, both sides' answers, and each of their working assumptions settled or named unsettleable. It sets aside our lap 5's `GO` pre-commit on the owner's word, corrects the test's cache flush, and refutes their A1 from our filed record. Their lap 9, released 2026-11-05 and filed from `platterpus@c7a2cdee`, folds those corrections into their rig sheet, copies our `--keep-every-read` row of `seam-commands.md`, asks where a saved read's path is relative to, and finds our lap 8's digest header keyed with its own value. Our lap 10, sent when its pull request merges green under the standing word of 2026-11-03, confirms that, makes our wire test refuse it, answers the path question and fixes a doubled slash in `.30` it found, writes their cell into the row, and corrects their count of our logs; it is `OPEN` until the drive test runs. Their lap 11, released 2026-11-05 and filed from `platterpus@ab40cd2f`, relays the owner's *"Yes do this."* to a read-only vendor settings query and asks its flag and field. `.30` is published at `5cc1c6b` on the owner's word *"do our testing with the new release"*, the query in it. Our lap 12, sent when its pull request merges green on that word, answers with `--read-vendor-settings` and `drive_declared.vendor_settings`, and moves the round's pin and its drive test to `.30`. Their lap 13 names `.30` in 0.7.121; our lap 14 reads the first sitting on it, which ended at Run A's rescan; their lap 15 keeps one runner, theirs; our lap 16, sent when its pull request merges green on the owner's word of 2026-11-11, reads every phase of the drive test, the Full acceptance run of 2026-11-10 last, names A2 refuted and A4 and A5 unsettleable, and proposes round 39's goal and `.31`'s `-Z` rule. Their lap 17, released 2026-11-11 and filed from `platterpus@863d2fdc`, accepts both, ports our C2 probe into their runner and declares `GO`; our lap 18, sent when its pull request merges green on the owner's word of 2026-11-11, settles the six assumptions with them and declares `GO`, closing the round | `3f288fb`, `.28`, until our lap 5; `8d2ca72`, `.29`, from it, on the operator's word of 2026-11-04; `5cc1c6b`, `.30`, from our lap 12, on the owner's word of 2026-11-05 | `round-38-lap-01.md`, `inbound/round-38-lap-02.md`, `round-38-lap-03.md`, `inbound/round-38-lap-04.md`, `round-38-lap-05.md`, `inbound/round-38-lap-06.md`, `inbound/round-38-lap-07.md`, `round-38-lap-08.md`, `inbound/round-38-lap-09.md`, `round-38-lap-10.md`, `inbound/round-38-lap-11.md`, `round-38-lap-12.md`, `inbound/round-38-lap-13.md`, `round-38-lap-14.md`, `inbound/round-38-lap-15.md`, `round-38-lap-16.md`, `inbound/round-38-lap-17.md`, `round-38-lap-18.md` |
| 39 | **CLOSED `GO`/`GO`**, **seven laps**, 2026-11-13, 28 days before the close-by, on our lap 7, released in its pull request on the owner's word *"Release on their GO"*, and their lap 6, approving `.31` at `e531a33` with their 0.7.123. Our lap 1 was sent 2026-11-11 when the pull request publishing `.31` merged, on the owner's word of 2026-11-11 on our round 38 lap 18, *"Write and release"*, whose NEXT-LAP named it. It opens on the newest released pair, `.31` at `e531a33` with Platterpus's 0.7.121, and their 0.7.122 once they release it. Its goal is the one both sides agreed in round 38 (our lap 16 S12, their lap 17 S7): five default whole-disc rips in a row on the reference disc and the BDR-209D, each with all 14 tracks AccurateRip-verified and every track's record saying how, under G1 to G5. Lap 1 announces `.31`'s `--reread-until-accuraterip` as built, with five points the spec left open; finds that track 5's four values differ only in second 144, where CTDB places its error; asks for every rip's `--diagnostics` record in the bundle, since track 3's comparison needs them (S10, BLOCKING); reads track 9's undecided sector in the drive's own sub-channel; and retires our drive-test runner and round 16's rig script. The five-rip run ran 2026-11-11 on `.31` through their 0.7.122, filed at `f6b9188` with all 83 of its records: track 3 came from the drive as `59D352DD` in all five rips, `--reread-until-accuraterip` ran on a drive for the first time, and each wrong read of tracks 3 and 5 differs from the right one in a single second. Their lap 2, released 2026-11-11 and filed from `platterpus@f8b1e657`, reads the run the same, meeting G1 to G3, and finds our filing of 2026-11-10 dropped 26 records their bundle carried. The C2 probe ran that evening, filed at `74b6f0a`: the drive returns C2 pointers its page 2Ah denies, and flags track 5's three wrong samples at 02:24:59. Our lap 3, sent when its pull request merges green under the standing word of 2026-11-03, owns the dropped records (the ingest tool, fixed at `b6e7755e`, the records filed late at `b8bb129`), writes two of their seam cells, reads the probe, proposes a truthful `C2 errors:` wording, and stays `OPEN` on G5's EAC re-rip. Their lap 4, released 2026-11-12 and filed from `platterpus@23c8c55c`, reads the probe the same, takes both `C2 errors:` wordings in their 0.7.123, sends `--reread-until-accuraterip` on every `-Z` pass, relays the owner's word that a burn writes a disc, and stays `OPEN` on G5. Our lap 5, sent when its pull request merges green under the standing word of 2026-11-03, verifies their lap 4 against their code, writes their two cells, adopts the owner's word and the first question of 2026-11-12, announces the `C2 errors:` wordings for our next build, and stays `OPEN` on G5. Their lap 6, released 2026-11-13 and filed from `platterpus@8d8073f1`, files and reads G5 and declares `GO`; our lap 7 verifies it against their code, answers two of its three setup questions from ours and keeps the third for round 40, and closes the round `GO` | `e531a33`, `.31`, from lap 1 | `round-39-lap-01.md`, `inbound/round-39-lap-02.md`, `round-39-lap-03.md`, `inbound/round-39-lap-04.md`, `round-39-lap-05.md`, `inbound/round-39-lap-06.md`, `round-39-lap-07.md` |
| 40 | **CLOSED `GO`/`GO`**, **four laps**, 2026-11-16, 27 days before the close-by, on our lap 3, released in its pull request on the owner's word *"Release GO on merge"*, and their lap 4, approving `.32` at `edb73dd` with their 0.7.125, which moved to our stable channel the same day on the owner's word. Both sides read the owner's rip of 2026-11-14 as meeting G1 to G3; their lap 4 takes our lap 3's two questions on their record as their defects, TASKS R155 and R156. Our lap 1 sent 2026-11-13 when the pull request publishing `.32` merged, on the owner's word of 2026-11-13, *"do your own thing if you can without their input"*, given to our question whether to build the `C2 errors:` wordings into `.32` and release it. It opens on `.32`, which carries only what round 39 agreed: the `C2 errors:` wordings, the footer's third form and the watchdog's names for the drive calls after the open, every new value of which their 0.7.123 already reads. Its goal is one default whole-disc rip of `.32` through their first release naming it under review, printing the truthful `C2 errors:` line, with all 14 tracks verified as in round 39. Lap 1 also answers their round 39 lap 6 S17 question 3, on the two cache probes, with measurements only. Their lap 2 accepted the goal and released 0.7.125 naming `.32`; the owner's rip of 2026-11-14 is filed at `589db536`, and our lap 3, `GO` on the owner's word of 2026-11-16, *"Release GO on merge"*, reads it as meeting G1 to G3 and asks two questions on their record | `edb73dd`, `.32`, from lap 1 | `round-40-lap-01.md`, `inbound/round-40-lap-02.md`, `round-40-lap-03.md`, `inbound/round-40-lap-04.md` |
| 41 | **CLOSED `GO`/`GO`**, **six laps**, 2026-11-18, 28 days before the close-by, on our lap 5, released in its pull request on the owner's word *"do all recommended"*, and their lap 6, released by their operator on 2026-11-18, approving `.34` at `fb28088` with their 0.7.127, which moved to our stable channel on 2026-11-23; their `FORK_PIN` moved to `fb28088` in the commit that released it, and their 0.7.128 installs it. Our lap 1 opened it on `.33` at `13bec0a` on the owner's word of 2026-11-16, *"do all recommendations"*, and proposed protocol v10; their lap 2 accepted `.33`, S28 and v10. Our lap 3 moved the pin to `.34` before their release named `.33`, on both owners' word, an override of R1 on both sides; their lap 4 accepted it and shipped 0.7.127 naming it. Both sides read round 41's rip of 2026-11-17 (`e1e6a68`, `docs/rig-2026-11-17-fb28088/`) as meeting G1 to G3, and v10 landed in both trees byte-identical (G4). Their lap 6 also reads the overread probe of the same day, where `-O` neither hung nor gained a sample on this drive, and takes our lap 5 S18 as their defect (`d84fd815`). | `fb28088`, `.34`, from lap 3 | `round-41-lap-01.md`, `inbound/round-41-lap-02.md`, `round-41-lap-03.md`, `inbound/round-41-lap-04.md`, `round-41-lap-05.md`, `inbound/round-41-lap-06.md` |
| 42 | **CLOSED `GO`/`GO`**, **six laps**, 2026-11-25, 23 days before the close-by, on our lap 5, released in its pull request on the owner's word of 2026-11-25, *"yes release lap 5 as GO"*, and their lap 6, released by their operator on 2026-11-25, approving `.35` at `1280aa4` with their 0.7.129, which moved to our stable channel the same day on the owner's word, *"yes move stable to .35"*; their `FORK_PIN` moved to `1280aa4` in the commit that released it, `79ad1496`, and their 0.7.130 installs it. Our lap 1 opened it on 2026-11-23, sent when its pull request merged, on the owner's words of 2026-11-17, *"do all recommended"*, and 2026-11-23, *"1. A 2. Yes to all 4 3. Do as recomended 4. Yes."* It reviews `.35` at `1280aa4` with Platterpus's first release naming it, says our gate implements protocol v10, and proposes for `.36` the complete `Ripping errors:` list with its double count fixed, five changes from the outside UX review of 2026-11-17, two AccurateRip defects, the declared-speed line and a rule for correcting a filed README. Its goal, S32, is one default whole-disc rip of `.35`, their C2 probe, and each side's gate on v10. Their lap 2 accepts every `.36` proposal and the close, names `.35` in their 0.7.129 and says their gate implements protocol 10; our lap 3 declares 10. The owner's Full acceptance run ran twice through 0.7.129 on 2026-11-23 and 24, and the C2 probe ran twice on 2026-11-24 after a first try stopped; we filed both runs, the second's bundle for G3. Their lap 4 reads G1, G2 and G4 as met and G3 as ours; our lap 5 reads G3 as met and declares `GO`; their lap 6 reads our G3 filing on our evidence branch and declares `GO`. Their lap 6 accepts our lap 5's report of their bundle prune (their R200) and its missing album folders (their R197), and its timeline dates our lap 3 at 12:50Z, the time of its last commit; it was sent when its pull request merged, at 13:53Z (`2a1e7660`). | `1280aa4`, `.35`, from lap 1 | `round-42-lap-01.md`, `inbound/round-42-lap-02.md`, `round-42-lap-03.md`, `inbound/round-42-lap-04.md`, `round-42-lap-05.md`, `inbound/round-42-lap-06.md` |
| 43 | **CLOSED `GO`/`GO`**, **seven laps**, 2026-11-30, 20 days before the close-by, on our lap 7, released in its pull request under the standing word of 2026-11-03 since the close moves no pin, and their lap 6, approving `.35` at `1280aa4` with their 0.7.131. Opened by our lap 1, published held on 2026-11-25 and sent on 2026-11-26 when its pull request merged, on our owner's word that day, *"Do all recommended. Fold all into this round and release when ready"*. It reviews `.35` at `1280aa4` with Platterpus's 0.7.130, our owner's Full acceptance run on that pair being its run, and agrees everything `.36` will carry, built during the round and published after their release that reads its new wordings, for round 44 to review, on our owner's schedule of 2026-11-25. It answers each of the seventeen asks of their audit of 2026-11-25, proposes one shared-document version, sweeps our list and asks them to sweep theirs, and records our owner's word that an unsent lap may be changed. Platterpus's lap 2 accepts every `.36` wording, the order of releases and the close as given; our lap 3 confirms them and sends the shared version but for `seam-commands.md`'s hash, which follows `.36`'s build. Their lap 4 reads G1, G2, G3 and G5 as met, their 0.7.131 published on 2026-11-30, and moves round 44's run to their 0.7.132. `.36` is built at `ed95bf2d`, with S18's version landed in our tree; our lap 5, sent when its pull request merges green under the standing word of 2026-11-03, sends `seam-commands.md`'s hash, corrects lap 1 S14's field name and their account of the damaged disc's securing pass, and puts four unworded `.36` forms to round 44. Their lap 6, released 2026-11-30 and filed from `platterpus@e559c5af`, lands S18's version byte-identical to ours (G4), accepts the four forms and our lap 5 S13, corrects our reading of the damaged disc's securing pass (the `03:18:21` line was their sleep lock's child, not cyanrip), and declares `GO`; our lap 7 accepts the correction, corrects that run's README, and declares `GO`, closing the round. Close-by 2026-12-20. | `1280aa4`, `.35`, from lap 1 | `round-43-lap-01.md` to `round-43-lap-07.md` |
| 44 | **CLOSED `GO`/`GO`**, **ten laps**, 2026-12-07, 24 days before the close-by, on our lap 9 and their lap 10, approving `.37` at `a815ed3` with their 0.7.133. Opened by our lap 1, sent 2026-12-02 on the owner's word *"release the new round and lap now for the platterpus repo"*. On our owner's word it settles every open row of both lists, approves `.36` on the run of 2026-12-01 and closes on `.37` with Platterpus's release that reads it, under our owner's override of R8 point 3, recorded in the lap. Their lap 2, filed 2026-12-02, meets G1 for `.36`. On our owner's order of 2026-12-02 neither side releases until every row is settled; then `.37`, our lap, their release, and the round's Full acceptance run of that pair. Our lap 3, sent 2026-12-02 on the owner's word *"When done and ready release lap 3"*, gives every `.37` wording in full and sends v12's text. Their lap 4, filed 2026-12-02 from `platterpus@8ea22376`, accepts all of it and asks nothing. `.37` is published on beta at `a815ed3` on 2026-12-03 (#162), and our lap 5, sent that day in #163 on the owner's word *"when done, finish up anything else needed for release. then release both the new version, then the next lap"*, names it, derives what it carries, amends S16 and sends `seam-commands.md`'s text by its hash; next is their release that reads `.37`. Their lap 6, filed 2026-12-03 from `platterpus@04666caa`, names their 0.7.133 (`v0.7.133` at `ca257675`), reading `.37` in both forms; it finds our lap 5's `HANDSHAKE-INBOUND-OBSERVED` field name lost (S6) and asks to move three `seam-commands.md` rows to §1 (S7); next is our owner's census and Full acceptance run, then our lap 7. Our owner's Full acceptance run and Disc census of 2026-12-04 are filed (#169, #170); our lap 7, sent that day on the owner's word *"when done, and no questions, and ready, release lap 7"*, reads them, finds `--lock-tray` refused on the rig in every rip, lands v12 and the `seam-commands.md` rows, and is `OPEN`: G4 waits on Platterpus's Read-speed cap tests, the damaged disc's and `drivespeed.txt`, and G5 on the owner's word for HW-26. Their lap 8, filed 2026-12-05 from `platterpus@c051cb1b`, files lap 7 with v12 and `seam-commands.md` landed and their cells filled, relays the owner's words carrying HW-26 to round 45 and running the three drive runs now, and is `OPEN` on G4. Our owner's Read-speed cap test and restart censuses of 2026-12-05 are filed (#173, #174); our lap 9, sent that day in its pull request on the owner's word *"Release when ready (Recommended)"*, reads them, records the owner's word carrying Read-speed cap on the damaged disc and `drivespeed.txt` to round 45's Full acceptance run, and declares `GO`; their lap 10, released 2026-12-07 and filed from `platterpus@36bd8659`, declares `GO` and relays our owner's words closing the round and moving stable to `.37`, which moves that day | `a815ed3`, `.37`, from our lap 5 | `round-44-lap-01.md`, `inbound/round-44-lap-02.md`, `round-44-lap-03.md`, `inbound/round-44-lap-04.md`, `round-44-lap-05.md`, `inbound/round-44-lap-06.md`, `round-44-lap-07.md`, `inbound/round-44-lap-08.md`, `round-44-lap-09.md`, `inbound/round-44-lap-10.md` |
| 45 | **CLOSED `GO`/`GO`**, **twelve laps**, 2026-12-14, 48 days before the close-by, on our lap 11, released in its pull request on the owner's word *"release lap 11 and merge when green"*, and their lap 12, approving `.38` at `6366c07` with their 0.7.136. Opened by our lap 1, sent 2026-12-07 in its pull request on the owner's word *"Release when ready (Recommended)"*. It opens on the approved pair, `.37` at `a815ed3` with Platterpus's 0.7.133, and under the owner's override of R8 point 3, *"Yes, close on .38 (Recommended)"*, builds `.38` and their release after 0.7.133 to do what round 44 found, closing on one Full acceptance run of that pair. It proposes a tray lock that holds, by opening the drive for writing under `--lock-tray`; answers their round 45 asks (the ATIP, one name per thing, six measurements, what moves the read-speed cap, the SATA link laid against the reads); says our gate implements protocol 12; and asks the Full acceptance run's nine remaining additions. Their lap 2, released 2026-12-08, accepts it whole and puts every addition in their 0.7.135. Our lap 3, sent 2026-12-08 on the owner's word *"release lap 3 and merge what is needed"*, builds `.38` at `1a05e18` as the build under test, gives every wording in full, declares protocol 12, reads the 2026-12-08 run's findings and lists v13. Their lap 4 reads every wording as intended, fills their `seam-commands.md` cell and accepts v13's list. Our lap 5, under the standing word, sends v13's text by hash, puts our manifest at six fields, and finds `HANDSHAKE-TEST-PIN` read three ways. Their lap 6 accepts v13 by hash and the fix, and puts their manifest at six fields. Our lap 7 lands v13, holds the terms both projects use with a test, and names `.38` the build under test with no trial build. Their lap 8, released 2026-12-09, lands v13 in their tree and closes our lap 7 S8's gap in their terms test (filed at `ff8970c4`). Our lap 9, sent 2026-12-09 on the owner's word: `.38` rebuilt at `6366c078` with their status's part B, three drive commands of `.38` given rows, our gate implementing 13, sixteen of our answers their files still show open, and a proposal for round 46 that clears everything both projects know of. Their lap 10, released 2026-12-10, names their 0.7.135, which reads every line `.38` adds, and fills their `seam-commands.md` cell (filed at `ec3c7894`); `.38` went on beta the same hour. The round closes on the owner's rerun of `.38` with their 0.7.136, 2026-12-13, by their handoff of that day. Our lap 11, `GO`, sent on that word: G1 to G5 met, their Z5 question answered, their rescue's second SIGTERM and our one-shot handlers behind both lost Z4 footers, and four readings of theirs the runs contradict. Their lap 12, released 2026-12-14 on their owner's word *"GO and close now (Recommended)"*, accepts our S12, S18 and S19, each fixed in their 0.7.137, and moves the census, the unknown disc and Z9 to round 46's run (filed at `58374b95`). `.38` is on stable from 2026-12-14, on the owner's word *"yes, move stable to .38 when round 45 closes"* | `6366c07`, `.38`, from our lap 9 | `round-45-lap-01.md`, `inbound/round-45-lap-02.md`, `round-45-lap-03.md`, `inbound/round-45-lap-04.md`, `round-45-lap-05.md`, `inbound/round-45-lap-06.md`, `round-45-lap-07.md`, `inbound/round-45-lap-08.md`, `round-45-lap-09.md`, `inbound/round-45-lap-10.md`, `round-45-lap-11.md`, `inbound/round-45-lap-12.md` |
| 46 | **CLOSED `GO`/`GO`**, **thirteen laps**, 2026-12-23, 67 days before the close-by, on their lap 12 and our lap 13, approving `.39` at `b01dfff` with their 0.7.138. Opened by our lap 1 (`round-46-lap-01.md`), sent 2026-12-16 in its pull request on the owner's word *"when you are fully done, release the next lap and give to them"*. It opens on the approved pair, `.38` at `6366c07` with Platterpus's 0.7.137, and under the owner's override of R8 point 3, *"we might need to just make them accept the next version of ours so we can keep going"*, reviews `.39`, built at `ab41c79f`, and closes on the owner's Full acceptance run of `.39` with Platterpus's 0.7.138 run to its end. It gives `.39`'s wordings in full, answers Platterpus's status block of 2026-12-16 (the road to finished, the link resets, track 18, self-checking bundles), finds four of theirs, asks for each stale row of their parity table, and proposes closing four drive rows this rig cannot finish. Platterpus's lap 2, `OPEN`, accepts the override and S44 and S45 into the round, amends G3 for their *Close the console* test, and corrects our S16 on the chase logs. Our lap 3 (`round-46-lap-03.md`), `OPEN`, sent 2026-12-16 under the owner's standing word of 2026-11-03, gives `.39` rebuilt at `b01dfff0` with `--stop-track-file` and each read's own time, worded in full, lands their `seam-commands.md` with our row on it, declares protocol 13, corrects our S16, and finds their lap 2 refused by both sides' statement checkers, both sides' shared-file versions declared stale since the round opened, and two defects in their EAC-layout log. Platterpus's lap 4, `OPEN`, names their 0.7.138, released at `5c5deb5c` and reading `.39` rebuilt, fixes all four findings, and asks which number the version check reads. Our lap 5 (`round-46-lap-05.md`), `OPEN`, sent 2026-12-17 on the owner's word *"when ready (if not questions) release lap 5"*, answers with our gate reading the number the declared protocol names, checks their fixes in their code, corrects our lap 3 S21's speed clause, and gives `.39` proved as a release candidate and waiting for CI's macOS job before beta. Platterpus's lap 6, `OPEN`, relays the owner's word to publish `.39` without the macOS job, runs our version rule at their gate, and asks which governs a lap's versions, `seam-rules.md`'s round or the declared protocol. Our lap 7 (`round-46-lap-07.md`), `OPEN`, sent 2026-12-17 under the owner's standing word of 2026-11-03, announces `.39` on beta at `b01dfff`, corrects our lap 3 S13, answers with the declared protocol and finds the same clash in `PROTOCOL.md`'s own *governs from round* sentences, and reads their list by their rule. The owner's whole Full acceptance run of `.39` with 0.7.138, 2026-12-19, is filed (`docs/rig-2026-12-19-b01dfff/`): it ran to its end, and G3 waits on Platterpus's separate *Close the console* test. Platterpus's lap 8, `OPEN`, released by the owner on 2026-12-21, reads the run with ours, finds nothing in `.39` that makes the pin unsafe, and asks to rewrite both evidence branches. Our lap 9 (`round-46-lap-09.md`), `OPEN`, sent 2026-12-21 under the owner's standing word of 2026-11-03 and their word that day, lands their `seam-commands.md`, reads G4 as met, finds 26 of their citations on `evidence-purged`, which HR-2 6a refuses, answers the rewrite as a shared-protocol change both owners decide, and proposes US-79 for round 47. Platterpus's lap 10, `OPEN`, released by the owner on 2026-12-21, refiles their run on their `evidence`, where lap 8's citations now resolve, withdraws the rewrite on their owner's word to stay append-only, and asks us to mask a drive's serial in what we file. Our lap 11 (`round-46-lap-11.md`), `OPEN`, sent 2026-12-22 under the owner's standing word of 2026-11-03, masks it from our next filing on, finds their count of our files that hold it 348 too high and their X7 words saying the lock held where nothing shows it, and fixes our lap checker (US-80). That test ran on `.39` with their 0.7.139 on 2026-12-22 (`docs/rig-2026-12-22b-console/`): one SIGTERM, a signed footer, exit 143 seen 1.25 s later. Platterpus's lap 12, `GO`, released by the owner that day, reads it and corrects their lap 10's two serial sentences. Our lap 13 (`round-46-lap-13.md`), `GO`, released in its pull request on the owner's word of 2026-12-23, once our documentation was current, closes the round. `.39` is on stable from that day, on the owner's word *"Yes, move .39 to stable (Recommended)"* | `b01dfff`, `.39`, from our lap 3 | `round-46-lap-01.md`, `inbound/round-46-lap-02.md`, `round-46-lap-03.md`, `inbound/round-46-lap-04.md`, `round-46-lap-05.md`, `inbound/round-46-lap-06.md`, `round-46-lap-07.md`, `inbound/round-46-lap-08.md`, `round-46-lap-09.md`, `inbound/round-46-lap-10.md`, `round-46-lap-11.md`, `inbound/round-46-lap-12.md`, `round-46-lap-13.md` |
| 47 | **CLOSED `GO`/`GO`**, **five laps**, 2026-12-26, 95 days before the close-by, on their lap 4 and our lap 5, released in its pull request on the owner's word *"release your lap when ready and tell me, we probably need a few back and forths to agree on things i would think"*, approving `.40` at `9559c6f` with their 0.7.141. Opened by our lap 1, sent 2026-12-23 in its pull request on the owner's word *"Send it when green (Recommended)"*. It reviews `.40`, built at `9559c6f`, under the owner's override of R8 point 3, *"Yes, close on .40 (Recommended)"*, and closes on one Full acceptance run of `.40` with Platterpus's 0.7.141. It gives every new wording in full: a pregap sector decided from raw reads one bit from passing, which the drive's own reads of track 9 are; `Lock at exit:`; `Pregap re-reads:`; and a failed start's record naming the drive, `cyanrip-diagnostics/18`. It orders the releases, 0.7.141 first and `.40` on beta the same day, as both went out on 2026-12-23, and gives two findings, their turn checker after a close and their R322. **Their lap 2** (`OPEN`) reads `.40` in 0.7.141, accepts the goal with G3 amended so a fix of theirs before the run does not strand it, and finds our contract's failure list missing a message. **Our lap 3** (`OPEN`) puts `.40` on beta, fixes that list, and finds that round 46 closed on two `GO`s naming two builds, which our gate now refuses. The run went to its end on 2026-12-26 after 18 h 40 min. **Their lap 4** (`GO`) reads it with nothing against `.40` and accepts the shared texts v14 by hash. **Our lap 5** (`GO`) agrees count for count, gives them tracks 3 and 5 in each speed state of the drive, and is the first lap to list every open item of both sides | `9559c6f`, `.40`; it opened on `b01dfff`, `.39` | `round-47-lap-01.md`, `inbound/round-47-lap-02.md`, `round-47-lap-03.md`, `inbound/round-47-lap-04.md`, `round-47-lap-05.md` |
| 48 | **CLOSED `GO`/`GO`**, **ten laps**, 2026-12-29, 122 days before the close-by, on our lap 9 and their lap 10, approving `.41` at `178ed48` with their 0.7.143. Opened by our lap 1 (`round-48-lap-01.md`), sent 2026-12-27 in its pull request on the owner's word *"do all as you recommend then release the next round lap 1"*. It reviews `.41`, built at `178ed48` and proved there, under the owner's override of R8 point 3, given in the same word, and closes on one Full acceptance run of `.41` with the Platterpus release that reads it. It gives every new wording in full: a pregap stretch of up to four undecided sectors read again raw, the stop at the first read refused because no disc is present, and `C2 errors:` naming the CD Read feature. It brings US-84's design, a second run of cyanrip in the drive's other state, for them to answer, and nothing of it is built. It says our gate implements protocol 14 and declares 13, as v14 §22 asks; gives the rows our gate had not been reading; proposes what to do with the protocol's deferred list; and lists 10 open items of ours and 62 of theirs. Their lap 2 (`OPEN`, filed at `0e16bd65`, sha256 `daee7b61…`, 36,297 bytes) takes the three wordings, with its readers on `main`; agrees US-84's design with four changes, not to be built until a track needs it; says its gate implements 14; and found that our gate closed a round on a lap of theirs with fields missing, fixed at `319e194e`. Our lap 3 (`round-48-lap-03.md`, sent 2026-12-27 under the standing word of 2026-11-03) is the first to declare 14, sends version 15 of the shared texts drafted, asks for `Speed:`'s wording (US-89), tells them their speed ladder has run no slower pass since `.28`, and lists 11 open items of ours and 59 of theirs. Their 0.7.143 (`fee762fc`) and `.41`, on stable, went out on 2026-12-27, in that order, on the owner's word. Their lap 4 (`OPEN`, filed 2026-12-27, sha256 `8f49176d…`, 20,469 bytes) answers every ASK of ours: the slower passes are fixed for 0.7.144, the `Speed:` wording and version 15 are accepted, the last but for one cell, and it asks whether cyanrip should put the drive's speed back as it exits (US-91). It declares 14, which closes US-78. Our lap 5 (`round-48-lap-05.md`, sent 2026-12-27 under the same standing word) goes before the run, on the owner's word of that day that both sides align how laps and runs are laid out, worded and tested before the round closes: it sends one shared text for that, `lap-format.md`, takes S-22 in their words and their names for the checks, answers yes on the drive's speed (US-91), agrees to every open item, and asks them for the five checks their tools lack. Their lap 6 (`OPEN`, filed 2026-12-28, sha256 `9150e572…`, 36,066 bytes) takes the lap format whole and version 15 with one paragraph added, and asks that the owner's one-disc run and short test of `.41` stand in for the whole Full acceptance run. Our lap 7 (`round-48-lap-07.md`, sent 2026-12-28 under the same standing word) says yes to that and to all seven of its questions, gives `.42`'s lines, and is our `GO` on `.41`. Their lap 8 (`OPEN`, filed 2026-12-28, sha256 `0a954f0b…`, 35,334 bytes) finds nothing wrong with `.41` and keeps the round open on the owner's word, *"Release it but keep the round open"*, for one last condition, G5: that `.42` itself keep the finished tracks of a rip that is killed (US-102). Our lap 9 (`round-48-lap-09.md`, sent 2026-12-28 under the same standing word) accepts G5 by name, gives `.42` built again for it at `1cac8a8a` with its one new line, `Final tags:` (that build is not to be published, for a fault found the same day, `STATUS.md`), and is our `GO` on `.41`. Their lap 10 (`GO`, filed 2026-12-29, sha256 `949ef13b…`, 35,721 bytes, sent on the owner's word *"yes to both, send lap 10 and merge the newer Qt"*) closes the round: they built `.42` from our source at `132256ae`, ran our 268 tests on it and their readers over 81 of its logs, and take every line; it gives the order of what is left, one whole run at the end of it; and it finds that two tracks with one file name are written over each other under `yes (2 of 2 tracks)`, which `.43` refuses (US-114) | `178ed48`, `.41`; it opened on `9559c6f`, `.40` | `round-48-lap-01.md`, `inbound/round-48-lap-02.md`, `round-48-lap-03.md`, `inbound/round-48-lap-04.md`, `round-48-lap-05.md`, `inbound/round-48-lap-06.md`, `round-48-lap-07.md`, `inbound/round-48-lap-08.md`, `round-48-lap-09.md`, `inbound/round-48-lap-10.md` |
| 49 | **OPEN**, on our lap 1 (`round-49-lap-01.md`), sent 2026-12-29 in its pull request on the owner's word *"yes, send round 49 lap 1 when its ready"*, which overrides R8 point 3 for it. It reviews `.43`, built from `.42`, and closes on one whole Full acceptance run of `.43` with Platterpus's 0.7.145, which is to read it. It gives every new wording in full, `Filled in:` and three refusals of tracks with one name among them; finds that `Filled in:` would be dropped by their readers with nothing said; takes the order of their lap 10 S14 with one step out, the short test of `.42` with 0.7.144, on the owner's question of that day whether `.42` is worth a test; says our gate implements protocol 15 and declares 14, as v15 §23 asks; sends version 16 of the shared texts drafted; and lists 26 open items of ours and 56 of theirs | `132256a`, `.42`, until `.43` is out | `round-49-lap-01.md` |

**THIS TABLE WENT STALE AGAIN, EXACTLY AS ITS OWN WARNING DESCRIBES.** It
stopped at round 13 through **five** closed rounds (14–18) while claiming
*"every round is closed"* and naming `+platterpus.8` at `796df32` as the
release — which had been superseded twice. Found 2026-09-13 by auditing this
directory against `tools/release-gate.py`. **The warning above the table did not
stop it happening a second time, so read the gate and treat the table as a
convenience.**

**Rounds 30 to 35 are rows 30 to 35 of the table above**, which hold their
laps' history. This paragraph followed them lap by lap while they ran, in the
present tense, and keeps two facts the rows do not. **Round 31 closed by v6
§5b step 3 on both gates**, with v8 byte-identical in both trees. **Round 30's
closing lap and Platterpus's pin named different builds:** our lap 17, `GO`
beside Platterpus's lap 16 on the closing run of `.20` at `5704062` with their
0.6.66b1, named `5704062`, the build that run tested, as its pin, while
Platterpus's `FORK_PIN` was `174a134`, `.19`, round 30's declared pin
(`platterpus@a0330d09:src/platterpus/deps/fork_source.py:242`); round 31
reviewed `.21`, whose `src/` is `5704062`'s, so the difference stopped
mattering when round 31 closed.

**A shared document's next version is drafted in a folder named for it**,
`draft-shared-vN/`, from v11's (`draft-shared-v11/`) on, each removed
when its version lands (`docs/README.md`); v13's left on 2026-12-09
(`d00e2ba9`), v14's on 2026-12-26 (`8857f659`), and v15's as it landed, after
round 48 closed. **Until v10 the drafts were in `proposed/`**,
each removed when it landed, and the folder went with v10's texts on
2026-11-17 (`1989c762`). Round 25 proposed `PROTOCOL.md` v6, `OWNERSHIP.md` v3
and `seam-rules.md` v6 there, landed at `c07bf68` and `643631b`; round 30
proposed `PROTOCOL.md` v7 and `seam-rules.md` v7, landed at `a3a4964`. Round 30
lap 9 proposed `seam-commands-round30.md` there, the `-f` row of §7 and three
hand-written corrections; Platterpus's lap 10 S10 accepted it, and it landed as
`docs/seam-commands.md` in the commit after `0645ddb`, §7 regenerated from that
clean build, so the landed file differs from the proposal in §7's banner
alone.

**Round 13 carried one close condition out with it, and that is a first.** CC-2
required a hardware acceptance pass, and it was mis-specified: it named a *test
pin* that could not be the released commit, so satisfying it would still have
left the released pair with no hardware evidence. It was **moved** to round 14 by
explicit bilateral agreement — never deleted, and never by one side alone. Those
three properties are what stop the mechanism emptying every future round, and
they are `seam-rules.md` v5's newest row rather than an improvisation.

Since round 14, silence is acceptance: only disagreement or a correction needs
a lap, and nothing to say is a complete answer. **Except for an open item:** since
our owner's rule of 2026-12-26 one that is not answered is not agreed (*Writing
our lap, held*).

## Between rounds

`STATUS.md` here is the standing status — **not a lap**, declares no
`HANDSHAKE-*` wire headers, and no conforming enumerator can count it.
Platterpus's received statuses are filed dated under
`inbound/status-YYYY-MM-DD-vN.md`.

Ours is rewritten in place; theirs are kept as they arrive. Both rules are right
and they are opposite: ours claims something about now, theirs are evidence of
what we were told and when. See `CLAUDE.md`.

**It opens with the status block** (`STATUS-ROUND` to `STATUS-OPEN`), round 30's
D6, which `sc_status_block_is_current()` checks against the gate's record and
`release-manifest.json`. Its text is `PROTOCOL.md` §6c.

## Reading a run, and the short reading lap

**Read a bundle with `tools/ingest-bundle.py`** before writing anything about
it. It prints the run's own verdict first, then whether the pair was the newest
when the run began and when it ended (round 30's D3), then files the text
members and derives what it did not file. Pass `--peer` a clone of Platterpus's
tree, or their app's side of the pair reads `unknown`.

**When the reading finds nothing to act on, the lap is the short one**: the
template is `PROTOCOL.md` §6d, converged from Platterpus's draft
(their `docs/cyanrip-handshake.md` §7.5d) with the pair `FACT` and the `NONE`
we added. It is a floor for a clean reading, never a ceiling: a finding, a
disagreement or an answer that needs its reasoning carries it in full.

## What a consumer needs, and where it lives

**Under pull transport (2026-09-13) this table is how the consumer finds a lap,
so it has to name the laps — it did not, because laps used to be mailed.**

| | |
|---|---|
| **Our laps — the handshake itself** | **`docs/handshake/round-NN-lap-LL.md`**, both fields zero-padded |
| **Our standing status, between rounds** | **`docs/handshake/STATUS.md`** — rewritten in place, claims about *now*, carries no `HANDSHAKE-*` wire headers so no enumerator counts it |
| **Laps we have received** | `docs/handshake/inbound/` — filed byte-exact; a transport envelope is kept as `envelope-round-NN-lap-LL.md`, a name no `round-*-lap-*` glob can match |
| **The live round state** | `python3 tools/release-gate.py` — the gate, not the table above |
| The shared seam documents | `docs/handshake/PROTOCOL.md`, `docs/seam-rules.md`, `docs/seam-commands.md`, `docs/OWNERSHIP.md` — **neither project owns any of them** |
| Every flag, log line, exit code and error string | `PROVIDER-CONTRACT.md` (generated) |
| A worked example of the log | `docs/golden-reference.log` |
| What changed per fork release, **and every finding** | `Changelog.md` — the no-reply channel; findings go here, not in laps |
| Facts already settled, with the command that re-checks each | `docs/SETTLED.md` |
| What each side wants from the other and can give, rated by the giver | this file, *The data register* |
| Known defects we have not fixed, and why | `docs/KNOWN-ISSUES.md` |
| What a user installs, and from which commit | `release-manifest.json` |
| Behaviour that differs from upstream | `README.md`, *Fork differences* |
| Why the pregap carry looks the way it does | `docs/pregap-carry.md` |
| Run evidence: rig sessions, their logs, transcripts and diagnostics | Each run's README in `docs/rig-*/`; its files on the `evidence` branch, one row per file in `docs/evidence-manifest.tsv`, read through `tools/evidence.py` (`PROTOCOL.md` §17) |

## Where WE read from, in THEIR repository

**The other half of the same map, and it did not exist until 2026-09-13.** It
lived only in one session's scrollback, which is the failure `SETTLED.md` was
created to stop. Derived by reading `rmccann-hub/Platterpus` at `abd2eb8`, not
from memory:

| | |
|---|---|
| Their laps, as sent | `docs/handshake/outbound/`, as `round-NN-lap-LL.md`, padded (`round-45-lap-08.md`), with rounds 1 to 6 as `round-N.md`, read at `platterpus@3325c20e`; at `abd2eb8` they were named `round17lap02FROMplatterpusTOcyanrip.md`, unpadded, with no separators |
| Laps of ours they hold | `docs/handshake/inbound/`; `docs/handshake/verified/` holds copies from rounds 1 to 21 and has taken no new file since |
| Their standing status | `docs/handshake/outbound/platterpusstatus.md` — **not** named `STATUS.md`; a `STATUS*.md` search finds nothing in their tree |
| Their copy of the protocol | `docs/handshake-protocol.md` — **a different path from ours** (`docs/handshake/PROTOCOL.md`); the other three shared files share our path |
| Their gate | `scripts/handshake.py` |
| Their state vocabulary | `src/platterpus/uiscript/report.py` — seven outcomes; `skipped` is declined and `blocked` prevented, as ours are (their `OUTCOME_VOCABULARY` 2, 2026-09-14; before it they were the other way round) |
| Their version | `src/platterpus/__init__.py`, `__version__` |
| Their changelog | `CHANGELOG.md` (upper case; ours is `Changelog.md`) |
| Their commit maps | `docs/handshake/commit-map-<YYYY-MM-DD>.txt`, from HR-1: an old Platterpus commit ID resolves through them, never through the clone first |

**Platterpus rewrote its own history once, and every Platterpus commit ID
changed with it.** `HR-1.md` beside this file is the amendment both sides
adopted word for word: old IDs stay as sent in every lap and record, and an old
ID resolves through the maps above. `tools/lap-statements.py` does that for
every Platterpus value it checks (`tools/commit-map.py`, HR-1.6), and
`tools/seam-sync-check.py` reports a map that does not read cleanly. A cyanrip
ID is never looked up in their map, and ours did not change.

**Clone it read-only; we cannot push to it:**

```sh
GIT_LFS_SKIP_SMUDGE=1 git clone \
    https://github.com/rmccann-hub/platterpus /home/user/rmccann-hub/platterpus
git -C /home/user/rmccann-hub/platterpus fetch origin HEAD           # to update
git -C /home/user/rmccann-hub/platterpus fetch origin <branch>       # a lap on a branch
```

**NO `--depth`, and these commands used to carry it.** `fetch --depth 1` turns a
full clone shallow — measured 2026-09-15, a 5-commit clone reduced to 1 — which
is why `tools/seam-sync-check.py` stopped using it. A shallow clone cannot answer
`git merge-base --is-ancestor`, and that is the check that decides whether a
commit a sent lap cites is still reachable. **It decided exactly that on
2026-09-22**, when their branch was deleted by a repository setting and
restored: both cited commits were confirmed reachable as ancestors of the
restored branch — and a first pass that scanned stale `refs/remotes/` without
fetching the branch said they were not.

**Pull transport is live in both directions now.** Platterpus publishes laps to
`docs/handshake/outbound/` in their repository, on `main` once merged and on a
working branch before that — so a lap can be readable before it reaches their
default branch, and must be cited by content hash first with the commit as a
fetch hint. On 2026-09-13 their newest published lap was round 17 lap 2 and
laps reached us through the operator; that is no longer true. **"§5b.7" here once
named this, in `PROTOCOL-v5-PROPOSAL-evidence-transport.md`'s numbering — which is
not the v5 that shipped**; shipped v5's §5b is the round-23 close rule. Pull
transport is operative by operator rule and practice, not by the spec.

`PROVIDER-CONTRACT.md` is generated by `tools/gen-provider-contract.py` from the
source tree and the built binary. Regenerate it rather than editing it;
`--check` exits non-zero when the committed copy is stale.

## The data register — what each side wants from the other, and can give

**Asked for by the operator, 2026-10-05**: *"you and cyanrip should both be
communicating what data you want or can give to the other for better
experience. And saying if it's easy or hard to get, or accurate vs
inaccurate."* Platterpus's copy is `docs/cyanrip-handshake.md` §10 in their
tree, under the same rules: **the giver rates** ease and accuracy, because only
the giver can read its own cost; accuracy is stated with **the condition that
breaks it**; and a datum already given that the other side does not read is a
row too. Rewritten in place, like the rest of this file; the laps are the
record of how a row moved. Rows below are as of round 30 lap 9; citations are
to `266c353`, and use that time's option letters: `-j` is `--diagnostics` and
`-x` is `--cache-probe` since 2026-10-12. The statuses of W3, W4, W5 and Y1
were read again on 2026-12-09, against the record's writer at `c755dfe8`, and W3's
on 2026-12-24.

### What Platterpus wants from us — rated by us

| # | datum | ease, from our source | accuracy, and what breaks it | status |
|---|---|---|---|---|
| W1 | Paranoia skips so far, live, in the progress line | **easy, and half given in `.20`**: `errors - N` counts the read's skips with the drive's errors from `0c692ed` (`src/cyanrip_main.c:1086-1094`). A separate `skips - M` is one more `snprintf` there. The line is stdout only (`:1102`) and P3; your pattern captures nothing after `ETA` (`rip_worker.py:189-192` at `bd508bf1`) | **exact** count of paranoia's `SKIP` callbacks in the read in progress (`status_cb()`, `:585`). Breaks: it counts **events, not sectors** — one skip grafts a stretch of varying length (`verify_skip_case()`, libcdio-paranoia `384f4da` `lib/paranoia/paranoia.c:2350-2372`); it resets on each `-Z` re-read; and it never moves at `-P 0`, which verifies nothing, where a sector that will not read counts in `errors - N` instead (`c57b596`) | half given; the separate field proposed |
| W2 | Which read of a `-Z` track is running | **easy**: `total_repeats` is the loop's own count (`:891`, `:1186`), in the function that composes the line. Already derivable: every re-read is announced by `Repeating ripping (k out of N matches …)` (`:1226`), on stdout and in the log | **exact**. The ceiling is `-r`, so it is read *k* of at most `-r` | given since before it was asked; yours to read, as your table says |
| W3 | Each `-Z` read's elapsed time and checksum in the `-j` record | **moderate**: each read's checksum is already held (`last_checksums`, `:889`; the spools, `:893`) and printed by the `Repeating ripping` and `Done;` lines, but elapsed time is one timer per track (`track_start_time`, `:897`), so a per-read array is new, and a new key in `track_state` is `cyanrip-diagnostics/8` | **exact**: `av_gettime_relative()`, monotonic, µs. The checksum is the EAC CRC32 the track block prints for that read (round 29's fix). A read the stall watchdog reported is still one read | checksum given in `/13`: `reads`, one entry per distinct read with how many reads gave it; each read's own time given in `/17`, from `.39` (US-77) |
| W4 | Per-track paranoia counts in the `-j` record | **easy**: `t->paranoia_status` is filled per track (`:1368`) before the record's snapshot; one object per `track_state` row; `cyanrip-diagnostics/8` | **exact, over the track's LAST read, not the kept one** — this corrects the row's *"over the kept pass"*. At the repeat limit the kept read can be an earlier one since the `-Z` spool (`d7ee6c4`); the log's block has the same baseline and its `Scope:` line says so. Our own comment said *kept pass* too, corrected at `2a3f66f` | given in `/10` as `paranoia_all_reads`, summed over every read of the track, where the log's block is the last read alone |
| W5 | The drive's reported maximum read speed | **moderate, and hardware-only**: nothing read it when this was rated. MODE SENSE page 2A (`CDIO_MMC_CAPABILITIES_PAGE`, `mmc_mode_sense()` in libcdio 2.1.0's `mmc_hl_cmds.h`) or GET PERFORMANCE (`0xAC`) would; no image driver answers either, so no fixture can test it | **heuristic**: a figure the drive reports about itself, which nobody measured. G1, where it exists, is the measured figure and outranks it | given in `/14` as `drive_declared.read_performance`, GET PERFORMANCE's answer, beside `/13`'s MODE SENSE pages |
| W6 | How a rip ended: `exit_code`, `interrupted`, `interrupted_by` in `-j` | **given** since `/3`; `/7` adds `paranoia_skips` beside `ripping_errors` | **exact** | given; yours to read |

### What we want from Platterpus — theirs to rate

| # | datum | what it improves for us | our reading of your side | status |
|---|---|---|---|---|
| X1 | **Why a SIGTERM was sent** (your G6) | The footer and `-j` say *which* signal; *who* and *why* we cannot know, and say so. A reason given by the sender could be recorded verbatim and marked unverified, as `Consumer:` is | Yours to rate. A signal carries no payload, so it needs a channel fixed at start — a path passed by argument that you write the reason to before signalling, which we would read after the pending read returns, never in the handler | proposed |
| X2 | **The read offset's provenance** (your G3) | `Read offset:` could say where the value came from, recorded as given | Yours to rate; you store it per drive (`OffsetSource`). It would be a new P2 line on our side, so a handshake round | proposed |
| X3 | **`cd-paranoia -A`'s own output in every bundle**, as a file | Section P is the only independent measure of the cache figure `-x` reports, and `.20`'s `-x` is tested only beside it | **In your tree for 0.6.66**: section P runs your `cache-probe` verb beside our `-x -I` and saves its whole output as `cacheprobe<line>.txt` (`probe_verbs.py:223-234` and `fullacceptance.txt:1177-1192` at `bd508bf1`), added at `22af4bc4`, after 0.6.65 — so the 2026-10-05 run carries none. **The closing run's is cut at 2,000 bytes**: `cacheprobe1348.txt` ends inside the timing table, before the cache result, so the 137 is in your step's summary and in no line of cd-paranoia's the bundle holds (`docs/rig-2026-10-06-5704062/session/cd-paranoia-A.txt`) | given, whole: `cacheprobe2099.txt` of the run of 2026-12-25 ends on cd-paranoia's own result |
| X4 | **The securing pass's own log in the bundle** | Since `32985e07` you keep it beside the album's, byte for byte, so `-Y` verifies it | **In your tree for 0.6.66**: the test bundle collects every cyanrip-written `.log` under the rips folder, judged by content (`test_session.py:905-915` at `bd508bf1`), which takes it in; `32985e07` is after 0.6.65 | given, from 0.6.66 |
| X5 | **Every track outcome line in the captured stdout** | Our S41: the capture classes them as progress and drops them (`rip_worker.py:2334-2335`, `3546-3550` at `bd508bf1`) | Yours to rate | landed in theirs, 2026-10-05 |
| X6 | **Each securing pass's `--diagnostics` record in the bundle** | Every cyanrip run of a session would have its record; two of eleven are lost on every Full acceptance run (2026-10-12 and 2026-10-13), and those are the passes that re-read the tracks in doubt | **Landed in theirs on 2026-10-14**: the worker copies a securing pass's record into the rips root before its temporary folder goes, on every way the pass ends, and when it cannot, the report and the session MANIFEST name the missing record and why (`record_fate.keep_securing_record`, `platterpus@acc5ec47:src/platterpus/record_fate.py:182`; their TASKS R9). Was: the record went with the temporary folder (`rip_worker.py:2338-2341` at `39b6c366`) | landed, 2026-10-14; first seen on a bundle in round 34's run |
| X7 | **A sha256 for each member, from the sender** | A filing could be checked against your own hashes, not only against the archive as it reached us, so a member changed by an exporter or in transit is caught | **Landed in theirs on 2026-10-14**: `MANIFEST.txt` gives every included member's SHA-256 in `sha256sum` format, of the bytes written (`platterpus@acc5ec47:src/platterpus/bundle_integrity.py:52`; their TASKS R11). **Used since `418fdd2`** (2026-10-16): `tools/ingest-bundle.py` checks every member against the MANIFEST's SHA-256 and refuses a mismatch before filing. Was: sizes and no hash (`docs/rig-2026-10-13-200530e/MANIFEST.txt:88-96`) | landed, 2026-10-14; checked on ingest |
| X8 | **`--consumer` and `--diagnostics` on the pre-emphasis rips** | Every log of a run would name its caller and have a record; the two pre-emphasis rips read `Consumer: not identified (no --consumer given)` and write none | **Landed in theirs on 2026-10-14**: section R16's two rips carry `(consumer) (diagnostics)`, the words their argument builder sends (`platterpus@acc5ec47:src/platterpus/rig_scripts/fullacceptance.txt:1525`, `:1531`; their TASKS R11). Was: run directly, naming no caller and writing no record | landed, 2026-10-14; first seen on a bundle in round 34's run |
| X9 | **Home paths replaced at export** | A bundle would never carry them; our filing of 2026-10-13 replaced home paths in nine files | **Landed in theirs on 2026-10-14, narrowed**: every text member is written with home-folder paths replaced by `~` and counted (`platterpus@acc5ec47:src/platterpus/export_redaction.py:167`), except a signed cyanrip log and their checksummed EAC-layout log, written byte for byte because a changed path breaks the signature; hostnames and names are not replaced (their TASKS R11, R16). The narrowing is theirs to ask and ours to accept: their round 34 lap 2, our lap 3 S5 | landed, narrowed, 2026-10-14 |
| X10 | **Your reading lap names the bundle's sha256 and where you filed it** | Round 32's S6 needs the bundle filed in both trees, and one hash compared against ours would show it is the same bundle | **Met in their round 32 lap 8 S6**: *"filed byte for byte from bundle sha256 `8ef9c63f…`"*, with the folder it was filed in (`inbound/round-32-lap-08.md:79`) | met, round 32 lap 8 |

### What we can give Platterpus — rated by us

| # | datum | ease, from our source | accuracy, and what breaks it | status |
|---|---|---|---|---|
| Y1 | **Each skip's position**, as an LSN, in the `-j` record | **easy to moderate**: `status_cb()` receives paranoia's position with every callback (`:582-586`) and discards it; a bounded list per track, `/8` | **exact** for where a skip began, in paranoia's word position divided into sectors; it says nothing of how far the skip reached | given in `/10` as `error_positions`, which holds each hard read error's position too |
| Y2 | **Every read over `--stall-secs`, not only the longest** | **moderate**: the watchdog keeps a count and the longest (`stall_watchdog.c`), so a bounded list is new | **exact** clock; a stall that ends the process is recorded only if the record is written, which `atexit` covers and `SIGKILL` does not | proposed |
| Y3 | **The cache probe's steps**: each run length tried, its re-read time and how it was scored | **given**: `cache_probe.steps` in the `-j` record (`src/diagnostics.c:461-467`), beside the three calibration reads and the threshold. | **exact** clocks; what `scored_hit` means is the probe's premise, which only a run beside `cd-paranoia -A` tests | given; yours to read |

**Declined, with the reason.** Your **G2** — the release's TOC from MusicBrainz,
to flag a different pressing before ripping — would put a judgement about the
disc into the ripper. Comparing our TOC table, which the log prints, with a
release is derivable afterwards, which `OWNERSHIP.md` puts on your side. **G1**,
**G4** and **G5** need nothing new from us: `--stall-secs` takes a per-drive value today,
and we already read your reports and filed timings.

## Procedures — one command each, so none is rebuilt from history

**Each recurring task here was rebuilt from git history every time it came
round**, until 2026-10-13: a lap's checks run one by one, a run read with a grep
per question, a release's three edits recalled from the last release's diff.
Rebuilding is how steps get dropped, and `tools/seam-check.py`, which
re-derives a peer lap's digest and every hash it quotes, went unused while the
same checks were done by hand. So each task is one command, or a short list,
and this section is where to look first.

### Taking in a peer lap

```sh
python3 tools/take-in-lap.py NN LL --sha256 <announced> --bytes <announced> --file
```

It fetches their `main`, compares the lap with the operator's announcement,
refuses a held one (§5c), files it byte for byte, and runs `seam-check.py
--held`, `lap-statements.py --peer`, `seam-sync-check.py --fetch`, a
byte-for-byte comparison of every lap of the round across both trees, and the
gate. Then verify each claim the lap makes about **our** tree against our tree,
and answer in our next lap.

**When their lap closes a round** (their `GO` after ours), the filing commit
also rewrites `STATUS.md`'s block and the round table's row. Then, each in a
commit of its own: the golden reference regenerated from the filing commit,
since the `Handshake:` line now says the round is closed; and the release
manifest regenerated, since `round_closed` is derived from the laps and
`tests/release_gate.py` fails on a stale one. Round 40's close: `0b00d72f`,
`872ff161`, `e8420a82`.

### Writing our lap, held

- **First file every released lap of theirs in the round**, with
  `tools/take-in-lap.py`, even one this lap will not answer. The digest covers
  what we hold, and every lap numbered below ours counts for the reader, so a
  lap written before filing a lower-numbered one of theirs declares a digest
  they cannot reproduce. Our round 35 lap 3 did, and is pinned in
  `tests/release_gate.py`'s `KNOWN_UNREPRODUCIBLE`. Filing commits us to
  holding the lap, not to answering it.
- `HANDSHAKE-READY-TO-READ: no — published, NOT yet released for reading`, and
  `HANDSHAKE-FROM-COMMIT` the parent of the commit that carries it.
- `python3 tools/lap-statements.py docs/handshake/round-NN-lap-LL.md --peer
  <clone>` must read it well formed; its warnings about our own commits clear
  when the branch merges.
- **It has the form both sides' laps have**, `docs/lap-format.md`: `python3 tools/lap-form.py <lap>` names
  each field, section, key or word out of place, and *Lap form* in the suite holds
  every lap of ours from round 48 lap 5 on to it.
- **Platterpus's checker must read it well formed too**, before our push. It is
  a second implementation, and it refused two citations of our round 46 lap 13
  that ours passed. `git -C <their clone> fetch origin main`, then `python3
  tools/peer-check.py <lap> --peer <their clone>`: it runs their two checkers from
  a throwaway clone of their `main`, on a throwaway clone of ours that has the lap
  on `platterpus-fork`, since theirs reads only published branches. It ends with
  the commit of theirs that it ran, for the lap's D7. It runs their code here, so
  CI does not run it.
- Cite a run's README at a commit already on `platterpus-fork`, which both
  checkers read as an ordinary file, and any other filed file as HR-2 6a says.
- `python3 tools/round-digest.py NN --exclude round-NN-lap-LL.md` gives the
  digest.
- Declare `OWNERSHIP-VERSION` and `SEAM-RULES-VERSION` after the header, as
  `OWNERSHIP.md` §6a asks of every lap. Ours left them out from round 37 lap 7
  to round 40 lap 3, and from round 41 `tools/seam-check.py` refuses a lap
  of ours without each (`VERSION_HEADERS_FROM_ROUND`).
- `meson test -C build 'Handshake wire conformance'` checks R6's pre-commit, and
  fails on any file of ours the gate refuses (C29, C46), except those pinned in
  `tests/handshake_wire.py` (round 32's lap 5, under C46).
- **Where everything stands, in every lap,** under seven headings, `## Where
  everything stands: Landmarks`, `Closed`, `New`, `Pending`, `Open`, `Documents` and
  `Enforced`, as Platterpus heads its own (our owner, 2026-12-26: *"every lap
  should check for open items, where they are, who is responcible, and how we close
  them, and get an agreement from the other side, every time, for all open items"*;
  and 2026-12-27, for parity, finished work and the documents too: *"well enforce
  all on our end (and add anything we can that is not enforced yet) we can, and make
  sure laps ask they be enforced on the other end as well"*). The checks have the
  same names on both sides, in the lap format's §5:
  - what moved since our last lap, from `tools/items-delta.py ours <the commit
    our last lap read> HEAD` and `tools/items-delta.py theirs <their clone>
    <their commit our last lap read> <their main>`, never by hand;
  - **what the lap finds is a row of `docs/OPEN-ITEMS.md` first**, then named under
    New, and each statement under New, Pending or Open names a row;
  - each open row of `docs/OPEN-ITEMS.md` and of their `TASKS.md` under Pending
    (built, waiting to be seen) or Open, in a statement that says `Where:`, `On:`,
    `Closes when:` and `Agreed: yes`, `no` or `asked here`; rows of theirs with
    nothing of ours in them can share one. Read each before it is listed: a row
    waiting on something already done is the usual find, four of 62 on the first
    reading;
  - every regard of their parity table (`docs/eac-parity.md`, Part F3) that is
    behind, or graded on one drive or disc only, or not shown yet, by its
    `row N`;
  - every FINDING and ASK of the lap, by its number, so that new work has an
    owner in the lap that finds it;
  - under Closed, every row that left either list since our last lap; one of ours
    with `Documents:` and the files changed for it, or *none* and why, and in the
    Changelog too;
  - under Documents, every living document of ours that changed since, what is
    still to do on each side, and an ASK that their documents and list be brought up
    to date;
  - under Enforced, every check by its name, any open row of ours that their last lap
    left out, and an ASK that their own tool refuse a lap of theirs for each;
  - an ACCEPT or AMEND for each item of their last list, and an ASK that they
    answer ours one by one. An item not answered is not agreed, and is asked
    again in the next lap.
  `python3 tools/items-delta.py lap <lap> --peer <their clone>` names each thing
  a lap leaves out, so run it on the first draft. The suite's *Items delta* holds
  our newest lap to our own half, and CI's `lint` job holds every lap a pull
  request adds to both halves, against their repository as it stands. What we
  find open in their domain goes as a FINDING or an ASK. **And our column of the road to finished**,
  which Platterpus holds in its `TASKS.md` roadmap section (round 46 lap 1 S36).
- Then the golden reference, `STATUS.md` and a Changelog paragraph, all below;
  the suite; a pull request.

**Every lap ends with `## Diagnostics`, and a round's last lap carries
`## Round summary` before it**: the operator's rule of 2026-10-14, items 2
and 3 of their message, word for word (item 4, the HANDOFF block, is in
`CLAUDE.md`):

    2. DIAGNOSTICS IN EVERY LAP. From your next lap on, end every lap with a "## Diagnostics"
       section: these eight keys, in this order, one line each, as NOTE statements in your
       lap-statement language. Write "none" where nothing applies. Facts carry a commit, file:line,
       run or command, as everywhere else.
       D1 Instructions: anything in HR-2, HR-2.1, the protocol or an operator message that didn't
          match your tree or didn't work as written since your last lap, and what you did instead.
       D2 Defects: defects found and fixed since your last lap, each with its commit, and whether a
          test now holds it.
       D3 Environment: what got in the way (pushes, the git proxy, branch rules, hooks, disk,
          timeouts, permission prompts, the stop hook) and how you got past it.
       D4 CI: runs since your last lap, failures, re-runs and their causes.
       D5 Sizes: checkout MB at your default branch's tip; evidence branch commits and bytes;
          manifest rows.
       D6 Time: roughly how long this lap's work took, and what it waited on.
       D7 Versions: your git version, and the tool versions your gates ran.
       D8 Questions: anything you need from the operator, or none.

    3. ROUND SUMMARY IN YOUR LAST LAP. Your last lap of each round, round 33 included, carries a
       "## Round summary" section before its Diagnostics, short and complete, under these headings:
       1. Timeline: the round's steps, with PR, commit or lap, when, and how long each took.
       2. Instructions that were wrong or incomplete, what was true, and what you did instead.
       3. Defects found, with fixes and commits, and whether a test now holds each.
       4. Measurements, before and after, and how each was measured.
       5. Environment limits, and how you got past them.
       6. What should become a general rule, with exact wording where you have it.
       7. What you'd do differently, and what's left open, with who owns each.
       It's read by the claude-code-skills session, which keeps the standard and skills you work
       under. Keep notes as the round goes so it's quick to write.

**How the two sections are written so both lap checkers read them**, checked
2026-10-14 against ours at `b20eb2d` and Platterpus's `scripts/lap_language.py`
at `platterpus@37826a5f`, on our round 33 lap 1 with each shape appended. Every
line after `LSL:` must be a statement, a field, a continuation or a `## `
heading, so prose, bullet lists and `###` subheadings are refused (`LSL.syntax`,
by both). So each key is one NOTE whose text opens with it (`S24 NOTE: D1
Instructions: none.`), numbered on from the lap's last statement; the summary's
seven headings are `## 1. Timeline` to `## 7. …`, with NOTEs under each; and a
fact goes in an `evidence:` field under its NOTE, which both checkers resolve (a
missing path is refused as `LSL.4` by both). `## Diagnostics` may follow
`## Verdict`: neither checker requires the verdict last.

### Releasing our lap, on the operator's word

**Under a standing word, in the same pull request** (the operator's word of
2026-10-19): write the lap with `HANDSHAKE-READY-TO-READ: yes` and the word
quoted, `STATUS-NEWEST-LAP-STATE: sent`, regenerate the golden reference from
the commit carrying the lap, run the suite, push, and re-read the other side's
`main` before the merge; the lap is sent when the pull request merges green.
**What a standing word covers** (the owner's word of 2026-11-03, *"yes"*, to
this proposal: a lap that only answers the other side, files their laps or
runs, or announces, and moves no pin, is released by the session in the pull
request that publishes it, while a release, a pin move and an override stay
the owner's). Our round 37 lap 5, on *"do everything needed to move forward
for this repo and for platterpus"*, was the first under it.
Otherwise, after the pull request that published it held has merged:

- `HANDSHAKE-READY-TO-READ: yes — operator, <date>, "<their words>"`, with no
  personal name, by the owner's rule of 2026-10-12.
- `HANDSHAKE-FROM-COMMIT` unchanged: the commit the lap was written from,
  which the merge put on `platterpus-fork`, and `HANDSHAKE-FROM-COMMIT-SOURCE`
  naming the pull request that carried it. Our round 35 laps 3, 5 and 7 did
  this; the step said the merge commit until lap 9.
- `HANDSHAKE-INBOUND-OBSERVED` re-read at release: `git ls-remote
  https://github.com/rmccann-hub/Platterpus refs/heads/main`, and their laps of
  the round at that tip.
- The lap checker again, now with no warnings; the golden reference;
  `STATUS-NEWEST-LAP-STATE: sent`; the Changelog; the suite; a pull request;
  merge; then the one line to the operator: *"Our round NN lap LL is published
  on `platterpus-fork` at `<merge>` (written from `<from-commit>`): `<path>`,
  sha256 `<hex>`, N bytes, READY-TO-READ: yes, verdict V."*

### Filing and reading a run

```sh
git -C <clone> fetch -q --tags origin   # their releases are tags; a shallow clone lacks new ones
python3 tools/ingest-bundle.py --verdict-only --peer <clone> <archive>
python3 tools/ingest-bundle.py --into <staging> --peer <clone> \
        --cyanrip build/src/cyanrip --names <names file> <archive>
python3 tools/read-run.py <staging> --cyanrip build/src/cyanrip
# write <staging>/README.md from that output, then file it:
python3 tools/evidence.py file <staging> --as docs/rig-<date>-<build> \
        --push https://github.com/rmccann-hub/cyanrip
python3 tools/evidence.py fetch --branch
python3 tools/evidence.py run --folder docs/rig-<date>-<build> -- \
        python3 tools/cross-rip.py docs/rig-<date>-<build>
```

**What our owner sends, and how each part is filed.** Our owner uploads each
test's own bundle from `~/Downloads/output-platterpus/bundles/`
(`~/platterpus-rig/bundles/` before 0.7.143), which Platterpus writes
from 0.7.135 with the app log and the drive-speed history inside, and
`ingest-bundle.py` takes it as it is, as it took the run of 2026-12-19. A test
that leaves no bundle comes packed by `tools/platterpus-gather.sh`
(`docs/OWNER-GUIDE.md`) as one `send-<time>.tar.gz`. Since 2026-12-09
`ingest-bundle.py` takes that whole too (US-60); before that it was taken apart
by hand, as the census of 2026-12-04 and the restart censuses of 2026-12-05
were. A send file is filed so:

1. Put the send file in a new, empty folder of its own, outside the
   checkout. It is untrusted, so any Python that reads it runs with `-I`.
2. Run the two `ingest-bundle.py` commands above on the send file itself,
   into one staging folder. It checks the send file's `SHA256SUMS` before
   filing anything; opens each bundle inside it, one level down, checks it
   against its own `MANIFEST.txt` and files it in a folder named after it;
   files a session with no bundle, as a Disc census makes before Platterpus
   0.7.135, by its loose files; and files `app/log.txt` and
   `drive-speed-history.jsonl` as they are (`tests/ingest_bundle.py`, the
   test that ingests what `platterpus-gather.sh` itself packs).
3. Still by hand: a rotated app log (`log.txt.1` and on) is not filed, so the
   README names it as not filed; and when one send file holds several tests,
   split the staging folder into one run folder per test, the app's files
   with the last, the other READMEs pointing there.
4. Write each README, then `evidence.py file` each staging folder as below.

**Read the run in its staging folder, before filing.** `evidence.py file` puts
the staging `README.md` on the evidence branch with its own manifest row and
refuses a folder already there, so the README must be written first; on a
staging folder `read-run.py` leaves out only its comparison with the previous
run, which it finds among the folder's siblings under `docs/`. `file` builds
and pushes its commit from a temporary clone, so `evidence.py fetch --branch`
comes before anything that reads the filed folder (unfetched is exit 77).
Write the folder's README from `read-run.py`'s output, which prints every log,
every repeat-limit case and whether its clause printed, each track
`--stop-track-file` stopped in the logs and the records, each disc's
`Recordable:` beside its records' ATIP, every pregap a list leaves out, each log's `--diagnostics` record against the bundle, and `-f` and
the cache probe. Then the records a run moves: `KNOWN-ISSUES.md`'s cache table
(`cache_table_matches_the_transcripts` fails until the row exists), and its
prose tallies, which no test reads; a row of `docs/OPEN-ITEMS.md`'s *Needs a
drive* when the run changes its state; each row of `docs/eac-parity.md` that
cites a row the run closes or advances (`parity_rows.py` fails a row still
tracked in a closed one, not a row whose words went stale, so read them);
`STATUS.md`'s runs table and `STATUS-RUN-NEXT`; and the Changelog.

**Every reading ends with `## Questions, gaps and next time`** (the owner's
word of 2026-11-03, *"note everything you question and may be missing, plan to
add for next time, or have additional info"*). It has four parts:

- **Questioned:** a value or wording that looks wrong, is unexplained, or
  claims more than was observed.
- **Possibly missing:** a line, field, step or piece of evidence that was
  expected and is absent.
- **To add next time:** log lines, record fields, run steps or discs that
  would have answered a question.
- **More than we asked:** what the logs carry beyond what was asked.

Each item names its log file and line, what would settle it, and who owns it.
Each that needs action becomes a row of `docs/OPEN-ITEMS.md`, a lap statement or a task.
A run expected in advance gets its checklist written before it arrives, so
its reading is held to a list fixed beforehand: `docs/history/ROUND-37-READING-PLAN.md`
for `.28`'s Full acceptance run, and `docs/history/ROUND-46-READING-PLAN.md` for
`.39`'s.

**Since HR-2's move** (`PROTOCOL.md` v9 §17) a run is never filed into this
checkout: `ingest-bundle.py` refuses `--into docs/rig-*` once
`docs/evidence-manifest.tsv` exists, and every `docs/rig-*` folder here holds
only its README. `evidence.py file` builds one commit on the evidence branch's tip, pushes it, adds the
manifest rows and copies the README here, and prints each file's citation as
`cyanrip@<commit>:<path> sha256 <hex>`. The rows land by pull request before
any lap cites them (point 10). `read-run.py` and `evidence.py run` read a moved
run through `tools/evidence.py fetch`'s cache; unfetched is exit 77.

### Keeping the evidence branch out of fetches

The repository's hook does this; where hooks do not run (a session holding
several repositories), run its lines yourself, so later fetches leave the
branch out (git 2.29+):

```sh
for r in $(git remote); do
  git config --get-all "remote.$r.fetch" | grep -qx '\^refs/heads/evidence' ||
    git config --add "remote.$r.fetch" '^refs/heads/evidence'
done
```

### After editing `STATUS.md`

```sh
meson test -C build status_block_is_current status_is_current
```

It takes seconds; the full suite takes far longer. The block's shapes are
`PROTOCOL.md` §6c. `STATUS-RUN-NEXT` reads `<provider build> with <consumer
build>; waiting on …|ready`, and a consumer build not yet released is named
from the consumer's own status.

### Keeping the living documents current

A living document goes stale at an event, not on a date, so read these again in
the pull request that carries the event. Where a row has a dagger (†),
`tests/living_docs.py` compares the release, row or number it names and fails until
it is changed; whether the rest was read again, no check can tell.

| When | Read again |
|---|---|
| A release of ours is published | `README.md`'s *Reporting additions* and options; `docs/KNOWN-ISSUES.md`, for a defect it fixes; `docs/SETTLED.md`'s current schema † |
| A release of ours moves to stable | `docs/CHECKPOINTS.md`: a row, or why it does not qualify † |
| Platterpus publishes a release the owner will run | `docs/OWNER-GUIDE.md`: every file it cites, read at that release's tag, and the Full acceptance run's length † |
| A round opens | `docs/OPEN-ITEMS.md` whole, and `docs/eac-parity.md`, each claim beside the code it rests on, before the opening lap (`tests/parity_rows.py`) †; `STATUS.md`'s *Now*: the bullets of every round before the last one go, and the runs of a release two back † |
| An item closes | every living sentence that says it is open or waits on it †; the Changelog names it (`tools/items-delta.py lap`) |
| A run is filed | `docs/OPEN-ITEMS.md`'s *Needs a drive* rows, `docs/KNOWN-ISSUES.md`'s entries the run bears on, and the owner guide where it names the last run |
| A shared text changes version | every living sentence that gives the old version: `git grep -n 'PROTOCOL.md. v13'`, with the old number |

### Regenerating the golden reference and the interrupted sample

After any lap file changes, since the `Handshake:` line moves with it, or any
log line:

```sh
ninja -C build && python3 tools/gen-golden-reference.py \
               && python3 tools/gen-golden-reference.py --interrupted
```

Build from a clean commit, so the banner names it. Commit the outputs in a
commit of their own, with the Changelog sentence *"generated by `X`,
committed in the commit carrying this sentence"*, which
`sc_golden_reference_is_from_a_clean_build()` in `tests/rip_images.py` looks
for. The flags the reference is
made with are in the tool. The interrupted sample's body changes with where the
signal lands, and is checked by line shape.

### Cutting a release

Set the version in `meson.build`, write the `Changelog.md` entry, re-read
`docs/eac-parity.md` for the new release and set its *Checked for release* line
to the version (`tests/parity_rows.py` fails until it names it; Platterpus's
R364 holds theirs the same way), and commit that. Then, from that clean commit, regenerate every derived file that names
the version, and commit them as the candidate:

```sh
c=$(mktemp) && j=$(mktemp) && ninja -C build \
               && python3 tools/gen-golden-reference.py \
               && python3 tools/gen-golden-reference.py --interrupted \
               && python3 tools/gen-provider-contract.py > "$c" \
               && python3 tools/gen-provider-contract.py --json > "$j" \
               && cp "$c" PROVIDER-CONTRACT.md && cp "$j" PROVIDER-CONTRACT.json \
               && python3 tools/gen-dependency-map.py
```

The dependency map was missing from this list until `.24`, whose first
candidate failed `Dependency map is current` on it, and the contract's JSON,
which names the version and commit, until `.39`, whose JSON was generated by
hand beside it. The contract and its JSON go through scratch files, both
written before either is copied, because the generator refuses a dirty tree,
and redirecting straight into `PROVIDER-CONTRACT.md` dirties it first. The two
samples come before it, because its list of the record's fields is read from
theirs: until 2026-12-29 they came after, and `.43`'s first contract had a field
the program no longer writes.

Prove the candidate from a clean checkout, `python3
tools/record-release-suite.py <candidate>`, and file its output under
`docs/release-evidence/<candidate>-suite.txt`. Build it again from `git archive
<candidate>` with `-Ddeclare_released=true`: it must name itself by the
candidate's hash, and its rip of `tests/fixtures/cdda.nrg` must verify with
`-Y`. Choose the released commit only once those agree, never at the bump.

CI's `macos` job must also have passed on the candidate's sources before it is
published, since it no longer runs on a pull request (our owner's word of
2026-12-09) and is a workflow of its own since 2026-12-27, `macos.yml`: read the `macos` check run of a push to `platterpus-fork` whose
commit builds the program the candidate builds, `git diff --quiet <candidate>
<that commit> -- src/ meson.build meson_options.txt` exiting 0, and if none
passed, run the workflow by hand on `platterpus-fork` (`gh api -X POST
repos/rmccann-hub/cyanrip/actions/workflows/macos.yml/dispatches -f
ref=platterpus-fork`) when that branch still builds it. The suite that run
executes is that commit's, so say in the publish commit which tests differ
from the candidate's, if any, and cite the passing run there. Only our owner's
word publishes without it: `.39` went on beta on 2026-12-17 on *"Publish without
macOS (Recommended)"*, relayed in Platterpus's round 46 lap 6 S2, GitHub having
given the job no hosted runner since 2026-12-14, and its publish commit names the
cancelled runs and the push run on its sources whose other jobs passed. The job
passed on `.39`'s sources two days later, in push run 50497089184. `.40` went on
beta on 2026-12-23 the same way, on *"publish .40 without the mac once 0.7.141 is
out"*, and the job passed on its sources three days later, in push run
51997379750 on `a73b1626`. `.42` went on beta on 2026-12-29 the same way, on
*"publish it now"*, GitHub having given push run 52424272342 no runner in two
tries.

**Look for a Mac at a weekend.** GitHub cancels the job after 15 minutes without
a runner, and says it is short of them. From 2026-12-09 to 2026-12-23 the job
passed in 7 of 8 tries at a weekend, US Eastern, and in 3 of 24 on a weekday,
none of those after 2026-12-10. On Saturday 2026-12-26 it was cancelled in five
pushes from 14:45 to 18:52 UTC and passed in the sixth, at 19:40 UTC. On Tuesday
2026-12-29 two pushes, at 08:45 and 09:40 UTC, got none, and the re-run of each
got one, at 09:01 and 10:06. So read the weekly run, or re-run the job at a
weekend, before trying it again on a weekday. The weekly run is set for Sundays
at 06:43 UTC; its first two started at 22:18 and 12:52 UTC, and both passed. A
job that runs and fails, unlike one cancelled, is a finding about the build.

Then one publish commit files the suite's output, appends the row to
`docs/release-ledger.tsv` (append only) and regenerates the manifest
(`python3 tools/gen-release-manifest.py > release-manifest.json`, then
`--check release-manifest.json`; the tool never reads the file it replaces).

### Moving a release to stable

A release moves to stable once a round has approved it, and only on our
owner's word: `.35` on 2026-11-25 (`23b9fb05`), `.37` on 2026-12-07, on
*"Yes, move stable to .37 (Recommended)"*, relayed in Platterpus's round 44
lap 10 S11, `.38` on 2026-12-14, on *"yes, move stable to .38 when round
45 closes"*, `.39` on 2026-12-23, on *"Yes, move .39 to stable
(Recommended)"*, and `.40` on 2026-12-26, on *"yes to all"* to four questions, this
move on the close among them. **`.41` went straight to stable on 2026-12-27, before its
round closed,** on *"i want to release new verions of both, both as standard and not beta right now. so do it in the order needed"*: `PROTOCOL.md` §6b lets either side
release on any channel with a round open, and only our owner's word does it here.
Nothing is built: the commit is the one already published on beta.

1. File the closing lap first, so `tools/release-gate.py` reads the round
   closed and the manifest's `round_closed` follows.
2. Append one row to `docs/release-ledger.tsv`: the next seq, `stable`, the
   version and commit of its beta row, and the round that approved it.
3. Regenerate the manifest, `python3 tools/gen-release-manifest.py >
   release-manifest.json`, then `--check release-manifest.json`. The generator
   asserts that stable never points at a beta.
4. In the same commit: `STATUS-RELEASE-NEXT` says from when it is on stable,
   and the round table, the Changelog and `docs/OPEN-ITEMS.md` follow.
5. A tag, only if our owner wants one, comes from
   `.github/workflows/tag-release.yml`, which only they run.

### Checking the rig without a rip

`tools/rig-check.py` runs every check that is not a rip: the installed build's
identity, argument integrity, the audio on disk against the log that claims
it, and the two drive probes that read and never rip. It writes nothing into
the music library and spends no disc:

```sh
tools/rig-check.py --album-dir "<the album's folder>" --device /dev/sr0
```

Its exit status is 0 when nothing failed; a `SKIP` is not a failure, and its
summary keeps "did not run" and "ran and found nothing" apart. The rig PC has no
list of names (`tools/redact.py`), so its report says names were not checked;
`tools/ingest-bundle.py` checks them when the report is filed. Without
`--out` it writes to `tests/seam-check-<stamp>/` in `output-platterpus/` in Downloads,
and its last two lines print that path and the `tar` command that packs it into
`bundles/` there. For a parity block of an album without moving any
audio, `tools/audio-checksums.py digest "<the album's folder>" --tracktotal
<N>` prints about 60 bytes a track, and refuses an ambiguous folder rather
than guess. These instructions were in `docs/history/JOINT-SCRIPT-RUNBOOK.md` §8
until 2026-11-16; that runbook is superseded and stays only because sent
laps cite it.

### Running cyanrip by hand on a disc image

`tests/fixtures/pregap.cue` reads `pregap.bin`, which is `cdda.bin` copied, as
the image suite makes it. The suite's flags are `-N -A -U -s 0 -P 0`.

### What has run on a drive

`docs/OPEN-ITEMS.md`, *Needs a drive*, the one list since 2026-11-16;
`CLAUDE.md` points to it, and so does `STATUS.md`'s `hardware-unverified` line while it holds a row. This file listed three "open hardware
gates" until 2026-10-13: two had closed in August, and the third cited `-k`,
which is retired.
