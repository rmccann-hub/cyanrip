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

"""Decide whether this tree may be released, and say why not when it may not.

The rule has existed in prose since r1 -- "no release and no pin switch while a
handshake round is open" -- and until now nothing executed it. Prose that
nothing executes is a rule only for as long as somebody remembers it. **From
protocol 8 that rule is retired** (§6b, E1): `--release-gate` prints every open
round and permits, and refuses only on a fault in the record; the suite on the
release commit from a clean checkout is what refuses a release.

Platterpus found the specific way a gate like this goes wrong (their round-7
verification, section 11): theirs derived "round closed" from three *files
existing*, so a file whose first paragraph said "HOLD, do not release" counted
as a close exactly like a GO would have. Every property below exists because
that failure, or one this repo has already made, would otherwise be reachable:

  * The verdict is read from a declared field, never inferred from a file being
    present. A round file exists from the moment it is started.

  * The field is matched line-anchored at column 0, and **fenced code blocks are
    stripped before matching**. Prose *about* a verdict is not a verdict, and
    neither is an example of one: a round file that says "this is not a closing
    GO" must not close a round, and a file that documents the format by showing
    `HANDSHAKE-PEER-VERSION: platterpus/0.6.4` inside a ``` block must not be
    read as declaring it. Found the hard way -- the lap that introduced the
    shared spec had its own examples parsed as declarations.

  * A round with no verdict field fails closed. The tempting shortcut -- treat a
    missing verdict as GO so historical rounds still pass -- puts the entire
    defect back through the fallback. Rounds predating the convention are
    grandfathered *by number*, in a set spelled out below, so that adding a
    round to it is a visible act rather than a side effect.

  * OPEN and HOLD are both "not closed". A deliberate mid-round lap is the
    normal case, not an edge case.

  * A close is *affirmative and two-sided*. Our own GO is a statement about our
    tree, not agreement: it also needs the peer's declared GO, both sides'
    versions and pins, and a declaration of what was tested. Any one missing and
    the round stays open. "They did not object" is not "they agreed", and a
    round that closed without testing would be a release nobody checked.

  * A round can take several laps, and its state is the *latest* lap's verdict.
    The alternative -- every lap must say GO -- would force us to go back and
    edit a file we had already sent, which is the one thing a record of an
    exchange must never do. A later lap moves an OPEN round either way, but a
    CLOSED or WITHDRAWN round is final (PROTOCOL.md §4a): a later lap declaring
    a different verdict is refused as a file and the round stays where it was
    (C13a). Until round 31 this said a later lap could reopen a round, and a
    test asserted it could.

Run with no arguments for a human summary; --release-gate exits non-zero when a
release is not permitted, which is the form a script should use.
"""

import argparse
import datetime
import functools
import importlib.util
import pathlib
import re
import sys

HANDSHAKE_DIR = pathlib.Path(__file__).resolve().parent.parent / "docs" / "handshake"

# Rounds 5 and 6 were recorded before the verdict field existed. They are
# grandfathered by number rather than by "has no field", because the latter is
# the fallback that reintroduces the whole defect -- under it, any new round
# would close simply by omitting the field. Pinned, and asserted by a test.
GRANDFATHERED = {5, 6}

# The v2 wire header (FROM / APP-VERSION / RIPPER-VERSION / PIN) is required
# from this round on. Rounds up to and including 7 are exempt because neither
# project could comply with a spec that was written during round 7 -- stated in
# round-07-lap-04.md and agreed with Platterpus. Pinned, and asserted by a test, so
# widening the exemption is a visible edit rather than a side effect.
WIRE_HEADER_REQUIRED_FROM = 8

# Column 0 only. A quoted or indented copy inside prose is not a declaration.
VERDICT_RE = re.compile(r"^HANDSHAKE-VERDICT:[ \t]*([A-Z][A-Z-]*)[ \t]*$", re.M)
ROUND_RE = re.compile(r"^HANDSHAKE-ROUND:[ \t]*(\d+)[ \t]*$", re.M)
LAP_RE = re.compile(r"^HANDSHAKE-LAP:[ \t]*(\d+)[ \t]*$", re.M)
# The DECLARATION, whatever follows it. LAP_RE is strict about the value, so it
# cannot see a second declaration whose value is prose -- and counting matches
# of LAP_RE is therefore not counting declarations. Round 19 lap 2 (Platterpus)
# found the same shape in their own `_row_for`; ours is here and in
# tools/round-digest.py. A file declaring `HANDSHAKE-LAP: not-a-lap (transport
# envelope)` and `HANDSHAKE-LAP: 2` read as an unambiguous lap 2.
LAP_DECL_RE = re.compile(r"(?m)^HANDSHAKE-LAP:")

# A close needs BOTH sides to have said yes and testing to have happened. Our
# own GO is a statement about our tree; it is not agreement. These carry the
# other half, recorded from the file they actually sent.
# The shared spec both projects implement. A file declaring a version this gate
# does not implement is refused rather than guessed at -- see docs/handshake/
# PROTOCOL.md, which is copied into both repositories.
PROTOCOL_VERSION = 15
PROTOCOL_RE = re.compile(r"^HANDSHAKE-PROTOCOL:[ \t]*(\d+)[ \t]*$", re.M)
PROTOCOL_DECL_RE = re.compile(r"^HANDSHAKE-PROTOCOL:[ \t]*(.*)$", re.M)


def declared_version(text):
    """The leading integer of a single HANDSHAKE-PROTOCOL declaration, or None
    when there is none, more than one, or it is not an integer. `text` is
    fence-stripped. version_refusal() is what reports the last two."""
    decls = PROTOCOL_DECL_RE.findall(text)
    if len(decls) != 1:
        return None
    try:
        return int(decls[0].strip().split()[0])
    except (ValueError, IndexError):
        return None


# C29 across both sides' laps, from this round on. NOT retroactive, and the
# record says why rather than a principle: round 8's laps 3-15 of ours declared
# 1 after their lap 2 declared 2 -- the under-declaration this row was written
# about -- and that round is closed. A rule arrives at a round boundary or it
# rewrites the past; the boundary is the round in which the gate learned it.
C29_FROM_ROUND = 25


def version_refusal(text):
    """A reason to refuse a ROUND because one of its files declares a protocol
    this gate does not implement, or None. `text` is fence-stripped.

    **Applied to every file of the round, ours and theirs, not only the lap the
    verdict is read from.** Until round 25 the inbound loader read a peer lap's
    ROUND, LAP, VERDICT and READY-TO-READ and never its PROTOCOL, so a peer lap
    declaring 6 was read by a gate implementing 5: under §5b step 3 a v6 `GO`
    of theirs could close a round here, graded by rules we do not implement.
    §3 says a gate reading a higher number must refuse the round rather than
    guess, and C15 is that row; our C15 test only ever built our own file.

    Platterpus reported it in round 24 lap 1 §B1 against
    `cyanrip@ace22cf:tools/release-gate.py:468,768`, having found and fixed the
    same defect in their own gate the day before
    (`platterpus@86f0547:scripts/handshake.py:1920`, `refused_round_files`),
    whose docstring gives the reason for "any file, not only the newest": a
    newer lap may lean on a clause of the older one's version.

    An absent field is not refused here -- the per-lap checks already fail our
    own file closed on it, and every inbound lap we hold declares one."""
    decls = PROTOCOL_DECL_RE.findall(text)
    if not decls:
        return None
    if len(decls) > 1:
        return "HANDSHAKE-PROTOCOL declared more than once"
    raw = decls[0].strip()
    try:
        version = int(raw.split()[0])
    except (ValueError, IndexError):
        return f"HANDSHAKE-PROTOCOL: {raw!r} is not an integer"
    if version > PROTOCOL_VERSION:
        return (f"declares HANDSHAKE-PROTOCOL: {version}, this gate implements "
                f"{PROTOCOL_VERSION} -- refusing rather than guessing")
    return None


# v7 §3, C46: every lap of a file declaring 7 says where the round goes next.
# The value opens with `<n> (ours):` or `<n> (yours):`, or is `none`; the rest
# is prose for the reader and is not graded.
NEXT_LAP_DECL_RE = re.compile(r"^HANDSHAKE-NEXT-LAP:[ \t]*((?:[^ \t\n](?:[^\n]*[^ \t\n])?)?)[ \t]*$", re.M)
NEXT_LAP_VALUE_RE = re.compile(r"(?:\d+ \((?:ours|yours)\):|none(?![\w-]))")
NEXT_LAP_FROM = 7


def next_lap_refusal(text):
    """C46. Why a file must be refused for its HANDSHAKE-NEXT-LAP, or None.

    Keyed on the file's declared version, as v6_active is. Written while this
    gate implemented 6, when a file declaring 7 never got here because
    version_refusal() refused it first, so that implementing 7 is a change of
    PROTOCOL_VERSION and not a rewrite. Called on our laps and on inbound/
    alike: §3 binds every file declaring 7, and a peer lap without the field
    is one a v7 gate would otherwise close on by §5b step 3."""
    version = declared_version(text)
    if version is None or version < NEXT_LAP_FROM:
        return None
    decls = NEXT_LAP_DECL_RE.findall(text)
    if not decls:
        return (f"declares HANDSHAKE-PROTOCOL: {version} and carries no "
                f"HANDSHAKE-NEXT-LAP -- C46, v7 §3 requires it on every lap")
    if len(decls) > 1:
        return "HANDSHAKE-NEXT-LAP declared more than once -- C46"
    if not NEXT_LAP_VALUE_RE.match(decls[0]):
        return (f"HANDSHAKE-NEXT-LAP: {decls[0][:40]!r} is neither "
                f"`<n> (ours):`, `<n> (yours):` nor `none` -- C46, v7 §3")
    return None

# §6a-bis R6: from lap 5 every lap says "our next lap is `GO` unless X", naming
# an event and never the lap's number. Read as both sides agreed it in round 29
# (their round 28 lap 6 S20, our round 29 lap 1 S25): a lap whose own verdict is
# `GO` needs none, an LSL `WILL` carrying `verdict: GO` and `unless:` is one,
# and the rule is held from round 29, so laps sent before it are not re-graded.
# Our round 29 lap 1 S25 said this gate would enforce it; it did not until
# round 30, when Platterpus's check refused our lap 9 for having none. Not a
# round refusal: a sent lap cannot be corrected, so a refusal here would hold
# its round shut forever. tests/handshake_wire.py applies it to every lap, ours
# and inbound, and names the sent ones that fail.
R6_FROM_ROUND = 29
R6_FROM_LAP = 5
# The subject runs to the end of its sentence: a dot followed by a word
# character (`v0.6.66`, `round-30-lap-09.md`) ends no sentence.
_R6_SUBJ = r"(?:[^.\n]|\.(?=\w))"
R6_PROSE_RE = re.compile(
    r"\blap\b" + _R6_SUBJ + r"{0,200}?\bis\s+[`*_]*GO[`*_]*\s+unless\b", re.I)
# "Our lap 15 is `GO` unless" names the lap by number, which R6 forbids. "Our"
# is the writer's own lap; a peer's number inside the event ("after we receive
# your lap 10") is R6's own example of the right form.
R6_NUMBERED_RE = re.compile(
    r"\bour\s+lap\s+\d+\b(?:(?!\blap\b)[^\n\"\u201c\u201d:;]){0,120}?"
    r"\bis\s+[`*_]*GO[`*_]*\s+unless\b", re.I)
