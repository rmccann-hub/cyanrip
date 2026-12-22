#!/usr/bin/env python3
"""Keep personal details out of what is committed: one implementation, used by
the tools that file evidence and export it.

THE RULE, the owner's, 2026-10-12, word for word:

    "From now on, keep personal details out of anything newly committed:
    home-folder paths become ~, the hostname becomes host, and the owner's
    real name isn't written. Apply this to new evidence and laps, through the
    export or filing tools rather than by hand. Leave the shared protocol
    document's wire values as they are unless both sides agree to change them.
    History stays as it is."

So this module is called by tools/ingest-bundle.py when it files a bundle and
by tools/rig-check.py when it writes its outputs, and tests/personal_details.py
checks what is newly committed. Nothing here touches a file already in the
repository.

WHAT IT REPLACES, and how each is known rather than guessed:

  * A HOME-FOLDER PATH -- `/home/<name>`, `/var/home/<name>` (an rpm-ostree
    system's real home, which the rig is), `/Users/<name>`, and
    `C:\\Users\\<name>` -- becomes `~`, with whatever follows it kept. The
    shape is the evidence: no list of user names is needed, so none is
    written anywhere.
  * A HOSTNAME becomes `host`. A hostname is not recognisable by its shape,
    so it is read from the material itself -- the second field of a
    `uname -a` line (`Linux <host> <release>`), and `host:`/`hostname:`
    fields -- plus any the caller knows exactly, as rig-check does from
    socket.gethostname(). It is never taken from a list in this repository:
    a list of the owner's hostnames would be the thing the rule forbids.
    Each is replaced as a whole word, case and all, with its short form
    before the first dot too.
  * THE OWNER'S REAL NAME becomes `the owner`, and only from a list kept
    OUTSIDE the repository: the file named by $CYANRIP_REDACT_NAMES, else
    ~/.config/cyanrip/redact-names, one name per line. Without one the name
    cannot be checked, and the report says exactly that: `unknown` and `none
    found` are different claims.

  * A DRIVE'S SERIAL NUMBER, from the owner's word of 2026-12-21, "Hide it
    from now on", given for Platterpus's filings and asked of ours by their
    round 46 lap 10 S5. A drive reports it in GET CONFIGURATION's feature
    0108h, *Logical Unit Serial Number*, and cyanrip's `--diagnostics` record
    keeps that reply raw, as hex. The serial is read from the reply's own
    structure (drive_serials_in() says how), never from a list, and every
    byte of it becomes `*` (2Ah), as Platterpus's masker does: the reply keeps
    its length and every other byte, so a reader of the record still reads
    every feature. A text line that gives it as a field is read too, as
    HOST_FIELD reads a hostname: a decoded reply's `Drive serial number: X`,
    which put it on our evidence branch twice in November without the hex
    beside it, and udev's `ID_SERIAL_SHORT=X`. Once known, the serial is
    masked as hex anywhere a run of hex holds it on a byte boundary, and as
    text when it is at least SERIAL_TEXT_MIN characters long. A drive that
    reports no serial (spaces or zeros) has nothing to hide. Spaced or
    line-wrapped hex is not read; none of the 7,640 files on our evidence
    branch on 2026-12-22 held the serial that way.

WHAT IT LEAVES ALONE: a line that begins `HANDSHAKE-` is a wire value of the
shared protocol (`HANDSHAKE-READY-TO-READ: yes -- operator (...)`), and the
rule leaves those as they are unless both sides agree. Such a line is copied
unchanged, whatever it holds, and counted so a reader can see it was skipped.

A redacted file is no longer the bytes that were delivered, so whoever calls
this must record both hashes. A cyanrip log also stops verifying with -Y once
a path inside it changes; tools/ingest-bundle.py runs -Y on the original
first and records the verdict.
"""

import os
import pathlib
import re

# A value can follow a JSON escape, which spells a newline as backslash and
# n: the n is then no part of a longer word, so each boundary below also
# accepts an escape before it. Platterpus's export kept a username after one
# (their round 35 lap 18 S9), and every boundary here had the same shape (S10).
AFTER_ESCAPE = r"(?<=\\[nrtbf])"

