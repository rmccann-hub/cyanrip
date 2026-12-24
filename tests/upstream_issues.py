#!/usr/bin/env python3
#
# This file is part of cyanrip.
#
# cyanrip is free software; you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License as published by the Free Software Foundation; either
# version 2.1 of the License, or (at your option) any later version.
#
# cyanrip is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public
# License along with cyanrip; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA

"""tools/gen-upstream-issues.py gives one answer whatever a clone's mirror of
upstream's `master` holds.

On 2026-11-02 docs/upstream/issues-to-file.md passed `--check` here and failed
it in CI, twice: this clone's `master` branch was at `7dbe56a` while CI fetched
`648b1dd`, and which commits link to upstream follows that ref. The file now
names the upstream commit its links were resolved against, and `--check`
renders against that commit. Each probe runs the generator on a view of this
repository with refs of its own, a git directory sharing this one's objects,
so the real refs are never touched:

  * stale: `master` and `origin/master` both at the fork point, the state that
    failed. A render there must differ from the committed file, or the probe
    cannot tell anything and says UNPROBED; `--check` of the committed file
    must pass all the same;
  * ahead: `origin/master` at the pinned commit, `master` at the fork point.
    A render takes `origin/master`, which any fetch moves, and must equal the
    committed file;
  * a file naming a commit the clone lacks fails `--check` with how to get it,
    and a file naming none fails it as stale.

The reports not yet filed go to the filed issue as comments, one file each
(`--comments`), and on 2026-12-24 one comment of all of them was 86,000
characters where GitHub takes 65,536. So each comment file is held to that
limit, the files together hold each unfiled report once, a missing or edited
one fails `--check`, and a comment that would be over the limit is not written.
"""

import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "gen-upstream-issues.py"
FILE = ROOT / "docs" / "upstream" / "issues-to-file.md"
PINNED = re.compile(r"^\*\*Links were resolved against upstream's `master` at "
                    r"`([0-9a-f]{7,40})`\*\*", re.M)

failures = 0


def fail(msg):
    global failures
    failures += 1
    print(f"FAIL: {msg}")


def git(*args, env=None):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                          text=True, env=env, encoding="utf-8")


def gen(*args, env=None):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, env=env,
                          encoding="utf-8")


have = FILE.read_text(encoding="utf-8")
m = PINNED.search(have)
if not m:
    print(f"FAIL: {FILE.name} names no upstream commit its links were "
          "resolved against")
    sys.exit(1)
pin = git("rev-parse", "-q", "--verify", m.group(1) + "^{commit}").stdout.strip()
head = git("rev-parse", "--verify", "HEAD").stdout.strip()
if not pin or not head:
    print(f"FAIL: this clone lacks upstream's {m.group(1)}, which the file "
          "names; CI fetches master, and `git fetch origin master` brings it")
    sys.exit(1)
fork = git("merge-base", head, pin).stdout.strip()

common = pathlib.Path(git("rev-parse", "--git-common-dir").stdout.strip())
if not common.is_absolute():
    common = ROOT / common

with tempfile.TemporaryDirectory(prefix="upstream-issues-") as tmp:
    view = pathlib.Path(tmp) / "view.git"
    subprocess.run(["git", "init", "-q", "--bare", str(view)], check=True)
    (view / "objects" / "info" / "alternates").write_text(
        str(common / "objects") + "\n", encoding="utf-8")
    if (common / "shallow").exists():
        (view / "shallow").write_bytes((common / "shallow").read_bytes())
    env = {**os.environ, "GIT_DIR": str(view)}
    env.pop("GIT_WORK_TREE", None)

    def refs(master, origin):
        git("update-ref", "--no-deref", "HEAD", head, env=env)
        git("update-ref", "refs/heads/master", master, env=env)
        git("update-ref", "refs/remotes/origin/master", origin, env=env)
        got = [git("rev-parse", r, env=env).stdout.strip()
               for r in ("HEAD", "master", "origin/master")]
        if got != [head, master, origin]:
            fail(f"the view's refs are {got}, not {[head, master, origin]}")

    # stale: both mirrors at the fork point
    refs(fork, fork)
    r = gen(env=env)
    if r.returncode != 0:
        fail(f"a render with a stale mirror exited {r.returncode}: {r.stderr}")
    elif r.stdout == have:
        print(f"UNPROBED: a mirror at the fork point {fork[:7]} renders the "
              f"same file as {pin[:7]}, so no ref here could change --check's "
              "answer")
    else:
        print(f"ok   a mirror at {fork[:7]} renders a different file from the "
              f"one pinned to {m.group(1)}")
    r = gen("--check", str(FILE), env=env)
    if r.returncode != 0:
        fail(f"--check followed the stale mirror at {fork[:7]}, not the "
             f"pinned {m.group(1)}: exit {r.returncode}\n{r.stderr}")
    else:
        print(f"ok   --check passes with both mirrors at {fork[:7]}")

    # ahead: a fetch moved origin/master, the branch stayed behind
    refs(fork, pin)
    r = gen(env=env)
    if r.stdout != have:
        fail(f"a render with origin/master at {pin[:7]} and master at "
             f"{fork[:7]} is not the committed file: it took the branch")
    else:
        print(f"ok   a render takes origin/master at {pin[:7]} over master "
              f"at {fork[:7]}")

    # a pin this clone lacks, and no pin
    for name, text, code, needle in (
            ("a pin the clone lacks",
             have.replace(f"at `{m.group(1)}`**", "at `0000000`**", 1), 1,
             "`git fetch origin master` brings it"),
            ("no pin",
             PINNED.sub("", have, count=1), 1,
             "names no upstream commit")):
        p = pathlib.Path(tmp) / "issues.md"
        p.write_text(text, encoding="utf-8")
        r = gen("--check", str(p))
        if r.returncode != code or needle not in r.stderr:
            fail(f"{name}: exit {r.returncode}, want {code} saying "
                 f"{needle!r}:\n{r.stderr}")
        else:
            print(f"ok   {name} fails --check, saying so")

