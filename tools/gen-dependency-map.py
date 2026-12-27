#!/usr/bin/env python3
"""Derive this fork's dependency map: what it is written in, what it links,
what builds and tests it, what it contacts on the network, which projects it
sits between, and which external defects it carries a workaround for.

Writes two files from one model, so they cannot disagree:

  * sbom.cdx.json       -- CycloneDX 1.7 JSON (ECMA-424, 2nd edition), the
                           machine-readable form other applications read;
  * docs/DEPENDENCIES.md -- the same map for a person.

Asked for by the operator on 2026-10-05: "do a full map out of what
projects/languages/versions/applications/dependencies you have or rely on.
keep a detailed list somewhere standard that you and other applications can
see and use." CycloneDX is that standard here; SPDX 3.0.1 is the other, and
one format kept current beats two.

DERIVED, NOT DESCRIBED, as PROVIDER-CONTRACT.md is. Each list is read from
the file that decides it: the libraries and their minimum versions from
src/meson.build, the toolchain from meson.build, the programs the tools and
tests run from their subprocess calls and their Bash scripts' commands, the
network endpoints from the string literals of src/ and meson.build, CI from
.github/, the shared seam documents from
tools/seam-sync-check.py, and the local workarounds from docs/KNOWN-ISSUES.md's
section on them. It does not copy release-manifest.json, which names the releases: a
copy made every release regenerate this map for no new fact (operator,
2026-10-07). What cannot be derived --
what a library is FOR -- sits in a table keyed by the derived name, and the
generator refuses when the two key sets differ, so a new dependency cannot
arrive undescribed and a removed one cannot linger.

MEASURED IS NOT DECLARED. The versions installed where this runs, the
licences confirmed from the installed packages' copyright files, the fork
point against upstream, and the machine itself are MEASURED: they describe
the machine that last generated the files, and they say so. --check compares
everything except them, so a different machine, CI included, does not read
as drift.

Usage:
    tools/gen-dependency-map.py            # write both files
    tools/gen-dependency-map.py --check    # exit 1 if either is stale
"""

import argparse
import ast
import json
import pathlib
import re
import shutil
import subprocess
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "docs" / "DEPENDENCIES.md"
BOM_PATH = ROOT / "sbom.cdx.json"
REPO = "https://github.com/rmccann-hub/cyanrip"
UPSTREAM = "https://github.com/cyanreg/cyanrip"
CONSUMER = "https://github.com/rmccann-hub/Platterpus"
MEASURED = "cyanrip-fork:measured:"
MD_MEASURED_MARK = "## Measured where this was generated"

# What each linked library is for, keyed by its pkg-config name. The KEYS must
# equal the dependency() calls in src/meson.build; describe() refuses if not.
LIBS = {
    "libavcodec": ("FFmpeg", "https://ffmpeg.org/", "LGPL-2.1-or-later",
                   "encodes each output format"),
    "libavformat": ("FFmpeg", "https://ffmpeg.org/", "LGPL-2.1-or-later",
                    "muxes each output file and writes its tags"),
    "libavfilter": ("FFmpeg", "https://ffmpeg.org/", "LGPL-2.1-or-later",
                    "the de-emphasis, HDCD and loudness (ebur128) graphs"),
    "libavutil": ("FFmpeg", "https://ffmpeg.org/", "LGPL-2.1-or-later",
                  "CRC, dictionaries, frames, errors"),
    "libswresample": ("FFmpeg", "https://ffmpeg.org/", "LGPL-2.1-or-later",
                      "sample-format conversion for each encoder"),
    "libcdio": ("GNU libcdio", "https://www.gnu.org/software/libcdio/",
                "GPL-3.0-or-later",
                "drive and disc-image access: TOC, sub-channel, ISRC, MCN, "
                "CD-TEXT, MMC commands"),
    "libcdio_paranoia": ("libcdio-paranoia",
                         "https://github.com/rocky/libcdio-paranoia",
                         "GPL-3.0-or-later",
                         "the verified read and its status counters"),
    "libmusicbrainz5": ("libmusicbrainz", "https://musicbrainz.org/doc/libmusicbrainz",
                        "LGPL-2.1-or-later",
                        "MusicBrainz lookups by disc ID"),
    "libcurl": ("curl", "https://curl.se/", "curl",
                "AccurateRip and Cover Art Archive requests"),
    "threads": ("POSIX threads (the C library)", None, None,
                "encoder threads and the read-stall watchdog"),
    "libqrencode": ("libqrencode", "https://fukuchi.org/works/qrencode/",
                    "LGPL-2.1-or-later",
                    "prints MusicBrainz submission links as QR codes"),
    # Debian's copyright file gives `Files: *` as Expat (MIT) and two of the
    # resampler sources the library is built with as LGPL-2.1+, so the binary
    # carries both.
    "libchromaprint": ("Chromaprint", "https://acoustid.org/chromaprint",
                       "MIT AND LGPL-2.1-or-later",
                       "AcoustID fingerprints of each audio track, tagged, or "
                       "submitted with --acoustid-key; -B turns it off"),
}

# A phrase each library's copyright file must contain for its licence above to
# count as confirmed here. Debian tags libcdio "GPL-3" while the text says
# "or (at your option) any later version", so the TEXT is what is checked.
LICENCE_PHRASE = {
    "GPL-3.0-or-later": "either version 3 of the License, or",
    "LGPL-2.1-or-later": "LGPL-2.1+",
    "curl": "License: curl",
}

