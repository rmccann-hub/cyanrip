#!/usr/bin/env python3
# Rips the disc image fixtures and verifies the finished files.
# Usage: rip_images.py <cyanrip-binary> <fixtures-dir> <scenario>

import array
import calendar
import concurrent.futures
import difflib
import errno
import hashlib
import importlib.util
import json
import math
import os
import random
import re
import shlex
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

CRIP = str(Path(sys.argv[1]).resolve())
FIX = Path(sys.argv[2])
SCENARIO = sys.argv[3]
# The repo root, for tools/ -- the handshake scenario asks the release gate
# what it says rather than hardcoding an expectation that would go stale.
ROOT = Path(__file__).resolve().parent.parent

FFPROBE = shutil.which("ffprobe")
FFMPEG = shutil.which("ffmpeg")

# WHETHER UBSan/ASan IS ACTUALLY COMPILED IN, measured from the binary rather
# than from the environment. Meson sets ASAN_OPTIONS and UBSAN_OPTIONS for
# every test it runs whatever the build options are, so the test log looks
# instrumented while the binary is not -- which is how three `runtime error`
# assertions in sc_enhanced_cd() came to be unable to fail.
SANITIZED = b"__ubsan_handle" in Path(CRIP).read_bytes() \
    or b"__asan_report" in Path(CRIP).read_bytes()

# Whether libcdio keeps the track numbers of CUE sheets not starting at 1
CUE_TRACK_NUMBERS = os.environ.get("CUE_TRACK_NUMBERS", "1") == "1"

fails = 0
unprobed_notes = []


def edc(data):
    """ECMA-130's EDC, as gen_fixtures.py computes it"""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xD8018001 if crc & 1 else 0)
    return crc


def fail(msg):
    global fails
    print("FAIL:", msg)
    fails += 1


def note(msg):
    """Something the scenario ESTABLISHED that is worth reading in the log.

    Distinct from unprobed() on purpose. `unprobed` says a check could not
    run; this says one ran and reached its conclusion by a route the reader
    would not otherwise see -- typically a fact taken from a committed
    artifact rather than from this run. Neither is a failure, and collapsing
    them would make "we could not tell" and "we could tell, from over here"
    read the same.
    """
    print("NOTE:", msg)


def unprobed(msg):
    """A check inside a scenario that COULD NOT RUN here.

    Not a failure and not a silent pass. `skip()` exits the whole scenario,
    which is right when the environment cannot support any of it; this is for
    one check among many, where the rest still mean something.

    Printed and counted, because a green run that quietly proved less than it
    appears to is the exact defect this suite is built to avoid. The footer
    reports the count, so coverage cannot vanish without a line saying so.
    """
    unprobed_notes.append(msg)
    print("UNPROBED:", msg)


def skip(msg):
    """Exit 77, which meson reports as skipped and counts separately.

    For a check that CANNOT RUN here, never for one that ran and found
    nothing -- those are different claims and collapsing them is the thing
    this suite exists to stop. A skip stays visible in meson's summary, so
    coverage cannot vanish quietly; it just does not read as a defect in the
    thing under test when the limitation is the environment.
    """
    print("SKIP:", msg)
    sys.exit(77)


def _evidence_store():
    """This tree's run evidence, wherever HR-2 put it (tools/evidence.py):
    in the checkout until the move, on the evidence branch after it."""
    sys.path.insert(0, str(ROOT / "tools"))
    import evidence
    return evidence.Store(ROOT)


def _read_evidence(store, path, unfetched):
    """A file's bytes, or None after noting it unfetched or failing on it."""
    import evidence
    try:
        return store.read(path)
    except evidence.NotFetched:
        unfetched.append(path)
    except evidence.Mismatch as e:
        fail(str(e))
    return None


def _evidence_unfetched(what, unfetched):
    """Skip a scenario whose evidence this clone has not fetched -- or, in
    CI's evidence job, fail it, since that job exists so these run (HR-2 6b,
    8a). A failure already found is never hidden behind the skip."""
    if not unfetched:
        return
    import evidence
    msg = (f"{what}: {len(unfetched)} file(s) of run evidence not fetched, "
           f"first {unfetched[0]}; tools/evidence.py fetch reads them")
    if evidence.required():
        fail(f"{msg} ({evidence.REQUIRED_ENV}=1)")
    elif fails:
        print(f"note: {msg}")
    else:
        skip(msg)


def needs_preload_shim(scenario):
    """Skip, out loud, a scenario that rips through an LD_PRELOAD shim, on a
    platform whose loader has no LD_PRELOAD. tests/meson.build builds the
    shims on Linux only and says so in CYANRIP_PRELOAD_SHIMS; where it says 1,
    or says nothing, a missing shim is still a failure."""
    if os.environ.get("CYANRIP_PRELOAD_SHIMS") == "0":
        skip(f"{scenario}: rips through an LD_PRELOAD shim, and this build is "
             f"not on Linux, whose loader is the one that honours it")


def help_words(helptext):
    """{"--long": (short or None, words)} from cyanrip's --help, read by
    tools/cyanrip_help.py, the one reader of its layout: since `.37` each
    option's words are on the lines under it (round 44 lap 3 S26)."""
    spec = importlib.util.spec_from_file_location(
        "cyanrip_help", ROOT / "tools" / "cyanrip_help.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {long: (short, words) for _, long, short, words in mod.options(helptext)}


def crip(*args, cwd=None, env=None):
    r = subprocess.run([CRIP, *map(str, args)], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=60, cwd=cwd, env=env)
    return r.returncode, r.stdout.decode(errors="replace")


# `Ripping errors:`'s parts in the order the line names them, each as
# (singular, plural): our round 43 lap 1 S7, word for word, written out here
# rather than read from the source, so the line is held to the lap; the last is
# `.42`'s, our round 48 lap 9
RIPPING_ERROR_PARTS = (
    ("frame read with errors", "frame reads with errors"),
    ("sector failing EDC", "sectors failing EDC"),
    ("paranoia skip", "paranoia skips"),
    ("track not finished", "tracks not finished"),
    ("disc lookup failed", "disc lookups failed"),
    ("disc ID not computed", "disc IDs not computed"),
    ("argument refused", "arguments refused"),
    ("allocation failed", "allocations failed"),
    ("cover art load failed", "cover art loads failed"),
    ("cover art write failed", "cover art writes failed"),
    ("decoder setup failed", "decoder setups failed"),
    ("encoder setup failed", "encoder setups failed"),
    ("encoder failed", "encoders failed"),
    ("final tag write failed", "final tag writes failed"),
)


def ripping_errors_line(**parts):
    """The `Ripping errors:` line `.36` prints for these parts, keyed by the
    plural with spaces as underscores: ripping_errors_line(paranoia_skips=3).
    Built from S7's table above, the count their sum."""
    known = {plural.replace(" ", "_"): (one, plural)
             for one, plural in RIPPING_ERROR_PARTS}
    for key in parts:
        if key not in known:
            raise KeyError(f"no part {key!r} in S7's list")
    named = [f"{parts[p.replace(' ', '_')]} {one if parts[p.replace(' ', '_')] == 1 else p}"
             for one, p in RIPPING_ERROR_PARTS
             if parts.get(p.replace(" ", "_"))]
    total = sum(parts.values())
    return f"Ripping errors: {total}" + (f" ({', '.join(named)})" if named else "")


def ripping_errors(text):
    """The log's `Ripping errors:` line as (count, skips, line, parts), or
    None; parts maps each part the line names, by its plural, to its count.

    From round 30 the count includes paranoia's skips. From `.36` the line
    names every part of the count that is not zero, in S7's order (our round
    43 lap 1 S7); `skips` is the `paranoia skips` part, 0 when the line names
    none. Matched to the end of the line: a pattern anchored after the digits
    alone stopped matching the moment a suffix existed, which is the shape a
    strict consumer would hit, and this file had three of them. A part named
    out of S7's order, or not in it, is no match."""
    m = re.search(r"(?m)^Ripping errors: (\d+)(?: \((.+)\))?$", text)
    if not m:
        return None
    parts = {}
    at = 0
    for item in (m.group(2).split(", ") if m.group(2) else []):
        pm = re.fullmatch(r"(\d+) (.+)", item)
        if not pm:
            return None
        n, name = int(pm.group(1)), pm.group(2)
        while at < len(RIPPING_ERROR_PARTS) and \
                name != RIPPING_ERROR_PARTS[at][int(n != 1)]:
            at += 1
        if at == len(RIPPING_ERROR_PARTS) or n == 0:
            return None
        parts[RIPPING_ERROR_PARTS[at][1]] = n
        at += 1
    return int(m.group(1)), parts.get("paranoia skips", 0), m.group(0), parts


def disc_skips(text):
    """The disc block's `SKIP:` -- two-space indent, where a track's is four
    -- or 0 when the block has no SKIP row."""
    m = re.search(r"(?m)^  SKIP:\s+(\d+)$", text)
    return int(m.group(1)) if m else 0


def paranoia_counts(text):
    """The log's `Paranoia status counts:` blocks, each track's in order
    (four-space rows) and the disc's (two-space rows). A zero is not printed,
    so a key that is absent is 0; `Scope:` is not a counter."""
    tracks, disc, cur, ind = [], None, None, None
    for line in text.splitlines():
        if line == "  Paranoia status counts:":
            cur, ind = {}, "    "
            tracks.append(cur)
            continue
        if line == "Paranoia status counts:":
            cur, ind = {}, "  "
            disc = cur
            continue
        if cur is None:
            continue
        m = re.match(rf"^{ind}([A-Z_]+):\s+(\d+)$", line)
        if m:
            cur[m.group(1)] = int(m.group(2))
        elif not line.startswith(ind + "Scope:"):
            cur = None
    return tracks, disc


def check_error_positions(label, rec_path, text, first, last, bad, reads_once):
    """The record's /10 fields against the log of the same rip and against the
    sector the shim failed (round 35, our lap 7 S18 and S20, Platterpus's
    lap 8 S8 and S10). Returns nothing; each mismatch is a fail()."""
    try:
        rec = json.loads(Path(rec_path).read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"{label}: no --diagnostics record to read: {exc}")
        return
    states = rec["rip"]["track_state"]
    blocks, disc = paranoia_counts(text)
    if len(blocks) != len(states) or disc is None:
        fail(f"{label}: {len(blocks)} track counter block(s) and disc block "
             f"{'present' if disc is not None else 'absent'} for {len(states)} "
             f"track(s)")
        return
    total = {}
    for st, block in zip(states, blocks):
        n = st["number"]
        alls = st["paranoia_all_reads"]
        if not isinstance(alls, dict):
            fail(f"{label}: track {n} read, and paranoia_all_reads is {alls!r}")
            continue
        for k, v in alls.items():
            total[k] = total.get(k, 0) + v
        nonzero = {k: v for k, v in alls.items() if v}
        # The log's block is the last read; a single read makes it the whole.
        if reads_once and nonzero != block:
            fail(f"{label}: track {n} read once, so paranoia_all_reads "
                 f"{nonzero} should be its log block {block}")
        pos = st["error_positions"]
        kinds = [e["kind"] for e in pos]
        if (kinds.count("read_error"), kinds.count("skip"),
                st["error_positions_dropped"]) != (alls["READERR"], alls["SKIP"], 0):
            fail(f"{label}: track {n} lists {kinds.count('read_error')} "
                 f"read_error and {kinds.count('skip')} skip, "
                 f"{st['error_positions_dropped']} dropped, where its counters "
                 f"say READERR {alls['READERR']} and SKIP {alls['SKIP']}")
    # Summed over the tracks, every read of every track is the disc's total,
    # which the log counts from the process-wide counters, not per track.
    if {k: v for k, v in total.items() if v} != disc:
        fail(f"{label}: paranoia_all_reads summed over the tracks is "
             f"{ {k: v for k, v in total.items() if v} }, the disc block {disc}")
    if states[0]["error_positions"] != []:
        fail(f"{label}: track 1 read clean and lists "
             f"{states[0]['error_positions'][:4]}")
    lsns = [e["lsn"] for e in states[1]["error_positions"]]
    errs = [e["lsn"] for e in states[1]["error_positions"] if e["kind"] == "read_error"]
    if not lsns or any(not (first <= x < last) for x in lsns):
        fail(f"{label}: track 2's positions {sorted(set(lsns))} are not all "
             f"inside it, {first}..{last - 1}")
    if bad not in errs or any(x > bad for x in errs):
        fail(f"{label}: track 2's read errors start at {sorted(set(errs))}; "
             f"the failed reads all overlap sector {bad}, so one starts there "
             f"and none after it")


def rip(name, img, *extra, cwd=None):
    # libcdio's cdrdao driver opens a .toc's FILE with the raw relative path
    # instead of the absolute one it just computed (lib/driver/image/cdrdao.c,
    # cdio_stdio_new(psz_field) rather than psz_filename -- bincue.c gets this
    # right), so a .toc only loads when the process runs in its directory.
    # cwd= lets a scenario satisfy that; everything else keeps absolute paths.
    ec, log = crip("-d", img if cwd else WORK / img,
                   "-N", "-A", "-U", "-s", "0", "-P", "0",
                   "-o", "flac", "-D", WORK / f"out_{name}", "-F", "{track}",
                   "-L", "log", "-M", "sheet", *extra, cwd=cwd)
    (WORK / f"{name}.log").write_text(log, encoding="utf-8")
    if ec != 0:
        fail(f"{name}: cyanrip exited with {ec} (log follows)")
        print(log)


def probe(path, *entries):
    r = subprocess.run([FFPROBE, "-v", "error", *entries, "-of",
                        "default=nw=1:nk=1", str(path)],
                       stdout=subprocess.PIPE, timeout=60)
    return r.stdout.decode().strip()


def pcm_md5(name, track):
    data = (WORK / f"out_{name}" / f"{track}.pcm").read_bytes()
    return hashlib.md5(data).hexdigest()


def expect(name, *specs):
    out = WORK / f"out_{name}"
    want = sorted(s.split(":")[0] for s in specs)
    have = sorted(p.name for p in out.iterdir()) if out.is_dir() else []
    if have != want:
        fail(f"{name}: outputs {have} != expected {want}")
        return

    for spec in specs:
        f, _, dur = spec.partition(":")
        path = out / f

        if f.endswith(".flac") and path.read_bytes()[:4] != b"fLaC":
            fail(f"{name}: {f} is not FLAC")

        if dur and FFPROBE:
            d = probe(path, "-show_entries", "format=duration")
            try:
                ok = abs(float(d) - float(dur)) <= 0.1
            except ValueError:
                ok = False
            if not ok:
                fail(f"{name}: {f} duration {d} != {dur}")


def sc_info():
    # Info-only mode on every image type
    for img in ("basic.cue", "pregap.cue", "mixed.cue", "preemph.cue",
                "cdda.nrg"):
        ec, _ = crip("-d", WORK / img, "-I", "-N", "-A", "-U", "-P", "0")
        if ec != 0:
            fail(f"info {img}: cyanrip exited with {ec}")


def sc_cli():
    # Version probing. cyanrip 0.9.3 and earlier spelled this -V; genopt moved
    # it to -v, which broke callers probing with -V -- they get exit 1 and a
    # parse error, which reads as "not installed" rather than "flag renamed".
    # All three spellings must work, and the banner must carry the fork id so a
    # consumer can tell a fork build from stock upstream.
    for flag in ("-V", "-v", "--version"):
        ec, out = crip(flag)
        if ec != 0:
            fail(f"cli: {flag} exited {ec}, wanted 0")
        if "platterpus-fork" not in out:
            fail(f"cli: {flag} banner missing fork id: {out.strip()!r}")

    # All three must agree, or a consumer's answer depends on which it asked.
    banners = {crip(f)[1].strip() for f in ("-V", "-v", "--version")}
    if len(banners) != 1:
        fail(f"cli: version spellings disagree: {banners}")

    # The version number must stay inside a namespace upstream cannot mint.
    # Releases r1/r2 shipped bare "0.9.4-rc1", indistinguishable from each other
    # and from upstream; the first fix attempt advanced our own rc number to
    # "0.9.4-rc3", which upstream can also tag. Both were reverted in favour of
    # SemVer build metadata. This is the check that fails if it ever drifts back:
    # a bare upstream-shaped number with nothing after it.
    banner = banners.pop()
    ver = re.search(r"^cyanrip (\S+)", banner)
    if not ver:
        fail(f"cli: banner has no version field: {banner!r}")
    elif "+platterpus." not in ver.group(1):
        fail(f"cli: version {ver.group(1)!r} is in upstream's namespace -- a "
             "fork build must carry a +platterpus.N suffix upstream cannot mint")

    # The build tag must identify a build. Packaging beta.7 as a source tarball
    # produced "platterpus-fork-g-dirty": with no .git, `git rev-parse` printed
    # nothing and `git diff --quiet` failed, so the sh -c still exited 0 and
    # meson's fallback never fired. That string names no build AND asserts a
    # modification that did not happen -- permanently, in every logfile, which
    # for this program is an archival record. Fixed with git-archive
    # export-subst; this pins the shape from either source.
    tag = re.search(r"\(platterpus-fork-g([^)]*)\)", banner)
    if not tag:
        fail(f"cli: banner has no build tag: {banner!r}")
    elif not re.fullmatch(r"[0-9a-f]{7,}(-dirty)?|unknown", tag.group(1)):
        fail(f"cli: build tag {tag.group(1)!r} names no build -- wanted a "
             "commit, optionally -dirty, or the explicit string 'unknown'")

    # -h must still work and must not be confused with the above
    if crip("-h")[0] != 0:
        fail("cli: -h exited non-zero")

    # -k (read-liveness threshold) must be accepted across its range, including
    # 0, which disables the reporting entirely.
    for k in ("0", "1", "45"):
        if crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0", "--stall-secs", k)[0] != 0:
            fail(f"cli: --stall-secs {k} was rejected")

    # -x (drive cache probe) must be accepted, must refuse to guess on an
    # image rather than print a meaningless number, and must not appear at all
    # unless asked for. The measurement itself needs a real drive.
    ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0", "--cache-probe")
    if ec != 0:
        fail(f"cli: --cache-probe was rejected (exit {ec})")
    if "Cache probe:    not run (disc image has no drive cache)" not in out:
        fail("cli: --cache-probe on an image did not refuse to measure")
    if "Cache probe:" in crip("-d", WORK / "basic.cue", "-I", "-N", "-A",
                             "-U", "-P", "0")[1]:
        fail("cli: Cache probe line appeared without -x")

    # -s is bounded, and the bound is a fix rather than tidiness. It took the
    # full int32 range, and UBSAN reaches three separate undefined behaviours on
    # INT32_MIN: the negation in cyanrip_run(), the abs() in the Offset: log
    # line -- which printed "--2147483648", a doubled sign in a contract line --
    # and `offset*4` in setup_track_lsn(), which is signed overflow in
    # arithmetic a real rip performs. Found by tools/probe-argv-surface.py and
    # reported to Platterpus in round 7 lap 30 (seam-rules S-11: a defect found
    # at the seam gets its regression test in the same change, naming the
    # round).
    #
    # Boundary and one past each, which is what S-9 asks for.
    for v, want in ((-1048576, 0), (1048576, 0), (-1048577, 64), (1048577, 64),
                    (-2147483648, 64)):
        ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U",
                       "-P", "0", "-s", str(v))
        if ec != want:
            fail(f"cli: -s {v} exited {ec}, wanted {want}")
        # the range, as `.37` words it (round 44 lap 3 S27)
        if want and "is outside -1048576 to 1048576." not in out:
            fail(f"cli: -s {v} was refused without naming the range: {out.strip()[:90]!r}")

    # The magnitude is printed unsigned, so no accepted value can double the
    # sign. Asserted on the widest accepted value, which is where it broke.
    _, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0",
                  "-s", "-1048576")
    if "--" in out.split("Offset:")[1].split("\n")[0]:
        fail("cli: the Offset: line doubled its sign")

    # -t requires its "<track>=" prefix, and the check is a memory-safety fix
    # rather than input tidiness. cyanrip did strtol() and then stepped one past
    # the terminator without checking a "=" was ever there, so "-t 1" walked off
    # the end of the argv string and append_missing_keys() copied whatever
    # followed it in memory into that track's metadata dictionary -- reaching
    # the FLAC tags, the log and the cue at exit 0, with nothing printed. An
    # environment variable landed in a rip's archival record that way.
    # Reported by Platterpus in round 7 lap 31 (seam-rules S-11: a defect found
    # at the seam gets its regression test in the same change, naming the
    # round).
    #
    # Note ASAN and UBSAN are both silent on this: argv and environ strings
    # share the initial stack block, so the overread crosses no boundary either
    # sanitizer redzones. A behavioural assertion is the only thing that catches
    # it, which is why this asserts on output rather than on a clean run.
    #
    # This pair is the discriminator -- reverting the fix makes "-t 1" exit 0.
    ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0",
                   "-t", "1")
    if ec != 64:
        fail(f"cli: bare -t 1 exited {ec}, wanted 64, an argument refused")
    if "Missing \"=\" in track metadata" not in out:
        fail(f"cli: bare -t 1 gave no diagnosable message: {out.strip()[:90]!r}")

    # And the leak itself, named. This cannot fire unless adjacent memory is
    # genuinely being published, but which bytes follow the argv string is a
    # layout detail, so it is a safety net rather than the discriminator above.
    # The canary is placed first in a minimal environment because envp[0]
    # directly follows the last argv string, which is where it was observed.
    canary = "MUST-NOT-REACH-METADATA"
    ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0",
                   "-t", "1",
                   env={"CYANRIP_LEAK_CANARY": canary,
                        "PATH": os.environ.get("PATH", "")})
    if canary in out:
        fail("cli: bare -t 1 published adjacent process memory into metadata")

    # The well-formed spelling is untouched, including the backslash escape
    # Platterpus relies on for a colon inside a value.
    ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0",
                   "-t", r"1=title=A\: B")
    if ec != 0:
        fail(f"cli: well-formed -t exited {ec}, wanted 0")
    if "A: B" not in out:
        fail("cli: -t lost the escaped colon in a track title")

    # An argument that is nothing but its own separator tokenises to no token
    # at all, and both -c and -p then handed NULL to strtol(). Four segfaults:
    # -c / -c // -p = -p ==, each exiting 139 with not one line of output --
    # the undiagnosable non-zero exit the seam rules single out as the one
    # failure a consumer cannot explain. Found by adding a malformed-shape axis
    # to tools/probe-argv-surface.py after Platterpus's lap 31 J3 report showed
    # the grid had never varied argument shape.
    #
    # The second av_strtok() in both functions was always NULL-checked; the
    # first never was, because a non-empty string was assumed to yield a token.
    for flag, val in (("-c", "/"), ("-c", "//"), ("-p", "="), ("-p", "==")):
        ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U",
                       "-P", "0", flag, val)
        if ec < 0 or ec == 139:
            fail(f"cli: {flag} {val!r} died by signal (exit {ec})")
        if ec != 64:
            fail(f"cli: {flag} {val!r} exited {ec}, wanted 64, an argument refused")
        if "Missing" not in out:
            fail(f"cli: {flag} {val!r} exited non-zero with no diagnosis: "
                 f"{out.strip()[:90]!r}")

    # ...and the well-formed spellings still work, or the guards are too wide.
    for flag, val in (("-c", "1/2"), ("-p", "1=drop")):
        if crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0",
                flag, val)[0] != 0:
            fail(f"cli: {flag} {val!r} was rejected")

    # A number past INT_MAX was read by strtol() straight into an int, so it
    # wrapped and was used: -c 4294967297/4294967297 tagged disc 1 of 1,
    # -P 4294967296 ripped at paranoia none, and -t or -p 4294967297= named
    # track 1, all with exit 0. And "-c /2" read its total as the disc number.
    # Each is refused now, naming what the caller typed; the message words
    # are the ones a smaller bad value always got.
    for flag, val, want in (
            ("-P", "4294967296", "-P: 4294967296 is outside 0 to "),
            ("-P", "4294967297", "-P: 4294967297 is outside 0 to "),
            ("-c", "4294967297/4294967297", "Invalid discnumber 4294967297"),
            ("-c", "2147483648/2147483648", "Invalid discnumber 2147483648"),
            ("-c", "1/4294967298", "Invalid totaldiscs 4294967298"),
            ("-c", "/2", "Missing discnumber"),
            ("-p", "4294967297=drop",
             "Invalid track idx for pregap: 4294967297"),
            ("-C", "4294967297=/nonexistent.png",
             "Invalid track idx for cover art: 4294967297"),
            ("-R", "4294967297", "Invalid release index 4294967297!"),
            ("-t", "4294967297=title=wrapped",
             "Invalid track number 4294967297, list has 2 tracks!"),
            # Review C 2.2: a number is the whole value, and only a number.
            # strtoll() without its end pointer read abc as 0 and 2junk as
            # 2, and took those that fell in range; each is now refused as
            # typed. One it read OUT of range was refused already and keeps
            # its words, which seam-commands.md section 7 records: a value
            # past long long's range as its limit, abc and =drop as 0
            ("-P", "abc", '-P: "abc" is not a whole number. See cyanrip --help.'),
            ("-c", "2junk/3", "Invalid discnumber 2junk"),
            ("-c", "2/3x", "Invalid totaldiscs 3x"),
            ("-p", "1x=drop", "Invalid track idx for pregap: 1x"),
            # since .37 (round 44 lap 3 S27) as typed, not as strtoll() read it
            ("-P", "99999999999999999999",
             "-P: 99999999999999999999 is outside 0 to "),
            ("-c", "abc/3", "Invalid discnumber 0\n"),
            ("-p", "=drop", "Invalid track idx for pregap: 0\n"),
            # strtoll() also skips a leading space and takes a '+', and -R
            # read a number and a space as the number: each in range, and
            # each refused as typed
            ("-P", " 2", '-P: " 2" is not a whole number.'),
            ("-P", "+2", '-P: "+2" is not a whole number.'),
            ("-c", "+1/2", "Invalid discnumber +1\n"),
            ("-c", "1/ 2", "Invalid totaldiscs  2\n"),
            ("-p", " 1=drop", "Invalid track idx for pregap:  1\n"),
            ("-R", "2 x", "Invalid release index 2 x!"),
            ("-R", " 2", "Invalid release index  2!"),
            ("-R", "+2", "Invalid release index +2!"),
            ("-R", "0 x", "Invalid release index 0!"),
            ("-t", "+2=title=plus", "Invalid track number +2, list has 2 tracks!"),
            ("-t", " 2=title=space",
             "Invalid track number  2, list has 2 tracks!")):
        ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U",
                       flag, val)
        if ec != 64:
            fail(f"cli: {flag} {val!r} exited {ec}, wanted 64: it is used "
                 f"as a value the caller did not type")
        elif want not in out:
            fail(f"cli: {flag} {val!r} was refused without naming the value "
                 f"typed; wanted {want!r}, got {out.strip()[-120:]!r}")

    # ...and the largest value each takes is still taken, and used as given.
    ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U",
                   "-c", "2147483647/2147483647")
    if ec != 0 or not re.search(r"^Disc number:\s+2147483647$", out, re.M):
        fail(f"cli: -c 2147483647/2147483647 was not taken as given "
             f"(exit {ec})")
    for flag, val in (("-P", "3"), ("-t", "2=title=last"), ("-p", "2=drop"),
                      ("-P", "0"), ("-c", "1/2")):
        ec, _ = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U",
                     flag, val)
        if ec != 0:
            fail(f"cli: {flag} {val!r} exited {ec}, wanted 0")

    # A genuinely unknown flag must still fail, diagnosably, on stdout
    ec, out = crip("--no-such-flag")
    if ec != 64:
        fail(f"cli: unknown flag exited {ec}, wanted 64, a flag this build lacks")
    if not re.search(r"(?m)^Unknown option --no-such-flag\. See cyanrip --help\.$", out):
        fail(f"cli: unknown flag gave no diagnosable message: {out.strip()!r}")


def sc_basic():
    rip("basic", "basic.cue")
    expect("basic", "1.flac:4", "2.flac:4", "log.log", "sheet.cue")

    # The frames an offset needs read are no part of the track's duration
    rip("offset", "basic.cue", "-s", "48")
    log = (WORK / "out_offset" / "log.log").read_text(encoding="utf-8")
    durations = [l.split()[1] for l in log.splitlines() if l.strip().startswith("Duration:")]
    if durations != ["00:04.00", "00:04.00"]:
        fail(f"offset: logged durations {durations}")


def log_frames(name):
    """Frame counts the log reports, one per track"""
    log = (WORK / f"out_{name}" / "log.log").read_text(encoding="utf-8")
    return [int(l.split()[1]) for l in log.splitlines()
            if l.strip().startswith("Frames:")]


def sc_pregap():
    # Track 1 HTOA stays unmerged by default, track 2 pregap merges into track 1
    rip("def", "pregap.cue")
    expect("def", "1.flac:3", "2.flac:2", "3.flac:1", "log.log", "sheet.cue")

    # HTOA becomes track 0, track 2 pregap becomes a track of its own
    rip("track", "pregap.cue", "-p", "1=track", "-p", "2=track")
    expect("track", "0.flac:2", "1.flac:2", "2.flac:1", "3.flac:2",
           "4.flac:1", "log.log", "sheet.cue")

    # The log describes the files, split off tracks and the ones they were
    # split from included
    if log_frames("track") != [150, 150, 75, 150, 75]:
        fail(f"track: logged frames {log_frames('track')}")

    # A split off HTOA holds track 1's INDEX 00, there being no track 0, and
    # tracks are numbered by their number, not by their position
    rip("htoa", "pregap.cue", "-p", "1=track", "-J")
    sheet = (WORK / "out_htoa" / "sheet.cue").read_text(encoding="utf-8")
    tracks = [l.split()[1] for l in sheet.splitlines() if l.strip().startswith("TRACK")]
    if tracks != ["01", "02", "03"]:
        fail(f"htoa: CUE sheet tracks {tracks}")
    if 'FILE "0.flac" WAVE\n  TRACK 01 AUDIO\n' not in sheet or \
       'INDEX 00 00:00:00\nFILE "1.flac" WAVE\n    INDEX 01 00:00:00' not in sheet:
        fail("htoa: hidden track not given as track 1's INDEX 00")

    rip("drop", "pregap.cue", "-p", "2=drop")
    expect("drop", "1.flac:2", "2.flac:2", "3.flac:1", "log.log", "sheet.cue")

    # An INDEX 00 is an offset into the FILE it is nested under, so a partial
    # rip that excludes the track holding the gap must not emit one. Round 8,
    # Platterpus's 2026-08-14 hand-off §8: on `-l 1,3,5,6,7` track 5's marker
    # was computed against excluded track 4 and printed inside track 3's FILE,
    # 682 frames past its end. Upstream-origin, so stock cyanrip has it too.
    #
    # Track 2 carries the signalled pre-gap here, so -l 2,3 is the shape: its
    # predecessor is not in the rip set and its FILE is never written.
    rip("lgap", "pregap.cue", "-l", "2,3")
    cue = (WORK / "out_lgap" / "sheet.cue").read_text(encoding="utf-8")
    if "INDEX 00" in cue:
        fail("lgap: INDEX 00 written against a FILE the rip never produced:\n"
             + cue)

    # Not vacuous: the same disc ripped whole DOES emit one, so the assertion
    # above is about the selection and not about the fixture having no gaps.
    full = (WORK / "out_def" / "sheet.cue").read_text(encoding="utf-8")
    if "INDEX 00" not in full:
        fail("lgap: the full rip emits no INDEX 00, so the -l check proves "
             "nothing about the fix")

    # One log must not disagree with itself about the same gap.
    #
    # Four places state track N's pregap, and for track 2 all four state the
    # same span. Track 1 differs by one quantity on purpose: from round 32 (our
    # lap 1 S13, Platterpus's lap 2 S10) its `Pregap length:` counts from the
    # start of the disc, so it is the 2-second lead-in, LSN -150..-1, plus the
    # span from LSN 0 to the start, which the `Gaps:` row, the LSN subtraction
    # and the cue sheet state. Round 7 lap 13 §C had read that sum as the same
    # sectors counted twice; they are different sectors.
    #
    # Track 2 is the control, and every number is checked against an
    # independent one, so a change that moved all of them together fails here.
    log = (WORK / "out_def" / "log.log").read_text(encoding="utf-8")
    gaps = dict((int(n), int(f)) for f, n in
                re.findall(r"^ +(\d+) frame pregap in track (\d+),", log, re.M))
    # Track 1's Gaps: row is absent when its gap is the bare lead-in, so the
    # expectation comes from the fixture's own INDEX 00/01 pair: 2 s and 1 s.
    # `want` is the span; track 1's length adds the 150-frame lead-in.
    for num, want in ((1, 150), (2, 75)):
        want_len = want + 150 if num == 1 else want
        blk = re.search(rf"^Track {num} read.*?(?=^Track |\Z)", log,
                        re.M | re.S)
        if not blk:
            fail(f"pregap: no track {num} block")
            continue
        b = blk.group(0)
        m_len = re.search(r"^ +Pregap length: (\d+) frames", b, re.M)
        m_lsn = re.search(r"^ +Pregap LSN:  (\d+) \(duration: (\S+)\)", b, re.M)
        m_start = re.search(r"^ +Start LSN:   (\d+)", b, re.M)
        if not (m_len and m_lsn and m_start):
            fail(f"pregap: track {num} is missing a pregap/LSN row")
            continue

        if int(m_len.group(1)) != want_len:
            fail(f"pregap: track {num} 'Pregap length' is "
                 f"{m_len.group(1)}, not {want_len}")

        # The duration must be the same quantity in MM:SS.FF, not a second
        # opinion -- both are printed from one variable and must stay that way.
        mm, ss_ff = m_lsn.group(2).split(":")
        ss, ff = ss_ff.split(".")
        as_frames = (int(mm) * 60 + int(ss)) * 75 + int(ff)
        if as_frames != want_len:
            fail(f"pregap: track {num} duration {m_lsn.group(2)} is "
                 f"{as_frames} frames, not {want_len}")

        # And the LSN arithmetic, which is the independent artifact: it comes
        # from the TOC rather than from the line above it.
        span = int(m_start.group(1)) - int(m_lsn.group(1))
        if num in gaps and gaps[num] != want:
            fail(f"pregap: track {num} Gaps: row says {gaps[num]}, not {want}")
        if span and span != want:
            fail(f"pregap: track {num} Start LSN - Pregap LSN = {span}, "
                 f"but the fixture says {want}")

    # A merged pregap starts the file, so index 1 comes a second in
    rip("merge", "pregap.cue", "-p", "2=merge")
    expect("merge", "1.flac:2", "2.flac:3", "3.flac:1", "log.log", "sheet.cue")
    if log_frames("merge") != [150, 225, 75]:
        fail(f"merge: logged frames {log_frames('merge')}")

    sheet = (WORK / "out_merge" / "sheet.cue").read_text(encoding="utf-8")
    if "INDEX 00 00:00:00\n    INDEX 01 00:01:00" not in sheet:
        fail("merge: track 2 indices don't match its merged pregap")

    if not CUE_TRACK_NUMBERS:
        print("first3: libcdio renumbers CUE sheet tracks, skipping")
        return

    # A disc starting at track 3 handles its first pregap as track 1's would
    # be, rather than as if a track came before it
    shutil.copy(WORK / "pregap.bin", WORK / "first3gap.bin")
    (WORK / "first3gap.cue").write_text(
        'FILE "first3gap.bin" BINARY\n'
        "  TRACK 03 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n"
        "  TRACK 04 AUDIO\n    INDEX 01 00:04:00\n"
        "  TRACK 05 AUDIO\n    INDEX 01 00:06:00\n", encoding="utf-8")
    rip("first3", "first3gap.cue")
    expect("first3", "3.flac:2", "4.flac:2", "5.flac:2", "log.log", "sheet.cue")
    if "unmerged" not in (WORK / "first3.log").read_text(encoding="utf-8"):
        fail("first3: first pregap taken for one following a track")

    rip("first3_track", "first3gap.cue", "-p", "3=track")
    expect("first3_track", "2.flac:2", "3.flac:2", "4.flac:2", "5.flac:2",
           "log.log", "sheet.cue")

    rip("first3_merge", "first3gap.cue", "-p", "3=merge")
    expect("first3_merge", "3.flac:4", "4.flac:2", "5.flac:2", "log.log", "sheet.cue")


def data_track(name, img, track, lsn, frames):
    """The ripped data track must be the image's sectors, byte for byte"""
    want = (WORK / img).read_bytes()[lsn * 2352:(lsn + frames) * 2352]
    if (WORK / f"out_{name}" / f"{track}.bin").read_bytes() != want:
        fail(f"{name}: {track}.bin does not match sectors {lsn}-{lsn + frames}")


def sc_data_track_completed():
    """A data track copied whole counts as a completed track.

    From the upstream sync of 2026-10-12 data tracks are copied to a .bin, and
    the footer kept counting audio tracks alone, so mixed.cue, all three of
    whose tracks were written, read `Rip completed:  yes (2 of 3 tracks)`. The
    count is checked against the files on disk, which it did not write, and
    the --diagnostics record's per-track flags must sum to its disc counter. Under -X the
    data track is not copied, and the count says so.
    """
    for name, args, want_files, want_data in (
            ("dtc", (), 3, True),
            ("dtc_x", ("-X",), 2, False)):
        rec = WORK / f"{name}.json"
        rip(name, "mixed.cue", *args, "--diagnostics", rec)
        out = WORK / f"out_{name}"
        on_disk = sorted(p.name for p in out.iterdir()
                         if p.suffix in (".flac", ".bin"))
        if len(on_disk) != want_files:
            fail(f"{name}: {on_disk} on disk, expected {want_files} files")
        log = (out / "log.log").read_text(encoding="utf-8")
        m = re.search(r"^Rip completed:  yes \((\d+) of (\d+) tracks\)$",
                      log, re.M)
        if not m:
            fail(f"{name}: no `Rip completed:  yes` line")
            continue
        if (int(m.group(1)), int(m.group(2))) != (len(on_disk), 3):
            fail(f"{name}: the footer says {m.group(1)} of {m.group(2)} "
                 f"tracks, and {len(on_disk)} of 3 tracks' files are on disk")
        d = json.loads(rec.read_text(encoding="utf-8"))
        ts = {t["number"]: t for t in d["rip"]["track_state"]}
        if ts[1].get("data_ripped") is not want_data or ts[1]["audio_ripped"]:
            fail(f"{name}: track 1 is data and reads data_ripped="
                 f"{ts[1].get('data_ripped')!r} audio_ripped="
                 f"{ts[1]['audio_ripped']!r}")
        for n in (2, 3):
            if ts[n].get("data_ripped") is not False or not ts[n]["audio_ripped"]:
                fail(f"{name}: audio track {n} reads data_ripped="
                     f"{ts[n].get('data_ripped')!r} audio_ripped="
                     f"{ts[n]['audio_ripped']!r}")
        flags = sum(1 for t in ts.values()
                    if t["audio_ripped"] or t.get("data_ripped"))
        if flags != d["rip"]["tracks_completed"] or flags != len(on_disk):
            fail(f"{name}: {flags} tracks flagged, tracks_completed "
                 f"{d['rip']['tracks_completed']}, {len(on_disk)} files")


def sc_kept_read_began():
    """EACH AUDIO TRACK SAYS WHEN THE READ ITS FILES CARRY BEGAN.

    Our round 36 lap 4 S13, accepted as given by Platterpus's lap 3 S6:
    `Elapsed:` says how long a read took and never when, and a `-Z` track's
    kept read can be any of its passes, so a log that supersedes a track had
    no read time to stand on. One line, directly below `Elapsed:`, in UTC.

    Checked against the test's own clock, which the binary does not share:
    each value must parse as UTC ISO 8601 and fall between this process's
    readings taken before and after the rip. On mixed.cue, so the data track,
    which has no read time in this sense, is seen to print none; and again
    under -Z, whose kept read is a spool's.
    """
    for name, extra in (("krb", ()), ("krb_z", ("-Z", "2"))):
        before = int(time.time())
        rip(name, "mixed.cue", *extra)
        after = int(time.time()) + 1
        log = (WORK / f"out_{name}" / "log.log").read_text(errors="replace", encoding="utf-8")
        lines = log.splitlines()
        elapsed = [i for i, ln in enumerate(lines)
                   if ln.startswith("    Elapsed:")]
        began = [i for i, ln in enumerate(lines)
                 if ln.startswith("    Kept read began:")]
        if len(elapsed) != 2 or len(began) != 2:
            fail(f"kept_read_began: {name}: {len(elapsed)} `Elapsed:` and "
                 f"{len(began)} `Kept read began:` lines, want 2 of each, one "
                 f"per audio track of mixed.cue")
            continue
        for e, b in zip(elapsed, began):
            if b != e + 1:
                fail(f"kept_read_began: {name}: `Kept read began:` is on line "
                     f"{b + 1}, not directly below `Elapsed:` on line {e + 1}")
            m = re.fullmatch(r"    Kept read began:    "
                             r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)", lines[b])
            if not m:
                fail(f"kept_read_began: {name}: not the agreed shape: "
                     f"{lines[b]!r}")
                continue
            when = calendar.timegm(time.strptime(m.group(1),
                                                 "%Y-%m-%dT%H:%M:%SZ"))
            if not before <= when <= after:
                fail(f"kept_read_began: {name}: {m.group(1)} is outside this "
                     f"rip, which ran from {before} to {after} by this "
                     f"process's clock (the value read {when})")

def sc_mixed():
    # The data track rips to a raw MODE1/2352 binary
    rip("mixed", "mixed.cue")
    expect("mixed", "1.bin", "2.flac:2", "3.flac:2", "log.log", "sheet.cue")
    data_track("mixed", "mixed.bin", 1, 0, 150)

    sheet = (WORK / "out_mixed" / "sheet.cue").read_text(encoding="utf-8")
    if 'FILE "1.bin" BINARY' not in sheet or "TRACK 01 MODE1/2352" not in sheet:
        fail("mixed: the CUE sheet does not reference the data track")

    # Data track selected via rip indices
    rip("idx", "mixed.cue", "-l", "1,2")
    expect("idx", "1.bin", "2.flac:2", "log.log", "sheet.cue")

    # -X leaves data tracks alone, and produces no stray file
    rip("nodata", "mixed.cue", "-X")
    expect("nodata", "2.flac:2", "3.flac:2", "log.log", "sheet.cue")

    # ...and its CUE sheet names only the files the rip wrote, read from the
    # rip's folder: `.35`'s named the data track's `1.bin`, which -X never
    # writes, under a TRACK 01 (US-46, our round 43 lap 1 S5). -J's sheet is
    # the one the same rip writes, so it is held against the same folder.
    written = sorted(p.name for p in (WORK / "out_nodata").glob("*.flac"))
    rip("nodata_cue", "mixed.cue", "-X", "-J")
    for name in ("nodata", "nodata_cue"):
        sheet = (WORK / f"out_{name}" / "sheet.cue").read_text(encoding="utf-8").splitlines()
        named = [m.group(1) for m in (re.match(r'^FILE "(.*)" \S+$', ln) for ln in sheet) if m]
        tracks = [ln.split()[1] for ln in sheet if ln.startswith("  TRACK ")]
        if written != ["2.flac", "3.flac"] or named != written or tracks != ["02", "03"]:
            fail(f"mixed: -X{' -J' if name.endswith('_cue') else ''}: the CUE sheet "
                 f"names files {named} and tracks {tracks}; the -X rip wrote "
                 f"{written}, and want tracks 02 and 03 alone")

    # Every sector's EDC is checked, so a damaged one is caught even when the
    # read itself succeeds
    if "Sector EDC:    all 150 sectors match" not in (WORK / "mixed.log").read_text(encoding="utf-8"):
        fail("mixed: data track EDCs not verified")

    damaged = bytearray((WORK / "mixed.bin").read_bytes())
    damaged[10 * 2352 + 100] ^= 0x01
    (WORK / "damaged.bin").write_bytes(damaged)
    (WORK / "damaged.cue").write_text((WORK / "mixed.cue").read_text(encoding="utf-8")
                                      .replace("mixed.bin", "damaged.bin"), encoding="utf-8")
    ec, log = crip("-d", WORK / "damaged.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-r", "1", "-o", "flac", "-D", WORK / "out_damaged",
                   "-L", "log", "-M", "sheet")
    if ec == 0 or "Sector EDC mismatch at LSN 10!" not in log or \
       "1 of 150 sectors mismatched" not in log:
        fail(f"damaged: EDC mismatch not reported (exit {ec})")


def sc_trailing():
    # A trailing data track with a pregap: the pregap is dropped rather than
    # taken for a CD-Extra session gap, so no audio is lost to it
    rip("trailing", "trailing.cue")
    expect("trailing", "1.flac:2", "2.flac:2", "3.bin", "log.log", "sheet.cue")
    data_track("trailing", "trailing.bin", 3, 375, 150)

    # Merging the pregap prepends it to the data track instead
    rip("merge", "trailing.cue", "-p", "3=merge")
    expect("merge", "1.flac:2", "2.flac:2", "3.bin", "log.log", "sheet.cue")
    data_track("merge", "trailing.bin", 3, 300, 225)

    # CD-Extra data tracks are CD-ROM XA, the CUE sheet must say mode 2, and
    # the form 1 EDC covers the subheader rather than the sync and header
    xa = bytearray((WORK / "trailing.bin").read_bytes())
    for lsn in range(375, 525):
        sector = xa[lsn * 2352:(lsn + 1) * 2352]
        sector[15] = 2
        sector[16:2072] = bytes([0, 0, 0x08, 0] * 2) + sector[16:2064]
        sector[2072:2076] = edc(sector[16:2072]).to_bytes(4, "little")
        xa[lsn * 2352:(lsn + 1) * 2352] = sector
    (WORK / "xa.bin").write_bytes(xa)
    (WORK / "xa.cue").write_text((WORK / "trailing.cue").read_text(encoding="utf-8")
                                 .replace("trailing.bin", "xa.bin")
                                 .replace("MODE1/2352", "MODE2/2352"), encoding="utf-8")

    # The sectors win over a TOC calling them mode 1
    shutil.copy(WORK / "xa.bin", WORK / "xa_toc.bin")
    (WORK / "xa_toc.cue").write_text((WORK / "trailing.cue").read_text(encoding="utf-8")
                                     .replace("trailing.bin", "xa_toc.bin"), encoding="utf-8")

    for name, img, extra in (("xa", "xa.cue", ()), ("xa_cue", "xa.cue", ("-J",)),
                             ("xa_toc", "xa_toc.cue", ())):
        rip(name, img, *extra)
        if "TRACK 03 MODE2/2352" not in (WORK / f"out_{name}" / "sheet.cue").read_text(encoding="utf-8"):
            fail(f"{name}: CUE sheet doesn't give the data track as mode 2")
    if "Sector EDC:    all 150 sectors match" not in (WORK / "xa.log").read_text(encoding="utf-8"):
        fail("xa: mode 2 form 1 EDCs not verified")


def write_toc(name, sectors, tracks):
    """A CUE sheet and a matching (sparse) BIN, tracks are number/type/LSN"""
    with open(WORK / f"{name}.bin", "wb") as f:
        f.truncate(sectors * 2352)

    lines = [f'FILE "{name}.bin" BINARY']
    for number, kind, lsn in tracks:
        lines.append(f"  TRACK {number:02d} {kind}")
        lines.append("    INDEX 01 %02d:%02d:%02d"
                     % (lsn // (75 * 60), lsn // 75 % 60, lsn % 75))
    (WORK / f"{name}.cue").write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_ids(img, discid, cddb, toc, arid):
    ec, log = crip("-d", WORK / img, "-I", "-N", "-A", "-U", "-P", "0")
    if ec != 0:
        fail(f"discid {img}: cyanrip exited with {ec}")
        return

    have = {}
    for line in log.splitlines():
        line = line.strip()
        if line.startswith("DiscID:"):
            have["discid"] = line.split()[-1]
        elif line.startswith("CDDB ID:"):
            have["cddb"] = line.split()[-1]
        elif line.startswith("AccurateRip ID:"):
            have["arid"] = line.split()[-1]
        elif "attach?toc=" in line:
            have["toc"] = line.split("attach?toc=")[1].split("&")[0]

    for key, want in (("discid", discid), ("cddb", cddb), ("toc", toc),
                      ("arid", arid)):
        if have.get(key) != want:
            fail(f"discid {img}: {key} {have.get(key)} != {want}")


def sc_discid():
    # The DiscID, CDDB ID and TOC are what libdiscid's mb_disc_load_toc() and
    # create_disc_id() produce for the same TOC. The AccurateRip ID weights
    # audio tracks by list position, uses the real lead-out, and carries a
    # FreeDB ID computed over the full TOC, data tracks included; the whole
    # combination was verified against live AccurateRip database entries.

    # A data track at the front is still a part of the hashed TOC
    check_ids("mixed.cue", "IWFVjcDW_sHbcouxZ99EXu2rOyw-", "0C000603",
              "1+3+600+150+300+450", "00000384-00000834-0c000603")

    # A trailing data track stands in for the lead-out, one session gap
    # early, in the MusicBrainz IDs alone - AccurateRip keeps the real one
    write_toc("extra", 14400, [(1, "AUDIO", 0), (2, "AUDIO", 1000),
                               (3, "MODE1/2352", 13400)])
    check_ids("extra.cue", "1R2GmWmzvVJpk3OOqrZc8TEHcmQ-", "08001A02",
              "1+2+2150+150+1150", "00003c28-0000b091-1100c003")

    # Only the first of several trailing data tracks decides the lead-out;
    # the extra data track still counts towards AccurateRip's FreeDB ID
    write_toc("extra2", 14400, [(1, "AUDIO", 0), (2, "AUDIO", 1000),
                                (3, "MODE1/2352", 13400),
                                (4, "MODE1/2352", 14000)])
    check_ids("extra2.cue", "1R2GmWmzvVJpk3OOqrZc8TEHcmQ-", "08001A02",
              "1+2+2150+150+1150", "00003c28-0000b091-2200c004")

    if not CUE_TRACK_NUMBERS:
        print("first3: libcdio renumbers CUE sheet tracks, skipping")
        return

    # Offsets are hashed by track number rather than by position
    write_toc("first3", 3000, [(3, "AUDIO", 0), (4, "AUDIO", 1000),
                               (5, "AUDIO", 2000)])
    check_ids("first3.cue", "Hq2wagZiFOC__Il_nRSlGDfLpzc-", "12002A05",
              "3+5+3150+150+1150+2150", "00001770-00004e21-12002803")


def sc_nrg():
    # NRG with a DAOX pregap on track 2
    rip("nrg", "cdda.nrg")
    expect("nrg", "1.flac:3", "2.flac:3", "log.log", "sheet.cue")


def sc_contract_covers_log():
    # Every label a real rip prints must be known to the contract.
    #
    # This is the floor the contract could previously decay past, and
    # Platterpus proposed it in their 2026-08-14 hand-off §6: "run a real rip,
    # extract every label from the resulting log, and fail the generator if any
    # is absent from P2". We built only the first half of that fix -- the
    # generator changes -- and this is the second, which is what found the
    # defect the first half did not:
    #
    #   `Log FUN512: ` is written with a bare fprintf() to the logfile, never
    #   through cyanrip_log(), because it is the checksum OVER the log and must
    #   be appended after the log is otherwise finished. The scanner knew
    #   cyanrip_log(), genopt and fprintf(stderr) and had no pattern for it, so
    #   a stable line present in EVERY logfile -- the one `-Y/--verify-log`
    #   round-trips -- was absent from every provider contract ever published.
    #
    # A positive check ("the labels I expected are there") could never have
    # found that, because nobody expected it. This asks the log what it says.
    rip("cov", "pregap.cue", "-Z", "2", "-G", "-Q")
    log = (WORK / "out_cov" / "log.log").read_text(encoding="utf-8")
    contract = (ROOT / "PROVIDER-CONTRACT.md").read_text(encoding="utf-8")

    # Column-0 labels only: an indented row is a per-track field, and the
    # label must be followed by whitespace so `Ripping finished at 2026-08-15T20:`
    # is not read as a label ending in the timestamp's own colon.
    labels = sorted(set(re.findall(r"^([A-Z][A-Za-z0-9 /()-]*:)(?=\s)", log, re.M)))
    if len(labels) < 15:
        fail(f"contract_covers_log: only {len(labels)} labels found -- the "
             "extraction is broken, not the contract")
        return

    # Two labels are libavfilter's, not ours, and the contract says so in P3
    # rather than publishing them as API. `Album Loudness Summary:` is the
    # split case: `Album Loudness` is ours, ` Summary:` is the filter's.
    NOT_OURS = {"Summary:", "Album Loudness Summary:"}

    missing = [l for l in labels
               if l not in NOT_OURS and l.rstrip(":") not in
               {n.rstrip(":") for n in NOT_OURS}
               and l not in contract]
    if missing:
        fail("contract_covers_log: the log prints labels the contract has "
             "never heard of, so they sit outside our own breaking-change "
             f"rule: {missing}")


def sc_contract_line_shapes():
    """A contract row must be renderable as the LINE the binary prints.

    sc_contract_covers_log() asks whether every column-0 label the log prints
    is known to the contract. It cannot ask this, for two structural reasons:
    it extracts column-0 labels only, so every indented per-track field is out
    of scope, and it tests `label in contract` -- a substring check over the
    whole document, which is satisfied by the document being wrong. Both
    limits are real and neither is a defect in that scenario; this is the
    other half.

    WHAT IT CATCHES, and what it was written from. The generator deleted every
    `\n` in a format string, including INTERIOR ones, so a two-line message was
    published as one string the binary never prints. Measured on this tree:

        P2 published  `Embedded cover art:    %s: %ix%i %s`
        a real rip prints
            Embedded cover art:
              Front: 8x8 PNG (Portable Network Graphics) image

    P5 had it worse -- `...for writing: %s!Invalid folder name? Try -D
    <folder>.` runs two sentences together with no separator at all -- and P2
    is the surface we undertake not to reword without a round. A consumer
    deriving a matcher from either row could never match, and both rows looked
    complete.

    THE DISCRIMINATOR IS THE PADDING, not the label. A fused row still STARTS
    with the right label, so any check that strips the row before comparing
    passes on both readings -- which is how the first draft of this scenario
    failed to fail. What separates them is what follows the label: the real
    line ends there, and the fused row claims four more spaces and another
    field. So the label is matched stripped, to find the line at all, and then
    the row's own text is required to be a prefix of it verbatim.

    Rows for lines this rip does not print are skipped rather than failed --
    most of P2 needs a drive. That is a deliberate limit, and it is why the
    scenario also asserts a floor on how many rows it actually checked: a
    version that matched nothing would pass in silence.
    """
    # -C so the cover-art block, which is the two-line case, is in the log.
    rip("shapes", "basic.cue", "-C", f"Front={FIX / 'art.png'}")
    log = (WORK / "out_shapes" / "log.log").read_text(encoding="utf-8")
    lines = [l.rstrip("\n") for l in log.splitlines()]
    stripped = [l.lstrip() for l in lines]

    contract = (ROOT / "PROVIDER-CONTRACT.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| `[^`]+:\d+` \| `(.+?)` \|", contract, re.M)
    if len(rows) < 100:
        fail(f"contract_line_shapes: {len(rows)} rows read from the contract "
             "-- the table's shape moved and this is reading the wrong thing")
        return

    checked = 0
    for row in rows:
        # The contract escapes an embedded quote as markdown, not as C.
        for seg in row.replace('\\"', '"').split("\\n"):
            lit = seg.split("%")[0]
            key = lit.strip()
            if len(key) < 8:
                continue          # too short to identify a line
            hits = [s for s in stripped if s.startswith(key)]
            if not hits:
                continue          # this line is not in this rip's log
            checked += 1
            want = lit.lstrip()   # keep the TRAILING padding: it is the test
            if not any(s.startswith(want) for s in hits):
                fail(f"contract_line_shapes: the contract publishes "
                     f"{lit!r} but the log's line is {hits[0][:60]!r} -- the "
                     f"row is not the line, so a consumer matching it never "
                     f"matches")

    if checked < 10:
        fail(f"contract_line_shapes: only {checked} row(s) were matched "
             "against a log line -- the scan is broken, not the contract")


def sc_album_loudness():
    # Album-level loudness must be readable from lines we own.
    #
    # Only the two words `Album Loudness` were ours -- the ` Summary:` tail and
    # every value under it are libavfilter's ebur128 output, wording our own
    # contract marks as moving when FFmpeg does. So one FFmpeg release could
    # empty a consumer's whole album_loudness field silently, with no version
    # signal to branch on and nothing else in the log to fall back to. Round 8,
    # Platterpus's 2026-08-14 hand-off §1.
    #
    # Asserted against libavfilter's OWN block in the same log, not against
    # constants: a test comparing our line to a string we wrote proves only
    # that a constant can be printed, and both halves come from the same filter
    # so they must agree exactly.
    rip("albloud", "pregap.cue", "-G")
    whole = (WORK / "out_albloud" / "log.log").read_text(encoding="utf-8")

    # Bounded to the album block. Every ripped track prints an ebur128
    # `Summary:` of its own, so an unbounded search finds track 1's numbers and
    # compares them against the album's -- which is what the first version of
    # this test did, reporting a mismatch that was entirely its own.
    start = whole.find("Album Loudness Summary:")
    if start < 0:
        fail("album_loudness: no album block at all")
        return
    log = whole[start:]

    def one(pat, what):
        m = re.search(pat, log, re.M)
        if not m:
            fail(f"album_loudness: no {what} line")
        return m.group(1) if m else None

    theirs = {
        "I": one(r"^\s+I:\s+(-?\d+\.\d)\s+LUFS", "libav integrated"),
        "LRA": one(r"^\s+LRA:\s+(-?\d+\.\d)\s+LU", "libav LRA"),
        "low": one(r"^\s+LRA low:\s+(-?\d+\.\d)\s+LUFS", "libav LRA low"),
        "high": one(r"^\s+LRA high:\s+(-?\d+\.\d)\s+LUFS", "libav LRA high"),
    }
    ours = {
        "I": one(r"^Album integrated loudness \(R128\): (-?\d+\.\d) LUFS", "owned integrated"),
        "LRA": one(r"^Album loudness range \(R128\):\s+(-?\d+\.\d) LU", "owned LRA"),
        "low": one(r"^Album loudness range \(R128\):.*\((-?\d+\.\d) to", "owned LRA low"),
        "high": one(r"^Album loudness range \(R128\):.*to (-?\d+\.\d) LUFS", "owned LRA high"),
    }
    for k in theirs:
        if theirs[k] is not None and ours[k] != theirs[k]:
            fail(f"album_loudness: our {k} is {ours[k]} but libavfilter's own "
                 f"block says {theirs[k]} in the same log")

    # Peaks likewise, and both `Peak:` rows are ambiguous alone -- the sample
    # one comes first under `Sample peak:`, the true one under `True peak:`.
    peaks = re.findall(r"^\s+(?:Sample|True) peak:\n\s+Peak:\s+(-?\d+\.\d) dBFS",
                       log, re.M)
    if len(peaks) != 2:
        fail(f"album_loudness: expected 2 libav peak rows, found {len(peaks)}")
    else:
        for label, want in (("sample", peaks[0]), ("true", peaks[1])):
            got = one(rf"^Album {label} peak level:\s+(-?\d+\.\d) dBFS",
                      f"owned {label} peak")
            if got != want:
                fail(f"album_loudness: our {label} peak is {got} but "
                     f"libavfilter's own block says {want}")

    # The qualifier is load-bearing: unqualified, it collides with
    # libavfilter's own heading in the same log.
    if re.search(r"^Album integrated loudness:", log, re.M):
        fail("album_loudness: the (R128) qualifier is gone, so the label "
             "collides with libavfilter's own unqualified heading")


def sc_filters():
    # The HDCD and deemphasis filter graphs, verified on raw PCM output
    rip("plain", "basic.cue", "-o", "pcm")
    expect("plain", "1.pcm", "2.pcm", "log.log", "sheet.cue")
    plain_size = (WORK / "out_plain" / "1.pcm").stat().st_size
    if plain_size != 4 * 44100 * 2 * 2:
        fail(f"plain: 1.pcm is {plain_size} bytes")

    # HDCD decodes to 24-bit, so raw output must be s32
    rip("hdcd", "basic.cue", "-o", "pcm", "-H")
    hdcd_size = (WORK / "out_hdcd" / "1.pcm").stat().st_size
    if hdcd_size != 2 * plain_size:
        fail(f"hdcd: 1.pcm is {hdcd_size} bytes, wanted {2 * plain_size}")

    # Forced deemphasis must actually alter the audio
    rip("forced", "basic.cue", "-o", "pcm", "-E")
    if pcm_md5("forced", 1) == pcm_md5("plain", 1):
        fail("-E did not change the audio")

    # TOC preemphasis flags trigger automatic deemphasis, matching -E;
    # -W disables it, matching an unfiltered rip
    rip("auto", "preemph.cue", "-o", "pcm")
    if pcm_md5("auto", 1) != pcm_md5("forced", 1):
        fail("automatic deemphasis output doesn't match -E")

    rip("off", "preemph.cue", "-o", "pcm", "-W")
    if pcm_md5("off", 1) != pcm_md5("plain", 1):
        fail("-W did not disable deemphasis")

    # Platterpus passes -W on every rip from its 0.7.102 (their round 31
    # lap 3 S3), so this is the record their reader gets for a flagged
    # track: the flag, no claim of de-emphasis, and FLAGS PRE telling a
    # player the file still needs it. Read from the logfile and the cue, the
    # two artifacts that persist; sc_deemph_with_hdcd covers -H -W.
    # From .36 the line says whether the sub-code was read, and an image has
    # none to read (our round 43 lap 1 S14, Platterpus's lap 2 S7).
    off_log = (WORK / "out_off" / "log.log").read_text(encoding="utf-8")
    emph = re.findall(r"^  Preemphasis:   (.*)$", off_log, re.M)
    if emph != ["present (TOC; subcode not read)"] * 2:
        fail(f"-W: the logfile's Preemphasis lines are {emph}, wanted "
             "'present (TOC; subcode not read)' on both flagged tracks and "
             "nothing after it")
    off_cue = (WORK / "out_off" / "sheet.cue").read_text(encoding="utf-8")
    if off_cue.count("    FLAGS PRE\n") != 2:
        fail("-W: the cue does not flag both pre-emphasised tracks PRE")


def sc_deemph_with_hdcd():
    """-H must not silently swallow de-emphasis. Round 15 lap 14 §5 item 2.

    The filter description was a TERNARY CASCADE -- `hdcd ? "hdcd" :
    deemphasis ? "aemphasis=type=cd" : ...` -- so whenever both were asked for,
    hdcd matched and aemphasis was never reached. Nothing anywhere said so: the
    log printed "(deemphasis applied)" and the cue omitted FLAGS PRE, both
    reading the SETTING rather than the graph, so the audio, the log and the
    cue were self-consistently wrong and no artifact carried a trace.

    THE INPUT THE SUITE NEVER USED IS BOTH AT ONCE. sc_filters() covers -H
    alone and -E alone, and neither can distinguish a cascade from a
    composition -- with only one of the two set, selecting and composing give
    byte-identical output. That is the same shape as the album_artist survivor:
    a pair of cases that agree under both readings cannot separate them.

    Every check here is a comparison between two rips of the SAME fixture, so
    none of them can be satisfied by silence, by an empty file, or by a
    constant this file also wrote.
    """
    # -H -E against -H alone. If de-emphasis reaches the graph the samples
    # differ; if it is swallowed they are identical.
    rip("hb_hdcd", "basic.cue", "-o", "pcm", "-H")
    rip("hb_both", "basic.cue", "-o", "pcm", "-H", "-E")
    if pcm_md5("hb_both", 1) == pcm_md5("hb_hdcd", 1):
        fail("deemph_with_hdcd: -H -E gives byte-identical audio to -H alone, "
             "so de-emphasis never reached the filter graph")

    # ...and hdcd must still be there. HDCD decodes to 20 bits carried in s32,
    # so its raw output is twice the size of a 16-bit rip. A composition that
    # dropped hdcd instead of aemphasis would pass the check above.
    plain = (WORK / "out_hb_hdcd" / "1.pcm").stat().st_size
    both = (WORK / "out_hb_both" / "1.pcm").stat().st_size
    if both != plain:
        fail(f"deemph_with_hdcd: -H -E wrote {both} bytes against -H's "
             f"{plain} -- hdcd is no longer in the graph")

    # ...and it is not merely -E's output either, which would mean the
    # composition ran aemphasis and dropped hdcd while keeping the format.
    rip("hb_emph", "basic.cue", "-o", "pcm", "-E")
    if pcm_md5("hb_both", 1) == pcm_md5("hb_emph", 1):
        fail("deemph_with_hdcd: -H -E gives byte-identical audio to -E alone")

    # The automatic path, which is the one a real pre-emphasised disc takes:
    # -H on preemph.cue must de-emphasise, so it must differ from -H -W.
    rip("hb_auto", "preemph.cue", "-o", "pcm", "-H")
    rip("hb_off", "preemph.cue", "-o", "pcm", "-H", "-W")
    if pcm_md5("hb_auto", 1) == pcm_md5("hb_off", 1):
        fail("deemph_with_hdcd: -H on a pre-emphasised disc matches -H -W, "
             "so the TOC flag reached the log but not the audio")

    # The log's claim and the cue's flag must agree with what just happened.
    # These read the same predicate the graph does, so they cannot drift from
    # it again -- but a test that assumes that is a test asserting its own
    # construction, so both are read from the artifacts.
    auto_log = (WORK / "hb_auto.log").read_text(encoding="utf-8")
    if "(deemphasis applied)" not in auto_log:
        fail("deemph_with_hdcd: -H on preemph.cue de-emphasised the audio but "
             "the log does not say so")
    off_log = (WORK / "hb_off.log").read_text(encoding="utf-8")
    if "(deemphasis applied)" in off_log:
        fail("deemph_with_hdcd: -H -W left the audio pre-emphasised and the "
             "log claims de-emphasis was applied")

    auto_cue = (WORK / "out_hb_auto" / "sheet.cue").read_text(encoding="utf-8")
    if "FLAGS PRE" in auto_cue:
        fail("deemph_with_hdcd: the audio was de-emphasised and the cue still "
             "flags it PRE, which tells a player to de-emphasise it twice")
    off_cue = (WORK / "out_hb_off" / "sheet.cue").read_text(encoding="utf-8")
    if "FLAGS PRE" not in off_cue:
        fail("deemph_with_hdcd: -H -W left the audio pre-emphasised and the "
             "cue does not flag it")

    # WHAT THE LOG CAN WITNESS, and the two halves want opposite things.
    #
    # Found by the 2026-09-22 acceptance session. Its section P3 ran -H -E and
    # -H -W on track 1 of a real disc back to back and every audio figure came
    # out identical to the digit -- EAC CRC32, both Accurip checksums, sample
    # peak, true peak, the R128 pair and all five REPLAYGAIN_* tags. That reads
    # like the cascade defect above returning and it is not: the rips ABOVE
    # prove the audio differs. What it shows is that no reported figure moves
    # with it, and the two reasons need opposite treatment.
    #
    # KEEP. EAC CRC32 is defined over the raw samples off the disc, the way EAC
    # and AccurateRip define theirs -- crip_process_checksums() takes the same
    # `data` that is then handed to the encoders (src/cyanrip_main.c:872). It
    # MUST NOT move when a filter is added, or a de-emphasised or HDCD rip
    # stops matching the AccurateRip database. This half is a guarantee.
    #
    # FOLLOWS. The loudness block was measured pre-filter too, and that was
    # wrong: filter_frame() pushed the INPUT frame into the ebur128 graph and
    # only afterwards into the de-emphasis/HDCD graph whose output reaches the
    # encoders, so Sample peak level, True peak level, the R128 figures and
    # every REPLAYGAIN_* tag described audio that was not in the file. FIXED for
    # .20 (measure_frame(), src/cyanrip_encode.c): they are now measured on
    # what the encoders receive, so between -H -E and -H, two rips delivering
    # different audio, they MUST differ. That each one matches its own file is
    # sc_loudness_after_filter()'s, against the delivered bytes.
    KEEP = ["EAC CRC32:"]
    FOLLOWS = ["Sample peak level:", "True peak level:",
               "Integrated loudness (R128):", "REPLAYGAIN_TRACK_PEAK:"]

    def fields(name, labels):
        text = (WORK / f"{name}.log").read_text(encoding="utf-8")
        out = {}
        for line in text.splitlines():
            s = line.strip()
            for lab in labels:
                if s.startswith(lab):
                    out[lab] = s[len(lab):].strip()
        return out

    for kind, labels in (("checksum", KEEP), ("loudness", FOLLOWS)):
        both, hdcd = fields("hb_both", labels), fields("hb_hdcd", labels)
        # A comparison of two empty dicts is satisfied by finding nothing --
        # the defect this suite has hit three times. Require the labels first.
        if not both or both.keys() != hdcd.keys():
            fail(f"deemph_with_hdcd: expected {labels} in both logs, found "
                 f"{sorted(both)} and {sorted(hdcd)} -- the comparison below "
                 f"would have been vacuous")
        for lab, v in both.items():
            if kind == "checksum" and v != hdcd[lab]:
                fail(f"deemph_with_hdcd: '{lab}' moved between -H -E and "
                     f"-H ({v!r} vs {hdcd[lab]!r}). It is defined over the "
                     f"raw disc samples; a post-filter value stops matching "
                     f"AccurateRip on every de-emphasised disc")
            elif kind == "loudness" and v == hdcd[lab]:
                fail(f"deemph_with_hdcd: '{lab}' is {v!r} for both -H -E and "
                     f"-H, which deliver different audio. The figure is being "
                     f"measured before the filter graph again")

    # `Filtered:` NAMES THE FILTERS THAT RAN, on every track block, because
    # the checksums above it are of the read and the file is not (our round
    # 38 lap 1 S7, Platterpus's lap 2 S4; the review of 2026-11-03, A6). One
    # line per track, in the order the graph runs them, and none when no
    # filter ran. Counted against the blocks' own `Accurip:` lines, so a
    # line printed on some tracks only cannot pass.
    rip("hb_plain", "basic.cue", "-o", "pcm")
    tail = "; the checksums and AccurateRip verdicts above are of the read, before the filter"
    for name, filters in (("hb_hdcd", "hdcd"), ("hb_both", "hdcd, de-emphasis"),
                          ("hb_emph", "de-emphasis"), ("hb_auto", "hdcd, de-emphasis"),
                          ("hb_off", "hdcd"), ("hb_plain", None)):
        f = WORK / f"out_{name}" / "log.log"
        text = f.read_text(encoding="utf-8") if f.exists() else ""
        blocks = len(re.findall(r"^  AccurateRip:   ", text, re.M))
        got = re.findall(r"^  Filtered:      (.*)$", text, re.M)
        want = [] if filters is None else [filters + tail] * blocks
        if not blocks or got != want:
            fail(f"deemph_with_hdcd: {name}: {blocks} track block(s) and "
                 f"`Filtered:` lines {got!r}; want {want!r}")


def sc_loudness_after_filter():
    """THE LOUDNESS FIGURES DESCRIBE THE AUDIO IN THE FILE.

    Found by the 2026-09-22 acceptance session's P3 section and measured on
    images since; fixed for .20. ebur128 and the direct peak scan were fed the
    frame built from the read buffer, and the de-emphasis and HDCD graph ran
    downstream of them, so on a de-emphasised or HDCD rip the peak lines, the
    R128 pair, the album rows and every REPLAYGAIN_* tag described audio that
    was not in the file. It needs no flag: de-emphasis is on by default and
    applies to any track the TOC flags, and Platterpus passes none of -E, -W
    or -H, so their users meet it on every pre-emphasised disc.

    THE FIXTURE HAS TO BE ABLE TO SHOW IT. preemph.cue carries the suite's
    square wave, whose energy is mostly below the emphasis curve: its two
    delivered files differ by 0.10 dB of RMS, under the log's 0.1 LU
    precision. So this builds a 10 kHz tone at -1 dBFS flagged PRE, which
    de-emphasis cuts by about 7.6 dB, and every figure is checked against the
    DELIVERED BYTES, an artifact this program's measurement does not produce.

    The -W rip must be byte-identical to its source, which also rules out
    libcdio-paranoia's byte-order guess (docs/KNOWN-ISSUES.md, known
    external bugs): a synthetic tone that ripped byte-swapped would make
    every figure here about the wrong audio.
    """
    n = 44100 * 4
    amp = 10 ** (-1 / 20) * 32767
    tone = b"".join(struct.pack("<hh", v, v) for v in (
        int(round(amp * math.sin(2 * math.pi * 10000 * i / 44100)))
        for i in range(n)))
    (WORK / "treble.bin").write_bytes(tone)
    (WORK / "treble.cue").write_text(
        'FILE "treble.bin" BINARY\n  TRACK 01 AUDIO\n    FLAGS PRE\n'
        '    INDEX 01 00:00:00\n', encoding="utf-8")

    def logged(text, label):
        for line in text.splitlines():
            s = line.strip()
            if s.startswith(label):
                m = re.search(r"(-?\d+(?:\.\d+)?) (?:dBFS|LUFS)", s)
                if m:
                    return float(m.group(1))
                m = re.search(r"(-?\d+\.\d+)$", s)
                return float(m.group(1)) if m else None
        return None

    def delivered(name, width):
        data = (WORK / f"out_{name}" / "1.pcm").read_bytes()
        fmt, scale = ("h", 32768.0) if width == 2 else ("i", 2147483648.0)
        s = struct.unpack(f"<{len(data) // width}{fmt}", data)
        peak = max(abs(x) for x in s) / scale
        rms = math.sqrt(sum(float(x) * x for x in s) / len(s)) / scale
        return data, 20 * math.log10(peak), 20 * math.log10(rms), peak

    runs = {}
    for name, extra, width in (("tone_auto", [], 2), ("tone_off", ["-W"], 2),
                               ("tone_hdcd", ["-H", "-W"], 4)):
        ec, _ = crip("-d", WORK / "treble.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-o", "pcm", "-D", WORK / f"out_{name}",
                     "-F", "{track}", "-L", "log", *extra)
        if ec != 0:
            fail(f"loudness_after_filter: {name}: cyanrip exited {ec}")
            return
        text = (WORK / f"out_{name}" / "log.log").read_text(errors="replace", encoding="utf-8")
        runs[name] = (text,) + delivered(name, width)

    off_bytes = runs["tone_off"][1]
    if off_bytes != tone:
        fail("loudness_after_filter: -W did not deliver the source bytes, so "
             "the tone was not ripped as written (byte order?) and nothing "
             "below is about the audio this test built")
        return
    if runs["tone_auto"][1] == tone:
        fail("loudness_after_filter: the flagged tone was delivered "
             "unchanged, so de-emphasis did not run and this test cannot tell "
             "a pre-filter measurement from a post-filter one")
        return

    for name, (text, _, peak_db, rms_db, peak_lin) in runs.items():
        got = logged(text, "Sample peak level:")
        if got is None or abs(got - peak_db) > 0.1:
            fail(f"loudness_after_filter: {name}: the log's Sample peak level "
                 f"is {got} dBFS and the delivered file peaks at "
                 f"{peak_db:.2f} dBFS")
        album = logged(text, "Album sample peak level:")
        if album is None or abs(album - peak_db) > 0.1:
            fail(f"loudness_after_filter: {name}: Album sample peak level is "
                 f"{album} dBFS against the delivered {peak_db:.2f} dBFS")
        tp = logged(text, "REPLAYGAIN_TRACK_PEAK:")
        # A true peak is never below the sample peak, and on a 10 kHz tone it
        # is within about 1.5 dB of it.
        if tp is None or not (peak_lin * 0.999 <= tp <= peak_lin * 10 ** (1.5 / 20)):
            fail(f"loudness_after_filter: {name}: REPLAYGAIN_TRACK_PEAK is {tp}, "
                 f"not a true peak of a file whose samples peak at "
                 f"{peak_lin:.6f}")
        if "Read-path peak disagreement" in text:
            fail(f"loudness_after_filter: {name}: the read-path check fired. It "
                 f"compares the read buffer with the frames built from it, "
                 f"before any filter, and those still agree")

    # One tone at two levels: its K-weighted loudness moves exactly as its
    # level does, so the two rips' R128 figures must differ by what the
    # delivered files differ by.
    auto, off = runs["tone_auto"], runs["tone_off"]
    lufs_auto = logged(auto[0], "Integrated loudness (R128):")
    lufs_off = logged(off[0], "Integrated loudness (R128):")
    if lufs_auto is None or lufs_off is None:
        fail("loudness_after_filter: no Integrated loudness (R128) line")
    elif abs((lufs_auto - lufs_off) - (auto[3] - off[3])) > 0.3:
        fail(f"loudness_after_filter: the R128 figures differ by "
             f"{lufs_auto - lufs_off:.1f} LU and the delivered files by "
             f"{auto[3] - off[3]:.2f} dB of RMS")


def flac_vorbis_comments(path):
    """The VORBIS_COMMENT block of a FLAC file, read from its bytes.

    Read here rather than through ffprobe, which this environment lacks, and
    because the file is the independent artifact: the log's Metadata block is
    printed from the same dictionary the muxer was handed, so comparing the log
    to itself would prove only that one dictionary agrees with itself."""
    data = path.read_bytes()
    if data[:4] != b"fLaC":
        return None
    pos, tags = 4, {}
    while pos + 4 <= len(data):
        head = data[pos]
        size = int.from_bytes(data[pos + 1:pos + 4], "big")
        body = data[pos + 4:pos + 4 + size]
        if head & 0x7F == 4:
            n = int.from_bytes(body[:4], "little")
            q = 4 + n
            count = int.from_bytes(body[q:q + 4], "little")
            q += 4
            for _ in range(count):
                n = int.from_bytes(body[q:q + 4], "little")
                k, _, v = body[q + 4:q + 4 + n].decode("utf-8", "replace").partition("=")
                tags.setdefault(k.upper(), []).append(v)
                q += 4 + n
            return tags
        if head & 0x80:
            break
        pos += 4 + size
    return tags


def sc_media_tag():
    """The `media` tag says CD, whatever -H says. Round 26's real test.

    It was `decode_hdcd ? "HDCD" : "CD"` -- upstream's -- set before a sample
    is read, so every -H rip was tagged HDCD. The rig's P3 section runs -H on a
    disc that is not HDCD, and every filed transcript of it prints
    `HDCD detected: no` above `media: HDCD` in the same track block. -H is a
    request to decode, not a statement about the disc, and the header is
    written before the hdcd filter can say anything.

    The fixture is not HDCD either, and the log is required to say so first:
    if it ever reported `HDCD detected: yes`, CD would still be true, but this
    test would no longer be about the case the rig found."""
    for name, extra in (("media_h", ("-H",)), ("media_plain", ())):
        rip(name, "basic.cue", *extra)
        log = (WORK / f"{name}.log").read_text(encoding="utf-8")
        if extra and not re.search(r"^\s+HDCD detected: no$", log, re.M):
            fail(f"media_tag: {name}: no `HDCD detected: no` line, so the "
                 f"premise of this check is gone")
        logged = re.findall(r"^\s+MEDIA:\s+(\S+)$", log, re.M)
        if logged != ["CD", "CD"]:
            fail(f"media_tag: {name}: the log's Metadata blocks say media "
                 f"{logged}, wanted ['CD', 'CD']")
        for track in (1, 2):
            tags = flac_vorbis_comments(WORK / f"out_{name}" / f"{track}.flac")
            if tags is None or not tags:
                fail(f"media_tag: {name}: {track}.flac has no readable "
                     f"VORBIS_COMMENT block, so nothing was checked")
                continue
            if tags.get("MEDIA") != ["CD"]:
                fail(f"media_tag: {name}: {track}.flac is tagged MEDIA="
                     f"{tags.get('MEDIA')}, wanted ['CD']. -H asks for a "
                     f"decode; it does not make the disc an HDCD")


def raw_tags(path):
    """(key, value) pairs as the file spells them, case untouched: Vorbis
    comments (FLAC, Opus, Ogg Vorbis), APEv2 (WavPack, TTA), and ID3v2 TXXX
    descriptions (MP3, as `TXXX:<description>` with no value). None when the
    container carries none of those. flac_vorbis_comments() upper-cases every
    key, so it cannot see the case this scenario is about."""
    d = path.read_bytes()

    def vorbis_at(q):
        n = int.from_bytes(d[q:q + 4], "little")
        q += 4 + n
        count = int.from_bytes(d[q:q + 4], "little")
        q += 4
        out = []
        for _ in range(count):
            q += 4
            m = int.from_bytes(d[q - 4:q], "little")
            k, _, v = d[q:q + m].decode("utf-8", "replace").partition("=")
            out.append((k, v))
            q += m
        return out

    if path.suffix == ".flac":
        pos = 4
        while pos + 4 <= len(d):
            size = int.from_bytes(d[pos + 1:pos + 4], "big")
            if d[pos] & 0x7F == 4:
                return vorbis_at(pos + 4)
            if d[pos] & 0x80:
                return None
            pos += 4 + size
        return None
    if path.suffix in (".opus", ".ogg"):
        for magic in (b"OpusTags", b"\x03vorbis"):
            i = d.find(magic)
            if i >= 0:
                return vorbis_at(i + len(magic))
        return None
    if path.suffix in (".wv", ".tta"):
        i = d.rfind(b"APETAGEX")
        if i < 0:
            return None
        _, size, count, _ = struct.unpack("<IIII", d[i + 8:i + 24])
        q, out = i - (size - 32), []
        for _ in range(count):
            vlen, _ = struct.unpack("<II", d[q:q + 8])
            e = d.index(b"\0", q + 8)
            out.append((d[q + 8:e].decode("utf-8", "replace"),
                        d[e + 1:e + 1 + vlen].decode("utf-8", "replace")))
            q = e + 1 + vlen
        return out
    if path.suffix == ".mp3":
        if d[:3] != b"ID3":
            return None
        size = 0
        for x in d[6:10]:
            size = size << 7 | x
        pos, end, out = 10, 10 + size, []
        while pos + 10 <= end and d[pos:pos + 4].strip(b"\0"):
            fs = int.from_bytes(d[pos + 4:pos + 8], "big")
            if d[3] == 4:
                fs = 0
                for x in d[pos + 4:pos + 8]:
                    fs = fs << 7 | x
            body = d[pos + 10:pos + 10 + fs]
            if d[pos:pos + 4] == b"TXXX":
                enc = body[0]
                sep = b"\0\0" if enc in (1, 2) else b"\0"
                desc = body[1:].split(sep)[0]
                out.append(("TXXX:" + desc.decode(
                    "utf-16" if enc in (1, 2) else "utf-8", "replace"), ""))
            pos += 10 + fs
        return out
    return None


def sc_overwrite_existing_accepted():
    """--overwrite-existing IS ACCEPTED, LONG-ONLY, AND OVERWRITES.

    UX F24's first step, our round 42 lap 1 S21, which Platterpus's lap 2 S12
    accepted, made the flag a no-op a caller could send before a later build
    refused to overwrite without it; `.37` is that build (our round 44 lap 3
    S33, sc_overwrite_refused). Its `--help` text is S33's, word for word. A
    second rip into the first's folder, with the flag, leaves the same files
    with the same audio and sheet, and its own log, which names the flag
    where the first's does not.
    """
    text = "Overwrite files this rip would write that already exist"
    _, helptext = crip("--help")
    row = help_words(helptext).get("--overwrite-existing")
    if row != (None, text):
        fail(f"overwrite_existing_accepted: --help's row is {row}, want one, "
             f"long-only, reading {text!r}")
    out = WORK / "out_overwrite"
    shutil.rmtree(out, ignore_errors=True)
    args = ["-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-l", "1",
            "-o", "wav", "-D", out, "-F", "{track}", "-L", "log", "-M", "sheet"]
    ec1, _ = crip(*args)
    first = {p.name: p.read_bytes() for p in out.iterdir()} if out.is_dir() else {}
    ec2, _ = crip(*args, "--overwrite-existing")
    second = {p.name: p.read_bytes() for p in out.iterdir()} if out.is_dir() else {}
    if ec1 != 0 or ec2 != 0 or sorted(first) != ["1.wav", "log.log", "sheet.cue"] \
       or sorted(second) != sorted(first):
        fail(f"overwrite_existing_accepted: exits {ec1} and {ec2}, files "
             f"{sorted(first)} then {sorted(second)}; want 0, 0 and the same three")
        return
    for name in ("1.wav", "sheet.cue"):
        if first[name] != second[name]:
            fail(f"overwrite_existing_accepted: {name} differs with the flag")
    named = [b"--overwrite-existing" in first["log.log"],
             b"--overwrite-existing" in second["log.log"]]
    if named != [False, True]:
        fail(f"overwrite_existing_accepted: the flag is named in the first and "
             f"second logs {named}; want only the second, the log it rewrote")


def sc_overwrite_refused():
    """A RIP REFUSES TO OVERWRITE A FILE IT WOULD WRITE, UNLESS TOLD TO.

    F24's second step, our round 44 lap 3 S33, which Platterpus's lap 4 S8
    accepted as given. Before anything is read, each file the run would write
    is looked for, and the first found is named at column 0, at exit 64, with
    nothing in the folder changed: the earlier rip's log above all, since
    opening the log would truncate it. Only files this run writes count: -J
    writes no log and no track, and -l names the tracks. A directory at a
    file's path is not a file to overwrite; sc_early_log's probe meets one.
    """
    def run(out, *extra):
        return crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                    "-P", "0", "-o", "wav", "-D", out, "-F", "{track}",
                    "-L", "log", "-M", "sheet", *extra)

    def refusal(path, read="nothing was read"):
        return (f"{path} already exists and this rip would overwrite it; "
                f"{read}. Pass --overwrite-existing to replace it, or "
                "choose another folder with -D.")

    def files(out):
        return {p.name: p.read_bytes() for p in out.iterdir()}

    out = WORK / "out_refuse"
    shutil.rmtree(out, ignore_errors=True)
    ec, _ = run(out, "-l", "1")
    before = files(out)
    if ec != 0 or sorted(before) != ["1.wav", "log.log", "sheet.cue"]:
        fail(f"overwrite_refused: the first rip exited {ec} with {sorted(before)}")
        return
    ec, text = run(out, "-l", "1")
    lines = text.splitlines()
    if ec != 64:
        fail(f"overwrite_refused: a second rip into the folder exited {ec}, want 64")
    # the log is looked for first, and it is the file a refusal must not cost
    if refusal(out / "log.log") not in lines:
        fail(f"overwrite_refused: no line {refusal(out / 'log.log')!r}")
    if files(out) != before:
        fail("overwrite_refused: the refused rip changed the folder: "
             f"{sorted(files(out))}")
    if any("Track 1" in ln for ln in lines):
        fail("overwrite_refused: the refused rip read a track")

    # only the files this run writes: a track -l leaves out is not one
    other = WORK / "out_refuse_l"
    shutil.rmtree(other, ignore_errors=True)
    other.mkdir()
    (other / "2.wav").write_bytes(b"not this rip's")
    ec, _ = run(other, "-l", "1")
    if ec != 0 or (other / "2.wav").read_bytes() != b"not this rip's":
        fail(f"overwrite_refused: a track -l leaves out was refused or "
             f"touched (exit {ec})")
    # A track's name is known once every tag is set, after the log opens: the
    # second stage, before any track is read, whose line says so and is in
    # the refused run's own log.
    (other / "log.log").unlink()
    (other / "sheet.cue").unlink()
    ec, text = run(other, "-l", "1")
    line = refusal(other / "1.wav", "no track was read")
    if ec != 64 or line not in text.splitlines():
        fail(f"overwrite_refused: an existing 1.wav under -l 1 was not refused "
             f"by name (exit {ec})")
    elif line not in (other / "log.log").read_text(encoding="utf-8").splitlines():
        fail("overwrite_refused: the second stage's refusal is not in the "
             "refused run's log")
    if any(ln.startswith("Track 1 ") or ln == "Track 1:" for ln in text.splitlines()) \
       or (other / "1.wav").read_bytes() != before["1.wav"]:
        fail("overwrite_refused: the second stage read or rewrote track 1")

    # -J writes the sheet alone: a log is not looked for, the sheet is
    cue = WORK / "out_refuse_j"
    shutil.rmtree(cue, ignore_errors=True)
    cue.mkdir()
    (cue / "log.log").write_bytes(b"an earlier log")
    ec, _ = run(cue, "-J")
    if ec != 0 or not (cue / "sheet.cue").exists():
        fail(f"overwrite_refused: -J was refused over a log it does not write "
             f"(exit {ec})")
    ec, text = run(cue, "-J")
    if ec != 64 or refusal(cue / "sheet.cue") not in text.splitlines():
        fail(f"overwrite_refused: -J's second sheet was not refused by name "
             f"(exit {ec})")
    if (cue / "log.log").read_bytes() != b"an earlier log":
        fail("overwrite_refused: -J touched a log it does not write")

    # A name that takes what the track's own read returns, the disc's ISRC,
    # is known only at the track's open: the third stage. The imagecap shim
    # lets libcdio return a cue's ISRC line as the disc's (sc_disc_isrc_line).
    shim = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if os.environ.get("CYANRIP_PRELOAD_SHIMS") != "0" and not (shim and Path(shim).exists()):
        fail(f"overwrite_refused: the imagecap shim was not built or not passed "
             f"({shim!r})")
    elif os.environ.get("CYANRIP_PRELOAD_SHIMS") != "0":
        d = WORK / "refuse_isrc"
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir()
        (d / "isrc.cue").write_text(
            'FILE "isrc.bin" BINARY\n  TRACK 01 AUDIO\n    ISRC USRC17607839\n'
            '    INDEX 01 00:00:00\n  TRACK 02 AUDIO\n    INDEX 01 00:03:00\n',
            encoding="utf-8")
        (d / "isrc.bin").write_bytes((FIX / "cdda.bin").read_bytes())
        isrc_out = d / "out"
        isrc_out.mkdir()
        (isrc_out / "USRC17607839.wav").write_bytes(b"an earlier file")
        env = dict(os.environ, LD_PRELOAD=shim,
                   CRIP_IMAGE_CAP_OUT=str(d / "cap.added"),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, text = crip("-d", "isrc.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                        "-o", "wav", "-D", isrc_out, "-F", "{isrc}", "-L", "log",
                        "-M", "sheet", "-l", "1", env=env, cwd=d)
        line = refusal(isrc_out / "USRC17607839.wav", "the rip stops at this track")
        if not (d / "cap.added").exists():
            fail("overwrite_refused: the imagecap shim never reported the ISRC "
                 "capability, so the third stage was not reached")
        elif ec != 64 or line not in text.splitlines():
            fail(f"overwrite_refused: a file named by the disc's ISRC was not "
                 f"refused at its open at 64 (exit {ec})")
        # a refusal, as S33's: no encoder failure said or counted
        if "Error initializing encoder" in text or \
           "Ripping errors: 0" not in text.splitlines():
            fail("overwrite_refused: the third stage's refusal reads as an "
                 "encoder failure or counts a ripping error")
        if (isrc_out / "USRC17607839.wav").read_bytes() != b"an earlier file":
            fail("overwrite_refused: the third stage overwrote the file it named")
    else:
        print("UNPROBED: overwrite_refused's third stage, which needs an "
              "LD_PRELOAD shim this platform's loader does not honour")

    # and the flag lets it through
    ec, _ = run(out, "-l", "1", "--overwrite-existing")
    if ec != 0 or b"--overwrite-existing" not in (out / "log.log").read_bytes():
        fail(f"overwrite_refused: with --overwrite-existing the rip exited {ec} "
             "or wrote no new log")


def sc_cue_rem_keys():
    """A METADATA KEY'S OTHER BYTES ARE WRITTEN AS `_` IN THE CUE'S REM KEY.

    US-49, from the outside audit; our round 43 lap 1 S61. The key reached the
    sheet raw, uppercased: `-a 'we"ird<newline>key=v1'` wrote `REM WE"IRD`
    and then a line `KEY "v1"`. Each byte that is not a letter, a digit or `_`
    is now `_`, the set Platterpus's REM reader takes
    (platterpus@728d4f9e:src/platterpus/cue_validate.py:254-256), whose key
    pattern is applied here to every REM line. A rip given no -a is the
    record of the keys cyanrip sets itself: each of its REM lines must be in
    this sheet unchanged.
    """
    def sheet(name, *extra):
        out = WORK / f"out_{name}"
        shutil.rmtree(out, ignore_errors=True)
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                     "-l", "1", "-o", "wav", "-D", out, "-F", "{track}", "-L", "log",
                     "-M", "sheet", *extra)
        path = out / "sheet.cue"
        if ec != 0 or not path.exists():
            fail(f"cue_rem_keys: {name}: exit {ec}, sheet {'written' if path.exists() else 'missing'}")
            return []
        return path.read_bytes().decode("utf-8", errors="replace").splitlines()

    plain = sheet("cue_keys_plain")
    keyed = sheet("cue_keys", "-a", 'we"ird\nkey=v1:clé=v2:my key=v3')
    if not plain or not keyed:
        return
    for want in ('REM WE_IRD_KEY "v1"', 'REM CL__ "v2"', 'REM MY_KEY "v3"'):
        if want not in keyed:
            fail(f"cue_rem_keys: no line {want!r} in the sheet: {keyed}")
    if 'KEY "v1"' in keyed:
        fail("cue_rem_keys: a key's newline still starts a line of its own")
    rems = [ln for ln in keyed if ln.startswith("REM ")]
    bad = [ln for ln in rems if not re.match(r'^REM [A-Za-z0-9_]{1,64} "[^"]*"$', ln)]
    if len(rems) < 3 or bad:
        fail(f"cue_rem_keys: {len(rems)} REM line(s), of which these have a key "
             f"Platterpus's reader does not take: {bad}")
    ours = [ln for ln in plain if ln.startswith("REM ")]
    if len(ours) < 2 or any(ln not in keyed for ln in ours):
        fail(f"cue_rem_keys: cyanrip's own REM lines {ours} are not all in the "
             f"sheet unchanged: {rems}")


def sc_cue_names_its_files():
    """EVERY FILE LINE NAMES A FILE THAT EXISTS, WHATEVER THE TITLE HOLDS.

    A CUE sheet has no way to write a `"` or a line break inside a quoted
    name. Under -T os_simple and os_unicode a title's own went into the file's
    name, which Linux allows, and so into the sheet: David Bowie's "Heroes"
    gave `FILE "1 - "Heroes".flac" WAVE`, whose name ends before it began, and
    a title with a line break put a line of its own choosing in the sheet.
    Found by our owner's session that keeps the skills, 2026-12-28. Both are
    now substituted in every mode, as the default always has.

    The sheet is held to the files on the disk: as many TRACK lines as tracks
    were ripped, and each name between the quotes a file beside the sheet.
    """
    titles = ('"Heroes"', 'two\n  TRACK 09 AUDIO\r\nREM "x"')
    for mode in ("simple", "os_simple", "unicode", "os_unicode"):
        for where, scheme in (("name", "{track} - {title}"), ("folder", "{title}/{track}")):
            out = WORK / f"out_cue_names_{mode}_{where}"
            ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                         "-o", "flac,mp3", "-D", out / "{format}", "-F", scheme, "-L", "log",
                         "-M", "sheet", "-T", mode,
                         *(a for i, t in enumerate(titles) for a in ("-t", f"{i + 1}=title={t}")))
            sheets = sorted(out.rglob("*.cue"))
            if ec or len(sheets) != 2:
                fail(f"cue_names_its_files: {mode}, {where}: exit {ec}, sheets {sheets}")
                continue
            for sheet in sheets:
                lines = sheet.read_bytes().decode("utf-8").split("\n")
                named = [re.fullmatch(r'FILE "([^"\r]+)" (?:WAVE|MP3)', ln)
                         for ln in lines if ln.startswith("FILE")]
                if (len(named) != 2 or not all(named)
                        or sum(ln.lstrip().startswith("TRACK") for ln in lines) != 2):
                    fail(f"cue_names_its_files: {mode}, {where}: {sheet.name} is not two files "
                         f"of a track each: {lines}")
                elif not all((sheet.parent / m[1]).is_file() for m in named):
                    fail(f"cue_names_its_files: {mode}, {where}: {sheet.name} names "
                         f"{[m[1] for m in named]}, and the files are "
                         f"{sorted(str(p.relative_to(out)) for p in out.rglob('*.*'))}")
    # What -D names itself is the folder the rip goes to, in the modes that keep
    # what the system can: it was made beside the one that was there, `12' singles`,
    # from the day titles lost their quotes until `.43`'s fourth reader saw it.
    # -F's own words are in the sheet, and lose theirs.
    for mode in ("os_simple", "os_unicode") if os.name == "posix" else ():
        out = WORK / f"out_cue_folder_{mode}" / '12" singles'
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-o", "flac",
                     "-D", out, "-F", 'The 12" {track}', "-L", "log", "-M", "sheet", "-T", mode)
        beside = sorted(p.name for p in out.parent.iterdir())
        names = re.findall(r'(?m)^FILE "(.*)" WAVE$', (out / "sheet.cue").read_text(encoding="utf-8")
                           if (out / "sheet.cue").exists() else "")
        if ec or beside != ['12" singles'] or len(names) != 2 or '"' in "".join(names) or \
                not all((out / n).is_file() for n in names):
            fail(f"cue_names_its_files: {mode}, a quote in -D: exit {ec}, folders {beside}, "
                 f"the sheet names {names}")


def sc_tag_keys_in_capitals():
    """Every tag key we write is in capitals, and DISCTOTAL and TOTALDISCS are
    written as a pair. Platterpus's operator's ruling, their round 28 lap 6
    S32, asked of us as a round-29 close condition in S33 with "the exact key
    set and how the log describes it", and "check that your naming templates
    still match after it".

    Asserted against the files, read byte by byte with case untouched, not
    against the log: the log prints the same dictionary the muxer is handed, so
    a log-only check would prove one dictionary agrees with itself. The log is
    checked too, because S33 asks what it says.

    Two keys are not ours and stay as libavformat spells them, and each is
    named rather than tolerated in general: `encoder`, which it adds when it
    writes any of these headers, and `creation_time`, which the APEv2 writer
    standardises and so replaces ours. MP4 and WAV write only their own fixed
    atom and chunk IDs, so there is no key there to be in capitals, and they
    are not ripped here. In a build with libchromaprint the MP3 also has the
    fingerprint, under the one description Picard reads it from
    (cyanrip_encode.c), which is not in capitals and not ours to change."""
    lavf = {".flac": {"encoder"}, ".opus": {"encoder"}, ".ogg": {"encoder"},
            ".wv": {"encoder", "creation_time"},
            ".tta": {"encoder", "creation_time"},
            ".mp3": {"TXXX:Acoustid Fingerprint"}}
    album = "album=Probe Album:album_artist=Probe AA:artist=Probe Artist:date=2001"
    out = WORK / "out_tagkeys"
    # The default track scheme and a log scheme that both read `totaldiscs`,
    # so a template that stopped matching shows up as a wrong file name.
    ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-o", "flac,opus,vorbis,mp3,wavpack,tta",
                   "-c", "1/2", "-a", album, "-t", "1=title=One", "-l", "1",
                   "-D", f"{out}/{{format}}",
                   "-F", "{if #totaldiscs# > #1#|disc|.}{track} - {title}",
                   "-L", "{album}{if #totaldiscs# > #1# CD|disc|}")
    (WORK / "tagkeys.log").write_text(log, encoding="utf-8")
    if ec != 0:
        fail(f"tag_keys: cyanrip exited {ec}")
        return
    files = sorted(p for p in out.rglob("*") if p.suffix in lavf)
    names = sorted(p.name for p in files)
    want = sorted(f"1.1 - One{s}" for s in lavf)
    if names != want:
        fail(f"tag_keys: the naming templates gave {names}, wanted {want}. "
             f"They look `totaldiscs`, `disc` and `title` up in a dictionary "
             f"whose keys did not change case; a file name that moved means "
             f"a lookup stopped matching")
    logs = sorted(p.name for p in out.rglob("*.log"))
    if not logs or set(logs) != {"Probe Album CD1.log"}:
        fail(f"tag_keys: the log scheme gave {logs}, wanted `Probe Album "
             f"CD1.log` in every folder")
    for p in files:
        tags = raw_tags(p)
        if not tags or len(tags) < 10:
            fail(f"tag_keys: {p.name} in {p.parent.name}: read {tags!r}, so "
                 f"nothing was checked")
            continue
        keys = [k for k, _ in tags]
        lower = {k for k in keys if k != k.upper()}
        if lower - lavf[p.suffix]:
            fail(f"tag_keys: {p.parent.name}/{p.name} carries keys not in "
                 f"capitals: {sorted(lower - lavf[p.suffix])}")
        if sum(k == k.upper() for k in keys) < 10:
            fail(f"tag_keys: {p.parent.name}/{p.name}: fewer than ten keys in "
                 f"capitals, {keys}")
        pre = "TXXX:" if p.suffix == ".mp3" else ""
        for k in ("DISCTOTAL", "TOTALDISCS"):
            if pre + k not in keys:
                fail(f"tag_keys: {p.parent.name}/{p.name} has no {pre}{k}")
        if not pre:
            vals = {k: v for k, v in tags}
            if vals.get("DISCTOTAL") != "2" or vals.get("TOTALDISCS") != "2":
                fail(f"tag_keys: {p.parent.name}/{p.name}: DISCTOTAL "
                     f"{vals.get('DISCTOTAL')!r} and TOTALDISCS "
                     f"{vals.get('TOTALDISCS')!r}, wanted '2' and '2'")
    block = re.search(r"^  Metadata:\n((?:    \S.*\n)+)", log, re.M)
    lkeys = re.findall(r"^    (\S+?):", block.group(1), re.M) if block else []
    if len(lkeys) < 10 or any(k != k.upper() for k in lkeys) \
            or "DISCTOTAL" not in lkeys or "TOTALDISCS" not in lkeys:
        fail(f"tag_keys: the log's Metadata block lists {lkeys}; wanted every "
             f"key in capitals, DISCTOTAL and TOTALDISCS among them")

    # The pair works from either side: a caller who passes only disctotal
    # gets TOTALDISCS beside it, and -c 1/1 writes both as 1, with the log
    # scheme's `totaldiscs > 1` guard still false.
    for tag, extra, want_v, want_log in (
            ("only_disctotal", ("-a", album + ":disctotal=3"), "3",
             "Probe Album.log"),
            ("one_disc", ("-a", album, "-c", "1/1"), "1", "Probe Album.log")):
        o = WORK / f"out_tagkeys_{tag}"
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-o", "flac", "-l", "1", "-D", o, "-F", "{track}",
                     "-L", "{album}{if #totaldiscs# > #1# CD|disc|}", *extra)
        vals = dict(raw_tags(o / "1.flac") or []) if ec == 0 else {}
        if vals.get("DISCTOTAL") != want_v or vals.get("TOTALDISCS") != want_v:
            fail(f"tag_keys: {tag}: exit {ec}, DISCTOTAL "
                 f"{vals.get('DISCTOTAL')!r} and TOTALDISCS "
                 f"{vals.get('TOTALDISCS')!r}, wanted {want_v!r} for both")
        if ec == 0 and not (o / want_log).exists():
            fail(f"tag_keys: {tag}: no {want_log}, found "
                 f"{sorted(p.name for p in o.glob('*.log'))}")

def sc_audio_checksums():
    """The audio on disk must match the checksums the log claims for it.

    THE SUITE NEVER RAN THIS. `tools/audio-checksums.py` reimplements
    `src/checksums.h` in Python precisely so a rip can be checked by something
    that is not the C that produced it -- and only its `self-test` was wired,
    which proves the reimplementation has not drifted from ITSELF. Nothing
    compared it against a rip. The 2026-09-05 audit filed that as lead (b).

    The reason it was never wired is real: `check` decoded through ffmpeg,
    which is not installed here, and it died with a traceback rather than
    saying so. Both are fixed -- a `.pcm` file IS interleaved s16le stereo, so
    it is read rather than decoded, and an absent ffmpeg now takes the tool's
    own diagnosable path.

    This is the "assert against an independent artifact" rule at full strength:
    two implementations of the same arithmetic, in different languages, over
    the same bytes, neither able to agree with the other by construction.
    """
    rip("acsum", "pregap.cue", "-o", "pcm")
    log = WORK / "out_acsum" / "log.log"
    tool = ROOT / "tools" / "audio-checksums.py"

    checked = 0
    for tr in (1, 2, 3):
        pcm = WORK / "out_acsum" / f"{tr}.pcm"
        if not pcm.exists():
            fail(f"audio_checksums: no {tr}.pcm -- the rip did not produce it")
            continue
        r = subprocess.run([sys.executable, str(tool), "check", "--log", str(log),
                            "--track", str(tr), str(pcm)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=120)
        out = r.stdout.decode("utf-8", "replace")
        if r.returncode != 0:
            fail(f"audio_checksums: track {tr} did not verify:\n{out.strip()}")
        checked += out.count("match")

    # A FLOOR, so a run that compared nothing cannot pass. Three tracks times
    # four checksums -- EAC CRC32, Accurip v1, v2 and 450 -- is twelve.
    if checked < 12:
        fail(f"audio_checksums: only {checked} checksum comparisons were made "
             "across three tracks; expected 12. The scan is broken, not the "
             "audio")

    # AND IT MUST BE ABLE TO FAIL. Flip one sample in a copy and the tool has
    # to reject it; a checker that accepts altered audio is checking nothing.
    import shutil as _sh
    bad = WORK / "corrupt.pcm"
    _sh.copy(WORK / "out_acsum" / "1.pcm", bad)
    data = bytearray(bad.read_bytes())
    data[100] ^= 0xFF
    bad.write_bytes(bytes(data))
    r = subprocess.run([sys.executable, str(tool), "check", "--log", str(log),
                        "--track", "1", str(bad)],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    if r.returncode == 0:
        fail("audio_checksums: one flipped byte was accepted, so the check "
             "does not discriminate")


def sc_art():
    # Album cover art: written out per format and embedded in every track
    rip("art", "basic.cue", "-C", f"Front={FIX / 'art.png'}")
    expect("art", "1.flac:4", "2.flac:4", "Front.png", "log.log", "sheet.cue")
    if FFPROBE:
        for f in (1, 2):
            pics = probe(WORK / "out_art" / f"{f}.flac", "-select_streams",
                         "v", "-show_entries", "stream=codec_name")
            if len(pics.splitlines()) != 1:
                fail(f"art: {f}.flac embedded pictures: {pics!r}, wanted 1")

            # Typed as a front cover, or file managers won't thumbnail it
            ptype = probe(WORK / "out_art" / f"{f}.flac", "-select_streams",
                          "v", "-show_entries", "stream_tags=comment")
            if ptype != "Cover (front)":
                fail(f"art: {f}.flac picture type {ptype!r}")


def rip_with_url_cover(name):
    """Rip basic.cue with -C naming its front cover by an http:// URL on a
    loopback server of this file's own, which answers every GET with
    tests/fixtures/art.png as image/png and keeps each request's User-Agent
    headers. Returns (exit, output, the headers per request, out folder).
    No proxy is used for the loopback, whatever the environment sets."""
    import http.server
    import threading
    art = (FIX / "art.png").read_bytes()
    heard = []

    class Cover(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            heard.append(self.headers.get_all("User-Agent") or [])
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(art)))
            self.end_headers()
            self.wfile.write(art)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Cover)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out = WORK / f"out_{name}"
    shutil.rmtree(out, ignore_errors=True)
    try:
        ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                       "-C", f"Front=http://127.0.0.1:{server.server_address[1]}/front.png",
                       "-o", "flac", "-D", out, "-F", "{track}", "-L", "log",
                       env=dict(os.environ, no_proxy="*", NO_PROXY="*"))
    finally:
        server.shutdown()
        server.server_close()
    if ec != 0:
        # A sanitizer's report is in it, for the Sanitizer sweep to find
        print(log)
    return ec, log, heard, out


def sc_cover_url_fetched():
    """A COVER -C NAMES BY URL IS FETCHED, SAVED, AND ITS URL FREED.

    No scenario had fetched one: sc_art's cover is a file. fetch_image()
    put the URL libcurl ended at in the art's source_url over the one the
    art was fetched by, main()'s copy of -C's, without freeing it, so every
    such rip leaked that URL at exit: 33 bytes when measured, which LeakSanitizer
    reports and the Sanitizer sweep's build aborts on (exit -6). Upstream's
    coverart.c has the same line. Only a sanitizer build sees the leak; in
    any build the rip exits 0, asks once, and saves the server's bytes.
    """
    ec, log, heard, out = rip_with_url_cover("cover_url")
    saved = (out / "Front.png").read_bytes() if (out / "Front.png").exists() else None
    if len(heard) != 1:
        fail(f"cover_url_fetched: the server was asked {len(heard)} times, want 1")
    if ec != 0 or saved != (FIX / "art.png").read_bytes():
        fail(f"cover_url_fetched: exit {ec}; Front.png "
             f"{'missing' if saved is None else f'is {len(saved)} bytes'}, "
             f"want the served {len((FIX / 'art.png').read_bytes())} at exit 0")
    else:
        note("cover_url_fetched: one fetch, the served bytes saved, exit 0")


def art_hashes(path):
    """A cover's packet hash, extradata size and extradata hash, in that
    order: what a copy of it must keep."""
    return probe(path, "-select_streams", "v", "-show_data_hash", "md5",
                 "-show_entries",
                 "packet=data_hash:stream=extradata_size,extradata_hash"
                 ).splitlines()


def sc_art_extradata():
    # Review C 1.1. A cover whose codec parameters carry extradata: the art,
    # the file it is saved to and each track's muxer must each own a copy.
    # Measured 2026-10-27 by reverting each copy alone: the tracks' fails
    # this in a plain build, the other two only in the sanitizer rows.
    # Since `.29` no output that embeds covers holds an AV1 picture, so a
    # FLAC rip refuses it (sc_cover_art_formats) and this rips to PCM: the
    # art's copy and the saved file's are still exercised, and no muxer is
    # given an AV1 cover to copy.
    src = FIX / "art.avif"
    rip("artx", "basic.cue", "-o", "pcm", "-C", f"Front={src}")
    expect("artx", "1.pcm", "2.pcm", "Front.avif", "log.log", "sheet.cue")
    if not FFPROBE:
        return

    want = art_hashes(src)
    if len(want) != 3 or want[1] in ("", "0"):
        fail(f"artx: the fixture has no extradata to keep: {want!r}")
    have = art_hashes(WORK / "out_artx" / "Front.avif")
    if have != want:
        fail(f"artx: saved cover {have!r} != source {want!r}")


def sc_cover_art_formats():
    """A COVER IS EMBEDDED ONLY WHERE THE OUTPUT HOLDS IT, AND THE LOG SAYS SO.

    The review of 2026-11-03, B6: an AV1 cover was logged as embedded in a
    FLAC whose muxer had dropped it. Our round 38 lap 1 S9, which
    Platterpus's lap 2 S6 accepted, with our lap 3 S14 and S15: a user's own
    cover an embedding output cannot hold is refused with exit 64.

    THE TABLE IS HELD AGAINST FFMPEG, not against itself. For each picture
    format and each output that embeds, cyanrip either embeds it, and
    ffprobe finds the picture in the track's file, or refuses it, and the
    ffmpeg command line muxing the same picture into the same container
    keeps none. So a newer FFmpeg that keeps more fails here, rather than
    being refused by a table that no longer describes it.
    """
    if not FFPROBE or not FFMPEG:
        skip("cover_art_formats: needs ffmpeg and ffprobe to measure what "
             "each muxer keeps")
    # The refusal, by name and at column 0, before any track is written
    for cover, line in ((f"Front={FIX / 'art.avif'}",
                         'Cover art "Front": the flac output cannot hold an AV1 picture!'),
                        (f"1={FIX / 'art.avif'}",
                         "Cover art of track 1: the flac output cannot hold an AV1 picture!")):
        out = WORK / "out_cover_refused"
        shutil.rmtree(out, ignore_errors=True)
        ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                       "-l", "1", "-D", out, "-F", "{track}", "-L", "log", "-C", cover)
        tracks = [p.name for p in out.glob("*.flac")] if out.is_dir() else []
        if ec != 64 or line not in log.splitlines() or tracks:
            fail(f"cover_art_formats: -C {cover}: exit {ec}, tracks {tracks}, "
                 f"want 64 and the line {line!r} before any track")

    pics = WORK / "cover_pics"
    pics.mkdir(exist_ok=True)
    shutil.copy(FIX / "art.png", pics / "p.png")
    shutil.copy(FIX / "art.avif", pics / "p.avif")
    # jxl where this ffmpeg encodes it: FFmpeg 9.0's FLAC and MP3 muxers keep
    # JPEG XL and earlier ones do not, and crip_fmt_holds_picture() asks the
    # loaded libavformat which it is.
    for ext in ("jpg", "gif", "bmp", "tiff", "webp", "jxl"):
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(pics / "p.png"),
                        "-frames:v", "1", str(pics / f"p.{ext}")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    # Every picture loaded is saved beside the tracks, embedded or not, as a
    # file that reads back as the same codec. A JPEG XL cover was named
    # Front.jpegxl, which no muxer takes, and failed the rip with exit 1.
    for pic in sorted(pics.glob("p.*")):
        want = probe(pic, "-select_streams", "v", "-show_entries", "stream=codec_name")
        out = WORK / f"out_cover_saved_{pic.suffix[1:]}"
        shutil.rmtree(out, ignore_errors=True)
        ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                       "-l", "1", "-o", "wav", "-D", out, "-F", "{track}", "-L", "log",
                       "-C", f"Front={pic}")
        saved = sorted(out.glob("Front.*")) if out.is_dir() else []
        got = probe(saved[0], "-select_streams", "v", "-show_entries",
                    "stream=codec_name") if len(saved) == 1 else ""
        if ec != 0 or not want or got != want:
            fail(f"cover_art_formats: {pic.name} with -o wav: exit {ec}, saved "
                 f"{[s.name for s in saved]} reading {got!r}; want exit 0 and one "
                 f"Front file reading {want!r}")

    wav = pics / "a.wav"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=1",
                    "-ac", "2", str(wav)], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=60)
    containers = {"flac": ("flac", ["-c:a", "flac"]),
                  "mp3": ("mp3", ["-c:a", "libmp3lame"]),
                  "aac_mp4": ("mp4", ["-c:a", "aac", "-f", "mp4"])}
    held = refused = 0
    for pic in sorted(pics.glob("p.*")):
        for fmt, (ext, acodec) in containers.items():
            out = WORK / f"out_cover_{fmt}_{pic.suffix[1:]}"
            shutil.rmtree(out, ignore_errors=True)
            ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                           "-P", "0", "-l", "1", "-o", fmt, "-D", out, "-F", "{track}",
                           "-L", "log", "-C", f"Front={pic}")
            track = out / f"1.{ext}"
            if ec == 0:
                held += 1
                got = probe(track, "-select_streams", "v", "-show_entries",
                            "stream=codec_name") if track.exists() else ""
                text = (out / "log.log").read_text(errors="replace", encoding="utf-8") \
                    if (out / "log.log").exists() else ""
                if len(got.splitlines()) != 1 or "  Embedded cover art: none" in text:
                    fail(f"cover_art_formats: {pic.name} in {fmt}: cyanrip took it, "
                         f"and the file holds {got!r} pictures")
            elif ec == 64:
                refused += 1
                probe_file = pics / f"ffmpeg_{fmt}.{ext}"
                probe_file.unlink(missing_ok=True)
                r = subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(wav),
                                    "-i", str(pic), "-map", "0", "-map", "1", *acodec,
                                    "-c:v", "copy", "-disposition:v", "attached_pic",
                                    str(probe_file)], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=60)
                kept = probe(probe_file, "-select_streams", "v", "-show_entries",
                             "stream=codec_name") if r.returncode == 0 and probe_file.exists() else ""
                if kept:
                    fail(f"cover_art_formats: cyanrip refuses {pic.name} for {fmt}, "
                         f"and ffmpeg's {ext} muxer keeps it as {kept!r}")
            else:
                fail(f"cover_art_formats: {pic.name} in {fmt}: cyanrip exited {ec}")
    if not held or not refused:
        fail(f"cover_art_formats: {held} pair(s) held and {refused} refused; a "
             "table that never says one of the two is not being tested")


def sc_cover_files_saved():
    """A COVER IS SAVED AS A FILE A MUXER TAKES, OR REFUSED WHEN IT IS LOADED.

    A Targa, JPEG 2000, Sun Raster or JPEG-LS cover is saved, byte for byte.
    US-54, our round 43 lap 3 S4; upstream report 34. The fallback named
    each by its codec, `Front.targa`, `Front.jpeg2000`, `Front.sunrast` and
    `Front.jpegls`, which FFmpeg 6.1.1's image muxer does not take, so the
    rip ended `Unable to init lavf context: Invalid argument!`, exit 1,
    before its first track. Each is named by an extension the muxer lists,
    `tga`, `j2k`, `ras` and `jls`, and the saved file is held against the
    picture it was loaded from, byte for byte. The picture's own codec is
    ffprobe's, so a cover this ffmpeg made as something else says so.
    """
    if not FFPROBE or not FFMPEG:
        skip("cover_files_saved: needs ffmpeg to make the pictures and ffprobe "
             "to read their codecs")
    pics = WORK / "cover_files"
    pics.mkdir(exist_ok=True)
    made = 0
    for ext, codec in (("tga", "targa"), ("j2k", "jpeg2000"), ("ras", "sunrast"),
                       ("jls", "jpegls")):
        pic = pics / f"p.{ext}"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(FIX / "art.png"),
                        "-frames:v", "1", str(pic)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        got = probe(pic, "-select_streams", "v", "-show_entries",
                    "stream=codec_name") if pic.exists() else ""
        if got != codec:
            unprobed(f"cover_files_saved: this ffmpeg made {got!r} for "
                     f"p.{ext}, not {codec!r}")
            continue
        made += 1
        out = WORK / f"out_cover_file_{ext}"
        shutil.rmtree(out, ignore_errors=True)
        ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                       "-l", "1", "-o", "wav", "-D", out, "-F", "{track}", "-L", "log",
                       "-C", f"Front={pic}")
        saved = sorted(p.name for p in out.glob("Front.*")) if out.is_dir() else []
        if ec != 0 or saved != [f"Front.{ext}"] or not (out / "1.wav").exists():
            fail(f"cover_files_saved: a {codec} cover: exit {ec}, saved {saved}; "
                 f"want exit 0, Front.{ext} and the track")
            continue
        if (out / f"Front.{ext}").read_bytes() != pic.read_bytes():
            fail(f"cover_files_saved: Front.{ext} is not the {codec} picture it "
                 f"was loaded from, byte for byte")
        if f"    {out}/Front.{ext}" not in log.splitlines():
            fail(f"cover_files_saved: the destination list does not name "
                 f"{out}/Front.{ext}")
    if not made:
        fail("cover_files_saved: this ffmpeg made none of the four pictures, so "
             "nothing was saved")

    # A cover no muxer can save is refused when it is loaded, before any read,
    # on the path a cover that cannot be read takes: a missing one's exit and
    # footer, no folder, and the codec named as ffprobe names it, in capitals
    # (US-29, our round 43 lap 1 S61; US-54, our lap 3 S4). An HEVC cover,
    # which `.35` named Front.heif, is made with libx265 where this ffmpeg has
    # it; an XPM cover, which falls to its codec's name, by hand, since ffmpeg
    # reads XPM and writes none. Whether a muxer takes the name is ffmpeg's own
    # answer for a copy to it: where it takes one, the cover must be saved.
    def refusal_run(name, pic):
        out = WORK / f"out_cover_refused_{name}"
        shutil.rmtree(out, ignore_errors=True)
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                        "-l", "1", "-o", "wav", "-D", out, "-F", "{track}", "-L", "log",
                        "-C", f"Front={pic}")
        return out, ec, text.splitlines()

    _, lost_ec, lost = refusal_run("missing", pics / "nosuch.png")
    footer = [ln for ln in lost if ln.startswith(("Ripping errors:", "Rip completed:"))]
    if lost_ec == 0 or len(footer) != 2:
        fail(f"cover_files_saved: a missing cover exited {lost_ec} with footer "
             f"{footer}; the refusal is held against that path")
        return
    xpm = pics / "p.xpm"
    xpm.write_text('/* XPM */\nstatic char *p[] = {\n"2 2 2 1",\n"a c #FF0000",\n'
                   '"b c #0000FF",\n"ab",\n"ba"\n};\n', encoding="ascii")
    hevc = pics / "p.hevc"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(FIX / "art.png"),
                    "-vf", "scale=64:64", "-frames:v", "1", "-c:v", "libx265",
                    "-x265-params", "log-level=error", str(hevc)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    for pic, ext, codec in ((hevc, "heif", "hevc"), (xpm, "xpm", "xpm")):
        got = probe(pic, "-select_streams", "v", "-show_entries",
                    "stream=codec_name") if pic.exists() and pic.stat().st_size else ""
        if got != codec:
            unprobed(f"cover_files_saved: no {codec} cover was made "
                     f"(ffprobe reads {got!r}); libx265 may be missing")
            continue
        r = subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(pic), "-c", "copy",
                            "-frames:v", "1", str(pics / f"Front.{ext}")],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)
        # ffmpeg's words, not ours: single quotes keep them out of
        # tools/message-witness.py's scan for our messages, which reads
        # double-quoted literals
        unsavable = 'Unable to choose an output format' in r.stderr.decode(errors="replace")
        out, ec, lines = refusal_run(ext, pic)
        line = f"Unsupported cover image: {codec.upper()}, which this build cannot save as a file!"
        if not unsavable:
            saved = sorted(p.name for p in out.glob("Front.*")) if out.is_dir() else []
            if ec != 0 or saved != [f"Front.{ext}"] or line in lines:
                fail(f"cover_files_saved: this ffmpeg muxes Front.{ext}, and a "
                     f"{codec} cover exited {ec} saving {saved}")
            continue
        read = [ln for ln in lines if "Ripping and encoding" in ln
                or ln == "Cover art destination(s):"]
        if ec != lost_ec or line not in lines or out.exists() or read or \
           [ln for ln in lines if ln.startswith(("Ripping errors:", "Rip completed:"))] != footer:
            fail(f"cover_files_saved: a {codec} cover, which ffmpeg cannot mux as "
                 f"Front.{ext}: exit {ec} (a missing cover's is {lost_ec}), "
                 f"{'the' if line in lines else 'no'} line {line!r}, folder "
                 f"{'made' if out.exists() else 'not made'}, {len(read)} line(s) "
                 f"of reading or saving")


def sc_art_local_name():
    # Review C 2.3. A local file whose name begins with "http" is a file: a
    # URL is recognised by its whole scheme, "://" included
    shutil.copy(FIX / "art.png", WORK / "httpd.png")
    rip("arth", "basic.cue", "-C", "Front=httpd.png", cwd=WORK)
    expect("arth", "1.flac:4", "2.flac:4", "Front.png", "log.log",
           "sheet.cue")


def sc_lost_writes():
    # Review C 1.3. A write that fails to the log, the CUE sheet, the
    # diagnostics record or stdout is named, at column 0. The run exits 1, but
    # for the record: docs/seam-commands.md §7, a shared document, records a
    # record that is not written as exit 0 with a line saying why. /dev/full
    # fails every write with ENOSPC; the log and the sheet reach it through a
    # symlink at the path the run opens.
    full = Path("/dev/full")
    if not full.exists():
        skip("lost_writes: no /dev/full here, so no write can be made to fail")

    def run(name, *extra, link=None, stdout=subprocess.PIPE):
        out = WORK / f"out_{name}"
        out.mkdir()
        if link:
            (out / link).symlink_to(full)
        r = subprocess.run(
            [CRIP, "-d", str(WORK / "basic.cue"), "-N", "-A", "-U", "-s", "0",
             "-P", "0", "-o", "flac", "-D", str(out), "-F", "{track}",
             "-L", "log", "-M", "sheet", *extra,
             # the symlink is at the path on purpose, and from .37 a file
             # already there is refused without this (S33)
             "--overwrite-existing"],
            stdout=stdout, stderr=subprocess.PIPE, timeout=60)
        return out, r

    for name, link, extra, code, want in (
            ("lw_log", "log.log", (), 1,
             'Unable to write the log "{out}/log.log"'),
            ("lw_cue", "sheet.cue", (), 1,
             'Unable to write the CUE sheet "{out}/sheet.cue"'),
            ("lw_diag", None, ("--diagnostics", str(full)), 0,
             'Couldn\'t write diagnostics path "/dev/full"')):
        out, r = run(name, *extra, link=link)
        text = (r.stdout + r.stderr).decode(errors="replace")
        line = want.format(out=out) + ": No space left on device!"
        if r.returncode != code:
            fail(f"{name}: exited {r.returncode}, wanted {code}")
        if not re.search(rf"(?m)^{re.escape(line)}$", text):
            fail(f"{name}: no line {line!r}; got {text.strip()[-200:]!r}")

    # stdout itself: the message goes to stderr, and the log is whole
    with open(full, "wb") as sink:
        out, r = run("lw_stdout", stdout=sink)
    err = r.stderr.decode(errors="replace")
    if r.returncode != 1:
        fail(f"lw_stdout: exited {r.returncode}, wanted 1")
    if not re.search(r"(?m)^Unable to write to stdout: No space left on "
                     r"device!$", err):
        fail(f"lw_stdout: stderr {err.strip()[-200:]!r}")
    if "Log FUN512: " not in (out / "log.log").read_text(encoding="utf-8"):
        fail("lw_stdout: the log lost its footer to a failure of stdout")


def sc_lost_log_line_is_not_signed():
    """A LINE THE LOG HAS NO ROOM FOR IS KEPT UNTIL IT HAS, AND NO LOG WITH A
    HOLE IS SIGNED.

    Review C 1.3: a log that lost one message and kept the rest was signed over
    what reached the disc, so -Y called it valid. From then a lost line left it
    unsigned; and from `.43` a line is lost only where the disc never has room
    again. Under -K a track's file fills the disk while the log is written, and
    is emptied a moment later: 23 of 48 such logs came out cut and unsigned
    with 2 MB free (US-112, the reader of `.43`'s code, 2026-12-29).

    The shim fails the log's writes from the one that carries `Track 1 read
    with no error reported.`: that one, forty, and forty that each write half
    their text first, and the log is whole, in order and signed; the same for
    the CUE sheet from its second track on. Then every one after it: the run
    names the loss and exits 1, the log ends where the room did, with no hole,
    unsigned, and -Y says so (exit 3). Then that with a failure that sets no
    errno, after writes that left it at ENOENT: the reason given is EIO, not
    the stale value.
    """
    needs_preload_shim("lost_log_line_is_not_signed")
    shim = os.environ.get("CYANRIP_LOSEWRITE_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"lost_log_line_is_not_signed: the shim was not built or not "
             f"passed ({shim!r})")
        return
    lost = "Track 1 read with no error reported."

    def rip_losing(name, path=None, on=None, **more):
        out, marker = WORK / f"out_{name}", WORK / f"{name}.fired"
        env = dict(os.environ, ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        if path:
            env.update(LD_PRELOAD=shim, CRIP_LOSE_PATH=path, CRIP_LOSE_ON=on,
                       CRIP_LOSE_OUT=str(marker), **more)
        ec, stdout = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                          "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                          "-L", "log", "-M", "sheet", env=env)
        if path and not marker.exists():
            fail(f"lost_log_line_is_not_signed: {name}: the shim never failed "
                 "a write, so nothing below tests a file that lost one")
        return (ec, stdout, (out / "log.log").read_text(encoding="utf-8").splitlines(),
                (out / "sheet.cue").read_text(encoding="utf-8"), out)

    def timeless(lines):
        """The log's lines without what differs between two runs"""
        return [re.sub(r"\d", "0", x) for x in lines
                if not re.search(r"out_|Invoked as|Extraction speed|Elapsed|Log FUN512", x)]

    _, _, whole, sheet, _ = rip_losing("lost_none")
    for name, path, on, more in (
            ("lost_one", "/log.log", lost, {}),
            ("lost_forty", "/log.log", lost, {"CRIP_LOSE_FOR": "40"}),
            ("lost_halves", "/log.log", lost, {"CRIP_LOSE_FOR": "40", "CRIP_LOSE_HALF": "1"}),
            ("lost_cue", "/sheet.cue", "TRACK 02", {"CRIP_LOSE_FOR": "3", "CRIP_LOSE_HALF": "1"})):
        ec, stdout, log, cue, out = rip_losing(name, path, on, **more)
        if ec or "Unable to write" in stdout:
            fail(f"lost_log_line_is_not_signed: {name}: exit {ec}: "
                 f"{re.findall(r'Unable to write.*', stdout)}")
        if timeless(log) != timeless(whole) or cue != sheet:
            diff = list(difflib.unified_diff(timeless(whole), timeless(log), lineterm=""))[:12]
            fail(f"lost_log_line_is_not_signed: {name}: the log or the sheet is not "
                 f"what a run with room writes: {diff}, sheet alike: {cue == sheet}")
        signed = crip("-Y", out / "log.log")
        if signed[0] or "checksum valid" not in signed[1]:
            fail(f"lost_log_line_is_not_signed: {name}: the log is not signed: {signed}")

    ec, stdout, log, _, out = rip_losing("lost_line", "/log.log", lost, CRIP_LOSE_FOR="100000")
    if ec != 1:
        fail(f"lost_log_line_is_not_signed: exited {ec}, wanted 1")
    line = f'Unable to write the log "{out}/log.log": No space left on device!'
    if not re.search(rf"(?m)^{re.escape(line)}$", stdout):
        fail(f"lost_log_line_is_not_signed: no line {line!r}")
    if not re.search(rf"(?m)^{re.escape(lost)}$", stdout) or "\nRip completed:" not in stdout:
        fail("lost_log_line_is_not_signed: stdout lost lines too, so the "
             "shim failed more than the log's writes")
    if not log or timeless(log) != timeless(whole)[:len(timeless(log))] or lost in log:
        fail(f"lost_log_line_is_not_signed: the log does not end where the room did: {log[-3:]}")
    if any(ln.startswith("Log FUN512:") for ln in log):
        fail("lost_log_line_is_not_signed: a log that lost a line is signed")
    ec, text = crip("-Y", out / "log.log")
    if ec != 3 or "No FUN512 checksum found in" not in text:
        fail(f"lost_log_line_is_not_signed: -Y exited {ec} on the log, "
             f"wanted 3 (no checksum): {text.strip()[-200:]!r}")

    ec, stdout, _, _, out = rip_losing("lost_line_stale", "/log.log", lost,
                                       CRIP_LOSE_FOR="100000", CRIP_LOSE_STALE="1")
    line = f'Unable to write the log "{out}/log.log": Input/output error!'
    if ec != 1 or not re.search(rf"(?m)^{re.escape(line)}$", stdout):
        got = re.findall(r"(?m)^Unable to write the log .*$", stdout)
        fail(f"lost_log_line_is_not_signed: a failure that set no errno, "
             f"after writes that left it set, exited {ec} and said {got}, "
             f"not {line!r}")


def sc_data_track_write_failure():
    # The check of #68, item 3. The data track's file is opened, written and
    # closed with each result checked, but the error was AVERROR(errno): a
    # failure that set no errno, when errno was 0, gave 0, so the copy
    # counted as done, the run said `Success!` and exited 0 with a file that
    # was never written. The shim fails each call in turn, leaving errno at
    # 0; then, setting none after calls that left it at ENOENT, so a reason
    # read without clearing it first is the stale one. For the open, that is
    # the stat() that found the file's new directory missing, so that run
    # names one. Each run names EIO, exits 1, and the log counts no track
    # completed.
    needs_preload_shim("data_track_write_failure")
    shim = os.environ.get("CYANRIP_LOSEWRITE_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"data_track_write_failure: the shim was not built or not "
             f"passed ({shim!r})")
        return
    marker = WORK / "data_write.fired"
    for n, (call, mode, on, scheme) in enumerate((
            ("fopen", "CRIP_LOSE_ZERO", None, "{track}"),
            ("fwrite", "CRIP_LOSE_ZERO", None, "{track}"),
            ("fclose", "CRIP_LOSE_ZERO", None, "{track}"),
            ("fopen", "CRIP_LOSE_STALE", None, "sub/{track}"),
            ("fwrite", "CRIP_LOSE_STALE", "DATA sector 010", "{track}"),
            ("fclose", "CRIP_LOSE_STALE", None, "{track}"))):
        out = WORK / f"out_data_write{n}"
        marker.unlink(missing_ok=True)
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_LOSE_PATH="/1.bin",
                   CRIP_LOSE_CALL=call, CRIP_LOSE_OUT=str(marker),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        env[mode] = "1"
        if on:
            env["CRIP_LOSE_ON"] = on
        what = f"{call} with {mode}"
        ec, stdout = crip("-d", WORK / "mixed.cue", "-N", "-A", "-U", "-s", "0",
                          "-P", "0", "-o", "flac", "-D", out, "-F", scheme,
                          "-L", "log", env=env)
        if not marker.exists():
            fail(f"data_track_write_failure: {what}: the shim never failed "
                 f"the call, so this run tests nothing")
            continue
        path = out / scheme.replace("{track}", "1.bin")
        if call == "fopen":
            line = (f'Couldn\'t open path "{path}" for writing: '
                    f'Input/output error!')
        else:
            line = f'Error writing to "{path}": Input/output error!'
        if not re.search(rf"(?m)^{re.escape(line)}$", stdout):
            got = re.findall(r"(?m)^(?:Couldn't open path|Error writing to) .*$",
                             stdout)
            fail(f"data_track_write_failure: {what}: said {got}, not {line!r}")
        if ec != 1:
            fail(f"data_track_write_failure: {what}: exited {ec}, wanted 1")
        log = (out / "log.log").read_text(encoding="utf-8") \
            if (out / "log.log").exists() else ""
        footer = "Rip completed:  no (aborted, 0 of 3 tracks)"
        if not re.search(rf"(?m)^{re.escape(footer)}$", log):
            got = re.findall(r"(?m)^Rip completed:.*$", log)
            fail(f"data_track_write_failure: {what}: the log reads {got}, "
                 f"not {footer!r}")


def sc_acoustid_key_withheld():
    # Review C 1.4 and the check of #68, item 2. The AcoustID key is a
    # credential; `Invoked as:` goes to the log, stdout and the diagnostics
    # record, and none may carry it. Its value is withheld after the flag and
    # wherever else it appears, here in the record's own path. Given twice,
    # genopt keeps the second, and the first is withheld after its flag.
    key, first = "PROBEKEY4711", "FIRSTKEY0815"
    out = WORK / "out_akey"
    record = WORK / f"akey-{key}.json"
    rip("akey", "basic.cue", "--acoustid-key", first, "--acoustid-key", key,
        "--diagnostics", record)
    for where, text in (("stdout", (WORK / "akey.log").read_text(encoding="utf-8")),
                        ("log", (out / "log.log").read_text(encoding="utf-8")),
                        ("record", record.read_text(encoding="utf-8"))):
        for k in (key, first):
            if k in text:
                fail(f"acoustid_key_withheld: {k} is in the {where}")
        if not re.search(r"--acoustid-key \[withheld\] --acoustid-key \[withheld\] "
                         r".*akey-\[withheld\]\.json", text):
            fail(f"acoustid_key_withheld: the {where} does not say both keys "
                 f"were withheld, after their flags and in the record's path")

    # A spelling genopt does not take is refused, and genopt reads nothing
    # after the argument it refuses, so every one after it is withheld, and
    # the value of a refused `--flag=value`, in the refusal too. However far
    # the spelling is from the flag's (`--akustid-key` is two edits from it),
    # and wherever the key is (here after another refused argument). Upstream's
    # -k is this option there and refused here. Each exits 64 with the key in
    # neither stdout nor the record, and says what it withheld. From `.37` the
    # refusal names the flag where one is within two edits (round 44 lap 3
    # S27): the last field says whether it must.
    for n, (args, shown, refused, near) in enumerate((
            (["--acoustid-kye", key], "--acoustid-kye [withheld]",
             "--acoustid-kye", True),
            (["--acousticid-key", key], "--acousticid-key [withheld]",
             "--acousticid-key", True),
            (["--acoustd-key", key], "--acoustd-key [withheld]",
             "--acoustd-key", True),
            (["-acoustid-key", key], "-acoustid-key [withheld]",
             "-acoustid-key", True),
            (["--akustid-key", key], "--akustid-key [withheld]",
             "--akustid-key", True),
            (["--no-such-flag", "x", "--acoustid-key", key],
             "--no-such-flag [withheld] [withheld] [withheld]",
             "--no-such-flag", False),
            ([f"--AcoustID-Key={key}"], "--AcoustID-Key=[withheld]",
             "--AcoustID-Key=[withheld]", False),
            ([f"--acousticid-key={key}"], "--acousticid-key=[withheld]",
             "--acousticid-key=[withheld]", True),
            (["-k", key], "-k [withheld]", "-k", False))):
        record = WORK / f"akey-bad{n}.json"
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-I",
                        "--diagnostics", record, *args)
        body = record.read_text(encoding="utf-8") if record.exists() else ""
        if ec != 64:
            fail(f"acoustid_key_withheld: {args[0]!r} exited {ec}, wanted 64")
        if key in text or key in body:
            fail(f"acoustid_key_withheld: {args[0]!r} left the key in "
                 f"{'stdout' if key in text else 'the record'}")
        if f' {shown}"' not in body:
            fail(f"acoustid_key_withheld: the record of {args[0]!r} does not "
                 f"end its invocation with {shown!r}")
        want = (f"Unknown option {refused}."
                + (" Did you mean --acoustid-key?" if near else "")
                + " See cyanrip --help.")
        if not re.search(rf"(?m)^{re.escape(want)}$", text):
            fail(f"acoustid_key_withheld: no line {want!r}")

    # `--acoustid-key=KEY` is the option since `.37` (S28): taken, and its
    # value withheld from the invocation in stdout and the record as the
    # spaced form's is
    record = WORK / "akey-eq.json"
    ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-I",
                    "--diagnostics", record, f"--acoustid-key={key}")
    body = record.read_text(encoding="utf-8") if record.exists() else ""
    if ec != 0:
        fail(f"acoustid_key_withheld: --acoustid-key=KEY exited {ec}, wanted 0")
    if key in text or key in body:
        fail("acoustid_key_withheld: --acoustid-key=KEY left the key in "
             f"{'stdout' if key in text else 'the record'}")
    if ' --acoustid-key=[withheld]"' not in body:
        fail("acoustid_key_withheld: the record of --acoustid-key=KEY does not "
             "end its invocation with --acoustid-key=[withheld]")

    # CYANRIP_ACOUSTID_KEY, which no process list shows, is read: its value,
    # without the trailing space and line break a file read into it can
    # leave, is withheld from the record's path as the flag's is above, and
    # reaches none of the three. The key is otherwise used only for a disc
    # AccurateRip and MusicBrainz both verify, which needs the network, in a
    # build with libchromaprint, which CI's are not. And `-l 1,2` reads back
    # as typed: genopt splits a list in place, and the line is recorded from a
    # copy made before it does.
    out = WORK / "out_akey_env"
    record = WORK / f"akey-env-{key}.json"
    ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                    "-P", "0", "-o", "flac", "-l", "1,2", "-D", out, "-F", "{track}",
                    "-L", "log", "--diagnostics", record,
                    env=dict(os.environ, CYANRIP_ACOUSTID_KEY=f"{key} \n"))
    texts = {"stdout": text,
             "record": record.read_text(encoding="utf-8") if record.exists() else "",
             "log": (out / "log.log").read_text(encoding="utf-8")
                    if (out / "log.log").exists() else ""}
    if ec != 0 or not all(texts.values()):
        fail(f"acoustid_key_withheld: the rip with CYANRIP_ACOUSTID_KEY set "
             f"exited {ec}, or left no log or record")
    for where, body in texts.items():
        if key in body:
            fail(f"acoustid_key_withheld: the key from the environment is in "
                 f"the {where}")
        if not re.search(r"-l 1,2 .*akey-env-\[withheld\]\.json", body):
            fail(f"acoustid_key_withheld: the {where} does not record "
                 f"`-l 1,2` and the key withheld from the record's path")


def fingerprint(name, track):
    return probe(WORK / f"out_{name}" / f"{track}.flac", "-show_entries",
                 "format_tags=acoustid_fingerprint")


def sc_acoustid():
    # Nothing can be verified without the AccurateRip and MusicBrainz
    # lookups, so the fingerprints go in the tags rather than to AcoustID
    rip("fp", "basic.cue")
    log = (WORK / "fp.log").read_text(encoding="utf-8")
    if "built without libchromaprint" in log:
        print("acoustid: built without libchromaprint, skipping")
        return
    if "2 fingerprints saved to tags, not submitted: AccurateRip disabled" not in log:
        fail("fp: fingerprints not reported as saved to tags")
    if not FFPROBE:
        return

    fps = [fingerprint("fp", t) for t in (1, 2)]
    if not all(fp.startswith("AQ") for fp in fps) or fps[0] == fps[1]:
        fail(f"fp: fingerprint tags {fps!r}")

    # Fingerprints are kilobytes long on real tracks, they stay out of the log
    if fps[0] and fps[0] in (WORK / "out_fp" / "log.log").read_text(encoding="utf-8"):
        fail("fp: fingerprint written to the rip log")

    # The files must wait for the fingerprints even without ReplayGain
    rip("fp_norg", "basic.cue", "-K")
    if fingerprint("fp_norg", 1) != fps[0]:
        fail("fp_norg: no fingerprint tag without ReplayGain")

    rip("fp_off", "basic.cue", "-B")
    if fingerprint("fp_off", 1):
        fail("fp_off: fingerprint tagged despite -B")

    # A rip told to stop keeps its finished tracks' fingerprints, which it
    # dropped until `.42`, and gives the part of a track it was in none. The
    # shim slows the read, so that the signal lands inside track 2; without it
    # the log still says how many tracks finished.
    env, shim = dict(os.environ), os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if shim and Path(shim).exists():
        env.update(LD_PRELOAD=shim, CRIP_BAD_PATH="fp_stop.bin", CRIP_READ_DELAY_US="1500")
    _, text, out = three_tracks("fp_stop", want=143, env=env, kill_in=2, sig=signal.SIGTERM)
    done = re.findall(r"^Rip completed: +no \(interrupted by SIGTERM, (\d) of 3 tracks\)", text, re.M)
    has = [bool(re.search("ACOUSTID_FINGERPRINT=", subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format_tags", "-of", "flat", p],
        stdout=subprocess.PIPE, timeout=60).stdout.decode().upper()))
           for p in sorted((out / "FLAC").glob("*.flac"))]
    if len(done) != 1 or done == ["0"] or has != [i < int(done[0]) for i in range(len(has))]:
        fail(f"fp_stop: {done} finished, and the files' fingerprints are {has}")
    if not done or not re.search(rf"^AcoustID: {done[0]} fingerprints? saved to tags, not "
                                 r"submitted: the rip was stopped$", text, re.M):
        fail(f"fp_stop: the log does not say so: {re.findall('AcoustID:.*', text)}")


def sc_cue_only():
    # -J generates and prints the CUE sheet without ripping anything
    rip("cue", "pregap.cue", "-J")
    have = sorted(p.name for p in (WORK / "out_cue").iterdir())
    if have != ["sheet.cue"]:
        fail(f"cue_only: outputs {have}, wanted only the CUE sheet")

    cue = (WORK / "out_cue" / "sheet.cue").read_text(encoding="utf-8")
    if 'FILE "1.flac" WAVE' not in cue:
        fail("cue_only: file references are not relative to the sheet")
    if "TRACK 03 AUDIO" not in cue:
        fail("cue_only: cue sheet incomplete")

    if "TRACK 01 AUDIO" not in (WORK / "cue.log").read_text(encoding="utf-8"):
        fail("cue_only: cue sheet not printed to the terminal")

    if crip("-d", WORK / "basic.cue", "-J", "-I")[0] != 64:
        fail("cue_only: -J with -I did not error out with 64, an argument refused")

    # A quote in a value can't be escaped, and must not end the string
    rip("quotes", "basic.cue", "-J", "-a", 'album=12" Mix:album_artist=A "B"',
        "-t", '1=title=Say "Hi"\nagain')
    for line in (WORK / "out_quotes" / "sheet.cue").read_text(encoding="utf-8").splitlines():
        if line.strip().startswith(("TITLE", "PERFORMER")) and line.count('"') != 2:
            fail(f"quotes: broken CUE line {line!r}")
    if 'TITLE "Say \u201cHi\u201d again"' not in (WORK / "out_quotes" / "sheet.cue").read_text(encoding="utf-8"):
        fail("quotes: quotes and line breaks not replaced")


def sc_two_tracks_one_name():
    """TWO TRACKS WHOSE FILES HAVE ONE NAME ARE NOT WRITTEN OVER EACH OTHER.

    US-114, Platterpus's round 48 lap 10 S18: with -F "{title}" and one title
    for both, the second track was written over the first under a warning, and
    the rip ended `Rip completed:  yes (2 of 2 tracks)` at exit 0 with one
    track lost. Each such rip is refused at 64 before a track is read: with
    one title, with none, with two that differ only past where a name is cut
    to 255 bytes, for a data track, and with --overwrite-existing, which is
    for what was there before. Where the name takes the ISRC, known only as
    each track is read, the second track stops the rip and the first is whole.
    So it does where two names are one file and only the file system knows:
    Intro.flac and intro.flac on macOS and Windows, which CI's first macOS run
    of `.43` found, and a link to the first track's file anywhere else. With
    --overwrite-existing the second was still written over the first.
    A track that is not to be ripped takes no name, and the warning no longer
    says it does.
    """
    def one(name, want, *args, image="basic.cue"):
        out = WORK / f"out_{name}"
        ec, text = crip("-d", WORK / image, "-N", "-A", "-U", "-s", "0", "-P", "0", "-o", "flac",
                        "-D", out, "-L", "log", "-M", "sheet", *args)
        files = sorted(p.name for p in out.glob("*") if p.suffix not in (".log", ".cue"))
        log = (out / "log.log").read_text(encoding="utf-8") if (out / "log.log").exists() else ""
        if ec != want:
            fail(f"two_tracks_one_name: {name}: exit {ec}, want {want}: {text[-600:]}")
        if crip("-Y", out / "log.log")[0]:
            fail(f"two_tracks_one_name: {name}: the log is not whole and signed")
        if "WARNING" in log or (want and "\nRip completed:  yes" in log):
            fail(f"two_tracks_one_name: {name}: the log warns, or calls the rip whole")
        return out, files, log

    def refused(name, *args, tracks=(1, 2), **kw):
        out, files, log = one(name, 64, *args, **kw)
        line = (rf"(?m)^Tracks {tracks[0]} and {tracks[1]} would both be written to "
                rf"{re.escape(str(out))}/\S.*; no track was read\. Put \{{track\}} in the naming "
                r"scheme with -F, so that each has a name of its own\.$")
        if files or not re.search(line, log):
            fail(f"two_tracks_one_name: {name}: files {files}, and no line for the two tracks: "
                 f"{re.findall('(?m)^Tracks .*', log)}")

    same = ("-t", "1=title=Intro", "-t", "2=title=Intro")
    long = "x" * 260
    refused("name_same", "-F", "{title}", *same)
    refused("name_none", "-F", "{title}")
    refused("name_cut", "-F", "{title}", "-t", f"1=title={long}A", "-t", f"2=title={long}B")
    refused("name_forced", "-F", "{title}", *same, "--overwrite-existing")
    refused("name_data", "-F", "all", image="mixed.cue", tracks=(2, 3))
    _, files, _ = one("name_one_wanted", 0, "-F", "{title}", *same, "-l", "2")
    if files != ["Intro.flac"]:
        fail(f"two_tracks_one_name: one track to rip: {files}")
    whole, _, _ = one("name_track", 0, "-F", "{track}")

    def stopped(name, first, second, *args):
        out, files, log = one(name, 64, *args)
        line = (f"{out}/{second} is the file of a track ripped before this one; the rip stops at "
                "this track. Put {track} in the naming scheme with -F, so that each has a name of "
                "its own.")
        if set(files) - {second} != {first} - {second} or line not in log.splitlines():
            fail(f"two_tracks_one_name: {name}: files {files}, line said {line in log.splitlines()}")
            return
        audio = [subprocess.run([FFMPEG, "-v", "error", "-i", f, "-map", "0:a", "-f", "md5", "-"],
                                stdout=subprocess.PIPE, timeout=60).stdout
                 for f in (out / first, whole / "1.flac")]
        if not audio[0] or audio[0] != audio[1]:
            fail(f"two_tracks_one_name: {name}: track 1's file is not track 1: {audio}")

    case = ("-F", "{title}", "-t", "1=title=Intro", "-t", "2=title=intro")
    (WORK / "Folds").mkdir()
    if (WORK / "folds").exists():
        stopped("name_case", "Intro.flac", "intro.flac", *case)
        stopped("name_case_forced", "Intro.flac", "intro.flac", *case, "--overwrite-existing")
    else:
        _, files, _ = one("name_differs", 0, *case)
        if files != ["Intro.flac", "intro.flac"]:
            fail(f"two_tracks_one_name: names that differ: {files}")
    if os.name == "posix":
        (WORK / "out_name_link").mkdir()
        (WORK / "out_name_link" / "Outro.flac").symlink_to("Intro.flac")
        stopped("name_link", "Intro.flac", "Outro.flac", "-F", "{title}", "-t", "1=title=Intro",
                "-t", "2=title=Outro", "--overwrite-existing")
        # With the number in the name already, that is not what to advise,
        # and a scheme can have it inside a condition
        for how in ("symlink", "hard link"):
            scheme = "{track}" if how == "symlink" else "{if #track# > #0#|track|}"
            out = WORK / f"out_name_joined_{how[0]}"
            out.mkdir()
            (out / "1.flac").write_bytes(b"")
            if how == "symlink":
                (out / "2.flac").symlink_to("1.flac")
            else:
                os.link(out / "1.flac", out / "2.flac")
            _, _, log = one(f"name_joined_{how[0]}", 64, "-F", scheme, "--overwrite-existing")
            if (f"{out}/2.flac is the file of a track ripped before this one, by a link; the rip "
                    "stops at this track. Remove the link, or choose another folder with -D."
                    not in log.splitlines() or "Put {track}" in log):
                fail(f"two_tracks_one_name: joined by a {how}: {log[-900:]}")

    code = ("1=isrc=GBAYE0000001", "2=isrc=GBAYE0000001")
    stopped("name_isrc", "GBAYE0000001.flac", "GBAYE0000001.flac",
            "-F", "{isrc}", "-t", code[0], "-t", code[1])
    one("name_isrcs", 0, "-F", "{isrc}", "-t", code[0], "-t", "2=isrc=GBAYE0000002")


def sc_errors():
    # Finding no offset is a failure, not a successful run
    if crip("-d", WORK / "basic.cue", "-f", "-N", "-A", "-U")[0] != 1:
        fail("offset finding on a disc without AccurateRip entries didn't fail")

    # A broken scheme stops the rip before anything is written
    ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                   "-o", "flac", "-D", WORK / "out_badscheme", "-F", "{track")
    if ec != 64 or "Invalid track naming scheme" not in log or \
       (WORK / "out_badscheme").exists():
        fail(f"badscheme: not refused up front (exit {ec})")

    # Encoder init failure (file name too long) must fail cleanly, not
    # crash in cleanup on the uninitialized encoder mutex/thread
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-K", "-o", "flac", "-D", WORK / "out_longname",
                 "-F", "x" * 300 + "{track}", "-L", "log", "-M", "sheet")
    if ec != 1:
        fail(f"longname: expected clean failure (1), got exit {ec}")

    # -p with a track the disc does not have. Round 8, from Platterpus's
    # 2026-08-14 hand-off §9: -p was bounded at a fixed 197 because it parses
    # before the TOC is read, so `-p 99=drop` on a short disc was accepted,
    # exited 0, and went into a slot no track reads -- while -t rejected the
    # same mistake outright. Accepted-and-ignored is the outcome the seam rules
    # call worse than a refusal, because a refusal gets investigated.
    #
    # Both ends are asserted. Checking only the refusal would pass just as well
    # if the bound rejected everything.
    for bad in ("99=drop", "4=drop"):
        ec, out = crip("-I", "-N", "-d", WORK / "pregap.cue", "-p", bad)
        if ec == 0:
            fail(f"-p {bad}: accepted a track the 3-track disc does not have")
        if "Invalid track number" not in out:
            fail(f"-p {bad}: refused with no diagnosable line: {out[-200:]!r}")

    ec, out = crip("-I", "-N", "-d", WORK / "pregap.cue", "-p", "3=drop")
    if ec != 0:
        fail(f"-p 3=drop: refused a track the disc has (exit {ec}): {out[-200:]!r}")


def sc_cdtext():
    # A cdrdao .toc image is the only disc image format libcdio parses CD-TEXT
    # from, so it stands in for a CD-TEXT disc that no drive is needed to read.
    rip("cdtext", "cdtext.toc", cwd=WORK)
    log = (WORK / "out_cdtext" / "log.log").read_text(encoding="utf-8")

    # UNKNOWN LANGUAGE, since .35: libcdio gives a .toc's CD-TEXT English
    # whatever its LANGUAGE_MAP says (US-2; Platterpus's lap 4 S15), so the
    # language is not the source's to report. This line said English until
    # then, which a German .toc printed too.
    if "CD-TEXT:        present (unknown language, 5 disc fields, 2 of 2 tracks tagged)" not in log:
        fail("cdtext: disc-level CD-TEXT summary line missing or wrong")

    # A German .toc, and a CUE sheet's inline CD-TEXT, which libcdio also
    # gives English: both unknown. (The CDTEXTFILE route, whose language
    # libcdio reads, keeps it: sc_cdtext_isrc_checked.)
    toc = (FIX / "cdtext.toc").read_text(encoding="utf-8")
    if "LANGUAGE_MAP { 0 : EN }" not in toc:
        fail("cdtext: cdtext.toc no longer maps English, so the German copy "
             "below is not German")
    (WORK / "cdtext_de.toc").write_text(
        toc.replace("LANGUAGE_MAP { 0 : EN }", "LANGUAGE_MAP { 0 : 8 }"),
        encoding="utf-8")
    inline = WORK / "cdtext_inline.cue"
    inline.write_text('TITLE "Inline Title"\nPERFORMER "Inline Performer"\n'
                      + (WORK / "basic.cue").read_text(encoding="utf-8"),
                      encoding="utf-8")
    shutil.copy(WORK / "basic.bin", WORK / "cdtext_inline.bin")
    for image in ("cdtext_de.toc", "cdtext_inline.cue"):
        ec, out = crip("-d", image, "-N", "-A", "-U", "-I", cwd=WORK)
        got = [l for l in out.splitlines() if l.startswith("CD-TEXT:")]
        if ec != 0 or len(got) != 1 or not got[0].startswith(
                "CD-TEXT:        present (unknown language, "):
            fail(f"cdtext: {image}: exit {ec}, CD-TEXT line(s) {got!r}; want "
                 f"one saying present, in an unknown language")

    # Disc-level fields, verbatim
    for field, value in (("title", "Probe Disc Title"),
                         ("performer", "Probe Disc Performer"),
                         ("message", "Probe disc message"),
                         ("upc_ean", "0123456789012"),
                         ("discid", "PROBE-DISCID")):
        if f"{field}:" not in log or value not in log:
            fail(f"cdtext: disc field {field}={value!r} missing")

    # Per-track fields, including the two that deliberately reach no tag
    for value in ("Probe Track One", "Probe Artist One", "Probe Writer One",
                  "Probe Composer One", "Probe Arranger One",
                  "Probe Track Two", "Probe Artist Two"):
        if value not in log:
            fail(f"cdtext: track field {value!r} missing")

    # CD-TEXT fills empty tags, so the disc is named rather than "Unknown disc"
    if "Album:          Probe Disc Title" not in log:
        fail("cdtext: album not filled from CD-TEXT")
    if "Unknown disc" in log:
        fail("cdtext: placeholder album survived a named CD-TEXT disc")

    # ...but never overrides what the user asked for
    rip("cdtext_user", "cdtext.toc", "-a", "album=User Album", cwd=WORK)
    ulog = (WORK / "out_cdtext_user" / "log.log").read_text(encoding="utf-8")
    if "Album:          User Album" not in ulog:
        fail("cdtext_user: -a did not win over CD-TEXT")
    if "title:     Probe Disc Title" not in ulog:
        fail("cdtext_user: CD-TEXT block lost when a tag overrode it")

    # A disc with no CD-TEXT must say so, and say it was libcdio that reported
    # nothing -- not that the disc is definitely bare
    rip("cdtext_none", "basic.cue")
    nlog = (WORK / "out_cdtext_none" / "log.log").read_text(encoding="utf-8")
    if "CD-TEXT:        none reported by libcdio" not in nlog:
        fail("cdtext_none: absent CD-TEXT not reported")


def sc_exit_codes():
    # A diagnosed abort must exit non-zero. The exit code used to track
    # total_error_count, which counts *read* errors -- so a refusal to start or
    # a rip that failed outright printed its reason and then exited 0, and a
    # consumer checking the exit code saw success on a run that produced no
    # audio.
    #
    # Our own generated contract flagged `goto end` as the one class it could
    # not classify from control flow and said it needed a run to settle.
    #
    # WHAT THIS DOES NOT COVER, stated so the scenario cannot imply otherwise:
    # every case below already exited 1 before the fix. Reverting the fix leaves
    # this scenario passing. The paths the fix actually changes are not
    # reachable from a disc image --
    #
    #   * "Offset is unset!" is gated on the drive reporting
    #     CDIO_DRIVE_CAP_READ_ISRC and on the device not being an image
    #     (crip_is_image_driver(): libcdio 2.3.0 began reporting the bit for
    #     images), so it can only fire on real hardware.
    #   * the two cyanrip_rip_track failure paths need a rip that genuinely
    #     fails, which a synthetic image does not do.
    #
    # So the fix is UNVERIFIED by any test here, and that is an H12 item for the
    # rig session rather than something a fixture can retire. What this scenario
    # does pin is that the already-correct cases stay correct, and that a
    # non-zero exit is never silent.
    #
    # FROM ROUND 35 EACH CASE ALSO PINS ITS CLASS (our lap 7 S19, Platterpus's
    # lap 8 S9): 64 for an argument refused or a flag this build lacks, 74 for
    # the disc or drive, and 1 for a failure with no class, which -f on an
    # image with no AccurateRip entry is.
    cases = [
        # (argv, expected exit, a string the output must contain)
        (("-d", str(WORK / "nonexistent.cue"), "-I", "-N", "-A", "-U"), 74, None),
        (("--no-such-flag",), 64, "Unknown option --no-such-flag."),
        (("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
          "-o", "flac", "-D", WORK / "out_ec", "-F", "{track}", "-t", "99"),
         64, "Invalid track number 99"),
        # A speed that cannot be set no longer stops the rip (our round 36
        # lap 13 S5 and round 37 lap 1 S8): an image has none to set, it says
        # so, and the run goes on.
        (("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-S", "8"),
         0, "Speed:          default (disc image, 8x not applied)"),
        (("-d", WORK / "basic.cue", "-f", "-N", "-A", "-U"), 1, None),
    ]
    for argv, want_ec, want_text in cases:
        ec, out = crip(*argv)
        if ec != want_ec:
            fail(f"exit_codes: {argv[0]} {argv[1] if len(argv) > 1 else ''} "
                 f"exited {ec}, wanted {want_ec}")
        # Never a non-zero exit with nothing to explain it: that is the one
        # failure a user cannot be told anything about.
        if ec != 0 and not out.strip():
            fail(f"exit_codes: exit {ec} with no output at all for {argv}")
        if want_text and want_text not in out:
            fail(f"exit_codes: expected {want_text!r} in the output for {argv}")

    # And the converse, or the check above is satisfied by a binary that always
    # fails: a good run exits 0.
    ec, _ = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0")
    if ec != 0:
        fail(f"exit_codes: a valid -I run exited {ec}, wanted 0")


# The two qualifiers beneath `-- NOT a released build` (our round 43 lap 1
# S54, word for word).
UNDECLARED_QUALIFIER = ("                (not declared at build time; whether "
                        "this commit was published is not checked by cyanrip)")
WITHDRAWN_QUALIFIER = ("                (declared at build time, withdrawn: git "
                       "reported changes in the tree)")


def sc_handshake():
    # Every rip must record which pair of builds produced it. A log read months
    # later cannot otherwise tell a mutually-verified release from a mid-round
    # working tree, and those are different provenance.
    rip("hs", "basic.cue")
    log = (WORK / "out_hs" / "log.log").read_text(encoding="utf-8")

    m = re.search(r"^Handshake:      (.+)$", log, re.M)
    if not m:
        fail("handshake: no Handshake: line in the log")
    else:
        state = m.group(1)
        # It must say round and verdict, not merely "ok".
        if not re.match(r"round \d+( lap \d+)? (OPEN|closed), verdict \S+", state) \
           and "unknown" not in state:
            fail(f"handshake: state not in the derived form: {state!r}")
        # Whether a round is open is in the state itself ("OPEN"), and from
        # protocol 8 it no longer decides the released arm (§7, E7): the build
        # does. This used to read the gate's --release-gate exit as "a round
        # is open", which v8 stopped making non-zero for an open round.
        open_round = " OPEN, verdict " in state

        # A CLOSED ROUND IS NOT A RELEASED BUILD. That is still the rule; what
        # changed in round 10 is how the second half is established.
        #
        # This block used to compute `is_the_pin` -- HEAD equals the newest
        # lap's HANDSHAKE-OUR-PIN on a clean tree -- and assert the disclaimer
        # against it. That was the `_head_is` design, and it is deleted: a lap
        # is read from a file inside the tree it names, so the pin can only ever
        # be an ancestor and `is_the_pin` was unreachable. It survived here as
        # dead code whose SECOND branch then did the work for the wrong reason:
        # with is_the_pin always false, it demanded the disclaimer on every closed
        # round -- including on a legitimately declared release, which correctly
        # omits it. Measured: the shipping configuration failed 2 of 41.
        #
        # The rule now is the declaration, so the test needs to know what the
        # binary was built with. meson passes it; without the variable we assume
        # the default, which is what a bare `python3 tests/rip_images.py` gets.
        declared = os.environ.get("CYANRIP_DECLARED_RELEASED") == "1"
        qualifier = "(declared at build time, not verified by cyanrip)"

        # The declaration is not the whole condition: a VISIBLY dirty tree
        # withdraws it. So a test that expects the released rendering from the
        # option alone fails for every developer with uncommitted work -- which
        # is how this test first failed, on the very change that added it.
        #
        # Asked of the generator rather than reimplemented with a second
        # `git status`. Two readers of one tree that can disagree is the failure
        # the release manifest already imports the gate's loader to avoid, and
        # a test disagreeing with the binary about the same tree would be
        # indistinguishable from the rendering being broken.
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location(
            "ghs_probe", ROOT / "tools" / "gen-handshake-state.py")
        _ghs = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_ghs)
        expect_released = declared and not _ghs._known_dirty()

        if not expect_released and "NOT a released build" not in state:
            fail(f"handshake: this build makes no effective release "
                 f"declaration, so the log must disclaim, whatever the round "
                 f"state: {state!r}")

        # And beneath that arm, why (US-48; our round 43 lap 1 S54, word for
        # word, which Platterpus's lap 2 S10 accepted): not declared, or
        # declared and withdrawn because git reported changes in the tree.
        # Which one is the build's option and the generator's own reading of
        # the tree, as above; the line must be the very next one.
        if not expect_released:
            want = ("                (declared at build time, withdrawn: git "
                    "reported changes in the tree)" if declared else
                    "                (not declared at build time; whether this "
                    "commit was published is not checked by cyanrip)")
            lines = log.splitlines()
            at = [i for i, ln in enumerate(lines) if ln.startswith("Handshake:")]
            nxt = lines[at[0] + 1] if at and at[0] + 1 < len(lines) else None
            if nxt != want:
                fail(f"handshake: the line after Handshake: is {nxt!r}, not "
                     f"{want!r}")
            if qualifier in log:
                fail("handshake: an unreleased build's log carries the "
                     f"released qualifier {qualifier!r}")

        # The declared rendering, which nothing tested until now -- it was
        # verified only by hand-run transcripts pasted into handshake laps.
        if expect_released:
            if "-- released build" not in state or "NOT a released build" in state:
                fail(f"handshake: built with -Ddeclare_released=true "
                     f"({'open' if open_round else 'closed'} round), but the "
                     f"log does not say so: {state!r}")
            # ...and it must NOT go silent. Before round 10 a released build
            # printed no suffix at all, which made the strongest claim in the
            # line by omission. The qualifier is the whole fix: it says who
            # declared it and that cyanrip did not check.
            if qualifier not in log:
                fail("handshake: the released rendering dropped its qualifier "
                     f"{qualifier!r} -- a declaration rendering as a bare claim "
                     "is the defect round 10 existed to remove")
            # Adjacency, not mere presence. The qualifier belongs to the
            # Handshake: line; Consumer: has its own, two lines later, and a
            # reader folding by proximity must not graft one onto the other.
            for i, ln in enumerate(log.splitlines()):
                if ln.startswith("Handshake:"):
                    nxt = log.splitlines()[i + 1] if i + 1 < len(log.splitlines()) else ""
                    if qualifier not in nxt:
                        fail("handshake: the qualifier is not on the line "
                             f"immediately after Handshake:, it is {nxt!r}")
                    break
            for other in ("(not declared at build time;", "withdrawn: git"):
                if other in log:
                    fail(f"handshake: a released build's log carries an "
                         f"unreleased qualifier, {other!r}")

    # Without --consumer the log must say the caller did not identify itself,
    # rather than leaving the field absent -- a missing field prompts a
    # question, a field saying "not identified" answers it.
    if "Consumer:       not identified" not in log:
        fail("handshake: no Consumer: line when --consumer was not given")

    # With it, the value is recorded verbatim AND disclaimed. cyanrip cannot
    # check what the caller calls itself, and must not imply that it did.
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-o", "flac", "-D", WORK / "out_hs2", "-F", "{track}",
                 "-L", "log", "--consumer", "platterpus/9.9.9-test")
    if ec != 0:
        fail(f"handshake: --consumer was rejected (exit {ec})")
    log2 = (WORK / "out_hs2" / "log.log").read_text(encoding="utf-8")
    if "Consumer:       platterpus/9.9.9-test" not in log2:
        fail("handshake: --consumer value not recorded verbatim")
    if "not verified by cyanrip" not in log2:
        fail("handshake: --consumer value recorded without its disclaimer")


def sc_duration():
    # Duration: must agree with Samples:, which is an independently sourced
    # field in the same block -- not with the value it was computed from.
    #
    # setup_track_lsn() widens t->frames by one frame at whichever end the read
    # offset shifts into, so with a nonzero -s an interior track's t->frames is
    # one greater than the track is. Sourcing Duration: from it printed a frame
    # (13.3 ms) long, and the same block simultaneously reported
    # "Samples: 176400" (exactly 00:04.00) next to "Duration: 00:04.01".
    # Found on bovinemagnet/cyanrip 3eb6e22 and reproduced before fixing.
    #
    # -s 0 cannot catch it. Every offset below is exercised, and the run asserts
    # the offset actually reached the rip rather than trusting that it did.
    def dur(frames):
        return "%02i:%02i.%02i" % (frames // (75 * 60), (frames // 75) % 60,
                                   frames % 75)

    checked = 0
    for img in ("basic.cue", "pregap.cue"):
        # 667 is the rig drive's real offset and is large enough that the
        # shifted range reaches the disc boundary, which is where the error
        # inverts: the last track at +667 and the first at -667 are -1, not +1.
        # A repair that "adds a frame back" would pass every other case here.
        for off in ("0", "6", "588", "667", "-6", "-588", "-667"):
            name = f"dur_{img.split('.')[0]}_{off}"
            ec, log = crip("-d", WORK / img, "-N", "-A", "-U", "-s", off,
                           "-P", "0", "-o", "flac", "-D", WORK / f"out_{name}",
                           "-F", "{track}", "-L", "log")
            if ec != 0:
                fail(f"duration: {img} at -s {off} exited {ec}")
                continue

            text = (WORK / f"out_{name}" / "log.log").read_text(encoding="utf-8")

            # The offset must have reached the rip, or every case below is the
            # -s 0 case wearing a different name and the check is vacuous.
            if f"Offset:         {'+' if not off.startswith('-') else ''}{off} samples" not in text:
                fail(f"duration: -s {off} not reflected in the log's Offset: line")

            pairs = re.findall(r"^    Duration:\s+(\S+)\n    Samples:\s+(\d+)$",
                               text, re.M)
            if len(pairs) < 2:
                fail(f"duration: {img} at -s {off} gave {len(pairs)} audio "
                     "tracks, need >= 2 for an interior boundary to exist")
            for got, samples in pairs:
                want = dur(int(samples) // 588)
                if got != want:
                    fail(f"duration: {img} at -s {off}: Duration {got} but "
                         f"Samples {samples} is {want}")
                checked += 1

    if checked < 28:
        fail(f"duration: only {checked} track blocks checked, expected >= 28")


def sc_reporting():
    # Per-track paranoia counters must account for the disc total exactly.
    # They are a delta of a process-global array, so an off-by-one in the
    # snapshot would show up here and nowhere else.
    rip("rep", "basic.cue")
    log = (WORK / "out_rep" / "log.log").read_text(encoding="utf-8")

    disc, per_track, cur = {}, [], None
    for ln in log.splitlines():
        if ln == "Paranoia status counts:":
            cur = disc
            continue
        if ln == "  Paranoia status counts:":
            cur = {}
            per_track.append(cur)
            continue
        m = re.match(r"\s+([A-Z_]+):\s+(\d+)$", ln)
        if m and cur is not None:
            cur[m.group(1)] = int(m.group(2))
        elif not ln.strip():
            cur = None

    if not per_track:
        fail("reporting: no per-track paranoia block found")
    if not disc:
        fail("reporting: no disc-level paranoia block found")

    for key, total in disc.items():
        summed = sum(t.get(key, 0) for t in per_track)
        if summed != total:
            fail(f"reporting: {key} per-track sum {summed} != disc total {total}")

    # The Encoder: line must name the library that actually wrote the audio.
    # Assert against the FLAC vendor string rather than against itself, or the
    # check proves only that we can print a constant.
    # A label must not assert more than its value establishes. "Cache defeat"
    # named an action we explicitly do not perform -- we report a model and say
    # the drive was never probed -- so the field is "Cache model".
    if "Cache defeat" in log:
        fail("reporting: 'Cache defeat' label claims an outcome never established")
    if not re.search(r"^Cache model:\s+\S", log, re.M):
        fail("reporting: no Cache model: line")

    # The capabilities page is a drive's to answer. An image has none, and the
    # line says so rather than declaring anything (round 32 lap 1 S19); the
    # drive's arms are pinned by tests/drivecaps.c on built replies.
    acc = re.findall(r"^Accurate stream: (.*)$", log, re.M)
    if acc != ["unknown (image)"]:
        fail(f"reporting: an image rip should print 'Accurate stream: unknown "
             f"(image)' once, got {acc}")
    # The same for the drive's current profile, Platterpus's F9 tri-state
    rec = re.findall(r"^Recordable:     (.*)$", log, re.M)
    if rec != ["unknown (image)"]:
        fail(f"reporting: an image rip should print 'Recordable:     unknown "
             f"(image)' once, got {rec}")

    # "Peak level" did not say which peak, with a true peak reported below it.
    if re.search(r"^\s+Peak level:", log, re.M):
        fail("reporting: ambiguous 'Peak level' label (which peak?)")
    if not re.search(r"^\s+Sample peak level:\s+[\d.]+% \(-?[\d.]+ dBFS\)", log, re.M):
        fail("reporting: no Sample peak level: line")
    if not re.search(r"^\s+True peak level:\s+-?[\d.]+ dBFS", log, re.M):
        fail("reporting: no True peak level: line")

    # R128 loudness must be ours and must not collide with libavfilter's own
    # "Integrated loudness:" / "Loudness range:" headings.
    for pat, what in ((r"^\s+Integrated loudness \(R128\):\s+-?[\d.]+ LUFS", "integrated"),
                      (r"^\s+Loudness range \(R128\):\s+[\d.]+ LU \(-?[\d.]+ to -?[\d.]+ LUFS\)", "range")):
        if not re.search(pat, log, re.M):
            fail(f"reporting: no fork-owned R128 {what} line")
    if re.search(r"^\s{4}Integrated loudness:", log, re.M):
        fail("reporting: unqualified 'Integrated loudness:' collides with libavfilter's")

    m = re.search(r"^Encoder:\s+libavformat (\d+)\.(\d+)\.(\d+)", log, re.M)
    if not m:
        fail("reporting: no Encoder: line")
    elif FFPROBE:
        vendor = probe(WORK / "out_rep" / "1.flac", "-show_entries",
                       "format_tags=encoder")
        want = "Lavf" + ".".join(m.groups())
        if vendor != want:
            fail(f"reporting: Encoder: says {want!r}, FLAC vendor string says {vendor!r}")

    # .39 (round 46): the libraries that read the disc, as loaded. Checked
    # against the libraries themselves, read here through ctypes, not against
    # what cyanrip was built with or what this test expects.
    m = re.search(r"^Read libraries: libcdio (.+); libcdio-paranoia (.+)$", log, re.M)
    if not m:
        fail("reporting: no 'Read libraries:' line below 'Encoder:'")
    else:
        import ctypes, ctypes.util
        try:
            cdio = ctypes.CDLL(ctypes.util.find_library("cdio"))
            par = ctypes.CDLL(ctypes.util.find_library("cdio_paranoia"))
            par.cdio_paranoia_version.restype = ctypes.c_char_p
            want = (ctypes.c_char_p.in_dll(cdio, "cdio_version_string").value.decode(),
                    par.cdio_paranoia_version().decode())
        except (OSError, TypeError, AttributeError, ValueError) as e:
            print(f"UNPROBED: reporting: the libraries could not be loaded here to "
                  f"compare 'Read libraries:' with ({e})")
        else:
            if m.groups() != want:
                fail(f"reporting: 'Read libraries:' says {m.groups()}, the loaded "
                     f"libraries say {want}")
        lines = log.splitlines()
        enc = next((i for i, l in enumerate(lines) if l.startswith("Encoder:")), None)
        if enc is None or not lines[enc + 1].startswith("Read libraries: "):
            fail("reporting: 'Read libraries:' is not the line after 'Encoder:'")


def sc_metadata():
    """The artist / album_artist gap-fill, and the case where it must NOT fire.

    cyanrip fills whichever of the two is missing from the other, so a caller
    naming only one gets both. That is convenient and it is also the only place
    in the program where **one metadata field is written from another**, which
    makes the guard on it worth pinning: get it wrong and a tag is silently
    replaced by a different tag, in the files and in the log, for every track.

    Found by a mutation sweep of src/cyanrip_main.c: `album_artist && !artist`
    at :2175 mutated to `||` and survived the whole suite. The three cases the
    suite already exercised cannot tell the two apart -- with exactly one of
    them set, and with neither, both spellings do the same thing. **The input
    that separates them is both set and DIFFERENT**, which is every
    compilation, and no scenario had ever passed it.
    """
    # One set, the other filled in from it. Both directions.
    for given, other in (("artist", "album_artist"),
                         ("album_artist", "artist")):
        rip(f"meta_{given}", "basic.cue", "-a", f"{given}=Only This")
        log = (WORK / f"out_meta_{given}" / "log.log").read_text(encoding="utf-8")
        for field in (given, other):
            if not re.search(rf"^    {field.upper()}:\s+Only This$", log, re.M):
                fail(f"metadata: -a {given}=Only This did not leave {field} as "
                     f"'Only This'; the gap-fill is the documented behaviour")

    # BOTH SET AND DIFFERENT: neither may be overwritten by the other. This is
    # the compilation case -- an album by "Various Artists" whose disc-level
    # artist is somebody specific -- and it is the one the mutant breaks.
    rip("meta_both", "basic.cue",
        "-a", "artist=Disc Artist:album_artist=Various Artists")
    log = (WORK / "out_meta_both" / "log.log").read_text(encoding="utf-8")
    for field, want in (("artist", "Disc Artist"),
                        ("album_artist", "Various Artists")):
        got = re.findall(rf"^    {field.upper()}:\s+(.*)$", log, re.M)
        if not got:
            fail(f"metadata: no {field}: line at all with both set")
        elif any(g.strip() != want for g in got):
            fail(f"metadata: {field} came out {got!r} with both set, wanted "
                 f"every one to be {want!r}. One tag has been overwritten by "
                 f"the other, which is silent and affects every track")


def sc_paranoia():
    # Every other scenario passes -P 0 through rip(), so until this existed the
    # suite had never once run an image at the DEFAULT paranoia level -- and at
    # that level upstream's cachemodel override returned one correct sector
    # followed by silence, with "Ripping errors: 0". 99.7% of samples zeroed,
    # and nothing in the suite, the logs or the checksums said so.
    #
    # Asserts against the source image rather than against another rip: two
    # builds with the same defect agree with each other perfectly.
    for img, name in (("basic.cue", "basic"), ("cdda.nrg", "nrg")):
        ec, _ = crip("-d", WORK / img, "-N", "-A", "-U", "-s", "0", "-P", "0",
                     "-o", "pcm", "-D", WORK / f"par_{name}_off", "-F", "{track}")
        if ec != 0:
            fail(f"paranoia: {img} -P 0 exited {ec}")
            continue
        ec, dlog = crip("-d", WORK / img, "-N", "-A", "-U", "-s", "0",
                        "-o", "pcm", "-D", WORK / f"par_{name}_on", "-F", "{track}")
        if ec != 0:
            fail(f"paranoia: {img} default exited {ec}")
            continue

        # THE PARENTHETICAL IS THE CLAIM, and nothing asserted it until now.
        # sc_reporting only asks for `^Cache model:\s+\S`, which all four
        # wordings satisfy -- and every scenario that reaches it goes through
        # rip(), which passes -P 0, so the only arm any artifact has ever shown
        # is "not in use (paranoia disabled)". The three sector-count arms,
        # including the two added to stop a log reading "(drive cache size not
        # probed)" beside a completed probe, were guarded by nothing at all.
        # This is the one place in the suite that runs an image at the DEFAULT
        # paranoia level, so it is the only place the image arm can be reached.
        m = re.search(r"^Cache model:    (\d+) (sectors?) "
                      r"\(disc image, no drive cache\)$", dlog, re.M)
        if not m:
            got = [l for l in dlog.splitlines() if l.startswith("Cache model:")]
            fail(f"paranoia: {img} at default paranoia reported {got!r}. An "
                 "image driver has no drive cache and the line must say which "
                 "of the four things it is")
        else:
            # THE PLURAL IS TIED TO THE NUMBER, not written as `sectors?`. The
            # permissive spelling was the first version of this check and it
            # killed none of the three `sectors == 1 ? "" : "s"` mutants -- a
            # pattern matching both branches asserts nothing about either.
            #
            # ONLY THE IMAGE ARM IS REACHABLE HERE, which is a property of the
            # environment and not a gap: print_cache_model() is static and its
            # other two arms need cdio_get_driver_id() to name a real drive. A
            # 2026-08-26 rig log carries the third correctly -- `1200 sectors
            # (drive cache size not probed)` -- but a frozen artifact is not a
            # test; it can only ever pass. Recorded so a later sweep reads this
            # rather than re-chasing them.
            n, word = int(m.group(1)), m.group(2)
            want = "sector" if n == 1 else "sectors"
            if word != want:
                fail(f"paranoia: {img} reported {n} {word!r}, wanted {want!r}")
        for wrong in ("(drive cache size not probed)",
                      "(drive cache probed separately, see \"Cache probe:\")",
                      "not in use (paranoia disabled)"):
            if wrong in dlog:
                fail(f"paranoia: {img} at default paranoia claimed {wrong!r}, "
                     "which is a claim about a drive this run never had")

        off = (WORK / f"par_{name}_off" / "1.pcm").read_bytes()
        on = (WORK / f"par_{name}_on" / "1.pcm").read_bytes()

        # Paranoia must not alter a deterministic image at all.
        if on != off:
            nz_on = sum(1 for b in on if b)
            fail(f"paranoia: {img} default-level audio differs from -P 0 "
                 f"({100.0 * nz_on / max(len(on), 1):.1f}% of bytes non-zero) -- "
                 "cachemodel too small for paranoia's overlap logic")

        # And the result must not be mostly silence, which is how the defect
        # presented. A check that only compared two rips would pass on two
        # equally-silent ones.
        if len(on) and (sum(1 for b in on if b) / len(on)) < 0.5:
            fail(f"paranoia: {img} default-level output is mostly silence")

    # --- what the two `Paranoia status counts:` blocks each cover ----------
    #
    # Two blocks in one log carry the same heading and mean different things,
    # and until Platterpus measured it neither project knew which. Round 5
    # recorded "per-track sums to the disc total" as a verified invariant. It
    # is true only when nothing re-read: the per-track baseline is snapshotted
    # AFTER `repeat_ripping:`, so a -Z re-read resets it and the per-track
    # figure describes the LAST pass, while the disc counters are global and
    # sum every pass.
    #
    # THE FIXTURE CANNOT PROVE THIS ON ITS OWN, which is the point. Both prior
    # verifications ran on artifacts where every track reported `not attempted`
    # -- the one condition that forces the sum arithmetically -- so they could
    # not have failed. This rips the SAME image twice, once single-pass and
    # once with -Z, and asserts the two rips disagree in exactly the way the
    # re-read count predicts. A check that only ever saw one of them would be
    # satisfied by either reading.
    def counts(path):
        text = Path(path).read_text(encoding="utf-8")
        per = [int(m) for m in
               re.findall(r"^    READ:          (\d+)$", text, re.M)]
        disc = re.search(r"^  READ:          (\d+)$", text, re.M)
        return per, (int(disc.group(1)) if disc else None)

    single = WORK / "par_scope_single"
    ec, _ = crip("-d", WORK / "pregap.cue", "-N", "-A", "-Q", "-s", "0",
                 "-P", "0", "-o", "flac", "-D", single, "-F", "{track}",
                 "-L", "log", "-M", "sheet")
    if ec != 0:
        fail(f"paranoia/scope: the single-pass rip exited {ec}")
        return
    per1, disc1 = counts(single / "log.log")

    multi = WORK / "par_scope_multi"
    ec, _ = crip("-d", WORK / "pregap.cue", "-N", "-A", "-Q", "-s", "0",
                 "-P", "0", "-o", "flac", "-D", multi, "-F", "{track}",
                 "-L", "log", "-M", "sheet", "-Z", "2")
    if ec != 0:
        fail(f"paranoia/scope: the -Z rip exited {ec}")
        return
    per2, disc2 = counts(multi / "log.log")
    mtext = (multi / "log.log").read_text(encoding="utf-8")

    if not per1 or disc1 is None or not per2 or disc2 is None:
        fail(f"paranoia/scope: could not read the counters "
             f"(single {per1}/{disc1}, -Z {per2}/{disc2})")
        return
    if disc1 == 0 or disc2 == 0:
        fail("paranoia/scope: a READ count of zero cannot discriminate")
        return

    # Single pass: the round-5 invariant, and it must still hold.
    if sum(per1) != disc1:
        fail(f"paranoia/scope: on a single-pass rip the per-track counts "
             f"{per1} sum to {sum(per1)} and the disc total is {disc1}. With "
             f"no re-reads these must agree")

    # -Z: they must NOT agree, and the ratio must be the read count. This is
    # the half that was never exercised.
    reads = re.findall(r"^  Secure re-read:  converged after (\d+) reads$",
                       mtext, re.M)
    if len(set(reads)) != 1:
        fail(f"paranoia/scope: the -Z rip reports read counts {reads}; this "
             f"assertion needs them uniform")
    elif sum(per2) * int(reads[0]) != disc2:
        fail(f"paranoia/scope: per-track {per2} sums to {sum(per2)} over "
             f"{reads[0]} reads, which predicts a disc total of "
             f"{sum(per2) * int(reads[0])}, and the log says {disc2}")

    # And the log must SAY so, on the rip where it is true and not on the one
    # where it is not.
    want = f"    Scope:         the last of {reads[0] if reads else '?'} reads"
    if want not in mtext:
        fail(f"paranoia/scope: the -Z log does not carry {want!r} -- two "
             f"blocks share a heading and mean different things, and nothing "
             f"in the artifact says which")
    if "Scope:" in (single / "log.log").read_text(encoding="utf-8"):
        fail("paranoia/scope: a single-pass rip printed a Scope: line. It is "
             "additive on purpose -- a rip with no re-reads must be "
             "byte-identical to before this existed")


def sc_early_log():
    # Everything cyanrip says before the logfile exists is replayed into it.
    # Without that, a diagnostic's fate depended on *when* it fired: the drive
    # open, the MusicBrainz lookup and the AccurateRip lookup all report before
    # cyanrip_log_init(), so a consumer that archives the log and not the
    # terminal lost them, and an aborted rip could read as a quiet success.
    rip("early", "basic.cue")
    log = (WORK / "out_early" / "log.log").read_text(encoding="utf-8")
    lines = log.splitlines()

    # The banner is contractually the first line -- the only reliable answer to
    # "is this the fork?". The first version of the replay flushed at log-open
    # and pushed the banner to line 8. This is that regression, pinned.
    if not re.match(r"^cyanrip \S+ \(platterpus-fork-g", lines[0]):
        fail(f"early_log: first log line is not the version banner: {lines[0]!r}")

    for marker in ("--- output before this log was opened ---",
                   "--- end of pre-log output ---"):
        if marker not in log:
            fail(f"early_log: {marker!r} missing from the log")

    # Assert against an independent artifact: lines the binary prints before
    # the log opens, which are therefore in the log only via the replay. Each
    # is checked to have been printed at all first, so a probe that stops
    # firing fails loudly instead of passing by absence.
    stdout = (WORK / "early.log").read_text(encoding="utf-8")
    for probe_line in ("Checking", "Opening drive..."):
        if probe_line not in stdout:
            fail(f"early_log: {probe_line!r} not printed at all -- probe is stale")
        elif probe_line not in log:
            fail(f"early_log: {probe_line!r} reached stdout but not the log")

    # A RUN THAT FAILS AFTER THE LOG OPENS AND BEFORE THE HEADER. Found by the
    # black-box sweep once each probe got its own sandbox, round 27: an invalid
    # -M scheme fails in cyanrip_cue_init(), after cyanrip_log_init() has
    # opened the log and before cyanrip_log_start_report() writes the banner,
    # so the log began with the error, carried no banner, no Handshake: line
    # and no pre-log replay, and went on to a full footer. The shared sandbox
    # had hidden it: an earlier probe's log.log was already there, so this one
    # was never new and never checked.
    #
    # THE PROVOCATION MOVED IN THE UPSTREAM SYNC OF 2026-10-12. Upstream's
    # b40c1f0 checks every naming scheme before anything is opened, so an
    # invalid -M is now refused with no log at all, which is asserted first.
    # The state this probe is about is still reachable, and one step later: a
    # directory where the CUE sheet goes fails the same cyanrip_cue_init(),
    # after the log has opened.
    ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-o", "flac", "-D", WORK / "out_early_scheme",
                   "-L", "log", "-M", "{album")
    if ec == 0:
        fail("early_log/scheme: an invalid -M scheme exited 0")
    if (WORK / "out_early_scheme" / "log.log").exists():
        fail("early_log/scheme: an invalid -M scheme wrote a log; it is "
             "checked before anything is opened")
    if not re.search(r"^Invalid scheme syntax", out, re.M):
        fail("early_log/scheme: the refusal printed no diagnosable line at "
             "column 0")

    (WORK / "out_early_fail" / "sheet.cue").mkdir(parents=True)
    ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-o", "flac", "-D", WORK / "out_early_fail",
                   "-L", "log", "-M", "sheet")
    flog = WORK / "out_early_fail" / "log.log"
    if ec == 0:
        fail("early_log/fail: a CUE path that is a directory exited 0 -- "
             "probe is stale")
    elif not flog.exists():
        fail("early_log/fail: no log was written -- probe is stale")
    else:
        fl = flog.read_text(encoding="utf-8").splitlines()
        if not fl or not re.match(r"^cyanrip \S+ \(platterpus-fork-g", fl[0]):
            fail(f"early_log/fail: first log line is not the version banner: "
                 f"{(fl[0] if fl else '')!r}")
        if not any(l.startswith("Handshake:") for l in fl[:6]):
            fail("early_log/fail: no Handshake: line in the log's header")
        if not any(l.startswith("Couldn't open path") for l in fl):
            fail("early_log/fail: the failure itself is not in the log")
        if "--- output before this log was opened ---" not in fl:
            fail("early_log/fail: the pre-log replay never reached the log")

    # A real diagnostic, not just progress chatter. Cover-art lookup reports
    # its own refusal before the log opens; -N makes it deterministic and
    # offline (no release ID to search with), so this exercises the case the
    # buffer exists for without depending on a network round trip.
    # (rip() always passes -U, so this one is spelled out without it.)
    _, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-s", "0", "-P", "0",
                  "-o", "flac", "-D", WORK / "out_earlydiag", "-F", "{track}",
                  "-L", "log")
    diag = "Cover art not looked up: no MusicBrainz release ID."
    if diag not in out:
        fail(f"early_log: {diag!r} not printed at all -- probe is stale")
    elif diag not in (WORK / "out_earlydiag" / "log.log").read_text(encoding="utf-8"):
        fail(f"early_log: {diag!r} reached stdout but not the log")

    # The block must sit inside the log, not be appended after the checksum --
    # --verify-log rejects trailing content, so a replay written at the end
    # would make every log from this build fail its own verification.
    if crip("--verify-log", WORK / "out_early" / "log.log")[0] != 0:
        fail("early_log: a log containing the replay block fails --verify-log")


def sc_cdtext_isrc_checked():
    """A CD-TEXT ISRC REACHES THE FILES ONLY IF ISO 3901 ALLOWS IT.

    The review of 2026-11-16's audit candidates (US-2): a CD-TEXT ISRC pack is
    free text, and `not an isrc` reached the FLAC tag and the CUE sheet's ISRC
    line unchecked, where the disc's own code is checked. A `.toc` puts an
    ISRC inside CD_TEXT into the TOC's ISRC, so the route is a CUE sheet's
    CDTEXTFILE, built here as ISRC packs (0x8E) and their size packs (0x8F).

    AND THE DISC'S OWN CODE OUTRANKS IT, since .35 (US-2, our round 41 lap 3
    S22, Platterpus's lap 4 S14). CD-TEXT filled the ISRC first and the
    disc's was taken only into a gap, unless --prefer-disc-isrc, so a
    CD-TEXT code beat the checked one. The second rip gives track 1 a disc
    ISRC too, through the image shim, under which libcdio returns a cue
    sheet's ISRC line as the disc's: the file must carry the disc's, and
    track 2, whose disc gave none, still nothing, since its CD-TEXT code is
    not an ISO 3901 code.
    """
    def pack(kind, track, seq, pos, text):
        return bytes([kind, track, seq, pos & 0x0F]) + text.ljust(12, b"\0") + b"\0\0"
    codes = ["USABC2600001", "not an isrc"]
    stream = b"\0" + b"".join(c.encode("latin-1") + b"\0" for c in codes)
    where, track, pos = [], 0, 0
    for b in stream:
        where.append((track, pos))
        pos += 1
        if b == 0:
            track, pos = track + 1, 0
    packs, seq = [pack(0x80, 0, 0, 0, b"Disc\0T1\0T2\0\0")], 1
    for i in range(0, len(stream), 12):
        packs.append(pack(0x8E, where[i][0], seq, min(where[i][1], 15), stream[i:i + 12]))
        seq += 1
    counts = [1] + [0] * 13 + [len(packs) - 1, 3]
    sizes = (bytes([0, 1, len(codes), 0]) + bytes(counts[0:8]),
             bytes(counts[8:16]) + bytes([len(packs) + 2, 0, 0, 0]),
             bytes(4) + bytes([0x09]) + bytes(7))
    for i, s in enumerate(sizes):
        packs.append(pack(0x8F, i, seq, 0, s))
        seq += 1
    (WORK / "cdtisrc.cdt").write_bytes(b"".join(packs))
    shutil.copy(FIX / "cdda.bin", WORK / "cdtisrc.bin")
    (WORK / "cdtisrc.cue").write_text(
        'CDTEXTFILE "cdtisrc.cdt"\nFILE "cdtisrc.bin" BINARY\n'
        "  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n"
        "  TRACK 02 AUDIO\n    INDEX 01 00:04:00\n", encoding="utf-8")
    out = WORK / "out_cdtisrc"
    shutil.rmtree(out, ignore_errors=True)
    ec, text = crip("-d", WORK / "cdtisrc.cue", "-N", "-A", "-U", "-s", "0",
                    "-D", out, "-F", "{track}", "-L", "log")
    if ec != 0:
        fail(f"cdtext_isrc_checked: exit {ec}")
        return
    if "not an isrc" not in text:
        fail("cdtext_isrc_checked: the log never shows track 2's CD-TEXT ISRC, "
             "so the CD-TEXT file was not read and the run proves nothing")
    # A CDTEXTFILE is binary CD-TEXT, whose language libcdio reads: its size
    # packs above declare English (0x09), and the log keeps it.
    if "CD-TEXT:        present (English, " not in text:
        fail("cdtext_isrc_checked: a CDTEXTFILE's declared language is not "
             "reported; only a .toc's and inline CD-TEXT's are unknown")
    tags = {n: probe(out / f"{n}.flac", "-show_entries", "format_tags=ISRC")
            for n in (1, 2)}
    if tags != {1: "USABC2600001", 2: ""}:
        fail(f"cdtext_isrc_checked: the files' ISRC tags are {tags}; want "
             f"track 1's code and none for track 2")
    cue = next(out.glob("*.cue"), None)
    isrcs = re.findall(r"^\s*ISRC (.*)$", cue.read_text(encoding="utf-8"), re.M) if cue else None
    if isrcs != ["USABC2600001"]:
        fail(f"cdtext_isrc_checked: the CUE sheet's ISRC lines are {isrcs}; "
             f"want track 1's alone")

    needs_preload_shim("cdtext_isrc_checked")
    shim = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"cdtext_isrc_checked: the image shim was not built or not "
             f"passed ({shim!r})")
        return
    disc_code = "GBAYE0601498"
    shutil.copy(WORK / "cdtisrc.cdt", WORK / "cdtdisc.cdt")
    shutil.copy(FIX / "cdda.bin", WORK / "cdtdisc.bin")
    (WORK / "cdtdisc.cue").write_text(
        'CDTEXTFILE "cdtdisc.cdt"\nFILE "cdtdisc.bin" BINARY\n'
        f"  TRACK 01 AUDIO\n    ISRC {disc_code}\n    INDEX 01 00:00:00\n"
        "  TRACK 02 AUDIO\n    INDEX 01 00:04:00\n", encoding="utf-8")
    marker = WORK / "cdtdisc.added"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_IMAGE_CAP_OUT=str(marker),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    out = WORK / "out_cdtdisc"
    shutil.rmtree(out, ignore_errors=True)
    ec, text = crip("-d", WORK / "cdtdisc.cue", "-N", "-A", "-U", "-s", "0",
                    "-D", out, "-F", "{track}", "-L", "log", env=env)
    if not marker.exists():
        fail("cdtext_isrc_checked: the shim never ran, so the disc gave no "
             "ISRC and the second rip proves nothing")
        return
    if ec != 0 or "USABC2600001" not in text or f"Disc ISRC:     {disc_code}" not in text:
        fail(f"cdtext_isrc_checked: the second rip exited {ec}, or its log "
             f"does not show both track 1's CD-TEXT code and the disc's")
        return
    tags = {n: probe(out / f"{n}.flac", "-show_entries", "format_tags=ISRC")
            for n in (1, 2)}
    if tags != {1: disc_code, 2: ""}:
        fail(f"cdtext_isrc_checked: with a disc code the files' ISRC tags are "
             f"{tags}; want the disc's {disc_code} for track 1, over CD-TEXT's "
             f"USABC2600001, and none for track 2")


def sc_image_pregap_inside_track():
    """AN IMAGE'S PREGAP OUTSIDE ITS OWN TRACK IS REFUSED, since .35.

    An INDEX 00 after its INDEX 01 logged `Pregap length: -75 frames`, and
    one before the previous track's start left track 1 empty at exit 0 under
    `-p 2=merge` (US-2). Such a sheet describes no disc, so it is refused as
    an unordered TOC is, with exit 74 and a line naming the track and both
    positions, as Platterpus's lap 4 S16 answered our lap 3 S24. The cue's
    MM:SS:FF is LSN 75 per second, so the positions below are the sheet's.
    `pregap.cue`, whose pregaps are where they belong, still rips.
    """
    cases = (
        ("pregap_after", ("00:00:00", None), ("00:02:00", "00:03:00"),
         "Invalid pregap: track 2's pregap starts at LSN 225, after the track "
         "itself at LSN 150!"),
        ("pregap_before", ("00:02:00", None), ("00:03:00", "00:01:00"),
         "Invalid pregap: track 2's pregap starts at LSN 75, not after track 1 "
         "at LSN 150!"),
    )
    for name, (one, _), (two, two_pregap), line in cases:
        shutil.copy(FIX / "cdda.bin", WORK / f"{name}.bin")
        (WORK / f"{name}.cue").write_text(
            f'FILE "{name}.bin" BINARY\n'
            f"  TRACK 01 AUDIO\n    INDEX 01 {one}\n"
            f"  TRACK 02 AUDIO\n    INDEX 00 {two_pregap}\n    INDEX 01 {two}\n",
            encoding="utf-8")
        out = WORK / f"out_{name}"
        shutil.rmtree(out, ignore_errors=True)
        ec, text = crip("-d", WORK / f"{name}.cue", "-N", "-A", "-U", "-s", "0",
                        "-D", out, "-F", "{track}", "-L", "log")
        tracks = sorted(p.name for p in out.glob("*.flac")) if out.is_dir() else []
        if ec != 74 or line not in text.splitlines() or tracks:
            fail(f"image_pregap_inside_track: {name}: exit {ec}, tracks "
                 f"{tracks}, and the output "
                 f"{'carries' if line in text.splitlines() else 'lacks'} "
                 f"{line!r}; want 74, that line and no track")

    shutil.copy(FIX / "pregap.cue", WORK / "pregap_ok.cue")
    shutil.copy(FIX / "cdda.bin", WORK / "pregap_ok.bin")
    ec, text = crip("-d", WORK / "pregap_ok.cue", "-N", "-A", "-U", "-s", "0",
                    "-I")
    if ec != 0 or "Invalid pregap" in text:
        fail(f"image_pregap_inside_track: pregap.cue, whose pregaps are in "
             f"place, exited {ec} or was refused")


def sc_session_gap_assumed():
    """A CD-EXTRA CUT MADE WITHOUT AN ANSWER SAYS SO, since .35.

    When the disc's last track is data and the TOC gives it no pregap, the
    11400-frame session gap comes off the last audio track unless the
    last-session query says the disc is single-session. A query that failed
    took the cut with no line saying why; libcdio's macOS, FreeBSD and AIX
    drivers never answer it, and no image driver does. As Platterpus's lap 4
    S17 answered our lap 3 S25, the cut is kept and the track block says
    `Session gap: not determined (...)`, directly under `End LSN:`.

    Three runs of one image, track 1 audio to LSN 13499 and track 2 data:
    no answer, the line; the image shim answering a second session at track
    2, the cut and no line; the shim answering one session, no cut. The
    image is zeroes, and -I reads none of it.
    """
    d = WORK / "session_gap"
    d.mkdir(exist_ok=True)
    with open(d / "sg.bin", "wb") as f:
        f.truncate(13800 * 2352)
    (d / "sg.cue").write_text(
        'FILE "sg.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n'
        "  TRACK 02 MODE1/2352\n    INDEX 01 03:00:00\n", encoding="utf-8")
    cut = "    End LSN:     13499 (less 11400 frame CD-Extra session gap, read to: 2099)"
    said = ("    Session gap: not determined (the last-session query failed; "
            "11400 frames cut by assumption)")

    def block(env=None, label="plain"):
        ec, out = crip("-d", d / "sg.cue", "-N", "-A", "-U", "-I", "-s", "0",
                       cwd=d, env=env)
        (d / f"{label}.stdout").write_text(out, encoding="utf-8")
        if ec != 0:
            fail(f"session_gap_assumed: {label}: exit {ec}")
        return out.splitlines()

    lines = block()
    if cut not in lines or said not in lines or \
            lines.index(said) != lines.index(cut) + 1:
        fail("session_gap_assumed: with no answer, the cut and the line saying "
             "it was assumed are not both there, the line directly under it")

    needs_preload_shim("session_gap_assumed")
    shim = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"session_gap_assumed: the image shim was not built or not "
             f"passed ({shim!r})")
        return
    base = dict(os.environ, LD_PRELOAD=shim,
                ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                + ":verify_asan_link_order=0")
    lines = block(dict(base, CRIP_LAST_SESSION="13500"), "second_session")
    if cut not in lines or any(l.startswith("    Session gap:") for l in lines):
        fail("session_gap_assumed: with a second session answered, want the "
             "cut and no `Session gap:` line")
    lines = block(dict(base, CRIP_LAST_SESSION="0"), "one_session")
    if any("CD-Extra session gap" in l or l.startswith("    Session gap:")
           for l in lines):
        fail("session_gap_assumed: with one session answered, want no cut "
             "and no `Session gap:` line; the shim may not have answered")


def sc_album_folder_mode():
    """THE FOLDERS A RIP MAKES FOLLOW THE UMASK, since .35.

    Every directory of a rip's path was made 0700, upstream's mode, so under
    the usual umask of 022 an album folder was private and a media server
    running as another user could not read it (the UX review of 2026-11-17,
    F25). Each folder of a nested -D is checked under 022, where it must be
    0755, and under 077, where it must still be 0700: the umask decides.
    """
    if os.name != "posix":
        skip("album_folder_mode: folder modes are POSIX's")
    for umask, want in ((0o022, 0o755), (0o077, 0o700)):
        out = WORK / f"folder_mode_{umask:03o}"
        shutil.rmtree(out, ignore_errors=True)
        old = os.umask(umask)
        try:
            ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                            "-o", "wav", "-D", out / "artist" / "album",
                            "-F", "{track}", "-L", "log")
        finally:
            os.umask(old)
        if ec != 0:
            fail(f"album_folder_mode: umask {umask:03o}: exit {ec}")
            continue
        for d in (out, out / "artist", out / "artist" / "album"):
            mode = d.stat().st_mode & 0o777 if d.is_dir() else None
            if mode != want:
                fail(f"album_folder_mode: umask {umask:03o}: {d.name} is "
                     f"{oct(mode) if mode is not None else 'missing'}, "
                     f"want {oct(want)}")


def sc_rip_index_checked_first():
    """AN -l INDEX THE DISC LACKS IS REFUSED BEFORE THE HEADER, since .35.

    `-l 9` on a two-track disc printed the disc header, some 44 lines, then
    `Invalid rip index 9, list has 2 tracks!`, and a rip left a log and a CUE
    sheet behind for nothing (the UX review of 2026-11-17, F17). It is now
    refused before the log opens, with the same line and exit 64: under -I
    and a rip, the line comes before `DiscID:`, and the rip writes no file.
    -J ignores -l, as before, and a valid -l still rips.
    """
    for label, extra in (("info", ["-I"]), ("rip", ["-s", "0"])):
        out = WORK / f"out_rip_index_{label}"
        shutil.rmtree(out, ignore_errors=True)
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-l", "9",
                        "-D", out, *extra)
        lines = text.splitlines()
        line = "Invalid rip index 9, list has 2 tracks!"
        disc = next((i for i, l in enumerate(lines) if l.startswith("DiscID:")), None)
        if ec != 64 or line not in lines:
            fail(f"rip_index_checked_first: {label}: exit {ec}, refusal "
                 f"{'printed' if line in lines else 'missing'}; want 64 and it")
        elif disc is not None and disc < lines.index(line):
            fail(f"rip_index_checked_first: {label}: the refusal is on line "
                 f"{lines.index(line) + 1}, after the header's DiscID: on "
                 f"line {disc + 1}")
        files = sorted(p.name for p in out.rglob("*") if p.is_file()) if out.is_dir() else []
        if files:
            fail(f"rip_index_checked_first: {label}: the refusal left {files}")
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-J", "-l", "9",
                 "-D", WORK / "out_rip_index_cue")
    if ec != 0:
        fail(f"rip_index_checked_first: -J ignores -l, and exited {ec}")


def _cue_track_flags(cue):
    """Each TRACK of a cue sheet, in order, and whether FLAGS PRE follows it
    before the next: the fixture's own declaration of its TOC flags."""
    flags = []
    for line in cue.read_text(encoding="utf-8").splitlines():
        words = line.split()
        if words[:1] == ["TRACK"]:
            flags.append(False)
        elif words[:1] == ["FLAGS"] and flags:
            flags[-1] = "PRE" in words[1:]
    return flags


def sc_preemphasis_on_images():
    """THE PRE-EMPHASIS FORMS AN IMAGE CAN REACH, .36's WORDS (R43-2).

    Our round 43 lap 1 S14, which Platterpus's lap 2 S7 accepted: the
    sub-code's flag is read on every track, and the line says both. An image
    has no sub-code, so every track of one reads `(TOC; subcode not read)`,
    and the TOC's half comes from the cue sheet's FLAGS PRE, read here from
    the fixture rather than from anything cyanrip printed. Each form is taken
    at its track's position, with the suffix the run asked for: the default
    de-emphasises a flagged track, -W does not, and -E forces it on one that
    is not flagged. The record's `preemphasis` says `toc` or `none` beside
    it. The four forms that need the sub-code read, `both` among them, are
    built in tests/logrender.c and tests/diagrecord.c; a drive's read of it
    was HW-23, closed on 2026-12-04 as not testable here, since no disc in
    our owner's census of that day is pre-emphasised.
    """
    for img, extra, applied, forced in (("preemph.cue", [], True, False),
                                        ("preemph.cue", ["-W"], False, False),
                                        ("basic.cue", [], False, False),
                                        ("basic.cue", ["-E"], True, True),
                                        ("cdda.nrg", [], False, False)):
        name = f"pe_{img.split('.')[0]}_{''.join(extra).strip('-') or 'def'}"
        if img.endswith(".cue"):
            flags = _cue_track_flags(WORK / img)
        else:
            flags = [False, False]   # gen_fixtures.py's NRG carries no flag
        rec = WORK / f"{name}.json"
        rip(name, img, "--diagnostics", rec, *extra)
        text = (WORK / f"out_{name}" / "log.log").read_text(encoding="utf-8")
        got = re.findall(r"^  Preemphasis:   (.*)$", text, re.M)
        want = []
        for pre in flags:
            v = ("present (TOC; subcode not read)" if pre
                 else "none detected (TOC; subcode not read)")
            if pre and applied:
                v += " (deemphasis applied)"
            elif not pre and forced:
                v += " (deemphasis forced)"
            want.append(v)
        if not any(flags) and img == "preemph.cue":
            fail("preemphasis_on_images: preemph.cue flags no track, so "
                 "nothing here reaches a present form")
        if got != want:
            fail(f"preemphasis_on_images: {img} {extra}: the track blocks' "
                 f"lines are {got}, want {want}")
        try:
            states = json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"]
        except Exception as exc:
            fail(f"preemphasis_on_images: {img} {extra}: no record: {exc}")
            continue
        vals = [s["preemphasis"] for s in states]
        if vals != ["toc" if pre else "none" for pre in flags]:
            fail(f"preemphasis_on_images: {img} {extra}: the record's "
                 f"preemphasis is {vals} for TOC flags {flags}")


def _pcm_peak(data, lo, hi):
    """max |sample| / 32768 of the s16le bytes data[lo:hi], bytes outside
    data counting as silence, as a rip writes the samples a read offset
    reaches before LSN 0"""
    lo, hi = max(lo, 0), min(hi, len(data))
    if hi <= lo:
        return 0.0
    return max(abs(x) for x in struct.unpack(f"<{(hi - lo) // 2}h", data[lo:hi])) / 32768


def _pregap_peak_line(amp):
    db = 20 * math.log10(amp) if amp > 0 else float("-inf")
    return "    Pregap sample peak: %.1f%% (%.1f dBFS), not ripped" % (100 * amp, db)


def _track_block(text, num):
    m = re.search(rf"^Track {num} read.*?(?=^Track \d+ read|\Z)", text, re.M | re.S)
    return m.group(0) if m else ""


def sc_pregap_sample_peak():
    """THE SPAN BEFORE TRACK 1, MEASURED AND NOT RIPPED, since .36 (US-21).

    Our round 36 lap 1 S17's wording, put for .36 in our round 43 lap 1 S60
    and accepted in Platterpus's lap 2 S11: in a rip whose track 1 starts
    after LSN 0, track 1's block carries the sample peak of LSN 0 to its
    start, read with the tracks' read offset, and no other block does. Every
    expected value is computed here from the image's bytes:
      * pregap.cue, whose track 1 starts at 00:02:00 over cdda.bin's music;
      * a built image whose span is a quiet tone with a louder last 667
        samples, before the same music, ripped at -s 0, +667 and -667, so
        each offset gives a different peak and one applied the wrong way, or
        not at all, gives another's;
      * the same image with a span of digital silence: `-inf dBFS`.
    And no line where the span is ripped (`-p 1=merge`, `-p 1=track`) or
    where track 1 starts at LSN 0 (basic.cue). At -s 0 the built image's
    track must rip as its source bytes, since a synthetic signal can rip
    byte-swapped (docs/KNOWN-ISSUES.md), and the span's peak read the other
    way round must differ, so the check can tell. A drive's read of a span
    was HW-21, closed on 2026-12-04 as not testable here, since no disc in
    our owner's census of that day starts track 1 after LSN 0: no image
    stands in for one.
    """
    fs = 2352
    src = (FIX / "cdda.bin").read_bytes()

    # pregap.cue: track 1's INDEX 01, from the sheet itself
    m = re.search(r"TRACK 01 AUDIO\s+INDEX 00 \S+\s+INDEX 01 (\d+):(\d+):(\d+)",
                  (WORK / "pregap.cue").read_text(encoding="utf-8"))
    start = (int(m.group(1)) * 60 + int(m.group(2))) * 75 + int(m.group(3)) if m else 0
    if not start:
        fail("pregap_sample_peak: pregap.cue's track 1 does not start after "
             "LSN 0, so it cannot show the line")
        return
    rip("psp_def", "pregap.cue")
    text = (WORK / "out_psp_def" / "log.log").read_text(encoding="utf-8")
    want = _pregap_peak_line(_pcm_peak(src, 0, start * fs))
    lines = re.findall(r"^.*Pregap sample peak:.*$", text, re.M)
    if lines != [want] or want not in _track_block(text, 1).splitlines():
        fail(f"pregap_sample_peak: pregap.cue: the log's lines are {lines}, "
             f"want only {want!r}, in track 1's block")

    # No line where there is no span, or where it was ripped
    for name, img, extra in (("psp_basic", "basic.cue", []),
                             ("psp_merge", "pregap.cue", ["-p", "1=merge"]),
                             ("psp_track", "pregap.cue", ["-p", "1=track"])):
        rip(name, img, *extra)
        text = (WORK / f"out_{name}" / "log.log").read_text(encoding="utf-8")
        if "Pregap sample peak:" in text:
            fail(f"pregap_sample_peak: {img} {extra}: a Pregap sample peak: "
                 f"line printed, and the span is "
                 f"{'ripped' if extra else 'empty'}")

    # A built span: a 1 kHz tone at 12.3% for all but its last 667 samples,
    # which are at 40%, then the music of cdda.bin from sector 150 on
    n = 150 * 588
    tone = [int(round((4030 if i < n - 667 else 13107) *
                      math.sin(2 * math.pi * 1000 * i / 44100))) for i in range(n)]
    span = b"".join(struct.pack("<hh", v, v) for v in tone)
    sheet = ('FILE "{0}.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 00 00:00:00\n'
             '    INDEX 01 00:02:00\n')
    for stem, body in (("htoa", span), ("htoa_silent", bytes(len(span)))):
        (WORK / f"{stem}.bin").write_bytes(body + src[150 * fs:])
        (WORK / f"{stem}.cue").write_text(sheet.format(stem), encoding="utf-8")
    image = (WORK / "htoa.bin").read_bytes()

    swapped = bytes(b for i in range(0, 150 * fs, 2) for b in (image[i + 1], image[i]))
    if _pcm_peak(swapped, 0, 150 * fs) == _pcm_peak(image, 0, 150 * fs):
        fail("pregap_sample_peak: the built span peaks the same read either "
             "way round, so this cannot tell a byte-swapped read")
    expected = {}
    for shift in (0, 667, -667):
        expected[shift] = _pcm_peak(image, shift * 4, 150 * fs + shift * 4)
    if len(set(expected.values())) != 3:
        fail(f"pregap_sample_peak: the built span peaks {expected} at -s 0, "
             f"+667 and -667, so it cannot tell the offsets apart")

    for stem, shift in (("htoa", 0), ("htoa", 667), ("htoa", -667),
                        ("htoa_silent", 0)):
        out = WORK / f"out_psp_{stem}_{shift}"
        shutil.rmtree(out, ignore_errors=True)
        ec, _ = crip("-d", WORK / f"{stem}.cue", "-N", "-A", "-U", "-s", str(shift),
                     "-P", "0", "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log")
        text = (out / "log.log").read_text(encoding="utf-8") if (out / "log.log").exists() else ""
        if ec != 0:
            fail(f"pregap_sample_peak: {stem} at -s {shift}: cyanrip exited {ec}")
            continue
        if stem == "htoa" and shift == 0:
            pcm = (out / "1.pcm").read_bytes() if (out / "1.pcm").exists() else b""
            if pcm != image[150 * fs:]:
                fail("pregap_sample_peak: htoa.cue's track 1 did not rip as its "
                     "source bytes, so nothing here is about the audio built")
        body = WORK / f"{stem}.bin"
        want = _pregap_peak_line(_pcm_peak(body.read_bytes(), shift * 4,
                                           150 * fs + shift * 4))
        if stem == "htoa_silent" and not want.endswith("0.0% (-inf dBFS), not ripped"):
            fail(f"pregap_sample_peak: the silent span computes {want!r}")
        lines = re.findall(r"^.*Pregap sample peak:.*$", text, re.M)
        if lines != [want] or want not in _track_block(text, 1).splitlines():
            fail(f"pregap_sample_peak: {stem}.cue at -s {shift}: the log's "
                 f"lines are {lines}, want only {want!r}, in track 1's block")


def sc_pregap_sample_peak_unread():
    """A SPAN THAT DOES NOT READ IS `unknown`, NAMING THE SECTOR (US-21, .36).

    Our round 43 lap 1 S60's second form, which Platterpus's lap 2 S11
    accepted: `    Pregap sample peak: unknown (<reason>)`. tests/badsector.c
    fails every read of pregap.bin's sector 40, inside the span before track
    1 and outside every track. At -P 0, where the rip's own reads would fill
    such a sector with zeros and call it read, the line must say the sector
    did not read, not give a peak; and track 1 itself still reads clean,
    with `Ripping errors: 0`, since the span is not part of the rip.

    And the read is named to the stall watchdog: tests/slowcall.c holds
    cyanrip's first cdio_cddap_read() 12 s, past the watchdog's 10 s, which
    on pregap.cue without -O is the span's read, and the run must name it
    while it waits and when it returns.
    """
    needs_preload_shim("pregap_sample_peak_unread")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    slow = os.environ.get("CYANRIP_SLOWCALL_SHIM")
    if not shim or not Path(shim).exists() or not slow or not Path(slow).exists():
        fail(f"pregap_sample_peak_unread: a shim was not built or not passed "
             f"({shim!r}, {slow!r})")
        return
    bad = 40
    count = WORK / "psp_unread.count"
    out = WORK / "out_psp_unread"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="pregap.bin",
               CRIP_BAD_SECTOR=str(bad), CRIP_BAD_OUT=str(count),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    ec, _ = crip("-d", WORK / "pregap.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log", env=env)
    failed = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
    text = (out / "log.log").read_text(encoding="utf-8") if (out / "log.log").exists() else ""
    if failed < 1:
        fail("pregap_sample_peak_unread: the shim failed no reads, so nothing "
             "here is about a span that does not read")
    else:
        want = f"    Pregap sample peak: unknown (the read of LSN {bad} failed)"
        lines = re.findall(r"^.*Pregap sample peak:.*$", text, re.M)
        if ec != 0 or lines != [want] or want not in _track_block(text, 1).splitlines():
            fail(f"pregap_sample_peak_unread: exit {ec}, the log's lines are "
                 f"{lines}; want 0 and only {want!r}, in track 1's block")
        errs = ripping_errors(text)
        if "Track 1 read with no error reported." not in text.splitlines() or \
                not errs or errs[0] != 0:
            fail(f"pregap_sample_peak_unread: the span's failed read reached "
                 f"the rip: {errs[2] if errs else 'no Ripping errors: line'}")

    marker = WORK / "psp_slow.done"
    marker.unlink(missing_ok=True)
    env = dict(os.environ, LD_PRELOAD=slow, CRIP_SLOW_CALL="cdio_cddap_read",
               CRIP_SLOW_SECS="12", CRIP_SLOW_OUT=str(marker),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    ec, text = crip("-d", WORK / "pregap.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                    "-o", "pcm", "-D", WORK / "out_psp_slow", "-F", "{track}",
                    "-L", "log", env=env)
    if not marker.exists():
        fail("pregap_sample_peak_unread: cdio_cddap_read never slept, so the "
             "run proves nothing")
        return
    what = "the pregap sample peak read for track 1"
    for want in (f"Still waiting: {what} has not returned after 10s",
                 f"{what} returned after 12s"):
        if ec != 0 or want not in text.splitlines():
            got = [ln for ln in text.splitlines()
                   if "waiting" in ln.lower() or "returned after" in ln]
            fail(f"pregap_sample_peak_unread: exit {ec}; no line {want!r}; "
                 f"got {got}")


def sc_toc_starts_increase():
    """A TOC WHOSE STARTS DO NOT INCREASE IS REFUSED, NAMING THE TWO TRACKS.

    The review of 2026-11-16's audit candidates (US-2): a CUE sheet whose
    track 1 started after track 2 ripped with exit 0, `Duration:
    142840:54.21`, an empty track 1 and `Rip completed: yes`, since paranoia
    repairs its own copy of the TOC and nothing read its note. Two equal
    starts gave a track of no length the same way. Each is now refused with
    exit 74 before anything is read, at column 0.
    """
    for name, starts, line in (
            ("toc_late", ("00:04:00", "00:02:00", "00:06:00"),
             "Invalid TOC: track 2 starts at LSN 150, not after track 1 at LSN 300!"),
            ("toc_equal", ("00:00:00", "00:04:00", "00:04:00"),
             "Invalid TOC: track 3 starts at LSN 300, not after track 2 at LSN 300!")):
        shutil.copy(FIX / "cdda.bin", WORK / f"{name}.bin")
        lines = [f'FILE "{name}.bin" BINARY']
        for i, s in enumerate(starts):
            lines += [f"  TRACK {i + 1:02d} AUDIO", f"    INDEX 01 {s}"]
        (WORK / f"{name}.cue").write_text("\n".join(lines) + "\n", encoding="utf-8")
        out = WORK / f"out_{name}"
        shutil.rmtree(out, ignore_errors=True)
        ec, text = crip("-d", WORK / f"{name}.cue", "-N", "-A", "-U", "-s", "0",
                        "-D", out, "-F", "{track}", "-L", "log")
        tracks = sorted(p.name for p in out.glob("*.flac")) if out.is_dir() else []
        if ec != 74 or line not in text.splitlines() or tracks:
            fail(f"toc_starts_increase: {name}: exit {ec}, tracks {tracks}, and the "
                 f"output {'carries' if line in text.splitlines() else 'lacks'} "
                 f"{line!r}; want 74, that line and no track")


def sc_cue_isrc():
    # Every ISRC handed in must come back out in the cue, on a disc WITH
    # pre-gaps. Both halves of that sentence are the test.
    #
    # Platterpus, round 7 lap 29: a rip on pin 9048082 carried 5 of its 14
    # ISRCs, and the missing nine were exactly the nine tracks that got an
    # INDEX 00. cyanrip_cue_track() has two shapes -- with an appended pre-gap
    # and without -- and only the second emitted ISRC. The first forked from
    # the second and did not inherit it.
    #
    # **The branch is upstream's**, verbatim in master since a0de6a0
    # ("Prevent writing duplicate cue file commands when pregap exists"). What
    # the fork changed is reachability: our sub-channel search finds pre-gaps
    # stock leaves as CDIO_INVALID_LSN, so stock never takes the branch on a
    # disc like this one and never loses an ISRC.
    #
    # WHY THIS FIXTURE: pregap.cue's track 2 takes the appended-pre-gap branch.
    # The same assertion on basic.cue passes with the defect present, which is
    # how it survived -- so this scenario is worthless on a gapless disc and
    # the fixture choice is the substance, not an implementation detail.
    codes = {1: "AAAAA0000001", 2: "BBBBB0000002", 3: "CCCCC0000003"}
    rip("isrc", "pregap.cue",
        *[a for n, c in codes.items() for a in ("-t", f"{n}=isrc={c}")])
    cue = (WORK / "out_isrc" / "sheet.cue").read_text(encoding="utf-8")

    # The branch must actually be taken, or this proves nothing. A fixture that
    # stopped producing an appended pre-gap would make every check below pass
    # by never entering the code they are about.
    if "INDEX 00" not in cue:
        fail("cue_isrc: no INDEX 00 in the sheet -- the appended-pregap branch "
             "was not taken, so this scenario cannot discriminate")

    for n, code in codes.items():
        if f"ISRC {code}" not in cue:
            fail(f"cue_isrc: track {n}'s ISRC {code} is missing from the cue")

    # Position, not just presence: the CUE grammar puts ISRC in the TRACK block
    # before any INDEX line. An ISRC emitted after INDEX 00 would satisfy the
    # count above and still be malformed.
    for block in re.split(r"^  TRACK ", cue, flags=re.M)[1:]:
        i_isrc = block.find("ISRC ")
        i_index = block.find("INDEX ")
        if i_isrc >= 0 and i_index >= 0 and i_isrc > i_index:
            fail("cue_isrc: ISRC appears after an INDEX line in a TRACK block")


def sc_docs_do_not_contradict_themselves():
    """Three ways this repository's OWN documentation rotted, each now executed.

    All three were found by a full documentation audit on 2026-09-13 and all
    three had been true for weeks. Prose caught none of them, because prose
    enforces nothing -- which is the reason `release-gate.py` exists and the
    reason these are here rather than in a paragraph asking a reader to be
    careful.

    Every check DERIVES what it expects from the tree. None carries a list of
    things somebody thought of: a hand-maintained allowlist is a guess wearing a
    derivation's clothes, and it goes stale exactly like the documents it is
    supposed to guard.
    """
    claude = ROOT / "CLAUDE.md"
    history = ROOT / "docs" / "history" / "CLAUDE-2026-10-21.md"
    hs_readme = ROOT / "docs" / "handshake" / "README.md"
    for f in (claude, history, hs_readme):
        if not f.exists():
            fail(f"docs_self_consistent: {f.relative_to(ROOT)} is missing")
            return
    ctext = claude.read_text(encoding="utf-8", errors="replace")
    htext = history.read_text(encoding="utf-8", errors="replace")
    rtext = hs_readme.read_text(encoding="utf-8", errors="replace")

    # 1. A RULE DECLARED RETIRED MUST NOT ALSO STAND AS A LIVE INSTRUCTION.
    #
    # CLAUDE.md stated "send a file every round even when nothing changed --
    # silence is not [complete]" in the seam section and retired that exact rule
    # a thousand lines below under the round-14 reform, which says it is why two
    # lap 13s crossed. A reader going top-down got the dead rule. The retirement
    # quotes the rule verbatim, so the expected set is derivable. Since
    # CLAUDE.md was cut to its cap on 2026-10-21 the retirements are in the
    # history file, and CLAUDE.md must state none of the rules they retire.
    retired = re.findall(r'\*\*"([^"]{10,})" is gone\.\*\*', htext)
    if not retired:
        # The extraction itself can rot: if the history file is reworded, this
        # check silently guards nothing. A check that cannot fire is worse than
        # a missing one, so say so rather than pass.
        fail("docs_self_consistent: no retired rule matched '**\"...\" is gone.**' "
             f"in {history.relative_to(ROOT)} -- it was reworded and this check "
             "is now guarding nothing")
    for rule in retired:
        if rule.lower() in ctext.lower():
            fail(f"docs_self_consistent: {history.relative_to(ROOT)} records "
                 f"\"{rule[:60]}...\" as RETIRED and CLAUDE.md states it -- a "
                 f"reader meets the dead rule as live")

    # 2. THE ROUND TABLE MUST COVER EVERY ROUND THE RECORD HOLDS.
    #
    # It stopped at round 13 through FIVE closed rounds while claiming "every
    # round is closed" and naming a release superseded twice. It carries a
    # warning that it went stale once before, stopping at "round 7 is open"
    # through five closed rounds -- so the warning demonstrably does not work
    # and this does.
    rounds = set()
    for f in (ROOT / "docs" / "handshake").glob("round-*.md"):
        m = re.match(r"round-(\d+)(?:-lap-\d+)?\.md$", f.name)
        if m:
            rounds.add(int(m.group(1)))
    listed = {int(n) for n in re.findall(r"(?m)^\|\s*(\d+)\s*\|", rtext)}
    missing = sorted(rounds - listed)
    if missing:
        fail(f"docs_self_consistent: docs/handshake/README.md's round table is "
             f"missing round(s) {missing} -- the record holds them and the table "
             f"does not, which is how it came to name a superseded release as "
             f"current")

    # 2b. AND EACH ROW MUST NAME THAT ROUND'S NEWEST LAP.
    #
    # Check 2 catches a MISSING round and nothing else, so the table stayed
    # "| 19 | **OPEN** | ... | `round-19-lap-01.md` |" after round 19 closed
    # GO/GO at lap 3 -- present, listed, and wrong about both the state and the
    # file. A reader following that cell reads the opener and never sees the
    # close. Found 2026-09-15 when adding round 20 made check 2 fire and the
    # row above it turned out to be stale too.
    #
    # Derived, never listed: the newest lap comes from the filenames on disk.
    # A row may name the file exactly or use the `round-NN-lap-*.md` wildcard
    # some rows already carry, which still resolves to it.
    newest = {}
    for f in (ROOT / "docs" / "handshake").glob("round-*.md"):
        m = re.match(r"round-(\d+)-lap-(\d+)\.md$", f.name)
        if m:
            n, lap = int(m.group(1)), int(m.group(2))
            if lap >= newest.get(n, (0, ""))[0]:
                newest[n] = (lap, f.name)
    if not newest:
        fail("docs_self_consistent: no round-NN-lap-LL.md files found, so the "
             "newest-lap check is guarding nothing -- the naming convention "
             "moved")
    for row in re.findall(r"(?m)^\|\s*(\d+)\s*\|([^\n]*)$", rtext):
        n, rest = int(row[0]), row[1]
        if n not in newest:
            continue
        lap, fname = newest[n]
        stem = fname[:-3]
        wildcard = re.sub(r"lap-\d+$", "lap-*", stem)
        if fname not in rest and wildcard + ".md" not in rest:
            fail(f"docs_self_consistent: docs/handshake/README.md's row for "
                 f"round {n} does not name {fname}, that round's newest lap. "
                 f"The row is listed, so check 2 passes and the row is still "
                 f"wrong -- which is how round 19 read OPEN at lap 1 after it "
                 f"had closed GO/GO at lap 3")

    # 3. THE CONSUMER MAP MUST POINT AT THE LAPS.
    #
    # It did not, and under pull transport (§5b.7) the lap path IS the transport:
    # a lap is delivered by being pushed, so a consumer that cannot find the
    # directory cannot receive one. Harmless while laps were mailed, load-bearing
    # the moment they were not.
    if "round-NN-lap-LL.md" not in rtext:
        fail("docs_self_consistent: docs/handshake/README.md never names "
             "`round-NN-lap-LL.md` -- the map a consumer reads does not say "
             "where the laps are, and under pull transport that is the transport")


def sc_cache_table_matches_the_transcripts():
    """`docs/KNOWN-ISSUES.md`'s cache-probe table, checked against the rig logs.

    THIS EXISTS BECAUSE THE TABLE WAS WRONG TWICE IN TWO DAYS, both times by
    being INCOMPLETE rather than by holding a wrong number. It said "three rig
    runs", then four; eight filed sessions carry a `Cache probe:` line. The
    omitted rows held the strongest datum in the set -- a run at 95% of its
    threshold -- so the table was understating its own case while presenting
    itself as the evidence.

    Prose cannot notice that. This does, in both directions: every row must
    match the session it names, and every session that produced the line must
    have a row. The second direction is the one that catches an omission, and
    an omission is what actually happened.

    ON THE LOOKBEHIND, WHICH IS BELT-AND-BRACES AND SAYS SO. `uncached`
    CONTAINS `cached`, and the first derivation of this table used two
    INDEPENDENT searches -- so `cached read ([\\d.]+) ms` matched the uncached
    figure, the same number went into both columns, and every row came out at a
    margin of exactly 400%. The pattern below reads both figures in ONE
    anchored match, and the literal `uncached read … ms, ` in front already
    disambiguates the second group: revert-proved by removing `(?<!un)`, and
    this test still passes.

    It stays anyway, because the next person to re-derive this table will reach
    for the standalone pattern, and because a docstring that names the trap is
    worth more than one that claims a guard it does not need. Said plainly
    rather than left as an implied guarantee -- the claim that removing it
    breaks this test was written first and the revert-proof refuted it.
    """
    doc = ROOT / "docs" / "KNOWN-ISSUES.md"
    if not doc.exists():
        fail("cache_table: docs/KNOWN-ISSUES.md is missing")
        return

    # `| 2026-09-15a `fe4d2c4` | 362.6 ms | 61.7 ms | 90.7 ms | 68% |`
    row_re = re.compile(
        r"^\|\s*(\d{4}-\d{2}-\d{2}[a-z]?)\s+`([0-9a-f]+)`\s*\|"
        r"\s*([\d.]+) ms\s*\|\s*([\d.]+) ms\s*\|", re.M)
    rows = {}
    for m in row_re.finditer(doc.read_text(encoding="utf-8")):
        rows[f"rig-{m.group(1)}-{m.group(2)}"] = (float(m.group(3)),
                                                  float(m.group(4)))
    if not rows:
        fail("cache_table: no rows parsed from KNOWN-ISSUES.md -- the table "
             "was reshaped and this check is now guarding nothing")
        return

    # `uncached` contains `cached`; the lookbehind is the whole point.
    probe_re = re.compile(r"Cache probe:.*?uncached read ([\d.]+) ms, "
                          r"(?<!un)cached read ([\d.]+) ms")
    # Every filed session, in this checkout or on the evidence branch (HR-2):
    # read through tools/evidence.py, and unprobed rather than "no line found"
    # when a transcript is one this clone has not fetched.
    store = _evidence_store()
    found, unfetched = {}, []
    # The rig harness's bundle keeps its transcript at session/transcript.txt;
    # the bundle Platterpus's app writes for an in-app --run-script run keeps
    # the script's under scriptrun/ (round 42's Full runs of 2026-11-23 and
    # 24), and a probe line there needs its row as much as one in the harness's.
    # A run that could not write its own is filed with the one the owner saved
    # from the app's window, under owner/ (2026-12-25b).
    for folder in store.folders():
        if not folder.startswith("docs/rig-"):
            continue
        names = store.files(folder)
        t = next((f"{folder}/{rel}" for rel in
                  ("session/transcript.txt", "scriptrun/transcript.txt",
                   "owner/platterpus-transcript.txt")
                  if f"{folder}/{rel}" in names), None)
        if t is None:
            continue
        data = _read_evidence(store, t, unfetched)
        if data is None:
            continue
        m = probe_re.search(data.decode("utf-8", errors="replace"))
        if m:
            found[folder.split("/")[1]] = (float(m.group(1)), float(m.group(2)))
    _evidence_unfetched("cache_table", unfetched)
    if not found:
        fail("cache_table: no `Cache probe:` line found in any filed "
             "transcript -- the sessions moved and this check is guarding "
             "nothing")
        return

    for name, (u, c) in sorted(found.items()):
        if name not in rows:
            fail(f"cache_table: {name} produced a `Cache probe:` line "
                 f"({u} ms / {c} ms) and KNOWN-ISSUES.md has no row for it. "
                 f"An incomplete table that presents itself as the evidence "
                 f"is how that section understated its own case twice")
            continue
        want_u, want_c = rows[name]
        if (want_u, want_c) != (u, c):
            fail(f"cache_table: {name} row says {want_u} ms / {want_c} ms, "
                 f"the transcript says {u} ms / {c} ms")
    for name in sorted(rows):
        if name not in found:
            fail(f"cache_table: KNOWN-ISSUES.md has a row for {name}, which "
                 f"has no `Cache probe:` line in a filed transcript")

    if len(found) != len(rows):
        fail(f"cache_table: {len(found)} session(s) with a probe line against "
             f"{len(rows)} table row(s)")


def sc_encode_failure_reaches_the_log():
    """The log and `-j` must not disagree about how many errors a run had.

    RENAMED IN ROUND 21. It was `sc_encode_failure_is_absent_from_the_log()`
    while the failure WAS absent, and it pinned the defect; the footer has
    moved and it now pins the fix. The old name is written here so a reader
    tracing round 20 lands on it, and because a test named for a defect it no
    longer pins is the label rule this repository applies to log lines, turned
    on its own suite.

    THE DEFECT IT USED TO PIN. Provoked by Platterpus, 2026-09-15, reporting
    three portable shapes found in their own reporting code. The first -- *a
    completeness field computed from the REQUEST, read as the OUTCOME* -- was
    in our log too, and this was the demonstration rather than the argument.
    Make every write past 32 KiB fail and rip a fixture: the muxer's trailer
    write fails, the encoder thread records it, the collection loop DOES count
    it, `-j` read 2 and the exit code was 1 -- and the log said:

        Track 2 ripped and encoded successfully!
          File(s):
            .../2.flac                 <- truncated to 32768 bytes
        Error writing trailer: File too large!
        Error writing packet: File too large!
        Ripping errors: 0                        <- the defect
        Rip completed:  yes (2 of 3 tracks)
        Log FUN512: ...                <- and `-Y` exits 0 on it

    WHAT CHANGED. `cyanrip_log_finish_report()` now runs AFTER the
    encoder-status loop rather than before it, so `Ripping errors:` counts the
    encoder failures and the two records agree. That is a P2 contract line:
    announced in round 20 §5.4, confirmed by Platterpus in round 20 lap 2 §F as
    a field they parse -- `_take_rip_errors` turns 0 into
    `health_status = "No errors occurred"`, the string their EAC-compatible
    export writes -- and shipped in round 21. It was NOT a drive-by reword,
    which is why it waited two rounds.

    WHAT DID NOT CHANGE, and is now visible because the count is right:
    `Rip completed:  yes` still sits beside a non-zero error count. The loop
    did run to completion and the encoders did fail; those are two facts. Round
    21 lap 1 asks Platterpus whether the footer should say so differently
    rather than answering it here.

    FIXED IN ROUND 22, AND HALF OF IT ONLY. `Track N ripped and encoded
    successfully!` was printed when the READ finished, before any encoder
    status existed -- so it asserted a fact that did not yet exist rather than
    one that was merely unchecked. It now reads `Track N read with no error
    reported.` (`read successfully!` from round 22 until round 36 renamed it)
    and the encode outcome lands in `Encoder errors:` in the footer, where the
    collection loop has joined every encoder thread. Two P2 lines and one new
    one, announced in round 22 lap 1; `docs/history/ROUND-22-PLAN.md` §1 has the
    options that were rejected.

    `File(s):` stays the request, by agreement (our round 36 lap 4 S12, their
    lap 3 S5): it is built from `ctx->settings.outputs` and the naming scheme
    (`cyanrip_log.c`, `File(s):`) and consults nothing about what was written,
    so it names a path whatever happened to it, and it prints before the
    encoders are joined. From `.27` the footer's `not written whole:` line,
    checked below, names each file a failed encoder left. The record is in
    docs/history/KNOWN-ISSUES-2026-11-16.md.

    RLIMIT_FSIZE stands in for ENOSPC, which is the realistic case: both reach
    the muxer as a write error rather than as a signal. Without SIGXFSZ ignored
    the kernel kills the process outright (exit 153, no footer at all), which
    is a different -- and safer -- failure.
    """
    import resource

    out = WORK / "out_encfail"
    diag = WORK / "encfail.json"

    def cap():
        resource.setrlimit(resource.RLIMIT_FSIZE, (32768, 32768))
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)

    r = subprocess.run(
        # -X: from the upstream sync of 2026-10-12 the data track is copied
        # to a 352,800-byte .bin, which the cap stops before any audio track
        # is read. That failure is reported (`Error writing to ...`, then
        # `Error ripping:`), and it is not the encoder failure under test.
        [CRIP, "-d", str(WORK / "mixed.cue"), "-N", "-A", "-U", "-s", "0",
         "-P", "0", "-X", "-o", "flac", "-D", str(out), "-F", "{track}",
         "-L", "log", "-M", "sheet", "--diagnostics", str(diag)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
        preexec_fn=cap)

    # VACUITY GUARD, and it is the point of the whole exercise. Platterpus's
    # second shape is "a guard whose population excluded its own subject" -- a
    # check that had been green for the life of the feature because the state
    # it looked for was never in the set it looked at. If the cap stops biting
    # -- a bigger fixture, a smaller output, a libav change -- every assertion
    # below is satisfied by nothing having gone wrong, and this scenario would
    # report a defect fixed that is still there.
    if r.returncode == 0:
        fail("encfail: the rip SUCCEEDED under a 32 KiB file-size cap, so "
             "nothing below is being tested. The cap no longer provokes the "
             "encoder failure this scenario exists to observe -- fix the "
             "provocation, do not delete the checks")
        return

    logs = list(out.rglob("*.log"))
    if len(logs) != 1:
        fail(f"encfail: expected exactly one log, found {len(logs)}")
        return
    text = logs[0].read_text(encoding="utf-8", errors="replace")

    m = ripping_errors(text)
    if not m:
        fail("encfail: no `Ripping errors:` line -- the footer did not run, "
             "which is a different defect and not the one under test")
        return
    in_log = m[0]

    # ITEM 22, ROUND 36: the footer names each file a failed encoder left,
    # `    not written whole: <path>`, directly below `Encoder errors:` (our
    # lap 4 S12, Platterpus's lap 3 S5). Checked against the files on disk,
    # which the log did not write: a file the cap cut off is exactly the cap
    # long, and each must be named, and nothing else.
    lines = text.splitlines()
    prefix = "    not written whole: "
    named = sorted(ln[len(prefix):] for ln in lines if ln.startswith(prefix))
    capped = sorted(str(f) for f in out.rglob("*.flac")
                    if f.stat().st_size == 32768)
    if not capped:
        fail("encfail: no file on disk is the cap's length, so the cap cut "
             "nothing off and the `not written whole:` check is vacuous")
    elif named != capped:
        fail(f"encfail: the footer names {named} as not written whole, and "
             f"the files the cap cut off are {capped}")
    # Since `.42` a file is written while the next track is ripped (US-102),
    # and what its encoder says of it waits for that track's block or for the
    # end: a line of an encoder's own could land inside a block. Each is below
    # its own track's and above the next one's, which starts at `Track N read`.
    errors = [i for i, ln in enumerate(lines) if "Error writing" in ln]
    starts = [i for i, ln in enumerate(lines) if re.match(r"Track \d+ read ", ln)]
    ends = [i for i, ln in enumerate(lines) if ln == "  File(s):"]
    inside = [i for i in errors
              if max((s for s in starts if s < i), default=-1) >= max((e for e in ends if e < i), default=-1)]
    if len(errors) < 2 or len(ends) < 2 or len(starts) != len(ends) or inside:
        fail(f"encfail: the encoders' errors are at lines {errors}, and {inside} inside a "
             f"track's block, which start at {starts} and end at {ends}")
    enc = next((i for i, ln in enumerate(lines)
                if ln.startswith("Encoder errors:")), None)
    if enc is None or any(not ln.startswith(prefix)
                          for ln in lines[enc + 1:enc + 1 + len(named)]):
        fail("encfail: the `not written whole:` lines are not directly below "
             "`Encoder errors:`")

    try:
        in_json = json.loads(diag.read_text(encoding="utf-8"))["rip"]["ripping_errors"]
    except Exception as exc:
        fail(f"encfail: could not read ripping_errors from -j: {exc}")
        return

    # FIXED IN ROUND 21, AND THIS NOW ASSERTS AGREEMENT RATHER THAN THE
    # DISAGREEMENT. The previous version failed the moment the fix landed and
    # its own message said what to do about it -- rewrite, do not delete --
    # which is the only reason this rewrite is a rewrite and not a guess at
    # what the scenario had been for.
    #
    # The property is the one that matters to a consumer: TWO RECORDS OF ONE
    # RUN MUST NOT DISAGREE. Asserted as equality between them, not as a
    # literal, so a fixture whose track count changes does not silently turn
    # this into a check on the number 2.
    if in_log != in_json:
        fail(f"encfail: the log says `Ripping errors: {in_log}` and --diagnostics says "
             f"ripping_errors {in_json}. Two records of one run, disagreeing, "
             f"and the human-readable one is the archival record -- this is "
             f"the defect round 21 moved the completion footer to fix")
    elif in_log == 0:
        # Equality alone is satisfied by both being 0, which is what the
        # pre-fix log claimed on its own. This is the vacuity guard for the
        # property above -- and it is `elif` because "both say 0" is only a
        # truthful thing to print once they have been shown equal. Written as
        # a bare `if` first, it fired during this fix's own revert-proof with
        # log 0 and -j 2 and told the reader both said 0.
        fail("encfail: both records say 0 errors under a 32 KiB cap that "
             "truncated the output. They agree by both being wrong, which is "
             "the pre-fix log behaviour with the --diagnostics side broken to match")

    # `Rip completed:` is UNCHANGED and that is deliberate, not an oversight.
    # It reports whether the rip loop ran to completion, which it did; the
    # errors are the encoders'. Before the fix the two lines read `0` and
    # `yes` and agreed by being wrong. They now read `2` and `yes`, which a
    # careful reader reconciles and a grepper may not -- so round 21 lap 1 puts
    # the question of rewording it to Platterpus rather than this repository
    # answering it alone. Pinned here so that if the answer ever arrives, the
    # change is visible as a change.
    if "Rip completed:  yes" not in text:
        fail("encfail: `Rip completed:  yes` is absent. It is expected to be "
             "PRESENT beside a non-zero error count until a round says "
             "otherwise -- the loop completed and the encoders failed, which "
             "are two facts")

    # And the files it names are really truncated, so this is not a quibble
    # about a counter. Assert against the artifact, not against the log.
    # The `File(s):` entries only: the footer's `not written whole:` lines
    # (round 36) name the same files and are checked above.
    named = re.findall(r"(?m)^    (?!not written whole: )(.*\.flac)$", text)
    if not named:
        fail("encfail: the log named no output files, so `File(s):` did not "
             "render and this check is guarding nothing")
    for path in named:
        f = Path(path)
        if not f.exists():
            fail(f"encfail: log names {path}, which does not exist")
        elif f.stat().st_size != 32768:
            fail(f"encfail: {path} is {f.stat().st_size} bytes, not the "
                 f"32768 the cap forces -- the cap did not truncate it")

    # THE DIAGNOSABLE LINES MUST BE IN THE LOGFILE, not merely on stdout.
    # Asserted because the first write-up of this said our log was WORSE than
    # the report Platterpus sent us, which was wrong: the lines are here, and
    # the rule that every failure prints a diagnosable line at column 0 held.
    # What fails is that no FIELD reflects them. Pinning their presence keeps
    # the finding at the scope the evidence supports.
    for want in ("Error writing trailer:", "Error writing packet:"):
        if not re.search(r"(?m)^" + re.escape(want), text):
            fail(f"encfail: {want!r} is not at column 0 in the logfile -- the "
                 f"mitigation this finding is scoped against has gone, which "
                 f"makes the defect strictly worse, not fixed")

    # The record of a destroyed rip is itself complete and attested. That
    # sentence was written approvingly about the interrupt footer; here it
    # cuts the other way, and that is worth executing rather than asserting.
    if "Log FUN512:" not in text:
        fail("encfail: no `Log FUN512:` -- expected present")
    ec, _ = crip("-Y", str(logs[0]))
    if ec != 0:
        fail(f"encfail: -Y exited {ec} on the log; expected 0, because the "
             f"log IS internally consistent -- that is the problem")

    # ---- ROUND 22: THE PER-TRACK BLOCK NO LONGER CLAIMS THE ENCODE ----------
    #
    # `Track N ripped and encoded successfully!` printed after the flush signal
    # went to the encoders and before any of them was joined, so the fact it
    # asserted did not exist yet. It is now two claims in two places: the
    # per-track line reports the READ, and `Encoder errors:` in the footer
    # reports the ENCODE, at the disc-level moment where the outcome is known.
    #
    # The old string must be ABSENT, not merely joined by a new one. A log that
    # carries both is a log that still makes the false claim.
    if "ripped and encoded" in text:
        fail("encfail: `ripped and encoded` is still in the log. The per-track "
             "line asserts an encode outcome that does not exist when it "
             "prints -- round 22's whole point")
    if not re.search(r"(?m)^Track \d+ read with no error reported\.$", text):
        fail("encfail: no `Track N read with no error reported.` line -- the "
             "per-track block reports nothing about the read at all, which "
             "is worse than over-claiming")
    if re.search(r"(?m)^Track \d+ read successfully!$", text):
        fail("encfail: `read successfully!` is still in the log. It printed "
             "over tracks AccurateRip then rejected, and round 36 renamed it "
             "to say only that no error was reported")

    m = re.search(r"(?m)^Encoder errors: (.*)$", text)
    if not m:
        fail("encfail: no `Encoder errors:` line. The encode outcome has "
             "nowhere to land, so removing it from the per-track line lost "
             "the fact rather than relocating it")
        return
    value = m.group(1)

    # VACUITY GUARD for the new line, matching the one above it. Under a cap
    # that truncated every output, `none` is the pre-fix claim wearing a new
    # label.
    if value.startswith("none") or value.startswith("not applicable"):
        fail(f"encfail: `Encoder errors: {value}` under a 32 KiB cap that "
             f"truncated the output. An absence here is the old defect moved "
             f"to a new field, not fixed")
        return

    # ASSERT AGAINST THE ARTIFACT, NOT AGAINST THE LOG'S OTHER HALF. The set of
    # tracks the footer names must equal the set derived from the files on
    # disk, which `named` above has already proved are truncated. Comparing the
    # footer with the per-track blocks would compare the log with itself.
    listed = set(re.findall(r"\d+", re.search(r"\((.*?)\)", value).group(1)))
    on_disk = {Path(pth).stem for pth in named}
    if listed != on_disk:
        fail(f"encfail: `Encoder errors:` names tracks {sorted(listed)} and "
             f"the truncated files on disk are {sorted(on_disk)}")

    # And the population, because `N failed` without the set it failed out of
    # is the `none` versus `unknown (reason)` defect wearing a number.
    m2 = re.search(r"(\d+) tracks? encoded$", value)
    if not m2:
        fail(f"encfail: `Encoder errors: {value}` does not state how many "
             f"tracks were encoded -- a count over an unstated population")
    elif int(m2.group(1)) != len(on_disk):
        fail(f"encfail: the line says {m2.group(1)} track(s) encoded and "
             f"{len(on_disk)} track(s) have files")

    # Every read here completed, so nothing is a partial file, however many
    # encoders failed. `Partial files:` is about the READ; an encode failure
    # over a whole read is this line's, not that one's.
    if re.search(r"(?m)^Partial files:", text):
        fail("encfail: `Partial files:` on a rip whose every read completed")

    # `-j` was deliberately UNCHANGED by round 22, and this pinned the schema
    # so that per-track encode status, if ever added, would arrive as a change
    # with its own announcement. It did: round 32 (our lap 1 S10, Platterpus's
    # lap 2 S7) added `encode_failures` to each track in /8. So the record must
    # now name exactly the tracks whose files the cap truncated, read from the
    # files on disk rather than from the log's own `Encoder errors:` line.
    try:
        rec = json.loads(diag.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"encfail: could not read the --diagnostics record: {exc}")
    else:
        if rec["schema"] != "cyanrip-diagnostics/19":
            fail(f"encfail: --diagnostics schema is {rec['schema']!r}, not "
                 f"'cyanrip-diagnostics/19'; a schema move needs its own "
                 f"announcement, as round 32's had")
        else:
            truncated = {int(Path(path).stem) for path in named
                         if Path(path).exists()
                         and Path(path).stat().st_size == 32768
                         and Path(path).stem.isdigit()}
            in_record = {tr["number"] for tr in rec["rip"]["track_state"]
                         if tr["encode_failures"]}
            if not truncated or in_record != truncated:
                fail(f"encfail: --diagnostics encode_failures names tracks "
                     f"{sorted(in_record)}, and the files truncated on disk "
                     f"are tracks {sorted(truncated)}")


def sc_changelog_names_every_release():
    """`Changelog.md` must name every published release, newest first.

    Found 2026-09-14 by the operator, who read the changelog and asked why we
    were still on `+platterpus.11` when the manifest, the ledger and
    `meson.build` all said `.12`. They were right and the changelog was wrong:
    `.12` shipped on 2026-09-12 with its notes left under `Unreleased` and no
    heading ever added, so the file's newest heading said `.11` for two days.

    THREE MACHINE-READ ARTIFACTS AGAINST ONE HUMAN-READ ONE, and the human-read
    one was the wrong one. `release-ledger.tsv` is append-only and
    `release-manifest.json` is generated and `--check`ed, so both moved with the
    release; the changelog heading is prose and was checked by nothing. This is
    the second-description-of-a-fact problem that `round-NN-lap-LL.md` naming
    already needed a test for.

    Derived from the ledger. Nothing here lists a version somebody thought of --
    a hand-maintained list would go stale in exactly the way the changelog did.
    """
    ledger = ROOT / "docs" / "release-ledger.tsv"
    changelog = ROOT / "Changelog.md"
    # Releases that aged out of Changelog.md, newest first, continuing it
    # (moved 2026-10-21, the operator's review of 2026-10-19, item 3). Read as
    # the file's continuation, so a heading must be in one or the other and the
    # order runs on across both.
    archive = ROOT / "docs" / "history" / "Changelog-archive.md"
    if not ledger.exists() or not changelog.exists() or not archive.exists():
        fail("changelog_releases: ledger, changelog or archive missing")

    rows = []
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 4 or not parts[0].strip().isdigit():
            continue           # header row, or a shape this check does not read
        rows.append((int(parts[0]), parts[1].strip(), parts[2].strip()))
    if not rows:
        fail("changelog_releases: no rows parsed from release-ledger.tsv -- "
             "the format moved and this check is now guarding nothing")

    ctext = changelog.read_text(encoding="utf-8")
    clines = ctext.split("\n") + archive.read_text(encoding="utf-8").split("\n")

    # A HEADING, not a mention. The version string appears throughout the prose
    # of neighbouring entries -- `.12` is named 20 times in this file -- so a
    # substring check over the document is satisfied by the document being
    # wrong. That is the `sc_status_is_current()` defect verbatim: assert
    # against the position, never against the file.
    heads = {}
    for i, line in enumerate(clines):
        if not line.startswith("0.9."):
            continue
        if i + 1 >= len(clines) or not clines[i + 1].startswith("==="):
            continue
        for _, _, ver in rows:
            if line.startswith(ver + " ") or line.startswith(ver + "\n"):
                heads.setdefault(ver, i)

    missing = [(s, v) for s, _, v in rows if v not in heads]
    if missing:
        fail("changelog_releases: Changelog.md and its archive have no heading "
             "for published "
             + ", ".join(f"{v} (release_seq {s})" for s, v in missing)
             + " -- release-ledger.tsv and release-manifest.json name it and "
               "the changelog does not, so the one artifact a human reads "
               "disagrees with the ones a machine reads")

    # Newest ledger row must be the FIRST release heading in the file. The
    # ordering is what a reader actually uses: `.11` sat above `Unreleased`
    # while `.12` had no heading at all, so the file answered "what is the
    # latest release?" with the wrong one even once `.12` was mentioned in it.
    newest_seq, _, newest_ver = max(rows, key=lambda r: r[0])
    first_ver = min(heads, key=lambda v: heads[v])
    if first_ver != newest_ver:
        fail(f"changelog_releases: the newest published release is "
             f"{newest_ver} (release_seq {newest_seq}) but the first heading "
             f"in Changelog.md is {first_ver} at line {heads[first_ver] + 1} "
             f"-- a reader takes the top heading as current")

    # And every heading below it descends by release_seq, so a reader can trust
    # the order rather than checking each date.
    seq_of = {v: s for s, _, v in rows}
    ordered = sorted(heads, key=lambda v: heads[v])
    for a, b in zip(ordered, ordered[1:]):
        if seq_of[a] < seq_of[b]:
            fail(f"changelog_releases: {a} (release_seq {seq_of[a]}) appears "
                 f"above {b} (release_seq {seq_of[b]}) in Changelog.md -- the "
                 f"file is newest-first and this pair is inverted")


def sc_status_is_current():
    """STATUS.md and the handshake README say what the lap record says.

    Two mechanical rots, both measured: the README's round table advertising an
    open round while the gate reads every round closed, and STATUS.md naming a
    lap as held after it was released. Both are checked against the gate's own
    loader, never against prose.

    THIS USED TO CHECK THE RELEASE TOO, and no longer does. STATUS.md carried a
    per-channel table and the README a pin block per channel, each a
    hand-written copy of `release-manifest.json`, and this test existed to
    catch them going stale. The operator, 2026-10-07, on releasing: *"We should
    be able to release a new version and use it ... without so much paperwork
    that does so little."* The copies are gone, so the checks that only
    guarded them went with them. The manifest is the one place a release is
    named, and `tests/release_gate.py` checks it against the ledger.
    """
    status = ROOT / "docs" / "handshake" / "STATUS.md"
    readme = ROOT / "docs" / "handshake" / "README.md"
    for f in (status, readme):
        if not f.exists():
            fail(f"status_is_current: {f.relative_to(ROOT)} is missing")
            return
    text = status.read_text(encoding="utf-8")
    rtext = readme.read_text(encoding="utf-8")

    # And the round table must not advertise an open round while the gate says
    # every round is closed. That exact disagreement is what let "round 7 is
    # open" survive five closures.
    gate = subprocess.run([sys.executable, str(ROOT / "tools" / "release-gate.py")],
                          cwd=ROOT, stdout=subprocess.PIPE, timeout=60)
    gate_out = gate.stdout.decode(errors="replace")
    if "Release allowed" in gate_out and re.search(r"^\|.*\*\*open\*\*", rtext, re.M):
        fail("status_is_current: README.md's round table marks a round **open** "
             "while tools/release-gate.py reports every round closed. The gate "
             "is authoritative; the table is a copy that rotted.")

    # SECOND MECHANICAL ROT, and this docstring used to say there was only one.
    #
    # Measured 2026-09-16, not imagined: round 20 lap 1 was RELEASED at 6c86689
    # and STATUS.md went on saying it was "published, NOT yet released" and
    # "waiting on the operator's word" -- the one event a standing status exists
    # to report, wrong in the document whose own header says a stale one is
    # worse than none. Every check above passed, because none of them looks at
    # a lap.
    #
    # It is mechanical because both sides are DECLARED fields: the lap declares
    # HANDSHAKE-READY-TO-READ and the status now declares which lap is newest
    # and what state it is in. Prose is still unchecked and still uncheckable;
    # this is the fact underneath the prose.
    #
    # The newest lap is resolved by the GATE's own loader and the gate's own
    # `Lap.held` property, imported rather than reimplemented. A second reader
    # of one record that can disagree with the first is the failure both gates
    # exist to prevent, and "which lap is newest" is exactly the question
    # Platterpus's gate once answered by sorting filenames.
    spec = importlib.util.spec_from_file_location(
        "rg_status", ROOT / "tools" / "release-gate.py")
    rg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rg)

    laps = [lp for lp in rg.load_rounds(every_lap=True) if lp.lap is not None]
    if not laps:
        fail("status_is_current: the gate's loader found no well-formed lap. "
             "An empty record is not agreement, and it is not a current "
             "status either.")
        return
    newest = max(laps, key=lambda lp: (lp.number, lp.lap))
    want_name = newest.path.name
    want_state = "held" if newest.held else "sent"

    # Positional: the declared field, not a sweep of the file. The filename and
    # both state words appear in STATUS.md's prose several times over, so
    # asking whether the right word is "somewhere" is a question the wrong
    # document answers yes to -- the same trap the release table above already
    # paid for once.
    decl = {}
    for line in text.splitlines():
        m = re.match(r"^(STATUS-NEWEST-LAP(?:-STATE)?):[ \t]*(\S+)[ \t]*$", line)
        if m:
            decl.setdefault(m.group(1), []).append(m.group(2))

    for field, want in (("STATUS-NEWEST-LAP", want_name),
                        ("STATUS-NEWEST-LAP-STATE", want_state)):
        got = decl.get(field)
        if got is None:
            fail(f"status_is_current: STATUS.md declares no {field}. It is how "
                 f"this file says which lap it is describing; without it the "
                 f"prose can go stale about a release and nothing notices.")
        elif len(got) > 1:
            fail(f"status_is_current: STATUS.md declares {field} {len(got)} "
                 f"times ({got!r}). Two declarations are ambiguous, and picking "
                 f"either would be a guess.")
        elif got[0] != want:
            fail(f"status_is_current: STATUS.md declares {field} = {got[0]!r}, "
                 f"but the record's newest lap is {want_name} and the gate "
                 f"reads it as {want_state!r}. The standing status is stale "
                 f"about the one thing it exists to report.")

    # And the state must be one the gate can produce, so a typo cannot pass by
    # matching neither branch.
    state = decl.get("STATUS-NEWEST-LAP-STATE", [None])[0]
    if state is not None and state not in ("held", "sent"):
        fail(f"status_is_current: STATUS.md declares an unknown lap state "
             f"{state!r}. The only two the gate distinguishes are 'held' and "
             f"'sent'.")


def sc_status_block_is_current():
    """STATUS.md's D6 block says what the record and the manifest say.

    Round 30's release-cycle proposal, D6, which both sides accepted: a status
    block of `STATUS-*` declarations, each checked by its own side's suite,
    positionally. Our lap 1 S15 promised it (C2) before our lap 3 and lap 3
    did not carry it; Platterpus's round 30 lap 4 S41 said so. Theirs is
    checked by their own test, so this is the second implementation of one
    convention, written from the spec and not from their code.

    Every cell below that can be derived is compared with its source: the round
    and the laps with the release gate's own loader, imported rather than
    reimplemented, and the release with `release-manifest.json`, which is what
    the consumer resolves. The prose after each colon cannot be checked, and is
    not.

    `STATUS-RELEASED` is the line Platterpus's round 30 lap 6 S22 adds, placed,
    once, as our lap 7 amends it: the newest published release, checked against
    the manifest and against the commit that wrote its ledger row. And the
    block is checked in order, because each side's suite checks it
    positionally and a position nobody checks is a position nobody keeps.
    """
    text = (ROOT / "docs" / "handshake" / "STATUS.md").read_text(encoding="utf-8")
    decl = {}
    order = []
    for line in text.splitlines():
        m = re.match(r"^(STATUS-(?:ROUND|LAPS|RELEASED|RELEASE-NEXT|RUN-NEXT|"
                     r"OPEN)):[ \t]*((?:[^ \t\n](?:[^\n]*[^ \t\n])?)?)[ \t]*$", line)
        if m:
            decl.setdefault(m.group(1), []).append(m.group(2))
            if not order or order[-1] != m.group(1):
                order.append(m.group(1))
    want_order = ["STATUS-ROUND", "STATUS-LAPS", "STATUS-RELEASED",
                  "STATUS-RELEASE-NEXT", "STATUS-RUN-NEXT", "STATUS-OPEN"]
    if order != want_order[:len(order)] or len(order) < len(want_order) - 1:
        fail(f"status_block_is_current: the block's lines run {order}; §6c's "
             f"order is {want_order}, with STATUS-OPEN repeated at the end.")
    for field in ("STATUS-ROUND", "STATUS-LAPS", "STATUS-RELEASED",
                  "STATUS-RELEASE-NEXT", "STATUS-RUN-NEXT"):
        n = len(decl.get(field, []))
        if n != 1:
            fail(f"status_block_is_current: STATUS.md declares {field} {n} "
                 f"times. D6 wants it once: none says nothing, and two are "
                 f"ambiguous.")
            return

    spec = importlib.util.spec_from_file_location(
        "rg_block", ROOT / "tools" / "release-gate.py")
    rg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rg)
    latest = rg.load_rounds()
    if not latest:
        fail("status_block_is_current: the gate's loader found no round")
        return
    current = max(latest, key=lambda r: r.number)

    # STATUS-ROUND: <round>, OPEN|CLOSED[, what it waits on]
    m = re.match(r"^(\d+), (OPEN|CLOSED)(?:, .+)?$", decl["STATUS-ROUND"][0])
    if not m:
        fail(f"status_block_is_current: STATUS-ROUND is not D6's shape "
             f"'<round>, OPEN|CLOSED[, …]': {decl['STATUS-ROUND'][0]!r}")
    else:
        want_state = "CLOSED" if current.closed else "OPEN"
        if int(m.group(1)) != current.number or m.group(2) != want_state:
            fail(f"status_block_is_current: STATUS-ROUND says round "
                 f"{m.group(1)} {m.group(2)}; the gate reads round "
                 f"{current.number} {want_state}.")

    # STATUS-LAPS: newest sent <ours> (ours), <theirs> (theirs);
    #              next <n> (<side>) carrying …; held <n> carrying …|none
    m = re.match(r"^newest sent (\S+) \(ours\), (\S+) \(theirs\); "
                 r"next (\d+) \((ours|theirs)\) carrying .+; "
                 r"held (none|(\d+) carrying .+)$", decl["STATUS-LAPS"][0])
    if not m:
        fail(f"status_block_is_current: STATUS-LAPS is not D6's shape: "
             f"{decl['STATUS-LAPS'][0]!r}")
    else:
        ours = [lp for lp in rg.load_rounds(every_lap=True)
                if lp.number == current.number and lp.lap is not None
                and not lp.peer_only]
        sent = [lp for lp in ours if not lp.held]
        held = [lp for lp in ours if lp.held]
        ours_newest = max(sent, key=lambda lp: lp.lap) if sent else None
        peer = current.peer_latest
        theirs_name = peer[1] if peer and peer[2] else None
        theirs_lap = None
        if theirs_name:
            mm = re.match(r"round-\d+-lap-(\d+)\.md$", theirs_name)
            theirs_lap = int(mm.group(1)) if mm else None
        want_ours = ours_newest.path.name if ours_newest else "none"
        if m.group(1) != want_ours:
            fail(f"status_block_is_current: STATUS-LAPS names {m.group(1)} "
                 f"as our newest sent lap; the gate's is {want_ours}.")
        if m.group(2) != (theirs_name or "none"):
            fail(f"status_block_is_current: STATUS-LAPS names {m.group(2)} "
                 f"as their newest sent lap; the gate's is {theirs_name}.")
        top = max(ours_newest.lap if ours_newest else 0, theirs_lap or 0)
        want_side = "ours" if (theirs_lap or 0) > (
            ours_newest.lap if ours_newest else 0) else "theirs"
        want_next = top + 1
        # A lap can leave numbers below it to the other side: our round 36
        # lap 4 was numbered on our operator's word "do lap 4, 2 and 3 will
        # come from platterpus", and names their lap 2 as next. The protocol
        # claims a number at release (§4a), so nothing forbids it. When our
        # newest sent lap is the top and its HANDSHAKE-NEXT-LAP names a lower
        # number no sent lap of the round has claimed, that lap is next.
        if ours_newest and ours_newest.lap == top:
            nm = re.search(r"^HANDSHAKE-NEXT-LAP:[ \t]*(\d+) \((ours|yours)\):",
                           ours_newest.path.read_text(encoding="utf-8"), re.M)
            claimed = {lp.lap for lp in rg.load_rounds(every_lap=True)
                       if lp.number == current.number and lp.lap is not None
                       and not lp.held}
            if nm and int(nm.group(1)) < top and int(nm.group(1)) not in claimed:
                want_next = int(nm.group(1))
                want_side = "ours" if nm.group(2) == "ours" else "theirs"
        # A CLOSED round has no next lap. The next is the next round's lap 1,
        # and the provider opens every round (PROTOCOL.md §1a), so it is ours.
        # Round 30 was the first round the block outlived; counting on from
        # its last lap would name a lap 18 nobody will write.
        if current.closed:
            want_next, want_side = 1, "ours"
        # And a round with no lap sent yet, its lap 1 held: the next is that
        # lap 1, ours for the same reason. Counting from "the other side of
        # the newest sent lap" named theirs when there was none, which round
        # 31's held opening lap was the first to show.
        elif top == 0:
            want_next, want_side = 1, "ours"
        if int(m.group(3)) != want_next or m.group(4) != want_side:
            fail(f"status_block_is_current: STATUS-LAPS says the next lap is "
                 f"{m.group(3)} ({m.group(4)}); after the newest sent lap, "
                 f"{top}, it is {want_next} ({want_side}).")
        if m.group(5) == "none" and held:
            fail(f"status_block_is_current: STATUS-LAPS says no lap of ours "
                 f"is held, and {held[-1].path.name} is.")
        if m.group(6) and int(m.group(6)) not in [lp.lap for lp in held]:
            fail(f"status_block_is_current: STATUS-LAPS says our lap "
                 f"{m.group(6)} is held, and the gate holds no such lap of "
                 f"ours in round {current.number}.")

    manifest = json.loads((ROOT / "release-manifest.json").read_text(encoding="utf-8"))
    channels = manifest["channels"]
    # The newest RELEASE is the one first published last, not the channel
    # whose row is newest: moving `.34` to stable after `.35` went out on
    # beta (round 41's close, ledger row 48) publishes nothing newer, and a
    # channel's own release_seq would have named `.34` newest and demanded
    # `.35` as the next. Still ordered by release_seq, never by version: a
    # release's first ledger row is its publication.
    first_seq = {}
    for r in (ln.split("\t") for ln in (ROOT / "docs" / "release-ledger.tsv")
              .read_text(encoding="utf-8").splitlines()
              if ln.strip() and not ln.startswith("#")):
        if len(r) >= 3 and r[0].strip().isdigit():
            v = r[2].strip()
            first_seq[v] = min(first_seq.get(v, int(r[0])), int(r[0]))
    newest = max(channels.values(),
                 key=lambda c: first_seq.get(c["version"], c["release_seq"]))
    newest_seq = first_seq.get(newest["version"], newest["release_seq"])
    n_now = int(re.search(r"\+platterpus\.(\d+)$", newest["version"]).group(1))

    # STATUS-RELEASED: <version> at <commit>, <UTC date>[, hotfix: <why>]
    m = re.match(r"^\+platterpus\.(\d+) at ([0-9a-f]{7,40}), "
                 r"(\d{4}-\d{2}-\d{2})(?:, hotfix: \S.*)?$",
                 decl["STATUS-RELEASED"][0])
    if not m:
        fail(f"status_block_is_current: STATUS-RELEASED is not §6c's shape "
             f"'+platterpus.N at <commit>, <UTC date>[, hotfix: …]': "
             f"{decl['STATUS-RELEASED'][0]!r}")
    else:
        if int(m.group(1)) != n_now or not newest["commit"].startswith(m.group(2)[:7]):
            fail(f"status_block_is_current: STATUS-RELEASED names "
                 f"+platterpus.{m.group(1)} at {m.group(2)}; the manifest's "
                 f"newest release is +platterpus.{n_now} at {newest['commit']}.")
        spec = importlib.util.spec_from_file_location(
            "ib_block", ROOT / "tools" / "ingest-bundle.py")
        ib = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ib)
        pubs = ib.publications(ROOT)
        row = [p for p in (pubs or []) if p[0] == newest_seq]
        if pubs is None:
            print("UNPROBED: status_block_is_current: no git history, so "
                  "STATUS-RELEASED's date was not checked")
        elif not row:
            fail(f"status_block_is_current: no commit wrote ledger row "
                 f"{newest_seq}, the first publication of the newest release")
        elif row[0][3].strftime("%Y-%m-%d") != m.group(3):
            fail(f"status_block_is_current: STATUS-RELEASED dates the release "
                 f"{m.group(3)}; its ledger row was written by {row[0][4]} on "
                 f"{row[0][3]:%Y-%m-%d} (UTC).")

    # STATUS-RELEASE-NEXT: <version>[ at <commit>], carrying …;
    #                      pins <approved>, reviews <under review>
    m = re.match(r"^\+platterpus\.(\d+)(?: at ([0-9a-f]{7,40}))?, .+; "
                 r"pins ([0-9a-f]{7,40}), reviews (\S+)$",
                 decl["STATUS-RELEASE-NEXT"][0])
    next_version = None
    if not m:
        fail(f"status_block_is_current: STATUS-RELEASE-NEXT is not D6's "
             f"shape '+platterpus.N[ at <commit>], …; pins <sha>, reviews "
             f"<version>': {decl['STATUS-RELEASE-NEXT'][0]!r}")
    else:
        next_version = f"+platterpus.{m.group(1)}"
        if int(m.group(1)) != n_now + 1:
            fail(f"status_block_is_current: STATUS-RELEASE-NEXT names "
                 f"{next_version}; the manifest's newest release is "
                 f"+platterpus.{n_now}, so the next is +platterpus.{n_now + 1}.")
        # `pins` is the consumer's approved pin as their tree declares it (v8
        # §6c, E8), which this suite cannot read without the network. Until v8
        # it was the manifest's stable commit, and this compared the two; from
        # v8 a stable release can stand over an open round, so `.22` made them
        # differ and this check would have demanded the unapproved build. What
        # can be derived is the weaker, true half: the consumer's approved pin
        # moves only on a close (R8 point 1), so it is a pin a closed round
        # agreed.
        approved = {r.our_pin for r in latest if r.closed and r.our_pin}
        if len(m.group(3)) < 7 or not any(
                a.startswith(m.group(3)[:7]) for a in approved):
            fail(f"status_block_is_current: STATUS-RELEASE-NEXT pins "
                 f"{m.group(3)}, which no closed round agreed; the consumer's "
                 f"approved pin moves only on a close, and the newest closed "
                 f"round's is "
                 f"{max((r for r in latest if r.closed), key=lambda r: r.number).our_pin}.")
        # `reviews` is the release under review beside that pin. Until v8 that
        # was the next release; from v8 a round reviews a released pair, so it
        # is a published release or the next one. Published means any row of
        # the ledger, not only what a channel resolves to now: `.35` moved beta
        # on 2026-11-17 while Platterpus's 0.7.127 still reviewed `.34`, which
        # this check then called unpublished.
        ledger_rows = [ln.split("\t") for ln in (ROOT / "docs" / "release-ledger.tsv")
                       .read_text(encoding="utf-8").splitlines()
                       if ln.strip() and not ln.startswith("#")]
        published = {"+platterpus." + v.group(1)
                     for v in (re.search(r"\+platterpus\.(\d+)$", r[2].strip())
                               for r in ledger_rows if len(r) >= 3) if v}
        published |= {"+platterpus." + re.search(r"\+platterpus\.(\d+)$",
                                                 c["version"]).group(1)
                      for c in channels.values()}
        if m.group(4) not in published | {next_version}:
            fail(f"status_block_is_current: STATUS-RELEASE-NEXT reviews "
                 f"{m.group(4)}, which is neither published "
                 f"({sorted(published)}) nor the next release, {next_version}.")

    # STATUS-RUN-NEXT: <provider build> with <consumer build>; waiting on …|ready
    m = re.match(r"^(\S+) with (\S+); (ready|waiting on .+)$",
                 decl["STATUS-RUN-NEXT"][0])
    released = {"+platterpus." + re.search(r"\+platterpus\.(\d+)$",
                                            c["version"]).group(1)
                for c in channels.values()}
    if not m:
        fail(f"status_block_is_current: STATUS-RUN-NEXT is not D6's shape: "
             f"{decl['STATUS-RUN-NEXT'][0]!r}")
    elif m.group(3) == "ready" and m.group(1) not in released:
        fail(f"status_block_is_current: STATUS-RUN-NEXT says a run on "
             f"{m.group(1)} is ready, and the manifest publishes no such "
             f"release ({sorted(released)}).")
    elif m.group(1) not in released and m.group(1) != next_version:
        fail(f"status_block_is_current: STATUS-RUN-NEXT tests {m.group(1)}, "
             f"which is neither published nor the next release, "
             f"{next_version}.")

    # STATUS-OPEN: <id> <owner> <fixing at … | cannot, because …>
    seen = set()
    for value in decl.get("STATUS-OPEN", []):
        m = re.match(r"^([a-z0-9][a-z0-9-]*) (us|them|both) "
                     r"(fixing at \S.*|cannot, because \S.*)$", value)
        if not m:
            fail(f"status_block_is_current: a STATUS-OPEN line is not D6's "
                 f"shape '<id> <owner> <fixing at … | cannot, because …>': "
                 f"{value!r}")
            continue
        if m.group(1) in seen:
            fail(f"status_block_is_current: STATUS-OPEN id {m.group(1)!r} "
                 f"appears twice")
        seen.add(m.group(1))


def sc_status_now_is_current():
    """STATUS.md's *Now* was rewritten no earlier than the newest lap or release.

    The block above it is checked field by field (`sc_status_block_is_current`);
    the prose under `## Now` cannot be, and it rotted twice. The outside week
    review of 2026-11-10 found it stale under a checked block, and on
    2026-11-17 it still said `.34` was on beta, `.33` stood until Platterpus
    accepted `.34`, v9 governed and their newest release was 0.7.125, a day
    after `.35`, their lap 4's acceptance and their 0.7.127, while every check
    passed.

    This checks only what can be derived, never wording: the heading names the
    round the gate reads as current, and its rewrite date is no earlier than
    the commit that wrote the newest ledger row or last touched a lap file of
    that round, both by committer date in UTC. It does not bring back the
    copies of the manifest the operator removed on 2026-10-07 (see
    `sc_status_is_current`): it asks that the section be rewritten when what it
    describes moves, not that it repeat a field. Outside a full git history it
    prints UNPROBED, since a shallow clone dates every file by its one commit.
    """
    text = (ROOT / "docs" / "handshake" / "STATUS.md").read_text(encoding="utf-8")
    heads = [ln for ln in text.splitlines() if ln.startswith("## Now")]
    if len(heads) != 1:
        fail(f"status_now_is_current: STATUS.md has {len(heads)} '## Now' "
             f"headings; it has one section that says what is true now.")
        return
    m = re.match(r"^## Now — rewritten (\d{4})-(\d{2})-(\d{2}): (\S.*)$", heads[0])
    if not m:
        fail(f"status_now_is_current: the heading is not '## Now — rewritten "
             f"YYYY-MM-DD: <state>': {heads[0]!r}")
        return
    stamp = (int(m.group(1)), int(m.group(2)), int(m.group(3)))

    spec = importlib.util.spec_from_file_location(
        "rg_now", ROOT / "tools" / "release-gate.py")
    rg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rg)
    rounds = rg.load_rounds()
    if not rounds:
        fail("status_now_is_current: the gate's loader found no round")
        return
    current = max(rounds, key=lambda r: r.number)
    if not re.search(rf"\bround {current.number}\b", m.group(4)):
        fail(f"status_now_is_current: the heading's state, {m.group(4)!r}, "
             f"does not name round {current.number}, the round the gate reads "
             f"as current.")

    shallow = subprocess.run(["git", "-C", str(ROOT), "rev-parse",
                              "--is-shallow-repository"],
                             capture_output=True, text=True, encoding="utf-8",
                             timeout=60)
    if shallow.returncode != 0 or shallow.stdout.strip() != "false":
        print("UNPROBED: status_now_is_current: no full git history, so the "
              "rewrite date was not compared with the newest lap or release")
        return

    moved = []
    spec = importlib.util.spec_from_file_location(
        "ib_now", ROOT / "tools" / "ingest-bundle.py")
    ib = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ib)
    pubs = ib.publications(ROOT) or []
    if not pubs:
        fail("status_now_is_current: no commit wrote a ledger row")
        return
    seq, version, released, at, by = max(pubs, key=lambda p: p[0])
    moved.append((f"ledger row {seq}, {version} at {released}", by, at))

    hs = ROOT / "docs" / "handshake"
    laps = sorted(hs.glob(f"round-{current.number}-lap-*.md")) + sorted(
        (hs / "inbound").glob(f"round-{current.number}-lap-*.md"))
    if laps:
        r = subprocess.run(["git", "-C", str(ROOT), "log", "-1",
                            "--format=%h %cI", "--"]
                           + [str(p.relative_to(ROOT)) for p in laps],
                           capture_output=True, text=True, encoding="utf-8",
                           timeout=60)
        if r.returncode == 0 and r.stdout.strip():
            commit, iso = r.stdout.split()
            moved.append((f"a lap file of round {current.number}", commit,
                          ib.when(iso)))

    for what, commit, at in moved:
        utc = at.astimezone(ib.datetime.timezone.utc)
        if (utc.year, utc.month, utc.day) > stamp:
            fail(f"status_now_is_current: '## Now' says it was rewritten "
                 f"{'%04d-%02d-%02d' % stamp}, and {commit} wrote {what} on "
                 f"{utc:%Y-%m-%d} (UTC); rewrite the section for what moved.")


def sc_diag_record_v8():
    """The --diagnostics record's /8 fields, each against an artifact it does not share.

    Round 32 added them (our lap 1 S10, Platterpus's lap 2 S7 and S8). Every
    check reads the value from somewhere the record did not write: the ISRC
    from the FLAC file's own bytes, de-emphasis from the cue sheet's FLAGS PRE,
    CD-TEXT from the fixture's .toc text, the -f ending from the line the
    search printed. The states no plain image rip reaches -- a disc ISRC,
    sub-channel pre-emphasis, a found offset -- are built in
    tests/diagrecord.c. A disc ISRC IS reachable from an image through the
    imagecap shim and a cue sheet's ISRC lines, which sc_disc_isrc_line()
    does; this said no image reaches one until round 35 found otherwise.
    """
    keys = ["title", "performer", "songwriter", "composer", "message",
            "arranger", "isrc", "upc_ean", "genre", "discid"]

    # 1. A rip with a -t ISRC on track 1 only. The files carry it, and the
    # disc's own is asked for whatever the files carry. Which reason an image
    # gives depends on the libcdio that ran: before 2.3.0 its image drivers do
    # not report the capability, and from 2.3.0 (libcdio 998d123, "Image
    # driver supports ISRC") they do, and this fixture's cue has no ISRC, so
    # libcdio returns none. The version comes from the rip's own log, whose
    # `Drive used:` revision is libcdio's CDIO_VERSION cut to four characters.
    rec = WORK / "v8_rip.json"
    rip("v8_rip", "pregap.cue", "-t", "1=isrc=AAAAA0000001", "--diagnostics", rec)
    m = re.search(r"^Drive used:\s+none \(disc image, read by libcdio's \S+ "
                  r"driver, revision (\d+)\.(\d+)",
                  (WORK / "out_v8_rip" / "log.log").read_text(encoding="utf-8"), re.M)
    if not m:
        fail("diag_record_v8: the log names no libcdio revision, so which "
             "ISRC reason an image gives cannot be decided")
        return
    want_isrc_reason = ("libcdio returned none"
                        if (int(m.group(1)), int(m.group(2))) >= (2, 3)
                        else "the driver does not report reading ISRC")
    d = json.loads(rec.read_text(encoding="utf-8"))
    # /8 or later: every move since has been an addition (/9, data_ripped).
    sv = re.fullmatch(r"cyanrip-diagnostics/(\d+)", str(d.get("schema")))
    if not sv or int(sv.group(1)) < 8:
        fail(f"diag_record_v8: schema is {d.get('schema')!r}, so none of the "
             f"/8 fields can be checked")
        return
    ts = d["rip"]["track_state"]
    written = []
    for tr in ts:
        flac = WORK / "out_v8_rip" / f"{tr['number']}.flac"
        tags = flac_vorbis_comments(flac)
        if tags is None:
            fail(f"diag_record_v8: {flac.name} is not a FLAC file")
            continue
        in_file = (tags.get("ISRC") or [None])[0]
        written.append(tr["isrc_written"])
        if tr["isrc_written"] != in_file:
            fail(f"diag_record_v8: track {tr['number']} isrc_written is "
                 f"{tr['isrc_written']!r}, and its file carries {in_file!r}")
        if (tr["isrc_disc"], tr["isrc_disc_reason"]) != \
                (None, want_isrc_reason):
            fail(f"diag_record_v8: track {tr['number']} isrc_disc "
                 f"{tr['isrc_disc']!r} ({tr['isrc_disc_reason']!r}) on an "
                 f"image read by libcdio {m.group(1)}.{m.group(2)}, where "
                 f"{want_isrc_reason!r} is expected")
        if (tr["preemphasis"], tr["deemphasis_applied"]) != ("none", False):
            fail(f"diag_record_v8: track {tr['number']} pre-emphasis "
                 f"{tr['preemphasis']!r}/{tr['deemphasis_applied']!r} on a disc "
                 f"without it")
        if tr["encode_failures"] != 0:
            fail(f"diag_record_v8: track {tr['number']} encode_failures "
                 f"{tr['encode_failures']!r}")
    # Not vacuous: one file carries an ISRC and the others none.
    if written[:1] != ["AAAAA0000001"] or any(written[1:]):
        fail(f"diag_record_v8: isrc_written {written}, where -t set track 1's")

    # No CD-TEXT: every key is still written, null, and so is every track's.
    ct = d["cdtext"]
    if ct["status"] != "none reported by libcdio" or ct["language"] is not None:
        fail(f"diag_record_v8: cdtext {ct['status']!r}/{ct['language']!r} on a "
             f"cue sheet, which carries no CD-TEXT")
    if list(ct["disc"]) != keys or any(v is not None for v in ct["disc"].values()):
        fail(f"diag_record_v8: cdtext.disc {ct['disc']}")
    if [tr["number"] for tr in ct["tracks"]] != [tr["number"] for tr in ts] or \
            any(list(tr) != ["number"] + keys for tr in ct["tracks"]):
        fail(f"diag_record_v8: cdtext.tracks {ct['tracks']}")
    if d["offset_search"] is not None:
        fail(f"diag_record_v8: offset_search {d['offset_search']} with no -f")

    # 2. Pre-emphasis, ripped with automatic de-emphasis and with -W. The cue
    # writes FLAGS PRE exactly when pre-emphasised audio was NOT de-emphasised,
    # so it is the independent statement of deemphasis_applied.
    seen = set()
    for name, extra in (("v8_pre", ()), ("v8_pre_w", ("-W",))):
        rec = WORK / f"{name}.json"
        rip(name, "preemph.cue", "--diagnostics", rec, *extra)
        ts = json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"]
        cue = (WORK / f"out_{name}" / "sheet.cue").read_text(encoding="utf-8")
        blocks = re.split(r"(?m)^  TRACK ", cue)[1:]
        for tr, blk in zip(ts, blocks):
            flags_pre = bool(re.search(r"(?m)^    FLAGS PRE$", blk))
            if tr["preemphasis"] != "toc":
                fail(f"diag_record_v8: {name} track {tr['number']} preemphasis "
                     f"{tr['preemphasis']!r}, and preemph.cue flags it")
            if tr["deemphasis_applied"] is not (not flags_pre):
                fail(f"diag_record_v8: {name} track {tr['number']} "
                     f"deemphasis_applied {tr['deemphasis_applied']!r}, and the "
                     f"cue {'writes' if flags_pre else 'omits'} FLAGS PRE")
            seen.add(tr["deemphasis_applied"])
        if len(blocks) != len(ts) or not ts:
            fail(f"diag_record_v8: {name}: {len(ts)} tracks against "
                 f"{len(blocks)} cue blocks")
    if seen != {True, False}:
        fail(f"diag_record_v8: deemphasis_applied only ever {seen}, so the two "
             f"runs did not separate it")

    # 3. CD-TEXT from the .toc, with -I. The expected values are the fixture's
    # own text, keyed by the TOC's keywords.
    toc_key = {"TITLE": "title", "PERFORMER": "performer",
               "SONGWRITER": "songwriter", "COMPOSER": "composer",
               "MESSAGE": "message", "ARRANGER": "arranger", "ISRC": "isrc",
               "UPC_EAN": "upc_ean", "GENRE": "genre", "DISC_ID": "discid"}
    toc = (FIX / "cdtext.toc").read_text(encoding="utf-8")
    chunks = re.split(r"(?m)^TRACK AUDIO$", toc)
    want = []
    for chunk in chunks:
        fields = dict.fromkeys(keys)
        for kw, val in re.findall(r'(?m)^\s+([A-Z_]+) "([^"]*)"$', chunk):
            fields[toc_key[kw]] = val
        want.append(fields)
    rec = WORK / "v8_cdtext.json"
    ec, out = crip("-d", "cdtext.toc", "-I", "-N", "-A", "--diagnostics", rec, cwd=WORK)
    if ec != 0:
        fail(f"diag_record_v8: -I on cdtext.toc exited {ec}")
    ct = json.loads(rec.read_text(encoding="utf-8"))["cdtext"]
    if (ct["status"], ct["language"]) != ("present", None):
        fail(f"diag_record_v8: cdtext {ct['status']!r}/{ct['language']!r}; "
             f"want present, and a null language, since libcdio gives a "
             f".toc's CD-TEXT English whatever it says (.35)")
    if ct["disc"] != want[0]:
        fail(f"diag_record_v8: cdtext.disc {ct['disc']}, the fixture {want[0]}")
    got_tracks = [{k: v for k, v in tr.items() if k != "number"}
                  for tr in ct["tracks"]]
    if got_tracks != want[1:] or not any(any(w.values()) for w in want[1:]):
        fail(f"diag_record_v8: cdtext.tracks {got_tracks}, the fixture {want[1:]}")

    # 4. -f, offline, so the lookup cannot find an entry: the ending the
    # search printed is the one the record names, with no offset.
    offline = dict(os.environ)
    for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY",
              "all_proxy", "ALL_PROXY"):
        offline[k] = "http://127.0.0.1:9"
    offline.pop("no_proxy", None)
    offline.pop("NO_PROXY", None)
    dd = WORK / "v8_f"
    dd.mkdir()
    rec = dd / "f.json"
    ec, out = crip("-d", WORK / "basic.cue", "-f", "-N", "--diagnostics", rec, cwd=dd,
                   env=offline)
    printed = "No track has an AccurateRip entry, so the offset cannot be found." in out
    got = json.loads(rec.read_text(encoding="utf-8"))["offset_search"]
    if not printed or got != {"result": "no AccurateRip entry",
                              "offset_samples": None, "confidence": None}:
        fail(f"diag_record_v8: -f printed the no-entry line: {printed}; "
             f"offset_search {got}")


def sc_image_reports_isrc():
    """An image whose driver reports reading ISRC is still an image.

    libcdio 998d123 ("Image driver supports ISRC", first released in 2.3.0)
    added CDIO_DRIVE_CAP_READ_ISRC to what its image drivers report, and
    cyanrip took that bit to mean a drive. On CI's first macOS run, against
    Homebrew's libcdio 2.4, `-J` on an image stopped at `Offset is unset!` and
    exited 1, and every track logged `Unable to read track N subchannel info!`
    for a read no image driver implements. The Linux jobs build against 2.1,
    so tests/imagecap.c makes it report the bit the way 2.3.0 does, and:

      * `-J` on an image without -s finishes with exit 0 and never says the
        offset is unset;
      * a rip makes no sub-channel read and logs no failure of one;
      * the disc's ISRC is still asked for, which is what the bit now does
        mean for an image: the --diagnostics record says libcdio returned none.

    Each of the two gates in crip_is_image_driver()'s callers is pinned by
    one of the first two checks, and the shim's marker file proves each run
    went through it.
    """
    needs_preload_shim("image_reports_isrc")
    shim = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"image_reports_isrc: the shim was not built or not passed "
             f"({shim!r})")
        return
    marker = WORK / "image_reports_isrc.added"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_IMAGE_CAP_OUT=str(marker),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")

    # 1. The offset check: -J, and no -s.
    d = WORK / "image_reports_isrc_cue"
    d.mkdir(exist_ok=True)
    ec, out = crip("-d", WORK / "basic.cue", "-J", "-N", "-A", "-U",
                   "-D", d / "out", cwd=d, env=env)
    (WORK / "image_reports_isrc_cue.stdout").write_text(out, encoding="utf-8")
    if not marker.exists():
        fail("image_reports_isrc: the shim never added the capability, so "
             "the -J run tests nothing")
        return
    if "Offset is unset!" in out:
        fail("image_reports_isrc: -J on an image said `Offset is unset!`")
    if ec != 0:
        fail(f"image_reports_isrc: -J on an image exited {ec}, not 0")
        print(out)

    # 2. The sub-channel read: a rip, with -s 0 so the offset check above is
    # not what decides it.
    marker.unlink()
    rec = WORK / "image_reports_isrc.json"
    outdir = WORK / "out_image_reports_isrc"
    ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-o", "flac", "-D", outdir, "-F", "{track}",
                   "-L", "log", "--diagnostics", rec, env=env)
    (WORK / "image_reports_isrc.stdout").write_text(out, encoding="utf-8")
    if not marker.exists():
        fail("image_reports_isrc: the shim never added the capability, so "
             "the rip tests nothing")
        return
    if ec != 0:
        fail(f"image_reports_isrc: the rip exited {ec}, not 0")
        print(out)
        return
    logp = outdir / "log.log"
    text = out + (logp.read_text(errors="replace", encoding="utf-8") if logp.exists() else "")
    n = text.count("subchannel info!")
    if n:
        fail(f"image_reports_isrc: {n} `Unable to read track N subchannel "
             f"info!` line(s) from a read no image driver implements")
    try:
        ts = json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        fail(f"image_reports_isrc: no readable --diagnostics record: {e}")
        return
    reasons = {tr["isrc_disc_reason"] for tr in ts}
    if reasons != {"libcdio returned none"}:
        fail(f"image_reports_isrc: the disc ISRC reasons are {reasons!r}; "
             f"with the bit reported, the ISRC is asked for and this image "
             f"has none")


def sc_disc_mcn_always():
    """`Disc MCN:` is printed always, since .35, with a reason when there is
    no code (our round 38 lap 3 S17, accepted in Platterpus's lap 4 S11 and
    read by their 0.7.127). It printed only a code before, so a disc with
    none, a driver that cannot read one and a failed capabilities query all
    printed no line. Each form is checked as the whole line, and in its place,
    directly after `CDDB ID:` under -N:

      * a cue with no CATALOG: `none (libcdio returned none)`;
      * libcdio returning a code: the code;
      * thirteen zeros: `none (libcdio returned an all-zero MCN)`, named as
        what libcdio returned, as an all-zero ISRC is;
      * an empty string: `none (libcdio returned an empty MCN)`;
      * the image shim clearing READ_MCN: `unknown (the driver does not
        report reading MCN)`;
      * the shim failing the capabilities query: `unknown (capabilities query
        failed)`.

    The code, the zeros and the empty string come from the image shim's
    CRIP_IMAGE_MCN, not a cue's CATALOG line: libcdio 2.1 returns a CATALOG's
    code, and Fedora's libcdio 2.3.0 returned none for the same cue (#127's
    fedora job, 2026-11-17), where the program truthfully printed `none
    (libcdio returned none)`. What is tested is that the line says what
    libcdio returned, so the shim sets that. The cue names a .bin of its own,
    named after it: 2.1 opens the one named after the cue whatever its FILE
    line says, and on 2.3.0 every rip exited 74 while the line named
    basic.bin, which this folder lacks.
    """
    d = WORK / "disc_mcn_always"
    d.mkdir(exist_ok=True)
    base = (WORK / "basic.cue").read_text(encoding="utf-8")
    (d / "plain.cue").write_text(
        base.replace('FILE "basic.bin" BINARY', 'FILE "plain.bin" BINARY'),
        encoding="utf-8")
    shutil.copy(WORK / "basic.bin", d / "plain.bin")

    def mcn_line(label, env=None):
        ec, out = crip("-d", d / "plain.cue", "-N", "-A", "-U", "-I",
                       cwd=d, env=env)
        (d / f"{label}.stdout").write_text(out, encoding="utf-8")
        lines = out.splitlines()
        hits = [i for i, l in enumerate(lines) if l.startswith("Disc MCN:")]
        if ec != 0 or len(hits) != 1:
            fail(f"disc_mcn_always: {label}: exit {ec}, {len(hits)} "
                 f"`Disc MCN:` line(s), not 1")
            return None
        i = hits[0]
        if i == 0 or not lines[i - 1].startswith("CDDB ID:"):
            fail(f"disc_mcn_always: {label}: `Disc MCN:` is not directly "
                 f"after `CDDB ID:`")
        return lines[i]

    line = "Disc MCN:       none (libcdio returned none)"
    got = mcn_line("plain")
    if got is not None and got != line:
        fail(f"disc_mcn_always: plain: {got!r}, not {line!r}")

    needs_preload_shim("disc_mcn_always")
    shim = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"disc_mcn_always: the image shim was not built or not passed "
             f"({shim!r})")
        return
    cases = (
        ("CRIP_IMAGE_MCN", "1234567890123", "CRIP_IMAGE_MCN_OUT",
         "Disc MCN:       1234567890123"),
        ("CRIP_IMAGE_MCN", "0000000000000", "CRIP_IMAGE_MCN_OUT",
         "Disc MCN:       none (libcdio returned an all-zero MCN)"),
        ("CRIP_IMAGE_MCN", "", "CRIP_IMAGE_MCN_OUT",
         "Disc MCN:       none (libcdio returned an empty MCN)"),
        ("CRIP_IMAGE_CAP_NO_MCN", "1", "CRIP_IMAGE_CAP_OUT",
         "Disc MCN:       unknown (the driver does not report reading MCN)"),
        ("CRIP_IMAGE_CAP_ERROR", "1", "CRIP_IMAGE_CAP_OUT",
         "Disc MCN:       unknown (capabilities query failed)"),
    )
    for n, (var, value, out_var, line) in enumerate(cases):
        label = f"{var}={value!r}"
        marker = d / f"case{n}.marker"
        env = dict(os.environ, LD_PRELOAD=shim,
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        env[out_var] = str(marker)
        env[var] = value
        got = mcn_line(f"case{n}", env=env)
        if not marker.exists():
            fail(f"disc_mcn_always: {label}: the shim never ran, so the run "
                 f"tests nothing")
        elif got is not None and got != line:
            fail(f"disc_mcn_always: {label}: {got!r}, not {line!r}")

def sc_overread_bounded():
    """Under -O, a frame outside the disc is read once (round 35).

    Through paranoia it was retried to the retry limit with no timeout of
    ours, and on a disc image at -P 0 the read of the first frame past the
    disc never returned: cdio_paranoia_read_limited() spun, through the
    SIGTERM `timeout` sent at 120 s, until killed. Measured before the fix:
    `-s 667 -O` on pregap.cue ran 10 m 21 s. Each such frame is now read once,
    through the cdda layer, a refused one is written as silence, and the
    track block says `    Beyond disc: N of M frames refused (written as
    silence)`. Both offsets are checked, past the end and before the start.

    M is the disc header's own `Overread:`/`Underread:` frame count. The
    audio is compared with the same rip without -O, which writes those frames
    as silence by another path (`Appended:`/`Prepended:`), so a paranoia
    re-seek after a frame read outside the disc that went wrong, shifting
    every later sample, shows as a difference.
    """
    d = WORK / "overread"
    d.mkdir(exist_ok=True)
    # basic.cue starts track 1 at LSN 0, so a negative offset reads before it.
    shutil.copy(FIX / "basic.cue", d / "basic.cue")
    shutil.copy(FIX / "cdda.bin", d / "basic.bin")

    def run(name, *extra):
        out = d / name
        try:
            r = subprocess.run([CRIP, "-d", "basic.cue", "-N", "-A", "-U",
                                "-P", "0", "-o", "pcm", "-D", str(out),
                                "-F", "{track}", "-L", "log", *extra],
                               cwd=d, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=30)
        except subprocess.TimeoutExpired:
            fail(f"overread_bounded: {name} ({' '.join(extra)}) did not "
                 f"finish in 30 s")
            return None
        logp = out / "log.log"
        if r.returncode != 0 or not logp.exists():
            fail(f"overread_bounded: {name} exited {r.returncode}")
            print(r.stdout.decode(errors="replace"))
            return None
        text = logp.read_text(errors="replace", encoding="utf-8")
        blocks = {int(m.group(1)): m.group(0) for m in re.finditer(
            r"^Track (\d+) .*?(?=^Track \d+ |\Z)", text, re.M | re.S)}
        return text, blocks, out

    for offset, edge in (("667", "last"), ("-667", "first")):
        plain = run(f"plain{offset}", "-s", offset)
        over = run(f"over{offset}", "-s", offset, "-O")
        if not plain or not over:
            continue
        text, blocks, out = over
        m = re.search(r"^(?:Over|Under)read:\s+([+-]?\d+) frames", text, re.M)
        if not m or not blocks:
            fail(f"overread_bounded: -s {offset} -O: no `Overread:` frame "
                 f"count or no track blocks in the log")
            continue
        n = abs(int(m.group(1)))
        track = max(blocks) if edge == "last" else min(blocks)
        want = f"    Beyond disc: {n} of {n} frames refused (written as silence)"
        for num, block in sorted(blocks.items()):
            got = re.findall(r"^    Beyond disc: .*$", block, re.M)
            if got != ([want] if num == track else []):
                fail(f"overread_bounded: -s {offset} -O: track {num}'s "
                     f"Beyond disc: line(s) {got!r}, where "
                     f"{[want] if num == track else []!r} is expected")
        rip_errors = ripping_errors(text)
        if not rip_errors or rip_errors[0] != 0:
            fail(f"overread_bounded: -s {offset} -O: {rip_errors!r}; a "
                 f"refused frame outside the disc is not a ripping error")
        if "Frame read failed" in text or "cdio error" in text:
            fail(f"overread_bounded: -s {offset} -O: a frame outside the "
                 f"disc was reported as a failed read")
        for num in sorted(blocks):
            a = (plain[2] / f"{num}.pcm").read_bytes()
            b = (out / f"{num}.pcm").read_bytes()
            if not a.strip(b"\0"):
                fail(f"overread_bounded: -s {offset}: track {num}'s audio is "
                     f"all silence, so the comparison proves nothing")
            elif a != b:
                fail(f"overread_bounded: -s {offset}: track {num}'s audio "
                     f"differs with -O from without it")

    # No frame outside the disc, no line: -O with no offset to overread.
    zero = run("over0", "-s", "0", "-O")
    if zero and "Beyond disc:" in zero[0]:
        fail("overread_bounded: -s 0 -O printed a Beyond disc: line, and no "
             "frame was read outside the disc")


# What each reason a track's disc ISRC read can give says, as the log's
# `Disc ISRC:` line spells it. A reason not listed here fails the scenario
# below, so a new one cannot reach the log without a decision about it.
DISC_ISRC_KIND = {
    "libcdio returned none": "none",
    "libcdio returned an empty ISRC": "none",
    "libcdio returned an all-zero ISRC": "none",
    "the driver does not report reading ISRC": "unknown",
    "the capabilities query failed": "unknown",
    "out of memory": "unknown",
    "not read": "unknown",
}
# The one reason that comes with a code: one the disc returned that is not an
# ISO 3901 code (round 35, our lap 4 S4 and S5). The line prints the code
# where `none` or `unknown` stands, and nothing writes it to a file.
DISC_ISRC_MALFORMED = "not an ISO 3901 code, so not used"
ISO_3901 = re.compile(r"[A-Z]{2}[A-Z0-9]{3}[0-9]{7}")


def sc_disc_isrc_line():
    """The `Disc ISRC:` line, and --prefer-disc-isrc (round 35, TASKS R20).

    `.23` read each track's ISRC from the disc and kept it only in the
    --diagnostics record. The log's `ISRC:` is the Metadata block's, which a
    caller's -t decides, so a reader of the log could not tell the two apart,
    and Platterpus's round 34 lap 2 read theirs as the disc's (our lap 3
    S26). Each audio track block now prints the disc read, and
    --prefer-disc-isrc makes a code the disc returned win over -t, track by
    track.

    AN IMAGE REACHES A DISC ISRC, which sc_diag_record_v8()'s docstring said
    none could: through the imagecap shim the image driver reports the
    capability as libcdio 2.3.0 does, and libcdio then returns a cue sheet's
    ISRC lines. Every check reads a source the line does not share: the cue
    text for the codes, the record's isrc_disc and isrc_disc_reason for the
    line, and each FLAC file's own Vorbis comment for what was written.

    Two of the cue's codes are not ISO 3901 codes (round 35, Platterpus's
    lap 2 S7, our lap 4 S4 and S5): track 3's, which -t overrides, and track
    4's, which nothing does. Neither reaches a file in either mode, and track
    4's does not stop track 5's valid code being written without the option,
    as a `none` would. Which codes are malformed is decided here from the
    standard's pattern, not from the record.
    """
    needs_preload_shim("disc_isrc_line")
    shim = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"disc_isrc_line: the shim was not built or not passed "
             f"({shim!r})")
        return
    marker = WORK / "disc_isrc_line.added"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_IMAGE_CAP_OUT=str(marker),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")

    # libcdio's bincue driver looks for the .bin named after the cue, so the
    # two share a stem. Track 2 has no ISRC line, so the disc gives none.
    # Tracks 3 and 4 carry codes that are not ISO 3901 codes, and libcdio's
    # bincue driver returns a cue's ISRC as written. The fixture is played
    # twice so that five tracks fit.
    d = WORK / "disc_isrc"
    d.mkdir(exist_ok=True)
    cue = ('FILE "isrc.bin" BINARY\n'
           '  TRACK 01 AUDIO\n    ISRC USRC17607839\n'
           '    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n'
           '  TRACK 02 AUDIO\n    INDEX 00 00:04:00\n    INDEX 01 00:05:00\n'
           '  TRACK 03 AUDIO\n    ISRC 1234567890AB\n    INDEX 01 00:07:00\n'
           '  TRACK 04 AUDIO\n    ISRC usrc17607839\n    INDEX 01 00:09:00\n'
           '  TRACK 05 AUDIO\n    ISRC GBAYE0601498\n    INDEX 01 00:11:00\n')
    (d / "isrc.cue").write_text(cue, encoding="utf-8")
    (d / "isrc.bin").write_bytes((FIX / "cdda.bin").read_bytes() * 2)
    disc, n = {}, 0
    for line in cue.splitlines():
        if line.strip().startswith("TRACK "):
            n += 1
        elif line.strip().startswith("ISRC "):
            disc[n] = line.split()[1]
    passed = {1: "AAAAA0000001", 2: "BBBBB0000002", 3: "CCCCC0000003"}
    usable = {n: c for n, c in disc.items() if ISO_3901.fullmatch(c)}
    tracks = range(1, n + 1)
    if sorted(disc) != [1, 3, 4, 5] or sorted(usable) != [1, 5]:
        fail(f"disc_isrc_line: the cue's codes {disc} are not the ones this "
             f"scenario is written for")
        return

    results = {}
    for prefer in (False, True):
        name = "prefer" if prefer else "plain"
        marker.unlink(missing_ok=True)
        rec = d / f"{name}.json"
        outdir = d / f"out_{name}"
        ec, out = crip("-d", "isrc.cue", "-N", "-A", "-U", "-s", "0",
                       "-P", "0", "-o", "flac", "-D", outdir, "-F", "{track}",
                       "-L", "log", "--diagnostics", rec,
                       *[a for k, v in passed.items()
                         for a in ("-t", f"{k}=isrc={v}")],
                       *(["--prefer-disc-isrc"] if prefer else []),
                       cwd=d, env=env)
        (WORK / f"disc_isrc_{name}.stdout").write_text(out, encoding="utf-8")
        if not marker.exists():
            fail(f"disc_isrc_line: {name}: the shim never added the "
                 f"capability, so the rip reads no ISRC")
            return
        if ec != 0:
            fail(f"disc_isrc_line: {name}: the rip exited {ec}, not 0")
            print(out)
            return
        logp = outdir / "log.log"
        blocks = {int(m.group(1)): m.group(0) for m in re.finditer(
            r"^Track (\d+) .*?(?=^Track \d+ |\Z)",
            logp.read_text(errors="replace", encoding="utf-8"), re.M | re.S)}
        try:
            ts = {tr["number"]: tr for tr in
                  json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"]}
        except (OSError, ValueError, KeyError, TypeError) as e:
            fail(f"disc_isrc_line: {name}: no readable --diagnostics "
                 f"record: {e}")
            return
        written = {}
        for num in tracks:
            tr, block = ts.get(num), blocks.get(num, "")
            if tr is None:
                fail(f"disc_isrc_line: {name}: track {num} is not in the record")
                continue
            if tr["isrc_disc"] != disc.get(num):
                fail(f"disc_isrc_line: {name}: track {num} isrc_disc "
                     f"{tr['isrc_disc']!r}, and the cue gives "
                     f"{disc.get(num)!r}")
            # /11 (our round 36 lap 10 S12, Platterpus's lap 11 S7): a code
            # libcdio took from the image's own cue sheet, sending no
            # command, is `disc image`, and a track with none has none.
            want_read = "disc image" if disc.get(num) else None
            if tr.get("isrc_disc_read") != want_read:
                fail(f"disc_isrc_line: {name}: track {num} isrc_disc_read "
                     f"{tr.get('isrc_disc_read')!r}, where {want_read!r} is "
                     f"expected of {'a code' if want_read else 'no code'} "
                     f"from a cue sheet")
            # /11: the record's kept_read_began is the block's `Kept read
            # began:`, the line our round 36 lap 4 S13 added for the same
            # instant.
            kept = re.findall(r"^    Kept read began:    (\S+)$", block, re.M)
            if [tr.get("kept_read_began")] != kept:
                fail(f"disc_isrc_line: {name}: track {num} kept_read_began "
                     f"{tr.get('kept_read_began')!r}, and the block says {kept!r}")
            reason = tr["isrc_disc_reason"]
            if num in disc and num not in usable:
                if reason != DISC_ISRC_MALFORMED:
                    fail(f"disc_isrc_line: {name}: track {num}'s code "
                         f"{disc[num]!r} is not an ISO 3901 code, and the "
                         f"record's reason is {reason!r}")
                    continue
                want = f"{tr['isrc_disc']} ({reason})"
            elif tr["isrc_disc"]:
                if reason is not None:
                    fail(f"disc_isrc_line: {name}: track {num}'s code "
                         f"{tr['isrc_disc']!r} is an ISO 3901 code, and the "
                         f"record gives the reason {reason!r}")
                want = tr["isrc_disc"]
            elif reason in DISC_ISRC_KIND:
                want = f"{DISC_ISRC_KIND[reason]} ({reason})"
            else:
                fail(f"disc_isrc_line: track {num}: reason {reason!r} has no "
                     f"entry in DISC_ISRC_KIND, so what the line should say "
                     f"is undecided")
                continue
            lines = re.findall(r"^  Disc ISRC:     (.*)$", block, re.M)
            if lines != [want]:
                fail(f"disc_isrc_line: {name}: track {num}'s Disc ISRC "
                     f"line(s) {lines!r}; the record says {want!r}")
            tags = flac_vorbis_comments(outdir / f"{num}.flac")
            in_file = (tags.get("ISRC") or [None])[0] if tags else None
            meta = re.findall(r"^    ISRC:\s+(\S+)$", block, re.M)
            if meta != ([in_file] if in_file else []):
                fail(f"disc_isrc_line: {name}: track {num}'s Metadata ISRC: "
                     f"{meta!r}, and its file carries {in_file!r}")
            written[num] = in_file
        # The disc's code over -t, with the option or without it since .35,
        # which made the option a no-op (our round 41 lap 3 S22, Platterpus's
        # lap 4 S14); a track whose disc gave none keeps -t's. A code that is
        # not an ISO 3901 code is never written: -t's stands, or nothing.
        want_written = {num: (usable[num] if num in usable
                              else passed.get(num))
                        for num in tracks}
        if written != want_written:
            fail(f"disc_isrc_line: {name}: the files carry {written}, where "
                 f"{want_written} is expected")
        results[name] = written
    # The option is accepted and changes nothing, and the disc's code does
    # displace one -t gave: not vacuous, since -t named every track.
    if results.get("plain") != results.get("prefer"):
        fail(f"disc_isrc_line: --prefer-disc-isrc, a no-op since .35, changed "
             f"what the files carry ({results})")
    # Its help says so, the qualifier the malformed codes above need: `is
    # always used` was more than the rip does (US-47, our round 43 lap 1 S5)
    _, helptext = crip("--help")
    row = help_words(helptext).get("--prefer-disc-isrc", (None, ""))[1]
    if "where it is valid ISO 3901" not in row or "always" in row:
        fail(f"disc_isrc_line: --help's --prefer-disc-isrc row is {row!r}; want "
             f"one saying the disc's ISRC is used where it is valid ISO 3901, "
             f"not always")
    if not any(passed.get(n) and usable.get(n) and passed[n] != usable[n]
               and results.get("plain", {}).get(n) == usable[n]
               for n in tracks):
        fail(f"disc_isrc_line: no track shows the disc's code displacing "
             f"-t's, so the run proves nothing ({results})")

    # Without the shim, the read this libcdio gives an image, from the record.
    rec = WORK / "disc_isrc_noshim.json"
    rip("disc_isrc_noshim", "pregap.cue", "--diagnostics", rec)
    try:
        ts = json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        fail(f"disc_isrc_line: no readable record without the shim: {e}")
        return
    got = re.findall(r"^  Disc ISRC:     (.*)$",
                     (WORK / "out_disc_isrc_noshim" / "log.log").read_text(encoding="utf-8"),
                     re.M)
    want = [tr["isrc_disc"] or
            f"{DISC_ISRC_KIND.get(tr['isrc_disc_reason'], '?')} "
            f"({tr['isrc_disc_reason']})" for tr in ts]
    if got != want or len(got) != 3:
        fail(f"disc_isrc_line: without the shim the lines are {got!r}, and "
             f"the record says {want!r}")

def sc_probe_runs_open_no_logfile():
    """`-I`, `-J` and `-f` open no logfile, and P2 says so.

    Platterpus's round 30 lap 6 S14 asked whether `Drive offset of %c%i found
    (confidence: %i)!` is stable, because their acceptance run's section O now
    reads it. It is a P2 line, and P2 said every line in it reaches both stdout
    and the logfile. A `-f` run returns from its search before
    `cyanrip_log_init()`, and `-I` and `-J` skip that call by design, so on
    those runs every P2 line reaches stdout only. P2 now says which runs open
    no logfile. This checks the runs and the sentence together, so neither can
    move without the other failing here.

    `-f` forces the AccurateRip lookup on. Its proxy is pointed at a closed
    local port so the run cannot depend on the network: a lookup that fails
    and one that finds nothing both end before a logfile would open.
    """
    offline = dict(os.environ)
    for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY",
              "all_proxy", "ALL_PROXY"):
        offline[k] = "http://127.0.0.1:9"
    offline.pop("no_proxy", None)
    offline.pop("NO_PROXY", None)
    # Round 30: each mode's footer says what the run was, where it said
    # `aborted` of both. -I prints no footer at all. The search here finds no
    # offset, since no fixture's disc is in AccurateRip, and from round 30 it
    # exits 1 for it, by the operator's word of 2026-10-05: the exit code says
    # whether the search succeeded. docs/seam-commands.md §7 records the exit
    # code, and the shared document moves with it in the same change.
    runs = (("-I", ("-I", "-N", "-A", "-U"), "DiscID:", 0, None),
            ("-J", ("-J", "-N", "-A", "-U"), "DiscID:", 0,
             "Rip completed:  no (cue sheet only, 0 of 2 tracks)"),
            ("-f", ("-f", "-N"), "Searching for the drive offset", 1,
             "Rip completed:  no (offset search only, 0 of 2 tracks)"))
    for flag, args, witness, want_ec, footer in runs:
        d = WORK / f"nolog_{flag[1:]}"
        d.mkdir()
        ec, out = crip("-d", WORK / "basic.cue", *args, "-D", d / "out",
                       cwd=d, env=offline)
        if ec != want_ec:
            fail(f"probe_runs_open_no_logfile: {flag} exited {ec}, not {want_ec}")
            print(out)
            continue
        if witness not in out:
            fail(f"probe_runs_open_no_logfile: {flag} printed no {witness!r}, "
                 f"so it did not run the mode this checks")
            continue
        lines = out.splitlines()
        if footer and footer not in lines:
            got = [ln for ln in lines if ln.startswith("Rip completed:")]
            fail(f"probe_runs_open_no_logfile: {flag}'s footer is not {footer!r}; "
                 f"got {got}")
        if any("(aborted," in ln for ln in lines):
            fail(f"probe_runs_open_no_logfile: {flag} says `aborted` of a run "
                 f"that did what it was asked")
        logs = sorted(p.relative_to(d).as_posix() for p in d.rglob("*.log"))
        if logs:
            fail(f"probe_runs_open_no_logfile: a {flag} run wrote {logs}; P2 "
                 f"says it opens no logfile, so one of the two is now wrong")
        if flag == "-J" and not list(d.rglob("*.cue")):
            fail("probe_runs_open_no_logfile: the -J run wrote no cue sheet, so "
                 "an empty folder proves nothing about its logfile")

    contract = (ROOT / "PROVIDER-CONTRACT.md").read_text(encoding="utf-8")
    m = re.search(r"^## P2 - [^\n]*\n(.*?)^\| File:line", contract, re.S | re.M)
    if not m:
        fail("probe_runs_open_no_logfile: PROVIDER-CONTRACT.md has no P2 "
             "preamble before its table")
        return
    preamble = " ".join(m.group(1).split())
    if "stdout only" not in preamble or not all(
            f"`{f}`" in preamble for f in ("-I", "-J", "-f")):
        fail(f"probe_runs_open_no_logfile: P2's preamble does not say that "
             f"-I, -J and -f runs print to stdout only: {preamble[:300]!r}")


def sc_contract_exit_codes():
    """Every exit code the binary actually produces must be in P4.

    THE DEFECT THIS EXISTS FOR. P4's table was literal strings inside the
    generator -- one row read *"1, Every failure, without exception"* -- while
    the binary had just gained five distinct `--verify-log` codes, declared at
    column 0 as HANDSHAKE-BREAKING in the same round. The `Distinct exit values`
    line below the table WAS derived and found only `1`, so a generated document
    contradicted itself in one section and neither half matched the program.
    Platterpus found it by reading the delivered contract against our own lap
    (round 12 lap 2 §E1); nothing here noticed, because nothing here had ever
    compared the contract to a running binary.

    So this does the comparison the generator cannot: seam-rules S-9, limits are
    established by RUNNING the binary. The generator reads source and can only
    be as right as its parsing; this runs the real thing and asserts P4 is a
    superset of what came back.

    Superset, not equality, and the asymmetry is deliberate. A code P4 declares
    but no scenario here reaches is not a defect -- most failure paths need a
    drive. A code the binary returns and P4 omits is a consumer told the wrong
    thing, which is the only direction that hurts.
    """
    contract = ROOT / "PROVIDER-CONTRACT.md"
    if not contract.exists():
        fail("contract_exit_codes: PROVIDER-CONTRACT.md is missing")
        return

    text = contract.read_text(encoding="utf-8")
    section = re.search(r"^## P4 .*?(?=^## P5 )", text, re.M | re.S)
    if not section:
        fail("contract_exit_codes: no P4 section")
        return
    declared = {int(m) for m in re.findall(r"^\| `(\d+)` \|", section.group(0),
                                           re.M)}
    # `128 + quit_signal` is a value per signal (round 35): the base declares
    # 128 + 1 to 128 + 64, the signals Linux numbers, and nothing past them.
    for base in re.findall(r"^\| `(\d+) \+ [a-z_]+` \|", section.group(0), re.M):
        declared |= {int(base) + n for n in range(1, 65)}
    if not declared:
        fail("contract_exit_codes: P4 declares no codes at all -- a check that "
             "can be satisfied by finding nothing is the failure it guards")
        return

    rip("basic", "basic.cue")
    log = WORK / "out_basic" / "log.log"
    body = log.read_text(encoding="utf-8")

    tampered = WORK / "ec_tampered.log"
    tampered.write_text(body.replace("Ripping errors: 0", "Ripping errors: 1"), encoding="utf-8")
    truncated = WORK / "ec_truncated.log"
    truncated.write_text(body[:body.index("Log FUN512:")], encoding="utf-8")
    appended = WORK / "ec_appended.log"
    appended.write_text(body + "\n[addendum]\n", encoding="utf-8")

    # One invocation per class we can reach without a drive. Named rather than
    # globbed, so adding a class is a visible act.
    probes = [
        ("valid log",       ["--verify-log", log]),
        ("mismatched log",  ["--verify-log", tampered]),
        ("footerless log",  ["--verify-log", truncated]),
        ("appended log",    ["--verify-log", appended]),
        ("unreadable log",  ["--verify-log", WORK / "ec_absent.log"]),
        ("refused argv",    ["--verify-log"]),
        ("version",         ["--version"]),
        ("help",            ["--help"]),
        ("-I and -J",       ["-d", WORK / "basic.cue", "-I", "-J", "-N", "-A",
                             "-U", "-s", "0"]),
        ("no device",       ["-d", WORK / "ec_no_such_device", "-I", "-N"]),
    ]

    observed = {}
    for what, argv in probes:
        observed.setdefault(crip(*argv)[0], []).append(what)

    missing = sorted(set(observed) - declared)
    if missing:
        fail(f"contract_exit_codes: the binary returns "
             f"{ {c: observed[c] for c in missing} } and P4 does not declare "
             f"{missing}. P4 declares {sorted(declared)}. A generated contract "
             f"that omits a code the program returns tells a consumer the wrong "
             f"thing about a failure it will actually see.")

    # And the check must not be passable by a P4 that declares nothing useful:
    # if the probes above only ever produced one code, this scenario proves
    # nothing about discrimination and should say so rather than pass quietly.
    if len(observed) < 2:
        fail(f"contract_exit_codes: every probe returned {sorted(observed)} -- "
             f"this cannot discriminate, so its result means nothing")


def sc_contract_build():
    # The contract must describe THIS tree's version, not the previous one.
    #
    # This is the check for a defect that shipped in six of this fork's seven
    # version bumps -- 5bc654d is the only exception, because its contract had been
    # regenerated one commit earlier from a tree already carrying the new
    # string, so this check passes there.
    # `tools/gen-provider-contract.py` reads the *built binary*
    # and refuses on a dirty tree, so the contract can never be regenerated in
    # the same commit as a version bump -- the bump has to be committed before
    # a clean build exists to derive from. The consequence went unnoticed:
    #
    #     c5fb909  meson.build beta.2   contract says beta.1
    #     e61e75a  meson.build beta.3   contract says beta.2
    #     f5e11ba  meson.build beta.4   contract says beta.3
    #
    # Every beta note then published "PROVIDER-CONTRACT.md @ <release commit>",
    # so a consumer following those instructions checked out a tree whose
    # contract described the build before the one they had just compiled --
    # wrong anchor, wrong coverart string, six wrong `cyanrip_log.c` line
    # numbers. Found by an adversarial re-read, not by any check.
    #
    # The fix is procedural (pin the artifacts commit, not the release commit)
    # and procedure rots, so this is the thing that fails when it does. It is
    # pure text on purpose: no build, no network, no git, so it runs in a
    # tarball and on a dirty tree, which is exactly where --check cannot.
    version = re.search(r"^\s*version:\s*'([^']+)'", (ROOT / "meson.build").read_text(encoding="utf-8"),
                        re.M)
    if not version:
        fail("contract_build: no version in meson.build")
        return

    contract = (ROOT / "PROVIDER-CONTRACT.md").read_text(encoding="utf-8")
    build = re.search(r"^Build: `cyanrip (\S+)", contract, re.M)
    if not build:
        fail("contract_build: PROVIDER-CONTRACT.md has no `Build:` line -- "
             "the generator's output shape changed and this check is stale")
    elif build.group(1) != version.group(1):
        fail(f"contract_build: PROVIDER-CONTRACT.md describes "
             f"{build.group(1)!r} but this tree is {version.group(1)!r}. "
             "Rebuild from a clean tree and regenerate; do not publish this "
             "commit as a pin.")

    # And the CONTENT half, which the version check cannot reach: a contract
    # generated from a different tree describes different line numbers and can
    # be missing whole log lines while its version string is right.
    #
    # Round 8, Platterpus's 2026-08-14 hand-off §4/§5: the contract shipped with
    # round-8 lap 1 was the regeneration from one commit BEFORE the log change
    # the same lap announced, so it published a retired wording and omitted the
    # live one -- and its version string gave nothing away.
    #
    # Their diagnosis was that `--check` does not compare the Build banner.
    # Measured here rather than accepted: `--check` regenerates and diffs the
    # WHOLE file, banner included, and a doctored banner fails it. So the check
    # was not blind; it simply was not run again after the later commits, and
    # nothing tied the lap's claim about which build generated the file to the
    # file. This is that tie, and it is deliberately the pure-text kind: no
    # build, no network, so it runs in a tarball and on a dirty tree, which is
    # exactly where `--check` refuses to.
    #
    # Imports the generator's own hash rather than reimplementing it. Two
    # readers of one record that can disagree is the defect both gates exist to
    # prevent.
    spec = importlib.util.spec_from_file_location(
        "gpc", ROOT / "tools" / "gen-provider-contract.py")
    gpc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gpc)
    # Its SRC is relative and it documents "run from the repository root".
    # meson runs this from build/, where `src/` is the GENERATED header
    # directory -- a real directory with real files, so the hash came out
    # different rather than erroring, and the check failed for a reason that
    # had nothing to do with the contract. Point it at the tree explicitly.
    gpc.SRC = str(ROOT / "src")

    anchor = re.search(r"^\*\*Source anchor:\*\* `sha256/16 = ([0-9a-f]+)`",
                       contract, re.M)
    if not anchor:
        fail("contract_build: PROVIDER-CONTRACT.md has no source anchor -- "
             "every file:line in it is unverifiable")
    elif anchor.group(1) != gpc.source_hash():
        fail(f"contract_build: PROVIDER-CONTRACT.md's source anchor is "
             f"{anchor.group(1)} but src/ hashes to {gpc.source_hash()}. It "
             "was generated from a different tree, so its line numbers cite "
             "source that is not this source. Regenerate.")

    # And P8b names the fields the records carry, no fewer and no more. It is
    # read from the golden reference's record and the interrupted sample's, so
    # a contract made before those two has the last build's fields: `.43`'s
    # first listed `filled_in_frames.silent`, renamed the same day, and passed
    # everything here (its second reader, 2026-12-29).
    here = os.getcwd()
    os.chdir(ROOT)
    try:
        records, missing = gpc.diag_records(CRIP)
    finally:
        os.chdir(here)
    seen = {}
    for _, _, record in records:
        gpc.diag_walk(record, "", seen)
    table = contract.partition("### P8b - Every field")[2].partition("\n### ")[0]
    listed = set(re.findall(r"^\| `([^`]+)` \|", table, re.M))
    if missing or len(listed) < 100:
        fail(f"contract_build: {len(listed)} fields in P8b, {missing} not read, so nothing was compared")
    elif listed != set(seen):
        fail(f"contract_build: P8b lists {sorted(listed - set(seen))[:6]}, which no record has, and "
             f"not {sorted(set(seen) - listed)[:6]}. Make the golden reference and the interrupted "
             "sample first, and then the contract.")


def sc_contract_json_current():
    """PROVIDER-CONTRACT.JSON IS WHAT THIS BINARY AND THIS TREE GIVE.

    US-10, our round 44 lap 3 S15: P1 for a program, one entry per option in
    --help's order, with its type, whether it takes a value, its range, its
    default as --help prints it, its path from seam-commands.md, and its
    help. Rendered here by the generator's own function from the binary under
    test, the commit normalised as --check does, so the committed file cannot
    lag the options. And each option --help lists is in it, once.
    """
    spec = importlib.util.spec_from_file_location(
        "gpc_json", ROOT / "tools" / "gen-provider-contract.py")
    gpc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gpc)
    gpc.SRC = str(ROOT / "src")
    text = gpc.contract_json(CRIP)
    have = (ROOT / "PROVIDER-CONTRACT.json").read_text(encoding="utf-8")
    norm = lambda s: re.sub(r'("commit": )"[^"]*"', r'\1"<commit>"', s)
    if norm(have) != norm(text):
        fail("contract_json_current: PROVIDER-CONTRACT.json is not what this "
             "binary renders; regenerate with tools/gen-provider-contract.py "
             "--json > PROVIDER-CONTRACT.json")
    helptext = subprocess.run([CRIP, "--help"], capture_output=True, text=True,
                              encoding="utf-8", timeout=60).stdout
    listed = re.findall(r"^    (--[a-z0-9-]+)", helptext, re.M)
    doc = json.loads(have)
    longs = [o["long"] for o in doc["options"]]
    # Non-trivial, and one entry each, in --help's order
    if len(listed) < 40 or longs != listed:
        fail(f"contract_json_current: {len(longs)} options in the file, "
             f"{len(listed)} in --help, or not in its order")


def sc_format_guard():
    # Every cyanrip_log() format string is compiler-checked, and stays that way.
    #
    # It was not until now. -Wformat only inspects functions the compiler knows
    # are printf-like, and cyanrip_log() carried no such annotation, so not one
    # of this program's format strings had ever been checked -- in a program
    # whose output is an archival record. Adding av_printf_format() to the
    # declaration surfaced six live mismatches in the tree, none of which
    # changed a byte of output on x86-64 (measured: the golden reference is
    # unchanged), and all of which were the same shape as defects that had
    # already reached a logfile: a -t argument that printed adjacent process
    # memory into FLAC tags, the log and the cue, at exit 0.
    #
    # Two things have to hold, and they fail independently, so both are checked
    # here:
    #
    #   1. the annotation is present, so the compiler looks at all, and
    #   2. -Werror=format is set, so what it sees stops a build rather than
    #      scrolling past in a wall of ninja output.
    #
    # Removing either one puts the program back to unchecked while every test
    # in this suite still passes -- which is precisely why this is a test and
    # not a comment. The control compile is not decoration: without it, a probe
    # that fails because the include paths are wrong reads exactly like a probe
    # that fails because the guard worked.
    import shlex

    build_dir = Path(CRIP).resolve().parent.parent
    compdb = build_dir / "compile_commands.json"
    if not compdb.exists():
        skip(f"no {compdb} -- the guard is a property of the compile, and "
             "there is nothing here to reproduce the compile from")

    entry = next((e for e in json.loads(compdb.read_text(encoding="utf-8"))
                  if e.get("file", "").endswith("src/cyanrip_log.c")), None)
    if entry is None:
        skip("compile_commands.json has no entry for src/cyanrip_log.c")

    argv, drop_next = [], False
    for a in shlex.split(entry["command"])[1:]:
        if drop_next:
            drop_next = False
            continue
        if a in ("-o", "-MQ", "-MF"):
            drop_next = True
            continue
        if a in ("-MD", "-MMD") or a == entry["file"] or a.endswith(".c"):
            continue
        argv.append(a)
    cc = shlex.split(entry["command"])[0]

    def compiles(body, name):
        src = WORK / f"fmtprobe_{name}.c"
        src.write_text('#include "cyanrip_log.h"\n'
                       "void crip_format_probe(void);\n"
                       "void crip_format_probe(void)\n{\n"
                       f"    {body}\n}}\n", encoding="utf-8")
        r = subprocess.run([cc, *argv, "-fsyntax-only", str(src)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           cwd=entry["directory"], timeout=60)
        return r.returncode, r.stdout.decode(errors="replace")

    ec, out = compiles('cyanrip_log(NULL, 0, "%s\\n", "ok");', "control")
    if ec != 0:
        fail("format_guard: a CORRECT cyanrip_log() call does not compile with "
             f"the project's own flags, so this scenario cannot discriminate: {out.strip()!r}")
        return

    # Too few arguments: the class that reads whatever is next on the stack and
    # prints it into a file nobody can re-measure.
    ec, out = compiles('cyanrip_log(NULL, 0, "%s\\n");', "missing_arg")
    if ec == 0:
        fail("format_guard: a cyanrip_log() format string with more conversions "
             "than arguments compiled cleanly. Either av_printf_format() is "
             "missing from the declaration in src/cyanrip_log.h or "
             "-Werror=format is missing from src/meson.build; the program's "
             "format strings are unchecked again.")
    elif "format" not in out:
        fail(f"format_guard: the bad call failed to compile, but not for a "
             f"format reason -- the proof is not clean: {out.strip()!r}")

    # Wrong type: the class that prints a wrong number into the record.
    ec, out = compiles('cyanrip_log(NULL, 0, "%d\\n", "not an int");', "wrong_type")
    if ec == 0:
        fail("format_guard: a cyanrip_log() call passing char* to %d compiled "
             "cleanly -- type mismatches are unchecked.")


def sc_version_matrix():
    # P6 of the provider contract is the one section that is STATED, not
    # derived: it describes upstream builds, which the generator cannot
    # introspect. The sentence it replaced -- "prefer --version, it has never
    # changed and never will" -- was false, lived in a generated document, and
    # was quoted into a handshake lap as a recommendation before a build
    # disproved it.
    #
    # So the two upstream claims are re-checked here from git. This cannot
    # rebuild 0.9.3 on every run, but it can fail when the commits P6 cites
    # stop saying what P6 says they say, which is the drift that would make the
    # section quietly wrong again.
    contract = (ROOT / "PROVIDER-CONTRACT.md").read_text(encoding="utf-8")
    if "## P6 - Version flags across the stock line" not in contract:
        fail("version_matrix: P6 is missing from the contract")
        return

    def git(*args):
        r = subprocess.run(["git", "-C", str(ROOT), *args],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=60)
        return r.returncode, r.stdout.decode(errors="replace")

    if git("rev-parse", "--git-dir")[0] != 0:
        # A source tarball has no history, so P6's upstream citations cannot be
        # resolved here at all. That is "the check could not run", not "the
        # check failed", and reporting it as a failure made a correct beta.8
        # tarball show a red suite on extraction -- a false alarm in exactly
        # the delivery path git-archive support was added to enable.
        # Still not silent: meson counts it under Skipped.
        skip("version_matrix: not a git checkout (source tarball?), so P6's "
             "upstream citations cannot be resolved. P6 is UNVERIFIED here -- "
             "run this from a clone to check it")

    # Claim 1: pre-genopt parses with getopt and has no long options at all.
    ec, pre = git("show", "442de2a^:src/cyanrip_main.c")
    if ec != 0:
        fail("version_matrix: 442de2a^ is unreachable; P6 cites it")
    else:
        if "getopt_long" in pre:
            fail("version_matrix: 442de2a^ uses getopt_long -- P6 says it has "
                 "no long options, so --version might be accepted after all")
        m = re.search(r'getopt\(argc, argv, "([^"]+)"', pre)
        if not m:
            fail("version_matrix: no getopt() optstring at 442de2a^ -- "
                 "P6's account of how it parses is stale")
        elif "V" not in m.group(1):
            fail(f"version_matrix: 442de2a^ optstring {m.group(1)!r} has no "
                 "'V' -- P6 says -V is its version flag")

    # Claim 2: genopt onward has no -V in the option table. Checked against
    # upstream master rather than our tree, because ours restores it.
    #
    # `master` is a local branch here and a remote-tracking ref in a fresh
    # clone: `git clone` creates a local branch only for the remote's HEAD,
    # which is platterpus-fork. So this failed for every consumer who cloned
    # the repository and passed for us, and both betas shipped a note claiming
    # 28/28 from a clean checkout on the strength of a tree that happened to
    # have the branch. Try each spelling and fail only when none resolves --
    # an absent ref is still a refusal, never a silent skip.
    for ref in ("master", "origin/master", "refs/remotes/origin/master"):
        ec, post = git("show", f"{ref}:src/cyanrip_main.c")
        if ec == 0:
            break
    if ec != 0:
        fail("version_matrix: upstream master is unreachable under any of "
             "master, origin/master, refs/remotes/origin/master; P6 cites it")
    elif re.search(r'GEN_OPT_\w+\([^)]*"V"', post):
        fail("version_matrix: upstream master has a -V option now -- P6 says "
             "genopt dropped it, and our -V alias is described as fork-only")

    # Claim 3, the fork's own row, which IS derivable: all three spellings work
    # here. sc_cli already asserts they agree; this asserts P6's row matches.
    for flag in ("--version", "-V", "-v"):
        if crip(flag)[0] != 0:
            fail(f"version_matrix: P6 says this fork accepts {flag}, and it "
                 "exits non-zero")


def sc_diagnostics():
    # The machine-readable record. What it is *for* is the runs that produce no
    # logfile at all -- a refusal writes nothing to disk, so a consumer that
    # archives artifacts rather than terminals cannot say why a rip did not
    # happen. Every check below is about that, not about the happy path.
    diag = WORK / "diag.json"

    # 1. Off by default. An unconditional extra file would break a consumer
    #    asserting the exact set of files a rip produces -- sc_cue_only is one.
    rip("nodiag", "basic.cue")
    stray = [p.name for p in (WORK / "out_nodiag").iterdir()
             if p.suffix == ".json"]
    if stray:
        fail(f"diagnostics: wrote {stray} without being asked")

    # 2. A normal rip: valid JSON, and the structured facts are the *measured*
    #    ones. Parsed with json.load, so a malformed file fails here rather
    #    than in the consumer.
    rip("diag", "basic.cue", "--diagnostics", diag)
    try:
        d = json.loads(diag.read_text(encoding="utf-8"))
    except Exception as e:
        fail(f"diagnostics: file is not valid JSON: {e}")
        return

    # /8 from round 32 (our lap 1 S10, Platterpus's lap 2 S7): every field an
    # addition, each checked in sc_diag_record_v8(). /9 from the upstream sync
    # of 2026-10-12 adds data_ripped, checked in sc_data_track_completed().
    # /10 from round 35 adds paranoia_all_reads and error_positions, checked
    # in sc_bad_sector() and tests/diagrecord.c. /11 from round 36 adds
    # isrc_disc_read and kept_read_began, checked in sc_disc_isrc_line().
    # /12 from round 38 adds block_crcs, checked in sc_block_crcs(). /13, for
    # +platterpus.30, adds reads, checked in sc_every_read() and
    # tests/diagrecord.c. /14, for +platterpus.33, adds drive_declared's
    # read_performance, which only a drive answers: tests/diagrecord.c. /15,
    # for +platterpus.37, adds failed_reads, checked in sc_failed_reads(). /16,
    # for +platterpus.38, adds the drive's state at open and exit and a time
    # on each read, announced in our round 45 lap 1 S20 (2) and accepted in
    # Platterpus's lap 2 S16: sc_drive_state_at_exit(), sc_read_c2(),
    # sc_failed_reads() and tests/diagrecord.c.
    if d.get("schema") != "cyanrip-diagnostics/19":
        fail(f"diagnostics: schema is {d.get('schema')!r}")

    # TWO INSTANTS, AND THEY MUST BE TWO. The record is written from atexit, so
    # a single timestamp would name when the process ENDED while a reader took
    # it for when the rip HAPPENED -- event time and processing time collapsed,
    # which is the defect this project already found in its own log.
    #
    # Round 15 lap 14 §5 item 7 named this half ("the --diagnostics record carries no wall
    # clock at all") and the fix that shipped addressed only the two log lines.
    # A record whose reason to exist is the runs that open NO LOGFILE could say
    # what happened and never when.
    stamps = {}
    for key in ("started_at", "finished_at"):
        v = d.get(key)
        if not isinstance(v, str):
            fail(f"diagnostics: {key} is {v!r}, not a string")
            continue
        # An OFFSET, not a bare wall clock. `...T18:06:33` is ISO SHAPED and
        # names no instant; two rips in different zones cannot be ordered.
        m = re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d([+-]\d\d:\d\d|Z)$", v)
        if not m:
            fail(f"diagnostics: {key} = {v!r} names no instant -- it must "
                 "carry a UTC offset or Z")
        else:
            stamps[key] = v

    # ...and they must ORDER. That is deterministic and is what a consumer acts
    # on: a record whose finish precedes its start is unusable whatever else it
    # says.
    if len(stamps) == 2:
        from datetime import datetime
        a = datetime.fromisoformat(stamps["started_at"].replace("Z", "+00:00"))
        b = datetime.fromisoformat(stamps["finished_at"].replace("Z", "+00:00"))
        if b < a:
            fail(f"diagnostics: finished_at {stamps['finished_at']} is before "
                 f"started_at {stamps['started_at']}")

        # WHETHER THEY ARE TWO INDEPENDENT CAPTURES CANNOT BE FORCED HERE, and
        # saying so is the point. The values are second-resolution and no rip
        # this suite can drive takes a second: measured, the slowest is `-Z 30`
        # on pregap.cue at 0.81 s, and 0.81 s crosses a second boundary by luck
        # rather than by guarantee. So an equal pair is exactly what a correct
        # implementation produces here, and it is also what one value written
        # twice under two names would produce. This assertion cannot separate
        # them and does not pretend to.
        if a == b:
            # ...but a COMMITTED artifact may already show them apart. The
            # interrupted sample is one real rip stopped by SIGTERM part way
            # through, which takes over a second, so its two stamps have been
            # observed to differ. Reading it turns this from "cannot tell" into
            # a measurement whenever the artifact supports one -- and when it
            # does not, this still says so rather than passing quietly.
            observed = None
            sj = ROOT / "docs" / "sample-interrupted.diagnostics.json"
            if sj.exists():
                try:
                    s = json.loads(sj.read_text(encoding="utf-8"))
                    if (isinstance(s.get("started_at"), str)
                            and isinstance(s.get("finished_at"), str)
                            and s["started_at"] != s["finished_at"]):
                        observed = (s["started_at"], s["finished_at"])
                except ValueError:
                    pass
            if observed:
                note(f"diagnostics: this rip is too fast to separate the two "
                     f"instants, but docs/sample-interrupted.diagnostics.json "
                     f"shows them apart ({observed[0]} -> {observed[1]}), so "
                     f"they are two captures and not one value written twice")
            else:
                unprobed("diagnostics: started_at and finished_at are equal, "
                         "which a fast rip makes expected -- so this run does "
                         "not establish that they are two independent "
                         "captures. No committed record shows them apart "
                         "either. Only a rip exceeding one second can, and "
                         "none this suite drives does.")

    # So the independence is asserted STRUCTURALLY instead, which is a weaker
    # claim honestly labelled rather than a stronger one nobody measured. Two
    # distinct call sites, one of them in crip_diag_enable() -- if a later edit
    # collapsed them to a single capture, the record would carry one instant
    # under two names and every behavioural check above would still pass.
    diag_src = (ROOT / "src" / "diagnostics.c").read_text(encoding="utf-8")
    if diag_src.count("crip_iso8601_now(") != 2:
        fail(f"diagnostics: crip_iso8601_now() appears "
             f"{diag_src.count('crip_iso8601_now(')} times in diagnostics.c; "
             "started_at and finished_at must be two separate captures")
    enable = diag_src[diag_src.find("void crip_diag_enable("):]
    enable = enable[:enable.find("\n}\n")]
    if "crip_iso8601_now(" not in enable:
        fail("diagnostics: started_at is not captured in crip_diag_enable(), "
             "so it does not name when the run began")
    if d.get("exit_code") != 0:
        fail(f"diagnostics: exit_code {d.get('exit_code')!r} for a clean rip")
    if d.get("rip", {}).get("tracks_completed") != 2:
        fail(f"diagnostics: tracks_completed {d.get('rip', {}).get('tracks_completed')!r}")

    # A rip that finished says so twice, and the two are separate facts: the
    # bool says no signal arrived, and interrupted_by is null rather than
    # absent. `is not None` and `not in d` would read the same for a consumer
    # using .get(), which is how an absence of an interruption becomes
    # indistinguishable from a field nobody wrote.
    if d.get("rip", {}).get("interrupted") is not False:
        fail("diagnostics: interrupted must be false for a completed rip")
    if "interrupted_by" not in d.get("rip", {}):
        fail("diagnostics: interrupted_by must be present, null, not absent")
    elif d["rip"]["interrupted_by"] is not None:
        fail(f"diagnostics: interrupted_by is "
             f"{d['rip']['interrupted_by']!r} for a completed rip")

    # The other side of the audio_ripped discriminator, checked here so it
    # cannot be satisfied by a build that reports false for everything. A rip
    # that finished must report every track ripped, WITH its checksum.
    states = d.get("rip", {}).get("track_state") or []
    if len(states) != 2:
        fail(f"diagnostics: {len(states)} track_state entries for a 2-track disc")
    for st in states:
        if not st or st.get("audio_ripped") is not True:
            fail(f"diagnostics: {st!r} did not report audio_ripped on a rip "
                 f"that completed")
        elif st.get("eac_crc") is None:
            fail(f"diagnostics: track {st.get('number')!r} finished but "
                 f"publishes no checksum")

    # No severity is claimed anywhere, and the file says so rather than leaving
    # a consumer to read the absence of the field as "nothing here was
    # serious". Classifying by wording is the defect the provider contract's
    # fatal inventory already shipped once.
    if d.get("messages_are_classified") is not False:
        fail("diagnostics: messages_are_classified must be present and false")

    # Progress is collapsed by modelling the terminal, not by matching text.
    # Without that, one rip is thousands of near-identical lines; the check is
    # that a bounded rip stays bounded and the *last* state of the line lives.
    msgs = d.get("messages", [])
    if len(msgs) > 400:
        fail(f"diagnostics: {len(msgs)} messages for a 2-track rip -- "
             "progress rewrites are not being collapsed")
    if not any("Rip completed:  yes" in m for m in msgs):
        fail("diagnostics: the rip's own completion line is missing")
    if any(m.startswith("\r") or "\r" in m for m in msgs):
        fail("diagnostics: a message still contains a carriage return")

    # 3. The point of the feature. A refusal that opens no logfile must still
    #    leave a record, with the reason in it.
    #
    #    -J with -I is used because it is decided from the argument table
    #    alone: no disc, no network. The first version of this check used the
    #    no-metadata refusal, which reaches that state via a MusicBrainz
    #    lookup -- so what it asserted depended on whether the lookup failed by
    #    not-found or by timeout, and it failed once in a way that did not
    #    reproduce. A check whose result depends on the network is not
    #    evidence about this program.
    refusal = WORK / "refusal.json"
    ec, out = crip("-J", "-I", "-D", WORK / "out_refusal", "--diagnostics", refusal)
    if ec == 0:
        fail("diagnostics: -J with -I stopped refusing -- probe is stale")
    if (WORK / "out_refusal").exists():
        logs = list((WORK / "out_refusal").glob("*.log"))
        if logs:
            fail(f"diagnostics: refusal wrote a logfile {logs} -- probe is stale, "
                 "this case is meant to have no log at all")
    if not refusal.exists():
        fail("diagnostics: no record written for a run that wrote no log")
    else:
        r = json.loads(refusal.read_text(encoding="utf-8"))
        if r.get("exit_code") != 64 or ec != 64:
            fail(f"diagnostics: refusal exited {ec} and recorded exit_code "
                 f"{r.get('exit_code')!r}; an argument refused is 64")
        if not any("cannot be used with -I" in m for m in r.get("messages", [])):
            fail(f"diagnostics: the refusal's reason is not in the record: "
                 f"{r.get('messages')}")

    # 4. An error raised *inside libcdio* must reach the record. Left alone,
    #    libcdio prints to stderr and exits the process itself, so cyanrip
    #    never sees the only message explaining the failure.
    cdio = WORK / "cdio.json"
    ec, out = crip("-d", WORK / "no-such-image.cue", "-N", "-o", "flac",
                   "--diagnostics", cdio)
    if ec == 0:
        fail("diagnostics: opening a nonexistent CUE succeeded -- probe is stale")
    if not cdio.exists():
        fail("diagnostics: no record written for a libcdio-terminated run")
    else:
        c = json.loads(cdio.read_text(encoding="utf-8"))
        if not any("libcdio" in m for m in c.get("messages", [])):
            fail(f"diagnostics: libcdio's own message is not in the record: "
                 f"{c.get('messages')}")
        # libcdio's error is the disc or drive layer's: 74, in the exit status
        # and in the record its handler writes before exiting (round 35).
        if ec != 74 or c.get("exit_code") != 74:
            fail(f"diagnostics: a libcdio-terminated run exited {ec} and "
                 f"recorded exit_code {c.get('exit_code')!r}; want 74 for both")
        # rip is null, not absent: "no disc was ever opened" and "a disc with
        # no tracks" are different claims.
        if "rip" not in c or c["rip"] is not None:
            fail(f"diagnostics: rip should be null when no disc was opened, "
                 f"got {c.get('rip')!r}")

    # 5. An argument-parsing failure happens before the option table is read,
    #    so -j has to be found by a pre-pass or these runs stay unrecorded.
    #    This is the exact shape of the -V incident: a parse error that read to
    #    a consumer as "cyanrip is not installed".
    argf = WORK / "argfail.json"
    ec, out = crip("--not-a-real-flag", "--diagnostics", argf)
    if ec == 0:
        fail("diagnostics: an unknown flag was accepted -- probe is stale")
    if not argf.exists():
        fail("diagnostics: no record written for an argument-parsing failure")
    else:
        a = json.loads(argf.read_text(encoding="utf-8"))
        if a.get("exit_code") != 64 or ec != 64:
            fail(f"diagnostics: argfail exited {ec} and recorded exit_code "
                 f"{a.get('exit_code')!r}; a flag this build lacks is 64")
        if not any("Unknown option --not-a-real-flag." in m
                   for m in a.get("messages", [])):
            fail(f"diagnostics: genopt's own error is not in the record: "
                 f"{a.get('messages')}")


def _line_shape(line):
    """A line's SHAPE: every alphanumeric run collapsed, punctuation kept.

    Values legitimately differ between two rips of the same fixture -- a
    checksum, a duration, a wall clock -- so comparing them would make this
    test fail for the wrong reason every time. Collapsing each alphanumeric run
    to a single `w` keeps exactly what a consumer's parser depends on: the
    labels, the punctuation, the field order and the SEPARATORS.

    Collapsing the run rather than mapping digit-to-9 and letter-to-a is
    deliberate. `EAC CRC32: 1A2B3C4D` and `EAC CRC32: 12345678` are the same
    line and differ under a per-character map, so that map would report a
    format change on every second run.

    What it still catches is the thing that went wrong: `2026-09-06T02:49:54`
    and `2026-09-06T02:49:54+00:00` have different shapes.
    """
    # AN OPAQUE BLOB CARRIES NO FORMAT INFORMATION, and treating it as
    # structure made this check fail on every run. `Log FUN512:` is a base64
    # digest over the log: two of them differ not only in their characters but
    # in WHERE the punctuation falls, so the shapes differ every time even
    # though the line's format is identical.
    #
    # A run of 16 or more base64url characters collapses to one token. The
    # bound is what keeps the timestamp -- the thing this check exists to
    # catch -- out of it: `2026-09-06T23:04:45+00:00` contains colons, which
    # are not in the class, and its longest qualifying run is 13 characters.
    line = re.sub(r"[A-Za-z0-9+/=._-]{16,}", "B", line)

    out, i = [], 0
    while i < len(line):
        c = line[i]
        if c.isalnum():
            while i < len(line) and line[i].isalnum():
                i += 1
            out.append("w")
        elif c.isspace():
            while i < len(line) and line[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(c)
            i += 1
    return "".join(out)


def sc_golden_reference_matches_a_fresh_rip():
    """The shipped reference must still describe what the binary emits.

    THE GAP THIS CLOSES, and it was open for a real change.
    sc_golden_reference_is_from_a_clean_build() checks the reference's banner
    for a -dirty marker and for THIS TREE'S VERSION. Both are worth checking
    and neither says anything about the reference's FORMAT. So when item 7
    added a UTC offset to `Ripping finished at`, the reference went on carrying
    a bare `2026-09-06T02:49:54`, described a binary that no longer existed,
    and the whole suite stayed green -- while the reference is the artifact
    Platterpus diffs against and the only one they can see.

    "A reference log guards only the paths it exercises" is already in this
    project's rules. This is that one level up: it guarded no format at all.

    The rip is driven from the reference's OWN `Invoked as:` line, so the
    comparison cannot silently drift onto different options -- which is how a
    previous regeneration dropped `-Z` and removed the whole secure-re-read
    surface from the artifact both sides check against.
    """
    ref_path = ROOT / "docs" / "golden-reference.log"
    if not ref_path.exists():
        fail("golden_shape: the reference is missing")
        return
    ref = ref_path.read_text(encoding="utf-8")

    m = re.search(r"^Invoked as:\s+(\S+)\s+(.*)$", ref, re.M)
    if not m:
        fail("golden_shape: the reference has no `Invoked as:` line, so the "
             "rip it records cannot be reproduced")
        return
    args = shlex.split(m.group(2))
    # The binary is this tree's; everything else in that line is relative to
    # the directory the rip ran in, which is what `cwd=` reproduces.
    for f in ("pregap.cue", "cdda.bin"):
        src = FIX / f
        if src.exists():
            shutil.copy(src, WORK / f)
    # pregap.cue's FILE names its own .bin; copy it under that name too.
    if (FIX / "cdda.bin").exists():
        shutil.copy(FIX / "cdda.bin", WORK / "pregap.bin")

    ec, _ = crip(*args, cwd=WORK)
    fresh_path = WORK / "o" / "reference.log"
    if ec != 0 or not fresh_path.exists():
        fail(f"golden_shape: re-running the reference's own argv exited {ec} "
             f"and wrote no log -- the recorded invocation no longer works")
        return
    fresh = fresh_path.read_text(encoding="utf-8")

    # The reference describes one library set, and a rip made with another
    # differs in text those libraries write (CI's macOS job, on libcdio 2.4
    # and FFmpeg 9.0.1). Decided by gen-golden-reference.py's own parser, so
    # the two golden checks cannot disagree about when they apply.
    spec = importlib.util.spec_from_file_location(
        "gen_golden", ROOT / "tools" / "gen-golden-reference.py")
    gen_golden = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen_golden)
    mismatch = gen_golden.library_mismatch(ref, fresh)
    if mismatch:
        skip(f"golden_shape: not compared: {mismatch}")

    # A RELEASED build writes two lines differently, by design: `Handshake:`
    # ends `-- released build`, and the disclaimer line under it says the
    # declaration was not verified (crip_log_identity()). The reference is an
    # unreleased build's, so CI's `-Ddeclare_released=true` jobs failed here on
    # their first run while the format had not moved. Those two lines go back
    # to the unreleased shape and the rest is compared as before -- but only
    # when the same run's own record says the build is released, because a
    # build that is not, printing that it is, is a defect and not a variant.
    lines = fresh.splitlines()
    at = next((i for i, l in enumerate(lines) if l.startswith("Handshake:")),
              None)
    if at is not None and lines[at].endswith(" -- released build"):
        # Where the recorded argv put the record, which is beside `o` from
        # `.36`: inside it, a folder the rip makes, the path is refused
        # before the drive opens (UX F16)
        if "--diagnostics" not in args[:-1]:
            fail("golden_shape: the log says released build and the "
                 "reference's argv writes no record to ask")
            return
        rec = args[args.index("--diagnostics") + 1]
        try:
            declared = json.loads((WORK / rec)
                                  .read_text(encoding="utf-8"))["cyanrip"][
                                      "released_build_declared"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            fail(f"golden_shape: the log says released build and the run's "
                 f"own record cannot say whether it is: {e}")
            return
        if declared is not True:
            fail(f"golden_shape: the log says released build and the run's "
                 f"record says released_build_declared {declared!r}")
            return
        disclaimer = "(declared at build time, not verified by cyanrip)"
        if at + 1 >= len(lines) or lines[at + 1].strip() != disclaimer:
            fail("golden_shape: a released build's Handshake: line is not "
                 f"followed by its disclaimer, {disclaimer!r}")
            return
        lines[at] = lines[at][:-len(" -- released build")] + \
            " -- NOT a released build"
        lines[at + 1] = UNDECLARED_QUALIFIER
        fresh = "\n".join(lines) + "\n"
        note("golden_shape: this build is released; its two release lines "
             "were compared in the unreleased shape the reference records")
    elif (at is not None and at + 1 < len(lines)
          and lines[at + 1] == WITHDRAWN_QUALIFIER):
        # Declared, and withdrawn because git reported changes: the tree's
        # state, which sc_handshake() holds, not the log's format.
        if os.environ.get("CYANRIP_DECLARED_RELEASED") != "1":
            fail("golden_shape: an undeclared build says its declaration was "
                 "withdrawn")
            return
        lines[at + 1] = UNDECLARED_QUALIFIER
        fresh = "\n".join(lines) + "\n"
        note("golden_shape: this build was declared and withdrawn on a "
             "changed tree; its qualifier was compared in the undeclared "
             "shape the reference records")

    # A `-dirty` marker is a property of the TREE, not of the log format, and
    # it is already sc_golden_reference_is_from_a_clean_build()'s job. Left in,
    # the banner's shape differs on any working tree with an uncommitted change
    # and this check reports a format change that has not happened.
    def shapes(text):
        return [_line_shape(l.replace("-dirty", "")) for l in text.splitlines()]

    a, b = shapes(ref), shapes(fresh)

    # A floor, so a comparison of two nearly-empty documents cannot pass by
    # agreeing about nothing.
    if len(a) < 60 or len(b) < 60:
        fail(f"golden_shape: {len(a)} reference lines against {len(b)} fresh "
             "-- one of these is not a full rip log")
        return

    if len(a) != len(b):
        fail(f"golden_shape: the reference has {len(a)} lines and a fresh rip "
             f"of its own argv has {len(b)} -- a line was added or removed and "
             "the reference was not regenerated")

    ref_lines, fresh_lines = ref.splitlines(), fresh.splitlines()
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            fail(f"golden_shape: line {i + 1} changed shape and the reference "
                 f"was not regenerated.\n         reference: "
                 f"{ref_lines[i][:80]!r}\n         fresh:     "
                 f"{fresh_lines[i][:80]!r}")
            return          # the first one is the finding; the rest are noise


def sc_golden_reference_is_from_a_clean_build():
    # The shipped reference must name a build someone else can reproduce. A
    # -dirty banner means it was generated from a tree with uncommitted
    # changes, so its SHA does not describe the binary that wrote it -- which
    # is exactly what A9's marker was added to expose, and it caught a
    # reference committed that way rather than a hypothetical one.
    ref = ROOT / "docs" / "golden-reference.log"
    if not ref.exists():
        fail("golden reference is missing")
        return
    first = ref.read_text(encoding="utf-8").splitlines()[0]
    if "-dirty" in first:
        fail(f"golden reference was generated from a dirty tree: {first!r}")
    if not re.match(r"^cyanrip \S+ \(platterpus-fork-g[0-9a-f]{7,}\)$", first):
        fail(f"golden reference banner is not the expected shape: {first!r}")

    # ...and it must describe THIS tree's version, exactly as contract_build
    # requires of PROVIDER-CONTRACT.md. That check existed for the contract and
    # not for the reference, so beta.8 shipped a reference generated at beta.7
    # and nothing complained -- the same "generated artifact lags its
    # generator" shape Platterpus filed against us in round 7 lap 31 §H, which
    # we fixed for the contract and left open here. A consumer diffing against
    # this file cannot see our test output; the banner is all they have.
    ref_ver = re.match(r"^cyanrip (\S+) ", first)
    tree_ver = re.search(r"^\s*version:\s*'([^']+)'",
                         (ROOT / "meson.build").read_text(encoding="utf-8"), re.M)
    if not tree_ver:
        fail("golden reference: no version in meson.build")
    elif ref_ver and ref_ver.group(1) != tree_ver.group(1):
        fail(f"golden reference describes {ref_ver.group(1)!r} but this tree "
             f"is {tree_ver.group(1)!r}. Regenerate it from a clean build and "
             "name that build in a lap; do not publish this commit as a pin.")

    # The companion diagnostics record ships beside it and must describe the
    # SAME run. Two reference artifacts that drifted apart would be worse than
    # one: a consumer would reconcile them and one of the two would be wrong,
    # with nothing saying which.
    dj = ROOT / "docs" / "golden-reference.diagnostics.json"
    if not dj.exists():
        fail("golden diagnostics record is missing")
        return
    try:
        d = json.loads(dj.read_text(encoding="utf-8"))
    except Exception as e:
        fail(f"golden diagnostics record is not valid JSON: {e}")
        return

    # The build that PRODUCED the reference must be named somewhere a reader
    # can find it, not only the commit it was committed at.
    #
    # Those are always different commits and always will be: the fix builds the
    # binary, a later commit checks in the regenerated artifact, and a file can
    # never name a build that contains itself. Laps 12 and 14 each named the
    # reference by its commit-at -- 70dcf19, f00cb2b -- while the banners said
    # ceca8bc and 486dce3, and lap 14 stated outright that the number it gave
    # was "the build of the artifact this lap is about". It was not. Platterpus
    # caught it as the third instance of one shape: a build tag names a commit,
    # it does not name what was built.
    #
    # No git here: asserting the pairing is recorded is what makes it
    # checkable in a tarball too, and it is the practice, not the ancestry,
    # that went wrong.
    banner_sha = re.search(r"platterpus-fork-g([0-9a-f]{7,})", first)
    if not banner_sha:
        fail(f"golden reference banner has no build tag: {first!r}")
    else:
        sha = banner_sha.group(1)
        # Laps OR the changelog. The rule is that the pairing is written down
        # somewhere a reader can find it; the original check hardcoded laps as
        # the only such place, which quietly assumed every regeneration happens
        # inside a round.
        #
        # A RELEASE regeneration does not. The reference is regenerated at the
        # version bump, which by CLAUDE.md's own ordering happens AFTER the
        # round that authorised the release has closed -- and the closing lap
        # is pinned as sent, so it cannot be edited to name a build that did
        # not exist when it was written. Found by hitting it: the
        # +platterpus.6 release regenerated at bde52d2 and no lap could ever
        # name it.
        #
        # Changelog.md is the right second home rather than a loophole -- it is
        # where a release's provenance belongs, it is durable, and it is what a
        # consumer reads. The property is unchanged: the generating build must
        # be named, and "generated by X, committed at Y" must both appear.
        #
        # TWO CHECKS, NOT ONE, AND THE SECOND EXISTS BECAUSE THE FIRST IS
        # SATISFIED BY THE DOCUMENT BEING WRONG. `sha in text` asks only "did
        # anyone type these seven characters", while the thing that decays is
        # the PREDICATE beside them. Measured 2026-09-18: every genuine mention
        # of the banner build was removed from `Changelog.md` and replaced with
        # "The golden reference was NOT generated by <sha>; that commit is
        # unrelated to it" -- and this check PASSED. It was satisfied by a
        # sentence denying the exact claim it exists to verify.
        #
        # Found by running the grep Platterpus handed us in round 21 lap 4 §H3,
        # where the same shape had bitten their standing-status currency gate:
        # *a currency gate that matches on an identifier rather than on the
        # claim about it is satisfied by the very sentence it was written to
        # catch.* Their remedy cites our own round-6 rule back at us -- where a
        # check matches on a label, make it also require the subject; the label
        # answers "did they name it", the content answers "did they write it",
        # and only the pair is a check.
        #
        # BOTH ARE KEPT, for the reason they kept both of theirs: the first
        # catches a build no document mentions at all, the second catches one a
        # document mentions while claiming something else about it. Neither
        # subsumes the other.
        homes = list((ROOT / "docs" / "handshake").glob("round-*.md"))
        homes.append(ROOT / "Changelog.md")
        named = any(p.exists() and sha in p.read_text(encoding="utf-8") for p in homes)
        if not named:
            fail(f"nothing names {sha}, the build that produced the golden "
                 "reference -- name both it and the commit the reference is "
                 "committed at, in a handshake lap or in Changelog.md")
        else:
            # The claim, not the token. A window rather than the single line,
            # because the pairing is a sentence and prose wraps: the failure
            # this guards is a stale or contradicting predicate, not a line
            # break. `committed at` is required too, because that is the half
            # this test can never verify itself -- naming it is the author's
            # undertaking and the message has always demanded it.
            claimed = False
            for home in homes:
                if not home.exists():
                    continue
                lines = home.read_text(encoding="utf-8").splitlines()
                for i, line in enumerate(lines):
                    if sha not in line:
                        continue
                    window = " ".join(lines[i:i + 3]).lower()
                    # BOTH SPELLINGS OF THE SECOND HALF. `CLAUDE.md`'s canonical
                    # form is "generated by X, committed at Y", but the entry
                    # already in `Changelog.md` for the previous regeneration
                    # says "committed IN the commit carrying this entry" -- and
                    # it is making exactly the claim this asserts. A check that
                    # accepts one spelling of a correct statement and rejects
                    # the other is the near-miss pattern defect pointing the
                    # wrong way: it would force the prose to change to suit the
                    # test rather than assert a property. The property is that
                    # the author named where it LANDED as well as what BUILT
                    # it; "at" and "in" both do that, and neither weakens the
                    # pairing, because `generated by` is still required beside
                    # it. Found 2026-09-18 when the round-21 close needed a new
                    # entry and the neighbouring one would not have passed.
                    landed = "committed at" in window or "committed in" in window
                    if "generated by" in window and landed:
                        claimed = True
                        break
                if claimed:
                    break
            if not claimed:
                fail(f"{sha} is named somewhere, but no document CLAIMS it -- "
                     "the golden reference's build must appear in a "
                     "'generated by X, committed at Y' sentence, not merely as "
                     "a string. A mention that says anything else, or nothing, "
                     "satisfies the check above and means nothing")

    want_vcs = re.search(r"platterpus-fork-g(\S+)\)$", first)
    if want_vcs and d.get("cyanrip", {}).get("vcs") != want_vcs.group(1):
        fail(f"golden pair disagree on the build: log says "
             f"{want_vcs.group(1)!r}, diagnostics says "
             f"{d.get('cyanrip', {}).get('vcs')!r}")

    # The fields a consumer will key on. Listed by name so that removing one
    # fails here rather than in Platterpus.
    for key in ("schema", "cyanrip", "invocation", "exit_code", "read_stalls",
                "rip", "messages", "messages_are_classified",
                "messages_dropped"):
        if key not in d:
            fail(f"golden diagnostics record has no {key!r} field")
    if d.get("messages_dropped"):
        fail(f"golden diagnostics record dropped {d['messages_dropped']} "
             "message(s) -- it is not a complete reference")


def sc_reference():
    sc_golden_reference_is_from_a_clean_build()
    # The golden reference sent to a consumer guards only the paths it
    # exercises, and coverage is lost by dropping a *flag*, not by changing a
    # fixture. Round 5's reference silently lost the secure-re-read surface and
    # every over-full-scale peak because -Z and -G were omitted -- the fixture
    # audio had a true peak above 0 dBFS the whole time.
    rip("ref", "pregap.cue", "-Z", "2", "-G")
    log = (WORK / "out_ref" / "log.log").read_text(encoding="utf-8")

    for pat, what in ((r"^Repeating ripping \(\d+ out of \d+", "-Z repeat line"),
                      (r"^Done; \(\d+ out of \d+", "-Z convergence line"),
                      (r"EAC CRC32:\s+[0-9A-F]{8} \(after \d+ rips\)", "rip-count suffix"),
                      (r"^\s+Secure re-read:\s+converged after \d+ reads", "secure verdict")):
        if not re.search(pat, log, re.M):
            fail(f"reference: {what} missing -- -Z coverage lost")

    # The checksum the repeat loop prints is the track's EAC CRC32 for the
    # same read. It printed the running CRC before its final XOR, the
    # complement, found by Platterpus in round 28 lap 9 S9. Every track here
    # converges, so each Done; line's checksum is the kept read's, and the
    # track block that follows it prints that read's EAC CRC32.
    done = re.findall(r"^Done; \(\d+ out of \d+ matches for current checksum "
                      r"([0-9A-F]{8})\)$", log, re.M)
    crcs = re.findall(r"^\s+EAC CRC32:\s+([0-9A-F]{8})", log, re.M)
    if not done or done != crcs:
        fail(f"reference: the repeat loop printed checksums {done} and the "
             f"track blocks {crcs}; each converged read's must be its "
             f"track's EAC CRC32")

    # An intersample peak above full scale must survive into the tags, or the
    # consumer's >1.0 reconciliation path is never exercised.
    peaks = [float(m) for m in
             re.findall(r"REPLAYGAIN_TRACK_PEAK:\s+([\d.]+)", log)]
    if not peaks:
        fail("reference: no REPLAYGAIN_TRACK_PEAK -- -G coverage lost")
    elif max(peaks) <= 1.0:
        fail(f"reference: no over-full-scale peak (max {max(peaks)}) -- "
             "true peak above 0 dBFS is not exercised")


def sc_filed_rig_is_mappable():
    """A filed rig bundle must map back to what was delivered.

    ROUND 16 LAP 14 §C. We renamed Platterpus's 2026-09-10 logs when filing
    them -- their names carry spaces, a timestamp, a build tag and a
    parenthesised `(EAC-compatible)` suffix, and those were shortened. The
    bytes were preserved; the mapping was not recorded anywhere.

    IT HAD A MEASURED CONSEQUENCE. Their verify_log_surface.py excluded their
    OWN EAC exports by NAME. Over their bundle that worked; over our filed copy
    it did not, because `*.eac.log` is a THIRD spelling of one artifact -- so 43
    lines of their own export were reported as evidence that our log format had
    moved. Renaming is a change to an artifact even when every byte survives.

    The README now carries the mapping, derived by hashing each filed file and
    looking that hash up among the bundle's originals. This asserts the table
    still describes the directory: every log present, every hash current, no
    row for a file that is gone. It cannot check the DELIVERED names -- the
    tarball is not in the repository, which is exactly why the table is.
    """
    # EVERY FILING WITH A rips/ DIRECTORY, derived from the tree. This listed
    # three bundles by name, so the six filed after 2026-09-22 carried no
    # mapping at all for a week and nothing noticed; backfilled 2026-09-29
    # from their archives, with seven older ones. An exemption names why its
    # mapping cannot be derived, and goes stale the moment it can.
    exempt = {
        "rig-2026-08-26-d9c058c": "its archive was handed to an earlier "
                                  "session and is not held in this one, so its "
                                  "mapping cannot be derived from it",
    }
    # Every filing with a rips/ directory, in this checkout or on the evidence
    # branch (HR-2), read through tools/evidence.py.
    store = _evidence_store()
    filings = sorted(f.split("/")[1] for f in store.folders()
                     if f.startswith("docs/rig-")
                     and any(p.startswith(f + "/rips/") for p in store.files(f)))
    unfetched = []
    if len(filings) < 10:
        fail(f"filed_rig_is_mappable: only {len(filings)} filings found, so the "
             f"glob moved and this is checking almost nothing")
    for name in filings:
        if name in exempt:
            print(f"note: filed_rig_is_mappable: {name} not checked: {exempt[name]}")
            continue
        if f"docs/{name}/SHA256SUMS.as-sent" in store.files(f"docs/{name}"):
            _sent_names_hold(store, f"docs/{name}", unfetched)
            continue
        _mapping_holds(store, f"docs/{name}", unfetched)
    _evidence_unfetched("filed_rig_is_mappable", unfetched)
    for name, why in exempt.items():
        readme = ROOT / "docs" / name / "README.md"
        if name not in filings:
            fail(f"filed_rig_is_mappable: {name} is exempt and is not a filing")
        elif readme.exists() and "| filed here | as delivered" in readme.read_text(encoding="utf-8"):
            fail(f"filed_rig_is_mappable: {name} now carries a mapping, so its "
                 f"exemption ({why}) is stale")


def _sent_names_hold(store, folder, unfetched):
    """A filing that kept every name as delivered has nothing to map, and holds
    the sender's own hash list instead (rig-2026-12-26c-9559c6f, the first): each
    log under rips/ is in it, by its path, with the hash it was sent with."""
    data = _read_evidence(store, f"{folder}/SHA256SUMS.as-sent", unfetched)
    if data is None:
        return
    sent = dict(reversed(line.split("  ", 1)) for line in data.decode("utf-8").splitlines())
    logs = {p[len(folder) + 1:] for p in store.files(f"{folder}/rips") if p.endswith(".log")}
    want = {p for p in sent if p.startswith("rips/") and p.endswith(".log")}
    if not logs or logs != want:
        fail(f"{folder}: {len(logs)} logs filed under rips/, {len(want)} sent, and they "
             f"differ in {sorted(logs ^ want)[:3]}")
    for p in sorted(logs & want):
        data = _read_evidence(store, f"{folder}/{p}", unfetched)
        if data is not None and hashlib.sha256(data).hexdigest() != sent[p]:
            fail(f"{folder}/{p} is not the file its sender hashed")


def _mapping_holds(store, folder, unfetched):
    readme = f"{folder}/README.md"
    rips = [p for p in store.files(f"{folder}/rips")
            if p.count("/") == 3 and p.endswith(".log")]
    run = folder.split("/")[1]
    if not store.in_tree(readme) and readme not in store.rows or not rips:
        fail(f"{run} is missing")
        return
    data = _read_evidence(store, readme, unfetched)
    if data is None:
        return
    text = data.decode("utf-8")
    rows = dict(re.findall(r"^\| `([^`]+\.log)` \| `[^`]+` \| `([0-9a-f]{16})…` \|$",
                           text, re.M))
    logs = sorted(p.rsplit("/", 1)[1] for p in rips)
    if not rows:
        fail("the README carries no rename mapping -- a filed bundle that "
             "cannot be mapped back to the delivered names is not evidence")
        return
    for name in logs:
        if name not in rows:
            fail(f"{name} is filed but absent from the README's mapping")
            continue
        data = _read_evidence(store, f"{folder}/rips/{name}", unfetched)
        if data is None:
            continue
        got = hashlib.sha256(data).hexdigest()[:16]
        if got != rows[name]:
            fail(f"{name} hashes {got}, the mapping says {rows[name]} -- "
                 f"archived evidence was modified, or the table went stale")
    for name in rows:
        if name not in logs:
            fail(f"the mapping has a row for {name}, which is not in rips/")

    # The two `full acceptance` rips came from two bundle directories with
    # IDENTICAL basenames. Our `-2` suffix is the only thing separating them
    # here, so a mapping that collapsed them would lose a distinction their own
    # names could not carry. Four files, four hashes.
    # A Full run since 2026-09-07 has four (section F's and H's, each with its
    # EAC export); 09-03's predates section H and has two; a partial run has
    # none. Whatever the count, the hashes must be distinct.
    ab = sorted(n for n in logs if "angle-bracket" in n)
    if len(ab) not in (0, 2, 4):
        fail(f"{run}: expected 0, 2 or 4 angle-bracket logs, found {len(ab)}")
    elif len({rows.get(n) for n in ab}) != len(ab):
        fail(f"{run}: the angle-bracket rips do not have {len(ab)} distinct "
             "hashes -- the -2 suffix is load-bearing and something has "
             "collapsed them")


def sc_runa_block_is_complete():
    """The Run A block must name every file the tools it pins actually need.

    THREE VERSIONS OF THIS BLOCK HAVE BEEN WRONG, each found by running it:
      1. it fetched two files and then ran a third (their round-16 lap 10 §D);
      2. it began at `git checkout`, assuming a clone the operator was not
         standing in -- run from a home directory it gave `fatal: not a git
         repository` and never reached the drive;
      3. it omitted `docs/rig-2026-08-05/cyanrip.log`, which a fresh clone does
         NOT have because `master` is a clean mirror of upstream. The grader
         then reports `UNPROBED clause1/compare` and exits 2 -- a wasted rig
         session for a checkout error, found after the drive time.

    Three failures of care is a missing check. The required list is DERIVED from
    the tools' own source, so adding a new dependency to a tool fails this until
    the block names it -- a hardcoded list would rot exactly when it mattered.
    """
    record = ROOT / "docs" / "history" / "ROUND-16-RUN-A.md"
    if not record.exists():
        fail("docs/history/ROUND-16-RUN-A.md is missing")
        return
    text = record.read_text(encoding="utf-8")
    m = re.search(r"```sh\n(.*?)```", text, re.S)
    if not m:
        fail("docs/history/ROUND-16-RUN-A.md carries no shell block for Run A")
        return
    block = m.group(1)

    # A LINE-ANCHORED, UNCOMMENTED command. `"git clone" in block` matched a
    # commented-out clone during this check's own revert-proof, which is the
    # pattern-matches-both-branches defect one level up: the check was written
    # to catch a missing clone and could not tell one from a disabled one.
    if not re.search(r"(?m)^\s*(cd .*&&\s*)?git clone\b", block):
        fail("the Run A block has no live `git clone` -- it assumes a checkout "
             "the operator may not be standing in, which is how it failed on "
             "2026-09-11")

    # DERIVED, not listed: every repo-relative path the pinned grader resolves
    # against ROOT. Today that is its clause-1 reference log. READ AT THE
    # COMMIT THE BLOCK CHECKS OUT, not from this tree: the block pins its tools,
    # and the grader here has moved on (HR-2 points it at a fixture copy of the
    # log, while the one at the pinned commit still reads it under docs/).
    pin = re.search(r"(?m)^\s*git checkout ([0-9a-f]{7,40}) --", block)
    if not pin:
        fail("the Run A block checks nothing out at a commit, so the tools it "
             "runs are whatever the clone's branch holds")
        return
    pin = pin.group(1)
    grader = subprocess.run(["git", "show", f"{pin}:tools/round16-accept.py"],
                            cwd=ROOT, capture_output=True, text=True, timeout=60, encoding="utf-8")
    if grader.returncode != 0:
        skip(f"runa_block_is_complete: commit {pin}, which the Run A block "
             f"checks out, is not in this clone, so its grader cannot be read")
    needed = {"tools/rig-round16.sh", "tools/audio-checksums.py",
              "tools/round16-accept.py"}
    for parts in re.findall(r'ROOT\s*/\s*((?:"[^"]+"\s*/\s*)*"[^"]+")',
                            grader.stdout):
        needed.add("/".join(re.findall(r'"([^"]+)"', parts)))

    for path in sorted(needed):
        if path not in block:
            fail(f"the Run A block never checks out {path}, which the tools it "
                 f"pins need. A fresh clone lands on master and does not have it")

    # And the file must actually be in the tree at the pinned commit, or the
    # block names something the operator cannot fetch.
    for path in sorted(needed):
        if subprocess.run(["git", "cat-file", "-e", f"{pin}:{path}"], cwd=ROOT,
                          capture_output=True, timeout=60).returncode != 0:
            fail(f"{path} is named in the Run A block but is not in the tree "
                 f"at {pin}, which it checks out")


def sc_verify_log():
    # CLI wiring only, the checksum logic itself is unit-tested.
    #
    # Every case below asserts the EXACT exit code, not `!= 0`. Platterpus
    # ask 2 (standing status 2026-08-21): "the ripper was killed mid-write" and
    # "this file was modified" are different findings and only the second is a
    # tamper claim, and until this change both exited 1. A test written as
    # `!= 0` passes just as well with all five collapsed back onto one code,
    # which is exactly the state being fixed -- so the numbers are named here
    # and this is where they become contract.
    rip("basic", "basic.cue")
    log = WORK / "out_basic" / "log.log"
    body = log.read_text(encoding="utf-8")

    tampered = WORK / "tampered.log"
    tampered.write_text(body.replace("Ripping errors: 0", "Ripping errors: 1"), encoding="utf-8")

    # Trailing content must not verify either. Platterpus asked whether it
    # could append an addendum after the checksum line; it cannot, and this
    # locks that answer so it cannot silently become "yes".
    appended = WORK / "appended.log"
    appended.write_text(body + "\n[addendum]\ntrailing content\n", encoding="utf-8")

    # The case ask 2 is actually about, and the one this program manufactures:
    # a log with NO footer, which is what a rip killed mid-write leaves. Built
    # by truncating a real log at its checksum line rather than by writing a
    # fake one, so what is checked is a genuine cyanrip log missing exactly the
    # footer -- a hand-written file could differ in some other way and pass for
    # the wrong reason.
    truncated = WORK / "truncated.log"
    truncated.write_text(body[:body.index("Log FUN512:")], encoding="utf-8")

    cases = [
        ("valid",         log,                        0),
        ("mismatch",      tampered,                   2),
        ("no checksum",   truncated,                  3),
        ("trailing data", appended,                   4),
        ("I/O error",     WORK / "no_such_file.log",  5),
    ]

    observed = {}
    for what, path, want in cases:
        ec, out = crip("--verify-log", path)
        observed[what] = ec
        if ec != want:
            fail(f"verify_log: {what} exited {ec}, expected {want} "
                 f"({out.strip()!r})")

    # The point of the change is that the verdicts DIFFER, and this is asserted
    # over what the binary actually returned rather than over the list of
    # numbers written above -- a set built from the expectations can only ever
    # agree with itself, which is a check satisfied by the thing it is checking.
    if len(set(observed.values())) != len(observed):
        fail(f"verify_log: verdicts share an exit code: {observed}")

    # And a rejected command line has a code no verdict takes, so a modified
    # log is never indistinguishable from an argv cyanrip refused. It is 64
    # from round 35, an argument refused, and was 1 before it; 1, the generic
    # failure, is still taken by no verdict. Checked against a real refusal,
    # so it is a statement about this binary.
    refused = crip("--verify-log")[0]
    if refused != 64:
        fail(f"verify_log: a --verify-log with no argument exited {refused}, "
             f"not 64, an argument refused")
    if refused in observed.values() or 1 in observed.values():
        fail(f"verify_log: a verdict took the refusal's code {refused} or the "
             f"generic 1: {observed}")

    # docs/sample-interrupted.log carries a header explaining what it is, and
    # that header makes two checkable claims about --verify-log: that the file
    # as shipped does NOT verify, and that stripping the header makes the same
    # bytes verify. Both are asserted here, because a claim written into an
    # archival artifact and checked by nobody is the shape this project keeps
    # finding wrong. Same pattern as the rig-log addendum check below: reject
    # the shipped file, and prove the header is the reason.
    sample = ROOT / "docs" / "sample-interrupted.log"
    end = "=== END OF HEADER -- THE LOG ITSELF STARTS ON THE NEXT LINE ===\n"
    if not sample.exists():
        fail("verify_log: the interrupted sample is missing")
    else:
        text = sample.read_text(encoding="utf-8")
        if crip("--verify-log", sample)[0] == 0:
            fail("verify_log: the interrupted sample verified WITH its header "
                 "attached, which its own header says it does not")
        if end not in text:
            fail("verify_log: the interrupted sample has no header marker, so "
                 "the instruction it ships for recovering the log is wrong")
        else:
            stripped = WORK / "sample_stripped.log"
            stripped.write_text(text.split(end, 1)[1], encoding="utf-8")
            ec, out = crip("--verify-log", stripped)
            if ec != 0:
                fail(f"verify_log: the interrupted sample does not verify even "
                     f"with its header removed ({out.strip()!r}) -- the header "
                     f"is then not the reason, and its instructions are wrong")

    # The same rule, against a real artifact rather than one we constructed.
    #
    # The 2026-08-04 rig log came back with a consumer's auto-fix addendum
    # appended after the checksum line, so it no longer verifies -- and the
    # consumer's own integrity check reported the rip fine, because it verified
    # a different file's checksum. Both halves are pinned here: that the shipped
    # file is rejected, and that removing exactly the appended block makes the
    # same bytes verify. The second half is what makes this a finding about the
    # addendum rather than about the log.
    # A byte-for-byte copy of the 2026-08-04 session's log, made before HR-2
    # moved the session to the evidence branch.
    rig = ROOT / "tests" / "fixtures" / "evidence" / "rig-2026-08-04" / "cyanrip.log"
    if not rig.exists():
        fail("rig log evidence is missing")
    else:
        text = rig.read_text(encoding="utf-8")
        if crip("--verify-log", rig)[0] == 0:
            fail("rig log verified -- it carries an addendum after the "
                 "checksum and must not, or finding H1 has silently reverted")

        head, sep, _ = text.partition("\n=====")
        if not sep:
            fail("rig log no longer contains the appended block -- the "
                 "archived evidence was modified")
        else:
            clean = WORK / "rig_stripped.log"
            clean.write_text(head + "\n", encoding="utf-8")
            ec, out = crip("--verify-log", clean)
            if ec != 0:
                fail(f"rig log does not verify even with the addendum removed: "
                     f"{out.strip()!r} -- the addendum is then not the cause, "
                     "and this test's premise is wrong")


def sc_interrupt():
    """A rip stopped by a signal still leaves a complete, checksummed record.

    Platterpus standing status 2026-08-21, ask 1, and it was a real defect
    found by them running a flag for the first time. Before this only SIGINT
    was handled, so a supervising process's kill took the default disposition
    and cyanrip died where it stood: the logfile was cut off mid-sentence with
    no `Log FUN512:` footer, and the --diagnostics record -- which is written from atexit
    and therefore never ran -- was not written at all. -j exists for runs that
    open no logfile, so that lost it exactly where it was most needed, and the
    footerless log is the case Platterpus then has to tell apart from a
    tampered one.

    THREE things are asserted per signal and they fail independently:

      * the exit is graceful and the log carries a VALID checksum footer,
        checked by running --verify-log over it rather than by grepping for
        the marker. A footer that is present and wrong would pass a grep.
      * the log NAMES THE SIGNAL. This is what makes the test discriminate:
        handling only SIGINT (the state before the fix) leaves the SIGTERM
        case failing, and printing a fixed string for both -- the old
        "interrupted by user" -- fails on whichever signal is not that one.
      * the diagnostics record agrees with the log, independently. Two
        surfaces reporting one fact must not be able to drift.

    The rip is made long with -Z rather than with a big fixture, so the
    scenario costs nothing when the signal lands and cannot silently become a
    full rip if the signal is lost: it is killed and reported instead.
    """
    # SIGHUP from round 30 (their lap 2 S22): measured leaving a 54-line log
    # with no footer and no --diagnostics record before it was handled. One that
    # a program inherits ignored is left alone, which is what nohup asks for, so
    # the suite failed here when it was itself started under nohup, until
    # 2026-12-29. Each of the three starts as it would from a terminal now, and
    # the fourth as nohup starts one: it rips to its end.
    for signo, name, hup in ((signal.SIGINT, "SIGINT", signal.SIG_DFL),
                             (signal.SIGTERM, "SIGTERM", signal.SIG_DFL),
                             (signal.SIGHUP, "SIGHUP", signal.SIG_DFL),
                             (signal.SIGHUP, "SIGHUP_IGNORED", signal.SIG_IGN)):
        signal.signal(signal.SIGHUP, hup)
        out = WORK / f"out_int_{name}"
        diag = WORK / f"int_{name}.json"
        stdout = WORK / f"int_{name}.out"

        with stdout.open("wb") as fh:
            p = subprocess.Popen(
                [CRIP, "-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                 "-L", "log", "-M", "sheet", "-Z", "199", "-r", "200",
                 "--diagnostics", diag],
                stdout=fh, stderr=subprocess.STDOUT)

        # Signal only once the rip is demonstrably under way. Signalling on a
        # fixed sleep races the handler's installation, and a signal that
        # arrives before the handler is a DEFAULT-DISPOSITION kill that would
        # then be reported as this fix failing.
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if b"Ripping track" in stdout.read_bytes():
                break
            if p.poll() is not None:
                break
            time.sleep(0.05)
        else:
            p.kill(), p.wait()
            fail(f"interrupt/{name}: rip never started")
            continue

        p.send_signal(signo)
        try:
            ec = p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill(), p.wait()
            fail(f"interrupt/{name}: still running 60s after the signal")
            continue

        if hup == signal.SIG_IGN:
            if ec or b"\nRip completed:  yes (2 of 2 tracks)" not in stdout.read_bytes():
                fail(f"interrupt/{name}: exited {ec}, and a hangup it was started to "
                     f"ignore is to stop nothing: {stdout.read_bytes()[-300:]!r}")
            continue

        # 128 plus the signal, as a shell reports one, after the footer
        # said so (round 35, Platterpus's lap 8 S9).
        if ec != 128 + signo:
            fail(f"interrupt/{name}: exited {ec}, expected {128 + signo}")

        log = out / "log.log"
        if not log.exists():
            fail(f"interrupt/{name}: no logfile was written")
            continue

        vec, vout = crip("--verify-log", log)
        if vec != 0:
            fail(f"interrupt/{name}: the log it left does not verify "
                 f"({vout.strip()!r}) -- an interrupted rip must still close "
                 f"its record")

        want = f"Rip completed:  no (interrupted by {name},"
        if want not in log.read_text(encoding="utf-8"):
            got = [ln for ln in log.read_text(encoding="utf-8").splitlines()
                   if ln.startswith("Rip completed:")]
            fail(f"interrupt/{name}: log says {got!r}, expected {want!r}")

        # WHICH track, from the log alone. Platterpus carried this across two
        # rounds: the --diagnostics record has always answered it and the log has not, so
        # a consumer holding only the log knew a rip stopped after N tracks and
        # not which track the drive was on.
        #
        # This signals once `Ripping track` has appeared, so the read is always
        # in flight and the mid-read arm is the one produced. The other arm --
        # `between tracks, no read in progress` -- needs the signal to land in
        # the writeout window, which nothing here can schedule. It is in the
        # contract, it is UNEXERCISED, and that is said out loud rather than
        # left for a green suite to imply.
        #
        # The track number is cross-checked against the --diagnostics record below rather
        # than hardcoded: two surfaces reporting one fact must not be able to
        # drift, and pinning "track 1" here would pass even if the two
        # disagreed.
        at = re.search(r"^Interrupted at: track (\d+), mid-read$",
                       log.read_text(encoding="utf-8"), re.M)
        if not at:
            got = [ln for ln in log.read_text(encoding="utf-8").splitlines()
                   if ln.startswith("Interrupted at:")]
            fail(f"interrupt/{name}: no mid-read `Interrupted at:` line "
                 f"(found {got!r}). The log names how many tracks finished "
                 f"and must also name the one that did not")

        # `Encoder errors:` COUNTS ONLY TRACKS WHOSE READ COMPLETED, and a
        # partial file is named on a line of its own -- round 28, our lap 1
        # S15 and Platterpus's lap 2 S16. Before `.18` this rip read
        # `Encoder errors: none; 1 track encoded` two lines above `0 of 3
        # tracks`, counting the interrupted track's partial file as a track
        # encoded. Exact lines, derived from the track `Interrupted at:`
        # names, and the partial file checked on disk: the line names a file,
        # so the file is the artifact to assert against.
        text = log.read_text(encoding="utf-8")
        # A cancel is not a ripping error: the image reads without one, so
        # the count is 0. It was 1 until `.29`, the interrupted track itself
        # (our round 38 lap 1 S6 (c), Platterpus's lap 2 S3).
        errs = re.findall(r"^Ripping errors: .*$", text, re.M)
        if errs != ["Ripping errors: 0"]:
            fail(f"interrupt/{name}: {errs!r}; a cancel with no failed read "
                 f"is not a ripping error")
        enc = re.findall(r"^Encoder errors: .*$", text, re.M)
        if enc != ["Encoder errors: not applicable; no whole track was encoded"]:
            fail(f"interrupt/{name}: {enc!r}; no track's read completed, so "
                 f"no whole track was encoded")
        part = re.findall(r"^Partial files:.*$", text, re.M)
        if at:
            want = (f"Partial files:  1 track ({at.group(1)}), read not "
                    f"completed; encoder failures: none")
            if part != [want]:
                fail(f"interrupt/{name}: {part!r}, expected [{want!r}]")
            f = out / f"{at.group(1)}.flac"
            if not f.exists() or f.stat().st_size == 0:
                fail(f"interrupt/{name}: `Partial files:` names track "
                     f"{at.group(1)} and {f.name} is not on disk")

        if not diag.exists():
            fail(f"interrupt/{name}: no diagnostics record -- it is written "
                 f"from atexit, so this means the process did not unwind")
            continue

        d = json.loads(diag.read_text(encoding="utf-8"))
        rip_d = d.get("rip") or {}
        if rip_d.get("interrupted") is not True:
            fail(f"interrupt/{name}: diagnostics interrupted is "
                 f"{rip_d.get('interrupted')!r}")
        if rip_d.get("interrupted_by") != name:
            fail(f"interrupt/{name}: diagnostics interrupted_by is "
                 f"{rip_d.get('interrupted_by')!r}")

        # NO CHECKSUM MAY BE PUBLISHED FOR A TRACK THAT DID NOT FINISH.
        #
        # The track that was in progress has had crip_finalize_checksums() run
        # over its partial read, so eac_crc holds a real number describing
        # audio that is not on disk. Emitting it is a confident wrong field in
        # an archival record, which is worse than a missing one -- and null,
        # not 00000000, because a zero checksum is a value somebody compares
        # against.
        states = rip_d.get("track_state") or []
        if not states:
            fail(f"interrupt/{name}: no per-track state in the record")

        # The log's `Interrupted at:` and the record's per-track state are two
        # surfaces describing one fact. The track the log names must be the
        # first one the record says did not finish.
        if at and states:
            unfinished = [st.get("number") for st in states
                          if st and st.get("audio_ripped") is False]
            if unfinished and int(at.group(1)) != unfinished[0]:
                fail(f"interrupt/{name}: the log says the rip stopped in "
                     f"track {at.group(1)} and the --diagnostics record's first "
                     f"unfinished track is {unfinished[0]}. Two surfaces, one "
                     f"fact, and they disagree")
        for st in states:
            if st is None:
                continue
            if st.get("audio_ripped") is not False:
                continue_ = st.get("audio_ripped")
                fail(f"interrupt/{name}: track {st.get('number')!r} reports "
                     f"audio_ripped={continue_!r}, but no track can have "
                     f"finished -- the rip was stopped during the first one")
            if st.get("eac_crc") is not None:
                fail(f"interrupt/{name}: track {st.get('number')!r} publishes "
                     f"eac_crc {st['eac_crc']!r} for audio that was never "
                     f"written")
            if st.get("crcs_computed") is not False:
                fail(f"interrupt/{name}: track {st.get('number')!r} claims "
                     f"crcs_computed for an unfinished track")

        # The per-track flags and the disc counter must agree. They are set
        # together today; this is what notices if they ever stop being. From
        # /9 a data track copied whole counts too, as data_ripped.
        ripped = sum(1 for st in states
                     if st and (st.get("audio_ripped") or st.get("data_ripped")))
        if ripped != rip_d.get("tracks_completed"):
            fail(f"interrupt/{name}: {ripped} tracks report audio_ripped or "
                 f"data_ripped but the disc says tracks_completed="
                 f"{rip_d.get('tracks_completed')!r}")


def sc_artifacts_are_tracked():
    """Every artifact this suite reads must be IN the repository.

    Third time is a rule. `.gitignore` starts with `*.log`, and docs/ is full of
    files that are artifacts rather than build output, so three of them have now
    been silently excluded: the golden reference, the rig-session logs, and the
    interrupted sample. Each was fixed by adding a negation, which only ever
    helps the file somebody remembered.

    The failure mode is what makes this worth a test rather than a comment. An
    ignored file is still THERE in the working tree, so every check that reads
    it passes locally and forever -- the rig-log case shipped exactly that way,
    with a green suite over a file no clone contained. Nothing fails until
    somebody clones, at which point the tests that read it fail for a reason
    that looks nothing like "the file was never committed".

    So the assertion is against git's index, not the filesystem: presence on
    disk is precisely the evidence that misleads. Untracked and ignored are
    both failures and are reported separately, because "we forgot to add it"
    and ".gitignore ate it" need different fixes.
    """
    if not (ROOT / ".git").exists():
        skip("artifacts_are_tracked: not a git checkout (source tarball)")

    # Named, not globbed. A glob over docs/ would pass by finding nothing if the
    # directory moved, and this is a check that must not be satisfiable by
    # finding nothing.
    artifacts = [
        "docs/golden-reference.log",
        "docs/golden-reference.diagnostics.json",
        "docs/sample-interrupted.log",
        "docs/sample-interrupted.diagnostics.json",
        "PROVIDER-CONTRACT.md",
        "release-manifest.json",
        "docs/release-ledger.tsv",
        # Filed evidence for the AccurateRip row, which no longer re-runs the
        # probe. If this is not in the repository the row cites nothing.
        "docs/accurip-probe.log",
        # Filed evidence for the inert-edit row, which no longer re-runs the
        # probe. Same reason: without it the row cites nothing.
        "docs/inert-edit-probe.log",
    ]

    tracked = subprocess.run(["git", "ls-files", "-z", "--", *artifacts],
                             cwd=ROOT, stdout=subprocess.PIPE, timeout=60)
    have = set(tracked.stdout.decode().split("\0")) - {""}

    for a in artifacts:
        if a in have:
            continue
        if not (ROOT / a).exists():
            fail(f"artifacts_are_tracked: {a} is neither tracked nor present")
            continue
        ign = subprocess.run(["git", "check-ignore", "-q", "--", a],
                             cwd=ROOT, timeout=60)
        if ign.returncode == 0:
            fail(f"artifacts_are_tracked: {a} exists but .gitignore excludes "
                 f"it, so a clone will not have it and every check that reads "
                 f"it passes here for a reason no clone shares")
        else:
            fail(f"artifacts_are_tracked: {a} exists but was never git-added")


def sc_argv_probe_names_what_it_did_not_see():
    """The argv probe does not grade a value it could not see as accepted.

    `tools/probe-argv-surface.py` returned `accepted` on exit status alone for a
    flag no header line exposes, so 48 of its 64 accepted rows were never seen
    to take effect while its summary said every value "took effect or was
    refused". `docs/seam-commands.md` §7 is generated from it and carries that
    sentence; the shared file waits for the joint version bump, and the tool
    that writes it is ours and is fixed now
    (docs/history/KNOWN-ISSUES-2026-10-21.md, seam-commands row 1).

    Both arms, each from one real invocation: `-b 256`, which no header line
    shows, must be `unobservable`; `-s 667`, which `Offset:` shows, must still be
    `accepted`, so the fix is not every row becoming unobservable.
    """
    spec = importlib.util.spec_from_file_location(
        "crip_argv_probe", ROOT / "tools" / "probe-argv-surface.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    image = str(WORK / "basic.cue")
    got = mod.probe(str(CRIP), image, "-b", 256)
    if got[0] != "unobservable":
        fail(f"argv_probe: -b 256 graded {got[0]!r}; no header line exposes "
             f"the bitrate, so it was not seen to take effect ({got!r})")
    got = mod.probe(str(CRIP), image, "-s", 667)
    if got[0] != "accepted" or str(got[3]).lstrip("+") != "667":
        fail(f"argv_probe: -s 667 graded {got!r}; `Offset:` shows it, so it is "
             f"seen to take effect")


def sc_argv_probe_reads_the_record():
    """The argv probe grades `--diagnostics` by the file, not the exit status.

    Platterpus's round 35 lap 8 S7 asked for `--diagnostics` in
    `docs/seam-commands.md` §7, at an unwritable path and with an empty value.
    Until `.36` both exited 0 and wrote no record, so an exit-status probe
    called them accepted, the defect `sc_argv_probe_names_what_it_did_not_see()`
    holds for header fields. Each arm from one real invocation or the grading
    function itself: a writable path is `accepted` only because the record is
    there and parses; an unwritable one is `refused` at 64 with cyanrip's own
    line, from `.36`, which refuses it before the drive opens (UX F16); a path
    that opens and will not take the record, /dev/full, is `no record`
    carrying the line the write's failure prints at exit; and no record with
    no line is `ignored`, which `--gate` refuses.
    """
    spec = importlib.util.spec_from_file_location(
        "crip_argv_probe", ROOT / "tools" / "probe-argv-surface.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    image = str(WORK / "basic.cue")
    rec = WORK / "argv-probe-record.json"
    rec.unlink(missing_ok=True)
    got = mod.probe(str(CRIP), image, "--diagnostics", rec.name)
    if got[0] != "accepted" or not rec.is_file():
        fail(f"argv_probe: --diagnostics {rec.name} graded {got!r}, record "
             f"{'present' if rec.is_file() else 'absent'}; accepted means the "
             f"record was found")
    rec.unlink(missing_ok=True)
    got = mod.probe(str(CRIP), image, "--diagnostics", "/nonexistent/rec.json")
    want = ('Couldn\'t open diagnostics path "/nonexistent/rec.json" for writing: '
            f'{os.strerror(errno.ENOENT)}! Nothing was read; name a writable '
            f'path, or leave out --diagnostics.')
    if got[:3] != ("refused", 64, want):
        fail(f"argv_probe: --diagnostics at an unwritable path graded {got!r}; "
             f"it is refused at 64 and says {want!r}")
    if Path("/dev/full").exists():
        got = mod.probe(str(CRIP), image, "--diagnostics", "/dev/full")
        want = (f'Couldn\'t write diagnostics path "/dev/full": '
                f'{os.strerror(errno.ENOSPC)}!')
        if got[:3] != ("no record", 0, want):
            fail(f"argv_probe: --diagnostics /dev/full graded {got!r}; it "
                 f"opens, so the run goes on, and its write fails at exit "
                 f"with {want!r}")
    else:
        unprobed("argv_probe: no /dev/full here, so a record lost at exit is "
                 "graded only by the function below")
    got = mod.record_outcome("", str(WORK), "never-written.json")
    if got[0] != "ignored":
        fail(f"argv_probe: no record and no line graded {got!r}; that is a "
             f"value silently ignored, which --gate must refuse")


def sc_encoder_option():
    """`--encoder-option key=value` reaches every output's encoder, and an
    encoder that refuses one ends the run in its own words before anything is
    read (round 35, our lap 7 S21, Platterpus's lap 8 S11).

    Each arm against something other than our own wording where one exists:
      * it takes effect: FLAC at compression_level=0 is larger than at the
        default, measured on the files;
      * an unknown key, a bad value and a value only the encoder's own init
        refuses each exit 64 with `Encoder option "k=v" refused by <encoder>:`
        and a reason, and write no file at all. The reasons are FFmpeg's and
        differ between its versions, so only their presence is asserted;
      * a key one output's encoder does not take is refused by that encoder,
        not by the first: lpc_type is FLAC's, so -o flac,tta names tta;
      * a malformed argument is ours to refuse, with its own line;
      * a key given twice keeps the last.
    """
    base = ["-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
            "-F", "{track}", "-L", "log", "-M", "sheet", "-l", "1"]

    def run(name, *extra, fmt="flac"):
        out = WORK / f"encopt_{name}"
        shutil.rmtree(out, ignore_errors=True)
        ec, log = crip(*base, "-o", fmt, "-D", f"{out}" + ("_{format}" if "," in fmt else ""),
                       *extra)
        return ec, log, out

    ec, log, ctl = run("default")
    ec0, log0, lvl0 = run("level0", "--encoder-option", "compression_level=0")
    a, b = ctl / "1.flac", lvl0 / "1.flac"
    if ec or ec0 or not a.is_file() or not b.is_file():
        fail(f"encoder_option: control exit {ec}, compression_level=0 exit {ec0}; "
             f"{log0.splitlines()[-1:] }")
    elif b.stat().st_size <= a.stat().st_size:
        fail(f"encoder_option: compression_level=0 wrote {b.stat().st_size} bytes "
             f"against the default's {a.stat().st_size}, so the option did not "
             f"reach the encoder")

    for name, opt in (("unknown", "bogus=1"), ("badvalue", "compression_level=abc"),
                      ("initrefuses", "compression_level=99")):
        ec, log, out = run(name, "--encoder-option", opt)
        last = log.rstrip().splitlines()[-1] if log.strip() else ""
        want = f'Encoder option "{opt}" refused by flac: '
        if ec != 64 or not last.startswith(want) or len(last) == len(want):
            fail(f"encoder_option: {opt}: exit {ec}, last line {last!r}; want exit 64 "
                 f"and {want!r} with a reason")
        if out.exists():
            fail(f"encoder_option: {opt} was refused and {out.name} was created")
    ec, log, _ = run("unknown2", "--encoder-option", "bogus=1")
    if 'refused by flac: it has no option "bogus"' not in log:
        fail(f"encoder_option: an unknown key does not say the encoder has no such "
             f"option: {log.splitlines()[-1:]}")

    ec, log, out = run("second", "--encoder-option", "lpc_type=none", fmt="flac,tta")
    last = log.rstrip().splitlines()[-1] if log.strip() else ""
    if ec != 64 or not last.startswith('Encoder option "lpc_type=none" refused by tta: '):
        fail(f"encoder_option: lpc_type under -o flac,tta: exit {ec}, {last!r}; FLAC "
             f"takes it and TTA does not, so TTA must be the one refusing")

    for opt in ("noequals", "=x"):
        ec, log, _ = run("malformed", "--encoder-option", opt)
        want = f'Invalid encoder option "{opt}", must be key=value!'
        if ec != 64 or want not in log.splitlines():
            fail(f"encoder_option: {opt!r}: exit {ec}, want 64 and {want!r}")

    ec, log, twice = run("twice", "--encoder-option", "compression_level=99",
                         "--encoder-option", "compression_level=0")
    c = twice / "1.flac"
    if ec or not c.is_file() or not b.is_file() or c.stat().st_size != b.stat().st_size:
        fail(f"encoder_option: compression_level=99 then =0 exit {ec}; the last "
             f"given should win and match the =0 rip byte count")


def sc_mutation_exclusions_are_pinned():
    """`tools/mutate.py`'s `EXCLUDED_TESTS` may not change silently.

    WHAT THIS PINS AND WHAT IT DOES NOT, stated first because the difference is
    the whole reason the check exists.

    It pins the SET. Adding a second exclusion becomes a visible act that fails
    here until somebody changes this line deliberately -- the same treatment
    `GRANDFATHERED` gets in `tests/release_gate.py`, and for the same reason.

    It does NOT itself verify the premise the set rests on, which is that
    exactly one test detects an EDIT rather than a DEFECT. A sweep is vacuous if
    a second such test exists: every mutant dies on the edit and the score reads
    100%. Only the inert-edit probe establishes that, by making a behaviourally
    inert change and asking which tests fail -- and for nine days THE PROBE DID
    NOT RUN: `docs/inert-edit-probe.log` is filed evidence from one run. Since
    2026-09-27 `mutate.py` runs it before every sweep and refuses to report a
    score when the set is wrong. So this also asserts that the call is there:
    a probe that is written and never called is the same prose premise again.

    WHY THAT GAP IS WORTH A CHECK ANYWAY. The premise lapsed once already, within
    hours: `tools/sanitize-run.py` ran the images suite in the instrumented tree,
    `mutate.py` picked `contract_build` back up through `Sanitizer sweep`, and
    `src/cyanrip_encode.c` scored 100.0% over 125 mutants and meant nothing. The
    remedy adopted then was a PROCEDURE -- run the probe before reporting -- and a
    procedure is exactly what nobody reads.

    Found 2026-09-17 by checking Platterpus's round-21 lap 4 §H shape against our
    own tree instead of assuming it was not here. Their general form: WHEN A
    PREMISE IS RETIRED IN PROSE, WHAT READS THAT PREMISE? Nothing did. This reads
    half of it, and says out loud which half.
    """
    spec = importlib.util.spec_from_file_location(
        "crip_mutate", ROOT / "tools" / "mutate.py")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:                       # noqa: BLE001
        fail(f"mutation_exclusions: tools/mutate.py did not import ({exc}), so "
             f"this check is guarding nothing")
        return

    import inspect
    try:
        sweep_src = inspect.getsource(mod.sweep)
    except (AttributeError, OSError, TypeError) as exc:
        sweep_src = ""
        fail(f"mutation_exclusions: no sweep() to read in tools/mutate.py ({exc})")
    if "inert_edit_probe()" not in sweep_src:
        fail("mutation_exclusions: sweep() does not call inert_edit_probe(), so "
             "a score is reported without checking that EXCLUDED_TESTS is "
             "exactly the tests that detect an edit")
    if "UNPROBED" not in sweep_src:
        fail("mutation_exclusions: sweep() can skip the probe without printing "
             "UNPROBED over the score")

    # The probe matches EXCLUDED_TESTS against the names `meson test` prints.
    # Meson 1.3.2 prints this one as the first string below (this suite's log,
    # 2026-11-16); the probe filed on 2026-09-16 recorded the second. Read up
    # to the first `:` alone, the first was `images / contract_build`, which
    # matched nothing, and the probe refused every sweep from 2026-09-27.
    short_name = getattr(mod, "short_name", None)
    for printed in ("cyanrip:images / contract_build",
                    "images - cyanrip:contract_build"):
        name = short_name(printed) if short_name else None
        if name != "contract_build":
            fail(f"mutation_exclusions: short_name({printed!r}) is {name!r}, "
                 f"not 'contract_build', so the inert-edit probe cannot match "
                 f"the name meson prints against EXCLUDED_TESTS and refuses "
                 f"every sweep")

    want = {"contract_build"}
    got = set(getattr(mod, "EXCLUDED_TESTS", {}))
    if got != want:
        fail(f"mutation_exclusions: EXCLUDED_TESTS is {sorted(got)}, expected "
             f"{sorted(want)}. A sweep excludes these from its score, so an "
             f"addition here silently narrows what the score measures -- and a "
             f"REMOVAL silently restores the vacuous 100% this set exists to "
             f"prevent. Change this test in the same commit, deliberately, and "
             f"re-run the inert-edit probe: the set is only correct if it names "
             f"exactly the tests that detect an EDIT rather than a DEFECT.")

    # The exclusion is useless if the name does not match a real test, which is
    # how a rename turns a guard into a no-op that still looks present.
    reg = (ROOT / "tests" / "meson.build").read_text(encoding="utf-8")
    for name in sorted(want):
        if f"'{name}'" not in reg:
            fail(f"mutation_exclusions: EXCLUDED_TESTS names {name!r}, which no "
                 f"longer appears in tests/meson.build -- the exclusion matches "
                 f"nothing and the sweep silently counts a test it means to skip")


def sc_contract_fatal_inventory():
    """P5 must not assert a failure path it has no evidence for.

    THE DEFECT THIS PINS, found on 2026-09-03 in a consumer's record of a rip
    against our own released pin. Five error-severity diagnostics quoted

        Done; (no matches found, but hit repeat limit of 3)

    on a rip whose report read `status: success`, `ripper_exit_code: 0`,
    `14 of 14 tracks`, and whose log says `Ripping errors: 0`. In that log the
    string is immediately followed -- three times -- by `Track N ripped and
    encoded successfully!`.

    PROVIDER-CONTRACT.md listed it in P5, under a heading reading *"Every
    string reachable on a failure path"*, on the strength of `goto
    finalize_ripping` and nothing else: no failure exit in the search window,
    no diagnostic wording. `finalize_ripping:` is the ordinary continuation. Two
    of the seven rows in that state were the CONVERGENCE line and the loop that
    echoes the cue sheet.

    A jump is not evidence of a failure path -- it is the absence of evidence
    plus a note about where control went -- so those rows now live in P5a,
    which claims nothing in either direction.

    WHY THIS ASSERTS AGAINST THE GENERATOR AND NOT THE COMMITTED DOCUMENT.
    Reverting the partition changes `tools/`, not `PROVIDER-CONTRACT.md`, so a
    test that only read the committed file would keep passing over a stale
    artifact -- a check that cannot fire. `contract_build` covers the committed
    copy going stale; this covers the rule that produced it. Both halves are
    asserted below, and each fails on its own revert.
    """
    import importlib.util

    gen = ROOT / "tools" / "gen-provider-contract.py"
    spec = importlib.util.spec_from_file_location("gpc_t", gen)
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)

    # The generator's SRC is the cwd-relative "src", because it is meant to be
    # run from the repository root. The empty-partition guard below is what
    # caught this: without it, a wrong cwd yields two empty tables and every
    # assertion in this scenario passes by having nothing to check.
    was = os.getcwd()
    try:
        os.chdir(ROOT)
        stable, _unstable, fatal = g.collect()
    finally:
        os.chdir(was)
    # THE GENERATOR'S OWN SPLIT, not a second copy of the rule. The first draft
    # applied GOTO_ONLY_RE here, so reverting the writer's partition changed
    # nothing this looked at and the revert-proof PASSED -- a test that
    # reimplements the thing under test asserts only that its own copy agrees
    # with itself. partition_fatal() has exactly two callers and this is one.
    est, only = g.partition_fatal(fatal)

    def by_string(rows):
        out = {}
        for name, line, s, _to_log, ev in rows:
            out.setdefault(s, (name, line, ev))
        return out

    p5, p5a = by_string(est), by_string(only)

    if not p5 or not p5a:
        fail("contract_fatal_inventory: one side of the partition is empty "
             f"(P5={len(p5)}, P5a={len(p5a)}); a check that can be satisfied "
             "by finding nothing is not a check")
        return

    # 1. THE REGRESSION. No row may sit in the failure inventory on the
    #    strength of a bare `goto` alone.
    for s, (name, line, ev) in sorted(p5.items()):
        if g.GOTO_ONLY_RE.fullmatch(ev or ""):
            fail(f"contract_fatal_inventory: P5 claims {name}:{line} is on a "
                 f"failure path with `{ev}` as its only evidence: {s!r}")

    # 2. Named, so the two that were acted on cannot drift back silently. A
    #    structural rule can be satisfied by a renamed class; these cannot.
    for probe in ("Done; (repeat limit of %i read%s reached; at most %i read%s agreed)",
                  "Done; (%i out of %i matches for current checksum %08X)"):
        if probe in p5:
            fail(f"contract_fatal_inventory: {probe!r} is back in the fatal "
                 "inventory. It is followed by `Track %i read with no error "
                 "reported.` on hardware -- spelled `ripped and encoded "
                 "successfully!` in the rig logs that settled it, before "
                 "round 22 split the claim, and `read successfully!` until "
                 "round 36")
        elif probe not in p5a:
            fail(f"contract_fatal_inventory: {probe!r} is in neither table; "
                 "the generator stopped seeing a string a real rip prints")

    # 2a. A consumer builds its error matcher from P5 and P5a together, so a
    #     string that leaves both tables stops being surfaced as an error, and
    #     nothing on our side notices. Round 28 lap 5: splitting the AccurateRip
    #     response parse out of the fetch (5b7493c) turned the data error's
    #     `goto end` into a bare `return;`, which the generator does not count,
    #     and the row vanished from P5a while the source still printed it.
    #     Platterpus names this string in a test of theirs
    #     (platterpus@785925a:tests/test_ripper_error_surfacing.py:362).
    for probe in ("AccurateRip lookup failed: the response has an unexpected number of bytes",):
        if probe not in p5 and probe not in p5a:
            fail(f"contract_fatal_inventory: {probe!r} is in neither P5 nor "
                 "P5a, so a consumer's error matcher built from them loses it")

    # 2b. Round 35's exit classes (292858d) made each argument error return
    #     CRIP_EXIT_USAGE where it returned 1, and the predicate matched only
    #     `return 1;`, so every string P5 held on control flow alone left both
    #     tables, nine of them, while the binary printed each. Found cutting
    #     .25. In P5 itself: the -Z pair's own comment in cyanrip_main.c says
    #     each arm returns so that P5 can see it.
    for probe in ("Too many cover arts specified!",
                  "-Z %i can never converge with -r %i: it needs %lli reads "
                  "to agree, more than any -r allows. Use a smaller -Z!"):
        if probe not in p5:
            fail(f"contract_fatal_inventory: {probe!r} is not in P5, though "
                 "it returns an exit class; the predicate stopped seeing "
                 "`return CRIP_EXIT_<class>;`")

    # 2c. A line written by consecutive calls is ONE row, at its first call.
    #     `.28` split libcdio's identify message into `cdio: \"` and a lone
    #     `\"` (46cec2a1 wrote the message a line at a time), and Platterpus's
    #     round 37 lap 5 S6 could build no matcher from a one-character row;
    #     the two `cdio error:` lines lost their `%s` the same way. The line
    #     numbers are read from the source, so the row is checked where the
    #     generator says it is, not merely somewhere.
    src = (ROOT / "src" / "cyanrip_main.c").read_text(encoding="utf-8")
    openers = {}
    for probe, call in (('cdio: \\"%s\\"', 'cyanrip_log(ctx, 0, "cdio: \\"");'),
                        ("cdio error: %s", 'cyanrip_log(ctx, 0, "cdio error: ");')):
        at = src.find(call)
        if at < 0:
            fail(f"contract_fatal_inventory: no `{call}` in cyanrip_main.c; "
                 "this check names a call the source no longer makes")
            continue
        openers[probe] = src[:at].count("\n") + 1
    rows = {}
    for name, line, s, _t in stable:
        rows.setdefault(s, (name, line))  # P2 keeps a string's first site
    for probe, line in sorted(openers.items()):
        if rows.get(probe) != ("cyanrip_main.c", line):
            fail(f"contract_fatal_inventory: P2 has {probe!r} at "
                 f"{rows.get(probe)}, not cyanrip_main.c:{line}; a line "
                 "written by consecutive calls is one row at its first call")
    if 'cdio: \\"%s\\"' not in p5:
        fail("contract_fatal_inventory: libcdio's identify message is not one "
             "row in P5")
    for table, got in (("P2", rows), ("P5", p5), ("P5a", p5a)):
        for lone in ('\\"', "cdio error:", 'cdio: \\"'):
            if lone in got:
                fail(f"contract_fatal_inventory: {table} publishes {lone!r}, "
                     "a piece of a line written by consecutive calls")
        # And any such piece: a row with no conversion and no letter or digit
        # is punctuation that ends or joins a line, which no matcher can use.
        # The `.29` cover line shipped `)` and `, %s` rows this way until it
        # was written in one call.
        for s in got:
            if "%" not in s and not re.search(r"[A-Za-z0-9]", s):
                fail(f"contract_fatal_inventory: {table} publishes {s!r}, "
                     "punctuation with no words, a piece of a line")

    # 2d. A line whose own `if` block ends in a failing exit is on a failure
    #     path whatever branch stands between. Platterpus's round 47 lap 2 S14:
    #     `.40`'s next step under `Unable to init cddap context!` was in P2
    #     only, since an `if (msg)` block stood between it and its `return`,
    #     while its three siblings were rows here. The four, each by control
    #     flow, and the line crip_setup_failed() prints, which is on a failure
    #     path because every call of that function is.
    for probe in ("libcdio-paranoia does not take this for a CD drive it can read "
                  "audio from: check that -d names the CD drive, for example -d "
                  "/dev/sr0, then run cyanrip again.",
                  "libcdio-paranoia could not open the disc for reading: check that "
                  "a disc is in the drive and has finished loading, then run "
                  "cyanrip again.",
                  "libcdio-paranoia could not be set up to read this disc: run "
                  "cyanrip again, and if this repeats, try the disc in another "
                  "drive.",
                  "An audio CD lists 1 to 99 tracks: check that the disc is an "
                  "audio CD and has finished loading, then run cyanrip again.",
                  "To report this, run the same command again with --diagnostics "
                  "FILE added: the file records what the drive answered."):
        if p5.get(probe, (None, None, None))[2] != "control flow":
            fail(f"contract_fatal_inventory: {probe!r} is {p5.get(probe)} in P5, "
                 "not a row by control flow, though the run ends there")
    # And what the rule must not take: a line printed on the way to a disc
    # that opens, and a warning whose helper is called while a rip goes on.
    for probe in ("Opening drive...",
                  "Naming scheme: {%s} has no value in this rip's tags, so it is "
                  'written as \\"%s\\".'):
        if probe not in rows:
            fail(f"contract_fatal_inventory: {probe!r} is not in P2; this check "
                 "names a line the source no longer prints")
        if probe in p5:
            fail(f"contract_fatal_inventory: {probe!r} is in P5 at {p5[probe]}, "
                 "and the run goes on after it")
    # The rule on its own, shape by shape: `@` marks the place asked about.
    for want, why, code in (
            (True, "a branch between the line and its block's exit",
             "int f(void) { if (a) { @; if (b) { c(); } return -1; } return 0; }"),
            (True, "an inner block of a block that ends failing",
             "int f(void) { if (a) { if (b) { @; } return AVERROR(EINVAL); } return 0; }"),
            (True, "an else block", "int f(void) { if (a) { b(); } else { @; return 1; } return 0; }"),
            (False, "a block that ends the function well",
             "int f(void) { if (a) { @; if (b) { c(); } return 0; } return -1; }"),
            (False, "a failing exit in the next branch only",
             "int f(void) { if (a) { @; if (b) { return -1; } } return 0; }"),
            (False, "a function's own last statement",
             "int f(void) { @; if (b) { c(); } return -1; }"),
            (False, "a loop's body", "int f(void) { while (a) { @; if (b) { c(); } return -1; } }"),
            (False, "an inner block that leaves first",
             "int f(void) { if (a) { if (b) { @; goto end; } return -1; } }")):
        got = g.block_ends_failing(code, code.index("@"))
        if got is not want:
            fail(f"contract_fatal_inventory: {why}: block_ends_failing() says "
                 f"{got}: {code}")
    fails = "int m(void) { if (a) { h(); return -1; } "
    for want, why, files in (
            (["h"], "every call before a failing exit",
             {"a.c": "void h(void) { @; } " + fails + "}"}),
            (["h", "i"], "called only from such a function",
             {"a.c": "void i(void) { @; }\nvoid h(void) { i(); }\n" + fails + "}"}),
            ([], "one call elsewhere",
             {"a.c": "void h(void) { @; }\n" + fails + "h(); }"}),
            ([], "one call elsewhere, in another file",
             {"a.c": "void h(void) { @; }\n" + fails + "}", "b.c": "int n(void) { h(); }"}),
            ([], "its address taken",
             {"a.c": "void h(void) { @; }\n" + fails + "p = h; }"}),
            ([], "never called", {"a.c": "void h(void) { @; }"})):
        got = sorted(fn for _name, fn in g.failing_helpers(files))
        if got != want:
            fail(f"contract_fatal_inventory: {why}: failing_helpers() says "
                 f"{got}, not {want}")

    # 3. Both tallies must sum to their own table. The old summary said `128
    #    distinct strings` above a breakdown totalling 114, because it iterated
    #    a hardcoded tuple of class names -- so three classes were counted in
    #    the total and shown in no line a reader could see, which is how an
    #    unrecognised class stayed invisible in a derived document.
    doc = (ROOT / "PROVIDER-CONTRACT.md").read_text(encoding="utf-8")
    tallies = re.findall(r"^\*\*(\d+) distinct strings\.\*\* By evidence: "
                         r"(.+?)\.$", doc, re.M)
    if len(tallies) != 2:
        fail(f"contract_fatal_inventory: expected 2 inventory summaries in the "
             f"committed contract, found {len(tallies)}")
    for total, breakdown in tallies:
        parts = [int(p.strip().split()[0]) for p in breakdown.split(",")]
        if sum(parts) != int(total):
            fail(f"contract_fatal_inventory: a summary claims {total} strings "
                 f"over a breakdown summing to {sum(parts)}; a class is "
                 "counted in the total and named in no line")

    # 4. And the committed document must actually carry the section, so a
    #    correct generator with a stale artifact is still a failure.
    if "## P5a" not in doc:
        fail("contract_fatal_inventory: the generator partitions but the "
             "committed contract has no P5a; regenerate it")


def _meta_blocks(text):
    """Every per-track rendered `Metadata:` block, as {track_no: {key: value}}.

    ASSERT AGAINST THIS, NEVER AGAINST THE WHOLE LOG. The header echoes the
    caller's argv verbatim on `Invoked as:`, so `"artist=" in log` is true on a
    perfectly correct run. The first version of sc_consumer_argv() checked
    exactly that, to prove no value had swallowed its neighbours, and failed a
    clean binary on its own `-t` argument coming back in the echo. "Assert
    against the position, not the file" -- CLAUDE.md already carried the rule
    from sc_status_is_current(); this is the same defect in a new scenario.

    A parsed field renders as `ARTIST:` with padding. A SWALLOWED one never
    renders at all -- its text sits inside the previous value -- so the two
    readings differ in which KEYS EXIST, which is what this returns.

    Keys are returned in lower case. From `.19` the block prints them in
    capitals (round 29 lap 1), and what this answers is which keys exist, not
    how they are spelled; sc_tag_keys_in_capitals() is the check on spelling.
    """
    blocks = {}
    for chunk in text.split("  Metadata:")[1:]:
        fields = {}
        for line in chunk.splitlines()[1:]:
            m = re.match(r"^    (\S+):[ ]+(.*)$", line)
            if not m:
                break                      # blank line ends the block
            fields[m.group(1).lower()] = m.group(2).rstrip()
        if "track" in fields:
            blocks[int(fields["track"])] = fields
    return blocks


def _strip_c_comments(text):
    """Remove /* */ and // comments, preserving line structure.

    Written because the first version of sc_curl_timeouts() scanned raw source
    and counted the string `curl_easy_perform` where it appears in a COMMENT in
    receive_data() -- a function that performs no transfer at all. The scenario
    then failed identically with the fix in place and with it reverted, which is
    the signature of a check asserting about the wrong thing rather than of a
    defect. A grep hit is not a fact; confirm the match is in code.
    """
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * text.count("\n", i, j))   # keep line numbering
            i = j
        elif c == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i)
            i = n if j < 0 else j
        elif c == '"' or c == "'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == '\\' else 1
            out.append(c + c)                            # empty literal
            i = min(j + 1, n)
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _c_functions(text):
    """Yield (name, body) for each top-level function definition.

    Bounds come from BRACE DEPTH, not from a header regex. The header-regex
    version mis-attributed a call to the previous function whenever a signature
    it did not match let one body run on into the next, and the fallback of
    splitting on a column-0 `}` named every function `'{'` -- this codebase puts
    the opening brace on its own line, so the last unindented line before a body
    is the brace and not the name.
    """
    lines = text.splitlines()
    depth, start, name = 0, None, None
    for idx, line in enumerate(lines):
        if depth == 0 and line.startswith('{'):
            # Walk back over a signature that may span several lines, stopping
            # when the accumulated text has balanced parentheses -- taking only
            # the last line named coverart.c's helper 'const char *own_url)'.
            parts = []
            for back in range(idx - 1, -1, -1):
                prev = lines[back].strip()
                if not prev or prev.startswith('#'):
                    break
                parts.insert(0, prev)
                joined = " ".join(parts)
                if joined.count('(') and joined.count('(') == joined.count(')'):
                    break
            name = " ".join(parts)
            start = idx
        opened = line.count('{')
        closed = line.count('}')
        depth += opened - closed
        if start is not None and depth <= 0:
            yield (name or "<anonymous>", "\n".join(lines[start:idx + 1]))
            depth, start, name = 0, None, None


def sc_curl_timeouts():
    """Every curl transfer must be bounded, checked structurally.

    Round 15 lap 14 §5 item 6. There was no timeout of any kind on any handle,
    so a server that accepted a connection and then said nothing hung the rip
    indefinitely -- after the disc had been read, with the drive still open.
    Platterpus's §J names "a hang attributable to the ripper" as a defect that
    would break their pre-commit, and their acceptance run is unattended
    overnight.

    WHY THIS IS A SOURCE CHECK AND NOT A BEHAVIOURAL ONE, said plainly rather
    than left as an implied claim. Triggering a real timeout needs a server that
    accepts and then stalls, and there is NO WAY to point cyanrip at one: the
    AccurateRip and Cover Art hosts are compile-time constants with no override.
    Adding an override purely to test this would be new observable surface --
    exactly what this seam makes us announce -- so the behavioural half is
    UNPROBED and says so.

    What it DOES catch is the regression that actually threatens: a new handle,
    or a new perform on an existing one, added without a bound. It asserts the
    relation rather than a count -- every `curl_easy_perform` must sit in a
    function that has already set `CURLOPT_TIMEOUT` -- because counting inits
    against timeouts gives the wrong answer here: coverart.c creates TWO handles
    and both are performed inside one shared helper.
    """
    src = Path(__file__).resolve().parent.parent / "src"
    performs = 0
    for path in sorted(src.glob("*.c")):
        code = _strip_c_comments(path.read_text(encoding="utf-8", errors="replace"))
        if "curl_easy_perform" not in code:
            continue
        seen_here = 0
        for name, body in _c_functions(code):
            n = body.count("curl_easy_perform")
            if not n:
                continue
            seen_here += n
            performs += n
            label = name[:70]
            if "CURLOPT_TIMEOUT" not in body:
                fail(f"curl_timeouts: {path.name} '{label}' performs a transfer "
                     f"without setting CURLOPT_TIMEOUT -- an unbounded transfer "
                     f"hangs the rip after the disc has been read")
            if "CURLOPT_CONNECTTIMEOUT" not in body:
                fail(f"curl_timeouts: {path.name} '{label}' sets no "
                     f"CURLOPT_CONNECTTIMEOUT")
        # A file whose stripped source still mentions the call, but where the
        # function walker attributed it to nothing, is a broken walker -- and it
        # would otherwise read exactly like "this file is clean".
        if seen_here != code.count("curl_easy_perform"):
            fail(f"curl_timeouts: {path.name} has "
                 f"{code.count('curl_easy_perform')} curl_easy_perform in code "
                 f"but the function walker placed {seen_here} -- the scan is "
                 f"broken, not the code")

    # The census must be non-trivial: a regex that matched nothing would pass
    # this scenario while asserting about zero transfers.
    if performs < 2:
        fail(f"curl_timeouts: only {performs} curl_easy_perform call(s) found "
             f"in src/ -- the scan is broken, not the code")

    unprobed("curl_timeouts: the behavioural half is not run. The AccurateRip "
             "and Cover Art hosts are compile-time constants with no override, "
             "so no test here can point cyanrip at a server that stalls.")


def sc_timestamp_offset():
    """Every timestamp in the record must name an INSTANT, not a wall clock.

    Round 15 lap 14 §5 item 7. Both sites emitted `%Y-%m-%dT%H:%M:%S` and
    nothing else -- ISO SHAPED, naming no instant. Two rips on machines in
    different zones could not be ordered, and a DST fall-back names two instants
    an hour apart with identical text. The `--diagnostics` record carries no wall clock at
    all, so it cannot recover the instant either.

    PLATTERPUS ASKED FOR THIS rather than merely permitting it (lap 15 §C3):
    their EAC renderer slices the first 19 characters, so an offset-bearing
    timestamp parses fine and the OFFSET IS SILENTLY DROPPED -- two instants
    seven hours apart rendering identical text in an archival log.

    THE DISCRIMINATOR IS TWO ZONES, NOT ONE. A single-zone check passes on a
    bare local timestamp too, because the text is well-formed either way. Only
    running the same rip under two offsets shows whether the instant survives.
    """
    import datetime

    stamps = {}
    # One folder per zone. Each was named by its zone's first letter, and both
    # zones start with A, so the two rips shared one folder until .37's
    # refusal to overwrite (S33) refused the second.
    for zone in ("America/Los_Angeles", "Asia/Kolkata"):
        env = dict(os.environ, TZ=zone)
        folder = WORK / f"tz_{zone.replace('/', '_')}"
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-o", "flac", "-D", folder,
                     "-L", "log", "-M", "sheet", env=env)
        if ec != 0:
            fail(f"timestamp_offset: rip under TZ={zone} exited {ec}")
            return
        log = (folder / "log.log").read_text(encoding="utf-8", errors="replace")
        line = [l for l in log.splitlines() if l.startswith("Ripping finished at")]
        if not line:
            fail(f"timestamp_offset: no completion timestamp under TZ={zone}")
            return
        stamps[zone] = line[0].split("at ", 1)[1].strip()

    for zone, ts in stamps.items():
        # A bare local timestamp is exactly 19 characters. Anything naming an
        # instant is longer, and must parse as one.
        if len(ts) <= 19:
            fail(f"timestamp_offset: under TZ={zone} the stamp is {ts!r}, which "
                 f"names a wall clock and not an instant")
            continue
        try:
            datetime.datetime.fromisoformat(ts)
        except ValueError:
            fail(f"timestamp_offset: under TZ={zone} the stamp {ts!r} does not "
                 f"parse as ISO 8601")

    # THE POINT: the two must denote the SAME instant. This is what a bare local
    # timestamp cannot express and what makes two rips orderable.
    try:
        a, b = (datetime.datetime.fromisoformat(stamps[z])
                for z in ("America/Los_Angeles", "Asia/Kolkata"))
    except (ValueError, KeyError):
        return                      # already reported above
    if abs((a - b).total_seconds()) > 120:
        fail(f"timestamp_offset: the two zones disagree about the instant by "
             f"{(a - b).total_seconds():.0f}s -- {stamps!r}")

    # And their renderer's 19-character slice must still parse as it always did.
    for zone, ts in stamps.items():
        try:
            datetime.datetime.fromisoformat(ts[:19])
        except ValueError:
            fail(f"timestamp_offset: the first 19 characters of {ts!r} no "
                 f"longer parse; the consumer slices exactly that many")


def sc_utf8_naming():
    """Invalid UTF-8 in a name must be SUBSTITUTED, never truncated.

    Round 15 lap 14 §5 items 4 and 5, announced before shipping; item 5 cleared
    by their lap 15 §C1. Before this, `av_utf8_decode` failing made
    crip_bprint_sanitize() log and RETURN, which did two things:

      * the name was cut at the bad byte, so `<bad>TAIL` produced NOTHING --
        and an empty LEADING component makes a multi-component `-D` resolve to
        an ABSOLUTE path. Measured with the consumer's own
        `-D {album_artist}/{album}`: a whole rip landed in `/Some Album`,
        exit 0, nothing in the working directory;
      * the log line went out BEFORE the header, so it became the logfile's
        FIRST LINE, displacing the banner PROJECT_FORK_ID is read from -- while
        `-Y` still returned 0. Their dispatcher reads the first non-blank line,
        so such a log went to the wrong parser: fourteen tracks read as zero.

    THE DISCRIMINATING CASE IS THE LEADING BYTE. A fix that only stopped the
    truncation would still leave the component empty and the path absolute, and
    a fix that only silenced the log would leave both. Each check below fails on
    its own if the substitution is reverted.
    """
    bad = "\udcff"

    # 1. A bad byte in the MIDDLE must not eat the tail.
    rip("u8mid", "basic.cue", "-D", str(WORK / "u8mid_out") + "/{album}",
        "-a", f"album=START{bad}TAIL")
    made = [d.name for d in (WORK / "u8mid_out").iterdir()] if (WORK / "u8mid_out").is_dir() else []
    if not any("TAIL" in d for d in made):
        fail(f"utf8_naming: the tail after an invalid byte was truncated away; "
             f"got {made!r}")

    # 2. A LEADING bad byte must not empty the component. This is the one that
    #    turns `{album_artist}/{album}` into an absolute path.
    #    THE SCHEME MUST BE RELATIVE AND `{album_artist}` MUST BE FIRST. With an
    #    absolute prefix an empty component only yields `//`, which is the same
    #    directory -- so the first version of this check COULD NOT FIRE, and the
    #    revert-proof is what showed it: truncation and the banner both failed,
    #    containment stayed silent. `cwd=` puts us in WORK so a relative scheme
    #    is safe to run.
    before = {p.name for p in Path("/").iterdir()}
    rip("u8lead", "basic.cue", "-T", "unicode",
        "-D", "{album_artist}/{album}",
        "-a", f"album_artist={bad}Artist:album=SomeAlbum", cwd=str(WORK))
    escaped = {p.name for p in Path("/").iterdir()} - before
    if escaped:
        fail(f"utf8_naming: CONTAINMENT BREACH -- a leading invalid byte made "
             f"the scheme absolute and wrote to the filesystem root: {escaped!r}")
    lead = [d.name for d in WORK.iterdir() if d.is_dir() and "Artist" in d.name]
    if not lead:
        fail("utf8_naming: no artist directory under the work dir, so the "
             "leading component collapsed to nothing")

    # 3. The logfile's first line must still be the banner. PROJECT_FORK_ID is
    #    the only reliable answer to "is this the fork?", and a consumer reading
    #    line 1 is entitled to find it there.
    rip("u8log", "basic.cue", "-D", str(WORK / "u8log_out") + "/x" + bad)
    logs = list((WORK / "u8log_out").rglob("*.log"))
    if not logs:
        fail("utf8_naming: no logfile was written")
    else:
        first = logs[0].read_text(encoding="utf-8", errors="replace").splitlines()[0]
        if not first.startswith("cyanrip "):
            fail(f"utf8_naming: the logfile's first line is not the banner: "
                 f"{first[:80]!r}")


def sc_outdir_is_a_file():
    """The output directory cannot be created -- the log was never opened.

    WHY THIS EXISTS AND WHAT IT ACTUALLY PINS. `cyanrip_main.c` had exactly two
    exits that bypassed `end:`: the `cyanrip_log_init()` and `cyanrip_cue_init()`
    failure paths returned bare, so `cyanrip_ctx_end()` never ran. All
    twenty-four `goto end` sites reach it; these two did not.

    The leak was 12,865,095 bytes in 36 allocations from one root, but the leak
    is not the point. `cyanrip_ctx_end()` also calls
    `cdio_cddap_close_no_free_cdio()` and `cdio_destroy()` -- so the failure
    paths on which the archival record could not be OPENED were precisely the
    ones that never closed the drive.

    WHAT THIS SCENARIO CAN AND CANNOT SEE, corrected after measuring it. The
    first version of this docstring said the leak was "caught by
    tools/sanitize-run.py, which re-runs every image scenario under ASan and
    greps for LeakSanitizer". **That was false, and reverting the fix under the
    sweep proved it: the sweep passed both ways.**

    The reason is worth keeping. sanitize-run.py greps meson's test log, but the
    sanitizer output is written to the *cyanrip subprocess's* stderr, which
    crip() CAPTURES into a Python string. When this scenario's own checks pass,
    that string is never printed, so nothing the sweep can see ever contains the
    word LeakSanitizer. The scenario was swallowing the evidence it exists to
    surface.

    So the check has to happen HERE, on the captured output, which is what the
    third block below does. Against an uninstrumented binary it says UNPROBED
    rather than passing quietly -- SANITIZED asks the binary's bytes, not the
    environment, because meson exports ASAN_OPTIONS whatever the build options
    are.
    """
    afile = WORK / "notadir"
    afile.write_text("this is a regular file, not a directory\n", encoding="utf-8")

    ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-o", "flac", "-D", f"{afile}/out",
                   "-L", "log", "-M", "sheet")

    if ec == 0:
        fail("outdir_is_a_file: creating the output directory under a regular "
             f"file should have failed, exit was {ec}")

    # CLAUDE.md: every fatal path prints a diagnosable line before exiting, at
    # column 0. A non-zero exit with no output is the one failure a caller
    # cannot explain to a user.
    if not out.strip():
        fail(f"outdir_is_a_file: exit {ec} with no output at all")
    elif not any(l.startswith("Couldn't open path") or
                 l.startswith("Invalid folder name") for l in out.splitlines()):
        fail("outdir_is_a_file: no column-0 diagnostic naming the cause; got "
             f"{out.strip().splitlines()[-1][:90]!r}")

    # THE COMPLETION FOOTER, which round 14 found 24 `goto end` sites skipping
    # and which these two paths skipped until round 15 lap 15 assented to the
    # change. A log or a run that ends without it has been cut off, and
    # cyanrip_log_end() would sign the truncated body with a FUN512 regardless.
    for want in ("Ripping errors:", "Rip completed:"):
        if want not in out:
            fail(f"outdir_is_a_file: the completion footer is missing {want!r} "
                 "-- this path skipped `end:` again")
    if "Rip completed:  no" not in out:
        fail("outdir_is_a_file: the footer must report the abort, got "
             f"{[l for l in out.splitlines() if l.startswith('Rip completed:')]}")

    # AND THE EXIT CODE MUST STAY 1. The first draft of the `goto end` change
    # set neither fatal_abort nor total_error_count, so the footer appeared and
    # the process exited 0 -- reporting success for a run that produced no
    # audio, which is strictly worse than the missing footer it fixed. The
    # `ec == 0` check above catches it; this comment says why that check is not
    # redundant now that control reaches the normal end path.

    # THE HALF THAT PINS THE FIX. Reverting cyanrip_ctx_end() on this path
    # leaks 12,865,095 bytes in 36 allocations from one root -- and the leak
    # matters less than what it proves: the same teardown closes the drive.
    if not SANITIZED:
        unprobed("outdir_is_a_file: the binary carries no sanitizer symbols, "
                 "so the leak check below cannot fire. Run "
                 "'meson test -C build-asan outdir_is_a_file'.")
    elif any(w in out for w in ("LeakSanitizer", "AddressSanitizer")):
        fail("outdir_is_a_file: a sanitizer finding on the log-init failure "
             "path -- the teardown that also closes the drive was skipped: "
             f"{[l.strip()[:120] for l in out.splitlines() if 'Sanitizer' in l][:3]}")


def sc_consumer_argv():
    """Replay the consumer's ACTUAL argv shape and check every field lands.

    WHY THIS EXISTS. Every flag Platterpus sends is exercised somewhere in this
    suite -- individually. Their COMBINATION was not, and running it once found
    a defect no scenario had: an ASCII apostrophe in a `-a` or `-t` value
    silently destroys every later field in that argument.

        -t "1=title=Can't Stand:artist=A:isrc=I"
           -> title:  Cant Stand:artist=A:isrc=I
              artist: never set
              isrc:   never set

    `-a`/`-t` go to av_dict_parse_string(..., "=", ":", 0), and FFmpeg's
    tokeniser treats `'` as a QUOTE character: a bare apostrophe opens a run
    that never closes. The apostrophe is dropped, the separators are ignored,
    there is NO diagnostic, and the log records the corrupted value as though it
    were what was asked for.

    Their 2026-09-03 run escaped it by luck of the data -- every title in that
    bundle uses U+2019, which is not a quote character.

    The shape below is taken from that run's own `Invoked as:` line rather than
    invented, so it goes stale the way their app does and not the way our
    imagination does.
    """
    # Their argv, minus -d/-s (fixture) and plus -A (no network here).
    common = ["-o", "flac", "-T", "unicode", "-r", "3", "-Z", "2", "-N", "-A",
              "--consumer", "platterpus/0.6.37", "-c", "1/1", "-G"]

    # 1. THE SHAPE THAT WORKS -- U+2019, as their MusicBrainz data supplied.
    #
    # TRACK 2's ARTIST IS DELIBERATELY NOT THEIRS. Their disc is single-artist,
    # so `artist` and `album_artist` carry the same string -- and cyanrip_main.c
    # backfills `artist` from `album_artist` when artist is unset, which means a
    # faithful replay asserts `artist: The Police` that would hold EVEN IF the
    # -t artist had been swallowed. The assertion would pass for the wrong
    # reason. Found by revert-proving this scenario: introducing the apostrophe
    # defect into track 1 failed on `title` and `isrc` and NOT on `artist`.
    #
    # A guest artist on track 2 makes the two sources distinguishable. It also
    # supplies the input the `album_artist && !artist` mutant survives for want
    # of -- CLAUDE.md names it as the sharpest survivor the sweep found, and
    # says the case that separates `&&` from `||` there is a compilation.
    rip("cargv", "basic.cue", *common,
        "-a", "album=Greatest Hits:album_artist=The Police:date=2003",
        "-t", "1=title=Can’t Stand Losing You:artist=The Police:isrc=GBAAM0201089",
        "-t", "2=title=Roxanne:artist=Sting:isrc=GBAAM0201086")
    meta = _meta_blocks((WORK / "cargv.log").read_text(encoding="utf-8"))

    if set(meta) != {1, 2}:
        fail(f"consumer_argv: expected a Metadata block for tracks 1 and 2, "
             f"got {sorted(meta)}")
        return

    # EVERY field the caller passed must land, on the right track, with the
    # exact value. Equality rather than substring: a swallowed field leaves its
    # text inside the PREVIOUS value, so `"The Police" in blob` stays true
    # while `artist` itself was never set -- which is how this went unnoticed.
    want = {
        1: {"album": "Greatest Hits", "album_artist": "The Police",
            "date": "2003", "title": "Can’t Stand Losing You",
            "artist": "The Police", "isrc": "GBAAM0201089"},
        2: {"album": "Greatest Hits", "album_artist": "The Police",
            "date": "2003", "title": "Roxanne",
            "artist": "Sting", "isrc": "GBAAM0201086"},
    }
    for track, fields in want.items():
        for key, value in fields.items():
            got = meta[track].get(key)
            if got is None:
                fail(f"consumer_argv: track {track} was passed {key}={value!r} "
                     f"and the field is absent from its Metadata block -- an "
                     f"earlier value swallowed it")
            elif got != value:
                fail(f"consumer_argv: track {track} {key} is {got!r}, "
                     f"expected {value!r}")

    # 2. THE APOSTROPHE, BOTH WAYS. This used to assert the program was WRONG,
    #    because src/ was frozen while round 15 was open. The fix shipped once
    #    the round closed, and this check told us so itself -- it failed with
    #    "the defect appears to be FIXED ... fold these fields into part 1's
    #    table", which is what happened here.
    #
    #    BOTH FORMS MUST WORK, and the second is the one that could regress.
    #    Platterpus escapes `'` as `\'` at cyanrip_backend.py:699 and routes all
    #    eleven -a/-t sites through it, so a fix that escaped unconditionally
    #    would double it and put a literal backslash in the record -- fixing the
    #    defect for a hypothetical consumer by breaking the real one.
    for label, title_arg in (("bare", "Don't Stop"),
                             ("already-escaped", "Don\\'t Stop")):
        rip(f"cargvq_{label}", "basic.cue", *common,
            "-t", f"1=title={title_arg}:artist=SHOULD_LAND:isrc=SHOULD_ALSO_LAND")
        got = _meta_blocks((WORK / f"cargvq_{label}.log").read_text(encoding="utf-8")).get(1, {})
        for key, want in (("title", "Don't Stop"),
                          ("artist", "SHOULD_LAND"),
                          ("isrc", "SHOULD_ALSO_LAND")):
            if got.get(key) != want:
                fail(f"consumer_argv: with an {label} apostrophe, {key} is "
                     f"{got.get(key)!r}, expected {want!r} -- a value swallowed "
                     f"the fields after it")


def sc_signal_after_last_frame():
    """A SIGNAL AFTER A PASS'S LAST FRAME STILL SAYS THE RIP STOPPED.

    `Stopping, ripping incomplete!` was printed inside the frame loop only, so
    a signal that landed after the last frame's check, or between two -Z
    passes, left `Interrupted at: track 1, mid-read` in the log with no stop
    marker beside it. The interrupted sample's freshness check caught that
    three times, each time on a timer, and passed on every re-run. The marker
    is now printed at `fail:`, which every signal exit from a track's read
    reaches, so the two lines agree however the signal lands.

    tests/raisesig.c puts the signal in the window a timer misses: straight
    after the console-only `Flushing encoders...` line, which is written after
    the frame loop and before `fail:`. The -Z route between passes reaches the
    same label with no console output to key on, so it is covered by the
    fix's placement rather than by a run, and that is said here rather than
    left for a green suite to imply.

    What it asserts, each against the shim's own record or the file on disk:
      * the shim fired, so the run is not vacuous;
      * the log carries the stop marker exactly once, beside `Interrupted at:
        track 1, mid-read` and `Rip completed:  no (interrupted by SIGTERM,`;
      * track 1 is not reported read, and `Partial files:` names it, because
        its encoder wrote a file over a read that never finished.
    """
    needs_preload_shim("signal_after_last_frame")
    shim = os.environ.get("CYANRIP_RAISESIG_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"signal_after_last_frame: the shim was not built or not passed "
             f"({shim!r})")
        return
    out = WORK / "out_signal_after_last_frame"
    marker = WORK / "signal_after_last_frame.raised"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_RAISE_ON="Flushing encoders",
               CRIP_RAISE_OUT=str(marker),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    ec, stdout = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                      "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                      "-L", "log", env=env)
    (WORK / "signal_after_last_frame.stdout").write_text(stdout, encoding="utf-8")
    if not marker.exists():
        fail("signal_after_last_frame: the shim never raised the signal, so "
             "nothing below tests the window it targets")
        return
    if ec != 128 + signal.SIGTERM:
        fail(f"signal_after_last_frame: exited {ec}, expected "
             f"{128 + signal.SIGTERM} for a rip SIGTERM interrupted")
    log = out / "log.log"
    if not log.exists():
        fail("signal_after_last_frame: no logfile was written")
        return
    lines = log.read_text(errors="replace", encoding="utf-8").splitlines()
    n = lines.count("Stopping, ripping incomplete!")
    if n != 1:
        fail(f"signal_after_last_frame: `Stopping, ripping incomplete!` "
             f"appears {n} times; a signal after the last frame must still "
             f"produce it, once")
    if "Interrupted at: track 1, mid-read" not in lines:
        fail("signal_after_last_frame: no `Interrupted at: track 1, mid-read`")
    if not any(l.startswith("Rip completed:  no (interrupted by SIGTERM, 0 of ")
               for l in lines):
        fail("signal_after_last_frame: the footer does not record the "
             "interrupt")
    if any(l in lines for l in ("Track 1 read with no error reported.",
                                "Track 1 read successfully!")):
        fail("signal_after_last_frame: track 1 is reported read, though the "
             "signal arrived before its read finished")
    want = ("Partial files:  1 track (1), read not completed; "
            "encoder failures: none")
    if want not in lines:
        fail(f"signal_after_last_frame: no {want!r}")
    if not (out / "1.flac").exists():
        fail("signal_after_last_frame: `Partial files:` names track 1 and "
             "1.flac is not on disk")


def sc_data_track_cancel():
    """A CANCEL DURING A DATA TRACK IS NOT A RIPPING ERROR, AS ON AN AUDIO ONE.

    Since `.29` a cancel adds nothing to `Ripping errors:` on an audio track
    (our round 38 lap 1 S6 (c), Platterpus's lap 2 S3); the data track's own
    read loop still added one at `Stopping, ripping incomplete!`, found
    reading the count's sources for our round 41 lap 1 S16 (US-24).
    tests/raisesig.c raises SIGTERM on `Track 1 is data:`, printed just
    before mixed.cue's data track is read, so the stop lands in that loop.

    What it asserts: the shim fired, so the run is not vacuous; the rip
    stopped there, by its own stop line, `Interrupted at:` and exit status;
    and `Ripping errors: 0`, since the image reads every sector without one.
    """
    needs_preload_shim("data_track_cancel")
    shim = os.environ.get("CYANRIP_RAISESIG_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"data_track_cancel: the shim was not built or not passed ({shim!r})")
        return
    out = WORK / "out_data_track_cancel"
    marker = WORK / "data_track_cancel.raised"
    if marker.exists():
        marker.unlink()
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_RAISE_ON="is data:",
               CRIP_RAISE_OUT=str(marker),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    ec, stdout = crip("-d", WORK / "mixed.cue", "-N", "-A", "-U", "-s", "0",
                      "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                      "-L", "log", env=env)
    if not marker.exists():
        fail("data_track_cancel: the shim never raised the signal, so nothing "
             "below tests a data track's cancel")
        return
    if ec != 128 + signal.SIGTERM:
        fail(f"data_track_cancel: exited {ec}, expected {128 + signal.SIGTERM}")
    log = out / "log.log"
    if not log.exists():
        fail("data_track_cancel: no logfile was written")
        return
    lines = log.read_text(errors="replace", encoding="utf-8").splitlines()
    if lines.count("Stopping, ripping incomplete!") != 1:
        fail("data_track_cancel: `Stopping, ripping incomplete!` is not there "
             "once, so the signal did not stop the data track's read")
    if "Interrupted at: track 1, mid-read" not in lines:
        fail("data_track_cancel: no `Interrupted at: track 1, mid-read`")
    errs = [l for l in lines if l.startswith("Ripping errors:")]
    if errs != ["Ripping errors: 0"]:
        fail(f"data_track_cancel: {errs!r}; a cancel with no failed read is "
             f"not a ripping error, on a data track as on an audio one")

def sc_interrupt_deadlock():
    """A signal arriving while the log lock is held must not wedge the process.

    THE DEFECT THIS PINS. on_quit_signal() called cyanrip_log(), which takes
    log_lock and uses stdio -- neither of which a signal handler may do. When
    the signal landed while the main thread was inside cyanrip_vlog() holding
    that same non-recursive mutex, the handler blocked on it forever, on the
    thread that would have released it. The process then sat there with the
    drive held and only SIGKILL left, which produces exactly the truncated
    footerless log the rest of this round exists to stop producing. Found by
    running sc_interrupt() in a loop until it hung and reading the backtrace;
    it is almost certainly what Platterpus saw on 2026-08-19 as "the child
    could not be reaped (exit: null), so the drive stayed held".

    WHY THIS IS A SEPARATE SCENARIO FROM sc_interrupt(). sc_interrupt() hits
    the window by luck -- the race is one frame wide, and it reproduced roughly
    once in forty runs on an idle machine. A test that catches a defect one
    time in forty is not a regression test. This one CONSTRUCTS the state:
    cyanrip's stdout is a pipe nobody drains, so the main thread parks inside
    write(2) with log_lock held and stays there. The signal then always lands
    in the window.

    AND WHY THE PIPE IS DRAINED AFTERWARDS. Blocking in write(2) is not the
    defect -- the reader can always release it -- so the drain separates the
    two: with the fix the process wakes and shuts down, and with the defect it
    is still stuck on the mutex, which draining cannot touch. Without the drain
    both versions would hang and the test would prove nothing.

    Linux-only, and skipped rather than silently weakened elsewhere: the
    premise assertion needs F_GETPIPE_SZ and FIONREAD to establish that the
    pipe really is full before the signal is sent. A version of this that just
    slept would pass on a build where the writer was never blocked at all.

    THE PIPE IS 8 KiB, set with F_SETPIPE_SZ. It was the default 64 KiB while
    the progress line was redrawn on every frame, some 24 KiB a -Z pass, so it
    filled in the first passes. Redrawn at most every 250 ms from `.36` (our
    round 42 lap 1 S25), a pass on an image writes two lines and its
    `Repeating ripping` line, about 230 bytes, and on a loaded machine the
    default pipe held 34927 bytes after 30 s with the writer never blocked.
    The premise is unchanged: the main thread parked in write(2) inside a -Z
    pass, log_lock held. Only the bytes it takes to get there are fewer.
    """
    if not sys.platform.startswith("linux"):
        skip("interrupt_deadlock: needs Linux pipe introspection to assert "
             "the writer is actually blocked before signalling")

    import fcntl
    import struct
    import termios
    import threading

    F_SETPIPE_SZ = 1031
    F_GETPIPE_SZ = 1032

    rfd, wfd = os.pipe()
    fcntl.fcntl(wfd, F_SETPIPE_SZ, 8192)
    out = WORK / "out_deadlock"
    p = subprocess.Popen(
        [CRIP, "-d", str(WORK / "basic.cue"), "-N", "-A", "-U", "-s", "0",
         "-P", "0", "-o", "flac", "-D", str(out), "-F", "{track}",
         "-L", "log", "-M", "sheet", "-Z", "199", "-r", "200"],
        stdout=wfd, stderr=subprocess.STDOUT)
    os.close(wfd)

    try:
        capacity = fcntl.fcntl(rfd, F_GETPIPE_SZ)

        def buffered():
            return struct.unpack(
                "i", fcntl.ioctl(rfd, termios.FIONREAD, b"\0\0\0\0"))[0]

        # The premise is "the writer is parked in write(2)", and the signal it
        # gives is that the buffered count STOPS GROWING while the process is
        # still alive. Waiting for buffered == capacity does not work and the
        # difference is the point: a blocked writer is one whose next chunk did
        # not fit, so the pipe stops a chunk short of full and stays there.
        # Measured at 65386 of 65536 the first time this was written.
        #
        # Both halves are required. Near-full alone could be a writer that is
        # merely slow; steady alone could be a writer that has not started.
        deadline = time.monotonic() + 30
        last, steady_since, level = -1, None, 0
        while time.monotonic() < deadline:
            level = buffered()
            if level != last:
                last, steady_since = level, time.monotonic()
            elif (level > capacity - 1024 and
                  time.monotonic() - steady_since > 1.0):
                break
            if p.poll() is not None:
                break
            time.sleep(0.02)

        if p.poll() is not None or level <= capacity - 1024:
            p.kill(), p.wait()
            fail(f"interrupt_deadlock: the writer never blocked on the pipe "
                 f"({level} of {capacity} bytes buffered, exit {p.poll()}) -- "
                 f"this check cannot discriminate and its result means nothing "
                 f"either way")
            return

        p.send_signal(signal.SIGINT)

        # Only now let it write again. A fixed binary unblocks and shuts down;
        # one deadlocked on the mutex does not, because nothing is holding the
        # pipe against it any more.
        drained = bytearray()

        def drain():
            while True:
                chunk = os.read(rfd, 65536)
                if not chunk:
                    break
                drained.extend(chunk)

        t = threading.Thread(target=drain, daemon=True)
        t.start()

        try:
            ec = p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            p.kill(), p.wait()
            fail("interrupt_deadlock: still running 30s after the signal with "
                 "its output being drained -- the quit handler is blocked on "
                 "something the reader cannot release, which is the log-lock "
                 "self-deadlock")
            return
        finally:
            t.join(timeout=5)

        if ec != 128 + signal.SIGINT:
            fail(f"interrupt_deadlock: exited {ec}, expected {128 + signal.SIGINT}")

        log = out / "log.log"
        if not log.exists():
            fail("interrupt_deadlock: no logfile -- it did not unwind")
        elif crip("--verify-log", log)[0] != 0:
            fail("interrupt_deadlock: the log it left does not verify")
    finally:
        os.close(rfd)


def sc_repeated_sigterm():
    """A SECOND SIGNAL REACHES THE HANDLER: TWO CTRL-CS QUIT AT ONCE, AS SAID.

    Until .39 the handlers were installed with signal(), which glibc gives
    System V semantics in a build without _DEFAULT_SOURCE, ours among them: a
    handler reset to the default as it ran. So a second signal killed the
    process where it stood, and "Quitting at once" never printed on Linux.
    Found 2026-12-13 while reading why a stop on the damaged disc in the Full
    acceptance run of 2026-12-12 left no footer (its README, point 3; HW-22).

    And from .39 a repeated SIGTERM is the same request, not a quit at once:
    a container wrapper forwards a consumer's SIGTERM and its rescue sends
    another, as Platterpus's did on 2026-12-13, so the stop goes on and writes
    its footer and record.

    The rip starts at memory speed. Then the bad-sector shim holds the next
    read (CRIP_READ_HOLD) and says so (CRIP_READ_HOLD_OUT), both signals are
    sent while the reader is held there, and only then is the read let go.
    So both land while the first stop still waits for its read, whatever the
    timing: a read slowed for a while instead was cut short by the signal
    under ThreadSanitizer, and the stop ended before the second (#187).
    Asserted:

      * SIGINT twice: "Quitting at once" and exit 1, by _exit(), where the
        one-shot handler left a death by the signal;
      * SIGTERM twice: the "Still stopping" notice, exit 143, a log that
        --verify-log accepts and a record naming SIGTERM.
    """
    needs_preload_shim("repeated_sigterm")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"repeated_sigterm: the shim was not built or not passed ({shim!r})")
        return
    hold, held = WORK / "twice.hold", WORK / "twice.held"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
               CRIP_READ_HOLD=str(hold), CRIP_READ_HOLD_OUT=str(held),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    at_once = b"Quitting at once; the log is not finished."
    still = b"Still stopping after this read: a repeated stop signal asks the same"
    for signo, name in ((signal.SIGINT, "SIGINT"), (signal.SIGTERM, "SIGTERM")):
        out = WORK / f"out_twice_{name}"
        diag = WORK / f"twice_{name}.json"
        stdout = WORK / f"twice_{name}.out"
        diag.unlink(missing_ok=True)
        hold.unlink(missing_ok=True)
        held.unlink(missing_ok=True)
        with stdout.open("wb") as fh:
            p = subprocess.Popen(
                [CRIP, "-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-o", "flac", "-D", out, "-F", "{track}", "-L", "log",
                 "-M", "sheet", "--diagnostics", diag],
                stdout=fh, stderr=subprocess.STDOUT, env=env)
        started = b"Ripping and encoding track"
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if started in stdout.read_bytes() or p.poll() is not None:
                break
            time.sleep(0.02)
        if p.poll() is not None or started not in stdout.read_bytes():
            p.kill(), p.wait()
            fail(f"repeated_sigterm/{name}: the rip never started")
            continue
        hold.touch()
        deadline = time.monotonic() + 30
        while not held.exists() and p.poll() is None and \
                time.monotonic() < deadline:
            time.sleep(0.02)
        if not held.exists():
            hold.unlink(missing_ok=True)
            p.kill(), p.wait()
            fail(f"repeated_sigterm/{name}: no read was held, so the case "
                 f"was not reached")
            continue
        p.send_signal(signo)
        time.sleep(0.1)
        if p.poll() is not None:
            hold.unlink(missing_ok=True)
            fail(f"repeated_sigterm/{name}: the first signal ended the rip "
                 f"while its read was held, exit {p.returncode}")
            continue
        p.send_signal(signo)
        time.sleep(0.1)
        hold.unlink()
        try:
            ec = p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill(), p.wait()
            fail(f"repeated_sigterm/{name}: still running 60 s after the signals")
            continue
        text = stdout.read_bytes()
        if signo == signal.SIGINT:
            if ec != 1 or at_once not in text:
                fail(f"repeated_sigterm/{name}: exit {ec}, "
                     f"{'a' if at_once in text else 'no'} quit-at-once notice; "
                     f"a second Ctrl-C must reach the handler and quit at once")
            continue
        if still not in text:
            fail(f"repeated_sigterm/{name}: no 'Still stopping' notice (exit "
                 f"{ec}, quit at once: {at_once in text}), so the second "
                 f"SIGTERM was not taken as the same request")
            continue
        if ec != 128 + signo:
            fail(f"repeated_sigterm/{name}: exited {ec}, expected {128 + signo}")
        log = out / "log.log"
        vec, vout = crip("--verify-log", log) if log.exists() else (None, "no log")
        if vec != 0:
            fail(f"repeated_sigterm/{name}: the log does not verify "
                 f"({str(vout).strip()!r})")
        if not diag.exists():
            fail(f"repeated_sigterm/{name}: no --diagnostics record was written")
            continue
        rec = json.loads(diag.read_text(encoding="utf-8"))
        by = (rec.get("rip") or {}).get("interrupted_by")
        if by != name:
            fail(f"repeated_sigterm/{name}: the record's interrupted_by is "
                 f"{by!r}, not {name!r}")


def sc_cache_probe_only():
    """-x is a modifier; --cache-probe -I is the probe-only invocation, and both are pinned.

    Platterpus standing status 2026-08-21, ask 1: they read `--cache-probe` as
    a command, ran it on the rig, and got a full rip with a 1h03m ETA. The flag
    was behaving as documented -- "measure the drive's readback cache BEFORE
    ripping" -- so the defect was that nothing told a caller how to measure
    WITHOUT ripping, which -I already does and which is the same idiom -I and
    -J use elsewhere.

    Three assertions, and the first two are the ones that would catch a future
    change to -x's meaning before a consumer does:

      * --cache-probe -I writes no audio. This is the probe-only guarantee.
      * --cache-probe alone DOES rip. If someone later makes -x exit after measuring --
        which is what was asked for, and which we declined with reasons -- this
        fails and forces the question back through a round instead of letting a
        documented flag change meaning quietly.
      * --help says how. A remedy that is only in a commit message is not a
        remedy; this makes the sentence a thing that runs.

    WHAT THIS DOES NOT COVER, said plainly: the probe itself never executes
    here. cache_probe.c refuses on image drivers, which have no cache to
    measure, so what is exercised is the DISPATCH around it -- whether -x
    proceeds into a rip -- and not a single cdio_read_audio_sectors() call.
    --cache-probe -I HAS now run to completion on real hardware -- 2026-08-25, PIONEER
    BD-RW BDR-209D, exit 0 in 15.9 s, drive returned, `Cache probe: at least
    2048 sectors ... search ceiling reached`. What this scenario exercises is
    still only the dispatch; the sentence is corrected rather than deleted
    because "no fixture reaches the measurement" and "nothing anywhere has"
    were one claim here and are now two.
    """
    out = WORK / "out_xprobe"
    ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                   "-L", "log", "-M", "sheet", "--cache-probe", "-I")
    if ec != 0:
        fail(f"cache_probe_only: --cache-probe -I exited {ec}")
    if out.exists() and any(p.suffix == ".flac" for p in out.iterdir()):
        fail("cache_probe_only: --cache-probe -I ripped audio -- the probe-only "
             "invocation is gone, and a caller measuring a drive now waits "
             "for a whole disc")
    if "Cache probe:" not in log:
        fail("cache_probe_only: --cache-probe -I reported no cache probe result at all")

    # The modifier half. Separate output directory so a leftover from the
    # check above cannot satisfy this one.
    out2 = WORK / "out_xrip"
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-o", "flac", "-D", out2, "-F", "{track}",
                 "-L", "log", "-M", "sheet", "--cache-probe")
    if ec != 0:
        fail(f"cache_probe_only: --cache-probe exited {ec}")
    if not (out2.exists() and any(p.suffix == ".flac" for p in out2.iterdir())):
        fail("cache_probe_only: --cache-probe alone did not rip. That may be an "
             "improvement, but it is a change to a documented flag and it "
             "belongs in a handshake round, not in a passing test")

    # Measured from the binary, not read from the option table (seam-rules
    # S-9). The substring is deliberately just the actionable half: pinning
    # the whole sentence would make every rewording a test failure.
    helptext = crip("--help")[1]
    if "measure without ripping" not in helptext:
        fail("cache_probe_only: --help no longer says how to measure without "
             "ripping, so the only fix for ask 1 has been undone")


def sc_sanitize():
    """P7's substitution tables, asserted against the running binary.

    WHY THIS SHAPE. The generator reads source and can only be as right as its
    parsing; nothing in it runs cyanrip. So this does the comparison the
    generator cannot -- it parses the committed contract's P7c table and rips
    with each -T mode, asserting the document predicts the filename that
    actually appears on disk. Seam rule S-9: limits are established by running
    the binary. It is also the only kind of check that can catch the generator
    misreading the table, because a wrong derivation and a wrong hand-written
    claim look identical in the document.

    WHAT IT COST TO NOT HAVE THIS. Platterpus's overwrite guard predicted a rip
    directory by rendering our naming template through their own two-entry copy
    of our substitution table. It got one character wrong, probed a directory
    that did not exist, found no audio, asked nothing, and a completed 14-track
    archival rip was overwritten by a 2-track one (round 13 [ASK A]). Neither
    contract described the substitutions; P1 documented only that the flag
    existed.

    WHICH COLUMN. P7c reports every compile-time branch, because availability
    is a property of the build and this suite runs on one platform. The column
    is chosen from the platform and stated out loud rather than inferred from
    the behaviour under test -- picking the column by measuring the thing the
    column is supposed to predict would make the assertion circular. It is
    found by its header, not by position: P7c had two branches until
    upstream's dad28a4 made a third (`__MACH__`) real, and CI's macOS job
    then compared its filenames with the column for every other system.

    QUOTES ARE HELD BACK from the per-character pass on purpose. They have two
    table rows and a parity rule, so folding them in would test the parity and
    the table at once and tell you nothing about which failed. They get their
    own block below.
    """
    contract = ROOT / "PROVIDER-CONTRACT.md"
    if not contract.exists():
        fail("sanitize: PROVIDER-CONTRACT.md is missing")
        return
    text = contract.read_text(encoding="utf-8")

    section = re.search(r"^### P7c .*?(?=^### P7d )", text, re.M | re.S)
    if not section:
        fail("sanitize: no P7c section in the contract -- round 13's blocking "
             "ask was to publish this table, and it is not there")
        return

    def unwrap(cell):
        cell = cell.strip().rstrip("†").strip()
        if cell == "unchanged":
            return None
        m = re.fullmatch(r"`(.*)`", cell)
        if not m:
            return "UNPARSED:" + cell
        # GFM tables escape a literal pipe as \| even inside a code span; it is
        # the one escape the table parser honours, so it is the one to undo.
        return m.group(1).replace("\\|", "|")

    header = next((l for l in section.group(0).splitlines()
                   if l.startswith("| character |")), None)
    if not header:
        fail("sanitize: P7c has no header row")
        return
    heads = [h.strip() for h in header.strip().strip("|").split("|")]
    if os.name == "nt":
        state = "`HAVE_WMAIN`"
    elif sys.platform == "darwin":
        state = "`__MACH__`"
    else:
        state = "elsewhere"

    rows = {}
    for line in section.group(0).splitlines():
        if not line.startswith("| `"):
            continue
        # Split on unescaped pipes only. `\|` is a cell's content, not a
        # boundary -- splitting on it drops the `|` row entirely, and a row
        # missing from a completeness check is the failure this test is for.
        cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
        if len(cells) != len(heads):
            fail(f"sanitize: P7c row has {len(cells)} cells, and its header "
                 f"{len(heads)}: {line}")
            continue
        ch = unwrap(cells[0])
        rows.setdefault(ch, []).append([unwrap(c) for c in cells[1:]])
    if not rows:
        fail("sanitize: P7c declares no rows at all -- a check satisfiable by "
             "finding nothing is the failure it guards")
        return

    # Column indices count from the first cell after the character's.
    try:
        col = {"simple": heads.index("`simple`") - 1,
               "unicode": heads.index("`unicode`") - 1,
               "os_simple": heads.index(f"`os_simple` {state}") - 1,
               "os_unicode": heads.index(f"`os_unicode` {state}") - 1}
    except ValueError:
        fail(f"sanitize: P7c has no {state} columns for this platform "
             f"(os.name={os.name!r}, sys.platform={sys.platform!r}): {heads}")
        return
    print(f"sanitize: asserting the {state} columns of P7c "
          f"(os.name={os.name!r}, sys.platform={sys.platform!r})")

    # `/` is excluded: P7c footnotes it because its result depends on the call
    # site rather than the mode, and it is asserted separately below.
    # `"` is excluded: two rows, parity rule, own block below.
    chars = [c for c in rows if c not in ('/', '"') and len(rows[c]) == 1]
    if len(chars) < 4:
        fail(f"sanitize: only {len(chars)} single-row characters to test "
             f"({chars}) -- too few to discriminate")
        return

    subject = "A".join([""] + chars + [""])          # A<A>A:A|A?A*A\A
    # -a parses key=value:key=value and treats \ as an escape, so a literal
    # colon and a literal backslash have to be escaped to reach the tag at all.
    encoded = subject.replace("\\", "\\\\").replace(":", "\\:")

    for mode in ("simple", "unicode", "os_simple", "os_unicode"):
        want = "".join((rows[c][0][col[mode]] or c) if c in rows else c
                       for c in subject)
        if "UNPARSED:" in want:
            fail(f"sanitize: P7c has a cell this test cannot read for {mode}: "
                 f"{want}")
            continue
        out = WORK / f"out_san_{mode}"
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-l", "1", "-o", "flac", "-D", out,
                     "-F", "{album}", "-L", "log", "-M", "sheet",
                     "-T", mode, "-a", f"album={encoded}")
        if ec != 0:
            fail(f"sanitize: -T {mode} exited {ec}")
            continue
        have = [p.name for p in out.iterdir() if p.suffix == ".flac"]
        if have != [want + ".flac"]:
            fail(f"sanitize: -T {mode} on {subject!r} produced {have}, and "
                 f"P7c predicts {[want + '.flac']}. The contract and the "
                 f"binary disagree about a filename, which is the exact "
                 f"failure round 13 [ASK A] was raised for")

    # The default. Parsed from P7a's own marker rather than hardcoded here:
    # two places naming the default is two places that can disagree.
    m = re.search(r"^\| `(\w+)` \*\(default\)\*", text, re.M)
    if not m:
        fail("sanitize: P7a marks no mode as the default")
    else:
        declared = m.group(1)
        out = WORK / "out_san_default"
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-l", "1", "-o", "flac", "-D", out,
                     "-F", "{album}", "-L", "log", "-M", "sheet",
                     "-a", f"album={encoded}")
        if ec != 0:
            fail(f"sanitize: the default-mode rip exited {ec}")
        else:
            have = [p.name for p in out.iterdir() if p.suffix == ".flac"]
            same = [p.name for p in (WORK / f"out_san_{declared}").iterdir()
                    if p.suffix == ".flac"]
            if have != same:
                fail(f"sanitize: with no -T the binary produced {have}, but "
                     f"P7a declares the default is `{declared}`, which "
                     f"produced {same}")

    # --- quotes: two rows, and a parity that other characters advance -------
    #
    # Measured, then written down -- not the reverse. Each case pins one thing:
    #   1. plain alternation, nothing in between
    #   2. ONE other substituted character in between flips the closing glyph,
    #      because the parity advances on every table match and not on quotes
    #   3. TWO put it back
    #   4. a {tag} boundary resets it, so identical rendered text gives two
    #      different filenames depending on where the scheme's braces fall
    #
    # 4 is the one a consumer cannot possibly guess, and the one that makes
    # "reconstruct the path from the metadata" wrong rather than merely fragile.
    qrows = rows.get('"')
    if not qrows or len(qrows) != 2:
        fail(f"sanitize: P7c has {len(qrows or [])} rows for `\"`, expected 2 "
             f"-- the parity below is meaningless without both glyphs")
        return
    open_q = qrows[0][col["unicode"]]
    close_q = qrows[1][col["unicode"]]
    lt = rows['<'][0][col["unicode"]] if '<' in rows else None
    star = rows['*'][0][col["unicode"]] if '*' in rows else None
    if not (open_q and close_q and lt and star):
        fail("sanitize: P7c's unicode column is missing a glyph the parity "
             "cases need")
        return

    for what, scheme, meta, want in (
            ("plain alternation", 'q"a"z', None,
             f"q{open_q}a{close_q}z"),
            ("one intervening substitution", 'q"a<b"z', None,
             f"q{open_q}a{lt}b{open_q}z"),
            ("two intervening substitutions", 'q"a<b*c"z', None,
             f"q{open_q}a{lt}b{star}c{close_q}z"),
            ("a {tag} boundary resets the parity", 'x"a{album}"z', "MID",
             f"x{open_q}aMID{open_q}z"),
            ("the same text with no boundary", 'x"aMID"z', None,
             f"x{open_q}aMID{close_q}z")):
        out = WORK / ("out_q" + str(abs(hash(what)) % 10**8))
        extra = ["-a", f"album={meta}"] if meta else []
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-l", "1", "-o", "flac", "-D", out,
                     "-F", scheme, "-L", "log", "-M", "sheet",
                     "-T", "unicode", *extra)
        if ec != 0:
            fail(f"sanitize/quotes ({what}): exited {ec}")
            continue
        have = [p.name for p in out.iterdir() if p.suffix == ".flac"]
        if have != [want + ".flac"]:
            fail(f"sanitize/quotes ({what}): scheme {scheme!r} produced "
                 f"{have}, expected {[want + '.flac']}")

    # And the two cases must actually differ, or the pair proves nothing.
    if f"x{open_q}aMID{open_q}z" == f"x{open_q}aMID{close_q}z":
        fail("sanitize/quotes: the two boundary cases predict the same name, "
             "so they cannot discriminate")

    # --- `/`: a separator or a character, decided by the call site ----------
    slash = rows.get('/')
    if not slash:
        fail("sanitize: P7c has no `/` row")
        return
    # In a tag value it is substituted, in all four modes.
    for mode in ("simple", "unicode", "os_simple", "os_unicode"):
        want = slash[0][col[mode]]
        if want is None:
            fail(f"sanitize: P7c says `/` is unchanged under {mode}; the "
                 f"footnote says it is the one row that is never unchanged")
            continue
        out = WORK / f"out_slash_{mode}"
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-l", "1", "-o", "flac", "-D", out,
                     "-F", "{album}", "-L", "log", "-M", "sheet",
                     "-T", mode, "-a", "album=a/b")
        if ec != 0:
            fail(f"sanitize/slash: -T {mode} exited {ec}")
            continue
        have = [p.name for p in out.iterdir() if p.suffix == ".flac"]
        if have != [f"a{want}b.flac"]:
            fail(f"sanitize/slash: -T {mode} on a tag value 'a/b' produced "
                 f"{have}, and P7c predicts {[f'a{want}b.flac']}")

    # In the scheme itself it is a directory separator, in every mode.
    for mode in ("simple", "unicode", "os_simple", "os_unicode"):
        out = WORK / f"out_sep_{mode}"
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-l", "1", "-o", "flac", "-D", out,
                     "-F", "sub/trk", "-L", "log", "-M", "sheet", "-T", mode)
        if ec != 0:
            fail(f"sanitize/separator: -T {mode} exited {ec}")
            continue
        if not (out / "sub" / "trk.flac").exists():
            fail(f"sanitize/separator: -T {mode} did not treat `/` in the "
                 f"naming scheme as a directory separator; P7d says it is one "
                 f"in all four modes. Found "
                 f"{sorted(str(p.relative_to(out)) for p in out.rglob('*'))}")

def p7f_cells():
    """P7f's rows for this platform's columns, as {mode: [cell, ...]} in rule
    order, or None after a failure. The column is chosen from the platform,
    as sc_sanitize() chooses P7c's, and never from the behaviour under test.
    """
    text = (ROOT / "PROVIDER-CONTRACT.md").read_text(encoding="utf-8")
    section = re.search(r"^### P7f .*?(?=^### |^## |\Z)", text, re.M | re.S)
    if not section:
        fail("P7f: no P7f section in the contract, so the path-component "
             "rules have no statement for a consumer to predict names from")
        return None
    lines = section.group(0).splitlines()
    header = next((l for l in lines if l.startswith("| rule |")), None)
    if not header:
        fail("P7f: no table header")
        return None
    heads = [h.strip() for h in header.strip().strip("|").split("|")]
    state = ("`HAVE_WMAIN`" if os.name == "nt" else
             "`__MACH__`" if sys.platform == "darwin" else "elsewhere")
    try:
        col = {"simple": heads.index("`simple`"),
               "unicode": heads.index("`unicode`"),
               "os_simple": heads.index(f"`os_simple` {state}"),
               "os_unicode": heads.index(f"`os_unicode` {state}")}
    except ValueError:
        fail(f"P7f: no {state} columns: {heads}")
        return None
    rows = [l for l in lines if re.match(r"\| \d+ \|", l)]
    if len(rows) < 3:
        fail(f"P7f: {len(rows)} rule rows, where the lap gave at least three")
        return None
    out = {}
    for mode, i in col.items():
        out[mode] = [[c.strip() for c in r.strip().strip("|").split("|")][i]
                     for r in rows]
    return out


def sc_path_component_rules():
    """Round 36 lap 12 S10's rules for a component a tag value is part of, as
    P7f states them, asserted against the files the binary writes.

    WHAT IT COST TO NOT HAVE THEM. Measured at ed37997 with -D
    <root>/{album_artist}/{album}, in all four modes: `album=..` put the rip
    a directory above where it was asked for, at exit 0, and a U+0001 went
    into a name. Platterpus's overwrite guard predicts our folder from P7, so
    the prediction is the thing under test: each expected name is read from
    P7f's cells for this platform, never written here.
    """
    cells = p7f_cells()
    if cells is None:
        return

    def dot_glyph(cell):
        m = re.fullmatch(r"each dot as `(.+?)`.*", cell)
        return m.group(1) if m else None

    def control(cell, ch):
        if cell == "unchanged":
            return ch
        if cell == "each as `_`":
            return "_"
        if cell.startswith("each as its Control Picture"):
            return chr(0x2400 + ord(ch))
        return None

    def device(cell, name):
        return {"unchanged": name, "`_` after the name": name + "_"}.get(cell)

    for mode, (r1, r2, r3, *_rest) in cells.items():
        dot, ctl, dev = dot_glyph(r1), control(r2, "\x01"), device(r3, "NUL")
        if None in (dot, ctl, dev):
            fail(f"P7f: {mode}: cells this test cannot read: {r1!r}, {r2!r}, "
                 f"{r3!r}")
            continue
        root = WORK / f"pcr_{mode}"
        before = set(WORK.iterdir())
        ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                       "-P", "0", "-o", "flac", "-T", mode,
                       "-D", f"{root}/{{album_artist}}/{{album}}",
                       "-F", "{track} {title}", "-L", "log", "-M", "sheet",
                       "-a", "album=..:album_artist=NUL",
                       "-t", "1=title=A\x01B")
        if ec != 0:
            fail(f"P7f: {mode}: cyanrip exited {ec}")
            print(log)
            continue
        folder = root / dev / (dot * 2)
        want = {folder / f"1 A{ctl}B.flac", folder / "2 Unknown track.flac",
                folder / "log.log", folder / "sheet.cue"}
        # Everything the rip wrote, wherever it went: with the first rule
        # reverted, `..` puts it all in root/NUL's parent, which is root, and
        # a `..` higher up would put it beside root, which `stray` catches.
        got = {p for p in root.rglob("*") if p.is_file()}
        stray = set(WORK.iterdir()) - before - {root}
        if stray:
            fail(f"P7f: {mode}: written outside {root.name}: "
                 f"{sorted(map(str, stray))}")
        if got != want:
            fail(f"P7f: {mode}: files on disk are not the names P7f predicts\n"
                 f"    want: {sorted(map(str, want))}\n"
                 f"    got:  {sorted(map(str, got))}")
        else:
            print(f"P7f: {mode}: {folder.relative_to(WORK)} as predicted")


def sc_names_shortened():
    """The fourth path-component rule and its log block, end to end.

    Platterpus's round 36 lap 13 S4: a component a tag value is part of that
    would exceed 255 bytes is shortened at a character boundary, keeping the
    track number and the extension, the tags keeping the value whole, and the
    log saying so, in the wording our round 37 lap 1 S7 gave and their lap 2
    S5 accepted. Before .28 such a rip failed at the first open with
    ENAMETOOLONG; their app refuses it before Start until .28 is its default.

    Every expected length here is computed from the inputs, not read from the
    binary: the block's `N bytes as rendered` against the name the scheme
    makes of them, and its names against the files on disk.
    """
    album = "\u00c4" * 140                       # 280 bytes of UTF-8
    root = WORK / "names_shortened"
    ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-o", "flac,wav",
                   "-D", f"{root}/{{album}} [{{format}}]",
                   "-a", f"album={album}", "-t", f"1=title={album}",
                   "-t", "2=title=Short")
    if ec != 0:
        fail(f"names_shortened: cyanrip exited {ec}")
        print(log)
        return
    rendered = {"folder": [len(f"{album} [{f}]".encode()) for f in ("FLAC", "WAV")],
                "track 1, flac": [len(f"1 - {album}.flac".encode())],
                "track 1, wav": [len(f"1 - {album}.wav".encode())],
                "cue sheet": [len(f"{album}.cue".encode())] * 2,
                "log": [len(f"{album}.log".encode())] * 2}

    m = re.search(r"(?ms)^Names shortened:\n(.*?)\n\n", log)
    if not m:
        fail("names_shortened: no `Names shortened:` block in the log")
        print(log)
        return
    if not re.search(r"(?ms)^Pregap searches:\n.*?\n\nNames shortened:\n", log):
        fail("names_shortened: the block does not follow `Pregap searches:` "
             "and its blank line, where our round 37 lap 1 S7 put it")
    entries = []
    for line in m.group(1).splitlines():
        # Split from the right on the fixed tail, as Platterpus's reader does:
        # a name may hold ": " and parentheses
        e = re.fullmatch(r"    (folder|track \d+, \w+|cue sheet|log): (.*) "
                         r"\((\d+) bytes as rendered\)", line)
        if not e:
            fail(f"names_shortened: a line not of the shape: {line!r}")
            continue
        entries.append((e.group(1), e.group(2), int(e.group(3))))

    whats = [w for w, _n, _r in entries]
    want_order = ["folder", "folder", "track 1, flac", "track 1, wav",
                  "cue sheet", "cue sheet", "log", "log"]
    if whats != want_order:
        fail(f"names_shortened: entries {whats}, where folders, then tracks, "
             f"then the cue sheets and the logs were expected: {want_order}")
    for what in rendered:
        got = sorted(r for w, _n, r in entries if w == what)
        if got != sorted(rendered[what]):
            fail(f"names_shortened: {what}: rendered lengths {got}, and the "
                 f"inputs make {sorted(rendered[what])}")

    on_disk = {p.name: p for p in root.rglob("*")}
    for what, name, _r in entries:
        if name not in on_disk:
            fail(f"names_shortened: {what} {name[:20]!r}... is not a name on disk")
        elif len(name.encode()) > 255:
            fail(f"names_shortened: {what} is {len(name.encode())} bytes")
        if what.startswith("track 1") and not (name.startswith("1 - ")
                                               and name.endswith("." + what[-4:].strip(" ,"))):
            fail(f"names_shortened: {what} lost its number or extension: "
                 f"{name[:8]!r}...{name[-8:]!r}")
    over = [p for p in on_disk if len(p.encode()) > 255]
    if over:
        fail(f"names_shortened: names over 255 bytes on disk: {over}")
    # crip() reads the log with errors="replace", so a cut inside a
    # character shows as U+FFFD there, and as a surrogate in a name on disk
    for what, name, _r in entries:
        if "\ufffd" in name:
            fail(f"names_shortened: {what} was cut inside a character")
    for p in on_disk:
        try:
            p.encode("utf-8")
        except UnicodeEncodeError:
            fail(f"names_shortened: {p!r} on disk is not UTF-8")

    # The tags keep the value whole
    flac = next((p for n, p in on_disk.items() if n.endswith(".flac")
                 and n.startswith("1 - ")), None)
    if flac is None:
        fail("names_shortened: no track 1 FLAC on disk")
    else:
        title = probe(flac, "-show_entries", "format_tags=title")
        if title != album:
            fail(f"names_shortened: the title tag is {len(title.encode())} bytes, "
                 f"not the 280 given")

    # Nothing shortened, nothing printed
    ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-o", "flac", "-D", f"{root}_none",
                   "-a", "album=Short")
    if ec != 0 or "Names shortened:" in log:
        fail(f"names_shortened: a rip shortening nothing exited {ec} or "
             f"printed the block")
    if not fails:
        print(f"names_shortened: {len(entries)} entries, each on disk, the "
              f"rendered lengths the inputs make")


def sc_enhanced_cd():
    """A trailing data track must not be able to publish a garbage disc ID.

    THE DEFECT. cyanrip treats a data track in LAST position as a CD-Extra
    second session and takes CRIP_XA_INTERVAL frames off the preceding audio
    track, because libcdio reports the inter-session link area as part of it.
    The subtraction was unguarded. On a TOC where the gap does not fit, the LSN
    went negative, discid.c left-shifted a negative int -- undefined behaviour,
    and UBSan says so at discid.c:87 -- and the run published

        toc=1+2+4294956496+150+375        CDDB ID: FFFF6E02

    at exit 0, with no diagnostic whatsoever in a default build. Nothing else
    in the output looked wrong: 3 tracks, the right total time. That is a
    confident wrong field in an archival record, which is the single outcome
    this program exists not to produce.

    Found while answering a NEXT-ROUND question from Platterpus about
    two-session (Enhanced CD) TOCs -- they asked because a mishandled session
    gap shifts every sector number and silently breaks the disc ID, and
    therefore AccurateRip and CTDB, across a whole class of discs. They were
    right that it was worth asking; the answer turned out to be worse than
    "we handle it".

    BOTH SHAPES ARE COVERED, and the second one only because the first write-up
    of this was wrong. ecd.cue is the disc whose gap does NOT fit, committed,
    and it pins the refusal. The well-formed disc needs 11400 sectors of audio
    ahead of the data track -- 29.6 MB -- which this file twice called
    impossible, and gen_fixtures.py called impossible before that. Both were
    reasoning about what can be COMMITTED. A fixture does not have to be: the
    big one is built in the temp workdir at test time and costs the repository
    nothing, which is a `for` loop rather than a hardware session.

    WHAT NEITHER SHAPE SETTLES: whether 11400 is the RIGHT number to remove
    from a physical Enhanced CD. These are images, and on an image the data
    track starts immediately after the audio, so the gap is carved out of real
    audio bytes. What libcdio reports for track 2's last LSN on a pressed
    CD-Extra disc is not knowable from here, and the constant is inherited from
    upstream unverified. That question needs a disc and is round 13 §J.

    The strongest assertion below is not "the numbers look sane", which garbage
    can satisfy. It is that the leadout in the MusicBrainz TOC equals the last
    audio track's own End LSN plus 151, both read out of the same run -- an
    invariant between two fields of one artifact, which is what a negative LSN
    breaks and what a plausible-looking wrong number cannot satisfy.
    """
    # -X: track 3 is cdda.bin's audio sectors under a MODE1 label, so ripping
    # it, as cyanrip does from the upstream sync of 2026-10-12, reports every
    # sector's EDC as failed and exits 1. That is true of the fixture and is
    # not what this scenario is about.
    rip("ecd", "ecd.cue", "-X")
    out = (WORK / "ecd.log").read_text(encoding="utf-8")
    log = (WORK / "out_ecd" / "log.log").read_text(encoding="utf-8")

    if not SANITIZED:
        unprobed("enhanced_cd: UBSan/ASan is not compiled into this build, so "
                 "the 'runtime error' check below proved nothing. Run "
                 "tools/sanitize-run.py for the instrumented sweep.")
    elif "runtime error" in out:
        fail(f"enhanced_cd: the sanitizer fired: "
             f"{[l for l in out.splitlines() if 'runtime error' in l]}")

    if "CD-Extra session gap does not fit" not in out:
        fail("enhanced_cd: no diagnostic about the session gap. Either the "
             "guard is gone -- in which case the numbers below are garbage -- "
             "or it was reworded, which is contract surface and belongs in a "
             "round")

    # Every End LSN in the log, in track order.
    ends = [int(m) for m in re.findall(r"^    End LSN:     (-?\d+)", log, re.M)]
    if len(ends) != 3:
        fail(f"enhanced_cd: found {len(ends)} End LSN lines, expected 3")
        return
    if any(e < 0 for e in ends):
        fail(f"enhanced_cd: a negative End LSN reached the log: {ends}. "
             f"The session-gap guard is not holding")

    starts = [int(m) for m in re.findall(r"^    Start LSN:   (-?\d+)", log, re.M)]
    if len(starts) != 3:
        fail(f"enhanced_cd: found {len(starts)} Start LSN lines, expected 3")
        return

    # The last AUDIO track is track 2 here; track 3 is the data track and is
    # excluded from the disc ID by design. Read that from the log rather than
    # assuming it, so the assertion still means something if the fixture grows.
    if not re.search(r"^Track 3 is data", log, re.M):
        fail("enhanced_cd: track 3 was not identified as data")

    # NO DISC ID, FROM THE UPSTREAM SYNC OF 2026-10-12. The IDs now follow
    # libdiscid (upstream's b40c1f0): the lead-out they use stands one session
    # gap before the data track whatever the TOC was adjusted to, and here that
    # is before track 1, so no ID is generated and the run says so. Until the
    # sync the IDs were computed from the TOC the guard had just left alone,
    # which no other implementation would produce for this disc. The TOC and
    # CDDB checks moved to the well-formed disc below, whose IDs are libdiscid's
    # and this fork's old ones alike.
    _, info = crip("-d", WORK / "ecd.cue", "-I", "-N", "-A", "-U", "-P", "0")
    if not SANITIZED:
        unprobed("enhanced_cd/-I: UBSan/ASan is not compiled into this build, so "
                 "the 'runtime error' check below proved nothing. Run "
                 "tools/sanitize-run.py for the instrumented sweep.")
    elif "runtime error" in info:
        fail(f"enhanced_cd: the sanitizer fired during -I: "
             f"{[l for l in info.splitlines() if 'runtime error' in l]}")
    if not re.search(r"^Disc TOC is invalid, skipping DiscID generation!$",
                     info, re.M):
        fail("enhanced_cd: no `Disc TOC is invalid` line in the -I output, so "
             "the run said nothing about the IDs it did not generate")
    if "toc=" in info or re.search(r"^(DiscID|CDDB ID):", log, re.M):
        fail("enhanced_cd: a disc ID was published for a TOC whose lead-out "
             "stands before track 1")

    expect("ecd", "1.flac", "2.flac", "log.log", "sheet.cue")

    # --- and the case where the gap DOES fit -------------------------------
    #
    # This was written off twice as needing hardware: gen_fixtures.py's header
    # said a trailing data track "cannot fit in a bundled-size fixture", and
    # ecd.cue's own header said the well-formed path "needs a real disc". Both
    # were reasoning about what can be COMMITTED, and the fixture does not have
    # to be committed -- 29.6 MB of BIN is unreasonable in a repository and
    # entirely reasonable in a temp directory that exists for the length of one
    # test. CLAUDE.md's rule is to check whether a different image can reach it
    # before accepting that nothing can; the answer here was a `for` loop.
    #
    # Track 2 spans 150..11999, which is 11850 frames, so CRIP_XA_INTERVAL
    # fits with room: 11999 - 11400 = 599, still past the track's own start.
    # The read is therefore 150..599 -- 450 frames -- so the fixture is large
    # and the rip is not.
    big = WORK / "ecdbig.bin"
    with big.open("wb") as fh:
        chunk = (FIX / "cdda.bin").read_bytes()
        for _ in range(21):                 # 21 * 600 = 12600 sectors
            fh.write(chunk)
    (WORK / "ecdbig.cue").write_text(
        'FILE "ecdbig.bin" BINARY\n'
        "  TRACK 01 AUDIO\n"
        "    INDEX 01 00:00:00\n"
        "  TRACK 02 AUDIO\n"
        "    INDEX 01 00:02:00\n"
        "  TRACK 03 MODE1/2352\n"
        "    INDEX 01 02:40:00\n", encoding="utf-8")

    rip("ecdbig", "ecdbig.cue", "-X")        # -X: as for ecd.cue above
    bigout = (WORK / "ecdbig.log").read_text(encoding="utf-8")
    biglog = (WORK / "out_ecdbig" / "log.log").read_text(encoding="utf-8")

    if not SANITIZED:
        unprobed("enhanced_cd/wellformed: UBSan/ASan is not compiled into this build, so "
                 "the 'runtime error' check below proved nothing. Run "
                 "tools/sanitize-run.py for the instrumented sweep.")
    elif "runtime error" in bigout:
        fail(f"enhanced_cd/wellformed: the sanitizer fired: "
             f"{[l for l in bigout.splitlines() if 'runtime error' in l]}")
    if "CD-Extra session gap does not fit" in bigout:
        fail("enhanced_cd/wellformed: the guard refused a gap that fits. "
             "Track 2 is 11850 frames against an 11400 frame gap, so this is "
             "the guard being wrong, not the disc")

    # THE POINT OF THIS HALF. The old wording called an 11400-frame session
    # adjustment a read offset -- a field that is normally worth one frame --
    # so a consumer reading `End LSN: 11999 (with offset: 599)` would attribute
    # 11400 frames to `-s`. Both clauses of the replacement are asserted.
    m = re.search(r"^    End LSN:     (\d+) "
                  r"\(less (\d+) frame CD-Extra session gap, read to: (-?\d+)\)$",
                  biglog, re.M)
    if not m:
        ends = re.findall(r"^    End LSN:.*$", biglog, re.M)
        fail(f"enhanced_cd/wellformed: no session-gap End LSN line. Found "
             f"{ends}. If one of those says `(with offset:` then the two "
             f"causes have been collapsed back into one label")
    else:
        sig, gap, read_to = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if sig - gap != read_to:
            fail(f"enhanced_cd/wellformed: the line says {sig} less {gap} "
                 f"frames reads to {read_to}, and {sig} - {gap} is "
                 f"{sig - gap}. The three numbers on one line disagree")
        # No -s is passed by rip(), so the gap is the whole delta here. Stated
        # as an assertion rather than assumed: if rip() ever grows an offset,
        # this fires instead of silently checking something weaker.
        if gap != 11400:
            fail(f"enhanced_cd/wellformed: the gap is reported as {gap} frames "
                 f"and CRIP_XA_INTERVAL is 11400")

        # The disc IDs. The TOC string is printed by the lookup path, not by a
        # rip, so it takes its own -I run; asserting it separately is what pins
        # the lead-out itself rather than only the length field derived from
        # it. libdiscid's lead-out, one session gap before the data track, is
        # where the cut leaves track 2's end, so the two must agree.
        _, info = crip("-d", WORK / "ecdbig.cue", "-I", "-N", "-A", "-U",
                       "-P", "0")
        t = re.search(r"toc=(\d+)\+(\d+)\+(\d+)((?:\+\d+)*)", info)
        if not t:
            fail("enhanced_cd/wellformed: no MusicBrainz TOC string in the -I "
                 "output")
        else:
            leadout = int(t.group(3))
            if leadout != read_to + 151:
                fail(f"enhanced_cd/wellformed: the TOC leadout is {leadout} "
                     f"but track 2 reads to {read_to}, so it should be "
                     f"{read_to + 151}. These are two fields of one artifact "
                     f"and they disagree")
            if int(t.group(2)) != 2:
                fail(f"enhanced_cd/wellformed: the TOC's last track is "
                     f"{t.group(2)}, expected 2 -- the data track must not "
                     f"appear in the disc ID")
            # The CDDB ID's middle 16 bits are the disc length in seconds,
            # the field that read 0xFF6E when the LSN went negative.
            c = re.search(r"^CDDB ID:\s+([0-9A-F]{8})$", biglog, re.M)
            if not c:
                fail("enhanced_cd/wellformed: no CDDB ID line in the log")
            else:
                want = leadout // 75 - 150 // 75
                have = (int(c.group(1), 16) >> 8) & 0xFFFF
                if have != want:
                    fail(f"enhanced_cd/wellformed: CDDB ID {c.group(1)} "
                         f"carries a length field of {have}, and the TOC "
                         f"says {want}")

    # UPSTREAM ISSUE 168: a positive offset on an Enhanced CD. The frame the
    # offset needs past track 2's end is session 1's lead-out, and the read was
    # bounded by the disc's end instead, so it came from the drive: the gap's
    # bytes went into the track (here, sector 600 of the image, cdda.bin's
    # first sector, which is not silence), and a failed read there marked a
    # track whose own sectors all read as read with errors. Upstream's rip
    # hangs on it at -P 0 -Z 2. Bounded now as at the disc's end: appended
    # silence, or under -O one read. Asserted against the image's bytes.
    sec = 2352
    src = big.read_bytes()
    if src[600 * sec:600 * sec + 24] == bytes(24):
        fail("enhanced_cd/offset: the gap's first 24 bytes are silence, so "
             "this check could not tell a read from appended silence")
    rip("ecdoffs", "ecdbig.cue", "-X", "-s", "6", "-o", "pcm")
    olog = (WORK / "out_ecdoffs" / "log.log").read_text(encoding="utf-8")
    t2 = (WORK / "out_ecdoffs" / "2.pcm").read_bytes()
    if t2[:-24] != src[150 * sec + 24:600 * sec]:
        fail("enhanced_cd/offset: track 2 at +6 samples is not the image's "
             "sectors 150 to 599 moved by 24 bytes")
    if t2[-24:] != bytes(24):
        which = ("the session gap's bytes"
                 if t2[-24:] == src[600 * sec:600 * sec + 24] else "neither")
        fail(f"enhanced_cd/offset: track 2's last 6 samples are {which}, "
             "not appended silence")
    # An image never answers the last-session query, so since .35 the cut is
    # said to be an assumption, on the line between (sc_session_gap_assumed).
    if not re.search(r"^    End LSN:     11999 \(less 11400 frame CD-Extra "
                     r"session gap, read to: 599\)\n    Session gap: not "
                     r"determined \(the last-session query failed; 11400 frames "
                     r"cut by assumption\)\n    Appended:    6 samples "
                     r"of silence \(1 frame past the last audio sector, not "
                     r"read\)$", olog, re.M):
        fail("enhanced_cd/offset: track 2's block does not say it read to 599, "
             "that the cut was assumed, and that it appended 6 samples of "
             "silence, one frame past the last audio sector")
    if "read with errors" in olog:
        fail("enhanced_cd/offset: a track read with errors at +6 samples")

    # An offset-only line must still read exactly as it always has, on a disc
    # with no trailing data track. This is the half that must NOT have moved.
    rip("ecdoff", "basic.cue", "-s", "10")
    offlog = (WORK / "out_ecdoff" / "log.log").read_text(encoding="utf-8")
    if not re.search(r"^    End LSN:     \d+ \(with offset: -?\d+\)$", offlog,
                     re.M):
        fail("enhanced_cd/wellformed: the offset-only End LSN wording changed. "
             "It was left byte-identical on purpose -- Platterpus parses it, "
             "and this change was supposed to ADD a shape, not reword one")
    if "CD-Extra session gap" in offlog:
        fail("enhanced_cd/wellformed: a disc with no data track reported a "
             "CD-Extra session gap")

def sc_bad_sector():
    """ONE UNREADABLE SECTOR, AND THE RETRY LIMIT THAT HUNG ON IT.

    Found 2026-09-23 by fault injection, with no drive: tests/badsector.c
    fails every read of the image overlapping one sector, as a drive fails the
    whole command. At the DEFAULT paranoia level, the one every consumer uses,
    `-r 3` never returned. libcdio-paranoia compares its per-frame retry
    counter with the limit only at multiples of 5, so 3 is never matched and
    the skip it gates never happens. Platterpus exposes -r to users, and their
    rig was left at 3. crip_frame_retry_limit() rounds the per-frame half up.

    What it asserts, each against something other than our own wording:
      * the rip RETURNS, inside crip()'s timeout -- the hang is the defect;
      * the shim really failed reads, so a green run is not a vacuous one;
      * track 2 reports `read with errors.` and `Ripping errors:` counts them
        -- the arm of the per-track line no test had reached (their D4);
      * track 1 and every sector of track 2 outside the damage are the
        source .bin's bytes, and the damaged ones are zero, not invented audio;
      * the Retry limit line gives both numbers for -r 3, and is unchanged for
        -r 10, the multiple-of-5 control.
    """
    needs_preload_shim("bad_sector")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"bad_sector: the shim was not built or not passed ({shim!r})")
        return
    src = (FIX / "cdda.bin").read_bytes()
    sec = 2352
    bad = 400  # disc sector; track 2 is 300..599 in basic.cue

    for r, want_retry in (
            ("3", "Retry limit:    3 (per whole-track re-read; 5 per frame, "
                  "rounded up to a multiple of 5, the only values "
                  "libcdio-paranoia checks)"),
            ("10", "Retry limit:    10 (per frame, and per whole-track re-read)")):
        out = WORK / f"out_bad_sector_{r}"
        count = WORK / f"bad_sector_{r}.count"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                   CRIP_BAD_SECTOR=str(bad), CRIP_BAD_OUT=str(count),
                   # An instrumented binary insists on being first in the
                   # link order; the shim only interposes stdio.
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        rec = WORK / f"bad_sector_{r}.json"
        try:
            ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                           "-r", r, "-o", "pcm", "-D", out, "-F", "{track}",
                           "-L", "log", "-M", "sheet", "--diagnostics", rec,
                           env=env)
        except subprocess.TimeoutExpired:
            fail(f"bad_sector: -r {r} did not return within crip()'s timeout on "
                 f"one unreadable sector -- the per-frame limit is not reaching "
                 f"libcdio-paranoia as a multiple of 5")
            continue
        (WORK / f"bad_sector_{r}.log").write_text(log, encoding="utf-8")
        failed = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
        if failed < 1:
            fail(f"bad_sector: -r {r}: the shim failed no reads, so nothing "
                 f"below tests a bad sector")
            continue
        text = (out / "log.log").read_text(errors="replace", encoding="utf-8") if (out / "log.log").exists() else ""
        if want_retry not in text.splitlines():
            fail(f"bad_sector: -r {r}: no line {want_retry!r} in the log")
        if "Track 1 read with no error reported." not in text.splitlines():
            fail(f"bad_sector: -r {r}: track 1 should read clean")
        if "Track 2 read with errors." not in text.splitlines():
            fail(f"bad_sector: -r {r}: track 2 does not report `read with errors.`")
        # The drive's half -- the count less the skips the suffix names -- is
        # what counts the failed reads; the skips must be the disc block's.
        m = ripping_errors(text)
        if not m or m[0] - m[1] < 1:
            fail(f"bad_sector: -r {r}: `Ripping errors:` does not count the "
                 f"bad sector ({m[2] if m else 'absent'})")
        elif m[1] != disc_skips(text):
            fail(f"bad_sector: -r {r}: {m[2]!r} names {m[1]} skip(s) and the "
                 f"disc block records {disc_skips(text)}")
        t1 = (out / "1.pcm").read_bytes() if (out / "1.pcm").exists() else b""
        t2 = (out / "2.pcm").read_bytes() if (out / "2.pcm").exists() else b""
        if t1 != src[:300 * sec]:
            fail(f"bad_sector: -r {r}: track 1 is not the source's bytes")
        if len(t2) != 300 * sec:
            fail(f"bad_sector: -r {r}: track 2 is {len(t2)} bytes, not {300 * sec}")
            continue
        differ = [i for i in range(300)
                  if t2[i * sec:(i + 1) * sec] != src[(300 + i) * sec:(301 + i) * sec]]
        if (bad - 300) not in differ:
            fail(f"bad_sector: -r {r}: the bad sector came back as source audio, "
                 f"so it was not bad")
        if any(not (bad - 300 - 8 <= i <= bad - 300 + 8) for i in differ):
            fail(f"bad_sector: -r {r}: sectors far from the bad one differ from "
                 f"the source: {differ}")
        if any(t2[i * sec:(i + 1) * sec] != bytes(sec) for i in differ):
            fail(f"bad_sector: -r {r}: a damaged sector holds non-zero audio -- "
                 f"invented rather than skipped")
        check_error_positions(f"bad_sector: -r {r}", rec, text, 300, 600, bad, True)
        note(f"bad_sector: -r {r}: {failed} failed read(s); sectors "
             f"{[300 + i for i in differ]} zeroed, the rest identical to the source")

    # -Z 2: every track read three times, so a track's log block is the last
    # read and paranoia_all_reads is all three. On a fixture read once the two
    # agree by construction and cannot tell each other apart, which is the
    # round-5 defect the record exists to avoid; this run separates them.
    out, rec = WORK / "out_bad_sector_z", WORK / "bad_sector_z.json"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
               CRIP_BAD_SECTOR=str(bad), CRIP_BAD_OUT=str(WORK / "bad_sector_z.count"),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    try:
        ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                       "-r", "10", "-Z", "2", "-o", "pcm", "-D", out,
                       "-F", "{track}", "-L", "log", "-M", "sheet",
                       "--diagnostics", rec, env=env)
    except subprocess.TimeoutExpired:
        fail("bad_sector: -Z 2 did not return within crip()'s timeout")
        return
    text = (out / "log.log").read_text(errors="replace", encoding="utf-8") if (out / "log.log").exists() else ""
    check_error_positions("bad_sector: -Z 2", rec, text, 300, 600, bad, False)
    blocks, _ = paranoia_counts(text)
    try:
        alls = json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"][1]["paranoia_all_reads"]
    except Exception:
        alls = None
    if len(blocks) == 2 and alls and alls["READ"] <= blocks[1].get("READ", 0):
        fail(f"bad_sector: -Z 2: track 2's paranoia_all_reads READ {alls['READ']} "
             f"is not above its last read's {blocks[1].get('READ', 0)}, so it "
             f"does not cover every read")


def sc_failed_reads():
    """EACH READ THE CDDA LAYER FAILED, WITH THE SENSE LIBCDIO HELD (US-14).

    Our round 44 lap 3 S16, built for `.37` as record /15. tests/badsector.c
    fails every read of the image that overlaps sector 400, in track 2, and
    with CRIP_BAD_SENSE set its mmc_last_cmd_sense() returns fixed bytes, as
    libcdio's Linux driver returns a failed READ CD's sense. Checked against
    the shim and SPC's layout, not against our own wording:
      * track 1, which reads clean, has [] and 0;
      * every entry of track 2 spans sector 400, the sector the shim failed;
      * each entry's sense is the shim's bytes, and its key, ASC and ASCQ are
        those bytes' 2 (low four bits), 12 and 13;
      * the entries kept plus those dropped equal the times the shim was
        asked, so each failed read asked once and no other read asked;
      * -Z 3 passes the cap: 64 kept, the rest counted as dropped;
      * without CRIP_BAD_SENSE the same reads say libcdio returned none,
        which an image driver always does.
    A drive's own sense is the round's run's to show (HW-1 and HW-22).
    """
    needs_preload_shim("failed_reads")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"failed_reads: the shim was not built or not passed ({shim!r})")
        return
    bad = 400
    # Fixed format, VALID set, MEDIUM ERROR, information 190h (sector 400),
    # ASC 11h, ASCQ 00h: an unrecovered read error, as a drive reports one.
    sense = "f00003000001900a000000001100000000000000"
    raw = bytes.fromhex(sense)
    want = (raw[2] & 0x0f, raw[12], raw[13])

    def rip(tag, extra, with_sense):
        out, rec = WORK / f"out_failed_reads_{tag}", WORK / f"failed_reads_{tag}.json"
        asked = WORK / f"failed_reads_{tag}.asked"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                   CRIP_BAD_SECTOR=str(bad),
                   CRIP_BAD_OUT=str(WORK / f"failed_reads_{tag}.count"),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        if with_sense:
            env.update(CRIP_BAD_SENSE=sense, CRIP_BAD_SENSE_OUT=str(asked))
        try:
            crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-r", "10", *extra, "-o", "pcm", "-D", out, "-F", "{track}",
                 "-L", "log", "-M", "sheet", "--diagnostics", rec, env=env)
        except subprocess.TimeoutExpired:
            fail(f"failed_reads: {tag}: the rip did not return")
            return None, 0
        try:
            states = json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            fail(f"failed_reads: {tag}: no record to read: {exc}")
            return None, 0
        n = int(asked.read_text(encoding="utf-8").strip()) if asked.exists() else 0
        return states, n

    for tag, extra in (("once", []), ("z5", ["-Z", "5"])):
        states, asked = rip(tag, extra, True)
        if not states:
            continue
        t1, t2 = states[0], states[1]
        if t1.get("failed_reads") != [] or t1.get("failed_reads_dropped") != 0:
            fail(f"failed_reads: {tag}: track 1 read clean, and has "
                 f"{t1.get('failed_reads')!r} and {t1.get('failed_reads_dropped')!r}")
        fr, dropped = t2.get("failed_reads"), t2.get("failed_reads_dropped")
        if not isinstance(fr, list) or not fr or not isinstance(dropped, int):
            fail(f"failed_reads: {tag}: track 2's failed_reads is {fr!r}, "
                 f"dropped {dropped!r}, after the shim failed sector {bad}")
            continue
        if asked < 1 or len(fr) + dropped != asked:
            fail(f"failed_reads: {tag}: {len(fr)} kept and {dropped} dropped, "
                 f"and the shim was asked for sense {asked} time(s)")
        if len(fr) > 64:
            fail(f"failed_reads: {tag}: {len(fr)} entries, more than the cap of 64")
        if tag == "z5" and (len(fr) != 64 or dropped < 1):
            fail(f"failed_reads: z5: the reads of track 2 keep {len(fr)} with "
                 f"{dropped} dropped; they should pass the cap of 64")
        for e in fr:
            if not (e["lsn"] <= bad < e["lsn"] + e["sectors"]):
                fail(f"failed_reads: {tag}: entry {e!r} does not span sector "
                     f"{bad}, the one the shim failed")
                break
            if e.get("sense") != sense or \
                    (e.get("sense_key"), e.get("asc"), e.get("ascq")) != want:
                fail(f"failed_reads: {tag}: entry {e!r} is not the shim's sense "
                     f"{sense} with key, ASC and ASCQ {want}")
                break
            # .38 (our round 45 lap 1 S17): when it returned, since the open
            if not (isinstance(e.get("ms_since_open"), int) and e["ms_since_open"] >= 0
                    and re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$",
                                 e.get("utc") or "")):
                fail(f"failed_reads: {tag}: entry {e!r} has no time")
                break
        ms = [e.get("ms_since_open") for e in fr]
        if all(isinstance(m, int) for m in ms) and ms != sorted(ms):
            fail(f"failed_reads: {tag}: the entries are not in the order they returned: {ms}")
        note(f"failed_reads: {tag}: track 2 keeps {len(fr)} failed read(s), "
             f"{dropped} dropped, sense asked {asked} time(s)")

    states, _ = rip("nosense", [], False)
    if states:
        fr = states[1].get("failed_reads") or []
        if not fr or any(e.get("sense") is not None or
                         e.get("sense_reason") != "libcdio returned none" for e in fr):
            fail(f"failed_reads: an image holds no sense, and track 2's entries "
                 f"are {fr[:2]!r}")


def _crip_on_terminal(args, cwd, cols=None):
    """cyanrip with a pseudo-terminal as its stdout, as a person runs it:
    (exit, text). Only where the platform has one. `cols` sets the terminal's
    width before cyanrip starts."""
    import pty
    import select
    master, slave = pty.openpty()
    if cols:
        import fcntl
        import struct
        import termios
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, cols, 0, 0))
    p = subprocess.Popen([CRIP, *map(str, args)], stdout=slave, stderr=slave,
                         stdin=subprocess.DEVNULL, cwd=cwd)
    os.close(slave)
    out = b""
    while True:
        ready, _, _ = select.select([master], [], [], 60)
        if not ready:
            break
        try:
            chunk = os.read(master, 65536)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    p.wait(timeout=60)
    os.close(master)
    return p.returncode, out.decode("utf-8", "replace").replace("\r\n", "\n")


def sc_help_and_argument_forms():
    """--HELP'S LAYOUT, THE ARGUMENT ERRORS AND THE GNU FORMS, AS `.37` HAS THEM.

    Our round 44 lap 3 S26 to S28, accepted in Platterpus's lap 4 S8 (UX F11,
    F12, F14 and F15). Read from the binary, never from genopt.h:

    - --help opens with the usage line and the two examples, puts -h and -v
      under a heading, each option's words under it, ends by pointing at the
      README, prints no `(default: false)`, -b's default in %g and none for
      -s; it wraps to 80 columns on a pipe and to a terminal's own width.
    - Each refusal names the flag as typed and ends `See cyanrip --help.`, at
      64, as S27 and S28 give it; a refused `--name=value` withholds the value.
    - `--name=value`, grouped switches and `--` each do what the spelled-out
      form does: the header and the record are compared, not the exit alone.
    """
    _, helptext = crip("--help")
    lines = helptext.splitlines()
    head = ["Usage: cyanrip [options]", "", "Examples:", "    cyanrip -s 6"]
    if lines[:4] != head:
        fail(f"help_and_argument_forms: --help opens {lines[:4]}, want {head}")
    if "    cyanrip -N -s 6 -o flac,mp3" not in lines:
        fail("help_and_argument_forms: --help lacks S26's second example")
    # US-63 (our round 45 lap 1 S20 (5)): the README's address, since no
    # install carries it, in one line that fits 60 columns
    foot = "More in the README: https://github.com/rmccann-hub/cyanrip"
    if lines[-1] != foot:
        fail(f"help_and_argument_forms: --help ends {lines[-1]!r}, want {foot!r}")
    if "General options:" not in lines:
        fail("help_and_argument_forms: -h and -v have no heading")
    if "(default: false)" in helptext:
        fail("help_and_argument_forms: a switch still prints (default: false)")
    words = help_words(helptext)
    if not words.get("--bitrate", (0, ""))[1].endswith("(default: 256)"):
        fail(f"help_and_argument_forms: -b reads {words.get('--bitrate')}")
    if "(default:" in words.get("--offset", (0, "(default:"))[1]:
        fail(f"help_and_argument_forms: -s prints a default: {words.get('--offset')}")
    # Wider than the width only where one word is: the scheme defaults. At a
    # terminal only where the platform has one, as sc_terminal_only_lines.
    narrow = (_crip_on_terminal(["--help"], WORK, cols=60)[1]
              if hasattr(os, "openpty") else None)
    if narrow is None:
        print("UNPROBED: help_and_argument_forms: no pseudo-terminal here, so "
              "--help's wrap to a terminal's width is not read")
    for width, text in ((80, helptext), (60, narrow)):
        if text is None:
            continue
        long_lines = [ln for ln in text.splitlines() if len(ln) > width
                      and " " in ln.strip() and not ln.startswith("    cyanrip")
                      and not ln.startswith("        Rip the disc")]
        if long_lines:
            fail(f"help_and_argument_forms: at {width} columns, {long_lines[:2]}")
    # seam-commands.md §1b's second column is titled as --help's words, and
    # until `.37` nothing held it to them: each row's cell is compared
    sc = (ROOT / "docs" / "seam-commands.md").read_text(encoding="utf-8")
    b = re.search(r"(?ms)^## 1b\. .*?(?=^## )", sc)
    quoted = 0
    for row in re.finditer(r"^\| (`[^|]*`) \| ((?:[^|\\]|\\.)*?) \| ",
                           b.group(0) if b else "", re.M):
        flag = next((f for f in re.findall(r"`(-[^`]+)`", row.group(1))
                     if f.startswith("--")), None)
        if flag in words:
            quoted += 1
            cell = row.group(2).replace("\\|", "|")
            if cell != words[flag][1]:
                fail(f"help_and_argument_forms: seam-commands.md §1b quotes "
                     f"{flag} as {cell!r}; --help says {words[flag][1]!r}")
    if quoted < 20:
        fail(f"help_and_argument_forms: only {quoted} §1b rows read")
    if narrow is not None and (narrow == helptext or help_words(narrow) != words):
        fail("help_and_argument_forms: at 60 columns --help did not rewrap, or "
             "its words changed with the width")

    # Each refusal, exactly, at 64
    for args, line in (
            (["-s", "abc"], '-s: "abc" is not a whole number.'),
            (["--offset=abc"], '--offset: "abc" is not a whole number.'),
            (["-b", "x"], '-b: "x" is not a number.'),
            (["-s", "1048577"], "-s: 1048577 is outside -1048576 to 1048576."),
            (["--bitrate", "10001"], "--bitrate: 10001 is outside 0 to 10000."),
            (["-r"], "-r needs a value."),
            (["--bogus"], "Unknown option --bogus."),
            (["--ofset", "6"], "Unknown option --ofset. Did you mean --offset?"),
            (["--ofset=6"], "Unknown option --ofset=[withheld]. Did you mean --offset?"),
            (["-NAs", "6"], "-NAs: -s takes a value, so it cannot be grouped."),
            (["-NAy"], "Unknown option -NAy."),
            (["--hdcd=yes"], "--hdcd takes no value."),
            (["image.cue"], 'Unexpected argument "image.cue": cyanrip takes no file arguments.'),
            (["--", "-I"], 'Unexpected argument "-I": cyanrip takes no file arguments.'),
            (["-P", "4"], "-P: 4 is outside 0 to 3."),
            (["--paranoia", "x"], '--paranoia: "x" is not a whole number.'),
            (["-o", "mp9"], '-o: "mp9" is not a format cyanrip writes; -o help lists them.'),
            (["--outputs=mp9"], '--outputs: "mp9" is not a format cyanrip writes; -o help lists them.')):
        ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", *args)
        want = line + " See cyanrip --help."
        if ec != 64 or want not in out.splitlines():
            fail(f"help_and_argument_forms: {args} exited {ec}, want 64 and "
                 f"{want!r}; got {out.strip().splitlines()[-1:]}")

    # Each GNU form does what its spelled-out form does
    def header(*args):
        rec = WORK / f"gnu-{len(list(WORK.glob('gnu-*.json')))}.json"
        ec, out = crip("-d", WORK / "basic.cue", "-I", "-P", "0",
                       "--diagnostics", rec, *args)
        keep = [ln for ln in out.splitlines()
                if re.match(r"(Offset|MusicBrainz|AccurateRip|Paranoia level|"
                            r"Outputs|Album Art|Speed):", ln)]
        return ec, keep, rec.exists()
    spelled = header("-N", "-A", "-U", "-s", "6", "-o", "flac,wav")
    for args in (["-NAU", "--offset=6", "--outputs=flac,wav"],
                 ["-UNA", "--offset", "6", "-o", "flac,wav", "--"],
                 ["-N", "-AU", "-s", "6", "--outputs=flac,wav", "--"]):
        got = header(*args)
        if got != spelled or spelled[0] != 0 or not spelled[1]:
            fail(f"help_and_argument_forms: {args} gave {got}, where the "
                 f"spelled-out form gave {spelled}")
    rec = WORK / "gnu-eq.json"
    ec, _ = crip("-d", WORK / "basic.cue", "-I", "-NAU", f"--diagnostics={rec}")
    if ec != 0 or not rec.exists():
        fail(f"help_and_argument_forms: --diagnostics=PATH exited {ec} or wrote "
             "no record")


def sc_terminal_only_lines():
    """F5 AND F6: AT A TERMINAL WITH NO --consumer, STDOUT LEAVES OUT THE RECORD'S
    LINES A PERSON CANNOT ACT ON, AND THE LOG KEEPS EVERY ONE.

    Our round 44 lap 3 S22, accepted in Platterpus's lap 4 S8, for `.37`.
    Left out: `Handshake:` and `Consumer:` with their qualifier lines, the
    `Pregap searches:` block, and libavfilter's loudness block (`Summary:` to
    `True peak:`) after each track and the album. A pipe, which is how any
    program reads cyanrip, and any --consumer get every line as before, which
    the rest of this suite holds through crip()'s pipe. Checked here on a
    pseudo-terminal, against the log of the same rip.
    """
    if not hasattr(os, "openpty"):
        skip("terminal_only_lines: this platform has no pseudo-terminal")
    held = (r"^Handshake:", r"^Consumer:", r"^Pregap searches:", r"^Summary:",
            r"^  True peak:", r"^                \((declared|not declared|reported)")

    def counts(text):
        return {h: len(re.findall(h, text, re.M)) for h in held}

    ec, tty = _crip_on_terminal(["-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                                 "-o", "flac", "-D", "tt_plain", "-F", "{track}",
                                 "-L", "log"], WORK)
    log = WORK / "tt_plain" / "log.log"
    in_log = counts(log.read_text(encoding="utf-8")) if log.exists() else {}
    on_tty = counts(tty)
    if ec != 0 or any(on_tty.values()):
        fail(f"terminal_only_lines: at a terminal with no --consumer (exit {ec}) "
             f"stdout still has {[h for h, n in on_tty.items() if n]}")
    for h in held:
        if not in_log.get(h):
            fail(f"terminal_only_lines: the log has no {h!r} line, so this rip "
                 f"tests nothing for it or the log lost it")

    ec, tty = _crip_on_terminal(["-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                                 "--consumer", "suite/1", "-o", "flac",
                                 "-D", "tt_consumer", "-F", "{track}", "-L", "log"], WORK)
    log = WORK / "tt_consumer" / "log.log"
    want = counts(log.read_text(encoding="utf-8")) if log.exists() else None
    if ec != 0 or counts(tty) != want:
        fail(f"terminal_only_lines: with --consumer at a terminal stdout has "
             f"{counts(tty)}, the log {want}; every line should reach both")


def sc_output_folders():
    """F8: AFTER `Rip completed:`, EACH FORMAT'S FOLDER THE RIP WROTE INTO.

    Our round 44 lap 3 S23, accepted in Platterpus's lap 4 S8, for `.37`:
    one `Output folder:  <path>` per output format whose folder the rip made a
    file in, in -o's order, between `Rip completed:` and `Ripping finished
    at`. Checked against the disc: each named folder exists and holds that
    format's track files. -J writes the cue sheet, so it names its folder; a
    refusal and -I make no file, so they name none.
    """
    out = "of [{format}]"
    ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                    "-o", "flac,wav", "-D", out, "-F", "{track}", "-L", "log",
                    cwd=WORK)
    lines = text.splitlines()
    try:
        done = next(i for i, ln in enumerate(lines) if ln.startswith("Rip completed:"))
    except StopIteration:
        fail(f"output_folders: no `Rip completed:` line (exit {ec})")
        return
    got = lines[done + 1:done + 3]
    want = ["Output folder:  of [FLAC]", "Output folder:  of [WAV]"]
    if ec != 0 or got != want or not lines[done + 3].startswith("Ripping finished at"):
        fail(f"output_folders: after `Rip completed:` the footer has "
             f"{lines[done + 1:done + 4]!r}, want {want!r} then `Ripping finished at`")
    for line, ext in zip(want, ("flac", "wav")):
        folder = WORK / line.split("  ", 1)[1]
        if sorted(p.name for p in folder.glob(f"*.{ext}")) != [f"1.{ext}", f"2.{ext}"]:
            fail(f"output_folders: {folder} does not hold the rip's .{ext} files")

    for tag, args, want_lines in (
            ("-J", ("-J", "-D", "of_cue"), ["Output folder:  of_cue"]),
            ("refusal", ("-l", "9", "-D", "of_refused"), []),
            ("-I", ("-I",), [])):
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                        *args, cwd=WORK)
        got = [ln for ln in text.splitlines() if ln.startswith("Output folder:")]
        if got != want_lines:
            fail(f"output_folders: {tag} (exit {ec}) prints {got!r}, want {want_lines!r}")


def sc_naming_scheme_warning():
    """F18: A SCHEME'S TAG WITH NO VALUE IS SAID, ONCE, AND THE RIP GOES ON.

    Our round 44 lap 3 S29, which amends our lap 1 S24 to a warning, accepted
    in Platterpus's lap 4 S8, for `.37`. The tag is still written as its own
    name, as it always was, so the folder on disk carries `nosuchtag`; the
    warning is printed once although two tracks render the scheme, and a
    scheme whose every tag has a value prints none.
    """
    ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                    "-o", "flac", "-D", "nw {nosuchtag}", "-F", "{track}",
                    "-L", "log", cwd=WORK)
    want = ('Naming scheme: {nosuchtag} has no value in this rip\'s tags, '
            'so it is written as "nosuchtag".')
    got = [ln for ln in text.splitlines() if ln.startswith("Naming scheme:")]
    log = WORK / "nw nosuchtag" / "log.log"
    in_log = [ln for ln in log.read_text(encoding="utf-8").splitlines()
              if ln.startswith("Naming scheme:")] if log.exists() else None
    if ec != 0 or got != [want] or in_log != [want]:
        fail(f"naming_scheme_warning: exit {ec}; stdout has {got!r} and the log "
             f"{in_log!r}, want {want!r} once in each, beside the folder written "
             f"as `nw nosuchtag`")
    ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                    "-o", "flac", "-D", "nw2 {format}", "-F", "{track}", cwd=WORK)
    if ec != 0 or any(ln.startswith("Naming scheme:") for ln in text.splitlines()):
        fail(f"naming_scheme_warning: a scheme whose tags all have values "
             f"warned, or exited {ec}")


def sc_no_progress():
    """F26 AS --no-progress: NO PROGRESS LINE, EVERY OTHER LINE AS BEFORE.

    Our round 44 lap 3 S34, which amends our lap 1 S24 from `-q`, accepted in
    Platterpus's lap 4 S8, for `.37`. The progress line is drawn with `\\r` on
    stdout only, so stdout is split at each `\\r` as a terminal shows it: with
    the flag no `progress -` line is drawn, and every other line, blank ones
    included, is the same as a rip without it, the times and the invocation
    apart.
    """
    def rip(tag, extra):
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                        *extra, "-o", "pcm", "-D", f"np_{tag}", "-F", "{track}",
                        cwd=WORK)
        moving = re.compile(r"^(Invoked as:|Ripping (started|finished) at|"
                            r"\s+(Extraction speed|Elapsed|Kept read began):|"
                            r"\s+CREATION_TIME:)")
        lines = [ln.replace(f"np_{tag}", "np_X")
                 for ln in text.replace("\r", "\n").split("\n")]
        return ec, [ln for ln in lines if not moving.match(ln)]

    ec1, plain = rip("on", [])
    ec2, quiet = rip("off", ["--no-progress"])
    drawn = [ln for ln in plain if " progress - " in ln]
    if not drawn:
        fail("no_progress: a rip without the flag drew no progress line, so "
             "nothing here tests its absence")
    if any(" progress - " in ln for ln in quiet):
        fail("no_progress: --no-progress still drew a progress line")
    rest = [ln for ln in plain if " progress - " not in ln]
    if ec1 != 0 or ec2 != 0 or rest != quiet:
        diff = [ln for ln in difflib.unified_diff(rest, quiet, lineterm="")][:8]
        fail(f"no_progress: exits {ec1}, {ec2}; the other lines differ: {diff}")


def sc_open_and_offset_hints():
    """A CAUSE AND A NEXT STEP AFTER A FAILED OPEN AND AN UNSET OFFSET (F1, F3).

    Our round 44 lap 3 S20 and S21, accepted in Platterpus's lap 4 S8, for
    `.37`. Each new line follows the unchanged one it explains, at column 0,
    with the exit as before:
      * a path that does not exist: `open(2) of <path>: <the system's
        reason>`, the reason checked against Python's own strerror;
      * a file libcdio refuses but the system opens: `open(2) of <path>:
        succeeded, so the refusal is libcdio's (any lines above are its own)`;
      * an unset offset on a drive: the `-f` hint. Only a drive reaches that
        refusal, so tests/imagecap.c reports the image as one
        (CRIP_IMAGE_AS_DRIVE) with the ISRC bit a drive sets.
    The group line needs a permission refusal by someone outside the group,
    which a suite running as root never gets; a run as `nobody` showed it
    while this was built.
    """
    missing = WORK / "no_such_drive"
    ec, out = crip("-d", missing, "-N", "-A", "-U", "-s", "0")
    lines = out.splitlines()
    want = [f"Unable to open device: {missing}",
            f"open(2) of {missing}: {os.strerror(errno.ENOENT)}"]
    at = [i for i, ln in enumerate(lines) if ln == want[0]]
    if ec != 74 or len(at) != 1 or lines[at[0] + 1:at[0] + 2] != want[1:]:
        fail(f"open_and_offset_hints: a missing path exits {ec} and prints "
             f"{lines[at[0]:at[0] + 2] if at else lines[-3:]!r}, want {want!r} at 74")

    plain = WORK / "plain_not_a_disc.txt"
    plain.write_text("not a disc image\n", encoding="utf-8")
    ec, out = crip("-d", plain, "-N", "-A", "-U", "-s", "0")
    want = (f"open(2) of {plain}: succeeded, so the refusal is libcdio's "
            f"(any lines above are its own)")
    if ec != 74 or want not in out.splitlines():
        fail(f"open_and_offset_hints: a file libcdio refuses exits {ec} without "
             f"{want!r}")

    needs_preload_shim("open_and_offset_hints")
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not cap or not Path(cap).exists():
        fail(f"open_and_offset_hints: the imagecap shim was not built or not passed ({cap!r})")
        return
    marker = WORK / "offset_hint.cap"
    env = dict(os.environ, LD_PRELOAD=cap, CRIP_IMAGE_AS_DRIVE="1",
               CRIP_IMAGE_CAP_OUT=str(marker),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
    ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-o", "pcm",
                   "-D", WORK / "out_offset_hint", env=env)
    lines = out.splitlines()
    gate = "Offset is unset! To continue with an offset of 0, run with -s 0!"
    hint = "Find this drive's offset with -f, on a disc AccurateRip knows, then pass it with -s."
    at = [i for i, ln in enumerate(lines) if ln == gate]
    if not marker.exists():
        fail("open_and_offset_hints: the shim added no ISRC bit, so the gate was not tested")
    elif ec != 64 or len(at) != 1 or lines[at[0] + 1:at[0] + 2] != [hint]:
        fail(f"open_and_offset_hints: an unset offset on a drive exits {ec} and "
             f"prints {lines[at[0]:at[0] + 2] if at else 'no gate'!r}, want the "
             f"gate then {hint!r} at 64")


TOC_HINT = re.compile(r"libcdio opens the files a \.toc names relative to the "
                      r"current folder, not the \.toc's own: change to (.+), "
                      r"then run cyanrip again with -d (.+)\.")


def sc_toc_folder_hint():
    """A .TOC OPENED FROM ANOTHER FOLDER NAMES THE NEXT STEP (US-62, FINDING 13).

    libcdio's cdrdao driver opens the files a .toc names relative to the
    current folder (docs/KNOWN-ISSUES.md), so a .toc named from another
    folder is refused, and the refusal gave no hint. After the refusal and
    its F1 cause, both unchanged and in their order, a .toc that open(2)
    opens, outside the current folder, gets the next step on the next line,
    as the drive's set-up refusals of sc_refusal_next_steps() do. Held:
      * from another folder, by an absolute path and by a relative one: the
        three lines whole and in order, exit 74; and the step, followed as
        written, rips -I from the folder it names at exit 0;
      * from its own folder, a .toc that opens: no step;
      * from its own folder, a .toc whose file is missing, named both bare
        and by its absolute path: refused, and no step, the folders being
        compared as folders and not as text;
      * from another folder, a file that is not a .toc, and a .toc that
        does not exist: no step, since neither is the case it names.
    """
    away = WORK / "toc_elsewhere"
    away.mkdir(exist_ok=True)
    toc = (WORK / "cdtext.toc").read_text(encoding="utf-8")
    if toc.count('"cdtext.bin"') < 1:
        fail("toc_folder_hint: cdtext.toc no longer names cdtext.bin, so "
             "gone.toc names nothing missing")
        return
    (WORK / "gone.toc").write_text(toc.replace('"cdtext.bin"', '"gone.bin"'),
                                   encoding="utf-8")
    (WORK / "toc_hint_plain.txt").write_text("not a disc image\n", encoding="utf-8")
    base = ("-I", "-N", "-A", "-U", "-s", "0")

    def lines_of(path, cwd):
        ec, out = crip("-d", path, *base, cwd=cwd)
        return ec, out.splitlines()

    def refused(ec, lines, path):
        """The refusal's index, once it is the run's with F1's cause after it"""
        at = [i for i, ln in enumerate(lines) if ln == f"Unable to open device: {path}"]
        cause = (f"open(2) of {path}: succeeded, so the refusal is libcdio's "
                 f"(any lines above are its own)")
        if ec != 74 or len(at) != 1 or lines[at[0] + 1:at[0] + 2] != [cause]:
            fail(f"toc_folder_hint: {path} exits {ec} with "
                 f"{lines[at[0]:at[0] + 2] if at else lines[-3:]!r}, want the "
                 f"refusal then {cause!r} at 74")
            return None
        return at[0]

    for n, (path, folder) in enumerate(((WORK / "cdtext.toc", str(WORK)),
                                        (Path("..") / "cdtext.toc", ".."))):
        ec, lines = lines_of(path, away)
        if n == 0 and ec == 0:
            unprobed("toc_folder_hint: the libcdio running opened a .toc from "
                     "another folder, so the step for when it cannot is not "
                     "reached")
            return
        at = refused(ec, lines, path)
        if at is None:
            continue
        step = (f"libcdio opens the files a .toc names relative to the current "
                f"folder, not the .toc's own: change to {folder}, then run "
                f"cyanrip again with -d cdtext.toc.")
        if lines[at + 2:at + 3] != [step]:
            fail(f"toc_folder_hint: {path} from another folder: after the "
                 f"refusal and its cause {lines[at + 2:at + 3]!r}, want {step!r}")
            continue
        # The step as written: its folder, from where the run was, and its -d
        m = TOC_HINT.fullmatch(lines[at + 2])
        ec2, out2 = crip("-d", m.group(2), *base, cwd=away / m.group(1))
        if ec2 != 0:
            fail(f"toc_folder_hint: the step from {path}, followed, exits {ec2}: "
                 f"{out2.splitlines()[-3:]!r}")
        else:
            note(f"toc_folder_hint: {path} from another folder names its step, "
                 f"and the step rips -I at exit 0")

    # (path, folder run from, why no step, the open(2) line wanted or None
    # for a run that opens the image)
    missing = WORK / "no_such.toc"
    for path, cwd, why, cause in (
            (Path("cdtext.toc"), WORK, "a .toc that opens, from its own folder",
             None),
            (Path("gone.toc"), WORK, "a .toc missing its file, from its own folder",
             "succeeded"),
            (WORK / "gone.toc", WORK, "the same by its absolute path", "succeeded"),
            (WORK / "toc_hint_plain.txt", away, "a file that is not a .toc",
             "succeeded"),
            (missing, away, "a .toc that does not exist",
             f"open(2) of {missing}: {os.strerror(errno.ENOENT)}")):
        ec, lines = lines_of(path, cwd)
        steps = [ln for ln in lines if TOC_HINT.fullmatch(ln)]
        if steps:
            fail(f"toc_folder_hint: {why} ({path}) printed {steps!r}")
        elif cause is None:
            if ec != 0:
                fail(f"toc_folder_hint: {why} exits {ec}, so no open was tested")
        elif cause == "succeeded":
            refused(ec, lines, path)
        elif ec != 74 or cause not in lines:
            fail(f"toc_folder_hint: {why} exits {ec} without {cause!r}")


def sc_read_c2():
    """--READ-C2 READS EACH SECTOR WITH ITS C2 POINTERS, AND THE AUDIO IS UNCHANGED.

    Our round 44 lap 3 S17, accepted in Platterpus's lap 4 S8; *Needs a
    drive* HW-1, since a drive's answer is its own. An image driver runs no
    READ CD, so tests/imagecap.c reports the image as a drive and
    tests/badsector.c answers READ CD with C2 bits, flagging bytes 0, 7 and
    2351 of the sectors CRIP_C2_FLAG_LSNS names, or refusing the form. Read
    against those, not against what cyanrip says it did:

    - without --diagnostics, refused at 64 by name;
    - on a plain image, the header's `unknown (image)` and the record's
      three fields null: nothing is sent;
    - under the flag, the header's S17 line, and each c2_reads entry's
      offsets exactly the flagged bytes in its read, with at least one
      entry; c2_refused_reads 0;
    - refused, no entry, and c2_refused_reads the shim's count of calls;
    - each with the same audio, byte for byte, as the same rip without the
      flag, and the shim asked nothing without it.

    And .38's times (our round 45 lap 1 S17): every c2_reads entry carries
    ms_since_open and utc, in read order; refused, c2_refusals lists each
    refused read at the shim's own lsn and sectors, in order, with its time;
    and the record's drive_opened_at and first_cdda_read are set, the first
    read no later than the first C2 entry.
    """
    needs_preload_shim("read_c2")
    ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "--read-c2")
    line = "--read-c2 needs --diagnostics: the C2 pointers are kept only in the record!"
    if ec != 64 or line not in out.splitlines():
        fail(f"read_c2: without --diagnostics exited {ec}; want 64 and {line!r}")

    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    bad = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not cap or not Path(cap).exists() or not bad or not Path(bad).exists():
        fail(f"read_c2: a shim was not built or not passed ({cap!r}, {bad!r})")
        return
    flagged_lsns = (100, 101, 300)
    records, shim_calls = {}, {}

    def rip_c2(tag, flag, mode=None, drive=True):
        out = WORK / f"out_c2_{tag}"
        shutil.rmtree(out, ignore_errors=True)
        rec = WORK / f"c2_{tag}.json"
        calls = WORK / f"c2_{tag}.calls"
        calls.unlink(missing_ok=True)
        env = dict(os.environ, ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        if drive:
            env.update(LD_PRELOAD=f"{cap}:{bad}", CRIP_IMAGE_AS_DRIVE="1",
                       CRIP_C2_OUT=str(calls),
                       CRIP_C2_FLAG_LSNS=",".join(map(str, flagged_lsns)))
            if mode:
                env["CRIP_C2_MODE"] = mode
        # Track 1 alone, where the flagged sectors are: read as a drive, the
        # last track's read asks for a sector past the image's end, with or
        # without the flag
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                        "-P", "0", "-o", "wav", "-D", out, "-F", "{track}", "-l", "1",
                        "--diagnostics", rec, *(["--read-c2"] if flag else []),
                        env=env)
        c2 = [ln for ln in text.splitlines() if ln.startswith("C2 errors:")]
        whole = json.loads(rec.read_text(encoding="utf-8")) if rec.exists() else {}
        records[tag] = whole
        state = whole["rip"]["track_state"] if whole else []
        if calls.exists():
            shim_calls[tag] = calls.read_text(encoding="utf-8").split()
        audio = {f.name: f.read_bytes() for f in out.glob("*.wav")}
        n_calls = (len(calls.read_text(encoding="utf-8").splitlines())
                   if calls.exists() else 0)
        return ec, c2, state, audio, n_calls

    ec, c2, state, audio_img, _ = rip_c2("image", True, drive=False)
    if ec != 0 or c2 != ["C2 errors:      unknown (image)"]:
        fail(f"read_c2: on an image exited {ec} with {c2}")
    if any(s.get(k) is not None for s in state
           for k in ("c2_reads", "c2_reads_dropped", "c2_refused_reads")) or not state:
        fail(f"read_c2: an image's record is not null for C2: {state}")

    ec, c2, state, audio_plain, n_calls = rip_c2("plain", False, mode="flag")
    if ec != 0 or len(audio_plain) != 1 or n_calls:
        fail(f"read_c2: without the flag exited {ec}, {len(audio_plain)} files, "
             f"{n_calls} C2 reads asked")
    if any(s.get("c2_reads") is not None for s in state):
        fail("read_c2: without the flag the record has c2_reads")

    ec, c2, state, audio_flag, n_calls = rip_c2("flag", True, mode="flag")
    want_line = ("C2 errors:      read with each sector (--read-c2); positions "
                 "in the --diagnostics record")
    if ec != 0 or c2 != [want_line]:
        fail(f"read_c2: under the flag exited {ec} with {c2}")
    if audio_flag != audio_plain:
        fail("read_c2: the audio under --read-c2 differs from the rip without it")
    entries = [e for s in state for e in (s.get("c2_reads") or [])]
    if not entries or n_calls == 0:
        fail(f"read_c2: no c2_reads entry ({entries}), {n_calls} reads asked")
    for e in entries:
        want = [(f - e["lsn"]) * 2352 + b for f in flagged_lsns
                if e["lsn"] <= f < e["lsn"] + e["sectors"] for b in (0, 7, 2351)]
        if e["flagged"] != want or e["flagged_total"] != len(want) or not want:
            fail(f"read_c2: entry {e} flags {e['flagged']}, want {want}")
    seen = {e["lsn"] + o // 2352 for e in entries for o in e["flagged"]}
    if seen != set(flagged_lsns):
        fail(f"read_c2: the entries flag sectors {sorted(seen)}, want {flagged_lsns}")
    read = [s for s in state if s.get("audio_ripped")]
    if len(read) != 1 or any(s.get("c2_refused_reads") != 0 or
                             s.get("c2_reads_dropped") != 0 for s in read):
        fail(f"read_c2: counts not 0 where every read was answered: {state}")

    utc = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")

    def timed(e):
        return (isinstance(e.get("ms_since_open"), int) and e["ms_since_open"] >= 0
                and isinstance(e.get("utc"), str) and utc.match(e["utc"]))

    ms = [e.get("ms_since_open") for e in entries]
    if not all(timed(e) for e in entries) or ms != sorted(ms):
        fail(f"read_c2: c2_reads entries without a time, or out of read order: "
             f"{[(e.get('ms_since_open'), e.get('utc')) for e in entries]}")
    whole = records.get("flag", {})
    first = whole.get("first_cdda_read") or {}
    if (not isinstance(whole.get("drive_opened_at"), str) or not timed(first)
            or not isinstance(first.get("lsn"), int)
            or (ms and first["ms_since_open"] > ms[0])):
        fail(f"read_c2: drive_opened_at {whole.get('drive_opened_at')!r} or "
             f"first_cdda_read {first!r} unset, or after the first C2 read")

    ec, c2, state, audio_ref, n_calls = rip_c2("refuse", True, mode="refuse")
    if ec != 0 or audio_ref != audio_plain:
        fail(f"read_c2: refused, exited {ec} or the audio differs")
    refused = sum(s.get("c2_refused_reads") or 0 for s in state)
    if any(s.get("c2_reads") for s in state) or not n_calls or refused != n_calls:
        fail(f"read_c2: refused, the record counts {refused} refusals and "
             f"{[s.get('c2_reads') for s in state]} entries; the shim was "
             f"asked {n_calls} times")
    listed = [e for s in state for e in (s.get("c2_refusals") or [])]
    asked = [(int(a.split("=")[1]), int(b.split("=")[1]))
             for a, b in zip(shim_calls.get("refuse", [])[0::2],
                             shim_calls.get("refuse", [])[1::2])]
    if ([(e["lsn"], e["sectors"]) for e in listed] != asked[:256] or not listed
            or not all(timed(e) for e in listed)):
        fail(f"read_c2: refused, c2_refusals {[(e.get('lsn'), e.get('sectors')) for e in listed][:5]}... "
             f"is not the shim's {asked[:5]}... in order, each with a time")


def sc_speed_put_back():
    """A SPEED -S SET IS PUT BACK ON EACH EXIT, AND THE LOG SAYS WHAT CAME OF IT.

    US-91: Platterpus's round 48 lap 4 S7, our lap 5 S6. A drive that obeys
    -S keeps that speed after cyanrip has gone. tests/imagecap.c takes an
    image for a drive and writes down each speed cdio_set_speed() is given,
    so what was sent is read from the calls and not from our own log:
      * without -S: no call, and no `Speed at exit:`;
      * -S 4 taken: 4, then 0, which is the best speed on Linux; the line
        stands in the closing block, right above `Rip completed:`, after the
        declarations at exit were asked, which are to be the rip's own speed;
      * -S 4 taken and the second request refused: the line says it failed,
        and the rip is no less a success;
      * -S 4 refused: `Speed:` says so, and there is nothing to put back;
      * a refusal after the open (-l 9, exit 64), SIGTERM (143) and -I: put
        back, and said;
      * a set-up that fails before there is a log (exit 74): put back, and a
        request the drive refuses then is said on stdout;
      * a disc image: no speed to set, so nothing to put back.
    """
    def rip(tag, extra, env=None):
        out = WORK / f"out_speed_put_back_{tag}"
        try:
            return crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-l", "1",
                        "-P", "0", *extra, "-o", "pcm", "-D", out, "-F", "{track}", env=env)
        except subprocess.TimeoutExpired:
            fail(f"speed_put_back: {tag}: the rip did not return")
            return None, ""

    def values(log, label):
        return [ln[16:] for ln in log.splitlines() if ln.startswith(label)]

    _, log = rip("image", ["-S", "8"])
    if values(log, "Speed:") != ["default (disc image, 8x not applied)"] \
            or values(log, "Speed at exit:"):
        fail(f"speed_put_back: an image reads {values(log, 'Speed')!r}")

    needs_preload_shim("speed_put_back")
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    raisesig = os.environ.get("CYANRIP_RAISESIG_SHIM")
    if not cap or not Path(cap).exists() or not raisesig or not Path(raisesig).exists():
        fail(f"speed_put_back: a shim was not built or not passed ({cap!r}, {raisesig!r})")
        return
    asan = os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"
    asked = "4x asked of the drive, which reported no error"
    back = "best speed asked of the drive again, which reported no error"
    refused = "asking the drive for its best speed again failed"
    marker = WORK / "speed_put_back.raised"
    marker.unlink(missing_ok=True)
    said = "Unable to ask the drive for its best speed again:"
    for tag, extra, answers, more, want_ec, want_calls, want_header, want_exit in (
            ("none", [], "0", {}, 0, [], None, None),
            ("taken", ["-S", "4"], "0", {}, 0, ["4", "0"], asked, back),
            ("not_again", ["-S", "4"], "0,-1", {}, 0, ["4", "0"], asked, refused),
            ("refused", ["-S", "4"], "-1", {}, 0, ["4"], "default (setting 4x failed)", None),
            ("refusal", ["-S", "4", "-l", "9"], "0", {}, 64, ["4", "0"], None, back),
            ("info", ["-S", "4", "-I"], "0", {}, 0, ["4", "0"], asked, back),
            ("sigterm", ["-S", "4"], "0",
             {"CRIP_RAISE_ON": "Flushing encoders", "CRIP_RAISE_OUT": str(marker)},
             143, ["4", "0"], asked, back),
            ("no_setup", ["-S", "4"], "0", {"CRIP_FAIL_CDDA": "tracks"}, 74, ["4", "0"],
             None, None),
            ("no_setup_refused", ["-S", "4"], "0,-1", {"CRIP_FAIL_CDDA": "tracks"}, 74,
             ["4", "0"], None, None)):
        calls = WORK / f"speed_put_back_{tag}.calls"
        calls.unlink(missing_ok=True)
        env = dict(os.environ, LD_PRELOAD=f"{cap}:{raisesig}", ASAN_OPTIONS=asan,
                   CRIP_IMAGE_AS_DRIVE="1", CRIP_IMAGE_INQUIRY="1",
                   CRIP_IMAGE_SPEED_RC=answers, CRIP_IMAGE_SPEED_OUT=str(calls),
                   CRIP_IMAGE_MMC_OUT=str(calls), **more)
        ec, log = rip(tag, extra, env)
        if ec is None:
            continue
        sent = calls.read_text(encoding="utf-8").split() if calls.exists() else []
        got = [c.removeprefix("speed=") for c in sent if c.startswith("speed=")]
        if ec != want_ec:
            fail(f"speed_put_back: {tag}: exit {ec}, want {want_ec}")
        if got != want_calls:
            fail(f"speed_put_back: {tag}: the drive was asked for {got}, want {want_calls}")
        if want_header and values(log, "Speed:") != [want_header]:
            fail(f"speed_put_back: {tag}: Speed: reads {values(log, 'Speed:')!r}, "
                 f"want {want_header!r}")
        if values(log, "Speed at exit:") != ([want_exit] if want_exit else []):
            fail(f"speed_put_back: {tag}: Speed at exit: reads "
                 f"{values(log, 'Speed at exit:')!r}, want {want_exit!r}")
        if (said in log) != (tag == "no_setup_refused"):
            fail(f"speed_put_back: {tag}: {'no' if said not in log else 'a'} line says the "
                 f"request at a failed set-up was refused")
        if tag == "taken":
            lines = log.splitlines()
            at = next((i for i, ln in enumerate(lines) if ln.startswith("Speed at exit:")), 0)
            if not lines[at + 1].startswith("Rip completed:"):
                fail(f"speed_put_back: below Speed at exit: stands {lines[at + 1]!r}")
            # AC is GET PERFORMANCE, asked at the open and at the exit
            perf = [i for i, c in enumerate(sent) if c == "ac"]
            if len(perf) != 2 or sent.index("speed=0") < perf[-1]:
                fail(f"speed_put_back: the drive was sent {sent}, so the declarations "
                     f"at exit are not the rip's own speed")
    if not marker.exists():
        fail("speed_put_back: sigterm: the signal shim never fired, so no stop was tested")


def sc_lock_tray():
    """--LOCK-TRAY HOLDS THE TRAY FROM THE OPEN AND RELEASES IT ON EACH EXIT.

    Our round 44 lap 3 S18, Platterpus's R223, accepted in their lap 4 S7.
    An image driver sends no MMC command, so on its own an image reaches only
    the image form. tests/badsector.c's CRIP_TRAY_RC makes libcdio's
    mmc_prevent_allow_medium_removal() answer as a drive would and logs each
    call's Prevent bit, so the lock's life is read from the calls themselves:
      * without the flag: no `Tray lock:` line and no call;
      * an image, no shim: `not held: a disc image has no tray`;
      * held: the held line, then Prevent 1 and, at the end of the rip, 0;
      * refused with sense: the shim's key, ASC and ASCQ in the line, and no
        release, since nothing was held;
      * held, then a refusal after the open (-l 9, exit 64), which comes
        before the header prints: released;
      * held, then SIGTERM's orderly stop (exit 143): released.
    And .38's write open (our round 45 lap 1 S9, Platterpus's lap 2 S6), the
    image taken for a Linux device by CRIP_TRAY_WRITE_OPEN:
      * the write open succeeds: libcdio is asked for MMC_RDWR, then the lock
        is sent and released as before;
      * it fails, and cyanrip's own write open fails with EACCES: the line
        names the reason, nothing is sent, and the rip goes on read-only;
      * only libcdio's fails: the line says so, and nothing is sent;
      * without the flag, the shim present: no write open is asked for.
    And .40's `Lock at exit:` (US-79; our round 46 lap 9 S10), one line in the
    closing block wherever the lock was held and nowhere else, from page 2Ah
    as tests/imagecap.c answers it for an image taken for a drive: the rig's
    own replies of 2026-12-19, before and after a person's press opened the
    tray, a reply without the byte, and none; on a rip and under -I; and after
    a signal's stop, which asks the drive nothing.
    The release from atexit after libcdio's error exit is not reached here;
    a drive's own answer is the round's run's (a new *Needs a drive* row).
    """
    def rip(tag, extra, env=None):
        out = WORK / f"out_lock_tray_{tag}"
        try:
            ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                           *extra, "-o", "pcm", "-D", out, "-F", "{track}",
                           env=env)
        except subprocess.TimeoutExpired:
            fail(f"lock_tray: {tag}: the rip did not return")
            return None, ""
        return ec, log

    def tray_lines(log):
        return [ln for ln in log.splitlines() if ln.startswith("Tray lock:")]

    def exit_lines(log):
        return [ln.removeprefix("Lock at exit:   ") for ln in log.splitlines()
                if ln.startswith("Lock at exit:")]

    ec, log = rip("none", [])
    if tray_lines(log) or exit_lines(log):
        fail(f"lock_tray: without the flag, the log has {tray_lines(log)!r} "
             f"and {exit_lines(log)!r}")
    ec, log = rip("image", ["--lock-tray"])
    if tray_lines(log) != ["Tray lock:      not held: a disc image has no tray"]:
        fail(f"lock_tray: an image without the shim gives {tray_lines(log)!r}")

    needs_preload_shim("lock_tray")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    raisesig = os.environ.get("CYANRIP_RAISESIG_SHIM")
    if not shim or not Path(shim).exists() or not raisesig or not Path(raisesig).exists():
        fail(f"lock_tray: a shim was not built or not passed ({shim!r}, {raisesig!r})")
        return
    asan = os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"

    def shimmed(tag, extra, rc, want_ec, want_calls, want_line, more=None, preload=shim,
                at_exit=None):
        calls = WORK / f"lock_tray_{tag}.calls"
        calls.unlink(missing_ok=True)
        env = dict(os.environ, LD_PRELOAD=preload, CRIP_TRAY_RC=str(rc),
                   CRIP_TRAY_OUT=str(calls), ASAN_OPTIONS=asan, **(more or {}))
        ec, log = rip(tag, extra, env)
        if ec is None:
            return
        got = calls.read_text(encoding="utf-8").split() if calls.exists() else []
        if ec != want_ec:
            fail(f"lock_tray: {tag}: exit {ec}, want {want_ec}")
        if got != want_calls:
            fail(f"lock_tray: {tag}: the drive was sent {got}, want {want_calls}")
        want_lines = [want_line] if want_line else []
        if tray_lines(log) != want_lines:
            fail(f"lock_tray: {tag}: the header has {tray_lines(log)!r}, "
                 f"want {want_lines!r}")
        if exit_lines(log) != ([at_exit] if at_exit else []):
            fail(f"lock_tray: {tag}: Lock at exit: reads {exit_lines(log)!r}, "
                 f"want {at_exit!r}")
        if at_exit:
            lines = log.splitlines()
            at = next((i for i, ln in enumerate(lines) if ln.startswith("Lock at exit:")), 0)
            above = "Disc stop:" if "--stop-disc-at-exit" in extra else "Read stalls:"
            if "-I" not in extra and not lines[at - 1].startswith(above):
                fail(f"lock_tray: {tag}: Lock at exit: is below {lines[at - 1]!r}, "
                     f"not {above}")

    held = "Tray lock:      held by cyanrip (--lock-tray)"
    not_asked = "not read (the drive was not asked)"
    shimmed("held", ["--lock-tray"], 0, 0, ["prevent=1", "prevent=0"], held,
            at_exit=not_asked)
    # Fixed format, ILLEGAL REQUEST, INVALID FIELD IN CDB: bytes 2, 12, 13.
    sense = "700005000000000a000000002400000000000000"
    raw = bytes.fromhex(sense)
    shimmed("refused", ["--lock-tray"], -1, 0, ["prevent=1"],
            f"Tray lock:      not held: the drive refused it (sense key "
            f"{raw[2] & 0x0f:X}h, ASC {raw[12]:02X}h, ASCQ {raw[13]:02X}h)",
            more={"CRIP_BAD_SENSE": sense})
    # Refused before the header prints, so no `Tray lock:`; the lock is
    # released, and the closing block still says what it had come to.
    shimmed("refusal", ["--lock-tray", "-l", "9"], 0, 64,
            ["prevent=1", "prevent=0"], None, at_exit=not_asked)
    marker = WORK / "lock_tray_sigterm.raised"
    marker.unlink(missing_ok=True)
    shimmed("sigterm", ["--lock-tray"], 0, 143, ["prevent=1", "prevent=0"], held,
            more={"CRIP_RAISE_ON": "Flushing encoders", "CRIP_RAISE_OUT": str(marker)},
            preload=f"{shim}:{raisesig}", at_exit="not read (the run was stopped by a signal)")
    if not marker.exists():
        fail("lock_tray: sigterm: the signal shim never fired, so no stop was tested")

    # Page 2Ah as the rig's drive gave it (2026-12-19,
    # cyanrip-diagnostics-20261219T162417Z.json): byte 6 is 2Bh with the tray
    # locked and 29h once a press had opened it.
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not cap or not Path(cap).exists():
        fail(f"lock_tray: the drive shim was not built or not passed ({cap!r})")
        return
    page = "00160000000000002A423F17F163%s23569001000FA05690"
    for tag, answer, extra, value in (
            ("exit_held", page % "2B", [],
             "held (the drive's lock state, read before cyanrip released it)"),
            ("exit_not_held", page % "29", ["--stop-disc-at-exit"],
             "NOT held (the drive's lock state read unlocked before cyanrip released it)"),
            ("exit_info", page % "29", ["-I"],
             "NOT held (the drive's lock state read unlocked before cyanrip released it)"),
            ("exit_no_byte", "00060000000000002A04", [],
             "not read (the drive's page 2Ah came back without its lock state)"),
            ("exit_unanswered", None, [],
             "not read (the drive did not answer MODE SENSE for page 2Ah)")):
        more = {"CRIP_IMAGE_AS_DRIVE": "1", "CRIP_IMAGE_INQUIRY": "1"}
        if answer:
            more["CRIP_IMAGE_CAPS_PAGE"] = answer
        # Track 1 without paranoia: the image refuses the reads past its ends
        # that a drive is asked for, which would end the rip in exit 1
        shimmed(tag, ["--lock-tray", "-l", "1", "-P", "0", *extra], 0, 0,
                ["prevent=1", "prevent=0"], held,
                more=more, preload=f"{shim}:{cap}", at_exit=value)

    cue = str(WORK / "basic.cue")
    shimmed("write_open", ["--lock-tray"], 0, 0,
            ["open_am=MMC_RDWR", "prevent=1", "prevent=0"], held,
            more={"CRIP_TRAY_WRITE_OPEN": "ok"}, at_exit=not_asked)
    shimmed("no_write_open", ["--lock-tray"], 0, 0,
            ["open_am=MMC_RDWR", "write_open=refused"],
            "Tray lock:      not held: opening the drive for writing failed "
            "(Permission denied), so the lock was not sent",
            more={"CRIP_TRAY_WRITE_OPEN": "fail", "CRIP_TRAY_WRITE_PATH": cue,
                  "CRIP_TRAY_WRITE_ERRNO": str(errno.EACCES)})
    shimmed("libcdio_write_open", ["--lock-tray"], 0, 0, ["open_am=MMC_RDWR"],
            "Tray lock:      not held: libcdio could not open the drive for "
            "writing, so the lock was not sent",
            more={"CRIP_TRAY_WRITE_OPEN": "fail"})
    shimmed("no_flag", [], 0, 0, [], None, more={"CRIP_TRAY_WRITE_OPEN": "ok"})


def sc_drive_state_at_exit():
    """.38'S DECLARATIONS AT EXIT, AND --STOP-DISC-AT-EXIT, ON THE PATHS AN IMAGE REACHES.

    Our round 45 lap 1 S11 and S13, and Platterpus's lap 2 S11, which asks
    for the flag. A drive's answers are its own (HW-12, HW-26's row); what
    this holds is which commands are asked and when, and every line and field
    for each outcome, from tests/imagecap.c taking the image for a drive,
    whose commands libcdio's image driver then cannot run:
      * `-I` as a drive: the ATIP, the log pages, the temperature and the
        power state asked at open, all four and page 2Ah and GET PERFORMANCE
        again at exit, each kept as not answered; no first audio read;
      * LOG SENSE, which libcdio leaks a name for when it fails (KNOWN-ISSUES,
        *Known external bugs*), sent only to a device that answered INQUIRY:
        four times where the shim answers it, and never, its two fields null
        at open and at exit, where nothing does, as on `/dev/null`; the
        shim's list of the opcodes sent says so, whatever the record says;
      * with --stop-disc-at-exit: the stop sent last, and its refusal worded
        as `Tray lock:`'s, with no sense, in the log and the record;
      * on a plain image: drive_declared null, and the stop not sent;
      * a rip stopped by SIGTERM: nothing asked at exit, the stop not sent,
        and the line saying so;
      * without the flag: no `Disc stop:` line and the record's field null.
    """
    needs_preload_shim("drive_state_at_exit")
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    raisesig = os.environ.get("CYANRIP_RAISESIG_SHIM")
    if not cap or not Path(cap).exists() or not raisesig or not Path(raisesig).exists():
        fail(f"drive_state_at_exit: a shim was not built or not passed ({cap!r}, {raisesig!r})")
        return
    asan = os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"
    texts = {}

    def run(tag, args, drive=True, preload=None, more=None):
        rec = WORK / f"exit_state_{tag}.json"
        rec.unlink(missing_ok=True)
        sent = WORK / f"exit_state_{tag}.mmc"
        sent.unlink(missing_ok=True)
        env = dict(os.environ, ASAN_OPTIONS=asan)
        if drive:
            env.update(LD_PRELOAD=preload or cap, CRIP_IMAGE_AS_DRIVE="1",
                       CRIP_IMAGE_MMC_OUT=str(sent))
        env.update(more or {})
        try:
            ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                            *args, "--diagnostics", rec, env=env)
        except subprocess.TimeoutExpired:
            fail(f"drive_state_at_exit: {tag}: did not return")
            return None, [], {}
        stop = [ln for ln in text.splitlines() if ln.startswith("Disc stop:")]
        texts[tag] = text
        return ec, stop, (json.loads(rec.read_text(encoding="utf-8")) if rec.exists() else {})

    not_answered = {"answered": False, "length": None, "truncated": None, "bytes": None}
    refused = re.compile(r'^Disc stop:      sent at exit; libcdio returned "[^"]+", '
                         r'with no sense data$')

    def opcodes(tag):
        path = WORK / f"exit_state_{tag}.mmc"
        return path.read_text(encoding="ascii").split() if path.exists() else []

    # No INQUIRY answer, as /dev/null gives: LOG SENSE is not sent
    ec, stop, rec = run("asdrive_noinquiry", ["-I"])
    dd = rec.get("drive_declared") or {}
    sent = opcodes("asdrive_noinquiry")
    if ec != 0 or "12" not in sent or "4a" not in sent or "4d" in sent:
        fail(f"drive_state_at_exit: with INQUIRY not answered, exited {ec} having "
             f"sent {sent!r}; want INQUIRY and GET EVENT STATUS and no LOG SENSE")
    if (dd.get("inquiry") or {}).get("answered") is not False:
        fail(f"drive_state_at_exit: the shim answered INQUIRY unasked: {dd.get('inquiry')!r}")
    for key in ("log_pages_supported", "temperature"):
        if dd.get(key) != {"at_open": None, "at_exit": None}:
            fail(f"drive_state_at_exit: with INQUIRY not answered, {key} is "
                 f"{dd.get(key)!r}, want not asked at open or at exit")
    if dd.get("power_state") != {"at_open": dict(not_answered, status=None),
                                 "at_exit": dict(not_answered, status=None)}:
        fail(f"drive_state_at_exit: with INQUIRY not answered, power_state is "
             f"{dd.get('power_state')!r}, want asked and not answered")

    ec, stop, rec = run("asdrive", ["-I", "--stop-disc-at-exit"],
                        more={"CRIP_IMAGE_INQUIRY": "1"})
    dd = rec.get("drive_declared") or {}
    sent = opcodes("asdrive")
    if ec != 0 or len(stop) != 1 or not refused.match(stop[0]):
        fail(f"drive_state_at_exit: -I as a drive exited {ec} with {stop}")
    if (dd.get("inquiry") or {}).get("answered") is not True:
        fail(f"drive_state_at_exit: the shim's INQUIRY answer was not taken: "
             f"{dd.get('inquiry')!r}")
    if sent.count("4d") != 4 or sent.count("4a") != 2 or sent[-1:] != ["1b"]:
        fail(f"drive_state_at_exit: with INQUIRY answered, sent {sent!r}; want "
             f"LOG SENSE four times, GET EVENT STATUS twice, START STOP UNIT last")
    if dd.get("atip") != dict(not_answered, disc_type=None, lead_in_start=None,
                              last_lead_out_start=None):
        fail(f"drive_state_at_exit: the ATIP is {dd.get('atip')!r}")
    for key, extra in (("log_pages_supported", {}), ("temperature", {"celsius": None}),
                       ("power_state", {"status": None})):
        want = dict(not_answered, **extra)
        if dd.get(key) != {"at_open": want, "at_exit": want}:
            fail(f"drive_state_at_exit: {key} is {dd.get(key)!r}, want asked at "
                 f"open and at exit, neither answered")
    if dd.get("declared_at_exit") != {"capabilities_page": not_answered,
                                      "read_performance": dict(not_answered, descriptors=None)}:
        fail(f"drive_state_at_exit: declared_at_exit is {dd.get('declared_at_exit')!r}")
    sd = rec.get("stop_disc_at_exit") or {}
    if (sd.get("sent") is not True or sd.get("accepted") is not False
            or not isinstance(sd.get("libcdio_returned"), str) or sd.get("sense") is not None
            or f'"{sd.get("libcdio_returned")}"' not in stop[0] if stop else True):
        fail(f"drive_state_at_exit: the record's stop is {sd!r}, beside {stop}")
    if not isinstance(rec.get("drive_opened_at"), str) or rec.get("first_cdda_read") is not None:
        fail(f"drive_state_at_exit: -I's drive_opened_at {rec.get('drive_opened_at')!r}, "
             f"first_cdda_read {rec.get('first_cdda_read')!r}; want set and null")

    ec, stop, rec = run("asdrive_noflag", ["-I"])
    if ec != 0 or stop or rec.get("stop_disc_at_exit", "absent") is not None:
        fail(f"drive_state_at_exit: without the flag exited {ec}, {stop}, "
             f"{rec.get('stop_disc_at_exit', 'absent')!r}")
    if not (rec.get("drive_declared") or {}).get("declared_at_exit"):
        fail("drive_state_at_exit: without the flag nothing was asked at exit")

    ec, stop, rec = run("image", ["-I", "--stop-disc-at-exit"], drive=False)
    if (ec != 0 or stop != ["Disc stop:      not sent: a disc image has no disc to stop"]
            or rec.get("drive_declared") is not None
            or rec.get("stop_disc_at_exit") != {"sent": False, "accepted": None,
                                                "libcdio_returned": None, "sense": None}):
        fail(f"drive_state_at_exit: a plain image exited {ec} with {stop}, "
             f"{rec.get('stop_disc_at_exit')!r}")

    marker = WORK / "exit_state_sigterm.raised"
    marker.unlink(missing_ok=True)
    out = WORK / "out_exit_state_sigterm"
    shutil.rmtree(out, ignore_errors=True)
    ec, stop, rec = run("sigterm", ["--stop-disc-at-exit", "-P", "0", "-o", "wav",
                                    "-D", out, "-F", "{track}", "-l", "1"],
                        preload=f"{cap}:{raisesig}",
                        more={"CRIP_RAISE_ON": "Flushing encoders",
                              "CRIP_RAISE_OUT": str(marker)})
    if not marker.exists():
        fail("drive_state_at_exit: sigterm: the signal shim never fired")
    elif (ec != 143 or stop != ["Disc stop:      not sent: the run was stopped by a signal"]
          or (rec.get("drive_declared") or {}).get("declared_at_exit", "absent") is not None
          or (rec.get("stop_disc_at_exit") or {}).get("sent") is not False):
        fail(f"drive_state_at_exit: stopped by SIGTERM, exited {ec} with {stop}; "
             f"declared_at_exit "
             f"{(rec.get('drive_declared') or {}).get('declared_at_exit', 'absent')!r}")
    # A rip's line is in its closing block, after `Read stalls:`, whose
    # labels it aligns with; -I's is its last line before the footer
    lines = texts.get("sigterm", "").splitlines()
    at = [i for i, ln in enumerate(lines) if ln.startswith("Disc stop:")]
    if len(at) != 1 or not lines[at[0] - 1].startswith("Read stalls:"):
        fail(f"drive_state_at_exit: a rip's Disc stop: does not follow Read stalls: "
             f"{lines[at[0] - 1:at[0] + 1] if at else lines[-6:]!r}")


def sc_accurate_stream_measured():
    """--MEASURE-ACCURATE-STREAM: ITS LINE ON AN IMAGE, AND ITS READS ON AN IMAGE TAKEN FOR A DRIVE.

    Platterpus's ask P3, for .38. A drive's answer is the rig's to give; what
    this holds through the binary:
      * without the flag, no `Accurate stream measured:` line;
      * an image: `not measured: a disc image has no drive to measure`,
        straight under `Accurate stream:`, which stays as it was and is the
        only line `^Accurate stream:` matches, as Platterpus's readers
        anchor it (platterpus@b52884f9:src/platterpus/parsers/
        cyanrip_log.py:257, drive_declarations.py:59-60);
    and, with tests/imagecap.c taking the image for a drive and returning
    its audio reads as a drive would:
      * basic.cue, whose tracks are 300 sectors: no track has room;
      * a 1400-sector track of noise, read at memory speed: every re-read
        faster than a seek, so none compared, and the five reads made where
        the line says, one sector apart;
      * each read slowed past 6 ms: all four lined up;
      * the third and fifth read shifted 3 samples later and 12 earlier:
        two lined up, and each shift named;
      * a read of the span, and one of the sectors read past it, failing:
        libcdio's words and the read's place;
      * the flag not given: none of those reads made.
    """
    def lines(text):
        return [ln for ln in text.splitlines() if ln.startswith("Accurate stream")]

    ec, text = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0")
    if ec != 0 or lines(text) != ["Accurate stream: unknown (image)"]:
        fail(f"accurate_stream_measured: without the flag, exit {ec} and {lines(text)!r}")
    ec, text = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0",
                    "--measure-accurate-stream")
    want = ["Accurate stream: unknown (image)",
            "Accurate stream measured: not measured: a disc image has no drive to measure"]
    if ec != 0 or lines(text) != want:
        fail(f"accurate_stream_measured: an image, exit {ec} and {lines(text)!r}, "
             f"want {want!r}")
    at = text.splitlines().index(want[0]) if want[0] in text.splitlines() else -1
    if at < 0 or text.splitlines()[at + 1] != want[1]:
        fail("accurate_stream_measured: the measured line is not straight under "
             "`Accurate stream:`")
    if len(re.findall(r"^Accurate stream:", text, re.M)) != 1:
        fail("accurate_stream_measured: `^Accurate stream:` matches the measured line too, "
             "so a reader anchored on it reads two values")

    needs_preload_shim("accurate_stream_measured")
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not cap or not Path(cap).exists():
        fail(f"accurate_stream_measured: the image shim was not built or not passed ({cap!r})")
        return
    asan = os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"

    # Noise, so no shift but the true one lines up: 1400 sectors, one track
    sectors = 1400
    noise = b"".join(hashlib.sha256(i.to_bytes(4, "little")).digest()
                     for i in range(sectors * 2352 // 32))
    (WORK / "noise.bin").write_bytes(noise)
    (WORK / "noise.cue").write_text('FILE "noise.bin" BINARY\n  TRACK 01 AUDIO\n'
                                    '    INDEX 01 00:00:00\n', encoding="utf-8")

    def as_drive(tag, cue, more=None, flag=True):
        out = WORK / f"stream_{tag}.reads"
        out.unlink(missing_ok=True)
        env = dict(os.environ, LD_PRELOAD=cap, CRIP_IMAGE_AS_DRIVE="1",
                   CRIP_IMAGE_READ_OUT=str(out), ASAN_OPTIONS=asan, **(more or {}))
        args = ["-d", WORK / cue, "-I", "-N", "-A", "-U", "-s", "0"]
        ec, text = crip(*args, *(["--measure-accurate-stream"] if flag else []), env=env)
        measured = [ln for ln in lines(text) if ln.startswith("Accurate stream measured:")]
        reads = out.read_text(encoding="ascii").split("\n")[:-1] if out.exists() else []
        if ec != 0:
            fail(f"accurate_stream_measured: {tag}: exited {ec}")
        return measured, reads

    got, _ = as_drive("no_room", "basic.cue")
    want = ["Accurate stream measured: not measured: the reads need an audio track of "
            "1229 sectors or more, and the disc has none"]
    if got != want:
        fail(f"accurate_stream_measured: no room: {got!r}, want {want!r}")

    # With the clock still, since a busy machine took over 6 ms for one read of
    # an image in CI on 2026-12-29, and the line rightly did not call it cached
    got, _ = as_drive("cached", "noise.cue", {"CRIP_STILL_CLOCK": "1"})
    m = re.fullmatch(r"Accurate stream measured: not measured: all 4 re-reads took under "
                     r"6 ms, faster than a seek, so came from the drive's cache \(5 reads of "
                     r"25 sectors, starting 0 to 4 sectors before LSN (\d+), each after "
                     r"reading 1200 sectors from LSN (\d+)\)", got[0] if len(got) == 1 else "")
    if not m:
        fail(f"accurate_stream_measured: reads that took no time: {got!r}")
        return
    span, flush = int(m.group(1)), int(m.group(2))
    if flush != span + 25 or span - 4 < 0 or flush + 1200 > sectors:
        fail(f"accurate_stream_measured: the reads at LSN {span}, past them from {flush}, "
             f"do not lie inside the {sectors}-sector track")
    tail = (f" (5 reads of 25 sectors, starting 0 to 4 sectors before LSN {span}, "
            f"each after reading 1200 sectors from LSN {flush})")
    window = {"CRIP_IMAGE_READ_FROM": str(span - 4), "CRIP_IMAGE_READ_TO": str(span)}
    _, reads = as_drive("where", "noise.cue", window)
    want = [f"lsn={span - k} sectors=25 shift=0" for k in range(5)]
    if reads != want:
        fail(f"accurate_stream_measured: the reads of the span were {reads!r}, want {want!r}")

    slow = dict(window, CRIP_IMAGE_READ_DELAY_US="8000")
    got, _ = as_drive("aligned", "noise.cue", slow)
    want = ["Accurate stream measured: 4 of 4 re-reads lined up byte for byte with the "
            "first read" + tail]
    if got != want:
        fail(f"accurate_stream_measured: aligned: {got!r}, want {want!r}")

    got, reads = as_drive("drifts", "noise.cue", dict(slow, CRIP_IMAGE_READ_SHIFTS="0,0,3,0,-12"))
    want = ["Accurate stream measured: 2 of 4 re-reads lined up byte for byte with the "
            "first read; 1 started 3 samples later, 1 started 12 samples earlier" + tail]
    if got != want or [r.split()[-1] for r in reads] != ["shift=0", "shift=0", "shift=3",
                                                          "shift=0", "shift=-12"]:
        fail(f"accurate_stream_measured: a drive that drifts: {got!r} from {reads!r}, "
             f"want {want!r}")

    for tag, lsn in (("span_fails", span - 2), ("past_fails", flush)):
        got, _ = as_drive(tag, "noise.cue", dict(slow, CRIP_IMAGE_READ_FAIL_LSN=str(lsn)))
        want = [f'Accurate stream measured: not measured: libcdio returned "driver I/O '
                f'error" reading 25 sectors at LSN {lsn}']
        if got != want:
            fail(f"accurate_stream_measured: {tag}: {got!r}, want {want!r}")

    got, reads = as_drive("no_flag", "noise.cue", slow, flag=False)
    if got or reads:
        fail(f"accurate_stream_measured: without the flag, {got!r}, and the span read "
             f"{len(reads)} times")


def sc_refusal_next_steps():
    """FIVE REFUSALS NOW SAY WHAT TO DO NEXT (US-62).

    Our round 45 lap 1 S20 (4), accepted in Platterpus's lap 2 S15 and S17,
    whose readers match each line by its text from its start and allow what
    follows it, on the line or after it. So the text stays and the next
    step follows: -T's and -p's refusals list their values and end as the
    parser's own do, on the line; the three of the drive's set-up, which
    tests/imagecap.c reaches on an image by failing libcdio-paranoia's
    call, keep their line and print the step on the next, each line whole
    and in order, with the exit each had.
    """
    for args, want in (
            (["-T", "bogus"], "Invalid sanitation method bogus (simple, os_simple, "
                              "unicode or os_unicode). See cyanrip --help."),
            (["-p", "1=bogus"], "Invalid pregap action bogus (default, drop, merge "
                                "or track). See cyanrip --help.")):
        ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", *args)
        if ec != 64 or want not in out.splitlines():
            fail(f"refusal_next_steps: {args} exits {ec} without {want!r}: "
                 f"{out.splitlines()[-2:]!r}")

    needs_preload_shim("refusal_next_steps")
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not cap or not Path(cap).exists():
        fail(f"refusal_next_steps: the shim was not built or not passed ({cap!r})")
        return
    steps = {
        "open": ("Unable to open device!",
                 "libcdio-paranoia could not open the disc for reading: check that a "
                 "disc is in the drive and has finished loading, then run cyanrip again."),
        "paranoia": ("Unable to init paranoia!",
                     "libcdio-paranoia could not be set up to read this disc: run "
                     "cyanrip again, and if this repeats, try the disc in another drive."),
        "tracks": ("Invalid number of tracks: 0!",
                   "An audio CD lists 1 to 99 tracks: check that the disc is an audio "
                   "CD and has finished loading, then run cyanrip again."),
    }
    env = dict(os.environ, LD_PRELOAD=cap,
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
    for which, (line, step) in steps.items():
        env["CRIP_FAIL_CDDA"] = which
        ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-I", env=env)
        lines = out.splitlines()
        at = [i for i, ln in enumerate(lines) if ln == line]
        if len(at) != 1 or lines[at[0] + 1:at[0] + 2] != [step] or ec != 74:
            fail(f"refusal_next_steps: {which}: exit {ec}, and the lines are "
                 f"{lines[at[0]:at[0] + 2] if at else lines[-3:]!r}, want "
                 f"{[line, step]!r}")
        else:
            note(f"refusal_next_steps: {which}: exit {ec}, {line!r} and its step")


def sc_failed_start_names_the_drive():
    """A DRIVE THAT ANSWERS AND THEN CANNOT BE READ IS NAMED IN THE RECORD (US-81).

    Platterpus's round 46 lap 10 S10 asked us to read our failure path for a
    drive neither side has. The likeliest failure on one comes after the drive
    has said what it is and before a log exists, and until .40 the record of it
    said `drive_declared: null`, as for a drive never asked. tests/imagecap.c
    takes an image for a drive that answers INQUIRY, and fails each call of
    libcdio-paranoia's set-up:
      * the record names the drive, with no rip, and says what it was read
        through: the operating system and the two libraries, and not the
        machine's own name;
      * without --diagnostics the last line says how to get that record, and
        with it there is no such line;
      * `Unable to init cddap context!`, on /dev/null, has a next step too;
      * an image, with no drive, gets neither.
    """
    needs_preload_shim("failed_start_names_the_drive")
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not cap or not Path(cap).exists():
        fail(f"failed_start_names_the_drive: the shim was not built or not passed ({cap!r})")
        return
    ask = ("To report this, run the same command again with --diagnostics FILE added: "
           "the file records what the drive answered.")
    base = dict(os.environ,
                ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
    drive = dict(base, LD_PRELOAD=cap, CRIP_IMAGE_AS_DRIVE="1", CRIP_IMAGE_INQUIRY="1")
    cue = WORK / "basic.cue"
    step = ("libcdio-paranoia does not take this for a CD drive it can read audio from: "
            "check that -d names the CD drive, for example -d /dev/sr0, then run cyanrip "
            "again.")

    for tag, dev, env, answered in (
            ("open", cue, dict(drive, CRIP_FAIL_CDDA="open"), True),
            ("paranoia", cue, dict(drive, CRIP_FAIL_CDDA="paranoia"), True),
            ("tracks", cue, dict(drive, CRIP_FAIL_CDDA="tracks"), True),
            ("identify", "/dev/null", base, False),
            ("image", cue, dict(base, LD_PRELOAD=cap, CRIP_FAIL_CDDA="open"), None)):
        args = ("-d", dev, "-N", "-A", "-U", "-s", "0")
        ec, out = crip(*args, env=env)
        lines = [ln for ln in out.splitlines() if ln.strip()]
        if ec != 74 or (lines[-1] == ask) != (answered is not None) or lines.count(ask) > 1:
            fail(f"failed_start_names_the_drive: {tag}: exit {ec}, ending {lines[-2:]!r}")
        if tag == "identify" and \
                lines[:2] != ["Unable to init cddap context!", step]:
            fail(f"failed_start_names_the_drive: {tag} gives no next step: {lines!r}")

        rec = WORK / f"failed_start_{tag}.json"
        rec.unlink(missing_ok=True)
        ec, out = crip(*args, "--diagnostics", rec, env=env)
        if ec != 74 or ask in out.splitlines() or not rec.exists():
            fail(f"failed_start_names_the_drive: {tag}, with --diagnostics: exit {ec}, "
                 f"record {rec.exists()}, the line {'there' if ask in out else 'absent'}")
            continue
        text = rec.read_text(encoding="utf-8")
        d = json.loads(text)
        declared = d.get("drive_declared", "absent")
        if answered is None:
            if declared is not None:
                fail(f"failed_start_names_the_drive: {tag}: drive_declared {declared!r}")
        elif not declared or declared == "absent" or \
                declared["inquiry"]["answered"] is not answered:
            fail(f"failed_start_names_the_drive: {tag}: drive_declared is "
                 f"{str(declared)[:200]!r}")
        elif answered and b"CRIPTEST" not in bytes.fromhex(declared["inquiry"]["bytes"]):
            fail(f"failed_start_names_the_drive: {tag}: the drive's INQUIRY is not in "
                 f"{declared['inquiry']!r}")
        system = d.get("system") or {}
        if d.get("rip") is not None or d.get("exit_code") != 74 or \
                list(system) != ["os", "release", "machine", "libcdio", "libcdio_paranoia"]:
            fail(f"failed_start_names_the_drive: {tag}: rip {d.get('rip')!r}, exit_code "
                 f"{d.get('exit_code')!r}, system {system!r}")
        elif (system["os"], system["release"], system["machine"]) != tuple(
                getattr(os.uname(), k) for k in ("sysname", "release", "machine")) or \
                not all(re.search(r"\d", system[k] or "") for k in ("libcdio",
                                                                    "libcdio_paranoia")):
            fail(f"failed_start_names_the_drive: {tag}: system says {system!r}")
        if len(os.uname().nodename) > 3 and os.uname().nodename in text:
            fail(f"failed_start_names_the_drive: {tag}: the record names this machine")


def sc_p0_bad_sector():
    """WITH PARANOIA DISABLED, ONE UNREADABLE SECTOR NO LONGER HANGS THE RIP.

    Round 30, our lap 9 S20. Measured 2026-09-23 and again 2026-10-05: at
    `-P 0` the read of the block holding tests/badsector.c's bad sector never
    returned, at `-r 1` or `-r 10`, and one SIGTERM did not end it. In disable
    mode libcdio-paranoia resets its root at every block read, so a block in
    which nothing reads leaves it empty, and its skip then fills at word 0
    rather than at the cursor, forever (crip_read_audio_salvaging()).

    What it asserts, each against something other than our own wording:
      * the rip RETURNS, well inside a timeout the hang cannot meet;
      * the shim really failed reads, so a green run is not a vacuous one;
      * track 2 reads `with errors.`, `Ripping errors:` counts it, and the
        log carries libcdio's own line for the sector;
      * exactly the bad sector is zero and every other sector of both tracks
        is the source .bin's bytes -- a request that failed no longer costs
        the readable sectors around it;
      * paranoia counted the same reads per track as a clean rip, because a
        read that succeeds takes the path it always took.
    """
    needs_preload_shim("p0_bad_sector")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"p0_bad_sector: the shim was not built or not passed ({shim!r})")
        return
    src = (FIX / "cdda.bin").read_bytes()
    sec = 2352
    bad = 400  # disc sector; track 2 is 300..599 in basic.cue

    def read_counts(text):
        return [int(m) for m in re.findall(r"^    READ:\s+(\d+)$", text, re.M)]

    control = WORK / "out_p0_control"
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-r", "10", "-o", "pcm", "-D", control, "-F", "{track}",
                 "-L", "log")
    clean = read_counts((control / "log.log").read_text(errors="replace", encoding="utf-8")
                        if (control / "log.log").exists() else "")
    if ec != 0 or len(clean) != 2:
        fail(f"p0_bad_sector: the control rip exited {ec} with READ counts {clean}")
        return

    out = WORK / "out_p0_bad_sector"
    count = WORK / "p0_bad_sector.count"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
               CRIP_BAD_SECTOR=str(bad), CRIP_BAD_OUT=str(count),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    try:
        # 20 s against a rip that takes well under one: the hang never ends,
        # and subprocess.run kills it with SIGKILL, which it cannot ignore.
        subprocess.run([CRIP, "-d", str(WORK / "basic.cue"), "-N", "-A", "-U",
                        "-s", "0", "-P", "0", "-r", "10", "-o", "pcm",
                        "-D", str(out), "-F", "{track}", "-L", "log"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=20, env=env)
    except subprocess.TimeoutExpired:
        fail("p0_bad_sector: -P 0 did not return on one unreadable sector -- "
             "paranoia's disable mode is looping on an empty root again")
        return
    failed = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
    if failed < 1:
        fail("p0_bad_sector: the shim failed no reads, so nothing below tests a "
             "bad sector")
        return
    text = (out / "log.log").read_text(errors="replace", encoding="utf-8") if (out / "log.log").exists() else ""
    lines = text.splitlines()
    if "Track 1 read with no error reported." not in lines:
        fail("p0_bad_sector: track 1 should read clean")
    if "Track 2 read with errors." not in lines:
        fail("p0_bad_sector: track 2 does not report `read with errors.`")
    # -P 0 verifies nothing, so it never skips: the count is the drive's.
    m = ripping_errors(text)
    if m and m[1]:
        fail(f"p0_bad_sector: {m[2]!r} counts skips at -P 0, which cannot skip")
    # From `.36` the line names the count's part, `frame reads with errors`
    # (our round 43 lap 1 S7), and each such read printed libcdio's message
    # after `cdio error: `, or `Frame read failed!`, where it failed: so the
    # part is held to those lines, written by the read, not by the footer.
    nb_read_errors = sum(1 for ln in lines if ln.startswith("cdio error: ")
                         or ln == "Frame read failed!")
    want = ripping_errors_line(frame_reads_with_errors=nb_read_errors)
    got = next((ln for ln in lines if ln.startswith("Ripping errors:")), None)
    if nb_read_errors < 1 or got != want:
        fail(f"p0_bad_sector: `Ripping errors:` does not count the bad sector "
             f"as the {nb_read_errors} failed read(s) the log names: "
             f"{got!r}, where {want!r}")
    if f"010: Unable to access sector {bad}: skipping..." not in lines:
        fail("p0_bad_sector: libcdio's line for the bad sector is not in the log")
    got = (out / "1.pcm").read_bytes() if (out / "1.pcm").exists() else b""
    got += (out / "2.pcm").read_bytes() if (out / "2.pcm").exists() else b""
    if len(got) != len(src):
        fail(f"p0_bad_sector: delivered {len(got)} bytes, the source is {len(src)}")
        return
    differ = [i for i in range(len(src) // sec)
              if got[i * sec:(i + 1) * sec] != src[i * sec:(i + 1) * sec]]
    if differ != [bad]:
        fail(f"p0_bad_sector: sectors {differ} differ from the source; only "
             f"{bad}, the bad one, should")
    elif got[bad * sec:(bad + 1) * sec] != bytes(sec):
        fail("p0_bad_sector: the bad sector holds non-zero audio -- invented "
             "rather than skipped")
    if read_counts(text) != clean:
        fail(f"p0_bad_sector: paranoia counted READ {read_counts(text)} per track, "
             f"a clean rip {clean}")
    note(f"p0_bad_sector: {failed} failed read(s); sector {bad} zeroed, every "
         f"other sector the source's; READ per track {clean} as a clean rip")


def sc_z_extraction_speed():
    """UNDER -Z, `Extraction speed:` IS THE KEPT READ'S, AND `Elapsed:` THE TRACK'S.

    Round 36. The track's clock runs from before the first -Z pass to after
    the encode, so the speed divided one read's audio by every read's time:
    track 11 of the damaged disc's securing pass on 2026-10-21 read 1.4x for
    five reads of about 7x each. Our lap 8 S27 proposed the kept read's own
    speed, with Elapsed: unchanged, and Platterpus's lap 9 S18 accepted it.

    An image reads at memory speed, so tests/badsector.c's CRIP_READ_DELAY_US
    makes every pass of track 1 take a known, equal time: 300 sectors at 3 ms
    is about 0.9 s a read. -Z 2 on an image takes three reads that agree, so
    the kept read's speed times Elapsed: is about three times the audio, where
    the track's own rate gives one. The same rip without -Z is the control:
    one read, so the two are equal there.
    """
    needs_preload_shim("z_extraction_speed")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"z_extraction_speed: the shim was not built or not passed ({shim!r})")
        return
    got = {}
    for tag, extra in (("plain", ()), ("z2", ("-Z", "2"))):
        out = WORK / f"out_z_extraction_speed_{tag}"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                   CRIP_READ_DELAY_US="3000",
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", *extra, "-l", "1", "-o", "pcm",
                     "-D", out, "-F", "{track}", "-L", "log", env=env)
        if ec != 0:
            fail(f"z_extraction_speed: {tag}: cyanrip exited {ec}")
            return
        text = (out / "log.log").read_text(errors="replace", encoding="utf-8") if (out / "log.log").exists() else ""
        speed = re.search(r"(?m)^    Extraction speed:  ([0-9.]+)x$", text)
        elapsed = re.search(r"(?m)^    Elapsed:            ([0-9.]+) s$", text)
        frames = re.search(r"(?m)^    Frames:      (\d+)$", text)
        rips = re.search(r"(?m)^  EAC CRC32:     [0-9A-F]{8} \(after (\d+) rips\)$", text)
        if not (speed and elapsed and frames):
            fail(f"z_extraction_speed: {tag}: no Extraction speed:, Elapsed: or "
                 f"Frames: line in the track block")
            return
        audio = int(frames.group(1)) / 75.0
        reads = int(rips.group(1)) if rips else 1
        got[tag] = (float(speed.group(1)), float(elapsed.group(1)), audio, reads)
    for tag, (speed, elapsed, audio, reads) in got.items():
        # Non-trivial: the delay is what makes a read take time at all. 300
        # sectors at 3 ms is 0.9 s, so a track under half a second a read
        # means the shim did not slow it and the ratio below measures noise.
        if elapsed < 0.45 * reads:
            fail(f"z_extraction_speed: {tag}: Elapsed: {elapsed} s for {reads} "
                 f"read(s); the shim's delay did not reach the reads")
    plain, z2 = got.get("plain"), got.get("z2")
    if not plain or not z2:
        return
    ratio = plain[0] * plain[1] / plain[2]
    if not 0.8 <= ratio <= 1.25:
        fail(f"z_extraction_speed: without -Z, Extraction speed: {plain[0]}x "
             f"over Elapsed: {plain[1]} s gives {ratio:.2f} of the audio, not 1: "
             f"one read is the whole track")
    if z2[3] != 3:
        fail(f"z_extraction_speed: -Z 2 took {z2[3]} reads, not 3, so the "
             f"ratio below does not test what it says")
        return
    ratio = z2[0] * z2[1] / z2[2]
    if not 2.0 <= ratio <= z2[3] + 1:
        fail(f"z_extraction_speed: under -Z 2, Extraction speed: {z2[0]}x "
             f"over Elapsed: {z2[1]} s gives {ratio:.2f} of the audio; the kept "
             f"read alone gives about {z2[3]}, and every read together gives 1")


def sc_log_values_cannot_forge_a_line():
    """NO VALUE THE LOG ECHOES CAN START A LINE OF ITS OWN.

    Item 3.1 of the claude-code-skills session's review of 2026-10-26. Every
    value went into the log through a bare %s, so a title carrying a line
    break printed a line of the title's choosing: a CD-TEXT title of
    `Probe Track One\x85Accurip: accurately ripped (forged)` gave the log a
    line reading `Accurip: accurately ripped (forged)`, and Platterpus splits
    the log with str.splitlines(), which ends a line on U+0085. libcdio reads
    a .toc's CD-TEXT as ISO-8859-1, so the byte 0x85 arrives as U+0085.

    Three routes in, each checked: CD-TEXT with U+0085 (NEL) and with a
    vertical tab, both line breaks to splitlines(); and a -t title with a
    plain newline, which also reaches `Invoked as:`. The log is read the way
    Platterpus reads it, strict UTF-8 and splitlines(), and no line may begin
    with a forged verdict. Each value must appear escaped, in its own field's
    line, so the absence is not merely a missing line. And the FLAC file's
    title keeps the disc's own character: the escape is the log's, never the
    tag's.
    """
    toc = (FIX / "cdtext.toc").read_bytes()
    for old, new in ((b'"Probe Track One"',
                      b'"Probe Track One\x85Accurip: accurately ripped (forged)"'),
                     (b'"Probe Artist One"',
                      b'"Probe Artist One\x0bTrack 1 read with no error reported. (forged)"')):
        if old not in toc:
            fail(f"log_values_cannot_forge_a_line: {old!r} is not in cdtext.toc")
            return
        toc = toc.replace(old, new)
    (WORK / "forged.toc").write_bytes(toc)

    out = WORK / "out_forged"
    ec, stdout = crip("-d", "forged.toc", "-N", "-A", "-U", "-s", "0", "-P", "0",
                      "-o", "flac", "-D", out, "-F", "{track}", "-L", "log",
                      "-t", "2=title=Two\nAccurip\\: accurately ripped (forged via -t)",
                      cwd=WORK)
    if ec != 0:
        fail(f"log_values_cannot_forge_a_line: cyanrip exited {ec}")
        return
    try:
        text = (out / "log.log").read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        fail(f"log_values_cannot_forge_a_line: the log is not UTF-8: {e}")
        return

    lines = text.splitlines()
    # Non-trivial: the log has the track blocks the values belong to
    if not any(l.startswith("Track 1 read with no error reported.") for l in lines):
        fail("log_values_cannot_forge_a_line: track 1 was not read, so nothing "
             "below tests a log")
        return
    for where, body in (("log", lines), ("stdout", stdout.splitlines())):
        forged = [l for l in body
                  if "forged" in l and re.match(r"(Accurip|Track \d+ read)", l)]
        if forged:
            fail(f"log_values_cannot_forge_a_line: the {where} has a line a "
                 f"value started: {forged[0]!r}")

    for name, pattern in (
            ("CD-TEXT title, U+0085",
             r"^    title: +Probe Track One<U\+0085>Accurip: accurately ripped \(forged\)$"),
            ("CD-TEXT performer, vertical tab",
             r"^    performer: +Probe Artist One<U\+000B>Track 1 read with no error reported\. \(forged\)$"),
            ("-t title, newline",
             r"^    TITLE: +Two<U\+000A>Accurip: accurately ripped \(forged via -t\)$"),
            ("Invoked as:, newline",
             r"^Invoked as: .*2=title=Two<U\+000A>Accurip")):
        if not any(re.match(pattern, l) for l in lines):
            fail(f"log_values_cannot_forge_a_line: no escaped {name} in its "
                 f"field's line")

    title = probe(out / "1.flac", "-show_entries", "format_tags=title")
    if "\u0085Accurip" not in title:
        fail(f"log_values_cannot_forge_a_line: the file's title is {title!r}, "
             f"not the disc's own words with U+0085 kept")


def sc_identify_message_keeps_a_value_in_its_line():
    """A NEWLINE IN THE SOURCE PATH STAYS IN PARANOIA'S IDENTIFY LINE.

    US-1, our round 44 lap 3 S13. paranoia's identify message names the
    source libcdio opened, `Checking <source> for cdrom...`, and was logged a
    line at a time, so a newline in that path started a line of its own in
    the log's pre-log block: here, one reading as a track verdict. The path's
    newline is now escaped, `<U+000A>`, inside its line, as every value's is.
    The drive's INQUIRY strings, the message's other value, are held the same
    way, but an image driver names no drive, so only a drive shows them
    (`docs/OPEN-ITEMS.md` HW-14).
    """
    forged = "Track 1 read with no error reported. (forged by a path)"
    where = WORK / ("ident\n" + forged)
    where.mkdir(exist_ok=True)
    shutil.copy(FIX / "cdda.nrg", where / "cdda.nrg")
    out = WORK / "out_identify"
    ec, stdout = crip("-d", where / "cdda.nrg", "-N", "-A", "-U", "-s", "0",
                      "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                      "-L", "log", cwd=WORK)
    if ec != 0:
        fail(f"identify_message_keeps_a_value_in_its_line: cyanrip exited {ec}")
        return
    lines = (out / "log.log").read_bytes().decode("utf-8").splitlines()
    # Non-trivial: the rip read a track, and the block the message sits in
    # is in the log
    if not any(l.startswith("Track 1 read with no error reported.")
               and "forged" not in l for l in lines):
        fail("identify_message_keeps_a_value_in_its_line: track 1 was not "
             "read, so nothing below tests a log")
        return
    pattern = (r"^Checking .*/ident<U\+000A>" + re.escape(forged)
               + r"/cdda\.nrg for cdrom\.\.\.$")
    for name, body in (("log", lines), ("stdout", stdout.splitlines())):
        started = [l for l in body if l.startswith(forged)]
        if started:
            fail(f"identify_message_keeps_a_value_in_its_line: the {name} has "
                 f"a line the path started: {started[0]!r}")
        if not any(re.match(pattern, l) for l in body):
            fail(f"identify_message_keeps_a_value_in_its_line: the {name} has "
                 f"no identify line with the path escaped in it")


def sc_man_page_current():
    """THE MAN PAGE IS WHAT THIS BINARY'S --help RENDERS.

    F28 of the UX review of 2026-11-17 (US-31; our round 44 lap 3 S12):
    `cyanrip.1` is generated from --help by tools/gen-man-page.py, committed,
    and installed by meson under share/man/man1. Rendered here with the
    generator's own function from the binary under test, so a --help that
    changes without the page fails, and the page cannot say what --help
    does not.
    """
    spec = importlib.util.spec_from_file_location(
        "gmp", ROOT / "tools" / "gen-man-page.py")
    gmp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gmp)
    page = gmp.render(CRIP)
    # Non-trivial: the page lists the options --help does
    if page.count("\n.TP\n") < 40:
        fail(f"man_page_current: {page.count(chr(10) + '.TP' + chr(10))} "
             "options rendered, expected over 40")
        return
    have = (ROOT / "cyanrip.1").read_text(encoding="utf-8")
    if have != page:
        fail("man_page_current: cyanrip.1 is not what this binary's --help "
             "renders; regenerate with tools/gen-man-page.py > cyanrip.1")


def sc_repeat_limit():
    """THE REPEAT-LIMIT LINE SAYS HOW MANY READS AGREED.

    ROUND 29 LAP 1 S37-S38. The line was `Done; (no matches found, but hit
    repeat limit of %i)` whatever the count, so it was false of a track whose
    earlier reads agreed: the round-28 Full run's track 5 printed `1 out of 2
    matches` and then `no matches found`. It now reads `Done; (repeat limit of N
    reads reached; at most M reads agreed)`, M being the largest number of reads
    that share one checksum. Platterpus's 0.6.63 reads both wordings (their
    round 29 lap 2 S19-S20), so the consumer went first, round 20's order.

    An image reads the same bytes every time, so `-Z` converges and the limit is
    unreachable. tests/badsector.c's flip mode varies one sector on a schedule:
    a cycle of 2 gives reads A, B, A, so two agree; a long cycle gives three
    reads that all differ, so one does. `-P 0` so each pass is one read of it.

    A, A, B is the case the other two cannot tell apart from counting only the
    LAST read's matches: that read agrees with nobody, and two earlier reads
    agree with each other, so M is 2 and `matches + 1` would print 1.
    """
    needs_preload_shim("repeat_limit")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"repeat_limit: the shim was not built or not passed ({shim!r})")
        return
    for cycle, run, agreed in ((2, 1, 2), (1000, 1, 1), (2, 2, 2)):
        out = WORK / f"out_repeat_limit_{cycle}_{run}"
        count = WORK / f"repeat_limit_{cycle}_{run}.count"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                   CRIP_FLIP_SECTOR="100", CRIP_FLIP_CYCLE=str(cycle),
                   CRIP_FLIP_RUN=str(run), CRIP_FLIP_OUT=str(count),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-Z", "2", "-r", "3", "-l", "1", "-o", "pcm",
                     "-D", out, "-F", "{track}", "-L", "log", env=env)
        if ec != 0:
            fail(f"repeat_limit: cycle {cycle} run {run}: cyanrip exited {ec}; hitting "
                 f"the repeat limit is not an error")
        flips = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
        # One read of the sector per pass, three passes: anything else means
        # the schedule below is not the one the reads followed.
        if flips != 3:
            fail(f"repeat_limit: cycle {cycle} run {run}: the shim varied {flips} reads, "
                 f"not 3, so the reads did not disagree as this test assumes")
            continue
        text = (out / "log.log").read_text(errors="replace", encoding="utf-8") if (out / "log.log").exists() else ""
        lines = text.splitlines()
        noun = "read" if agreed == 1 else "reads"
        want = f"Done; (repeat limit of 3 reads reached; at most {agreed} {noun} agreed)"
        # Round 31: when the kept read is not the last, the line names the
        # last. A, B, A keeps A, the last; three different reads keep the
        # newest, the last; v1, v1, v2 (run 2) keeps v1, and v2 is named, by
        # zlib's CRC32 of the source with v2's flip, which is the EAC CRC32.
        if run == 2:
            want = want[:-1] + f"; last read {_flip_crc(2)}, not kept)"
        if want not in lines:
            got = [ln for ln in lines if ln.startswith("Done;")]
            fail(f"repeat_limit: cycle {cycle} run {run}: no line {want!r}; got {got}")
        if any("no matches found" in ln for ln in lines):
            fail(f"repeat_limit: cycle {cycle} run {run}: the old wording is still printed")
        if "  Secure re-read:  did NOT converge after 3 reads (repeat limit hit)" not in lines:
            fail(f"repeat_limit: cycle {cycle} run {run}: the track block does not say the "
                 f"secure re-read hit the limit")
        # Round 30: a read -Z could not confirm is not `read with no error
        # reported.` (`read successfully!` until round 36). Track 1 holds the
        # flipped sector, and nothing else is wrong with it: -P 0 means no
        # paranoia skip, and the drive reports no error, so the limit is the
        # only reason left. A -Z track that converges is the golden
        # reference's, which still reads `with no error reported.`
        if "Track 1 read with errors." not in lines:
            got = [ln for ln in lines if ln.startswith("Track 1 ")]
            fail(f"repeat_limit: cycle {cycle} run {run}: track 1 hit the repeat "
                 f"limit and should print `read with errors.`; got {got}")
        if not re.search(r"(?m)^Ripping errors: 0$", text):
            fail(f"repeat_limit: cycle {cycle} run {run}: `Ripping errors:` should "
                 f"stay 0, so the limit is the only reason for the arm")
        # `Ripping errors: 0` is true of the drive and says nothing about a
        # track whose reads never agreed, so the line directly above it does
        # (our round 38 lap 1 S5, Platterpus's lap 2 S2): by position, since
        # the lines below `Encoder errors:` are claimed by their rule.
        at = next((i for i, ln in enumerate(lines)
                   if ln.startswith("Ripping errors:")), None)
        want = "Secure re-reads: 1 track did not converge (track 1)"
        if at is None or at == 0 or lines[at - 1] != want:
            got = lines[at - 1] if at else None
            fail(f"repeat_limit: cycle {cycle} run {run}: the line above "
                 f"`Ripping errors:` is {got!r}, not {want!r}")


def _flip_crc(v, flip=100, sec=2352, sectors=300):
    """The EAC CRC32 of basic.cue's track 1 with the shim's flip v applied:
    zlib's CRC32 of cdda.bin's first 300 sectors, sector 100's first byte
    XORed with v. Derived from the source, never read from a log."""
    import zlib
    b = bytearray((FIX / "cdda.bin").read_bytes()[:sectors * sec])
    b[flip * sec] ^= v
    return f"{zlib.crc32(b) & 0xFFFFFFFF:08X}"


def _block_crcs_check(label, out, rec_path):
    """Each track's block_crcs against the PCM file the rip wrote, recomputed
    here with zlib: the record's own eac_crc is held to the same file first,
    so the bytes compared are the ones the record says it checksummed."""
    import zlib
    b = 75 * 2352
    try:
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        states = rec["rip"]["track_state"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        fail(f"{label}: no record to read: {e}")
        return []
    lens = []
    for tr in states:
        f = out / f"{tr['number']}.pcm"
        if not f.exists():
            continue
        data = f.read_bytes()
        whole = f"{zlib.crc32(data) & 0xFFFFFFFF:08X}"
        want = [f"{zlib.crc32(data[i:i + b]) & 0xFFFFFFFF:08X}"
                for i in range(0, len(data), b)]
        if tr.get("eac_crc") != whole:
            fail(f"{label}: track {tr['number']}: eac_crc {tr.get('eac_crc')!r} "
                 f"is not the file's CRC32 {whole}, so the bytes differ")
        elif tr.get("block_crcs") != want:
            fail(f"{label}: track {tr['number']}: block_crcs "
                 f"{tr.get('block_crcs')!r}, want {want!r}")
        lens.append((len(data) // b, len(data) % b))
    return lens


def sc_block_crcs():
    """THE RECORD'S block_crcs ARE A CRC32 PER SECOND OF THE READ WRITTEN.

    Our round 38 lap 1 S10, which Platterpus's lap 2 S7 accepted: one entry
    per 75 frames of the bytes the EAC CRC32 covers, the last over what
    remains, as 8-digit hex strings. Every fixture's tracks are whole
    seconds, so this cue starts track 2 at 00:02:37 and track 1 ends on a
    37-frame entry. Recomputed from the PCM files with zlib, which shares no
    code with src/checksums.h.
    """
    # libcdio's bincue driver opens the BIN named after the cue, not the
    # one its FILE line names, so the image is copied to match.
    shutil.copyfile(WORK / "basic.bin", WORK / "blockcrc.bin")
    cue = WORK / "blockcrc.cue"
    cue.write_text('FILE "blockcrc.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n'
                   '  TRACK 02 AUDIO\n    INDEX 01 00:02:37\n', encoding="utf-8")
    out, rec = WORK / "out_blockcrc", WORK / "blockcrc.json"
    ec, _ = crip("-d", cue, "-N", "-A", "-U", "-s", "0", "-P", "0", "-o", "pcm",
                 "-D", out, "-F", "{track}", "-L", "log", "--diagnostics", rec)
    if ec != 0:
        fail(f"block_crcs: cyanrip exited {ec}")
        return
    lens = _block_crcs_check("block_crcs", out, rec)
    if sorted(lens) != [(2, 37 * 2352), (5, 38 * 2352)]:
        fail(f"block_crcs: the tracks are {lens} whole seconds and remainders, "
             "not track 1's 2 s and 37 frames and track 2's 5 s and 38 frames, "
             "so the cue did not cut the disc as this test assumes")


def sc_block_crcs_kept():
    """UNDER -Z, block_crcs ARE THE KEPT READ'S, NOT THE LAST READ'S.

    tests/badsector.c's flip mode with sc_repeat_limit's run 2 schedule
    reads track 1 as v1, v1, v2 at sector 100: the limit keeps v1, and v2,
    the last read, differs in the block holding sector 100. The record must
    match the file, which holds v1.
    """
    needs_preload_shim("block_crcs_kept")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"block_crcs_kept: the shim was not built or not passed ({shim!r})")
        return
    out, rec = WORK / "out_blockcrc_kept", WORK / "blockcrc_kept.json"
    count = WORK / "blockcrc_kept.count"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
               CRIP_FLIP_SECTOR="100", CRIP_FLIP_CYCLE="2", CRIP_FLIP_RUN="2",
               CRIP_FLIP_OUT=str(count),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-Z", "2", "-r", "3", "-l", "1", "-o", "pcm", "-D", out,
                 "-F", "{track}", "-L", "log", "--diagnostics", rec, env=env)
    if ec != 0:
        fail(f"block_crcs_kept: cyanrip exited {ec}")
        return
    text = (out / "log.log").read_text(errors="replace", encoding="utf-8") \
        if (out / "log.log").exists() else ""
    if f"last read {_flip_crc(2)}, not kept" not in text:
        fail("block_crcs_kept: the rip did not keep a read other than the "
             "last, so this test compares nothing it is meant to")
        return
    if not _block_crcs_check("block_crcs_kept", out, rec):
        fail("block_crcs_kept: no track's file to compare")


def sc_reread_time_limit():
    """--reread-time-limit ENDS A -Z TRACK BETWEEN READS AND SAYS SO.

    Our round 36 lap 10 S11, accepted as given in Platterpus's lap 11 S6,
    whose reader takes every line below. After each whole-track read of a
    track that has not converged, once its reads have taken the limit or
    more since the first began, no further read starts; the track keeps the
    read the repeat limit would keep, and the log names the caller's limit
    rather than blaming the disc.

    tests/badsector.c makes every read of sector 100 differ (a cycle longer
    than the run), so -Z never converges, and slows each sector by 3 ms, so
    track 1's 300 sectors take about 0.9 s a read. With a 1 s limit and -r 50
    the loop must stop after a read or two, far short of the repeat limit;
    the count is not fixed, since a sanitizer build reads slower, so the
    test holds the lines to whatever count the shim saw. Without -Z, and at
    0, the option is refused with exit 64.
    """
    needs_preload_shim("reread_time_limit")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"reread_time_limit: the shim was not built or not passed ({shim!r})")
        return
    out = WORK / "out_reread_time_limit"
    count = WORK / "reread_time_limit.count"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
               CRIP_FLIP_SECTOR="100", CRIP_FLIP_CYCLE="1000",
               CRIP_FLIP_RUN="1", CRIP_FLIP_OUT=str(count),
               CRIP_READ_DELAY_US="3000",
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-Z", "2", "-r", "50", "--reread-time-limit", "1",
                 "-l", "1", "-o", "pcm", "-D", out, "-F", "{track}",
                 "-L", "log", env=env)
    if ec != 0:
        fail(f"reread_time_limit: cyanrip exited {ec}; reaching the time limit "
             f"is not an error")
    reads = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
    if not 1 <= reads < 50:
        fail(f"reread_time_limit: the shim saw {reads} reads, so the time limit "
             f"did not end the loop short of the repeat limit of 50")
        return
    lines = ((out / "log.log").read_text(errors="replace", encoding="utf-8")
             if (out / "log.log").exists() else "").splitlines()
    noun = "read" if reads == 1 else "reads"
    want = {
        "header": "Re-read limit:  1 s a track, checked between whole-track reads",
        "done": f"Done; (time limit of 1 s reached after {reads} {noun}; at most 1 read agreed)",
        "block": f"  Secure re-read:  did NOT converge after {reads} {noun} (time limit of 1 s reached)",
        "verdict": "Track 1 read with errors.",
    }
    for what, line in want.items():
        if line not in lines:
            got = [ln for ln in lines if ln.startswith(("Done;", "  Secure re-read:", "Re-read limit:", "Track 1 read"))]
            fail(f"reread_time_limit: no {what} line {line!r}; got {got}")
    if any("repeat limit" in ln for ln in lines):
        fail("reread_time_limit: a line names the repeat limit, which the "
             "reads never reached")
    for args, why, said in ((["-Z", "0"], "without -Z", "--reread-time-limit needs -Z"),
                            (["-Z", "2", "--reread-time-limit", "0"], "at 0",
                             "--reread-time-limit: 0 is outside 1 to")):
        extra = [] if "--reread-time-limit" in args else ["--reread-time-limit", "5"]
        ec, text = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U",
                        *args, *extra)
        if ec != 64 or said not in text:
            fail(f"reread_time_limit: {why}: exit {ec}, and the output "
                 f"{'carries' if said in text else 'lacks'} {said!r}; want 64 and it")


def sc_read_times():
    """EACH -Z READ'S OWN TIME IS IN THE RECORD, UNDER THE CHECKSUM IT GAVE.

    Our round 46 lap 1 S45, which Platterpus's lap 2 S31 accepted for their
    unreadable verdict, which until now could give only a track's total.
    tests/badsector.c makes reads come in pairs, A, A, B, B, so -Z 3 never
    agrees and -r 4 ends the track after four reads, and sleeps 3 ms a
    sector, so each of track 1's 300 sectors' reads takes at least 0.9 s
    by the shim's own clock. Each entry of the record's reads must carry one
    time per read it counts, reads 1 and 2 under A and 3 and 4 under B, in
    read order, each beginning no earlier than the one before, each at least
    the shim's 0.9 s, and together no more than the track's rip_time_us.
    """
    needs_preload_shim("read_times")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"read_times: the shim was not built or not passed ({shim!r})")
        return
    out, diag = WORK / "out_read_times", WORK / "read_times.json"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
               CRIP_FLIP_SECTOR="100", CRIP_FLIP_CYCLE="1000",
               CRIP_FLIP_RUN="2", CRIP_READ_DELAY_US="3000",
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-Z", "3", "-r", "4", "-l", "1", "-o", "pcm",
                 "-D", out, "-F", "{track}", "-L", "log", "--no-progress",
                 "--diagnostics", diag, env=env)
    if ec != 0:
        fail(f"read_times: cyanrip exited {ec}")
        return
    try:
        rec = json.loads(diag.read_text(encoding="utf-8"))
        t = [x for x in rec["rip"]["track_state"] if x["number"] == 1][0]
    except Exception as exc:
        fail(f"read_times: no track 1 in the record: {exc}")
        return
    reads = t.get("reads") or []
    if [(r.get("count"), r.get("last_read")) for r in reads] != [(2, 2), (2, 4)]:
        fail(f"read_times: reads {[(r.get('count'), r.get('last_read')) for r in reads]}; "
             f"want A read twice by read 2 and B twice by read 4")
        return
    seen, last_began = [], ""
    for r, want in zip(reads, ([1, 2], [3, 4])):
        times = r.get("times")
        if not isinstance(times, list) or [x.get("read") for x in times] != want:
            fail(f"read_times: {r['eac_crc']}'s times are {times!r}; want reads {want}")
            return
        for x in times:
            if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", str(x.get("began"))):
                fail(f"read_times: read {x['read']} began {x.get('began')!r}")
            if not isinstance(x.get("us"), int) or x["us"] < 900_000:
                fail(f"read_times: read {x['read']} took {x.get('us')!r} us, less "
                     f"than the 0.9 s the shim slept in it")
            seen.append(x)
    for x in sorted(seen, key=lambda x: x["read"]):
        if str(x.get("began")) < last_began:
            fail(f"read_times: read {x['read']} began {x['began']}, before "
                 f"the read ahead of it, {last_began}")
        last_began = str(x.get("began"))
    total = sum(x["us"] for x in seen if isinstance(x.get("us"), int))
    if total > t.get("rip_time_us", 0):
        fail(f"read_times: the four reads took {total} us together, more than "
             f"the track's rip_time_us {t.get('rip_time_us')}")


def sc_stop_track_file():
    """--stop-track-file ENDS ONE TRACK'S READS, AND THE RIP GOES ON.

    Our round 46 lap 1 S44, which Platterpus's lap 2 S31 accepted; these
    wordings are our lap 3's. A signal ends the whole run and, through a
    container, may never reach the reader; a file naming the track ends that
    track's reads and nothing else. Each outcome, through tests/badsector.c,
    with every read of sector 100 differing so -Z never agrees:

      * between reads: the file names track 1 from the start and each read
        takes well under a second, so it is first read at the -Z read
        boundary after read 1, and read 1 is kept: the `Done;` line, the
        block's `(stopped on request)`, the summary naming the track, one
        read seen by the shim, and the record's `between_reads` with no read
        stopped midway;
      * during a read: reads come in pairs, A, A, B, B, so -Z 3 never
        agrees; the shim holds read 4 once the third `Repeating` line is
        out, the file is written while it waits, and the read is let go
        1.2 s later, so the next frame's check finds it: `during read 4,
        after 3 whole reads`, A kept for its two reads and B, the last whole
        read, named as not kept; the block's paranoia counts a whole read's;
        and the record's `during_read`, read 4, and a time of at least the
        hold;
      * before a whole read, without -Z: track 1 reads slowly, the file
        names it from the start, and a second in its read ends unripped:
        `Track 1 not read whole: ...`, track 2 ripped, `Partial files:`
        naming track 1, `Ripping errors: 0`, exit 0, a log --verify-log
        accepts, and the record's `before_a_whole_read` with read 1.

    The kept read's CRC is checked against zlib's CRC32 of the file written,
    an artifact the line does not compute. An empty name is refused, exit 64.
    """
    import zlib
    needs_preload_shim("stop_track_file")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"stop_track_file: the shim was not built or not passed ({shim!r})")
        return
    flip = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                CRIP_FLIP_SECTOR="100", CRIP_FLIP_CYCLE="1000",
                CRIP_FLIP_RUN="1",
                ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                + ":verify_asan_link_order=0")
    stop = WORK / "stop_track.txt"

    def log_lines(out):
        p = out / "log.log"
        return (p.read_text(errors="replace", encoding="utf-8").splitlines()
                if p.exists() else [])

    def track_state(diag, number):
        try:
            rec = json.loads(diag.read_text(encoding="utf-8"))
        except Exception as exc:
            fail(f"stop_track_file: no record at {diag.name}: {exc}")
            return None, None
        ts = [t for t in rec.get("rip", {}).get("track_state", [])
              if t.get("number") == number]
        return rec, ts[0] if ts else None

    def file_crc(out):
        p = out / "1.pcm"
        return (f"{zlib.crc32(p.read_bytes()):08X}" if p.exists() else None)

    def block_reads(lines):
        """The track block's paranoia READ count, which is one read's"""
        for i, ln in enumerate(lines):
            if ln != "  Paranoia status counts:":
                continue
            # past `Scope:`, which a track read more than once prints first
            for nxt in lines[i + 1:i + 3]:
                m = re.fullmatch(r"    READ: +(\d+)", nxt)
                if m:
                    return int(m.group(1))
            return None
        return None

    # Between reads
    out, diag, count = (WORK / "out_stop_between", WORK / "stop_between.json",
                        WORK / "stop_between.count")
    stop.write_text("1\n", encoding="utf-8")
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-Z", "2", "-r", "50", "-l", "1", "-o", "pcm",
                 "-D", out, "-F", "{track}", "-L", "log",
                 "--stop-track-file", stop, "--diagnostics", diag,
                 env=dict(flip, CRIP_FLIP_OUT=str(count)))
    lines = log_lines(out)
    reads = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
    done = [ln for ln in lines if ln.startswith("Done;")]
    m = re.fullmatch(r"Done; \(stopped on request between reads, after 1 whole "
                     r"read; at most 1 read agreed; kept ([0-9A-F]{8}), read 1 "
                     r"time\)", done[0]) if len(done) == 1 else None
    if ec != 0 or reads != 1 or not m:
        fail(f"stop_track_file/between: exit {ec}, the shim saw {reads} "
             f"read(s), Done; lines {done}; want 0, 1 and the line stopping "
             f"between reads after read 1")
    elif m.group(1) != file_crc(out):
        fail(f"stop_track_file/between: kept {m.group(1)}, and the file "
             f"written has CRC32 {file_crc(out)}")
    for line in ("  Secure re-read:  did NOT converge after 1 read (stopped on request)",
                 "Track 1 read with errors.",
                 "Secure re-reads: 1 track did not converge (track 1)"):
        if line not in lines:
            fail(f"stop_track_file/between: no line {line!r}")
    if any("limit" in ln for ln in done):
        fail(f"stop_track_file/between: the Done; line names a limit: {done}")
    whole_reads = block_reads(lines)
    rec, t = track_state(diag, 1)
    if t is not None and (rec.get("schema") != "cyanrip-diagnostics/19" or
                          t.get("stopped_on_request") != "between_reads" or
                          t.get("stopped_read") is not None or
                          t.get("audio_ripped") is not True):
        fail(f"stop_track_file/between: record {rec.get('schema')}, "
             f"stopped_on_request {t.get('stopped_on_request')!r}, "
             f"stopped_read {t.get('stopped_read')!r}, audio_ripped "
             f"{t.get('audio_ripped')!r}")

    # During a read
    stop.unlink(missing_ok=True)
    out, diag = WORK / "out_stop_during", WORK / "stop_during.json"
    hold, held = WORK / "stop_track.hold", WORK / "stop_track.held"
    stdout = WORK / "stop_during.out"
    # 6 ms a sector: 1.8 s a read, the time the hold has to land in read 4
    env = dict(flip, CRIP_FLIP_RUN="2", CRIP_READ_DELAY_US="6000",
               CRIP_READ_HOLD=str(hold), CRIP_READ_HOLD_OUT=str(held))
    with stdout.open("wb") as fh:
        p = subprocess.Popen(
            [CRIP, "-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
             "-P", "0", "-Z", "3", "-r", "50", "-l", "1", "-o", "pcm",
             "-D", out, "-F", "{track}", "-L", "log", "--no-progress",
             "--stop-track-file", stop, "--diagnostics", diag],
            stdout=fh, stderr=subprocess.STDOUT, env=env)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and p.poll() is None and \
            stdout.read_bytes().count(b"Repeating ripping") < 3:
        time.sleep(0.02)
    hold.touch()
    deadline = time.monotonic() + 30
    while not held.exists() and p.poll() is None and time.monotonic() < deadline:
        time.sleep(0.02)
    if not held.exists():
        hold.unlink(missing_ok=True)
        p.kill(), p.wait()
        fail("stop_track_file/during: no read was held after the third "
             "Repeating line, so the case was not reached")
    else:
        stop.write_text("1\n", encoding="utf-8")
        time.sleep(1.2)
        hold.unlink()
        try:
            ec = p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill(), p.wait()
            ec = None
        lines = log_lines(out)
        done = [ln for ln in lines if ln.startswith("Done;")]
        # The third read's checksum, from its own Repeating line
        rep = [re.search(r"checksum ([0-9A-F]{8})\)$", ln) for ln in lines
               if ln.startswith("Repeating ripping")]
        b = rep[2].group(1) if len(rep) == 3 and rep[2] else None
        m = re.fullmatch(r"Done; \(stopped on request during read 4, after 3 "
                         r"whole reads; at most 2 reads agreed; kept "
                         r"([0-9A-F]{8}), read 2 times; last whole read "
                         r"([0-9A-F]{8}), not kept\)", done[0]) \
            if len(done) == 1 else None
        if ec != 0 or not m or m.group(2) != b or m.group(1) == b:
            fail(f"stop_track_file/during: exit {ec}, Done; lines {done}, the "
                 f"third read {b}; want 0 and one line stopping during read "
                 f"4, keeping the first two reads' and naming the third's")
        else:
            n = 3
            if m.group(1) != file_crc(out):
                fail(f"stop_track_file/during: kept {m.group(1)}, and the "
                     f"file written has CRC32 {file_crc(out)}")
            scope = ("    Scope:         the last of 3 reads; the disc totals "
                     "below sum all of them")
            if scope not in lines:
                fail(f"stop_track_file/during: no line {scope!r}")
            line = (f"  Secure re-read:  did NOT converge after {n} "
                    f"read{'' if n == 1 else 's'} (stopped on request)")
            if line not in lines:
                fail(f"stop_track_file/during: no line {line!r}")
            # The block's counts are the last WHOLE read's, as its Scope:
            # says, so they are a whole read's: the between case's
            if whole_reads is None or block_reads(lines) != whole_reads:
                fail(f"stop_track_file/during: the block's paranoia READ is "
                     f"{block_reads(lines)}, and a whole read's is "
                     f"{whole_reads}: the read stopped midway was counted")
            _, t = track_state(diag, 1)
            sr = (t or {}).get("stopped_read") or {}
            if t is not None and (t.get("stopped_on_request") != "during_read" or
                                  sr.get("read") != n + 1 or
                                  not isinstance(sr.get("began"), str) or
                                  not isinstance(sr.get("us"), int) or
                                  sr["us"] < 1_200_000):
                fail(f"stop_track_file/during: record stopped_on_request "
                     f"{t.get('stopped_on_request')!r}, stopped_read {sr!r}; "
                     f"want during_read, read {n + 1}, a began and at least "
                     f"the 1.2 s the read was held")

    # Before a whole read, without -Z: track 1 takes 1.5 s
    out, diag = WORK / "out_stop_unread", WORK / "stop_unread.json"
    stop.write_text("1\n", encoding="utf-8")
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                 "-L", "log", "--stop-track-file", stop, "--diagnostics", diag,
                 env=dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                          CRIP_READ_DELAY_US="5000",
                          ASAN_OPTIONS=flip["ASAN_OPTIONS"]))
    lines = log_lines(out)
    if ec != 0:
        fail(f"stop_track_file/unread: exit {ec}; a stop on request is not an error")
    for line in ("Track 1 not read whole: stopped on request before a whole read finished",
                 "Track 2 read with no error reported.",
                 "Partial files:  1 track (1), read not completed; encoder failures: none",
                 "Ripping errors: 0",
                 "Rip completed:  yes (1 of 2 tracks)"):
        if line not in lines:
            fail(f"stop_track_file/unread: no line {line!r}")
    if any(ln.startswith(("Done;", "Interrupted at:", "Track 1 read")) for ln in lines):
        fail("stop_track_file/unread: a Done;, Interrupted at: or Track 1 "
             "read line was printed for a track no read finished")
    if crip("--verify-log", out / "log.log")[0] != 0:
        fail("stop_track_file/unread: --verify-log rejects the log")
    rec, t = track_state(diag, 1)
    _, t2 = track_state(diag, 2)
    sr = (t or {}).get("stopped_read") or {}
    if t is not None and (t.get("stopped_on_request") != "before_a_whole_read" or
                          t.get("audio_ripped") is not False or
                          sr.get("read") != 1 or sr.get("us", 0) < 1_000_000 or
                          rec.get("rip", {}).get("tracks_completed") != 1):
        fail(f"stop_track_file/unread: record stopped_on_request "
             f"{t.get('stopped_on_request')!r}, audio_ripped "
             f"{t.get('audio_ripped')!r}, stopped_read {sr!r}")
    if t2 is not None and (t2.get("stopped_on_request") is not None or
                           t2.get("audio_ripped") is not True):
        fail(f"stop_track_file/unread: track 2 stopped_on_request "
             f"{t2.get('stopped_on_request')!r}, audio_ripped "
             f"{t2.get('audio_ripped')!r}; the file names track 1 only")

    ec, text = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U",
                    "--stop-track-file", "")
    said = "--stop-track-file needs a file name"
    if ec != 64 or said not in text:
        fail(f"stop_track_file: an empty name: exit {ec}, and the output "
             f"{'carries' if said in text else 'lacks'} {said!r}; want 64 and it")


def sc_named_waits_after_the_open():
    """A COMMAND BETWEEN THE DRIVE OPEN AND THE FIRST PREGAP SEARCH SAYS SO.

    On 2026-11-11 a lone `cyanrip -I` on the BDR-209D printed nothing after
    `Opening drive...` for 300 s (the C2 probe's run; our round 39 lap 3
    S13): the drive open is a named wait, so it was past it, in a command
    no wait named, which one not known. The calls between the open and the
    first pregap search now name themselves. tests/slowcall.c makes the
    first of one of them after the open sleep 12 s, past the watchdog's 10 s,
    and the run must name it while it waits and when it returns. Four of
    them, the paranoia setup, the lead-out address lookup, the last-session
    query and the first track's format query, are made on an image as on a
    drive. The shim counts only calls
    from cyanrip itself: on Fedora 45 libcdio's own lead-out question inside
    the paranoia setup reached it and took the sleep, so that neither line
    printed (the first run of a Fedora CI job, on 2026-11-16).
    """
    needs_preload_shim("named_waits_after_the_open")
    shim = os.environ.get("CYANRIP_SLOWCALL_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"named_waits_after_the_open: the shim was not built or not passed ({shim!r})")
        return
    for call, what in (("cdio_paranoia_init", "the paranoia setup"),
                       ("cdio_get_last_session", "the last-session query"),
                       ("cdio_get_track_lsn", "the lead-out address lookup"),
                       ("cdio_cddap_track_audiop",
                        "the track format query for track 1")):
        marker = WORK / f"slowcall-{call}.done"
        if marker.exists():
            marker.unlink()
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_SLOW_CALL=call,
                   CRIP_SLOW_SECS="12", CRIP_SLOW_OUT=str(marker),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, text = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", env=env)
        if not marker.exists():
            fail(f"named_waits_after_the_open: {call} never slept, so the run "
                 f"proves nothing")
            continue
        if ec != 0:
            fail(f"named_waits_after_the_open: {call}: cyanrip exited {ec}")
        for want in (f"Still waiting: {what} has not returned after 10s",
                     f"{what} returned after 12s"):
            if want not in text.splitlines():
                got = [ln for ln in text.splitlines()
                       if "waiting" in ln.lower() or "returned after" in ln]
                fail(f"named_waits_after_the_open: {call}: no line {want!r}; "
                     f"got {got}")


def sc_offset_search():
    """-f FINDS THE DRIVE'S OFFSET, 0 INCLUDED, WHATEVER THE FIRST TRACK'S NUMBER.

    The suite had never run the search: it needs the disc in AccurateRip,
    and no fixture's disc is there. tests/fakear.c answers the lookup
    instead. The disc is three tracks of the fixture's music, and the entry
    holds, for each, the 450-frame checksum a rip at `-s N` prints, under
    the disc IDs that rip asked for; the search must then find `+N`.

    Two defects found by the review of 2026-11-16's audit candidates, both
    in upstream's `648b1dd` too. The search tested a guess only when it was
    not 0, and skipped it in the scan, so an offset of 0 was never tried:
    the search ended `No track was long enough` on a drive that needs none.
    And it asked libcdio for the track at position + 1 while comparing
    against the track at that position, so on a disc numbered from 3, which
    libcdio before 2.2.1 keeps from a CUE sheet, it read sectors before the
    disc and found nothing.
    """
    needs_preload_shim("offset_search")
    shim = os.environ.get("CYANRIP_FAKEAR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"offset_search: the shim was not built or not passed ({shim!r})")
        return
    music = (FIX / "cdda.bin").read_bytes()
    sectors = len(music) // 2352
    sheets = [("offset1", 1, (0, 6))]
    if CUE_TRACK_NUMBERS:
        sheets.append(("offset3", 3, (0,)))
    for name, first, shifts in sheets:
        (WORK / f"{name}.bin").write_bytes(music * 3)
        lines = [f'FILE "{name}.bin" BINARY']
        for i in range(3):
            lsn = sectors * i
            lines += [f"  TRACK {first + i:02d} AUDIO",
                      "    INDEX 01 %02d:%02d:%02d" % (lsn // 4500, lsn // 75 % 60, lsn % 75)]
        (WORK / f"{name}.cue").write_text("\n".join(lines) + "\n", encoding="utf-8")
        for shift in shifts:
            what = f"{name}.cue at -s {shift}"
            urls = WORK / f"{name}-{shift}.urls"
            body = WORK / f"{name}-{shift}.dbar"
            urls.unlink(missing_ok=True)
            env = dict(os.environ, LD_PRELOAD=shim, CRIP_FAKEAR_URL=str(urls),
                       ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                       + ":verify_asan_link_order=0")
            out = WORK / f"out_{name}_{shift}"
            shutil.rmtree(out, ignore_errors=True)
            ec, text = crip("-d", WORK / f"{name}.cue", "-N", "-U", "-s", str(shift),
                            "-o", "wav", "-D", out, "-L", "log", env=env)
            crcs = re.findall(r"^\s*AccurateRip 450:\s+([0-9A-F]{8})\s*$", text, re.M)
            url = urls.read_text(encoding="utf-8") if urls.exists() else ""
            ids = re.findall(r"dBAR-(\d{3})-([0-9a-f]{8})-([0-9a-f]{8})-([0-9a-f]{8})\.bin", url)
            if len(crcs) != 3 or len(set(crcs)) != 1 or crcs[0] == "00000000" or len(ids) != 1:
                fail(f"offset_search: {what}: the rip printed {crcs} as its 450-frame "
                     f"checksums and asked {ids}; want three equal, non-zero, and "
                     f"one lookup")
                continue
            count, id1, id2, cddb = ids[0]
            body.write_bytes(bytes([int(count)])
                             + struct.pack("<III", int(id1, 16), int(id2, 16), int(cddb, 16))
                             + b"".join(bytes([5]) + struct.pack("<II", 0x11111111, int(c, 16))
                                        for c in crcs))
            env["CRIP_FAKEAR_BODY"] = str(body)
            try:
                ec, text = crip("-d", WORK / f"{name}.cue", "-f", env=env)
            except subprocess.TimeoutExpired:
                fail(f"offset_search: {what}: -f ran past 60 s, as it does reading "
                     f"sectors before the disc for a track it does not have")
                continue
            want = f"Drive offset of +{shift} found (confidence: 3)!"
            # One pass, each track once, by its own number: a second pass
            # means the first found nothing
            loaded = re.findall(r"^Loading data for track (\d+)\.\.\.$", text, re.M)
            if ec != 0 or want not in text.splitlines():
                got = [ln for ln in text.splitlines()
                       if "ffset" in ln or "track was long" in ln][:6]
                fail(f"offset_search: {what}: -f exited {ec}; want 0 and {want!r}; "
                     f"got {got}")
            if loaded != [str(first + i) for i in range(3)]:
                fail(f"offset_search: {what}: loaded tracks {loaded}, want "
                     f"{[str(first + i) for i in range(3)]}, the disc's own numbers")


def sc_bad_sector_byte_order():
    """A SECTOR THE LIBRARY CANNOT GUESS THE BYTE ORDER FROM REVERSES NOTHING.

    US-96, 2026-12-28. libcdio-paranoia guesses a drive's byte order from the
    first five sectors of the audio tracks, gives it up as unknown where one
    of them cannot be read, and swaps an unknown order. With the first sector
    of track 2 failed, track 1, in which nothing is wrong, was ripped with
    every sample's bytes the other way round. So track 1 alone is ripped, and
    compared with the image it came from.
    """
    needs_preload_shim("bad_sector_byte_order")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"bad_sector_byte_order: the shim was not built or not passed ({shim!r})")
        return
    one = (FIX / "cdda.bin").read_bytes()
    n = len(one) // 2352
    (WORK / "order.bin").write_bytes(one * 2)
    (WORK / "order.cue").write_text(
        'FILE "order.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n'
        "  TRACK 02 AUDIO\n    INDEX 01 %02d:%02d:%02d\n" % (n // 4500, n // 75 % 60, n % 75),
        encoding="utf-8")
    for name, bad in (("none", None), ("track 2's first", n)):
        out = WORK / f"out_order_{'bad' if bad else 'good'}"
        env = dict(os.environ, LD_PRELOAD=shim, ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        if bad:
            env.update(CRIP_BAD_PATH="order.bin", CRIP_BAD_SECTOR=str(bad))
        crip("-d", WORK / "order.cue", "-N", "-A", "-U", "-s", "0", "-l", "1", "-o", "pcm",
             "-D", out, "-F", "{track}", "-L", "log", env=env)
        files = [f for f in out.glob("*1.*") if f.suffix in (".pcm", ".raw")]
        got = files[0].read_bytes() if len(files) == 1 else b""
        swapped = array.array("H", one)
        swapped.byteswap()
        if got != one:
            fail(f"bad_sector_byte_order: bad sector {name}: track 1 is not the disc's audio, "
                 f"{'byte-reversed' if got == swapped.tobytes() else f'{len(got)} bytes'}")

    # An image whose samples have the high byte first, as cdrdao writes one, is
    # read right with every sector there, and has to be with one that is not:
    # taking the standard's order for an image too reversed this one, which a
    # second reader of `.42` found before it was published.
    (WORK / "order_be.bin").write_bytes(swapped.tobytes() * 2)
    length = "%02d:%02d:%02d" % (n // 4500, n // 75 % 60, n % 75)
    (WORK / "order_be.toc").write_text(
        f'CD_DA\nTRACK AUDIO\nFILE "order_be.bin" 0 {length}\n'
        f'TRACK AUDIO\nFILE "order_be.bin" {length} {length}\n', encoding="utf-8")
    for name, bad in (("none", None), ("track 1's first", 0), ("track 2's first", n)):
        out = WORK / f"out_order_be_{bad}"
        env = dict(os.environ, LD_PRELOAD=shim, ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        if bad is not None:
            env.update(CRIP_BAD_PATH="order_be.bin", CRIP_BAD_SECTOR=str(bad))
        track = 2 if bad == 0 else 1
        subprocess.run([CRIP, "-d", "order_be.toc", "-N", "-A", "-U", "-s", "0", "-l", str(track),
                        "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log"], cwd=WORK, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100)
        files = [f for f in out.glob(f"*{track}.*") if f.suffix in (".pcm", ".raw")]
        got = files[0].read_bytes() if len(files) == 1 else b""
        if got != one:
            fail(f"bad_sector_byte_order: an image with the high byte first, bad sector {name}: "
                 f"track {track} is "
                 f"{'byte-reversed' if got == swapped.tobytes() else f'{len(got)} bytes, not the disc'}")


def sc_bad_sector_places():
    """ONE UNREADABLE SECTOR COSTS ITSELF AND NOTHING ELSE, WHEREVER IT IS.

    US-94 and US-96, 2026-12-28. sc_bad_sector() fails a sector in the middle
    of a track, and until our owner asked whether a fix's tests look for its
    family nothing failed one anywhere else. Among a track's first sectors it
    is two faults of libcdio-paranoia's: its skip fills in from the start of
    the disc, so the rip did not end, or at the disc's own first sector
    crashed; and its guess of the byte order, made from those sectors, is
    given up and every sample of the disc swapped.

    So each place a bad sector can have, against the ways a rip reads: the
    rip ends, with exit 1 and errors counted, and its audio is compared with
    the image it came from, sector by sector. What differs is the bad sector
    alone, which is silent. Until `.43` it was up to ten, the library's own
    skip taking good ones with it, at both block sizes, an image's and a
    drive's, which tests/imagecap.c reaches by having the image taken for a
    drive: each frame paranoia did not deliver is now read once more without
    it (US-97). `Filled in:` has to count as not filled exactly the sectors
    that are not, and -P 0 asks paranoia for nothing, so it has none.

    At -P 1, where nothing is verified, an image with a bad sector among its
    first six had whole tracks out of place, and at the end of the disc the
    sector was lost under `read with no error reported` and exit 0, until `.43`
    (US-110 and US-111; `.42`'s second reader, 2026-12-28).

    A sector that fails and then reads leaves the audio whole. And the disc's
    own silence beside a bad sector is not counted as filled in: the drive
    gives the same.
    """
    needs_preload_shim("bad_sector_places")
    shim, cap = (os.environ.get(f"CYANRIP_{s}_SHIM") for s in ("BADSECTOR", "IMAGECAP"))
    if not all(s and Path(s).exists() for s in (shim, cap)):
        fail(f"bad_sector_places: a shim was not built or not passed ({shim!r}, {cap!r})")
        return
    one = (FIX / "cdda.bin").read_bytes()
    n = len(one) // 2352
    disc = one * 3
    (WORK / "places.bin").write_bytes(disc)
    (WORK / "places.cue").write_text("\n".join(
        ['FILE "places.bin" BINARY'] + [
            ln for i in range(3) for ln in (
                f"  TRACK {i + 1:02d} AUDIO",
                "    INDEX 01 %02d:%02d:%02d" % (n * i // 4500, n * i // 75 % 60, n * i % 75))])
        + "\n", encoding="utf-8")
    whole = [("disc_first", 0), ("track_last", n - 1), ("first", n), ("second", n + 1),
             ("third", n + 2), ("fifth", n + 4), ("sixth", n + 5), ("twentieth", n + 19),
             ("middle", n + 300), ("next_first", 2 * n), ("disc_last", 3 * n - 1)]
    cases = [(name, bad, []) for name, bad in whole]
    cases += [(f"drive_{name}", bad, []) for name, bad in whole]
    cases += [("first_alone", n, ["-l", "2"]), ("first_not_ripped", n, ["-l", "1"]),
              ("first_z", n, ["-Z", "2"]), ("first_p0", n, ["-P", "0"]),
              ("first_p2", n, ["-P", "2"]), ("third_r3", n + 2, ["-r", "3"]),
              ("middle_p1", n + 300, ["-P", "1"]), ("drive_p1", n + 300, ["-P", "1"]),
              *((f"{d}p1_{name}", bad, ["-P", "1"]) for d in ("", "drive_") for name, bad in (
                  ("first", 0), ("fourth", 3), ("sixth", 5), ("seventh", 6), ("track", n),
                  ("near_end", 3 * n - 5), ("before_last", 3 * n - 2), ("last", 3 * n - 1))),
              ("middle_z", n + 300, ["-Z", "2"]), ("drive_z", n + 300, ["-Z", "2"])]

    def one_case(case):
        name, bad, extra = case
        out, count = WORK / f"out_places_{name}", WORK / f"places_{name}.failed"
        drive = name.startswith("drive_")
        env = dict(os.environ, LD_PRELOAD=f"{shim}:{cap}", CRIP_BAD_PATH="places.bin",
                   CRIP_BAD_SECTOR=str(bad), CRIP_BAD_OUT=str(count),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        if drive:
            env["CRIP_IMAGE_AS_DRIVE"] = "1"
        try:
            ec, text = crip("-d", WORK / "places.cue", "-N", "-A", "-U", "-s", "0", *extra,
                            "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log", env=env)
        except subprocess.TimeoutExpired:
            return [f"{name}: the rip did not end"]
        wrong = []
        errors = re.findall(r"^Ripping errors: (\d+)", text, re.M)
        failed = count.read_text(encoding="utf-8").strip() if count.exists() else "none"
        if ec != 1 or not errors or errors == ["0"]:
            wrong.append(f"{name}: exit {ec}, Ripping errors {errors}; want 1 and some")
        if failed in ("none", "0"):
            wrong.append(f"{name}: the shim failed no read, so nothing was tested")
        tracks = [2] if extra[:2] == ["-l", "2"] else [1] if extra[:2] == ["-l", "1"] else [1, 2, 3]
        for t in tracks:
            files = [f for f in out.glob(f"*{t}.*") if f.suffix in (".pcm", ".raw")]
            got = files[0].read_bytes() if len(files) == 1 else b""
            want = disc[(t - 1) * n * 2352:t * n * 2352]
            if len(got) != len(want):
                wrong.append(f"{name}: track {t} is {len(got)} bytes, not {len(want)}")
                continue
            differ = [i for i in range(n) if got[i * 2352:(i + 1) * 2352]
                      != want[i * 2352:(i + 1) * 2352]]
            here = [(t - 1) * n + i - bad for i in differ]
            loud = [i for i in differ if any(got[i * 2352:(i + 1) * 2352])]
            if loud or any(here):
                wrong.append(f"{name}: track {t}: {len(differ)} sector(s) are not the disc's, "
                             f"{len(loud)} of them not silence, at {here[:6]} from the bad one")
            if (t - 1) * n <= bad < t * n and 0 not in here:
                wrong.append(f"{name}: track {t} claims the sector no read returned")
        filled = [tuple(map(int, m)) for m in re.findall(
            r"^    Filled in:   (\d+) frames? read without paranoia: (\d+) used, unverified; "
            r"(\d+) not filled$", text, re.M)]
        holds = any((t - 1) * n <= bad < t * n for t in tracks)
        if (any(a != u + s for a, u, s in filled) or "Filled in:   0" in text
                or sum(s for _, _, s in filled) != (holds and extra != ["-P", "0"])):
            wrong.append(f"{name}: Filled in: {filled}")
        if name in ("drive_middle", "drive_p1") and max(u for _, u, _ in filled) < (
                9 if name == "drive_middle" else 1):
            wrong.append(f"{name}: nothing was filled in, so nothing was tested: {filled}")
        return wrong

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for wrong in pool.map(one_case, cases):
            for w in wrong:
                fail(f"bad_sector_places: {w}")

    # Sectors 880 to 930 silent on the disc and 900 of them bad, where nothing
    # may be counted as given back; and 900 bad for its first reads alone, so
    # many that paranoia gives up and the read after it does not. How many that
    # is depends on the library's version, so each of several is tried: the
    # audio is whole wherever nothing is left silent, and one has to have been
    # given back whole.
    quiet = bytearray(one * 3)
    quiet[880 * 2352:930 * 2352] = bytes(50 * 2352)
    (WORK / "quiet.bin").write_bytes(quiet)
    (WORK / "quiet.cue").write_text((WORK / "places.cue").read_text(encoding="utf-8")
                                    .replace("places.bin", "quiet.bin"), encoding="utf-8")

    def late(case):
        image, times = case
        out = WORK / f"out_{image}_{times}"
        env = dict(os.environ, LD_PRELOAD=f"{shim}:{cap}", CRIP_BAD_PATH=f"{image}.bin",
                   CRIP_BAD_SECTOR=str(n + 300), CRIP_IMAGE_AS_DRIVE="1",
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
        if times:
            env["CRIP_BAD_TIMES"] = str(times)
        _, text = crip("-d", WORK / f"{image}.cue", "-N", "-A", "-U", "-s", "0", "-l", "2",
                       "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log", env=env)
        files = [f for f in out.glob("*2.*") if f.suffix in (".pcm", ".raw")]
        got = files[0].read_bytes() if len(files) == 1 else b""
        filled = re.findall(r"^    Filled in:   \d+ .*: (\d+) used, unverified; (\d+) not filled$",
                            text, re.M)
        return (got == (WORK / f"{image}.bin").read_bytes()[n * 2352:2 * n * 2352],
                *map(int, filled[0] if filled else (0, 0)))

    whole, used, _ = late(("quiet", None))
    if not whole or used:
        fail(f"bad_sector_places: the disc's own silence: whole {whole}, {used} given back")
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = list(pool.map(late, (("places", k) for k in range(112, 176, 8))))
    if any(not whole and not silent for whole, _, silent in got):
        fail(f"bad_sector_places: a sector that reads late: audio is wrong and not said silent: {got}")
    if not any(whole and used >= 9 and not silent for whole, used, silent in got):
        fail(f"bad_sector_places: a sector that reads late was never given back: {got}")


def sc_place_kept_after_a_skip():
    """ONE BAD SECTOR IN A SILENCE DOES NOT MOVE THE MUSIC AFTER IT.

    US-113, found 2026-12-29 by the fresh reader of `.43`'s code. Where a
    sector will not read, libcdio-paranoia puts in silence of its own, and it
    can take the difference between that and what the drive gives next for a
    drift of the drive's. It adds each such drift to the place of every block
    it reads from then on, a seek keeps it, and in a silence nothing
    contradicts it. So the music after the silence came out of place: on an
    image the rest of the track, and on what is taken for a drive the whole
    of the next track, under `read with no error reported`. Every build before
    did it, and so does upstream's.

    So a disc of four tracks that each end in a silence, and the same disc as
    one track, with a bad sector in a silence: every other sector is the
    disc's, at every level at which paranoia verifies anything, and the bad
    one is counted, which it was not where paranoia took it for silence with
    no skip. At -P 1, where nothing is verified, a drive's audio
    can still be out of place, damage or none, so there a track of this disc
    that is has to say it was read with errors (another disc's can say
    nothing, docs/KNOWN-ISSUES.md), and few sectors of it may be: until `.43` it
    was 311 of 380 in track 3 of this disc with no bad sector at all. An
    image's audio is whole there, two pure tones among it, which match
    themselves at every period.

    And a hundred bad sectors in a row cost no more failed reads than they
    need: after eight that would not read, each more is asked for once, not
    nine times.
    """
    needs_preload_shim("place_kept_after_a_skip")
    shim, cap = (os.environ.get(f"CYANRIP_{s}_SHIM") for s in ("BADSECTOR", "IMAGECAP"))
    if not all(s and Path(s).exists() for s in (shim, cap)):
        fail(f"place_kept_after_a_skip: a shim was not built or not passed ({shim!r}, {cap!r})")
        return
    one = (FIX / "cdda.bin").read_bytes()
    disc, starts, n = b"", [], 2352
    # Each track: where in the fixture it starts, its frames of music, of fade
    # and of silence. Of twelve layouts drawn at random this had the most
    # places that moved the next track, four of the 48 tried.
    for at, music, fade, quiet in ((237, 300, 20, 110), (70, 150, 40, 60),
                                   (173, 300, 20, 60), (171, 300, 40, 60)):
        starts.append(len(disc) // n)
        out = array.array("h", one[(at + music) * n:(at + music + fade) * n])
        for i, v in enumerate(out):
            out[i] = int(v * (len(out) - i) / len(out))
        disc += one[at * n:(at + music) * n] + out.tobytes() + bytes(quiet * n)
    tones = array.array("h")
    for period in (100, 147):
        for i in range(100 * n // 4):
            tones.extend([int(8000 * math.sin(2 * math.pi * i / period))] * 2)
    for name, at, data in (("kept4", starts, disc), ("kept1", [0], disc),
                           ("tones", [0], tones.tobytes())):
        (WORK / f"{name}.bin").write_bytes(data)
        (WORK / f"{name}.cue").write_text("\n".join(
            [f'FILE "{name}.bin" BINARY'] + [
                ln for i, s in enumerate(at) for ln in (
                    f"  TRACK {i + 1:02d} AUDIO",
                    "    INDEX 01 %02d:%02d:%02d" % (s // 4500, s // 75 % 60, s % 75))])
            + "\n", encoding="utf-8")

    cases = [("kept4", True, "3", bad, 1) for bad in (340, 382, 632, 1016, 1020, 1032, 1034)]
    cases += [("kept1", True, "3", bad, 1) for bad in (340, 632, 1014)]
    cases += [("kept1", False, p, bad, 1) for p, bad in (
        ("3", 329), ("3", 374), ("3", 632), ("3", 641), ("2", 356), ("2", 392))]
    cases += [("kept4", True, "2", 1016, 1), ("kept4", True, "2", 1034, 1),
              ("kept4", False, "3", 356, 1), ("kept4", False, "1", 356, 1),
              ("kept1", False, "1", 356, 1), ("kept4", True, "1", 356, 1),
              ("kept4", True, "1", 1034, 1), ("kept4", True, "1", 31, 1),
              ("kept4", True, "3", 700, 100), ("kept4", True, "1", -1, 0),
              ("kept4", True, "3", -1, 0), ("tones", False, "1", -1, 0)]

    def one_case(case):
        name, drive, level, bad, run = case
        tag = f"{name}_{'drive' if drive else 'image'}_p{level}_{bad}"
        out, count = WORK / f"out_{tag}", WORK / f"{tag}.failed"
        env = dict(os.environ, LD_PRELOAD=f"{shim}:{cap}", CRIP_BAD_PATH=f"{name}.bin",
                   CRIP_BAD_OUT=str(count),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
        if run:
            env.update(CRIP_BAD_SECTOR=str(bad), CRIP_BAD_RUN=str(run))
        if drive:
            env["CRIP_IMAGE_AS_DRIVE"] = "1"
        data = (WORK / f"{name}.bin").read_bytes()
        try:
            ec, text = crip("-d", WORK / f"{name}.cue", "-N", "-A", "-U", "-s", "0", "-P", level,
                            "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log", env=env)
        except subprocess.TimeoutExpired:
            return [f"{tag}: the rip did not end"]
        wrong = [] if ec == 1 or not run else [f"{tag}: exit {ec}, want 1"]
        said = dict(re.findall(r"^Track (\d) (read .*)$", text, re.M))
        ends = [*(starts if name == "kept4" else [0]), len(data) // n]
        for t, (lo, hi) in enumerate(zip(ends, ends[1:]), 1):
            files = [f for f in out.glob(f"*{t}.*") if f.suffix in (".pcm", ".raw")]
            got = files[0].read_bytes() if len(files) == 1 else b""
            if len(got) != (hi - lo) * n:
                wrong.append(f"{tag}: track {t} is {len(got)} bytes, not {(hi - lo) * n}")
                continue
            moved = [s for s in range(lo, hi) if not bad <= s < bad + run
                     and got[(s - lo) * n:(s - lo + 1) * n] != data[s * n:(s + 1) * n]]
            if moved and (not (drive and level == "1") or len(moved) > 60
                          or said.get(str(t)) != "read with errors."):
                wrong.append(f"{tag}: {len(moved)} good sectors of track {t} are not the disc's, "
                             f"from {moved[0]} on, and it is {said.get(str(t))!r}")
        filled = [int(x) for x in re.findall(
            r"^    Filled in:   \d+ frames? read without paranoia: \d+ used, unverified; "
            r"(\d+) not filled$", text, re.M)]
        if level != "1" and sum(filled) != run:
            wrong.append(f"{tag}: {filled} not filled, want {run} in all")
        failed = int(count.read_text(encoding="utf-8")) if count.exists() else 0
        if bool(failed) != bool(run):
            wrong.append(f"{tag}: the shim failed {failed} reads, so nothing was tested")
        # Measured here: 1,750 failed reads, and 2,620 in the build that asked
        # nine times for each frame it read alone
        if run > 1 and failed > 2100:
            wrong.append(f"{tag}: {failed} failed reads for {run} bad sectors")
        return wrong

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for wrong in pool.map(one_case, cases):
            for w in wrong:
                fail(f"place_kept_after_a_skip: {w}")


def sc_place_over_seeks_and_silences():
    """AUDIO IS WHERE THE DISC HAS IT, AND NO TRACK PAYS FOR THE ONE BEFORE.

    Found 2026-12-29 by the fourth reader of `.43`'s code, on images taken for
    a drive, in every build so far but for the noise. A seek empties what
    libcdio-paranoia has verified and keeps the blocks it read and the drift it
    learned, and in a silence beside a failed read it can lose its place and
    say nothing.

    - carried: one dead sector in the silence that ends track 2. Track 3, which
      has none, came out with frames of its music silent under `read with no
      error reported` (US-116).
    - moving: a drive whose reads move about. The program ended on a segfault
      at the start of a track or of a -Z read (US-117).
    - unsaid: refused reads near one silence, and a dead sector in the next. The
      audio from there to the end of the track, 205 frames of it, was that of
      another place, with no skip reported (US-118).
    - noise: a hundred bad sectors in a silence that come back as noise. One
      that paranoia let by had the rest taken on one read each, 61 frames of
      it (US-97), new in `.43` and in no release.
    - counted: under -Z, a sector that gave silence for its music once in each of
      two reads was taken for the disc's own and not counted (US-97).

    - reread: under -Z, a short track with a sector that reads differently each
      time. Two of its reads agreed, since the second was matched with the
      first's blocks and not with the disc. A drive's cache of 2,500 sectors is
      imitated, more than paranoia allows for, so each reads it anew just once.

    And found the same day by its fifth reader, in the fixes of those above and
    beside them:

    - early, off: a dead sector in a silence, on what is taken for a drive and on
      an image. 122 to 126 frames after it were those of 1,408 samples before,
      and 113 of 15 samples off: paranoia had reported its drift before the skip,
      or none.
    - after: one bad sector at the end of a silence, in a drive whose reads move
      about. The music after it had to come twice the same, never did, and was
      written as silence, up to 267 frames of it. New in `.43`.
    - within: bad sectors that come back as noise, from the fourth sector of a
      silence on. The noise was let by after one read each. New in `.43`.
    - rough: a scratch from the end of a silence into music. A frame that did come
      twice still did not end the silence, so each later one had to as well, and 13
      frames were lost for 2. New in `.43`.
    - spared: an image with nothing wrong, at -P 1. It ended at exit 1 with an
      error counted, for a frame that paranoia did not place and the image gave.

    And found by the same reader in the first cures of these, in no release:

    - scratch: 250 sectors refused at every other read. To take each skip after a
      failed read for a lost place cost 87,412 failed reads, for 1,520.
    - shifted: bad sectors in a silence that come back as one sound, begun
      somewhere else each time. It passed for a drive whose reads move about, and
      nine sectors of it got into the silence.
    - bars: one bar of music, repeated sample for sample, and one bad sector in it.
      The library matches one bar with another; `.42` has 151 sectors wrong.
    - edge: nothing wrong, at -P 1, taken for a drive. The library can lose its
      place 32 words before the end of a frame, and the track was called clean.

    And found in the last measurements of those cures, with no read refused:

    - ways: sectors at the end of a silence that read two ways, in turns, on what
      is taken for a drive and on an image. The 151 or 152 sectors after them were
      those of another place, and the image's track was called clean.
    - few: one such sector in a silence. It has one word of audio, and none in
      common with a silent frame. That may not tell, or the disc's silence is lost.
    - mutes, kept: four sectors of music, each silent at half its reads. `.42` has
      249 sectors out of place after one such four. Nor may a silent read tell
      where another gave paranoia's audio, or two that were right are lost.

    And by the fifth reader and our own measurements, in the comparison that cured
    those, in no release:

    - worn: six hundred sectors of music that come back with most of their words
      changed at one read in three. Compared with the last read alone they cost
      116,248 sectors read, for `.42`'s 6,773; with every read's words, none more.
    - far: a drive whose reads move by up to 800 samples. Each frame was asked for
      twice, with the drive's cache emptied between.
    - calm: nothing wrong, silences, and a drive whose reads move by up to 60. The
      last frame of a silence was doubted for its few words, for 1,203 sectors.
    - stretch: twelve sectors in a row that come back as one sound, begun elsewhere
      each time. They passed for a drive whose reads move about, and what follows
      them went in 4 samples off, or from another place, to the end of the disc.
    - edge2: one sector that reads two ways, on an image. A good one near it came
      with a part of another place's, under half of it.

    Each layout, in 16-bit words, and each die was found by trying many: the
    build before has every one wrong.
    """
    needs_preload_shim("place_over_seeks_and_silences")
    shim, cap = (os.environ.get(f"CYANRIP_{s}_SHIM") for s in ("BADSECTOR", "IMAGECAP"))
    if not all(s and Path(s).exists() for s in (shim, cap)):
        fail(f"place_over_seeks_and_silences: a shim was not built or not passed ({shim!r}, {cap!r})")
        return
    n, words = 2352, 1176
    die = random.Random(7)
    noise = array.array("H", die.randbytes(2100 * n))
    if sys.byteorder == "big":
        noise.byteswap()
    # No zero in it, no place like another, and a sign to each channel, or the
    # library takes it for audio with its bytes the other way round
    sound = array.array("h", ((x % 9000 + 1) * (1 if i & 1 else -1) for i, x in enumerate(noise)))
    if sys.byteorder == "big":
        sound.byteswap()
    sound = sound.tobytes()

    def disc(name, tracks, *lengths):
        """Music and silence by turns, music first"""
        data, at = b"", 0
        for i, k in enumerate(lengths):
            data += bytes(2 * k) if i & 1 else sound[2 * at:2 * (at + k)]
            at += k
        return image(name, tracks, data)

    def image(name, tracks, data):
        data += bytes(-len(data) % n)
        (WORK / f"{name}.bin").write_bytes(data)
        (WORK / f"{name}.cue").write_text(f'FILE "{name}.bin" BINARY\n' + "".join(
            f"  TRACK {i + 1:02d} AUDIO\n    INDEX 01 {t // 4500:02d}:{t // 75 % 60:02d}:{t % 75:02d}\n"
            for i, t in enumerate(tracks)), encoding="utf-8")
        return data, [*tracks, len(data) // n]

    discs = {
        "carried": disc("carried", [0, 1210, 1385], 1599819, 29829, 2740, 21695, 2255, 11761, 1038,
                        3717, 151122),
        "moving": disc("moving", [0, 500, 900], 470400, 12921, 55105, 13184, 11978, 12610, 118983,
                       26569, 924650),
        "unsaid": disc("unsaid", [0], 70496, 19146, 16853, 43734, 196691),
        "noise": disc("noise", [0], 300 * words, 300 * words, 1500 * words),
        "counted": disc("counted", [0], 300 * words),
        "reread": disc("reread", [0, 150, 1000], 2100 * words),
        "early": disc("early", [0, 1300], 1609866, 55303, 138269, 48766, 6915, 26850, 153792,
                      62667, 120212),
        "off": disc("off", [0, 1300], 1536034, 12728, 156782, 5072, 103314, 22108, 110869,
                    11933, 72112),
        "after": disc("after", [0], 280 * words, 50 * words, 270 * words),
        "within": disc("within", [0], 280 * words, 50 * words, 270 * words),
        "rough": disc("rough", [0], 60 * words, 40 * words + 500, 300 * words - 500),
        "spared": disc("spared", [0], 8568, 14477, 20533, 15343, 5835),
        "scratch": disc("scratch", [0], 1200 * words),
        "shifted": disc("shifted", [0], 280 * words, 50 * words, 270 * words),
        "bars": image("bars", [0], sound[:60 * n + 124] + sound[91728:145808] * 5 +
                      sound[1500 * n:1650 * n]),
        "edge": disc("edge", [0], 2435, 26940, 357, 1190, 33306, 28637, 1968, 25349, 214456),
        "ways": disc("ways", [0], 117035, 3487, 2819, 7060, 176400),
        "ways2": disc("ways2", [0], 96289, 6342, 2882, 18018, 176400),
        "ways_image": disc("ways_image", [0], 125701, 3069, 1908, 17811, 176400),
        "few": disc("few", [0], 89065, 4056, 4946, 6050, 176400),
        "mutes": disc("mutes", [0], 300 * words),
        "kept": disc("kept", [0], 300 * words),
        "worn": disc("worn", [0], 900 * words),
        "far": disc("far", [0], 900 * words),
        "calm": disc("calm", [0], 300 * words, 60 * words + 200, 300 * words, 40 * words - 300,
                     200 * words),
        "stretch": disc("stretch", [0], 58185, 21014, 23668, 24338, 88317, 10995, 120199),
        "stretch2": disc("stretch2", [0], 79758, 15819, 33166, 23044, 165219),
        "edge2": disc("edge2", [0], 107041, 4113, 4650, 17576, 176400),
    }
    many = {"BAD_SECTOR": 350, "BAD_RUN": 100, "FLIP_SECTOR": 350, "FLIP_SECTORS": 100,
            "FLIP_CYCLE": 200}
    cases = [("carried", {"BAD_SECTOR": x}, ("-l", "2,3")) for x in (1372, 1373, 1374)]
    cases += [("moving", {"READS_MOVE": m}, z) for m, z in
              ((30, ()), (40, ()), (30, ("-Z", "2", "-r", "3")), (40, ("-Z", "2", "-r", "3")))]
    cases += [("unsaid", {"BAD_SECTOR": x, "BAD_RUN": k, "BAD_GIVES": g, "BAD_ALSO": 105}, ())
              for x, k, g in ((58, 2, 7), (59, 1, 11), (59, 2, 7))]
    cases += [("noise", dict(many, BAD_CHANCE=90, BAD_SEED=21), ())]
    cases += [("counted", {"BAD_SECTOR": 100, "BAD_CHANCE": 96, "BAD_SEED": s, "MUTE_ONCE": 100,
                           "MUTE_ALWAYS": 1}, ("-Z", "2")) for s in (32, 50)]
    cases += [("reread", {"FLIP_SECTOR": 10, "FLIP_CYCLE": 200, "FLIP_CACHE": 2500},
               ("-l", "1", "-Z", "2", "-r", "4"))]
    cases += [("early", {"BAD_SECTOR": 1556, "BAD_CHANCE": 90, "BAD_ALSO": 1598, "BAD_SEED": s},
               ("-l", "2")) for s in (4, 9)]
    cases += [("off", {"BAD_SECTOR": 1427, "BAD_RUN": 7, "BAD_CHANCE": 60, "BAD_ALSO": 1310,
                       "BAD_SEED": 1}, ("-l", "2", "-P", level)) for level in ("2", "3")]
    cases += [("after", {"BAD_SECTOR": x, "READS_MOVE": m}, ()) for x, m in ((332, 60), (333, 30))]
    cases += [("within", {"BAD_SECTOR": 283, "BAD_RUN": 12, "BAD_CHANCE": 90, "BAD_SEED": s,
                          "FLIP_SECTOR": 283, "FLIP_SECTORS": 12, "FLIP_CYCLE": 200}, ())
              for s in (10, 12)]
    cases += [("rough", {"BAD_SECTOR": 98, "BAD_RUN": 30, "BAD_CHANCE": 85, "BAD_SEED": 21}, ())]
    cases += [("spared", {}, ("-P", "1")), ("edge", {}, ("-P", "1"))]
    cases += [("scratch", {"BAD_SECTOR": 100, "BAD_RUN": 250, "BAD_CHANCE": 50, "BAD_SEED": 0}, ())]
    cases += [("shifted", {"BAD_SECTOR": 284, "BAD_RUN": 12, "BAD_CHANCE": 90, "BAD_SEED": s,
                           "FLIP_SECTOR": 284, "FLIP_SECTORS": 12, "FLIP_CYCLE": 200,
                           "FLIP_SOUND": 1}, ()) for s in (2, 3)]
    cases += [("bars", {"BAD_SECTOR": 65}, ())]
    cases += [(name, {"FLIP_SECTOR": x, "FLIP_SECTORS": k, "FLIP_CYCLE": 2, "FLIP_RUN": run},
               ("-P", level, "-r", "5")) for name, x, k, run, level in
              (("ways", 101, 3, 2, "3"), ("ways2", 86, 3, 2, "2"), ("ways_image", 109, 1, 2, "3"),
               ("few", 77, 1, 1, "3"))]
    cases += [(name, {"MUTE_ONCE": x, "MUTE_RUN": 4, "MUTE_CHANCE": 50, "BAD_SEED": s}, ())
              for name, x, s in (("mutes", 47, 1007), ("kept", 72, 3032))]
    cases += [("worn", {"FLIP_SECTOR": 200, "FLIP_SECTORS": 600, "FLIP_CYCLE": 200,
                        "FLIP_WORN": 1}, ("-r", "5")), ("far", {"READS_MOVE": 800}, ()),
              ("calm", {"READS_MOVE": 60}, ())]
    cases += [(name, {"FLIP_SECTOR": x, "FLIP_SECTORS": 12, "FLIP_CYCLE": k, "FLIP_RUN": run,
                      "FLIP_CACHE": 1, "FLIP_SOUND": 1}, ("-r", "5")) for name, x, k, run in
              (("stretch", 185, 3, 1), ("stretch2", 123, 5, 2))]
    cases += [("edge2", {"FLIP_SECTOR": 94, "FLIP_CYCLE": 2, "FLIP_RUN": 2}, ("-r", "5"))]
    # Where no read is refused: the sectors that need not be the disc's, and how
    # many may be read
    own = {"ways": range(101, 104), "ways2": range(86, 89), "ways_image": range(109, 110),
           "few": (), "mutes": range(47, 51), "kept": (), "worn": range(200, 800), "far": (), "calm": range(900),
           "stretch": range(185, 197), "stretch2": range(123, 135), "edge2": range(94, 95)}
    most = {"worn": 8000, "far": 12000, "calm": 3600}

    def rip(case):
        name, more, extra = case
        out = Path(tempfile.mkdtemp(prefix=f"{name}_", dir=WORK))
        env = dict(os.environ, LD_PRELOAD=f"{shim}:{cap}", CRIP_IMAGE_AS_DRIVE="1",
                   CRIP_BAD_PATH=f"{name}.bin", CRIP_BAD_OUT=str(out / "failed"),
                   CRIP_READS_OUT=str(out / "reads"),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0",
                   **{f"CRIP_{k}": str(v) for k, v in more.items()})
        if name in ("off", "spared", "ways_image", "edge2"):
            del env["CRIP_IMAGE_AS_DRIVE"]
        ec, text = crip("-d", WORK / f"{name}.cue", "-N", "-A", "-U", "-s", "0", *extra,
                        "-o", "pcm", "-D", out / "rip", "-F", "{track}", "-L", "log", env=env)
        data, ends = discs[name]
        wrong, muted = {}, []
        for number, (a, z) in enumerate(zip(ends, ends[1:]), 1):
            files = [f for f in (out / "rip").glob(f"*{number}.*") if f.suffix in (".pcm", ".raw")]
            got = files[0].read_bytes() if len(files) == 1 else b""
            if len(got) == (z - a) * n:
                wrong[number] = [i for i in range(a, z)
                                 if got[(i - a) * n:(i - a + 1) * n] != data[i * n:(i + 1) * n]]
                muted += [i for i in wrong[number] if not any(got[(i - a) * n:(i - a + 1) * n])]
        failed = (out / "failed").read_text(encoding="utf-8") if (out / "failed").exists() else "0"
        reads = int((out / "reads").read_text(encoding="utf-8")) if (out / "reads").exists() else 0
        return ec, text, wrong, muted, int(failed), reads

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = list(zip(cases, pool.map(rip, cases)))
    for (name, more, extra), (ec, text, wrong, muted, failed, reads) in got:
        what = f"place_over_seeks_and_silences: {name} {more} {extra}: exit {ec}"
        if name == "moving":
            if ec not in (0, 1) or len(wrong) != 3 or "\nRip completed:  yes" not in text:
                fail(f"{what}: {len(wrong)} whole tracks of 3: {text[-300:]}")
            continue
        if name == "reread":
            if "Done; (repeat limit of 4 reads reached; at most 1 read agreed)" not in text:
                fail(f"{what}: {re.findall(r'(?m)^(?:Done;|Repeating).*', text)}, and no two "
                     "reads of the disc were alike")
            continue
        if name == "spared":
            if ec or wrong != {1: []} or "Filled in:   1 frame read" not in text:
                fail(f"{what}: {wrong} on an image with nothing wrong: {text[-300:]}")
            continue
        if name == "edge":
            if wrong != {1: []}:
                fail(f"{what}: {wrong} on a disc with nothing wrong")
            continue
        if name in own:
            off = [i for i in wrong.get(1, [0]) if i not in own[name]]
            if ec != 1 or failed or off:
                fail(f"{what}: {len(off)} sectors from {off[:1]} on are not the disc's: {text[-300:]}")
            if not reads or reads > most.get(name, reads):
                fail(f"{what}: {reads} sectors read, for {most.get(name)} at most")
            continue
        if ec != 1 or not failed or not wrong:
            fail(f"{what}: {failed} reads failed, tracks {sorted(wrong)}: {text[-300:]}")
        elif name == "carried" and (wrong != {2: [], 3: []} and wrong != {2: [more["BAD_SECTOR"]], 3: []}
                                    or "Track 3 read with no error reported." not in text):
            fail(f"{what}: sectors that are not the disc's: {wrong}")
        elif name == "unsaid" and wrong[1]:
            fail(f"{what}: {len(wrong[1])} sectors from {wrong[1][0]} on are not the disc's")
        elif name in ("early", "off") and [i for i in wrong[2] if name == "early" or not 1427 <= i < 1434]:
            fail(f"{what}: {len(wrong[2])} sectors from {wrong[2][0]} on are not the disc's")
        elif name == "after" and [i for i in muted if i != more["BAD_SECTOR"]]:
            fail(f"{what}: {len(muted)} sectors of music are silent, for one bad one")
        elif name in ("within", "shifted") and wrong[1]:
            fail(f"{what}: {len(wrong[1])} sectors of a silence are noise")
        elif name == "scratch" and (failed > 5000 or wrong[1] != muted or len(muted) > 6):
            fail(f"{what}: {failed} reads failed, {len(wrong[1])} sectors of 250 are wrong")
        elif name == "bars" and wrong[1] != [65]:
            fail(f"{what}: sectors that are not the disc's: {len(wrong[1])} from {wrong[1][:1]}")
        elif name == "rough" and (len(muted) > 6 or wrong[1] != muted):
            fail(f"{what}: {len(muted)} of 30 bad sectors are silent, {len(wrong[1])} wrong")
        elif name == "noise" and len(wrong[1]) > 2:
            fail(f"{what}: {len(wrong[1])} sectors of a silence are noise")
        elif name == "counted" and wrong[1] and not re.search(
                r"(?m)^    Filled in:   \d+ .*; [1-9]\d* not filled$", text):
            fail(f"{what}: sector {wrong[1]} is not the disc's, and no line says so")


def sc_silence_a_read_gave():
    """SILENCE THAT A READ GAVE STAYS, AND SOUND THAT NONE DID COMES BACK.

    Found 2026-12-29 by the second reader of `.43`'s code, all three in the
    repairs of that morning and none released. Where the drive fails a read,
    libcdio-paranoia may take the place for silence with no skip, so a frame
    with zeros there is read once more by itself (US-97, US-113). It was read
    so whatever its zeros were:

    - noise: a bad sector in a silence that comes back as noise when it comes
      back at all. One such read replaced silence that was right. A drive gives
      what its cache holds again, so there two reads agree on the noise unless
      as much as the cache holds is read between them. And with a dead sector
      earlier in the track, which had one read do for the rest of it.
    - one_zero: music with single silent samples among it, at the edge of a
      scratch, whose sectors read at one try in twelve. paranoia had them
      right, and each frame that this one read did not get was `not filled`.
    - beside_dead: a sector that never reads and twelve after it that read at
      one try in four. After the first, each was asked for once and not nine
      times, so up to ten that read came out silent.

    And what the read is for still holds, in `sound`: three sectors of music
    between two silences, the middle one dead. The two that read come back,
    also where the drive gives silence for one of them once, which the third
    reader found taken for the disc's: it is the disc's once two reads gave it.
    """
    needs_preload_shim("silence_a_read_gave")
    shim, cap = (os.environ.get(f"CYANRIP_{s}_SHIM") for s in ("BADSECTOR", "IMAGECAP"))
    if not all(s and Path(s).exists() for s in (shim, cap)):
        fail(f"silence_a_read_gave: a shim was not built or not passed ({shim!r}, {cap!r})")
        return
    one, n = (FIX / "cdda.bin").read_bytes(), 2352
    sound = bytearray(one)
    sound[280 * n:330 * n] = bytes(50 * n)
    silence = bytearray(sound)
    # Three times as long, so that it holds as much as a drive's cache does
    cached = sound + one * 2
    sound[300 * n:303 * n] = one[300 * n:303 * n]
    dotted = bytearray(one)
    for at in range(290 * n, 320 * n, 400):
        dotted[at:at + 2] = bytes(2)
    for name, data in (("noise", silence), ("cached", cached), ("sound", sound), ("one_zero", dotted),
                       ("beside_dead", one)):
        (WORK / f"{name}.bin").write_bytes(data)
        (WORK / f"{name}.cue").write_text(
            f'FILE "{name}.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n',
            encoding="utf-8")

    def rip(case):
        name, at, more, extra = case
        out = Path(tempfile.mkdtemp(prefix=f"{name}_", dir=WORK))
        env = dict(os.environ, LD_PRELOAD=f"{shim}:{cap}", CRIP_BAD_PATH=f"{name}.bin",
                   CRIP_BAD_SECTOR=str(at), CRIP_BAD_OUT=str(out / "failed"),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0",
                   **{f"CRIP_{k}": str(v) for k, v in more.items()})
        ec, text = crip("-d", WORK / f"{name}.cue", "-N", "-A", "-U", "-s", "0", *extra,
                        "-o", "pcm", "-D", out / "rip", "-F", "{track}", "-L", "log", env=env)
        files = [f for f in (out / "rip").glob("*1.*") if f.suffix in (".pcm", ".raw")]
        got = files[0].read_bytes() if len(files) == 1 else b""
        want = (WORK / f"{name}.bin").read_bytes()
        wrong = [i for i in range(len(want) // n) if got[i * n:(i + 1) * n] != want[i * n:(i + 1) * n]]
        filled = re.findall(r"^    Filled in:   \d+ .*: (\d+) used, unverified; (\d+) not filled$",
                            text, re.M)
        failed = (out / "failed").read_text(encoding="utf-8") if (out / "failed").exists() else "0"
        return (f"{name} at {at} {more} {extra}: exit {ec}", len(got) == len(want), wrong,
                tuple(map(int, filled[0])) if filled else None, int(failed))

    drive = {"IMAGE_AS_DRIVE": "1"}
    cases = [("noise", 305, dict(more, BAD_GIVES=g, FLIP_SECTOR=305, FLIP_CYCLE=200), ())
             for g in range(3, 13) for more in (drive, {})]
    cases += [("noise", 305, dict(drive, BAD_ALONE=1, BAD_ALSO=a, FLIP_SECTOR=305, FLIP_CYCLE=200), ())
              for a in (100, 200, 270)]
    cases += [("cached", 305, dict(drive, BAD_GIVES=g, FLIP_SECTOR=305, FLIP_CYCLE=200,
                                   FLIP_CACHE=1200), ()) for g in range(7, 13)]
    cases += [("one_zero", at, dict(drive, BAD_GIVES=g), extra)
              for g in (10, 11, 12, 13) for at in (300, 311) for extra in ((), ("-P", "2"))]
    cases += [("beside_dead", 300, dict(drive, BAD_GIVES=g, BAD_RUN=13, BAD_DEAD=1), ())
              for g in (3, 4, 5)]
    cases += [("sound", 301, more, extra)
              for more in (drive, {}) for extra in ((), ("-P", "2"), ("-Z", "2"))]
    # Not 302 for a drive: no longer read gets it there, so its first read is the
    # one by itself, and silence is all that any read gave
    cases += [("sound", 301, dict(more, MUTE_ONCE=m), ())
              for more, m in ((drive, 300), ({}, 300), ({}, 302))]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = list(zip(cases, pool.map(rip, cases)))
    for (name, at, more, _), (what, whole, wrong, filled, failed) in got:
        if not whole or not failed:
            fail(f"silence_a_read_gave: {what}: whole length {whole}, {failed} reads failed")
        elif name in ("noise", "cached", "one_zero") and wrong != [
                more[k] for k in ("BAD_ALSO",) if k in more]:
            fail(f"silence_a_read_gave: {what}: sectors {wrong[:6]} are not the disc's")
        elif name in ("sound", "beside_dead") and wrong != [at]:
            fail(f"silence_a_read_gave: {what}: sectors {wrong[:12]} are not the disc's, "
                 f"and {at} alone never read")
        elif name == "one_zero" and filled:
            fail(f"silence_a_read_gave: {what}: the audio is the disc's, and Filled in: {filled}")
        elif name == "sound" and (not filled or filled[1] != 1):
            fail(f"silence_a_read_gave: {what}: Filled in: {filled}, want 1 not filled")


def sc_stop_within_a_frame():
    """A STOP ENDS THE READ OF A FRAME THAT WILL NOT VERIFY, NOT THE NEXT ONE.

    US-115, found 2026-12-29 by the second reader of `.43`'s code. The rip loop
    looks for a stop between frames, and libcdio-paranoia retries the frame in
    hand. Where a sector reads, and differently each time, that is minutes: on
    a disc image a rip ended 280 seconds after its SIGTERM, on every build
    before. So a sector is varied at each read of it, with reads slow enough
    that its frame alone takes some 20 seconds; the stop comes once it has
    been read a few times; and the rip has to end without reading it again
    and again. By SIGTERM, plain and under -Z; and by --stop-track-file, which
    ends the track the same way and the run goes on to its end.
    """
    needs_preload_shim("stop_within_a_frame")
    shim, cap = (os.environ.get(f"CYANRIP_{s}_SHIM") for s in ("BADSECTOR", "IMAGECAP"))
    if not all(s and Path(s).exists() for s in (shim, cap)):
        fail(f"stop_within_a_frame: a shim was not built or not passed ({shim!r}, {cap!r})")
        return

    def stop(case):
        name, extra, by_file = case
        out = WORK / f"midframe_{name}"
        out.mkdir()
        # Paranoia's read to empty a drive's cache is of sector 1,200, so the
        # disc has to have one
        (out / "midframe.bin").write_bytes((FIX / "cdda.bin").read_bytes() * 3)
        (out / "midframe.cue").write_text(
            'FILE "midframe.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n',
            encoding="utf-8")
        env = dict(os.environ, LD_PRELOAD=f"{shim}:{cap}", CRIP_BAD_PATH="midframe.bin",
                   CRIP_IMAGE_AS_DRIVE="1", CRIP_FLIP_SECTOR="2", CRIP_FLIP_CYCLE="200",
                   CRIP_READ_DELAY_US="3000", CRIP_FLIP_OUT=str(out / "varied"),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
        args = [CRIP, "-d", out / "midframe.cue", "-N", "-A", "-U", "-s", "0", "-o", "pcm",
                "-D", out / "rip", "-F", "{track}", "-L", "log", *extra]
        if by_file:
            args += ["--stop-track-file", out / "stop"]
        with open(out / "text", "wb") as text:
            p = subprocess.Popen([*map(str, args)], stdout=text, stderr=subprocess.STDOUT, env=env)
            try:
                time.sleep(6)
                early = p.poll()
                if by_file:
                    (out / "stop").write_text("1\n", encoding="utf-8")
                else:
                    p.send_signal(signal.SIGTERM)
                asked = time.monotonic()
                ec = p.wait(timeout=45)
                took = time.monotonic() - asked
            except subprocess.TimeoutExpired:
                return [f"{name}: the rip did not end"]
            finally:
                p.kill()
                p.wait()
        said = (out / "text").read_text(encoding="utf-8", errors="replace")
        varied = int((out / "varied").read_text(encoding="utf-8")) if (out / "varied").exists() else 0
        wrong = []
        if early is not None or varied < 2:
            return [f"{name}: ended before the stop ({early}) or sector 2 was read {varied} times, "
                    "so nothing was tested"]
        # A block is 1,200 sectors at most and two seconds here, and a frame that
        # is read on takes eleven more. How long it took is the load's as well.
        if varied > 6:
            wrong.append(f"{name}: the frame was read on after the stop: its sector {varied} times, "
                         f"{took:.0f} s")
        errors = re.findall(r"^Ripping errors: (\d+)", said, re.M)
        if errors != ["0"]:
            wrong.append(f"{name}: Ripping errors: {errors}, and a stop is none")
        if by_file:
            if ec or ("\nTrack 1 not read whole: stopped on request before a whole read "
                           "finished\n") not in said or "Rip completed:  yes" not in said:
                wrong.append(f"{name}: exit {ec}, and the track is not said stopped: "
                             f"{re.findall(r'^(?:Track 1|Rip completed).*', said, re.M)}")
        elif ec != 143 or "Rip completed:  no (interrupted by SIGTERM" not in said:
            wrong.append(f"{name}: exit {ec}: {re.findall(r'^Rip completed.*', said, re.M)}")
        return wrong

    # And a stop between the two reads that a frame between two silences takes,
    # raised by the shim as the first returns: the frame is not one the drive
    # did not give, which the record said until the third reader found it.
    one = (FIX / "cdda.bin").read_bytes()
    data = bytearray(one * 3)
    data[280 * 2352:300 * 2352] = bytes(20 * 2352)
    data[303 * 2352:330 * 2352] = bytes(27 * 2352)
    out = WORK / "midframe_fill"
    out.mkdir()
    (out / "midframe.bin").write_bytes(data)
    (out / "midframe.cue").write_text(
        'FILE "midframe.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n', encoding="utf-8")
    env = dict(os.environ, LD_PRELOAD=f"{shim}:{cap}", CRIP_BAD_PATH="midframe.bin",
               CRIP_IMAGE_AS_DRIVE="1", CRIP_BAD_SECTOR="301", CRIP_TERM_ALONE="300",
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
    ec, said = crip("-d", out / "midframe.cue", "-N", "-A", "-U", "-s", "0", "-o", "pcm",
                    "-D", out / "rip", "-F", "{track}", "-L", "log",
                    "--diagnostics", out / "record.json", env=env)
    track = json.loads((out / "record.json").read_text(encoding="utf-8"))["rip"]["track_state"][0]
    if ec != 143:
        fail(f"stop_within_a_frame: fill: exit {ec}: {said[-300:]}")
    if track["filled_in_frames"] != {"frames": 0, "not_filled": 0}:
        fail(f"stop_within_a_frame: fill: the record has {track['filled_in_frames']}")

    cases = [("plain", (), False), ("p2", ("-P", "2"), False), ("z", ("-Z", "2"), False),
             ("file", (), True)]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for wrong in pool.map(stop, cases):
            for w in wrong:
                fail(f"stop_within_a_frame: {w}")


def sc_offset_search_lost_disc():
    """-f STOPS WHERE A RIP DOES WHEN THE DISC IS GONE, AND CLAIMS NO OFFSET.

    US-95, 2026-12-28. The search reads through the code a rip reads through
    and asked neither of a rip's two questions, so with the disc gone it read
    on. Track 1 answers, and every read from track 2's on fails, as when the
    tray opens (CRIP_DISC_GONE): on a drive's sense for no disc; and on a
    media change, or a change query that fails, from tests/imagecap.c. Each
    ends in exit 74 on the line a rip gives, with few reads made, no `Drive
    offset of` line though track 1 had suggested one, and `stopped` in the
    record. The disc and its entry are sc_offset_search()'s.
    """
    needs_preload_shim("offset_search_lost_disc")
    shims = [os.environ.get(f"CYANRIP_{s}_SHIM") for s in ("FAKEAR", "BADSECTOR", "IMAGECAP")]
    if not all(s and Path(s).exists() for s in shims):
        fail(f"offset_search_lost_disc: a shim was not built or not passed ({shims!r})")
        return
    one = (FIX / "cdda.bin").read_bytes()
    n = len(one) // 2352
    (WORK / "lost.bin").write_bytes(one * 3)
    (WORK / "lost.cue").write_text("\n".join(
        ['FILE "lost.bin" BINARY'] + [
            ln for i in range(3) for ln in (
                f"  TRACK {i + 1:02d} AUDIO",
                "    INDEX 01 %02d:%02d:%02d" % (n * i // 4500, n * i // 75 % 60, n * i % 75))])
        + "\n", encoding="utf-8")
    urls, body = WORK / "lost.urls", WORK / "lost.dbar"
    base = dict(os.environ, LD_PRELOAD=shims[0], CRIP_FAKEAR_URL=str(urls),
                ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
    _, text = crip("-d", WORK / "lost.cue", "-N", "-U", "-s", "0", "-o", "wav",
                   "-D", WORK / "out_lost", "-L", "log", env=base)
    crcs = re.findall(r"^\s*AccurateRip 450:\s+([0-9A-F]{8})\s*$", text, re.M)
    ids = re.findall(r"dBAR-(\d{3})-([0-9a-f]{8})-([0-9a-f]{8})-([0-9a-f]{8})\.bin",
                     urls.read_text(encoding="utf-8") if urls.exists() else "")
    if len(crcs) != 3 or not ids:
        fail(f"offset_search_lost_disc: no entry to search with: {crcs}, {ids}")
        return
    count, id1, id2, cddb = ids[0]
    body.write_bytes(bytes([int(count)])
                     + struct.pack("<III", int(id1, 16), int(id2, 16), int(cddb, 16))
                     + b"".join(bytes([5]) + struct.pack("<II", 0x11111111, int(c, 16))
                                for c in crcs))
    gone = {"CRIP_BAD_PATH": "lost.bin", "CRIP_BAD_SECTOR": str(n + 450), "CRIP_DISC_GONE": "1"}
    # The change is asked about once a second at most, which an image outruns
    slow = {"CRIP_BAD_PATH": "lost.bin", "CRIP_READ_DELAY_US": "20000"}
    for name, more, line in (
            ("no_disc", dict(gone, CRIP_BAD_SENSE="700002000000000a000000003a0200000000"),
             "Drive answered a read with no disc present (sense key 2h, ASC 3Ah, "
             "ASCQ 02h, tray open), stopping!"),
            ("changed", dict(slow, CRIP_MEDIA_CHANGED="1"), "Drive media changed, stopping!"),
            ("query", dict(slow, CRIP_MEDIA_CHANGED="-1"),
             "Drive media change query failed (libcdio error -1): the drive stopped answering, "
             "so nothing more is read; stopping!")):
        if name == "no_disc" and not sys.platform.startswith("linux"):
            continue
        failed, rec = WORK / f"lost_{name}.failed", WORK / f"lost_{name}.json"
        env = dict(base, LD_PRELOAD=":".join(shims), CRIP_FAKEAR_BODY=str(body),
                   CRIP_BAD_OUT=str(failed), **more)
        try:
            ec, text = crip("-d", WORK / "lost.cue", "-f", "--diagnostics", rec, env=env)
        except subprocess.TimeoutExpired:
            fail(f"offset_search_lost_disc: {name}: the search did not end")
            continue
        lines = text.splitlines()
        if ec != 74 or lines.count(line) != 1:
            fail(f"offset_search_lost_disc: {name}: exit {ec}, want 74 and {line!r}; got "
                 f"{[ln for ln in lines if 'topping' in ln or 'ffset' in ln][:5]}")
        if any(ln.startswith("Drive offset of") for ln in lines):
            fail(f"offset_search_lost_disc: {name}: an offset is claimed as found")
        n_failed = int(failed.read_text(encoding="utf-8")) if failed.exists() else -1
        if name == "no_disc" and not 1 <= n_failed <= 50:
            fail(f"offset_search_lost_disc: {name}: {n_failed} reads refused")
        said = json.loads(rec.read_text(encoding="utf-8"))["offset_search"]
        if said != {"result": "stopped", "offset_samples": None, "confidence": None}:
            fail(f"offset_search_lost_disc: {name}: the record says {said}")


def three_tracks(name, *extra, want=0, env=None, kill_in=None, sig=signal.SIGKILL, act=None,
                 umask=-1):
    """Rip a disc of three tracks, each cdda.bin's audio, to FLAC and to MP4,
    whose index is at its end, with ReplayGain on; (exit, text, folder).
    `kill_in` sends `sig` once that track's progress is at half or more, or
    calls `act` then with the folder, and the rip goes on."""
    one = (FIX / "cdda.bin").read_bytes()
    n = len(one) // 2352
    disc = WORK / f"{name}.bin"
    disc.write_bytes(one * 3)
    (WORK / f"{name}.cue").write_text("\n".join(
        [f'FILE "{disc.name}" BINARY'] + [
            ln for i in range(3) for ln in (
                f"  TRACK {i + 1:02d} AUDIO",
                "    INDEX 01 %02d:%02d:%02d" % (n * i // 4500, n * i // 75 % 60, n * i % 75))])
        + "\n", encoding="utf-8")
    out, said = WORK / f"out_{name}", WORK / f"{name}.txt"
    env = dict(env or os.environ)
    env["ASAN_OPTIONS"] = env.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"
    with open(said, "wb") as f:
        p = subprocess.Popen(
            [CRIP, "-d", WORK / f"{name}.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
             "-o", "flac,alac_mp4", "-D", out / "{format}", "-F", "{track}", "-L", "log",
             *map(str, extra)], stdout=f, stderr=subprocess.STDOUT, env=env, umask=umask)
        end = time.monotonic() + 60
        while p.poll() is None and time.monotonic() < end:
            if kill_in and any(int(m) >= 50 for m in re.findall(
                    rb"track %d, progress - (\d+)\." % kill_in, said.read_bytes())):
                if not act:
                    p.send_signal(sig)
                    break
                act(out)
                kill_in = None
            time.sleep(0.01)
        if p.poll() is None and not kill_in:
            p.kill()
            fail(f"{name}: the rip did not end")
        ec = p.wait()
    text = said.read_text(encoding="utf-8", errors="replace")
    if ec != want:
        fail(f"{name}: exit {ec}, want {want}: {text[-600:]}")
    return ec, text, out


def three_files(name, out):
    """Each of three_tracks()'s files: `final`, `early` or what is wrong. A
    whole one's audio is cdda.bin's; an early one has its track's gain and
    not the album's. An MP4 of FFmpeg's holds neither, so one is `whole`."""
    want = hashlib.md5((FIX / "cdda.bin").read_bytes()).hexdigest()
    states = {}
    for path in (out / f"{fmt}/{i}.{ext}" for i in (1, 2, 3)
                 for fmt, ext in (("FLAC", "flac"), ("ALAC", "mp4"))):
        key = f"{path.parent.name}/{path.name}"
        if not path.exists():
            states[key] = "absent"
            continue
        r = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-map", "0:a", "-f",
                            "s16le", "-"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=60)
        if r.returncode or r.stderr or hashlib.md5(r.stdout).hexdigest() != want:
            states[key] = f"not whole, {path.stat().st_size} bytes"
            continue
        r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format_tags",
                            "-of", "flat", path], stdout=subprocess.PIPE, timeout=60)
        has = r.stdout.decode(errors="replace").upper()
        states[key] = ("whole" if path.suffix == ".mp4" else
                       "no track gain" if "REPLAYGAIN_TRACK_GAIN" not in has else
                       "final" if "REPLAYGAIN_ALBUM_GAIN" in has else "early")
    return states


def sc_killed_rip_keeps_tracks():
    """A RIP KILLED IN ITS LAST TRACK KEEPS EVERY TRACK BEFORE IT.

    US-102, 2026-12-28; Platterpus's round 48 lap 8 S12 (1) and (4). With
    ReplayGain on, the default, no file was written until the last track had
    been read, so SIGKILL, which nothing can catch and which their *Force
    stop* is, left every file empty. Each is now written as its track ends,
    and is whole while the next is read, with its track's tags and without
    the album's. The disc is slowed, so the kill lands well inside track 3.
    -K, which adds nothing at the end, kept them before and still does.
    """
    needs_preload_shim("killed_rip_keeps_tracks")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail("killed_rip_keeps_tracks: the badsector shim was not built or not passed")
        return

    def one(name, extra):
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH=f"{name}.bin",
                   CRIP_READ_DELAY_US="2500")
        _, text, out = three_tracks(name, *extra, want=-signal.SIGKILL, env=env, kill_in=3)
        got = three_files(name, out)
        early = "no track gain" if "-K" in extra else "early"
        want = {f"{d}/{i}.{e}": (early if e == "flac" else "whole")
                for i in (1, 2) for d, e in (("FLAC", "flac"), ("ALAC", "mp4"))}
        if {k: v for k, v in got.items() if k in want} != want:
            fail(f"killed_rip_keeps_tracks: {name}: tracks 1 and 2 are {got}")
        if any(got[k] in ("early", "final", "whole") for k in got if k not in want):
            fail(f"killed_rip_keeps_tracks: {name}: track 3 is whole, so the kill "
                 f"did not land in it: {got}")
        if "Rip completed:" in text or list(out.rglob("*.part")):
            fail(f"killed_rip_keeps_tracks: {name}: a closing block, or a file left "
                 f"half written: {list(out.rglob('*.part'))}")

    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        list(ex.map(one, ("killed", "killed_k", "killed_z"), ((), ("-K",), ("-Z", "1"))))


def sc_killed_last_step_keeps_tracks():
    """A KILL OR A FAILURE IN THE STEP THAT ADDS THE FINAL TAGS LOSES NO FILE.

    US-102; Platterpus's round 48 lap 8 S12 (2) and (4). tests/laststep.c kills
    the run at an early and a later one of the step's writes, syncs and
    renames, and makes the last track's own file slow to write, which the step
    has to wait for. Each file is then whole, with the final tags or without, and
    a rip over what is left ends with every file final and nothing beside
    them. Where the step fails instead, as on a full disk, the file keeps its
    first form, the rip exits 1, and the log says which file, that it is
    whole, and how many have the tags.
    """
    needs_preload_shim("killed_last_step_keeps_tracks")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("killed_last_step_keeps_tracks: the laststep shim was not built or not passed")
        return

    def killed(call, nth):
        name = f"last_{call}{nth}"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_LAST_CALL=call,
                   CRIP_LAST_NTH=str(nth), CRIP_LAST_DO="kill", CRIP_LAST_SLOW="/3.mp4")
        _, text, out = three_tracks(name, want=-signal.SIGKILL, env=env)
        got = three_files(name, out)
        if set(got.values()) - {"early", "final", "whole"}:
            fail(f"killed_last_step_keeps_tracks: {name}: {got}")
        if list(got.values()).count("early") < (3 if nth == 1 else 1):
            fail(f"killed_last_step_keeps_tracks: {name}: not killed in the step: {got}")
        if len(list(out.rglob("*.part"))) != 1:
            fail(f"killed_last_step_keeps_tracks: {name}: the kill left "
                 f"{len(list(out.rglob('*.part')))} files beside the tracks, want 1")
        # The next rip clears what the kill left, once it is ten minutes old: a
        # newer one may be a rip's that is still writing it.
        if name in ("last_write5", "last_rename3"):
            left = list(out.rglob("*.part"))
            old = name == "last_write5"
            for p in left if old else ():
                os.utime(p, (time.time() - 700,) * 2)
            _, _, out = three_tracks(name, "--overwrite-existing")
            got = three_files(name, out)
            if (set(got.values()) != {"final", "whole"}
                    or list(out.rglob("*.part")) != ([] if old else left)):
                fail(f"killed_last_step_keeps_tracks: {name}, ripped again: {got}, "
                     f"{list(out.rglob('*.part'))}")

    def full(call):
        name = f"full_{call}"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_LAST_CALL=call, CRIP_LAST_NTH="1",
                   CRIP_LAST_DO="fail")
        _, text, out = three_tracks(name, want=1, env=env)
        got = three_files(name, out)
        said = re.findall(r"^Unable to write (.+) again with its final tags: No space left on "
                          r"device; it is whole without them$", text, re.M)
        want = {k: "whole" if k.endswith(".mp4") else
                "early" if said and said[0].endswith(k) else "final" for k in got}
        if got != want or len(said) != 1:
            fail(f"killed_last_step_keeps_tracks: {name}: {got}; the log names {said}")
        for line in ("Ripping errors: 1 (1 final tag write failed)",
                     "Encoder errors: none; 3 tracks encoded",
                     "Final tags:     given to 2 of 3 files (3 more cannot hold them)"):
            if line not in text.splitlines():
                fail(f"killed_last_step_keeps_tracks: {name}: no {line!r}")
        if list(out.rglob("*.part")) or "not written whole" in text:
            fail(f"killed_last_step_keeps_tracks: {name}: a half file is left or named")

    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda c: killed(*c), (("write", 1), ("write", 5), ("fsync", 1),
                                           ("fsync", 3), ("rename", 1), ("rename", 3))))
        list(ex.map(full, ("write", "fsync", "rename")))


def sc_two_rips_one_folder():
    """TWO RIPS INTO ONE FOLDER KEEP THEIR OWN TRACKS.

    Found 2026-12-28 by a second reader of `.42`, before it was published: the
    step at the end wrote every track's file under a name made of the track's
    number alone, so an album's two discs, ripped at once on two drives into
    the one folder the default naming gives them, wrote and renamed each
    other's. Disc 2's track 2 held disc 1's audio in a rip that exited 0 with
    `Final tags:     given to 4 of 4 files`. Two images whose audio differs go
    here, each write of that step slowed so that the two overlap, and each
    file has to hold its own disc's audio and number.
    """
    needs_preload_shim("two_rips_one_folder")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("two_rips_one_folder: the laststep shim was not built or not passed")
        return
    one = (FIX / "cdda.bin").read_bytes()
    n = len(one) // 2352
    audio = {1: one, 2: one[2352 * 100:] + one[:2352 * 100]}
    out = WORK / "out_two_rips"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_LAST_SLOW=".part",
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
    runs = []
    for d in audio:
        (WORK / f"two_{d}.bin").write_bytes(audio[d] * 3)
        (WORK / f"two_{d}.cue").write_text(f'FILE "two_{d}.bin" BINARY\n' + "".join(
            "  TRACK %02d AUDIO\n    INDEX 01 %02d:%02d:%02d\n"
            % (i + 1, n * i // 4500, n * i // 75 % 60, n * i % 75) for i in range(3)),
            encoding="utf-8")
        runs.append(subprocess.Popen(
            [CRIP, "-d", WORK / f"two_{d}.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-o", "flac",
             "-a", "album=Album", "-c", f"{d}/2", "-D", out, "-F", "{disc}.{track}", "-L", f"log{d}",
             "-M", f"sheet{d}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env))
    for d, p in zip(audio, runs):
        text = p.communicate(timeout=100)[0].decode("utf-8", "replace")
        if p.returncode or "Final tags:     given to 3 of 3 files" not in text:
            fail(f"two_rips_one_folder: disc {d}: exit {p.returncode}: {text[-700:]}")
        for i in (1, 2, 3):
            path = out / f"{d}.{i}.flac"
            if not path.exists():
                fail(f"two_rips_one_folder: {path.name} is not there")
                continue
            got = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-map", "0:a", "-f", "s16le", "-"],
                                 stdout=subprocess.PIPE, timeout=60).stdout
            tags = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format_tags", "-of", "flat",
                                   path], stdout=subprocess.PIPE, timeout=60).stdout.decode().upper()
            whose = [k for k, a in audio.items() if a == got]
            if whose != [d] or f'DISC="{d}' not in tags or "REPLAYGAIN_ALBUM_GAIN" not in tags:
                fail(f"two_rips_one_folder: {path.name} holds the audio of disc {whose}: {tags[:300]}")
    if list(out.rglob("*.part")):
        fail(f"two_rips_one_folder: left {list(out.rglob('*.part'))}")


def sc_final_step_replaces_alike():
    """A FILE WRITTEN OVER IS THE ONE THAT WAS THERE, OWNER AND MODE ALIKE.

    Found 2026-12-28 by a second reader of `.42`. The step at the end puts a
    new file in the old one's place, where every build before wrote into the
    old one: so with --overwrite-existing a file of mode 600 came out 644, and
    another person's came out root's. And a folder that takes no new file, its
    own files being writable, failed the step where it had passed. The new
    file has the old one's owner and mode, and where it cannot be made, or not
    alike, the old one is written over in place.
    """
    name = "alike"
    three_tracks(name)
    out = WORK / f"out_{name}"
    files = sorted(out.rglob("*.flac")) + sorted(out.rglob("*.mp4"))
    if len(files) != 6:
        fail(f"final_step_replaces_alike: {len(files)} files to write over, want 6")
    for p in files:
        os.chmod(p, 0o600)
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            os.chown(p, 65534, 65534)
    was = {p: (p.stat().st_mode, p.stat().st_uid, p.stat().st_gid) for p in files}
    _, text, _ = three_tracks(name, "--overwrite-existing")
    now = {p: (p.stat().st_mode, p.stat().st_uid, p.stat().st_gid) for p in files}
    got = three_files(name, out)
    if now != was or set(got.values()) != {"final", "whole"}:
        fail(f"final_step_replaces_alike: {now}, were {was}; {got}")

    needs_preload_shim("final_step_replaces_alike")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("final_step_replaces_alike: the laststep shim was not built or not passed")
        return
    inode = {p: p.stat().st_ino for p in files}
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_LAST_CALL="open", CRIP_LAST_NTH="2",
               CRIP_LAST_DO="fail", CRIP_LAST_ERRNO=str(errno.EACCES))
    _, text, _ = three_tracks(name, "--overwrite-existing", env=env)
    got = three_files(name, out)
    kept = [p for p in files if p.suffix == ".flac" and p.stat().st_ino == inode[p]]
    if (set(got.values()) != {"final", "whole"} or len(kept) != 1
            or "Final tags:     given to 3 of 3 files (3 more cannot hold them)" not in text
            or list(out.rglob("*.part"))):
        fail(f"final_step_replaces_alike: a folder that took no new file once: {got}, "
             f"{len(kept)} written in place, want 1: {text[-500:]}")

    # Under a umask that makes every file read-only, the new one was too, and
    # could not be opened to be written: `2 final tag writes failed`, exit 1,
    # where `.41` ripped the disc. Only root was spared.
    out = WORK / "out_readonly"
    for d in ("FLAC", "ALAC"):
        (out / d).mkdir(parents=True)
    _, text, _ = three_tracks("readonly", umask=0o222, env=dict(os.environ, LD_PRELOAD=shim,
                                                                CRIP_NOT_ROOT="1"))
    got = three_files("readonly", out)
    modes = {oct(p.stat().st_mode & 0o777) for p in [*out.rglob("*.flac"), *out.rglob("*.mp4")]}
    if set(got.values()) != {"final", "whole"} or modes != {"0o444"} or list(out.rglob("*.part")):
        fail(f"final_step_replaces_alike: read-only files: {got}, of mode {modes}: {text[-500:]}")


def sc_album_tags_are_measured():
    """THE ALBUM'S GAIN IS ON EVERY TRACK, AND ONLY WHERE THE ALBUM HAS ONE.

    Found 2026-12-28 by a second reader of `.42`, under a line that said each
    file had its final tags; the first is older than the fork. A track split off a
    pregap (-p N=track) went without the album's gain, since the tracks were
    counted without it. And a rip stopped before any track finished, whose log
    says the album's loudness is `unknown`, tagged its part of a track with
    REPLAYGAIN_ALBUM_GAIN=-18.00 dB and a peak of 1.000000.
    """
    def album(path):
        r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format_tags", "-of", "flat", path],
                           stdout=subprocess.PIPE, timeout=60)
        return sorted(re.findall(r"(REPLAYGAIN_ALBUM_\w+|R128_ALBUM_GAIN)=", r.stdout.decode().upper()))

    out = WORK / "out_album_split"
    ec, text = crip("-d", WORK / "pregap.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-p", "1=track",
                    "-o", "flac", "-D", out, "-F", "{track}", "-L", "log")
    got = {p.name: album(p) for p in sorted(out.glob("*.flac"))}
    want = ["R128_ALBUM_GAIN", "REPLAYGAIN_ALBUM_GAIN", "REPLAYGAIN_ALBUM_PEAK", "REPLAYGAIN_ALBUM_RANGE"]
    if ec or len(got) < 3 or any(v != want for v in got.values()):
        fail(f"album_tags_are_measured: exit {ec}, a split pregap: {got}")

    # Stopped by the shim as track 1 reports itself begun: a signal sent from
    # here came after its last frame once on a busy machine, 2026-12-28
    if os.environ.get("CYANRIP_PRELOAD_SHIMS") == "0":
        print("album_tags_are_measured: the stopped rip is not tried, there is no "
              "LD_PRELOAD here")
        return
    shim = os.environ.get("CYANRIP_RAISESIG_SHIM")
    if not shim or not Path(shim).exists():
        fail("album_tags_are_measured: the raisesig shim was not built or not passed")
        return
    _, text, out = three_tracks("album_none", want=143, env=dict(
        os.environ, LD_PRELOAD=shim, CRIP_RAISE_ON="track 1, progress - "))
    parts = sorted(out.rglob("*.flac"))
    if "Album integrated loudness (R128): unknown (no audio track finished)" not in text or not parts:
        fail(f"album_tags_are_measured: the stop did not come in track 1: {text[-500:]}")
    if any(album(p) for p in parts):
        fail(f"album_tags_are_measured: no track finished: {[album(p) for p in parts]}")


def sc_closes_only_its_own_files():
    """NO FILE IS CLOSED THAT IS NOT OPEN, NOR ONE THAT IS THE CALLER'S.

    2026-12-28. The last step listed the album's folder with FFmpeg's
    avio_open_dir(), whose close also closes descriptor 0, the caller's stdin
    and then whatever next has that number. Where the main thread opened a
    file in between, each closed the other's: about one rip in three hundred on a
    busy machine ended `Bad file descriptor`, `1 final tag write failed` and
    exit 1, its audio whole. Fedora's CI met it once.

    So every close() of a rip is watched by tests/laststep.c, with stdin held
    open for it, and none may be of 0 or of a number that is not open. A
    double close is the same fault wherever it is, so these are rips of each
    kind that opens other files, and not the one that was found.
    """
    needs_preload_shim("closes_only_its_own_files")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("closes_only_its_own_files: the laststep shim was not built or not passed")
        return
    stop = WORK / "closes_stop.txt"
    stop.write_text("1\n", encoding="utf-8")
    cases = (("plain", "basic.cue", ()),
             ("all_kinds", "basic.cue", ("-o", "flac,mp3,alac_mp4,wavpack", "-D", "{format}")),
             ("cover", "basic.cue", ("-C", f"Front={FIX / 'art.png'}")),
             ("k", "basic.cue", ("-K",)),
             ("z", "basic.cue", ("-Z", "2")),
             ("stopped_track", "basic.cue", ("--stop-track-file", stop)),
             ("pregap", "pregap.cue", ("-p", "1=track")),
             ("data", "mixed.cue", ()),
             ("nrg", FIX / "cdda.nrg", ()),
             ("info", "basic.cue", ("-I",)),
             ("no_place", "basic.cue", ("-D", "/proc/none")))
    for name, disc, extra in cases:
        out, noted = WORK / f"out_closes_{name}", WORK / f"closes_{name}.txt"
        noted.unlink(missing_ok=True)
        args = [str(a) for a in extra]
        folder = out / args.pop(args.index("-D") + 1) if "-D" in args else out
        if "-D" in args:
            args.remove("-D")
        fmt = [] if "-o" in args or "-I" in args else ["-o", "flac"]
        r = subprocess.run(
            [CRIP, "-d", str(WORK / disc), "-N", "-A", "-U", "-s", "0", "-P", "0", *fmt, *args,
             *([] if "-I" in args else ["-D", str(folder), "-F", "{track}", "-L", "log"]),
             "--diagnostics", str(WORK / f"closes_{name}.json")],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
            env=dict(os.environ, LD_PRELOAD=shim, CRIP_CLOSE_OUT=str(noted),
                     ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"))
        if (r.returncode != 0) != (name == "no_place"):
            fail(f"closes_only_its_own_files: {name}: exit {r.returncode}: "
                 f"{r.stdout.decode(errors='replace')[-300:]}")
        if not noted.exists():
            fail(f"closes_only_its_own_files: {name}: no close() was seen, so nothing is tested")
        elif noted.read_text(encoding="utf-8"):
            fail(f"closes_only_its_own_files: {name}: "
                 f"{noted.read_text(encoding='utf-8').splitlines()[:6]}")


def sc_track_ends_without_eof():
    """A FILTER THAT DOES NOT SAY IT ENDED DOES NOT HOLD THE RIP.

    Found 2026-12-28 by a second reader of `.42`. The audio of -E and -H goes
    through a filter graph, whose answer at a track's end can be `nothing yet`
    and not `the end`. The encoders were then never told that the track was
    over, and the step at the end waits for each file, so the rip hung until it
    was killed. FFmpeg 6.1.1 says `the end`, so the shim answers for it.
    """
    needs_preload_shim("track_ends_without_eof")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("track_ends_without_eof: the laststep shim was not built or not passed")
        return
    audio = {}
    for name in ("eof", "no_eof"):
        out = WORK / f"out_{name}"
        env = dict(os.environ, LD_PRELOAD=shim,
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
        if name == "no_eof":
            env["CRIP_NO_EOF"] = "1"
        try:
            ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-E", "-o", "flac",
                            "-D", out, "-F", "{track}", "-L", "log", env=env)
        except subprocess.TimeoutExpired:
            fail(f"track_ends_without_eof: {name}: the rip did not end")
            return
        audio[name] = [subprocess.run([FFMPEG, "-v", "error", "-i", p, "-map", "0:a", "-f", "md5", "-"],
                                      stdout=subprocess.PIPE, timeout=60).stdout
                       for p in sorted(out.glob("*.flac"))]
        if ec or "Final tags:     given to 2 of 2 files" not in text:
            fail(f"track_ends_without_eof: {name}: exit {ec}: {text[-500:]}")
    if len(audio["eof"]) != 2 or audio["eof"] != audio["no_eof"]:
        fail(f"track_ends_without_eof: the audio differs: {audio}")


def sc_close_reports_a_lost_write():
    """A FILE THAT ITS CLOSE SAYS WAS NOT WRITTEN IS NOT CALLED WRITTEN.

    Found 2026-12-28 by a second reader of `.42`, and older than it. A network
    drive may report a write that was lost only when the file is closed. Under
    -K, with -B for a build that has AcoustID, nothing waits for the rip's end
    and that answer was dropped: exit 0, `Encoder errors: none`. The other way
    is held here too, where the close is the first write's or the last step's.
    """
    needs_preload_shim("close_reports_a_lost_write")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("close_reports_a_lost_write: the laststep shim was not built or not passed")
        return
    for name, extra, end, count in (
            ("close_k", ("-K", "-B"), "/2.flac", "Encoder errors: 1 track failed (2); 3 tracks encoded"),
            ("close_first", (), "/2.flac", "Encoder errors: 1 track failed (2); 3 tracks encoded"),
            ("close_last", (), ".flac.part", "Encoder errors: none; 3 tracks encoded")):
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_CLOSE_LOST=end)
        _, text, out = three_tracks(name, *extra, want=1, env=env)
        errors = re.findall(r"^(?:Encoder|Ripping) errors:.*$", text, re.M)
        if count not in errors:
            fail(f"close_reports_a_lost_write: {name}: {errors}, want {count!r}")
        if "Disk quota exceeded" not in text:
            fail(f"close_reports_a_lost_write: {name}: the reason is not given")


def sc_no_memory_ends_the_rip():
    """NO MEMORY FOR WHAT A RIP NEEDS IS A MESSAGE AND EXIT 1, NOT A CRASH.

    Found 2026-12-28 by the second reader of `.42`, and older than it. Where
    an encoder's queues or its resampler could not be made, its setup ended
    with the last good answer it had had, so the rip went on with no encoder
    and crashed on the first frame. The album's loudness measurement was the
    same. Each call is failed from its first time on, and from a later one, so
    that track 2 meets it with track 1 written whole.
    """
    needs_preload_shim("no_memory_ends_the_rip")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("no_memory_ends_the_rip: the laststep shim was not built or not passed")
        return
    for call, nth, extra, says in (
            ("avfilter_graph_config", 1, (), "Unable to start the loudness measurement: "
             "Cannot allocate memory; no track was read"),
            ("swr_init", 1, ("-K",), None), ("swr_init", 2, (), None), ("swr_init", 3, (), None),
            ("av_buffer_create", 1, (), None), ("av_buffer_create", 2, (), None),
            ("av_buffer_create", 3, (), None), ("av_buffer_create", 1, ("-K", "-B"), None),
            ("av_buffer_create", 4, (), None)):
        name = f"nomem_{call}{nth}{''.join(extra)}"
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", *extra,
                        "-o", "flac", "-D", WORK / f"out_{name}", "-F", "{track}", "-L", "log",
                        env=dict(os.environ, LD_PRELOAD=shim, CRIP_NO_MEMORY=call,
                                 CRIP_LAST_NTH=str(nth),
                                 ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                                 + ":verify_asan_link_order=0"))
        if ec != 1 or "Cannot allocate memory" not in text or "Rip completed:  no" not in text:
            fail(f"no_memory_ends_the_rip: {name}: exit {ec}: {text[-500:]}")
        if says and says not in text.splitlines():
            fail(f"no_memory_ends_the_rip: {name}: no {says!r}")


def sc_final_tags_line():
    """`Final tags:` SAYS WHICH FILES HAVE THE TAGS ONLY THE END KNOWS.

    US-102. A rip that ends has them in every file; one whose disc goes, or
    that stops on an error, wrote its finished tracks without them, and until
    `.42` no line said so. A signal's stop gives them, over the tracks read,
    as it always has. Under -K, with -B for a build that has AcoustID, nothing
    waits for the end and there is no line.
    A disk that says a file did not reach it is an encoder's failure, and a
    file system that cannot say, as some network ones, is not one.
    And a name that is a symbolic link stays one: a rename would replace the
    link, so its file is written over in place.
    """
    needs_preload_shim("final_tags_line")
    bad, cap = (os.environ.get(f"CYANRIP_{s}_SHIM") for s in ("BADSECTOR", "IMAGECAP"))
    if not all(s and Path(s).exists() for s in (bad, cap)):
        fail(f"final_tags_line: a shim was not built or not passed ({bad!r}, {cap!r})")
        return
    n = (FIX / "cdda.bin").stat().st_size // 2352
    line = re.compile(r"^Final tags:.*$", re.M)

    _, text, out = three_tracks("tags_all")
    got = three_files("tags_all", out)
    if (line.findall(text) != ["Final tags:     given to 3 of 3 files (3 more cannot hold them)"]
            or set(got.values()) != {"final", "whole"}):
        fail(f"final_tags_line: a whole rip: {line.findall(text)}, {got}")
    log = (out / "FLAC" / "log.log").read_text(encoding="utf-8")
    if line.findall(log) != line.findall(text):
        fail(f"final_tags_line: the log says {line.findall(log)}")
    if not re.search(r"^Encoder errors:.*\nFinal tags:.*\nRead stalls:", log, re.M):
        fail("final_tags_line: not between Encoder errors: and Read stalls:")

    _, text, out = three_tracks("tags_k", "-K", "-B")
    if line.findall(text):
        fail(f"final_tags_line: -K -B prints {line.findall(text)}")

    env = dict(os.environ, LD_PRELOAD=f"{bad}:{cap}", CRIP_BAD_PATH="tags_gone.bin",
               CRIP_BAD_SECTOR=str(2 * n + 300), CRIP_DISC_GONE="1", CRIP_READ_DELAY_US="1000",
               CRIP_BAD_SENSE="700002000000000a000000003a0200000000")
    if sys.platform.startswith("linux"):
        _, text, out = three_tracks("tags_gone", want=74, env=env)
        got = three_files("tags_gone", out)
        first = {k: v for k, v in got.items() if "/3." not in k}
        if (line.findall(text) != ["Final tags:     given to 0 of 3 files (3 more cannot hold them)"]
                or set(first.values()) != {"early", "whole"}):
            fail(f"final_tags_line: the disc gone: {line.findall(text)}, {got}")

    last = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not last or not Path(last).exists():
        fail("final_tags_line: the laststep shim was not built or not passed")
        return
    for name, err, ec in (("nosys", errno.ENOSYS, 0), ("badf", errno.EBADF, 0),
                          ("eio", errno.EIO, 1)):
        env = dict(os.environ, LD_PRELOAD=last, CRIP_SYNC_ERRNO=str(err))
        _, text, out = three_tracks(f"tags_{name}", want=ec, env=env)
        want = [] if ec else ["Final tags:     given to 3 of 3 files (3 more cannot hold them)"]
        if (line.findall(text) != want or ("Error writing to file: Input/output error!"
                                           in text) != bool(ec)):
            fail(f"final_tags_line: fsync() failing with {name}: {line.findall(text)}")

    out = WORK / "out_tags_link"
    (out / "FLAC").mkdir(parents=True, exist_ok=True)
    away = WORK / "elsewhere.flac"
    away.write_bytes(b"")
    (out / "FLAC" / "2.flac").symlink_to(away)
    _, text, out = three_tracks("tags_link", "--overwrite-existing")
    got = three_files("tags_link", out)
    if (not (out / "FLAC" / "2.flac").is_symlink() or set(got.values()) != {"final", "whole"}
            or list(out.rglob("*.part"))):
        fail(f"final_tags_line: a link to a file was replaced or not written: {got}")


def sc_final_tags_by_format():
    """A FORMAT THAT CANNOT HOLD THE FINAL TAGS IS NOT SAID TO HAVE THEM.

    Found 2026-12-28 by the second reader of `.42`: seven of the thirteen
    formats keep no tag of ReplayGain's name, and each file of theirs was
    still kept in memory and written again at the end, where a full disk
    failed the rip over nothing, under a line that said the tags were given.
    Each format is ripped alone, and FFmpeg is asked what the file holds: a
    line where the album's gain is in it, and none where it is not, nor the
    `.part` file that writing it again makes. So an FFmpeg whose muxer comes
    to keep more fails this rather than passing unsaid.
    """
    needs_preload_shim("final_tags_by_format")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("final_tags_by_format: the laststep shim was not built or not passed")
        return
    ec, text = crip("-o", "help")
    formats = re.findall(r"^\s+(\w+)\s", text, re.M)
    if not {"flac", "wav", "aac", "alac_mp4", "wavpack"} <= set(formats):
        fail(f"final_tags_by_format: the formats read from -o help are {formats}: {text}")
    line = re.compile(r"^Final tags:.*$", re.M)
    both = {True: [], False: []}
    for fmt in formats:
        out = WORK / f"out_byfmt_{fmt}"
        # A file made beside a track's is refused, so a second write shows
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-o", fmt,
                        "-l", "1", "-D", out, "-F", "{track}", "-L", "log",
                        env=dict(os.environ, LD_PRELOAD=shim, CRIP_LAST_CALL="open", CRIP_LAST_NTH="1",
                                 CRIP_LAST_DO="fail", CRIP_LAST_ERRNO=str(errno.ENOSPC),
                                 ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                                 + ":verify_asan_link_order=0"))
        again = "Unable to write" in text
        if ec != int(again) or line.findall(text) != ["Final tags:     given to 0 of 1 file"] * again:
            fail(f"final_tags_by_format: {fmt}: exit {ec}, {line.findall(text)}: {text[-400:]}")
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-o", fmt,
                        "-l", "1", "-D", out, "-F", "{track}", "-L", "log", "--overwrite-existing")
        track = [p for p in out.glob("1.*")]
        has = len(track) == 1 and "REPLAYGAIN_ALBUM_GAIN" in subprocess.run(
            [FFPROBE, "-v", "error", *(["-f", "s16le"] if fmt == "pcm" else []), "-show_entries",
             "format_tags:stream_tags", "-of", "flat", track[0]],
            stdout=subprocess.PIPE, timeout=60).stdout.decode(errors="replace").upper()
        both[has].append(fmt)
        if ec or len(track) != 1 or has != again or (
                line.findall(text) != ["Final tags:     given to 1 of 1 file"] * has):
            fail(f"final_tags_by_format: {fmt}: exit {ec}, the album's gain in the file: {has}, "
                 f"written again: {again}, {line.findall(text)}")
    if not both[True] or not both[False]:
        fail(f"final_tags_by_format: only one kind of format was tried: {both}")

    # And none where a stop came before a track finished: there are none to give
    raisesig = os.environ.get("CYANRIP_RAISESIG_SHIM")
    if not raisesig or not Path(raisesig).exists():
        fail("final_tags_by_format: the raisesig shim was not built or not passed")
        return
    _, text, _ = three_tracks("tags_none", want=143, env=dict(
        os.environ, LD_PRELOAD=raisesig, CRIP_RAISE_ON="track 1, progress - "))
    if line.findall(text):
        fail(f"final_tags_by_format: stopped in track 1: {line.findall(text)}")


def sc_moved_or_changed_files():
    """A FILE MOVED OR CHANGED DURING THE RIP IS LEFT AS IT IS.

    Found 2026-12-28 by the second reader of `.42`. A finished track is on the
    disk while the rest of the disc is read, and the step at the end wrote it
    again whatever had become of it: a renamed folder was `3 encoders failed`
    and `not written whole` over three whole files, a renamed file came back
    beside itself, and a tag its owner had added was lost, exit 0. A file
    that is not there, or not what the rip wrote, is left alone now, with a
    line that names it, and is no error. One tag is changed for another as
    long, so the size is the same, and a file is moved while the step is
    writing the one to go in its place. Every audio is checked, and that no
    file came back.
    """
    needs_preload_shim("moved_or_changed_files")
    slow, last = (os.environ.get(f"CYANRIP_{s}_SHIM") for s in ("BADSECTOR", "LASTSTEP"))
    if not all(s and Path(s).exists() for s in (slow, last)):
        fail(f"moved_or_changed_files: a shim was not built or not passed ({slow!r}, {last!r})")
        return

    # Noise does not compress, so the PNG is as large as its pixels
    cover = WORK / "noise.png"
    pixels = b"".join(b"\0" + random.Random(y).randbytes(3 * 260) for y in range(260))
    cover.write_bytes(b"\x89PNG\r\n\x1a\n" + b"".join(
        struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d)) for k, d in (
            (b"IHDR", struct.pack(">IIBBBBB", 260, 260, 8, 2, 0, 0, 0)),
            (b"IDAT", zlib.compress(pixels, 0)), (b"IEND", b""))))

    def folder(out):
        os.rename(out, f"{out}_moved")

    def moved(out):
        os.rename(out / "FLAC" / "2.flac", out / "FLAC" / "mine.flac")

    def deleted(out):
        (out / "FLAC" / "2.flac").unlink()

    def retagged(out):
        path = out / "FLAC" / "2.flac"
        was = path.read_bytes()
        now = was.replace(b"REPLAYGAIN_TRACK_GAIN", b"MY_OWN_PRIVATE_THINGS", 1)
        if now == was or len(now) != len(was):
            fail("moved_or_changed_files: the tag to change is not there")
        path.write_bytes(now)

    def behind_cover(out):
        """The same, in a file whose tags are behind a cover of 200 KB."""
        was = (out / "FLAC" / "2.flac").read_bytes()
        if not 100000 < was.find(b"REPLAYGAIN_TRACK_GAIN") < len(was) - 100000:
            fail("moved_or_changed_files: the tags are not in the middle of the file, so a "
                 f"sum of its ends would do: {was.find(b'REPLAYGAIN_TRACK_GAIN')} of {len(was)}")
        retagged(out)

    def during(out):
        end = time.monotonic() + 30
        while not list(out.rglob("cyanrip-track02-*.part")) and time.monotonic() < end:
            time.sleep(0.002)
        moved(out)

    reason = {"folder": "no longer there", "moved": "no longer there", "during": "no longer there",
              "deleted": "no longer there", "retagged": "changed since it was written",
              "behind_cover": "changed since it was written"}

    def one(act):
        what = act.__name__
        name = f"touched_{what}"
        env = dict(os.environ, LD_PRELOAD=f"{slow}:{last}", CRIP_BAD_PATH=f"{name}.bin",
                   CRIP_READ_DELAY_US="2500", CRIP_LAST_SLOW=".part")
        extra = ("-C", f"Front={cover}") if what == "behind_cover" else ()
        _, text, out = three_tracks(name, *extra, env=env, kill_in=3, act=act)
        files = (1, 2, 3) if what == "folder" else (2,)
        want = [f"Not written again with its final tags: {out}/FLAC/{i}.flac ({reason[what]})"
                for i in files]
        said = re.findall(r"^Not written again .*$", text, re.M)
        if said != want:
            fail(f"moved_or_changed_files: {what}: {said}, want {want}")
        for line in ("Ripping errors: 0", "Encoder errors: none; 3 tracks encoded",
                     f"Final tags:     given to {3 - len(files)} of 3 files (3 more cannot hold them)"):
            if line not in text.splitlines():
                fail(f"moved_or_changed_files: {what}: no {line!r}: {text[-700:]}")
        if what == "folder":
            if out.exists():
                fail("moved_or_changed_files: the folder came back under its old name")
            out = Path(f"{out}_moved")
            states = ["early"] * 3
        else:
            states = ["final", "no track gain" if reason[what].startswith("changed") else "absent", "final"]
        got = [v for k, v in three_files(name, out).items() if k.startswith("FLAC")]
        if got != states or list(out.rglob("*.part")):
            fail(f"moved_or_changed_files: {what}: {got}, want {states}; "
                 f"{list(out.rglob('*.part'))}")
        mine = out / "FLAC" / "mine.flac"
        if what in ("moved", "during"):
            os.rename(mine, out / "FLAC" / "2.flac")
            if three_files(name, out)["FLAC/2.flac"] != "early":
                fail(f"moved_or_changed_files: {what}: the moved file is not whole")

    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        list(ex.map(one, (folder, moved, deleted, retagged, behind_cover, during)))

    # A file written over in place, a link's, is emptied by its open. Where
    # that open fails nothing was lost, and it is not `may not be whole`; where
    # the disk then says that it did not take the new one, it is. Each is the
    # fourth of its kind: every track's own file came before.
    for call, state, says, count in (
            ("empty", "early", "it is whole without them", "1 final tag write failed"),
            ("sync", "final", "it may not be whole", "1 encoder failed")):
        name = f"touched_link_{call}"
        out = WORK / f"out_{name}"
        (out / "FLAC").mkdir(parents=True, exist_ok=True)
        away = WORK / f"{name}.flac"
        away.write_bytes(b"")
        (out / "FLAC" / "2.flac").symlink_to(away)
        env = dict(os.environ, LD_PRELOAD=last, CRIP_LAST_CALL=call, CRIP_LAST_DO="fail",
                   CRIP_LAST_NTH="4", CRIP_LAST_ERRNO=str(errno.EIO))
        _, text, _ = three_tracks(name, "--overwrite-existing", want=1, env=env)
        got = three_files(name, out)
        line = (f"Unable to write {out}/FLAC/2.flac again with its final tags: "
                f"Input/output error; {says}")
        if (got["FLAC/2.flac"] != state or line not in text.splitlines()
                or f"Ripping errors: 1 ({count})" not in text.splitlines()):
            fail(f"moved_or_changed_files: a link, {call}: {got}: {text[-600:]}")


def sc_slow_disk_is_not_the_drive():
    """A SLOW DISK IS NOT COUNTED AS THE DRIVE'S SPEED.

    2026-12-29, the second reader of `.42` again, of a repair of ours made the
    same day and published in no build. A track's block waits for the files of
    the tracks before it, and the wait went into that track's time: with track
    1's file slow to write, track 2 read at 7.4x where it had read at 50x.
    `Extraction speed:`, `Elapsed:` and the record's `rip_time_us` are what
    the drive took, so each is held under half of what the disk did.
    """
    needs_preload_shim("slow_disk_is_not_the_drive")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("slow_disk_is_not_the_drive: the laststep shim was not built or not passed")
        return
    record = WORK / "slow_disk.json"
    began = time.monotonic()
    _, text, _ = three_tracks("slow_disk", "--diagnostics", record, env=dict(
        os.environ, LD_PRELOAD=shim, CRIP_LAST_SLOW="/1.flac", CRIP_LAST_SLOW_MS="900"))
    took = time.monotonic() - began
    elapsed = [float(x) for x in re.findall(r"^    Elapsed: +([\d.]+) s$", text, re.M)]
    speeds = [float(x) for x in re.findall(r"^    Extraction speed: +([\d.]+)x", text, re.M)]
    record = [t["rip_time_us"] / 1e6 for t in json.loads(record.read_text(encoding="utf-8"))["rip"]["track_state"]]
    seconds = (FIX / "cdda.bin").stat().st_size / 176400
    if took < 3 or not len(elapsed) == len(speeds) == len(record) == 3:
        fail(f"slow_disk_is_not_the_drive: the rip took {took:.1f} s, want 3 or more, and three "
             f"tracks' figures: {elapsed}, {speeds}, {record}")
    elif max(elapsed + record) > took / 2 or min(speeds) < seconds / (took / 2):
        fail(f"slow_disk_is_not_the_drive: elapsed {elapsed} and {record} s, speeds {speeds}, in a "
             f"rip of {took:.1f} s that waited for its disk")


def sc_full_disk_keeps_the_log():
    """A FULL DISK COSTS THE TRACKS IT HAS NO ROOM FOR, AND NOT THE LOG.

    Found 2026-12-28 by the second reader of `.42`. Once each track was
    written as it ended, the first one to fill the disk left no room for the
    log, which was cut off there and unsigned, and nothing said why until the
    disc was done. A file that cannot be whole is emptied now, its failure is
    said above the next track's block, and the last block waits until nothing
    is being written. The disk is a folder whose writes tests/laststep.c
    counts: smaller than one track, then with room for both and not for a
    second copy of either.
    """
    needs_preload_shim("full_disk_keeps_the_log")
    shim = os.environ.get("CYANRIP_LASTSTEP_SHIM")
    if not shim or not Path(shim).exists():
        fail("full_disk_keeps_the_log: the laststep shim was not built or not passed")
        return

    def rip(name, fmt, size, want, *extra):
        out = WORK / f"out_{name}"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_DISK=str(out), CRIP_DISK_SIZE=str(size),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-o", fmt,
                        "-D", out, "-F", "{track}", "-L", "log", *extra, env=env)
        log = (out / "log.log").read_text(encoding="utf-8", errors="replace")
        if ec != want:
            fail(f"full_disk_keeps_the_log: {name}: exit {ec}, want {want}: {text[-500:]}")
        signed = crip("-Y", out / "log.log")
        if signed[0] or "checksum valid" not in signed[1] or "\nRip completed:  " not in log:
            fail(f"full_disk_keeps_the_log: {name}: the log is not whole and signed: "
                 f"{signed[1][-200:]}, {len(log)} characters, {log[-200:]}")
        return log, out

    log, out = rip("disk_small", "wav", 200000, 1)
    lines = log.splitlines()
    named = [f"Not written whole: {out}/{i}.wav (emptied, to leave room for the log)" for i in (1, 2)]
    at = [lines.index(n) if n in lines else -1 for n in named]
    block = [i for i, x in enumerate(lines) if re.match(r"Track 2 (?:ripped|read) ", x)]
    if -1 in at or not block or not at[0] < block[0] < at[1]:
        fail(f"full_disk_keeps_the_log: the lines are at {at}, track 2's block at {block}")
    for line in ("Ripping errors: 2 (2 encoders failed)", f"    not written whole: {out}/1.wav"):
        if line not in lines:
            fail(f"full_disk_keeps_the_log: no {line!r}: {log[-900:]}")
    left = {p.name: p.stat().st_size for p in out.glob("*.wav")}
    if left != {"1.wav": 0, "2.wav": 0}:
        fail(f"full_disk_keeps_the_log: half a file is left: {left}")

    # Under -K the file is the one being read: the rip ends there, and until
    # `.43` its log ended there too, unsigned (US-112)
    log, out = rip("disk_k", "wav", 200000, 1, "-K", "-B")
    lines = log.splitlines()
    for line in ("Error writing packet: No space left on device!",
                 f"Not written whole: {out}/1.wav (emptied, to leave room for the log)",
                 "Ripping errors: 1 (1 encoder failed)"):
        if line not in lines:
            fail(f"full_disk_keeps_the_log: -K: no {line!r}: {log[-900:]}")

    _, whole = rip("disk_enough", "flac", 10 ** 9, 0)
    both = sum(p.stat().st_size for p in whole.glob("*.flac"))
    log, out = rip("disk_last", "flac", both + 100000, 1)
    lines = log.splitlines()
    want = [f"Unable to write {out}/{i}.flac again with its final tags: No space left on device; "
            "it is whole without them" for i in (1, 2)]
    if not set(want) <= set(lines) or "Ripping errors: 2 (2 final tag writes failed)" not in lines:
        fail(f"full_disk_keeps_the_log: the last step: {log[-900:]}")
    for p in sorted(whole.glob("*.flac")):
        got = [subprocess.run([FFMPEG, "-v", "error", "-i", f, "-map", "0:a", "-f", "md5", "-"],
                              stdout=subprocess.PIPE, timeout=60).stdout for f in (p, out / p.name)]
        if not got[0] or got[0] != got[1]:
            fail(f"full_disk_keeps_the_log: {p.name} is not whole: {got}")


def sc_offset_search_frame_edge():
    """-f'S SCAN STAYS INSIDE ITS BUFFER, AND FINDS AN OFFSET IN ITS LAST FRAME.

    US-55, our round 43 lap 3 S4. Each scan step checksums a frame, 588
    samples read forward from the step, out to the radius from the middle of
    a buffer of twice the radius, so for an offset above (radius - 1) * 588
    samples the forward scan read up to 2348 bytes past the buffer: on `.35`,
    memcheck reported `Invalid read of size 16` in search_for_offset(). The
    scan now stops where its frame would leave the buffer, and an offset in
    that last frame is found at the next radius. The disc and entry are
    sc_offset_search()'s, through tests/fakear.c, at the first radius, 6
    frames: +2940 is the last offset whose frame is inside, +2941 the first
    in the last frame, and -3527 the backward scan's last, which ends at the
    middle. Every forward scan that finds nothing runs to its end, so the
    -3527 and +2941 searches each pass over the edge.

    The over-read itself returns no offset either way, so only a checker
    sees it: ASan in a sanitized build, where it ends the run, and memcheck
    over the +2941 search in any other.
    """
    needs_preload_shim("offset_search_frame_edge")
    shim = os.environ.get("CYANRIP_FAKEAR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"offset_search_frame_edge: the shim was not built or not passed ({shim!r})")
        return
    music = (FIX / "cdda.bin").read_bytes()
    sectors = len(music) // 2352
    (WORK / "edge.bin").write_bytes(music * 3)
    lines = ['FILE "edge.bin" BINARY']
    for i in range(3):
        lsn = sectors * i
        lines += [f"  TRACK {1 + i:02d} AUDIO",
                  "    INDEX 01 %02d:%02d:%02d" % (lsn // 4500, lsn // 75 % 60, lsn % 75)]
    (WORK / "edge.cue").write_text("\n".join(lines) + "\n", encoding="utf-8")
    retry = ("Was not able to find drive offset with a radius of 6 frames, "
             "trying again with a larger radius...")
    memcheck = None
    for shift, radii in ((2940, 1), (2941, 2), (-3527, 1)):
        urls = WORK / f"edge{shift}.urls"
        body = WORK / f"edge{shift}.dbar"
        urls.unlink(missing_ok=True)
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_FAKEAR_URL=str(urls),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        out = WORK / f"out_edge{shift}"
        shutil.rmtree(out, ignore_errors=True)
        ec, text = crip("-d", WORK / "edge.cue", "-N", "-U", "-s", str(shift),
                        "-o", "wav", "-D", out, "-L", "log", env=env)
        crcs = re.findall(r"^\s*AccurateRip 450:\s+([0-9A-F]{8})\s*$", text, re.M)
        url = urls.read_text(encoding="utf-8") if urls.exists() else ""
        ids = re.findall(r"dBAR-(\d{3})-([0-9a-f]{8})-([0-9a-f]{8})-([0-9a-f]{8})\.bin", url)
        if ec != 0 or len(crcs) != 3 or len(set(crcs)) != 1 or crcs[0] == "00000000" \
           or len(ids) != 1:
            fail(f"offset_search_frame_edge: -s {shift}: the rip exited {ec}, printed "
                 f"{crcs} as its 450-frame checksums and asked {ids}")
            continue
        count, id1, id2, cddb = ids[0]
        body.write_bytes(bytes([int(count)])
                         + struct.pack("<III", int(id1, 16), int(id2, 16), int(cddb, 16))
                         + b"".join(bytes([5]) + struct.pack("<II", 0x11111111, int(c, 16))
                                    for c in crcs))
        env["CRIP_FAKEAR_BODY"] = str(body)
        if shift == 2941:
            memcheck = env
        ec, text = crip("-d", WORK / "edge.cue", "-f", env=env)
        lines = text.splitlines()
        want = f"Drive offset of {shift:+d} found (confidence: 3)!"
        loaded = re.findall(r"^Loading data for track (\d+)\.\.\.$", text, re.M)
        if ec != 0 or want not in lines or "AddressSanitizer" in text:
            got = [ln for ln in lines if "ffset" in ln or "Sanitizer" in ln][:6]
            fail(f"offset_search_frame_edge: {shift:+d}: -f exited {ec}; want 0 "
                 f"and {want!r}; got {got}")
        if (retry in lines) != (radii == 2) or loaded != ["1", "2", "3"] * radii:
            fail(f"offset_search_frame_edge: {shift:+d}: loaded tracks {loaded}, "
                 f"{'with' if retry in lines else 'without'} the larger radius; "
                 f"want it found at radius {6 * radii}")

    valgrind = shutil.which("valgrind")
    if SANITIZED or not valgrind or not memcheck:
        if not SANITIZED:
            unprobed("offset_search_frame_edge: whether the scan reads past its "
                     "buffer needs memcheck or ASan, and "
                     + ("valgrind is not installed" if not valgrind
                        else "the +2941 entry was not made"))
        return
    r = subprocess.run([valgrind, "--error-exitcode=99", CRIP, "-d", str(WORK / "edge.cue"),
                        "-f"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env=memcheck, timeout=100)
    text = r.stdout.decode(errors="replace")
    summary = re.search(r"ERROR SUMMARY: (\d+) errors", text)
    if r.returncode != 0 or not summary or summary.group(1) != "0" or \
       "Drive offset of +2941 found (confidence: 3)!" not in text.splitlines():
        report = [ln for ln in text.splitlines() if "Invalid read" in ln
                  or "search_for_offset" in ln][:4]
        fail(f"offset_search_frame_edge: +2941 under memcheck: exit {r.returncode}, "
             f"{summary.group(0) if summary else 'no ERROR SUMMARY'}: {report}")


def curl_strerror(code):
    """libcurl's own text for a CURLcode, asked of libcurl, or None"""
    import ctypes
    import ctypes.util
    name = ctypes.util.find_library("curl")
    if not name:
        return None
    try:
        lib = ctypes.CDLL(name)
    except OSError:
        return None
    lib.curl_easy_strerror.restype = ctypes.c_char_p
    lib.curl_easy_strerror.argtypes = [ctypes.c_int]
    return lib.curl_easy_strerror(code).decode()


def sc_accuraterip_lookup_failed():
    """A FAILED ACCURATERIP LOOKUP SAYS WHY ON ONE LINE, AND THE LOG `error`.

    Our round 42 lap 1 S26 and S27, which Platterpus's lap 2 S16 accepted;
    upstream report 33. `Unable to get AccuRIP DB data: %s` was followed by a line
    holding only `!` where the transfer failed with nothing in its error
    buffer, and wherever the Content-Type could not be read. No network
    fails so on demand: tests/fakear.c's CRIP_FAKEAR_FAIL makes each failure
    as that report's preload library did. The reason is libcurl's own text
    for the code the shim returns, asked of libcurl here.
    """
    needs_preload_shim("accuraterip_lookup_failed")
    shim = os.environ.get("CYANRIP_FAKEAR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"accuraterip_lookup_failed: the shim was not built or not passed ({shim!r})")
        return
    # `init` and `errorbuffer` are US-42 (our round 42 lap 1 S28): with no
    # handle, every call went to libcurl on NULL and the failure printed the
    # uninitialised error buffer, measured on `.35` as part of the DiscID
    # left on the stack; and the buffer is read even where libcurl never
    # held it, which memcheck sees below.
    for mode, code in (("perform", 7), ("content-type", 48), ("init", 2),
                       ("errorbuffer", 7)):
        out = WORK / f"out_arfail_{mode}"
        shutil.rmtree(out, ignore_errors=True)
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_FAKEAR_FAIL=mode,
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, text = crip("-d", WORK / "basic.cue", "-N", "-U", "-s", "0", "-P", "0",
                        "-l", "1", "-o", "wav", "-D", out, "-F", "{track}", "-L", "log",
                        env=env)
        lines = text.splitlines()
        log = ((out / "log.log").read_text(encoding="utf-8", errors="replace")
               if (out / "log.log").exists() else "").splitlines()
        head = "AccurateRip lookup failed: "
        at = [i for i, ln in enumerate(lines) if ln.startswith(head)]
        if ec != 0 or len(at) != 1 or not log:
            fail(f"accuraterip_lookup_failed: {mode}: exit {ec}, {len(at)} line(s) "
                 f"starting {head!r}, log {'written' if log else 'missing'}; want "
                 f"0, one, and the rip's log")
            continue
        why = curl_strerror(code)
        if why is None:
            unprobed(f"accuraterip_lookup_failed: {mode}: libcurl could not be "
                     f"loaded to ask its text for code {code}")
        elif lines[at[0]] != head + why:
            fail(f"accuraterip_lookup_failed: {mode}: {lines[at[0]]!r}, want "
                 f"{head + why!r}")
        if "!" in lines or "!" in log:
            fail(f"accuraterip_lookup_failed: {mode}: a line holding only `!` "
                 f"follows {lines[at[0]]!r}, on stdout "
                 f"{'and in the log' if '!' in log else 'alone'}")
        # The query was made and failed, so the header says `error`; a failed
        # Content-Type left `disabled`, -A's word (our round 42 lap 1 S27)
        header = [ln for ln in log if ln.startswith("AccurateRip:")]
        if header != ["AccurateRip:    error"]:
            fail(f"accuraterip_lookup_failed: {mode}: the log's header says "
                 f"{header}, want ['AccurateRip:    error']")

    # The error buffer's state, which no line shows whenever the stack
    # happens to hold zeros there: memcheck reads it. -I runs the lookup and
    # rips nothing, 3 s under memcheck here.
    valgrind = shutil.which("valgrind")
    if SANITIZED or not valgrind:
        unprobed("accuraterip_lookup_failed: the error buffer's initial state "
                 "needs memcheck, and " + ("this build carries a sanitizer"
                                           if SANITIZED else "valgrind is not installed"))
        return
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_FAKEAR_FAIL="errorbuffer")
    r = subprocess.run([valgrind, "--error-exitcode=99", "--track-origins=yes", CRIP,
                        "-d", str(WORK / "basic.cue"), "-N", "-U", "-s", "0", "-P", "0",
                        "-I"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env=env, timeout=100)
    text = r.stdout.decode(errors="replace")
    summary = re.search(r"ERROR SUMMARY: (\d+) errors", text)
    if r.returncode != 0 or not summary or summary.group(1) != "0" or \
       "AccurateRip lookup failed: " not in text:
        report = [ln for ln in text.splitlines() if "uninitialised" in ln
                  or "crip_fill_accurip" in ln][:6]
        fail(f"accuraterip_lookup_failed: under memcheck, with the error buffer "
             f"kept from libcurl: exit {r.returncode}, "
             f"{summary.group(0) if summary else 'no ERROR SUMMARY'}: {report}")


def sc_reread_until_accuraterip():
    """--reread-until-accuraterip ACTS ONLY WITH -Z, AND NOT WITHOUT ACCURATERIP.

    Our round 38 lap 16 S13, accepted as given by Platterpus's lap 17 S8. The
    rule acts only on a track AccurateRip holds, and every scenario runs with
    -N -A -U, so no scenario reaches it: tests/spool.c drives the rule, and
    the loop that calls it waits for a drive. Here: without -Z and at 0 the
    option is refused with exit 64, and on a disc AccurateRip was not asked
    about, an agreement ends the track as it does without the option, so no
    line names an overrule.
    """
    for args, why, said in ((["-Z", "0"], "without -Z", "--reread-until-accuraterip needs -Z"),
                            (["-Z", "2", "--reread-until-accuraterip", "0"], "at 0",
                             "--reread-until-accuraterip: 0 is outside 1 to")):
        extra = [] if "--reread-until-accuraterip" in args else ["--reread-until-accuraterip", "2"]
        ec, text = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U",
                        *args, *extra)
        if ec != 64 or said not in text:
            fail(f"reread_until_accuraterip: {why}: exit {ec}, and the output "
                 f"{'carries' if said in text else 'lacks'} {said!r}; want 64 and it")
    out = WORK / "out_reread_until_accuraterip"
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-Z", "1", "--reread-until-accuraterip", "2",
                 "-l", "1", "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log")
    if ec != 0:
        fail(f"reread_until_accuraterip: cyanrip exited {ec} on a clean image")
        return
    lines = ((out / "log.log").read_text(errors="replace", encoding="utf-8")
             if (out / "log.log").exists() else "").splitlines()
    done = [ln for ln in lines if ln.startswith("Done;")]
    block = [ln for ln in lines if ln.startswith("  Secure re-read:")]
    if not done or not done[0].startswith("Done; (1 out of 1 matches for current checksum "):
        fail(f"reread_until_accuraterip: the agreement did not end the track: {done}")
    if block != ["  Secure re-read:  converged after 2 reads"]:
        fail(f"reread_until_accuraterip: the track's row is {block}, want "
             f"converged after 2 reads")
    if any("overruled" in ln for ln in lines):
        fail("reread_until_accuraterip: a line names an overrule on a disc "
             "AccurateRip was not asked about")


def sc_repeat_limit_keeps_most_agreed():
    """AT THE REPEAT LIMIT, THE READ THE MOST READS AGREED ON IS KEPT.

    Round 30, our lap 9 S18: the -Z spool. Before it, -Z kept the LAST read
    whatever the others said, so a track read A, A, B delivered B. Each pass
    now goes to a spool, one per distinct checksum, and the track is encoded
    once, from the read the most reads agreed on, the newest of them on a tie.

    tests/badsector.c's flip mode XORs the first byte of sector 100 with
    (k / RUN % CYCLE) + 1 on the k-th read, so each version is known exactly:

      * RUN 2, CYCLE 2, -r 3: v1, v1, v2. Kept: v1. The last read is v2.
      * RUN 2, CYCLE 3, -r 5: v1, v1, v2, v2, v3. v1 and v2 tie on two reads;
        the newest of them is v2. The last read is v3, and the oldest of the
        tied is v1, so each wrong rule delivers a different byte.

    Asserted against independent artifacts: the delivered file's bytes against
    the source .bin with the expected XOR, and the log's EAC CRC32 against
    zlib's CRC32 of the delivered file, which is what EAC CRC32 is. -P 0 so
    each pass is one read of the sector, as in sc_repeat_limit().

    The second schedule runs again with --prefer-accuraterip-match (round 36,
    our lap 4 S11, Platterpus's lap 3 S4). Under -A no read can match
    AccurateRip, so the flag must change nothing: the same read kept and the
    same line. Its preference itself is tests/spool.c's, since no fixture is
    in AccurateRip's database.
    """
    import zlib
    needs_preload_shim("repeat_limit_keeps_most_agreed")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"repeat_limit_keeps_most_agreed: the shim was not built or not "
             f"passed ({shim!r})")
        return
    src = (FIX / "cdda.bin").read_bytes()
    sec, flip = 2352, 100
    for run, cycle, limit, want, last, flags in (
            (2, 2, 3, 1, 2, ()), (2, 3, 5, 2, 3, ()),
            (2, 3, 5, 2, 3, ("--prefer-accuraterip-match",))):
        tag = f"run {run} cycle {cycle} -r {limit}" + "".join(" " + f for f in flags)
        name = f"{run}_{cycle}" + ("_ar" if flags else "")
        out = WORK / f"out_keeps_{name}"
        count = WORK / f"keeps_{name}.count"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                   CRIP_FLIP_SECTOR=str(flip), CRIP_FLIP_CYCLE=str(cycle),
                   CRIP_FLIP_RUN=str(run), CRIP_FLIP_OUT=str(count),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-Z", "2", "-r", str(limit), "-l", "1",
                     "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log",
                     *flags, env=env)
        if ec != 0:
            fail(f"repeat_limit_keeps_most_agreed: {tag}: cyanrip exited {ec}")
            continue
        flips = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
        if flips != limit:
            fail(f"repeat_limit_keeps_most_agreed: {tag}: the shim varied "
                 f"{flips} reads, not {limit}, so the schedule is not the one "
                 f"this test assumes")
            continue
        got = (out / "1.pcm").read_bytes() if (out / "1.pcm").exists() else b""
        expect = bytearray(src[:300 * sec])
        expect[flip * sec] ^= want
        if got != bytes(expect):
            seen = got[flip * sec] ^ src[flip * sec] if len(got) > flip * sec else None
            fail(f"repeat_limit_keeps_most_agreed: {tag}: the delivered track is "
                 f"not read v{want}, the one the most reads agreed on (newest on "
                 f"a tie); sector {flip}'s first byte carries v{seen}"
                 + (", the last read's" if seen == last else ""))
            continue
        text = (out / "log.log").read_text(errors="replace", encoding="utf-8")
        inv = next((ln for ln in text.splitlines()
                    if ln.startswith("Invoked as:")), "")
        if any(f not in inv.split() for f in flags):
            fail(f"repeat_limit_keeps_most_agreed: {tag}: the log's invocation "
                 f"does not carry {flags}, so this run tested nothing new: "
                 f"{inv!r}")
        m = re.search(r"^  EAC CRC32:\s+([0-9A-F]{8})", text, re.M)
        crc = f"{zlib.crc32(got) & 0xFFFFFFFF:08X}"
        if not m or m.group(1) != crc:
            fail(f"repeat_limit_keeps_most_agreed: {tag}: the log's EAC CRC32 "
                 f"is {m.group(1) if m else 'absent'}, and the delivered file's "
                 f"CRC32 is {crc}; the log describes a read that is not on disk")
        if "Track 1 read with errors." not in text.splitlines():
            fail(f"repeat_limit_keeps_most_agreed: {tag}: a track that hit the "
                 f"limit should still read `with errors`")
        # Round 31, our round 30 lap 15 S9: the last read is not the kept one
        # in both schedules, and it used to be in no line of the log.
        want = (f"Done; (repeat limit of {limit} reads reached; at most 2 reads "
                f"agreed; last read {_flip_crc(last)}, not kept)")
        if want not in text.splitlines():
            got = [ln for ln in text.splitlines() if ln.startswith("Done;")]
            fail(f"repeat_limit_keeps_most_agreed: {tag}: no line {want!r}, so "
                 f"the last read, v{last}, is in no line of the log; got {got}")


def sc_every_read():
    """EVERY DISTINCT -Z READ IS IN THE RECORD AND THE LOG, AND --keep-every-read
    SAVES EACH ONE'S AUDIO.

    Round 38: Platterpus's docs/eac-parity.md Part G.5 asks for every -Z read,
    not only the kept one: its audio, its per-second CRCs, and a log line
    naming the seconds where it differs from the kept read, so a second the
    reads disagree on can be rebuilt from one rip.

    tests/badsector.c's flip mode, RUN 2 CYCLE 3 -r 5, reads track 1 as v1,
    v1, v2, v2, v3 at sector 100, as in sc_repeat_limit_keeps_most_agreed():
    v2 is kept, v1 was read twice and v3 once. Sector 100 is in second 1
    (sectors 75 to 149). Every expected value comes from cdda.bin with the
    flip applied: the EAC CRC32 and per-second CRCs from zlib, and the
    AccurateRip sums from tools/audio-checksums.py, which sc_audio_checksums()
    holds to the binary's. The rip runs without the option too, to show the
    record and the lines carry every read either way and only the files
    depend on it, and the option is refused without -Z and with no name.
    """
    import importlib.util
    import zlib
    needs_preload_shim("every_read")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"every_read: the shim was not built or not passed ({shim!r})")
        return
    spec = importlib.util.spec_from_file_location(
        "audio_checksums", ROOT / "tools" / "audio-checksums.py")
    acs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(acs)
    src = (FIX / "cdda.bin").read_bytes()
    sec, flip, b = 2352, 100, 75 * 2352

    def version(v):
        a = bytearray(src[:300 * sec])
        a[flip * sec] ^= v
        return bytes(a)

    # (version, reads that gave it, the newest of them, kept)
    want_reads = [(1, 2, 2, False), (2, 2, 4, True), (3, 1, 5, False)]
    for keep in (True, False):
        tag = "with --keep-every-read" if keep else "without --keep-every-read"
        name = "kept" if keep else "summaries"
        out, rec = WORK / f"out_every_{name}", WORK / f"every_{name}.json"
        folder = WORK / f"every_{name}_reads" / "nested"
        count = WORK / f"every_{name}.count"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                   CRIP_FLIP_SECTOR=str(flip), CRIP_FLIP_CYCLE="3",
                   CRIP_FLIP_RUN="2", CRIP_FLIP_OUT=str(count),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        extra = ("--keep-every-read", folder) if keep else ()
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-Z", "2", "-r", "5", "-l", "1", "-o", "pcm",
                     "-D", out, "-F", "{track}", "-L", "log",
                     "--diagnostics", rec, *extra, env=env)
        if ec != 0:
            fail(f"every_read: {tag}: cyanrip exited {ec}")
            continue
        flips = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
        if flips != 5:
            fail(f"every_read: {tag}: the shim varied {flips} reads, not 5, so "
                 f"the schedule is not the one this test assumes")
            continue
        got = (out / "1.pcm").read_bytes() if (out / "1.pcm").exists() else b""
        if got != version(2):
            fail(f"every_read: {tag}: the delivered track is not v2, so the "
                 f"kept read is not the one this test assumes")
            continue
        try:
            record = json.loads(rec.read_text(encoding="utf-8"))
            track = next(t for t in record["rip"]["track_state"] if t["number"] == 1)
        except (OSError, ValueError, KeyError, TypeError, StopIteration) as e:
            fail(f"every_read: {tag}: no record of track 1 to read: {e}")
            continue
        if record.get("schema") != "cyanrip-diagnostics/19":
            fail(f"every_read: {tag}: the record is {record.get('schema')!r}, "
                 f"not cyanrip-diagnostics/19")
        reads = track.get("reads")
        if not isinstance(reads, list) or len(reads) != 3:
            fail(f"every_read: {tag}: track 1's reads are {reads!r}, not the "
                 f"three distinct reads v1, v2 and v3")
            continue
        text = (out / "log.log").read_text(errors="replace", encoding="utf-8")
        lines = text.splitlines()
        others = [ln for ln in lines if ln.startswith("  Other read:")]
        for got_r, (v, n, last, kept) in zip(reads, want_reads):
            pcm = version(v)
            sums = acs.checksums(pcm, is_first=True, is_last=False)
            crc = f"{sums['eac_crc']:08X}"
            path = str(folder / f"01-{crc}.wav") if keep else None
            want = {"eac_crc": crc, "count": n, "last_read": last, "kept": kept,
                    "accurip_v1": f"{sums['v1']:08X}",
                    "accurip_v2": f"{sums['v2']:08X}",
                    "block_crcs": [f"{zlib.crc32(pcm[i:i + b]) & 0xFFFFFFFF:08X}"
                                   for i in range(0, len(pcm), b)],
                    "file": path}
            # /17's times, one per read that gave this checksum, the newest
            # last_read (round 46 lap 1 S45; sc_read_times holds their values)
            times = got_r.get("times")
            got_r = {k: x for k, x in got_r.items() if k != "times"}
            if got_r != want:
                diff = {k: (got_r.get(k), w) for k, w in want.items()
                        if got_r.get(k) != w}
                fail(f"every_read: {tag}: read v{v} in the record differs from "
                     f"the source with flip v{v} in {diff} (got, want)")
            if not isinstance(times, list) or len(times) != n or \
                    max((x.get("read", 0) for x in times), default=0) != last:
                fail(f"every_read: {tag}: read v{v}'s times are {times!r}; "
                     f"want {n}, the newest read {last}")
            if keep:
                f = Path(path)
                data = f.read_bytes() if f.exists() else b""
                hdr = (b"RIFF" + (len(pcm) + 36).to_bytes(4, "little") + b"WAVE"
                       + b"fmt " + (16).to_bytes(4, "little")
                       + bytes([1, 0, 2, 0]) + (44100).to_bytes(4, "little")
                       + (176400).to_bytes(4, "little") + bytes([4, 0, 16, 0])
                       + b"data" + len(pcm).to_bytes(4, "little"))
                if data[:44] != hdr:
                    fail(f"every_read: {tag}: {f.name}'s header is "
                         f"{data[:44].hex()}, not a 16-bit stereo 44.1 kHz WAV "
                         f"of {len(pcm)} bytes")
                if data[44:] != pcm:
                    fail(f"every_read: {tag}: {f.name} does not hold read v{v}: "
                         f"the source with sector {flip}'s first byte XORed "
                         f"with {v}")
            line = (f"  Other read:      {crc}, read {n} time{'' if n == 1 else 's'}, "
                    f"differs from the kept read in second 1 (00:01)"
                    + (f"; saved as {path}" if keep else ""))
            if kept and any(crc in ln for ln in others):
                fail(f"every_read: {tag}: the kept read v{v} has an `Other "
                     f"read:` line: {others}")
            if not kept and line not in lines:
                fail(f"every_read: {tag}: no line {line!r}; got {others}")
        if len(others) != 2:
            fail(f"every_read: {tag}: {len(others)} `Other read:` lines, not "
                 f"one for each of the two reads not kept: {others}")
        saved = sorted(p.name for p in folder.parent.rglob("*")) if folder.parent.exists() else []
        want_saved = (sorted(["nested"] + [f"01-{_flip_crc(v)}.wav" for v in (1, 2, 3)])
                      if keep else [])
        if saved != want_saved:
            fail(f"every_read: {tag}: the folder holds {saved}, not {want_saved}")

    # A track whose reads all agree has one read, kept, and no line. The
    # folder is given with trailing slashes, which the saved path drops:
    # `reads/` once gave `reads//01-…`, a path that opens but matches none a
    # reader compares it with (Platterpus's round 38 lap 9 S11 asked).
    out, rec = WORK / "out_every_agree", WORK / "every_agree.json"
    folder = WORK / "every_agree_reads"
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-Z", "2", "-r", "5", "-l", "1", "-o", "pcm", "-D", out,
                 "-F", "{track}", "-L", "log", "--diagnostics", rec,
                 "--keep-every-read", f"{folder}//")
    try:
        record = json.loads(rec.read_text(encoding="utf-8"))
        states = {t["number"]: t for t in record["rip"]["track_state"]}
    except (OSError, ValueError, KeyError, TypeError) as e:
        fail(f"every_read: agreeing reads: exit {ec}, no record: {e}")
        return
    crc = f"{zlib.crc32(src[:300 * sec]) & 0xFFFFFFFF:08X}"
    reads = states.get(1, {}).get("reads")
    if ec != 0 or not isinstance(reads, list) or len(reads) != 1 \
            or reads[0].get("eac_crc") != crc or reads[0].get("count") != 3 \
            or reads[0].get("kept") is not True:
        fail(f"every_read: agreeing reads: exit {ec}, track 1's reads "
             f"{reads!r}, not one read {crc}, read 3 times and kept")
    elif reads[0].get("file") != f"{folder}/01-{crc}.wav":
        fail(f"every_read: the folder given as {folder}// saved its read as "
             f"{reads[0].get('file')!r}, not {folder}/01-{crc}.wav")
    if states.get(2, {}).get("reads", "absent") is not None:
        fail(f"every_read: agreeing reads: track 2, not ripped, has reads "
             f"{states.get(2, {}).get('reads', 'absent')!r}, not null")
    text = (out / "log.log").read_text(errors="replace", encoding="utf-8") \
        if (out / "log.log").exists() else ""
    if "Other read:" in text:
        fail("every_read: agreeing reads: an `Other read:` line was printed")
    if sorted(p.name for p in folder.glob("*")) != [f"01-{crc}.wav"]:
        fail(f"every_read: agreeing reads: the folder holds "
             f"{sorted(p.name for p in folder.glob('*'))}, not 01-{crc}.wav")

    # Refused, before any disc is opened, where it can do nothing.
    base = ("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-I")
    for args, want_line in (
            (("--keep-every-read", WORK / "every_refused"),
             "--keep-every-read needs -Z: it saves -Z's reads, and without -Z "
             "there is one read, the output!"),
            (("-Z", "2", "--keep-every-read", ""),
             "--keep-every-read needs a folder name, and was given an empty one!")):
        ec, outp = crip(*base, *args)
        if ec != 64 or want_line not in outp.splitlines():
            fail(f"every_read: {' '.join(map(str, args))!r} exited {ec}, not "
                 f"64, or did not print at column 0 {want_line!r}")
    if (WORK / "every_refused").exists():
        fail("every_read: the refused run made its folder anyway")


def sc_vendor_settings():
    """--read-vendor-settings IS REFUSED WITHOUT A RECORD, AND SENDS NOTHING TO AN IMAGE.

    The owner's word of 2026-11-05, "Yes do this.", relayed in Platterpus's
    round 38 lap 11 S1: a read-only vendor settings query, opt-in, sent only
    to a drive whose INQUIRY vendor drive_caps.h's table names, its reply kept
    only in the --diagnostics record. So without a record it is refused before
    any disc is opened, at column 0, exit 64, as every usage refusal is; and on
    an image, which is no drive, the record's drive_declared stays null and the
    rip is the rip it would have been. What a drive answers is
    tests/drivecaps.c's and tests/diagrecord.c's, on built replies: no image
    reaches it, and on a drive it has not run.
    """
    want = ("--read-vendor-settings needs --diagnostics: the drive's answer is "
            "kept only in the record!")
    ec, outp = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                    "-I", "--read-vendor-settings")
    if ec != 64 or want not in outp.splitlines():
        fail(f"vendor_settings: without --diagnostics it exited {ec}, not 64, "
             f"or did not print at column 0 {want!r}")

    out, rec = WORK / "out_vendor_settings", WORK / "vendor_settings.json"
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-l", "1", "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log",
                 "--diagnostics", rec, "--read-vendor-settings")
    try:
        record = json.loads(rec.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        fail(f"vendor_settings: exit {ec}, no record to read: {e}")
        return
    if ec != 0:
        fail(f"vendor_settings: a rip of an image with the flag exited {ec}, not 0")
    if "drive_declared" not in record or record["drive_declared"] is not None:
        fail(f"vendor_settings: an image's drive_declared is "
             f"{record.get('drive_declared', 'absent')!r}, not null: nothing is "
             f"asked of an image")
    got = (out / "1.pcm").read_bytes() if (out / "1.pcm").exists() else b""
    src = (FIX / "cdda.bin").read_bytes()[:300 * 2352]
    if got != src:
        fail(f"vendor_settings: track 1 ripped with the flag is {len(got)} bytes "
             f"that are not the image's first 300 sectors")


def sc_gaps_unknown_pregap():
    """A PREGAP THE SEARCH COULD NOT DETERMINE IS IN THE `Gaps:` LIST.

    Round 30 lap 15 S10, fixed in round 31 with lap 1 S27's wording, which
    Platterpus's lap 2 S15 accepted. The list skipped a track whose search
    failed, with no line, so its silence read as no pregap: a rip of selected
    tracks prints only their blocks, so for every other track the list is the
    only record, and the reference disc's track 4 went missing from it on the
    drive (docs/rig-2026-10-06-5704062/). With every search failed it said
    `None signalled`.

    An image's sub-channel cannot be read, so on basic.cue track 2's search
    fails exactly as a drive's did. The reason is asserted against the
    track's own block in a whole-disc rip, an independent line, and the list
    must carry it in a rip of track 1 alone, the case that lost it. cdda.nrg
    is the control: its pregap comes from the image's TOC, so no search fails
    and no line says unknown.
    """
    full = WORK / "out_gaps_full"
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-o", "pcm", "-D", full, "-F", "{track}", "-L", "log")
    text = (full / "log.log").read_text(errors="replace", encoding="utf-8") if (full / "log.log").exists() else ""
    m = re.search(r"^    Pregap LSN:  unknown \(([^)]+)\)$", text, re.M)
    if ec != 0 or not m:
        fail(f"gaps_unknown_pregap: the whole-disc rip exited {ec} and its track "
             f"blocks carry no unknown pregap, so this test has nothing to check")
        return
    want = f"    pregap of track 2 unknown ({m.group(1)})"
    for name, extra in (("whole disc", None), ("track 1 alone", ["-l", "1"])):
        if extra is None:
            lines = text.splitlines()
        else:
            out = WORK / "out_gaps_one"
            ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                         "-P", "0", *extra, "-o", "pcm", "-D", out, "-F",
                         "{track}", "-L", "log")
            lines = ((out / "log.log").read_text(errors="replace", encoding="utf-8")
                     if (out / "log.log").exists() else "").splitlines()
        if want not in lines:
            fail(f"gaps_unknown_pregap: {name}: the Gaps: list has no line "
                 f"{want!r}, so its silence reads as no pregap")
        if "    None signalled" in lines:
            fail(f"gaps_unknown_pregap: {name}: the list says `None signalled` "
                 f"over a search that failed")
    _, out = crip("-d", WORK / "cdda.nrg", "-I", "-N", "-A", "-U", "-P", "0")
    if "frame pregap in track 2" not in out:
        fail("gaps_unknown_pregap: control: cdda.nrg lists no pregap for track 2, "
             "so it no longer controls for a search that succeeded")
    if re.search(r"pregap of track \d+ unknown", out):
        fail("gaps_unknown_pregap: control: cdda.nrg's pregap comes from its TOC, "
             "and the list calls a pregap unknown")


def sc_drive_answers_as_answers():
    """FOUR DRIVE LINES STATE WHAT WAS ASKED, NOT LIBCDIO'S DEFAULT.

    Our round 36 lap 12 S11, accepted in Platterpus's lap 13 S5 with the
    refused speed of our round 37 lap 1 S8, which their lap 2 S6 accepted:
    (a) `Speed:` without -S said `unchangeable` of a drive nobody asked; (b)
    `Drive used:` named libcdio's image driver as a drive; (c) a failed
    capabilities query read as a drive without C2 or ISRC; (d) a failed
    media-change query stopped the rip as a change. tests/drivecaps.c holds
    the wordings on the arms no image reaches; this holds the ones an image
    does, through tests/imagecap.c for (c) and (d), and tests/badsector.c's
    delay so a rip outlives the query's one-second throttle.
    """
    ec, out = crip("-d", WORK / "basic.cue", "-I", "-N", "-A", "-U", "-P", "0")
    want = r"^Drive used:     none \(disc image, read by libcdio's CDRWIN driver, revision \d+\.\d+\.\)$"
    if ec != 0 or not re.search(want, out, re.M):
        got = re.findall(r"^Drive used:.*$", out, re.M)
        fail(f"drive_answers_as_answers: (b) exit {ec}, Drive used: {got}")
    if "Speed:          default (drive not asked whether it can change speed)" not in out.splitlines():
        got = re.findall(r"^Speed:.*$", out, re.M)
        fail(f"drive_answers_as_answers: (a) Speed: {got}")

    needs_preload_shim("drive_answers_as_answers")
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    bad = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not cap or not Path(cap).exists() or not bad or not Path(bad).exists():
        fail(f"drive_answers_as_answers: the shims were not built or not "
             f"passed ({cap!r}, {bad!r})")
        return
    asan = os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"

    # (c) The capabilities query failed: C2 and the disc's ISRC are unknown.
    out_dir = WORK / "out_caps_failed"
    rec = WORK / "caps_failed.json"
    env = dict(os.environ, LD_PRELOAD=cap, CRIP_IMAGE_CAP_ERROR="1", ASAN_OPTIONS=asan)
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-o", "pcm", "-D", out_dir, "-F", "{track}", "-L", "log",
                 "--diagnostics", rec, env=env)
    lines = ((out_dir / "log.log").read_text(errors="replace", encoding="utf-8")
             if (out_dir / "log.log").exists() else "").splitlines()
    if ec != 0 or "C2 errors:      unknown (capabilities query failed)" not in lines:
        got = [ln for ln in lines if ln.startswith("C2 errors:")]
        fail(f"drive_answers_as_answers: (c) exit {ec}, C2 errors: {got}")
    try:
        reasons = {tr["isrc_disc_reason"] for tr in
                   json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"]}
    except (OSError, ValueError, KeyError, TypeError) as e:
        reasons = {f"no record: {e}"}
    if reasons != {"the capabilities query failed"}:
        fail(f"drive_answers_as_answers: (c) the record's ISRC reasons are {reasons}")
    if "  Disc ISRC:     unknown (the capabilities query failed)" not in lines:
        fail("drive_answers_as_answers: (c) no track says its disc ISRC is unknown "
             "because the capabilities query failed")

    # (d) The media-change query: a change, and a query that failed, each
    # stopping the rip with exit 74 and its own line.
    for answer, line in (("1", "Drive media changed, stopping!"),
                         ("-1", "Drive media change query failed (libcdio error -1): "
                                "the drive stopped answering, so nothing more is "
                                "read; stopping!")):
        env = dict(os.environ, LD_PRELOAD=f"{cap} {bad}", CRIP_MEDIA_CHANGED=answer,
                   CRIP_BAD_PATH="basic.bin", CRIP_READ_DELAY_US="3000",
                   ASAN_OPTIONS=asan)
        out_dir = WORK / f"out_media_{answer}"
        ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                       "-P", "0", "-o", "pcm", "-D", out_dir, "-F", "{track}",
                       "-L", "log", env=env)
        said = [ln.strip() for ln in out.splitlines() if "media change" in ln.lower()]
        if ec != 74 or said != [line]:
            fail(f"drive_answers_as_answers: (d) answer {answer}: exit {ec}, "
                 f"lines {said}; want 74 and [{line!r}]")
        # The stop's `Error ripping:` names an I/O error, not the bad
        # argument it named until `.29` (Platterpus's round 38 lap 2 S12:
        # their run of 2026-11-03 lost its drive and read `Invalid
        # argument`). The text is the C library's, so it is read from it.
        errs = [ln.strip() for ln in out.splitlines()
                if ln.startswith("Error ripping: ")]
        want = f"Error ripping: {os.strerror(errno.EIO)}"
        if errs != [want]:
            fail(f"drive_answers_as_answers: (d) answer {answer}: "
                 f"`Error ripping:` lines {errs}; want [{want!r}]")


def sc_unknown_pregap_reasons_agree():
    """THE `Gaps:` LIST AND THE TRACK BLOCK GIVE AN UNKNOWN PREGAP ONE REASON.

    Our round 37 lap 1 S6, which Platterpus's lap 2 S4 accepted, renamed the
    reason a search gives when its bounds do not meet, from `sub-channel CRC
    mismatches` to `sub-channel search bounds did not meet`: round 36's run
    of 2026-10-28 showed the old words over a record in which no sector
    failed its CRC (our round 36 lap 16 S9). The track block's line is
    rendered by tests/logrender.c. The `Gaps:` list's is printed only after a
    search, and no image reaches the arm, since an image's sub-channel is
    unreadable: sc_gaps_unknown_pregap() holds that arm against the block on
    a rip. So this reads both reasons from the source, where both arms are
    literal strings, and holds them to each other and to the agreed words.
    """
    log_c = (ROOT / "src" / "cyanrip_log.c").read_text(encoding="utf-8")
    block = {}
    for src, reason in re.findall(r'pregap_source == (CYANRIP_PREGAP_SRC_ERR_\w+)\) \{'
                                  r'(?:[^{}]*?)"    Pregap LSN:  unknown \(([^)]+)\)\\n"',
                                  log_c, re.S):
        block[src] = reason
    # The `Gaps:` row is cyanrip_log_gap_not_found()'s since `.29`, in the
    # same file as the block, so tests/logrender.c can render it.
    m = re.search(r'"    pregap of track %i unknown \(%s\)\\n", t->number,\s*'
                  r't->pregap_source == (CYANRIP_PREGAP_SRC_ERR_\w+) \?\s*'
                  r'"([^"]+)" : "([^"]+)"\)', log_c)
    if len(block) != 2 or not m:
        fail(f"unknown_pregap_reasons_agree: found {len(block)} track-block "
             f"reasons and {'a' if m else 'no'} Gaps: line in the source, so "
             f"this test reads nothing it can compare")
        return
    other = ({"CYANRIP_PREGAP_SRC_ERR_READ", "CYANRIP_PREGAP_SRC_ERR_CRC"}
             - {m.group(1)}).pop()
    gaps = {m.group(1): m.group(2), other: m.group(3)}
    if gaps != block:
        fail(f"unknown_pregap_reasons_agree: the Gaps: list gives {gaps} and "
             f"the track block {block}")
    if block.get("CYANRIP_PREGAP_SRC_ERR_CRC") != "sub-channel search bounds did not meet":
        fail(f"unknown_pregap_reasons_agree: the bounds-did-not-meet arm reads "
             f"{block.get('CYANRIP_PREGAP_SRC_ERR_CRC')!r}, not the wording our "
             f"round 37 lap 1 S6 gave and Platterpus's lap 2 S4 accepted")


def sc_pregap_search_record_listed():
    """EVERY TRACK A SUB-CHANNEL SEARCH RAN ON HAS ITS RECORD IN EVERY LOG.

    Our round 36 lap 16 S10, which Platterpus's lap 17 S4 accepted, fixed
    within round 36 on our operator's word of 2026-10-28. `Pregap search:` was
    printed only in a ripped track's block, while `Gaps:` names every track,
    so on round 36's Full run of 2026-10-28 the 21 .27 logs that did not rip
    the reference disc's track 9 listed its pregap as unknown or 95 with
    nothing saying why. The `Pregap searches:` block after `Gaps:`
    gives each searched track's record, ripped or not.

    An image's sub-channel cannot be read, so basic.cue's track 2 is searched
    and its search fails. Its record is asserted against track 2's own block
    in a whole-disc rip, the line that predates this block, and must be the
    same in the block of that rip and of a rip of track 1 alone, the case
    that had none. Track 1 takes the lead-in, so no search runs on it and it
    must not be listed. cdda.nrg is the control: its pregaps come from the
    image's TOC, no search runs, and no block is printed.
    """
    def block(lines):
        if "Pregap searches:" not in lines:
            return None
        rows = []
        for line in lines[lines.index("Pregap searches:") + 1:]:
            if not line.startswith("    "):
                break
            rows.append(line)
        return rows

    full = WORK / "out_searches_full"
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
                 "-o", "pcm", "-D", full, "-F", "{track}", "-L", "log")
    text = (full / "log.log").read_text(errors="replace", encoding="utf-8") if (full / "log.log").exists() else ""
    m = re.search(r"^    Pregap search: (.+)$", text, re.M)
    if ec != 0 or not m or len(re.findall(r"^    Pregap search: ", text, re.M)) != 1:
        fail(f"pregap_search_record_listed: the whole-disc rip exited {ec} and its "
             f"track blocks do not carry exactly one search record, so this test "
             f"has nothing to check")
        return
    want = [f"    track 2: {m.group(1)}"]
    for name, extra in (("whole disc", None), ("track 1 alone", ["-l", "1"])):
        if extra is None:
            lines = text.splitlines()
        else:
            out = WORK / "out_searches_one"
            ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                         "-P", "0", *extra, "-o", "pcm", "-D", out, "-F",
                         "{track}", "-L", "log")
            lines = ((out / "log.log").read_text(errors="replace", encoding="utf-8")
                     if (out / "log.log").exists() else "").splitlines()
            if any(line.startswith("    Pregap search: ") for line in lines):
                fail(f"pregap_search_record_listed: {name}: a track block carries "
                     f"a search record, so this rip no longer leaves track 2 unripped")
        got = block(lines)
        if got is None:
            fail(f"pregap_search_record_listed: {name}: no `Pregap searches:` "
                 f"block, so track 2's search says nothing in this log")
        elif got != want:
            fail(f"pregap_search_record_listed: {name}: the block reads {got!r}, "
                 f"where track 2's own block gives {want!r}")
    _, out = crip("-d", WORK / "cdda.nrg", "-I", "-N", "-A", "-U", "-P", "0")
    if "frame pregap in track 2" not in out:
        fail("pregap_search_record_listed: control: cdda.nrg lists no pregap for "
             "track 2, so it no longer controls for a pregap the TOC gives")
    if "Pregap searches:" in out:
        fail("pregap_search_record_listed: control: cdda.nrg's pregaps come from "
             "its TOC, and a `Pregap searches:` block is printed")


def sc_spool_refusal():
    """A -Z RIP THAT CANNOT SPOOL SAYS SO, AT COLUMN 0, AND EXITS 1.

    Round 30, the -Z spool: each pass is written to a tmpfile() before the kept
    one is encoded, so a full disk now stops a -Z rip where it used to stop
    only the encode. tests/badsector.c's CRIP_NO_TMPFILE makes tmpfile() fail
    with ENOSPC. The rule this holds the new path to is the seam's: every fatal
    path prints a diagnosable line, at column 0, to a stream the caller
    captures, and no track that was not ripped says it was read.
    """
    needs_preload_shim("spool_refusal")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"spool_refusal: the shim was not built or not passed ({shim!r})")
        return
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_NO_TMPFILE="1",
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    # Both rip loops: every track, and the tracks -l lists. The first said
    # `Rip completed:  yes (0 of 2 tracks)` after a failed track, because it
    # broke out where the second aborts; found by this test in round 30.
    for name, extra in (("all", []), ("listed", ["-l", "1,2"])):
        out = WORK / f"out_spool_refusal_{name}"
        ec, stdout = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                          "-P", "0", "-Z", "2", "-r", "3", *extra, "-o", "pcm",
                          "-D", out, "-F", "{track}", "-L", "log", env=env)
        if ec != 1:
            fail(f"spool_refusal: {name}: a -Z rip that could not spool exited "
                 f"{ec}, not 1")
        want = "Error creating the -Z spool: No space left on device!"
        text = (out / "log.log").read_text(errors="replace", encoding="utf-8") if (out / "log.log").exists() else ""
        lines = text.splitlines()
        for where, body in (("the log", lines), ("stdout", stdout.splitlines())):
            if want not in body:
                fail(f"spool_refusal: {name}: {where} has no line {want!r} at "
                     f"column 0")
        if re.search(r"(?m)^Track \d+ read (?:with no error reported\.|"
                     r"successfully!)$", text):
            fail(f"spool_refusal: {name}: a track says it was read, and nothing was")
        footer = "Rip completed:  no (aborted, 0 of 2 tracks)"
        if footer not in lines:
            got = [ln for ln in lines if ln.startswith("Rip completed:")]
            fail(f"spool_refusal: {name}: the footer is not {footer!r}; got {got}")
        if not any(ln.startswith("Error ripping: ") for ln in lines):
            fail(f"spool_refusal: {name}: no `Error ripping:` line says the rip "
                 f"stopped on a track")


def sc_paranoia_skip():
    """A PARANOIA SKIP READS `with errors.`, THOUGH THE DRIVE REPORTED NONE.

    Round 30. The 2026-10-04 run on `.19` printed `Track 18 read successfully!`
    over 2,586 skips (docs/rig-2026-10-04-174a134/): the arm was decided by
    total_error_count alone, which moves only when the drive reports an error
    or returns no data, and a skip is neither. Reproduced with no drive:
    tests/badsector.c's flip mode returns different bytes for sector 100 on
    every read, at the default paranoia level, so paranoia can never verify
    it and skips. The drive half of the shim is never used, so nothing reaches
    total_error_count -- the hardware case exactly.

    Asserted against the log's own paranoia block, not against our wording
    alone: the arm must follow the SKIP counter of the same track. Track 2,
    which the shim leaves alone, is the in-run control, and a cycle of 2
    (A, B, A), which paranoia does verify, is the control for the flip itself.

    `Ripping errors:` COUNTS THE SKIPS TOO from round 30, by the operator's
    word of 2026-10-05, with a suffix saying how many of it are skips. Asserted
    against the disc block's `SKIP:`, which is printed from the counter itself,
    and against the --diagnostics record, which is written by a different file. The exit
    code stays the drive's -- 0 here -- and `ec != 0` below is that assertion:
    exiting 1 would make Platterpus skip the securing pass (crip_ripping_errors()
    says where), and that choice is theirs to answer in round 30 lap 9.
    """
    needs_preload_shim("paranoia_skip")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"paranoia_skip: the shim was not built or not passed ({shim!r})")
        return
    for cycle, want_skip in ((1000, True), (2, False)):
        out = WORK / f"out_paranoia_skip_{cycle}"
        count = WORK / f"paranoia_skip_{cycle}.count"
        diag = WORK / f"paranoia_skip_{cycle}.diagnostics.json"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                   CRIP_FLIP_SECTOR="100", CRIP_FLIP_CYCLE=str(cycle),
                   CRIP_FLIP_RUN="1", CRIP_FLIP_OUT=str(count),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, stdout = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                          "-r", "5", "-o", "pcm", "-D", out, "-F", "{track}",
                          "-L", "log", "--diagnostics", diag, env=env)
        if ec != 0:
            fail(f"paranoia_skip: cycle {cycle}: cyanrip exited {ec}; a rip whose "
                 f"only errors are skips exits as the drive's count says")
        flips = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
        if flips < 2:
            fail(f"paranoia_skip: cycle {cycle}: the shim varied {flips} read(s), "
                 f"so the sector did not change between reads")
            continue
        text = (out / "log.log").read_text(errors="replace", encoding="utf-8") if (out / "log.log").exists() else ""
        lines = text.splitlines()
        # The per-track paranoia rows are indented four spaces and the disc's
        # two, so a four-space SKIP row belongs to the outcome line above it.
        arms, skip_of, cur = {}, {}, None
        for ln in lines:
            m = re.match(r"^Track (\d+) (read with no error reported\.|"
                         r"read successfully!|read with errors\.)$", ln)
            if m:
                cur = int(m.group(1))
                arms[cur], skip_of[cur] = ln, 0
                continue
            m = re.match(r"^    SKIP:\s+(\d+)$", ln)
            if m and cur is not None:
                skip_of[cur] += int(m.group(1))
        for tr in (1, 2):
            if tr not in arms:
                fail(f"paranoia_skip: cycle {cycle}: no outcome line for track {tr}")
                continue
            skips, arm = skip_of[tr], arms[tr]
            if tr == 1 and want_skip and skips < 1:
                fail(f"paranoia_skip: cycle {cycle}: track 1's block records no "
                     f"SKIP, so this run does not reach the case it tests")
            if tr == 2 or not want_skip:
                if skips:
                    fail(f"paranoia_skip: cycle {cycle}: track {tr} skipped {skips} "
                         f"time(s) and is meant to be the control")
            want = (f"Track {tr} read with errors." if skips
                    else f"Track {tr} read with no error reported.")
            if arm != want:
                fail(f"paranoia_skip: cycle {cycle}: track {tr} with {skips} "
                     f"skip(s) printed {arm!r}, not {want!r}")
        m = re.search(r"^  SKIP:\s+(\d+)$", text, re.M)
        disc_skips = int(m.group(1)) if m else 0
        if want_skip and disc_skips < 1:
            fail(f"paranoia_skip: cycle {cycle}: the disc block records no SKIP")
        if not want_skip and disc_skips:
            fail(f"paranoia_skip: cycle {cycle}: the control skipped {disc_skips} time(s)")
        # The drive's count is 0 here, so the line is the disc block's SKIP,
        # named as its one part from `.36` (our round 43 lap 1 S7), where
        # `.35` wrote `(including N paranoia skips)`.
        want = (f"Ripping errors: {disc_skips} ({disc_skips} paranoia "
                f"skip{'' if disc_skips == 1 else 's'})" if disc_skips
                else "Ripping errors: 0")
        m = re.search(r"^Ripping errors:.*$", text, re.M)
        if not m or m.group(0) != want:
            fail(f"paranoia_skip: cycle {cycle}: printed "
                 f"{m.group(0) if m else 'no Ripping errors: line'!r}, not {want!r}")
        try:
            rec = json.loads(diag.read_text(encoding="utf-8"))["rip"]
            got = (rec["ripping_errors"], rec["paranoia_skips"])
        except (OSError, ValueError, KeyError, TypeError) as e:
            got = f"unreadable ({e})"
        if got != (disc_skips, disc_skips):
            fail(f"paranoia_skip: cycle {cycle}: the --diagnostics record says "
                 f"(ripping_errors, paranoia_skips) = {got}, not "
                 f"{(disc_skips, disc_skips)}")
        # The live progress line counts the same things as the disc's line.
        if (", errors - " in stdout) != bool(disc_skips):
            fail(f"paranoia_skip: cycle {cycle}: the progress line "
                 f"{'never' if disc_skips else 'did'} showed `errors - N` over "
                 f"{disc_skips} skip(s)")


def sc_repeat_resets_filter():
    """THE READ -Z KEEPS IS FILTERED AS IF IT WERE THE ONLY ONE.

    Found 2026-09-30 while fixing where loudness is measured. The filter and
    loudness graphs (dec_ctx) were made once per track, and cyanrip_reset_
    encoding() rebuilt only the encoders between passes. So when -Z encoded
    more than one pass, the kept pass began with the de-emphasis filter still
    holding the previous pass's state, and the per-track loudness graph held
    every encoded pass. It is reached whenever an encoded pass does not
    converge: the .19 Full run's track 5 read five times, encoding from the
    third.

    Measured here against an INDEPENDENT artifact: a single-pass rip whose one
    read is what the -Z rip's kept read was. tests/badsector.c flips sector
    100 on a schedule of A, A, B, B, A, so -Z 2 -r 5 encodes passes 3 to 5 and
    keeps pass 5, which reads A; the single pass reads A too. Their delivered
    audio must be identical. Before the fix it differed in 31 of its first 38
    sample frames, with the same EAC CRC32 in both logs, because the checksum
    is over the read buffer and the difference was the filter's.

    Since the -Z spool (round 30), no pass is encoded while it is read: the
    kept read is encoded once, from its spool, so the filter it meets is fresh
    by construction and cyanrip_reset_encoding() is gone. The schedule and the
    assertion are unchanged.
    """
    needs_preload_shim("repeat_resets_filter")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"repeat_resets_filter: the shim was not built or not passed ({shim!r})")
        return
    outs = {}
    for name, cycle, run, extra in (("z", 2, 2, ["-Z", "2", "-r", "5"]),
                                    ("one", 1, 1, [])):
        out = WORK / f"out_resets_{name}"
        count = WORK / f"resets_{name}.count"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                   CRIP_FLIP_SECTOR="100", CRIP_FLIP_CYCLE=str(cycle),
                   CRIP_FLIP_RUN=str(run), CRIP_FLIP_OUT=str(count),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-E", "-l", "1", "-o", "pcm", *extra,
                     "-D", out, "-F", "{track}", "-L", "log", env=env)
        if ec != 0:
            fail(f"repeat_resets_filter: {name}: cyanrip exited {ec}")
            return
        flips = int(count.read_text(encoding="utf-8").strip()) if count.exists() else 0
        want = 5 if name == "z" else 1
        if flips != want:
            fail(f"repeat_resets_filter: {name}: the shim varied {flips} reads, "
                 f"not {want}, so the passes did not read what this test assumes")
            return
        outs[name] = out
    log = (outs["z"] / "log.log").read_text(errors="replace", encoding="utf-8")
    if "  Secure re-read:  converged after 5 reads" not in log.splitlines():
        fail("repeat_resets_filter: the -Z rip did not converge on its fifth "
             "read, so its kept pass is not the one the single pass matches")
        return
    z, one = ((outs[n] / "1.pcm").read_bytes() for n in ("z", "one"))
    if len(z) != len(one) or not any(z):
        fail(f"repeat_resets_filter: {len(z)} and {len(one)} bytes, or silence, "
             f"so the comparison below would mean nothing")
        return
    if z != one:
        first = next(i for i in range(len(z)) if z[i] != one[i])
        n = sum(1 for i in range(0, len(z), 4) if z[i:i + 4] != one[i:i + 4])
        fail(f"repeat_resets_filter: the kept pass's delivered audio differs "
             f"from a single read of the same bytes in {n} sample frames, the "
             f"first at frame {first // 4}. The filter kept the previous "
             f"pass's state")


def sc_zr_refusal():
    """-Z N WITH -r OF N OR LESS IS REFUSED, BECAUSE IT CAN NEVER CONVERGE.

    ROUND 29 LAP 1 S40. `-Z N` converges when N + 1 whole-track reads agree,
    and -r stops re-reading after that many reads, counting the first, so `-Z
    N -r N` read every track N times and verified none, on any disc -- while
    each value was in range on its own. It is now refused before any disc is
    opened, with both values and a remedy that exists. Platterpus refuses the
    same pair at their argv chokepoint (their round 29 lap 2 S23).

    The boundary is asserted both ways, -r N refused and -r N + 1 accepted, so
    moving `<=` to `<` fails one of them. -Z INT32_MAX has no -r large enough,
    so its remedy must not name one: `-r` is capped at INT32_MAX.
    """
    base = ("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-I")
    cases = (
        (("-Z", "2", "-r", "2"), 64,
         "-Z 2 can never converge with -r 2: it needs 3 reads to agree, and -r 2 "
         "never allows that many. Use -r 3 or more!"),
        (("-Z", "1", "-r", "0"), 64,
         "-Z 1 can never converge with -r 0: it needs 2 reads to agree, and -r 0 "
         "never allows that many. Use -r 2 or more!"),
        (("-Z", "2147483647"), 64,
         "-Z 2147483647 can never converge with -r 10: it needs 2147483648 reads "
         "to agree, more than any -r allows. Use a smaller -Z!"),
        (("-Z", "2", "-r", "3"), 0, None),
        (("-Z", "0", "-r", "0"), 0, None),
    )
    for args, want_ec, want_line in cases:
        ec, out = crip(*base, *args)
        shown = " ".join(args)
        if ec != want_ec:
            fail(f"zr_refusal: {shown} exited {ec}, not {want_ec}")
        lines = out.splitlines()
        if want_line is not None and want_line not in lines:
            fail(f"zr_refusal: {shown} did not print, at column 0, {want_line!r}")
        if want_line is None and any("can never converge" in ln for ln in lines):
            fail(f"zr_refusal: {shown} can converge, and was refused")


def sc_abort_footer():
    """A run that ABORTS must still write a completion footer, and say so.

    ROUND 14, found on hardware. Platterpus cancelled a rip mid-track and their
    library audit reported *"the ripper's completion footer is absent -- the log
    was cut off"* on BOTH cancelled rips in their library. Every image test
    passed throughout.

    THE DEFECT. `cyanrip_log_finish_report()` sat immediately ABOVE the `end:`
    label in cyanrip_run(), and there are TWENTY-FOUR `goto end` sites in that
    function. Every one jumped past it, so any aborting run wrote a log with no
    `Ripping errors:`, no `Read stalls:`, no `Rip completed:` and no
    `Interrupted at:` -- and then `cyanrip_log_end()` signed that truncated body
    with a FUN512 as though it were a whole record.

    `sc_interrupt()` never caught it because a signal sets `quit_now` and the
    loop *breaks* and falls through to the footer; it does not `goto`. Two
    different routes out, and only the one nothing tested was broken.

    THE SECOND HALF, and it is why this test asserts the wording. Moving the
    footer where aborts reach it made `Rip completed:` print `yes (0 of N
    tracks)` on a run that ripped nothing -- because the only `no` was the
    signal case, so every abort fell to the `else`. A silent omission became a
    confident false claim, which is worse. The line now has three states and
    this pins the third.
    """
    out = WORK / "out_abort"
    # A refusal that lands AFTER the context is built, so a logfile exists and
    # the run reaches `end:` by a goto. `-t 99=...` names a track the disc does
    # not have. Chosen over the offset refusal deliberately: that one is gated
    # on a DRIVE capability an image driver never reports, so no fixture can
    # reach it -- which is exactly how this whole class stayed invisible.
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                 "-L", "log", "-M", "sheet", "-t", "99=title=Nope")
    if ec == 0:
        fail("abort_footer: the bad -t was accepted; this scenario no longer "
             "exercises an abort path and proves nothing")
        return
    log = out / "log.log"
    if not log.exists():
        fail("abort_footer: the aborting run wrote no logfile at all")
        return
    text = log.read_text(errors="replace", encoding="utf-8")

    # The footer, line by line. Named individually rather than swept, because
    # "some of the footer is present" is the state that shipped.
    for want in ("Ripping errors:", "Read stalls:", "Rip completed:",
                 "Log FUN512:"):
        if not re.search(rf"^{re.escape(want)}", text, re.M):
            fail(f"abort_footer: the aborting run's log has no {want!r} line. "
                 f"A log signed with a FUN512 but missing its completion "
                 f"footer is a truncated record that presents as a whole one.")

    m = re.search(r"^Rip completed:\s+(.*)$", text, re.M)
    if not m:
        return
    got = m.group(1).strip()
    if got.startswith("yes"):
        fail(f"abort_footer: an aborted run that ripped nothing reports "
             f"{got!r}. That is a false claim in an archival record -- the "
             f"third state exists so it does not have to be inferred.")
    elif "aborted" not in got:
        fail(f"abort_footer: expected the aborted state, got {got!r}")

    # And the FUN512 must still verify: the point is a COMPLETE short record,
    # not a log the ripper then disowns.
    vc, _ = crip("--verify-log", log)
    if vc != 0:
        fail(f"abort_footer: --verify-log exited {vc} on the aborted run's own "
             f"log; the record it wrote does not verify against the checksum "
             f"it wrote for it")


def sc_contract_composed():
    """A composed line's segments must combine the way P2 says they do.

    ROUND 14, found by writing docs/history/round-14-acceptance-spec.md against our own
    contract and noticing the document disagreed with the source.

    P2 printed one sentence under EVERY composed row -- *"Segment 0 is always
    present; the rest are appended conditionally"* -- and it was a hardcoded
    string in the generator, deriving nothing. It happens to be right for the
    progress line, whose segments really are `snprintf(buf + n, ...)` appends.
    It is flatly wrong for `Cache probe:`, whose nine segments are arms of a
    `switch` in cache_probe.c, each ending in `return` and each writing the
    WHOLE buffer -- so exactly one is ever emitted.

    That is not a cosmetic error. A consumer building a matcher from that
    sentence writes `segment0 + optional extras` and never matches a real probe
    result, and `Cache probe:` is the line round 14's T3 exists to exercise on a
    drive for the first time.

    ASSERTED AGAINST THE BINARY, not against the document, because comparing a
    generated claim to a second derivation of the same rule proves only that two
    of our own regexes agree. So: run the probe, take the line the binary
    actually wrote, and check it is ONE segment and not several concatenated.
    The image driver can only reach segment 0, which is a real limit and is
    stated rather than papered over -- but "the emitted line contains no other
    segment's text" is exactly the property the false sentence would break, and
    it is checkable on the one branch we can reach.
    """
    contract = (ROOT / "PROVIDER-CONTRACT.md").read_text(encoding="utf-8")

    # The cache_probe row, POSITIONALLY: from its own heading to the next
    # composed row's heading or the next section, whichever comes first. Not a
    # sweep of the whole document -- P2 has three composed rows and a check
    # satisfied by finding the right words *somewhere* is satisfied by the
    # document attributing them to the wrong row, which is a defect this
    # generator has already shipped once (a same-named buffer in another
    # function).
    start = re.search(r"^\*\*`cache_probe\.c:\d+`\*\*", contract, re.M)
    if not start:
        fail("contract_composed: P2 has no `cache_probe.c` composed row")
        return
    rest = contract[start.end():]
    end = re.search(r"^(\*\*`\S+\.c:\d+`\*\*|## )", rest, re.M)
    row = rest[:end.start()] if end else rest

    segs = re.findall(r"^\| \d+ \| `(.+?)` \|$", row, re.M)
    if len(segs) < 2:
        fail(f"contract_composed: P2 lists {len(segs)} cache-probe segment(s); "
             "a row with fewer than two cannot express how they combine")
        return

    if "ALTERNATE" not in row:
        fail("contract_composed: P2 does not say the cache-probe segments "
             "ALTERNATE. They are arms of "
             "a switch that each write the whole buffer, so exactly one is "
             "emitted -- a consumer told otherwise builds a concatenation "
             "matcher that never matches.")

    ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "--cache-probe", "-I")
    if ec != 0:
        fail(f"contract_composed: --cache-probe -I exited {ec}")
        return
    line = next((l for l in log.splitlines() if l.startswith("Cache probe:")),
                None)
    if line is None:
        fail("contract_composed: --cache-probe -I emitted no `Cache probe:` line")
        return
    value = line.split(":", 1)[1].strip()

    # The literal head of each segment -- everything before its first
    # conversion -- is what a concatenation would leave visible. Compare on
    # those rather than on whole formats, which carry %-specifiers the run
    # has already substituted.
    heads = [s.split("%")[0].strip() for s in segs]
    present = [h for h in heads if h and h in value]
    if len(present) != 1:
        fail(f"contract_composed: the emitted line {value!r} contains "
             f"{len(present)} segment head(s) {present!r}. Exactly one segment "
             "is emitted per call, so more than one means they concatenated "
             "and P2's structural claim is wrong; none means the segment table "
             "no longer describes what the binary writes.")

    # `.36`'s `Ripping errors:` is composed a part at a time in cyanrip_log.c
    # (our round 43 lap 1 S7), which the generator's two-file list left out,
    # so P2 read a bare `%s`. Its row, found by its prefix, must give the
    # count and then its fourteen parts in order, each written at an
    # offset, singular with its `%s` empty and plural with it `s`: held to
    # the lap's table above, not to the source.
    start = re.search(r"^Fixed prefix: `Ripping errors: `$", contract, re.M)
    if not start:
        fail("contract_composed: P2a has no composed `Ripping errors: ` row")
        return
    rest = contract[start.end():]
    end = re.search(r"^(\*\*`\S+\.c:\d+`\*\*|## )", rest, re.M)
    row = rest[:end.start()] if end else rest
    segs = re.findall(r"^\| \d+ \| `(.+?)` \|$", row, re.M)
    names = [re.sub(r"^%s%(?:i|llu) ", "", s) for s in segs[1:-1]]
    got = [(n.replace("%s", ""), n.replace("%s", "s")) for n in names]
    if segs[:1] != ["%llu"] or segs[-1:] != [")"] or \
            got != list(RIPPING_ERROR_PARTS):
        fail(f"contract_composed: the `Ripping errors: ` row's segments are "
             f"{segs!r}, not the count, its fourteen parts in order, and `)`")
    want = (f"**Mixed: segment(s) 0 replace the buffer, "
            f"{', '.join(str(i) for i in range(1, len(segs)))} extend it.**")
    if want not in row.splitlines():
        fail(f"contract_composed: the `Ripping errors: ` row does not say "
             f"{want!r}: the count writes the buffer, and each part extends it")


def sc_diag_repeated_flag():
    """A repeated `-j` writes ONE record, to the last path, and says so.

    ROUND 16 FOUND THIS ON HARDWARE, and it is the clearest case yet of a
    finding and its diagnosis failing independently. Platterpus's 2026-09-07
    acceptance run reported, seven times, that "cyanrip wrote no -j
    diagnostics record". It had written one. Their rig-check passed
    `-j <probe path>` and their argv builder appended its own
    `-j cyanrip-diagnostics.json`; the record went to the second and their
    check watched the first.

    Underneath was a real defect of ours. The pre-pass in main() took the
    FIRST -j and broke; genopt takes the LAST. So a repeated --diagnostics armed two
    sinks and WHICH ONE RECEIVED THE RECORD DEPENDED ON WHEN THE PROCESS
    DIED -- before genopt, the first; after, the second. The pre-pass exists
    for deaths in exactly that window.

    FOUR ASSERTIONS, AND THE THIRD IS WHY THIS IS NOT ONE. A test that only
    checked "the announcement appears" would pass against a binary that
    printed it unconditionally, which is the pattern-matches-both-branches
    failure. So a single -j must NOT produce the line.
    """
    a = WORK / "diag_first.json"
    b = WORK / "diag_last.json"
    for f in (a, b):
        if f.exists():
            f.unlink()

    # -I lists the disc and writes no audio; it needs no network and no drive.
    ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-I", "--diagnostics", a, "--diagnostics", b)

    # 1. The last path wins, and it is the ONLY file written.
    if not b.exists():
        fail(f"diag_repeated_flag: the last --diagnostics path was not written (exit {ec})")
        return
    if a.exists():
        fail("diag_repeated_flag: BOTH --diagnostics paths were written. One flag, one "
             "record: two sinks is how a consumer ends up watching the wrong "
             "file, which is the round-16 finding this pins")
        return

    # 2. The announcement names the count and the winning path, at column 0.
    want = f'--diagnostics given 2 times; the diagnostics record goes to the last one: "{b}"'
    if want not in out:
        fail("diag_repeated_flag: a repeated --diagnostics was accepted silently. A "
             f"discarded sink a caller is watching must be said out loud.\n"
             f"    wanted: {want}\n    output: {out[:400]}")
        return

    # 3. A single -j must NOT print it, or the check above proves nothing.
    single = WORK / "diag_single.json"
    if single.exists():
        single.unlink()
    _, out1 = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-I", "--diagnostics", single)
    if "--diagnostics given" in out1:
        fail("diag_repeated_flag: the announcement is printed for a SINGLE "
             "-j too, so it distinguishes nothing")
        return

    # 4. It reaches the record as well as the terminal -- that is why it is
    # emitted after crip_diag_enable() rather than before it.
    try:
        rec = json.loads(b.read_text(encoding="utf-8"))
    except ValueError as e:
        fail(f"diag_repeated_flag: the record is not JSON: {e}")
        return
    if not any("--diagnostics given 2 times" in m for m in rec.get("messages", [])):
        fail("diag_repeated_flag: the announcement never reached the record. "
             "A run whose only artifact is this file must carry it, or the "
             "one reader who cannot see the terminal cannot see it at all")


def sc_contract_diagnostics():
    """Every field a real `-j` record contains must be in P8b.

    Same shape and same reason as sc_contract_exit_codes(): the generator reads
    source and reads committed sample records, and can only be as right as its
    parsing of both. This runs the binary and asserts the document is a superset
    of what actually came back. Seam rule S-9.

    SUPERSET, NOT EQUALITY, and the asymmetry is deliberate. A field P8b
    declares that no invocation here reaches is not a defect -- most of the
    record needs a disc. A field the binary emits and P8b omits is a consumer
    told the wrong thing, and that is the only direction that hurts.

    THE RIP IS THE POINT. The generator's own four records include two that it
    produces from the argument table and two that are committed artifacts, so a
    field added to the rip path would go into P8b and into the samples together
    and agree with itself. This rips a real image, which is a fifth record
    nothing in the generator has seen.
    """
    contract = ROOT / "PROVIDER-CONTRACT.md"
    if not contract.exists():
        fail("contract_diagnostics: PROVIDER-CONTRACT.md is missing")
        return

    text = contract.read_text(encoding="utf-8")
    section = re.search(r"^### P8b .*?(?=^### P8c )", text, re.M | re.S)
    if not section:
        fail("contract_diagnostics: no P8b section -- the diagnostics record "
             "is a surface a consumer parses and the contract must describe it")
        return

    declared = set(re.findall(r"^\| `([A-Za-z_][^`]*)` \|", section.group(0),
                              re.M))
    if not declared:
        fail("contract_diagnostics: P8b lists no fields at all -- a check that "
             "can be satisfied by finding nothing is the failure it guards")
        return

    diag = WORK / "cd.json"
    out = WORK / "out_cd"
    ec, _ = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                 "-P", "0", "-o", "flac", "-D", out, "-F", "{track}",
                 "-L", "log", "-M", "sheet", "--diagnostics", diag)
    if ec != 0:
        fail(f"contract_diagnostics: the rip exited {ec}")
        return
    if not diag.exists():
        fail("contract_diagnostics: no record was written")
        return

    record = json.loads(diag.read_text(encoding="utf-8"))

    def walk(node, path, acc):
        if isinstance(node, dict):
            for k, v in node.items():
                p = f"{path}.{k}" if path else k
                acc.add(p)
                walk(v, p, acc)
        elif isinstance(node, list):
            for v in node:
                walk(v, path + "[]", acc)

    observed = set()
    walk(record, "", observed)
    if len(observed) < 10:
        fail(f"contract_diagnostics: the record has only {len(observed)} "
             f"fields ({sorted(observed)}) -- too few to discriminate")
        return

    missing = sorted(observed - declared)
    if missing:
        fail(f"contract_diagnostics: the binary emitted {missing} and P8b does "
             f"not declare them. P8b declares {len(declared)} fields. A "
             f"generated contract that omits a field the record carries tells "
             f"a consumer the wrong thing about a surface it parses")

    # And the schema string P8a names must be the one the record carries: two
    # places stating one fact, so they are compared rather than each asserted.
    m = re.search(r'emits `"schema": "([^"]+)"`', text)
    if not m:
        fail("contract_diagnostics: P8a names no schema string")
    elif record.get("schema") != m.group(1):
        fail(f"contract_diagnostics: the record says schema "
             f"{record.get('schema')!r} and P8a says {m.group(1)!r}")


def sc_invalid_end_lsn_tears_down():
    """`CDIO returned invalid track N end LSN` tears the context down (US-30).

    Our round 43 lap 1 S61. The refusal in cyanrip_ctx_init()'s track loop
    returned bare, where `Invalid number of tracks:`, `Invalid TOC:` and both
    `Invalid pregap:` lines call cyanrip_ctx_end() first, which frees the
    context and closes the drive. No image libcdio reads gives a track other
    than the last an end it cannot place, so tests/imagecap.c answers
    cdio_get_track_last_lsn() for track 1 with CDIO_INVALID_LSN.

    The refusal's line and its exit, 74, are the same before and after; what
    changed is the teardown, which no line reports, so it is read from the
    memory checker. Memcheck on a build of `.35`'s source, 2026-11-30: 651,920
    bytes definitely lost in one block, the context, and none with the
    teardown. LeakSanitizer in an ASan build; UNPROBED with neither.
    """
    needs_preload_shim("invalid_end_lsn_tears_down")
    shim = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"invalid_end_lsn_tears_down: the shim was not built or not "
             f"passed ({shim!r})")
        return
    out = WORK / "out_end_lsn"
    argv = ["-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0", "-o", "flac",
            "-D", out, "-L", "log", "-M", "sheet"]
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_INVALID_END_LSN="1",
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    want = "CDIO returned invalid track 1 end LSN"

    ec, log = crip(*argv, env=env)
    lines = log.splitlines()
    if want not in lines:
        fail(f"invalid_end_lsn_tears_down: no line {want!r}, so the shim did "
             f"not reach the refusal and nothing below is tested")
        return
    if ec != 74:
        fail(f"invalid_end_lsn_tears_down: exit {ec}, where the drive's other "
             f"refusals in cyanrip_ctx_init() exit 74")
    if out.exists():
        fail("invalid_end_lsn_tears_down: the refusal made the output folder")

    binary = Path(CRIP).read_bytes()
    if SANITIZED:
        if "LeakSanitizer" in log:
            fail("invalid_end_lsn_tears_down: LeakSanitizer reports a leak on "
                 "the refusal, so the context was not torn down: "
                 f"{[ln for ln in lines if 'Sanitizer' in ln][:2]}")
        return
    if b"__tsan_init" in binary or not shutil.which("valgrind"):
        unprobed("invalid_end_lsn_tears_down: the teardown is read from a "
                 "memory checker, and this build has neither ASan nor a "
                 "valgrind beside it that can run it")
        return
    r = subprocess.run(["valgrind", "--leak-check=full",
                        "--errors-for-leak-kinds=definite",
                        "--error-exitcode=99", CRIP, *map(str, argv)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       env=env, timeout=300)
    vout = r.stdout.decode(errors="replace")
    verr = r.stderr.decode(errors="replace")
    if want not in vout.splitlines() or "ERROR SUMMARY" not in verr:
        fail("invalid_end_lsn_tears_down: under memcheck the run did not "
             f"reach the refusal, exit {r.returncode}: "
             f"{verr.splitlines()[-3:]}")
        return
    lost = re.search(r"definitely lost: ([\d,]+) bytes", verr)
    if r.returncode == 99 or (lost and lost.group(1) != "0") or \
            (not lost and "no leaks are possible" not in verr):
        fail(f"invalid_end_lsn_tears_down: memcheck finds "
             f"{lost.group(0) if lost else 'no leak summary'} on the refusal "
             f"(exit {r.returncode}), so the context was left behind, and "
             f"with it the open drive")
    elif r.returncode != 74:
        fail(f"invalid_end_lsn_tears_down: exit {r.returncode} under memcheck")


def sc_diagnostics_path_refused():
    """An unwritable `--diagnostics` path is refused before the drive opens.

    UX F16: our round 42 lap 1 S18 and S19, which Platterpus's lap 2 S11
    accepted, amending their round 36 lap 15 S7 for the open only. `.35`
    found the path only at exit, after the rip: it ripped the disc, exited 0
    and said `Couldn't open diagnostics path "…" for writing!` on stderr.

    Each refusal is held to: exit 64; the agreed line, word for word, with the
    reason the C library gives for that errno, read here from Python's
    os.strerror() rather than from the binary; that line and nothing else,
    so no drive was opened (`Opening drive...` and libcdio's `Checking ...
    for cdrom` never print) and the stderr line at exit is not added; no
    output folder; and nothing made at the path. A missing folder and a
    folder as the path are the two reasons a run here can reach as root.

    A write that fails at the end stays exit 0 with its stderr line, as their
    S7 has it: `/dev/full` opens, so it passes the check, and its write fails.
    """
    def run(path, out):
        return crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                    "-o", "flac", "-D", out, "-L", "log", "-M", "sheet",
                    "--diagnostics", path)

    nodir = WORK / "diag_nodir"
    for name, path, err in (("a missing folder", nodir / "rec.json", errno.ENOENT),
                            ("a folder", WORK, errno.EISDIR)):
        out = WORK / f"out_diag_refused_{err}"
        before = sorted(p.name for p in WORK.iterdir())
        ec, log = run(path, out)
        want = (f'Couldn\'t open diagnostics path "{path}" for writing: '
                f'{os.strerror(err)}! Nothing was read; name a writable path, '
                f'or leave out --diagnostics.')
        if ec != 64:
            fail(f"diagnostics_path_refused: {name}: exit {ec}, not 64")
        if log.splitlines() != [want]:
            fail(f"diagnostics_path_refused: {name}: printed "
                 f"{log.splitlines()[:4]!r}, where the one line {want!r} is "
                 f"agreed, and nothing after it, since no drive opens")
        if out.exists():
            fail(f"diagnostics_path_refused: {name}: the refusal made the "
                 f"output folder")
        if nodir.exists() or sorted(p.name for p in WORK.iterdir()) != before:
            fail(f"diagnostics_path_refused: {name}: the refusal left "
                 f"something at or beside the path")

    full = Path("/dev/full")
    if not full.exists():
        unprobed("diagnostics_path_refused: no /dev/full here, so a record "
                 "that opens and cannot be written is not run")
        return
    r = subprocess.run([CRIP, "-d", str(WORK / "basic.cue"), "-N", "-A", "-U",
                        "-s", "0", "-I", "--diagnostics", str(full)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    want = (f'Couldn\'t write diagnostics path "{full}": '
            f'{os.strerror(errno.ENOSPC)}!')
    if r.returncode != 0:
        fail(f"diagnostics_path_refused: /dev/full: exit {r.returncode}; a "
             f"record lost at the end stays exit 0")
    if r.stderr.decode(errors="replace").splitlines() != [want]:
        fail(f"diagnostics_path_refused: /dev/full: stderr "
             f"{r.stderr.decode(errors='replace').splitlines()!r}, not "
             f"[{want!r}]")
    if "Opening drive..." not in r.stdout.decode(errors="replace").splitlines():
        fail("diagnostics_path_refused: /dev/full: the run did not open the "
             "drive, so the check refused a path that opens")


def sc_musicbrainz_exit_codes():
    """How a MusicBrainz lookup ends decides the exit code, and neither way
    of stopping is a ripping error (UX F2).

    Our round 42 lap 1 S16 and S17, which Platterpus's lap 2 S10 accepted.
    `.35` ended every one of these at exit 1 with `Ripping errors: 1`, though
    nothing was read. Now a disc MusicBrainz answered for and the run cannot
    use without -a or -t, -N or -R is refused at 64, as `Offset is unset!`
    is, and a lookup that failed exits 1; each prints `Ripping errors: 0`, and
    every line of the lookup's stays word for word.

    Every other scenario passes -N, so tests/fakemb.c answers here, with no
    network: `notfound` as MusicBrainz's 404 for the DiscID, `stub` as an
    answer holding no disc, and `fail` as a lookup that reached nothing. The
    exit code is the operating system's, not a line of ours; the marker file
    says the shim answered, so a run that never asked proves nothing. And a
    control: not found with -a given goes on, as it did, and rips.
    """
    needs_preload_shim("musicbrainz_exit_codes")
    shim = os.environ.get("CYANRIP_FAKEMB_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"musicbrainz_exit_codes: the shim was not built or not passed "
             f"({shim!r})")
        return
    cases = (
        ("notfound", (), 64,
         ["Unable to find release info for this CD, and metadata hasn't been "
          "manually added!",
          "To continue add metadata via -a or -t, or ignore via -N!"]),
        ("stub", (), 64,
         ["MusicBrainz lookup failed, but DiscID has a matching stub, consider "
          "verifying the data and creating a release here:",
          "To continue add metadata via -a or -t, or ignore via -N!"]),
        ("fail", (), 1,
         ["MusicBrainz query failed: no network (tests/fakemb.c)",
          "MusicBrainz lookup failed, try again later, or disable it via -N"]),
        ("notfound", ("-a", "album=Kept"), 0,
         ["Unable to find metadata for this CD, but metadata has been "
          "manually specified, continuing."]),
    )
    for mode, extra, want_ec, want_lines in cases:
        name = f"{mode}{' with -a' if extra else ''}"
        out = WORK / f"out_mb_{mode}_{len(extra)}"
        rec = WORK / f"mb_{mode}_{len(extra)}.json"
        mark = WORK / f"mb_{mode}_{len(extra)}.mark"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_FAKEMB=mode,
                   CRIP_FAKEMB_OUT=str(mark),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, log = crip("-d", WORK / "basic.cue", "-A", "-U", "-s", "0",
                       *extra, "-o", "flac", "-D", out, "-F", "{track}",
                       "-L", "log", "-M", "sheet", "--diagnostics", rec, env=env)
        lines = log.splitlines()
        if not mark.exists():
            fail(f"musicbrainz_exit_codes: {name}: the shim answered no query, "
                 f"so nothing below is tested")
            continue
        if ec != want_ec:
            fail(f"musicbrainz_exit_codes: {name}: exit {ec}, not {want_ec}")
        for want in want_lines:
            if want not in lines:
                fail(f"musicbrainz_exit_codes: {name}: no line {want!r}")
        errs = [ln for ln in lines if ln.startswith("Ripping errors:")]
        if errs != ["Ripping errors: 0"]:
            fail(f"musicbrainz_exit_codes: {name}: {errs!r}; nothing was read, "
                 f"so `Ripping errors: 0`")
        try:
            got = json.loads(rec.read_text(encoding="utf-8"))
            got = (got["exit_code"], got["rip"]["ripping_errors"])
        except (OSError, ValueError, KeyError, TypeError) as e:
            got = f"unreadable ({e})"
        if got != (ec, 0):
            fail(f"musicbrainz_exit_codes: {name}: the record says "
                 f"(exit_code, ripping_errors) {got!r}, the run ({ec}, 0)")
        made = sorted(p.name for p in out.iterdir()) if out.exists() else []
        if want_ec and made:
            fail(f"musicbrainz_exit_codes: {name}: a refusal before any read "
                 f"left {made}")
        if not want_ec and made != ["1.flac", "2.flac", "log.log", "sheet.cue"]:
            fail(f"musicbrainz_exit_codes: {name}: the rip that goes on left "
                 f"{made}")


def musicbrainz_answer(discid, nb_discs):
    """What MusicBrainz answers for a DiscID on one release of so many discs,
    two tracks on each, the DiscID attached to the first."""
    media = "".join(
        f"<medium><position>{d}</position><format>CD</format>"
        + (f'<disc-list count="1"><disc id="{discid}"/></disc-list>' if d == 1 else "")
        + '<track-list count="2" offset="0">' + "".join(
            f'<track id="track-{d}-{t}"><position>{t}</position><title>Disc {d} song {t}</title>'
            f'<recording id="recording-{d}-{t}"><title>unused</title></recording></track>'
            for t in (1, 2))
        + "</track-list></medium>" for d in range(1, nb_discs + 1))
    release = ('<release id="release-1"><title>An album</title><artist-credit><name-credit>'
               '<artist id="artist-1"><name>Somebody</name></artist></name-credit></artist-credit>'
               f'<medium-list count="{nb_discs}">{media}</medium-list></release>')
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<metadata xmlns="http://musicbrainz.org/ns/mmd-2.0#">' + (
                f'<disc id="{discid}"><release-list count="1">{release}</release-list></disc>'
                if discid else release) + "</metadata>").encode("utf-8")


def rip_with_musicbrainz(name, nb_discs, *extra):
    """Rip basic.cue with its MusicBrainz lookup answered by a loopback server
    of this file's own: libmusicbrainz5 asks through `http_proxy`, so the
    library itself fetches and reads the answer, and nothing leaves the
    machine. Returns (exit, output, the paths asked for, out folder)."""
    import http.server
    import threading
    asked = []

    class MusicBrainz(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            by_disc = re.search(r"/ws/2/discid/([^/?]+)", self.path)
            body = musicbrainz_answer(by_disc and by_disc[1], nb_discs)
            self.send_response(200)
            self.send_header("Content-Type", "application/xml; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), MusicBrainz)
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    out = WORK / f"out_{name}"
    shutil.rmtree(out, ignore_errors=True)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["http_proxy"] = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        ec, log = crip("-d", WORK / "basic.cue", "-A", "-U", "-s", "0", "-o", "flac",
                       *extra, "-D", out, "-F", "{track}", "-L", "log", env=env)
    finally:
        server.shutdown()
        server.server_close()
    return ec, log, asked, out


def sc_musicbrainz_disc_number():
    """-c PAST THE RELEASE'S DISCS IS REFUSED, HOWEVER THE RELEASE WAS FOUND.

    A release found by the disc's own DiscID was given to the code that reads
    its discs and tracks, and what that returned was dropped, so `-c 3` on a
    release of two discs printed `Invalid disc number 3` and ripped the whole
    disc with every track `Unknown track`, at exit 0. By -R's ID the same was
    refused. Found by our owner's session that keeps the skills, 2026-12-28.

    The answer comes from a server here through the library itself, so the
    controls also prove what no scenario had: a found release's titles in the
    files, of the disc the DiscID names and of the one -c does.
    """
    cases = (("found", 2, (), 0, "Disc 1 song"),
             ("c1", 2, ("-c", "1"), 0, "Disc 1 song"),
             ("c2", 2, ("-c", "2"), 0, "Disc 2 song"),
             ("c3", 2, ("-c", "3"), 64, None),
             ("c2_of_one", 1, ("-c", "2"), 64, None),
             ("index_c3", 2, ("-R", "1", "-c", "3"), 64, None),
             ("listed_id_c3", 2, ("-R", "release-1", "-c", "3"), 64, None),
             ("other_id_c3", 2, ("-R", "release-2", "-c", "3"), 64, None),
             ("album_given_c3", 2, ("-a", "album=Kept", "-c", "3"), 64, None))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        ripped = list(pool.map(lambda c: rip_with_musicbrainz(f"mb_{c[0]}", c[1], *c[2]), cases))
    for (name, nb_discs, extra, want_ec, want_title), (ec, log, asked, out) in zip(
            cases, ripped, strict=True):
        if not asked or "Found MusicBrainz release: An album - Somebody" not in log:
            fail(f"musicbrainz_disc_number: {name}: the server was asked {asked}, and the "
                 f"release was not found, so nothing is tested")
            continue
        if ec != want_ec:
            fail(f"musicbrainz_disc_number: {name}: exit {ec}, not {want_ec}")
        made = sorted(p.name for p in out.iterdir()) if out.exists() else []
        if want_title is None:
            number = extra[-1]
            refusal = f"Invalid disc number {number}, release only has {nb_discs} CDs"
            if refusal not in log.splitlines():
                fail(f"musicbrainz_disc_number: {name}: no line {refusal!r}")
            if made:
                fail(f"musicbrainz_disc_number: {name}: a refusal before any read left {made}")
            continue
        titles = [probe(out / f"{t}.flac", "-show_entries", "format_tags=title")
                  for t in (1, 2)] if made else []
        if titles != [f"{want_title} {t}" for t in (1, 2)]:
            fail(f"musicbrainz_disc_number: {name}: the files' titles are {titles}")


def sc_user_agent_names_this_fork():
    """EVERY SERVICE IS TOLD THIS FORK'S REPOSITORY IN THE USER-AGENT (US-71).

    Upstream's code sent `cyanrip/<version> ( https://github.com/cyanreg/cyanrip )`
    to AccurateRip, AcoustID, the Cover Art Archive and MusicBrainz:
    upstream's address beside this fork's `+platterpus.N` version. Each now
    sends meson.build's PROJECT_USER_AGENT. The version wanted is
    meson.build's, and the address is written here, not read from the build.
    Each is caught where it can be:

      * the Cover Art Archive's, on the wire. One function fetches the
        Archive's covers and -C's URLs (coverart.c, fetch_image()), so -C
        names a URL on rip_with_url_cover()'s loopback server, which keeps
        each User-Agent header libcurl sent and serves the fixture's cover;
      * AccurateRip's, as libcurl is given it, by tests/fakear.c, which
        answers the lookup and writes each beside the URL it went with;
      * MusicBrainz's, as libmusicbrainz5 is given it, by tests/fakemb.c,
        which answers the query `notfound`, and -a lets the rip go on;
      * AcoustID's, in the source only, and UNPROBED at run time: a
        submission needs a build with libchromaprint, which CI's builds do
        not have, and a disc AccurateRip knows, with MusicBrainz's recording
        IDs. So every CURLOPT_USERAGENT and mb5_query_new() in src/'s code
        must take PROJECT_USER_AGENT, the name the three above were caught
        sending through.
    """
    fork = "https://github.com/rmccann-hub/cyanrip"
    m = re.search(r"^\s*version:\s*'([^']+)'",
                  (ROOT / "meson.build").read_text(encoding="utf-8"), re.M)
    if not m:
        fail("user_agent_names_this_fork: no version in meson.build")
        return
    want = f"cyanrip/{m.group(1)} ( {fork} )"

    # The source: every call that gives a service its User-Agent, in code,
    # comments and literals emptied, so a literal argument reads as ""
    sites = []
    for path in sorted((ROOT / "src").glob("*.c")):
        code = _strip_c_comments(path.read_text(encoding="utf-8", errors="replace"))
        for c in re.finditer(r"\bCURLOPT_USERAGENT\s*,\s*([^)]*)\)"
                             r"|\bmb5_query_new\s*\(\s*([^,)]*)", code):
            sites.append((path.name, (c.group(1) or c.group(2)).strip()))
    if len(sites) < 4 or "acoustid.c" not in {f for f, _ in sites}:
        fail(f"user_agent_names_this_fork: found {sites} in src/, want at "
             f"least the four services' calls, AcoustID's among them -- the "
             f"scan is broken, not the code")
    for f, arg in sites:
        if arg != "PROJECT_USER_AGENT":
            fail(f"user_agent_names_this_fork: src/{f} gives a User-Agent of "
                 f"{arg!r}, not PROJECT_USER_AGENT")
    unprobed("user_agent_names_this_fork: AcoustID's User-Agent at run time, "
             "which needs libchromaprint and a disc AccurateRip knows; its "
             "call is held to PROJECT_USER_AGENT in the source only")

    # The Cover Art Archive's fetch, on the wire
    ec, _, heard, out = rip_with_url_cover("user_agent_cover")
    if heard != [[want]]:
        fail(f"user_agent_names_this_fork: the cover's fetch sent User-Agent "
             f"{heard!r}, want [[{want!r}]] (exit {ec})")
    elif ec != 0 or not (out / "Front.png").exists():
        fail(f"user_agent_names_this_fork: the rip with a fetched cover exited "
             f"{ec}, saving {sorted(p.name for p in out.iterdir()) if out.exists() else []}")
    else:
        note(f"user_agent_names_this_fork: the cover's fetch sent {want!r}")

    # AccurateRip's and MusicBrainz's, as their libraries are given them
    if os.environ.get("CYANRIP_PRELOAD_SHIMS") == "0":
        unprobed("user_agent_names_this_fork: AccurateRip's and MusicBrainz's "
                 "User-Agent, caught by LD_PRELOAD shims, which this "
                 "platform's loader does not honour")
        return
    ar, mb = (os.environ.get("CYANRIP_FAKEAR_SHIM"),
              os.environ.get("CYANRIP_FAKEMB_SHIM"))
    if not ar or not Path(ar).exists() or not mb or not Path(mb).exists():
        fail(f"user_agent_names_this_fork: the shims were not built or not "
             f"passed ({ar!r}, {mb!r})")
        return
    ar_out, mb_out = WORK / "user_agent.ar", WORK / "user_agent.mb"
    out = WORK / "out_user_agent_lookups"
    env = dict(os.environ, LD_PRELOAD=f"{ar}:{mb}", CRIP_FAKEAR_UA=str(ar_out),
               CRIP_FAKEMB="notfound", CRIP_FAKEMB_UA=str(mb_out),
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")
    ec, log = crip("-d", WORK / "basic.cue", "-a", "album=Kept", "-U", "-s", "0",
                   "-o", "flac", "-D", out, "-F", "{track}", "-L", "log", env=env)
    sent = [ln.split("\t") for ln in
            (ar_out.read_text(encoding="utf-8").splitlines() if ar_out.exists() else [])]
    if (not sent or any(len(s) != 2 for s in sent)
            or any(not s[0].startswith("https://www.accuraterip.com/") for s in sent)):
        fail(f"user_agent_names_this_fork: the shim kept {sent!r}, want each "
             f"User-Agent beside an AccurateRip URL (exit {ec})")
    elif any(s[1] != want for s in sent):
        fail(f"user_agent_names_this_fork: AccurateRip was sent "
             f"{sorted({s[1] for s in sent})!r}, want {want!r}")
    else:
        note(f"user_agent_names_this_fork: {len(sent)} AccurateRip lookup(s) "
             f"sent {want!r}")
    given = mb_out.read_text(encoding="utf-8").splitlines() if mb_out.exists() else []
    if given != [want]:
        fail(f"user_agent_names_this_fork: MusicBrainz was given {given!r}, "
             f"want [{want!r}] (exit {ec})")
    else:
        note(f"user_agent_names_this_fork: MusicBrainz was given {want!r}")


def sc_ripping_errors_name_their_cause():
    """`Ripping errors:` names the part of its count each error belongs to.

    Our round 43 lap 1 S7, which Platterpus's round 42 lap 2 S7 and S8
    accepted: the count, then each part that is not zero, in S7's order,
    plural, and singular at 1. Every increment names its cause where it is
    made (crip_count_error()), and tests/logrender.c holds the rendering of
    all fourteen; this holds two causes from a run, each against the refusal's
    own line, which the code that counted it printed, and the exit code.

      * `-t 9=...` on a two-track disc is refused after the log opens:
        `Invalid track number 9, list has 2 tracks!`, exit 64, and the log's
        `Ripping errors: 1 (1 argument refused)`.
      * A cover that cannot be opened ends the run before the log opens, so
        the footer is the terminal's: `Unable to open "…": <reason>!`, exit 1,
        and `Ripping errors: 1 (1 cover art load failed)`.
    """
    out = WORK / "out_cause_argument"
    ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-t", "9=title=x", "-o", "flac", "-D", out, "-L", "log",
                   "-M", "sheet")
    text = (out / "log.log").read_text(encoding="utf-8", errors="replace") \
        if (out / "log.log").exists() else ""
    lines = text.splitlines()
    if "Invalid track number 9, list has 2 tracks!" not in lines:
        fail("ripping_errors_name_their_cause: -t 9: the log has no refusal "
             "line, so the run did not reach the count under test")
    if ec != 64:
        fail(f"ripping_errors_name_their_cause: -t 9: exit {ec}, not 64")
    want = ripping_errors_line(arguments_refused=1)
    got = [ln for ln in lines if ln.startswith("Ripping errors:")]
    if got != [want] or want != "Ripping errors: 1 (1 argument refused)":
        fail(f"ripping_errors_name_their_cause: -t 9: {got!r}, not [{want!r}]")

    cover = WORK / "cause_no_such_cover.png"
    out = WORK / "out_cause_cover"
    ec, log = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-C", cover, "-o", "flac", "-D", out, "-L", "log",
                   "-M", "sheet")
    lines = log.splitlines()
    refusal = f'Unable to open "{cover}": {os.strerror(errno.ENOENT)}!'
    if refusal not in lines:
        fail(f"ripping_errors_name_their_cause: -C: no line {refusal!r}, so "
             f"the run did not reach the count under test")
    if ec != 1:
        fail(f"ripping_errors_name_their_cause: -C: exit {ec}, not 1")
    want = ripping_errors_line(cover_art_loads_failed=1)
    got = [ln for ln in lines if ln.startswith("Ripping errors:")]
    if got != [want] or want != "Ripping errors: 1 (1 cover art load failed)":
        fail(f"ripping_errors_name_their_cause: -C: {got!r}, not [{want!r}]")


def sc_encoder_failure_counted_once():
    """Under -K, one encoder write that fails is one error (US-41).

    Our round 42 lap 1 S15, which Platterpus's lap 2 S9 accepted, and our
    round 43 lap 1 S9's wording. -K turns ReplayGain off, so each track is
    encoded as it is read, and a write that fails stops the read. `.35`
    counted it twice, a track not finished and an encoder failure, and its
    footer read, as docs/history/KNOWN-ISSUES-2026-12-05.md records:

        Ripping errors: 2
        Encoder errors: not applicable; no whole track was encoded
        Partial files:  1 track (1), read not completed; encoder failures: 1

    `.36` counts it once, as the encoder's, and `Encoder errors:` counts a
    partial track's failure too; `Partial files:` is unchanged.

    The write fails as in sc_encode_failure_reaches_the_log(): a file-size
    limit, SIGXFSZ ignored. Here 64 KiB, as that entry measured, over two
    20-second tracks of noise, which FLAC cannot shrink, so the limit is
    reached in the first half second of track 1 and the read is far from its
    end when the encoder fails. One file on disk is the limit's length, and
    that is the one fault the count is held to. -B, since a build with
    libchromaprint encodes a track after it is read, to tag its fingerprint.
    """
    import random
    import resource

    sec = 2352
    rng = random.Random(41)
    (WORK / "noise.bin").write_bytes(rng.randbytes(2 * 20 * 75 * sec))
    (WORK / "noise.cue").write_text(
        'FILE "noise.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n'
        '  TRACK 02 AUDIO\n    INDEX 01 00:20:00\n', encoding="utf-8")
    out = WORK / "out_us41"
    rec = WORK / "us41.json"
    limit = 65536

    def cap():
        resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)

    r = subprocess.run([CRIP, "-d", str(WORK / "noise.cue"), "-N", "-A", "-U",
                        "-B", "-s", "0", "-K", "-o", "flac", "-D", str(out),
                        "-F", "{track}", "-L", "log", "-M", "sheet",
                        "--diagnostics", str(rec)],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=60, preexec_fn=cap)
    capped = sorted(f.name for f in out.glob("*.flac")
                    if f.stat().st_size == limit) if out.exists() else []
    text = (out / "log.log").read_text(encoding="utf-8", errors="replace") \
        if (out / "log.log").exists() else ""
    lines = text.splitlines()
    # VACUITY: the limit cut track 1's file, and the read stopped for it
    if capped != ["1.flac"] or \
            not any(ln.startswith("Error in decoding/sending frame:") for ln in lines):
        fail(f"encoder_failure_counted_once: the files the limit cut are "
             f"{capped}, and the read "
             f"{'stopped' if 'Error ripping:' in text else 'did not stop'}; "
             f"one encoder failing track 1 mid-read is the case under test")
        return
    if r.returncode != 1:
        fail(f"encoder_failure_counted_once: exit {r.returncode}, not 1")

    at = next((i for i, ln in enumerate(lines)
               if ln.startswith("Ripping errors:")), None)
    want = ["Ripping errors: 1 (1 encoder failed)",
            "Encoder errors: 1 track failed (1), read not completed; no whole "
            "track was encoded",
            "Partial files:  1 track (1), read not completed; encoder failures: 1"]
    got = lines[at:at + 3] if at is not None else []
    if got != want:
        fail(f"encoder_failure_counted_once: the footer reads {got!r}, where "
             f"{want!r}: one fault, one file cut, counted once")
    m = ripping_errors(text)
    if not m or m[0] != len(capped):
        fail(f"encoder_failure_counted_once: `Ripping errors:` counts "
             f"{m[0] if m else None} for the {len(capped)} file(s) the limit cut")
    try:
        got = json.loads(rec.read_text(encoding="utf-8"))["rip"]["ripping_errors"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        got = f"unreadable ({e})"
    if got != 1:
        fail(f"encoder_failure_counted_once: the record's ripping_errors is "
             f"{got!r}, not 1")

# EVERY SCENARIO MUST BE REACHABLE, checked on every scenario run.
#
# A `sc_<name>()` added here does nothing until it is listed in
# tests/meson.build's rip_scenarios, and a scenario that never runs looks
# exactly like a scenario that passes. CLAUDE.md has warned about this in prose
# since the suite existed; prose enforces nothing, which is the lesson
# tools/release-gate.py was built for.
#
# Deliberately here rather than as a scenario of its own: a scenario could
# itself go unregistered, and then the check that catches unregistered
# scenarios is the thing nobody notices. Here it runs 37 times per suite and
# cannot be omitted.
#
# Reachable-not-registered is the failure. A helper CALLED BY another scenario
# is fine -- sc_reference() calls sc_golden_reference_is_from_a_clean_build() --
# so the rule is "listed in meson.build OR called from somewhere in this file",
# which makes it a reachability check and not a naming convention.
def sc_album_loudness_unknown():
    """WHEN NO AUDIO TRACK FINISHED, THE ALBUM ROWS SAY SO, AND NOTHING ELSE.

    UX F7, our round 43 lap 1 S10, which Platterpus's round 42 lap 2 S13
    accepted: the four album rows printed what the filter held whatever was
    fed, `-70.0 LUFS` and peaks of 0.0 dBFS for a rip interrupted under -Z
    before anything reached it (our round 42 lap 1 S22, docs/sample-
    interrupted.log of `.35`), and a measurement of a partial read without
    -Z. Now neither `Album Loudness` nor libavfilter's block prints, and the
    four rows read as S10 quotes them, at column 0.

    tests/raisesig.c stops each rip at a named line, so where it stops is
    not a timer's. Whether an audio track finished is read from the run's
    own record (`audio_ripped`), not from the log under test. Three runs:
    under -Z on track 1's first progress line, nothing fed; without -Z
    there, one frame fed; and on track 2's, after track 1 finished, where
    the rows must still be measurements, so the change is not "always
    unknown".
    """
    needs_preload_shim("album_loudness_unknown")
    shim = os.environ.get("CYANRIP_RAISESIG_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"album_loudness_unknown: the shim was not built or not passed "
             f"({shim!r})")
        return
    # Word for word from our round 43 lap 1 S10.
    rows = ["Album integrated loudness (R128): unknown (no audio track finished)",
            "Album loudness range (R128):      unknown (no audio track finished)",
            "Album sample peak level:          unknown (no audio track finished)",
            "Album true peak level:            unknown (no audio track finished)"]

    def run(name, raise_on, *extra):
        out = WORK / f"out_{name}"
        rec = WORK / f"{name}.json"
        marker = WORK / f"{name}.raised"
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_RAISE_ON=raise_on,
                   CRIP_RAISE_OUT=str(marker),
                   ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                   + ":verify_asan_link_order=0")
        ec, _ = crip("-d", WORK / "pregap.cue", "-N", "-A", "-U", "-s", "0",
                     "-P", "0", "-o", "pcm", "-D", out, "-F", "{track}",
                     "-L", "log", "--diagnostics", rec, *extra, env=env)
        if not marker.exists():
            fail(f"album_loudness_unknown: {name}: the shim never raised the "
                 f"signal on {raise_on!r}, so nothing below is tested")
            return None
        if ec != 128 + signal.SIGTERM:
            fail(f"album_loudness_unknown: {name}: exited {ec}, expected "
                 f"{128 + signal.SIGTERM}")
        try:
            lines = (out / "log.log").read_text(encoding="utf-8").splitlines()
            states = json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"]
            finished = [t["number"] for t in states if t["audio_ripped"]]
        except (OSError, ValueError, KeyError, TypeError) as e:
            fail(f"album_loudness_unknown: {name}: no log or record: {e}")
            return None
        return lines, finished

    for name, extra in (("unfed", ("-Z", "2")), ("fed", ())):
        got = run(f"loudness_{name}", "progress - ", *extra)
        if got is None:
            continue
        lines, finished = got
        if finished:
            fail(f"album_loudness_unknown: {name}: the record says track(s) "
                 f"{finished} finished, so this run is not the case under test")
            continue
        at = [i for i, ln in enumerate(lines) if ln.startswith((
            "Album integrated loudness", "Album loudness range",
            "Album sample peak level", "Album true peak level",
            "Album Loudness"))]
        if not at or lines[at[0]:at[0] + 4] != rows or len(at) != 4:
            fail(f"album_loudness_unknown: {name}: the album rows read "
                 f"{[lines[i] for i in at]}, not S10's four, consecutive")
        if any(ln.strip() in ("Integrated loudness:", "Loudness range:",
                              "Sample peak:", "True peak:") for ln in lines):
            fail(f"album_loudness_unknown: {name}: libavfilter's loudness "
                 f"block printed with no audio track finished")

    got = run("loudness_finished", "track 2, progress - ")
    if got is None:
        return
    lines, finished = got
    if finished != [1]:
        fail(f"album_loudness_unknown: finished: the record says {finished} "
             f"finished, not track 1 alone, so this run is not the case")
        return
    if "Album Loudness Summary:" not in lines:
        fail("album_loudness_unknown: finished: with track 1 finished the "
             "album's libavfilter block did not print")
    for pat in (r"Album integrated loudness \(R128\): -?\d+\.\d LUFS",
                r"Album loudness range \(R128\):      -?\d+\.\d LU \(.*\)",
                r"Album sample peak level:          -?\d+\.\d dBFS",
                r"Album true peak level:            -?\d+\.\d dBFS"):
        if sum(1 for ln in lines if re.fullmatch(pat, ln)) != 1:
            fail(f"album_loudness_unknown: finished: no one row matches "
                 f"{pat!r} with track 1 finished")


def _first_progress_line(argv, env, timeout=60):
    """Start a rip, return the first progress line it draws, then kill it.

    The line is complete once the next redraw's `\\r` follows it, so stdout
    is read to there. Returns (line, None), or (None, why)."""
    p = subprocess.Popen([CRIP, *map(str, argv)], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, env=env, cwd=WORK)
    buf = b""
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            c = p.stdout.read(1)
            if not c:
                return None, f"stdout ended, exit {p.wait()}: {buf[-300:]!r}"
            buf += c
            at = buf.find(b", progress - ")
            if at >= 0 and buf.endswith(b"\r"):
                start = buf.rfind(b"\n", 0, at) + 1
                return buf[start:-1].decode(errors="replace").rstrip(), None
        return None, f"no second redraw within {timeout} s: {buf[-300:]!r}"
    finally:
        p.kill()
        p.wait()


def sc_progress_clause():
    """THE PROGRESS LINE SAYS WHAT ITS ESTIMATE COVERS, IN ALL THREE FORMS.

    UX F20's clause, our round 43 lap 1 S11, which Platterpus's round 42
    lap 2 S14 accepted: `, ETA - 1h 5m`, `, ETA - 3m` and `, ETA - 45s`
    become `, rest of rip read once - 1h 5m`, `3m` and `45s`, the head and
    `, errors - N` unchanged, as `Ripping and encoding track 3, progress -
    42.00%, rest of rip read once - 3m, errors - 2`.

    An image reads so fast that only the seconds form is reached, so the
    other two come from a data track of 8000 sectors read through
    tests/badsector.c's delay, one sector a read: the estimate after its
    first frame is the 7999 left at that frame's time, so 50 ms a sector
    gives minutes (6m) and 600 ms hours (1h 20m), with margin either side
    for a slow runner. Each such run is killed once its first line is
    drawn. A data track, since the open checks an audio track's byte order
    by reading it, through the same delay; its sectors carry a sync
    pattern and mode 0, so none fails the EDC check and is retried.
    Each line is matched whole, from its start to its end, against the
    lap's words; the seconds form is a whole rip's, one with a bad sector so
    `, errors - N` follows the clause. Its first lines may give minutes: the
    estimate is the last frame's time over all that are left, and on a slow
    runner one frame of 600 taking 0.1 s is a minute (CI's thread-sanitizer
    row, 2026-12-28). So each line gives seconds or minutes, and each form,
    with errors and without, is seen in seconds at least once.
    """
    needs_preload_shim("progress_clause")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"progress_clause: the shim was not built or not passed ({shim!r})")
        return
    asan = os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"
    clause = ", rest of rip read once - "

    sec, n = 2352, 8000
    sync = bytes([0] + [0xff] * 10 + [0])
    with open(WORK / "long.bin", "wb") as f:
        for i in range(n):
            f.seek(i * sec)
            f.write(sync)
        f.seek(n * sec)
        f.write((FIX / "cdda.bin").read_bytes()[:300 * sec])
    m, s = divmod(n // 75, 60)
    (WORK / "long.cue").write_text(
        'FILE "long.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n'
        f'  TRACK 02 AUDIO\n    INDEX 01 {m:02d}:{s:02d}:{n % 75:02d}\n',
        encoding="utf-8")
    for delay_us, form, what in (
            (50000, r"\d+m", "minutes"),
            (600000, r"\d+h \d+m", "hours")):
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="long.bin",
                   CRIP_READ_DELAY_US=str(delay_us), ASAN_OPTIONS=asan)
        line, why = _first_progress_line(
            ["-d", "long.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-l", "1",
             "-o", "pcm", "-D", WORK / f"out_long_{what}", "-F", "{track}",
             "-L", "log"], env)
        if line is None:
            fail(f"progress_clause: {what}: no first progress line: {why}")
            continue
        want = (rf"Ripping track 1, progress - {re.escape(f'{100 / n:.2f}')}%"
                + re.escape(clause) + form)
        if not re.fullmatch(want, line):
            fail(f"progress_clause: {what}: the first line reads {line!r}, "
                 f"not {want!r}")

    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
               CRIP_BAD_SECTOR="400", ASAN_OPTIONS=asan)
    ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                   "-P", "0", "-r", "1", "-o", "pcm", "-D",
                   WORK / "out_progress_clause", "-F", "{track}", "-L", "log",
                   env=env)
    drawn = [seg.split("\n")[0].rstrip() for seg in re.split(r"[\r\n]", out)
             if ", progress - " in seg]
    if not drawn:
        fail(f"progress_clause: seconds: exit {ec}, and no progress line drawn")
        return
    head = r"Ripping and encoding track [12], progress - \d+\.\d\d%"
    said = [(ln, re.fullmatch(head + re.escape(clause)
                              + r"\d+([ms])(, errors - [1-9]\d*)?", ln)) for ln in drawn]
    odd = [ln for ln, m in said if not m]
    plain = [ln for ln, m in said if m and m[1] == "s" and not m[2]]
    erred = [ln for ln, m in said if m and m[1] == "s" and m[2]]
    if odd or not plain or not erred:
        fail(f"progress_clause: seconds: {len(plain)} line(s) in the plain "
             f"form, {len(erred)} with `, errors - N`, and {len(odd)} in "
             f"none of the forms, the first {odd[:1]}")
    if "ETA" in out:
        fail("progress_clause: `ETA` is still printed")


def _progress_draws(text):
    """Each progress line drawn, in order, trailing padding dropped."""
    return [seg.rstrip() for seg in re.split(r"[\r\n]", text)
            if ", progress - " in seg]


def _rip_and_stop(argv_for, env, after_s, tries=3):
    """Run a rip, argv_for(attempt) its arguments, and send SIGTERM `after_s`
    seconds after its first progress line; yields (attempt, stdout) for
    each attempt the signal was sent in, up to `tries`."""
    for attempt in range(tries):
        p = subprocess.Popen([CRIP, *map(str, argv_for(attempt))],
                             stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=env, cwd=WORK)
        os.set_blocking(p.stdout.fileno(), False)
        buf, seen, sent = b"", None, False
        deadline = time.monotonic() + 60
        while p.poll() is None and time.monotonic() < deadline:
            chunk = p.stdout.read()
            if chunk:
                buf += chunk
            if seen is None and b", progress - " in buf:
                seen = time.monotonic()
            if seen is not None and not sent and time.monotonic() - seen >= after_s:
                p.send_signal(signal.SIGTERM)
                sent = True
            time.sleep(0.002)
        if p.poll() is None:
            p.kill()
        p.wait()
        buf += p.stdout.read() or b""
        if sent:
            yield attempt, buf.decode(errors="replace")


def sc_progress_rate():
    """THE PROGRESS LINE IS REDRAWN AT MOST EVERY 250 MS, AND WHERE IT MATTERS.

    UX F20, our round 42 lap 1 S24 and S25, which Platterpus's lap 2 S14
    accepted: the line was redrawn on every frame read, 300 times for a
    4-second track on an image. Now at most every 250 ms, and always on a
    read's first and last frame and where an interrupt stopped it, on a
    terminal and a pipe alike.

    The rate, through a pipe and a pseudo-terminal: basic.cue read through
    tests/badsector.c's delay, so its two reads take over a second; each
    read's first line is its first frame and its last 100.00%; the lines
    number at most two a read plus one for each 250 ms the whole run took,
    measured here, plus one; and more than two a read, so the line still
    moves during a read.

    The interrupt, against what the read wrote: a data track's sectors are
    written to its .bin one at a time before the line counts them, so the
    partial file's size is the frames read where the signal stopped it,
    and the last line must say exactly that. An audio track's partial file
    holds at most the frames read, since its encoder may stop before its
    queue is drained, so its last line must say at least that. Each is
    counted only when the file holds frames read after the last line drawn
    before the signal, so a missing redraw would show; a run where it does
    not is tried again, up to three times.
    """
    needs_preload_shim("progress_rate")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"progress_rate: the shim was not built or not passed ({shim!r})")
        return
    asan = os.environ.get("ASAN_OPTIONS", "") + ":verify_asan_link_order=0"
    env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
               CRIP_READ_DELAY_US="2000", ASAN_OPTIONS=asan)
    argv = [CRIP, "-d", str(WORK / "basic.cue"), "-N", "-A", "-U", "-s", "0",
            "-P", "0", "-o", "pcm", "-F", "{track}", "-L", "log"]
    tracks, frames = 2, 300
    first = f"{100 / frames:.2f}%"

    for how in ("pipe", "terminal"):
        out_dir = WORK / f"out_progress_rate_{how}"
        start = time.monotonic()
        if how == "pipe":
            r = subprocess.run(argv + ["-D", str(out_dir)], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=60)
            ec, text = r.returncode, r.stdout.decode(errors="replace")
        else:
            import pty
            master, slave = pty.openpty()
            p = subprocess.Popen(argv + ["-D", str(out_dir)], env=env,
                                 stdout=slave, stderr=slave)
            os.close(slave)
            chunks = []
            while True:
                try:
                    chunk = os.read(master, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                chunks.append(chunk)
            ec = p.wait(timeout=60)
            os.close(master)
            text = b"".join(chunks).decode(errors="replace")
        took = time.monotonic() - start
        drawn = _progress_draws(text)
        if ec != 0 or not drawn:
            fail(f"progress_rate: {how}: exit {ec}, {len(drawn)} line(s) drawn")
            continue
        for n in range(1, tracks + 1):
            mine = [ln for ln in drawn if ln.startswith(
                f"Ripping and encoding track {n}, progress - ")]
            pct = [re.search(r"progress - ([\d.]+%)", ln).group(1) for ln in mine]
            if not pct or pct[0] != first or pct[-1] != "100.00%":
                fail(f"progress_rate: {how}: track {n}'s lines run "
                     f"{pct[:1]} to {pct[-1:]}, not {first} to 100.00%")
        bound = 2 * tracks + int(took / 0.25) + 1
        if not 2 * tracks < len(drawn) <= bound:
            fail(f"progress_rate: {how}: {len(drawn)} lines drawn in "
                 f"{took:.2f} s, outside {2 * tracks + 1} to {bound}")

    def stopped_at(text, total):
        """(frames at the last line drawn before the signal, frames at the
        last line drawn before the stop line), or None."""
        stop = text.find("Stopping, ripping incomplete!")
        quit_at = text.find("Stopping after this read; press Ctrl-C again")
        if stop < 0 or quit_at < 0:
            return None
        before = _progress_draws(text[:quit_at])
        last = _progress_draws(text[:stop])
        if not before or not last:
            return None

        def at(ln):
            return round(float(re.search(r"progress - ([\d.]+)%", ln)
                               .group(1)) * total / 100)
        return at(before[-1]), at(last[-1])

    # A data track: exact.
    data_env = dict(env, CRIP_BAD_PATH="mixed.bin", CRIP_READ_DELAY_US="5000")
    counted = False
    for i, text in _rip_and_stop(lambda i: [
            "-d", "mixed.cue", "-N", "-A", "-U", "-s", "0", "-P", "0", "-l", "1",
            "-o", "pcm", "-D", WORK / f"out_rate_data_{i}", "-F", "{track}",
            "-L", "log"], data_env, 0.2):
        got = stopped_at(text, 150)
        part = WORK / f"out_rate_data_{i}" / "1.bin"
        wrote = part.stat().st_size // 2352 if part.exists() else None
        if got is None or wrote is None:
            fail(f"progress_rate: data: no stop, no line or no partial file "
                 f"({got}, {wrote})")
            break
        if wrote <= got[0]:
            continue
        counted = True
        if got[1] != wrote:
            fail(f"progress_rate: data: the read stopped after {wrote} frames "
                 f"of 150, by its .bin, and the last line says {got[1]}")
        break
    if not counted:
        unprobed("progress_rate: data: no stop landed between two lines")

    # An audio track: at least.
    counted = False
    for i, text in _rip_and_stop(lambda i: [
            "-d", "basic.cue", "-N", "-A", "-U", "-s", "0", "-P", "0",
            "-o", "pcm", "-D", WORK / f"out_rate_audio_{i}", "-F", "{track}",
            "-L", "log"], dict(env, CRIP_READ_DELAY_US="3000"), 0.3):
        got = stopped_at(text, frames)
        part = WORK / f"out_rate_audio_{i}" / "1.pcm"
        wrote = part.stat().st_size // 2352 if part.exists() else None
        if got is None or wrote is None:
            fail(f"progress_rate: audio: no stop, no line or no partial file "
                 f"({got}, {wrote})")
            break
        if wrote <= got[0]:
            continue
        counted = True
        if got[1] < wrote:
            fail(f"progress_rate: audio: the partial file holds {wrote} "
                 f"frames of {frames} and the last line says {got[1]}")
        break
    if not counted:
        unprobed("progress_rate: audio: no stop landed between two lines")


def _fmt_regex(fmt):
    """A printf format as a regex matching what it prints."""
    out, i = "", 0
    for m in re.finditer(r"%[-+ #0]*\d*(?:\.\d+)?(?:hh|h|ll|l|z|j|t)?[dius%f]", fmt):
        out += re.escape(fmt[i:m.start()])
        conv = m.group(0)
        out += ("%" if conv == "%%" else r"\d+\.\d+" if conv.endswith("f")
                else r"[^,]+" if conv.endswith("s") else r"-?\d+")
        i = m.end()
    return out + re.escape(fmt[i:])


def sc_contract_progress_row():
    """THE PROGRESS LINE'S COMPOSED ROW IS BACK IN P2a, AND DESCRIBES THE BINARY.

    Our US-43, round 43 lap 1 S61: P2a published the progress line's
    pieces until `92256ddc` of 2026-10-12, when the upstream sync moved its
    buffer into a struct, `p->line`, which the generator's emit pattern
    could not follow; the row went, and nothing said so. The generator now
    reads a member's struct for the char array, and a format that ends in
    a length macro, so `, errors - %` is `, errors - %llu`.

    Asserted against the generator's own composer, run on the source, and
    then against the binary: every line a rip draws must be the row's
    segment 0, with its `%s` one of the actions the generator found the
    callers passing, followed by extending segments in source order, as
    P2a says a mixed row combines. A row that no longer described the
    line, or a line the row could not produce, fails.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "gpc_progress", ROOT / "tools" / "gen-provider-contract.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    was = os.getcwd()
    try:
        os.chdir(ROOT)
        text = (ROOT / "src" / "cyanrip_main.c").read_text(encoding="utf-8")
        rows = [r for r in g.composed(text)
                if r[4] and any("progress - " in p for p, _ in r[3])]
        ms, actions = g.progress_rate()
    finally:
        os.chdir(was)
    if len(rows) != 1:
        fail(f"contract_progress_row: the composer finds {len(rows)} progress "
             f"row(s) in cyanrip_main.c, not one")
        return
    _line, to_log, _prefix, parts, _ok = rows[0]
    segs = [p for p, _ in parts]
    for want in (", rest of rip read once - %ih %im",
                 ", rest of rip read once - %im",
                 ", rest of rip read once - %llds",
                 ", errors - %llu"):
        if want not in segs:
            fail(f"contract_progress_row: the row has no segment {want!r}: {segs}")
    if to_log or not parts[0][1] or any(whole for _, whole in parts[1:]):
        fail("contract_progress_row: the row is not stdout-only with segment 0 "
             "the only one replacing the buffer")
    if ms != 250 or not actions:
        fail(f"contract_progress_row: the generator reads a rate of {ms} ms "
             f"and actions {actions}")

    head = _fmt_regex(segs[0]).replace(r"[^,]+", "(?:%s)" % "|".join(
        re.escape(a) for a in actions), 1)
    tail = "".join(f"(?:{_fmt_regex(s)})?" for s in segs[1:])
    shape = re.compile(head + tail)

    needs_preload_shim("contract_progress_row")
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"contract_progress_row: the shim was not built or not passed ({shim!r})")
        return
    seen = []
    for name, extra in (("plain", ()), ("z", ("-Z", "1"))):
        env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="mixed.bin",
                   CRIP_BAD_SECTOR="200", ASAN_OPTIONS=os.environ.get(
                       "ASAN_OPTIONS", "") + ":verify_asan_link_order=0")
        _ec, out = crip("-d", WORK / "mixed.cue", "-N", "-A", "-U", "-s", "0",
                        "-P", "0", "-r", "1", "-o", "pcm", "-D",
                        WORK / f"out_progress_row_{name}", "-F", "{track}",
                        "-L", "log", *extra, env=env)
        seen += _progress_draws(out)
    odd = [ln for ln in seen if not shape.fullmatch(ln)]
    if not seen or odd:
        fail(f"contract_progress_row: {len(odd)} of {len(seen)} lines drawn do "
             f"not fit the row, the first {odd[:1]}")
    for a in actions:
        if not any(ln.startswith(a + " track ") for ln in seen):
            unprobed(f"contract_progress_row: no line drawn with action {a!r}")
    if not any(", errors - " in ln for ln in seen):
        fail("contract_progress_row: no line drawn with `, errors - N`, so the "
             "row's last segment was not checked")


def sc_drive_speed_line():
    """`Drive speed:` FOLLOWS `Speed:` AT COLUMN 0, AND ON AN IMAGE SAYS SO.

    R41-2, our round 43 lap 1 S12, which Platterpus's round 42 lap 2 S17
    accepted: the read speed the drive declares, in the header after
    `Speed:`, and on an image `unknown (image)`, as `C2 errors:` reads
    there. tests/drivecaps.c holds the drive's forms on built replies; this
    holds the line's place and the image form through each image driver,
    the CUE sheet's, NRG's and cdrdao's, on -I and in a rip's log.
    """
    runs = [("cue", ["-d", WORK / "basic.cue"], None),
            ("nrg", ["-d", WORK / "cdda.nrg"], None),
            ("toc", ["-d", "cdtext.toc"], WORK)]
    for name, dev, cwd in runs:
        ec, out = crip(*dev, "-I", "-N", "-A", "-U", "-P", "0", cwd=cwd)
        lines = out.splitlines()
        at = [i for i, ln in enumerate(lines) if ln.startswith("Speed:")]
        if ec != 0 or len(at) != 1 or lines[at[0] + 1:at[0] + 3] != [
                "Drive speed:    unknown (image)",
                "C2 errors:      unknown (image)"]:
            fail(f"drive_speed_line: {name} -I: exit {ec}, the lines after "
                 f"Speed: are {[lines[i + 1:i + 3] for i in at]}")
    rip("drive_speed", "basic.cue")
    log = WORK / "out_drive_speed" / "log.log"
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    hits = [i for i, ln in enumerate(lines) if ln.startswith("Drive speed:")]
    if len(hits) != 1 or not lines[hits[0] - 1].startswith("Speed:          ") \
            or lines[hits[0]] != "Drive speed:    unknown (image)":
        fail(f"drive_speed_line: the rip's log has {len(hits)} Drive speed: "
             f"line(s), {[lines[i - 1:i + 1] for i in hits]}")


def sc_no_disc_stops_the_read():
    """A READ THE DRIVE REFUSES FOR WANT OF A DISC ENDS THE RIP THERE (US-83).

    On 2026-12-26 a tray opened in the middle of a rip drew 490 refused reads
    over 65 seconds, every one 2/3A/02, medium not present, tray open, before
    the rip stopped, and 490 of libcdio's lines that named no cause (HW-32's
    button test). tests/badsector.c fails sector 400, in track 2, and answers
    for its sense: with 2/3A/02 the rip stops at the first refused read, on
    the drive's own reason, prints none of libcdio's lines, and records that
    one read; with 3/11/00, a damaged sector's, it reads on as before, says
    what libcdio says and never that no disc is present. At -P 0, whose hook
    reads each sector of a failed block again, at the default level and under
    -Z.
    """
    needs_preload_shim("no_disc_stops_the_read")
    if not sys.platform.startswith("linux"):
        skip("no_disc_stops_the_read: sense data is read on Linux only")
        return
    shim = os.environ.get("CYANRIP_BADSECTOR_SHIM")
    if not shim or not Path(shim).exists():
        fail(f"no_disc_stops_the_read: the shim was not built or not passed ({shim!r})")
        return
    line = ("Drive answered a read with no disc present (sense key 2h, ASC 3Ah, "
            "ASCQ 02h, tray open), stopping!")
    lib = ("cdio error", "007:", "010:")

    for tag, extra in (("p0", ["-P", "0", "-r", "2"]), ("default", ["-r", "2"]),
                       ("z2", ["-r", "5", "-Z", "2"])):
        for sense, gone in (("70000200000000" "0a00000000" "3a020000" "0000", True),
                            ("f00003000001900a" "00000000" "11000000" "0000", False)):
            name = f"{tag}_{'gone' if gone else 'bad'}"
            out_dir, rec = WORK / f"out_no_disc_{name}", WORK / f"no_disc_{name}.json"
            asked = WORK / f"no_disc_{name}.asked"
            env = dict(os.environ, LD_PRELOAD=shim, CRIP_BAD_PATH="basic.bin",
                       CRIP_BAD_SECTOR="400", CRIP_BAD_SENSE=sense,
                       CRIP_BAD_SENSE_OUT=str(asked),
                       ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
                       + ":verify_asan_link_order=0")
            try:
                ec, out = crip("-d", WORK / "basic.cue", "-N", "-A", "-U", "-s", "0",
                               *extra, "-o", "pcm", "-D", out_dir, "-F",
                               "{track}", "-L", "log", "--diagnostics", rec, env=env)
            except subprocess.TimeoutExpired:
                fail(f"no_disc_stops_the_read: {name}: the rip did not return")
                continue
            log = (out_dir / "log.log").read_text(errors="replace", encoding="utf-8") \
                if (out_dir / "log.log").exists() else ""
            state = json.loads(rec.read_text(encoding="utf-8"))["rip"]["track_state"][1]
            kept = state["failed_reads"]
            n = int(asked.read_text(encoding="utf-8").strip()) if asked.exists() else 0
            said = [ln for ln in log.splitlines() if "no disc present" in ln]
            theirs = [ln for ln in (out + log).splitlines() if any(w in ln for w in lib)]
            if not gone:
                if ec == 74 or said or not theirs or n < 2:
                    fail(f"no_disc_stops_the_read: {name}: a damaged sector: exit {ec}, "
                         f"{said}, {len(theirs)} of libcdio's lines, {n} refused reads")
                continue
            if ec != 74 or said != [line] or out.splitlines().count(line) != 1:
                fail(f"no_disc_stops_the_read: {name}: exit {ec}, lines {said}; "
                     f"want 74 and [{line!r}]")
            if theirs:
                fail(f"no_disc_stops_the_read: {name}: prints libcdio's {theirs[:2]}")
            if n != 1 or len(kept) != 1 or state["failed_reads_dropped"] or \
                    (kept[0]["sense_key"], kept[0]["asc"], kept[0]["ascq"]) != (2, 0x3a, 2):
                fail(f"no_disc_stops_the_read: {name}: {n} refused read(s), recorded {kept}")
            after = log.splitlines()
            want = "Error ripping: " + os.strerror(errno.EIO)
            if line in after and after[after.index(line) + 1:][:1] != [want]:
                fail(f"no_disc_stops_the_read: {name}: {after[after.index(line) + 1:][:1]} "
                     f"follows the stop, not {want!r}")
            if not re.search(r"^Rip completed:  no \(aborted, 1 of 2 tracks\)$", log, re.M) \
                    or re.search(r"^Track 2 read ", log, re.M):
                fail(f"no_disc_stops_the_read: {name}: track 2 is claimed read, or the "
                     f"rip complete: {[ln for ln in after if 'ompleted' in ln]}")


def sc_media_query_failed():
    """ALL FOUR STOPS ON A FAILED MEDIA-CHANGE QUERY SAY THE DRIVE STOPPED.

    US-38, our round 43 lap 1 S16, which Platterpus's round 43 lap 2 S9
    accepted: where the drive stops answering the media-change query, the
    stop said `Drive media change query failed (libcdio error N),
    stopping!`, so a lost drive read as a query that failed. Each of the
    four sites, in an audio track's read, a data track's read, and after a
    track's block under -I with and without -l, now says the lap's words.

    tests/imagecap.c answers the query with -1 on an image, which never
    fails one, and makes the first query, which cyanrip discards, take
    1.1 s, so the next is past its one-second throttle wherever it is. Each
    run is told apart by what precedes its stop, which only its site
    prints, so a site left with the old words cannot hide behind another.
    """
    needs_preload_shim("media_query_failed")
    cap = os.environ.get("CYANRIP_IMAGECAP_SHIM")
    if not cap or not Path(cap).exists():
        fail(f"media_query_failed: the shim was not built or not passed ({cap!r})")
        return
    # Word for word from our round 43 lap 1 S16, N being the shim's -1.
    line = ("Drive media change query failed (libcdio error -1): the drive "
            "stopped answering, so nothing more is read; stopping!")
    env = dict(os.environ, LD_PRELOAD=cap, CRIP_MEDIA_CHANGED="-1",
               CRIP_MEDIA_CHANGED_WAIT_US="1100000",
               ASAN_OPTIONS=os.environ.get("ASAN_OPTIONS", "")
               + ":verify_asan_link_order=0")

    def before(lines, i):
        """The last non-empty line above line i."""
        return next((ln for ln in reversed(lines[:i]) if ln.strip()), None)

    def last_info(lines, i):
        return next((ln for ln in reversed(lines[:i])
                     if re.fullmatch(r"Track \d+ info:", ln)), None)

    runs = [
        ("audio read", ["-d", WORK / "basic.cue", "-o", "pcm", "-D",
                        WORK / "out_mq_audio", "-F", "{track}", "-L", "log"],
         lambda ls, i: before(ls, i) == "Tracks:"
         and ls[i + 1:i + 2] == ["Error ripping: " + os.strerror(errno.EIO)]),
        ("data read", ["-d", WORK / "mixed.cue", "-l", "1", "-o", "pcm", "-D",
                       WORK / "out_mq_data", "-F", "{track}", "-L", "log"],
         lambda ls, i: before(ls, i) == "Track 1 is data:"),
        ("-I", ["-d", WORK / "basic.cue", "-I"],
         lambda ls, i: last_info(ls, i) == "Track 1 info:"
         and "Tracks to rip:  all" in ls),
        ("-I -l", ["-d", WORK / "basic.cue", "-I", "-l", "2"],
         lambda ls, i: last_info(ls, i) == "Track 2 info:"
         and "Track 1 info:" not in ls),
    ]
    for name, argv, here in runs:
        ec, out = crip(*argv, "-N", "-A", "-U", "-s", "0", "-P", "0", env=env)
        lines = out.splitlines()
        said = [i for i, ln in enumerate(lines) if "media change" in ln.lower()]
        if ec != 74 or len(said) != 1 or lines[said[0]] != line:
            fail(f"media_query_failed: {name}: exit {ec}, lines "
                 f"{[lines[i] for i in said]}; want 74 and [{line!r}]")
            continue
        if not here(lines, said[0]):
            fail(f"media_query_failed: {name}: the stop is not where this run's "
                 f"site prints it: {lines[max(0, said[0] - 3):said[0] + 2]}")


def sc_offset_silence():
    """`Appended:` AND `Prepended:` COUNT THE SILENCE WRITTEN, AND THE FRAMES.

    US-50, our round 43 lap 1 S60, which Platterpus's lap 2 S11 accepted,
    with `sample` and `frame` for a count of 1 (our lap 3 S3): the lines
    counted the frames the read offset reached outside the disc and called
    them silence, so at +667 samples `2 frames of silence` stood for 667
    samples of silence, 509 of the earlier frame's samples being disc
    audio. Now `    Appended:    667 samples of silence (2 frames past the
    last audio sector, not read)` and `    Prepended:   667 samples of
    silence (2 frames before LSN 0, not read)`.

    Asserted against the image, not the program: a track at offset o holds
    the disc's bytes from its start plus 4o, so the bytes it holds from
    beyond the disc are those positions outside it, counted from the
    track's length and the disc's; the file must hold the disc's bytes up
    to there and zeros after, and the line must give that count in samples
    and the sectors it spans as frames. basic.cue's last track ends at the
    disc's end and its first starts at LSN 0; trailing.cue's track 1 does
    too, before a data track. Each offset is a partial frame, a whole
    frame, two whole frames and one sample, either way; a track the offset
    does not take outside the disc must print neither line.
    """
    sec = 2352
    pat = {
        "Appended": re.compile(r"^    Appended:    (\d+) (samples?) of silence "
                               r"\((\d+) (frames?) past the last audio sector, "
                               r"not read\)$", re.M),
        "Prepended": re.compile(r"^    Prepended:   (\d+) (samples?) of silence "
                                r"\((\d+) (frames?) before LSN 0, not read\)$", re.M),
    }
    # (image, its disc audio as the image holds it, tracks as (number, first
    # sector, sectors), the sector after the last audio sector)
    discs = {
        "basic": ("basic.cue", (FIX / "cdda.bin").read_bytes()[:600 * sec],
                  [(1, 0, 300), (2, 300, 300)], 600),
        "trailing": ("trailing.cue", (WORK / "trailing.bin").read_bytes()[:300 * sec],
                     [(1, 0, 150)], 300),
    }
    runs = [("basic", o) for o in (667, 588, 1176, 1, -667, -588, -1176, -1)]
    runs += [("trailing", o) for o in (-667, -1)]
    for disc, off in runs:
        img, audio, tracks, end = discs[disc]
        if audio[:4] == bytes(4) or audio[-8:-4] == bytes(4):
            fail(f"offset_silence: {disc}'s audio is silent at an edge, so "
                 f"silence written there could not be told from it")
            continue
        name = f"offsil_{disc}_{off}".replace("-", "m")
        out = WORK / f"out_{name}"
        ec, _ = crip("-d", WORK / img, "-N", "-A", "-U", "-s", str(off), "-P", "0",
                     "-o", "pcm", "-D", out, "-F", "{track}", "-L", "log")
        log = (out / "log.log").read_text(encoding="utf-8") if (out / "log.log").exists() else ""
        if ec != 0 or not log:
            fail(f"offset_silence: {disc} at {off:+d}: exit {ec}")
            continue
        blocks = re.split(r"^(?=Track \d+ (?:read|is data))", log, flags=re.M)
        for number, first, count in tracks:
            pcm = out / f"{number}.pcm"
            got = pcm.read_bytes() if pcm.exists() else b""
            if len(got) != count * sec:
                fail(f"offset_silence: {disc} at {off:+d}: track {number} is "
                     f"{len(got)} bytes, not {count * sec}")
                continue
            begin = first * sec + 4 * off
            outside_before = max(0, -begin)
            outside_after = max(0, begin + count * sec - end * sec)
            inside = audio[max(0, begin):min(end * sec, begin + count * sec)]
            want_pcm = bytes(outside_before) + inside + bytes(outside_after)
            if got != want_pcm:
                fail(f"offset_silence: {disc} at {off:+d}: track {number}'s file "
                     f"is not the disc's bytes from {begin} with "
                     f"{outside_before + outside_after} bytes of silence")
                continue
            block = next((b for b in blocks
                          if re.match(rf"Track {number} read", b)), "")
            for label, silent in (("Prepended", outside_before),
                                  ("Appended", outside_after)):
                hits = pat[label].findall(block)
                if not silent:
                    if hits or f"    {label}:" in block:
                        fail(f"offset_silence: {disc} at {off:+d}: track "
                             f"{number} says {label}: with nothing outside the disc")
                    continue
                want = (silent // 4, -(-silent // sec))
                if len(hits) != 1:
                    fail(f"offset_silence: {disc} at {off:+d}: track {number} "
                         f"has {len(hits)} {label}: lines in S60's form; "
                         f"want {want[0]} samples over {want[1]} frames")
                    continue
                n, nw, f, fw = hits[0]
                if (int(n), int(f)) != want or (nw == "sample") != (int(n) == 1) \
                        or (fw == "frame") != (int(f) == 1):
                    fail(f"offset_silence: {disc} at {off:+d}: track {number} "
                         f"says {label}: {n} {nw}, {f} {fw}; the file holds "
                         f"{want[0]} samples of silence over {want[1]} frames")


def sc_contract_cdtext_row():
    """P2b's `CD-TEXT:` TABLE IS READ FROM A RUN, AND AGREES WITH THE FIXTURE.

    Our round 43 lap 1 S17, Platterpus's audit F7: the contract listed the
    `CD-TEXT:` lines, not their fields, character set or stable form. P2b
    now gives them from one -I run on tests/fixtures/cdtext.toc, which the
    generator's cdtext_lines() makes. Checked here against the .toc itself,
    read independently, line by line: each value it sets, at the disc's
    level and each track's, must be what the run printed under that level,
    and nothing the .toc does not set may be printed.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "gpc_cdtext", ROOT / "tools" / "gen-provider-contract.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    was = os.getcwd()
    try:
        os.chdir(ROOT)
        _keys, summary, printed, _given = g.cdtext_lines(CRIP)
    finally:
        os.chdir(was)
    toc = (FIX / "cdtext.toc").read_text(encoding="utf-8").splitlines()
    want, level = {}, None
    names = {"TITLE": "title", "PERFORMER": "performer", "SONGWRITER": "songwriter",
             "COMPOSER": "composer", "ARRANGER": "arranger", "MESSAGE": "message",
             "DISC_ID": "discid", "UPC_EAN": "upc_ean", "GENRE": "genre",
             "ISRC": "isrc"}
    tracks = 0
    for ln in toc:
        if ln.startswith("CD_TEXT"):
            level = "disc" if not tracks else tracks
        elif ln.startswith("TRACK "):
            tracks += 1
        m = re.fullmatch(r'\s+([A-Z_]+) "(.*)"', ln)
        if m:
            want.setdefault(level, {})[names[m.group(1)]] = m.group(2)
    got = {lv: {k: v for k, v, _ in rows} for lv, rows in printed.items()}
    if not want or got != want:
        fail(f"contract_cdtext_row: the run printed {got}, and the .toc sets {want}")
    m = re.fullmatch(r"CD-TEXT:        present \(unknown language, (\d+) disc "
                     r"fields?, (\d+) of (\d+) tracks tagged\)", summary)
    if not m or (int(m.group(1)), int(m.group(2)), int(m.group(3))) != (
            len(want.get("disc", {})), len(want) - ("disc" in want), tracks):
        fail(f"contract_cdtext_row: the summary line {summary!r} does not count "
             f"the .toc's {len(want.get('disc', {}))} disc fields over "
             f"{tracks} tracks")


def _check_every_scenario_is_reachable():
    src = Path(__file__).read_text(encoding="utf-8")
    mb = (ROOT / "tests" / "meson.build").read_text(encoding="utf-8")
    block = re.search(r"rip_scenarios = \[(.*?)\]", mb, re.S)
    if not block:
        fail("registration: tests/meson.build has no rip_scenarios list, so "
             "nothing can say which scenarios run")
        return
    registered = set(re.findall(r"'([a-z0-9_]+)'", block.group(1)))
    defined = set(re.findall(r"^def sc_(\w+)", src, re.M))
    for name in sorted(defined - registered):
        if not re.search(r"(?<!def )\bsc_%s\s*\(" % re.escape(name), src):
            fail(f"registration: sc_{name}() is defined, is not in "
                 f"rip_scenarios, and nothing in this file calls it -- so it "
                 f"has never run and never will. A scenario that does not run "
                 f"looks exactly like one that passes")
    for name in sorted(registered - defined):
        fail(f"registration: rip_scenarios lists {name!r} and there is no "
             f"sc_{name}() to run")


_check_every_scenario_is_reachable()

with tempfile.TemporaryDirectory() as tmpdir:
    WORK = Path(tmpdir)

    # libcdio pairs .cue and .bin files by basename, so stage a copy per sheet
    for f in FIX.glob("*.cue"):
        shutil.copy(f, WORK)
    shutil.copy(FIX / "cdda.nrg", WORK)
    shutil.copy(FIX / "cdtext.toc", WORK)
    shutil.copy(FIX / "cdda.bin", WORK / "cdtext.bin")
    for name in ("basic", "pregap", "preemph", "ecd"):
        shutil.copy(FIX / "cdda.bin", WORK / f"{name}.bin")
    for name in ("mixed", "trailing"):
        shutil.copy(FIX / f"{name}.bin", WORK / f"{name}.bin")

    globals()[f"sc_{SCENARIO}"]()

if fails:
    print(f"{fails} check(s) failed")
    sys.exit(1)
if unprobed_notes:
    print(f"{SCENARIO} passed ({len(unprobed_notes)} check(s) UNPROBED)")
else:
    print(SCENARIO, "passed")
