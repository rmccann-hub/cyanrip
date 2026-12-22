#!/usr/bin/env python3
"""No lap or evidence committed from the owner's rule on carries a home path,
a hostname, or the owner's name.

The rule, 2026-10-12: "keep personal details out of anything newly committed
... Apply this to new evidence and laps, through the export or filing tools
rather than by hand ... History stays as it is." tests/redaction.py checks
the tools; this checks what was committed, because a lap is written by hand
and a bundle can be filed some other way.

WHAT IS NEW is derived, not listed: a file under the scope below that did not
exist before the commit adding THIS file. Everything older is history, and
the rule leaves it as it is. No cutoff SHA is written here, since a commit
cannot name itself; git answers it. Without that commit's parent -- a
tarball build, or a shallow clone cut at or after it, where the oldest commit
seems to add every file -- the check cannot tell new from old, and it says so
and skips (exit 77) rather than pass over files it did not judge.

SCOPE: our laps and standing status under docs/handshake/, and evidence
under docs/rig-*/ and docs/outside-reviews-*/. NOT docs/handshake/inbound/: those are Platterpus's sent
laps, filed byte-exact so their quoted hashes still verify, and editing one
is what the protocol forbids; their side keeps the rule for what they write.
A `HANDSHAKE-` line is a wire value and is skipped (tools/redact.py).

Hostnames are found as tools/redact.py finds them, in the file itself; a
list of the owner's would be the thing the rule forbids. The owner's name is
checked only from the local list outside the repository, and without one the
run says it was not checked.

A DRIVE'S SERIAL NUMBER joined the rule on the owner's word of 2026-12-21,
"Hide it from now on" (Platterpus's round 46 lap 10 S5), so it starts later:
what is filed after the commit that added SERIAL_FEATURE to tools/redact.py
is held to it, found by git's pickaxe, and what was filed before is history.
Before that commit is made, nothing committed was filed under it, and the
working tree's new files are what is being added. A file's own GET
CONFIGURATION replies name its serial (tools/redact.py), so no serial is
written here.

WITH --evidence it checks what HR-2 files straight to the evidence branch
(PROTOCOL.md v9 §17): every docs/evidence-manifest.tsv row with no default
commit, read through tools/evidence.py. Those files never pass through this
checkout, so the check on them runs where they are fetched, which is CI's
evidence job; elsewhere it says it could not run (77). Files moved there from
this branch were committed here first, and are history.
"""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import redact  # noqa: E402
import evidence  # noqa: E402

THIS = "tests/personal_details.py"


def git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                       text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def in_scope(path):
    p = pathlib.PurePosixPath(path)
    if p.parts[:2] == ("docs", "handshake"):
        return len(p.parts) == 3   # not inbound/ or any other subdirectory
    return len(p.parts) >= 3 and p.parts[0] == "docs" and \
        p.parts[1].startswith(evidence.OUR_FOLDERS)


SERIAL_RULE = "tools/redact.py"
SERIAL_MARK = f"SERIAL_FEATURE = 0x{redact.SERIAL_FEATURE:04x}"


def serial_rule_commit():
    """The commit that added SERIAL_MARK to tools/redact.py, or None when no
    commit here has added it: then nothing committed was filed under it."""
    log = git("log", "--format=%H", "-S", SERIAL_MARK, "--", SERIAL_RULE)
    commits = (log or "").split()
    return commits[-1] if commits else None


def manifest_paths_at(commit):
    """The paths docs/evidence-manifest.tsv named at `commit`, or None when
    that commit is not in this clone."""
    text = git("show", f"{commit}:docs/evidence-manifest.tsv")
    if text is None:
        return None
    return {line.split("\t", 1)[0] for line in text.splitlines()[1:] if line}


