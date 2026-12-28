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

"""Tests for tools/release-gate.py.

Every case here is a way the gate could wrongly permit a release. Platterpus's
round-7 verification section 11 supplied four of them from their own gate's
failure; the rest are the shapes this repo has already got wrong elsewhere.

The one that matters most is test_prose_about_a_verdict_is_not_a_verdict: a
mid-round file whose text says "this is not a closing GO" must not close the
round because a matcher found GO somewhere in it. Their gate closed a round off
a file that said HOLD in its first paragraph.
"""

import hashlib
import importlib.util
import json
import re
import pathlib
import sys
import tempfile

import quiet_git  # noqa: F401  (no git tidies up behind this test)

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "release_gate", HERE.parent / "tools" / "release-gate.py")
rg = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rg)

failures = 0


def check(cond, msg):
    global failures
    if not cond:
        failures += 1
        print(f"FAIL: {msg}", file=sys.stderr)


def gate(files):
    """Build a throwaway handshake dir and return (ok, problems)."""
    return rg.check(resolve(files))


def resolve(files):
    """The rounds as the gate resolves them, before check() judges them.

    Separate from gate() because "the gate refused" and "the gate picked the
    right lap" are different claims, and a test that only asserts refusal can
    be satisfied by an unrelated guard. One was: the ordering test below
    passed with the ordering rule reverted, because a second guard caught the
    same fixture for a different reason.
    """
    d = pathlib.Path(tempfile.mkdtemp())
    for name, body in files.items():
        (d / name).write_text(body, encoding="utf-8")
    return rg.load_rounds(d)


# A complete, closing round: both verdicts GO, both identities, and testing
# declared. Anything less must not close -- see the tests below, one per field.
# The v2 wire header, required from round 8 on. Every fixture below uses round
# 9, so it carries these; the round-7 exemption is tested separately.
WIRE = ("HANDSHAKE-FROM: cyanrip-fork\n"
        "HANDSHAKE-APP-VERSION: platterpus 0.6.4\n"
        "HANDSHAKE-RIPPER-VERSION: cyanrip 0.9.4-rc1+platterpus.5 (platterpus-fork-gbbb2222)\n"
        "HANDSHAKE-PIN: bbb2222\n"
        # v4 §3a, required from round 9. Carried by every fixture rather than
        # only the v4 ones: they are ignored before round 9, so a fixture that
        # has them tests the rule it means to test instead of tripping over an
        # unrelated one.
        "HANDSHAKE-FROM-REPO: https://github.com/rmccann-hub/cyanrip\n"
        "HANDSHAKE-FROM-COMMIT: bbb2222\n"
        "HANDSHAKE-TO-REPO: https://github.com/rmccann-hub/Platterpus\n"
        "HANDSHAKE-TO-VERSION: platterpus 0.6.4\n"
        "HANDSHAKE-INBOUND-HELD: none\n")

GO = ("HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 1\n" + WIRE +
      "HANDSHAKE-VERDICT: GO\n"
      "HANDSHAKE-PEER-VERDICT: GO\n"
      "HANDSHAKE-PEER-VERSION: platterpus/0.6.4\n"
      "HANDSHAKE-PEER-PIN: abc1234\n"
      "HANDSHAKE-OUR-VERSION: 0.9.4-rc1+platterpus.4\n"
      "HANDSHAKE-OUR-PIN: def5678\n"
      "HANDSHAKE-TESTED: T1-T14 on both builds, rig session 2026-08-04\n"
      "\n# round 9\n")


def test_our_go_alone_does_not_close():
    """Covers: C1"""
    # The core of an affirmative handshake: our GO is a statement about our
    # tree, not agreement. Silence from the other side is not consent.
    body = "\n".join(l for l in GO.splitlines()
                     if not l.startswith("HANDSHAKE-PEER-VERDICT"))
    ok, probs = gate({"round-9.md": body})
    check(not ok, "our GO alone must not close a round")
    check(any("no peer verdict" in p for p in probs),
          f"should say the peer verdict is missing: {probs}")


def test_peer_hold_blocks_our_go():
    """Covers: C2"""
    ok, probs = gate({"round-9.md": GO.replace("HANDSHAKE-PEER-VERDICT: GO",
                                               "HANDSHAKE-PEER-VERDICT: HOLD")})
    check(not ok, "a peer HOLD must block even when we say GO")
    check(any("peer verdict HOLD" in p for p in probs), f"should name it: {probs}")


def test_close_requires_every_identity_and_testing_field():
    """Covers: C3, C4"""
    # One test per field, generated, so adding a required field cannot be
    # forgotten here -- and so the gate must name which one is absent.
    for field in ("HANDSHAKE-PEER-VERSION", "HANDSHAKE-PEER-PIN",
                  "HANDSHAKE-OUR-VERSION", "HANDSHAKE-OUR-PIN",
                  "HANDSHAKE-TESTED"):
        body = "\n".join(l for l in GO.splitlines()
                         if not l.startswith(field + ":"))
        ok, probs = gate({"round-9.md": body})
        check(not ok, f"a close without {field} must be refused")
        check(any(field in p for p in probs),
              f"the refusal should name {field}: {probs}")


def test_untested_round_cannot_close():
    """Covers: C4"""
    # Stated separately from the loop because it is the rule the maintainer
    # asked for by name: no release without proper testing, ever.
    body = "\n".join(l for l in GO.splitlines()
                     if not l.startswith("HANDSHAKE-TESTED:"))
    ok, _ = gate({"round-9.md": body})
    check(not ok, "a round with no declared testing must never close")


def test_complete_two_sided_round_does_close():
    """Covers: C16"""
    # The gate must still be satisfiable, or it is not a gate, it is a wall.
    ok, probs = gate({"round-9.md": GO})
    check(ok, f"a complete two-sided tested round should close: {probs}")


def lap(n, round_no, verdict, complete=False):
    """A lap file. complete=True adds the peer/identity/testing fields a close
    requires, so a test can distinguish "this lap says GO" from "this lap is a
    valid close" -- they are different things now."""
    head = (f"HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: {round_no}\nHANDSHAKE-LAP: {n}\n"
            + WIRE + f"HANDSHAKE-VERDICT: {verdict}\n")
    if complete:
        head += ("HANDSHAKE-PEER-VERDICT: GO\n"
                 "HANDSHAKE-PEER-VERSION: platterpus/0.6.4\n"
                 "HANDSHAKE-PEER-PIN: abc1234\n"
                 "HANDSHAKE-OUR-VERSION: 0.9.4-rc1+platterpus.4\n"
                 "HANDSHAKE-OUR-PIN: def5678\n"
                 "HANDSHAKE-TESTED: T1-T14 both builds\n")
    return head + f"\n# round {round_no} lap {n}\n"


def test_latest_lap_decides_and_can_close():
    """Covers: C16"""
    # Lap 1 opened; lap 2 closes. The round must close WITHOUT going back and
    # editing lap 1 -- a file already sent must never be retroactively rewritten.
    ok, probs = gate({"round-9.md": lap(1, 9, "OPEN"),
                      "round-9-lap2.md": lap(2, 9, "GO", complete=True)})
    check(ok, f"a later complete GO lap must close the round: {probs}")


def test_a_later_go_lap_that_is_incomplete_does_not_close():
    # Guards against the fix above being read as "a later GO always wins".
    ok, _ = gate({"round-9.md": lap(1, 9, "OPEN"),
                  "round-9-lap2.md": lap(2, 9, "GO")})
    check(not ok, "a later GO lap missing the peer fields must not close")


def test_a_hold_after_a_go_that_did_not_close_governs():
    """Covers: C13"""
    # C13's own case: lap 1 said GO but was NOT a close (no peer verdict, no
    # identity fields), lap 2 says HOLD. The round was never closed and the
    # latest lap governs. Until 2026-09-23 the test claiming C13 built the
    # OTHER case -- a complete close followed by a HOLD -- which is C13a's, and
    # asserted the v2 reopen that v3 removed. The one below keeps that fixture
    # and says what it is.
    ok, probs = gate({"round-9.md": lap(1, 9, "GO"),
                      "round-9-lap2.md": lap(2, 9, "HOLD")})
    check(not ok and any("HOLD" in p for p in probs),
          f"a HOLD after a GO that never closed must govern: {probs}")


def test_a_different_verdict_after_a_close_is_refused_and_the_round_stays_closed():
    """Covers: C13a

    A terminal state is final (§4a). Until round 31 this gate did v2's thing:
    the HOLD became the round's state and the round read open, which refused a
    release for the wrong reason and would have reopened a closed round.
    Asserted on what the gate RESOLVED as well as on the refusal, because a
    refusal alone is satisfied by the old behaviour too.
    """
    files = {"round-9.md": lap(1, 9, "GO", complete=True),
             "round-9-lap2.md": lap(2, 9, "HOLD")}
    (r,) = resolve(files)
    check(r.closed and r.path.name == "round-9.md",
          f"a HOLD after a complete close became the round's state: "
          f"{r.path.name}, closed={r.closed}")
    ok, probs = gate(files)
    check(not ok and any("C13a" in p and "round-9-lap2.md" in p for p in probs),
          f"the HOLD after a complete close was not refused as a file: {probs}")

    # The same verdict is not a transition: under §5b it is the second side's
    # closing lap, and all six such laps on the real record are this shape.
    ok, probs = gate({"round-9.md": lap(1, 9, "GO", complete=True),
                      "round-9-lap2.md": lap(2, 9, "GO", complete=True)})
    check(ok, f"a later GO after a close was refused: {probs}")

    # WITHDRAWN is terminal too, and a GO after it is no more legal than a HOLD
    # after a close.
    w = lap(1, 9, "WITHDRAWN").replace(
        "HANDSHAKE-VERDICT: WITHDRAWN\n",
        "HANDSHAKE-VERDICT: WITHDRAWN\n"
        "HANDSHAKE-WITHDRAWN-REASON: the rig disc was destroyed\n")
    (r,) = resolve({"round-9.md": w,
                    "round-9-lap2.md": lap(2, 9, "GO", complete=True)})
    check(r.withdrawn and any("round-9-lap2.md" in m for m in r.c13a_refused),
          f"a GO after a WITHDRAWN round was not refused: {r.path.name}, "
          f"{r.c13a_refused}")


def test_a_peer_lap_after_a_close_is_refused_too():
    """Covers: C13a

    Either side's lap can be the illegal one. Our lap 3 closes on their lap 2;
    their released lap 4 then says HOLD. The round stays closed, judged with
    the lap it closed on, and their file is refused by name. A HELD lap of
    theirs declares nothing, so it is no transition.
    """
    def record(lap4_ready):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "inbound").mkdir()
        (d / "round-09-lap-01.md").write_text(lap(1, 9, "OPEN"), encoding="utf-8")
        (d / "round-09-lap-03.md").write_text(lap(3, 9, "GO", complete=True),
                                              encoding="utf-8")
        peer = ("HANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: {}\nHANDSHAKE-VERDICT: {}\n"
                "HANDSHAKE-READY-TO-READ: {}\n")
        (d / "inbound" / "round-09-lap-02.md").write_text(
            peer.format(2, "GO", "yes"), encoding="utf-8")
        (d / "inbound" / "round-09-lap-04.md").write_text(
            peer.format(4, "HOLD", lap4_ready), encoding="utf-8")
        return rg.load_rounds(d)

    (r,) = record("yes")
    check(r.closed and any("inbound/round-09-lap-04.md" in m
                           for m in r.c13a_refused),
          f"their HOLD after the close was not refused, or reopened the "
          f"round: closed={r.closed}, {r.c13a_refused}")
    ok, probs = rg.check([r])
    check(not ok and any("C13a" in p for p in probs),
          f"the refused file did not reach the gate's problems: {probs}")

    (r,) = record("no")
    check(not r.c13a_refused,
          f"a held lap of theirs was refused as a transition: {r.c13a_refused}")


def test_lap_order_is_by_declaration_not_filename():
    # Constructed so filename order and declared order DISAGREE, or the test
    # cannot discriminate between the two implementations.
    #   by name:        round-9-lap2.md < round-9.md  ('-' sorts before '.')
    #                   -> last-by-name is round-9.md, verdict GO   -> allowed
    #   by declaration: lap 3 > lap 2
    #                   -> latest is round-9-lap2.md, verdict HOLD  -> blocked
    ok, _ = gate({"round-9.md": lap(2, 9, "GO", complete=True),
                  "round-9-lap2.md": lap(3, 9, "HOLD")})
    check(not ok, "latest lap must come from the declared number, not the name")


def test_two_files_declaring_one_lap_are_ambiguous_not_a_close():
    """Round 7 lap 34, from the blind-exchange design.

    Two files declaring the SAME lap have no order between them. The resolver
    kept whichever `sorted()` yielded first -- i.e. by FILENAME -- which is the
    defect Platterpus found in their own gate in lap 17. We believed we did not
    share it because we compare declared numbers rather than stems. True, and
    useless when the declared numbers are equal.

    Measured before it was fixed: a lap 34 HOLD and a lap 34 GO in one
    directory reported the GO and ALLOWED a release, decided purely by name.
    """
    ok, probs = gate({"round-9.md": lap(1, 9, "OPEN"),
                      "round-9-lapA.md": lap(2, 9, "GO", complete=True),
                      "round-9-lapB.md": lap(2, 9, "HOLD")})
    check(not ok, f"two files declaring one lap must not close: {probs}")
    check(any("no order between them" in p for p in probs),
          f"the refusal must name the collision, not just say 'not closed': {probs}")


def test_a_lap_collision_blocks_even_when_both_halves_agree():
    """Guards the fix above against being narrowed to 'only when they differ'.

    Two concurrent GOs are still two documents with no order between them, and
    neither has seen the other. Ambiguity is not a close even when the two
    happen to agree -- otherwise the check passes exactly when it is not needed.
    """
    ok, _ = gate({"round-9.md": lap(1, 9, "OPEN"),
                  "round-9-lapA.md": lap(2, 9, "GO", complete=True),
                  "round-9-lapB.md": lap(2, 9, "GO", complete=True)})
    check(not ok, "two concurrent GO laps must still not close the round")


def test_a_collision_below_the_latest_lap_is_harmless():
    """The converse, or the fix would freeze the record permanently.

    Once a genuinely later lap exists -- the rejoin, written by someone who has
    seen both halves -- it supersedes the concurrent pair legitimately and the
    round can close again. Without this, one blind exchange would make a round
    unclosable forever.
    """
    ok, probs = gate({"round-9-lapA.md": lap(2, 9, "HOLD"),
                      "round-9-lapB.md": lap(2, 9, "HOLD"),
                      "round-9-lapC.md": lap(3, 9, "GO", complete=True)})
    check(ok, f"a later rejoin lap must supersede a concurrent pair: {probs}")


def test_a_first_go_is_expressible():
    """A GO whose peer has not GO'd yet must be *sayable*, not malformed.

    Platterpus's round 7 lap 23 §H reports a deadlock: their conformance
    checker refuses a file declaring GO while HANDSHAKE-PEER-VERDICT is HOLD,
    on the reading that "a GO that cannot close is worth saying at check time".
    Both sides need a closable GO; a GO is closable only once the peer has
    GO'd; so neither can go first and a round that reaches agreement can never
    record it.

    Ours does not have that hole, and this pins the difference rather than
    leaving it to be rediscovered. Two separate properties, and conflating them
    is what produced the deadlock:

      * the file is ACCEPTED -- it is a well-formed declaration;
      * the round does NOT close -- a close still needs both verdicts.

    Asserting only the second would pass against an implementation that
    rejected the file outright, which is exactly their failure.
    """
    files = {"round-09-lap-01.md":
             ("HANDSHAKE-PROTOCOL: 2\nHANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 1\n"
              + WIRE
              + "HANDSHAKE-VERDICT: GO\n"
                "HANDSHAKE-PEER-VERDICT: HOLD\n"
                "HANDSHAKE-PEER-VERSION: platterpus/0.6.4b4\n"
                "HANDSHAKE-PEER-PIN: c7aa67c\n"
                "HANDSHAKE-OUR-VERSION: 0.9.4-rc1+platterpus.5\n"
                "HANDSHAKE-OUR-PIN: aaa1111\n"
                "HANDSHAKE-TESTED: rig session, 14/14 vs EAC\n\n# first GO\n")}

    rounds = resolve(files)
    check(len(rounds) == 1 and rounds[0].verdict == "GO",
          "a first GO must parse as a well-formed GO, not be refused")
    check(rounds[0].peer_verdict == "HOLD",
          "the peer's HOLD must be read verbatim, not normalised away")

    ok, probs = gate(files)
    check(not ok, "one GO must not close the round")
    check(any("peer verdict HOLD" in p for p in probs),
          f"the gate should name the peer's HOLD as the reason: {probs}")


def test_legacy_named_no_lap_file_cannot_shadow_a_canonical_lap():
    """The bug Platterpus's gate had, run against ours (round 7 lap 17 D).

    Their `_round_files` picked the newest file in a round by sorting stems.
    Adopting `round-NN-lap-LL.md` put canonically-named files BEFORE the
    legacy `round-N.md` lexically -- '0' < '7' at the seventh character -- so
    the oldest file in the round sorted last, was read as the newest, and its
    GO closed a round whose latest lap says HOLD. Their release gate reported
    `they-verified=yes (GO)` against our HOLD.

    We adopt the same filenames this lap, so the same collision exists here.
    It does not bite, for a reason worth pinning rather than assuming: a file
    with no HANDSHAKE-LAP is treated as lap 1, not as unknown, so it loses to
    every later lap on the declared number.
    """
    files = {
        # Legacy name, no lap field, and a GO complete enough to close.
        "round-9.md": ("HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 9\n" + WIRE
                       + "HANDSHAKE-VERDICT: GO\n"
                       "HANDSHAKE-PEER-VERDICT: GO\n"
                       "HANDSHAKE-PEER-VERSION: platterpus/0.6.4\n"
                       "HANDSHAKE-PEER-PIN: abc1234\n"
                       "HANDSHAKE-OUR-VERSION: 0.9.4-rc1+platterpus.4\n"
                       "HANDSHAKE-OUR-PIN: def5678\n"
                       "HANDSHAKE-TESTED: T1-T14 both builds\n\n# round 9\n"),
        # Canonical name, later lap, HOLD.
        "round-09-lap-16.md": lap(16, 9, "HOLD"),
    }

    # Floor: the test is only meaningful if the naive sort really does misorder
    # these two. If a future rename made them agree, this would pass by the bug
    # being unreachable rather than by the gate being right.
    names = sorted(files)
    check(names[-1] == "round-9.md",
          "floor: the legacy name must sort LAST for this to reproduce the bug; "
          f"got {names}")

    # Assert WHICH lap won, not merely that the gate refused. Refusal alone is
    # satisfied by an unrelated guard -- and was: with the no-lap-is-lap-1 rule
    # reverted, this fixture still failed to close, because an unknown lap is
    # separately treated as ambiguous. That is a second safety net, not this
    # rule, and a test that cannot tell them apart pins neither.
    #
    # Since C13a (round 31) this fixture is also a HOLD after a complete close:
    # the round stays CLOSED at lap 1 and lap 16 is refused as a file. The
    # refusal still says which came first -- lap 16 AFTER lap 1 -- and the
    # release is still refused.
    rounds = resolve(files)
    check(len(rounds) == 1, f"expected one round, got {len(rounds)}")
    won = rounds[0]
    check(won.lap == 1 and won.path.name == "round-9.md" and won.closed
          and any("round-09-lap-16.md" in m and "at lap 1" in m
                  for m in won.c13a_refused),
          "the canonical lap 16 must be read as AFTER the legacy lap 1, and "
          f"refused under C13a; got lap={won.lap} from {won.path.name}, "
          f"{won.c13a_refused}")

    ok, probs = gate(files)
    check(not ok,
          "a legacy-named no-lap GO must not shadow a later canonical HOLD -- "
          f"this is the filename-ordering bug: {probs}")

    # And the ordering itself, where C13a cannot decide it: the same two names
    # with the verdicts swapped. By declared number lap 16's GO closes the
    # round; by name the legacy HOLD would be newest and the round would read
    # open. With no-lap-is-lap-1 reverted the legacy file sorts last as
    # ambiguous and wins, so this pins that rule too.
    swapped = {"round-9.md": files["round-9.md"].replace(
                   "HANDSHAKE-VERDICT: GO\n", "HANDSHAKE-VERDICT: HOLD\n"),
               "round-09-lap-16.md": lap(16, 9, "GO", complete=True)}
    (won,) = resolve(swapped)
    check(won.lap == 16 and won.path.name == "round-09-lap-16.md",
          "the later canonical lap must win the round; got "
          f"lap={won.lap} from {won.path.name}")
    ok, probs = gate(swapped)
    check(ok, f"a later canonical GO lost to a legacy-named HOLD: {probs}")


def test_ambiguous_lap_is_not_shadowed_by_a_good_one():
    body = ("HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 1\nHANDSHAKE-LAP: 2\n"
            + WIRE + "HANDSHAKE-VERDICT: GO\n\n# round 9\n")
    ok, probs = gate({"round-9.md": body,
                      "round-9-lap2.md": lap(2, 9, "GO", complete=True)})
    check(not ok, "an ambiguous lap declaration must not be hidden behind a good one")
    check(any("ambiguous" in p for p in probs), "should name the ambiguity")


def test_go_closes():
    """Covers: C16"""
    ok, _ = gate({"round-9.md": GO})
    check(ok, "a declared GO should close a round")


def test_open_does_not_close():
    ok, probs = gate({"round-9.md": GO.replace("GO", "OPEN")})
    check(not ok, "OPEN must not close a round")
    check(any("not closed" in p for p in probs), "OPEN should say why")


def test_hold_does_not_close():
    # A deliberate mid-round lap. This is the normal case, not an edge case.
    ok, _ = gate({"round-9.md": GO.replace("GO", "HOLD")})
    check(not ok, "HOLD must not close a round")


def test_unknown_verdict_does_not_close():
    """Covers: C11"""
    # An unrecognised verdict is not evidence of agreement.
    ok, _ = gate({"round-9.md": GO.replace("GO", "PROBABLY-FINE")})
    check(not ok, "an unrecognised verdict must not close a round")


def test_missing_verdict_fails_closed():
    """Covers: C5"""
    # The tempting shortcut is to treat a missing field as GO so old rounds
    # still pass. That puts the whole defect back through the fallback.
    body = "HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 9\n" + WIRE + "\n# round 9\n"
    ok, probs = gate({"round-9.md": body})
    check(not ok, "a round with no verdict field must fail closed")
    check(any("NO VERDICT" in p for p in probs),
          f"a missing verdict should say so explicitly: {probs}")


def test_prose_about_a_verdict_is_not_a_verdict():
    """Covers: C7"""
    # The exact failure Platterpus reported: a file that says it is NOT a GO,
    # closing the round because a matcher found the word GO in the prose.
    body = ("HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 9\n" + WIRE + "HANDSHAKE-VERDICT: HOLD\n\n"
            "# round 9\n\n"
            "This is deliberately **not a closing GO**. The verdict is HOLD.\n"
            "Do not read `HANDSHAKE-VERDICT: GO` from this sentence.\n"
            "GO\nGONE\nHANDSHAKE-VERDICT: GO but indented below\n"
            "  HANDSHAKE-VERDICT: GO\n")
    ok, _ = gate({"round-9.md": body})
    check(not ok, "prose mentioning GO must not close a HOLD round")


def test_indented_declaration_is_not_a_declaration():
    """Covers: C7"""
    body = "HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 9\n" + WIRE + "  HANDSHAKE-VERDICT: GO\n\n# round 9\n"
    ok, _ = gate({"round-9.md": body})
    check(not ok, "an indented verdict is quoted prose, not a declaration")


def test_two_verdicts_are_ambiguous_not_closed():
    """Covers: C6"""
    body = ("HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 9\n" + WIRE + "HANDSHAKE-VERDICT: GO\n"
            "HANDSHAKE-VERDICT: HOLD\n\n# round 9\n")
    ok, _ = gate({"round-9.md": body})
    check(not ok, "two verdicts must be ambiguous, not closed on the first")


def test_grandfathered_set_is_pinned():
    # Grandfathering is by number and must stay a deliberate, visible act. If
    # this set grows, someone changed the gate rather than closing a round.
    check(rg.GRANDFATHERED == {5, 6},
          f"grandfathered set changed: {rg.GRANDFATHERED}")


def test_grandfathering_does_not_leak_to_new_rounds():
    ok, _ = gate({"round-99.md": "HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 99\n"
                                 + WIRE + "\n# round 99\n"})
    check(not ok, "a new round must not inherit the grandfathered exemption")


def test_mismatched_round_number_is_a_problem():
    """Covers: C12"""
    body = "HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 8\n" + WIRE + "HANDSHAKE-VERDICT: GO\n\n# round 9\n"
    ok, probs = gate({"round-9.md": body})
    check(not ok, "a file declaring a different round number must not pass")
    check(any("declares" in p for p in probs), "should name the mismatch")


def test_one_open_round_blocks_even_when_others_closed():
    ok, _ = gate({"round-8.md": GO.replace("9", "8"),
                  "round-9.md": GO.replace("GO", "OPEN")})
    check(not ok, "one open round must block a release")


def test_empty_record_is_not_agreement():
    """Covers: C14"""
    # Guarded in main() rather than check(); assert the loader reports nothing
    # so an empty directory can never look like "every round closed".
    d = pathlib.Path(tempfile.mkdtemp())
    check(rg.load_rounds(d) == [], "an empty directory must yield no rounds")


def test_the_real_tree_is_consistent():
    # The gate must be able to read this repo's actual round files. A gate that
    # only works on synthetic input is not guarding anything.
    rounds = rg.load_rounds()
    check(len(rounds) >= 3, f"expected the real round files, got {len(rounds)}")
    seven = [r for r in rounds if r.number == 7]
    check(len(seven) == 1, "round 7 should be present exactly once")
    if seven:
        check(seven[0].verdict is not None,
              "round 7 must declare a verdict now that the field exists")




def test_future_protocol_version_is_refused_not_guessed():
    """Covers: C15"""
    # A gate reading a spec it does not implement must refuse. Guessing is how
    # the two sides drift into disagreeing about what a close means.
    ok, probs = gate({"round-9.md": GO.replace("HANDSHAKE-PROTOCOL: 1",
                                               "HANDSHAKE-PROTOCOL: 99")})
    check(not ok, "a future protocol version must be refused")
    check(any("refusing rather than guessing" in p for p in probs),
          f"should say why it refused: {probs}")


def test_missing_protocol_field_fails_closed():
    body = "\n".join(l for l in GO.splitlines()
                     if not l.startswith("HANDSHAKE-PROTOCOL:"))
    ok, _ = gate({"round-9.md": body})
    check(not ok, "a round with no protocol declaration must fail closed")


def test_fenced_examples_are_not_declarations():
    """Covers: C8"""
    # Found by running it: the lap that introduced the shared spec documented
    # the format with field lines inside ``` blocks, at column 0, and the gate
    # read them as declarations -- so a peer version the file was merely
    # *illustrating* was compiled into the binary as a fact. A declaration is a
    # statement the file makes, not one it quotes.
    body = ("HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 1\n"
            + WIRE + "HANDSHAKE-VERDICT: HOLD\n\n"
            "# round 9\n\n"
            "A close needs all of these:\n\n"
            "```\n"
            "HANDSHAKE-VERDICT: GO\n"
            "HANDSHAKE-PEER-VERDICT: GO\n"
            "HANDSHAKE-PEER-VERSION: platterpus/9.9.9\n"
            "HANDSHAKE-PEER-PIN: deadbee\n"
            "HANDSHAKE-OUR-VERSION: 1.2.3\n"
            "HANDSHAKE-OUR-PIN: cafe123\n"
            "HANDSHAKE-TESTED: everything\n"
            "```\n")
    ok, _ = gate({"round-9.md": body})
    check(not ok, "a file illustrating a close in a code block must not close")

    # And the illustrated values must not be picked up as this file's own.
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "round-9.md").write_text(body, encoding="utf-8")
    lap_obj = rg.load_rounds(d)[0]
    check(lap_obj.verdict == "HOLD",
          f"verdict should be the declared HOLD, got {lap_obj.verdict!r}")
    check(lap_obj.peer_version is None,
          f"peer version was quoted, not declared: {lap_obj.peer_version!r}")
    check(lap_obj.tested is None,
          f"tested was quoted, not declared: {lap_obj.tested!r}")


