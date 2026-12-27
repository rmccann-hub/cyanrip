#!/usr/bin/env python3
"""Everything the rig can check WITHOUT re-ripping a disc, in one run.

A full rip costs the better part of an hour and wears the media; almost nothing
either project needs to know actually requires one. This collects the checks
that do not -- argument integrity, the installed build's identity, the audio on
disk against the log that claims it, the two drive probes that read but never
rip -- writes every raw output into one directory, and prints a summary the
operator can paste back.

What it deliberately does NOT do:

  * rip anything, or write into the music library. Every file it creates lands
    under --out. The one cyanrip invocation that would otherwise litter the
    working directory (`-I` announces "Log(s) will be written to:" and means
    it) is given its own -D inside --out.
  * decide whether the rip was good. It reports measurements; the judgement is
    Platterpus's, per the ownership rule.
  * reach the network, except for the one optional manifest check, which is
    skipped rather than failed when it cannot.

Exit status is 0 when nothing FAILED. A skip is not a failure -- "did not run"
and "ran and found nothing" are different claims and the summary keeps them
apart.

Usage:

    tools/rig-check.py --album-dir ~/Music/rips/Artist/Album      # no disc
    tools/rig-check.py --album-dir ... --device /dev/sr0          # + drive
"""

import argparse
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import redact  # noqa: E402  tools/redact.py, beside this file

# EVERYTHING THIS WRITES IS UPLOADED, AND WHAT IS UPLOADED IS COMMITTED. The
# owner's rule of 2026-10-12 keeps home folders, the hostname and the owner's
# real name out of anything newly committed, through the export and filing
# tools. This script knows the first two exactly -- its own home and its own
# hostname -- so it replaces them as it writes, and tools/ingest-bundle.py
# does it again when the bundle is filed. What it prints to the terminal is
# not touched: that stays on the machine.
SCRUB_HOSTS = {socket.gethostname()} - {""}


def scrub(text):
    text = text.replace(str(Path.home()), "~")
    return redact.redact(text, hosts=SCRUB_HOSTS,
                         names=redact.local_names())[0]

OK, FAIL, SKIP, INFO = "OK", "FAIL", "SKIP", "INFO"
results = []


def record(name, status, detail, artifact=None):
    results.append((name, status, detail, artifact))
    mark = {OK: "  ok  ", FAIL: " FAIL ", SKIP: " skip ", INFO: " info "}[status]
    print(f"[{mark}] {name}: {detail}")
    return status


def run(argv, timeout=300, cwd=None):
    """Never raises. A tool that is missing is a skip, not a crash."""
    try:
        p = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, cwd=cwd)
        return p.returncode, p.stdout.decode(errors="replace")
    except FileNotFoundError:
        return None, f"{argv[0]}: not found"
    except subprocess.TimeoutExpired:
        return None, f"{argv[0]}: timed out after {timeout}s"


def save(out, name, text):
    p = out / name
    p.write_text(scrub(text), encoding="utf-8")
    return p.name


# ---------------------------------------------------------------- no disc ---

def check_build(out, crip):
    ec, txt = run([crip, "--version"], timeout=180)
    save(out, "version.txt", txt)
    if ec != 0:
        return record("build", FAIL, f"`{crip} --version` exited {ec}: {txt.strip()[:120]}",
                      "version.txt")
    m = re.search(r"^cyanrip (\S+) \(([^)]+)\)", txt, re.M)
    if not m:
        return record("build", FAIL, f"unrecognised banner: {txt.strip()[:120]}", "version.txt")
    ver, tag = m.group(1), m.group(2)
    if "-dirty" in tag:
        return record("build", FAIL, f"{ver} ({tag}) -- built from a tree with "
                      "uncommitted changes, so the SHA does not describe it", "version.txt")
    return record("build", INFO, f"{ver} ({tag})", "version.txt")


