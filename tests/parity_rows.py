#!/usr/bin/env python3
"""EVERY PARITY ROW IS TRACKED WHERE IT SAYS: each open-items id in the
*Tracked in* column of docs/eac-parity.md is a row of docs/OPEN-ITEMS.md.

Found 2026-12-16, when our owner asked whether every parity item on our side
was done. Filing the run of 2026-12-14 closed HW-1, HW-5 and HW-30 in
OPEN-ITEMS and left parity rows 6, 23 and 16 naming them as where they were
tracked, and row 16 saying its measurement had run on no drive a day after it
had: the filing touched OPEN-ITEMS, KNOWN-ISSUES, STATUS and the Changelog,
and nothing read the parity table. A row that points at a closed item says
the work is tracked when nothing tracks it, so the row closing an item must
also say what became of the parity row, and this fails until it does.

Only the last column is read, since the others may tell a row's history in
words ("HW-6 ... left OPEN-ITEMS"). An id is the shape OPEN-ITEMS gives its
rows, letters, a hyphen and a number, taken from that file's own first
column, never from a list here.

Usage: parity_rows.py [root]   (default: the tree this file is in)
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parent.parent
ID = re.compile(r"^\| ([A-Z]{2,3}-\d+) \|")


def cells(line):
    """A Markdown table row's cells, or None for a line that is not one."""
    if not line.startswith("|") or not line.rstrip().endswith("|"):
        return None
    return [c.strip() for c in line.strip()[1:-1].split(" | ")]


def check(parity_text, items_text):
    """(problems, rows read, ids read)."""
    open_ids = {m.group(1) for m in map(ID.match, items_text.splitlines()) if m}
    prefixes = {i.split("-")[0] for i in open_ids}
    if not prefixes:
        return ["docs/OPEN-ITEMS.md: no row ids read, so nothing can be checked"], 0, 0
    cited = re.compile(r"\b(" + "|".join(sorted(prefixes)) + r")-\d+\b")
    problems, rows, ids = [], 0, 0
    header = None
    for n, line in enumerate(parity_text.splitlines(), 1):
        c = cells(line)
        if c is None:
            header = None
            continue
        if header is None:
            header = c
            continue
        if re.fullmatch(r"\|[-:| ]+\|", line.strip()):
            continue
        if len(c) != len(header) or header[-1] != "Tracked in":
            problems.append(f"docs/eac-parity.md:{n}: a row of a table whose last "
                            f"column is not 'Tracked in', or of another width")
            continue
        rows += 1
        for m in cited.finditer(c[-1]):
            ids += 1
            if m.group(0) not in open_ids:
                problems.append(f"docs/eac-parity.md:{n}: row {c[0]} is tracked in "
                                f"{m.group(0)}, which is not a row of docs/OPEN-ITEMS.md")
    return problems, rows, ids


def main():
    parity = (ROOT / "docs/eac-parity.md").read_text(encoding="utf-8")
    items = (ROOT / "docs/OPEN-ITEMS.md").read_text(encoding="utf-8")
    problems, rows, ids = check(parity, items)
    # The check must be able to fire: the same table against OPEN-ITEMS with
    # one cited row removed fails on exactly that row.
    some = re.search(r"\b([A-Z]{2,3}-\d+)\b", "\n".join(
        (cells(l) or [""])[-1] for l in parity.splitlines() if cells(l)))
    if not some:
        problems.append("docs/eac-parity.md: no row cites an open item, so the check never fired")
    else:
        drop = "\n".join(l for l in items.splitlines() if not l.startswith(f"| {some.group(1)} |"))
        planted, _, _ = check(parity, drop)
        if not any(some.group(1) in p for p in planted):
            problems.append(f"the check did not fire with {some.group(1)} removed from OPEN-ITEMS")
    if rows < 5:
        problems.append(f"docs/eac-parity.md: {rows} row(s) read; the table has more")
    for p in problems:
        print("FAIL:", p)
    if problems:
        return 1
    print(f"parity rows: {rows} row(s) read, {ids} open item(s) cited, each a row of OPEN-ITEMS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
