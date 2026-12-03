#!/usr/bin/env python3
"""Read cyanrip's --help into its options: the one reader of its layout.

Since `.37` (our round 44 lap 3 S26) --help opens with a usage line and two
examples, puts each option's names on a line of their own and its description,
with any default, on the lines under it, wrapped to the terminal or to 80
columns, and ends by pointing at the README:

    Usage: cyanrip [options]
    ...
    Ripping options:
        --offset (-s):
            Drive read offset in samples (find it with -f; images need none)
        --retries (-r):
            Maximum number of retries for frames and repeated rips (default: 10)

The wrapping breaks only at a space, so the lines under an option joined with
one space are its description as the program holds it. Every tool that reads
--help for options reads it here, so the layout is known in one place.

    from cyanrip_help import options
    for section, long, short, words in options(helptext): ...
"""

import re

# An option's own line: four spaces, the long name, its letter if it has one,
# and a colon ending the line. Exactly four, so a wrapped description that
# begins with a flag is never read as one.
OPTION = re.compile(r"^ {4}(--[a-z0-9-]+)(?: \((-[A-Za-z0-9])\))?:$")
# A heading: unindented, ending in a colon
SECTION = re.compile(r"^(\S.*):$")
# A description's lines sit under their option, eight spaces in
WORDS = re.compile(r"^ {8}(\S.*)$")
# The headings over what is not an option
NOT_OPTIONS = {"Examples"}


def options(helptext):
    """[(section, "--long", "-x" or None, words)] in --help's order, `words`
    being the description and any `(default: ...)` after it.

    Raises ValueError on text this does not read as cyanrip's --help, so a
    caller never builds a table from a guess."""
    lines = helptext.splitlines()
    if not lines or not lines[0].startswith("Usage: cyanrip"):
        raise ValueError("--help did not open with cyanrip's usage line")
    out, section, cur = [], None, None
    for ln in lines[1:]:
        if not ln.strip():
            cur = None
            continue
        m = SECTION.match(ln)
        if m:
            section, cur = m.group(1), None
            continue
        m = OPTION.match(ln)
        if m and section is not None and section not in NOT_OPTIONS:
            cur = [section, m.group(1), m.group(2), []]
            out.append(cur)
            continue
        m = WORDS.match(ln)
        if m and cur is not None:
            cur[3].append(m.group(1))
    if len(out) < 20:
        raise ValueError(f"only {len(out)} options read from --help")
    for sec, long, _, words in out:
        if not words:
            raise ValueError(f"{long} has no description under it")
    return [(sec, long, short, " ".join(words)) for sec, long, short, words in out]
