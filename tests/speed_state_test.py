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

"""tools/speed-state-test.py against a drive simulated here, and a stub cyanrip.

The tool changes a setting of our owner's drive and opens its tray, so what
matters is what it sends and what it leaves behind. No drive exists here, so a
class stands in for one: it holds the mode, the saved mode, the tray, the lock
and the state a load gives, as docs/rig-2026-12-26b-quietmode/ has them. The
stub writes the log and the record cyanrip would, with track 3 right at 14x
and track 5 right at 40x. That is the test's data and not a finding.

What each case holds:
  * a whole run loads three times in each mode, in turned order, reloads once
    more at the end, and counts each track under the state its record holds;
  * it leaves one file, whose archive matches its own checksums, and no audio;
  * the drive ends as it began after every ending: a run to the end, cyanrip
    failing, a tray that sticks, and a stop signal in the middle of a rip,
    when the reader is ended too;
  * nothing off the list is sent, and no saving form is on the list;
  * a drive that is not Pioneer's is sent nothing that changes it.
"""

import hashlib
import importlib.util
import os
import pathlib
import signal
import stat
import sys
import tarfile
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sst", ROOT / "tools" / "speed-state-test.py")
sys.dont_write_bytecode = True
sst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sst)

if not pathlib.Path("/proc/self/cmdline").exists():
    print("skipped: this system has no /proc, and the tool is for the rig's Linux")
    sys.exit(77)

fails = 0


def check(ok, msg):
    global fails
    print(("ok   " if ok else "FAIL: ") + msg, flush=True)
    fails += not ok


class FakeDrive:
    def __init__(self, state_file, vendor=b"PIONEER ", stuck_after=None):
        self.mode, self.saved, self.tray, self.locked = 2, 2, "closed", True
        self.vendor, self.stuck_after, self.state_file = vendor, stuck_after, state_file
        self.sent, self.loads, self.attention = [], [], True
        self.set_state(14)

    def set_state(self, x):
        self.state = x
        self.state_file.write_text(str(x), encoding="utf-8")

    def page(self):
        b = bytearray(b"\xff" * 256)
        b[2], b[3], b[9] = self.mode, self.saved, 0
        return bytes(b)

    def send(self, cdb, length=0):
        cdb = bytes(cdb)
        assert cdb in sst.ALLOWED, cdb.hex()
        self.sent.append(cdb)
        bad = sst.Reply(False, b"", (5, 0x53, 2))
        if cdb == sst.INQUIRY:
            return sst.Reply(True, b"\x05\x80\x05\x32\x5b\0\0\0" + self.vendor
                             + b"BD-RW   BDR-209D1.51".ljust(80), ())
        if cdb == sst.SETTINGS:
            return sst.Reply(True, self.page(), ())
        if cdb == sst.CAPABILITIES:
            kb = {14: 2469, 40: 7056, 126: 22160}[126 if self.tray == "open" else self.state]
            return sst.Reply(True, bytes(8) + b"\x2a\x42" + bytes(6) + kb.to_bytes(2, "big") + bytes(60), ())
        if cdb == sst.TEST_UNIT_READY:
            if self.tray == "open":
                return sst.Reply(False, b"", (2, 0x3A, 2))
            self.attention = not self.attention
            return sst.Reply(not self.attention, b"", (2, 4, 1) if self.attention else ())
        if cdb == sst.UNLOCK:
            self.locked = False
        elif cdb == sst.OPEN_TRAY:
            if self.locked or (self.stuck_after is not None and len(self.loads) >= self.stuck_after):
                return bad
            self.tray = "open"
        elif cdb == sst.CLOSE_TRAY:
            if self.tray == "open":
                self.loads.append(self.mode)
                self.set_state(40 if self.mode in (2, 3) else 14)
            self.tray, self.locked = "closed", True
        elif cdb[0] == 0xBB:
            self.mode = cdb[10] & 0x3F
        return sst.Reply(True, b"", ())