def test_protocol_version_matches_the_shared_spec():
    """The gate implements the version PROTOCOL.md declares, or the one before
    it while the spec's own landing window is open.

    Was a hardcoded `== 2`, which made bumping the gate a two-place edit where
    one place could be forgotten -- and the forgettable one is the document
    both projects compare hashes of. Derived instead: the spec's own title is
    the single source, so a gate ahead of or behind the shared file fails here
    rather than at a close.

    THE WINDOW. Since v5 the spec has said *"Neither gate implements N until
    this file is byte-identical in both trees"*, so the side that lands a new
    version first holds it with its gate one behind until the other side lands
    it too. This test used to demand equality, which only worked because in
    round 25 Platterpus landed first and we landed and flipped in one commit;
    their gate sat at 5 over their landed v6
    (`platterpus@53b3c046:scripts/handshake.py:1170`). Round 30 lands the other
    way. So one version behind passes, printed, and only while no lap this
    tree holds declares the newer version, since a declared N needs a gate
    that implements N (§15: nobody declares N until both gates do).
    """
    title = (HERE.parent / "docs" / "handshake" / "PROTOCOL.md").read_text(
        encoding="utf-8").splitlines()[0]
    m = re.search(r"v(\d+)\s*$", title)
    check(m is not None, f"PROTOCOL.md's title declares no version: {title!r}")
    if not m:
        return
    spec_v, gate_v = int(m.group(1)), rg.PROTOCOL_VERSION
    if gate_v == spec_v:
        return
    if gate_v != spec_v - 1:
        check(False,
              f"gate implements {gate_v}, PROTOCOL.md declares v{spec_v} -- both "
              f"repos must ship the same version, or the gate be one behind while "
              f"the landing is not yet in both trees")
        return
    hs = HERE.parent / "docs" / "handshake"
    declared = [f.relative_to(hs).as_posix()
                for f in sorted(hs.glob("round-*.md")) + sorted(hs.glob("inbound/round-*.md"))
                if re.search(rf"^HANDSHAKE-PROTOCOL:[ \t]*{spec_v}[ \t]*$",
                             f.read_text(encoding="utf-8"), re.M)]
    if declared:
        check(False,
              f"gate implements {gate_v} and these laps declare {spec_v}, which "
              f"needs a gate that implements it: {declared}")
        return
    print(f"  (the landing window: PROTOCOL.md is v{spec_v} and the gate "
          f"implements {gate_v} until v{spec_v} is byte-identical in both "
          f"trees; tools/seam-sync-check.py --fetch says when)")


def test_gate_implements_15_once_both_trees_hold_it():
    """Our gate implements 15, as round 49's opening lap is to say.

    v15 (PROTOCOL.md §23) lands in both trees once round 48 has closed, and §23
    lets neither gate implement 15 before the file is byte-identical in both,
    which tools/seam-sync-check.py --fetch answers. Its one check is C54, which
    test_a_closing_lap_says_which_lap_it_answered covers. Round 48's laps
    declare 14 and stay readable, and no lap declares 15 until both sides have
    said in a lap that their gate implements it. The test above cannot see the
    other tree, so this pins the version the window closed at. (It pinned 14
    from 2026-12-26, platterpus@73d12d05, until this, 13 from 2026-12-09, 12
    from 2026-12-07, 11 from 2026-12-02, 10 from 2026-11-18, and 9 from
    2026-10-14 before that.)"""
    for v in (9, 10, 11, 12, 13, 14, 15):
        check(rg.version_refusal(f"HANDSHAKE-PROTOCOL: {v}\n") is None,
              f"the gate refuses a lap declaring {v}: "
              f"{rg.version_refusal(f'HANDSHAKE-PROTOCOL: {v}')}")
    check(rg.version_refusal("HANDSHAKE-PROTOCOL: 16\n") is not None,
          "the gate reads a lap declaring 16, which no shared file defines")


def test_a_round_49_lap_declaring_15_is_read_and_16_refused():
    """A lap declaring 15, with the seam-rules and ownership versions v15
    names, is read by the gate and by seam-check; one declaring 16 is refused.

    Round 49's laps declare 15 once both gates implement it, and v15 names
    `seam-rules.md` v13 and `OWNERSHIP.md` v5 (§23). The test above reads one
    header line; this reads whole laps, as a round's files are read. The
    fixtures are round 48's laps 7 and 8, ours and theirs, renumbered as round
    49's laps 1 and 2, declaring HANDSHAKE-PROTOCOL 15, SEAM-RULES-VERSION 13
    and OWNERSHIP-VERSION 5, and quoting this tree's hashes, lap-format.md's
    among them. The gate loads both with load_rounds() (C15 for ours, C43 for
    theirs), and seam-check grades ours on its protocol, its two version fields
    and the five shared hashes. Then each lap again declaring 16, the same bytes
    with one number moved, so the version is what refuses.
    """
    import shutil
    sc_path = HERE.parent / "tools" / "seam-check.py"
    spec = importlib.util.spec_from_file_location("seam_check_v15", sc_path)
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)
    hs = HERE.parent / "docs" / "handshake"
    ours, theirs = "round-49-lap-01.md", "inbound/round-49-lap-02.md"
    sources = ((ours, "round-48-lap-07.md", 7, 1),
               (theirs, "inbound/round-48-lap-08.md", 8, 2))

    def declaring(src, lap_from, lap_to, protocol):
        text = (hs / src).read_text(encoding="utf-8")
        for old, new in (("HANDSHAKE-PROTOCOL: 14\n",
                          f"HANDSHAKE-PROTOCOL: {protocol}\n"),
                         ("HANDSHAKE-ROUND: 48\n", "HANDSHAKE-ROUND: 49\n"),
                         (f"HANDSHAKE-LAP: {lap_from}\n",
                          f"HANDSHAKE-LAP: {lap_to}\n"),
                         ("SEAM-RULES-VERSION: 12\n", "SEAM-RULES-VERSION: 13\n"),
                         ("protocol(v14)=", "protocol(v15)=")):
            check(text.count(old) == 1,
                  f"{src} holds {old!r} {text.count(old)} time(s), not once, "
                  f"so the fixture is not the lap this test says it is")
            text = text.replace(old, new)
        # Each hash a lap quotes is its own tree's, and the fixture is a lap
        # written at this tree: v15 changed PROTOCOL.md and seam-rules.md, and
        # seam-commands.md declares no version, so a build that adds a flag
        # moves this tree's copy with no version step (the rebuilt .38's §1b
        # row). OWNERSHIP.md's stays the sent lap's, which this test grades.
        for label, file in (("protocol(v15)", "handshake/PROTOCOL.md"),
                            ("seam-rules", "seam-rules.md"),
                            ("seam-commands", "seam-commands.md")):
            quoted = re.findall(rf"(?m)^HANDSHAKE-SHARED-HASHES:.*?(?<![\w-])"
                                rf"{re.escape(label)}=([0-9a-f]{{64}})\b", text)
            check(len(quoted) == 1,
                  f"{src} quotes {len(quoted)} {label} hash(es), not one")
            if len(quoted) == 1:
                here = hashlib.sha256((HERE.parent / "docs" / file)
                                      .read_bytes()).hexdigest()
                text = text.replace(f"{label}={quoted[0]}", f"{label}={here}")
        # lap-format.md is new to the trees with v15; round 48's laps quote the
        # draft's hash under its own name, or none.
        fmt = hashlib.sha256((HERE.parent / "docs" / "lap-format.md")
                             .read_bytes()).hexdigest()
        text = re.sub(r"(?m)^(HANDSHAKE-SHARED-HASHES:.*?)(?:[ \t]+lap-format=\S+)?$",
                      rf"\1 lap-format={fmt}", text, count=1)
        return text

    def round_49(protocols):
        """Round 49 as the gate reads it, and seam-check's rows for our lap,
        with our lap and theirs declaring `protocols`. The gate's answers are
        taken while the files exist, since `why` and `closed` read them."""
        d = pathlib.Path(tempfile.mkdtemp())
        try:
            (d / "inbound").mkdir()
            for (dst, src, lap_from, lap_to), p in zip(sources, protocols):
                (d / dst).write_text(declaring(src, lap_from, lap_to, p),
                                     encoding="utf-8")
            got = [lp for lp in rg.load_rounds(d) if lp.number == 49]
            lp = None if len(got) != 1 else {
                "protocol": str(got[0].protocol),
                "protocol_ok": got[0].protocol_ok,
                "version_refused": list(got[0].version_refused),
                "why": got[0].why, "closed": got[0].closed}
            sc.FINDINGS.clear()
            sc.check_lap(d / ours)
            rows = {cat: (lv, m) for lv, cat, m, _f, _a in sc.FINDINGS
                    if cat in ("wire/protocol", "wire/versions")
                    or cat.startswith("shared/")}
            return lp, rows
        finally:
            shutil.rmtree(d, ignore_errors=True)

    v15 = declaring("round-48-lap-07.md", 7, 1, 15)
    check(re.search(r"(?m)^HANDSHAKE-PROTOCOL: 15$", v15)
          and re.search(r"(?m)^SEAM-RULES-VERSION: 13$", v15)
          and re.search(r"(?m)^OWNERSHIP-VERSION: 5$", v15),
          "the fixture does not declare 15, 13 and 5 at column 0")
    # The two version fields are this tree's own versions, read from
    # seam-rules.md and OWNERSHIP.md, so a hash this lap quotes is graded as
    # the same version's copy; round 48's 12 is a version step, and its 5 is not.
    for label in ("seam-rules", "ownership"):
        check(not sc._version_differs(v15, label),
              f"seam-check reads the fixture's {label} version as differing "
              f"from this tree's, which v15 names")
    check(sc._version_differs(
              (hs / "round-48-lap-07.md").read_text(encoding="utf-8"), "seam-rules"),
          "the control: round 48 lap 7's seam-rules version reads as this "
          "tree's, so the check above proves nothing")

    lp, rows = round_49((15, 15))
    check(lp is not None, "the gate did not load round 49 as one round")
    if lp is not None:
        check(lp["protocol"] == "15" and lp["protocol_ok"]
              and not lp["version_refused"]
              and "refusing rather than guessing" not in lp["why"],
              f"the gate refuses round 49 declaring 15: {lp['why']}")
    want = ("wire/protocol", "wire/versions", f"shared/protocol(v{sc._spec_version()})",
            "shared/seam-rules", "shared/seam-commands", "shared/ownership",
            "shared/lap-format")
    check(sc._spec_version() == 15,
          f"this tree's PROTOCOL.md is v{sc._spec_version()}, not v15")
    for cat in want:
        check(rows.get(cat, ("absent",))[0] == "OK",
              f"seam-check does not read our round 49 lap declaring 15, 13 and "
              f"5 as OK on {cat}: {rows.get(cat)}")
    check(rows.get("wire/protocol", (None, ""))[1] == "protocol 15",
          f"seam-check read another version: {rows.get('wire/protocol')}")

    for protocols, refused in (((16, 15), ours), ((15, 16), theirs)):
        lp, rows = round_49(protocols)
        check(lp is not None and not lp["closed"]
              and any(r.startswith(f"{refused}: declares HANDSHAKE-PROTOCOL: 16, "
                                   f"this gate implements 15")
                      for r in lp["version_refused"]),
              f"the gate reads round 49 with {refused} declaring 16: "
              f"{lp['version_refused'] if lp else None}")
        if refused == ours:
            check(rows.get("wire/protocol", ("absent", ""))[0] != "OK"
                  and "declares protocol 16; this checker implements 15"
                  in rows.get("wire/protocol", ("", ""))[1],
                  f"seam-check reads our lap declaring 16 as OK: "
                  f"{rows.get('wire/protocol')}")




def test_v2_wire_header_required_from_round_8():
    """Covers: C9, C16"""
    # The spec called four fields "required" while the gate enforced none of
    # them -- shipped in the very lap that introduced the spec. If Platterpus
    # implements the spec faithfully and we do not, the two gates disagree,
    # which is the failure the protocol exists to prevent.
    body = ("HANDSHAKE-PROTOCOL: 2\nHANDSHAKE-ROUND: 8\nHANDSHAKE-LAP: 1\n"
            "HANDSHAKE-VERDICT: GO\nHANDSHAKE-PEER-VERDICT: GO\n"
            "HANDSHAKE-PEER-VERSION: platterpus/0.6.4\nHANDSHAKE-PEER-PIN: aaa1111\n"
            "HANDSHAKE-OUR-VERSION: 0.9.4-rc1+platterpus.5\nHANDSHAKE-OUR-PIN: bbb2222\n"
            "HANDSHAKE-TESTED: T1-T18 on both builds\n\n# round 8\n")
    ok, probs = gate({"round-8.md": body})
    check(not ok, "a round-8 close without the v2 wire header must be refused")
    for f in ("HANDSHAKE-FROM", "HANDSHAKE-APP-VERSION",
              "HANDSHAKE-RIPPER-VERSION", "HANDSHAKE-PIN"):
        check(any(f in p for p in probs), f"refusal should name {f}: {probs}")

    # With them, the same round closes -- the gate must remain satisfiable.
    full = body.replace("HANDSHAKE-VERDICT: GO",
                        "HANDSHAKE-FROM: cyanrip-fork\n"
                        "HANDSHAKE-APP-VERSION: platterpus 0.6.4\n"
                        "HANDSHAKE-RIPPER-VERSION: cyanrip 0.9.4-rc1+platterpus.5 (platterpus-fork-gbbb2222)\n"
                        "HANDSHAKE-PIN: bbb2222\n"
                        "HANDSHAKE-VERDICT: GO")
    ok2, probs2 = gate({"round-8.md": full})
    check(ok2, f"a complete round-8 file should close: {probs2}")


def test_wire_header_required_on_a_mid_round_lap_too():
    """Covers: C9"""
    # Required on EVERY file, not only a closing one: a lap reporting a
    # measurement must say which pair produced it.
    body = ("HANDSHAKE-PROTOCOL: 2\nHANDSHAKE-ROUND: 8\nHANDSHAKE-LAP: 2\n"
            "HANDSHAKE-VERDICT: HOLD\n\n# round 8 lap 2\n")
    ok, probs = gate({"round-8-lap2.md": body})
    check(not ok, "a HOLD lap without the wire header must be flagged")
    check(any("wire header" in p for p in probs),
          f"should name the wire header, not only the verdict: {probs}")


def test_round_7_is_exempt_from_the_wire_header():
    """Covers: C10"""
    # Neither project could comply with a spec written during round 7.
    body = ("HANDSHAKE-PROTOCOL: 2\nHANDSHAKE-ROUND: 7\nHANDSHAKE-LAP: 1\n"
            "HANDSHAKE-VERDICT: HOLD\n\n# round 7\n")
    _, probs = gate({"round-7.md": body})
    check(not any("wire header" in p for p in probs),
          f"round 7 must not be asked for the v2 header: {probs}")


def test_wire_header_exemption_boundary_is_pinned():
    check(rg.WIRE_HEADER_REQUIRED_FROM == 8,
          f"exemption boundary moved to {rg.WIRE_HEADER_REQUIRED_FROM} -- "
          "widening it is a protocol change, not a fix")




# Conformance rows in force that this gate does NOT implement, each with its
# reason. The meta-check prints every entry on every run and fails on an entry
# that has stopped being true, so this can only shrink by being fixed.
KNOWN_DIVERGENCES = {
}


def test_every_conformance_row_has_a_test():
    """Covers: none -- this is the meta-check.

    The mapping between PROTOCOL.md's conformance table and this file must be
    derived from the table, not maintained beside it. A hand-kept list of "rows
    we cover" is the same defect as a hand-written contract: it looks
    authoritative and it rots the moment a row is added.

    Reading the table for IDs and the test docstrings for claims makes both
    directions checkable -- an uncovered row fails, and so does a test claiming
    a row that does not exist.
    """
    proto = (HERE.parent / "docs" / "handshake" / "PROTOCOL.md").read_text(encoding="utf-8")
    import importlib.util as _ilu
    _s = _ilu.spec_from_file_location("rg2", HERE.parent / "tools" / "release-gate.py")
    _rg = _ilu.module_from_spec(_s); _s.loader.exec_module(_rg)

    # A row is in force from the version its HEADING names: rows above the
    # first "### Rows added in" heading always, rows under one from the N in
    # its "required once both gates implement N". Scoped by heading, not by a
    # hardcoded list: bumping PROTOCOL_VERSION turns a block on with no second
    # edit, and a deferral that needs a human to remember it is a deferral
    # that rots. Until 2026-09-23 this split once, at the v3 heading, and put
    # every later block in force at 3 -- harmless while the newest block was
    # v5 and this gate implemented 5, and wrong the moment a v6 block exists.
    #
    # The ID pattern admits a letter suffix. It was `C\d+`, which cannot
    # match C13a, so the one row both gates list as unimplemented was
    # invisible to the check that exists to find unimplemented rows.
    rows, deferred, need = set(), {}, None
    for line in proto.splitlines():
        if line.startswith("### Rows added in"):
            m = re.search(r"required once both gates implement (\d+)", line)
            check(m is not None,
                  f"a conformance block names no version, so nothing can say "
                  f"when it is in force: {line!r}")
            need = int(m.group(1)) if m else None
            continue
        m = re.match(r"\| (C\d+[a-z]?) \|", line)
        if not m:
            continue
        if need is None or need <= _rg.PROTOCOL_VERSION:
            rows.add(m.group(1))
        else:
            deferred[m.group(1)] = need
    check(len(rows) >= 16, f"expected the conformance table, found {len(rows)} rows")
    if deferred:
        print(f"  (not yet in force at protocol {_rg.PROTOCOL_VERSION}: "
              f"{len(deferred)} row(s), {sorted(deferred)})")

    def key(c):
        m = re.match(r"C(\d+)([a-z]?)", c)
        return (int(m.group(1)), m.group(2))

    claimed = set()
    for name, fn in globals().items():
        if not (name.startswith("test_") and callable(fn) and fn.__doc__):
            continue
        m = re.search(r"Covers:\s*([^\n]+)", fn.__doc__)
        if not m:
            continue
        claimed.update(re.findall(r"C\d+[a-z]?", m.group(1)))

    # A divergence is printed on every run, and it must be REAL: an entry for
    # a row that is not in force, or that a test now claims, fails -- so the
    # commit that implements a row has to delete its entry here.
    for row, why in sorted(KNOWN_DIVERGENCES.items()):
        print(f"  KNOWN DIVERGENCE {row}: {why}")
        check(row in rows,
              f"KNOWN_DIVERGENCES names {row}, which is not a row in force")
        check(row not in claimed,
              f"{row} is claimed by a test and still listed as a divergence")

    uncovered = sorted(rows - claimed - set(KNOWN_DIVERGENCES), key=key)
    check(not uncovered,
          f"conformance rows with no test: {uncovered}")

    invented = sorted(claimed - rows - set(deferred), key=key)
    check(not invented,
          f"tests claim conformance rows that do not exist: {invented}")




def test_a_test_pin_does_not_close_a_round():
    """Covers: C17

    The whole reason the field exists is to let the rig run a build the round
    has not agreed to. If declaring one closed the round, it would be a release
    by another name -- which is the rule it was invented to work around, not to
    defeat.
    """
    body = ("HANDSHAKE-PROTOCOL: 2\nHANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 1\n" + WIRE +
            "HANDSHAKE-VERDICT: HOLD\n"
            "HANDSHAKE-TEST-PIN: ccc3333\n"
            "HANDSHAKE-PEER-VERDICT: GO\n"
            "HANDSHAKE-PEER-VERSION: platterpus/0.6.4\nHANDSHAKE-PEER-PIN: aaa1111\n"
            "HANDSHAKE-OUR-VERSION: 0.9.4-rc1+platterpus.5\nHANDSHAKE-OUR-PIN: bbb2222\n"
            "HANDSHAKE-TESTED: rig session\n\n# round 9\n")
    ok, _ = gate({"round-9.md": body})
    check(not ok, "a test pin must not close a round on its own")


def test_a_test_pin_is_not_the_production_pin():
    """Covers: C18

    They are different builds by definition -- the test pin is what the rig
    runs to produce the evidence, the production pin is what the round agrees
    to. Reading one as the other would install an unreviewed build everywhere.
    """
    body = GO.replace("HANDSHAKE-PIN: bbb2222",
                      "HANDSHAKE-PIN: bbb2222\nHANDSHAKE-TEST-PIN: ccc3333")
    ok, probs = gate({"round-9.md": body})
    check(ok, f"a complete close alongside a test pin should still close: {probs}")

    d = pathlib.Path(tempfile.mkdtemp())
    (d / "round-9.md").write_text(body, encoding="utf-8")
    lap_obj = rg.load_rounds(d)[0]
    check(lap_obj.pin == "bbb2222", f"production pin misread: {lap_obj.pin!r}")
    check(lap_obj.test_pin == "ccc3333", f"test pin misread: {lap_obj.test_pin!r}")


def test_a_declared_none_test_pin_is_not_rendered_as_a_build():
    """Found in round 14 lap 11, in this gate's own output.

    `HANDSHAKE-TEST-PIN: none.` printed as `test pin none. -- for the rig to
    gather evidence`, which names a build called "none." -- a label asserting
    what its value disclaims. Both sides declare the field this way and both
    are right to: "we considered a test pin and there is not one" is a
    different claim from a missing field.

    No conformance row: PROTOCOL.md §8 says nothing about what a gate prints,
    and adding a row is a shared-spec bump neither project may make alone.

    Three cases, because the whole point is that they are three: a real pin
    still renders as a pin, a declared absence renders as an absence, and a
    missing field renders as nothing at all."""
    def render(extra):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "round-9.md").write_text(
            GO.replace("HANDSHAKE-PIN: bbb2222",
                       "HANDSHAKE-PIN: bbb2222" + extra), encoding="utf-8")
        lap_obj = rg.load_rounds(d)[0]
        return lap_obj

    real = render("\nHANDSHAKE-TEST-PIN: ccc3333")
    check(not real.test_pin_is_declared_none(),
          "a real test pin must not be read as a declared absence")

    for spelling in ("none", "none.", "None", "NONE", "none..."):
        declared = render(f"\nHANDSHAKE-TEST-PIN: {spelling}")
        check(declared.test_pin == spelling,
              f"the raw declaration must survive parsing: {declared.test_pin!r}")
        check(declared.test_pin_is_declared_none(),
              f"{spelling!r} is an answer, not a build")

    absent = render("")
    check(absent.test_pin is None, "no field means no declaration")
    check(not absent.test_pin_is_declared_none(),
          "a missing field is not a declared absence -- that is the whole "
          "distinction this test exists for")

    # And the value nobody should guess at: an unrecognised string stays a pin.
    weird = render("\nHANDSHAKE-TEST-PIN: nonesuch1")
    check(not weird.test_pin_is_declared_none(),
          "only an exact `none` is an absence; anything else is a build")




def _gate_main(files, argv):
    """Run the gate's main() against a throwaway record, capturing exit + out."""
    import contextlib, io, sys as _sys
    d = pathlib.Path(tempfile.mkdtemp())
    for name, body in files.items():
        (d / name).write_text(body, encoding="utf-8")
    saved_dir, saved_argv = rg.HANDSHAKE_DIR, _sys.argv
    rg.HANDSHAKE_DIR, _sys.argv = d, ["release-gate.py"] + argv
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            code = rg.main()
    finally:
        rg.HANDSHAKE_DIR, _sys.argv = saved_dir, saved_argv
    return code, buf.getvalue()


def test_stable_release_permitted_with_a_round_open_from_v8():
    """Covers: C19

    v8 §6b (E1) amends the row: a release claims its own side's testing, so
    an open round is printed first and permits. Until v8 this test asserted a
    refusal. What still refuses is a fault in the record itself, because a gate
    that cannot read its record cannot say which rounds are open.
    """
    body = lap(1, 9, "HOLD")
    code, out = _gate_main({"round-9.md": body}, ["--release-gate"])
    check(code == 0, f"v8: a release was refused because a round is open: {out!r}")
    check("round 9" in out and "Release permitted" in out
          and out.rindex("round 9") > out.index("Release permitted"),
          f"the open round was not printed with the permission: {out!r}")
    ambiguous = body + "HANDSHAKE-LAP: 2\n"
    code, out = _gate_main({"round-9.md": ambiguous}, ["--release-gate"])
    check(code != 0 and "ambiguous" in out,
          f"a record the gate cannot read permitted a release: {out!r}")


def test_prerelease_permitted_but_never_quietly():
    """Covers: C20

    A beta claims no joint verification, so refusing it would only guarantee
    the round can never close -- the evidence a close needs comes from running
    the thing. But it must never be quiet: the open rounds are printed first.
    """
    body = lap(1, 9, "HOLD")
    code, out = _gate_main({"round-9.md": body},
                           ["--release-gate", "--prerelease"])
    check(code == 0, "a pre-release must be permitted with a round open")
    check("round 9" in out,
          f"the open round must be printed before permitting: {out!r}")
    # From v8 a pre-release and a stable release are permitted alike (§6b),
    # so the flag stays and says the same thing; until v8 it also said a
    # stable release was still refused.
    check("Release permitted" in out,
          "permitting a pre-release must say so explicitly")


def test_prerelease_does_not_close_the_round():
    """Covers: C20

    Permitting a beta must not make the record read as closed -- otherwise the
    flag would be a release by another name, which is what it exists to avoid.
    """
    body = lap(1, 9, "HOLD")
    ok, _ = gate({"round-9.md": body})
    check(not ok, "the round must still be open after a pre-release is allowed")


def test_real_handshake_files_follow_the_naming_convention():
    """The convention agreed with Platterpus in round 7 lap 17 §C.

        round-NN-lap-LL.md   both zero-padded to two digits

    Checked against the real record rather than a fixture, because the point is
    that OUR files obey it -- a fixture would prove the checker works on files
    nobody sends.

    Their §C2 reasoning is why each clause is here: the filename becomes a
    second description of a fact the header already carries, and two
    descriptions drift unless something compares them. Zero-padding is so a
    lexical sort is chronological -- `lap-9` sorts after `lap-10` otherwise,
    and at seventeen laps that is not hypothetical.

    Files predating the lap header keep their old names, and the exemption is
    derived rather than listed: a file with no declared lap has nothing to name
    itself with. The converse is enforced too -- a canonical name on a file
    declaring no lap is a false label, which is worse than a legacy name
    because it looks checkable and is not.
    """
    canonical = re.compile(r"^round-(\d{2})-lap-(\d{2})\.md$")
    seen = {}
    for path in sorted(rg.HANDSHAKE_DIR.glob("round-*.md")):
        # STRIP FENCES, because S5a does: "a file is one lap, for digest
        # purposes, only if -- AFTER FENCED CODE BLOCKS ARE STRIPPED -- it
        # declares ROUND, LAP and FROM exactly once each." This loop read the
        # raw text, so a lap that QUOTES a wire header inside a fence counted
        # the quotation as a second declaration and was reported as wearing a
        # false label. The gate itself strips (release-gate.py:492); this test
        # did not, so the test was the non-conforming reader.
        #
        # Found round 19 lap 3, by writing a lap that quotes Platterpus's
        # transport envelope in a fence to explain the defect in S2 -- the
        # exact case their lap 2 SSB3 says they wrote a test for. Ours failed it.
        text = rg.strip_fences(path.read_text(encoding="utf-8"))
        rounds = rg.ROUND_RE.findall(text)
        laps = rg.LAP_RE.findall(text)
        m = canonical.match(path.name)

        if len(laps) == 1 and len(rounds) == 1:
            want = f"round-{int(rounds[0]):02d}-lap-{int(laps[0]):02d}.md"
            check(path.name == want,
                  f"{path.name} declares round {rounds[0]} lap {laps[0]}; "
                  f"the convention names it {want}")
            key = (int(rounds[0]), int(laps[0]))
            check(key not in seen,
                  f"{path.name} and {seen.get(key)} both claim round "
                  f"{key[0]} lap {key[1]}")
            seen[key] = path.name
        elif m:
            check(False, f"{path.name} wears a canonical name but declares "
                         "no single round/lap -- a false label is worse than "
                         "a legacy name, because it looks checkable")

        # Direction comes from the directory, never the name (their §C2).
        froms = re.findall(r"^HANDSHAKE-FROM:[ \t]*(\S+)", text, re.M)
        if froms:
            check(all(f == "cyanrip-fork" for f in froms),
                  f"{path.name} declares HANDSHAKE-FROM {froms}; this "
                  "directory holds our outbound files")

    # Floor: a checker that found no canonically-named files would pass every
    # assertion above by having nothing to check.
    check(len(seen) >= 2,
          f"floor: expected several lap-declaring files, found {len(seen)}")

    # And the padding must actually deliver a chronological lexical sort, which
    # is the property the padding is FOR. Asserting the rule without asserting
    # its purpose is how a convention survives while its reason quietly stops
    # holding.
    names = sorted(n for n in seen.values())
    by_lap = [n for _, n in sorted(seen.items())]
    check(names == by_lap,
          f"lexical order is not chronological: {names} vs {by_lap}")


