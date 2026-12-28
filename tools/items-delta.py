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
    items-delta.py new BASE --from URL      `lap` on each lap of ours that BASE
                                            lacks, against URL as it stands;
                                            CI runs it on every pull request

`lap` is our owner's rule of 2026-12-26: *"every lap should check for open
items, where they are, who is responcible, and how we close them, and get an
agreement from the other side, every time, for all open items."* And of
2026-12-27, asked whether that held parity, finished work and the documents too:
*"well enforce all on our end (and add anything we can that is not enforced yet)
we can, and make sure laps ask they be enforced on the other end as well."*

So a lap of ours says where everything stands, in seven parts, each headed
`## Where everything stands: <part>` as Platterpus heads its own: Landmarks,
Closed, New, Pending, Open, Documents and Enforced. The checks have the names the
shared lap format gives them (lap-format.md, *What refuses a lap, by name*), which
both sides' laps use. It is refused where it leaves out:

  - a row open on our list at its HANDSHAKE-FROM-COMMIT, or on Platterpus's at
    origin/main (or --at): a statement under Pending or Open that names it and
    answers Where, On, Closes when and Agreed;
  - a row that closed on either list since our last lap, named under Closed, one of
    ours with `Documents:` and a file that did change for it, or none and why; and
    one of ours the Changelog does not name;
  - a row of ours opened since then, named under New; and, in each statement under
    New, Pending or Open, a row, since what is found becomes one first;
  - a regard of Platterpus's parity table (`docs/eac-parity.md`, Part F3) whose
    grade is behind, or holds on one drive or disc only, or is not shown yet;
  - a FINDING or an ASK of the lap itself, which is work for someone, and an ASK
    of their newest lap that this one does not answer;
  - a living document of ours changed since our last lap, named under Documents,
    with what is still to do on each side;
  - the ASK that they agree to every item, the ASK that their documents and list be
    brought up to date, and under Enforced the name of every check, each row of ours
    their last lap left out, and the ASK that their tool refuse the same.

What needs a clone of theirs is looked at with --peer, and the report says so
where it was not. What no check here can see is a gap nobody has written down.
Laps before round 48 lap 5 are held to the rule as it stood: one section headed
*Open items*, each row of ours there with On and Closes, and each of theirs named.

