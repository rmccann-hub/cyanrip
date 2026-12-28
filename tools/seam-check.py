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

"""Check a handshake lap and report findings in Platterpus's rig-check format.

WHY THIS EXISTS. Round 14 took sixteen laps, and a large share of them were one
side telling the other, in prose, what was wrong with a file. Every such finding
in that round was mechanical: a missing wire field, a digest that would not
re-derive, a pin naming the wrong repository, two files claiming one lap number.
**None of them needed an essay. They needed a checker and a line of output.**

THE FORMAT IS NOT OURS. It is Platterpus's `rig-check` manifest format, adopted
verbatim rather than invented:

    LEVEL  category/check  message  [artifact]

with levels OK / INFO / WARN / FAIL / SKIP. They built it, it is good, and a
second format would be a fourth shared document nobody asked for. Ours emits the
same shape so a finding can travel as a record instead of as a lap.

WHAT IT CHECKS AND WHAT IT REFUSES TO. It reads a lap file -- an artifact that
was *sent to us* -- and judges it against the shared protocol. It says nothing
about the sender's code, their environment, or their intentions, because we can
read none of those: round 12's blocker was a confident claim about a constant in
their source we had never seen. **A checker that stays on the artifact cannot
make that mistake.**

EVERY FAIL CARRIES A FIX. A finding that says what is wrong and not what to do
about it is the thing that generates a reply lap, which is the cost this file
exists to remove.

    tools/seam-check.py docs/handshake/inbound/round-14-lap-12.md
    tools/seam-check.py --all            # every lap in the record, ours included
"""

import argparse
import hashlib
import importlib.util
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HS = ROOT / "docs" / "handshake"
# 120 s for each local git read: each takes under a second here (`git log`
# over docs/ took 0.22 s on 2026-12-02), so the limit ends only a hang,
# such as a lock another git process holds.
GIT_TIMEOUT = 120


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rg = _load("rg", ROOT / "tools" / "release-gate.py")
rdg = _load("rdg", ROOT / "tools" / "round-digest.py")

# Deliberately not a subclass of anything and not sortable by level: findings
# print in the order they were made, because the order a checker looks in is
# itself information for whoever reads the output.
FINDINGS = []


def note(level, cat, msg, fix=None, artifact=None):
    FINDINGS.append((level, cat, msg, fix, artifact))


# A shared file carries its version in the lap header. If the lap's declared
# version differs from ours, a hash mismatch is expected and is not drift.
VERSION_FIELD = {"ownership": "OWNERSHIP-VERSION", "seam-rules": "SEAM-RULES-VERSION"}


# The two version fields OWNERSHIP.md §6a asks of every lap, so a hash check
# reads each shared file against the version the lap declares. Our laps left
# both out from round 37 lap 7 to round 40 lap 3 and nothing here asked, so
# from round 41 a lap of ours without each, once at column 0, is refused
# (our round 41 lap 1 S33). Sent laps before it are evidence and stay as sent.
VERSION_HEADERS_FROM_ROUND = 41


# AND THEIR VALUES, from round 46 lap 3. Before it this checked only that each
# line was there, and a check of the line and not the number passes a wrong
# number. Our round 46 lap 3 S13 said both sides had declared wrong numbers
# since the round opened. They had not: our lap 1 and Platterpus's lap 2
# declared protocol 12, as v13 §21's "Declaring 13" requires until both gates
# implement 13, and the versions v12 names, 10 and 4. Our lap 3 read §21's "v13
# governs from round 46" as binding laps that could not yet declare 13 (our
# round 46 lap 7 S4).
#
# THE NUMBER IS THE ONE THE LAP'S DECLARED PROTOCOL NAMES, not its file's own.
# This first compared the file's own, and Platterpus's round 46 lap 4 S13 and
# S14 showed what that does across a version landed inside a round: their
# round 45 laps 8, 10 and 12 declared seam-rules 10 under protocol 12, rightly,
# while their file already said 11, and the file's number would have refused
# them. Each "Changes in vN" section from v10 says which versions vN names, so
# that sentence is read, by its structure, for the protocol the lap declares.
VERSION_VALUES_FROM = (46, 3)

_NAMED = re.compile(r"\*\*The versions v(\d+) names\*\*:(.{0,400})", re.S)
_NAMED_FILE = {"SEAM-RULES-VERSION": re.compile(r"`seam-rules\.md` v(\d+)"),
               "OWNERSHIP-VERSION": re.compile(r"`OWNERSHIP\.md` v(\d+)")}


def protocol_versions(protocol, root=None):
    """{field: the version protocol vN names for it}, from PROTOCOL.md's
    "**The versions vN names**:" sentence; {} for a protocol that names none,
    which is every version before v10."""
    f = (root or ROOT) / "docs" / "handshake" / "PROTOCOL.md"
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    for m in _NAMED.finditer(text):
        if int(m.group(1)) != int(protocol):
            continue
        out = {}
        for field, pat in _NAMED_FILE.items():
            v = pat.search(m.group(2))
            if v:
                out[field] = v.group(1)
        return out
    return {}


def wrong_version_values(text, named):
    """[(field, declared, named)] for each version field the lap declares as
    another number than its declared protocol names"""
    out = []
    for field, want in sorted(named.items()):
        m = re.search(rf"^{field}:[ \t]*(\d+)[ \t]*$", text, re.M)
        if m and m.group(1) != want:
            out.append((field, m.group(1), want))
    return out


def missing_version_headers(text):
    """The version fields of VERSION_FIELD a lap does not declare exactly once
    at column 0, in VERSION_FIELD's order."""
    return [field for field in VERSION_FIELD.values()
            if len(re.findall(rf"^{field}:[ \t]*\d+[ \t]*$", text, re.M)) != 1]


def _version_differs(text, label):
    field = VERSION_FIELD.get(label)
    if not field:
        return False
    theirs = re.search(rf"^{field}:[ \t]*(\d+)[ \t]*$", text, re.M)
    local = None
    for rel in ("docs/OWNERSHIP.md", "docs/seam-rules.md"):
        f = ROOT / rel
        if f.exists() and label.split("-")[0] in rel.lower():
            m = re.search(rf"{field}:\**[ \t]*(\d+)", f.read_text(encoding="utf-8"))
            if m:
                local = m.group(1)
    return bool(theirs and local and theirs.group(1) != local)


