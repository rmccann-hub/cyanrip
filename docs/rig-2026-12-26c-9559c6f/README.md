# Drive test 2026-12-26c: tracks 3 and 5 ripped with the drive's speed state chosen

**What this is.** The two-state test (US-84): `tools/speed-state-test.py`, ours, run by our owner on the BDR-209D (firmware 1.51) on 2026-12-26 from 16:33:20Z to 18:05:08Z, on the reference disc (DiscID `pNtImOkdBm9RMBIalzx0w9cfsYY-`), with `.40` at `9559c6f`. Platterpus is not in it: the test refuses to start while it runs. It loads the disc in Persistent Quiet, which gives the drive's 40x state, and in Performance, which gives 14x, three times each, and rips tracks 3 and 5 four times after each load. That is 24 rips and 48 reads, 12 of each track in each state.

**Where it comes from.** One archive the test packed, `speed-states-20261226t163320z.tar.gz`, sha256 `aae11c045c2fb4e49215367c372a1fa27069a09d0445314c17da31f7d72bf28e`, 276,851 bytes, 99 files, all filed.

| File | What it is |
|---|---|
| `speed-state-test.txt` | The test's own transcript |
| `results.tsv` | One row per read |
| `rips/*/` | Each rip's log and CUE sheet. The audio was deleted on the rig, by design |
| `rips/*.json` | Each rip's `--diagnostics` record |
| `rips/*.txt` | What each rip printed |
| `SHA256SUMS.as-sent`, `SHA256SUMS` | The test's hashes, and ours of what is filed |

**Checks.** All 98 files the sender hashed match. All 24 logs verify with `-Y` and end `Ripping errors: 0`. `tools/redact.py` masked the drive's serial in the 24 records, so those 24 differ from the hashes as sent; it replaced nothing else, and the owner's name was looked for from the local list. **Every row of `results.tsv` was recounted from the logs and the state from the records:** 48 of 48 agree.

## What it establishes

1. **Track 5 follows the state on this disc: 12 of 12 reads right at 40x, 0 of 12 at 14x.** Track 3 read right only at 14x, 3 of 12. *Right* is a whole-track AccurateRip match, v1 or v2.

   | Track | State | Reads | Right | Different checksums |
   |---|---|---|---|---|
   | 3 | 14x | 12 | 3 | 5 |
   | 3 | 40x | 12 | 0 | 5 |
   | 5 | 14x | 12 | 0 | 2 |
   | 5 | 40x | 12 | 12 | 1 |

   All three loads of each state went the same way for track 5, with the order turned round each time. For track 3 this run alone would not show a difference: a split as uneven as 3 of 12 and 0 of 12 comes up by chance about one time in five. It agrees with the earlier runs, below.
2. **The mode chose the state again, 6 loads of 6,** and the state held from the open to the exit of all 24 rips. With the 14 loads of `docs/rig-2026-12-26b-quietmode/` that is 20 of 20.
3. **Every wrong read is wrong in one to three seconds of the track, and nowhere else.** The records hold a checksum per second of audio (`block_crcs`), compared here with a read AccurateRip matches. Seconds count from 0.

   | Track | State | Second (from the start) | Wrong in |
   |---|---|---|---|
   | 5 | 14x | 144 (2:24) | 12 of 12 |
   | 3 | 14x | 251 (4:11) | 9 of 12 |
   | 3 | 14x | 252 (4:12), 244 (4:04) | 2, 1 |
   | 3 | 40x | 251 (4:11) | 11 of 12 |
   | 3 | 40x | 245 (4:05), 252 (4:12) | 4, 3 |

4. **Reads that agree can all be wrong.** At 40x second 251 of track 3 gave one wrong value, `3CA470BA`, in all 11 of its wrong reads, over three loads. The commonest checksum of track 3 was a wrong one in both states: `47EF524E`, 6 of 12, at 40x, and `3D8FCF0C`, 4 of 12, at 14x. Repeats would have settled on either; only the database tells.
5. **The log says nothing about the 33 wrong reads but the mismatch.** All 48 end `read with no error reported`, with no skip and no read error, as the drive and paranoia reported none.
6. **At 40x the drive ripped slower than at 14x here:** track 3 took 139 to 142 s against 96 to 99 s, and track 5 104 to 109 s against 74 to 79 s, 2.0x to 2.3x against 2.9x to 3.2x. **Corrected 2026-12-26:** this said *"here too"*. The rips filed before at 40x ran at 5.9x to 7.8x, more than twice as fast as at 14x.
7. **Nothing was left changed.** At the end the mode was set back to Quiet and the settings page's 256 bytes were the same as at the start. The saved mode read Quiet in all 24 records.
8. **Track 9's pregap: 95 frames in 24 of 24.** 22 were decided from 207 failed reads each one bit from passing the CRC; in the other two (`round1-performance-3`, `round3-persistent-quiet-1`) no read of the search failed it.

## Against every earlier read on file

The evidence branch holds 2,778 other kept reads of these two tracks with per-second checksums, up to `e42eeb44`. 181 of them do not say the state; the rest are counted here by the state at the rip's open.

- **At 14x** the earlier reads give track 3 right in 270 of 700 and track 5 in 3 of 1,458. This run agrees.
- **At 40x** they give track 3 right in 4 of 378 and track 5 in 30 of 61. **Track 5's 12 of 12 here is better than that, and why is not established.** One difference is known: this run loaded in Persistent Quiet, and the one earlier run at 40x that asked the drive for its mode (2026-12-13) was told Quiet, 19 times of 19. Pioneer's help says that in Quiet "The drive will adjust its spinning speed depending on the situation" (**corrected 2026-12-26:** this quoted a paraphrase as Pioneer's words). November's two did not ask. **Added 2026-12-26, found by our owner's other session and checked against our records: "40x" is two behaviors.** Rips that read a track once ran at 5.9x to 7.8x in all three earlier runs, and at 2.0x to 2.3x here, while the drive's capabilities page and GET PERFORMANCE at exit answer the same bytes in both. So this run did not repeat the earlier 40x state, and its result is Persistent Quiet's alone.
- **Two states agreeing is no proof either.** This run suggested it, since no wrong value here came from both. The earlier reads refute it: `66F3AA7F`, track 5's commonest wrong second 144 at 14x, is also what 27 of the 31 wrong reads at 40x gave.

## What it does not say

- **That another disc or drive behaves so.** Two damaged spots, one disc, one drive.
- **Why a state helps.** The state changes the speed and may change more; the drive does not say.
- **That 40x is the better state.** It is for track 5 and it is not for track 3.

## Questions, gaps and next time

- **Questioned:** the drive was in Quiet and declared 14x when the test began, where all 5 loads in Quiet that morning gave 40x. Either it was last loaded in another mode or the state had fallen; nothing on file says. Persistent Quiet did not fall in 12 rips over an hour.
- **Possibly missing:** the state after the last reload, in Quiet. The test set the mode back and compared the settings, and did not write down what the drive then declared.
- **To add next time:** that line, if the test is ever run again. A run in Quiet beside Persistent Quiet would answer the 30 of 61; nothing waits on it.
- **More than we asked:** the seconds of point 3. Reading only those again takes seconds, where the whole track takes minutes. Second 144 of track 5 came right in every read at 40x; second 251 of track 3 in 3 of 12 at 14x and 1 of 12 at 40x, so it still needs many tries and a database to choose.
