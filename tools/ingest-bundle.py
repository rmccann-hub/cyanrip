#!/usr/bin/env python3
"""Read a delivered acceptance bundle -- VERDICT FIRST, omissions DERIVED.

WHY THIS EXISTS, and it is not hypothetical.

The 2026-09-03 bundle contained `session/transcript.txt` and `report.json`.
They said:

    transcript.txt:293   [ FAIL ] L366  wait-for-rip 10800   (10800.1s)
    report.json          "ok": false,  counts {pass: 217, fail: 5}

Neither was filed. Neither was read. cyanrip then published `CC-1 IS MET` into
three documents, and Platterpus corrected it three laps later from a file that
had been sitting in our own scratch directory the whole time.

TWO FAILURES, AND THE SECOND IS WHAT MADE THE FIRST INVISIBLE.

  1. The run's own verdict was never consulted. We read the rips inside the run
     and concluded about the run -- "I verified the list you sent" is not "I
     verified your inventory".

  2. The filing note was written from MEMORY of what was dropped. It said "what
     is NOT here, and it is a choice rather than an omission", named the JSONs
     and the screenshots, and did not name these two. An absence nobody can see
     reads as a complete bundle -- which is, word for word, what Platterpus's
     own SOURCES.txt says it exists to prevent, in a file we DID read.

So this tool does two things a human reading a tarball reliably does not:

  * It prints the RUN-LEVEL VERDICT before anything else, and exits non-zero if
    the bundle says the run failed. Not a summary of the rips -- the run's own
    `ok` flag and its own FAIL lines.

  * It DERIVES the not-filed list, as the set difference between what the
    archive holds and what was written. A hand-written omission list is the
    defect, not the remedy.

It deliberately does NOT judge rip quality. That is Platterpus's under
OWNERSHIP.md §3. It reports what the bundle asserts about itself.

AND IT SAYS WHETHER THE PAIR WAS THE NEWEST WHEN THE RUN BEGAN (round 30's
release-cycle proposal, D3, C4): *"a run tests only the newest pair ... A run
on anything else is not evidence"*. The 2026-09-28 14:42 run tested `.17` a
second time while `.18` was published mid-run. The report compares the build
the bundle ran with the newest release of ours at the run's start, by the
commit that added its row to `docs/release-ledger.tsv`, and the app with the
newest tag of theirs at that time when `--peer` names their tree. A commit
date is when the row was written, not when it was pushed, and the report says
so. A pair it cannot establish is `unknown`, never newest.

AND IT SAYS HOW EACH CYANRIP LOG ENDS (the operator, 2026-10-04): with a signed
completion footer, inside its footer, or with none. A log with no footer was
copied while cyanrip ran, or cyanrip was ended by a signal it cannot handle,
and the bundle cannot say which -- so that is what it prints.

AND WHAT IT FILES CARRIES NO PERSONAL DETAILS (the owner, 2026-10-12): home
folders become `~`, hostnames `host`, and the owner's real name, from a list
kept outside the repository, `the owner`; and a drive's serial number, which
its GET CONFIGURATION reply reports, becomes `*` byte for byte (the owner,
2026-12-21; tools/redact.py says how each is found). A redacted file is not the bundle's bytes, so SHA256SUMS gives the
filed file's hash AND the bundle's, and the archive's own hash still verifies
the delivery. A cyanrip log stops verifying with -Y once a path in it
changes, so its ORIGINAL is checked with -Y first, and the verdict is
recorded beside it: a filed log whose signature can no longer be checked is
only evidence if somebody checked it while it still could be.

AND BEFORE ANY OF IT, EACH MEMBER IS CHECKED AGAINST THE SENDER'S OWN HASH
(our data register's X7, in Platterpus's bundles since 2026-10-14). Their
MANIFEST.txt gives every member's SHA-256 of the bytes they wrote, in
sha256sum's format; a member whose bytes differ, or one listed and absent,
means the archive is not the bundle they wrote, and the tool stops with exit
3 having filed nothing. A bundle with no such hashes is reported as not
checked, which is not the same as intact. A send file from
tools/platterpus-gather.sh has no MANIFEST.txt but a SHA256SUMS, sha256sum's
own output over every file it packed, and that is checked the same way
(US-60; until 2026-12-09 it went unread).

AND EVERY FILED NAME LANDS UNDER --into (review C 1.7, 2026-10-27). A
member's name is the archive's, so each is resolved against --into before
anything is written; a name that resolves outside it stops the tool with
exit 3, the names listed and nothing filed.

AND AN ARCHIVE INSIDE THE ARCHIVE IS OPENED (US-60, 2026-12-09). A send file
from tools/platterpus-gather.sh holds each test's bundle, and each rip
bundle, as an archive of its own, and until then the ingest named each by
its hash and filed nothing in it, so every send file was taken apart by
hand. Now each member whose BYTES are a tar archive (never its name: the
gather script takes a bundle renamed on the way) is opened, one level down,
and read as a bundle is: checked against its own MANIFEST.txt, its verdict,
pair and endings reported apart from the rest, and its files filed under
the archive's own name, as a folder. The archive is still named by its hash
as not filed, and an archive inside it is not opened. Each name it holds
must land under that folder, so a name that climbs out of it, or is
absolute, stops the tool with exit 3, as a name outside --into does; so do
two names that would be filed on one path, as one would replace the other.

AND AFTER HR-2'S MOVE A RUN IS NOT FILED INTO THIS CHECKOUT (PROTOCOL.md v9
§17, point 10). Once docs/evidence-manifest.tsv exists, --into a run folder
under docs/ is refused: file into a staging directory outside the checkout,
write the folder's README there, then `tools/evidence.py file STAGING --as
docs/rig-NAME --push URL` builds the evidence commit on the branch's tip,
adds the manifest rows and copies the README here, and prints each file's
citation in point 6a's form. A pull request carrying those rows lands before
any lap cites them; the lap checker refuses a citation with no row.
"""

import argparse
import datetime
import hashlib
import io
import json
import lzma
import os
import pathlib
import re
import subprocess
import sys
import tarfile
import tempfile
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import redact  # noqa: E402
import evidence  # noqa: E402
import cyanrip_logs  # noqa: E402
LEDGER = "docs/release-ledger.tsv"
BANNER = re.compile(r"cyanrip (\S+) \(platterpus-fork-g([0-9a-f]{7,40})\)")