def check_manifest(out, crip):
    """Which published channel, if any, is installed. Optional and networked."""
    url = ("https://raw.githubusercontent.com/rmccann-hub/cyanrip/"
           "platterpus-fork/release-manifest.json")
    ec, txt = run(["curl", "-sSL", "--max-time", "20", url], timeout=40)
    if ec != 0:
        return record("manifest", SKIP, "could not fetch (offline is fine)")
    try:
        d = json.loads(txt)
    except Exception as e:
        return record("manifest", SKIP, f"not JSON: {e}")
    save(out, "release-manifest.json", txt)
    chans = d.get("channels", d)
    ec, vtxt = run([crip, "--version"], timeout=180)
    installed = re.search(r"^cyanrip (\S+) ", vtxt or "", re.M)
    installed = installed.group(1) if installed else "?"
    where = [c for c, v in chans.items()
             if isinstance(v, dict) and v.get("version") == installed]
    detail = ", ".join(f"{c}={chans[c]['version']}@{chans[c]['commit']}"
                       for c in chans if isinstance(chans[c], dict))
    if where:
        return record("manifest", OK, f"installed {installed} is channel "
                      f"{'/'.join(where)} | {detail}", "release-manifest.json")
    return record("manifest", INFO, f"installed {installed} matches no published "
                  f"channel | {detail}", "release-manifest.json")


def check_argv(out, crip, container):
    """Does anything between the caller and the binary alter the command line?

    Platterpus's self_check caught `-Z -l` being sent and not received, and
    neither side could tell where they went. -j writes its record from atexit,
    so this needs no disc and no successful run: point it at a device that
    cannot open and read back what argv actually arrived.
    """
    probes = [("shim", [crip])]
    if container and shutil.which("distrobox"):
        probes.append(("direct", ["distrobox", "enter", container, "--",
                                  "/usr/local/bin/cyanrip"]))

    seen = {}
    for label, prefix in probes:
        j = out / f"argv-{label}.json"
        ec, txt = run(prefix + ["--diagnostics", str(j), "-Z", "3", "-l", "1,2", "-N",
                                "-d", "/nonexistent.cue"], timeout=240)
        save(out, f"argv-{label}.txt", txt if isinstance(txt, str) else "")
        # A RUN THAT NEVER HAPPENED IS NOT A -j DEFECT. `run()` returns an exit
        # code of None for a program it could not execute at all and for one
        # that had to be killed, and this fell straight through to the
        # `j.exists()` arm below -- which reports "-j wrote no record at all,
        # which is the one job it has on a run that fails early". That is a
        # claim about cyanrip's behaviour, and it was asserted on a run where
        # cyanrip never ran: measured 2026-09-21 in a container with no cyanrip
        # installed, where check_build had already said so on the line above.
        # `none` and `unknown (reason)` are different claims -- this file's own
        # docstring says the summary keeps them apart -- so pass the reason
        # through and claim nothing about the record. The grade stays FAIL: on
        # the rig, a cyanrip that cannot be executed or that hangs is a
        # failure, and it is the SENTENCE that was wrong, not the severity.
        if ec is None:
            record(f"argv/{label}", FAIL,
                   f"the probe never completed ({txt.strip()}), so nothing is "
                   "known about whether -Z and -l arrive intact")
            continue
        if not j.exists():
            record(f"argv/{label}", FAIL,
                   f"cyanrip exited {ec} and --diagnostics wrote no record at all, which "
                   "is the one job it has on a run that fails early")
            continue
        try:
            inv = json.loads(j.read_text(encoding="utf-8")).get("invocation", "")
        except Exception as e:
            record(f"argv/{label}", FAIL, f"diagnostics record unreadable: {e}")
            continue
        seen[label] = inv
        missing = [f for f in ("-Z 3", "-l 1,2") if f not in inv]
        if missing:
            record(f"argv/{label}", FAIL,
                   f"dropped {missing} -- cyanrip received: {inv}",
                   f"argv-{label}.json")
        else:
            record(f"argv/{label}", OK, "-Z and -l both arrived intact",
                   f"argv-{label}.json")

    if len(seen) == 2:
        a, b = seen["shim"], seen["direct"]
        # Compare only the flags, not argv[0] or the -j path, which differ by
        # construction between the two invocations.
        norm = lambda s: re.sub(r"\S*cyanrip\s+-j\s+\S+", "", s).strip()
        if norm(a) == norm(b):
            record("argv/shim-vs-direct", OK, "identical once argv[0] and the "
                   "-j path are normalised out")
        else:
            record("argv/shim-vs-direct", FAIL,
                   f"the shim alters the command line\n    shim  : {a}\n    direct: {b}")
    elif probes and len(seen) < 2:
        record("argv/shim-vs-direct", SKIP,
               "no container given (--container) or distrobox absent, so the "
               "shim could not be compared against the binary")


