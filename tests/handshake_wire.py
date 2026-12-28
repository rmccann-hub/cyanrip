#!/usr/bin/env python3
"""Every handshake lap is well-formed enough for the other side's gate.

Not whether a round is closed -- an open round is the normal state and must
never fail a build. Only whether the files we SEND carry the fields the shared
protocol requires, because that is the failure that already happened: round-8
laps 1 and 3 went to Platterpus missing three required headers, and this
repository's whole suite was green at the time.

The requirement is PROTOCOL.md C9: a round >= 8 file missing any of FROM /
APP-VERSION / RIPPER-VERSION / PIN must be refused by the receiving gate,
naming the field. So a file like that is not a lap; it is a bounced message we
have not noticed bouncing.

It imports release-gate.py's own loader rather than re-parsing the headers.
Two readers of one record that can disagree is the defect both gates exist to
prevent, and a second copy of the parsing rules is how they come to disagree.
"""

import importlib.util
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()

spec = importlib.util.spec_from_file_location("relgate", root / "tools" / "release-gate.py")
relgate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(relgate)

# Files that went out malformed and CANNOT be corrected, because the
# correspondence is append-only and editing a sent lap falsifies the record.
# They are named individually rather than waved through by round number, so
# adding to this set is a visible act -- and every addition is an admission
# that another malformed file reached the other side.
#
# Both of these are round-8 laps sent on 2026-08-10 missing three required v2
# headers. `round-08-lap-05.md` withdraws that round and says so on the record.
SENT_MALFORMED = {
    "round-08-lap-01.md",
    "round-08-lap-03.md",
}

fails = 0
laps = relgate.load_rounds(root / "docs" / "handshake", every_lap=True)

# The declared protocol version must never go BACKWARDS.
#
# Round 8 lap 1 declared `HANDSHAKE-PROTOCOL: 1` when every round-7 lap had
# declared 2, and it propagated through eight laps before anyone noticed --
# found 2026-08-15 while reading Platterpus's own laps, all of which declare 2.
# Nothing caught it: the gate accepts anything <= the version it implements, so
# under-declaring is silently valid, and PROTOCOL.md's own example says 2.
#
# It matters because the version selects which rules the RECEIVING gate
# applies. Declaring an older protocol than the spec both sides implement asks
# the peer to grade our file by rules we are not following, and the failure is
# invisible from the sending side by construction -- exactly what the
# HANDSHAKE-INBOUND-HELD: proposal exists to surface.
# All eight round-8 laps carry the regression and all eight were SENT, so they
# cannot be corrected -- editing a sent lap falsifies the record. Named
# individually rather than waved through by round number, so adding to this set
# stays a visible act and each entry is an admission that another under-declared
# file reached the other side. Lap 17 declares 2 and is deliberately absent.
SENT_UNDER_DECLARED = {
    "round-08-lap-01.md", "round-08-lap-03.md", "round-08-lap-05.md",
    "round-08-lap-07.md", "round-08-lap-09.md", "round-08-lap-11.md",
    "round-08-lap-13.md", "round-08-lap-15.md",
}

prev_max = 0
for lap in sorted(laps, key=lambda l: (l.number or 0, l.lap or 0)):
    if lap.protocol is None:
        continue
    if int(lap.protocol) < prev_max:
        if lap.path.name in SENT_UNDER_DECLARED:
            print(f"known-bad (sent, cannot be edited): {lap.path.name} -- "
                  f"declares HANDSHAKE-PROTOCOL: {lap.protocol}, "
                  f"{prev_max} was already declared")
        else:
            print(f"FAIL: {lap.path.name} declares HANDSHAKE-PROTOCOL: "
                  f"{lap.protocol} after an earlier lap declared {prev_max} -- "
                  "the declared protocol must never go backwards")
            fails += 1
    prev_max = max(prev_max, int(lap.protocol))
if not laps:
    print("FAIL: no handshake laps found at all -- an empty record is not a pass")
    sys.exit(1)

for lap in sorted(laps, key=lambda l: (l.number or 0, l.lap or 0)):
    missing = lap.missing_wire_header()
    if not missing:
        continue
    if lap.path.name in SENT_MALFORMED:
        print(f"known-bad (sent, cannot be edited): {lap.path.name} "
              f"-- missing {', '.join(missing)}")
        continue
    print(f"FAIL: {lap.path.name} is missing {', '.join(missing)} -- "
          "PROTOCOL.md C9 tells the receiving gate to refuse this file")
    fails += 1

