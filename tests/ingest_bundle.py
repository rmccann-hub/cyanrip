#!/usr/bin/env python3
"""The bundle ingester must refuse a bundle that says its run failed.

THE DEFECT THIS PINS. The 2026-09-03 acceptance bundle carried
`session/transcript.txt:293` reading `[ FAIL ] ... still not finished after
10800s` and `report.json` with `"ok": false`. Both were in our hands. Neither
was read, and `CC-1 IS MET` went into three documents.

Two properties, and the second is the one that made the first invisible:

  * the run's own verdict is read BEFORE anything else and a failing run exits
    non-zero -- rips inside a failed run are evidence about the ripper, the run
    is not;
  * the not-filed list is the SET DIFFERENCE between the archive and what was
    written, never a sentence somebody typed.

Fixtures are BUILT here rather than taken from a delivered archive. A test that
needs an upload cannot run in a clone, and the states that matter -- a bundle
with no verdict file at all, a passing one, a failing one -- are states no
single real bundle can supply.
"""

import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tarfile
import tempfile

import quiet_git  # noqa: F401  (no git tidies up behind this test)

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE.parent / "tools" / "ingest-bundle.py"
failures = 0


def check(cond, msg):
    global failures
    if not cond:
        failures += 1
        print(f"FAIL: {msg}", file=sys.stderr)


def make(files):
    """Build a .tar.gz containing {name: bytes}. Returns its path."""
    d = pathlib.Path(tempfile.mkdtemp())
    p = d / "bundle.tar.gz"
    with tarfile.open(p, "w:gz") as tf:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return p


