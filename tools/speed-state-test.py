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

"""Rip two tracks with the drive's read-speed state chosen, and count which reads are right.

The rig's BDR-209D declares a top read speed of 14x or of 40x. On the reference
disc track 3 reads right far more often in the first and track 5 almost only in
the second (docs/KNOWN-ISSUES.md, HW-25). On 2026-12-26 our owner found what
chooses it: the drive's Quiet Mode when the disc is loaded
(docs/rig-2026-12-26b-quietmode/). This rips with it chosen. It ran on the rig that
afternoon, and the same entry gives what it found.

For each of three rounds it sets Persistent Quiet, reloads the disc and reads
the tracks four times, then the same in Performance, turning the order round
each time. The tray opens and closes by itself, seven times in all, and nobody
is needed. It took 92 minutes on the rig; --rounds 1 takes about 30.

    python3 speed-state-test.py

PERSISTENT QUIET, AND NOT QUIET, for the 40x state: both gave it in every load
of that day, and Quiet is the mode every fall from 40x to 14x on file happened
in, each in the first look at the disc after a load. Pioneer's help says that in
Quiet "The drive will adjust its spinning speed depending on the situation", and
that in Persistent Quiet it "will keep spinning in low speed". They are not one
state: the rips filed before at 40x ran three times as fast as these. Whichever
state a rip had is read from its own record, and a rip in which it moved is
counted with neither.

WHAT IT SENDS, all of it in ALLOWED below, and anything else is refused before
it reaches the drive: four commands that only ask, the tray's unlock, open and
close, and Pioneer's mode command in its UNSAVED form, which the drive forgets
when it loses power. The form that saves is not in the list. Whatever happens,
a stop, an error or a closed terminal, the mode found at the start is set back
and the drive's settings page is compared with the start, all 256 bytes.

WHERE IT WRITES: output-platterpus/ in Downloads and nowhere else, the one
folder both programs write to (our owner, 2026-12-26): it works in tests/ there,
deletes the audio it rips and its own working folder, and leaves one file in
bundles/ to upload.

It uses Python's standard library alone, needs no root, and runs only on a
Pioneer drive whose settings page answers. Close Platterpus first: it reads the
disc again at each load, and two readers at once is another test.
"""

import argparse
import collections
import ctypes
import datetime
import fcntl
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import time

STAYS_QUIET, PERFORMANCE = 3, 1
MODES = {0: "Standard", 1: "Performance", 2: "Quiet", 3: "Persistent Quiet"}
# The state each mode gave in every load of 2026-12-26.
EXPECTED = {STAYS_QUIET: 40, PERFORMANCE: 14}

TEST_UNIT_READY = bytes(6)
INQUIRY = bytes([0x12, 0, 0, 0, 0x60, 0])
SETTINGS = bytes([0x3C, 0x01, 0xF4, 0, 0, 0, 0, 0x01, 0, 0])      # READ BUFFER, 256 bytes
CAPABILITIES = bytes([0x5A, 0x08, 0x2A, 0, 0, 0, 0, 0, 0xFF, 0])  # MODE SENSE, page 2Ah
UNLOCK = bytes([0x1E, 0, 0, 0, 0, 0])   # Linux locks the tray each time it sees a disc
OPEN_TRAY = bytes([0x1B, 0, 0, 0, 2, 0])
CLOSE_TRAY = bytes([0x1B, 0, 0, 0, 3, 0])


def set_mode(mode):
    """Pioneer's mode command, unsaved: bit 6 of byte 10 is what would save it."""
    return bytes([0xBB, 0, 0, 0, 0xFE, 0, 0, 0, 0, 0, 0x80 | mode, 0])


ALLOWED = {TEST_UNIT_READY, INQUIRY, SETTINGS, CAPABILITIES, UNLOCK, OPEN_TRAY,
           CLOSE_TRAY} | {set_mode(m) for m in MODES}

SG_IO = 0x2285
STOPS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