# Files whose CONTENT states the outcome of the run, as opposed to the outcome
# of a rip inside it. Ordered by how directly they answer "did the run pass".
VERDICT_FILES = ("report.json", "transcript.txt")

# Extensions filed in full. Everything else is recorded by hash and named.
# `.jsonl` since 2026-12-09 (US-60): the drive-speed history is one, under
# `app/` in a send file from tools/platterpus-gather.sh and under
# `session/artifacts/` in a bundle. Until then it was named as not filed, so
# each filing from the census of 2026-12-04 on renamed it `.jsonl.txt` by hand.
TEXT_SUFFIXES = (".log", ".cue", ".txt", ".toc", ".md", ".jsonl")

# Platterpus's warnings, errors and crashes alone, from 0.7.144 (its R462), and
# the older parts it rotates to, whose names end in a number and not in .txt.
PROBLEMS_FILE = re.compile(r"problems\.txt(\.\d+)?")

# CYANRIP'S OWN --diagnostics RECORDS ARE FILED, whatever their name or folder.
# Until 2026-11-11 a record was a .json, so it was named as not filed and
# dropped: all 83 of round 39's five-rip run, under `ripperdiagnostics/`, the
# per-second CRCs our round 39 lap 1 S10 asked to have bundled. Known by what
# the file says it is, its "schema", never by a name or a path, which the
# sender chooses (the 2026-10-06 bundle kept them under session/diagnostics/).
RECORD_SCHEMA = "cyanrip-diagnostics/"


def is_cyanrip_record(name, data):
    """True for a JSON member whose own schema names a cyanrip record."""
    if pathlib.PurePosixPath(name).suffix.lower() != ".json":
        return False
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False
    return (isinstance(doc, dict) and isinstance(doc.get("schema"), str)
            and doc["schema"].startswith(RECORD_SCHEMA))

FAIL_LINE = re.compile(r"^\s*\[\s*FAIL\s*\]", re.M)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


# The sender's hash of each member, in sha256sum's own format at column 0 of
# MANIFEST.txt (Platterpus since 2026-10-14, our data register's X7): a hash,
# two spaces, the member's name, with a leading backslash when the name
# escapes a backslash or a newline, as GNU sha256sum writes it.
MANIFEST_HASH = re.compile(r"^(\\?)([0-9a-f]{64})  (.+)$", re.M)

# A send file's SHA256SUMS is sha256sum's own output: tools/platterpus-gather.sh
# runs `find . -type f ! -name SHA256SUMS -exec sha256sum {} +` in the
# send-<time>/ folder it packs, so each name is relative to that folder and
# starts `./`. The same line as above, or `hash *name` from --binary.
SUMS = "SHA256SUMS"
SUMS_HASH = re.compile(r"^(\\?)([0-9a-f]{64}) [ *](.+)$", re.M)


def hash_list(data, pattern):
    """{name: digest} from sha256sum's lines, each escaped name unescaped as
    GNU sha256sum escapes it."""
    listed = {}
    for esc, digest, name in pattern.findall(data.decode("utf-8", "replace")):
        if esc:
            name = re.sub(r"\\(.)", lambda m: "\n" if m.group(1) == "n"
                          else m.group(1), name)
        listed[name] = digest
    return listed


def sums_member(members):
    """The archive's SHA256SUMS and the folder its names are relative to: at
    the archive's root, or at the root of its one top-level folder, which is
    where tools/platterpus-gather.sh puts it. (None, None) if neither."""
    norm = {pathlib.PurePosixPath(n).as_posix(): n for n in members}
    if SUMS in norm:
        return norm[SUMS], ""
    tops = {pathlib.PurePosixPath(n).parts[:1] for n in members}
    if len(tops) == 1:
        top = tops.pop()
        if top and f"{top[0]}/{SUMS}" in norm:
            return norm[f"{top[0]}/{SUMS}"], top[0]
    return None, None


def compare_hashes(members, listed, own, label, whole):
    """The members against one list of the sender's hashes, keyed by member
    name. Returns (refused, lines)."""
    changed = [n for n, d in sorted(listed.items())
               if n in members and sha256(members[n]) != d]
    missing = sorted(n for n in listed if n not in members)
    unlisted = sorted(n for n in members if n not in listed and n != own)
    lines = []
    for n in changed:
        lines.append(f"  CHANGED: {n} -- the sender's SHA-256 is "
                     f"{listed[n]}, the archive's member is "
                     f"{sha256(members[n])}")
    for n in missing:
        lines.append(f"  LISTED, NOT IN THE ARCHIVE: {n}")
    good = len(listed) - len(changed) - len(missing)
    lines.append(f"  {good} of {len(listed)} member(s) the {label} hashes "
                 f"match it byte for byte.")
    if unlisted:
        lines.append(f"  {len(unlisted)} member(s) carry no hash of the "
                     f"sender's, so are not checked: " + ", ".join(unlisted))
    refused = bool(changed or missing)
    if refused:
        lines.append(f"  REFUSED: {len(changed) + len(missing)} member(s) "
                     f"differ from the sender's {label}, so this archive is "
                     f"not {whole}. Nothing is filed.")
    return refused, lines


def check_sender_hashes(members):
    """Each member against the SHA-256 the sender gives it: in MANIFEST.txt,
    a Platterpus bundle's, and in SHA256SUMS, a send file's (US-60: until
    2026-12-09 a send file's went unchecked, as only MANIFEST.txt was read).

    Returns (refused, lines). A hash the sender computed from the bytes it
    wrote is a second witness: without it a member changed after the export
    is filed as though it were the sender's. When the archive gives no hashes
    the lines say so, because "nothing was checked" is not "every member is
    intact"."""
    manifest = members.get("MANIFEST.txt")
    sums, folder = sums_member(members)
    if manifest is None and sums is None:
        return False, ["  NO MANIFEST.txt at the archive's root: no member is "
                       "checked against a sender's hash.",
                       "  This is NOT 'every member is intact'."]
    refused, checked, lines = False, False, []
    if manifest is not None:
        listed = hash_list(manifest, MANIFEST_HASH)
        if listed:
            checked = True
            refused, lines = compare_hashes(members, listed, "MANIFEST.txt",
                                            "MANIFEST",
                                            "the bundle the sender wrote")
        else:
            lines.append("  MANIFEST.txt gives no SHA-256 for any member (a "
                         "bundle exported before 2026-10-14): no member is "
                         "checked against "
                         + ("it." if sums else "a sender's hash."))
    if sums is not None:
        lines.append(f"  {sums}, the sender's list in sha256sum's format:")
        norm = {pathlib.PurePosixPath(n).as_posix(): n for n in members}
        listed = {}
        for name, digest in hash_list(members[sums], SUMS_HASH).items():
            key = pathlib.PurePosixPath(folder, name).as_posix()
            listed[norm.get(key, key)] = digest
        if listed:
            checked = True
            r, more = compare_hashes(members, listed, sums, SUMS,
                                     "what the sender packed")
            refused = refused or r
            lines += more
        else:
            lines.append(f"  {sums} gives no SHA-256 for any member: no "
                         f"member is checked against it.")
    if not checked:
        lines.append("  This is NOT 'every member is intact'.")
    return refused, lines


