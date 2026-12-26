#!/usr/bin/env python3
"""What opened, closed or changed in each side's one list between two commits.

Our owner, 2026-12-16: *"i want you to get items, pending, complete, or
otherwise from them. i want you to send open items if you find them to them,
and report open, closes, etc, item to them."* Each side's list is one file:
ours `docs/OPEN-ITEMS.md`, a row per open item that leaves in the commit that
closes it; Platterpus's `TASKS.md`, a row per item whose first marker says
`[x]` done, `[~]` in part or `[ ]` open, kept after it closes. So the two are
read differently, and this tool reads both the same way a lap reports them:
what is new, what closed, what changed, and what stands open now.

    items-delta.py ours BASE HEAD           our rows between two of our commits
    items-delta.py theirs PEER BASE HEAD    their rows between two of theirs,
                                            PEER being a clone of Platterpus
    items-delta.py lap LAP [--peer PEER]    that a lap of ours lists them all

`lap` is our owner's rule of 2026-12-26: *"every lap should check for open
items, where they are, who is responcible, and how we close them, and get an
agreement from the other side, every time, for all open items."* A lap of ours
has a section headed *Open items*; each row of our list at the lap's
HANDSHAKE-FROM-COMMIT is a statement there that says On whom it is and what it
Closes on; and one ASK there asks the other side to agree. With PEER, each row
of theirs not done at origin/main (or --at) is named there too.

A row is found by its first column alone, `| US-74 |` or `| R359 |`; the ids
are each file's own, never a list here. Both commits are read with `git show`,
so nothing is checked out and a shallow clone works if it holds both.
"""

import argparse
import collections
import json
import re
import subprocess
import sys

OURS = re.compile(r"^\| ([A-Z]{2,3}-\d+) \| (.*?) \|")
THEIRS = re.compile(r"^\| (R\d{1,5}) \| (.*)$")
MARK = re.compile(r"^\[(x|~| |\?)\]\s*")

# A ROW OF THEIRS IS READ BY THEIR RULE, not one of ours. Their list is theirs
# to classify, and their roadmap generator says how (`row_state`, in
# platterpus@028fa014:scripts/roadmapgen/records.py:96-110): the first
# checkbox within 400 characters of the row's text, `[x]` done wherever it
# stands, `[~]` in part, `[ ]` and `[?]` open, and a row whose status opens
# with a note in prose before its first checkbox, or has none, triaged. This
# read only a marker at the head of the cell and counted 34 rows as "status in
# its text" that their generator reads as 15 triaged, 2 done, 5 in part and 12
# open, and our round 46 lap 5 S15 reported those counts (our lap 7 S12).
# Where their file carries the generated counts, the report compares, so a
# rule that drifts from theirs says so instead of being quoted.
THEIR_MARK = re.compile(r"\[( |~|x|\?)\]")
THEIR_WINDOW = 400
GENERATED = re.compile(r'"r_table":\s*(\{[^{}]*\})')
THEIR_CLASSES = (("done", "done"), ("in part", "in_part"), ("open", "open"),
                 ("triaged", "triaged"))


def show(repo, commit, path):
    r = subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"],
                       capture_output=True, text=True, encoding="utf-8",
                       timeout=60)
    if r.returncode != 0:
        sys.exit(f"items-delta: cannot read {path} at {commit} in {repo}: "
                 f"{r.stderr.strip()}")
    return r.stdout


def title(cell):
    """A row's name, for a reader: its first bold phrase that is not a label,
    since one ending in a colon (`**Done 2026-12-14:**`, `**To do:**`) is a
    status note, not a name; else its first bold phrase; else the cell. Cut
    short. Until 2026-12-22 a dated phrase was taken for a note, so their
    R406, named *"... in one order, 2026-12-21"*, printed as `To do:`."""
    bold = re.findall(r"\*\*(.+?)\*\*", cell)
    named = [s for s in bold if not s.rstrip().endswith(":")]
    t = named[0] if named else (bold[0] if bold else cell)
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= 90 else t[:87].rstrip() + "..."