CRIP_LOG_FUN512_MARKER = "Log FUN512: "   # src/fun512.h


def is_cyanrip_log(p):
    """Is this file a cyanrip rip log? Judged by its CONTENT, not its name.

    THE NAME FILTER THIS REPLACES NEVER MATCHED ANYTHING. It read
    `"EACcompatible" not in p.name`, and the file it exists to exclude is
    spelled `<album> (EAC-compatible).log` -- with a hyphen. Wrong by one
    character since the commit that introduced this tool, so every run has
    treated Platterpus's EAC-format export as a candidate rip log, and an album
    folder holds both. `tests/rip_images.py` had the spelling right in a comment
    the whole time.

    Found 2026-09-21 by running this tool against a real bundle rather than
    re-reading it: it bound to the export, and `checksum-inventory` then
    reported `ok  0 lines (0/0/0/0), rule says 3x0 + 0 = 0` -- a check satisfied
    by finding nothing, over an artifact nobody had asked about. Two defects,
    one of which hid the other, which is why both are fixed and both are tested.

    So this no longer guesses at a name. A cyanrip log names cyanrip on its
    first line -- `cyanrip_log.c:724` prints it, and its own comment calls that
    line contractual -- which makes it the one discriminator a rename cannot
    rot. A closed log also carries the FUN512 marker. EITHER is enough, because
    they fail in opposite directions: a log whose head a bundler elided keeps
    the marker, and a run killed before close keeps the banner. An EAC-format
    export has neither, whatever it is called.
    """
    try:
        with p.open("rb") as fh:
            head = fh.read(4096).decode("utf-8", errors="replace")
    except OSError:
        return False
    if re.match(r"cyanrip \S+ \(", head):
        return True
    try:
        return CRIP_LOG_FUN512_MARKER in p.read_text(encoding="utf-8",
                                                     errors="replace")
    except OSError:
        return False


