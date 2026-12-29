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

"""Print what a filed rig session shows, so a reading starts from the record.

WHY. Every filed run was read the same way, by hand: a grep per question,
rebuilt each time from the last README. The 2026-10-13 reading took some forty
commands to answer questions every reading asks -- did each log sign, who
called it, what the tallies say, which tracks hit the repeat limit and whether
the read kept was the last, whether any pregap search failed, whether each
log's `--diagnostics` record reached the bundle, what `-f` and the cache probe
printed, and whether the script's non-pass steps changed since the last run.

THIS JUDGES NOTHING. It prints what the files say, each line beside the file
it came from, and leaves the reading -- what is a defect, and whose -- to
whoever writes the README. A summary that drew conclusions would be a second
author of the reading, and one nobody reviews.

Usage:
    tools/read-run.py docs/rig-2026-10-13-200530e
    tools/read-run.py docs/rig-2026-10-13-200530e --cyanrip build/src/cyanrip
"""

import argparse
import datetime
import collections
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import evidence  # noqa: E402
import cyanrip_logs  # noqa: E402

BANNER = re.compile(r"^cyanrip \S+ \(")
NOT_PASS = ("fail", "error", "skipped", "blocked", "unreachable", "info")
# The strings the program prints, from its source: a Done; line at the repeat
# limit (src/cyanrip_main.c, "repeat limit of %i read%s reached"), the clause
# naming a last read that was not kept ("last read %08X, not kept"), a
# pregap whose search failed ("pregap of track %i unknown (%s)"), and, from
# .29, one whose bounds stayed two frames apart ("pregap of track %i: %i or %i
# frames (undecided)"), which a reader of the other two took for no row.
DONE_RE = re.compile(r"^Done; \((.*)\)$")
REPEAT_RE = re.compile(r"^Repeating ripping \((\d+) out of (\d+) matches for "
                       r"current checksum ([0-9A-F]{8})\)$")
TRACK_RE = re.compile(r"^Track (\d+) (read with no error reported\.|"
                      r"read successfully!|read with errors\.|.*)$")
GAP_RE = re.compile(r"^\s+(\d+) frame pregap in track (\d+)")
UNKNOWN_GAP_RE = re.compile(r"^\s+pregap of track (\d+) unknown \((.*)\)$")
UNDECIDED_GAP_RE = re.compile(r"^\s+pregap of track (\d+): (\d+ or \d+) frames "
                              r"\(undecided\)$")
DIAG_RE = re.compile(r"(?:^|\s)(?:--diagnostics|-j) (\S+)")
# .39's per-track stop: a track named before any whole read finished.
WHOLE_STOP_RE = re.compile(r"^Track (\d+) not read whole: stopped on request")
TALLY_RE = re.compile(r"^(Tracks ripped accurately|Tracks matched on one frame "
                      r"only|Tracks ripped partially accurately): (.*)$")
FOOTER = ("Ripping errors:", "Read stalls:", "Rip completed:", "Consumer:",
          "Handshake:", "Tracks to rip:")
TRANSCRIPT_RE = re.compile(r"^\s*(?:Drive offset of|Cache probe:|cd-paranoia -A:)")


LOG_DIRS = ("album", "rips")


def logs_in(run):
    """Every cyanrip log filed under album/ (or rips/, the layout before
    2026-09-27): a file whose first line is the banner. A securing pass's log
    is kept under another suffix and is a log all the same; an
    EAC-compatible rendering is not ours."""
    out = []
    for p in sorted(q for d in LOG_DIRS for q in (run / d).rglob("*")):
        if not p.is_file() or "(EAC-compatible)" in p.name:
            continue
        try:
            with p.open(encoding="utf-8") as fh:
                first = fh.readline()
        except (UnicodeDecodeError, OSError):
            continue
        if BANNER.match(first):
            out.append(p)
    return out


def sectioned_in(run):
    """[(file, section, sections, log)] for each cyanrip log kept as one
    section of a file under album/ or rips/, as Platterpus keeps a chase
    re-read's in `<album>.platterpus-verified-read.txt`, split by
    cyanrip_logs. Until 2026-12-16 this read only files that open with the
    banner, and the 105 chase re-reads of 2026-12-14 were left out."""
    out = []
    for p in sorted(q for d in LOG_DIRS for q in (run / d).rglob("*")):
        if not p.is_file() or "(EAC-compatible)" in p.name:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        out += [(p, k, n, log) for k, n, log in cyanrip_logs.logs(text) if n]
    return out


def short(run, p):
    rel = p.relative_to(run)
    name = rel.parts[1] if len(rel.parts) > 2 else p.stem
    kind = "securing pass" if "securing-pass" in p.name else "log"
    return f"{name[:44]} [{kind}]"


# Where a session keeps the script's own run folder: `session/run/` in the
# rig harness's bundle, `scriptrun/` in the bundle Platterpus's app writes for
# an in-app `--run-script` run (round 42's Full runs, 2026-11-23 and 24).
RUN_DIRS = ("session/run", "scriptrun")


def run_file(run, name):
    """The first of RUN_DIRS holding `name` in `run`, or None."""
    for d in RUN_DIRS:
        p = run / d / name
        if p.exists():
            return p
    return None