class SgIoHdr(ctypes.Structure):
    """struct sg_io_hdr, <scsi/sg.h>."""
    _fields_ = [
        ("interface_id", ctypes.c_int), ("dxfer_direction", ctypes.c_int),
        ("cmd_len", ctypes.c_ubyte), ("mx_sb_len", ctypes.c_ubyte),
        ("iovec_count", ctypes.c_ushort), ("dxfer_len", ctypes.c_uint),
        ("dxferp", ctypes.c_void_p), ("cmdp", ctypes.c_void_p),
        ("sbp", ctypes.c_void_p), ("timeout", ctypes.c_uint),
        ("flags", ctypes.c_uint), ("pack_id", ctypes.c_int),
        ("usr_ptr", ctypes.c_void_p), ("status", ctypes.c_ubyte),
        ("masked_status", ctypes.c_ubyte), ("msg_status", ctypes.c_ubyte),
        ("sb_len_wr", ctypes.c_ubyte), ("host_status", ctypes.c_ushort),
        ("driver_status", ctypes.c_ushort), ("resid", ctypes.c_int),
        ("duration", ctypes.c_uint), ("info", ctypes.c_uint),
    ]


class Stop(Exception):
    """The test cannot go on; the message says why, to the person."""


Reply = collections.namedtuple("Reply", "ok data sense")


class Drive:
    """The drive, opened for each command and closed again, so cyanrip has it
    to itself while it reads."""

    def __init__(self, path):
        self.path = path

    def send(self, cdb, length=0):
        if bytes(cdb) not in ALLOWED:
            raise AssertionError(f"not on this script's list: {bytes(cdb).hex(' ')}")
        for _ in range(4):
            reply = self.once(bytes(cdb), length)
            if reply.sense[:1] != (6,):  # UNIT ATTENTION is news, not a refusal
                break
        return reply

    def once(self, cdb, length):
        cmd = ctypes.create_string_buffer(cdb, len(cdb))
        buf = ctypes.create_string_buffer(max(length, 1))
        sense = ctypes.create_string_buffer(64)
        h = SgIoHdr(interface_id=ord("S"), dxfer_direction=-3 if length else -1,
                    cmd_len=len(cdb), mx_sb_len=64, dxfer_len=length,
                    dxferp=ctypes.addressof(buf) if length else None,
                    cmdp=ctypes.addressof(cmd), sbp=ctypes.addressof(sense),
                    timeout=60000)
        fd = os.open(self.path, os.O_RDWR | os.O_NONBLOCK)
        try:
            fcntl.ioctl(fd, SG_IO, h)
        finally:
            os.close(fd)
        s = sense.raw[:h.sb_len_wr]
        code = (s[2] & 15, s[12], s[13]) if len(s) >= 14 and s[0] & 0x7E == 0x70 else ()
        ok = not (h.status or h.host_status)
        return Reply(ok, buf.raw[:max(0, length - max(0, h.resid))], code)


def refused(reply):
    return "refused, sense %x/%02x/%02x" % reply.sense if reply.sense else "not answered"


def settings(drive):
    r = drive.send(SETTINGS, 256)
    if not r.ok or len(r.data) != 256:
        raise Stop(f"the drive's settings page was {refused(r)}, so its mode is not known")
    return r.data


def declared(drive):
    """The top read speed page 2Ah declares now, in whole x, or None."""
    r = drive.send(CAPABILITIES, 255)
    if not r.ok or len(r.data) < 8:
        return None
    page = r.data[8 + int.from_bytes(r.data[6:8], "big"):]
    if len(page) < 10 or page[0] & 0x3F != 0x2A:
        return None
    return round(int.from_bytes(page[8:10], "big") / 176.4)


def wait_ready(drive, seconds=90, sleep=time.sleep):
    for _ in range(seconds):
        r = drive.send(TEST_UNIT_READY)
        if r.ok:
            return
        sleep(1)
    raise Stop(f"the disc was not ready {seconds} seconds after the tray closed ({refused(r)})")


def change_mode(drive, mode):
    r = drive.send(set_mode(mode))
    now = settings(drive)[2]
    if not r.ok or now != mode:
        raise Stop(f"the drive did not take {MODES[mode]}: {refused(r) if not r.ok else 'it says ' + MODES.get(now, hex(now))}")


def reload_disc(drive, sleep=time.sleep):
    for _ in range(5):
        drive.send(UNLOCK)
        r = drive.send(OPEN_TRAY)
        if r.ok:
            break
        sleep(2)  # the desktop may have locked it again between the two
    else:
        raise Stop(f"the tray would not open: {refused(r)}")
    sleep(2)
    r = drive.send(CLOSE_TRAY)
    if not r.ok:
        raise Stop(f"the tray would not close: {refused(r)}")
    wait_ready(drive, sleep=sleep)