def find_log(album):
    """The newest rip log at or beside `album`, or a REASON it found none.

    Returns (path, None) or (None, reason). One message for "that directory is
    not there" and "that directory has no log in it" was the same defect this
    script exists to report in other people's output: an absence that can mean
    two things and does not say which. It cost a live rig run, where the
    directory was known to hold a log and the script said only "no rip log
    found under <path>".

    Every path is printed in quotes, because the difference between a real
    failure and a shell that fed us a trailing space is invisible without
    them -- and that is a real possibility, not a hypothetical: a line
    continuation followed by spaces stops continuing the line."""
    if not album.exists():
        # A dead end is not an answer. Album directories here carry characters
        # a path cannot survive being retyped through -- this album's title
        # holds U+2236 RATIO standing in for a colon -- so "does not exist" is
        # far more often a transcription failure than a missing rip, and the
        # operator has no way to tell which from that sentence alone. Name what
        # IS beside it and the next command writes itself.
        near = album.parent
        if near.is_dir():
            sibs = sorted(d.name for d in near.iterdir() if d.is_dir())
            if sibs:
                shown = ", ".join(repr(x) for x in sibs[:6])
                more = f" (+{len(sibs) - 6} more)" if len(sibs) > 6 else ""
                return None, (f"{str(album)!r} does not exist. {str(near)!r} "
                              f"holds: {shown}{more} -- if one of those is the "
                              "album, the name differs by characters a copy-paste "
                              "cannot carry; select it with find rather than "
                              "retyping it")
            return None, (f"{str(album)!r} does not exist, and {str(near)!r} "
                          "holds no directories at all")
        return None, (f"{str(album)!r} does not exist, and neither does its "
                      f"parent {str(near)!r}")
    if not album.is_dir():
        return None, f"{str(album)!r} is not a directory"

    for where, d in (("in", album), ("beside", album.parent)):
        logs = sorted(d.glob("*.log"))
        cands = [p for p in logs if is_cyanrip_log(p)]
        if cands:
            # The parent fallback exists because -D {album_artist}/{album} can
            # put the log one level up. It is also how an EMPTY album directory
            # silently bound to an unrelated log during this script's own
            # testing, and reported it as the album's. Which directory the log
            # came from is therefore part of the answer, not a detail.
            return (max(cands, key=lambda p: p.stat().st_mtime), where), None
        if logs:
            names = ", ".join(repr(q.name) for q in logs[:4])
            more = f" (+{len(logs) - 4} more)" if len(logs) > 4 else ""
            return None, (f"{len(logs)} .log file(s) {where} {str(d)!r} and not "
                          "one is a cyanrip rip log -- none names cyanrip on its "
                          f"first line or carries a {CRIP_LOG_FUN512_MARKER!r} "
                          f"line: {names}{more}")
    n = len(list(album.iterdir()))
    return None, (f"{str(album)!r} exists and holds {n} entr{'y' if n == 1 else 'ies'}, "
                  "but no .log in it or beside it")


def check_verify_log(out, crip, log):
    ec, txt = run([crip, "--verify-log", str(log)], timeout=180)
    save(out, "verify-log.txt", txt)
    if ec == 0:
        return record("verify-log", OK, "the log verifies its own FUN512", "verify-log.txt")
    return record("verify-log", FAIL, f"exit {ec}: {txt.strip()[:160]}", "verify-log.txt")


def check_checksum_inventory(out, log):
    """Count the checksum lines, then check the count against the rule.

    Not against the track count: `Accurip 450:` is printed ONLY where v1 and v2
    both missed (cyanrip_log.c), so a disc with an offset-variant pressing has
    more lines than 3x tracks. We told Platterpus to assert 3x and that was
    wrong -- the near-miss-grep defect, committed inside the warning about it.
    """
    text = log.read_text(encoding="utf-8", errors="replace")
    # `Accurip` to `.36`, `AccurateRip` from `.37` (our round 44 lap 3 S25):
    # each key reads both, as the track delimiter below reads every spelling.
    counts = {k: len(re.findall(rf"^\s+{k.replace('Accurip', 'Accur(?:ip|ateRip)')}:", text, re.M))
              for k in ("EAC CRC32", "Accurip v1", "Accurip v2", "Accurip 450")}
    # EVERY SPELLING, DELIBERATELY. Round 22 renamed the per-track line from
    # `Track N ripped and encoded successfully!` to `Track N read
    # successfully!`, because the old one asserted an encode outcome that did
    # not exist when it printed, and round 36 renamed it to `Track N read with
    # no error reported.`, because AccurateRip could still reject the track.
    # This tool reads FILED rig logs as well as new ones, and every log filed
    # before each round carries the older wording -- rewriting the pattern to
    # the new spelling alone would silently count zero tracks in each of them. A tolerant pattern here is not the
    # matches-both-branches defect: it is a block DELIMITER over an artifact
    # whose format has a history, not an assertion about which one it found.
    TRACK_BLOCK = r"^Track \d+ (?:ripped|read)\b"
    tracks = len(re.findall(TRACK_BLOCK, text, re.M))
    both_missed = 0
    for blk in re.split(TRACK_BLOCK, text, flags=re.M)[1:]:
        v1 = re.search(r"^\s+Accur(?:ip|ateRip) v1:.*$", blk, re.M)
        v2 = re.search(r"^\s+Accur(?:ip|ateRip) v2:.*$", blk, re.M)
        if v1 and v2 and "accurately ripped" not in v1.group(0) \
                and "accurately ripped" not in v2.group(0):
            both_missed += 1
    want = 3 * tracks + both_missed
    got = sum(counts.values())
    detail = (f"{got} lines ({counts['EAC CRC32']}/{counts['Accurip v1']}/"
              f"{counts['Accurip v2']}/{counts['Accurip 450']}), "
              f"rule says 3x{tracks} + {both_missed} = {want}")
    # AN EMPTY LOG SATISFIES THIS RULE. `3x0 + 0 == 0` is true, and it reported
    # OK over a file with no track block in it at all -- measured 2026-09-21
    # against a real bundle, where a name filter that never matched had bound
    # this check to an EAC-format export. The selector is fixed above; this
    # floor is a SEPARATE fix, because a check that passes on nothing is a
    # defect whatever fed it. "Check that the data you are comparing is
    # non-trivial" is a rule this repo already carries, and the check written
    # to police the near-miss-grep defect was itself satisfiable by zero.
    if not tracks:
        return record("checksum-inventory", FAIL,
                      f"no `Track N ...` block in {log.name!r}, so nothing was "
                      f"counted -- {detail} is what an empty file scores, and "
                      "it says nothing about any rip")
    return record("checksum-inventory", OK if got == want else FAIL, detail)