# The programs the tools and tests run, keyed by name. The KEYS must equal what
# programs() finds in their subprocess calls and their Bash scripts' commands;
# describe() refuses if not.
PROGRAMS = {
    "git": "reads history: lap commits, ledger publication dates, contract "
           "and upstream deltas; builds the scratch repositories tests run on",
    "ffmpeg": "makes the disc-image fixtures' audio, decodes rips for "
              "checksums, and measures which covers each muxer keeps",
    "ffprobe": "reads ripped files' tags, durations and encoder strings, as "
               "a witness independent of cyanrip",
    "meson": "configures the instrumented and mutated builds",
    "ninja": "builds them",
    "nm": "asks a binary whether sanitizer symbols are in it",
    "gcov": "coverage",
    "cd-paranoia": "on the rig only: the cache size the probe is measured "
                   "against",
    "cdparanoia": "on the rig only: the same, under its older name",
    "distrobox": "on the rig only: the container the rig's ripper runs in",
    "pkg-config": "this map's measured versions; the build finds every "
                  "library through it too",
    "dpkg": "this map: names the package that owns a library, to read its "
            "copyright file",
    "bash": "runs the Windows build script's functions, and CI's "
            "static-analysis step as Actions does, their builds stubbed, to "
            "check where each stops; runs the gather script, which needs "
            "Bash 4.4 or later for `mapfile -d`, as our owner does, on a home "
            "folder built by its test, and, on Linux, to file the send file "
            "it packs",
    "xargs": "asked its version: that check needs GNU xargs, which the "
             "script runs, as MSYS2 has",
    "sh": "runs the session-start hook on scratch repositories, as Claude "
          "Code runs it, the build's own tag script, and CI's history "
          "fetch on stubs",
    "ruff": "the Python lint gate: Pyflakes's rules over tools/ and tests/, "
            "pinned in CI",
    "valgrind": "memcheck over one rip of the basic image, which sees inside "
                "the libraries as built; over the refusal of a track end "
                "libcdio cannot place, for the teardown no line reports; and "
                "over two reads no output shows: AccurateRip's error buffer "
                "and -f's scan of its buffer",
    "clang": "links a probe to learn whether it ignores an argument, then "
             "sets up a scratch build with it to check the hardening flags "
             "survive; skipped where it is missing",
    # tools/platterpus-gather.sh, which our owner runs on the rig after each
    # test (docs/OWNER-GUIDE.md), and nothing else, unless a row says so
    "basename": "the gather script: names each session folder, and the test "
                "bundles it takes",
    "cat": "the gather script: reads when it last ran, from "
           "`.last-gather` beside the files it writes",
    "cp": "the gather script: copies each session's test bundle or text "
          "files, the app's log and the drive-speed history, moving nothing; "
          "`--parents` needs GNU cp",
    "date": "the gather script: the send file's time, and a first run's "
            "look back of 24 hours, which needs GNU date's `-d`, so its test "
            "asks date whether it is GNU's",
    "find": "the gather script: finds each session's test bundle or text "
            "files and the bundles the app saved since it last ran; "
            "`-printf` needs GNU find, so its test asks find whether it is "
            "GNU's",
    "mkdir": "the gather script: makes `bundles/` in the one folder both "
             "programs write to, `output-platterpus/` in Downloads, and the "
             "folders of the send file",
    "mktemp": "the gather script: the temporary folder it packs in",
    "mv": "the gather script: moves the SHA256SUMS it wrote into the folder "
          "it packs",
    "paste": "the gather script: puts the names of a session's test bundles "
             "on one line",
    "rm": "the gather script: removes its own temporary folder on exit, and "
          "nothing else",
    "sed": "the gather script: reads where the desktop keeps Downloads, from "
           "`user-dirs.dirs`",
    "sha256sum": "the gather script: a SHA256SUMS of every file it packs",
    "sort": "the gather script: orders that SHA256SUMS by path",
    "tar": "the gather script: packs the one send file, "
           "`bundles/send-<time>.tar.gz` in `output-platterpus/`",
    "wc": "the gather script: counts the text files it took from a session "
          "with no test bundle",
    "systemd-inhibit": "the two-state test: keeps the rig awake while it "
                       "reads, where it is installed",
    "xdg-open": "the gather script and the two-state test: opens the folder "
                "each wrote, on the rig's desktop, where it is installed",
}

# Every http(s) literal in src/, keyed by host. The KEYS must equal what
# endpoints() finds; describe() refuses if not.
SERVICES = {
    "www.accuraterip.com": ("AccurateRip database", True, "-A",
                            "per-track checksums other rips of the disc "
                            "produced, compared with this rip's"),
    "coverartarchive.org": ("Cover Art Archive", True, "-U",
                            "the release's cover art"),
    "musicbrainz.org": ("MusicBrainz", False, "-N",
                        "the literal in src/ is the disc-submission link, "
                        "printed and never fetched; lookups reach "
                        "musicbrainz.org through libmusicbrainz5"),
    "api.acoustid.org": ("AcoustID", True, "-B",
                         "fingerprints of an accurately ripped disc, sent only "
                         "when --acoustid-key gives a user key and only in a "
                         "build with libchromaprint"),
    "github.com": ("GitHub repositories, named and never fetched", False, "none",
                   "this fork's, named twice: --help's address of the README "
                   "(US-63), and meson.build's, inside the User-Agent sent to "
                   "the four services above (US-71)"),
}


def run(cmd, **kw):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=30,
                           cwd=kw.get("cwd", ROOT), encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


# --------------------------------------------------------------- derivation

def project():
    text = (ROOT / "meson.build").read_text(encoding="utf-8")
    name = re.search(r"project\(\s*'([^']+)'", text).group(1)
    version = re.search(r"^\s*version:\s*'([^']+)'", text, re.M).group(1)
    meson_min = re.search(r"meson_version:\s*'([^']+)'", text).group(1)
    py = re.search(r"find_program\('python3',\s*version:\s*'([^']+)'\)", text)
    opts = re.search(r"default_options:\s*\[([^\]]*)\]", text).group(1)
    c_std = re.search(r"c_std=(\w+)", opts).group(1)
    fork_id = re.search(r"set_quoted\('PROJECT_FORK_ID',\s*'([^']+)'\)",
                        text).group(1)
    # Only the flags the build itself compiles with: those in the list that
    # starts build_opts, which add_project_arguments() passes. A -Werror= that
    # appears elsewhere, such as the one the hardening checks add to their
    # own test compiles, makes no warning of the build an error.
    src_meson = (ROOT / "src" / "meson.build").read_text(encoding="utf-8")
    opts_list = re.search(r"^build_opts\s*=\s*\[(.*?)^\]", src_meson,
                          re.M | re.S)
    werror = sorted(set(re.findall(r"'(-Werror=[\w-]+)'",
                                   opts_list.group(1))))
    header = (ROOT / "src" / "utils.c").read_text(encoding="utf-8")[:800]
    licence = ("LGPL-2.1-or-later"
               if "version 2.1 of the License, or (at your option) any later"
               in " ".join(header.replace("*", " ").split()) else None)
    return dict(name=name, version=version, meson=meson_min, c_std=c_std,
                python=py.group(1) if py else None,
                fork_id=fork_id, werror=werror, licence=licence)


def libraries():
    """The dependency() calls in src/meson.build, in order."""
    text = (ROOT / "src" / "meson.build").read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"dependency\(\s*'([^']+)'([^)]*)\)", text):
        name, rest = m.group(1), m.group(2)
        v = re.search(r"version:\s*'([^']+)'", rest)
        out.append(dict(name=name,
                        declared=" ".join(v.group(1).split()) if v else None,
                        required="required: false" not in rest))
    return out


# ------------------------------------------------- the shell scripts' commands
#
# A shell script names its programs as commands, not in subprocess calls, so
# tools/platterpus-gather.sh's tar, sha256sum, xdg-open and GNU date stayed
# out of this map until US-67 (the docs audit of 2026-12-05, finding 22). The
# reader below follows Bash's grammar just far enough to find each command's
# first word: after a newline, `;`, `&`, `|`, `&&`, `||` or `(`, after a
# reserved word that starts a command, past assignments, and inside `$(...)`,
# `<(...)`, backticks and a trap's action. What it cannot read -- a case
# statement, a here-document, eval, a command named by an expansion or a path
# -- stops the generator, naming the script, rather than passing unread.