# Every commit ID a report gives is a link, whatever its length. Until
# 2026-12-02 only IDs of exactly seven characters were, so reports 33 and 34's
# eight-character `55bd3235`, `7a318ecb`, `21513c49` and `85346ac1` rendered as
# plain text. An ID counts only if it names a commit this clone reaches; one
# already inside a link is followed by "](".
unlinked = []
seen = 0
for tok in sorted(set(re.findall(r"(?<!\[)`([0-9a-f]{8,12})`(?!\]\()", have))):
    if git("cat-file", "-e", tok + "^{commit}").returncode == 0:
        unlinked.append(tok)
for tok in set(re.findall(r"\[`([0-9a-f]{8,12})`\]\(", have)):
    seen += 1
if unlinked:
    fail(f"commit IDs longer than seven characters left unlinked: "
         f"{', '.join(unlinked)}")
elif not seen:
    print("UNPROBED: no commit ID longer than seven characters in the file, "
          "linked or not")
else:
    print(f"ok   every commit ID longer than seven characters is linked "
          f"({seen} distinct)")

# The comments: GitHub's limit is 65,536 characters, written here and not
# read from the generator, so that raising its constant cannot pass.
comments = sorted(FILE.parent.glob("comment-items-*.md"))
held = []
for p in comments:
    text = p.read_text(encoding="utf-8")
    held += [int(n) for n in re.findall(r"(?m)^## (\d+)\. ", text)]
    if len(text) > 65536:
        fail(f"{p.name} is {len(text)} characters; GitHub takes 65,536")
    if re.search(r"\breport \d", text):
        fail(f"{p.name} calls an item a report, a number upstream never saw")
unfiled = re.search(r"\*\*Items (\d+) to (\d+) are not filed yet\*\*", have)
want = list(range(int(unfiled.group(1)), int(unfiled.group(2)) + 1)) \
    if unfiled else None
if not want or sorted(held) != want:
    fail(f"the comments hold items {held}, and the file says {want} are "
         "not filed")
else:
    print(f"ok   {len(comments)} comments, each under 65,536 characters, hold "
          f"items {want[0]} to {want[-1]} once each")
with tempfile.TemporaryDirectory(prefix="upstream-comments-") as tmp:
    tmp = pathlib.Path(tmp)
    for p in [FILE, *comments]:
        (tmp / p.name).write_bytes(p.read_bytes())
    good = gen("--check", str(tmp / FILE.name)).returncode
    first = tmp / comments[0].name
    first.write_text(first.read_text(encoding="utf-8") + "x", encoding="utf-8")
    edited = gen("--check", str(tmp / FILE.name))
    first.unlink()
    missing = gen("--check", str(tmp / FILE.name))
    if good != 0 or any(r.returncode != 1 or first.name not in r.stderr
                        for r in (edited, missing)):
        fail(f"--check on a copy exits {good}, on one with an edited comment "
             f"{edited.returncode}, on one missing it {missing.returncode}; "
             "want 0, 1, 1, the last two naming the file")
    else:
        print("ok   an edited comment and a missing one each fail --check")
    small = tmp / "small.py"
    src, n = re.subn(r"(?m)^COMMENT_LIMIT = 65536$", "COMMENT_LIMIT = 40000",
                     TOOL.read_text(encoding="utf-8"))
    src = src.replace("pathlib.Path(__file__).resolve().parent.parent",
                      f"pathlib.Path({str(ROOT)!r})")
    small.write_text(src, encoding="utf-8")
    out = tmp / "out"
    out.mkdir()
    r = subprocess.run([sys.executable, str(small), "--comments", str(out)],
                       capture_output=True, text=True, encoding="utf-8")
    if n != 1 or r.returncode == 0 or "split it in COMMENTS" not in r.stderr \
            or list(out.iterdir()):
        fail(f"a comment over the limit was not refused: exit {r.returncode}, "
             f"{sorted(x.name for x in out.iterdir())}\n{r.stderr}")
    else:
        print("ok   a comment over the limit is refused, and none is written")

if failures:
    print(f"{failures} failure(s)")
    sys.exit(1)
print("all checks passed")