# Quotations of another lap's pre-commit are not this lap's promise.
_R6_QUOTE_RE = re.compile(r"(`[^`\n]*`)|\"[^\"\n]*\"|\u201c[^\u201d\n]*\u201d")
_LSL_HEAD_RE = re.compile(r"^S\d+ ([A-Z]+)(?: [a-z]+)?: ", re.M)


def precommit_refusal(text):
    """R6. Why a lap fails the pre-commit rule, or None when it meets it or
    the rule does not apply to it."""
    body = strip_fences(text)
    rounds, laps = ROUND_RE.findall(body), LAP_RE.findall(body)
    verdicts = VERDICT_RE.findall(body)
    if len(rounds) != 1 or len(laps) != 1:
        return None            # an ambiguous header is C9's and §2's to report
    rnd, lap = int(rounds[0]), int(laps[0])
    if rnd < R6_FROM_ROUND or lap < R6_FROM_LAP or verdicts == ["GO"]:
        return None
    numbered = R6_NUMBERED_RE.search(body)
    if numbered:
        return (f"R6: a pre-commit names its lap by number, not by an event: "
                f"{numbered.group(0)!r}")
    # The structured form: one LSL statement, from its head to the next, that
    # is a WILL and carries both fields.
    heads = list(_LSL_HEAD_RE.finditer(body))
    for i, h in enumerate(heads):
        if h.group(1) != "WILL":
            continue
        stmt = body[h.start():heads[i + 1].start() if i + 1 < len(heads) else len(body)]
        if re.search(r"^  verdict: GO\s*$", stmt, re.M) and \
                re.search(r"^  unless: \S", stmt, re.M):
            when = re.findall(r"^  when: (.*)$", stmt, re.M)
            if any(re.search(r"\bour\s+lap\s+\d+\b", w, re.I) for w in when):
                return (f"R6: a pre-commit's when: names our lap by number: "
                        f"{when!r}")
            return None
    unquoted = _R6_QUOTE_RE.sub(lambda m: m.group(1) or " ", body)
    if R6_PROSE_RE.search(unquoted):
        return None
    return (f"R6: lap {lap} of round {rnd} declares {verdicts[:1] or ['no verdict']} "
            f"and carries no pre-commit: from lap {R6_FROM_LAP} every lap says "
            f"\"our next lap is `GO` unless X\", in a sentence or as a WILL with "
            f"verdict: GO and unless:")


# Adopted from Platterpus round 7 lap 3 §1: the wire header both sides emit.
# FROM makes a crossed pair unambiguous without filename conventions;
# APP-VERSION and RIPPER-VERSION say which *pair* produced a file's results, so
# a result carries its provenance rather than needing it reconstructed.
FROM_RE = re.compile(r"^HANDSHAKE-FROM:[ \t]*(\S+)[ \t]*$", re.M)
APP_VERSION_RE = re.compile(r"^HANDSHAKE-APP-VERSION:[ \t]*(\S(?:[^\n]*[^ \t\n])?)[ \t]*$", re.M)
RIPPER_VERSION_RE = re.compile(r"^HANDSHAKE-RIPPER-VERSION:[ \t]*(\S(?:[^\n]*[^ \t\n])?)[ \t]*$", re.M)
PIN_RE = re.compile(r"^HANDSHAKE-PIN:[ \t]*(\S+)[ \t]*$", re.M)

# A build designated to gather the hardware evidence a close requires. It is
# NOT a release and must never close a round -- see PROTOCOL.md 6a for the
# deadlock it breaks. Parsed so the gate can report which build the rig should
# be running, and asserted never to affect closure.
TEST_PIN_RE = re.compile(r"^HANDSHAKE-TEST-PIN:[ \t]*(\S+)[ \t]*$", re.M)

PEER_VERDICT_RE = re.compile(r"^HANDSHAKE-PEER-VERDICT:[ \t]*([A-Z][A-Z-]*)[ \t]*$", re.M)

# A lap is AVAILABLE when committed and LIVE when the operator announces it, and
# only a live lap's declarations mean anything. Platterpus's field and their
# rule, adopted 2026-09-14 -- their gate refuses a verdict from an unreleased lap
# in EITHER direction, and ours did not, which is the gap this closes.
#
# WHY BOTH DIRECTIONS MATTER, in their words: we can now read their tree before
# their operator has released anything, so closing a round on their draft would
# make their draft our decision. The reverse is equally true of them reading us.
#
# TRI-STATE, FAIL CLOSED: absent is NOT DETERMINED, never `yes`. Grandfathered
# below round 19 because every lap up to 18 was hand-carried, where delivery WAS
# the announcement -- the act was never separate until transport moved.
READY_TO_READ_RE = re.compile(r"^HANDSHAKE-READY-TO-READ:[ \t]*(yes|no)\b", re.M)
READY_TO_READ_FROM_ROUND = 19
PEER_VERSION_RE = re.compile(r"^HANDSHAKE-PEER-VERSION:[ \t]*(\S(?:[^\n]*[^ \t\n])?)[ \t]*$", re.M)
# v5 §5b. The lap a PEER-VERDICT was transcribed FROM, so a gate can tell a
# current transcription from one the peer has since superseded. The field is
# Platterpus's, from round 23 lap 2, adopted verbatim. Only the lap NUMBER is
# extracted: the rest of the cell is prose for a human, and a gate that parsed
# prose would be the "transcribed, not judged" defect one level over.
PEER_VERDICT_SOURCE_RE = re.compile(
    r"^HANDSHAKE-PEER-VERDICT-SOURCE:[ \t]*(\S(?:[^\n]*[^ \t\n])?)[ \t]*$", re.M)
PEER_VERDICT_SOURCE_LAP_RE = re.compile(r"\blap[ \t]*(\d+)\b", re.I)
# A FILENAME FIRST, then "lap N" -- the order Platterpus's gate reads it in
# (their LSL amendments 1, H1). Reading only "lap N" missed the form our own
# laps write, "`round-28-lap-04.md`, sha256 ...": no "lap N" in it, so the
# source named no lap, and v6 §5b step 3 could never close a round on the
# newer peer lap. Found rehearsing round 28's close on a copy of the record.
PEER_VERDICT_SOURCE_FILE_RE = re.compile(r"\bround-\d+-lap-(\d+)\.md\b")
PEER_PIN_RE = re.compile(r"^HANDSHAKE-PEER-PIN:[ \t]*(\S+)[ \t]*$", re.M)
OUR_VERSION_RE = re.compile(r"^HANDSHAKE-OUR-VERSION:[ \t]*(\S(?:[^\n]*[^ \t\n])?)[ \t]*$", re.M)
OUR_PIN_RE = re.compile(r"^HANDSHAKE-OUR-PIN:[ \t]*(\S+)[ \t]*$", re.M)

