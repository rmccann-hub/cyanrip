#!/usr/bin/env python3
"""Personal details stay out of what the filing and export tools write.

The owner's rule of 2026-10-12: home-folder paths become ~, the hostname
becomes host, and the owner's real name is not written, in new evidence and
laps, through the export or filing tools; the shared protocol's wire values
are left as they are. tools/redact.py is the one implementation;
tools/ingest-bundle.py applies it to what it files and tools/rig-check.py to
what it writes. Each case below is one way that could be wrong.

The names and hosts here are invented. A test that needed the owner's real
details to run would be the thing the rule forbids.

Usage: redaction.py <cyanrip binary>

Meson gives the binary it built, and a path that is not a file then fails.
Run by hand with no argument, ./build/src/cyanrip is tried; if it is not
there, every check that needs no binary still runs, and a run where they
pass exits 77, skipped, not 0: the -Y half was not tested (review C).
"""

import hashlib
import importlib.util
import io
import os
import pathlib
import re
import socket
import subprocess
import sys
import tarfile
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import redact  # noqa: E402

GIVEN = len(sys.argv) > 1
CRIP = sys.argv[1] if GIVEN else str(ROOT / "build" / "src" / "cyanrip")
failures = 0
unprobed = []


def check(cond, msg):
    global failures
    if not cond:
        failures += 1
        print(f"FAIL: {msg}")


def sha(b):
    return hashlib.sha256(b).hexdigest()


NAME = "Alice Example"
HOST = "workstation-07.lan"
WIRE = "HANDSHAKE-READY-TO-READ: yes — operator (alice), /home/alice\n"

# ---- 1. redact() itself -------------------------------------------------
TEXT = (f"host:            Linux {HOST} 6.1.0-x #1 SMP\n"
        "appimage: /var/home/alice/Applications/p.AppImage\n"
        "rips in /home/alice/Music and /Users/alice/Desktop\n"
        "C:\\Users\\alice\\Music\n"
        f"reviewed on workstation-07 by {NAME}\n"
        + WIRE +
        "/mnt/home/data, workstation-07-backup, http://localhost:8080\n")
new, rep = redact.redact(TEXT, names=[NAME])
check("alice" not in "".join(l for l in new.splitlines(True) if not l.startswith("HANDSHAKE-")),
      f"a home folder's owner survived:\n{new}")
check("~/Applications/p.AppImage" in new and "~/Music" in new
      and "~/Desktop" in new and "~\\Music" in new,
      f"what follows a home folder must be kept:\n{new}")
check("Linux host 6.1.0" in new and "reviewed on host by" in new,
      f"the hostname, and its short form elsewhere, must become host:\n{new}")
check("workstation-07-backup" in new,
      "a longer word that starts with the hostname is not the hostname")
check("/mnt/home/data" in new, "/home under another directory is no home folder")
check("localhost" in new, "localhost identifies nobody and stays")
check(f"by {redact.PLACEHOLDER_NAME}" in new and NAME not in new,
      f"the name from the local list must be replaced:\n{new}")
check(WIRE in new, "a HANDSHAKE- wire line must be left exactly as it was")
check(rep.wire_lines_kept == 1 and "1 HANDSHAKE- line(s) left" in rep.summary(),
      f"the kept wire line must be counted: {rep.summary()}")

_, rep = redact.redact(TEXT, names=None)
check(not rep.names_checked and "names not checked" in rep.summary(),
      f"with no local list the report must say the name was not checked, not "
      f"that there was none: {rep.summary()}")

# A JSON string spells a newline as the two characters backslash and n, so a
# path, hostname or name that starts a line inside one follows the letter n,
# and a boundary that reads n as part of a longer word lets it through.
# Platterpus's export kept a username that way (their round 35 lap 18 S9),
# and every boundary here had the same shape (S10).
JSON = (r'{"log": "start\n/home/alice/Music\nC:\\Users\\alice\\x\n'
        r'workstation-07 ripped\tAlice Example\r/Users/alice/y"}' "\n")
jnew, _ = redact.redact(JSON, hosts=[HOST], names=[NAME])
check("alice" not in jnew,
      f"a home folder after a JSON escape survived:\n{jnew}")
check("workstation-07" not in jnew,
      f"a hostname after a JSON escape survived:\n{jnew}")
check(NAME not in jnew,
      f"the owner's name after a JSON escape survived:\n{jnew}")
