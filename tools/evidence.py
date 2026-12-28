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

"""Read, fetch, file and check this repository's run evidence (HR-2).

HR-2 is PROTOCOL.md v9 §17. It moves what a run produced and nothing on the
default branch reads -- rig folders, logs, transcripts, diagnostics -- onto an
orphan branch named `evidence`, which only ever gains commits, and keeps
`docs/evidence-manifest.tsv` on the default branch: one row per file, with its
size, its SHA-256, the evidence commit that added it, and the last default
commit that held it. Laps cite a moved file as `cyanrip@<evidence commit>:<path>`
with its SHA-256. This tool is the one place that knows where a file is.

WHERE A FILE IS READ FROM, in this order:

  1. this checkout, when the file is in it -- every file until the move, and
     each run folder's README after it (HR-2 5a keeps it as the folder's index);
  2. this clone's object store, at the commit the manifest names: a clone that
     fetched the evidence branch, which is what CI's evidence job does;
  3. the evidence cache, a SEPARATE bare repository, `$CYANRIP_EVIDENCE_GIT` or
     `<git dir>/cyanrip-evidence.git`, which `fetch` fills. Never the working
     clone (HR-2 7): a --depth fetch into a full clone makes it shallow, and a
     shallow clone turns the lap checker's refusals into warnings.

Bytes read from 2 or 3 are checked against the row's size and SHA-256 before
anything sees them. A file found in none of them is NOT FETCHED, and a check
says so with exit 77 -- unprobed, never "absent" and never "passed". In CI's
evidence job `CYANRIP_EVIDENCE_REQUIRED=1` turns that into a failure (HR-2 6b,
8a). Nothing here reaches the network except `fetch`, `build --push` and
`file --push`: a check that reaches the network is not evidence about this
program.

    tools/evidence.py where docs/rig-2026-10-13-200530e/rips/full-acceptance.log
    tools/evidence.py cat PATH > out
    tools/evidence.py fetch [--branch]          # every commit the manifest names
    tools/evidence.py run [--folder F]... -- CMD...
    tools/evidence.py verify-rows [--base REV [--current REV]]
                                                # CI: each row against its file
    tools/evidence.py check-tags                # CI: no tag reaches evidence
    tools/evidence.py build --folders LIST --date ISO --manifest-out FILE [--push]
    tools/evidence.py verify-move EVIDENCE_COMMIT REMOVAL_COMMIT
    tools/evidence.py file STAGING --as docs/rig-NAME --push URL
    tools/evidence.py file STAGING --as docs/outside-reviews-NAME --push URL
"""

import argparse
import collections
import datetime
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = "docs/evidence-manifest.tsv"
HEADER = "path\tbytes\tsha256\tevidence_commit\tlast_default_commit"
# HR-2.2 a (v12): the sixth column, the commit that made a corrected run
# README's default-branch copy what it is. Clause f orders the change: every
# reader reads both shapes before either side changes its own manifest, so a
# five-field manifest is read as one whose correcting_commit is empty.
HEADER6 = HEADER + "\tcorrecting_commit"
BRANCH = "evidence"
DEFAULT_BRANCH = "platterpus-fork"
REQUIRED_ENV = "CYANRIP_EVIDENCE_REQUIRED"
CACHE_ENV = "CYANRIP_EVIDENCE_GIT"
URL_ENV = "CYANRIP_EVIDENCE_URL"
# HR-2 5c: the move commit's author and committer, so either side can rebuild
# the other's commit from its folder list and compare IDs.
IDENTITY = ("evidence", "evidence@invalid")
UNPROBED = 77

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

Row = collections.namedtuple("Row", "path size sha256 commit last_default "
                                    "correcting", defaults=("",))


class ManifestError(Exception):
    pass


class NotFetched(Exception):
    """The manifest names the file and nothing here holds its bytes."""


class Mismatch(Exception):
    """Bytes were found and are not the ones the manifest names."""


# Each call that reaches the network -- a fetch, a clone or a push -- is
# given NET_TIMEOUT (review C item 6.4); one still going then is a failed git
# call like any other, a RuntimeError, so a caller that goes on without the
# file does so for both. LOOK_TIMEOUT is for a check that only wants to look:
# the evidence branch came in 2 s on 2026-12-28.
NET_TIMEOUT = 600
LOOK_TIMEOUT = 60


def git(repo, *args, data=None, env=None, check=False, timeout=None):
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], input=data,
                           capture_output=True, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"git {' '.join(args)} in {repo} had not answered "
                           f"in {timeout:g} s") from None
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed in {repo}: "
                           f"{r.stderr.decode('utf-8', 'replace').strip()}")
    return r


def no_background_git(env=os.environ):
    """Tell every git started from here, or by anything started from here, not to
    tidy up in the background. A newer git does after a commit or a fetch, and a
    temporary clone deleted meanwhile is refused with *Directory not empty*. The
    settings are added to any the environment holds already."""
    n = int(env.get("GIT_CONFIG_COUNT") or 0)
    for i, (key, value) in enumerate((("gc.auto", "0"), ("maintenance.auto", "false")), n):
        env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = key, value
    env["GIT_CONFIG_COUNT"] = str(n + 2)


def out(r):
    return r.stdout.decode("utf-8", "surrogateescape").strip()


def required():
    """CI's evidence job: an unfetched file is a failure, not an unprobed one."""
    return os.environ.get(REQUIRED_ENV) == "1"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# The manifest (HR-2 4)

def parse_manifest(text):
    """Rows of docs/evidence-manifest.tsv, or ManifestError naming the line.

    Read strictly, because a manifest a reader has to guess at resolves a bare
    path two ways: one header, five tab-separated fields a row, sorted by path,
    each path once, hashes and commits in full. Or six, from HR-2.2 (v12):
    the header ends `correcting_commit`, and that field is empty or a full
    commit. A five-field row's correcting_commit is empty (HR-2.2 f)."""
    return parse_manifest_shape(text)[0]


