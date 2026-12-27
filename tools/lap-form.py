#!/usr/bin/env python3
"""A lap is laid out as the shared lap format says, on either side's laps.

Our owner, 2026-12-27: *"both sides to to align on lap/round testing,
formatting, language, etc. so make sure you work through that as well before
closing the round"*. The two statement checkers already agreed on every lap; how
a lap was laid out was in no shared text, and the two sides had come to differ.
`lap-format.md` is that text, and this holds a lap to it.

    lap-form.py LAP [--format FILE]

The fields, the sections, the answers' words and the Diagnostics keys are read
from the format's own tables, never listed here, so the text and the check cannot
say different things. What it asks:

  - the header's fields in the table's order, once each, with every one the lap's
    number calls for, and the three of an override together or not at all;
  - each section that is due, in the table's order, with a statement under it, and
    the lap's own subjects between Confirmations and Corrections;
  - an answer to `On:` that opens with one of the words given;
  - every ASK of the lap named under Questions;
  - eight Diagnostics notes in order, D7 naming the commit of the other side's
    checker that read the lap;
  - no statement's head longer than the words allowed.

What it leaves to others: the statement language is tools/lap-statements.py's, what
must be listed is tools/items-delta.py's, and one name per thing is
tests/terms_both_projects_use.py's.

Exits 0 where nothing is refused, 1 where something is, and 2 where it could not
read the lap or the format.
"""

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Where the format is: the shared path, or its draft until both trees hold it.
PLACES = ("docs/lap-format.md", "docs/handshake/draft-shared-v15/lap-format.md")
SIDES = {"cyanrip-fork": "platterpus", "platterpus": "cyanrip"}
FIELD = re.compile(r"^([A-Z][A-Z-]+): ?(.*)$", re.M)
STATEMENT = re.compile(r"^S(\d+) ([A-Z]+)(?: [a-z]+)?: (.*)$", re.M)


class Unreadable(Exception):
    pass


def table(text, heading, columns):
    """The cells of each row of the first table under `heading`."""
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    rows = []
    for line in (m.group(1) if m else "").splitlines():
        if not line.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) == columns and not cells[0].startswith("---") and not line.startswith("|---"):
            rows.append(cells)
    return rows[1:]


def read_format(text):
    fields = [(c[0].strip("`"), c[1]) for c in table(text, "1. The header", 2)]
    sections = [(c[0], c[1], c[2]) for c in table(text, "2. The sections", 3)]
    keys = [k for name, _, says in sections if name == "`Diagnostics`"
            for k in re.findall(r"`(D\d [A-Za-z0-9]+)`", says)]
    parts = [k for name, _, says in sections if name == "`Round summary`"
             for k in re.findall(r"`(\d\. [^`]+)`", says)]
    on = re.search(r"^\| `On:` \| [^|]*?opening with ([^|]*?), and then", text, re.M)
    words = re.search(r"in at most (\d+) words", text)
    if len(fields) < 30 or len(sections) < 12 or len(keys) != 8 or len(parts) != 7 or not on or not words:
        raise Unreadable(f"{len(fields)} field(s), {len(sections)} section(s), {len(keys)} key(s) and "
                         f"{len(parts)} summary part(s) read from the format")
    return {"fields": fields, "sections": sections, "keys": keys, "parts": parts,
            "on": re.findall(r"`([^`]+)`", on.group(1)), "words": int(words.group(1))}


def due(when, lap, verdict):
    return when == "always" or (when == "from lap 2" and lap > 1) or \
        (when == "a lap that declares `GO`" and verdict == "GO")


def header_problems(head, lap, fmt):
    names = [m.group(1) for m in FIELD.finditer(head)]
    order = [name for name, _ in fmt["fields"]]
    out = [f"{n} is declared {names.count(n)} times" for n in order if names.count(n) > 1]
    out += [f"{n} is not declared" for n, when in fmt["fields"] if due(when, lap, "") and n not in names]
    have = [n for n in dict.fromkeys(names) if n in order]
    want = [n for n in order if n in have]
    for got, expected in zip(have, want):
        if got != expected:
            out.append(f"the header has {got} where the format has {expected}")
            break
    over = [n for n in order if n.startswith("HANDSHAKE-OVERRIDE")]
    if 0 < sum(n in names for n in over) < len(over):
        out.append(f"an override is declared without {', '.join(n for n in over if n not in names)}")
    return out