# ---------------------------------------------------------------------------
# release-manifest.json -- the file a consumer polls to decide whether to
# offer an upgrade. Every check below blocks a way a USER gets hurt, not a way
# the format looks wrong.
# ---------------------------------------------------------------------------

def _manifest_mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "genman", HERE.parent / "tools" / "gen-release-manifest.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _ledger(rows):
    """A ledger file from (seq, channel, version, commit, round) tuples."""
    body = "# seq\tchannel\tversion\tcommit\tround\n"
    return body + "".join("\t".join(str(c) for c in r) + "\n" for r in rows)


def test_manifest_committed_copy_is_current():
    """A stale manifest is worse than none: a consumer polls it and is told the
    newest build is one that has been superseded."""
    m = _manifest_mod()
    want = m.render(m.build())
    have = (HERE.parent / "release-manifest.json").read_text(encoding="utf-8")
    check(want == have,
          "release-manifest.json is stale -- regenerate with "
          "tools/gen-release-manifest.py")


def test_manifest_stable_on_an_open_round_publishes_and_says_so():
    """From protocol 8 (§6b, E1, our side of E9) a stable release claims its
    own side's testing, so the generator no longer refuses one on an unclosed
    round. Until v8 it did, and this test asserted the refusal. What must not
    be lost is the information: the channel still says the round is open."""
    m = _manifest_mod()
    import tempfile, pathlib as _p
    with tempfile.TemporaryDirectory() as d:
        f = _p.Path(d) / "l.tsv"
        # A real commit: the generator reads each released commit's tree, and
        # refuses one git cannot find (review C item 6.3)
        f.write_text(_ledger([(1, "stable", "v1", "c4d1a00", 999)]), encoding="utf-8")
        orig = m.LEDGER
        try:
            m.LEDGER = f
            try:
                man = m.build()
            except m.LedgerError as e:
                check(False, f"stable on an unclosed round was refused under v8: {e}")
            else:
                ch = man["channels"]["stable"]
                check(ch["handshake_round"] == 999 and ch["round_closed"] is False,
                      f"the open round is not recorded in the channel: {ch}")
        finally:
            m.LEDGER = orig


def test_manifest_beta_channel_never_offers_a_downgrade():
    """Opting into pre-releases must never move a user backwards. The first
    generated manifest had exactly this bug: beta resolved to beta.8 (seq 10)
    while stable was seq 11."""
    m = _manifest_mod()
    man = m.build()
    ch = man["channels"]
    if "beta" in ch and "stable" in ch:
        check(ch["beta"]["release_seq"] >= ch["stable"]["release_seq"],
              f"beta seq {ch['beta']['release_seq']} is behind stable "
              f"{ch['stable']['release_seq']} -- that is a downgrade")


def test_manifest_default_channel_is_stable():
    """A user who never opts in must be unable to reach a beta, even
    transiently, even if this file is generated wrong."""
    m = _manifest_mod()
    check(m.build()["default_channel"] == "stable",
          "default_channel must be stable")


def test_ledger_sequence_is_monotonic_and_unique():
    """The sequence is the ONLY orderable thing we publish -- our version
    string is not orderable at all. Reuse or a gap destroys it."""
    m = _manifest_mod()
    import tempfile, pathlib as _p
    cases = [
        ([(1, "stable", "v1", "aaaaaaa", 5), (1, "beta", "v2", "bbbbbbb", 5)],
         "reused", "reused"),
        ([(1, "stable", "v1", "aaaaaaa", 5), (3, "beta", "v2", "bbbbbbb", 5)],
         "gap", "does not follow"),
        ([(1, "stable", "v1", "aaaaaaa", 5), (2, "nightly", "v2", "bbbbbbb", 5)],
         "unknown channel", "not one of"),
    ]
    with tempfile.TemporaryDirectory() as d:
        f = _p.Path(d) / "l.tsv"
        orig = m.LEDGER
        try:
            m.LEDGER = f
            for rows, label, want in cases:
                f.write_text(_ledger(rows), encoding="utf-8")
                try:
                    m.load_ledger(f)
                    check(False, f"ledger with a {label} seq was accepted")
                except m.LedgerError as e:
                    check(want in str(e),
                          f"{label}: refused for the wrong reason: {e}")
        finally:
            m.LEDGER = orig


def test_manifest_round_closed_agrees_with_the_gate():
    """Derived, never stated. A manifest claiming a round closed while the gate
    says otherwise is the two-gates-disagree failure in a new place -- so the
    manifest imports the gate's loader rather than reimplementing it."""
    m = _manifest_mod()
    man = m.build()
    truth = {r.number: bool(r.closed) for r in rg.load_rounds()}
    for name, ch in man["channels"].items():
        rnd = ch["handshake_round"]
        check(ch["round_closed"] == truth.get(rnd, False),
              f"{name}: round_closed={ch['round_closed']} but the gate says "
              f"{truth.get(rnd)} for round {rnd}")


def test_manifest_build_command_is_derived_per_commit():
    """schema 2. `install` hands over a source tarball and said nothing about
    how to build it, so the consumer built the default and `+platterpus.6`
    shipped with round 10's whole deliverable switched off.

    The trap is the fix, not the defect. `-Ddeclare_released=true` does not
    exist before +platterpus.6, and meson fails the entire configure on an
    unknown -D:

        meson.build:1:0: ERROR: Unknown options: "declare_released"

    So one global build string breaks the DOWNGRADE path -- the single thing
    retaining a previous stable exists to guarantee, and ddf7ac3 is the pin the
    consumer is running right now. The command has to be derived from each
    released commit's own tree.
    """
    m = _manifest_mod()

    # A commit that predates the option must NOT be told to pass it.
    old = m.build_command("ddf7ac3")
    check("declare_released" not in old,
          f"ddf7ac3 predates the option but its build command passes it: "
          f"{old!r} -- meson would fail the configure and the downgrade path "
          f"would be dead")
    check("meson setup" in old and "ninja" in old,
          f"the fallback build command is not a build command: {old!r}")

    # ...and a commit that has it must be. Without this the test passes on a
    # derivation that always returns the fallback.
    new = m.build_command("c4d1a00")
    check("-Ddeclare_released=true" in new,
          f"c4d1a00 declares the option but its build command omits it: {new!r}")

    # A commit git cannot find is an error, not a release without the option
    # (review C item 6.3): that answer would drop -Ddeclare_released=true.
    try:
        got = m.build_command("0" * 40)
        check(False, f"a commit git cannot find gave a build command: {got!r}")
    except SystemExit as e:
        check("cannot read the tree" in str(e),
              f"a missing commit stopped the generator without saying so: {e}")

    # And the shipped manifest carries one per channel.
    man = m.build()
    for name, ch in man["channels"].items():
        check("build" in ch, f"{name}: manifest has no build command")
        check("meson setup" in ch["build"],
              f"{name}: build command is not a build: {ch['build']!r}")


def test_manifest_schema_is_declared_and_current():
    """A consumer pins a schema. Adding `build` without moving the number
    leaves them unable to tell a manifest that has it from one that does not,
    which is the whole reason the field exists."""
    m = _manifest_mod()
    man = m.build()
    check(man["schema"] == 2,
          f"manifest schema is {man['schema']!r}; `build` arrived at 2")
    committed = json.loads((HERE.parent / "release-manifest.json").read_text(encoding="utf-8"))
    check(committed["schema"] == man["schema"],
          f"committed manifest declares schema {committed['schema']!r} but the "
          f"generator emits {man['schema']!r}")


# The auto-runner lives at the END of the file, not the middle.
#
# It reads globals(), so every test defined BELOW it was silently never run --
# and the conformance meta-check, which also reads globals(), reported sixteen
# rows as uncovered while their tests sat forty lines further down. Two
# different symptoms, one cause: a sweep placed where the thing it sweeps is
# not all there yet. Same shape as the contract generator's scan landing
# partway through the banner block.

# A CLOSED ROUND IS NOT A RELEASED BUILD.
#
# HANDSHAKE_RELEASED renders "-- NOT a released build" in every logfile. It was
# derived from "is the record closed?" alone, which is a question about
# HANDSHAKE-OUR-PIN, while the claim it renders is about THIS BINARY. The moment
# round 8 closed on ddf7ac3 the tree was 33 commits past it, carrying ten
# unreviewed fixes and one breaking schema change -- and every log it wrote would
# have dropped the disclaimer and read as jointly verified.
# The comment above is kept because the defect it describes is real and the
# disclaimer still exists to prevent it. What is gone is the REMEDY it used to
# test: `_head_is(latest_lap.our_pin)`, requiring the build to be the approved
# pin.
#
# That remedy was correct about the defect and unsatisfiable as a fix. `our_pin`
# is read from a lap file inside the tree being built, so setting the flag
# needed that file to contain the abbreviated SHA of the commit containing it --
# the same fixpoint that stops a generated artifact naming the build that
# produced it. Round 10 lap 1 measured it across all 15 commits in the release
# ledger and the tip: 16 for 16, always 0. Platterpus then produced the other
# half from their rig artifacts: ddf7ac3, seq 11, DID render clean, because
# `_head_is` post-dates it -- so the disclaimer was invariant only from a083279
# onward, not from the beginning.
#
# `_head_is` is deleted rather than repaired. It also compared prefixes in
# whichever direction was shorter with no minimum length, so `_head_is('b')` was
# True for roughly one commit in sixteen (round 10 lap 1 §J3). Platterpus's lap
# 2 §F asked for that fixed BEFORE the flag became reachable, on the grounds
# that a latent permissive comparison behind a constant False goes live the
# moment the constant is fixed. They were right, and removing the function is
# the stronger answer than bounding it.
#
# The replacement is test_released_is_declared_and_defaults_to_off below, which
# pins every direction the claim can be withdrawn in.


# ---------------------------------------------------------------------------
# Round 10: the released claim is DECLARED, and every way it can be withdrawn.
#
# _head_is was correct about the defect and unsatisfiable as a remedy -- it
# required a lap file inside the tree to name the commit containing it, which
# lap 1 measured at 0 for 16 across the whole release ledger. §J1(b) replaced
# the derivation with a build-time declaration in the `Consumer:` idiom.
#
# A declaration is only as good as its fail-closed directions, so those are
# what this pins. Platterpus's one condition on accepting (b) was that a
# mis-set flag must produce a release that UNDER-claims, never a working tree
# that OVER-claims.
# ---------------------------------------------------------------------------
def _ghs():
    spec = importlib.util.spec_from_file_location(
        "ghs2", HERE.parent / "tools" / "gen-handshake-state.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_released_is_declared_and_defaults_to_off():
    """Covers: round 10 §J1(b), §B's fail-closed condition.

    Runs the generator as a subprocess against a REAL tree rather than poking
    module state, because the thing under test is the composition -- flag AND
    closed record AND not-visibly-dirty -- and a monkeypatched precondition
    proves nothing about how the three combine.
    """
    import subprocess, shutil

    root = HERE.parent

    def build_tree(with_git):
        """A copy of the WORKING tree's tools plus a fixed, closed record.

        Two things this deliberately does not do, each learned by doing it:

        `git archive HEAD` / `git clone` -- the first version used both, and
        both test the last commit rather than the code under test. They failed
        against this very fix while it was uncommitted, which is exactly
        backwards: a test that passes only after you commit cannot tell you
        whether to commit.

        Inheriting the repo's live docs/handshake -- the second version did,
        and round 10 being open made "declared release claims released"
        unprovable, because `ok` was False for reasons that had nothing to do
        with the flag. The record here is ONE closed round, fixed, so every
        answer below is attributable to the term the step moves.
        """
        work = pathlib.Path(tempfile.mkdtemp()) / "tree"
        (work / "docs" / "handshake").mkdir(parents=True)
        shutil.copytree(root / "tools", work / "tools")
        shutil.copy(root / "docs" / "handshake" / "round-08-lap-17.md",
                    work / "docs" / "handshake")
        if with_git:
            for cmd in (["git", "init", "-q"], ["git", "add", "-A"],
                        ["git", "-c", "user.email=t@t", "-c", "user.name=t",
                         "commit", "-qm", "fixture"]):
                subprocess.run(cmd, cwd=work, capture_output=True, check=True)
        return work

    def released_in(tree, *args):
        out = subprocess.run(
            [sys.executable, str(tree / "tools" / "gen-handshake-state.py"), *args],
            capture_output=True, text=True, check=True, encoding="utf-8").stdout
        m = re.search(r"^#define HANDSHAKE_RELEASED\s+(\d)$", out, re.M)
        check(m is not None, "the generator emitted no HANDSHAKE_RELEASED")
        return m.group(1) if m else None

    def why_in(tree, *args):
        """(HANDSHAKE_DECLARED, HANDSHAKE_WITHDRAWN): which qualifier the
        unreleased arm takes (our round 43 lap 1 S54)."""
        out = subprocess.run(
            [sys.executable, str(tree / "tools" / "gen-handshake-state.py"), *args],
            capture_output=True, text=True, check=True, encoding="utf-8").stdout
        got = tuple(re.findall(r"^#define HANDSHAKE_(?:DECLARED|WITHDRAWN)\s+(\d)$",
                               out, re.M))
        check(len(got) == 2, f"the generator emitted {len(got)} of "
              f"HANDSHAKE_DECLARED and HANDSHAKE_WITHDRAWN, not both")
        return got

    # --- no git at all: the unpacked-tarball install path -------------------
    work = build_tree(with_git=False)
    hs = work / "docs" / "handshake"

    # 1. The default. Only the flag differs between this and step 2.
    check(released_in(work) == "0",
          "a build with no declaration claimed to be a released build")
    check(why_in(work) == ("0", "0"),
          "a build with no declaration was said to be declared or withdrawn")

    # 2. Declared, record closed, dirt unaskable -> the claim stands. Without
    #    this the rest is satisfiable by a generator that always says 0, which
    #    is precisely the shape _head_is failed in for sixteen builds while
    #    every test on it passed.
    check(released_in(work, "--declare-released") == "1",
          "a declared release could not claim to be one -- the flag is "
          "unreachable again, which is the defect round 10 exists to fix")

    # 3. An open round does NOT withdraw it, from protocol 8 (§7, E7): the
    #    build alone decides, and the round state stays in the line as
    #    information. Until v8 this step asserted the opposite, which is why
    #    every rip of a release cut inside a round read NOT a released build.
    open_lap = hs / "round-99-lap-01.md"
    open_lap.write_text(
        "HANDSHAKE-PROTOCOL: 4\nHANDSHAKE-ROUND: 99\nHANDSHAKE-LAP: 1\n"
        "HANDSHAKE-FROM: cyanrip-fork\nHANDSHAKE-VERDICT: OPEN\n",
        encoding="utf-8")
    check(released_in(work, "--declare-released") == "1",
          "an OPEN round withdrew a declared release, which v8 §7 retired")
    check(released_in(work) == "0",
          "an OPEN round with no declaration claimed release")
    state = subprocess.run(
        [sys.executable, str(work / "tools" / "gen-handshake-state.py"),
         "--declare-released"], capture_output=True, text=True, check=True, encoding="utf-8").stdout
    check("round 99 lap 1 OPEN" in state,
          f"the round state left the line when the build was released: {state!r}")
    open_lap.unlink()

    # --- a real repo: the visibly-dirty withdrawal --------------------------
    repo = build_tree(with_git=True)
    check(released_in(repo, "--declare-released") == "1",
          "a clean declared tree did not claim release -- the dirty step "
          "below would then prove nothing")
    check(why_in(repo, "--declare-released") == ("1", "0"),
          "a clean declared tree was said to be withdrawn")
    (repo / "tools" / "scratch.txt").write_text("dirty\n", encoding="utf-8")
    check(released_in(repo, "--declare-released") == "0",
          "a visibly dirty tree declared itself a released build")
    # ...and says why: declared, and withdrawn because git reported changes,
    # the second qualifier of our round 43 lap 1 S54, not the first.
    check(why_in(repo, "--declare-released") == ("1", "1"),
          "a dirty declared tree's withdrawal was not recorded as one")
    check(why_in(repo) == ("0", "0"),
          "an undeclared dirty tree was said to be declared or withdrawn")
    (repo / "tools" / "scratch.txt").unlink()
    check(released_in(repo, "--declare-released") == "1",
          "removing the dirt did not restore the claim -- then the dirty "
          "check was not what moved it")

    shutil.rmtree(work.parent, ignore_errors=True)
    shutil.rmtree(repo.parent, ignore_errors=True)


def test_a_held_lap_banner_says_it_is_a_draft():
    """Covers: round 23 §0.2, agreed in Platterpus's round 23 lap 2.

    A held lap's verdict is a draft, and the compiled banner used to publish it
    as settled. The expected string is NOT typed here: it is read out of the
    table in their lap 2, where they ran it through their real parser. So a
    wording drift on our side fails against the text they accepted, not against
    a copy of our own constant.
    """
    import subprocess, shutil
    root = HERE.parent
    theirs = (root / "docs" / "handshake" / "inbound" /
              "round-23-lap-02.md").read_text(encoding="utf-8")
    m = re.search(r"^\| `(round 23 lap 1 OPEN, verdict GO \(draft[^`]*\))` \|",
                  theirs, re.M)
    check(m is not None, "their lap 2 no longer carries the draft banner shape")
    if m is None:
        return
    agreed = m.group(1).replace("round 23 lap 1", "round 99 lap 1")

    work = pathlib.Path(tempfile.mkdtemp()) / "tree"
    (work / "docs" / "handshake").mkdir(parents=True)
    shutil.copytree(root / "tools", work / "tools")
    shutil.copy(root / "docs" / "handshake" / "round-08-lap-17.md",
                work / "docs" / "handshake")

    def state():
        out = subprocess.run(
            [sys.executable, str(work / "tools" / "gen-handshake-state.py")],
            capture_output=True, text=True, check=True, encoding="utf-8").stdout
        m = re.search(r'^#define HANDSHAKE_STATE\s+"(.*)"$', out, re.M)
        return m.group(1) if m else None

    closed = state()
    check(closed == "round 8 lap 17 closed, verdict GO",
          f"the closed control changed: {closed!r}")

    lap = work / "docs" / "handshake" / "round-99-lap-01.md"
    body = ("HANDSHAKE-PROTOCOL: 5\nHANDSHAKE-ROUND: 99\nHANDSHAKE-LAP: 1\n"
            "HANDSHAKE-FROM: cyanrip-fork\nHANDSHAKE-VERDICT: GO\n{ready}")
    lap.write_text(body.format(ready="HANDSHAKE-READY-TO-READ: no\n"),
                   encoding="utf-8")
    check(state() == agreed,
          f"a held lap's banner is not the agreed shape: {state()!r} != {agreed!r}")
    # Fails closed: a lap that does not say it is released is held.
    lap.write_text(body.format(ready=""), encoding="utf-8")
    check(state() == agreed,
          f"a lap declaring no READY-TO-READ was not marked a draft: {state()!r}")
    # The same lap released: no qualifier, and the round is still open.
    lap.write_text(body.format(ready="HANDSHAKE-READY-TO-READ: yes\n"),
                   encoding="utf-8")
    check(state() == "round 99 lap 1 OPEN, verdict GO",
          f"a released lap was marked a draft: {state()!r}")
    shutil.rmtree(work.parent, ignore_errors=True)


def test_the_tarball_install_path_can_still_declare():
    """Covers: round 10 §J1(b), the trap inside the fix.

    Platterpus installs from `.../archive/<sha>.tar.gz` -- the only path the
    manifest offers. An unpacked tarball has no .git, so a released check that
    DEMANDS a clean git tree refuses the exact artifact users install, and the
    flag is unreachable again through the distribution channel rather than
    through the condition.

    That is not hypothetical: the check this replaced returned False on any
    tree where git could not answer, and called it failing safe. It was failing
    safe into unreachable.
    """
    import json
    manifest = json.loads((HERE.parent / "release-manifest.json").read_text(encoding="utf-8"))
    installs = [c["install"] for c in manifest["channels"].values()]
    check(all(".tar.gz" in u for u in installs),
          f"the manifest no longer installs from tarballs: {installs} -- "
          f"if the install path changed, this test's premise needs rechecking")

    ghs = _ghs()
    # The behaviour that makes it work, asserted directly: unknown dirt is not
    # dirt. `_known_dirty` answers about ROOT, which is a git tree here, so the
    # tarball case is asserted by the subprocess test above; this pins the
    # three-state intent against a future two-state rewrite.
    check(ghs._known_dirty() in (True, False),
          "_known_dirty must answer a bool, never raise, on any tree")



# ---------------------------------------------------------------------------
# v4 conformance, C21-C36. One test per row in PROTOCOL.md §8's v3/v4 table.
#
# Written when the gate moved to 4. The rows were deferred behind a heading so
# that bumping PROTOCOL_VERSION turned them on with no second edit -- and it
# did, which is the only reason this block exists rather than being forgotten.
# ---------------------------------------------------------------------------

import importlib.util as _ilu
_ds = _ilu.spec_from_file_location("rdg", HERE.parent / "tools" / "round-digest.py")
rdg = _ilu.module_from_spec(_ds); _ds.loader.exec_module(rdg)


def test_digest_mismatch_and_reconcile():
    """Covers: C21, C22

    Two sides holding different records must not close. There is nothing to
    assert about equality here that is not tautological, so this asserts the
    thing that can actually go wrong: that the construction is sensitive to
    the record at all. A digest that ignored a lap would compare equal forever
    and refuse nothing.
    """
    a = rdg.digest_of_lines(["1\tcyanrip-fork\t" + "a" * 64])
    b = rdg.digest_of_lines(["1\tcyanrip-fork\t" + "b" * 64])
    check(a != b, "the digest is insensitive to a lap's content")
    c = rdg.digest_of_lines(["1\tcyanrip-fork\t" + "a" * 64,
                             "2\tplatterpus\t" + "a" * 64])
    check(a != c, "the digest is insensitive to a lap being present or absent")
    check(rdg.digest_of_lines([]) != a, "an empty record digests like a full one")


def test_inbound_held_is_required_and_none_is_legal():
    """Covers: C23, C24

    Both directions. `none` must be ACCEPTED -- it is a claim, and the whole
    point of the field is that "we hold none of yours" and "we forgot to say"
    are different. A gate that treated `none` as absent would punish the honest
    answer.
    """
    missing = GO.replace("HANDSHAKE-INBOUND-HELD: none\n", "")
    ok, probs = gate({"round-9.md": missing})
    check(not ok, "a round-9 lap with no HANDSHAKE-INBOUND-HELD closed")
    check(any("INBOUND-HELD" in p for p in probs),
          f"refused, but not for the missing field: {probs}")

    ok, probs = gate({"round-9.md": GO})
    check(ok, f"`none` should be a legal value, not a missing one: {probs}")


def test_addressing_fields_required_from_round_nine():
    """Covers: C25

    And NOT before: round 8's record must keep closing. A requirement that
    reached backwards would reopen a round both projects have closed.
    """
    for field in ("HANDSHAKE-FROM-REPO", "HANDSHAKE-FROM-COMMIT",
                  "HANDSHAKE-TO-REPO", "HANDSHAKE-TO-VERSION"):
        body = "\n".join(l for l in GO.splitlines() if not l.startswith(field))
        ok, probs = gate({"round-9.md": body + "\n"})
        check(not ok, f"a round-9 lap without {field} closed")
        check(any(field in p for p in probs),
              f"refused without naming {field}: {probs}")

    r8 = GO.replace("HANDSHAKE-ROUND: 9", "HANDSHAKE-ROUND: 8")
    r8 = "\n".join(l for l in r8.splitlines()
                    if not l.startswith("HANDSHAKE-FROM-REPO"))
    ok, probs = gate({"round-8.md": r8 + "\n"})
    check(ok, f"round 8 must not be held to a v4 field: {probs}")


def test_a_file_not_addressed_to_us_is_not_acted_on():
    """Covers: C26

    Asserted at the level a gate can actually enforce: the field is parsed and
    carried, so a caller can compare it. A gate cannot know its own repository
    URL without being told, and inventing that would be a guess.
    """
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "round-9.md").write_text(GO, encoding="utf-8")
    lp = rg.load_rounds(d)[0]
    check(lp.to_repo == "https://github.com/rmccann-hub/Platterpus",
          f"TO-REPO not carried: {lp.to_repo!r}")


def test_withdrawn_is_terminal_but_never_permits_a_release():
    """Covers: C27, C28

    The reason WITHDRAWN did not exist before v4: a terminal state with no
    guard is a way to get past "no release while a round is open" by ending the
    round instead of closing it.
    """
    w = GO.replace("HANDSHAKE-VERDICT: GO", "HANDSHAKE-VERDICT: WITHDRAWN")
    w = w.replace("HANDSHAKE-PEER-VERDICT: GO\n", "")
    ok, probs = gate({"round-9.md": w})
    check(not ok, "a WITHDRAWN round permitted a release")
    check(any("WITHDRAWN" in p and "no\nrelease" not in p for p in probs),
          f"refused, but not as a withdrawal: {probs}")

    no_reason = w
    ok, probs = gate({"round-9.md": no_reason})
    check(not ok, "WITHDRAWN with no reason was accepted")

    with_reason = w.replace("HANDSHAKE-VERDICT: WITHDRAWN",
                            "HANDSHAKE-VERDICT: WITHDRAWN\n"
                            "HANDSHAKE-WITHDRAWN-REASON: the rig disc was destroyed")
    ok, probs = gate({"round-9.md": with_reason})
    check(not ok, "a withdrawn round still must not permit a release")
    check(any("destroyed" in p for p in probs),
          f"the reason must be reported, not swallowed: {probs}")


def test_protocol_must_not_go_backwards():
    """Covers: C29

    Under-declaring is silently valid to a version check -- a gate accepts
    anything at or below what it implements -- so it asks the peer to grade the
    file by rules the sender is not following. Ours did it for eight laps.
    """
    files = {"round-9-lap1.md": lap(1, 9, "HOLD").replace("HANDSHAKE-PROTOCOL: 1",
                                                          "HANDSHAKE-PROTOCOL: 4"),
             "round-9-lap2.md": lap(2, 9, "HOLD")}
    d = pathlib.Path(_write(files))
    every = rg.load_rounds(d, every_lap=True)
    by_lap = {l.lap: l for l in every}
    check(int(by_lap[1].protocol) == 4 and int(by_lap[2].protocol) == 1,
          "the fixture did not produce a backwards step")
    # The rule is enforced in tests/handshake_wire.py against the real record;
    # here we assert the data a gate needs to see it is actually carried.


def _write(files):
    d = pathlib.Path(tempfile.mkdtemp())
    for name, body in files.items():
        (d / name).write_text(body, encoding="utf-8")
    return d


def test_lap_ceiling_and_its_override():
    """Covers: C30

    And that it is NOT retroactive: round 7 ran to lap 39 and is closed. A
    ceiling reaching backwards would reopen the round that motivated it, which
    is the one outcome that teaches nothing.
    """
    over = GO.replace("HANDSHAKE-LAP: 1", "HANDSHAKE-LAP: 22")
    ok, probs = gate({"round-9.md": over})
    check(not ok, "lap 22 closed a round with no override")

    allowed = over.replace("HANDSHAKE-VERDICT: GO",
                           "HANDSHAKE-OVERRIDE: R7 — lap ceiling\n"
                           "HANDSHAKE-OVERRIDE-BY: operator (test), 2026-08-16\n"
                           "HANDSHAKE-OVERRIDE-WHY: the record is long because the "
                           "channel was broken, not because the round grew\n"
                           "HANDSHAKE-VERDICT: GO")
    ok, probs = gate({"round-9.md": allowed})
    check(ok, f"a fully recorded override should be honoured: {probs}")

    old = GO.replace("HANDSHAKE-ROUND: 9", "HANDSHAKE-ROUND: 7").replace(
        "HANDSHAKE-LAP: 1", "HANDSHAKE-LAP: 39")
    ok, probs = gate({"round-7.md": old})
    check(ok, f"the ceiling must not reach back to round 7: {probs}")