def parse_manifest_shape(text):
    """(rows, six): parse_manifest's rows, and whether the manifest has HR-2.2's
    sixth column, so a tool writing it back keeps the shape it read."""
    if text is None:
        return [], False
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    else:
        raise ManifestError("does not end in a newline")
    if not lines or lines[0] not in (HEADER, HEADER6):
        raise ManifestError(f"line 1 is not the header {HEADER!r}, nor "
                            f"{HEADER6!r}")
    six = lines[0] == HEADER6
    width = 6 if six else 5
    rows, prev = [], None
    for i, ln in enumerate(lines[1:], 2):
        f = ln.split("\t")
        if len(f) != width:
            raise ManifestError(f"line {i} has {len(f)} fields, not {width}")
        path, size, digest, commit, last = f[:5]
        correcting = f[5] if six else ""
        if not path or path.startswith("/") or ".." in path.split("/"):
            raise ManifestError(f"line {i}: {path!r} is not a repository path")
        if not size.isdigit():
            raise ManifestError(f"line {i}: bytes {size!r} is not a count")
        if not HEX64.match(digest):
            raise ManifestError(f"line {i}: {digest!r} is not a SHA-256")
        if not HEX40.match(commit):
            raise ManifestError(f"line {i}: evidence_commit {commit!r} is not "
                                f"a full 40-character commit")
        if last and not HEX40.match(last):
            raise ManifestError(f"line {i}: last_default_commit {last!r} is "
                                f"neither empty nor a full commit")
        if correcting and not HEX40.match(correcting):
            raise ManifestError(f"line {i}: correcting_commit {correcting!r} "
                                f"is neither empty nor a full commit")
        if prev is not None and path.encode() <= prev.encode():
            raise ManifestError(f"line {i}: {path!r} is "
                                + ("listed twice" if path == prev else
                                   f"out of order after {prev!r}"))
        rows.append(Row(path, int(size), digest, commit, last, correcting))
        prev = path
    return rows, six


def format_manifest(rows, six=False):
    """The manifest's text, in the shape asked for: five fields, or HR-2.2's
    six. A row naming a correcting commit cannot be written in five."""
    rows = sorted(rows, key=lambda r: r.path.encode())
    if not six and any(r.correcting for r in rows):
        raise ManifestError("a row names a correcting_commit, which a "
                            "five-field manifest cannot carry (HR-2.2 f)")
    body = "".join(f"{r.path}\t{r.size}\t{r.sha256}\t{r.commit}\t"
                   f"{r.last_default}" + (f"\t{r.correcting}" if six else "")
                   + "\n" for r in rows)
    return (HEADER6 if six else HEADER) + "\n" + body


def manifest_at(repo, rev):
    """The manifest at a commit, as rows; [] if that commit has none."""
    r = git(repo, "show", f"{rev}:{MANIFEST}")
    if r.returncode != 0:
        return []
    return parse_manifest(r.stdout.decode("utf-8"))


# Our folders directly under docs/: a rig session's run, and since
# 2026-11-17 an outside review with what it produced (logs, captures,
# screenshots), which HR-2 1 counts as evidence as much as a run's. The owner
# chose that day to archive the reviews moved here from another repository on
# the evidence branch, and until then this module filed only `rig-` folders.
OUR_FOLDERS = ("rig-", "outside-reviews-")


def run_folder(path):
    """The evidence folder a path is in (HR-2 5a moves whole ones), or None.

    `docs/rig-*/` and `docs/outside-reviews-*/` are ours; a folder under
    `docs/handshake/inbound/artifacts/` is a copy of the other side's run. A
    loose file there is not a folder."""
    parts = path.split("/")
    if (len(parts) >= 3 and parts[0] == "docs"
            and parts[1].startswith(OUR_FOLDERS)):
        return "/".join(parts[:2])
    if len(parts) >= 6 and parts[:4] == ["docs", "handshake", "inbound",
                                         "artifacts"]:
        return "/".join(parts[:5])
    return None


def tree_folders(repo, rev="HEAD"):
    """Every run folder a commit holds, ENUMERATED: git ls-tree treats a
    pattern such as `docs/rig-*` literally, prints nothing and exits 0
    (HR-2 5b), so the list is read from the tree and never passed as one."""
    found = []
    for parent, test in (("docs", lambda n: n.startswith(OUR_FOLDERS)),
                         ("docs/handshake/inbound/artifacts", lambda n: True)):
        r = git(repo, "ls-tree", "-d", "-z", "--name-only", f"{rev}:{parent}")
        if r.returncode != 0:
            continue
        for name in r.stdout.decode("utf-8").split("\0"):
            if name and test(name):
                found.append(f"{parent}/{name}")
    return sorted(found)


# --------------------------------------------------------------------------
# Where a file is

def git_dir(root):
    r = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return pathlib.Path(out(r)) if r.returncode == 0 else None


def cache_path(root):
    if os.environ.get(CACHE_ENV):
        return pathlib.Path(os.environ[CACHE_ENV])
    d = git_dir(root)
    return d / "cyanrip-evidence.git" if d else None


def remote_url(root):
    if os.environ.get(URL_ENV):
        return os.environ[URL_ENV]
    r = git(root, "remote", "get-url", "origin")
    return out(r) if r.returncode == 0 else None