def report(run):
    p = run_file(run, "report.json")
    if p is None:
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def non_pass(rep):
    return sorted((int(s.get("line_no") or 0), s.get("source", ""),
                   s.get("outcome", ""))
                  for s in rep.get("steps", [])
                  if s.get("outcome") in NOT_PASS)


def previous_run(run):
    runs = sorted(d for d in run.parent.glob("rig-*")
                  if d.is_dir() and run_file(d, "report.json") is not None)
    earlier = [d for d in runs if d.name < run.name]
    return earlier[-1] if earlier else None


def read_log(p):
    return read_text_log(p.read_text(encoding="utf-8", errors="replace"))


def read_text_log(text):
    lines = text.splitlines()
    info = {"invoked": "", "footer": {}, "tallies": {}, "gaps": [],
            "unknown": [], "undecided": [], "none_signalled": False,
            "limits": [], "stops": [], "recordable": None, "discid": None,
            "secure": collections.Counter()}
    reps, in_gaps = [], False
    for ln in lines:
        if ln.startswith("Invoked as:"):
            info["invoked"] = ln
        for f in FOOTER:
            if ln.startswith(f):
                info["footer"].setdefault(f, ln[len(f):].strip())
        m = TALLY_RE.match(ln)
        if m:
            info["tallies"][m.group(1)] = m.group(2)
        if ln.startswith("Gaps:"):
            in_gaps = True
            continue
        if in_gaps:
            m, u = GAP_RE.match(ln), UNKNOWN_GAP_RE.match(ln)
            d = UNDECIDED_GAP_RE.match(ln)
            if m:
                info["gaps"].append((int(m.group(2)), int(m.group(1))))
            elif u:
                info["unknown"].append((int(u.group(1)), u.group(2)))
            elif d:
                info["undecided"].append((int(d.group(1)), d.group(2)))
            elif ln.strip() == "None signalled":
                info["none_signalled"] = True
            elif not ln.strip() or not ln.startswith(" "):
                in_gaps = False
        m = REPEAT_RE.match(ln)
        if m:
            reps.append(m.group(3))
        if ln.startswith("Recordable:") and info["recordable"] is None:
            info["recordable"] = ln[len("Recordable:"):].strip()
        if ln.startswith("DiscID:") and info["discid"] is None:
            info["discid"] = ln[len("DiscID:"):].strip()
        m = DONE_RE.match(ln)
        if m:
            done, reps_here, reps = m.group(1), reps, []
            if "repeat limit" in done:
                info["limits"].append({"done": done, "reads": reps_here,
                                       "track": None})
            if done.startswith("stopped on request"):
                info["stops"].append({"line": f"Done; ({done})", "track": None})
        w = WHOLE_STOP_RE.match(ln)
        if w:
            info["stops"].append({"line": ln.strip(), "track": int(w.group(1))})
        m = TRACK_RE.match(ln)
        if m and info["limits"] and info["limits"][-1]["track"] is None:
            info["limits"][-1]["track"] = int(m.group(1))
            info["limits"][-1]["outcome"] = m.group(2)
        if m and not w and info["stops"] and info["stops"][-1]["track"] is None:
            info["stops"][-1]["track"] = int(m.group(1))
        s = re.match(r"^\s+Secure re-read:\s+(.*)$", ln)
        if s:
            info["secure"][s.group(1)] += 1
    return info


def head(t):
    print(f"\n{'=' * 68}\n{t}\n{'=' * 68}")


def records_without_logs(run, logs, infos, sinfos=()):
    """US-75: the other direction, each filed record no log names. Found by
    hand on 2026-12-16 (docs/rig-2026-12-14-6366c07/, point 12): the `-I`
    runs, which write no log, and three of the overwrite test's rips. A
    record a log names under a securing pass's kept name counts as named,
    and one a sectioned log names under a chase re-read's,
    `<name>-chase-tNN.json`. The first reading listed the 105 chase re-reads
    here too, as records with no log, which they were not: their logs are
    sections (sectioned_in), which this did not read then."""
    head("RECORDS -- each filed record that no log names")
    d = run / "ripperdiagnostics"
    if not d.is_dir():
        print("  no ripperdiagnostics/ filed")
        return
    named, by_section = set(), set()
    for invoked, into in ([(infos[p]["invoked"], named) for p in logs]
                          + [(i["invoked"], by_section) for i in sinfos]):
        m = DIAG_RE.search(invoked)
        if m:
            into.add(pathlib.PurePosixPath(m.group(1)).name)
    kinds, other = {"an -I run, which writes no log": 0}, []
    for p in sorted(d.glob("*.json")):
        base = re.sub(r"-securingpass\d*(?=\.json$)", "", p.name)
        chase = re.sub(r"-chase-t\d+(?=\.json$)", "", p.name)
        if p.name in named or base in named or p.name in by_section \
                or chase in by_section:
            continue
        try:
            inv = json.loads(p.read_text(encoding="utf-8")).get("invocation") or ""
        except (OSError, ValueError):
            inv = ""
        if re.search(r"(?:^|\s)-I(?:\s|$)", inv):
            kinds["an -I run, which writes no log"] += 1
        else:
            other.append(p.name)
    for k, n in kinds.items():
        print(f"  {n} record(s), each {k}")
    for name in other:
        print(f"  NO LOG: {name}")
    print(f"  {len(other)} other record(s) with no log here")


