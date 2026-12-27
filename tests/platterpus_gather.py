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

"""tools/platterpus-gather.sh, run on a home folder built here (US-67).

Our owner packs every rig test with this script (docs/OWNER-GUIDE.md), and
until this test its only runs were by hand, on 2026-12-05 (the docs audit's
finding 22). HOME and TMPDIR point into a temporary folder, so the script
never reads or writes the real home, and a stub xdg-open first on PATH
records the folder the script would have opened.

The home holds what the script looks for. Under ~/platterpus-rig/, one
session folder for each thing a session can leave: Platterpus's own test
bundle name, platterpusbundle<stamp>.tar.gz, at the session's top; a bundle
renamed on the way, in capitals and a folder down; a Disc census, which
makes no bundle, with its four text files, a track and a picture; a test
stopped before its bundle, with a text file of each other kind the script
takes; and a session from before the first run's look back of 24 hours.
Under ~/.local/share/platterpus/: the app log, a rotated log, the
drive-speed history, a file of neither kind, and two saved bundles, one
from now and one from two days ago.

The first run must leave one send file and its mark, print a line for each
session and the totals, and pack exactly the files it should, each byte for
byte as built here, with a SHA256SUMS that matches them. A second run after
a new session and a new saved bundle must take only those, and the app's
files again.

The script needs Bash 4.4 or later for `mapfile -d`, GNU date for `-d`, GNU
cp for `--parents` and GNU find for `-printf`, as the rig's Linux has; on a
machine without them, such as CI's macOS, this exits 77, skipped.
"""

import datetime
import hashlib
import os
import pathlib
import re
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "platterpus-gather.sh"
fails = 0


def check(ok, msg):
    global fails
    if ok:
        print(f"ok   {msg}")
    else:
        print(f"FAIL: {msg}")
        fails += 1


try:
    bash = subprocess.run(["bash", "-c", 'echo "${BASH_VERSINFO[0]} '
                           '${BASH_VERSINFO[1]}"'], capture_output=True,
                          text=True, encoding="utf-8", timeout=30).stdout
except (OSError, subprocess.SubprocessError):
    bash = ""
try:
    date = subprocess.run(["date", "--version"], capture_output=True,
                          text=True, encoding="utf-8", timeout=30).stdout
except (OSError, subprocess.SubprocessError):
    date = ""
try:
    find = subprocess.run(["find", "--version"], capture_output=True,
                          text=True, encoding="utf-8", timeout=30).stdout
except (OSError, subprocess.SubprocessError):
    find = ""
ver = tuple(int(x) for x in bash.split()) if re.fullmatch(
    r"\d+ \d+", bash.strip()) else ()
if ver < (4, 4) or "GNU coreutils" not in date or "GNU findutils" not in find:
    print(f"SKIP: the gather script needs Bash 4.4 or later, GNU coreutils "
          f"and GNU findutils, as the rig's Linux has; found Bash "
          f"{bash.strip() or 'none'}, {(date.splitlines() or ['no date'])[0]}"
          f", {(find.splitlines() or ['no find'])[0]}")
    sys.exit(77)


def stamp(t):
    """A session folder's time, as Platterpus names one and the script
    compares them."""
    return t.strftime("%Y%m%dt%H%M%Sz")


def build(base, files):
    for rel, data in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def gather(home, tmp, env):
    """One run of the script, as our owner runs it: (exit, stdout, stderr)."""
    r = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True,
                       encoding="utf-8", timeout=120, env=env, cwd=home)
    return r.returncode, r.stdout, r.stderr


def folder_opened(path):
    """What the stubbed xdg-open was given, once it has written it, with the
    file taken away. The script opens the folder from a detached child it does
    not wait for, so every run's write is waited for before the next run: one
    left behind lands in a later check, or in the temporary folder while it is
    being removed, which failed CI's fedora job on 2026-12-23."""
    for _ in range(100):
        if path.exists():
            got = path.read_text(encoding="utf-8")
            if got.endswith("\n"):
                path.unlink()
                return got
        time.sleep(0.1)
    return ""


