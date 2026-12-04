# Rig session 2026-12-04: the Disc census, six discs read by `.37` through Platterpus 0.7.133

**What this is.** Round 44's Disc census (our lap 1 S34), run by the owner on the BDR-209D on 2026-12-04 from 19:53:37Z to 20:06:18Z, after the Full run (`docs/rig-2026-12-04-a815ed3/`). Six discs, one Platterpus `disccensus` session each. Each session ran one `cyanrip -N -d /dev/sr0 -I --read-vendor-settings --diagnostics` on `.37` at `a815ed3`, and ripped nothing. The owner's word on the discs, 2026-12-04:
- **These are all the discs the owner has for now:** *"realistically for our testing short term its what i have. i will look more"*.
- **Disc 5**, Rammstein's *Mutter*, *"may have been burned from a rip to mp3 and not properly (20 years ago)"*.
- **Disc 4** is a small band's own release: *"likely burned on someones pc, but i have not idea how or what they used"*.

**Where it comes from.** One archive, uploaded by the owner on 2026-12-04 as `platterpustestsession20261204t.tar.gz`, sha256 `82acbf897d42595a1ddb977e16481363353f1f934ea61ca935abdfcc4ee9d72f`, 64,312 bytes: six session folders, 24 files, all filed.
- **No sender's hash.** The archive has no `MANIFEST.txt`, so no file is checked against a hash Platterpus wrote; `SHA256SUMS` gives each file's hash as filed.
- **Personal details.** `tools/redact.py` replaced 5 home-folder paths in each session's `transcript.txt` and `report.json`, 60 in all. Checked against the owner's names list, no name.

**Checks.** Each session's `report.json` reads `ok: True`, pass 18, fail 0, info 4. Every read opens `cyanrip 0.9.4-rc3+platterpus.37 (platterpus-fork-ga815ed3)`, says `released build`, and exits 0. An `-I` read writes no log, so there is no signature to verify.

## The six discs

| # | Read from | The disc | Tracks, time | DiscID | Drive's current profile | GET PERFORMANCE's last LBA | Cap | ISRC | AccurateRip |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 19:53:39Z | *Roots Music: An American Journey* (MusicBrainz) | 18, 58:20.25 | `zxtbw2JgJ.kZBiyIcKOQvn2ZTUM-` | CD-ROM (`0008h`) | 262524, the last sector before the lead-out | 40x | none on 18 | found |
| 2 | 19:55:45Z | the same release (MusicBrainz) | 16, 57:47.65 | `bkyFFk2LvIJXMj3E1Is2rA8Rj9U-` | CD-ROM | 260089, the last before the lead-out | **14x** | none on 16 | found |
| 3 | 19:57:40Z | the same release (MusicBrainz) | 16, 61:34.30 | `rBin7wC6wjdr7ZsrLr.6j6rYAkA-` | CD-ROM | 277079, the last before the lead-out | 40x | a code on 13, none on 3 | found |
| 4 | 19:59:27Z | a small band's own release (the owner); not in MusicBrainz | 16, 62:08.02 | `PKt4tUZ9zkm_5aEh6ButPQLlNs0-` | CD-ROM | **359845**, 80,243 sectors past the lead-out at 279602 | 40x | all-zero on 16 | not found |
| 5 | 20:02:38Z | Rammstein, *Mutter*, burned (the owner); not in MusicBrainz | 11, 45:18.17 | `83jwDRaSUuT.GTqbBXMLHeQRAKw-` | **CD-R (`0009h`)** | **359848**, 155,981 past the lead-out at 203867 | 40x | none on 11 | not found |
| 6 | 20:06:03Z | the reference disc (MusicBrainz: The Police, *Every Breath You Take: The Classics*) | 14, 59:42.57 | `pNtImOkdBm9RMBIalzx0w9cfsYY-` | CD-ROM | 268706, the last before the lead-out | 40x | a code on 14 | found |

The times are each record's `started_at`. The disc names are MusicBrainz's, from Platterpus's snapshot after each read, or the owner's. The profile is GET CONFIGURATION's header, bytes 6 and 7, in each record's `drive_declared.configuration`. The last LBA is the end of GET PERFORMANCE's one descriptor, in `drive_declared.read_performance`. The lead-out is the MusicBrainz TOC's third number less 150.

## What it establishes