def check_audio(out, log, album):
    tool = HERE / "audio-checksums.py"
    if not tool.exists():
        return record("audio-vs-log", SKIP,
                      f"{tool} not next to this script -- download it from the "
                      "same commit and re-run")
    ec, st = run([sys.executable, str(tool), "self-test"], timeout=120)
    if ec != 0:
        return record("audio-vs-log", SKIP,
                      "the checksum tool fails its own self-test, so nothing "
                      "it says about the files would mean anything")
    if not shutil.which("ffmpeg"):
        return record("audio-vs-log", SKIP, "ffmpeg not installed")

    flacs = sorted(album.glob("*.flac"))
    if not flacs:
        return record("audio-vs-log", SKIP, f"no .flac files in {album}")

    lines, differ, unusable, checked = [], [], [], 0
    for f in flacs:
        m = re.match(r"^(\d+)", f.name)
        if not m:
            continue
        n = int(m.group(1))
        ec, txt = run([sys.executable, str(tool), "check", "--log", str(log),
                       "--track", str(n), str(f)], timeout=300)
        lines.append(f"=== track {n}: {f.name} ===\n{txt}")
        checked += 1
        # 1 is "different audio", 2 is "could not compare at all". Collapsing
        # them reported a truncated FLAC as an expected supersede -- see
        # audio-checksums.py's header. Anything else is the tool itself failing.
        if ec == 1:
            differ.append(n)
        elif ec != 0:
            unusable.append(n)
    save(out, "audio-vs-log.txt", "\n".join(lines))

    # Zero files checked is not "every one matches". `flacs` is non-empty here
    # -- it was returned above if it were not -- so reaching this with checked
    # == 0 means every filename failed the leading-number match, and the check
    # examined nothing while wearing the word OK. A check that can be satisfied
    # by finding nothing is the defect this script exists to catch elsewhere.
    if checked == 0:
        return record("audio-vs-log", SKIP,
                      f"{len(flacs)} .flac file(s) in {album}, none with a "
                      "leading track number in the filename, so none could be "
                      "matched to a log track -- nothing was compared",
                      "audio-vs-log.txt")

    if unusable:
        return record("audio-vs-log", FAIL,
                      f"{checked} track(s) checked; could not be read at all: "
                      f"{', '.join(map(str, unusable))} -- an undecodable or "
                      "truncated file, which no re-rip explains"
                      + (f"; also differ: {', '.join(map(str, differ))}"
                         if differ else ""),
                      "audio-vs-log.txt")

    # A track whose file was replaced after the log was written MUST differ --
    # the log describes the read that was thrown away. So a mismatch is not by
    # itself a defect, and this reports rather than judges.
    #
    # Which is exactly why a difference is INFO and not OK. The script cannot
    # tell a superseded track from a corrupted one; only the consumer that did
    # the superseding knows which tracks it replaced. Grading it OK would put
    # a reassuring word on a line whose detail says two files do not match
    # their log, and a reader who greps the status is entitled to believe the
    # status.
    if differ:
        return record("audio-vs-log", INFO,
                      f"{checked} track(s) checked; differ: "
                      f"{', '.join(map(str, differ))} -- expected for any track "
                      "a re-rip superseded, a finding for any track it did not",
                      "audio-vs-log.txt")
    return record("audio-vs-log", OK,
                  f"{checked} track(s) checked; every one matches its log",
                  "audio-vs-log.txt")


