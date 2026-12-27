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

"""A closing lap's faults keep a round open whichever side sent it.

Platterpus's round 48 lap 2 S6 gave both gates the same rounds and found
that ours closed one on a closing lap of theirs that the shared table
(docs/handshake/PROTOCOL.md §8) refuses, in seventeen rows: a lap with no
pin, no `HANDSHAKE-TESTED`, an override with no reason. The fields of our own
closing lap were checked and of theirs only the round, the lap, the verdict
and the pin; and a lap of theirs that did not declare those once each was
skipped, so the lap before it answered for the round.

So each row about one closing file is asked here of both sides' files, in the
two orders a round closes in: ours last, and theirs last (§5b step 3). The
round closes as it stands. With the row's one difference it does not, and the
gate names the file and the row's subject, or the round could have been refused
for something the row is not about.

Usage: gate_reads_both_sides.py [release-gate.py]   (default: this tree's)
"""

import importlib.util
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 \
    else ROOT / "tools" / "release-gate.py"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rg = load("rg_both", GATE)
digests = load("digest_both", ROOT / "tools" / "round-digest.py")

ROUND = 60
PIN = "5bc654d"
OURS, THEIRS = ("https://github.com/rmccann-hub/cyanrip",
                "https://github.com/rmccann-hub/Platterpus")
failures = 0


def fail(msg):
    global failures
    failures += 1
    print(f"FAIL: {msg}")


def lap(number, verdict, peer_verdict, answers):
    """A complete lap of today's shape: ours odd, theirs even. `answers` is the
    lap of the other side's it transcribes, or None."""
    ours = number % 2 == 1
    return {
        "HANDSHAKE-PROTOCOL": str(rg.PROTOCOL_VERSION),
        "HANDSHAKE-ROUND": str(ROUND),
        "HANDSHAKE-LAP": str(number),
        "HANDSHAKE-FROM": "cyanrip-fork" if ours else "platterpus",
        "HANDSHAKE-FROM-REPO": OURS if ours else THEIRS,
        "HANDSHAKE-TO-REPO": THEIRS if ours else OURS,
        "HANDSHAKE-TO-VERSION": "the other side's",
        "HANDSHAKE-FROM-COMMIT": "def5678",
        "HANDSHAKE-PEER-VERDICT": peer_verdict,
        "HANDSHAKE-PEER-VERDICT-SOURCE":
            f"`round-{ROUND}-lap-{answers:02d}.md`" if answers else "none",
        "HANDSHAKE-APP-VERSION": "platterpus 0.7.142",
        "HANDSHAKE-RIPPER-VERSION": "cyanrip 0.9.4-rc3+platterpus.40",
        "HANDSHAKE-PIN": PIN,
        "HANDSHAKE-OUR-VERSION": "this side's",
        "HANDSHAKE-OUR-PIN": "abc1234",
        "HANDSHAKE-PEER-VERSION": "the other side's",
        "HANDSHAKE-PEER-PIN": "abc1235",
        "HANDSHAKE-TESTED": "the pair above, on images; no drive",
        "HANDSHAKE-READY-TO-READ": "yes, released by the operator",
        "HANDSHAKE-INBOUND-HELD": "none",
        "HANDSHAKE-INBOUND-OBSERVED": "none",
        "HANDSHAKE-AGREED-CHANGES": "none",
        "HANDSHAKE-NEXT-LAP": "none, the round closes on it",
        # Last, so that a fence opened before it and never closed (C49) takes
        # this field and no other
        "HANDSHAKE-VERDICT": verdict,
    }


def ours_last():
    """Theirs GO in lap 2, ours GO in lap 3: the round closes on ours."""
    return {1: lap(1, "OPEN", "OPEN", None), 2: lap(2, "GO", "OPEN", 1),
            3: lap(3, "GO", "GO", 2)}


def theirs_last():
    """Ours GO in lap 3 over their OPEN, theirs GO in lap 4 (§5b step 3)."""
    return {1: lap(1, "OPEN", "OPEN", None), 2: lap(2, "OPEN", "OPEN", 1),
            3: lap(3, "GO", "OPEN", 2), 4: lap(4, "GO", "GO", 3)}


def answer(laps, edit_text=None):
    """(closed, why) for the round these laps make, each lap written with the
    digest of the laps before it. `edit_text` is (lap, function on its text)."""
    with tempfile.TemporaryDirectory(prefix="cyanrip-both-") as d:
        d = pathlib.Path(d)
        (d / "inbound").mkdir()
        written = []
        for n in sorted(laps):
            path = (d if n % 2 else d / "inbound") / f"round-{ROUND}-lap-{n:02d}.md"
            value, count = digest(written)
            head = dict(laps[n], **{"HANDSHAKE-ROUND-DIGEST":
                                    f"sha256/16 = {value} over {count} lap(s)"})
            text = "\n".join(f"{k}: {v}" for k, v in head.items()
                             if v is not None) + f"\n\nlap {n}\n"
            if edit_text and edit_text[0] == n:
                text = edit_text[1](text)
            path.write_text(text, encoding="utf-8")
            written.append(path)
        rounds = rg.load_rounds(d)
        got = [r for r in rounds if r.number == ROUND]
        if len(got) != 1:
            raise SystemExit(f"the gate read {len(got)} rounds {ROUND}")
        ok, problems = rg.check(rounds)
        return got[0].closed and not got[0].withdrawn, "; ".join([got[0].why, *problems])


def digest(paths):
    """(value, laps) over `paths`, as tools/round-digest.py takes it."""
    return digests.digest(ROUND, files=paths)[:2]


def without(name):
    return lambda head: dict(head, **{f"HANDSHAKE-{name}": None}), None


def having(**fields):
    new = {"HANDSHAKE-" + k.replace("_", "-"): v for k, v in fields.items()}
    return lambda head: dict(head, **new), None