# --- v4 §3a and v8 §5a (C47): every lap of ours carries its v4 fields --------
#
# Found 2026-12-03 from Platterpus's round 44 lap 6 S6. Our lap 5 went out
# with the name of HANDSHAKE-INBOUND-OBSERVED overwritten: its value was a
# placeholder, OBSERVED, filled by a plain text replace that matched the field
# name too. Their gate refused the lap on C47 and so did ours, and the suite
# passed, because the loop above checks only v2's wire fields and nothing
# checked any lap's v4 ones. The check, added then, found four sent laps of
# round 14 missing addressing fields as well, unrecorded until now. A sent lap
# cannot be edited, so each is pinned by the sha256 of the bytes that left;
# an edited copy no longer matches its pin and fails like any other.
SENT_WITHOUT_V4 = {
    "round-14-lap-03.md":
        "fe5234a09a36192414d5f2a9aa92b1eff4f83efacd34c7469b276856ba72a513",
    "round-14-lap-05.md":
        "1ff464b7d948322b090bff464b8415005df106555ee45c0fdf40a5651da03b4d",
    "round-14-lap-07.md":
        "8c3c44c4bbd626bd44ec5f530ec8f040a1345c4822c114902ffaad215ab95103",
    "round-14-lap-09.md":
        "68b0f0e16f258af9dfa8fd22e1e74b1e33cedffb3b5ab478b604c3b82d53f3c5",
    "round-44-lap-05.md":
        "37151937f26a22ddd0a5bb2acbd59aec3d80f0f98f332d9db579515861dad0b6",
}
import hashlib

v4_checked = 0
for lap in sorted(laps, key=lambda l: (l.number or 0, l.lap or 0)):
    if lap.peer_only:
        continue
    v4_checked += 1
    missing = lap.missing_v4()
    if not missing:
        continue
    pin = SENT_WITHOUT_V4.get(lap.path.name)
    if pin and hashlib.sha256(lap.path.read_bytes()).hexdigest() == pin:
        print(f"known-bad (sent, cannot be edited): {lap.path.name} "
              f"-- missing {', '.join(missing)}")
        continue
    print(f"FAIL: {lap.path.name} is missing {', '.join(missing)} -- "
          "a gate refuses this file (v4 §3a, v8 §5a, C47)")
    fails += 1
# Silence is not success: the loop must have read the laps it claims to.
if v4_checked < 100:
    print(f"FAIL: the v4 field check read only {v4_checked} laps of ours")
    fails += 1

# --- R6, the pre-commit: every lap of ours and every lap we hold ------------
#
# PROTOCOL.md §6a-bis R6, read as both sides agreed it in round 29. Our round 29
# lap 1 S25 said our gate would enforce it, and nothing did: our round 30 lap 9
# went out OPEN with no pre-commit, and Platterpus's check refused it while ours
# passed it. A sent lap is evidence and cannot be edited, so it is named here
# by its sha256 -- the bytes that left -- and a lap of ours carries the missing
# pre-commit. An edited copy no longer matches the pin and fails like any other.
SENT_WITHOUT_PRECOMMIT = {
    "round-30-lap-09.md":
        "be2f763b63ef77b6989bedcaebd2e70b0d08c9754af2f2408ebe0418293cce03",
}
import hashlib

hs = root / "docs" / "handshake"
for path in sorted(list(hs.glob("round-*-lap-*.md")) +
                   list((hs / "inbound").glob("round-*-lap-*.md"))):
    reason = relgate.precommit_refusal(path.read_text(encoding="utf-8"))
    if not reason:
        continue
    name = path.relative_to(hs).as_posix()
    pin = SENT_WITHOUT_PRECOMMIT.get(name)
    if pin and hashlib.sha256(path.read_bytes()).hexdigest() == pin:
        print(f"known-bad (sent, cannot be edited): {name} -- {reason}")
        continue
    print(f"FAIL: {name}: {reason}")
    fails += 1

# --- C29 and C46: every file the gate refuses as a FILE --------------------
#
# Our round 32 lap 5 went out with `HANDSHAKE-NEXT-LAP: 6 (yours), declaring
# protocol 8 (S8): ...`, which C46 refuses, and this suite was green: nothing
# here asked the gate what it refused among OUR files. Platterpus's check
# refused it (their round 32 lap 6 S10). Since round 32 such a refusal no longer
# holds its round open (their S8), so an open round in the gate's output will
# not catch the next one either; this does. Theirs is checked too: a peer lap
# we file refused is a fact to state in our next lap, not to find later.
#
# A sent lap cannot be edited, so each is pinned by the sha256 of the bytes that
# left and by the one row it breaks. A pinned file refused under another row,
# or edited, fails; and a pinned file the gate stops refusing fails, because
# that is the gate regressing, not the file improving.
SENT_REFUSED_AS_FILE = {
    "round-32-lap-05.md":
        ("7952b240830441dd9dc925238533fbae980b0cb808e048d3faa1f5f00ab889e7", "C46"),
    "inbound/round-32-lap-04.md":
        ("93a085f123b9867ede857bf814f789b1cc17169f936a48f23e178235eec4b4be", "C29"),
}
refused = {}
for lap in relgate.load_rounds(hs, every_lap=True):
    refused.update(lap.refused_files)