def tell(text):
    try:
        print(text, flush=True)
    except OSError:
        pass  # the terminal was closed; the log still has it


class Log:
    def __init__(self, path):
        self.file = open(path, "w", encoding="utf-8")

    def say(self, text=""):
        self.file.write(f"{datetime.datetime.now(datetime.timezone.utc):%H:%M:%SZ}  {text}\n")
        self.file.flush()
        tell(text)


TRACK = re.compile(r"^Track (\d+) read\b.*$", re.M)


def tracks_in(text):
    """[(track, checksum, what AccurateRip said, the log's extraction speed)]."""
    heads = list(TRACK.finditer(text))
    out = []
    for i, h in enumerate(heads):
        block = text[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        crc = re.search(r"^\s+EAC CRC32:\s+([0-9A-F]{8})", block, re.M)
        speed = re.search(r"^\s+Extraction speed:\s+(\S+)", block, re.M)
        ar = ("whole track" if re.search(r"^\s+AccurateRip v[12]:.*\(accurately ripped", block, re.M)
              else "one frame only" if re.search(r"^\s+AccurateRip 450:.*\(matches", block, re.M)
              else "no match" if "AccurateRip v1:" in block else "not looked up")
        out.append((int(h.group(1)), crc.group(1) if crc else "none", ar,
                    speed.group(1) if speed else "none"))
    return out


def record_speeds(path):
    """(declared at the open, declared at the exit) from cyanrip's own record."""
    def top(part):
        rows = ((part or {}).get("read_performance") or {}).get("descriptors") or []
        return round(max(r["end_kb_per_s"] for r in rows) / 176.4) if rows else None
    try:
        d = json.loads(path.read_text(encoding="utf-8")).get("drive_declared") or {}
    except (OSError, ValueError):
        return None, None
    return top(d), top(d.get("declared_at_exit"))


def command_lines():
    """(pid, argv) of every process this user can see."""
    for p in pathlib.Path("/proc").glob("[0-9]*/cmdline"):
        try:
            argv = p.read_bytes().decode("utf-8", "replace").rstrip("\0").split("\0")
        except OSError:
            continue
        if argv[0]:
            yield int(p.parent.name), argv


def program(argv):
    """The name of what is running: the script's, where an interpreter runs one."""
    name = os.path.basename(argv[0])
    if re.fullmatch(r"python[\d.]*|(ba|da)?sh", name) and len(argv) > 1:
        name = os.path.basename(argv[2] if argv[1] == "-m" and len(argv) > 2 else argv[1])
    return name


def reading_already():
    """The command line of a Platterpus or a cyanrip that is running, or None."""
    for _, argv in command_lines():
        if "/.mount_platte" in argv[0] or re.match(r"platterpus|cyanrip", program(argv), re.I):
            return " ".join(argv)[:120]
    return None


def stop_reading(child, name):
    """End the cyanrip that rips into `name`, and nothing else. On the rig the
    command is a wrapper round a container, and a signal to it does not reach
    the reader, so the reader is found by the folder name only this test uses."""
    ours = [pid for pid, argv in command_lines()
            if os.path.basename(argv[0]) == "cyanrip" and name in argv]
    for pid in ours:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    if not ours:
        child.terminate()
    try:
        child.wait(timeout=90)  # it ends its log first
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


def ignore_stops():
    for s in STOPS:
        signal.signal(s, signal.SIG_IGN)


def rip(cmd, cwd, out_path, name, seconds):
    """Run cyanrip once, and end it if this is stopped or it runs too long."""
    with open(out_path, "wb") as out:
        child = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out,
                                 stderr=subprocess.STDOUT)
        try:
            return child.wait(timeout=seconds)
        except BaseException as exc:
            ignore_stops()  # the test is over either way, and must finish ending
            stop_reading(child, name)
            if isinstance(exc, subprocess.TimeoutExpired):
                raise Stop(f"cyanrip was still reading after {seconds // 60} minutes") from None
            raise


