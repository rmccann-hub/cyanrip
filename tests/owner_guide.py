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

"""docs/OWNER-GUIDE.md installs the gather script it describes.

Our owner installs tools/platterpus-gather.sh by the guide's steps and checks
it with the sha256 the guide quotes (our owner's word of 2026-12-05, US-58).
An edit to the script that leaves the old hash in the guide would have the
owner's check print FAILED on the right script, so this fails first. It also
checks that the guide's download names the script's own path, and that the
script it describes is the one in this tree.
"""

import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
GUIDE = ROOT / "docs" / "OWNER-GUIDE.md"
SCRIPT = ROOT / "tools" / "platterpus-gather.sh"

failures = []
guide = GUIDE.read_text(encoding="utf-8")
want = hashlib.sha256(SCRIPT.read_bytes()).hexdigest()

checks = re.findall(r'echo "([0-9a-f]{64})  \$HOME/platterpus-gather\.sh" '
                    r'\| sha256sum -c', guide)
if len(checks) != 1:
    failures.append(f"the guide has {len(checks)} sha256 check line(s) for the "
                    f"script, not 1")
elif checks[0] != want:
    failures.append(f"the guide quotes sha256 {checks[0]}, and "
                    f"tools/platterpus-gather.sh is {want}: update the guide "
                    f"in the commit that changes the script")

urls = re.findall(r"https://raw\.githubusercontent\.com/rmccann-hub/cyanrip/"
                  r"([^/\s]+)/(\S+?) ", guide)
if len(urls) != 1:
    failures.append(f"the guide has {len(urls)} download URL(s), not 1")
elif urls[0] != ("platterpus-fork", "tools/platterpus-gather.sh"):
    failures.append(f"the guide downloads {urls[0][1]} from {urls[0][0]}, not "
                    f"tools/platterpus-gather.sh from platterpus-fork, the "
                    f"branch a consumer builds from")

if failures:
    for f in failures:
        print(f"FAIL: {f}")
    sys.exit(1)
print(f"docs/OWNER-GUIDE.md: its check matches tools/platterpus-gather.sh "
      f"({want[:16]}...), downloaded from platterpus-fork")