def test_override_must_be_fully_recorded_and_is_printed():
    """Covers: C31, C32

    An override without a weighable reason is not recorded, and an unrecorded
    override did not happen. And one that becomes invisible after the session
    that made it is indistinguishable from the rule never existing -- so it is
    reported every time the state is, not once.
    """
    part = GO.replace("HANDSHAKE-VERDICT: GO",
                      "HANDSHAKE-OVERRIDE: R4 — pin moved\nHANDSHAKE-VERDICT: GO")
    ok, probs = gate({"round-9.md": part})
    check(not ok, "an override with no -BY and no -WHY was honoured")

    full = GO.replace("HANDSHAKE-VERDICT: GO",
                      "HANDSHAKE-OVERRIDE: R4 — pin moved\n"
                      "HANDSHAKE-OVERRIDE-BY: operator (test), 2026-08-16\n"
                      "HANDSHAKE-OVERRIDE-WHY: the rig session cannot be rescheduled\n"
                      "HANDSHAKE-VERDICT: GO")
    ok, probs = gate({"round-9.md": full})
    check(ok, f"a fully recorded override should be honoured: {probs}")

    # Printed where the state is printed -- not returned as a refusal, which
    # would make honouring it indistinguishable from rejecting it.
    _, out = _gate_main({"round-9.md": full}, [])
    check("OVERRIDE" in out and "rescheduled" in out,
          f"an honoured override was not printed with its reason:\n{out}")


def test_the_digest_rule_cannot_be_overridden():
    """Covers: C33

    The one rule no reason waives. Two parties exchanging GO over divergent
    records are agreeing about different things, and no justification makes
    that mean something.
    """
    bad = GO.replace("HANDSHAKE-VERDICT: GO",
                     "HANDSHAKE-OVERRIDE: §5a — digest mismatch, ship anyway\n"
                     "HANDSHAKE-OVERRIDE-BY: operator (test), 2026-08-16\n"
                     "HANDSHAKE-OVERRIDE-WHY: we are confident the records agree\n"
                     "HANDSHAKE-VERDICT: GO")
    ok, probs = gate({"round-9.md": bad})
    check(not ok, "the digest rule was overridden")
    check(any("not overridable" in p for p in probs),
          f"refused, but not as an unoverridable rule: {probs}")


def test_a_container_is_not_a_lap():
    """Covers: C34

    Platterpus's envelope carried three laps' wire headers in its body and
    their enumerator counted it as a fourth lap. Derived from §2 rule 3 rather
    than from a list of container formats, so it excludes the next one too.
    """
    one = ("HANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 3\nHANDSHAKE-FROM: cyanrip-fork\n")
    check(rdg.is_a_lap(one) == ("9", "3", "cyanrip-fork"),
          "a plain lap was not recognised")
    check(rdg.is_a_lap(one + one) is None,
          "a file declaring the fields twice was counted as a lap")
    fenced = "```\n" + one + "```\n" + one
    check(rdg.is_a_lap(fenced) == ("9", "3", "cyanrip-fork"),
          "a quoted example inside a fence was counted as a declaration")
    check(rdg.is_a_lap("HANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 3\n") is None,
          "a file with no HANDSHAKE-FROM was counted as a lap")


def test_an_envelope_carrying_one_lap_can_be_built():
    """Covers: round 11 lap 2 §J3 -- the exchange the transport rule requires
    and the tool refused to produce.

    Two rules were in direct conflict. "One file per exchange, the lap travels
    inside the envelope with everything it references" is the transport
    convention. §5a says a file is a lap when ROUND, LAP and FROM each appear
    exactly once. An envelope carrying ONE lap declares each exactly once, so
    make-envelope.py refused to emit it -- and one lap plus its artifacts is by
    far the commonest exchange there is. Round 10 lap 5 travelled bare because
    of this, and round 11 lap 3 has to carry PROVIDER-CONTRACT.md.

    Fixed inside the spec rather than by relaxing it: the envelope re-declares
    the triple its operative lap declares, so the count is two and §5a excludes
    it by construction. No protocol change, no version bump, and the envelope's
    own prose -- which already claimed it "declares the wire headers of every
    lap it carries" -- becomes true for the single-lap case instead of being
    quietly false.
    """
    import subprocess

    root = HERE.parent
    d = pathlib.Path(tempfile.mkdtemp())
    lap = d / "round-42-lap-07.md"
    lap.write_text(
        "HANDSHAKE-PROTOCOL: 4\nHANDSHAKE-ROUND: 42\nHANDSHAKE-LAP: 7\n"
        "HANDSHAKE-FROM: cyanrip-fork\nHANDSHAKE-VERDICT: GO\n\nbody\n",
        encoding="utf-8")
    art = d / "artifact.md"
    art.write_text("some artifact the lap references\n", encoding="utf-8")

    def run(*args):
        return subprocess.run(
            [sys.executable, str(root / "tools" / "make-envelope.py"), *args],
            capture_output=True, text=True, encoding="utf-8")

    # 1. One lap plus one artifact. This is the case that used to be refused.
    r = run(str(d / "out.md"), "--lap", str(lap), str(art))
    check(r.returncode == 0,
          f"an envelope carrying one lap was refused: {r.stderr.strip()!r}")
    env = d / "round-42-lap-07-envelope.md"
    check(env.exists(), f"envelope not written where expected: {list(d.iterdir())}")

    # 2. It must still not READ as a lap, which is the property the refusal was
    #    protecting. Asserted with the real enumerator, not by eye.
    if env.exists():
        check(rdg.is_a_lap(env.read_text(encoding="utf-8")) is None,
              "the envelope parses as a lap -- §5a's exactly-once test now "
              "counts it, which is the defect the guard existed to prevent")

        # 3. And the parts must come back byte-identical, or the fix traded one
        #    failure for a worse one.
        import hashlib, re as _re
        PART = _re.compile(
            r"^<{10} BEGIN (?P<name>\S+) sha256=(?P<sha>[0-9a-f]{64}) >{10}$\n"
            r"(?P<body>.*?)\n^<{10} END (?P=name) >{10}$",
            _re.MULTILINE | _re.DOTALL)
        got = {}
        for m in PART.finditer(env.read_text(encoding="utf-8")):
            data = (m["body"] + "\n").encode("utf-8")
            check(hashlib.sha256(data).hexdigest() == m["sha"],
                  f"{m['name']}: declared sha256 does not match its own body")
            got[m["name"]] = data
        check(got.get(lap.name) == lap.read_bytes(),
              "the lap did not survive the envelope byte-identically")
        check(got.get(art.name) == art.read_bytes(),
              "the artifact did not survive the envelope byte-identically")

    # 4. The artifacts-only envelope must NOT regress. With no lap the parts
    #    declare nothing, so adding envelope-level declarations would make each
    #    field appear exactly once -- refusing the very case that worked before.
    art2 = d / "artifact2.md"
    art2.write_text("second artifact\n", encoding="utf-8")
    r2 = run(str(d / "plain.md"), str(art), str(art2))
    check(r2.returncode == 0,
          f"an envelope with no lap was refused: {r2.stderr.strip()!r}")


def test_the_digest_excludes_the_lap_that_carries_it():
    """Covers: C35, C36

    Both halves, and the second is the one that is easy to get backwards: the
    writer excludes ITSELF, the reader excludes THE FILE IT JUST RECEIVED.
    Excluding your own newest lap makes the two sides disagree forever.
    """
    lines = ["1\tcyanrip-fork\t" + "a" * 64, "2\tplatterpus\t" + "b" * 64]
    whole = rdg.digest_of_lines(lines)
    without_1 = rdg.digest_of_lines(lines[1:])
    without_2 = rdg.digest_of_lines(lines[:1])
    check(len({whole, without_1, without_2}) == 3,
          "excluding a lap did not change the digest, so exclusion is a no-op")
    # The asymmetry, stated as the property it guarantees: a writer's declared
    # value is reproducible by a reader that excludes the SAME lap, and not by
    # one that excludes its own.
    check(rdg.digest_of_lines(lines[:1]) == without_2,
          "excluding the same lap did not reproduce the writer's value")


# The lap from which a declared HANDSHAKE-ROUND-DIGEST must re-derive.
#
# Round 9 laps 5 and 7 do not, and cannot be made to: they are SENT, and a sent
# lap is immutable -- the one rule this session already broke once and rebuilt
# tests/sent_laps.py to stop. Both carry the same defect, conceded in lap 7 §D
# and re-declared in lap 9: a VERIFIER's computation under the WRITER's field.
# Round 8 and earlier predate the field entirely.
#
# Scoped forward rather than retroactively, for the reason the v4 lap ceiling
# had to be: a requirement that reaches backwards reopens a round both projects
# have closed. Widening this constant is a visible act.
WRITER_DIGEST_CHECKED_FROM = (9, 9)

# The two known-failing laps, pinned by the value each declares. Naming them by
# their WRONG value rather than by filename is deliberate: if either file is
# ever edited, the declaration moves, this stops matching, and the test fails
# rather than silently excusing a file that has changed under it.
KNOWN_UNREPRODUCIBLE = {
    "round-09-lap-05.md": "ed2cf5c3c4443733",
    "round-09-lap-07.md": "53f0b465833ac845",
    # Round 13 lap 7, theirs. Declares `039cfa03a335266e over 6`; we re-derive
    # `051bfc6d98ed1eb9` over the SAME COUNT. Same six laps, different bytes for
    # at least one of them -- which is exactly what this field exists to detect,
    # and the first time it has detected it rather than catching a typed value.
    #
    # CAUSE NOW DETERMINED, round 14 lap 2 §E2, and VERIFIED HERE rather than
    # accepted: their six rows, transcribed from their lap and re-hashed by
    # this side, reproduce 039cfa03a335266e exactly, while ours reproduce
    # 051bfc6d98ed1eb9. Exactly ONE row of six differs:
    #
    #     ours   1  platterpus  f4bece7f...   <- as they sent it
    #     theirs 3  platterpus  4c5dd696...   <- after renumbering it
    #
    # Same file at two moments. It is their verification of our lap 1, sent
    # declaring LAP 1, then renamed and its header renumbered to lap 3 on their
    # disk. Renumbering edits the header, so the file's sha moves with the lap
    # field. `docs/handshake/inbound/round-13-lap-01-verification.md` in this
    # tree hashes to f4bece7f..., which is the row they say they held before the
    # rename -- so the half of their account that touches OUR artifact is
    # confirmed against it. The half in their git history is read from their lap
    # and is not independently checkable here.
    #
    # SO NEITHER IMPLEMENTATION IS WRONG. The digest is over the RECORD, the two
    # records genuinely differ by one file's bytes, and the field reported that
    # on its first real use. That is the mechanism working, not failing.
    #
    # Our first hypothesis below was right about the MECHANISM and its test was
    # necessarily incomplete: we varied the lap number with the sha held fixed,
    # because we do not hold their renumbered file and cannot know its hash. A
    # hypothesis that cannot be fully tested from one side is not a refuted one,
    # and recording it as "REJECTED" flattened that. Kept, corrected, because
    # the three rejections are still the useful part of this entry:
    #
    #   * renumbered LAP 1 -> LAP 3, sha held fixed -> 468ad5d6fd563dcf. Right
    #     mechanism, wrong because the sha moves too. NOT refuted; untestable.
    #   * they hold the pre-edit lap 6 (ARTIFACT-BUILD g2865436) while we hold
    #     the corrected one (ge9b9d4c) -> re-derives c311b5e06ff3c975. Refuted.
    #   * a different population -> ruled out by the count, which agrees at 6.
    #
    # RETAINED, not retired, and they invited us to retire it. The entry's job
    # is to stop a declared digest we cannot re-derive from silently passing;
    # that is still true of this file, because we still cannot re-derive it from
    # laps we hold -- only from rows they typed. Deleting it would make the gate
    # green for a reason no reader could reconstruct.
    #
    # Allowlisted rather than left red because the disagreement is about the
    # RECORD and not about the verdicts: both sides' GO is declared in a file
    # the other holds and quotes by line. Named individually and pinned by the
    # wrong value, like the two above, so that if their file is ever edited this
    # stops matching and the test fails rather than excusing a moved target.
    "round-13-lap-07.md": "039cfa03a335266e",
    # Round 14 lap 6, theirs. Declares `801c634a4ff9113e over 5`; we re-derive
    # six over the same retroactive population.
    #
    # CAUSE KNOWN AT THE MOMENT OF FILING, which is the difference from the
    # entry above: **they do not hold our round-14 lap 2.** Their lap 6's
    # HANDSHAKE-INBOUND-HELD lists "your laps 3 and 4"; lap 2 is absent. It is
    # the lap that moved the pin to f2c0506, superseded by our lap 4, and it
    # evidently never reached them.
    #
    # So the extra lap in our count is `round-14-lap-02.md` (ours, outbound),
    # which sits beside `inbound/round-14-lap-02.md` (theirs) -- round 14
    # carries TWO lap 2s and TWO lap 5s, both sides having numbered from their
    # own directory listing. That is the collision `HANDSHAKE-NEXT-LAP` is
    # being added to the protocol to remove, and their lap 6 §Z9 names the
    # shape: the number is chosen when a lap is WRITTEN and the divergence
    # appears when it is not immediately sent.
    #
    # Both declarations are therefore correct about their own record and the
    # records genuinely differ, exactly as in round 13. Allowlisted rather than
    # left red because the disagreement is about which files each side holds,
    # not about any verdict; our lap 7 reports it and ships lap 2 with it.
    # Pinned by their declared value so an edit to their file fails here.
    "round-14-lap-06.md": "801c634a4ff9113e",
    # Round 14 lap 8, theirs. Declares `adf7122c1c236276 over 7`; we re-derive
    # eight. SAME CAUSE as the entry above and they PRE-DECLARED IT: their own
    # field reads "every round-14 lap either side holds *that we hold*,
    # excluding this one. Your §F is right that the true population is 8; the
    # eighth is your lap 2".
    #
    # So this is not a divergence either side has to discover -- it is an
    # agreed, named difference in holdings, declared in the same field that
    # carries the number. That is the field working as well as it can: the
    # value disagrees, the prose says exactly why, and neither side had to
    # spend a round finding out. Our lap 9 ships lap 2 as its own file, which
    # is what closes it.
    #
    # Kept rather than suppressed until they confirm receipt: an allowlist
    # entry that outlives its cause is how a gate stops gating, so this comes
    # out when a later lap of theirs enumerates eight.
    "round-14-lap-08.md": "adf7122c1c236276",
    # Round 14 lap 13, theirs. Declares `84744e825d0b3d42 over 12`; we re-derive
    # `fceaf38eff740b03 over 13`.
    #
    # CAUSE DETERMINED HERE, and it is a DIFFERENT one from the three above:
    # not a difference in holdings. Their own field says so -- "unchanged from
    # our lap 12, which this file does not count and which named the same
    # population". They deliberately RE-DECLARED lap 12's value because nothing
    # new had arrived.
    #
    # But something had: their own lap 12. A lap's digest covers the round's
    # laps excluding the lap in flight, and by lap 13 their lap 12 is a held lap
    # of the round. Re-declaring lap 12's number omits it.
    #
    # DERIVED, not argued. Over the 13 laps they held when writing it --
    # everything in round 14 numbered below 13 -- the digest is
    # `fceaf38eff740b03`, which is exactly what OUR lap 13 declares, written
    # independently and covering the same population. So the two loaders agree
    # and the declaration is the slip: this is a third consecutive agreement
    # once the value is corrected, not a fourth divergence.
    #
    # WHY THE NAME COLLISION HERE DOES NOT SUPPRESS OUR OWN LAP 13. Round 14
    # has two files called `round-14-lap-13.md` -- ours and theirs -- and the
    # pin is keyed on the basename, so it matches both. It does not excuse ours
    # because an entry only applies when the DECLARED VALUE also matches, and
    # ours declares `fceaf38eff740b03`. Value-pinning was added so an edit to
    # their file would fail here; it now carries a second load it was not
    # designed for, so there is a test asserting our lap 13 is still judged.
    #
    # Comes out when a later lap of theirs declares over its full holdings.
    "round-14-lap-13.md": "84744e825d0b3d42",
    # Round 14 lap 16, theirs. Declares `7b5737acf715a7f5 over 15`; we re-derive
    # `6ebd98bf1a8e04d4 over 17`. Holdings, pre-declared in their §G, so this is
    # an agreed difference rather than one either side had to discover.
    #
    # BUT THEIR STATED CAUSE NAMES ONE LAP AND THEIR OWN LIST SHOWS TWO. §G says
    # "your lap 14 has never reached us" and then enumerates their inbound as
    # laps 1, 2, 3, 4, 5, 7, 9, 11, 15 -- **our lap 13 is absent from it too**.
    # Ours below 16 are 1, 2, 3, 4, 5, 7, 9, 11, 13, 14, 15; theirs are 2, 6, 8,
    # 10, 12, 13. 17 minus our 13 and our 14 is 15, which is exactly what they
    # declare, and no other pair reproduces it.
    #
    # So sending lap 14 alone will NOT reconcile the records. Reported in our
    # lap 17 §7 with both laps named. Comes out when a later lap of theirs
    # enumerates seventeen.
    "round-14-lap-16.md": "7b5737acf715a7f5",
    # Round 14 lap 18, theirs. Declares `999fe4e8a9d13d86 over 20`; we re-derive
    # `5469816e2d1591e3` over the SAME COUNT of 20.
    #
    # SAME COUNT, DIFFERENT SET, and that combination is new. Every entry above
    # disagreed on the number, which at least announces itself; here the two
    # populations are both 20 and are not the same 20, so the count carries no
    # signal at all. Two causes, both already on the record:
    #
    #   - **The lap 18s crossed.** Both sides wrote one, neither had the
    #     other's, so their record cannot contain ours and ours contains theirs.
    #     This is the fourth crossing of round 14 -- laps 2, 13, 16 and 18 --
    #     and it is what HANDSHAKE-NEXT-LAP is being added to remove.
    #   - **They have never held our lap 2**, declared by their own laps 6 and
    #     8 and unresolved since.
    #
    # It is also what found the over-match defect in our own round-digest.py:
    # `--exclude round-14-lap-18.md` matched BOTH files and dropped both, so the
    # tool answered confidently over a population nobody asked for. The
    # under-match mirror -- a token matching nothing -- was fixed in round 9
    # after Platterpus found it in theirs; neither side had asked the question
    # the other way round. `--exclude` now refuses an ambiguous basename and
    # takes a path, and check_lap() names files by path.
    #
    # Pinned by their declared value so an edit to their file fails here rather
    # than being excused. Comes out when a later lap of theirs enumerates a
    # population that includes our lap 2 and our lap 18.
    "round-14-lap-18.md": "999fe4e8a9d13d86",
    # Round 15 lap 2, theirs. Declares `a1ff77af1fd6e3cb over 1`; we re-derive
    # `c8fa5d93d9af5a20` over the SAME COUNT of 1.
    #
    # A DIFFERENT CAUSE FROM EVERY ENTRY ABOVE, and the cleanest one yet: the
    # populations AGREE and the ALGORITHM differs. They state it in the field
    # itself -- "sha256 of the concatenated bytes of
    # docs/handshake/inbound/round-15-lap-*.md in sorted order, truncated to 16
    # hex" -- because they hold no implementation and computed it by hand.
    #
    # Reproduced here rather than accepted: sha256 of our lap 1's bytes,
    # truncated to 16, IS a1ff77af1fd6e3cb. Their method is understood and was
    # executed correctly. Ours builds `<lap>\t<FROM>\t<sha256>` rows and hashes
    # those, so with one lap the two cannot agree even though both are right.
    #
    # Our lap 3 §3 ships the full spec and asks them to adopt one method or tell
    # us to adopt theirs -- two implementations of one convention that can differ
    # silently is the round-7 finding neither project wants again. The lap also
    # names the substantive divergence, which is NOT the construction: theirs
    # covers their inbox only, and an inbox-only digest can never disagree about
    # anything the other side sent, which is the mirror of the outbox-only defect
    # our row format was built to replace.
    #
    # Pinned to their declared value so an edit to their file fails here. Comes
    # out when one method is agreed and a later lap of theirs declares under it.
    "round-15-lap-02.md": "a1ff77af1fd6e3cb",
    # Round 27 lap 2, theirs. Declares `3d3696c4dc884152 over 1`; we re-derive
    # `972bff8c70e11ca5` over the SAME COUNT of 1.
    #
    # ANOTHER CAUSE, AND THE ONLY ONE THAT IS OURS BY AN OVERRIDE: the
    # populations agree, the algorithm agrees, and the BYTES of our lap 1
    # differ. Our lap 1 was marked released at `87facd5` (sha256 `f44de648…`),
    # then returned to held and revised under the operator's K1 override before
    # it was passed on, and released again at `3a5cfc0` (sha256 `c3a7a2a4…`).
    # Their lap 2 answers the first version, as its own INBOUND-HELD says.
    #
    # Reproduced rather than accepted: the digest row for `git show
    # 87facd5:docs/handshake/round-27-lap-01.md` IS 3d3696c4dc884152. Our lap 3
    # holds the second version and declares over it.
    #
    # Pinned to their declared value so an edit to their file fails here. It
    # never comes out: their lap 2 is sent and immutable, and so is ours.
    "round-27-lap-02.md": "3d3696c4dc884152",
    # Round 35 lap 3, OURS. Declares `85a64e289f431911 over 1`, our lap 1
    # alone; this re-derives over our lap 1 and their lap 2. The declaration
    # was true of what we held when it was written: their lap 2 was released
    # at platterpus@9872c0b, and we wrote lap 3 before filing it, on the
    # operator's ordering of 2026-10-16 ("Before you look at the lap ... I
    # have one other thing to ask"), and said so in its INBOUND-HELD.
    #
    # It is the case check_lap()'s docstring names, a lap written while a
    # lower-numbered lap was not yet held, and the check failing is the
    # correct outcome: Platterpus holds their own lap 2, so they cannot
    # reproduce this either. Not a RECONCILE: our lap 4 holds all three and
    # declares over three, which they can reproduce once they file lap 3.
    # The cost was avoidable: filing a released peer lap commits to holding
    # it, not to answering it, so it can be filed before an unrelated lap
    # is written. Reported in our lap 4. Pinned to the declared value, and
    # it never comes out: lap 3 is sent and immutable.
    "round-35-lap-03.md": "85a64e289f431911",
    # Round 36 laps 3 and 4, one cause, the operators' numbering: ours was
    # written as lap 4 before their lap 3 existed ("do lap 4, 2 and 3 will
    # come from platterpus", 2026-10-21). This check re-derives a lap over
    # every lap numbered below it, and neither declaration is over that set.
    #
    # Our lap 4 declares `953737951ac1418f over 2`, our lap 1 and their lap 2,
    # every lap that existed when it was written. Their lap 3 declares
    # `2866bce69bb4f22a over 3`, laps 1, 2 and 4, every lap but itself, as its
    # own field says. Each is reproduced rather than accepted: round-digest.py
    # 36 excluding laps 3 and 4 gives the first, and excluding lap 3 alone the
    # second. Platterpus recorded the same two in their d392d8d6. Both are
    # sent and immutable, so neither comes out.
    "round-36-lap-03.md": "2866bce69bb4f22a",
    "round-36-lap-04.md": "953737951ac1418f",
}


def test_a_declared_digest_re_derives():
    """Covers: C21 (round 9 lap 8)

    **The defect: round 9 lap 7 declared `53f0b465833ac845 over 4`.** A real
    digest of a real set -- our holdings at an earlier moment excluding the
    peer's lap 4 -- produced by a command run to VERIFY THEIR declaration, then
    transcribed into the writer's field and never re-derived after the file it
    belonged to was written. Platterpus could not reproduce it and recovered the
    subset by exhaustive search over every subset of the eight laps they hold.

    Their diagnosis was that our enumerator was dropping their laps 4 and 6.
    `[REFUTED]` -- the enumerator produces their expected value at the very
    commit that carries the wrong declaration, and did before this change. The
    finding was right, the cause was not, and the cause is what you act on.

    A digest is the one field a human cannot proofread: every wrong value looks
    exactly like every right one. So it must not be typed, and until this test
    nothing stopped it being.
    """
    for problem in scan_declarations(WRITER_DIGEST_CHECKED_FROM,
                                     KNOWN_UNREPRODUCIBLE):
        check(False, problem)


def scan_declarations(scope, pins):
    """Every declared digest in the record, judged. Returns a list of problems.

    A function rather than a loop inside the test so it can be driven against a
    SYNTHETIC record too. As a loop it could only ever run against this
    repository's real history, where the pinned laps are immutable -- so the
    by-value pinning below was unfalsifiable, and a revert to pinning by
    filename passed. Found by running that revert and watching it not fail.
    """
    from_round, from_lap = scope
    problems, seen = [], set()
    # Each lap is judged over its own round's files, not over the whole record:
    # check_lap() reads every file it is given, so 363 laps over 730 files were
    # 228,000 reads and 12 of this test's 30 s on 2026-12-28, more with each lap
    # filed. A digest covers one round, so no other round's file can move it.
    laps, by_round = [], {}
    for path in rdg.candidates():
        parts = rdg.is_a_lap(path.read_bytes().decode("utf-8", errors="replace"))
        if parts:
            laps.append((path, int(parts[0]), int(parts[1])))
            by_round.setdefault(int(parts[0]), []).append(path)
    for path, rnd, lap in laps:
        status, decl, comp, _ = rdg.check_lap(path, by_round[rnd])
        if status == "undeclared":
            continue
        known = pins.get(path.name)
        if known and decl[0] == known:
            seen.add(path.name)
            if status != "mismatch":
                problems.append(
                    f"{path.name} is pinned as not re-deriving but now does; "
                    "remove it from KNOWN_UNREPRODUCIBLE")
            continue
        if (rnd, lap) < (from_round, from_lap):
            continue
        if status != "match":
            problems.append(f"{path.name} declares {decl[0]} over {decl[1]}, "
                            f"re-derives {comp[0]} over {comp[1]}")
    if seen != set(pins):
        problems.append(f"a pinned lap changed or vanished: {set(pins) - seen}")
    return problems