def _spec_version():
    """The protocol version THIS TREE'S PROTOCOL.md defines.

    Read from the spec's own "Changes in vN" headings, not hardcoded. The
    shared-hash label is version-qualified (`protocol(v5)`), and this file
    used to spell it `protocol(v4)` as a literal -- so the day v5 landed,
    every conforming lap drew a WARN saying it declared no protocol hash, and
    the suggested fix was to file the v5 hash under the v4 label. Found in
    round 24 while preparing for Platterpus's lap 2; their round 23 lap 4 §C
    reports the same defect in their own checker, which is how we knew to look.
    """
    spec = ROOT / "docs" / "handshake" / "PROTOCOL.md"
    if spec.exists():
        found = [int(v) for v in re.findall(r"^## \d+\. Changes in v(\d+)[ \t]*$",
                                            spec.read_text(encoding="utf-8"), re.M)]
        if found:
            return max(found)
    return rg.PROTOCOL_VERSION


# Each round's first declaration of HANDSHAKE-CLOSE-BY, either side's, found
# once per run: --all checks every lap. None until the record is read.
_FIRST_CLOSE_BY = None


def _first_close_by(rnd):
    """(lap number, path, value) of the round's earliest declaration, or None."""
    global _FIRST_CLOSE_BY
    if _FIRST_CLOSE_BY is None:
        _FIRST_CLOSE_BY = {}
        for other in rdg.candidates():
            text = other.read_bytes().decode("utf-8", errors="replace")
            q = rdg.is_a_lap(text)
            m = rg.CLOSE_BY_RE.search(rg.strip_fences(text)) if q else None
            if not m:
                continue
            r, n = int(q[0]), int(q[1])
            if r not in _FIRST_CLOSE_BY or n < _FIRST_CLOSE_BY[r][0]:
                _FIRST_CLOSE_BY[r] = (n, other, m.group(1))
    return _FIRST_CLOSE_BY.get(rnd)


def close_by_against_lap_one(text, name, rnd, lap):
    """R2: HANDSHAKE-CLOSE-BY is set in lap 1 and is not extended.

    release-gate.py's close-by rows read the laps in one directory, ours, so a
    PEER lap naming a different instant went unreported. Platterpus's round 36
    laps 2 and 3 declare 2026-11-30T23:59:59Z where our lap 1 set
    2026-11-20T23:59:59Z, and every check on both sides passed; our lap 5
    found it by reading the headers side by side. R2 makes the field advisory
    to a gate, and a sent lap cannot be edited, so a difference WARNs rather
    than FAILs.

    Compared with the round's FIRST declaration, either side's, which is lap 1
    whenever R2 was kept, as the gate's close_by_lines() compares: round 8's
    was first declared in lap 7, and five later laps of it name other values.
    Comparing with lap 1 alone, as this did first, said nothing of them;
    Platterpus's round 36 lap 6 S8 counted them.
    """
    if rnd < rg.CLOSE_BY_FROM_ROUND:
        return
    first = _first_close_by(rnd)
    if first is None:
        note("INFO", "wire/close-by",
             f"no lap of round {rnd} in this record declares "
             f"HANDSHAKE-CLOSE-BY, so {name}'s is compared with nothing")
        return
    n, path, want = first
    if lap <= n:
        return
    got = rg.CLOSE_BY_RE.search(rg.strip_fences(text))
    where = f"lap {n} ({path.name})"
    if not got:
        note("WARN", "wire/close-by",
             f"{name} declares no HANDSHAKE-CLOSE-BY; the round's first "
             f"declaration, {where}, set {want}",
             fix="carry that instant. R2: it is set in lap 1, and every lap "
                 "carries the whole wire header.")
    elif got.group(1) != want:
        note("WARN", "wire/close-by",
             f"{name} declares HANDSHAKE-CLOSE-BY {got.group(1)}; the round's "
             f"first declaration, {where}, set {want}",
             fix="R2 says it is set in lap 1 and is not extended, so the "
                 "first declaration governs. Carry it in the next lap; a sent "
                 "lap is not edited.")
    else:
        note("OK", "wire/close-by", f"{got.group(1)}, as {where} set it")


