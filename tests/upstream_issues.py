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

Reports not yet filed go to the filed issue as comments, one file each
(`--comments`), and on 2026-12-24 one comment of all seventeen then unfiled was
86,000 characters where GitHub takes 65,536. So each comment is held to that
limit, the comments together hold each unfiled report once, a missing or edited
one fails `--check`, and one that would be over the limit is not written. The
seventeen were filed that day, so this is proved on a copy of the generator
told they are not; the tree itself must hold a comment only while a report is
unfiled, since a file left behind asks for a second posting.
"""

import concurrent.futures
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

import quiet_git  # noqa: F401  (no git tidies up behind this test)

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

# A report that names another one: report 59 names report 46, which came out as
# "the filter-graph issue (item 4 of this set)6" on 2026-12-29
broken = re.findall(r".{0,40}of this set\)\d.*", have)
if broken:
    fail(f"a report's number was cut in two: {broken}")
elif "report 46" not in (FILE.parent / "defect-reports.md").read_text(encoding="utf-8"):
    print("UNPROBED: no report names report 46, whose number starts as report 4's does")
else:
    print("ok   a report that names report 46 is not taken for one that names report 4")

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

# The tree: comment files only while a report is unfiled.
CLAIM = re.compile(r"\*\*Items (\d+) to (\d+) are not filed yet\*\*")


def items(paths):
    """The item numbers the comment files hold, in order."""
    return sorted(int(n) for p in paths for n in re.findall(
        r"(?m)^## (\d+)\. ", p.read_text(encoding="utf-8")))


def claimed(text):
    m = CLAIM.search(text)
    return list(range(int(m.group(1)), int(m.group(2)) + 1)) if m else []


on_disk = sorted(FILE.parent.glob("comment-items-*.md"))
if items(on_disk) != claimed(have) or bool(on_disk) != bool(claimed(have)):
    fail(f"{[p.name for p in on_disk]} hold items {items(on_disk)}, and "
         f"{FILE.name} says {claimed(have)} are not filed")
else:
    print(f"ok   {len(on_disk)} comment file(s), for the {len(claimed(have))} "
          "reports not filed")


def variant(path, **values):
    """A copy of the generator with each constant named given another value,
    run on this repository."""
    src = TOOL.read_text(encoding="utf-8").replace(
        "pathlib.Path(__file__).resolve().parent.parent",
        f"pathlib.Path({str(ROOT)!r})")
    for name, value in values.items():
        src, n = re.subn(rf"(?m)^{name} = .*$", f"{name} = {value}", src)
        if n != 1:
            fail(f"the generator sets {name} {n} times, want 1")
    path.write_text(src, encoding="utf-8")
    return lambda *args: subprocess.run(
        [sys.executable, str(path), *args], capture_output=True, text=True,
        encoding="utf-8")


# The comments, from a copy told that 24 to 59 are not filed. GitHub's limit is
# written here and not read from the generator, so raising its constant cannot
# pass.
with tempfile.TemporaryDirectory(prefix="upstream-comments-") as tmp:
    tmp = pathlib.Path(tmp)
    unfiled = {"FILED_COUNT": "23", "COMMENTS": "((24, 32), (33, 40), (41, 45), (46, 59))"}
    run = variant(tmp / "unfiled.py", **unfiled)
    good = tmp / "good"
    good.mkdir()
    (good / FILE.name).write_text(run().stdout, encoding="utf-8")
    run("--comments", str(good))
    comments = sorted(good.glob("comment-items-*.md"))
    texts = [p.read_text(encoding="utf-8") for p in comments]
    want = claimed((good / FILE.name).read_text(encoding="utf-8"))
    if len(comments) != 4 or want != list(range(24, 60)) or items(comments) != want:
        fail(f"{[p.name for p in comments]} hold items {items(comments)}, and "
             f"their list says {want} are not filed; want 24 to 59 in four")
        sys.exit(1)
    for p, text in zip(comments, texts):
        if len(text) > 65536:
            fail(f"{p.name} is {len(text)} characters; GitHub takes 65,536")
        if re.search(r"\breport \d", text):
            fail(f"{p.name} calls an item a report, a number upstream never saw")
    print(f"ok   4 comments, {' and '.join(f'{len(t):,}' for t in texts)} "
          "characters, hold items 24 to 59 once each")

    edited, missing = tmp / "edited", tmp / "missing"
    shutil.copytree(good, edited)
    shutil.copytree(good, missing)
    first = comments[0].name
    (edited / first).write_text(texts[0] + "x", encoding="utf-8")
    (missing / first).unlink()
    out = tmp / "out"
    out.mkdir()
    small = variant(tmp / "small.py", COMMENT_LIMIT="40000", **unfiled)
    short = variant(tmp / "short.py", FILED_COUNT="23", COMMENTS="((24, 32),)")
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        ok, ed, mi, sm, sh = pool.map(lambda f: f(), (
            lambda: run("--check", str(good / FILE.name)),
            lambda: run("--check", str(edited / FILE.name)),
            lambda: run("--check", str(missing / FILE.name)),
            lambda: small("--comments", str(out)),
            lambda: short("--comments", str(out))))
    if ok.returncode != 0 or any(x.returncode != 1 or first not in x.stderr
                                 for x in (ed, mi)):
        fail(f"--check exits {ok.returncode} with both comments, "
             f"{ed.returncode} with one edited and {mi.returncode} with one "
             "missing; want 0, 1, 1, the last two naming the file")
    else:
        print("ok   an edited comment and a missing one each fail --check")
    if sm.returncode == 0 or "split it in COMMENTS" not in sm.stderr \
            or sh.returncode == 0 or "once" not in sh.stderr \
            or list(out.iterdir()):
        fail(f"a comment over the limit, or a report in no comment, was not "
             f"refused: exits {sm.returncode} and {sh.returncode}, "
             f"{sorted(x.name for x in out.iterdir())}\n{sm.stderr}{sh.stderr}")
    else:
        print("ok   a comment over the limit and a report left out are each "
              "refused, and nothing is written")

if failures:
    print(f"{failures} failure(s)")
    sys.exit(1)
print("all checks passed")
