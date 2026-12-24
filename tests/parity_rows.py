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
rows, letters, a hyphen and a number, its letters taken from that file's own
first column and from its note on ids (*"`US-n` is ours"*), never from a list
here: with the column alone, closing the last row of a kind would stop the
check reading that kind, just when a stale citation of it is likeliest.

THE TABLE IS RE-CHECKED FOR EVERY RELEASE: its *Checked for release* line
must name `meson.build`'s version, so the commit that sets a new version
fails here until someone has read the table for it and moved the line.
Our owner's word to Platterpus, 2026-12-16, *"make sure parity data on both
sides is updated as a rule on new releases"*; their R364 asks it of us from
`.39`, and their own version-bump gate holds the same line in their file.

Usage: parity_rows.py [root]   (default: the tree this file is in)
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parent.parent
ID = re.compile(r"^\| ([A-Z]{2,3}-\d+) \|")
KIND = re.compile(r"`([A-Z]{2,3})-n`")


def cells(line):
    """A Markdown table row's cells, or None for a line that is not one."""
    if not line.startswith("|") or not line.rstrip().endswith("|"):
        return None
    return [c.strip() for c in line.strip()[1:-1].split(" | ")]


def check(parity_text, items_text):
    """(problems, rows read, ids read)."""
    open_ids = {m.group(1) for m in map(ID.match, items_text.splitlines()) if m}
    prefixes = {i.split("-")[0] for i in open_ids} | set(KIND.findall(items_text))
    if not prefixes or not open_ids:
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


CHECKED = re.compile(r"^\*\*Checked for release (\S+)\.\*\*", re.M)
VERSION = re.compile(r"^\s*version:\s*'([^']+)'", re.M)


def checked_for(parity_text, meson_text):
    """Problems with the table's *Checked for release* line against the
    version meson.build sets."""
    v = VERSION.findall(meson_text)
    if len(v) != 1:
        return [f"meson.build: {len(v)} version line(s), so the release cannot be read"]
    c = CHECKED.findall(parity_text)
    if len(c) != 1:
        return [f"docs/eac-parity.md: {len(c)} 'Checked for release' line(s); "
                f"it needs one, naming {v[0]}"]
    if c[0] != v[0]:
        return [f"docs/eac-parity.md is checked for release {c[0]}, and meson.build "
                f"sets {v[0]}: re-read the table for {v[0]} and move the line"]
    return []


def main():
    parity = (ROOT / "docs/eac-parity.md").read_text(encoding="utf-8")
    items = (ROOT / "docs/OPEN-ITEMS.md").read_text(encoding="utf-8")
    meson = (ROOT / "meson.build").read_text(encoding="utf-8")
    problems, rows, ids = check(parity, items)
    problems += checked_for(parity, meson)
    # It must fire on a version the line does not name.
    v = VERSION.findall(meson)
    planted = meson.replace(f"'{v[0]}'", f"'{v[0]}9'", 1) if len(v) == 1 else meson
    if not checked_for(parity, planted):
        problems.append("the release check did not fire on a version the line does not name")
    # The check must be able to fire, on each kind of id OPEN-ITEMS names: a
    # row tracked in one that is not open. Planted, not borrowed from the
    # table: from 2026-12-24 no row of ours waits on an open item, and a check
    # needing one to prove itself would have asked for one to be kept.
    last = max((l for l in parity.splitlines() if l.startswith("| ") and
                (cells(l) or [""])[-1] not in ("", "Tracked in")), key=len, default="")
    kinds = sorted(set(KIND.findall(items)))
    if not last or not kinds:
        problems.append("nothing to plant: no parity row read, or OPEN-ITEMS "
                        "no longer says what each kind of id is")
    for kind in kinds:
        planted, _, _ = check(parity.replace(
            last, last.rstrip()[:-1] + f"; {kind}-9999 |", 1), items)
        if not any(f"{kind}-9999" in p for p in planted):
            problems.append(f"the check did not fire on a row tracked in {kind}-9999")
    if rows < 5:
        problems.append(f"docs/eac-parity.md: {rows} row(s) read; the table has more")
    for p in problems:
        print("FAIL:", p)
    if problems:
        return 1
    print(f"parity rows: {rows} row(s) read, {ids} open item(s) cited, each a row of OPEN-ITEMS; "
          f"fires on a closed item of each kind ({', '.join(kinds)}); "
          f"checked for release {CHECKED.findall(parity)[0]}, meson.build's version")
    return 0


if __name__ == "__main__":
    sys.exit(main())