HOME_PATH = re.compile(
    r"(?:(?<![\w.~-])|" + AFTER_ESCAPE + r")(?:/var)?/home/[^/\s\"'<>|:;,)\]]+"
    r"|(?:(?<![\w.~-])|" + AFTER_ESCAPE + r")/Users/[^/\s\"'<>|:;,)\]]+"
    r"|(?:\b|" + AFTER_ESCAPE + r")[A-Za-z]:\\\\?Users\\\\?[^\\\s\"'<>|:;,)\]]+")

# `Linux <host> <release>` from `uname -a`, and a `host:`/`hostname:` field.
UNAME = re.compile(r"\b(?:Linux|Darwin|FreeBSD)\s+([A-Za-z0-9][A-Za-z0-9._-]*)"
                   r"\s+\d+\.\d+")
# Whitespace that stops at a line's end. `\s` matches a newline too, and with
# re.M every line start is a start position, so `^\s*` ran from each one
# across every blank line after it: quadratic in a run of blank lines, 0.4 s
# for 4,000 of them and a minute for 40,000 (measured 2026-11-03). What it no
# longer reads is a value on the line after its `host:` key; of the 3,390
# filed and tracked texts compared that day, none held one, and none read
# differently.
_SP = r"[^\S\n]*"
HOST_FIELD = re.compile(r"^" + _SP + r"\"?(?:host|hostname|node)\"?" + _SP +
                        r"[:=]" + _SP + r"\"?([A-Za-z0-9][A-Za-z0-9._-]*)\"?" +
                        _SP + r"$",
                        re.M | re.I)

WIRE = re.compile(r"^HANDSHAKE-[A-Z0-9-]+:")

# An AcoustID key given on the command line, as `Invoked as:` and the
# diagnostics record's `invocation` print it, bare or quoted. cyanrip withholds
# it itself once review C item 1.4 is fixed; this is the second line, for a log
# an older build wrote. Already withheld is not matched again. Any spelling of
# the flag, in any case, as the binary withholds it: a misspelt one genopt
# refused, and the `--flag=value` form, quoted whole when the value has a
# space. Not upstream's -k, which the binary also withholds after: in a log
# from before 2026-10-12 it was --stall-secs, and its value no secret. A value
# never takes a backtick, so a key in a Markdown code span keeps the span's end.
ACOUSTID_KEYS = (
    re.compile(r'((?:\\"|")--(?i:acoustid)[\w-]*=)(?!\[withheld\])'
               r'((?:(?!\\?").)+)'),
    re.compile(r'(--(?i:acoustid)[\w-]*=)(?!\[withheld\])([^\s"\\`]+)'),
)
# The flag and its value as two words. On a command line the next word is the
# key whatever it looks like; in prose it is prose, and until 2026-11-03 a lap
# saying "via --acoustid-key or CYANRIP_ACOUSTID_KEY" lost its "or". So outside
# a command line a value is withheld only when no prose word looks like it:
# quoted, or holding anything but lower-case letters and closing punctuation.
# A key of lower-case letters alone in prose is the one this misses; a line of
# prose that begins with `cyanrip ` is taken for a command, and loses a word.
SPACED_KEY = re.compile(r'(--(?i:acoustid)[\w-]*\s+)(?!\[withheld\])'
                        r'(\\"(?:(?!\\").)*\\"|"[^"]*"|[^\s"\\`]+)')
PROSE_WORD = re.compile(r"[a-z]+[.,;:!?)]*")
# A command line: the log's `Invoked as:`, the record's `invocation`, or a line
# that runs cyanrip, by any path, after an optional shell prompt.
COMMAND_LINE = (
    re.compile(r"Invoked as:"),
    re.compile(r'"invocation"\s*:'),
    re.compile(r"^\s*(?:[$#>+]\s+)?(?:\S*/)?cyanrip(?:\.exe)?\s"),
)
# ...or a Markdown code span that does, in a line of prose.
COMMAND_SPAN = re.compile(r"`(?:[^`\s]*/)?cyanrip(?:\.exe)?\s[^`]*`")
PLACEHOLDER_KEY = "[withheld]"