KERNEL_RESET = re.compile(r"^(\S+)\s+ata\d+: hard resetting link")
KERNEL_CDB = re.compile(r"Read cd be ((?:[0-9a-f]{2} ){9}[0-9a-f]{2})")


def link_resets(run):
    """US-75 and HW-24: each link reset the kernel logged, laid against the
    record that refused a read of that sector at that second. Done by hand
    for every reset from 2026-12-12 on; the record times refused C2 reads
    (`c2_refusals`) and failed reads (`failed_reads`) from `.38`. A run takes
    several of these logs, each from its own start to the moment it is taken;
    the Full acceptance run ends on `fullrun`, and a run with none by that name
    is read from all it has, each reset once (2026-12-28: Platterpus's
    round48short.txt names its one `shortgaps`)."""
    head("KERNEL -- each link reset against the read the record refused")
    k = sorted(run.glob("session/run/kernel*full*.txt")) \
        or sorted(run.glob("session/run/kernel*.txt"))
    if not k:
        print("  no session/run/kernel*.txt, so nothing to lay")
        return
    resets = []
    for f in k:
        cdb = None
        for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = KERNEL_CDB.search(ln)
            if m:
                b = m.group(1).split()
                # the bytes after the opcode BEh: 1-4 the LBA, 5-7 the length
                # in sectors, 8 the CDB's byte 9 (12h asks for C2 pointers)
                cdb = (int("".join(b[1:5]), 16), int("".join(b[5:8]), 16), b[8])
            m = KERNEL_RESET.match(ln)
            if m:
                if (m.group(1), cdb) not in resets:
                    resets.append((m.group(1), cdb))
                cdb = None
    print(f"  read {', '.join(f.relative_to(run).as_posix() for f in k)}")
    if not resets:
        print("  no link reset")
        return
    refused = []
    for p in sorted((run / "ripperdiagnostics").glob("*.json")):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for t in ((r.get("rip") or {}).get("track_state") or []):
            for kind in ("c2_refusals", "failed_reads"):
                for x in t.get(kind) or []:
                    if isinstance(x, dict) and x.get("utc") and x.get("lsn") is not None:
                        refused.append((p.name, kind, x["lsn"], x.get("sectors") or 1, x["utc"]))
    for when, c in resets:
        at = stamp(when)
        what = (f"READ CD of {c[1]} sector(s) at LBA {c[0]}, byte 9 = {c[2]}h"
                if c else "no READ CD command before it")
        tied = [r for r in refused if c and at and r[2] <= c[0] < r[2] + r[3]
                and stamp(r[4]) and abs((stamp(r[4]) - at).total_seconds()) <= 3]
        if tied:
            n, kind, lsn, _, utc = tied[0]
            print(f"  TIED:     {when}: {what}; {n} {kind} LSN {lsn} at {utc}")
        else:
            print(f"  NOT TIED: {when}: {what}; no record refused that sector "
                  f"within 3 s")


def speed_cap(answer):
    """The fastest end a GET PERFORMANCE answer gives, in x, or None."""
    ends = [d.get("end_kb_per_s") for d in (answer or {}).get("descriptors") or []
            if isinstance(d, dict)]
    ends = [e for e in ends if isinstance(e, (int, float))]
    return round(max(ends) / 176.4, 1) if ends else None


def speed_caps(run):
    """HW-25: the drive's read-speed cap at each record's open and at its exit,
    which `.38`'s record is the first to hold. Platterpus's compare-drive-speed
    lays one record's open against the next's, so a cap that moves inside one
    run shows there as a change between two, across whatever came between. So
    2026-12-14's and 2026-12-18's went by, each read as moving across a tray
    cycle, until 2026-12-23's was read record by record."""
    head("SPEED CAP -- each record's GET PERFORMANCE, at its open and at its exit")
    seen = []
    for p in sorted((run / "ripperdiagnostics").glob("*.json")):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
            d = r.get("drive_declared") or {}
            at_open = speed_cap(d.get("read_performance"))
            at_exit = speed_cap((d.get("declared_at_exit") or {}).get("read_performance"))
            when = r.get("drive_opened_at") or r.get("started_at") or ""
            power = ((d.get("power_state") or {}).get("at_open") or {}).get("status")
            probe = bool(re.search(r"\s-I(?:\s|$)", str(r.get("invocation") or "")))
            # With the tray open the drive answers for no disc: 22,160 kB/s on
            # 2026-12-28, which this printed as a cap of 125.6x
            gone = any(STOP_LINE_RE.match(ln) for m in r.get("messages") or []
                       for ln in str(m).splitlines())
        except (OSError, ValueError, AttributeError):
            continue
        if gone and at_open is not None:
            print(f"  NO DISC AT EXIT: {p.name}: its disc was gone by then, so what the "
                  "drive answered is not a CD's speed and is left out")
            at_exit = None
        if at_open is not None:
            seen.append((when, p.name, at_open, at_exit, power, probe))
    if not seen:
        print("  no record holds a GET PERFORMANCE answer")
        return
    seen.sort()
    for (o, e), n in sorted(collections.Counter((r[2], r[3]) for r in seen).items(),
                            key=lambda kv: -kv[1]):
        print(f"  {n} record(s): {o}x at open, "
              + (f"{e}x at exit" if e is not None else "not read at exit"))
    for k, (when, name, o, e, power, probe) in enumerate(seen):
        if e is not None and e != o:
            print(f"  MOVED INSIDE ONE RUN: {name}, opened {when}: {o}x at open, "
                  f"{e}x at exit; {'an -I run' if probe else 'a rip'}, the drive "
                  f"{power or 'not asked its power state'} at open")
        before = seen[k - 1] if k else None
        if before and before[3] is not None and before[3] != o:
            print(f"  MOVED BETWEEN TWO: {before[3]}x at {before[1]}'s exit, {o}x at "
                  f"{name}'s open, {when}")


