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

"""The three tools that write on a person's PC find Downloads where the desktop
has it, and each finds the same folder (US-86).

Both programs write to output-platterpus/ in Downloads, our owner's word of
2026-12-26. A desktop can call Downloads anything and keep it on another disk;
user-dirs.dirs says where. Platterpus reads it in user_dirs.py, and each row
here is a case of that function's own rules, so that our files land beside
theirs. The tools are single files our owner downloads one at a time, so each
carries its own reading, and this holds the three to one table.
"""

import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATHER = ROOT / "tools" / "platterpus-gather.sh"
fails = 0

# what user-dirs.dirs holds, and the folder, {h} being the home folder
ROWS = [
    (None, "{h}/Downloads"),
    ('XDG_DOWNLOAD_DIR="$HOME/Downloads"\n', "{h}/Downloads"),
    ('# a comment\nXDG_DESKTOP_DIR="$HOME/Schreibtisch"\nXDG_DOWNLOAD_DIR="$HOME/Mes fichiers/reçus/"\n',
     "{h}/Mes fichiers/reçus"),
    ('  XDG_DOWNLOAD_DIR = "/mnt/big disk/dl"\n', "/mnt/big disk/dl"),
    ('XDG_DOWNLOAD_DIR="$HOME//dl"\n', "{h}/dl"),
    ('XDG_DOWNLOAD_DIR="$HOME/"\n', "{h}/Downloads"),
    ('XDG_DOWNLOAD_DIR="$HOME"\n', "{h}/Downloads"),
    ('XDG_DOWNLOAD_DIR="/"\n', "{h}/Downloads"),
    ('XDG_DOWNLOAD_DIR="relative"\nXDG_DOWNLOAD_DIR="$HOME/second"\n', "{h}/second"),
    ('XDG_DOWNLOAD_DIR="$HOME/first"\nXDG_DOWNLOAD_DIR="$HOME/second"\n', "{h}/first"),
    ('XDG_DOWNLOAD_DIR="$HOME/$(touch run)"\n', "{h}/$(touch run)"),
    ('XDG_DOWNLOAD_DIR="$HOME/a file"\n', "{h}"),
    ('XDG_DOWNLOAD_DIR="$HOME/an unplugged disk"\n', "{h}"),
    ('XDG_DOWNLOAD_DIR=$HOME/bare\n', "{h}/Downloads"),
]


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "tools"))
    spec.loader.exec_module(module)
    return module.downloads_folder


def by_script(home, config):
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(config)}
    r = subprocess.run(["bash", str(GATHER), "--downloads-folder"], capture_output=True, text=True,
                       encoding="utf-8", timeout=30, env=env, cwd=home)
    return r.stdout.rstrip("\n") if r.returncode == 0 else f"exit {r.returncode}: {r.stderr}"


READERS = {f"{n}.py": load(n) for n in ("rig-check", "speed-state-test")}
READERS["platterpus-gather.sh"] = by_script
with tempfile.TemporaryDirectory(prefix="cyanrip-downloads-") as d:
    home, config = pathlib.Path(d) / "home", pathlib.Path(d) / "config"
    home.mkdir()
    config.mkdir()
    (home / "a file").write_text("", encoding="utf-8")
    (home / "an unplugged disk").symlink_to(home / "nowhere")
    for text, want in ROWS:
        (config / "user-dirs.dirs").unlink(missing_ok=True)
        if text is not None:
            (config / "user-dirs.dirs").write_text(text, encoding="utf-8")
        got = {n: str(f(home, config)) for n, f in READERS.items()}
        wrong = {n: g for n, g in got.items() if g != want.format(h=home)}
        if wrong:
            fails += 1
        print(f"{'FAIL' if wrong else 'ok  '} {text!r} is {want}" + (f", not {wrong}" if wrong else ""))
    if sorted(p.name for p in home.iterdir()) != ["a file", "an unplugged disk"]:
        fails += 1
        print("FAIL a reader wrote in the home folder, or ran what the file holds")
if fails:
    sys.exit(1)
print(f"ok: {len(ROWS)} cases, the same folder from all {len(READERS)} tools")