1. **A recordable disc, read here for the first time (HW-5).** Disc 5 prints `Recordable:     yes, CD-R (drive's current profile)`, from a current profile of `0009h`. No log filed before this one prints `yes`: the evidence branch, searched at `c5b374e5`, holds 1,077 `Recordable:` lines reading `no, CD-ROM` and 77 reading `unknown`.
2. **Disc 4 may be a recordable disc that `Recordable:` calls `no`.** The drive gives its current profile as `0008h`, CD-ROM, and `.37` prints `Recordable:     no, CD-ROM (drive's current profile)`. But GET PERFORMANCE's descriptor ends at LBA 359845, about 80 minutes. That is where the CD-R's ends (359848), while each of the four pressed discs' ends on the last sector before its lead-out. The owner believes disc 4 was burned. **Not established:** that it is a CD-R. If it is, `Recordable:`'s `no` is wrong on it, though its parenthesis says only what the drive answered.
3. **The drive's read cap moved between discs, minutes apart (HW-12, HW-25).** Five discs drew 40x; disc 2 drew 14x, read 2 minutes after disc 1 at 40x and 2 minutes before disc 3 at 40x. On each disc, page 2Ah and GET PERFORMANCE agree: maximum and current read speed 40.0x with 16.4x to 40.0x, or 14.0x with 5.7x to 14.0x. **The reference disc drew 40x at 20:06Z.** It drew 14x throughout the Full run, which ended at 07:59:38Z that day. Pioneer's settings were the same 256 bytes on all six. No session's kernel log holds a line about the drive (`kernelcensus.txt`, `journalctl -k` from each session's start, exit 0, no problem recorded). The minutes between sessions are not covered.
4. **The census rows (our lap 1 S33).** None of the six discs settles any of these:
   - **CD-TEXT** (HW-4): `none reported by libcdio (absent, or unreadable by this driver)` on all six.
   - **An MCN** (HW-19): `none (libcdio returned none)` on all six.
   - **Pre-emphasis** (HW-7, HW-23): the bare `none detected` on all 91 tracks. So the sub-code read ran and answered on every track, as on the reference and damaged discs before.
   - **A pregap before track 1** (HW-11, HW-21): track 1 starts at LSN 0 on all six, after the lead-in's 150 frames, so none prints `Pregap sample peak:`.
   - **A data track or an Enhanced CD** (HW-15): all 91 track blocks print `Disc ISRC:`, which `.37` prints only for an audio track, and none prints `Data bytes:`, the data track's line (`src/cyanrip_log.c:909` and `:922`).
   - **An ISRC that is not an ISO 3901 code** (HW-15): none. Discs 3 and 6 give codes. Disc 4 gives `none (libcdio returned none, and a Q frame of the track carried an all-zero ISRC)` on all 16 tracks. That is the first reading of that form on a drive: no run filed before this one carries it (the evidence branch, searched at `c5b374e5`).
   - **The two-search clause** (HW-5): not printed. 74 pregaps came from the sub-channel and 6 from the lead-in, and no `Pregap source:` line names two searches.

## What it does not establish

- **What disc 4 is.** The drive's profile and its performance descriptor disagree, and the owner does not know how it was made.
- **What sets the drive's read cap.** It changed with the disc, and was then the same for each disc's whole read. That fits a cap set when a disc is loaded, which nothing here shows.
- **Any census row on another disc.** The owner may find more discs.

## Questions, gaps and next time

**Questioned:**
- **`Recordable:` on disc 4**, point 2. What would settle it: the disc's ATIP, which a recordable disc carries and a pressed one does not, read on the rig with a read-only command such as `cdrdao disk-info --device /dev/sr0`. Ours to ask, the owner's to run. If disc 4 is a CD-R, `Recordable:` reports a profile as a fact about the disc, a wording to propose in a lap, never reworded silently.
- **The cap changing with the disc**, point 3. It corrects our reading of 2026-12-01 that the cap *moves between sessions, not discs* (HW-12).

**Possibly missing:**
- **The kernel log between sessions.** Each session's starts at its own start.
- **A disc with any of the census rows' features.** The owner will look for more.

**To add next time:**
- **The same disc loaded several times,** with one `cyanrip -I` probe each time, to see whether a load sets the cap. It reads nothing but the probe, so it costs minutes (Platterpus's to script).
- **An ATIP read in the census** (a lap's proposal, ours or theirs), so a disc's medium is read from the disc, not inferred from its profile.

**More than we asked:** the drive's full declarations for six more discs, in each record's `drive_declared`.
