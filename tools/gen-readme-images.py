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

"""Draw the README's pictures into docs/images/, as SVG.

    tools/gen-readme-images.py            # write them
    tools/gen-readme-images.py --check    # 1 if a committed one is stale

EVERY NUMBER DRAWN IS READ FROM THE TEXT THAT MEASURED IT, never typed here:
the reads of tracks 3 and 5 from a rig session's reading, the memory from the
README's own sentence under *ReplayGain*. A sentence that no longer matches
its pattern stops this with the file's name, so a chart cannot outlive its
measurement or disagree with it.

Each picture has a light and a dark version, because GitHub picks one to
match the reader's theme, and a wide one has a narrow version for a phone,
where its smallest words would otherwise be too small to read. Each is drawn
on its own background, so the wrong one is still legible.
"""

import pathlib
import re
import sys
import textwrap
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"
READING = "docs/rig-2026-12-27-178ed48/README.md"

# Words, lines and backgrounds; `mark` is the data, `rest` what it is compared
# with. Text is never drawn in either: a value sits beside its mark in `text`.
THEMES = {
    "light": {"surface": "#ffffff", "raised": "#f4f5f7", "text": "#1a1a1a",
              "muted": "#55595f", "edge": "#d4d6db", "line": "#767b84",
              "mark": "#257de0", "rest": "#8b9099", "on": "#ffffff"},
    "dark": {"surface": "#1e1e20", "raised": "#2b2b2e", "text": "#e8e8ea",
             "muted": "#b1b4ba", "edge": "#4a4a50", "line": "#8b8f97",
             "mark": "#338ced", "rest": "#7d828b", "on": "#ffffff"},
}
SANS = "'Segoe UI', system-ui, sans-serif"
MONO = "ui-monospace, Consolas, 'DejaVu Sans Mono', monospace"


def measured(path, pattern):
    """The groups of `pattern`, which must match `path` exactly once."""
    text = (ROOT / path).read_text(encoding="utf-8")
    found = re.findall(pattern, text)
    if len(found) != 1:
        sys.exit(f"gen-readme-images: {path} matches {pattern!r} "
                 f"{len(found)} times, not once: the sentence a picture's "
                 f"numbers come from has changed")
    return found[0]


def wrap(words, most):
    return textwrap.wrap(words, most, break_on_hyphens=False)


