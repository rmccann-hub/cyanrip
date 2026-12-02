#!/usr/bin/env python3
"""Compare every read of each track across all the cyanrip logs in a bundle.

WHY THIS EXISTS. Round 26's reading checked AccurateRip on the whole-disc rip
and not across the two-track rips, and missed a wrong read that only shows up
across them: `rips/after-cancel.log` reads track 1 as `EAC CRC32: 0E91CD1A`,
while the five other rips of track 1 in the same session read `B0D122E7`, each
an exact AccurateRip match. Platterpus found it (their round 26 lap 5 §B3). The
same wrong bytes were already filed thirteen days earlier, in
`docs/rig-2026-09-11-ddc1e8c/rips/derived-wavpack.log`, and nobody had noticed.
A log read on its own cannot show either: each one is internally consistent.
Only putting the reads of one track side by side does.

WHAT IT COMPARES. Reads are grouped by disc (`DiscID:`) and read offset
(`Offset:`), because a different offset gives different bytes by design, and a
comparison across offsets would report a disagreement nobody caused. Within a
group, each track's `EAC CRC32` is compared across every log that read it. A
track read with more than one checksum is reported as a DISAGREEMENT, with each
checksum's logs and what AccurateRip said about that read.

FROM `.19` THE REPEAT LOOP'S PASSES ARE READS TOO. Each `Repeating ripping (...
current checksum X)` line before a track's block names the EAC CRC32 of a
whole-track read, so a `-Z` track contributes every pass, not only the kept one;
before `.19` the loop printed the value before the final XOR, and the banner
decides. A track read once is said to be read once: one read agrees with
nothing, and on 2026-10-04 `1 read(s) ... agree` stood over a track the filed
second-pass output shows read six ways.

FROM `.20` THE KEPT READ IS NOT ALWAYS THE LAST ONE. At the repeat limit `.20`
keeps the read the most reads agreed on, the newest of them on a tie (the `-Z`
spool, `d7ee6c4`), and the loop prints no `Repeating ripping` line for its last
read. So when the kept read is an earlier pass, the last read's checksum is in
no line of the log, and counting the kept block as the last read counts the
kept checksum once too often and loses the last read. That is told from the
log alone: the kept checksum K, the `at most M reads agreed` of the limit line,
and how many printed passes read K. If they number M, the last read cannot be
K, since K would then have M + 1, so it is a read the log does not carry, and
it differs from K. Otherwise the last read is K, as on every build before
`.20`, where the count can never reach M. Found reading the 2026-10-06 run
(`docs/rig-2026-10-06-5704062/`), where it did not happen, and shown with
`tests/badsector.c`'s flip schedule, where it does.

WHAT IT DOES NOT DO. It does not say which read is right. That is a judgement
and it belongs downstream; the AccurateRip status beside each checksum is the
evidence, printed as the log states it. It reads cyanrip's logs only, found by
content (rig-check.py's `is_cyanrip_log`, imported rather than copied), so a
consumer's EAC-format export or addendum is not read and cannot supersede
anything here. A track the log has no block for (a killed or interrupted read)
is not a read and is not counted.

PREGAPS TOO, FROM 2026-10-21. Each log's `Gaps:` list names every track's
pregap, ripped or not. Over the whole filed record it found track 9's read as
94 frames in 200 logs of the reference disc and 95 in 36, and track 4's as 158
in 230 and none in 7, which no reading had counted
(`subchannel-pregap-varies`). After the checksums, each disc's pregaps are
compared across its logs, by the list's own words.

Exit status: 0 every track agrees, checksums and pregaps; 1 at least one
disagreement of either; 2 nothing to compare (no cyanrip log, or no track block
in any). 1 and 2 are different claims and stay apart.

Usage:
    python3 tools/cross-rip.py docs/rig-2026-09-24-df91ae7/rips
"""