# Bash's reserved words and builtins, as `compgen -k` and `compgen -b` print
# them in Bash 5.2. The language's own table, not a list of what a script
# says: a command named by one is never a program on the path, in any script.
BASH_KEYWORDS = frozenset(
    "if then else elif fi case esac for select while until do done in "
    "function time { } ! [[ ]] coproc".split())
BASH_BUILTINS = frozenset(
    ". : [ alias bg bind break builtin caller cd command compgen complete "
    "compopt continue declare dirs disown echo enable eval exec exit export "
    "false fc fg getopts hash help history jobs kill let local logout mapfile "
    "popd printf pushd pwd read readarray readonly return set shift shopt "
    "source suspend test times trap true type typeset ulimit umask unalias "
    "unset wait".split())
# find(1)'s grammar: the word after one of these is a program it runs.
RUNS_A_PROGRAM = {"find": ("-exec", "-execdir", "-ok", "-okdir")}
REDIRECTION = re.compile(r"&>>|&>|<<<|<<-|<<|>>|>&|<&|<>|>\||>|<")
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*(?:\[[^\]]*\])?\+?=")


def _balanced(text, i, opening, closing):
    """The index after the `closing` that matches text[i], which is
    `opening`, stepping over quoted strings."""
    depth = 0
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c in "'\"":
            j = i + 1
            while j < len(text) and text[j] != c:
                j += 2 if c == '"' and text[j] == "\\" else 1
            i = j + 1
            continue
        if c == opening:
            depth += 1
        elif c == closing:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError(f"an unclosed {opening!r}")


def _expansion(text, i, progs):
    """At a `$` or a backtick: the index after the expansion it opens,
    reading a command substitution's commands into progs; i when none."""
    if text.startswith("$((", i):
        return _balanced(text, i + 1, "(", ")")
    if text.startswith("$(", i):
        return _commands(text, i + 2, progs, stop=")")
    if text.startswith("${", i):
        return _balanced(text, i + 1, "{", "}")
    if text[i] == "`":
        j = text.index("`", i + 1)
        _commands(text[i + 1:j], 0, progs)
        return j + 1
    return i


def _double_quoted(text, i, progs):
    """The index after the double-quoted string that opens at text[i]."""
    i += 1
    while i < len(text) and text[i] != '"':
        if text[i] == "\\":
            i += 2
        elif text[i] in "$`" and (j := _expansion(text, i, progs)) != i:
            i = j
        else:
            i += 1
    if i >= len(text):
        raise ValueError("an unclosed double quote")
    return i + 1


def _unquoted(word):
    """A word as the shell passes it on, its quotes and escapes removed."""
    out, i = [], 0
    while i < len(word):
        c = word[i]
        if c == "'":
            j = word.index("'", i + 1)
            out.append(word[i + 1:j])
            i = j + 1
        elif c == '"':
            j = i + 1
            while word[j] != '"':
                if word[j] == "\\" and word[j + 1] in '"\\$`':
                    j += 1
                out.append(word[j])
                j += 1
            i = j + 1
        elif c == "\\" and i + 1 < len(word):
            out.append(word[i + 1])
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _commands(text, i, progs, stop=None):
    """Split shell text from i into words, operators and redirections, and
    add each program it runs to progs. With stop=")", it is the inside of a
    `$(` or `<(`, and the index after its closing parenthesis is returned."""
    toks, word, depth = [], None, 0

    def end():
        nonlocal word
        if word is not None:
            toks.append(("w", word))
            word = None

    while i < len(text):
        c = text[i]
        if c == "\\" and text.startswith("\n", i + 1):
            i += 2
        elif c == "\\":
            word = (word or "") + text[i:i + 2]
            i += 2
        elif c in " \t":
            end()
            i += 1
        elif c == "#" and word is None:
            while i < len(text) and text[i] != "\n":
                i += 1
        elif c == "'":
            j = text.index("'", i + 1) + 1
            word, i = (word or "") + text[i:j], j
        elif c == '"':
            j = _double_quoted(text, i, progs)
            word, i = (word or "") + text[i:j], j
        elif c in "$`" and (j := _expansion(text, i, progs)) != i:
            word, i = (word or "") + text[i:j], j
        elif text.startswith("((", i) and word is None and (
                not toks or toks[-1][0] == "op"
                or toks[-1][1] in BASH_KEYWORDS):
            # An arithmetic command, or a C-style for's header
            j = _balanced(text, i, "(", ")")
            toks.append(("arith", text[i:j]))
            i = j
        elif c in "<>" and text.startswith("(", i + 1) and word is None:
            j = _commands(text, i + 2, progs, stop=")")
            word, i = text[i:j], j
        elif c == "(" and word is not None and word.endswith("="):
            j = _balanced(text, i, "(", ")")
            word, i = word + text[i:j], j
        elif c in "<>" or text.startswith("&>", i):
            if word is not None and word.isdigit():
                word = None
            end()
            op = REDIRECTION.match(text, i).group(0)
            if op in ("<<", "<<-"):
                raise ValueError("a here-document")
            toks.append(("redir", op))
            i += len(op)
        elif c in "\n;&|()":
            end()
            if c == ")" and stop == ")" and depth == 0:
                _read_commands(toks, progs)
                return i + 1
            op = text[i:i + 2] if text[i:i + 2] in ("&&", "||", ";;",
                                                    "|&") else c
            depth += {"(": 1, ")": -1}.get(op, 0)
            toks.append(("op", op))
            i += len(op)
        else:
            word = (word or "") + c
            i += 1
    end()
    if stop:
        raise ValueError("an unclosed $( or <(")
    _read_commands(toks, progs)
    return i