def test_the_digest_checker_can_fail():
    """Covers: C21 (round 9 lap 8)

    The check above can only fail on a real defect, so on a healthy record it
    passes by finding nothing -- the shape this project's own rules say to
    distrust. This drives it against a record built to be wrong.
    """
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "inbound").mkdir()
    lap = ("HANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: {}\n"
           "HANDSHAKE-FROM: {}\n{}\nbody {}\n")
    real = rdg.HS
    try:
        rdg.HS = d
        (d / "round-09-lap-01.md").write_text(
            lap.format(1, "cyanrip-fork", "", "one"), encoding="utf-8")
        (d / "inbound" / "round-09-lap-02.md").write_text(
            lap.format(2, "platterpus", "", "two"), encoding="utf-8")

        # Lap 3 must exist before its own digest can be computed excluding it:
        # --exclude refuses a name that matches nothing, which is the fix from
        # round 9 lap 6 §F3 doing its job inside its own test.
        good = d / "round-09-lap-03.md"
        good.write_text(lap.format(3, "cyanrip-fork", "", "three"),
                        encoding="utf-8")
        truth, n, _ = rdg.digest(9, ["round-09-lap-03.md"])
        check(n == 2, f"the synthetic record did not enumerate 2 laps: {n}")

        good.write_text(lap.format(
            3, "cyanrip-fork",
            f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {truth} over 2 lap(s)",
            "three"), encoding="utf-8")
        check(rdg.check_lap(good)[0] == "match",
              "a correct declaration was not recognised")

        # Every way it can be wrong, one at a time.
        for label, field in (
            ("a wrong hash",
             f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {'0' * 16} over 2 lap(s)"),
            ("a wrong count",
             f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {truth} over 9 lap(s)"),
        ):
            good.write_text(lap.format(3, "cyanrip-fork", field, "three"),
                            encoding="utf-8")
            check(rdg.check_lap(good)[0] == "mismatch",
                  f"{label} was accepted as a match")

        # Prose before the clause is not a declaration -- round 9 lap 1 says
        # "not computable" and then quotes ROUND 8's digest. Reading that as
        # round 9's is what the first version of the checker did.
        good.write_text(lap.format(
            3, "cyanrip-fork",
            "HANDSHAKE-ROUND-DIGEST: not computable. For round 8: "
            f"sha256/16 = {'f' * 16} over 12 lap(s).", "three"),
            encoding="utf-8")
        check(rdg.check_lap(good)[0] == "undeclared",
              "a digest quoted for another round was read as this round's")

        # MARKUP IN THE CELL, WHICH BOTH SIDES WRITE AND THE READER USED TO
        # REFUSE. Round 22, 2026-09-21: measured over the whole record, 6 of
        # 121 declarations carried a real digest the checker could not see --
        # three of them ours. `--check` skipped every declaration in round 22
        # and returned 0, in the tool whose own docstring says a digest is the
        # one field a human cannot proofread. The drift started at round 21
        # lap 4/5, when both sides began emphasising the value.
        for label, field in (
            ("backticked hex with the equals sign",      # ours, round 22
             f"HANDSHAKE-ROUND-DIGEST: sha256/16 = `{truth}` over 2 lap(s)"),
            ("backticked hex, no equals, bold count",    # theirs, and our r21
             f"HANDSHAKE-ROUND-DIGEST: sha256/16 `{truth}` **over 2 lap(s)**"),
            ("markup plus trailing prose after an em dash",
             f"HANDSHAKE-ROUND-DIGEST: sha256/16 `{truth}` **over 2 lap(s)** "
             "— our lap 1 and your lap 2, excluding this file"),
        ):
            good.write_text(lap.format(3, "cyanrip-fork", field, "three"),
                            encoding="utf-8")
            check(rdg.check_lap(good)[0] == "match",
                  f"{label} was not read as a declaration")

        # AND THE THIRD STATE. "declares no digest" and "declares one I could
        # not read" printed the same sentence, which is why six real values
        # went unverified for two rounds -- `none` versus `unknown (reason)`
        # inside the checker built to stop exactly that. A cell that names
        # sha256/16 AND shows a digest must fail loudly, never pass as absent.
        good.write_text(lap.format(
            3, "cyanrip-fork",
            f"HANDSHAKE-ROUND-DIGEST: sha256/16 {truth} across 2 laps",
            "three"), encoding="utf-8")
        check(rdg.check_lap(good)[0] == "unparsed",
              "a cell naming sha256/16 with a digest in it was reported as "
              "declaring nothing, which is the silent-skip defect")

        # The narrow case that must NOT become `unparsed`: a legitimate
        # "no value" declaration, whose prose mentions digests further along.
        good.write_text(lap.format(
            3, "cyanrip-fork",
            "HANDSHAKE-ROUND-DIGEST: not computable in the file it covers "
            f"-- a digest over every lap would include {'a' * 16}", "three"),
            encoding="utf-8")
        check(rdg.check_lap(good)[0] == "undeclared",
              "a deliberate no-value declaration was graded unparsed; prose "
              "after the clause must not contribute a value")

        # THE PROPERTY THAT MAKES OLD DECLARATIONS STILL CHECKABLE, and the one
        # the first version of this test could not see: a lap's declaration
        # covers the holdings that existed WHEN IT WAS WRITTEN, so re-deriving
        # it must drop every lap filed since -- not just the lap itself.
        #
        # Invisible until a later lap exists. With lap 3 the newest, "drop laps
        # >= 3" and "drop lap 3" are the same set, so reverting the rule to the
        # wrong one changed nothing and the test still passed. Found by running
        # the revert-proof and watching it NOT fail, which is the only reason
        # this block is here.
        good.write_text(lap.format(
            3, "cyanrip-fork",
            f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {truth} over 2 lap(s)",
            "three"), encoding="utf-8")
        (d / "inbound" / "round-09-lap-04.md").write_text(
            lap.format(4, "platterpus", "", "four"), encoding="utf-8")
        check(rdg.check_lap(good)[0] == "match",
              "lap 3's declaration stopped re-deriving once lap 4 was filed; "
              "the reconstruction is dropping only the lap itself")

        # And the pin is by VALUE, so editing a lap that is excused for a known
        # wrong declaration stops excusing it. Proved here rather than on the
        # real record because a sent lap is immutable -- the rule this session
        # already broke once.
        edited = good.read_text(encoding="utf-8").replace(truth, "d" * 16)
        good.write_text(edited, encoding="utf-8")
        st, decl, _, _ = rdg.check_lap(good)
        check(st == "mismatch" and decl[0] == "d" * 16,
              f"an edited declaration was not seen as changed: {st} {decl}")

        # And the scan's PIN, driven the only way it can be: a pinned lap whose
        # declaration has moved must stop being excused. On the real record the
        # pinned laps are sent and immutable, so this is unreachable there --
        # which is why a revert to pinning by filename passed the first version.
        pins = {"round-09-lap-03.md": "d" * 16}
        check(not scan_declarations((9, 9), pins),
              "a lap pinned by its current wrong value was not excused")
        pins = {"round-09-lap-03.md": "e" * 16}
        problems = scan_declarations((9, 9), pins)
        check(any("changed or vanished" in p for p in problems),
              f"an edited pinned lap was still excused: {problems}")

        # TWO FILES, ONE BASENAME -- and the pin must excuse only one of them.
        #
        # Round 14 has two files called `round-14-lap-13.md`: ours in
        # docs/handshake/ and theirs in inbound/. Both sides numbered from
        # their own directory listing, which is the same collision round 14
        # already hit twice at lap 2. Pins are keyed on the BASENAME, so an
        # entry added for their file matches ours as well -- and if the key were
        # the whole story, allowlisting theirs would silently allowlist a wrong
        # declaration of ours.
        #
        # It does not, because an entry applies only when the DECLARED VALUE
        # also matches. That guard was added so an edit to a pinned lap would
        # stop excusing it; it now carries a second load nobody designed it for,
        # so it gets its own assertion rather than being left to be rediscovered
        # the next time two laps share a number.
        good.write_text(lap.format(
            3, "cyanrip-fork",
            f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {truth} over 2 lap(s)",
            "three"), encoding="utf-8")
        theirs = d / "inbound" / "round-09-lap-03.md"
        theirs.write_text(lap.format(
            3, "platterpus",
            f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {'a' * 16} over 2 lap(s)",
            "three-theirs"), encoding="utf-8")
        # Scope (9, 1), NOT (9, 9): scan_declarations skips laps below its
        # scope, so at (9, 9) nothing here is judged at all and every
        # assertion below would pass on an empty list. The first draft of this
        # block used (9, 9) and failed for exactly that reason -- which is the
        # good outcome, since the alternative was a test that passed vacuously.
        pins = {"round-09-lap-03.md": "a" * 16}
        check(not scan_declarations((9, 1), pins),
              "the same-basename pair was not both judged and excused "
              "correctly with a matching pin")

        # Now break OURS. The pin still names the basename and still holds
        # THEIR value, so if the basename alone excused a file, this would pass.
        good.write_text(lap.format(
            3, "cyanrip-fork",
            f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {'b' * 16} over 2 lap(s)",
            "three"), encoding="utf-8")
        problems = scan_declarations((9, 1), pins)
        check(any("b" * 16 in p for p in problems),
              "a pin for the PEER's file of the same basename excused OUR "
              f"wrong declaration: {problems}")
        theirs.unlink()
    finally:
        rdg.HS = real


def test_a_superseded_peer_verdict_does_not_close_a_round():
    """Covers: C21 (round 9 lap 8)

    **Measured on this repository, not imagined.** Round 9 lap 7 declared
    `PEER-VERDICT: GO`, transcribed from their lap 4, while we held their lap 6
    declaring `HOLD` -- and said so in its own header. The gate read only our
    outbox, saw GO + GO, and printed *"Release allowed: every round is closed"*
    for a round Platterpus had been holding open for two laps.

    Their gate closed a round off a file whose text said HOLD. Ours closed one
    off a peer verdict that was real, correctly transcribed, and superseded.
    **Transcription was never the weak point. Recency was.**

    The check is bounded by what we hold: a peer lap we never received cannot
    make us stale. `HANDSHAKE-INBOUND-HELD` is what catches that, from their
    side, and this does not replace it.
    """
    # Numbered as the real case was: our lap 7, after their laps 4 and 6. It
    # was our lap 1 until round 31, which made every peer lap follow our
    # close, so the HOLD below "reopened" a closed round -- the v2 reading
    # C13a forbids. Numbered truthfully, the round never closed at lap 7,
    # because their HOLD came first, and no step below reopens anything.
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "inbound").mkdir()
    (d / "round-09-lap-07.md").write_text(
        GO.replace("HANDSHAKE-LAP: 1\n", "HANDSHAKE-LAP: 7\n"), encoding="utf-8")
    peer = ("HANDSHAKE-PROTOCOL: 4\nHANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: {}\n"
            "HANDSHAKE-FROM: platterpus\nHANDSHAKE-VERDICT: {}\n")

    # No inbound lap at all: judged exactly as before. Rounds 5-7 are this.
    check(rg.check(rg.load_rounds(d))[0],
          "a round with no peer file held was refused")

    (d / "inbound" / "round-09-lap-04.md").write_text(
        peer.format(4, "GO"), encoding="utf-8")
    check(rg.check(rg.load_rounds(d))[0],
          "a peer GO we hold did not permit the close")

    (d / "inbound" / "round-09-lap-06.md").write_text(
        peer.format(6, "HOLD"), encoding="utf-8")
    ok, probs = rg.check(rg.load_rounds(d))
    check(not ok, "a superseded peer GO still closed the round")
    check(any("round-09-lap-06.md" in p and "HOLD" in p for p in probs),
          f"refused without naming the newer peer lap: {probs}")

    # And a later peer GO closes it: a check that only ever refuses is a
    # check nobody can satisfy.
    (d / "inbound" / "round-09-lap-10.md").write_text(
        peer.format(10, "GO"), encoding="utf-8")
    check(rg.check(rg.load_rounds(d))[0],
          "a newer peer GO did not close the round")

    # Lap ORDER, not filename order. CLAUDE.md states the rule outright -- "lap
    # order comes from the declared number, not the filename" -- and our padded
    # convention hides every violation of it, because for laps 1-99 the two
    # orders agree. The first version of this case used padded names and a
    # revert to picking the LAST file in sorted order passed it.
    #
    # So the newest lap gets a name that sorts EARLY, which is not contrived:
    # inbound files arrive under whatever name the operator saved them as, and
    # this repo's own round-5.md and round-6.md are unpadded.
    # The newest lap sorts FIRST and says GO; an older one sorts LAST and says
    # HOLD. Reading by filename yields the HOLD and refuses; reading by lap
    # number yields the GO and closes. Nothing between the two answers.
    (d / "inbound" / "round-09-a-newest-lap.md").write_text(
        peer.format(11, "GO"), encoding="utf-8")
    (d / "inbound" / "round-09-zz-older-lap.md").write_text(
        peer.format(5, "HOLD"), encoding="utf-8")
    check(rg.check(rg.load_rounds(d))[0],
          "an OLDER peer lap overrode a newer one, so the order is by filename")

    # A peer file declaring a field twice is ambiguous, and ambiguity is never
    # resolved by taking the first -- the rule already applied to our own laps.
    (d / "inbound" / "round-09-lap-12.md").write_text(
        peer.format(12, "HOLD") + "HANDSHAKE-VERDICT: GO\n", encoding="utf-8")
    check(rg.check(rg.load_rounds(d))[0],
          "an ambiguous peer file was read as a verdict rather than skipped")


def test_a_round_we_did_not_open_can_still_close():
    """Covers: C21 (round 9 lap 10 §C2)

    Platterpus's gate required a file in the directory only a round's OPENER
    writes, so a round we opened could never close on their side -- it would
    have refused every release forever, on a round both sides had agreed. They
    found it by aiming our lap 9 §C at themselves instead of pointing at a test
    that already passed.

    We have no outbound/verified split to couple to: our laps live in one
    directory whoever opened. That is a reason to believe we do not have it, not
    evidence -- so this constructs the round and runs the gate, which is the
    standard their lap set for us. **A passing test named after a hazard is not
    the same as the hazard failing to reproduce.**

    The floor is asserted too: holding only THEIR file, with no lap of ours in
    the round, must stay open. A fix for "refuses everything" that arrives at
    "refuses nothing" is the trade their §C2 explicitly did not make.
    """
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "inbound").mkdir()
    peer = ("HANDSHAKE-PROTOCOL: 4\nHANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 1\n"
            "HANDSHAKE-FROM: platterpus\nHANDSHAKE-VERDICT: GO\n")
    (d / "inbound" / "round-09-lap-01.md").write_text(peer, encoding="utf-8")

    # Their lap alone: we have contributed nothing, so there is no agreement.
    #
    # **This is the mirror defect, and it was ours.** load_rounds() enumerated
    # only our own files, so a round they opened and we had not answered was
    # not merely open -- it was INVISIBLE. Measured on a record holding a closed
    # round of ours plus an unanswered peer-opened round: one round listed,
    # "Release allowed". Theirs refused a release that should have been allowed;
    # ours allowed one during a round we had not even replied to. Fail-open is
    # the worse direction and we had it.
    #
    # A closed round of ours is present so the record is NOT empty -- main()
    # refuses an empty record for an unrelated reason, and without this the case
    # would pass through that guard and prove nothing.
    (d / "round-08-lap-17.md").write_text(
        (HERE.parent / "docs" / "handshake" / "round-08-lap-17.md")
        .read_text(encoding="utf-8"), encoding="utf-8")
    rounds = rg.load_rounds(d)
    check(9 in [r.number for r in rounds],
          "a peer-opened round we have not answered is invisible to the gate")
    ok, probs = rg.check(rounds)
    check(not ok, f"a round with no lap of ours permitted a release: {probs}")
    check(any("have not answered" in p for p in probs),
          f"refused, but not for the right reason: {probs}")

    # And `closed` itself, not only check()'s verdict. check() short-circuits on
    # peer_only and never consults it, so reverting the guard in `closed` left
    # this whole test green -- while main() prints its per-round state from
    # r.closed and gen-release-manifest.py derives round_closed from this same
    # loader. Both would have read "closed" for a round the gate was refusing.
    peer_round = [r for r in rounds if r.number == 9][0]
    check(not peer_round.closed,
          "Lap.closed reported a peer-opened unanswered round as closed; "
          "main()'s summary and the release manifest both read this directly")
    check("have not answered" in peer_round.why,
          f"the printed reason does not name the cause: {peer_round.why!r}")

    # Our verification, lap 2 -- we did not open this round and never will have
    # a lap 1 in it. It must still close. A fix for "cannot see it" that lands
    # on "can never close it" is their §C2 defect imported.
    ours = GO.replace("HANDSHAKE-LAP: 1", "HANDSHAKE-LAP: 2")
    check("HANDSHAKE-LAP: 2" in ours, "the lap number substitution did not land")
    (d / "round-09-lap-02.md").write_text(ours, encoding="utf-8")
    ok, probs = rg.check(rg.load_rounds(d))
    check(ok, f"a round we did not open could not close: {probs}")

    # LAST, because it leaves the record open and every assertion after it would
    # inherit that. A GRANDFATHERED number is where `closed`'s peer_only guard is
    # the only thing that works: rounds 5 and 6 close on "verdict is None and the
    # number is old", and a peer-only round has verdict None for an entirely
    # different reason, so it satisfies that test by coincidence. Below
    # `grandfathered` the guard is dead code every later check already covers;
    # above it, this is the case it catches.
    (d / "inbound" / "round-05-lap-01.md").write_text(
        peer.replace("HANDSHAKE-ROUND: 9", "HANDSHAKE-ROUND: 5"),
        encoding="utf-8")
    five = [r for r in rg.load_rounds(d) if r.number == 5]
    check(len(five) == 1, "the peer-only round 5 was not enumerated")
    if five:
        check(not five[0].closed,
              "a peer-opened round we never answered was GRANDFATHERED closed "
              "because its verdict is None and its number is 5")
    ok, probs = rg.check(rg.load_rounds(d))
    check(not ok, f"a grandfathered peer-only round permitted a release: {probs}")


def test_a_standing_status_is_never_counted_as_a_lap():
    """Covers: PROTOCOL v4 §5a, and a file we now really hold.

    Both projects send a STANDING STATUS between rounds -- Platterpus invented
    the convention, we adopted it. It is deliberately not a lap: it declares no
    HANDSHAKE-ROUND or HANDSHAKE-LAP, so no conforming enumerator can count it.
    Both of theirs are filed under docs/handshake/inbound/ as evidence, because
    a document we quote has to be one we hold.

    That filing is what makes this worth executing rather than asserting. Their
    statuses now sit in the same directory as their laps, and the ONLY thing
    keeping them out of the round record is the glob. Two ways that could go
    wrong, and both are checked:

      * a status filed beside the laps must not be enumerated -- if the glob
        ever widened to `*.md`, every status would become a lap of some round;
      * a status that happened to CONTAIN the header text must still not be
        enumerated, because the filename is what the glob reads. This is the
        stronger case and the one a future rename would hit.

    The floor matters as much as the property: the real laps in the same
    directory must still be found, or a check that refuses everything would
    pass this while breaking the gate.

    AND THE REAL RECORD CANNOT STAND IN FOR THIS. Widening the glob to `*.md`
    and running the gate over docs/handshake/ still prints "Release allowed",
    because the two statuses we actually hold declare no wire headers -- so the
    live record is insensitive to the defect. The second fixture below is the
    one that discriminates, and it exists because "it does not break today" is
    not the same claim as "it cannot break".
    """
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "inbound").mkdir()

    # A COMPLETE lap, not a minimal one. The first draft carried only the
    # closure fields and the round would not close -- for an unrelated reason,
    # the v2 and v4 required-header sets -- which would have made the floor
    # below assert something this test is not about. A fixture that fails for
    # the wrong reason teaches nothing.
    ours = ("HANDSHAKE-PROTOCOL: 4\nHANDSHAKE-ROUND: 12\nHANDSHAKE-LAP: 3\n"
            "HANDSHAKE-FROM: cyanrip-fork\nHANDSHAKE-VERDICT: GO\n"
            "HANDSHAKE-PEER-VERDICT: GO\nHANDSHAKE-OUR-VERSION: x\n"
            "HANDSHAKE-OUR-PIN: aaaaaaa\nHANDSHAKE-PEER-VERSION: y\n"
            "HANDSHAKE-PEER-PIN: bbbbbbb\nHANDSHAKE-TESTED: suite\n"
            "HANDSHAKE-APP-VERSION: platterpus 0.6.23\n"
            "HANDSHAKE-RIPPER-VERSION: cyanrip x (platterpus-fork-gaaaaaaa)\n"
            "HANDSHAKE-PIN: aaaaaaa\n"
            "HANDSHAKE-FROM-REPO: https://example.invalid/a\n"
            "HANDSHAKE-FROM-COMMIT: aaaaaaa\n"
            "HANDSHAKE-TO-REPO: https://github.com/rmccann-hub/Platterpus\n"
            "HANDSHAKE-TO-VERSION: platterpus 0.6.23\n"
            "HANDSHAKE-INBOUND-HELD: none\n")
    (d / "round-12-lap-03.md").write_text(ours, encoding="utf-8")
    (d / "inbound" / "round-12-lap-02.md").write_text(
        "HANDSHAKE-PROTOCOL: 4\nHANDSHAKE-ROUND: 12\nHANDSHAKE-LAP: 2\n"
        "HANDSHAKE-FROM: platterpus\nHANDSHAKE-VERDICT: GO\n", encoding="utf-8")

    baseline = [r.number for r in rg.load_rounds(d)]
    check(baseline == [12], f"fixture is not one round: {baseline}")

    # A real standing status: no wire headers at all.
    (d / "inbound" / "status-2026-08-21-v0.6.23.md").write_text(
        "# Platterpus -> cyanrip fork · standing status\n\n"
        "NOT A LAP AND NOT A ROUND.\n", encoding="utf-8")

    # And the hostile one: header TEXT present, filename still not a lap.
    (d / "inbound" / "status-2026-09-01-v0.7.0.md").write_text(
        "HANDSHAKE-ROUND: 99\nHANDSHAKE-LAP: 1\nHANDSHAKE-FROM: platterpus\n"
        "HANDSHAKE-VERDICT: GO\n", encoding="utf-8")

    after = [r.number for r in rg.load_rounds(d)]
    check(after == baseline,
          f"a standing status filed beside the laps was counted as one: "
          f"{baseline} became {after}")
    check(99 not in after,
          "a non-lap filename carrying wire headers was enumerated as round 99")

    # The floor, and it is not optional: a glob that matched NOTHING would
    # satisfy every assertion above. So the round the real laps describe must
    # still be found, still be at lap 3, and still close -- the status files
    # must be invisible, not the directory.
    r12 = [r for r in rg.load_rounds(d) if r.number == 12]
    check(len(r12) == 1, f"round 12 went missing: {r12}")
    check(r12[0].lap == 3,
          f"round 12 is at lap {r12[0].lap!r}, not 3 -- a status file was read "
          f"as the newest lap")
    check(r12[0].closed,
          "round 12 stopped closing once status files were filed beside it")


def test_exclude_refuses_when_it_matches_nothing():
    """Covers: C21 (round 9 lap 6 §F3)

    Platterpus found this in their implementation and we had it identically:
    `--exclude` matched on basename and silently dropped nothing otherwise, so
    a wrong name printed a confident digest over the full set. **A manufactured
    mismatch, indistinguishable from a real one, inside the tool implementing
    the one rule neither side may override.**

    The fix shipped in round 9 lap 7 with no test. Reverting it to a no-op left
    the whole suite green -- found here by trying it, three laps later.
    """
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "inbound").mkdir()
    real = rdg.HS
    try:
        rdg.HS = d
        (d / "round-09-lap-01.md").write_text(
            "HANDSHAKE-ROUND: 9\nHANDSHAKE-LAP: 1\n"
            "HANDSHAKE-FROM: cyanrip-fork\nbody\n", encoding="utf-8")
        full, n, _ = rdg.digest(9)
        check(n == 1, f"synthetic record did not enumerate 1 lap: {n}")

        for bad in ("docs/handshake/round-09-lap-01.md",  # a path, not a name
                    "round-09-lap-99.md",                 # no such lap
                    "round-9-lap-1.md"):                  # unpadded
            try:
                rdg.digest(9, [bad])
                check(False, f"--exclude {bad} printed a digest instead of "
                             "refusing; it silently dropped nothing")
            except SystemExit as e:
                check(bad in str(e),
                      f"refused without naming the unmatched value: {e}")

        # And it still works when the name IS right, so the refusal is not
        # simply "always refuse".
        got, n, _ = rdg.digest(9, ["round-09-lap-01.md"])
        check(n == 0 and got != full,
              f"a matching --exclude did not drop the lap: {n}")
    finally:
        rdg.HS = real


def test_from_commit_must_be_reachable_not_merely_resolvable():
    """Round 15 lap 3 named an orphan and every check we had passed it.

    The lap declared `HANDSHAKE-FROM-COMMIT: c784153`, which `git log -1`
    resolves happily and which is reachable from NO BRANCH: a `git commit
    --amend` had moved the commit that adds the lap and left the field naming
    the pre-amend SHA. `git gc` destroys such an object and a fresh clone never
    has it, so the lap named a build its reader could not fetch.

    RESOLVING IS NOT REACHABLE. A clone holds every object its reflog still
    names, so the weaker test succeeds on exactly the commit this exists to
    catch -- which is why the check must be `merge-base --is-ancestor` and why
    THIS TEST HAS TO BUILD AN ORPHAN rather than assert on a well-formed lap.
    A test that only checks a good lap still prints `OK` when the ancestor call
    is deleted, because a reachable commit resolves too: the pattern matches
    both branches and asserts nothing about either. Measured -- an earlier
    behavioural check in docs/SETTLED.md was reverted and did not fire.

    The topology is built in a throwaway repo, so it is deterministic and does
    not depend on this repository's branch layout or on anything a fetch might
    prune.
    """
    import shutil
    import subprocess

    sc_path = HERE.parent / "tools" / "seam-check.py"
    spec = importlib.util.spec_from_file_location("seam_check_t", sc_path)
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)

    def git(repo, *args):
        return subprocess.run(["git", "-C", str(repo), *args],
                              capture_output=True, text=True, check=True, encoding="utf-8")

    repo = pathlib.Path(tempfile.mkdtemp())
    try:
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.email", "t@example.invalid")
        git(repo, "config", "user.name", "t")
        (repo / "a").write_text("1\n", encoding="utf-8")
        git(repo, "add", "a")
        git(repo, "commit", "-qm", "base")
        base = git(repo, "rev-parse", "HEAD").stdout.strip()[:7]

        # The orphan: commit, then amend. The pre-amend SHA still resolves out
        # of the reflog and is on no branch -- exactly the lap-3 topology.
        (repo / "b").write_text("2\n", encoding="utf-8")
        git(repo, "add", "b")
        git(repo, "commit", "-qm", "will be amended")
        orphan = git(repo, "rev-parse", "HEAD").stdout.strip()[:7]
        git(repo, "commit", "-q", "--amend", "-m", "amended")
        head = git(repo, "rev-parse", "HEAD").stdout.strip()[:7]

        check(orphan != head, "the amend did not move the commit")
        resolves = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet",
             orphan + "^{commit}"], capture_output=True)
        check(resolves.returncode == 0,
              "the orphan must still RESOLVE, or the fixture proves nothing "
              "about the difference between resolving and being reachable")
        anc = subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor",
             orphan, "HEAD"], capture_output=True)
        check(anc.returncode != 0, "the orphan must not be an ancestor")

        # A lap carrying every required v4 field, so check_lap reaches the
        # from-commit block instead of returning early on identity.
        real = (HERE.parent / "docs" / "handshake"
                / "round-15-lap-03.md").read_text(encoding="utf-8")
        header = real.split("\n\n", 1)[0]

        def graded(from_commit, frm="cyanrip-fork"):
            body = re.sub(r"^HANDSHAKE-FROM-COMMIT:.*$",
                          f"HANDSHAKE-FROM-COMMIT: {from_commit}",
                          header, flags=re.M)
            body = re.sub(r"^HANDSHAKE-FROM:.*$", f"HANDSHAKE-FROM: {frm}",
                          body, flags=re.M)
            check(f"HANDSHAKE-FROM-COMMIT: {from_commit}" in body,
                  "the substitution did not land; the case below would grade "
                  "the wrong SHA and pass for the wrong reason")
            d = pathlib.Path(tempfile.mkdtemp())
            p = d / "round-15-lap-03.md"
            p.write_text(body + "\n\nbody\n", encoding="utf-8")
            sc.FINDINGS.clear()
            saved = sc.ROOT
            sc.ROOT = repo
            try:
                sc.check_lap(p)
            finally:
                sc.ROOT = saved
                shutil.rmtree(d, ignore_errors=True)
            return [(lv, m) for lv, cat, m, _f, _a in sc.FINDINGS
                    if cat == "wire/from-commit"]

        # 1. THE DEFECT: ours, resolves, not an ancestor.
        got = graded(orphan)
        check(got and got[0][0] == "FAIL",
              f"an orphaned from-commit must FAIL, got {got}")
        check(got and "NOT AN ANCESTOR" in got[0][1],
              f"the finding must name reachability, not resolution: {got}")

        # 2. Ours, reachable. The check must not simply always refuse.
        got = graded(head)
        check(got and got[0][0] == "OK",
              f"a reachable from-commit must pass, got {got}")
        got = graded(base)
        check(got and got[0][0] == "OK",
              f"an older ancestor must pass, got {got}")

        # 3. Ours, absent from this clone entirely.
        got = graded("0123456789abcdef0123456789abcdef01234567")
        check(got and got[0][0] == "FAIL",
              f"a from-commit this clone lacks must FAIL, got {got}")

        # 4. Inbound: the sender's tree, so it must NOT resolve here. Reachable
        #    and orphaned alike are OUR commits and both are wrong on an
        #    inbound lap -- a SHA that resolves in both repositories is a
        #    collision worth saying out loud.
        for sha in (head, orphan):
            got = graded(sha, frm="platterpus")
            check(got and got[0][0] == "FAIL",
                  f"an inbound lap naming our commit {sha} must FAIL: {got}")
        got = graded("0123456789abcdef0123456789abcdef01234567", frm="platterpus")
        check(got and got[0][0] == "OK",
              f"an inbound from-commit we cannot resolve is expected: {got}")

        # 5. Prose rather than a SHA says UNPROBED OUT LOUD. 28 of the 43 laps
        #    carrying this field carry prose, so a silent skip examined a third
        #    of the record while reading exactly like a full pass.
        got = graded("see §E -- a lap cannot carry the hash of a tree "
                     "containing it")
        check(got and got[0][0] == "UNPROBED",
              f"a non-SHA from-commit must say UNPROBED out loud, got {got}")
    finally:
        shutil.rmtree(repo, ignore_errors=True)