import argparse
import collections
import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location("rigcheck", ROOT / "tools" / "rig-check.py")
_rc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_rc)
is_cyanrip_log = _rc.is_cyanrip_log

# Every wording: round 22 renamed `Track N ripped and encoded successfully!` to
# `Track N read successfully!` / `read with errors.`, round 36 renamed the first
# to `read with no error reported.`, and filed logs carry the older ones. A
# block DELIMITER over a format with a history, as in rig-check.py.
TRACK_BLOCK = re.compile(r"^Track (\d+) (?:ripped|read)\b.*$", re.M)
DISC_ID = re.compile(r"^DiscID:\s+(\S+)", re.M)
OFFSET = re.compile(r"^Offset:\s+(\S(?:.*\S)?)\s*$", re.M)
EAC_CRC = re.compile(r"^\s+EAC CRC32:\s+([0-9A-F]{8})\b(.*)$", re.M)
# `Accurip` to `.36`, `AccurateRip` from `.37` (our round 44 lap 3 S25); a
# filed log carries the first.
AR_LINE = re.compile(r"^\s+Accur(?:ip|ateRip) (v1|v2|450):\s+[0-9A-F]{8}(?: \((.*)\))?\s*$", re.M)
# Each pass of the `-Z` repeat loop prints the checksum of the whole-track read
# it just made, before the block of the track it belongs to. From `.19` that
# checksum IS the read's EAC CRC32 (round 29, `Print the repeat loop's checksum
# finalised`); before it, it was the value before the final XOR, so counting it
# would report a disagreement nobody caused. The banner decides which.
REPEAT = re.compile(r"^Repeating ripping \(\d+ out of \d+ matches for current "
                    r"checksum ([0-9A-F]{8})\)\s*$", re.M)
LIMIT = re.compile(r"^Done; \(repeat limit of \d+ reads? reached; at most "
                   r"(\d+) reads? agreed\)\s*$", re.M)
FORK_N = re.compile(r"^cyanrip \S*\+platterpus\.(\d+) \(platterpus-fork-g", re.M)
# Each log's `Gaps:` list names every track whose pregap the rip found, ripped
# or not, so it is where two rips of one disc can be compared for every track;
# a track block exists only for the tracks a log ripped.
GAPS_HEAD = re.compile(r"^Gaps:[ \t]*$", re.M)
GAP_FRAMES = re.compile(r"^    (\d+) frame pregap in track (\d+), ")
GAP_UNKNOWN = re.compile(r"^    pregap of track (\d+) (unknown \([^()]*\))\s*$")
# From .29 a search whose bounds stayed two frames apart names both, with a
# colon where the decided and unknown rows have none: a reader of those two
# alone read it as no row at all, so as `none` (Platterpus's round 38 lap 4
# S5, on their own readers of this row; ours had the same hole).
GAP_UNDECIDED = re.compile(r"^    pregap of track (\d+): (\d+ or \d+ frames \(undecided\))\s*$")
REPEAT_IS_EAC_FROM = 19


def ar_summary(block):
    """What the log says AccurateRip found for this read, in its own words."""
    parts = []
    for name, paren in AR_LINE.findall(block):
        if not paren:
            continue
        m = re.search(r"confidence (\d+)", paren)
        if paren.startswith("accurately ripped") and m:
            parts.append(f"{name} match, confidence {m.group(1)}")
        elif paren.startswith(("matches Accurip DB", "matches AccurateRip")) and m:
            parts.append(f"{name} match, confidence {m.group(1)}")
        elif paren.startswith("not found"):
            parts.append(f"{name} not found")
        else:
            parts.append(f"{name}: {paren}")
    return "; ".join(parts) if parts else "no AccurateRip result in the log"