for name, reasons in sorted(refused.items()):
    pin = SENT_REFUSED_AS_FILE.get(name)
    if (pin and hashlib.sha256((hs / name).read_bytes()).hexdigest() == pin[0]
            and all(pin[1] in r for r in reasons)):
        print(f"known-bad (sent, cannot be edited): {name} -- {'; '.join(reasons)}")
        continue
    print(f"FAIL: {name} is refused as a file: {'; '.join(reasons)}")
    fails += 1
for name in sorted(set(SENT_REFUSED_AS_FILE) - set(refused)):
    print(f"FAIL: {name} is pinned as refused under "
          f"{SENT_REFUSED_AS_FILE[name][1]} and the gate no longer refuses it")
    fails += 1

# And the rule itself, on laps built to sit on each side of each half of it, so
# a check that refuses everything or nothing fails here rather than passing on
# a record that happens to hold one bad lap.
def _r6_lap(rnd, lap, verdict, body):
    return (f"HANDSHAKE-PROTOCOL: 6\nHANDSHAKE-ROUND: {rnd}\nHANDSHAKE-LAP: {lap}\n"
            f"HANDSHAKE-VERDICT: {verdict}\n\nLSL: 4\n\n{body}\n")

_WILL = ("S9 WILL: Our next lap is `GO` unless the run fails.\n  owner: us\n"
         "  when: our next lap\n  verdict: GO\n  unless: the run fails\n")
for label, text, refused in (
    ("an OPEN lap 5 with no pre-commit", _r6_lap(30, 5, "OPEN", "S1 NOTE: nothing."), True),
    ("a prose pre-commit", _r6_lap(30, 5, "OPEN",
        "S1 NOTE: Our next lap is `GO` unless the run fails."), False),
    ("a structured WILL", _r6_lap(30, 9, "HOLD", _WILL), False),
    ("a GO lap, exempt", _r6_lap(30, 9, "GO", "S1 NOTE: nothing."), False),
    ("round 28, before the rule was held", _r6_lap(28, 9, "OPEN", "S1 NOTE: x."), False),
    ("lap 4, before the rule applies", _r6_lap(30, 4, "OPEN", "S1 NOTE: x."), False),
    ("our lap named by number", _r6_lap(30, 5, "OPEN",
        "S1 NOTE: Our lap 15 is `GO` unless the run fails."), True),
    ("a WILL whose when: names our lap 15",
        _r6_lap(30, 5, "OPEN", _WILL.replace("our next lap", "our lap 15")), True),
    ("only a quotation of another lap's pre-commit", _r6_lap(30, 5, "OPEN",
        'S1 NOTE: Your lap 4 said "our next lap is `GO` unless X".'), True),
    ("a peer's lap number inside the event", _r6_lap(30, 5, "OPEN",
        "S1 NOTE: Our first lap after we receive your lap 10 is `GO` unless "
        "it finds a defect."), False),
    ("a version string in the subject", _r6_lap(30, 5, "OPEN",
        "S1 NOTE: Our next lap after v0.6.66 ships is `GO` unless it fails."), False),
):
    got = relgate.precommit_refusal(text) is not None
    if got != refused:
        print(f"FAIL: R6 on {label}: refused={got}, should be {refused}")
        fails += 1
    else:
        print(f"ok   R6 on {label}: {'refused' if refused else 'passes'}")

# --- the envelope's artifact-provenance refusal ---------------------------
#
# make-envelope.py had no test at all until round 13, and it shipped the defect
# that proves it needed one: lap 1 went out with five artifacts whose banners
# said `platterpus-fork-g673a57b` inside a lap that named `g9f8592e` and
# `g6fbc41d` and never mentioned 673a57b. Platterpus found it by checking
# provenance where it is derivable -- the artifact's own content -- rather than
# from the covering message.
#
# Driven as a subprocess against files built here, so it exercises the real
# tool and not a reimplementation of its rule. Both refusals must fire and the
# clean case must still be accepted; a check that only proves the refusals
# would pass with the tool refusing everything.
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "make-envelope.py"

LAP_STUB = """HANDSHAKE-PROTOCOL: 4
HANDSHAKE-ROUND: 99
HANDSHAKE-LAP: 1
HANDSHAKE-FROM: cyanrip-fork

Body naming build platterpus-fork-g%s and nothing else.
"""


def _envelope(tmp, lap_sha, artifact_shas):
    lap = tmp / "round-99-lap-01.md"
    lap.write_text(LAP_STUB % lap_sha, encoding="utf-8")
    parts = []
    for i, sha in enumerate(artifact_shas):
        a = tmp / f"artifact{i}.log"
        a.write_text(f"cyanrip 0.0.0 (platterpus-fork-g{sha})\nbody\n",
                     encoding="utf-8")
        parts.append(str(a))
    r = subprocess.run(
        [sys.executable, str(TOOL), str(tmp / "out.md"), "--lap", str(lap)]
        + parts, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr)