def check_evidence():
    store = evidence.Store(ROOT)
    rows = [r for r in store.rows.values() if not r.last_default]
    names = redact.local_names()
    rule = serial_rule_commit()
    if rule is None:
        under_serial = set()
        serial_note = ("no commit here adds the drive-serial rule yet, so no "
                       "file is held to it")
    else:
        before = manifest_paths_at(rule + "^")
        if before is None:
            print(f"SKIP: the parent of {rule[:12]}, which added the "
                  f"drive-serial rule, is not in this clone, so a file filed "
                  f"under it cannot be told from one filed before, and "
                  f"nothing was checked")
            return 77
        under_serial = {r.path for r in rows if r.path not in before}
        serial_note = (f"{len(under_serial)} filed since {rule[:12]} added "
                       f"the drive-serial rule, checked for a drive serial")
    problems = unfetched = 0
    every = store.read_many([r.path for r in rows])
    for r in rows:
        data = every[r.path]
        if data is None:
            unfetched += 1
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        found = redact.findings(text, names)
        if r.path in under_serial:
            found += redact.serial_findings(text)
        for line, kind in found:
            problems += 1
            print(f"FAIL: {r.path}:{line} (evidence {r.commit[:12]}): {kind}")
    print(f"{len(rows) - unfetched} of {len(rows)} file(s) filed straight to "
          f"evidence checked for home paths and hostnames; {serial_note}"
          + ("" if names is not None else
             "; THE OWNER'S NAME WAS NOT CHECKED (no local list at "
             f"${redact.NAMES_ENV} or {redact.NAMES_FILE})"))
    if problems:
        return 1
    if unfetched:
        return evidence.unprobed_or_fail(f"{unfetched} file(s) not fetched")
    return 0


def main():
    if "--evidence" in sys.argv[1:]:
        return check_evidence()
    if git("rev-parse", "--is-inside-work-tree") is None:
        print("SKIP: not a git checkout, so a new file cannot be told from an "
              "old one, and nothing was checked")
        return 77
    # Every path list is read with -z. Without it git quotes a path holding a
    # byte above 0x7f -- `full acceptance∶ angle‹bracket` -- and a quoted path
    # starts with `"`, fails in_scope(), and is skipped without a word: eight
    # files of the 2026-10-13 bundle went unchecked that way.
    added = (git("log", "--diff-filter=A", "--format=%H", "--", THIS) or "")
    added = added.split()
    if not added:
        # This file is not committed yet: everything committed is history,
        # and the working tree's new files are what is being added.
        before = set((git("ls-files", "-z") or "").split("\0"))
        candidates = set((git("ls-files", "-z", "--others", "--exclude-standard")
                          or "").split("\0")) | set(
            (git("diff", "-z", "--name-only", "--diff-filter=A", "HEAD")
             or "").split("\0"))
    else:
        tree = git("ls-tree", "-r", "-z", "--name-only", added[-1] + "^")
        if tree is None:
            print(f"SKIP: the parent of {added[-1][:12]}, which added {THIS}, "
                  f"is not in this clone, so a new file cannot be told from "
                  f"an old one, and nothing was checked")
            return 77
        before = set(tree.split("\0"))
        candidates = set((git("ls-files", "-z") or "").split("\0"))
    new = sorted(p for p in candidates
                 if p and p not in before and in_scope(p))
    rule = serial_rule_commit()
    if rule is None:
        # Not committed yet: the working tree's new files are what is added
        serial_new = set((git("ls-files", "-z", "--others", "--exclude-standard")
                          or "").split("\0")) | set(
            (git("diff", "-z", "--name-only", "--diff-filter=A", "HEAD")
             or "").split("\0"))
    else:
        tree = git("ls-tree", "-r", "-z", "--name-only", rule + "^")
        if tree is None:
            print(f"SKIP: the parent of {rule[:12]}, which added the "
                  f"drive-serial rule, is not in this clone, so a file added "
                  f"under it cannot be told from an older one, and nothing "
                  f"was checked")
            return 77
        serial_before = set(tree.split("\0"))
        serial_new = {p for p in new if p not in serial_before}

    names = redact.local_names()
    problems = 0
    for path in new:
        f = ROOT / path
        if not f.is_file():
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        found = redact.findings(text, names)
        if path in serial_new:
            found += redact.serial_findings(text)
        for line, kind in found:
            problems += 1
            print(f"FAIL: {path}:{line}: {kind}. Committed after the owner's "
                  f"rule; file it through tools/ingest-bundle.py, "
                  f"or write ~ / host in a lap")
    print(f"{len(new)} lap or evidence file(s) committed since the rule, "
          f"checked for home paths and hostnames, "
          f"{len([p for p in new if p in serial_new])} of them for a drive "
          f"serial too"
          + ("" if names is not None else
             "; THE OWNER'S NAME WAS NOT CHECKED (no local list at "
             f"${redact.NAMES_ENV} or {redact.NAMES_FILE})"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
