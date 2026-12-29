#!/usr/bin/env python3
"""tools/lap-form.py holds a lap to the shared lap format, and to all of it.

The format's own tables are the test's source: a lap is built from them that the
tool must pass, and then broken in one place at a time, each of which it must
refuse by name. The statement tables of the format are compared with the ones
tools/lap-statements.py checks by, so the text both sides read and the code that
refuses cannot part. Every lap of ours from FROM on is then held to it.
"""

import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
# The first lap of ours written to the format. Sent laps are never edited.
FROM = (48, 5)
fails = 0


def check(ok, msg):
    global fails
    print(("ok   " if ok else "FAIL: ") + msg)
    fails += not ok


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FORM, LANG = load("lap-form"), load("lap-statements")
# A draft of its next version is in a folder of its own and holds no lap yet.
places = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").rglob("lap-format.md")
                if not re.fullmatch(r"draft-shared-v\d+", p.parent.name))
check(places == ["docs/lap-format.md"], f"the format is in one place: {places}")
text = FORM.FORMAT.read_text(encoding="utf-8")
fmt = FORM.read_format(text)

# 1. The language as the format gives it is the language our checker refuses by.
kinds = {}
for kind, _, requires in FORM.table(text.replace("### Kinds", "## Kinds"), "Kinds", 3):
    name, _, grade = kind.strip("`").partition(" ")
    kinds[(name, grade or None)] = set(re.findall(r"`([a-z]+)`", requires))
code = {k: set(v) for k, v in LANG.REQUIRED.items()}
for k, more in LANG.REQUIRED2.items():
    code[k] = code.get(k, set()) | {f for f, _ in more}
code[("FINDING", "ours")].add("portable")
check(kinds == code, f"the format's {len(kinds)} kinds and what each requires are the checker's"
      + "".join(f"\n      {k}: format {sorted(kinds.get(k, ()))}, code {sorted(code.get(k, ()))}"
                for k in sorted(set(kinds) | set(code), key=str) if kinds.get(k) != code.get(k)))
rules = {m for m in re.findall(r"(?m)^\| `([A-Z][\w.-]+)` \| (?:refuses|warns|cannot check) \|", text)}
check(rules == set(LANG.RULES), f"the format's {len(rules)} rules are the checker's: {sorted(rules ^ set(LANG.RULES))}")
fields = set(LANG.FIELDS) | set(LANG.FIELDS2) | set(LANG.FIELDS3)
told = set(re.findall(r"`([a-z]+)`", text.split("### Kinds")[1].split("### References")[0]))
check(fields <= told, f"every field the checker takes is in the format: {sorted(fields - told)}")
check(f"`LSL: {max(LANG.LSL_VERSIONS)}`" in text, "the format is of the newest version the checker takes")


# 2. A lap built from the tables passes, a reply and a closing one.
def build(lap, verdict):
    head = [f"{n}: " + {"HANDSHAKE-LAP": str(lap), "HANDSHAKE-FROM": "cyanrip-fork", "LSL": "4",
                        "HANDSHAKE-VERDICT": verdict}.get(n, "x")
            for n, when in fmt["fields"] if FORM.due(when, lap, verdict)]
    out, n = [], 1
    for name, when, _ in fmt["sections"]:
        if name.startswith("`") and not FORM.due(when, lap, verdict):
            continue
        name = name.strip("`") if name.startswith("`") else "A subject of its own"
        out.append(f"\n## {name}\n")
        if name == "Round summary":
            for part in fmt["parts"]:
                out.append(f"\n## {part}\n\nS{n} NOTE: none.\n")
                n += 1
        elif name == "Diagnostics":
            for key in fmt["keys"]:
                out.append(f"\nS{n} NOTE: {key}: none, platterpus@0123456789.\n")
                n += 1
        elif name.endswith((": Open", ": Pending")):
            out.append(f"\nS{n} NOTE: US-1. Where: here. On: us, to do. Closes when: done. Agreed: yes.\n")
            n += 1
        elif name == "Questions":
            out.append(f"\nS{n} NOTE: S1.\n")
            n += 1
        else:
            out.append(f"\nS{n} {'ASK' if n == 1 else 'NOTE'}: said.\n")
            n += 1
    return "\n".join(head) + "\n" + "".join(out)


for lap, verdict in ((1, "OPEN"), (5, "OPEN"), (7, "GO")):
    got = FORM.problems(build(lap, verdict), fmt)
    check(got == [], f"lap {lap}, {verdict}, built from the tables, is passed{got or ''}")

# 3. Each thing it asks for, taken away or put wrong, is refused by name.
good = build(7, "GO")


