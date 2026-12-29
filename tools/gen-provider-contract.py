#!/usr/bin/env python3
"""Generate the provider half of the cyanrip/Platterpus dependency contract.

The consumer (Platterpus) generates its half from its parser tables. This is the
mirror: every input this build accepts, every line it emits, every fatal string,
and every exit code -- derived from the source tree and the built binary, never
hand-written, so it cannot describe behaviour we do not have.

Usage:
    tools/gen-provider-contract.py [--binary build/src/cyanrip] > PROVIDER-CONTRACT.md
    tools/gen-provider-contract.py --check PROVIDER-CONTRACT.md   # non-zero on drift

Sections emitted:
    P1  Every command line flag, from the binary's own --help
    P2  Stable log lines -- the API, grouped by where they appear
    P3  Unstable lines -- reserved for reword without a handshake
    P4  Exit codes, and whether any non-zero exit can be silent
    P5  Fatal/error message inventory, with file:line
    P6  Version flags across the stock line (stated, not derived)
"""

import argparse
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cyanrip_help  # noqa: E402  the one reader of --help's layout

SRC = "src"

# Lines whose wording we explicitly reserve the right to change. Everything else
# emitted by cyanrip_log() is treated as stable API. Keeping this list short and
# explicit is the point: an unlisted line is a promise.
UNSTABLE_SUBSTRINGS = (
    "Flushing encoders",      # stdout only
    "Stopping after this read; press Ctrl-C again",  # stdout only
    "Quitting at once; the log is not finished",     # stdout only
    "folder: [",              # -o help listing, stdout only
)

# Emitted by libavfilter, not by us -- wording belongs to FFmpeg and moves with it.
FFMPEG_OWNED = (
    "Integrated loudness", "Loudness range", "Sample peak:", "True peak:",
    "LRA", "Threshold", "Summary:",
)

# Wordings that read as a diagnostic. This list used to be the *only* test for
# whether a message was fatal, which was a guess dressed as a derivation: a
# hand-maintained allowlist cannot know about a message somebody words
# differently. Platterpus caught exactly that in round 5 -- two argument-
# validation fatals ("discnumber ... is larger than totaldiscs ...", "Cover art
# already specified ...") that begin with no listed prefix and so never reached
# the inventory, even though the parser saw them and printed them in P2.
#
# It is now one of two independent kinds of evidence, not the test. See
# FAIL_PATH below and P5's evidence column.
DIAGNOSTIC_PREFIXES = (
    "Invalid", "Unable", "Missing", "No device", "No cover art", "Error",
    "Errors", "Failed", "Couldn't", "Could not", "Cannot", "Unsupported",
    "Unknown", "Unrecognized", "Stopping", "Aborting", "Drive media",
    "Insufficient", "Out of memory", "Fatal", "-J ",
    # `.37` reworded `Unable to get AccuRIP DB data:` and `Unable to read
    # AccuRIP DB data:` as this (our round 44 lap 3 S25); without it those four
    # lines left P5, which still names them as failures by their goto alone.
    "AccurateRip lookup failed",
)

# The second kind of evidence, and the one that does not depend on wording: the
# call is followed by something that leaves on a failure path.
#
# Platterpus caught this list being incomplete in round 5 -- it missed
# "err = 1" feeding a later "total_error_count += err", a bare negative
# "return -1", and every "goto end_meta". The deeper problem was that replacing
# a hand-written list of *words* with a hand-written list of *control-flow
# idioms* is the same defect one level up: still a guess, still silently
# incomplete, still presented as derived.
#
# So gotos are no longer enumerated here at all. Every "goto <label>" is
# discovered from the source and reported under its own label name (see
# GOTO_ANY), which cannot miss a label nobody thought of.
# Each FAIL_PATH alternative, with what reaching it actually does. Kept BESIDE
# the regex so the two cannot drift, and emitted into P5's preamble rather than
# restated there in prose.
#
# The split matters and Platterpus named it in round 15 lap 9 §E1: four of these
# end the run and three do not. `total_error_count++` records a read error and
# execution continues -- it is how a rip prints a diagnostic and still finishes
# with `Ripping errors: N`. `err = N` and `ret = N` set a variable that some
# caller may or may not read; the generator cannot follow it that far, which is
# why they are reported as evidence and not as a verdict.
FAIL_MECHANISMS = (
    (r"\breturn\s+1\s*;",                "return 1;",             "**ends the function** non-zero"),
    (r"\breturn\s+-\d+\s*;",             "return -N;",            "**ends the function** non-zero"),
    (r"\bexit\s*\(\s*[1-9]",             "exit(non-zero)",        "**ends the process**"),
    (r"\breturn\s+AVERROR",               "return AVERROR(...)",   "**ends the function** with an FFmpeg error"),
    (r"total_error_count\s*(\+\+|\+=)",   "total_error_count++",   "increments a counter; **transfers no control by itself**"),
    # From `.36` every increment names its cause through this one function
    # (our round 43 lap 1 S7), and the line before it is the same diagnostic
    # total_error_count++ followed: without it P5 lost `Frame read failed at
    # LSN %i!` and `Sector EDC mismatch at LSN %i!`.
    (r"\bcrip_count_error\s*\(",          "crip_count_error()",    "increments a counter; **transfers no control by itself**"),
    (r"\berr\s*=\s*[1-9]",                "err = N",               "sets a local flag; **transfers no control by itself**"),
    (r"\bret\s*=\s*[1-9]\s*;",           "ret = N;",              "sets a local flag; **transfers no control by itself**"),
)


def exit_class_names():
    """The enumerators of `enum CRIPExitCode` (cyanrip_main.h) whose value is
    not 0: the statuses a failure path returns, which P4 lists.

    READ FROM THE ENUM, NOT LISTED HERE, and it is why this exists. Round 35's
    exit classes (292858d) turned every `return 1;` after an argument error
    into `return CRIP_EXIT_USAGE;`, which the table above did not match, so
    every string P5 had only on control flow left P5 and P5a both, `-Z %i can
    never converge` and `Too many cover arts specified!` among them, while the
    binary still printed each, and a consumer builds its error matcher from
    those two tables. A class added to the enum is recognised here without an
    edit, and one valued 0 is not taken for a failure."""
    return enum_nonzero("cyanrip_main.h", "CRIPExitCode")


def enum_nonzero(header, name):
    """The enumerators of `enum <name>` in src/<header> given a non-zero
    value, each written `NAME = value`."""
    path = os.path.join(SRC, header)
    m = re.search(rf"enum\s+{name}\s*\{{(.*?)\}};",
                  open(path, encoding="utf-8").read(), re.S)
    if not m:
        raise SystemExit(f"{path}: no `enum {name}`, so P5 cannot tell "
                         "which returns end a failure path")
    return tuple(n for n, v in re.findall(r"\b([A-Z][A-Z0-9_]*)\s*=\s*(-?\d+)",
                                          m.group(1)) if int(v) != 0)


_FAIL = []


def fail_mechanisms():
    """FAIL_MECHANISMS plus the exit-class constructs, built from the enum on
    first use, since SRC is relative to the repository root and a test imports
    this file before it changes directory."""
    if not _FAIL:
        alt = "|".join(exit_class_names())
        _FAIL.extend(FAIL_MECHANISMS + (
            (rf"\breturn\s+(?:{alt})\b[^;]*;", "return CRIP_EXIT_<class>;",
             "**ends the function** with a P4 exit class"),
            (rf"\bexit\s*\(\s*(?:{alt})\b", "exit(CRIP_EXIT_<class>)",
             "**ends the process** with a P4 exit class"),
            (rf"->exit_class\s*=\s*(?:{alt})\s*;", "->exit_class = CRIP_EXIT_<class>;",
             "sets the run's exit class; **transfers no control by itself**"),
        ))
        # How a MusicBrainz lookup stopped, from `.36` (UX F2): musicbrainz.c
        # sets and returns these where it set and returned 1, so without them
        # P5 lost `Release ID %s not found on MusicBrainz!` and five more.
        # Read from the enum, as the exit classes are.
        mb = "|".join(enum_nonzero("musicbrainz.h", "CRIPMbResult"))
        _FAIL.extend((
            (rf"\breturn\s+(?:{mb})\s*;", "return CRIP_MB_<stop>;",
             "**ends the function** non-zero"),
            (rf"\bret\s*=\s*(?:{mb})\s*;", "ret = CRIP_MB_<stop>;",
             "sets a local flag; **transfers no control by itself**"),
        ))
    return _FAIL


# ONE SOURCE OF TRUTH. The predicate is BUILT from the table above rather than
# written out a second time beside it -- two lists that must agree is how the
# preamble came to name five mechanisms for a regex with seven.
def fail_path():
    return re.compile("|".join(pat for pat, _, _ in fail_mechanisms()))

# Any goto, with its label captured. A label is *named* rather than judged:
# "goto fail" is unambiguous, "goto end" is both the success cleanup and the
# abort route, and "goto end_meta" is somewhere in between. Naming them lets a
# consumer decide, and means a label added later cannot silently vanish.
GOTO_ANY = re.compile(r"\bgoto\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*;")

# Labels whose block is known, by reading them, to leave on a failure path.
# Kept deliberately small and stated, rather than inferred.
GOTO_FATAL = ("fail",)

# Evidence values that are a bare `goto <label>` and NOTHING ELSE: neither of
# the two independent tests fired, and all that was found was a jump.
#
# A jump is not evidence of a failure path; it is the ABSENCE of evidence plus
# a note about where control went. Treating it as a third kind of evidence is
# what put `Done; (no matches found, but hit repeat limit of %i)` under a
# heading reading "Every string reachable on a failure path" -- and
# `finalize_ripping:` is the ordinary continuation, which flushes encoders and
# falls into "Track %i read with no error reported." -- spelled "ripped and
# encoded successfully!" until round 22 split the read claim from the encode
# claim, and "read successfully!" until round 36.
#
# NO LABEL LIST. An earlier draft of this kept `goto end` in P5 as a special
# case and moved the rest, which would have been a hand-maintained allowlist
# inside a generated artifact -- and reading `musicbrainz.c` showed why it
# fails: `end_meta:` is fall-through-reachable from the SUCCESS path exactly
# like `end:`, so any rule that separates them is about the label's name. The
# two messages there really are failures, by `notfound = 1` reaching `ret = 1`
# further down, which is evidence this generator does not have. P5a says
# "not established", not "not a failure", so a consumer reads them rather than
# trusting either verdict.
GOTO_ONLY_RE = re.compile(r"goto [a-zA-Z_][a-zA-Z0-9_]*")


def _suppressed_gotos(fatal):
    """How many P5 rows carry a `goto` that the Evidence column hides.

    evidence() sets `by_flow` from fail_path() and then returns "control flow" or
    "both" WITHOUT reporting the goto label it also found -- the label is only
    surfaced when nothing else matched. So a row reading `control flow` on the
    strength of `total_error_count++` may be followed by `goto end`, and the
    column says nothing about it.

    That is not academic. Every row whose sole mechanism is
    `total_error_count++` is followed by `goto end`, and `end:` in cyanrip_run
    sits one line past `ctx->rip_ran_to_completion = 1`. Those rips abort. An
    earlier version of the table above said "records and CONTINUES" for exactly
    those rows, which is the opposite of what happens -- shipped by us, found by
    an adversarial audit of our own source, and this function is what stops the
    document being able to say it again.

    Counted, not asserted: re-runs evidence()'s own window rule and reports what
    it discarded.
    """
    import collections
    seen, out = set(), collections.Counter()
    for name, line, msg, _to_log, ev in fatal:
        if msg in seen or ev not in ("control flow", "both"):
            continue
        seen.add(msg)
        text = open(os.path.join(SRC, name), encoding="utf-8").read()
        # Re-locate this call's window the way evidence() does.
        for m in LOGCALL.finditer(text):
            if text.count("\n", 0, m.start()) + 1 != line:
                continue
            w = text[m.end():m.end() + FAIL_PATH_WINDOW]
            cut = NEXT_BRANCH.search(w)
            if cut:
                w = w[:cut.start()]
            if not fail_path().search(w):
                break
            g = GOTO_ANY.search(w)
            if g and g.group(1) not in GOTO_FATAL:
                out[g.group(1)] += 1
            break
    return sorted(out.items(), key=lambda kv: (-kv[1], kv[0]))


def partition_fatal(rows):
    """Split collect()'s fatal list into (P5 established, P5a unclassified).

    A module-level function with two callers -- emit() below and
    tests/rip_images.py's contract_fatal_inventory -- rather than a couple of
    lines inline in the writer. The test's FIRST draft applied GOTO_ONLY_RE
    itself, which meant reverting the split changed nothing the test looked at
    and the revert-proof passed: a test that reimplements the thing under test
    asserts only that its own copy is self-consistent. Same remedy as
    gen-release-manifest.py importing release-gate.py's loader instead of
    reimplementing the parse.
    """
    established, goto_only = [], []
    for row in rows:
        ev = row[4]
        (goto_only if GOTO_ONLY_RE.fullmatch(ev or "") else established).append(row)
    return established, goto_only

# Where to stop looking. A failure exit only counts as belonging to this call if
# nothing has opened a new branch in between -- otherwise an informational line
# inherits the error handling of whatever happens to follow it. Without this cut
# "Opening drive..." reads as fatal because the *next* statement's if-block
# returns AVERROR.
#
# Deliberately does NOT cut at the next log call. Two arms of one if/else that
# both log and then converge on a single exit must carry the same class -- the
# first arm's exit lies past the second arm's log call, so cutting there gave
# accurip.c:137 and :140 different verdicts for one shared "goto end".
# Platterpus caught that.
NEXT_BRANCH = re.compile(r"\b(if|for|while|switch)\s*\(")

# Hard cap, in case no branch follows at all.
FAIL_PATH_WINDOW = 320

LOGCALL = re.compile(
    r'(?P<fn>cyanrip_log)\s*\(\s*(?P<target>[A-Za-z_][A-Za-z0-9_>\-\.]*)\s*,\s*\d+\s*,\s*'
    r'(?P<lit>"(?:[^"\\]|\\.)*"(?:\s*"(?:[^"\\]|\\.)*")*)', re.S)
# Function-like macros that wrap cyanrip_log() and take the format as their
# first argument. Found by structure -- a #define whose body calls
# cyanrip_log(...) with the macro's own first parameter as the format -- rather
# than by a hardcoded list of names, because a hardcoded list is a guess wearing
# a derivation's clothes and this generator has shipped that defect twice.
#
# cyanrip_log.c's CLOG is one, and it emits seven banner labels every rip
# prints: Disc number:, Total discs:, DiscID:, Release ID:, CDDB ID:, Album:,
# Album artist:. None of them was in ANY published contract -- five of them, so
# all five published contracts -- because the scanner had no pattern for the
# macro. Platterpus depends on six (2026-08-14 hand-off §6), so the two halves
# of the seam disagreed about what was covered, and the side that would break
# on a reword was the side with no say in it.
# The body runs to the last backslash-continued line, so a multi-line macro is
# read whole. Getting this wrong is silent: an alternation that stopped at the
# first newline matched CLOG's signature, found no cyanrip_log in the one line
# it had, and reported "not a wrapper" -- which looks exactly like "there are
# no wrappers".
WRAPPER_DEF = re.compile(
    r'^#define\s+(?P<name>[A-Z][A-Z0-9_]*)\s*\(\s*(?P<fmt>[A-Za-z_][A-Za-z0-9_]*)\s*,'
    r'(?P<rest>(?:.*\\\n)*.*)', re.M)

# Lines written STRAIGHT to the logfile, never through cyanrip_log().
#
# `Log FUN512: ` is the one that exposed this: it is the checksum OVER the log,
# so it has to be appended after the log is otherwise finished and cannot go
# through the capture path. The scanner knew cyanrip_log(), genopt and
# fprintf(stderr) and had no pattern for this -- so a stable line present in
# every logfile, which `-Y/--verify-log` round-trips, has been absent from
# every provider contract ever published. Found 2026-08-15 by building the
# self-check Platterpus asked for in their §6 (extract every label from a real
# rip log, fail if any is missing from the contract) rather than by reading the
# generator again.
#
# Routing is the mirror of the `not directly` class: these reach the LOGFILE and
# not stdout, where a cyanrip_log(NULL, ...) reaches stdout and not the logfile.
LOGFILECALL = re.compile(
    r'fprintf\s*\(\s*ctx->logfile\s*\[[^\]]*\]\s*,\s*'
    r'(?P<macro>[A-Z][A-Z0-9_]*\s+)?'
    r'(?P<lit>"(?:[^"\\]|\\.)*"(?:\s*"(?:[^"\\]|\\.)*")*)', re.S)

# Object-like macros holding a bare string, so a format spliced together as
# `MARKER "%s\n"` resolves instead of publishing half of itself.
OBJ_MACRO = re.compile(
    r'^#define\s+(?P<name>[A-Z][A-Z0-9_]*)\s+"(?P<val>(?:[^"\\]|\\.)*)"\s*$', re.M)

STDERRCALL = re.compile(
    r'fprintf\s*\(\s*stderr\s*,\s*(?P<lit>"(?:[^"\\]|\\.)*"(?:\s*"(?:[^"\\]|\\.)*")*)', re.S)

# genopt's own diagnostics, which reach the terminal and the logfile through
# GEN_OPT_LOG -> crip_genopt_log -> cyanrip_vlog, and which were invisible to
# this generator until 2026-08-10. The contract's anchor has always claimed to
# cover `src/*.h`, and genopt.h has always been in `src/`; the scan simply had
# no pattern for the macro. So an entire family of fatal messages was missing
# from a document that presents itself as the complete inventory -- including
#
#     Unable to parse command line argument: %s
#
# the message that once read to a consumer as "cyanrip is not installed", and
# the reason this fork restored -V. Found by running the binary with a bad
# argument and looking for its message in the contract.
# Whitespace INCLUDING line continuations. Every one of these call sites that
# matters lives inside a #define, so the tokens are separated by "\\\n" rather
# than by whitespace alone. A \s*-only pattern silently matched the four sites
# outside macro bodies and missed the four inside them -- among them the exact
# message a malformed -l produced during seam testing, which is what sent us
# looking here. A pattern that returns a plausible number is worse than one
# that returns nothing.
_WS = r'[\s\\]*'
GENOPTCALL = re.compile(
    r'GEN_OPT_LOG' + _WS + r'\(' + _WS + r'[A-Za-z_][A-Za-z0-9_]*' + _WS + r',' + _WS +
    r'(?P<level>GEN_OPT_LOG_[A-Z]+)' + _WS + r',' + _WS +
    r'(?P<lit>"(?:[^"\\]|\\.)*"(?:' + _WS + r'"(?:[^"\\]|\\.)*")*)', re.S)

# A macro body stringifies its parameter into the message: `"as a " #type " for"`.
# The rendered text depends on the instantiation -- int32_t, double, and so on --
# so there is no single literal to publish. Report the placeholder rather than
# either guessing one instantiation or truncating the format at the break, which
# is what joining only the string tokens would do.
STRINGIFY_RUN = re.compile(
    r'[\s\\]*#([A-Za-z_][A-Za-z0-9_]*)[\s\\]*'
    r'((?:"(?:[^"\\]|\\.)*"[\s\\]*)+)')


# Some lines are composed into a char buffer by a run of snprintf() calls and
# then emitted with cyanrip_log(..., "%s", buf). The emitter's literal is a bare
# "%s", so scanning call sites alone shows a consumer nothing about what the
# line actually says -- Platterpus depends on the composed progress text for its
# progress bar and ETA, and asked (round 5 A1) for it to be declared rather than
# hidden behind "%s". Derive the pieces from the snprintf formats that build the
# buffer, in source order, so the shape stays generated rather than described.
#
# The buffer may be a struct's member, `p->line` or `s.line`: the progress
# line's is, since the upstream sync of 2026-10-12 moved it into a struct
# (`CRIPRipProgress`). A bare identifier was all this read until then, so the
# progress line's row left P2a at `92256ddc` with nothing saying it had, and
# P3's `\r` and `%s` were all a consumer could find (our US-43).
COMPOSED_EMIT = re.compile(
    r'cyanrip_log\s*\(\s*(?P<target>[A-Za-z_][A-Za-z0-9_>\-\.]*)\s*,\s*\d+\s*,\s*'
    r'(?P<lit>"(?:[^"\\]|\\.)*")\s*,\s*'
    r'(?P<buf>[a-z_][a-z0-9_]*(?:\s*(?:->|\.)\s*[a-z_][a-z0-9_]*)?)\s*\)')

# The literal must be a fixed prefix (possibly empty) followed by one %s and
# nothing else -- `"%s"` or `"Cache probe:    %s\n"`. Anything with a second
# conversion is not one buffer being echoed and must not be reconstructed as
# though it were.
COMPOSED_LIT = re.compile(r'^"((?:[^"\\%]|\\.)*)%s(?:\\n)?"$')

# A buffer filled by a named helper rather than in the emitting function:
#   char line[224];
#   crip_cache_probe_line(line, sizeof(line), ...);
#   cyanrip_log(ctx, 0, "Cache probe:    %s\n", line);
# One hop, and only when the buffer is the helper's FIRST argument, so the
# formats attributed to it are the ones writing into that buffer and not into
# something else the helper also touches.
FILLED_BY = r'\b(?P<fn>[a-z_][a-z0-9_]*)\s*\(\s*{buf}\s*,\s*sizeof\s*\(\s*{buf}\s*\)'

# Its definition, so the scan can be bounded to that function's body and the
# parameter name it writes through recovered. Nothing is assumed about the
# parameter being called the same thing as the caller's buffer -- it is not.
FN_DEF = (r'^[A-Za-z_][A-Za-z0-9_ \*]*\b{fn}\s*\(\s*char\s*\*\s*'
          r'(?P<param>[a-z_][a-z0-9_]*)\b')