def reads_in(path):
    """[(disc, offset, track, crc, suffix, ar)] for one log.

    A read whose checksum the log does not carry has crc None."""
    text = path.read_text(encoding="utf-8", errors="replace")
    disc = DISC_ID.search(text)
    off = OFFSET.search(text)
    disc = disc.group(1) if disc else "unknown disc"
    off = off.group(1) if off else "unknown offset"
    heads = list(TRACK_BLOCK.finditer(text))
    fork = FORK_N.search(text)
    loop_is_eac = bool(fork) and int(fork.group(1)) >= REPEAT_IS_EAC_FROM
    out = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        block = text[h.end():end]
        crc = EAC_CRC.search(block)
        if not crc:
            continue
        tr = int(h.group(1))
        kept = (disc, off, tr, crc.group(1), crc.group(2).strip(), ar_summary(block))
        # The loop's earlier passes for this track sit between the previous
        # block and this one's header. The last pass is normally the kept read,
        # counted once as the block, and a converged loop prints it as `Done;
        # (...)`, not as `Repeating ripping`, so nothing is counted twice.
        # AccurateRip is run on the kept read alone.
        if not loop_is_eac:
            out.append(kept)
            continue
        start = heads[i - 1].end() if i else 0
        passes = [m.group(1) for m in REPEAT.finditer(text, start, h.start())]
        limit = LIMIT.search(text, start, h.start())
        unrecorded = limit and passes.count(crc.group(1)) == int(limit.group(1))
        if unrecorded:
            # The kept read is one of the printed passes, so it stands for one
            # of them rather than adding a read, and the last read is counted
            # with no checksum. See the module docstring.
            passes.remove(crc.group(1))
            out.append(kept[:4] + (kept[4] + " (the kept read: a pass printed "
                       "above, not the last read)",) + kept[5:])
            out.append((disc, off, tr, None, "", ""))
        else:
            out.append(kept)
        for p in passes:
            out.append((disc, off, tr, p, "(an earlier pass of the repeat loop)",
                        "no AccurateRip result: only the kept read is looked up"))
    return out


def pregaps_in(path):
    """(disc, {track: pregap}) from a log's `Gaps:` list, or None without one.

    The value is the list's own words: `N frames`, `A or B frames
    (undecided)`, or `unknown (reason)`. A
    track the list does not name had no pregap found, or none signalled, and
    reads as `none`; which tracks the disc has is the union of what its logs
    name. Track numbers are the list's, which a `-p` that splits a pregap off
    as a track of its own renumbers; no rig run has passed one."""
    text = path.read_text(encoding="utf-8", errors="replace")
    head = GAPS_HEAD.search(text)
    if not head:
        return None
    disc = DISC_ID.search(text)
    disc = disc.group(1) if disc else "unknown disc"
    gaps = {}
    for line in text[head.end():].lstrip("\n").split("\n"):
        if not line.startswith("    "):
            break
        m = GAP_FRAMES.match(line)
        if m:
            gaps[int(m.group(2))] = f"{m.group(1)} frames"
            continue
        m = GAP_UNKNOWN.match(line)
        if m:
            gaps[int(m.group(1))] = m.group(2)
            continue
        m = GAP_UNDECIDED.match(line)
        if m:
            gaps[int(m.group(1))] = m.group(2)
    return disc, gaps


