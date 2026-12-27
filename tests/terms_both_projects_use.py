#!/usr/bin/env python3
"""ONE NAME PER THING: no living document of ours uses a word docs/TERMS.md retires.

Platterpus's round 44 lap 8 S16 asked both trees to call each thing by one
name, on our owner's words of 2026-12-04, "it should all align for
everything". Our round 45 lap 1 S12 accepted it and our docs went on saying
"test pin", "Full run" and "drive cap" for two more laps, because nothing read
them: our lap 5 S14 counted about 170. Our lap 5 S15 said this tree would hold
the list with a test, as Platterpus's tests/test_terms_both_projects_use.py
holds theirs. This is that test.

The glossary is the source. docs/TERMS.md's table names each thing once with
the words it retires; this parses that table, so a row added there is a rule
enforced here, and there is no second list to keep in step.

What it reads: every Markdown file and the man page that git tracks or would,
outside tests/, the records and the held files. Records keep what was written
when it was written: our sent laps and the ones we filed, the proposals a
round decided, docs/history/, the filed run folders, the reports to upstream,
the evidence manifest and the Changelog's released sections. Held files are
the four shared documents, which change only in a version both sides ship;
each entry must still need its hold. Inline code and
words in double quotes are quotes, and an identifier is not a word a reader
is told: the matcher needs a space between two words, and a source file name
is not a word.

Usage: terms_both_projects_use.py [root]   (default: the tree this file is in)
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import evidence  # noqa: E402
GLOSSARY = "docs/TERMS.md"
HEADING = "# Terms both projects use"

# Files kept as they are although they use a retired word: {path or folder/:
# why}. Each must still contain one (checked below), so an entry cannot outlive
# its reason.
HELD = {
    "docs/handshake/PROTOCOL.md":
        "shared with Platterpus; changes only in a version both sides ship",
    "docs/seam-rules.md":
        "shared with Platterpus; its v11 paragraph names the words v13 retired",
    "docs/OWNERSHIP.md":
        "shared with Platterpus; its §10 names the word v13 retired",
    "docs/handshake/draft-shared-v15/PROTOCOL.md":
        "v15 as drafted, v14's text but for its new parts; it goes when v15 lands",
    "docs/handshake/draft-shared-v15/seam-rules.md":
        "v13 as drafted, v12's text but for its new parts; it goes when v13 lands",
}

# Records: files that keep what was written when it was written.
RECORD_PREFIXES = ("docs/handshake/inbound/", "docs/handshake/PROPOSAL-",
                   "docs/handshake/PROTOCOL-v", "docs/history/", "docs/upstream/", "tests/")
LAP = re.compile(r"^docs/handshake/round-(\d+)-lap-(\d+)\.md$")
# The first lap of ours held to the list as it is written: the shared lap format
# asks it of both sides' (docs/handshake/draft-shared-v15/lap-format.md, section 4).
LAPS_FROM = (48, 5)
# A released section of the Changelog opens with its version's header line.
RELEASED = re.compile(r"^\S.*\+platterpus\.\d+ — \d{4}-\d{2}-\d{2}")

FENCE = re.compile(r"^[ \t]*```[^\n]*$", re.MULTILINE)
# Inline code, across one line break and never across a blank line. A span
# opened by two backticks holds single ones (SETTLED.md quotes a shell line in
# one), so it is blanked first: read as single spans, it shifted every pair
# after it, and file names inside code were read as words.
CODE_SPAN2 = re.compile(r"``(?:[^`\n]|`(?!`)|\n(?![ \t]*\n))*?``")
CODE_SPAN = re.compile(r"`(?:[^`\n]|\n(?![ \t]*\n))*`")
# Words in double quotes: someone's words, quoted as said.
QUOTED = re.compile(r"[\"“][^\"”\n]*[\"”]")


def phrase(words):
    """`words` as a whole phrase, any case, each word optionally plural; not
    inside a longer word or after a hyphen, and not before `.c`, so
    `read-speed cap` and `accurip.c` pass."""
    body = r"\s+".join(f"{re.escape(w)}(?:e?s)?" for w in words.split())
    return re.compile(rf"(?<![\w-]){body}(?!\w|\.c\b)", re.IGNORECASE)


def glossary():
    """[(term, [avoided words])] from docs/TERMS.md's table."""
    text = (ROOT / GLOSSARY).read_text(encoding="utf-8")
    if not text.startswith(HEADING):
        sys.exit(f"FAIL: {GLOSSARY} does not open with {HEADING!r}")
    rows = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("| **") or len(cells) != 3:
            continue
        rows.append((cells[0].strip("*"), re.findall(r"`([^`]+)`", cells[2])))
    return rows