def check_lap(path):
    """Every mechanical thing round 14 spent a lap saying in prose."""
    text = path.read_text(encoding="utf-8", errors="replace")
    name = path.name

    # --- protocol version -------------------------------------------------
    proto = rg.PROTOCOL_RE.findall(text)
    if not proto:
        note("FAIL", "wire/protocol", f"{name} declares no HANDSHAKE-PROTOCOL",
             fix=f"add `HANDSHAKE-PROTOCOL: {_spec_version()}` at column 0. A reader that has to "
                 "guess the version grades the file by rules the sender is not "
                 "following.")
    elif len(set(proto)) > 1:
        note("FAIL", "wire/protocol",
             f"{name} declares HANDSHAKE-PROTOCOL more than once: {set(proto)}",
             fix="declare it once. Two declarations are ambiguous, and under "
                 "§5a a file declaring a wire field twice is not a lap at all.")
    elif int(proto[0]) > rg.PROTOCOL_VERSION:
        note("WARN", "wire/protocol",
             f"{name} declares protocol {proto[0]}; this checker implements "
             f"{rg.PROTOCOL_VERSION}",
             fix="ship the new spec to both sides before the next close. A gate "
                 "reading a version it does not implement refuses rather than "
                 "guesses.")
    else:
        note("OK", "wire/protocol", f"protocol {proto[0]}")

    # --- is it a lap at all ----------------------------------------------
    parts = rdg.is_a_lap(text)
    if not parts:
        note("INFO", "wire/identity",
             f"{name} is not a lap under §5a -- ROUND, LAP or FROM is declared "
             f"zero times or more than once. Envelopes and standing statuses "
             f"are legitimately in this class.")
        return
    rnd, lap, frm = int(parts[0]), int(parts[1]), parts[2]
    note("OK", "wire/identity", f"round {rnd} lap {lap} from {frm}")

    # --- required v4 fields ----------------------------------------------
    laps = rg.load_rounds(path.parent, every_lap=True)
    this = next((l for l in laps if l.path == path), None)
    missing = this.missing_wire_header() if this else None
    if missing:
        note("FAIL", "wire/required",
             f"{name} is missing required fields: {', '.join(missing)}",
             fix="add them. Shortening a lap means cutting prose, never cutting "
                 "what a machine reads -- the header is the cheap half and the "
                 "only half either gate can check.")
    else:
        note("OK", "wire/required", "every required field for this round is present")

    # --- the shared files' versions (OWNERSHIP.md §6a) --------------------
    if frm == "cyanrip-fork" and rnd >= VERSION_HEADERS_FROM_ROUND:
        gone = missing_version_headers(text)
        if gone:
            note("FAIL", "wire/versions",
                 f"{name} does not declare {', '.join(gone)} exactly once",
                 fix="add each at column 0 with the version of the shared file "
                     "this lap was written under. A receiver checks the file's "
                     "hash against the version the lap declares, and without "
                     "it cannot tell a rules difference from a version step.")
        else:
            note("OK", "wire/versions", "OWNERSHIP-VERSION and SEAM-RULES-VERSION declared")
        named = protocol_versions(proto[0]) if proto else {}
        if (rnd, lap) >= VERSION_VALUES_FROM and not named:
            note("WARN", "wire/versions",
                 f"UNPROBED: {name} declares protocol "
                 f"{proto[0] if proto else 'none'}, whose PROTOCOL.md section "
                 f"names no seam-rules or ownership version, so its numbers "
                 f"were not checked")
        elif (rnd, lap) >= VERSION_VALUES_FROM:
            wrong = wrong_version_values(text, named)
            for field, said, want in wrong:
                note("FAIL", "wire/versions",
                     f"{name} declares {field}: {said}, and protocol "
                     f"{proto[0]}, which it declares, names {want}",
                     fix=f"declare {field}: {want}, the version the declared "
                         "protocol names; a receiver reads the file's hash "
                         "against the number, and a wrong one excuses drift "
                         "as a version step.")
            if not wrong:
                note("OK", "wire/versions", "each version declared is the one "
                     f"protocol {proto[0]} names")

    # --- verdict ----------------------------------------------------------
    verdicts = rg.VERDICT_RE.findall(text)
    if len(verdicts) != 1:
        note("FAIL", "wire/verdict",
             f"{name} declares HANDSHAKE-VERDICT {len(verdicts)} time(s)",
             fix="declare exactly one at column 0. No verdict fails closed and "
                 "two are ambiguous; neither is agreement.")
    elif verdicts[0] not in ("GO", "HOLD", "OPEN", "WITHDRAWN"):
        note("WARN", "wire/verdict", f"{name} declares an unrecognised verdict "
             f"{verdicts[0]!r}",
             fix="use GO / HOLD / OPEN / WITHDRAWN. An unrecognised verdict is "
                 "not agreement and leaves the round open.")
    else:
        note("OK", "wire/verdict", verdicts[0])

    close_by_against_lap_one(text, name, rnd, lap)

    # --- the digest, which is the one field a human cannot proofread ------
    status, decl, comp, _ = rdg.check_lap(path)
    if status == "undeclared":
        note("INFO", "wire/digest", f"{name} declares no round digest")
    elif status == "match":
        note("OK", "wire/digest", f"{decl[0]} over {decl[1]} re-derives here")
    elif decl[1] != comp[1]:
        # A RECORDS DIFFERENCE, not a failure of either side. OWNERSHIP.md §6:
        # a gate that reports this as a bare rejection is a defective gate --
        # both sides computed correctly from what each holds. So say WHAT WE
        # HOLD, so the other side can compute the difference and send what is
        # missing. A hash says *that* two records differ; only the enumeration
        # says *how*, and without it a mismatch costs a lap to diagnose.
        mine = []
        for other in rdg.candidates():
            q = rdg.is_a_lap(other.read_bytes().decode("utf-8", errors="replace"))
            if q and int(q[0]) == rnd and int(q[1]) < lap:
                mine.append(f"{q[1]}:{q[2]}")
        mine.sort(key=lambda r: (int(r.split(":")[0]), r))
        note("WARN", "wire/digest",
             f"RECORDS DIFFER, not a fault: {name} declares {decl[0]} over "
             f"{decl[1]}; we re-derive {comp[0]} over {comp[1]}",
             fix="FETCH, do not ask anyone to re-send -- neither side is wrong "
                 "and the operator is not a delivery service. Every lap declares "
                 "FROM-REPO and FROM-COMMIT, which together locate every lap its "
                 "sender wrote; a lap absent from your inbound is one you have "
                 "not fetched, and it is not missing until a fetch FAILS. We hold "
                 f"these {len(mine)} lap(s) below {lap}, as lap:sender pairs: "
                 + ", ".join(mine) +
                 ". Enumerate yours the same way; the set difference names "
                 "exactly what each side must send, and nothing else needs "
                 "deciding. Then declare the enumeration in every lap, per "
                 "OWNERSHIP.md §6's baseline, so the next mismatch costs a diff "
                 "and not a lap.")
    else:
        note("FAIL", "wire/digest",
             f"SAME COUNT, DIFFERENT HASH: {name} declares {decl[0]} over "
             f"{decl[1]}; we re-derive {comp[0]} over the same count",
             fix="this one is NOT a holdings difference -- both sides hold the "
                 "same number of laps and at least one file's bytes differ "
                 "between the records. Compare per-lap hashes to find which. "
                 "The usual cause is a file edited or renumbered after it was "
                 "sent, which moves its hash; a sent lap is immutable on both "
                 "sides precisely so this cannot happen quietly.")

    # --- pins name the right repository, round 14 lap 14 §C ---------------
    for field, regex, should_resolve in (
            ("HANDSHAKE-OUR-PIN", rg.OUR_PIN_RE, frm == "cyanrip-fork"),
            ("HANDSHAKE-PEER-PIN", rg.PEER_PIN_RE, frm != "cyanrip-fork")):
        m = regex.search(text)
        if not m or m.group(1).startswith("<"):
            continue
        sha = m.group(1)
        r = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%s", "-1",
                            sha + "^{commit}"], capture_output=True, text=True,
                           encoding="utf-8", timeout=GIT_TIMEOUT)
        resolves = r.returncode == 0
        if resolves and not should_resolve:
            note("FAIL", "wire/pin",
                 f"{name}'s {field} is {sha}, which is a commit in the CYANRIP "
                 f"repository: {r.stdout.strip()!r}",
                 fix="that field names the OTHER project's build. We shipped "
                     "this defect first and you transcribed it back, correctly, "
                     "because the protocol says to transcribe what the peer "
                     "declared -- so the fix is at the source: check that your "
                     "own pin resolves in your repository and the peer's does "
                     "not, before sending.")
        elif not resolves and should_resolve:
            note("WARN", "wire/pin",
                 f"{name}'s {field} is {sha}, which this clone does not have",
                 fix="either it is a commit we have not fetched, or the field "
                     "names the wrong repository. An absent object is weaker "
                     "evidence than a present one -- it only means this clone "
                     "lacks it.")
        else:
            note("OK", "wire/pin", f"{field} {sha} resolves as expected")

    # --- HANDSHAKE-FROM-COMMIT must be FETCHABLE, round 15 lap 3 -----------
    #
    # Found by hand, one command before this lap was handed over: it declared
    # `c784153`, which `git log -1` resolves happily and which is reachable from
    # NO BRANCH. It was the pre-amend version of the commit that adds the lap --
    # `git commit --amend` had moved the lap to `796e2b1` and orphaned the SHA
    # the file names. Routine `git gc` destroys such a commit and a fresh clone
    # never has it, so the field pointed at a build the reader cannot fetch.
    #
    # RESOLVING IS NOT REACHABLE, and that is the whole of the check. A local
    # clone holds every commit its reflog still names, so the weaker test passes
    # on exactly the object this exists to catch. `--is-ancestor` is the one that
    # separates them.
    #
    # No network. Whether the commit is PUSHED is a question about the remote,
    # and a check that reaches the network is not evidence about this tree; the
    # ancestor test catches the amend, which is the defect that actually
    # happened. Inbound laps name a commit in the OTHER repository, so there it
    # must not resolve -- the same shape as the pin check above.
    decls = rg.FROM_COMMIT_RE.findall(text)
    if len(decls) > 1:
        # DECLARED TWICE IS AMBIGUOUS, NOT "THE FIRST ONE". This used
        # `.search()`, which silently took the first and examined it as though
        # it were the only one -- picking either would be a guess wearing a
        # derivation's clothes, the same defect the release gate already
        # refuses for a doubly-declared verdict.
        #
        # Both live cases are a field quoted inside a FENCED CODE BLOCK while
        # proposing its format, so they are legitimate lap content that a
        # line-anchored parser cannot distinguish from a declaration. Both laps
        # are sent and immutable, so the fix is here and not in them. Reported
        # rather than failed, because nothing is actually wrong with the laps --
        # and reported rather than skipped, because a silent skip reads exactly
        # like a check that ran.
        note("UNPROBED", "wire/from-commit",
             f"HANDSHAKE-FROM-COMMIT is declared {len(decls)} times at column 0 "
             f"({', '.join(decls)}) -- ambiguous, so nothing was checked",
             fix="under §5a a wire field declared more than once is ambiguous, "
                 "and resolving it to the first is a guess. If the extra "
                 "declarations are inside a fenced code block, that is a "
                 "parser question for both sides rather than a defect in the "
                 "lap -- neither spec says whether a fence suppresses a field.")
        decls = []
    fc = decls[0].strip() if decls else None
    if fc and not re.fullmatch(r"[0-9a-f]{7,40}", fc):
        # SAID OUT LOUD rather than skipped. 28 of the 43 laps carrying this
        # field carry prose in it ("see §E -- a lap cannot carry the hash of a
        # tree containing it"), and a check that quietly examines a third of its
        # input reads exactly like one that examined all of it and found
        # nothing. Same remedy as the sanitizer assertions that could not fail.
        note("UNPROBED", "wire/from-commit",
             f"HANDSHAKE-FROM-COMMIT is {fc!r}, which is not a SHA -- "
             "nothing to resolve, so nothing was checked",
             fix="a lap that points elsewhere for its from-commit gets no "
                 "reachability check. Declare a bare SHA to get one.")
    elif fc:
        ours = frm == "cyanrip-fork"
        r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify",
                            "--quiet", fc + "^{commit}"],
                           capture_output=True, text=True, encoding="utf-8",
                           timeout=GIT_TIMEOUT)
        resolves = r.returncode == 0
        anc = resolves and subprocess.run(
            ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", fc, "HEAD"],
            capture_output=True, timeout=GIT_TIMEOUT).returncode == 0
        if ours and resolves and not anc:
            note("FAIL", "wire/from-commit",
                 f"{name}'s HANDSHAKE-FROM-COMMIT is {fc}, which this clone "
                 "resolves but which is NOT AN ANCESTOR OF HEAD",
                 fix="an object that resolves locally and is on no branch is an "
                     "orphan -- almost always a `git commit --amend` that moved "
                     "the commit and left this field naming the old SHA. Routine "
                     "`git gc` destroys it and a fresh clone never has it, so a "
                     "reader cannot fetch what the lap names. Point the field at "
                     "the tip the lap was written against (the PARENT of the "
                     "commit that adds it -- a file cannot name a commit "
                     "containing itself), and commit derived artifacts as their "
                     "own commit rather than amending them in.")
        elif ours and not resolves:
            note("FAIL", "wire/from-commit",
                 f"{name}'s HANDSHAKE-FROM-COMMIT is {fc}, which this clone "
                 "does not have at all",
                 fix="our own lap must name a commit in our own repository. "
                     "Either the field names the wrong tree or the commit was "
                     "never created.")
        elif not ours and resolves:
            note("FAIL", "wire/from-commit",
                 f"{name}'s HANDSHAKE-FROM-COMMIT is {fc}, which is a commit in "
                 "the CYANRIP repository",
                 fix="an inbound lap's from-commit names the sender's tree, not "
                     "ours. A SHA that resolves in both is a collision worth "
                     "saying out loud.")
        elif not ours:
            note("OK", "wire/from-commit",
                 f"{fc} names the sender's tree, not ours")
        else:
            note("OK", "wire/from-commit", f"{fc} is reachable from HEAD")

    # --- lap number collisions, which round 14 hit three times -------------
    # resolve() on both sides: candidates() yields paths built from its own
    # root, so a `==` against the path the caller typed matched nothing and
    # every file collided with itself. Caught by running it, not by reading it.
    same, me = [], path.resolve()
    for other in rdg.candidates():
        if other.resolve() == me:
            continue
        p = rdg.is_a_lap(other.read_bytes().decode("utf-8", errors="replace"))
        if p and int(p[0]) == rnd and int(p[1]) == lap:
            same.append((other.name, p[2]))
    if same:
        others = ", ".join(f"{n} (from {f})" for n, f in same)
        note("WARN", "wire/lap-number",
             f"round {rnd} lap {lap} is also claimed by {others}",
             fix="both files are sent and neither can be renumbered. §5a's "
                 "digest keys rows on (lap, FROM) and handles this; §2's state "
                 "rule keys on the number alone and has no tiebreak, so a GO "
                 "against a HOLD at one number would be unresolvable. Number "
                 "the next lap past the collision and say so.")
    else:
        note("OK", "wire/lap-number", f"lap {lap} is claimed once")

    # --- THE SHARED FILES BOTH SIDES MUST HOLD IDENTICALLY -----------------
    #
    # `HANDSHAKE-SHARED-HASHES` has been declared in every lap since round 7 and
    # **verified by nothing on either side** until 2026-08-26. Both projects
    # published hashes of the shared spec at each other for eight rounds and
    # neither gate ever compared them with its own copies.
    #
    # It is the enforcement slot for OWNERSHIP.md's §6: if a lap's declared hash
    # differs from the file in this tree, the two sides are working from
    # different rules and NOTHING ELSE IN THE LAP HAS BEEN GRADED -- it was
    # graded against a spec the sender is not following. So this FAILs, and a
    # round cannot close over a failing lap.
    spec_v = _spec_version()
    for label, rel in ((f"protocol(v{spec_v})", "docs/handshake/PROTOCOL.md"),
                       ("seam-rules", "docs/seam-rules.md"),
                       ("seam-commands", "docs/seam-commands.md"),
                       ("ownership", "docs/OWNERSHIP.md"),
                       ("lap-format", "docs/lap-format.md")):
        declared = re.search(rf"{re.escape(label)}=([0-9a-f]{{64}})", text)
        other_v = None
        if label.startswith("protocol(") and not declared:
            # The lap names the protocol under a DIFFERENT version label. That
            # is a version difference to compare, not an undeclared file.
            m = re.search(r"protocol\(v(\d+)\)=([0-9a-f]{64})", text)
            if m:
                other_v, declared = int(m.group(1)), m
        declared_hash = None if not declared else (
            declared.group(2) if other_v is not None else declared.group(1))
        # A DECLARED HASH THAT IS NOT A SHA256 IS NOT AN ABSENT ONE. Round 30
        # lap 7 declared the protocol as 62 hex digits, two dropped by hand,
        # and this check read it as "declares no hash": a WARN, and the wrong
        # claim. A malformed hash compares equal to nothing, so the lap's
        # statement of which rules it was written under cannot be checked.
        if not declared:
            pat = (r"protocol\(v\d+\)" if label.startswith("protocol(")
                   else re.escape(label))
            bad = re.search(rf"(?<![\w(-]){pat}=([^\s`]+)", text)
            if bad and not re.fullmatch(r"[0-9a-f]{64}", bad.group(1)):
                note("FAIL", "shared/" + label,
                     f"{name} declares a hash for {rel} that is not a sha256: "
                     f"{bad.group(1)[:20]}…, {len(bad.group(1))} characters",
                     fix="re-derive it with sha256sum, never by hand. A "
                         "malformed hash compares equal to nothing, so it "
                         "neither proves nor disproves that both sides hold "
                         "the same file.")
                continue
        local = ROOT / rel
        if not local.exists():
            note("WARN", "shared/" + label,
                 f"{rel} is not in this tree, so nothing can be compared",
                 fix=f"add {rel}. A shared file only one side holds is not "
                     f"shared, and its hash cannot be checked by anybody.")
            continue
        ours = hashlib.sha256(local.read_bytes()).hexdigest()
        if not declared:
            note("WARN", "shared/" + label,
                 f"{name} declares no hash for {rel}",
                 fix=f"add `{label}={ours}` to HANDSHAKE-SHARED-HASHES. An "
                     f"undeclared shared file is one nobody can prove you hold "
                     f"the same copy of.")
        elif other_v is not None and declared_hash == ours:
            note("WARN", "shared/" + label,
                 f"{name} declares this tree's {rel} under the label "
                 f"protocol(v{other_v}), but the file is v{spec_v}",
                 fix=f"label it `{label}`. The bytes match, so both sides hold "
                     f"one spec; only the version in the label is wrong.")
        elif other_v is not None:
            note("WARN", "shared/" + label,
                 f"{name} declares {rel} at protocol v{other_v}; this tree "
                 f"holds v{spec_v}. A DIFFERENT VERSION, not a different copy "
                 f"of the same one",
                 fix="compare the two versions, agree the newer one, and ship "
                     "it from cyanrip's canonical copy. A lap sent under an "
                     "older version is correct under that version.")
        elif declared_hash != ours and _version_differs(text, label):
            # A VERSION DIFFERENCE, not drift. OWNERSHIP.md §6a: a lap sent under
            # v1 is correct under v1, and a receiver who has moved to v2 must not
            # read it as a rules difference. Without this the very act of
            # agreeing a new version false-fails every lap already in flight --
            # which is what bumping the charter to v2 did to our own lap 17.
            note("WARN", "shared/" + label,
                 f"{name} declares {rel} at a DIFFERENT VERSION, not a "
                 f"different copy of the same one",
                 fix="the sender is behind or ahead, which is normal while a "
                     "bump is being agreed. Nothing is drifting. Compare the "
                     "declared *-VERSION fields, agree the newer one, and ship "
                     "it from cyanrip's canonical copy -- custody is there so "
                     "there is one address to fetch and one hash to check.")
        elif declared_hash != ours:
            note("FAIL", "shared/" + label,
                 f"{name} declares {rel} as {declared_hash[:16]}…; this tree "
                 f"holds {ours[:16]}…",
                 fix="RECONCILE THE FILE BEFORE ANYTHING ELSE IN THIS LAP IS "
                     "JUDGED. The two sides are working from different rules, so "
                     "every other finding here was graded against a spec you are "
                     "not following. Diff the two copies, agree one, bump its "
                     "version, ship it both sides, re-send the lap.")
        else:
            note("OK", "shared/" + label, f"{ours[:16]}… matches this tree")

    # --- a declared-none test pin is an answer, not a build ---------------
    if this and this.test_pin_is_declared_none():
        note("OK", "wire/test-pin", "declared `none` -- an answer, not a build")
    elif this and this.test_pin:
        note("INFO", "wire/test-pin",
             f"test pin {this.test_pin} -- not a release and cannot close a round")