def withhold_keys(line):
    """`line` with each AcoustID key in it withheld, and how many were."""
    total = 0
    for r in ACOUSTID_KEYS:
        line, n = r.subn(lambda m: m.group(1) + PLACEHOLDER_KEY, line)
        total += n
    command = any(r.search(line) for r in COMMAND_LINE)
    spans = [m.span() for m in COMMAND_SPAN.finditer(line)]
    spaced = 0

    def one(m):
        nonlocal spaced
        if (command or any(a <= m.start() < b for a, b in spans)
                or not PROSE_WORD.fullmatch(m.group(2))):
            spaced += 1
            return m.group(1) + PLACEHOLDER_KEY
        return m.group(0)

    line = SPACED_KEY.sub(one, line)
    return line, total + spaced

NAMES_ENV = "CYANRIP_REDACT_NAMES"
NAMES_FILE = pathlib.Path.home() / ".config" / "cyanrip" / "redact-names"

PLACEHOLDER_HOST = "host"
PLACEHOLDER_NAME = "the owner"


def local_names(path=None):
    """The owner's names, from a file outside the repository, or None when
    there is no such file -- which is "not checked", not "none"."""
    p = path or os.environ.get(NAMES_ENV) or NAMES_FILE
    p = pathlib.Path(p).expanduser()
    if not p.is_file():
        return None
    names = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names.append(line)
    return names


# Names every machine answers to, which identify nobody.
NOT_PERSONAL = {PLACEHOLDER_HOST, "localhost", "localhost.localdomain"}


def hostnames_in(text):
    """Hostnames the material names about itself."""
    found = set(UNAME.findall(text)) | set(HOST_FIELD.findall(text))
    return {h for h in found if h.lower() not in NOT_PERSONAL}


def _forms(host):
    """A hostname and its short form, longest first, so the FQDN goes whole."""
    forms = {host}
    short = host.split(".")[0]
    if short:
        forms.add(short)
    return sorted(forms, key=len, reverse=True)


# GET CONFIGURATION's Logical Unit Serial Number feature, and the byte each
# of its serial's bytes becomes. tests/personal_details.py finds the commit
# that added SERIAL_FEATURE here and holds what was filed after it to the
# rule: change this line and that commit moves.
SERIAL_FEATURE = 0x0108
SERIAL_MASK = 0x2A
# A serial shorter than this is not masked as text: four digits are a year in
# a log as often as they are a serial. As hex it is masked whatever its length.
SERIAL_TEXT_MIN = 6
# A run of hex long enough to hold a reply's 8-byte header and one feature
# header: a record keeps each reply as one such run, and an escaped record
# inside a report's JSON does too.
HEX_RUN = re.compile(r"[0-9A-Fa-f]{24,}")
# A line giving a serial number as its field: `Drive serial number: X` as a
# decoded GET CONFIGURATION reply prints feature 0108h, `Unit serial number:
# X`, `E: ID_SERIAL_SHORT=X` from udev. The value is the whole rest of the
# line, so a word that merely follows `serial` in prose is not one.
SERIAL_FIELD = re.compile(
    r"^" + _SP + r"(?:E:" + _SP + r")?[\w. -]*?serial(?:[ _]?(?:number|no|short))?"
    + _SP + r"[:=]" + _SP + r"\"?([A-Za-z0-9][A-Za-z0-9._-]{5,})\"?" + _SP + r"$",
    re.M | re.I)


def _config_serial_fields(b):
    """The serial field of each feature 0108h in `b`, read as a GET
    CONFIGURATION reply, as bytes; [] when `b` is not one.

    Read from the structure MMC gives the reply, and nothing else: a 4-byte
    data length counting what follows it, which a reply kept in full fills and
    a truncated one exceeds; then, from byte 8, feature descriptors in
    ascending feature-code order, each a 2-byte code, a byte of version and
    flags, and a byte giving how many bytes follow. A run of hex is read as a
    reply only when its descriptors step exactly to its end, or past it in a
    reply the length says was cut short: a run that is anything else almost
    never does both."""
    if len(b) < 12:
        return []
    data_len = int.from_bytes(b[0:4], "big")
    if data_len < 4 or data_len + 4 < len(b):
        return []
    fields, off, prev = [], 8, -1
    while off + 4 <= len(b):
        code = int.from_bytes(b[off:off + 2], "big")
        if code <= prev:
            return []
        add = b[off + 3]
        if code == SERIAL_FEATURE:
            fields.append(bytes(b[off + 4:off + 4 + add]))
        prev, off = code, off + 4 + add
    if off != len(b) and not (off > len(b) and data_len + 4 > len(b)):
        return []
    return fields