def summary(rows):
    """What the rips came to. A rip whose state moved is counted with neither."""
    lines, sure = [], [r for r in rows if r["open"] and r["open"] == r["exit"]]
    lines.append("track  state   reads  right by AccurateRip  different checksums")
    for track, state in sorted({(r["track"], r["open"]) for r in sure}):
        got = [r for r in sure if (r["track"], r["open"]) == (track, state)]
        right = sum(r["accuraterip"] == "whole track" for r in got)
        lines.append(f"{track:>5}  {state:>4}x  {len(got):>5}  {right:>20}  "
                     f"{len({r['crc'] for r in got}):>19}")
    if len(sure) != len(rows):
        lines.append(f"not counted: {len(rows) - len(sure)} read(s) whose state moved "
                     "during the rip, or was not in its record")
    return lines


COLUMNS = ("round", "mode", "after_load", "rip", "track", "open", "exit", "crc",
           "accuraterip", "speed")


def run(drive, args, folder, log, rows, sleep=time.sleep):
    who = drive.send(INQUIRY, 96)
    if not who.ok or who.data[8:16].strip() != b"PIONEER":
        raise Stop("this is not a Pioneer drive, and the mode command is Pioneer's")
    log.say("drive: " + who.data[8:36].decode("ascii", "replace"))
    wait_ready(drive, 30, sleep)
    start = settings(drive)
    if start[2] not in MODES:
        raise Stop(f"the drive reports a mode this does not know ({start[2]:02x})")
    log.say(f"mode at the start: {MODES[start[2]]}, saved: {MODES.get(start[3], hex(start[3]))}; "
            f"declares {declared(drive)}x")
    rips = folder / "rips"
    rips.mkdir()
    try:
        for n in range(1, args.rounds + 1):
            for mode in (STAYS_QUIET, PERFORMANCE) if n % 2 else (PERFORMANCE, STAYS_QUIET):
                change_mode(drive, mode)
                reload_disc(drive, sleep)
                state = declared(drive)
                log.say()
                log.say(f"round {n} of {args.rounds}: loaded in {MODES[mode]}, declares {state}x"
                        + ("" if state == EXPECTED[mode] else f", where {EXPECTED[mode]}x was expected"))
                for i in range(1, args.reads + 1):
                    name = f"{folder.name}-round{n}-{MODES[mode].lower().replace(' ', '-')}-{i}"
                    code = rip([args.cyanrip, "-N", "-U", "-W", "-d", args.device, "-s",
                                str(args.offset), "-o", "flac", "-r", "5", "-l", args.tracks,
                                "-D", name, "--read-vendor-settings", "--diagnostics",
                                f"{name}.json"], rips, rips / f"{name}.txt", name, 3600)
                    for audio in (rips / name).glob("*.flac"):
                        audio.unlink()
                    logs = sorted((rips / name).glob("*.log"))
                    opened, closed = record_speeds(rips / f"{name}.json")
                    found = tracks_in(logs[0].read_text(encoding="utf-8", errors="replace")) if logs else []
                    if code or not found:
                        raise Stop(f"cyanrip ended with exit code {code} on {name}; its own words "
                                   f"are in {name}.txt")
                    for track, crc, ar, speed in found:
                        rows.append(dict(zip(COLUMNS, (n, MODES[mode], state, i, track, opened,
                                                       closed, crc, ar, speed))))
                        log.say(f"  read {i}: track {track} {crc}, AccurateRip: {ar}, {speed}, "
                                f"declared {opened}x to {closed}x")
        change_mode(drive, start[2])
        reload_disc(drive, sleep)
    finally:
        # Nothing may stop this part, a second Ctrl-C and a closed terminal included.
        ignore_stops()
        end = b""
        for cdb, length in ((CLOSE_TRAY, 0), (set_mode(start[2]), 0), (SETTINGS, 256)):
            try:
                end = drive.send(cdb, length).data
            except OSError as exc:
                log.say(f"the drive did not take a command: {exc}")
        log.say()
        log.say(f"mode set back to {MODES[start[2]]}: the drive's settings are "
                + ("the same as at the start" if end == start else
                   "NOT the same as at the start. Turn the PC off and unplug it for 30 seconds: "
                   "the drive then forgets everything this test set"))


def nameless(member):
    """A member without the user and group name of whoever ran this, which tar
    writes into every header (Platterpus's round 48 lap 2 S39)."""
    member.uid = member.gid = 0
    member.uname = member.gname = ""
    return member


