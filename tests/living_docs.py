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

"""Living documents that quote a release, a run or a schema, held to the file
that decides it.

The owner, 2026-12-23: "make sure we are lookgin to keep documenation up to
date". That day's reading found five living documents each true of an earlier
release: the owner guide quoted Platterpus 0.7.139 for a run its 0.7.141 does,
the checkpoint record passed over a stable release, and SETTLED.md gave the
current record schema as 16 when it was 18. No check looked, because each
sentence was right when it was written. So:

  * docs/OWNER-GUIDE.md reads its Platterpus facts from the release
    STATUS.md's STATUS-RUN-NEXT names, the one the owner runs next, or their
    newest while the one that runs next is not out, and gives that release's
    length for the Full acceptance run;
  * every stable release from .37, the first with a passing Full acceptance
    run of its own, is in docs/CHECKPOINTS.md: in the record, or in the list
    of those that do not qualify, with why;
  * the schema docs/SETTLED.md calls current is the one src/diagnostics.c
    writes;
  * STATUS.md's *Now* opens a bullet on no round older than the one before the
    current, and has at most eight rows of runs: it says what is true now, and
    by 2026-12-27 it held every round back to 42, in 67 kB;
  * no living document says that something waits, or is open or not built, and
    names an item docs/OPEN-ITEMS.md no longer holds: the first run of this
    found KNOWN-ISSUES.md calling US-82 open the day `.41` closed it. A row of
    the round table says how things stood then, so it is left out.

Usage: living_docs.py [root]   (default: the tree this file is in)
"""

import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parent.parent
FIRST_JUDGED = 37

failures = 0


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def check(ok, passed, failed):
    global failures
    if ok:
        print(f"ok   {passed}")
    else:
        failures += 1
        print(f"FAIL: {failed}")


def one(pattern, text, what):
    """The one match of PATTERN, or None and a failure: a document reworded so
    that nothing matches must fail here, never pass as nothing to compare."""
    got = re.findall(pattern, text, re.M | re.S)
    if len(got) == 1:
        return got[0]
    check(False, "", f"{what}: {len(got)} matches, want 1")
    return None


guide = read("docs/OWNER-GUIDE.md")
run_next = one(r"^STATUS-RUN-NEXT: \+platterpus\.\d+ with (?:your-release-that-reads-it; "
               r"waiting on it, your newest being )?(0\.\d+\.\d+)[;,]",
               read("docs/handshake/STATUS.md"),
               "STATUS.md's STATUS-RUN-NEXT, a build with a Platterpus release")
source = one(r"What this guide says about Platterpus is read from their "
             r"release (0\.\d+\.\d+),", guide, "the owner guide's *Sources*")
length = one(r"(0\.\d+\.\d+)'s in-app help puts it at", guide,
             "the owner guide's length for the Full acceptance run")
if run_next and source and length:
    check(source == length == run_next,
          f"the owner guide reads Platterpus {run_next}, the release the owner "
          "runs next",
          f"STATUS-RUN-NEXT names Platterpus {run_next}; the owner guide's "
          f"*Sources* reads {source}, and its run length is {length}'s. Read "
          f"each cited file again at {run_next}'s tag, then change both")

stable = sorted({int(n) for n in re.findall(
    r"^\d+\tstable\t\S+\+platterpus\.(\d+)\t",
    read("docs/release-ledger.tsv"), re.M)})
judged = [n for n in stable if n >= FIRST_JUDGED]
if not judged:
    check(False, "", f"no stable release from .{FIRST_JUDGED} read in the "
          "ledger, which holds .37's row")
checkpoints = read("docs/CHECKPOINTS.md")
for n in judged:
    check(re.search(rf"^- \*\*`\.{n}` with 0\.\d+\.\d+\.\*\*", checkpoints, re.M)
          or re.search(rf"^\|[^\n]*\+platterpus\.{n}\b", checkpoints, re.M),
          f"docs/CHECKPOINTS.md judges .{n}",
          f".{n} is a stable release, and docs/CHECKPOINTS.md neither records "
          "it nor says why it does not qualify")

written = one(r'\\"schema\\": \\"cyanrip-diagnostics/(\d+)\\"',
              read("src/diagnostics.c"), "src/diagnostics.c's schema")
current = one(r"`cyanrip-diagnostics/\d+` \(`/(\d+)` now\)",
              read("docs/SETTLED.md"), "SETTLED.md's current schema")
