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

A row is found by its first column alone, `| US-74 |` or `| R359 |`; the ids
are each file's own, never a list here. Both commits are read with `git show`,
so nothing is checked out and a shallow clone works if it holds both.
"""

import argparse
import collections
import re
import subprocess
import sys

OURS = re.compile(r"^\| ([A-Z]{2,3}-\d+) \| (.*?) \|")
THEIRS = re.compile(r"^\| (R\d+) \| (.*?) \|")
MARK = re.compile(r"^\[(x|~| )\]\s*")
STATE = {"x": "done", "~": "in part", " ": "open"}


def show(repo, commit, path):
    r = subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"],
                       capture_output=True, text=True, encoding="utf-8",
                       timeout=60)
    if r.returncode != 0:
        sys.exit(f"items-delta: cannot read {path} at {commit} in {repo}: "
                 f"{r.stderr.strip()}")
    return r.stdout


def title(cell):
    """A row's name, for a reader: its first bold phrase that carries no date,
    since a dated one (`**Done 2026-12-14:**`) is a status note, not a name;
    else its first bold phrase; else the cell. Cut short."""
    bold = re.findall(r"\*\*(.+?)\*\*", cell)
    named = [s for s in bold if not re.search(r"\d{4}-\d{2}-\d{2}", s)]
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


def theirs_rows(text):
    """id -> (state, title), the first row of each id winning: their table
    keeps one row per id, and a later repeat is an older copy."""
    rows = {}
    for line in text.splitlines():
        m = THEIRS.match(line)
        if not m or m.group(1) in rows:
            continue
        cell = m.group(2).strip()
        mk = MARK.match(cell)
        state = STATE[mk.group(1)] if mk else "no marker, status in its text"
        rows[m.group(1)] = (state, title(cell[mk.end():] if mk else cell))
    return rows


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
    b = theirs_rows(show(repo, head, "TASKS.md"))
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
    out.append(f"  rows now: {len(b)} -- " + ", ".join(f"{n} {s}" for s, n in sorted(by.items())))
    out.append(f"  {len(set(b) - set(a))} new, {len(changed)} changed, {len(set(a) - set(b))} gone")
    return out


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
    a = ap.parse_args()
    lines = (report_ours(a.repo, a.base, a.head) if a.side == "ours"
             else report_theirs(a.peer, a.base, a.head))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
