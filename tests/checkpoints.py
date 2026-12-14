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

"""docs/CHECKPOINTS.md's record, checked against what each row claims.

A checkpoint is a `checkpoint/vX.Y.Z` branch the ruleset *Checkpoint branches*
refuses to move or delete (the owner, 2026-12-12; Platterpus's R349). Its row
is the claim that the pair was proven good, so each row is held to the files
that can contradict it:

  * the fork release is a `stable` row of docs/release-ledger.tsv with that
    release_seq, version and commit;
  * the fork commit is a full SHA this checkout's history holds;
  * the evidence run's README is in docs/evidence-manifest.tsv at that
    evidence commit;
  * the recorded verdict has no `fail`, `error` or `blocked` step;
  * the round is CLOSED `GO`/`GO` in docs/handshake/README.md's table;
  * no two rows name one Platterpus version.

The record starts empty, so the same checks run first on rows built here, one
good and several broken: a check that passes an empty table and cannot fail
is worse than none. Neither the ruleset nor the branches are read: both are on
the network, which says nothing about this tree, and the doc says to read the
ruleset with `gh api` before each checkpoint.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "CHECKPOINTS.md"
LEDGER = ROOT / "docs" / "release-ledger.tsv"
MANIFEST = ROOT / "docs" / "evidence-manifest.tsv"
ROUNDS = ROOT / "docs" / "handshake" / "README.md"

HEADER = ("| Platterpus | Fork release | release_seq | Fork commit | Evidence run "
          "| Evidence commit | Verdict | Round | Made | Owner's word |")

fails = 0


def fail(msg):
    global fails
    print(f"FAIL: {msg}")
    fails += 1


def ledger_rows():
    rows = {}
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) >= 5 and f[0].isdigit():
            rows[int(f[0])] = {"channel": f[1], "version": f[2],
                               "commit": f[3], "round": f[4]}
    return rows


def manifest_commits():
    """path -> evidence commit, for every README row."""
    out = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        f = line.split("\t")
        if len(f) >= 4 and f[0].endswith("/README.md"):
            out[f[0]] = f[3]
    return out


def closed_rounds():
    """Rounds the round table says closed GO/GO."""
    text = ROUNDS.read_text(encoding="utf-8")
    return {int(m.group(1)) for m in
            re.finditer(r"^\| (\d+) \| \*\*CLOSED `GO`/`GO`\*\*", text, re.M)}


def has_commit(sha):
    r = subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"],
                       cwd=ROOT, capture_output=True)
    return r.returncode == 0


def row_problems(cells, ledger, manifest, rounds):
    """Every way one record row contradicts the files. Empty when it holds."""
    out = []
    if len(cells) != 10:
        return [f"{len(cells)} cells, not 10"]
    pver, frel, seq, commit, run, ecommit, verdict, rnd, made, word = cells
    if not re.fullmatch(r"v\d+\.\d+\.\d+", pver):
        out.append(f"Platterpus version {pver!r} is not vX.Y.Z")
    commit = commit.strip("`")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        out.append(f"fork commit {commit!r} is not a full SHA")
    elif not has_commit(commit):
        out.append(f"fork commit {commit[:12]} is not in this checkout's history")
    if not seq.isdigit() or int(seq) not in ledger:
        out.append(f"release_seq {seq!r} is not a ledger row")
    else:
        lr = ledger[int(seq)]
        if lr["channel"] != "stable":
            out.append(f"ledger row {seq} is {lr['channel']}, not stable")
        if lr["version"] != frel.strip("`"):
            out.append(f"ledger row {seq} is {lr['version']}, the row says {frel}")
        if not commit.startswith(lr["commit"]):
            out.append(f"ledger row {seq} names {lr['commit']}, the row {commit[:12]}")
    readme = f"docs/{run.strip('`').rstrip('/')}/README.md"
    ecommit = ecommit.strip("`")
    if readme not in manifest:
        out.append(f"{readme} has no evidence-manifest row")
    elif manifest[readme] != ecommit:
        out.append(f"{readme} is at evidence {manifest[readme][:12]}, the row "
                   f"says {ecommit[:12]}")
    counts = dict((k, int(v)) for k, v in
                  re.findall(r"\b(pass|fail|error|blocked) (\d+)", verdict))
    if "pass" not in counts:
        out.append(f"verdict {verdict!r} gives no pass count")
    for k in ("fail", "error", "blocked"):
        if counts.get(k, None) != 0:
            out.append(f"verdict {verdict!r} does not give {k} 0")
    if not rnd.isdigit() or int(rnd) not in rounds:
        out.append(f"round {rnd!r} is not CLOSED GO/GO in the round table")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", made):
        out.append(f"made {made!r} is not a date")
    if not re.fullmatch(r"\*\".+\"\*", word):
        out.append(f"owner's word {word!r} is not quoted as *\"...\"*")
    return out


def table_rows(text):
    lines = text.splitlines()
    try:
        i = lines.index(HEADER)
    except ValueError:
        return None
    rows = []
    for line in lines[i + 2:]:
        if not line.startswith("|"):
            break
        rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows


def main():
    for p in (DOC, LEDGER, MANIFEST, ROUNDS):
        if not p.exists():
            fail(f"{p.relative_to(ROOT)} is missing")
    if fails:
        return 1
    ledger, manifest, rounds = ledger_rows(), manifest_commits(), closed_rounds()
    if not ledger or not manifest or not rounds:
        fail("the ledger, the manifest or the round table parsed to nothing, "
             "so every row check below would pass vacuously")
        return 1

    # Self-test on a row built from real records: round 44's pair, `.37`
    # with 0.7.133, whose run passed and whose round closed GO/GO. It holds
    # every recorded fact, though `.37` is no checkpoint (its lock never held,
    # HW-26), which is criterion 4's, a judgement this test does not make.
    seq37 = next((s for s, r in ledger.items()
                  if r["channel"] == "stable" and r["commit"] == "a815ed3"), None)
    run37 = next((p for p in manifest
                  if p.endswith("-2026-12-04-a815ed3/README.md")), None)
    full37 = subprocess.run(["git", "rev-parse", "--verify", "-q",
                             "a815ed3^{commit}"], cwd=ROOT,
                            capture_output=True, text=True,
                            encoding="utf-8").stdout.strip()
    if seq37 is None or run37 is None or not full37:
        fail("self-test: round 44's `.37` ledger row, run README or commit is "
             "not here, so the row checks are not proven to fire")
        return 1
    good = ["v0.7.133", "0.9.4-rc3+platterpus.37", str(seq37), full37,
            run37[len("docs/"):-len("/README.md")], manifest[run37],
            "pass 672, fail 0, error 0, blocked 0", "44", "2026-12-07",
            "*\"example\"*"]
    if row_problems(good, ledger, manifest, rounds):
        fail(f"self-test: a good row fails: "
             f"{row_problems(good, ledger, manifest, rounds)}")
    beta = next(s for s, r in ledger.items() if r["channel"] == "beta")
    # The round after the newest the table records closed, which it cannot
    # record closed: a fixed number here broke the day that round closed.
    still_open = str(max(rounds) + 1)
    broken = {
        "a commit not in the history": (3, "0" * 40),
        "a short commit": (3, "a815ed3"),
        "a beta ledger row": (2, str(beta)),
        "another evidence commit": (5, "f" * 40),
        "a run with no README row": (4, "rig-1999-01-01-0000000"),
        "a blocked step": (6, "pass 600, fail 0, error 0, blocked 1"),
        "a missing fail count": (6, "pass 600, error 0, blocked 0"),
        "an open round": (7, still_open),
        "an unquoted word": (9, "yes"),
    }
    for why, (i, value) in broken.items():
        row = list(good)
        row[i] = value
        if not row_problems(row, ledger, manifest, rounds):
            fail(f"self-test: a row with {why} passes")

    rows = table_rows(DOC.read_text(encoding="utf-8"))
    if rows is None:
        fail("docs/CHECKPOINTS.md has no record table with the expected header")
        return 1
    seen = set()
    for cells in rows:
        for p in row_problems(cells, ledger, manifest, rounds):
            fail(f"checkpoint {cells[0] if cells else '?'}: {p}")
        if cells and cells[0] in seen:
            fail(f"checkpoint {cells[0]} has two rows")
        seen.add(cells[0] if cells else "")
    if fails:
        return 1
    print(f"ok: {len(rows)} checkpoint row(s) hold against the ledger, the "
          f"manifest and the round table; the row checks fired on "
          f"{len(broken)} broken rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
