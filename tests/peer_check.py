#!/usr/bin/env python3
"""tools/peer-check.py runs the other side's checkers on a lap, and says so truly.

Against a stand-in for their repository, built here, whose two checkers answer as
the test tells them: so what is tested is that each is run on the lap itself, in a
copy where our branch of record holds it, and that a refusal, a checker missing
and a clone that is not there are three different answers.
"""

import pathlib
import subprocess
import sys
import tempfile

import quiet_git

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAP = "docs/handshake/round-48-lap-03.md"
fails = 0


def check(ok, msg):
    global fails
    print(("ok   " if ok else "FAIL: ") + msg)
    fails += not ok


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def run(peer, lap=LAP):
    r = subprocess.run([sys.executable, "tools/peer-check.py", lap, "--peer", str(peer)], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", env=NEWER)
    return r.returncode, r.stdout + r.stderr


# Each prints what it was given: the lap's round and lap, and whether our branch
# of record, in the clone it was pointed at, holds that lap.
READS = '''import pathlib, subprocess, sys
lap = pathlib.Path(next(a for a in sys.argv if a.endswith(".md")))
print("read", [x for x in lap.read_text(encoding="utf-8").splitlines() if x.startswith("HANDSHAKE-LAP")])
held = subprocess.run(["git", "-C", str(lap.parent), "cat-file", "-e", "origin/platterpus-fork:docs/handshake/" + lap.name])
print("published" if held.returncode == 0 else "not published")
sys.exit({code})
'''


def peer(d, name, language, handshake):
    repo = pathlib.Path(d) / name
    (repo / "scripts").mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    for tool, code in (("lap_language.py", language), ("handshake.py", handshake)):
        if code is not None:
            (repo / "scripts" / tool).write_text(READS.replace("{code}", str(code)), encoding="utf-8")
    (repo / "x").write_text("x", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "x")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return repo, git(repo, "rev-parse", "HEAD")


def ours():
    return git(ROOT, "for-each-ref", "*/platterpus-fork", "refs/heads", "refs/remotes"), git(ROOT, "status", "--short", "docs/handshake")


before = ours()
with tempfile.TemporaryDirectory() as d:
    # Under a git that tidies in the background, as a newer one does: the tool
    # tells it not to, or it cannot delete its two clones and gives that as why.
    NEWER = quiet_git.tidying(d)
    repo, sha = peer(d, "passes", 0, 0)
    code, out = run(repo)
    check(code == 0 and out.count("read ['HANDSHAKE-LAP: 3']") == 2, "both checkers are run on the lap itself")
    check(out.count("    published") == 2, "in a clone whose branch of record holds it")
    check(f"both pass it, read by platterpus@{sha}" in out, "and it names the commit whose checkers they were")
    for name, codes in (("language", (1, 0)), ("handshake", (0, 1))):
        code, out = run(peer(d, name, *codes)[0])
        check(code == 1 and "REFUSED" in out and "both pass" not in out, f"a refusal by {name} alone is a refusal")
    code, out = run(peer(d, "crashes", 3, 0)[0])
    check(code == 2, "a checker that answers with neither is not a refusal")
    code, out = run(peer(d, "lacks", None, 0)[0])
    check(code == 2 and "has no scripts/lap_language.py" in out and "pass" not in out, "a checker missing is said, not passed")
    code, out = run(pathlib.Path(d) / "nowhere")
    check(code == 2 and "CANNOT CHECK" in out, "no clone is said, not passed")
    code, out = run(repo, "docs/handshake/round-99-lap-01.md")
    check(code == 2 and "no lap at" in out, "no lap is said, not passed")
check(ours() == before, "our own tree and branches are as they were")
sys.exit(1 if fails else 0)