check(r"\n~/Music\n" in jnew and r"\r~/y" in jnew,
      f"the escape before a replaced path must be kept:\n{jnew}")
jfound = {k.split(" '")[0] for _, k in redact.findings(JSON, [NAME])}
check("home path" in jfound and "the owner's name" in jfound,
      f"findings() must see what follows a JSON escape: {jfound}")

same, rep = redact.redact_bytes(b"\xff\xfe binary /home/alice", names=None)
check(same == b"\xff\xfe binary /home/alice" and not rep.changed(),
      "bytes that are not UTF-8 are not rewritten")

found = redact.findings(TEXT, [NAME])
kinds = {k.split(" '")[0] for _, k in found}
check({"home path", "a hostname", "the owner's name"} <= kinds,
      f"findings() must see every kind: {found}")
check(not any(i == 6 for i, _ in found),
      f"findings() must skip the wire line: {found}")
check(not any(NAME in k for _, k in found),
      "findings() must not write the name it found")

# HOST_FIELD's whitespace stops at a line's end. With `\s*`, every line start
# under re.M scanned across every blank line after it, so a long run of them
# took minutes: 40,000 took about one, on 2026-11-03. The run must sit between
# two lines that are not fields: a field just after it was matched from the
# run's first line at once, and a field just before it swallowed the run in its
# trailing whitespace, and each version of this check that did either passed
# with the old pattern too. The field after them must still be found.
import time as _time
_blank = "x\n" + "\n" * 50000 + "y\nhost: boxy\n"
_t0 = _time.perf_counter()
_found = redact.hostnames_in(_blank)
_took = _time.perf_counter() - _t0
check(_found == {"boxy"} and _took < 5.0,
      f"a host field after 50,000 blank lines: found {_found} in {_took:.2f} s")

# findings() looks line by line only for a kind whose literal the whole text
# holds (HOME_LITERALS, KEY_FLAG). Each text here holds one kind and nothing
# else, so dropping any literal from its gate fails exactly one of them. The
# last is the AcoustID flag with U+017F for its s, which `(?i)` folds to s and
# str.lower() does not, so a gate written with lower() misses it.
for alone, kind in (
        ("ripped to /Users/alice/Music", "home path"),
        ("ripped to C:\\Users\\alice\\Music", "home path"),
        (r'{"out": "C:\\Users\\alice\\Music"}', "home path"),
        ("Invoked as:     cyanrip --acou\u017ftid-key AbC123 -N",
         "an AcoustID key")):
    got = [k.split(" '")[0] for _, k in redact.findings(alone)]
    check(got == [kind], f"findings() must see {kind} alone in {alone!r}: {got}")

# Review C 1.4: an AcoustID key in a log an older build wrote, bare, quoted
# or JSON-escaped, is withheld; one already withheld is left alone
for given, want in (
        ("Invoked as:     cyanrip --acoustid-key AbC123 -o flac",
         "Invoked as:     cyanrip --acoustid-key [withheld] -o flac"),
        ('Invoked as:     cyanrip --acoustid-key "a b" -N',
         "Invoked as:     cyanrip --acoustid-key [withheld] -N"),
        ('  "invocation": "cyanrip --acoustid-key \\"a b\\" -o flac",',
         '  "invocation": "cyanrip --acoustid-key [withheld] -o flac",'),
        ("Invoked as:     cyanrip --acoustid-kye AbC123 -N",
         "Invoked as:     cyanrip --acoustid-kye [withheld] -N"),
        ("Invoked as:     cyanrip --AcoustID-Key=AbC123 -N",
         "Invoked as:     cyanrip --AcoustID-Key=[withheld] -N"),
        ('Invoked as:     cyanrip "--acoustid-key=a b" -N',
         'Invoked as:     cyanrip "--acoustid-key=[withheld]" -N'),
        ('  "invocation": "cyanrip \\"--acoustid-key=a b\\" -N",',
         '  "invocation": "cyanrip \\"--acoustid-key=[withheld]\\" -N",')):
    got, rep = redact.redact(given)
    check(got == want and rep.keys == 1 and rep.changed()
          and "1 AcoustID key(s)" in rep.summary(),
          f"the key must be withheld: {given!r} -> {got!r}")
    check([k for _, k in redact.findings(given)] == ["an AcoustID key"],
          f"findings() must see the key in {given!r}")
    check(redact.findings(got) == [],
          f"findings() must not see a withheld key: {got!r}")