def _read_commands(toks, progs):
    """Each command's first word, from the tokens of one list of commands."""
    expect, target, skip, cmd, prev, names_next = True, False, None, None, \
        None, False
    funcs = {toks[k][1] for k in range(len(toks) - 2)
             if toks[k][0] == "w" and toks[k + 1:k + 3] == [("op", "("),
                                                            ("op", ")")]}

    def command(word, raw):
        nonlocal cmd, prev, expect, names_next
        cmd, prev, expect, names_next = word, None, False, False
        if word in funcs:
            return
        if "$" in raw or "`" in raw or "/" in word:
            raise ValueError(f"a command named by an expansion or a path, "
                             f"{raw}")
        if word == "eval":
            raise ValueError("eval")
        if word in ("command", "exec", "builtin"):
            names_next = True
        elif word not in BASH_BUILTINS:
            progs.add(word)

    last = None
    for kind, v in toks:
        before, last = last, (kind, v)
        if skip == "]]":
            if (kind, v) == ("w", "]]"):
                skip, expect = None, False
            continue
        if kind == "redir":
            target = True
            continue
        if kind == "arith":
            expect = skip == "for"
            continue
        if kind == "op":
            if skip == "for" and v in (";", "\n"):
                skip = None
            target, cmd, prev, names_next = False, None, None, False
            # After a subshell's `)` come only operators and redirections;
            # after a function's `()`, its body
            expect = v != ")" or before == ("op", "(")
            continue
        if target:
            target = False
            continue
        if skip == "for":
            continue
        word = _unquoted(v)
        if expect:
            if ASSIGNMENT.match(v):
                continue
            if word in BASH_KEYWORDS:
                if word in ("case", "coproc", "function"):
                    raise ValueError(f"a `{word}`")
                skip = {"[[": "]]", "for": "for", "select": "for"}.get(word)
                expect = word not in ("fi", "done", "esac", "}")
                continue
            command(word, v)
        elif names_next and not word.startswith("-"):
            command(word, v)
        elif names_next and word in ("-v", "-V"):
            names_next = False
        elif cmd == "trap" and prev is None and not word.startswith("-"):
            _commands(word, 0, progs)
            prev = word
        else:
            if prev in RUNS_A_PROGRAM.get(cmd, ()):
                progs.add(word)
            prev = word


def shell_programs(path):
    """Each program a Bash script runs: its interpreter, from the #! line,
    and the first word of each command that is not Bash's own. Raises
    ValueError for what the reader cannot follow."""
    text = path.read_text(encoding="utf-8")
    shebang = text.split("\n", 1)[0]
    words = shebang[2:].split() if shebang.startswith("#!") else []
    interp = words[1] if words[:1] and words[0].endswith("/env") \
        and len(words) > 1 else (words[0].rsplit("/", 1)[-1] if words else "")
    if interp != "bash":
        raise ValueError(f"its interpreter is {interp or 'not named'}, and "
                         f"only Bash's grammar and builtins are read here")
    progs = {"bash"}
    _commands(text, 0, progs)
    return progs


def programs():
    """Programs named first in a subprocess call in tools/ and tests/, and
    each program their Bash scripts run."""
    pat = re.compile(r"(?:subprocess\.(?:run|check_output|check_call|call|"
                     r"Popen)|shutil\.which)\(\s*\[?\s*[\"']([A-Za-z][\w.+-]*)"
                     r"[\"']")
    found = {}
    for p in sorted(list((ROOT / "tools").glob("*.py"))
                    + list((ROOT / "tests").glob("*.py"))):
        for m in pat.finditer(p.read_text(encoding="utf-8", errors="replace")):
            found.setdefault(m.group(1), set()).add(
                p.relative_to(ROOT).as_posix())
    for p in sorted(list((ROOT / "tools").glob("*.sh"))
                    + list((ROOT / "tests").glob("*.sh"))):
        rel = p.relative_to(ROOT).as_posix()
        try:
            progs = shell_programs(p)
        except ValueError as e:
            sys.exit(f"refusing to write a map without {rel}'s programs: "
                     f"its commands cannot be read here: {e}")
        for prog in progs:
            found.setdefault(prog, set()).add(rel)
    return {k: sorted(v) for k, v in sorted(found.items())}