class Store:
    """Every evidence path this tree can name, and the bytes of each."""

    def __init__(self, root=ROOT, manifest=None):
        self.root = pathlib.Path(root)
        if manifest is None:
            p = self.root / MANIFEST
            manifest = p.read_text(encoding="utf-8") if p.exists() else None
        rows, self.six = parse_manifest_shape(manifest)
        self.rows = {r.path: r for r in rows}
        self.cache = cache_path(self.root)

    def moved(self):
        """True once this tree has a manifest, i.e. after the move."""
        return bool(self.rows)

    def in_tree(self, path):
        return (self.root / path).is_file()

    def files(self, prefix):
        """Every file under `prefix`, in this checkout or in the manifest."""
        prefix = prefix.rstrip("/") + "/"
        found = set()
        base = self.root / prefix
        if base.is_dir():
            for p in base.rglob("*"):
                if p.is_file():
                    found.add(p.relative_to(self.root).as_posix())
        found |= {p for p in self.rows if p.startswith(prefix)}
        return sorted(found)

    def folders(self):
        """Every run folder, in this checkout or in the manifest."""
        found = set()
        for parent in (self.root / "docs",
                       self.root / "docs/handshake/inbound/artifacts"):
            if parent.is_dir():
                for d in parent.iterdir():
                    rel = d.relative_to(self.root).as_posix()
                    if d.is_dir() and run_folder(rel + "/x") == rel:
                        found.add(rel)
        found |= {run_folder(p) for p in self.rows if run_folder(p)}
        return sorted(found)

    def _blob(self, repo, commit, path):
        if repo is None or not pathlib.Path(repo).exists():
            return None
        r = git(repo, "cat-file", "blob", f"{commit}:{path}")
        return r.stdout if r.returncode == 0 else None

    def where(self, path):
        """'tree', 'clone', 'cache', or None if nothing here holds it."""
        if self.in_tree(path):
            return "tree"
        row = self.rows.get(path)
        if row is None:
            return None
        if git(self.root, "cat-file", "-e",
               f"{row.commit}:{path}").returncode == 0:
            return "clone"
        if self.cache and self.cache.exists() and git(
                self.cache, "cat-file", "-e",
                f"{row.commit}:{path}").returncode == 0:
            return "cache"
        return None

    def read(self, path):
        """The file's bytes, checked against its row when read from git."""
        if self.in_tree(path):
            return (self.root / path).read_bytes()
        row = self.rows.get(path)
        if row is None:
            raise FileNotFoundError(f"{path} is not in this checkout and has "
                                    f"no row in {MANIFEST}")
        for repo in (self.root, self.cache):
            data = self._blob(repo, row.commit, path)
            if data is None:
                continue
            if len(data) != row.size or sha256(data) != row.sha256:
                raise Mismatch(f"{path} at {row.commit[:12]} is {len(data)} "
                               f"bytes, sha256 {sha256(data)[:16]}..., and its "
                               f"manifest row says {row.size} bytes, "
                               f"{row.sha256[:16]}...")
            return data
        raise NotFetched(f"{path} is on the evidence branch at "
                         f"{row.commit[:12]} and this clone has not fetched "
                         f"it: run tools/evidence.py fetch")

    def read_many(self, paths):
        """{path: bytes} for each of `paths`, as read() gives them, with None
        where read() would raise NotFetched; Mismatch and FileNotFoundError
        are raised as read() raises them. One `git cat-file --batch` per
        repository instead of a process per file: the evidence check spent
        3.5 s of its 5.7 s starting 710 of them on 2026-11-03."""
        found, pending = {}, []
        for p in paths:
            if self.in_tree(p):
                found[p] = (self.root / p).read_bytes()
            elif p not in self.rows:
                raise FileNotFoundError(f"{p} is not in this checkout and has "
                                        f"no row in {MANIFEST}")
            elif "\n" in p:
                # --batch reads one name a line; read() names it whole
                try:
                    found[p] = self.read(p)
                except NotFetched:
                    found[p] = None
            else:
                pending.append(p)
        for repo in (self.root, self.cache):
            if not pending or repo is None or not pathlib.Path(repo).exists():
                continue
            names = "".join(f"{self.rows[p].commit}:{p}\n" for p in pending)
            r = git(repo, "cat-file", "--batch", data=names.encode("utf-8"))
            if r.returncode != 0:
                continue
            buf, at, still = r.stdout, 0, []
            for p in pending:
                end = buf.index(b"\n", at)
                head = buf[at:end].split(b" ")
                at = end + 1
                # `<name> missing`, or `<oid> <type> <size>` and the bytes;
                # read() asks for a blob, so anything else is not this file
                if len(head) == 3 and head[-1].isdigit() \
                        and head[1] in (b"blob", b"tree", b"commit", b"tag"):
                    size = int(head[2])
                    data, at = buf[at:at + size], at + size + 1
                    if head[1] == b"blob":
                        row = self.rows[p]
                        if len(data) != row.size or sha256(data) != row.sha256:
                            raise Mismatch(
                                f"{p} at {row.commit[:12]} is {len(data)} "
                                f"bytes, sha256 {sha256(data)[:16]}..., and "
                                f"its manifest row says {row.size} bytes, "
                                f"{row.sha256[:16]}...")
                        found[p] = data
                        continue
                still.append(p)
            pending = still
        for p in pending:
            found[p] = None
        return found

    def missing(self, paths):
        """The paths among `paths` this tree cannot read, without reading."""
        return [p for p in paths if self.where(p) is None]


def unprobed_or_fail(why):
    """What a check does about an unfetched file: exit 77, or fail in CI's
    evidence job, where every check that reads evidence must actually run."""
    if required():
        print(f"FAIL: {why} ({REQUIRED_ENV}=1: this job must hold evidence)")
        return 1
    print(f"UNPROBED: {why}")
    return UNPROBED


# --------------------------------------------------------------------------
# Fetching, into the cache and never into the working clone (HR-2 7)

def ensure_cache(store):
    if store.cache is None:
        raise RuntimeError("not a git checkout, so there is no evidence cache")
    if not (store.cache / "HEAD").exists():
        store.cache.mkdir(parents=True, exist_ok=True)
        git(store.cache, "init", "--bare", "-q", check=True)
    return store.cache


def fetch(store, commits, url=None, branch=False, timeout=NET_TIMEOUT):
    """Fetch each commit by its hash, depth 1, into the cache. With branch,
    fetch the evidence branch itself too, which is what reachability needs."""
    cache = ensure_cache(store)
    url = url or remote_url(store.root)
    if not url:
        raise RuntimeError("no URL: this clone has no origin and "
                           f"{URL_ENV} is unset")
    if branch:
        # A commit fetched by hash below is taken at depth 1, which makes it a
        # shallow boundary, and a later branch fetch does not deepen past it:
        # reachability from the tip then stopped there, and an earlier evidence
        # commit read as not on the branch (found 2026-10-16, when the branch
        # first had two commits). So the branch fetch deepens the cache.
        shallow = out(git(cache, "rev-parse", "--is-shallow-repository"))
        git(cache, "fetch", "-q", "--no-tags",
            *(["--unshallow"] if shallow == "true" else []), url,
            f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}", check=True,
            timeout=timeout)
    for c in sorted(set(commits)):
        if git(cache, "cat-file", "-e", f"{c}^{{commit}}").returncode == 0:
            continue
        git(cache, "fetch", "-q", "--no-tags", "--depth", "1", url, c,
            check=True, timeout=timeout)
    return cache