for done in ("cyanrip --acoustid-key [withheld] -N",
             "cyanrip --acoustid-key=[withheld] -N",
             'cyanrip "--acoustid-key=[withheld]" -N'):
    _, rep = redact.redact(done)
    check(rep.keys == 0 and not rep.changed(),
          f"a withheld key is not withheld again: {done!r}")
same, rep = redact.redact("cyanrip -k 10 -N")
check(same == "cyanrip -k 10 -N" and rep.keys == 0,
      "-k is left alone: it was --stall-secs until 2026-10-12")

# Prose that names the flag keeps its next word; until 2026-11-03 the first
# lost its "or". A command line, a code span running cyanrip, or a value no
# prose word looks like is still a key, and a code span keeps its end.
for prose in ("via --acoustid-key or CYANRIP_ACOUSTID_KEY",
              "sent only when --acoustid-key gives a user key",
              "keep --acoustid-key. Then"):
    same, rep = redact.redact(prose)
    check(same == prose and rep.keys == 0 and redact.findings(prose) == [],
          f"prose naming the flag must keep its words: {prose!r} -> {same!r}")
for given, want in (
        ("$ cyanrip -N --acoustid-key abcdefgh",
         "$ cyanrip -N --acoustid-key [withheld]"),
        ("~/.local/bin/cyanrip --acoustid-key abcdefgh -N",
         "~/.local/bin/cyanrip --acoustid-key [withheld] -N"),
        ("Invoked as:     cyanrip --acoustid-key abcdefgh -N",
         "Invoked as:     cyanrip --acoustid-key [withheld] -N"),
        ("run `cyanrip -N --acoustid-key abcdefgh` first",
         "run `cyanrip -N --acoustid-key [withheld]` first"),
        ("set --acoustid-key Xy7kQ2 there",
         "set --acoustid-key [withheld] there"),
        ("`cyanrip --acoustid-key=AbC123` or `--acoustid-key AbC123`",
         "`cyanrip --acoustid-key=[withheld]` or `--acoustid-key [withheld]`")):
    got, rep = redact.redact(given)
    check(got == want and rep.keys == given.count("--acoustid"),
          f"the key must be withheld: {given!r} -> {got!r}")
    check(redact.findings(given) == [(1, "an AcoustID key")],
          f"findings() must see the key in {given!r}")

# A drive's serial number (the owner, 2026-12-21; Platterpus's round 46 lap 10
# S5): read from a GET CONFIGURATION reply's own structure, feature 0108h, and
# masked byte for byte as 2Ah, as hex and as text. The serial is invented.
SERIAL = b"Q7XSER004211"


def feature(code, ver, payload):
    return code.to_bytes(2, "big") + bytes([ver, len(payload)]) + payload


def reply(*features, cut=None):
    body = b"".join(features)
    b = (len(body) + 4).to_bytes(4, "big") + b"\x00\x00\x00\x08" + body
    return b[:cut] if cut else b


PROFILES = feature(0x0000, 3, b"\x00\x08\x01\x00\x00\x09\x00\x00")
CORE = feature(0x0001, 0x0B, b"\x00\x00\x00\x02\x01\x00\x00\x00")
SER = feature(0x0108, 3, SERIAL)
TAIL = feature(0x010A, 0, b"FDC\x00SDC\x00TOC\x00")
CONF = reply(PROFILES, CORE, SER, TAIL)
REC = ('{\n  "schema": "cyanrip-diagnostics/16",\n  "drive_declared": {\n    "configuration": {"answered":true,'
       f'"length":{len(CONF)},"truncated":false,"bytes":"{CONF.hex().upper()}"}}\n'
       "  }\n}\n")
MASKED_HEX = CONF.hex().upper().replace(SERIAL.hex().upper(), "2A" * len(SERIAL))
check(redact.drive_serials_in(REC) == {SERIAL},
      f"the serial is read from the reply: {redact.drive_serials_in(REC)}")
got, rep = redact.redact(REC)
check(MASKED_HEX in got and len(got) == len(REC) and rep.serials == 1
      and rep.changed() and "1 drive serial(s)" in rep.summary(),
      f"each byte of the serial becomes 2Ah and nothing else moves: "
      f"{rep.summary()}")