def pack(folder, target):
    """Pack folder's files and prove the archive holds each, byte for byte."""
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    sums = {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (folder / "SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n, h in sums.items()), encoding="utf-8")
    with tarfile.open(target, "w:gz") as tar:
        tar.add(folder, arcname=folder.name, filter=nameless)
    with tarfile.open(target) as tar:
        for name, want in sums.items():
            got = tar.extractfile(f"{folder.name}/{name}").read()
            if hashlib.sha256(got).hexdigest() != want:
                return False
    return True


def downloads_folder(home=None, config=None):
    """The desktop's own Downloads folder, whatever its name and wherever it is,
    read as Platterpus's user_dirs.py reads it: a value that is not under $HOME
    or /, or is the home folder itself, is passed over, and a Downloads that is
    there and is no folder gives the home folder."""
    home = pathlib.Path(home or pathlib.Path.home())
    config = pathlib.Path(config or os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    try:
        text = (config / "user-dirs.dirs").read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    folder = home / "Downloads"
    for value in re.findall(r'^[ \t]*XDG_DOWNLOAD_DIR[ \t]*=[ \t]*"([^"\n]*)"[ \t]*$', text, re.M):
        value = value.rstrip("/")
        if value.startswith("$HOME/"):
            folder = home / value[len("$HOME/"):].lstrip("/")
            break
        if value.startswith("/"):
            folder = pathlib.Path(value)
            break
    return home if os.path.lexists(folder) and not folder.is_dir() else folder


def main(argv=None, drive=None, sleep=time.sleep):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--device", default="/dev/sr0")
    ap.add_argument("--cyanrip", default=os.path.expanduser("~/.local/bin/cyanrip"))
    ap.add_argument("--offset", type=int, default=667, help="the drive's read offset (667, the rig's)")
    ap.add_argument("--tracks", default="3,5")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--reads", type=int, default=4, help="reads of the tracks after each load")
    ap.add_argument("--out", type=pathlib.Path, default=downloads_folder() / "output-platterpus",
                    help="the folder that holds tests/ and bundles/ (%(default)s)")
    args = ap.parse_args(argv)

    busy = reading_already() if drive is None else None
    if busy:
        print(f"Close this first, then run the test again: {busy}")
        return 2
    if not shutil.which(args.cyanrip):
        print(f"cyanrip was not found at {args.cyanrip}")
        return 2
    stamp = f"{datetime.datetime.now(datetime.timezone.utc):%Y%m%dt%H%M%Sz}"
    folder = args.out / "tests" / f"speed-states-{stamp}"
    folder.mkdir(parents=True)
    log, rows, ended = Log(folder / "speed-state-test.txt"), [], "finished"
    log.say(f"started {stamp}. About {30 * args.rounds} minutes. The tray opens and closes by itself: keep it clear.")

    def stop(number, _frame):
        raise Stop(f"stopped by {signal.Signals(number).name}")
    for s in STOPS:
        signal.signal(s, stop)
    awake = None
    if drive is None and shutil.which("systemd-inhibit"):
        awake = subprocess.Popen(["systemd-inhibit", "--what=sleep:idle", "--who=speed-state-test",
                                  "--why=a test is reading a disc", "sleep", "4h"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
    try:
        run(drive or Drive(args.device), args, folder, log, rows, sleep)
    except (Stop, OSError) as exc:
        ended = f"STOPPED EARLY: {exc}"
        log.say(ended)
    finally:
        if awake:
            try:
                os.killpg(awake.pid, signal.SIGTERM)
            except OSError:
                pass
    if rows:
        (folder / "results.tsv").write_text(
            "\t".join(COLUMNS) + "\n" + "".join("\t".join(str(r[c]) for c in COLUMNS) + "\n" for r in rows),
            encoding="utf-8")
        log.say()
        for line in summary(rows):
            log.say(line)
    log.say()
    log.say(ended)
    log.file.close()
    target = args.out / "bundles" / f"{folder.name}.tar.gz"
    target.parent.mkdir(exist_ok=True)
    if pack(folder, target):
        shutil.rmtree(folder)  # this test's own working folder, now in the one file
    tell(f"\nUPLOAD THIS ONE FILE: {target}")
    if drive is None and shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", str(target.parent)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0 if ended == "finished" else 1


if __name__ == "__main__":
    sys.exit(main())
