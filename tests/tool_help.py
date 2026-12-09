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

"""A tool's --help describes every subcommand and option, and only prints.

US-66, from the docs audit of 2026-12-05, finding 21: tools/evidence.py's
--help listed its subcommands' names and described none of them, nor any
option, and tools/check-settled.py read no option but --timing-from, so its
--help ran every row of docs/SETTLED.md, about a minute. Each tool here
builds its command line in a parser() this test walks for an argument with
no description, and is then asked for --help as a user asks, which must
exit 0 at once, print each subcommand with its words, and run nothing.
"""

import argparse
import importlib.util
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "tools" / "evidence.py"
SETTLED = ROOT / "tools" / "check-settled.py"
fails = 0


def check(ok, msg):
    global fails
    if ok:
        print(f"ok   {msg}")
    else:
        print(f"FAIL: {msg}")
        fails += 1


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def subcommands(ap):
    """{name: its help} for each subcommand of ap, or {} if it has none."""
    for a in ap._actions:
        if isinstance(a, argparse._SubParsersAction):
            helps = {c.dest: c.help for c in a._choices_actions}
            return {name: helps.get(name) for name in a.choices}
    return {}


def undescribed(ap, prefix):
    """Each argument of ap, and of each of its subcommands, with no help."""
    missing = []
    for a in ap._actions:
        if isinstance(a, argparse._SubParsersAction):
            helps = subcommands(ap)
            for name, sub in a.choices.items():
                if not helps[name]:
                    missing.append(f"{prefix} {name}")
                missing += undescribed(sub, f"{prefix} {name}")
        elif not a.help or a.help == argparse.SUPPRESS:
            missing.append(f"{prefix} {'/'.join(a.option_strings) or a.dest}")
    return missing


def ask(tool, *args, timeout=60):
    """(exit status, stdout, stderr); the status is None if it ran past
    timeout, as check-settled's --help did, running every row."""
    try:
        r = subprocess.run([sys.executable, str(tool), *args],
                           capture_output=True, text=True, encoding="utf-8",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "", f"still running after {timeout} s"
    return r.returncode, r.stdout, r.stderr


def flat(text):
    return " ".join(text.split())


# --- tools/evidence.py. Its subcommands are those its docstring's usage
# block names: the parser is read against that, not against a count here.
ev = load("evidence_help", EVIDENCE)
names = list(dict.fromkeys(re.findall(r"^    tools/evidence\.py ([\w-]+)",
                                      ev.__doc__, re.M)))
rc, out, err = ask(EVIDENCE, "--help")
# argparse lists a subcommand on a line of its own, four spaces in, only
# when it has a description; before US-66 it listed them all in one {...}
listed = [n for n in names if re.search(rf"^    {re.escape(n)}(\s|$)", out,
                                        re.M)]
check(len(names) >= 9 and rc == 0 and not err and listed == names,
      f"evidence.py --help exits 0 and lists each of the {len(names)} "
      f"subcommands its docstring names with a description: "
      f"{len(listed)} listed, exit {rc}")
ap = ev.parser() if hasattr(ev, "parser") else None
check(ap is not None, "tools/evidence.py builds its command line in parser()")
if ap is not None:
    subs = subcommands(ap)
    missing = undescribed(ap, "evidence.py")
    check(sorted(subs) == sorted(names) and not missing,
          f"its parser has those subcommands, each described, and every "
          f"option is described; undescribed: {missing or 'none'}")
    # Each subcommand's name, then the first four words of its help: the
    # output's whitespace is flattened, as argparse wraps a help onto lines
    shown = [n for n, h in subs.items()
             if h and f"{n} {' '.join(h.split()[:4])}" in flat(out)]
    check(shown == list(subs),
          f"--help prints each description: {len(shown)} of {len(subs)}")
rc, out, err = ask(EVIDENCE, "file", "--help")
usage = flat(out.split("\n\n")[0])
check(rc == 0 and "--push URL" in usage and "[--push URL]" not in usage
      and "nothing is filed" in flat(out),
      f"file --help shows --push as required and says why: {usage}")

# --- tools/check-settled.py. A run prints the count line and TIMING:, so
# either in the output means --help ran rows.
RAN = ("runnable check(s)", "TIMING:")
cs = load("check_settled_help", SETTLED)
rc, out, err = ask(SETTLED, "--help")
check(rc == 0 and out.startswith("usage: check-settled.py")
      and "--timing-from TESTLOG" in out and not any(r in out for r in RAN),
      f"check-settled.py --help prints its usage and exits 0, running no "
      f"row: exit {rc}, {len(out.splitlines())} line(s) {err.strip()}")
rc, out, err = ask(SETTLED, "--no-such-option")
check(rc == 2 and "unrecognized arguments: --no-such-option" in err
      and not any(r in out for r in RAN),
      f"an option it does not know is refused, exit 2, running no row: "
      f"exit {rc} {err.strip()[-60:]}")
ap = cs.parser() if hasattr(cs, "parser") else None
check(ap is not None and not undescribed(ap, "check-settled.py"),
      f"its parser describes every option: undescribed "
      f"{undescribed(ap, 'check-settled.py') if ap else 'all, no parser()'}")

if fails:
    print(f"{fails} check(s) failed")
    sys.exit(1)
print("ok: each tool describes its arguments, and --help only prints")