def test_a_field_declared_twice_is_ambiguous_even_when_one_value_is_prose():
    """Covers: C34 (§2 rule 3) -- found in round 19 by Platterpus's lap 2 SSB1.

    They asked whether our enumerator selects laps by filename. It does not --
    `is_a_lap()` applies S5a's content test. But the content test was being
    defeated anyway, and only the `envelope-` filename was keeping their
    transport envelope out of our digest, which is the exclusion S5a forbids.

    THE COUNTER WAS COUNTING WELL-FORMED VALUES, NOT DECLARATIONS. ROUND_RE and
    friends require `(\\d+)$`, so a second declaration reading
    `HANDSHAKE-ROUND: not-a-lap (transport envelope)` matched nothing and
    `len(m) != 1` never fired. The envelope declares all three identity fields
    TWICE and read as declaring them once.

    The disclaimer Platterpus wrote to say "this is not a lap" was INVISIBLE to
    the check it was written for -- strictness about the value made the second
    declaration unseeable, which is the "a pattern that nearly matches" defect
    pointed at a counter instead of a claim.
    """
    # This module reports through check(), and this function called fail(),
    # which it never defined: each failure branch here raised NameError and
    # lost its message. Found 2026-10-14, when HR-2's revert-proof of the
    # envelope check below took that branch for the first time.
    def fail(msg):
        check(False, msg)

    def wire(round_, lap, frm):
        return (f"HANDSHAKE-ROUND: {round_}\n"
                f"HANDSHAKE-LAP: {lap}\n"
                f"HANDSHAKE-FROM: {frm}\n")

    good = wire(18, 2, "platterpus")
    if rdg.is_a_lap(good) != ("18", "2", "platterpus"):
        fail("a well-formed lap must still be a lap")

    # The real envelope shape: one prose declaration, one well-formed.
    env = wire("not-a-lap (transport envelope)",
               "not-a-lap (transport envelope)",
               "not-a-lap (transport envelope)") + good
    if rdg.is_a_lap(env) is not None:
        fail("a file declaring each identity field twice is a file CONTAINING "
             "laps, not a lap -- one prose value and one well-formed value is "
             "still two declarations")

    # Each field independently, so the test does not pass because of whichever
    # one happens to be checked first.
    for i, extra in enumerate(("HANDSHAKE-ROUND: not-a-lap\n",
                               "HANDSHAKE-LAP: not-a-lap\n",
                               "HANDSHAKE-FROM: not a lap\n")):
        if rdg.is_a_lap(extra + good) is not None:
            fail(f"field {i} declared twice (one value unparseable) still read "
                 f"as a lap")

    # And the exclusion must not depend on the name: the committed envelope is
    # refused on CONTENT, whatever it is called.
    # A MISSING ENVELOPE FAILS. This was `if envelope.exists():`, so with the
    # file gone the check passed having checked nothing -- measured on
    # 2026-10-14 in a clone with HR-2's move simulated, where the whole test
    # stayed green. HR-2 point 2: a test that passes on nothing when its input
    # is missing is a defect. The envelope is not run evidence and stays.
    envelope = (HERE.parent / "docs" / "handshake" / "inbound" /
                "envelope-round-18-lap-02.md")
    if not envelope.exists():
        fail(f"{envelope.relative_to(HERE.parent)} is missing, so nothing "
             f"shows the envelope is refused on its content")
    elif rdg.is_a_lap(envelope.read_text(encoding="utf-8")) is not None:
        fail("the committed transport envelope is still read as a lap; "
             "renaming it is not what excludes it and must not be")


def test_the_gate_reads_a_twice_declared_lap_as_ambiguous_not_as_the_parseable_one():
    """Covers: C6, C34 (§2 rule 3), the GATE half of round 19's envelope finding.

    round-digest.py and release-gate.py had the same defect and the digest test
    does not cover this one -- reverting this guard alone left the suite green,
    which is the "a test that passes with the fix removed is decoration" rule
    catching a fix of ours within the hour of writing it.

    A container committed under a lap's filename declares HANDSHAKE-LAP twice.
    LAP_RE requires `(\\d+)$` and matches only the well-formed one, so the gate
    read a doubly-declared file as an unambiguous lap. S2 rule 3 says ambiguity
    is never resolved by taking the first or the last, and a value the pattern
    cannot parse is still a declaration.

    The floor is asserted too: the same record with ONE declaration must close,
    or a gate that refuses everything would pass this while breaking releases.
    """
    base = ("HANDSHAKE-PROTOCOL: 4\nHANDSHAKE-ROUND: 12\n"
            "HANDSHAKE-FROM: cyanrip-fork\nHANDSHAKE-VERDICT: GO\n"
            "HANDSHAKE-PEER-VERDICT: GO\nHANDSHAKE-OUR-VERSION: x\n"
            "HANDSHAKE-OUR-PIN: aaaaaaa\nHANDSHAKE-PEER-VERSION: y\n"
            "HANDSHAKE-PEER-PIN: bbbbbbb\nHANDSHAKE-TESTED: suite\n"
            "HANDSHAKE-APP-VERSION: platterpus 0.6.23\n"
            "HANDSHAKE-RIPPER-VERSION: cyanrip x (platterpus-fork-gaaaaaaa)\n"
            "HANDSHAKE-PIN: aaaaaaa\n"
            "HANDSHAKE-FROM-REPO: https://example.invalid/a\n"
            "HANDSHAKE-FROM-COMMIT: aaaaaaa\n"
            "HANDSHAKE-TO-REPO: https://github.com/rmccann-hub/Platterpus\n"
            "HANDSHAKE-TO-VERSION: platterpus 0.6.23\n"
            "HANDSHAKE-INBOUND-HELD: none\n")

    def gate_says_closed(lap_block):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "inbound").mkdir()
        (d / "round-12-lap-01.md").write_text(lap_block + base, encoding="utf-8")
        rounds = rg.load_rounds(d)
        return bool(rounds) and all(r.closed for r in rounds)

    check(gate_says_closed("HANDSHAKE-LAP: 1\n"),
          "floor: a single well-formed lap declaration must still close")

    check(not gate_says_closed("HANDSHAKE-LAP: not-a-lap (transport envelope)\n"
                               "HANDSHAKE-LAP: 1\n"),
          "the gate closed a round on a file declaring HANDSHAKE-LAP twice -- "
          "one prose value and one well-formed value is two declarations, and "
          "S2 rule 3 forbids resolving that by taking the parseable one")



# ---------------------------------------------------------------------------
# v4 §6a-bis R2 -- HANDSHAKE-CLOSE-BY. Unimplemented from round 14 to round 20,
# which their round-19 §E measured: dead on both sides for five rounds, so the
# `EXPIRED` state in §4a's transition table was unreachable.
#
# R2's hard constraint is that the gate PRINTS and NEVER ENFORCES, "because
# enforcement lets a clock skew block a release". test_close_by_never_enforces
# is the one that matters: every other test here could pass while the feature
# had quietly become a blocker.


def _close_by_lines(files, number, is_terminal=True, now=None):
    """close_by_lines() over a throwaway record, laps in declaration order."""
    d = pathlib.Path(tempfile.mkdtemp())
    for name, body in files.items():
        (d / name).write_text(body, encoding="utf-8")
    laps = [l for l in rg.load_rounds(d, every_lap=True) if l.number == number]
    laps.sort(key=lambda l: (l.lap is None, l.lap))
    if now is None:
        now = rg.datetime.datetime(2026, 9, 15, tzinfo=rg.datetime.timezone.utc)
    return rg.close_by_lines(laps, is_terminal, now)


def _round20(lap, close_by=None, verdict="GO"):
    body = ("HANDSHAKE-PROTOCOL: 4\nHANDSHAKE-ROUND: 20\n"
            f"HANDSHAKE-LAP: {lap}\n" + WIRE.replace("0.6.4", "0.6.48")
            + f"HANDSHAKE-VERDICT: {verdict}\n"
              "HANDSHAKE-PEER-VERDICT: GO\n"
              "HANDSHAKE-PEER-VERSION: platterpus/0.6.48\n"
              "HANDSHAKE-PEER-PIN: abc1234\n"
              "HANDSHAKE-OUR-VERSION: 0.9.4-rc2+platterpus.12\n"
              "HANDSHAKE-OUR-PIN: fe4d2c4\n"
              "HANDSHAKE-TESTED: suite\n"
              # Required from round 19: a lap that is not released for reading
              # is a draft and cannot close. Carried by the fixture so these
              # tests exercise CLOSE-BY rather than tripping over that rule.
              "HANDSHAKE-READY-TO-READ: yes -- fixture\n")
    if close_by is not None:
        body += f"HANDSHAKE-CLOSE-BY: {close_by}\n"
    return body + "\n# round 20\n"


def test_close_by_refuses_a_bare_date_rather_than_assuming_midnight():
    when, why = rg.parse_close_by("2026-08-14")
    # ASSERTED ON THE WORDING, and that is the whole test. Both guards refuse a
    # bare date -- fromisoformat accepts it and returns a NAIVE datetime, which
    # the tzinfo check then rejects -- so `"timezone" in why` matched both
    # messages and passed with the bare-date guard reverted. A pattern that
    # matches both branches asserts nothing about either; the revert-proof said
    # so, which is the only reason this is worded this way.
    check(when is None and why is not None and "bare date" in why,
          "a bare date was refused by the wrong guard, so the gate would tell "
          "a reader 'no timezone offset' about round 8 lap 7's `2026-08-14`. "
          "R2 forbids the form by name because it 'gave two defensible answers "
          "to has it passed? on the same afternoon'")
    when, why = rg.parse_close_by("2026-08-14T23:59:59")
    check(when is None and why is not None and "bare date" not in why,
          "a naive TIMESTAMP was reported as a bare DATE, or accepted")
    when, why = rg.parse_close_by("2026-09-28T23:59:59Z")
    check(when is not None and why is None,
          "the form R2 gives as its own example failed to parse")
    when, why = rg.parse_close_by("expired")
    check(when is None and why is not None,
          "prose in the value parsed as an instant; round 8 laps 13 and 15 "
          "declare `expired 2026-08-14 -- see S1, not extended`")


def test_close_by_absent_is_reported_not_passed_over():
    lines = _close_by_lines({"round-20-lap-01.md": _round20(1)}, 20)
    check(any("none declared" in l for l in lines),
          "a round with no HANDSHAKE-CLOSE-BY printed nothing -- an absence "
          "nobody can read is exactly the five silent rounds their S-E found")


def test_close_by_is_silent_for_rounds_that_predate_the_field():
    body = ("HANDSHAKE-PROTOCOL: 1\nHANDSHAKE-ROUND: 7\nHANDSHAKE-LAP: 1\n"
            + WIRE + "HANDSHAKE-VERDICT: GO\nHANDSHAKE-PEER-VERDICT: GO\n"
            "HANDSHAKE-PEER-VERSION: p\nHANDSHAKE-PEER-PIN: abc1234\n"
            "HANDSHAKE-OUR-VERSION: c\nHANDSHAKE-OUR-PIN: def5678\n"
            "HANDSHAKE-TESTED: suite\n\n# round 7\n")
    check(_close_by_lines({"round-07-lap-01.md": body}, 7) == [],
          "a pre-round-8 round was asked for a field that did not exist yet; "
          "the exemption is CLOSE_BY_FROM_ROUND and must stay visible")


def test_the_same_instant_repeated_in_every_lap_is_not_an_extension():
    files = {"round-20-lap-01.md": _round20(1, "2026-10-01T23:59:59Z"),
             "round-20-lap-02.md": _round20(2, "2026-10-01T23:59:59Z"),
             "round-20-lap-03.md": _round20(3, "2026-10-01T23:59:59Z")}
    lines = _close_by_lines(files, 20)
    check(not any("EXTENDED" in l for l in lines),
          "carrying the SAME instant forward in every lap was reported as an "
          "extension. Every lap carries the whole wire header, so that is the "
          "header working. The first version of this reported five such "
          "'extensions' in round 9, all the identical instant")
    # Asserts the INSTANT and the line's uniqueness, not the countdown
    # wording. It used to read `instant in l and "remaining" in l`, which
    # coupled this test to a phrase it does not care about -- and `_close_by_lines`
    # defaults to is_terminal=True, so it was pinning countdown wording onto a
    # CLOSED round, which is the defect fixed on 2026-09-22. The failure message
    # always said what it wanted: the governing instant.
    governing = [l for l in lines if "2026-10-01T23:59:59Z" in l]
    check(len(governing) == 1,
          f"the governing instant was not printed exactly once: {lines}")


def test_a_later_lap_moving_the_instant_is_reported_as_an_extension():
    files = {"round-20-lap-01.md": _round20(1, "2026-10-01T23:59:59Z"),
             "round-20-lap-02.md": _round20(2, "2026-11-01T23:59:59Z")}
    lines = _close_by_lines(files, 20)
    check(any("EXTENDED" in l for l in lines),
          "lap 2 moved the deadline a month and the gate said nothing -- R2: "
          "'set in lap 1 and is not extended'")
    check(any("2026-10-01T23:59:59Z" in l for l in lines),
          "the EARLIEST instant must govern; taking the latest would let a "
          "round extend itself, which is the round-7 failure R2 exists to stop")


def test_close_by_not_yet_reached_on_a_closed_round_is_not_a_countdown():
    """A finished round must not print "N day(s) remaining".

    Round 22, 2026-09-22. Platterpus reported the shape from their own
    `--status` and we ran it here rather than acknowledging it -- the round-21
    precedent, where one grep on a reported shape found a live defect. Ours had
    it: `close_by_lines` takes `is_terminal`, uses it in BOTH directions of the
    PASSED branch, and ignored it entirely when the instant was still in the
    future. So every closed round whose deadline had not yet arrived printed a
    countdown, which reads as outstanding work -- round 13, closed for weeks,
    said "2 day(s) remaining" on the day this was found.

    Terminality-aware in one branch and forgetful in the other is worse than
    uniformly uncoupled, because the parameter is already in scope. The margin
    is kept because it measures convergence -- rounds 21 and 22 closed 32 and
    27 days early -- but "to spare" is a fact about a finished round and
    "remaining" is a claim about work outstanding.

    Their fix belongs at their print site, because their equivalent is
    deliberately uncoupled from round state to guarantee CLOSE-BY can never
    reach a verdict. Ours keeps that guarantee anyway: `is_terminal` flows IN,
    nothing flows out, and `closed()` still never reads close-by.
    """
    files = {"round-20-lap-01.md": _round20(1, "2099-01-01T23:59:59Z")}

    open_lines = _close_by_lines(files, 20, is_terminal=False)
    check(any("day(s) remaining" in l for l in open_lines),
          "an OPEN round whose close-by is ahead must still count down")

    done = _close_by_lines(files, 20, is_terminal=True)
    check(not any("remaining" in l for l in done),
          f"a closed round still counts down: {done}")
    check(any("to spare" in l for l in done),
          f"the margin must be kept, not suppressed: {done}")
    check(any("terminal state" in l for l in done),
          f"the line must say why it is not a countdown: {done}")

    # The instant itself is still reported either way -- this is a change to
    # the CLAIM about the deadline, never to whether the deadline is shown.
    for lines in (open_lines, done):
        check(any("2099-01-01T23:59:59Z" in l for l in lines),
              f"the declared instant stopped being printed: {lines}")


def test_close_by_passed_on_an_open_round_reads_as_expired():
    files = {"round-20-lap-01.md": _round20(1, "2026-09-01T23:59:59Z",
                                            verdict="HOLD")}
    lines = _close_by_lines(files, 20, is_terminal=False)
    check(any("EXPIRED per" in l for l in lines),
          "CLOSE-BY passed with the round still open and the gate did not say "
          "EXPIRED -- S4a's OPEN -> EXPIRED transition")
    check(any("never enforces" in l for l in lines),
          "the EXPIRED line must say on its face that it is advisory")
    done = _close_by_lines(files, 20, is_terminal=True)
    # Substring-matched on the PHRASE, not on the word: the terminal message
    # contains "does not make it EXPIRED", so `not any("EXPIRED" in l)` would
    # have failed against correct output -- a check over a whole string
    # satisfied by the string being right, one turn from the defect that
    # `sc_status_is_current()` shipped.
    check(any("reached a terminal state first" in l for l in done),
          "a round that CLOSED before its deadline passed was not told so")
    check(not any("EXPIRED per" in l for l in done),
          "a round that CLOSED before its deadline passed was declared "
          "EXPIRED -- S4a reaches EXPIRED only from a non-terminal state, and "
          "a terminal state is final")


def test_close_by_declared_twice_in_one_lap_is_ambiguous():
    body = _round20(1, "2026-10-01T23:59:59Z")
    body = body.replace("HANDSHAKE-CLOSE-BY: 2026-10-01T23:59:59Z\n",
                        "HANDSHAKE-CLOSE-BY: 2026-10-01T23:59:59Z\n"
                        "HANDSHAKE-CLOSE-BY: whenever we feel like it\n")
    lines = _close_by_lines({"round-20-lap-01.md": body}, 20)
    check(any("AMBIGUOUS" in l for l in lines),
          "two declarations in one file resolved to the parseable one -- the "
          "same guess the twice-declared HANDSHAKE-LAP defect made")


def test_an_unreadable_close_by_still_reports_which_lap_set_it():
    """Round 20 lap 2, and PLATTERPUS FOUND IT BY PUBLISHING THEIR OUTPUT.

    Their reporter printed two rows for round 8 -- the bare date refused as
    unknown, AND `set in lap 7, not lap 1`. Ours printed one. Nobody audited
    anybody's code: the two outputs sat side by side in a lap and the missing
    row was visible. `close_by_lines()` returned early on an unparseable value,
    so a round that broke R2 twice reported it once.

    The two facts are independent -- whether the instant parses says nothing
    about which lap declared it -- and collapsing them is this project's own
    `none` versus `unknown (reason)` rule failing inside the tool built to
    apply it.
    """
    lines = _close_by_lines({"round-20-lap-01.md": _round20(1),
                             "round-20-lap-02.md": _round20(2, "2026-08-14")},
                            20)
    unreadable = [l for l in lines if "unknown (" in l]
    provenance = [l for l in lines if "not lap 1" in l]
    check(len(unreadable) == 1,
          f"expected exactly one 'unknown (...)' row, got {unreadable!r}")
    check(len(provenance) == 1,
          "an unparseable CLOSE-BY suppressed the row saying which lap set it. "
          f"Rows were {lines!r}")
    check(any("lap 2" in l for l in provenance),
          f"the provenance row must name lap 2, got {provenance!r}")


def test_an_extension_does_not_hide_a_late_declaration():
    """Round 20, found by fixing the test above and re-reading the output.

    The same suppression one level over: `if changed: ... elif late: ...` made
    the two mutually exclusive. Round 8 is BOTH -- first declared in lap 7,
    then changed in four later laps -- so under `elif` the round that broke R2
    hardest reported it least.

    Not a fixture built to fit: the real record is the case, and the real
    record is what produced the missing row.
    """
    lines = _close_by_lines(
        {"round-20-lap-01.md": _round20(1),
         "round-20-lap-02.md": _round20(2, "2026-09-20T00:00:00Z"),
         "round-20-lap-03.md": _round20(3, "2026-09-30T00:00:00Z")},
        20)
    extended = [l for l in lines if "EXTENDED" in l]
    provenance = [l for l in lines if "not lap 1" in l]
    check(len(extended) == 1,
          f"expected exactly one EXTENDED row, got {extended!r}")
    check(len(provenance) == 1,
          "an EXTENDED row suppressed the row saying which lap set it; both "
          f"are true of this round. Rows were {lines!r}")


def test_close_by_never_enforces():
    """R2's whole point, and the one property the others cannot cover."""
    without = {"round-20-lap-01.md": _round20(1)}
    passed = {"round-20-lap-01.md": _round20(1, "2026-01-01T00:00:00Z")}
    check(gate(without)[0] is True,
          "fixture floor: the round must close with no CLOSE-BY at all")
    ok, problems = gate(passed)
    check(ok is True and not problems,
          "a CLOSE-BY that passed months ago blocked the release. R2: a gate "
          "'prints whether it has passed and never enforces it, because "
          "enforcement lets a clock skew block a release'")
    check(gate(without)[1] == problems,
          "adding CLOSE-BY changed which problems check() reports; the field "
          "must not reach the function that forms a verdict at all")


# ---------------------------------------------------------------------------
# v5 conformance, C37-C42. PROTOCOL.md §5b/§5c, drafted in round 23 lap 3 from
# the two clauses §0.1 named: cyanrip's close rule and Platterpus's condition
# on it.
#
# THE WHOLE OF v5's SAVING IS C40, and everything else here is what keeps it
# safe. So the control below matters as much as the six rows: the identical
# fixture declaring 4 must NOT close. Without it these tests would pass against
# a gate that closes the round for some entirely different reason, which is the
# ordering-test defect `resolve()` already exists to prevent.

V5_WIRE = ("HANDSHAKE-FROM: cyanrip-fork\n"
           "HANDSHAKE-APP-VERSION: platterpus 0.6.52\n"
           "HANDSHAKE-RIPPER-VERSION: cyanrip 0.9.4-rc2+platterpus.13 (platterpus-fork-gccc3333)\n"
           "HANDSHAKE-PIN: ccc3333\n"
           "HANDSHAKE-FROM-REPO: https://github.com/rmccann-hub/cyanrip\n"
           "HANDSHAKE-FROM-COMMIT: ccc3333\n"
           "HANDSHAKE-TO-REPO: https://github.com/rmccann-hub/Platterpus\n"
           "HANDSHAKE-TO-VERSION: platterpus 0.6.52\n")


def _v5_ours(protocol=5, peer_verdict="OPEN", source="your round 30 lap 2",
             held="round-30-lap-04.md", agreed=None):
    # held= defaults to a lap written AFTER this one, which cannot occur in a
    # real record (their round 24 lap 1 §B3, our D3). It stays the default
    # because it is the only fixture on which v5's literal reading of C37 can
    # close at all; the v6 tests below use the fixture that can occur.
    body = (f"HANDSHAKE-PROTOCOL: {protocol}\nHANDSHAKE-ROUND: 30\n"
            "HANDSHAKE-LAP: 3\n" + V5_WIRE +
            f"HANDSHAKE-INBOUND-HELD: {held}\n" +
            (f"HANDSHAKE-AGREED-CHANGES: {agreed}\n" if agreed else "") +
            "HANDSHAKE-VERDICT: GO\n"
            f"HANDSHAKE-PEER-VERDICT: {peer_verdict}\n" +
            (f"HANDSHAKE-PEER-VERDICT-SOURCE: {source}\n" if source else "") +
            "HANDSHAKE-PEER-VERSION: platterpus 0.6.52\n"
            "HANDSHAKE-PEER-PIN: aaa1111\n"
            "HANDSHAKE-OUR-VERSION: 0.9.4-rc2+platterpus.13\n"
            "HANDSHAKE-OUR-PIN: ccc3333\n"
            "HANDSHAKE-TESTED: the 2026-09-22 acceptance session\n"
            "HANDSHAKE-READY-TO-READ: yes\n\n# round 30 lap 3\n")
    return body


def _v5_theirs(verdict="GO", ready="yes"):
    return ("HANDSHAKE-PROTOCOL: 5\nHANDSHAKE-ROUND: 30\nHANDSHAKE-LAP: 4\n"
            "HANDSHAKE-FROM: platterpus\n"
            f"HANDSHAKE-VERDICT: {verdict}\n"
            f"HANDSHAKE-READY-TO-READ: {ready}\n\n# their lap 4\n")


def _v5_resolve(ours, theirs):
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "round-30-lap-03.md").write_text(ours, encoding="utf-8")
    (d / "inbound").mkdir()
    (d / "inbound" / "round-30-lap-04.md").write_text(theirs, encoding="utf-8")
    return rg.load_rounds(d)[0]


def test_v5_close_rule_and_the_v4_control():
    """Covers: C40

    The one thing v5 adds: our lap 3 honestly transcribed OPEN from their lap 2,
    their lap 4 then declared GO, and the round closes on THEIR file rather than
    waiting for a lap 5 of ours that exists only to carry the transcription.
    That fifth lap is what round 22 spent and what round 17 cost them.
    """
    lp = _v5_resolve(_v5_ours(), _v5_theirs())
    check(lp.closed,
          f"v5 §5b did not close on the newer peer lap: {lp.why}")
    # THE CONTROL. Same bytes but for the declared version. If this closes too,
    # something other than v5 is doing the work and every row above is vacuous.
    v4 = _v5_resolve(_v5_ours(protocol=4), _v5_theirs())
    check(not v4.closed,
          "the same fixture declaring 4 also closed -- v5 is not what closes it")


def test_a_peer_lap_above_our_protocol_refuses_the_round():
    """Covers: C15, C43

    Found by Platterpus, round 24 lap 1 §B1, against
    `cyanrip@ace22cf:tools/release-gate.py:468,768`: our inbound loader read a
    peer lap's round, lap, verdict and release state and NEVER its protocol, so
    C15 held for our own file and not for theirs. The fixture that shows it is
    the C40 one with their lap declaring 6: under §5b step 3 a v6 `GO` closed
    the round here, graded by rules this gate does not implement. Before
    either side declares 6 (round 25 §0.3), that must be a refusal.

    Any file of the round, not only the newest -- their rule, from
    `platterpus@86f0547:scripts/handshake.py:1920`: a newer lap may lean on a
    clause of the older one's version. It is C43 since v6 landed.

    "Above ours" is computed, not written as 6. The fixture said 6 while the
    gate implemented 5, and the day the gate moved to 6 it stopped being above
    anything and the test failed on its own premise.
    """
    above = rg.PROTOCOL_VERSION + 1
    six = _v5_theirs().replace("HANDSHAKE-PROTOCOL: 5", f"HANDSHAKE-PROTOCOL: {above}")
    check(six != _v5_theirs(), "fixture did not change the peer's version")
    lp = _v5_resolve(_v5_ours(), six)
    check(not lp.closed,
          "a peer lap declaring a protocol above ours closed the round: "
          f"{lp.why}")
    check("inbound/round-30-lap-04.md" in lp.why and "refusing" in lp.why,
          f"refused without naming the peer file and the reason: {lp.why}")
    # THE CONTROL: the same bytes at 5 close, so the version is what refuses.
    check(_v5_resolve(_v5_ours(), _v5_theirs()).closed,
          "the control at protocol 5 does not close -- the test proves nothing")

    # An OLDER peer lap at 6 refuses too, although the verdict is read from a
    # newer lap at 5.
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "round-30-lap-03.md").write_text(_v5_ours(), encoding="utf-8")
    (d / "inbound").mkdir()
    (d / "inbound" / "round-30-lap-04.md").write_text(_v5_theirs(),
                                                      encoding="utf-8")
    (d / "inbound" / "round-30-lap-02.md").write_text(
        six.replace("HANDSHAKE-LAP: 4", "HANDSHAKE-LAP: 2"), encoding="utf-8")
    older = rg.load_rounds(d)[0]
    check(not older.closed and "inbound/round-30-lap-02.md" in older.why,
          f"an older peer lap at {above} did not refuse the round: {older.why}")
    ok, probs = rg.check(rg.load_rounds(d))
    check(not ok and any("round-30-lap-02.md" in p for p in probs),
          f"the release gate did not refuse, or did not name the file: {probs}")


def test_a_peer_lap_below_an_earlier_lap_refuses_the_round():
    """Covers: C29

    The gate half of C29, across both sides. `test_protocol_must_not_go_backwards`
    only shows the data is carried; this is the refusal. Found 2026-09-23 by
    dry-running round 24's close: their lap declaring 4 after our lap declared 5
    closed the round, because the inbound loader never read a peer lap's
    version (`docs/history/KNOWN-ISSUES-2026-10-21.md`, *"Our gate has four
    defects"*, item 3).

    From round 25 only. Round 8's laps 3-15 of ours declared 1 after their lap
    2 declared 2, and that round is closed; the rule arrives at a boundary.

    Since round 32 the refusal is the FILE's (`test_a_refused_lap_does_not_
    refuse_its_round`). Here the refused file is the newest peer lap, the one
    §5b would read, so the round still cannot close on it.
    """
    four = _v5_theirs().replace("HANDSHAKE-PROTOCOL: 5", "HANDSHAKE-PROTOCOL: 4")
    check(four != _v5_theirs(), "fixture did not change the peer's version")
    lp = _v5_resolve(_v5_ours(), four)
    check(not lp.closed and "inbound/round-30-lap-04.md" in lp.why
          and "C29" in lp.why,
          f"a peer lap under-declaring after ours did not refuse: {lp.why}")

    # Before the boundary the same shape is graded as it always was.
    d = pathlib.Path(tempfile.mkdtemp())
    old = lambda t: t.replace("HANDSHAKE-ROUND: 30", "HANDSHAKE-ROUND: 20")
    (d / "round-20-lap-03.md").write_text(
        old(_v5_ours(held="round-20-lap-04.md")), encoding="utf-8")
    (d / "inbound").mkdir()
    (d / "inbound" / "round-20-lap-04.md").write_text(old(four), encoding="utf-8")
    early = rg.load_rounds(d)[0]
    # Both lists: C29 has written to refused_files since round 32, so asking
    # only version_refused here would pass whatever the boundary was.
    check(early.number == 20 and not early.version_refused
          and not early.refused_files,
          f"C29 reached back past round {rg.C29_FROM_ROUND}: "
          f"{early.version_refused} {early.refused_files}")