class Picture:
    def __init__(self, width, height, theme, title):
        self.w, self.h, self.c, self.title = width, height, THEMES[theme], title
        self.body = []

    def add(self, markup):
        self.body.append("  " + markup)

    def text(self, x, y, words, size=14, color="text", weight=400,
             anchor="start", font=None):
        family = f' font-family="{MONO}"' if font == "mono" else ""
        bold = f' font-weight="{weight}"' if weight != 400 else ""
        side = f' text-anchor="{anchor}"' if anchor != "start" else ""
        self.add(f'<text x="{x:g}" y="{y:g}" font-size="{size}"{bold}{side}'
                 f'{family} fill="{self.c[color]}">{escape(words)}</text>')

    def lines(self, x, y, words, size=14, step=19, **kw):
        for i, line in enumerate(words):
            self.text(x, y + i * step, line, size, **kw)
        return y + len(words) * step

    def box(self, x, y, w, h, fill="raised", edge="edge", r=10):
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
                 f'rx="{r}" fill="{self.c[fill]}" stroke="{self.c[edge]}"/>')

    def arrow(self, x1, y1, x2, y2):
        """A straight line with a head, along one axis."""
        dx, dy = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
        a = f"{x2 - 7 * dx - 4 * dy:g},{y2 - 7 * dy - 4 * dx:g}"
        b = f"{x2 - 7 * dx + 4 * dy:g},{y2 - 7 * dy + 4 * dx:g}"
        self.add(f'<path d="M{x1:g},{y1:g} L{x2 - 6 * dx:g},{y2 - 6 * dy:g}" '
                 f'stroke="{self.c["line"]}" stroke-width="1.5" fill="none"/>')
        self.add(f'<path d="M{x2:g},{y2:g} L{a} L{b} Z" '
                 f'fill="{self.c["line"]}"/>')

    def number(self, x, y, n):
        self.add(f'<circle cx="{x:g}" cy="{y:g}" r="12" '
                 f'fill="{self.c["mark"]}"/>')
        self.text(x, y + 5, str(n), 14, "on", 600, "middle")

    def disc(self, x, y, r):
        for radius, fill in ((r, "raised"), (r * 0.36, "surface")):
            self.add(f'<circle cx="{x:g}" cy="{y:g}" r="{radius:g}" '
                     f'fill="{self.c[fill]}" stroke="{self.c["line"]}" '
                     f'stroke-width="1.5"/>')
        for share in (0.5, 0.64, 0.78, 0.9):
            self.add(f'<circle cx="{x:g}" cy="{y:g}" r="{r * share:g}" '
                     f'fill="none" stroke="{self.c["edge"]}"/>')
        q = r * 0.71
        self.add(f'<path d="M{x:g},{y - q:g} A{q:g},{q:g} 0 0 1 '
                 f'{x + q:g},{y:g}" fill="none" stroke="{self.c["mark"]}" '
                 f'stroke-width="3" stroke-linecap="round"/>')
        self.add(f'<circle cx="{x:g}" cy="{y:g}" r="{r * 0.12:g}" '
                 f'fill="{self.c["edge"]}"/>')

    def bar(self, x, y, w, h, color):
        """A bar from the left, square at its base, round at its end."""
        r = min(4, w / 2, h / 2)
        self.add(f'<path d="M{x:g},{y:g} h{w - r:g} a{r:g},{r:g} 0 0 1 {r:g},'
                 f'{r:g} v{h - 2 * r:g} a{r:g},{r:g} 0 0 1 -{r:g},{r:g} '
                 f'h-{w - r:g} Z" fill="{self.c[color]}"/>')

    def column(self, x, base, w, h, color):
        """A bar from the bottom, square at its base, round at its top."""
        r = min(4, w / 2, h / 2)
        self.add(f'<path d="M{x:g},{base:g} v-{h - r:g} a{r:g},{r:g} 0 0 1 '
                 f'{r:g},-{r:g} h{w - 2 * r:g} a{r:g},{r:g} 0 0 1 {r:g},{r:g} '
                 f'v{h - r:g} Z" fill="{self.c[color]}"/>')

    def rule(self, x1, y1, x2, y2):
        self.add(f'<path d="M{x1:g},{y1:g} L{x2:g},{y2:g}" '
                 f'stroke="{self.c["edge"]}" fill="none"/>')

    def svg(self):
        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" '
            f'height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" '
            f'font-family="{SANS}">',
            "  <!-- Drawn by tools/gen-readme-images.py: change that, "
            "not this. -->",
            f"  <title>{escape(self.title)}</title>",
            f'  <rect x="0.5" y="0.5" width="{self.w - 1}" '
            f'height="{self.h - 1}" rx="12" fill="{self.c["surface"]}" '
            f'stroke="{self.c["edge"]}"/>',
            *self.body, "</svg>", ""])


# --- how a rip works -------------------------------------------------------

STEPS = (
    ("Read",
     "cd-paranoia overlaps its reads, and re-reads what does not match.",
     "Your drive's offset is corrected, and pregaps are found."),
    ("Check",
     "Each track's checksum is compared with other people's rips, "
     "through AccurateRip.",
     "-Z N reads a track until its checksum has repeated N times."),
    ("Write",
     "FLAC, Opus, MP3 and more, several at once from one read.",
     "MusicBrainz tags, cover art, ReplayGain and a CUE sheet."),
)
RECORD = ("The drive, its offset and the build", "Every track's checksums",
          "What was read again", "Errors, stalls and early stops")