def evidence_tips(store):
    """(repo, tip) for each place that holds the evidence branch's tip."""
    tips = []
    for repo in (store.root, store.cache):
        if repo is None or not pathlib.Path(repo).exists():
            continue
        for ref in (f"refs/heads/{BRANCH}", f"refs/remotes/origin/{BRANCH}"):
            r = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
            if r.returncode == 0:
                tips.append((repo, out(r)))
    return tips


def on_evidence(store, commit):
    """True or False when some repository here can tell; None when none can."""
    tips = evidence_tips(store)
    if not tips:
        return None
    # A tip in a repository that lacks the commit says nothing about it: a
    # stale remote-tracking ref here, behind a tip the cache never stored as a
    # ref, read every newer evidence commit as off the branch, and the lap
    # checker refused a citation of one instead of fetching the branch (found
    # 2026-10-20, citing de128212). Only a repository holding both decides.
    held = False
    for repo, tip in tips:
        if git(repo, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            continue
        held = True
        if git(repo, "merge-base", "--is-ancestor", commit, tip).returncode == 0:
            return True
    return False if held else None


# --------------------------------------------------------------------------
# An overlay: this checkout with evidence placed at its own paths

def _real_dir(dest, root, rel):
    """Make dest/rel a real directory whose entries mirror root/rel."""
    cur, src = dest, root
    for part in pathlib.PurePosixPath(rel).parts:
        cur, src = cur / part, src / part
        if cur.is_symlink():
            cur.unlink()
            cur.mkdir()
            if src.is_dir():
                for child in src.iterdir():
                    (cur / child.name).symlink_to(child)
        elif not cur.exists():
            cur.mkdir()


def overlay(store, paths, dest):
    """Fill `dest` with this checkout plus each path in `paths` the checkout
    lacks, read through the store. NotFetched propagates."""
    dest = pathlib.Path(dest)
    for child in store.root.iterdir():
        (dest / child.name).symlink_to(child)
    for p in sorted(paths):
        if store.in_tree(p):
            continue
        data = store.read(p)
        _real_dir(dest, store.root, str(pathlib.PurePosixPath(p).parent))
        target = dest / p
        if target.is_symlink():
            target.unlink()
        target.write_bytes(data)
    return dest


EVIDENCE_TOKEN = re.compile(
    r"docs/(?:rig-|outside-reviews-|handshake/inbound/artifacts/)"
    r"[^\s\"'`|;<>()]*")


def folders_named(text, store):
    """The run folders a command or a line of code names, globs expanded
    against every folder this tree knows, in its checkout or its manifest."""
    import fnmatch
    known = store.folders()
    found = set()
    for token in EVIDENCE_TOKEN.findall(text):
        parts = token.rstrip(".,").split("/")
        depth = 2 if parts[1].startswith(OUR_FOLDERS) else 5
        if len(parts) < depth:
            continue
        pattern = "/".join(parts[:depth])
        found |= {f for f in known if fnmatch.fnmatchcase(f, pattern)}
    return sorted(found)


def files_named(text, store):
    """The files a command names, its globs expanded against every file of
    the folders folders_named() finds for it. A token naming no more than a
    folder stands for every file in it, and so does one that matches no file,
    such as a brace fnmatch cannot read, so a command is never given fewer
    files than the folders it names would have given it.

    Every file of every folder was the overlay until 2026-10-19, and a row
    naming every run folder's `rips/secure-reread.log` copied 1,015 files,
    about 114 MB, one `git cat-file` each, to read 19: 20 to 25 s a row on
    CI's macOS runner, four such rows, and Settled facts killed at 120 s."""
    import fnmatch
    found = set()
    for token in EVIDENCE_TOKEN.findall(text):
        token = token.rstrip(".,")
        parts = token.split("/")
        depth = 2 if parts[1].startswith(OUR_FOLDERS) else 5
        files = [p for f in folders_named(token, store) for p in store.files(f)]
        rest = token.rstrip("/")
        hit = [p for p in files if fnmatch.fnmatchcase(p, rest)
               or fnmatch.fnmatchcase(p, rest + "/*")]
        found |= set(hit if any(parts[depth:]) and hit else files)
    return sorted(found)


RUN_TIMEOUT = 3600


def run_with_evidence(store, folders, argv, shell=False):
    """Run argv (or a shell string) where every file of `folders` is present.

    Before the move every file is in the checkout and this runs in place.
    Returns the command's exit status, or raises NotFetched."""
    need = [p for f in folders for p in store.files(f)]
    lacking = [p for p in need if not store.in_tree(p)]
    # An hour: what this runs reads a run's files (the handshake README's
    # procedure runs cross-rip.py), so the limit ends a hang; a job needing
    # longer runs outside this tool. 124 is timeout(1)'s status for the same.
    try:
        if not lacking:
            return subprocess.run(argv, cwd=store.root, shell=shell,
                                  timeout=RUN_TIMEOUT).returncode
        with tempfile.TemporaryDirectory(prefix="evidence-overlay-") as d:
            overlay(store, lacking, d)
            return subprocess.run(argv, cwd=d, shell=shell,
                                  timeout=RUN_TIMEOUT).returncode
    except subprocess.TimeoutExpired:
        print(f"evidence.py run: stopped after {RUN_TIMEOUT} s: "
              f"{argv if shell else ' '.join(argv)}", file=sys.stderr)
        return 124


# --------------------------------------------------------------------------
# Building and filing (HR-2 5b-5d, 10a)

def identity_env(date):
    env = dict(os.environ)
    for who in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{who}_NAME"], env[f"GIT_{who}_EMAIL"] = IDENTITY
        env[f"GIT_{who}_DATE"] = date
    return env


def rows_for_tree(repo, rev, folders, commit, last_default):
    """One manifest row for every file the folders hold at rev."""
    rows = []
    r = git(repo, "ls-tree", "-r", "-z", "-l", rev, "--", *folders, check=True)
    for rec in r.stdout.decode("utf-8").split("\0"):
        if not rec:
            continue
        meta, path = rec.split("\t", 1)
        mode, kind, oid, size = meta.split()
        if kind != "blob":
            raise RuntimeError(f"{path} is a {kind}, not a file")
        if "\t" in path or "\n" in path:
            raise RuntimeError(f"{path!r} holds a tab or a newline and "
                               f"cannot be filed (HR-2 4)")
        data = git(repo, "cat-file", "blob", oid, check=True).stdout
        rows.append(Row(path, int(size), sha256(data), commit, last_default))
    return rows


def build_move(source, folders, date, push_url=None):
    """HR-2 5b-5d's first half: the move commit and its manifest rows.

    Built in a temporary `git clone --depth 1 --single-branch` of `source`, so
    a push from it sends trees and one commit and never the files themselves.
    Returns (commit, rows, last_default)."""
    with tempfile.TemporaryDirectory(prefix="evidence-build-") as d:
        tmp = pathlib.Path(d) / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--single-branch",
                        "--branch", DEFAULT_BRANCH, source, str(tmp)],
                       check=True, timeout=NET_TIMEOUT)
        last = out(git(tmp, "rev-parse", "HEAD", check=True))
        have = tree_folders(tmp)
        unknown = [f for f in folders if f not in have]
        if unknown:
            raise RuntimeError(f"not run folders at {last[:12]}: {unknown}")
        index = pathlib.Path(d) / "evidence.index"
        env = dict(os.environ, GIT_INDEX_FILE=str(index))
        git(tmp, "read-tree", "--empty", env=env, check=True)
        listing = git(tmp, "ls-tree", "-r", "-z", "HEAD", "--", *folders,
                      check=True).stdout
        git(tmp, "update-index", "-z", "--index-info", data=listing, env=env,
            check=True)
        tree = out(git(tmp, "write-tree", env=env, check=True))
        commit = out(git(tmp, "commit-tree", tree, "-m",
                         "evidence: move run evidence off the default branch",
                         env=identity_env(date), check=True))
        rows = rows_for_tree(tmp, commit, folders, commit, last)
        # 5d, before the push: the count and bytes match the rows.
        n = len(listing.split(b"\0")) - 1
        held = 0
        for rec in git(tmp, "ls-tree", "-r", "-l", "-z", commit,
                       check=True).stdout.decode("utf-8").split("\0"):
            if rec:
                held += int(rec.split("\t", 1)[0].split()[3])
        if n != len(rows) or held != sum(r.size for r in rows):
            raise RuntimeError(f"the commit holds {n} files, {held} bytes, and "
                               f"the rows say {len(rows)}, "
                               f"{sum(r.size for r in rows)}")
        if push_url:
            subprocess.run(["git", "-C", str(tmp), "-c", "push.negotiate=false",
                            "push", push_url,
                            f"{commit}:refs/heads/{BRANCH}"], check=True,
                           timeout=NET_TIMEOUT)
        return commit, rows, last