if written and current:
    check(written == current,
          f"SETTLED.md's current record schema is /{written}",
          f"src/diagnostics.c writes cyanrip-diagnostics/{written} and "
          f"SETTLED.md says /{current} now")

status = read("docs/handshake/STATUS.md")
now = one(r"^## Now — [^\n]*\n(.*?)(?=^## |\Z)", status, "STATUS.md's *Now*")
current_round = one(r"^STATUS-ROUND: (\d+),", status, "STATUS.md's STATUS-ROUND")
if now and current_round:
    told = [int(n) for n in re.findall(r"^- \*\*Round (\d+)\b", now, re.M)]
    old = [n for n in told if n < int(current_round) - 1]
    check(int(current_round) in told and not old,
          f"STATUS.md's *Now* tells of round {current_round} and none before "
          f"{int(current_round) - 1}",
          f"STATUS.md's *Now* has a bullet for rounds {told}: it wants round "
          f"{current_round} and none before {int(current_round) - 1}. A closed "
          "round is a row of the handshake README's table, and leaves this file")
    runs = one(r"^### Runs\n(.*?)(?=^### )", now, "STATUS.md's *Runs*")
    rows = re.findall(r"^\| (?!\|)(?!-)[^|]+\|", runs or "", re.M)
    check(0 < len(rows) <= 8, f"STATUS.md's *Runs* has {len(rows)} rows",
          f"STATUS.md's *Runs* has {len(rows)} rows, and wants one to eight: "
          "an earlier run is its own folder's README under docs/")

# A draft of the shared texts gives each file's hash, which the other side lands
# by. Platterpus's round 48 lap 8 S14 found one a paragraph old.
for changes in sorted(ROOT.glob("docs/handshake/draft-shared-*/CHANGES.md")):
    rows = re.findall(r"^\| `([\w.-]+)` \| `([0-9a-f]{64})` \| ([\d,]+) \|$",
                      changes.read_text(encoding="utf-8"), re.M)
    others = {p.name: p.read_bytes() for p in changes.parent.glob("*") if p != changes}
    want = {n: (hashlib.sha256(b).hexdigest(), b.count(b"\n")) for n, b in others.items()}
    have = {n: (h, int(k.replace(",", ""))) for n, h, k in rows}
    check(have == want, f"{changes.parent.name}: CHANGES.md gives its {len(have)} files' hashes",
          f"{changes.parent.name}: CHANGES.md's hashes and lines are not its files': "
          f"{sorted(n for n in want.keys() | have.keys() if want.get(n) != have.get(n))}")

WAITING = re.compile(r"\b(?:is|are|stays?|remains?|still) open\b|\bwait(?:s|ing) (?:for|on)\b"
                     r"|\bcloses (?:when|on|once)\b|\bnot yet\b|\bnot (?:published|released|built)\b", re.I)
open_items = set(re.findall(r"^\| ([A-Z]{2,3}-\d+) \|", read("docs/OPEN-ITEMS.md"), re.M))
kinds = "|".join(sorted(set(re.findall(r"`([A-Z]{2,3})-n`", read("docs/OPEN-ITEMS.md")))))


def stale(text):
    """Sentences that say something waits and name an item no longer open. A
    table's cells are read apart, and a row of the round table not at all."""
    prose = " ".join(line for line in text.splitlines() if not re.match(r"\| \d+ \| \*\*", line))
    return [(sorted(gone), s) for s in re.split(r"(?<=[.;|])\s+", prose) if WAITING.search(s)
            and (gone := set(re.findall(rf"\b(?:{kinds})-\d+\b", s)) - open_items)]


living = [p.relative_to(ROOT).as_posix() for folder, names in (
    (".", "README.md SECURITY.md CLAUDE.md"), ("docs", "*.md"), ("docs/handshake", "README.md STATUS.md"),
    (".claude/skills", "**/*.md")) for name in names.split() for p in sorted((ROOT / folder).glob(name))]
living.remove("docs/OPEN-ITEMS.md")
check(len(living) > 15 and bool(kinds) and stale(f"{kinds.split('|')[0]}-9999 is still open.") != [],
      f"{len(living)} living documents are read for items called open, and the check fires",
      f"nothing to check: {len(living)} living documents, item kinds {kinds!r}")
for path in living:
    for gone, sentence in stale(read(path)):
        check(False, "", f"{path} says {', '.join(gone)} waits, and it is not in docs/OPEN-ITEMS.md: {sentence[:160]}")

if failures:
    print(f"{failures} failure(s)")
    sys.exit(1)
print("all checks passed")
