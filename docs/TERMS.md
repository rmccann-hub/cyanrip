# Terms both projects use

**One name per thing, in this tree and in Platterpus's.** Platterpus's round 44
lap 8 S16 asked for it, on our owner's words of 2026-12-04, *"it should all
align for everything"*; our round 45 lap 1 S12 accepted it, and our lap 5 S15
said this tree would hold the list. The list is Platterpus's: their
`docs/ux-design-principles.md` → *Terms both projects use*, read at
`platterpus@6f709594`. A row they add or change is added or changed here in the
same words, in the next lap of ours that reads it.

`tests/terms_both_projects_use.py` parses the table below and refuses each word
in its **Avoid** column in our living documents. It does not read:

- **records**, which keep what was written when it was written: sent and filed
  laps (`docs/handshake/round-*` and `docs/handshake/inbound/`), the proposals a
  round decided (`docs/handshake/PROPOSAL-*` and `PROTOCOL-v*-PROPOSAL-*`),
  round 44's request for its run, `docs/history/`, the filed run
  folders and outside reviews, which `tools/evidence.py` names, the reports
  to upstream (`docs/upstream/`), and the
  Changelog's released sections;
- **the four shared documents** and v13's drafts of them, which change only in
  a version both sides ship;
- **quotes**: inline code (a flag, a field such as `HANDSHAKE-TEST-PIN`, a
  file name or a line a build prints) and words in double quotes, someone's
  words as they said them;
- **identifiers**: a name a program uses, such as `accurip.c` or
  `drivecap.txt`, is not a word a reader is told, and the matcher needs a space
  between two words.

| Term | What it means | Avoid |
|---|---|---|
| **approved build** | The build of this fork a closed round approved, which Platterpus installs and accepts by default: `HANDSHAKE-PIN` in a round's laps, `.37` at `a815ed3` from round 44. | `tested build`, `default build`, `pinned build`, `approved pin`, `production pin` |
| **build under test** | The build an open round is testing, before a close approves it: `.38` at `1a05e185` in round 45, named in `HANDSHAKE-PIN-POLICY`. | `build under review`, `pin under review` |
| **trial build** | A build both projects chose to gather the evidence a round's close needs, named in `HANDSHAKE-TEST-PIN`: not a release, and never treated as one, though a close may make it the approved build (`PROTOCOL.md` §6a). None in use: from round 45 both sides' laps put `none — no trial build` in that field. | `test pin`, `test build` |
| **Full acceptance run** | Platterpus's *Full acceptance* test at its Full size: every section in order, then the other reference-disc tests and the disc swaps, on the rig, which a round's close reads. | `Full run`, `round's run` |
| **Repeat rips** | Platterpus's *Repeat rips ×5* test: five whole-disc rips on the defaults, every track verified in each. *The five-rip run* says the same. | — |
| **Disc census** | Platterpus's *Disc census* test: what one disc declares, and the drive's read-speed cap with it, with no audio read. | — |
| **read-speed cap** | The fastest the drive says it will read, on its capabilities page (MODE SENSE 2Ah) and in GET PERFORMANCE. The drive moves it by itself; neither program sets it. Platterpus's tests that measure what moves it are *Read-speed cap* and its kin. | `read cap`, `speed cap`, `drive cap` |
| **tray lock** | cyanrip's `--lock-tray`: asking the drive to refuse to give up the disc while it reads, and the `Tray lock:` line that says whether it held. | — |
| **secure re-read** | cyanrip's `-Z`: reading a track again until enough reads agree, reported in its `Secure re-read:` row. | — |
| **securing pass** | Platterpus's second cyanrip run after the album pass: only the tracks that need it, each alone, with secure re-read on. | — |
| **AccurateRip** | The database of other people's rips that a rip is checked against, and its checksums. Spelt in full; the short spelling older builds printed is quoted in code only. | `Accurip` |
| **rip report** | Platterpus's own report of one rip, rendered and as JSON, written into the album folder. | — |
| **diagnostics record** | cyanrip's `--diagnostics` JSON file about one run of it. | — |
| **report bundle** | The single file of one rip's logs, report and checks, never audio, that Platterpus's rip pane offers to attach to a message. | `support bundle` |
| **test bundle** | The single file a Platterpus test run leaves, carrying every rip's report bundle, the transcript and the run's report: what our owner uploads here to be filed. | `session bundle`, `acceptance bundle`, `evidence bundle`, `run bundle` |
| **Setup & Updates** | Platterpus's window at Tools → Setup & Updates…: the app, the ripper build, the dependencies and the drive. | `Setup center` |
| **Run tests** | Platterpus's window at Tools → Advanced → Run tests…: the pre-built tests, combinations and test scripts. | — |
| **burn** | Writing a disc, and nothing else (our owner, 2026-11-11; `tests/burn_means_writing.py`). A read is a rip, never a burn. | — |