def written(old, new):
    """The one line `old` of the lap's text written as `new`."""
    def edit(text):
        if len(re.findall(rf"(?m)^{re.escape(old)}$", text)) != 1:
            raise SystemExit(f"{old!r} is not one line of the lap")
        return re.sub(rf"(?m)^{re.escape(old)}$", lambda _: new, text)
    return None, edit


GO = "HANDSHAKE-VERDICT: GO"
# (row, the closing lap's one difference, words the refusal has to carry)
ROWS = [
    ("C3", without("PEER-PIN"), "HANDSHAKE-PEER-PIN"),
    ("C3", without("OUR-VERSION"), "HANDSHAKE-OUR-VERSION"),
    ("C4", without("TESTED"), "HANDSHAKE-TESTED"),
    ("C5", without("VERDICT"), "HANDSHAKE-VERDICT"),
    ("C6", written(GO, f"{GO}\nHANDSHAKE-VERDICT: HOLD"), "HANDSHAKE-VERDICT"),
    ("C7", written(GO, f"    {GO}"), "HANDSHAKE-VERDICT"),
    ("C8", written(GO, f"```\n{GO}\n```"), "HANDSHAKE-VERDICT"),
    ("C9", without("APP-VERSION"), "HANDSHAKE-APP-VERSION"),
    ("C9", without("RIPPER-VERSION"), "HANDSHAKE-RIPPER-VERSION"),
    ("C9", without("FROM"), "HANDSHAKE-FROM"),
    ("C11", having(VERDICT="GOOD"), "GOOD"),
    ("C12", having(ROUND="61"), "61"),
    ("C23", without("INBOUND-HELD"), "HANDSHAKE-INBOUND-HELD"),
    ("C25", without("FROM-REPO"), "HANDSHAKE-FROM-REPO"),
    ("C25", without("FROM-COMMIT"), "HANDSHAKE-FROM-COMMIT"),
    ("C25", without("TO-REPO"), "HANDSHAKE-TO-REPO"),
    ("C25", without("TO-VERSION"), "HANDSHAKE-TO-VERSION"),
    ("C28", having(VERDICT="WITHDRAWN"), "HANDSHAKE-WITHDRAWN-REASON"),
    ("C31", having(OVERRIDE="R1", OVERRIDE_BY="operator"), "-WHY"),
    ("C33", having(OVERRIDE="§5a's digest rule", OVERRIDE_BY="operator",
                   OVERRIDE_WHY="a reason"), "not overridable"),
    ("C34", (None, "a second HANDSHAKE-LAP"), "HANDSHAKE-LAP"),
    ("§5b", (None, "HANDSHAKE-LAP in words"), "HANDSHAKE-LAP"),
    ("C41", without("PEER-VERDICT"), "HANDSHAKE-PEER-VERDICT"),
    ("C41", without("PEER-VERDICT-SOURCE"), "HANDSHAKE-PEER-VERDICT-SOURCE"),
    ("C44", without("AGREED-CHANGES"), "HANDSHAKE-AGREED-CHANGES"),
    ("C46", having(NEXT_LAP="your reading"), "HANDSHAKE-NEXT-LAP"),
    ("C47", without("INBOUND-OBSERVED"), "HANDSHAKE-INBOUND-OBSERVED"),
    ("C48", written(GO, f"~~~\n{GO}\n~~~"), "HANDSHAKE-VERDICT"),
    ("C49", written(GO, f"```\n{GO}"), "HANDSHAKE-VERDICT"),
    ("C53", without("PIN"), "HANDSHAKE-PIN"),
    ("C53", having(PIN="the build under test"), "HANDSHAKE-PIN"),
]

asked = 0
for order, build, closing in (("ours last", ours_last, (2, 3)),
                              ("theirs last", theirs_last, (3, 4))):
    closed, why = answer(build())
    if not closed:
        fail(f"{order}: the round as it stands does not close: {why}")
        continue
    for row, (change, text_edit), says in ROWS:
        for n in closing:
            laps, edit = build(), None
            if change:
                laps[n] = change(laps[n])
            else:
                was = f"HANDSHAKE-LAP: {n}"
                edit = (n, {"a second HANDSHAKE-LAP":
                                written(was, f"{was}\nHANDSHAKE-LAP: 9")[1],
                            "HANDSHAKE-LAP in words":
                                written(was, "HANDSHAKE-LAP: the third")[1],
                            }.get(text_edit, text_edit))
            closed, why = answer(laps, edit)
            asked += 1
            side = "ours" if n % 2 else "theirs"
            name = f"round-{ROUND}-lap-{n:02d}.md"
            if closed:
                fail(f"{row}, {order}, {side}: closed on {name}, which wants {says}")
            elif says not in why or (side == "theirs" and name not in why):
                fail(f"{row}, {order}, {side}: refused without naming {says} and "
                     f"{name}: {why[:300]}")

# C13a: a round that closed stays closed when a file of theirs nobody can read
# comes after it, and the file is refused by name.
later = ours_last()
later[4] = lap(4, "GO", "GO", 3)
closed, why = answer(later)
if not closed:
    fail(f"C13a: their lap 4 saying GO again reopened the round: {why}")
later[4]["HANDSHAKE-VERDICT"] = None
closed, why = answer(later)
if not closed or f"round-{ROUND}-lap-04.md" not in why or "C13a" not in why:
    fail(f"C13a: an unreadable lap 4 after the close: closed {closed}, {why[:300]}")

if failures:
    print(f"{failures} failure(s) of {asked}")
    sys.exit(1)
print(f"ok: {len(ROWS)} cases, each asked of both sides' closing laps in both "
      f"orders: {asked} rounds that close without the fault and not with it")