def packed(path):
    """{path inside the send folder: bytes} for each file the send file
    holds, and the send folder's name."""
    out, tops = {}, set()
    with tarfile.open(path, "r:gz") as tar:
        for m in tar.getmembers():
            if (m.uname, m.gname, m.uid, m.gid) != ("", "", 0, 0):
                check(False, f"{m.name} names who ran the script: {m.uname}:{m.gname} "
                      f"{m.uid}:{m.gid}")
            top, _, rest = m.name.partition("/")
            tops.add(top)
            if m.isfile():
                out[rest] = tar.extractfile(m).read()
    return out, tops


def sums(data):
    """SHA256SUMS as {./path: hash}."""
    out = {}
    for line in data.decode("utf-8").splitlines():
        h, _, name = line.partition("  ")
        out[name] = h
    return out


def summary(stdout):
    m = re.search(r"^Packed (\d+) test session\(s\), (\d+) rip bundle\(s\), "
                  r"and from the app: (.*)$", stdout, re.M)
    return (int(m.group(1)), int(m.group(2)), set(m.group(3).split())) \
        if m else None


real_home = pathlib.Path(os.environ.get("HOME", "/nonexistent"))


def real_state():
    """What the script would have touched in the real home: its send folder."""
    send = real_home / "Downloads" / "output-gather"
    return sorted(os.listdir(send)) if send.is_dir() else None


before_real = real_state()
now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
ago = {h: now - datetime.timedelta(hours=h) for h in (1, 2, 3, 4, 30)}
A, B, C, D, OLD = (f"platterpustestsession{stamp(ago[h])}"
                   for h in (1, 2, 3, 4, 30))
bundle_a = f"platterpusbundle{stamp(ago[1])}.tar.gz"
bundle_b = f"Platterpus-Bundle-{stamp(ago[2]).upper()}.TAR.GZ"
diag = f"cyanrip-diagnostics-{stamp(ago[3]).upper()}.json"
RIG, DATA = "platterpus-rig", ".local/share/platterpus"
HOME_FILES = {
    # Platterpus's own name, at the session's top; a transcript beside it,
    # which the bundle already carries
    f"{RIG}/{A}/{bundle_a}": b"test bundle A\n",
    f"{RIG}/{A}/evidence/run/transcript.txt": b"carried in the bundle\n",
    # Renamed on the way, in capitals, a folder down
    f"{RIG}/{B}/evidence/{bundle_b}": b"test bundle B\n",
    f"{RIG}/{B}/evidence/run/report.json": b'{"ok": true}\n',
    # A Disc census: no bundle; its four text files, a track and a picture
    f"{RIG}/{C}/evidence/run/kernelcensus.txt": b"-- No entries --\n",
    f"{RIG}/{C}/evidence/run/report.json": b'{"ok": true, "pass": 18}\n',
    f"{RIG}/{C}/evidence/run/transcript.txt": b"cyanrip -I\n",
    f"{RIG}/{C}/rips/{diag}": b'{"drive": "BDR-209D"}\n',
    f"{RIG}/{C}/rips/track01.flac": b"fLaC audio\n",
    f"{RIG}/{C}/rips/cover.png": b"\x89PNG picture\n",
    # Stopped before its bundle: one text file of each other kind, and audio
    f"{RIG}/{D}/rips/stopped.log": b"cyanrip log\n",
    f"{RIG}/{D}/rips/stopped.cue": b"FILE x WAVE\n",
    f"{RIG}/{D}/rips/stopped.toc": b"CD_DA\n",
    f"{RIG}/{D}/notes.md": b"# notes\n",
    f"{RIG}/{D}/rips/tracks.tsv": b"1\t0\n",
    f"{RIG}/{D}/rips/probes.jsonl": b"{}\n",
    f"{RIG}/{D}/rips/track01.wav": b"RIFF audio\n",
    # Before the first run's look back of 24 hours
    f"{RIG}/{OLD}/platterpusbundle{stamp(ago[30])}.tar.gz": b"too old\n",
    # The app's folder
    f"{DATA}/log.txt": b"app log\n",
    f"{DATA}/log.txt.1": b"rotated app log\n",
    f"{DATA}/drive-speed-history.jsonl": b'{"kbps": 2469}\n',
    f"{DATA}/settings.json": b"{}\n",
    f"{DATA}/bundles/saved-now.tar.gz": b"saved now\n",
    f"{DATA}/bundles/saved-before.tar.gz": b"saved two days ago\n",
}
APP = {f"app/{n}": HOME_FILES[f"{DATA}/{n}"]
       for n in ("log.txt", "log.txt.1", "drive-speed-history.jsonl")}