def run(archive, *extra):
    r = subprocess.run([sys.executable, str(TOOL), str(archive), *extra],
                       capture_output=True, text=True, timeout=120, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


RIP = b"cyanrip 0.9.4-rc2+platterpus.11 (platterpus-fork-g978f9b0)\nRip completed:  yes (14 of 14 tracks)\n"


def test_a_failing_run_is_refused():
    """report.json ok:false must exit non-zero and say so at the top."""
    a = make({
        "album/x/x.log": RIP,
        "extra/report.json": json.dumps({"ok": False, "counts": {"pass": 217, "fail": 5}}).encode(),
    })
    rc, out = run(a, "--verdict-only")
    check(rc != 0, "a bundle declaring ok:false must exit non-zero")
    check("DID NOT PASS" in out, f"it must say so plainly: {out[:200]}")
    check("ok = False" in out, "it must quote the field it read")


def test_a_failing_transcript_is_refused_even_with_no_report():
    """[ FAIL ] lines alone are enough. The line number must be reported."""
    t = (b"log --- F ---\n" * 40) + b"[ FAIL ] L366  wait-for-rip 10800   (10800.1s)\n"
    a = make({"album/x/x.log": RIP, "session/transcript.txt": t})
    rc, out = run(a, "--verdict-only")
    check(rc != 0, "a transcript with [ FAIL ] must exit non-zero")
    check(":41" in out, f"the failing line's number must be reported: {out[:300]}")
    check("wait-for-rip 10800" in out, "the failing line itself must be quoted")


def test_a_passing_run_is_accepted_so_it_is_not_always_refusing():
    a = make({
        "album/x/x.log": RIP,
        "extra/report.json": json.dumps({"ok": True, "counts": {"pass": 218, "fail": 0}}).encode(),
        "session/transcript.txt": b"log --- all good ---\n",
    })
    rc, out = run(a, "--verdict-only")
    check(rc == 0, f"a passing bundle must be accepted: {out[:200]}")
    check("DID NOT PASS" not in out, "and must not be described as failing")


def test_no_verdict_file_is_NOT_read_as_a_pass():
    """The absence of a verdict is not a verdict. `none` vs `unknown (reason)`."""
    a = make({"album/x/x.log": RIP})
    rc, out = run(a, "--verdict-only")
    check("NO VERDICT FILE FOUND" in out, f"silence must be named: {out[:200]}")
    check("is NOT 'the run passed'" in out,
          "and must be distinguished from a pass in words")


def test_a_clean_transcript_names_what_it_read():
    """Round 28 lap 2 S19-S20 (Platterpus): a clean result printed over nothing.

    An empty transcript printed `no [ FAIL ] lines`, word for word what a
    whole clean run prints, and with no report.json nothing else was said.
    """
    rc, out = run(make({"session/transcript.txt": b""}), "--verdict-only")
    check("no [ FAIL ] lines" not in out,
          f"an empty transcript must not read as a clean one: {out[:300]}")
    check("EMPTY, 0 byte(s)" in out, f"it must say it is empty: {out[:300]}")
    check("is NOT 'the run passed'" in out,
          f"with no `ok` anywhere it must say nothing asserts a pass: {out[:300]}")
    rc, out = run(make({"session/transcript.txt": b"a\nb\nc\n"}), "--verdict-only")
    check("no [ FAIL ] lines in 3 line(s)" in out,
          f"a clean transcript must name how many lines it read: {out[:300]}")


def test_an_archive_with_nothing_to_file_still_writes_its_sums():
    """Nothing filed is still a filing: SHA256SUMS names what was not filed.

    The folder --into names was made only when a file was filed, so an
    archive holding nothing fileable crashed writing SHA256SUMS (exit 1)."""
    a = make({"extra/blob.bin": b"\0" * 32})
    d = pathlib.Path(tempfile.mkdtemp()) / "not" / "there"
    rc, out = run(a, "--into", str(d))
    check("Traceback" not in out, f"it must not crash: {out[-300:]}")
    sums = d / "SHA256SUMS"
    check(sums.exists(), "SHA256SUMS must be written though nothing was filed")
    if sums.exists():
        check("(not filed) extra/blob.bin" in sums.read_text(encoding="utf-8"),
              "the member must be named as not filed")


def test_the_not_filed_list_is_derived_not_written():
    """Every archive member is either filed or named in SHA256SUMS. No third state."""
    files = {
        "album/x/x.log": RIP,
        "album/x/x.cue": b"REM nothing\n",
        "session/transcript.txt": b"clean\n",
        "extra/report.json": json.dumps({"ok": True}).encode(),
        "extra/shot.png": b"\x89PNG\r\n\x1a\n" + b"\0" * 40,
        "extra/blob.bin": b"\0" * 32,
    }
    a = make(files)
    d = pathlib.Path(tempfile.mkdtemp()) / "rig"
    rc, out = run(a, "--into", str(d))
    check(rc == 0, f"a passing bundle must file: {out[:200]}")
    sums = (d / "SHA256SUMS").read_text(encoding="utf-8")
    for name in files:
        check(name in sums,
              f"{name} appears in neither the filed nor the not-filed list -- "
              "a member in no list is exactly the omission nobody can see")
    # the two that carry the verdict must be FILED, not merely named
    for v in ("session/transcript.txt", "extra/report.json"):
        onto = d / v
        check(onto.exists(), f"{v} carries the run's verdict and must be filed")
        check(onto.read_bytes() == files[v], f"{v} must be filed byte-exact")
    # and the binaries must be named as not filed rather than vanish
    for b in ("extra/shot.png", "extra/blob.bin"):
        check(f"(not filed) {b}" in sums, f"{b} must be NAMED as not filed")


def test_cyanrip_records_are_filed_and_other_json_is_named():
    """A --diagnostics record is filed by its schema; any other .json is named.

    Round 39's five-rip run carried 83 records under ripperdiagnostics/, and all
    83 were named as not filed, so the per-second CRCs our round 39 lap 1 S10
    asked for never reached the evidence branch. The schema decides, not the
    folder: the second record sits where no record has been before.
    """
    record = json.dumps({"schema": "cyanrip-diagnostics/13",
                         "rip": {"track_state": []}}).encode()
    files = {
        "album/x/x.log": RIP,
        "extra/report.json": json.dumps({"ok": True}).encode(),
        "ripperdiagnostics/cyanrip-diagnostics-20261111T123533Z.json": record,
        "anywhere/else/record.json": record,
        "COMPONENTS.json": json.dumps({"schema": "platterpus-components/1"}).encode(),
        "SETTINGS.json": json.dumps({"ripper": "cyanrip"}).encode(),
        "broken.json": b"{not json",
    }
    d = pathlib.Path(tempfile.mkdtemp()) / "rig"
    rc, out = run(make(files), "--into", str(d))
    check(rc == 0, f"a passing bundle must file: {out[:200]}")
    sums = (d / "SHA256SUMS").read_text(encoding="utf-8")
    for name in ("ripperdiagnostics/cyanrip-diagnostics-20261111T123533Z.json",
                 "anywhere/else/record.json"):
        check((d / name).exists() and (d / name).read_bytes() == record,
              f"{name} is a cyanrip record and must be filed byte-exact")
        check(f"(not filed) {name}" not in sums, f"{name} must not be named as not filed")
    for name in ("COMPONENTS.json", "SETTINGS.json", "broken.json"):
        check(not (d / name).exists(), f"{name} is not a cyanrip record and must not be filed")
        check(f"(not filed) {name}" in sums, f"{name} must be NAMED as not filed")


def test_a_jsonl_member_is_filed_in_full():
    """US-60: the drive-speed history is a .jsonl, and was named as not filed.

    A bundle carried it under session/artifacts/ and the ingest named it as
    not filed, so the owner's copy of it was renamed `.jsonl.txt` by hand to
    be filed at all. It is filed byte for byte now, and listed with its hash
    as filed; a .json that is not a cyanrip record beside it is still only
    named."""
    history = (b'{"at": "2026-12-05T15:36:38Z", "drive_kbps": 2469}\n'
               b'{"at": "2026-12-05T15:41:38Z", "drive_kbps": 2469}\n')
    name = "session/artifacts/03platterpus/drive-speed-history.jsonl"
    files = {"album/x/x.log": RIP,
             "extra/report.json": json.dumps({"ok": True}).encode(),
             name: history,
             "SETTINGS.json": json.dumps({"ripper": "cyanrip"}).encode()}
    d = pathlib.Path(tempfile.mkdtemp()) / "rig"
    rc, out = run(make(files), "--into", str(d))
    check(rc == 0, f"a passing bundle must file: {out[-400:]}")
    check((d / name).is_file() and (d / name).read_bytes() == history,
          f"{name} must be filed byte-exact")
    sums = (d / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    want = f"{hashlib.sha256(history).hexdigest()}  {name}"
    check(want in sums, f"{name} must be listed as filed, with its hash: {sums}")
    check(not any(l.endswith(f"(not filed) {name}") for l in sums),
          f"{name} must not be named as not filed: {sums}")
    check("(not filed) SETTINGS.json" in "\n".join(sums),
          f"a .json that is not a record is still only named: {sums}")


def test_a_name_outside_into_is_refused_and_nothing_filed():
    """Review C 1.7: every filed name lands under --into. One that resolves
    outside it, by ".." or by being absolute, stops the tool with 3 before
    the first write."""
    top = pathlib.Path(tempfile.mkdtemp())
    for bad in ("../escaped.txt", "album/../../escaped.txt",
                str(top / "absolute.txt")):
        into = top / "staging"
        files = {"album/x/x.log": RIP, "session/transcript.txt": b"ok\n",
                 bad: b"outside\n"}
        rc, out = run(make(files), "--into", str(into))
        check(rc == 3, f"{bad!r} must stop the tool with 3: {rc} {out[-400:]}")
        check(f"  {bad!r}" in out, f"{bad!r} must be named: {out[-400:]}")
        check("Nothing is filed." in out, f"it must say so: {out[-400:]}")
        check(not into.exists() or not any(into.iterdir()),
              f"{bad!r}: nothing may be filed under --into")
        check(not any(top.glob("*.txt")),
              f"{bad!r}: nothing may be written beside --into")
    # A name that climbs and comes back down stays under --into and files
    into = top / "kept"
    rc, out = run(make({"album/x/../x.log": RIP}), "--into", str(into))
    check(rc == 0 and (into / "album" / "x.log").read_bytes() == RIP,
          f"a name that stays under --into must file: {rc} {out[-400:]}")


def test_after_the_move_a_run_is_not_filed_into_the_checkout():
    """HR-2 point 10: once a manifest exists, --into docs/rig-* is refused.

    Run from a copy of the three tools in a directory built here, holding a
    manifest, so this tree's own state is never what decides it."""
    import shutil
    t = pathlib.Path(tempfile.mkdtemp())
    (t / "tools").mkdir()
    for n in ("ingest-bundle.py", "redact.py", "evidence.py", "cyanrip_logs.py"):
        shutil.copy(HERE.parent / "tools" / n, t / "tools" / n)
    a = make({"album/x/x.log": RIP, "extra/report.json": b'{"ok": true}'})
    tool = t / "tools" / "ingest-bundle.py"

    def go(*extra):
        r = subprocess.run([sys.executable, str(tool), str(a), *extra],
                           capture_output=True, text=True, timeout=120, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr
    rc, out = go("--into", str(t / "docs" / "rig-2026-01-01-aaaaaaa"))
    check(rc == 0, f"before the move a run is filed in place: {out[-300:]}")
    (t / "docs" / "evidence-manifest.tsv").write_text(
        "path\tbytes\tsha256\tevidence_commit\tlast_default_commit\n"
        f"docs/rig-2026-01-01-aaaaaaa/x\t1\t{'a' * 64}\t{'b' * 40}\t\n", encoding="utf-8")
    rc, out = go("--into", str(t / "docs" / "rig-2026-01-02-bbbbbbb"))
    check(rc == 2 and "REFUSED" in out and "evidence.py file" in out
          and not (t / "docs" / "rig-2026-01-02-bbbbbbb").exists(),
          f"after the move --into a run folder is refused: {rc} {out[-400:]}")
    rc, out = go("--into", str(t.parent / (t.name + "-staging")))
    check(rc == 0 and "tools/evidence.py file" in out,
          f"filing into a staging directory names the next step: {out[-400:]}")



def test_a_signed_log_redaction_changed_is_checked_as_filed():
    """A signature covers the bytes cyanrip wrote, so a home path replaced in
    a signed line breaks it, and the copy filed is not the copy verified.

    The list said "-Y on every signed cyanrip log filed" and checked only the
    delivered bytes, so on 2026-12-18 it read 104 of 104 while 153 signed logs
    filed from that run did not verify: Platterpus 0.7.138 passed
    --stop-track-file under the home folder. A stand-in for cyanrip -Y accepts
    a log only while its home path is as written, which is what a signature
    over that line does."""
    t = pathlib.Path(tempfile.mkdtemp())
    verifier = t / "fake-cyanrip"
    verifier.write_text("#!/usr/bin/env python3\nimport sys\n"
                        "data = open(sys.argv[2], encoding='utf-8').read()\n"
                        "sys.exit(0 if '/home/' in data or '~/' not in data else 2)\n",
                        encoding="utf-8")
    verifier.chmod(0o755)
    signed = (b"cyanrip 0.9.4-rc3+platterpus.39 (platterpus-fork-gb01dfff)\n"
              b"Invoked as:     cyanrip --stop-track-file /home/someone/rig/stop.txt\n"
              b"Rip completed:  yes (1 of 14 tracks)\nLog FUN512: 0123abcd\n")
    clean = signed.replace(b"/home/someone/rig/stop.txt", b"stop.txt")
    a = make({"album/x/x.log": signed, "album/y/y.log": clean,
              "extra/report.json": b'{"ok": true}'})
    into = t / "staging"
    rc, out = run(a, "--into", str(into), "--cyanrip", str(verifier))
    check(rc == 0, f"the bundle is filed: {out[-300:]}")
    check("2 of 2 verify as delivered" in out,
          f"both logs verify on the bytes delivered: {out[-900:]}")
    check("as filed, after redaction: does NOT verify (exit 2)" in out,
          f"the filed copy redaction changed is checked, and fails: {out[-900:]}")
    check("1 of them were changed by redaction; 0 verify as filed and 1 do not" in out,
          f"the count says how many filed copies verify: {out[-900:]}")
    check("WARNING: 1 filed cyanrip log(s) do not verify" in out and "album/x/x.log" in out,
          f"the warning names the file: {out[-900:]}")
    sums = (into / "SHA256SUMS").read_text(encoding="utf-8")
    check("-Y on the bytes filed here, after redaction: does NOT verify (exit 2)" in sums,
          f"SHA256SUMS records the filed copy's -Y under it: {sums[:900]}")
    check(sums.count("after redaction") == 1,
          f"only the log redaction changed gets the line: {sums[:900]}")

ROOT = HERE.parent
BANNER19 = b"cyanrip 0.9.4-rc2+platterpus.19 (platterpus-fork-g174a134)\n"
BANNER18 = b"cyanrip 0.9.4-rc2+platterpus.18 (platterpus-fork-g51cc789)\n"


def pair_bundle(started, banner, app="0.6.65", steps=None):
    report = {"ok": True, "app_version": app}
    if started:
        report["started_at"] = started
    if steps is not None:
        report["steps"] = [{"elapsed_s": s} for s in steps]
    return make({
        "session/script-report.json": json.dumps(report).encode(),
        "session/rig-check-ripper-version.txt": banner,
        "rips/a.log": banner + b"Rip completed:  yes (14 of 14 tracks)\n",
    })


def pair_lines(out):
    return [l for l in out.splitlines() if l.startswith("  cyanrip:")
            or l.startswith("  app:") or l.startswith("  run ")]


def peer_repo():
    """A stand-in for their tree: two tags, dated as their real ones are."""
    d = pathlib.Path(tempfile.mkdtemp()) / "peer"
    d.mkdir()
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    subprocess.run(["git", "init", "-q", str(d)], check=True, env=env)
    for tag, stamp in (("v0.6.64", "2026-09-29T20:00:00+00:00"),
                       ("v0.6.65", "2026-09-30T02:51:29+00:00")):
        e = dict(env, GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        subprocess.run(["git", "-C", str(d), "commit", "-q", "--allow-empty",
                        "-m", tag], check=True, env=e)
        subprocess.run(["git", "-C", str(d), "tag", tag], check=True, env=e)
    return d


def test_the_pair_is_judged_against_the_ledgers_own_history():
    """Round 30 D3, C4: the report says whether the pair was the newest.

    Our side is read from the commits that added each ledger row, so these
    expectations are facts of this repository's history: `.19`'s row was
    added by 7677b3f at 2026-09-30T00:52:10Z, and `.18`'s on 2026-09-28.
    """
    if not (ROOT / ".git").exists():
        print("UNPROBED: not a git checkout, so the ledger has no history")
        return
    rc, out = run(pair_bundle("2026-09-30T03:07:05+00:00", BANNER19),
                  "--verdict-only")
    lines = "\n".join(pair_lines(out))
    check("cyanrip: NEWEST -- ran 0.9.4-rc2+platterpus.19 at 174a134" in lines,
          f".19 at the Full run's start is the newest release: {lines}")
    check("7677b3f" in lines, f"it must name the commit that published it: {lines}")

    rc, out = run(pair_bundle("2026-09-30T03:07:05+00:00", BANNER18),
                  "--verdict-only")
    lines = "\n".join(pair_lines(out))
    check("cyanrip: STALE" in lines and "0.9.4-rc2+platterpus.19 at 174a134" in lines,
          f".18 after .19 was published is stale, naming the newer: {lines}")

    rc, out = run(pair_bundle("2026-09-29T12:00:00+00:00", BANNER18),
                  "--verdict-only")
    lines = "\n".join(pair_lines(out))
    check("cyanrip: NEWEST -- ran 0.9.4-rc2+platterpus.18" in lines,
          f".18 before .19 existed is the newest: {lines}")
    check("SUPERSEDED" not in lines, f"with no step times there is no end: {lines}")

    # D3's own case, in shape: newest at the start, overtaken before the end.
    rc, out = run(pair_bundle("2026-09-29T20:00:00+00:00", BANNER18,
                              steps=[3600.0] * 6), "--verdict-only")
    lines = "\n".join(pair_lines(out))
    check("cyanrip: NEWEST -- ran 0.9.4-rc2+platterpus.18" in lines
          and "cyanrip: SUPERSEDED DURING THE RUN -- 0.9.4-rc2+platterpus.19" in lines,
          f"a release published mid-run must be named: {lines}")

    rc, out = run(pair_bundle("2026-09-30T03:07:05+00:00",
                              b"cyanrip 0.9.4-rc2+platterpus.19 (platterpus-fork-g1234567)\n"),
                  "--verdict-only")
    check("cyanrip: NOT A RELEASE" in out, f"an unreleased build is named as one: {out[-600:]}")


def test_an_unestablished_pair_is_never_newest():
    """`unknown (reason)`, never newest: no start, no banner, no peer."""
    rc, out = run(pair_bundle(None, BANNER19), "--verdict-only")
    check("run start: unknown" in out, f"no started_at must be named: {out[-600:]}")
    check("NEWEST" not in out, f"nothing is newest without a start: {out[-600:]}")
    a = make({"session/script-report.json": json.dumps(
        {"ok": True, "started_at": "2026-09-30T03:07:05+00:00"}).encode()})
    rc, out = run(a, "--verdict-only")
    check("cyanrip: unknown" in out and "app: unknown" in out,
          f"no banner and no app version must each be unknown: {out[-600:]}")
    rc, out = run(pair_bundle("2026-09-30T03:07:05+00:00", BANNER19),
                  "--verdict-only")
    check("app: ran 0.6.65; unknown whether newest (no --peer" in out,
          f"without their tree the app cannot be judged: {out[-600:]}")
    two = make({
        "session/script-report.json": json.dumps(
            {"ok": True, "started_at": "2026-09-30T03:07:05+00:00"}).encode(),
        "rips/a.log": BANNER19, "rips/b.log": BANNER18})
    rc, out = run(two, "--verdict-only")
    check("the bundle ran 2 builds" in out, f"two rippers are not one pair: {out[-600:]}")



def test_an_ab_pin_the_run_installed_is_not_a_second_pair():
    """A build-comparison run installs the approved pin for its A/B rips and
    puts the build under test back. 2026-12-18 ran .39 with .38 installed for
    six rips, and the pair check said "a run on more than one ripper is not
    one pair". The version probe names the build the run began with; a build
    the run's own install-ripper (fork-pin) step installed is its A/B pin."""
    if not (ROOT / ".git").exists():
        print("UNPROBED: not a git checkout, so the ledger has no history")
        return
    def bundle(pin_installed):
        steps = [{"elapsed_s": 1.0, "source": "install-ripper (fork-pin)",
                  "detail": "install-ripper (fork-pin) -> 51cc789 | Platterpus"}] \
            if pin_installed else [{"elapsed_s": 1.0, "source": "log x", "detail": "x"}]
        return make({
            "session/script-report.json": json.dumps(
                {"ok": True, "app_version": "0.6.65", "steps": steps,
                 "started_at": "2026-09-30T03:07:05+00:00"}).encode(),
            "session/rig-check-ripper-version.txt": BANNER19,
            "rips/a.log": BANNER19 + b"Rip completed:  yes (14 of 14 tracks)\n",
            "rips/b.log": BANNER18 + b"Rip completed:  yes (1 of 14 tracks)\n"})
    rc, out = run(bundle(True), "--verdict-only")
    lines = "\n".join(pair_lines(out))
    check("which its own install-ripper (fork-pin) steps installed for their A/B "
          "rips; the first is judged" in lines
          and "cyanrip: NEWEST -- ran 0.9.4-rc2+platterpus.19 at 174a134" in lines,
          f"the build the probe names is judged, the pin named as the run's: {lines}")
    rc, out = run(bundle(False), "--verdict-only")
    lines = "\n".join(pair_lines(out))
    check("a run on more than one ripper is not one pair" in lines
          and "NEWEST" not in lines,
          f"a second build the run did not install itself is still two rippers: {lines}")

def test_the_app_is_judged_against_their_tags():
    peer = peer_repo()
    rc, out = run(pair_bundle("2026-09-30T03:07:05+00:00", BANNER19, "0.6.65"),
                  "--verdict-only", "--peer", str(peer))
    check("app: NEWEST -- ran 0.6.65, tag v0.6.65" in out,
          f"0.6.65 after its tag is the newest: {out[-600:]}")
    rc, out = run(pair_bundle("2026-09-30T03:07:05+00:00", BANNER19, "0.6.64"),
                  "--verdict-only", "--peer", str(peer))
    check("app: STALE -- ran 0.6.64; v0.6.65" in out,
          f"0.6.64 after 0.6.65 was tagged is stale: {out[-600:]}")
    rc, out = run(pair_bundle("2026-09-30T01:00:00+00:00", BANNER19, "0.6.64",
                              steps=[3600.0] * 4),
                  "--verdict-only", "--peer", str(peer))
    check("app: NEWEST -- ran 0.6.64" in out
          and "app: SUPERSEDED DURING THE RUN -- v0.6.65" in out,
          f"a tag dated mid-run must be named: {out[-600:]}")
    rc, out = run(pair_bundle("2026-09-30T03:07:05+00:00", BANNER19, "0.6.99"),
                  "--verdict-only", "--peer", str(peer))
    check("app: NOT A RELEASE" in out, f"an untagged app is named as one: {out[-600:]}")
    # US-75: in a shallow clone a missing tag proves nothing, so it is unknown
    shallow = pathlib.Path(tempfile.mkdtemp()) / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--no-tags",
                    "file://" + str(peer), str(shallow)], check=True)
    rc, out = run(pair_bundle("2026-09-30T03:07:05+00:00", BANNER19, "0.6.65"),
                  "--verdict-only", "--peer", str(shallow))
    check("app: UNKNOWN -- ran 0.6.65" in out and "NOT A RELEASE" not in out,
          f"a shallow clone without the tag cannot say not a release: {out[-600:]}")


def test_the_banner_is_read_where_a_raw_bundle_keeps_it():
    """The 2026-10-04 runs: a banner the reader could not find, read as absent.

    Two runs stopped at section E before any rip, so they hold no log and no
    rig-check, and the reader printed `cyanrip: unknown (...), which is NOT
    newest` -- while section A's `cyanrip --version` step had relayed the banner
    into the transcript. A third probe path was missed too: the version probe
    is `rig-check-ripper-version.txt` once we file it and
    `session/run/rig-check/ripper-version.txt` in their tarball.

    So: the raw probe is read; a transcript line that IS the banner is read,
    with or without `output: `; a line that only NAMES a build in prose is
    not, since the transcript and DIAGNOSTICS both mention the approved pair;
    and unknown says it cannot be shown newest, which is not a claim that it
    is not.
    """
    start = {"ok": False, "started_at": "2026-10-04T15:20:45+00:00"}
    raw = make({
        "session/run/report.json": json.dumps(start).encode(),
        "session/run/rig-check/ripper-version.txt": BANNER19,
    })
    rc, out = run(raw, "--verdict-only")
    check("ran 0.9.4-rc2+platterpus.19 at 174a134" in out,
          f"the raw tarball's version probe must be read: {out[-600:]}")
    transcript = (
        b"[  ok  ] L274  cyanrip --version   (0.4s)\n"
        b"           exit: 0\n"
        b"           " + BANNER19 +
        b"             [in-container binary] exits\n"
        b"               output: " + BANNER19 +
        b"           INFO  ripper/version  cyanrip 0.9.4-rc2+platterpus.18 "
        b"(platterpus-fork-g51cc789)  [ripper-version.txt]\n"
        b"Approved pair: Platterpus 0.6.63 + cyanrip 0.9.4-rc2+platterpus.18 "
        b"(platterpus-fork-g51cc789) -- verified by handshake round 29.\n"
    )
    only = make({
        "session/run/report.json": json.dumps(start).encode(),
        "session/transcript.txt": transcript,
    })
    rc, out = run(only, "--verdict-only")
    check("ran 0.9.4-rc2+platterpus.19 at 174a134" in out,
          f"a transcript's relayed banner must be read: {out[-600:]}")
    check("2 builds" not in out and "51cc789" not in out,
          f"a build named in prose is not a build that ran: {out[-600:]}")
    none = make({"session/run/report.json": json.dumps(start).encode(),
                 "session/transcript.txt": b"[  ok  ] L1  log hello\n"})
    rc, out = run(none, "--verdict-only")
    check("cyanrip: unknown" in out and "cannot be shown newest" in out
          and "NOT newest" not in out,
          f"no banner anywhere is unknown, not a negative: {out[-600:]}")


def test_every_log_says_how_it_ended():
    """The operator's ask of 2026-10-04: check, in the logs, that the ripper
    finished before the bundle was made.

    A finished rip, an interrupted one and an aborted one each end in a signed
    footer and are named by their own `Rip completed:` text. A log with no
    footer, and one stopped inside its footer, are counted and flagged, with
    the two causes the bundle cannot tell apart. Platterpus's EAC-layout export
    is also a `.log`, and is not ours, so it is not read as one.
    """
    signed = b"Log FUN512: abc\n"
    a = make({
        "session/run/report.json": json.dumps({"ok": True}).encode(),
        "album/done/done.log": BANNER19 + b"Rip completed:  yes (2 of 18 tracks)\n" + signed,
        "album/stop/stop.log": BANNER19 + b"Rip completed:  no (interrupted by SIGTERM, 0 of 14 tracks)\n" + signed,
        "album/cut/cut.log": BANNER19 + b"Tracks:\nRepeating ripping (0 out of 2 matches)\n",
        "album/half/half.log": BANNER19 + b"Rip completed:  yes (1 of 1 tracks)\n",
        "album/done/done (EAC-compatible).log": b"Platterpus rip log in EAC's layout\n",
        "album/done/done.platterpus-securing-pass.txt": BANNER19 + b"Rip completed:  no (interrupted by SIGTERM, 6 of 18 tracks)\n",
        "album/done/done.platterpus-addendum.txt": b"[Platterpus auto-fix addendum]\n",
        # The rig check keeps `cyanrip --version`'s one line, which is no log:
        # on 2026-12-18 it was flagged NO FOOTER
        "session/run/rig-check/ripper-version.txt": BANNER19,
        # A chase re-read's log is one section of a sectioned file, after its
        # header, argv and exit status (2026-12-14's 105; round 46 lap 2 S12)
        "album/done/done.platterpus-verified-read.txt":
            b"=== Platterpus verified-read chase: track 3, attempt 1 ===\n"
            b"argv: cyanrip -l 3\nexit status: 0\n" + BANNER19
            + b"Rip completed:  yes (1 of 18 tracks)\n" + signed
            + b"=== Platterpus verified-read chase: track 3, attempt 2 ===\n"
            b"argv: cyanrip -l 3\nexit status: 143\n" + BANNER19
            + b"Tracks:\nRepeating ripping (0 out of 2 matches)\n",
    })
    rc, out = run(a, "--verdict-only")
    check("ended:     album/done/done.log -- Rip completed:  yes (2 of 18 tracks)" in out,
          f"a finished rip must be named by its own footer: {out[-1200:]}")
    check("ended:     album/stop/stop.log -- Rip completed:  no (interrupted by SIGTERM" in out,
          f"an interrupted rip ends in a footer too: {out[-1200:]}")
    check("NO FOOTER: album/cut/cut.log" in out and "Repeating ripping" in out,
          f"a log with no footer must be named with its last line: {out[-1200:]}")
    check("UNSIGNED:  album/half/half.log" in out,
          f"a footer with no signature stops inside the footer: {out[-1200:]}")
    check("UNSIGNED:  album/done/done.platterpus-securing-pass.txt" in out,
          f"a securing pass's log, renamed .txt, is cyanrip's by its banner (US-75): {out[-1200:]}")
    check("addendum" not in out.split("ENDINGS")[1],
          f"a .txt that does not open with the banner is not a cyanrip log: {out[-1200:]}")
    check("ended:     album/done/done.platterpus-verified-read.txt (section 1 of 2) "
          "-- Rip completed:  yes (1 of 18 tracks)" in out
          and "NO FOOTER: album/done/done.platterpus-verified-read.txt (section 2 of 2)" in out,
          f"each section of a sectioned file is a log, and says how it ended: {out[-1600:]}")
    check("4 of 7 cyanrip log(s) did not reach a signed completion footer" in out,
          f"the count is over cyanrip's logs alone, each section one: {out[-1200:]}")
    check("version:   session/run/rig-check/ripper-version.txt -- the banner alone" in out
          and "NO FOOTER: session/run/rig-check/ripper-version.txt" not in out,
          f"a --version line is named as one and not counted as a log: {out[-1600:]}")
    check("EAC-compatible" not in out.split("ENDINGS")[1],
          f"Platterpus's export is not a cyanrip log: {out[-1200:]}")
    clean = make({"album/done/done.log": BANNER19 + b"Rip completed:  yes (2 of 18 tracks)\n" + signed})
    rc, out = run(clean, "--verdict-only")
    check("every one of the 1 cyanrip log(s) ends with a signed completion footer" in out,
          f"a clean bundle must say what it checked: {out[-600:]}")


def manifest_for(files, extra=b""):
    """MANIFEST.txt as Platterpus writes it since 2026-10-14 (X7): each
    member's SHA-256 in sha256sum's format, a name holding a backslash or a
    newline escaped and its line prefixed with a backslash."""
    out = [b"SHA-256 OF EVERY INCLUDED MEMBER (%d)" % len(files), b"-" * 40]
    for name, data in files.items():
        h = hashlib.sha256(data).hexdigest()
        if "\\" in name or "\n" in name:
            esc = name.replace("\\", "\\\\").replace("\n", "\\n")
            out.append(f"\\{h}  {esc}".encode())
        else:
            out.append(f"{h}  {name}".encode())
    return b"BUNDLE\n" + extra + b"\n".join(out) + b"\n"


def test_a_member_changed_after_export_is_refused():
    """X7: the sender's hash is a second witness. A member whose bytes
    differ from it means the archive is not the bundle they wrote."""
    files = {"album/x/x.log": RIP, "session/transcript.txt": b"log --- ok\n",
             "album/a\\b.cue": b"FILE x\n"}
    sent = manifest_for(files)
    files["session/transcript.txt"] = b"log --- ok, edited\n"
    into = pathlib.Path(tempfile.mkdtemp()) / "staging"
    rc, out = run(make({**files, "MANIFEST.txt": sent}), "--into", str(into))
    check(rc == 3, f"a changed member must stop the tool with 3: {rc} {out[-600:]}")
    check("CHANGED: session/transcript.txt" in out,
          f"the changed member must be named: {out[-600:]}")
    check("REFUSED" in out and "Nothing is filed" in out,
          f"it must say nothing was filed: {out[-600:]}")
    check(not into.exists() or not any(into.iterdir()),
          "and must file nothing")
    check("2 of 3 member(s) the MANIFEST hashes match it byte for byte" in out,
          f"the escaped name must still be matched: {out[-600:]}")


def test_a_listed_member_missing_from_the_archive_is_refused():
    files = {"album/x/x.log": RIP, "session/transcript.txt": b"log --- ok\n"}
    sent = manifest_for(files)
    del files["session/transcript.txt"]
    rc, out = run(make({**files, "MANIFEST.txt": sent}), "--verdict-only")
    check(rc == 3, f"a missing member must stop the tool with 3: {rc}")
    check("LISTED, NOT IN THE ARCHIVE: session/transcript.txt" in out,
          f"the missing member must be named: {out[-600:]}")


def test_matching_hashes_are_counted_and_unlisted_ones_named():
    files = {"album/x/x.log": RIP, "album/a\\b.cue": b"FILE x\n"}
    sent = manifest_for(files)
    rc, out = run(make({**files, "MANIFEST.txt": sent,
                        "extra/late.txt": b"added after\n"}), "--verdict-only")
    check("REFUSED" not in out, f"matching members must not be refused: {out[:800]}")
    check("2 of 2 member(s) the MANIFEST hashes match it byte for byte" in out,
          f"the check must say how many it checked: {out[:800]}")
    check("1 member(s) carry no hash of the sender's, so are not checked: "
          "extra/late.txt" in out,
          f"a member the sender did not hash must be named: {out[:800]}")


def test_a_bundle_with_no_hashes_is_not_called_intact():
    """`none` against `unknown (reason)`: no hash checked is not intact."""
    rc, out = run(make({"album/x/x.log": RIP,
                        "MANIFEST.txt": b"BUNDLE\nsizes only\n"}),
                  "--verdict-only")
    check("gives no SHA-256 for any member" in out
          and "This is NOT 'every member is intact'." in out,
          f"an unhashed bundle must say nothing was checked: {out[:600]}")
    rc, out = run(make({"album/x/x.log": RIP}), "--verdict-only")
    check("NO MANIFEST.txt" in out
          and "This is NOT 'every member is intact'." in out,
          f"a bundle with no MANIFEST must say so: {out[:600]}")


SEND = "send-20261209t120000z"


def sums_for(files):
    """SHA256SUMS as tools/platterpus-gather.sh writes it: sha256sum run from
    inside send-<time>/ on `find .`, so each name starts `./`, sorted by
    name, a name holding a backslash or a newline escaped as sha256sum does."""
    out = []
    for name, data in sorted(files.items(), key=lambda kv: "./" + kv[0]):
        h = hashlib.sha256(data).hexdigest()
        if "\\" in name or "\n" in name:
            esc = name.replace("\\", "\\\\").replace("\n", "\\n")
            out.append(f"\\{h}  ./{esc}\n")
        else:
            out.append(f"{h}  ./{name}\n")
    return "".join(out).encode()


def send_file(files, sums=None):
    """A send file: every file under one send-<time>/ folder, with that
    folder's SHA256SUMS over them (or `sums`, for a list written earlier)."""
    sums = sums_for(files) if sums is None else sums
    return make({**{f"{SEND}/{n}": d for n, d in files.items()},
                 f"{SEND}/SHA256SUMS": sums})


def test_a_send_files_problems_are_filed():
    """US-93: Platterpus's problems.txt, its warnings, errors and crashes
    alone, is filed with every older part of it, whose names end in a number.
    A file whose name only begins so is not."""
    files = {"app/problems.txt": b"2026-12-28 WARNING one\n",
             "app/problems.txt.1": b"2026-12-27 ERROR two\n",
             "app/problems.txt.12": b"2026-12-20 CRASH three\n",
             "app/problems.txt.bak": b"not one of theirs\n",
             "app/myproblems.txt.1": b"nor this\n"}
    into = pathlib.Path(tempfile.mkdtemp()) / "staging"
    rc, out = run(send_file(files), "--into", str(into))
    got = {p.name for p in into.rglob("*problems*")}
    check(rc == 0 and got == {"problems.txt", "problems.txt.1", "problems.txt.12"},
          f"the three parts of problems.txt are filed and nothing like them: "
          f"{rc} {sorted(got)} {out[-600:]}")
    sums = (into / "SHA256SUMS").read_text(encoding="utf-8")
    check(all(f"  (not filed) {SEND}/app/{n}\n" in sums
              for n in ("problems.txt.bak", "myproblems.txt.1")),
          f"what is not filed is named with its hash: {sums}")


def test_a_send_files_sha256sums_is_checked():
    """US-60: a send file's own hashes went unchecked.

    The ingest read sender hashes only from a MANIFEST.txt at the archive's
    root, which a send file has none of, so it printed `NO MANIFEST.txt ...
    no member is checked` over a SHA256SUMS that hashed every file in it,
    and filed a member changed after packing as though it were the
    sender's."""
    files = {"app/log.txt": b"2026-12-05 15:36:38 app started\n",
             "app/log.txt.1": b"2026-12-04 20:06:00 rotated\n",
             "app/drive-speed-history.jsonl": b'{"drive_kbps": 2469}\n',
             "sessions/platterpustestsession20261209t110000z/a\\b.txt": b"x\n"}
    rc, out = run(send_file(files), "--verdict-only")
    check(rc == 0, f"a send file whose hashes match must not be refused: "
                   f"{rc} {out[:900]}")
    check(f"{SEND}/SHA256SUMS, the sender's list in sha256sum's format:" in out,
          f"the list checked must be named: {out[:900]}")
    check("  4 of 4 member(s) the SHA256SUMS hashes match it byte for byte."
          in out.splitlines(),
          f"every file it lists, the escaped name too, must be matched: {out[:900]}")
    check("NO MANIFEST.txt" not in out and "is NOT 'every member is intact'"
          not in out,
          f"a checked send file must not be called unchecked: {out[:900]}")

    sent = sums_for(files)
    edited = dict(files, **{"app/log.txt": b"2026-12-05 15:36:38 app edited\n"})
    del edited["app/log.txt.1"]
    into = pathlib.Path(tempfile.mkdtemp()) / "staging"
    rc, out = run(send_file(edited, sent), "--into", str(into))
    check(rc == 3, f"a changed or missing file must stop the tool with 3: "
                   f"{rc} {out[:900]}")
    check(f"  CHANGED: {SEND}/app/log.txt -- the sender's SHA-256 is "
          f"{hashlib.sha256(files['app/log.txt']).hexdigest()}" in out,
          f"the changed file must be named, with the sender's hash: {out[:900]}")
    check(f"  LISTED, NOT IN THE ARCHIVE: {SEND}/app/log.txt.1" in out,
          f"the missing file must be named: {out[:900]}")
    check("REFUSED: 2 member(s) differ from the sender's SHA256SUMS" in out
          and "Nothing is filed." in out, f"it must say so: {out[:900]}")
    check(not into.exists() or not any(into.iterdir()), "and must file nothing")

    rc, out = run(send_file(files, b"no hashes here\n"), "--verdict-only")
    check(f"{SEND}/SHA256SUMS gives no SHA-256 for any member" in out
          and "This is NOT 'every member is intact'." in out,
          f"a list with no hash in it is not a check: {out[:900]}")


SESSION = "sessions/platterpustestsession20261205t153638z"
INNER = f"{SESSION}/platterpusbundle20261205t153638z.tar.gz"
RIPB = "rip-bundles/aef30093-platterpusbundle20261205t160000z.tar.gz"


def block(out, section, heading):
    """The lines a section prints under one archive's heading, up to the
    next heading or the next section."""
    lines = out.splitlines()
    try:
        s = next(i for i, l in enumerate(lines) if l.startswith(section))
        h = lines.index(heading, s)
    except (StopIteration, ValueError):
        return []
    rest = lines[h + 1:]
    end = next((i for i, l in enumerate(rest)
                if l.startswith("  -- ") or l.startswith("=" * 68)), len(rest))
    return rest[:end]


def test_a_bundle_inside_a_send_file_is_opened_and_filed():
    """US-60: a send file holds each test's bundle as an archive of its own,
    and the ingest named each by its hash and filed nothing in it, so every
    send file was taken apart by hand.

    Each archive inside is now read as a bundle: its MANIFEST.txt checked,
    its verdict, start and endings reported under its own name, apart from
    the other's, and its files filed under the archive's name, as a folder.
    One bundle here passes and one fails, so a failure that reached the
    filing only through an archive inside must still exit non-zero."""
    passing = {
        "album/x/x.log": BANNER19 + b"Rip completed:  yes (14 of 14 tracks)\n",
        "session/run/report.json": json.dumps(
            {"ok": True, "started_at": "2026-12-05T15:36:38+00:00"}).encode(),
        "session/transcript.txt": b"[  ok  ] L1  log hello\n",
        "session/artifacts/x.png": b"\x89PNG\r\n\x1a\n" + b"\0" * 40,
    }
    passing["MANIFEST.txt"] = manifest_for(passing)
    failing = {"session/run/report.json": json.dumps({"ok": False}).encode(),
               "session/transcript.txt": b"log\n[ FAIL ] L9  wait-for-rip 30\n"}
    files = {"app/log.txt": b"2026-12-05 16:04:27 SEND THIS ONE FILE\n",
             "app/zeros.bin": b"\0" * 2048,
             INNER: make(passing).read_bytes(),
             RIPB: make(failing).read_bytes()}
    into = pathlib.Path(tempfile.mkdtemp()) / "staging"
    rc, out = run(send_file(files), "--into", str(into))
    check(rc == 1, f"a failing run inside the send file must exit 1: {rc} {out[-900:]}")
    lines = out.splitlines()
    inner = f"  -- {SEND}/{INNER}: an archive inside it, opened, 5 member(s) --"
    ripb = f"  -- {SEND}/{RIPB}: an archive inside it, opened, 2 member(s) --"
    outer = "  -- the delivered archive's own members --"
    check(lines.count(inner) == 4 and lines.count(ripb) == 4
          and lines.count(outer) == 4,
          f"each archive must head each of the four sections: {out[:1500]}")
    check("  4 of 4 member(s) the MANIFEST hashes match it byte for byte."
          in block(out, "INTEGRITY", inner),
          f"the bundle's own MANIFEST must be checked: {out[:1500]}")
    check("  4 of 4 member(s) the SHA256SUMS hashes match it byte for byte."
          in block(out, "INTEGRITY", outer),
          f"and the send file's list, the bundles' bytes included: {out[:1500]}")
    failed = block(out, "RUN VERDICT", ripb)
    check("  session/transcript.txt: 1 [ FAIL ] line(s)" in failed
          and "  ***  THE BUNDLE SAYS THE RUN DID NOT PASS.  ***" in failed,
          f"the failing bundle's verdict must be read under its name: {failed}")
    passed = block(out, "RUN VERDICT", inner)
    check("  session/run/report.json: ok = True" in passed
          and not any("DID NOT PASS" in l for l in passed),
          f"and the passing one's under its own: {passed}")
    check("  run start: 2026-12-05T15:36:38+00:00 (started_at in "
          "session/run/report.json)" in block(out, "PAIR", inner)
          and any(l.startswith("  run start: unknown")
                  for l in block(out, "PAIR", ripb)),
          f"each bundle's start must be its own: {out[-1500:]}")
    check(any(l.startswith("  UNSIGNED:  album/x/x.log")
              for l in block(out, "ENDINGS", inner)),
          f"the bundle's logs must be read for their endings: {out[-900:]}")

    base = into / SEND / INNER
    for name in ("album/x/x.log", "session/run/report.json",
                 "session/transcript.txt", "MANIFEST.txt"):
        check((base / name).is_file() and (base / name).read_bytes() == passing[name],
              f"{INNER}/{name} must be filed byte-exact under the archive's name")
    check(not (base / "session/artifacts/x.png").exists(),
          "a picture inside is not filed")
    sums = (into / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    for name, data in passing.items():
        h = hashlib.sha256(data).hexdigest()
        check(f"{h}  {SEND}/{INNER}/{name}" in sums
              or f"{h}  (not filed) {SEND}/{INNER}/{name}" in sums,
              f"{name} inside the bundle must be in one list, with its hash: {sums}")
    # To tarfile 2 KiB of zeros is an empty archive; it is no bundle.
    z = sums.index(f"{hashlib.sha256(files['app/zeros.bin']).hexdigest()}  "
                   f"(not filed) {SEND}/app/zeros.bin") if any(
        l.endswith(f"(not filed) {SEND}/app/zeros.bin") for l in sums) else None
    check(z is not None and not sums[z + 1].startswith("#   an archive")
          and f"  -- {SEND}/app/zeros.bin" not in out,
          f"a zero-filled member is named, not opened: {sums}")
    at = sums.index(f"{hashlib.sha256(files[INNER]).hexdigest()}  (not filed) "
                    f"{SEND}/{INNER}") if any(
        l.endswith(f"(not filed) {SEND}/{INNER}") for l in sums) else None
    check(at is not None and sums[at + 1] == f"#   an archive, opened: each of "
          f"its 5 member(s) is filed or named under {SEND}/{INNER}/",
          f"the bundle itself is named by its hash, and said to be opened: {sums}")


def test_an_opened_archives_names_stay_in_its_folder():
    """An opened archive's names are the inner archive's, so each must land
    under the folder that archive is filed as: one that climbs out, even to
    a place under --into, or is absolute, stops the tool with 3 before the
    first write. A link inside is never written. And a member of the send
    file that lands where an opened archive's member would is refused, as
    one would replace the other."""
    top = pathlib.Path(tempfile.mkdtemp())
    for n, bad in enumerate(("../escaped.txt", "../../../app/log.txt",
                             str(top / "abs.txt"))):
        into = top / f"staging{n}"
        inner = make({"session/transcript.txt": b"ok\n", bad: b"outside\n"})
        rc, out = run(send_file({"app/log.txt": b"a\n",
                                 INNER: inner.read_bytes()}), "--into", str(into))
        check(rc == 3, f"{bad!r} inside must stop the tool with 3: {rc} {out[-600:]}")
        check(f"  {bad!r}, inside {SEND}/{INNER}" in out.splitlines(),
              f"{bad!r} must be named with its archive: {out[-600:]}")
        check("Nothing is filed." in out, f"it must say so: {out[-600:]}")
        check(not into.exists() or not any(into.iterdir()),
              f"{bad!r}: nothing may be filed under --into")
        check(not any(top.glob("*.txt")), f"{bad!r}: nothing beside --into")

    d = pathlib.Path(tempfile.mkdtemp())
    p = d / "linked.tar.gz"
    with tarfile.open(p, "w:gz") as tf:
        body = b"ok\n"
        info = tarfile.TarInfo("session/transcript.txt")
        info.size = len(body)
        tf.addfile(info, io.BytesIO(body))
        for kind, name in ((tarfile.SYMTYPE, "session/link.txt"),
                           (tarfile.LNKTYPE, "session/hard.txt")):
            info = tarfile.TarInfo(name)
            info.type, info.linkname = kind, "../../../../../../../etc/passwd"
            tf.addfile(info)
    into = d / "staging"
    rc, out = run(send_file({INNER: p.read_bytes()}), "--into", str(into))
    base = into / SEND / INNER / "session"
    check(rc == 0 and (base / "transcript.txt").read_bytes() == b"ok\n",
          f"a bundle holding links still files its files: {rc} {out[-600:]}")
    for name in ("link.txt", "hard.txt"):
        check(not (base / name).exists() and not (base / name).is_symlink(),
              f"a link inside an opened archive must never be written: {name}")

    into = pathlib.Path(tempfile.mkdtemp()) / "staging"
    inner = make({"session/transcript.txt": b"the bundle's\n"})
    rc, out = run(send_file({INNER: inner.read_bytes(),
                             f"{INNER}/session/transcript.txt": b"a planted one\n"}),
                  "--into", str(into))
    check(rc == 3 and "would be filed on one path" in out
          and f"  '{SEND}/{INNER}/session/transcript.txt'" in out.splitlines(),
          f"two members on one path must stop the tool with 3: {rc} {out[-600:]}")
    check(not into.exists() or not any(into.iterdir()),
          "and nothing may be filed")


GATHER = HERE.parent / "tools" / "platterpus-gather.sh"


def test_a_send_file_the_gather_script_packs_is_filed_whole():
    """US-60 against the producer itself, not a copy of its format.

    tools/platterpus-gather.sh is run, as the owner runs it, on a home
    folder built here: two test sessions, one with a bundle and one without
    (a Disc census makes none), a rip bundle, the app log, a rotated one and
    the drive-speed history. The ingest must file the one file it packs:
    every file the script hashed matches its SHA256SUMS, each bundle inside
    is opened and checked against its own MANIFEST.txt, and every file in
    the send file and in each bundle is filed or named, under its own name.
    The counts are read from the send file and the bundles, not from the
    ingest's output."""
    if not sys.platform.startswith("linux"):
        print("UNPROBED: the gather script was not run: it needs GNU date, "
              "cp and find, so only a Linux host runs it here")
        return
    import datetime
    home = pathlib.Path(tempfile.mkdtemp())
    data, rig = home / ".local/share/platterpus", home / "platterpus-rig"
    now = datetime.datetime.now(datetime.timezone.utc)
    stamps = [(now - datetime.timedelta(minutes=m)).strftime("%Y%m%dt%H%M%Sz")
              for m in (3, 2, 1)]
    (data / "bundles").mkdir(parents=True)
    app = {"log.txt": b"2026-12-05 16:04:27 SEND THIS ONE FILE\n",
           "log.txt.1": b"2026-12-04 20:06:00 an older log\n",
           "drive-speed-history.jsonl": b'{"drive_kbps": 2469}\n'}
    for name, body in app.items():
        (data / name).write_bytes(body)
    bundle = {"album/x/x.log": BANNER19 + b"Rip completed:  yes (1 of 1 tracks)\n",
              "session/run/report.json": json.dumps({"ok": True}).encode(),
              "session/transcript.txt": b"[  ok  ] L1  log hello\n"}
    bundle["MANIFEST.txt"] = manifest_for(bundle)
    tested = rig / f"platterpustestsession{stamps[0]}"
    tested.mkdir(parents=True)
    (tested / f"platterpusbundle{stamps[0]}.tar.gz").write_bytes(
        make(bundle).read_bytes())
    census = rig / f"platterpustestsession{stamps[1]}"
    (census / "session/run").mkdir(parents=True)
    (census / "session/run/report.json").write_bytes(b'{"ok": true}')
    (census / "session/transcript.txt").write_bytes(b"[  ok  ] L1  census\n")
    (census / "shot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    rip = {"rip/y.log": BANNER19 + b"Rip completed:  yes (2 of 2 tracks)\n"}
    (data / "bundles" / f"platterpusbundle{stamps[2]}.tar.gz").write_bytes(
        make(rip).read_bytes())
    stub = home / "bin" / "xdg-open"  # so the script opens no window
    stub.parent.mkdir()
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)
    env = dict(os.environ, HOME=str(home), TMPDIR=str(home),
               PATH=f"{stub.parent}{os.pathsep}{os.environ.get('PATH', '')}")
    r = subprocess.run(["bash", str(GATHER)], capture_output=True, text=True,
                       env=env, timeout=120, encoding="utf-8")
    sent = [l.split(": ", 1)[1] for l in r.stdout.splitlines()
            if l.startswith("UPLOAD THIS ONE FILE: ")]
    check(r.returncode == 0 and len(sent) == 1,
          f"the gather script must pack one file: {r.returncode} "
          f"{r.stdout[-600:]} {r.stderr[-600:]}")
    if len(sent) != 1:
        return
    send = pathlib.Path(sent[0])
    top = send.name[:-len(".tar.gz")]
    with tarfile.open(send) as tf:
        outer = {m.name: tf.extractfile(m).read() for m in tf.getmembers()
                 if m.isfile()}
    packed = [n for n in outer if n != f"{top}/SHA256SUMS"]
    check(len(packed) == 7, f"the script packed 7 files (3 from the app, 2 "
                            f"from the census, 2 bundles; no picture) and a "
                            f"SHA256SUMS: {sorted(outer)}")

    into = home / "staging"
    rc, out = run(send, "--into", str(into))
    check(rc == 0, f"a send file of passing runs must file: {rc} {out[-900:]}")
    lines = out.splitlines()
    check(f"  {len(packed)} of {len(packed)} member(s) the SHA256SUMS hashes "
          f"match it byte for byte." in lines,
          f"every file the script hashed must match its SHA256SUMS: {out[:1500]}")
    check(not any("carry no hash" in l for l in block(
        out, "INTEGRITY", "  -- the delivered archive's own members --")),
          f"the script hashes every file it packs: {out[:1500]}")
    check("  3 of 3 member(s) the MANIFEST hashes match it byte for byte."
          in lines, f"the test's bundle must be checked: {out[:1500]}")

    sums = (into / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    every = dict(outer)
    for name, body in outer.items():
        inner = None
        try:
            with tarfile.open(fileobj=io.BytesIO(body)) as tf:
                inner = {m.name: tf.extractfile(m).read()
                         for m in tf.getmembers() if m.isfile()}
        except tarfile.TarError:
            pass
        for n, b in (inner or {}).items():
            every[f"{name}/{n}"] = b
    check(len(every) == 8 + 4 + 1,
          f"the send file holds 8 files, its bundles 4 and 1: {sorted(every)}")
    for name, body in every.items():
        h = hashlib.sha256(body).hexdigest()
        check(f"{h}  {name}" in sums or f"{h}  (not filed) {name}" in sums,
              f"{name} must be filed or named, with its hash: {sums}")
    for name in (f"{top}/app/drive-speed-history.jsonl",
                 f"{top}/sessions/{census.name}/session/transcript.txt",
                 f"{top}/sessions/{tested.name}/platterpusbundle{stamps[0]}"
                 f".tar.gz/session/run/report.json",
                 f"{top}/rip-bundles/platterpusbundle{stamps[2]}.tar.gz/rip/y.log"):
        check((into / name).is_file() and (into / name).read_bytes() == every[name],
              f"{name} must be filed byte-exact")


for name, fn in sorted(globals().items()):
    if name.startswith("test_") and callable(fn):
        fn()

if failures:
    print(f"{failures} check(s) failed", file=sys.stderr)
    sys.exit(1)
print("all ingest-bundle checks passed")