def compare_pregaps(files):
    """Print each disc's pregaps across its logs; the number that disagree."""
    by_disc = collections.defaultdict(list)
    for f in files:
        got = pregaps_in(f)
        if got:
            by_disc[got[0]].append((f, got[1]))
    if not by_disc:
        return 0
    disagree = 0
    print("\npregaps, from each log's Gaps: list:")
    for disc, logs in sorted(by_disc.items()):
        tracks = sorted({tr for _, gaps in logs for tr in gaps})
        print(f"disc {disc}: {len(logs)} log(s) with a Gaps: list, "
              f"{len(tracks)} track(s) named in one")
        if len(logs) == 1:
            print("  1 log, nothing to compare it with")
            continue
        for tr in tracks:
            by_value = collections.defaultdict(list)
            for f, gaps in logs:
                by_value[gaps.get(tr, "none")].append(f)
            if len(by_value) == 1:
                print(f"  track {tr}: {next(iter(by_value))} in all {len(logs)}  agree")
                continue
            disagree += 1
            print(f"  track {tr}: " + ", ".join(
                f"{v} in {len(fs)}" for v, fs in
                sorted(by_value.items(), key=lambda kv: -len(kv[1]))) + "  DISAGREE")
            for v, fs in sorted(by_value.items(), key=lambda kv: -len(kv[1]))[1:]:
                print(f"      {v}  x{len(fs)}  {', '.join(sorted(f.name for f in fs))}")
    if disagree:
        print(f"\n{disagree} track(s) whose pregap the logs of one disc give "
              "differently. Which is right is not decided here.")
    return disagree


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", type=pathlib.Path,
                    help="directories to search, or log files")
    args = ap.parse_args()

    files = []
    for p in args.paths:
        cands = sorted(p.rglob("*")) if p.is_dir() else [p]
        files += [c for c in cands if c.is_file() and is_cyanrip_log(c)]
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    logs_per_group = collections.defaultdict(set)
    for f in files:
        for disc, off, tr, crc, suffix, ar in reads_in(f):
            groups[(disc, off)][tr].append((crc, suffix, ar, f))
            logs_per_group[(disc, off)].add(f)

    if not groups:
        print(f"nothing to compare: {len(files)} cyanrip log(s) found, "
              "and none has a track block with an EAC CRC32")
        return 2

    disagree = once = 0
    for (disc, off), tracks in sorted(groups.items()):
        print(f"disc {disc} at offset {off}: {len(logs_per_group[(disc, off)])} "
              f"log(s), {len(tracks)} track(s) read at least once")
        for tr in sorted(tracks):
            reads = tracks[tr]
            by_crc = collections.defaultdict(list)
            missing = []
            for crc, suffix, ar, f in reads:
                if crc is None:
                    missing.append(f)
                else:
                    by_crc[crc].append((f, suffix, ar))
            # One read agrees with nothing: saying `agree` over it is a check
            # satisfied by finding nothing. On 2026-10-04 track 12 was `1
            # read(s) ... agree` here while the filed second-pass output shows
            # it read six ways.
            if len(reads) == 1:
                once += 1
                print(f"  track {tr}: 1 read, nothing to compare it with")
                continue
            # A read the log does not carry differs from the kept read, so its
            # track disagrees whatever the printed reads say.
            state = "agree" if len(by_crc) == 1 and not missing else "DISAGREE"
            disagree += state == "DISAGREE"
            print(f"  track {tr}: {len(reads)} read(s), {len(by_crc)} distinct "
                  f"EAC CRC32"
                  + (f" in the log and {len(missing)} read(s) whose checksum it "
                     f"does not carry" if missing else "")
                  + f"  {state}")
            if state == "agree":
                continue
            for crc, rs in sorted(by_crc.items(), key=lambda kv: -len(kv[1])):
                ars = sorted({ar for _, _, ar in rs})
                names = ", ".join(sorted(f"{f.name}{' ' + s if s else ''}"
                                         for f, s, _ in rs))
                print(f"      {crc}  x{len(rs)}  [{' | '.join(ars)}]  {names}")
            if missing:
                print(f"      (not in the log)  x{len(missing)}  [the last read of "
                      f"a repeat loop that kept an earlier one; it differs from "
                      f"the kept read]  {', '.join(sorted(f.name for f in missing))}")
    if disagree:
        print(f"\n{disagree} track(s) read with more than one checksum. Which read "
              "is right is not decided here; the AccurateRip result beside each "
              "is the log's own.")
    else:
        print("\nevery track that was read more than once was read the same way"
              + (f"; {once} track(s) were read once, which nothing here can "
                 f"compare" if once else ""))
    pregaps_disagree = compare_pregaps(files)
    return 1 if disagree or pregaps_disagree else 0


if __name__ == "__main__":
    sys.exit(main())