# -------------------------------------------------------------- with disc ---

def optical_nodes():
    """Whatever optical device nodes this machine actually has."""
    import glob
    seen = []
    for pat in ("/dev/sr*", "/dev/scd*", "/dev/cdrom*", "/dev/dvd*"):
        seen += glob.glob(pat)
    return sorted(set(seen))


def device_usable(device):
    """(True, None) or (False, reason) -- checked ONCE, before any drive check.

    Every drive tool here fails differently on a device node that is not there,
    and each of those failures used to be interpreted as a result about the
    disc. On 2026-08-11 /dev/sr0 did not exist and this script reported
    `offset: no offset reported -- 'searched and did not find' is a result, not
    a failure`. Nothing was searched. That sentence turned a missing drive into
    a claim about the disc, which is the defect this whole script exists to
    report in other people's output, committed three times in its own.

    A precondition is the right shape for it: ask once, in language the reader
    can act on, rather than teaching three separate output parsers to recognise
    three separate spellings of "there is no drive".
    """
    if os.path.exists(device):
        return True, None
    others = [d for d in optical_nodes() if d != device]
    if others:
        return False, (f"{device!r} does not exist. This machine has: "
                       + ", ".join(repr(d) for d in others)
                       + " -- pass one of those to --device")
    return False, (f"{device!r} does not exist, and this machine has no optical "
                   "device node at all (no /dev/sr*, /dev/scd*, /dev/cdrom, "
                   "/dev/dvd). Nothing about a disc can be concluded from this run")


def check_cache_probe(out, crip, device):
    """-x, and -j for a complete record. Read-only: rips nothing, writes no
    audio. -D keeps the logfile -I announces inside --out instead of cwd."""
    j = out / "cache-probe.diagnostics.json"
    ec, txt = run([crip, "--cache-probe", "--diagnostics", str(j), "-I", "-N", "-d", device,
                   "-D", str(out / "probe-out")], timeout=600)
    save(out, "cache-probe.txt", txt if isinstance(txt, str) else "")
    m = re.search(r"^Cache probe:\s+(.*)$", txt or "", re.M)
    if not m:
        return record("cache-probe", FAIL,
                      f"no `Cache probe:` line (exit {ec})", "cache-probe.txt")
    return record("cache-probe", INFO, m.group(1), "cache-probe.txt")