def _worth_hiding(field):
    """A serial field that names a drive: not one already masked, and not the
    spaces or zeros of a drive that reports none."""
    return bool(field) and not set(field) <= {SERIAL_MASK, 0x20, 0x00}


def drive_serials_in(text):
    """Each drive serial the text's GET CONFIGURATION replies report, as the
    serial field's bytes, and each a line gives as a field (SERIAL_FIELD):
    what redact() masks, and what a caller gathers across a bundle, so a file
    that names the serial with neither (a log quoting it) is masked too."""
    found = set()
    for m in HEX_RUN.finditer(text):
        h = m.group(0)
        b = bytes.fromhex(h[:len(h) - len(h) % 2])
        found.update(f for f in _config_serial_fields(b) if _worth_hiding(f))
    if "serial" in text.lower():
        found.update(v.encode("ascii") for v in SERIAL_FIELD.findall(text))
    return found


def _serial_text(field):
    """The serial as a person reads it, for its text form: its bytes without
    the padding a drive adds, or None when that is not plain printable ASCII
    of at least SERIAL_TEXT_MIN characters."""
    t = field.strip(b" \x00")
    if len(t) < SERIAL_TEXT_MIN or not all(0x21 <= c <= 0x7e for c in t):
        return None
    return t.decode("ascii")


def _serial_patterns(serials):
    """(hex pattern, its masked spelling's length, text pattern or None) for
    each serial, longest first."""
    out = []
    for f in sorted(serials, key=len, reverse=True):
        t = _serial_text(f)
        out.append((f.hex(), re.compile(
            r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])")
            if t else None))
    return out


