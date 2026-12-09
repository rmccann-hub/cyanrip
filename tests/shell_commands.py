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

"""The dependency map reads the programs a Bash script runs (US-67).

tools/gen-dependency-map.py found programs only in Python's subprocess calls,
so the gather script's tar, sha256sum, xdg-open and GNU date, which the docs
audit of 2026-12-05 named (finding 22), were in no map. It now reads each
tools/*.sh and tests/*.sh by Bash's grammar. This holds the reader to that
grammar on each construct the gather script uses and a few it does not, to
the four programs the audit named, and to refusing, with a reason, what it
cannot read, so a script it misreads stops the generator instead of
shrinking the map.
"""

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "gen_dependency_map", ROOT / "tools" / "gen-dependency-map.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)
if not hasattr(gen, "shell_programs"):
    print("FAIL: tools/gen-dependency-map.py reads no shell script")
    sys.exit(1)
fails = 0


def check(ok, msg):
    global fails
    if ok:
        print(f"ok   {msg}")
    else:
        print(f"FAIL: {msg}")
        fails += 1


def read(text):
    progs = set()
    gen._commands(text, 0, progs)
    return progs


# (script text, the programs it runs)
CASES = [
    ('[[ ! "$a" > "$b" ]] && [ -f "$c" ] || continue', set()),
    ("x=$((n + 1)); y=${name#prefix}; z=(-newer \"$m\")", set()),
    ("command -v opener >/dev/null 2>&1", set()),
    ("command runs-it arg", {"runs-it"}),
    ("trap 'rm -rf \"$work\"' EXIT; trap - EXIT", {"rm"}),
    ("find . \\( -name '*.txt' \\) -exec cp -p {} d/ \\; -exec sum {} +",
     {"find", "cp", "sum"}),
    ("a | b && c || d; e & f |& g", set("abcdefg")),
    ('echo "  $n: $(base -a "${arr[@]}" | joiner -sd \' \')" `tick`',
     {"base", "joiner", "tick"}),
    ("if k; then l; elif m; then n; else o; fi", set("klmno")),
    ("while IFS= read -r -d '' b; do q; done < <(r -print0)", {"q", "r"}),
    ("for s in one two; do u; done", {"u"}),
    ("fn() { v; }; fn", {"v"}),
    ("X=1 Y=2 w arg; (sub > out) \\\n  && cont", {"w", "sub", "cont"}),
    ("if (( ${#a[@]} )); then b; fi; for ((i=0; i<3; i++)); do c; done",
     {"b", "c"}),
    ("echo '#' # not-a-command\ndd 2>&1", {"dd"}),
    ("(opener \"$out\" >/dev/null 2>&1 &)", {"opener"}),
]
for text, want in CASES:
    try:
        got = read(text)
    except ValueError as e:
        got = f"refused: {e}"
    check(got == want, f"{text!r} runs {sorted(want)}: read "
                       f"{sorted(got) if isinstance(got, set) else got}")

# What the reader cannot follow is refused, never passed over
for text, why in (("case $x in a) b;; esac", "a `case`"),
                  ("cat <<EOF\nx\nEOF", "a here-document"),
                  ('"$cmd" arg', "an expansion or a path"),
                  ("./build.sh", "an expansion or a path"),
                  ("eval \"$x\"", "eval")):
    try:
        got = f"read as {sorted(read(text))}"
    except ValueError as e:
        got = str(e)
    check(why in got, f"{text!r} is refused ({why}): {got}")

gather = ROOT / "tools" / "platterpus-gather.sh"
progs = gen.shell_programs(gather)
named = {"tar", "sha256sum", "xdg-open", "date"}
check(named <= progs and "bash" in progs
      and not progs & (gen.BASH_BUILTINS | gen.BASH_KEYWORDS),
      f"the gather script runs the audit's four, under bash, and no builtin "
      f"is taken for a program: {sorted(progs)}")
check(all(gather.relative_to(ROOT).as_posix() in gen.programs().get(p, [])
          for p in progs),
      "the map's program list names the gather script beside each of them")

if fails:
    print(f"{fails} check(s) failed")
    sys.exit(1)
print("ok: a Bash script's programs are read by Bash's grammar, or refused")
