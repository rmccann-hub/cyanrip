#!/usr/bin/env python3
"""tools/items-delta.py reads both sides' lists as a lap reports them.

Our owner, 2026-12-16: each side reports what opened and closed in its list,
and reads the other's. Built here: a repository whose docs/OPEN-ITEMS.md
gains, loses and moves rows between two commits, and one whose TASKS.md
gains a row, closes one and keeps another, so each line the tool prints is
checked against a change made on purpose, and a row that did not change is
checked not to be printed.
"""

import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "items-delta.py"
fails = 0


def check(ok, msg):
    global fails
    print(("ok   " if ok else "FAIL: ") + msg)
    fails += not ok


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout.strip()


def commit(repo, path, text):
    f = repo / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    git(repo, "add", path)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")
    return git(repo, "rev-parse", "HEAD")


def run(*args):
    r = subprocess.run([sys.executable, str(TOOL), *args], capture_output=True,
                       text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as d:
    ours = pathlib.Path(d) / "ours"
    ours.mkdir()
    git(ours, "init", "-q")
    a = commit(ours, "docs/OPEN-ITEMS.md",
               "# Open items\n\n## Ours\n\n| Id | Item |\n|---|---|\n"
               "| US-1 | **Kept** | x |\n| US-2 | **Closed later** | x |\n"
               "\n## Needs a drive\n\n| HW-3 | **Moves to ours** | x |\n")
    b = commit(ours, "docs/OPEN-ITEMS.md",
               "# Open items\n\n## Ours\n\n| Id | Item |\n|---|---|\n"
               "| US-1 | **Kept** | x |\n| HW-3 | **Moves to ours** | x |\n"
               "| US-9 | **Opened now** | x |\n\n## Needs a drive\n\n")
    rc, out = run("ours", a, b, "--repo", str(ours))
    check(rc == 0 and "opened: US-9 (Ours): Opened now" in out, f"a new row is opened: {out}")
    check("closed: US-2 (Ours): Closed later" in out, "a row gone is closed")
    check("moved:  HW-3: Needs a drive -> Ours" in out, "a row whose section changed is moved")
    check("US-1" not in out, "a row that did not change is not printed")
    check("open now: 3 -- 3 Ours" in out and "1 opened, 1 closed" in out, "the counts")

    theirs = pathlib.Path(d) / "theirs"
    theirs.mkdir()
    git(theirs, "init", "-q")
    # Their rule for a row's state (scripts/roadmapgen/records.py's row_state):
    # the first checkbox within 400 characters, [x] done wherever it stands,
    # [?] open, and a note in prose before the first checkbox triaged.
    rows = ("| R2 | [~] **Stays in part** x |\n| R3 | **Decided 2026-12-09:** **A prose row** x |\n"
            "| R5 | **Built 2026-12-01:** [x] **A tick after a note** x |\n"
            "| R6 | [?] **Blocked** x |\n| R7 | **Audit 2026-12-02:** [~] **A note first** x |\n")
    a = commit(theirs, "TASKS.md",
               "| Id | Task |\n|---|---|\n| R1 | [ ] **Will close** x |\n" + rows)
    b = commit(theirs, "TASKS.md",
               "| Id | Task |\n|---|---|\n| R1 | [x] **Done 2026-12-16:** **Will close** x |\n" + rows +
               "| R4 | [ ] **Brand new, 2026-12-21** (found). **To do:** x |\n"
               "| R1 | [ ] **An older copy** x |\n")
    rc, out = run("theirs", str(theirs), a, b)
    check(rc == 0 and "new:     R4 [open]: Brand new, 2026-12-21\n" in out,
          f"a new row and its state, named by its first bold phrase that is not "
          f"a label, though it carries a date (their R406): {out}")
    check("changed: R1 open -> done: Will close" in out,
          "a closed row is changed, named by its undated bold phrase, and its older copy is ignored")
    check(all(f"R{n}" not in out for n in (2, 3, 5, 6, 7)), "rows that did not change are not printed")
    check("rows now: 7 -- 2 done, 1 in part, 2 open, 2 triaged" in out,
          "a tick after a note is done, [?] is open, and a note before a checkbox, or no checkbox, is triaged")
    check("their generated r_table: none in TASKS.md at " + b in out,
          "a file with no generated counts says the counts are this reader's alone")

    show_text = (git(theirs, "show", f"{b}:TASKS.md") + "\n"
                 '  "r_table": {"rows": 7, "done": 2, "in_part": 1, "open": 2, "triaged": 2, "missing": 0},\n')
    good = commit(theirs, "TASKS.md", show_text)
    rc, out = run("theirs", str(theirs), b, good)
    check(rc == 0 and "agrees with their generated r_table" in out, f"counts that match theirs agree: {out}")
    bad = commit(theirs, "TASKS.md", show_text.replace('"open": 2, "triaged": 2', '"open": 1, "triaged": 3'))
    rc, out = run("theirs", str(theirs), b, bad)
    check(rc == 1 and "DISAGREES with their generated r_table: open 2 here, 1 theirs; triaged 2 here, 3 theirs" in out,
          f"counts that differ from theirs are named, and the exit says so: {out}")

    rc, out = run("ours", "nosuchcommit", "HEAD", "--repo", str(ours))
    check(rc != 0 and "cannot read docs/OPEN-ITEMS.md at nosuchcommit" in out,
          "a commit that does not resolve is refused, not read as empty")

print("items delta: every check passed" if not fails else f"{fails} check(s) failed")
sys.exit(1 if fails else 0)