with tempfile.TemporaryDirectory(prefix="cyanrip-gather-") as d:
    d = pathlib.Path(d)
    home, tmp, stub = d / "home", d / "tmp", d / "bin"
    for p in (home, tmp, stub):
        p.mkdir()
    build(home, HOME_FILES)
    old = time.time() - 2 * 86400
    os.utime(home / DATA / "bundles" / "saved-before.tar.gz", (old, old))
    opened = d / "xdg-open.args"
    (stub / "xdg-open").write_text('#!/bin/sh\nprintf \'%s\\n\' "$@" > '
                                   '"$XDG_OPEN_LOG"\n', encoding="utf-8")
    (stub / "xdg-open").chmod(0o755)
    env = dict(os.environ, HOME=str(home), TMPDIR=str(tmp),
               PATH=f"{stub}{os.pathsep}{os.environ.get('PATH', '')}",
               XDG_OPEN_LOG=str(opened))
    send = home / "Downloads" / "output-gather"

    # --- a mark from before 2026-12-26, when the folder was ~/platterpus-send,
    # is carried over, so nothing already sent is packed again; tried on a home
    # of its own, which nothing below reads
    moved = d / "moved"
    (moved / "platterpus-send").mkdir(parents=True)
    build(moved, HOME_FILES)
    (moved / "platterpus-send" / ".last-gather").write_text(
        "20990101t000000z\n", encoding="utf-8")
    rc, out, err = gather(moved, tmp, dict(env, HOME=str(moved)))
    check(rc == 0 and "Packed 0 test session(s)" in out,
          f"the old folder's mark is carried over: {rc} {out.strip()[-120:]}")
    check(folder_opened(opened) == f"{moved / 'Downloads' / 'output-gather'}\n",
          "and it opens that home's ~/Downloads/output-gather")

    # --- the first run: no mark, so it looks back 24 hours
    rc, out, err = gather(home, tmp, env)
    check(rc == 0, f"the first run exits 0: {rc} {err.strip()[-200:]}")
    m = re.search(r"^UPLOAD THIS ONE FILE: (.*/send-(\d{8}t\d{6}z)\.tar\.gz)$",
                  out, re.M)
    first = m.group(2) if m else None
    check(m is not None and m.group(1) == str(send / f"send-{first}.tar.gz"),
          f"it names one send file in ~/Downloads/output-gather: "
          f"{m.group(1) if m else out[-200:]}")
    check(sorted(os.listdir(send)) == [".last-gather", f"send-{first}.tar.gz"]
          and (send / ".last-gather").read_text(encoding="utf-8")
          == f"{first}\n",
          f"that folder holds the one send file and the mark of this run: "
          f"{sorted(os.listdir(send)) if send.is_dir() else 'no folder'}")
    lines = [ln for ln in out.splitlines() if ln.startswith("  ")]
    want = [f"  {D}: no bundle, so its 6 text file(s)",
            f"  {C}: no bundle, so its 4 text file(s)",
            f"  {B}: its bundle, {bundle_b}",
            f"  {A}: its bundle, {bundle_a}"]
    check(lines == want, f"it lists each session since the look back, oldest "
                         f"first, with what it took: {lines}")
    check(summary(out) == (4, 1, {"log.txt", "log.txt.1",
                                  "drive-speed-history.jsonl"}),
          f"and the totals: {summary(out)}")

    files, tops = packed(send / f"send-{first}.tar.gz") if first else ({}, set())
    expect = dict(APP)
    expect[f"sessions/{A}/{bundle_a}"] = HOME_FILES[f"{RIG}/{A}/{bundle_a}"]
    expect[f"sessions/{B}/{bundle_b}"] = HOME_FILES[
        f"{RIG}/{B}/evidence/{bundle_b}"]
    for rel, data in HOME_FILES.items():
        session, _, inner = rel[len(RIG) + 1:].partition("/")
        if rel.startswith(RIG) and session in (C, D) and not inner.endswith(
                (".flac", ".png", ".wav")):
            expect[f"sessions/{session}/{inner}"] = data
    expect["rip-bundles/saved-now.tar.gz"] = HOME_FILES[
        f"{DATA}/bundles/saved-now.tar.gz"]
    got = {k: v for k, v in files.items() if k != "SHA256SUMS"}
    check(tops == {f"send-{first}"}, f"the send file holds one folder, "
                                     f"send-<its time>: {sorted(tops)}")
    check(sorted(got) == sorted(expect),
          f"it packs the app's three files, each bundle and not the files "
          f"beside it, the census's and the stopped test's text files and no "
          f"audio or picture, and the bundle saved now: missing "
          f"{sorted(set(expect) - set(got))}, extra "
          f"{sorted(set(got) - set(expect))}")
    check(all(got[k] == v for k, v in expect.items() if k in got),
          "each byte for byte as built here")
    check(sums(files.get("SHA256SUMS", b"")) == {
        f"./{k}": hashlib.sha256(v).hexdigest() for k, v in expect.items()},
          "its SHA256SUMS gives each packed file's hash, and no other")
    check(os.listdir(tmp) == [], f"its temporary folder is gone: "
                                 f"{os.listdir(tmp)}")
    check(folder_opened(opened) == f"{send}\n",
          "it opens ~/Downloads/output-gather with xdg-open, stubbed here")

    # --- the second run, after its mark: only what came since
    while stamp(datetime.datetime.now(datetime.timezone.utc)) <= first:
        time.sleep(0.2)
    E = f"platterpustestsession{stamp(datetime.datetime.now(datetime.timezone.utc))}"
    bundle_e = f"platterpusbundle{E[len('platterpustestsession'):]}.tar.gz"
    build(home, {f"{RIG}/{E}/{bundle_e}": b"test bundle E\n",
                 f"{DATA}/bundles/saved-later.tar.gz": b"saved later\n"})
    rc, out, err = gather(home, tmp, env)
    m = re.search(r"^UPLOAD THIS ONE FILE: .*/send-(\d{8}t\d{6}z)\.tar\.gz$",
                  out, re.M)
    second = m.group(1) if m else None
    check(rc == 0 and second and second != first
          and sorted(os.listdir(send)) == sorted(
              [".last-gather", f"send-{first}.tar.gz", f"send-{second}.tar.gz"])
          and (send / ".last-gather").read_text(encoding="utf-8")
          == f"{second}\n",
          f"a second run adds its own send file beside the first and moves "
          f"the mark: exit {rc}, {sorted(os.listdir(send))}")
    check(folder_opened(opened) == f"{send}\n", "and opens the folder again")
    files, _ = packed(send / f"send-{second}.tar.gz") if second else ({}, set())
    got = sorted(k for k in files if k != "SHA256SUMS")
    check(got == sorted([*APP, f"sessions/{E}/{bundle_e}",
                         "rip-bundles/saved-later.tar.gz"])
          and summary(out) == (1, 1, {"log.txt", "log.txt.1",
                                      "drive-speed-history.jsonl"}),
          f"and takes only the session and the saved bundle since the first, "
          f"and the app's files again: {got}, {summary(out)}")

check(real_state() == before_real,
      f"the real home's ~/Downloads/output-gather is as it was: {real_state()}")

if fails:
    print(f"{fails} check(s) failed")
    sys.exit(1)
print("ok: the gather script packs one send file of what each session left")