SNPRINTF_INTO = (
    r'snprintf\s*\(\s*{buf}\b(?P<off>[^;,]*),[^;]*?,\s*'
    r'(?P<lit>"(?:[^"\\]|\\.)*"(?:\s*"(?:[^"\\]|\\.)*")*)')


# <inttypes.h> length macros, which sit *outside* the string literals and so
# would otherwise truncate a format mid-conversion (", ETA - %" PRId64 "s").
INTTYPES = {
    "PRId64": "lld", "PRIu64": "llu", "PRIx64": "llx", "PRIi64": "lli",
    "PRId32": "d",   "PRIu32": "u",   "PRIx32": "x",   "PRIi32": "i",
    "PRId16": "hd",  "PRIu16": "hu",  "PRIx16": "hx",  "PRIi16": "hi",
    "PRId8":  "hhd", "PRIu8":  "hhu", "PRIx8":  "hhx", "PRIi8":  "hhi",
}

# The literals after the macro may be none: a format can end in one, as
# `Ripping errors:`'s count does, `"%" PRIu64`, and the progress line's
# `", errors - %" PRIu64`. Requiring one read the first as a bare `%` and
# published the second's segment as `, errors - %`.
INTTYPE_RUN = re.compile(
    r'[\s\\]*(PRI[diux](?:8|16|32|64))[\s\\]*'
    r'((?:"(?:[^"\\]|\\.)*"[\s\\]*)*)')

# A macro whose whole definition is one string literal, between two literals:
# genopt's `"... is not a number." GEN_OPT_ERROR_TAIL "\n"`, since `.37`
# (round 44 lap 3 S27). Joining only the literals published the message
# without it, or, with GEN_OPT_PROGNAME, cut it mid-sentence. Which macros
# these are is read from the tree, never listed: every `#define NAME "text"`
# in src/. A header's is the default a .c file overrides before including it
# (genopt.h's hooks are #ifndef-guarded), so a .c file's definition wins.
STRMACRO_RUN = re.compile(
    r'[\s\\]*([A-Z_][A-Z0-9_]*)[\s\\]*'
    r'((?:"(?:[^"\\]|\\.)*"[\s\\]*)*)')
STRMACRO_DEF = re.compile(r'^[ \t]*#[ \t]*define[ \t]+([A-Z_][A-Z0-9_]*)[ \t]+'
                          r'("(?:[^"\\]|\\.)*")[ \t]*$', re.M)
_STRING_MACROS = None


def string_macros():
    """{NAME: its text} for every macro in src/ defined as one string literal;
    a .c file's definition over a header's."""
    global _STRING_MACROS
    if _STRING_MACROS is None:
        found = {}
        for ext in (".h", ".c"):
            for name in sorted(os.listdir(SRC)):
                if name.endswith(ext):
                    text = open(os.path.join(SRC, name), encoding="utf-8").read()
                    for m in STRMACRO_DEF.finditer(text):
                        found[m.group(1)] = joined(m.group(2))
        _STRING_MACROS = found
    return _STRING_MACROS


def render_literal(raw):
    r"""A format string as a consumer would have to match it.

    A LEADING OR TRAILING \n IS A LINE BOUNDARY; AN INTERIOR ONE IS CONTENT,
    and this function exists because the generator used to delete all three.
    Deleting the outer ones is right -- they position the line and are not part
    of it. Deleting an interior one FUSES TWO PRINTED LINES INTO A STRING THE
    BINARY NEVER PRINTS, and P2's whole purpose is that a consumer can derive
    matching from it rather than guess.

    Measured on this tree before the change, and it reached P2, not only P5:

      cyanrip_log.c:635 published `Embedded cover art:    %s: %ix%i %s`
      while an actual rip prints
          Embedded cover art:
            Front: 8x8 PNG (Portable Network Graphics) image

    cue_writer.c:39 was worse -- `...for writing: %s!Invalid folder name?...`
    ran two sentences together with no separator at all. A consumer matching
    either row could never match, and both rows looked complete.

    The interior newline is rendered as the two-character escape, consistent
    with the \" this table already uses for an embedded quote, so one row still
    means one CALL SITE. Splitting into a row per line would break the
    file:line-to-row correspondence other checks rely on.
    """
    body = raw.replace("\\t", " ")
    # Strip only the boundary runs, then keep whatever remains.
    while body.startswith("\\n"):
        body = body[2:]
    while body.endswith("\\n"):
        body = body[:-2]
    return body.strip()


def splice_inttypes(text, end, base):
    """Continue a joined literal through <inttypes.h> length macros.

    "Read stalls: ... exceeded %" PRId64 "s\\n" is three tokens with the macro
    between them, so joining only the string literals stops at the '%' and
    publishes a format truncated mid-conversion. That is not hypothetical: two
    stable contract lines shipped ending in a bare '%', and P2 is the set of
    lines we undertake not to reword -- a truncated one cannot be checked
    against anything. Loops, because a format may carry several."""
    out = base
    pos = end
    while True:
        m = STRINGIFY_RUN.match(text, pos)
        if m:
            out += "<" + m.group(1) + ">" + joined(m.group(2))
            pos = m.end()
            continue
        m = STRMACRO_RUN.match(text, pos)
        if m and m.group(1) in string_macros():
            out += string_macros()[m.group(1)] + joined(m.group(2))
            pos = m.end()
            continue
        m = INTTYPE_RUN.match(text, pos)
        if not m:
            break
        # Never "?": a generated document that quietly prints %? for a macro
        # it does not know has published a format string that is wrong, while
        # looking derived. PRIi64 was missing and shipped four rows reading
        # `(default: %?)` and `not in [%?:%?] range!` before this refused.
        if m.group(1) not in INTTYPES:
            sys.exit("gen-provider-contract: unknown length macro %s at "
                     "offset %i -- add it to INTTYPES rather than publishing "
                     "a guessed conversion" % (m.group(1), m.start()))
        conv = INTTYPES[m.group(1)]
        # The '%' lives at the end of the preceding literal by convention;
        # only supply one when it does not.
        out += conv if out.endswith("%") else "%" + conv
        out += joined(m.group(2))
        pos = m.end()
    return out


def reaches_cell(to_log):
    """How a call site's target maps to "does this reach the logfile?".

    It used to be a straight yes/no on `ctx != NULL`, and that stopped being
    true when pre-log output began being replayed: a cyanrip_log(NULL, ...)
    made before cyanrip_log_init() is buffered and written into the logfile
    when it opens, while the same call made after it is not. Which of those a
    given site is depends on when it runs, which is not a property of the call
    site -- so this reports the evidence and leaves the timing open rather than
    picking one and being wrong for half the rows."""
    return "yes" if to_log else "**not directly** - see legend"


def func_start(text, pos):
    """Offset of the enclosing function's opening brace, approximated by the
    last column-0 '}' before pos. Reliable for this tree's K&R layout, and the
    point is only to stop a buffer in one function from being attributed the
    snprintf calls of a same-named buffer in another -- which it did: the cue
    sheet echoed at cyanrip_main.c:1910 uses a char line[4096] filled by
    fgets(), and picked up the progress line's formats without this bound."""
    m = None
    for m2 in re.finditer(r"^\}", text[:pos], re.M):
        m = m2
    return m.end() if m else 0


def snprintf_parts(text, buf, lo, hi):
    """snprintf formats writing into `buf` within [lo, hi), in source order.

    Returns [(piece, writes_whole_buffer)].

    The second field is what says whether the segments COMBINE or ALTERNATE,
    and it is derived rather than assumed. `snprintf(buf, ...)` writes from the
    start and NUL-terminates, so it replaces whatever was there; only a write
    at an offset -- `snprintf(buf + n, ...)` -- can append. That is a fact
    about the call, readable from the call.

    It exists because this file used to print, under every composed row and
    without deriving anything, *"Segment 0 is always present; the rest are
    appended conditionally."* For `cache_probe.c` that is flatly false: the
    nine segments are arms of a `switch`, each ending in `return`, so exactly
    one is ever emitted. A consumer building a matcher from that sentence would
    have written a concatenation pattern for a line that alternates -- and it
    is `Cache probe:`, the one line in round 14 whose real shape has never been
    seen on hardware. A hardcoded prose claim inside a generated document is a
    guess wearing a derivation's clothes, which is the exact failure this
    generator exists to prevent."""
    pat = re.compile(SNPRINTF_INTO.format(buf=re.escape(buf)), re.S)
    parts = []
    for sm in pat.finditer(text):
        if sm.start() >= hi or sm.start() < lo:
            continue
        # Splice in any inttypes macros sitting between adjacent literals --
        # the same handling as the call-site scanners, so the two cannot drift
        # apart in what they can read.
        piece = splice_inttypes(text, sm.end("lit"), joined(sm.group("lit")))
        piece = piece.replace("\\n", "").replace("\\t", " ")
        if piece:
            parts.append((piece, not sm.group("off").strip()))
    return parts


def is_char_buffer(text, buf, lo, hi):
    """Whether `buf`, as an emit in text[lo:hi] names it, is a char array.

    A bare name must be declared `char buf[...]` in the emitting function. A
    member, `base->member` or `base.member`, must belong to a struct whose
    definition in this file declares `char member[...]`, `base` being
    declared in the emitting function, its parameters included, as a pointer
    to that struct for `->` and as one for `.`. Read from the declarations,
    never from the names, so a member that is not a char array is not taken
    for a buffer (US-43)."""
    m = re.fullmatch(r"([a-z_]\w*)(->|\.)([a-z_]\w*)", buf)
    if not m:
        return bool(re.search(r'\bchar\s+' + re.escape(buf) + r'\s*\[',
                              text[lo:hi]))
    base, op, member = m.groups()
    decl = re.search(r'\b(?:struct\s+)?([A-Za-z_]\w*)\s*'
                     + (r'\*\s*' if op == "->" else r'\s')
                     + re.escape(base) + r'\s*[,);=]', text[lo:hi])
    if not decl:
        return False
    typ = decl.group(1)
    blank = blank_noncode(text)
    for sm in re.finditer(r'\bstruct\s+(?:([A-Za-z_]\w*)\s*)?\{', blank):
        end = _block_end(blank, sm.end() - 1)
        tail = re.match(r'\s*([A-Za-z_]\w*)\s*;', blank[end:])
        if sm.group(1) != typ and not (tail and tail.group(1) == typ):
            continue
        if re.search(r'\bchar\s+' + re.escape(member) + r'\s*\[',
                     blank[sm.end():end]):
            return True
    return False


def progress_rate():
    """(interval in ms, [actions]) of the progress line, read from
    cyanrip_main.c: the redraw interval its report function keeps, and the
    literal actions its callers pass. Refuses rather than publish a rate or
    an action the source no longer has."""
    text = open(os.path.join(SRC, "cyanrip_main.c"), encoding="utf-8").read()
    m = re.search(r"^#define\s+CRIP_PROGRESS_INTERVAL_US\s+(\d+)\b", text, re.M)
    if not m:
        sys.exit("gen-provider-contract: no CRIP_PROGRESS_INTERVAL_US in "
                 "cyanrip_main.c, so P2a cannot state the progress line's rate")
    actions = []
    for call in re.finditer(r"\bcrip_progress_report\s*\(", text):
        # The call's third argument, split at the commas outside brackets
        # and literals.
        depth, i, args, cur = 1, call.end(), [], ""
        while i < len(text) and depth:
            c = text[i]
            if c == '"':
                j = i + 1
                while j < len(text) and text[j] != '"':
                    j += 2 if text[j] == "\\" else 1
                cur += text[i:j + 1]
                i = j + 1
                continue
            if c in "([":
                depth += 1
            elif c in ")]":
                depth -= 1
            if c == "," and depth == 1:
                args.append(cur)
                cur = ""
            elif depth:
                cur += c
            i += 1
        args.append(cur)
        if len(args) < 3:
            continue
        for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', args[2]):
            if lit not in actions:
                actions.append(lit)
    if not actions:
        sys.exit("gen-provider-contract: no literal action passed to "
                 "crip_progress_report() in cyanrip_main.c")
    return int(m.group(1)) // 1000, actions


def composed(text):
    """Reconstruct buffer-composed log lines.

    Returns [(emit_line, reaches_logfile, prefix, [parts], derived_ok)].
    derived_ok is False when the buffer's content cannot be derived -- the line
    still emits arbitrary text, and saying so is better than inventing a shape
    for it.

    Two shapes are read. The buffer is filled by snprintf in the emitting
    function; or it is filled by a named helper the emitting function calls as
    `helper(buf, sizeof(buf), ...)`, in which case the formats come from that
    helper's body, keyed on ITS parameter name.

    The second hop exists because `Cache probe:` was published as
    `Cache probe:    %s` and nothing else -- nine wordings a consumer could not
    see, in the document whose purpose is that the contract cannot describe
    behaviour we do not have. Platterpus found it from the other end (2026-08-14
    hand-off §5) and asked for a regeneration; a regeneration alone would have
    published the same `%s`, because the composer had never been able to reach
    through a helper.

    Bounded deliberately at ONE hop and at the first parameter. A composer that
    chases arbitrary call graphs would eventually attribute some other
    function's formats to this line, which is the defect this function already
    carries a scar from -- a same-named buffer in another function."""
    out = []
    for m in COMPOSED_EMIT.finditer(text):
        lit_m = COMPOSED_LIT.match(m.group("lit"))
        if not lit_m:
            continue
        prefix = lit_m.group(1).replace("\\n", "").replace("\\t", " ")
        buf = re.sub(r"\s+", "", m.group("buf"))
        emit_line = text[:m.start()].count("\n") + 1
        lo = func_start(text, m.start())

        # It must actually BE a buffer. Widening the emit regex to allow a
        # prefix also swept up every ordinary `"...%s\n", some_char_ptr` call
        # -- `cdio error: %s` with libcdio's message, `Invalid pregap action
        # %s` with the argv token. Those are complete literals already
        # published in P2, and filing them here as "not derivable" would have
        # added ten rows of noise saying nothing was hidden. A composed line's
        # buffer is a char array declared in the emitting function; that is
        # the discriminator, and it is read from the source rather than
        # guessed from the name.
        if not is_char_buffer(text, buf, lo, m.start()):
            continue

        parts = snprintf_parts(text, buf, lo, m.start())

        if not parts:
            fm = re.search(FILLED_BY.format(buf=re.escape(buf)),
                           text[lo:m.start()])
            if fm:
                fn = fm.group("fn")
                dm = re.search(FN_DEF.format(fn=re.escape(fn)), text, re.M)
                if dm:
                    body_lo = dm.end()
                    body_hi = next_func_start(text, body_lo)
                    parts = snprintf_parts(text, dm.group("param"),
                                           body_lo, body_hi)

        out.append((emit_line, m.group("target") != "NULL", prefix, parts,
                    bool(parts)))
    return out


def next_func_start(text, pos):
    """Offset of the next column-0 '}' after pos -- the end of the function
    whose body starts at pos. The mirror of func_start(), and the bound that
    stops a helper's formats bleeding into whatever is defined below it."""
    m = re.search(r"^\}", text[pos:], re.M)
    return pos + m.end() if m else len(text)


def joined(lit):
    return "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', lit))


# A LINE WRITTEN BY CONSECUTIVE CALLS IS ONE ROW.
#
# `.28`'s P2 and P5 listed libcdio's identify message, on the fatal path at
# cyanrip_main.c:394-398, as `cdio: \"` and, two lines down, a lone `\"`, with
# the message between them written by crip_log_library_text(). Platterpus's
# round 37 lap 5 S6: a consumer that builds a matcher from P5 cannot use a
# one-character row, which matches any line that starts with a quote, so they
# excluded it. Every row here is one call site, and the closing quote's call
# wrote no line of its own: it ended one. `.27` printed each of these lines
# with one call, `cdio: \"%s\"\n` and `cdio error: %s\n`, until 46cec2a1 wrote
# the message a line at a time so its values are escaped; the two `cdio
# error:` lines lost their `%s` the same way, their closing `\n` being no row.
#
# Found by structure, not by the wording: a cyanrip_log() whose format leaves
# its line open, then one or more calls, with the same target, to a function
# of the same file that writes only values (every format it logs is
# conversions and line breaks), then a cyanrip_log() to that target whose
# format ends the line. That is one row at the first call's site, each helper
# standing as `%s`, and the closing call has no row. A helper with words of
# its own is not composed, because the row would lack them.
CONVERSION = re.compile(
    r'%[-+ #0]*(?:\*|\d+)?(?:\.(?:\*|\d+))?(?:hh|h|ll|l|z|j|t|L)?'
    r'[diouxXeEfgGcsp%]')
VALUE_FN_DEF = re.compile(
    r'^(?:static\s+)?(?:inline\s+)?void\s+(?P<name>[A-Za-z_]\w*)\s*\('
    r'[^;{]*\)\s*\{', re.M)
HELPER_CALL = re.compile(
    r'\s*(?P<fn>[A-Za-z_]\w*)\s*\(\s*(?P<target>[A-Za-z_][A-Za-z0-9_>\-\.]*)'
    r'\s*,')


def _block_end(blank, brace):
    """Offset just past the brace that closes the one at `brace`, counted in
    text whose comments and literals are blanked, so a brace in a string
    does not count."""
    depth = 0
    for i in range(brace, len(blank)):
        if blank[i] == "{":
            depth += 1
        elif blank[i] == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    return len(blank)


def value_helpers(text, blank):
    """{name: spans_lines} for each function defined in `text` that logs and
    whose every format is conversions and line breaks only: what it writes is
    a value. spans_lines is true when a format ends a line, so the value can
    run over several."""
    out = {}
    for m in VALUE_FN_DEF.finditer(blank):
        brace = m.end() - 1
        body = text[brace:_block_end(blank, brace)]
        lits = [joined(c.group("lit")) for c in LOGCALL.finditer(body)]
        if not lits:
            continue
        if all(not CONVERSION.sub("", l).replace("\\n", "") for l in lits):
            out[m.group("name")] = any("\\n" in l for l in lits)
    return out


def continued_lines(text):
    """{open call's offset: (helper names, closing format, closing call's
    offset)} for each line this file writes with consecutive calls, as the
    note above describes."""
    blank = blank_noncode(text)
    helpers = value_helpers(text, blank)
    out = {}
    if not helpers:
        return out
    for m in LOGCALL.finditer(text):
        if joined(m.group("lit")).endswith("\\n"):
            continue
        pos = blank.find(";", m.end()) + 1
        names = []
        while pos:
            h = HELPER_CALL.match(blank, pos)
            if (not h or h.group("fn") not in helpers
                    or h.group("target") != m.group("target")):
                break
            names.append(h.group("fn"))
            pos = blank.find(";", h.end()) + 1
        if not names or not pos:
            continue
        c = LOGCALL.match(text, re.compile(r"\s*").match(text, pos).end())
        if not c or c.group("target") != m.group("target"):
            continue
        close = joined(c.group("lit"))
        if close.endswith("\\n"):
            out[m.start()] = (names, close, c.start())
    return out


def composed_calls():
    """[(file, line, [(helper, spans_lines)])] for every line written by
    consecutive calls, in file order: what P2 and P5 say about such rows."""
    out = []
    for name in sorted(os.listdir(SRC)):
        if not name.endswith((".c", ".h")):
            continue
        text = open(os.path.join(SRC, name), encoding="utf-8").read()
        helpers = value_helpers(text, blank_noncode(text))
        for start, (names, _close, _c) in sorted(continued_lines(text).items()):
            out.append((name, text[:start].count("\n") + 1,
                        [(n, helpers[n]) for n in names]))
    return out


def composed_calls_note():
    """The lines P2 and P5 print about rows composed from consecutive calls,
    wrapped as the prose around them is, or none when there are none. Sites
    whose lines are written by the same helpers share one clause."""
    rows = composed_calls()
    if not rows:
        return []
    groups = {}
    for name, line, helpers in rows:
        groups.setdefault(tuple(helpers), []).append(f"`{name}:{line}`")
    parts = []
    for helpers, sites in groups.items():
        where = (sites[0] if len(sites) == 1
                 else ", ".join(sites[:-1]) + " and " + sites[-1])
        hs = " and ".join(f"`{h}()`" for h, _ in helpers)
        spans = any(s for _, s in helpers)
        parts.append(f"{where}, whose `%s` is what {hs} writes"
                     + (", which can run over several lines" if spans else ""))
    text = ("**A line written by consecutive calls is one row**, at its first "
            "call's site: " + "; ".join(parts) + ". The call that ends the "
            "line has no row of its own.")
    return textwrap.wrap(text, width=79, break_long_words=False,
                         break_on_hyphens=False)


# THE THIRD TEST OF A FAILURE PATH, AND THE ONE THAT READS THE BLOCK AND NOT
# THE LINES BELOW IT. evidence()'s window stops at the next branch, which is
# right for a line that shares its block with whatever follows, and wrong for
# one whose own `if` block ends in a failing exit past a branch that leaves
# nowhere: `.40`'s next step under `Unable to init cddap context!` has the
# `if (msg)` that prints libcdio's text between it and its `return
# AVERROR(EINVAL);`, so it was in P2 and not in P5, where its three siblings
# are (Platterpus's round 47 lap 2 S14). A block that ends so is a failure path
# for every line in it, whatever stands between.
#
# Two shapes, and no list of names:
# - the line is in an `if` or `else` block, however deep, whose last statement
#   ends the function or the process as a failure. The climb stops at a loop, a
#   switch or a function, and at a block that leaves any other way;
# - the line is in a `void` function every call of which is on such a path, or
#   in another such function. `crip_setup_failed()` is one.
BLOCK_LEAVES = re.compile(r"\b(?:return|goto|break|continue|exit)\b")
VOID_FN_DEF = re.compile(
    r"^(?:static\s+)?(?:inline\s+)?void\s+(?P<name>[A-Za-z_]\w*)\s*\("
    r"[^;{}]*\)\s*\{", re.M)


