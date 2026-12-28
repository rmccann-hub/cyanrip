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

"""The README's pictures, sample log, figures and links are true (the owner,
2026-12-28: "add images, charts, graphs, etc").

A front page is read by people who check nothing, so each thing it shows is
held to its source here: a picture to the generator that draws it, its words
to the numbers in it, the sample log to the log it was cut from, line by line
and with every cut marked, each figure in *Why trust it* to the reading that
measured it, and every link to a file or heading that exists. A link to
another site is not followed: that answers for the network, not for this page.
"""

import importlib.util
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
GENERATOR = ROOT / "tools" / "gen-readme-images.py"
SAMPLE = "tests/fixtures/evidence/rig-2026-12-27-178ed48/album/repeat-rip-2.log"
page = (ROOT / "README.md").read_text(encoding="utf-8")
prose = re.sub(r"```.*?```", "", page, flags=re.S)
failures = 0


def check(ok, good, bad):
    global failures
    print(f"ok   {good}" if ok else f"FAIL: {bad}")
    failures += not ok


# --- the pictures ----------------------------------------------------------
r = subprocess.run([sys.executable, str(GENERATOR), "--check"],
                   capture_output=True, text=True, encoding="utf-8")
print((r.stdout + r.stderr).rstrip())
check(r.returncode == 0, "docs/images/ is what the generator draws",
      "docs/images/ is not what tools/gen-readme-images.py draws")

spec = importlib.util.spec_from_file_location("images", GENERATOR)
images = importlib.util.module_from_spec(spec)
spec.loader.exec_module(images)
shown = re.findall(r"<picture>(.*?)</picture>", page, re.S)
check(len(shown) == len(images.PICTURES),
      f"{len(shown)} pictures shown, one for each the generator draws",
      f"{len(shown)} pictures shown, and {len(images.PICTURES)} drawn")
used = set(re.findall(r'"docs/images/([^"]+)"', page))
check(used == set(images.drawn()),
      f"the page names all {len(used)} files, light, dark and narrow",
      f"the page and docs/images/ differ: {sorted(used ^ set(images.drawn()))}")
words = {re.search(r'src="docs/images/(.*?)-light\.svg"', s)[1]:
         re.search(r'alt="(.*?)"', s, re.S)[1] for s in shown}
_, _, total, counts = images.reads()
share3, share5 = (images.percent(s) for s in images.reads()[:2])
needed = {
    "how-a-rip-works": [s for step in images.STEPS for s in (step[0],)]
    + ["The log records all of it"],
    "repeated-reads": [f"{crc} {n}" if n != counts[-1][1] else crc
                       for crc, n in counts]
    + [f"{total} reads", f"track 3, {share3}", f"track 5, {share5}"],
    "replaygain-memory": [f"{n} MiB" for n in images.measured(
        "README.md", r"peaked at (\d+) MiB resident at the defaults and "
                     r"(\d+) MiB with `-K`")],
}
for name, parts in needed.items():
    gone = [s for s in parts if s not in words.get(name, "")]
    check(parts and not gone, f"{name}: its alt text says what it shows",
          f"{name}: its alt text does not say {gone}")

# --- the sample log --------------------------------------------------------
source = (ROOT / SAMPLE).read_text(encoding="utf-8").splitlines()
block = re.search(r"```text\n(cyanrip .*?)\n```", page, re.S)
at, wrong, cut = 0, [], False
for line in block[1].splitlines() if block else []:
    if line == "...":
        cut = True
        continue
    try:
        found = source.index(line, at)
    except ValueError:
        wrong.append(f"not in the log, or out of order: {line!r}")
        break
    if (found > at) != cut:
        wrong.append(f"a cut {'not marked' if found > at else 'marked and not made'}"
                     f" before {line!r}")
    at, cut = found + 1, False
check(block and not wrong and at == len(source),
      f"the sample log is lines of {SAMPLE}, with every cut marked",
      f"the sample log is not {SAMPLE}'s: {wrong or 'its end is missing'}")

# --- the figures in words --------------------------------------------------
log = "\n".join(source)
minutes, seconds = re.search(r"^Total time:\s+(\d+):(\d+)", log, re.M).groups()
length = round(int(minutes) + int(seconds) / 60)
spent = [float(s) for s in re.findall(r"^    Elapsed:\s+([\d.]+) s", log, re.M)]
check(len(spent) == 14 and f"holds {length} minutes of audio, and took "
      f"{round(sum(spent) / 60)} minutes to read" in prose,
      f"a {length}-minute disc read in {round(sum(spent) / 60)} minutes, as its "
      f"log says",
      f"the page's reading time is not its log's: {length} minutes of audio, "
      f"{sum(spent) / 60:.1f} to read, {len(spent)} tracks")
for folder, theirs, ours in (
        ("rig-2026-12-27-178ed48", "All 199 logs verify with `-Y`",
         "All 199 logs of a 12-hour run on a drive pass `cyanrip -Y`"),
        ("rig-2026-12-27-178ed48", "12 h 2 min", "12-hour run"),
        ("rig-2026-12-27-178ed48", "**Every stop is signed.**",
         "Every rip stopped by a signal in that run left a complete log"),
        ("rig-2026-12-28-178ed48", "**Two reads were refused, 0.2 s apart**",
         "stopped it 0.2 s after the first refused read")):
    reading = (ROOT / "docs" / folder / "README.md").read_text(encoding="utf-8")
    check(theirs in reading and ours in prose,
          f"{ours!r} is what docs/{folder}/ says",
          f"docs/{folder}/ says {theirs!r}: {theirs in reading}; the page says "
          f"{ours!r}: {ours in prose}")

# --- the links -------------------------------------------------------------
heads = re.findall(r"^(?:#{1,6} (.+)|(\S.*)\n(?:=+|-{3,})$)", prose, re.M)
slugs = {re.sub(r"[^\w\- ]", "", re.sub(r"!?\[([^]]*)\]\([^)]*\)", r"\1", a or b)
                .lower()).strip().replace(" ", "-") for a, b in heads}
links = re.findall(r"\]\(([^)\s]+)\)", prose)
local = [u for u in links if not re.match(r"[a-z]+:", u)]
broken = [u for u in local if not (u[1:] in slugs if u.startswith("#")
                                   else (ROOT / u.split("#")[0]).exists())]
check(len(local) > 30 and not broken,
      f"{len(local)} links inside this repository all lead somewhere",
      f"of {len(local)} links inside this repository, these lead nowhere: "
      f"{broken}")

if failures:
    print(f"{failures} failure(s)")
    sys.exit(1)
print("all checks passed")