def check_offset(out, crip, device):
    ec, txt = run([crip, "-f", "-d", device], timeout=900)
    save(out, "offset-autodetect.txt", txt if isinstance(txt, str) else "")
    m = re.search(r"^Drive offset of ([+-]\d+) found \(confidence: (\d+)\)", txt or "", re.M)
    if not m:
        # "searched and did not find" is a claim about the DISC and must not be
        # made when the search never started. cyanrip says so itself; believe it
        # rather than falling through to the reassuring branch.
        blocked = re.search(r"^(Unable to open device.*|.*No such file or directory.*)$",
                            txt or "", re.M)
        if ec != 0 or blocked:
            return record("offset", FAIL,
                          f"-f could not search (exit {ec})"
                          + (f": {blocked.group(1).strip()}" if blocked else "")
                          + " -- this says nothing about the disc",
                          "offset-autodetect.txt")
        return record("offset", INFO,
                      "-f ran to completion and reported no offset -- searched "
                      "and did not find, which is a result", "offset-autodetect.txt")
    return record("offset", INFO, f"{m.group(1)} at confidence {m.group(2)}",
                  "offset-autodetect.txt")


def cdparanoia_cache_size(txt):
    """cd-paranoia -A's cache figure, or None if it did not report one.

    Anchored on cd-paranoia's own heading, not on the word "cache" anywhere in
    the output. The loose pattern `cache.*?(\\d+)\\s*sector` with DOTALL spans
    lines and will happily return a number from somewhere else entirely -- it
    reported "0 sectors" once, from a run that had already failed.

    **`\\r` is normalised to `\\n` first, and that is the whole bug this
    function exists to hold fixed.** `re.M` makes `^` match after a newline and
    *not* after a carriage return, and cd-paranoia separates its progress output
    with `\\r`. So on the rig -- 2026-08-10, PIONEER BD-RW BDR-209D -- the tool
    printed `Approximate random access cache size: 137 sector(s)` and this check
    reported that it "did not fail, it declined to answer". The pattern was
    right; the line it was anchored to was not preceded by a `\\n`.

    That is the exact shape this project keeps re-finding: a check that can be
    satisfied by finding nothing, reporting an absence it never actually looked
    for. Found in round 9 while re-reading the rig transcript against the source.
    """
    return next((m.group(1) for m in
                 re.finditer(r"^\s*Approximate random access cache size:"
                             r"\s*(\d+)\s*sector", (txt or "").replace("\r", "\n"),
                             re.M)), None)


def check_cdparanoia_cache(out, device):
    """The only independent cross-check our -x number has ever had.

    cyanrip's probe has produced exactly one measurement in its existence and
    nothing corroborates it. cd-paranoia -A does its own cache analysis by a
    related method, so a wild disagreement is a finding about our probe.
    """
    exe = shutil.which("cd-paranoia") or shutil.which("cdparanoia")
    if not exe:
        return record("cdparanoia-cache", SKIP, "cd-paranoia not installed")
    ec, txt = run([exe, "-A", "-d", device], timeout=900)
    save(out, "cdparanoia-A.txt", txt if isinstance(txt, str) else "")

    size = cdparanoia_cache_size(txt)
    if size is not None:
        return record("cdparanoia-cache", INFO,
                      f"approximate random access cache size: {size} sectors",
                      "cdparanoia-A.txt")

    blocked = re.search(r"^.*(Could not stat|No such file or directory|"
                        r"Unable to open).*$", txt or "", re.M)
    if ec != 0 or blocked:
        return record("cdparanoia-cache", FAIL,
                      f"cd-paranoia could not reach the drive (exit {ec})"
                      + (f": {blocked.group(0).strip()[:80]}" if blocked else ""),
                      "cdparanoia-A.txt")
    return record("cdparanoia-cache", INFO,
                  "cd-paranoia completed but reported no cache size -- read the "
                  "file; it did not fail, it declined to answer",
                  "cdparanoia-A.txt")


# --------------------------------------------------------------------------