@functools.lru_cache(maxsize=None)
def _ends_failing():
    """The mechanisms that end the function or the process, as one regex."""
    return re.compile("|".join(pat for pat, _label, effect in fail_mechanisms()
                               if effect.startswith("**ends")))


def _enclosing(blank, pos):
    """Offset of the brace that opens the block holding `pos`, or None."""
    depth = 0
    for i in range(pos - 1, -1, -1):
        if blank[i] == "}":
            depth += 1
        elif blank[i] == "{":
            if depth == 0:
                return i
            depth -= 1
    return None


def _is_guarded(blank, brace):
    """True when the block opened at `brace` belongs to an `if` or an `else`."""
    before = blank[:brace].rstrip()
    if re.search(r"\belse$", before):
        return True
    if not before.endswith(")"):
        return False
    depth = 0
    for i in range(len(before) - 1, -1, -1):
        if before[i] == ")":
            depth += 1
        elif before[i] == "(":
            depth -= 1
            if depth == 0:
                return bool(re.search(r"\bif\s*$", before[:i]))
    return False


def _last_statement(blank, brace, end):
    """The last statement directly in the block, or "" where it ends in a
    nested block, which may or may not run."""
    body = blank[brace + 1:end - 1].rstrip()
    if not body.endswith(";"):
        return ""
    depth = 0
    for i in range(len(body) - 2, -1, -1):
        if body[i] in ")]":
            depth += 1
        elif body[i] in "([":
            depth -= 1
        elif depth == 0 and body[i] in ";{}":
            return body[i + 1:].strip()
    return body.strip()


def block_ends_failing(blank, pos):
    """True when an `if` block holding `pos` ends in a failing exit."""
    while True:
        brace = _enclosing(blank, pos)
        if brace is None or not _is_guarded(blank, brace):
            return False
        last = _last_statement(blank, brace, _block_end(blank, brace))
        if _ends_failing().match(last):
            return True
        if BLOCK_LEAVES.match(last):
            return False
        pos = brace


def failing_helpers(blanks):
    """{(file, name): (start, end)} of each `void` function whose every call,
    in any file, is on a failing path. `blanks` maps a file's name to its text
    with comments and literals blanked. One whose name appears anywhere but in
    a call or a prototype is left out: its address may be taken."""
    defs, calls = {}, {}
    for name, blank in blanks.items():
        for m in VOID_FN_DEF.finditer(blank):
            defs[(name, m.group("name"))] = (
                m.start("name"), _block_end(blank, m.end() - 1))
    for (name, fn), (start, _end) in defs.items():
        sites = []
        for other, blank in blanks.items():
            for m in re.finditer(rf"\b{fn}\b", blank):
                if (other, m.start()) == (name, start):
                    continue
                line = blank[blank.rfind("\n", 0, m.start()) + 1:m.start()]
                if re.fullmatch(r"\s*(?:static\s+)?(?:inline\s+)?void\s+", line):
                    continue
                sites.append((other, m.start())
                             if re.match(r"\s*\(", blank[m.end():]) else None)
        calls[(name, fn)] = sites
    failing = {}
    while True:
        more = {key: defs[key] for key, sites in calls.items()
                if key not in failing and sites and all(
                    site and (block_ends_failing(blanks[site[0]], site[1])
                              or in_failing_helper(failing, *site))
                    for site in sites)}
        if not more:
            return failing
        failing.update(more)


def in_failing_helper(failing, name, pos):
    return any(name == fname and start <= pos < end
               for (fname, _fn), (start, end) in failing.items())


def evidence(text, end, msg, on_failing_path=False):
    """Why this message is believed to be reachable on a failure path.

    Returns "both", "control flow", "wording", or None. Two independent tests,
    reported separately rather than OR-ed into a bare verdict, so a consumer can
    see which ones rest on the weaker of the two. `on_failing_path` is what
    block_ends_failing() and failing_helpers() read of the call's place.
    """
    window = text[end:end + FAIL_PATH_WINDOW]

    # Trim at the next branch or log call, so this call is only credited with an
    # exit that is actually its own.
    cut = NEXT_BRANCH.search(window)
    if cut:
        window = window[:cut.start()]

    by_flow = on_failing_path or bool(fail_path().search(window))
    by_word = any(msg.startswith(p) for p in DIAGNOSTIC_PREFIXES)

    g = GOTO_ANY.search(window)
    label = g.group(1) if g else None
    if label in GOTO_FATAL:
        by_flow, label = True, None

    if by_flow and by_word:
        return "both"
    if by_flow:
        return "control flow"
    if label and by_word:
        return f"wording + goto {label}"
    if label:
        return f"goto {label}"
    if by_word:
        return "wording"
    return None


TERNARY_LABEL = re.compile(
    r'\s*,\s*[^,()]*?\?\s*(?P<a>"(?:[^"\\]|\\.)*")\s*:\s*(?P<b>"(?:[^"\\]|\\.)*")')


def label_variants(text, end, fmt):
    """Expand a leading `%s` fed by a ternary of two string literals.

    `cyanrip_log(ctx, 0, "%s%c%i %s\\n", cond ? "Underread:      " :
    "Overread:       ", ...)` publishes as `%s%c%i %s`, which pins no text at
    all -- and `Overread:` is a line Platterpus keys on. The label is a
    compile-time literal in the source; enumerating both arms states what the
    line can say instead of leaving a row whose label is a conversion.

    Returns [] when the shape does not apply, so nothing is invented for a `%s`
    fed by a variable."""
    if not fmt.startswith("%s"):
        return []
    m = TERNARY_LABEL.match(text, end)
    if not m:
        return []
    tail = fmt[2:]
    return [joined(m.group("a")) + tail, joined(m.group("b")) + tail]


def wrapper_macros(text):
    """Names of function-like macros in `text` that wrap cyanrip_log() with
    their own first parameter as the format."""
    out = []
    for m in WRAPPER_DEF.finditer(text):
        body = m.group("rest")
        if re.search(r'cyanrip_log\s*\([^;]*?\b' + re.escape(m.group("fmt")) +
                     r'\b', body, re.S):
            out.append(m.group("name"))
    return out


def object_macros():
    """Every `#define NAME "literal"` in the tree, by name.

    Tree-wide rather than per-file on purpose: CRIP_LOG_FUN512_MARKER is
    defined in fun512.h and used in cyanrip_log.c, and a per-file table would
    have resolved neither."""
    out = {}
    for name in sorted(os.listdir(SRC)):
        if name.endswith((".c", ".h")):
            text = open(os.path.join(SRC, name), encoding="utf-8").read()
            for m in OBJ_MACRO.finditer(text):
                out[m.group("name")] = m.group("val")
    return out


def collect():
    """Walk every log call site. Returns (stable, unstable, fatal)."""
    stable, unstable, fatal = [], [], []
    macros = object_macros()
    blanks = {name: blank_noncode(open(os.path.join(SRC, name),
                                       encoding="utf-8").read())
              for name in sorted(os.listdir(SRC)) if name.endswith((".c", ".h"))}
    failing = failing_helpers(blanks)

    def fails(name, pos):
        return (block_ends_failing(blanks[name], pos)
                or in_failing_helper(failing, name, pos))

    for name in sorted(os.listdir(SRC)):
        if not name.endswith((".c", ".h")):
            continue
        path = os.path.join(SRC, name)
        text = open(path, encoding="utf-8").read()

        # Written straight to the logfile: reaches the logfile and NOT stdout.
        for m in LOGFILECALL.finditer(text):
            raw = splice_inttypes(text, m.end("lit"), joined(m.group("lit")))
            if m.group("macro"):
                key = m.group("macro").strip()
                if key not in macros:
                    # Publishing the tail alone would be a format missing its
                    # own label -- worse than omitting the row, because it
                    # looks complete.
                    continue
                raw = macros[key] + raw
            line = text[:m.start()].count("\n") + 1
            s = render_literal(raw)
            if not s:
                continue
            rec = (name, line, s, True)
            if any(u in s for u in UNSTABLE_SUBSTRINGS):
                unstable.append(rec)
            else:
                stable.append(rec)

        continued = continued_lines(text)
        closers = {c for _n, _f, c in continued.values()}
        for m in LOGCALL.finditer(text):
            if m.start() in closers:
                continue
            raw = splice_inttypes(text, m.end("lit"), joined(m.group("lit")))
            if m.start() in continued:
                names, close, _c = continued[m.start()]
                raw += "%s" * len(names) + close
            line = text[:m.start()].count("\n") + 1
            to_log = m.group("target") != "NULL"
            s = render_literal(raw)
            if not s:
                continue
            # A leading `%s` fed by a ternary of two literals publishes as a
            # conversion and pins nothing; enumerate the arms instead.
            variants = label_variants(text, m.end("lit"), s) or [s]
            for v in variants:
                rec = (name, line, v, to_log)
                if any(u in v for u in UNSTABLE_SUBSTRINGS) or not to_log:
                    unstable.append(rec)
                else:
                    stable.append(rec)
            ev = evidence(text, m.end(), s, fails(name, m.start()))
            if ev:
                fatal.append((name, line, s, to_log, ev))

        # Sites that reach cyanrip_log() through a wrapper macro. The target is
        # the macro's, not the call site's, so `to_log` is read from the macro
        # body once rather than guessed per site.
        for wname in wrapper_macros(text):
            wdef = re.search(r'^#define\s+' + wname + r'\b((?:.*\\\n)*.*)',
                             text, re.M)
            wraps_ctx = bool(wdef and re.search(
                r'cyanrip_log\s*\(\s*(?!NULL)[A-Za-z_]', wdef.group(1)))
            wcall = re.compile(r'\b' + wname +
                               r'\s*\(\s*(?P<lit>"(?:[^"\\]|\\.)*"'
                               r'(?:\s*"(?:[^"\\]|\\.)*")*)', re.S)
            for m in wcall.finditer(text):
                if wdef and wdef.start() <= m.start() <= wdef.end():
                    continue
                raw = splice_inttypes(text, m.end("lit"),
                                      joined(m.group("lit")))
                line = text[:m.start()].count("\n") + 1
                s = render_literal(raw)
                if not s:
                    continue
                rec = (name, line, s, wraps_ctx)
                if any(u in s for u in UNSTABLE_SUBSTRINGS) or not wraps_ctx:
                    unstable.append(rec)
                else:
                    stable.append(rec)

        for m in GENOPTCALL.finditer(text):
            raw = splice_inttypes(text, m.end("lit"), joined(m.group("lit")))
            line = text[:m.start()].count("\n") + 1
            s = render_literal(raw)
            if not s:
                continue
            # Routed through cyanrip_vlog() by crip_genopt_log(), so it reaches
            # the logfile exactly as any other message does. Every one of them
            # is an argument-parsing failure and genopt returns non-zero, so
            # they are fatal by construction rather than by classification --
            # which is why they carry their own evidence value rather than
            # going through evidence(), whose heuristics are written for
            # cyanrip's own control flow and do not describe a macro body.
            # INFO-level genopt output is --help, which P1 already derives by
            # running the binary. Publishing its fragments in P2 as well would
            # commit us to not rewording text we do not own and did not write,
            # and P2 is exactly the set of lines we undertake not to reword.
            if m.group("level") == "GEN_OPT_LOG_ERROR":
                stable.append((name, line, s, True))
            else:
                unstable.append((name, line, s, True))
            # Only the ERROR level is a failure. GEN_OPT_LOG also prints --help,
            # and filing help text as a fatal message is the same defect as the
            # classifier that once filed "Opening drive..." as one: a line
            # inheriting a neighbour's meaning because the test was too coarse.
            if m.group("level") == "GEN_OPT_LOG_ERROR":
                fatal.append((name, line, s, True, "genopt"))

        for m in STDERRCALL.finditer(text):
            raw = splice_inttypes(text, m.end("lit"), joined(m.group("lit")))
            line = text[:m.start()].count("\n") + 1
            s = render_literal(raw)
            if not s:
                continue
            ev = evidence(text, m.end(), s, fails(name, m.start()))
            if ev:
                fatal.append((name, line, s, False, ev))

    return stable, unstable, fatal


def flags(binary):
    """Every flag, from the binary's own --help so it cannot drift from reality.

    A LONG-ONLY OPTION HAS NO "(-x)" AND IS STILL A FLAG. This used to require
    the short letter, so every long-only option vanished from a table that
    calls itself every flag: --acoustid-key from the upstream merge on, and on
    2026-10-12, when the fork's own four letters were retired, --consumer,
    --diagnostics, --stall-secs and --cache-probe with it, though a consumer
    reads P1 for --consumer by name. Its Short cell says `none`.

    --help is read by tools/cyanrip_help.py, the one reader of its layout:
    since `.37` each option's words are on the lines under it (round 44 lap 3
    S26).
    """
    # 60 s, as this file's other runs of the binary have: --help prints and
    # exits, reading no drive.
    out = subprocess.run([binary, "--help"], capture_output=True, text=True,
                         encoding="utf-8", timeout=60).stdout
    try:
        rows = cyanrip_help.options(out)
    except ValueError as e:
        raise SystemExit(f"{binary} --help not read: {e}")
    # (section, short, long, words): the order every caller here unpacks
    return [(sec, short, long, words) for sec, long, short, words in rows]



# ---------------------------------------------------------------------------
# PROVIDER-CONTRACT.json (US-10, our round 44 lap 3 S15): P1 for a program.
#
# `seam-commands.md` §4 NEED 1 asked for each argument's type, and §5 WANT 1
# for a contract a program can read; P1 gives a person only the letter and
# the words. One entry per option in --help's order, from three sources, each
# the one that decides its field: --help for the option, its letter, its
# words and its default as printed; each option's GEN_OPT_ONE/GEN_OPT_ARR
# declaration in src/cyanrip_main.c for its type, whether it takes a value
# and its range; and `docs/seam-commands.md`'s three tables for its path,
# rip (§1), probe (§2) or other (§1b). An option any source lacks stops the
# generator, so the file cannot describe an option by a guess.
# ---------------------------------------------------------------------------

CONTRACT_JSON_VERSION = 1
JSON_TYPE = {"bool": "bool", "int32_t": "int", "int16_t": "int",
             "uint32_t": "uint", "uint16_t": "uint", "float": "float",
             "double": "float", "char *": "string"}
# <stdint.h>'s, which the declarations use by name
STDINT = {"INT32_MAX": 2**31 - 1, "INT32_MIN": -2**31, "UINT32_MAX": 2**32 - 1,
          "INT16_MAX": 2**15 - 1, "INT16_MIN": -2**15, "UINT16_MAX": 2**16 - 1}
INT_MACRO = re.compile(r"^#define\s+(?P<name>[A-Z_][A-Z0-9_]*)\s+(?P<val>[^\n/]+?)\s*(?:/[/*].*)?$",
                       re.M)


def macro_args(text, open_paren):
    """The comma-separated arguments of the call whose '(' is at open_paren,
    with strings, character literals and nested parentheses kept whole."""
    out, cur, depth, i = [], "", 0, open_paren
    while i < len(text):
        ch = text[i]
        if ch in "\"'":
            j = i + 1
            while text[j] != ch:
                j += 2 if text[j] == "\\" else 1
            cur += text[i:j + 1]
            i = j + 1
            continue
        if ch == "(":
            depth += 1
            if depth > 1:
                cur += ch
        elif ch == ")":
            depth -= 1
            if depth == 0:
                out.append(cur.strip())
                return out
            cur += ch
        elif ch == "," and depth == 1:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
        i += 1
    raise SystemExit("an option declaration does not close")


def const_value(expr, macros):
    """A declaration's numeric bound as a number: literals, the tree's
    integer #defines and <stdint.h>'s limits, with + - * / and parentheses.
    Anything else stops the generator rather than be published as a guess."""
    import ast
    expr = re.sub(r"(\d)[fFuUlL]+\b", r"\1", expr.strip())

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.Name):
            if n.id in STDINT:
                return STDINT[n.id]
            if n.id in macros:
                return const_value(macros[n.id], macros)
            raise SystemExit(f"option range names {n.id}, which no #define gives")
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = ev(n.left), ev(n.right)
            return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b,
                    ast.Div: a / b}[type(n.op)]
        raise SystemExit(f"option range {expr!r} is not a constant this reads")
    return ev(ast.parse(expr, mode="eval"))


def option_decls():
    """{"--long": {"ctype", "takes_value", "range"}} from each declaration."""
    macros = {}
    for name in sorted(os.listdir(SRC)):
        if name.endswith(".h"):
            text = open(os.path.join(SRC, name), encoding="utf-8").read()
            for m in INT_MACRO.finditer(text):
                macros.setdefault(m.group("name"), m.group("val"))
    text = open(os.path.join(SRC, "cyanrip_main.c"), encoding="utf-8").read()
    out = {}
    for m in re.finditer(r"\bGEN_OPT_(ONE|ARR)\(", text):
        a = macro_args(text, m.end() - 1)
        ctype, name = a[1], a[2]
        if m.group(1) == "ONE":
            takes = a[4] != "0"
        else:
            takes = True   # an array option always takes its values
        lo, hi = a[7], a[8]
        rng = None
        if JSON_TYPE.get(ctype) in ("int", "uint", "float") and not (
                lo.strip() in ("0", "0.0f") and hi.strip() in ("0", "0.0f")):
            rng = [const_value(lo, macros), const_value(hi, macros)]
        out["--" + name.replace("_", "-")] = {"ctype": ctype, "takes_value": takes,
                                              "range": rng}
    return out


def seam_paths(rows):
    """{"--long": "rip" | "probe" | "other"}, from `seam-commands.md`'s §1,
    §2 and §1b tables; a flag cell may give the letter, the long name or
    both. An option in two tables, or in none, stops the generator."""
    short2long = {s: l for _, s, l, _ in rows if s}
    # Beside SRC, so a caller that points SRC at the tree reads this tree's
    text = open(os.path.join(os.path.dirname(os.path.abspath(SRC)), "docs",
                             "seam-commands.md"), encoding="utf-8").read()
    out = {}
    for path, heading in (("rip", r"^## 1\. "), ("other", r"^## 1b\. "),
                          ("probe", r"^## 2\. ")):
        m = re.search(heading, text, re.M)
        if not m:
            raise SystemExit(f"seam-commands.md has no section matching {heading!r}")
        body = text[m.end():]
        nxt = re.search(r"^## ", body, re.M)
        body = body[:nxt.start()] if nxt else body
        for cell in re.findall(r"^\| (`[^|]*`) \|", body, re.M):
            for f in re.findall(r"`(-[^`]+)`", cell):
                long = f if f.startswith("--") else short2long.get(f)
                if long is None:
                    continue
                if out.setdefault(long, path) != path:
                    raise SystemExit(f"{long} is in seam-commands.md's {out[long]} "
                                     f"and {path} tables")
    return out


def contract_json(binary):
    """PROVIDER-CONTRACT.json's text: P1 with each option's type, value,
    range, default, path and help, in --help's order."""
    import json
    rows = flags(binary)
    decls = option_decls()
    paths = seam_paths(rows)
    banner = version(binary)
    m = re.match(r"cyanrip (?P<v>\S+) \((?P<tag>[^)]*)\)", banner)
    if not m:
        raise SystemExit(f"--version printed {banner!r}, not cyanrip's banner")
    commit = m.group("tag").rsplit("-g", 1)[-1]
    options = []
    for _, short, long, desc in rows:
        d = re.search(r" \(default: (.*)\)$", desc)
        default = d.group(1) if d else None
        help_text = desc[:d.start()] if d else desc
        if long in ("--help", "--version"):
            # genopt's own two, which take nothing and are declared by
            # GEN_OPT_INIT, not by a declaration of ours
            decl = {"ctype": "bool", "takes_value": False, "range": None}
        else:
            decl = decls.get(long)
        if decl is None:
            raise SystemExit(f"{long} is in --help but no declaration in "
                             "src/cyanrip_main.c gives it")
        if long not in paths:
            raise SystemExit(f"{long} is in no table of docs/seam-commands.md")
        options.append({
            "long": long,
            "short": short[1:] if short else None,
            "takes_value": decl["takes_value"],
            "type": JSON_TYPE[decl["ctype"]],
            "range": decl["range"],
            "default": default,
            "path": paths[long],
            "help": help_text,
        })
    doc = {"contract": CONTRACT_JSON_VERSION,
           "generated_from": {"version": m.group("v"), "commit": commit},
           "options": options}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def blank_noncode(text):
    """Comments and string literals replaced by spaces, newlines preserved.

    A grep hit is not a fact, and this file has already shipped two findings
    that were prose: a function name matched inside a TODO, and a search for
    cache handling matched a comment written an hour earlier. Scanning for
    `return` or `exit(` in a file whose comments DISCUSS returns and exits will
    find them there -- the first run of exit_surface() reported three phantom
    paths, every one of them a sentence explaining the real code beside it.

    Line numbers must survive, because every citation in this document is a
    file:line. So content is replaced rather than removed.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def enum_values():
    """Every enumerator in src/*.h that has an explicit integer initialiser,
    with the trailing comment on its line.

    Only explicit initialisers, on purpose. Implicit successors would have to be
    counted through the enum, and a miscount there produces a *plausible* wrong
    number in a document whose whole job is not doing that. Every exit code this
    program returns is explicitly valued (see CRIPLogVerifyExit in fun512.h), so
    the restriction costs nothing and an enumerator that stops being explicit
    shows up as unresolved rather than as a guess.

    The comment is captured because for the exit codes it IS the meaning, in the
    source, next to the value -- which is the only place a meaning can be
    derived from rather than editorialised into this file.
    """
    out = {}
    for name in sorted(os.listdir(SRC)):
        if not name.endswith(".h"):
            continue
        path = os.path.join(SRC, name)
        for i, line in enumerate(open(path, encoding="utf-8"), 1):
            m = re.match(r"\s*([A-Z][A-Z0-9_]*)\s*=\s*(-?\d+)\s*,?"
                         r"\s*(?:/\*\s*(.*?)\s*\*/)?\s*$", line)
            if m:
                out[m.group(1)] = (int(m.group(2)), m.group(3) or "",
                                   f"{name}:{i}")
    return out


