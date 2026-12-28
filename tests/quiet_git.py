#!/usr/bin/env python3
"""No git started by a test, or by a tool of ours, tidies up behind its back.

From version 2.47 git may start its own maintenance in the background after a
commit or a fetch, and it goes on writing into `.git` for a moment afterwards. A
temporary folder deleted in that moment is refused with *Directory not empty*. It
failed three tests here before it had a name, and on 2026-12-27 a fourth: CI's
Fedora job, on the merge that sent our round 48 lap 5, where tools/peer-check.py
said it could not check, for that reason and not for the true one.

Imported, this turns it off for the test and for whatever it starts, by adding to
the git settings in the environment and never replacing them. Run, it checks that
every test and every tool that builds a repository in a temporary folder has done
so. tidying() makes a git that always tidies, so that a test of a tool does not
have to wait for a new git to do it.
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import evidence  # noqa: E402

BEFORE = dict(os.environ)
evidence.no_background_git()


def tidying(folder):
    """An environment whose `git` goes on writing into `.git` after each clone,
    commit and fetch, in the background, until the folder has gone or ten seconds
    have, unless its settings say not to. It starts from the environment as it was
    before this module quietened it."""
    real = shutil.which("git")
    where = pathlib.Path(folder) / "tidying-git"
    where.mkdir()
    shim = where / "git"
    shim.write_text(f"""#!/bin/sh
"{real}" "$@"; rc=$?
in=.; if [ "$1" = -C ]; then in=$2; fi
for word in "$@"; do last=$word; done
case " $* " in
*" clone "*) in=$last;;
*" commit "*|*" fetch "*) ;;
*) exit $rc;;
esac
if [ "$("{real}" -C "$in" config --get maintenance.auto)" != false ]; then
    dir=$("{real}" -C "$in" rev-parse --absolute-git-dir)
    (end=$(($(date +%s) + 10)); i=0
     while [ -d "$dir/objects" ] && [ "$(date +%s)" -lt $end ]; do
         for n in 1 2 3 4 5 6 7 8 9; do i=$((i+1)); : > "$dir/objects/t$i"; done
     done) >/dev/null 2>&1 </dev/null &
fi
exit $rc
""", encoding="utf-8")
    shim.chmod(0o755)
    return {**BEFORE, "PATH": f"{where}{os.pathsep}{BEFORE['PATH']}"}


def main():
    fails = 0

    def check(ok, msg):
        nonlocal fails
        print(("ok   " if ok else "FAIL: ") + msg)
        fails += not ok

    def asked(env, name):
        return subprocess.run(["git", "config", "--get", name], env=env, capture_output=True, text=True,
                              encoding="utf-8").stdout.strip()

    check(asked(os.environ, "maintenance.auto") == "false" and asked(os.environ, "gc.auto") == "0",
          "git reads both settings from the environment")
    held = {"PATH": BEFORE["PATH"], "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "x.y", "GIT_CONFIG_VALUE_0": "kept"}
    evidence.no_background_git(held)
    check(asked(held, "x.y") == "kept" and asked(held, "maintenance.auto") == "false",
          "and a setting that was there before is kept")

    folder = re.compile(r"\b(?:TemporaryDirectory|mkdtemp)\(")
    # As a git command is written here, `"clone", "-q"`, and not as a word in a list.
    builds = re.compile(r"""["'](?:clone|init)["'],\s*["']-""")
    seen = {"tests": 0, "tools": 0}
    for path in sorted([*(ROOT / "tests").glob("*.py"), *(ROOT / "tools").glob("*.py")]):
        text = path.read_text(encoding="utf-8")
        if path.name == "quiet_git.py" or not (folder.search(text) and builds.search(text)):
            continue
        seen[path.parent.name] += 1
        quiet = "no_background_git(" if path.parent.name == "tools" else "import quiet_git"
        check(quiet in text or "maintenance.auto" in text,
              f"{path.relative_to(ROOT)} builds a repository in a temporary folder and keeps git quiet")
    check(seen["tests"] > 8 and seen["tools"] > 2, f"the files were found: {seen}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