# --------------------------------------------------------------------------
# HANDSHAKE-INBOUND-HELD, read as a record instead of as prose.
#
# ROUND 16 FOUND THIS: --gaps below prints which lap numbers are absent from
# our holdings and then says, correctly, that no check on one side can tell a
# lost lap from a number nobody used -- "ask for the other side's enumeration,
# that is what it is for." THEIR ENUMERATION HAS BEEN SITTING IN EVERY INBOUND
# LAP SINCE ROUND 9 AND NOTHING HAS EVER READ IT. The advice was right and the
# tool never took it.
#
# WHAT IS CHECKABLE HERE AND WHAT IS NOT. The field is prose by design, and
# prose in it does real work: round-14 lap 8 says "**NOT held: your round-14
# lap 2**" in the same sentence shape as everything it DOES hold. An extractor
# that read lap numbers out of this field would read that one exactly
# backwards -- a pattern matching both branches, asserting nothing about
# either. So this refuses to derive WHICH laps they hold.
#
# It derives the one thing stated structurally: a HASH quoted against a lap of
# ours. That pair is checkable with no reading of intent at all, and it catches
# the §4a violation in the direction tools/sent-ledger.py cannot -- their file
# is the independent artifact, so it covers laps sent before SENT.tsv existed
# and would catch an edit WE made to a lap already delivered.
#
# Coverage is printed, never implied: most INBOUND-HELD lines quote no hash and
# are checked by nobody but a reader.

