# Steward failures

Read this when a job on a pull request here is red: the failures this CI has had, what each
was, its fix, and how to decide whether a failure is the pull request's at all.

It covers diagnosing and fixing. What green means is `steward-checks`'s, and the push that
carries a fix follows `steward-push`.

## Rules

1. **Read the failing job's log before forming a theory.** Find the first failing test, `N/M
   <name> FAIL` or `TIMEOUT`, and its error log, which `--print-errorlogs` prints; for a step
   that is not the suite, its own last lines. `gh api
   repos/rmccann-hub/cyanrip/actions/jobs/<job id>/logs` returns the whole log.
2. **Decide whose failure it is.** It is not the pull request's when the same job is red on
   `platterpus-fork`'s head, or when it names something the diff does not touch and reproduces
   on one re-run (`steward-checks`). Then comment once on the pull request with the job, why
   it isn't this one's, and the fix or that none exists yet. Anything else is the pull
   request's to root-cause and fix.
3. **Match it against the known failures below** before re-deriving it. A known failure has a
   known fix; a symptom that looks like one but differs in its numbers is a new failure.
4. **Reproduce before fixing** where this container can: the same test, built the way that row
   builds (`-Db_sanitize=thread -Db_lundef=false` for the TSan row, `-Ddeclare_released=true`
   for the released rows). A fix lands with a test that fails without it, proved by reverting
   the fix (`CLAUDE.md`, *Verifying your own work*).
5. **"Flake" is not a cause.** A failure that comes and goes has one: a race, a timeout too
   close to the runner's speed, a shared resource. Find it, as the TSan row's was found, rather
   than re-running until green.
6. **A timeout moves only with measurements beside it:** the time it took where it failed, where
   it passed, and why the new limit leaves room (fact `steward-settled-timeout`). The step *Where
   Settled facts spent its time*, in the suite and evidence jobs, prints that test's slowest rows.
7. **A new failure goes into the table below** in the pull request that fixes it: this file is
   owned here, and the next session reads it before re-deriving.

## Known failures

| Symptom | Where | Cause | Fix | Seen |
|---|---|---|---|---|
| `macos` cancelled, or never started | `macos` | no runner free for the `macos-26` label: the job's annotation reads *"The job was not acquired by Runner of type hosted even after multiple attempts"*, cancelled at 15 minutes with no step run | re-run that job once; it is not a code failure. Since the owner's word of 2026-12-09 it does not run on a pull request, so it holds no merge, and since 2026-12-27 it is a workflow of its own, so it turns no run of `ci.yml` red: on a push to `platterpus-fork` or the weekly run, a cancellation is noted and the next push or week tries again (from 2026-12-09 to 2026-12-23 it passed in 7 of 8 tries at a weekend, US Eastern, and 3 of 24 on a weekday, so try it at a weekend), and before a release is published it must have passed on the release's sources, run by hand (`workflow_dispatch`) if no push run did | PR #75, 2026-11-02, five times before it ran; PR #85, 2026-11-03, three times, merged on the owner's word with the other nine green, and its merge's push `1b22ed9` once more; PR #181's head `f4ff4243`, 2026-12-09, thirteen times from 14:03 UTC to 23:04 UTC, merged on the owner's word with the other ten green, which moved it off the pull-request path |
| `Gather script packs one send file` fails with `Directory not empty`, or on the folder it opens | any Linux job, `fedora` first | the test did not wait for the folder-opening child of each run, so a late write landed in the next check or in the folder being removed | fixed on 2026-12-26: the test waits for every run's child. A return of it is a new cause | push run 51278308343 on `74559fc9`, 2026-12-23, read three days late because the run was red for `macos` too |
| `Peer check`, or any test or tool that builds a repository in a temporary folder, fails with *Directory not empty*, or says it cannot check for that reason | `fedora` first, whose git is newest | from 2.47 git may tidy up in the background after a commit or a fetch, and was still writing into `.git` when the folder was deleted | fixed on 2026-12-28: `evidence.no_background_git()` in the tools and `import quiet_git` in the tests, both held by *Git does not tidy up behind a test*, which has a stand-in for the newer git. A return of it is a new cause | push run 52154068795 on `d91d056b`, 2026-12-27; it had passed on pull request #223's head |
| `Fetch the history the suite reads` exits 128, `fatal: unable to access … The requested URL returned error: 403` | any job; seen on `linux (thread)` | GitHub refused one request of a repository the same job's checkout had read a second before; nothing was built | since 2026-12-27 `.github/fetch-history.sh` tries four times over about a minute. If all four fail, look at GitHub's status before re-running once | push run 52046574601 on `14753562`, 2026-12-27; the run's other jobs fetched the same history |
| `Dependency map is current` fails, `STALE: sbom.cdx.json` | suite rows | a commit changed a workflow, a dependency, a subprocess call or a URL, and the map was not regenerated | `python3 tools/gen-dependency-map.py`, committed on its own with the Changelog's *generated by* sentence (`steward-push`) | `c7a31ce`, after the daily schedule landed without it |
| `Install dependencies` times out at 10 minutes, no test run | any Linux row; seen on `linux (sanitizers)`, `linux (thread)` and `evidence` | the runner's Azure Ubuntu mirror serving packages at seconds each: the `evidence` job on PR #96 fetched 82 packages in 10 minutes, a 14 kB one taking 4.5 s | since 2026-12-29 `.github/apt-install.sh` gives a mirror three minutes, then leaves Azure's out for the next on the list, three tries in all, and the step stops at 15 minutes. A timeout now is every mirror slow: re-run that job once, and report a second on the pull request | PR #95 at `0b856457`, `linux (sanitizers)` and `linux (thread)`, green on the next push; PR #96 at `1954c2e9`, `evidence`, 2026-11-05 |
| `Install dependencies` fails at once, exit 100: *"Failed to fetch https://packages.microsoft.com/ubuntu/24.04/prod/dists/noble/InRelease 403 Forbidden"*, *"is no longer signed"* | `linux (released)`; any Ubuntu row | the runner image's Microsoft apt source answered 403, so `apt-get update` failed before our packages | re-run the failed job once the workflow run ends (`gh api -X POST repos/rmccann-hub/cyanrip/actions/runs/<run>/rerun-failed-jobs`); a job re-run while its run is going is refused | PR #184, 2026-12-10 |
| `Settled facts` fails on the upstream issues row | suite rows | `docs/upstream/issues-to-file.md` rendered against a stale local `master` | `git fetch origin master`, then `tools/gen-upstream-issues.py`; since `e00c272` the file names the commit it was rendered against | PR #75, twice |
| `Text I/O names its encoding` fails | suite rows | a new `open()` or text-mode `subprocess` call in Python without `encoding=` | give it `encoding="utf-8"` | `e00c272`'s first version, 2026-11-02 |
| `Settled facts` TIMEOUT | `linux (thread)` | rows that run the binary run the TSan-instrumented one there | the timeout is 240 s since `67552e1`; a further one needs the timing step's measurements, not a bump | PR #75: 107.55 s at `03cc064`, killed at 120 s twice, 72 of 107 rows done |
| `Settled facts` TIMEOUT | `macos` | slow runners; no cause established | re-run once; the 240 s since `67552e1` covers the times measured | 120.03 s on the push of `b06d20e`, 28.26 s on its re-run |
| One ThreadSanitizer warning, its frames in FFmpeg | `linux (thread)` | a race ordered by an atomic in the uninstrumented libavutil, which TSan cannot see | reproduce it, many runs at a time; name the writing function in `tests/tsan.supp` with a comment giving the stack and the reproduction, and prove the entry by reverting it; never `ignore_noninstrumented_modules` | `deemph_with_hdcd`, PRs #69 and #76; 1 in 72 runs; `6cfc4fd` |
| `No personal details in new evidence` TIMEOUT | `macos` | 566 manifest rows, one `git` call each | 120 s since `03cc064`, and since 2026-11-03 one `git cat-file --batch` for every row, so a return of it is a new cause | 27.96 s and 28.75 s, killed at 30.01 s |
| `Rig tools` TIMEOUT, or another test's | `fedora` | the machine: every long test in the job took 1.5 to 2.6 times its usual time. Compare the job's times with a green one's before looking for a cause in the test | since 2026-12-29 the five nearest their limits have over five times their usual time, `tests/meson.build` at `Rig tools`; set another's from a slow run's figure, and look at the test itself where it alone is slow | 30.02 s on `64a2ef78` (#232), after 13 s on three runs that evening |
| `Lap statements are well formed` TIMEOUT | `macos` | a slow runner: the test takes 88 to 95 s there, and a runner 1.36 times slower passed 120 s. It re-checks every lap we have sent, one process each, two at a time since `305432c`, and runs about 200 refusal cases a process each | 240 s since 2026-11-26, with the measurements beside it in `tests/meson.build`; a further move needs a slower test, not a slower runner | 95.3 s of its 120 s, 2026-10-29; 88.52 s on `8173d473` and killed at 120.04 s on PR #142's `f1a41f9e`, 2026-11-26 |
| `Lap statements are well formed` TIMEOUT | `linux (default)` | not shown, since the killed test printed nothing; every other test took its usual time. The test fetched the evidence branch from GitHub in the middle of the suite, and a stalled fetch had 600 s | re-run once; since 2026-12-28 the suite fetches nothing, and the `evidence` job runs the test with the branch it already has | killed at 240.01 s on `94c041a0`, 2026-12-28; 43 to 139 s in the other jobs of eight runs |
| `Lap intake and run reader` TIMEOUT | `macos` | the check of a lap's form added a lap taken in whole, each of which runs the release gate: 3.8 s before it and 8.6 s after, alone and here | 120 s since 2026-12-28 | 30.03 s on the push of `d91d056b`, 2026-12-27, after 9 and 12 s on the two passes before it |
| `Commit subjects` fails | `evidence` | a subject over 72 characters, not capitalised, or ending in a full stop | run `tools/check-commit-subjects.py origin/platterpus-fork HEAD` before pushing; a pushed subject can't be reworded without rewriting history, so ask the owner | |
| `No conflict markers` fails | `evidence` | a merge left markers in a file | resolve the file, suite, push | |
| `Manifest rows against their files` fails | `evidence` | a row of `docs/evidence-manifest.tsv` names a file or hash the evidence branch lacks | file the run through `tools/evidence.py`, never by hand (`CLAUDE.md`, *Run evidence*) | |
| `Manifest rows against their files` fails: *"this checkout's copy is not the bytes its row names, and its correcting_commit is empty (HR-2.2 d)"* | `evidence` | a run folder's README edited here after `tools/evidence.py file` filed and copied it | commit the edit, then in a later commit set that row's `correcting_commit` to the commit holding the edited README; `tools/evidence.py verify-rows --base <base> --current origin/platterpus-fork` shows it in a second, before pushing | PR #184, 2026-12-10 |
| `mingw` build fails on a library | `mingw` | a pinned source moved or its SHA-256 changed | check the pin against its source and update both in one commit | none yet; LAME 4.0's move was proved by this job at `103ac05` |
| `mingw` takes over 20 minutes | `mingw` | its libraries' cache missed, after `mingw-build.sh` or MSYS2's packages changed | wait: it is building, not hung, and saves the cache for the next run (fact `steward-mingw-cache`) | PR #75's first runs |
| `actionlint` or `zizmor` fails | `lint` | a workflow change | follow the finding; never silence a zizmor finding without the reason beside it | |
| `gitleaks` fails | `lint` | something shaped like a secret reached the history | treat it as a leak until shown otherwise; rewriting history needs the owner | |
| `CLAUDE.md within its cap` fails | suite rows | `CLAUDE.md` passed 300 lines or 32 KiB | cut, moving detail to where it belongs; this skill is one such place | |

## Mistakes

- **Raising a timeout to get green.** It hides the slowdown that caused it, and the next
  slowdown fails at the new limit. Measure first; the comments in `tests/meson.build` show how.
- **Suppressing a TSan report broadly.** `ignore_noninstrumented_modules` dropped every access
  inside FFmpeg, the encoder side of the handoff the build exists to check. Name one function,
  with its proof.
- **Editing a generated file by hand.** Its check regenerates and compares, so a hand edit
  fails the next run, and the file stops saying what produced it.
- **Re-running until green.** A second failure is real (`SKILL.md`, rule 4).
- **Fixing the symptom in the wrong place.** The issues row failed because the clone's `master`
  was stale, not because the file was wrong; regenerating from the stale `master` made it fail
  in CI again.

## Audit

Severity uses the standard's status words.

| Check | What to look for | Severity | Fix |
|---|---|---|---|
| Log read | the first failing test and its error log named before any change | fail | read them |
| Ownership decided | a failure also red on the base branch said so in one comment | warn | compare the base's runs |
| Proof | the fix's test fails with the fix reverted | fail | revert-prove it |
| Timeout measured | a changed timeout has its measurements in the comment beside it | fail | measure, or put the old limit back |
| Table kept | a new failure, fixed, has its row here | warn | add it in the fixing pull request |

## Why

### Match the known failures first

- **The advice:** look the symptom up here before diagnosing it.
- **The reason:** on 2026-11-02 pull requests #75 and #76 met five of these in CI between
  them, and the local suite two more, and each was re-derived from its log because nothing
  recorded them outside the Changelog.
- **What others do, and why:** larger projects keep a flaky-test tracker; this repository's
  failures are few and each has a cause, so a table suffices.
- **What it costs:** keeping the table true, in the pull request that meets a new failure.
- **When to choose differently:** when the table outgrows this file's limit, split it by job.

### Name one function in a suppression

- **The advice:** a TSan suppression names the writing function, with the stack and how often
  it reproduced, and is proved by reverting it.
- **The reason:** the third entry in `tests/tsan.supp` matched 4 times in 120 rips of its
  scenario, with no warning left; without it, 2 of 120 failed on exactly that report.
- **What others do, and why:** many projects ignore uninstrumented libraries wholesale, trading
  coverage for quiet.
- **What it costs:** a reproduction, many runs long.
- **When to choose differently:** never here: the handoff to the encoders is what the row
  checks.

## Facts

Versions, dates and defaults, each named elsewhere in this module by its ID. Checked
2026-11-03.

| ID | Fact | Source | Quote | Checked | Check by |
|---|---|---|---|---|---|
| `steward-settled-timeout` | Settled facts has 240 s, set for the TSan row's instrumented binary, with the measurements in its comment | [tests/meson.build](https://raw.githubusercontent.com/rmccann-hub/cyanrip/platterpus-fork/tests/meson.build) | "and was killed at 120 s twice the same day, 72 of 107 rows done" | 2026-11-03 | 2027-02-03 |
| `steward-mingw-cache` | A miss of the Windows libraries' cache took 20 to 23 minutes against 2 from the cache | [ci.yml](https://raw.githubusercontent.com/rmccann-hub/cyanrip/platterpus-fork/.github/workflows/ci.yml) | "20 to 23 minutes, against 2 from the cache" | 2026-11-03 | 2027-02-03 |
| `steward-tsan-pool` | The pool-teardown race is suppressed by the one function name | [tests/tsan.supp](https://raw.githubusercontent.com/rmccann-hub/cyanrip/platterpus-fork/tests/tsan.supp) | "race:^av_buffer_pool_uninit$" | 2026-11-03 | 2027-02-03 |

## Sources

Every source, with its license and how this module uses it: quoted, adapted with a notice, or
stated in our own words with a link.

| Source | Used for | License |
|---|---|---|
| [`Changelog.md`](https://github.com/rmccann-hub/cyanrip/blob/platterpus-fork/Changelog.md) | the failures met and their fixes, in our own words | LGPL-2.1-or-later, this repository's |
| [`tests/meson.build`](https://github.com/rmccann-hub/cyanrip/blob/platterpus-fork/tests/meson.build) | the tests' names and timeouts, quoted | LGPL-2.1-or-later, this repository's |
| [`tests/tsan.supp`](https://github.com/rmccann-hub/cyanrip/blob/platterpus-fork/tests/tsan.supp) | the suppressions and their reasons, quoted | LGPL-2.1-or-later, this repository's |
| [`.github/workflows/ci.yml`](https://github.com/rmccann-hub/cyanrip/blob/platterpus-fork/.github/workflows/ci.yml) | the jobs and the cache's timing, quoted | LGPL-2.1-or-later, this repository's |
| [GitHub REST API, workflow jobs](https://docs.github.com/en/rest/actions/workflow-jobs) | downloading a job's log, in our own words | CC BY 4.0 |