def downloads_folder(home=None, config=None):
    """The desktop's own Downloads folder, whatever its name and wherever it is,
    read as Platterpus's user_dirs.py reads it: a value that is not under $HOME
    or /, or is the home folder itself, is passed over, and a Downloads that is
    there and is no folder gives the home folder."""
    home = Path(home or Path.home())
    config = Path(config or os.environ.get("XDG_CONFIG_HOME") or home / ".config")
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
            folder = Path(value)
            break
    return home if os.path.lexists(folder) and not folder.is_dir() else folder


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--album-dir", type=Path,
                    help="a finished rip: its .log and .flac files")
    ap.add_argument("--device", help="e.g. /dev/sr0. Omit to skip every drive check.")
    ap.add_argument("--binary", default=os.path.expanduser("~/.local/bin/cyanrip"),
                    help="the cyanrip a caller would actually invoke (default: the shim)")
    ap.add_argument("--container", default="ripping",
                    help="distrobox container holding the real binary, for the "
                         "shim-vs-direct argv comparison")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    crip = args.binary if (os.path.sep in args.binary) else (shutil.which(args.binary) or args.binary)
    # UTC, in the form both programs stamp a run's folder and its file with
    # (Platterpus's round 48 lap 2 S38)
    stamp = time.strftime("%Y%m%dt%H%M%Sz", time.gmtime())
    # ONE PARENT FOLDER, NOT ONE PER RUN IN $HOME. The default used to be
    # `~/seam-check-<stamp>`, and the documented invocation, now the handshake
    # README's *Checking the rig without a rip*, passes no --out -- so every pre-flight
    # dropped another directory straight into the operator's home, and the
    # operator has asked both projects twice to stop doing that. The path is
    # still printed, still the thing to tar up, and now deletable in one go.
    #
    # In output-platterpus/ in Downloads, the one folder both programs write to
    # (our owner, 2026-12-26): the working folder in tests/, the file to send in
    # bundles/. It was `~/cyanrip-rig-checks/`, then `output-rig-check/`.
    top = downloads_folder() / "output-platterpus"
    out = args.out or top / "tests" / f"seam-check-{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    packed = (out.parent if args.out else top / "bundles") / f"{out.name}.tar.gz"
    packed.parent.mkdir(exist_ok=True)
    print(f"cyanrip rig check -- output in {out}\n")

    check_build(out, crip)
    check_manifest(out, crip)
    check_argv(out, crip, args.container)

    if args.album_dir:
        album = args.album_dir.expanduser()
        found, why = find_log(album)
        if not found:
            record("album", SKIP, why)
        else:
            log, where = found
            record("album", INFO, f"log: {str(log)!r}" + (
                "" if where == "in" else
                "  <- NOT in the album directory, found BESIDE it; check this "
                "is the right album's log"))
            check_verify_log(out, crip, log)
            check_checksum_inventory(out, log)
            check_audio(out, log, album)
    else:
        record("album", SKIP, "no --album-dir given")

    if args.device:
        ok, why = device_usable(args.device)
        if not ok:
            for n in ("cache-probe", "offset", "cdparanoia-cache"):
                record(n, SKIP, why)
        else:
            check_cache_probe(out, crip, args.device)
            check_offset(out, crip, args.device)
            check_cdparanoia_cache(out, args.device)
    else:
        for n in ("cache-probe", "offset", "cdparanoia-cache"):
            record(n, SKIP, "no --device given, so no drive check ran")

    manifest = [f"cyanrip rig check {stamp}",
                f"binary: {crip}",
                f"album:  {args.album_dir}",
                f"device: {args.device}", ""]
    for name, status, detail, artifact in results:
        manifest.append(f"{status:5}  {name:22}  {detail}"
                        + (f"   [{artifact}]" if artifact else ""))
    (out / "MANIFEST.txt").write_text(scrub("\n".join(manifest) + "\n"),
                                      encoding="utf-8")

    n_fail = sum(1 for r in results if r[1] == FAIL)
    n_skip = sum(1 for r in results if r[1] == SKIP)
    print(f"\n{len(results)} check(s): {n_fail} failed, {n_skip} skipped.")
    print(f"Pack {out} and upload the one file this makes:")
    print("  " + shlex.join(["tar", "--owner=0", "--group=0", "--numeric-owner", "-czf",
                             str(packed), "-C", str(out.parent), out.name]))
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