A row is found by its first column alone, `| US-74 |` or `| R359 |`; the ids
are each file's own, never a list here. Both commits are read with `git show`,
so nothing is checked out and a shallow clone works if it holds both.
"""

import argparse
import collections
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import evidence  # noqa: E402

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


def named(rid, s):
    return re.search(rf"(?<![\w:-]){re.escape(rid)}(?![\w-]|\.L\d)", s)


def statements_of(body):
    return [s for s in re.split(r"(?m)^(?=S\d+ )", body) if re.match(r"S\d+ ", s)]


def lap_problems(text, ours, theirs):
    """What a lap's *Open items* section leaves out: `ours` and `theirs` are
    the ids it must hold, `theirs` None where no clone of theirs was given.
    The rule before STANDING_FROM."""
    m = re.search(r"^## Open items\b[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return ["it has no section headed `## Open items`"]
    statements = re.split(r"(?m)^(?=S\d+ )", m.group(1))
    out = []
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


# The first lap of ours held to the five parts. Sent laps are never edited.
STANDING_FROM = (48, 5)
PARTS = ("Landmarks", "Closed", "New", "Pending", "Open", "Documents", "Enforced")
# Where the shared lap format is, for the names of the checks: the shared path, or
# its draft until both trees hold it.
FORMATS = ("docs/lap-format.md", "docs/handshake/draft-shared-v15/lap-format.md")
# `platterpus:R48.L4.S28` is a statement of round 48, and no row R48.
AN_ID = re.compile(r"(?<![\w:-])(?:R\d+|(?:US|PP|OW|HW|UP)-\d+)(?![\w-]|\.L\d)")
# Platterpus's words for the four, as its scripts/lap_standing.py asks them of
# its own laps, so that one shape is read on both sides.
ANSWERS = (("Where", r"\bWhere: \S"), ("On", r"\bOn: \S"), ("Closes when", r"\bCloses when: \S"),
           ("Agreed", r"\bAgreed: (?:yes|no|asked here)\b"))
OUR_LAP = re.compile(r"^docs/handshake/round-(\d+)-lap-(\d+)\.md$")
THEIR_LAP = re.compile(r"^docs/handshake/inbound/round-(\d+)-lap-(\d+)\.md$")
# What a reader is told about now, records left out: laps, filed runs, history,
# the upstream reports and the Changelog. The list of open items is left out too,
# since the lap gives it whole.
LIVING = re.compile(r"^(?:README|SECURITY|CLAUDE|PROVIDER-CONTRACT)\.md$|^docs/(?!OPEN-ITEMS)[^/]+\.md$"
                    r"|^docs/handshake/(?:README|STATUS|PROTOCOL)\.md$|^\.claude/skills/.*\.md$")
# A grade that is not settled: behind, or true of one drive, rig or disc, or
# waiting to be shown. *Equal on this drive* is why the last is here: it was the
# whole grade of read speed while its slower passes ran on no drive at all.
UNSETTLED = re.compile(r"\bbehind\b|\bno data\b|\buntested\b|\bnot proven\b|\bonce\b"
                       r"|\bon this (?:drive|rig|disc)\b", re.I)


def unsettled_regards(parity):
    """The numbers of the regards in their Part F3 whose grade is not settled,
    what a grade *was* left out; None where no such table is read."""
    m = re.search(r"^### F3\..*?(?=^### |\Z)", parity, re.M | re.S)
    rows = [[c.strip() for c in line.strip().strip("|").split(" | ")]
            for line in (m.group(0) if m else "").splitlines() if re.match(r"\| \d+ \| ", line)]
    if len(rows) < 20 or any(len(c) != 7 for c in rows):
        return None
    return [int(c[0]) for c in rows if UNSETTLED.search(re.sub(r"\(was [^()]*(?:\([^()]*\)[^()]*)*\)", "", c[4]))]


def check_names():
    """The checks a lap must name under Enforced, read from the shared format."""
    root = pathlib.Path(__file__).resolve().parent.parent
    text = next((root / p).read_text(encoding="utf-8") for p in FORMATS if (root / p).is_file())
    m = re.search(r"^\| Check \|[^\n]*\n\|---.*?(?=^\s*$)", text, re.M | re.S)
    names = re.findall(r"^\| `([a-z-]+)` \|", m.group(0) if m else "", re.M)
    if len(names) < 11:
        sys.exit(f"items-delta: {len(names)} check name(s) read from the lap format")
    return names


def closed_problems(statements, need):
    """Each item of ours closed says which documents changed for it, and they did.
    The list itself is no answer, since closing the row changed it."""
    out = []
    for s in statements:
        ids = [rid for rid in sorted(need["closed"], key=key) if named(rid, s)]
        said = re.search(r"\bDocuments: (.*)", s, re.S)
        paths = [p for p in re.findall(r"`([\w./-]+(?:/|\.\w+))`", said.group(1)) if p != "docs/OPEN-ITEMS.md"] if said else []
        if ids and not paths and not (said and re.match(r"none\b", said.group(1))):
            out.append(f"{ids[0]} is closed with no `Documents:` naming a file changed for it, or none and why")
        out += [f"{p} is named as changed and has not changed since our last lap" for p in (paths if ids else ())
                if not any(c == p or (p.endswith("/") and c.startswith(p)) for c in need["changed"])]
    return out


def rowless(found, need):
    """What is found becomes a row before a lap speaks of it."""
    out = []
    for name in ("New", "Pending", "Open"):
        for s in statements_of(found[name]):
            if re.match(r"S\d+ ASK\b", s):
                continue
            ids, number = set(AN_ID.findall(s)), s.split()[0]
            if not ids and not re.search(r"\bnone\b", s, re.I):
                out.append(f"{number} under {name} names no item of either list")
            out += [f"{number} names {rid}, which is a row of neither list" for rid in sorted(ids, key=key)
                    if need["rows"] is not None and rid not in need["rows"]]
    return out


def standing_problems(text, need):
    """What a lap leaves out of its parts. `need` holds what must be there: `ours`,
    `new`, `closed`, `changed`, `unlogged`, `documents`, `asked` and `untold`, and
    from their clone `theirs`, `their_closed`, `rows` and `regards`, each None where
    it was not read."""
    found = {name: m.group(1) if (m := re.search(
        rf"^## Where everything stands: {name}\b[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)) else ""
        for name in PARTS}
    out = [f"no `## Where everything stands: {name}` with a statement under it"
           for name in PARTS if not statements_of(found[name])]
    items = statements_of(found["Pending"]) + statements_of(found["Open"])
    told = "\n".join(items)
    for whose, ids in (("ours", need["ours"]), ("theirs", need["theirs"] or ())):
        for rid in sorted(ids, key=key):
            rows = [s for s in items if named(rid, s)]
            left = [[word for word, asks in ANSWERS if not re.search(asks, s)] for s in rows]
            if not rows:
                out.append(f"{rid} is open on {whose} and not under Pending or Open")
            elif [] not in left:
                out.append(f"{rid}'s statement does not answer {', '.join(min(left, key=len))}")
    out += [f"{rid} closed since our last lap and is not under Closed"
            for rid in sorted({*need["closed"], *(need["their_closed"] or ())}, key=key)
            if not named(rid, found["Closed"])]
    out += closed_problems(statements_of(found["Closed"]), need)
    out += [f"{rid} opened since our last lap and is not under New"
            for rid in sorted(need["new"], key=key) if not named(rid, found["New"])]
    out += rowless(found, need)
    out += [f"{rid} closed since our last lap and Changelog.md does not name it"
            for rid in sorted(need["unlogged"], key=key)]
    rows = {int(n) for m in re.finditer(r"\brows? (\d+(?:(?:,? and |, )\d+)*)", told)
            for n in re.findall(r"\d+", m.group(1))}
    out += [f"parity regard {n} (Part F3 row {n}) is not settled and no `row {n}` is under Pending or Open"
            for n in need["regards"] or () if n not in rows]
    here = {int(n) for n in re.findall(r"(?<!your )\bS(\d+)\b", told)}
    for m in re.finditer(r"(?<!your )\bS(\d+) to S(\d+)\b", told):
        here |= set(range(int(m.group(1)), int(m.group(2)) + 1))
    own = {re.match(r"S\d+", s).group(0) for name in PARTS for s in statements_of(found[name])}
    out += [f"S{n} is {'an' if kind == 'ASK' else 'a'} {kind} and no statement under Pending or Open says whose it is"
            for n, kind in re.findall(r"^S(\d+) (FINDING|ASK)\b", text, re.M)
            if f"S{n}" not in own and int(n) not in here]
    out += [f"their {ref} is an ASK and nothing here answers it"
            for ref in need["asked"] if not re.search(rf"{re.escape(ref)}\b", text)]
    out += [f"{path} changed since our last lap and is not under Documents"
            for path in need["documents"]
            if not re.search(rf"(?<![\w/-]){re.escape(path)}|(?<![\w/-]){re.escape(path.rsplit('/', 1)[-1])}"
                             if path.count("README") == 0 else rf"(?<![\w/-]){re.escape(path)}", found["Documents"])]
    for whose in ("Ours", "Yours"):
        if not re.search(rf"\b{whose}\b", found["Documents"]):
            out.append(f"Documents does not say `{whose}`: what is up to date there and what is still to do")
    asks = {name: [s for s in statements_of(found[name]) if re.match(r"S\d+ ASK\b", s)] for name in PARTS}
    if not any(re.search(r"\bagree", s) for s in asks["Open"]):
        out.append("no ASK under Open asks the other side to agree")
    if not any("up to date" in s for s in asks["Documents"]):
        out.append("no ASK under Documents asks that their documents and list be brought `up to date`")
    if not any(re.search(r"\brefuse\b", s) for s in asks["Enforced"]):
        out.append("no ASK under Enforced asks whether their own tool will `refuse` a lap of theirs for each")
    out += [f"the check `{name}` is not named under Enforced" for name in check_names()
            if f"`{name}`" not in found["Enforced"]]
    out += [f"{rid} was left out of their last lap and Enforced does not tell them"
            for rid in sorted(need["untold"], key=key) if not named(rid, found["Enforced"])]
    return out


def listing(repo, commit, folder):
    r = subprocess.run(["git", "-C", repo, "ls-tree", "--name-only", commit, folder + "/"],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode != 0:
        sys.exit(f"items-delta: cannot list {folder} at {commit}: {r.stderr.strip()}")
    return r.stdout.splitlines()


def newest_before(names, pattern, place):
    """(place, path) of the newest lap file before `place`, or None."""
    laps = [((int(m[1]), int(m[2])), m[0]) for m in map(pattern.match, names) if m]
    return max((lap for lap in laps if lap[0] < place), default=None)


def field(text, name):
    m = re.search(rf"^HANDSHAKE-{name}: (.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def what_a_lap_needs(repo, text, place, peer, at):
    """See standing_problems(). What our last lap read is read from that lap:
    its HANDSHAKE-FROM-COMMIT, and the commit of their main it names."""
    head = field(text, "FROM-COMMIT")
    last = newest_before(listing(repo, head, "docs/handshake"), OUR_LAP, place)
    if last is None:
        sys.exit(f"items-delta: no lap of ours before round {place[0]} lap {place[1]} at {head}")
    before = show(repo, head, last[1])
    base = field(before, "FROM-COMMIT")
    was, now = (ours_rows(show(repo, c, "docs/OPEN-ITEMS.md")) for c in (base, head))
    if not now:
        sys.exit("items-delta: no row read from docs/OPEN-ITEMS.md at " + head)
    closed = set(was) - set(now)
    r = subprocess.run(["git", "-C", repo, "diff", "--name-only", base, head],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode != 0:
        sys.exit(f"items-delta: cannot compare {base} with {head}: {r.stderr.strip()}")
    log = show(repo, head, "Changelog.md")
    new = set(log.splitlines()) - set(show(repo, base, "Changelog.md").splitlines())
    asked, untold, theirs_newest = [], set(), newest_before(listing(repo, head, "docs/handshake/inbound"), THEIR_LAP, place)
    if theirs_newest:
        (rnd, lap), path = theirs_newest
        said = show(repo, head, path)
        asked = [f"platterpus:R{rnd}.L{lap}.S{n}" for n in re.findall(r"^S(\d+) ASK\b", said, re.M)]
        # Only what was open when our last lap went, and is still: they could know
        # of no later one, and need not list one closed since.
        untold = {rid for rid in set(was) & set(now) if (rnd, lap) > last[0] and not named(rid, said)}
    changed = r.stdout.splitlines()
    need = {"ours": set(now), "closed": closed, "new": set(now) - set(was), "asked": asked,
            "changed": changed, "untold": untold, "rows": None,
            "unlogged": {rid for rid in closed if not any(named(rid, line) for line in new)},
            "documents": [p for p in changed if LIVING.match(p)],
            "theirs": None, "their_closed": None, "regards": None}
    if peer:
        read = re.search(r"`main` at `([0-9a-f]{7,40})`", field(before, "INBOUND-OBSERVED"))
        if not read:
            sys.exit(f"items-delta: {last[1]} does not say which commit of their `main` it read")
        mine = set(was) | set(now)
        was, now = (theirs_rows(show(peer, c, "TASKS.md")) for c in (read.group(1), at))
        if not now:
            sys.exit(f"items-delta: no row read from TASKS.md at {at}")
        need["rows"] = mine | set(now)
        not_done = {rid for rid, (state, _) in was.items() if state != "done"}
        need["theirs"] = {rid for rid, (state, _) in now.items() if state != "done"}
        need["their_closed"] = {rid for rid in (not_done | (set(now) - set(was))) if rid not in need["theirs"]}
        need["regards"] = unsettled_regards(show(peer, at, "docs/eac-parity.md"))
        if need["regards"] is None:
            sys.exit(f"items-delta: no Part F3 table read from docs/eac-parity.md at {at}")
    return need


def report_lap(repo, path, peer, at):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"^HANDSHAKE-FROM-COMMIT: (\w{7,40})$", text, re.M)
    if not m:
        sys.exit(f"items-delta: {path} names no HANDSHAKE-FROM-COMMIT")
    numbers = field(text, "ROUND"), field(text, "LAP")
    place = tuple(map(int, numbers)) if all(map(str.isdigit, numbers)) else None
    if place and place >= STANDING_FROM:
        need = what_a_lap_needs(repo, text, place, peer, at)
        bad = standing_problems(text, need)
        ours, theirs = need["ours"], need["theirs"]
        also = (f"; since our last lap {len(need['new'])} of ours opened, and closed {len(need['closed'])} of ours"
                + (f", {len(need['their_closed'])} of theirs; {len(need['regards'])} parity regard(s) not settled"
                   if peer else "")
                + f"; {len(need['documents'])} living document(s) of ours changed")
    else:
        ours, theirs, also = ours_rows(show(repo, m.group(1), "docs/OPEN-ITEMS.md")), None, ""
        if peer:
            rows = theirs_rows(show(peer, at, "TASKS.md"))
            if not rows:
                sys.exit(f"items-delta: no row read from TASKS.md at {at}")
            theirs = {r for r, (state, _) in rows.items() if state != "done"}
        bad = lap_problems(text, ours, theirs)
    out = [f"{path}: {b}" for b in bad]
    out.append(f"{path}: {len(ours)} open row(s) of ours at {m.group(1)}, "
               + (f"{len(theirs)} of theirs at {at}" if peer else "theirs not looked at, for want of --peer")
               + also + f"; {len(bad)} problem(s)")
    return out, not bad


def key(rid):
    p, n = re.match(r"([A-Z]+)-?(\d+)", rid).groups()
    return (p, int(n))


def report_new(repo, base, url):
    """Each lap of ours HEAD has and BASE lacks, or holds otherwise. Their
    repository is cloned only where there is one, so a pull request with no lap
    needs no network."""
    r = subprocess.run(["git", "-C", repo, "diff", "--name-only", "--diff-filter=AM", f"{base}...HEAD",
                        "--", "docs/handshake"], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode != 0:
        sys.exit(f"items-delta: cannot compare HEAD with {base}: {r.stderr.strip()}")
    laps = [p for p in r.stdout.splitlines() if OUR_LAP.match(p)]
    if not laps:
        return [f"no lap of ours is new since {base}"], True
    evidence.no_background_git()
    with tempfile.TemporaryDirectory(prefix="items-delta-") as d:
        for wait in (5, 15, 45, None):
            peer = f"{d}/{wait}"
            # Every commit and no file: what is read of them is fetched as it is asked for.
            r = subprocess.run(["git", "clone", "-q", "--filter=tree:0", "--no-checkout", "--single-branch", url, peer],
                               capture_output=True, text=True, encoding="utf-8", timeout=300)
            if r.returncode == 0:
                break
            if wait is None:
                sys.exit(f"items-delta: cannot clone {url}, so {', '.join(laps)} cannot be checked: {r.stderr.strip()}")
            time.sleep(wait)
        done = [report_lap(repo, f"{repo}/{lap}", peer, "origin/HEAD") for lap in laps]
    return [line for lines, _ in done for line in lines], all(ok for _, ok in done)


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
    n = sub.add_parser("new", help="`lap` on each lap of ours that BASE lacks, against their repository now")
    n.add_argument("base")
    n.add_argument("--from", dest="url", default="https://github.com/rmccann-hub/Platterpus")
    n.add_argument("--repo", default=".")
    a = ap.parse_args()
    if a.side == "new":
        lines, agreed = report_new(a.repo, a.base, a.url)
    elif a.side == "lap":
        lines, agreed = report_lap(a.repo, a.lap, a.peer, a.at)
    elif a.side == "ours":
        lines, agreed = report_ours(a.repo, a.base, a.head), True
    else:
        lines, agreed = report_theirs(a.peer, a.base, a.head)
    print("\n".join(lines))
    return 0 if agreed else 1


if __name__ == "__main__":
    sys.exit(main())