def section_problems(body, lap, verdict, fmt):
    """The named sections in order, and the subjects where they belong."""
    parts = re.split(r"^## (.*)$", body, flags=re.M)
    found = list(zip(parts[1::2], parts[2::2]))
    names = [(name.strip("`") if name.startswith("`") else None, when) for name, when, _ in fmt["sections"]]
    known = [n for n, _ in names if n]
    short = {"The run", "Fixed", "Close conditions", "Verdict"} <= {h for h, _ in found} | {"Fixed"}

    def called(heading):
        whole = [n for n in known if heading == n or heading.startswith((n + ":", n + ","))]
        return max(whole, key=len) if whole else None

    at = {}
    out = []
    for i, (heading, text) in enumerate(found):
        name = called(heading)
        if name and name in at:
            out.append(f"`## {name}` stands twice")
        elif name:
            at[name] = i
            if name != "Round summary" and not STATEMENT.search(text):
                out.append(f"`## {name}` has no statement under it")
    for name, when in names:
        if name and name not in at and due(when, lap, verdict) and not (short and name == "The run and the close"):
            out.append(f"no `## {name}`")
    have = sorted(at, key=at.get)
    want = [n for n in known if n in at]
    for got, expected in zip(have, want):
        if got != expected:
            out.append(f"`## {got}` stands where the format has `## {expected}`")
            break
    headings = [h for h, _ in found]
    if "Round summary" in at:
        i = at["Round summary"] + 1
        if headings[i:i + len(fmt["parts"])] != fmt["parts"]:
            out.append("the round summary's headings are not the seven, in order")
    if headings and called(headings[0]) != known[0]:
        out.append(f"the first section is not `## {known[0]}`")
    if headings and called(headings[-1]) != known[-1]:
        out.append(f"the last section is not `## {known[-1]}`")
    # Whatever has no name of the format's is a subject of the lap's own.
    first = at.get("Confirmations", at.get(known[0], -1))
    last = at.get("Corrections", len(found))
    for i, heading in enumerate(headings):
        own = called(heading) is None and heading not in fmt["parts"] and heading != "Where everything stands"
        if own and not first < i < last:
            out.append(f"`## {heading}` is a subject and stands outside Confirmations to Corrections")
    return out, {name: found[i][1] for name, i in at.items()}


def problems(text, fmt):
    head, mark, body = text.partition("\nLSL: ")
    if not mark:
        raise Unreadable("no `LSL:` line, so no body")
    head += "\nLSL: " + body.split("\n", 1)[0]
    field = dict(m.groups() for m in FIELD.finditer(head))
    side = SIDES.get(field.get("HANDSHAKE-FROM", ""))
    if side is None or not field.get("HANDSHAKE-LAP", "").isdigit():
        raise Unreadable("the header names neither side, or no lap")
    lap, verdict = int(field["HANDSHAKE-LAP"]), field.get("HANDSHAKE-VERDICT", "")
    out = header_problems(head, lap, fmt)
    more, found = section_problems(body, lap, verdict, fmt)
    out += more
    for part in ("Pending", "Open"):
        for n, kind, said in STATEMENT.findall(found.get(f"Where everything stands: {part}", "")):
            on = re.search(r"\bOn: (.*)", said)
            if on and not re.match(rf"(?:{'|'.join(map(re.escape, fmt['on']))})\b", on.group(1)):
                out.append(f"S{n} says `On: {on.group(1)[:30]}`, which opens with none of {', '.join(fmt['on'])}")
    asks = [n for n, kind, _ in STATEMENT.findall(body) if kind == "ASK"]
    out += [f"S{n} is an ASK and Questions does not name it" for n in asks
            if not re.search(rf"(?<!your )\bS{n}\b", found.get("Questions", ""))]
    notes = [said for _, _, said in STATEMENT.findall(found.get("Diagnostics", ""))]
    if [n.split(":")[0] for n in notes] != fmt["keys"]:
        out.append("the Diagnostics are not one statement for each of " + ", ".join(fmt["keys"]))
    elif not re.search(rf"\b{side}@[0-9a-f]{{7,40}}\b", notes[6]):
        out.append(f"D7 does not name the commit of the {side} checker that read this lap, as {side}@<commit>")
    out += [f"S{n} is {len(said.split())} words, over the {fmt['words']} allowed"
            for n, _, said in STATEMENT.findall(body) if len(said.split()) > fmt["words"]]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("lap")
    ap.add_argument("--format", default=next((str(ROOT / p) for p in PLACES if (ROOT / p).is_file()), PLACES[0]),
                    help="the lap format (the shared file, or its draft until both trees hold it)")
    a = ap.parse_args()
    try:
        fmt = read_format(pathlib.Path(a.format).read_text(encoding="utf-8"))
        bad = problems(pathlib.Path(a.lap).read_text(encoding="utf-8"), fmt)
    except (OSError, Unreadable) as e:
        print(f"lap-form: cannot check {a.lap}: {e}", file=sys.stderr)
        return 2
    for b in bad:
        print(f"{a.lap}: {b}")
    print(f"{a.lap}: {len(bad)} problem(s) of form")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
