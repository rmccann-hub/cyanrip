#!/usr/bin/env python3
"""Every subprocess.run(), check_output(), check_call() and call() in tools/
passes a timeout (US-52, our round 44 lap 3 S12).

Without one, a child that hangs, a git waiting on another process's lock or a
binary stuck on a device, hangs the tool with it, and a test that runs the
tool dies at meson's limit with nothing named. On 2026-11-26 the outside
audit counted 30 of 56 such calls in tools/ with none. Found by the AST, not
by a pattern, so a call split over lines counts, and the keyword must be
written at the call: a wrapper that forwards **kw passes its own `timeout=`,
so what reaches subprocess is read here, not guessed.

subprocess.Popen takes no timeout; its wait() or communicate() does. This
test does not read those, and says UNPROBED for each Popen it finds.
"""

import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FAMILY = {"run", "check_output", "check_call", "call"}

files = sorted((ROOT / "tools").glob("*.py"))
if len(files) < 30:
    print(f"FAIL: {len(files)} Python files in tools/, expected over 30; "
          "the glob has stopped matching")
    sys.exit(1)

calls, bad, popen = 0, [], []
for p in files:
    tree = ast.parse(p.read_text(encoding="utf-8"), str(p))
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name)
                and n.func.value.id == "subprocess"):
            continue
        where = f"{p.relative_to(ROOT)}:{n.lineno}"
        if n.func.attr == "Popen":
            popen.append(where)
        elif n.func.attr in FAMILY:
            calls += 1
            if not any(k.arg == "timeout" for k in n.keywords):
                bad.append(f"{where}: subprocess.{n.func.attr}() with no timeout")

# Silence equals silence: a walk that found no calls would pass everything.
# 57 were found on 2026-12-02.
if calls < 50:
    print(f"FAIL: {calls} subprocess calls found in tools/, expected over 50; "
          "the walk has stopped finding them")
    sys.exit(1)

for where in popen:
    print(f"UNPROBED: subprocess.Popen at {where}; its wait() or communicate() "
          "is not read here")
if bad:
    print("FAIL: each needs a timeout, with its reason beside it:")
    for b in bad:
        print(f"  {b}")
    sys.exit(1)
print(f"{calls} subprocess calls in {len(files)} files, each with a timeout")