STUB = r'''#!{python}
import json, os, pathlib, signal, sys, time
a = sys.argv
state = int(open(os.environ["STUB_STATE"]).read())
name, record = a[a.index("-D") + 1], a[a.index("--diagnostics") + 1]
out = pathlib.Path(name); out.mkdir()
(out / "03 - Unknown track.flac").write_bytes(b"audio")
step = name.split("z-", 1)[1]  # without this run's own stamp
if os.environ.get("STUB_HANG") == step:
    def end(*_):
        time.sleep(0.5)  # cyanrip ends its log first, and a second Ctrl-C comes in that time
        (out / "Unknown disc.log").write_text("Rip completed:  no (interrupted by SIGTERM)\n")
        pathlib.Path(os.environ["STUB_ENDED"]).write_text(name)
        sys.exit(143)
    signal.signal(signal.SIGTERM, end)
    pathlib.Path(os.environ["STUB_ENDED"] + ".reading").write_text(str(os.getpid()))
    time.sleep(60)
if os.environ.get("STUB_FAIL") == step:
    print("Unable to open device"); sys.exit(74)
right = {{3: state == 14, 5: state == 40}}
text = "Tracks:\n"
for n in (3, 5):
    crc = {{3: "59D352DD", 5: "C96464AB"}}[n] if right[n] else "%08X" % (n * 1000 + len(os.listdir(".")))
    v = "accurately ripped, confidence 200" if right[n] else "not found, either a new pressing, or bad rip"
    text += (f"Track {{n}} read with no error reported.\n    Extraction speed:  3.0x\n\n  EAC CRC32:     {{crc}}\n"
             f"    AccurateRip v1:  00000000 ({{v}})\n    AccurateRip v2:  00000000 ({{v}})\n")
    if not right[n]:
        text += "    AccurateRip 450: 00000000 (matches AccurateRip, confidence 200, one frame only; whole-track checksums not found)\n"
(out / "Unknown disc.log").write_text(text)
perf = lambda x: {{"read_performance": {{"descriptors": [{{"end_kb_per_s": {{14: 2469, 40: 7056}}[x]}}]}}}}
late = 14 if os.environ.get("STUB_FALLS") == step else state
json.dump({{"drive_declared": {{**perf(state), "declared_at_exit": perf(late)}}}}, open(record, "w"))
'''


# The rig's cyanrip command is a wrapper round a container: the reader is no
# child of it that a signal reaches, and /proc shows it as `cyanrip`.
WRAPPER = r'''#!/bin/bash
trap '' TERM
setsid bash -c 'exec -a /usr/local/bin/cyanrip "$@"' _ {python} "$0.real" "$@" &
wait
'''


def case(tmp, name, env=None, wrapped=False, meanwhile=None, **drive_args):
    """One run of the tool's main(); (exit code, drive, output folder, text)."""
    home = tmp / name
    home.mkdir()
    stub = home / "cyanrip"
    real = home / "cyanrip.real" if wrapped else stub
    real.write_text(STUB.format(python=sys.executable), encoding="utf-8")
    if wrapped:
        stub.write_text(WRAPPER.format(python=sys.executable), encoding="utf-8")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    for k in ("STUB_HANG", "STUB_FAIL", "STUB_FALLS"):
        os.environ.pop(k, None)
    os.environ.update({"STUB_STATE": str(home / "state"), "STUB_ENDED": str(home / "ended"), **(env or {})})
    drive = FakeDrive(home / "state", **drive_args)
    out = home / "Downloads" / "output-speed-states"
    if meanwhile:
        other = threading.Thread(target=meanwhile, args=(home / "ended.reading",), daemon=True)
        other.start()
    code = sst.main(["--cyanrip", str(stub), "--out", str(out)], drive=drive, sleep=lambda s: None)
    if meanwhile:
        other.join()  # its second signal lands in this case, never in the next
    for s in sst.STOPS:
        signal.signal(s, signal.SIG_DFL)
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    text = ""
    if len(files) == 1 and files[0].endswith(".tar.gz"):
        with tarfile.open(out / files[0]) as tar:
            named = {(m.uname, m.gname, m.uid, m.gid) for m in tar.getmembers()} - {("", "", 0, 0)}
            check(not named, f"no member of the packed file names who ran the test: {named}")
            tar.extractall(home / "got", filter="data") if sys.version_info >= (3, 12) else tar.extractall(home / "got")
        text = next((home / "got").glob("*/speed-state-test.txt")).read_text(encoding="utf-8")
    return code, drive, files, home / "got", text


def as_it_began(drive):
    return (drive.mode, drive.saved, drive.tray) == (2, 2, "closed")