def file_run(store, staging, dest, date=None, push_url=None):
    """HR-2 10a: one new run as one evidence commit on the current tip.

    Returns (commit, rows). The rows' last_default_commit is empty: the files
    were filed straight to evidence.

    Refused without push_url, before anything is cloned or written. The
    commit is built in a temporary clone deleted on return, so unpushed it
    exists nowhere, and until the docs audit of 2026-12-05 (finding 20) the
    caller still wrote manifest rows citing it."""
    if not push_url:
        raise RuntimeError("file needs --push URL: unpushed, its commit "
                           "would exist only in a temporary clone deleted on "
                           "exit, and its rows would cite a commit nobody "
                           "can fetch; nothing was filed")
    staging = pathlib.Path(staging)
    if run_folder(dest.rstrip("/") + "/x") != dest.rstrip("/"):
        raise RuntimeError(f"{dest} is not an evidence folder path "
                           f"(docs/rig-NAME or docs/outside-reviews-NAME)")
    dest = dest.rstrip("/")
    url = push_url
    date = date or datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    with tempfile.TemporaryDirectory(prefix="evidence-file-") as d:
        tmp = pathlib.Path(d) / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--single-branch",
                        "--branch", BRANCH, "--no-checkout", url, str(tmp)],
                       check=True, timeout=NET_TIMEOUT)
        tip = out(git(tmp, "rev-parse", "HEAD", check=True))
        if git(tmp, "cat-file", "-e", f"HEAD:{dest}").returncode == 0:
            raise RuntimeError(f"{dest} is already on {BRANCH}: evidence only "
                               f"gains files (HR-2 3)")
        index = pathlib.Path(d) / "evidence.index"
        env = dict(os.environ, GIT_INDEX_FILE=str(index))
        git(tmp, "read-tree", "HEAD", env=env, check=True)
        for p in sorted(staging.rglob("*")):
            if not p.is_file():
                continue
            rel = f"{dest}/{p.relative_to(staging).as_posix()}"
            if "\t" in rel or "\n" in rel:
                raise RuntimeError(f"{rel!r} holds a tab or a newline")
            oid = out(git(tmp, "hash-object", "-w", str(p), check=True))
            git(tmp, "update-index", "--add", "--cacheinfo",
                f"100644,{oid},{rel}", env=env, check=True)
        tree = out(git(tmp, "write-tree", env=env, check=True))
        commit = out(git(tmp, "commit-tree", tree, "-p", tip, "-m",
                         f"evidence: file {dest}", env=identity_env(date),
                         check=True))
        rows = rows_for_tree(tmp, commit, [dest], commit, "")
        subprocess.run(["git", "-C", str(tmp), "-c", "push.negotiate=false",
                        "push", url, f"{commit}:refs/heads/{BRANCH}"],
                       check=True, timeout=NET_TIMEOUT)
        return commit, rows