def test_a_refused_lap_does_not_refuse_its_round():
    """Covers: C29, C46

    Both rows refuse a FILE: their subject is a lap, and neither reaches the
    laps after it. C43 is the row that says "refuse the round". Until round 32
    this gate attached C29 and C46 refusals to every lap of the round, so a
    refused lap -- immutable once sent -- held its round open for ever: no
    later lap of either side could close it. Platterpus found it, round 32
    lap 6 S6, from our gate's own output on our lap 5, and asked for this
    reading in S8; their gate already read it so
    (`platterpus@d9fb808a:scripts/handshake.py:2579-2612`).

    The record is round 32's shape at round 30: an early lap of theirs
    under-declares (C29), an early lap of ours carries a NEXT-LAP C46 refuses,
    and a later pair at 8 closes the round by §5b step 3. Each refused file
    must still be carried, so it can be printed; and a refused file must never
    be what the round closes ON, ours or theirs, which the controls show.
    """
    def ours_early(next_lap="2 (yours): your reading"):
        return ("HANDSHAKE-PROTOCOL: 8\nHANDSHAKE-ROUND: 30\nHANDSHAKE-LAP: 1\n"
                "HANDSHAKE-FROM: cyanrip-fork\n"
                f"HANDSHAKE-NEXT-LAP: {next_lap}\n"
                "HANDSHAKE-VERDICT: OPEN\nHANDSHAKE-READY-TO-READ: yes\n\n# lap 1\n")

    def theirs_early(protocol=8):
        return (f"HANDSHAKE-PROTOCOL: {protocol}\nHANDSHAKE-ROUND: 30\n"
                "HANDSHAKE-LAP: 2\nHANDSHAKE-FROM: platterpus\n"
                "HANDSHAKE-NEXT-LAP: 3 (yours): your answer\n"
                "HANDSHAKE-VERDICT: OPEN\nHANDSHAKE-READY-TO-READ: yes\n\n# lap 2\n")

    def record(lap1, lap2, lap3, lap4):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "inbound").mkdir()
        (d / "round-30-lap-01.md").write_text(lap1, encoding="utf-8")
        (d / "inbound" / "round-30-lap-02.md").write_text(lap2, encoding="utf-8")
        (d / "round-30-lap-03.md").write_text(lap3, encoding="utf-8")
        (d / "inbound" / "round-30-lap-04.md").write_text(lap4, encoding="utf-8")
        return rg.load_rounds(d)[0]

    closing, theirs_closing = _v8_pair()
    clean = record(ours_early(), theirs_early(), closing, theirs_closing)
    check(clean.closed and not clean.refused_files,
          f"the control record without a refused lap did not close: {clean.why}")

    c29 = record(ours_early(), theirs_early(protocol=7), closing, theirs_closing)
    check(c29.closed,
          f"a C29-refused earlier peer lap held the round open: {c29.why}")
    check(any("C29" in r for r in
              c29.refused_files.get("inbound/round-30-lap-02.md", [])),
          f"the C29 refusal was not carried against the file: "
          f"{c29.refused_files}")

    bad = "2 (yours), declaring protocol 8: your reading"
    c46 = record(ours_early(bad), theirs_early(), closing, theirs_closing)
    check(c46.closed,
          f"a C46-refused earlier lap of ours held the round open: {c46.why}")
    check(any("HANDSHAKE-NEXT-LAP" in r for r in
              c46.refused_files.get("round-30-lap-01.md", [])),
          f"the C46 refusal was not carried against the file: "
          f"{c46.refused_files}")

    both = record(ours_early(bad), theirs_early(protocol=7), closing,
                  theirs_closing)
    check(both.closed and len(both.refused_files) == 2,
          f"round 32's shape, both refusals at once: closed={both.closed}, "
          f"{both.why}, {both.refused_files}")

    # THE CONTROLS: a refused file is never what the round closes on.
    own = record(ours_early(), theirs_early(),
                 closing.replace("HANDSHAKE-NEXT-LAP: 4 (yours):",
                                 "HANDSHAKE-NEXT-LAP: 4 (yours),"),
                 theirs_closing)
    check(not own.closed and "round-30-lap-03.md" in own.why
          and "HANDSHAKE-NEXT-LAP" in own.why,
          f"our newest lap, refused under C46, closed the round: {own.why}")
    peer = record(ours_early(), theirs_early(), closing,
                  theirs_closing.replace("HANDSHAKE-PROTOCOL: 8",
                                         "HANDSHAKE-PROTOCOL: 7"))
    check(not peer.closed and "inbound/round-30-lap-04.md" in peer.why
          and "C29" in peer.why,
          f"the round closed by §5b on a C29-refused peer lap: {peer.why}")


class _AtProtocol:
    """Run a block as though this gate implemented `n`. Written while v6 was
    proposed and the gate implemented 5, when a file declaring 6 was refused
    (C15/C43) and the v6 paths were reachable only this way. Since v6 landed it
    pins these tests to 6, so they stay about 6 when the gate moves on.
    Restored on exit whatever happens."""
    def __init__(self, n):
        self.n = n
    def __enter__(self):
        self.old = rg.PROTOCOL_VERSION
        rg.PROTOCOL_VERSION = self.n
    def __exit__(self, *exc):
        rg.PROTOCOL_VERSION = self.old
        return False


def _v6_theirs(verdict="GO", ready="yes", protocol=6):
    return _v5_theirs(verdict, ready).replace("HANDSHAKE-PROTOCOL: 5",
                                              f"HANDSHAKE-PROTOCOL: {protocol}")


def test_v6_closes_on_a_record_that_can_occur():
    """Covers: C40

    v6 §5b step 1 and C37: the candidate peer lap is the newest one
    filed in the gate's own record when it decides. The fixture is the one a
    real round produces -- our lap 3 declares it holds only your lap 2, and your
    lap 4 arrives after it -- which v5's C40 test could not use (D3).

    THE CONTROL is v5 on the same bytes, which must NOT close: that is the
    defect, measured, and it is why the v5 test above needs an impossible
    fixture to pass.
    """
    real = dict(held="round-30-lap-02.md", agreed="none")
    with _AtProtocol(6):
        lp = _v5_resolve(_v5_ours(protocol=6, **real), _v6_theirs())
        check(lp.closed, f"v6 did not close on the record that can occur: {lp.why}")
        check("round-30-lap-04.md" in lp.why,
              f"the close does not name the peer lap it rests on (C42): {lp.why}")
        # C38 is unchanged by v6: a held peer lap still is not a verdict.
        held = _v5_resolve(_v5_ours(protocol=6, **real), _v6_theirs(ready="no"))
        check(not held.closed and "5c" in held.why,
              f"v6 closed on a held peer lap: {held.why}")
    v5 = _v5_resolve(_v5_ours(protocol=5, held="round-30-lap-02.md"),
                     _v5_theirs())
    check(not v5.closed and "INBOUND-HELD" in v5.why,
          f"the v5 control closed, so v6 is not what closes it: {v5.why}")



def test_v6_step_3_reads_a_source_that_names_only_a_filename():
    """Covers: C40

    Found rehearsing round 28's close on a copy of the real record: our laps
    write HANDSHAKE-PEER-VERDICT-SOURCE as "`round-28-lap-04.md`, sha256 ...",
    and the gate read only "lap N", so a source naming only the filename named
    no lap and step 3 could never close the round on the newer peer lap. It
    now reads a filename first, then "lap N", the order Platterpus's gate
    uses (their LSL amendments 1, H1). THE CONTROL is the same record with
    the source naming the SAME lap the gate holds, which must resolve to
    that lap's own verdict rather than supersede it.
    """
    src = ("`round-30-lap-02.md`, sha256 `" + "a" * 64 + "`, read at "
           "`platterpus@1234567`; its S9 is `VERDICT: OPEN`")
    real = dict(held="round-30-lap-02.md", agreed="none", source=src)
    with _AtProtocol(6):
        lp = _v5_resolve(_v5_ours(protocol=6, **real), _v6_theirs())
        check(lp.closed and "supersedes our transcription of peer lap 2" in lp.why,
              f"a filename-only source did not let step 3 close on lap 4: {lp.why}")
        same = dict(real, source=src.replace("round-30-lap-02.md",
                                             "round-30-lap-04.md"))
        lp = _v5_resolve(_v5_ours(protocol=6, **same), _v6_theirs())
        check(not lp.closed and "we transcribe peer OPEN sourced from lap 4" in lp.why,
              f"a source naming the held lap's own file was not cross-checked "
              f"against it (C39): {lp.why}")

def test_v6_closing_file_carries_the_agreed_change_ledger():
    """Covers: C44, C45

    v6 §5e: a GO file declaring 6 must carry HANDSHAKE-AGREED-CHANGES (C44),
    and any value closes -- `none`, or a ledger with changes not landed --
    because it records delivery and does not gate the close (C45). It claimed
    C16 while v6 was proposed, and moved to these rows in the commit that
    landed v6.
    """
    real = dict(held="round-30-lap-02.md")
    with _AtProtocol(6):
        missing = _v5_resolve(_v5_ours(protocol=6, **real), _v6_theirs())
        check(not missing.closed and "HANDSHAKE-AGREED-CHANGES" in missing.why,
              f"a v6 GO without the ledger closed, or did not name it: {missing.why}")
        for value in ("none",
                      "the Handshake: qualifier landed at 20a5aca; A7 not landed, both"):
            lp = _v5_resolve(_v5_ours(protocol=6, agreed=value, **real),
                             _v6_theirs())
            check(lp.closed, f"a v6 ledger of {value!r} did not close: {lp.why}")
    # A v5 file is not asked for it.
    v5 = _v5_resolve(_v5_ours(), _v5_theirs())
    check(v5.closed, f"a v5 close now requires the v6 ledger: {v5.why}")


def test_v6_gate_refuses_a_peer_lap_above_it():
    """Covers: C15, C43

    C43 at the next version: a gate implementing 6 refuses a round holding a
    peer lap that declares 7, exactly as a gate at 5 refuses one declaring 6.
    """
    with _AtProtocol(6):
        lp = _v5_resolve(_v5_ours(protocol=6, held="round-30-lap-02.md",
                                  agreed="none"), _v6_theirs(protocol=7))
        check(not lp.closed and "HANDSHAKE-PROTOCOL: 7" in lp.why,
              f"a gate at 6 read a peer lap declaring 7: {lp.why}")


def _v8_pair(observed=True, protocol=8):
    ours = _v5_ours(protocol=protocol, held="round-30-lap-02.md", agreed="none")
    extra = "HANDSHAKE-NEXT-LAP: 4 (yours): your reading; the round closes on it\n"
    if observed:
        extra += "HANDSHAKE-INBOUND-OBSERVED: none. Your main holds no lap after lap 2.\n"
    ours = ours.replace("HANDSHAKE-VERDICT: GO\n", extra + "HANDSHAKE-VERDICT: GO\n")
    theirs = _v6_theirs(protocol=protocol).replace(
        "HANDSHAKE-VERDICT:",
        "HANDSHAKE-NEXT-LAP: none — the round closes on this lap\nHANDSHAKE-VERDICT:")
    return ours, theirs


def _v12_pair(peer_verdict="GO",
              source="`round-30-lap-03.md`, read at `cyanrip@ccc3333`"):
    """_v8_pair at 12, with THEIR lap carrying its own transcription of our
    verdict, which v12 §5b step 5 reads. peer_verdict=None leaves both of its
    fields out."""
    ours, theirs = _v8_pair(protocol=12)
    if peer_verdict is not None:
        theirs = theirs.replace(
            "HANDSHAKE-VERDICT:",
            f"HANDSHAKE-PEER-VERDICT: {peer_verdict}\n"
            f"HANDSHAKE-PEER-VERDICT-SOURCE: {source}\nHANDSHAKE-VERDICT:")
    return ours, theirs


def test_v12_step_5_checks_the_peers_transcription_of_our_verdict():
    """Covers: C50, C51

    v12 §5b step 5 (known issue 13): when step 2 or 3 would let a close
    proceed, and the peer lap's own HANDSHAKE-PEER-VERDICT-SOURCE names a lap
    of ours, its HANDSHAKE-PEER-VERDICT must agree with that lap's own
    HANDSHAKE-VERDICT, or the gate refuses, naming both values and both files
    (C50), including where step 3 would close. A source naming no lap of ours
    the gate can place leaves the step unchecked, and the gate says so (C51).

    THE CONTROLS: the same mismatched record declaring 11 closes, so step 5
    and nothing else refuses it; and the agreeing record closes at 12, so the
    refusal is about the disagreement and not about declaring 12.
    """
    with _AtProtocol(12):
        lp = _v5_resolve(*_v12_pair())
        check(lp.closed, f"an agreeing v12 record did not close: {lp.why}")
        check("not checked" not in lp.why,
              f"a transcription naming our own lap was not checked: {lp.why}")
        # C50, on step 3's path: our lap 3 transcribes their lap 2, their lap
        # 4 supersedes it, and their lap 4 says our lap 3 declared OPEN.
        lp = _v5_resolve(*_v12_pair(peer_verdict="OPEN"))
        check(not lp.closed, "closed although the peer transcribes our GO as OPEN")
        check("OPEN" in lp.why and "GO" in lp.why
              and "round-30-lap-03.md" in lp.why
              and "inbound/round-30-lap-04.md" in lp.why,
              f"the C50 refusal does not name both values and both files: {lp.why}")
        # C50, on step 2's path: our source names their lap 4 itself.
        ours, theirs = _v12_pair(peer_verdict="HOLD")
        ours = ours.replace("HANDSHAKE-PEER-VERDICT: OPEN",
                            "HANDSHAKE-PEER-VERDICT: GO").replace(
            "HANDSHAKE-PEER-VERDICT-SOURCE: your round 30 lap 2",
            "HANDSHAKE-PEER-VERDICT-SOURCE: your round 30 lap 4")
        lp = _v5_resolve(ours, theirs)
        check(not lp.closed and "HOLD" in lp.why,
              f"step 2's path closed on a contradicted transcription: {lp.why}")
        # No transcription at all is a mismatch too, not a pass.
        nothing = _v12_pair(peer_verdict="GO")
        nothing = (nothing[0], nothing[1].replace("HANDSHAKE-PEER-VERDICT: GO\n", ""))
        lp = _v5_resolve(*nothing)
        check(not lp.closed and "nothing" in lp.why,
              f"a peer lap naming our lap and transcribing no verdict closed: {lp.why}")
        # C51: the source names a lap of ours this record does not hold.
        lp = _v5_resolve(*_v12_pair(
            source="`round-30-lap-07.md`, read at `cyanrip@ccc3333`"))
        check(lp.closed and "not checked" in lp.why,
              f"an unplaceable source refused, or closed silently: {lp.why}")
        # A filename from another round names no lap of this one.
        lp = _v5_resolve(*_v12_pair(
            peer_verdict="OPEN",
            source="`round-29-lap-03.md`, read at `cyanrip@ccc3333`"))
        check(lp.closed and "not checked" in lp.why,
              f"a source naming another round's lap was checked: {lp.why}")
    with _AtProtocol(11):
        ours, theirs = _v12_pair(peer_verdict="OPEN")
        lp = _v5_resolve(ours.replace("HANDSHAKE-PROTOCOL: 12",
                                      "HANDSHAKE-PROTOCOL: 11"),
                         theirs.replace("HANDSHAKE-PROTOCOL: 12",
                                        "HANDSHAKE-PROTOCOL: 11"))
        check(lp.closed, f"the v11 control did not close, so something before "
                         f"step 5 refuses it: {lp.why}")


def _answers(ours_source=None, theirs_source=None, at=15, extra=()):
    """Round 30 closing on our lap 3 and their lap 4, their lap 2 filed too,
    each side's HANDSHAKE-PEER-VERDICT-SOURCE as given, every lap declaring
    `at`. Our lap transcribes their lap 2's OPEN where it names that lap, and
    otherwise a GO, so that nothing but its source is wrong. `extra` is (path
    under the round's folder, text) more. Loaded as the gate does."""
    ours, theirs = _v12_pair()
    if ours_source:
        check(ours.count("HANDSHAKE-PEER-VERDICT: OPEN\n") == 1,
              "our fixture does not transcribe OPEN once")
        ours = ours.replace("HANDSHAKE-PEER-VERDICT: OPEN\n",
                            "HANDSHAKE-PEER-VERDICT: GO\n")
    for old, new in (("HANDSHAKE-PROTOCOL: 12\n", f"HANDSHAKE-PROTOCOL: {at}\n"),
                     ("HANDSHAKE-PEER-VERDICT-SOURCE: your round 30 lap 2",
                      f"HANDSHAKE-PEER-VERDICT-SOURCE: {ours_source or 'your round 30 lap 2'}")):
        check(ours.count(old) == 1, f"our fixture holds {old!r} {ours.count(old)} times")
        ours = ours.replace(old, new)
    for old, new in (("HANDSHAKE-PROTOCOL: 12\n", f"HANDSHAKE-PROTOCOL: {at}\n"),
                     ("HANDSHAKE-PEER-VERDICT-SOURCE: `round-30-lap-03.md`, read at `cyanrip@ccc3333`",
                      f"HANDSHAKE-PEER-VERDICT-SOURCE: {theirs_source or 'your round 30 lap 3'}")):
        check(theirs.count(old) == 1, f"their fixture holds {old!r} {theirs.count(old)} times")
        theirs = theirs.replace(old, new)
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "inbound").mkdir()
    lap_2 = (theirs.replace("HANDSHAKE-LAP: 4\n", "HANDSHAKE-LAP: 2\n")
             .replace("\nHANDSHAKE-VERDICT: GO\n", "\nHANDSHAKE-VERDICT: OPEN\n"))
    for name, text in (("round-30-lap-03.md", ours),
                       ("inbound/round-30-lap-02.md", lap_2),
                       ("inbound/round-30-lap-04.md", theirs), *extra):
        (d / name).write_text(text, encoding="utf-8")
    return rg.load_rounds(d)[0]


def test_a_closing_lap_says_which_lap_it_answered():
    """Covers: C54

    v15 §5b step 5: a closing lap, of either side, whose
    HANDSHAKE-PEER-VERDICT-SOURCE names no lap of the other side that the gate
    can place closes nothing, and the refusal names the lap and the value it
    gave. Until v15 this gate closed on such a lap, saying only that its
    transcription was not checked, and Platterpus's refused it (its round 48 lap
    2 S7). Asked of both sides' files, as §8 asks of every row about one file.

    THE CONTROLS: the record closes where both sources name a lap that is
    there, in each form a lap writes one; and each refused record closes again
    declaring 14, so C54 is keyed on the version a lap declares.
    """
    with _AtProtocol(15):
        for a, b in ((None, None),
                     ("`round-30-lap-04.md`, at `platterpus@ddd4444`",
                      "`round-30-lap-03.md`, read at `cyanrip@ccc3333`"),
                     ("your round 30 lap 4, S2", "your lap 3")):
            lp = _answers(a, b)
            check(lp.closed, f"sources {a!r} and {b!r} name laps that are there, "
                             f"and round 30 did not close: {lp.why}")
        for source, what in (("your round 30 lap 9", "a lap that is not there"),
                             ("`round-29-lap-03.md`", "another round's file"),
                             ("`round-29-lap-02.md`", "another round's file"),
                             ("your round 29 lap 3", "another round's lap"),
                             ("your round 29 lap 2", "another round's lap"),
                             ("your message of today", "no lap")):
            for ours in (True, False):
                side = "round-30-lap-03.md" if ours else "inbound/round-30-lap-04.md"
                lp = _answers(*((source, None) if ours else (None, source)))
                said = " ".join(rg.check([lp])[1])
                check(not lp.closed and side in lp.why and source in lp.why
                      and "C54" in lp.why,
                      f"{side} names {what}, {source!r}, and round 30 closed or "
                      f"the refusal does not name both: {lp.why}")
                check(side in said, f"the release answer does not name {side}: {said}")
                lp = _answers(*((source, None) if ours else (None, source)), at=14)
                check(lp.closed, f"{side} declares 14 and was held to v15: {lp.why}")
        # Two files that are both the lap it names: neither can be placed.
        twin = _v12_pair()[0].replace("HANDSHAKE-PROTOCOL: 12\n", "HANDSHAKE-PROTOCOL: 15\n")
        lp = _answers(extra=(("round-30-lap-03b.md", twin),))
        check(not lp.closed, "two files declaring our lap 3 closed round 30")


def _pin_pair(ours_pin, theirs_pin, number=47):
    """_v12_pair in round `number`, each side's closing lap naming a build."""
    ours, theirs = (t.replace("round-30", f"round-{number}")
                    .replace("HANDSHAKE-ROUND: 30", f"HANDSHAKE-ROUND: {number}")
                    for t in _v12_pair())
    ours, n = re.subn(r"(?m)^HANDSHAKE-PIN:.*$", f"HANDSHAKE-PIN: {ours_pin}", ours)
    check(n == 1, f"our fixture declares {n} pins, not one")
    if theirs_pin is not None:
        theirs = re.sub(r"(?m)^HANDSHAKE-VERDICT:",
                        f"HANDSHAKE-PIN: {theirs_pin}\nHANDSHAKE-VERDICT:", theirs)
    d = pathlib.Path(tempfile.mkdtemp())
    (d / f"round-{number}-lap-03.md").write_text(ours, encoding="utf-8")
    (d / "inbound").mkdir()
    (d / "inbound" / f"round-{number}-lap-04.md").write_text(theirs, encoding="utf-8")
    return rg.load_rounds(d)[0]


def test_two_goes_naming_two_builds_do_not_close():
    """Covers: C52, C53

    Round 46 closed on our `GO` for b01dfff and theirs whose header names
    6366c07, the build before it, and this gate said "versions/pins/testing
    declared" (Platterpus's round 47 lap 2 S3 names the header, not the close).
    HANDSHAKE-PIN is the agreement (PROTOCOL.md §6a), so from round 47 two laps
    that name two builds do not close one, and the refusal names both builds
    and both files.

    THE CONTROLS: one build closes, and so does one written at two lengths; the
    same two builds in round 46 close, since a rule arrives at a round boundary.
    """
    with _AtProtocol(13):
        lp = _pin_pair("b01dfff", "b01dfff")
        check(lp.closed, f"two GOs on one build did not close round 47: {lp.why}")
        for a, b in (("b01dfff", "b01dfff0"), ("b01dfff0", "b01dfff")):
            lp = _pin_pair(a, b)
            check(lp.closed, f"one build at two lengths, {a} and {b}, did not "
                             f"close: {lp.why}")
        lp = _pin_pair("b01dfff", "6366c07")
        check(not lp.closed, "round 47 closed on two GOs naming two builds")
        check(all(w in lp.why for w in ("b01dfff", "6366c07", "round-47-lap-03.md",
                                        "inbound/round-47-lap-04.md")),
              f"the refusal does not name both builds and both files: {lp.why}")
        # C53, each way a build can be missing, on either side.
        twice = "b01dfff\nHANDSHAKE-PIN: b01dfff"
        for a, b, what in (("b01dfff", None, "theirs names no build"),
                           ("b01dfff", twice, "theirs names it twice"),
                           ("b01dfff", "none, see S4", "theirs is not a hash"),
                           (twice, "b01dfff", "ours names it twice"),
                           ("none, see S4", "b01dfff", "ours is not a hash")):
            lp = _pin_pair(a, b)
            lap_named = "round-47-lap-04.md" if a == "b01dfff" else "round-47-lap-03.md"
            said = " ".join(rg.check([lp])[1])
            check(not lp.closed and lap_named in said and "HANDSHAKE-PIN" in said,
                  f"{what}, and round 47 closed or the refusal does not name "
                  f"{lap_named} and the field: {said}")
        lp = _pin_pair("b01dfff", "6366c07", number=46)
        check(lp.closed, f"the rule reached back to round 46: {lp.why}")
    # The record itself: 46 is the one round where they differ, which is why the
    # rule starts after it. A second would mean the boundary hides something.
    here = pathlib.Path(rg.__file__).resolve().parent.parent / "docs" / "handshake"
    differ, compared = [], 0
    for lp in rg.load_rounds(here):
        if lp.verdict != "GO" or lp.peer_latest is None or lp.peer_latest[0] != "GO":
            continue
        text = rg.strip_fences((here / "inbound" / lp.peer_latest[1])
                               .read_text(encoding="utf-8"))
        theirs = rg.PIN_RE.findall(text)
        if len(theirs) != 1 or not lp.pin:
            continue
        compared += 1
        if not (lp.pin.startswith(theirs[0]) or theirs[0].startswith(lp.pin)):
            differ.append(lp.number)
    check(compared >= 35, f"only {compared} closed rounds were compared")
    check(differ == [46], f"rounds whose two GOs name two builds: {differ}, not [46]")


def _recorded_pair(mutate=None, number=47):
    """Round `number` as four laps, ours and theirs in turn, closed by our lap 3
    and their lap 4, each closing lap declaring the digest its record gives.
    `mutate(texts, digests)` changes the texts, by lap number, after the digests
    are taken. Returns (the round, what check() prints)."""
    ours, theirs = (t.replace("round-30", f"round-{number}")
                    .replace("HANDSHAKE-ROUND: 30", f"HANDSHAKE-ROUND: {number}")
                    for t in _v12_pair())
    ours, n = re.subn(r"(?m)^HANDSHAKE-PIN:.*$", "HANDSHAKE-PIN: b01dfff", ours)
    check(n == 1, f"our fixture declares {n} pins, not one")
    theirs = re.sub(r"(?m)^HANDSHAKE-VERDICT:",
                    "HANDSHAKE-PIN: b01dfff\nHANDSHAKE-TO-REPO: "
                    "https://github.com/rmccann-hub/cyanrip\nHANDSHAKE-VERDICT:", theirs)
    early = "HANDSHAKE-ROUND: {}\nHANDSHAKE-LAP: {}\nHANDSHAKE-FROM: {}\n\nlap {}\n"
    texts = {1: early.format(number, 1, "cyanrip-fork", 1),
             2: early.format(number, 2, "platterpus", 2), 3: ours, 4: theirs}
    who = {1: "cyanrip-fork", 2: "platterpus", 3: "cyanrip-fork", 4: "platterpus"}

    def digest(laps):
        return rdg.digest_of_lines(
            [f"{k}\t{who[k]}\t{hashlib.sha256(texts[k].encode()).hexdigest()}"
             for k in laps])

    def declare(k, value, count):
        texts[k] = texts[k].replace(
            "HANDSHAKE-VERDICT:", f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {value} over "
            f"{count} lap(s)\nHANDSHAKE-VERDICT:", 1)
    declare(3, digest((1, 2)), 2)
    declare(4, digest((1, 2, 3)), 3)
    if mutate:
        mutate(texts, digest)
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "inbound").mkdir()
    for k, text in texts.items():
        (d / ("inbound" if k % 2 == 0 else ".") / f"round-{number}-lap-{k:02}.md"
         ).write_text(text, encoding="utf-8")
    lp, = rg.load_rounds(d)
    return lp, " ".join(rg.check([lp])[1])


def _redeclare(k, value, count):
    return lambda texts: texts.__setitem__(k, re.sub(
        r"(?m)^HANDSHAKE-ROUND-DIGEST:.*$",
        f"HANDSHAKE-ROUND-DIGEST: sha256/16 = {value} over {count} lap(s)", texts[k]))