# A raw P-W re-read's row: `track 9: raw P-W of LSN A[ to B]: ...` in the
# `Pregap re-reads:` block (.40 on, `-I`'s too), and before that only in a
# ripped track's block, as `Pregap re-read: raw P-W of LSN A: ...`
# (src/cyanrip_log.c, cyanrip_log_pregap_searches() and print_offsets()).
RAWPW_RE = re.compile(r"^\s+(?:track (\d+)|Pregap re-read): (raw P-W of LSN (-?\d+)"
                      r"(?: to (-?\d+))?): (.*)$")
SEARCH_RE = re.compile(r"^\s+track \d+: \d+ sectors asked;")
STOP_LINE_RE = re.compile(r"^(Drive media changed, stopping!|Drive answered a read "
                          r"with no disc present.*)$")


def records(run):
    """Each --diagnostics record of the run, as (when it opened the drive, name,
    record, the lines it logged), in that order. A record holds what
    cyanrip_log() printed, so an `-I` run's words are read here too, which
    writes no log."""
    out = []
    for p in sorted((run / "ripperdiagnostics").glob("*.json")):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
            said = (r.get("messages") or []) + (r.get("messages_tail") or [])
            when = r.get("drive_opened_at") or r.get("started_at") or ""
        except (OSError, ValueError, AttributeError, TypeError):
            continue
        out.append((when, p.name, r, "\n".join(map(str, said)).splitlines()))
    return sorted(out, key=lambda x: x[:2])


def pregap_rereads(run):
    """HW-33: every raw P-W re-read of a pregap, by disc and by the stretch it
    read, and every pregap a search could not place. Each run's read-speed cap
    stands beside it: the CD-R whose two sectors were left undecided twice had
    the drive declaring 40x both times, and one read of it on file is at 14x
    (2026-12-28), so a run that never shows them says little if it read at 14x."""
    head("PREGAP RE-READS -- each raw P-W re-read, from the records")
    discs = collections.defaultdict(lambda: {"caps": collections.Counter(),
                                             "one": collections.defaultdict(collections.Counter),
                                             "named": []})
    for when, name, r, said in records(run):
        if not any(SEARCH_RE.match(ln) for ln in said):
            continue
        disc = next((ln[len("DiscID:"):].strip() for ln in said
                     if ln.startswith("DiscID:")), "with no DiscID line")
        cap = speed_cap((r.get("drive_declared") or {}).get("read_performance"))
        cap = f"{cap}x" if cap is not None else "no cap read"
        d = discs[disc]
        d["caps"][cap] += 1
        # A ripped track's block repeats the row of the list above it
        seen = set()
        for ln in said:
            m, u = RAWPW_RE.match(ln), UNKNOWN_GAP_RE.match(ln)
            if m and (m.group(2), m.group(5)) not in seen:
                seen.add((m.group(2), m.group(5)))
                if m.group(4):
                    d["named"].append(f"MORE THAN ONE SECTOR: {name}, opened {when}, "
                                      f"{cap}: {ln.strip()}")
                else:
                    how = re.sub(r"\d+", "N", m.group(5).rpartition("; ")[2])
                    d["one"][m.group(2)][how] += 1
            elif u:
                d["named"].append(f"NOT PLACED: {name}, opened {when}, {cap}: {ln.strip()}")
    if not discs:
        print("  no record holds a pregap search")
    for disc, d in sorted(discs.items()):
        print(f"  disc {disc}: {sum(d['caps'].values())} run(s) searched its pregaps, the "
              "drive's cap at open "
              + ", ".join(f"{c} in {n}" for c, n in sorted(d["caps"].items())))
        for what, how in sorted(d["one"].items()):
            print(f"    {what}, in {sum(how.values())} run(s): "
                  + "; ".join(f"{n} x {h}" for h, n in how.most_common()))
        for ln in d["named"]:
            print(f"    {ln}")
        if not any(ln.startswith("MORE") for ln in d["named"]):
            print("    no re-read of more than one sector")