def verify_move(store, evidence_commit, removal_commit):
    """HR-2 5d's second half, and HR-2.1 b's parent: the removal commit is
    built on the commit the evidence commit was built from. Returns a list of
    problems, empty when it holds."""
    problems = []
    rows = [r for r in store.rows.values() if r.commit == evidence_commit]
    if not rows:
        return [f"no manifest row names {evidence_commit}"]
    lasts = sorted({r.last_default for r in rows if r.last_default})
    parent = git(store.root, "rev-parse", "--verify", "-q",
                 f"{removal_commit}^")
    if len(lasts) != 1:
        problems.append(f"the rows naming {evidence_commit[:12]} name "
                        f"{len(lasts)} last default commits; a move is built "
                        f"from one (HR-2.1 b)")
    elif parent.returncode != 0 or out(parent) != lasts[0]:
        problems.append(f"{removal_commit[:12]}'s parent is "
                        f"{out(parent)[:12] or 'none'}, and the evidence "
                        f"commit was built from {lasts[0][:12]}: the removal's "
                        f"first commit has that as its parent (HR-2.1 b)")
    folders = sorted({run_folder(r.path) for r in rows if r.last_default})
    for f in folders:
        lasts = {r.last_default for r in rows if run_folder(r.path) == f}
        for last in sorted(lasts):
            a = git(store.root, "rev-parse", f"{last}:{f}")
            b = None
            for repo in (store.root, store.cache):
                if repo is not None and pathlib.Path(repo).exists():
                    r = git(repo, "rev-parse", f"{evidence_commit}:{f}")
                    if r.returncode == 0:
                        b = out(r)
                        break
            if a.returncode != 0 or b is None:
                raise NotFetched(f"{f}: cannot read its tree at "
                                 f"{last[:12]} or at {evidence_commit[:12]}")
            if out(a) != b:
                problems.append(f"{f}: tree {out(a)[:12]} at {last[:12]} is "
                                f"not {b[:12]} at {evidence_commit[:12]}")
    deleted = git(store.root, "diff", "--name-only", "-z", "--no-renames",
                  "--diff-filter=D", f"{removal_commit}^", removal_commit,
                  check=True).stdout.decode("utf-8").split("\0")
    for p in deleted:
        if p and p not in store.rows:
            problems.append(f"{p} is deleted by {removal_commit[:12]} and has "
                            f"no manifest row")
    return problems


def moved_folders_unchanged(store, base, current=None):
    """HR-2.1 b: before a removal merges, each folder it moves holds, on the
    default branch as it now stands, the tree it has at the evidence commit.
    If not, a file changed after the build, and the removal waits.

    A removal is told by its rows: those added since `base` that name a last
    default commit, where a filing's name none (HR-2 4). `current` is the
    default branch now, `base` when not given. Returns (problems, unfetched,
    checked), checked being the (folder, evidence commit) pairs compared."""
    old = {r.path for r in manifest_at(store.root, base)}
    added = [r for p, r in store.rows.items() if p not in old and r.last_default]
    problems, unfetched = [], []
    for r in added:
        if run_folder(r.path) is None:
            problems.append(f"{r.path} names a last default commit and is in "
                            f"no run folder; a move takes whole folders "
                            f"(HR-2 5a, HR-2.1 a)")
    pairs = sorted({(run_folder(r.path), r.commit) for r in added
                    if run_folder(r.path)})
    ref = current or base
    now = git(store.root, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}")
    if now.returncode != 0:
        raise RuntimeError(f"{ref} is not a commit in this clone, so the "
                           f"default branch as it stands cannot be read")
    now = out(now)
    for folder, commit in pairs:
        theirs = None
        for repo in (store.root, store.cache):
            if repo is not None and pathlib.Path(repo).exists():
                r = git(repo, "rev-parse", "--verify", "-q",
                        f"{commit}:{folder}")
                if r.returncode == 0:
                    theirs = out(r)
                    break
        if theirs is None:
            unfetched.append(f"{folder} at {commit[:12]}")
            continue
        ours = git(store.root, "rev-parse", "--verify", "-q", f"{now}:{folder}")
        if ours.returncode != 0:
            problems.append(f"{folder} is not on the default branch at "
                            f"{now[:12]}, and {commit[:12]} holds it: it "
                            f"changed after the build, so the removal waits "
                            f"(HR-2.1 b)")
        elif out(ours) != theirs:
            problems.append(f"{folder}: tree {out(ours)[:12]} on the default "
                            f"branch at {now[:12]} is not {theirs[:12]} at "
                            f"{commit[:12]}: a file changed after the build, "
                            f"so the removal waits (HR-2.1 b)")
    return problems, unfetched, pairs


def verify_rows(store, base=None):
    """HR-2 8a: every manifest row (added since `base`) against its file at its
    commit, the commit on the evidence branch, and the manifest append-only.

    A six-field manifest (HR-2.2, v12) is read by HR-2.2 d as well: every row
    whose path this checkout holds is checked against that copy with nothing
    fetched, and a row whose correcting_commit changed since `base` is checked
    against its file at evidence_commit as an added row is. A five-field one
    is read exactly as before: until a side's manifest has the column, its
    corrected READMEs have nothing to be read against (v11's interim).

    Returns (problems, unfetched)."""
    problems, unfetched = [], []
    old = {}
    if base:
        try:
            old = {r.path: r for r in manifest_at(store.root, base)}
        except ManifestError as e:
            problems.append(f"the manifest at {base} does not read: {e}")
    for p, r in old.items():
        new = store.rows.get(p)
        # HR-2.2 b: append-only but for one field, which may be filled or
        # replaced and never emptied.
        if new is None or new._replace(correcting="") != r._replace(correcting=""):
            problems.append(f"{p}: its row at {base} was changed or removed; "
                            f"the manifest is append-only (HR-2 4)")
        elif r.correcting and not new.correcting:
            problems.append(f"{p}: its correcting_commit at {base} was "
                            f"emptied; it may be replaced, never emptied "
                            f"(HR-2.2 b)")
    added = [r for p, r in sorted(store.rows.items())
             if p not in old or (store.six
                                 and old[p].correcting != r.correcting)]
    if store.six:
        problems += corrected_rows(store)
    for r in added:
        try:
            if store.in_tree(r.path) and not store.six:
                data = store.root.joinpath(r.path).read_bytes()
                if len(data) != r.size or sha256(data) != r.sha256:
                    problems.append(f"{r.path}: this checkout's copy is not "
                                    f"the bytes its row names")
            data = None
            for repo in (store.root, store.cache):
                data = store._blob(repo, r.commit, r.path)
                if data is not None:
                    break
            if data is None:
                unfetched.append(r.path)
                continue
            if len(data) != r.size or sha256(data) != r.sha256:
                problems.append(f"{r.path}: {len(data)} bytes, "
                                f"{sha256(data)[:16]}... at {r.commit[:12]}, "
                                f"and its row says {r.size}, {r.sha256[:16]}...")
        except OSError as e:
            problems.append(f"{r.path}: {e}")
    for c in sorted({r.commit for r in added}):
        reach = on_evidence(store, c)
        if reach is False:
            problems.append(f"{c[:12]} is not reachable from {BRANCH}")
        elif reach is None and c not in unfetched:
            unfetched.append(f"the {BRANCH} branch, to check {c[:12]} is on it")
    return problems, unfetched


