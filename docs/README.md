# `docs/`: what each file is, and whether it is current

Every file here is one of five kinds, and the kind says whether it is current
and how it may change. Find a file's kind before citing or editing it.

**Start with three files.** `OPEN-ITEMS.md` is every open item, with where its
detail lives. `SETTLED.md` is every fact not to re-derive, re-checked by
`tools/check-settled.py`. `handshake/STATUS.md` is where the rounds and runs
stand now.

| Kind | Current? | How it changes | Files |
|---|---|---|---|
| **Living** | Yes | Rewritten in place, in the commit that changes what it describes | `OPEN-ITEMS.md`; `KNOWN-ISSUES.md`, the evidence behind our defects and the external bugs worked around here; `SETTLED.md`; `handshake/STATUS.md`; `handshake/README.md`, the procedures and the round table; `OWNER-GUIDE.md`, how our owner runs a test and sends the results; `handshake/run-additions-round-44.md` and `handshake/full-run-round-45.md`, what we ask Platterpus's runs to add; `eac-parity.md`; `TERMS.md`, the one name per thing both projects use, which Platterpus's terms list is held against; `pregap-carry.md`, the audit of the pregap code carried from upstream pull request 115, which `src/pregap.c` cites; `upstream/README.md`, `upstream/defect-reports.md`, `upstream/carried-patches.md` and `upstream/sync-*.md` |
| **Shared or agreed with Platterpus** | Yes | Only as a version both sides ship in a round | The four shared documents, which `tools/seam-sync-check.py` compares across both trees: `handshake/PROTOCOL.md`, `seam-rules.md`, `seam-commands.md` and `OWNERSHIP.md`. Two agreed texts kept beside them: `handshake/HR-1.md`, adopted word for word and hashed in `SETTLED.md`, and `handshake/PROPOSAL-lap-statement-language.md`, LSL v1, whose rule table our lap checker reads. A next version's draft, while it is in a round, in a folder named for it: its texts, sent in a lap for both sides to ship, and removed when they land, as v10's were on 2026-11-17, v12's (`handshake/draft-shared-v12/`) on 2026-12-05 and v13's on 2026-12-09; v14's wording for US-78, agreed in its form (B) by Platterpus's round 46 lap 8 S3 and landed in neither tree, is in `handshake/draft-shared-v14/` from 2026-12-19; until then the files one level up are the version in force |
| **Generated** | As of its generator's last run; a check fails when it is stale | Rerun the generator, never edit by hand | `DEPENDENCIES.md` (`tools/gen-dependency-map.py`); `golden-reference.*` and `sample-interrupted.*` (`tools/gen-golden-reference.py`); `upstream/issues-to-file.md` (`tools/gen-upstream-issues.py`); and, outside this folder, `PROVIDER-CONTRACT.md` (`tools/gen-provider-contract.py`) |
| **Record** | As of when it was filed | Only through its tool, never by hand; a filed lap or run file never changes | Laps: ours as `handshake/round-*.md`, rounds 5 and 6 each as one file from before a lap had its own, and theirs, with what came with them, under `handshake/inbound/`. Runs: each `rig-*/` README, with the run's files on the `evidence` branch, listed in `evidence-manifest.tsv` and read only through `tools/evidence.py`. Outside reviews the same way: each `outside-reviews-*/` README, with the reviews and what they cite on the `evidence` branch. Releases: `release-ledger.tsv` and `release-evidence/`. Checkpoints: `CHECKPOINTS.md`'s record, one row per frozen pair, append only, under the living criteria above it. Filed probe output, replaced whole when its probe is re-run: `accurip-probe.log` and `inert-edit-probe.log` |
| **History** | No: as it stood when it finished | Not at all; a living document supersedes it | `history/`, indexed in its README. On 2026-12-02 the finished plans, the cache-model report as filed upstream, which `tools/gen-upstream-issues.py` still reads, and the three research reports of 2026-11-04 moved there (R43-7), as the operator's seam-automation proposal had in round 44. Two proposals stay where the protocol or a sent lap cites them: `handshake/PROPOSAL-release-cycle.md`, with a banner saying where it stands, and `handshake/PROTOCOL-v5-PROPOSAL-evidence-transport.md`, with a banner saying it was superseded |

**Where two files disagree, the kind decides.** A living or shared file beats
a history file, and a record beats any later summary of it. A generated file
that disagrees with its generator is stale and fails a check. Fix the
summary, never the record.

## The `evidence` branch

An orphan branch holding the files a record cites but this branch does not carry: each rig
session's files, Platterpus's bundles as delivered, and the outside reviews.
- **What it holds:** folders under `docs/`, each named as the record that cites it, such as
  `docs/rig-2026-11-25-1280aa4/`, whose README stays here as its index.
- **How it is indexed:** `evidence-manifest.tsv` here, one row per file with its size, sha256 and
  the evidence commit that added it. `tools/evidence.py verify-rows`, run by CI's `evidence`
  job, checks each new row against its file at that commit.
- **How it changes:** it only gains commits. Files are added by `tools/evidence.py file`, never
  edited; rulesets block deleting and force-pushing it, and nothing is tagged on it. A filed
  README is corrected here, on the default branch, dated; the evidence branch keeps the filed
  bytes.
- **How to read it:** `tools/evidence.py fetch --branch`, then `tools/evidence.py cat <path>`;
  nothing else reads an evidence path (`tests/evidence_readers.py`).

The branch has no README at its root, and that is deliberate (our US-36, from the week review
of 2026-11-10): every file there has a manifest row only the filing tool writes, and a root file
would be the one without one. This section is that README.