check(SERIAL.hex().upper() not in got, "the serial's hex was filed")
low, rep = redact.redact(REC.replace(CONF.hex().upper(), CONF.hex()))
check(MASKED_HEX.lower() in low and rep.serials == 1,
      "lower-case hex is masked in lower case")
found = redact.serial_findings(REC)
check(found == [(4, "a drive serial")]
      and not any(SERIAL.decode() in k for _, k in found),
      f"serial_findings() names the line and not the serial: {found}")
check(redact.serial_findings(got) == [], "a masked serial is not found again")
# Escaped inside a report's JSON, as a record travels in Platterpus's report
esc = '{"record": "' + REC.replace('"', '\\"').replace("\n", "\\n") + '"}'
got, rep = redact.redact(esc)
check(MASKED_HEX in got and rep.serials == 1,
      "a record escaped inside JSON is masked too")
# The serial as a field of a text line, with no reply beside it: a decoded
# reply's dump, as put it on our evidence twice in November, and udev's
DUMP = ("  Drive serial number feature\n"
        "    version=0, persist=1, current=1 [0x108]\n"
        "      Drive serial number: " + SERIAL.decode() + "\n")
got, rep = redact.redact(DUMP)
check(SERIAL.decode() not in got and rep.serials == 1
      and got.startswith("  Drive serial number feature\n    version=0,")
      and "Drive serial number: " + "*" * len(SERIAL) in got,
      f"a decoded reply's serial field is masked: {got!r}")
UDEV = ("E: ID_SERIAL=HL-DT-ST_BD-RE_BH16NS40_" + SERIAL.decode() + "\n"
        "E: ID_SERIAL_SHORT=" + SERIAL.decode() + "\n")
got, rep = redact.redact(UDEV)
check(SERIAL.decode() not in got and rep.serials == 2
      and "ID_SERIAL_SHORT=" + "*" * len(SERIAL) in got,
      f"udev's serial fields are masked: {got!r}")
# Named with no field and no reply, as prose quoting it: masked once the
# serial is known from the bundle, and left alone without it
PROSE = "the rip ran on " + SERIAL.decode() + " today\n"
got, rep = redact.redact(PROSE, serials={SERIAL})
check(SERIAL.decode() not in got and rep.serials == 1,
      f"a known serial is masked wherever it is named: {got!r}")
same, rep = redact.redact(PROSE)
check(same == PROSE and rep.serials == 0,
      "prose alone names no serial: nothing tells it from any other word")
check(redact.serial_findings(PROSE, {SERIAL}) == [(1, "a drive serial")],
      "serial_findings() finds a known serial's text")
for field in ("serial_number_masked: yes", "Serial: 42",
              "the serial number is printed: below",
              "Drive serial number feature"):
    same, rep = redact.redact(field + "\n")
    check(same == field + "\n" and rep.serials == 0,
          f"not a serial field: {field!r}")
# Nothing to hide, or nothing that is a reply
for why, text in (
        ("a drive that reports spaces", REC.replace(
            SERIAL.hex().upper(), "20" * len(SERIAL))),
        ("a serial already masked", got if False else REC.replace(
            SERIAL.hex().upper(), "2A" * len(SERIAL))),
        ("features out of order", REC.replace(
            CONF.hex().upper(), reply(PROFILES, SER, CORE, TAIL).hex().upper())),
        ("a length that counts too little", REC.replace(
            CONF.hex().upper(), (b"\x00\x00\x00\x10" + CONF[4:]).hex().upper())),
        ("descriptors that stop short of the end", REC.replace(
            CONF.hex().upper(), ((len(CONF) - 2).to_bytes(4, "big") + CONF[4:]
                                 + b"\x00\x00").hex().upper()))):
    same, rep = redact.redact(text)
    check(same == text and rep.serials == 0
          and redact.serial_findings(text) == [],
          f"{why}: nothing is masked or found")
# A reply cut short, as a record keeps one longer than its buffer
cut = reply(PROFILES, CORE, SER, TAIL, cut=len(CONF) - 6)
check(redact.drive_serials_in(cut.hex()) == {SERIAL},
      "a reply the length says was cut short is still read")
# Masked only on a byte boundary: a nibble off, it is other bytes
odd = "0" + SERIAL.hex() + "0" * 23
same, rep = redact.redact(odd, serials={SERIAL})
check(same == odd and rep.serials == 0,
      "the serial's hex a nibble off a byte boundary is not the serial")