def disc_lost(run):
    """HW-34: each run that ended because the disc was not there, with the
    reads the drive refused before it stopped, and what `Lock at exit:` said
    across the run. `.40` took 490 refused reads and 65 s to stop on
    2026-12-26, in our owner's button test; `.41` is to stop at the first."""
    head("DISC LOST -- each run stopped because the disc was not there, from the records")
    locks, found = collections.Counter(), 0
    for when, name, r, said in records(run):
        lock = next((ln[len("Lock at exit:"):].strip() for ln in said
                     if ln.startswith("Lock at exit:")), None)
        locks[lock] += 1
        stops = [ln.strip() for ln in said if STOP_LINE_RE.match(ln)]
        if not stops and not (lock or "").startswith("NOT held"):
            continue
        found += 1
        print(f"  {name}, opened {when}, exit {r.get('exit_code')}: "
              + ("; ".join(stops) or "no line says why it stopped"))
        print(f"    Lock at exit: {lock or 'not printed'}")
        reads = [(t.get("failed_reads") or [], t.get("failed_reads_dropped") or 0)
                 for t in (r.get("rip") or {}).get("track_state") or []]
        kept = [x for some, _ in reads for x in some if isinstance(x, dict)]
        times = [x["utc"] for x in kept if x.get("utc")]
        print(f"    {len(kept) + sum(n for _, n in reads)} failed read(s) recorded"
              + (f", the first at {min(times)}, the last one kept at {max(times)}"
                 if times else ""))
    if not found:
        print("  none")
    for lock, n in locks.most_common():
        print(f"  {n} record(s): Lock at exit: {lock or 'not printed'}")


def filled_in(run):
    """HW-37: each track with a frame that paranoia gave no audio for, by disc,
    with the track's checksum beside it, so that two rips of it can be
    compared: a frame filled in was read once or twice and verified by
    nothing. `.43` is the first build whose record has the field."""
    head("FILLED IN -- frames read without paranoia, by disc and track, from the records")
    tracks, have = collections.defaultdict(list), 0
    for when, name, r, said in records(run):
        state = (r.get("rip") or {}).get("track_state") or []
        have += any("filled_in_frames" in t for t in state)
        disc = next((ln[len("DiscID:"):].strip() for ln in said
                     if ln.startswith("DiscID:")), "with no DiscID line")
        for t in state:
            n = t.get("filled_in_frames") or {}
            if n.get("frames"):
                tracks[(disc, t.get("number"))].append(
                    (name, when, n["frames"], n.get("not_filled"), t.get("eac_crc")))
    for (disc, number), found in sorted(tracks.items(), key=lambda x: (x[0][0], x[0][1] or 0)):
        print(f"  disc {disc}, track {number}: in {len(found)} rip(s), "
              f"{len({x[4] for x in found if x[4]})} different checksum(s)")
        for name, when, frames, left, crc in found:
            print(f"    {name}, opened {when}: {frames} frame(s), {left} not filled, "
                  f"EAC CRC32 {crc or 'not worked out'}")
    if not tracks:
        print("  none" if have else "  no record has the field, which `.43` is the first to write")
    else:
        print(f"  {have} record(s) have the field")


def exit_speeds(run):
    """HW-35: what each run said it asked the drive for as it ended, `.42`'s
    line, printed by a rip with -S. Whether the drive then reads at its own best
    is SPEED CAP's to show, by the run after it."""
    head("SPEED AT EXIT -- what each run with -S said, from the records")
    said_so = collections.Counter(
        ln[len("Speed at exit:"):].strip()
        for _, _, _, said in records(run) for ln in said if ln.startswith("Speed at exit:"))
    for what, n in said_so.most_common():
        print(f"  {n} record(s): {what}")
    if not said_so:
        print("  none")


