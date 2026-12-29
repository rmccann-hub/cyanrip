#!/usr/bin/env python3
"""The GitHub Actions workflows keep the hardening of 2026-10-12.

Actions had never run on this fork, so nothing would notice a workflow
regressing until it ran with a write token. Each property here is one the
outside read of 2026-10-12 asked for, checked on the files rather than on a run:

  * the workflow token is read-only by default, and `contents: write` is held
    only by the jobs named in WRITERS;
  * every job has `timeout-minutes`;
  * every action is pinned to a full commit SHA, with its version in a comment;
  * every tool a workflow installs from git is pinned to a full commit SHA,
    as the weekly dependency check installs skillcheck;
  * every library the Windows build compiles is fetched as one commit, named
    by a full SHA, and nothing in that script clones a branch (I16);
  * no `::set-output`, and no actions/upload-release-asset (archived);
  * upstream's nightly steps run only in cyanreg/cyanrip;
  * no `${{ }}` expression is pasted into a shell script, where a branch name
    or an input would be executed rather than read;
  * the push and pull_request triggers name platterpus-fork and not master;
  * there is no `.github/workflows/main.yml`, the path upstream's own file has
    on master: GitHub keys a workflow by path, so a file of ours there would be
    the same workflow as upstream's again and could not be disabled alone;
  * the TSan row runs with tests/tsan.supp, loaded by the suite's default
    test setup in a TSan build, and ignore_noninstrumented_modules, which hid
    the encoder side of the frame handoff (review C item 3.7), is set nowhere
    an option reaches TSan: no workflow, script, build file, test, tool or
    source file;
  * a script that pipes one command into another, where the pipeline's status
    decides the step, sets pipefail first: Actions runs a script as `bash -e`,
    where that status is the last command's (review C item 3.6), and the
    static-analysis step, run that way with a stub build that fails, fails;
  * macOS runs in a workflow of its own, macos.yml, so that a missing Mac turns
    no run of ci.yml red (US-87);
  * the history fetch tries again when GitHub refuses it, and gives up.

It reads the files line by line rather than with a YAML parser, which would be
a dependency for one test; every count it relies on is asserted, so a pattern
that stops matching fails instead of passing on nothing.
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
WRITERS = {("ci.yml", "mingw-release"), ("ci.yml", "mingw-nightly"),
           ("tag-release.yml", "tag")}
UPSTREAM_ONLY = ("WebFreak001/deploy-nightly", "mknejp/delete-release-assets")
PIN = re.compile(r"^\s*(?:- )?uses:\s*([\w.-]+/[\w./-]+)@([0-9a-f]{40})"
                 r"\s+#\s*v\S+\s*$")
GIT_TOOL = re.compile(r"git\+(https://[^\s\"'@]+)@([\w.-]+)")
PIPEFAIL = re.compile(r"^\s*set\s+(?:-\w+\s+)*-\w*o\s+pipefail\b")
failures = 0


def fail(msg):
    global failures
    failures += 1
    print(f"FAIL: {msg}")


def jobs(lines):
    """{job name: [lines]} for the jobs under the top-level `jobs:` key."""
    out, cur, inside = {}, None, False
    for line in lines:
        if re.match(r"^\S", line):
            inside = line.rstrip() == "jobs:"
            cur = None
            continue
        m = re.match(r"^  ([\w-]+):\s*$", line)
        if inside and m:
            cur = m.group(1)
            out[cur] = []
        elif inside and cur:
            out[cur].append(line)
    return out


def top_block(lines, key):
    """The lines indented under a top-level KEY, or None if it is absent."""
    for i, line in enumerate(lines):
        if line.rstrip() == f"{key}:":
            body = []
            for nxt in lines[i + 1:]:
                if re.match(r"^\S", nxt):
                    break
                if nxt.strip() and not nxt.strip().startswith("#"):
                    body.append(nxt.strip())
            return body
    return None


def run_blocks(lines):
    """Each `run:` script, as (first line number, text)."""
    out = []
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*)(?:- )?run:\s*(.*)$", line)
        if not m:
            continue
        indent, rest = len(m.group(1)), m.group(2)
        body = [rest] if rest not in ("|", ">") else []
        for nxt in lines[i + 1:]:
            if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                break
            body.append(nxt)
        out.append((i + 1, "\n".join(body)))
    return out


def unpiped_status(body):
    """The lines of a run script whose status is a pipeline's, before any
    `set -o pipefail`. Quoted text and $( ) are left out, and so is a line
    that opens a condition (`if`, `elif`, `while`, `until`, `!`): there the
    status is the test, and grep -q ending early is not a failure."""
    out, pipefail = [], False
    for line in body.splitlines():
        if PIPEFAIL.match(line):
            pipefail = True
        code = re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"|\$\([^()]*\)", "", line)
        code = code.split("#", 1)[0].strip()
        if re.match(r"(?:if|elif|while|until|!)\s", code):
            continue
        if re.search(r"(?<![|])[|](?![|])", code) and not pipefail:
            out.append(line.strip())
    return out


def step_script(lines, name):
    """The run script of the step called NAME, or None."""
    for i, line in enumerate(lines):
        if re.match(rf"^\s*- name:\s*{re.escape(name)}\s*$", line):
            blocks = run_blocks(lines[i + 1:])
            return blocks[0][1] if blocks else None
    return None


files = sorted(WF.glob("*.yml")) + sorted(WF.glob("*.yaml"))
names = [p.name for p in files]
if "ci.yml" not in names or "tag-release.yml" not in names:
    fail(f"expected ci.yml and tag-release.yml in .github/workflows, "
         f"found {names}")
if (WF / "main.yml").exists():
    fail(".github/workflows/main.yml exists: that is the path upstream's own "
         "workflow has on master, so GitHub would treat ours and theirs as "
         "one workflow again")

pins = writers = gits = 0
for p in files:
    lines = p.read_text(encoding="utf-8").splitlines()
    text = "\n".join(lines)
    perm = top_block(lines, "permissions")
    if perm != ["contents: read"]:
        fail(f"{p.name}: top-level permissions are {perm}, "
             "not exactly `contents: read`")
    if "::set-output" in text:
        fail(f"{p.name}: uses ::set-output; write to $GITHUB_OUTPUT")
    if "upload-release-asset" in text:
        fail(f"{p.name}: uses actions/upload-release-asset, which is archived")
    for n, line in enumerate(lines, 1):
        if re.match(r"^\s*(?:- )?uses:", line):
            m = PIN.match(line)
            if m:
                pins += 1
            else:
                fail(f"{p.name}:{n}: not pinned to a full commit SHA with its "
                     f"version in a comment: {line.strip()}")
        for url, ref in GIT_TOOL.findall(line):
            gits += 1
            if not re.fullmatch(r"[0-9a-f]{40}", ref):
                fail(f"{p.name}:{n}: {url} is installed at {ref}, not at a "
                     "full commit SHA, so each run gets whatever it names "
                     "that day")
    for n, body in run_blocks(lines):
        if "${{" in body:
            fail(f"{p.name}:{n}: a ${{{{ }}}} expression inside a run script; "
                 "pass it through env: instead")
        for piped in unpiped_status(body):
            fail(f"{p.name}:{n}: `{piped}` decides the step by its last "
                 "command alone; `set -o pipefail` first")
    found = jobs(lines)
    if not found:
        fail(f"{p.name}: no jobs found under `jobs:`")
    for job, body in found.items():
        block = "\n".join(body)
        if not re.search(r"^    timeout-minutes:\s*\d+\s*$", block, re.M):
            fail(f"{p.name}: job {job} has no timeout-minutes")
        if re.search(r"^\s+contents:\s*write\s*$", block, re.M):
            writers += 1
            if (p.name, job) not in WRITERS:
                fail(f"{p.name}: job {job} holds contents: write and is not "
                     "one of the jobs allowed to")
        if any(a in block for a in UPSTREAM_ONLY):
            cond = re.search(r"^    if:\s*(.+)$", block, re.M)
            if not cond or ("github.repository == 'cyanreg/cyanrip'"
                            not in cond.group(1)):
                fail(f"{p.name}: job {job} runs upstream's nightly steps "
                     "without `if: github.repository == 'cyanreg/cyanrip'`")

if pins < 5:
    fail(f"only {pins} pinned actions found; the pattern has stopped matching")
if (WF / "dependencies.yml").exists() and gits == 0:
    fail("dependencies.yml installs skillcheck from git and no git install "
         "was found; the pattern has stopped matching")
if writers != len(WRITERS):
    fail(f"{writers} jobs hold contents: write, expected {len(WRITERS)}")

ci = (WF / "ci.yml").read_text(encoding="utf-8") if (WF / "ci.yml").exists() \
    else ""
for event in ("push", "pull_request"):
    m = re.search(rf"^  {event}:\n(?:\s+#.*\n)*\s+branches:\s*\[([^\]]*)\]",
                  ci, re.M)
    got = [b.strip() for b in m.group(1).split(",")] if m else None
    if got != ["platterpus-fork"]:
        fail(f"ci.yml: the {event} trigger names {got}, not [platterpus-fork]")

# A pull request's superseded run is cancelled, and nothing else is: a run on
# platterpus-fork is the record of what was pushed there. A group shared by
# every event would let one push cancel another's run.
conc = top_block(ci.splitlines(), "concurrency") or []
want_conc = {
    "group": "ci-${{ github.event_name == 'pull_request' && "
             "format('pr-{0}', github.event.pull_request.number) || "
             "format('run-{0}', github.run_id) }}",
    "cancel-in-progress": "${{ github.event_name == 'pull_request' }}"}
got_conc = dict(ln.split(": ", 1) for ln in conc if ": " in ln)
if got_conc != want_conc:
    fail(f"ci.yml: concurrency is {got_conc}; it must cancel a pull "
         f"request's superseded run and nothing else: {want_conc}")

# The daily schedule runs the mingw job alone, to keep the Windows libraries'
# cache in platterpus-fork's scope where every pull request reads it. A job
# runs on a schedule unless its condition rules that out; a whole suite a day
# would be a cost nobody chose.
crons = re.findall(r"^\s+- cron: '([^']+)'$", ci, re.M)
if len(crons) != 1:
    fail(f"ci.yml: its schedules are {crons}, not the one daily run that keeps "
         "the Windows libraries' cache where every pull request reads it")
on_schedule = []
for job, body in jobs(ci.splitlines()).items():
    cond = re.search(r"^    if:\s*(.+)$", "\n".join(body), re.M)
    cond = cond.group(1) if cond else ""
    if not re.search(r"github\.event_name (!= 'schedule'|== 'release'|"
                     r"== 'push')", cond):
        on_schedule.append(job)
if on_schedule != ["mingw"]:
    fail(f"ci.yml: the jobs the schedule runs are {on_schedule}; it is for "
         "the mingw job's cache alone")

# macOS is a workflow of its own (US-87): GitHub often has no runner for it,
# and a cancelled job makes its whole run red, which hid a real failure of
# ci.yml's for three days. It runs on a push to platterpus-fork, by hand and
# weekly, and never on a pull request, since our owner's word of 2026-12-09;
# a release is published only after it passed (the handshake README's *Cutting
# a release*). No other workflow asks for a macOS runner.
mac = (WF / "macos.yml").read_text(encoding="utf-8") \
    if (WF / "macos.yml").exists() else ""
mac_runners = [p.name for p in files if re.search(
    r"^    runs-on:\s*macos", p.read_text(encoding="utf-8"), re.M)]
if mac_runners != ["macos.yml"]:
    fail(f"the workflows with a macOS runner are {mac_runners}, not macos.yml "
         "alone: a missing runner would turn another workflow's runs red")
mac_on = top_block(mac.splitlines(), "on") or []
if mac_on != ["push:", "branches: [ platterpus-fork ]", "workflow_dispatch:",
              "schedule:", "- cron: '43 6 * * 0'"]:
    fail(f"macos.yml: it runs on {mac_on}; since our owner's word of 2026-12-09 "
         "it runs on a push to platterpus-fork, by hand and weekly, and not on "
         "a pull request")
if "meson test -C build" not in "\n".join(jobs(mac.splitlines()).get("macos", [])):
    fail("macos.yml: its macos job does not run the suite")

tag = (WF / "tag-release.yml").read_text(encoding="utf-8") \
    if (WF / "tag-release.yml").exists() else ""
if "tools/tag-release-check.py" not in tag:
    fail("tag-release.yml does not run tools/tag-release-check.py")
if re.search(r"git push[^\n]*(--force|\s-f\b|\+refs/)", tag):
    fail("tag-release.yml force-pushes a tag")

# HR-2 (PROTOCOL.md v9 §17), point 8: every job fetches only what it reads,
# by explicit refspec, and exactly one fetches the evidence branch, the job
# that runs every check reading run evidence.
evidence_jobs = []
for p in files:
    text = p.read_text(encoding="utf-8")
    if re.search(r"^\s*fetch-depth:\s*0\s*$", text, re.M):
        fail(f"{p.name}: fetch-depth: 0 fetches every branch and every tag, "
             "the evidence branch among them; fetch by refspec with "
             ".github/fetch-history.sh (HR-2 8b)")
    for job, body in jobs(text.splitlines()).items():
        block = "\n".join(ln for ln in body if not ln.lstrip().startswith("#"))
        if "--evidence" in block or "refs/heads/evidence" in block:
            evidence_jobs.append(f"{p.name}:{job}")
if evidence_jobs != ["ci.yml:evidence"]:
    fail(f"the jobs that fetch the evidence branch are {evidence_jobs}; HR-2 "
         "8a says exactly one, ci.yml's evidence job")
ci_jobs = jobs(ci.splitlines())
cond = re.search(r"^    if:\s*(.+)$", "\n".join(ci_jobs.get("linux", [])), re.M)
if not cond or "github.event_name != 'release'" not in cond.group(1):
    fail("ci.yml: job linux re-runs on a release event, on a commit its push "
         "already tested; give it `if: github.event_name != 'release'`")
# The Windows binary is run where it is built: its banner, and an info read
# of a committed image. Comments left out, as below.
win = "\n".join(ln for ln in ci_jobs.get("mingw", [])
                if not ln.lstrip().startswith("#"))
if "./cyanrip.exe --version" not in win or \
        "./cyanrip.exe -d tests/fixtures/" not in win:
    fail("ci.yml: the mingw job builds cyanrip.exe and does not run it; a "
         "build nothing has run is a claim, not a result (round 35 lap 3 S11)")
rel = "\n".join(ci_jobs.get("mingw-release", []))
if "merge-base --is-ancestor" not in rel or "origin/platterpus-fork" not in rel:
    fail("ci.yml: mingw-release attaches a binary without checking that the "
         "released commit is on platterpus-fork")
# Comments left out: a step named in a comment is not a step that runs.
ev = "\n".join(ln for ln in ci_jobs.get("evidence", [])
               if not ln.lstrip().startswith("#"))
# --current is HR-2.1 b: a removal's folders compared with the evidence commit
# on the default branch as it stands, before the removal merges.
for need in ("CYANRIP_EVIDENCE_REQUIRED", "verify-rows", "--current",
             "check-tags", "'Settled facts'",
             "cache_table_matches_the_transcripts", "filed_rig_is_mappable",
             "'No personal details in new evidence'",
             "'Lap statements are well formed'"):
    if need not in ev:
        fail(f"ci.yml: the evidence job does not run {need}")
# A new lap is held to both sides' lists before it can merge (our owner,
# 2026-12-27). It must not be able to pass by failing, or by a shell's `||`.
lint = "\n".join(ln for ln in ci_jobs.get("lint", []) if not ln.lstrip().startswith("#"))
if not re.search(r"if: github\.event_name == 'pull_request'\n\s+run: python3 tools/items-delta\.py new "
                 r"refs/remotes/origin/platterpus-fork\n", lint + "\n") or "continue-on-error" in lint:
    fail("ci.yml: the lint job does not hold a pull request's new laps to both "
         "sides' open items (tools/items-delta.py new)")

# I16 (round 34): the Windows build's sources, pinned as the actions are. A
# call that names no commit, or a variable that is not a full SHA, would build
# whatever a branch held that day, which is what this replaced.
mingw = ROOT / ".github" / "mingw-build.sh"
script = mingw.read_text(encoding="utf-8") if mingw.exists() else ""
shas = dict(re.findall(r"^(\w+)=([0-9a-f]{40})\s*$", script, re.M))
calls = re.findall(r"^\s*cyan_do_vcs\s+(.*)$", script, re.M)
for call in calls:
    m = re.match(r'"https://[^"]+"\s+"\$(\w+)"\s+\S', call)
    if not m or m.group(1) not in shas:
        fail(f"mingw-build.sh: `cyan_do_vcs {call}` is not one commit named "
             "by a full SHA and its release")
if len(calls) < 5:
    fail(f"mingw-build.sh: {len(calls)} cyan_do_vcs calls found, expected the "
         "five git libraries; the pattern has stopped matching")
# A library whose sources are not in git is pinned by its tarball's SHA-256,
# which cyan_do_tarball checks before anything in it is used.
sums = dict(re.findall(r"^(\w+)=([0-9a-f]{64})\s*$", script, re.M))
tarballs = re.findall(r"^\s*cyan_do_tarball\s+(.*)$", script, re.M)
for call in tarballs:
    m = re.match(r'"https://[^"]+\.tar\.gz"\s+"\$(\w+)"\s+\S', call)
    if not m or m.group(1) not in sums:
        fail(f"mingw-build.sh: `cyan_do_tarball {call}` is not one tarball named "
             "by its full SHA-256 and its release")
if tarballs and not re.search(r'^\s*echo "\$sha256  \$file" \| sha256sum -c -', script, re.M):
    fail("mingw-build.sh: cyan_do_tarball no longer checks the tarball's SHA-256")
calls += tarballs
if re.search(r"^[^#\n]*git clone", script, re.M):
    fail("mingw-build.sh runs git clone, which fetches a branch, not a commit")

# 3.7: the TSan row reads tests/tsan.supp through the suite's tsan setup.
# ignore_noninstrumented_modules dropped every access inside FFmpeg, the
# encoder threads' reads of a handed-over frame among them. It can come back
# anywhere an option reaches TSan, not only ci.yml: another workflow or a
# script under .github/, the suite's own TSAN_OPTIONS in a meson.build, a
# test or tool that sets the environment, or a __tsan_default_options() in
# the source. So every file that runs or builds is read, which is everything
# under .github/, src/, tests/ and tools/ and the top-level build files, and
# not the prose: the documentation, the fixtures, this file, which names the
# option to find it, and tests/tsan.supp's comment lines, which say why it
# went (a suppression file takes no options). A sanitizer option is only ever
# set as name=value, in TSAN_OPTIONS or a __tsan_default_options() string, so
# that is what matches; a sentence naming the option sets nothing.
OLD_TSAN_OPTION = "ignore_noninstrumented_modules"
SETS_OLD_TSAN_OPTION = re.compile(OLD_TSAN_OPTION + r"\s*=")
SELF = pathlib.Path(__file__).resolve()
tsan_scanned = []
for top in (ROOT / ".github", ROOT / "src", ROOT / "tests", ROOT / "tools"):
    for path in sorted(top.rglob("*")):
        if not path.is_file() or path.resolve() == SELF \
                or (ROOT / "tests" / "fixtures") in path.parents \
                or "__pycache__" in path.parts:
            continue
        tsan_scanned.append(path)
tsan_scanned += [p for p in (ROOT / n for n in ("meson.build", "meson.options",
                                                "meson_options.txt"))
                 if p.is_file()]
for need in (WF / "ci.yml", ROOT / "tests" / "meson.build",
             ROOT / "tests" / "tsan.supp", ROOT / "meson.build"):
    if need not in tsan_scanned:
        fail(f"the {OLD_TSAN_OPTION} check did not read {need.relative_to(ROOT)}")
for path in tsan_scanned:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    for number, line in enumerate(text.splitlines(), 1):
        if not SETS_OLD_TSAN_OPTION.search(line):
            continue
        if path.name == "tsan.supp" and line.lstrip().startswith("#"):
            continue
        fail(f"{path.relative_to(ROOT)}:{number} sets {OLD_TSAN_OPTION}, "
             "which hides the encoder side of the frame handoff; "
             "tests/tsan.supp replaces it")
meson_tests = (ROOT / "tests" / "meson.build").read_text(encoding="utf-8")
if not re.search(r"add_test_setup\('tsan',[^)]*is_default: true", meson_tests) \
        or "'tsan.supp'" not in meson_tests:
    fail("tests/meson.build no longer loads tests/tsan.supp by default in a "
         "TSan build, so the thread row would run with no suppressions")

# 3.6: the static-analysis step, run as Actions runs a script with no
# `shell:`, `bash -e {0}`, on stubs of meson and ninja. A build that fails
# must fail it, as must a build that passes with a finding; a clean one not.
analysis = step_script(ci.splitlines(), "Static analysis")
bash = shutil.which("bash")
if analysis is None:
    fail("ci.yml: no `Static analysis` step with a run script")
elif bash is None:
    fail("no bash here to run the static-analysis step with")
else:
    with tempfile.TemporaryDirectory(prefix="cyanrip-wf-") as d:
        tmp = pathlib.Path(d)
        (tmp / "step.sh").write_text(analysis + "\n", encoding="utf-8")
        stubs = tmp / "bin"
        stubs.mkdir()
        (stubs / "meson").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (stubs / "ninja").write_text(
            '#!/bin/sh\ncase "$NINJA_STUB" in\n'
            'fail) echo "FAILED: src/cyanrip.p/x.c.o"; exit 1;;\n'
            'finding) echo "x.c:1:1: warning: leak [-Wanalyzer-malloc-leak]";;\n'
            'esac\nexit 0\n', encoding="utf-8")
        for stub in stubs.iterdir():
            stub.chmod(0o755)
        for mode, want in (("fail", False), ("finding", False), ("clean", True)):
            env = dict(os.environ, NINJA_STUB=mode,
                       PATH=f"{stubs}{os.pathsep}{os.environ.get('PATH', '')}")
            r = subprocess.run([bash, "-e", str(tmp / "step.sh")], cwd=tmp,
                               env=env, capture_output=True, text=True,
                               encoding="utf-8", timeout=60)
            if (r.returncode == 0) != want:
                fail(f"ci.yml: the static-analysis step, run as `bash -e` with "
                     f"a {mode} build, exited {r.returncode}")

# The history fetch tries again when GitHub refuses it, as it refused one job's
# on 2026-12-27, and stops after four tries. Run on stubs of git and sleep:
# git says the clone is shallow, and fails its first $FAILS network commands.
fetch = ROOT / ".github" / "fetch-history.sh"
FETCH_CASES = (
    # what, arguments, network failures, ls-remote's answer, ok, network calls
    ("clean", [], 0, 0, True, ["fetch"]),
    ("refused once", [], 1, 0, True, ["fetch"] * 2),
    ("refused every time", [], 99, 0, False, ["fetch"] * 4),
    ("ls-remote refused once", ["--evidence"], 1, 0, True,
     ["ls-remote"] * 2 + ["fetch"]),
    ("no evidence branch", ["--evidence"], 0, 2, True, ["ls-remote", "fetch"]),
)
if bash is not None:
    with tempfile.TemporaryDirectory(prefix="cyanrip-wf-") as d:
        tmp = pathlib.Path(d)
        stubs = tmp / "bin"
        stubs.mkdir()
        (stubs / "sleep").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (stubs / "git").write_text(
            "#!/bin/sh\n"
            '[ "$1" = rev-parse ] && { echo true; exit 0; }\n'
            'echo "$1" >> "$CALLS"\n'
            '[ "$(wc -l < "$CALLS")" -le "$FAILS" ] && exit 128\n'
            '[ "$1" = ls-remote ] && exit "$LS_REMOTE"\n'
            "exit 0\n", encoding="utf-8")
        for stub in stubs.iterdir():
            stub.chmod(0o755)
        for what, more, fails, answer, ok, want in FETCH_CASES:
            calls_log = tmp / f"{what}.calls"
            env = dict(os.environ, CALLS=str(calls_log), FAILS=str(fails),
                       LS_REMOTE=str(answer), GITHUB_SHA="0" * 40,
                       PATH=f"{stubs}{os.pathsep}{os.environ.get('PATH', '')}")
            r = subprocess.run(["sh", str(fetch), "platterpus-fork", *more],
                               cwd=tmp, env=env, capture_output=True, text=True,
                               encoding="utf-8", timeout=60)
            made = calls_log.read_text(encoding="utf-8").split()
            if (r.returncode == 0) != ok or made != want:
                fail(f"fetch-history.sh, {what}: exited {r.returncode} after "
                     f"{made}, not {'0' if ok else 'a failure'} after {want}")

# The packages are fetched from another mirror where the first is slow, which
# ended three jobs on 2026-12-28, and installed once, outside any time limit.
# Run on stubs: `timeout` says its first $FAILS commands ran out of time.
apt_install = ROOT / ".github" / "apt-install.sh"
APT_CASES = (("fast", 0, True, True), ("slow once", 1, True, False),
             ("slow every time", 99, False, False))
if not sys.platform.startswith("linux"):
    print("not run here: apt-install.sh, for Ubuntu's runners and its sed alone")
elif bash is not None:
    with tempfile.TemporaryDirectory(prefix="cyanrip-wf-") as d:
        tmp = pathlib.Path(d)
        stubs, sources = tmp / "bin", tmp / "sources"
        stubs.mkdir()
        sources.mkdir()
        (stubs / "sudo").write_text(
            '#!/bin/sh\n[ "$1" = cp ] || exec "$@"\n', encoding="utf-8")
        (stubs / "timeout").write_text(
            '#!/bin/sh\necho "$2" >> "$CALLS"\nshift 2\n'
            '[ "$(grep -c "^[0-9]" "$CALLS")" -le "$FAILS" ] && exit 124\n'
            'exec "$@"\n', encoding="utf-8")
        (stubs / "apt-get").write_text(
            '#!/bin/sh\necho "apt-get $*" >> "$CALLS"\n', encoding="utf-8")
        for stub in stubs.iterdir():
            stub.chmod(0o755)
        for what, fails, ok, azure in APT_CASES:
            calls_log, mirrors = tmp / f"{what}.calls", tmp / f"{what}.mirrors"
            mirrors.write_text("http://azure.archive.ubuntu.com/ubuntu/\tpriority:1\n"
                               "https://archive.ubuntu.com/ubuntu/\tpriority:2\n",
                               encoding="utf-8")
            source = sources / "ubuntu.sources"
            source.write_text("URIs: http://azure.archive.ubuntu.com/ubuntu/\n",
                              encoding="utf-8")
            env = dict(os.environ, CALLS=str(calls_log), FAILS=str(fails),
                       APT_MIRRORS=str(mirrors), APT_SOURCES=str(sources),
                       PATH=f"{stubs}{os.pathsep}{os.environ.get('PATH', '')}")
            r = subprocess.run(["sh", str(apt_install), "one", "two"], cwd=tmp,
                               env=env, capture_output=True, text=True,
                               encoding="utf-8", timeout=60)
            made = calls_log.read_text(encoding="utf-8").splitlines()
            tries = [m for m in made if m.isdigit()]
            installs = [m for m in made if m == "apt-get install -y one two"]
            left = ["azure" in p.read_text(encoding="utf-8") for p in (mirrors, source)]
            if ((r.returncode == 0) != ok or len(tries) != min(fails, 2) + 1
                    or len(installs) != ok or left != [azure] * 2
                    or ("apt-get install -y --download-only one two" in made) != ok
                    or "https://archive.ubuntu.com" not in mirrors.read_text(encoding="utf-8")):
                fail(f"apt-install.sh, {what}: exited {r.returncode} after {made}; "
                     f"Azure's mirror still there: {left}: {r.stderr}")
# And every job that installs with apt does it through that script
for p in files:
    for ln in p.read_text(encoding="utf-8").splitlines():
        if re.search(r"^[^#]*\bapt(-get)? install\b", ln):
            fail(f"{p.name}: {ln.strip()!r} is not .github/apt-install.sh")

if failures:
    print(f"{failures} failure(s)")
    sys.exit(1)
print(f"ok: {len(files)} workflows, {pins} pinned actions, {gits} pinned "
      f"git installs, "
      f"{writers} jobs with contents: write, {len(calls)} pinned Windows "
      "sources")