def _mask_hex_run(run, hexes):
    """`run` with each serial's hex masked where it starts on a byte boundary
    of the run, in the run's own case; and how many were."""
    low, n = run.lower(), 0
    for h in hexes:
        start = 0
        while True:
            i = low.find(h, start)
            if i < 0:
                break
            if i % 2:
                start = i + 1
                continue
            mask = ("2a" if run.islower() else "2A") * (len(h) // 2)
            run = run[:i] + mask + run[i + len(h):]
            low = run.lower()
            n += 1
            start = i + len(h)
    return run, n


def mask_serials(line, patterns):
    """`line` with each serial in `patterns` masked, as hex and as text, and
    how many were."""
    total = 0
    hexes = [h for h, _ in patterns]
    if hexes:
        def one(m):
            nonlocal total
            run, n = _mask_hex_run(m.group(0), hexes)
            total += n
            return run
        line = HEX_RUN.sub(one, line)
    for _, r in patterns:
        if r is not None:
            line, n = r.subn(lambda m: "*" * len(m.group(0)), line)
            total += n
    return line, total


def serial_findings(text, serials=()):
    """Where the text names a drive serial, as (line number, kind) pairs: one
    its own replies report, or one of `serials`. The serial is not written."""
    patterns = _serial_patterns(set(serials) | drive_serials_in(text))
    if not patterns:
        return []
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        if WIRE.match(line):
            continue
        if mask_serials(line, patterns)[1]:
            out.append((i, "a drive serial"))
    return out


class Report:
    def __init__(self, names_checked):
        self.home = 0
        self.hosts = 0
        self.names = 0
        self.keys = 0
        self.serials = 0
        self.wire_lines_kept = 0
        self.names_checked = names_checked

    def changed(self):
        return bool(self.home or self.hosts or self.names or self.keys
                    or self.serials)

    def summary(self):
        parts = [f"{self.home} home path(s)", f"{self.hosts} hostname(s)"]
        parts.append(f"{self.names} name(s)" if self.names_checked
                     else "names not checked (no local list)")
        if self.keys:
            parts.append(f"{self.keys} AcoustID key(s)")
        parts.append(f"{self.serials} drive serial(s)")
        if self.wire_lines_kept:
            parts.append(f"{self.wire_lines_kept} HANDSHAKE- line(s) left as "
                         f"they are")
        return ", ".join(parts)


def redact(text, hosts=(), names=None, serials=()):
    """Return (redacted text, Report). `hosts` adds hostnames the caller knows
    to the ones the text names, and `serials` drive serials (as
    drive_serials_in() gives them) to the ones its replies report; `names` is
    local_names()'s answer."""
    rep = Report(names is not None)
    serial_res = _serial_patterns(set(serials) | drive_serials_in(text))
    all_hosts = set(hosts) | hostnames_in(text)
    host_res = [re.compile(r"(?:(?<![\w.-])|" + AFTER_ESCAPE + ")" + re.escape(f)
                           + r"(?![\w-])")
                for h in sorted(all_hosts, key=len, reverse=True)
                for f in _forms(h)]
    name_res = [re.compile(r"(?:\b|" + AFTER_ESCAPE + ")" + re.escape(n) + r"\b")
                for n in sorted(names or (), key=len, reverse=True)]

    out = []
    for line in text.splitlines(keepends=True):
        if WIRE.match(line):
            if (HOME_PATH.search(line) or any(r.search(line) for r in host_res)
                    or any(r.search(line) for r in name_res)
                    or mask_serials(line, serial_res)[1]):
                rep.wire_lines_kept += 1
            out.append(line)
            continue
        line, n = mask_serials(line, serial_res)
        rep.serials += n
        line, n = HOME_PATH.subn("~", line)
        rep.home += n
        line, n = withhold_keys(line)
        rep.keys += n
        for r in host_res:
            line, n = r.subn(PLACEHOLDER_HOST, line)
            rep.hosts += n
        for r in name_res:
            line, n = r.subn(PLACEHOLDER_NAME, line)
            rep.names += n
        out.append(line)
    return "".join(out), rep


def redact_bytes(data, hosts=(), names=None, serials=()):
    """redact() for file contents. Bytes that are not UTF-8 are returned
    unchanged, with a report saying nothing was replaced: decoding them with
    replacement characters would rewrite bytes nobody asked to change."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data, Report(names is not None)
    new, rep = redact(text, hosts, names, serials)
    return new.encode("utf-8"), rep


# One of these is in every match of HOME_PATH, case and all: its three
# alternatives each spell one out. A text without any cannot match it, and
# `in` finds that out 80 times sooner than the pattern's lookbehinds do.
HOME_LITERALS = ("/home/", "/Users/", "Users\\")

# Every AcoustID key pattern above starts with this, which cannot span a line.
# A regex and not `"--acoustid" in line.lower()`: (?i) in a str pattern folds
# Unicode, so `--acouſtid` (U+017F for the s) matches it and lower() does not.
KEY_FLAG = re.compile(r"--(?i:acoustid)")


def findings(text, names=None):
    """What redact() would replace, as (line number, kind) pairs, for a check
    of what is newly committed. A name found is reported by kind only: the
    report must not write the name it found.

    ONE SEARCH OF THE WHOLE TEXT FIRST, per kind. Each pattern needs a literal
    that cannot span a line (`/home/`, `/Users/`, `Users\\`, a hostname, a
    name, `--acoustid`), and each lookaround reads a line's edge in the whole
    text as it does in the line alone, so a kind with no match in the text has
    none in any line. Only the kinds that matched are looked for line by line.
    Measured 2026-11-03: the evidence check spent 17 s of its 21 here, on
    505,000 lines that matched nothing, and then 10 s on HOME_PATH's whole-text
    search until HOME_LITERALS went first."""
    out = []
    hosts = hostnames_in(text)
    host_res = [re.compile(r"(?:(?<![\w.-])|" + AFTER_ESCAPE + ")" + re.escape(f)
                           + r"(?![\w-])")
                for h in hosts for f in _forms(h)]
    name_res = [re.compile(r"(?:\b|" + AFTER_ESCAPE + ")" + re.escape(n) + r"\b")
                for n in names or ()]
    host_res = [r for r in host_res if r.search(text)]
    name_res = [r for r in name_res if r.search(text)]
    homes = (any(s in text for s in HOME_LITERALS)
             and HOME_PATH.search(text) is not None)
    keys = KEY_FLAG.search(text) is not None
    if not (homes or host_res or name_res or keys):
        return out
    for i, line in enumerate(text.splitlines(), 1):
        if WIRE.match(line):
            continue
        if homes:
            for m in HOME_PATH.finditer(line):
                out.append((i, f"home path {m.group(0)!r}"))
        if any(r.search(line) for r in host_res):
            out.append((i, "a hostname"))
        if any(r.search(line) for r in name_res):
            out.append((i, "the owner's name"))
        if keys and withhold_keys(line)[1]:
            out.append((i, "an AcoustID key"))
    return out