# A lap reference: round-NN-lap-LL, optionally .md, NOT followed by another
# dash or digit. The trailing guard is what stops
# `round-15-lap-10-protocol-v5-proposal.md` reading as lap 10 -- it is an
# ARTIFACT of that lap carrying its own different hash, and pairing the two
# manufactures a mismatch out of a correct record.
# Two spellings, because the peer uses both and the second was invisible.
# `round-16-lap-01.md` is the filename form. `round-16 lap 1` is the prose
# form their lap 3 used to confirm BOTH of our round-16 laps -- and this
# audit read that line and found nothing, which is the one case it exists
# for. Missing a claim is the safe direction and it is still a miss.
#
# What is NOT matched, deliberately: a bare `lap 1`. Their same line says
# "lap 1's draft (`7a5157a5572513ae`)" about a rig SCRIPT, and pairing that
# hash with lap 1 would invent a mismatch out of a correct record. The
# round number is what makes a reference unambiguous, so it is required.
LAP_TOKEN = re.compile(r"round-(\d+)[- ]lap[- ](\d+)(?![-\d])(?:\.md)?")
# Any other filename. It need not be recognised, only noticed: an unrecognised
# file between a lap and a hash means the hash is not that lap's.
FILE_TOKEN = re.compile(r"\S+\.(?:md|sh|py|txt|json|log|tsv)\b")
# A bare `lap N`, which is only ever resolved against a round established
# earlier in the same clause -- never on its own.
BARE_LAP = re.compile(r"\blap[- ](\d+)(?![-\d])")
HASH_TOKEN = re.compile(r"\b([0-9a-f]{16,64})\b")
# "git blob `<id>`" or "blob <id>": an object id, not a content hash.
GIT_OBJECT_PREFIX = re.compile(r"\bblob\s*`?$")
# Clause boundaries. Round-09 lap 6 puts a lap-1 hash three clauses after a
# lap-5 reference; pairing by proximity alone gets that exactly wrong.
BOUNDARY = re.compile(r"\.\s|;|\u2014|--|\bFor round\b|\bRound \d")