with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td)
    saving = [c.hex() for c in sst.ALLOWED if c[0] == 0xBB and c[10] & 0x40]
    check(not saving, "no command on the list saves a mode")
    check(all(c[0] in (0x00, 0x12, 0x3C, 0x5A, 0x1E, 0x1B, 0xBB) for c in sst.ALLOWED)
          and not any(c[0] == 0x3C and c[2] != 0xF4 for c in sst.ALLOWED),
          "the list holds seven kinds of command, and reads the settings buffer alone")
    try:
        sst.Drive("/dev/null").send(bytes([0xBB, 0, 0, 0, 0xFE, 0, 0, 0, 0, 0, 0xC2, 0]))
        check(False, "a saving command is refused before it is sent")
    except AssertionError:
        check(True, "a saving command is refused before it is sent")
    if sys.maxsize > 2 ** 32:
        import ctypes
        check(ctypes.sizeof(sst.SgIoHdr) == 88, "sg_io_hdr is the kernel's 88 bytes")

        def ioctl(_fd, request, h, seen=[]):
            """What the kernel does with the header: reads the command, answers."""
            cdb = ctypes.string_at(h.cmdp, h.cmd_len)
            seen.append(cdb)
            if len(seen) == 1:  # news first, which send() asks again after
                ctypes.memmove(h.sbp, bytes([0x70, 0, 6, 0, 0, 0, 0, 10, 0, 0, 0, 0, 0x28, 0]), 14)
                h.status, h.sb_len_wr = 2, 14
            else:
                ctypes.memmove(h.dxferp, bytes(range(200)), 200)
                h.resid = h.dxfer_len - 200
            assert request == 0x2285 and cdb == sst.SETTINGS and h.dxfer_direction == -3, cdb
        real_ioctl, sst.fcntl.ioctl = sst.fcntl.ioctl, ioctl
        got = sst.Drive("/dev/null").send(sst.SETTINGS, 256)
        sst.fcntl.ioctl = real_ioctl
        check(got == sst.Reply(True, bytes(range(200)), ()),
              "a command is asked again after a UNIT ATTENTION, and its reply is cut to what came")

    code, drive, files, got, text = case(tmp, "whole")
    check(code == 0 and drive.loads == [3, 1, 1, 3, 3, 1, 2],
          f"a whole run loads each mode three times, in turned order, then its own once more: {drive.loads}")
    check(as_it_began(drive) and "the same as at the start" in text, "the drive ends as it began")
    check(len(files) == 1, f"one file is left in the output folder: {files}")
    inside = {p.relative_to(got).as_posix().split("/", 1)[1]: p for p in got.rglob("*") if p.is_file()}
    sums = dict(reversed(line.split("  ", 1)) for line in inside["SHA256SUMS"].read_text(encoding="utf-8").splitlines())
    check(len(sums) == len(inside) - 1 and all(
        hashlib.sha256(inside[n].read_bytes()).hexdigest() == h for n, h in sums.items()),
        f"its {len(sums)} files match the SHA256SUMS packed with them")
    check(not [n for n in inside if n.endswith(".flac")], "no audio is packed or left")
    rows = inside["results.tsv"].read_text(encoding="utf-8").splitlines()
    check(len(rows) == 1 + 48, f"48 reads are in results.tsv: {len(rows) - 1}")
    table = [line.split()[1:] for line in text.splitlines() if line[11:].lstrip()[:1] in ("3", "5")
             and "x " in line and len(line.split()) == 6]
    check(table == [["3", "14x", "12", "12", "1"], ["3", "40x", "12", "0", "12"],
                    ["5", "14x", "12", "0", "12"], ["5", "40x", "12", "12", "1"]],
          f"each track is counted under the state its record holds: {table}")

    code, drive, files, got, text = case(tmp, "falls", {"STUB_FALLS": "round1-persistent-quiet-2"})
    check(code == 0 and "not counted: 2 read(s) whose state moved" in text,
          "a rip whose state fell is counted with neither")

    code, drive, files, got, text = case(tmp, "fails", {"STUB_FAIL": "round1-performance-1"})
    check(code == 1 and as_it_began(drive) and "exit code 74 on speed-states-" in text and "z-round1-performance-1;" in text and len(files) == 1,
          "cyanrip failing stops the test, says so, and the drive is put back")

    code, drive, files, got, text = case(tmp, "stuck", stuck_after=1)
    check(code == 1 and as_it_began(drive) and "the tray would not open: refused, sense 5/53/02" in text,
          "a tray that sticks stops the test, and the mode is put back")

    def interrupt(reading):
        for _ in range(600):
            if reading.exists() and reading.read_text(encoding="utf-8"):
                break
            time.sleep(0.05)
        os.kill(os.getpid(), signal.SIGINT)
        time.sleep(0.05)
        os.kill(os.getpid(), signal.SIGINT)
    for name, wrapped in (("stopped", False), ("wrapped", True)):
        began = time.monotonic()
        code, drive, files, got, text = case(
            tmp, name, {"STUB_HANG": "round1-performance-2"}, wrapped, interrupt)
        check(code == 1 and as_it_began(drive) and "stopped by SIGINT" in text and len(files) == 1,
              f"Ctrl-C twice in the middle of a rip ({name}): the drive is put back and the file is packed")
        check((tmp / name / "ended").exists() and time.monotonic() - began < 45,
              f"and the reader ({name}) was ended by SIGTERM, with its log")

    code, drive, files, got, text = case(tmp, "other", vendor=b"HL-DT-ST")
    check(code == 1 and set(drive.sent) == {sst.INQUIRY} and "not a Pioneer drive" in text,
          "another maker's drive is only asked its name")

    check(sst.program(["/bin/sh", "/home/u/.local/bin/cyanrip", "-I"]) == "cyanrip"
          and sst.program(["/usr/bin/python3.14", "-m", "platterpus"]) == "platterpus"
          and sst.program(["dolphin", "/home/u/platterpus-rig"]) == "dolphin",
          "a wrapper or an interpreter is named for what it runs, and a file manager is not Platterpus")

print(f"{fails} failure(s)")
sys.exit(bool(fails))