def ours_rows(text):
    """id -> (section, title). Our list holds only open rows."""
    rows, section = {}, ""
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        m = OURS.match(line)
        if m:
            rows[m.group(1)] = (section, title(m.group(2)))
    return rows


def their_state(text):
    """A row's state as their generator reads it, from the row's text after
    its id: see THEIR_MARK above."""
    head = text[:THEIR_WINDOW]
    m = THEIR_MARK.search(head)
    if m and m.group(1) == "x":
        return "done"
    before = head if m is None else head[:m.start()]
    if m is None or before.strip(" *"):
        return "triaged"
    return "in part" if m.group(1) == "~" else "open"


def theirs_rows(text):
    """id -> (state, title), the first row of each id winning: their table
    keeps one row per id, and a later repeat is an older copy."""
    rows = {}
    for line in text.splitlines():
        m = THEIRS.match(line)
        if not m or m.group(1) in rows:
            continue
        cell = m.group(2).split(" |")[0].strip()
        mk = MARK.match(cell)
        rows[m.group(1)] = (their_state(m.group(2)),
                            title(cell[mk.end():] if mk else cell))
    return rows


def generated_counts(text):
    """Their generator's own counts of the R table, or None where the file
    carries none."""
    m = GENERATED.search(text)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except ValueError:
        return None


def report_ours(repo, base, head):
    a = ours_rows(show(repo, base, "docs/OPEN-ITEMS.md"))
    b = ours_rows(show(repo, head, "docs/OPEN-ITEMS.md"))
    if not b:
        sys.exit("items-delta: no row read from docs/OPEN-ITEMS.md at " + head)
    out = [f"OURS -- docs/OPEN-ITEMS.md, {base} to {head}"]
    for rid in sorted(set(b) - set(a), key=key):
        out.append(f"  opened: {rid} ({b[rid][0]}): {b[rid][1]}")
    for rid in sorted(set(a) - set(b), key=key):
        out.append(f"  closed: {rid} ({a[rid][0]}): {a[rid][1]}")
    moved = [r for r in set(a) & set(b) if a[r][0] != b[r][0]]
    for rid in sorted(moved, key=key):
        out.append(f"  moved:  {rid}: {a[rid][0]} -> {b[rid][0]}")
    by = collections.Counter(s for s, _ in b.values())
    out.append(f"  open now: {len(b)} -- " + ", ".join(f"{n} {s}" for s, n in by.items()))
    out.append(f"  {len(set(b) - set(a))} opened, {len(set(a) - set(b))} closed")
    return out


def report_theirs(repo, base, head):
    a = theirs_rows(show(repo, base, "TASKS.md"))
    head_text = show(repo, head, "TASKS.md")
    b = theirs_rows(head_text)
    if not b:
        sys.exit("items-delta: no row read from TASKS.md at " + head)
    out = [f"THEIRS -- TASKS.md, {base} to {head}"]
    for rid in sorted(set(b) - set(a), key=key):
        out.append(f"  new:     {rid} [{b[rid][0]}]: {b[rid][1]}")
    changed = [r for r in set(a) & set(b) if a[r][0] != b[r][0]]
    for rid in sorted(changed, key=key):
        out.append(f"  changed: {rid} {a[rid][0]} -> {b[rid][0]}: {b[rid][1]}")
    for rid in sorted(set(a) - set(b), key=key):
        out.append(f"  gone:    {rid} [{a[rid][0]}]: {a[rid][1]}")
    by = collections.Counter(s for s, _ in b.values())
    out.append(f"  rows now: {len(b)} -- " + ", ".join(
        f"{by[state]} {state}" for state, _ in THEIR_CLASSES))
    out.append(f"  {len(set(b) - set(a))} new, {len(changed)} changed, {len(set(a) - set(b))} gone")
    gen = generated_counts(head_text)
    if gen is None:
        out.append("  their generated r_table: none in TASKS.md at " + head +
                   ", so these counts are this reader's alone")
        return out, True
    mine = {"rows": len(b), **{key: by[state] for state, key in THEIR_CLASSES}}
    off = [f"{k} {mine[k]} here, {gen.get(k)} theirs" for k in mine if gen.get(k) != mine[k]]
    if off:
        out.append("  DISAGREES with their generated r_table: " + "; ".join(off))
        return out, False
    out.append("  agrees with their generated r_table")
    return out, True