def corrected_rows(store, head="HEAD"):
    """HR-2.2 a and d, on a six-field manifest: every row whose path this
    checkout holds, with nothing fetched. With correcting_commit empty, the
    checkout's copy is the row's bytes. With it set, the path is a run
    folder's README, the commit is an ancestor of `head` and changes that
    path, and the checkout's copy is the file at that commit."""
    problems = []
    for p, r in sorted(store.rows.items()):
        held = store.in_tree(p)
        if r.correcting:
            folder = run_folder(p)
            if folder is None or p != f"{folder}/README.md":
                problems.append(f"{p}: names a correcting_commit and is not a "
                                f"run folder's README (HR-2.2 a)")
                continue
            if not held:
                problems.append(f"{p}: names a correcting_commit and this "
                                f"checkout holds no copy of it (HR-2.2 a)")
                continue
            if git(store.root, "merge-base", "--is-ancestor", r.correcting,
                   head).returncode != 0:
                problems.append(f"{p}: correcting_commit {r.correcting[:12]} "
                                f"is not an ancestor of {head} (HR-2.2 c)")
                continue
            changed = out(git(store.root, "diff-tree", "--root", "--no-commit-id",
                              "-r", "--name-only", r.correcting, "--", p))
            if changed != p:
                problems.append(f"{p}: correcting_commit {r.correcting[:12]} "
                                f"does not change it (HR-2.2 d)")
                continue
            at = store._blob(store.root, r.correcting, p)
            if at is None or store.root.joinpath(p).read_bytes() != at:
                problems.append(f"{p}: this checkout's copy is not the file at "
                                f"its correcting_commit {r.correcting[:12]} "
                                f"(HR-2.2 d)")
        elif held:
            data = store.root.joinpath(p).read_bytes()
            if len(data) != r.size or sha256(data) != r.sha256:
                problems.append(f"{p}: this checkout's copy is not the bytes "
                                f"its row names, and its correcting_commit is "
                                f"empty (HR-2.2 d)")
    return problems


def check_tags(store):
    """HR-2 8a: no tag points at or reaches an evidence commit. Every commit
    on the branch reaches its root, so a tag that reaches any of them reaches
    the root. Returns problems, or None when no evidence tip is held."""
    tips = evidence_tips(store)
    if not tips:
        return None
    repo, tip = tips[0]
    roots = out(git(repo, "rev-list", "--max-parents=0", tip)).split()
    # The tags are in this clone, so the ancestry is asked here. A clone that
    # lacks the branch would answer "not an ancestor" to every tag, which is a
    # check satisfied by finding nothing.
    for root_commit in roots:
        if git(store.root, "cat-file", "-e",
               f"{root_commit}^{{commit}}").returncode != 0:
            raise NotFetched(f"{BRANCH} is not in this clone, where the tags "
                             f"are; fetch it here to check them")
    problems = []
    tags = out(git(store.root, "for-each-ref", "--format=%(refname)",
                   "refs/tags")).split()
    for t in tags:
        c = out(git(store.root, "rev-parse", f"{t}^{{commit}}"))
        for root_commit in roots:
            if git(store.root, "merge-base", "--is-ancestor", root_commit,
                   c).returncode == 0:
                problems.append(f"{t} reaches the {BRANCH} branch "
                                f"({root_commit[:12]})")
    return problems


# --------------------------------------------------------------------------

def parser():
    """The command line, every subcommand and option described: until the
    docs audit of 2026-12-05 (finding 21) --help listed the subcommands'
    names and nothing else."""
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"exit status: 0 done; 1 a check failed, or a refusal; 77 a "
               f"file this clone\nhas not fetched, or 1 for it with "
               f"{REQUIRED_ENV}=1, as in CI's\nevidence job; 2 a usage error. "
               f"`run` exits with its command's status, or\n124 after "
               f"{RUN_TIMEOUT // 60} minutes.\n\n"
               f"{CACHE_ENV} names the evidence cache (default: "
               f"cyanrip-evidence.git\nin the git directory), and {URL_ENV} "
               f"the repository `fetch`\nreads (default: this clone's "
               f"origin).")
    ap.add_argument("--root", type=pathlib.Path, default=ROOT,
                    help="the checkout whose manifest is read (default: the "
                         "one this tool is in)")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="COMMAND")
    p = sub.add_parser("where", help="say where each path's bytes are held: "
                       "tree, clone, cache or NOT FETCHED")
    p.add_argument("paths", nargs="+", metavar="PATH",
                   help="a file path as the manifest names it")
    p = sub.add_parser("cat", help="write one file's bytes to stdout, checked "
                       "against its row when read from git")
    p.add_argument("path", metavar="PATH",
                   help="a file path as the manifest names it")
    p = sub.add_parser("fetch", help="fetch each commit the manifest names, by "
                       "hash at depth 1, into the evidence cache, never into "
                       "this clone")
    p.add_argument("--branch", action="store_true",
                   help=f"also fetch the {BRANCH} branch, for reachability")
    p.add_argument("--url", help=f"the repository to fetch from (default: "
                   f"${URL_ENV}, else this clone's origin)")
    p = sub.add_parser("run", help="run a command where the run folders' "
                       "files are present, in an overlay of this checkout for "
                       "those it lacks")
    p.add_argument("--folder", action="append", default=[],
                   help="a run folder the command reads; repeat it for more "
                        "(default: every run folder)")
    p.add_argument("argv", nargs=argparse.REMAINDER, metavar="-- CMD",
                   help="the command and its arguments, after --")
    p = sub.add_parser("verify-rows", help="CI: check manifest rows against "
                       "their files, their commits against the "
                       f"{BRANCH} branch, and the manifest only gaining rows")
    p.add_argument("--base", help="a default-branch revision: check only the "
                   "rows added since it, and that its own rows are unchanged "
                   "(default: every row against its file)")
    p.add_argument("--current", help="the default branch as it stands, for "
                   "HR-2.1 b's check of a removal (default: --base)")
    sub.add_parser("check-tags", help=f"CI: fail if a tag points at or reaches "
                   f"the {BRANCH} branch")
    p = sub.add_parser("build", help="HR-2 5b-5d: build the move commit for "
                       "the listed run folders in a temporary clone and write "
                       "its manifest rows")
    p.add_argument("--folders", required=True, type=pathlib.Path,
                   help="a file naming each folder to move, one a line")
    p.add_argument("--date", required=True,
                   help="the instant round 33's lap 1 fixes (HR-2 5c)")
    p.add_argument("--source", help="what to clone (default: this checkout)")
    p.add_argument("--manifest-out", required=True, type=pathlib.Path,
                   metavar="FILE", help="where to write the commit's rows")
    p.add_argument("--push", metavar="URL", help=f"push the commit to URL's "
                   f"{BRANCH} branch (default: build it and push nothing, to "
                   f"compare its ID, HR-2 5c)")
    p = sub.add_parser("verify-move", help="HR-2 5d: check a removal commit "
                       "against the move's evidence commit")
    p.add_argument("evidence_commit", metavar="EVIDENCE_COMMIT",
                   help="the move commit, as the manifest's rows name it")
    p.add_argument("removal_commit", metavar="REMOVAL_COMMIT",
                   help="the default-branch commit that deletes the moved "
                        "files")
    p = sub.add_parser("file", help="HR-2 10a: file a staging folder as one "
                       f"commit on the {BRANCH} branch's tip, add its rows and "
                       "copy its README here",
                       usage="%(prog)s [-h] --as DEST --push URL [--date DATE] "
                             "STAGING")
    p.add_argument("staging", type=pathlib.Path, metavar="STAGING",
                   help="the folder to file, outside this checkout, its "
                        "README.md written first")
    p.add_argument("--as", dest="dest", required=True, metavar="DEST",
                   help="its path on the evidence branch: docs/rig-NAME or "
                        "docs/outside-reviews-NAME")
    p.add_argument("--date", help="the commit's author and committer date "
                   "(default: now, in UTC)")
    p.add_argument("--push", metavar="URL",
                   help=f"required: the repository whose {BRANCH} branch the "
                        f"commit is built on and pushed to; without it "
                        f"nothing is filed")
    return ap