def test_a_close_over_two_records_is_refused():
    """Covers: C21, C22, C35, C36

    Until 2026-12-26 the gate read HANDSHAKE-ROUND-DIGEST and never used it, so
    a round closed on two laps whose digests reproduced from nothing. Four rows
    were claimed by tests of round-digest.py alone (Platterpus's round 47 lap 4
    S14 asked for each row's case to be fed to the gate). THE CONTROLS: the same
    four laps, each digest recomputed leaving out the lap that carries it, close;
    and round 19, before the boundary both gates grade from, closes either way.
    """
    lp, said = _recorded_pair()
    check(lp.closed, f"a round whose two digests reproduce did not close: {said}")
    check([a[1] for a in lp.record_answers] == ["match", "match"],
          f"the control's digests were not both recomputed: {lp.record_answers}")

    def theirs_lost_a_lap(texts, digest):      # they never got our lap 1
        _redeclare(4, digest((2, 3)), 2)(texts)

    def ours_counts_itself(texts, digest):     # C35
        _redeclare(3, digest((1, 2, 3)), 3)(texts)

    def theirs_leaves_out_ours(texts, digest):  # C36: leaves out our newest too
        _redeclare(4, digest((1, 2)), 2)(texts)

    def a_lap_changed(texts, digest):          # the bytes held are not those hashed
        texts[2] += "one more line\n"
    for what, mutate, lap_named in (
            ("C21, a lap one side lacks", theirs_lost_a_lap, "round-47-lap-04.md"),
            ("C21, a lap whose bytes changed", a_lap_changed, "round-47-lap-03.md"),
            ("C35, a digest that counts its own lap", ours_counts_itself, "round-47-lap-03.md"),
            ("C36, a digest leaving out the reader's lap", theirs_leaves_out_ours,
             "round-47-lap-04.md")):
        lp, said = _recorded_pair(mutate)
        check(not lp.closed, f"{what}: the round closed")
        # C22: refuse, naming both digests.
        declared = [a[2][0] for a in lp.record_answers if a[1] == "mismatch"]
        given = [a[3][0] for a in lp.record_answers if a[1] == "mismatch"]
        check("RECONCILE" in said and lap_named in said and declared
              and all(x in said for x in declared + given),
              f"{what}: the refusal does not name the lap and both digests: {said}")
    lp, said = _recorded_pair(theirs_lost_a_lap, number=19)
    check(not lp.record_answers and "RECONCILE" not in said,
          f"the rule reached back to round 19: {said}")


def test_a_lap_addressed_to_another_repository_closes_nothing():
    """Covers: C26

    A lap whose HANDSHAKE-TO-REPO names a third repository may be read and
    stored and not acted on. This gate read the field, for C25, and closed on
    such a lap until 2026-12-26. THE CONTROLS: the same lap addressed to us, and
    to us in the three other spellings a repository's address has, closes.
    """
    to = "HANDSHAKE-TO-REPO: https://github.com/rmccann-hub/cyanrip"
    for spelled in (to, to + ".git", to + "/", to.replace("rmccann-hub/c", "RMcCann-Hub/C")):
        def respell(texts, digest, s=spelled):
            check(texts[4].count(to + "\n") == 1, "their lap 4 carries one address")
            texts[4] = texts[4].replace(to + "\n", s + "\n")
        lp, said = _recorded_pair(respell)
        check(lp.closed, f"a lap addressed to us as {spelled!r} did not close: {said}")
    for k, was, other in ((4, to, "https://github.com/someone/cyanrip"),
                          (3, "HANDSHAKE-TO-REPO: https://github.com/rmccann-hub/Platterpus",
                           "https://github.com/cyanreg/cyanrip")):
        def readdress(texts, digest, k=k, was=was, other=other):
            check(texts[k].count(was) == 1, f"lap {k} carries one address")
            texts[k] = texts[k].replace(was, f"HANDSHAKE-TO-REPO: {other}")
            if k == 3:
                _redeclare(4, digest((1, 2, 3)), 3)(texts)
        lp, said = _recorded_pair(readdress)
        check(not lp.closed and f"round-47-lap-0{k}.md" in said and other in said
              and "C26" in said,
              f"lap {k} is addressed to {other}, and the round closed or the "
              f"refusal does not say so: {said}")


def test_an_empty_record_permits_nothing():
    """Covers: C14

    The gate itself, run: the row was tested by asking the loader for a list.
    THE CONTROL: one closed round in the same folder permits a release.
    """
    import contextlib
    import io

    def run(files):
        d = pathlib.Path(tempfile.mkdtemp())
        for name, body in files.items():
            (d / name).write_text(body, encoding="utf-8")
        was, argv = rg.HANDSHAKE_DIR, sys.argv
        said = io.StringIO()
        try:
            rg.HANDSHAKE_DIR, sys.argv = d, ["release-gate.py", "--release-gate"]
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                return rg.main(), said.getvalue()
        finally:
            rg.HANDSHAKE_DIR, sys.argv = was, argv
    code, said = run({"round-9.md": GO})
    check(code == 0 and "Release allowed" in said, f"one closed round: {code}, {said}")
    code, said = run({})
    check(code != 0 and "no round files found" in said,
          f"an empty record permitted a release: {code}, {said}")


def test_a_trial_build_does_not_stand_in_for_the_agreed_one():
    """Covers: C18

    The row allows a HANDSHAKE-TEST-PIN beside a valid close and says it must not
    be mistaken for HANDSHAKE-PIN. Fed both ways: with both, the round closes;
    with the trial build alone, nothing was agreed.
    """
    both = GO.replace("HANDSHAKE-PIN: bbb2222",
                      "HANDSHAKE-PIN: bbb2222\nHANDSHAKE-TEST-PIN: ccc3333")
    ok, probs = gate({"round-9.md": both})
    check(ok, f"a close beside a trial build was refused: {probs}")
    ok, probs = gate({"round-9.md": both.replace("HANDSHAKE-PIN: bbb2222\n", "")})
    check(not ok and any("HANDSHAKE-PIN" in p for p in probs),
          f"a trial build was taken for the agreed one: {probs}")


def test_v8_requires_inbound_observed_on_a_file_declaring_8():
    """Covers: C47

    v8 §5a (E11): a file declaring 8 carries HANDSHAKE-INBOUND-OBSERVED, and a
    gate implementing 8 refuses one without it, naming the field. Below 8 it is
    not asked, which is where Platterpus's gate now stands too (their round 31
    lap 5 S6); until v8 this gate never read the field.
    """
    lp = _v5_resolve(*_v8_pair(observed=True))
    check(lp.closed, f"a complete v8 close did not close: {lp.why}")
    lp = _v5_resolve(*_v8_pair(observed=False))
    check(not lp.closed and "HANDSHAKE-INBOUND-OBSERVED" in lp.why,
          f"a v8 file without INBOUND-OBSERVED closed, or the refusal did not "
          f"name the field: {lp.why}")
    lp = _v5_resolve(*_v8_pair(observed=False, protocol=7))
    check(lp.closed, f"a v7 file was asked for INBOUND-OBSERVED: {lp.why}")


def test_every_reader_of_a_lap_follows_the_commonmark_fence():
    """Covers: C48, C49

    v8 §2 rule 2 (E10): a field line inside a fence that CommonMark recognises
    and the old column-0 backtick reading did not -- a tilde fence, an indented
    one, a backtick block a shorter run does not close -- or after a fence that
    is never closed, is not a declaration, for the gate, the digest, the lap
    checker and the envelope tool alike. Until v8 each kept a backtick-only
    regex, and the lap checker none. Each reader is asked about the same
    quoted lines, so a reader reverted to its old rule fails here by name.
    """
    import importlib.util as _ilu
    def _load(name, rel):
        spec = _ilu.spec_from_file_location(name, HERE.parent / "tools" / rel)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    lsl = _load("lapstatements_fences", "lap-statements.py")
    env = _load("make_envelope_fences", "make-envelope.py")
    # All three identity fields, or the envelope tool -- which calls a file
    # "not a lap" only when none of them appears exactly once -- passes with
    # its old rule by the round line alone, as the first draft of this test did.
    quoted = ("HANDSHAKE-ROUND: 9\nHANDSHAKE-VERDICT: GO\nHANDSHAKE-LAP: 7\n"
              "HANDSHAKE-FROM: platterpus\nLSL: 4\n")
    shapes = {
        "a tilde fence (C48)": "~~~\n" + quoted + "~~~\n",
        "an indented fence (C48)": "   ```\n" + quoted + "   ```\n",
        "a block a shorter run does not close (C48)":
            "````\n```\n" + quoted + "````\n",
        "a fence never closed (C49)": "```\n" + quoted,
    }
    for label, block in shapes.items():
        text = lap(1, 9, "OPEN") + block
        (r,) = resolve({"round-09-lap-01.md": text})
        check(r.verdict == "OPEN" and r.lap == 1,
              f"the gate read the quoted fields in {label}: verdict "
              f"{r.verdict!r}, lap {r.lap!r}")
        check(rdg.is_a_lap(text) == ("9", "1", "cyanrip-fork"),
              f"the digest counted the quoted fields in {label}: "
              f"{rdg.is_a_lap(text)!r}")
        check(not env.not_a_lap(text),
              f"the envelope tool counted the quoted fields in {label}")
        checked = lsl.Lap(pathlib.Path("round-09-lap-01.md"), text)
        lsl.parse(checked)
        # The checker keys a header by its name after `HANDSHAKE-`.
        check(checked.headers.get("FROM") == ["cyanrip-fork"]
              and checked.headers.get("LAP") == ["1"]
              and checked.version is None,
              f"the lap checker read the quoted fields in {label}: FROM "
              f"{checked.headers.get('FROM')!r}, LAP {checked.headers.get('LAP')!r}, "
              f"LSL {checked.version!r}")


def test_v7_requires_next_lap_on_every_file_declaring_7():
    """Covers: C46

    v7 §3: a file declaring 7 says where the round goes next, as `<n> (ours):`,
    `<n> (yours):` or `none`. Written while the gate implemented 6, so that
    implementing 7 is a change of PROTOCOL_VERSION; run at 7 here. Both sides'
    files are checked, because the lap a v7 gate closes on by §5b step 3 is
    theirs.
    """
    def ours(next_lap):
        body = _v5_ours(protocol=7, held="round-30-lap-02.md", agreed="none")
        if next_lap is None:
            return body
        return body.replace("HANDSHAKE-VERDICT: GO\n",
                            f"{next_lap}\nHANDSHAKE-VERDICT: GO\n")

    def theirs(next_lap="HANDSHAKE-NEXT-LAP: none — the round closes on this lap"):
        body = _v6_theirs(protocol=7)
        return body if next_lap is None else body.replace(
            "HANDSHAKE-VERDICT:", f"{next_lap}\nHANDSHAKE-VERDICT:")

    good = ("HANDSHAKE-NEXT-LAP: 4 (yours): your reading; the round closes on it",
            "HANDSHAKE-NEXT-LAP: 12 (ours): the closing lap; none",
            "HANDSHAKE-NEXT-LAP: none — the round closes on this lap")
    bad = ("HANDSHAKE-NEXT-LAP: 4: your reading",
           "HANDSHAKE-NEXT-LAP: yours, lap 4",
           "HANDSHAKE-NEXT-LAP: 4 (theirs): your reading",
           "HANDSHAKE-NEXT-LAP: nonesuch",
           "HANDSHAKE-NEXT-LAP: none-of-the-above",
           "HANDSHAKE-NEXT-LAP: 4 (yours): a\nHANDSHAKE-NEXT-LAP: none")
    with _AtProtocol(7):
        for line in good:
            lp = _v5_resolve(ours(line), theirs())
            check(lp.closed, f"C46 refused a well-formed {line!r}: {lp.why}")
        missing = _v5_resolve(ours(None), theirs())
        check(not missing.closed and "HANDSHAKE-NEXT-LAP" in missing.why
              and "round-30-lap-03.md" in missing.why,
              f"a v7 file with no NEXT-LAP closed, or the refusal did not name "
              f"the field and the file: {missing.why}")
        for line in bad:
            lp = _v5_resolve(ours(line), theirs())
            check(not lp.closed and "HANDSHAKE-NEXT-LAP" in lp.why,
                  f"C46 accepted {line!r}: {lp.why}")
        peer = _v5_resolve(ours(good[0]), theirs(None))
        check(not peer.closed and "inbound/round-30-lap-04.md" in peer.why
              and "HANDSHAKE-NEXT-LAP" in peer.why,
              f"a peer lap declaring 7 with no NEXT-LAP was closed on: {peer.why}")
        # A file declaring 6 is not asked for it, at a gate implementing 7.
        v6 = _v5_resolve(_v5_ours(protocol=6, held="round-30-lap-02.md",
                                  agreed="none"), _v6_theirs())
        check(v6.closed, f"a v6 close now requires the v7 field: {v6.why}")


def test_v5_refuses_a_held_or_unenumerated_peer_lap():
    """Covers: C37, C38

    C38 is Platterpus's clause and it is the load-bearing one: both repos are
    public, so without it §5b would let a gate close a round on a draft its
    operator never released.
    """
    held = _v5_resolve(_v5_ours(), _v5_theirs(ready="no"))
    check(not held.closed, "closed on a peer lap that is NOT released for reading")
    check("5c" in held.why and "round-30-lap-04.md" in held.why,
          f"refused without naming the held lap and the clause: {held.why}")
    # ...and a lap declaring the field not at all fails the same way.
    silent = _v5_resolve(_v5_ours(), _v5_theirs(ready="maybe"))
    check(not silent.closed, "closed on a peer lap declaring no READY-TO-READ")
    # C37: fetchable is not the same as declared-held.
    unenum = _v5_resolve(_v5_ours(held="none"), _v5_theirs())
    check(not unenum.closed,
          "closed on a peer lap we never enumerated in HANDSHAKE-INBOUND-HELD")
    check("INBOUND-HELD" in unenum.why, f"refused for the wrong reason: {unenum.why}")


def test_v5_refuses_a_transcription_that_contradicts_its_own_source():
    """Covers: C39

    Same lap, two values. Worse than either alone, because each side can cite
    one of them and both are in the permanent record.
    """
    lp = _v5_resolve(_v5_ours(source="your round 30 lap 4"), _v5_theirs())
    check(not lp.closed,
          "closed although our transcription contradicts the lap it names")
    check("lap 4" in lp.why and "OPEN" in lp.why,
          f"refused without naming both values: {lp.why}")


def test_v5_requires_the_source_field_and_prints_where_the_close_came_from():
    """Covers: C41, C42

    C42 is not decoration. Under §5b a close can rest on a file in the PEER's
    tree, so a summary saying only "peer GO" hides where the GO came from and
    the close cannot be audited a month later.
    """
    lp = _v5_resolve(_v5_ours(source=None), _v5_theirs())
    check(not lp.closed, "a v5 file with no PEER-VERDICT-SOURCE closed")
    check("HANDSHAKE-PEER-VERDICT-SOURCE" in ", ".join(lp.missing_for_close()),
          f"refused without naming the missing field: {lp.missing_for_close()}")
    ok = _v5_resolve(_v5_ours(), _v5_theirs())
    check("round-30-lap-04.md" in ok.why and "5b" in ok.why,
          f"closed without printing the lap the verdict came from: {ok.why}")


def test_seam_check_fails_a_malformed_shared_hash():
    """Round 30, from our own sent lap 7.

    Its HANDSHAKE-SHARED-HASHES gives the protocol as 62 hex digits,
    `b9611d3b18fff…` for `b9611d3b1b18fff…`, two dropped by hand.
    `tools/seam-check.py` matched only a 64-digit value, so it reported
    "declares no hash", a WARN: an absence, where the lap had made a claim
    that could not be checked. Graded against the sent lap itself, and against
    the same header with the hash corrected, which must not FAIL.
    """
    import shutil, hashlib
    sc_path = HERE.parent / "tools" / "seam-check.py"
    spec = importlib.util.spec_from_file_location("seam_check_m", sc_path)
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)
    src = "round-30-lap-07.md"
    header = (HERE.parent / "docs" / "handshake" / src).read_text(
        encoding="utf-8").split("\n\n", 1)[0]

    def graded(text):
        d = pathlib.Path(tempfile.mkdtemp())
        try:
            (d / src).write_text(text + "\n\nbody\n", encoding="utf-8")
            sc.FINDINGS.clear()
            sc.check_lap(d / src)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        return [(lv, m) for lv, cat, m, _f, _a in sc.FINDINGS
                if cat.startswith("shared/protocol")]

    m = re.search(r"protocol\(v\d+\)=([0-9a-f]+)", header)
    check(m is not None and len(m.group(1)) == 62,
          f"the sent lap 7 no longer carries the 62-digit hash this test is "
          f"about: {m.group(1) if m else None!r}")
    got = graded(header)
    check(got and got[0][0] == "FAIL" and "not a sha256" in got[0][1]
          and "62 characters" in got[0][1],
          f"a malformed declared hash must FAIL as malformed, not read as "
          f"absent: {got}")
    tree = hashlib.sha256((HERE.parent / "docs" / "handshake" / "PROTOCOL.md")
                          .read_bytes()).hexdigest()
    fixed = header.replace(m.group(0), f"protocol(v{sc._spec_version()})={tree}")
    got = graded(fixed)
    check(got and got[0][0] != "FAIL",
          f"the same header with a real hash must not FAIL: {got}")


def test_seam_check_warns_on_a_close_by_lap_1_did_not_set():
    """Round 36, our lap 5.

    Platterpus's laps 2 and 3 declare HANDSHAKE-CLOSE-BY 2026-11-30T23:59:59Z
    where our lap 1 set 2026-11-20T23:59:59Z, and R2 says it is set in lap 1
    and not extended. The gate's close-by rows read only our laps, so nothing
    said so. Graded against their filed lap 3 itself, which must WARN, and the
    same header carrying lap 1's instant, which must read OK.
    """
    import shutil
    sc_path = HERE.parent / "tools" / "seam-check.py"
    spec = importlib.util.spec_from_file_location("seam_check_cb", sc_path)
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)
    hs = HERE.parent / "docs" / "handshake"
    src = "round-36-lap-03.md"
    header = (hs / "inbound" / src).read_text(encoding="utf-8").split("\n\n", 1)[0]
    lap1 = re.search(r"(?m)^HANDSHAKE-CLOSE-BY: (\S+)",
                     (hs / "round-36-lap-01.md").read_text(encoding="utf-8"))
    theirs = re.search(r"(?m)^HANDSHAKE-CLOSE-BY: (\S+)", header)
    check(lap1 and theirs and lap1.group(1) != theirs.group(1),
          f"their lap 3 no longer declares a close-by other than lap 1's, "
          f"which this test is about: {theirs and theirs.group(1)!r} against "
          f"{lap1 and lap1.group(1)!r}")
    if not (lap1 and theirs):
        return

    def graded(text):
        d = pathlib.Path(tempfile.mkdtemp())
        try:
            (d / src).write_text(text + "\n\nbody\n", encoding="utf-8")
            sc.FINDINGS.clear()
            sc.check_lap(d / src)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        return [(lv, m) for lv, cat, m, _f, _a in sc.FINDINGS
                if cat == "wire/close-by"]

    got = graded(header)
    check(len(got) == 1 and got[0][0] == "WARN"
          and theirs.group(1) in got[0][1] and lap1.group(1) in got[0][1],
          f"a close-by lap 1 did not set must WARN, naming both instants: {got}")
    got = graded(header.replace(theirs.group(0),
                                f"HANDSHAKE-CLOSE-BY: {lap1.group(1)}"))
    check(len(got) == 1 and got[0][0] == "OK",
          f"the same header with lap 1's close-by must read OK: {got}")

    # Round 8's was first declared in lap 7, so its lap 9 is compared with
    # lap 7's: against lap 1 alone it was compared with nothing (their round
    # 36 lap 6 S8).
    src = "round-08-lap-09.md"
    header = (hs / src).read_text(encoding="utf-8").split("\n\n", 1)[0]
    got = graded(header)
    check(len(got) == 1 and got[0][0] == "WARN" and "lap 7" in got[0][1],
          f"round 8 lap 9 must WARN against lap 7, the round's first "
          f"declaration: {got}")


def test_seam_check_reads_the_protocol_label_the_spec_declares():
    """Round 24, found preparing for Platterpus's lap 2.

    `tools/seam-check.py` spelled the shared-hash label `protocol(v4)` as a
    literal. After v5 landed, every conforming lap -- ours included -- drew
    "declares no hash for docs/handshake/PROTOCOL.md", and the suggested fix
    filed the v5 hash under the v4 label. Their round 23 lap 4 §C reported the
    same defect in their own checker; ours was found by running it on our own
    round 24 lap 1. Three cases, each against real lap headers:

      1. a lap declaring `protocol(vN)=<this tree's hash>`, N this tree's
         version, is OK;
      2. the same hash filed under `protocol(vN-1)` is a label WARN, not OK;
      3. a v4-era lap declaring v4's hash is a version difference, not a FAIL.
    """
    import shutil
    sc_path = HERE.parent / "tools" / "seam-check.py"
    spec = importlib.util.spec_from_file_location("seam_check_v", sc_path)
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)

    def graded(src, mutate=None):
        header = (HERE.parent / "docs" / "handshake" / src).read_text(
            encoding="utf-8").split("\n\n", 1)[0]
        if mutate:
            header = mutate(header)
        d = pathlib.Path(tempfile.mkdtemp())
        try:
            (d / src).write_text(header + "\n\nbody\n", encoding="utf-8")
            sc.FINDINGS.clear()
            sc.check_lap(d / src)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        return [(lv, m) for lv, cat, m, _f, _a in sc.FINDINGS
                if cat.startswith("shared/protocol")]

    # Cases 1 and 2 are DERIVED from this tree rather than read off a sent
    # lap, or the test is a claim about one version of PROTOCOL.md: pinned to
    # round 24 lap 1's declared v5 hash, it failed on any edit to the file and
    # would have failed on the commit that lands v6 -- measured 2026-09-23 by
    # appending a v6 conformance block. The header is still a real lap's.
    import hashlib
    cur = sc._spec_version()
    tree = hashlib.sha256((HERE.parent / "docs" / "handshake" / "PROTOCOL.md")
                          .read_bytes()).hexdigest()
    current = lambda h: re.sub(r"protocol\(v\d+\)=[0-9a-f]{64}",
                               f"protocol(v{cur})={tree}", h)
    probe = current("HANDSHAKE-SHARED-HASHES: protocol(v5)=" + "0" * 64)
    check(probe.endswith(f"protocol(v{cur})={tree}"),
          f"the substitution did not land; case 1 would grade the wrong text: {probe}")
    got = graded("round-24-lap-01.md", current)
    check(got and got[0][0] == "OK",
          f"a lap declaring this tree's protocol label and hash must be OK: {got}")

    relabel = lambda h: current(h).replace(f"protocol(v{cur})=",
                                           f"protocol(v{cur - 1})=")
    check(f"protocol(v{cur - 1})=" in relabel(probe),
          "the relabel did not land; case 2 would grade the wrong text")
    got = graded("round-24-lap-01.md", relabel)
    check(got and got[0][0] == "WARN" and "label" in got[0][1],
          f"the current hash under a stale label must WARN about the label: {got}")

    got = graded("round-23-lap-01.md")
    check(got and got[0][0] == "WARN" and "DIFFERENT VERSION" in got[0][1],
          f"a v4-era lap must read as a version difference, not drift: {got}")



def test_seam_check_held_names_what_it_rechecked():
    """Round 28, the shape of Platterpus's round 28 lap 2 S20.

    `seam-check.py --held` re-checked over a hundred hashes and then printed
    `0 lap(s) checked, 0 FAIL`, because the summary counted only lap
    arguments. A clean line that does not name its population reads as having
    checked nothing, and the operator's P1 would put that line in a CI job
    summary. The count is derived from the run's own OK lines, not written
    here, so this cannot pass by the summary printing a fixed number.
    """
    import subprocess
    sc_path = HERE.parent / "tools" / "seam-check.py"
    r = subprocess.run([sys.executable, str(sc_path), "--held"],
                       capture_output=True, text=True, timeout=120, encoding="utf-8")
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    check(r.returncode == 0 and lines,
          f"seam-check --held exited {r.returncode}: {r.stderr[-400:]}")
    if not lines:
        return
    ok = sum(1 for l in lines if l.startswith("OK ") and " held" in l)
    check(ok > 0, "seam-check --held printed no OK held line, so this check "
                  "would compare against nothing")
    want = f"0 lap(s) checked, {ok} held hash(es) re-checked, 0 FAIL"
    check(lines[-1] == want,
          f"seam-check --held's summary must count what it re-checked: "
          f"got {lines[-1]!r}, want {want!r}")


# Sent laps of ours that declare GO at protocol 6 or later without the ledger.
# Each is sent, so it cannot be edited; each needs the lap that restated it.
GO_WITHOUT_LEDGER = {
    "round-30-lap-15.md": "restated with the ledger by round-30-lap-17.md",
}


def test_our_go_laps_carry_the_ledger():
    """Covers: none -- a check on our own sent record, not on the gate.

    Round 30: our lap 15 declared `GO` at protocol 6 without
    `HANDSHAKE-AGREED-CHANGES`, which C44 requires, and went out that way. The
    gate refused it correctly, but only once the round's record was read after
    the lap was released, and our lap checker reads statements, not wire
    headers, so nothing before release looked. Platterpus's round 30 lap 16
    S14 asked whether a lap writer should refuse to emit one. This is ours: the
    suite refuses a lap of ours that does it, so it cannot be pushed.
    """
    hs = HERE.parent / "docs" / "handshake"
    seen = set()
    for path in sorted(hs.glob("round-*-lap-*.md")):
        text = rg.strip_fences(path.read_text(encoding="utf-8", errors="replace"))
        def one(field):
            got = re.findall(rf"^HANDSHAKE-{field}:[ \t]*(\S+)", text, re.M)
            return got[0] if len(got) == 1 else None
        if one("FROM") != "cyanrip-fork" or one("VERDICT") != "GO":
            continue
        try:
            proto = int(one("PROTOCOL") or 0)
        except ValueError:
            continue
        if proto < 6:
            continue
        has = re.search(r"^HANDSHAKE-AGREED-CHANGES:[ \t]*\S", text, re.M)
        if has:
            continue
        seen.add(path.name)
        check(path.name in GO_WITHOUT_LEDGER,
              f"{path.name} declares GO at protocol {proto} with no "
              f"HANDSHAKE-AGREED-CHANGES, which C44 requires; a gate will not "
              f"close on it")
    # The exemption must stay true, so it cannot quietly cover a lap that
    # has the field, and cannot widen without this list changing.
    for name in sorted(set(GO_WITHOUT_LEDGER) - seen):
        check(False, f"GO_WITHOUT_LEDGER names {name}, which is not a GO lap "
                     f"of ours at protocol 6 or later lacking the ledger")


# EACH ROW'S CASE CHANGES THE GATE'S ANSWER, watched and not claimed. A docstring
# saying "Covers: C22" is satisfied by a test that never asks the gate, and four
# rows were: their tests asked round-digest.py, and the gate closed a round on
# two laps whose digests reproduced from nothing (Platterpus's round 47 lap 4
# S14, 2026-12-26). So every answer the gate gives while a row's tests run is
# recorded, and a row whose tests saw it only allow, or only refuse, fails.
answers = []


def _watched(name, allowed):
    real = getattr(rg, name)

    def ask(*args, **kwargs):
        got = real(*args, **kwargs)
        answers.extend(allowed(got))
        return got
    setattr(rg, name, ask)


_watched("check", lambda got: [bool(got[0]) if len(got) == 2 and not isinstance(got[0], list)
                               else not got[0]])
_watched("load_rounds", lambda got: [bool(r.closed) for r in got])
_watched("version_refusal", lambda got: [got is None])
_watched("main", lambda got: [got == 0])
# `release_gate.py NAME...` runs those tests alone, for a check that rests on one
# of them. A name that is no test is refused, so a renamed one cannot pass by
# running nothing.
only = sys.argv[1:]
for name in only:
    if not (name.startswith("test_") and callable(globals().get(name))):
        sys.exit(f"release_gate.py: {name} is no test here")
for name in only:
    globals()[name]()
if only:
    if failures:
        sys.exit(f"{failures} check(s) failed")
    print(f"{len(only)} named test(s) passed")
    sys.exit(0)

seen_by_row = {}
for name, fn in sorted(globals().items()):
    if name.startswith("test_") and callable(fn):
        answers.clear()
        fn()
        covers = re.search(r"Covers:([^\n]*)", fn.__doc__ or "")
        for row in re.findall(r"\bC\d+[a-z]?\b", covers.group(1) if covers else ""):
            seen_by_row.setdefault(row, set()).update(answers)
check(len(seen_by_row) >= 54, f"only {len(seen_by_row)} rows were watched")
for row, seen in sorted(seen_by_row.items(), key=lambda kv: int(re.sub(r"\D", "", kv[0]))):
    check(seen == {True, False},
          f"{row}: the gate's answer never changed while its tests ran; it "
          f"{'only allowed' if seen == {True} else 'only refused' if seen else 'was never asked'}")

if failures:
    print(f"{failures} check(s) failed", file=sys.stderr)
    sys.exit(1)
print("all release gate checks passed")