def held_claims(line):
    """(round, lap, hash) the line STATES -- never what it implies.

    Walks left to right. A lap file sets the subject; any other file, or a
    clause boundary, clears it; the first hash while a subject is set belongs
    to that lap and clears the subject, so no hash is attributed twice.
    """
    events = []
    lap_ends = {}
    for m in LAP_TOKEN.finditer(line):
        events.append((m.start(), 0, "lap", (int(m.group(1)), int(m.group(2)))))
        lap_ends[m.start()] = m.end()
    for m in BARE_LAP.finditer(line):
        events.append((m.start(), 0, "bare", int(m.group(1))))
    for m in FILE_TOKEN.finditer(line):
        stem = m.group(0).split("/")[-1]
        if not LAP_TOKEN.fullmatch(stem):
            events.append((m.start(), 1, "file", None))
    for m in HASH_TOKEN.finditer(line):
        # A git object id names the same bytes and is not their sha256. Our
        # round 21 lap 3 quotes both, blob first: "…/round-21-lap-02.md — git
        # blob `e65abbd4…`, sha256 `f6fbc01f…`". Pairing the blob id with the
        # lap reports a mismatch on a correct record, so it is skipped and the
        # sha256 after it is the one read.
        if GIT_OBJECT_PREFIX.search(line[:m.start()]):
            continue
        events.append((m.start(), 2, "hash", m.group(1)))
    for m in BOUNDARY.finditer(line):
        events.append((m.start(), 3, "bound", m.group(0)))
    events.sort()

    out, subject, round_ctx, subject_end = [], None, None, None
    for pos, _, kind, val in events:
        if kind == "lap":
            subject, round_ctx = val, val[0]
            subject_end = lap_ends[pos]
        elif (kind == "bound" and val in ("\u2014", "--") and subject is not None
              and subject_end is not None and not line[subject_end:pos].strip("` ")):
            # A DASH STRAIGHT AFTER THE LAP'S OWN NAME INTRODUCES THAT LAP, it
            # does not end the clause. Platterpus's round 25 lap 2 writes
            # "`round-25-lap-01.md` — `OPEN`, sha256 `78485c98…`", as their
            # round 14 laps 10 and 18 did, and so do four laps of ours (rounds
            # 21, 22, 24 and 25, lap 3 each). Treating that dash as a boundary
            # cleared the subject before the hash arrived, so none of those
            # hashes were read. Found in round 25 while filing their lap 2. Only a
            # dash with nothing but backticks and spaces between it and the
            # name is exempt, and only a dash: a full stop straight after a lap's
            # name still ends the clause, as in our own "filed byte-exact as
            # `…/round-25-lap-02.md`. We also hold your standing status
            # (sha256 …)". Round 16's "rig scripts -- lap 1's draft" still ends
            # its clause.
            subject_end = None
        elif kind == "bare":
            # A bare `lap N` inherits the round ONLY from a fully qualified
            # reference earlier in the same clause. Their lap 5 writes "your
            # round-16 lap 1 (...), lap 2 (...), lap 4 (...)" and without this
            # two of the three confirmations are invisible.
            subject = (round_ctx, val) if round_ctx is not None else None
        elif kind in ("file", "bound"):
            subject, subject_end = None, None
            # THE ROUND CONTEXT DIES AT THE BOUNDARY TOO, and that is the whole
            # safety of this. The same INBOUND-HELD line continues "...and both
            # rig scripts -- lap 1's draft (`7a5157a5572513ae`) and lap 2's
            # (`615243361882b881`)", which are hashes of a SCRIPT. Carrying the
            # round past the em dash would pair both with laps 1 and 2 and
            # report two mismatches on a correct record.
            round_ctx = None
        elif kind == "hash" and subject:
            out.append((subject[0], subject[1], val))
            subject, subject_end = None, None
    return out


