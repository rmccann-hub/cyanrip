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

"""Where each cyanrip log starts and ends inside a file: the one reader
tools/ingest-bundle.py and tools/read-run.py share.

A file is one cyanrip log when its first line is the banner. Platterpus also
keeps logs as SECTIONS of one file: each `<album>.platterpus-verified-read.txt`
holds one chase re-read a section, a `=== ... ===` header, its argv and exit
status, then the whole log from its banner to its `Log FUN512:` line. Until
2026-12-16 both tools took a file whose first line is not the banner for no
log at all, so the 105 chase re-reads of 2026-12-14, filed whole and signed in
eight such files, were reported as not in the bundle: dumbass us said so in
our round 46 lap 1 S16, and Platterpus's lap 2 S12 showed they were there.

Found by structure, not by the header's words: a file whose first line is a
`=== ... ===` header is sectioned, each such line opens a section, and a
section holding a banner holds a log. The log runs from the banner, since
what comes before it is the caller's, to the end of its section; a signed log
ends at its signature line, the bytes --verify-log checks, and anything after
it in its section is dropped. A file of neither shape holds no log.
"""

import re

BANNER = re.compile(r"^cyanrip \S+ \(")
SECTION = re.compile(r"^=== .* ===$")
SIGNATURE = re.compile(r"^Log FUN512: \S+$")


def logs(text):
    """[(section, sections, log)] for each cyanrip log in `text`: one, with
    section and sections 0, when its first line is the banner; one per
    section holding a banner, counting from 1 of the file's sections, when
    its first line is a section header; none otherwise."""
    lines = text.splitlines(keepends=True)
    if not lines:
        return []
    if BANNER.match(lines[0]):
        return [(0, 0, text)]
    if not SECTION.match(lines[0].rstrip("\r\n")):
        return []
    starts = [i for i, ln in enumerate(lines) if SECTION.match(ln.rstrip("\r\n"))]
    out = []
    for k, s in enumerate(starts):
        body = lines[s + 1:starts[k + 1] if k + 1 < len(starts) else len(lines)]
        b = next((i for i, ln in enumerate(body) if BANNER.match(ln)), None)
        if b is None:
            continue
        log = body[b:]
        sig = next((i for i, ln in enumerate(log)
                    if SIGNATURE.match(ln.rstrip("\r\n"))), None)
        if sig is not None:
            log = log[:sig + 1]
        out.append((k + 1, len(starts), "".join(log)))
    return out