def _fn_body(text, signature_re):
    """The text of the first function whose signature matches, brace-balanced.

    Brace counting rather than a regex to the next "^}": cyanrip_run() contains
    nested blocks at column 0 in no case today, but a function that gained one
    would silently truncate the body and drop every return past it -- which is
    the failure mode that makes a derivation quietly incomplete.
    """
    m = signature_re.search(text)
    if not m:
        return None, 0
    start = text.index("{", m.start())
    depth, i = 0, start
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1], text[:start].count("\n") + 1
        i += 1
    return text[start:], text[:start].count("\n") + 1


def exit_surface():
    """Every distinct process exit value, and every path we could NOT resolve.

    WHY THIS IS NOT A LIST OF DIGITS ANY MORE. The previous version scanned for
    `exit\\((\\d+)\\)` across src/*.c and for `^\\s*return (\\d+);` inside main().
    Both halves were wrong in the same direction:

      * main() does not return a literal. It returns `rc`, which is
        cyanrip_run()'s value, so every real exit code was out of scope.
      * the codes are not literals. --verify-log returns CRIP_LOG_EXIT_VALID and
        a variable `ec` assigned from four more enumerators.

    So it reported `1` while the binary returned 0, 1, 2, 3, 4 and 5 -- and the
    P4 table above it was hardcoded prose saying "1, Every failure, without
    exception", which is a hand-written claim inside a generated document, the
    exact defect this file exists to prevent. Platterpus found it in round 12
    lap 2 §E1 by reading the delivered contract against our own lap.

    HOW IT DERIVES NOW. Start at main()/wmain(); follow `return <var>;` one hop
    to the function that assigned it; enumerate every `return <expr>;` in the
    functions so reached, plus every exit()/_exit() call anywhere in src/. An
    expression that is a literal or a known enumerator resolves to a value; an
    expression that is a variable resolves to every value assigned to that
    variable inside the same function. Anything left over is REPORTED, with
    file:line, rather than dropped -- an exit path we cannot read is a fact a
    consumer needs, and silently omitting it is how a contract comes to describe
    a program that does not exist.

    Two shapes beyond those, both from round 35's exit classes (our lap 7
    S19, Platterpus's lap 8 S9), and each resolved only as far as the source
    says, never guessed past:

      * `ENUM + <variable>` -- `CRIP_EXIT_SIGNAL_BASE + quit_signal` -- is a
        value per signal, so it resolves to the enumerator's value and the
        variable's NAME, reported as `128 + quit_signal`, not as one number.
      * a variable assigned from a context field, `x = ctx->field;`, resolves
        to every enumerator or literal assigned to `->field` anywhere in src/,
        each with where it was assigned: the class is set where a failure
        happens, which is several functions away from the return.

    Returns (resolved, unresolved, chain):
      resolved   {int or "BASE + var": [evidence strings]}
      unresolved [(where, expression)]
      chain      the functions followed, in order, so a reader can check the
                 hop rather than trust it.
    """
    enums = enum_values()
    resolved, unresolved, chain = {}, [], []

    def note(value, where):
        resolved.setdefault(value, []).append(where)

    def field_values(field, where, expr):
        """Every value assigned to `->field` in src/*.c, or False if any
        assignment is not a literal or a known enumerator."""
        found = []
        for name in sorted(os.listdir(SRC)):
            if not name.endswith(".c"):
                continue
            text = blank_noncode(open(os.path.join(SRC, name), encoding="utf-8").read())
            for i, line in enumerate(text.splitlines(), 1):
                for m in re.finditer(rf"->{re.escape(field)}\s*=\s*([^;=]+);", line):
                    v = m.group(1).strip()
                    if re.fullmatch(r"-?\d+", v):
                        found.append((int(v), f"{where} (via `{expr}`, {name}:{i})"))
                    elif v in enums:
                        found.append((enums[v][0], f"{where} (via `{expr}` = `{v}`, {name}:{i})"))
                    else:
                        return False
        return found

    def resolve(expr, where, body):
        """expr -> value(s), or record it as unresolved."""
        expr = " ".join(expr.split())
        if re.fullmatch(r"-?\d+", expr):
            note(int(expr), where)
            return
        plus = re.fullmatch(r"([A-Z][A-Z0-9_]*)\s*\+\s*([a-z_][a-z0-9_]*)", expr)
        if plus and plus.group(1) in enums:
            note(f"{enums[plus.group(1)][0]} + {plus.group(2)}",
                 f"{where} (`{plus.group(1)}` + `{plus.group(2)}`)")
            return
        # `cond ? A : B` where both arms are constants. Resolved rather than
        # reported, because this IS the normal rip's exit -- `(err_cnt ||
        # fatal_abort) ? 1 : 0` -- and a contract that files the program's main
        # exit path under "could not resolve" is describing a different program.
        # Only when BOTH arms resolve: one unreadable arm makes the whole
        # expression unreadable, and half an answer here is worse than none.
        tern = re.fullmatch(r".+\?\s*([^:?]+?)\s*:\s*([^:?]+?)\s*", expr)
        if tern:
            arms = [a.strip() for a in tern.groups()]
            vals = [int(a) if re.fullmatch(r"-?\d+", a)
                    else (enums[a][0] if a in enums else None) for a in arms]
            if all(v is not None for v in vals):
                for v in vals:
                    note(v, f"{where} (ternary)")
                return
        if expr in enums:
            note(enums[expr][0], f"{where} (`{expr}`)")
            return
        # A bare identifier: every value assigned to it in this function. Bounded
        # to the function on purpose -- following it further would be a dataflow
        # analysis, and a wrong one would be indistinguishable from a right one
        # in the output.
        if re.fullmatch(r"[a-z_][a-z0-9_]*", expr) and body is not None:
            # The variable itself, never a field of the same name: `x =` and
            # not `ctx->x =`, which the field scan below accounts for once.
            hits = re.findall(rf"(?<![\w.>]){re.escape(expr)}\s*=\s*([^;=][^;]*);", body)
            if hits:
                for h in hits:
                    h = h.strip()
                    fld = re.fullmatch(r"[a-z_][a-z0-9_]*->([a-z_][a-z0-9_]*)", h)
                    vals = field_values(fld.group(1), where, expr) if fld else None
                    if re.fullmatch(r"-?\d+", h):
                        note(int(h), f"{where} (via `{expr}`)")
                    elif h in enums:
                        note(enums[h][0], f"{where} (via `{expr}` = `{h}`)")
                    elif vals:
                        for v, ev in vals:
                            note(v, ev)
                    else:
                        unresolved.append((where, f"{expr} = {h}"))
                return
        unresolved.append((where, expr))

    main_src = blank_noncode(
        open(os.path.join(SRC, "cyanrip_main.c"), encoding="utf-8").read())

    # The entry points, and one hop from each. wmain() is the Windows entry
    # point and is compiled instead of main() there, so both are followed.
    frontier = [(re.compile(r"^int\s+(?:w)?main\s*\(", re.M), "main()")]
    seen = set()
    for _ in range(4):                       # depth cap, stated rather than felt
        if not frontier:
            break
        sig, fname = frontier.pop(0)
        body, first_line = _fn_body(main_src, sig)
        if body is None:
            continue
        if fname in seen:
            continue
        seen.add(fname)
        chain.append(fname)

        for m in re.finditer(r"\breturn\s+([^;]+);", body):
            expr = m.group(1).strip()
            line = first_line + body[:m.start()].count("\n")
            where = f"cyanrip_main.c:{line}"
            # `return <var>;` where <var> was assigned from a call: follow the
            # call rather than the variable, one hop.
            call = re.search(rf"\b{re.escape(expr)}\s*=\s*([a-z_][a-z0-9_]*)\s*\(",
                             body) if re.fullmatch(r"[a-z_][a-z0-9_]*", expr) else None
            if call:
                frontier.append(
                    (re.compile(rf"^(?:static\s+)?int\s+{call.group(1)}\s*\(",
                                re.M), f"{call.group(1)}()"))
                continue
            resolve(expr, where, body)

    # exit()/_exit() anywhere. Headers included: genopt.h is a header and carries
    # argument-parsing failures, and scanning only .c is how the old version
    # would have missed them had they been there.
    for name in sorted(os.listdir(SRC)):
        if not name.endswith((".c", ".h")):
            continue
        path = os.path.join(SRC, name)
        text = blank_noncode(open(path, encoding="utf-8").read())
        for i, line in enumerate(text.splitlines(), 1):
            for m in re.finditer(r"\b_?exit\s*\(\s*([^)]+?)\s*\)", line):
                resolve(m.group(1), f"{name}:{i}", None)

    return resolved, unresolved, chain


# The build tag inside the banner. Normalised in --check ONLY, never in the
# written file, and the split is the whole point of E3's fix.
BUILD_TAG = re.compile(r"-g[0-9a-f]{7,40}\)")


def md_cell(s):
    """A string safe to drop into a GFM table cell.

    `|` is one of the ten characters the substitution table names, and an
    unescaped one splits the row -- P7b rendered its `|` row with two extra
    columns, silently, because a pipe inside a code span is still a pipe to
    the table parser. Backslash-escaping is the only thing GFM honours here.
    """
    return s.replace("|", "\\|")


def c_char(lit):
    """The character a C single-quoted literal denotes.

    The table's `from` column contains `'\\\\'` and its `to` column `'\\''`, and
    printing those verbatim into the contract would publish the C escape rather
    than the character -- a consumer matching on it would look for a backslash
    followed by a quote. Unknown escapes are returned unchanged rather than
    guessed at, so a new one shows up as itself instead of as a wrong glyph.
    """
    return {"\\\\": "\\", "\\'": "'", "\\\"": "\"",
            "\\n": "\n", "\\t": "\t", "\\r": "\r",
            "\\0": "\0"}.get(lit, lit)