def lap_problems(text, ours, theirs):
    """What a lap's *Open items* section leaves out: `ours` and `theirs` are
    the ids it must hold, `theirs` None where no clone of theirs was given."""
    m = re.search(r"^## Open items\b[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return ["it has no section headed `## Open items`"]
    statements = re.split(r"(?m)^(?=S\d+ )", m.group(1))
    out = []

    def named(rid, s):
        return re.search(rf"(?<![\w-]){re.escape(rid)}(?![\w-])", s)
    for rid in sorted(ours, key=key):
        rows = [s for s in statements if named(rid, s) and "Closes " in s]
        if not rows:
            out.append(f"{rid} is open and no statement there says what it `Closes` on")
        elif not any(re.search(r"\bOn (us|you|both|our owner|your owner|upstream|GitHub)\b", s) for s in rows):
            out.append(f"{rid}'s statement does not say `On` whom it is")
    out += [f"{rid} is open in their list and not named there"
            for rid in sorted(theirs or (), key=key) if not named(rid, m.group(1))]
    if not any(re.match(r"S\d+ ASK\b.*\bagree", s, re.S) for s in statements):
        out.append("no ASK there asks the other side to agree")
    return out


def report_lap(repo, path, peer, at):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"^HANDSHAKE-FROM-COMMIT: (\w{7,40})$", text, re.M)
    if not m:
        sys.exit(f"items-delta: {path} names no HANDSHAKE-FROM-COMMIT")
    ours = ours_rows(show(repo, m.group(1), "docs/OPEN-ITEMS.md"))
    theirs = None
    if peer:
        rows = theirs_rows(show(peer, at, "TASKS.md"))
        if not rows:
            sys.exit(f"items-delta: no row read from TASKS.md at {at}")
        theirs = {r for r, (state, _) in rows.items() if state != "done"}
    bad = lap_problems(text, ours, theirs)
    out = [f"{path}: {b}" for b in bad]
    out.append(f"{path}: {len(ours)} open row(s) of ours at {m.group(1)}, "
               + (f"{len(theirs)} of theirs at {at}" if peer else "theirs not looked at, for want of --peer")
               + f"; {len(bad)} problem(s)")
    return out, not bad


def key(rid):
    p, n = re.match(r"([A-Z]+)-?(\d+)", rid).groups()
    return (p, int(n))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="side", required=True)
    o = sub.add_parser("ours", help="our docs/OPEN-ITEMS.md between two commits")
    o.add_argument("base")
    o.add_argument("head")
    o.add_argument("--repo", default=".")
    t = sub.add_parser("theirs", help="Platterpus's TASKS.md between two commits")
    t.add_argument("peer")
    t.add_argument("base")
    t.add_argument("head")
    w = sub.add_parser("lap", help="that a lap of ours lists every open item, both sides'")
    w.add_argument("lap")
    w.add_argument("--peer", help="a clone of Platterpus")
    w.add_argument("--at", default="origin/main", help="their commit (origin/main)")
    w.add_argument("--repo", default=".")
    a = ap.parse_args()
    if a.side == "lap":
        lines, agreed = report_lap(a.repo, a.lap, a.peer, a.at)
    elif a.side == "ours":
        lines, agreed = report_ours(a.repo, a.base, a.head), True
    else:
        lines, agreed = report_theirs(a.peer, a.base, a.head)
    print("\n".join(lines))
    return 0 if agreed else 1


if __name__ == "__main__":
    sys.exit(main())