def is_record(path):
    """A filed run folder is a record too; tools/evidence.py is the one place
    that knows which paths are run evidence (HR-2), so it is asked."""
    lap = LAP.match(path)
    if lap:
        return (int(lap[1]), int(lap[2])) < LAPS_FROM
    return path.startswith(RECORD_PREFIXES) or \
        path == "docs/evidence-manifest.tsv" or \
        evidence.run_folder(path) is not None


def held(path):
    return any(path == k or (k.endswith("/") and path.startswith(k)) for k in HELD)


def tracked():
    out = subprocess.run(["git", "ls-files", "--cached", "--others",
                          "--exclude-standard"], cwd=ROOT, capture_output=True,
                         encoding="utf-8", check=True)
    return sorted({p for p in out.stdout.splitlines()
                   if p.endswith((".md", ".1")) and (ROOT / p).is_file()})


def blank(match):
    """A span's characters as spaces, keeping its line breaks and its width,
    so a word found in what is left is at its place in the file."""
    return re.sub(r"[^\n]", " ", match.group(0))


def readable(path):
    """(line number, text) of each line a reader sees, quotes blanked."""
    text = (ROOT / path).read_text(encoding="utf-8")
    lines = text.split("\n")
    if path == "Changelog.md":
        for n, line in enumerate(lines):
            if RELEASED.match(line):
                text = "\n".join(lines[:n])
                break
    text = FENCE.sub(lambda m: " " * len(m.group(0)), text)
    text = CODE_SPAN2.sub(blank, text)
    text = CODE_SPAN.sub(blank, text)
    return [(n, QUOTED.sub(blank, line))
            for n, line in enumerate(text.split("\n"), 1)]


def main():
    failures = []
    rows = glossary()
    rules = [(phrase(a), a, term) for term, avoid in rows for a in avoid]

    # Floors: a parse that found no table, or no words, proves nothing.
    if len(rows) < 12 or len(rules) < 15:
        failures.append(f"{GLOSSARY}: parsed {len(rows)} terms and {len(rules)} "
                        f"retired words; the table was not read")
    for must in ("approved build", "build under test", "trial build",
                 "Full acceptance run", "read-speed cap", "AccurateRip"):
        if must not in {t for t, _ in rows}:
            failures.append(f"{GLOSSARY}: {must!r} is not a term")

    # The matcher's edges, so a loosened pattern cannot pass by finding nothing.
    for words, text, want in (
            ("build under review", "two builds under review", True),
            ("Full run", "the Full runs of 2026-11-30", True),
            ("test pin", "an agreed test pin", True),
            ("Accurip", "its Accurip line", True),
            ("Accurip", "accurip.c:312, track_accurip", False),
            ("speed cap", "the drive's read-speed cap", False),
            ("drive cap", "drivecap.txt", False)):
        if bool(phrase(words).search(text)) != want:
            failures.append(f"the matcher {'missed' if want else 'matched'} "
                            f"{words!r} in {text!r}")
    masked = CODE_SPAN.sub(" ", CODE_SPAN2.sub(" ", "the `HANDSHAKE-TEST-PIN` field, "
                                                  "our `test pin`, ``a `test pin` here``"))
    if phrase("test pin").search(masked):
        failures.append("inline code is not masked")

    paths = tracked()
    read, offences = 0, []
    for path in paths:
        if is_record(path) or held(path):
            continue
        read += 1
        for n, text in readable(path):
            for pattern, avoid, term in rules:
                for m in pattern.finditer(text):
                    offences.append(f"{path}:{n}: {m.group(0)!r} (say {term!r}, "
                                    f"not {avoid!r})")
    # 28 living files on 2026-12-09, when this was written; a sweep that read
    # far fewer lost its file list, not its offences.
    if read < 25:
        failures.append(f"read only {read} files; the sweep found too few")
    failures += offences

    # Each held entry must still need its hold.
    for key, why in HELD.items():
        mine = [p for p in paths if p == key or (key.endswith("/") and p.startswith(key))]
        if not mine:
            failures.append(f"HELD {key}: nothing there; drop the entry")
            continue
        if not any(pat.search(t) for p in mine for _, t in readable(p)
                   for pat, _, _ in rules):
            failures.append(f"HELD {key} no longer uses a retired word: drop it ({why})")

    for f in failures:
        print(f"FAIL: {f}")
    if failures:
        print(f"{len(offences)} retired word(s) in {read} living file(s); "
              f"{GLOSSARY} names the word to use for each")
        sys.exit(1)
    print(f"ok: {len(rows)} terms, {len(rules)} retired words, none in {read} "
          f"living files; {len(HELD)} held, each still needing its hold")


if __name__ == "__main__":
    main()