def held_lines(text):
    """Every INBOUND-HELD declaration, fenced quotations excluded.

    Round-09 lap 8 quotes our header inside a fence at column 0, which the
    protocol's column-0 rule cannot tell from a declaration. release-gate.py
    already strips fences; this borrows its stripper rather than growing a
    second one that could disagree with it.
    """
    return [ln for ln in rg.strip_fences(text).splitlines()
            if ln.startswith("HANDSHAKE-INBOUND-HELD:")]


def audit_held_inbound():
    """The mirror: every hash WE quoted for one of THEIR laps, re-checked.

    ROUND 16 LAP 5 §A IS WHY. Platterpus edited a sent lap twice, and the thing
    that caught it was OUR enumeration of what we hold -- their own record
    could not see it, because a side that edits a file has no copy of what it
    used to be. That is symmetric and we had only built the half that watches
    them: nothing checked that OUR copies of THEIR laps still hash to what we
    said they did.

    Derived, not stored. Our own laps' HANDSHAKE-INBOUND-HELD already quote
    those hashes -- a sent lap is immutable, so each is a fixed claim about an
    inbound file made at a moment we cannot revise. A second hand-maintained
    map would be a record that can drift from the one already in the laps.
    """
    ours = sorted(p for p in HS.glob("round-*-lap-*.md"))
    checked = fails = 0
    for p in ours:
        for ln in held_lines(p.read_text(encoding="utf-8", errors="replace")):
            for r, lap, h in held_claims(ln):
                tgt = HS / "inbound" / f"round-{r:02d}-lap-{lap:02d}.md"
                if not tgt.exists():
                    continue          # we may cite a lap we never filed; §D's job
                checked += 1
                real = hashlib.sha256(tgt.read_bytes()).hexdigest()
                if not real.startswith(h):
                    fails += 1
                    note("FAIL", "held-in/mismatch",
                         f"our {p.name} says their round {r} lap {lap} hashes "
                         f"{h[:16]}\u2026; our copy now hashes {real[:16]}\u2026",
                         fix="OUR held copy has changed since we vouched for "
                             "it. Restore it from the commit that filed it. An "
                             "inbound lap is evidence and we may not edit it "
                             "any more than they may edit a sent one.",
                         artifact=str(tgt.relative_to(ROOT)))
                else:
                    note("OK", "held-in/verified",
                         f"their round {r} lap {lap} still hashes {h[:16]}"
                         f"\u2026 as our {p.name} vouched")
    note("INFO", "held-in/coverage",
         f"{checked} hash(es) we published about THEIR laps, re-checked "
         f"against our filed copies. This is the direction their lap 5 §A "
         f"proves is needed: a side that edits a file cannot detect it, and "
         f"only the other side's record can.")
    return fails


# A lap of OURS that was marked released, then returned to held and revised
# before the operator passed it on, under a recorded K1 override. The peer may
# answer the first version, so their quote is a true claim about a file this
# tree no longer holds. Each entry names the commit whose copy the quote must
# match, and is CHECKED against it, not excused: the old copy must hash to the
# quote, and the current file must declare a K1 override. Round 27 lap 1 is
# the first: marked released at 87facd5, released again at 3a5cfc0, and
# Platterpus's lap 2 holds the first version.
REVISED_UNDER_OVERRIDE = {
    ("round-27-lap-01.md", "f44de6483a8057a1"): "87facd5",
}

OVERRIDE_K1 = re.compile(r"^HANDSHAKE-OVERRIDE:.*\bK1\b", re.M)


def revised_under_override(tgt, h):
    """None when (tgt, h) is not listed; else (ok, detail)."""
    commit = REVISED_UNDER_OVERRIDE.get((tgt.name, h[:16]))
    if commit is None:
        return None
    rel = tgt.relative_to(ROOT).as_posix()
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{rel}"],
                       capture_output=True, timeout=GIT_TIMEOUT)
    if r.returncode != 0:
        return False, f"git show {commit}:{rel} failed, so the listed copy " \
                      f"cannot be checked"
    old = hashlib.sha256(r.stdout).hexdigest()
    if not old.startswith(h):
        return False, f"the copy at {commit} hashes {old[:16]}\u2026, not the quote"
    text = rg.strip_fences(tgt.read_text(encoding="utf-8", errors="replace"))
    if not OVERRIDE_K1.search(text):
        return False, f"{tgt.name} declares no K1 override, so the revision " \
                      f"is an edit of a sent lap"
    return True, f"the version at {commit}, revised under the K1 override " \
                 f"its HANDSHAKE-OVERRIDE declares"


def audit_held():
    """Check every hash the peer has quoted back at us against our own files."""
    inbound = sorted((HS / "inbound").glob("round-*.md"))
    lines = checked = 0
    fails = 0
    for p in inbound:
        for ln in held_lines(p.read_text(encoding="utf-8", errors="replace")):
            lines += 1
            for r, lap, h in held_claims(ln):
                checked += 1
                tgt = HS / f"round-{r:02d}-lap-{lap:02d}.md"
                if not tgt.exists():
                    fails += 1
                    note("FAIL", "held/absent",
                         f"{p.name} states it holds our round {r} lap {lap}, "
                         f"and {tgt.relative_to(ROOT)} is not in this tree",
                         fix="Either the lap was renamed or deleted here -- a "
                             "sent lap may be neither -- or they transcribed "
                             "the number wrongly. Their file is evidence; "
                             "restore ours from git before answering.",
                         artifact=str(p.relative_to(ROOT)))
                    continue
                real = hashlib.sha256(tgt.read_bytes()).hexdigest()
                rev = None if real.startswith(h) else revised_under_override(tgt, h)
                if rev and rev[0]:
                    note("OK", "held/revised",
                         f"{p.name} holds our round {r} lap {lap} at "
                         f"{h[:16]}\u2026 \u2014 {rev[1]}")
                elif rev:
                    fails += 1
                    note("FAIL", "held/revised",
                         f"{p.name} quotes {h[:16]}\u2026 for our round {r} "
                         f"lap {lap}, listed as revised under an override, "
                         f"and {rev[1]}",
                         artifact=str(tgt.relative_to(ROOT)))
                elif not real.startswith(h):
                    fails += 1
                    note("FAIL", "held/mismatch",
                         f"{p.name} quotes {h[:16]}\u2026 for our round {r} "
                         f"lap {lap}; that file now hashes {real[:16]}\u2026",
                         fix="One side has edited a sent lap (PROTOCOL \u00a74a). "
                             "Ours is the copy to check first: git log the lap "
                             "file. The remedy is a new lap saying so, never a "
                             "revision.",
                         artifact=str(tgt.relative_to(ROOT)))
                else:
                    note("OK", "held/verified",
                         f"{p.name} holds our round {r} lap {lap} at "
                         f"{h[:16]}\u2026 \u2014 byte-identical here")

    note("INFO", "held/coverage",
         f"{lines} INBOUND-HELD line(s) across {len(inbound)} inbound lap(s); "
         f"{checked} carried a hash against a lap of ours and were checked. "
         f"The rest name laps in prose only and NOTHING VERIFIES THEM \u2014 the "
         f"field is deliberately prose, and 'NOT held: your lap 2' is a "
         f"sentence no extractor should be trusted to read.")
    return fails