def stamp(s):
    """An ISO time with its zone, as a datetime; None if it is not one."""
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run", help="a filed session, docs/rig-...")
    ap.add_argument("--cyanrip", help="a cyanrip binary, to check every log "
                                      "with -Y")
    args = ap.parse_args()
    run = pathlib.Path(args.run)
    # A FILED SESSION MAY BE ON THE EVIDENCE BRANCH (HR-2), with only its
    # README in this checkout. It is then read from an overlay where the
    # session, and every earlier session's report.json the comparison below
    # reads, are at their own paths, read through tools/evidence.py.
    overlay_dir = None
    try:
        rel = run.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        rel = None
    if rel and evidence.run_folder(rel + "/x") == rel:
        store = evidence.Store(ROOT)
        need = [p for p in store.files(rel) if not store.in_tree(p)]
        need += [f"{f}/{d}/report.json" for f in store.folders()
                 for d in RUN_DIRS
                 if f"{f}/{d}/report.json" in store.rows
                 and not store.in_tree(f"{f}/{d}/report.json")]
        if need:
            import tempfile
            overlay_dir = tempfile.TemporaryDirectory(prefix="read-run-")
            try:
                evidence.overlay(store, set(need), overlay_dir.name)
            except evidence.NotFetched as e:
                print(f"{rel} is on the evidence branch and not fetched here: "
                      f"{e}", file=sys.stderr)
                return evidence.UNPROBED
            run = pathlib.Path(overlay_dir.name) / rel
    if not any((run / d).is_dir() for d in LOG_DIRS):
        print(f"{run} has neither album/ nor rips/: not a filed session",
              file=sys.stderr)
        return 2

    # ---- the script's verdict, and what changed since the last run -------
    head("VERDICT -- the script's report.json, under " + " or ".join(f"{d}/" for d in RUN_DIRS))
    rep = report(run)
    if rep is None:
        print("  no readable report.json: the script's verdict is unknown")
    else:
        for k in ("started_at", "run_size", "ok", "counts_as_evidence", "counts"):
            print(f"  {k}: {rep.get(k)}")
        steps = non_pass(rep)
        for s in steps:
            print(f"  L{s[0]:<5} {s[2]:12} {s[1]}")
        prev = previous_run(run)
        if prev is not None:
            before = non_pass(report(prev) or {})
            if before == steps:
                print(f"  the same {len(steps)} non-pass step(s) as {prev.name}")
            else:
                print(f"  DIFFERS from {prev.name}: "
                      f"new {sorted(set(steps) - set(before))}, "
                      f"gone {sorted(set(before) - set(steps))}")

    # ---- every log ------------------------------------------------------
    logs = logs_in(run)
    infos = {p: read_log(p) for p in logs}
    head(f"LOGS -- {len(logs)} cyanrip log(s) under album/ or rips/")
    banners = collections.Counter(p.read_text(encoding="utf-8").splitlines()[0]
                                  for p in logs)
    for b, n in banners.items():
        print(f"  {n} x {b}")
    for p in logs:
        i = infos[p]
        print(f"\n  {short(run, p)}")
        flags = " ".join(m.group(0).strip() for m in re.finditer(
            r" -(?:Z|l|r|f|s|P) \S+| -[HWE](?= )|--cache-probe|-x(?= )",
            i["invoked"]))
        print(f"    flags:      {flags or '(none of -Z -l -r -f -s -P -H -W -E)'}")
        for f in FOOTER:
            if f in i["footer"]:
                print(f"    {f:15} {i['footer'][f][:110]}")
        for k, v in i["tallies"].items():
            print(f"    {k}: {v}")
        if i["secure"]:
            print("    secure re-read: " + "; ".join(
                f"{n} x {s}" for s, n in sorted(i["secure"].items())))
        if args.cyanrip:
            try:
                # 60 s: -Y (--verify-log) checks one log's checksum and exits.
                r = subprocess.run([args.cyanrip, "-Y", str(p)],
                                   capture_output=True, text=True,
                                   encoding="utf-8", timeout=60)
                said = ("verifies" if r.returncode == 0
                        else f"DOES NOT VERIFY (exit {r.returncode})")
            except OSError as e:
                # Not run is not the same claim as not verified.
                said = f"not run ({e.strerror}: {args.cyanrip})"
            print(f"    -Y:         {said}")

    # ---- every log kept as a section of a file ---------------------------
    sections = sectioned_in(run)
    sinfos = [read_text_log(log) for _, _, _, log in sections]
    files = sorted({f for f, *_ in sections})
    head(f"SECTIONED LOGS -- {len(sections)} cyanrip log(s) kept as sections "
         f"of {len(files)} file(s)")
    for f in files:
        mine = [(n, log, i) for (g, _, n, log), i in zip(sections, sinfos)
                if g == f]
        signed = sum(1 for _, log, _ in mine
                     if re.search(r"^Log FUN512: \S+$", log, re.M))
        print(f"\n  {str(f.relative_to(run))[-90:]}")
        print(f"    {len(mine)} log(s) in its {mine[0][0]} section(s), "
              f"{signed} signed")
        ends = collections.Counter(i["footer"].get("Rip completed:", "(no footer)")
                                   for _, _, i in mine)
        for e, c in sorted(ends.items()):
            print(f"    {c} x Rip completed:  {e[:90]}")
        if args.cyanrip:
            import tempfile
            ok, said = 0, collections.Counter()
            for _, log, _ in mine:
                with tempfile.NamedTemporaryFile("wb", suffix=".log") as t:
                    t.write(log.encode("utf-8"))
                    t.flush()
                    try:
                        r = subprocess.run([args.cyanrip, "-Y", t.name],
                                           capture_output=True, timeout=60)
                        ok += r.returncode == 0
                        if r.returncode:
                            said[f"exit {r.returncode}"] += 1
                    except OSError as e:
                        said[f"not run ({e.strerror})"] += 1
            print(f"    -Y:         {ok} of {len(mine)} verify"
                  + "".join(f"; {c} x {k}" for k, c in sorted(said.items())))

    # ---- the repeat limit -----------------------------------------------
    head("REPEAT LIMIT -- every Done; line that names it")
    any_limit = False
    for p in logs:
        for lim in infos[p]["limits"]:
            any_limit = True
            reads = lim["reads"]
            print(f"  {short(run, p)}, track {lim['track']}: "
                  f"{lim.get('outcome', '?')}")
            print(f"    Done; ({lim['done']})")
            print(f"    checksums before the last read: {' '.join(reads) or 'none'}"
                  f" ({len(set(reads))} distinct of {len(reads)})")
            print(f"    clause naming a last read not kept: "
                  f"{'PRINTED' if 'last read' in lim['done'] else 'not printed'}")
    if not any_limit:
        print("  no read hit the repeat limit")

    # ---- the per-track stop (.39, US-76) --------------------------------
    # Round 46's Z18 stops one track of the damaged disc through
    # --stop-track-file. A log says so on its Done; line or on "Track N not
    # read whole", and its record on stopped_on_request and stopped_read;
    # both are listed, from each side, so a stop one of them misses shows.
    head("STOPS -- each track --stop-track-file stopped, in the logs and the records")
    # Every filed JSON outside the session's own files, by name: a record is
    # found by the name its log's --diagnostics gives, whatever that name is.
    records = {q.name: q for q in run.rglob("*.json")
               if "session" not in q.relative_to(run).parts}
    asked = [p for p in logs if "--stop-track-file" in infos[p]["invoked"]]
    log_stops = [(p, st) for p in logs for st in infos[p]["stops"]]
    for p, st in log_stops:
        print(f"  {short(run, p)}, track {st['track']}: {st['line']}")
    rec_stops = []
    for name, q in sorted(records.items()):
        try:
            rec = json.loads(q.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for t in (rec.get("rip") or {}).get("track_state") or []:
            if isinstance(t, dict) and t.get("stopped_on_request"):
                rec_stops.append(name)
                print(f"  record {name}, track {t.get('number')}: stopped_on_request "
                      f"{t.get('stopped_on_request')}, stopped_read {t.get('stopped_read')}")
    print(f"  {len(asked)} log(s) passed --stop-track-file; {len(log_stops)} "
          f"stop(s) in the logs, {len(rec_stops)} in the records")
    if len(log_stops) != len(rec_stops):
        print("  THE LOGS AND THE RECORDS DISAGREE on how many tracks were "
              "stopped: read each above")

    # ---- Recordable:, against the ATIP (US-74) -------------------------------
    # .39 takes a disc's ATIP over the drive's profile; census disc 4 is the
    # CD-R whose line said `no, CD-ROM` on 2026-12-14. Per disc, what its
    # logs print beside what the records they name say the ATIP answered.
    head("RECORDABLE -- each disc's Recordable: line, against its records' ATIP")
    by_disc = collections.defaultdict(lambda: (collections.Counter(), collections.Counter()))
    for p in logs:
        i = infos[p]
        if i["recordable"] is None:
            continue
        lines_seen, atips = by_disc[i["discid"] or "(no DiscID: line)"]
        lines_seen[i["recordable"]] += 1
        d = DIAG_RE.search(i["invoked"])
        q = records.get(d.group(1)) if d else None
        if q is None and d and "securing-pass" in p.name:
            # A securing pass's record is kept as <name>-securingpass.json
            stem, dot, ext = d.group(1).rpartition(".")
            kept = sorted(n for n in records
                          if re.match(re.escape(stem) + r"-securingpass\d*"
                                      + re.escape(dot + ext) + "$", n))
            q = records[kept[0]] if len(kept) == 1 else None
        try:
            atip = ((json.loads(q.read_text(encoding="utf-8")).get("drive_declared")
                     or {}).get("atip") or {}) if q else None
        except (OSError, ValueError):
            atip = None
        if atip is None:
            atips["no record to read"] += 1
        elif atip.get("answered"):
            atips[f"answered, {atip.get('disc_type')}"] += 1
        else:
            atips["not answered"] += 1
    # An `-I` probe writes no log: its header is only in the report's step
    # detail. Platterpus's census probes each disc that way, so on
    # 2026-12-19 this section read two discs from the logs and missed the
    # census's CD-R, whose probe printed `yes, CD-R`, found by hand.
    for s in (rep or {}).get("steps", []):
        text = s.get("detail") or ""
        if "Recordable:" not in text or not re.search(
                r"^argv: .*\s-I(?:\s|$)", text, re.M):
            continue
        m = re.search(r"^Recordable:\s+(.*)$", text, re.M)
        disc = (re.search(r"^DiscID:\s+(\S+)", text, re.M)
                or re.search(r"[?&]id=([A-Za-z0-9._-]+)", text))
        lines_seen, atips = by_disc[disc.group(1) if disc else
                                   "(no DiscID: line)"]
        lines_seen[f"{m.group(1).strip()}   [from -I probes in the report]"] += 1
        d = DIAG_RE.search(text)
        q = records.get(pathlib.PurePosixPath(d.group(1)).name) if d else None
        try:
            atip = ((json.loads(q.read_text(encoding="utf-8")).get("drive_declared")
                     or {}).get("atip") or {}) if q else None
        except (OSError, ValueError):
            atip = None
        if atip is None:
            atips["no record to read"] += 1
        elif atip.get("answered"):
            atips[f"answered, {atip.get('disc_type')}"] += 1
        else:
            atips["not answered"] += 1
    for disc, (lines_seen, atips) in sorted(by_disc.items()):
        print(f"  disc {disc}:")
        for v, n in lines_seen.most_common():
            print(f"    {n} x Recordable:     {v}")
        print("    the ATIP in its records: "
              + ", ".join(f"{n} x {k}" for k, n in atips.most_common()))
    if not by_disc:
        print("  no log prints Recordable:")

    # ---- gaps -------------------------------------------------------------
    head("GAPS -- each log's Gaps: list")
    per_track = collections.defaultdict(set)
    listed_in = collections.defaultdict(list)
    for p in logs:
        i = infos[p]
        for t, n in i["gaps"]:
            per_track[t].add(n)
            listed_in[t].append(p)
        flags = []
        if i["unknown"]:
            flags.append(f"UNKNOWN: {i['unknown']}")
        if i["undecided"]:
            flags.append(f"UNDECIDED: {i['undecided']}")
        if i["none_signalled"]:
            flags.append("None signalled")
        print(f"  {short(run, p)}: {len(i['gaps'])} pregap(s)"
              + (f"; {', '.join(flags)}" if flags else ""))
    varied = {t: sorted(v) for t, v in sorted(per_track.items()) if len(v) > 1}
    print(f"  a track whose pregap differs between logs: {varied or 'none'}")
    # A pregap one list gives and another leaves out is the larger form of
    # the same disagreement: the search returned zero, or failed with no
    # line (before .22). The track's own block, if the log ripped it, says
    # which. Found reading 2026-10-13: track 4 absent from one of 13 lists.
    for t in sorted(listed_in):
        # A list that says the search failed (`unknown`) or stopped between
        # two values (`undecided`) accounts for the track; only a list silent
        # about it leaves it out.
        absent = [p for p in logs if p not in listed_in[t]
                  and not infos[p]["none_signalled"]
                  and t not in {u for u, _ in infos[p]["unknown"]}
                  and t not in {u for u, _ in infos[p]["undecided"]}]
        if absent:
            print(f"  track {t}'s pregap is in {len(listed_in[t])} list(s) "
                  f"and absent from {len(absent)}:")
            for p in absent:
                print(f"    {short(run, p)}")

    # ---- --diagnostics records ------------------------------------------
    head("RECORDS -- each log's --diagnostics name against the bundle")
    sums = run / "SHA256SUMS"
    listed = set()
    if sums.exists():
        listed = {pathlib.PurePosixPath(m.group(1)).name for m in re.finditer(
            r"\s((?:\(not filed\) )?\S*ripperdiagnostics\S*/\S+\.json)$",
            sums.read_text(encoding="utf-8"), re.M)}
        listed = {n.replace("(not filed) ", "") for n in listed}
    asked = 0
    for p in logs:
        m = DIAG_RE.search(infos[p]["invoked"])
        if not m:
            print(f"  {short(run, p)}: asks for no record")
            continue
        asked += 1
        name = pathlib.PurePosixPath(m.group(1)).name
        if name in listed:
            print(f"  {short(run, p)}: {name} in the bundle")
            continue
        # Platterpus keeps a securing pass's record under the name the log
        # gives plus `-securingpass` before the suffix, numbered if that is
        # taken (their X6, platterpus@dd200af7:src/platterpus/record_fate.py:
        # 49, 102). Only a securing pass's: an album pass's record is kept
        # under its own name, so a renamed copy of one is not looked for.
        # Found reading 2026-10-16, which reported both of the first two kept
        # records missing.
        stem, dot, ext = name.rpartition(".")
        kept = re.compile(re.escape(stem) + r"-securingpass\d*"
                          + re.escape(dot + ext) + "$")
        copies = sorted(n for n in listed if kept.match(n))
        if "securing-pass" in p.name and copies:
            print(f"  {short(run, p)}: {name} in the bundle as "
                  f"{', '.join(copies)}")
        else:
            print(f"  {short(run, p)}: {name} NOT IN THE BUNDLE")
    print(f"  {asked} log(s) ask for a record; the bundle lists {len(listed)}")
    # A chase re-read's log is a section (sectioned_in), and Platterpus
    # keeps its record as <name>-chase-tNN.json. Until 2026-12-21 this
    # checked only the logs above, so 176 chase records went unchecked, and
    # a lookup by the logged name alone found none of them: found by hand.
    chased, missing = 0, []
    for (p, k, _n, _log), i in zip(sections, sinfos):
        m = DIAG_RE.search(i["invoked"])
        if not m:
            continue
        chased += 1
        name = pathlib.PurePosixPath(m.group(1)).name
        stem, dot, ext = name.rpartition(".")
        kept = re.compile(re.escape(stem) + r"(?:-chase-t\d+|-securingpass\d*)?"
                          + re.escape(dot + ext) + "$")
        if not any(kept.match(n) for n in listed):
            missing.append(f"{short(run, p)} section {k}: {name}")
    if chased:
        print(f"  {chased} sectioned log(s) ask for a record: "
              f"{chased - len(missing)} in the bundle, by the logged name or "
              f"as <name>-chase-tNN.json, and {len(missing)} not")
    for line in missing:
        print(f"    NOT IN THE BUNDLE: {line}")
    records_without_logs(run, logs, infos, sinfos)
    link_resets(run)
    speed_caps(run)
    pregap_rereads(run)
    disc_lost(run)
    filled_in(run)
    exit_speeds(run)

    # ---- the transcript ---------------------------------------------------
    head("TRANSCRIPT -- -f, the cache probe and cd-paranoia -A")
    t = run / "session" / "transcript.txt"
    if not t.exists():
        t = run_file(run, "transcript.txt") or t
    if t.exists():
        for n, ln in enumerate(t.read_text(encoding="utf-8",
                                           errors="replace").splitlines(), 1):
            if TRANSCRIPT_RE.search(ln):
                print(f"  {t.relative_to(run).as_posix()}:{n}: {ln.strip()[:150]}")
    else:
        print("  no session/transcript.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