# v4 fields. Captured to end-of-line rather than \S+ because every one of them
# carries prose: an INBOUND-HELD that says "none" and a digest that explains why
# it could not be computed are both legal and both meaningful.
INBOUND_RE = re.compile(r"^HANDSHAKE-INBOUND-HELD:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
OBSERVED_RE = re.compile(r"^HANDSHAKE-INBOUND-OBSERVED:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
DIGEST_RE = re.compile(r"^HANDSHAKE-ROUND-DIGEST:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
TO_REPO_RE = re.compile(r"^HANDSHAKE-TO-REPO:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
FROM_REPO_RE = re.compile(r"^HANDSHAKE-FROM-REPO:[ \t]*(\S+)[ \t]*$", re.M)
FROM_COMMIT_RE = re.compile(r"^HANDSHAKE-FROM-COMMIT:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
TO_VERSION_RE = re.compile(r"^HANDSHAKE-TO-VERSION:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
WITHDRAWN_REASON_RE = re.compile(r"^HANDSHAKE-WITHDRAWN-REASON:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
OVERRIDE_RE = re.compile(r"^HANDSHAKE-OVERRIDE:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
OVERRIDE_BY_RE = re.compile(r"^HANDSHAKE-OVERRIDE-BY:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
OVERRIDE_WHY_RE = re.compile(r"^HANDSHAKE-OVERRIDE-WHY:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)
# v6 §5e, the agreed-change ledger. Required on a GO file declaring 6
# (C44); any value closes, `none` included (C45), because the ledger records
# delivery and does not gate the close.
AGREED_CHANGES_RE = re.compile(r"^HANDSHAKE-AGREED-CHANGES:[ \t]*([^ \t\n](?:[^\n]*[^ \t\n])?|[ \t])[ \t]*$", re.M)

# v4 6a-bis R7. A lap past this needs a recorded override.
LAP_CEILING = 21

# v4 3a: required from round 9, the way v2's four are required from round 8.
ADDRESSING_FROM_ROUND = 9
TESTED_RE = re.compile(r"^HANDSHAKE-TESTED:[ \t]*(\S(?:[^\n]*[^ \t\n])?)[ \t]*$", re.M)

# v4 §6a-bis R2. ADVISORY, AND THE GATE MUST NEVER ENFORCE IT: "a gate *prints*
# whether it has passed and never enforces it, because enforcement lets a clock
# skew block a release." So this is deliberately kept out of check() -- the
# function that decides -- rather than added there and guarded. A rule that must
# not affect a verdict is safest when it cannot reach the code that forms one.
#
# Unimplemented from round 14, when CLOSE-BY was written into the spec, to round
# 20. Their round-19 §E measured the consequence: the field has been dead on BOTH
# sides for five rounds, so `EXPIRED` was unreachable -- a state in the
# transition table that nothing could ever produce. It exists because round 7
# ran to 36 laps.
# Rounds 5-7 predate the field entirely: the first declaration in the record is
# round 8 lap 7. Named in a constant rather than left implicit, the way
# ADDRESSING_FROM_ROUND and READY_TO_READ_FROM_ROUND are, so that widening the
# exemption is a visible act rather than a quiet one.
CLOSE_BY_FROM_ROUND = 8
CLOSE_BY_RE = re.compile(r"^HANDSHAKE-CLOSE-BY:[ \t]*(\S+)", re.M)

# TWO `GO`s THAT NAME DIFFERENT BUILDS ARE NOT AN AGREEMENT. `HANDSHAKE-PIN` is
# "the agreed build", and "it *is* the agreement" (PROTOCOL.md §6a), and until
# round 47 this gate only asked that each closing lap declare one. Round 46
# closed so: our lap 13's `GO` names `b01dfff` and Platterpus's lap 12's names
# `6366c07`, the build before it, carried over from their lap 10 (their round 47
# lap 2 S3). Their text approves `b01dfff`, so the round's outcome stands, and a
# sent lap is never edited. It is the only round of the 39 that both sides
# closed with a `GO` where the two differ, so the rule starts at the round after
# it, as every rule here does (C29_FROM_ROUND).
PINS_AGREE_FROM_ROUND = 47

# From v15 a closing lap says which lap of the other side it answered, or it
# closes nothing (C54, PROTOCOL.md §5b step 5). v12 left that open: this gate
# closed on such a lap with a note and Platterpus's refused it (its round 48 lap
# 2 S7). Keyed on the version each lap declares.
SOURCE_PLACED_FROM_PROTOCOL = 15

# TWO `GO`s OVER TWO RECORDS ARE NOT AN AGREEMENT EITHER (§5a, C21 and C22, and
# C35 and C36 with them), and until 2026-12-26 this gate read each lap's
# HANDSHAKE-ROUND-DIGEST and did nothing with it. The tests that claimed those
# rows asked round-digest.py, never the gate, and the suite's own scan of the
# laps here did the catching. Platterpus's round 47 lap 4 S14 is what found it:
# "feed each row of a rules table to the gate and see its answer change". The
# rule binds from round 9; this gate and theirs both grade a close on it from
# 20, since rounds 13 and 14 closed on digests that do not reproduce, agreed by
# both sides, and a rule does not reach back to reopen a round.
RECORD_CHECKED_FROM_ROUND = 20

# C26: a lap is acted on only by the repository it is addressed to.
ADDRESSEE = {"cyanrip-fork": "rmccann-hub/platterpus",
             "platterpus": "rmccann-hub/cyanrip"}
ADDRESSEE_FROM_ROUND = 9

# THE PEER'S CLOSING LAP IS HELD TO WHAT OURS IS. Until 2026-12-27 this gate
# asked its own closing lap for every field the table requires and of the
# peer's read the round, the lap, the verdict and the pin, so a round closed on
# a lap of theirs with no HANDSHAKE-TESTED, no pin of ours or an override with
# no reason. And a lap of theirs that did not declare its round, lap and
# verdict once each was skipped, and the lap before it answered for the round
# (§5b step 1 says the newest does). Platterpus's round 48 lap 2 S6 found both,
# by feeding both gates the same rounds; tests/gate_reads_both_sides.py asks
# each row of both sides' laps. From the round it was found in: a rule does not
# reach back to reopen a round.
PEER_LAP_CHECKED_FROM_ROUND = 48
# What such a file's verdict reads as. Never a verdict of the closed set.
UNREADABLE = "UNREADABLE"
# A DECLARATION is the field name at column 0, whatever follows -- the same
# distinction LAP_DECL_RE draws, and for the same reason: CLOSE_BY_RE is strict
# about the value, so a second declaration carrying prose would match nothing
# and the file would read as unambiguous.
CLOSE_BY_DECL_RE = re.compile(r"(?m)^HANDSHAKE-CLOSE-BY:")


def parse_close_by(raw):
    """(instant, None) or (None, reason). R2 requires an ISO 8601 INSTANT.

    A bare date is refused rather than assumed to mean midnight: R2 says so in
    as many words -- it "names no timezone and gave two defensible answers to
    *has it passed?* on the same afternoon." Refusing names which of the two
    failures happened, which is the `none` versus `unknown (reason)` rule
    applied to a date.
    """
    if not raw:
        return None, "declared with no value"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return None, "a bare date names no timezone; R2 requires an instant"
    try:
        dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None, "not an ISO 8601 instant"
    if dt.tzinfo is None:
        return None, "no timezone offset; R2 requires an instant"
    return dt, None


def close_by_lines(laps, is_terminal, now):
    """The CLOSE-BY lines for one round. Returns a list of strings, possibly [].

    `laps` is every lap of the round in declaration order. R2 puts the field in
    lap 1, so a later lap declaring it is reported AS a later lap rather than
    silently accepted -- round 19 set it in lap 3, and a gate that hid that
    would be the second reader of one convention disagreeing with the first.
    """
    if laps and laps[0].number is not None \
            and laps[0].number < CLOSE_BY_FROM_ROUND:
        return []
    declared, ambiguous = [], []
    for lap in laps:
        text = strip_fences(lap.path.read_text(encoding="utf-8",
                                               errors="replace"))
        n = len(CLOSE_BY_DECL_RE.findall(text))
        if not n:
            continue
        if n > 1:
            ambiguous.append(lap)
            continue
        m = CLOSE_BY_RE.search(text)
        declared.append((lap, m.group(1) if m else None))

    out = []
    for lap in ambiguous:
        out.append(f"      close-by: AMBIGUOUS -- {lap.path.name} declares "
                   f"HANDSHAKE-CLOSE-BY more than once")
    if not declared:
        if not ambiguous:
            out.append("      close-by: none declared -- R2 requires one in "
                       "lap 1 (advisory; this gate never enforces it)")
        return out

    # The EARLIEST declaration governs: R2 says it "is not extended", so a later
    # lap naming a later instant is a rule being broken, not a new deadline.
    lap, raw = declared[0]
    when, why = parse_close_by(raw)
    where = f"lap {lap.lap}" if lap.lap is not None else lap.path.name
    # TWO INDEPENDENT DEFECTS, AND THIS USED TO REPORT ONLY THE FIRST.
    #
    # `when is None` returned early, so a round whose CLOSE-BY is both
    # unparseable AND declared after lap 1 lost the second row entirely. Round 8
    # is exactly that: lap 7 declares a bare `2026-08-14`, and this printed the
    # `unknown` line and stopped. Found in round 20 lap 2 by Platterpus
    # PUBLISHING THEIR REPORTER'S OUTPUT UNABRIDGED next to ours -- theirs
    # carries both rows for round 8 and ours carried one. Neither side was
    # auditing the other's code; the two outputs sat side by side and the
    # missing row was visible.
    #
    # It is the `none` versus `unknown (reason)` rule inside the tool: "we
    # cannot read the value" and "it was set in the wrong lap" are different
    # claims about one round, and collapsing them hides the one a reader can
    # act on. Whether the instant parses has nothing to do with which lap
    # declared it, so the provenance rows below now run either way.
    if when is None:
        out.append(f"      close-by: unknown ({why}) -- {where} declares "
                   f"`{raw}`")
    else:
        stamp = raw
        if when <= now:
            if is_terminal:
                out.append(f"      close-by: {stamp} ({where}) has PASSED, and "
                           f"the round reached a terminal state first -- §4a "
                           f"does not make it EXPIRED")
            else:
                out.append(f"      close-by: {stamp} ({where}) has PASSED with "
                           f"the round still open -- EXPIRED per §4a. Advisory "
                           f"only: this gate never enforces it (R2)")
        else:
            days = (when - now).days
            # A COUNTDOWN ON A FINISHED ROUND READS AS PENDING WORK, and this
            # branch had `is_terminal` in scope and did not use it. The branch
            # above uses it in both directions -- PASSED-and-terminal versus
            # PASSED-and-open -- so the function was terminality-aware in one
            # half and forgetful in the other, which is worse than uniformly
            # uncoupled: the parameter is right there.
            #
            # Reported as a shape by Platterpus on 2026-09-22 from their own
            # `--status`, which prints the same thing. Their fix belongs at
            # their print site because THEIR equivalent is deliberately
            # uncoupled from round state -- the spec forbids CLOSE-BY reaching
            # a verdict, and they keep that guarantee structurally. Ours
            # already takes `is_terminal` as a parameter, so using it here adds
            # no new direction of information flow: close-by still never
            # reaches `closed()`, which is the property that matters.
            #
            # The margin is KEPT rather than suppressed, because it is the
            # interesting part -- round 21 closed 32 days early and round 22
            # 27 days early, and that is a measure of convergence. What changes
            # is the claim: "to spare" is a fact about a finished round,
            # "remaining" is a claim about work outstanding.
            if is_terminal:
                out.append(f"      close-by: {stamp} ({where}) -- the round "
                           f"reached a terminal state first, with {days} "
                           f"day(s) to spare")
            else:
                out.append(f"      close-by: {stamp} ({where}), "
                           f"{days} day(s) remaining")

    # ONLY a DIFFERENT value in a later lap is an extension. Every lap carries
    # the whole wire header, so re-declaring the SAME instant is the header
    # being carried forward -- which is what R2 wants. The first version of this
    # reported five "extensions" in round 9, all of them the identical instant,
    # and the number looked plausible enough to ship.
    changed = [l for l, v in declared[1:] if v != raw]
    if changed:
        out.append("      close-by: EXTENDED -- "
                   + ", ".join(f"lap {l.lap} declares a different value"
                               for l in changed)
                   + "; R2 says it is set in lap 1 and is not extended")
    # `elif` HERE WAS THE SAME SUPPRESSION ONE LEVEL OVER, found by fixing the
    # one above and re-reading the output rather than by a second report.
    # "it was extended" and "it was not set in lap 1" are two independent facts
    # about one round, and round 8 is both: first declared in lap 7, then
    # changed in four later laps. Under `elif` the extension hid the late
    # declaration, so the round that broke R2 hardest reported it least.
    if lap.lap not in (None, 1):
        out.append(f"      close-by: set in {where}, not lap 1 -- R2 says lap 1")
    return out


# Only GO closes a round. Anything else -- including a verdict this script has
# never heard of -- leaves it open, because an unrecognised verdict is not
# evidence of agreement.
CLOSING = {"GO"}


class Lap:
    @property
    def held(self):
        """Published but not announced -- its declarations are a draft.

        Read from the file rather than stored, so it reflects the tree now: the
        operator flips the field and the gate must see that without a reload.
        """
        if self.number is None or self.number < READY_TO_READ_FROM_ROUND:
            return False
        m = READY_TO_READ_RE.search(
            self.path.read_text(encoding="utf-8", errors="replace"))
        return not (m and m.group(1) == "yes")

    def __init__(self, number, lap, path, verdict, declared_number,
                 peer_verdict=None, peer_version=None, peer_pin=None,
                 our_version=None, our_pin=None, tested=None, protocol=None,
                 sender=None, app_version=None, ripper_version=None, pin=None,
                 test_pin=None):
        self.number = number
        self.lap = lap
        self.path = path
        self.verdict = verdict
        self.declared_number = declared_number
        self.tied_with = None
        self.peer_verdict = peer_verdict
        self.peer_version = peer_version
        self.peer_pin = peer_pin
        self.our_version = our_version
        self.our_pin = our_pin
        # v4. Defaulted to None so a v2/v3 file keeps working unchanged --
        # unknown-fields-are-ignored cuts both ways, and a gate that broke on
        # an older file would make the version bump a flag day.
        self.inbound_held = None
        self.inbound_observed = None
        self.digest = None
        self.to_repo = None
        self.from_repo = None
        self.from_commit = None
        self.to_version = None
        self.withdrawn_reason = None
        # (verdict, filename) of the newest peer lap of this round we hold, or
        # None when we hold none of theirs. Filled in by load_rounds().
        self.peer_latest = None
        # {filename: why} for files of the peer's named as a lap of this round
        # that cannot be read as one. Filled in by load_rounds().
        self.peer_unreadable = {}
        self.peer_verdict_source = None
        self.agreed_changes = None
        # Every file of this round, ours or theirs, that declares a protocol
        # this gate does not implement, as "dir/name: reason". Filled in by
        # load_rounds(); non-empty means the round cannot be graded here.
        self.version_refused = []
        # Files of this round refused as FILES -- C29 and C46 -- keyed by
        # "name" for ours and "inbound/name" for theirs. Filled in by
        # load_rounds(). A refused file cannot be what a round closes on, as
        # our newest lap or as the peer lap §5b reads; it does not stop a
        # later lap from closing the round.
        self.refused_files = {}
        # True for a round that exists ONLY in inbound/ -- they opened it and we
        # have not answered. Such a round has no file of ours to parse, so every
        # per-file check below is meaningless on it; it is open by definition.
        self.peer_only = False
        # C13a: later files refused as illegal transitions after this lap
        # made the round terminal. Set by load_rounds().
        self.c13a_refused = []
        self.override = None
        self.override_by = None
        self.override_why = None
        self.tested = tested
        self.protocol = protocol
        self.sender = sender
        self.app_version = app_version
        self.ripper_version = ripper_version
        self.pin = pin
        self.test_pin = test_pin

    def test_pin_is_declared_none(self):
        """`HANDSHAKE-TEST-PIN: none` is an ANSWER, not a pin.

        Found in round 14 lap 11, in this gate's own output, against a lap of
        ours that declared the field rather than omitting it:

            test pin none. -- for the rig to gather evidence; NOT a release

        which reads as a test pin whose name is "none." -- a label asserting
        something its value disclaims, the same defect as `Cache defeat:`. The
        declaration itself is right and both sides make it: "we considered a
        test pin and there is not one" is a different claim from a missing
        field, and this project separates those everywhere else.

        Punctuation is tolerated because prose is legal in these fields and a
        sender writing "none." is answering, not naming a build. Nothing else
        is: an unrecognised value stays a pin, because a gate that guesses at
        absence is the failure this whole file exists to prevent."""
        if self.test_pin is None:
            return False
        return self.test_pin.strip().rstrip(".").casefold() == "none"

    def missing_wire_header(self):
        """v2 fields every file must declare, from WIRE_HEADER_REQUIRED_FROM on.

        Separate from missing_for_close(): these are required on *every* file,
        including a mid-round HOLD, because a lap reporting a measurement must
        say which pair produced it. The close-only fields say who agreed."""
        if self.number < WIRE_HEADER_REQUIRED_FROM:
            return []
        need = {
            "HANDSHAKE-FROM": self.sender,
            "HANDSHAKE-APP-VERSION": self.app_version,
            "HANDSHAKE-RIPPER-VERSION": self.ripper_version,
            "HANDSHAKE-PIN": self.pin,
        }
        return [k for k, v in need.items() if not v]

    def missing_for_close(self):
        """Fields a close requires. Named individually so the gate can say
        which one is absent rather than refusing without a reason."""
        need = {
            "HANDSHAKE-PEER-VERDICT": self.peer_verdict,
            "HANDSHAKE-PEER-VERSION": self.peer_version,
            "HANDSHAKE-PEER-PIN": self.peer_pin,
            "HANDSHAKE-OUR-VERSION": self.our_version,
            "HANDSHAKE-OUR-PIN": self.our_pin,
            "HANDSHAKE-TESTED": self.tested,
        }
        # C41. v5 §5b changes where the peer verdict is RESOLVED from, not
        # whether it is required -- and the source field is what makes the
        # resolution auditable, so a v5 file without it cannot close either.
        if self.v5_active:
            need["HANDSHAKE-PEER-VERDICT-SOURCE"] = self.peer_verdict_source
        # C44, v6 §5e. A round closes on agreement, and agreement is
        # not delivery: K1-K3 and round 23's banner qualifier were agreed,
        # closed on, and not built. The ledger makes that visible in the lap
        # that closes. Its content does not gate anything (C45).
        if self.v6_active:
            need["HANDSHAKE-AGREED-CHANGES"] = self.agreed_changes
        return [k for k, v in need.items() if not v]

    @property
    def grandfathered(self):
        return self.verdict is None and self.number in GRANDFATHERED

    @property
    def protocol_ok(self):
        if self.protocol is None:
            return self.grandfathered
        return int(self.protocol) <= PROTOCOL_VERSION

    def missing_v4(self):
        """v4 fields this lap should carry and does not. Empty for older rounds.

        Scoped by ROUND rather than by declared protocol on purpose: a lap can
        under-declare its protocol -- ours did, for eight laps -- so keying the
        requirement on the declaration would let a file exempt itself from the
        checks by claiming to be older than it is."""
        if self.number is None or self.number < ADDRESSING_FROM_ROUND:
            return []
        want = {"HANDSHAKE-FROM-REPO": self.from_repo,
                "HANDSHAKE-FROM-COMMIT": self.from_commit,
                "HANDSHAKE-TO-REPO": self.to_repo,
                "HANDSHAKE-TO-VERSION": self.to_version,
                "HANDSHAKE-INBOUND-HELD": self.inbound_held}
        # C47, v8 §5a (E11). Keyed on the DECLARED version, as the row says,
        # unlike the fields above: v8 asks it of files declaring 8, and C29
        # already refuses a lap that under-declares within a round. Until v8
        # this gate never read the field, though every lap of ours since round
        # 21 carries it, and Platterpus's required it from 6.
        if self.v8_active:
            want["HANDSHAKE-INBOUND-OBSERVED"] = self.inbound_observed
        return [k for k, v in want.items() if not v]

    def bad_override(self):
        """An override that is not fully recorded, or that names the one rule
        no reason can waive."""
        if not self.override:
            return None
        if not self.override_by or not self.override_why:
            return ("HANDSHAKE-OVERRIDE without -BY and -WHY is not recorded, "
                    "and an unrecorded override did not happen")
        if re.search(r"\b5a\b|digest", self.override, re.I):
            return ("§5a's digest rule is not overridable -- two parties "
                    "exchanging GO over divergent records are agreeing about "
                    "different things")
        return None

    @property
    def over_ceiling(self):
        """v4 §6a-bis R7, and NOT retroactive.

        Round 7 ran to lap 39. Applying the ceiling backwards would reopen a
        round both projects closed, on a rule that did not exist while it ran
        -- and round 7 is the history that MOTIVATED the ceiling, so punishing
        it is the one outcome that teaches nothing. Scoped from the round v4
        was adopted in, exactly like the addressing fields, and for the same
        reason: a rule arrives at a round boundary or it rewrites the past."""
        if self.number is None or self.number < ADDRESSING_FROM_ROUND:
            return False
        return (self.lap is not None and self.lap > LAP_CEILING
                and not self.override)

    @property
    def own_refusal(self):
        """Why this lap itself is refused as a file (C29, C46), or []."""
        label = (f"inbound/{self.path.name}" if self.peer_only
                 else self.path.name)
        return self.refused_files.get(label, [])

    @property
    def peer_refusal(self):
        """Why the newest peer lap held is refused as a file, or [].

        Read through peer_latest rather than fixed at load, because C13a's
        replay moves peer_latest back to the lap each point was judged with."""
        if self.peer_latest is None:
            return []
        return self.refused_files.get(f"inbound/{self.peer_latest[1]}", [])

    @property
    def withdrawn(self):
        """v4 §4b. Terminal, and requires only a reason -- there is no
        agreement to record. A gate must additionally refuse any release that
        names it, which check() does."""
        return self.verdict == "WITHDRAWN"

    @property
    def closed(self):
        # FIRST, above grandfathering. A round they opened and we have not
        # answered is open by definition -- there is no verdict of ours, and
        # silence is never agreement.
        #
        # The position is the whole check. Below `grandfathered` this line is
        # dead: a synthetic peer-only lap carries verdict=None, which every
        # later test already refuses. Above it, it is the only thing standing
        # between a peer-opened round numbered 5 or 6 and `grandfathered`'s
        # unconditional True -- because grandfathering keys on exactly
        # "verdict is None and the number is old", and a peer-only round
        # satisfies the first half for a completely different reason.
        #
        # Found by revert-proving it where it first went, watching the suite
        # stay green, and asking why rather than deleting the line.
        if self.peer_only:
            return False
        if self.version_refused:
            return False
        if self.own_refusal or self.peer_refusal:
            return False
        if self.grandfathered:
            return True
        if not self.protocol_ok:
            return False
        if self.missing_wire_header():
            return False
        if self.missing_v4():
            return False
        if self.bad_override() or self.over_ceiling:
            return False
        # WITHDRAWN is terminal but is NOT a close that permits a release --
        # check() refuses one that names it. Reported separately so a withdrawn
        # round does not sit forever in the "not closed" list.
        # Held laps declare nothing, WITHDRAWN included -- acting on any
        # declaration of an unannounced lap is acting on a draft.
        if self.held:
            return False
        if self.withdrawn:
            return bool(self.withdrawn_reason)
        if self.verdict not in CLOSING:
            return False
        if self.peer_fault:
            return False
        # v5 §5b, and it is additive: a v4 file never reaches this branch and
        # is graded exactly as before.
        if self.v5_active:
            resolved, _, refusal = self.peer_verdict_resolution
            if refusal:
                return False
            if resolved is not None:
                return (resolved in CLOSING and not self.missing_for_close()
                        and not self.source_unplaced
                        and not self.pins_disagree and not self.misaddressed
                        and not self.record_differs)
        # Our GO alone is not agreement.
        if self.peer_verdict not in CLOSING:
            return False
        if self.stale_peer_verdict:
            return False
        return (not self.missing_for_close() and not self.source_unplaced
                and not self.pins_disagree and not self.misaddressed
                and not self.record_differs)

    @property
    def peer_fault(self):
        """What the peer's newest lap lacks that ours could not close without,
        or "". Judged by the methods our own lap is, on their file."""
        if (self.number is None or self.number < PEER_LAP_CHECKED_FROM_ROUND
                or self.peer_latest is None):
            return ""
        name = self.peer_latest[1]
        label = f"inbound/{name}"
        if name in self.peer_unreadable:
            return (f"the newest file of theirs, {label}, cannot be read as a lap: "
                    f"{self.peer_unreadable[name]}, and an older lap does not "
                    "answer for it (§5b step 1)")
        path = self.path.parent / "inbound" / name
        try:
            text = strip_fences(path.read_text(encoding="utf-8"))
        except OSError:
            return f"{label} could not be read"
        lp = read_lap(self.number, path, text)
        if lp.protocol is None:
            return f"{label} declares no HANDSHAKE-PROTOCOL"
        missing = lp.missing_wire_header() + lp.missing_v4()
        if lp.withdrawn and not lp.withdrawn_reason:
            missing.append("HANDSHAKE-WITHDRAWN-REASON")
        if lp.verdict in CLOSING:
            missing += lp.missing_for_close()
        if missing:
            return f"{label} is missing {', '.join(dict.fromkeys(missing))}"
        if lp.bad_override():
            return f"{label}: {lp.bad_override()}"
        if lp.over_ceiling:
            return (f"{label} is lap {lp.lap}, past the {LAP_CEILING}-lap ceiling "
                    "with no override (R7)")
        return ""

    @property
    def pins_disagree(self):
        """Why the two closing laps' HANDSHAKE-PINs are not one build, or "".

        Read from the peer's lap itself, never from what we wrote about it: our
        own HANDSHAKE-PEER-PIN is Platterpus's build, not the build agreed. Two
        hashes agree where one begins with the other, since either side may
        write a longer one.
        """
        if (self.number is None or self.number < PINS_AGREE_FROM_ROUND
                or self.peer_latest is None):
            return ""
        name = self.peer_latest[1]
        try:
            text = strip_fences((self.path.parent / "inbound" / name)
                                .read_text(encoding="utf-8"))
        except OSError:
            return f"inbound/{name} could not be read, so its HANDSHAKE-PIN was not"
        theirs = PIN_RE.findall(text)
        if len(theirs) != 1 or not self.pin:
            return (f"inbound/{name} declares {len(theirs)} readable HANDSHAKE-PIN "
                    f"and {self.path.name} {'one' if self.pin else 'none'}, so the "
                    "two cannot be compared")
        ours, theirs = self.pin.strip("`").lower(), theirs[0].strip("`").lower()
        if ours.startswith(theirs) or theirs.startswith(ours):
            return ""
        return (f"both verdicts GO, on two builds: {self.path.name} declares "
                f"HANDSHAKE-PIN {ours} and inbound/{name} declares {theirs}, and "
                "the pin is what a close agrees (PROTOCOL.md §6a)")

    def _closing_laps(self):
        """(label, path) of each side's newest lap: ours, and the peer's."""
        out = [(self.path.name, self.path)]
        if self.peer_latest is not None:
            name = self.peer_latest[1]
            out.append((f"inbound/{name}", self.path.parent / "inbound" / name))
        return out

    @functools.cached_property
    def record_answers(self):
        """(label, status, declared, recomputed) for each side's closing lap:
        the digest it declares, against the one its laps give here (§5a).

        Never the two declarations against each other. A lap's digest leaves
        out the lap that carries it (C35), so two laps of one round never
        declare the same value, and each is recomputed leaving out that same
        lap, not our own newest (C36)."""
        if self.number is None or self.number < RECORD_CHECKED_FROM_ROUND:
            return []
        here = [f for d in (self.path.parent, self.path.parent / "inbound")
                for f in sorted(d.glob("round-*.md"))
                if re.match(rf"round-0*{self.number}\D", f.name)]
        out = []
        for label, path in self._closing_laps():
            try:
                status, declared, computed, _ = _FENCES.check_lap(path, here)
            except OSError:
                continue
            out.append((label, status, declared, computed))
        return out

    @property
    def record_differs(self):
        """Why the two sides do not hold one record, or "" (C21, C22)."""
        bad = [f"{label} declares {declared[0]} over {declared[1]} lap(s) and the "
               f"laps held here give {computed[0]} over {computed[1]}"
               for label, status, declared, computed in self.record_answers
               if status == "mismatch"]
        bad += [f"{label} declares a digest this gate cannot read"
                for label, status, _, _ in self.record_answers if status == "unparsed"]
        return ("RECONCILE, the two sides hold different records (PROTOCOL.md §5a): "
                + "; ".join(bad)) if bad else ""

    @property
    def misaddressed(self):
        """Why a closing lap is not to be acted on by its reader, or "" (C26)."""
        if self.number is None or self.number < ADDRESSEE_FROM_ROUND:
            return ""
        for label, path in self._closing_laps():
            try:
                text = strip_fences(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            who, to = FROM_RE.findall(text), TO_REPO_RE.findall(text)
            want = ADDRESSEE.get(who[0]) if len(who) == 1 else None
            if want is None or len(to) != 1 or not to[0].strip():
                continue  # a missing field is C25's
            if not re.fullmatch(rf"(?:https?://)?(?:www\.)?github\.com/{re.escape(want)}(?:\.git)?/?",
                                to[0].split()[0].strip("`"), re.I):
                return (f"{label} is addressed to {to[0].split()[0]}, not to {want}, so "
                        "it may be read and stored and not acted on (PROTOCOL.md §3a, C26)")
        return ""

    @property
    def v5_active(self):
        """Does THIS FILE ask to be judged by v5?

        Keyed on the file's own declared version, never on the gate's. A v4 lap
        must be graded exactly as it was before v5 existed -- a spec that
        retroactively regrades files written under the previous one is the drift
        the version number exists to prevent, and it would make two gates at
        different versions disagree about a file neither of them wrote today.
        """
        try:
            return self.protocol is not None and int(self.protocol) >= 5
        except (TypeError, ValueError):
            return False

    @property
    def rule_5b(self):
        """The §5b a close was resolved under, named by the file's version, so a
        v6 close does not print v5's rule (whose step 1 v6 amends)."""
        return "v6 §5b" if self.v6_active else "v5 §5b"

    @property
    def v8_active(self):
        """Does THIS FILE ask to be judged by v8? Keyed on its declared version,
        as v5_active and v6_active are."""
        try:
            return self.protocol is not None and int(self.protocol) >= 8
        except (TypeError, ValueError):
            return False

    @property
    def v12_active(self):
        """Does THIS FILE ask to be judged by v12? Keyed on its declared
        version, as v5_active and v6_active are, so §5b step 5 is inert until a
        lap declares 12. This gate implements 12 from round 45's opening lap,
        v12 being byte-identical in both trees, 13 from 2026-12-09, 14 from
        2026-12-26 and 15 from round 48's close, as each became; no lap declares
        a version until both sides have said in a lap that their gate implements
        it."""
        try:
            return self.protocol is not None and int(self.protocol) >= 12
        except (TypeError, ValueError):
            return False

    def _step_5(self, verdict, source, peer_name):
        """Steps 2 and 3 would let the close proceed on `verdict`; under v12
        step 5 runs first. A v11 or older file is resolved exactly as before."""
        if not self.v12_active:
            return (verdict, source, None)
        refusal, note = self.own_verdict_transcription(peer_name)
        if refusal:
            return (None, None, refusal)
        return (verdict, f"{source}; {note}" if note else source, None)

    def _laps_named(self, source, directory):
        """(name, text) of each file in `directory` that is the lap `source`
        names: by a lap file's name where it gives one, else by "lap N". Another
        round's lap, in either form, is no lap of this one."""
        fm = re.search(r"\bround-(\d+)-lap-(\d+)\.md\b", source)
        lm = re.search(r"(?i)(?:\bround[ \t]*(\d+)[ \t]+)?\blap[ \t]*(\d+)\b", source)
        m = fm or lm
        if not m or (m.group(1) and int(m.group(1)) != self.number):
            return []
        out = []
        for path in sorted(directory.glob(f"round-{self.number}*.md")):
            text = strip_fences(path.read_text(encoding="utf-8"))
            laps, rounds = LAP_RE.findall(text), ROUND_RE.findall(text)
            if (len(laps) == 1 and len(rounds) == 1
                    and int(rounds[0]) == self.number
                    and int(laps[0]) == int(m.group(2))):
                out.append((path.name, text))
        return out

    @functools.cached_property
    def source_unplaced(self):
        """Why a closing lap of either side does not say which lap it answered,
        or "" (v15 §5b step 5, C54). C51 lets such a lap close, saying only that
        its transcription was not checked. Each lap is asked for the version it
        declares itself, and each side's source for a lap of the other's."""
        ours = self.path.parent
        for label, path in self._closing_laps():
            try:
                text = strip_fences(path.read_text(encoding="utf-8"))
            except OSError:
                return f"{label} could not be read, so what it answered was not"
            declared = PROTOCOL_RE.findall(text)
            if len(declared) != 1 or int(declared[0]) < SOURCE_PLACED_FROM_PROTOCOL:
                continue
            sources = PEER_VERDICT_SOURCE_RE.findall(text)
            where = ours / "inbound" if path == self.path else ours
            if len(sources) == 1 and len(self._laps_named(sources[0], where)) == 1:
                continue
            gave = (f'"{sources[0]}"' if len(sources) == 1
                    else f"{len(sources)} times")
            return (f"{label} gives HANDSHAKE-PEER-VERDICT-SOURCE {gave}, which "
                    f"names no lap of the other side's in round {self.number} that "
                    "this gate can place, so it does not say what it answered "
                    "(§5b step 5, C54)")
        return ""

    def own_verdict_transcription(self, peer_name):
        """v12 §5b step 5: the peer's transcription of THIS gate's verdict.

        Returns (refusal, note). `refusal` is non-None on C50: the candidate
        peer lap's own HANDSHAKE-PEER-VERDICT-SOURCE names a lap of ours, and
        its HANDSHAKE-PEER-VERDICT disagrees with that lap's own
        HANDSHAKE-VERDICT. `note` is non-None on C51: the source names no lap
        of ours we can place, so the transcription was not checked, and the
        gate says so rather than staying silent.

        Step 2 from the other side. Known issue 13: in round 28's close
        rehearsal the peer's gate refused a record under its step 2 that this
        gate closed under step 3, because nothing here read what the peer said
        our verdict was. A lap of ours is placed as step 2 places a peer lap:
        by the filename or "lap N" in the source, then by the lap of that
        number in our own record for this round, and only if exactly one of
        our files declares it.
        """
        directory = self.path.parent
        try:
            text = strip_fences((directory / "inbound" / peer_name)
                                .read_text(encoding="utf-8"))
        except OSError:
            return (None, f"the peer's transcription of our verdict was not "
                          f"checked: inbound/{peer_name} could not be read")
        sources = PEER_VERDICT_SOURCE_RE.findall(text)
        mine = []
        if len(sources) == 1:
            mine = [(name, VERDICT_RE.findall(own))
                    for name, own in self._laps_named(sources[0], directory)]
        if len(mine) != 1 or len(mine[0][1]) != 1:
            return (None, f"the peer's transcription of our verdict was not "
                          f"checked: the HANDSHAKE-PEER-VERDICT-SOURCE of "
                          f"inbound/{peer_name} names no lap of ours this gate "
                          f"can place (v12 §5b step 5, C51)")
        our_name, (our_verdict,) = mine[0]
        theirs = PEER_VERDICT_RE.findall(text)
        transcribed = theirs[0] if len(theirs) == 1 else None
        if transcribed != our_verdict:
            return (f"§5b step 5: inbound/{peer_name} transcribes our verdict "
                    f"as {transcribed or 'nothing'}, but {our_name}, the lap "
                    f"its source names, declares {our_verdict} (C50)", None)
        return (None, None)

    @property
    def v6_active(self):
        """Does THIS FILE ask to be judged by v6?

        Keyed on the file's declared version, as v5_active is. Written while
        this gate implemented 5, when a file declaring 6 never got here because
        C15 and C43 refused the round first, so that landing v6 would be a
        change of PROTOCOL_VERSION and not a rewrite. It was: round 25's
        closing change set the constant to 6 and touched nothing here.
        """
        try:
            return self.protocol is not None and int(self.protocol) >= 6
        except (TypeError, ValueError):
            return False

    @property
    def peer_verdict_resolution(self):
        """v5 §5b. Returns (verdict, source, refusal) for a v5 file.

        `verdict` is what the close should be judged on, `source` says where it
        came from so the gate can print it (C42), and `refusal` is non-None when
        §5b forbids resolving at all.

        THE ONLY THING v5 ADDS IS STEP 3: when the newest peer lap we hold is
        NEWER than the one our own transcription names, the peer's own
        declaration wins. Everything else here exists to keep that safe -- the
        lap must be one we enumerated (C37), it must be released for reading
        (C38), and where the two DO describe the same lap they must agree (C39).

        Returns (None, None, None) for a v4 file, which is how every existing
        path stays byte-identical.
        """
        if not self.v5_active or self.peer_latest is None:
            return (None, None, None)
        peer_verdict, peer_name, peer_ready = self.peer_latest
        # C38, and it fails closed: a lap we cannot establish as released is
        # treated as held. `ready is None` means the file declared nothing.
        if peer_ready is not True:
            state = "no" if peer_ready is False else "not declared"
            return (None, None,
                    f"§5c: {peer_name} is not released for reading "
                    f"(HANDSHAKE-READY-TO-READ: {state}) -- a held lap is not a "
                    f"readable verdict")
        # C37. Under v5, enumeration is a claim we made in our own file, and
        # fetchability is not a substitute for it. Under v6 it is
        # the gate's own record when it decides: peer_latest comes only from
        # our inbound/, which holds laps we filed, so "held" is satisfied by
        # construction and the closing file's INBOUND-HELD is not consulted.
        # v5's reading made step 3 unreachable -- the saving lap is always
        # written after the closing file -- and matched a literal filename.
        if not self.v6_active and not (self.inbound_held
                                       and peer_name in self.inbound_held):
            return (None, None,
                    f"§5b: {peer_name} is not named in our "
                    f"HANDSHAKE-INBOUND-HELD -- we may only resolve from a lap "
                    f"we have declared we hold")
        named = None
        if self.peer_verdict_source:
            m = (PEER_VERDICT_SOURCE_FILE_RE.search(self.peer_verdict_source)
                 or PEER_VERDICT_SOURCE_LAP_RE.search(self.peer_verdict_source))
            if m:
                named = int(m.group(1))
        held_lap = None
        m = re.search(r"lap-(\d+)", peer_name)
        if m:
            held_lap = int(m.group(1))
        # C39 -- same lap, two values, and they disagree. Worse than either
        # alone, because each side can cite one of them.
        if named is not None and held_lap is not None and named == held_lap:
            if self.peer_verdict != peer_verdict:
                return (None, None,
                        f"§5b: we transcribe peer {self.peer_verdict} sourced "
                        f"from lap {named}, but {peer_name} itself declares "
                        f"{peer_verdict}")
            return self._step_5(peer_verdict,
                                f"{peer_name} (agrees with our transcription)",
                                peer_name)
        # C40 -- the peer has spoken since we transcribed. Their file wins, and
        # the gate must print both or the close cannot be audited.
        if named is not None and held_lap is not None and held_lap > named:
            return self._step_5(peer_verdict,
                                f"{peer_name}, which supersedes our transcription "
                                f"of peer lap {named} ({self.peer_verdict})",
                                peer_name)
        # No usable source field: fall back to the v4 reading rather than
        # guessing which lap was meant. C41 is what refuses the file outright.
        return (None, None, None)

    @property
    def stale_peer_verdict(self):
        """True when HANDSHAKE-PEER-VERDICT transcribes a SUPERSEDED peer lap.

        **Found while answering round 9 lap 8, in the gate, about round 9.** Our
        lap 7 declared `PEER-VERDICT: GO`, transcribed from their lap 4, while
        we held their lap 6 declaring `HOLD` -- and said so in its own header.
        This gate reads only our outbox, so it saw GO + GO and printed *"Release
        allowed: every round is closed"* for a round the other side was holding
        open, and had been holding open for two laps.

        That is the exact defect this gate exists to prevent, one axis over.
        Platterpus's gate closed a round off a file whose text said HOLD; ours
        closed one off a peer verdict that was real, correctly transcribed, and
        no longer true. **Transcription was never the weak point -- recency
        was**, and nothing checked it, because the newest peer lap lives in a
        directory the gate did not read.

        `none` is not a failure: rounds 5-7 predate `inbound/` and we hold no
        peer file for them. An absence of evidence is not evidence of staleness,
        so a round with no inbound lap is judged exactly as before.
        """
        if self.peer_latest is None:
            return False
        peer_verdict = self.peer_latest[0]
        return peer_verdict not in CLOSING

    @property
    def why(self):
        if self.peer_only:
            return (f"they opened it and we have not answered -- we hold "
                    f"{self.path.name} and no lap of our own")
        if self.version_refused:
            return "; ".join(self.version_refused)
        if self.own_refusal:
            return (f"{self.path.name} is refused as a file: "
                    + "; ".join(self.own_refusal))
        if self.peer_refusal:
            return (f"the newest peer lap we hold, inbound/{self.peer_latest[1]}, "
                    f"is refused as a file: " + "; ".join(self.peer_refusal)
                    + " -- a refused lap is not a readable verdict")
        if self.grandfathered:
            return "no verdict field, grandfathered by number"
        if self.protocol is not None and int(self.protocol) > PROTOCOL_VERSION:
            return (f"declares HANDSHAKE-PROTOCOL: {self.protocol}, this gate "
                    f"implements {PROTOCOL_VERSION} -- refusing rather than guessing")
        if self.protocol is None:
            return "NO HANDSHAKE-PROTOCOL FIELD -- fails closed"
        wire = self.missing_wire_header()
        if wire:
            return "missing required v2 wire header: " + ", ".join(wire)
        # The three refusals `closed` makes next, in its order. `why` did not
        # report them, so a lap missing a v4 field -- C47's from v8 -- read
        # "versions/pins/testing declared" beside a round that was not closed.
        # Found 2026-10-12 writing the C47 test, which asks `why` to name it.
        v4 = self.missing_v4()
        if v4:
            return "missing required field: " + ", ".join(v4)
        bad = self.bad_override()
        if bad:
            return bad
        if self.over_ceiling:
            return (f"lap {self.lap} is past the {LAP_CEILING}-lap ceiling with "
                    f"no override (R7)")
        if self.tied_with:
            return ("two files declare lap "
                    f"{self.lap}, so there is no order between them: "
                    + ", ".join(self.tied_with)
                    + " -- ambiguity is not a close")
        if self.held:
            return ("NOT RELEASED FOR READING -- HANDSHAKE-READY-TO-READ is not "
                    "`yes`, so this lap is published but not announced and its "
                    "verdict is a draft")
        if self.verdict is None:
            return f"NO VERDICT FIELD, HANDSHAKE-VERDICT, in {self.path.name} -- fails closed"
        if self.verdict == "AMBIGUOUS":
            return (f"{self.path.name} declares HANDSHAKE-VERDICT or HANDSHAKE-LAP "
                    "more than once, or a lap that is not a number: verdict AMBIGUOUS")
        if self.withdrawn and not self.withdrawn_reason:
            return (f"verdict WITHDRAWN in {self.path.name} with no "
                    "HANDSHAKE-WITHDRAWN-REASON (C28)")
        if self.verdict not in CLOSING:
            return f"verdict {self.verdict}"
        if self.peer_fault:
            return self.peer_fault
        # C41, before the resolution below: with either field missing it would
        # name what it resolved from, and not the field.
        untold = [k for k in self.missing_for_close() if "PEER-VERDICT" in k]
        if untold and self.v5_active and self.number >= PEER_LAP_CHECKED_FROM_ROUND:
            return f"{self.path.name} is missing {', '.join(untold)} (C41)"
        # v5 §5b, ABOVE the v4 answers: when this file asks to be judged by 5,
        # "peer verdict OPEN" is no longer the reason for anything -- the
        # resolution is, and a gate that reports the superseded transcription
        # as its reason is telling the reader to go and fix the wrong file.
        if self.v5_active:
            resolved, source, refusal = self.peer_verdict_resolution
            if refusal:
                return refusal
            if resolved is not None and resolved not in CLOSING:
                return (f"peer verdict {resolved} per {self.rule_5b}, resolved from "
                        f"{source}")
            if resolved is not None:
                # Resolved to a close. Skip the v4 peer-verdict branches
                # entirely -- our own transcription is superseded and reporting
                # it here would name a value the close did not rest on. C42.
                missing = self.missing_for_close()
                if missing:
                    return (f"resolved per {self.rule_5b}, but missing "
                            + ", ".join(missing))
                for wrong in (self.source_unplaced, self.pins_disagree,
                              self.misaddressed, self.record_differs):
                    if wrong:
                        return wrong
                return (f"verdict GO, peer {resolved} resolved per {self.rule_5b} "
                        f"from {source}, versions/pins/testing declared")
        if self.peer_verdict is None:
            return "our verdict GO, but no peer verdict declared"
        if self.peer_verdict not in CLOSING:
            return f"our verdict GO, peer verdict {self.peer_verdict}"
        if self.stale_peer_verdict:
            verdict, name = self.peer_latest[0], self.peer_latest[1]
            return (f"we transcribe peer {self.peer_verdict}, but the newest "
                    f"peer lap we hold ({name}) declares {verdict}")
        missing = self.missing_for_close()
        if missing:
            return "both verdicts GO, but missing " + ", ".join(missing)
        for wrong in (self.source_unplaced, self.pins_disagree,
                              self.misaddressed, self.record_differs):
            if wrong:
                return wrong
        if self.v5_active:
            resolved, source, _ = self.peer_verdict_resolution
            if resolved is not None and source:
                # C42. Under §5b the close can rest on a file in the PEER's
                # tree, so a summary that says only "peer GO" hides where the
                # GO came from. An unauditable close is the failure §5 exists
                # to prevent, one level in.
                return (f"verdict GO, peer {resolved} resolved per {self.rule_5b} from "
                        f"{source}, versions/pins/testing declared")
        return "verdict GO, peer GO, versions/pins/testing declared"


def _round_digest():
    spec = importlib.util.spec_from_file_location(
        "round_digest_fences", pathlib.Path(__file__).resolve().parent / "round-digest.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def strip_fences(text):
    """Fenced blocks blanked, line structure kept elsewhere.

    A declaration is a statement the file makes, not one it quotes. Examples,
    templates and conformance tables all legitimately contain field lines at
    column 0, and none of them is a declaration. What a fence IS is v8 §2
    rule 2's answer (E10), asked of the one function every reader of a lap in
    this tree shares, beside the digest; until v8 this gate kept a backtick,
    column-0 regex of its own."""
    return _FENCES.strip_fences(text)


_FENCES = _round_digest()


def read_lap(number, path, text):
    """One file's declarations as a Lap of round `number`, the round it is filed
    under. `text` is the file with its fenced blocks stripped. Ours and the
    peer's are read by this one function, so neither is held to less."""
    verdicts = VERDICT_RE.findall(text)
    declared = ROUND_RE.findall(text)

    # More than one declaration is ambiguous, and picking either one would
    # be a guess. Ambiguity is not a close.
    verdict = verdicts[0] if len(verdicts) == 1 else None
    if len(verdicts) > 1:
        verdict = "AMBIGUOUS"

    declared_number = int(declared[0]) if len(declared) == 1 else None

    # A file with no lap field is lap 1. Two lap declarations are ambiguous
    # and sort last, so ambiguity cannot be hidden behind a later lap.
    laps = LAP_RE.findall(text)
    lap = int(laps[0]) if len(laps) == 1 else (1 if not laps else None)

    # A DECLARATION is the field name at column 0, whatever follows. LAP_RE
    # is strict about the value, so a second declaration reading
    # `HANDSHAKE-LAP: not-a-lap (transport envelope)` matches nothing and
    # the file read as an unambiguous lap. Setting `lap = None` was NOT
    # enough -- that only sorts it last -- so this refuses the VERDICT, the
    # way a doubly-declared verdict is already refused. A container
    # committed under a lap's filename must fail closed loudly, not vanish:
    # excluding it silently would let a round close on its other laps while
    # the record holds a file neither side agrees is one.
    if len(LAP_DECL_RE.findall(text)) != len(laps) or len(laps) > 1:
        lap, verdict = None, "AMBIGUOUS"

    def one(rx):
        hits = rx.findall(text)
        return hits[0] if len(hits) == 1 else None

    lp = Lap(
        number, lap, path, verdict, declared_number,
        peer_verdict=one(PEER_VERDICT_RE),
        peer_version=one(PEER_VERSION_RE),
        peer_pin=one(PEER_PIN_RE),
        our_version=one(OUR_VERSION_RE),
        our_pin=one(OUR_PIN_RE),
        tested=one(TESTED_RE),
        protocol=one(PROTOCOL_RE),
        sender=one(FROM_RE),
        app_version=one(APP_VERSION_RE),
        ripper_version=one(RIPPER_VERSION_RE),
        pin=one(PIN_RE),
        test_pin=one(TEST_PIN_RE),
    )
    # v4 fields, set after construction so the constructor signature stays
    # the v2 one -- Platterpus's gate is a separate implementation and a
    # widened positional signature is the kind of change that only breaks
    # for whoever tries to share code later.
    lp.inbound_held = one(INBOUND_RE)
    lp.inbound_observed = one(OBSERVED_RE)
    lp.peer_verdict_source = one(PEER_VERDICT_SOURCE_RE)
    lp.digest = one(DIGEST_RE)
    lp.to_repo = one(TO_REPO_RE)
    lp.from_repo = one(FROM_REPO_RE)
    lp.from_commit = one(FROM_COMMIT_RE)
    lp.to_version = one(TO_VERSION_RE)
    lp.withdrawn_reason = one(WITHDRAWN_REASON_RE)
    lp.override = one(OVERRIDE_RE)
    lp.override_by = one(OVERRIDE_BY_RE)
    lp.override_why = one(OVERRIDE_WHY_RE)
    lp.agreed_changes = one(AGREED_CHANGES_RE)
    return lp


def load_rounds(directory=None, every_lap=False):
    """Latest lap per round, or every lap when every_lap is set.

    Closure is a property of a round, so the default collapses each round to
    its latest lap. Well-formedness is a property of a FILE -- PROTOCOL.md C9
    refuses an individual file missing a required header -- and applying a
    per-file rule per-round-latest lets a malformed earlier lap through. That
    is not hypothetical: round-8 laps 1 and 3 went out missing three required
    fields and would still not have been caught by a check built on the
    default, because lap 5 superseded them.
    """
    # Resolved at call time, not bound at definition time. A default of
    # `directory=HANDSHAKE_DIR` captures the module-level value when the
    # function is defined, so any caller that points the gate at a different
    # record -- a test, a check of another checkout -- silently gets the real
    # one instead and its result is about the wrong files.
    if directory is None:
        directory = HANDSHAKE_DIR
    all_laps = []
    # Two kinds of refusal, and the protocol names both. C15/C43 refuse the
    # ROUND: a file declaring rules this gate does not implement makes every
    # file of it ungradable here (C43: "refuse the round, naming the file").
    # C29 and C46 refuse the FILE: their subject is a lap, and nothing in either
    # row reaches the laps after it. Until round 32 this gate attached both
    # kinds to every lap of the round, so a refused lap -- immutable once sent
    # (§4a) -- kept its round from closing on any later lap, for ever.
    # Platterpus found it, round 32 lap 6 S6, against our lap 5's own output.
    refused_by_round = {}
    refused_files = {}
    versions_by_round = {}
    for path in sorted(directory.glob("round-*.md")):
        m = re.match(r"round-(\d+)", path.name)
        if not m:
            continue
        text = strip_fences(path.read_text(encoding="utf-8"))
        lp = read_lap(int(m.group(1)), path, text)
        all_laps.append(lp)
        reason = version_refusal(text)
        if reason:
            refused_by_round.setdefault(lp.number, []).append(
                f"{path.name}: {reason}")
        else:
            reason = next_lap_refusal(text)
            if reason:
                refused_files.setdefault(lp.number, {}).setdefault(
                    path.name, []).append(reason)
        versions_by_round.setdefault(lp.number, []).append(
            (lp.lap, declared_version(text), path.name))

    # A round's state is its latest lap. An unparseable lap number sorts to the
    # end so it cannot be shadowed by a well-formed earlier one.
    latest = {}
    for lp in all_laps:
        cur = latest.get(lp.number)
        if cur is None or lp.lap is None or (cur.lap is not None and lp.lap > cur.lap):
            latest[lp.number] = lp

    # Two files declaring the SAME lap have no order between them, and the loop
    # above resolved that by keeping whichever `sorted()` yielded first -- i.e.
    # by FILENAME. Measured, not feared: with a lap 34 declaring HOLD and
    # another lap 34 declaring GO, the gate reported the GO and allowed a
    # release, purely because that file's name sorted earlier. It is the exact
    # defect Platterpus found in their own gate in round 7 lap 17, which we
    # believed we did not share because our comparison is on the declared
    # number rather than the stem -- true, and it does not help when the
    # declared numbers are equal.
    #
    # Equal lap numbers are ambiguous, and ambiguity is not a close. This
    # matters now because blind concurrent laps -- both sides reading one rig
    # artifact without seeing each other -- produce exactly this shape.
    for number, win in latest.items():
        if win.lap is None:
            continue
        tied = [lp for lp in all_laps if lp.number == number and lp.lap == win.lap]
        if len(tied) > 1:
            win.verdict = "AMBIGUOUS-LAP"
            win.tied_with = sorted(lp.path.name for lp in tied)
    # The newest PEER lap we hold per round, from inbound/. Read here rather
    # than left to the caller because the alternative is what shipped: a gate
    # that reads only our own outbox and cannot tell a current peer verdict
    # from a superseded one. See Lap.stale_peer_verdict.
    peer_latest = {}
    peer_laps = {}
    peer_unreadable = {}
    for path in sorted((directory / "inbound").glob("round-*.md")):
        text = strip_fences(path.read_text(encoding="utf-8"))
        # Before the ambiguity skip below: a file we cannot read unambiguously
        # is still a file in this round, and one declaring rules we do not
        # implement makes the round ungradable whatever else it says. Keyed on
        # the filename's round, as our own files are.
        fm = re.match(r"round-(\d+)", path.name)
        reason = version_refusal(text)
        if fm and reason:
            refused_by_round.setdefault(int(fm.group(1)), []).append(
                f"inbound/{path.name}: {reason}")
        elif fm:
            reason = next_lap_refusal(text)
            if reason:
                refused_files.setdefault(int(fm.group(1)), {}).setdefault(
                    f"inbound/{path.name}", []).append(reason)
        if fm:
            ilaps = LAP_RE.findall(text)
            versions_by_round.setdefault(int(fm.group(1)), []).append(
                (int(ilaps[0]) if len(ilaps) == 1 else None,
                 declared_version(text), f"inbound/{path.name}"))
        nums, laps, verdicts = (ROUND_RE.findall(text), LAP_RE.findall(text),
                                VERDICT_RE.findall(text))
        # Same ambiguity rule as our own laps: a field declared twice is not
        # resolved by taking the first, so a peer file we cannot read
        # unambiguously is never guessed at. Before PEER_LAP_CHECKED_FROM_ROUND
        # it was skipped; from it, one filed under a lap's name is that lap,
        # unreadable, in the place its name gives it.
        filed = re.fullmatch(r"round-(\d+)-lap-(\d+)\.md", path.name)
        fault = "; ".join(
            f"it declares {what} {len(got)} times" if len(got) != 1
            else f"it declares {what}: {got[0]} and is filed under round {filed.group(1)}"
            for what, got in (("HANDSHAKE-ROUND", nums),
                              ("HANDSHAKE-LAP", LAP_DECL_RE.findall(text)),
                              ("HANDSHAKE-VERDICT", verdicts))
            if len(got) != 1 or (what == "HANDSHAKE-ROUND" and filed
                                 and int(got[0]) != int(filed.group(1))))
        if not fault and not (len(nums) == len(laps) == len(verdicts) == 1):
            fault = ("its HANDSHAKE-ROUND, HANDSHAKE-LAP or HANDSHAKE-VERDICT has "
                     "a value this gate does not read")
        if filed and int(filed.group(1)) >= PEER_LAP_CHECKED_FROM_ROUND and fault:
            n, lap, verdict = int(filed.group(1)), int(filed.group(2)), UNREADABLE
            peer_unreadable.setdefault(n, {})[path.name] = fault
        elif not (len(nums) == len(laps) == len(verdicts) == 1):
            continue
        else:
            n, lap, verdict = int(nums[0]), int(laps[0]), verdicts[0]
        # v5 §5c needs the peer lap's OWN released state, so it is read here
        # beside the verdict rather than re-derived later from a path. A file
        # declaring neither yes nor no yields None, which §5b treats as held.
        rr = READY_TO_READ_RE.search(text)
        ready = None if rr is None else (rr.group(1) == "yes")
        if n not in peer_latest or lap > peer_latest[n][0]:
            peer_latest[n] = (lap, verdict, path.name, ready)
        peer_laps.setdefault(n, []).append((lap, verdict, path.name, ready))
    for lp in all_laps:
        got = peer_latest.get(lp.number)
        if got:
            lp.peer_latest = (got[1], got[2], got[3])
        lp.peer_unreadable = peer_unreadable.get(lp.number, {})

    # A round that exists ONLY in inbound/ is a round they opened and we have
    # not answered -- and it was INVISIBLE here, because this loader only ever
    # enumerated our own files. Measured on a record holding a closed round of
    # ours plus an unanswered peer-opened round: the gate listed one round and
    # said "Release allowed".
    #
    # It is the mirror of the defect Platterpus reported in round 9 lap 10 §C2
    # -- their gate could never CLOSE a round we opened, ours could not SEE one
    # they opened -- and ours fails in the worse direction. Theirs refused a
    # release that should have been allowed; ours allows one during a round
    # that is unambiguously open, since we have not even replied to it.
    #
    # Found by writing the test for THEIR hazard against our gate. The hazard
    # itself did not reproduce; the neighbouring one did.
    for number, (lap, verdict, name, ready) in sorted(peer_latest.items()):
        if number in latest:
            continue
        synthetic = Lap(number, lap, (directory / "inbound" / name), None, None)
        synthetic.peer_only = True
        synthetic.peer_latest = (verdict, name, ready)
        latest[number] = synthetic
        all_laps.append(synthetic)

    # C29, ours and theirs in one sequence by declared lap number. Before this
    # the inbound loader never read a peer lap's version, so their lap 2
    # declaring 4 after our lap 1 declared 5 closed round 24 in a dry run
    # (docs/history/KNOWN-ISSUES-2026-10-21.md, "Our gate has four defects",
    # item 3). A lap with
    # no readable number or version is left to the checks that already refuse
    # it, rather than guessed into the order.
    for number, seq in versions_by_round.items():
        if number is None or number < C29_FROM_ROUND:
            continue
        high = None
        for lap_no, version, label in sorted(
                (x for x in seq if x[0] is not None and x[1] is not None),
                key=lambda x: (x[0], x[2])):
            if high is not None and version < high[0]:
                refused_files.setdefault(number, {}).setdefault(
                    label, []).append(
                    f"declares HANDSHAKE-PROTOCOL: {version}, lower "
                    f"than {high[1]}'s {high[0]} -- C29, a lap may not "
                    f"under-declare the rules it is read by")
            if high is None or version > high[0]:
                high = (version, label)

    for lp in all_laps:
        lp.version_refused = list(refused_by_round.get(lp.number, []))
        lp.refused_files = {k: list(v) for k, v in
                            refused_files.get(lp.number, {}).items()}

    # C13a, as v6 amends it. A terminal state is final (§4a): once a round is
    # CLOSED or WITHDRAWN, a later lap of either side declaring a DIFFERENT
    # verdict is an illegal transition, so the FILE is refused and the round
    # stays where it was. A later lap declaring the same verdict is the second
    # side's closing lap under §5b and no transition at all.
    #
    # Until round 31 this gate did v2's thing: the later lap became the round's
    # state and the round read open. KNOWN_DIVERGENCES carried it, latent on
    # the real record, and our round 31 lap 1 S25 said it would go before our
    # closing lap of that round.
    for number, win in list(latest.items()):
        if win.peer_only:
            continue
        ours = [lp for lp in all_laps
                if lp.number == number and lp.lap is not None and not lp.peer_only]
        hit = c13a_terminal(ours, peer_laps.get(number, []))
        if hit is None:
            continue
        term, k, judged_with = hit
        refused = [f"{lp.path.name} declares {lp.verdict} after the round was "
                   f"{term_state(term)} at lap {k}"
                   for lp in ours
                   if lp.lap > k and not lp.held and lp.verdict != term.verdict]
        # A lap of theirs counts only when it declares itself released, as
        # C38 reads one for step 3: a held lap declares nothing, and one that
        # cannot be established as released is treated as held.
        refused += [f"inbound/{name} declares {verdict} after the round was "
                    f"{term_state(term)} at lap {k}"
                    for lap_no, verdict, name, ready in peer_laps.get(number, [])
                    if lap_no > k and (ready is True or verdict == UNREADABLE)
                    and verdict != term.verdict]
        if refused:
            term.c13a_refused = [
                f"C13a, an illegal transition, so the file is refused and the "
                f"round stays {term_state(term)}: {r}" for r in refused]
            term.peer_latest = judged_with
            latest[number] = term

    if every_lap:
        return sorted(all_laps, key=lambda lp: (lp.number or 0, lp.lap or 0,
                                                lp.path.name))
    return [latest[k] for k in sorted(latest)]


def term_state(lp):
    return "WITHDRAWN" if lp.withdrawn else "CLOSED"


def c13a_terminal(ours, peer_laps):
    """The lap of ours at which a round first became terminal, and the lap
    number at which it did, or None. Replayed in one sequence by declared lap
    number, ours and theirs, because a §5b step 3 close happens on THEIR lap:
    at each point our newest lap is judged against their newest lap up to it.
    Returns the peer lap it was judged with too, and restores every lap's
    peer_latest: the caller applies it only when C13a refuses a file, so a
    round with no illegal lap is judged exactly as before."""
    points = sorted({lp.lap for lp in ours} | {p[0] for p in peer_laps})
    saved = [(lp, lp.peer_latest) for lp in ours]
    hit = None
    try:
        for k in points:
            mine = [lp for lp in ours if lp.lap <= k]
            if not mine:
                continue
            t = max(mine, key=lambda lp: lp.lap)
            theirs = [p for p in peer_laps if p[0] <= k]
            newest = max(theirs, key=lambda p: p[0]) if theirs else None
            t.peer_latest = (newest[1], newest[2], newest[3]) if newest else None
            if t.closed:
                hit = (t, k, t.peer_latest)
                break
    finally:
        for lp, pl in saved:
            lp.peer_latest = pl
    return hit


def check(rounds, split=False):
    """Returns (ok, problems). Problems are reasons a release is not allowed.

    With split=True, returns (defects, still_open) instead: faults in the
    record itself, and rounds that are merely open. From protocol 8 only the
    first refuses a release (§6b, E1, C19 as amended); an open round is
    printed, never quiet, and is not a reason (E9)."""
    problems = []
    still_open = []
    for r in rounds:
        # A peer-opened round we have not answered has no file of ours, so
        # every per-file check below would report on THEIR file against OUR
        # requirements. One problem, naming the real one.
        if r.peer_only:
            still_open.append(
                f"round {r.number} is not closed ({r.why}): {r.path.name}")
            continue
        if r.lap is None:
            problems.append(
                f"round {r.number} has an ambiguous HANDSHAKE-LAP declaration: "
                f"{r.path.name}"
            )
        wire = r.missing_wire_header()
        if wire:
            problems.append(
                f"round {r.number} ({r.path.name}) is missing required v2 wire "
                f"header fields: {', '.join(wire)}"
            )
        for msg in r.c13a_refused:
            problems.append(f"round {r.number}: {msg}")
        if not r.closed:
            still_open.append(f"round {r.number} is not closed ({r.why}): {r.path.name}")
        elif r.withdrawn:
            # v4 §4b, C27. WITHDRAWN is terminal -- the round is over and no
            # further lap can reopen it -- but it records NO agreement, so a
            # release must never name it. Without this, WITHDRAWN is a way to
            # get past "no release while a round is open" by ending the round
            # instead of closing it, which is worse than not having the state.
            problems.append(
                f"round {r.number} is WITHDRAWN, not closed by agreement, so no "
                f"release may name it: {r.path.name}"
                + (f" -- {r.withdrawn_reason}" if r.withdrawn_reason else ""))
        bad = r.bad_override()
        if bad:
            problems.append(f"round {r.number} ({r.path.name}): {bad}")
        miss4 = r.missing_v4()
        if miss4:
            problems.append(
                f"round {r.number} ({r.path.name}) is missing required v4 "
                f"fields: {', '.join(miss4)}")
        # A file that declares a different round number than its name is a
        # bookkeeping error that would make any per-round claim unresolvable.
        if r.declared_number is not None and r.declared_number != r.number:
            problems.append(
                f"round {r.number} declares HANDSHAKE-ROUND: {r.declared_number} "
                f"but is named {r.path.name}"
            )
        elif r.verdict is not None and r.declared_number is None:
            problems.append(
                f"round {r.number} has a verdict but no unambiguous "
                f"HANDSHAKE-ROUND declaration: {r.path.name}"
            )
    if split:
        return problems, still_open
    problems = problems + still_open
    return (not problems), problems


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release-gate", action="store_true",
                    help="exit non-zero if a release is not permitted")
    ap.add_argument("--prerelease", action="store_true",
                    help="protocol 7 and earlier: permit a BETA/pre-release "
                         "while a round is open, after printing every open "
                         "round; from protocol 8 every release is permitted "
                         "over an open round and this changes nothing")
    args = ap.parse_args()

    rounds = load_rounds()
    # R2 needs every lap of each round, not just the latest: CLOSE-BY is set in
    # lap 1 and the latest lap is rarely lap 1. Loaded separately so the
    # closure logic above is untouched by a field that must not affect it.
    laps_by_round = {}
    for lap in load_rounds(every_lap=True):
        laps_by_round.setdefault(lap.number, []).append(lap)
    for group in laps_by_round.values():
        group.sort(key=lambda l: (l.lap is None, l.lap))
    now = datetime.datetime.now(datetime.timezone.utc)
    if not rounds:
        print("release-gate: no round files found -- refusing rather than "
              "reporting an empty record as agreement", file=sys.stderr)
        return 1

    ok, problems = check(rounds)

    print("Handshake rounds:")
    for r in rounds:
        state = "closed" if r.closed else "OPEN"
        lap = f"lap {r.lap}" if r.lap is not None else "lap ?"
        print(f"  round {r.number} ({lap}, {r.path.name}): {state:6}  ({r.why})")
        # Every file the round refuses as a file, every time: it no longer
        # holds the round, and a refusal nobody prints is one nobody made.
        for label, reasons in sorted(r.refused_files.items()):
            for reason in reasons:
                print(f"      refused file: {label}: {reason}")
        # §5a: both values, every time the state is printed. Silence about a
        # digest reads the same as a matching one.
        for label, status, declared, computed in r.record_answers:
            print(f"      record: {label} "
                  + (f"declares {declared[0]} over {declared[1]}, recomputed "
                     f"{computed[0]} over {computed[1]}" if declared
                     else f"declares no digest this gate reads ({status})"))
        if r.override and not r.bad_override():
            # C32: every time the state is printed, not once. An override
            # that becomes invisible after the session that made it is
            # indistinguishable from the rule never having existed.
            print(f"      OVERRIDE {r.override} — by {r.override_by} "
                  f"— {r.override_why}")
        if r.test_pin_is_declared_none():
            # Printed rather than passed over: "declared none" and "field
            # absent" are different claims, and the round's record should show
            # which one it made.
            print("      no test pin -- declared `none`, which is an answer "
                  "and not a build")
        elif r.test_pin:
            print(f"      test pin {r.test_pin} -- for the rig to gather "
                  f"evidence; NOT a release and does not close this round")
        for line in close_by_lines(laps_by_round.get(r.number, [r]),
                                   r.closed or r.withdrawn, now):
            print(line)
    print()

    if ok:
        print("Release allowed: every round is closed.")
        return 0

    # Protocol 8 (§6b, E1; C19 as amended; our side of E9). A release claims
    # its own side's testing and nothing more: what refuses one is the whole
    # suite failing on the release commit from a clean checkout, recorded by
    # tools/record-release-suite.py, not a round being open. Joint
    # verification is claimed by the consumer's approved pin, which moves only
    # on a close. So an open round is printed, first and every time, and
    # permits; a fault in the record itself still refuses, because a gate that
    # cannot read its record cannot say which rounds are open.
    if PROTOCOL_VERSION >= 8:
        defects, still_open = check(rounds, split=True)
        if not defects:
            print("Release permitted (PROTOCOL.md v8 §6b): a release claims "
                  "this side's own testing, and its suite on the release "
                  "commit from a clean checkout is what refuses one. Open:")
            for p in still_open:
                print(f"  - {p}")
            return 0
        problems = defects + still_open

    print("Release NOT allowed:")
    for p in problems:
        print(f"  - {p}")
    print()
    print("A round closes when the other side's verification file agrees and "
          "this tree's round file declares HANDSHAKE-VERDICT: GO.")

    # A pre-release is permitted with a round open; a stable one is not.
    #
    # Adopted from Platterpus round 7 lap 7, and it is the same argument as
    # HANDSHAKE-TEST-PIN one level up: what the gate protects is the claim a
    # STABLE release makes -- that the pair was jointly verified. A beta makes
    # no such claim. It ships saying so, and every rip it produces carries
    # "NOT a released build" in its own log. Refusing it would not protect
    # anyone; it would guarantee the round can never close, because the
    # evidence a close requires can only come from running the thing.
    #
    # The open rounds are printed FIRST and unconditionally, so permitting a
    # beta is never quiet.
    if args.prerelease and PROTOCOL_VERSION < 8:
        print()
        print("PRE-RELEASE permitted: the rounds above are open, and a beta "
              "claims no joint verification. A STABLE release is still "
              "refused.")
        return 0

    return 1 if args.release_gate else 0


if __name__ == "__main__":
    sys.exit(main())
