#!/usr/bin/env python3
"""Run Platterpus's own lap checkers on a lap of ours, before it is sent.

    tools/peer-check.py docs/handshake/round-NN-lap-LL.md [--peer CLONE]

Theirs is a second implementation of the statement language, written from the text
and not from our code, and it refused two citations of our round 46 lap 13 that
ours passed. Running it was a step done by hand from a script kept nowhere, so it
could be skipped or built wrong again. The shared lap format asks each side to do
it (`lap-format.md`, *How a lap is tested*).

It reads their published `main`, from a clone, and copies it and our tree into two
throwaway clones: their checker reads published branches only, so in the copy of
ours the lap is committed and `platterpus-fork` holds it. Neither real clone is
written to. It runs `scripts/lap_language.py check` and `scripts/handshake.py
--check`, and ends with the commit of theirs that it ran, which D7 of the lap
names.

THIS RUNS THEIR CODE, on this machine, as the step always has. CI does not.

Exits 0 where both pass, 1 where either refuses, 2 where either could not be run.
"""

import argparse
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import evidence  # noqa: E402

PEER = "/home/user/rmccann-hub/platterpus"
RECORD = "platterpus-fork"


class CannotCheck(Exception):
    pass


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       encoding="utf-8", timeout=120)
    if r.returncode != 0:
        raise CannotCheck(f"git {args[0]} in {repo}: {r.stderr.strip()}")
    return r.stdout.strip()


def python_for(tree):
    """A Python their pyproject.toml allows: this one, or the newest found."""
    project = tree / "pyproject.toml"
    m = re.search(r'^requires-python = ">=3\.(\d+)"', project.read_text(encoding="utf-8") if project.is_file() else "", re.M)
    least = int(m.group(1)) if m else 0
    if sys.version_info[1] >= least:
        return sys.executable
    for minor in range(least + 9, least - 1, -1):
        found = shutil.which(f"python3.{minor}")
        if found:
            return found
    raise CannotCheck(f"their checkers need Python 3.{least} or newer, and none is installed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("lap", type=pathlib.Path)
    ap.add_argument("--peer", default=PEER, help=f"a clone of Platterpus, fetched ({PEER})")
    ap.add_argument("--at", default="origin/main", help="their commit (origin/main)")
    a = ap.parse_args()
    lap = a.lap.resolve()
    evidence.no_background_git()
    try:
        if not lap.is_file():
            raise CannotCheck(f"no lap at {a.lap}")
        sha = git(a.peer, "rev-parse", "--verify", f"{a.at}^{{commit}}")
        with tempfile.TemporaryDirectory(prefix="peer-check-") as d:
            theirs, ours = pathlib.Path(d) / "theirs", pathlib.Path(d) / "ours"
            theirs.mkdir()
            git(theirs, "init", "-q")
            # A shallow clone is refused by `git clone`, and taken here.
            git(theirs, "fetch", "-q", "--no-tags", "--update-shallow", str(pathlib.Path(a.peer).resolve()),
                f"+{sha}:refs/remotes/origin/main")
            git(theirs, "checkout", "-q", "-b", "main", "refs/remotes/origin/main")
            subprocess.run(["git", "clone", "-q", "--shared", str(ROOT), str(ours)], check=True,
                           capture_output=True, timeout=120)
            shutil.copy(lap, ours / "docs" / "handshake")
            git(ours, "add", "docs/handshake")
            git(ours, "-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-q",
                "--allow-empty", "-m", "the lap under check")
            git(ours, "update-ref", f"refs/heads/{RECORD}", "HEAD")
            git(ours, "update-ref", f"refs/remotes/origin/{RECORD}", "HEAD")
            # So that a filed run's file is fetched from where ours was cloned from.
            git(ours, "remote", "set-url", "origin", git(ROOT, "remote", "get-url", "origin"))
            python, copy = python_for(theirs), str(ours / "docs" / "handshake" / lap.name)
            codes = []
            for what, args in (("scripts/lap_language.py", ["check", copy, "--peer", str(ours)]),
                               ("scripts/handshake.py", ["--check", copy])):
                if not (theirs / what).is_file():
                    raise CannotCheck(f"their tree at {sha[:12]} has no {what}")
                r = subprocess.run([python, what, *args], cwd=theirs, capture_output=True, text=True,
                                   encoding="utf-8", timeout=600)
                codes.append(r.returncode)
                print(f"$ {what} {args[0]}: exit {r.returncode}")
                print("".join(f"    {line}\n" for line in (r.stdout + r.stderr).replace(d + "/", "").splitlines()
                              if line.strip()), end="")
    except (CannotCheck, OSError, subprocess.SubprocessError) as e:
        print(f"peer-check: CANNOT CHECK {a.lap}: {e}", file=sys.stderr)
        return 2
    said = "both pass it" if not any(codes) else "REFUSED"
    print(f"{a.lap}: {said}, read by platterpus@{sha}")
    return 0 if not any(codes) else 1 if set(codes) <= {0, 1} else 2


if __name__ == "__main__":
    sys.exit(main())
