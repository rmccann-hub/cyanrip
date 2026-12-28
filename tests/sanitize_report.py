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

"""The sanitizer sweep names each test that failed, and quotes what it said.

It printed the last 2,000 characters of meson's output, which is the tests that
ran last, so a failure among the first 146 of 165 left nothing to say which it
was (CI, 2026-12-28). A test log written here holds one test of each ending,
the failures in the middle."""

import importlib.util
import pathlib
import sys

spec = importlib.util.spec_from_file_location(
    "sanitize_run", pathlib.Path(__file__).resolve().parent.parent / "tools" / "sanitize-run.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

ENDS = (("basic", "exit status 0"), ("killed_rip", "exit status 1"), ("no_tool", "exit status 77"),
        ("hung", "killed by signal 15 SIGTERM"), ("crashed", "killed by signal 6 SIGABRT"),
        ("last", "exit status 0"))
log = "Log of Meson test suite run on 2026-12-28T19:04:41\n\n" + "\n".join(
    f"{'=' * 35} {i}/{len(ENDS)} {'=' * 36}\ntest:         cyanrip:images / {name}\n"
    f"start time:   19:04:41\nduration:     1.00s\nresult:       {end}\ncommand:      true\n"
    f"{'-' * 35} stdout {'-' * 35}\n" + "x" * 5000 + f"\nFAIL: what {name} said\n{'=' * 80}\n"
    for i, (name, end) in enumerate(ENDS, 1))
got = tool.failed_tests(log)
want = [(f"cyanrip:images / {n}", e) for n, e in ENDS if e not in ("exit status 0", "exit status 77")]
bad = []
if [g[:2] for g in got] != want:
    bad.append(f"named {[g[:2] for g in got]}, not {want}")
for name, _, said in got:
    if f"FAIL: what {name.split()[-1]} said" not in said or len(said) > 3000:
        bad.append(f"{name}: its own words are not there, or {len(said)} characters are")
if tool.failed_tests(""):
    bad.append("a failure is named in a log that holds none")
for b in bad:
    print("FAIL:", b)
print("the sweep names each test that failed" if not bad else f"{len(bad)} failure(s)")
sys.exit(bool(bad))
