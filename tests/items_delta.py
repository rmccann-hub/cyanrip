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
import re
import subprocess
import sys
import tempfile

import quiet_git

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

    # A LAP LISTS EVERY OPEN ITEM (our owner, 2026-12-26). `ours` holds US-1,
    # HW-3 and US-9 open at its newest commit; `theirs` R2, R3, R4, R6 and R7,
    # with R1 and R5 done.
    head = git(ours, "rev-parse", "HEAD")
    whole = (f"HANDSHAKE-FROM-COMMIT: {head}\n\n## What this lap carries\n\nS1 NOTE: US-1.\n\n"
             "## Open items, both ways\n\n"
             "S2 NOTE: Kept: our US-1. Where: x. On us. Closes when y. Agreed.\n\n"
             "S3 NOTE: Moved: our HW-3, your R2. On our owner. Closes when y.\n\n"
             "S4 NOTE: Opened: our US-9. On you. Closes when y.\n\n"
             "S5 NOTE: The rest of yours: R3, R4, R6 and R7.\n\n"
             "S6 ASK: Answer S2 to S5: agree, or say what differs.\n  target: NEXT-ROUND\n\n"
             "## Diagnostics\n\nS7 NOTE: US-9 and R4 again.\n")
    lap = pathlib.Path(d) / "lap.md"

    def listed(text, *more):
        lap.write_text(text, encoding="utf-8")
        return run("lap", str(lap), "--repo", str(ours), *more)
    peer = ("--peer", str(theirs), "--at", good)
    rc, out = listed(whole, *peer)
    check(rc == 0 and "3 open row(s) of ours" in out and "5 of theirs" in out and "0 problem(s)" in out,
          f"a lap that lists both sides' open items passes: {out}")
    rc, out = listed(whole)
    check(rc == 0 and "theirs not looked at, for want of --peer" in out,
          f"without a clone of theirs it says theirs was not looked at: {out}")
    for was, now, said in (
            ("our US-1. Where", "our US-10. Where", "US-1 is open and no statement there"),
            ("On our owner. Closes when y.", "On our owner.", "HW-3 is open and no statement there says what it `Closes` on"),
            ("On you. Closes", "Closes", "US-9's statement does not say `On` whom it is"),
            ("R3, R4, R6", "R3, R6", "R4 is open in their list and not named there"),
            ("S6 ASK: Answer", "S6 NOTE: Answer", "no ASK there asks the other side to agree"),
            ("## Open items, both ways", "## Items, both ways", "no section headed `## Open items`")):
        check(whole.count(was) == 1, f"{was!r} is in the lap once")
        rc, out = listed(whole.replace(was, now), *peer)
        check(rc == 1 and said in out and "1 problem(s)" in out, f"{now!r} is refused: {out}")

    # FROM ROUND 48 LAP 5, SEVEN PARTS (our owner, 2026-12-27: "enforce all on
    # our end"), and every check by the name the shared lap format gives it. `ours` closes US-1 and opens US-10 between two laps; R4 closes
    # and R8 opens in `theirs`; their parity table grades 20 regards.
    regards = "".join(f"| {n} | Regard {n} | x | x | {g} | x | x |\n" for n, g in enumerate(
        ["Better"] * 12 + ["Behind until one is sent", "Better (was Behind; two (see G) disagree)",
                           "Equal on this drive"] + ["Equal"] * 6, 1))
    parity = f"# Parity\n\n### F3. Every regard\n\n| # | R | E | U | G | T | W |\n|---|\n{regards}\n### F4. Next\n"
    commit(theirs, "docs/eac-parity.md", parity)
    read_at = commit(theirs, "TASKS.md", "| R2 | [~] **In part** x |\n| R4 | [ ] **Will close** x |\n")
    now_at = commit(theirs, "TASKS.md", "| R2 | [~] **In part** x |\n| R4 | [x] **Will close** x |\n"
                    "| R8 | [ ] **New** x |\n| R9 | [x] **New and done** x |\n")
    commit(ours, "README.md", "one\n")
    base = commit(ours, "Changelog.md", "US-1 is still open.\n")
    commit(ours, "docs/handshake/round-48-lap-03.md",
           f"HANDSHAKE-ROUND: 48\nHANDSHAKE-LAP: 3\nHANDSHAKE-FROM-COMMIT: {base}\n"
           f"HANDSHAKE-INBOUND-OBSERVED: none. Your `main` at `{read_at[:12]}`, read today.\n")
    commit(ours, "docs/handshake/inbound/round-48-lap-04.md", "S7 ASK: Will you?\n\nS8 NOTE: HW-3 and US-9.\n")
    commit(ours, "docs/OWNER-GUIDE.md", "two\n")
    commit(ours, "docs/history/OLD.md", "a record\n")
    commit(ours, "README.md", "two\n")
    commit(ours, "docs/OPEN-ITEMS.md", "## Ours\n\n| HW-3 | **Kept** | x |\n| US-9 | **Kept** | x |\n"
           "| US-10 | **Opened since** | x |\n")
    head = commit(ours, "Changelog.md", "US-1 is still open.\nUS-1 closed.\n")
    checks = re.findall(r"(?m)^\| `([a-z-]+)` \|", (ROOT / "docs/handshake/draft-shared-v15/lap-format.md")
                        .read_text(encoding="utf-8").split("| Check |")[1].split("\n\n")[0])
    check(len(checks) == 16, f"sixteen checks are named by the format: {checks}")
    five = f"""HANDSHAKE-ROUND: 48
HANDSHAKE-LAP: 5
HANDSHAKE-FROM-COMMIT: {head}

## What this lap carries

S1 ACCEPT: Yours.
  answers: platterpus:R48.L4.S7

S2 FINDING yours: A thing.

S3 ASK: Fix it?

## Where everything stands: Landmarks

S4 NOTE: Reached x.

## Where everything stands: Closed

S5 NOTE: Ours: US-1. Documents: `README.md`, `docs/history/`.

S12 NOTE: Yours: R4 and R9.

## Where everything stands: New

S13 NOTE: US-10, found by us.

## Where everything stands: Pending

S6 NOTE: HW-3, R2. Where: x. On: our owner. Closes when: y. Agreed: yes, your S1.

## Where everything stands: Open

S7 NOTE: US-9, US-10, R8. Where: S2 and S3. On: you. Closes when: y. Agreed: asked here.

S8 NOTE: Parity, rows 13 and 15, your R2. Where: your F3. On: you. Closes when: each is shown. Agreed: asked here.

S16 ACCEPT: Your US-9.
  re: platterpus:R48.L4.S8

S9 ASK: For S6 to S8: say agreed, or what you would change.

## Where everything stands: Documents

S10 DID: Ours: `README.md`, `docs/OWNER-GUIDE.md`. Yours: your parity file.

S11 ASK: Are your documents and your list up to date?

## Where everything stands: Enforced

S14 NOTE: {", ".join(f"`{c}`" for c in checks)}.

S15 ASK: Does your own tool refuse a lap of yours for each?
"""
    peer = ("--peer", str(theirs), "--at", now_at)
    rc, out = listed(five, *peer)
    check(rc == 0 and "3 open row(s) of ours" in out and "2 of theirs" in out and "0 problem(s)" in out
          and "since our last lap 1 of ours opened, and closed 1 of ours, 2 of theirs; 2 parity regard(s) not settled; "
              "2 living document(s)" in out,
          f"a lap with the seven parts whole passes, and says what it was held to: {out}")
    rc, out = listed(five)
    check(rc == 0 and "theirs not looked at, for want of --peer" in out, f"and without their clone, on ours: {out}")
    for was, now, said in (
            ("stands: Landmarks", "stood: Landmarks", "no `## Where everything stands: Landmarks`"),
            ("US-9, US-10, R8", "US-9, R8", "US-10 is open on ours and not under Pending or Open"),
            ("US-9, US-10, R8", "US-9, US-10", "R8 is open on theirs and not under Pending or Open"),
            ("US-9, US-10, R8", "US-9, US-10, platterpus:R8.L4.S1", "R8 is open on theirs and not under Pending or Open"),
            ("Where: x. On", "On", "HW-3's statement does not answer Where"),
            ("On: our owner. ", "", "HW-3's statement does not answer On"),
            ("On: you. Closes when: y. Agreed: asked here", "On: you. Agreed: asked here", "US-9's statement does not answer Closes when"),
            ("Agreed: yes, your S1", "Agreed", "HW-3's statement does not answer Agreed"),
            ("Ours: US-1. Documents", "Ours. Documents", "US-1 closed since our last lap and is not under Closed"),
            (" Documents: `README.md`, `docs/history/`.", "", "US-1 is closed with no `Documents:` naming a file"),
            ("`README.md`, `docs/history/`", "`docs/OPEN-ITEMS.md`", "US-1 is closed with no `Documents:` naming a file"),
            ("`README.md`, `docs/history/`", "`README.md`, `docs/PLAN.md`", "docs/PLAN.md is named as changed and has not changed"),
            ("`docs/history/`", "`docs/upstream/`", "docs/upstream/ is named as changed and has not changed"),
            ("S13 NOTE: US-10", "S13 NOTE: US-9", "US-10 opened since our last lap and is not under New"),
            ("S13 NOTE: US-10, found by us", "S13 NOTE: US-10, US-11, found by us", "S13 names US-11, which is a row of neither list"),
            ("S13 NOTE: US-10, found by us.", "S13 NOTE: US-10.\n\nS17 NOTE: A thing we found.", "S17 under New names no item"),
            ("rows 13 and 15, your R2.", "rows 13 and 15, your R12.", "S8 names R12, which is a row of neither list"),
            ("R4 and R9", "R4", "R9 closed since our last lap and is not under Closed"),
            ("rows 13 and 15", "row 13", "parity regard 15 (Part F3 row 15) is not settled"),
            ("Where: S2 and S3", "Where: S2, your S3", "S3 is an ASK and no statement under Pending or Open says whose"),
            ("Where: S2 and S3", "Where: S3", "S2 is a FINDING and no statement under Pending or Open says whose"),
            ("answers: platterpus:R48.L4.S7", "re: platterpus:R48.L4.S70", "their platterpus:R48.L4.S7 is an ASK and nothing"),
            ("Ours: `README.md`, `docs/O", "Ours: `docs/O", "README.md changed since our last lap and is not under Documents"),
            ("`docs/OWNER-GUIDE.md`", "`docs/OWNER.md`", "docs/OWNER-GUIDE.md changed since our last lap"),
            ("Yours: your parity file.", "", "Documents does not say `Yours`"),
            ("say agreed, or what", "say what", "no ASK under Open asks the other side to agree"),
            ("S11 ASK", "S11 NOTE", "no ASK under Documents asks that their documents"),
            ("your list up to date", "your list new", "no ASK under Documents asks that their documents"),
            ("tool refuse a lap", "tool read a lap", "no ASK under Enforced asks whether"),
            ("`read-back`", "read-back", "the check `read-back` is not named under Enforced")):
        check(five.count(was) >= 1, f"{was!r} is in the lap")
        rc, out = listed(five.replace(was, now, 1), *peer)
        check(rc == 1 and said in out, f"{now!r} for {was!r} is refused: {out}")
    none = five.replace("Documents: `README.md`, `docs/history/`.", "Documents: none, a mistake of the list's.")
    rc, out = listed(none, *peer)
    check(rc == 0 and "0 problem(s)" in out, f"none, with why, is an answer: {out}")
    # Their last lap answered US-9 and not HW-3, both open when our last one went.
    commit(ours, "docs/handshake/inbound/round-48-lap-04.md", "S7 ASK: Will you?\n\nS8 NOTE: US-9.\n")
    head2 = commit(ours, "docs/history/OLD.md", "a record, again\n")
    rc, out = listed(five.replace(head, head2), *peer)
    check(rc == 1 and "HW-3 was left out of their last lap and Enforced does not tell them" in out and "1 problem(s)" in out,
          f"a row of ours their last lap left out is told to them: {out}")
    rc, out = listed(five.replace(head, head2).replace("S14 NOTE: ", "S14 NOTE: You left out HW-3. "), *peer)
    check(rc == 0, f"and told, it passes: {out}")
    commit(ours, "docs/handshake/inbound/round-48-lap-04.md", "S7 ASK: Will you?\n\nS8 NOTE: No, HW-3 and US-9.\n")
    quiet = commit(ours, "Changelog.md", "US-1 is still open.\nUS-10 opened.\n")
    rc, out = listed(five.replace(head, quiet), *peer)
    check(rc == 1 and "US-1 closed since our last lap and Changelog.md does not name it" in out and "1 problem(s)" in out,
          f"an item closed that the Changelog leaves out is refused, a line from before not counting: {out}")
    broken = commit(theirs, "docs/eac-parity.md", parity.replace("### F3.", "### F9."))
    rc, out = listed(five.replace(head, quiet), "--peer", str(theirs), "--at", broken)
    check(rc == 1 and "no Part F3 table read" in out, f"a parity table it cannot read is refused, never counted as none: {out}")

    # WHAT CI RUNS ON A PULL REQUEST: each lap it adds, against their repository
    # as it stands, and nothing fetched where it adds none.
    nowhere = f"file://{d}/nowhere"
    rc, out = run("new", quiet, "--from", nowhere, "--repo", str(ours))
    check(rc == 0 and f"no lap of ours is new since {quiet}" in out, f"no new lap, and their repository is not asked for: {out}")
    commit(theirs, "docs/eac-parity.md", parity)
    commit(ours, "docs/handshake/inbound/round-48-lap-06.md", "S1 NOTE: theirs, and not checked.\n")
    commit(ours, "docs/handshake/round-48-lap-05.md", five)
    r = subprocess.run([sys.executable, str(TOOL), "new", quiet, "--from", f"file://{theirs}", "--repo", str(ours)],
                       capture_output=True, text=True, encoding="utf-8", env=quiet_git.tidying(d))
    rc, out = r.returncode, r.stdout + r.stderr
    check(rc == 0 and "Traceback" not in out and "round-48-lap-05.md: 3 open row(s) of ours" in out and "2 of theirs at origin/HEAD" in out
          and "lap-06" not in out, f"a new lap is held to their list as it stands: {out}")
    commit(theirs, "TASKS.md", "| R2 | [~] **In part** x |\n| R11 | [ ] **Opened while the lap waited** x |\n")
    rc, out = run("new", quiet, "--from", f"file://{theirs}", "--repo", str(ours))
    check(rc == 1 and "R11 is open on theirs and not under Pending or Open" in out,
          f"and refused when an item of theirs opens before it merges: {out}")

# Our own newest lap, from the first the rule meets. Theirs is not here to read:
# the handshake README's *Writing our lap, held* runs this with --peer.
laps = sorted((int(m[1]), int(m[2]), f) for f in (ROOT / "docs" / "handshake").glob("round-*-lap-*.md")
              if (m := re.fullmatch(r"round-(\d+)-lap-(\d+)\.md", f.name)))
check(len(laps) > 100, f"our laps were found: {len(laps)}")
newest = laps[-1]
if newest[:2] < (47, 5):
    print(f"note: {newest[2].name} was sent before our owner's rule of 2026-12-26, so it is not checked")
else:
    rc, out = run("lap", str(newest[2]), "--repo", str(ROOT))
    check(rc == 0, f"our newest lap lists every open item of ours: {out}")

print("items delta: every check passed" if not fails else f"{fails} check(s) failed")
sys.exit(1 if fails else 0)
