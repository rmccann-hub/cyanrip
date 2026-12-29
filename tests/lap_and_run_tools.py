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

"""tools/take-in-lap.py and tools/read-run.py, on records built here.

take-in-lap's refusals are what make it safe to run: a held lap, a lap whose
bytes differ from the announcement, and an inbound file it would overwrite
must each stop it before anything is written. Each is asserted against a
peer repository built here, so no network and no real record is touched.

read-run judges nothing, so what it must get right is what it reports. Its
sections were written after a hand reading of the 2026-10-13 run missed a
second securing pass and a pregap one list left out, so each is asserted on a
log built to carry exactly that.
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Meson passes the binary relative to the build directory, and the tools
# run from the source root, so it is resolved here, where it was given.
CRIP = str(pathlib.Path(sys.argv[1]).resolve()) if len(sys.argv) > 1 else None
fails = 0


def check(ok, msg):
    global fails
    if ok:
        print(f"ok   {msg}")
    else:
        print(f"FAIL: {msg}")
        fails += 1


# No automatic gc or maintenance in the repositories built here. Git may
# start them detached after a commit or a fetch, and on CI's git one was
# still writing into `.git` when the temporary directory was removed, so the
# test failed after every check had passed. Passed to every git process,
# the tool's own fetch included, through the environment.
GIT_ENV = {"GIT_CONFIG_COUNT": "2",
           "GIT_CONFIG_KEY_0": "gc.auto", "GIT_CONFIG_VALUE_0": "0",
           "GIT_CONFIG_KEY_1": "maintenance.auto", "GIT_CONFIG_VALUE_1": "false"}


def run(*args, cwd=ROOT):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True,
                       text=True, cwd=cwd, env={"PYTHONDONTWRITEBYTECODE": "1",
                                                "PATH": "/usr/bin:/bin",
                                                **GIT_ENV}, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t",
                    "-c", "user.email=t@t", *args], check=True,
                   capture_output=True, env={**os.environ, **GIT_ENV})


def lap(ready, rnd=99, number=2, protocol=8):
    return (f"HANDSHAKE-PROTOCOL: {protocol}\nHANDSHAKE-ROUND: {rnd}\n"
            f"HANDSHAKE-LAP: {number}\nHANDSHAKE-FROM: platterpus\n"
            f"HANDSHAKE-VERDICT: OPEN\nHANDSHAKE-READY-TO-READ: {ready}\n"
            f"HANDSHAKE-NEXT-LAP: 3 (yours): your answer\n\nLSL: 4\n")


def take_in(tmp):
    up, peer, laps = tmp / "up", tmp / "peer", tmp / "laps"
    out = up / "docs" / "handshake" / "outbound"
    out.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(up)], check=True,
                   env={**os.environ, **GIT_ENV})
    name = "round-99-lap-02.md"
    (out / name).write_text(lap("no — published, NOT yet released"), encoding="utf-8")
    git(up, "add", "-A")
    git(up, "commit", "-q", "-m", "held")
    subprocess.run(["git", "clone", "-q", str(up), str(peer)], check=True,
                   env={**os.environ, **GIT_ENV})
    (laps / "inbound").mkdir(parents=True)
    tool = ROOT / "tools" / "take-in-lap.py"
    base = [tool, "99", "2", "--peer", peer, "--laps", laps]
    dest = laps / "inbound" / name

    rc, o = run(*base, "--file")
    check(rc != 0 and "FAIL  released for reading" in o and not dest.exists(),
          "a held lap is refused and not filed")

    (out / name).write_text(lap("yes — operator, 2026-10-13"), encoding="utf-8")
    git(up, "commit", "-q", "-am", "released")
    released = (out / name).read_bytes()

    rc, o = run(*base, "--sha256", "0" * 64, "--file")
    check(rc != 0 and "REFUSED before filing" in o and not dest.exists(),
          "a lap whose sha256 differs from the announcement is not filed")
    rc, o = run(*base, "--bytes", str(len(released) + 1), "--file")
    check(rc != 0 and not dest.exists(),
          "a lap whose size differs from the announcement is not filed")

    rc, o = run(*base, "--file")
    check(dest.exists() and dest.read_bytes() == released
          and "filed byte for byte" in o,
          "a released lap is filed byte for byte")

    # Their form is told before the shared format binds them, and refused after.
    check("OK    lap form read, for information" in o and "problem(s) of form" in o, "the form of a lap from before protocol 15 is read and told")
    (out / "round-99-lap-06.md").write_text(lap("yes — operator", number=6, protocol=15), encoding="utf-8")
    git(up, "add", "-A")
    git(up, "commit", "-q", "-m", "protocol 15")
    _, o = run(tool, "99", "6", "--peer", peer, "--laps", laps)
    check("FAIL  lap form, by the shared lap format" in o, "one that declares 15 and is out of form is refused")

    dest.write_bytes(released + b"edited\n")
    rc, o = run(*base, "--file")
    check(rc != 0 and "WITH DIFFERENT BYTES" in o
          and dest.read_bytes() == released + b"edited\n",
          "an inbound file with other bytes is refused, not overwritten")

    (out / "round-99-lap-04.md").write_text(lap("yes — operator", number=3), encoding="utf-8")
    git(up, "add", "-A")
    git(up, "commit", "-q", "-m", "misnamed")
    rc, o = run(tool, "99", "4", "--peer", peer, "--laps", laps)
    check(rc != 0 and "FAIL  it declares the round and lap its name says" in o,
          "a lap whose header disagrees with its name fails")


BANNER = "cyanrip 0.9.4-rc2+platterpus.99 (platterpus-fork-g1234567)\n"


def log(invoked, gaps, body, footer="Rip completed:  yes (1 of 3 tracks)\n"):
    return (BANNER + f"Invoked as:     cyanrip {invoked}\n"
            "Consumer:       platterpus/9.9.9\n"
            "Gaps:\n" + "".join(f"    {g}\n" for g in gaps) + "\nTracks:\n"
            + body + "Ripping errors: 0\n" + footer + "Log FUN512: x\n")


def read_run(tmp):
    run_dir = tmp / "docs" / "rig-2026-01-02-1234567"
    album = run_dir / "album"
    full = ["160 frame pregap in track 2, merging into track 1",
            "158 frame pregap in track 3, merging into track 2"]
    (album / "a").mkdir(parents=True)
    (album / "a" / "a.log").write_text(log(
        "-d /dev/sr0 -Z 2 --diagnostics rec-a.json", full,
        "Repeating ripping (0 out of 2 matches for current checksum 11111111)\n"
        "Repeating ripping (0 out of 2 matches for current checksum 22222222)\n"
        "\nDone; (repeat limit of 3 reads reached; at most 1 read agreed; "
        "last read 33333333, not kept)\nTrack 1 read with errors.\n"
        "  Secure re-read:  did NOT converge after 3 reads (repeat limit hit)\n"), encoding="utf-8")
    (album / "a" / "a.platterpus-securing-pass.txt").write_text(log(
        "-d /dev/sr0 -Z 2 -l 1 --diagnostics rec-b.json", full[:1],
        "\nDone; (repeat limit of 3 reads reached; at most 1 read agreed)\n"
        "Track 1 read with errors.\n"), encoding="utf-8")
    (album / "a" / "a (EAC-compatible).log").write_text(BANNER + "not ours\n", encoding="utf-8")
    # A second album whose securing pass's record Platterpus kept renamed
    # (their X6), beside an album pass whose record is missing and whose
    # renamed form, which is a securing pass's only, must not count for it.
    (album / "c").mkdir()
    (album / "c" / "c.log").write_text(log(
        "-d /dev/sr0 --diagnostics rec-c.json", full, ""), encoding="utf-8")
    (album / "c" / "c.platterpus-securing-pass.txt").write_text(log(
        "-d /dev/sr0 -Z 2 -l 1 --diagnostics rec-d.json", full, ""), encoding="utf-8")
    # A third album whose list gives track 3's pregap as .29's undecided row,
    # from the program's own format string: it names the track, so the list
    # is not silent about it (Platterpus's round 38 lap 4 S5, on their own
    # readers of this row; ours read it as no row and called track 3 absent).
    fmt = re.search(r'"    (pregap of track %i: %i or %i frames \(undecided\))\\n"',
                    (ROOT / "src" / "cyanrip_log.c").read_text(encoding="utf-8"))
    check(fmt is not None, "src/cyanrip_log.c no longer prints the undecided row")
    (album / "e").mkdir()
    (album / "e" / "e.log").write_text(log(
        "-d /dev/sr0", [full[0], fmt.group(1).replace("%i", "{}").format(3, 158, 159)],
        ""), encoding="utf-8")
    (run_dir / "SHA256SUMS").write_text(
        f"{'0' * 64}  (not filed) ripperdiagnostics/rec-a.json\n"
        f"{'0' * 64}  (not filed) ripperdiagnostics/rec-c-securingpass.json\n"
        f"{'0' * 64}  (not filed) ripperdiagnostics/rec-d-securingpass.json\n"
        f"{'0' * 64}  ripperdiagnostics/rec-x-chase-t05.json\n", encoding="utf-8")
    # US-75: filed records no log names, of each kind, and a kernel log with
    # one link reset a record's refused C2 read ties and one nothing does.
    recs = run_dir / "ripperdiagnostics"
    recs.mkdir()
    def rec(name, invocation, refusals=()):
        (recs / name).write_text(json.dumps({"invocation": invocation, "rip": {"track_state": [
            {"number": 3, "c2_refusals": list(refusals), "failed_reads": []}]}}), encoding="utf-8")
    rec("rec-a.json", "cyanrip -d /dev/sr0 -Z 2 --diagnostics rec-a.json",
        [{"lsn": 31496, "sectors": 25, "utc": "2026-01-02T08:07:37.290Z"}])
    rec("rec-i.json", "cyanrip -N -d /dev/sr0 -I --diagnostics rec-i.json")
    rec("rec-x-chase-t05.json", "cyanrip -d /dev/sr0 -l 5 --diagnostics rec-x.json")
    rec("rec-lost.json", "cyanrip -d /dev/sr0 -l 1 --diagnostics rec-lost.json")
    (run_dir / "session" / "run").mkdir(parents=True)
    (run_dir / "session" / "run" / "kernelfullrun.txt").write_text(
        "2026-01-02T08:07:36+00:00 ata2.00: cmd a0/01:00:00:00:00/00:00:00:00:00/a0 tag 0 pio 42336 in\n"
        "         Volume set (in), Read cd be 04 00 00 7b 08 00 00 10 12 00 00res 50/00\n"
        "2026-01-02T08:07:36+00:00 ata2: hard resetting link\n"
        "2026-01-02T09:00:00+00:00 ata2.00: cmd a0/01:00:00:00:00/00:00:00:00:00/a0 tag 0 pio 42336 in\n"
        "         Volume set (in), Read cd be 04 00 00 01 00 00 00 10 12 00 00res 50/00\n"
        "2026-01-02T09:00:00+00:00 ata2: hard resetting link\n", encoding="utf-8")
    if CRIP:
        (album / "g").mkdir()
        shutil.copy(ROOT / "docs" / "golden-reference.log", album / "g" / "g.log")
    # A chase re-read's log, one section of a sectioned file after its header,
    # argv and exit status, names the record Platterpus files as
    # rec-x-chase-t05.json (2026-12-14's 105; their round 46 lap 2 S12); with
    # a binary, a second section is the golden reference, which verifies
    head_ = "=== Platterpus verified-read chase: track 5, attempt {} ===\nargv: x\nexit status: 0\n"
    # A third section names a record the bundle does not carry, which the
    # check of each sectioned log's record names (2026-12-21: 176 chase
    # records went unchecked, as only album logs were looked up)
    (album / "h").mkdir()
    (album / "h" / "h.platterpus-verified-read.txt").write_text(
        head_.format(1) + log("-d /dev/sr0 -l 5 --diagnostics rec-x.json", full, "")
        + head_.format(3) + log("-d /dev/sr0 -l 5 --diagnostics rec-y.json", full, "")
        + (head_.format(2) + (ROOT / "docs" / "golden-reference.log").read_text(encoding="utf-8")
           if CRIP else ""), encoding="utf-8")
    # .39's per-track stop (Z18, US-76), from the program's own format
    # strings, and a CD-R's Recordable: line beside its record's ATIP (US-74)
    src = (ROOT / "src" / "cyanrip_main.c").read_text(encoding="utf-8")
    whole = re.search(r'"(Track %i not read whole: stopped on request before a whole read finished)\\n"', src)
    check(whole is not None, "src/cyanrip_main.c no longer prints the not-read-whole line")
    (album / "s").mkdir()
    (album / "s" / "s.log").write_text(log(
        "-d /dev/sr0 -Z 2 --stop-track-file stop.txt --diagnostics rec-s.json", full,
        "Done; (stopped on request between reads, after 1 whole read; at most 1 read "
        "agreed; kept B664A115, read 1 time)\nTrack 1 read with errors.\n"
        + (whole.group(1).replace("%i", "2") if whole else "") + "\n"
        ).replace("Gaps:\n", "DiscID:         sTopDisc-\nRecordable:     yes, CD-R "
                  "(the disc's ATIP; the drive's current profile says CD-ROM)\nGaps:\n", 1),
        encoding="utf-8")
    (recs / "rec-s.json").write_text(json.dumps({
        "invocation": "cyanrip -d /dev/sr0 -Z 2 --stop-track-file stop.txt --diagnostics rec-s.json",
        "drive_declared": {"atip": {"answered": True, "disc_type": "CD-R"}},
        "rip": {"track_state": [
            {"number": 1, "stopped_on_request": "between_reads", "stopped_read": None},
            {"number": 2, "stopped_on_request": "before_a_whole_read", "stopped_read": 1}]}}),
        encoding="utf-8")
    # A census's -I probe writes no log: its header is only in the report's
    # step detail, so its CD-R's Recordable: line is read from there
    # (2026-12-19's census disc PKt4tUZ9, found by hand)
    (run_dir / "session" / "run" / "report.json").write_text(json.dumps({"steps": [{
        "line_no": 811, "source": "[census3] cyanrip -N -d (device) -I (diagnostics)",
        "outcome": "pass", "detail": "argv: ~/.local/bin/cyanrip -N -d /dev/sr0 -I "
        "--diagnostics rec-p.json\nexit: 0\nDiscID:         cEnsusCdR-\nRecordable:     "
        "yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)\n"}]}),
        encoding="utf-8")
    (recs / "rec-p.json").write_text(json.dumps({
        "invocation": "cyanrip -N -d /dev/sr0 -I --diagnostics rec-p.json",
        "drive_declared": {"atip": {"answered": True, "disc_type": "CD-R"}}}), encoding="utf-8")
    # HW-25: the cap at a record's two ends. The bytes' figures are the
    # BDR-209D's, of 2026-12-23: 2,469 kB/s is 14x and 7,056 is 40x. cap-2
    # moves inside one -I run, cap-3 opens where cap-2 ended, and cap-4 opens
    # elsewhere; cap-5 was stopped before its exit was read.
    # In a run folder of its own, since the sections above count this one's.
    def perf(kb):
        return {"answered": True, "descriptors": [{"start_kb_per_s": 1012, "end_kb_per_s": kb}]}
    cap_run = run_dir.parent / "rig-2026-12-23-caps"
    (cap_run / "album").mkdir(parents=True)
    (cap_run / "ripperdiagnostics").mkdir()
    for k, (o_kb, e_kb, args) in enumerate(((2469, 2469, "-l 3"), (7056, 2469, "-I"),
                                           (2469, 2469, "-l 3"), (7056, 7056, "-I"),
                                           (7056, None, "-l 5")), 1):
        (cap_run / "ripperdiagnostics" / f"cap-{k}.json").write_text(json.dumps({
            "invocation": f"cyanrip -N -d /dev/sr0 {args} --diagnostics cap-{k}.json",
            "started_at": f"2026-12-23T23:4{k}:00Z", "drive_opened_at": f"2026-12-23T23:4{k}:01.000Z",
            "drive_declared": {
                "read_performance": perf(o_kb),
                "power_state": {"at_open": {"answered": True, "status": "idle"}},
                "declared_at_exit": {"read_performance": perf(e_kb)} if e_kb else None}}),
            encoding="utf-8")
    # HW-33 and HW-34, in a run folder of their own for the same reason. The
    # rows are filled from the program's own format strings: one stretch of one
    # sector, in a list and again in a ripped track's block; one of two; a
    # pregap not placed at all; and a rip whose disc was taken out.
    log_c = (ROOT / "src" / "cyanrip_log.c").read_text(encoding="utf-8")
    fmt_row = re.search(r'"(    track %i: raw P-W of LSN %i%s: %i %s; %i failed "\s+'
                        r'"the CRC; %i frames were another sector\'s; %s)\\n"', log_c)
    fmt_own = re.search(r'"(    Pregap re-read: raw P-W of LSN %i%s: %i %s; %i failed "\s+'
                        r'"the CRC; %i frames were another sector\'s; decided it)\\n"', log_c)
    fmt_gone = re.search(r'"\\n(Drive answered a read with no disc present '
                         r'\(sense key 2h, ASC 3Ah, ASCQ )', src)
    check(fmt_row and fmt_own and fmt_gone,
          "the program no longer prints the re-read or no-disc lines these sections read")
    def fill(m, *values):
        out = re.sub(r'"\s+"', "", m.group(1)) if m else ""
        for v in values:
            out = re.sub("%[is]", str(v), out, count=1)
        return out
    asked = "    track 2: 3 sectors asked; 0 reads failed the CRC; 0 sectors gave no frame passing it"
    lost = run_dir.parent / "rig-2026-12-28-lost"
    (lost / "album").mkdir(parents=True)
    (lost / "ripperdiagnostics").mkdir()
    one = fill(fmt_row, 9, 145567, "", 1, "read", 0, 0, "decided it")
    for k, (kb, code, failed, said) in enumerate((
            (2469, 0, [], [one, fill(fmt_own, 145567, "", 1, "read", 0, 0)]),
            (7056, 0, [], [fill(fmt_row, 2, 21078, " to 21079", 414, "reads", 300, 0, "left it undecided"),
                           "Lock at exit:   held (x)"]),
            (7056, 0, [], ["    pregap of track 2 unknown (sub-channel search bounds did not meet)"]),
            (2469, 74, ["2026-12-28T04:00:02.000Z"],
             [(fmt_gone.group(1) if fmt_gone else "") + "02h, tray open), stopping!",
              "Lock at exit:   NOT held (y)"]),
            (2469, 74, [], ["Drive media changed, stopping!"])), 1):
        (lost / "ripperdiagnostics" / f"lost-{k}.json").write_text(json.dumps({
            "invocation": f"cyanrip -N -d /dev/sr0 --diagnostics lost-{k}.json", "exit_code": code,
            "drive_opened_at": f"2026-12-28T04:0{k}:00.000Z",
            "drive_declared": {"read_performance": perf(kb), "declared_at_exit": {
                "read_performance": perf(22160 if code else kb)}},
            "messages": ["DiscID:         LoSt-", "Pregap searches:", asked, *said],
            "rip": {"track_state": [{"number": 1, "failed_reads_dropped": 0, "failed_reads": [
                {"lsn": 14310, "utc": u} for u in failed]}]}}), encoding="utf-8")
    # two kernel logs of one run, neither named `full`, both holding its reset
    (lost / "session" / "run").mkdir(parents=True)
    for name in ("kernelone.txt", "kernelshortgaps.txt"):
        (lost / "session" / "run" / name).write_text(
            "2026-12-28T04:00:09+00:00 ata2: hard resetting link\n", encoding="utf-8")
    rc, o = run(ROOT / "tools" / "read-run.py", lost)
    check(o.count("NOT TIED: 2026-12-28T04:00:09+00:00") == 1,
          "a kernel log not named `full` is read, and a reset in two is given once: "
          f"{o[o.find('KERNEL'):][:400]}")
    again = o[o.find("PREGAP RE-READS"):o.find("DISC LOST")]
    gone = o[o.find("DISC LOST"):]
    check(rc == 0, f"read-run exits 0 on records of re-reads and a lost disc (exit {rc})")
    caps = o[o.find("SPEED CAP"):o.find("PREGAP RE-READS")]
    check(caps.count("NO DISC AT EXIT: ") == 2 and "NO DISC AT EXIT: lost-4.json" in caps
          and "125.6x" not in caps and "2 record(s): 14.0x at open, not read at exit" in caps,
          f"a speed answered with no disc in the drive is not given as a CD's: {caps[:600]}")
    check("disc LoSt-: 5 run(s) searched its pregaps, the drive's cap at open 14.0x in 3, "
          "40.0x in 2" in again
          and "raw P-W of LSN 145567, in 1 run(s): 1 x decided it" in again,
          f"a re-read of one sector is counted once, beside its disc's caps: {again}")
    check(again.count("MORE THAN ONE SECTOR:") == 1 and "no re-read of more" not in again
          and "MORE THAN ONE SECTOR: lost-2.json, opened 2026-12-28T04:02:00.000Z, 40.0x: "
              "track 2: raw P-W of LSN 21078 to 21079: 414 reads" in again,
          f"a re-read of more than one sector is named with its run (HW-33): {again}")
    check(again.count("NOT PLACED:") == 1 and "NOT PLACED: lost-3.json" in again,
          f"a pregap no read placed is named with its run: {again}")
    check(gone.count("opened ") == 2 and "lost-5.json, opened 2026-12-28T04:05:00.000Z, "
          "exit 74: Drive media changed, stopping!" in gone and "lost-4.json, opened 2026-12-28T04:04:00.000Z, exit 74: "
          "Drive answered a read with no disc present (sense key 2h, ASC 3Ah, ASCQ 02h" in gone
          and "1 failed read(s) recorded, the first at 2026-12-28T04:00:02.000Z" in gone
          and "Lock at exit: NOT held (y)" in gone,
          f"a rip whose disc was taken out is named, with its refused reads (HW-34): {gone[:900]}")
    # HW-37 and HW-35: a track with a frame filled in, in two rips of a disc
    # that differ and one that filled nothing, and what -S said at exit
    fmt_exit = re.search(r'"(Speed at exit:  )%s\\n"', log_c)
    check(fmt_exit is not None and "filled_in_frames" in (ROOT / "src" / "diagnostics.c")
          .read_text(encoding="utf-8"), "the program no longer writes what these two sections read")
    check("the first to write" in o[o.find("FILLED IN"):o.find("SPEED AT EXIT")]
          and re.match(r"[^\n]+\n[-=]+\n  none\n", o[o.find("SPEED AT EXIT"):]),
          f"a run of builds before .43 with no -S says so: {o[o.find('FILLED IN'):][:400]}")
    for k, (crc, frames, left) in enumerate((("AAAA0001", 10, 1), ("AAAA0002", 9, 0),
                                             ("AAAA0003", 0, 0)), 1):
        (lost / "ripperdiagnostics" / f"fill-{k}.json").write_text(json.dumps({
            "invocation": f"cyanrip --diagnostics fill-{k}.json", "exit_code": 1,
            "drive_opened_at": f"2026-12-28T05:0{k}:00.000Z",
            "messages": ["DiscID:         FiLl-", *(["Speed at exit:  best asked for"] if k < 3 else [])],
            "rip": {"track_state": [{"number": 5, "eac_crc": crc, "filled_in_frames": {
                "frames": frames, "not_filled": left}}, {"number": 6, "filled_in_frames": None}]}}),
            encoding="utf-8")
    rc, o = run(ROOT / "tools" / "read-run.py", lost)
    fill_in = o[o.find("FILLED IN"):o.find("SPEED AT EXIT")]
    check(rc == 0 and "disc FiLl-, track 5: in 2 rip(s), 2 different checksum(s)" in fill_in
          and "fill-1.json, opened 2026-12-28T05:01:00.000Z: 10 frame(s), 1 not filled, "
              "EAC CRC32 AAAA0001" in fill_in and "fill-3" not in fill_in and "track 6" not in fill_in
          and "3 record(s) have the field" in fill_in,
          f"a track with a frame filled in is named with its checksum (HW-37): {fill_in}")
    check("2 record(s): best asked for" in o[o.find("SPEED AT EXIT"):],
          f"what Speed at exit: said is counted (HW-35): {o[o.find('SPEED AT EXIT'):][:300]}")
    check("3 record(s): Lock at exit: not printed" in gone,
          f"what Lock at exit: said is counted over the records: {gone[:900]}")
    rc, o = run(ROOT / "tools" / "read-run.py", run_dir,
                *(["--cyanrip", CRIP] if CRIP else []))
    check(rc == 0, f"read-run exits 0 on a filed session (exit {rc})")
    check("s [log], track 1: Done; (stopped on request between reads" in o
          and "s [log], track 2: Track 2 not read whole: stopped on request" in o,
          f"each stop in a log is listed with its track: {o[o.find('STOPS'):][:900]}")
    check("record rec-s.json, track 1: stopped_on_request between_reads" in o
          and "record rec-s.json, track 2: stopped_on_request before_a_whole_read, stopped_read 1" in o
          and "2 stop(s) in the logs, 2 in the records" in o,
          f"each stop in a record is listed, and the two counts: {o[o.find('STOPS'):][:900]}")
    rc, caps = run(ROOT / "tools" / "read-run.py", cap_run)
    caps = caps[caps.find("SPEED CAP"):]
    check(rc == 0, f"read-run exits 0 on a run of records alone (exit {rc})")
    check("2 record(s): 14.0x at open, 14.0x at exit" in caps
          and "1 record(s): 40.0x at open, 14.0x at exit" in caps
          and "1 record(s): 40.0x at open, not read at exit" in caps,
          f"each record's cap is counted at both its ends: {caps[:600]}")
    check(caps.count("MOVED INSIDE ONE RUN:") == 1
          and "MOVED INSIDE ONE RUN: cap-2.json, opened 2026-12-23T23:42:01.000Z: 40.0x at "
              "open, 14.0x at exit; an -I run, the drive idle at open" in caps,
          f"a cap that moves inside one run is named with that run: {caps[:900]}")
    check([ln.split(":")[1].strip() for ln in caps.splitlines() if "MOVED BETWEEN TWO" in ln]
          == ["14.0x at cap-1.json's exit, 40.0x at cap-2.json's open, 2026-12-23T23",
              "14.0x at cap-3.json's exit, 40.0x at cap-4.json's open, 2026-12-23T23"],
          f"a cap that moves between two records is named, from exit to open: {caps[:900]}")
    check("disc sTopDisc-:" in o
          and "1 x Recordable:     yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)" in o
          and "the ATIP in its records: 1 x answered, CD-R" in o,
          f"a disc's Recordable: line is laid beside its record's ATIP: {o[o.find('RECORDABLE'):][:700]}")
    check("disc cEnsusCdR-:\n    1 x Recordable:     yes, CD-R (the disc's ATIP; the drive's "
          "current profile says CD-ROM)   [from -I probes in the report]\n"
          "    the ATIP in its records: 1 x answered, CD-R" in o,
          f"an -I probe's Recordable: line is read from the report: {o[o.find('RECORDABLE'):][:900]}")
    # with a binary, the golden reference's section asks for one too
    check(f"{3 if CRIP else 2} sectioned log(s) ask for a record: 1 in the bundle, by the "
          f"logged name or as <name>-chase-tNN.json, and {2 if CRIP else 1} not" in o
          and "NOT IN THE BUNDLE: h [log] section 2: rec-y.json" in o,
          f"each sectioned log's record is looked up, a chase record by its kept name: "
          f"{o[o.find('sectioned log(s) ask'):][:400]}")
    check(f"LOGS -- {7 if CRIP else 6} cyanrip log(s)" in o,
          "a securing pass's log counts as a log, an EAC rendering does not")
    check("clause naming a last read not kept: PRINTED" in o
          and "clause naming a last read not kept: not printed" in o,
          "each repeat-limit Done; line says whether the clause printed")
    check("track 3's pregap is in 4 list(s) and absent from 1" in o,
          "a pregap one list gives and another leaves out is reported")
    check("UNDECIDED: [(3, '158 or 159')]" in o,
          "an undecided pregap is reported in the list's own numbers")
    check("rec-a.json in the bundle" in o and "rec-b.json NOT IN THE BUNDLE" in o,
          "each log's --diagnostics record is looked up in the bundle")
    check("2 record(s), each an -I run, which writes no log" in o
          and "NO LOG: rec-lost.json" in o and "NO LOG: rec-a.json" not in o,
          "each filed record no log names is classified, and a named one is not listed (US-75)")
    n = 3 if CRIP else 2
    check(f"SECTIONED LOGS -- {n} cyanrip log(s) kept as sections of 1 file(s)" in o
          and f"{n} log(s) in its {n} section(s), {n} signed" in o,
          "each section of a sectioned file is read as a log (round 46 lap 2 S12)")
    check("rec-x-chase-t05.json" not in o and "chase re-read" not in o,
          "a chase re-read's record is named by its section's log, not listed as having none")
    if CRIP:
        check("-Y:         1 of 3 verify; 2 x exit" in o,
              "-Y is run on each section's own bytes: the golden reference "
              "verifies and the hand-made log does not")
    check("TIED:     2026-01-02T08:07:36+00:00: READ CD of 16 sector(s) at LBA 31496, byte 9 = 12h; rec-a.json c2_refusals LSN 31496" in o
          and "NOT TIED: 2026-01-02T09:00:00+00:00: READ CD of 16 sector(s) at LBA 256" in o,
          "each link reset is laid against the refused read at its sector and second (US-75)")
    check("rec-d.json in the bundle as rec-d-securingpass.json" in o
          and "rec-c.json NOT IN THE BUNDLE" in o,
          "a securing pass's record kept renamed is found, an album pass's not")
    if CRIP:
        check("-Y:         verifies" in o and "DOES NOT VERIFY" in o,
              "-Y is run on every log, and a log that does not verify says so")
    else:
        print("UNPROBED: no cyanrip binary given, so -Y was not run")


def main():
    # A leftover the cleanup cannot remove is not a result of the test.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        take_in(pathlib.Path(d) / "take")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        read_run(pathlib.Path(d))
    if fails:
        print(f"{fails} check(s) failed")
        return 1
    print("lap intake and run reader: every check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