# A short serial is masked as hex, never as text
short = reply(PROFILES, CORE, feature(0x0108, 3, b"2024"), TAIL)
got, rep = redact.redact(short.hex() + "\nmade in 2024\n")
check("made in 2024" in got and b"2024".hex() not in got.split("\n")[0]
      and rep.serials == 1,
      f"a four-character serial is masked as hex only: {got!r}")
# A wire line keeps its bytes, and is counted
wire = "HANDSHAKE-NOTE: " + CONF.hex().upper() + "\n"
same, rep = redact.redact(wire)
check(same == wire and rep.wire_lines_kept == 1 and rep.serials == 0,
      "a HANDSHAKE- line holding a serial is left as it is, and counted")

with tempfile.TemporaryDirectory() as d:
    p = pathlib.Path(d) / "names"
    p.write_text("# a comment\n\n" + NAME + "\n", encoding="utf-8")
    check(redact.local_names(p) == [NAME], "the local list reads one name a line")
    check(redact.local_names(pathlib.Path(d) / "absent") is None,
          "no list is None, not an empty list")

# ---- 2. tools/ingest-bundle.py ------------------------------------------
golden = (ROOT / "docs" / "golden-reference.log").read_bytes()
check(b"/home/" in golden and b"Log FUN512: " in golden,
      "the golden reference must be a signed log with a home path in it, or "
      "the -Y case below tests nothing")
tampered = golden.replace(b"Ripping errors: 0", b"Ripping errors: 9", 1)
check(tampered != golden, "the tampering did not land")

files = {
    "session/MANIFEST.txt": (f"host:            Linux {HOST} 6.1.0-x #1 SMP\n"
                             "appimage:        /var/home/alice/Applications/p.AppImage\n").encode(),
    "session/transcript.txt": (b"[  OK  ] copied to /home/alice/rips\n"
                               b"[  OK  ] on workstation-07\n"
                               + f"[  OK  ] reviewed by {NAME}\n".encode()),
    "session/report.json": b'{"ok": true, "dir": "/var/home/alice/x"}',
    "session/lap.md": (WIRE + "and /home/alice/y\n").encode(),
    # A drive's serial, in a record's reply and named in a note that holds
    # neither reply nor field: the bundle's replies name it, so both are masked
    "session/drive-record.json": REC.encode(),
    "session/notes.txt": PROSE.encode(),
    "album/good/good.log": golden,
    "album/bad/bad.log": tampered,
    # Chase re-reads' logs, one a section, each after its header, argv and
    # exit status (2026-12-14's; Platterpus's round 46 lap 2 S12): -Y runs on
    # each section's own bytes, which its signature covers
    "album/chase/chase.platterpus-verified-read.txt": b"".join(
        b"=== Platterpus verified-read chase: track 3, attempt %d ===\n"
        b"argv: cyanrip -l 3\nexit status: 0\n" % k + log
        for k, log in ((1, golden), (2, golden))),
    "album/mixed/mixed.platterpus-verified-read.txt": b"".join(
        b"=== Platterpus verified-read chase: track 3, attempt %d ===\n"
        b"argv: cyanrip -l 3\nexit status: 0\n" % k + log
        for k, log in ((1, golden), (2, tampered))),
}


def make(members):
    d = pathlib.Path(tempfile.mkdtemp())
    p = d / "bundle.tar.gz"
    with tarfile.open(p, "w:gz") as tf:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return p