def main():
    ap = parser()
    args = ap.parse_args()
    no_background_git()

    try:
        store = Store(args.root)
    except ManifestError as e:
        print(f"FAIL: {MANIFEST}: {e}")
        return 1

    try:
        if args.cmd == "where":
            for path in args.paths:
                print(f"{store.where(path) or 'NOT FETCHED'}\t{path}")
            return 0
        if args.cmd == "cat":
            sys.stdout.buffer.write(store.read(args.path))
            return 0
        if args.cmd == "fetch":
            commits = sorted({r.commit for r in store.rows.values()})
            if not commits and not args.branch:
                print(f"nothing to fetch: {MANIFEST} names no commit")
                return 0
            cache = fetch(store, commits, args.url, args.branch)
            print(f"fetched {len(commits)} commit(s) into {cache}")
            return 0
        if args.cmd == "run":
            argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
            if not argv:
                ap.error("run needs a command after --")
            return run_with_evidence(store, args.folder or store.folders(),
                                     argv)
        if args.cmd == "verify-rows":
            if args.current and not args.base:
                ap.error("--current needs --base: the rows a removal adds are "
                         "those since --base")
            problems, unfetched = verify_rows(store, args.base)
            moved = []
            if args.base:
                more, missing, moved = moved_folders_unchanged(
                    store, args.base, args.current)
                problems += more
                unfetched += missing
            for pr in problems:
                print(f"FAIL: {pr}")
            if problems:
                return 1
            if unfetched:
                return unprobed_or_fail(f"{len(unfetched)} row(s) not fetched,"
                                        f" first {unfetched[0]}")
            print(f"ok: {len(store.rows)} row(s) read cleanly"
                  + (f", those added since {args.base} checked against their "
                     f"files" if args.base else ", each checked against its "
                     "file")
                  + (f"; {len(moved)} moved folder(s) the same on the default "
                     f"branch at {args.current or args.base} as at their "
                     f"evidence commit (HR-2.1 b)" if moved else ""))
            return 0
        if args.cmd == "check-tags":
            problems = check_tags(store)
            if problems is None:
                if store.moved():
                    return unprobed_or_fail(f"no {BRANCH} tip is held here")
                print(f"ok: no {BRANCH} branch yet, so no tag can reach it")
                return 0
            for pr in problems:
                print(f"FAIL: {pr}")
            if not problems:
                print(f"ok: no tag points at or reaches {BRANCH}")
            return 1 if problems else 0
        if args.cmd == "build":
            folders = [ln.strip() for ln in args.folders.read_text(encoding="utf-8").splitlines()
                       if ln.strip() and not ln.startswith("#")]
            source = args.source or f"file://{store.root}"
            commit, rows, last = build_move(source, folders, args.date,
                                            args.push)
            args.manifest_out.write_text(format_manifest(rows), encoding="utf-8")
            print(f"commit {commit}: {len(rows)} file(s), "
                  f"{sum(r.size for r in rows)} bytes, from {len(folders)} "
                  f"folder(s) at {last}"
                  + (f"; pushed to {args.push}" if args.push else ""))
            return 0
        if args.cmd == "verify-move":
            problems = verify_move(store, args.evidence_commit,
                                   args.removal_commit)
            for pr in problems:
                print(f"FAIL: {pr}")
            if not problems:
                print("ok: every moved folder's tree matches, and every "
                      "deleted path has one row")
            return 1 if problems else 0
        if args.cmd == "file":
            commit, rows = file_run(store, args.staging, args.dest, args.date,
                                    args.push)
            merged = {**store.rows, **{r.path: r for r in rows}}
            (store.root / MANIFEST).write_text(
                format_manifest(merged.values(), six=store.six),
                encoding="utf-8")
            readme = args.staging / "README.md"
            if readme.is_file():
                target = store.root / args.dest.rstrip("/") / "README.md"
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(readme, target)
            print(f"commit {commit}: {len(rows)} file(s) under {args.dest}"
                  f", pushed to {args.push}; {len(rows)} row(s) added to "
                  f"{MANIFEST}")
            for r in rows:
                print(f"  cyanrip@{commit}:{r.path} sha256 {r.sha256}")
            return 0
    except NotFetched as e:
        return unprobed_or_fail(str(e))
    except (Mismatch, ManifestError, RuntimeError, FileNotFoundError,
            subprocess.CalledProcessError) as e:
        print(f"FAIL: {e}")
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