def audit_gaps():
    """Per round, which lap numbers are absent from what THIS side holds.

    WHAT IT CANNOT TELL YOU, and the distinction is the whole point: a gap is
    either a lap that exists and never reached us, or a number nobody ever
    used. **Nothing on one side can tell those apart** -- it needs the other
    side's enumeration, which is exactly why OWNERSHIP.md §6 makes every lap
    declare the record it hashed.

    So this prints gaps and refuses to call them losses."""
    import collections, re as _re
    have = collections.defaultdict(dict)
    # HELD BUT NOT A CONFORMING LAP. §5a's exactly-once test needs ROUND, LAP
    # and FROM, and HANDSHAKE-FROM did not exist for the first laps of round 7.
    # Those files are ON DISK. Counting them as "absent from our holdings" --
    # which this report did until round 16 -- invites the one action that
    # cannot help: asking the peer to re-send a file we already have. It is the
    # "did not happen" versus "happened and found nothing" confusion, inside
    # the report whose closing paragraph is about exactly that.
    unconforming = collections.defaultdict(dict)
    for p in rdg.candidates():
        text = p.read_bytes().decode("utf-8", errors="replace")
        q = rdg.is_a_lap(text)
        if q:
            have[int(q[0])].setdefault(int(q[1]), []).append(q[2])
            continue
        m = _re.match(r"round-(\d+)-lap-(\d+)\.md$", p.name)
        if m:
            missing = [f for f, rx in (("ROUND", rdg.ROUND_RE),
                                       ("LAP", rdg.LAP_RE), ("FROM", rdg.FROM_RE))
                       if len(rx.findall(rdg.strip_fences(text))) != 1]
            unconforming[int(m.group(1))][int(m.group(2))] = ",".join(missing)

    total = held_unconforming = 0
    print(f"{'round':>5}  {'laps held':<44}  no file at all")
    for r in sorted(set(have) | set(unconforming)):
        laps = sorted(have[r])
        top = max(laps + list(unconforming.get(r, {})) or [0])
        # A number is only ABSENT if no file carries it. A file that is held
        # but does not declare the three §5a fields is held.
        missing = [n for n in range(1, top + 1)
                   if n not in have[r] and n not in unconforming.get(r, {})]
        total += len(missing)
        held_unconforming += len(unconforming.get(r, {}))
        shown = " ".join(f"{n}{'*' if len(have[r][n]) > 1 else ''}" for n in laps)
        for n in sorted(unconforming.get(r, {})):
            shown += f" {n}\u00b0"
        print(f"{r:>5}  {shown:<44}  "
              f"{'none' if not missing else ', '.join(map(str, missing))}")
    if held_unconforming:
        print(f"\n\u00b0 {held_unconforming} file(s) HELD but not conforming laps "
              f"under \u00a75a's exactly-once test -- they predate a wire field "
              f"and\n  cannot be counted for a digest. They are on disk; do NOT "
              f"ask for them again:")
        for r in sorted(unconforming):
            for n in sorted(unconforming[r]):
                print(f"      round-{r:02d}-lap-{n:02d}.md  missing: "
                      f"{unconforming[r][n]}")
    print("\n* two files claim that lap number, one from each side -- legal "
          "under \u00a75a's (lap, FROM) key, unresolvable under \u00a72's state rule")
    print(f"{total} absent number(s) across all rounds. AN ABSENCE IS NOT A LOSS: "
          "it is a lap that never reached us OR a number nobody used, and no "
          "check on one side can tell those apart. Ask for the other side's "
          "enumeration -- that is what it is for.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lap", nargs="*", help="lap file(s) to check")
    ap.add_argument("--all", action="store_true",
                    help="every lap in the record, ours and theirs")
    ap.add_argument("--gaps", action="store_true",
                    help="per round, which lap numbers are absent from what we hold")
    ap.add_argument("--held", action="store_true",
                    help="check every hash the peer has quoted back at us "
                         "against our own lap files")
    args = ap.parse_args()

    if args.gaps:
        return audit_gaps()

    if args.held:
        audit_held()
        audit_held_inbound()
        paths = []

    paths = [pathlib.Path(p) for p in args.lap]
    if args.all:
        paths = sorted(rdg.candidates())
    if not paths and not args.held:
        ap.error("give a lap file, or --all")

    for p in paths:
        if not p.exists():
            note("FAIL", "input/missing", f"{p} does not exist")
            continue
        FINDINGS.append(("----", "", f"=== {p} ===", None, None))
        check_lap(p)

    fails = 0
    for level, cat, msg, fix, artifact in FINDINGS:
        if level == "----":
            print(f"\n{msg}")
            continue
        line = f"{level:<5} {cat:<20} {msg}"
        if artifact:
            line += f"  [{artifact}]"
        print(line)
        if fix:
            print(f"{'':<5} {'':<20} FIX: {fix}")
        if level == "FAIL":
            fails += 1

    # NAME THE POPULATION. With --held and no lap argument this printed
    # "0 lap(s) checked, 0 FAIL" after re-checking over a hundred hashes, a
    # clean summary that reads as having checked nothing -- the shape
    # Platterpus's round 28 lap 2 S20 named. The held checks are counted in
    # their own words, and a --held run that found none to check says so.
    summary = f"{len(paths)} lap(s) checked"
    if args.held:
        held = sum(1 for level, cat, *_ in FINDINGS
                   if cat.startswith("held") and level in ("OK", "FAIL"))
        summary += (f", {held} held hash(es) re-checked" if held else
                    ", NO held hashes found to re-check")
    print(f"\n{summary}, {fails} FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