def ingest(archive, into, names):
    env = dict(os.environ, **{redact.NAMES_ENV: str(names)})
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "ingest-bundle.py"),
                        str(archive), "--into", str(into), "--cyanrip", CRIP],
                       capture_output=True, text=True, timeout=120, env=env, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    names = d / "names"
    names.write_text(NAME + "\n", encoding="utf-8")
    rc, out = ingest(make(files), d / "filed", names)
    filed = d / "filed"
    sums = (filed / "SHA256SUMS").read_text(encoding="utf-8")
    for name in files:
        f = filed / name
        if not f.exists():
            check(False, f"{name} was not filed")
            continue
        body = f.read_bytes()
        rest = b"".join(l for l in body.splitlines(True)
                        if not l.startswith(b"HANDSHAKE-"))
        check(b"/home/alice" not in rest and b"/var/home/" not in rest
              and b"/home/user/" not in rest,
              f"{name}: a home path was filed")
        check(b"workstation-07" not in body, f"{name}: the hostname was filed")
        check(NAME.encode() not in body, f"{name}: the owner's name was filed")
        check(SERIAL not in body and SERIAL.hex().encode() not in body.lower(),
              f"{name}: the drive's serial was filed")
        check(f"{sha(body)}  {name}\n" in sums,
              f"{name}: SHA256SUMS does not give the hash of the file as filed")
        if body != files[name]:
            check(f"the bundle's bytes were {sha(files[name])}" in sums,
                  f"{name}: a redacted file's original hash is not recorded")
    check(WIRE.encode() in (filed / "session/lap.md").read_bytes(),
          "the wire line must be filed exactly as delivered")
    check(MASKED_HEX.encode() in (filed / "session/drive-record.json").read_bytes(),
          "the record's reply must be filed with its serial masked, every other "
          "byte as delivered")
    check("1 drive serial(s) found in the bundle" in out,
          f"ingest must say it found the serial: {out[-900:]}")

    def verdict_for(name):
        lines = sums.splitlines()
        for i, l in enumerate(lines):
            if l.endswith(f"  {name}"):
                for k in lines[i + 1:i + 3]:
                    m = re.match(r"#   -Y on the bundle's bytes, before "
                                 r"redaction: (.*)$", k)
                    if m:
                        return m.group(1)
        return None

    if pathlib.Path(CRIP).is_file():
        check(verdict_for("album/good/good.log") == "verifies",
              f"the real signed log must verify before redaction: "
              f"{verdict_for('album/good/good.log')!r}\n{sums}")
        check((verdict_for("album/bad/bad.log") or "").startswith("does NOT verify"),
              f"a tampered log must not: {verdict_for('album/bad/bad.log')!r}")
        chase = "album/chase/chase.platterpus-verified-read.txt"
        mixed = "album/mixed/mixed.platterpus-verified-read.txt"
        check(verdict_for(chase) == "2 of 2 signed section(s) verify",
              f"each section of a sectioned file is checked on its own bytes: "
              f"{verdict_for(chase)!r}")
        check((verdict_for(mixed) or "").startswith(
                  "1 of 2 signed section(s) verify; does NOT verify"),
              f"a tampered section must not: {verdict_for(mixed)!r}")
        warned = re.search(r"WARNING: (\d+) cyanrip log\(s\) did not verify.*: (.*)$",
                           out, re.M)
        check(warned and mixed in warned.group(2) and chase not in warned.group(2),
              f"a sectioned file all of whose sections verify is not warned "
              f"of, and one with a section that does not is: {out[-900:]}")
    elif GIVEN:
        check(False, f"the cyanrip binary given, {CRIP}, is not a file")
    else:
        unprobed.append(f"no cyanrip binary at {CRIP}, so -Y was not run")
    check("THE OWNER'S NAME WAS NOT CHECKED" not in out,
          "with a list given, the name was checked")

    rc, out = ingest(make({"session/transcript.txt": b"[  OK  ] fine\n"}),
                     d / "filed2", d / "no-such-list")
    check("THE OWNER'S NAME WAS NOT CHECKED" in out,
          f"with no list, the run must say the name was not checked:\n{out[-800:]}")

# ---- 3. tools/rig-check.py writes through the same rule -----------------
spec = importlib.util.spec_from_file_location("rig_check", ROOT / "tools" / "rig-check.py")
rc_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc_mod)
home, hostname = str(pathlib.Path.home()), socket.gethostname()
with tempfile.TemporaryDirectory() as d:
    rc_mod.save(pathlib.Path(d), "out.txt",
                f"binary {home}/.local/bin/cyanrip on {hostname}\n")
    got = (pathlib.Path(d) / "out.txt").read_text(encoding="utf-8")
check(home not in got and "~/.local/bin/cyanrip" in got,
      f"rig-check must write its own home as ~: {got!r}")
if hostname and hostname.lower() not in ("host",):
    check(f" on {redact.PLACEHOLDER_HOST}\n" in got,
          f"rig-check must write its own hostname as host: {got!r}")

if failures:
    print(f"{failures} check(s) failed")
    sys.exit(1)
if unprobed:
    print("SKIP: every other check passed; UNPROBED: " + "; ".join(unprobed))
    sys.exit(77)
print("redaction: home folders, hostnames, the owner's name and a drive's "
      "serial stay out of what is filed and exported, and wire values stay as "
      "they are")