def read_verdict(members):
    """What the bundle says about ITS OWN run. Returns (ok, lines)."""
    out, ok = [], None
    for name, data in members.items():
        base = os.path.basename(name)
        if base == "report.json":
            try:
                d = json.loads(data)
            except Exception as e:
                out.append(f"  {name}: UNPARSEABLE ({e})")
                continue
            if "ok" in d:
                ok = bool(d["ok"]) if ok is None else (ok and bool(d["ok"]))
                out.append(f"  {name}: ok = {d['ok']!r}")
            if "counts" in d:
                out.append(f"  {name}: counts = {d['counts']}")
        elif base == "transcript.txt":
            text = data.decode("utf-8", errors="replace")
            fails = FAIL_LINE.findall(text)
            if fails:
                ok = False
                out.append(f"  {name}: {len(fails)} [ FAIL ] line(s)")
                for m in FAIL_LINE.finditer(text):
                    line_no = text.count("\n", 0, m.start()) + 1
                    line = text[m.start():text.find("\n", m.start())]
                    out.append(f"      :{line_no}  {line.strip()[:96]}")
            elif not text.strip():
                # A clean result must name its population, or it prints the
                # same over nothing as over a whole run. Platterpus's round 28
                # lap 2 S19-S20: a secret scan that read 0 commits and said
                # "no leaks found". An empty transcript is not a clean one.
                out.append(f"  {name}: EMPTY, {len(data)} byte(s) -- it records "
                           f"nothing, which is not 'no failures'")
            else:
                n = len(text.splitlines())
                out.append(f"  {name}: no [ FAIL ] lines in {n} line(s)")
    return ok, out


def when(text):
    """An ISO 8601 time as an aware datetime, or None."""
    try:
        t = datetime.datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)


def read_pair(members):
    """What the bundle says it ran: (start, end, ripper builds, app, start's file)."""
    started, ended, app, builds, start_from = None, None, None, {}, None
    for name, data in sorted(members.items()):
        base = os.path.basename(name)
        if base in ("script-report.json", "report.json"):
            try:
                d = json.loads(data)
            except Exception:
                continue
            if started is None and when(str(d.get("started_at", ""))):
                started = when(d["started_at"])
                start_from = name
                # No end field exists. The start plus the sum of the steps'
                # own times is when the last step finished, not counting any
                # gap between steps, so it is the earliest the run can have
                # ended.
                steps = d.get("steps") or []
                total = sum(float(s.get("elapsed_s") or 0) for s in steps
                            if isinstance(s, dict))
                if steps:
                    ended = started + datetime.timedelta(seconds=total)
            if app is None and d.get("app_version"):
                app = str(d["app_version"])
        elif base == "COMPONENTS.json" and app is None:
            try:
                app = str(json.loads(data).get("app") or "") or None
            except Exception:
                pass
        # The ripper is read from what the ripper printed: the version probe
        # and each log's banner. Every build named is kept, so a bundle that
        # ran two builds says two and is not reduced to the first. The probe
        # is `rig-check-ripper-version.txt` once filed and
        # `session/run/rig-check/ripper-version.txt` in their tarball; only
        # the first was matched, so a raw bundle's probe was never read.
        if base in ("rig-check-ripper-version.txt", "ripper-version.txt") \
                or name.endswith(".log"):
            first = data[:400].decode("utf-8", errors="replace")
            m = BANNER.search(first.splitlines()[0] if first else "")
            if m:
                builds.setdefault(m.group(2)[:7], (m.group(1), []))[1].append(name)
        # And the transcript, where section A's `cyanrip --version` step and
        # the wrapper probe relay the binary's banner verbatim. A run that
        # stops before any rip has no log and no rig-check, and the
        # transcript is then the only place the banner is (the 2026-10-04
        # runs stopped at section E). Only a line that IS the banner counts,
        # after an optional `output: `: the transcript also names builds in
        # prose -- the approved pair, a rig-check INFO line -- and those are
        # claims about a build, not a build printing itself.
        elif base == "transcript.txt":
            text = data.decode("utf-8", errors="replace")
            for n, line in enumerate(text.splitlines(), 1):
                bare = line.strip()
                if bare.startswith("output: "):
                    bare = bare[len("output: "):]
                m = BANNER.fullmatch(bare)
                if m:
                    builds.setdefault(m.group(2)[:7], (m.group(1), []))[1] \
                        .append(f"{name}:{n}")
    return started, ended, builds, app, start_from