def swap(s, a, b):
    lines = s.split("\n")
    i, j = (next(k for k, line in enumerate(lines) if line.startswith(x)) for x in (a, b))
    lines[i], lines[j] = lines[j], lines[i]
    return "\n".join(lines)


def cut(s, heading):
    return re.sub(rf"(?ms)^## {re.escape(heading)}\n.*?(?=^## |\Z)", "", s)


broken = [
    ("a field left out", re.sub(r"(?m)^HANDSHAKE-CLOSE-BY:.*\n", "", good), "HANDSHAKE-CLOSE-BY is not declared"),
    ("a field out of its place", swap(good, "HANDSHAKE-READY-TO-READ:", "HANDSHAKE-CLOSE-BY:"),
     "the header has HANDSHAKE-CLOSE-BY where the format has HANDSHAKE-READY-TO-READ"),
    ("a field twice", good.replace("HANDSHAKE-PIN: x\n", "HANDSHAKE-PIN: x\nHANDSHAKE-PIN: y\n"),
     "HANDSHAKE-PIN is declared 2 times"),
    ("an override by nobody", good.replace("HANDSHAKE-TESTED:", "HANDSHAKE-OVERRIDE: R8\nHANDSHAKE-TESTED:"),
     "an override is declared without HANDSHAKE-OVERRIDE-BY, HANDSHAKE-OVERRIDE-WHY"),
    ("a section empty", re.sub(r"(?m)^(## Corrections\n)\nS\d+ .*\n", r"\1", good),
     "`## Corrections` has no statement under it"),
    ("a section twice", good.replace("## A subject of its own\n", "## Questions: mine\n"), "`## Questions` stands twice"),
    ("a subject after the corrections", good.replace("## Questions\n", "## More of mine\n\nS99 NOTE: x.\n\n## Questions\n"),
     "`## More of mine` is a subject and stands outside"),
    ("the summary's parts out of order", good.replace(fmt["parts"][2], "3. Bugs"), "the round summary's headings are not the seven"),
    ("an owner in other words", good.replace("On: us, to do", "On: whoever"), "opens with none of us, you, both"),
    ("an ASK no reader is told of", good.replace("NOTE: S1.", "NOTE: your S1."), "S1 is an ASK and Questions does not name it"),
    ("a Diagnostics key left out", good.replace("D5 Sizes", "D5 Size"), "the Diagnostics are not one statement for each"),
    ("no word of their checker", re.sub(r"(D7 Versions: none), platterpus@\w+", r"\1", good), "D7 does not name the commit"),
    ("a statement too long", good.replace("NOTE: S1.", "NOTE: S1." + " word" * fmt["words"]), f"{fmt['words'] + 1} words, over"),
]
broken += [(f"no {n}", cut(good, n), f"no `## {n}`") for n, _, _ in
           [(s[0].strip("`"), *s[1:]) for s in fmt["sections"] if s[0].startswith("`")] if n != "Round summary"]
broken.append(("no round summary on a GO", build(7, "OPEN").replace("VERDICT: OPEN", "VERDICT: GO"), "no `## Round summary`"))
for what, lap, want in broken:
    got = FORM.problems(lap, fmt)
    check(lap != good and any(want in g for g in got), f"{what} is refused" if any(want in g for g in got) else
          f"{what}: wanted {want!r}, got {got}")
moved = good.replace("## Corrections\n", "## @\n").replace("## Questions\n", "## Corrections\n").replace("## @\n", "## Questions\n")
check(any("stands where the format has" in g for g in FORM.problems(moved, fmt)), "two sections changed over are refused")

# 4. Every lap of ours written to it, and one of theirs, which declares no such
#    thing, to show that it reads their laps too.
ours = []
for p in sorted((ROOT / "docs" / "handshake").glob("round-*-lap-*.md")):
    m = re.fullmatch(r"round-(\d+)-lap-(\d+)", p.stem)
    if m and (int(m[1]), int(m[2])) >= FROM:
        ours.append(p)
for p in ours:
    got = FORM.problems(p.read_text(encoding="utf-8"), fmt)
    check(got == [], f"{p.name} is laid out as the format says{''.join(chr(10) + '      ' + g for g in got)}")
print(f"     {len(ours)} lap(s) of ours from round {FROM[0]} lap {FROM[1]} on")
theirs = FORM.problems((ROOT / "docs/handshake/inbound/round-48-lap-04.md").read_text(encoding="utf-8"), fmt)
check(len(theirs) == 3 and sum("Where everything stands" in t for t in theirs) == 2 and "cyanrip checker" in theirs[2],
      f"their round 48 lap 4 is read, and differs in three places: {theirs}")
sys.exit(1 if fails else 0)