def python_imports():
    """Third-party modules the tools and tests import: none is the claim."""
    local = ({p.stem.replace("-", "_") for p in (ROOT / "tools").glob("*.py")}
             | {p.stem for p in (ROOT / "tests").glob("*.py")})
    third = {}
    for p in sorted(list((ROOT / "tools").glob("*.py"))
                    + list((ROOT / "tests").glob("*.py"))):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            names = []
            if isinstance(n, ast.Import):
                names = [a.name.split(".")[0] for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                names = [n.module.split(".")[0]]
            for m in names:
                if m not in sys.stdlib_module_names and m not in local:
                    third.setdefault(m, set()).add(p.relative_to(ROOT).as_posix())
    return {k: sorted(v) for k, v in sorted(third.items())}


def meson_literals(text):
    """The single-quoted strings of a meson file, its comments skipped: a
    comment's apostrophes would otherwise pair into strings."""
    for line in text.splitlines():
        for m in re.finditer(r"'((?:[^'\\]|\\.)*)'|#.*", line):
            if m.group(0).startswith("#"):
                break
            yield m.group(1)


def endpoints():
    """Every http(s) address inside a string literal in src/ or the top-level
    meson.build, grouped by host. Each literal is read whole, so an address
    after other words in it counts: until .38 only one that opened a literal
    did, and --help's README address, after "More in the README: ", went
    unseen. meson.build is read because a value it gives config.h is compiled
    in as a literal of the program's own."""
    found = []
    for p in sorted((ROOT / "src").glob("*.[ch]")):
        text = p.read_text(encoding="utf-8", errors="replace")
        found += [(lit.group(1), p) for lit in
                  re.finditer(r'"((?:[^"\\\n]|\\.)*)"', text)]
    meson = ROOT / "meson.build"
    found += [(lit, meson) for lit in
              meson_literals(meson.read_text(encoding="utf-8"))]
    out = {}
    for lit, p in found:
        for m in re.finditer(r"(https?://([^/\s\"']+)[^\s\"']*)", lit):
            out.setdefault(m.group(2), set()).add(
                (m.group(1), p.relative_to(ROOT).as_posix()))
    return {k: sorted(v) for k, v in sorted(out.items())}


def workflow_triggers(text):
    """The events under a workflow's top-level `on:`, each with its branches."""
    m = re.search(r"^on:\n((?:[ #].*\n|\n)*)", text, re.M)
    out = []
    for ev in re.finditer(r"^  (\w+):[^\n]*\n((?:(?:    |\s*#).*\n|\n)*)",
                          m.group(1) if m else "", re.M):
        br = re.search(r"branches:\s*\[([^\]]*)\]", ev.group(2))
        out.append((ev.group(1),
                    [b.strip() for b in br.group(1).split(",")] if br else []))
    return out


def ci():
    """GitHub Actions: workflows, runners, actions, and packages installed."""
    wfdir = ROOT / ".github" / "workflows"
    workflows = []
    for wf in sorted(wfdir.glob("*.yml")):
        t = wf.read_text(encoding="utf-8")
        name = re.search(r"^name:\s*(.+)$", t, re.M)
        workflows.append(dict(path=wf.relative_to(ROOT).as_posix(),
                              name=name.group(1).strip() if name else None,
                              on=workflow_triggers(t)))
    text = "\n".join((ROOT / w["path"]).read_text(encoding="utf-8")
                     for w in workflows)
    runners = sorted(set(re.findall(r"runs-on:\s*(\S+)", text)))
    # owner/action, the ref it is pinned to, and the version its comment
    # gives. A ref that is not a full commit SHA is reported as unpinned.
    actions = sorted({(m.group(1), m.group(2), m.group(3) or "")
                      for m in re.finditer(r"uses:\s*([\w./-]+)@([\w.-]+)"
                                           r"(?:\s*#\s*(\S+))?", text)})
    # Python tools a workflow installs from git, each as (url, ref): the ref
    # is the text after `@`, so a branch or a tag reads as unpinned. And the
    # uv and Python those run with, as setup-uv and uvx name them.
    git_tools = sorted(set(re.findall(r"git\+(https://[^\s\"'@]+)@([\w.-]+)",
                                      text)))
    uv = sorted(set(re.findall(r"setup-uv@\S+[^\n]*\n\s+with:\n"
                               r"\s+version:\s*\"?([\w.]+)\"?", text)))
    # Only the uvx runs of those tools: one whose --from is a PyPI
    # requirement, as the Meson floor check's `meson==$floor` is, is not one
    python = sorted({py for py, src in re.findall(
        r"uvx --python (\S+) --from \"?([^\"\s]+)", text) if "==" not in src})
    text = (wfdir / "ci.yml").read_text(encoding="utf-8")
    # The package list continues over lines ending in a backslash.
    apt = re.search(r"apt-get install -y((?:[^\n]*\\\n)*[^\n]*)", text)
    apt = sorted(set(apt.group(1).replace("\\", " ").split())) if apt else []
    # The macOS job is a workflow of its own (US-87)
    brew = re.search(r"brew install ([^\n]+)",
                     (wfdir / "macos.yml").read_text(encoding="utf-8"))
    brew = sorted(brew.group(1).split()) if brew else []
    msys = re.search(r"install:\s*([^\n]+)", text)
    msys = sorted(msys.group(1).split()) if msys else []
    script = (ROOT / ".github" / "mingw-build.sh").read_text(encoding="utf-8")
    # Each source as (url, commit, release): the commit is the value of the
    # variable the call names, and is "" unless it is a full SHA, so a call
    # that names no commit, or names a branch, reads as unpinned (I16).
    pins = dict(re.findall(r"^(\w+)=([0-9a-f]{40})\s*$", script, re.M))
    clones = [(u, pins.get(var, ""), rel.strip('"'))
              for u, var, rel in re.findall(
                  r"cyan_do_vcs\s+\"(https://[^\"]+)\"(?:\s+\"\$(\w+)\")?"
                  r"(?:\s+(\"[^\"]*\"|[^\s&]+))?", script)]
    # A library whose sources are not in git, as (url, sha256, release): its
    # release tarball, pinned by the SHA-256 cyan_do_tarball checks, and ""
    # unless the variable it names holds a full one.
    sums = dict(re.findall(r"^(\w+)=([0-9a-f]{64})\s*$", script, re.M))
    tarballs = [(u, sums.get(var, ""), rel.strip('"'))
                for u, var, rel in re.findall(
                    r"cyan_do_tarball\s+\"(https://[^\"]+)\"(?:\s+\"\$(\w+)\")?"
                    r"(?:\s+(\"[^\"]*\"|[^\s&]+))?", script)]
    return dict(workflows=workflows, runners=runners, actions=actions,
                apt=apt, brew=brew, msys=msys, clones=clones, tarballs=tarballs,
                git_tools=git_tools, uv=uv, python=python)


def shared_documents():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ssc_dep", ROOT / "tools" / "seam-sync-check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return [dict(key=k, ours=o, theirs=t) for k, o, t in mod.SHARED]


def mitigations():
    """The bold lead of each bullet in KNOWN-ISSUES.md's section on external
    bugs, its last; CLAUDE.md held it until 2026-10-21."""
    text = (ROOT / "docs" / "KNOWN-ISSUES.md").read_text(encoding="utf-8")
    m = re.search(r"^## Known external bugs worked around here\n(.*?)(?=^## |\Z)",
                  text, re.S | re.M)
    out = []
    for b in re.finditer(r"^- \*\*(.+?)\*\*", m.group(1), re.S | re.M):
        out.append(" ".join(b.group(1).split()))
    return out


def describe():
    """The whole model, minus what is measured. Refuses on a key mismatch."""
    libs = libraries()
    progs = programs()
    eps = endpoints()
    problems = []
    for what, derived, table in (("library", [l["name"] for l in libs], LIBS),
                                 ("program", list(progs), PROGRAMS),
                                 ("network host", list(eps), SERVICES)):
        for k in sorted(set(derived) - set(table)):
            problems.append(f"{what} {k!r} is used and not described in "
                            f"tools/gen-dependency-map.py")
        for k in sorted(set(table) - set(derived)):
            problems.append(f"{what} {k!r} is described and no longer used")
    if problems:
        sys.exit("refusing to write a map that disagrees with the tree:\n  "
                 + "\n  ".join(problems))
    return dict(project=project(), libs=libs, programs=progs,
                python_third_party=python_imports(), endpoints=eps, ci=ci(),
                shared=shared_documents(), mitigations=mitigations())


# ---------------------------------------------------------------- measuring

def pc_version(name):
    return run(["pkg-config", "--modversion", name]) if shutil.which(
        "pkg-config") else None


def copyright_file(name):
    """The installed package's copyright file for a pkg-config name, via the
    .pc file's owning package. None wherever dpkg is not the packager."""
    if not shutil.which("dpkg") or not shutil.which("pkg-config"):
        return None
    pcdir = run(["pkg-config", "--variable=pcfiledir", name])
    if not pcdir:
        return None
    pc = pathlib.Path(pcdir) / f"{name}.pc"
    owner = run(["dpkg", "-S", str(pc)])
    if not owner:
        return None
    f = pathlib.Path("/usr/share/doc") / owner.split(":")[0] / "copyright"
    return f if f.exists() else None


def first_line(cmd):
    out = run(cmd)
    return out.splitlines()[0] if out else None


def measure(model):
    m = {}
    for lib in model["libs"]:
        n = lib["name"]
        lic = LIBS[n][2]
        cf = copyright_file(n)
        confirmed = None
        if cf and lic in LICENCE_PHRASE:
            txt = cf.read_text(encoding="utf-8", errors="replace")
            confirmed = f"{cf} contains \"{LICENCE_PHRASE[lic]}\"" \
                if LICENCE_PHRASE[lic] in txt else f"{cf} does not say so"
        version = pc_version(n)
        if n == "threads":
            version = "part of the C library, not a pkg-config package"
        m[n] = dict(version=version, licence_evidence=confirmed)
    os_name = None
    osr = pathlib.Path("/etc/os-release")
    if osr.exists():
        mm = re.search(r'^PRETTY_NAME="([^"]+)"', osr.read_text(encoding="utf-8"), re.M)
        os_name = mm.group(1) if mm else None
    ff = run(["ffmpeg", "-version"]) or ""
    env = dict(
        os=os_name,
        python=sys.version.split()[0],
        cc=first_line(["cc", "--version"]),
        meson=run(["meson", "--version"]),
        ninja=run(["ninja", "--version"]),
        pkg_config=run(["pkg-config", "--version"]),
        git=first_line(["git", "--version"]),
        ffmpeg=first_line(["ffmpeg", "-version"]),
        ffmpeg_gpl=("--enable-gpl" in ff) if ff else None,
    )
    for prog in model["programs"]:
        env.setdefault(f"has {prog}", bool(shutil.which(prog)))
    base = None
    for ref in ("master", "origin/master"):
        base = run(["git", "merge-base", "HEAD", ref])
        if base:
            up = run(["git", "rev-parse", ref])
            break
    else:
        up = None
    m["_env"] = env
    m["_fork_point"] = base
    m["_upstream_tip"] = up
    return m


# ------------------------------------------------------------------ writing

def bom(model, meas):
    p = model["project"]
    comps, deps = [], []
    for lib in model["libs"]:
        n = lib["name"]
        proj, url, lic, why = LIBS[n]
        c = {"type": "library", "bom-ref": f"lib:{n}", "name": n,
             "scope": "required" if lib["required"] else "optional",
             "description": why,
             "properties": [{"name": "cyanrip-fork:project", "value": proj},
                            {"name": "cyanrip-fork:declared-constraint",
                             "value": lib["declared"] or "none"},
                            {"name": "cyanrip-fork:declared-in",
                             "value": "src/meson.build"}]}
        if lic and (" AND " in lic or " OR " in lic):
            # A compound licence is an SPDX expression, which CycloneDX takes
            # in its own field; `id` holds one licence only.
            c["licenses"] = [{"expression": lic}]
        elif lic:
            c["licenses"] = [{"license": {"id": lic}}]
        if url:
            c["externalReferences"] = [{"type": "website", "url": url}]
        if meas:
            mm = meas.get(n, {})
            if mm.get("version"):
                c["version"] = mm["version"]
                c["properties"].append({"name": MEASURED + "version",
                                        "value": mm["version"]})
            if mm.get("licence_evidence"):
                c["properties"].append({"name": MEASURED + "licence-evidence",
                                        "value": mm["licence_evidence"]})
        comps.append(c)
        deps.append(c["bom-ref"])
    tools = [("meson", "build system", f"meson.build requires {p['meson']}"),
             ("ninja", "build tool", "meson's backend"),
             ("pkg-config", "build tool", "finds every library above"),
             ("c-compiler", "compiler", f"C, c_std={p['c_std']}, "
              + ", ".join(p["werror"])),
             ("python3", "language runtime", "every tool and test script; "
              "standard library only")]
    for name, kind, why in tools:
        comps.append({"type": "application", "bom-ref": f"tool:{name}",
                      "name": name, "scope": "excluded",
                      "description": f"{kind}: {why}"})
    for prog, files in model["programs"].items():
        comps.append({"type": "application", "bom-ref": f"run:{prog}",
                      "name": prog, "scope": "excluded",
                      "description": PROGRAMS[prog],
                      "properties": [{"name": "cyanrip-fork:run-by",
                                      "value": f} for f in files]})
    services = []
    for host, uses in model["endpoints"].items():
        title, fetched, flag, why = SERVICES[host]
        services.append({
            "bom-ref": f"svc:{host}", "name": title,
            "endpoints": sorted({u for u, _ in uses}),
            "authenticated": False, "x-trust-boundary": True,
            "description": why,
            "properties": [{"name": "cyanrip-fork:fetched-by-cyanrip",
                            "value": "yes" if fetched else "no"},
                           {"name": "cyanrip-fork:disabled-by",
                            "value": flag}]
            + [{"name": "cyanrip-fork:named-in", "value": f}
               for f in sorted({f for _, f in uses})]})
    props = [{"name": "cyanrip-fork:fork-id", "value": p["fork_id"]},
             {"name": "cyanrip-fork:language", "value": f"C ({p['c_std']})"},
             {"name": "cyanrip-fork:consumer", "value": CONSUMER}]
    props += [{"name": "cyanrip-fork:shared-document",
               "value": f"{d['key']}: ours {d['ours']}, theirs {d['theirs']}"}
              for d in model["shared"]]
    props += [{"name": "cyanrip-fork:local-mitigation", "value": t}
              for t in model["mitigations"]]
    props += [{"name": "cyanrip-fork:ci-runner", "value": r}
              for r in model["ci"]["runners"]]
    props += [{"name": "cyanrip-fork:ci-workflow",
               "value": f"{w['path']}: {w['name']}"}
              for w in model["ci"]["workflows"]]
    props += [{"name": "cyanrip-fork:ci-action",
               "value": f"{a}@{ref}" + (f" ({ver})" if ver else "")}
              for a, ref, ver in model["ci"]["actions"]]
    props += [{"name": "cyanrip-fork:ci-pinned-clone",
               "value": f"{u}@{c}" + (f" ({r})" if r else "")}
              for u, c, r in model["ci"]["clones"] if c]
    props += [{"name": "cyanrip-fork:ci-unpinned-clone", "value": u}
              for u, c, _ in model["ci"]["clones"] if not c]
    props += [{"name": "cyanrip-fork:ci-pinned-tarball",
               "value": f"{u} sha256:{s}" + (f" ({r})" if r else "")}
              for u, s, r in model["ci"]["tarballs"] if s]
    props += [{"name": "cyanrip-fork:ci-unpinned-tarball", "value": u}
              for u, s, _ in model["ci"]["tarballs"] if not s]
    props += [{"name": "cyanrip-fork:ci-git-tool", "value": f"{u}@{ref}"}
              for u, ref in model["ci"]["git_tools"]]
    props += [{"name": "cyanrip-fork:ci-uv", "value": v}
              for v in model["ci"]["uv"]]
    props += [{"name": "cyanrip-fork:ci-python", "value": v}
              for v in model["ci"]["python"]]
    ancestor = {"type": "application", "name": "cyanrip", "group": "cyanreg",
                "externalReferences": [{"type": "vcs", "url": UPSTREAM}]}
    if meas and meas.get("_fork_point"):
        ancestor["properties"] = [{"name": MEASURED + "fork-point",
                                   "value": meas["_fork_point"]}]
        if meas.get("_upstream_tip"):
            ancestor["properties"].append({"name": MEASURED + "upstream-tip",
                                           "value": meas["_upstream_tip"]})
    if meas:
        for k, v in meas["_env"].items():
            if v is not None:
                props.append({"name": MEASURED + "env:" + k.replace(" ", "-"),
                              "value": str(v)})
    component = {
        "type": "application", "bom-ref": "cyanrip", "name": p["name"],
        "version": p["version"],
        "description": "CD ripper; the Platterpus fork of cyanreg/cyanrip",
        "licenses": [{"license": {"id": p["licence"]}}],
        "externalReferences": [
            {"type": "vcs", "url": REPO},
            {"type": "documentation",
             "url": f"{REPO}/blob/platterpus-fork/PROVIDER-CONTRACT.md"},
            {"type": "documentation",
             "url": f"{REPO}/blob/platterpus-fork/docs/DEPENDENCIES.md"},
            {"type": "distribution",
             "url": f"{REPO}/blob/platterpus-fork/release-manifest.json"}],
        "pedigree": {"ancestors": [ancestor]},
        "properties": props,
    }
    doc = {
        "bomFormat": "CycloneDX", "specVersion": "1.7",
        "version": 1,
        "metadata": {
            "tools": {"components": [{
                "type": "application", "name": "gen-dependency-map.py",
                "group": "cyanrip-fork",
                "externalReferences": [{
                    "type": "vcs",
                    "url": f"{REPO}/blob/platterpus-fork/tools/"
                           f"gen-dependency-map.py"}]}]},
            "component": component},
        "components": comps,
        "services": services,
        "dependencies": [{"ref": "cyanrip",
                          "dependsOn": deps + [s["bom-ref"] for s in services]}]
                        + [{"ref": d, "dependsOn": []} for d in deps],
    }
    body = json.dumps(doc, sort_keys=True)
    doc["serialNumber"] = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL,
                                                       REPO + "#" + body))
    return doc