def publications(root=ROOT):
    """Each release row of the ledger with the commit that added it.

    Returns [(seq, version, commit, published_at, by)], or None outside a git
    checkout. published_at is that commit's committer date: when the row was
    written, which is not when it was pushed.
    """
    try:
        r = subprocess.run(
            ["git", "-C", str(root), "log", "--reverse", "-p", "--no-color",
             "--format=@@commit %h %cI", "--", LEDGER],
            capture_output=True, text=True, timeout=60, encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    out, seen, commit, date = [], set(), None, None
    for line in r.stdout.splitlines():
        if line.startswith("@@commit "):
            _, commit, stamp = line.split(" ", 2)
            date = when(stamp)
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        cols = line[1:].split("\t")
        if len(cols) < 4 or not cols[0].strip().isdigit():
            continue
        seq = int(cols[0])
        if seq in seen:
            continue
        seen.add(seq)
        out.append((seq, cols[2].strip(), cols[3].strip(), date, commit))
    return out


def peer_releases(peer):
    """Their tags v*, each with its creator date: [(tag, date)], or None."""
    try:
        r = subprocess.run(
            ["git", "-C", str(peer), "for-each-ref", "refs/tags/v*",
             "--format=%(refname:short)\t%(creatordate:iso-strict)"],
            capture_output=True, text=True, timeout=60, encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    tags = []
    for line in r.stdout.splitlines():
        tag, _, stamp = line.partition("\t")
        if when(stamp):
            tags.append((tag, when(stamp)))
    return tags


def peer_is_shallow(peer):
    """Whether their clone is shallow, where a tag's absence proves nothing."""
    try:
        r = subprocess.run(["git", "-C", str(peer), "rev-parse",
                            "--is-shallow-repository"],
                           capture_output=True, text=True, timeout=60, encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and r.stdout.strip() == "true"


def probe_and_pins(members):
    """The builds the version probe printed, and the builds the run's own
    `install-ripper (fork-pin)` steps installed: (set, set) of 7-hex shas."""
    probe, pins = set(), set()
    for name, data in members.items():
        base = os.path.basename(name)
        if base in ("rig-check-ripper-version.txt", "ripper-version.txt"):
            first = data[:400].decode("utf-8", errors="replace")
            m = BANNER.search(first.splitlines()[0] if first else "")
            if m:
                probe.add(m.group(2)[:7])
        elif base in ("script-report.json", "report.json"):
            try:
                steps = json.loads(data).get("steps") or []
            except Exception:
                continue
            for st in steps:
                if not isinstance(st, dict):
                    continue
                if str(st.get("source", "")).startswith("install-ripper (fork-pin)"):
                    m = re.search(r"-> ([0-9a-f]{7,40})", str(st.get("detail", "")))
                    if m:
                        pins.add(m.group(1)[:7])
    return probe, pins


def judge_ours(sha, version, started, ended, root, out):
    """Whether one build was the newest release at the run's start, and
    whether a newer one came out before its end: lines appended to out."""
    pubs = publications(root)
    if pubs is None:
        out.append(f"  cyanrip: ran {version} at {sha}; unknown whether "
                   f"newest (no git history of {LEDGER} to read)")
    else:
        before = [p for p in pubs if p[3] is not None and p[3] <= started]
        mine = [p for p in pubs if p[2][:7] == sha]
        newest = max(before, key=lambda p: p[0]) if before else None
        if newest and newest[2][:7] == sha:
            out.append(f"  cyanrip: NEWEST -- ran {version} at {sha}, "
                       f"release_seq {newest[0]}, the newest in {LEDGER} at "
                       f"the run's start (its row added by {newest[4]} at "
                       f"{newest[3].isoformat()}, a commit date, not a push)")
        elif mine and mine[0][3] is not None and mine[0][3] > started:
            out.append(f"  cyanrip: NOT YET PUBLISHED -- ran {version} at "
                       f"{sha}, whose ledger row was added by {mine[0][4]} "
                       f"at {mine[0][3].isoformat()}, after the run began")
        elif mine:
            out.append(f"  cyanrip: STALE -- ran {version} at {sha}, "
                       f"release_seq {mine[0][0]}; {newest[1]} at "
                       f"{newest[2]}, release_seq {newest[0]}, was published "
                       f"by {newest[4]} at {newest[3].isoformat()}, before "
                       f"the run began. Not evidence under D3")
        else:
            out.append(f"  cyanrip: NOT A RELEASE -- ran {version} at {sha}, "
                       f"which no row of {LEDGER} names (a test pin, or an "
                       f"unreleased build)")
        # D3's own case: 2026-09-28 14:42 ran .17, newest at its start,
        # and .18 was published at 17:32 while it ran.
        base_seq = mine[0][0] if mine else None
        during = [p for p in pubs if p[3] is not None and ended is not None
                  and started < p[3] <= ended
                  and (base_seq is None or p[0] > base_seq)]
        for p in during:
            out.append(f"  cyanrip: SUPERSEDED DURING THE RUN -- {p[1]} at "
                       f"{p[2]}, release_seq {p[0]}, was published by {p[4]} "
                       f"at {p[3].isoformat()}, before the run ended")


def report_pair(members, peer=None, root=ROOT):
    """D3: was the bundle's pair the newest when its run began? Lines to print."""
    started, ended, builds, app, start_from = read_pair(members)
    out = []
    if started is None:
        out.append("  run start: unknown (no started_at in a script-report.json "
                   "or report.json), so neither side can be judged newest")
    else:
        out.append(f"  run start: {started.isoformat()} (started_at in "
                   f"{start_from})")
        if ended is not None:
            out.append(f"  run end:   {ended.isoformat()} at the earliest (the "
                       f"start plus the sum of the report's step times)")

    # ---- ours ----
    probe, pins = probe_and_pins(members)
    under_test = None
    if len(builds) > 1 and len(probe) == 1 and probe <= set(builds) \
            and set(builds) - probe <= pins:
        # A build-comparison run installs the approved pin for its A/B rips
        # and puts the build under test back, so two builds is its design:
        # 2026-12-18 ran .39 with .38 installed for six rips and was read as
        # "not one pair". The version probe names the build the run began
        # with; every other build is one the run's own install-ripper
        # (fork-pin) step installed, so the probe's build is the one judged.
        under_test = next(iter(probe))
        others = ", ".join(f"{builds[o][0]} {o}" for o in sorted(set(builds) - probe))
        out.append(f"  cyanrip: the bundle ran {len(builds)} builds: "
                   f"{builds[under_test][0]} {under_test}, which its version "
                   f"probe names, and {others}, which its own install-ripper "
                   f"(fork-pin) steps installed for their A/B rips; the first "
                   f"is judged")
    if not builds:
        out.append("  cyanrip: unknown (no banner in the version probe, the "
                   "transcript or any log), so it cannot be shown newest")
    elif len(builds) > 1 and under_test is None:
        names = ", ".join(f"{v} {sha}" for sha, (v, _) in sorted(builds.items()))
        out.append(f"  cyanrip: the bundle ran {len(builds)} builds ({names}); a "
                   f"run on more than one ripper is not one pair")
    elif started is not None:
        sha = under_test or next(iter(builds))
        judge_ours(sha, builds[sha][0], started, ended, root, out)

    # ---- theirs ----
    if app is None:
        out.append("  app: unknown (no app_version in the report and no app in "
                   "COMPONENTS.json), so it cannot be shown newest")
    elif peer is None:
        out.append(f"  app: ran {app}; unknown whether newest (no --peer tree "
                   f"given, and their releases are their tags)")
    elif started is not None:
        tags = peer_releases(peer)
        if tags is None:
            out.append(f"  app: ran {app}; unknown whether newest (no tags "
                       f"readable in {peer})")
        else:
            before = [t for t in tags if t[1] <= started]
            newest = max(before, key=lambda t: t[1]) if before else None
            mine = [t for t in tags if t[0] == f"v{app}"]
            if newest and newest[0] == f"v{app}":
                out.append(f"  app: NEWEST -- ran {app}, tag {newest[0]} of "
                           f"{newest[1].isoformat()}, the newest tag at the "
                           f"run's start (a tag's creator date, not a push)")
            elif mine and mine[0][1] > started:
                out.append(f"  app: NOT YET TAGGED -- ran {app}, whose tag "
                           f"{mine[0][0]} is dated {mine[0][1].isoformat()}, "
                           f"after the run began")
            elif mine:
                out.append(f"  app: STALE -- ran {app}; {newest[0]} is dated "
                           f"{newest[1].isoformat()}, before the run began. Not "
                           f"evidence under D3")
            elif peer_is_shallow(peer):
                # US-75: a shallow clone may hold none of the tags fetched
                # since, so a missing tag there is no answer. 2026-12-16's
                # reading called 0.7.137 NOT A RELEASE from such a clone.
                out.append(f"  app: UNKNOWN -- ran {app}, and {peer} has no tag "
                           f"v{app}, but it is a shallow clone, whose tags may "
                           f"not all be fetched: run git -C {peer} fetch --tags, "
                           f"then this again")
            else:
                out.append(f"  app: NOT A RELEASE -- ran {app}, and {peer} has "
                           f"no tag v{app}")
            base = mine[0][1] if mine else None
            for tag, stamp in sorted((t for t in tags if ended is not None
                                      and started < t[1] <= ended
                                      and (base is None or t[1] > base)),
                                     key=lambda t: t[1]):
                out.append(f"  app: SUPERSEDED DURING THE RUN -- {tag} is "
                           f"dated {stamp.isoformat()}, before the run ended")
    return out


FOOTER = re.compile(r"^Rip completed:  (.*)$", re.M)
SIGNED = re.compile(r"^Log FUN512: \S+$", re.M)


def report_endings(members):
    """How each cyanrip log in the bundle ends. Lines to print, and how many
    have no completion footer.

    THE OPERATOR ASKED FOR THIS, 2026-10-04: *"maybe include a check to make
    sure this is true on program close and in the logs"*, after a bundle whose
    secure re-read log ended mid-track with no footer. That run's app log shows
    the bundle was written in the second the script was stopped, with no line
    signalling or reaping the ripper, which was still re-reading. So the log
    was copied while cyanrip was writing it, and closing both programs
    afterwards did not change what the bundle holds.

    A log is read as cyanrip's own record: the banner on its first line, then
    the `Rip completed:` line and the `Log FUN512:` signature that every exit
    cyanrip handles writes (a finished rip; SIGTERM and SIGINT; SIGHUP from
    `.20`). A log with neither was copied while cyanrip ran, or cyanrip was
    ended by a signal it cannot handle (SIGKILL, SIGQUIT, a second signal).
    The bundle cannot tell those apart, and this says so rather than choose.
    """
    out, unfinished = [], 0
    logs, versions = [], []
    for name, data in sorted(members.items()):
        # US-75: a log is cyanrip's by its banner, read below; the ending only
        # narrows which files are opened. Platterpus files a securing pass's
        # log as `.platterpus-securing-pass.txt`, and the twelve of 2026-12-14
        # went unread here, read by hand instead, while this took `.log` alone.
        # And a chase re-read's as one section of a sectioned file, which
        # cyanrip_logs splits: the 105 of 2026-12-14 went unread here, and our
        # round 46 lap 1 S16 then said they were not in the bundle.
        if not name.endswith((".log", ".txt")):
            continue
        text = data.decode("utf-8", errors="replace")
        # A banner and nothing after it is `cyanrip --version`'s output, which
        # a rig check keeps as `ripper-version.txt`: on 2026-12-18 it was the
        # one NO FOOTER, a false alarm read as a log cut short. It is named,
        # not counted: a log stops after its banner only if cyanrip died there.
        if not name.endswith(".log") and BANNER.fullmatch(text.strip()):
            versions.append(name)
            continue
        for k, n, log in cyanrip_logs.logs(text):
            logs.append((f"{name} (section {k} of {n})" if n else name, log))
    for name in versions:
        out.append(f"  version:   {name} -- the banner alone, cyanrip --version's "
                   f"output, not a log")
    if not logs:
        return ["  no cyanrip log in the bundle (none opens with a banner)"], 0
    for name, text in logs:
        footer = FOOTER.search(text)
        signed = SIGNED.search(text)
        lines = text.splitlines()
        if footer and signed:
            out.append(f"  ended:     {name} -- Rip completed:  {footer.group(1)}")
        elif footer:
            out.append(f"  UNSIGNED:  {name} -- Rip completed:  {footer.group(1)}, "
                       f"and no Log FUN512: line, so the log stops inside its "
                       f"own footer")
            unfinished += 1
        else:
            unfinished += 1
            last = next((l for l in reversed(lines) if l.strip()), "")
            out.append(f"  NO FOOTER: {name} -- {len(lines)} lines, the last "
                       f"reading {last.strip()[:90]!r}")
    if unfinished:
        out.append("")
        out.append(f"  ***  {unfinished} of {len(logs)} cyanrip log(s) did not "
                   f"reach a signed completion footer.  ***")
        out.append("  cyanrip writes one on every exit it handles: a finished "
                   "rip, SIGTERM,")
        out.append("  SIGINT, and SIGHUP from .20. Each log above without one "
                   "was copied while")
        out.append("  cyanrip was still running, or cyanrip was ended by a "
                   "signal it cannot")
        out.append("  handle (SIGKILL, SIGQUIT, a second signal). This bundle "
                   "cannot say which;")
        out.append("  the log on the rig's disk can: if it now ends with a "
                   "footer, it ran on.")
    else:
        out.append(f"  every one of the {len(logs)} cyanrip log(s) ends with a "
                   f"signed completion footer")
    return out, unfinished


def all_verify(said):
    """Whether a file's -Y phrase says every log in it verifies: `verifies`
    for one log, `N of N signed section(s) verify` for a sectioned file"""
    m = re.fullmatch(r"(\d+) of (\d+) signed section\(s\) verify", said)
    return said == "verifies" or bool(m and m.group(1) == m.group(2))


def verify_original(crip, name, data):
    """`-Y` on a cyanrip log's delivered bytes, before redaction changes them.
    Returns a phrase for SHA256SUMS. Never raises: a check that could not run
    says why, which is a different claim from one that failed."""
    if not crip or not pathlib.Path(crip).is_file():
        return f"not run (no cyanrip binary at {crip})"
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / os.path.basename(name)
        p.write_bytes(data)
        try:
            r = subprocess.run([str(crip), "-Y", str(p)], capture_output=True,
                               text=True, timeout=60, encoding="utf-8")
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"not run ({e})"
    return "verifies" if r.returncode == 0 else \
        f"does NOT verify (exit {r.returncode})"


def read_members(tf):
    """An open archive's regular files as {name: bytes}. A link, a device or
    a folder is not a file: it is never written, so never followed."""
    members = {}
    for m in tf.getmembers():
        if not m.isfile():
            continue
        f = tf.extractfile(m)
        members[m.name] = f.read() if f else b""
    return members


# What a damaged or foreign archive raises while it is read: tarfile's own
# errors, and the decompressors' as they reach it unwrapped.
ARCHIVE_ERRORS = (tarfile.TarError, EOFError, OSError, zlib.error,
                  lzma.LZMAError)


def open_inner(data):
    """A member read as an archive: (its members, None) when its bytes are a
    tar archive, compressed or not, holding anything; (None, None) when they
    are not one; and (None, reason) when they open as one and cannot be read
    whole, which is said rather than filed in part.

    "Holding anything", because to tarfile 1 KiB of zero bytes is an archive
    with nothing in it, two end blocks, and a zero-filled member is not a
    bundle: the first draft opened a 2 KiB one, in a run against the tool
    as it was before, which filed it as it files any binary."""
    try:
        tf = tarfile.open(fileobj=io.BytesIO(data), mode="r:*")
    except ARCHIVE_ERRORS:
        return None, None
    try:
        with tf:
            if not tf.getmembers():
                return None, None
            return read_members(tf), None
    except ARCHIVE_ERRORS as e:
        return None, f"{type(e).__name__}: {e}"


def unit_heading(prefix, unit):
    """The line naming whose members a block reports, once there are several."""
    if prefix:
        return (f"  -- {prefix}: an archive inside it, opened, "
                f"{len(unit)} member(s) --")
    return "  -- the delivered archive's own members --"


def print_verdict(members):
    """Section 1 for one archive's members. Returns the `ok` it read."""
    ok, lines = read_verdict(members)
    if not lines:
        print("  NO VERDICT FILE FOUND. Looked for: " + ", ".join(VERDICT_FILES))
        print("  This is NOT 'the run passed'. It is 'the bundle does not say'.")
    else:
        print("\n".join(lines))
    print()
    if ok is False:
        print("  ***  THE BUNDLE SAYS THE RUN DID NOT PASS.  ***")
        print("  Do not describe this session as a pass. Rips inside a failed")
        print("  run are still evidence about the ripper; the run is not.")
    elif ok is True:
        print("  The bundle asserts the run passed. Check the sections you")
        print("  care about anyway -- `ok` is their aggregate, not ours.")
    elif lines:
        print("  Nothing here asserts that the run passed or failed: no")
        print("  report.json declares `ok`. This is NOT 'the run passed'.")
    print()
    return ok


def files_in_full(name, data):
    """Whether a member is filed, rather than named by its hash.

    A VERDICT FILE IS ALWAYS FILED, whatever its extension. The first draft
    of this tool keyed only on TEXT_SUFFIXES, so `report.json` -- the file
    that carries `ok` -- was named as not-filed and dropped. That is the same
    defect the tool exists to prevent, reproduced in the act of writing it,
    and tests/ingest_bundle.py is what found it."""
    return (os.path.basename(name) in VERDICT_FILES
            or PROBLEMS_FILE.fullmatch(os.path.basename(name)) is not None
            or is_cyanrip_record(name, data)
            or pathlib.PurePosixPath(name).suffix.lower() in TEXT_SUFFIXES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--into", help="directory to file into (docs/rig-...)")
    ap.add_argument("--verdict-only", action="store_true",
                    help="read and report the run's verdict; write nothing")
    ap.add_argument("--peer", help="a clone of Platterpus's repository, whose "
                    "tags say which app release was newest when the run began")
    ap.add_argument("--cyanrip", default=str(ROOT / "build" / "src" / "cyanrip"),
                    help="the binary that checks a log's signature with -Y "
                         "before redaction changes it")
    ap.add_argument("--names", help="the owner's names, one per line, in a "
                    "file outside the repository (default: $"
                    f"{redact.NAMES_ENV}, else {redact.NAMES_FILE})")
    args = ap.parse_args()

    blob = pathlib.Path(args.archive).read_bytes()
    print(f"archive: {args.archive}")
    print(f"sha256 : {sha256(blob)}\n")

    with tarfile.open(args.archive, "r:*") as tf:
        members = read_members(tf)

    # Each archive inside it, opened one level down (US-60). Every section
    # below reports each apart, as one run's verdict, start and builds are
    # not another's.
    units, unreadable = [("", members)], {}
    for name in sorted(members):
        inner, why = open_inner(members[name])
        if why:
            unreadable[name] = why
        elif inner is not None:
            units.append((name, inner))
    opened = {prefix: len(unit) for prefix, unit in units if prefix}
    many = len(units) > 1

    # ---- 0. EACH MEMBER AGAINST THE SENDER'S OWN HASH (X7) ----------------
    # Before the verdict: a member changed after the export makes every
    # reading below a reading of something the sender did not write.
    print("=" * 68)
    print("INTEGRITY -- each member against the sender's SHA-256 (X7)")
    print("=" * 68)
    refused = False
    for prefix, unit in units:
        if many:
            print(unit_heading(prefix, unit))
        r, lines = check_sender_hashes(unit)
        print("\n".join(lines))
        refused = refused or r
    for name, why in sorted(unreadable.items()):
        print(f"  UNREADABLE: {name} opens as an archive and cannot be read "
              f"whole ({why}): it is named by its hash, and nothing in it is "
              f"checked or filed.")
    print()
    if refused:
        return 3

    # ---- 1. THE RUN'S OWN VERDICT, BEFORE ANYTHING ELSE -------------------
    print("=" * 68)
    print("RUN VERDICT -- what the bundle says about itself")
    print("=" * 68)
    oks = []
    for prefix, unit in units:
        if many:
            print(unit_heading(prefix, unit))
        oks.append(print_verdict(unit))
    ok = False if any(o is False for o in oks) else None

    # ---- 1b. THE PAIR: WAS IT THE NEWEST WHEN THE RUN BEGAN (D3) ---------
    print("=" * 68)
    print("PAIR -- was it the newest pair when the run began (D3)")
    print("=" * 68)
    for prefix, unit in units:
        if many:
            print(unit_heading(prefix, unit))
        print("\n".join(report_pair(unit, args.peer)))
    print()

    # ---- 1c. HOW EACH CYANRIP LOG ENDS ------------------------------------
    print("=" * 68)
    print("ENDINGS -- did every cyanrip log reach its signed footer")
    print("=" * 68)
    for prefix, unit in units:
        if many:
            print(unit_heading(prefix, unit))
        print("\n".join(report_endings(unit)[0]))
    print()

    if args.verdict_only:
        return 0 if ok is not False else 1

    if not args.into:
        print("no --into given; nothing filed")
        return 0 if ok is not False else 1

    # ---- 2. FILE, AND DERIVE WHAT WAS NOT FILED ---------------------------
    dest = pathlib.Path(args.into)
    try:
        rel = dest.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        rel = None
    if rel and evidence.run_folder(rel + "/x") and evidence.Store(ROOT).moved():
        print(f"REFUSED: {rel} is a run folder in this checkout, and HR-2 has "
              f"moved run evidence to the {evidence.BRANCH} branch. File into "
              f"a staging directory outside the checkout, write its README, "
              f"then run tools/evidence.py file STAGING --as "
              f"{evidence.run_folder(rel + '/x')} --push URL (PROTOCOL.md v9 "
              f"§17, point 10)")
        return 2
    # Every member of every archive by the name it is filed under: an opened
    # archive's members under that archive's own name, as a folder. Two
    # members with one such name would leave one in no list.
    flat, place, clash = {}, {}, set()
    for prefix, unit in units:
        for name, data in unit.items():
            full = f"{prefix}/{name}" if prefix else name
            if full in flat:
                clash.add(full)
            flat[full] = data
            place[full] = (prefix, name)

    # Every name is checked before the first write, so a refused bundle
    # leaves nothing behind. An opened archive's member must land under the
    # folder that archive is filed as, not merely under --into: its names
    # are the inner archive's, and climbing out of that folder is how one
    # would reach a file the delivered archive's own hashes vouch for.
    root = dest.resolve()
    outside = []
    for full in sorted(flat):
        prefix, name = place[full]
        home = (root / prefix).resolve() if prefix else root
        target = (home / name).resolve()
        if (target == home or not target.is_relative_to(home)
                or not target.is_relative_to(root)):
            outside.append(full)
    if outside:
        print("REFUSED: these member names resolve outside --into "
              f"({dest}); a filed name must land under it"
              + (", and an opened archive's under the folder it is filed as"
                 if any(place[f][0] for f in outside) else "")
              + ". Nothing is filed.")
        for full in outside:
            prefix, name = place[full]
            print(f"  {name!r}" + (f", inside {prefix}" if prefix else ""))
        return 3

    # And no two filed names on one path, nor one filed name where another
    # needs a folder: one would replace the other, or stop the filing half
    # written. A crafted archive beside one it holds is how they would meet.
    to_file = {n for n in flat
               if n not in opened and files_in_full(n, flat[n])}
    targets = {}
    for n in sorted(to_file):
        targets.setdefault((root / n).resolve(), []).append(n)
    for target, ns in targets.items():
        above = [p for p in target.parents if p in targets]
        if len(ns) > 1 or above:
            clash.update(ns)
            for p in above:
                clash.update(targets[p])
    if clash:
        print("REFUSED: these member names would be filed on one path, or "
              "one where another needs a folder, so one would replace the "
              "other. Nothing is filed.")
        for n in sorted(clash):
            print(f"  {n!r}")
        return 3

    filed, dropped = [], []
    # Hostnames are gathered across the whole bundle first: a manifest names
    # the machine, and every other file that mentions it is then redacted too.
    # So are drive serials: a record's GET CONFIGURATION reply reports one,
    # and a udev dump beside it names it as text (tools/redact.py).
    names = redact.local_names(args.names)
    hosts, serials = set(), set()
    for data in flat.values():
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        hosts |= redact.hostnames_in(text)
        serials |= redact.drive_serials_in(text)
    redacted = {}
    # -Y on EVERY signed cyanrip log filed, not only on the ones redaction
    # changed. Until 2026-10-13 it ran only where a path was replaced, so a
    # filing that replaced nothing in any log said nothing about whether any
    # log verified, and the reading ran -Y by hand. Checked on the delivered
    # bytes, which for an unredacted log are the filed bytes too.
    signatures = {}
    as_filed = {}
    for name, data in sorted(flat.items()):
        if name in to_file:
            out = dest / name
            out.parent.mkdir(parents=True, exist_ok=True)
            new, rep = redact.redact_bytes(data, hosts, names, serials)
            text = data.decode("utf-8", errors="replace")
            found = [(k, n, log) for k, n, log in cyanrip_logs.logs(text)
                     if SIGNED.search(log)]
            if found and not found[0][1]:
                signatures[name] = verify_original(args.cyanrip, name, data)
            elif found:
                # A sectioned file: each signed section's own bytes, as
                # cyanrip wrote them, since its signature covers those alone
                said = [verify_original(args.cyanrip, name, log.encode("utf-8"))
                        for _, _, log in found]
                ok = sum(s == "verifies" for s in said)
                other = sorted(set(s for s in said if s != "verifies"))
                signatures[name] = (f"{ok} of {len(found)} signed section(s) "
                                    f"verify" + (f"; {'; '.join(other)}"
                                                 if other else ""))
            if rep.changed():
                redacted[name] = (rep, signatures.get(name))
                if name in signatures:
                    # A signature covers the bytes cyanrip wrote, so a path
                    # replaced in a signed line breaks it, and the copy filed
                    # is not the copy verified above. Until 2026-12-19 this
                    # list said "filed" and checked only the delivered bytes:
                    # the run of 2026-12-18 filed 153 signed logs that verify
                    # as delivered and not as filed, because Platterpus
                    # 0.7.138 passes --stop-track-file under the home folder.
                    ntext = new.decode("utf-8", errors="replace")
                    nfound = [(k, i, log) for k, i, log in cyanrip_logs.logs(ntext)
                              if SIGNED.search(log)]
                    if nfound and not nfound[0][1]:
                        as_filed[name] = verify_original(args.cyanrip, name, new)
                    elif nfound:
                        said = [verify_original(args.cyanrip, name, log.encode("utf-8"))
                                for _, _, log in nfound]
                        ok_n = sum(x == "verifies" for x in said)
                        as_filed[name] = f"{ok_n} of {len(nfound)} signed section(s) verify"
            elif not rep.names_checked:
                redacted[name] = (rep, None)
            out.write_bytes(new)
            filed.append(name)
        else:
            dropped.append(name)

    print("=" * 68)
    print(f"FILED {len(filed)} / NOT FILED {len(dropped)}   (derived, not recalled)")
    print("=" * 68)
    # Made here too: an archive with nothing to file made no folder above,
    # and writing SHA256SUMS into one that is not there crashed (exit 1).
    dest.mkdir(parents=True, exist_ok=True)
    sums = dest / "SHA256SUMS"
    with sums.open("w") as fh:
        fh.write("# Filed here: each file's hash as filed. A file whose\n"
                 "# personal details were replaced (tools/redact.py) says so\n"
                 "# under it, with the bundle's hash of it, so the delivery\n"
                 "# still verifies against the archive below.\n")
        for n in filed:
            filed_bytes = (dest / n).read_bytes()
            fh.write(f"{sha256(filed_bytes)}  {n}\n")
            if n in redacted and redacted[n][0].changed():
                rep, verdict = redacted[n]
                fh.write(f"#   redacted: {rep.summary()}; the bundle's bytes "
                         f"were {sha256(flat[n])}\n")
                if verdict:
                    fh.write(f"#   -Y on the bundle's bytes, before redaction: "
                             f"{verdict}\n")
                if n in as_filed:
                    fh.write(f"#   -Y on the bytes filed here, after redaction: "
                             f"{as_filed[n]}\n")
            elif n in signatures:
                fh.write(f"#   -Y on the bundle's bytes: {signatures[n]}\n")
        fh.write("\n# NOT filed. This list is the SET DIFFERENCE between the\n"
                 "# archive's contents and what was written -- never a\n"
                 "# hand-written note, which is how two files carrying the\n"
                 "# run's own verdict were dropped from a filing whose own\n"
                 "# paragraph called the omissions 'a choice'.\n")
        for n in dropped:
            fh.write(f"{sha256(flat[n])}  (not filed) {n}\n")
            if n in opened:
                fh.write(f"#   an archive, opened: each of its {opened[n]} "
                         f"member(s) is filed or named under {n}/\n")
            elif n in unreadable:
                fh.write(f"#   opens as an archive and cannot be read whole "
                         f"({unreadable[n]}), so nothing in it is filed\n")
        fh.write(f"\n# The archive as delivered.\n{sha256(blob)}  (not filed) "
                 f"{os.path.basename(args.archive)}\n")
    print(f"  SHA256SUMS written: {len(filed)} filed + {len(dropped)} named-not-filed")

    print()
    print("=" * 68)
    print("PERSONAL DETAILS -- replaced in what was filed (tools/redact.py)")
    print("=" * 68)
    changed = {n: v for n, v in redacted.items() if v[0].changed()}
    for n, (rep, verdict) in sorted(changed.items()):
        print(f"  {n}: {rep.summary()}" + (f"; -Y before: {verdict}"
                                           if verdict else ""))
    if not changed:
        print("  nothing replaced in any filed file")
    if hosts:
        print(f"  {len(hosts)} hostname(s) found in the bundle and replaced "
              f"wherever they appear (not printed)")
    print(f"  {len(serials)} drive serial(s) found in the bundle's GET "
          f"CONFIGURATION replies and masked wherever they appear (not "
          f"printed)")
    if names is None:
        print(f"  THE OWNER'S NAME WAS NOT CHECKED: no list at "
              f"{args.names or os.environ.get(redact.NAMES_ENV) or redact.NAMES_FILE}."
              f" 'Not checked' is not 'not present'.")
    print()
    print("=" * 68)
    print("SIGNATURES -- -Y on every signed cyanrip log as the bundle "
          "delivered it, and on the copy filed where redaction changed it")
    print("=" * 68)
    for n, v in sorted(signatures.items()):
        print(f"  {v:12} {n}")
        if n in as_filed:
            print(f"  {'':12}   as filed, after redaction: {as_filed[n]}")
    good = sum(1 for v in signatures.values() if all_verify(v))
    print(f"  {good} of {len(signatures)} verify as delivered")
    bad = [n for n, v in signatures.items() if not all_verify(v)]
    if bad:
        print(f"\n  WARNING: {len(bad)} cyanrip log(s) did not verify with -Y, "
              f"or could not be checked: {', '.join(bad)}")
    broken = sorted(n for n, v in as_filed.items() if not all_verify(v))
    if as_filed:
        print(f"  {len(as_filed)} of them were changed by redaction; "
              f"{len(as_filed) - len(broken)} verify as filed and "
              f"{len(broken)} do not")
    if broken:
        print(f"\n  WARNING: {len(broken)} filed cyanrip log(s) do not verify "
              f"with -Y as filed, because redaction changed signed bytes: a "
              f"reader can verify them only against the bundle. Say so in "
              f"the README: {', '.join(broken)}")

    missing = [v for v in VERDICT_FILES
               if not any(os.path.basename(n) == v for n in filed)]
    if missing:
        print(f"\n  WARNING: verdict file(s) not filed: {', '.join(missing)}")
        print("  They carry the run's outcome. File them.")
    if rel is None:
        print(f"\n  Filed outside the checkout. Write its README there, then: "
              f"tools/evidence.py file {dest} --as docs/rig-NAME --push URL "
              f"(HR-2 10a), and land the manifest rows it adds before a lap "
              f"cites them (10b, 10c).")
    return 0 if ok is not False else 1


if __name__ == "__main__":
    sys.exit(main())