def sanitize_table():
    """Rows of `crip_char_replacement[]` in src/naming.c, in table order.

    Derived from the initialiser rather than transcribed. This table IS the
    answer to "what does -T do to a filename", and a hand-copied second copy of
    it inside a generated document is the exact defect this generator exists to
    prevent -- it would look authoritative and rot the first time a row moved.

    Returns (rows, unresolved). A row is (index, from_char, to_char, to_utf8,
    availability_macro). Anything in the initialiser that does not parse is
    REPORTED rather than dropped: a substitution we cannot read is a fact the
    consumer needs.
    """
    text = open(os.path.join(SRC, "naming.c"), encoding="utf-8").read()
    m = re.search(r"crip_char_replacement\[\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        return [], ["crip_char_replacement[] initialiser not found in naming.c"]
    base = text[:m.start(1)].count("\n") + 1
    rows, unresolved = [], []
    idx = 0
    for off, raw in enumerate(m.group(1).splitlines()):
        s = raw.strip()
        if not s or s.startswith("/*") or s.startswith("*"):
            continue
        if re.match(r"\{\s*0\s*\}\s*,?$", s):          # the terminator
            continue
        r = re.match(r"\{\s*'(\\?.)'\s*,\s*'(\\?.)'\s*,\s*\"(.*?)\"\s*,"
                     r"\s*(\w+)\s*\}\s*,?$", s)
        if r:
            rows.append((idx, r.group(1), r.group(2), r.group(3), r.group(4)))
            idx += 1
        else:
            unresolved.append(f"naming.c:{base + off}: {s}")
    return rows, unresolved


def sanitize_modes():
    """The four -T spellings, the enum constant each selects, the default, and
    which constants take the OS-availability path and which glyph field.

    Every part of this is read from control flow rather than from the help
    text: the help string lists the spellings but says nothing about what any
    of them does, and it is the *behaviour* Platterpus has to reproduce.
    """
    naming = blank_noncode(
        open(os.path.join(SRC, "naming.c"), encoding="utf-8").read())
    # The spellings ARE string literals, so this one derivation has to read the
    # raw text -- blank_noncode() would erase the very thing being extracted.
    # It is anchored on `strcmp(sanitize, ...)` followed by the assignment, so
    # a mention of "unicode" in a comment cannot contribute a spelling: a
    # comment does not contain that call shape.
    raw_main = open(os.path.join(SRC, "cyanrip_main.c"), encoding="utf-8").read()

    unresolved = []

    # -T "<spelling>" -> enum constant, from the strcmp chain.
    spellings = re.findall(
        r'strcmp\(\s*sanitize\s*,\s*"([^"]+)"\s*\)\s*\)\s*'
        r'settings\.sanitize_method\s*=\s*(\w+)\s*;', raw_main)
    if not spellings:
        unresolved.append("cyanrip_main.c: -T strcmp chain not found")

    # The default: the one assignment that is not part of the strcmp chain.
    default, default_at = None, None
    for i, line in enumerate(raw_main.splitlines(), 1):
        m = re.match(r"\s*settings\.sanitize_method\s*=\s*(\w+)\s*;\s*$", line)
        if m:
            if default is not None:
                unresolved.append(
                    f"cyanrip_main.c:{i}: a second unconditional default "
                    f"({m.group(1)}) -- two declarations are ambiguous, not "
                    f"'the first one'")
            default, default_at = m.group(1), i

    # Which constants take the availability path.
    m = re.search(r"int\s+os_sanitize\s*=\s*(.*?);", naming, re.S)
    os_modes = set(re.findall(r"==\s*(\w+)", m.group(1))) if m else set()
    if not m:
        unresolved.append("naming.c: os_sanitize expression not found")

    # Which constants emit rep->to, and which emit rep->to_u. Derived from the
    # branch that actually writes, not from the constant's name -- CRIP_
    # SANITIZE_OS_SIMPLE reads like "simple" but nothing guarantees the source
    # agrees, and a contract that assumes it is guessing.
    glyph = {}
    for cond, body in re.findall(
            r"if\s*\((ctx->settings\.sanitize_method[^{]*?)\)\s*\{(.*?)\n\s*\}",
            naming, re.S):
        field = None
        if re.search(r"rep->to_u", body):
            field = "to_u"
        elif re.search(r"rep->to\b", body):
            field = "to"
        if field:
            for c in re.findall(r"==\s*(\w+)", cond):
                glyph[c] = field

    modes = []
    for spelling, const in spellings:
        if const not in glyph:
            unresolved.append(
                f"naming.c: no branch in crip_bprint_sanitize() writes a glyph "
                f"for {const}")
        modes.append((spelling, const, const in os_modes, glyph.get(const)))
    return modes, default, default_at, unresolved


def sanitize_availability():
    """HAS_* macro values by platform, from src/os_compat.h's own #if structure.

    Reported as a structure rather than as "this build's values" on purpose:
    this generator runs on one platform and the contract describes the program,
    so collapsing the conditional into whatever the build machine happens to be
    would state a per-OS fact at the scope of a single OS. Both branches are
    emitted and the reader picks their own.

    Returns (overrides, defaults, unread):
      overrides  {condition: {macro: (value, line)}}
      defaults   {macro: (value, comment, line)}
      unread     macros defined here that no file reads
    """
    path = os.path.join(SRC, "os_compat.h")
    lines = open(path, encoding="utf-8").read().splitlines()
    overrides, defaults = {}, {}
    guard, pend = [], None
    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        m = re.match(r"#\s*if\s+defined\s*\(\s*(\w+)\s*\)\s*$", s)
        if m:
            guard.append(m.group(1)); pend = None; continue
        m = re.match(r"#\s*ifndef\s+(\w+)\s*$", s)
        if m:
            guard.append("!" + m.group(1)); pend = m.group(1); continue
        if re.match(r"#\s*if(def)?\b", s):
            guard.append(None); pend = None; continue
        if re.match(r"#\s*endif\b", s):
            if guard:
                guard.pop()
            pend = None; continue
        if re.match(r"#\s*el(se|if)\b", s):
            pend = None; continue
        m = re.match(r"#\s*define\s+(HAS_[A-Z0-9_]*)\s+(-?\d+)\s*"
                     r"(?://\s*((?:\S(?:.*\S)?)?)\s*)?$", s)
        if m:
            name, val, cmt = m.group(1), int(m.group(2)), m.group(3) or ""
            if pend == name:
                defaults[name] = (val, cmt, i)
            else:
                cond = guard[-1] if guard and guard[-1] else "?"
                overrides.setdefault(cond, {})[name] = (val, i)

    named = set(defaults)
    for d in overrides.values():
        named |= set(d)

    # "Defined and never read" is derivable, so it is derived. A prose note
    # saying so would go stale the moment somebody wired the macro up; this
    # line disappears by itself when they do.
    unread = []
    for macro in sorted(named):
        read = False
        for name in sorted(os.listdir(SRC)):
            if not name.endswith((".c", ".h")):
                continue
            text = blank_noncode(
                open(os.path.join(SRC, name), encoding="utf-8").read())
            for line in text.splitlines():
                if re.match(r"\s*#\s*(define|ifndef|undef)\s+" + macro + r"\b",
                            line):
                    continue
                if re.search(r"\b" + macro + r"\b", line):
                    read = True
                    break
            if read:
                break
        if not read:
            where = defaults.get(macro)
            if where is None:
                for cond, d in overrides.items():
                    if macro in d:
                        where = (d[macro][0], cond, d[macro][1])
            unread.append((macro, where))
    return overrides, defaults, unread


def sanitize_writes():
    """Every output-buffer write inside crip_bprint_sanitize(), in order.

    This is what backs P7b's passthrough claim. "The table is the only
    transformation" is an absence, and an absence asserted in prose goes
    quietly wrong the first time somebody adds a fifth branch -- the same shape
    as "there is no -V", which was true when written and one upstream commit
    from being the misleading kind of true. Enumerating the writes means a new
    one appears in the document as an unclassified row instead of not appearing
    at all.
    """
    text = open(os.path.join(SRC, "naming.c"), encoding="utf-8").read()
    blanked = blank_noncode(text)
    body, start = _fn_body(blanked,
                           re.compile(r"crip_bprint_sanitize\s*\([^;{}]*?\)\s*\n?\s*\{"))
    if body is None:
        return []
    # The call is found in the blanked text, so a comment cannot contribute
    # one, and its argument is read from the source at the same offsets,
    # since blanking empties a string literal: the U+FFFD write was listed
    # as "unclassified -- ``" until 2026-10-30 for exactly that.
    raw_body = text[blanked.index(body):blanked.index(body) + len(body)]
    out = []
    for m in re.finditer(r"(av_bprint_\w+)\s*\(([^;{}]*?)\)\s*;", body, re.S):
        args = [a.strip() for a in raw_body[m.start(2):m.end(2)].split(",")]
        line = start + body[:m.start()].count("\n")
        out.append((line, m.group(1), args[1] if len(args) > 1 else "?"))
    return out


def sanitize_callsites():
    """Every crip_bprint_sanitize() call and the sanitize_fwdslash argument it
    passes, because that argument decides whether '/' is a separator or a
    character -- and it is the one part of the substitution table that is not a
    property of the mode at all."""
    text = open(os.path.join(SRC, "naming.c"), encoding="utf-8").read()
    blanked = blank_noncode(text)
    out = []
    for m in re.finditer(r"crip_bprint_sanitize\s*\(([^;{}]*?)\)\s*;", blanked, re.S):
        args = [a.strip() for a in m.group(1).split(",")]
        line = blanked[:m.start()].count("\n") + 1
        out.append((line, args[-1] if args else "?"))
    return out


def component_rules():
    """Round 36 lap 12 S10's rules for a path component a tag value is part
    of, as src/naming.c builds them: what each writes, which macro limits it
    in the os_ modes, and the device names. Every part is read from the code
    that does it -- the glyphs from their initialisers, the control range and
    its macro from the condition that tests them, and a rule's macro from the
    body of the function that applies it, so a rule that gained or lost one
    changes its columns here with no edit to this file.

    Returns (rules, devices, unresolved). A rule is a dict with `what`,
    `simple`, `unicode`, `macro` (None when the function reads none: every
    mode) and `where`.
    """
    path = os.path.join(SRC, "naming.c")
    raw = open(path, encoding="utf-8").read()
    blanked = blank_noncode(raw)
    unresolved, rules = [], []

    def line_of(off):
        return raw[:off].count("\n") + 1

    def macro_in(fn):
        body, _ = _fn_body(blanked, re.compile(
            r"\b" + fn + r"\s*\([^;{}]*?\)\s*\n?\s*\{"))
        if body is None:
            unresolved.append(f"naming.c: {fn}() not found")
            return None, False
        found = sorted(set(re.findall(r"\b(HAS_[A-Z0-9_]+)\b", body)))
        if len(found) > 1:
            unresolved.append(f"naming.c: {fn}() reads {', '.join(found)}; "
                              f"one macro per rule is what this table shows")
        return (found[0] if found else None), True

    # 1. `.` and `..`
    m = re.search(r"crip_dot_replacement\s*=\s*\{\s*'(\\?.)'\s*,\s*\"(.*?)\"\s*\}",
                  raw)
    macro, ok = macro_in("crip_name_dots")
    if m and ok:
        rules.append({"what": "a component that is `.` or `..`",
                      "simple": f"each dot as `{c_char(m.group(1))}`",
                      "unicode": f"each dot as `{m.group(2)}` "
                                 f"(`U+{ord(m.group(2)):04X}`)",
                      "macro": macro, "where": f"naming.c:{line_of(m.start())}"})
    else:
        unresolved.append("naming.c: crip_dot_replacement or crip_name_dots() "
                          "not found")

    # 2. A value's control characters, in crip_bprint_sanitize()
    m = re.search(r"if\s*\(([^{]*?cp\s*>=\s*(0x[0-9A-Fa-f]+)\s*&&\s*cp\s*<=\s*"
                  r"(0x[0-9A-Fa-f]+)[^{]*?)\)\s*\{", blanked, re.S)
    pic = re.search(r"ctl_u\[\d*\]\s*=\s*\{\s*(0x[0-9A-Fa-f]+)\s*,\s*"
                    r"(0x[0-9A-Fa-f]+)\s*,\s*(0x[0-9A-Fa-f]+)\s*\+\s*cp\s*\}", raw)
    if m and pic:
        lo, hi = int(m.group(2), 16), int(m.group(3), 16)
        macros = re.findall(r"\b(HAS_[A-Z0-9_]+)\b", m.group(1))
        b = [int(x, 16) for x in pic.groups()]
        first = bytes([b[0], b[1], b[2] + lo]).decode("utf-8")
        last = bytes([b[0], b[1], b[2] + hi]).decode("utf-8")
        rules.append({"what": f"a value's `U+{lo:04X}` to `U+{hi:04X}`",
                      "simple": "each as `_`",
                      "unicode": f"each as its Control Picture, `{first}` "
                                 f"(`U+{ord(first):04X}`) to `{last}` "
                                 f"(`U+{ord(last):04X}`)",
                      "macro": macros[0] if len(macros) == 1 else None,
                      "where": f"naming.c:{line_of(m.start())}"})
        if len(macros) != 1:
            unresolved.append(f"naming.c:{line_of(m.start())}: the control "
                              f"range's condition reads {macros or 'no macro'}")
    else:
        unresolved.append("naming.c: the control range or its Control "
                          "Picture not found in crip_bprint_sanitize()")

    # 3. Device names
    m = re.search(r"crip_device_names\[\]\s*=\s*\{(.*?)\};", raw, re.S)
    devices = re.findall(r'"([^"]+)"', m.group(1)) if m else []
    macro, ok = macro_in("crip_name_device")
    if devices and ok:
        rules.append({"what": "a component whose name before its first dot is "
                              "a device name below, in any case",
                      "simple": "`_` after the name",
                      "unicode": "`_` after the name",
                      "macro": macro, "where": f"naming.c:{line_of(m.start())}"})
    else:
        unresolved.append("naming.c: crip_device_names[] or "
                          "crip_name_device() not found")

    # 4. The length limit, and where the rules run
    m = re.search(r"#\s*define\s+CRIP_NAME_MAX\s+(\d+)", raw)
    macro, ok = macro_in("crip_name_apply")
    if m and ok:
        lim = int(m.group(1))
        rules.append({"what": f"a component over {lim} bytes",
                      "simple": f"shortened to {lim} bytes, as below",
                      "unicode": f"shortened to {lim} bytes, as below",
                      "macro": macro, "where": f"naming.c:{line_of(m.start())}",
                      "limit": lim})
    else:
        unresolved.append("naming.c: CRIP_NAME_MAX or crip_name_apply() "
                          "not found")
    return rules, devices, unresolved


def diag_schema_literal():
    """The `schema` string diagnostics.c emits, and its file:line.

    Read from the source rather than from a record, because it is the one field
    a consumer is expected to gate on and the contract must say what THIS tree
    emits even if no record were available to read.
    """
    path = os.path.join(SRC, "diagnostics.c")
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        m = re.search(r'\\"schema\\":\s*\\"([^\\]+)\\"', line)
        if m:
            return m.group(1), f"diagnostics.c:{i}"
    return None, None


def diag_source_keys():
    """Every JSON key literal in diagnostics.c's emitter, in emission order.

    The record is built by a run of av_bprintf() calls with the key names
    spelled into the format strings, so the keys ARE derivable from source.
    This half exists to catch the opposite error from reading records: a key
    the code can emit under a condition no sample reaches would be invisible to
    a record-only derivation, and a contract that lists only what happened to
    be exercised is a coverage report wearing a schema's clothes.
    """
    path = os.path.join(SRC, "diagnostics.c")
    text = open(path, encoding="utf-8").read()
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        for m in re.finditer(r'\\"([A-Za-z_][A-Za-z0-9_]*)\\":', line):
            out.append((m.group(1), f"diagnostics.c:{i}"))
    # From /8 the `cdtext` object writes one key per entry of cdtext.h's
    # table, every one on every record (round 32, Platterpus's lap 2 S8), so
    # those keys are spelled there and not in a format string.
    path = os.path.join(SRC, "cdtext.h")
    for i, line in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
        m = re.match(r'\s*\[CDTEXT_FIELD_\w+\]\s*=\s*"([a-z_]+)"', line)
        if m:
            out.append((m.group(1), f"cdtext.h:{i}"))
    return out


def diag_walk(node, path, acc):
    """Collect {json path: (types seen, nullable)} from one record."""
    if isinstance(node, dict):
        # The object itself is a TYPE, not just a parent. Without this a field
        # that is an object in one record and null in another accumulated no
        # type at all and rendered as "null in every record here" -- which is
        # exactly what `rip` did, and it is false: `rip` is the record's
        # largest object on any run that opened a disc.
        if path:
            ts, _nul = acc.setdefault(path, (set(), False))
            ts.add("object")
        for k, v in node.items():
            p = f"{path}.{k}" if path else k
            diag_walk(v, p, acc)
            t, nullable = acc.setdefault(p, (set(), False))
            if v is None:
                acc[p] = (t, True)
    elif isinstance(node, list):
        t, nullable = acc.setdefault(path, (set(), False))
        t.add("array")
        for v in node:
            diag_walk(v, path + "[]", acc)
    else:
        t, nullable = acc.setdefault(path, (set(), False))
        if node is None:
            acc[path] = (t, True)
        elif isinstance(node, bool):
            t.add("bool")
        elif isinstance(node, int):
            t.add("int")
        elif isinstance(node, float):
            t.add("float")
        else:
            t.add("string")


# Every proxy variable pointed at a closed local port, so a run that would
# reach the network is refused locally instead. A check that reaches the
# network is not evidence about this program.
OFFLINE = dict(os.environ, **{k: "http://127.0.0.1:9" for k in (
    "http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy",
    "ALL_PROXY")})
OFFLINE.pop("no_proxy", None)
OFFLINE.pop("NO_PROXY", None)

CDTEXT_TOC_FIELDS = ("TITLE", "PERFORMER", "SONGWRITER", "COMPOSER",
                     "ARRANGER", "MESSAGE", "DISC_ID", "GENRE", "UPC_EAN",
                     "ISRC")


def write_cdtext_image(td):
    """A two-track cdrdao image whose CD-TEXT sets every field at disc level
    and on track 1, and none on track 2, over 8 seconds of silence. ISRC on
    the track too: libcdio's TOC parser does not read it into CD-TEXT, and the
    table then says so by typing it from nulls alone. Not at disc level, where
    libcdio 2.4.0 refuses the whole image for it, and 2.1.0 writes it before
    the first of its tracks (docs/KNOWN-ISSUES.md)."""
    with open(os.path.join(td, "cdtext.bin"), "wb") as f:
        f.write(bytes(600 * 2352))

    def block(prefix):
        return "\n".join(f'    {k} "{prefix} {k.lower()}"' for k in CDTEXT_TOC_FIELDS
                         if (prefix, k) != ("Disc", "ISRC"))

    toc = ("CD_DA\n\nCD_TEXT {\n  LANGUAGE_MAP { 0 : EN }\n  LANGUAGE 0 {\n"
           + block("Disc") + "\n  }\n}\n\nTRACK AUDIO\nCD_TEXT {\n  LANGUAGE 0 {\n"
           + block("Track") + "\n  }\n}\nFILE \"cdtext.bin\" 0 00:04:00\n\n"
           "TRACK AUDIO\nFILE \"cdtext.bin\" 00:04:00 00:04:00\n")
    with open(os.path.join(td, "cdtext.toc"), "w", encoding="utf-8") as f:
        f.write(toc)


CDTEXT_FIXTURE = os.path.join("tests", "fixtures", "cdtext.toc")


def cdtext_lines(binary):
    """What the `CD-TEXT:` lines print for tests/fixtures/cdtext.toc, beside
    what the .toc gives, for P2b (our round 43 lap 1 S17, Platterpus's audit
    F7).

    Returns (keys, summary, printed, given): keys as cdtext.h's table lists
    them, [(key, "cdtext.h:N")]; the `CD-TEXT:` line the run printed;
    printed[level] = [(key, value, value column)] in the order printed; and
    given[level] = {key: value} from the .toc. A level is "disc" or a track
    number. Refuses, rather than describe a run it could not make."""
    keys = [k for k in diag_source_keys() if k[1].startswith("cdtext.h:")]
    toc = open(CDTEXT_FIXTURE, encoding="utf-8").read()

    def norm(name):
        return name.lower().replace("_", "")
    by_norm = {norm(k): k for k, _ in keys}
    given = {}
    for i, part in enumerate(re.split(r"^TRACK\b", toc, flags=re.M)):
        level = "disc" if i == 0 else i
        for name, value in re.findall(r'^\s*([A-Z_]+)\s+"((?:[^"\\]|\\.)*)"\s*$',
                                      part, re.M):
            if norm(name) not in by_norm:
                sys.exit(f"gen-provider-contract: {CDTEXT_FIXTURE} sets {name}, "
                         f"which cdtext.h's table does not read")
            given.setdefault(level, {})[by_norm[norm(name)]] = value

    with tempfile.TemporaryDirectory() as td:
        shutil.copy(CDTEXT_FIXTURE, td)
        with open(os.path.join(td, "cdtext.bin"), "wb") as f:
            f.write(bytes(600 * 2352))
        # cwd: libcdio's cdrdao driver opens a .toc's FILE by its raw relative
        # path, so the image loads only from its own directory.
        r = subprocess.run([os.path.abspath(binary), "-d", "cdtext.toc", "-I",
                            "-N", "-A", "-U", "-P", "0"], cwd=td,
                           capture_output=True, timeout=60, env=OFFLINE)
    lines = r.stdout.decode("utf-8", errors="replace").splitlines()
    summary = [ln for ln in lines if ln.startswith("CD-TEXT:")]
    if r.returncode != 0 or len(summary) != 1:
        sys.exit(f"gen-provider-contract: -I on {CDTEXT_FIXTURE} exited "
                 f"{r.returncode} with {len(summary)} `CD-TEXT:` line(s)")
    printed, level, track = {}, None, None
    for ln in lines:
        m = re.match(r"^Track (\d+) info:$", ln)
        if m:
            track = int(m.group(1))
        if ln.startswith("CD-TEXT:"):
            level = "disc"
            continue
        if ln == "  CD-TEXT:":
            level = track
            continue
        m = re.match(r"^    ([a-z_]+): +(.*)$", ln)
        if level is not None and m:
            printed.setdefault(level, []).append(
                (m.group(1), m.group(2), len(ln) - len(m.group(2))))
            continue
        level = None
    # What P2b says of every block, checked here rather than described.
    order = [k for k, _ in keys]
    for lv, rows in printed.items():
        if len({col for _, _, col in rows}) != 1:
            sys.exit(f"gen-provider-contract: the {lv} CD-TEXT block's values "
                     f"are not aligned: {rows}")
        if rows[0][2] != max(len(k) for k, _, _ in rows) + 6:
            sys.exit(f"gen-provider-contract: the {lv} CD-TEXT block's values "
                     f"do not start one space after its longest key's colon")
        at = [order.index(k) for k, _, _ in rows]
        if at != sorted(at):
            sys.exit(f"gen-provider-contract: the {lv} CD-TEXT block is not in "
                     f"cdtext.h's order: {[k for k, _, _ in rows]}")
    if set(printed) != set(given):
        sys.exit(f"gen-provider-contract: CD-TEXT was printed for {sorted(printed, key=str)} "
                 f"and the .toc sets it for {sorted(given, key=str)}")
    return keys, summary[0], printed, given


def diag_records(binary):
    """Three real records, covering the three shapes the emitter has.

    Named rather than globbed, so a shape that stops being covered is a visible
    act. The third is PRODUCED here rather than committed, because the refusal
    path leaves no logfile and therefore has no golden artifact -- and it is
    reached from the argument table (`-J` with `-I`), which involves no disc and
    no network. A check that reaches the network is not evidence about this
    program; an earlier version of a related test drove the refusal through a
    MusicBrainz lookup and its result depended on whether that lookup failed by
    not-found or by timeout.

    Returns (records, missing) -- a record that cannot be read is REPORTED, not
    skipped, or this section silently narrows to whatever happens to be on disk.
    """
    want = [
        ("a completed rip", os.path.join("docs", "golden-reference.diagnostics.json")),
        ("a rip stopped by a signal", os.path.join("docs", "sample-interrupted.diagnostics.json")),
    ]
    records, missing = [], []
    for what, rel in want:
        if os.path.exists(rel):
            try:
                records.append((what, rel, json.load(open(rel, encoding="utf-8"))))
            except ValueError as e:
                missing.append(f"{rel}: not valid JSON ({e})")
        else:
            missing.append(f"{rel}: not found")

    # Two more, produced here. The refusal path leaves no logfile and so has
    # no golden artifact; `-k 0` reaches a read_stalls shape the other three
    # cannot, which the source/record reconciliation below found by flagging
    # `reason` as emitted-but-never-observed. Adding the run that observes it
    # is the fix; leaving the row in the disagreement list would have been a
    # documented hole where a covered field was one flag away.
    produced = [
        ("a run refused during argument validation", ["-J", "-I"]),
        ("a run with stall reporting off (--stall-secs 0)", ["-J", "-I", "--stall-secs", "0"]),
        # From /8: CD-TEXT, which no other record carries, so without it
        # every `cdtext` value would be typed from nulls alone. The image is
        # written below, every field libcdio reads at disc and track level.
        ("an -I run on a disc image carrying CD-TEXT",
         ["-d", "cdtext.toc", "-I", "-N", "-A"]),
        # From /8: offset_search, which only -f writes. -f forces the
        # AccurateRip lookup on, so the run is pointed at a closed local port
        # (OFFLINE below): it reaches no network and ends with no entry,
        # the one ending an image can reach.
        ("an -f run whose AccurateRip lookup is refused offline",
         ["-d", "cdtext.toc", "-f", "-N"]),
        # From /13: reads, which only -Z fills, with a file only where
        # --keep-every-read saved one; every other record has it null. The
        # image reads the same every time, so the track has one read, kept.
        ("a -Z rip of one track saving its reads",
         ["-d", "cdtext.toc", "-N", "-A", "-U", "-l", "1", "-Z", "1",
          "-o", "pcm", "-D", "zrip", "-F", "{track}", "-L", "log",
          "--keep-every-read", "zreads"]),
    ]
    # Absolute: the runs below start in the image's directory, so a binary
    # named relative to ours would not be found from there.
    binary = os.path.abspath(binary)
    with tempfile.TemporaryDirectory() as td:
        write_cdtext_image(td)
        for what, extra in produced:
            out = os.path.join(td, re.sub(r"\W+", "_", what) + ".json")
            argv = [binary] + extra + ["--diagnostics", out]
            # cwd: libcdio's cdrdao driver opens a .toc's FILE by its raw
            # relative path, so the image loads only from its own directory.
            subprocess.run(argv, stdout=subprocess.DEVNULL, cwd=td,
                           stderr=subprocess.DEVNULL, timeout=60,
                           env=OFFLINE if "-f" in extra else None)
            shown = "produced by " + " ".join(extra + ["--diagnostics"])
            if os.path.exists(out):
                try:
                    records.append((what, shown,
                                    json.load(open(out, encoding="utf-8"))))
                except ValueError as e:
                    missing.append(f"{shown}: not valid JSON ({e})")
            else:
                missing.append(f"{shown}: wrote no record")

    return records, missing

def version(binary):
    """The banner, verbatim, INCLUDING the build's short SHA.

    It used to be written as `-g<commit>)`, a literal placeholder, and the
    reasoning was sound as far as it went: committing this file changes HEAD, so
    a file containing HEAD's SHA is stale the instant it lands. Same fixpoint as
    every other generated artifact here.

    But the conclusion was wrong, and Platterpus was right to flag it (round 12
    lap 2 §E3): a generated contract with an unfilled placeholder cannot be
    checked against a binary at all. Their proposed one-line fix -- just fill it
    in -- recreates the fixpoint. The actual fix is the one gen-golden-reference.py
    has used all along: WRITE the real value and NORMALISE IT IN --check. The
    reference's banner carries `platterpus-fork-gdef36a6` and its --check ignores
    that field, so the artifact names its build and the gate still passes.

    So this file now says which build produced it, and that build is always the
    commit BEFORE the one containing this file -- "generated by X, committed at
    Y", the same labelling every other artifact here uses.

    The SHA is the weaker of the two provenance handles and is not the one to
    check against. A build tag names a COMMIT, not what was built -- round 6 cost
    both projects two golden references to that. The source anchor below it is
    content-derived, survives committing this file, and is what a consumer should
    recompute.
    """
    # 60 s, as this file's other runs of the binary have: --version prints
    # and exits, reading no drive.
    raw = subprocess.run([binary, "--version"], capture_output=True,
                         text=True, encoding="utf-8", timeout=60).stdout.strip()

    # A -dirty banner means the binary was built from a tree with uncommitted
    # changes, so its SHA does not describe it. Refuse rather than normalise:
    # a contract generated from such a build documents something that is not in
    # any commit, and normalising the marker away would hide exactly what A9
    # added it to expose. This surfaced immediately -- --check reported "stale,
    # regenerate" for a build/ that was merely out of date, which blames the
    # committed file for the state of the build directory.
    if "-dirty" in raw:
        sys.exit(f"refusing to derive the contract from a dirty build: {raw}\n"
                 "The binary was built from a tree with uncommitted changes, so "
                 "its commit does not describe it.\n"
                 "Commit or stash, rebuild, and re-run.")

    return raw


def source_hash():
    """A content hash over the sources every file:line in this document refers
    to. The build banner cannot serve as that anchor -- its SHA is normalised
    away, because a generated file cannot contain the hash of the commit that
    adds it. Without an anchor, both sides cited line numbers at each other from
    different trees and each was right about a different one. This hash is
    stable across committing the document, and anyone can recompute it."""
    h = hashlib.sha256()
    for name in sorted(os.listdir(SRC)):
        if name.endswith((".c", ".h")):
            h.update(name.encode())
            h.update(open(os.path.join(SRC, name), "rb").read())
    return h.hexdigest()[:16]


def emit(binary):
    stable, unstable, fatal = collect()
    o = []
    w = o.append

    w("# cyanrip provider contract")
    w("")
    w("**Generated** by `tools/gen-provider-contract.py` from the source tree and the")
    w("built binary. Do not edit by hand -- regenerate. A hand-written contract goes")
    w("stale silently, which is the failure this file exists to prevent.")
    w("")
    w(f"Build: `{version(binary)}`")
    w("")
    w("That is the build that GENERATED this file, which is always the commit")
    w("*before* the one containing it -- a generated artifact cannot carry the hash")
    w("of a commit that adds it. `--check` normalises this field for exactly that")
    w("reason; everything else in the file is compared byte for byte. **It is the")
    w("weaker provenance handle**: a build tag names a commit, not what was built.")
    w("The source anchor below is content-derived, survives committing this file,")
    w("and is the one to recompute.")
    w("")
    w(f"**Source anchor:** `sha256/16 = {source_hash()}` over `src/*.c` and")
    w("`src/*.h`. **Every `file:line` below refers to exactly that source.** Line")
    w("numbers move between commits, so a citation without an anchor is not")
    w("checkable -- recompute this hash before quoting one back.")
    w("")
    # THE FORK IDENTIFIER, DERIVED FROM THE BANNER RATHER THAN STATED.
    #
    # A consumer is told -- by meson.build's own comment and by every rule this
    # project has written about identity -- that PROJECT_FORK_ID is the only
    # reliable answer to "is this the fork?" and that matching on the leading
    # version number is wrong. Platterpus's acceptance script does exactly that,
    # `expect-cyanrip platterpus-fork`, and until now THIS DOCUMENT NEVER
    # PUBLISHED THE VALUE. The instruction was in our prose and the datum was
    # nowhere a generated artifact could be checked against.
    #
    # Parsed out of the banner the generator already runs, so it cannot drift
    # from the build: the banner is "cyanrip <version> (<fork-id>-g<tag>)".
    m = re.search(r"\(([A-Za-z0-9_.-]+?)-g[0-9a-f]+(?:-dirty)?\)\s*$", version(binary))
    fork_id = m.group(1) if m else None
    if fork_id:
        w(f"**Fork identifier:** `{fork_id}`. This is `PROJECT_FORK_ID`, and it is")
        w("**the only reliable answer to \"is this the fork?\"** -- it appears in the")
        w("version banner, in the first line of every logfile, and as `cyanrip.fork_id`")
        w("in the `--diagnostics` record. **Match on it. Never match on the leading version")
        w("number**, which is upstream's string copied verbatim and which upstream can")
        w("mint identically; and never on the `-g<tag>` suffix, which names a commit")
        w("rather than a build. Derived here from the banner, so it cannot drift from")
        w("the binary.")
        w("")

    w("This is the provider half of the seam. Platterpus generates the consumer half")
    w("(`docs/cyanrip-consumer-contract.md`) from its parser tables. Neither side")
    w("describes behaviour it does not have.")
    w("")

    w("## P1 - Inputs: every command line flag")
    w("")
    w("From the binary's own `--help`, so it cannot drift from what the build accepts.")
    w("")
    rows = flags(binary)
    cur = None
    for section, short, long, desc in rows:
        if section != cur:
            cur = section
            w("")
            w(f"### {section}")
            w("")
            w("| Short | Long | Meaning |")
            w("|---|---|---|")
        w(f"| {f'`{short}`' if short else 'none'} | `{long}` | {desc} |")
    w("")
    w(f"**{len(rows)} flags total.** Notes that are not derivable from `--help`:")
    w("")
    w("- `-O` is **overread**, not an options passthrough. Never repurpose it.")
    w("- `-v`, `-V` and `--version` all print the version banner and exit 0 **on")
    w("  this fork**. Across the stock line they are not interchangeable and there")
    w("  is no single spelling that works everywhere -- see P6.")
    w("- `-J` and `-I` are mutually exclusive; combining them exits 64, an argument refused.")
    w("- `-d` accepts a device path **or** a TOC/CUE/NRG image file.")
    w("- `-a`/`-t` values are `:`-separated; a literal colon must be escaped `\\:`.")
    w("- Since `.37` (round 44 lap 3 S28): a value may follow `--name=` as well as")
    w("  its flag; single-letter switches may be grouped, `-NAI` as `-N -A -I`, and a")
    w("  letter that takes a value may not be; `--` ends the options, and any")
    w("  argument after it, or any not starting with `-`, is refused at 64.")
    w("- `-t N=` and `-l N` are 1-based and validated against the disc's real track")
    w("  count; out of range exits 64 with a message naming both numbers.")
    w("- Multiple `-o` formats produce **one logfile and one cue per format**.")
    w("")
    w("**Units that are not obvious from the line itself:**")
    w("")
    w("- `Total time:` and every `duration:` is **`MM:SS.FF`, where FF is CD frames")
    w("  (1/75 s, range 0-74)** - not centiseconds and not milliseconds. There is")
    w("  **no hours field** and minutes are **not** modulo 60: a 125-minute disc")
    w("  prints `125:00.00`. Real seconds are `mm*60 + ss + ff/75`. Reading `.26` as")
    w("  hundredths is wrong by up to 0.98 s. Upstream changed this shape from")
    w("  `HH:MM:SS.mmm` between 0.9.3 and 0.9.4-rc1 (upstream PR #130), so a")
    w("  consumer that has seen both must discriminate on the colon count: three")
    w("  fields is the legacy form, two is frames.")
    w("- `Pregap length:` is in **frames**, stated in the line. For **track 1** it")
    w("  counts from the start of the disc: the 150-frame lead-in, LSN -150..-1,")
    w("  plus any span from LSN 0 to the track's start, so an ordinary disc reads")
    w("  150 and a disc with two seconds before track 1 reads 300 (round 32). The")
    w("  `Gaps:` row and the cue sheet state the span alone.")
    w("- `Pregap search:`'s counts are those of a search that reads formatted Q")
    w("  (READ CD sub-channel selection `010b`), and its last clause is the")
    w("  stretch that search left undecided. Since `.38`, where that is one sector,")
    w("  the sector is read again as raw P-W (`001b`), and the track block prints")
    w("  `Pregap re-read:` directly below `Pregap search:`, with the reads sent,")
    w("  those whose Q failed its CRC and the frames placed at another sector,")
    w("  ending `decided it`, `left it undecided` or `ended by a read the drive")
    w("  refused`. Decided, `Pregap source:` reads `sub-channel (not signalled by")
    w("  TOC; formatted Q left LSN N undecided, a raw P-W re-read decided it)`,")
    w("  with the two-search clause after it where the second search disagreed,")
    w("  and `Pregap LSN:`, `Pregap length:`, the `Gaps:` row and the cue sheet")
    w("  give the length it decided. No raw read is sent for any other outcome.")
    w("- **Since `.40`, a sector whose every raw P-W read failed its CRC can still")
    w("  be decided**, and the lines say so apart: `Pregap re-read:` ends `decided")
    w("  it from N failed reads, each one bit from passing the CRC`, and `Pregap")
    w("  source:` has `raw P-W reads one bit from passing the CRC decided it`. N")
    w("  reads' Q each became, with one bit inverted, a frame that passes and")
    w("  carries that sector's own address; at most one bit can do that. At least")
    w("  three must agree on the track and none may disagree, or the sector stays")
    w("  undecided as before. The length is then what those corrected frames say,")
    w("  not what any frame said as read.")
    w("- **Since `.40` the search's undecided stretch is printed whatever the")
    w("  re-read came to**; `.38` and `.39` dropped it where the re-read decided,")
    w("  so a record with a `Pregap re-read:` can lack it there. And a `Pregap")
    w("  re-reads:` block follows `Pregap searches:` where any re-read ran, one row")
    w("  a track, ripped or not, each the track block's line word for word; before")
    w("  it a track not ripped had no record of its re-read.")
    w("- **Since `.41` a stretch of two to four undecided sectors is read again")
    w("  too**, where `.38` to `.40` read again only a single one. The re-read's")
    w("  lines, and the clause of `Pregap source:`, then give it as `LSN A to B`,")
    w("  and one sector as `LSN A`, as before. Where the raw reads decide some of")
    w("  it and not where the pregap starts, the re-read ends `left LSN C")
    w("  undecided`, or `left LSN C to D undecided`, and where that is one sector")
    w("  `Pregap LSN:`, `Pregap length:`, the `Gaps:` row and the cue sheet give")
    w("  the two lengths left. `Pregap search:` keeps the stretch as the search")
    w("  left it.")
    w("- `Sample peak level:` is a percentage of full scale **and** dBFS;")
    w("  `True peak level:` is dBFS only.")
    w("- Paranoia counters are **raw callback counts**, not rates or scores, and are")
    w("  only comparable between tracks of the same disc on the same drive.")
    w("- **Paranoia counter scope (A8).** A per-track `Paranoia status counts:`")
    w("  block covers **the final `-Z` pass for that track only**; the disc-level")
    w("  block is **cumulative across every pass the invocation performed**. They")
    w("  are therefore equal only at `-Z 0`, where there is exactly one pass -")
    w("  confirmed on real hardware by Platterpus (round 7: 22055/1600/54/468,")
    w("  summing exactly across 14 tracks). Under `-Z N` the per-track figures sum")
    w("  to **less** than the disc block by the reads the earlier passes did. A")
    w("  consumer cross-checking the two blocks must condition on `-Z`.")
    w("- **Paranoia counter denominator under `-l` (Q10).** The disc-level block")
    w("  counts only what **this invocation** read, not the whole disc. Under")
    w("  `-l 3,5` it covers tracks 3 and 5 and nothing else, and `Rip completed:`")
    w("  says `yes (2 of 14 tracks)`. The denominator is the invocation, never the")
    w("  TOC.")
    w("- **`Elapsed:` and `Extraction speed:` - what the interval covers.** Both")
    w("  are fork-only lines, so there is no upstream documentation to fall back")
    w("  on, and the interval is not derivable from the number. Read from the")
    w("  source rather than described: the clock starts at `cyanrip_main.c`'s")
    w("  `track_start_time`, **before** the `repeat_ripping:` label, and is read")
    w("  at the `end:` label. Therefore it **includes** the paranoia seek and any")
    w("  drive spin-up it triggers, the read, the filter graph, and sending PCM to")
    w("  the encoders including the flush signal; it **includes every `-Z` pass**,")
    w("  not only the final one; it **excludes** `cyanrip_finalize_encoding()`,")
    w("  which joins and muxes after the clock is read; and it **excludes any")
    w("  AccurateRip network request** - the only AccurateRip call inside the")
    w("  bracket is `crip_find_ar()`, a lookup in an already-populated table.")
    w("  Without `-Z`, `Extraction speed:` is the track's audio duration divided")
    w("  by that same `Elapsed:`. **Under `-Z` it is the kept read's alone**: the")
    w("  audio duration divided by the time of the one pass the files carry, from")
    w("  the `repeat_ripping:` label to the end of its frame loop, excluding the")
    w("  other passes and the encode, while `Elapsed:` stays the track's time;")
    w("  until round 36 it divided by `Elapsed:` there too, and five reads at")
    w("  about 7x read 1.4x. Either way it is **not** a drive-speed multiple and")
    w("  is not directly comparable to EAC's row of the same name, which brackets")
    w("  a different interval. Asked by Platterpus in round 8; the four")
    w("  sub-questions they posed are each answered above. **Its precision")
    w("  varies**: one decimal")
    w("  from 1x up, two decimals from 0.1x, three below that, so a slow read")
    w("  keeps two significant figures. Below 0.0005x it prints `0.000x`. Before")
    w("  round 30 it was one decimal throughout, and 0.033x printed `0.0x`.")
    w("- **`Track N read with no error reported.` / `read with errors.` - what")
    w("  decides the arm.** `read with errors.` when, **over the track's last")
    w("  read**, the drive reported an error or returned no data, **or** paranoia")
    w("  skipped (`SKIP` in that track's block, which the drive does not report),")
    w("  **or** `-Z` hit")
    w("  its repeat limit (`Secure re-read:  did NOT converge`), which no count")
    w("  records. So the per-track arm can say `with errors` beside `Ripping")
    w("  errors: 0`, for a track at the repeat limit. The last two count from")
    w("  round 30; before it, the first arm was printed over both. The first")
    w("  arm read `read successfully!` until round 36, which renamed it because")
    w("  it printed over tracks AccurateRip then rejected: it says only that")
    w("  no error was reported, and whether the audio is right is what")
    w("  AccurateRip reports. Logs written before `.27` carry the old wording.")
    w("- **`Ripping errors:` - what it counts.** Reads the drive failed or")
    w("  returned no data for, encoder failures, and operational errors, over")
    w("  every read of the run, **and from round 30 paranoia's skips** - the")
    w("  disc block's `SKIP:` directly above it, every `-Z` read included.")
    w("  **From `.36` the line names every part of N that is not zero**, after")
    w("  the count, in one order, plural, and singular at 1 (our round 43 lap 1")
    w("  S7): `frame reads with errors`, `sectors failing EDC`, `paranoia")
    w("  skips`, `tracks not finished`, `disc lookups failed`, `disc IDs not")
    w("  computed`, `arguments refused`, `allocations failed`, `cover art loads")
    w("  failed`, `cover art writes failed`, `decoder setups failed`, `encoder")
    w("  setups failed` and `encoders failed`; so `Ripping errors: 0`, and")
    w("  `Ripping errors: 2614 (28 frame reads with errors, 2586 paranoia")
    w("  skips)`. The parts sum to N, since every error is counted with its")
    w("  cause. Nothing feeds `disc lookups failed` yet, so it never prints.")
    w("  Builds `.30` to `.35` named the skips alone, `Ripping errors: N")
    w("  (including M paranoia skips)`, and builds before them no part. A")
    w("  MusicBrainz lookup that stops the run is not counted from `.36` (UX")
    w("  F2), and one encoder failure under `-K` counts once, as `encoders")
    w("  failed` (US-41). The `--diagnostics` record's `rip.ripping_errors` is")
    w("  the same N and `rip.paranoia_skips` is M, the skips part. **The exit")
    w("  code does not follow the skips**: it is `1` when N less M is non-zero")
    w("  or the run aborted, so a rip whose only errors are skips prints a")
    w("  non-zero count and exits `0`, which no build before round 30 did. The")
    w("  progress line's `errors - N` counts the same things for the read in")
    w("  progress.")
    w("")

    w("## P2 - Outputs: stable log lines (the API)")
    w("")
    w("Every line below is written by `cyanrip_log()`: to stdout, and to the logfile")
    w("when the run opens one, which replays what was printed before it opened. **A")
    w("run that ends before a logfile opens prints them to stdout only**, and every")
    w("`-I`, `-J` and `-f` run is one: `-I` and `-J` skip the logfile by design, and")
    w("`-f` ends after its search, before the logfile would open")
    w("(`sc_probe_runs_open_no_logfile`). Changing the text, indentation, field order")
    w("or units of any of them is a breaking change and requires a handshake round.")
    w("")
    w("**Every `%s` is written escaped** (`src/log_escape.c`), so no value can start")
    w("a line of its own. A control character other than the tab, U+0000 to U+001F,")
    w("U+007F and U+0080 to U+009F, the separators U+2028 and U+2029, and the nine")
    w("characters that reorder the text after them, U+202A to U+202E and U+2066 to")
    w("U+2069, are each written `<U+XXXX>`; a byte that is not well-formed UTF-8 is")
    w("written `<0xHH>`. Among them is every character Python's `str.splitlines()` ends")
    w("a line on, and the log is always valid UTF-8. A value without them is written byte for byte. The")
    w("escape is the log's: a file's tags keep the value as it came. The one kept")
    w("newline is in paranoia's own multi-line messages, written a line at a time,")
    w("where a device path or drive string carrying one would still start a line")
    w("(`sc_log_values_cannot_forge_a_line`, `tests/logescape.c`).")
    w("")
    w("| File:line | Line |")
    w("|---|---|")
    seen = set()
    for name, line, s, _ in stable:
        if s in seen:
            continue
        seen.add(s)
        disp = s.replace("|", "\\|")
        w(f"| `{name}:{line}` | `{disp}` |")
    w("")
    w(f"**{len(seen)} distinct stable lines.**")
    w("")
    note = composed_calls_note()
    for s in note:
        w(s)
    if note:
        w("")
    w("Field order within a block is fixed and is part of the contract. The golden")
    w("reference log in the handshake package is the authoritative example.")
    w("")
    w("### P2a - Composed lines")
    w("")
    w("Lines assembled into a buffer and emitted through a trailing `%s`. The")
    w("emitting call site shows a consumer nothing, so the pieces are reconstructed")
    w("here from the `snprintf` formats that build the buffer, in source order.")
    w("Segments after the first are conditional.")
    w("")
    w("The buffer is either filled in the emitting function, or filled by a helper")
    w("the emitting function calls as `helper(buf, sizeof(buf), ...)` -- one hop, and")
    w("only through the helper's first parameter. `Cache probe:` is the second shape,")
    w("and until this generator could follow that hop the contract published it as a")
    w("bare `%s` with none of its wordings, in the document whose whole purpose is")
    w("that the contract cannot describe behaviour we do not have.")
    w("")
    # Every source file, not a list of two: `.36`'s `Ripping errors:` is
    # composed in cyanrip_log.c, which the list left out, and the row read a
    # bare `%s`. A row whose pieces cannot be derived is published only with
    # no prefix, the one shape the warning below is true of: one with a
    # prefix is already P2's row under that prefix, and a buffer that
    # matches every line is the hazard the warning exists for.
    for src_name in sorted(n for n in os.listdir(SRC) if n.endswith(".c")):
        src_text = open(os.path.join(SRC, src_name), encoding="utf-8").read()
        for emit_line, to_log, prefix, parts, ok in composed(src_text):
            if not ok and prefix:
                continue
            w(f"**`{src_name}:{emit_line}`** - reaches logfile: "
              f"{reaches_cell(to_log)}")
            w("")
            if prefix:
                w(f"Fixed prefix: `{prefix}`")
                w("")
            if not ok:
                w("Not derivable: the buffer is built neither by `snprintf` in this")
                w("function nor by a `helper(buf, sizeof(buf), ...)` call in it. It")
                w("emits arbitrary text - here, the generated CUE sheet echoed back to")
                w("the terminal a line at a time. **Do not pattern-match this row**; a")
                w("pattern built from its `\"%s\"` would match every line in the log.")
                w("")
                continue
            w("| # | Segment |")
            w("|---|---|")
            for i, (part, _whole) in enumerate(parts):
                w(f"| {i} | `{part}` |")
            w("")
            # DERIVED, not asserted. See snprintf_parts' docstring for the
            # sentence this replaced and what it got wrong.
            whole = [p for p, is_whole in parts if is_whole]
            appended = [p for p, is_whole in parts if not is_whole]
            if not appended:
                w("**These segments ALTERNATE - exactly one is emitted.** Every")
                w("write above targets the whole buffer (`snprintf(buf, ...)`),")
                w("which writes from the start and NUL-terminates, so each")
                w("replaces the last rather than extending it. **Match them as")
                w("alternatives, never as a concatenation.**")
            elif not whole:
                w(f"**These {len(appended)} segments are written at an offset**")
                w("(`snprintf(buf + n, ...)`), so they extend the buffer rather")
                w("than replacing it, and more than one can appear in a single")
                w("line.")
            else:
                repl = [str(i) for i, (_p, is_whole) in enumerate(parts)
                        if is_whole]
                ext = [str(i) for i, (_p, is_whole) in enumerate(parts)
                       if not is_whole]
                w(f"**Mixed: segment(s) {', '.join(repl)} replace the buffer, "
                  f"{', '.join(ext)} extend it.**")
                w("A whole-buffer `snprintf(buf, ...)` writes from the start, so")
                w("it resets the line; a `snprintf(buf + n, ...)` appends to")
                w("whatever is already there. So a rendered line is one of the")
                w("replacing segments followed by zero or more of the extending")
                w("ones, in source order.")
                w("")
                w("**Which of them actually appear needs a run to settle** - that")
                w("is control flow, and this generator reports the writes it can")
                w("see rather than guessing at the branches around them. In")
                w("particular it does NOT claim any segment is unconditional.")
            w("")

    ms, actions = progress_rate()
    w("**The progress line is stable from `.36`** (our round 43 lap 1 S11 and")
    w("round 42 lap 1 S25, accepted in Platterpus's round 42 lap 2 S14): the")
    w("`cyanrip_main.c` row above whose segment 0 is the line's head. Its `%s` is")
    w(", ".join(f"`{a}`" for a in actions[:-1])
      + (f" or `{actions[-1]}`" if len(actions) > 1 else f"`{actions[-1]}`")
      + ", and the clause after the")
    w("percentage is the time to read the rest of the rip once at the recent")
    w("rate, which restarts with each `-Z` pass. It goes to stdout only and is")
    w(f"redrawn over itself with `\\r` (P3): at most every {ms} ms, and always on a")
    w("read's first and last frame and where an interrupt stopped it, on a")
    w("terminal and a pipe alike. Builds before `.36` redrew it on every frame and")
    w("said `, ETA - ` where it now says `, rest of rip read once - `.")
    w("")

    keys, summary, printed, given = cdtext_lines(binary)
    rows = [(name, line, s) for name, line, s, _ in stable if s.startswith("CD-TEXT:")]
    w("### P2b - The `CD-TEXT:` lines")
    w("")
    head_rows = [r for r in rows if r[2] != "CD-TEXT:"]
    block_rows = [r for r in rows if r[2] == "CD-TEXT:"]
    w("What a disc's CD-TEXT prints, field by field (our round 43 lap 1 S17,")
    w("Platterpus's audit F7). The header's `CD-TEXT:` line is P2's "
      + " or ".join(f"`{name}:{line}`, `{s}`" for name, line, s in head_rows)
      + "; its language is `unknown language` for a cdrdao `.toc` and a CUE")
    w("sheet's own CD-TEXT lines, whose language libcdio 2.1.0 does not take")
    w("from the source (`cdtext.c`), and libcdio's name for it otherwise."
      + "".join(f" A track block's heading is `{name}:{line}`, `  CD-TEXT:`."
                for name, line, _ in block_rows))
    w("Beneath the header's line, the disc's fields, each `    <key>: <value>`;")
    w("in a track's block, after its metadata, `  CD-TEXT:` and that track's")
    w("fields the same way. Within a block the values start one space after the")
    w("longest key's colon, and the fields come in libcdio's field order, which")
    w("is the order of `cdtext.h`'s table below. A field the disc does not")
    w("carry, or carries empty, is not printed; a track that carries none has no")
    w("`  CD-TEXT:` block, and the header's line counts the tracks that do.")
    w("")
    w("**Stable:** the `CD-TEXT:` line in both forms, the keys as listed, the")
    w("indentation, the alignment and the order. **Not wording:** each value,")
    w("which is the disc's own text as libcdio returns it, written escaped as P2")
    w("says, so a control character or a byte that is not UTF-8 shows as")
    w("`<U+XXXX>` or `<0xHH>`.")
    w("")
    w(f"The columns are one `-I` run on `{CDTEXT_FIXTURE}`, a cdrdao image, by")
    w("the build named at the top of this file, beside the values the `.toc`")
    w(f"gives. Its line read `{summary}`.")
    w("")
    levels = ["disc"] + sorted(lv for lv in given if lv != "disc")
    head = "| Key | Named at | " + " | ".join(
        "Disc" if lv == "disc" else f"Track {lv}" for lv in levels) + " |"
    w(head)
    w("|---" * (2 + len(levels)) + "|")
    for key, where in keys:
        cells = []
        for lv in levels:
            want = given.get(lv, {}).get(key)
            got = next((v for k, v, _ in printed.get(lv, []) if k == key), None)
            if want is None and got is None:
                cells.append("not in the `.toc`")
            elif got is None:
                cells.append("in the `.toc`, **not returned**")
            elif got == want:
                cells.append("returned as the `.toc` gives it")
            else:
                cells.append(f"returned as `{md_cell(got)}`, the `.toc` giving "
                             f"`{md_cell(want)}`")
        w(f"| `{key}` | `{where}` | " + " | ".join(cells) + " |")
    w("")
    asc = all(v.isascii() for lv in given.values() for v in lv.values())
    w("**Character set.** libcdio 2.1.0's `cdio/cdtext.h` documents")
    w("`cdtext_get_const()`, which cyanrip reads every field with, as returning")
    w("UTF-8; cyanrip converts nothing. "
      + ("Every value this fixture gives is ASCII, so the run shows bytes passed "
         "through, not a conversion." if asc else
         "This fixture gives values beyond ASCII; the columns say how each came "
         "back."))
    w("")
    w("**Unverified on a disc** (HW-4, closed on 2026-12-04 as not testable here,")
    w("since no disc in our owner's census of that day gives libcdio CD-TEXT):")
    w("CD-TEXT from a")
    w("disc's lead-in reaches libcdio from the drive as binary packs, in a")
    w("character code the disc declares, a path no `.toc`, CUE sheet or NRG")
    w("image takes, and no drive here has read one. Which fields a pressed disc")
    w("carries, the language libcdio names for it and the bytes it returns for")
    w("text beyond ASCII are not known from any run.")
    w("")

    w("## P3 - Unstable wording, and stdout-only routing")
    w("")
    w("**This section answers two independent questions, and a row can be here for")
    w("either.** Conflating them is what put `cyanrip_encode.c` and two other rows in")
    w("both P3 and P5 and made the membership look contradictory (Platterpus, round 5")
    w("A2):")
    w("")
    w("- **Unstable wording** - the text may be reworded without a handshake round.")
    w("  Do not depend on the exact string.")
    w("- **not directly** - the call passes no context, so it never writes to a")
    w("  logfile itself. It is still buffered: anything said *before* the logfile is")
    w("  opened is replayed into it, delimited by")
    w("  `--- output before this log was opened ---` and `--- end of pre-log output ---`,")
    w("  after the header block. Anything said *after* it is opened reaches stdout")
    w("  only. Which of the two a given row is depends on when it runs, and that is")
    w("  not derivable from the call site - **it needs a run to settle**.")
    w("")
    w("**Appearing here does not mean a line is harmless.** A line can be")
    w("stdout-only *and* a failure diagnostic; those rows are also in P5, and P5 is")
    w("the authority on whether something is reachable on a failure path. Match")
    w("P5 rows for error detection even when they appear here.")
    w("")
    w("| File:line | Line | Reaches logfile? |")
    w("|---|---|---|")
    seen = set()
    for name, line, s, to_log in unstable:
        if s in seen:
            continue
        seen.add(s)
        disp = (s.replace("|", "\\|") or "(empty / formatting only)")
        w(f"| `{name}:{line}` | `{disp}` | {reaches_cell(to_log)} |")
    w("")
    w("Also unstable, and **not ours**: the loudness block FFmpeg's `ebur128` filter")
    w("prints (" + ", ".join(f"`{x}`" for x in FFMPEG_OWNED[:4]) + ", ...). That wording")
    w("belongs to libavfilter and moves when FFmpeg does. Prefer the")
    w("`Sample peak level:` and `True peak level:` lines in P2, which are ours,")
    w("are gated on a completed rip, and each say which peak they report.")
    w("")

    w("## P4 - Exit codes")
    w("")
    w("**Derived, including the table.** Until round 12 the rows here were literal")
    w("strings in the generator -- one of them read *\"1, Every failure, without")
    w("exception\"* -- while the line beneath them counted the tree and found")
    w("something else. A hand-written claim inside a generated document is the exact")
    w("defect this file exists to prevent, and it shipped a contract saying the")
    w("opposite of the binary's `--verify-log` codes. Platterpus found it.")
    w("")
    resolved, unresolved, chain = exit_surface()
    enums = enum_values()
    w("| Code | Return/exit sites | Meaning, where the source states one |")
    w("|---|---|---|")
    # Numbers in order, then the per-signal values, which are not one number.
    order = sorted((c for c in resolved if isinstance(c, int))) + \
        sorted(c for c in resolved if not isinstance(c, int))
    for code in order:
        named = []
        for ev in resolved[code]:
            for m in re.finditer(r"`([A-Z][A-Z0-9_]*)`", ev):
                if m.group(1) in enums and enums[m.group(1)][1]:
                    named.append(f"`{m.group(1)}` -- {enums[m.group(1)][1]}")
        meaning = "; ".join(dict.fromkeys(named)) or "*(the source annotates none)*"
        w(f"| `{code}` | {len(resolved[code])} | {meaning} |")
    w("")
    w(f"**Values resolved: "
      f"{', '.join('`'+str(c)+'`' for c in order)}.** "
      f"Exit paths that could not be resolved: "
      + (f"**{len(unresolved)}** -- "
         + "; ".join(f"`{w_}` (`{e}`)" for w_, e in unresolved)
         if unresolved else "**none**.") )
    w("")
    w("Followed from the entry point, one hop at a time, so the scope is checkable")
    w("rather than asserted: " + " -> ".join("`" + c + "`" for c in chain) + ".")
    w("Comments and string literals are blanked before scanning, because this file's")
    w("own comments discuss returns and exits and the first version of this")
    w("derivation reported three of them as real paths.")
    w("")
    w("**Classes, from round 35** (our lap 7 S19, Platterpus's lap 8 S9): `64` an")
    w("argument refused or a flag this build lacks, `74` the disc or drive failed,")
    w("and `128 + N` a run signal N stopped after its footer said so; each meaning")
    w("above is the comment beside its enumerator in the source. **`1` is the")
    w("generic failure and carries no class**, and within any class the text says")
    w("which failure it was, which is why P5 exists. `--verify-log`'s values are")
    w("its own, and wire format: the enum's ORDER is an implementation detail, the")
    w("numbers are not, and they are mapped explicitly for that reason.")
    w("")
    w("No non-zero exit is silent: argument parse failures print before returning,")
    w("and every other non-zero return reachable from the entry point is preceded")
    w("by a `cyanrip_log()` call.")
    w("")
    w("Argument validation runs **before the logfile is opened**. Those diagnostics are")
    w("buffered and replayed into the logfile if one is later opened, so a consumer")
    w("reading the log does see them. **But a run that refuses during argument")
    w("validation opens no logfile at all**, and for that class the only artifact is")
    w("the `--diagnostics` record, which is written for those runs and is off unless")
    w("asked for. Without `--diagnostics`, a refused run leaves its reason on stdout and nowhere")
    w("else.")
    w("")

    # A bare `goto <label>` is NOT evidence of a failure path, and P5 used to
    # assert it was. Round 15's 2026-09-03 rig run is what showed the cost:
    # `Done; (no matches found, but hit repeat limit of %i)` sat in a section
    # headed "Every string reachable on a failure path" on the strength of
    # `goto finalize_ripping` alone -- no wording evidence, no control-flow
    # evidence -- and `finalize_ripping:` is the NORMAL continuation, which
    # flushes encoders and falls into `Track %i read with no error reported.`
    # -- `read successfully!` until round 36, and before round 22
    # `Track %i ripped and encoded successfully!`, which
    # is what the rig log quoted here says. It appeared three times in a rip that ended
    # `Ripping errors: 0` / `Rip completed: yes (14 of 14 tracks)`.
    #
    # `goto end` is a real ambiguity and keeps its established status, because
    # `end:` genuinely is the route several aborts take. Every other label is
    # named, unexamined, and now reported WITHOUT the failure claim.
    established, goto_only = partition_fatal(fatal)

    w("## P5 - Fatal and error message inventory")
    w("")
    w("Every string with evidence of being reachable on a failure path. Use this to")
    w("derive error matching rather than guessing prefixes. **P5a below lists strings")
    w("this document does NOT claim are failures**; it is not part of this inventory.")
    w("")
    note = composed_calls_note()
    for s in note:
        w(s)
    if note:
        w("")
    w("**Evidence** says why each string is here, and is reported rather than folded")
    w("into a bare verdict so you can see which entries rest on the weaker test:")
    w("")
    # DERIVED FROM THE PREDICATE, NOT DESCRIBED FROM MEMORY OF IT.
    #
    # This paragraph used to name five mechanisms in hand-written prose while
    # FAIL_PATH matched seven, plus `goto fail` via GOTO_FATAL. `return -N`,
    # `err = N` and `ret = N` were in the predicate and in no sentence a reader
    # could see -- a hand-maintained description inside a generated artifact,
    # which is the exact failure this file exists to prevent, one level up from
    # the fatal classifier's old allowlist of opening words.
    #
    # Platterpus reasoned from the five-item list in round 15 lap 9 §E1. Their
    # conclusion held anyway, but they priced the ask against a class three
    # members smaller than it is.
    #
    # FAIL_MECHANISMS pairs each alternative with whether reaching it ENDS THE
    # RUN or only records something and continues -- the distinction §E1 asked
    # for, which the single class name cannot carry.
    w("- `control flow` - the call is followed by one of the constructs below, or")
    w("  the `if` block it is printed in ends the function or the process with one,")
    w("  whatever branch stands between, or it is in a function that is only ever")
    w("  called from such a block.")
    w("  Does not depend on how the message is worded. **They are not equivalent:**")
    w("  some end the run and some record an error and continue, and this class")
    w("  name alone cannot tell you which fired.")
    w("")
    w("  | construct | reaching it |")
    w("  |---|---|")
    for pat, label, effect in fail_mechanisms():
        w(f"  | `{label}` | {effect} |")
    w("  | `goto fail` | see P5a's note -- `fail:` is a label name, not a verdict |")
    w("")
    w("  Derived from `fail_path()` in the generator, so this list cannot describe a")
    w("  predicate the tool does not have.")
    w("")
    w("  **A CONSTRUCT IS NOT A SITE, AND THIS COLUMN DESCRIBES THE CONSTRUCT.**")
    w("  \"Transfers no control by itself\" does NOT mean the run continued: at")
    w("  most such sites something else in the same window does the transferring,")
    w("  and **this class reports only the first mechanism it finds**. Measured on")
    w("  this tree:")
    w("")
    for label, n in _suppressed_gotos(fatal):
        w(f"  - **{n}** row(s) whose evidence is a bare mechanism ALSO carry a")
        w(f"    `goto {label}` that this column does not report.")
    w("")
    w("  The sharpest case: **every** row whose sole evidence is")
    w("  `total_error_count++` is followed immediately by `goto end`, and `end:`")
    w("  in `cyanrip_run` is reached past the one assignment that records a")
    w("  completed rip. Those rips ABORT. Reading the row as record-and-continue")
    w("  is the opposite of what happens, and this paragraph exists because an")
    w("  earlier version of this table said exactly that.")
    w("- `wording` - the message begins like a diagnostic, but no failure exit was")
    w("  found near it. Either the exit is further away than the search window, or")
    w("  the message is a warning that does not end the run. **Treat these as")
    w("  possibly non-fatal.**")
    w("- `both` - the two agree.")
    w("- `goto end` / `wording + goto end` - the call is followed by `goto end`,")
    w("  which in `cyanrip_main.c` is *both* the ordinary success cleanup and the")
    w("  route several genuine aborts take (`Offset is unset!` leaves that way).")
    w("  It is reported as its own class because calling it fatal would file")
    w("  success lines as failures, and calling it non-fatal would drop real")
    w("  aborts. **Neither of us can settle these from the source alone; they need")
    w("  a run to classify.**")
    w("")
    w("The search below a call stops at the next `if`/`for`/`while`/`switch`, so a message is")
    w("only credited with an exit that is its own -- without that cut,")
    w("`Opening drive...` reads as fatal because the *next* statement's if-block")
    w("returns `AVERROR`. It deliberately does *not* stop at the next log call:")
    w("two arms of one if/else that both log and then converge on a single exit")
    w("must carry the same class.")
    w("")
    def message_table(rows):
        """Emit one inventory table; return {evidence: count} over what it printed.

        The tally is DERIVED from what was emitted rather than read off a list
        of class names written by hand. The hand-written list is how this
        section came to say `128 distinct strings` above a breakdown summing to
        114: `genopt`, `goto finalize_ripping` and `goto end_meta` were in the
        table and in the total, and in no line a reader could see. A class
        nobody named stayed invisible in a document that presents itself as
        derived -- the same defect as the fatal classifier's old allowlist of
        opening words, one level up in the same section.
        """
        w("| File:line | Message | Evidence | Reaches logfile? |")
        w("|---|---|---|---|")
        seen, tally = set(), {}
        for name, line, s, to_log, ev in rows:
            if s in seen:
                continue
            seen.add(s)
            tally[ev] = tally.get(ev, 0) + 1
            disp = s.replace("|", "\\|")
            w(f"| `{name}:{line}` | `{disp}` | {ev} | {reaches_cell(to_log)} |")
        w("")
        n = len(seen)
        assert sum(tally.values()) == n, (
            f"P5 tally {sum(tally.values())} does not sum to {n} distinct "
            "strings; a class is being counted in the total and omitted from "
            "the breakdown")
        w(f"**{n} distinct strings.** By evidence: " +
          ", ".join(f"{c} {k}" for k, c in sorted(tally.items(),
                                                  key=lambda kv: (-kv[1], kv[0])))
          + ".")
        w("")
        return tally

    tally = message_table(established)
    w("The `control flow` and `both` rows total "
      f"{tally.get('both', 0) + tally.get('control flow', 0)} strings proven reachable on a")
    w("failure path without reference to their wording. That subset is the one to")
    w("build a hard failure classifier on.")
    w("")

    w("## P5a - Strings this document does NOT classify")
    w("")
    w("**Not established in either direction. Do not match these as errors, and do")
    w("not treat their absence from P5 as a claim that they are harmless** -- read")
    w("them and decide. Neither of the two independent tests fired: no failure exit")
    w("within the search window, and no diagnostic wording. All that was found was a")
    w("`goto <label>`, which says where control went and nothing about why.")
    w("")
    w("**A jump is not an abort, and this section exists because asserting otherwise")
    w("was acted on.** These rows sat in P5 under a heading reading *\"Every string")
    w("reachable on a failure path\"* purely on the strength of a `goto`. One of them")
    w("follows a converged/not-converged decision and jumps to `finalize_ripping:`,")
    w("which flushes encoders and falls into `Track %i read with no error reported.`")
    w("-- so a consumer classifying by this document recorded errors against a rip")
    w("that completed every track with none. (That line read `Track %i ripped and")
    w("encoded successfully!` until round 22 split the claim, and `Track %i read")
    w("successfully!` until round 36; logs filed before each carry the older")
    w("wording, and the point it makes is unchanged.)")
    w("")
    w("**The label is not the discriminator, which is why no label is exempted")
    w("here.** `end:`, `end_meta:` and `finalize_ripping:` are all reachable by")
    w("fall-through from their function's success path; a rule separating them would")
    w("be about their names. Two of the rows below really are failures -- by a flag")
    w("set here and read further down than the search window reaches -- and that is")
    w("evidence this generator does not have, which is exactly what this section")
    w("says.")
    w("")
    message_table(goto_only)

    w("## P6 - Version flags across the stock line")
    w("")
    w("**STATED, NOT DERIVED.** Every other section here comes from this build or")
    w("this source tree. This one is about *upstream* builds, which this generator")
    w("cannot introspect, so it is measured by hand and cited to commits. It is")
    w("here because a consumer probing for cyanrip's version needs it and nowhere")
    w("else carries it -- and because the sentence it replaces was wrong.")
    w("")
    w("P1 used to say **\"prefer `--version`, it has never changed and never")
    w("will\"**. That is false: `--version` did not exist before genopt. The claim")
    w("was prose, it was cited in a handshake lap as a recommendation, and a")
    w("five-minute build disproved it. The `cli` scenario pins all three spellings")
    w("**for this fork**, which is a real test whose scope is narrower than the")
    w("claim it was cited for.")
    w("")
    w("Measured 2026-08-04 by building each tree and running the binary:")
    w("")
    w("| build | `--version` | `-V` | `-v` |")
    w("|---|---|---|---|")
    w("| stock, pre-genopt (`442de2a^`, `meson.build` says `0.9.3`) | **exit 1** | exit 0 | **exit 1** |")
    w("| stock, genopt onward (`958e1ad`, 0.9.4-rc1) | exit 0 | **exit 1** | exit 0 |")
    w("| **this fork** (`e1d800e` onward) | exit 0 | exit 0 | exit 0 |")
    w("")
    w("- Pre-genopt uses plain `getopt()` -- `#include <getopt.h>`, a short-only")
    w("  optstring containing `V`, **no long options at all** -- so `--version` is")
    w("  rejected by getopt before cyanrip sees it, on stderr, prefixed with the")
    w("  binary's own path.")
    w("- `442de2a` *\"Replace getopt option parsing with genopt\"* moved the flag to")
    w("  `-v`/`--version` and dropped `-V`.")
    w("- `e1d800e` restores `-V` as an alias **on this fork only**; it is not")
    w("  upstream.")
    w("")
    w("**The middle row names a COMMIT, not a branch, and that is a repair.** It")
    w("used to read `master` = `958e1ad`, which was an equality rather than an")
    w("identification -- true on 2026-08-04 and false the moment our mirror of")
    w("upstream moved on. Found by asking what would break if `master` were")
    w("synced: nothing else does, and this row already had. A measurement is")
    w("about the build it ran on, and a branch tip is not a build.")
    w("")
    w("The `version_matrix` scenario checks its claim against whatever `master`")
    w("points at **now**, not against `958e1ad`, so it stays meaningful across a")
    w("sync and will fail if upstream ever restores `-V`.")
    w("")
    w("**`-V` and `--version` are exactly complementary across the stock line.**")
    w("No single spelling answers every stock build, so a probe over stock needs at")
    w("least two attempts by construction -- no ordering reduces it to one. Only")
    w("this fork accepts all three, and that is a property of ours, not something")
    w("to rely on for stock.")
    w("")
    w("The `version_matrix` test scenario re-checks the two upstream claims from")
    w("git -- that `442de2a^` parses with `getopt` and no long options, and that")
    w("`442de2a` onward has no `-V` in its option table -- so this section fails")
    w("when the commits it cites stop saying what it says they say.")
    w("")
    w("### P6a - What a rejection actually prints")
    w("")
    w("**Appendix, deliberately not table cells.** Platterpus asked for the exact")
    w("text so nobody has to guess it, and asked for it kept out of the table so")
    w("it does not read like something to match on (round 7 lap 19 §C). Both")
    w("halves of that are right: **key on the exit code, not on these strings.**")
    w("They are upstream's wording, not ours, and one of them is not even")
    w("constant.")
    w("")
    w("Measured 2026-08-04 by running each build:")
    w("")
    w("| build, flag | stream | text |")
    w("|---|---|---|")
    w("| stock pre-genopt, `--version` | **stderr** | `<argv[0]>: invalid option -- '-'` |")
    w("| stock pre-genopt, `-v` | **stderr** | `<argv[0]>: invalid option -- 'v'` |")
    w("| stock genopt onward, `-V` | **stdout** | `Unable to parse command line argument: -V` |")
    w("")
    w("Three things a consumer would otherwise have to discover the hard way:")
    w("")
    w("- **The two stock builds disagree about which stream carries the**")
    w("  **diagnosis.** Pre-genopt writes to stderr, because the message is")
    w("  getopt's own; genopt writes to stdout. A probe capturing only one stream")
    w("  sees nothing at all from one of the two.")
    w("- **The pre-genopt text is not constant.** getopt prefixes `argv[0]`")
    w("  verbatim, so the line contains the path the binary was invoked by. Only")
    w("  the `: invalid option -- 'X'` suffix is stable.")
    w("- **One line each**, no usage block follows.")
    w("")
    w("## P8 - The `--diagnostics` record")
    w("")
    w("**DERIVED, from two sources that must agree.** The key names come from")
    w("`diagnostics.c`'s emitter, where they are spelled into the format")
    w("strings, and from `cdtext.h`'s key table, which `cdtext` writes in full")
    w("on every record; the types and nullability come from real records. Neither half")
    w("is sufficient alone, and the failure mode each one covers is the other's")
    w("blind spot: a record-only derivation lists whatever the samples happened")
    w("to exercise and calls it a schema, and a source-only derivation cannot")
    w("say which fields are ever null. Anything the two disagree about is")
    w("reported below rather than reconciled.")
    w("")
    w("Platterpus asked for this in round 12 §F1 and carried it into round 13.")
    w("")

    schema, schema_at = diag_schema_literal()
    records, missing = diag_records(binary)
    source_keys = diag_source_keys()

    w("### P8a - The schema string, and what a consumer should do with it")
    w("")
    if schema:
        w(f"This build emits `\"schema\": \"{schema}\"` (`{schema_at}`).")
    else:
        w("**The schema literal could not be found in `diagnostics.c`.** Treat")
        w("every claim in this section as unverified until that is fixed.")
    w("")
    w("The number after the slash is not a version to compare, it is an")
    w("identity to recognise. A field ADDED to this record is harmless to a")
    w("reader that ignores unknown keys, and most changes have been additions,")
    w("`/8` among them; `/5` renamed one key and `/7` replaced one, each said in")
    w("`diagnostics.c` where the schema string is. So a consumer that rejects an")
    w("unrecognised schema string rejects records it could have read. Gate on")
    w("the prefix, read the keys you know, and widen the accepted set rather")
    w("than pinning one value.")
    w("")

    w("### P8b - Every field")
    w("")
    if missing:
        w("**Records this section could not read, reported rather than dropped:**")
        w("")
        for m in missing:
            w(f"- `{m}`")
        w("")
        w("Every column below is narrower than it should be by whatever those")
        w("would have contributed.")
        w("")
    w(f"Derived from {len(records)} records, named rather than globbed so that")
    w("a shape which stops being covered is a visible act:")
    w("")
    for what, where, _ in records:
        shown = where if where.startswith("produced by") else f"`{where}`"
        w(f"- **{what}** -- {shown}")
    w("")

    acc = {}
    per_record = []
    for what, _where, rec in records:
        one = {}
        diag_walk(rec, "", one)
        per_record.append((what, set(one)))
        for k, (types, nullable) in one.items():
            t, n = acc.setdefault(k, (set(), False))
            t |= types
            acc[k] = (t, n or nullable)

    w("`null` in the table means **observed null in at least one record**, which")
    w("is a stronger claim than \"the type allows it\" and a weaker one than")
    w("\"it is the only way it can be null\". A field marked `--` was never")
    w("observed null by any record here; that is not a guarantee it cannot be.")
    w("")
    w("| field | type | observed null | in every record |")
    w("|---|---|---|---|")
    for key in sorted(acc):
        types, nullable = acc[key]
        everywhere = all(key in ks for _w, ks in per_record)
        if types:
            tdesc = "/".join(sorted(types))
        elif nullable:
            # Never observed carrying a value. NOT the same as "container",
            # which is what this said first and which would have described
            # read_stalls.longest_lsn -- a plain integer -- as a nested object.
            tdesc = "*(null in every record here)*"
        else:
            tdesc = "*(container)*"
        w(f"| `{key}` | {tdesc} | {'**yes**' if nullable else '--'} | "
          f"{'yes' if everywhere else '**no**'} |")
    w("")

    # Source-vs-record reconciliation. Reported, never silently merged.
    src_names = {k for k, _loc in source_keys}
    rec_leaves = {k.split(".")[-1].replace("[]", "") for k in acc}
    only_src = sorted(src_names - rec_leaves)
    only_rec = sorted(rec_leaves - src_names)
    if only_src or only_rec:
        w("**Where the two derivations disagree.** Reported rather than")
        w("reconciled: a difference here is either a field no record reaches or")
        w("a field this generator cannot read out of the source, and those need")
        w("different fixes.")
        w("")
        if only_src:
            w("Emitted by `diagnostics.c` and absent from every record read here"
              " -- so reachable only under conditions none of them met:")
            w("")
            for k in only_src:
                locs = [loc for name, loc in source_keys if name == k]
                w(f"- `{k}` (`{locs[0]}`)")
            w("")
        if only_rec:
            w("Present in a record and not found in the source scan -- this")
            w("generator's key extraction is incomplete for these:")
            w("")
            for k in only_rec:
                w(f"- `{k}`")
            w("")
    else:
        w("The two derivations agree: every key in the source scan appears in a")
        w("record, and every key in a record appears in the source scan.")
        w("")

    w("### P8c - Two absences that are deliberate")
    w("")
    w("Both would be easy to add and both would be wrong, so they are stated")
    w("here rather than left to look like oversights.")
    w("")
    w("- **No severity on any message.** `cyanrip_log()` carries none, so")
    w("  attaching one here would be this program guessing at its own output.")
    w("  The record says so in its own `messages_note` field rather than only")
    w("  in this document.")
    w("- **No `success` flag.** A record is written for runs that produce no")
    w("  logfile at all, which is the reason `--diagnostics` exists; a boolean verdict")
    w("  would be cyanrip making a judgement, and judgements are the")
    w("  consumer's. `exit_code`, `ripping_errors`, `interrupted` and the")
    w("  per-track `audio_ripped` are the measurements a verdict would be")
    w("  built from, and they are all present.")
    w("")
    w("`exit_code` is **tri-state and `null` is not `0`.** A record written from")
    w("`atexit` before the exit status is known reports `null`, and a consumer")
    w("that coerces that to zero reports a crashed run as a clean one.")
    w("")

    w("On **this fork** the genopt message is routed through `cyanrip_log()`, so")
    w("it reaches stdout, the logfile if one is open, and the `--diagnostics` record. That")
    w("is a fork property; stock does neither.")
    w("")
    w("## P7 - Filename sanitisation (`-T`)")
    w("")
    w("**DERIVED.** From `src/naming.c`'s substitution table and the branch that")
    w("writes each glyph, `src/cyanrip_main.c`'s option handling, and")
    w("`src/os_compat.h`'s per-OS availability macros. Nothing here is")
    w("transcribed; a hand-copied second copy of the table inside a generated")
    w("document is the failure this generator exists to prevent.")
    w("")
    w("**Why it is here.** Platterpus asked for it in round 13 (`[ASK A]`,")
    w("BLOCKING). P1 documented the flag and its four spellings and documented")
    w("**none of their substitutions**, so the path a rip lands on -- a value")
    w("that crosses the seam -- was described by neither contract. The concrete")
    w("cost was a completed 14-track rip silently overwritten by a 2-track one,")
    w("because a downstream guard predicted the directory name from a two-entry")
    w("copy of this table and probed a directory that did not exist.")
    w("")
    w("This section is not advice about which mode to use. It is what the")
    w("program does.")
    w("")

    rows, row_unresolved = sanitize_table()
    modes, default_const, default_line, mode_unresolved = sanitize_modes()
    overrides, defaults, unread = sanitize_availability()
    callsites = sanitize_callsites()

    w("### P7a - The default, and the four spellings")
    w("")
    if default_const:
        dname = next((s for s, c, _o, _g in modes if c == default_const), None)
        w(f"**The default is `{dname or default_const}`.** "
          f"`cyanrip_main.c:{default_line}` assigns `{default_const}`, and it")
        w("is the only assignment to `settings.sanitize_method` that is not")
        w("guarded by a `-T` value -- which is how this generator identifies it,")
        w("and why a second unguarded one would be reported here as ambiguous")
        w("rather than resolved to the first.")
    else:
        w("**The default could not be resolved from the source.** Treat every")
        w("mode below as possible until this is fixed.")
    w("")
    w("| `-T` value | enum constant | glyph field | limited to characters unavailable on the build's OS |")
    w("|---|---|---|---|")
    for spelling, const, is_os, field in modes:
        dflt = " *(default)*" if const == default_const else ""
        w(f"| `{spelling}`{dflt} | `{const}` | `{field or '**unresolved**'}` | "
          f"{'**yes**' if is_os else 'no' } |")
    w("")
    w("`-T` takes a value; there is no bare form. An unrecognised value is")
    w("refused before any disc is touched -- P5 carries the string and the")
    w("`return 1` that follows it.")
    w("")

    w("### P7b - The substitution table")
    w("")
    w("`crip_char_replacement[]`, in source order. The order matters for one")
    w("thing only, and P7d is about that thing.")
    w("")
    w("| # | character | codepoint | `simple` writes | `unicode` writes | codepoint | availability macro |")
    w("|---|---|---|---|---|---|---|")
    for idx, frm, to, to_u, macro in rows:
        f_ch, t_ch = c_char(frm), c_char(to)
        w(f"| {idx} | `{md_cell(f_ch)}` | `U+{ord(f_ch):04X}` | "
          f"`{md_cell(t_ch)}` | `{md_cell(to_u)}` | "
          f"`{' '.join('U+%04X' % ord(ch) for ch in to_u)}` | `{macro}` |")
    w("")
    if row_unresolved:
        w("**Rows this generator could not parse, reported rather than dropped:**")
        w("")
        for u in row_unresolved:
            w(f"- `{u}`")
        w("")
    w("**Anything not in the `character` column is passed through unchanged")
    w("by this table.** What else changes a name is P7f's, for a path")
    w("component a tag value is part of, and the trimming of spaces at a")
    w("component's edges and before the extension; there is no case folding")
    w("and no whitespace collapsing. That is an absence, so here is what it rests on")
    w("rather than an assurance: these are every call in")
    w("`crip_bprint_sanitize()` that writes to the output buffer, enumerated")
    w("from the function body. A transformation this table does not describe")
    w("would have to appear as a call here.")
    w("")
    w("| line | call | writes |")
    w("|---|---|---|")
    for line, call, arg in sanitize_writes():
        if "pos" in arg:
            what = "the input, verbatim"
        elif arg == '"\\xEF\\xBF\\xBD"':
            what = "`U+FFFD`, in place of a byte that is not UTF-8"
        elif "ctl_u" in arg:
            what = "a value's control character's Control Picture, P7f's rule 2"
        elif arg == "'_'":
            what = "`_` for a value's control character, P7f's rule 2"
        elif "to_u" in arg:
            what = "the `unicode` glyph, from the table"
        elif "rep->to" in arg:
            what = "the `simple` glyph, from the table"
        else:
            what = f"**unclassified** -- `{md_cell(arg)}`"
        w(f"| `naming.c:{line}` | `{call}` | {what} |")
    w("")

    w("### P7c - What each mode does to each character")
    w("")
    w("The two `os_` modes substitute a character **only when it is unavailable")
    w("on the build's OS**. Note which way that runs: a character being *legal*")
    w("on the target filesystem is why an `os_` mode leaves it **alone**. On any")
    w("given build an `os_` mode is therefore the **least** substituting of the")
    w("four, never the most, and `-T os_unicode` is not a way to ask for the")
    w("unicode glyphs -- it is a way to ask for fewer of them.")
    w("")
    # ONE COLUMN PAIR PER STATE os_compat.h HAS, derived from its own #if
    # blocks. This was two columns, HAVE_WMAIN and everything else, written
    # when that was all there was -- and stayed two after upstream's dad28a4
    # made the `__MACH__` block real (it had defined a misspelled macro
    # nothing read), so the contract said a macOS `os_` mode leaves `:`
    # alone while the binary replaced it. CI's macOS job caught it, in
    # sc_sanitize(), on the upstream sync of 2026-10-12.
    conds = sorted(c for c in overrides if c != "?")
    states = [None] + conds

    def label(cond):
        return "elsewhere" if cond is None else f"`{cond}`"

    w("Availability is a **compile-time** property (P7e). `os_compat.h` has")
    w(f"**{len(states)} states** for these macros, so {2 * len(states)} columns cover the")
    w("`os_` modes: one per `#if defined()` block that sets any of them -- "
      + ", ".join(f"`{c}`" for c in conds) + " --")
    w("and *elsewhere*, a build in none of them. They are exclusive in")
    w("practice. `HAVE_WMAIN` is set by `src/meson.build` when the compiler")
    w("links `wmain` with `-municode`, so it means a Windows/MinGW build;")
    w("`__MACH__` is defined by the compiler on macOS. The build that")
    w("generated this document is named in the banner at the top; which")
    w("branch **your** build took is a property of your build, not of this")
    w("file.")
    w("")

    def avail(macro, cond):
        if cond and macro in overrides.get(cond, {}):
            return overrides[cond][macro][0]
        if macro in defaults:
            return defaults[macro][0]
        return None

    def cell(macro, glyph, cond):
        a = avail(macro, cond)
        if a is None:
            return "**unresolved**"
        return "unchanged" if a else f"`{md_cell(glyph)}`"

    w("| character | `simple` | `unicode` | "
      + " | ".join(f"`os_simple` {label(c)} | `os_unicode` {label(c)}"
                   for c in states) + " |")
    w("|---|---|---|" + "---|---|" * len(states))
    for idx, frm, to, to_u, macro in rows:
        f_ch, t_ch = c_char(frm), c_char(to)
        note = " †" if f_ch == "/" else ""
        w(f"| `{md_cell(f_ch)}`{note} | `{md_cell(t_ch)}` | `{md_cell(to_u)}` | "
          + " | ".join(f"{cell(macro, t_ch, c)} | {cell(macro, to_u, c)}"
                       for c in states) + " |")
    w("")
    distinct = len(set(c_char(r[1]) for r in rows))
    for cond in states:
        same = list(dict.fromkeys(c_char(f) for _i, f, _t, _u, m in rows
                                  if avail(m, cond)))
        if same:
            w(f"On a build {'in none of those blocks' if cond is None else 'under ' + label(cond)}, "
              f"**{len(same)} of the {distinct} distinct characters** are left")
            w("unchanged by both `os_` modes: "
              + ", ".join(f"`{md_cell(c)}`" for c in same) + ".")
            w("")
    w("Read the columns for your build before treating an `os_` mode as a")
    w("safe substitute for a plain one.")
    w("")
    w("**† `/` is the exception, and it is not a property of the mode.** See")
    w("P7d.")
    w("")

    w("### P7d - Two behaviours the table cannot express")
    w("")
    w("Both are read from the control flow of `crip_bprint_sanitize()`, not from")
    w("the table, and both change the resulting filename. A consumer predicting")
    w("a path from metadata gets the wrong answer without them.")
    w("")
    w("**1. `/` depends on where the text came from, not on the mode.**")
    w("`crip_bprint_sanitize()` takes a `sanitize_fwdslash` argument; when it is")
    w("0, a `/` is emitted verbatim -- which is how a naming scheme spells a")
    w("subdirectory. Every call site, and what each one passes:")
    w("")
    w("| call site | `sanitize_fwdslash` | meaning |")
    w("|---|---|---|")
    for line, arg in callsites:
        if arg == "0":
            meaning = ("literal text, never a tag value -- `/` is a directory "
                       "separator here")
        else:
            meaning = (f"`{arg}`: 1 when the token resolved to a metadata tag, "
                       f"0 when it fell back to literal scheme text")
        w(f"| `naming.c:{line}` | `{arg}` | {meaning} |")
    w("")
    w("So a `/` **inside a metadata value** is substituted, and a `/` **in the")
    w("scheme itself** creates a directory. The pass-through is checked after")
    w("the OS-availability test, so it applies in all four modes.")
    w("")
    w("**2. The two quote glyphs alternate on a counter that every substituted")
    w("character advances -- not only quotes.** The table holds two rows for")
    w("`\"`; which one is used is chosen by a parity flag, and that flag is")
    w("toggled by **every** character the table matches, including characters")
    w("that are then left unchanged by an `os_` mode or by the `/` pass-through.")
    w("The flag is a local, so it resets at every call -- and `process_cond()`")
    w("calls once per literal run and once per `{tag}`, which means a `{tag}`")
    w("boundary between two quotes resets the parity.")
    w("")
    w("Two consequences, both observable in a filename:")
    w("")
    w("- an odd number of other substitutable characters between two quotes")
    w("  flips which glyph the closing quote gets;")
    w("- the same rendered text produces different filenames depending on where")
    w("  the scheme's `{}` boundaries fall.")
    w("")
    w("The `sanitize_quotes` scenario in `tests/rip_images.py` rips with each")
    w("mode and asserts the resulting names, so this section fails when the")
    w("behaviour moves.")
    w("")

    w("### P7e - Availability macros, and where they come from")
    w("")
    w("| macro | default | set under | value there |")
    w("|---|---|---|---|")
    for macro in dict.fromkeys(r[4] for r in rows):
        d = defaults.get(macro)
        dtxt = (f"`{d[0]}` (`os_compat.h:{d[2]}`"
                + (f", *{d[1]}*" if d[1] else "") + ")") if d else "**none**"
        ovs = [f"`{cond}` -> `{v[0]}` (`os_compat.h:{v[1]}`)"
               for cond, m in sorted(overrides.items()) if macro in m
               for v in [m[macro]]]
        w(f"| `{macro}` | {dtxt} | "
          f"{'; '.join(c.split(' -> ')[0] for c in ovs) if ovs else '--'} | "
          f"{'; '.join(c.split(' -> ')[1] for c in ovs) if ovs else '--'} |")
    w("")
    w("A macro appears once per row of P7b, so `HAS_CH_QUOTES` governs both")
    w("quote rows together.")
    w("")
    if unread:
        w("**Defined here and read by nothing.** Derived, not noted: this")
        w("paragraph disappears by itself when the macro is wired up, which a")
        w("prose remark could not do.")
        w("")
        for macro, where in unread:
            if where and len(where) == 3 and isinstance(where[1], str) and where[1]:
                w(f"- **`{macro}`** -- `os_compat.h:{where[2]}` defines it as")
                w(f"  `{where[0]}` under `{where[1]}`. No file in `src/` reads")
                w("  that name.")
            else:
                w(f"- **`{macro}`** -- defined in `os_compat.h`, read nowhere.")
        w("")
        w("Stated as an observation and not as an intent: this generator can see")
        w("that the name is never read, and cannot see what was meant. The")
        w("consequence a consumer can act on is in the table above -- the macro")
        w("the substitution table actually reads has no override under that")
        w("condition, so those builds follow the default column.")
        w("")
    if mode_unresolved:
        w("**Unresolved while deriving this section:**")
        w("")
        for u in mode_unresolved:
            w(f"- `{u}`")
        w("")

    w("### P7f - Rules for a path component a tag value is part of")
    w("")
    w("**From our round 36 lap 12 S10, which Platterpus's lap 13 S4")
    w("accepted.** A component is the text between two separators. It is a")
    w("**component a tag value is part of** when any byte of it came from a")
    w("`{tag}` that resolved to a value: `crip_render_mark()` records each")
    w("byte's origin as the path is rendered, and a byte of the scheme's own")
    w("text, or of what `crip_get_path()` adds itself, is not a value's. The")
    w("rules apply to such a component after P7b's substitutions and the")
    w("trimming of spaces, and a component only the scheme's own text makes is")
    w("left as the caller wrote it, as `-D ../x` or `-D CON` is. A tag that")
    w("does not resolve is the scheme's text (P7d). The cover art's file name is")
    w("its title, rendered as the scheme's text, so these rules leave it alone.")
    w("")
    crules, devices, cr_unresolved = component_rules()
    w("| rule | applies to | `simple` | `unicode` | "
      + " | ".join(f"`os_simple` {label(c)} | `os_unicode` {label(c)}"
                   for c in states) + " | read at |")
    w("|---|---|---|---|" + "---|---|" * len(states) + "---|")
    for n, r in enumerate(crules, 1):
        def oscell(glyph, cond, r=r):
            if r["macro"] is None:
                return glyph
            a = avail(r["macro"], cond)
            if a is None:
                return "**unresolved**"
            return "unchanged" if a else glyph
        w(f"| {n} | {r['what']} | {r['simple']} | {r['unicode']} | "
          + " | ".join(f"{oscell(r['simple'], c)} | {oscell(r['unicode'], c)}"
                       for c in states)
          + f" | `{r['where']}` |")
    w("")
    for n, r in enumerate(crules, 1):
        if r["macro"] is None:
            w(f"Rule {n} reads no availability macro, so it applies in every")
            w("mode on every system.")
        else:
            d = defaults.get(r["macro"])
            ovs = [f"`{cond}`, where it is `{m[r['macro']][0]}` "
                   f"(`os_compat.h:{m[r['macro']][1]}`)"
                   for cond, m in sorted(overrides.items()) if r["macro"] in m]
            w(f"Rule {n}'s `os_` columns follow `{r['macro']}`: "
              + (f"`{d[0]}` by default (`os_compat.h:{d[2]}`)" if d else
                 "**no default**")
              + ("; set under " + "; ".join(ovs) if ovs else "") + ".")
        w("")
    if devices:
        w(f"**The {len(devices)} device names**, from `crip_device_names[]`, "
          "compared")
        w("without regard to ASCII case: " + ", ".join(f"`{d}`" for d in devices)
          + ". `_` goes after the name and before the first dot, so `nul.txt`")
        w("is written `nul_.txt`.")
        w("")
    lim = next((r["limit"] for r in crules if "limit" in r), None)
    if lim:
        w(f"**How a component over {lim} bytes is shortened**, by")
        w("`crip_name_apply()`, which runs rules 1 and 3 again after each cut,")
        w("and `crip_name_cut()`. Rule 4 is our round 36 lap 12 S10 with")
        w("Platterpus's lap 13 S4's fourth rule. The longest value in the")
        w("component loses bytes from its end, the later of two values as long;")
        w("a cut that falls inside a UTF-8 character moves back to its start, so")
        w("up to three more bytes go. A value shorter than what remains to take")
        w("goes whole, and the next longest gives the rest. The track number,")
        w("`{track}`'s value, is never cut, and the scheme's own text, the")
        w("extension with it, never is either. Spaces a cut leaves at the")
        w("component's end or before its extension are trimmed, as P7b's")
        w("trimming does. A component that the scheme's own text and the track")
        w(f"number keep over {lim} bytes is left whole, for the write to refuse.")
        w("The tags written into the files keep every value whole. Each")
        w("shortened component is listed in the log's `Names shortened:` block,")
        w("with the length it had as rendered.")
        w("")
    w("**Kept, as the lap that gave the rules said:** a leading dot, which is")
    w("a title's own text, and a name ending in a space or a dot. A value's")
    w("tab is `U+0009`, so where rule 2 applies a tab is written as `_` or")
    w("`\u2409` and is no longer trimmed at a component's edge.")
    w("")
    if cr_unresolved:
        w("**Unresolved while deriving this section:**")
        w("")
        for u in cr_unresolved:
            w(f"- `{u}`")
        w("")

    return "\n".join(o) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", default="build/src/cyanrip")
    ap.add_argument("--check", metavar="FILE",
                    help="compare against FILE and exit non-zero on drift")
    ap.add_argument("--json", action="store_true",
                    help="write PROVIDER-CONTRACT.json's text instead")
    args = ap.parse_args()

    if not os.path.isdir(SRC):
        sys.exit("run from the repository root")
    if not os.path.exists(args.binary):
        sys.exit(f"binary not found: {args.binary} (build first)")

    text = contract_json(args.binary) if args.json else emit(args.binary)

    if args.check and args.json:
        # The commit is normalised on both sides, as the Markdown's build tag
        # is below, so committing the file does not make it stale.
        def norm(s):
            return re.sub(r'("commit": )"[^"]*"', r'\1"<commit>"', s)
        have = open(args.check, encoding="utf-8").read()
        if norm(have) != norm(text):
            sys.stderr.write(f"{args.check} is stale -- regenerate with "
                             f"tools/gen-provider-contract.py --json\n")
            return 1
        print(f"{args.check} is up to date")
        return 0

    if args.check:
        have = open(args.check, encoding="utf-8").read()
        # The build tag is normalised on BOTH sides and nothing else is. Written
        # verbatim so the artifact names its build (E3); ignored here so
        # committing the file does not make it stale. Same split, and for the
        # same reason, as gen-golden-reference.py's VOLATILE table.
        if BUILD_TAG.sub("-g<tag>)", have) != BUILD_TAG.sub("-g<tag>)", text):
            sys.stderr.write(
                f"{args.check} is stale -- regenerate with "
                f"tools/gen-provider-contract.py\n")
            return 1
        print(f"{args.check} is up to date")
        return 0

    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