def how_a_rip_works(theme, narrow):
    title = ("How a rip works: read the disc, check each track, write the "
             "files, and record all of it in a log")
    if narrow:
        p = Picture(360, 796, theme, title)
        p.disc(66, 66, 42)
        p.text(124, 60, "An audio CD", 17, weight=600)
        p.text(124, 82, "or an image of one", 14, "muted")
        y = 142
        for n, (name, first, second) in enumerate(STEPS, 1):
            p.arrow(180, y - 26, 180, y - 4)
            p.box(16, y, 328, 134)
            p.number(40, y + 26, n)
            p.text(62, y + 32, name, 17, weight=600)
            words = wrap(first, 41) + wrap(second, 41)
            if len(words) > 4:
                sys.exit(f"gen-readme-images: {name}: {len(words)} lines on a "
                         f"phone, and its box holds 4")
            p.lines(32, y + 60, words)
            y += 164
        p.arrow(180, y - 26, 180, y - 4)
        p.box(16, y, 328, 146, "surface", "mark")
        p.text(32, y + 30, "The log records all of it", 17, weight=600)
        for i, words in enumerate(RECORD):
            p.add(f'<circle cx="37" cy="{y + 53 + i * 23}" r="3" '
                  f'fill="{p.c["mark"]}"/>')
            p.text(50, y + 58 + i * 23, words)
        return p
    p = Picture(880, 372, theme, title)
    p.disc(90, 116, 58)
    p.text(90, 202, "An audio CD", 16, weight=600, anchor="middle")
    p.text(90, 222, "or an image of one", 13, "muted", anchor="middle")
    for n, (name, first, second) in enumerate(STEPS, 1):
        x = 196 + (n - 1) * 228
        p.arrow(x - 22 if n > 1 else 156, 116, x - 3, 116)
        p.box(x, 24, 204, 206)
        p.number(x + 26, 52, n)
        p.text(x + 48, 58, name, 17, weight=600)
        y = p.lines(x + 14, 90, wrap(first, 24))
        if p.lines(x + 14, y + 10, wrap(second, 25)) > 248:
            sys.exit(f"gen-readme-images: {name}: its words overflow its box")
        p.arrow(x + 102, 230, x + 102, 260)
    p.box(24, 264, 832, 84, "surface", "mark")
    p.text(44, 297, "The log", 17, weight=600)
    p.text(44, 319, "records all of it", 14, "muted")
    for i, words in enumerate(RECORD):
        x, y = (206, 498)[i % 2], (297, 323)[i // 2]
        p.add(f'<circle cx="{x}" cy="{y - 5}" r="3" fill="{p.c["mark"]}"/>')
        p.text(x + 13, y, words)
    return p


# --- reads that agree, and are wrong ---------------------------------------

def reads():
    right3, all3 = map(int, measured(
        READING, r"track 3 reads `[0-9A-F]{8}`, which AccurateRip matches, "
                 r"in (\d+) of (\d+) reads"))
    match, right5, all5 = measured(
        READING, r"Track 5 reads `([0-9A-F]{8})`, the match, in "
                 r"\*\*(\d+) of (\d+)\*\*")
    others = measured(
        READING, r"the others are `([0-9A-F]{8})` (\d+) times, "
                 r"`([0-9A-F]{8})` (\d+), `([0-9A-F]{8})` (twice) and "
                 r"`([0-9A-F]{8})` (once)")
    measured(READING, r"Every other track agrees in every read")
    spoken = {"once": 1, "twice": 2}
    counts = [(others[i], spoken.get(others[i + 1]) or int(others[i + 1]))
              for i in range(0, len(others), 2)]
    if sum(n for _, n in counts) + int(right5) != int(all5):
        sys.exit(f"gen-readme-images: {READING}: track 5's reads do not add "
                 f"up to {all5}")
    return (100 * right3 / all3, 100 * int(right5) / int(all5), int(all5),
            counts + [(match, int(right5))])


def percent(share):
    return f"{share:.0f}%" if share >= 1 else f"{share:.1f}%"


def tracks_panel(p, x, y, w, h):
    share3, share5, _, _ = reads()
    base, left = y + h, x + 42
    for tick in (0, 50, 100):
        ty = base - h * tick / 100
        p.rule(left, ty, x + w, ty)
        p.text(left - 8, ty + 4, f"{tick}%", 12, "muted", anchor="end")
    slot = (x + w - left) / 14
    for track in range(1, 15):
        share = {3: share3, 5: share5}.get(track, 100)
        cx = left + slot * (track - 0.5)
        wide = slot * 0.45
        p.column(cx - wide / 2, base, wide, max(h * share / 100, 1.5), "mark")
        p.text(cx, base + 17, str(track), 12, "muted", anchor="middle")
        if share < 100:
            p.text(cx, base - h * share / 100 - 7, percent(share),
                   13 if slot > 24 else 11,
                   weight=600, anchor="middle")
    p.text((left + x + w) / 2, base + 36, "Track", 12, "muted",
           anchor="middle")


def checksums_panel(p, x, y, w):
    _, _, _, counts = reads()
    left = x + 78
    most = max(n for _, n in counts)
    for i, (crc, n) in enumerate(counts):
        right = i == len(counts) - 1
        ty = y + i * 32
        long = max((w - 78 - 36) * n / most, 2)
        p.text(left - 10, ty + 14, crc, 13, "text", 600 if right else 400,
               "end", "mono")
        p.bar(left, ty, long, 20, "mark" if right else "rest")
        p.text(left + long + 8, ty + 15, str(n), 13, weight=600)
        if right:
            p.text(left + long + 24, ty + 15, "the one AccurateRip matches",
                   13)


def repeated_reads(theme, narrow):
    share3, share5, total, _ = reads()
    title = ("Agreeing reads can still be wrong: one disc, one drive, "
             f"track 5 read {total} times")
    tracks = "Reads that match AccurateRip, by track"
    sums = f"Track 5's {total} reads, by the checksum they gave"
    if narrow:
        p = Picture(360, 610, theme, title)
        p.lines(16, 34, ("Agreeing reads can still", "be wrong"), 20, 25,
                weight=600)
        p.text(16, 82, "One disc, one drive, 14 tracks", 14, "muted")
        p.text(16, 118, tracks, 14, weight=600)
        tracks_panel(p, 10, 146, 334, 150)
        p.lines(16, 372, (f"Track 5's {total} reads, by the", "checksum they gave"),
                14, 19, weight=600)
        checksums_panel(p, 16, 408, 328)
        p.text(16, 592, "cyanrip .40 and .41, 2026-12-27", 12, "muted")
        return p
    p = Picture(880, 338, theme, title)
    p.text(24, 40, "Agreeing reads can still be wrong", 20, weight=600)
    p.text(24, 62, "One disc, one drive, 14 tracks. cyanrip .40 and .41, "
           "2026-12-27.", 14, "muted")
    p.text(24, 100, tracks, 14, weight=600)
    tracks_panel(p, 18, 128, 404, 156)
    p.text(468, 100, sums, 14, weight=600)
    checksums_panel(p, 468, 126, 388)
    return p


# --- what ReplayGain costs in memory ---------------------------------------

def replaygain_memory(theme, _):
    default, without = map(int, measured(
        "README.md", r"peaked at (\d+) MiB resident at the defaults and "
                     r"(\d+) MiB with `-K`"))
    p = Picture(480, 172, theme, "Peak memory for a 74-minute disc image to "
                f"FLAC: {default} MiB at the defaults, {without} MiB with -K")
    p.text(20, 34, "-K keeps memory low", 18, weight=600)
    p.text(20, 55, "Peak memory, a 74-minute disc image to FLAC", 14, "muted")
    for i, (name, mib) in enumerate((("Defaults", default),
                                     ("With -K", without))):
        y = 78 + i * 48
        long = 270 * mib / default
        p.text(20, y + 16, name, 14)
        p.bar(98, y, long, 24, "rest" if i == 0 else "mark")
        p.text(98 + long + 10, y + 17, f"{mib} MiB", 14, weight=600)
    return p


PICTURES = {"how-a-rip-works": (how_a_rip_works, ("", "-narrow")),
            "repeated-reads": (repeated_reads, ("", "-narrow")),
            "replaygain-memory": (replaygain_memory, ("",))}


def drawn():
    return {f"{name}{size}-{theme}.svg": draw(theme, size == "-narrow").svg()
            for name, (draw, sizes) in PICTURES.items()
            for size in sizes for theme in THEMES}


def main(argv):
    if argv not in ([], ["--check"]):
        sys.exit("usage: gen-readme-images.py [--check]")
    pictures = drawn()
    if not argv:
        OUT.mkdir(parents=True, exist_ok=True)
        for name, svg in pictures.items():
            (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
        print(f"{len(pictures)} pictures written to docs/images/")
        return 0
    held = {f.name for f in OUT.glob("*")}
    stale = sorted(
        [f"{n} is missing" for n in pictures.keys() - held]
        + [f"{n} is drawn by nothing" for n in held - pictures.keys()]
        + [f"{n} is stale" for n in pictures.keys() & held
           if (OUT / n).read_text(encoding="utf-8") != pictures[n]])
    for line in stale:
        print(f"FAIL: docs/images/{line}; run tools/gen-readme-images.py")
    if not stale:
        print(f"ok   {len(pictures)} pictures are what their sources give")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