with tempfile.TemporaryDirectory() as td:
    tmp = Path(td)

    # 1. The exact round-13 mistake: artifacts agree with each other and the
    #    lap names a different build.
    rc, out = _envelope(tmp, "9f8592e", ["673a57b", "673a57b"])
    if rc == 0:
        print("FAIL: make-envelope.py accepted a bundle whose artifacts all "
              "assert a build the lap never names -- this is round 13 lap 1's "
              "own defect and it must not be emittable")
        fails += 1
    elif "never names it" not in out:
        print(f"FAIL: make-envelope.py refused for the wrong reason: {out!r}")
        fails += 1

    # 2. A mixed bundle -- one artifact regenerated, one not.
    rc, out = _envelope(tmp, "673a57b", ["673a57b", "24de9b4"])
    if rc == 0:
        print("FAIL: make-envelope.py accepted a bundle whose artifacts "
              "assert two different builds")
        fails += 1
    elif "different builds" not in out:
        print(f"FAIL: mixed bundle refused for the wrong reason: {out!r}")
        fails += 1

    # 3. And it must still emit the correct case, or the two above prove only
    #    that the tool refuses everything.
    rc, out = _envelope(tmp, "673a57b", ["673a57b", "673a57b"])
    if rc != 0:
        print(f"FAIL: make-envelope.py refused a correct bundle: {out!r}")
        fails += 1

# ---------------------------------------------------------------------------
# A pin field must name the repository it claims to.
#
# THE DEFECT, and we shipped it first. `HANDSHAKE-OUR-PIN` and
# `HANDSHAKE-PEER-PIN` exist so a closed round records WHICH TWO PROGRAMS
# agreed (PROTOCOL.md line 361). Ours declared `HANDSHAKE-PEER-PIN: ddf7ac3` --
# a CYANRIP commit, our own `0.9.4-rc1+platterpus.5` -- as Platterpus's pin, in
# round-11 lap 3, round-12 lap 3 and round-13 laps 3, 6 and 8. Two of those are
# the laps that CLOSED rounds 11 and 13. The same shape appears in round 7 with
# `9048082` and `104f6d4`.
#
# It then propagated: Platterpus transcribed it back as their own
# `HANDSHAKE-OUR-PIN`, correctly following the protocol's instruction to
# transcribe what the peer declared, and it has stood in nine of their laps
# from round-13 lap 2 to round-14 lap 13 while their APP-VERSION prose named a
# real Platterpus SHA (`0.6.23 (722e24f)`) a few lines above it.
#
# NEITHER GATE COULD CATCH IT, because neither side can resolve the other's
# SHAs -- which is exactly why the check has to be local and about our own
# half: each side can verify that its OWN pin resolves here and that the PEER's
# does not. Cheap, offline, and it would have fired on the first occurrence.
#
# WHAT THIS CANNOT DO, said rather than implied: a 7-hex prefix could collide
# across two repositories, so a "resolves here" is evidence and not proof. The
# subject line is printed so a human can tell a collision from a mistake. And
# an absent object is not proof either -- it only means this clone does not
# have it.