def strip_measured(doc):
    """What --check compares: the BOM without anything measured."""
    doc = json.loads(json.dumps(doc))
    doc.pop("serialNumber", None)

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("properties"), list):
                o["properties"] = [x for x in o["properties"]
                                   if not x["name"].startswith(MEASURED)]
                if not o["properties"]:
                    del o["properties"]
            if o.get("type") == "library":
                o.pop("version", None)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(doc)
    return doc


def markdown(model, meas):
    p = model["project"]
    w = []
    a = w.append
    a("# Dependency map — generated, do not edit")
    a("")
    a("Generated by `tools/gen-dependency-map.py` from the files that decide "
      "each list: `meson.build`, `src/meson.build`, the subprocess calls in "
      "`tools/` and `tests/` and the commands of their Bash scripts, the URL "
      "literals in `src/` and `meson.build`, "
      "`.github/workflows/` and `.github/mingw-build.sh`, "
      "`tools/seam-sync-check.py` and `docs/KNOWN-ISSUES.md`'s section on "
      "external bugs. **The machine-readable form is "
      "`sbom.cdx.json`**, CycloneDX 1.7 (ECMA-424, 2nd edition), for any "
      "application that reads a bill of materials. Regenerate with "
      "`tools/gen-dependency-map.py`; the suite's `Dependency map is current` "
      "fails when either file is stale.")
    a("")
    a("Everything above **Measured where this was generated** is declared by "
      "the tree and checked. Everything in that section describes the machine "
      "that last ran the generator and is not checked, so another machine is "
      "not drift.")
    a("")
    a("## The project")
    a("")
    a(f"- **{p['name']} {p['version']}**, the `{p['fork_id']}` build of "
      f"[cyanreg/cyanrip]({UPSTREAM}), at [{REPO.split('github.com/')[1]}]"
      f"({REPO}). The only branch a consumer builds is `platterpus-fork`; "
      f"`master` mirrors upstream.")
    a(f"- **Language: C**, `c_std={p['c_std']}`, built with meson "
      f"(`meson_version: '{p['meson']}'`), and "
      + ", ".join(f"`{x}`" for x in p["werror"]) + ".")
    a("- **Tools and tests: Python 3, standard library only**"
      + (" — derived: no third-party import in `tools/` or `tests/`."
         if not model["python_third_party"] else
         ". Third-party imports: " + ", ".join(
             f"`{k}` ({', '.join(v)})"
             for k, v in model["python_third_party"].items()) + ".")
      + (f" Python `{p['python']}`, declared in `meson.build`."
         if p["python"] else
         " No minimum Python version is declared anywhere in the tree."))
    a(f"- **Licence: {p['licence']}**, read from `src/utils.c`'s header. "
      "The binary links libcdio and libcdio-paranoia, both GPL-3.0-or-later, "
      "so a built binary is subject to the GPL's terms; upstream's is too.")
    a("")
    a("## Libraries linked")
    a("")
    a("Declared in `src/meson.build`. The minimum is what the build requires; "
      "what is installed here is under *Measured*.")
    a("")
    a("| library | project | minimum | required | licence | used for |")
    a("|---|---|---|---|---|---|")
    for lib in model["libs"]:
        proj, url, lic, why = LIBS[lib["name"]]
        pj = f"[{proj}]({url})" if url else proj
        a(f"| `{lib['name']}` | {pj} | {lib['declared'] or 'none'} | "
          f"{'yes' if lib['required'] else 'no'} | {lic or '—'} | {why} |")
    a("")
    a("## Building and testing")
    a("")
    a(f"- **meson** {p['meson']}, **ninja**, **pkg-config** and a **C "
      f"compiler**, with " + ", ".join(f"`{x}`" for x in p["werror"])
      + " making those warnings errors.")
    a("- **Programs the tools and tests run**, derived from their subprocess "
      "calls, and from each command their Bash scripts run, read by Bash's "
      "grammar:")
    a("")
    a("| program | run by | for |")
    a("|---|---|---|")
    for prog, files in model["programs"].items():
        shown = ", ".join(f"`{f}`" for f in files[:4]) + (
            f" and {len(files) - 4} more" if len(files) > 4 else "")
        a(f"| `{prog}` | {shown} | {PROGRAMS[prog]} |")
    a("")
    c = model["ci"]
    a("## Continuous integration")
    a("")
    a("GitHub Actions. Each workflow, and what starts it:")
    a("")
    for wf in c["workflows"]:
        evs = "; ".join(
            {"workflow_dispatch": "by hand"}.get(e, f"`{e}`")
            + (" to " + ", ".join(f"`{b}`" for b in br) if br else "")
            for e, br in wf["on"])
        a(f"- `{wf['path']}`, *{wf['name']}*: {evs}.")
    a("")
    a("- **Runners:** " + ", ".join(f"`{r}`" for r in c["runners"]) + ".")
    unpinned = [f"`{x}@{ref}`" for x, ref, _ in c["actions"]
                if not re.fullmatch(r"[0-9a-f]{40}", ref)]
    a("- **Actions:** " + ", ".join(
        f"`{x}` {ver or '(no version given)'} at `{ref[:12]}`"
        for x, ref, ver in c["actions"]) + ". "
      + ("Each is pinned by full commit SHA, with the version in a comment."
         if not unpinned else
         "**Not pinned by commit:** " + ", ".join(unpinned) + "."))
    a("- **Linux packages (apt):** " + ", ".join(f"`{x}`" for x in c["apt"])
      + ".")
    a("- **macOS packages (brew):** " + ", ".join(f"`{x}`" for x in c["brew"])
      + ".")
    a("- **Windows packages (MSYS2):** " + ", ".join(f"`{x}`" for x in c["msys"])
      + ".")
    pinned = [x for x in c["clones"] if x[1]]
    loose = [u for u, ci, _ in c["clones"] if not ci]
    a("- **Sources the Windows build compiles**, `.github/mingw-build.sh`, "
      "each fetched as one commit by its full SHA, with the release it is: "
      + ", ".join(f"<{u}> at `{ci[:12]}` ({r})" for u, ci, r in pinned) + ". "
      + ("Every one is pinned." if not loose else
         "**Not pinned to a commit, so built from whatever the branch held "
         "that day:** " + ", ".join(f"<{u}>" for u in loose) + "."))
    if c["tarballs"]:
        sealed = [x for x in c["tarballs"] if x[1]]
        loose = [u for u, s, _ in c["tarballs"] if not s]
        a("- **Sources the Windows build compiles from a release tarball**, "
          "having none in git, each checked against its SHA-256 before use: "
          + ", ".join(f"<{u}> with SHA-256 `{s[:12]}` ({r})" for u, s, r in sealed)
          + ". " + ("Every one is pinned." if not loose else
                    "**Not checked against a SHA-256:** "
                    + ", ".join(f"<{u}>" for u in loose) + "."))
    if c["git_tools"]:
        loose = [f"<{u}>@`{ref}`" for u, ref in c["git_tools"]
                 if not re.fullmatch(r"[0-9a-f]{40}", ref)]
        a("- **Python tools installed from git:** "
          + ", ".join(f"<{u}> at `{ref[:12]}`" for u, ref in c["git_tools"])
          + ", run with uv " + ", ".join(f"`{v}`" for v in c["uv"])
          + " on Python " + ", ".join(f"`{v}`" for v in c["python"]) + ". "
          + ("Each is pinned by full commit SHA." if not loose else
             "**Not pinned by commit:** " + ", ".join(loose) + "."))
    a("")
    a("## Network services cyanrip contacts")
    a("")
    a("| service | endpoint in `src/` or `meson.build` | fetched by cyanrip | disabled by | what for |")
    a("|---|---|---|---|---|")
    for host, uses in model["endpoints"].items():
        title, fetched, flag, why = SERVICES[host]
        eps = "<br>".join(f"`{u}` ({f})" for u, f in uses)
        a(f"| {title} | {eps} | {'yes' if fetched else 'no'} | `{flag}` | {why} |")
    a("")
    a("## Projects this one sits between")
    a("")
    a(f"- **Upstream: [cyanreg/cyanrip]({UPSTREAM}).** `master` mirrors it and "
      f"is never committed to. Defects found here that exist there go upstream: "
      f"`docs/upstream/defect-reports.md`, checked by `tools/check-settled.py`.")
    a(f"- **Consumer: [Platterpus]({CONSUMER}).** It installs the build "
      "`release-manifest.json` names and parses the log as "
      "`PROVIDER-CONTRACT.md` describes. The two projects exchange laps under "
      "`docs/handshake/` and share four documents, checked byte for byte by "
      "`tools/seam-sync-check.py --fetch`:")
    a("")
    a("| shared document | ours | theirs |")
    a("|---|---|---|")
    for d in model["shared"]:
        a(f"| {d['key']} | `{d['ours']}` | `{d['theirs']}` |")
    a("")
    a("- **Releases this tree publishes** are named by "
      "`release-manifest.json`, and only there.")
    a("- **Libraries whose defects are worked around here** are named in the "
      "next section; their upstreams are in the libraries table.")
    a("")
    a("## External defects worked around (local mitigations)")
    a("")
    a("Each is a liability with a removal condition, not a fix. The details "
      "and what would end each are in `docs/KNOWN-ISSUES.md`, *Known external "
      "bugs worked around here*, from which this list is read:")
    a("")
    for t in model["mitigations"]:
        a(f"- {t}")
    a("")
    a(MD_MEASURED_MARK)
    a("")
    if not meas:
        a("Nothing was measured.")
        return "\n".join(w) + "\n"
    env = meas["_env"]
    a(f"- **Machine:** {env.get('os') or 'unknown'}; Python {env['python']}; "
      f"{env.get('cc') or 'no cc'}; meson {env.get('meson')}; ninja "
      f"{env.get('ninja')}; pkg-config {env.get('pkg_config')}; "
      f"{env.get('git') or 'no git'}.")
    if env.get("ffmpeg"):
        a(f"- **FFmpeg:** {env['ffmpeg']}"
          + ("; configured `--enable-gpl`, so the FFmpeg libraries as built "
             "here are GPL-2.0-or-later rather than LGPL."
             if env.get("ffmpeg_gpl") else "."))
    if meas.get("_fork_point"):
        a(f"- **Fork point against upstream:** `{meas['_fork_point']}` "
          f"(`git merge-base HEAD master`); upstream mirror tip "
          f"`{meas.get('_upstream_tip')}`.")
    missing = [k[4:] for k, v in env.items() if k.startswith("has ") and not v]
    if missing:
        a("- **Programs above not installed here:** "
          + ", ".join(f"`{x}`" for x in missing)
          + ". The rig-only ones are expected to be missing.")
    a("")
    a("| library | installed here | licence confirmed from |")
    a("|---|---|---|")
    for lib in model["libs"]:
        mm = meas.get(lib["name"], {})
        a(f"| `{lib['name']}` | {mm.get('version') or 'not found'} | "
          f"{mm.get('licence_evidence') or 'not confirmed here'} |")
    return "\n".join(w) + "\n"


