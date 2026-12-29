Unreleased
==========
**An eleventh report for upstream's second comment, number 56: one bad sector in a silence moves the whole next track, under `ripped and encoded successfully!`** (US-113). Run on a build of their `648b1dd`, before and after a change of theirs built for it. `docs/upstream/comment-items-46-to-56.md` takes the place of `comment-items-46-to-55.md`, and nothing has been posted (OW-15).

**The new `AccurateRip 450:` line no longer says that a track matched under a line that says it did not** (US-101, for `.43`; the fresh reader of `.43`'s code). For an entry of confidence 0, which only a broken answer from the database holds, dumbass us printed `not found` and, two lines down, `not looked up: the whole track matched`. It reads `(not looked up: AccurateRip lists the whole track at confidence 0)` there.

**`-c` past a release's discs was not the only refusal that change brought** (US-106, for `.43`). Four other answers about a release found by the disc's ID now end the rip at exit 64 as they always did for one named with `-R`, and dumbass us did not say so: a release that lists no discs, one whose list is empty, one with several discs this could be, and one with none of its length. Each already printed why, and then ripped the disc with every track untitled.

**The log keeps what a full disk has no room for, and writes it as soon as it has** (US-112, for `.43`; the fresh reader of `.43`'s code). Dumbass us emptied the half-written track under `-K` to give the log its room, and never counted the moment before that, in which the end of the track's block met the full disk and was dropped: 23 of 48 logs came out unsigned with a hole in them beside two free megabytes. The missing lines now go in where they belong, in the log and in the CUE sheet, with and without `-K`, and all 48 are whole and signed. A log is unsigned, and named, only where the disk never has room again, and then it ends there instead of skipping lines.

**A long run of bad sectors no longer takes longer to read than it did** (US-97, for `.43`; the fresh reader of `.43`'s code). Reading each frame by itself asks the drive nine times for one it will not give, and dumbass us did that for every frame of a scratch. A frame after one that stayed bad is asked for once now: a hundred bad sectors in a row take 1,694 failed reads, against 2,486 without this and 1,720 in `.42`.

**One bad sector in a silence no longer moves the music after it** (US-113, for `.43`; the fresh reader of `.43`'s code). This is the worst one yet: at the default settings, a sector the drive would not give in the silence at a track's end could put the whole of the next track 256 samples out of place, and the log said `read with no error reported` over it. The library fills the gap with silence, takes the gap for a drift of the drive's, and keeps the drift over a seek. Dumbass us had met that very drift at `-P 1`, wrote that it was gone for a drive, and never looked at `-P 3`. A drift learned after a skip is no longer believed: from the skip on, each frame is read by itself until the drive gives one, and the library starts afresh there. On images as a drive, 17 of 576 such sectors moved a track and none does now; upstream's program does it too.

**`Filled in:` says what it filled in and what it did not, and no longer calls the rest silent** (US-97, for `.43`; the fresh reader of `.43`'s code). Dumbass us wrote `1 silent` for every frame the second read did not settle, and one that did not fit what paranoia had of it is not silence: on an image whose reads move about, frames counted so held most of their audio. The line is `    Filled in:   10 frames read without paranoia: 9 used, unverified; 1 not filled`, and the record's field is `not_filled`. No release has had the other wording.

**A test no longer needs the machine to be fast.** `accurate_stream_measured` read a disc image and asked that all four reads be called faster than a seek, under 6 ms. On a busy machine in CI one was not, the line said so, and dumbass us had written a test that failed the program for being right. The test holds the clock still now, so a read of an image takes no time on any machine; one of the 8 ms a drive takes is tried as before. No other test holds that limit to a real clock.

**Five tests have time enough on a slow machine.** Fedora's job in CI was killed in `Rig tools` at 30 s, where it had taken 13 on three runs the same evening. Dumbass us would have re-run it and moved on; every long test in that job had taken 1.5 to 2.6 times its usual time, so the machine was slow and the limit was ours. The five that used more than half of theirs that day, that one, `Items delta`, `Handshake wire conformance`, `Release gate` and the upstream issues' own, have over five times what they usually take.

**Ten more reports for upstream are written, 46 to 55, and run on their code** (`docs/upstream/comment-items-46-to-55.md`, for our owner to paste after the first). A bad sector that takes nine good ones with it, a queue that costs its length squared, a crash where memory runs out, and seven smaller ones. For nine the whole change is quoted, and each was built into upstream's `648b1dd` and run: a 74-minute track's end took 11.2 s there and takes 0.5. Our own fix for the first, 46, was run on ours alone, and the report says so. `SETTLED.md` has a row for each, which fails when upstream mends it. Dumbass us had found most of these in our own unpublished builds, and only then asked whose they were first.

`PROVIDER-CONTRACT.md`, its JSON, `docs/golden-reference.log`, its diagnostics record, the interrupted sample and `docs/DEPENDENCIES.md` were **generated by `049fb42a`** and **committed in the commit carrying this sentence**, for `.43`'s changes, which wait for `.42` to be published.

**A slow package mirror no longer ends a CI job before its first test.** Three jobs died so on 2026-12-28, ten minutes into installing, with Azure's mirror still sending at a trickle. Dumbass us had told apt what to do about a mirror that is silent and nothing about one that is slow, and re-ran the jobs by hand. `.github/apt-install.sh`, which every Ubuntu job installs with now, gives a mirror three minutes to deliver, then takes the next, and keeps what it has; only the fetching is timed, since an install cut off half way leaves a broken machine. `tests/workflows.py` runs it on a fast mirror, one slow once and one slow always, and refuses a job that calls apt itself.

**Under `-K` too, a full disk no longer cuts off the log** (US-112, for `.43`). The file the disk has no room for is emptied before the rip hears of it, and what its encoder says waits for the closing block, as without `-K` since `.42`; so the log says which file, why, and signs itself. Dumbass us had fixed the default and written the other half down as a limit.

**At `-P 1`, a bad sector near either end of a disc costs itself, and is counted** (US-110 and US-111, for `.43`; `.42`'s second reader). One among the last few came out silent under `Track 3 read with no error reported.`, exit 0. One among the first six of a disc image put whole tracks after it out of place, by up to eight frames, because the library takes its own silence for a drift of the drive and never forgets one. Dumbass us had tested that level with a bad sector in the middle of a disc and nowhere else. A frame that will not read by itself is an error now whatever the library said, and in an image a frame it lost its place over is read by itself, with the library started afresh. `bad_sector_places` gains eight places at `-P 1`, twice over. `Filled in:` says `paranoia did not deliver` where its draft said `gave no audio for`, since some of these it gave from the wrong place.

**A title can no longer make a log line read other than it is** (US-109, for `.43`). Unicode has nine invisible characters that reorder the text after them, and the log wrote them raw, so one in a title could show a reader what the file does not say. Each is now written as its name, `<U+202E>`, as a line break has been; the tags keep what the disc or MusicBrainz gave. The marks a Hebrew or Arabic title is spelled with stay as they are. Dumbass us had escaped everything a program could misread and nothing a person could.

**A cover the server refused is no longer called `not found!`** (US-108, for `.43`). A busy Cover Art Archive's 503 read the same as a release with no cover, so dumbass us reported what a server had never said. A 404 or a 410 reads as before; any other answer is given as it came: `Unable to get cover art "Front": the server answered with HTTP code 503!`. What the rip does next is the same.

**A title with a quotation mark no longer breaks the CUE sheet** (US-107, for `.43`). Under `-T os_simple` and `-T os_unicode`, "Heroes" gave `FILE "1 - "Heroes".flac" WAVE`, a name that ends before it begins, and a title with a line break in it put a line of its own in the sheet. The format has no way to write either, so both are now substituted in a file's name in every mode, as they always were in the default one. Dumbass us had asked what the operating system allows and never what the sheet does. The new test holds every sheet to the files beside it. **And the sheet's own comment said it was written all at once,** which stopped being true when it became one line at a time.

**`-c 3` on a release of two discs is refused, not ripped without titles** (for `.43`). For a release found by the disc's own ID, the program printed `Invalid disc number 3, release only has 2 CDs` and then ripped the whole disc with every track `Unknown track`, at exit 0: dumbass us said what was wrong and then did it anyway. It now ends at exit 64 before any read, as it always has for a release named by `-R`'s ID. The session that keeps our owner's skills found it by reading. The test answers the lookup from a server of its own, through the real MusicBrainz library, so for the first time the suite also shows a found release's titles in the files.

**Every track's log gives its checksum of frame 450** (US-101, for `.43`): `AccurateRip 450: 33334444 (not looked up: the whole track matched)`. It is one of the four values a submission to AccurateRip carries, and a track that ripped well had none in the log. Platterpus agreed the form in its round 48 lap 8 S9, and its 0.7.144 has to be out first, since every release of theirs before it would take the line for a match on one frame alone.

**A test that could not fail now can.** The log's test that a matched track's frame 450 is not looked up ran on a track with no checksums worked out, whose block has no AccurateRip line of any kind, so dumbass us had been passing it for the absence of something it could never have printed.

**One raw re-read is `1 read`** (US-98, for `.43`): `raw P-W of LSN 21078: 1 read; 0 failed the CRC; ...` was `1 reads`, in a track's block and in the closing one's. Platterpus's 0.7.144 takes both and has to be out first. Their readers copy ours word for word, so it took two repositories, two releases and a round to correct one letter of dumbass us's.

**One bad sector costs one sector** (US-97, for `.43`). The library that reads the disc skips two sectors at a time and asks for many at once, so a single unreadable one took up to nine good ones into silence with it, in every build so far and in upstream's, and the log counted the errors and never the loss. Each such frame is now read once more by itself, and a track that needed it says how many came back: `Filled in:   10 frames paranoia did not deliver, each read once without it: 9 used, unverified; 1 silent`. Measured on a disc image at eleven places, and with `-P 1`, `-P 2`, `-r 3` and `-Z 2`; on no drive yet (HW-37). The record says it as `filled_in_frames`, schema `/19`. The new log line goes to Platterpus in round 49 before any release has it.

**`.42` is proved at `132256ae`, and `STATUS.md` names it** in place of `1cac8a8a`, `85394e6c` and `a12f0066`: 268 of 268 tests from a clean checkout, an archive build that names itself and signs a log that verifies, and a comparison with `.41`, file by file, in all thirteen formats: the same audio, tags, names, modes and exit codes, and one line more in the log. Dumbass us started the first proof of the day under `nohup`, which has every program ignore the hang-up signal, and had to run it again when the test that sends one failed.

`PROVIDER-CONTRACT.md`, its JSON, `docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `153d7901`** and **committed in the commit carrying this sentence**, which is `.42`'s candidate in place of `a1046363`, whose repairs had the three faults above.

**Three faults in those very repairs, found by the same reader an hour later,** and in no build that was published.
- **A slow disk no longer counts as the drive's speed.** A track's block waits for the files before it, and dumbass us took the track's time after the wait: with a slow disk under track 1, track 2 read at 7.4x where it had read at 50x, and Platterpus takes a drive's speed from that line. The time is taken when the read ends. `slow_disk_is_not_the_drive` holds the two lines and the record to it.
- **A tag edited behind a large cover is seen.** We knew a file again by its first and last 64 KiB, *where every format keeps its tags*, which nobody had checked: FFmpeg writes a FLAC's cover before them, and a cover of 188 KB hid an edit of the title completely. All of the file is compared now.
- **`nothing was read` said too much,** since the contents and the pregaps had been: `no track was read`.
- **And two waits it suspected:** the last track's file is waited for before the album's loudness is logged, and a disk that does not answer is named after ten seconds, `Still waiting: the writing of the tracks already read`, where the rip would have stood still without a word.

`PROVIDER-CONTRACT.md`, its JSON, `docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `5113a281`** and **committed in the commit carrying this sentence**, which is `.42`'s candidate in place of `a12f0066`.

**`.42` is held back a third time: `a12f0066` fails rips that went well.** It was green in all ten CI jobs and proved from a clean checkout, and dumbass us were about to name it, when our second reader's report came in: a renamed album folder ended a good rip as three encoder failures, and seven smaller faults. Each is above, with a test that fails on that build. `STATUS.md` names none of the three builds to take, and gives the three lines `.42` now prints that our round 48 lap 9 does not.

**A file written over in place is asked onto the disk like every other** (`.42`'s second reader). A track whose name is a link is written over and not replaced, and that last write was closed and not asked for, under a record of ours that said each file was. The record is right now, and says what stays outside it: `-K`, and macOS, whose `fsync()` stops at the drive's own memory. **Two older faults of `-P 1`** the same reader found are open as US-110 and US-111, and `-K`'s side of the full disk as US-112: at `-P 1`, a bad sector among the last few of a disc is lost under `read with no error reported`, in `.41` as well. Dumbass us had only ever broken the middle of a disc at that level.

**A full disk no longer cuts off the log, and says which track it cost at once** (`.42`'s second reader). With each track written as it ends, the first one the disk had no room for left none for the log either: it stopped there, unsigned, and dumbass us said nothing until the whole disc had been read, to a log that could not hold it.
- **A file whose write fails for want of room is emptied,** and the log says so by name: `Not written whole: PATH (emptied, to leave room for the log)`. Half a WAV is no track. Another failure leaves what was written, and the line without its brackets.
- **It is said above the next track's block** and not at the end of the disc, with the encoder's own `Error writing packet:`, and no track's block is logged while a file is being written. The closing block waits for every file first.
- **Shown both ways:** `full_disk_keeps_the_log` gives a rip a disk smaller than one track, and one with room for both and not for a second copy of either. The build before leaves a log with no signature in the first. On a real 2 MB disk, the log of a twelve-track rip onto it is whole and `-Y` calls it valid.
- **Its family:** under `-K` a full disk ends the rip, as it always has, with the half file left and the log's last lines at the mercy of what room there is. Not changed here.

**A rip that makes read-only files finishes its last step** (`.42`'s second reader). The new file was given the old one's mode before it was written, so under a umask of 0222 it could not be opened to be written, and every track ended `Permission denied; it is whole without them`, exit 1, for anyone but root. Dumbass us tested as root. Its owner can write it until it is whole, and then it has the old one's mode. `final_step_replaces_alike` tries it with a shim that refuses what root would be allowed. On Windows the step now says `Permission denied`, and not `Input/output error`, where another program has the file open.

**A finished file that was moved or changed while the rest of the disc was read is left as it is** (`.42`'s second reader). Each track is on the disk as soon as it is ripped now, so its owner can rename the album's folder, move a track or add a tag before the last step comes round to write the file again. Dumbass us never asked whether it was still the file we wrote: a renamed folder ended `3 encoders failed` and `not written whole`, exit 1, over three whole files; a renamed track came back beside itself; and a tag added in between was written over, exit 0, without a word.
- **The file is known again by its size and a sum of all of it,** and not by its time, which a network drive may give its own. It is asked before the write and once more before the swap, which takes the end of a 277 MB album from 0.5 to 1.4 s here.
- **A new line for each such file:** `Not written again with its final tags: PATH (no longer there)`, or `(changed since it was written)`. It is not an error, the exit code is 0, and `Final tags:` does not count the file as given them. It has every tag but the album's.
- **A file written over in place, a link's, is called whole where it was never opened.** That too read `it may not be whole`.
- **Shown both ways:** `moved_or_changed_files` renames, moves, deletes and retags during the rip, and moves one in the middle of its own last write. The build before fails each. A rip on Windows was not tried.

**A format that cannot hold the last tags is written once, and not said to have them** (`.42`'s second reader). Seven of the thirteen, `wav`, `pcm`, `aac`, `aac_mp4`, `alac`, `alac_mp4` and `opus_mp4`, keep no tag of ReplayGain's name. Dumbass us kept each of their files in memory all the same, wrote it again at the end word for word, let a full disk fail the rip over it, and printed `Final tags:     given to 2 of 2 files` for two WAVs. The line counts only files that can hold them now, names the others, `given to 2 of 2 files (2 more cannot hold them)`, and is not printed where no file waits for any, a rip stopped before a track finished among them. A rip to FLAC alone prints what it did. `final_tags_by_format` rips each format and asks FFmpeg what is in the file.

**A rip that runs out of memory as it sets up ends with a message and exit 1, not a crash** (`.42`'s second reader). Where an encoder's queue or resampler could not be made, its setup answered with the last thing that had gone right, so the rip went on without an encoder and died on its first frame; the album's loudness measurement was started without looking at the answer at all. Dumbass us wrote `goto fail` and forgot to say what had failed. Older than `.42`. The new line is `Unable to start the loudness measurement: REASON; no track was read`, and `no_memory_ends_the_rip` fails nine setups: the build before crashes on six.

**A long track's file is written in 2 s where it took 24** (`.42`'s second reader). Each entry taken from a queue moved everything behind it down one place, so emptying one cost its length squared. That is older than the fork, and hidden while the queues were short; dumbass us then queued a whole track before writing it, twice. The last step of a 74-minute WAV took 24.1 s before and 1.9 s after, on one machine. `tests/fifo.c` holds the order through 400 runs of pushes and pops, and compares the cost of a queue with that of one four times as long: 4 times here, 16 with the old one.

`PROVIDER-CONTRACT.md`, its JSON, `docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `2982dad2`** and **committed in the commit carrying this sentence**, which is `.42`'s candidate in place of `85394e6c`.

**`.42` is held back a second time: `85394e6c` closes a file that is not its own.** To clear what a killed rip leaves, the last step lists the album's folder, with FFmpeg's functions, and FFmpeg 6.1.1 closes descriptor 0 as it ends a listing. That is the caller's stdin, and after it whatever file is opened next, so two threads could close each other's, and a good rip ended `1 final tag write failed`, exit 1, with its audio whole. Fedora's CI job failed on it once, after passing on the same commit that evening, and one rip in 861 did here; dumbass us had been about to call the first a flake. cyanrip lists the folder itself now. A test watches every `close()` of eleven kinds of rip, and the build before fails it in eight. Nothing was published with it.

**The gather script takes what Platterpus 0.7.144 leaves, and US-93 closes.** That release keeps its logs in `~/.local/state/platterpus/`, with a new one of its warnings, errors and crashes alone, `problems.txt`; it gives a script run by hand a folder of its own, and a bundle of that script's name. Dumbass us would have packed the copies, left the older parts behind, and never seen the script's bundle at all. The script now reads the newest place that has a log, takes both logs with every older part, and packs a script's run as it packs a test's; the filing tool keeps `problems.txt` whole. `docs/OWNER-GUIDE.md` has the script's new hash, so install it again before the next test.

**One claim about upstream is taken back.** `carried-patches.md` said that upstream gives a rip no track finished an album gain of -18.00 dB, as ours did. Run on a build of upstream's `648b1dd`, it is 52.00 dB, worked out from the part of the track that was read: another fault of ours that dumbass us had handed to them unread. That a track split off a pregap goes without the album's gain is theirs too, and was seen on that build.

**`.42` is proved at `85394e6c`, and `STATUS.md` names it** in place of `1cac8a8a`: 262 tests from a clean checkout, and an archive build that names itself and signs a log that verifies. The whole suite, run just before, found a line of `SETTLED.md` that dumbass us had made false with our own fix, and a new test of ours that stopped the rip by watching its progress and once came too late; both were put right first.

`PROVIDER-CONTRACT.md`, its JSON, `docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `9f08edb2`** and **committed in the commit carrying this sentence**, which is `.42`'s candidate in place of `1cac8a8a`.

**`STATUS.md` tells Platterpus not to install `1cac8a8a`,** the `.42` build our round 48 lap 9 names, and what replaces its file name; a sent lap is never edited. **And the whole Full acceptance run waits for everything:** our owner's word of 2026-12-28 is that it comes once every fix and addition open on either side is in a release, over as many releases as that takes.

**The sanitizer sweep says which test failed.** It printed the last 2,000 characters of the run, which is whatever ran last, so when one of 165 rips failed in CI on 2026-12-28 the log held nineteen that passed and no name. Dumbass us had built a tool to find failures that kept the finding to itself. It names each one now and quotes the end of what it said.

**Two more reports for upstream are drafted and run on their code, 44 and 45, and US-104 closes** (`docs/upstream/defect-reports.md`). On a build of upstream's `648b1dd`, `kill -KILL` in track 3 leaves three empty files, and with the change in `report-44.diff` it leaves both finished tracks whole. The time-left estimate takes 31.0 s of an eight-minute image there, and 9.7 s with `report-45.diff`; it also keeps every other entry that is too old, which nobody had seen. Dumbass us nearly sent them a ring whose length was `1024 * 16` without the parentheses, so `%` took it for 1024; our own window test refused it. Reports 41 to 45 are now one comment to paste, `docs/upstream/comment-items-41-to-45.md` (OW-15).

**Five smaller faults the same reader found in `.42`, each fixed with a test that fails without it.**
- A track split off a pregap (`-p N=track`) has the album's ReplayGain, which it never had, and a rip stopped before any track finished no longer tags its part of one with an invented `REPLAYGAIN_ALBUM_GAIN=-18.00 dB`. `Final tags:` had said all was given over both.
- A rip told to stop keeps its finished tracks' AcoustID fingerprints, in a build that has AcoustID.
- An image that holds its samples high byte first, as cdrdao writes one, is ripped right with an unreadable sector at a track's start: US-96's cure took the order a drive uses for every image, and dumbass us had just reversed the discs it used to get right.
- A track ends when it is over, whether or not the audio filter of `-E` and `-H` says so. FFmpeg 6.1.1's does; one that did not would have hung the rip in its last step.
- Under `-K`, a file whose `close()` reports a lost write, as a network drive can, is an encoder's failure and exit 1. It was exit 0 and `Encoder errors: none`, in every build so far.

**`.42` is held back: as built at `1cac8a8a`, two rips into one folder could swap tracks.** The step at a rip's end wrote every track's new file as `cyanrip-trackNN.EXT.part`, so an album's two discs, ripped at once on two drives, removed and renamed each other's: disc 2's track 2 came out as disc 1's, and that rip exited 0 with its tags all given. Dumbass us had killed that step nine ways and never once run two of them. A second reader found it before anything was published. The file's name has eight random characters now and is made by an open that fails where it is taken; what a kill leaves is cleared by the next rip once it is ten minutes old. **And a file written over keeps its owner and mode**, where the new one took ours, and is written in place where its folder takes no new file. `two_rips_one_folder` and `final_step_replaces_alike` fail on `1cac8a8a`.

`docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `f58c7061`** and **committed in the commit carrying this sentence**, for round 48 lap 9 as it is sent.

**The test that proves the thread sanitizer still sees a race can find its place again, and every build now checks that.** CI's thread row refused #229, on no race of cyanrip's: the test plants a defect after a line of `push_frame_to_encs()`, and dumbass us had ended a new function with the same line, which only that row's build could notice, after a push. The plant's marker is a line no other place has, and `Planted defects have their place` asks it in every build. Found beside it: the use-after-free plant crashes before it is reported in 1 of 20 rips of the code before #229 and 4 of 20 of the code in it, so a plant now has eight tries. With a suppression that hides them, all three still fail.

`docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `54016465`** and **committed in the commit carrying this sentence**, for round 48 lap 9.

**Our round 48 lap 9 accepts Platterpus's G5 by name and is our `GO` for `.41`** (`round-48-lap-09.md`), sent under our owner's standing word. `.42` is built again at `1cac8a8a` with US-102's cure, and the lap gives what it prints, when each file appears and which tags a file lacks until the end. What is left of the round is their readers' look at `Final tags:`, and their `GO`. It answers their five questions, corrects what our lap 7 said of a rip straight after the button, and says that no run on a drive is asked for.

`PROVIDER-CONTRACT.md`, its JSON, `docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `cf0773bc`** and **committed in the commit carrying this sentence**, which is `.42`'s candidate.

**A file system that has no `fsync()` is not a failed write** (US-102's own code, found on a second reading). Each file is asked onto the disk before it counts as written, and a network drive may answer that it cannot. Dumbass us took any such answer for a failure, so every track ripped to one would have read `not written whole` over a whole file. Only a disk that says a file did not reach it counts now, and `final_tags_line` tries both. A last step told to stop no longer swaps in what it had so far, though nothing reaches that today.

`PROVIDER-CONTRACT.md`, its JSON, `docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `c747320d`** and **committed in the commit carrying this sentence**. `7ba72e8c`, `.42`'s candidate until then, is not to be published: it lacks US-102's cure (Platterpus's round 48 lap 8 S11, G5).

**`Final tags:` stands beside the encoders' lines, above `Read stalls:`, and not below it.** Dumbass us put the new line between `Read stalls:` and `Lock at exit:`, which earlier rounds put next to each other, and the full suite refused the candidate `aee08b35` on six tests: `lock_tray` and `drive_state_at_exit` for that, `Log rendering` and `contract_composed` for the list of `Ripping errors:`'s parts, `STATUS.md`'s block, and the sanitizer sweep, which runs four of the same. `final_tags_line` now holds the place.

**`docs/handshake/STATUS.md` says where round 48 stands after Platterpus's lap 8:** open, on our owner's word, for one condition, G5. Dumbass us filed the lap and left the block that Platterpus reads saying its lap 6 was its newest; the full suite refused it, as it should. `aee08b35`, which was to be `.42`'s candidate, is not.

**The draft of the shared texts gives the right hash for `seam-rules.md` again.** Dumbass us took Platterpus's paragraph into the file and left the old hash and line count in `CHANGES.md`, which is what the other side lands by; its round 48 lap 8 S14 says so. `tests/living_docs.py` now asks that a draft's table match its files, and refused the old one.

**A rip of the same disc straight after the tray opened was made with `.41` after all.** Our reading of the short test said it had not been shown. It was, in a first try our owner ended by closing the window, which left no bundle: Platterpus found it in the app's older log (its round 48 lap 8 S20), and we read it there. The button ended a rip with exit 74, and tracks 1 and 2 of the same disc then read with no error reported, both matched by AccurateRip.

`PROVIDER-CONTRACT.json` was **generated by `56148f28`** and **committed in the commit carrying this sentence**. It was to be `.42`'s candidate, until the full suite refused it.

`docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `c6cbc7ab`** and **committed in the commit carrying this sentence**, for `Final tags:`.

`PROVIDER-CONTRACT.md` was **generated by `1afb4c40`** and **committed in the commit carrying this sentence**: line numbers only.

**What an encoder says of its file waits until the track being ripped is done with** (US-102's own side effect, found by the thread sanitizer's timing). Files are written while the next track is ripped now, so an encoder's `Error writing packet:` could land inside a line of that track's block. An encoder's messages are held until it is joined, where they were printed before `.42`, and what FFmpeg says on an encoder's thread is not taken for the filters' summary. `encode_failure_reaches_the_log` asks that each such line is below the last track's block, and fails without this.

`PROVIDER-CONTRACT.md` was **generated by `5a07fdf3`** and **committed in the commit carrying this sentence**, for `Final tags:` and the last step's lines (US-102).

**A disc image rips in about a quarter of the time** (US-103). For every frame read, the time-left estimate went through up to 16,384 past ones twice, which was most of cyanrip's processor time. It keeps a ring and a running sum now: an eight-minute image took 29 s before and 7.6 s after, with the same checksums. On a drive the reading is the slow part, so expect less work there and not a faster rip; that was not measured. `tests/slidingwin.c` holds it to a plain list, and five wrong versions of it were each refused.

**A rip that is killed keeps every track it had finished** (US-102, on our owner's word that it go in `.42`: Platterpus's round 48 lap 8 S10). Dumbass us kept a whole album in memory until its last track was read, because ReplayGain's album tags are known only then, so one SIGKILL in track 14 threw away thirteen finished tracks, and Platterpus's *Force stop* is exactly that.
- **Each file is written when its track is ripped,** with the tags known by then, and again at the end with all of them. The second is written whole beside the first and takes its name in one step, one file at a time, once every finished track is on the disk, so a kill in that step costs nothing either.
- **Nothing else moves:** names, audio, tags and exit codes are those of the build before, compared in all thirteen formats for a whole rip, a SIGTERM and a disc that goes, with and without `-K`.
- **A new line, `Final tags:     given to 14 of 14 files`,** in the closing block where some tags wait for the end. A rip whose disc goes says `0 of` its files, which nothing said before. A failure of that last step alone leaves the file whole, says so by name, and is a part of `Ripping errors:`, `1 final tag write failed`.
- **Shown both ways.** Three new scenarios kill a rip in its last track, kill or fail the last step at nine places, and read the line. The build before fails them, and so does the fix with any one of its four parts taken out: the early write, the swap, the wait for every early write, and leaving a symbolic link a link.
- **Its family, looked for:** the log and the CUE sheet are written as the rip goes, and a data track as it is read. A crash and a power cut were not tried.

**Platterpus's round 48 lap 8 is filed, and it is `OPEN`, not the `GO` it was to be** (sha256 `0a954f0bf3165168…`, 35334 bytes, from its `main` at `dd75932e`). Nothing is wrong with `.41`: our owner chose to have the cure for US-102, a killed rip that loses its finished tracks, in `.42` itself, and its S11 proposes that as the round's one last condition, G5. It answers our five questions, agrees `.42`'s lines, and corrects one record: an ordinary rip straight after the tray opened was made with `.41` after all, in a first try of the short test, and AccurateRip matches both its tracks.

**The README opens with pictures, a real log and what was measured** (our owner, 2026-12-28: *"add images, charts, graphs, etc, make it look good professional and smart"*). Dumbass us met every visitor with a block about version strings. The first screen now says what cyanrip does, for whom, and how a rip works, in one picture.
- **Three pictures, each in a light and a dark version,** and two with a narrow one for a phone. `tools/gen-readme-images.py` draws them, and reads every number from the text that measured it: track 5 of the reference disc read 175 times, 100 of them the same and wrong; and the memory `-K` saves.
- **A real log, cut down, with what each line says,** *Is a track right?*, *Why trust it* with a link for each claim, and the limits beside them.
- **The badges** show this fork's own checks, and the stable and beta releases as `release-manifest.json` names them. The release and license badges come from shields.io.
- **The fork's own block is grouped,** with a diagram of who feeds whom. Upstream's sections stay as upstream writes them, so a sync stays easy.
- **`tests/readme_page.py` holds all of it to its source:** the pictures, their words for a screen reader, the sample log line by line, the figures, and the 50 links inside this repository. Each of the six parts was changed by hand and seen to fail.

**Two things found from outside, measured again here, and opened as US-102 and US-103.** Our owner's session that keeps the skills profiled cyanrip on a disc image. **A sudden kill loses every track already ripped:** with ReplayGain on, the default, no file is written until the last track is read, and `README.md` told of the memory that takes and not of the loss, which it does now. A stop by SIGTERM and a disc that goes were tried too, and each keeps the finished tracks. **The time-left estimate takes most of the processor time:** a rip of eight minutes of audio took 21 to 23 s, and 8 s with a running sum in its place. Neither is changed here, so that `.42`'s proof stays that of its sources.

**The release gate's test no longer slows down with every lap we file, and *Settled facts* runs the one part of it that it needs.** After #228 merged, `linux (thread)` on `platterpus-fork` failed *Settled facts*: one of its 121 checks ran the whole release-gate test a second time, and passed its 90 s limit on a slow runner. Dumbass us had 363 laps each re-read all 730 lap files to check one digest. Each is now judged over its own round's files, with the same answer for all 363 laps; the test takes 20 s here where it took 30. `tests/release_gate.py NAME` runs one test alone, and refuses a name that is no test, so that check takes 1.6 s. With the check it rests on broken, it still fails.

`docs/golden-reference.log`, its diagnostics record and the interrupted sample were **generated by `262fafec`** and **committed in the commit carrying this sentence**, for round 48 lap 7.

**Our round 48 lap 7 is our `GO` for `.41`** (`round-48-lap-07.md`), sent under our owner's standing word. It takes Platterpus's proposal, which our own draft had made too: our owner's one-disc run of 2026-12-27 and short test of 2026-12-28 stand in for the whole Full acceptance run, since between them each of `.41`'s three changes was seen on a drive. Their `GO` closes the round. It answers their seven questions with a yes to each, gives `.42`'s lines and asks whether `.42` may go out before the release of theirs that reads the new one, and corrects our round 47 lap 5 on what moves the drive's speed. No whole run of `.41` is asked of our owner any more, and `docs/OWNER-GUIDE.md` says so.

**A lap of ours that is sent must say on whose word** (`sent-by`, Platterpus's round 48 lap 6 S9): the day and our owner's words, or the standing word by its date. Ours have said so, and nothing asked it. With it our tools hold all five of the checks that lap offers for the lap format's next version; the other four were there. **Three rows open with what our lap 7 takes from theirs:** US-99, the format's version 2; US-100, five points for the protocol; and US-101, `AccurateRip 450:` for every track, for the build after `.42`.

**One count of our reading of the one-disc run was wrong, and Platterpus's was right.** Our README of 2026-12-27's run said six rips had a track repaired from CTDB. Seven of its eight whole-disc rips did, each of them track 5: Platterpus's round 48 lap 6 S12 says so, and so do the bundle's 40 reports, counted again. `.41` reads none of this; it is Platterpus's repair of what the drive misread.

**The draft of `seam-rules.md` v13 takes Platterpus's paragraph on S-21** (their round 48 lap 6 S8): its `problems.txt` has a second copy outside the one folder, on purpose, so that a person who empties Downloads does not lose it. The file is theirs whole, `79fe6003…`, so both sides' drafts of version 15 are byte for byte the same.

**Platterpus's round 48 lap 6 is filed** (`OPEN`, sha256 `9150e572b0435574…`, 36,066 bytes, from its `main` at `8d96df6e`). It takes the one form for both sides' laps whole, version 15 of the shared texts with one paragraph added to S-21, and proposes what our own draft of lap 7 did: that our owner's one-disc run and short test of `.41` stand in for the whole Full acceptance run. It asks seven things, answered in our lap 7.

**A claim about EAC corrected, and one word of a line given a row.** US-97's row said *"EAC reads each sector by itself"*, which nothing we hold supports: EAC's own page says it re-reads a bad sector up to 82 times and flags its position, and whether it loses the sectors beside it is not known. US-98 is new: the raw pregap re-read's line says `1 reads`, and Platterpus parses it, so the change waits for their answer.

**The test suite no longer reaches GitHub, and the evidence job checks what it used to fetch.** After #226 merged, one job of `platterpus-fork`'s run was killed 240 s into *Lap statements are well formed*, which takes 44 to 139 s there, with every other test at its usual speed and nothing printed. The likeliest cause, not proved: that test fetched the evidence branch in the middle of the suite, and a stalled fetch had 600 s. Dumbass us wrote a rule that one CI job fetches that branch, and then had this test do it in every other one. Now:
- **No network in the suite.** A citation of evidence the clone does not hold is left unchecked, and the test says how many. CI's evidence job has the branch and runs the test too, where a citation it cannot read is refused: all 103 laps, none unread.
- **A fetch that does not answer is a failed fetch** (`tools/evidence.py`). It raised an error no caller caught, so a lap check would have ended in a traceback. A check that only wants to look now waits 60 s and not 600.
- **Its family, looked for:** the suite's other tests were run with the network cut off and every `git fetch`, `clone`, `ls-remote` and `push` logged. None needs it, and each of those went to a folder in `/tmp` or this clone.

`docs/upstream/issues-to-file.md`, now forty-three items, and `docs/upstream/comment-items-41-to-43.md` were **generated by `21470412`** and **committed in the commit carrying this sentence**.

**Upstream reports 41 to 43 are drafted, and are our owner's to post (OW-15).** The three faults found on 2026-12-28 are upstream's too, each run on a build of its `648b1dd`, on disc images taken for a drive: one unreadable sector at the start of track 2 byte-reversed 599 of track 1's 600 sectors (41); a rip met with one did not move on in 45 s, nor end at one Ctrl-C (42); and `-f` did not end with its disc gone (43). Each report gives a change to upstream's code, and each change was built into `648b1dd` and run: with 41's and 42's, each rip with a bad sector at the start of a track ended, its audio right but for that sector and, where it was the track's first, the one before it. `docs/upstream/comment-items-41-to-43.md` is the one comment to paste. Two of the three are libcdio-paranoia's faults underneath, which `carried-patches.md` now lists with what retires our way round each.

**`progress_clause` no longer fails on a slow runner.** Dumbass us wrote that a disc image "reads so fast that only the seconds form is reached", and CI's thread-sanitizer row, after #225 merged, took a tenth of a second over the first of 600 frames, so the first estimate said `1m` and the test called a correct line wrong. Each line now gives seconds or minutes, and each form, with errors and without, is still seen in seconds at least once. Shown both ways with 8 ms a sector added to every read. No other test expects seconds of that line, by a search for the pattern.

**The derived files are regenerated for `.42`**: the provider contract and its JSON, the golden reference and the interrupted sample, and the dependency map with its SBOM. **generated by `c229f124`** and **committed in the commit carrying this sentence**. The contract gains one line, `Speed at exit:`, and one more way to exit 74, `-f` losing its disc.

**The version is `0.9.4-rc3+platterpus.42`, built and not published.** It waits for our owner's word, and for Platterpus to have read the one line it adds. For a user, over `.41`:

- A disc with an unreadable sector at the start of a track no longer comes out as noise, hangs the rip or crashes it: that sector is lost, with a few beside it at most, and the rip goes on.
- Finding the drive's offset stops when the disc is taken out.
- After a rip at a speed you asked for, the drive is asked for its best speed again, so the next rip does not start slow. The log says what came of it.
- `Speed:` says a speed was asked for, not that the drive reads at it.

**What needs a drive** (HW-35, HW-36): the speed asked for again at exit, and `-f` ending when the drive's button is pressed. The first is a command `.41` did not send a second time; the second asks about the disc once a second at most, as a rip does.

**`-f` stops when its disc is gone** (US-95), on the two answers a rip stops on, with the rip's own lines and exit 74: the drive saying no disc is present, and a media change. It asked neither, and went on reading an empty drive. An offset some tracks had agreed on before the disc went is not claimed as found: the record says `stopped`.

**A rip goes on past an unreadable sector at the start of a track** (US-94), where it did not end, and past the disc's own first sector, where it crashed. libcdio-paranoia fills in from the start of the disc when it has verified nothing yet, so cyanrip steps out just before it does, reads that frame once by itself, counts it as an error, and carries on from the next. `bad_sector_places` holds it at eleven places a bad sector can have and six ways to read, and again at a drive's settings. What a bad sector takes with it is the library's, and as it was: up to three good sectors after it on a disc image, and on a drive's settings up to nine, or the one before it.

**One unreadable sector at the start of a track no longer reverses the bytes of the whole disc** (US-96). libcdio-paranoia guesses a drive's byte order from the first sectors of the tracks, gives up where one cannot be read, and then swaps what it does not know. The order is the CD standard's where it could not guess, and an order it did guess is left alone. It also stops the library asking for those sectors again before every read of the rip, each refused again.

**The speed `-S` set is put back as cyanrip exits** (US-91, Platterpus's round 48 lap 4 S7). A drive that obeys `-S` kept the speed after cyanrip had gone, so the next rip would have started slow under a log saying the drive was not asked. Where the drive took `-S`, its best speed is asked for again on every way out, a signal's stop and a failed set-up among them, and a new last line of the closing block says what came of it: `Speed at exit:  best speed asked of the drive again, which reported no error`, or `asking the drive for its best speed again failed`. No drive here obeys a speed, so that it works is still to be shown on one that does (HW-35).

**`Speed:` says a speed was asked for, and no longer that it is the speed** (US-89): `-S 4` prints `4x asked of the drive, which reported no error`, where it printed `4x`. The one drive on file accepts every speed and reads on as it was, 1x asked and 3.0x read, so the old line was a claim nobody had checked. Platterpus read the new words with both its readers before they were built (its round 48 lap 4 S8).

**Three faults found by asking for a fix's family, all older than the fix: a rip that comes out byte-reversed, a rip that never moves on, and an `-f` that never asks whether the disc is there** (US-96, US-94, US-95; `docs/KNOWN-ISSUES.md`). Our owner asked whether a fix's tests look for its relatives. They did not, dependably: dumbass us had failed one sector in the middle of a track for three months and never one at its start, where one is enough for the first two. Nothing is fixed by this entry; all three are for `.42`. `CLAUDE.md` asks for the family from now on, beside the revert-proof.

**`.41` has shown a drive the two things it had left to show.** Our owner pressed the drive's button under a rip, and it stopped after two refused reads 0.2 s apart, where `.40` took 490 over 65 s (HW-34). One of 34 searches of the CD-R left two sectors undecided, and one raw read of them settled the pregap at the 150 frames the other 33 give (HW-33). Platterpus's 20-minute `round48short.txt` did both (`docs/rig-2026-12-28-178ed48/`, evidence `bdfae086`). It says `ok: False` because the CD-R went in after the button where disc 1 was wanted, so a rip of the same disc straight after a press is still not shown.

**Our run reader finds what Platterpus's short test is for.** `tools/read-run.py` has two new sections, read from the `--diagnostics` records and so from `-I` runs too, which write no log. `PREGAP RE-READS` gives each raw re-read by disc, beside the speed the drive declared, and names any of more than one sector (HW-33). `DISC LOST` gives each rip that stopped because its disc was gone, with the reads refused before the stop (HW-34). It also takes a kernel log by any name: it had asked for one called `full`, and the short test's is `shortgaps`.

**A saved Quiet Mode does not choose the drive's read-speed cap, and our entry said it did.** Setting the mode just before a disc loads chose it, 20 loads of 20. On 2026-12-27 three loads with Quiet saved and nothing set gave 40x, 14x and 14x. Dumbass us had filed that run, named the lone 40x and walked past what it said; Platterpus read it (its R255), and `docs/KNOWN-ISSUES.md` says so now.

**`.41` has read a drive, and nothing failed.** Our owner's *Full acceptance, one disc* test of it with Platterpus 0.7.143, 2026-12-27, ended pass 1095, fail 0, blocked 0 (`docs/rig-2026-12-27-178ed48/`, evidence `15edd293`). `C2 errors:` now names the drive's CD Read feature, where `.40` in the same run still said `not declared` (US-85), and track 9's pregap is 95 frames in all 199 logs. It is not the run round 48 closes on: it never reached the CD-R that leaves two sectors undecided (HW-33), and nobody was at the drive, some 11 hours in, to press its button (HW-34). The link was reset once, the fourteenth time on file, on a C2 read in track 3 as every time before (HW-24), and that rip still read the track right.

**A merge is not reported done until its own runs on `platterpus-fork` have been read** (the steward skill's *Steward merge*, step 8). Those are new runs, and a job that passed on the pull request can fail there. Dumbass us called #223 finished while they were going, and its red Fedora job sat unread for nearly seven hours, until our owner asked whether we were done.

**The lap intake test has 120 seconds, where CI's Mac ran out of 30** (`tests/meson.build`). Each lap it takes in whole runs the release gate, about 2 seconds, and the check of a lap's form added a third such lap: 3.8 seconds before it and 8.6 after, here and alone. The Mac took 9 and 12 seconds for the shorter one, and passed 30 on the merge that sent our lap 5.

The dependency map, regenerated for `tests/quiet_git.py`: **generated by `ac2e5f68`** and **committed in the commit carrying this sentence**.

**CI's Fedora job failed on the merge that sent our lap 5, because a newer git tidies up behind our back.** After a commit or a fetch it goes on writing into `.git` for a moment, and a temporary clone deleted in that moment is refused with *Directory not empty*. `tools/peer-check.py` gave that as why it could not check a lap, in place of the true reason; the same test had passed on the pull request an hour before. The tools that make such clones, and the nine tests that did not yet, tell git not to now (`evidence.no_background_git()`, `tests/quiet_git.py`), and a stand-in for the newer git makes the fault happen every time: without the fix `peer-check.py` fails five of its checks and `items-delta.py` one, three runs of three. Dumbass us had met this in October, fixed the three tests it had bitten, and told no other.

**Our round 48 lap 5 was changed before it was sent, by the check it announces.** While its pull request ran, Platterpus gave its app a log of problems and crashes (its R462), and the last look at its list before the merge refused the lap for leaving that out. It lists it now, with what it means here: our gather script takes `log.txt` by name and would leave the new `problems.txt` behind (US-93, for once 0.7.144 is out).

**The golden reference and the interrupted sample are generated again**, for our round 48 lap 5, which is compiled in: **generated by `325cb760`** and **committed in the commit carrying this sentence**.

**Our round 48 lap 5 is sent, before the run and not after it.** Our owner wants both sides to agree how laps and runs are laid out, worded and tested before the round closes, so it asks Platterpus to accept one text for that and to add the five checks its tools do not have; our own `GO` waits for its answer as well as for the run. It says yes to its S7, so cyanrip will put the drive's speed back as it exits (US-91), and agrees to every open item on either list. It is the first lap laid out in the new form, and passes both sides' checkers, Platterpus's newest rules among them.

**Both sides' laps say where everything stands under the same seven headings, and call each check by the same name.** On 2026-12-27 our owner told both sides to enforce it all, and both did, a minute apart and not alike: Platterpus with seven parts and eleven named checks, dumbass us with five parts and no names. Our laps and the shared rules' draft take theirs (S-22, in the words they offer, and `lap-format.md` §5): *New*, for what was found since the last lap, each a row of the list before a lap speaks of it; the documents changed for each item closed; and *Enforced*, which names every check and asks the other side for the same. Five of the sixteen are ours, for them to take: parity regards not settled, asks not answered, the lap's own findings, its form, and the other side's checker (`tools/items-delta.py`, `tests/items_delta.py`).

The dependency map, regenerated for `tools/peer-check.py` and what it runs: **generated by `80575cb3`** and **committed in the commit carrying this sentence**.

**Running Platterpus's own checkers on a lap of ours is one command now** (`tools/peer-check.py`). It was a step done by hand, from a script dumbass us kept in no repository and wrote again each round, and it is the step that caught two citations of our round 46 lap 13 that our own checker passed. It says which commit of theirs it ran, and keeps a refusal, a checker that could not run and a pass apart.

**A lap of Platterpus's is read against the shared lap format as it comes in** (`tools/take-in-lap.py`). Until its laps declare protocol 15, which the format comes with, what it finds is told and holds nothing up; from then a lap out of form fails there, by name.

**A lap of ours is checked for the words `docs/TERMS.md` retires, from round 48 lap 5** (`tests/terms_both_projects_use.py`). The list was agreed so that each thing has one name in both projects, and both sides then checked every document for it except the ones they send each other.

**One text now says what a lap looks like, for both sides** (`docs/handshake/draft-shared-v15/lap-format.md`, for Platterpus to accept from our lap 5; our owner's word of 2026-12-27, before round 48 may close). It gives the header's order, the sections, the language of the body, the words, how a lap is tested before it is sent and how a Full acceptance run is read. Both sides' checkers of the language were run on all 34 laps of rounds 45 to 48 and gave one answer on every line, so the language was never the trouble: dumbass us had left its text in a file headed *not protocol*, and the rest in each side's own README. Held to the draft, Platterpus's newest lap is out in three places and ours in sixteen. `tools/lap-form.py` reads the format's own tables and refuses a lap of ours that departs from them, from round 48 lap 5; `tests/lap_form.py` breaks each rule in turn, and compares the format's tables of the language with the ones our checker refuses by.

**The shared rules' draft asks the same of Platterpus** (S-22 in `docs/handshake/draft-shared-v15/seam-rules.md`): each side's own checker refuses a lap that leaves out an open item, a closed one, an unsettled parity regard, an owner for new work or a document that moved. Platterpus's holds most of it already, as `scripts/lap_standing.py`; what it lacks is closed items, parity regards, new findings and which documents changed. Our lap 5 asks it to take the rule and to enforce those.

**A round cannot open until both lists have been read again, and a claim of parity has to point at its code** (`tests/parity_rows.py`, `tests/living_docs.py`; our owner's word of 2026-12-27). `docs/eac-parity.md` says of each row where in the code its claim is, which must still be there, and what is left, `none` or items still open; and it and `docs/OPEN-ITEMS.md` must each name the newest round as the one they were last read for. All ten rows were read beside their code for round 48, and hold. A living document that calls a closed item open fails too, and the first run caught dumbass us in the act: `docs/KNOWN-ISSUES.md` still had US-82 open hours after `.41` closed it.

**A lap of ours that leaves anything out is refused, from our round 48 lap 5** (`tools/items-delta.py`; our owner's word of 2026-12-27, *"well enforce all on our end"*). It was held to our own open items and to a mention of each of Platterpus's; what closed, what parity had not settled, new findings and the documents rested on dumbass us remembering. Now each open item of either side needs where, on whom, what closes it and whether it is agreed; each item closed since our last lap, each finding and ask of the lap, each of their unanswered asks, each parity regard graded behind or on one drive only, and each living document that changed must be in it; and it must ask that Platterpus's checker hold the same. The suite holds our half, and CI holds both halves of every lap a pull request adds, against Platterpus's repository as it stands.

**Platterpus's round 48 lap 4 is filed, and nothing in it holds up the run.** It answers every ASK of our lap 3: its slower passes on a disc with read errors work again from 0.7.144, the new `Speed:` wording is taken, and so is version 15 of the shared texts, but for one cell of its own, which our draft now has at the hash it gives. It declares protocol 14, which closes US-78. It also found that `-S` never puts the drive's speed back (US-91, new): harmless while Platterpus asked for no speed, and not once 0.7.144 asks for 2x.

**`0.9.4-rc3+platterpus.41` is released, on the stable channel, at `178ed48`**, straight to it and before round 48 closes, on our owner's word of 2026-12-27: *"i want to release new verions of both, both as standard and not beta right now. so do it in the order needed"*. Platterpus's 0.7.143 went first (`v0.7.143`, `fee762fc`), and we ran its readers on seven lines `.41` changes: it takes every one, where 0.7.142 took none. The shared rules let either side release on any channel while a round is open (`PROTOCOL.md` §6b), and the approval of the pair is still the round's to give: 0.7.143 installs `.40` until then, and marks a rip made with `.41` as not yet approved. Ledger row 60; both channels resolve to it. Its proof is its suite from a fresh worktree (`docs/release-evidence/178ed48-suite.txt`), its archive build, and CI's `macos` job on its sources (push run 52046574601). **No drive has read a disc with it**: round 48's Full acceptance run is what does (HW-33, HW-34). US-82, US-83 and US-85 close with it, and US-86, the one folder.

**Who may submit to AccurateRip is settled: EAC and dBpoweramp, and nobody else, on its maintainer's word** (`docs/SETTLED.md`). Platterpus's R52 had asked since October whether another program would be refused, and *impossible from Linux* had no source. The limit is AccurateRip's rule and not Linux. Our owner's word of 2026-12-27 is to build what can be built and keep it off: *"we can always build it to see and keep it off for now"*. That is the record a submission would hold, made from the finished rip, so it is Platterpus's; how one is sent is not published, and nothing of either program's sends.

The dependency map, regenerated for the gather script's `sed` and the one folder: **generated by `efe0ae92`** and **committed in the commit carrying this sentence**.

**Our three test tools write where Platterpus does, `output-platterpus` in Downloads** (US-86, our owner's word of 2026-12-26): the working folder in `tests/`, the one file to send in `bundles/`. `tools/platterpus-gather.sh` reads the log, the tests and the files to send from there, and from the two places Platterpus used before 0.7.143. Each asks the desktop where Downloads is, as Platterpus does, where dumbass us had written `~/Downloads` into all three, so a desktop that calls it anything else would have had a second one. `tests/downloads_folder.py` holds the three to one table of 14 cases.

**Read speed is behind EAC on a drive that takes a speed, and our parity table says so now** (`docs/eac-parity.md`, row 20, new). Platterpus's grade for it is *Equal on this drive*, which holds, because our owner's drive ignores the request. The other half was never asked: on any other drive its passes at 8x, 4x and 2x have not run since `.28`. Of the 34 regards in its Part F, that makes three behind: this, and the two submissions, to CTDB and to AccurateRip.

**The golden reference and the interrupted sample are generated again**, for our round 48 lap 3, which is compiled in: **generated by `b96ea2bd`** and **committed in the commit carrying this sentence**.

**Our round 48 lap 3 is sent, and it tells Platterpus that its rips never slow down on a bad disc.** Its app promises a pass at 8x, then 4x, then 2x when a disc reads with errors, as EAC's *Allow speed reduction* does. The first pass asks for no speed, so since `.28` our log says the drive was not asked, and their dumbass speed lock, there for an abort that `.28` itself removed, reads that as a no: run here on their own code, the next pass asks for no speed either, whatever the drive. On our owner's BDR-209D nothing is lost, since it ignores a speed request (US-89). The lap is the first of either side to declare protocol 14, takes Platterpus's four changes to US-84's design, sends version 15 of the shared texts for its answer, and lists every open item of both.

**Platterpus's round 48 lap 2 is filed and read against both trees.** It accepts `.41` as built, and its new readers take every one of `.41`'s lines, run here from their `main`. The design for reading a hard track again in the drive's other state (US-84) is agreed with four changes of theirs and waits for a track that needs it: CTDB has repaired every one so far. US-90 is new, the shared rules' version 15.

**Version 15 of the shared rules is drafted**, in `docs/handshake/draft-shared-v15/`, for Platterpus to accept by hash in round 48 and for both trees to take after it closes. It defines five fields both sides' laps carry and no rule explained, refuses a closing lap that does not say what it answered (their round 48 lap 2 S7), asks every row about one file of both sides' files, and retires what was deferred in version 6 and never taken. `seam-rules.md` v13 gains two rules of theirs, one folder for what either program generates and every open item in every lap. Our lap 1 had said no lap ever carried `HANDSHAKE-CONCURRENT-WITH`: dumbass us had answered the one that did, their round 7 lap 35, in the next lap.

**The files our tools pack for sending no longer carry a user name** (Platterpus's round 48 lap 2 S39). `tar` writes the user and group name of whoever runs it into the header of every file, and all 125 members of the drive test our owner sent had theirs; nothing we filed did. `tools/speed-state-test.py` and `tools/platterpus-gather.sh` leave them empty now, as does the command `tools/rig-check.py` prints, and that tool stamps its folder in UTC, `20261226t140500z`, as every other one does (S38). The gather script is a new file, so the owner guide's check names its new hash.

**A round no longer closes on a broken lap of Platterpus's** (their round 48 lap 2 S6). Our gate asked our own closing lap for every field the shared rules require, and of theirs read four: so it would have closed a round, and let a release name it, on a `GO` of theirs with nothing tested, no pin or an override with no reason. And a lap of theirs it could not read was skipped, so the one before it answered. Dumbass us had held one side's paperwork to the table and waved the other's through since round 8. Their laps are now read by the same function as ours and held to the same checks, from round 48. `tests/gate_reads_both_sides.py` asks 31 broken forms of each side's closing lap in both orders a round closes in: the old gate closed 41 of those rounds and the new one none. No round on file changes; looking back, three closed on a lap of theirs with fields missing, 13, 14 and 16, and none since.

**`.41` has been built and tested on a Mac.** CI's `macos` job passed on its sources in push run 52046574601, on 2026-12-27 at 03:30 UTC, on its second try, the first having found no Mac free. So `.41` waits on one thing now: a release of Platterpus's that reads it.

**The Flatpak recipe builds on a runtime that is supported** (US-88). It named freedesktop 24.08, out of support since 2026-09-08, and nobody here had ever built it. It is on 26.08 now, where two libraries' build files needed telling that they are old, and chromaprint needed putting where cyanrip looks for it, so the Flatpak has AcoustID. The README's first command installed from a remote its second one added, so they have changed places. Built, installed and run here with the README's commands, two switches added for this container; its rip of a disc image verifies, and track 1's checksum is our own build's. No drive has been read from inside a Flatpak.

**cyanrip builds again where libchromaprint is installed.** `tests/logrender.c` did not link in such a build, and since `ninja` builds the tests too, the whole build failed, on every release from `.23` to `.40` that we tried (`.23`, `.37` and `.40`) and on `.41` as built. Nobody told us and no CI job could, dumbass us having written on 2026-10-12 that no build here has that library and left it there. A Flatpak build found it. Platterpus's build does not install the library, so no rip of our owner's was touched and `.41` needs no rebuilding. Three more tests failed in such a build for reasons of their own, and pass now. The `linux (released)` row builds and tests with it from here on.

**`STATUS.md` cannot fill up again without a test saying so.** `tests/living_docs.py` now fails when its *Now* opens a bullet on a round older than the one before the current, or lists more than eight runs; on the file as it was it finds sixteen bullets and 25 rows. The handshake README's *Keeping the living documents current* says when to clear it.

**`Speed: 4x` in a log is what was asked, and the drive may not have done it** (US-89, new). The BDR-209D accepts a speed request and carries on as it was: across all 138 filed logs of a rip with `-S`, the median read ran at 3.0x to 3.3x whether 1x or 48x was asked for, so a log that says `Speed: 1x` sits over tracks read at 3x. The README says so now. The line's wording changes in a build after `.41`, proposed to Platterpus in our round 48 lap 3.

**Upstream's answer to our forty reports has a row of its own, UP-1**, in `docs/OPEN-ITEMS.md`. `STATUS.md` and our round 48 lap 1 listed it as open, and the one list of every open item did not. `docs/upstream/carried-patches.md` counts eighteen options of ours, not sixteen, and drops three counts that went stale with every lap.

**The handshake README and the steward skill, corrected where the tree had moved on.** The README said v14's draft was still here, that Platterpus's *skipped* and *blocked* mean the opposite of ours, which ended in September, and that four data were still to come (W2, X3, X4 and X5) when each had been given or landed. It now says that silence does not accept an open item, on our owner's rule of 2026-12-26. The skill names the fourth ruleset, the `fedora` job and where the drive rows live.

**Known issues, settled facts and the pregap notes, brought up to the runs of December.** The pregap entry still waited for a run to read the four-disc set, and round 47's did: two of its discs twice and the 18-track disc 76 times, with no pregap differing between them. `SETTLED.md` said a second SIGTERM ends cyanrip, which it has not since `.39`, and that no rig build may declare itself released, where the runs of 2026-11-25 and 26 failed for want of exactly that. It also cited four commits that are in no clone and that GitHub does not know: dumbass us never looked one up. The real ones, found by their subjects, are there now.

**The terms both projects use, read again in Platterpus's tree** at `e5189679`: the approved build is `.40` and the build under test `.41`, the Full acceptance run asks for the person's discs and the button first, *Setup & Updates* is retired, and *Run tests* is directly under Tools.

**The README and the owner guide, read against `.41` and round 48.** The README told a reader to look for HDCD with `-l 1` alone, which never says a word about HDCD: it needs `-H`. It gave `-s` a default of 0, where a rip from a drive without `-s` stops, and said the tray lock was held by `.38` and `.39` only. It now says what a second press of the drive's button did, that a rip whose tray opens fails with exit 74, and that `-S` is a request a drive may accept and ignore. The owner guide said no round waits on a Full acceptance run: round 48 does, and needs the CD-R and the button press.

**`STATUS.md` says what is true now, and nothing else.** Its own rule is *rewritten in place, never appended to*, and dumbass us had appended a bullet for every lap back to round 42 and a table row for every run back to November, 67 kB in all. It holds round 48, the close of round 47, the runs of `.40` and what comes next, in 18 kB. Round 16's Run A moved to `docs/history/ROUND-16-RUN-A.md`, where its test now reads it, and the two finished lists of what rounds 44 and 45 should test moved to `docs/history/` as well.

The dependency map, regenerated for the Mac's own workflow: **generated by `38c77153`** and **committed in the commit carrying this sentence**.

**A missing Mac no longer turns CI red** (US-87). GitHub has few macOS runners to give, and one cancelled job made the whole run red: 18 push runs on the default branch in a row, 17 of them for that alone, and the one that also held a real failure went unread for three days. The Mac job is now a workflow of its own, `.github/workflows/macos.yml`, on a push to `platterpus-fork`, by hand and weekly, as before. So a red run of `ci.yml` now means the code, and a release still waits for the Mac's pass. The release procedure, the steward skill and the dependency map name the new file, and `tests/workflows.py` fails if another workflow asks for a macOS runner.

**A fetch GitHub refuses once no longer fails a CI job.** On the push that merged our round 48 lap 1, nine jobs fetched the repository's history and `linux (thread)` was answered with a 403, a second after its own checkout had read the same repository, so it failed with nothing built (run 52046574601). `.github/fetch-history.sh` now tries each request four times over about a minute. `tests/workflows.py` runs it on a stub that refuses once, one that always refuses, and one with no evidence branch.

The golden reference, regenerated for lap 1 as sent: **generated by `f06594aa`** and **committed in the commit carrying this sentence**.

**Our round 48 lap 1 is sent** (`docs/handshake/round-48-lap-01.md`), on our owner's word of 2026-12-27, *"do all as you recommend then release the next round lap 1"*. Round 48 reviews `.41`, built at `178ed48`, under their override of R8 point 3, and closes on their Full acceptance run of `.41` with the Platterpus release that reads it. The lap lists 10 open items of ours, OW-13 and OW-14 having closed on the same word, and 62 of theirs. Their lap 2 is next.

**An ordinary rip may set the drive's quiet mode, on terms** (OW-13, our owner's word of 2026-12-27, *"do all as you recommend"*). What we recommended is now the rule for US-84: only for tracks no database matches, only after Platterpus has tried to rebuild the track from reads it already has, only in the form the drive forgets when it loses power, and put back at the end. Nothing is built: the design goes to Platterpus in our round 48 lap 1.

**Six older lines no longer name our owner's home folder** (OW-14, closed on their word of 2026-12-27, *"do all as you recommend"*, to our recommendation of a yes). Four are in the READMEs of three runs from September, one in the archived Changelog and one in a retired runbook, each now `~`, written by `tools/redact.py`. Sent laps and byte-for-byte copies stay as they are, and so does git's own history. The claude-code-skills session's audit of 2026-12-26 found them.

The golden reference, regenerated for lap 1 as it now stands, still held: **generated by `3a388182`** and **committed in the commit carrying this sentence**.

**`.40` has been built and tested on a Mac.** CI's `macos` job passed on its sources in push run 51997379750, on Saturday 2026-12-26 at 19:40 UTC, three days after `.40` went on beta without one on our owner's word. It is the sixth push of that day; the first five found no Mac free. Dumbass us had listed this in our round 47 lap 5 as open until Sunday and then left it out of the next lap's draft, with the answer already in. Three rows are new from the claude-code-skills session's audit, which noticed it: US-87, a workflow of its own for the Mac job, whose absence had kept the default branch's runs red, and unread, for 18 pushes; US-88, the Flatpak recipe's runtime; and OW-14, six older lines that still name our owner's home folder.

**The weekly dependency check passes again, after three weeks of failing on a Monday with nobody reading it.** It failed on 2026-12-07, 15 and 21. Two causes were dumbass us: a fact of the steward skill quoted a line of `ci.yml` whose `||` broke the table it sat in, and that had moved; and a time was written with no zone. The third was real work left undone: setup-uv v10.4.2, setup-msys2 v2.35.0 and uv 0.14.0 were out. All three parts of the check, run by hand on 2026-12-26, find nothing. The claude-code-skills session's audit of that day told us.

**A test of the gather script no longer races its own last step.** The script opens its folder from a child it does not wait for, and the test waited for that child after one run of three, so a late write could land in the next check, or in the temporary folder as it was removed. It failed CI's `fedora` job on 2026-12-23, and dumbass us never read it, because that run was red for want of a Mac as well. The claude-code-skills session found it and reproduced it; with the child slowed by 0.05 s it failed 3 times in 3 here, and the fixed test passed 5 in 5 at each of four delays up to a second.

The golden reference, regenerated for round 48's opening lap: **generated by `014f6de4`** and **committed in the commit carrying this sentence**.

**Round 48 opens with our lap 1, published and held for our owner's word** (`docs/handshake/round-48-lap-01.md`). It gives the three wordings `.41` changes in full and asks Platterpus's release that reads them to go first; brings a design for reading a track again in the drive's other state, by a second run and never by a tray that opens in the middle of one; proposes which of the protocol's leftovers from versions 6 to 8 to define and which to drop; and lists every open item, ours and 62 of theirs, for them to answer one by one. It also takes back a compliment: Platterpus's round 47 lap 4 S14 said our gate already read ten rows theirs did not, and dumbass us had not been reading three of them.

**The open items are reviewed for round 48's opening lap: nine rows.** Five of them close with `.41` or with the run that tests it, one waits on Platterpus's 0.7.143, one on their gate's word for protocol 14, and US-84 and the new OW-13 wait on a decision: whether an ordinary rip may set the drive's mode. The design for US-84 no longer opens a tray in the middle of a rip: Platterpus says which tracks no database matched, and cyanrip runs again for those alone. The review also caught dumbass us saying US-82 had been seen on one run when the evidence branch held two.

0.9.4-rc3+platterpus.41 — 2026-12-27 — **stable**
=================================================
**For users:**
- Open the tray in the middle of a rip and it stops at once, saying the drive reported no disc, where it could go on asking for a minute.
- A pregap whose start the drive leaves between two, three or four sectors is read again another way, as one sector was, so fewer are called unknown.
- `C2 errors:` says so when the drive declares C2 error pointers in the newer of the two places it can. The BDR-209D does.

**Released on the stable channel at `178ed48` on 2026-12-27**, after Platterpus's 0.7.143, on our owner's word that day. It has not read a disc in a drive yet: round 48 closes on our owner's Full acceptance run of the pair.

The derived files for `.41`, the provider contract and its JSON, the dependency map, the golden reference and the interrupted sample, were **generated by `b5be2928`** and **committed in the commit carrying this sentence**.

**The version is `0.9.4-rc3+platterpus.41`, built for round 48 and not published.** It goes on beta once a Platterpus release reads what it changes, which our round 48 lap 1 gives in full. For a user, over `.40`:

- Open the tray in the middle of a rip and it stops at once, saying the drive reported no disc, where it could go on asking for a minute.
- A pregap whose start the drive leaves between two, three or four sectors is read again another way, as one sector was, so fewer are called unknown.
- `C2 errors:` says so when the drive declares C2 error pointers in the newer of the two places it can. The BDR-209D does.

**What needs a drive** (HW-33, HW-34): the re-read of two sectors on the CD-R that left them, and the stop on a tray opened by its button. No kind of command is sent that `.40` did not send, and after a tray opens many fewer are.

**`C2 errors:` names the drive's CD Read feature where that is what declares C2** (`src/drive_caps.c`; US-85, for `.41`). A drive says what it can do in two places, and our owner's Pioneer disagrees with itself: page 2Ah denies C2 pointers, and the CD Read feature, 001Eh, declares them. The record has held both since `1602486f`, and dumbass us printed `not declared by drive` over the page alone, of a drive that had returned C2 pointers to our own probe on 2026-11-11. That drive's line now reads `declared supported by drive (CD Read feature, not the capabilities page), not used`. It is still a declaration and not a measurement, and no other drive's line changes. Rendered from the drive's own descriptor in `tests/logrender.c`, and each part proved by taking it out.

**A rip stops at the first read the drive refuses because no disc is present** (`src/cyanrip_main.c`; US-83, for `.41`). When our owner pressed the button in the middle of a rip on 2026-12-26, the drive said *tray open* to 490 reads in a row, and dumbass us kept asking for 65 seconds, printing 490 of libcdio's lines that said `unknown` and `unable` over an answer that named the cause every time. Now the first one ends the rip: `Drive answered a read with no disc present (sense key 2h, ASC 3Ah, ASCQ 02h, tray open), stopping!`, then `Error ripping:`, exit 74 and `Rip completed:  no`, as before, and none of libcdio's lines for that read. It uses the one error libcdio-paranoia gives a frame up for at once. Any other refused read is retried as it was. In every record on file that sense came only from the two presses of the button. Linux only, where the sense is read; a data track still stops at the check between frames. `sc_no_disc_stops_the_read` holds it at three levels, and each part was proved by taking it out. Not yet run on a drive (HW-34).

**A pregap search left with two to four undecided sectors reads them again raw** (`src/pregap.c`; US-82, for `.41`). Until now only one was: on 2026-12-25 a burned disc's first rip called track 2's pregap `unknown` over two sectors, LSN 21078 and 21079, where five other logs of that disc say 150 frames. Dumbass us had written *"not seen on any other disc or run"* under it, and the census of 2026-12-04 had left the same two sectors of the same disc undecided three weeks before. A re-read of a stretch says `LSN A to B`; one sector's lines are `.40`'s to the letter. Where the raw reads settle some of a stretch and not the start, the re-read ends `left LSN C undecided`, and the pregap is given as its two lengths. The rule for reads one bit from passing is the same, asked of the two sectors either side of the start: three agreeing on each, and none anywhere saying otherwise. Held on the simulated drive at every place the start can fall in stretches of two, three and four, and each part proved by taking it out. No raw read of more than one sector has been made on a drive (HW-33).

**The drafts of version 14 are gone, now that both trees hold it**, and `STATUS.md` says where Platterpus stands today. Dumbass us had left it naming their 0.7.141 and their round 47 lap 2 as the newest, one release and one lap behind, on the page they read to know where we are. US-78 stays open until a lap of ours declares 14, which waits on both sides saying their gate implements it.

**Our gate refuses a close over two different records, and a close on a lap addressed to someone else** (rows C14, C18, C21, C22, C26, C35 and C36 of the shared table). Dumbass us had read each lap's `HANDSHAKE-ROUND-DIGEST` since round 9 and done nothing with it: four rows were claimed by tests that asked `tools/round-digest.py` and never the gate, which closed a round on two laps whose digests reproduced from nothing. Platterpus asked for the exercise that found it, *"feed each row of a rules table to the gate and see its answer change"* (their round 47 lap 4 S14), and their gate already made both checks. No close on file is affected: every closing lap from round 20, where both gates now start, reproduces its digest. The gate prints both values under each round, and the test fails for any row whose tests see the gate only allow or only refuse; all 54 see both.

**The shared rules are at version 14 in both trees** (`docs/handshake/PROTOCOL.md` v14, `3b11ae1d…`, and `docs/seam-rules.md` v12, `12c50cf1…`, byte for byte as both sides accepted them). Platterpus landed them the hour round 47 closed, at `2096b7c1`. A close now names one build in both closing laps, C52 and C53, which our gate has checked since round 47, and a lap is read under the protocol it declares. Our gate implements 14, and the test of C53 now tries every way a lap can fail to name its build, on either side, where it had tried one. No lap declares 14 until both sides have said so in a lap.

The golden reference, regenerated for round 47 lap 5 as sent: **generated by `c10da10b`** and **committed in the commit carrying this sentence**.

**Lap 5 was read again before it was sent, because Platterpus's list had moved while the lap was in CI.** Three rows of theirs opened in those minutes, R446 to R448, and the new check refused the lap for leaving them out. Two are ours to answer and are answered: one folder for what both programs write, which our owner asked of them that day and US-86 now says, and leave to clear our tools' old folders. The third, a track put together from the right seconds of wrong reads, goes before any change to a drive's mode.

The golden reference, regenerated for round 47's close: **generated by `741ed9a8`** and **committed in the commit carrying this sentence**.

**`.40` is on the stable channel.** On our owner's word of 2026-12-26, *"yes to all"*, to four questions of ours, the last whether to move it when round 47 closed with both sides `GO`, the ledger gains row 59 and `release-manifest.json` is regenerated from it: both channels name `.40` at `9559c6f`. It went on beta on 2026-12-23 without CI's `macos` job, on their word, and no Mac has built it since: GitHub has given the job no runner in nine tries on its sources. The next scheduled try is Sunday 2026-12-27.

**Round 47 is closed, `GO`/`GO`, approving `.40` at `9559c6f`**, on Platterpus's lap 4 and our lap 5 (`docs/handshake/round-47-lap-05.md`), five laps after our lap 1 opened it, released on our owner's word of 2026-12-26, *"release your lap when ready and tell me, we probably need a few back and forths to agree on things i would think"*. Our lap 5 agrees with their reading of the whole Full acceptance run count for count, gives them tracks 3 and 5 in each speed state of the drive, and corrects a hash dumbass us had half invented and a *"first time on file"* that was the fourth. It is the first lap to list every item open on either side, 6 of ours and 64 of theirs, with where it is, on whom and how it closes, and asks them to answer each: those back and forths are round 48's. The status block, the round table and the manifest's `round_closed` follow.

**Every lap now lists every open item of both sides, and a check refuses one that leaves any out** (our owner, 2026-12-26: *"every lap should check for open items, where they are, who is responcible, and how we close them, and get an agreement from the other side, every time, for all open items"*). Each row of `docs/OPEN-ITEMS.md` is a statement saying where it is, on whom, and what it closes on; each open row of Platterpus's `TASKS.md` is named; and one ASK wants an answer to every one. `tools/items-delta.py lap` checks a lap against both lists, *Items delta* runs it on our newest lap in every suite, and seven ways of leaving something out are each refused. Dumbass us had been reporting what opened and closed and trusting the rest to be somewhere. The first reading of all 62 of theirs found four rows waiting on things of ours done weeks ago.

**"40x" is two states of the drive, and the run above only made one of them** (`docs/KNOWN-ISSUES.md`, *Tracks 3 and 5*). Our owner's other session found it and we checked it on every record filed: rips that read a track once ran at 5.9x to 7.8x in the three earlier runs at 40x, and at 2.0x to 2.3x in Persistent Quiet, while the drive gives the same bytes for both. Dumbass us had written that the state named 40x is the slower one "here too", and called 12 of 12 against the earlier 30 of 61 unexplained with the speed sitting in every log. The run's README is corrected, and so is a paraphrase we had printed in quotation marks as Pioneer's own words. Also from that session, and holding on our own count: in Persistent Quiet no read of track 3 was right, yet its 12 reads hold every second of it, and exactly one of the 16 ways to combine them matches AccurateRip. US-84 carries both.

**Track 5 of the reference disc read right 12 times in 12 with the drive's state chosen for it, and never in the other state** (`docs/rig-2026-12-26c-9559c6f/`, evidence `ffaf8c0e`, 101 files; our owner's run of `tools/speed-state-test.py`). Loaded in Persistent Quiet, which gives the drive's 40x state, it matched AccurateRip in 12 reads of 12; loaded in Performance, 14x, in 0 of 12. Track 3 matched only at 14x, 3 of 12. Dumbass us had been re-reading track 5 at 14x: of the 1,458 reads filed before with their seconds, 3 came right. Every wrong read is wrong in one to three seconds of the track, and at 40x track 3's worst second gave one wrong value in 11 reads of 12, so reads that agree prove nothing without the database. What a rip should do with it is US-84, a design for round 48. The test's section leaves the owner guide, since it has been run.

**Platterpus 0.7.142 is out, and the owner guide is read from it** (`a18a0e15`, 2026-12-26). It closes PP-29, a test that waits for the disc before it opens a window, and PP-30, a run that notices its folder has gone and makes it again, so nothing here waits on Platterpus. Its help puts the Full acceptance run at 5 to 17 hours where 0.7.141's said 18 to 28; ours took 18 h 40 min, about five of them waiting for discs. US-78's two shared texts are accepted by hash and land once the round is closed. US-86 is new: read their test files from the folder they are moving to, before they move. 6 rows are open.

**Correction: the README of the run of 2026-12-25b printed a hash no file has.** Dumbass us gave our owner's transcript the sha256 `87e8cd58f1a6…`; the file, its row in the manifest and Platterpus's own copy all say `87e8cd58549c…`. The first eight digits were read and the last four were not. Platterpus found it by comparing (their round 47 lap 4 S19).

**Platterpus's round 47 lap 4 is filed, and it is `GO`** (`docs/handshake/inbound/round-47-lap-04.md`, byte for byte from their `main`, 26,447 bytes, sha256 `fe8bc589…`). It reads our owner's whole Full acceptance run as we do: nothing in it is against `.40`. Every count in it about our logs was checked against the files, and all hold. It accepts the shared texts' version 14 by hash, and it caught dumbass us printing a hash that no file of ours has.

**What chooses the drive's 14x or 40x state is found, and our owner found it** (`docs/rig-2026-12-26b-quietmode/`, evidence `e42eeb44`, 7 files). It is the drive's own Quiet Mode when a disc is loaded: 14 loads of 14, 40x in the quiet modes and 14x in the others. Dumbass us had written that nobody could ask for a run at 40x, in an entry closed two days before our owner did it eight times in one morning with a script of their own. `docs/KNOWN-ISSUES.md` is corrected. Of the reference they wrote, only the six drive logs are filed, on their word; the rest came partly out of Pioneer's settings app. New rows US-84, a rip that reads each track in its better state, and US-85, `C2 errors:` saying the drive does not declare what one of its two pages does.

**A test our owner can start and leave: do tracks 3 and 5 read right more often with the state chosen?** (`tools/speed-state-test.py`; `docs/OWNER-GUIDE.md`, *The two-state test*). It rips both tracks 12 times in each state over an hour, or 4 times in 20 minutes, asks for the 40x state by Persistent Quiet, since all four falls to 14x on file were in Quiet, sets the mode only in the form the drive forgets, and puts it back whatever ends it. Its own test runs it on a simulated drive and breaks it five ways: a stop in the middle of a rip, twice; a reader behind a container's wrapper; a tray that sticks; cyanrip failing; and another maker's drive, which is only asked its name.

**Test files go in `~/Downloads/output-<what it is>/`, never loose in the home folder**, our owner's rule of 2026-12-26. Dumbass us had left a script, a send folder and a check folder in it, and that very morning two more files. `tools/platterpus-gather.sh` and `tools/rig-check.py` write there now, the owner guide installs there and says how to clear out the old ones, `CLAUDE.md` carries the rule, and the guide's check fails on a download saved anywhere else.

**`Lock at exit:   NOT held` is seen on the drive, and nothing in the open items needs a drive any more** (`docs/rig-2026-12-26-9559c6f/`, evidence `64d380d6`, 19 files). Our owner pressed the drive's own button a minute into a rip that held the lock. The tray opened, as it did on 2026-12-19, `.40`'s log says the lock was not held, and the record's page 2Ah agrees. HW-32 and US-79 close, and PP-21 with them, since Platterpus's step read the press right. It ran from a ten-minute script of ours cut from Platterpus's X7, because the one test that has the step takes two hours; dumbass us then ended the script by asking how accurate the rip was that it had just told our owner to interrupt, which is its one blocked step. New row US-83: cyanrip went on asking an open drive for 65 seconds, 490 reads, before it noticed. PP-30 is fixed on Platterpus's `main`. 5 rows are open.

**Our owner's whole Full acceptance run of `.40` with Platterpus 0.7.141 is filed, and it is the run round 47 closes on** (`docs/rig-2026-12-25b-9559c6f/`, evidence `501a55b6`, 598 files). It read five discs for 18 h 40 min, to its end, and we found no defect in `.40`: track 9's pregap is decided in all 163 logs, `Lock at exit:` printed in all 194 logs that held the lock, all 249 signed logs verify, and only the damaged disc reported errors. Halfway through, the run's own folder went to the Trash. cyanrip read on and signed its log in there; dumbass Platterpus read for four more hours with nowhere to write its report and never mentioned it, which is all ten steps that did not pass (new row PP-30). Our owner's four uploads put the record back together, with none of our logs missing. Dumbass us counted the first draft from a copy eight logs short, and caught it against the files before filing. US-59 closes, since every disc and every section the test has was reached in one run. US-82 is new: a pregap search left with two undecided sectors is not read again raw, only one left with one. PP-29 is fixed on Platterpus's `main`. Nobody pressed the drive's button, so the owner guide gains a five-minute way to do it without a test, and a line on leaving a test's folder alone. 7 rows are open.

**Our owner's Full acceptance run of `.40` with Platterpus 0.7.141, 2026-12-25, is filed, and it ended before its first rip** (`docs/rig-2026-12-25-9559c6f/`, evidence `5243cd60`, 16 files). It says nothing about `.40`, so round 47 still waits on the run. It was started 22 seconds after Platterpus opened, so the album picker opened under the script's window checks. Dumbass Platterpus's `cancel` closes whatever window is on top, not the one it was written for: it closed the picker, called that a pass, and the run gave up 11 minutes in without knowing its album, blaming MusicBrainz, which had answered twice (new row PP-29). Waiting for the track titles before *Run* avoids it, which no guide of ours said until this one was wasted; the owner guide now does. 6 rows are open.

**Upstream reports 36 to 39 have checks, so a sync will say when upstream fixes one** (`docs/SETTLED.md`). `issues-to-file.md` told anyone reading it that every report's row re-checks it against `master`, and dumbass us had left four with no row at all. Each reads upstream's code for the defect and ours for the fix, and was seen to fail with upstream's file fixed and with ours put back.

**Upstream reports 24 to 40 are filed**: our owner posted them on upstream issue 167 on 2026-12-24, as the two comments rendered for it, so all forty are with upstream and OW-8 closes. It is our owner's word, since this session cannot open upstream's tracker. The two comment files leave, since a file that says *paste me* after it was pasted asks for a second posting; their text is at `4e52cd80`. `tools/gen-upstream-issues.py --comments` stays for the next report, and its test now proves it on a copy told that 24 to 40 are not filed. 5 rows are open.

**PP-21's row says what 0.7.141's drive-button step can and cannot see, and the owner guide says to leave an opened tray open.** Dumbass us wrote that from 0.7.139 the step reads the tray from the rip's own record. It never has on a real rip: Platterpus calls a property as a method, found it in the run of 2026-12-23, and fixed it on their `main` (R424, `platterpus@7712766a`). The transcript we filed says *"no record was named for this rip"*, and we quoted that step without the line. A press in round 47's run still counts on 0.7.141, since the step checks the tray itself once the rip ends, and it cannot fail the run either way; so Platterpus needs no release before it.

**The shared texts' version 14 is written out whole, for Platterpus to accept by hash** (`docs/handshake/draft-shared-v14/`: `PROTOCOL.md` v14, `3b11ae1d…`, and `seam-rules.md` v12, `12c50cf1…`; US-78). It carries US-78's three parts in the form Platterpus chose, and one rule both gates already run: two closing laps must name one build, with rows C52 and C53 for it. Nothing changes in either tree until both sides accept these by hash. Dumbass us had left the agreed parts as a table of sentences for someone to paste in later. The open-items list was reviewed whole today on our owner's word, *"close off as much as we can before round 47 closes"*: nine rows became six, and all six say what closes them.

**OW-9 closes: the rip PC needs no names file.** Whatever our owner sends is redacted here when it is filed, by `tools/ingest-bundle.py`, with the list this environment's setup script writes. The one tool of ours that reads the list on the rip PC is `tools/rig-check.py`, whose report says so when there is none. Dumbass us had been asking our owner to write a file by hand since November that nothing of theirs would have read before we did. 6 rows are open.

**Correction: 2026-12-13's run was not the first to read the reference disc's track 5 right.** Its README, `STATUS.md`, the entry that files it and our round 45 lap 11 S21 all said `C96464AB` came *"for the first time on file"*. The runs of 2026-11-24, 11-25 and 11-26 read it too, the last two in 26 of 89 reads. Dumbass us found it by putting every run's counts in one table, which nobody had. The README and `STATUS.md` are corrected; the lap is sent and stays, and our next lap says so.

**HW-25 closes as measured: tracks 3 and 5 of the reference disc swap with the drive's read-speed cap** (`docs/KNOWN-ISSUES.md`, *What this rig's drive does*, with each run's counts in one table). At 40x track 5 reads right about a third of the time and track 3 almost never; at 14x it is the other way round, and track 5 almost never. That the cap causes it is not established, and nothing either program sends is known to set it, so no run can be asked for at 40x, which is what the row waited on. `tools/read-run.py` and `tools/cross-rip.py` keep counting, and Platterpus's R255 keeps looking for what moves it. Parity row 6 points there. 7 rows are open.

**The parity table's check reads every kind of open-item id, and no longer needs one cited to pass** (`tests/parity_rows.py`). It learned the kinds of id from the rows still open, so closing the last `HW` row would have stopped it seeing a parity row still tracked in one, and it borrowed a cited item to prove it could fail, so it failed once no parity row waited on anything. It now reads the kinds from `docs/OPEN-ITEMS.md`'s note on ids and plants a closed item of each.

**HW-24 closes: the drive's SATA link is not why tracks 3 and 5 read differently** (`docs/KNOWN-ISSUES.md`, *What this rig's drive does*). All thirteen link resets on file are C2 reads the drive refused in track 3, and in the run of 2026-12-23 track 3 read 28 different ways with no reset at all. Why a C2 read there resets the link is still not known, and the entry says so. Dumbass us kept a row open that asked for *"each run's capture"* long after `tools/read-run.py` had started reading it every time. 8 rows are open.

**Upstream items 24 to 40 are two comments our owner can paste** (`docs/upstream/comment-items-24-to-32.md`, 36,411 characters, and `comment-items-33-to-40.md`, 47,232; `tools/gen-upstream-issues.py --comments`). For months dumbass us told our owner to post them on upstream issue 167 as one comment, *"ready to file"*, and it came to 86,000 characters where GitHub refuses anything over 65,536. The generator now refuses to write a comment over the limit, `--check` covers both files, and the suite holds them to the limit and to one of each unfiled item. OW-8 carries the steps. No defect's text changes but item 33's, which loses a reference to our rounds that upstream could not follow.

**A living document that quotes a passed release now fails the suite** (`tests/living_docs.py`). The owner guide must read Platterpus from the release our owner runs next, `docs/CHECKPOINTS.md` must record or judge every stable release from `.37`, and `SETTLED.md`'s current record schema must be the one `src/diagnostics.c` writes. Run on #208's tree it fails all three, which is what the entry below mends by hand. The handshake README's *Keeping the living documents current* says which documents to read again at each event, the half no check can do.

**The living documents are read against `.40`, Platterpus 0.7.141 and the run of 2026-12-23, on our owner's word of that day to keep them current.** The owner guide now starts with getting the right pair of programs, says to choose *Full acceptance* and not *Full acceptance, one disc*, and reads its Platterpus facts from 0.7.141, where dumbass us still quoted 0.7.139. The checkpoint record says why `.39` with 0.7.138 does not qualify. The README's list of what the log adds gains `Pregap search:` and `Pregap re-read:`, a release and a half after they shipped. `SETTLED.md`'s current record schema is 18, not 16; the handshake README's W3 row says the read times came in `/17`; and the sub-channel pregap entry opens with where it stands.

**The README of the run of 2026-12-22 is corrected: the drive's read-speed cap did move in it** (`docs/rig-2026-12-22-b01dfff/`, point 6). One `-I` run after X5's first tray cycle reads 40x, and the run's last `compare-drive-speed` says so. Dumbass us quoted the same step from 36 minutes earlier, before the tray cycles, as the whole run's answer, and the entry below that files the run repeats it. `STATUS.md`'s row is corrected with it. No track was read at 40x, so what the run says of tracks 3 and 5 stands.

**`tools/read-run.py` lays each record's read-speed cap at its open against its exit**, in a `SPEED CAP` section: how many records say what at each end, each run the cap moved inside, and each move between one record's exit and the next's open. Platterpus's `compare-drive-speed` compares opens only, so a cap that moves inside one run reads there as moving across whatever came next. Tested on five records in a run folder of their own, each part of the section failing its test when taken out.

**Our owner's one-disc Full acceptance run of `.40` with Platterpus 0.7.141, 2026-12-23, is filed** (`docs/rig-2026-12-23-9559c6f/`, evidence `f77bd8ed`, 513 files), the first time `.40` has read a drive. **Track 9's pregap is decided in all 197 of its logs, at 95 frames**: 161 from 207 failed reads, each one bit from passing, 6 from a read that passed, and 30 from the search alone. `.39`'s six logs in the same run all left it undecided. `Lock at exit:` printed in the 151 logs that held the lock and no other, 146 `held` and 5 `not read (the run was stopped by a signal)`. Nobody pressed the drive's button, so `NOT held` is still seen only in tests, and HW-32 and PP-21 stay open for it. No step failed (pass 1093, blocked 2, unreachable 1); the two blocked are Platterpus's cover-art fetch, stopped by TLS errors. No ripping error, no link reset, and all 102 signed files verify. It is not evidence toward a close (`counts_as_evidence: False`): round 47 still waits on the whole Full acceptance run. The cache table gains its fiftieth row.

**The drive's read-speed cap can move with no disc loaded in between** (HW-25). In that run one `-I` after a tray cycle read 40x at its open and 14x at its exit, 20 s later. The runs of 2026-12-14 and 2026-12-18 hold the same, and dumbass us read both, each time comparing one record with the next and never a record's two ends.

**PP-28 closes on Platterpus's code** (`platterpus@4a2b42cd`, on their `main`, not yet released): from round 47 their gate, like ours, refuses a close on two `GO`s that name two builds, and they reproduced it on round 46's two closing laps. 9 rows are open.

The golden reference and the interrupted sample, regenerated for round 47 lap 3's `Handshake:` line, were **generated by `01a1f2b9`** and **committed in the commit carrying this sentence**.

**Our round 47 lap 3 answers Platterpus's lap 2** (`docs/handshake/round-47-lap-03.md`), sent under our owner's standing word of 2026-11-03, since it moves no pin. It says `.40` is on beta and the run can start; accepts their amendment of G3, *"with 0.7.141, or a release of ours after it where a defect found before the run needs one"*; reports the two entries below, the close on two builds and the contract's missing messages; and asks their gate to compare the two pins too, new row PP-28. 10 rows are open.

**Two `GO`s that name different builds no longer close a round** (`tools/release-gate.py`, from round 47). Round 46 closed on exactly that: our lap 13's `HANDSHAKE-PIN` is `b01dfff`, and Platterpus's lap 12's is `6366c07`, the build before it. They found their header (their round 47 lap 2 S3); dumbass us had filed that lap, read it, closed the round on it and printed *"versions/pins/testing declared"*, since our gate asked that each side name a build and never whether it was the same one. The protocol calls that field *"the agreed build"*. Round 46's outcome stands: their lap's text approves `b01dfff`, and so does ours. Of the 39 rounds both sides closed with a `GO`, 8 to 46, it is the only one where the two differ. From round 47 the gate refuses such a close, naming both builds and both files. Tested with one build, one build written at two lengths, two builds, and none, each part of the rule failing its test when taken out, and on every filed round.

The provider contract and its JSON, regenerated for the rule above, were **generated by `9ff2d139`** and **committed in the commit carrying this sentence**. P5 goes from 184 strings to 191, and P5a stays at 20.

**PP-26 and PP-27 close on Platterpus's code** (their round 47 lap 2 S11 and S12), read at `aa4bd85b`. Their `scripts/lap_turn.py`, run here on every filed round, now names cyanrip's lap 1 of the next round after a close: round 46 after our lap 13 gives round 47 lap 1. Their R322 now says what is left of it, `.40`'s decision from failed reads and the C2 result. 9 rows are open.

**Track 9's 95 frames have a second witness in the same frame** (`docs/KNOWN-ISSUES.md`). Platterpus's lap 2 S10 found it: the frame's relative time, which counts down to index 1, reads 00:01:20, 95 frames, and the wrong bit is not in that field. Recomputed here from the filed bytes: of the 96 one-bit changes one makes the frame pass, and both fields then say 95. Dumbass us had read that frame since November and only ever quoted the half of it.

**The README and `SECURITY.md` say where to report a problem with this fork**, which closes OW-12: Platterpus's issues, https://github.com/rmccann-hub/Platterpus/issues. Our owner chose that on 2026-12-23 over turning this repository's Issues on, as Platterpus's round 47 lap 2 S20 relays. `SECURITY.md`'s first way, this repository's Security tab, stays first, and its fallback now names an address that takes issues. 11 rows are open.

**The provider contract lists every message its program prints on the way out of a failure** (`tools/gen-provider-contract.py`; Platterpus's round 47 lap 2 S14). `.40`'s new next step, *"libcdio-paranoia does not take this for a CD drive…"*, was in P2 and not in P5, where its three siblings are. The generator looks below a message for a failing exit and stops at the next branch, and here a harmless `if (msg)` stood between the two; dumbass us taught it to read the lines below a message and never the block around it. It now also reads the block: a message whose own `if` block ends the function as a failure is on a failure path, and so is one in a function only ever called from such a block. Seven messages join P5: that one; *"To report this, run the same command again with --diagnostics FILE added…"*; and five that say why a drive or an image could not be opened. Three rows that rested on their wording alone now have control flow behind them. None leaves. No line cyanrip prints changes. Tested on the messages by name, on two that must stay out, and on fourteen shapes, and each of five parts of the rule fails its test when taken out.

**Our round 47 lap 1 said `.40`'s contract has "fatal messages added", and it has none.** `tools/contract-delta.py --text`, which that lap cites, shows P5 the same by content from `.39` to `.40`, as Platterpus's S14 says. The two messages are in P2 only, which is the gap above.

**Correction to the entry that publishes `.40`, below:** when we wrote that we had run 0.7.141's log parser on each new wording of our lap 1's S5 to S7, we had not run two of them, the two-search `Pregap source:` and the undecided clause `Pregap search:` keeps. We have now, on the tagged release: 18 lines, those two and `.39`'s forms among them, each kept and none left unread.

**Platterpus's round 47 lap 2 is filed, `OPEN`** (`docs/handshake/inbound/round-47-lap-02.md`, byte for byte from their `main` at `aa4bd85b`: 16,794 bytes, sha256 `e1e62110…`), released by our owner on 2026-12-23. 0.7.141 reads each line `.40` adds in both forms and names `9559c6f` its build under test (S4 to S8). It checks our track 9 count from the frame's own bytes and finds a second count of 95 in it, the frame's own time to index 1 (S10). It finds our contract listing three next steps under *failures* and not the fourth (S14), accepts the round's goal with one amendment to G3, and relays our owner's answer to OW-12 (S20). Our lap 3 answers it.

**`0.9.4-rc3+platterpus.40` is published on beta, at `9559c6f`**, the build round 47 reviews, now that Platterpus's 0.7.141 is out (`v0.7.141`, `12fe1075`) and names it as its build under test, and **without CI's `macos` job**, on our owner's word of 2026-12-23, *"publish .40 without the mac once 0.7.141 is out"*. The one push run on `.40`'s sources, 51254349173 on `8d956072` (`git diff --quiet 9559c6fd 8d956072 -- src meson.build meson_options.txt` exits 0), passed its other ten jobs: evidence, fedora, fuzz, lint, mingw and the five linux builds. Its `macos` job got no runner, was cancelled after 15 minutes, and was cancelled again on its re-run: *"The job was not acquired by Runner of type hosted even after multiple attempts"*. So no Mac has built `.40`. Ledger row 58; the manifest's beta channel resolves to it, and stable stays `.39`. Its release proof is below: 238 of 238 from a fresh worktree, and an archive build that names itself `g9559c6f` and rips and verifies. Before publishing we ran 0.7.141's log parser on our golden log with each new wording of our lap 1's S5 to S7 put in, and `.39`'s two re-read endings: it kept every one and left none unread. PP-25 closes. Round 47's Full acceptance run can start.

**The release procedure says when GitHub has a Mac to give** (the handshake README, *Cutting a release*). From 2026-12-09, when the `macos` job left the pull-request path, to 2026-12-23 it passed in 7 of 8 tries at a weekend, US Eastern, and in 3 of 24 on a weekday, none of those after 2026-12-10; every other try was cancelled with no runner, and none failed. Dumbass us had been trying it whenever a merge happened to land, and calling it bad luck.

The golden reference and the interrupted sample, regenerated for round 47 lap 1's `Handshake:` line, were **generated by `e010ff92`** and **committed in the commit carrying this sentence**.

**Round 47 is open on our lap 1** (`docs/handshake/round-47-lap-01.md`), sent on our owner's word of 2026-12-23, *"Send it when green (Recommended)"*. It reviews `.40`, built at `9559c6fd`, and closes on one Full acceptance run of it with Platterpus's 0.7.141, under our owner's override of R8 point 3, *"Yes, close on .40 (Recommended)"*. It gives every line `.40` adds in full, says why track 9's pregap is 95 frames on this drive, and reports their turn checker naming nobody after a round closes and their R322 listing engine work `.36` and `.38` shipped. Each side's status had the other's release first; the lap orders them.

**The handshake README's step for running Platterpus's lap checker says what to point it at**: a throwaway clone of our working tree. As written that morning it named the tree itself, where their checker, which reads published branches only, refuses every commit we have not pushed; dumbass us had only run it after a push.

**`.40` at `9559c6fd` is proved as a release candidate, and is not published.** Its suite, run by `tools/record-release-suite.py` in a fresh worktree, passes 238 of 238 with one run header (`docs/release-evidence/9559c6f-suite.txt`), and its `git archive` build, declared released, names itself `g9559c6f`, rips `tests/fixtures/cdda.nrg` with `Ripping errors: 0` and verifies with `-Y`. It goes on beta once a Platterpus release reads it and CI's `macos` job passes on its sources, or on our owner's word without that job.

**`docs/OPEN-ITEMS.md` is reviewed whole for round 47's opening lap.** PP-23 and PP-24 close on Platterpus 0.7.140, read in its code: a part-read file is no longer called one the rip did not write (their R411), and a press is given as the person's word (their R410). Three rows open: PP-25, their 0.7.141, which round 47's run needs; PP-26, their turn checker naming nobody after every close; and PP-27, a row of theirs listing engine work as missing that `.36` and `.38` shipped. 13 rows are open.

0.9.4-rc3+platterpus.40 — 2026-12-23 — **beta**
===============================================
**For users:**
- The pregap of a track whose boundary sector the drive never reads clean can be decided from reads one bit from passing their check, and the log says so.
- Under `--lock-tray`, a new `Lock at exit:` line says whether the tray was still locked when the rip ended.
- `Pregap re-reads:` lists every track whose boundary sector was read again, ripped or not.
- A drive that answers and then cannot be read is named in the `--diagnostics` record, now `cyanrip-diagnostics/18`, with the operating system and the CD libraries' versions, and the last line says how to get that record.

**Released on the beta channel at `9559c6f` on 2026-12-23**, round 47's build under test, after Platterpus's 0.7.141 read every line it adds, without CI's `macos` job, on our owner's word that day, *"publish .40 without the mac once 0.7.141 is out"*. Round 47 closes on our owner's Full acceptance run of the pair. Stable stays `.39`.

The derived files for `.40`, the provider contract and its JSON, the dependency map, the golden reference and the interrupted sample, were **generated by `4a7b8a60`** and **committed in the commit carrying this sentence**. From `.39` the contract's stable lines only gain: none is removed or reworded.

**The version is `0.9.4-rc3+platterpus.40`, built for round 47 and not published.** It goes on beta once a Platterpus release reads what it adds, which our round 47 lap 1 gives in full. For a user, over `.39`:

- The pregap of a track whose boundary sector the drive never reads clean can be decided from reads one bit from passing their check, and the log says so. On the reference disc's track 9 that is what `.39` left as `94 or 95 frames (undecided)` in most rips.
- Under `--lock-tray`, the end of the log says whether the tray was still locked when the rip ended.
- `Pregap re-reads:` lists every track whose boundary sector was read again, ripped or not.
- A drive that answers and then cannot be read is named in the `--diagnostics` record, with the operating system and the CD libraries' versions, and the last line says how to get that record.

**What needs a drive** (HW-32): how often track 9 is now decided, and `Lock at exit:` after a press of the drive's button. No command is sent that `.39` did not send.

**A drive that answers and then cannot be read is named in the diagnostics record** (US-81, closed). Platterpus's round 46 lap 10 S10 asked us to read our failure path for a drive neither side has, and we ran every fatal path as a stranger would meet it. Each printed a diagnosable line and wrote its record. But where the drive had said what it was and the disc then could not be opened, the likeliest failure on an unknown drive, dumbass us threw the answers away and wrote `drive_declared: null`. The record now keeps them. It also gains `system`, the operating system and the two libraries that read the disc, and not the machine's name (`cyanrip-diagnostics/18`). `Unable to init cddap context!`, the line an unrecognised drive gives, has a next step like its neighbours. Where no record was asked for, the last line says how to get one, and the README says what to keep and what private details are in it. New row OW-12: this repository's Issues are off, so there is nowhere to send it.

**`Lock at exit:` says whether the tray was still locked when a rip ended** (US-79). `Tray lock:      held by cyanrip` was printed at the open and nothing after it, and on 2026-12-19 our owner's press of the drive's button opened the tray 85 s into such a rip, so the log alone read as if the lock had held throughout. Under `--lock-tray`, wherever the lock was held, the closing block now gives the drive's own lock state, read before cyanrip releases it: `held (…)`, `NOT held (…)`, or `not read (<reason>)`. It sends no command `.39` did not, and is tested on the page the drive returned before and after that press. The wordings are our round 46 lap 9 S10's, which Platterpus's lap 10 S8 read as the proposal for this round.

**Track 9 of the reference disc can be decided on a rip where no read of its boundary sector passes.** Five of the seven whole-disc rips of 2026-12-19 left its pregap `94 or 95 frames (undecided)`, and in the other two a raw P-W read passed its CRC and said 95. The frame that fails is one bit from passing, always the same bit in the reads we hold, and only one bit can make a frame pass; with it put back, the frame carries the sector's own address and says 95 too. So where every raw read fails, `.40` decides the sector if at least three reads are one bit from passing as its own frame and none names the other track. The log says that is how: `decided it from N failed reads, each one bit from passing the CRC`, and `Pregap source:` says it. A read that passes is still believed first. Two gaps in that record close with it: `Pregap search:` keeps the sector its search left undecided where a re-read then decided it, and a `Pregap re-reads:` block gives the re-read of every track one ran on, ripped or not. Built without a drive, on the drive's own reads of 2026-11-09; round 47's run says how often it decides.

**The handshake README asks for both lap checkers before a push** (*Writing our lap, held*). Platterpus's, run on our round 46 lap 13, refused two citations ours had passed, which until now only filing the lap in their tree would have shown.

**Round 46 lap 13 cites its two run READMEs at `f4cba000`, already on `platterpus-fork`**, before it is sent. It cited them at its own unmerged parent, which our checker now accepts and Platterpus's, run on the lap from a clone of their `main` at `75edc17b`, refuses. Both checkers read it well formed now. Its Diagnostics say so, and that pull request 204's first push failed on our checker's defect.

**The lap checker's README rule works in a clone with no evidence branch** (`tools/lap-statements.py`). Dumbass us tested `5b5b993e` only where the evidence branch can be read. CI's clones leave it out on purpose (HR-2 8b), so there the checker could not tell whether a commit was off that branch, took the doubt as a no, and refused round 46 lap 13 in six of pull request 204's jobs, the full suite here having passed. A commit that another branch holds is off the evidence branch, which is an orphan and never merged, and the checker now says so from those branches. Two tests on such a clone hold it, and the first fails with the change reverted.

**The golden reference and the interrupted sample are regenerated for round 46 lap 13**, **generated by `3d066ac6`** and **committed in the commit carrying this sentence**: the `Handshake:` line now reads round 46 lap 13, closed, `GO`.

**`.39` is on the stable channel.** On our owner's word of 2026-12-23, *"Yes, move .39 to stable (Recommended)"*, given for when round 46 closed, the ledger gains row 57 and `release-manifest.json` is regenerated from it: both channels name `.39` at `b01dfff`. It went on beta on 2026-12-17 without CI's `macos` job, which had no hosted runner; the job has since passed on `.39`'s sources in push runs 50497089184 (2026-12-19, on `854bdf52`) and 50712287968 (2026-12-21, on `031fddde`), whose `src/`, `meson.build` and `meson_options.txt` are `b01dfff`'s.

**Round 46 is closed, `GO`/`GO`, approving `.39` at `b01dfff`**, on Platterpus's lap 12 and our lap 13 (`docs/handshake/round-46-lap-13.md`), thirteen laps after our lap 1 opened it. Our lap 13 files and reads their *Close the console mid-rip* test of 2026-12-22, closes PP-22 on their R408, and reports PP-21, PP-23 and PP-24, the first of which dumbass us opened on 2026-12-21 and never sent. It relays our owner's words of 2026-12-23: Platterpus releases 0.7.140 now, with `.39` as its default, and its documentation is brought current before its next lap, as ours was before this one. The status block, the round table and the manifest's `round_closed` follow.

**Our lap checker reads a run's README cited at our own commit as the ordinary file it is** (`tools/lap-statements.py`). Dumbass us fixed US-80 one step too far: a filed path cited off the evidence branch was refused, and a run's README is the one filed file the default branch also keeps, corrections and all (HR-2 5a). So our own round 46 lap 13 was refused for citing two of them at its unmerged parent. Two tests hold it, and each fails with the change reverted.

**The living documents are current for round 46's close**, on our owner's word of 2026-12-23, *"before releasing lap 13 make sure all documentation and such is updated and current"*. Dumbass us had left `STATUS.md`'s protocol and Platterpus sections in round 45, naming 0.7.134 as their newest release and v12 as the protocol in force; both now say 0.7.139 and v13, read from their `main`. `KNOWN-ISSUES.md` still asked for a drive to try the raw P-W re-read, which decided track 9's pregap in 2 of 7 rips on 2026-12-19. `OPEN-ITEMS.md`'s US-59, US-78, US-79, PP-21, HW-24 and HW-25 pointed at rounds already run; the parity table said the engine line had not shipped; and both indexes called v14's wording missing or not agreed.

**The owner guide describes the Full acceptance run as Platterpus 0.7.139 runs it** (`docs/OWNER-GUIDE.md`). It was read from 0.7.138 and named round 46's runs as still to do. 0.7.139's own help puts the run at about 18 to 28 hours, not 14 to 23, takes the discs first and in any order, and asks for the eject button minutes after the last disc change, not after the damaged disc's tests. The guide now gives those turns as numbered steps, says round 46's two runs are done, and cites 0.7.139.

**PP-22 closes, and PP-24 opens on the same words** (`docs/OPEN-ITEMS.md`). Platterpus's R408 (`6b6a1a19`, on their `main`, not yet released) stops X7's words saying the lock held or the tray stayed shut in any branch: they now say *"the tray was not seen open"*, then what the rip's record settles. The same fix turned *"you said you pressed it"* into *"the drive's eject button was pressed"* for a person who answered that they pressed, stating as observed what only the person reported. That is PP-24.

**Platterpus's round 46 lap 12 is filed** (`docs/handshake/inbound/round-46-lap-12.md`), byte for byte from their `main` at `75edc17b`: 25,236 bytes, sha256 `f6141983…`, released by our owner on 2026-12-22. It is `GO`: their *Close the console* test ran on `.39` with 0.7.139, and `.39` stopped 1.25 s after the signal with its log complete and signed. It corrects their lap 10's two serial sentences, as our lap 11 S5 and S7 asked (their 2,964 split 54 paths with spaces into words), fixes X7's words (their R408, our PP-22), and carries the round summary. Our lap 13's `GO` closes round 46.

**Platterpus's *Close the console mid-rip* test of `.39` with 0.7.139 ran on 2026-12-22, and is filed** (`docs/rig-2026-12-22b-console/`, evidence `ed917348`). This was the part of round 46's G3 still open after the Full acceptance run of 2026-12-19. Our owner closed the script console with its close button while the rip read track 3. Platterpus sent one SIGTERM and no second, and `.39` signed its log about a second later: `Rip completed:  no (interrupted by SIGTERM, 2 of 14 tracks)`, `Interrupted at: track 3, mid-read`, exit 143, and the log verifies. Tracks 1 and 2 verify, and track 3 is named as partial. The report's `ok: False` is its four steps after the close, which ends the run by design. New row PP-23: the app says the rip *"did not write"* the partial file its own log names. The status line on the next run had also been misnaming the 2026-12-19 run's pair as 0.7.139 since our lap 11 changed its head; dumbass us, and it now says 0.7.138.

**The owner guide says the one-disc run is not the *Close the console* test.** *Full acceptance, one disc* ends with the same step, some 12 hours in, and twice now nobody was at the console when it came (2026-12-18 and 2026-12-22), so the rip finished and the step logged `PP-13 NOT RUN`. For round 46 the guide now says to run only the two-minute test.

**The README of the run of 2026-12-22 is corrected: it left out track 1's one wrong read.** Dumbass us read the run by `read-run.py`'s sections, and `cross-rip.py` showed what they don't. The `after cancel` rip read track 1 as `64CA69D1`, with no error reported, AccurateRip matching only frame 450, where the three runs before read it right. The log claimed no more than it saw, and Platterpus's securing pass read it right. The README now says so, with the run's counts of tracks 3 and 5, and HW-25 notes it.

**Our owner's one-disc Full acceptance run of `.39` with Platterpus 0.7.139, 2026-12-22, is filed** (`docs/rig-2026-12-22-b01dfff/`, evidence `023fff0a`, 535 files). It is not evidence toward a close (`counts_as_evidence: False`), and **its Z9, the *Close the console* test round 46's G3 waits on, did not run**: the rip finished all 14 tracks with the console still open. No step failed (pass 1095, unreachable 1). It is the first filing under our serial rule, and there was nothing to mask: 0.7.139 sends the serial masked. All 106 signed files verify as filed, since 0.7.139 puts the stop file under `/tmp` and no home path reaches a signed header, so PP-20 closes. Three SATA link resets came on refused C2 reads in track 3 (HW-24, thirteen on file). The read-speed cap held at 14.0x through 214 readings (HW-25). Platterpus's de-emphasis pair passes again, and the cache table gains its forty-ninth row.

**The golden reference and the interrupted sample are regenerated for round 46 lap 11**, **generated by `04e4ccb4`** and **committed in the commit carrying this sentence**: the `Handshake:` line now reads round 46 lap 11.

**Round 46's row in the handshake README records Platterpus's lap 10 and our lap 11**, and their lap 12, after the *Close the console* test, as next.

**Round 46 lap 11 is sent** (`docs/handshake/round-46-lap-11.md`), released in its pull request under our owner's standing word of 2026-11-03 for a lap that answers and moves no pin. It answers Platterpus's lap 10. G1, G2 and G4 are met, and G3 waits only on their *Close the console* test, now on `.39` with their 0.7.139, the newest pair since 2026-12-21. It reads their refiling against the copy it replaced, which holds, though their S4's *"a search of the filed files afterwards finds none"* covered only the 660 refiled; answers their S5 by masking a drive's serial in what we file, checked byte for byte against their masker; finds their count of our files that hold the serial 348 too high; finds their fix of our lap 9 S9 still ending with *"the drive's lock held"* where nothing shows it (PP-22); fixes our lap checker (US-80); reads US-79 as their S8 does; and answers their S9 and S10.

**`tools/items-delta.py` names a row by its first bold phrase that is not a label.** Dumbass us took any dated bold phrase for a status note, so Platterpus's R406, named *"Two tests misbehaved only under parallel load or in one order, 2026-12-21"*, printed as `To do:`, the label of its next bold phrase. A note is now a bold phrase ending in a colon (`**Done 2026-12-14:**`, `**To do:**`), as their rows write one; a test holds a dated name, and fails with the old rule.

**Two rows open from Platterpus's round 46 lap 10** (`docs/OPEN-ITEMS.md`). US-81: their S10 suggests we read our own failure path as a stranger with a drive neither side has would meet it, as their R403 to R405 did for theirs; round 47's opening lap carries the reading. PP-22: dumbass them fixed our lap 9 S9 by having X7's words stop naming a press where nothing shows the tray open, and left the same words ending *"the tray stayed SHUT: the drive's lock held"*, which nothing shows either, since their own docstring says the media poll sleeps while a rip holds the drive.

**Our parity rows 5 and 10 now say what the run of 2026-12-19 showed** (`docs/eac-parity.md`; Platterpus's round 46 lap 10 S9). Row 10 said *"Open until round 46's run"* shows their R44 on the damaged disc. The run did: the damaged disc's secure re-read with `.39` prints 46 `Suspicious position` lines in its EAC-layout log, our filed copy byte-identical to theirs (sha256 `31c1afc2…`), so the row's pair is done; that each position is where a sector was unsure is paranoia's word, not a second tool's. Row 5 now says their *Stop this track* (R49) was shown in the same run, as `--stop-track-file` was.

**Our lap checker reads a citation of evidence at any later evidence commit that holds the file** (US-80, closed; `tools/lap-statements.py`). Dumbass us refused Platterpus's round 46 lap 8 S9, which cited our `SOURCES.txt` at our evidence tip: the checker looked the manifest row up by the commit cited, and the row names the commit that first filed the file, so it found none. HR-2 6a lets a citation name any commit reachable from `refs/heads/evidence`, which only gains files. The checker now takes the row by its path, reads the file at the commit cited, fetching that commit into the evidence cache by its full ID when the clone lacks it, and holds it to the row's size and SHA-256 and to the branch. Three tests hold it, and each fails with the change reverted: a later commit holding the row's bytes passes; one holding other bytes is refused; and one off the evidence branch holding the row's bytes is refused, which the old checker passed as an ordinary artifact.

**A drive's serial number is masked in what we file, from our next filing on** (`tools/redact.py`; Platterpus's round 46 lap 10 S5, relaying our owner's word to them of 2026-12-21, *"Hide it from now on"*). Dumbass us filed the reference drive's serial 2,616 times since November: cyanrip's `--diagnostics` record keeps the drive's GET CONFIGURATION reply raw, and feature 0108h, *Logical Unit Serial Number*, carries it, in 2,614 files on our `evidence` at `79dcb74f` (308 of them in `docs/rig-2026-12-19-b01dfff/`), plus 2 session dumps of November that print it decoded, as `Drive serial number:`. The filing tools now read the serial from the reply's own structure (a data length that fits, then feature descriptors in ascending order stepping exactly to the end), never from a list, and turn each byte of it into `*` (2Ah), as hex wherever a run of hex holds it on a byte boundary and as text once the bundle's replies, or a line giving it as a field (`Drive serial number: X`, udev's `ID_SERIAL_SHORT=X`), have named it; every other byte stays as delivered, so a reader of the record still reads every feature. Checked against Platterpus's masker on the 350 files their refiling changed: all 350 come out byte-identical to their masked copies, 400 occurrences, the count their S4 gives; over our whole evidence tip the masker changes exactly the 2,616 files holding the serial and no other. `tests/personal_details.py` holds what is filed after this commit to it, found by git's pickaxe on `SERIAL_FEATURE`; what is filed already stays as it is, the evidence branch being append-only.

**Platterpus's round 46 lap 10 is filed** (`docs/handshake/inbound/round-46-lap-10.md`), byte for byte from their `main` at `844dc488`: 16,276 bytes, sha256 `c5b88ff3…`, released by our owner on 2026-12-21. It refiles their run of 2026-12-19 on their `evidence` at `6725f39f`, so lap 8's 26 citations of `evidence-purged` now read at an address HR-2 6a allows, and our lap checker passes every citation in it. It asks us to mask a drive's serial number in what we file (S5), re-grades their Part F rows 5, 10 and 23 (S9), and reads US-79 as a proposal for round 47 (S8). It is `OPEN`: G3 waits on their *Close the console* test.

The golden reference and the interrupted sample, regenerated for round 46 lap 9's `Handshake:` line, were **generated by `55775096`** and **committed in the commit carrying this sentence**.

**Round 46's row in the handshake README records Platterpus's lap 8 and our lap 9**, and their lap 10, after the *Close the console* test, as next.

**Round 46 lap 9 is sent** (`docs/handshake/round-46-lap-09.md`), released in its pull request under our owner's standing word of 2026-11-03 for a lap that answers and moves no pin, and their word of 2026-12-21, *"talk to platterpus about what you need"*. It answers Platterpus's lap 8. G1, G2 and G4 are met, and G3 waits only on their *Close the console* test. **26 of their lap 8's citations name their `evidence-purged` branch, which HR-2 6a does not let a citation rest on;** their S10, rewriting both evidence branches, is answered as a change to the shared protocol, which HR-2 3 forbids as written and both owners decide. It closes HW-26 on our owner's word, reads their R402 and finds one clause of their X7 verdict that states a press from a media-change line alone, proposes US-79's `Lock at exit:` line for round 47, concedes their reading of two disc-swap dialogs, and asks for Part F rows 5, 10 and 23 re-graded from the run.

**Our reading of 2026-12-19's two disc-swap dialogs was wrong, and Platterpus's is right.** Dumbass us guessed each dialog's disc from its title: we said L880's *Pick a MusicBrainz release* came from a disc MusicBrainz knows, and L920's *Rip as unknown album* from the damaged disc. The rotated app log in the same bundle shows the picker was the reference disc's, at 13:18:57Z, and the offer the census's CD-R's, at 13:20:59Z; Z11 to Z13 did not run because 0.7.138's script lets no disc fill two needs, as their round 46 lap 8 S32 says. The filed README is corrected by the correction rule, US-59's row says so, and the owner guide no longer says the census's CD-R serves under 0.7.138, which it cannot, only from 0.7.139.

**US-58 closes and US-80 opens.** US-58, *everything from a test in one place*, waited on Platterpus naming the two rip folders their `RIPLOGS.txt` counted missing on 2026-12-19; their round 46 lap 8 S32 does: three overwrite-test rips of one title leave one folder by design, and their R401 makes the count say so. Every test since 0.7.135 leaves one bundle with the app log and the drive-speed history, which is what the row asked. US-80 is ours: our lap checker refuses their lap 8 S9's citation of our evidence tip for a file our manifest row files under an older commit, which HR-2 6a reads as valid; it is fixed within round 46.

**`docs/seam-commands.md` lands at `dc5a8a51…`**, byte for byte from Platterpus's `main` at `ed428c57`, as their round 46 lap 8 S6 asks: their status cell for `--stop-track-file` alone changes, saying 0.7.138 sends it on every pass and 0.7.139 makes the file in the system's temporary folder. Our meaning and `HAVE from .39` stand.

**Platterpus's round 46 lap 8 is filed** (`docs/handshake/inbound/round-46-lap-08.md`), byte for byte from their `main` at `ed428c57`: 43,266 bytes, sha256 `262501c0…`, released by our owner on 2026-12-21. It reads our owner's whole Full acceptance run against G1 to G4, and leaves G3's *Close the console* test and our G4 reading. Our lap checker refuses 27 of its citations: 26 cite their run at `d7911853`, on their `evidence-purged` branch and not reachable from their `evidence`, which HR-2 6a requires; and one cites our evidence tip, `6a3d85c4`, for a file whose manifest row names an older commit, which our checker refuses and HR-2 6a reads as allowing. Both go in our lap 9.

**HW-26 closes on our owner's word of 2026-12-21: they pressed the drive's eject button during X7's rip and pushed the tray back in.** So on 2026-12-19 the tray opened under a lock `.39` reported held, the drive refusing the next reads as *tray open* and the record's page 2Ah *Lock State* reading 0 at exit: on this host the lock stops a software eject while the rip reads, and not the drive's own button. What fits is systemd's udev, which unlocks and ejects on a drive's eject request, and the run does not show it. The README's `--lock-tray` row says so; US-79 carries the log line that would show the lock's state at exit, and PP-21, Platterpus's step recording *"nobody pressed the button (the tray stayed shut)"*, now has both halves contradicted.

**The steward's pre-merge seam check now allows a change of theirs that a lap of theirs names for our copy.** Its rule let a shared document differ only by our own pending rows, so PR #199, which touches no shared document, met a stop it could not clear: Platterpus's round 46 lap 8, held, corrects their `--stop-track-file` cell in `seam-commands.md` for our lap 9 to land, and a held lap is not acted on. The rule now covers that case the other way, held or released, and requires the merging pull request to touch no shared document meanwhile.

**Three counts and an index entry, brought up to date.** `docs/upstream/README.md` said *"all thirty-nine rendered"* for forty issues, and reports *"24 to 39"*, after report 40 was drafted; `docs/README.md` indexed every living document but `TERMS.md`; and `docs/OPEN-ITEMS.md` gave its last full review as 2026-12-07, though round 46's opening lap reviewed it whole on 2026-12-16.

**`docs/SETTLED.md`'s signal row says `sigaction()`, and its check tests the claim.** It said `signal()` installs the stop handlers at one site, which `.39` (`cbe9be3f`) made false, and its check counted lines holding `signal(`, comments included, so it passed at four. The row now gives `sigaction()` at one site, `signal()` only where `sigaction()` does not exist, and no `SA_RESETHAND`; its check pins both counts at one and finds no reset.

**The README's option table says what the rig has shown, and lists `--stop-track-file`.** It still said `--lock-tray` *"has not held"* and that *"no filed run has tried"* `.38` on a drive, though `.38` and `.39` have printed `held by cyanrip (--lock-tray)` in every run since 2026-12-10; it now says so, and that on 2026-12-19 the tray opened under the lock when the drive's button was asked for. `--measure-accurate-stream` *"has run on no drive yet"* is now its 4 of 4 of 2026-12-14; `--read-c2` cites the run, not the closed HW-1; and `--stop-track-file`, `.39`'s, the one option in `--help` the README left out, has its row. *Fork differences* gains `.39`'s repeated stop signal and its new header lines, and the parity table's rows 5 and 21 give the run's Z18 and the raw P-W re-read's first decision.

**`docs/OWNER-GUIDE.md` and the handshake README follow Platterpus 0.7.138's own bundles.** Dumbass us left the guide telling our owner to pack every test with the gather script, under **Tools → Advanced → Run tests…**, and to expect round 45's run, while our owner has uploaded the app's own bundle from `~/platterpus-rig/bundles/` since 0.7.135. The guide now says so, with **Tools → Run tests…**, how to open that folder, the eject-button step and its *I pressed the eject button*, the Full acceptance run's length (14 to 23 hours by the app's help; 14 h 34 min on 2026-12-19), and *Close the console mid-rip* straight after it. Its sources are read at 0.7.138 (`5c5deb5c`). The gather script stays, for a test that leaves no bundle, and the handshake README's filing passage says both ways, with round 46's row brought to the filed run.

**The filed README of 2026-12-19's run names the reading plan where it now is**, `docs/history/ROUND-46-READING-PLAN.md`: dumbass us moved the plan in the commit after filing the README that cites it, and the copy on the evidence branch keeps the old path. Corrected here by the README's correction rule, with its manifest row naming this commit as `correcting_commit` in the next.

**`docs/ROUND-46-READING-PLAN.md` moves to `docs/history/`**, the run it was written for being read and filed (`docs/rig-2026-12-19-b01dfff/`). Its boxes are ticked where the README answers them, *not reached* included, and two stay open: Platterpus's *Close the console* test and our lap reading the run.

**Filed: our owner's whole Full acceptance run of `.39` with Platterpus 0.7.138, 2026-12-19, the run round 46 closes on** (`docs/rig-2026-12-19-b01dfff/`, evidence `79dcb74f`). It ran to its end, 14 h 34 min, N3 and its securing pass included: pass 1219, fail 3, error 1, blocked 1, unreachable 1, and no step that did not pass is `.39`'s. **Z18's per-track stop ended a held read on the damaged disc's track 18** 5.7 s after the file named it, the time the drive held its frame (US-76 closed). **The census's CD-R prints `yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)`** beside an ATIP answered as `CD-R` (US-74 closed). The raw P-W re-read decided track 9's pregap as 95 frames in 2 of 7 rips, the first time on the rig (HW-31 closed). The cap followed the disc at every load, 40x on the damaged disc and 14x on the reference disc but once (HW-12 closed). Z4 stopped with its footer, and the partial file is named by `Partial files:` (HW-3 closed); no sector was refused, so `-P 0`'s salvage stays unreached (HW-8 closed), every `-S` was set (HW-9 closed), the drive lists no page `0Dh` (HW-28 closed), and the damaged disc gave no sense in four runs while the drive's sense is on file from two other causes (US-14 closed). The tenth link reset is tied to a refused C2 read in track 3 (HW-24). **In X7 the tray opened under a lock cyanrip said it held:** the drive refused three reads as *tray open* 25 s after the button was asked for, cyanrip stopped with exit 74, and the record's page 2Ah *Lock State* reads 0 at exit. Dumbass Platterpus's step probed the tray only after the rip had ended, by when someone had shut it, and recorded *"the tray stayed shut"* while its own watcher had logged it open (PP-21 opens). What fits is systemd's udev unlocking and ejecting on a drive's eject request, not shown on the rig (HW-26). Our `Tray lock:` says what the lock came to at the open, and a log reader is entitled to think it held throughout, so US-79 opens to propose the state at exit in the log. 52 filed files do not verify as filed (PP-20). *Close the console*, Platterpus's separate test, is not in the bundle, and G3 waits for it. The cache table gains its 48th row; the parity table's row 23 cites the run.

**`tools/read-run.py` reads a census's `-I` probes for `Recordable:`, and checks every chase re-read's record.** Dumbass us built the *RECORDABLE* section for round 46's census and fed it only the logs, and a census probe writes none: on the run of 2026-12-19 it showed two discs and left out the CD-R, whose probe printed `yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)` in the report's step detail, found by hand. It now also reads each `-I` step's header from `report.json`, beside the record the step names. The *RECORDS* check looked up only album logs' records, so 176 chase re-reads' went unchecked; a first lookup by hand, by the logged name alone, found none of them and nearly went out as a Platterpus defect, when every one is filed as `<name>-chase-tNN.json`. Each sectioned log's record is now looked up under that name, and one missing is named. `tests/lap_and_run_tools.py` holds both, and both checks fail on the tool before this change.

**US-78's wording for the next shared-text change is drafted** (`docs/handshake/draft-shared-v14/CHANGES.md`), ahead of Platterpus's answer to our round 46 lap 7 S6. It writes the change both ways. (A) is as S6 proposed: four *"vN governs from round M"* sentences in `PROTOCOL.md` and three *"binds from round"* lines in `seam-rules.md`'s history, each with its replacement. (B) is one new section stating that a lap is read under the protocol it declares, leaving §18 to §21 as written, since v13 §21 *"edits no word of §10 to §20"* and every version since v10 has kept that habit. Our next lap recommends (B). It also carries `seam-rules.md` §5's example. No shared file changes until both sides accept a version by hash.

`docs/upstream/issues-to-file.md`, now forty items with report 40, was **generated by `36725d24`** and **committed in the commit carrying this sentence**.

**Upstream report 40 is drafted: a second Ctrl-C kills upstream cyanrip by the signal, because `signal()` is one-shot in its own build.** Upstream installs `on_quit_signal` with `signal()` (`cyanrip_main.c:1467` at `648b1dd`) in a strict `-std=c99` build with `-D_XOPEN_SOURCE=700`, where glibc's `signal()` has System V semantics and resets the handler as the first signal arrives. So the handler's *"Force quitting"* arm never runs. Run on a build of `648b1dd` with our bad-sector shim holding its first read of the image: SIGINT's bit in `/proc/<pid>/status`'s `SigCgt` was set, then clear after one `kill -INT`, and the second ended it killed by SIGINT; our build, with `cbe9be3f`'s `sigaction()`, kept the bit and exited 1. It gains its `SETTLED.md` row, which passes against our `master` mirror, and joins items 24 to 39 in OW-8 for our owner to file.

**`docs/ROUND-46-READING-PLAN.md` fixes in advance what round 46's Full acceptance run of `.39` is read against.** As the handshake README asks of a run expected in advance, the checklist is written before the bundle arrives. It covers the pair and identity checks; G3 and G4 of round 46's goal, with Platterpus's *Close the console* as the separate short test their lap 2 S19 makes it; what `.39` changed on the drive (Z18's stop, census disc 4's `Recordable:`, `Read libraries:`, a repeated SIGTERM, per-read times); each drive row the run can settle, with the four our owner agreed close after it unless reached; and what to read on Platterpus's side, PP-20 among it. `docs/README.md` indexes it as living until the reading is filed.

**`tools/read-run.py` lists each per-track stop and each disc's `Recordable:` line, for round 46's run.** Two new sections read what round 46's goal turns on. *STOPS* lists every track `--stop-track-file` stopped, from the logs (the composed `Done; (stopped on request …)` line, and `Track N not read whole`) and from the records (`stopped_on_request`, `stopped_read`), and says when the two counts differ: Z18 and US-76. *RECORDABLE* lists, per DiscID, each `Recordable:` wording its logs print beside what the records they name say the ATIP answered, a securing pass's renamed record included: census disc 4 and US-74. On the one-disc run of 2026-12-18: 43 logs passed the option and none was stopped, and the reference disc's 96 logs print `no, CD-ROM (drive's current profile)` with the ATIP not answered in all 96. `tests/lap_and_run_tools.py` holds both from the program's own format string; the log stops, the record stops and the `Recordable:` read were each reverted, and each failed it.

**`tools/ingest-bundle.py` judges the build under test when the run installed the approved build for its own A/B rips.** A build-comparison run puts the pin in for its A/B sections and the build under test back after them, so on 2026-12-18 the pair check said *"the bundle ran 2 builds … a run on more than one ripper is not one pair"* and judged neither, and the reading read the ledger by hand. Where the version probe names one build and every other build is one the run's own `install-ripper (fork-pin)` step installed, it now says so and judges the probe's build: that bundle reads `.39` *NEWEST*, release_seq 56. A second build the run did not install itself is still two rippers. The handshake README's filing commands now fetch their tags first, since on that day the app side read *UNKNOWN* from a shallow clone until they were fetched by hand. `tests/ingest_bundle.py` holds both cases; with the rule removed, the first fails.

**`tools/ingest-bundle.py` no longer counts `cyanrip --version`'s one line as a log cut short.** The run of 2026-12-18's only *NO FOOTER* was `session/run/rig-check/ripper-version.txt`, the rig check's copy of the banner, which the endings check read as a cyanrip log that never reached its footer. A file that is the banner and nothing else, and is not a `.log`, is now named on a `version:` line and left out of the count, so that bundle reads *every one of the 206 cyanrip log(s) ends with a signed completion footer*. A `.log` stopped after its banner is still flagged. `tests/ingest_bundle.py` holds it; with the rule removed, two checks fail.

**`tools/ingest-bundle.py` checks the filed copy of every signed log redaction changed, and says which bytes each `-Y` read.** Dumbass us headed the list *"-Y on every signed cyanrip log filed"* and checked only the bytes the bundle delivered, so the run of 2026-12-18 read *"104 of 104 verify"* while 153 of the signed logs filed from it did not: Platterpus 0.7.138 passes `--stop-track-file` under the home folder, and replacing that path breaks the signature over `Invoked as:`. The list now reads *as delivered*, prints *as filed, after redaction* under each changed log, counts how many filed copies verify, and warns by name for each that does not; `SHA256SUMS` gains *"-Y on the bytes filed here, after redaction"* under each. On that run: 104 of 104 as delivered, and 51 files changed by redaction, none verifying as filed. `tests/ingest_bundle.py` holds it with a stand-in verifier that accepts a log only while its home path is as written; with the check disabled, five checks fail. The run's README asked for this under *Questioned*.

**Filed: Platterpus 0.7.138's one-disc Full acceptance run of `.39`, 2026-12-18** (`docs/rig-2026-12-18-b01dfff/`, evidence `6a3d85c4`). It is not the run round 46 closes on: its report says `counts_as_evidence: False`, it leaves out the damaged disc, the census and the unknown disc, and its Z9, closing the console mid-rip, did not run. It failed no step: pass 1076, blocked 1 (their de-emphasis pair, whose release list 0.7.138 cannot place `.39` in) and unreachable 1 (the offset refusal, on a drive AccurateRip lists). It finds the ninth SATA link reset, a refused C2 read at LBA 31271 in track 3, tied by second and sector (HW-24). `Read libraries:` prints in every `.39` log, and `--stop-track-file` is on all 34 app rips, naming no track. Dumbass Platterpus passes that file as an absolute path under the owner's home folder, so every app rip's signed `Invoked as:` line carries it; once our redaction replaces it with `~`, 153 signed logs verify as delivered and not as filed. PP-20 opens to ask for a relative path. The cache table gains its 47th row, and HW-12, HW-24, HW-25, HW-26, US-74 and US-76 record what the run did and did not reach.

The golden reference and the interrupted sample, regenerated for round 46 lap 7's `Handshake:` line, were **generated by `6fbff35b`** and **committed in the commit carrying this sentence**.

**Round 46 lap 7 is sent** (`docs/handshake/round-46-lap-07.md`), released in its pull request under our owner's standing word of 2026-11-03 for a lap that answers and announces and moves no pin. It announces `.39` on our beta channel at `b01dfff`, which meets G1 and lets our owner's Full acceptance run of `.39` with Platterpus 0.7.138 start. It corrects our lap 3 S13: round 46's first two laps declared protocol 12 and v12's versions, as v13 §21's *Declaring 13* requires until both gates implement 13, and were right. It answers their S9 with the declared protocol, and finds the clash inside `PROTOCOL.md` too: each *Declaring N* paragraph from v10 to v13 ends *"vN governs from round M"*, which a round's first laps cannot follow when the protocol steps. US-78 opens to hold the three parts for the next change to the shared texts. It reports the version sweep of every lap we hold and our reader of their list, each now matching theirs. Status, the round table and the open items follow it.

**`tools/items-delta.py` reads Platterpus's rows by their rule, and checks itself against their generated counts.** Dumbass us classified their `TASKS.md` by a rule of our own, a marker only at the head of the cell, and our round 46 lap 5 S15 quoted the result: 34 rows *"whose status is only in their text"*. Their roadmap generator's `row_state` (`platterpus@028fa014:scripts/roadmapgen/records.py:96-110`) reads the first checkbox within 400 characters, `[x]` done wherever it stands, `[?]` open, and a note in prose before the first checkbox triaged, so those 34 were their 15 triaged rows, plus 2 done, 5 in part and 12 open. The tool reads a row as they do now, and where `TASKS.md` carries their generated `r_table`, it compares and prints *agrees*, or *DISAGREES* with each class that differs and exits 1. At `028fa014` it reads 211 rows, 136 done, 15 in part, 45 open and 15 triaged, and agrees. `tests/items_delta.py` holds each class and both outcomes; with the old rule put back, three checks fail and the run at `028fa014` disagrees on all four classes. Our round 46 lap 7 S12 reports it.

**Every lap we hold, both sides', is tested against the versions its declared protocol names, as Platterpus tests theirs** (their round 46 lap 6 S7). Of 39 laps that declare a protocol naming versions, two fail and stay as filed: our round 44 lap 1 and their round 44 lap 2, each declaring protocol 10, which names `seam-rules.md` v9, with v10, the version `seam-rules.md`'s history binds from round 44. `tests/handshake_wire.py` fails on a lap that newly fails, or on either record no longer failing. Revert-proved two ways: with the comparison disabled, both records stop failing and the test fails; and a wrong `OWNERSHIP-VERSION` planted in a scratch copy of their lap 6, which the per-lap check of our own laps never reads, is named. `tools/seam-check.py`'s comment no longer repeats our round 46 lap 3 S13, which said both sides had declared wrong numbers since the round opened. Dumbass us wrote that two laps after our own lap 1 S26 explained it declared protocol 12 because v13 §21 says so while a gate is behind.

**`.38`'s heading in this file says it is on stable from 2026-12-14.** Dumbass us moved the stable channel to `.38` that day (`4392db2b`, ledger row 55) and left its heading saying beta alone, where `.37`'s gained *"**stable** from 2026-12-07"* when it moved.

**`0.9.4-rc3+platterpus.39` is published on beta, at `b01dfff`**, the rebuilt `.39` round 46 reviews, **without CI's `macos` job**, on our owner's word of 2026-12-17, *"Publish without macOS (Recommended)"*, relayed in Platterpus's round 46 lap 6 S2, which closes OW-11. GitHub has given that job no hosted runner since 2026-12-14: push runs 49266276042, 49344659283, 49710285922, 49774767288, 49842590052 and 49946710965, and run 49936372235 dispatched by hand with its re-run, were each cancelled after 15 minutes, *"not acquired by Runner of type hosted even after multiple attempts"*. The last `macos` pass, run 49171529531 on `e63400cb` (2026-12-13), does not build `.39`'s sources. Push run 49946710965 on `ec75463a`, whose `src/`, `meson.build` and `meson_options.txt` are `b01dfff0`'s (`git diff --quiet` exits 0), passed its other ten jobs: evidence, fedora, fuzz, lint, mingw and the five linux builds. Ledger row 56; the manifest's beta channel resolves to it, and stable stays `.38`. Its release proof, filed in round 46 lap 5: the suite at `b01dfff0` from a fresh worktree, 237 of 237 with one run header (`docs/release-evidence/b01dfff-suite.txt`), and its `git archive` build, declared released, names itself `gb01dfff`, rips `tests/fixtures/cdda.nrg` with `Ripping errors: 0` and verifies the log with `-Y`. The handshake README's *Cutting a release* says only our owner's word publishes without the job. Platterpus's Full acceptance run of `.39` with their 0.7.138 can start: its `expect-newest-pair` step passes only once the newest published release is `b01dfff` (their lap 6 S3).

**Platterpus's round 46 lap 6 is filed, `OPEN`** (`docs/handshake/inbound/round-46-lap-06.md`, byte for byte from their `main` at `028fa014`: 13,697 bytes, sha256 `7dbe93a4…`). It relays our owner's word on OW-11, *"Publish without macOS (Recommended)"* (S2), and answers our lap 5's ask: their Full acceptance run needs `.39` on beta, since its `expect-newest-pair` step passes only when the newest published release is the build under test (S3). Their gate now checks declared versions against the ones the declared protocol names, as ours does (S5), and their S6 shows the consequence for round 46's first two laps: both declared protocol 12 with the versions v12 names, so neither was wrong, and our lap 3's finding that they were was wrong too. Their sweep finds two laps that fail the rule, our round 44 lap 1 and their round 44 lap 2, each declaring protocol 10 with `seam-rules.md` v10 where v10 names v9; our own sweep of every lap we hold finds the same two and no others. It asks one thing (S9): does `seam-rules.md`'s history, which binds a version from a round, govern, or the protocol a lap declares.

The provider contract's JSON, regenerated because `seam-commands.md` at `90fadd3b…` moves `--stop-track-file` to the rip path's table, so its `path` is `rip` where it was `other`, was **generated by `05f960a7`** and **committed in the commit carrying this sentence**. The Markdown contract differs only in its build line and is left as generated by `8e710b44`.

The golden reference and the interrupted sample, regenerated for round 46 lap 5's `Handshake:` line, were **generated by `7ed230fe`** and **committed in the commit carrying this sentence**.

**Round 46 lap 5 is sent** (`docs/handshake/round-46-lap-05.md`), released in its pull request on our owner's word of 2026-12-17, *"when ready (if not questions) release lap 5"*. It answers Platterpus's lap 4 S14 with our gate reading the versions the declared protocol names, checks their four fixes in their code, corrects our lap 3 S21, whose clause set the kept read's speed beside all five reads' time, and gives `.39` proved as a release candidate and waiting on CI's macOS job for beta (OW-11). Status and the round table follow it.

**`.39` at `b01dfff0` is proved as a release candidate, and waits for CI's macOS job before it goes on beta.** Its suite, run by `tools/record-release-suite.py` in a fresh worktree, passes 237 of 237 with one run header (`docs/release-evidence/b01dfff-suite.txt`); its `git archive` build, declared released, names itself `gb01dfff`, rips `tests/fixtures/cdda.nrg` with `Ripping errors: 0`, and its log verifies with `-Y`, while a copy with one digit of `AccurateRip v1:` changed fails with exit 2. *Cutting a release* also requires CI's `macos` job to have passed on its sources, and GitHub has not given that job a runner since 2026-12-14: every push run since, a run dispatched by hand on `platterpus-fork` and its re-run were each cancelled after 15 minutes, *"not acquired by Runner of type hosted even after multiple attempts"*, every other job green. `.39` goes on beta in its own pull request once a `macos` run passes, or on our owner's word without one.

**The shared-file versions a lap of ours declares are checked against the numbers its declared protocol names, not its file's own** (Platterpus's round 46 lap 4 S13 and S14). Our lap 3's rule compared the number with the file's own, and would have refused their round 45 laps 8, 10 and 12, which declared seam-rules 10 under protocol 12, rightly, after v13 had landed in both trees. `tools/seam-check.py` now reads PROTOCOL.md's *"The versions vN names"* sentence for the declared protocol (v10 on; earlier versions name none, and a lap declaring one is reported `UNPROBED`), and `tests/handshake_wire.py` pins v12's 10 and 4 and v13's 11 and 5; revert-proved.

**`seam-commands.md` landed at `90fadd3b…`**, byte for byte from Platterpus's `main` at `f119141b`, as their round 46 lap 4 S9 asks: our `--stop-track-file` row moved from §1b to §1, the flags the rip path sends, with their type, range, refusal and sending cells, since every app rip of their 0.7.138 to `.39` sends it; our meaning and `HAVE from .39` cells unchanged, and §1's count line now twenty-seven. Nothing else changed.

**Platterpus's round 46 lap 4 is filed, `OPEN`** (`docs/handshake/inbound/round-46-lap-04.md`, byte for byte from their `main` at `f119141b`: 17,858 bytes, sha256 `748880f8…`). Their 0.7.138 is out, tagged `v0.7.138` at `5c5deb5c`, and reads every line of `.39` rebuilt in both forms; it sends `--stop-track-file` on the album pass of every app rip to `.39`. It accepts our lap 3's four findings and fixes each in 0.7.138: their laps now pass their own statement checker (this one passes ours too), their gate checks the shared-file versions, the speed prints `0.030 X`, and positions outside a track are counted apart. Our owner chose R377 as we advised, and agreed that HW-8, HW-9, HW-28 and HW-31 close after the run unless it reaches one, both relayed in their S19 and S20. PP-19 closes: 0.7.138 is out. OW-10 closes too: their S20 relays that our owner deleted four of the five pages, and the artifact list read 2026-12-16 shows only *Platterpus road to finished* left of them. It asks one thing (S14), and moves `--stop-track-file`'s row to §1 of `seam-commands.md`, `90fadd3b…`, for us to land.

The golden reference and the interrupted sample, regenerated for round 46 lap 3's `Handshake:` line, were **generated by `e3bcf892`** and **committed in the commit carrying this sentence**.

**Round 46 lap 3 is sent** (`docs/handshake/round-46-lap-03.md`), released in its pull request under our owner's standing word of 2026-11-03 for a lap that answers and announces and moves no pin. It gives `.39` rebuilt at `b01dfff0` with lap 1's S44 and S45, every new wording in full, lands Platterpus's `seam-commands.md` with our `--stop-track-file` row on it for them to land, and declares protocol 13, which both gates implement, so US-57 closes. It corrects our lap 1 S16 on the chase logs, and finds four things: their lap 2 refused by both sides' statement checkers, both sides' shared-file versions declared as v10 and v4 since round 46 opened where v13 names v11 and v5 (ours fixed), and two in their EAC-layout log, a speed of 0.030x printed `0.0 X` and positions outside a track counted as not listed. Status, the round table, US-76 and PP-19 follow it.

**A lap of ours declares the shared files' versions its own files give, from round 46 lap 3.** v13 governs from round 46 and names `seam-rules.md` v11 and `OWNERSHIP.md` v5, which both trees hold since v13 landed on 2026-12-09; our round 46 lap 1 declared `SEAM-RULES-VERSION: 10` and `OWNERSHIP-VERSION: 4`, as every lap of both sides had since, and `tools/seam-check.py` checked only that each line was there. Dumbass us: a check of the line and not the number passed a wrong number, and a receiver that excuses a hash mismatch as a version step would have excused real drift. It now fails a lap of ours from round 46 lap 3 whose number is not the file's own (`VERSION_VALUES_FROM`), and `tests/handshake_wire.py` holds it, revert-proved; sent laps stay as sent.

**The 2026-12-14 run's README, point 12, is corrected: the 105 chase re-reads' logs are in the bundle.** It said they were not, and our round 46 lap 1 S16 told Platterpus so; they are, one section each in the eight `.platterpus-verified-read.txt` files, all signed, each verifying with `-Y`, as their lap 2 S12 said. US-58 and PP-19 said it too and are corrected with it. The README is corrected in `69b70753`, which its manifest row now names in place of `9f3683aa`.

**`tools/ingest-bundle.py` and `tools/read-run.py` read a log kept as one section of a file.** Platterpus keeps each chase re-read's log as a section of `<album>.platterpus-verified-read.txt`, after a `=== … ===` header, its argv and its exit status; both tools took a file for a log only when its first line was the banner, so the 105 chase re-reads of 2026-12-14, all in the bundle, whole and signed, went unread, and dumbass us told Platterpus in our round 46 lap 1 S16 that their logs were not in the bundle. Their lap 2 S12 said where they were; read here from the filed bytes, all 105 sections are signed and each verifies with `-Y`. `tools/cyanrip_logs.py` is now the one reader of where a log starts and ends in a file, found by structure: a file opening with a `=== … ===` header is sectioned, and each section holding a banner holds a log from the banner to its signature. `ingest-bundle.py` says how each section ended and runs `-Y` on each section's own bytes (`N of N signed section(s) verify`); `read-run.py` prints `SECTIONED LOGS` and matches each chase record, kept as `<name>-chase-tNN.json`, to the section naming `<name>.json`, so on that run its `RECORDS` list names only the overwrite test's three. Tested in `tests/ingest_bundle.py`, `tests/redaction.py` and `tests/lap_and_run_tools.py`, each part revert-proved.

0.9.4-rc3+platterpus.39 — 2026-12-17 — **beta**
===============================================
**For users:**
- `--stop-track-file PATH` ends one track's reads and lets the rip go on: once the file holds a track's number, a `-Z` track with a whole read keeps the read the repeat limit's rules keep, a track with no whole read finished is left unripped, and the log says it stopped on request.
- A second SIGTERM or SIGHUP no longer kills a rip: the stop goes on, the log gets its footer and the record is written, with exit 143. A second Ctrl-C still quits at once.
- `Recordable:` takes the disc's ATIP over the drive's current profile, so a CD-R the drive reports as CD-ROM now reads `yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)`.
- The log names the libraries that read the disc, in a new `Read libraries:` line below `Encoder:`.
- The `--diagnostics` record is `cyanrip-diagnostics/17`: each `-Z` read's own time, and the per-track stop's fields.

**Released on the beta channel at `b01dfff` on 2026-12-17**, round 46's build under test, after Platterpus's 0.7.138 read every line it adds, without CI's `macos` job, on our owner's word that day, *"Publish without macOS (Recommended)"*. Round 46 closes on our owner's Full acceptance run of the pair. Stable stays `.38`.

The derived files for the rebuilt `.39`, the provider contract and its JSON with `--stop-track-file`, the stop's wordings and schema `/17`, the man page, and the golden reference and the interrupted sample, were **generated by `8e710b44`** and **committed in the commit carrying this sentence**. The dependency map and SBOM came out unchanged.

**`+platterpus.39` is rebuilt with Platterpus's two asks of round 46 lap 1, S44 and S45**, still not published: our lap 3 gives every new wording in full and names the rebuilt build as the round's pin. What changes from `ab41c79f`, each in its entry below:
- **A new option**, `--stop-track-file PATH`, long-only, with `--help`'s line *"Stop reading a track once this file holds its number"*, one refusal, `--stop-track-file needs a file name, and was given an empty one!`, exit 64, and our `seam-commands.md` row.
- **New log wordings**, all printed only when the file names a track: the `Done; (stopped on request …)` line, `Secure re-read:  did NOT converge after N read(s) (stopped on request)`, and `Track N not read whole: stopped on request before a whole read finished`; `Secure re-reads:` names a stopped track with those that did not converge. No other line changes.
- **The record moves to `cyanrip-diagnostics/17`**: per track `stopped_on_request` and `stopped_read`, and `times` on each entry of `reads`. Additions only.
- **Our parity table**: row 5 gains the stop, and row 10 says it stays open until round 46's run shows Platterpus's R44 on the damaged disc, as their lap 2 S33 asks us to say.

**Each `-Z` read's own time is in the record, from `.39` rebuilt** (US-77, closed here; our round 46 lap 1 S45, which Platterpus's lap 2 S31 accepted for their unreadable verdict, whose `Unreadable:` row could say only that *"cyanrip times a track's reads together, not each read"*). Each entry of `rip.track_state[].reads[]` gains `times`, one per whole read that gave its checksum, in read order: `{"read": 3, "began": "2026-12-16T15:08:59Z", "us": 936548}`, its number counting from 1, when it began in UTC, and how long its frames took to read, the time `Extraction speed:` uses under `-Z`; `null` when memory for one could not be had, and then none is kept. A read `--stop-track-file` stopped midway has no checksum, so it is in no entry: it is the track's `stopped_read`. Record only, in `cyanrip-diagnostics/17` with the stop's fields. `sc_read_times` holds it on an image whose reads come in pairs, each slowed by the shim to a known floor, and `tests/diagrecord.c` pins the layout and the `null`; revert-proved three ways, the append, the checksum filter, and a cumulative time in place of each read's own.

**`--stop-track-file PATH` ends one track's reads and lets the rip go on, from `.39` rebuilt** (US-76, our round 46 lap 1 S44, which Platterpus's lap 2 S31 accepted for their 0.7.138). EAC lets a person give up on one track and go on; a signal ends the whole run, and through podman it may never reach the reader. The file is read where the rip loop already checks for a signal's stop, between frames, at most once a second and first a second into the track, and again at each `-Z` read boundary, where `--reread-time-limit` is checked; its numbers are its runs of digits, a missing file names none, and cyanrip never writes it. A `-Z` track it names after a whole read keeps the read the repeat limit's rules keep and says where it stopped: `Done; (stopped on request between reads, after 1 whole read; at most 1 read agreed; kept B664A115, read 1 time)`, or `during read 4, after 3 whole reads`, with `; last whole read %08X, not kept` when that one is not kept; its block's `Secure re-read:` ends `(stopped on request)`, and `Secure re-reads:` names it with the tracks that did not converge. A track it names before any whole read is not ripped, `Track 1 not read whole: stopped on request before a whole read finished`, which is no ripping error, and `Partial files:` names it. The record moves to `cyanrip-diagnostics/17`: each track gains `stopped_on_request` and `stopped_read`. A frame the drive has not returned is not cut short: the check waits for it, as a signal's does. `sc_stop_track_file` holds each outcome on an image, and each part was revert-proved one at a time. **Needs a drive** to show it ending a long read on the damaged disc.

**`seam-commands.md` landed at `51ecf83d…`**, byte for byte from Platterpus's `main` at `f5613e7d`, as their round 46 lap 2 S35 and S36 ask: their cells for `--measure-accurate-stream` and `--stop-disc-at-exit` now say *from our 0.7.137*, the release that first sent each. Those two cells are the only change.

**Platterpus's round 46 lap 2 is filed, `OPEN`** (`docs/handshake/inbound/round-46-lap-02.md`, byte for byte from their `main` at `f5613e7d`: 24,557 bytes, sha256 `f901b973…`). It reads `.39`'s four new wordings in their 0.7.138, accepts S44 and S45 into round 46 with 0.7.138 waiting on our lap 3's wordings, amends G3 to run their Close the console test after the Full acceptance run, implements protocol 13 in their gate, fixes their rescue's naming (R376) and `sigterm-world`'s timing (R374), records the page answers our lap 1 asked for, and corrects our S16: the 105 chase logs were in the bundle, as sections of their `.platterpus-verified-read.txt` files, which our tools did not open.

**Two more for `.39`, asked by Platterpus for round 46 lap 1 and taken in it**: a per-track stop requested through a file (US-76), EAC's way to give up on one track's re-reads, checked between frames so one long read can be stopped, and each `-Z` read's own time in the record (US-77). Both are built before our lap 3, which gives their wordings.

**Parity row 10 says Platterpus's R44 is done for their 0.7.138**, where it tracked R44 as open: their parity scan of 2026-12-16 listed our row as pending until it did (their status block's `fork-parity-row-10`).

**Every lap of ours carries an `## Items` section and our column of the road to finished.** Our owner, 2026-12-16, asked that each side report its opened and closed items to the other and read the other's, and that Platterpus hold the roadmap and send its status back. The handshake README's lap step now runs `tools/items-delta.py` both ways and sends our column to Platterpus's `TASKS.md` roadmap section. OW-10 holds our owner's decision on which of this project's five claude.ai pages to delete, once Platterpus's round 46 lap 2 says what it recorded; the four disabled scheduled tasks were deleted that day.

The dependency map and SBOM, regenerated for `tools/items-delta.py`'s `git` call, were **generated by `4cb41f40`** and **committed in the commit carrying this sentence**.

**`tools/items-delta.py` reports what opened, closed or changed in each side's list between two commits**, on our owner's word of 2026-12-16, *"i want you to get items, pending, complete, or otherwise from them. i want you to send open items if you find them to them, and report open, closes, etc, item to them"*. `ours BASE HEAD` reads our `docs/OPEN-ITEMS.md`, whose rows leave when they close: opened, closed, moved between sections, and open now by section. `theirs PEER BASE HEAD` reads Platterpus's `TASKS.md`, whose rows stay with a `[x]`, `[~]` or `[ ]` marker: new, changed, gone, and every row by state. From our round 45 lap 11 to round 46 lap 1 ours opened 2 and closed 7; from their lap 12 to their `be99192b`, 7 rows are new and 24 changed. `tests/items_delta.py` checks each kind of line against a change made on purpose, and fails five ways with opened and closed swapped.

**Every release re-checks our parity table, as Platterpus's does.** Our owner told Platterpus on 2026-12-16 to *"make sure parity data on both sides is updated as a rule on new releases"*, and their R364 asks it of us from `.39`: our `docs/eac-parity.md` named no release and had not been changed since before `.38` was published. It now opens *Checked for release 0.9.4-rc3+platterpus.39*, `tests/parity_rows.py` fails while that line names any version but `meson.build`'s, so the commit that sets the next version cannot pass until someone has read the table for it, and the release step says so. It also cites Platterpus's Part F for the grading and the yardstick, where it cited the 2026-10-26 plan-of-record page that Part F replaced.

The golden reference and the interrupted sample, regenerated for round 46 lap 1's `Handshake:` line, were **generated by `a761b1e3`** and **committed in the commit carrying this sentence**.

**Round 46 lap 1 is sent, opening the round on `.39`** (`docs/handshake/round-46-lap-01.md`), released in its pull request on our owner's word of 2026-12-16, *"when you are fully done, release the next lap and give to them"*. Under our owner's override of R8 point 3 the round reviews `.39`, built at `ab41c79f`, and closes on our owner's Full acceptance run of `.39` with Platterpus's 0.7.138, run to its end. It gives every new wording in full; accepts Platterpus's road to finished, with our counts corrected; answers their link-reset item from `tools/read-run.py` (both resets on our rips' C2 reads, not the cache probe's), their track 18 item (`--reread-time-limit`, since `.28`), and their self-checking item with our US-75; finds four of theirs: `RIPLOGS.txt` counts 84 of 227 rip records and none of the 105 chase re-reads, the rescue calls its own probe *the reader*, `sigterm-world` reads before the rescue writes, and their parity table grades CD-R detection *Better* on a line that said `no` on a CD-R; asks for every stale row of their parity table by line; and proposes closing HW-8, HW-9, HW-28 and HW-31 as not reachable on this rig.

**Our parity table gains the extraction engine's row**, which `.39`'s `Read libraries:` answers: Platterpus's Part B lists it, and ours had no row for it, so the audit of 2026-12-16 nearly missed the one parity line `.39` adds.

**Cutting a release regenerates the contract's JSON too.** The handshake README's step wrote `PROVIDER-CONTRACT.md` and never `PROVIDER-CONTRACT.json`, which names the version and commit, so `.39`'s was generated by hand beside it; both now go through scratch files, written before either is copied, since the generator refuses a dirty tree.

The derived files for `.39`, the provider contract and its JSON with `Read libraries:`, the golden reference and the interrupted sample, and the dependency map and SBOM, were **generated by `6e9868b7`** and **committed in the commit carrying this sentence**.

**`+platterpus.39` is built: a repeated stop signal no longer kills a rip, `Recordable:` reads the disc's ATIP, and the log names the libraries that read the disc.** It is not published: our round 46 lap 1 gives every new wording in full and names this build as the round's pin, as our owner asked on 2026-12-16, *"we might need to just make them accept the next version of ours so we can keep going"*; it goes on beta once a Platterpus release reads `Read libraries:`.

- **What a reader of the log or standard output meets**, each in its entry below:
  - on standard output, a second SIGTERM or SIGHUP while stopping prints *"Still stopping after this read: a repeated stop signal asks the same; only a second Ctrl-C quits at once."*, and the stop goes on to its footer, record and exit 143;
  - `Recordable:`'s reasons where the disc answers an ATIP: `(drive's current profile and the disc's ATIP)`, `(the disc's ATIP; the drive's current profile says …)`, `(… was not readable)` and `(… 0x%04x is not a CD profile)`;
  - `Read libraries:`, a new header line below `Encoder:`.
- **The record was unchanged at `ab41c79f`**, `cyanrip-diagnostics/16`, and so were the options and `--help`; `.39` rebuilt changes both (the entry above). No exit code is new, but a second SIGTERM or SIGHUP now ends in the first one's exit 143, where `.38` died of the signal (a caller's `-15` in Python).
- **What needs a drive**: `Recordable:` on round 44's census disc 4 (US-74). A second SIGTERM during a drive's read is held on images by `sc_repeated_sigterm`; Platterpus's 0.7.137 no longer sends one.

**Every row of our parity table says where it stands, and a test keeps each one tracked in a row that exists.** Our owner asked on 2026-12-16 whether every parity item on our side was done. In the code, yes, but for rows the drive must settle; in the table, no. Dumbass us filed the run of 2026-12-14, closed HW-1, HW-5 and HW-30, and left `docs/eac-parity.md`'s rows 6, 23 and 16 naming them as where they were tracked, row 16 saying `--measure-accurate-stream` had run on no drive the day after it measured 4 of 4 on the BDR-209D, row 21 silent on the three runs of the pregap re-read and on the 40x search deciding 95 frames where EAC reads 94, and row 10 silent on `Other read:`, which has named the seconds where `-Z` reads disagree since round 38 (31 such lines in the drive run of 2026-12-14); so a session reading the table for what was left would have built a positions line we already print, as this one nearly did. The four rows now say what each run showed; `tests/parity_rows.py` fails a row whose *Tracked in* column names an item `docs/OPEN-ITEMS.md` no longer holds (three failures on the old table), and the handshake README's run-filing step now names the parity table.

**The log names the libraries that read the disc, from `.39`:** a new header line below `Encoder:`, `Read libraries: libcdio 2.1.0 x86_64-pc-linux-gnu; libcdio-paranoia 10.2+2.0.0 x86_64-pc-linux-gnu`, each string as the loaded library reports itself at run time. EAC's log opens by naming its engine, and ours named only the encoder, so two rips read through different libcdio-paranoia releases could not be told apart from their logs; Platterpus's parity table says so, *"libcdio-paranoia's version is still not printed"* (`platterpus@4eee661a:docs/eac-parity.md:432`). `sc_reporting` reads both strings from the libraries through `ctypes` and compares, saying `UNPROBED` where they cannot be loaded; it fails with the line removed and with a wrong version printed. **A new line Platterpus must read before `.39` ships:** their completeness sweep fails on any disc line it does not know (`platterpus@4eee661a:src/platterpus/parsers/cyanrip_log.py:3738`), so the line goes to them in round 46's opening lap.

**`Recordable:` takes the disc's ATIP over the drive's profile, from `.39`** (US-74). Dumbass us shipped a `Recordable:` that asked the drive's current profile alone, and the BDR-209D says CD-ROM for a burned CD-R: round 44's census disc 4, whose ATIP `.38` read on 2026-12-14 as CD-R (lead-in 97:26:66), printed `Recordable:     no, CD-ROM (drive's current profile)` in every log, contradicted by the same run's record. Only a recordable disc has an ATIP, so where the disc answers one, its Disc Type answers and the profile is named beside it where it disagrees: `yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)`, or `(drive's current profile and the disc's ATIP)` where both agree; with no ATIP the line is as before. `tests/drivecaps.c` holds all eight forms, checks each against Platterpus's pattern (one parenthetical, at most 120 characters), and feeds `crip_recordable_value()` the drive's own two replies for that disc from the record; with the ATIP ignored, that case fails. Platterpus's parser takes the new reasons as they stand; the wording goes to them in round 46's opening lap. **Needs a drive:** no drive has printed the new line yet; round 46's run of `.39` on that disc shows it.

**`tools/read-run.py` lists each filed record no log names, and lays each kernel link reset against the read a record refused** (US-75 closes). It matched each log to its record but never each record to a log, so the 2026-12-14 run's 105 chase re-reads, its `-I` runs and three of the overwrite test's rips, none with a log in the bundle, were found by a script written that day; and both of that run's link resets were tied to their refused C2 reads by hand, as every reset since 2026-12-12 had been. Now *RECORDS* counts the `-I` runs and chase re-reads and names every other record as `NO LOG:`, and *KERNEL* reads each `session/run/kernel*full*.txt`, takes the READ CD command the kernel printed before each reset, and prints `TIED:` with the record, kind, LSN and time where a record's `c2_refusals` or `failed_reads` holds that sector within 3 s, or `NOT TIED:`. On the 2026-12-14 run both resets come out `TIED:`, to the records `…T080709Z` and `…T082537Z`, as found by hand. `tests/lap_and_run_tools.py` checks both, and both checks fail with the old tool. Platterpus's half of our owner's word is PP-19's.

**`tools/ingest-bundle.py` reads every log that opens with our banner, and says *unknown* where a shallow clone cannot answer** (US-75, half). Dumbass us read the 2026-12-14 bundle with a tool whose ENDINGS check opened `*.log` alone, so the twelve securing-pass logs Platterpus names `.platterpus-securing-pass.txt` were read by hand, and whose pair check called Platterpus's 0.7.137 *NOT A RELEASE* because the shallow clone it asked had not fetched tag `v0.7.137`: a confident wrong answer where *unknown* was true. Now a `.txt` is opened too, and taken as cyanrip's only when it opens with the banner, so Platterpus's addendum is not; and a tag missing from a shallow clone gives `app: UNKNOWN`, naming the `git fetch --tags` that would settle it. `tests/ingest_bundle.py` checks both, and fails three ways with the old tool.

**Filed: our owner's Full acceptance run of `.38` with Platterpus 0.7.137, 2026-12-14** (`docs/rig-2026-12-14-6366c07/`, evidence `decfeb69`). Pass 1075, fail 2. **Every stop kept its footer:** Platterpus's 0.7.137 rescue signalled nothing, Z4 stopped mid-read on the damaged disc's track 18 in about 2.4 s and N3's securing pass in about 12 s, both signed. **First measured on the drive:** accurate stream, 4 of 4 re-reads aligned; `--stop-disc-at-exit`, sent and accepted, with `standby` at the next open; ATIP, on census disc 4; and the drive's first sense data, at both ends of the reference disc. So HW-1, HW-5, HW-22, HW-27, HW-29 and HW-30 close, and PP-18, their 0.7.137, with them. Dumbass us print `Recordable:     no, CD-ROM` for census disc 4, whose own ATIP says CD-R: US-74, for `.39`. Dumbass Platterpus's rescue called its own `aftersigterm` probe *the reader* (*"36s"*), and `sigterm-world` still reads before the rescue writes; those, their link check missing the script's own rips, L3191's audit on an unknown disc, a 16-hour ceiling holding their securing pass too, and the 105 chase re-reads' missing logs are PP-19, for their 0.7.138. What our own tools left to be found by hand, the securing-pass logs' footers, a false *NOT A RELEASE* and records with no log among them, is US-75, on our owner's word of 2026-12-16. The cap follows the load, not the disc (HW-12), two more link resets on refused C2 reads in track 3 (HW-24), and the cache table gains its forty-sixth row. The damaged disc's report bundle of 2026-12-16 is named in the README and not filed twice: everything in it but an older app-log rotation is in the run's bundle. Its README's count of rip records, 215 where its own list makes 227, is corrected in `9f3683aa`, which its manifest row names as the correcting commit.

The golden reference and the interrupted sample, regenerated for round 45's close, whose `Handshake:` line now reads the round closed, were **generated by `4392db2b`** and **committed in the commit carrying this sentence**.

**Round 45 is closed, `GO`/`GO`, and `.38` is on the stable channel.** Platterpus's lap 12, released 2026-12-14, is filed byte for byte from their `main` at `acbe1af7` (16,968 bytes, sha256 `bfc50fbb…`); our gate reads round 45 closed, approving `.38` at `6366c07`. It accepts our lap 11's S12, S18 and S19, each fixed in their 0.7.137, and moves the census, the unknown disc and Z9 to round 46's run. On our owner's word of 2026-12-14, *"yes, move stable to .38 when round 45 closes"*, the ledger gains row 55 and `release-manifest.json` is regenerated from it: stable is `.38`, and beta's `round_closed` is true. PP-17 leaves *Waiting on Platterpus*, which now holds PP-18, their 0.7.137, which round 46's run needs. US-14, US-58, US-59, HW-26, HW-27, HW-29 and HW-30 name round 46's run, and US-14 records that N3's 9,679 errors were all paranoia skips, reads the drive answered, so its sense was never asked.

The golden reference and the interrupted sample, regenerated for round 45 lap 11's `Handshake:` line now that it is released, were **generated by `31a1bb22`** and **committed in the commit carrying this sentence**.

**Round 45 lap 11, `GO` on `.38`, released on our owner's word of 2026-12-14**, *"release lap 11 and merge when green"*, after it was published held because a `GO` moves the pin (`docs/handshake/round-45-lap-11.md`). G1 to G5 are met on the runs of 2026-12-10, 2026-12-12 and 2026-12-13, and no run shows a defect in `.38` that makes the pin unsafe: the one the round found, the one-shot stop handlers, is in `.37` too and costs only a rip already cancelled its footer. It answers Platterpus's Z5 question: cyanrip writes no footer from `atexit`, and N3's cancel stopped it mid-read on the damaged disc in 1.35 s with footer and record, a SIGTERM the container wrapper forwarded. Dumbass Platterpus's rescue holds that no signal reached the reader behind the wrapper, so it sent the reader's second SIGTERM in both Z4s, and `.38` died of it. The lap also finds their `sigterm-world` reading *no rescue* where the log records one, `expect-drive-free`'s 134 s being their own footer wait, and their two `seam-commands.md` cells naming 0.7.135 and 0.7.136 for flags neither sent, and announces `.39`'s repeated-signal request for round 46. The golden reference and the interrupted sample, whose `Handshake:` line names the held lap, were **generated by `365a9cc6`** and **committed in the commit carrying this sentence**.

**Every row round 45's opening lap names has a step after round 45.** Dumbass us left five of them, HW-1, HW-3, HW-8, HW-9 and HW-12, ending *carried to round 45* with nothing after it, which is what round 45's G5 forbids, and HW-8 at *Not run* though Platterpus's Z3 ran `-P 0` on the damaged disc's track 17 in both whole runs, which both our filings missed. Each names its next step now, as do HW-5 and HW-24, whose steps still named round 45's run. HW-8's two reads: no error reported, `READ: 624`, AccurateRip on frame 450 only, and two CRC32s, `53705B56` and `D98BEF35`, so the drive returned every sector, though not the same audio twice, and the salvage path zero-filled none; next, `-P 0` on track 18, where the rerun logged 1,145 reads past 10 s. HW-24 now asks whether the cable's motherboard end was reseated before the rerun.

**Filed: our owner's rerun of `.38` with Platterpus 0.7.136, 2026-12-13, the run round 45 closes on** (`docs/rig-2026-12-13-6366c07/`, evidence `8c0115a0`). Pass 1020, fail 3, blocked 295. Platterpus's X7, Z4 and de-emphasis fixes work. Dumbass Platterpus gave the damaged disc's secure re-read a 10-hour wait when track 18 alone needs 10 to 12 h at `-Z 2 -r 5`, so the run ended there, before the census and the unknown disc, and its 5 s rescue sent the Z4 reader a second SIGTERM again, which `.38`'s one-shot handlers turn into a death with no footer (fixed for `.39`). **HW-22 is measured once:** the run's own cancel at that ceiling stopped cyanrip mid-read on track 18 in about 1.3 s, footer and record written; reads there took up to 81 s. **HW-24:** a sixth link reset, at 20:19:39Z, a refused C2 read at LBA 49148 in track 3, tied by second and sector. **HW-25:** tracks 3 and 5 swap with the cap. In single-track rips at 40x, track 3 never read `59D352DD` and track 5 read `C96464AB` 6 times in 11, for the first time on file, where at 14x track 3 matches about half the time and track 5 never. Track 9's pregap is decided at 40x and not at 14x. The cache table gains its forty-fifth row, and HW-1, HW-5, HW-9, HW-12, HW-22, HW-24 to HW-26, HW-28, HW-29, HW-31, US-58, US-59 and PP-17 record the run. Its README, filed with the run, cited a pre-rebuild copy of the `.39` fix and misread which release bundles every rip's log; the copy here is corrected in `dbd3ed14`, which its manifest row names as its correcting commit.

**A repeated SIGTERM or SIGHUP is the same stop request, from `.39`; only a second Ctrl-C quits at once.** A container wrapper forwards a consumer's SIGTERM to the reader, and the consumer's own rescue may then send one: Platterpus's did 5 s into the damaged disc's stop on 2026-12-13, and the reader died with no footer and no record (HW-22). Now a second SIGTERM or SIGHUP prints *"Still stopping after this read: a repeated stop signal asks the same; only a second Ctrl-C quits at once."* and the stop goes on, so the log still gets its footer and the record is still written, with exit 143. Ctrl-C twice still quits at once, and SIGKILL ends anything. `sc_repeated_sigterm` sends two SIGTERMs into a slowed read and wants the notice, exit 143, a log `--verify-log` accepts and a record naming SIGTERM; without the change it gets the quit at once and fails. **Not released:** a new line and a new exit after a second SIGTERM are handshake material, for our lap 11 to announce and round 46 to agree before `.39` ships. The provider contract and its JSON, whose source anchor and line numbers moved with the handler, were **generated by `c7db2eff`** and **committed in the commit carrying this sentence**.

**A second stop signal now reaches the handler.** Dumbass us installed the SIGINT, SIGTERM and SIGHUP handlers with `signal()` in a build with `-D_XOPEN_SOURCE=700`, where glibc gives System V semantics: each handler was reset to the default as it ran. So a second signal killed cyanrip where it stood, with no footer and no record, and *"Quitting at once; the log is not finished."* never printed on Linux, whatever the comment above it said. Found 2026-12-13 reading why the damaged disc's stop of 2026-12-12 left no footer (`docs/rig-2026-12-12-6366c07/`, point 3; HW-22). They are installed with `sigaction()` now, with no reset and, as before, no restart; Windows keeps `signal()`. `sc_repeated_sigterm` sends two Ctrl-Cs while the bad-sector shim holds a read (its new `CRIP_READ_HOLD`, which says when it is holding) and wants the quit-at-once notice and exit 1; with `signal()` put back it gets a death by SIGINT and fails. It first slowed the read for a while instead, and #187's ThreadSanitizer job showed the signal could cut that short and end the stop before the second signal, so the case was not reached; a held read cannot be cut short. Hardware: none needed, the handler is not drive I/O.

**Round 45 now closes on the rerun of `.38` with Platterpus's 0.7.136**, released 2026-12-13 at `99b7dae1` with their fixes for Z4 (R354) and X7 (R347), by their handoff that day, which our owner relayed. `STATUS-RUN-NEXT` names that pair and our lap 11 waits for the run; PP-17 records 0.7.136.

**Checkpoints, our half** (the owner, 2026-12-12; Platterpus's R349): a `checkpoint/vX.Y.Z` branch at the cyanrip commit a Platterpus release was proven with, which the ruleset *Checkpoint branches*, created by our owner on 2026-12-13, refuses to move or delete. `docs/CHECKPOINTS.md` holds the criteria (a passing Full acceptance run, a round closed `GO`/`GO`, a stable release, no known bug, our owner's word), how one is made and the record, which is empty: `.37` had its tray-lock defect and `.38`'s run of 2026-12-12 did not pass. `tests/checkpoints.py` holds each row to the ledger, the evidence manifest and the round table, and first proves on nine broken rows that it fires. The dependency map and SBOM, which now list `tests/checkpoints.py` among the tests that run `git`, were **generated by `f84e0f43`** and **committed in the commit carrying this sentence**.

**Filed: Platterpus 0.7.135's whole Full acceptance run of `.38`, 2026-12-12, which ended early on their script** (`docs/rig-2026-12-12-6366c07/`, evidence `747391ec`). Pass 984, fail 2, blocked 335. Dumbass Platterpus's Z4 puts `expect-drive-free 600` straight after `cancel-rip`, where their own verb fails at once while a rip worker exists, with the words *"put it after the cancel's own wait"*; `abort-if-failed` then took the damaged disc's secure re-read, the census and the unknown disc with it. X7 failed as R347 says it will. Their 5 s rescue then most likely sent the damaged disc's reader its second SIGTERM, which ends cyanrip at once with no footer and no record, so HW-22's stop is still not measured. **The SATA link reset twice**, at 04:46:13Z and 04:52:17Z, and for the first time `.38`'s record ties each to a refused C2 read at the same second and sector, LBA 31246 and 31296 in track 3: all five resets on file are C2 reads in track 3 (HW-24, HW-1). `.38` did what it was built to do: the lock held in all 6 filed logs that asked (HW-26), every finished rip ended `Ripping errors: 0`, the pregap re-read printed the same line, the A/B reads track 3 right 4 of 4 under each build, and `.38`/`.37` time 0.995. The cap held 14x on the reference disc through three tray cycles and drew 40x on the damaged disc (HW-12). The cache table gains its forty-fourth row, and HW-1, HW-5, HW-9, HW-12, HW-22, HW-24 to HW-26, HW-28, HW-29, HW-31, US-58 and US-59 record the run. The 2026-12-10 one-disc run's reading gains the *Questions, gaps and next time* section every reading must end with, so its manifest row's correcting commit moves to the commit that adds it. The steward skill's failure table gains #184's two: a README corrected after filing with no correcting commit, and the runner's Microsoft package source answering 403.

**Filed: Platterpus 0.7.135's *Full acceptance, one disc* run of `.38`, 2026-12-10, which is not the run round 45 closes on** (`docs/rig-2026-12-10-6366c07/`, evidence `ff925cbe`; its report says `counts_as_evidence: False`). Pass 973, fail 1, blocked 1, unreachable 1. The fail is dumbass Platterpus's X7 again, in a new costume: R312 put a `wait-for-rip` after `press-eject-button`, which already waits for the rip whenever the lock holds, so on `.38`, whose lock does hold, the wait finds no rip and fails, attended or not. Dumbass us first wrote it up as a step that only needed someone at the rig, until their verb said otherwise. `.38` held up: `--lock-tray` held the tray in all 6 filed logs that asked and the app's eject was refused (HW-26); the raw P-W re-read ran and left track 9 undecided after 207 reads, as the filed reads predicted (HW-31); the BDR-209D lists no temperature page (HW-28) and answers the power state (HW-29); no SATA link reset, the first night since the drive-end reseat (HW-24); the cap read 40x after two of three tray cycles and 14x otherwise (HW-12); and `.38` reads as fast as `.37`, 0.994 and 0.995. All 40 rip logs end `Ripping errors: 0`. Platterpus's packer kept 40 of the run's 79 rip folders, dropping the 39 oldest at a cap of 40, all six `.37` A/B rips among them (US-58). Platterpus already has both for their 0.7.136: their lap 10 S7 moved every rip's log into the bundle there, and their R347 mends X7. The cache table gains its forty-third row, and HW-1, HW-9, HW-12, HW-24 to HW-26, HW-28, HW-29, HW-31, US-58 and US-59 record the run. Its README was corrected after it was filed, for X7's cause, the CTDB label and the folder cap, so its manifest row names `1ca69096` as the correcting commit (HR-2.2 d). Dumbass us left that field empty until #184's evidence job failed on it, a check `tools/evidence.py verify-rows` runs locally in a second.

**`0.9.4-rc3+platterpus.38` is published on beta, at `6366c07`**, the rebuilt `.38` our round 45 lap 9 named as the build under test, now that Platterpus's 0.7.135 reads every line it adds, on our owner's word relayed on 2026-12-10, *"Cut tonight, run tonight"*, and Platterpus's handoff asking us to publish it. Ledger row 54; the manifest's beta channel resolves to it, and stable stays `.37`. Its release proof: the suite at `6366c078` from a fresh worktree, 231 of 231 with one run header (`docs/release-evidence/6366c07-suite.txt`); its `git archive` build, declared released, names itself `g6366c07`, rips `tests/fixtures/cdda.nrg` with `Ripping errors: 0` and verifies the log with `-Y`, and a copy with one `AccurateRip v1:` digit changed fails at exit 2. **CI's `macos` job, required once per release since 2026-12-09, passed** on the push of `5912ea7d` (workflow run 48434576109, 2026-12-10 00:02 to 00:11 UTC), whose `src/`, `meson.build` and `meson_options.txt` are `6366c078`'s; that run's tests differ from the candidate's in two files, `tests/terms_both_projects_use.py` (a two-line docstring) and `tests/workflows.py` (the macOS schedule rule). HW-24 is half done: the drive end of both cables reseated, the motherboard end not yet.

**Platterpus's round 45 lap 10 is filed, `OPEN`, and their `seam-commands.md` cell landed** (`docs/handshake/inbound/round-45-lap-10.md`, byte for byte from their `main` at `0dd83e67`: 13,733 bytes, sha256 `bc657ccb…`). Their 0.7.135 is released, tag `v0.7.135` at `e2d048ad`, naming the rebuilt `.38` at `6366c078` as the build under test and reading every line it adds; it fixes the offset pattern our lap 9 S18 found and puts right S17's and S19's claims in their files. `docs/seam-commands.md` is theirs at `a2d01a0d…`, which fills their cell for `--measure-accurate-stream`: no app rip sends it, and the Full acceptance run sends it in one drive step from their 0.7.136. Every intake check passes. Lap 11 is ours, after tonight's Full acceptance run.

0.9.4-rc3+platterpus.38 — 2026-12-10 — **beta**; **stable** from 2026-12-14
===============================================
**For users:**
- `--lock-tray` now opens the drive for writing on Linux, which the lock needs to hold; where that open fails, the rip goes on read-only and `Tray lock:` says why.
- `--stop-disc-at-exit` asks the drive to stop the disc spinning as cyanrip exits, with the tray left where it is, and `Disc stop:` says what the drive answered.
- `--measure-accurate-stream` reads one stretch of the disc several times and says whether the reads line up, under the drive's own `Accurate stream:` claim; it has run on no drive yet.
- Where the pregap search cannot decide one sector, that sector is read again a second way, and `Pregap re-read:` says what that read decided.
- A `.toc` image opened from another folder now says to change to its folder and run again; the `-T` and `-p` refusals list their valid values, and three drive set-up failures say what to try next.
- The `--diagnostics` record is `cyanrip-diagnostics/16`: the disc's ATIP, the drive's temperature and power state, and when each failed read happened.
- Requests to AccurateRip, AcoustID, the Cover Art Archive and MusicBrainz name this fork's repository, and a cover fetched by URL no longer leaks memory.

**Released on the beta channel at `6366c07` on 2026-12-10**, our round 45 lap 9's build under test, after Platterpus's 0.7.135 read every line it adds, on our owner's word relayed that day, *"Cut tonight, run tonight"*. Round 45 closes on it with that release, on our owner's Full acceptance run of the pair. Stable stays `.37`.

**CI's macOS job no longer runs on a pull request; a release needs it once instead**, on our owner's word of 2026-12-09, *"do recomended"*: GitHub found no `macos-26` runner for PR #181's head for nine hours, thirteen tries each cancelled at 15 minutes with no step run, while every other job was green, and lap 9 waited on it. No user of this fork builds it on macOS (Platterpus is Linux only), so the job now runs on each push to `platterpus-fork`, weekly on Sundays at 06:43 UTC and by hand, and the handshake README's *Cutting a release* requires a passing `macos` run on a commit that builds the candidate's program (the same `src/`, `meson.build` and `meson_options.txt`) before a release is published, naming any test that differs. The steward skill counts ten jobs as green on a pull request, and its failures table says what a cancelled push run means now.

The golden reference and the interrupted sample, regenerated for round 45 lap 9's `Handshake:` line now that it is released, were **generated by `8893b54f`** and **committed in the commit carrying this sentence**.

**Upstream report 39 drafted, run on a build of upstream's `648b1dd`** (`docs/upstream/defect-reports.md`): a cover `-C` names by URL leaks that URL at exit, since `fetch_image()` puts the URL the transfer ended at over the art's own without freeing it (`src/coverart.c:246`), the leak our `f0bcf346` fixed. Upstream's `master` is still `648b1dd`, read on 2026-12-09 with `git ls-remote` through this session's proxy.
- **What was seen:** on that build with AddressSanitizer, a rip of a disc image with `-C` naming a loopback URL ends with LeakSanitizer's `Direct leak of 33 byte(s)`, allocated where `main()` copies the `-C` value, and exits 1. A build without the sanitizer exits 0 and shows nothing, and the audio, the saved cover and the CUE sheet are the same either way. Nothing was run on a drive.
- **The fix:** our one line, `av_free()` before the replacement, applied to `648b1dd` by hand, rips the same with no report and exit 0, for one cover by URL and for three.
- **The counts follow:** the upstream README, `carried-patches.md` (and a §2 row), `SETTLED.md`, OW-8, `STATUS.md` and the round 45 run plan count report 39. So does `tools/gen-upstream-issues.py`'s docstring, which still said thirty-five: dumbass us moved its `COUNT` for 36 to 38 and left the sentence a reader reads three reports behind. Filing 24 to 39 stays our owner's (OW-8).
- **`docs/upstream/issues-to-file.md`**, regenerated for report 39, which it renders as item 39 of 39 with links resolved against upstream's `648b1dd`, was **generated by `e43aa135`** and **committed in the commit carrying this sentence**.

**Our round 45 lap 9 is released, `OPEN`, on our owner's word of 2026-12-09, *"release lap 9 and merge when green"*, and names the rebuilt `.38`** (`docs/handshake/round-45-lap-09.md`): Platterpus's status asked it to answer their parts A and B before it goes, so it now gives the six items closed with no build and the four built into `.38` at `6366c078`, each wording in full, with the release proof (231 of 231 from a fresh worktree; a `git archive` build declared released names itself `platterpus-fork-g6366c07`, rips `cdda.nrg` with no errors and verifies with `-Y`, and a tampered log fails at exit 2); how their parser at `6fbe6523` takes each new line; `seam-commands.md`'s new §1b row sent by its hash; a finding that their offset pattern loses the offset of a drive whose offset is one sample, because it wants `samples` where we print `1 sample`; six claims about cyanrip in their documents and one screen that our tree contradicts; and our rows for their roadmap page in their ten kinds. Its S9 no longer calls F2 settled nor F12 moved to `docs/upstream/`.

**`docs/TERMS.md` no longer exempts v13's drafts**, which `d00e2ba9` removed on 2026-12-09 when the terms test dropped its hold on them; the terms test's description said the same and is corrected, and `docs/README.md` names v13's among the drafts removed when they landed.

**The handshake README's data register says what the record gives**: four rows read *proposed* as they stood at round 30 lap 9, though the `--diagnostics` record has carried each, whole or in part, for weeks: per-track paranoia counts and each skip's position from `/10` (`paranoia_all_reads`, `error_positions`), the drive's declared read speed from `/14` (`read_performance`), and each `-Z` read's checksum from `/13` (`reads`). Each `-Z` read's time is not given, and stays proposed.

**The handshake README's round table and three paragraphs put right**: row 45 said round 45 is on our lap 1, with lap 8's and lap 9's text spilled into its record column; it says our lap 9, held, and the column lists the two files. A paragraph still narrated round 35's laps in the present tense, a round closed since 2026-10-20; rows 30 to 35 hold that history, and it keeps only the two facts they lack. Another described a `proposed/` folder gone since v10 landed on 2026-11-17; drafts live in `draft-shared-vN/` now. And the table of Platterpus's paths gave their laps' names as they were at `abd2eb8`, `round17lap02FROMplatterpusTOcyanrip.md`, where their outbound folder at `3325c20e` holds `round-NN-lap-LL.md` and no such name.

**`STATUS.md`'s *Now* says where round 45 stands**: its heading put round 45 on our lap 7 under a block that names lap 9, held; its *Rounds* opened on "Round 44 is open" two days after round 44 closed, said lap 7 would be sent when its pull request merged, which #180 did, and had no word of Platterpus's lap 8 or our held lap 9. The heading says lap 9, held, and v13 in both trees; round 44's opening bullets speak in the past; and lap 8 (filed at `ff8970c4`) and lap 9 (in #181) have their bullets.

**The owner's guide catches up with round 44's close and Platterpus's 0.7.134**: it listed two tests round 44 still needed, two days after round 44 closed with both carried to round 45's Full acceptance run, and said Platterpus's next release would fold them into a Full acceptance run of 14 to 23 hours, where their 0.7.134, released 2026-12-07, does, and its help says about 16 to 25 hours, 17 to 27 while a newer cyanrip build is tested.

**The README says what cyanrip does in four more places**: cover embedding works in `flac`, `mp3`, `alac_mp4`, `aac_mp4` and `opus_mp4`, as its own format table marks, where the feature list said mp3, flac, aac and opus, and `aac` and `opus` embed nothing; `Preemphasis:` has six statuses since `.36`, where the README listed `.35`'s three; `--lock-tray`'s row says `.38` opens a Linux drive for writing and what `Tray lock:` says when that fails (HW-26); and two typos inherited from upstream's text, *deeemphasis* and *reffered*, are spelled right.

**Three rows of `docs/eac-parity.md` put right**: row 23 said no recordable disc had been read on a drive, though round 44's census read a burned CD-R as `yes, CD-R` on 2026-12-04; row 21 said the cue writes track 9's earlier bound without saying it is undecided, though `.36` writes `REM PREGAP_UNDECIDED` beside it, and tracked it in HW-6 and R43-1, which left the open list on 2026-12-02 and 2026-11-30; and row 10 tracked the read positions in a `STATUS.md` line that does not exist, where they are the record's `error_positions`.

**`docs/upstream/README.md` no longer says every report was filed**: its bold lead called `defect-reports.md` bug reports filed on 2026-10-16 for thirty-seven defects, while the same cell, OW-8 and `issues-to-file.md` say only 1 to 23 were; the lead now says 1 to 23.

**`docs/upstream/carried-patches.md` catches up with reports 36 to 38 and `.36`'s cover fix**: it said reports 1 to 35 are rendered for upstream, where `issues-to-file.md` renders 38, and its table of our fixes lacked 36 (`52ebaff`), 37 (`b7d0929`) and 38 (`80981d3`); report 34's row said Targa, JPEG 2000, Sun Raster and JPEG-LS covers still fail here, which `21513c49` fixed in `.36`; it called raw P-W reading open as US-12, which closed on 2026-12-02; and it counted fourteen long-only options of ours, missing `--read-c2` and `--stop-disc-at-exit`.

**Four rows of `docs/SETTLED.md` put right**: C2 read by cyanrip itself sat under *Never run anywhere* three days after `--read-c2` recorded flagged bytes on the BDR-209D (`docs/rig-2026-12-05-drivecap/`, HW-1); the resource row's lead said resource use is unmeasured at disc scale above its own two disc-scale measurements on an image, and cited US-20 as open; the record's schema was "`/13` now" where the source writes `/16`; and the upstream paragraph listed reports 24 to 28 as not filed, where 24 to 38 are.

**`docs/KNOWN-ISSUES.md` agrees with the open list about four entries whose rows closed**: it said each defect it keeps is a row of `docs/OPEN-ITEMS.md`, and four are not. Track 9's pregap (HW-6), the suite timeouts (US-4) and a derived contract's meaning (US-6) left that list on 2026-12-02, and `-H`'s 6.02 dB (US-3) on 2026-11-16, each closed as decided or as not reachable here with its behaviour unchanged. None is fixed and held by a test, which this file asks before an entry moves to `docs/history/`, so each stays, saying where and when its row closed, and the file's opening names the four. Nothing reopens.

**The cache probe's section no longer counts its agreeing runs** (`docs/KNOWN-ISSUES.md`): its heading said `.20`'s probe agreed with `cd-paranoia -A` eighteen times, 2026-10-06 to 2026-11-17, while its table holds twenty-five such rows through 2026-12-08. Dumbass sessions, ours, added seven rows under a section whose whole subject is a tally nobody recounts, and recounted nothing; it now says every filed probe since agrees, one table row each.

**Three rows of `docs/OPEN-ITEMS.md` put right** (the docs audit of 2026-12-09): the review paragraph said the audit of 2026-12-05 left US-60 to US-70 with only US-68 closed, while all but US-62 have closed; US-57 cited two source lines that had since moved 134 and 156 lines, now anchored at `c755dfe8`; and US-59 said Platterpus's in-app help still gives the Full acceptance run four to six hours, where their 0.7.134 says 16 to 25.

The contract and its JSON, for the re-read's and the accurate stream's lines, the `.toc` hint and the new flag; the man page, for the flag; the dependency map and SBOM, which find this fork's address in `meson.build`'s User-Agent; and the golden reference and the interrupted sample, which name the build, were **generated by `43349d5d`** and **committed in the commit carrying this sentence**.

**`--measure-accurate-stream` measures accurate stream on the drive** (Platterpus's ask P3, our US-73, closed as built; needs a drive, HW-30): `Accurate stream:` still prints what page 2Ah declares, and under this long-only flag, off by default, cyanrip also reads one 25-sector span of the longest audio track five times, each read starting a sector earlier and each after reading the 1200 sectors past the span, and compares each re-read with the first byte for byte at every shift up to 1176 samples. One header line, straight under `Accurate stream:`, `Accurate stream measured:`, says how many re-reads lined up, any shift in samples, any that matched at no shift or at more than one, and any faster than a seek, which came from the drive's cache and are not compared; or why nothing was measured. It has run on no drive. Its `docs/seam-commands.md` §1b row has `?` in Platterpus's cell, for them to state, as `.38`'s `--stop-disc-at-exit` had.

**A cover fetched from a URL given with `-C` no longer leaks that URL at exit**: `fetch_image()` put the URL the transfer ended at over the art's own without freeing it, upstream's line of 2020-11-01. The Sanitizer sweep found it when the User-Agent test became the suite's first rip to fetch a cover by URL, and `sc_cover_url_fetched` holds it. Upstream's `coverart.c` has the same line.

**A `.toc` opened from another folder says what to do next** (US-62, closed): it is still refused at exit 74, and after the refusal's cause cyanrip now prints `libcdio opens the files a .toc names relative to the current folder, not the .toc's own: change to <folder>, then run cyanrip again with -d <name>.`, only for a `.toc` outside the current folder and only with libcdio 2.4.0 or older, whose source has the bug.

**Every request to AccurateRip, AcoustID, the Cover Art Archive and MusicBrainz names this fork's repository in its User-Agent** (US-71, closed): `cyanrip/<version> ( https://github.com/rmccann-hub/cyanrip )`, one definition in `meson.build`, where upstream's address stood beside this fork's `+platterpus.N` version. The suite catches the Cover Art Archive's on the wire and AccurateRip's and MusicBrainz's as their libraries are given them; AcoustID's only in the source, since a submission needs libchromaprint, which no build here has (`UNPROBED`).

**A pregap the sub-channel search leaves one sector undecided is read again as raw P-W** (Platterpus's ask F2, our US-72, closed as built; held by `tests/subq.c` and `tests/logrender.c`; needs a drive, HW-31): the search reads formatted Q, READ CD selection `010b`, the drive's own rendering of the channel. Where it narrows the bounds to one sector without deciding it, `.38` reads that sector as raw P-W, `001b`, with the search's own retries, and the track block prints, below `Pregap search:`, `Pregap re-read: raw P-W of LSN N: R reads; C failed the CRC; E frames were another sector's;` and then `decided it`, `left it undecided` or `ended by a read the drive refused`. A pregap it decided reads `Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN N undecided, a raw P-W re-read decided it)`. `Pregap search:` and `Pregap searches:` read as before, so a track not ripped has no record of the re-read. On the reference disc's track 9 the BDR-209D's filed reads of 2026-11-09 predict `left it undecided`: its raw Q of LSN 145567 fails its CRC. Dumbass us closed US-12 on 2026-12-02 saying a second method on one drive "reads the same Q", with the two different frames that drive returned for LSN 145567 filed in the entry above it; `docs/KNOWN-ISSUES.md` now says what holds, that neither form gave that sector a frame of its own passing its CRC.

The golden reference and the interrupted sample, regenerated for round 45 lap 9's `Handshake:` line, were **generated by `2a940541`** and **committed in the commit carrying this sentence**.

**Our round 45 lap 9 is published, held for our owner's word** (`docs/handshake/round-45-lap-09.md`), since it proposes round 46's scope. It reads Platterpus's lap 8; gives `.38`'s three new drive commands their rows (S5); says our gate implements protocol 13 while theirs is at 12 (S6); sets out what their `main` at `3325c20e` still lacks for 0.7.135, the build it names as under test still `.37` and their R313 open (S7); finds sixteen of our round 43 answers still shown as open asks in their `docs/cyanrip-fork.md` §7, and a parity row that says our log names one pre-emphasis source (S9); and proposes that round 46 clear every known item needing both projects, with one way of keeping both lists (S10 to S12). Verdict `OPEN`: G1, G4 and G5 wait on 0.7.135 and the Full acceptance run.

The dependency map and SBOM, which now list the programs `tools/platterpus-gather.sh` runs and the gather and tool-help tests' calls, were **generated by `ccd1c96d`** and **committed in the commit carrying this sentence**.

**Our gate implements protocol 13** (Platterpus's round 45 lap 8 S2, our lap 5 S8): v13's `PROTOCOL.md` is byte-identical in both trees, read so with `tools/seam-sync-check.py --fetch` at their `3325c20e`, so `tools/release-gate.py` reads a lap declaring 13 and refuses 14, as `9171898b` did for 12. Round 45's laps, which declare 12, check byte for byte as before under every checker, and no generated file changes. `tests/release_gate.py` reads a round 46 lap declaring 13, `SEAM-RULES-VERSION` 11 and `OWNERSHIP-VERSION` 5 through the gate and `seam-check`, and refuses one declaring 14; six breaks each fail it. Neither side declares 13 until their gate implements it too: theirs is at 12.

**The gather script is in the dependency map, and a test runs it** (US-67, closed): `tools/gen-dependency-map.py` reads the commands of `tools/*.sh` by Bash's grammar, so the gather script's programs (`tar`, `sha256sum`, `xdg-open` and GNU `date` among them) are listed, and a construct it cannot read stops the generator; a test runs `tools/platterpus-gather.sh` on a home folder it builds, with a session for each bundle name, a Disc census and a stopped test, and checks the one send file, its `SHA256SUMS`, and a second run after the mark. Ten deliberate breaks of the script each fail it; it skips (exit 77) without Bash 4.4 and GNU tools, as on CI's macOS. The owner guide's `curl` is still not in the map.

**`tools/evidence.py file` refuses to run without `--push`, and two tools describe their arguments** (US-66, closed): an unpushed filing added manifest rows citing a commit that existed only in a deleted temporary clone, so `file` now says why in one `FAIL:` line, at exit 1, before anything is cloned or written; `evidence.py` and `tools/check-settled.py` describe every subcommand and option in `--help`, which prints and exits at once where `check-settled.py --help` ran every row for about a minute. Each fix's test fails with it reverted.

The dependency map and SBOM, which count the ingest test's run of `bash` on `tools/platterpus-gather.sh`, were **generated by `4de74071`** and **committed in the commit carrying this sentence**.

**The handshake README's filing procedure for a send file is one step now** (*What our owner sends*): it said to take the send file apart by hand, step by step, and cited a line of `tools/ingest-bundle.py` that US-60 changed. What is still done by hand, a rotated app log and splitting a send file that holds several tests, is named.

**`tools/ingest-bundle.py` no longer crashes on an archive with nothing to file**: the folder `--into` names was made only when a file was filed, so writing `SHA256SUMS` into it failed with exit 1. It is made before `SHA256SUMS` is written, and a test (which fails two checks without the fix) files an archive holding one unfileable member. Found by the helper session that wrote US-60's changes; older than them.

**`tools/ingest-bundle.py` files our owner's send file whole** (US-60, closed): it checks the send file's `SHA256SUMS` before filing any of it, opens each bundle inside (recognised by its contents, one level down, each checked against its own `MANIFEST.txt` and filed in a folder named after it), and files `.jsonl` files such as the drive-speed history. A test runs `tools/platterpus-gather.sh` itself and ingests what it packs; each part's test fails with that part reverted, and a plain bundle files exactly as before.

**The README no longer says `-X` leaves a skipped data track in the CUE sheet**: since `.36` the sheet leaves it out (`src/cue_writer.c:172-178`), and two README sentences still said it named a `.bin` that was never written. The option table gains `--stop-disc-at-exit`, `.38`'s, which it lacked though it follows the tip. Both found by the helper session that wrote US-69's changes.

**The Changelog and README now speak to users** (US-69, closed): each released section from `.23` to `.37` opens with a few lines on what a person running cyanrip would notice, each checked against that release's commit; the headings of `.32`, `.34`, `.35` and `.37` give the date each reached stable, from `docs/release-ledger.tsv`; the README's option table gives each letter's long name, from the built binary's `--help`; and its quick start says where a rip's files go, checked by ripping `tests/fixtures/cdda.nrg`.

**The handshake README's round table runs oldest first** (US-70, closed): rounds 5 to 45 in order, every row byte for byte as it was; it ran 5 to 28, then 37 to 44, then 36 down to 29.

**`docs/KNOWN-ISSUES.md` no longer keeps closed items under *Open*** (US-64, closed): the encoder failure counted twice, the six drive answers, the shared documents' three gaps and a superseded track's read time move word for word to `docs/history/KNOWN-ISSUES-2026-12-05.md`, whose header gives each one's fix, release and test, and says where R41-3, US-41, R41-5, US-5 and HW-18 left the open list. A pointer stays where each was.

**`docs/handshake/draft-shared-v13/` is removed**, as our lap 5 said it would be once both trees held v13: Platterpus's round 45 lap 8 S2 landed the three files in their tree at `254439e1`, byte for byte, and `tools/seam-sync-check.py --fetch` reads all four shared documents identical at their `3325c20e`. Its `CHANGES.md` stays in git history at `9b213734`. The terms test drops its hold on the folder.

**`.38`'s three new drive commands have rows in `docs/OPEN-ITEMS.md` now, a lap late** (HW-27 to HW-29): `--stop-disc-at-exit`'s START STOP UNIT, the temperature from LOG SENSE and the power state from GET EVENT STATUS NOTIFICATION. Dumbass us shipped `.38` with three new commands to the drive and filed a row for none of them, though `CLAUDE.md` says a change to drive I/O names its row; our lap 3 S28 named five rows that cover none of the three. Each now names round 45's Full acceptance run as the read that settles it. **Platterpus's 0.7.135 has a row too** (PP-17): round 45 has waited on it since lap 1, and our *Waiting on Platterpus* table sat empty. US-57, US-58, US-59 and HW-5 now give their next step as it stands after Platterpus's lap 8 and their `main` at `3325c20e`.

The dependency map and SBOM, which count `tests/terms_both_projects_use.py` among the tests that run `git`, were **generated by `96ad4025`** and **committed in the commit carrying this sentence**.

The golden reference and the interrupted sample, regenerated for round 45 lap 7's `Handshake:` line, were **generated by `76dbd59a`** and **committed in the commit carrying this sentence**.

**Our round 45 lap 7 is released, `OPEN`**, under our owner's standing word of 2026-11-03 for a lap that answers, files or announces and moves no pin (`docs/handshake/round-45-lap-07.md`); it is sent when the pull request carrying it merges. It answers Platterpus's lap 6, filed at `3664d8df`, which accepted v13 by hash and our lap 5's fix for `HANDSHAKE-TEST-PIN`, and put their manifest at six fields: G3 is met on both sides. It lands v13 in our tree, holds the terms both projects use with a test, says `HANDSHAKE-TEST-PIN: none` with `.38` the build under test, and tells Platterpus that their terms test reads a two-backtick code span's words as prose, which ours did too until its first run.

**v13 of the shared documents is landed in our tree**: `PROTOCOL.md` v13, `seam-rules.md` v11 and `OWNERSHIP.md` v5, byte for byte as `docs/handshake/draft-shared-v13/` holds them, now that Platterpus's round 45 lap 6 S5 accepted them by hash. They land in theirs when they file our lap 7. Round 45 closes under v12; v13 governs from round 46, and neither side declares 13 until both gates implement it.

**Our tree holds the terms both projects use** (`docs/TERMS.md`), Platterpus's list, and `tests/terms_both_projects_use.py` refuses each word it retires in our living documents, as their test does in theirs. Dumbass us accepted the list in our lap 1 and reworded one README row: the test's first run found 183 retired words in 29 files. 174 are reworded at the places the test's own matcher found them, the round summaries' and STATUS.md's among them, and nine by hand, four of which were a verb or another meaning ("a test pins it", "the default build" of a CI job), reworded so no reader trips on them. Records and the shared documents keep their words.

The golden reference and the interrupted sample, regenerated for round 45 lap 5's `Handshake:` line, were **generated by `9ac3d4a3`** and **committed in the commit carrying this sentence**.

**Our round 45 lap 5 is released, `OPEN`**, under our owner's standing word of 2026-11-03 for a lap that answers, files or announces and moves no pin (`docs/handshake/round-45-lap-05.md`); it is sent when the pull request carrying it merges. It answers Platterpus's lap 4, filed at `9426bc06`, which read every `.38` wording as intended; our lap 5 ran their own matcher on each to check. `seam-commands.md` with their cell for `--stop-disc-at-exit` is landed (`81f79d37`), so the four shared documents agree. Our evidence manifest gains HR-2.2's sixth field, `correcting_commit`, filled on the nine run READMEs corrected since filing (`f2cab437`), and US-45 closes with it. v13's text is drafted in `docs/handshake/draft-shared-v13/` (`9b213734`), the two renamings their lap 4 accepted, for both sides to accept by hash. The lap also finds that three texts read `HANDSHAKE-TEST-PIN` differently, and that one is ours: dumbass us called the build under test by the field v13 reserves for a trial build, in the round that proposed the split. It proposes the fix, and owns that our lap 1's adoption of their terms list never reached our own docs.

The golden reference and the interrupted sample, regenerated for round 45 lap 3's `Handshake:` line now that it is released, were **generated by `83650a9b`** and **committed in the commit carrying this sentence**.

The contract and its JSON, whose citations of `src/cyanrip_main.c` moved with LOG SENSE's wait for INQUIRY, and the dependency map and SBOM, which list libcdio's leak among the external bugs worked around here, were **generated by `9ee00c5b`** and **committed in the commit carrying this sentence**.

The golden reference and the interrupted sample, regenerated for round 45 lap 3's `Handshake:` line, were **generated by `61474a84`** and **committed in the commit carrying this sentence**.

**Our round 45 lap 3 is released, `OPEN`** (`docs/handshake/round-45-lap-03.md`), on our owner's word of 2026-12-08, *"release lap 3 and merge what is needed"*, which a lap naming a trial build needs; it is sent when the pull request carrying it merges. Platterpus's lap 2, released 2026-12-08, accepted our lap 1 whole and is filed at `47514d05`. Lap 3 gives `.38` built at `1a05e18` as the round's build under test (it replaces `0ecaaa2`, which our sanitizer job failed on libcdio's leak, before any lap sent it), every wording it adds or changes in full (the two `Tray lock:` forms, `Disc stop:`'s seven, the record's `/16` fields, the five refusals' next steps, the help lines), `seam-commands.md` at `.38`'s hash for them to land, and protocol 12 declared, both gates implementing it. It reads the 2026-12-08 run beside Platterpus's own reading, which agrees on X7 and whose fix it confirms at `platterpus@c0bb0909`, and adds the read-speed cap moving on reloads of one disc and the link reset on the run's only refused C2 read. It lists v13's changes, the terms Platterpus's round 44 lap 8 S16 asked for and `.38`'s `seam-commands.md`, for their lap 4 to accept. US-65 closes with it: `STATUS-OPEN track1-pregap-base` leaves `STATUS.md`.

The contract and its JSON, for `Disc stop:`'s place in a rip's closing block, and the golden reference, the interrupted sample and `seam-commands.md`'s measured block, which name the build, were **generated by `d9c16aaf`** and **committed in the commit carrying this sentence**.

The dependency map and SBOM, with `github.com` described for both of its addresses, were **generated by `08985399`** and **committed in the commit carrying this sentence**.

**The dependency map now reads an address anywhere in a string literal** (US-71): it had read only one that opened a literal, which missed `--help`'s new address and, since before this fork, the User-Agent sent to AccurateRip, AcoustID, the Cover Art Archive and MusicBrainz, which names upstream's repository beside this fork's version. What that header says is US-71's to decide in a round; `.38` does not change it.

The contract and its JSON, for `--help`'s one-line footer, and with them the golden reference, the interrupted sample and `seam-commands.md`'s measured block, which name the build, were regenerated, **generated by `cd40fe2c`** and **committed in the commit carrying this sentence**.

The derived files for `.38`, `PROVIDER-CONTRACT.md` and its JSON, the golden reference and the interrupted sample, the dependency map and SBOM, the man page and `seam-commands.md`'s measured block, were **generated by `d48eff66`** and **committed in the commit carrying this sentence**.

**No preload shim is built with ThreadSanitizer** (`tests/meson.build`): dumbass fork gave `tests/badsector.c` an `open()` for `.38`'s tray write open and compiled it with TSan like everything else, and TSan's own symbolizer, which runs to match a race against `tests/tsan.supp`, opens debug files through libc's `open()`, so it landed in the shim, whose instrumented exit waited on a lock the symbolizer held. CI's thread job hung `lock_tray` and `read_c2` past their 60 s on #178, each 2 to 4 s before `.38`; here, 5 of 16 runs of the two under load hung, and with the shims built with `-fno-sanitize=thread`, 32 of 32 returned. cyanrip itself is built as before, and so is every shim in the other builds. `linux (released)` failed on the same push only because its package install timed out.

**LOG SENSE goes only to a device that answered INQUIRY**: dumbass fork built `.38` to ask LOG SENSE of whatever `-d` named, `/dev/null` included, and libcdio's Linux driver `strdup()`s a name for every failed command it has no name for and never frees it, so the sanitizer job's black-box sweep of `-d /dev/null -I` and `-d /dev/zero -I` failed on 26 bytes leaked in 2 allocations (`docs/KNOWN-ISSUES.md`, *Known external bugs*). The vendor query already waited for INQUIRY's answer; LOG SENSE now does too, and where it is not asked `log_pages_supported` and `temperature` are null at open and at exit. `tests/imagecap.c` can now answer INQUIRY for an image taken as a drive and list each command sent, and `sc_drive_state_at_exit` holds both sides from that list: LOG SENSE four times where INQUIRY answers and never where it does not. Reverting the gate fails that scenario and brings the leak back on both paths; a gate that never asks fails it too. A drive that answers INQUIRY, as the rig's did in all 189 records of the 2026-12-08 Full acceptance run (`docs/rig-2026-12-08-a815ed3/`), is asked as before; whether it answers LOG SENSE, or refuses it and still loses 13 bytes a refusal to libcdio, is for the Full acceptance run of `.38`'s records (HW-12).

**`+platterpus.38` is built: every row our round 45 lap 1 gives for it, in one build**, each accepted in Platterpus's lap 2 (S6, S9, S11, S12, S15 to S17). It is not published: our lap 3 gives every new wording in full and names its commit as the round's build under test, and it is published on beta after Platterpus's 0.7.135 reads each in both forms (our lap 1 S4, their lap 2 S2).

- **What a reader of the log or the record meets**, each in its entry below:
  - the record's `cyanrip-diagnostics/16`: the ATIP, the drive's temperature and power state at open and exit, page 2Ah and GET PERFORMANCE at exit, a time on each failed, C2 and refused C2 read, and the first audio read;
  - `Tray lock:`'s new reason when the drive will not open for writing;
  - `--stop-disc-at-exit` and its `Disc stop:` line;
  - the next step after five refusals, `--lock-tray`'s and the closing `--help` lines, and the man page's two new sections.
- **What needs a drive**: the write open under `--lock-tray` (HW-26), the ATIP, temperature and power state (HW-5, HW-12), the stop (their R1 and our T3), and the read times against the kernel's lines (HW-24).

**`--lock-tray` opens a Linux drive for writing** (HW-26; our round 45 lap 1 S6 to S9). Linux passes PREVENT ALLOW MEDIUM REMOVAL from an unprivileged process only on a write open, and libcdio opened read-only, so on the rig every rip printed `not held`. When the write open fails, the drive opens read-only as before, nothing is sent, and `Tray lock:` says `not held: opening the drive for writing failed (<reason>), so the lock was not sent`. Audio is read the same way in either mode.

**The record is `cyanrip-diagnostics/16`** (our lap 1 S11, S13 and S17). `drive_declared` gains `atip`, `log_pages_supported`, `temperature`, `power_state` and `declared_at_exit`; each `failed_reads` and `c2_reads` entry gains `ms_since_open` and `utc`; `c2_refusals` lists each refused C2 read with its position and time; and the record names `drive_opened_at` and `first_cdda_read`. The 2026-12-08 run could tie its link reset to the one refused C2 read only by the window; these times settle that.

**`--stop-disc-at-exit`** (Platterpus's lap 2 S11): START STOP UNIT with Immed set and Start and LoEj clear, sent as cyanrip exits, after the declarations at exit; `Disc stop:` says it was accepted, refused, or not sent to an image or after a signal. Our first command that changes the drive's state, sent only on the flag.

**Five refusals say what to do next** (US-62): `-T`'s and `-p`'s list their values and end `See cyanrip --help.`; `Unable to open device!`, `Unable to init paranoia!` and `Invalid number of tracks:` keep their line and print the step on the next.

**`--lock-tray`'s help says it asks** (US-61), `--help`'s last line and the man page give the repository's address, and the man page gains EXIT STATUS and ENVIRONMENT, derived from the source (US-63).

**Filed: Platterpus 0.7.134's Full acceptance run of `.37`, 2026-12-08, which ended early on their script** (`docs/rig-2026-12-08-a815ed3/`, evidence `4b07945f`). Dumbass Platterpus's section X7 started a rip of tracks 1 to 3, waited 60 s and read its accuracy with no `wait-for-rip` between (`platterpus@4faaa0e1:src/platterpus/rig_scripts/fullacceptance.txt:2657-2668`), so the rip held the drive while every later `cyanrip` step and the swap to the damaged disc were refused, and Z4 aborted the run at 10:33:10Z: pass 858, fail 17, error 6, blocked 334. The damaged disc's Read-speed cap test, carried from round 44, did not run again. The rips that ran read cleanly: all 40 logs end `Ripping errors: 0` and verify. Three findings: the read-speed cap moved within a run for the first time on file, 14x, then 40x, then 14x across three tray cycles of the reference disc, which falsifies HW-12's *"within a run they never change"*; the kernel reset the SATA link once, on a C2 read at LBA 31396 in track 3, inside the run's only rip with a refused C2 read, 25 sectors before 2026-12-05's two (HW-24, HW-1); and the bundle carries 56 of its 176 rips' logs (US-58). Track 5 never read `C96464AB` in 135 reads, and track 3 read `59D352DD` in 18 of 34 (HW-25); `--lock-tray` held in no rip (HW-26). The cache table gains its forty-second row, and HW-1, HW-12, HW-24, HW-25, HW-26 and US-58 record the run.

The golden reference and the interrupted sample, regenerated for round 45 lap 1's `Handshake:` line, were **generated by `aebaeacc`** and **committed in the commit carrying this sentence**.

**Our round 45 lap 1 is sent, `OPEN`**, released in its pull request on our owner's word of 2026-12-07, *"Release when ready (Recommended)"* (`docs/handshake/round-45-lap-01.md`). Under our owner's override of R8 point 3, *"Yes, close on .38 (Recommended)"*, round 45 builds `.38` and Platterpus's release after 0.7.133 and closes on one Full acceptance run of that pair. It carries the round at once: a tray lock that holds, opening the drive for writing under `--lock-tray` because Linux lets an unprivileged process send PREVENT ALLOW MEDIUM REMOVAL only on a write open, read from the kernel's and libcdio's sources; the ATIP, the drive's temperature, power state and declarations at exit, and the time to the first read, in the record; a time on each failed and C2 read, so the SATA link resets of 2026-12-05 can be laid against the reads; one name per thing; and the Full acceptance run's nine remaining additions.

**Our gate implements protocol 12**, now that v12's `PROTOCOL.md` is byte-identical in both trees, read so with `tools/seam-sync-check.py --fetch` at Platterpus's `36bd8659` on 2026-12-07, as v12's §20 allows. v12's close rule is keyed on a lap that declares 12, so every lap declaring 11 or less is judged as before, and no lap declares 12 until both sides have said in a lap that their gate implements it: our round 45 opening lap says ours does. `tests/release_gate.py` pins 12; revert-proved, since at 11 it refuses a lap declaring 12.

The golden reference and the interrupted sample, regenerated for the `Handshake:` line round 44's close changes to `closed`, were **generated by `3eedb381`** and **committed in the commit carrying this sentence**.

**Round 44 is closed, `GO`/`GO`, and `.37` is on the stable channel.** Platterpus's lap 10, released 2026-12-07, is filed byte for byte from their `main` at `36bd8659` (21,388 bytes, sha256 `079bf16f…`); our gate reads round 44 closed, approving `.37` at `a815ed3`. On our owner's word of 2026-12-07, *"Yes, move stable to .37 (Recommended)"*, relayed in that lap's S11, the ledger gains row 53 and `release-manifest.json` is regenerated from it: stable is `.37`, and beta's `round_closed` is true. `docs/handshake/README.md` now says how a release moves to stable, which closes US-68. HW-24 records the two SATA link resets their lap files from our owner's run of 2026-12-05, each during a `--read-c2` read at one LBA.

The golden reference and the interrupted sample, regenerated for lap 9's `Handshake:` line, were **generated by `f5a912fa`** and **committed in the commit carrying this sentence**.

**Our round 44 lap 9 is sent, `GO`**, released in its pull request on our owner's word of 2026-12-05, *"Release when ready (Recommended)"* (`docs/handshake/round-44-lap-09.md`). It reads the Read-speed cap test and the restart censuses, records our owner's word carrying the damaged disc's Read-speed cap and `drivespeed.txt` to round 45's Full acceptance run, answers Platterpus's lap 8 S19 and S22, meets our lap 1's S37, and previews round 45's releases on both sides: `.38` here and theirs with the new Full acceptance run. Every evidence file it cites is cited by its full commit. Round 44 closes on their lap 10's `GO`, approving `.37`.

**Round 44's last two runs are carried to round 45**, on our owner's word of 2026-12-05, *"Carry both to round 45 (Recommended)"*: Read-speed cap on the damaged disc and Drive speed, which Platterpus's new Full acceptance run runs both of. HW-1, HW-3, HW-8, HW-9, HW-22 and US-14 say so. **HW-20 closes** as its row said it would, with no `-I` read silent in the round's rFull acceptance run: the census's 6, the Read-speed cap test's 10 and the restart censuses' 3 all answered. It comes back if a solo read is silent again.

**Every documentation and usability gap left open is a row of `docs/OPEN-ITEMS.md`**, on our owner's word of 2026-12-05: *"get this done and on a list to keep updated"*. An audit that day read the README, `--help`, the man page, the owner's guide, the procedures and the indexes. What needed no code and no round is fixed in this pull request; US-60 to US-70 are the rest: the ingest and a send file, `--lock-tray`'s `--help` line, refusals with no next step, the man page's missing sections, closed items in `KNOWN-ISSUES.md`, a `STATUS-OPEN` line with no row, two tools that surprise their user, the gather script's checks, moving a release to stable, notes for users, and the round table's order. The list's preamble makes such gaps rows from now on, read at each full review.

**Stale status and indexes corrected, from the docs audit of 2026-12-05.** `STATUS.md`, which Platterpus reads, still said round 42 ran under v10, that our gate implements 10, that their newest release was 0.7.130 and their newest lap round 42's lap 6, and that UP-5 to UP-7 were not drafted; each paragraph is rewritten to now. `docs/upstream/README.md` now counts reports 24 to 38 as waiting and says `.36` fixed the fork's share of reports 33 and 34. `docs/handshake/draft-shared-v12/` leaves, byte-identical to the `PROTOCOL.md` in force, as `docs/README.md`'s rule for a landed draft says; our round 44 lap 3 cites it by commit, so the citation still resolves.

**The README is brought up to date, from the docs audit of 2026-12-05.** `--read-c2` no longer says it is untested on a drive, and `--lock-tray` says it has not held on the one drive tested (HW-26), where it said nothing was known. The CLI table says it follows `platterpus-fork`'s tip and marks the `.37` options; `-d` says it takes a disc image and that a `.toc` is ripped from its own folder; `-J` says it writes the CUE sheet into the output folder. New: a development build's `NOT a released build` and how a release is built, the two channels, an exit-code table, and links to the documentation. The cache-probe paragraph's frozen count (*"seventeen to 2026-11-14"*) gives way to the cache table, which keeps counting.

**`docs/handshake/README.md` says how to file what our owner sends**: a send file from the gather script taken apart, each test's bundle ingested on its own, census sessions without a bundle packed and ingested with no sender's hash, and the app's log and history filed as `owner-sent/`, the history renamed `.jsonl.txt`. The docs audit found the procedure covered only a single bundle, so each session rebuilt the rest from earlier READMEs.

**The gather script takes any bundle name, and the owner's guide checks what it installs.** Our docs audit of 2026-12-05 found the script matched only `platterpusbundle*.tar.gz`, and reported that the Full acceptance run's bundle of 2026-12-04 had arrived as `platterpus-bundle-20261204T001918Z.tar.gz`. It had not: dumbass us wrote that name into the run's filed README, the audit trusted it, and this entry repeated it as fact before anyone looked at the upload, which is `platterpusbundle20261204t001918z.tar.gz`, as Platterpus names every bundle. That README is corrected, dated, and the script's comment no longer repeats the claim. The script still takes any `*bundle*.tar.gz` in any case and says, for each session, what it took, so a renamed bundle is not dropped. The guide checks the download by its sha256, cites Platterpus 0.7.133's source for every path and menu it names, and adds a build check, what to write beside an upload, and the read-only commands a session may ask for. `tests/owner_guide.py` fails when the script changes without the guide's hash; revert-proved by one added line.

**Platterpus's round 44 lap 8 S19 is answered from a filed record**: our record's `mode_sense_all_pages` keeps each MODE SENSE (10) reply from its first byte, 8-byte header included, as the restart census's first record shows (`00B2…`, then page `01h`). Our lap 9 says so; US-57 records it.

**`docs/OWNER-GUIDE.md` and `tools/platterpus-gather.sh`**: the standing steps for our owner to run a test on the rig and send the results, as one file. The script copies each test session since the last gather (its bundle, or its text files when a census makes none), any rip bundles, the app log and the drive-speed history into `~/platterpus-send/send-<time>.tar.gz`, and moves nothing, so the history keeps building. Tried here on a home folder built from the restart censuses: all 12 of their files, the log and the history went in, and no audio or picture. `docs/README.md` now lists the guide and both requests to Platterpus's runs.

**What round 45's Full acceptance run should test, asked of Platterpus** (`docs/handshake/full-run-round-45.md`), on our owner's word of 2026-12-05: *"make the full acceptance run test for everything it can"*. Platterpus's new Full acceptance run, on their `main` after 0.7.133, already folds in the read-speed cap, damaged disc, drive speed, census and heat steps of round 44. The document names the twelve steps a script could still add, what waits on `.38`, and what no run can do, with why and who does it. US-59 tracks it.

**Our lap checker refuses an evidence citation by a short commit, from round 45** (Platterpus's round 44 lap 8 S22): a file only the evidence branch holds is fetched by its full commit, so a reader without our manifest cannot fetch it by 8 characters. Dumbass us let `tools/lap-statements.py` finish a short one from our own manifest row, so our lap 7's six passed here and failed there. The refusal names the full commit; earlier rounds stay as sent; an ordinary artifact may still be cited short. Revert-proved: without the check, the refusal test fails.

**`docs/OPEN-ITEMS.md` is reviewed whole**, on our owner's word of 2026-12-05 to resolve as much as we can. US-45 still named the C50 and C51 claims as left, though they landed with v12's table (`5fe8b803`); corrected. US-58 opens for our owner's word of the same day, *"make it so everything, all logs and files are all in the same locatoin to get here"*: our owner packs each test with one script until Platterpus's app makes one bundle per test that carries everything, which is theirs to build and which we ask in round 45.

**`CLAUDE.md` records our owner's rule of 2026-12-05 for laps**: *"every lap should either focus on a a ton a problem or 1 or more major issues"*, so each lap carries many problems or at least one major issue. The file stays at its 300-line cap: the build's first two commands share a line, and the blank line after the *Rounds* section's opening sentence goes.

**Our owner's restart censuses are filed**: three Disc censuses on the reference disc, 2026-12-05 from 16:10:14Z, after a suspend, a reboot and a power-off, with `.37` through 0.7.133. It is `docs/rig-2026-12-05b-census-restarts/`, one commit on our evidence branch, `414197f1`, with the app log and drive-speed history our owner sent beside it.

- **The cap stayed at 14x through all three (HW-12).** With the Read-speed cap test before them, 13 probes over an hour read 14x, so a reset alone does not restore 40x here. The boot IDs show the reboot and the power-off, and no reboot before the suspend.
- **Every `-I` read answered,** in 15 to 16 s (HW-20), and the SATA link and Pioneer's settings never changed (HW-24).
- **The drive-speed history began afresh twice** between tests, outside the app, which cost the first census its comparison; the README makes it from the two filed histories.

**Round 44's Read-speed cap test is filed**: our owner's run of Platterpus's `drivecap.txt` with `.37` through 0.7.133, on the reference disc, 2026-12-05 from 15:36:38Z. It is `docs/rig-2026-12-05-drivecap/`, one commit on our evidence branch, `631ede1b`, with the app log and drive-speed history our owner sent beside the bundle.

- **The cap held 14x through every step:** idle time, `cd-paranoia -A`, tracks 3 and 5 alone, a stopped rip, and three reloads of the disc. The same disc drew 40x at the census's reload the evening before, on the same boot (HW-12).
- **The first C2 pointers read on this drive (HW-1):** track 3 recorded 42 flagged bytes in 7 reads, and track 5 12 in 4. No read was dropped or refused.
- **The lock was refused again (HW-26),** and section F's stop reached cyanrip as a SIGTERM, by the app's design, not a SIGKILL.
- **PP-13 closes:** the console-close rip's log was signed about 2 s after the close, inside the 8 s asked.
- **`ok: False`, by design:** the stopped rip and the three steps after the close are the four that did not pass.

**`CLAUDE.md` records our owner's rule of 2026-12-05**: *"step by step directions should be default on any requests"*, so anything asked of the owner comes as numbered steps. The file stays at its 300-line cap: one paragraph's last line is joined to the line before it.

**Platterpus's round 44 lap 8 is filed**, released by their operator, byte for byte from their `main` at `c051cb1b` (22,020 bytes, sha256 `af6f8e36…`). Our intake passes it once their evidence branch is fetched, and the lap checker reads it well formed, with two relayed facts and one run it cannot re-run.

- **Their `seam-commands.md` cells, landed byte for byte** (`10fad76d…`). Every change is in their cells or their own prose, and all four shared documents are now byte-identical in both trees, v12 included.
- **Our owner's words, relayed in their S6 and S12:** HW-26 is carried to round 45, which meets G5 for it, and the three drive runs run now. The round waits on those runs (G4).
- **Closed:** US-10, with §4 NEED 1 and §5 WANT 1 marked answered in both trees, and US-56, their lap 6 S6 and S7, done. US-45 records v12 in both trees, and that our manifest stays five fields until their readers read six (their S14).
- **Their six asks for round 45** are US-57. One is a fair correction: our lap 7 cited evidence-branch files by 8-character commits, which a fresh clone fetches only by the full one, and dumbass us let our own checker pass them. Our lap 9 cites by full commit.

**Our round 44 lap 7 is sent**, released in this pull request on our owner's word of 2026-12-04, *"when done, and no questions, and ready, release lap 7"*, after they chose that day to release it `OPEN`. It is `OPEN`, as our lap 5's S13 pre-commit allows, since two of S37's goals are unmet:

- **G4:** Platterpus's Read-speed cap tests, the damaged disc's and `drivespeed.txt` are not yet run.
- **G5:** HW-26's fix, opening the drive for writing under `--lock-tray`, needs a build after `.37`, and whether it is carried out of round 44 is our owner's word.

It reads the Full acceptance run and the census (S6 to S11), accepts their lap 6 S6 and does S7, and lands v12's `PROTOCOL.md` in our tree. The run shows no defect in `.37` that makes the pin unsafe. Our lap checker reads it well formed, and its one measured command re-runs and matches.

The golden reference and the interrupted sample, regenerated for lap 7's `Handshake:` line, were **generated by `b2a9cf9a`** and **committed in the commit carrying this sentence**.

**`src/cyanrip_main.c`'s comment on `Pregap sample peak:` says HW-21 closed with the census** (`3abcc7ca`); a comment only. `PROVIDER-CONTRACT.md` follows it: its build line, its source anchor and the line numbers after `cyanrip_main.c:2474`, one line on; `PROVIDER-CONTRACT.json`'s `commit` too. Both were **generated by `3abcc7ca`** and **committed in the commit carrying this sentence**.

**Round 44's Disc census is filed**: our owner's six discs, each read once by `.37` with `-I` through Platterpus 0.7.133, 2026-12-04 from 19:53:37Z. It is `docs/rig-2026-12-04b-census/`, 26 files in one commit on our evidence branch, `af171c0a`. The archive carries no sender's hashes; `tools/redact.py` replaced the home-folder paths in every transcript and report.

- **A recordable disc, for the first time (HW-5):** a CD-R our owner burned prints `Recordable:     yes, CD-R (drive's current profile)`. No log filed before printed `yes`.
- **And a question for `Recordable:`:** a small band's own release, which our owner believes was burned, prints `no, CD-ROM (drive's current profile)`. Yet the drive's performance descriptor runs to LBA 359845, about 80 minutes, as the CD-R's does, where every pressed disc's ends just before its lead-out. If it is a CD-R, `Recordable:`'s `no` is wrong on it. Its ATIP, read on the rig, settles it.
- **The drive's read-speed cap moved between discs, minutes apart:** 40x on five, 14x on one read between two at 40x, and the reference disc at 40x after 14x all through the Full acceptance run. This corrects HW-12's *"moves between sessions, not discs"*.
- **Seven rows close as not testable here**, since none of our owner's discs has the feature, each reason from this run (our lap 1 S33; their lap 6 S12): HW-4, CD-TEXT; HW-7 and HW-23, pre-emphasis (all 91 tracks read the bare `none detected`); HW-11 and HW-21, a span before track 1 (all six start at LSN 0); HW-15, a data track, an Enhanced CD or a non-ISO ISRC; HW-19, an MCN. Our owner may find more discs, and a row comes back with one. HW-5's two-search clause and a drive without accurate stream close as not reachable here.
- **What named the closed rows** now says they closed: two docstrings in `tests/rip_images.py`, the contract generator's CD-TEXT note, and `STATUS-OPEN track1-pregap-base`, which waited on HW-11. One comment in `src/cyanrip_main.c` (`:2474`) still names HW-21. It changes with lap 7's pull request, which already changes `src/` comments and regenerates the contract.
- **The census's app log and drive-speed history**, sent by our owner after it, are `docs/rig-2026-12-04c-census-applog/`, 5 files at `5ba97d75`, the history filed as `drive-speed-history.jsonl.txt` since the filing tool files text by suffix. They show every disc but the first freshly loaded before its probe, the 14x disc as medium 3 of a set whose media 1 and 4 drew 40x, and the drive's SATA link at 1.5 Gbps, UDMA/5, with no step-down, at all six probes (HW-12, HW-24).
- **`tests/burn_means_writing.py` now reads a filed run README as a record** while its bytes are the ones its manifest row pins, as it already read laps of the other side and `docs/history/`. The census README quotes our owner on two discs they believe were burned, which is writing and correct, but its lines name no `CD-R`, so the check refused them, and filed bytes cannot be reworded in the pull request that adds their row. A README corrected in this tree no longer matches its row and is read again. Revert-proved both ways: without the rule, and with the README's bytes changed, its two lines fail.

`PROVIDER-CONTRACT.md`, regenerated for its CD-TEXT note and its build line, was **generated by `2d6f9e12`** and **committed in the commit carrying this sentence**.

**Round 44's Full acceptance run is filed**: our owner's run of `.37` beside `.35`, through Platterpus 0.7.133, on the reference disc, 2026-12-04 from 00:19:18Z, uploaded the same day. It is `docs/rig-2026-12-04-a815ed3/`, 281 files in one commit on our evidence branch, `c5b374e5`.

- **It passed:** pass 672, fail 0, unreachable 1, the offset refusal this drive cannot reach. All 36 rip logs end `Ripping errors: 0` and verify with `-Y`. So do the 104 logs in Platterpus's six chase files, split at their banners, and a tampered copy fails.
- **`--lock-tray` held in no rip, the run's one finding against `.37`:** all 132 `.37` rips run with it print `Tray lock:      not held: libcdio returned "driver operation not permitted", with no sense data`, and went on, as `.37` does when a lock is refused. What fits, read from libcdio 2.2.0 and Linux v6.12 and not shown on the rig: libcdio opens the drive read-only, and Linux refuses PREVENT ALLOW MEDIUM REMOVAL on a read-only open from a process without `CAP_SYS_RAWIO`. Dumbass us sent a lock through a read-only open, and the shim passed it, because a shim knows no kernel. HW-26 now says so, and that on this rig `drivecap.txt` F and G, and the run additions' L1 to L5, would test a refusal.
- **The drive held 14x all run** (HW-12): track 5 read `C96464AB` in 0 of 136 reads and track 3 `59D352DD` in 15 of 56, as earlier 14x runs read (HW-25).
- **Both `expect-ctdb whole` steps passed**, where both failed on 2026-12-01: 0.7.133 grades the kept files after its CTDB repair, and reports the read before it beside them. The reads did not change.
- **Records:** the cache table's forty-first row and its tallies; HW-12, HW-19, HW-24, HW-25 and HW-26 in `docs/OPEN-ITEMS.md`; and `STATUS.md`. HW-26's row had a fourth cell in a three-column table, now part of its state. `KNOWN-ISSUES.md`'s track 9 entry pointed at HW-6, which left the list on 2026-12-02 as not reachable with one drive. It now says so, with this run's 133 logs undecided and 7 at 95.
- **Not in this bundle:** the census, the Read-speed cap tests and `drivespeed.txt`, which G4 also names.

**What round 44's run does not yet test, asked of Platterpus** (`docs/handshake/run-additions-round-44.md`), on our owner's word of 2026-12-04, *"you might as well make it count"*. The rig's scripts are theirs, so it names the gaps and how each would read, for them to build in. The step that matters most is **heat**: the drive's read-speed cap fell after a 3.5-hour read and rose across two sleeps, which fits heat as well as our lap 1 S15's errors-and-resets reading, and nothing in the run tells them apart; so a cold read before anything else that day, an hour of error-free reads, and an hour's cool-down with the PC awake. The rest: the tray lock held and released on every exit, with how to free a lock a SIGKILL left; a stop in each phase of a rip; C2 pointers on the damaged disc, where they mean something; `-S 1` and `-S 40`; a second program on the drive; the stall watchdog on a bad spot; the overwrite refusal on the rig; and, by hand and only if our owner wants it, the drive lost mid-read. Nothing is written to a disc or a drive. It changes no close condition of round 44.

**`PROVIDER-CONTRACT.json` regenerated for S7's rows**: `--reread-time-limit`, `--overwrite-existing` and `--lock-tray` now give `path` `rip`, read from `seam-commands.md` §1, and the commit it names; nothing else changes. It was **generated by `048fa76b`** and **committed in the commit carrying this sentence**.

**`PROVIDER-CONTRACT.md` regenerated for the comments' change**: the build and the source anchor, which hashes every byte of `src/*.c`; no row changes. It was **generated by `048fa76b`** and **committed in the commit carrying this sentence**.

**Three comments in `src/cyanrip_log.c` name `.37`'s wordings**: the tally counts per-track `AccurateRip:` lines, and a one-frame match counts where `AccurateRip 450:` says `matches AccurateRip`; the third, on the logs filed before `.37`, keeps their label, `Accurip 450:`. Our review of 2026-12-03 found them, and they wait no longer, since the contract is regenerated in this pull request anyway. No line changes number, and nothing the program prints changes.

**`seam-commands.md` for Platterpus's round 44 lap 6 S7**, the text our lap 7 sends by its hash: `--reread-time-limit`, `--overwrite-existing` and `--lock-tray`, which they send on app rips, move from §1b to §1, the rip path's table, with their cells open for them to fill; and §4 NEED 1 and §5 WANT 1, both answered by `PROVIDER-CONTRACT.json` from `.37`, are marked so, kept as the record of the ask, in the document's own form. §1's opening counts are their prose, left for their fill. `PROVIDER-CONTRACT.json`'s `path` reads these tables, so it is regenerated after.

**v12's `PROTOCOL.md` in our tree**, byte for byte the text our round 44 lap 3 sent and Platterpus's lap 4 accepted by its hash (`091e3863…`), in the pull request that sends our lap 7, as their lap 6 S9 lands it in theirs in the commit that files that lap. Round 44 closes under v11; neither gate implements 12 until the text is byte-identical in both trees. `tests/release_gate.py` now claims C50 and C51, which v12's table defers until both gates implement 12, and `docs/KNOWN-ISSUES.md` notes that v12 settles its shared-document rows 13 to 15.

**Checked while round 44 waits on its run**, on our owner's word of 2026-12-04, *"while waiting, is there anything you can organize, audit, check, correct, put in priority, or fix, before the next lap"*:

- **Two `STATUS-OPEN` lines were stale:** the hardware line named HW-1 to HW-25, and HW-26 exists; the upstream line named UP-5 to UP-7, rows that joined OW-8 as items 36 to 38 on 2026-12-02 (`ed420a9`). Both now say what the list holds.
- **OW-8 is ready for our owner to file:** `.37`, which it waited for, was released on 2026-12-03, and upstream's `master` is still `648b1dd`, the commit each item was run on. Whether the maintainer has replied on the issue was not read: this session's token cannot reach upstream's issues.
- **OW-9's cloud half is checked:** in a container the setup script built, `redact.local_names()` finds one name. The rip PC's file is our owner's.
- **Filing 0.7.133's run should not trip on its format:** every field and file name `tools/ingest-bundle.py` reads from a bundle is still in Platterpus's source at `ca257675`, at least as often as at 0.7.132, whose run we filed.
- **Lap 7's work that needs no run, dry-run in a scratch worktree** never pushed (US-56): v12 landed, C50 and C51 claimed, S7's three rows moved, and the contract regenerated; the full suite passes.
- **This container started shallow and without the build packages:** the gate could not read old release commits until the clone was unshallowed (evidence branch still excluded), and `meson` and the `-dev` libraries were installed from CLAUDE.md's list.

**Platterpus's round 44 lap 6 is filed**, released by their operator, byte for byte from their `main` at `04666caa` (16,015 bytes, sha256 `b3c432e1…`). Our intake passes every check: the seam check, our lap checker (28 statements, well formed), all four shared documents byte-identical in both trees, and every lap of the round byte-identical across them. It names their 0.7.133, tagged `v0.7.133` at `ca257675`, which reads every line `.37` rewords in both forms (S2, S3); their changelog for it lists R44, R131, R137, R151 with R163, R152, R202 and R250, so PP-4, PP-5, PP-6, PP-8, PP-9, PP-10 and R43-3 leave our list, and round 43's section with them.

- **Its S6 is right, and dumbass us earned it:** our lap 5 went out with `HANDSHAKE-INBOUND-OBSERVED` lost. Its value was a placeholder, `OBSERVED`, filled by a plain text replace that matched the field name too, so the header line reads `HANDSHAKE-INBOUND-none beyond lap 4. …`. Their gate refuses the lap on C47, and so does ours. Our suite passed it, because `tests/handshake_wire.py` checked every lap's v2 wire fields and none of its v4 ones. It now checks both, pins lap 5 by its sha256, as a sent lap is never edited, and pins four laps of round 14 that the new check found missing addressing fields, unrecorded since August. Revert-proved: unpinned, lap 5 fails it. Lap 7 carries the field (US-56).
- **Its S7**, three `seam-commands.md` rows they send on app rips but §1b lists as not sent, goes in lap 7's text (US-56). Its S8 takes US-10's NEED 1 as theirs to close. Its S16's ask is met: US-14's per-read latency is declined with its reason.

**What v12 asks of our tools, built ahead of its landing and inert until then**, on our owner's word of 2026-12-03 (*"Build it now"*), since our review found nothing tracked it (US-45):

- **§5b step 5, C50 and C51** (`tools/release-gate.py`): when a close would proceed, the peer lap's own transcription of our verdict must agree with the lap of ours its source names, or the gate refuses, naming both values and both files; a source naming no lap of ours it can place is said to be unchecked. Keyed on a lap declaring 12, which the gate refuses while it implements 11, so its output on our record is byte-identical. The test claims no row until v12's table is in this tree.
- **HR-2.2, the sixth manifest column** (`tools/evidence.py`): both shapes read, the shape kept when written, and on a six-field manifest clause d's check of every row this checkout holds and clause b's fill-or-replace, never empty. Our manifest stays five fields until both sides have said their readers take both (clause f); then one commit fills it on our eight corrected run READMEs.
- Each rule was revert-proved: step 5 skipped and its comparison removed; the row check skipped, the never-emptied rule removed, and six-field rules applied to five fields.

**Our review of ourselves and round 44's laps, after `.37` and lap 5**, on our owner's word of 2026-12-03, *"Each repo should do a quick review of themselves and the laps / rounds and mAke sure nothing was missed"*. Every ASK and WILL of round 44's five laps was read against the tree: every row our lap 3 gives (S12 to S35) is in `.37`, all 58 `subprocess.run()` calls in `tools/` pass a timeout (US-52, by Python's parser), and R43-7's four documents are under `docs/history/`. What it found:

- **Closed with `.37`'s release:** US-1, whose known issue moves word for word to `docs/history/KNOWN-ISSUES-2026-12-03.md` as its own text said it would, and US-32, every UX wording built or decided. R43-9 closes too: Platterpus archived their copy at `platterpus@8ea22376:docs/archive/`, byte-identical to ours (sha256 `ee5134f7…`).
- **Missed, dumbass us:** `.37`'s `seam-commands.md`, sent by its hash in lap 5, still lists §4 NEED 1 and §5 WANT 1 as open, though `PROVIDER-CONTRACT.json` answers both (US-10). Our next lap sends them marked answered, to land with v12.
- **Missed, and nothing tracked it:** v12 asks our tools for §5b step 5's C50 and C51 and HR-2.2's `correcting_commit` column with its row check, and none is built. US-45 now names it, for this round, before v12 lands.
- **Stale words:** the README's `Accurip 450` is `AccurateRip 450`, as `.37` prints it. Three comment lines in `src/cyanrip_log.c` (`:1658`, `:1662`, `:1675`) still name `Accurip` lines; they change with the next change to `src/`, since the contract's source anchor hashes every byte of it.
- **Rows moved on:** R43-3 waits on their release for `.37` (their lap 2 S24, R202), and US-14 on the round's Full acceptance run for a drive's own sense, its latency not built and not proposed (lap 5 S9).

**Our round 44 lap 5 is sent**, released in #163 on our owner's word of 2026-12-02, *"when done, finish up anything else needed for release. then release both the new version, then the next lap"*. It names `.37`, published on beta at `a815ed3` from `9b99446` (#162), and asks Platterpus for their release that reads it; our owner's Full acceptance run of that pair then closes the round.

- **What `.37` carries** is derived, not described (lap 3's S37): `tools/contract-delta.py ed95bf2 a815ed3d` finds P1, P2, P3, P4, P5, P5a, P7 and P8 changed and P6 identical, with each section's rows counted, P7's only by source line.
- **The forms lap 3 did not give**: five `Tray lock:` forms and the failed release's line, the overwrite refusal's three stages, five argument forms, and `--read-c2`'s refusal, `flagged_total` and `null`s.
- **S16 amended**: `failed_reads` carries no `cdb`, since libcdio never hands back the command it built, and sense is asked on Linux only.
- **`seam-commands.md`'s `.37` text** goes by its hash, `5c4978dc…`, for Platterpus to land; v12's `PROTOCOL.md` lands in both trees before the close.

The golden reference and the interrupted sample, regenerated for lap 5's `Handshake:` line, were **generated by `7f649f77`** and **committed in the commit carrying this sentence**.

**`+platterpus.37` published on beta at `a815ed3`**, on our owner's word of 2026-12-02, *"when done, finish up anything else needed for release. then release both the new version, then the next lap"*. Ledger row 52 puts it on beta under round 44, and the manifest resolves beta to it; stable stays `.35`. Our round 44 lap 5 names it, and Platterpus's release that reads it comes next, then our owner's Full acceptance run of the pair (our lap 3's S3).

- **The candidate's suite**, run by `tools/record-release-suite.py` in a fresh worktree, passes 219 of 219 with one run header (`docs/release-evidence/a815ed3-suite.txt`).
- **Its `git archive` build, declared released,** names itself `platterpus-fork-ga815ed3` and prints `-- released build` with `(declared at build time, not verified by cyanrip)` beneath it. It rips `tests/fixtures/cdda.nrg` with `Ripping errors: 0` and verifies the log with `-Y`; a copy with one `AccurateRip v1:` digit changed fails with exit 2.
- **`a815ed3` is the merge of #161**, whose derived files are generated by `01fbb78e` (the contract and its JSON), `9c5590a7` (the golden reference, the dependency map and the man page) and `14d07aad` (`seam-commands.md`'s §7 block). Its compiled-in handshake reads round 44 lap 3, the newest of ours at that commit.
- **`STATUS.md`** moves its release lines: `.37` released, and the next run is `.37` with Platterpus's release for it.

0.9.4-rc3+platterpus.37 — 2026-12-03 — **beta**; **stable** from 2026-12-07
===============================================
**For users:**
- A rip no longer overwrites a file already where it would write one: it names the file and stops at exit 64, and `--overwrite-existing` lets it overwrite.
- A long option's value may follow `=` (`--offset=6`), single-letter switches may be grouped (`-NAU` is `-N -A -U`), `--` ends the options, and an unknown option names the one meant when exactly one is within two edits of it.
- `--help` is laid out afresh, opening with two examples, and a man page, `cyanrip.1`, is installed with the program.
- The log ends with an `Output folder:` line for each folder the rip wrote in, and spells AccurateRip in full where it printed `Accurip`.
- A drive that will not open, and a rip with no offset, say what to do next; a first Ctrl-C says that a second quits at once and leaves the log unfinished.
- New, long-only: `--no-progress`; `--read-c2`, which needs `--diagnostics`; and `--lock-tray`, whose `Tray lock:` line says whether the drive held the tray.

**Released on the beta channel at `a815ed3` on the owner's word of
2026-12-02**, *"when done, finish up anything else needed for release. then
release both the new version, then the next lap"*. It carries every row our
round 44 lap 3 gives; round 44 closes on it with Platterpus's release that
reads it, on our owner's Full run of the pair. Stable stays `.35`.

**`+platterpus.37` is built: every row our round 44 lap 3 gives for it, S12 to S35, in one build**, each accepted in Platterpus's lap 4 (S6 to S8). It is not yet published; `release-manifest.json` names it only once its artifacts agree, and Platterpus's release that reads it comes after (our owner's order, lap 3 S3).

- **What a reader of the log or the record meets**, each in its entry below:
  - the record's `cyanrip-diagnostics/15`: `failed_reads` (S16) and `--read-c2`'s `c2_reads` (S17);
  - `--lock-tray`'s `Tray lock:` line (S18);
  - the wordings of S20 to S35: the open-failure hints, the offset hint, AccurateRip spelled one way, the expected conditions, the Ctrl-C lines, `Output folder:`, the naming-scheme warning, the overwrite refusal, the retry line and `--no-progress`;
  - `--help`'s layout and the argument errors and forms (S26 to S28);
  - a value's newline escaped in paranoia's identify message (S13, US-1).
- **What no line a reader matches carries**: `PROVIDER-CONTRACT.json` (S15), the man page (S12), and the tools' time limits and archived plans (S12).
- **What needs a drive**: `--read-c2` (HW-1), `--lock-tray` (HW-26) and the sense data in `failed_reads`, which no image driver returns.
- **Forms lap 3 did not give**, which our lap 5 sends: two `Tray lock:` forms, two overwrite-refusal forms, four argument-error forms, `--read-c2`'s refusal without `--diagnostics` and its `flagged_total`, and `failed_reads` without the `cdb` S16 named.

**`PROVIDER-CONTRACT.md` regenerated for `.37`**: P1 from the new `--help`, with its note on the GNU forms, and P2 and P5 with every reworded line and genopt's refusals whole. It was **generated by `9c5590a7`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for `.37`**: the version, and S23's `Output folder:` line. They were **generated by `9c5590a7`** and **committed in the commit carrying this sentence**.

**The dependency map regenerated for `.37`**: the version. It was **generated by `9c5590a7`** and **committed in the commit carrying this sentence**.

**`cyanrip.1` regenerated for `.37`**: the new `--help`'s words, read by `tools/cyanrip_help.py`. It was **generated by `9c5590a7`** and **committed in the commit carrying this sentence**.

**`PROVIDER-CONTRACT.md` regenerated again for the third stage's 64**: the build, the source anchor, line numbers, and five more exits at 64. It was **generated by `f83224e2`** and **committed in the commit carrying this sentence**.

**`PROVIDER-CONTRACT.json` regenerated with it**: the commit it names. It was **generated by `f83224e2`** and **committed in the commit carrying this sentence**.

**`PROVIDER-CONTRACT.md` regenerated for `genopt.h`'s rename**: the build, the source anchor and its line numbers. It was **generated by `01fbb78e`** and **committed in the commit carrying this sentence**.

**`PROVIDER-CONTRACT.json` regenerated with it**: the commit it names. It was **generated by `01fbb78e`** and **committed in the commit carrying this sentence**.

**`STATUS.md` says `.37` is built and not yet published.**

**`PROVIDER-CONTRACT.json` regenerated for `.37`**: `--read-c2`'s entry, the shortened help, `null` defaults for switches and the four hidden ones, and `--bitrate`'s `256`. It was **generated by `9c5590a7`** and **committed in the commit carrying this sentence**.

**Dumbass us named a variable in `genopt.h` `near`**, which Windows' headers define as an empty macro, so #161's `mingw` job could not compile it. It is `closest` now.

**Dumbass us wrote `sc_read_c2` reading the shim's call log with `read_text()` and no encoding**, which `Text I/O names its encoding` refuses, and the suite on the bumped head caught it. It names `utf-8` now; the scenario reads the same.

**`--read-c2`: each sector read with its C2 error pointers** (our round 44 lap 3 S17, accepted in Platterpus's lap 4 S8; *Needs a drive* HW-1). **It changes drive I/O, so it needs a drive: no run has shown what one returns.**
- **The read:** opt-in and long-only, and only with `--diagnostics`, where the pointers go (`--read-c2 needs --diagnostics: the C2 pointers are kept only in the record!`, at 64, a form S17 did not give).
  - On a drive, each read made while a track is read is sent as one READ CD with byte 9 = `12h`, user data and the C2 error bits, as round 42's probe sent it, from a new read hook beneath US-14's recorder.
  - The 2352 bytes of audio of each sector go to paranoia as the read without the flag returns them; the cdda layer's byte swapping comes after, as before.
  - A read the C2 form does not complete, refused or failed by the drive, is read again through the cdda layer's own read, with its retries, and counted.
  - Nothing is sent on a disc image.
- **The record, `cyanrip-diagnostics/15`, per track:**
  - `c2_reads`: each read whose pointers flagged a byte, with `lsn`, `sectors`, `flagged`, each flagged byte's offset in the read, and `flagged_total`. At most 256 entries a track, the rest in `c2_reads_dropped`, and 2352 offsets an entry, `flagged_total` counting all, which S17 did not give and our lap 5 sends.
  - `c2_refused_reads`: each read the C2 form did not complete.
  - All three are `null` for a track not read with the pointers. A flagged byte is the drive's claim, and nothing says a byte was wrong.
- **The header:** `C2 errors:      read with each sector (--read-c2); positions in the --diagnostics record` under the flag on a drive, as S17 gives it, and as before otherwise; an image keeps `unknown (image)`.
- **Held:**
  - `tests/badsector.c` answers READ CD with C2 bits for an image, flagging bytes 0, 7 and 2351 of chosen sectors, or refusing the form. `tests/imagecap.c` reports the image as a drive.
  - `sc_read_c2` reads each entry's offsets against the flagged sectors, the audio byte for byte against the same rip without the flag, the refusals against the shim's count of calls, and the image's and the unflagged rip's nulls.
  - `tests/diagrecord.c` holds both caps and the three null fields. `tests/drivecaps.c` holds the header line.
  - Revert-proved one at a time: the hook, the bit order, the refusal count, the audio copy and the refusal without `--diagnostics`, each failing `sc_read_c2`; and each cap, failing `diagrecord`, the entry cap by overrunning its array.

**`--help`'s layout, the argument errors and the GNU forms** (our round 44 lap 3 S26 to S28, accepted in Platterpus's lap 4 S8; UX F11, F12, F14 and F15; US-32). `genopt.h` is upstream's, and this is the fork's largest patch to it.
- **S26, `--help`:**
  - It opens with `Usage: cyanrip [options]` and the two examples, `cyanrip -s 6` and `cyanrip -N -s 6 -o flac,mp3`, each with what it does, and ends `Naming schemes and the rest: see the README.` It no longer prints the version banner: `--version` does.
  - `-h` and `-v` sit under `General options:`. Each option's names are on a line of their own and its words on the lines under it, wrapped at spaces to the terminal's width, or to 80 columns when stdout is not a terminal.
  - No switch prints `(default: false)`, and a float's default prints in `%g`: `--bitrate`'s reads `(default: 256)`. `-s`, as S21 gave it, prints no default, and nor do `-S`, `--reread-time-limit` and `--reread-until-accuraterip`, whose 0 means not set (F12 named the first two); so `PROVIDER-CONTRACT.json`'s `default` is `null` for them and for every switch, `--help` printing none (S15).
  - The fork's own options' words are about 60 characters, the detail in the README's table, which gains rows for `--no-progress`, `--lock-tray` and `--overwrite-existing`; its `--prefer-disc-isrc` row no longer says "always". `--acoustid-key`'s are upstream's option's, with S32's ending, and stay.
  - `cyanrip_log()` escapes a line break inside one message, so genopt prints the usage head a line at a time.
- **S27, argument errors in the flag as typed, each ending `See cyanrip --help.`, at 64 as before:**
  - `<flag>: "<value>" is not a whole number.` / `... is not a number.`
  - `<flag>: <value> is outside <low> to <high>.`, the value as typed and a float's bounds in `%g`
  - `<flag> needs a value.`
  - `Unknown option <arg>.`, then ` Did you mean <option>?` where exactly one option is within two edits; a refused `--name=value` still withholds the value.
  - `-P: <n> is outside 0 to 3.`, or `-P: "<value>" is not a whole number.` for anything not digits, which `.36` called out of range, and `-o: "<f>" is not a format cyanrip writes; -o help lists them.`
- **S28, the GNU forms:** `--name=value` for every option that takes one; single-letter switches grouped, `-NAI` as `-N -A -I`; and `--` ending the options. Every form `.36` accepts means the same.
- **Forms lap 3 did not give, which our lap 5 sends:** `<flag> takes at most <n> values.`; `<group>: -s takes a value, so it cannot be grouped.`; `<flag> takes no value.` for a switch given `=value`; and `Unexpected argument "<arg>": cyanrip takes no file arguments.` for a word with no dash even before `--`, which `.36` refused as an unparseable argument. A word after `--` that holds `=` has its value withheld, as an unknown `--name=value` does.
- **What else reads argv:** the `--diagnostics` pre-pass takes `--diagnostics=PATH` and stops at `--`, and whether `-s` was given is genopt's own record, so `--offset=6` counts. `--acoustid-key=KEY` is taken, and its value is withheld from `Invoked as:` as the spaced form's is.
- **One reader of `--help`:** `tools/cyanrip_help.py`, which `gen-provider-contract.py`'s P1 and JSON and `gen-man-page.py` use. The three that read only flag names, `probe-argv-surface.py`, `option_letters.py` and `upstream-delta.py`, match an option's own line, four spaces in, so a wrapped description beginning with a flag is not one.
- **P5 publishes genopt's messages whole:** the generator continues a message through a macro defined in `src/` as one string literal, a `.c` file's over a header's, as it does through `PRI*` macros. Without it, every genopt refusal lost `See cyanrip --help.` and the unexpected-argument line was cut mid-sentence.
- **P1** notes the forms.
- **`seam-commands.md` §1b** quotes `.37`'s `--help` in 19 rows, in the text our lap 5 sends by its hash.
- **Held:**
  - `sc_help_and_argument_forms` reads the layout on a pipe and on a 60-column terminal, eighteen refusals line for line, three GNU spellings against the spelled-out form's header and record, and §1b's quotes against `--help`, which nothing held before.
  - `tests/genopt.c` checks each message, the GNU forms and the layout, at 40 columns.
  - Revert-proved one at a time, each failing one or both: grouping, `--name=value`, `--`, the suggestion, the terminal's width, the closing pointer, a switch's default, and `-s`'s hidden default.

**Four more of `.37`'s wordings: the folders written, a naming tag with no value, `--no-progress`, and a rip that will not overwrite** (our round 44 lap 3 S23, S29, S33 and S34, accepted in Platterpus's lap 4 S8; US-32).
- **S23, F8:** after `Rip completed:`, one `Output folder:  <path>` per output format whose folder the rip made a file in, in `-o`'s order.
  - The path is the folder `-D` names, where that format's log goes; a file of the rip is a track, a data track, cover art or the cue sheet.
  - `-J` names the folder its cue sheet went to. A refusal and `-I` make no file, so they name none.
- **S29, F18, as a warning:** a naming scheme's `{tag}` with no value in the rip's tags is written as its own name, as it always was, and now says so. `Naming scheme: {<tag>} has no value in this rip's tags, so it is written as "<tag>".` prints once per scheme and tag, at column 0, and the rip goes on. A tag in a condition is a comparison's operand and is not warned of.
- **S34, F26 as `--no-progress`:** long-only. No progress line is drawn, and the newlines that ended it are not printed either, so every other line on stdout is as before, blank ones included. The log never had the progress line.
- **Held:**
  - `sc_output_folders` checks each named folder on disk holds that format's tracks.
  - `sc_naming_scheme_warning` reads the warning once on stdout and once in the log, over two tracks, and none for a scheme whose tags all have values.
  - `sc_no_progress` compares stdout, split at each `\r` as a terminal shows it, with a rip without the flag.
  - Revert-proved together: without the three changes, each scenario fails.
- **`seam-commands.md` §1b** gains `--no-progress`'s row, Platterpus's cell open, in the text our lap 5 sends by its hash.
- **S22, F5 and F6: lines for a person at a terminal only.** At a terminal with no `--consumer`, stdout leaves out:
  - the `Handshake:` and `Consumer:` lines with their qualifiers;
  - the `Pregap searches:` block;
  - libavfilter's loudness block (`Summary:` to the end of `True peak:`) after each track and the album.
  The log file, the diagnostics record and the replay of early output keep every line. A pipe, which is how any program reads cyanrip, and any `--consumer` get every line on stdout as before. `sc_terminal_only_lines` runs both on a pseudo-terminal against the log of the same rip, and fails on a build whose hold never holds. F5's `Drive used:` item stays: it is libcdio's version cut by its own field.
- **S33, F24's second step: a rip never overwrites a file without `--overwrite-existing`.** A file already where this run would write one is named at column 0, and the run refuses at exit 64. `--overwrite-existing`'s help is now S33's: `Overwrite files this rip would write that already exist`. A name is known in three stages, so the check runs in three places:
  - **Before the log opens:** the log (unless `-J`) and the cue sheet, with S33's own line, `<path> already exists and this rip would overwrite it; nothing was read. Pass --overwrite-existing to replace it, or choose another folder with -D.` Opening the log would truncate the earlier rip's, so this refusal is on stdout only.
  - **Once every tag a name can use is set, before any track is read:** each track to be ripped, each data track unless skipped, and each cover art. A track's name takes `-t`'s tags, applied after the log opens, and the TOC and the Gaps searches have been read by then, so the line ends `no track was read.` and the refused run's log has it.
  - **At each file's open:** a name that took what its own track's read set, the disc's ISRC above all, ends `the rip stops at this track.` (`the rip stops here.` for cover art), and the rip stops there at 64, as at the other two, with no encoder or cover-art failure said or counted. A file this run wrote is not refused: a `-Z` re-read reopens its own, and a scheme sending two tracks to one file keeps its warning that one overwrites the other.
  - Dumbass us first let this stage fall through the encoder's failure path, so it exited 1, added `Error initializing encoder: File exists` and counted a ripping error. Reading Platterpus's lap 4 S9, which takes S33's refusal at 64, caught it before any push. `sc_overwrite_refused` now holds the 64, the absent encoder line and `Ripping errors: 0`, and fails with the fix removed.
  - A directory at a file's path is not refused: a rip cannot overwrite one, and opening it fails with its own line, as before.
  - Lap 3 gave the first form only; our lap 5 sends the other two.
  - `sc_overwrite_refused` reads each stage's line, the folder unchanged after each refusal, `-l` and `-J`'s files only, and the flag letting the rip through. The third stage is reached through the imagecap shim, with a cue's `ISRC` line returned as the disc's and `-F {isrc}`. Revert-proved one stage at a time: each, removed alone, fails it.
- **Four scenarios the refusal caught writing into a folder that already held their files:**
  - Dumbass `sc_timestamp_offset` named each zone's folder by the zone's first letter, and `America/Los_Angeles` and `Asia/Kolkata` both start with A. Its two-zone rips shared one folder from the day it was written, which passed only because a rip overwrote. One folder per zone now.
  - `sc_lost_writes` puts a symlink to `/dev/full` where the log and the sheet go, on purpose, so it passes `--overwrite-existing`.
  - `sc_early_log`'s probe puts a directory where the sheet goes, which is not refused.
  - `sc_overwrite_existing_accepted` reads S33's help.

**`.37`'s first wordings, each as our round 44 lap 3 gives it and Platterpus's lap 4 S8 accepts it** (US-32, the UX review of 2026-11-17).
- **S20, F1: a cause and a next step after a failed open.**
  - After `No device specified and unable to get default device!`: `libcdio found no CD drive; connect one, or name it with -d, for example -d /dev/sr0.`
  - After `Unable to open device: <path>`, cyanrip opens the path itself, read-only and without waiting for a disc, and closes it. It then prints `open(2) of <path>: <the system's reason>`, or `open(2) of <path>: succeeded, so the refusal is libcdio's (any lines above are its own)`.
  - On a permission refusal by a group this process is not in: `<path> belongs to group <group>, and this user is not in it.`
  - Nothing is read or sent to a drive.
- **S21, F3:** after `Offset is unset!`, `Find this drive's offset with -f, on a disc AccurateRip knows, then pass it with -s.`, and `-s`'s help reads `Drive read offset in samples (find it with -f; images need none)`. Its `(default: 0)` goes with S26's `--help` layout.
- **S24, F9:** `Cover art not looked up: no MusicBrainz release ID.`, and `AccurateRip has no entry for this disc.` for each missing entry.
- **S25, F10: AccurateRip spelled one way.**
  - The track block's `AccurateRip:`, `AccurateRip v1:`, `AccurateRip v2:` and `AccurateRip 450:`.
  - The verdicts' `matches AccurateRip` and `found in AccurateRip`.
  - `AccurateRip not looked up: the disc has no audio tracks.`, and `AccurateRip lookup failed: <reason>` for every other lookup failure.
  - `No track has an AccurateRip entry, so the offset cannot be found.` and `Searching for the drive offset, with AccurateRip on and MusicBrainz and cover art off...`.
  - `-f`'s help says AccurateRip too.
- **S30, F19:** Ctrl-C prints `Stopping after this read; press Ctrl-C again to quit at once, which leaves the log unfinished.`; a second, `Quitting at once; the log is not finished.` Nothing else about the stop changes.
- **S31 and S32: help text.** `-J`: `Write only the CUE sheet, to the output folder; rip nothing`. `--acoustid-key`'s help ends `; or set CYANRIP_ACOUSTID_KEY, which keeps the key out of the process list`.
- **S35, F27:** `Retrying in <n> seconds (attempt <i> of <m>; -N skips MusicBrainz)...`.
- **Our readers of our own logs read both spellings:** `tools/cross-rip.py`, `tools/rig-check.py` and `tools/audio-checksums.py` take `Accurip` and `AccurateRip`, since every filed log has the first. The tests of `.37`'s own output (`tests/logrender.c`, `tests/rip_images.py`) take the new one, the four checks that a 450 line is absent among them, which would otherwise have passed vacuously.
- **Held:**
  - `sc_open_and_offset_hints` reads S20's two forms and S21's hint. The hint is reached on an image by `tests/imagecap.c`'s new `CRIP_IMAGE_AS_DRIVE`, since only a drive meets that gate. Revert-proved: without the two changes, its 3 checks fail.
  - The group line was seen in a run as `nobody` while this was built; the suite runs as root.
- **`seam-commands.md`:** §1b's rows for `-J`, `--acoustid-key` and `-f` quote the new help. Its §7 block regenerates from this build in its own commit. Both are in the text our lap 5 sends by its hash.
- **`seam-commands.md`'s §7 block**, regenerated with the `-d` rows' last line now S20's `open(2)` line and `-f`'s refusal in S25's words, was **generated by `e87d6ec6`** and **committed in the commit carrying this sentence**.
- **The golden reference and the interrupted sample**, in the new wordings, were **generated by `308fd8ed`** and **committed in the commit carrying this sentence**.
- **`cyanrip.1`**, for the four help texts, was **generated by `ac6564b3`** and **committed in the commit carrying this sentence**.
- **`PROVIDER-CONTRACT.md`**, regenerated for every line and help text above, was **generated by `7b782b7a`** and **committed in the commit carrying this sentence**. P5 keeps the three `AccurateRip lookup failed:` lines, credited by their wording as their `Unable to` forms were, since `7b782b7a` lists their new opening in the generator. The missing entry leaves P5: S24 makes it an expected condition, said plainly. Dumbass us first committed this file empty, from a generator that had refused a dirty build with exit 1, unread; the commit was dropped before any push.
- **`PROVIDER-CONTRACT.json`**, for the four help texts, was **generated by `2c18132e`** and **committed in the commit carrying this sentence**.

**`--lock-tray` holds the drive's tray shut from the open to the exit** (our round 44 lap 3 S18, Platterpus's R223, accepted in their lap 4 S7; for `.37`). Opt-in and long-only. Once the drive opens, cyanrip sends PREVENT ALLOW MEDIUM REMOVAL (1Eh) with Prevent = 1, never persistent.
- **The release:** Prevent = 0 on every exit cyanrip runs. `cyanrip_ctx_end()` sends it, which each return after the open passes through: a refusal, an error, the end of a rip, and the orderly stop after a first SIGINT or SIGTERM. An `atexit` handler covers libcdio's error exit, the one `exit()` after the open. It runs before an eject, which a held tray refuses. A second signal's `_exit()`, `abort()` and SIGKILL send nothing. A release that fails is said on stdout, since the log is closed by then.
- **The header line, under the flag only:**
  - `Tray lock:      held by cyanrip (--lock-tray)`.
  - `Tray lock:      not held: the drive refused it (sense key <k>h, ASC <a>h, ASCQ <q>h)`, or the sense bytes when they are in neither of SPC's formats.
  - Two forms S18 did not give, which our lap 5 sends:
    - `not held: libcdio returned "<message>", with no sense data`, or `(sense data not read on this platform)` off Linux: with no sense, nothing says a drive answered.
    - `not held: a disc image has no tray`.
- **Held on an image:** `tests/badsector.c`'s `CRIP_TRAY_RC` answers as a drive would and logs each call's Prevent bit. `sc_lock_tray` reads the lock and its release at a rip's end, after `-l 9`'s refusal and after SIGTERM's stop. It also reads no call and no line without the flag. Revert-proved: with the release sending nothing, 3 checks fail; without the lock, 8. `tests/drivecaps.c` holds every wording.
- **Records:** R43-4 closes; HW-26 keeps the drive's own answer, for the round's run. `seam-commands.md` §1b gains the flag's row, with Platterpus's cell open, in the text our lap 5 sends by its hash.
- **`cyanrip.1`**, regenerated for the new option, was **generated by `090ccc00`** and **committed in the commit carrying this sentence**.
- **`PROVIDER-CONTRACT.md`**, regenerated for the option's row, the `Tray lock:` line and the release's failure line, which P5 lists by its wording, and otherwise the same apart from line numbers, was **generated by `44841498`** and **committed in the commit carrying this sentence**.
- **`PROVIDER-CONTRACT.json`**, regenerated with the option's entry, path `other` from its §1b row, was **generated by `8ce1f18b`** and **committed in the commit carrying this sentence**.

**Platterpus's round 44 lap 4 is filed**, released by their operator, byte for byte from their `main` at `8ea22376` (12,815 bytes, sha256 `0b7ecea4…`); every intake check passes. It accepts all of our lap 3: everything `.37` builds (S12 to S18), every wording of S19 to S35 as given, and v12's `PROTOCOL.md` by its hash, which is our draft's. It asks nothing.
- **Its claims about our tree check:** S1's size and hash of our lap 3 at `e380074`, and S13's v12 hash.
- **What our lap 5 must say:** it accepts S16's shape, whose `cdb` `.37` does not carry (`8ed0f079`), so lap 5 amends S16 when it names `.37`.

**The `--diagnostics` record keeps each read the drive failed, with the sense data libcdio held** (US-14, our round 44 lap 3 S16, for `.37`). The record moves to `cyanrip-diagnostics/15`. Each track's state gains `"failed_reads"` and `"failed_reads_dropped"`, null for a track never read, as `error_positions` is.
- **One entry:** `"lsn"` and `"sectors"`, the first sector and the count the cdda layer was asked for, and `"sense"`, the bytes `mmc_last_cmd_sense()` returned, in hex, with `"sense_key"`, `"asc"` and `"ascq"` read from SPC's fixed or descriptor format, or null when the bytes are in neither. With no bytes, `"sense": null` and `"sense_reason"`: `"libcdio returned none"`, or `"not read on this platform"` off Linux.
- **What one entry is:** one failed read of paranoia's cdda layer, which retries a failed request up to 8 times, shrinking it after the fifth, before it returns. The command block libcdio built is never handed back, so there is no `"cdb"`; S16 promised one, and our next lap amends it.
- **Why only Linux asks:** libcdio's Linux driver reads audio only by MMC READ CD and clears its copy of the sense before each command, so what it returns is the read's own. Elsewhere an ioctl read can leave an earlier command's sense in place.
- **The cap:** 64 a track, the first 32 and the last 32, as `error_positions` keeps its first and last; `"failed_reads_dropped"` counts the middle.
- **Nothing sent to the drive changes.** The wrapper sits under `-P 0`'s salvaging hook and returns what the cdda layer returned.
- **Held on an image:** `tests/badsector.c` now returns fixed sense bytes from `mmc_last_cmd_sense()` under `CRIP_BAD_SENSE`, and `sc_failed_reads` rips through it. Every entry spans the sector the shim failed and carries its bytes, and the entries kept plus dropped equal the times the shim was asked. Revert-proved twice: without the wrapper its three checks fail, and with the sense read compiled out five fail. `tests/diagrecord.c` writes each sense form and each edge of the cap.
- **What only a drive shows:** a drive's own sense on a real failed read, the round's run's to show (HW-1 and HW-22).
- **The golden reference and the interrupted sample**, regenerated for the new schema and fields (each track read, `[]` and `0`), were **generated by `8ed0f079`** and **committed in the commit carrying this sentence**.
- **`PROVIDER-CONTRACT.md`**, regenerated for `/15`, its two fields and the six keys their entries add, and otherwise the same apart from line numbers, was **generated by `4e9ea0a9`** and **committed in the commit carrying this sentence**.

**`PROVIDER-CONTRACT.json`: P1 for a program** (US-10, our round 44 lap 3 S15, for `.37`). `tools/gen-provider-contract.py --json` writes one object: `"contract"`, its format version, `1`; `"generated_from"`, the release version and commit; and `"options"`, one entry per option in `--help`'s order.
- **Each entry's fields:** `"long"`, `"short"`, `"takes_value"`, `"type"`, `"range"`, `"default"`, `"path"` and `"help"`.
- **Each field from the source that decides it:**
  - `--help` gives the option, its letter, its words and its default as printed.
  - Its declaration in `src/cyanrip_main.c` gives its type, whether it takes a value and its range, with the tree's `#define`s and `<stdint.h>`'s limits resolved.
  - `seam-commands.md`'s §1, §2 and §1b give its path: `rip`, `probe` or `other`. All 52 options are in exactly one of the three.
- **An option a source lacks stops the generator**, so nothing in the file is a guess.
- **Held current:** `sc_contract_json_current` renders it from the binary under test, normalising the commit as `--check` does, and checks it lists `--help`'s options once each, in order.
- **What closes later:** `seam-commands.md` §4 NEED 1 and §5 WANT 1, in its next shared version, which is shared and not ours to edit alone.
- **`PROVIDER-CONTRACT.json`** was **generated by `8a3493d4`** and **committed in the commit carrying this sentence**; the scenario fails on it with one option's type changed by hand, and passes on it as generated.

**A man page, `cyanrip.1`** (F28 of the UX review of 2026-11-17, US-31; our round 44 lap 3 S12, for `.37`): `tools/gen-man-page.py` renders it from the built binary's `--help`, each option with its letter and words under its heading, and meson installs it under `share/man/man1`, a new file on disk. It carries no version or date, so it changes only when `--help` does.
- **Held current:** `sc_man_page_current` renders the page from the binary under test with the generator's own function and fails when the committed page differs; proved by deleting one line of it. `CLAUDE.md`'s list of what to regenerate names it.
- **Checked rendered:** groff 1.23 with every warning on reports none, and all 52 options in `--help` appear in the rendered page. A FILES section drafted by hand said `-D` names the output folder; it names the folder's naming scheme, so the section went, and the page holds nothing `--help` does not but its NAME, SYNOPSIS, two sentences of DESCRIPTION and SEE ALSO.
- **US-31 closes:** F28 was its last open fix; the rest were built for `.35`.

**A newline in the path libcdio opened no longer starts a line of paranoia's identify message** (US-1, our round 44 lap 3 S13, for `.37`). The message, `Checking <source> for cdrom...` and `CDROM sensed: <vendor> <model> <revision>`, was logged a line at a time, so a newline inside the source path or the drive's INQUIRY strings began a line of its own in the log's pre-log block, which could read as anything, a track's verdict included. Now a newline inside either value stays in its line as `<U+000A>`, as every value's is; a message with no such newline prints byte for byte as before.
- **Where the values come from:** paranoia's own copies, `cdio_get_arg(cdio, "source")` and its drive's `drive_model`, the strings its `scan_devices.c:199-200` and `:320-321` print (libcdio-paranoia 10.2+2.0.2). No new drive command is sent.
- **Held on an image:** `sc_identify_message_keeps_a_value_in_its_line` rips `cdda.nrg` from a folder whose name holds a newline and a forged track verdict. Revert-proved: on a build without the fix, stdout gained the line `Track 1 read with no error reported. (forged by a path)/cdda.nrg for cdrom...`, and the scenario failed four checks.
- **What nothing shows:** the INQUIRY half. No image names a drive, and no drive's INQUIRY can be made to carry a newline (HW-14, closed 2026-11-25).
- **`PROVIDER-CONTRACT.md`**, regenerated for the log calls this moved and the source anchor, its 636 rows the same apart from line numbers, was **generated by `8cbc37f4`** and **committed in the commit carrying this sentence**.

**Three finished plans, the cache-model report and the 2026-11-04 research moved to `docs/history/`** (R43-7, Platterpus's F11 to F13; our round 44 lap 3 S12, for `.37`). `JOINT-SCRIPT-RUNBOOK.md`, `ROUND-22-PLAN.md`, `DEPENDENCY-PLAN.md`, `upstream-cachemodel-report.md` and `docs/research/`'s three reports moved by `git mv`, unedited but for two banners that said why their plan stayed at the old path.
- **Every living reference follows:** comments in `src/cyanrip_main.c`, `src/diagnostics.c`, `src/drive_caps.h`, `meson.build`, `src/meson.build` and `ci.yml`; `tools/gen-upstream-issues.py`, which reads the report; and the open items, `SETTLED.md`, the upstream notes, the handshake README, the steward skill and `tests/rip_images.py`.
- **What keeps the old paths:** laps, run READMEs and evidence, which are never edited; and the archives already in `docs/history/`, kept as they stood. The research reports now sit beside `2026-11-04-misreads-and-pregaps.md`, so its links to them, wrong since 2026-11-16, resolve.
- **`docs/README.md`'s *History* row** still said these plans stayed at their old paths, and still listed `handshake/PROPOSAL-operator-seam-automation.md` there, which round 44 had already moved. Dumbass us moved that proposal and left its index row pointing at the empty spot; both are fixed, and the history index gains a row for each moved file.
- **`docs/upstream/issues-to-file.md`**, regenerated for the report's new path, which its header names, was **generated by `683825ef`** and **committed in the commit carrying this sentence**.

**Every `subprocess.run()` in `tools/` has a time limit** (US-52, our round 44 lap 3 S12, for `.37`): the 30 of today's 57 that had none, the outside audit's item 12, each with its reason beside it.
- **The limits:**
  - 120 s for a local git read, each under a second here (`git log` over `docs/` took 0.22 s).
  - 60 s for the binary's `--help`, `--version` or `-Y`.
  - 300 s for ffmpeg decoding a track, where 80 minutes of FLAC took 3.8 s.
  - 300 s for `take-in-lap.py`'s fetch, the one network call among them, as `seam-sync-check.py` gives its own.
  - 600 s for a build step, where a cold build took 5 s; an hour for the suite, whose 205 tests added up to 768 s; and an hour for what `evidence.py run` runs.
- **At the limit:** `evidence.py run` names the command and exits 124, as `timeout(1)` does; `take-in-lap.py` fails that check or that git call by name; `audio-checksums.py` says so in its own line; elsewhere Python's error names the command. The first two were tried with their limits cut to a second or less.
- **`tests/tool_timeouts.py`** finds each call by the syntax tree and fails on one with no `timeout`. Revert-proved: with `tools/lap-commits.py`'s taken out, it named that call and failed. It prints the two `Popen` calls as UNPROBED, since their limits sit on `wait()` and `communicate()`, which it does not read.

**Our owner's rows decided** (`docs/OPEN-ITEMS.md`, *The owner's decisions and actions*), on their answers of 2026-12-02, each asked as options with a recommendation.
- **Closed, four rows leaving the list:**
  - OW-7, a static Linux binary: *"Decline for now"*. It was deferred on 2026-11-16 until CI's `fedora` job had run a while, and comes back if someone asks for one.
  - OW-11, skillcheck's gaps: handed to the claude-code-skills session, outside these repositories, in our handoff of 2026-12-02.
  - OW-12, three repository settings the outside audit found stale, all fixed that day. Upstream's `main.yml` workflow is disabled here, through the API. Our owner set the description and a new ruleset, `platterpus-fork merges`, both read back here: a pull request with no approval, merge commits only, and ten jobs by name, every one but `macos`. One setting in it nobody chose, *extra approval for unattributed changes*, is on, and what it does here is not checked.
  - OW-13, four process questions: *"Keep today's practice for all four"*. No workflow lockfiles beside SHA-pinned actions; no deny rules, `AGENTS.md` or `scratch/`; the tier as it is; and decisions dated inline, with no separate record.
- **Still open:**
  - OW-8, upstream items 24 to 38: *"Hold until .37 ships"*, then our owner files them.
  - OW-9, the names. Dumbass us offered our owner *"Set the variable"*, but `tools/redact.py` reads a *file*, the one `$CYANRIP_REDACT_NAMES` names or else `~/.config/cyanrip/redact-names`, so the variable alone would have given the tools nothing. Our owner put the file into the cloud environment's setup script instead; the rip PC's copy is next. The row's Security tab half is done: Dependabot 0 open alerts, code scanning not set up, secret scanning 0 open, and private vulnerability reporting turned on, which `SECURITY.md` already sends reporters to first.
- **#128 closed**, the outside reviews' import of 2026-11-17, on our owner's word: all 96 of its files are on the `evidence` branch at `60ec8702`, 88 byte-identical and 8 differing by the nine lines `tools/redact.py` changed, as that folder's README says.
- **The steward skill's checks** still said no ruleset requires a check, and counted ten jobs without `fedora`: dumbass us added that job on 2026-11-16 and never told the skill. It now names eleven, the new ruleset, and our owner's standing word of 2026-11-16 that a pull request with nothing under `src/` merges on the other jobs when `macos` is cancelled for want of a runner. The failures module had said to ask instead.

**Round 44 lap 3 sent: every `.37` wording in full, and v12's text** (`docs/handshake/round-44-lap-03.md`), on our owner's word *"When done and ready release lap 3"*. Lap 1's schedule said this lap specifies `.37` and the build follows, so each change is given as `.36` prints it and as `.37` will.
- **The order and the override.** Our owner's release order and *"After both releases"* amend lap 1's S4 and G3 (S3, S4). One header override carries lap 1's of R8 point 3 and the new one of R8 point 1 and Round 20's order, since our gate reads one override per lap (`tools/release-gate.py:1125-1127`).
- **What `.37` builds:**
  - US-52's timeouts, R43-7's moves, a man page, and US-1's escaping (S12, S13).
  - `PROVIDER-CONTRACT.json` (S15), record version 15 with each failed read's request and sense (S16), and `--read-c2` (S17).
  - `--lock-tray`, their R223 (S18), a new *Needs a drive* row, HW-26.
  - The UX fixes F1 to F27 still open, each wording in full (S20 to S35).
- **Amended from lap 1, our own:**
  - F18 warns instead of refusing, since a scheme's tags are any key a release brings (S29).
  - F21 leaves errors on stdout, since `cyanrip_log()` has no severity (S31).
  - F26 is `--no-progress`, not `-q`, since a fork option is long-only (S34).
  - R3 is not built, since the round's run now follows `.37`'s release (S36).
  - F5's *doubled full stop* in `Drive used:` stays: it is libcdio's version cut to four characters (S22).
- **Closed as decided, rows leaving `docs/OPEN-ITEMS.md`:**
  - US-51: the ReplayGain peak stays the true peak. The specification describes the sample value, but the readers we read use the value only as a gain ceiling, and none clamps it (S14).
  - US-53: the libcdio-paranoia minimum stays, since no library change between 2.0.0 and 2.0.2 reaches our calls, and Ubuntu 24.04 ships 2.0.1 (S14).
  - US-13: R3, as above (S36).
  - PP-7: their R134, which their lap 2 S25 closes for round 44.
- **Corrected in their lap 2:** S9's *"the only speed commands"*; S8's *"two days off"*, of a gap the journal does not say was off (S9, S10).
- **v12** (S38): `docs/handshake/draft-shared-v12/`, on our owner's option A for HR-2.2. Two errors the drafting carried were corrected before it was sent: an `R4, point 3` that R4 does not have, and a claim that `seam-commands.md` lands unchanged, when `.37` rewords lines its §7 quotes.
- **The golden reference and the interrupted sample**, regenerated for the lap's `Handshake:` line, were **generated by `600d36ab`** and **committed in the commit carrying this sentence**.

**`PROPOSAL-operator-seam-automation.md` archived unchanged** to `docs/history/` (R43-9), byte for byte (sha256 `ee5134f7…` before and after), as both sides agreed (our round 43 lap 1 S33, Platterpus's lap 2 S26 of round 44); its open part became `docs/upstream/carried-patches.md`, which now names the new path. Platterpus archives theirs in the commit that files our lap 3, and the row closes then.

**Upstream reports 36 to 38 drafted, each run on a build of upstream's `648b1dd`** (`docs/upstream/defect-reports.md`, our round 44 lap 1 S28). They come from UP-5 to UP-7, the three defects of ours that upstream has too, and each was reproduced on disc images, nothing on a drive:
- **36:** a metadata key reaches the CUE sheet as typed (`src/cue_writer.c:98-102`), so an `-a` key with a line break writes a line of its own, a second `TITLE` among them. Our `52ebaff` is the fix.
- **37:** `Appended:` and `Prepended:` count frames and call them silence (`src/cyanrip_log.c:51-52`, `:65-66`), so 667 samples are logged as `2 frames of silence`. Our `b7d0929` is the fix.
- **38:** `-f`'s scan reads past its 28,224-byte buffer (`src/cyanrip_main.c:532-535`), which valgrind and AddressSanitizer both report; how far past is read from the code. Our `80981d3` is the fix.

**`tools/gen-upstream-issues.py` links a commit ID of seven to twelve characters**, not only seven: dumbass us wrote reports 33 and 34 with eight-character IDs (`55bd3235`, `7a318ecb`, `21513c49`, `85346ac1`), and the generator rendered all four as plain text, which `tests/upstream_issues.py` now refuses (revert-proved: it names the four without the fix). Found by the session that drafted 36 to 38.

Each fix, applied to `648b1dd` by hand, ends its defect, and leaves a rip that does not reach it byte for byte as before. `issues-to-file.md` renders all thirty-eight, and the counts that said thirty-five say so too. UP-5 to UP-7 leave `docs/OPEN-ITEMS.md` with the `## Upstream` section they were the last of; filing 24 to 38 stays our owner's (OW-8).

**Platterpus's round 44 lap 2 filed** (`docs/handshake/inbound/round-44-lap-02.md`), released by their operator, byte for byte from their `main` at `f109c32f`, every intake check passing. It meets G1 for `.36`, holds their `FORK_PIN` at `1280aa4` until the close (S6), accepts our S20 to S30, and asks for an opt-in tray lock in `.37` (S28). Its S2's rehearsal order was written before our owner's release order and is superseded by it, as their status file says. **One claim of theirs is wrong as worded:** their S9 calls the `-S 4` and `-S 24` of 2026-11-09 23:37Z *"the only speed commands either side has sent this drive"*. Each of the 35 cache-probe logs filed with our runs since 2026-10-07 asks for full speed (`Attempting to set cdrom to full speed...`), at 14x and at 40x alike; the 11-30 run filed none. Those two, both in run C, are the only `-S` in our 131 filed text logs and 794 filed records and script reports, and none of those logs shows paranoia's own 1x step (`cachetest.c:352`), so they are the only requests for a *lower* speed on file. Our lap 3 says so; their reading of the cap otherwise fits every placement so far (HW-12). The golden reference and the interrupted sample, regenerated for the filing, were **generated by `4850930f`** and **committed in the commit carrying this sentence**.

**No release of either side until round 44 can close** (our owner, 2026-12-02, after lap 1 was sent): *"No releases happen for either repo until the lap is easy to close, and does close, on all open times. Fork then Releases. then sends a lap to platterlus with info, platterpus then releases new version And round closes"*. Lap 1 said the other order (S4, G3, G4): Platterpus releases a reader first, we publish `.37` after it, and our owner may move `.36` to stable after lap 2. Asked how the two fit, our owner chose:
- **The round's Full run comes after both releases.** We release `.37` once every open row is settled and send our lap with what it holds; Platterpus releases the version that reads it; our owner's Full run of that released pair closes the round. **Corrected 2026-12-02:** this bullet first said the run was of the unreleased candidates, our owner's first answer to us, while Platterpus recorded *"After our release"* (`platterpus@0fc42528`). Asked which both records should say, our owner chose *"After both releases"*. The two sides had recorded one order two ways within the hour, and neither noticed until our session read theirs.
- **`.37` may change wordings Platterpus reads**, ahead of the Platterpus release that reads them. This overrides, for round 44, the rule that a removed string ships only after a release of theirs accepts both wordings. Platterpus's released app installs only the cyanrip its pin names (`platterpus@e04dc074:src/platterpus/ripper_standing.py:140`), so the gap opens only for a `.37` installed by hand.
- **`.36` stays on beta.** `STATUS.md` says so now, and our lap 3 amends lap 1's S4, G3 and G4 on this word and records the override in §6a-ter's fields.

**The drive's speed changes, placed on the rig's power events** (HW-12, HW-25). Our owner relayed the rig's boots and deep sleeps from its system journal on 2026-12-02, with the hypothesis that a wake from deep sleep changes the cap. Against each record's `started_at`, it does not hold for the change to 14x. The 2026-11-30 run read 40x 42 minutes after its wake, and again at 2026-12-01 01:19:30Z. The 14x reading came at 09:28:39Z, in the same boot, with no sleep listed in between. The change to 40x has a restart, two sleeps and three drive probes in its window, which these times do not separate. One caveat of HW-25 is now checked: the 2026-11-09 rips that read like 14x began 33 s to 49 minutes after that evening's 40x reading, so unless the state changed within that hour, tracks 3 and 5 did not follow it then.

**Round 44 opened: lap 1 sent, the round that settles everything** (`docs/handshake/round-44-lap-01.md`). On our owner's word of 2026-12-01 and 2, *"do no leave anything open for round 45"* and *"make this round the round to end all"*, the lap gives every open row of both lists an owner, a fix and a close condition. It approves `.36` on the run of 2026-12-01, builds `.37` with everything agreed, and closes on a Full run of `.37`, under our owner's override of R8 point 3, recorded in the lap's header. It is released in the pull request that publishes it, on our owner's word given before that pull request was opened, *"release the new round and lap now for the platterpus repo"*.

- **Our gate implements protocol 11** (`097ed9f8`): v11 is byte-identical in both trees, and it adds no field and no row, so the step is the constant and its pinning test, revert-proved. Laps declare 10 until Platterpus's gate says it implements 11 too.
- **The drive's read-speed cap goes to Platterpus's test, not ours.** Our owner asked both sides for a test; under R11, `OWNERSHIP.md` §3 gives the rig and the acceptance script to Platterpus, who built it (their R255). Our drafted experiment steps go to them in the lap (S17): idle, a tray reload, `cd-paranoia -A`, tracks 3 and 5 alone, a killed rip, and a suspend, a reboot and a cold power-off, each followed by a probe. Dumbass session drafted a whole rig tool before reading R11 against the other side's commits; nothing of it landed.
- **`docs/OPEN-ITEMS.md` reviewed whole**, from 67 rows to 48. Closed as settled by Platterpus's 0.7.131 and 0.7.132: R42-1, R42-2, R43-12, R43-13 and PP-14. Closed as decided: R43-8, declined in round 43; PP-12, landed in v11; US-4, no suite timeout since 2026-09-30; US-6, a derived contract records a surface's shape and `seam-commands.md` its meaning; US-12's second pregap method, since track 9's raw Q fails its CRC on this drive and a second method on one drive reads the same Q; US-19, `macos` ran and passed on #152; US-37, settled by v11's R1 amendment and R11. Closed as not reachable on this rig, on our owner's answer *"Decide each in round 44"*: HW-2's variants, which need a drive whose offset is 0 or a disc numbered from other than 1; HW-6, which needs a second drive; HW-10, since the drive refused both frames past its lead-out it was asked for; HW-13, held on images by `tests/slowcall.c`; HW-14, since a drive's INQUIRY cannot be made to carry a newline; HW-16, no second drive; HW-18, which Linux should never print. Every remaining row names its statement in the lap.
- **`STATUS.md`:** round 44 open with lap 1 held; the four status lines whose rows closed (`overread-bounded`, `subchannel-pregap-varies`, `unsent-flag-rows`, `suite-timeouts-at-default`) leave with them.
- **The reference disc's run README is corrected in place and dated** (`28ac0fce`): the drive's speed differs by session, not by disc.
- **The golden reference and the interrupted sample, regenerated for lap 1's `Handshake:` line**, were generated by `08894d8a` and committed in `11f1cfc9`; regenerated once the lap was released, they were **generated by `a331c413`** and **committed in the commit carrying this sentence**.

**The reference disc's Full run on `.36` filed, with `.35` beside it, through Platterpus 0.7.132, 2026-12-01 from 09:27:52Z** (`docs/rig-2026-12-01-ed95bf2/`, evidence `0237474`). Our owner ran it before round 44's opening lap.

- **The run did not pass:** pass 656, fail 2, unreachable 1. Both failures are Platterpus's `expect-ctdb whole` on track 5's CTDB minority entry, as in round 42's runs.
- **Every rip read cleanly:** all 36 rip logs end `Ripping errors: 0` with no read stalls, verify with `-Y`, and say `released build`. Platterpus's album audit reached ok all 10 times; in round 43 it failed 8 times, on `-- NOT a released build`. Their 74 chase logs each verify, once split out of the four files that join them.
- **`.36`'s lines on this disc:** `Drive speed:    5.7x to 14.0x`. The run's README first read this, beside the damaged disc's `16.4x to 40.0x`, as the drive's answer differing by disc; dumbass reading compared two discs and not two dates. Corrected the same day: the reference disc drew 40x too, on 2026-11-25 and 26. The drive's own capabilities page moves with it, 14x or 40x per session and never within a run (HW-12). The bare `Preemphasis:   none detected` is on every track (HW-23), and `-E`'s rip prints `none detected (deemphasis forced)`.
- **Tracks 3 and 5 follow the drive's speed state (HW-25, new):** no read of 106 here was `C96464AB`, and all 8 `--reread-until-accuraterip` loops ended at the repeat limit, where `.35` kept it in 12 of 15 loops on 2026-11-25 and 26. Across every filed run, at 14x track 3 reads its matching `59D352DD` often and track 5 its `C96464AB` almost never; at 40x the reverse. `.35` at 14x reads as `.36` does, so the build does not explain it.
- **Track 3:** `59D352DD`, which AccurateRip matches, was kept 8 times. On 2026-11-26 none of 158 reads matched.
- **Track 9's pregap is undecided in all 36 rip logs** (HW-6).
- **The cache table gains its fortieth row**, 363.0 ms uncached and 1.5 ms cached, and its tallies are recounted.

**HW-24 opened: the drive's SATA link.** It holds an unconfirmed lead, relayed on 2026-12-01 from the owner's claude-code-skills session: a private kernel capture shows the BDR-209D dropped off its SATA link about hourly on 2026-11-21. No run filed here falls in that window. Our filed evidence holds one kernel line about the link, the C2 probe's `ata2: SATA link up` 92 s into the silent read of 2026-11-11 (HW-20). The row asks that a link fault be ruled out before a read difference is put down to the disc.

**The first run of `.36` filed: the damaged disc again, through Platterpus 0.7.132, 2026-11-30 from 23:16:46Z** (`docs/rig-2026-11-30-ed95bf2/`, evidence `6355850`). It ran outside round 43's laps and before round 44's.

- **The run did not pass:** pass 159, fail 1, blocked 518. Platterpus's six-hour wait ran out on its securing pass, as on 2026-10-21 and 2026-11-29.
- **The album pass read all 18 tracks:** `Ripping errors: 2160 (2160 paranoia skips)`, 10 of 18 verified and 7 on one frame only. The skips fall on track 17 (1) and track 18 (2,159: 1,000 positions and 1,159 dropped).
- **`.36`'s new lines on a drive for the first time:**
  - `Drive speed:    16.4x to 40.0x declared by drive (GET PERFORMANCE), not measured` (HW-12).
  - The bare `Preemphasis:   none detected` on all 18 tracks, which says the sub-code read now made on every track ran and reported none (HW-23).
  - No `Pregap sample peak:` line, since track 1 starts at LSN 0.
- **PP-16 closes.** The securing pass's log now ends signed, with `Rip completed:  no (interrupted by SIGTERM, 7 of 18 tracks)` and `Interrupted at: track 18, mid-read`, and verifies with `-Y`. Its record, exit 143, was collected after it finished at 05:18:03Z: Platterpus 0.7.132 waited for cyanrip to exit, as our round 43 lap 5 S13 asked.
- **HW-22 still lacks the stop's time:** the bundle carried no app log, so when the signal was sent is not in it.

**`+platterpus.36` published on beta at `ed95bf2`**, on our owner's word of 2026-11-30, *"yes publish .36 on beta"*. Ledger row 51 puts it on beta under round 43, and the manifest resolves beta to it; stable stays `.35`. Round 44 reviews it with Platterpus's 0.7.132.

- **The candidate's suite**, run by `tools/record-release-suite.py` in a fresh worktree, passes 205 of 205 with one run header (`docs/release-evidence/ed95bf2-suite.txt`).
- **Its `git archive` build, declared released,** names itself `platterpus-fork-ged95bf2` and prints `-- released build` with `(declared at build time, not verified by cyanrip)` beneath it. It rips `tests/fixtures/cdda.nrg` with `Ripping errors: 0` and verifies the log with `-Y`. A copy with one digit of `Accurip v1:` changed fails with exit 2.
- **`ed95bf2` is the commit our round 43 laps 5 and 7 named** as `.36`'s, the merge of #147, whose derived files are generated by `93422c96`. Its compiled-in handshake reads round 43 lap 3, the newest lap at that commit.
- **`STATUS.md`** moves its release lines: `.36` released, `.37` next, and the next run is `.36` with Platterpus's 0.7.132.

**Round 43 is closed `GO`/`GO`**, on our lap 7 and Platterpus's lap 6 (`docs/handshake/inbound/round-43-lap-06.md`), approving `.35` at `1280aa4` with their 0.7.131. Lap 7 is released under our owner's standing word of 2026-11-03, since the close moves no pin: their `FORK_PIN` was already `1280aa4`.

- **Their lap 6** lands S18's version byte-identical to ours, so all four shared documents agree at `platterpus@e559c5a` and G4 is met. It accepts lap 5's four `.36` forms for round 44, and our ask to collect a ripper's files only after it stops, for their 0.7.132.
- **Their correction holds, checked against the filed app log:** the `03:18:21` line is their sleep lock's child (`log.txt:9614`), so our lap 7 accepts it.
- **Lap 7** reads G1 to G5 met, meets every close condition the round set (S6 to S10), and carries the round summary.
- **Round 44** opens with our lap 1 on `.36`, with their 0.7.132, once `.36` is published. Both gates move to protocol 11 then.

The golden reference and the interrupted sample, regenerated for lap 7's `Handshake:` line, were generated by `8a660e5c` and committed in `41d52e21`; regenerated after lap 7 gained the fields the gate closes on, they were **generated by `e0cff64b`** and **committed in the commit carrying this sentence**.

**The damaged-disc run's README corrected, on Platterpus's round 43 lap 6 S7.** Dumbass filing of 2026-11-30 read their app log's `03:18:21 … (child terminated)` as cyanrip exiting. It is `platterpus.sleep_inhibit`, their sleep lock's child (`log.txt:9614`), and our lap 5 S12 repeated it. What the log shows is the log and record collected at 03:17:00, 128 s after cyanrip's host-side wrapper exited, with the log still unfinished; no line says when cyanrip exited. The README is corrected in place and dated, and HW-22 and PP-16 say the same.

**Round 43 lap 5 sent**, and Platterpus's lap 4 filed (`docs/handshake/inbound/round-43-lap-04.md`). Lap 5 is released under our owner's standing word of 2026-11-03.

- **Their lap 4** reads G1, G2, G3 and G5 as met, their 0.7.131 published on 2026-11-30, and moves round 44's run to their 0.7.132, since 0.7.131's script accepts only `.35`. It pre-commits `GO` once G4 is met.
- **Lap 5 sends `seam-commands.md`'s hash** from `.36`'s build, `4ffe9d77…a307`, for them to land S18's three files byte for byte, which is G4.
- **Two corrections.** Lap 1 S14's record field is `preemphasis`, not `preemphasis_source`. Their account of the damaged disc's securing pass had it on track 17 and writing no record: it was on track 18, and its record was collected about 80 s before it exited, so whether it wrote one is not known.
- **For round 44,** lap 5 asks them to accept or amend four forms `.36` prints that no lap wrote out (S6), and to collect a ripper's log and record only after it exits (S13, PP-16).
- **Our intake** fails their lap 4 on two checks, both on our own landing of v11 after they wrote it. We read it anyway, as round 41 did after `1989c762`.

The golden reference and the interrupted sample, regenerated for lap 5's `Handshake:` line, were **generated by `b20a92ab`** and **committed in the commit carrying this sentence**.

0.9.4-rc3+platterpus.36 — 2026-11-30 — **beta**
===============================================
**For users:**
- `Ripping errors:` names what it counts, as in `8 (4 frame reads with errors, 4 paranoia skips)`, and one encoder failure under `-K` is counted once, not twice.
- A disc MusicBrainz has no usable release for stops at exit 64, where it stopped at 1, and no MusicBrainz stop is counted as a ripping error.
- A `--diagnostics` path that cannot be written is refused before the drive opens, at exit 64, where it was found only after the rip.
- The progress line's estimate is labelled `rest of rip read once`, where it said `ETA`; new log lines give the read speed the drive declares (`Drive speed:`) and the peak level of the audio before track 1, which the rip does not keep (`Pregap sample peak:`).
- The CUE sheet leaves out a data track `-X` skipped, and Targa, JPEG 2000, Sun Raster and JPEG-LS covers are saved under their own extensions; a cover that cannot be saved, such as HEVC, is refused before the log opens.

**Released on the beta channel at `ed95bf2` on the owner's word of
2026-11-30**, *"yes publish .36 on beta"*. Round 43, which approves `.35`, closed
`GO`/`GO` that day; `.36` is round 44's to review, with Platterpus's 0.7.132.
Stable stays `.35`.

**`STATUS.md` says `.36` is built and not yet published**, that our tree holds protocol v11's three documents, and that Platterpus's 0.7.131 meets round 43's G3.

**The dependency map regenerated for `.36`**: the version, and valgrind's two new uses. It was **generated by `93422c96`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for `.36`** (`docs/golden-reference.*`, `docs/sample-interrupted.*`), with its new lines: the qualifier beneath `Handshake:`, `Drive speed:    unknown (image)`, `Preemphasis:   none detected (TOC; subcode not read)` and track 1's `Pregap sample peak:`. They were **generated by `93422c96`** and **committed in the commit carrying this sentence**.

**`PROVIDER-CONTRACT.md` regenerated for `.36`**: its P2a progress row is back (US-43), P2b describes the `CD-TEXT:` lines (S17), and every new and changed line is in its section. It was **generated by `93422c96`** and **committed in the commit carrying this sentence**.

**Protocol v11 and its two documents land in our tree** (US-45), as our round 43 lap 3 S5 sent them: `PROTOCOL.md` v11 and `seam-rules.md` v10 byte for byte, sha256 `31057b3c…0bfe8` and `505ba476…c1fb1`.

- **`seam-commands.md`'s generated block** comes from `.36`'s build, `g055e269`, as lap 3 said it would. Its rows were already the draft's, so the one changed line is the block's header, which named `.27` and called three rows drafted. Its sha256 is `4ffe9d77452b78f51d4cc6808914674ca95621584d6b94cd3c1b8c779ff9a307`, for our next lap to send.
- **The gate stays at 10.** Under v11 §19 neither side implements 11 until the files are byte-identical in both trees, as `1989c762` held 9 for v10. Until Platterpus lands the same three files, `tools/seam-sync-check.py` reads them as disagreeing.
- **`docs/handshake/draft-shared-v11/` is removed.** Its `CHANGES.md` stays in history at `055e2698`, where the laps that cite it can find it.

**`+platterpus.36` is built: every wording round 43's laps 1 and 3 promised, in one build.** Platterpus's 0.7.131, tagged `v0.7.131` at `platterpus@b1b9a393` on 2026-11-30, reads them (round 43's G3). It is not yet published; `release-manifest.json` names it only once its artifacts agree.

- **Counts and exits** (lap 1 S5 to S9):
  - **`Ripping errors:` names every part**, as S7 lists them: `1 (1 argument refused)`, `1 (1 cover art load failed)`, `8 (4 frame reads with errors, 4 paranoia skips)`. `.35`'s word `including` is gone.
  - **`disc lookups failed` keeps its place and never prints** (S8): its one source left, AccurateRip's lookup, never returns an error (`src/accurip.c:284-433`).
  - **One encoder failure under `-K` counts once** (S9, US-41): `Ripping errors: 1 (1 encoder failed)`, where `.35` said 2.
  - **MusicBrainz stops are not ripping errors** (UX F2): a disc it does not know, or knows only as a stub, exits 64; a lookup that got no answer exits 1. Each says `Ripping errors: 0`.
  - **An unwritable `--diagnostics` path is refused before the drive opens** (UX F16), exit 64, with the reason and what to do. Our own golden-reference tool put its record inside the folder `-D` creates and broke on it, so the record now sits beside that folder. Platterpus's runs pass a bare name and start cyanrip in the rips root, which exists (`platterpus@00108323:src/platterpus/adapters/cyanrip_backend.py:456-468`, `:561`).
  - **US-30:** `CDIO returned invalid track N end LSN` now tears the context down. Memcheck finds 0 bytes lost, where `.35` lost 651,920.
- **Log lines:**
  - **S10:** the four album loudness rows say `unknown (no audio track finished)` when none did.
  - **S11:** the progress line's `ETA` becomes `rest of rip read once`, and the line redraws at most every 250 ms, once more on an interrupt.
  - **S12:** `Drive speed:` follows `Speed:`, from the drive's GET PERFORMANCE answer, or `unknown (image)`.
  - **S16:** each of the four media-query stops says the drive stopped answering.
  - **S54:** a qualifier beneath `NOT a released build` says why.
  - **S60:** `Appended:` and `Prepended:` count samples, and `Pregap sample peak:` gives the span before track 1 that the rip does not keep.
  - **S14:** `Preemphasis:` gives both sources in six forms, and the record's `preemphasis` gains `both`.
- **The CUE sheet and covers:**
  - **S13:** an undecided pregap gets `REM PREGAP_UNDECIDED "94 or 95 frames"` before its `INDEX 00`.
  - **US-46:** a data track `-X` skips is left out of the sheet.
  - **US-49:** a metadata key's `REM` keeps its letters, in capitals, its digits and `_`, and writes any other byte as `_`.
  - **US-54:** Targa, JPEG 2000, Sun Raster and JPEG-LS covers save as `.tga`, `.j2k`, `.ras` and `.jls`, byte-identical to their sources.
  - **US-29:** a cover no muxer can save, such as HEVC, is refused at load, before the log opens.
- **Lookups and arguments:**
  - **S26 and S27:** a failed AccurateRip lookup prints one line, with no lone `!`, and its log says `error`.
  - **US-42:** the lookup's error buffer starts empty, and a failed `curl_easy_init()` says so.
  - **US-55:** `-f`'s scan stops where its frame would leave the buffer; valgrind found 0 errors where `.35` read past it.
  - **S5 and S6:** `--overwrite-existing` is accepted and does nothing more than every rip already does.
  - **US-47:** `--prefer-disc-isrc`'s help says the disc's ISRC must be valid ISO 3901.
- **The provider contract:**
  - **US-43:** its generator reads struct-member buffers and formats that end in a length macro again, so P2a has the progress line's row back, and P5 keeps `Frame read failed at LSN %i!` and three more rows the old rules lost.
  - **S17:** a new P2b section describes the `CD-TEXT:` lines, from the `.toc` fixture.
- **Not run on a drive:** the pregap peak's read (HW-21), the sub-code read now made on every track (HW-23; reverting it fails no test, since no image has a sub-code), `Drive speed:`'s drive forms (HW-12) and the media-query stops. A green suite says nothing of them.
- **Forms no lap has written, for our next lap before `.36` ships:**
  - `Encoder errors:` when a track failed after another was encoded, and when whole and partial tracks both failed.
  - `Drive speed:`'s `not declared (GET PERFORMANCE answered with no descriptor)` and its single-value form.
  - `-I` printing `Appended:` and `Prepended:` lines for silence it never writes.
- **The jab.** Dumbass lap 1 S14 told Platterpus *"the record's `preemphasis_source` gains `both`"*, a field that has never existed. The field is `preemphasis`, `both` went there, and our next lap corrects the name.
- **How it was built.** Four sessions built it in four slices from `b11ce043`, each change revert-proved one at a time. Their 34 commits are cherry-picked here in order, without their regenerated files. Seven conflicts were each two additions, joined.

**The records for `.36`'s build** (its version is set in the next commit).

- **Eighteen open items close:** R41-2, R41-3, R43-1, R43-2, R43-5, US-21, US-29, US-30, US-38, US-42, US-43 and US-46 to US-50, US-54 and US-55. HW-21 and HW-23 keep the two drive reads `.36` adds, which no image reaches.
- **US-32** names what `.36` builds of round 42's choice, and **US-45** says v11 lands in our tree with `.36`.
- **`KNOWN-ISSUES.md`**'s double count under `-K` says it is fixed, by `b3c14fa1`.
- **Upstream reports 33 and 34** now say what the fork did, and `issues-to-file.md` is regenerated from them. Filing them stays our owner's (OW-8).
- **The jab.** Dumbass session that filed #145 added HW-22 and left `STATUS.md`'s hardware line at HW-21. It now reads HW-1 to HW-23, slice D's new row having taken 23.

**Every pin at its newest release again, on our owner's word of 2026-11-30** (`docs/DEPENDENCY-PLAN.md`, *Again on 2026-11-30*): *"Make sure you are running on the most up to date, secure, and stable release of all dependencies."*

- **Moved,** each out past the three-day wait: setup-uv v10.4.0, setup-msys2 v2.34.0, uv 0.13.10, ruff 0.17.6, zizmor 1.33.1 by hash, and the Windows build's FFmpeg n9.1. FFmpeg n9.0.3, of 2026-11-28, is inside the wait and older than n9.1 anyway.
- **The jab.** Dumbass sessions of the last three weeks let the weekly `Dependencies` check go red on 2026-11-09, 11-16 and 11-23 and moved nothing it named.
- **What it does not read.** It named setup-uv, setup-msys2 and uv, and reads neither ruff, zizmor nor the Windows build's sources pinned by commit. So ruff 0.17.6 and FFmpeg n9.1 were found by hand, and OW-11 now carries that.
- **Checked here before the push.**
  - zizmor 1.33.1 finds nothing in the workflows.
  - ruff 0.17.6 passes `tests/python_lint.py`'s 72 files.
  - Every FFmpeg encoder, muxer, demuxer, parser, filter and protocol the Windows build enables is in n9.1 as in n9.0.2. `singlejpeg`, a muxer neither has, draws configure's warning in both; it is unchanged here.
  - The Windows build itself is CI's `mingw` job's to show.
- **Not moved:** the Linux jobs build against Ubuntu 24.04's packages, and none of FFmpeg 6.1.1, libcdio 2.1.0, libcdio-paranoia, curl or OpenSSL had an update pending for 24.04 on 2026-11-30.

The dependency map (`docs/DEPENDENCIES.md`, `sbom.cdx.json`) was regenerated for the new pins. It was **generated by `6c1f9c5e`** and **committed in the commit carrying this sentence**.

**A Full run of `.35` on the damaged disc filed and read** (`docs/rig-2026-11-29-1280aa4/`, evidence `77ec2f8`, 14 files and rows). Our owner ran it on 2026-11-29 from 02:13:25Z, outside round 43's laps.

- **The rip read all 18 tracks.**
  - **Errors:** `Ripping errors: 2748`, all paranoia skips.
  - **AccurateRip:** 11 tracks verified, and tracks 12 to 18 matched on one frame only.
  - **Against `.26` on the same disc,** 2026-10-21: 10 tracks verified and 2,106 skips then.
- **The run did not pass.** Platterpus's six-hour wait ran out on its securing pass.
  - **Its log and record were collected before the ripper exited:** about 80 s before, by their own app log. So the securing log has no footer and fails `-Y`, and its record is missing (PP-16).
  - **How long cyanrip took to stop on that disc** becomes HW-22.
- **The record's positions behave as round 43 lap 3 S11 says,** on a drive. Track 18's 2,622 skips are 1,000 listed and 1,622 dropped, and track 17's 124 entries cover 63 sectors.

**Round 43 lap 3 sent**, and Platterpus's lap 2 filed (`docs/handshake/inbound/round-43-lap-02.md`). Lap 3 is released under our owner's standing word of 2026-11-03.

- **Their lap 2 accepts everything lap 1 asked:** every `.36` wording, S4's order of releases, R1's amendment, R11, and S62 as given. It reads G1, G2 and G5 as met.
- **Lap 3 confirms each wording and adds two fixes for `.36`:** US-54 and US-55.
- **Lap 3 sends S18's shared version.** `PROTOCOL.md` v11 and `seam-rules.md` v10 are final by hash. `seam-commands.md` is final but for the rows `.36`'s build writes, so its hash comes with `.36`.
- **The v11 draft takes their lap 2's cell** for the `.log`'s `Album:` row. Its *does not do* no longer lists an R1 amendment it now carries, and says no checker enforces the README rule's row until both sides say how a row names the correcting commit.
- **Their S15 renumbered R229's two seam rules** onto S-17 and S-18, which v9 already holds. Lap 3 corrects them to S-19 and S-20, in the words their own laps proposed.
- **Their S29 asked whose two oddities in their damaged-disc report are.** Lap 3 answers from our record's definition:
  - **1,000 against 2,076:** `error_positions` keeps 1,000 positions and counts the rest in `error_positions_dropped`.
  - **Repeats:** the list holds one entry per paranoia report.

**Upstream reports 34 and 35 drafted, each run on a build of upstream's `648b1dd`** (`docs/upstream/defect-reports.md`; UP-3 and UP-4 close into OW-8). Filing them is our owner's.

- **34, a cover saved under its codec's name.**
  - **Upstream.** It saves a JPEG XL cover as `Front.jpegxl`, which none of FFmpeg 6.1.1's 189 muxers takes. The rip stops before its first track with `Unable to init lavf context: Invalid argument!`, exit 1, under `-o wav` and `-o flac`; a PNG cover rips.
  - **Ours** has saved it as `Front.jxl` since `7eb7f28d`.
- **The same fallback does it to four more covers, and ours still has it (US-54).**
  - **Upstream and ours alike.** Targa, JPEG 2000, Sun Raster and JPEG-LS covers become `Front.targa`, `Front.jpeg2000`, `Front.sunrast` and `Front.jpegls` and fail the same way. Reproduced here with a Targa cover.
  - **The jab.** Dumbass session of 2026-11-16 taught the list the one codec it tripped over, and left the fallback that names four more the same way.
  - **The extensions.** On a patched upstream build, `tga`, `j2k`, `ras` and `jls`, which FFmpeg's image muxer lists, save each cover byte-identical.
  - **The report's label.** It calls the fork's fix partial, under a third label, `Fixed in the fork in part:`, which the generator now renders with its own footer.
- **35, `-f`'s search.**
  - **Offset 0.** At `-P 0`, upstream never tests an offset of 0. Of the 7,054 checksums its first pass over track 1 tests, 6,467 map to every offset from -3527 to +2940 but 0. So an entry matching at 0 ends `No track was long enough, unable to find drive offset!`, exit 1, while one at +6 is found.
  - **A sheet numbered from 3.** Upstream prints `Loading data for track 2...` and reads sector -44857 until killed, a SIGINT notwithstanding.
  - **Ours** is fixed in `8610f3c1`. The same change applied to `648b1dd` by hand finds +0 and +6 from both sheets.
- **Found on the way, in neither report.**
  - **An over-read.** The search reads up to 2,348 bytes past its buffer for an offset above (radius - 1) x 588 samples, which valgrind reports in both trees (US-55, UP-7).
  - **Zeros.** At its default paranoia level, upstream reads frames 1 to 599 of each track of these images as zeros. That is consistent with report 8, not diagnosed, so every upstream `-f` run used `-P 0`.
- **The records.**
  - **`SETTLED.md`** gains a row for each report that fails if either tree changes that code, probed both ways.
  - **The counts.** The upstream README, `carried-patches.md` and the issues-file row count thirty-five. `issues-to-file.md` is regenerated.
  - **The open items.** OW-8 and `STATUS.md` count 24 to 35.

**`Lap statements are well formed` gets 240 s.** CI's macOS runner killed it at 120.04 s on PR #142. On `platterpus-fork`'s head the same morning it passed there in 88.52 s.

- **The runner, not the test.** The failing job ran 1.36 times slower throughout: `Settled facts` took 78.8 s there against 57.8 s.
- **The test had not grown on macOS:** 95.3 s on 2026-10-29, 88.52 s on 2026-11-26.
- **Here** it is 31.4 s alone and 71.9 s in the full suite.
- **Recorded** beside the test, and as a known failure in the steward's table.

**Round 43 lap 1 released** (`docs/handshake/round-43-lap-01.md`), on our owner's word of 2026-11-26, *"Do all recommended. Fold all into this round and release when ready"*. It is sent when its pull request merges green.

- **Before release it took two fixes for `.36` from the outside audit.**
  - **S60 proposes a new `Appended:`/`Prepended:` wording**, `667 samples of silence (2 frames past the last audio sector, not read)`, to sit beside the `Pregap sample peak:` line.
  - **S61 adds the CUE key fix**: a key byte outside `[A-Za-z0-9_]` is written as `_`, the set Platterpus's `REM` reader takes.
- **S4 answers Platterpus's order of releases**, relayed by our owner on 2026-11-26.
  - **Agreed through step 5:** 0.7.131 mid-round once the wordings settle; `.36` built last and published after it.
  - **Not agreed: steps 6 and 7.** Under R8 point 3 the Full run on `.36` with 0.7.131 is round 44's run, not round 43's close.
  - **Not yet true:** their readers do not yet take S60's `Appended:` in samples.
- **Its inbound line reads their `main` at `e306a43f`.** Their side already prepares its lap 2 from the published lap: `03a920cf` fixes their audit's wording for S52, and `2aa94982` tests S13's and S14's forms.

**US-34 closed: the rest of the outside audit log read against the tree.** 273 points: 171 done, 33 already done, 44 still holding, 4 wrong, 12 Platterpus's and 9 not checkable from here. Of those still holding, most were already rows. Seven rows are new:

- **US-49** and **US-50**, two of ours, go into round 43 lap 1 for `.36`.
  - **US-49.** A metadata key reaches the CUE sheet raw, so a quote or newline in an `-a` key breaks its `REM` line. Reproduced on the current build.
  - **US-50.** `Appended:` says `2 frames of silence` for 667 samples, and the earlier of those two frames is mostly disc audio.
- **US-51 to US-53:** the ReplayGain peak tag, untimed tool calls, and the libcdio-paranoia minimum.
- **OW-12** and **OW-13**, for the owner: stale repository settings and four process questions.
- **UP-5** and **UP-6:** upstream's copies of US-49 and US-50.

Two of the audit's points were wrong:

- **`Rip completed:` divides by the disc's track count by design.** Platterpus reads it as the disc total (`platterpus@728d4f9e:src/platterpus/parsers/cyanrip_log.py:2814-2821`).
- **Running the black-box sweep beside other tests (A1)** was declined on 2026-11-16.

Dumbass us left `docs/history/README.md` pointing at PP-15 for a day after closing it. It now says where the answer is.

**Our owner's drive checks of 2026-11-26 filed** (`docs/rig-2026-11-26b-drivecheck/`, evidence `1d7f47e`, 9 files and rows).

- **US-44 closed, not ours.** Alone on the reference disc, `.35`'s `-I -N` took 18.7 s and named no wait. The minutes of 2026-11-25 were a drive `cd-paranoia -A` was timing at the same time.
- **HW-20.** Its silent solo read did not recur; what held the earlier ones is still not known, and the ripping container has no `strace` for a trace.
- **R43-4.** The kernel's door lock setting reads `1`, on a drive that can lock its tray.
- **`STATUS.md`'s next run** is `.36`'s, for round 44.

**US-20 closed: the README states ReplayGain's memory as measured.** A 74-minute image of white noise, FLAC's worst case at 725 MB of output, ripped from `.35`'s source peaked at 905.3 MiB resident at the defaults and 161.6 MiB with `-K` (`ru_maxrss` of the cyanrip process). `SETTLED.md`'s resource row gains the method it lacked; US-20's other lead was closed on 2026-11-25.

**Round 43's second run filed and read** (`docs/rig-2026-11-26-1280aa4/`, evidence `ebedeac`, 228 files and manifest rows). It is our owner's second Full acceptance of `.35` through Platterpus 0.7.130, on 2026-11-26 from 00:58:46Z.

- **The verdict.** Step for step the first run's: pass 531, fail 8, unreachable 128. Every failure is again Platterpus's audit on `-- NOT a released build` (R43-13).
- **Track 3 differs.** No read of 158, 112 of them Platterpus's re-reads of it alone, is matched by AccurateRip v1 or v2. Their CTDB repair rewrote it in all seven whole-disc rips, where the first run read `59D352DD`, which AccurateRip matches, in two.
- **Track 5.** `--reread-until-accuraterip` kept `C96464AB` in all 7 of its loops.
- **The records.** The cache table gains its thirty-ninth row, and HW-6, HW-19 and `STATUS.md` count both runs.

**US-36 closed: `docs/README.md` now describes the `evidence` branch**: what it holds, how it is indexed, how it changes and how to read it. The branch keeps no root README, deliberately: every file there has a manifest row only the filing tool writes, and a root file would be the one without one.

**US-39 closed: the steward says why its one re-run differs from Platterpus's never.** Ours is deliberate: a re-run here only diagnoses and never stands in for a fix. Two known failures here kill a job before any test runs, no `macos` runner and the package mirror's timeout, which no fix in this repository reaches (`.claude/skills/steward/SKILL.md` rule 4).

**Held round 43 lap 1 folds in every item we recommended** (S56 to S61), on our owner's word of 2026-11-26, *"Do all recommended. Fold all into this round and release when ready"*.

- **US-37, the week review's three process points.** Point 1 is already R8 point 3 (S57). R1 is amended so close conditions are fixed when lap 1 is sent and grow only by both sides' word (S58); it had been overridden in rounds 25 to 28, 35, 38 and 41. A new R11 says a request the operator gives both sessions names its builder (S59). Both go into the v11 draft, with `CHANGES.md` rows P7 and P8, its line references remapped by diff and the draft's hash updated.
- **US-21, `Pregap sample peak:`.** It is a part-2 wording for `.36` (S60), in G3. Platterpus's `624835a7` already reads it, and HW-21 is new for a disc that has such a span.
- **US-30, US-43 and US-29.** These are part-1 work for `.36` (S61): a missing teardown, the contract's progress-line row, and an HEVC cover tested and, if it cannot be saved, refused before any read.
- **The close.** S62's G2 and G3 grow by those asks, and the close and Diagnostics move to S62 to S73.

**Held round 43 lap 1 proposes US-48's fix for `.36`, not round 44** (S54), on our owner's question of 2026-11-26, *"Why wait, why not put it in this lap / round since it's not released yet?"*. Neither reason for waiting held. Platterpus's R249 settles which builds print the arm. A renamed arm would need their reader first, but a qualifier beneath it does not: every Platterpus since round 10 folds an indented parenthetical into the line above. So `.36` keeps `-- NOT a released build` and prints beneath it `(not declared at build time; whether this commit was published is not checked by cyanrip)`, or `(declared at build time, withdrawn: git reported changes in the tree)`. S54 joins G2, and the v11 draft's §7 and §19 say so (`draft-shared-v11/CHANGES.md` P6, its line references and `PROTOCOL.md` hash updated).

**The round 43 run README's unreachable count, corrected, dated**: 127 of its 128 `unreachable` steps are Platterpus's A/B sections, and the 128th is the offset refusal (L625), which this drive cannot reach. It lands now because `tools/evidence.py verify-rows` holds a README to its filed bytes only in the pull request that adds its row, #140.

**The golden reference and the interrupted sample regenerated for held round 43
lap 1's reading of its run**: their `Handshake:` line is unchanged, and the build tag moves.
They were **generated by `b1705233`** and committed in `96520a12`; regenerated after the lap noted Platterpus's R249, they were generated by `fe47b905` and committed in `aa5c7059`; regenerated after the lap proposed US-48's qualifier, they were generated by `b7f11ec1` and committed in `f1a41f9e`; regenerated after the lap folded in our owner's items and read the second run, they were generated by `d35d9d91` and committed in `04460101`; regenerated after the lap read our owner's drive checks, they were generated by `dbd6a24d` and committed in `759e736d`; regenerated when the lap was released, they were generated by `28ccd0c0` and committed in `c319e57b`; regenerated after S4 answered Platterpus's order of releases, they were generated by `5d913e98` and committed in `57168daa`; regenerated for round 43 lap 3, they were **generated by `b5be1509`** and **committed in the commit carrying this sentence**.

**Held round 43 lap 1 reads its run** (S48 to S55), since it is not yet sent: what `.35` read, the eight failures of Platterpus's album audit on an undeclared build of their own production target, the ask which half they change, our US-48, and G1 as we read it, met. The close and Diagnostics move to S56 to S67; nothing outside the lap cites them. S38 no longer calls the 2026-11-25 read another disc.

**Round 43's run filed and read** (`docs/rig-2026-11-25-1280aa4/`, evidence `6451c5c`, 203 files and manifest rows): our owner's Full acceptance of `.35` through Platterpus 0.7.130 on the reference disc, 2026-11-25 from 20:24:17Z, 17 rips.

- **It did not pass**: `pass 531, fail 8, unreachable 128`. 127 unreachable steps are Platterpus's A/B sections, skipped because their pin and build under review are both `1280aa4`; one is the offset refusal this drive cannot reach.
- **All eight failures are one check of Platterpus's failing a build Platterpus made.** Their production target builds the approved pin without our manifest's `-Ddeclare_released=true`, on purpose (`platterpus@d15c0fff:tests/test_fork_source.py:1421-1423`, `:1577`), so all 17 logs print `-- NOT a released build`. Their 0.7.130 audit then fails it as *"built from an open round"* (`src/platterpus/rip_audit.py:260-266`). Round 42's 42 `.35` logs, built through their review target, print `-- released build`. Dumbass audit failed its own app's production build and blamed the round, which the shared `PROTOCOL.md` §7 rules out (`:1117-1124`). R43-13 asks which half they change. **Platterpus chose while this was being written:** their `23f790db` (R249), on their `main` and not yet released, builds both their pins as our manifest says; held lap 1's S53 now asks which release carries it, and whether the audit's reason changes with it.
- **Nothing in it is a defect in `.35`.** All 17 logs verify and end `Ripping errors: 0` and `Read stalls:    none`. Section F verifies 13 tracks from reads and track 3 by their labeled CTDB repair. Repeat rips 2 and 3 verify all 14 from the drive's reads. `--reread-until-accuraterip` kept `C96464AB` for track 5 in 5 of its 8 repeat loops.
- **Ours, US-48.** `NOT a released build` says more than an undeclared build knows. Platterpus reads any arm containing `released build` as released, so a new wording waits for round 44.
- **The records it moves.** `KNOWN-ISSUES.md`'s cache table gains its thirty-eighth row (237.8 ms / 1.6 ms, beside `cd-paranoia -A`'s 137). OPEN-ITEMS HW-6 and HW-19 add this run, and R43-13 and US-48 are new. `STATUS.md` names the two rig checks still owed.
- **Corrected: the drive-setup README of 2026-11-25 called the reference disc "a disc other than the reference disc".** Dumbass session, ours, wrote that without comparing a single ID: round 42's logs carry the same disc ID, CDDB ID and AccurateRip ID. The README has a dated correction, HW-20 says so, and held lap 1's S38 no longer repeats it.
- **The new README's unreachable count is wrong as filed:** it says all 128 are the A/B sections; 127 are, and the 128th is the offset refusal (`STATUS.md` and held lap 1's S48 give it right). Its dated correction comes in the next pull request: `tools/evidence.py verify-rows` holds a README to its filed bytes in the pull request that adds its row, which CI's `evidence` job caught here and our local suite does not run.

**The golden reference and the interrupted sample regenerated for held round 43
lap 1's update**: their `Handshake:` line is unchanged, and the build tag moves.
They were **generated by `5333f117`** and **committed in the commit carrying this sentence**.

**Round 43 lap 1, still held, brought up to date**, as an unsent lap may be (our owner, 2026-11-25).

- **Their readers.** It credits Platterpus's `c760697f`, which reads every part-2 wording the lap writes out (S4, S7).
- **The shared draft.** It cites `docs/handshake/draft-shared-v11/` (S18).
- **C2.** It answers their F10 with HW-1's comparison (S28).
- **Two more for `.36`.** It adds US-46 and US-47 (S5).
- **The list.** It counts US-5's close: 73 rows remain, with US-46 and US-47 added (S42, S43).
- **Their `main`.** It re-reads it at `4021f95c`.

**A draft of the next shared-document version is in `docs/handshake/draft-shared-v11/`**, for round 43's lap 1 to cite. It is a draft, never a copy of the shared files in force.

- **`PROTOCOL.md` v11.** The change history is marked as an appendix, keeping §10 to §18's numbers, which both sides' tooling finds versions by. It adds §19 for v11, and the agreed rule for correcting a filed README.
- **`seam-rules.md` v10.** Platterpus's two proposed seam rules, quoted from their laps.
- **`seam-commands.md`.** `.36`'s `--diagnostics` and `--overwrite-existing` rows, our two `?` cells in §2a, and the stale `--prefer-disc-isrc` row.
- **Undecided, as `CHANGES.md` says:** the README rule's manifest mechanics under HR-2 point 4, and the `.36` rows, which only `.36`'s build can confirm.
- **Two defects the drafting found.** Under `-X` the cue names a data track's `.bin`, which is never written (US-46, measured on `mixed.cue`). And `--prefer-disc-isrc`'s help says "always used" of a disc ISRC that is not used when invalid (US-47).

**HW-1: the drive's C2 pointers, set against round 42's reads.** No drive was needed: this compares the C2 probe of 2026-11-24 with round 42's 187 records.

- **Every second the drive flagged is one where cyanrip's reads disagree.**
- **On track 5 the flags fall on CTDB's words exactly.** They mark the very words CTDB's majority corrects, frame and channel: LSN 83430's three bytes are CTDB's three words at 02:24:59, and LSN 83443's are its three at 02:24:72.
- **The reverse does not hold on track 3.** Three of its disagreeing seconds carry no bit, and the words CTDB located there sit in a sector that never carried one.
- **What it does not show.** That the flagged bytes were wrong in the probe's reads, which kept no audio, or that the drive flagged anything during the rips themselves.

**The message-witness gate's floor is 45, not 7** (US-20 c). Of P5's 170 failure messages, 45 are asserted by something in `tests/` or `tools/` today, and the gate let coverage fall to 7 before it complained. It now fails as soon as one of the 45 loses its witness.

**US-5 closed: a superseded track's read time is on record from a drive.** In round 42's first Full run, repeat rip 1 (evidence `fa045e5`), Platterpus's securing pass replaced track 3 (`replaced: true`, `kept_read: securing_pass`). The replacing read's `Kept read began:    2026-11-24T03:07:14Z` is in the securing pass's log, filed beside it and embedded in their record. The first pass had read track 3 at `02:47:25Z`. The list review called this done before anyone had read the field that shows it; now it has been read.

**The golden reference and the interrupted sample regenerated for round 43's
lap 1**: their `Handshake:` line reads round 43 lap 1 OPEN, held.
They were **generated by `1e2fc948`** and **committed in the commit carrying this sentence**.

**Round 43 lap 1, ours, written and held** (`docs/handshake/round-43-lap-01.md`, `READY-TO-READ: no`), on our owner's word of 2026-11-25: *"prepare the next round/lap with no release"*.

- **The round.** It reviews `.35` with Platterpus's 0.7.130, and our owner's Full run on that pair is its run.
- **`.36`, everything it will carry, with every new wording written out (S5 to S18).** It is built during the round and published only after Platterpus's release that reads it, for round 44 to review. That is our owner's schedule; S4 asks for one `.36` in place of round 42's two parts.
- **Their audit.** An answer to each of the seventeen asks of 2026-11-25 (S19 to S36). F1 and F3 go into `.36`, and F4 goes to their R202. F5 is a question first, F6 is done, F14 is declined, and F15 and F16 are accepted.
- **The drive setup log (S37 to S41).** Their cache-check kill is fixed on their `main`, and our `-I` timing waits on a run alone.
- **The shared documents.** One new version (S18), which `.36` needs.
- **The lists.** Our list's sweep (S42), and an ask that they sweep theirs (S44).
- **Unsent laps.** Our owner's word that an unsent lap may be changed, and an ask that their side confirm it (S45, S46).
- **A correction** of our round 42 lap 3 S5's attribution (S47).

**`docs/OPEN-ITEMS.md` swept for round 43's lap 1**, as our owner asked on 2026-11-25: *"clean up both our and platterpus's lists"*. Every one of its 82 rows was read against the tree, and 72 remain.

- **Closed as done (5).** R41-11 is built in `.35`; R43-6 and R43-10 are answered in lap 1; US-40 is our gate on v10; PP-15 has its answer in Platterpus's round 28 lap 6 S34.
- **Folded into other rows (6).** US-41 into R41-3, HW-17 into US-20 and UP-1 into OW-8. R43-11, US-11 and US-35 went into a new row, US-45: the next shared-document version, which `.36` needs.
- **Stale text fixed.** R41-2, R41-3, R43-1, R43-3, R43-4, R43-7, R43-8, R43-12, US-5, US-13, US-19, US-21, US-44, HW-9, HW-13, HW-20, PP-7 and PP-14.
- **Not closed: US-5.** Its candidate log has two `Kept read began:` lines, but nobody has yet read whether the later read replaced the first.
- **HDCD (R43-3) is left to Platterpus's R202.** FFmpeg 6.1.1's `hdcd` filter has no pass-through mode and reports only `HDCD detected: no` in a closing log line, so reading the finished FLAC gives the same answer.

**An unsent lap may be changed**, on our owner's word of 2026-11-25: *"both you and the other repo should be fine to change a lap if it has not been released yet, thats the whole point. it is accepted by me."* That covers a held lap, and a released one on a branch not yet merged. `CLAUDE.md` dropped its *"when unsure, treat it as sent"*, which read stricter than `PROTOCOL.md` §4a. §4a, shared by both sides, already says a lap drafted and never sent *"may be edited or deleted freely"*. Round 43's lap 1 asks Platterpus to confirm their side follows it too.

**`docs/eac-parity.md` rows 6, 21 and 23 now read round 42** (Platterpus's audit F9 and F17). Each row cites its authority instead of restating counts: HW-1 and the rig READMEs for track 3, HW-6 and R43-1 for track 9's pregap, and HW-5 for `Recordable:`.

**The owner's drive setup on Platterpus 0.7.130 is filed**, at `docs/rig-2026-11-25-drivesetup/` (evidence `90006cd`): one app log the owner uploaded with the message *"cd-paranoia ran but didn't report a cache verdict we recognise"*.

- **Why the verdict is unknown.** It was not cd-paranoia's wording. Platterpus gave up on our `-I` at its 300 s limit and ran `fuser -k (SIGKILL) /dev/sr0`, which killed `cd-paranoia -A` mid-test (exit 137) while it was timing the drive our read was using. Dumbass Platterpus killed its own measurement, then told the owner the measurement was unrecognisable (R43-12).
- **Ours.** `-I` spent its five minutes in sub-channel searches: pregaps of 12 to 41 s each, a second search for several tracks, then an ISRC search (US-44). `.35`'s watchdog named each wait on the drive (HW-20).
- **The log's clock is local time, UTC−5,** as in round 42's filed app logs, whose times our READMEs converted correctly.

**Platterpus's audit of 2026-11-25 is taken into the open items**, as round 43's proposals R43-1 to R43-11. It asks seventeen things of us, F1 to F17, at `platterpus@562a5a3f:docs/cyanrip-fork.md:1911`. It is not a lap, so round 43's lap 1 answers it.

- **Checked against our tree.** Every fact it states about our tree holds, with two exceptions.
- **F6 is already done.** It asks us to fix `-f`'s two defects; `8610f3c1` fixed them on 2026-11-16, in `.34` and `.35`. UP-4 is upstream's copy.
- **F1's "94 in 200 of 237 logs" is our own count,** from 2026-10-21. Most of those logs come from builds before `.26`, whose search could place a frame at another sector. No log since `.26` decides 94; EAC's read is the evidence for 94.
- **Folded into existing rows.** F2 joins US-12 and F8 joins US-13. F10 asks nothing.

**Round 42 is closed `GO`/`GO` on `.35`.** Platterpus's lap 6, released by their operator on 2026-11-25, is filed byte for byte from their `main` at `b628344e`.

- **Their verdict.** `GO`, approving `.35` at `1280aa4` with their 0.7.129. Our gate reads round 42 closed.
- **Their pin.** Their `FORK_PIN` moved to `1280aa4` at `79ad1496`, and their 0.7.130, tagged 2026-11-25 at `d15c0fff`, installs `.35` by default.
- **Checked against our tree.** Their claims about it hold: lap 5's 14,909 bytes at `a06c8de`, and `c55c217`, `fa045e5`, `b263e0e` and `f04dac5` on our evidence branch. The G3 folder holds 252 files, and its README's hash matches.
- **Our reports, accepted.** The bundle prune is their R200, for their next release, and the missing album folders their R197. Neither is fixed yet.
- **One slip in their timeline.** It dates our lap 3 at 12:50Z. That is when its last commit was written; dumbass Platterpus read the commit clock, not the merge that sent the lap at 13:53Z (`2a1e7660`). Nothing in the close turns on it.
- **Records.** STATUS, the round table and the open items say so.

**`.35` is on the stable channel**, at `1280aa4`, the build round 42 approved, on the owner's word of 2026-11-25, *"yes move stable to .35"*. Ledger row 50 puts it on stable under round 42. Beta resolves to the newest row of any channel, so beta stays on `.35`, and one row moves both. Nothing was rebuilt. Stable had been `.34` since 2026-11-23. OW-13, which asked for this decision, leaves the list.

**The golden reference and the interrupted sample regenerated for round 42's
close**: their `Handshake:` line now reads round 42 closed.
They were **generated by `b3dedc44`** and **committed in the commit carrying this sentence**.

**Round 42 lap 5, ours, declares `GO` on `.35`**, released on our owner's word of 2026-11-25.

- **Their lap 4.** Its claims hold against the logs and probe bytes we filed.
- **G1.** Met by the second run's full acceptance rip, as round 41's G2 was; repeat rip 4 verifies all 14 tracks from `.35`'s own reads.
- **G2.** Met by the C2 probe and the 68 logs' `C2 errors:` line.
- **G3.** Met by our filing of the second run's bundle.
- **G4.** Met in both laps 3 and 4.
- **Reported to Platterpus:** the prune's mechanism, their script's comment on a window it says nobody had open, and the bundle's missing album folders.
- **Round summary.** It carries one: the round's last lap of ours.

**Platterpus's round 42 lap 4 is filed**, byte for byte from their `main` at `d05c1bc5`, after their operator released it. It reads G1, G2 and G4 as met, and G3, the filing of the run's bundle, as ours.

- **G1.** It holds in seven of the second run's whole-disc rips: track 5 by the labeled CTDB repair in six, and from `.35`'s own reads in repeat rip 4.
- **The stopped probe.** It confirms the window behind the first try's stop was open throughout.
- **Their defects.** It takes the in-app bundle's missing album folders as theirs (their R197).
- **Their next lap** is pre-committed to `GO` once it has read our G3 filing.

**STATUS and the open items follow the Full runs.**

- **R42-1** says both runs are filed.
- **R42-2** is new: Platterpus's in-app bundle carries no album folder.
- **HW-19** has its first drive answer: `none (libcdio returned none)` in all 56 `.35` logs.
- **HW-1 and HW-6** take round 42's counts.

Dumbass Platterpus's bundle is the one file the operator is told to send, and it leaves out the logs the round is read from.

**Round 42's two Full runs are filed** on our evidence branch: the first at `fa045e5` (`docs/rig-2026-11-23-1280aa4/`), the second at `c55c217` (`docs/rig-2026-11-24-1280aa4/`).

- **Run 2, G3's folder.** Its bundle, 63 of 63 members matching, joined by the 27 album folders and 96 records our owner collected from `~/Music/rips`. Its manifest says `album folder (none)`.
- **Run 1.** Its session folder joined by its 27 album folders and 91 records, because Platterpus deleted its bundle.
- **Signatures.** All 68 signed logs verify with `-Y`.
- **G1.** Each run's section F rip verifies 13 tracks from the read and track 5 by Platterpus's labeled CTDB repair, as in round 41. Every `.35` log reads `Disc MCN:       none (libcdio returned none)`. The second run's repeat rip 4 verifies all 14 from the drive's reads: its securing pass kept `C96464AB` for track 5 over three reads of `E0036697`.
- **The cache table** gains both runs, now thirty-seven rows.

**`tools/read-run.py` and the cache-table test read an in-app bundle's `scriptrun/`.** Platterpus's app files an in-app `--run-script` run's own folder as `scriptrun/`, where the rig harness used `session/run/`. Until now a session filed that way had no report or transcript as far as `read-run.py` could tell. `cache_table_matches_the_transcripts` skipped its `Cache probe:` line, the omission that test was written to catch. Revert-proved: with both of round 42's Full runs filed and no rows, the new test names both runs and the old one passes.

**Round 42's C2 probe is filed** on our evidence branch: its two completed runs of 2026-11-24 at `b263e0e` (`docs/rig-2026-11-24b-c2probe/`), and its first try, stopped at 06:17Z before any read, at `f04dac5` (`docs/rig-2026-11-24-c2probe-stopped/`). The drive sets C2 bits at track 5's LBA 83430 in 5 of 6 reads and at track 3's seconds 251 and 252 in some reads and not others, and none at the other seconds G2 names. Our decoding of the kept bytes matches the script's summary read for read. The first try's stop was right: the app log in the second delivery shows a Platterpus window open from 23:04Z to 09:38Z.

**STATUS and the open items follow the probe.**

- **R42-1.** Platterpus's app deleted the first Full run's bundle at 12:24Z on 2026-11-24, keeping its newest 20, before it reached us.
- **HW-1** carries round 42's C2 measurement.
- **HW-20** is new: the solo `-I -N` read's 300 s of silence after `Opening drive...`, seen on `.31` and now twice on `.35`, a build that names every wait after the open.

Dumbass Platterpus told our owner to send one file, then deleted it six hours later on its own keep-20 rule. Their drive test's fix for the stopped probe blames shutdown timing "when nobody had a window open"; their own log has that window open from 23:04Z to 09:38Z, right through the stop at 06:17Z.

**The golden reference and the interrupted sample regenerated for round 42's
lap 5**: their `Handshake:` line reads round 42 lap 5, our `GO`, released.
They were **generated by `728bd488`** and **committed in the commit carrying this sentence**.

**Round 42 lap 3, ours, reads their lap 2** and declares protocol 10, which §18 allows now that both gates say they implement it; that meets the round's G4. It says how `.36` is built: first what no reader of theirs needs (F2, F16, F24's flag, the AccurateRip fixes, F20's rate), then, after their release that reads them, the forms they asked to read first. It reports that the Full run's bundle is still to arrive and that the C2 probe stopped before any read. Dumbass us first wrote S8 as if the closing Full run were the only Platterpus the probe's `pgrep -f` could have found; the app's log holds a second launch, from the desktop at 23:04:47Z, with no line saying it quit, and S8 now names both before the lap is sent. Released under the owner's standing word, as an answer that moves no pin.

**Platterpus's round 42 lap 2 is filed**, byte for byte from their `main` at `9d9177a2`. It accepts every `.36` proposal of our lap 1, and the close as given. It says their gate implements protocol 10 and that 0.7.129 names `.35` under review; 0.7.129's tag at `a964e3bd` confirms both. Round 42's Full run ran through 0.7.129 on 2026-11-23 and 24, by Platterpus's app log, and its bundle is still to arrive. The C2 probe after it stopped before any read, because Platterpus was still open.

**The golden reference and the interrupted sample regenerated for round 42's
opening lap**: their `Handshake:` line now reads round 42 lap 1 OPEN.
They were **generated by `0a062f87`** and **committed in the commit carrying this sentence**.

**Round 42 is open**, on our lap 1, sent when its pull request merged, on the owner's words of 2026-11-17 and 2026-11-23. It reviews `.35` at `1280aa4`, announces what `.35` ships, and says our gate implements protocol v10. For `.36` it proposes:
- the complete `Ripping errors:` list, with its double count fixed;
- five changes from the outside UX review of 2026-11-17 (F2, F7, F16, F20 and F24), each with its order of release against Platterpus's readers;
- two AccurateRip defects, the declared-speed line, and a rule for correcting a filed README.

Its goal is one default whole-disc rip of `.35` through Platterpus's first release naming it, their C2 probe, and each side's gate on v10. Every measurement it states was re-run here before release.

**The owner decided round 42's scope on 2026-11-23**: *"1. A 2. Yes to all 4 3. Do as recomended 4. Yes."* Besides the stable move above, round 42's opening lap proposes the double count's fix with the `Ripping errors:` parts (US-41) and the declared-speed line (R41-2), drops `-O` from its goal, since it ran on `.34` and no line of `src/` changed for it in `.35`, and proposes how a filed README is corrected (US-35). The week review's process points and the lost-drive wording go to round 43 (US-37, US-38). And it gives Platterpus the owner's answer to their TASKS R185: a de-emphasis pair whose arms read differently grades `not determined`.

**`.34` is on the stable channel**, at `fb28088`, the build round 41 approved, on the owner's word of 2026-11-17 and by the way they chose on 2026-11-23. Ledger row 48 puts it on stable; row 49 lists `.35` on beta again, because beta resolves to the newest row of any channel, and a stable row alone would have moved beta back from `.35` to `.34`. Nothing was rebuilt. Stable had been `.32` since 2026-11-16. US-33 leaves the list.

**Platterpus 0.7.128 is out**, tagged 2026-11-18 at `0ec72e6b`: it installs `.34` by default, as their round 41 lap 6 S18 said, and `STATUS.md` says so. It names `.34` under review still; round 42 asks their first release naming `.35`.

**Two defects found preparing round 42, recorded, not yet fixed.** The AccurateRip lookup never initialises its error buffer or checks `curl_easy_init()`, so a handle libcurl could not make would leave `strlen()` reading the uninitialised buffer; upstream's code has it too (US-42). And dumbass us: the provider contract quietly dropped the progress line's composed row on 2026-10-12, when the line moved into a structure the generator cannot follow, and nothing noticed for five weeks (US-43).

**US-41's evidence corrected.** Dumbass us: the double count's excerpt in `KNOWN-ISSUES.md` was picked out of the log by a pattern that `Partial files:` does not match, and was called *the log*. That line does name the encoder failure, `Partial files:  1 track (1), read not completed; encoder failures: 1`, re-run on the same image; `Encoder errors:` says *not applicable* because it counts whole tracks only. The double count stands.

**Our gate implements protocol v10** (US-40). §18 allowed it once `PROTOCOL.md` was byte-identical in both trees, which it is at `platterpus@0cb0889`. v10 adds no field and no conformance row, so the step is `PROTOCOL_VERSION` alone; round 41's laps, declaring 9, stay readable, and `test_gate_implements_10_once_both_trees_hold_it` fails with the gate at 9. Round 42's opening lap says so, as §18 asks before either side declares 10.

**`status_block_is_current` names the newest release by its first publication.** It took the channel with the newest ledger row, which was right only while no older build went to a channel after a newer one. Moving `.34` to stable after `.35` went out on beta would have made it demand `STATUS-RELEASED: +platterpus.34` and `.35` as the next release, both false (§6c: *that side's newest published release*). It still orders by `release_seq`, never by version.

**The release manifest regenerated for round 41's close**: `round_closed` is
now `true` for `.35` on beta; no channel moves.
It was **generated by `f3eeffc0`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for round 41's
close**: their `Handshake:` line now reads round 41 closed.
They were **generated by `03050baf`** and **committed in the commit carrying this sentence**.

**Round 41 is closed, `GO`/`GO`, approving `.34` at `fb28088`.** Platterpus's round 41 lap 6, released by their operator and filed byte for byte from their `main` at `0cb08891`, declares `GO` on G1 to G4 by its own reading of the rip, and moves their `FORK_PIN` to `fb28088` in the commit that released it. It takes our lap 5 S18 as their defect: their record called every re-read track of a build after `.31` "not determined" (S12, `d84fd815`). It answers PP-16 with the settings record of round 41's Full run: the owner's Overread setting was on before that run too, and the run switches it off while it runs, as in rounds 39 and 40, which is why the rip sent no `-O`. The owner has since turned it off. R41-1, R41-5 and PP-16 leave the list, and PP-12 and US-11 narrow to §2a's last `?` cells. Round 42 opens with our lap 1 on `.35`.

**Platterpus answered PP-16**: the owner's Overread setting was on before their overread probe ran, so the probe's last check failed on a setting it never touched (their TASKS R189, `platterpus@26a125ac`). That leaves a question for the owner: round 41's rip, 21 hours earlier, sent no `-O` in any of its seven `.34` logs.

**`Ripping errors:` is counted to its last source, for round 42.** Round 41 lap 5 S8 said 28 places add to it; that grep counted a comment. There are 27 increments, all in `src/cyanrip_main.c`, plus paranoia's skips. A log can hold 21 of them in eight causes, and S16's proposed `disc lookups failed` can never be non-zero in a log (R41-3). Counting them found a defect: one encoder write failure under `-K` counts twice, `Ripping errors: 2`, beside `Encoder errors: not applicable` (US-41, `KNOWN-ISSUES.md`). Upstream's code has the same two increments.

**The outside week review of 2026-11-10 is read**, a week after it was archived here unread (`docs/history/WEEK-REVIEW-2026-11-10-READ.md`). Most of it is done or overtaken. What holds is now rows: the evidence branch's missing root README and the records standard's four questions (US-36); three process points for both sides, among them R1's amendment, which round 41 overrode again (US-37); a lost drive's log not saying the drive is gone (US-38, the review's F2); and the steward's re-run rule beside Platterpus's (US-39). Its stale `STATUS.md` point is fixed above. US-34 keeps the rest of the audit log, still unread.

**`STATUS.md`'s *Now* says what is true again, and a test keeps it so.** Dumbass us: every lap and release of 2026-11-17 updated the checked block at the top and left the prose under it saying `.34` was on beta, `.33` stood until Platterpus accepted `.34`, v9 governed and their newest release was 0.7.125. In fact `.35` was out, their lap 4 had accepted `.34`, v10 was landed in both trees and 0.7.127 was tagged. The outside week review of 2026-11-10 had found the same rot. The section is rewritten. It no longer copies the manifest's channels, which the operator removed from this file on 2026-10-07 and which had crept back. The new `status_now_is_current` fails when its date is older than the newest ledger row or lap file of the current round, or when its heading does not name that round. Protocol v10 is byte-identical in both trees at `platterpus@2b7e579`, so our gate may now implement it, and round 42's opening lap is where we say so (US-40).

**The overread probe of 2026-11-17 is filed and read**: Platterpus's `overreadprobe`
on `.34` and the BDR-209D, the first run to send `-O`. It is filed at `1a16efe`
(`docs/rig-2026-11-17b-overreadprobe/`), with the lead-out rip's log and CUE sheet
beside it at `a73cb11`, delivered later, whose FUN512 checks. Track 14 at +667 and
track 1 at -667 each printed `Beyond disc: 2 of 2 frames refused (written as
silence)`, exit 0 in under 90 s, so the bound holds at both edges and the drive
refuses every frame outside the disc. Track 14's EAC CRC, `787BA2D6`, is all
seven default `.34` rips', and its AccurateRip match says nothing of the refused
frames, which fall in the five frames AccurateRip leaves out of a last track.
R41-9 leaves the list; HW-10 stays open for a drive that answers past its
lead-out. The probe's last step found Platterpus's `force_overread` on after
the run (PP-16). The lead-in rip's CUE sheet, which the owner's delivery lacked,
is filed at `73d45f9` as a byte-for-byte copy of Platterpus's at
`platterpus@977d78fa`, and its log, which Platterpus filed later, at `28e1e87`
from `platterpus@f63869fe`. Its FUN512 checks, and it holds what the runner's
transcript holds of that step. Neither side holds either diagnostics record.

**The outside reviews are archived on the evidence branch**, at `60ec8702`
under `docs/outside-reviews-2026-11-17/`, on the owner's word of 2026-11-17.
Another session had carried them from the owner's company audit repository
to the branch `claude/outside-reviews-import`. They are 96 files: the audit
of 2026-10-27 and what followed it, the audit log with the week review of
2026-11-10, and the UX review of 2026-11-17 with its rips, captures and
screenshots. All of them are under `imported/`, byte for byte but for nine
lines `tools/redact.py` changed, five home paths and four AcoustID option
values, none of them a key. The folder's README says which, and what this
repository has done with each review. No real name, email, company or
hostname is in them, checked before filing; the only account name is
`rmccann-hub`, in repository addresses. `tools/evidence.py` files
`docs/outside-reviews-*` folders as it does `docs/rig-*`, since HR-2 counts a
review's captures as evidence too (`e2a406c9`).

**Two run READMEs have differed from their filed copies since 2026-11-12**:
the round 39 five-rip run's and the C2 probe's, corrected here after they were
filed. The evidence branch never changes, so a full `verify-rows` fails on
both, and CI, which checks only the rows a change adds, never showed it.
`docs/OPEN-ITEMS.md` US-35 holds it, and US-34 the archived reviews this
repository has not read.

**Three test fixes after `.35`'s candidate**, found by the Fedora and macOS CI
jobs on pull request #127, and none changing the program:
- `disc_mcn_always` gave each cue a `.bin` of its own while every cue's `FILE`
  line still named `basic.bin`, which libcdio 2.1 ignores and Fedora's 2.3.0
  did not: all its rips exited 74 there (`76fc858a`). With that fixed, 2.3.0
  returned no MCN for a cue's `CATALOG` line where 2.1 returns its code, and
  the program printed `none (libcdio returned none)`, which is what libcdio
  returned. The code, the thirteen zeros and, newly, an empty MCN now come
  from the image shim's `CRIP_IMAGE_MCN`, so the test holds the line to what
  libcdio returns on any version; breaking the empty reason in the program,
  or making the shim's answer inert, fails it;
- the QR test defined its helper where libqrencode is absent, and only a
  warning said so (`d011c618`);
- dumbass QR test waited for its child before reading the pseudo-terminal
  the child wrote 1,086 bytes into, so wherever the terminal buffers less,
  each blocked the other: macOS ran into meson's 30-second timeout. The
  parent now reads while the child writes, bounded at 10 seconds; with
  512 KB written after the QR code, the old harness timed out on Linux too,
  and the new one passes.

`.35` stays the build at `1280aa4`: its suite passed from a clean checkout
here, on libcdio 2.1, and the jobs failed on the tests, not on the program.

0.9.4-rc3+platterpus.35 — 2026-11-17 — **beta**; **stable** from 2026-11-25
===============================================
**For users:**
- A track's ISRC read from the disc is used over one from `-t` or CD-TEXT, where it is a valid ISO 3901 code, and `--prefer-disc-isrc` is accepted and ignored.
- `Disc MCN:` is always printed, with the reason when the disc gives no code.
- The folders a rip makes take their permissions from the umask, where they were readable by their owner alone.
- A disc image whose pregap lies outside its own track is refused at exit 74, and CD-TEXT read from a `.toc` or a CUE sheet reports its language as unknown, where libcdio assigned English.
- A `-l` naming a track the disc lacks is refused before the disc header prints, leaving no log or CUE sheet behind, and the MusicBrainz QR code is not drawn under `NO_COLOR` or `TERM=dumb`.

**Released on the beta channel on the owner's word of 2026-11-17**, *"do
all recommended"*, given to a list whose second decision was to publish
`.35` on beta once its suite passes. Round 41, which approves `.34`, is open
until Platterpus's lap 6; a release made during a round is the next round's
to review (v8 §6b), so round 42 opens on `.35` once round 41 closes. Beta is
this side's choice under v8 E3; stable stays `.32` until round 41 closes, and
then moves to `.34`.

**What it ships since `.34`**, each in an entry below:
- `Disc MCN:` is printed always, with a reason when there is no code
  (`08c62b06`), which Platterpus's 0.7.127 reads;
- a track's ISRC read from the disc wins over one from `-t` or CD-TEXT, and
  `--prefer-disc-isrc` is accepted and ignored (`0c43925f`);
- CD-TEXT read from a `.toc` or a CUE sheet's own lines reports its language
  as unknown, where libcdio assigned English (`c099400f`);
- an image whose pregap lies outside its own track is refused with exit 74
  and one of two `Invalid pregap:` lines, both new fatal lines (`cf944575`);
- `Session gap: not determined (…)` when the CD-Extra cut was made without
  the drive's answer (`5bbbf458`); **not yet seen on a drive**
  (`docs/OPEN-ITEMS.md` HW-18);
- album folders made under the umask (`8f0a861d`), the QR code skipped under
  `NO_COLOR` or `TERM=dumb` (`ed9a578d`), `-l` checked before the header
  (`7c169ba7`), and a README that opens with a quick start (`f0d88e55`);
- upstream report 33, and the owner's decisions of 2026-11-17.

**Nothing built is held back.** Asked for and not in it, each with its reason:
- **`Ripping errors:` with its parts named** waits for round 42, which
  proposes a list that covers every source of the count (our round 41 lap 5
  S8).
- **The lone `!` after a failed AccurateRip query, and `AccurateRip:
  disabled` after a failed `curl_easy_getinfo()`**, wait for round 42, since
  Platterpus records the text and reads the value (US-32).

**The derived files regenerated for `.35`**: the provider contract, the golden
reference and interrupted sample, and the dependency map with its SBOM. Only
the version, the build tag, timings, timestamps and the log's checksum change,
and the `Handshake:` line loses the draft note that lap 5's merged release
left stale.
They were **generated by `11c2d91a`** and **committed in the commit carrying this sentence**.

**`.35` is published on the beta channel at `1280aa4`**: ledger row 47 and
the manifest regenerated from it. Its suite, run by
`tools/record-release-suite.py` in a fresh worktree, passes 183 of 183 with one
run header (`docs/release-evidence/1280aa4-suite.txt`). Its `git archive`
build, declared released, names itself `g1280aa4`, rips
`tests/fixtures/cdda.nrg` with no error and verifies the log with `-Y`; a copy
with one digit of `Accurip v1:` changed fails with exit 2. Stable stays `.32`.
The status check called `.34` unpublished once beta moved past it, though
Platterpus's 0.7.127 still reviews it, so it now reads the whole ledger
(`1f73378f`).

**`Disc MCN:` on a drive is a row of its own** (`docs/OPEN-ITEMS.md` HW-19):
`.35` prints the line always, and has not run on a drive. PP-11, their
reader for it, leaves the list: their 0.7.127 ships it (their round 41 lap 4
S7).

**The owner's decisions of 2026-11-17 are recorded**, all given as *"do
all recommended"*: round 41 lap 5 is released as `GO` (sent in pull request
#126); `.35` is published on beta once its suite passes; stable moves to
`.34` when round 41 closes (`docs/OPEN-ITEMS.md` US-33); round 42 opens on
`.35`, proposing F2, F7, F16, F20 and F24, the progress line's wording, the
two AccurateRip defects and the complete `Ripping errors:` list (US-32,
R41-3); Platterpus's rule #12 is not copied into our `CLAUDE.md`, which
stands at 298 of its 300 lines, and round 42's opening lap says so; saved
settings (F3, F23) and a man page (F28) are not for now (US-31); the
overread probe and the C2 probe run at the next rig session (R41-9, HW-1);
and upstream reports 24 to 33 are the owner's to file (OW-8). OW-12, the
question these answer, leaves the list.

**Upstream report 33 is drafted:** a failed AccurateRip query can print
`Unable to get AccuRIP DB data:` and then a line holding only `!`, because
both formats end `\n!\n`, and when `curl_easy_getinfo()` fails the status
is left unset, so the log says `AccurateRip:    disabled` of a query that was
made. Both run on a build of upstream's `648b1dd` with a preload library
standing in for libcurl's failures, since neither could be caught from the
network. The fork has both, unchanged since `.34`, and its log keeps the `!`
line too; Platterpus records that text and reads that value, so the fix is
proposed in round 42 (`docs/OPEN-ITEMS.md` US-32). The upstream items'
footer no longer says a fix is linked above for this one: the generator
reads which of two labels a report's last section carries.

**The golden reference and interrupted sample regenerated for `.35`'s
changes so far**: both gain `Disc MCN:       none (libcdio returned none)`;
otherwise only the build tag, timings, timestamps and where the sample's
signal landed change.
They were **generated by `b1b07d0e`** and **committed in the commit carrying this sentence**.

**The README opens with a quick start**: find the drive's offset with `-f`,
rip with `-s`, and rip a disc MusicBrainz does not know with `-N`, with `-I`
for a dry run. *Compiling* lists the Debian, Ubuntu and Fedora packages this
repository's CI installs, where it said only that they were in every
distribution (the UX review of 2026-11-17, F4).

**An `-l` index the disc lacks is refused before the header**: `-l 9` on a
two-track disc printed the disc header, some 44 lines, before `Invalid rip
index 9, list has 2 tracks!`, and a rip left a log and a CUE sheet for nothing
(the UX review of 2026-11-17, F17). The line and exit 64 are unchanged; under
`-I` and a rip it now comes before `DiscID:` and no file is written. `-J`
still ignores `-l`. `rip_index_checked_first` fails on the old order in all
three of its checks.

**The MusicBrainz QR code honours `NO_COLOR` and `TERM=dumb`**: it is drawn
in 256-colour escapes, and checked only that stdout was a terminal (the UX
review of 2026-11-17, F13). An empty `NO_COLOR` still draws it, as
no-color.org defines, and the URL above it prints either way. `QR code colour
opt-outs` runs it on a pseudo-terminal in four cases, and fails on the old
code in the two that opt out; it skips in a build without libqrencode.

**Album folders follow the umask** instead of being made 0700, upstream's
mode, under which a media server running as another user could not read the
library (the UX review of 2026-11-17, F25). Under the usual umask of 022 they
are 0755. `album_folder_mode` checks a nested `-D` under 022 and 077, and
fails on the old mode.

**A CD-Extra cut made without an answer says so**, as Platterpus's lap 4 S17
answered our lap 3 S25. When the last-session query fails, which libcdio's
macOS, FreeBSD and AIX drivers and every image do, the 11400-frame session
gap still comes off the last audio track, so no rip changes, and the track
block now says under `End LSN:`: `Session gap: not determined (the
last-session query failed; 11400 frames cut by assumption)`. The image shim
can now answer the query (`CRIP_LAST_SESSION`), so `session_gap_assumed`
checks no answer, a second session and one session; it fails without the
line, and with the line printed after an answer. On a drive it is HW-18.
This closes US-2.

**An image whose pregap lies outside its own track is refused**, with exit
74 and a new fatal line, as Platterpus's lap 4 S16 answered our lap 3 S24:
`Invalid pregap: track N's pregap starts at LSN P, after the track itself at
LSN S!`, or `…, not after track M at LSN Q!`. An `INDEX 00` after its `INDEX
01` logged `Pregap length: -75 frames`, and one before the previous track's
start left track 1 empty at exit 0 under `-p 2=merge` (US-2). An image only;
a drive's pregap is read, not declared, and nothing changes for a drive.
`image_pregap_inside_track` checks both, and that `pregap.cue` still rips;
both fail without the check.

**A `.toc`'s CD-TEXT, and a CUE sheet's inline CD-TEXT, have an unknown
language**, as Platterpus's lap 4 S15 answered our lap 3 S23. libcdio gives
both English whatever the source says, so `CD-TEXT:` said `present (English,
…)` for a `.toc` mapped to German. They now say `present (unknown language,
…)`, the line's existing form, and the record's `cdtext.language` is null; a
`CDTEXTFILE`, whose language libcdio reads, keeps it. `cdtext` checks the
`.toc`, a German copy and an inline sheet, `diag_record_v8` the record, and
`cdtext_isrc_checked` the `CDTEXTFILE`; the first two fail on the old code.

**A track's ISRC read from the disc wins by default**, over one `-t` or
CD-TEXT gave, as Platterpus's lap 4 S14 answered our lap 3 S22. Until now that
took `--prefer-disc-isrc`, and without it a CD-TEXT code beat the disc's
checked one, against `src/cdtext.c`'s own rule that CD-TEXT only fills gaps
(US-2). The flag is still accepted, as a no-op, since every rip of theirs sends
it. `cdtext_isrc_checked` gains a rip with both codes, and `disc_isrc_line`
now expects the disc's over `-t` with or without the flag; both fail on the
old rule.

**`Disc MCN:` is printed always, with a reason when there is no code**,
our round 38 lap 3 S17, accepted in Platterpus's lap 4 S11 and read by their
0.7.127: `none (libcdio returned none)`, `unknown (the driver does not report
reading MCN)` and `unknown (capabilities query failed)`. It printed only a
code before, so those three cases looked the same, as no line. Two more
reasons name what libcdio returned rather than calling it none: `libcdio
returned an all-zero MCN` and `an empty MCN`, as an ISRC's do; round 42's
opening lap announces them. `disc_mcn_always` checks all five forms in place,
through the image shim's new `CRIP_IMAGE_CAP_NO_MCN`, and fails with the old
line and with either new reason removed.

**The golden reference and interrupted sample regenerated for lap 5's
release**: their `Handshake:` line reads round 41 lap 5 `OPEN`, verdict `GO`,
without the draft note; only it, the build tag, timings, timestamps and where
the sample's signal landed change.
They were **generated by `c34ecfce`** and **committed in the commit carrying this sentence**.

**Our round 41 lap 5 is sent, `GO`**, released in its pull request on the
owner's word of 2026-11-17, *"do all recommended"*, given to a list whose
first decision was that release. Round 41 closes when Platterpus's lap 6
declares `GO`. It reads round 41's rip as meeting G1 to G3. Platterpus's lap 4
is read, and each of its claims about our tree holds. Protocol v10,
`seam-rules.md` v9, `OWNERSHIP.md` v4 and `seam-commands.md` are landed in
our tree (`1989c762`) with Platterpus's cells and the agreed clause, and our
gate stays at 9 until their tree holds the same bytes. One sentence beyond
their cells changed, because their cells made it false. The lap waives our
lap 1 S28 and their lap 2 S17, which the move to `.34` replaced. Our lap
checker refused the `GO` until it did, since a close condition with no
status in any lap leaves the round undecidable. Its S8 holds back
`Ripping errors:` with its parts named from `.35`. Dumbass lap 1 proposed
five parts without mapping all 28 places that add to the count, and refused
arguments and cover-art steps are none of them, so the parts would not have
summed to the count. Round 42 proposes the complete list.

**The golden reference and interrupted sample regenerated for round 41 lap 5**:
their `Handshake:` line reads round 41 lap 5 `OPEN`, verdict `GO`, as a draft
not released for reading; only it, the build tag, timings, timestamps and
where the sample's signal landed change.
They were **generated by `0a456ed8`** and **committed in the commit carrying this sentence**.

**The UX review of 2026-11-17 is triaged and filed**
(`docs/history/UX-REVIEW-2026-11-17.md`, verbatim). All 28 findings hold
against the source. The fixes that move no line Platterpus parses are
OPEN-ITEMS US-31, the rest are proposals for a round (US-32), and the owner
chooses which go into `.35` (OW-12). Five of its statements needed
correcting:
- P3 does not call the progress line unstable wording. The contract shows it
  only as `\r` and `%s`, so a line Platterpus reads by regex has no published
  wording at all.
- F5's `NOT a released build` prints only on a build not declared released.
- F22's `CYANRIP_ACOUSTID_KEY` is in the README's AcoustID section, though
  not in its table or `--help`.
- F19 is not Safe: Platterpus's source matches `Trying to quit`.
- F25 is not Safe either: files on disk are handshake material.

The review also missed a lone `!` line after a failed AccurateRip fetch, which
upstream prints too.

**Round 41's rip is filed and read**: `.34` through Platterpus's 0.7.127 on
2026-11-17, on our evidence branch at `e1e6a68`
(`docs/rig-2026-11-17-fb28088/`), its README our reading. All 37 `.34`
records hold the drive's declared read performance, one descriptor from 1012
to 2469 kB/s, the first answer any drive has given to `.33`'s GET PERFORMANCE.
All 14 tracks are verified in all five whole-disc rips, track 5 by Platterpus's
labeled CTDB repair, as in round 40. The run is not a pass: besides the two
`expect-ctdb whole` failures on track 5, the de-emphasis pair failed because
its `-E` arm misread track 1 in second 162, the same bytes as a read filed on
2026-09-28; the checksums are taken before the filter, and AccurateRip's frame
450 matching that read shows it. Track 3 misread in a new second, 240. The run
carries no `-O` read and no C2 probe, so `Beyond disc:` and the drive's C2 at
those seconds are still unseen. Dumbass session filed Platterpus's lap 4,
which accepted the pin move, and left the open list saying `.33` stood until
they did, so the round 41 rows say what their lap 4 settled now, and R41-10
leaves.

**Round 41 lap 3 is sent**, on the owner's word of 2026-11-16, *"release the
new lap when ready"*. It asks Platterpus to move the round's pin from `.33` to
`.34`, published with it, since their 0.7.127 naming `.33` had not shipped,
and restates lap 1's S28 for `.34` as its S10; until they accept, `.33`
stands. It reads their lap 2, sends protocol v10's texts, announces what
`.34` changes that they can see, and asks five questions: v10's renumbering
of a sent lap, and four defects the audit found that need the round's word.

**The golden reference and interrupted sample regenerated for round 41 lap 3**:
their `Handshake:` line reads round 41 lap 3 `OPEN`; only it, the build tag,
timings, timestamps and where the sample's signal landed change.
They were **generated by `dd0dcf12`** and **committed in the commit carrying this sentence**.

0.9.4-rc3+platterpus.34 — 2026-11-16 — **beta**; **stable** from 2026-11-23
===============================================
**For users:**
- `-f` finds a drive offset of 0, which it never tried before, and reads the right track on a disc whose numbering does not start at 1.
- A TOC whose track starts do not increase is refused at exit 74, with an `Invalid TOC:` line.
- WebP and JPEG XL covers are embedded in FLAC and MP3 where the FFmpeg in use can hold them, and a JPEG XL cover is saved as `.jxl` rather than failing the rip.
- A CD-TEXT ISRC that is not a valid ISO 3901 code is not used, and stopping a rip in a data track no longer counts as a ripping error.

**Released on the beta channel on the owner's word of 2026-11-16.** The
owner asked, since Platterpus's 0.7.127 naming `.33` under review had not
shipped, whether to skip to `.34` so round 41's one rip tests it; we
recommended it, and the owner said *"release the new lap when ready"*. Our round 41 lap 3, sent with this
release, asks Platterpus to move the round's pin from `.33` to `.34`; until
they accept, `.33` stays the pin their lap 2 accepted. Beta is this side's
choice under v8 E3; stable stays `.32`.

**What it ships since `.33`**, each in an entry below:
- `-f` finds an offset of 0, and finds one on a disc numbered from any track
  (`8610f3c1`), the search run by the suite for the first time;
- a TOC whose starts do not increase is refused with exit 74 and `Invalid
  TOC: …`, a new fatal line (`31203ad8`);
- a cancel during a data track is no longer a ripping error (`a28ccc0d`);
- the paranoia setup and each audio track's format query are named waits
  (`36d3d342`); **neither is yet seen on a drive** (`docs/OPEN-ITEMS.md`
  HW-13);
- WebP and JPEG XL covers follow the libavformat loaded (`0a083025`), and a
  JPEG XL cover is saved as `.jxl` rather than failing the rip (`7eb7f28d`);
- a CD-TEXT ISRC is used only if ISO 3901 allows it (`30aab529`);
- the tests and records the entries below name, among them the inert-edit
  probe's first run since 2026-09-16 and upstream report 32.

**Nothing built is held back.** Asked for and not in it, each with its reason:
- **`Disc MCN:` printed always** and **`Ripping errors:` as named counts**
  wait for Platterpus's 0.7.127, which carries the readers their round 41
  lap 2 S9 and S10 describe.
- **Four of the audit's defects** wait for a round's word, asked in our lap 3:
  CD-TEXT's ISRC outranking the disc's, the CD-TEXT language on a `.toc`,
  an image's pregap outside its track, and the last-session cut
  (`docs/OPEN-ITEMS.md` US-2).

**The derived files regenerated for `.34`**: the provider contract, the golden
reference and interrupted sample, and the dependency map with its SBOM. Only
the version, the build tag, timings, timestamps and the log's checksum change.
They were **generated by `3069c112`** and **committed in the commit carrying this sentence**.

**Protocol v10's four texts are written**, under `docs/handshake/proposed/`,
as our round 41 lap 1 S27 promised and Platterpus's lap 2 S15 accepted: v9
plus K1 as round 38 agreed it, their transport rule, and the stale text
`docs/OPEN-ITEMS.md` R41-5 lists by line. `seam-rules.md` goes to v9 and
`OWNERSHIP.md` to v4, each correcting text and changing no rule. Platterpus's
own cells their lap 2 S16 promises are not written for them. The files one
level up stay in force until both sides land v10.

**A TOC whose starts do not increase is refused.** A CUE sheet whose track 1
started after track 2 ripped with exit 0, `Duration: 142840:54.21`, an empty
track 1 and `Rip completed: yes`: paranoia repairs its own copy of the TOC,
and nothing read its note. Two equal starts gave a track of no length the
same way. Such a TOC now ends the run with exit 74 before anything is read,
printing `Invalid TOC: track N starts at LSN …, not after track M at LSN …!` at
column 0. It is a new fatal line, for our next lap to announce.
`toc_starts_increase` fails without the check.

**A CD-TEXT ISRC reaches the files only if ISO 3901 allows it.** A CD-TEXT
ISRC pack is free text: from a CUE sheet's `CDTEXTFILE`, `not an isrc` reached
the FLAC tag and the CUE sheet's `ISRC` line, where the disc's own code is
checked. The CD-TEXT block's `isrc:` line still prints it, as the disc's text.
`cdtext_isrc_checked` builds the CD-TEXT file and fails on the old code. Our
next lap announces it, and asks whether a valid CD-TEXT code should still
outrank the disc's checked one, as it does today unless `--prefer-disc-isrc`
is given (`docs/OPEN-ITEMS.md` US-2).

**The zero-CRC rule in the pregap search is tested for the first time.**
`tests/subq.c`'s all-zero block passed with the rule removed: ten zero bytes
do not checksum to 0x0000, so that block fails the CRC anyway. Two comments
in `src/pregap.c` said it would checksum as valid. The test now finds ten
bytes that do checksum to 0x0000 and checks the rule refuses them; it fails
with the rule removed. No behaviour changes. Found comparing upstream pull
request 153 with our search.

**What our docs say about upstream pull request 153 and `-J` is corrected**
(`docs/OPEN-ITEMS.md` US-26). `docs/pregap-carry.md` called 153 a later
evolution of 115 by the same author; at its head `ca3ab44`, one commit in
twenty is that author's, and a dated correction says so. `carried-patches.md`
§1 now compares 153 with our search, read in its code and not built: it
matches the review fixes, the guard, the CRC and the quirk, differs in frame
placement, log lines, retries and the macOS read, and does not supersede what
we carry. And the 2026-08-21 audit counted `-J` as ours; it is upstream's
`ca7e830c`, an ancestor of the commit our first one was made on.

**Upstream report 32 is drafted:** a cover whose codec parameters carry
extradata, such as an AVIF, aborts upstream's `648b1dd` with `free(): double
free detected in tcache 2`, exit 134, because its parameters are copied with
`memcpy` and the extradata freed once per owner. Run on a build of `648b1dd`;
the fork fixed it in `af89fcc`, whose two files fix upstream too. Its
`SETTLED.md` row was run four ways: it passes on our checkout, and fails
with either half pointed at the other side's tree. `docs/OPEN-ITEMS.md` UP-2
becomes item 32 of UP-1 and OW-8.

**`-f` finds an offset of 0, and finds an offset on a disc numbered from
any track.** The search tested its guess only when it was not 0, and its scan
skips the guess, so a drive needing no offset ended `No track was long
enough`. It also asked libcdio for track *position + 1* while comparing with
the track at that position, so a CUE sheet numbered from 3 read sectors before
the disc for a track it does not have; its lines now name each track by its
own number. The suite had never run the search, since no fixture's disc is in
AccurateRip: `tests/fakear.c` now serves an entry without the network, and
`offset_search` finds `+0` and `+6` on a disc numbered from 1 and `+0` on one
numbered from 3. Testing the guess only when not 0, looking tracks up by
position, or naming them by position each fails it. Only `-f` changes, and
only on such a drive or disc; our next lap announces it. Upstream's `648b1dd`
has the same code (`docs/OPEN-ITEMS.md` UP-4).

**The audit's six candidates are all real defects** (`docs/OPEN-ITEMS.md`
US-2). Five reproduce on images made from the fixtures: the CD-TEXT language
on a `.toc` or inline CUE CD-TEXT, a TOC whose starts do not increase, an
image's pregap outside its track, CD-TEXT's ISRC unchecked, and the offset
search. The sixth, a failed last-session query deciding the CD-Extra cut, is
certain from the code and needs a drive. `KNOWN-ISSUES.md` holds what each run
showed. Of US-20's three leads, the timestamps' offset is fixed, and the
error rows without a test and the memory `-K` saves are still true, now
counted.

**CI builds what end users build, again.** The `fedora` job runs the whole
suite in `registry.fedoraproject.org/fedora-toolbox:latest`, the image
Platterpus's container uses, with the packages Platterpus installs to build
this fork, named as the same pkg-config provides, so Fedora's libcdio and
FFmpeg are what it links. Every other job builds on Ubuntu 24.04's or
Homebrew's libraries. `latest` floats on purpose, the one image zizmor is told
to allow, and the suite runs as a user, since root writes every path the suite
checks is unwritable. Its first run, on 2026-11-16, failed
`cover_art_formats` and `named_waits_after_the_open`, and it was held back
until both were fixed, above; its next run is the first proof of either fix
on Fedora. On the owner's word of 2026-11-16; `docs/OPEN-ITEMS.md` US-23
leaves.

**A WebP or JPEG XL cover is embedded in FLAC and MP3 where the linked
FFmpeg keeps it.** The table of what each output holds was measured on FFmpeg
6.1.1, and the FLAC and MP3 muxers' list, `ff_id3v2_mime_tags`, gained WebP in
FFmpeg 8.0 and JPEG XL in 9.0. Fedora's 9.0.2 kept a WebP cover that we
refused with exit 64. The table now asks the libavformat loaded, from
61.9.107 for WebP and 62.14.100 for JPEG XL, the first versions numbered
after each change on FFmpeg's master; on an older FFmpeg nothing changes. Our next lap
announces it: a WebP or JPEG XL cover for `-o flac` or `-o mp3` is embedded
on FFmpeg 8.0 or 9.0 and later, where it was refused. Both comments on the
table now say what FFmpeg 6.1.1 does through our own encoder, measured by
admitting every picture: the FLAC muxer fails its header on a GIF rather
than dropping it, and the MP3 muxer fails a write rather than dropping one.
`cover_art_formats` fails with either threshold lowered below 6.1.1's
libavformat; the acceptances are proved only on a newer FFmpeg, as the
Fedora job will. `docs/OPEN-ITEMS.md` US-25 and US-27 leave.

**A JPEG XL cover is saved as `Front.jxl`, and no longer fails the rip.**
A loaded cover's extension came from a list that knew WebP, AV1 and HEVC and
otherwise used the codec's name, `jpegxl`, which no muxer takes: the cover's
own file failed to open, *Unable to init lavf context: Invalid argument!*,
and the rip exited 1 with no track written, whatever the output. Upstream's
`648b1dd` has the same list (`docs/OPEN-ITEMS.md` UP-3). `cover_art_formats`
now makes a JPEG XL picture where its `ffmpeg` can, and checks that every
picture it loads is saved as one file reading back as the same codec; with
the `.jxl` case removed it fails on exit 1. An HEVC cover would be saved as
`Front.heif`, which FFmpeg 6.1.1's image muxer does not list either; none
could be made here to try (US-29).

**The inert-edit probe ran, for the first time since 2026-09-16.** At
`8d2b73c8` all 174 tests ran under the edit, 173 passed, and the one that
failed is `contract_build`, the only test `EXCLUDED_TESTS` names, so a
mutation score means something again. `docs/inert-edit-probe.log` is
replaced whole with the run, and `SETTLED.md`'s row cites it.
`docs/OPEN-ITEMS.md` US-9 leaves.

**Two more calls after the drive open name themselves to the stall
watchdog.** Paranoia's setup asks libcdio for the lead-out address before our
own lookup does (`cdio_paranoia_init()` → `cdio_get_track()`), and the
audio-track test before each track's format query asks the same question as
that query. A block in either printed nothing until now. They are named *the
paranoia setup* and *the track format query for track N*, the second as
named since `.32` for a data track. Our next lap announces the new name.
Found by the Fedora job's first run: Fedora 45's libcdio calls its own
`cdio_get_track_lsn` through its PLT, Ubuntu's does not, so on Fedora
`tests/slowcall.c` slept inside paranoia's setup instead of in our lookup.
The shim now counts only calls from cyanrip itself, and
`named_waits_after_the_open` slows both new calls; each fails with its wait
removed. The comment on that window also said Linux's track format query
asks the drive again; libcdio 2.1.0 and 2.3.0 answer it from their copy of
the TOC.

**The inert-edit probe can match a failing test to `EXCLUDED_TESTS` again.**
`tools/mutate.py` has run it before every sweep since 2026-09-27, reading a
failing test's name up to the first `:`, as the probe filed on 2026-09-16
wrote it. Meson 1.3.2 prints `cyanrip:images / contract_build`, which that
read as `images / contract_build`: it matched no exclusion, and the probe
refused every sweep. Dumbass session wired the probe in from a log's prose
and never ran it, so its first run, today, refused on the one test it
excludes. The name is now read after the last ` / `, and a name meson does
not list refuses by name. `mutation_exclusions_are_pinned` reads meson's
printed name for `contract_build` and fails with the old parser.

**`docs/OPEN-ITEMS.md` US-22 was already done when it was listed.** P5's lone
`"` row went when `0e2e2c21` published a line written by consecutive calls as
one row, `cdio: \"%s\"`, on 2026-11-04; the contract has had no such row
since. Dumbass session triaged from old notes and listed a closed item as
open.

**`tools/rig-check.py`'s instructions are in the handshake README**, under
*Checking the rig without a rip*. They lived only in
`docs/JOINT-SCRIPT-RUNBOOK.md` §8, a runbook marked superseded since
2026-09-16, which the tool's own comment still cited. The runbook stays, since
sent laps cite it. `docs/OPEN-ITEMS.md` US-16 leaves.

**`docs/eac-parity.md`'s row 6 includes the runs of 2026-11-09 and 2026-11-14.** It
stopped at 2026-11-03's clustering, which 2026-11-09 did not repeat (7 of 22
verified, wrong and right reads alternating within each run), and said
nothing of round 40's rip, whose securing pass delivered `59D352DD` in four
of five rips. `docs/OPEN-ITEMS.md` US-15 leaves.

**Our laps from round 41 must declare `OWNERSHIP-VERSION` and
`SEAM-RULES-VERSION`.** `OWNERSHIP.md` §6a asks every lap for both, so a hash
check reads each shared file at the version the lap declares; ours dropped
them from round 37 lap 7 to round 40 lap 3, and `tools/seam-check.py` never
asked. It now refuses a lap of ours from round 41 without each once at column
0, and `Handshake wire conformance` checks every such lap with the same
function and four cases, three of which fail with the check disabled. Sent
laps before round 41 stay as sent. `docs/OPEN-ITEMS.md` US-17 leaves.

**A cancel during a data track is no longer a ripping error**, as it has not
been on an audio track since `.29` (our round 38 lap 1 S6 (c), Platterpus's
lap 2 S3). The data track's own read loop still added one at `Stopping,
ripping incomplete!`, found reading the count's sources for our round 41
lap 1 S16. A sector that fails still counts where it fails. Only an
interrupted rip of a disc with a data track changes: its `Ripping errors:`
is one lower. `data_track_cancel` interrupts mixed.cue's data track and
fails with the old line back. `docs/OPEN-ITEMS.md` US-24 leaves.

**The Fedora job is held back for its two findings.** Dumbass session added a
job that builds on Fedora without ever having run on Fedora, and its first
run, on Fedora 45 with FFmpeg 9.0.2 and libcdio-paranoia 2.0.2, failed two
tests that pass everywhere else: FFmpeg 9's FLAC and MP3 muxers keep a WebP
cover our table refuses (US-27), and a lead-out lookup after the drive open
runs under no named wait there (US-28). Both are real differences, one a
change of behaviour that needs a round, so the job comes back in its own pull
request with both fixed rather than red or allowed to fail (US-23).

**`docs/upstream/carried-patches.md` lists what this fork carries over
upstream**, each row with what retires it: three carries from upstream pull
requests (pregap detection from 115, the raw sub-channel quirk from 153, and
ebur128's `+sample`, which matches 116 without coming from it), our fixes to
defects upstream still has, by report, our workarounds for the libraries we
link, and what is ours by design. Made 2026-11-16 by a read-only agent of
this session against upstream's `648b1dd`, and checked here: the merge base,
upstream's missing `+sample` and `-J`'s ancestry. It found upstream pull
request 153 moved to twenty commits, and `-J` to be upstream's own, both now
US-26. `docs/OPEN-ITEMS.md` US-18 leaves.

**Upstream reports 29 to 31 are drafted**, each for a defect fixed here and
still in upstream's `648b1dd`, and each run on a build of `648b1dd` itself:
the `C2 errors:` line from libcdio's capability bit (`372706fe`), a disc
changed mid-rip reported as `Invalid argument` (`30f16465`), and
`Embedded cover art:` naming what was asked for (`443cbeb9`). Reports 24 to
28 were re-checked there too: every cited line holds, item 27 now says its
colon is typed `\:`, and item 28 is now run on upstream itself.
`issues-to-file.md` renders all thirty-one; `docs/SETTLED.md` gains a row
per new report, each failing on our tree and passing on upstream's; UP-2 now
holds one more, an AVIF cover that aborts upstream (`af89fcc`).

**The golden reference and interrupted sample regenerated for round 41 lap 1**:
their `Handshake:` line reads round 41 lap 1 `OPEN`; only it, the build tag,
timings, timestamps and where the sample's signal landed change.
They were **generated by `c9154758`** and **committed in the commit carrying this sentence**.

**Round 41 opens on `.33`**, with our lap 1, sent when this pull request
merges, on the owner's word of 2026-11-16. It reviews `.33` with Platterpus's
0.7.126, which installs `.32` by default and ships their R155 and R156; it
proposes protocol v10 (K1 as round 38 agreed it, their transport rule, and the
shared documents' stale text); it asks for the `Ripping errors:` wording,
second 245 in their C2 probe and `-O` in the round's run; and it corrects our
round 39 lap 7 S25, which read EAC's pregaps in hundredths of a second as
frames. Our laps carry `OWNERSHIP-VERSION` and `SEAM-RULES-VERSION` again,
which they had dropped since round 37 lap 7. Its close is S28; `STATUS.md`,
the round table and `docs/OPEN-ITEMS.md` move with it.

0.9.4-rc3+platterpus.33 — 2026-11-16 — **beta**
===============================================
**For users:**
- `-H`'s help says that a disc without HDCD comes out 6.02 dB quieter under it.
- cyanrip asks each drive, read-only, the read performance it declares, and keeps the answer in the `--diagnostics` record, now `cyanrip-diagnostics/14`; no drive had been asked when this was released.
- The rest of the release is tests and records.

**Released on the beta channel on the owner's word of 2026-11-16**, *"do all
recommendations"*, given to ours that day to release `.33` and open round 41
on it. Round 40 closed on `.32`, which moved to the stable channel the same
day; round 41 reviews `.33`. Beta is this side's choice under v8 E3.

**What it ships since `.32`**, each in an entry below:
- the read performance a drive declares, GET PERFORMANCE's reply and
  descriptors, as `drive_declared.read_performance` in the record, which
  moves to `cyanrip-diagnostics/14` (`3017be01`; our round 38 lap 8 S19,
  Platterpus's lap 9 S12). **Drive I/O never yet sent to a drive**
  (`docs/OPEN-ITEMS.md` HW-12);
- `--help` saying a disc without HDCD comes out 6.02 dB quieter under `-H`
  (`3718f12e`);
- two tests that pin what the suite did not: the AccurateRip path's missing
  Content-Type (`e16f64f4`) and the 450-frame window's edges (`c049cdfe`).

**Nothing built is held back.** Asked for and not in it, each with its reason:
- **`Disc MCN:` printed always** (our round 38 lap 3 S17) waits for
  Platterpus's reader, as their lap 4 S11 asked.
- **`Ripping errors:` as named counts** (their round 38 lap 4 S12) is worded
  in our round 41 lap 1, and ships after a release of theirs reads both
  wordings, with a data track's cancel no longer counted (US-24).

**The derived files regenerated for `.33`**: the provider contract, the golden
reference and interrupted sample, and the dependency map with its SBOM. Only
the version, the build tag, timings, timestamps and where the sample's signal
landed change.
They were **generated by `965ca8b7`** and **committed in the commit carrying this sentence**.

**The golden reference and interrupted sample regenerated for the record's
`/14`**: both records name `cyanrip-diagnostics/14`, and an image asks no
drive, so `drive_declared` stays `null`; only the schema, the build tag,
timings, timestamps and where the sample's signal landed change.
They were **generated by `19a2ee7c`** and **committed in the commit carrying this sentence**.

**Round 41's new findings are open items.** Dumbass session read EAC's
`Pre-gap length  0:00:02.10` and `0:00:01.25`, hundredths of a second, as
seconds and frames in our round 39 lap 7 S25, and sent Platterpus a question
about a difference of 160 and 100 frames against our 158 and 94 or 95 that
does not exist: EAC's own cue sheet gives 158 and 94. `R41-10` now says so,
and lap 1 corrects S25. Two more: a cancel still counts one ripping error on
a data track (US-24), and two comments may misdescribe FFmpeg 6.1.1's
muxers (US-25). UP-2 gains an AVIF cover that aborts upstream, fixed here at
`af89fcc`.

**The `Accurip 450:` checksum's window is pinned at both edges.** A mutant
moving its lower bound by one sample survived the suite, recorded in
`docs/SETTLED.md` as needing a disc whose length hit the window exactly. It
needs no disc: `tests/checksums.c` feeds `crip_process_checksums()` a sample
just inside and just outside each edge, and fails when either edge moves by
one. `docs/OPEN-ITEMS.md` US-7 leaves.

**The NULL `Content-Type` guard in the AccurateRip path is under test.** It
was fixed long ago and never pinned, because it sat inside
`crip_fill_accurip()`, which only a live curl handle reaches. The check is
now `crip_ar_type_is_binary()`, and `tests/arresp.c` asks it about a missing
header, the binary type, `text/html` and an empty one. With the guard
removed the compiler refuses the test's NULL, and built anyway the test
segfaults. `docs/OPEN-ITEMS.md` US-8 leaves.

**`--help` says what `-H` does to a disc without HDCD**: `Enable HDCD
decoding; a disc without HDCD comes out 6.02 dB quieter`, for `.33`, as the
owner decided on 2026-11-16. Announced in round 41's lap 1, since
`docs/seam-commands.md` copies the help text; its `-H` row changes in the
shared documents' next version. `docs/OPEN-ITEMS.md` US-3 leaves.

**The record keeps the read performance the drive declares, for `.33`**, as
our round 38 lap 8 S19 proposed and Platterpus's lap 9 S12 accepted, a
record field before a log line. After any `-S`, a drive is asked GET
PERFORMANCE (ACh) for its nominal read performance, and
`drive_declared.read_performance` keeps the reply as every other
declaration is kept, with its descriptors read out: a start and end LBA and
the kilobytes of 1000 bytes per second declared at each. `null` where it was
not asked, because the drive did not open. The schema moves to
`cyanrip-diagnostics/14`; Platterpus's readers match the prefix, not the
number (`platterpus@34d20333:src/platterpus/ripper_ending.py:104`). A
declaration, not a measurement: `Extraction speed:` stays the measurement.
**Drive I/O, not yet run on a drive** (`docs/OPEN-ITEMS.md` HW-12): no image
driver answers the command, so the suite pins the parse and the record's
shapes, and each fails with its piece removed.

**The owner's decisions of 2026-11-16 are recorded in `docs/OPEN-ITEMS.md`**,
on their word *"do all recommendations"*:
- **Taken into round 41:** Platterpus's transport rule and K1's amendment go
  into protocol v10 (R41-5); their rule that a script names no round,
  release or build it did not read from the run is accepted (R41-8); our
  `Pregap sample peak:` line is asked about once more (US-21).
- **Built next:** the declared speed field in `.33` (R41-2), with `Disc MCN:`
  held for Platterpus's reader (R41-1); a Fedora CI job (US-23); upstream
  items 29 to 31, then 24 to 31 filed together (UP-2, OW-8); a list of the
  patches we carry over upstream (US-18).
- **Declined or dropped, and their rows gone:** the black-box sweep keeps
  running alone, since it takes 93 s of the suite and its outside-root check
  needs a quiet machine; copying track 3's FLACs off the rig, which round
  40's run overtook by locating its misreads; a list of upstream's
  third-party forks, which nothing would read.
- **Deferred:** a static Linux binary (OW-7), until the Fedora job has run a
  while.

**The README says `-H` makes a disc without HDCD 6.02 dB quieter**, and
that the log's checksums are of the read, before the filter. The owner
decided on 2026-11-16 to document the level rather than compensate it:
whether a disc carries HDCD is known only after encoding, and Platterpus
never sends `-H` in a rip. `--help` says so from `.33`, announced in round
41's lap 1, because the help text is CLI surface and `docs/seam-commands.md`
copies it.

**`.32` is on the stable channel**, at `edb73dd`, on the owner's word of
2026-11-16 to take every recommendation put to them that day. Round 40 closed
`GO`/`GO` on it, and it is the build Platterpus pins. Stable had been `.23`,
nine releases back, since 2026-10-16: it still printed the false `C2 errors:
unsupported by drive` and predated `.29`'s fixes to the cover-art line and to
`Ripping errors:` under `-Z`. Ledger row 44 names the commit row 43 published
on beta, so nothing was rebuilt; its suite from a clean checkout is
`docs/release-evidence/edb73dd-suite.txt`. Both channels now resolve to seq 44.

**`docs/README.md` maps the folder by kind.** Every file in `docs/` is now
named as living, shared or agreed with Platterpus, generated, record, or
history, with whether it is current and how it may change, so a reader
knows before citing a file whether it is the current word or a record of an
old one. It names the three files to start from: `OPEN-ITEMS.md`,
`SETTLED.md` and `handshake/STATUS.md`.

**The history index lists the KNOWN-ISSUES file this pass created.**
Dumbass session wrote `docs/history/KNOWN-ISSUES-2026-11-16.md` and an index
of `docs/history/` in the same pass, and left the one out of the other.

**Three finished plans kept in place say so at the top.** Each is cited
from code or the protocol, so it cannot move to `docs/history/`, and each
read as live work. `docs/ROUND-22-PLAN.md`'s index still said item 2 was
*not started* and item 3 had not begun, two months after `394ab17` and
`9207def` closed them; every item is now marked closed, with the commit that
closed it. `docs/DEPENDENCY-PLAN.md` names the open-items rows its last
steps went to, and notes that its evidence-scan watch item was done at
`0994170`. `docs/handshake/PROPOSAL-release-cycle.md` says `PROTOCOL.md` v7
§15 is the text that binds.

**`docs/upstream/` says where each report and sync stands.**
- **Reports:** its README said twenty-two drafted and twenty-five rendered.
  It now says twenty-seven in the reports file plus report 8, twenty-eight
  rendered, 1 to 23 filed and 24 to 28 waiting.
- **Syncs:** two sync records still called themselves analyses written
  before a merge that had happened, and now record it (`604f980`,
  `56da02eb`). The rc3 record names the pull request that landed it.

**The README's stale statements are corrected.**
- **Dependencies:** they name Meson 0.62 and Python 3.11, which the build
  requires, and the build command is `meson setup build`.
- **`-s`:** it is required on a drive, and a disc image needs no offset.
- **Compression levels:** FLAC, WavPack and ALAC give theirs as defaults that
  `--encoder-option` overrides.
- **`-T os_simple`:** it is described.
- **The cache probe:** it counts seventeen agreeing runs, where it said
  five.
- **Versions:** they are matched on upstream's version, not on `0.9.4-rc2`.

**`SETTLED.md`'s stale rows are corrected in place.**
- **Counts:** the argv probe counts are dated, with today's beside them.
- **Names:** the record's schema is `/13`, the retired letters are named,
  and the upstream mirror is `648b1dd`.
- **Upstream reports:** 24 to 28 are listed as unfiled, where it said 24
  to 26.
- **Checked now:** a 2020 claim it called unchecked is checked, and HR-1.7's
  rule says it held from round 32.
- **C2:** the hardware row says the drive answered for C2 by `sg_raw`, not
  that C2 was never run.
- **The ask to Platterpus:** an ask about their schema set is marked stale.
  The set is their manifest's, and they have read this record since `/10`.
- **Home path:** a home path is now `~`, as the owner's rule asks.

**The handshake README's procedures run as written.**
- **Filing a run:** its first command block had failed since HR-2's move. It
  is now the one flow that works: staging folder, reading, README, filing,
  fetching.
- **Writing our lap:** it now asks for the two version fields our laps
  dropped in round 37.
- **Taking in a peer lap:** it now says what a closing lap regenerates.
- **Cutting a release:** the manifest step names its file.
- **Running cyanrip by hand:** the suite's flags include `-U`.
- **The round table:** a blank line broke it after round 13 on GitHub.
  Rounds 30 and 36 now give their verdicts and dates.

**`CLAUDE.md` names `docs/OPEN-ITEMS.md` as the one list**, to be reviewed
whole before each round's opening lap, and its table of what has run on a
drive gives way to the list's *Needs a drive*, which it no longer duplicates.

**`STATUS.md` says where things stand on 2026-11-16.** Its *Now* section was
dated 2026-10-16 and listed rounds up to 36, Platterpus at 0.7.113 and
upstream at a commit two syncs old; it now names round 40's close, round 41
ours to open on `.33`, their 0.7.125 and upstream at `648b1dd`. Its open rows
are short and each names its rows in `docs/OPEN-ITEMS.md`; the upstream row no
longer carries the tracker's URL, and the next run names `.33`.

**`KNOWN-ISSUES.md`'s remaining entries say what is true now**: shipped fixes
name their release instead of "not yet released", the cache fix counts
seventeen agreeing runs where it said five, the timeout entry records that its
settling runs were done in September, and the pregap entry gives track 9's
counts since `.29`: no log in any run since has read it as 94 frames.

**`KNOWN-ISSUES.md` holds only what is open, 955 lines from 1,444.** Ten items
fixed and pinned by a test moved word for word to
`docs/history/KNOWN-ISSUES-2026-11-16.md`, with the closed parts of three
more and the table of what has not run on a drive, now
`docs/OPEN-ITEMS.md`'s *Needs a drive*. The history file's table gives each
item's fix, release and test. Dumbass sessions, ours, left six of them saying
"not yet released" about fixes that shipped in `.29` and `.30`, and the C2
entry open after `.32` fixed it.

**Every open item is now in one list, `docs/OPEN-ITEMS.md`**, and ten finished
plans, audits and research notes moved to `docs/history/`, on the owner's word
of 2026-11-16 to consolidate the documentation before round 41. Open items
had lived in seven places that disagreed: `STATUS.md`'s open rows, three
separate lists of what has not run on a drive, `KNOWN-ISSUES.md`, the plans'
undone steps and the laps' round summaries. The list carries round 41's
proposed items, ours, Platterpus's, the owner's, what needs a drive, and
upstream's, each pointing where its detail lives. `docs/history/README.md`
says what each archived file was and where its open steps went; the files
moved byte for byte.

**The release manifest regenerated for round 40's close**: `round_closed` is
now `true` for `.32` on beta; no channel moves.
It was **generated by `872ff161`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for round 40's
close**: their `Handshake:` line now reads round 40 closed.
They were **generated by `0b00d72f`** and **committed in the commit carrying this sentence**.

**Round 40 is closed, `GO`/`GO`, approving `.32` at `edb73dd`.** Platterpus's
round 40 lap 4, filed byte for byte from their `main` at `34d20333`, declares
`GO` on G1 to G3 by its own reading of the same rip, and moves their
`FORK_PIN` to `edb73dd`. It takes our lap 3's two questions as its own
defects: `kept_read_began` names the whole-disc read whatever read the files
carry (their TASKS R155), and the CTDB repair's parenthetical names the
securing pass's reads whatever read was repaired (R156). Round 41 opens on our
next build.

**The golden reference and the interrupted sample regenerated for our round 40
lap 3**: their `Handshake:` line now names round 40's lap 3.
They were **generated by `8fc88cc2`** and **committed in the commit carrying this sentence**.

**Our round 40 lap 3 is sent, `GO`**, released in its pull request on the
owner's word of 2026-11-16, *"Release GO on merge"*. It reads round 40's rip
as meeting all three gates: every `.32` log prints the new `C2 errors:` line
and Platterpus's records keep it as `not_declared`; all 14 tracks are verified
in each of the five whole-disc rips; and the bundle is filed with its manifest
rows. It notes that their lap 2 S9 dropped G2's last clause when restating it,
and asks two questions about their record: which read `kept_read_began`
describes, and which read rip 1's track 5 repair started from. Round 40 closes
when their reading lap declares `GO`, and this is our last lap of the round.

**Our lap checker refuses a `term:` naming two close conditions.** Dumbass
draft of our round 40 lap 3 put two references in one `term:` field; our
checker counted both and read the lap well formed, while Platterpus's reads
only the first and refused the `GO` for the condition it never saw.
`PROTOCOL.md`'s template gives one reference per status, so ours now says so
(`tests/lap_statements.py`, revert-proved); no filed lap used two.

**Round 40's rip is filed**: `.32` through Platterpus's 0.7.125 on 2026-11-14,
on our evidence branch at `589db536` with 212 manifest rows, every rip's
`--diagnostics` record among them. The folder's README reads it against round
40's gates. Every `.32` log prints `C2 errors:      not declared by drive
(capabilities page, not measured)`, and Platterpus's records keep it as
`not_declared`. All 14 tracks are AccurateRip-verified in all five whole-disc
rips, track 3 from a drive read and track 5 from Platterpus's CTDB repair, as
in round 39. Track 3 misread in a second no run had shown, 245, and eight of
its values are new to our record. The cache table gains its thirty-fourth
row.

**The golden reference and the interrupted sample regenerated for our round 40
lap 1**: their `Handshake:` line now names round 40's lap 1.
They were **generated by `ab0128a9`** and **committed in the commit carrying this sentence**.

**Our round 40 lap 1 is sent**, opening round 40 on `.32` at `edb73dd`, released
in the same pull request on the owner's word of 2026-11-13. It names the three
`C2 errors:` values the contract cannot show, since its row is a format, and
the run of Platterpus's released reader on each. It answers their round 39 lap
6 S17's third question with what both cache probes measured on this drive and
no verdict. It proposes round 40's goal: one default whole-disc rip of `.32`
through their first release naming it under review, printing `not declared by
drive (capabilities page, not measured)`, with all 14 tracks verified as in
round 39.

0.9.4-rc3+platterpus.32 — 2026-11-13 — **beta**; **stable** from 2026-11-16
===============================================
**For users:**
- `C2 errors:` says what the drive's capabilities page declares, not what the drive can do: `.31`'s `unsupported by drive` was false on a drive whose page denied C2 and which returned C2 pointers anyway. A disc image says `unknown (image)`.
- Under `-Z`, the footer's `Secure re-reads:` line can read `every track converged or matched AccurateRip`.
- The stall watchdog names the drive call it waits on from the drive's open to the first pregap search.

**Released on the beta channel on the owner's word of 2026-11-13**, *"do your
own thing if you can without their input"*, given to our question whether to
build the two `C2 errors:` wordings into `.32` and release it. Every change in
it was agreed with Platterpus in round 39, and their 0.7.123 reads its new
`C2 errors:` values. Round 39 closed on `.31`; round 40 reviews `.32`. Beta is
this side's choice under v8 E3, and the stable channel stays `.23`.

**What it ships since `.31`**, each in an entry below:
- `C2 errors:` says what the capabilities page declares, and a disc image
  says `unknown (image)` (`372706fe`);
- `Secure re-reads: every track converged or matched AccurateRip`, the
  footer's third form (`220ee383`);
- the stall watchdog's names for the drive calls between the open and the
  first pregap search (`f2bb5619`).

**Nothing built is held back.** Asked for and not in it, each with its reason:
- **Our round 38 lap 3 S17 to S19 and lap 8 S19** (the `Disc MCN:` reason, the
  `Ripping errors:` count, `error_positions`' cap, a newline in the `-d` path
  or the drive's INQUIRY strings, and the declared speed line) wait for a
  round to agree them; none is built.
- **Which cache probe Platterpus's drive setup should trust** (their round 39
  lap 6 S17) is a question for round 40, not a change to this build.

**The derived files regenerated for `.32`**: the provider contract, the golden
reference and interrupted sample, and the dependency map with its SBOM. Only
the version, the build tag, timings, timestamps, where the sample's signal
landed and the image's `C2 errors:` line change.
They were **generated by `bfe2766d`** and **committed in the commit carrying this sentence**.

**The provider contract regenerated for the `C2 errors:` wordings**: every line
number after the call site moved; P2's row is `C2 errors:      %s` either way,
so the wordings themselves are named in our round 40 lap 1.
It was **generated by `372706fe`** and **committed in the commit carrying this sentence**.

**`C2 errors:` says what the capabilities page declares, not what the drive
can do**, for the next build. On 2026-11-11 the BDR-209D, whose page denies C2,
returned C2 pointers that flagged track 5's error, so `.31`'s `unsupported by
drive` was false on it. The line now says `not declared by drive (capabilities
page, not measured)` or `declared supported by drive (capabilities page), not
used`, the wordings our round 39 lap 3 S14 proposed, which Platterpus's 0.7.123
reads and our lap 5 S4 announced. A disc image says `unknown (image)`, as
`Accurate stream:` and `Recordable:` do: it said `unsupported by drive` where
there is no drive. A failed capabilities query still decides first, as
before: it is the stronger fact, and an image with a failed query is how
`tests/imagecap.c` reaches that arm (our first cut put the image first, and
`sc_drive_answers_as_answers` caught it). Platterpus's released reader takes
all three new values, run on each. `tests/drivecaps.c` fails four checks with
the old wordings restored.

**The golden reference and the interrupted sample regenerated for our round 39
lap 7**: their `Handshake:` line now names round 39's lap 7, closed.
They were **generated by `2a49776a`** and **committed in the commit carrying this sentence**.

**Round 39 is closed, `GO`/`GO`, approving `.31` at `e531a33` with Platterpus's
0.7.123**: our lap 7, released in its pull request on the owner's word of
2026-11-13, *"Release on their GO"*, answers their lap 6, which filed and read
the owner's EAC re-rip (G5) and declared `GO`. G1 to G5 are met in both sides'
readings. Lap 7 verifies their lap against their code. It answers two of their
three setup questions from ours: `-I` prints `C2 errors:` and `Accurate stream:`
without ripping, measured on an image, and nothing in our read path depends on
accurate stream. The third, which cache probe setup should trust, goes to round
40. Their `FORK_PIN` moves to `e531a33` on their side. Round 40 opens with our
lap 1 on `.32` once the owner releases it.

**The owner's EAC re-rip of 2026-11-12, read**: round 39's G5. Platterpus files
it beside the June logs, as our round 39 lap 1 S16 has it, so it is not on our
evidence branch. EAC 1.8 in secure mode, test and copy, on the BDR-209D at 18:17
by its clock: the file is UTF-16LE, 33,554 bytes, sha256
`a83dd4f43932b5a09c570daa209ea38117f3bbcba92b00b23a1c05fd5c0d38ab`, and holds
the log twice, identically. Twelve tracks match AccurateRip at confidence 200;
tracks 3 and 5 do not.
- **Track 3:** test `80035387`, copy `2AC1F945`, both values cyanrip has read
  from this drive: `80035387` on 2026-10-05 (`docs/rig-2026-10-05-174a134/`)
  and `2AC1F945` in the five-rip run's rip 1. CTDB places the copy's difference
  from its 1,426-submission entry at 04:04:68, in second 244, where our lap 3 S9
  places it from the per-second CRCs.
- **Track 5:** test `E0036697`, copy `6902BCF0`, cyanrip's two values. CTDB
  places the copy's difference at 02:24:59 and 02:24:72, both in second 144.
- **Track 4:** test `1D0079A1`, copy `60D796AE`, which AccurateRip matches.
  `1D0079A1` is the copy the 25 June EAC MP3 rip kept, and the one a cyanrip
  whole-disc rip of 2026-09-03 kept (Platterpus's round 15 lap 6).
- **Pregaps** match the three June EAC logs track for track: track 4 160 frames
  and track 9 100. Our status block has cyanrip's as 158 and 94 or 95; whether
  the two programs count the same span is not established.

EAC and cyanrip have read the same wrong values of tracks 3, 4 and 5 from this
drive. The log's `Filename` lines carry the owner's Windows home folder, which
the owner's rule turns to `~` in anything filed; changing any line breaks EAC's
log checksum, so how it is filed is Platterpus's call. They filed it at
`platterpus@00a3592b` as `output_reference/EAC_wav/eac_wav_police_classics_20261112.log`,
33,498 bytes, the folder written `<name>` at the owner's choice, with the
delivered file's sha256 in their README.

**The golden reference and the interrupted sample regenerated for our round 39
lap 5**: their `Handshake:` line now names round 39's lap 5.
They were **generated by `cff3368d`** and **committed in the commit carrying this sentence**.

**Our round 39 lap 5 is sent**, `OPEN`, under the standing word of 2026-11-03,
with Platterpus's lap 4 filed byte for byte from their `main` at `23c8c55c`. It
checks their lap against their code at their 0.7.123: their reader takes both
`C2 errors:` wordings our lap 3 S14 proposed, so our next build prints them
(S4), and every pass of theirs with `-Z` now sends `--reread-until-accuraterip`.
It writes their two seam cells, adopts the owner's two words of 2026-11-11 and
2026-11-12, and stays `OPEN` on G5's EAC re-rip, as our lap 3 S17 said.

**Platterpus's two cells of their round 39 lap 4 S5 are in `seam-commands.md`**,
written as given for them to copy: `--reread-until-accuraterip` is now sent on
every pass with `-Z`, and `--reread-time-limit`, whose cell said not sent, is
sent on the securing pass from `.28`.

**The dependency map regenerated for `tests/burn_means_writing.py`**, which
joins the tests that run `git`.
It was **generated by `c59c9e53`** and **committed in the commit carrying this sentence**.

**A burn writes a disc**, on the owner's word of 2026-11-11 that Platterpus's
round 39 lap 4 S10 relays, and a read from the drive is a rip. Dumbass both
sides called round 39's five back-to-back rips by the word for writing one,
which says the drive wrote when it only read. Our living text now says the
five-rip run: 24 lines across the Changelog, the status block, the handshake
README, three rig READMEs (each with a dated note) and two comments.
`tests/burn_means_writing.py` holds it there. It passes only lines about writing
a disc, and keeps the records as written: laps sent before the rule, every lap
of theirs, the evidence manifest, `docs/history/` and the released sections.
It fails with one of the 24 put back. Its first push found nothing on macOS,
whose `git grep -E` has no `\b`; it now greps a fixed string and finds the
word in Python, and its own guard against reading nothing is what caught it.

**The provider contract regenerated for the footer's third form**: P2 gains
`Secure re-reads: every track converged or matched AccurateRip`, and every line
number after the new waits moved.
It was **generated by `b5010024`** and **committed in the commit carrying this sentence**.

**The C2 probe's README named the wrong unnamed calls**, and now carries a dated
correction: the capabilities and `drive_declared` queries run before `Opening
drive...` prints, and the TOC is read inside the named drive open, so none of
the three can be where the lone `cyanrip -I` sat. Our round 39 lap 3 S13 and S16
name no call, and stand.

**The calls between the drive open and the first pregap search name
themselves to the stall watchdog**, for the next build: the speed setting, the
lead-out address lookup, the first track number lookup, the last-session query
and a data track's track format query. On 2026-11-11 a lone `cyanrip -I` on
the BDR-209D printed nothing after `Opening drive...` for 300 s. The open is a
named wait, so it was past it, in a call nothing named; which one is not
known. Dumbass `.31` named the waits on either side of these and left the gap
between them unnamed. `tests/slowcall.c` makes
one of these calls sleep 12 s after the open. `sc_named_waits_after_the_open`
reads the watchdog's line for the last-session query and the lead-out lookup;
with either name removed, the 12 s pass in silence, as on the rig. The `Still
waiting:` line's shape is unchanged; only its `<what>` gains values. Not run on
a drive.

**`Secure re-reads: every track converged or matched AccurateRip`**, for the
next build. A track `--reread-until-accuraterip` ends on an AccurateRip match
neither converged nor failed, so `.31` printed no footer line when one did and
none failed. The wording is our round 39 lap 1 S7's. Platterpus's lap 2 S5
accepted it with two requests, and our lap 3 S2 took both:
- the `did not converge` form still names repeat-limit and time-limit tracks
  only;
- without a match, the line is `every track converged`.

`tests/logrender.c` holds four new cases, and fails with the form removed.

**The golden reference and the interrupted sample regenerated for our round 39
lap 3**: their `Handshake:` line now names round 39's lap 3.
They were **generated by `2866f8bf`** and **committed in the commit carrying this sentence**.

**Our round 39 lap 3 is sent**, `OPEN`, under the standing word of 2026-11-03,
with Platterpus's lap 2 filed byte for byte from their `main` at `f8b1e657`. Both
sides read the five-rip run the same, and each side's `block_crcs` comparison
reproduces the other's. The lap does four more things:
- It owns the defect their lap found: our filing of 2026-11-10 dropped 26
  records they had bundled.
- It reads the C2 probe, which meets G4.
- It proposes `C2 errors:` wordings that say what page 2Ah declares.
- It writes two of their seam cells.

The round waits on G5, the EAC re-rip. The lap was ready when the probe
arrived, so it was rewritten to read the probe before it went out.

**Round 39's C2 probe is filed** on our evidence branch at `74b6f0a`
(`docs/rig-2026-11-11b-c2probe/`). It is Platterpus's runner on the BDR-209D,
2026-11-11 from 22:54Z, its 56 files matching the sender's hashes. What it shows:
- **The drive returns C2 error pointers,** though its capabilities page says it
  cannot. It flags three bytes of track 5 at 02:24:59 in four reads of four,
  where CTDB places track 5's three wrong samples.
- **No bit is set at track 3's three probe LBAs.** Since the probe drops the
  audio, that says nothing about whether those reads were wrong.
- **Our own header line is wrong on this drive.** Every log says `C2 errors:
  unsupported by drive`, which repeats the capabilities page. KNOWN-ISSUES
  records it; a wording goes to Platterpus first. CLAUDE.md's C2 row now says
  what was measured.
- **The two-read check did not finish in 300 s,** alone or in a pair. The lone
  read printed nothing past `Opening drive...`, and the kernel reset the SATA
  link 92 s in.

**Two of Platterpus's cells written into `seam-commands.md`**, as their round 39
lap 2 S7 gives them: `--reread-until-accuraterip` and `--prefer-accuraterip-match`.
`--reread-time-limit`'s cell, which they call stale, waits for their wording.

**The 26 `--diagnostics` records of 2026-11-10 are filed late**, on our
evidence branch at `b8bb129` (`docs/rig-2026-11-10-5cc1c6b-records/`), from the
same bundle as that run. Platterpus's bundle carried them, and our ingest tool
dropped them, which `b6e7755e` fixed. Our round 39 lap 1 S9 and S10 said no
record of that date was filed, and asked Platterpus to bundle what they already
had: dumbass us blamed the bundle for our own tool. In them, track 3's
`3D8FCF0C` differs from `59D352DD` in second 251 alone, as in the five-rip
run. Each value's per-second CRCs match the run's.

**Round 39's five-rip run is filed** on our evidence branch at `f6b9188`
(`docs/rig-2026-11-11-e531a33/`): `.31` through Platterpus's 0.7.122,
2026-11-11 from 12:34:47Z, with all 83 of its `--diagnostics` records. Its
script's verdict is not a pass: 651 passed and 1 failed, the same `expect-ctdb
whole` on track 5's read as on 2026-11-10. What it shows:
- **Track 3.** It came from the drive as `59D352DD` in all five rips.
  Each whole-disc read got it wrong, and Platterpus's securing pass got it
  right.
- **The new rule's first run on a drive.** `--reread-until-accuraterip`
  overruled an agreement on `3D8FCF0C` in rip 3 and kept the read
  AccurateRip matched. It also overruled `E0036697` on track 5 in every pass,
  each of which ran to its limit.
- **G4's comparison.** Every wrong read of track 3 differs from the right one
  in a single second (244, 251 or 252), and track 5's two values differ only
  in second 144.

KNOWN-ISSUES' cache table gains the run's row.

**`tools/ingest-bundle.py` files cyanrip's `--diagnostics` records.** It filed
text files and the run's verdict files only, so every `.json` was named as not
filed. Round 39's five rips carried 83 records under `ripperdiagnostics/`, the
per-second CRCs our round 39 lap 1 S10 asked Platterpus to bundle, and the tool
dropped all 83. Dumbass tool: we asked for the records and then filed none of
them. A record is now known by its own `schema`, never by its name or folder.
Any other `.json` is still named as not filed. `tests/ingest_bundle.py` holds
both cases, and fails with the change reverted.

**The golden reference and the interrupted sample regenerated for our round 39
lap 1**: their `Handshake:` line now names round 39's lap 1.
They were **generated by `72adeea5`** and **committed in the commit carrying this sentence**.

**Our round 39 lap 1 is sent, and round 39 is OPEN** on `.31` at `e531a33`
with Platterpus's 0.7.121, released in the pull request that publishes `.31`,
on the owner's word of 2026-11-11 on our round 38 lap 18, which named this lap.
Its goal is the one both sides agreed in round 38: five default whole-disc rips
in a row on the reference disc and the BDR-209D, each with all 14 tracks
AccurateRip-verified. The lap does four things:
- It announces `--reread-until-accuraterip` as built, naming five points the
  spec left open. One: the footer stays silent after a track that AccurateRip
  ended, and a wording is proposed for later.
- It reads the filed record for G4's comparison. Track 5's four values differ
  only in second 144, 02:24, where CTDB places its error. Track 3's half needs
  the `--diagnostics` records the rips wrote and the bundles left out. The
  first draft said none of those rips passed `--diagnostics`: dumbass us read
  a command line cut at 260 characters. A recount over every filed log found
  65 of 66 did, plus the one `Other read:` line that settles track 5.
- It reads track 9's undecided sector in the drive's own sub-channel.
- It retires our runner.

**The dependency map regenerated for the retirement**: `pgrep` and `pkill`
leave it, and `bash` no longer lists the runner's test.
It was **generated by `085e394c`** and **committed in the commit carrying this sentence**.

**Round 38's drive-test runner and round 16's rig script retired**, as our
round 38 lap 18 S3 said: `tools/rig-drivetest.sh` and its test, and
`tools/rig-round16.sh` with its grader `tools/round16-accept.py` and that
grader's test. Platterpus's runner carries the C2 probe now
(`platterpus@863d2fdc:docs/rig-scripts/drivetest.sh:633-730`), and round 16's
run is history. `docs/JOINT-SCRIPT-RUNBOOK.md` cited `tools/rig-round16.sh:372`
and called that citation live, but the line it meant was 375: dumbass us left
a stale line number vouched for, so it now cites
`cyanrip@b45b40e4:tools/rig-round16.sh:375-376`, the script's last version.
`pgrep` and `pkill` leave the dependency map with the runner's test. The SETTLED
row that re-ran the grader is now a past measurement naming the copy that ran,
and `tests/tool_patterns.py` stops timing the `Invoked as:` pattern only the
grader used.

0.9.4-rc3+platterpus.31 — 2026-11-11 — **beta**
===============================================
**For users:**
- New, `--reread-until-accuraterip N`: under `-Z`, when a track's reads agree on a result AccurateRip does not match, and AccurateRip holds that track at confidence `N` or more, reading goes on until a read matches, or until `-r` or `--reread-time-limit` stops it. Refused without `-Z`.
- The stall watchdog names the drive command it waits on, for each command after the drive opens.

**Released on the beta channel on the owner's word of 2026-11-11**, relayed in
the coordinator's note the owner gave this session: *"both applications
release their next version with everything fixed so far, nothing held back, so
the next test burn tests all of it at once."* It goes out before Platterpus's
0.7.122, which reads it and sends its new option. Round 38 closed on `.30`;
round 39 reviews `.31`, and its pin moves on the owner's word. Beta is this
side's choice under v8 E3, and the stable channel stays `.23`.

**What it ships since `.30`**, each in an entry below:
- `--reread-until-accuraterip CONF`, which reads on past a `-Z` agreement
  AccurateRip does not match (`85808ae6`);
- the stall watchdog naming each drive command after the drive open
  (`b1264f9c`), with its own copy of the name (`3e43ca74`).

**Nothing built is held back.** Asked for and not in it, each with its reason:
- **The `block_crcs` comparison** of track 3's and track 5's wrong reads. No
  filed record holds a wrong read's per-second CRCs: none of the twelve filed
  JSON files of 2026-11-03 to 2026-11-10 has a `block_crcs` array, and no filed
  log of those dates has an `Other read:` line. Round 39's `-Z` rips print both.
- **A drive report for any drive** (Platterpus's TASKS R137 part 1) shipped in
  `.30`. `--diagnostics` with `--read-vendor-settings` writes `drive_declared`:
  INQUIRY, every GET CONFIGURATION feature, MODE SENSE of every page under all
  four page controls, and the vendor read where a row names the drive, as the
  record filed for 2026-11-09 shows
  (`docs/rig-2026-11-09-5cc1c6b/session/dumps/cyanrip-vendor.json`). `.31` adds
  nothing to it.
- **`docs/KNOWN-ISSUES.md`'s open entries** need a drive or the seam. Track 9's
  undecided sector now has this drive's raw and formatted Q (`14b3e478`), and
  only a second drive settles it.

**The derived files regenerated for `.31`**: the provider contract, the golden
reference and interrupted sample, and the dependency map with its SBOM. Only
the version, the build tag, timings, timestamps and where the sample's signal
landed change.
They were **generated by `6eacb8b3`** and **committed in the commit carrying this sentence**.

**The provider contract regenerated for `--reread-until-accuraterip`**: its
option row, its refusal, the early-end `Done;` head, the eight overruled limit
lines and the `Secure re-read:` row, with every line number after them moved.
It was **generated by `85808ae6`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for our round 38
lap 18**: their `Handshake:` line now reads `round 38 lap 18 closed, verdict GO`.
They were **generated by `fccffa4b`** and **committed in the commit carrying this sentence**.

**Our round 38 lap 18, `GO`, is sent, and round 38 is CLOSED**, released in
its pull request on the owner's word of 2026-11-11, *"Write and release"*,
with Platterpus's lap 17, `GO`, filed byte for byte from their `main` at
`863d2fdc`. The round approves `.30` at `5cc1c6b` with their 0.7.121. Lap 18
settles the six assumptions with them (A1 refuted, A2 refuted for seating and
unsettleable for speed, A3 and A6 confirmed, A4 and A5 unsettleable), reads
their port of our C2 probe as matching ours, and agrees round 39's goal and
`.31`'s `--reread-until-accuraterip` rule. Its first draft left out
`HANDSHAKE-AGREED-CHANGES`, and the gate read round 38 `OPEN` beside a STATUS
saying `CLOSED`: dumbass us wrote a closing lap without the close's ledger, so
the ledger went in before it was sent. Round 39 opens with our lap 1 on `.31`.

**The golden reference and the interrupted sample regenerated for our released
round 38 lap 16**: their `Handshake:` line follows the lap.
They were **generated by `d2f99e4d`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for our held
round 38 lap 16**: their `Handshake:` line follows the lap.
They were **generated by `1b879190`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for our round 38
lap 16**: their `Handshake:` line now names lap 16, and nothing else they print
changed but the build tag, timings, timestamps and where the sample's signal
landed.
They were **generated by `a26ba90d`** and **committed in the commit carrying this sentence**.

**Our round 38 lap 16 is sent**, released in its pull request on the owner's
word of 2026-11-11, *"Release it"*, given once the coordinator's four edits
were asked for: plain words in S5, round 39's goal proposed (S12), `.31`'s
`--reread-until-accuraterip` rule specified (S13), and a one-off C2 probe
(`drivetest.sh c2`) offered until Platterpus's runner carries it (S9). It
went out with Platterpus's lap 15 filed byte for byte from their `main` at
`68291336`. Both are `OPEN`.
It reads every phase of the drive test, the Full run of 2026-11-10 filed on
our evidence branch at `60b545e` with this lap: track 5 never verifies, and
track 3 verifies 12 of 37 rips whatever the session, seating or build. It
names A2 refuted and A4 and A5 unsettleable, leaves A3 to Platterpus's repair
record, sends them our C2 probe and two-read check for their runner, and
retires `tools/rig-c1-probe.sh`. It corrects our own README of the Full run,
which counted a two-track rip as the whole-disc one: dumbass parse.

**`.31`: `--reread-until-accuraterip CONF` reads on past a wrong
agreement**, as our round 38 lap 16 S13 specified and Platterpus's lap 17 S8
accepted. On the reference disc, `-Z` agreed on track 5's `E0036697` after 3
reads on 2026-11-10, and AccurateRip matches that read at frame 450 only.
With the option, under `-Z`, an agreement on a read AccurateRip does not match
(whole-track v1 or v2) does not end a track AccurateRip holds at confidence
CONF or more. The track ends at a read AccurateRip matches at CONF or more,
which is kept, or at `-r` or `--reread-time-limit`, where
`--prefer-accuraterip-match`'s keep rule applies. It is refused without `-Z`.
New lines, for Platterpus's reader:
- the early-end head `Done; (read N matches AccurateRip at confidence C;
  agreement on X overruled by AccurateRip; kept Y, read M times)`;
- eight limit lines with `agreement on X overruled by AccurateRip` after
  `agreed`;
- the row `Secure re-read:  matched AccurateRip after N reads (agreement on X
  overruled)`.
The rule is `tests/spool.c`'s to drive, since no scenario reaches
AccurateRip. The loop that calls it has not run until a drive and AccurateRip
meet in round 39.

**`.31`: a stall after the drive open says what it waits on.** `.30` went
silent for 110 s twice on the BDR-209D, on 2026-11-05 after `Opening
drive...` and on 2026-11-06 after `Track 2 info:`, inside commands no
heartbeat covered. The pregap searches, the ISRC reads and the Q-frame ISRC
search now name their track to the stall watchdog, and the MCN and CD-TEXT
reads name themselves, so a stall prints `Still waiting: the ISRC read for
track 2 has not returned after 10s`; the watchdog keeps its own copy of the
name. New values of an existing stdout line, for Platterpus's next lap.

**The provider contract regenerated** for the source lines that moved.
It was **generated by `b1264f9c`** and **committed in the commit carrying this sentence**.

**The 2026-11-09 drive test filed and read**: phases 1 to 3 on `.30` through
Platterpus's 0.7.121 and their runner, filed on our evidence branch at
`198ee58` as `docs/rig-2026-11-09-5cc1c6b`. Track 5 never verifies (18 of 19
reads `E0036697`); track 3 verifies 7 of 22, ten of its wrong reads one
value; wiping the disc and asking 4x or 24x changed neither, every rip
reading at 2.9x to 3.5x; and Pioneer's Drive Utility does not reach the
BDR-209D, so no PureRead setting can be changed on this rig.

**The golden reference and the interrupted sample regenerated for our round 38
lap 14**: their `Handshake:` line now names lap 14, and nothing else they print
changed but the build tag, timings, timestamps and where the sample's signal
landed.
They were **generated by `b124d453`** and **committed in the commit carrying this sentence**.

**Our round 38 lap 14 is sent**, released in its pull request on the owner's
standing word of 2026-11-03 and their word of 2026-11-05, *"When done release
the next lap for platterpus if it is yours to do so"*, with Platterpus's lap 13
filed byte for byte from their `main` at `3bb0e3a3`. Both are `OPEN`. It reads
the first sitting on `.30`, filed on our evidence branch at `85f3be5`: the
drive's settings block read the same by `sg_raw` and `.30`, its two
disagreeing C2 answers, and Run A's rescan dying with two of the app's disc
reads running at once. It writes their cell into the `--read-vendor-settings`
row, fixes the vendor fixture their lap 13 caught, and hands the drive test
to `tools/rig-drivetest.sh`, the runner the owner holds, asking which runner
both sides keep after this run, since dumbass both of us built one.

**The dependency map and SBOM regenerated**: the drive-test runner's test
asks `pgrep` and `pkill` about its own stand-ins, two programs new to the
tests.
They were **generated by `50518326`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for our round 38
lap 12**: their `Handshake:` line now names lap 12, and nothing else they print
changed but the build tag, timings, timestamps and where the sample's signal
landed.
They were **generated by `04d87682`** and **committed in the commit carrying this sentence**.

**Our round 38 lap 12 is sent**, released in its pull request on the owner's
word of 2026-11-05, *"ya, i think it makes sense to do our testing with the
new release and everything it has already improved"*, with Platterpus's lap
11 filed byte for byte from their `main` at `ab40cd2f`. Both are `OPEN`.
- **Round 38's pin moves to `.30` at `5cc1c6b`** from `.29`, on that word,
  and the drive test moves with it: the runs are `.30`'s once a Platterpus
  release names it. Their readers of `.30`'s forms landed at their
  `00895291`.
- **It answers their S2**: the flag is `--read-vendor-settings`, the field
  `drive_declared.vendor_settings`, the reply kept whole in hex beside
  PureRead's support and mode, with the record's three shapes written out.
  Their reader passes over the new field, so it breaks nothing there.
- **It proposes two things for their sheet**, theirs to take or leave: a
  `cyanrip -I` read of the vendor settings beside the `sg_raw` dump in phase
  1, so two programs read one command; and a line telling the owner to set
  `$RIPS` again at sitting 2 in a new terminal, without which Run B can
  overwrite Run A's folders.
- **A `seam-commands.md` row for `--read-vendor-settings`**, PP `?`, for them
  to copy with their cell.

0.9.4-rc3+platterpus.30 — 2026-11-05 — **beta**
===============================================
**For users:**
- Under `-Z`, every distinct read of a track is kept in the `--diagnostics` record, now `cyanrip-diagnostics/13`, and the track block has an `Other read:` line for each read not kept.
- New, `--keep-every-read DIR`: under `-Z`, saves every distinct read, the kept one too, as a WAV file in `DIR`.
- Before the rip, cyanrip asks each drive, read-only, everything it declares (INQUIRY, GET CONFIGURATION and MODE SENSE), and keeps the answers in the record.
- New, `--read-vendor-settings`: one read-only settings query, sent only to a drive cyanrip's table names (Pioneer's so far), its answer kept in the record; refused without `--diagnostics`. No drive had answered this or the declarations when this was released.

**Released on the beta channel on the owner's word of 2026-11-05**: *"ya, i
think it makes sense to do our testing with the new release and everything it
has already improved"*. Round 38's drive test moves to it on the same word, so
round 38 reviews `.30` and our lap 12 moves its pin from `.29`, as our lap 5
moved it from `.28`. The test then waits on a Platterpus release that reads
`.30`'s forms, which their lap 9 S10 undertakes to read first. Beta is this
side's choice under v8 E3, as `.29`'s was, and the stable channel stays `.23`.

**What it ships since `.29`**, each in an entry below:
- every distinct `-Z` read of a track kept in the `--diagnostics` record at
  `/13`, one `  Other read:` line in the track block for each read not kept,
  and `--keep-every-read DIR` saving each as WAV (`e81d318a`), its folder's
  trailing slash dropped (`d2af4d54`);
- everything the drive declares, asked in full and kept raw in
  `drive_declared`: INQUIRY, GET CONFIGURATION for every feature, and MODE
  SENSE for every page under each page control (`1602486f`);
- `--read-vendor-settings`, a read-only vendor settings query, opt-in and
  sent only to a drive a row of its table names, Pioneer's settings block
  first, its reply and PureRead read from it kept in `drive_declared`
  (`3c8b002a`);
- the build tag's short hash pinned at seven characters (`31afbf12`).

**No drive has run it.** Every read kept, what the drive declares, and the
vendor query wait for the owner's runs, round 38's drive test on `.30`:
an image reaches none of the drive's answers, and whether the rig's BDR-209D
answers Pioneer's buffer `F4h` at all is what the first run will show.

The provider contract, the golden reference, the interrupted sample and the
dependency map were **generated by `0c276fce`**, the commit naming the
release, and committed at `5cc1c6b3`, the candidate. **Published at
`5cc1c6b`**, ledger row 41, `release_seq` 41, after the suite passed there in
a fresh worktree, 170 of 170 with one run header
(`docs/release-evidence/5cc1c6b-suite.txt`), and a `git archive` build of it
with `-Ddeclare_released=true` named itself `g5cc1c6b`, ripped
`tests/fixtures/cdda.nrg` 2 of 2 tracks with 0 ripping errors, logged
`-- released build`, and verified with `-Y`, where a copy with one number
changed failed it. STATUS names `.30` released and `.31` next; round 38's pin
moves to `.30` with our lap 12.

**The provider contract regenerated for `--read-vendor-settings`**: the flag,
its refusal, and the fields of `drive_declared.vendor_settings`, listed as
emitted in the source and never observed, since every record it reads comes
from an image.
It was **generated by `3c8b002a`** and **committed in the commit carrying this sentence**.

**`--read-vendor-settings` asks a drive its vendor's settings, read-only and
opt-in**, on the owner's word of 2026-11-05, *"Yes do this."*, to *"should
cyanrip send Pioneer's read-only settings query itself, opt-in and only to
Pioneer drives?"* (relayed in Platterpus's round 38 lap 11 S1).
- **A table of read-only vendor queries**, each row matched on INQUIRY's vendor
  and citing its source. A drive no row names is sent nothing more. The first
  row is Pioneer's settings block: READ BUFFER, mode 02h, buffer `F4h`, 256
  bytes, as `pioneer-optical` at `d2cbbf2` sends it.
- **The reply goes whole into the `--diagnostics` record**, in hex, as
  `drive_declared.vendor_settings`, with PureRead read from it the way
  `pioneer-optical` reads it. Support is `supported`, `unsupported` or `not
  determined`, and the mode is `standard`, `master`, `perfect` or `not
  determined` where supported. A block that fails its own shape check holds
  no state, and says so.
- **Refused without `--diagnostics`**, since the record is the only place the
  answer goes.
- **No log line changes**, and no command that writes is in the table.
- **Not run on a drive.** No image reaches it, and whether the rig's BDR-209D
  answers buffer `F4h` at all is what its first run will show.

**The provider contract regenerated for the trailing-slash fix**: dumbass us
moved `src/` with the fix and left the contract's source anchor naming the
tree before it, which `contract_build` caught. Only its line numbers, build
tag and anchor change; every row says what it said.
It was **generated by `614f8949`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for our round 38
lap 10**: their `Handshake:` line now names lap 10, and nothing else they print
changed but the build tag, timings, timestamps and where the sample's signal
landed.
They were **generated by `24ae93bb`** and **committed in the commit carrying this sentence**.

**Our round 38 lap 10 is sent**, released in its pull request under the
owner's standing word of 2026-11-03, with Platterpus's lap 9 filed byte for
byte from their `main` at `c7a2cdee`. Both laps are `OPEN`: the close our lap
8 recorded waits on the drive test, and their rig sheet now runs it with
every correction our lap 8 asked for.
- **Their lap 9 caught dumbass us**: our lap 8's digest header went out
  keyed `HANDSHAKE-ROUND-912eabfc5751adb2`, so it declared no digest a gate
  reads. Our wire test now refuses a header key no gate can read, and a lap of
  ours from round 9 without exactly one digest, with lap 8 pinned as sent.
- **Their question about a saved read's path is answered by measurement**:
  the folder as given, relative to where cyanrip runs or absolute. The
  measurement found the doubled slash fixed below.
- **Their S9's cell is written into our `--keep-every-read` row**, verbatim;
  they copy the row back.
- **Their count of our logs is corrected**: the three sessions with track 5's
  verified read hold, but their totals mixed in the EAC-compatible logs their
  app writes.

**`--keep-every-read` drops a trailing slash from its folder**, unreleased
since `.30` is unreleased: `--keep-every-read reads/` saved `reads/01-….wav`
and printed and recorded `reads//01-….wav`, a path that opens but matches none
a reader compares it with. Dumbass us shipped the double slash to our own
record's `file` field; Platterpus's question about that path (their round 38
lap 9 S11) is what made us run it. The path is otherwise the folder exactly as
given: relative to where cyanrip runs if the folder is, absolute if it is.

**The golden reference and the interrupted sample regenerated for our round 38
lap 8**: their `Handshake:` line now names lap 8, and nothing else they print
changed but the build tag, timings, timestamps and where the sample's signal
landed.
They were **generated by `451ff37a`** and **committed in the commit carrying this sentence**.

**Our round 38 lap 8 is sent**, released in its pull request on the operator's
word of 2026-11-05, *"finish all laps between you two that you can before
needing me to do the windows reboot"*, with Platterpus's lap 7 filed byte for
byte from their `main` at `465ea3d2`. It is `OPEN`.
- **It records an override of R1** on the owner's word of the same day, *"i
  dont want to finish the round until we do the drive test for how it runs, if
  that means a windows boot we can do that"*. The close becomes the drive test
  run and read by both sides, both sides' answers to lap 7's questions, and
  each of their six working assumptions settled or named unsettleable. Their
  lap 7 set the same close without recording an override, and an unrecorded
  override did not happen.
- **It sets aside our lap 5's `GO` pre-commit** on that word, by `triggers:`,
  since our gate reads one override a lap; none of the pre-commit's conditions
  came true.
- **Measured from our own filed record, without a run:** across 533 cyanrip
  logs of 43 runs, the reference disc's track 5 read 6 ways in 106 reads,
  `E0036697` 68 times and the AccurateRip-verified `C96464AB` 7 times in three
  sessions. That refutes their A1 as written. Track 3 read 59 ways in 171, and
  its measured throughput does not tell a right read from a wrong one at the
  speeds the drive mostly chooses.
- **The drive test, corrected:** a feature-list dump, time stamps, power-offs
  recorded, the settings block read again after PureRead is put back, and
  each phase sent to both sessions. Track 9's sub-channel reads get a
  312-sector cache flush, since the proposed 81 sectors are under this
  drive's measured cache, with each pass timed to show the flush worked.
- **It announces `.30` as built and not released**: every distinct `-Z` read
  kept, and the drive's declarations kept, for Platterpus to read before a
  release carries them.

**The provider contract regenerated for `drive_declared`**: P8b types it
from the records it reads, where it is `null` in every one, since every one
comes from an image; the fields inside it are listed as emitted in the source
and never observed, which is what a drive's record will first show.
It was **generated by `7aba3244`** and **committed in the commit carrying this sentence**.

**The golden reference and the interrupted sample regenerated for the
record's `drive_declared`**, which is `null` in both, since an image has no
drive to ask. Nothing else they print changed but the build tag, timings,
timestamps and where the sample's signal landed.
They were **generated by `49ac66b3`** and **committed in the commit carrying this sentence**.

**The record keeps everything the drive declares, asked in full**, as
`drive_declared`, part of `/13`, from the research in
`docs/research/2026-11-04-drive-settings.md`, written on the owner's question
of 2026-11-04 about recording PureRead, and general on the owner's word of the
same night: *"Shouldn't we try to as general as we can with data we have, so we
can verify my drive situation, but also be open to people using a testing on
other drives?"*
- **What is kept**: three standard read-only commands any MMC drive answers,
  new or legacy. INQUIRY; GET CONFIGURATION for every feature; and MODE SENSE
  (10) for every mode page (3Fh), under each page control: current,
  changeable, default and saved. Each reply is kept whole, in hex, with
  whether the drive answered, the length its header declares, and whether
  that is more than the 8 KiB kept. A refused reply, often the saved values,
  is kept as refused. An image gets `null`.
- **Read from it, and given beside it**: the CD Read feature (001Eh) with its
  current bit and its DAP, C2 Flags and CD-Text bits. The error recovery and
  caching pages, and whatever a later reader needs, are in the raw replies,
  for Platterpus or anyone else to read on any drive.
- **Declarations, not measurements.** Pioneer's BDR-203 command reference
  says that drive ignores most of the error recovery page and that the
  caching page has no effect. Nothing sends MODE SELECT, since a page a
  ripper changes is a drive state every later program inherits, and nothing
  sends a vendor command.
- **PureRead is not among them.** No standard command reads it; only
  Pioneer's vendor READ BUFFER `F4h` does, as the `pioneer-optical` library
  sends it, and whether a rip should send vendor reads is the round's
  decision. That library's census of Pioneer firmware finds 1.51's settings
  handler writing 0 into PureRead's support byte, which the drive's own answer
  would settle.
- **Drive I/O**: six read-only commands before the rip, after the ones
  `Accurate stream:` and `Recordable:` already send. It needs hardware
  verification and has not run on a drive; an image cannot reach it.
  `tests/drivecaps.c` holds the header lengths and the feature walk to built
  replies, and `tests/diagrecord.c` the record's shapes, a refused reply with
  stale bytes among them; each of twelve reverts fails one of them. `cyanrip
  -I --diagnostics FILE` writes it without ripping, for any drive.
- No log line changes. Our round 38 lap 8 announces the record's field and
  proposes the lines that would say it.

**The golden reference and the interrupted sample regenerated for the
record's `/13`**: each record names `cyanrip-diagnostics/13`, and each track
the golden rip read carries `reads`, one read, read 3 times and kept, since an
image reads the same every time. Neither log prints an `Other read:` line, and
nothing else they print changed but the build tag, timings, timestamps and
where the sample's signal landed. They were **generated by `32963b35`** and
**committed in the commit carrying this sentence**.

**Every distinct `-Z` read of a track is kept, and `--keep-every-read DIR`
saves each one's audio**, as Platterpus's `docs/eac-parity.md` Part G.5 asks of
us for their rebuild of a disputed second (platterpus@d0906b06, lines
1706-1712). Until now a `-Z` track kept one read and the others left nothing
but the `Done;` line's count.
- **The record**, now `cyanrip-diagnostics/13`, gives each track a `reads`
  array: every distinct read in the order first read, with its `eac_crc`, how
  many reads gave it (`count`), the newest of them counting from 1
  (`last_read`), whether it is the one kept, its AccurateRip v1 and v2 sums,
  its own `block_crcs`, and the `file` it was saved to, or `null`. A track
  read without `-Z` has `null`. The summaries are kept whatever stopped the
  reads.
- **The log** gives each read not kept one line in its track block, after
  `Secure re-read:`: `  Other read:      2FFECF45, read 1 time, differs from
  the kept read in second 1 (00:01)`, then `; saved as` and the file when one
  was. Seconds count from 0 with their `mm:ss`; the first 8 are named and the
  rest counted. A track whose reads all agree prints none.
- **`--keep-every-read DIR`** writes each read, the kept one too, as
  `DIR/NN-CRC.wav`: 16-bit stereo 44.1 kHz WAV of exactly the bytes its EAC
  CRC32 covers, after offset correction and before any filter. The folder is
  made as `mkdir -p` would. Only a track whose reads ended normally is saved;
  a read that cannot be saved is said so in the log and fails nothing. Without
  `-Z`, or with an empty name, the option is refused with exit 64 before any
  disc is opened.
- No read is added or changed: these are the reads `-Z` already made, which
  its spool already held in temporary files. On a drive it needs no new
  hardware row, and has not run on one.
- `sc_every_read` reads track 1 of an image as v1, v1, v2, v2, v3 through
  `tests/badsector.c`'s flip, and holds the record, the lines and the files to
  `cdda.bin` with each flip applied: zlib for the CRCs and
  `tools/audio-checksums.py` for AccurateRip. `tests/diagrecord.c` covers the
  `null`s and a file name that needs escaping. Eleven reverts of the
  feature, one at a time, each fail `sc_every_read`, and two more fail
  `tests/diagrecord.c`.
- **Handshake material**: a new log line, a new option and a schema move.
  None of it ships before our round 38 lap 8 announces it. The option has a
  §1b row in the shared `docs/seam-commands.md`, its PP cell `?` until
  Platterpus gives it, which the argv probe requires, and a README row.

**Research: why tracks 3 and 5 read wrong the same way, and track 9's
pregap**, on the owner's word of 2026-11-04 (`docs/research/`). EAC can't fix
a read that is wrong the same way every time either, by its own documented
algorithm, and nor can any ripper that keeps a read because reads agree.
dBpoweramp stops a track at the first pass AccurateRip verifies, riprip stops
once AccurateRip or CTDB confirm it, and CUETools repairs a rip afterwards from
CTDB's parity. Our drive read track 5 right once, on 2026-10-06, and agreement
kept the wrong read. The proposal: an AccurateRip stop-and-keep rule in our
read loop, every distinct read in the log, and three rig observations first;
CTDB repair is Platterpus's to decide. No public database holds pregaps, and
the careful readers read raw sub-channel where ours reads formatted Q. The
first draft said no CTDB repair exists outside C#; Platterpus found
`cdverify`, a Rust one, and the two documents now say so.

**Round 38's Full run is filed and read**: `.29` through Platterpus 0.7.120
on the reference disc, 2026-11-04 from 12:53:46Z, on our evidence branch at
`7c832173` (`docs/rig-2026-11-04-8d2ca72/`), whose README is our reading. By
its own report it did not pass: 591 pass, 2 fail, 1 unreachable. Both
failures are Platterpus's `expect-ctdb whole`, which since their `eb550dd6`
fails a match CTDB outvotes; it grades track 5's `E0036697`, which the earlier
readings of this disc report the same way and which AccurateRip matches on
frame 450 only. Every `.29` change a drive could reach printed as built:
`Secure re-reads:`, the tallies over the tracks asked and none under `-f`, a
cancel at `Ripping errors: 0`, `Filtered:`, the undecided pregap with its cue
`INDEX 00` at the earlier bound, and `block_crcs`, which recombine to `eac_crc`
on all 56 tracks that carry them. No reading plan was written before it
arrived, as one should have been. `docs/KNOWN-ISSUES.md`'s cache table has its
row.

**The golden reference and the interrupted sample regenerated for the build
tag's seven characters**: their banner now ends `-g3f851b5`, and nothing else
they print changed but timings, timestamps and where the sample's signal
landed. They were **generated by `3f851b58`** and **committed in the commit
carrying this sentence**.

**The dependency map regenerated for the build tag's test**, which runs `git`
and `sh` on the build's own tag script. It was **generated by `31afbf12`** and
**committed in the commit carrying this sentence**.

**The build tag names its commit in seven characters, however big the clone.**
Dumbass us: the tag was `git rev-parse --short HEAD`, which git lengthens as a
repository grows, and this one grew an eighth character with `.29`. A full
clone built `platterpus-fork-g8d2ca726` while the release manifest, the
ledger, our laps and Platterpus's pin all say `8d2ca72`, and Platterpus's
installer refused the owner's install of `.29` with their 0.7.120 for it
(platterpus@7fdc33a1). Our own `.29` entry below even records the
eight-character tag, and our round 38 lap 5 still gave the banner as
`g8d2ca72`. The build now asks for `--short=7`, which git lengthens only for an
ambiguous prefix, and a source archive carries the full hash, cut to seven.
`tests/build_tag.py` runs the build's own tag script in a repository that
abbreviates at twelve and in one with no git, checks what `git archive` writes,
and holds this build's banner to `--short=7`; it fails with either half
reverted. `.29` as released is unchanged. The banner's form is unchanged, and
its tag is now the seven characters every record already writes.

**Platterpus's round 38 lap 6 is filed**, byte for byte, as released on their
`main` at `7eba2a0e` (sha256 `581ffb30…`, 8,836 bytes); every intake check
passes. It is `OPEN`: it accepts our lap 5's pin move to `.29` (S2), names
`.29` as its build under review in their 0.7.120, released 2026-11-04 (S3,
S4), asks nothing of us, and gives lap 7 to us as the reading of the Full run
on `.29` through 0.7.120. Its claims about our tree hold: `meson.build:21` at
`8d2ca72` declares `.29`, `src/` and `meson.build` are identical at `2a06e064`
and `8d2ca72`, and the contract's source anchor is `70549c5b81227f06`.

**The golden reference and the interrupted sample regenerated for round 38 lap
5**, whose handshake line they carry; nothing else they print changed. They
were **generated by `ab0161a0`** and **committed in the commit carrying this
sentence**.

**Our round 38 lap 5**, `docs/handshake/round-38-lap-05.md`, is sent when
its pull request merges green, on the operator's words of 2026-11-04,
*"Release the new lap once complete"* and *"Yes to all"*, the second to our
question whether it may be pushed and whether round 38's pin moves to `.29`.
It moves the pin to `.29` at `8d2ca72` from `3f288fb`, as our lap 1 said it
would only on that word. It announces `.29` published at `8d2ca72`, B6
included (S5, S6), and shows `src/` unchanged since
the commit their lap 4 read our forms at (S7). It reproduces their `block_crcs`
derivation (S2), reads their fix (S3), fixes the same hole in our own readers
(S4), and confirms the check their S13 describes holds in our record (S9). It
stays `OPEN` on the Full run on `.29` through their release naming it. A first
draft carried the pre-commit as a `NOTE` and then as a `WILL` for *our first
lap after reading the run*. Both checkers refuse each, since R6 wants a `WILL`
and LSL 4's A2 binds it to `when: our next lap`, so it is now written that way.

**Platterpus's round 38 lap 4 is filed**, byte for byte, as released on their
`main` at `66df8111` (sha256 `916d9559…`, 12,203 bytes); every intake check
passes. It is `OPEN`: it reads our lap 3's forms as built through their
parser, report and EAC-layout log (S2 to S5), fixes one row their readers
missed (S4), derives our golden record's `block_crcs` from its `eac_crc`
(S6), accepts B6 with no objection (S9), answers our S17 to S19 for round 39
(S11 to S13), and gives lap 5 to us: `.29` announced and published.

**Our own readers of the `Gaps:` list read `.29`'s undecided row.** Dumbass
us: `.29` added `pregap of track N: A or B frames (undecided)` to `Gaps:`, and
neither of our two readers of that list was taught it. `tools/cross-rip.py`
took it for no row and so read the track as `none` (a log whose list says
`158 or 159 frames (undecided)` printed `track 4: 158 frames in 1, none in 1`),
and `tools/read-run.py` reported the track as absent from a list that names
it. Both now read it in the list's own words. It was Platterpus's round 38 lap
4 S5 that pointed at it: they found the same hole in their two readers of the
row, fixed it, and said ours might have it. Each test builds the row from
`src/cyanrip_log.c`'s format string, and each fails with its tool's fix
reverted: `tests/cross_rip.py` once, and `tests/lap_and_run_tools.py` twice.
Nothing cyanrip prints changes.

0.9.4-rc3+platterpus.29 — 2026-11-04 — **beta**
===============================================
**For users:**
- Under `-Z`, a new footer line, `Secure re-reads:`, names each track whose reads did not agree as `-Z` asked, where such a rip could end on `Ripping errors: 0` alone.
- A stopped rip no longer counts its unfinished track as a ripping error, and the footer's AccurateRip tallies count only the tracks asked for, and are not printed under `-f`.
- When HDCD decoding or de-emphasis changed a track's audio, its `Filtered:` line says the checksums and AccurateRip verdicts are of the read, before the filter.
- A cover goes only into outputs that can hold it, and a cover you give that an embedding output cannot hold is refused at exit 64.
- On an Enhanced CD, a positive offset no longer reads the session gap into the last audio track, and a lost drive says `Input/output error`, where it said `Invalid argument`.

**Released on the beta channel on the owner's word of 2026-11-04**: *"Release
.29, include any other changes in if you can"*. Round 38 reviews it: our lap
1 proposed its six changes to what Platterpus reads, their lap 2 accepted
them, and our lap 3 gave each form as built. Round 38's pin stays `.28` until
the operator moves it, as our lap 1 says. Beta is this side's choice under v8
E3, as `.28`'s was, and the stable channel stays `.23`. No other change was
ready to go in: what is left on our lists needs Platterpus's word (our lap 3
S17 to S19) or the drive.

**What it ships since `.28`**, each in an entry below:
- round 38's six, as Platterpus's lap 2 accepted them: `Secure re-reads:`
  under `-Z` (`48037671`); the tallies over the tracks asked, none under `-f`
  (`27d1c048`), and a cancel not a ripping error (`1695b5f2`); `Filtered:`
  (`f70763b0`); the undecided pregap's two lengths and its cue `INDEX 00`
  (`2e3421b6`); a cover embedded only where the output holds it, a user's own
  refused with exit 64 otherwise (`443cbeb9`); and `block_crcs` in the
  `--diagnostics` record at `/12` (`cd0bdca7`);
- a lost drive's `Error ripping: Input/output error`, where it said `Invalid
  argument` (`30f16465`), as Platterpus's lap 2 S12 pointed out;
- upstream issue 168's read: a positive offset on an Enhanced CD no longer
  reads the session gap into the last audio track (`6fa6fe5`);
- the provider contract's split rows composed (`0e2e2c21`);
- the build: the raised dependency minimums (`2f38264`), `-Wextra`
  (`239adda`), and CI's stall limits (`fe121f6`).

**No drive has run it.** The lost drive's stop, the undecided pregap on the
reference disc's track 9, `block_crcs` on a real `-Z` rip, and the Enhanced CD
offset fix wait for the operator's next run, round 38's Full run on `.29`.

The provider contract, the golden reference, the interrupted sample and the
dependency map were **generated by `2a06e064`**, the commit naming the
release, and committed at `8d2ca726`, the candidate. **Published at
`8d2ca72`**, ledger row 40, `release_seq` 40, after the suite passed there in
a fresh worktree, 167 of 167 with one run header
(`docs/release-evidence/8d2ca72-suite.txt`), and a `git archive` build of it
with `-Ddeclare_released=true` named itself `g8d2ca726`, ripped
`tests/fixtures/cdda.nrg` 2 of 2 tracks with 0 ripping errors, logged
`-- released build`, and verified with `-Y`, where a copy with one number
changed failed it. STATUS names `.29` released and `.30` next; round 38's pin
stays `.28` until the operator moves it.

**The dependency map regenerated for the cover-art test**, which runs `ffmpeg`
to measure which covers each muxer keeps. It was **generated by `443cbeb9`**
and **committed in the commit carrying this sentence**.

**The provider contract regenerated for B6.** P2 gains the cover line's two
`none` rows and its `not in the <ext> file` row, and P2 and P5 the refusal's
two rows; line numbers move. It was **generated by `443cbeb9`** and
**committed in the commit carrying this sentence**.

**A cover is embedded only where the output holds it, and the log says which
files do.** `Embedded cover art:` listed an AV1 cover in a FLAC whose muxer
had dropped it, and a GIF cover with `-o flac` failed the rip after the block
listed it (`Error writing to file: Not yet implemented in FFmpeg, patches
welcome!`, exit 1). `crip_fmt_holds_picture()` says which output keeps which
picture, as FFmpeg 6.1.1 was measured to: FLAC keeps PNG, JPEG, BMP and TIFF;
MP3 those and GIF; MP4 PNG, JPEG and BMP. A user's own cover that an embedding
output cannot hold is refused before the rip with exit 64, `Cover art "Front":
the flac output cannot hold an AV1 picture!`; a Cover Art Archive cover is not
refused, since nobody chose it. The block says `none (the output cannot hold a
GIF picture; saved as <file>)` where no output holds the cover, without a file
for a track's own cover, which is not saved, and names each output that does
not hold it under the cover's lines. Our round 38 lap 1 S9, which Platterpus's
lap 2 S6 accepted, as our lap 3 S15 builds it; their rips pass `-G` and no
`-C`, so none of it reaches them. `sc_cover_art_formats` holds the table
against FFmpeg pair by pair, embedding through cyanrip and muxing with the
`ffmpeg` command line, and the refusal; `tests/logrender.c` holds the lines;
each fails with its fix reverted. `sc_art_extradata` rips to PCM, since no
embedding output holds its AV1 cover. The readiness plan's cover paragraph is
corrected, dated: the Archive's cover is fetched before the rip, not after.

**The golden reference and the interrupted sample regenerated for round 38 lap
3**, whose handshake line they carry, and for `.29`'s lines so far: the
reference ends on `Secure re-reads: every track converged`, the sample reads
`Ripping errors: 0`, and both records are `/12`. They were
**generated by `008e81a1`** and **committed in the commit carrying this
sentence**.

**Round 38 lap 3, ours**, sent when its pull request merges green, on the
operator's word of 2026-11-04. It answers Platterpus's lap 2 S8 with each form
`.29` prints, corrects our lap 1 S8, which named `Pregap length:` for `Pregap
LSN:`'s value, and S9's reason: their rips pass `-G` and no `-C`, and FFmpeg
6.1.1's FLAC muxer refuses a GIF cover, which fails a `.28` rip with exit 1. It
says `.29` is built but for B6, which follows before it is published, lists
what we closed from our own lists, and asks three questions for a later round.
Before it was sent, its S14 and S15 dropped lap 1 S9's *fetched during the
rip*: the Cover Art Archive's cover is fetched before the rip begins, and is
not refused because nobody chose it.

**The provider contract regenerated for `.29`'s six changes so far.** P2 gains
`Secure re-reads:`, `Filtered:` and the undecided pregap's three rows, P8 the
record's `block_crcs` at schema `/12`, and line numbers move. It was
**generated by `2e3421b6`** and **committed in the commit carrying this
sentence**.

**A pregap the sub-channel search left one sector undecided is printed as
both lengths.** The reference disc's track 9 has ended there since `.27`, LSN
145567 between 94 and 95 frames, and the log said `unknown (sub-channel search
bounds did not meet)`. The track block now says `Pregap LSN:  145567 or 145568
(undecided)` and `Pregap length: 94 or 95 frames (undecided)`, the `Gaps:` row
`pregap of track 9: 94 or 95 frames (undecided)`, and the cue sheet places
`INDEX 00` at the earlier bound, 95 frames before `INDEX 01`; a wider stretch
stays `unknown`. Our round 38 lap 1 S8, which Platterpus's lap 2 S5 accepted.
Dumbass us wrote that lap from memory: it said `Pregap length:` carried the
`unknown`, and at `3f288fb` that line prints only for a known pregap; the
`unknown` is `Pregap LSN:`'s and `Gaps:`'s, which their S8 (c) caught, and our
lap 3 corrects it and gives both lines. The `Gaps:` row moved into
`cyanrip_log.c` and `tests/logrender.c` now links the cue writer, so the block,
the row and the cue are held on track 9's own numbers, a state no image
reaches; each fails with the fix reverted.

**The `--diagnostics` record gives a CRC32 per second of each track's kept
read, and moves to `/12`.** Per track, `block_crcs` lists the EAC CRC32's
algorithm over each 75 frames of the bytes `eac_crc` covers, the read after
offset correction and before any filter, as 8-digit hex strings; the last
covers what remains. Under `-Z` they are the kept read's. They are null where
`eac_crc` is, and as a whole if memory for them could not be had; no entry is
left out on its own. So two rips of one track can be compared region by
region without the audio, which the run of 2026-11-03 needed to place track
3's wrong reads. Our round 38 lap 1 S10, which Platterpus's lap 2 S7 accepted;
the entry's form answers their S8 (d) in our lap 3. `sc_block_crcs`
recomputes every entry with zlib from the PCM files over a cue whose tracks
end mid-second, `sc_block_crcs_kept` does so for a `-Z` rip that keeps a read
other than the last, and `tests/diagrecord.c` holds the JSON; dropping the
short entry, keeping a previous pass's entries, or writing null each fails one
of them.

**A track block says when a filter changed the audio written.** `-H` puts each
16-bit sample into s32 shifted by 15, so on a disc without HDCD the file is
6.02 dB quieter than the read its checksums and AccurateRip verdicts describe,
and de-emphasis changes every sample; nothing in the block said so (the review
of 2026-11-03, A6). After the Accurip lines, a filtered track prints a
`Filtered:` line at the block's indent: `hdcd; the checksums and AccurateRip
verdicts above are of the read, before the filter`, with `de-emphasis`, or
`hdcd, de-emphasis` in the order the graph runs them, in place of `hdcd`. Our
round 38 lap 1 S7, which Platterpus's lap 2 S4 accepted; the `, ` answers their
S8 (b) in our lap 3. `sc_deemph_with_hdcd` checks every combination on every
block and a plain rip's absence, and fails with the line removed or joined
otherwise.

**`Secure re-reads:` says at disc level whether `-Z` confirmed every track.**
A track whose re-reads never agreed reported nothing to the drive or to
paranoia, so a `-Z` rip could keep a read at its repeat limit and end on
`Ripping errors: 0` (the review of 2026-11-03, A5). Under `-Z`, directly above
`Ripping errors:`, the footer prints `Secure re-reads: 1 track did not
converge (track 3)`, `2 tracks did not converge (tracks 3, 5)`, or `every
track converged`, over the audio tracks the run asked for; `Ripping errors:`
keeps its count, so Platterpus's read-speed ladder does not move. A rip that
stopped with none named prints no line, since `every track converged` would
be false of the track it stopped in. Our round 38 lap 1 S5, which their lap 2
S2 accepted; the plural, the `, ` between tracks and the partial-rip case
answer their S8 (a) in our lap 3. `tests/logrender.c` holds every arm and
`sc_repeat_limit` the line on a rip, by position, and each fails with the fix
reverted.

**A cancel is not a ripping error.** A track that did not finish added one to
`Ripping errors:` whatever stopped it, so every interrupted rip read `Ripping
errors: 1` over reads that had all succeeded. It adds one only when something
failed the track; the cancel is reported by `Rip completed:  no (interrupted
by ...)` and `Partial files:`, and a read error inside the track still counts.
Our round 38 lap 1 S6 (c), accepted as given in Platterpus's lap 2 S3.
`sc_interrupt` checks `Ripping errors: 0` after each of three signals, and
fails on the old code. `docs/KNOWN-ISSUES.md`'s B5 entry says fixed for `.29`.

**The footer's AccurateRip tallies count the tracks the run asked for, and `-f`
prints neither.** `Tracks ripped accurately:` and `Tracks matched on one frame
only:` divided by the disc's audio tracks whatever `-l` said, so `-l 1` printed
`1/14` over a rip that read one track and matched it; they divide by the audio
tracks `-l` names, every one without it. An offset search, which rips nothing,
printed both. Our round 38 lap 1 S6 (a) and (b), which Platterpus's lap 2 S3
accepted as given. `tests/logrender.c` checks `-l 2` and `-f` on one disc, and
fails on either half reverted.

**A drive lost mid-rip says `Error ripping: Input/output error`.** Dumbass us
returned `EINVAL` from the stop that follows `Drive media changed, stopping!`
and `Drive media change query failed (libcdio error N), stopping!`, so the run
of 2026-11-03 from 23:05Z, whose drive failed, ended its log on `Error
ripping: Invalid argument`, a bad argument nobody passed; Platterpus's round
38 lap 2 S12 pointed at it. Each of the four stops returns `EIO` now; the exit
code stays 74. `sc_drive_answers_as_answers` (d) checks the line on both of
the audio loop's stops against the C library's own text, and fails on the old
code; the data-track loop's two stops are the same change, and no image
reaches them. Only the value after `Error ripping:` changes.

**Platterpus's round 38 lap 2 is filed**, byte for byte, as released on their
`main` at `a96a547f` (sha256 `e7e2378d…`, 14,221 bytes); every intake check
passes. It is `OPEN`: it accepts our lap 1's S5 to S10, each read by their
readers before `.29` exists, asks four questions on the wordings' exact form
(S8), accepts both shared-document changes (S9), and gives lap 3 to us.

**Two readings corrected in place, dated.** The 2026-11-03b run's reading
called the footer line that named track 10 *the not-written-whole footer*; it
is `Partial files:`, and `not written whole:` is printed only under `Encoder
errors:`, in none of that run's 55 filed files. The readiness plan's P2 still
said the `.28` Full run *may reach some*; both runs have been read, and the
second stopped inside the secure re-read when the drive failed.

**A line the log writes with consecutive calls is one row of the provider
contract again.** When `46cec2a1` made libcdio's messages print a line at a
time, so that their values are escaped, it split three lines into an opening
call, the message and a closing call. Dumbass us then let the generator publish
the pieces: `.28`'s P2 and P5 list the identify message as `cdio: \"` with a
lone `\"` two lines down, and the two `cdio error:` lines without their `%s`.
Platterpus could build no matcher from a one-character row and excluded it
(their round 37 lap 5 S6). `tools/gen-provider-contract.py` now finds such a
line by structure: a call that leaves its line open, calls with the same target
to a function of the same file that writes only values, and a call that ends
the line. It publishes one row at the first call's site, `cdio: \"%s\"` and
`cdio error: %s` as `.27` published them, and none for the closing call; P2 and
P5 each say which rows these are. Nothing the log prints changes.
`sc_contract_fatal_inventory` checks the rows, at the lines the source puts
them, and fails nine times on the old generator. Our round 38 lap 1 S4
announced the identify message; the two `cdio error:` rows go in our next lap.
The provider contract, with the three rows and the note, was **generated by
`0e2e2c21`** and **committed in the commit carrying this sentence**.

**Sentences in the open-issue lists that had gone stale are corrected.**
Dumbass us filed the second Full run of 2026-11-03, whose drive reported 6,720
failed reads, into `CLAUDE.md` and `STATUS.md` and left
`docs/KNOWN-ISSUES.md`'s *damaged media* row and the readiness plan's P2 row
saying no drive had reported one; both now agree with `CLAUDE.md`'s row, and
leave a track's `File(s):` naming one not written whole as what has not run.
Entries that said *not yet released* or *ships only once they accept* now say
`.28` shipped them: the `Pregap searches:` block (`14f9298`) and the
`unknown`'s new reason (`b675efd`), the four drive lines (`819c735`) and the
log's escape (`46cec2a`), each an ancestor of `3f288fb` and not of `5aeefc4`.
The read time's entry says `.27` shipped at `5aeefc4` and `kept_read_began` is
in `/11` since `bf010d72`, and the `not written whole:` line's says `.27`
shipped it. The read-line and `-Z` speed headings say fixed in `.27`
(`ab130cca`, `db1bbe63`). Rows 15 and 16 of the shared-documents table say v8's
E3 rewrote R8 point 2 (`5cadca3b`); the semantic-change marker's *"Round 22."*
says v6 and v7 deferred it, v8 and v9 did not take it, and no proposal is open;
and the AccurateRip-skip entry is headed as a note about the disc.
`STATUS.md`'s `unsent-flag-rows` waits on round 38, not the closed round 37.
The request-not-outcome entry keeps its heading without *fixed*, since its
`File(s):` still prints the request. Five entries fixed in a release and naming
the test that pins them moved word for word to
`docs/history/KNOWN-ISSUES-2026-11-04.md`, under the file's own rule: the ISRC
read (`.26`), `Recordable:`, the data-track tally and the `-Z` speed (`.27`),
and the `..` tag value (`.28`); `docs/eac-parity.md` points there for two of
them. Besides the cache probe's, which the file keeps for its table, four that
say fixed stay: the four drive answers and the log's escape, each with a part
still open, the read-line wording, which names no test, and the Enhanced CD
offset, not yet released.

**libcdio's `mmc_get_disctype()` is listed among the external bugs worked
around here.** Moving the `Recordable:` entry to history left the defect it
works around, a profile search that never reads its last descriptor and
answers `0xffff`, recorded nowhere a session reads before touching libcdio;
it is now the last bullet of `docs/KNOWN-ISSUES.md`'s *Known external bugs
worked around here*, which the dependency map reads. The dependency map
(`docs/DEPENDENCIES.md`, `sbom.cdx.json`), with that bullet and this
machine's measurements, was **generated by `6a053feb`** and **committed in the
commit carrying this sentence**.

**The golden reference regenerated for round 38 lap 1**, whose handshake line
it carries: it was **generated by `b3c9ea35`** and **committed in the commit
carrying this sentence**.

**Round 38 is open: our lap 1 is released on our operator's word of 2026-11-04,
*"do what you recommend, we should put all into .29 if we can"*.** It opens on
`.28` with Platterpus's 0.7.119 and reviews `.29`. It proposes six changes to
what Platterpus reads, each with its wording before it ships:
- a `Secure re-reads:` footer line (A5);
- the tallies against the tracks asked, and a cancel not counted as a ripping
  error (B5);
- a `Filtered:` track line when `hdcd` or de-emphasis changed the audio written
  (A6);
- an undecided pregap's two bounds, with `INDEX 00` (A7);
- `Embedded cover art:` saying only what the file holds (B6);
- `block_crcs` in the record at `/12`.

It asks both sides to clear their own open lists before `.29`. It closes on the
Full run on `.29` through Platterpus's first release that reads the six.

**CI's macOS cancellations are recorded where the steward skill lists known
failures.** GitHub could not acquire a `macos-26` runner for PR #85 three times,
nor for its merge's push `1b22ed9`. Each time the job was cancelled at 15
minutes with no step run, under GitHub's capacity warning for macOS arm64. The
row now quotes the annotation and says what to do when re-running does not
help: ask the owner. The job last passed at `ee21706`.

**The second Full run of 2026-11-03, `.28` through Platterpus 0.7.119, is
filed and read** (`docs/rig-2026-11-03b-3f288fb/`, evidence `fc008d2`). It did
not pass: 462 pass and 16 fail, and every failure follows the drive failing
mid-rip. During the secure re-read's track 10 the BDR-209D answered 6,720
reads with `Unknown, unrecoverable error reading data`, then
`Drive media change query failed`. Every later call exited 74 with `Unable to
open device: /dev/sr0`. `.28` handled it as written: a signed footer,
`Partial files:` naming track 10, exit 74, and 995 read errors in that track's
`error_positions`. That's the first time a drive has reported failed reads to
us, so the arm leaves `hardware-unverified` and `CLAUDE.md`'s *damaged media*
row. Before the drive failed, track 3 read wrong in all seven reads and track 1
in one, which points at the drive getting worse during the session. Checking
the drive is the operator's.

**The golden reference regenerated for lap 7's release**, whose handshake
line now reads round 37 closed: it was **generated by `4d7084c`** and
**committed in the commit carrying this sentence**.

**Round 37 is closed: our lap 7, `GO`, is released on our operator's word,
*"release it"*.** With Platterpus's lap 6 `GO` it approves `.28` at `3f288fb`
with their 0.7.117, and their `FORK_PIN` rolls to `3f288fb` on the close.
The held lap carried neither `HANDSHAKE-PEER-VERSION` nor `HANDSHAKE-PEER-PIN`
nor `HANDSHAKE-TESTED`, so our own gate would not have closed the round on it.
Dumbass us wrote a closing lap from a draft that never carried a close's
fields, and the gate read the round `OPEN` until the release added them. Round
38 opens with our lap 1.

**The golden reference regenerated for lap 7**, whose handshake line it
carries: it was **generated by `60796e5`** and **committed in the commit
carrying this sentence**.

**Our round 37 lap 7, `GO`, is published held for our operator's word.** With
Platterpus's lap 6 `GO` it closes round 37 and approves `.28` at `3f288fb`,
which is a pin move, so it waits for that word. It reads the Full run as
showing no defect in `.28`. It corrects our lap 5 S6, which said 0.7.117
moved their `FORK_PIN`, when only their build under review moved. It confirms
the four readings of their S12 (A5, `-H`'s cause, the footers, and loudness on
the delivered audio), accepts their clause to the K1 amendment, says what a
track 3 test should vary, announces the Enhanced CD fix, and commits round 38
to proposals for each item. It carries the round summary.

**Platterpus's round 37 lap 6 is filed**, byte for byte, as released on their
`main` at `8aca65d3` (sha256 `e5447aca…`, 23,527 bytes); every intake check
passes. It is their `GO` on `.28`, on their owner's word, and gives lap 7 to us.

**The provider contract regenerated for the Enhanced CD fix.** Its source
anchor and its `cyanrip_main.c` line numbers move; no row's wording does. It
was **generated by `6fa6fe5`** and **committed in the commit carrying this
sentence**.

**A positive offset on an Enhanced CD no longer reads the session gap into
the last audio track.** Checked against upstream issue 168, where the same
read hangs upstream's rip at `-P 0 -Z 2`: the fork cut the gap from the last
audio track and then bounded the offset's extra frame by the disc's end, so
it read session 1's lead-out from the drive. On an image the track's last
samples were the gap's bytes, and a failed read there marked a track whose
own sectors all read cleanly as read with errors and exited 1. Upstream's
code, the fork's code and three bound checks all agreed on the wrong end, and
the suite's offset rip used a disc with no data track, so no test could see it. The
frame is now appended silence, as at a one-session disc's end; under `-O` it
is read once. **Changes drive I/O and is not verified on hardware**: it
touches the `damaged media` row's failed-read arm and adds an Enhanced CD to
`hardware-unverified`. A file on disk differs (six samples of silence where
gap bytes were) and an `Appended:` line appears, both announced in our next
lap before a release carries them.

**Three defects the 2026-11-03 run showed are now open items in
`KNOWN-ISSUES.md`.** `-H` on a disc without HDCD delivers a file 6.02 dB
quieter beside checksums of the read: measured on 2026-10-06 and then left as
an aside in a closed item, never filed as open, so dumbass us carried a known
defect for four weeks in a file nobody reads for open ones. Its cause is now
confirmed on an image: libavfilter's `hdcd` shifts each 16-bit sample by 15
into s32, and every sample of the `-H` file is the plain one's shifted so,
with the same checksums. `Ripping errors:` leaves out a `-Z` track whose
re-reads never agreed, while the block says the track read with errors; and
the footer's tallies count the whole disc under `-l` and `-f`, and a cancel as
an error. Each changes a line Platterpus parses or a count its read-speed
ladder acts on, so each is proposed in round 38 before it is built.

**`READINESS-PLAN.md` rewritten after round 37's run was read.** Its
crossing row said Platterpus's lap 5 reached their `main` at 02:56:56Z; that
is their #429, one merge past the one that carried it. Dumbass us read one
merge too far: it was their #428 at 02:39:52Z (`platterpus@2522a1bb`), which
still leaves ours, at 02:31:06Z, first. The row is now in the done table with
the run's filing and the open-items audit; P1 is round 37's close, waiting on
their lap 6; and the round 38 items the run turned up are listed, each with
what settles it: the `Ripping errors:` count missing a `-Z` track whose
re-reads never agreed (A5), the footer's whole-disc denominators and a
cancel counted as an error (B5), `-H`'s quieter file (A6), track 9's
one-sector pregap bound (A7), the cover-art line (B6) and a per-second
checksum in the record. Track 3's row names what an ABBA test should vary.

**CI no longer waits on a stalled mirror.** An install step that hung held its
job to the job's own limit, up to an hour (the audit of 2026-10-27, carried
since). Each install step now stops at 10 minutes, apt retries a fetch three
times and drops one that sends nothing for 60 s (`.github/apt-retries.conf`,
copied in before each `apt-get update`, so the install lines `CLAUDE.md`
quotes are unchanged), and the Windows job's source downloads give up an
attempt slower than 1 KiB/s for 60 s, which `curl --retry` then repeats. The
Windows job's library cache is keyed on `mingw-build.sh`, so its next run
rebuilds the six libraries once.

**Two `KNOWN-ISSUES.md` entries said open what `.28` had fixed.** The `..`
tag-value entry still read "not fixed yet, and proposed first" a release after
its rules shipped; it now says fixed for `.28`, which round of Platterpus's
accepted what, and which test holds it. The four-drive-answers entry said a
drive had shown none of its arms; it now records what the 2026-11-03 run
showed and the two `-S` arms no run has reached.

**`STATUS.md`'s open items, audited after round 37's run: 27 down to 7.**
Twenty were built, released and, where a drive could show them, shown; each
stayed open on a condition that is now met:
- shown on a drive for the first time on 2026-11-03: `accuraterip-kept-read`
  (the repeat limit kept track 3's AccurateRip read), `z-extraction-speed`,
  `superseded-read-marker` and `files-listed-from-request` (`kept_read_began`
  and `isrc_disc_read` in record `/11`), `disc-isrc-check` (valid codes, on
  every track), and `drive-defaults-as-answers`' drive arms;
- shown on a drive before, and kept open only by a word since given:
  `disc-isrc-line`, `read-successfully-wording`, `exit-classes` (their script
  now expects 64), `all-pass-paranoia-counters`, `j-record-fields`;
- released, with nothing a drive could add or Platterpus does not send:
  `encoder-options-flag`, `z-time-limit`, `log-value-escape`,
  `review-c-changes`, `path-component-values`, `path-cut-at-1003`;
- open only on a disc this rig has not had, now named in
  `hardware-unverified`: `recordable-medium-line` (a CD-R),
  `tally-counts-data-tracks` (a data track), `error-positions` (a reported
  read error).
The seven that stay are the ones a run, Platterpus or upstream still owes:
`track1-pregap-base`, `overread-bounded`, `subchannel-pregap-varies`,
`unsent-flag-rows` (their `--prefer-accuraterip-match` cell is still `?`),
`hardware-unverified`, `upstream-reports-filed` and
`suite-timeouts-at-default`.

**`tools/redact.py`'s host-field pattern no longer slows down on runs of
blank lines.** Its `^\s*` under `re.M` made every line start scan across every
blank line after it, quadratic in the run's length: 4,000 blank lines took
0.4 s and 50,000 took 68 s. Its whitespace now stops at a line's end. Against
the old pattern, 3,390 filed and tracked texts read the same, 241 of them with
a field in them; what it no longer reads is a value on the line after its
`host:` key, which none of them held. `tests/redaction.py` checks a field
after 50,000 blank lines. **And dumbass us wrote that check twice before it
checked anything:** with the field just after the run the old pattern matched
from the run's first line at once, and with it just before, the field's
trailing whitespace swallowed the run; both versions passed with the bug in
place, and only the revert-proof said so.

**`tools/lap-commits.py` names commits with seven digits, asked for.** It
took git's default, which grows with the clone's object count: CI's fuller
clone printed `59cb5a9f` where ours printed `59cb5a9`, and `Lap commit list
names its range` failed on every CI job of PR #83 while passing here. Dumbass
us had a test whose verdict depended on how much history the clone held.
Forcing `core.abbrev=8` reproduces the failure here, and passes with the fix.

**Round 37's closing run is filed and read**: `.28` with Platterpus 0.7.117,
Full, on the reference disc, 2026-11-03, on our evidence branch at `dd48c1f`
(`docs/rig-2026-11-03-3f288fb/`), whose README is our reading. The script
passed 553 steps, failed none, and could not reach the one this drive never
reaches; all 25 signed logs verify. Every unknown pregap has its own `Pregap
searches:` line in all 19 `.28` logs, the round's close condition. `.28`'s
drive lines read as intended on a drive, and **`Disc ISRC:` read the disc
itself for the first time on this drive**, on every track. Two tracks read
wrong on every build: track 3, wrong in all four timed rips and right in all
eight paired ones, the reverse of 2026-10-28, and track 5, the same wrong
value seven times; each log says so and none calls them verified. The reading
ends with what it questions, what is missing, what to add next time and what
the logs carry beyond what was asked. The cache table gains its row,
`CLAUDE.md`'s hardware table its date, and `docs/eac-parity.md`'s row 6 what
this run adds.

**Platterpus's round 37 lap 5 is filed** (`docs/handshake/inbound/`), sha256
`c8a4c277…`, 11,230 bytes, from their `main` at `75915aa9`, now that their
copy of our `seam-commands.md` matches ours again (their lap 6 S3, at
`platterpus@92ba640c`). It crossed our lap 5 at the same number, ours reaching
`platterpus-fork` at 02:31:06Z and theirs their `main` at 02:56:56Z; both are
sent, and `HANDSHAKE-FROM` tells them apart. Its declared hash for
`seam-commands.md` is their copy from before ours, `bb925f60…`, so
`tools/seam-check.py` on that one lap reports the difference; it is the
difference their lap 6 then closed, and a sent lap is not edited. Every other
check passes, the suite's held-hash audit among them.

**`docs/READINESS-PLAN.md` says what stands between the fork and ready to go,**
on the owner's word of 2026-11-03: what was done that day without the owner's
input, then by priority the `.28` Full run that closes round 37, what needs a
lap (the cover-art line, with a recommended shape), what needs a drive, the
owner's decisions, and what is left of test time. It records that Platterpus's
round 37 lap 5 crossed ours at the same number, the night's second crossing,
and waits on their copy of our `seam-commands.md` before it is filed.

**The two `sprintf` calls left in `src/` are `snprintf`.** AccurateRip's and the
Cover Art Archive's User-Agent were written by `sprintf` into 256 bytes. The
string is the build's version, fixed at compile time and about 70 bytes, so
neither could overflow; each now names its bound, and the string sent is the
same. The binary was already linked as a PIE with full RELRO, a
non-executable stack, and stack-protector and `_FORTIFY_SOURCE=3` checks in
place.
The provider contract, whose source anchor moves with these two calls and
`src/genopt.h`'s casts below, and no line number with them, was **generated
by `2bd0c67`** and **committed in the commit carrying this sentence**.

**The black-box sweep keeps 4 workers: 8 made it twice as slow.** Measured
alone on 4 CPUs: 188 s at 4 jobs, 366 s at 8, with the same exit-code tallies
and no violations. `docs/OPTIMISATION-PLAN.md` records it, with the evidence
check's 17.6 s to 2.6 s.

**The evidence check reads its files in one git process.**
`tools/evidence.py`'s `Store.read_many()` gives what `read()` gives for each
path, through one `git cat-file --batch` per repository instead of a process
per file, checking each file's size and hash against its row as `read()`
does. Over all 1,598 manifest rows, 493 of them with spaces in their names, it
returns the same bytes as `read()` in 1.3 s against 8.8 s. `tests/evidence_tool.py`
checks it reads the tree and gives `None` for an unfetched file, reads the
cache's files as `read()` does, and refuses a file whose hash is not its
row's; with its hash check removed, that last check fails. `No personal
details in new evidence` uses it, and went from 5.7 s to 2.6 s here, 17.6 s
before either change; a home path planted in what it reads still fails it,
at its file and line.

**`tools/redact.py`'s `findings()` reads a text's lines only for a kind the
whole text holds.** Every home-path, hostname, name and AcoustID-key pattern
needs a literal that cannot span a line, so one search of the whole text
decides whether any line can match. A substring test goes before the home-path
pattern, whose lookbehinds took 9.8 s over the 47 MB of evidence where `in`
takes 0.12 s. The key's gate is a regex and not `str.lower()`, since `(?i)`
folds `ſ` (U+017F) to `s`. Checked against the old code as an oracle: 44,796
comparisons (14,932 texts, each with three name lists): the 1,598 evidence
files, 662 tracked files, and 12,672 built texts joining 24 pieces at each of
`splitlines()`'s 11 kinds of line end. 31,171 had findings; none differed. `tests/redaction.py` gains a text for each literal alone and
for the folded key, and dropping any literal, or gating the key with
`lower()`, fails one. `No personal details in new evidence` went from 17.6 s
to 5.7 s here.

**The tests build with no clang warning.** Clang, CI's macOS compiler, gave 16
in four test files, none in `src/`, so the gate never saw them. Four test
wrappers forwarded a format string without being marked as format functions;
they now carry `av_printf_format`, as `src/cyanrip_log.c`'s own do. The other
12 were `src/genopt.h` writing an option's range into its double fields in a
branch an `int64_t` option never takes, where clang counts `INT64_MAX`
rounding to 2^63; an explicit `(double)` says so, and changes nothing that
runs. Marking `fmt_escaped()` let GCC see the `NULL` that
`tests/logescape.c` passes to `%s` on purpose, and refuse it; the `NULL` now
goes through a `volatile`, and breaking the escaper's `(null)` still fails
that check.
**And dumbass us broke CI's macOS build doing it:** `tests/genopt.c` took
`av_printf_format` from `libavutil/attributes.h` in a test target that names
no libavutil dependency. Ubuntu keeps FFmpeg's headers on the default include
path, so the suite here built and passed; Homebrew's come only through
pkg-config, so macOS stopped at `'libavutil/attributes.h' file not found`.
The target now takes libavutil's headers, and links nothing more.

**`-Wextra` is shipped and gated, less two of its checks.** The build now
compiles with `-Wextra -Wno-unused-parameter -Wno-sign-compare`, and
`Compiler diagnostics` holds the rest of the set at zero as it does
everything else: missing initialisers, type limits, empty bodies, implicit
fall-through. The full set gave 35 diagnostics at 29 sites in `src/`, all of
them unused parameters (16) or signed against unsigned comparisons (13), each
read before it was kept off; `src/meson.build` says what they are, and
`tools/warn-gate.py --extra` now turns exactly those two back on to list
them. A `size_t` compared `< 0`, planted in `src/fun512.c`, fails the new gate
and passed the old one. GCC and clang both build `src/` with no diagnostic.
**And a correction:** the gate's docstring said since 2026-09-06 that its
unused `deemphasis` warning was the `-H` de-emphasis defect, and that "the
compiler has been pointing at it the whole time". Dumbass us diagnosed the
warning by its parameter's name: it names `setup_out_avctx()`, which never
needed the value, while the defect sat in `init_filtering()`, where
`deemphasis` was used, in a branch `hdcd` never let it reach. A test found
that defect (`b866900`); the docstring now says so.

**Every run's reading now ends with what it questions, what may be missing,
what to add next time, and what the logs carry beyond what was asked** (owner,
2026-11-03). Each item names its log line, what would settle it and who owns
it. The handshake README's *Filing and reading a run* says so, and
`docs/ROUND-37-READING-PLAN.md` is the checklist `.28`'s Full run with
Platterpus 0.7.117 will be read against, written before the run arrived.

**A standing word now covers a lap that answers, files or announces and moves
no pin** (owner, 2026-11-03): the session releases it in the pull request that
publishes it, and a release, a pin move and an override stay the owner's.
`CLAUDE.md` and the handshake README's *Releasing our lap* say so.

**`CLAUDE.md`: a check run through this session's credentialed proxy is not
evidence of what a stranger can read** (owner, 2026-11-03), after the steward
skill's fact passed that way and failed in CI. The file is at its 300-line cap,
so two sentences were tightened to make room.

**Our round 37 lap 5 answers Platterpus's lap 4, which crossed ours.** Their
lap 4, released 2026-11-03 at `platterpus@da3d1d98`, reached their `main`
after our lap 4 merged: it accepts our lap 3 S9's `Drive used:` as given,
copies our `seam-commands.md` byte for byte, gives `--reread-time-limit`'s PP
cell, and ships their 0.7.117 once `.28` is published. Our lap 4 was released
first by either measure, so the number is ours under K1; theirs is filed as
sent (`b2b669f`), and its cell is landed (`b99b286`). Lap 5 says `.28` is
published and their 0.7.117 names it, so the Full run is next, asks them to copy `seam-commands.md`
again with the cell, and announces `.29`'s raised minimums. On the owner's
word of 2026-11-03 it also proposes amending the protocol's K1 so that a lap
is sent when it reaches its side's default branch, which would have stopped
this crossing (S10). `OPEN`, released
on the owner's word of 2026-11-03, *"do everything needed to move forward for
this repo and for platterpus, and tell them to do the same"*, and sent when
its pull request merges green.
The golden reference and the interrupted sample, whose `Handshake:` line
names lap 5 with verdict `OPEN`, were **generated by `7b8722f`**, the commit
adding the lap, and **committed in the commit carrying this sentence**.

**The steward skill's merge-settings fact cites a page anyone can read now.**
`.28`'s entry says `skillcheck --verify` found all 11 of the skill's quotes at
their sources. It did, through this session's authenticated proxy, and dumbass
us cited GitHub's repository API for `delete_branch_on_merge`, which the API
shows only to a caller with write access: the weekly `steward-skill` job's
first run, dispatched on 2026-11-03 with no credentials, could not find it and
failed. The fact is two now, branch deletion and merge commits only, each
quoting the handshake README, which records the settings as read with write
access; 12 facts in all. The second quote is on `platterpus-fork` once this
merges, and is checked again then.

**The three defects `tests/tsan.supp` was proved against are a test now**
(backlog 145, part). Its header said three defects planted in the frame
handoff still fail under its suppressions; that was measured once, by hand,
on 2026-11-02. `tests/tsan_plants.py`, registered in TSan builds only (CI's
thread row), recompiles the planted copy of each with the build's own
commands from `ninja -t commands`, links it with the build's other objects,
rips `basic.cue` to FLAC and MP3 under the suite's own `TSAN_OPTIONS`, and
fails if a plant rips with no ThreadSanitizer report; the unplanted build
rips first and must report nothing. 9 s here. With the old
`ignore_noninstrumented_modules=1` back, or `swr_convert` and
`get_next_audio_pts` added to the suppressions, all three plants rip clean
and it fails; without `tests/tsan.supp` in `TSAN_OPTIONS` it says
`UNPROBED` and fails.
The rest of backlog 145, annotating our own frees for TSan, is decided
against, and `tests/tsan.supp` says why: the free follows the decrement that
orders it inside `av_buffer_unref()`, where no annotation of ours can sit, so
one at our call either orders nothing or hides a real race. An instrumented
libavutil is the way to drop the entries, and is not built.

**The check against TSan's old `ignore_noninstrumented_modules` reads every
file that runs or builds, not only `ci.yml`** (backlog 145, part).
`tests/workflows.py` looked for it in `ci.yml` alone, so the option back in
the suite's own `TSAN_OPTIONS` in `tests/meson.build`, in another workflow,
or in a `__tsan_default_options()` in the source would have hidden the
encoder side of the frame handoff again with the check passing. It now reads
everything under `.github/`, `src/`, `tests/` and `tools/` and the top-level
build files, skipping only prose, and matches the option where it is set, as
`name=value`, so a sentence naming it sets nothing and passes. Planted in each
of those three places, the new check fails, naming the file and line; planted
in `tests/meson.build`, the old one passed.

**For `.29`: every minimum version is now one a CI job builds**
(`docs/DEPENDENCY-PLAN.md` §3). The five FFmpeg libraries need FFmpeg
6.1.1's (libavcodec 60.31.102), libcdio 2.1.0, libcurl 8.5.0 and Python 3.11,
each the oldest CI builds or runs: Ubuntu 24.04's libraries in the Linux job,
and uv's Python 3.11 in the floor row. They were FFmpeg 5.1, libcdio 2.0, curl
7.66.0 and Python 3.10, and dumbass us had been promising builds on all four
that no job ever made. With curl's minimum past 7.85.0, its branch for the
deprecated `CURLOPT_PROTOCOLS` bitmask is gone from `src/accurip.c` and
`src/coverart.c`, so the HTTPS-only limit has one path, the one every build
compiled anyway. Platterpus builds on Fedora 44 or 45, past every one of
these; a dependency is handshake material all the same, so this is announced
in our next lap of round 37, before `.29` ships. Nothing a rip prints changes.
The dependency map (`docs/DEPENDENCIES.md`, `sbom.cdx.json`), with the new
minimums, and the provider contract, whose source anchor and `accurip.c` and
`coverart.c` line numbers move, were **generated by `2f38264`** and
**committed in the commit carrying this sentence**.

**Our round 37 lap 4 says `.28` is released before Platterpus's answer.**
On the owner's word of 2026-11-03, `.28` was published at `3f288fb` before
Platterpus answered our lap 3 S9, which lap 3 S16 had pre-committed to wait
for. Lap 4 says so, moves round 37's pin to `.28` on the operator's word of
2026-10-29, asks S9 and S15 again for their next lap, and reads their parser
at `platterpus@5fc6f010`: every wording `.28` changes reads there as it does
now, the drive and `Speed:` as any text and the pregap reason as text up to 64
characters. `OPEN`, and sent when its pull request merges green.
The golden reference and the interrupted sample, whose `Handshake:` line
names lap 4 with verdict `OPEN`, were **generated by `0f42363`**, the commit
adding the lap, and **committed in the commit carrying this sentence**.

0.9.4-rc3+platterpus.28 — 2026-11-03 — **beta**
===============================================
**For users:**
- A value the log writes, such as a title, is escaped, so it can no longer start a line of its own.
- A tag value can no longer make a file or folder named `.` or `..`, a name over 255 bytes is shortened and listed under `Names shortened:`, and a path past 1,003 bytes is no longer cut short.
- A failed write to the log, a CUE sheet or stdout is named and fails the run.
- AccurateRip and the Cover Art Archive are fetched over HTTPS only, and the AcoustID key is never written to the log, stdout or the `--diagnostics` record, and can come from `CYANRIP_ACOUSTID_KEY`.
- An option number that is not whole is refused, and a `-S` speed the drive will not take reads at the drive's own speed, where the rip stopped at exit 74.
- New, `--reread-time-limit`: under `-Z`, no read of a track starts once its reads have taken that many seconds.

**Released on the beta channel before Platterpus answered our round 37 lap 3
S9, on the owner's word of 2026-11-03**: *"When done, can you merge all to
main and release .28? If not do what you can to release .28 so we can keep
the laps going."* Lap 3 S16 had pre-committed to waiting for that answer, and
the owner's word overrides it. So S9's `Drive used:` revision clause ships as
`.28` prints it on a disc image; Platterpus's parser takes any text there, and
an amendment of theirs ships in `.29`. Round 37's pin moves to it at its
release, on the operator's word of 2026-10-29. Beta is this side's choice
under v8 E3, as `.27`'s was, and the stable channel stays `.23`.

**What it ships since `.27`**, each in an entry below:
- every value the log writes escaped, so none can start a line of its own
  (`46cec2a`);
- review C's changes, put to Platterpus in our round 36 lap 14 S8 to S12 and
  answered in their lap 15: a failed write to the log, a CUE sheet, the
  `--diagnostics` record or stdout named, and failing the run except for the
  record (`2aa3d8a`); the AcoustID key withheld from what is written, and
  taken from the environment (`8e54c84`, `9e23a24`, `fa9b304`); AccurateRip
  and the Cover Art DB over HTTPS only, with size caps (`e1c6601`); option
  numbers that are not whole refused (`428864b`, `c90ef0b`); and the memory
  and allocation fixes beside them;
- `Pregap searches:` (`14f9298`), and the `unknown` pregap's reason worded
  `sub-channel search bounds did not meet` (`b675efd`);
- `--reread-time-limit` (`195c58b`), and the `--diagnostics` record at `/11`
  (`bf010d7`);
- `Speed:`, `C2 errors:` and the media-change line saying what was asked, and
  a `-S` the drive refuses read at its own speed (`819c735`);
- the three path-component rules (`f69d414`), `Names shortened:` for a
  component over 255 bytes (`ed50558`), and a path past 1,003 bytes rendered
  whole (`cfd738e`);
- the build: C11, Meson 0.62, the hardening flags, `-Wformat=2`, GCC's analyzer
  in CI, and the hardening kept when clang ignores an LDFLAGS argument
  (`ae09b4d`).

**No drive has run it.** Every drive arm of `819c735` waits for the
operator's next run on the drive, which is round 37's Full run on `.28`.

The provider contract, the golden reference, the interrupted sample and the
dependency map were **generated by `ef413b1`**, the commit naming the
release, and committed at `3f288fb`, the candidate. **Published at
`3f288fb`**, ledger row 39, `release_seq` 39, after the suite passed there in
a fresh worktree, 164 of 164 with one run header
(`docs/release-evidence/3f288fb-suite.txt`), and a `git archive` build of it
with `-Ddeclare_released=true` named itself `g3f288fb`, ripped
`tests/fixtures/cdda.nrg` 2 of 2 tracks with 0 ripping errors, logged
`-- released build`, and verified with `-Y`, where a copy with one number
changed failed it. STATUS names `.28` released and the round's pin, and `.29`
next. The contract's `kept_read_began` row now reads `string`, where it
read null in every record when it was last generated, before the golden
reference carried the key's value.

**A steward skill, drafted and owned here, steers pull requests into
`platterpus-fork`.** `.claude/skills/steward/` holds the steps this session
kept writing out in every check-in's prompt: what green means in CI, ten jobs
passed and two skipped; the failures CI has had and their fixes; the reads
before a merge, the merge pinned to the head that was checked, and what
follows it; and the order of things before a push. `CLAUDE.md` is at its cap,
so the skill points to its rules rather than copying them. It is a draft, on
the owner's word of 2026-11-03, owned by the fork's session and built to
claude-code-skills' framework: `skillcheck .claude` reports only the plugin
catalog that a repository's own skill has no use for, and `skillcheck
--verify` finds all 11 of its facts' quotes at their sources. Its trigger
tests are in `.claude/tests/fixtures/modules/`, where the checker reads them;
running them is a model call each, by hand. The weekly `Dependencies`
workflow's new `steward-skill` job runs the same checks with its pinned
`skillcheck`, and fails on any finding but the catalog, a quote gone from its
source, or a fact past its check-by date: each was planted in a copy, and each
failed the job's script.

**The cover art cap is tested on an image that declares no size.** The
test's first try sent 64 MiB over the loopback and took longer than its 30 s
under ASan, so it was dropped, and only the callback was tested alone. Now
`tests/coverart_net.c` starts a fetch 8 bytes under the cap, as
`fetch_image()` adds to what it holds, and a server sends 16 bytes with no
length: the fetch is refused with the line naming 64 MiB and keeps nothing,
while the same 16 bytes from empty are taken whole. Removing the cap check,
or the refusal's arm for it, fails the test.

**A build under clang keeps its hardening flags when LDFLAGS holds an
argument clang ignores.** Our own backlog note said the flags went missing
when CFLAGS held one; run, CFLAGS was fine and LDFLAGS was not:
`LDFLAGS=-mmacosx-version-min=10.9` on Linux passed the compile-only check of
`-Werror=unused-command-line-argument`, then failed all four link checks
before any flag was added, and `meson setup` succeeded with no
`-fstack-protector-strong` anywhere in `build.ninja`. `src/meson.build` now
links the probe once with no flag and, when that fails, checks the flags
without the error and warns why. Platterpus's GCC build never took that path.
`tests/hardening_probe.py` sets up such a build, and fails on the old file; it
needs clang, which CI's suite rows lack, so there it skips. The dependency
map, which now lists clang, was **generated by `ae09b4d`** and **committed in
the commit carrying this sentence**.

**The redaction tool no longer eats the word after `--acoustid-key` in
prose.** Dumbass us wrote its key pattern for a command line and let it loose
on laps: "via --acoustid-key or CYANRIP_ACOUSTID_KEY" came out "via
--acoustid-key [withheld] CYANRIP_ACOUSTID_KEY". `tools/redact.py` now
withholds the next word as a key on the log's `Invoked as:` line, the
record's `invocation`, a line or Markdown code span that runs `cyanrip`, and
elsewhere only when no prose word looks like it (quoted, or holding a digit,
a capital or a symbol); a key's value no longer swallows a code span's
closing backtick. `tests/redaction.py` holds both sides, and fails on the old
pattern.

**Upstream's four commits after `7dbe56a` are merged, and change nothing we
build.** They touch only upstream's CI: pull-request triggers, a static Linux
binary and a macOS disk image on its releases, chromaprint in its Windows
build, and newer libraries for the static build. The merge keeps our
`ci.yml` and pinned `mingw-build.sh` and leaves `static-build.sh` out, so its
tree is the one before it; what moves is the merge base, now `648b1dd`.
`docs/upstream/sync-2026-11-03-ci.md` has the reasons, and what upstream's
static binary suggests for our end users is on `DEPENDENCY-PLAN.md`'s watch
list. The dependency map, whose fork-point line moved, was **generated by
`98ba60a`** and **committed in the commit carrying this sentence**.

**CI's thread row no longer fails now and then on a race TSan cannot see
ordered.** `deemph_with_hdcd` failed there with one ThreadSanitizer warning on
#76, as our notes record it did on #69's. Reproduced here, once in 72 runs
six at a time: the main thread's `av_buffer_pool_uninit()`, freeing the PCM
decoder at the flush, destroys the pool's mutex after an encoder thread locked
it in `pool_release_buffer()`, the two ordered by the pool's reference count,
an atomic in Ubuntu's uninstrumented libavutil. `tests/tsan.supp` names
`av_buffer_pool_uninit` beside its two entries of the same kind. Over 120 rips
of that scenario it matched 4 times, with no warning; without it, 2 of 120
failed on exactly that report.

**Every pinned dependency is at its newest release.** uv 0.13.6 and
setup-uv v10.3.3, which the weekly check had named behind; ruff 0.17.3, whose
Pyflakes verdict on all 70 files is unchanged; and LAME 4.0 in the Windows
build, up from 3.100 of 2017, which the weekly check never read, being a
tarball: 3.101 fixed a buffer overflow in the encoder the Windows binary
links. `docs/DEPENDENCY-PLAN.md` answers whether the old minimum versions are
still needed (end users build only in Platterpus's Fedora container, past all
of them, and no CI job builds at them) and proposes raising them for `.29`,
with a Fedora CI job. The dependency map was **generated by `3909bbb`** and
**committed in the commit carrying this sentence**.


**The upstream issues file gives the same answer in every clone.** Dumbass
us pushed #75 twice with `docs/upstream/issues-to-file.md` current here and
stale in CI, a CI round each: this clone's `master` branch sat at `7dbe56a`
while CI fetched `648b1dd`, and which commits link to upstream follows that
ref. The file now names the upstream commit its links were resolved against,
and `--check` renders against that commit, telling a clone that lacks it that
`git fetch origin master` brings it; a render reads `origin/master`, which any
fetch moves, before the branch (`e00c272`). `tests/upstream_issues.py`
recreates the stale state on a view of this repository with refs of its own.
The file, now naming `648b1dd`, and the dependency map, which counts that test
among `git`'s callers, were **generated by `e00c272`** and **committed in the
commit carrying this sentence**.

**The lap checker's test checks our sent laps a few at a time.** It re-checks
every lap we have sent, 51 now, one process each, and one at a time that grew
with every lap: 38.9 s alone here, and 95.3 s of its 120 s timeout on CI's
macOS runner on 2026-10-29. Run two at a time, the test takes 25.8 s here;
one per core was 24.5 s and starved the long tests running beside it. Its
comment in `tests/meson.build` still said 5.9 s, and says what was measured
now.

**The suite starts the black-box sweep first.** It must run alone, and meson
starts such a test only once every running test has finished, so registered
late it waited 29 s at 1231de5 for Settled facts with three of four cores
idle. Started first there is nothing to wait for. The other long tests keep
their order: starting all five together at the next priority took Settled
facts past its 120 s on CI's thread row twice, and they are left as they were.

**CI spends less time on runs nobody needs.** A pull request's run is now
cancelled when a newer commit is pushed to it (`f067950`): on 2026-11-02
PR #75 had three going at once, two on commits already replaced. A daily
schedule runs the Windows build alone on `platterpus-fork` (`f88a247`), so
its libraries' cache, keyed to MSYS2's packages, is rebuilt where every pull
request reads it rather than in one somebody is waiting on: PR #75's first
three runs each spent 20 to 23 minutes rebuilding it, against 2 from the
cache. The schedule commit forgot the dependency map, which lists every
workflow's triggers, and the suite said so before anything was pushed. The
map was **generated by `f88a247`** and **committed in the commit carrying
this sentence**.

**Our round 37 lap 3 is released, announcing `.28`**, on our operator's word
of 2026-10-29, *"you have permission to do everything you need to do to get
to .28"*. `.28` is built and not released. The lap gives what it carries,
each item with its commit, and proposes `seam-commands.md`'s §1b row for
`--reread-time-limit`, §7's regenerated `-S` rows and its `--diagnostics`
write-failure row for Platterpus to copy. One thing waits: `Drive used:` on a
disc image keeps libcdio's revision, a clause their round 36 lap 13 S5 never
accepted, because the golden checks read libcdio's version from it. `.28` is
published on their answer, and round 37's pin moves to it then.
The golden reference and the interrupted sample were
**generated by `b8be82e`**, the commit releasing the lap, and **committed in
the commit carrying this sentence**: beside the banner, the `Handshake:` line, the
timings, the signatures and where the interrupted sample's signal landed,
they show `.28`'s `Drive used:`, `Speed:` and the record at `/11`.

**A component over 255 bytes is shortened to fit, and the log says so**, the
fourth rule, which Platterpus's round 36 lap 13 S4 added on its owner's word,
in the wording our round 37 lap 1 S7 gave and their lap 2 S5 accepted. Until
now such a rip failed at its first open, and their app refuses one before
Start until `.28` is its default.
- **The cut**: the longest value in the component loses bytes from its end,
  the later of two as long, and a cut inside a UTF-8 character moves back to
  its start. A value shorter than what is left to take goes whole and the
  next longest gives the rest. The track number and the scheme's own text,
  the extension with it, are never cut, so a component they alone keep over
  255 bytes is left whole for the write to refuse. A space the cut leaves at
  the end or before the extension is trimmed. The tags keep every value whole.
- **The block**, after `Pregap searches:` or after `Gaps:` when no search
  ran, only when a name was shortened and only when files are written:
  `Names shortened:`, then `    <what>: <name as written> (<N> bytes as
  rendered)` for each, `folder`, `track N, <format>`, `cue sheet` or `log`,
  folders first, then tracks, the cue sheets and the logs. With two formats
  there are two cue sheets and two logs, one in each folder, and their lines
  read alike. The names are rendered from the tags known when the header is
  written, so a scheme naming a tag set during the rip, as `isrc` is, can
  name a file otherwise, as the same-file warning already could.

`tests/naming.c` holds the cut, its character boundary, the number, the tie,
a value going whole and a name left whole; `sc_names_shortened()` rips a
280-byte album and title in two formats and checks the block against lengths
computed from its inputs, the names on disk and the whole title in the tag.
Each part fails with its line reverted. A cut that takes nothing now ends
the loop: two of those reverts spun it forever before it did. P7f gains rule
4, and the contract's log inventory the block's two lines;
`PROVIDER-CONTRACT.md` was **generated by `ed50558`**, the commit carrying
the rule, and **committed in the commit carrying this sentence**.

**A path component a tag value is part of follows three rules**, as our
round 36 lap 12 S10 gave them and Platterpus's lap 13 S4 accepted. Measured
at `ed37997` with `-D <root>/{album_artist}/{album}` in all four `-T`
modes, `album=..` wrote the rip a directory above where it was asked for, at
exit 0, a U+0001 went into a directory's name, and `album=CON` made `CON`:
- **No `.` or `..` component**: its dots are `_` in `simple` and
  `os_simple`, and `․` U+2024 in `unicode` and `os_unicode`, on every system.
- **A value's U+0001 to U+001F**, the tab among them, are `_` in `simple` and
  their Control Pictures, U+2401 to U+241F, in `unicode`, and in the `os_`
  modes only on Windows. A tab in a value is no longer trimmed at a
  component's edge where this applies, since it is no longer a tab.
- **A device name Microsoft reserves**, before the first dot and in any case,
  gets `_` after it (`NUL_`, `CON_.flac`), in `simple` and `unicode` and in
  the `os_` modes on Windows.

A component only the scheme's own text makes is the caller's, so `-D
../music` and `-D CON` are written as given; the render records each byte's
origin to tell them apart. A leading dot and a trailing space or dot are
kept, as the lap said. `tests/naming.c` holds each rule in each mode, and
`sc_path_component_rules()` rips in each mode and finds the names
`PROVIDER-CONTRACT.md`'s new P7f predicts; each fails with its rule
reverted. P7f states the rules, read from the code that applies them, and P7b
no longer claims the table is the only change to a name. Its U+FFFD row, which
had read `**unclassified** -- ``` since that write landed, because the
generator read its argument from text with every string blanked, now says
what it writes. `PROVIDER-CONTRACT.md` with P7f was
**generated by `f69d414`**, the commit carrying the rules, and **committed in
the commit carrying this sentence**.

**The upstream issues file no longer links a commit our history does not
reach.** Dumbass us fetched upstream's `648b1dd` into this clone to read it,
and the issues generator, which linked any commit the clone held, linked it
as the fork's: a dead link in a file meant for upstream's tracker, and one
CI's clone, without the object, read as stale, so #75's evidence job failed.
A commit is now linked only when `HEAD` or our mirror of upstream's `master`
reaches it. CI still called the file stale, because our owner had synced
`master` to `648b1dd` and this clone's `master` was a stale cache of it, so
our render left the commit unlinked where CI's linked it to upstream.
`docs/upstream/issues-to-file.md`, rendered with `master` refreshed and
report 28 linking `648b1dd` to upstream, was
**generated by `13b027e`** and **committed in the commit carrying this
sentence**.

**A path over 1,003 bytes is written whole.** Upstream's `crip_get_path()`
renders every path into the 1,003 bytes inside the `AVBPrint` itself, which
`av_bprint_finalize()` hands back cut without a word, and every release of
this fork shipped that one line unread. With `-D "<root>/{album}"` five times
over and a 200-byte album, `basic.cue`'s log, cue sheet and both tracks went
to one 1,003-byte path with no extension, a FLAC stream with the log's text in
it, while the rip printed `Rip completed:  yes (2 of 2 tracks)` and exited 0.
A path now renders without a limit, and one the buffer cannot hold is not
given at all. `tests/naming.c` renders a 1,011-byte path, and fails with the
old buffer. The same rip now leaves four files, each under its own name.

**Upstream report 28 is drafted** (`docs/upstream/defect-reports.md`), for
the same line in upstream, `src/naming.c:410` at `7dbe56a` and at `648b1dd`,
which `git ls-remote` gave for upstream's `master` on 2026-10-30, four
commits on and every one of them under `.github/`. It names `cfd738e` and is
not filed: filing is the operator's. `docs/SETTLED.md` gains its re-check
row. The report's preamble and STATUS's list had stopped at report 26 since
report 27 landed, and count both now. `docs/upstream/issues-to-file.md`, now
28 items, was **generated by `d700c50`** and **committed in the commit
carrying this sentence**.

**Four drive lines say what was asked, and a speed that cannot be set no
longer stops the rip**, as our round 36 lap 12 S11 proposed and Platterpus's
lap 13 S5 accepted, with our round 37 lap 1 S8's wording, which their lap 2
S6 accepted:
- **`Speed:`** without `-S` reads `default (drive not asked whether it can
  change speed)`. libcdio never asks, so `unchangeable` and `changeable` were
  its constant.
- **`Drive used:`** on an image reads `none (disc image, read by libcdio's
  CDRWIN driver, revision 2.1.)`. The revision clause is ours, kept because
  it is the only place a log names libcdio's version, and put to Platterpus
  in our round 37 lap 3.
- **A failed capabilities query** prints `C2 errors:      unknown
  (capabilities query failed)`, and gives the disc ISRC that reason.
- **A failed media-change query** stops the rip with `Drive media change
  query failed (libcdio error N), stopping!`, exit 74 as before. `Drive media
  changed, stopping!` is kept for a change the drive reports.
- **`-S`** that libcdio cannot set reads at the drive's own speed, with
  `Speed:          default (setting 8x failed)` on a drive or `default (disc
  image, 8x not applied)` on an image. It no longer exits 74 with `Device
  does not support changing speeds!`.

`tests/drivecaps.c` holds every wording of the two header lines, the drive
arms no image reaches among them. `sc_drive_answers_as_answers()` holds the
image arms, a failed query and both media-change answers through
`tests/imagecap.c`. Reverting the media-change fix fails it. **Needs
hardware verification**: a drive has shown none of the drive arms.
`PROVIDER-CONTRACT.md` gains the three new lines and loses `Device does not
support changing speeds!`, and `docs/seam-commands.md` §7's four `-S` rows
now read `accepted` with the `Speed:` value; both were
**generated by `819c735`**, the commit changing the lines, and **committed in
the commit carrying this sentence**.

**The `--diagnostics` record is `cyanrip-diagnostics/11`**, adding two keys
to each track, as our round 36 laps 4, 7 and 10 proposed and Platterpus's
laps 3 and 11 accepted, read by their 0.7.113:
- **`isrc_disc_read`** names the read that gave `isrc_disc`: `read
  sub-channel`, `q frames`, `read sub-channel, again`, or `disc image` when
  libcdio answered from an image's own file and sent no command. It is
  `null` where `isrc_disc` is.
- **`kept_read_began`** is when the read the files carry began, in UTC, as
  the log's `Kept read began:` gives it, `null` when no read finished.

`sc_disc_isrc_line()` holds both against a cue sheet's ISRC lines and the
block's own line. `tests/diagrecord.c` renders both, with a track whose
ISRC came from Q frames. Each check fails with its half reverted. A drive
shows the three drive words only on a disc that carries ISRCs.
`PROVIDER-CONTRACT.md`'s P8 declares both keys and the schema; it was
**generated by `bf010d7`**, the commit moving the record, and **committed in
the commit carrying this sentence**.

**`--reread-time-limit SECONDS` bounds `-Z`'s re-reads by time**, as our
round 36 lap 10 S11 gave it and Platterpus's lap 11 S6 accepted it. After
each whole-track read of a `-Z` track that has not converged, once its
reads have taken SECONDS or more since the first began, no further read
starts.
- **No read is cut short.** A read in progress is never stopped, so the
  first read always runs.
- **The kept read** is the one the repeat limit would keep.
- **The header** prints `Re-read limit:  600 s a track, checked between
  whole-track reads`, below `Retry limit:`, only when the option is given.
- **The loop ends with** `Done; (time limit of 600 s reached after 4 reads;
  at most 2 reads agreed)`, with the repeat limit's last-read and
  AccurateRip clauses as they are.
- **The track block** reads `Secure re-read:  did NOT converge after 4
  reads (time limit of 600 s reached)`, and the track `read with errors.`
- **Where both limits are reached at once**, the repeat limit is named.
- **Refused with exit 64** without `-Z`, and at 0.

`sc_reread_time_limit()` slows and varies the reads through
`tests/badsector.c`. It fails with the time check disabled, when the loop
runs to the repeat limit of 50. The time-limit line's AccurateRip and
last-read forms are built as the repeat limit's are, and no test reaches
them. A drive shows it only on a disc that does not converge.
`PROVIDER-CONTRACT.md` gains the flag and its lines; it was
**generated by `195c58b`**, the commit carrying the flag, and **committed in
the commit carrying this sentence**.

**An `unknown` pregap now says the search's bounds did not meet**, in
`Gaps:` and in the track block: `unknown (sub-channel search bounds did not
meet)` in place of `unknown (sub-channel CRC mismatches)`. The search ends
in that state whenever its bounds fail to meet, whether frames failed their
CRC or answered for another sector. Round 36's run of 2026-10-28 printed the
old words over a record in which no sector failed its CRC (our round 36 lap
16 S9). The wording is our round 37 lap 1 S6, which Platterpus's lap 2 S4
accepted and their 0.7.116 reads. `sub-channel unreadable` is unchanged.
`sc_unknown_pregap_reasons_agree()` holds the two lines to each other and to
the agreed words, and fails with either half reverted; `tests/logrender.c`
renders the track block's.
`PROVIDER-CONTRACT.md`'s line for it was **generated by `b675efd`**, the
commit carrying the rename, and **committed in the commit carrying this
sentence**.

**Platterpus's round 37 lap 2 is filed**: `OPEN`, released on their owner's
word of 2026-10-29, read from their `main` at `c5e3ff2b`, 10,539 bytes. It
accepts our lap 1's four wordings as given, `Pregap searches:`, the renamed
`unknown` reason, `Names shortened:` and the new `Speed:` values. Their
0.7.116 reads all four. Our S9's two §7 rows are taken in outline for the
lap that announces `.28`. Their 0.7.117 is to name `.28` once it is
published. Our lap 3 announces `.28`, once it is built.

**The Full run of `.27` with Platterpus 0.7.115 is filed**, on our evidence
branch at `33afdcb` (`docs/rig-2026-10-29-5aeefc4/`). It ran on 2026-10-29
from 04:17:08Z on the pair our round 37 lap 1 names.
- **The result:** pass 440, fail 0. Of the 128 unreachable steps, 127 are
  sections P5 and P6, which 0.7.115 skips because it approves and reviews the
  same build.
- **Integrity:** all 108 hashed members match, and all 12 signed logs verify
  with `-Y`.
- **Track 9's pregap** is again never 94: it is `unknown` in 11 logs and 95 in
  1. Both logs that rip track 9 leave LSN 145567 undecided, the same sector as
  on 2026-10-28. This time one sector gave no frame passing its CRC, so the
  `unknown`'s words do not contradict its record.
- **The whole disc** reads 13/14 accurately ripped, and the `-Z 2` rip 12/14.
- **Records:** the cache table gains the run's row and its tallies now say
  twenty-nine.
- **STATUS's runs table** still showed 2026-10-26 as the newest run, because
  dumbass us filed 2026-10-28's run without touching it. It now has both
  runs.

**Our round 37 lap 1 is released, opening round 37**, on our operator's word
of 2026-10-29, *"then do it"*. It opens on the newest released pair, `.27` at
`5aeefc4` with Platterpus's 0.7.115. It reviews `.28`, which is not built in
full, and it proposes, before the build, the four wordings `.28` owes
Platterpus:
- the `Pregap searches:` block, already on `platterpus-fork`;
- the `unknown` pregap's reason, renamed to `sub-channel search bounds did
  not meet`;
- a `Names shortened:` block for a path component cut to 255 bytes;
- `Speed:          default (setting 8x failed)` when `-S` cannot be set,
  which no longer stops the rip.

The round closes on the Full run on `.28` through their first release that
reads all four. The pin moves to `.28` only on our operator's word.
The golden reference and the interrupted sample were
**generated by `437d282`**, the commit releasing the lap, and **committed in
the commit carrying this sentence**; only the banner, the `Handshake:` line,
the timings, the signatures and where the interrupted sample's signal landed
moved.

**Our round 36 lap 18 is released, with verdict `GO`, and closes round 36**
on our operator's word of 2026-10-28, *"you are approved to release your lap
when ready"*. It approves `.27` at `5aeefc4` with Platterpus's 0.7.114 on the
operator's answer to our lap 16 S15, *"1. i approve it"*: `.27` approved on
this run, with S10 fixed before our closing lap, which `14f9298` does. Their
lap 17's `GO` is the other half, and their `FORK_PIN` rolls to `5aeefc4`.
Four open items planned for round 36, three ours and one theirs, move to
round 37, whose first lap is ours and carries the `Pregap searches:` block's
wording.
The golden reference and the interrupted sample were
**generated by `6f401cb`**, the commit releasing the lap, and **committed at
`2ccaf88`**. Besides the banner, the `Handshake:` line, the timings, the
signatures and where the interrupted sample's signal landed, both gain the
`Pregap searches:` block `14f9298` adds, for track 3.

**Every track a sub-channel search ran on has its record in every log, ripped
or not.** A `Pregap searches:` block after `Gaps:` gives each searched track
its `Pregap search:` record, word for word as that track's own block gives it.
Until now the record was printed only in a ripped track's block, while `Gaps:`
names every track. So on round 36's Full run, the 21 `.27` logs that did not
rip the reference disc's track 9 listed its pregap as `unknown` or 95 with
nothing saying why (our lap 16 S10, which Platterpus's lap 17 S4 accepted).
Nothing is printed when no search ran. `sc_pregap_search_record_listed()`
holds it on a rip of one track of `basic.cue`, and fails with the fix
reverted, or with one word of the new line changed. It is not released: its
wording goes to Platterpus in round 37 with the `unknown`'s reason renamed,
before a build carries either.
`PROVIDER-CONTRACT.md` gains the block's two lines; it was
**generated by `14f9298`**, the commit carrying the fix, and **committed in
the commit carrying this sentence**.

**Platterpus's round 36 lap 17 is filed**: `GO`, released on their owner's
word of 2026-10-28, read from their `main` at `4c915be9`, 14,993 bytes. It
reproduces our lap 16's track 9 counts, accepts S9 and S10, and quotes their
owner's word on our S15, *"1. approve it"*. Our lap 18 closes the round once
S10's fix is landed.

**Our round 36 lap 16 is released, with verdict `HOLD`**, on our operator's
word of 2026-10-28. It files Platterpus's lap 15 and reads round 36's Full
run on `.27`:
- **`Recordable:`** answers for a pressed disc, the first of our lap 14's
  three conditions for `GO`.
- **Track 9's pregap** differs from EAC's 94 in all 23 `.27` logs, and in the
  21 that do not rip track 9 no `Pregap search:` line says why (S10). That is
  the second condition, as written, so the pre-commit does not give `GO`.
- **R3 against R6.** R3 says a fix never holds the verdict on the build
  tested; R6 makes the pre-commit bind. The lap puts that to our operator:
  approve `.27` on this run, with S10 fixed before our closing lap, or hold
  round 36 for the build after `.27` and another Full run.
- **Their S7 and S12, accepted.** A record that cannot be written keeps exit
  0, its §7 row going into round 37's `seam-commands.md`; and a wrong
  sentence goes back corrected whole, both ways.
- **The `unknown`'s reason** names CRC mismatches where the record shows none
  stopped the search (S9). Its rename is for round 37, since Platterpus reads
  the words.

It was written held because it asks our operator something, which the
standing word for round 36 does not cover, and they released it the same
day: *"release lap 14 when ready"*, then *"sory, i mean 16"*. The golden reference and the
interrupted sample were **generated by `1eea89f`**, the commit releasing the
lap, and **committed in the commit carrying this sentence**; only the banner,
the `Handshake:` line, the timings, the signatures and where the interrupted
sample's signal landed moved.

**Round 36's Full run, `.27` with Platterpus 0.7.114 on the reference disc,
2026-10-28, is filed** on the evidence branch at `dd89498`
(`docs/rig-2026-10-28-5aeefc4/`), from bundle
`platterpusbundle20261028t030745z.tar.gz`, with its 101 manifest rows and
README.
- **Verdict:** pass 553, fail 0, unreachable 1. All 178 hashed members match
  the sender's SHA-256, and all 24 signed logs verify with `-Y`.
- **`Recordable:` answers for a pressed disc:** all 23 `.27` logs read `no,
  CD-ROM (drive's current profile)`, where `.26`'s read libcdio's `0xffff`.
- **Track 9's pregap is never 94 on `.27`:** `unknown` in 21 logs and 95 in
  2, against 94 in all six `.25` logs. In the two logs that rip track 9,
  `Pregap search:` leaves one sector undecided, LSN 145567, the one between
  94 and 95. Every sector asked gave a frame that passed its CRC, and 210
  frames answered for another sector. So the `unknown`'s words, `sub-channel CRC mismatches`, name a cause
  its own record contradicts. The other 21 logs do not rip track 9 and carry
  no `Pregap search:` line for it, the two 95s among them.
- **P6 and P5, track 3:** verified in 2 of 4 paired rips on `.25` and 0 of 4
  on `.27`, and in 0 of 2 timed rips on `.25` and 2 of 2 on `.27`: 2 of 6
  each, with three checksums read under both builds.
- **P5:** `.27` took 0.341 of `.25`'s time on tracks 1 to 3, and both builds
  read slower than on 2026-10-26; `.27` changes no read, speed or
  media-change call from `.26`.
- `KNOWN-ISSUES.md`'s cache table gains the run's row, and its tally, which
  said twenty-two while the table grew to twenty-seven, says twenty-eight.

**`CLAUDE.md` sets the tone from round 37**, on the owner's word of
2026-10-28: an easy mistake by either side is called out with bite in laps,
commits, pull requests, this file and notes to the operator, the facts exact,
and never at a person, a wire header, a statement's fields or anything sent
upstream. Aimed at ourselves it is clever and specific, not generic
self-abuse. No code or process changes with it.

**Our round 36 lap 14 is released**, on our operator's word of 2026-10-28,
on #68's branch, which carries it to `platterpus-fork`. It files
Platterpus's lap 13, accepts its two amendments for the build after
`.27` (a path component over 255 bytes shortened at a character boundary; a refused `-S` read at the
drive's own speed, not stopping the rip), and puts to them every change since
`.27` from review C and its two checks (S8 to S12): failed writes named and
failing the run, whether a lost `--diagnostics` record should, the AcoustID
key withheld, the databases over HTTPS with caps, and numbers that are not
whole refused. `STATUS.md` says the same. The golden reference and the
interrupted sample were **generated by `6da676f`**, the commit carrying the
lap, and **committed in the commit carrying this sentence**; only the banner,
the `Handshake:` line and the timings moved.

**The check of #68** (2026-10-28), by the claude-code-skills session at
`60825d6`, each item checked against this tree first; *seam* as below.
- **`errno` across logging**: #68's checked log writes cleared `errno` and
  left it at 0, and FFmpeg's and libcdio's log callbacks write through them,
  so a library that logged and then read `errno` read 0. Had libcdio logged
  during a failed read at `-P 0`, `crip_read_audio_salvaging()` would not
  have seen ENOMEDIUM and would have filled a missing disc with zeros. Each
  write now puts `errno` back; `tests/logrender.c` checks it with stdout
  working and failing (`6c91d26`).
- **The AcoustID key** (*seam*): `--acousticid-key K`, `--acoustd-key K` and
  `-acoustid-key K` are refused before a log opens, and left `K` in the
  `--diagnostics` record's invocation. A misspelt flag is always refused and
  genopt reads nothing after the argument it stops at, so every argument
  after it is withheld, as is the value of a refused `--flag=value`, in
  genopt's refusal too; the key's value is withheld wherever it appears. The
  line is recorded from a copy of `argv` made before genopt splits lists in
  place. `CYANRIP_ACOUSTID_KEY` loses a trailing space or line break, and a
  test now shows it is read (`fa9b304`).
- **Data track writes** (*seam*): a failed open, write or close of the data
  track's file that set no `errno` logged `Success!`, counted the track and
  exited 0; each now clears `errno` first and falls back to EIO, so the run
  names the error and exits 1. `tests/losewrite.c` fails each call
  (`53553cb`).

The provider contract was **generated by `ee9d20e`** and **committed in the
commit carrying this sentence**. `tools/contract-delta.py --text` names the
changes: P3 and P5 each gain `Unable to allocate memory for the command
line!`; P4 counts 5 sites of exit 1 where it counted 4; P2, P5a and P7 move
by line numbers only. The dependency map is unchanged
(`tools/gen-dependency-map.py --check`).

**The operator's follow-ups to review C** (2026-10-27), each checked against
this tree first; *seam* marks what Platterpus can notice, which ships in
`.28` only once they accept it in a lap.
- **3.7, TSan**: CI's thread row ran with `ignore_noninstrumented_modules=1`,
  which dropped every access inside FFmpeg, the encoder threads' reads of a
  handed-over frame among them. `tests/tsan.supp` names instead the writing
  side of the two shapes the 746 reports took, `av_buffer_unref` and
  `av_samples_set_silence`, loaded by a default test setup in a TSan build.
  Three defects planted in the frame handoff fail with it and none failed
  under the old option; its header says which and how (`f3138b1`).
- **3.6**: the analyzer step, and two others that piped a command whose
  status mattered, set `pipefail`; `tests/workflows.py` runs the step as
  Actions does on a failing stub build (`b95de37`).
- **1.3** (*seam*): a log that lost a write is left without its `Log FUN512`
  line, so `-Y` reports it as having no checksum (exit 3) rather than valid;
  every checked write clears `errno` first, so a stale value is not given as
  the reason (`f8d1c3a`). `lost_log_line_is_not_signed` fails one write
  through an `LD_PRELOAD` shim. The contract's regeneration caught that
  change hiding the replay's `--- %zu earlier message(s) dropped` line from
  it, though the log was unchanged; that line is written with `fprintf()`
  again (`b92882f`).
- **1.4** (*seam*, additive): `CYANRIP_ACOUSTID_KEY` gives the key outside
  `argv`; its value is withheld after any spelling of the flag, in its `=`
  form, in genopt's refusal of that form and after `-k` (`9e23a24`).
- **3.5**: each hardening flag is checked with clang's unused-argument
  warning as an error, so Apple clang's ignored `-fstack-clash-protection`
  is left out (`a4995c9`).
- **1.5** (*seam*): tests through `fetch_image()` itself for the HTTPS limit
  and the size cap; an image refused by its declared size is now named as
  larger than 64 MiB, as one refused by what arrived was (`2508027`).
- **2.2** (*seam*): a leading space or `+` is refused by `-P`, `-c`, `-p` and
  `-t`, and `-R` no longer reads `2 x` as release 2 (`c90ef0b`).
- `tests/redaction.py` fails when the binary meson gives is missing and skips
  when run by hand without one (`f672cc9`); actionlint and zizmor lint the
  workflows in CI (`7427c62`).

The provider contract was **generated by `b92882f`** and **committed in the
commit carrying this sentence**. `tools/contract-delta.py --text` names the
changes: P2 and P5 each gain `Invalid release index %s!`, `Invalid track
number %.*s, list has %i tracks!` and `Unable to parse command line argument:
%.*s[withheld]`; P4 counts 42 sites of exit 64 where it counted 40; P3, P5a
and P7 move by line numbers only. The dependency map was
**generated by `dd0902e`** and **committed in the commit carrying this
sentence**: bash is also run by `tests/workflows.py`. `dd0902e` reads the
build's `-Werror=` flags from `build_opts` alone, so the hardening checks'
own `-Werror=unused-command-line-argument` is not listed as one.

**Review C, sections 2 to 7**, each item checked against this tree first.
What a consumer can notice is marked *seam*; it ships in `.28` only once
Platterpus accepts it in a lap, as the operator's message of 2026-10-27 asks.
- **2.2** (*seam*): `-P`, `-c`'s two numbers and `-p`'s track refuse a value
  that is not a whole number, named as typed, with exit 64 (`428864b`). Each
  checks its old range first, with its old message, so an input refused
  before is refused in the same words that `docs/seam-commands.md` §7, a
  shared document, records. The argv table check found the first version of
  this changing one of those words, `-p =drop`, before it left this machine.
- **The build** (*seam*, a consumer that builds needs them): Meson 0.62 or
  later, built with in CI (`451a761`); `c_std=c11` (`72dccd5`); Python 3.10 or
  later, checked at setup, after the whole suite passed with 3.10 (`e3ab2bc`);
  hardening flags, each kept only where it links (`f316656`); `-Wformat=2`
  (`cc968e0`), with FFmpeg's log callback marked printf-like for clang, which
  CI's macOS job found (`bf9ba09`).
- **Checks of the build**: the warning gate reads the build directory meson
  tests (`426926f`); the oversize log check skips with 77 rather than passing
  (`6771e36`); GCC's analyzer in CI, its five findings fixed at their source,
  two of them reachable on a failed allocation (`d53ef03`); the suite under
  TSan, and one rip under Valgrind's memcheck (`2693659`); fuzz harnesses for
  the JSON reader, AccurateRip's response and `-Y`'s log check, run over seeds
  in every build and under libFuzzer in CI (`51e4fda`).
- **TSan did not run clean here**, as the C audit found it: each report was
  FFmpeg freeing or reusing a frame buffer that `swr_convert()` had read on
  an encoder thread, ordered by libavutil's atomic reference count, which TSan
  cannot see in a library built without it. None involves an access in this
  program's own code. CI's TSan row first ignored every access inside an
  uninstrumented library; named suppressions replace that above.
- **CI and the repository**: no checkout keeps its token (`cc5545c`); a
  conflict marker fails CI (`e0721f2`); the Windows build script runs strict
  and stops where a step fails (`7b9713f`); the session hook says what it did
  only once git did it (`119c4b1`); `SECURITY.md` (`46e9b93`); ruff's Pyflakes
  rules over the Python, after removing what they found (`ed0269b`,
  `b0e3928`); ShellCheck over the scripts and gitleaks over the history
  (`b45b40e`); commit subjects checked (`b55fd63`); line endings fixed at LF
  and an `.editorconfig` (`5704471`).
- **The Python tools**: the two history checks skip in a shallow clone
  rather than pass (`e411dca`); the manifest generator stops on a git failure
  rather than dropping `-Ddeclare_released=true` (`8dccd19`); each network call
  and each settled-fact row has a time limit (`10061dd`); every text read,
  write and pipe names UTF-8, 354 calls, with a test that keeps it so
  (`3ca3e04`).
- **Records**: `CLAUDE.md` says a release needs no tag (`78c0245`); the README
  says which install routes are upstream's (`56cf688`) and gains the fork's
  development, release, security and licence sections (`f7718e7`); eleven
  executed plans are deleted (`23353df`).

Each test named here fails with its fix reverted. The provider contract was
**generated by `bf9ba09`** and **committed in the commit carrying this
sentence**. `tools/contract-delta.py --text` names the changes. P2 and P5
each gain 2.2's four refusals as typed: `Invalid paranoia level %s`,
`Invalid discnumber %s`, `Invalid totaldiscs %s` and `Invalid track idx for
pregap: %s`. P4 counts 40 sites of exit 64 where it counted 36. P3, P5a and
P7 move by line numbers only. The dependency map was
**generated by `578be0c`** and **committed in the commit carrying this
sentence**. It now gives `c_std=c11`, Meson `>=0.62.0` and Python `>=3.10`,
the last read from `meson.build`, and the programs the new tests run: bash,
sh, ruff, valgrind and xargs. `578be0c` keeps the Meson floor check's Python
out of the line about the skills check's.

**Review C's first section, the items Platterpus can notice**, built here and
shipped in `.28` only once Platterpus accepts them in a lap, as the operator's
message of 2026-10-27 asks:
- **1.3**: a write that fails to a log, a CUE sheet or stdout is named, with
  its error, and the run exits 1 unless a class already applies (`2aa3d8a`).
  Each file keeps the first error it met. A log's or sheet's name goes to
  stdout once it is closed, and stdout's own to stderr. The diagnostics record
  names a failed write on stderr, as it named a failed open, and like that open
  it leaves the exit code at 0. `docs/seam-commands.md` §7, a shared document,
  records it that way. A failing code for both changes that document, so it
  is proposed to Platterpus rather than made here. `lost_writes` points each
  at `/dev/full`, and skips where there is none.
- **1.4**: `Invoked as:` and the record's `invocation` give `--acoustid-key`'s
  value as `[withheld]` (`8e54c84`), and `tools/redact.py` withholds one an
  older build wrote (`32d032a`). `acoustid_key_withheld` and
  `tests/redaction.py` hold each.
- **1.5**: AccurateRip and the Cover Art DB are fetched over HTTPS, with the
  request and any redirect limited to it (`e1c6601`). A response is capped at
  4 MiB and an image at 64 MiB, each cap with its own message. A URL given
  with `-C` keeps the scheme its caller chose. `tests/arresp.c` and the new
  `tests/coverart_net.c` hold it, and nothing in them leaves the machine.
- **The Windows build's curl had no TLS backend** (`f897f1d`). It was
  configured with `--with-winssl`, which curl 8.23's configure no longer has,
  and with `--without-ssl`. The released Windows builds still fetched both
  databases, which they reached over `http://`, but a `-C https://` URL failed
  there. curl now builds with Schannel. The build stops if `libcurl.pc` lacks
  HTTPS, and a static build links curl's private libraries. Found surveying
  the other forks of cyanrip. The Windows job in CI is what builds it.

**Five points from the independent check of #65**, each with a line in the
handoff:
- a failed allocation part way through an AccurateRip response now keeps
  nothing (`8442350`). It had left the tracks already filled marked found and
  unsorted. `tests/arresp.c` makes the allocation fail;
- the track encoder's clone of the cover packet is checked (`5d1ca73`);
- a CUE sheet line lost to a failed allocation is named as lost text, and the
  run exits 1 (`4537ff9`);
- `tests/gen_fixtures.py` keeps the committed `art.avif` when ffmpeg has no
  libaom-av1 encoder (`3d491a8`);
- and a note on #65's `181473a`: testing `res != CURLE_OK` rather than
  `res < 0` makes `fetch_image()` free the art on four more error paths: the
  transfer's own failure and the three queries after it. That cleanup never
  ran before. Neither the check nor a reading here found anything it breaks.
  Each path returns an error. A Cover Art DB cover that fails is not counted,
  and one `-C` gave stops the rip before the report that reads it. The
  context's own cleanup then frees it again, which is safe: every field was
  freed to NULL.

Every test named fails with its fix reverted, each part alone. The provider
contract was **generated by `bd6cfa8`** and **committed in the commit carrying
this sentence**. `tools/contract-delta.py --text` names the new rows. P2 gains
the two cap messages and `Unable to write the log` and `the CUE sheet`. P5
gains those four, `Couldn't write diagnostics path` and `Unable to write to
stdout`. P3, P5a, P7 and P8 change in line numbers only. The dependency map,
whose two database URLs are now `https://`, was **generated by `bd6cfa8`** and
**committed in the commit carrying this sentence**.

**Review C's first section: the fixes that need no change on Platterpus's
side**, from the claude-code-skills session's review of 2026-10-27
(`REVIEW-C-2026-10-27.md`, read on the operator's word of that day). Each item
was checked against our code at `590e959` first, and each held:
- **1.1**: a cover's codec parameters are copied with FFmpeg's own functions
  for the art, the saved file and each track's muxer, so each owns its
  extradata (`af89fcc`). `art_extradata` rips `tests/fixtures/art.avif`, an
  AV1 cover whose parameters carry extradata, which PNG and JPEG do not.
- **2.1**: the cover packet is written once and that write's error kept, and
  each clone is checked (`f0dd963`).
- **2.3**: a cover URL is recognised by its whole scheme (`56728f4`);
  `art_local_name` rips a local cover named `httpd.png`.
- **1.2**: the Cover Art DB fetch checks the room before it stores a cover
  (`eeeed86`).
- **2.4**: the allocations the review names are checked, and both reallocs go
  through a temporary (`181473a`).
- **1.7**: `tools/ingest-bundle.py` refuses a member whose name resolves
  outside `--into`, and files nothing (`e3b138c`).

Each new test fails with its fix reverted: `art_extradata` in a plain build for
the tracks' copy and in the sanitizer rows for the other two, `art_local_name`
and the bundle test in any build. 2.1, 1.2 and 2.4 have no test: each needs a
failed allocation, a failed write or a Cover Art DB download. The fixes add
six lines to the contract's P2 and four to P5, each on a path that crashed or
misreported before; they are announced to Platterpus in our next lap, and
`.28` ships them only once Platterpus accepts. Items 1.1, 1.2, 2.1 and 2.3
are in upstream's code too. The provider contract was
**generated by `0873cb3`** and **committed in the commit carrying this
sentence**; `tools/contract-delta.py --text` names the new rows: P2 gains
`Unable to copy cover art parameters:`, `Unable to copy cover image
parameters:`, `Unable to get cover art "%s": %s!`, `Unable to read AccuRIP DB
data:` and the Cover Art DB's front and back `not fetched` lines, and P5 the
first four of them. P3, P5a and P7 change in line numbers only.

**Found while testing 1.1, and not fixed**: the log's `Embedded cover art:`
names a cover that FFmpeg's FLAC muxer dropped. Recorded in KNOWN-ISSUES; the
fix changes a P2 line, so it waits for a lap.

**Platterpus's round 36 lap 11 is filed, and our lap 12 answers it**, held on
our operator's word of 2026-10-26 and released on their word the same day.
Their lap names `.27` under review
and accepts our `--reread-time-limit` and `disc image`, both to be built in
`.28`. Our lap 12:
- **corrects our lap 10 S13** (S3): the Full run on `.27` needs their 0.7.114,
  since 0.7.113 runs only `ca0f097` as the build under review, and its paired
  rips are `.25` against `.27`;
- **asks which twelve `.26` rips** their "0 of 12" for track 3 counts (S4, S5):
  2026-10-21's securing pass verified `59D352DD` on `.26`, and counted alike
  the two runs give 3 of 8 against 0 of 8, or 3 of 8 against 1 of 15;
- **reads the 2026-10-26 run** (S6 to S8), and their counts agree with ours;
- **proposes three changes for `.28`**: the log's escape (S9, built at
  `46cec2a`), three rules for path components a tag value makes (S10), and
  wordings for four drive lines that print libcdio's default or failure as the
  drive's answer (S11).

KNOWN-ISSUES's `Speed:` entry is corrected: the bit is libcdio's constant
wherever its MMC page parser answers, not only on Linux, and the opposite
constant on macOS. STATUS names lap 12 as the newest, and 0.7.114 as the
release the run waits on.

The golden reference and the interrupted sample, whose `Handshake:` line now
names round 36's lap 12, held, with verdict `OPEN`, were
**generated by `ab95d49`**, the commit carrying the lap, and **committed in
the commit carrying this sentence**.
At its release they were regenerated, their `Handshake:` line naming lap 12
released, **generated by `eed6940`**, the commit releasing it, and
**committed in the commit carrying this sentence**.

**A run of `.26` with Platterpus 0.7.113 on the reference disc, 2026-10-26, is
filed** on the evidence branch at `a0d1769` (`docs/rig-2026-10-26-ca0f097/`),
from bundle `platterpusbundle20261026t121221z.tar.gz`. It began at 12:12:21Z,
46 minutes before `.27` was published, so it is not round 36's closing run on
`.27`. It carries section P6, track 3 ripped eight times in ABBA order on `.25`
and `.26`, and P5, the timed rip.
- **Verdict:** pass 553, fail 0, unreachable 1. All 181 hashed members match
  the sender's SHA-256, and all 25 logs verify with `-Y`.
- **P6:** track 3 was verified by AccurateRip in 1 of 4 rips on `.25` and 0 of
  4 on `.26`, with seven distinct checksums in eight rips. Eight rips cannot
  tell the builds apart.
- **P5:** `.26` took 0.189 and 0.191 of `.25`'s time on tracks 1 to 3.
- **The repeat limit's `last read` clause printed on a drive for the first
  time** (track 3, the whole-disc rip's securing pass), so STATUS's
  `repeat-limit-last-read`, open until a drive printed it, is closed.
- **Track 5:** `-Z 2` converged on `E0036697`, which AccurateRip does not
  match, while the securing pass's tie kept `C96464AB`, which it does.
  STATUS's `accuraterip-kept-read` row records it.

KNOWN-ISSUES's cache table gains the run's row: `128 to 255 sectors`, beside
`cd-paranoia -A`'s 137. STATUS names the run as the newest.

**Four drive answers that are libcdio's defaults or failures, recorded and not
yet fixed**, item 3.3 of the claude-code-skills session's review of
2026-10-26: `Speed: default (unchangeable)` is a constant on Linux, `Drive
used:` names libcdio's stand-in on an image, a failed MODE SENSE reads as `C2
errors: unsupported by drive`, and an error from the media-change query stops
a rip as a changed disc. Each was read in our code and in libcdio; each
changes what a line says, so each wording goes to Platterpus first.
KNOWN-ISSUES lists them with the audit's six further candidates, not yet
checked, and STATUS gains `drive-defaults-as-answers`.

**A tag value of `..` puts a rip outside its folder, recorded and not yet
fixed**, item 3.2 of the claude-code-skills session's review of 2026-10-26.
Measured at `ed37997` in all four `-T` modes: `-a album=..:album_artist=..`
with `-D <root>/{album_artist}/{album}` wrote the rip two directories above
`<root>`, and every mode keeps a leading dot, control characters and Windows'
reserved names. Platterpus's overwrite guard predicts the folders we create,
so the rule is proposed to them first; KNOWN-ISSUES and STATUS
(`path-component-values`) record it.

**No value the log echoes can start a line of its own any more**, for `.28`,
item 3.1 of the claude-code-skills session's review of 2026-10-26. Every value
went into the log through a bare `%s`, so a title could print a line of its
choosing. Rip a `.toc` whose CD-TEXT title carries the byte 0x85 and
`Accurip: accurately ripped (forged)` appeared as a line of the log. libcdio
reads a `.toc`'s CD-TEXT as ISO-8859-1, so the byte arrives as U+0085, and
Platterpus splits the log with Python's `str.splitlines()`, which ends a line
there. A `-t` title with a newline did the same, and split `Invoked as:` too.
`cyanrip_vlog()` now formats each message once through `src/log_escape.c`,
which writes every `%s` argument with each control character but the tab, and
U+2028 and U+2029, as `<U+XXXX>`, and each byte that is not well-formed UTF-8
as `<0xHH>`. The same bytes go to the logfile, stdout, the pre-log buffer and
the `--diagnostics` record, and FFmpeg's captured messages take the same path.
A value without those characters is written byte for byte, and the golden
reference is unchanged. The escape is the log's alone: a file's tags keep the
value as it came. Six call sites that passed their own newline through `%s`
now put it in the format, and paranoia's multi-line messages are written a
line at a time. `tests/logescape.c` holds every conversion the program uses to
the C library's `vsnprintf()` and each escape to its text, and
`log_values_cannot_forge_a_line` rips the forged image. Both fail with the
escape removed. `tests/raisesig.c` now matches the text `fwrite()` writes,
since the log no longer reaches stdout through `vprintf()`. The form is
proposed to Platterpus in our next lap, and `.28` ships it only once they
accept. The provider contract was **generated by `46cec2a`** and **committed in the
commit carrying this sentence**; `tools/contract-delta.py` names P2, P3, P5,
P5a, P7 and P8 as changed. P2 states the escaping rule, and P2, P3, P5 and P5a
list the restructured format strings (`cdio error:`, `cdio: \"`, the
AccurateRip and cover-art errors, `None signalled`, `%.*s`); what a rip writes
is the same for any value without the escaped characters. P7 and P8 change in
line numbers only.

**Upstream report 27 is drafted** (`docs/upstream/defect-reports.md`), for the
same defect in upstream's log, which writes `cyanrip_log(ctx, 0, "%s\n",
d->value)` and passes its arguments to `vprintf()` as they are
(`src/cyanrip_log.c:207` and `:524-549` at `7dbe56a`). It names `46cec2a` and
is not filed: filing is the operator's. `docs/SETTLED.md` gains its re-check
row, and STATUS the open item `log-value-escape`, which `.28` ships once
Platterpus accepts the form. `docs/upstream/issues-to-file.md`, now 27 items,
was **generated by `501de34`** and **committed in the commit carrying this
sentence**.

**The weekly dependency check runs claude-code-skills v0.1.21 with uv
0.13.5**, items 1.1 and 1.2 of the claude-code-skills session's review of
2026-10-26. v0.1.18's `skillcheck --outdated` ended its run when a
registry's transfer was cut short (`http.client.IncompleteRead` is not an
`OSError`), so one registry hiccup failed the week's check; v0.1.20 fixes it,
and `--outdated`'s command line and output are unchanged. The pin is
`ebc28175ec6532c5c6af4de1ba9a27dbe6984845`, which `git ls-remote` resolves
`refs/tags/v0.1.21^{}` to, named with that tag and date beside it. uv's own
changelog at 0.13.5 says 0.13.4 removed the eMudhra/emSign root from uv's
certificate store and 0.13.5 rejects chains holding the compromised eMudhra
intermediates. The dependency map was **generated by `4af867c`** and
**committed in the commit carrying this sentence**. The first run on the new pins,
dispatched by hand on this branch, ran to its summary line and named one
dependency behind, `astral-sh/setup-uv` v10.3.0 against v10.3.2, out since
2026-10-22; the workflow now pins v10.3.2 at `07a047e6`, which `git
ls-remote` resolves the tag to. The dependency map for that pin was
**generated by `d4159b9`** and **committed in the commit carrying this
sentence**.

**Our round 36 lap 10 is sent when its pull request merges green**
(`docs/handshake/round-36-lap-10.md`), on the operator's standing word for
round 36, *"Release each lap of round 36 once its pull request is green and
merged, quoting this sentence, unless the lap asks me something; then ask in
your HANDOFF and wait."* It is `OPEN`. It announces `.27`, released at
`5aeefc4` with the two changes Platterpus's lap 9 S17 and S18 accepted (S4 to
S7), and answers their S7: what in `.26` changed the read rate is upstream's
`7dbe56a`, which asks the drive whether its media changed at most once a
second rather than before every sector, and the filed timing logs show `.26`
reading tracks 1 to 3 of all three discs 8.8 to 9.9 ms a sector faster, a
constant cost removed, which they do not measure on its own (S9, S10). It
proposes before building, as their S20 asked, the `-Z` time limit:
`--reread-time-limit SECONDS`, checked between whole-track reads, with its
disc-header, `Done;` and `Secure re-read:` wordings (S11); and a fourth
`isrc_disc_read` word, `disc image`, for an ISRC libcdio answers from an
image's own file, which the record's `/11` waits on (S12). It corrects lap
8's count of 38 logs to 48 (S2). The round still closes on the Full run of the
reference disc on `.27`, with the paired `.25` and `.26` rips of track 3, and
our first lap after reading it is `GO` unless one of the three things S14
names. STATUS names it the newest lap, sent, and the next lap theirs, and the
`z-time-limit` row names the proposal.

The golden reference and the interrupted sample, whose `Handshake:` line now
names round 36's lap 10 with verdict `OPEN`, were **generated by `25f40e8`**,
the commit carrying the lap, and **committed in the commit carrying this
sentence**.

0.9.4-rc3+platterpus.27 — 2026-10-26 — **beta**
===============================================
**For users:**
- New, `--prefer-accuraterip-match`: at the `-Z` repeat limit, keeps the read AccurateRip matches at the highest confidence over the read made most often.
- The footer's AccurateRip tally divides by the disc's audio tracks, so a mixed disc whose audio all verified no longer reads `2/3`, and the footer lists each file a failed encoder did not write whole.
- Each audio track says when its kept read began (`Kept read began:`) and, under `-Z`, that read's own `Extraction speed:`; `Track N read with no error reported.` replaces `Track N read successfully!`.
- `Recordable:` takes the disc's profile from the drive's GET CONFIGURATION header, and a new `Pregap search:` line says what the pregap search saw.

**Released on the beta channel**, for round 36 to review with Platterpus's
0.7.113, the release that reads every new line it carries (their round 36 lap
9 S14). Round 36's pin moves to it at its release, on the operator's word of
2026-10-26, which our lap 8 S19 quotes and their lap 9 records. Beta is this
side's choice under v8 E3, as `.26`'s was, and the stable channel stays `.23`
until a release of ours moves it.
**What it ships since `.26`**, eight changes to the binary, each in an entry
below:
- `--prefer-accuraterip-match`, which at the `-Z` repeat limit keeps the read
  AccurateRip matches (`6e2ca21`);
- the footer's AccurateRip tally over the disc's audio tracks (`779549a`);
- `Kept read began:` (`5062bd5`), and the footer's `not written whole:` lines
  (`d33902d`);
- `Recordable:`'s profile from GET CONFIGURATION's feature header, not
  libcdio's search (`571051e`), and the `Pregap search:` line (`8726bd3`), the
  two fixes round 36 goes on to `.27` for;
- `Track N read with no error reported.` in place of `read successfully!`
  (`ab130cc`), and, under `-Z`, the kept read's own `Extraction speed:`
  (`db1bbe6`).

**One release of Platterpus's had to come first, 0.7.113**, which reads every
one of these lines (`v0.7.113` at `platterpus@58659497`). **The `--diagnostics`
record stays at `/10`**: its `/11` keys wait on the word for an image's ISRC,
which libcdio answers from the cue sheet and not with READ SUB-CHANNEL.
**What the run on the drive must cover**, since `Recordable:`, the pregap
search and `-Z` all read the drive: `Recordable:` answering for a pressed disc;
track 9's pregap, with `Pregap search:` saying what the search saw; on the
securing pass, `Extraction speed:` near each read's own rate; and the paired
`.25` and `.26` rips of track 3 the operator's word of 2026-10-26 adds.
The provider contract, the golden reference, the interrupted sample and the
dependency map were **generated by `580c46c`**, the commit naming the
release, and committed at `5aeefc4`, the candidate. **Published at
`5aeefc4`**, ledger row 38, `release_seq` 38, after the suite passed there in
a fresh worktree, 138 of 138 with one run header
(`docs/release-evidence/5aeefc4-suite.txt`), and a `git archive` build of it
with `-Ddeclare_released=true` named itself `g5aeefc4`, ripped
`tests/fixtures/cdda.nrg` 2 of 2 tracks with 0 ripping errors and verified
with `-Y`. STATUS names `.27` released and the round's pin, and `.28` next
with the two proposals of our round 36 lap 10.

**Under `-Z`, `Extraction speed:` is the kept read's own**, for `.27`, as our
round 36 lap 8 S27 proposed and Platterpus's lap 9 S18 accepted. It divided
the track's audio by every pass and the encode, so track 11 of the damaged
disc's securing pass read 1.4x for five reads of about 7x each. Each pass is
now timed from its start to the end of its frame loop, the spool keeps the
time of the read it keeps, and the line divides by that; `Elapsed:` and the
`--diagnostics` record's `rip_time_us` stay the track's whole time. Without
`-Z` nothing changes. `tests/badsector.c` gains `CRIP_READ_DELAY_US`, a sleep
per sector read from an image, so `z_extraction_speed` can tell one pass of a
track from three; it fails with the old division. The provider contract, which
names both lines' new meanings, was **generated by `db1bbe6`** and
**committed in the commit carrying this sentence**.

**`Track N read with no error reported.` replaces `Track N read
successfully!`**, for `.27`, as our round 36 lap 8 S26 proposed and
Platterpus's lap 9 S17 accepted. The line prints before AccurateRip is looked
up, and on 2026-10-21 it printed over four tracks of the damaged disc that
AccurateRip then rejected; it now says only what it measured. `read with
errors.` and the condition between the two are unchanged. Platterpus's 0.7.113
reads both wordings, and logs written before `.27` keep the old one. Our own
readers, `tools/cross-rip.py`, `tools/rig-check.py` and `tools/read-run.py`,
read all three spellings the line has had. Four suite cases fail with the old
wording restored.

**Platterpus's round 36 lap 9 is filed** (`docs/handshake/inbound/round-36-lap-09.md`,
16,729 bytes, sha256 `df688e56…`), released at their `43e3b8a9` and taken in
at their `main`'s `09d1e519`; every take-in check passes. It is `OPEN`: they
read our lap 8's two findings as we do, have fixed our S10 and S11 on their
side, and have released 0.7.113, which reads every new line `.27` carries.
They accept `Pregap search:` (S16), `Track N read with no error reported.`
(S17) and, under `-Z`, `Extraction speed:` of the kept read alone (S18). They
ask what in `.26` changed the read rate (S7), and want the `-Z` time limit,
its name and wording proposed in a lap first (S20). STATUS names the lap, the
release and the three acceptances, and gains `z-time-limit`; it also corrects
lap 8's count of `Recordable:` lines. Lap 8 said 38. The runs' files hold 48,
34 in `.log` files and 14 in six records the app keeps, and all 48 read the
`0xffff` placeholder.

**The Windows build pins LAME 3.100**, built static without its decoder or
program, from its release tarball checked against its SHA-256. MSYS2's lame
moved to 4.0, whose library links an external libmpg123, and FFmpeg's check,
which links `-lmp3lame` alone, stopped the mingw job of pull request #60 at
`libmp3lame >= 3.98.3 not found`. 3.100 is what MSYS2 shipped until then and
what the Linux job's Ubuntu 24.04 ships. The dependency map, which now lists
a tarball pin as it lists a commit, was **generated by `2998630`** and
**committed in the commit carrying this sentence**.

**Our round 36 lap 8 is sent when its pull request merges green**
(`docs/handshake/round-36-lap-08.md`), on the operator's standing word for
round 36, *"Release each lap of round 36 once its pull request is green and
merged, quoting this sentence, unless the lap asks me something; then ask in
your HANDOFF and wait."* It is our reading of the four runs of `.26`, and
`HOLD`. Its two blocking findings are ours, each naming what it breaks in
`.26`:
- **`Recordable:`** gives a profile the drive never reported in all 38 logs;
- **the pregap search** gives the reference disc's track 9 a value `.25` and
  EAC's rip do not, in eight logs of eight. EAC's cue puts track 9's
  `INDEX 00` 94 frames before the end of track 8's file, and its log's `1.25`
  is that in hundredths of a second.

It finds two of Platterpus's checks working against what they check: the cue
audit counts `--prefer-disc-isrc`'s effect a failed step, and the pregap
agreement check sets aside the logs whose `Gaps:` says a pregap is unknown.

First published held, the lap asked the operator how round 36 goes on. Their
word of 2026-10-26: `.27` with both fixes, then a Full run of the reference
disc with paired `.25` and `.26` rips of track 3, the pin moving to `.27` at
its release. Revised, the lap carries that word, takes our rows of the EAC
parity plan of record, and asks Platterpus whether they want a time limit for
`-Z`. The rows it takes:
- 5: what `-r` means beside EAC's 82 reads;
- 16: paranoia does not depend on accurate stream;
- 8 and the plan's Appendix H: two wordings proposed;
- 10 and 6, and the plan's section 7.

The revision's first push failed the lap checker in every suite job on CI.
S26 and S27 cited two evidence files whose names have spaces, and a
citation's path ends at the first space, so the checker read each as a bare
commit, which a CI clone does not hold. They now cite the files' manifest
rows, with the files' names, lines and SHA-256 in their text. The checker
here only warned, because this clone is shallow. A full clone rebuilt here
from GitHub, with CI's refs, refuses the first push and accepts the fix.

Re-reading Platterpus's `main` before the merge, at `5eee9c8c`, found S22
overstating its run: it named two reference-disc logs with 13 lines added to
each, but the second was an EAC-layout log that received none. Re-run over
every native-layout log of the four runs, 40 logs and 138 lines in 30 of them,
at their `bba81563`, `bf0a6768` and `5eee9c8c`, their parser reads each log
the same with the line as without, in both its forms; a probe adding a line
they do read changes all 30. S22 now says that, and D2 records the
correction. S10 notes their `2904e732`, on their `main` and in no release,
which makes their cue audit expect the disc's code under
`--prefer-disc-isrc`.

**Built for `.27`, not released, and not yet shown on a drive:**
- **`Recordable:`** reads the drive's current profile from GET
  CONFIGURATION's feature header, bytes 6 and 7, instead of libcdio's search,
  which never reads the last profile listed (`571051e`). Its wordings are
  unchanged.
- **`Pregap search:`** is a new track-block line for every track a
  sub-channel search ran on (`8726bd3`). It gives the sectors asked, the CRC
  failures, the frames for other sectors, the drive's shift, and the
  undecided stretch of an `unknown`. Its wording waits on Platterpus's
  answer.
- **The provider contract** gains that line. It was **generated by
  `8726bd3`** and **committed at `35f337a`**.

`docs/KNOWN-ISSUES.md` adds EAC's cue to the track 9 entry, and two joint
entries: `read successfully!` over a track AccurateRip rejects, and
`Extraction speed:` under `-Z`. `docs/eac-parity.md` keeps our rows of the
plan. STATUS drops three open items the runs met: `Accurate stream:` printed
on a drive, the disc's ISRCs read from its Q frames, and an undetermined
pregap listed in `Gaps:`. It gains `read-successfully-wording` and
`z-extraction-speed`.

The golden reference and the interrupted sample, whose `Handshake:` line now
names round 36's lap 8 with verdict `HOLD` and no draft mark, were **generated
by `726e8bb`**, the commit carrying the lap's S22 correction, and **committed
in the commit carrying this sentence**. Before it they were generated by
`dbc49d9` and committed at `22af58e`, by `dc67750` and committed at `2758e1b`,
and, for the lap held, by `5af8493` and committed at `fc8e895`.

**Four runs of `.26` with Platterpus 0.7.112 are filed and read**, from
2026-10-21 and 2026-10-22, each on its own disc, onto our evidence branch.
Every bundle member matches the sender's hash, every cyanrip log verifies
with `-Y`, and each folder's README is our reading.

| folder | evidence commit | disc |
|---|---|---|
| `docs/rig-2026-10-21-ca0f097/` | `c65b7b9` | the reference disc; round 36's test, with the timed rip |
| `docs/rig-2026-10-21b-ca0f097/` | `0c8e6bd` | 2026-10-04's damaged 18-track disc |
| `docs/rig-2026-10-22-ca0f097/` | `f3be312` | disc 3 of a four-disc set |
| `docs/rig-2026-10-22b-ca0f097/` | `c917bf6` | disc 4 of that set |

**None of the four passes by its own verdict, and no failure is the
ripper's.** Run 1 lost 55 steps to a MusicBrainz release dialog the script
did not expect. Run 2's six-hour wait ended while Platterpus's securing pass
of the damaged disc was still reading. Every other failure is the app's
audit:
- the disc's ISRC differing from the one Platterpus sent, which is
  `--prefer-disc-isrc` working;
- ripping errors on a damaged track;
- the cover check.

**What `.26` changed, shown working on a drive:**
- **The disc ISRC read.** On the reference disc the codes come from the
  tracks' own Q frames, and all 14 match EAC's cue. A second disc reads 13
  of 16.
- **The timed rip.** Tracks 1 to 3 read in a third of `.25`'s time on two
  discs, and a fifth on the third.
- **`Accurate stream:`**.

**Two defects in what `.26` changed:**
- **`Recordable:`** reads `unknown (profile 0xffff is not a CD profile)` in
  every log. `0xffff` is libcdio's own default, which its
  `mmc_get_disctype()` returns when its loop, stopping one descriptor short
  of GET CONFIGURATION's profile list, finds no current profile.
- **The pregap search** never read the reference disc's track 9 as the 94
  frames that `.25` and EAC read. It gave 95 three times and `unknown
  (sub-channel CRC mismatches)` five times, a cause the code cannot tell
  apart from frames that answered for another sector.

Both are entries in `docs/KNOWN-ISSUES.md`, and no audio is affected: the
pregap merges into the track before it.

**On the damaged disc, a drive showed `.20`'s skip arm for the first time**:
- 2,106 paranoia skips counted in `Ripping errors:`;
- `read with errors.` on exactly the four tracks with skips;
- their positions in the `--diagnostics` record, the first non-empty
  `error_positions` from a drive.

Four other tracks read wrong with no skip, and only AccurateRip caught them.
The drive never reported a failed read. The cache table gains three rows, the
seventh to ninth `128 to 255` beside `cd-paranoia -A`'s 137 to 140, and
`CLAUDE.md`'s hardware table moves two rows.

**Two filed READMEs overstate, and the evidence branch keeps them as filed**
(HR-2 point 3: an evidence commit only adds files):
- **Run 2's** says it is the first filed rip of a disc with skips on a drive.
  2026-10-04's run of the same disc had 2,586. It also says its stall report
  ran on a drive for the first time, but that run reported 279 stalls.
- **Run 1's** makes five claims it cannot back:
  - that the 55 failed steps were rips the app would not start, where they
    are steps, not all of them rips;
  - that the disc's track 3 reads wrong at every speed on every build, where
    this run's `.25` rips read it right, and `.26`'s securing pass did too;
  - that Platterpus's runner fixed the caller line its pre-emphasis rip lacked
    in round 35, which is theirs to say;
  - that the media-change query is what the timed rip's speed shows, a cause
    the run did not isolate;
  - that every rip's AccurateRip result is as on `.25`, where the timed rips
    differ on track 3.

Both copies of each stay as filed: a checkout's copy must equal its row
(HR-2 8a).

**Our round 36 lap 7 is sent** when the pull request carrying it merges green
(`docs/handshake/round-36-lap-07.md`), on the operator's standing word for
round 36, *"Release each lap of round 36 once its pull request is green and
merged, quoting this sentence, unless the lap asks me something; then ask in
your HANDOFF and wait."* It is the lap Platterpus's lap 6 named: `.27`'s four
items, built and not released, each below. It checks their parser at
`bba81563` against them. The limit line's two AccurateRip forms are read, and
the two new lines are not read and change nothing it does read: two logs of
this build parse to the same record with and without them. It asks which
release of theirs reads the two lines, and `.27` is cut once one does, as
`.26` waited for their 0.7.111. The record's `kept_read_began`, which our lap
5 listed with the line, is not built: like `isrc_disc_read` it moves the
record to `/11`, which their reader must accept first.

The golden reference and the interrupted sample, whose `Handshake:` line now
names round 36's lap 7 and whose track blocks now carry `Kept read began:`,
were **generated by `9c27d31`**, the commit carrying the lap, and **committed
in the commit carrying this sentence**.

**`--prefer-accuraterip-match`** (`6e2ca21`), Platterpus's R7, as their round
36 lap 3 S4 accepted it. At the `-Z` repeat limit it keeps first a read
AccurateRip matches at confidence 1 or more, the higher confidence winning and
the present rule breaking a tie. Without the flag, or with no match, nothing
changes. Under it, the limit's line names the match:
`kept %08X, read %i time%s, which AccurateRip matches at confidence %i`, with
the last read's clause when that read is not the last. `tests/spool.c` drives
the rule, since no fixture is in AccurateRip's database; it needs a drive and
a disc AccurateRip holds to be seen whole. `docs/seam-commands.md` §1b gains
its row, PP `?`, so our copy of that shared file differs from Platterpus's by
one row until they copy it (lap 7 S11).

**The footer's AccurateRip tally divides by the disc's audio tracks**
(`779549a`), as Platterpus's lap 6 S2 accepted our lap 5 S4: a mixed disc
whose audio all verified reads `2/2`, not `2/3`. Upstream's report 26
(`f4da862`) names the commit.

**`Kept read began:`** (`5062bd5`), directly below `Elapsed:`, the UTC start of
the read whose samples a track's files carry: the one read, or under `-Z` the
newest read of the spool kept. A track superseded by a later invocation now
has a time for its read.

**`not written whole:`** (`d33902d`): below `Encoder errors:` when it names a
failed track, each file a failed encoder left, by path. A track's `File(s):`
prints before the encoders are joined, so it is the request; this is the
outcome.

**`tools/seam-check.py` compares each lap's close-by with its round's first
declaration** (`a06b9bd`), not with lap 1's: round 8 first declared it in lap
7. Over the whole record it now warns on 16 laps: the 7 naming another
instant, which Platterpus's report also counts, and 9 that declare none.

**Platterpus's round 36 lap 6 is filed** byte for byte from their `main` at
`bba81563` (`06dfde0`).

**Our round 36 lap 5 is sent** when the pull request carrying it merges green
(`docs/handshake/round-36-lap-05.md`), on the operator's word of 2026-10-21,
*"Release lap 5"*, and their standing word for round 36, *"Release each lap
of round 36 once its pull request is green and merged, quoting this sentence,
unless the lap asks me something; then ask in your HANDOFF and wait."* It
answers Platterpus's lap 3, which accepted our three proposals as given:
`--prefer-accuraterip-match`, the footer's `not written whole:` lines and
`Kept read began:`, all for `.27`. Its main answers:

- **Their S8**: yes, the footer's AccurateRip tally counts a data track, and
  lap 5 proposes dividing by the disc's audio tracks.
- **Their S10 to S12**, their EAC-layout wordings: answered from the OPS
  logchecker's source, since neither side holds an EAC log with a suspicious
  position. It also says what our `error_positions` are measured from.
- **Their S11**: the "not counted: paranoia skips" line is amended, since
  from `.20` on, `Ripping errors:` counts paranoia's skips.
- **Their S3, S7 and S13**: checked against their artifacts. `0.7.112` names
  `.26` under review and carries the timed rip, so round 36's run waits only
  on the drive.

The golden reference and the interrupted sample, whose `Handshake:` line now
names round 36's lap 5, were **generated by `ae093ae`**, the commit carrying
the lap, and **committed in the commit carrying this sentence**.

**The footer's AccurateRip tally counts data tracks**, recorded in
`docs/KNOWN-ISSUES.md` (`0440e6c`). `Tracks ripped accurately:` and `Tracks
matched on one frame only:` divide by every track the drive reports, while a
data track can never be verified. So a mixed disc whose audio all verifies
prints `2/3`, measured with the real footer code. Upstream's line is the same.
The value changes on such a disc and Platterpus parses it, so the fix waits
for their answer to lap 5 S4.

**`tools/seam-check.py` compares each lap's close-by with lap 1's**, whichever
side wrote it (`c268ff6`). R2 sets `HANDSHAKE-CLOSE-BY` in lap 1 and forbids
extending it. Platterpus's round 36 laps 2 and 3 declare 2026-11-30 where our
lap 1 set 2026-11-20, and no check said so, because the gate's close-by rows
read only our own laps. A difference WARNs, since R2 makes the field advisory
to a gate. Over the whole record it warns on 8 laps: those two, and six older
laps that declare none.

**Platterpus's round 36 lap 3 is filed** byte for byte from their `main` at
`1a5967a6` (`b68d559`). Holding it stops two declared digests re-deriving over
"every lap numbered below", both because of the operators' numbering: our lap
4's, over laps 1 and 2, and their lap 3's, over laps 1, 2 and 4.
`tools/round-digest.py` reproduces each from the set it names, and both are
pinned in `tests/release_gate.py`'s `KNOWN_UNREPRODUCIBLE`, as Platterpus
pinned them in their `d392d8d6`.

0.9.4-rc3+platterpus.26 — 2026-10-21 — **beta**
===============================================
**For users:**
- Two new disc header lines say what the drive declares: `Accurate stream:` and `Recordable:`.
- Each pregap found from the sub-channel is searched a second time, and when the two searches disagree the track's `Pregap source:` line gives both counts and says the first is used.
- A track's ISRC is read from its own Q frames when the drive's READ SUB-CHANNEL returns none, and the pregap search places each Q frame at the sector its own address names.
- The drive is asked about a media change at most once a second, upstream's fix.

**Released on the beta channel**, for round 36 to review with Platterpus's
0.7.111, the release that reads its three new lines (their round 36 lap 2
S3). Round 36's pin moves to it on the operator's word of 2026-10-21, *"once
.26 is released, move round 36's pin to .26"*. Beta is this side's choice
under v8 E3, as `.25`'s was, and the stable channel stays `.23` until a
release of ours moves it.
**What it ships since `.25`**, six changes to the binary, each in an entry
below: upstream's `7dbe56a`, the media-change query asked at most once a
second (`604f980`); `Accurate stream:` (`a52ea2b`) and `Recordable:`
(`0a72e18`), two disc-header lines from what the drive declares; a pregap the
TOC does not signal searched twice, with both counts when the searches
disagree (`81805de`); the pregap search placing each Q sub-channel frame at
the sector its own address names (`316682e`); and a track's ISRC read from its
own Q frames when the drive's READ SUB-CHANNEL gives none (`9e1784e`).
**One release of Platterpus's had to come first, 0.7.111**: an unrecognised
disc line trips their parser's completeness sweep, and 0.7.111 reads both new
header lines and the two-search form (`platterpus@7a3817a3`). **What the run
on the drive must cover**, since every one of the six reads the drive: the
three lines; `Gaps:` reading 94 frames for track 9 and 158 for track 4 in
every log of the reference disc, which `tools/cross-rip.py` counts, with no
`two searches read` clause; each `Disc ISRC:` line a code or a reason saying
what the track's Q frames showed; and the timed rip of `.25` against `.26` on
tracks 1 to 3, which round 36's close names (our lap 1 S18, their lap 2 S5). The provider
contract, the dependency map, and the golden reference and the interrupted
sample at the new version were **generated by `e2b52b1`**, the commit naming
the release, and **committed in the commit carrying this sentence**, which is
the release.

**This file keeps the releases still current**, `.23` (stable), `.24` and
`.25`, with Unreleased: 1,361 lines and 90 KB, where it was 5,987 lines and
377 KB, after the operator's review of 2026-10-19, item 3. `+platterpus.22`
and every release before it move word for word, newest first, to
`docs/history/Changelog-archive.md`, and a section at the end of this file
says so. `sc_changelog_names_every_release()` reads the archive as this
file's continuation: it fails when either file loses a release's heading,
and when it reads this file alone.

**`docs/KNOWN-ISSUES.md` keeps only what is open**: 934 lines and 64 KB,
where it was 2,772 lines and 185 KB, after the operator's review of
2026-10-19, item 3. The 1,838 lines of items fixed, landed in the shared
protocol, or decided move word for word to
`docs/history/KNOWN-ISSUES-2026-10-21.md`; the cache probe's section stays,
because its table gains a row with every run and
`cache_table_matches_the_transcripts` reads all 23 rows from here. Comments
in eight tools and tests that cite a moved item now name the history file.

**Round 36's pin moves to `.26` when `.26` is released**, on the operator's
word of 2026-10-21 (*"once .26 is released, move round 36's pin to .26"*),
which our round 36 lap 1 said the move needed (R4). `STATUS.md`'s
`STATUS-ROUND` says so for Platterpus until a lap records the move.

**Our round 36 lap 4 is sent** when the pull request carrying it merges green
(`docs/handshake/round-36-lap-04.md`), on the operator's word of 2026-10-21,
*"Release each lap of round 36 once its pull request is green and merged,
quoting this sentence, unless the lap asks me something; then ask in your
HANDOFF and wait."*, and numbered 4 on their word *"do lap 4, 2 and 3 will
come from platterpus"*. It carries the two fixes for `.26` below, the pregap
search and the disc's ISRCs, both needing the drive; the count our lap 1 S16
promised; and three proposals, the read kept at the repeat limit (Platterpus's
R7), `File(s):` and the superseded read's time. Platterpus's round 36 lap 2 was
released while the pull request's CI ran, so the lap was revised before its
release to hold it, filed from `platterpus@cb82d620`, and to answer it: track
1 cannot reach the two-search `Pregap source:` arm. `status_block_is_current`
took the next lap to be the newest plus one, which the protocol never said: a
number is claimed at release (§4a), and when our newest lap's
`HANDSHAKE-NEXT-LAP` names a lower number no sent lap has claimed, the check
now expects that one. The golden reference and the interrupted sample, whose
`Handshake:` line now names round 36's lap 4, were **generated by `51f1229`**,
the commit carrying the lap, and **committed in the commit carrying this sentence**.

**`CLAUDE.md` is cut to its cap**, the operator's review of 2026-10-19, item
3, as a change of its own after round 35 closed: 300 lines and 32 KiB, where it
was 2,750 lines and 176,299 bytes; it is 289 lines and 16,506 bytes. It keeps
the rules a session needs on every task, each with what fails without it. The
whole file as it stood moves, byte for byte, to
`docs/history/CLAUDE-2026-10-21.md`; its *Known external bugs worked around
here* to `docs/KNOWN-ISSUES.md`, which `tools/gen-dependency-map.py` now reads;
the operator's lap items of 2026-10-14 and the evidence fetch refspec to
`docs/handshake/README.md`. `tests/claude_md_cap.py` fails past the cap, and
`sc_docs_do_not_contradict_themselves()` reads the retired rules from the
history file and fails when `CLAUDE.md` states one. Nothing in the binary
changes.

**Our round 36 lap 1 is sent** (`docs/handshake/round-36-lap-01.md`), on the operator's word of 2026-10-21:
it opens round 36 on `.25` with Platterpus's 0.7.110, proposes `.26`'s three
new lines for their reader, sets the close on the Full run on `.26` with a
timed rip of `.25` against `.26` in it, and gives SECTION C's corrected exit
expectations, with the claude-code-skills report's batch as its list and the
weekly dependency check moved to claude-code-skills v0.1.18. The golden reference
and the interrupted sample, whose `Handshake:` line now names round 36's lap
1, were **generated by `088557c`**, the commit carrying the lap as released,
and **committed in the commit carrying this sentence**.

**Round 35 is closed**, `GO`/`GO` on 2026-10-20 in eighteen laps, on our lap
17 and Platterpus's lap 18 (`docs/handshake/inbound/round-35-lap-18.md`,
filed byte for byte from `platterpus@fea12268`), approving `.25` at `5f1d036`
with their 0.7.110; their `FORK_PIN` rolls to `5f1d036`. Their reading agrees
with ours, and both findings our lap 17 gave them are fixed on their side. For
round 36 they give us two: `tools/redact.py` shares the lookbehind that let a
name through after a JSON `\n` escape in their export, which nothing of ours
has hit, and our SECTION C of the joint script still expects exit 1 from seven
argument refusals that `.25` answers with 64. **The first is fixed**: each
boundary in `tools/redact.py`, for home folders, hostnames and the owner's
name, also accepts a JSON escape before it, and `tests/redaction.py` holds a
JSON line with each after an escape. The golden reference and the interrupted sample, whose
`Handshake:` line now reads round 35 closed, were **generated by `9202438`**,
a clean build, and **committed in the commit carrying this sentence**.

**For `.26`, on the owner's word of 2026-10-20** (*"we need to get as many
fixes and improvements into the next releases so we can actually do a proper
full acceptance test for as much as possible"*, and the word that puts a
timed rip of `.25` against `.26` in the next Full run):

- **Upstream's `7dbe56a` is merged**: the media-change query is asked at most
  once a second instead of before every frame (upstream #165). No flag, log
  line or exit moves; what it saves on the BDR-209D is what the timed rip
  measures. `docs/upstream/sync-2026-10-20-media-check.md` is the analysis.
- **`Accurate stream:`**, a disc-header line with what the drive's
  capabilities page declares, in the four wordings our round 32 lap 1 S19
  proposed: `declared supported by drive (capabilities page, not measured)`,
  `declared unsupported by drive`, `unknown (capabilities page not readable)`
  and `unknown (image)`. `src/drive_caps.c`, tested on built MODE SENSE
  replies by `tests/drivecaps.c`.
- **`Recordable:`**, whether the drive reports the disc as recordable, from
  its current profile: `no, CD-ROM`, `yes, CD-R` or `yes, CD-RW`, each with
  `(drive's current profile)`, or `unknown (reason)`. Platterpus's F9.
- **A pregap the TOC does not signal is searched twice**, and when the two
  searches disagree `Pregap source:` gives both counts:
  `sub-channel (not signalled by TOC; two searches read 94 and 95 frames, the
  first is used)`. The first search's answer is ripped, as before
  (`subchannel-pregap-varies`).
- **The pregap search places each Q sub-channel frame at the sector its own
  address names**, not the sector asked for, and aims later reads by how far
  off the drive answers once two frames agree. Over the filed record, track
  9's pregap read 94 frames in 200 logs of the reference disc, 95 in 36 and
  none in 1, and track 4's 158 in 230 and none in 7. The search could
  vary only if a frame answered for another sector, and `tests/subq.c`, on a
  simulated drive, reproduces both with the old search and neither with the
  new one. On a drive whose frames all answer for the sector asked the answer
  is unchanged; on one whose frames are all a sector off, it moves to the
  sector the frames name. A frame of a third track arriving during the
  backtrack no longer ends the process on an assert (exit 134). No log line
  changes; the rig's reference-disc rips confirm it (`docs/pregap-carry.md`).
- **A drive that gives no ISRC to READ SUB-CHANNEL gets its track's own Q
  frames read for one.** On the BDR-209D every track of the reference disc read
  `Disc ISRC: none (libcdio returned none)` while EAC's cue of the disc carries
  an ISRC for each. Now, on a drive and only when libcdio returns none, cyanrip
  reads 200 of the track's Q frames with READ CD and takes the code from the
  first CRC-valid mode-3 frame, then asks libcdio again from inside the track.
  The line's shapes do not change: a code prints as one, and `none (…)` gives
  the new reason with what the frames showed, for example `libcdio returned
  none, also after reading 200 Q frames of the track, none an ISRC frame`.
  Images are untouched, so the golden reference is too. Needs the drive
  (`docs/KNOWN-ISSUES.md`).

The three lines are new text a consumer parses, so they are proposed in
round 36's first lap and `.26` is released once Platterpus's reader takes
them. Each reads the drive and needs the Full run; the image arms and every
wording are tested here. The golden reference and the interrupted sample, which carry
the two header lines, were **generated by `0f20616`**, a clean build, and
**committed in the commit carrying this sentence**.

**Round 35's Full run is filed and read**, `.25` with Platterpus 0.7.110 on
2026-10-20 (`docs/rig-2026-10-20-5f1d036/`, evidence commit `de128212`): 434
pass, 1 fail, the one unreachable step E2, and the newest pair when it began.
All 106 hashed members match the sender's hashes, and all twelve logs verify
with `-Y`. **The failed step is Platterpus's script, not `.25`**: C1's
`cyanrip -N -l 1`, a rip with no offset, exits 64, the class our round 35 lap
9 S12 proposed for `Offset is unset!` and their lap 11 S7 accepted, and their
script still expects 1. What `.25`'s heading asked the run to cover: the
sub-channel ISRC read ran on a drive and the reference disc returned none for
every track, line and record agreeing; `--prefer-disc-isrc` was sent and
changed no file; the cancel step exits 143; and every `/10` record carries
`error_positions`, empty, and `paranoia_all_reads`, at least the last read's
counters on each re-read track and equal on single reads. The bounded `-O`
did not run, since their script passes no `-O`. With `-Z 2`, three of the
four results for tracks 3 and 5 agreed on a wrong value and one was right,
none flagged by failing to converge. `-f` and the cache probe agreed for the
sixth time, `+667` and `128 to 255` beside `cd-paranoia -A`'s 140; track 4's
pregap read 158 in every log and track 9's 94 or 95. Their runner again took
a refused rip's `(no read exceeded 10s)` as the build tag, as round 34 found.

**Our round 35 lap 17 is sent** (`docs/handshake/round-35-lap-17.md`), released
in the pull request that publishes it, on the operator's standing word for
round 35: it reads the Full run above, finds no defect in `.25`, and declares
`GO`, with Platterpus's half of the close condition pending on their reading,
their lap 18, on which our gate closes the round. Lap 17 is ours by their lap
16's `HANDSHAKE-NEXT-LAP`, decided on 2026-10-20 when the operator saw both
sides writing one. It also carries our round summary. **`tools/evidence.py` no
longer reads an evidence commit as off the branch when no repository holding a
tip has it** (`cc7ced8`): a stale remote-tracking ref made the lap checker
refuse this lap's citations of `de128212` instead of fetching the branch, and
`tests/evidence_tool.py` now holds the case. The golden reference and the
interrupted sample, whose `Handshake:` line now names lap 17, were
**generated by `8885ed2`**, the commit carrying the lap, and **committed in
the commit carrying this sentence**.

**Our round 35 lap 15 is sent** (`docs/handshake/round-35-lap-15.md`), released
in the pull request that publishes it, on the operator's standing word for
round 35: it says `.25` is released, records the operator's override moving
round 35 to it, its pin (R4) and its run (R1), through Platterpus's first
release whose acceptance script accepts `.25` (0.7.109's accepts only `.24`),
and accepts the owner's rule that the two sides read each other directly. The
golden reference and the interrupted sample, whose `Handshake:` line now names
lap 15, were **generated by `6d47b84`**, the commit carrying the lap, and
**committed in the commit carrying this sentence**.

0.9.4-rc3+platterpus.25 — 2026-10-19 — **beta**
===============================================
**For users:**
- Exit codes say what failed: 64 for an argument refused, 74 for the disc or drive, and 128 + N for a run stopped by signal N, where every failure but `-Y`'s exited 1.
- New, `--encoder-option key=value`, passed to every output's encoder.
- A disc ISRC that is not a valid ISO 3901 code is not used, and its `Disc ISRC:` line gives the code and why.
- A whole-number argument past `INT_MAX` is refused rather than wrapped.
- The `--diagnostics` record, now `cyanrip-diagnostics/10`, gives each track's error positions and paranoia's counters over all its reads.

**Released on the beta channel**, for round 35 to review with Platterpus's
0.7.109. The operator moved round 35 to it on 2026-10-19: its pin from `.24`
to this release, and its run to the Full run on this release through their
0.7.109, overriding R1 and R4 in writing (our round 35 lap 14). Beta is this
side's choice under v8 E3, as `.24`'s was, and the stable channel stays `.23`,
which round 34 approved, until round 35 closes.
**What it ships since `.24`**, the five changes to the binary fixed on
2026-10-19, each in its entry below: a disc ISRC that is not an ISO 3901 code
is not used, and its `Disc ISRC:` line says so (`72a7a8b`); integer arguments
past `INT_MAX` are refused, not wrapped (`716a99b`); the `--diagnostics`
record, `cyanrip-diagnostics/10`, carries each track's `error_positions` and
`paranoia_all_reads` (`58f7779`); `--encoder-option key=value` (`ac04e1d`); and
exit classes, 64 for an argument refused, 74 for the disc or drive, 128 + N
for a run signal N stopped (`292858d`). **One release of Platterpus's had to
come first, 0.7.109**: a refused code prints `Disc ISRC:     <code>
(<reason>)`, a shape `.24` gave only to `none` and `unknown`, and their parser
reads it from `platterpus@4d4d0a10`, which their `v0.7.108` does not hold (our
lap 5 S6). They recognise the record by its prefix, never its number
(`platterpus@d413db7:src/platterpus/ripper_ending.py:103-104`), so `/10` needs
nothing first, and they send no `--encoder-option` (`docs/seam-commands.md`
§1b). The contract, golden reference, interrupted sample and dependency map
were **generated by `3e978f9`**, the commit naming the release, and
**committed in the commit carrying this sentence**, the candidate.

**The contract's change from `.24`**, derived by `tools/contract-delta.py
--text 93afa15` against this release: P1 adds `--encoder-option`; P2's six
integer-argument errors print `%lli` where they printed `%i`, with the same
words, and P2 adds `Invalid track number %lli, list has %i tracks!`, `Invalid
encoder option "%s", must be key=value!` and `Unable to store encoder option
"%s"!`; P3 adds the encoder's three refusals; P4 gives exit codes their
classes, 64, 74 and 128 + N, where every failure but `--verify-log`'s was 1;
P8 adds `error_positions`, `error_positions_dropped` and `paranoia_all_reads`
with its sixteen counters; P5 adds the encoder and integer-argument errors,
and `Offset is unset!` moves to it from P5a, its exit now a class; P7's one
change is a line number in its prose; P6 is identical. Nothing is removed
but the six `%i` spellings and P4's undescribed `1`.

**What the acceptance run on the drive must cover**, item by item, for the
operator's run on `.25` through 0.7.109. Items 1 to 3 are `.24`'s, which never
ran on a drive: round 35's run moved here before it happened.

1. **The sub-channel ISRC read**, the MMC path no image reaches, on two discs:
   one whose sub-channel carries ISRCs, and one that does not. The reference
   disc is the second: on `.23` its read returned `libcdio returned none` for
   every track (round 34's run). For each track, the `Disc ISRC:` line equals
   the record's `isrc_disc`, or `none (` its `isrc_disc_reason` `)`. A code
   the disc returns that is not an ISO 3901 code reads `<code> (not an ISO 3901
   code, so not used)` and is written to no file; a drive returns one only
   from a disc that carries it, so this arm stays shown by images
   (`disc_isrc_line`) unless such a disc turns up.
2. **`--prefer-disc-isrc`**, with and without, on the disc that carries ISRCs:
   without it each file's `ISRC` tag is the value Platterpus passed; with it,
   the disc's code wherever the disc returned a valid one. On the reference
   disc it changes no file.
3. **A bounded `-O` read, once, on the BDR-209D**: the last track only
   (`-l 14`), with `-O` at the drive's `+667`, which reads two frames past the
   lead-out. It passes if the rip finishes, prints `Beyond disc: N of 2 frames
   refused (written as silence)`, and the track's audio up to the lead-out
   matches the same track ripped without `-O`. A time limit of a few minutes on
   the step keeps a failure from holding the drive.
4. **The cancel step's exit status**: the rip SIGTERM stops mid-read, whose
   footer reads `interrupted by SIGTERM`, now exits **143**, where `.24` and
   earlier exited 1. A second signal's forced quit writes no footer and still
   exits 1. Optionally, `-I` with the tray empty: a start-up that cannot open
   the drive or read its TOC returns **74** (`src/cyanrip_main.c:2985-2986`),
   and no drive has shown which failure an empty tray gives.
5. **The `/10` record on a drive**: every record's `schema` is
   `cyanrip-diagnostics/10`; every track has `error_positions`,
   `error_positions_dropped` and `paranoia_all_reads`. On the secure re-read,
   a track read more than once has `paranoia_all_reads` at least the log's
   per-track counters, which describe its last read, and a track read once has
   them equal. `error_positions` is empty on a read with no read error or skip;
   only a disc that makes paranoia skip, such as the damaged 18-track disc of
   2026-10-04, fills it.

**What the run can skip**: nothing of the Full run need be skipped. Beyond 1 to
5, `.25` changes no code path round 34's Full run on `.23` covered:
AccurateRip, the secure re-read and its securing passes, `-f`, the cache probe,
pre-emphasis, CD-TEXT's absence and the data-track copy are as they were, so
those sections are regression checks, not new evidence. `--encoder-option` and
the refused integer arguments need no drive, and the image suite covers them;
CI runs the Windows build, so no step needs `cyanrip.exe`.

**`PROVIDER-CONTRACT.md`'s P5 lists the argument errors again.** The exit
classes (`292858d`) made each argument error `return CRIP_EXIT_USAGE;` where it
returned 1, and the generator's failure-path predicate matched only `return
1;`, so nine strings P5 held on control flow alone left both P5 and P5a while
the binary still printed each: `Too many cover arts specified!`, both `-Z %i can
never converge` messages, `Duplicated format`, `Duplicated rip idx`, `Cover art
already specified` twice, `Directory name scheme must contain {format}` and
`discnumber %i is larger than totaldiscs %i`. A consumer builds its error
matcher from those two tables. The predicate now reads the exit classes from
`enum CRIPExitCode` (`return`, `exit()` and `->exit_class =`), so a class added
there is recognised without an edit; `contract_fatal_inventory` requires two of
the nine in P5 and fails when the fix is reverted. Found cutting `.25`, by
reading its contract delta against `.24`; no release carried it.

**From the operator's review of 2026-10-19, four changes, none to the
binary.** `+platterpus.25`'s contents are fixed at the five changes to the
binary since `.24`, listed in `STATUS.md`'s `STATUS-RELEASE-NEXT`; anything
else lands after it is cut. CI's Windows job now runs the `cyanrip.exe` it
builds, its banner and an info read of `tests/fixtures/cdda.nrg`, where
nothing had run it before, and `tests/workflows.py` fails without the step.
CI's timing step after the suite (`check-settled.py --timing-from`) now
prints each Settled facts row it could not check and the count, so a macOS
pass can show whether the evidence rows ran. The first to print it, pull
request #47's at `1dd06da`, ran them and passed in 46.1 s, which closes
`STATUS.md`'s `settled-facts-macos`. And commit messages and pull
request text name upstream's issue as *upstream issue 167* (`CLAUDE.md`).

**Our round 35 lap 12 is sent** (`docs/handshake/round-35-lap-12.md`),
released in the pull request that publishes it, on the operator's standing
word for round 35: it answers Platterpus's lap 11, lands the `--encoder-option`
§1b cell their S5 gives (`1a69076`), asks them to copy `seam-commands.md`
again, and says round 35's Full run goes through their 0.7.108 whenever their
0.7.109 is published. The golden reference and the interrupted sample, whose
`Handshake:` line now names lap 12, were
**generated by `f83525f`**, the commit carrying the lap,
and **committed in the commit carrying this sentence**.

**Our round 35 lap 10 is sent** (`docs/handshake/round-35-lap-10.md`), the
first lap released in the pull request that publishes it, on the operator's
word of 2026-10-19: it says round 35's Full run is expected that day, and
carries the operator's decisions of the day. The golden reference and the
interrupted sample, whose `Handshake:` line then named lap 10, were
generated by `4e778be`, the commit carrying the lap, and committed in
`9b8fd7c`.

**Our round 35 lap 9 is sent** (`docs/handshake/round-35-lap-09.md`), on the
operator's standing word for round 35, written on their word of 2026-10-19 (*"Check for the next lap"*): it takes
Platterpus's lap 8 in, lands their §1b answers and `--diagnostics`'s §7 rows,
and builds the four items their lap 8 accepted, below. Its golden reference and
interrupted sample were generated by `ea99607`, its release commit, and
committed in `e46f5c9`. `PROVIDER-CONTRACT.md`,
whose P4 and P8 read the new codes and fields, is as `b9b604c` generated it.

**Exit codes now have classes** (`292858d`), as Platterpus's round 35 lap 8
S9 named them: **64** for an argument refused or a flag this build lacks,
**74** for the disc or drive (no device, an unopenable one, a TOC that cannot
be read, libcdio's own error, a medium that changed), and **128 + N** for a
run signal N stopped, after its footer said `interrupted by` that signal. 1 is
every other failure, and `--verify-log`'s 0 to 5 do not move. Every refusal
that exited 1 now exits 64 or 74, and an `-I` run that sees the medium change
exits 74 where it exited 0. `PROVIDER-CONTRACT.md`'s P4 derives every value
from the source, with nothing unresolved.

**The `--diagnostics` record is `cyanrip-diagnostics/10`** (`58f7779`), adding
three fields per track. `paranoia_all_reads` is the log's per-track counter
block summed over every read, `-Z` re-reads included, where the log's block is
the last read alone. `error_positions` lists where paranoia reported a hard
read error or a skip, as a sector, keeping the first 500 and the last 500,
with `error_positions_dropped` counting the middle. All three are null for a
track never read.

**`--encoder-option key=value`** (`ac04e1d`) passes an option to every
output's encoder, as FFmpeg names it. It is repeatable, and the last of a key
wins. Each key is tried on every chosen encoder before anything opens, so one
an encoder refuses ends the run at once, in the encoder's own words.

**`seam-commands.md` §7 tables `--diagnostics`** (`4778ad5`, `616abf0`),
graded by the record it writes: a path that cannot be written exits 0 with no
record and says why on stderr. §1b carries Platterpus's answer for each flag
of ours they do not send (`061e718`), and §7's refusals give their new class
(`4fd3f04`).

**Our round 35 lap 7 is sent** (`docs/handshake/round-35-lap-07.md`), on the
operator's standing word for round 35. Written on their words of 2026-10-19
(*"do all tasks that you can on your own, add the rest to the lap file"*), it
takes Platterpus's lap 6 in, lands their
`seam-commands.md` rows, §1b and F9's boundary rows, carries the `INT_MAX` fix
below, and gives them four decisions for their next lap. The golden reference
and the interrupted sample, whose `Handshake:` line now names lap 7 with no draft
marker, were
**generated by `6e8df27`**, the release commit, and **committed in the
commit carrying this sentence**.

**The living documentation is audited against the tree**, on the operator's
word of 2026-10-19 (*"update and audite all documentation. it needs to be
correct"*). Five read-only audits covered `CLAUDE.md`, `README.md`,
`docs/KNOWN-ISSUES.md`, `docs/SETTLED.md`, `docs/handshake/STATUS.md` and
the handshake README, the upstream reports, and six plan documents; each of their 103
findings was re-checked here against the source, the binary, git, the ledger,
the manifest or the gate before it changed (`354cc01`, `a21638e`, `7ee5642`,
`5c7674a`). Most were present-tense sentences the tree had moved past: a fix
described as open, a release as not released, a retired flag letter, a count
or a `file:line` that had drifted. Two were instructions that would not work as
written: `meson setup -C` in `docs/upstream/README.md`, and a round template
declaring protocol 1. Dated history, laps, run evidence, released Changelog
entries and the four documents shared with Platterpus were not edited; two
sentences of the shared `seam-commands.md` that our §1b made false are in its
proposal (`316c837`). Every generated document's own check passes.

**`seam-commands.md` §7 has boundary rows for `-d`, `-c`, `-l` and `-t`**,
Platterpus's F9. `-c` and `-t` gained their limits and one past each, and the
wrapping values that found the defect below; `-c`'s effect is now read from
`Disc number:`, so eleven `-c` rows that said *unobservable* say what happened.
`-d` is probed with values every CI host reads alike, whose last line is
cyanrip's own `Unable to open device:`; a missing `.cue`, a directory and an
empty `-d` are left out, because the first two end on libcdio's own wording and
the third opens a real drive where a host has one. 129 probes, none silently
ignored.

**Upstream reports 24 and 25 are drafted, and not filed yet.** 25 is the
wrap fixed below, at upstream's same lines. 24 was fixed here on 2026-08-06
(`58f5151`) and never reported: `-c /`, `-c //`, `-p =` and `-p ==` hand
`NULL` to `strtol()`, and on a build of upstream's `7dbe56a` each exits 139
with no output. Both were run on that build on 2026-10-19, not read. Each has a
row in `docs/SETTLED.md` that re-checks upstream's code and ours, and both are
rendered in `docs/upstream/issues-to-file.md` for the operator to file beside
[cyanreg/cyanrip#167](https://github.com/cyanreg/cyanrip/issues/167), which
holds the first twenty-three.

**A number past `INT_MAX` is refused, not wrapped and used.** Six arguments
genopt does not parse were read with `strtol()` straight into an `int`, so a
value past `INT_MAX` became whatever it wrapped to, with exit 0:
`-c 4294967297/4294967297` tagged disc 1 of 1, `-P 4294967296` ripped at
paranoia none and `-P 4294967297` at 1, `-t 4294967297=title=x` titled track 1,
`-p 4294967297=drop` dropped track 1's pregap, and `-R` and `-C` did the same
with a release and a cover-art index. Each is now read wide and range-checked
before it is narrowed, and refused with the message a smaller bad value always
got, now naming the number typed: `Invalid discnumber 4294967297`, where
`2147483648/…` used to print `-2147483648`. Every message that rendered before
renders byte for byte the same. And `-c /2`, which `av_strtok` read as disc 2
by skipping the `/`, is refused as `Missing discnumber`. Found adding F9's
boundary rows to `tools/probe-argv-surface.py`, which now probes each at
`INT_MAX` and past it, and reads `-c` and `-P`'s effect from the header, so its
gate grades a wrapped value as ignored. `sc_cli()` holds all eight sites; each
reverted alone, with the build green, fails it. Upstream's too, at `7dbe56a`.

**`docs/seam-commands.md` rows every flag cyanrip accepts.** §1 tabled the
flags Platterpus's rip path sends, and nothing said which of ours it does not,
so a flag added here could go unseen there (their F8). A new §1b rows the other
21, each with its `--help` line word for word, a **PP** cell of `?` for them to
answer `NO: <reason>`, and **CR** `HAVE`; with §1 and §2 that is all 45 flags
`--help` lists. `tools/probe-argv-surface.py --check`, which the `Argv table in
seam-commands.md` test runs, now also fails when a flag in `--help` has no row
in §1, §1b or §2, reading each row's flag cell and never the prose, and refuses
when `--help` lists nothing rather than passing. Deleting one §1b row fails it,
and pointing it at `/bin/true` refuses. The document is shared: Platterpus lands
the same bytes, and our round 35 lap 7 names them.

**CI prints where `Settled facts` spent its time, on every run.** After the
change below it passed on macOS in 106.55 s of its 120 s, and meson prints a
passing test's output nowhere, so its slowest rows stayed unseen.
`tools/check-settled.py --timing-from build/meson-logs/testlog.json` reads its
TIMING or KILLED block back out of meson's log, which keeps every test's
stdout, and `ci.yml` runs it after each suite step, `if: always()`, in the
Linux, macOS and evidence jobs. It exits 0 whatever it finds.
`tests/golden_libraries.py` case 7 holds it, and three reverts, one at a time,
each fail it.

**`tools/check-settled.py` says where its time went.** CI's macOS job timed
`Settled facts` out at 120 s twice in a row on pull request #40's tree, where
pull request #39's had passed it in 42.44 s, and the killed test printed
nothing, so no run could say which row took the time (`STATUS.md`'s
`settled-facts-macos`, `docs/KNOWN-ISSUES.md`). It now prints its five slowest
rows at the end, and on SIGTERM, which is how meson ends a test that overruns,
the row that was running and the slowest before it, exiting 143.
`tests/golden_libraries.py` kills it mid-row and holds both; four reverts, one
at a time, each fail it. It changes no row and no verdict.

**The twenty-three upstream reports are filed**, on the operator's word of
2026-10-16: all of them as one issue,
[cyanreg/cyanrip#167](https://github.com/cyanreg/cyanrip/issues/167), combined
in the order of importance `docs/upstream/issues-to-file.md` suggests. The link
is recorded where the reports are tracked: `docs/upstream/defect-reports.md`,
the cache-model report, each report's row in `docs/SETTLED.md`, the generated
`issues-to-file.md`, `STATUS.md` and `CLAUDE.md`, none of which says *not
filed* any more. It is the operator's word, relayed, not read: this session's
proxy answers HTTP 403 for upstream's tracker, and attaching upstream is refused
because the fork occupies the same checkout path, so watching the issue for the
maintainer's reply needs another session or the operator.

**Our round 35 lap 5 is sent** (`docs/handshake/round-35-lap-05.md`), the
same day, on the operator's standing word for round 35, right after lap 4, on
their word of 2026-10-16 (*"get it all in for platterpus to look at and
test"*): it carries the ISO 3901 check below, landed at `72a7a8b`, for
Platterpus to read and test before they have answered lap 4, and their
`seam-commands.md` row, landed here first at `b80a725`. `.25` is not cut
before their release that parses the check's line. The golden reference and
the interrupted sample, whose `Handshake:` line now names lap 5 with no draft
marker, were
**generated by `913aa9f`**, the release commit, and **committed in the
commit carrying this sentence**.

**A code the disc returned that is not an ISO 3901 code is no longer
used** (round 35, for `.25`: Platterpus's lap 2 S7, our lap 4 S4 and S5). A
code that is not two letters, three letters or digits and seven digits, the
pattern Platterpus's report applies
(`platterpus@9872c0b:src/platterpus/isrc_provenance.py:64`), prints
`  Disc ISRC:     <code> (not an ISO 3901 code, so not used)`, the record's
`isrc_disc_reason` carries the same words beside the code, and it is written
to no file, with or without `--prefer-disc-isrc`. In `.24` such a code was
written: under the option over `-t`'s, and without it where `-t` gave none
and no earlier track reported none.
It is not a `none`, so without the option a later track's valid code is still
written. A code that passes prints as it did. The line's P2 row is the existing
`Disc ISRC:     %s (%s)`, now with a code where `none` or `unknown` stands, which
Platterpus's parser at `9872c0b` does not yet match (`cyanrip_log.py:707-710`).
Their report removes hyphens and spaces and upper-cases a code before matching
(`isrc_provenance.py:113-122`) and this check does not, so a lower-case or
hyphenated code passes theirs and fails ours. `sc_disc_isrc_line()` now rips a
cue carrying two such codes, one `-t` overrides and one nothing does, in both
modes; `tests/logrender.c` builds the line and tests the check's boundaries;
`tests/diagrecord.c` checks the record. Ten mutations, each reverted alone
with the build green, are each caught. Needs verification on real hardware: a
drive's sub-channel ISRC read is the MMC path, which no image takes.
`PROVIDER-CONTRACT.md`, whose two `Disc ISRC:` rows only move, was
**generated by `72a7a8b`**, the commit carrying the change, and **committed
in the commit carrying this sentence**.

**Our round 35 lap 4 is sent** (`docs/handshake/round-35-lap-04.md`), the same
day, on the operator's standing word for round 35:
Platterpus's lap 2 taken in, with ISO 3901 proposed as the rule for the disc
ISRC check they asked for in `.25`, its wording, and their `seam-commands.md`
row accepted. Our lap 3's digest, which they cannot reproduce because it was
written before we filed their lap 2, is pinned in `tests/release_gate.py`. The
golden reference and the interrupted sample, whose `Handshake:` line now names
lap 4 with no draft marker, were
**generated by `925625d`**, the release commit, and **committed in the
commit carrying this sentence**.

**Our round 35 lap 1 is sent**, on the operator's standing word for round 35
(`docs/handshake/round-35-lap-01.md`), naming `.24` at `93afa15`. The golden
reference and the interrupted sample, whose `Handshake:` line now reads round
35 lap 1 open with no draft marker, were **generated by `7af65b9`**, the
release commit, and **committed in the commit carrying this sentence**.

**Our round 35 lap 3 is sent** (`docs/handshake/round-35-lap-03.md`):
the operator's request for a shorter acceptance run on the current pair, and
what it must cover for `.24`. It was sent the same day, on the operator's
standing word for round 35. The golden reference and the interrupted sample,
whose `Handshake:` line now names lap 3 with no draft marker, were
**generated by `223e1ef`**, the release commit, and **committed in the
commit carrying this sentence**.

0.9.4-rc3+platterpus.24 — 2026-10-16 — **beta**
===============================================
**For users:**
- Each audio track's new `Disc ISRC:` line gives the ISRC read from the disc, kept apart from the one in its `Metadata:` block.
- New, `--prefer-disc-isrc`: the disc's code wins over `-t`, track by track.
- Under `-O`, a frame beyond the disc is read once, and if refused is written as silence and counted on a `Beyond disc:` line; it was retried with no time limit, and on a disc image never returned.
- The Windows build, `cyanrip.exe`, is built from five pinned libraries.

**Released on the beta channel**, for round 35 to review with Platterpus's first
release that parses `Disc ISRC:` and sends `--prefer-disc-isrc` (our round 35
lap 1 S14). The operator's message of 2026-10-16 asked for `.24` (*"When you
cut it, say in its announcement exactly what my acceptance run on the drive
must cover"*); beta is this side's choice under v8 E3, as `.23`'s was, and the
stable channel stays `.23`, which round 34 approved, until round 35 closes.
**What it ships since `.23`**, each in its entry below: each audio track's
`Disc ISRC:` line, the ISRC read from the disc, kept apart from the
`Metadata:` block's; `--prefer-disc-isrc`, which makes a code the disc returned
win over `-t`, track by track; and under `-O`, a frame outside the disc read
once and a refused one written as silence, with a `Beyond disc:` line, where it
was retried with no timeout of ours and on an image never returned. The Windows
build (`cyanrip.exe`) is the first built from five pinned libraries (I16:
curl 8.23.0, neon 0.37.1, libmusicbrainz at `2398b87`, libqrencode 4.1.1,
FFmpeg n8.1.3). **No release of Platterpus's had to come first**: their parser
skims every indented line no rule claims (`platterpus@8a36f487:
src/platterpus/parsers/cyanrip_log.py:3710-3717`), and both new lines are
indented, and the option changes nothing unless their app sends it.

**The contract's change from `.23`**, derived by `tools/contract-delta.py
--text 891c79e` against this release: P1 adds `--prefer-disc-isrc`; P2 adds
`Disc ISRC:     %s`, `Disc ISRC:     %s (%s)` and `Beyond disc: %i of %i
frames refused (written as silence)`; P3, P5, P5a and P7 only have rows that
moved; P4, P6 and P8 are identical. Nothing is removed.

**What the acceptance run on the drive must cover**, item by item, for the
operator's run on `.24`:

1. **The sub-channel ISRC read**, the MMC path no image reaches, on two discs:
   one whose sub-channel carries ISRCs, and one that does not. The reference
   disc may be the second, but no run has shown it: on `.23` its read returned
   `libcdio returned none` for every track a rip read (round 34's run), which
   is what libcdio reported and not proof that the disc carries none. A disc
   known to carry ISRCs, from another program's log of it, is what makes the
   first arm and item 2 evidence. For each track, the `Disc ISRC:` line equals
   the `--diagnostics` record's `isrc_disc`, or `none (` its `isrc_disc_reason`
   `)`.
2. **`--prefer-disc-isrc`**, with and without, on the disc that carries ISRCs:
   without it each file's `ISRC` tag is the value Platterpus passed; with it,
   the disc's code wherever the disc returned one. On a disc whose read
   returns none, it changes no file.
3. **A bounded `-O` read, once, on the BDR-209D**: the last track only
   (`-l 14`), with `-O` at the drive's `+667`, which reads two frames past the
   lead-out. Platterpus's script records that `-O` once hung that drive for
   about 23 minutes, and keeps it off (section Q); this step is the test of
   the fix. It passes if the rip finishes, prints `Beyond disc: N of 2 frames
   refused (written as silence)`, and the track's audio up to the lead-out
   matches the same track ripped without `-O`. A time limit of a few minutes
   on the step keeps a failure from holding the drive.
4. **The Windows build**, only if a step of the run uses `cyanrip.exe`: I16
   changed its five libraries. If no step does, it is verified by CI's build
   alone, and the run should say so.

**What the run can skip**: nothing of the Full run need be skipped, and it also
opens round 36 (the operator's message of 2026-10-16, point 3). Beyond 1 to 4,
`.24` changes no code path round 34's Full run on `.23` already covers:
AccurateRip, the secure re-read and its securing passes, `-f`, the cache probe,
pre-emphasis, CD-TEXT's absence, the record's fields and the data-track copy
are as they were, so those sections are regression checks, not new evidence.

`PROVIDER-CONTRACT.md`, the golden reference and the interrupted sample, which
name `.24`, were **generated by `16b9469`**, the commit that set the version,
and **committed in the commit carrying this sentence**, which is the release
candidate. So were `sbom.cdx.json` and `docs/DEPENDENCIES.md`, which name the
version too: the first proof of the candidate failed `Dependency map is
current` without them, because the release steps in `CLAUDE.md` and the
handshake README named every derived file but those two. Both now name them.

**The twenty-three upstream reports are re-checked against upstream's `master`
at `7dbe56a`**, on the operator's request of 2026-10-15 (its part 2) and
2026-10-16. Every `file:line` in `docs/upstream/defect-reports.md`, the
cache-model report and their `docs/SETTLED.md` rows is now `7dbe56a`'s, mapped
from `f8ebf48` and `b40c1f0` by diffing each file and read by hand where a line
changed; every quoted line of code was checked to be at `7dbe56a`; and every
SETTLED row passed against it, run in a clone of upstream. `7dbe56a`, one
commit after `b40c1f0`, checks for a changed medium at most once a second; it
changes no report's substance, only `cyanrip_main.c`'s line numbers, and
`.24` does not take it: a later upstream sync does. Corrections:
- **3**: twenty-three `goto end` in `main()`, not twenty-two (upstream's
  `a9dfb79` added one), and `main()` starts at line 1456.
- **8**: affects `0.9.4-rc3` (`e129ad9`) and `7dbe56a` too, and upstream's own
  image tests all rip at `-P 0`. Its `c431d58` and `f8ebf48` were linked as
  commits of the fork; `tools/gen-upstream-issues.py` now links a commit on our
  `master` mirror to upstream.
- **13**: upstream's `76dcd5d` takes a reply with no body as no entry, so it
  reads `not found`; the empty-body arm is gone from the report.
- **15**: cites upstream's #70, which reported the symptom and was declined,
  and says what is new: the success line itself, and the `-Z` repeat limit.
- **17**: a stop never prints `No track was long enough`: `did_check` is set
  before the frame-read loop that holds the stop, so a stop always takes the
  larger-radius arm. Its title and SETTLED row said otherwise.
- **10** and **13** name #50 and #24 as related. The issue numbers are the
  operator's reading of upstream's tracker; this session cannot open it.
`docs/upstream/issues-to-file.md` is regenerated, and every footer names
`7dbe56a`.

**Under `-O`, a frame outside the disc is read once, and a refused one is
written as silence** (round 35; proposed in our round 32 lap 1 S18, first in
Platterpus's order of their lap 2 S19). Through paranoia such a frame was
retried to the retry limit with no timeout of ours, and on a disc image at
`-P 0` the read of the first frame past the disc **never returned**:
`cdio_paranoia_read_limited()` spun, through the SIGTERM `timeout` sent at
120 s, until killed. Measured: `-s 667 -O` on `pregap.cue` ran 10 m 21 s; with
the fix it finishes in 0.3 s. Each such frame is now read through the cdda
layer, which gives it the byte order the rest of the track gets, with the
`-P 0` salvaging hook set aside for that one sector so a refusal is seen as
one. A refusal is not a ripping error. Each track that read a frame outside
the disc says so, in a new P2 line after `Appended:`:

    Beyond disc: N of M frames refused (written as silence)

Not `Overread:`, the label proposed in round 32: that is already the disc
header's frame count from the offset, and one name at two levels is the
ambiguity this log has paid for before. `sc_overread_bounded()` rips both
offsets with and without `-O` on an image whose track 1 starts at LSN 0, takes
M from the header's own `Overread:`/`Underread:` count, and checks the audio
against the rip without `-O`, which writes the same frames as silence by
another path; `tests/logrender.c` builds a drive that reads them. Five
mutations, each reverted alone with the build green, are each caught: the
bounded read removed (the rip hangs past the scenario's 30 s), the paranoia
re-seek after it removed, the salvaging hook left in, the line removed, and the
line printed for a track that read nothing outside the disc. Needs
verification on real hardware: what a drive does with a read past its
lead-out, and whether one that supports overreading returns data.
`PROVIDER-CONTRACT.md` (P2's `Beyond disc:` row), the golden reference and the
interrupted sample were **generated by `bfe71ec`**, the commit carrying the
change, and **committed in the commit carrying this sentence**.

**Our round 35 lap 1 is published, held** (`docs/handshake/round-35-lap-01.md`).
It opens round 35 on Platterpus's TASKS R20, the route the operator chose on
2026-10-16: the `Disc ISRC:` line and `--prefer-disc-isrc` below, landed for
`.24`, with their wording put to Platterpus to accept or amend (S11), and the
Full run on our first release carrying them, through their first release that
parses the line and sends the option, as the close condition (S14). v8 R8
point 3 has a lap 1 name the newest release of each side, and `.24` is not cut,
so the lap names `.23` and their 0.7.107 and is held until `.24` exists, then
revised to name it, as round 32's lap 1 was. `STATUS.md`, the round table and
the open list say so. The golden reference and the interrupted sample, whose
`Handshake:` line now reads round 35 lap 1, were
**generated by `d57df5d`**, the commit publishing the lap, and **committed in
the commit carrying this sentence**.

**`tools/contract-delta.py` no longer hides a long-only flag.** Its `rows()`
kept only table rows whose first cell opens with a code span, and a P1 row
for a long-only flag opens `| none |`, so every option the fork adds was
invisible to `--rows` and `--text`, and `--text` called P1 *"unchanged, only
rows moved"* over the commit that added `--prefer-disc-isrc`. That is the
delta a release's announcement quotes (v7 D9). Every table row but a
separator is now a row; `tests/contract_delta.py` case 7 fails with the old
`rows()` and passes with the new.

**Each audio track's block prints the ISRC read from the disc, and
`--prefer-disc-isrc` lets it win over `-t`** (round 35, Platterpus's TASKS
R20, the route the operator chose on 2026-10-16). `.23` read the disc's ISRC
for every audio track and kept it only in the `--diagnostics` record; the
log's `ISRC:` is the `Metadata:` block's, which a caller's `-t` decides, so a
reader of the log could not tell the two apart, and Platterpus's round 34
lap 2 read their app's values as the disc's (our lap 3 S26). Two additions,
and nothing that exists changes:

- A P2 line after `Preemphasis:`, `  Disc ISRC:     <code>`, or
  `none (<reason>)` where libcdio answered with no usable ISRC, or
  `unknown (<reason>)` where the read was not made or did not finish. The
  reason is the record's `isrc_disc_reason`, word for word. A data track has
  no line.
- `--prefer-disc-isrc`, long-only: a code the disc returned is what the files
  and the `Metadata:` block carry, over one `-t` gave, track by track, so a
  track whose disc gave none keeps the caller's. Without it, nothing changes:
  the disc's ISRC only where `-t` gave none and no earlier track reported
  none, as upstream does.

**An image reaches a disc ISRC**, which `sc_diag_record_v8()`'s docstring
said none could: through the imagecap shim the image driver reports the
capability, as libcdio 2.3.0 does for every image, and libcdio returns a cue
sheet's `ISRC` lines. `sc_disc_isrc_line()` rips such a cue with and without
the option, and checks each line against the record, each code against the
cue, and each file's own Vorbis comment against what should have been
written; `tests/logrender.c` builds the arms no rip reaches, a track never
read and a data track. Five mutations, each reverted alone with the build
green, are each caught: the option made a no-op, the line removed, `none`
given to a track never read, libcdio's none left unflagged, and a data track
given the line. Needs verification on real hardware: a drive's sub-channel
ISRC read is the MMC path, which no image takes. `PROVIDER-CONTRACT.md`
(P1's new flag, P2's two `Disc ISRC:` rows), the golden reference and the
interrupted sample were **generated by `dd60143`**, the commit carrying the
change, and **committed in the commit carrying this sentence**.

**Our round 34 lap 3 is sent, and round 34 is closed**, on the operator's
word of 2026-10-16: *"release your lap"*. Its publishing pull request, #28,
merged as `6c27bd5` with CI green on all seven jobs.
`HANDSHAKE-READY-TO-READ` is now `yes`, quoting those words, and nothing
else in the lap changes; `HANDSHAKE-FROM-COMMIT` stays `4c8b846`, which is
on `platterpus-fork`. Our gate reads round 34 closed on lap 3, our `GO` with
their lap 2's `GO`, 28 days before its close-by. It approves `.23` at
`891c79e` with their 0.7.106, on the Full run of that pair filed in both
trees from one bundle. Platterpus's `main` was still `b5d6b06a` at release,
their newest lap still their lap 2, and both lap checkers, ours and theirs
at `b5d6b06a`, read lap 3 well formed with 0 warnings.
`release-manifest.json` is regenerated: `.23`'s beta entry now reads
`round_closed: true`, and no channel moves. `STATUS.md` and the round table
say round 34 is closed, and the open items it did not reach move to round
35. The golden reference and the interrupted sample, whose `Handshake:` line
now reads round 34 closed, were
**generated by `15408d1`**, the release commit, and **committed in the
commit carrying this sentence**.

**Our round 34 lap 3 is published, held, and closes the round when
released** (`docs/handshake/round-34-lap-03.md`). Platterpus's lap 2 was
released first, at `platterpus@b5d6b06a`, `GO` on their reading of the same
run, filed from the same bundle at their `fe13de0c`; it is filed byte for
byte as `inbound/round-34-lap-02.md`. So our held lap 2 is renumbered 3 under
K1, with their verdict transcribed, both halves of lap 1 S14 met, and two
counts in their lap 2 corrected: the 14 `ISRC:` lines are the ones their app
passed, not the disc's, and track 5's secure re-read agreed on three reads.
Taking their lap in found two defects in our lap checker, each fixed with a
test that fails without it: under K1 it read our held lap 2 into theirs and
refused their `GO` (`18e2f34`), and it read their evidence rows on a clone's
stale local `main` alone (`4c8b846`).
The golden reference and the interrupted sample, whose `Handshake:` line now
reads round 34 lap 3 held with verdict `GO`, were
**generated by `bd90492`**, the commit publishing the lap, and **committed in
the commit carrying this sentence**.

**`tools/evidence.py fetch --branch` deepens a shallow cache.** `fetch`
takes each evidence commit by hash at depth 1, which leaves it a shallow
boundary, and a branch fetch after it did not deepen past that: once our
evidence branch had two commits, the earlier one read as off the branch, and
our own suite refused round 33 lap 5's citation of `0f9375ad`. A branch fetch
into a shallow cache now passes `--unshallow`; `tests/evidence_tool.py` files a
second commit and fails without the fix.

**Our round 34 lap 2 is revised, still held, into our reading of the run:
`GO`** (`docs/handshake/round-34-lap-02.md`). Lap 1 S16 pre-committed our first
lap after reading the Full run to `GO` unless it showed a defect in `.23` that
makes the pin unsafe, and it shows none (S14 to S23): the one defect of ours
it shows, track 4's pregap read as zero, is old and moves no audio byte, and
the one finding is Platterpus's, the build tag their runner took from a refused
rip. Lap 1 S14's close condition is pending on their half, their reading in a
lap (S24); if that lap is `GO`, round 34 closes on it on both gates. The lap
also reports I16 and the run reader's fix as landed, says that lap 1 S8's
macOS timeout has no cause found, and carries our round summary.
The golden reference and the interrupted sample, whose `Handshake:` line now
reads round 34 lap 2 held with verdict `GO`, were
**generated by `6c92c96`**, the commit revising the lap, and **committed in
the commit carrying this sentence**.

**Round 34's Full run is filed and read**, `.23` with Platterpus 0.7.106 on
2026-10-16 (`docs/rig-2026-10-16-891c79e/`, evidence commit `79b36c97`): 426
pass, 0 fail, the one unreachable step E2, and the newest pair when it began.
It is the first bundle checked member by member against the sender's
hashes, 107 of 107 matching, and every one of its thirteen logs verifies with
`-Y`. `.23`'s `AccurateRip ID:` and `AcoustID:` lines printed on a drive, the
rig's build reading `unsupported (built without libchromaprint)`, and the
`/9` record's pre-emphasis, disc-ISRC and CD-TEXT fields ran in all thirteen
records; the `-f` result did not, since the run's `-f` step asks for no
record. The repeat limit's clause and the `Gaps:` list's unknown line again
had no cause to print. Two searches read track 4's pregap as zero, the old
defect `subchannel-pregap-varies` records, now in six filed logs; and `-f`
and the cache probe agreed with the earlier runs for the fifth time, `+667`
and `128 to 255` beside `cd-paranoia -A`'s 137. Its one finding for
Platterpus: their runner took `no read exceeded 10s` as the ripper's build
tag from a refused rip's output, so the next rip it ran sent no
`--consumer`. `tools/read-run.py` now finds a securing pass's record that
Platterpus keeps renamed, `-securingpass` before the suffix, which it
reported missing on this run; a test holds it, failing with the lookup
disabled.

**The Windows build's five libraries are pinned and cached** (I16, our round
34 lap 1 S10). `.github/mingw-build.sh` fetched curl, neon,
`cyanreg/libmusicbrainz`, libqrencode and FFmpeg at whatever each default
branch held that day; each is now one commit by its full SHA, named by its
release (curl 8.23.0, neon 0.37.1, libqrencode 4.1.1, FFmpeg 8.1.3, and
libmusicbrainz, which has none, at its branch's commit of 2026-10-16). The
`mingw` job caches what they install under the script's hash and the MSYS2
packages they were built against. `tests/workflows.py` fails on a source
that names no full SHA, and the dependency map reads the pins. Its first CI
run found a failure the old script had always ignored: neon's `make install`
fails installing man pages a git checkout lacks, and now that a failing step
stops the build, neon installs only its library, headers and `neon.pc`.

**`tools/ingest-bundle.py` checks every member against the sender's own
hash**, our round 34 lap 2 S10. Platterpus's `MANIFEST.txt` has given each
member's SHA-256, of the bytes they wrote, since 2026-10-14 (X7 in our data
register), and we read it only for hostnames. Now, before the verdict, a
member whose bytes differ, or one listed and absent, stops the tool with exit
3, named, with nothing filed; a member the sender did not hash is named as
not checked; and a bundle with no hashes says nothing was checked, which is
not "intact". Five cases in `tests/ingest_bundle.py` hold it, including a name
the sender escaped as `sha256sum` does; with the check disabled eleven of
their checks fail, and with the unescaping disabled four do.

**Our round 34 lap 2 is published, held** (`docs/handshake/round-34-lap-02.md`).
It answers what Platterpus's status and TASKS ask of us. To their R12: the flag
table their argument check waits on before sending `-X` or `-B` is P1 of
`.23`'s contract at `891c79e`, and whether a build fingerprints depends on
the libchromaprint it was built with, which every `.23` log's `AcoustID:`
line names. It accepts X9 as they narrowed it, signed logs exported byte for
byte, and notes two stale lines of theirs. It reports three commits since
lap 1: the lap checker printing both SHA-256s whole when it refuses a
citation (`e074097`, held by a test that fails with the cut restored), X6 to
X10 recorded as landed on their side (`1710147`), and three open items moved
off round 32 with one added, our ingest not yet checking their bundle's
hashes (`f14160a`). Their 0.7.106 was tagged at `dd200af7` on 2026-10-16,
naming `891c79e` as its build under review, so round 34's run can run.
The golden reference and the interrupted sample, whose `Handshake:` line now
reads round 34 lap 2 held, were
**generated by `77a9c51`**, the commit publishing the lap, and **committed in
the commit carrying this sentence**.

**Our round 34 lap 1 is sent**, on the operator's word of 2026-10-15: *"If
you are ready release it"*. Its publishing pull request, #24, merged as
`5bc9e78` with CI green on all seven jobs, macOS passing `Settled facts` in
34.43 s. `HANDSHAKE-READY-TO-READ` is now `yes`, quoting that sentence, and
`HANDSHAKE-FROM-COMMIT` is `5bc9e78`, on `platterpus-fork`. Read again at
release, Platterpus's `main` had moved to `dd200af7`, holding no round-34 lap
and carrying both corrections the lap asks of them in 0.7.106's release
commit `47159768`, not yet tagged: their build under review is `891c79e` for
round 34, and their message inventory equals `.23`'s P5, 137 messages each.
S7 now says so, as a measured fact, and the pin policy and D4 and D6 record
the same reading and pull request #24's run.
The golden reference and the interrupted sample, whose `Handshake:` line now
reads round 34 lap 1 open, were
**generated by `4a52577`**, the release commit, and **committed in the
commit carrying this sentence**.

**Our round 34 lap 1 is published, held** (`docs/handshake/round-34-lap-01.md`).
On the operator's rule of 2026-10-15, now in `CLAUDE.md`, *"Give what you
know, wait for the test"*, it opens round 34 on `.23` before Platterpus's next
release, and carries only what is established. For them: their message
inventory is `.22`'s P5 exactly, so four rows go and thirteen come in to match
`.23`'s (S5); and no Full run can pass their section A until a release of
theirs names `891c79e` as its build under review, which their own rule gives
once our manifest at `b06d20e` is filed, with no lap of ours needed (S3, S4).
For us: `Settled facts` timing out on CI's macOS runner (S8), and our checker
cutting hashes to 16 characters (S9). It names the run by condition, their
first release naming `891c79e`, so it needs no amendment when that release
lands (S14), and leaves what only the run can show to the run (S12, S13).
The golden reference and the interrupted sample, whose `Handshake:` line now
reads round 34 lap 1 held, were
**generated by `8b24f12`**, the commit publishing the lap, and **committed in
the commit carrying this sentence**.

**`Settled facts` timed out on CI's macOS runner on the push of `b06d20e`**,
at 120.03 s, with every other test OK or skipped; the pull request's run on
the same tree had passed it in 93.08 s, and the one re-run passed it in 28.26
s. Recorded in `docs/KNOWN-ISSUES.md` as the second occurrence, and kept open
as `settled-facts-macos`; no cause is established.

0.9.4-rc3+platterpus.23 — 2026-10-15 — **beta**; **stable** from 2026-10-16
===============================================
**For users:**
- Upstream's 0.9.4-rc3 is merged: data tracks of mixed-mode and Enhanced CDs are ripped to raw `.bin` files with every sector's EDC checked (`-X` skips them), every rip logs `AccurateRip ID:` and `AcoustID:`, and `-B` and `--acoustid-key` are new.
- The fork's four short letters are retired: use `--diagnostics` for `-j`, `--stall-secs` for `-k`, `--consumer` for `-u` and `--cache-probe` for `-x`.
- Track 1's `Pregap length:` is counted from the start of the disc, and each audio track's ISRC is read from the disc.
- The `--diagnostics` record is `cyanrip-diagnostics/9`. The data-track rip, AcoustID and the ISRC read had run only on disc images when this was released.

**On the stable channel from 2026-10-16**, once round 34 approved it with
Platterpus 0.7.106, on the operator's word, given in Platterpus's session and
relayed by the operator to this one the same day: *"The fork still has to
move .23 to its stable channel, which you approved."* Ledger row 34 names `891c79e`, the commit row 33 published on
beta, so the build is the one released on 2026-10-15 and nothing was
rebuilt; its suite from a clean checkout is
`docs/release-evidence/891c79e-suite.txt`. Platterpus 0.7.107, released the
same day, is the first release of theirs that installs `.23` by default.

**Released on the beta channel**, on the operator's word of 2026-10-15:
*"then after, you do your release"*, and, asked which channel, *beta*. The
stable channel stays `.22`, so Platterpus's default-channel users are not
offered `.23` until round 34, which reviews it with their 0.7.106, approves
it. Round 33 approved `.22` with their 0.7.105, and that stays the approved
pair until round 34 closes. **What it ships since `.22`**, each in its entry
below: upstream's 0.9.4-rc3 merged at `b40c1f0`, so data tracks are ripped to
raw binaries with every sector's EDC checked (`-X` skips them), every rip logs
`AccurateRip ID:` and `AcoustID:`, and `-B` and `--acoustid-key` are new;
the short options `-j`, `-k`, `-u` and `-x` retired for their long names; the
`--diagnostics` record at `cyanrip-diagnostics/9`, with round 32's fields;
track 1's `Pregap length:` counted from the start of the disc; and every audio
track's ISRC read from the disc. **No release of Platterpus's had to come
first**: their 0.7.105 sends `--diagnostics` and `--consumer` and no retired
letter (`platterpus@b33b90d4:src/platterpus/diagnostics_record.py:53`), and
its parser reads every new line (`src/platterpus/parsers/cyanrip_log.py` at
the same commit, lines 267, 340, 361, 367 and 2801 to 2811). **The contract against `.22`**, from
`tools/contract-delta.py --text 200530e` and this commit: P1 gains `-B` and
`-X` and loses the four short letters; P2 gains 34 rows and loses 6; P5
loses two messages Platterpus's inventory carries (`Release ID %s not found
in release list for DiscID %s!` and `Unable to get AccuRIP DB data: missing
CDDB ID!`), prints the value as given in the two integer range refusals, and
gains eleven; P4's exit codes are unchanged; and P8 is the `--diagnostics`
record. **Tested on disc images only**: the data-track rip, AcoustID and the
per-track ISRC read have not run on a drive, and round 34's Full run is that
test. The version was set at `56c1a56`, the upstream merge, and every derived
artifact agrees with it here; the golden reference and the interrupted sample
were generated by `16f1adc` (its entry above).

**Our round 33 lap 7 is sent, and round 33 is closed**, on the operator's
word of 2026-10-15: *"Release lap 7 on this message once its PR is green and
merged: set READY-TO-READ to yes quoting this sentence, and change nothing
else."* Its publishing pull request, #21, merged as `de3b603` with CI green
on all seven jobs. `HANDSHAKE-READY-TO-READ` is now `yes`, quoting that
sentence, and nothing else in the lap changes. `HANDSHAKE-FROM-COMMIT` stays
`23dc3b4`, which is on `platterpus-fork`. Our gate reads round 33 closed on
lap 7, our `GO` with their lap 6's `GO`, 27 days before its close-by. It
approves `.22` at `200530e` with their 0.7.105, on HR-2 point 12's proof in
both directions. Platterpus's `main` was still `3a7fcdc4` at release.
`release-manifest.json` does not change, since `.22`'s entries already read
`round_closed: true`. `STATUS.md` and the round table say round 33 is closed,
and HR-2's open item leaves the list. Round 34 opens on our lap 1, with `.23`
and their 0.7.106. The golden reference and the interrupted sample, whose
`Handshake:` line now reads round 33 closed, were
**generated by `16f1adc`**, the release commit, and **committed in the
commit carrying this sentence**.

**Our round 33 lap 7 is published, held, and declares `GO`.** It files
Platterpus's lap 6, which declares `GO` and carries their point-12
citation. Our checker passes that citation with only their `main` and the
cited commit fetched. The clone was single-branch, had no tags, was not
partial, and lacked `f57cdc2b` before and after. The checker fetched that
commit by hash into an empty repository, with evidence required, and found
the file's SHA-256 equal to its manifest row and to the quoted hash. A copy
of the lap with one digit of that hash changed is refused. Our own
`cyanrip -Y` verifies the cited log. So every close condition of round 33 is
met, and our lap 5's pre-committed `GO` holds; round 33 closes on both gates
when lap 7 is released. The lap carries our round summary and Diagnostics.
`docs/KNOWN-ISSUES.md` records pull request #20's macOS `Settled facts`
timeout, which has no known mechanism, and a measurement beside it. With the
evidence fetched, that test took 80.7 to 103.9 s here, against its 120 s
timeout. `STATUS.md` plans I16, pinning the Windows build's libraries, for
round 34. It also lists the 16-character hashes in our checker's refusals,
from Platterpus's lap 6 S5. The golden reference and the interrupted
sample, whose `Handshake:` line moves with the lap, were
**generated by `1cae420`**, the commit publishing lap 7, and **committed
in the commit carrying this sentence**.

**Our round 33 lap 5 is sent**, on the operator's word of 2026-10-15:
*"Release lap 5 on this message once its PR is green and merged: set
READY-TO-READ to yes quoting this sentence, and change nothing else."*
Its publishing pull request, #19, merged as `21382e4` with CI green.
`HANDSHAKE-READY-TO-READ` is now `yes`, quoting that sentence, and nothing
else in the lap changes. `HANDSHAKE-FROM-COMMIT` stays `b96de9d`, which is
on `platterpus-fork`.

Before the release, both lap checkers read lap 5 from a fresh single-branch
clone of `platterpus-fork` with evidence required: ours, and Platterpus's in
strict mode. Each fetched `0f9375ad` by hash into a separate repository and
passed S5's citation, with 0 warnings. The golden reference and the
interrupted sample, whose `Handshake:` line moves with the release, were
**generated by `202b7e6`**, the commit releasing lap 5, and **committed in
the commit carrying this sentence**.

**Our round 33 lap 5 is published, held.** It files Platterpus's lap 4,
which names their move and verifies ours with their checker, fetching by
hash. Lap 5 confirms that lap 4 names the commit and removal our lap 3 S7
checked: `c737fb6b`, and pull request #336 merged at `platterpus@f82392bb`
with first commit `9439bfec` on `25db8bd5`. So our lap 1's S9 is met on
both halves. It also checks lap 4's S10 against our tree: our removal
deleted 997 paths, 29 of them with non-ASCII bytes, and `tools/evidence.py`
reads them with `-z`. It carries our point-12 citation in HR-2 6a's form:
round 32's Full run report, `docs/rig-2026-10-13-200530e/session/run/report.json`,
at `cyanrip@0f9375ad`, sha256 `e8e1d9c7…be20b`, which is on our evidence
branch only. It pre-commits our next lap to `GO`, unless Platterpus's lap 6
citation fails our checker or lap 6 does not say their checker passed ours.
The lap ends with Diagnostics D1 to D8. The golden reference and the
interrupted sample, whose `Handshake:` line moves with the lap, were
**generated by `ae1c050`**, the commit publishing lap 5, and **committed in
the commit carrying this sentence**.

**Our round 33 lap 3 is sent**, on the operator's word of 2026-10-15,
*"realease and tell me when good"*. `HANDSHAKE-READY-TO-READ` is now `yes`,
and `HANDSHAKE-FROM-COMMIT` moves to `4f507d4`, the merge that published it
held. `HANDSHAKE-INBOUND-OBSERVED` records the re-read made at release:
Platterpus's `main` still `f82392bb`, with no round-33 lap after their lap
2. Nothing else in the lap changes. Both lap checkers read it well formed
with 0 warnings. The golden reference and the interrupted sample, whose
`Handshake:` line moves with the release, were **generated by `0676a8e`**,
the commit releasing lap 3, and **committed in the commit carrying this
sentence**.

**Our round 33 lap 3 is published, held.** It is the first lap of ours to
declare protocol 9, since both gates now say they implement it: ours in our
lap 1, Platterpus's in their lap 2, filed here byte for byte. It names our
move: evidence commit `0f9375ad`, 1,032 files and 114,751,962 bytes, pushed
to our `evidence` branch, with its removal merged at `7e33f4c` after CI's
evidence job passed HR-2.1 b's check. It also gives Platterpus's move,
`c737fb6b` with its removal merged at `platterpus@f82392bb`. That move
passes HR-2 5d's checks here, run by plain git ahead of the lap of theirs
that will name it. The lap ends with the operator's Diagnostics, D1 to D8.
The round stays open until each side's checker has verified the other's
move and each side has sent a lap citing a file on its own evidence branch.
The golden reference and the interrupted sample, whose `Handshake:` line
moves with the lap, were **generated by `34b24db`**, the commit publishing
lap 3, and **committed in the commit carrying this sentence**.

**Run evidence has moved to the `evidence` branch (HR-2 point 5).**
Evidence commit `0f9375adafdee7e5b16f93d9c1fc387fb1151586`, with no parent,
holds the 35 run folders, 1,032 files and 114,751,962 bytes, and is the ID
round 33 lap 1 S7 gave: our builder made it from `c0a49ab` at the instant
lap 1 fixes, and no moved folder differs between `aae9164`, where lap 1
built it, and `c0a49ab`. The removal deletes 997 files and keeps each
folder's README as its index (HR-2.1 a); `docs/evidence-manifest.tsv` has
one row per moved file, each naming that commit and `c0a49ab`, the
removal's parent (HR-2.1 b). Every reader goes through
`tools/evidence.py`, so nothing else changes.

**Our round 33 lap 1 is sent**, on the operator's word of 2026-10-14,
*"keep the plan as it is, and release"*. `HANDSHAKE-READY-TO-READ` is now
`yes`, `HANDSHAKE-FROM-COMMIT` moves to `e2d65d2`, the merge that published
it held, and `HANDSHAKE-INBOUND-OBSERVED` records the re-read made at
release: Platterpus's `main` still `37826a5f`, with no round-33 lap, and
their newest release still 0.7.105. S12 records the decision: no override
is recorded, so round 33 reviews `.22` with 0.7.105, and `.23` with 0.7.106
are round 34's to review. Nothing else in the lap changes. Our lap checker
reads it well formed with 0 warnings, and our gate reads round 33 open on it.
The golden reference and the interrupted sample, whose `Handshake:` line
moves with the release, were **generated by `d24e661`**, the commit
releasing lap 1, and **committed in the commit carrying this sentence**.

**Our gate implements protocol 9, and our round 33 lap 1 is published,
held.** v9 is byte-identical in both trees, ours at `8f84727` and
Platterpus's at `37826a5f`, so §17's wait is over: the gate reads a lap
declaring 9, and a test pins it. Lap 1 opens round 33 on HR-2, its main
task, and fixes the move instant at `2026-10-14T20:00:00Z`. It closes on
HR-2 point 12's proof in both directions. It also gives our move as our
builder makes it from `aae9164`: 35 run folders, 1,032 files, 114,751,962
bytes, evidence commit `0f9375ad`, not pushed. Our checker needs no
allowance for the v8 hash in either side's round 32 closing lap, since
`seam-check` reads it as a different version. Lap 1 also says whose decision
it is whether `.23` with Platterpus's 0.7.106 is round 33's pair or round
34's. The golden reference and the interrupted sample, whose `Handshake:`
line moves with the lap, were **generated by `1d7ef80`**, the commit
publishing lap 1, and **committed in the commit carrying this sentence**.

**HR-2.1 is in `PROTOCOL.md` v9, and every run folder has a README.** The
operator's clarifications of 2026-10-14 follow HR-2's text in §17, word for
word: a file that stays on the default branch inside a folder that moves is on
both branches; `last_default_commit` is the commit the evidence commit was
built from, and the removal's first commit is built on it; a temporary
repository's fetch may be blobless; and where GitHub's secret scanning and
push protection are both on, as they are here, they are the secret scan over
evidence. `tools/evidence.py verify-rows --current` is HR-2.1 b's check, run
by CI's evidence job: before a removal merges, each folder it moves must be
the same on the default branch as it now stands as at the evidence commit.
`verify-move` also checks the removal's parent. Four run folders had no
README, the index HR-2 keeps on the default branch:
`docs/rig-2026-08-05b-0.6.4b8/`, `docs/rig-2026-09-11-runA-ddc1e8c/` and the
two round 14 folders under `docs/handshake/inbound/artifacts/`. Each now has
one, written before the move so the evidence commit holds it too.
`tests/workflows.py` counted a step named only in a comment as a step the
evidence job runs; it now reads the job without its comments.

**HR-2's step 1, with nothing moved: protocol v9 and every reader of run
evidence ready for the evidence branch.** The operator gave both sides HR-2's
agreed text on 2026-10-14 as round 33's first task. It moves what a run
produced, and nothing on the default branch reads, to an orphan `evidence`
branch, with one row per file in `docs/evidence-manifest.tsv`. Its text is
`PROTOCOL.md` v9's §17, word for word, shipped from custody, and the gate
stays at 8 until Platterpus holds the same bytes. The lap-statement language
is amended to match: an evidence citation is `cyanrip@<evidence commit>:<path>`
with its SHA-256, the evidence branch is a second ref of record for those
citations only, and `tools/lap-statements.py` refuses one with no manifest
row at the lap's `HANDSHAKE-FROM-COMMIT` (`HR-2.6a`, `HR-2.6b`), fetches a
missing commit into a separate repository, and places cited evidence before a
B1 re-run. Measured first in a clone with the move simulated: `meson setup`
failed on one file named as a build input, ten tests failed and thirty SETTLED
rows went stale. Each reader now reads a byte-for-byte copy under
`tests/fixtures/evidence/` or goes through the new `tools/evidence.py`, which
reads a moved file from the checkout, the clone or a separate cache and says
77 when it is not fetched. `tests/evidence_readers.py` refuses a new reader.
The release gate's envelope check passed on nothing when its file was
missing, and now fails. CI fetches by refspec through
`.github/fetch-history.sh`; one job, `evidence`, fetches the branch and runs
every check that reads it. Linux and macOS no longer re-run on a release
event, and `mingw-release` refuses a commit not on `platterpus-fork`. A
committed SessionStart hook keeps the branch out of later fetches. The move
itself waits on the instant round 33's lap 1 fixes (HR-2 point 5c).

**Our round 32 lap 9 is sent, and round 32 is closed** on both gates,
2026-10-14, approving `.22` at `200530e` with Platterpus 0.7.104. The
operator released lap 9 on 2026-10-13, and `release-manifest.json` now
records `round_closed: true` for `.22`. Platterpus's lap 8, filed here, reads
round 32's Full run and declares `GO`. Our lap 9 reads the run too and
names the track-4 defect it shows. Our lap 7 promised `GO` unless the run
showed a defect of ours, so lap 9 says why this one does not hold the round:
it is older than `.22`, it was already recorded, it needs a drive to
diagnose, and no audio byte moves. Lap 9 also asks Platterpus for X7 to X9
in round 33. The golden reference and the interrupted sample, whose
`Handshake:` line moves with the lap, were generated by `e20271f` when the
lap was published held, and again on its release: **generated by `3b9d670`**,
the commit releasing it, and **committed in the commit carrying this
sentence**.

**Round 32's Full run is filed**: `.22` with Platterpus 0.7.104 on the
reference disc, 2026-10-13, in `docs/rig-2026-10-13-200530e/`. It shows 424
pass, 0 fail and the one unreachable step E2, and all eleven logs verify
with `-Y`, and so do the logs of its two securing passes. Of the three
fixes `.22` shipped, the one-frame tally's label printed on a drive. The other
two had no cause to print: track 3's three repeat-limit cases each kept the
last read, and no pregap search failed. 0.7.104 sends `--diagnostics`, and
nine of the eleven logs that ask for a record have it in the bundle. The two
securing passes' records are absent because Platterpus runs a securing pass
in a temporary folder it deletes. `-f` found `+667` at confidence 14, and the
cache probe bracketed 128 to 255 beside `cd-paranoia -A`'s 144, the fourth
run of each. **Our reading finds one defect of ours, old and recorded**: in
the secure re-read the sub-channel search read track 4's 158-frame pregap as
none, so that rip's cue sheet gives track 4 no `INDEX 00`. With `.22`'s fix
the log can now say the search returned zero rather than failed. It is 4 of
the 211 filed logs of this disc. A first reading by hand said there were
eleven logs, two repeat-limit cases and no defect; `tools/read-run.py`,
below, found the second securing pass and track 4.

**Taking in a lap and reading a run are one command each**:
- **`tools/take-in-lap.py`** fetches Platterpus's `main` and compares a lap
  with the operator's announcement. It refuses a held lap, files the lap byte
  for byte, and then runs the checks that already exist: `seam-check.py
  --held`, the lap checker with their tree as its peer, `seam-sync-check.py
  --fetch`, a comparison of every lap of the round across both trees, and the
  gate.
- **`tools/read-run.py`** prints what a filed run shows: every cyanrip log and
  its `-Y` result, every repeat-limit case and whether its clause printed,
  every pregap a list leaves out, and each log's `--diagnostics` record
  against the bundle.
- **`tools/ingest-bundle.py` now runs `-Y` on every signed log** it files. It
  used to run it only on logs whose bytes redaction changed, so a filing that
  changed none said nothing.
- `tests/lap_and_run_tools.py` checks both new tools' refusals and report
  sections, revert-proved.
- The handshake README's *Procedures* section gives the command for each
  recurring task, replacing two stale sections. Its data register asks
  Platterpus for five things that would make a run easier to read, X6 to X10.

**Our round 32 lap 7 is sent**, released by the operator on 2026-10-13.
It is HR-1.7 (6) from our side: our lap checker reads Platterpus's lap 6
well formed, with their tree as its peer. It takes their reading of C29 and
reports our gate's fix, below, and corrects one detail of the remedy they
gave for our lap 5. Their lap 6 is filed. The golden reference and the
interrupted sample, whose `Handshake:` line moves with the lap, were
generated by `7270e04` when the lap was published held, and again on its
release: **generated by `5698db4`**, the commit releasing it, and
**committed in the commit carrying this sentence**.

**Our gate refuses a lap under C29 or C46 as a file, not its round.**
Platterpus's round 32 lap 6 S6 found that `tools/release-gate.py` attached
both refusals to every lap of the round, so a refused lap, which cannot be
edited once sent, held round 32 open for good: their lap 4 under C29, and our
own lap 5 under C46. Both rows' subject is a lap. C43 is the row that refuses
a round, and a file declaring a version above ours still does. A refused file
is still never what a round closes on, whether as our newest lap or as the
peer lap §5b reads, and the gate prints every refused file under its round.
`test_a_refused_lap_does_not_refuse_its_round` builds round 32's shape and is
revert-proved both ways. **Our lap 5's C46 defect went out with the suite
green**, because nothing asked the gate what it refuses among our files.
`tests/handshake_wire.py` now fails on any file the gate refuses as a file,
unless it is a sent lap pinned by its sha256 and the one row it breaks: our
lap 5 under C46, and their lap 4 under C29.

**Our round 32 lap 5 is sent**, released by the operator on 2026-10-13. It
is HR-1.7 (4) from our side: our lap checker reads Platterpus's lap 4 well
formed through their commit map, and HR-1 is in our ledger. It fixes their
S9, asks them to declare protocol 8, since our gate refuses their lap 4 under
C29, and announces the retired letters and the upstream sync for our next
release. Their lap 4 is filed. The golden reference and the interrupted
sample, whose `Handshake:` line moves with the lap, were generated by
`28d1c66` when the lap was published held, and again on its release:
**generated by `a7fef85`**, the commit releasing it, and
**committed in the commit carrying this sentence**.

**The fork's short options are gone; each is its long name only. This breaks
every caller that uses one.** On the owner's word of 2026-10-12, while nobody
but the owner uses either project: `-j` is `--diagnostics`, `-k`
`--stall-secs`, `-u` `--consumer` and `-x` `--cache-probe`, and each retired
letter now exits 1 with `Unable to parse command line argument`. Upstream
allocates short letters and its `b40c1f0` had already taken `-k`, so from now
on an option this fork adds is long-only (CLAUDE.md, "Watching upstream").
**Platterpus passes `-j` on every rip, so it must send `--diagnostics` before
this build is released to it**; every fork build that accepts `-j` already
accepts `--diagnostics`, so that change can ship first. `-k` is given to
nothing for now, though upstream's `--acoustid-key` wants it, so that an old
`-k 10` is refused rather than read as an AcoustID key. Two texts change with
it: the `Read stalls:` value and the `--diagnostics` reason for a run with
stall reporting off now say `--stall-secs 0`, and a repeated flag is reported
as `--diagnostics given N times`. `tests/option_letters.py` fails on any fork
option with a letter and on any retired letter given or accepted. The
contract's P1 had dropped every long-only option, `--acoustid-key` since
the merge and these four with it, and lists them again with `none` for a
short letter. The contract, the golden reference, the interrupted sample
and `seam-commands.md` section 7 were **generated by `8a59ec2`**, and
**committed at `cf9a688`**; that file is shared, and Platterpus must land
the same bytes. The contract was regenerated when P8's heading took the
long name, generated by `3f71347`, committed at `9dc932e`. The golden
reference and the interrupted sample were regenerated when round 32's
lap 5 moved their `Handshake:` line: **generated by `28d1c66`**, and
**committed at `385912a`**.

**Personal details stay out of what the filing and export tools write**, by
the owner's rule of 2026-10-12: home folders become `~`, hostnames `host`,
and the owner's real name `the owner`, in new evidence and laps, while a
`HANDSHAKE-` wire line is left as it is and history is not touched.
`tools/redact.py` is the one implementation. `tools/ingest-bundle.py` applies
it to every file it files, gives each file's hash as filed and the bundle's,
and checks a cyanrip log's delivered bytes with `-Y` before redaction breaks
its signature; `tools/rig-check.py` scrubs its own home and hostname as it
writes. Hostnames are read from the material and the name only from a list
outside the repository, and without that list every tool says the name was
not checked. `tests/redaction.py` and `tests/personal_details.py` keep it,
the second on every lap or evidence file committed since the rule.

**Upstream's 0.9.4-rc3 is merged, `b40c1f0`, and the version is
`0.9.4-rc3+platterpus.23`. Nothing is released by it**: HR-1.3 holds every
release until HR-1.7 passes, and Platterpus's parser must first accept the
new lines. The analysis was written before the merge and §7 records it:
`docs/upstream/sync-2026-10-12-rc3.md`. **Data tracks are now ripped**, to a
raw `.bin` per track, sector by sector, with every sector's EDC checked;
`-X` skips them. A data track copied whole counts in `Rip completed:` and in
`-j`, which is `cyanrip-diagnostics/9` with per track `data_ripped`. **Every
rip logs `AccurateRip ID:` and `AcoustID:`.** AcoustID fingerprints each
track in a build with the optional libchromaprint, from the read that is
kept under `-Z`, and submits only with `--acoustid-key`, which is long-only
here because `-k` is `--stall-secs`. Disc IDs on discs with data tracks follow
libdiscid; the golden disc's did not move. Kept as ours until a round says
otherwise: `Speed: default (changeable|unchangeable)`, a float option's
refusal as parsed rather than as typed, and the `(less N frame CD-Extra
session gap, read to: ...)` suffix, which upstream's new signature LSNs would
have dropped. An invalid naming scheme is refused before anything opens,
with `fatal_abort` rather than a ripping error, and an all-zero ISRC is
none. The contract, the golden reference, the interrupted sample and the
dependency map, which now lists libchromaprint and AcoustID, were
**generated by `3cdd4bc`**, and **committed in the commit carrying this
entry**. No drive has run this build.

**HR-1 is adopted, word for word**, as `docs/handshake/HR-1.md`: Platterpus
rewrites its own history once, to remove one address from commit metadata, so
every Platterpus commit ID changes while every file, message and date stays
byte-identical. Ours do not change. Old IDs stay as sent, and an old
Platterpus ID now resolves through Platterpus's committed
`docs/handshake/commit-map-<date>.txt`: `tools/lap-statements.py` looks every
Platterpus value up there before resolving it in the clone, follows a chain of
maps, refuses a prefix two old IDs share, and checks a path or line claim at
the mapped commit (`tools/commit-map.py`, HR-1.6). A map that does not read
cleanly is reported, by the checker and by `tools/seam-sync-check.py`, and
nothing is resolved through it. A cyanrip ID is never looked up in their map.
Each step has a case in `tests/lap_statements.py`, revert-proved one at a time.
Until HR-1.7's check passes, neither side releases or sends a lap that cites a
commit.

**The CI workflow is hardened and has moved to `.github/workflows/ci.yml`**,
from an outside read of 2026-10-12, alongside the owner's settings of that
day: `platterpus-fork` is the default branch, pull requests merge with merge
commits, and rulesets are to block deleting and force-pushing it and `master`.
The token is read-only unless a job publishes; every job has a timeout; every
action is pinned to a full commit SHA with its version in a comment;
`::set-output` gives way to `$GITHUB_OUTPUT`, and the archived
`upload-release-asset` to `gh release upload`. Upstream's nightly steps run
only in `cyanreg/cyanrip`. No expression is pasted into a shell script. The
suite's jobs check out the whole history, which the suite reads, and the
Windows artifact is named `cyanrip-win64` rather than `cyanrip-`. **It moved
because GitHub keys a workflow by its path**, and `master` carries upstream's
own `main.yml`: a *Sync fork* runs that file, which named `master` where ours
only appeared to, and only under its own path can ours be kept while
upstream's is disabled. **`.github/workflows/tag-release.yml` is new**, run by
hand: it creates the annotated tag `platterpus-fork-rN` for a release the
manifest names, once `tools/tag-release-check.py` has checked it, and records
`release_seq`. **It has not been run.** It waited on a possible rewrite of
this fork's history, and on 2026-10-12 the owner decided there will be none.
`tests/workflows.py` keeps the hardening and `tests/tag_release.py` the tag's
refusals, both revert-proved property by property. **CI first ran on
2026-10-12**, from this change's own pull request, on the hardened workflow:
`linux (default)` passed the whole suite, and every other configuration, none
of which anything had built before, failed for reasons older than this change.
They are listed in `SETTLED.md`; one, a leak in `tests/diagrecord.c` that only
the sanitizer build sees, is fixed here. And `master` was found synced to upstream's `b40c1f0` that
day, where the offset search returns `int`: one upstream re-check anchored on
`static void` and would have failed in any fresh clone. The defect it checks is
still there.

**Every failure of CI's first run is root-caused from its job log and
fixed**, and `SETTLED.md` lists them. The `LD_PRELOAD` shims behind eight
image scenarios use Linux's loader, so they are built on Linux only, and
elsewhere those scenarios exit 77, which meson reports as SKIP with the
reason. A released build's rip is compared against the golden reference with
its two release lines put back in the unreleased shape, and only when the
same run's diagnostics record says it is released. The black-box sweep lets
ASan's allocator refuse libcdio's request for about 2^64 bytes on a
header-only NRG, as libc's does, and shows the warning as NOTED rather than
as a finding. Two source fixes, both in upstream's code too: `ret` in
`pick_codec_sample_rate()` starts initialised, which silences a
false-positive GCC warning and changes no output, and the failure to create
the cddap context now tears down like the two failures before it. The macOS
build stopped at the shims, after clang had warned twice in `src/pregap.c`'s
macOS path, now fixed, and once in Homebrew's libcdio-paranoia `cdda.h`, which
`Compiler diagnostics` would have counted: it now gates only diagnostics
located in this tree and lists the rest, and `tests/warn_gate.py` pins that.
Once it built, macOS's suite, on Homebrew's libcdio 2.4 and FFmpeg 9.0.1,
found three defects the Linux jobs cannot reach. **Every image rip without
`-s` stopped at `Offset is unset!` on libcdio 2.3.0 and later**, and every
track tried a sub-channel read no image driver implements, because cyanrip
took `CDIO_DRIVE_CAP_READ_ISRC` to mean a drive and libcdio `998d123` began
reporting it for images; it now asks the driver, and `tests/imagecap.c` makes
libcdio 2.1 report the bit so the Linux jobs hold the fix. `-Y` on a log that
cannot be read said it had no checksum where `fread` failed, as it does on a
macOS directory; that is now an I/O error. And the paranoia counters were
printed with `%lu` from a `uint64_t`, which macOS and Windows refuse under
`-Werror=format`. All three are in upstream's code at `b40c1f0`; the last
compiles there only because upstream's `cyanrip_log()` carries no format
attribute. The MinGW
job builds only `cyanrip.exe` and moves from MINGW64, which setup-msys2
marks deprecated, to UCRT64; once it reached cyanrip's own sources, this
fork's `SIGHUP` handling did not compile on Windows, which has neither
`SIGHUP` nor `sigaction()`, and it is now built only where they exist.
The golden reference is a byte record of a rip on Ubuntu 24.04's libcdio
2.1 and FFmpeg 6.1, and on macOS's libraries the same rip differs only in
text those libraries write and in paranoia's `READ` counter, with every
checksum identical. So, by the owner's decision, both golden checks compare
only on the library set the reference names and say SKIP, with both sets,
anywhere else; `check-settled.py` counts such a row as unprobed. The actions move off Node 20, to
`actions/checkout` v7.0.1, `upload-artifact` v7.0.2 and `download-artifact`
v8.0.2, and the runners are pinned to `ubuntu-24.04`, `macos-26` and
`windows-2025`, the images the first run used. No log line, flag or exit
code changes; the provider contract moved only in line numbers and its
source anchor.

**Our round 32 lap 3 is sent**, released by the operator on 2026-10-12: it
takes Platterpus's lap 2 S3, moving round 32's run to their 0.7.104, and S8,
and reports the commits that land the `-j` fields and track 1's pregap count.
It holds `+platterpus.23` until the run on `.22` with 0.7.104 is filed, since
a run tests only the newest pair and the round's pin cannot move (S16). Their
lap 2 is filed. The golden reference and the interrupted sample, whose
`Handshake:` line moves with the lap, were generated by `3f8c90c` when the lap
was published held, and again on its release:
**generated by `a51e996`**, the commit releasing it, and
**committed in the commit carrying this sentence**.

**The `-j` record is `cyanrip-diagnostics/8`**, every new field an addition,
as round 32 agreed (our lap 1 S10, Platterpus's lap 2 S7, with S8's
amendment). Each `rip.track_state[]` entry adds `preemphasis` (`none`, `toc`
or `subcode`, as the `Preemphasis:` line says), `deemphasis_applied` (the one
predicate behind `(deemphasis applied)` and the cue's `FLAGS PRE`),
`isrc_written` (the ISRC the files carry), `isrc_disc` with `isrc_disc_reason`
(the disc's own, read whatever the files carry), and `encode_failures`, the
count behind `Encoder errors:`. Each is null where it was never read. At the
top level, `cdtext` writes every key `cdtext.h` lists, null where the disc
gave none, on `-I` runs too, and `offset_search` says how a `-f` search ended,
with the offset and its confidence only when one was found. P8b lists every
key with its type, from a fifth record the generator makes on a CD-TEXT image.
**New drive I/O, not yet run on a drive**: the disc's ISRC is now read for
every audio track, one sub-channel read a track, where the first track
without one used to stop the reads. Which ISRC the files carry is decided as
before. Image drivers never report the ISRC capability, so on every image
`isrc_disc` is null with that reason.

The contract, the golden reference and the interrupted sample, which carry
track 1's new pregap count and the `/8` record, were **generated by `b6a98ad`**,
and **committed in the commit carrying this sentence**.

**Track 1's `Pregap length:` counts from the start of the disc**: the
150-frame lead-in plus any span from LSN 0 to its start, so an ordinary disc
reads 150 and a disc with two seconds before track 1 reads 300, with its
duration `00:04.00`. It read 150 for both, told apart only by `Pregap source:`.
That is EAC's convention for track 1, agreed in round 32 (our lap 1 S13,
Platterpus's lap 2 S10), which needs no release of theirs first (their S11).
The `Gaps:` row, the LSN arithmetic and the cue sheet are unchanged. Round 7
lap 13 §C had read the sum as the same sectors counted twice; they are
different sectors, LSN -150..-1 and LSN 0 onward.

**The 2026-10-12 Full run is filed**, `.21` with Platterpus 0.7.103 on the
reference disc, in `docs/rig-2026-10-12-ca3f3ea/`: 424 pass, 0 fail, the one
unreachable step E2, and all eleven logs verify with `-Y`. It began before
`.22` was published, so it is not round 32's test. `-f` found `+667` at
confidence 14 and the cache probe bracketed 128 to 255 beside `cd-paranoia
-A`'s 137, the third run of each. Its securing pass read track 5's one
AccurateRip-matching checksum once and kept another read twice. The cache
table's prose, which still said eighteen sessions and two sub-6 ms reads after
the nineteenth was added, is recounted at twenty and four.

**Our round 32 lap 1 is sent**, on the operator's word of 2026-10-12, *"Release
with all open tasks as well"*. It opens round 32 on `.22` with Platterpus
0.7.103, both released, presents our open list in priority with what needs
Platterpus first, and answers the nine items their standing status ranked for
us, F1 to F9. Those that are work are in `STATUS.md`'s open list at priorities
8 and 9, for round 33. `KNOWN-ISSUES.md`'s question whether Platterpus's
AccurateRip skip is tested is answered: they compute no AccurateRip checksum.

**`STATUS.md`'s block check reads `pins` as v8 E8 defines it**: a pin some
closed round agreed, where it compared the manifest's stable commit, which from
v8 can be a release no round has approved yet; and `reviews` may name a
published release. Three statements of the retired no-release rule are
rewritten: `STATUS.md`'s Releases section, the release gate's docstring and
`--prerelease`'s help.

The golden reference and the interrupted sample, whose `Handshake:` line loses
the draft qualifier once the lap is released, were **generated by `5814098`**,
the commit releasing it, and **committed in the commit carrying this sentence**.

Older releases
==============
`+platterpus.22` and every release before it, back to upstream's 0.9.3, are in
`docs/history/Changelog-archive.md`, word for word and newest first, moved
there on 2026-10-21 when this file was cut to the releases still current.