def _resolves_here(sha):
    """The commit subject if this repository has it, else None."""
    r = subprocess.run(["git", "-C", str(root), "log", "--format=%s", "-1",
                        sha + "^{commit}"], capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip() if r.returncode == 0 else None


# Sent and therefore uncorrectable, exactly like SENT_MALFORMED above. Named
# individually so that adding one is a visible act, and each is an admission
# that a lap went out naming the wrong repository's commit.
SENT_WRONG_PEER_PIN = {
    "round-07-lap-30.md", "round-07-lap-32.md", "round-07-lap-33.md",
    "round-07-lap-36.md", "round-07-lap-38.md", "round-07-lap-39.md",
    "round-11-lap-03.md", "round-12-lap-03.md", "round-13-lap-03.md",
    "round-13-lap-06.md", "round-13-lap-08.md",
}

_git_ok = subprocess.run(["git", "-C", str(root), "rev-parse", "--git-dir"],
                         capture_output=True, text=True, encoding="utf-8").returncode == 0
if not _git_ok:
    print("pin-repository check SKIPPED: not a git checkout "
          "(this is a gap, not a pass)")
else:
    # The checker must be able to tell the two cases apart, or every assertion
    # below passes for the wrong reason. `ddf7ac3` is ours; `722e24f` is the
    # Platterpus SHA their own round-13 laps print in APP-VERSION.
    if _resolves_here("ddf7ac3") is None:
        print("FAIL: the pin resolver cannot find a commit known to be ours "
              "-- every check below would pass vacuously")
        fails += 1
    if _resolves_here("722e24f") is not None:
        print("FAIL: the pin resolver claims a Platterpus SHA is ours")
        fails += 1

    for lap in laps:
        text = lap.path.read_text(encoding="utf-8")
        ours = relgate.OUR_PIN_RE.search(text)
        theirs = relgate.PEER_PIN_RE.search(text)

        if ours and not ours.group(1).startswith("<"):
            if _resolves_here(ours.group(1)) is None:
                print(f"FAIL: {lap.path.name} declares HANDSHAKE-OUR-PIN "
                      f"{ours.group(1)}, which is not a commit in this "
                      f"repository")
                fails += 1

        if theirs and not theirs.group(1).startswith("<"):
            subject = _resolves_here(theirs.group(1))
            if subject is not None:
                msg = (f"{lap.path.name} declares HANDSHAKE-PEER-PIN "
                       f"{theirs.group(1)}, which is a commit in THIS "
                       f"repository: {subject!r}")
                if lap.path.name in SENT_WRONG_PEER_PIN:
                    print(f"known-bad (sent, cannot be edited): {msg}")
                else:
                    print(f"FAIL: {msg}")
                    fails += 1

# --- HANDSHAKE-READY-TO-READ: published is not sent (operator, 2026-09-13) -------
#
# Committing and pushing a lap makes it PUBLISHED. It becomes SENT only when the
# operator announces it, and §192 -- "never edit a file already sent" -- hinges
# on that word. The first version of our pull-transport rule said sent-means-
# pushed, which left no window at all: a defect found one second after `git
# push` had nowhere to go but a whole new lap.
#
# So the lap declares its own state and a reader never infers it:
#
#     HANDSHAKE-READY-TO-READ: no  -- published, NOT yet released for reading
#     HANDSHAKE-READY-TO-READ: yes -- operator (rmccann), 2026-09-13
#
# `no` is a legitimate transient state and this check does NOT require `yes`;
# requiring it would make committing a lap impossible before announcing it,
# which is the order the rule prescribes. What is checked is that the field is
# present and says one of the two things.
#
# BOUNDARY, NOT AN ALLOWLIST. Every lap in the tree when the field was
# introduced predates it, and a set naming them all would grow forever and rot.
#
# THE BOUNDARY IS ROUND 19 ENTIRE, MATCHING PLATTERPUS. We first set it at
# (19, 2) so our own already-published lap 1 fell in the gap. Theirs grandfathers
# rounds 1-18 and binds from 19, and two boundaries one lap apart is exactly the
# silent drift this field exists to stop -- our lap 1 would have read as
# conforming here and as not-released there. Moving the tuple is a visible act.
#
# THE TOKEN IS THEIRS, AND SO IS THE CONCEPT. We minted HANDSHAKE-ANNOUNCED for
# the same thing on the same day. Nothing of ours that had been SENT carried it,
# so switching cost nothing -- and keeping it would have been the round-18 §B2
# defect (their SKIPPED/BLOCKED swapped against ours) recurring inside the
# mechanism built to prevent drift, one day later.
READY_FROM = (19, 1)
READY_RE = re.compile(r"(?m)^HANDSHAKE-READY-TO-READ:[ \t]*(yes|no)\b")

for lap in laps:
    text = lap.path.read_text(encoding="utf-8", errors="replace")
    rm = re.search(r"(?m)^HANDSHAKE-ROUND:[ \t]*(\d+)[ \t]*$", text)
    lm = re.search(r"(?m)^HANDSHAKE-LAP:[ \t]*(\d+)[ \t]*$", text)
    if not (rm and lm):
        continue                      # malformed identity is already reported above
    if (int(rm.group(1)), int(lm.group(1))) < READY_FROM:
        continue                      # predates the field
    if not READY_RE.search(text):
        print(f"FAIL: {lap.path.name} declares no HANDSHAKE-READY-TO-READ -- a "
              f"reader cannot tell whether this lap is published or SENT, and "
              f"§192's 'never edit a file already sent' hinges on exactly that")
        fails += 1

# --- `sent-by`: the line that sends a lap says on whose word ---------------
#
# Platterpus's name for it and its round 48 lap 6 S9: the day and our owner's
# own words, or their standing word by its date. Ours, laps 1 to 5 of round 48
# among them, said so already, and nothing asked it. Held from the lap that
# took the check; a sent lap is never edited.
SENT_BY_FROM = (48, 7)
SENT_BY = re.compile(r'(?m)^HANDSHAKE-READY-TO-READ:[ \t]*yes — (?:operator, \d{4}-\d\d-\d\d, "[^"\n]+"'
                     r"|[^\n]*\bstanding word of \d{4}-\d\d-\d\d\b)")
for said, sends in (('yes — operator, 2026-12-28, "send it"', True),
                    ("yes — released in the pull request that publishes it, under our owner's "
                     "standing word of 2026-11-03 for a lap that answers", True),
                    ("yes", False), ("yes — operator, 2026-12-28", False), ('yes — operator, "send it"', False),
                    ("yes — under our owner's standing word", False)):
    if bool(SENT_BY.search(f"HANDSHAKE-READY-TO-READ: {said}")) != sends:
        print(f"FAIL: sent-by takes {said!r} {'for no word' if sends else 'as a word'}")
        fails += 1
for lap in laps:
    text = lap.path.read_text(encoding="utf-8", errors="replace")
    place = tuple(int(m.group(1)) if (m := re.search(rf"(?m)^HANDSHAKE-{k}:[ \t]*(\d+)[ \t]*$", text)) else 0
                  for k in ("ROUND", "LAP"))
    if place >= SENT_BY_FROM and re.search(r"(?m)^HANDSHAKE-FROM:[ \t]*cyanrip-fork\b", text) \
            and (READY_RE.search(text) or [None, "no"])[1] == "yes" and not SENT_BY.search(text):
        print(f"FAIL: {lap.path.name} is sent and does not say on whose word: the day and the words, "
              "or the standing word by its date")
        fails += 1

# --- A header key the other side's gate can read, and our digest ----------
#
# Our round 38 lap 8 went out declaring `HANDSHAKE-ROUND-912eabfc5751adb2:`
# where `HANDSHAKE-ROUND-DIGEST:` belonged: the placeholder DIGEST was filled
# with the digest's value, and the fill hit the key as well as the value.
# Every check here passed it. The lap checker reads headers with an uppercase
# pattern, so it skipped the line without a word; the gate reads the digest
# only by its key, so the lap declared none, and C21 had nothing to compare.
# Platterpus found it filing the lap (their round 38 lap 9 S14), and their
# own first draft of that lap had the same slip.
#
# Two rules, each derived from the record rather than from a list of keys:
# a key is uppercase words joined by hyphens, as every key PROTOCOL.md names
# is and every key in either side's laps was until that one; and every lap of
# ours from round 9, when the digest came in, declares HANDSHAKE-ROUND-DIGEST
# exactly once outside a fence, as each one did until that one.
# A sent lap cannot be edited, so it is pinned by the sha256 of the bytes that
# left and by the rules it breaks; a pinned lap that stops breaking them fails.
_rd_spec = importlib.util.spec_from_file_location(
    "round_digest_wire", root / "tools" / "round-digest.py")
_rd = importlib.util.module_from_spec(_rd_spec)
_rd_spec.loader.exec_module(_rd)

KEY_DECL_RE = re.compile(r"^HANDSHAKE-(\S*?):")
KEY_SHAPE_RE = re.compile(r"[A-Z]+(?:-[A-Z]+)*")
DIGEST_DECL_RE = re.compile(r"^HANDSHAKE-ROUND-DIGEST:")
DIGEST_FROM_ROUND = 9


def key_refusals(text, ours):
    """What is wrong with a lap's header keys: the rules it breaks, by name."""
    lines = text.split("\n")
    fenced = _rd.fenced_lines(text)
    out = []
    for i, line in enumerate(lines):
        m = KEY_DECL_RE.match(line)
        if i in fenced or not m:
            continue
        if not KEY_SHAPE_RE.fullmatch(m.group(1)):
            out.append(f"key: line {i + 1} declares HANDSHAKE-{m.group(1)}, "
                       f"which is not uppercase words joined by hyphens, so no "
                       f"gate reads it")
    rnd = re.search(r"(?m)^HANDSHAKE-ROUND:[ \t]*(\d+)[ \t]*$", text)
    if ours and rnd and int(rnd.group(1)) >= DIGEST_FROM_ROUND:
        n = sum(1 for i, line in enumerate(lines)
                if i not in fenced and DIGEST_DECL_RE.match(line))
        if n != 1:
            out.append(f"digest: declares HANDSHAKE-ROUND-DIGEST {n} times, not "
                       f"once, as every lap of ours from round "
                       f"{DIGEST_FROM_ROUND} does")
    return out


SENT_MISKEYED = {
    "round-38-lap-08.md":
        ("d6aded669429f4b2821c88dbf77e3d0cd2d4b1e243de511635c06e3c392c0c88",
         {"key", "digest"}),
}
seen_miskeyed = set()
for path in sorted(list(hs.glob("round-*-lap-*.md")) +
                   list((hs / "inbound").glob("round-*-lap-*.md"))):
    name = path.relative_to(hs).as_posix()
    reasons = key_refusals(path.read_text(encoding="utf-8", errors="replace"),
                           ours=path.parent == hs)
    if not reasons:
        continue
    pin = SENT_MISKEYED.get(name)
    if (pin and hashlib.sha256(path.read_bytes()).hexdigest() == pin[0]
            and {r.split(":")[0] for r in reasons} == pin[1]):
        print(f"known-bad (sent, cannot be edited): {name} -- {'; '.join(reasons)}")
        seen_miskeyed.add(name)
        continue
    print(f"FAIL: {name}: {'; '.join(reasons)}")
    fails += 1
for name in sorted(set(SENT_MISKEYED) - seen_miskeyed):
    print(f"FAIL: {name} is pinned as mis-keyed and is no longer refused as "
          f"pinned: the check regressed or the sent file changed")
    fails += 1

# And the rules on laps built for each side of them, so a check that refuses
# everything or nothing fails here rather than passing on the record.
def _key_lap(rnd, headers):
    return (f"HANDSHAKE-PROTOCOL: 9\nHANDSHAKE-ROUND: {rnd}\nHANDSHAKE-LAP: 2\n"
            f"{headers}\nLSL: 4\n\nS1 NOTE: nothing.\n")

_DIGEST = "HANDSHAKE-ROUND-DIGEST: sha256/16 = `0123456789abcdef` over 1 lap(s)\n"
for label, text, ours, want in (
    ("our lap with its digest", _key_lap(38, _DIGEST), True, []),
    ("our lap, the digest's value in its key",
        _key_lap(38, _DIGEST.replace("DIGEST:", "0123456789abcdef:")), True,
        ["key", "digest"]),
    ("our lap with no digest", _key_lap(38, ""), True, ["digest"]),
    ("our lap with two digests", _key_lap(38, _DIGEST * 2), True, ["digest"]),
    ("our round 8 lap with no digest, before it came in", _key_lap(8, ""), True, []),
    ("their lap with no digest, which the protocol allows", _key_lap(38, ""),
        False, []),
    ("a lowercase key", _key_lap(38, _DIGEST + "HANDSHAKE-Verdict: OPEN\n"),
        True, ["key"]),
    ("a key with digits", _key_lap(38, _DIGEST + "HANDSHAKE-LAP2: 3\n"),
        True, ["key"]),
    ("a quoted mis-keyed line inside a fence",
        _key_lap(38, _DIGEST + "```\nHANDSHAKE-ROUND-abc: x\n```\n"), True, []),
    ("prose naming a key without a colon after it",
        _key_lap(38, _DIGEST + "HANDSHAKE-ROUND-DIGEST is the checksum.\n"),
        True, []),
):
    got = [r.split(":")[0] for r in key_refusals(text, ours)]
    if got != want:
        print(f"FAIL: header keys on {label}: refused {got}, should be {want}")
        fails += 1
    else:
        print(f"ok   header keys on {label}: {'refused ' + str(got) if got else 'passes'}")

# --- the shared files' versions, on our laps from round 41 ------------------
#
# OWNERSHIP.md §6a asks every lap for OWNERSHIP-VERSION and SEAM-RULES-VERSION.
# Ours left both out from round 37 lap 7 to round 40 lap 3 and no check asked,
# so from round 41 a lap of ours without each, once, is refused. The rule is
# seam-check.py's, imported, not a second reading of it.
_sc_spec = importlib.util.spec_from_file_location("sc_versions", root / "tools" / "seam-check.py")
_sc = importlib.util.module_from_spec(_sc_spec)
_sc_spec.loader.exec_module(_sc)
checked_versions = 0
for path in sorted(hs.glob("round-*-lap-*.md")):
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^HANDSHAKE-ROUND:\s*(\d+)", text, re.M)
    f = re.search(r"^HANDSHAKE-FROM:\s*(\S+)", text, re.M)
    if not m or not f or f.group(1) != "cyanrip-fork" or int(m.group(1)) < _sc.VERSION_HEADERS_FROM_ROUND:
        continue
    checked_versions += 1
    gone = _sc.missing_version_headers(text)
    if gone:
        print(f"FAIL: {path.name} does not declare {', '.join(gone)} exactly "
              f"once -- OWNERSHIP.md §6a")
        fails += 1
    lap_no = re.search(r"^HANDSHAKE-LAP:\s*(\d+)", text, re.M)
    proto = re.search(r"^HANDSHAKE-PROTOCOL:\s*(\d+)", text, re.M)
    if lap_no and (int(m.group(1)), int(lap_no.group(1))) >= _sc.VERSION_VALUES_FROM:
        named = _sc.protocol_versions(proto.group(1)) if proto else {}
        if not named:
            print(f"FAIL: {path.name} declares a protocol that names no "
                  f"versions, so its numbers cannot be checked")
            fails += 1
        for field, said, want in _sc.wrong_version_values(text, named):
            print(f"FAIL: {path.name} declares {field}: {said}, and its "
                  f"protocol names {want} -- OWNERSHIP.md §6a")
            fails += 1
if not checked_versions:
    print("FAIL: no lap of ours from round "
          f"{_sc.VERSION_HEADERS_FROM_ROUND} was found to check its versions")
    fails += 1
for label, text, want in (
    ("both, once", "SEAM-RULES-VERSION: 8\nOWNERSHIP-VERSION: 3\n", []),
    ("none", "LSL: 4\n", ["OWNERSHIP-VERSION", "SEAM-RULES-VERSION"]),
    ("ownership twice", "SEAM-RULES-VERSION: 8\nOWNERSHIP-VERSION: 3\nOWNERSHIP-VERSION: 3\n",
     ["OWNERSHIP-VERSION"]),
    ("indented, so not a header", "  SEAM-RULES-VERSION: 8\nOWNERSHIP-VERSION: 3\n",
     ["SEAM-RULES-VERSION"]),
):
    got = _sc.missing_version_headers(text)
    if got != want:
        print(f"FAIL: version headers on {label}: missing {got}, should be {want}")
        fails += 1
    else:
        print(f"ok   version headers on {label}: {'missing ' + str(got) if got else 'pass'}")

# And their values, from round 46 lap 3: the number the declared protocol
# names, read from PROTOCOL.md's own sentence (Platterpus's round 46 lap 4
# S14). v12 named 10 and 4 and v13 names 11 and 5, so a round 45 lap that
# declared 10 under protocol 12 after v13 had landed is right, as theirs were.
for proto, want in (("13", {"OWNERSHIP-VERSION": "5", "SEAM-RULES-VERSION": "11"}),
                    ("12", {"OWNERSHIP-VERSION": "4", "SEAM-RULES-VERSION": "10"}),
                    ("9", {})):
    got = _sc.protocol_versions(proto)
    if got != want:
        print(f"FAIL: protocol {proto} read as naming {got}, should be {want}")
        fails += 1
    else:
        print(f"ok   protocol {proto} names {got or 'no versions'}")
v13 = _sc.protocol_versions("13")
for label, text, want in (
    ("v13's own", "SEAM-RULES-VERSION: 11\nOWNERSHIP-VERSION: 5\n", []),
    ("v12's under 13", "SEAM-RULES-VERSION: 10\nOWNERSHIP-VERSION: 4\n",
     ["OWNERSHIP-VERSION", "SEAM-RULES-VERSION"]),
):
    got = [f for f, _, _ in _sc.wrong_version_values(text, v13)]
    if got != want:
        print(f"FAIL: version values {label}: flagged {got}, should be {want}")
        fails += 1
    else:
        print(f"ok   version values {label}: {'flagged ' + str(got) if got else 'pass'}")

# Every lap we hold, both sides', that declares a protocol naming versions is
# held to the versions that protocol names, as Platterpus's test holds theirs
# (their round 46 lap 6 S7). Two records fail it and stay as filed: each
# declared protocol 10, which names seam-rules.md v9, with SEAM-RULES-VERSION:
# 10, following the round seam-rules.md's history binds v10 from, not the
# protocol it declared (our round 46 lap 7 S5). A lap that newly fails, or a
# record that no longer does, fails here.
RECORDS_THAT_FAIL = {"round-44-lap-01.md", "inbound/round-44-lap-02.md"}
failing, named_laps = set(), 0
for path in sorted(hs.glob("round-*-lap-*.md")) + sorted((hs / "inbound").glob("round-*-lap-*.md")):
    text = path.read_text(encoding="utf-8", errors="replace")
    proto = re.search(r"^HANDSHAKE-PROTOCOL:\s*(\d+)", text, re.M)
    named = _sc.protocol_versions(proto.group(1)) if proto else {}
    if not named:
        continue
    named_laps += 1
    if _sc.wrong_version_values(text, named):
        failing.add(path.relative_to(hs).as_posix())
# 39 laps declared a protocol naming versions on 2026-12-17, and that number
# only grows; fewer means the sweep read less than it should.
if named_laps < 39:
    print(f"FAIL: only {named_laps} lap(s) declare a protocol naming versions; "
          f"39 did on 2026-12-17")
    fails += 1
for name in sorted(failing - RECORDS_THAT_FAIL):
    print(f"FAIL: {name} declares versions its protocol does not name")
    fails += 1
for name in sorted(RECORDS_THAT_FAIL - failing):
    print(f"FAIL: {name}, a record that fails the version rule, no longer does")
    fails += 1
if failing == RECORDS_THAT_FAIL and named_laps >= 39:
    print(f"ok   {named_laps} lap(s) declaring a protocol that names versions "
          f"hold to them, but the {len(RECORDS_THAT_FAIL)} records")

print(f"{len(laps)} lap(s) checked, {fails} malformed")
sys.exit(1 if fails else 0)