def declared_md(text):
    return text.split(MD_MEASURED_MARK)[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="exit 1 when either file is stale; measured parts "
                         "are not compared")
    args = ap.parse_args()
    model = describe()
    if args.check:
        stale = []
        want = strip_measured(bom(model, None))
        try:
            have = strip_measured(json.loads(BOM_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            have = None
            stale.append(f"{BOM_PATH.name}: unreadable ({e})")
        if have is not None and have != want:
            stale.append(f"{BOM_PATH.name} differs from what the tree declares")
        try:
            md = MD_PATH.read_text(encoding="utf-8")
        except OSError as e:
            md = None
            stale.append(f"{MD_PATH.relative_to(ROOT)}: unreadable ({e})")
        if md is not None and declared_md(md) != declared_md(markdown(model, None)):
            stale.append(f"{MD_PATH.relative_to(ROOT)} differs from what the "
                         f"tree declares")
        if stale:
            print("STALE: " + "; ".join(stale)
                  + "\nRegenerate with tools/gen-dependency-map.py.")
            return 1
        print("dependency map is current (measured parts not compared)")
        return 0
    meas = measure(model)
    BOM_PATH.write_text(json.dumps(bom(model, meas), indent=2,
                                   ensure_ascii=False) + "\n", encoding="utf-8")
    MD_PATH.write_text(markdown(model, meas), encoding="utf-8")
    print(f"wrote {BOM_PATH.relative_to(ROOT)} and {MD_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
