[cyanrip](#cyanrip)
===================
Fully featured CD ripping program able to take out most of the tedium. Fully accurate, has advanced features most rippers don't, yet has no bloat and is cross-platform.

[![This fork's checks](https://github.com/rmccann-hub/cyanrip/actions/workflows/ci.yml/badge.svg?branch=platterpus-fork)](https://github.com/rmccann-hub/cyanrip/actions/workflows/ci.yml?query=branch%3Aplatterpus-fork)
[![Stable release](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Frmccann-hub%2Fcyanrip%2Fplatterpus-fork%2Frelease-manifest.json&query=%24.channels.stable.version&label=stable&color=257de0)](release-manifest.json)
[![Beta release](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Frmccann-hub%2Fcyanrip%2Fplatterpus-fork%2Frelease-manifest.json&query=%24.channels.beta.version&label=beta&color=55595f)](release-manifest.json)
[![License: LGPL 2.1 or later](https://img.shields.io/badge/license-LGPL--2.1--or--later-55595f)](LICENSE.md)

**This is `platterpus-fork`, a fork of [cyanreg/cyanrip](https://github.com/cyanreg/cyanrip)
for rips you can check years later.** It reads an audio CD, compares each track
with other people's rips of the same disc, and writes a log that says what it
read, how, and what it could not. It works by itself in a terminal, and it does
the ripping for [Platterpus](https://github.com/rmccann-hub/Platterpus), a
desktop app for Linux by the same maintainer.
[What it changes from upstream](#fork-differences) is listed below.

<p>
  <picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/images/how-a-rip-works-narrow-dark.svg">
    <source media="(max-width: 600px)" srcset="docs/images/how-a-rip-works-narrow-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/how-a-rip-works-dark.svg">
    <img alt="How a rip works, from an audio CD or an image of one, in three steps. 1, Read: cd-paranoia overlaps its reads, and re-reads what does not match; your drive's offset is corrected, and pregaps are found. 2, Check: each track's checksum is compared with other people's rips, through AccurateRip; -Z N reads a track until its checksum has repeated N times. 3, Write: FLAC, Opus, MP3 and more, several at once from one read; MusicBrainz tags, cover art, ReplayGain and a CUE sheet. The log records all of it: the drive, its offset and the build, every track's checksums, what was read again, and errors, stalls and early stops." src="docs/images/how-a-rip-works-light.svg">
  </picture>
</p>

[Quick start](#quick-start) · [What the log tells you](#what-the-log-tells-you) ·
[Is a track right?](#is-a-track-right) · [Why trust it](#why-trust-it) ·
[Features](#features) · [Install](#installation) · [Options](#cli) ·
[Fork differences](#fork-differences) · [When something fails](#when-something-fails-what-to-keep)

Quick start
-----------
A drive needs its read offset once, given with `-s` on every rip; a disc image
needs none. Find it with a disc AccurateRip knows, then rip:

    cyanrip -f          # find the drive's read offset, say +6
    cyanrip -s 6        # rip the disc in the default drive to FLAC
    cyanrip -s 6 -N     # rip a disc MusicBrainz does not know, without its tags

`cyanrip -I` prints what a rip would do, folders and file names included,
without reading any audio. The options are under [CLI](#cli).

A rip writes into a folder under the current one, one folder per output
format, each holding that format's tracks, the log, the CUE sheet and the
album's cover art, if it has any. `-D` (`--folder-scheme`) names the folder:
by default the album's title, its MusicBrainz release comment in parentheses
if it has one, and the format in brackets, as in `Album [FLAC]`. It may also
give an absolute path, and with more than one format it must contain
`{format}`. Since `.37` the log's `Output folder:` lines, near its end, name
each folder the rip wrote in. The [naming scheme](#naming-scheme) section has
the rest.

What the log tells you
----------------------
Every rip writes a log beside its files. This is one, of a 14-track CD read on a
Pioneer BDR-209D on 2026-12-27, cut down to the lines about track 5 and the
end; `...` marks each cut. The drive reported no error, and track 5 still does
not match other people's rips. The log says both.

```text
cyanrip 0.9.4-rc3+platterpus.41 (platterpus-fork-g178ed48)
...
Drive used:     PIONEER  BD-RW   BDR-209D (revision 1.51)
...
Offset:         +667 samples
...
Track 5 read with no error reported.
...
    Pregap length: 115 frames
    Pregap source: sub-channel (not signalled by TOC)
...
  EAC CRC32:     E0036697
  Secure re-read:  not attempted
  AccurateRip:   disc found in database (max confidence: 200)
    AccurateRip v1:  F5426D5F (not found, either a new pressing, or bad rip)
    AccurateRip v2:  9EEB8843 (not found, either a new pressing, or bad rip)
...
Tracks ripped accurately: 13/14
...
Ripping errors: 0
...
Rip completed:  yes (14 of 14 tracks)
...
Log FUN512: 3KCxh5PWd3jXCkWzTHGK38WJNdzhLydtzPS6Ou.vE9fqaArHjrvC39Y0L8kFoo.VdTXkMbWi01zPioLqHKFllw
```

| Line | What it says |
|---|---|
| `Offset:` | How many samples this drive's reads were moved, as `-s` asked |
| `EAC CRC32:` | The track's checksum, to compare with another rip of it |
| `Secure re-read:` | How many reads it took for a checksum to repeat, if `-Z` asked |
| `AccurateRip v1:`, `v2:` | Whether other people's rips gave the same audio |
| `Ripping errors:` | What failed to read; `0` is not proof that a track is right |
| `Log FUN512:` | A checksum of the log itself |

`cyanrip -Y rip.log` checks that last line and says whether the log has changed
since it was written. Anyone can work the checksum out, so it shows a damaged or
edited log, not who wrote it.

Is a track right?
-----------------
Reading a track twice and getting the same answer shows that the drive is
consistent, not that it is right. In one 12-hour run on the disc above, 12 of the
14 tracks gave AccurateRip's checksum on every read. Track 5 was read 175 times:
100 of them agreed on one checksum, and it was not AccurateRip's, which came up
once.

<p>
  <picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/images/repeated-reads-narrow-dark.svg">
    <source media="(max-width: 600px)" srcset="docs/images/repeated-reads-narrow-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/repeated-reads-dark.svg">
    <img alt="Two charts, headed: Agreeing reads can still be wrong. One disc, one drive, 14 tracks, cyanrip .40 and .41, 2026-12-27. First, the share of each track's reads that match AccurateRip: 100% for every track but track 3, 59%, and track 5, 0.6%. Second, track 5's 175 reads by the checksum they gave: E0036697 100 times, 6902BCF0 71, 2FD37C54 2, 4065BECC 1, and C96464AB, the one AccurateRip matches, 1." src="docs/images/repeated-reads-light.svg">
  </picture>
</p>

So the log keeps the two apart: `Secure re-read:` says whether reads agreed, and
the `AccurateRip` lines whether anyone else got the same audio. A match there is
the stronger evidence, because it comes from other people's drives. No match can
mean a bad read or another pressing of the disc. The counts are in
[the reading of that run](docs/rig-2026-12-27-178ed48/README.md), point 10.

Why trust it
------------
| What we found | See for yourself |
|---|---|
| All 199 logs of a 12-hour run on a drive pass `cyanrip -Y` | [The run of 2026-12-27](docs/rig-2026-12-27-178ed48/README.md), *Checks* |
| Every rip stopped by a signal in that run left a complete log | The same, point 7 |
| A tray opened during a rip stopped it 0.2 s after the first refused read | [The run of 2026-12-28](docs/rig-2026-12-28-178ed48/README.md), point 1 |
| The disc above holds 60 minutes of audio, and took 17 minutes to read | [Its log](tests/fixtures/evidence/rig-2026-12-27-178ed48/album/repeat-rip-2.log), each track's `Elapsed:` |
| Every change passes the whole test suite before it is merged | [The checks](https://github.com/rmccann-hub/cyanrip/actions/workflows/ci.yml), and [the tests](tests/) |
| Faults that upstream has too are written up for upstream | [The reports](docs/upstream/defect-reports.md) |
| What is still open or untested is listed | [Open items](docs/OPEN-ITEMS.md) |

**The limits:**

- Every run on a real drive has been on one model, a Pioneer BDR-209D. The test
  suite rips disc images, not discs.
- This fork has no ready-made program to download. It is
  [built from source](#compiling).
- A disc AccurateRip does not know can only be checked against itself, and the
  section above shows what that is worth.

Features
--------
 * Automatic tag lookup from the MusicBrainz database
 * Encoded and muxed via FFmpeg (currently supports flac, opus, mp3, tta, wavpack, alac, vorbis and aac)
 * Drive offset compensation and error recovery via cd-paranoia
 * [Full pregap handling](#pregap-handling)
 * [Data track ripping](#data-tracks) for mixed mode and Enhanced CDs
 * [HDCD detection and decoding](#hdcd-decoding)
 * [CD Deemphasis (TOC + subcode)](#deemphasis)
 * [Multi-disc album ripping](#multi-disc-albums)
 * [ReplayGain v2 tagging](#replaygain)
 * Able to encode to multiple formats in parallel
 * [Cover image embedding](#cover-art-embedding) in `flac`, `mp3`, `alac_mp4`, `aac_mp4` and `opus_mp4`
 * Automatic [cover art image downloading](#cover-art-downloading)
 * Reads and reports CD-TEXT, disc level and per track (fork addition)
 * Provides and automatically verifies EAC CRC32, AccurateRip V1 and V2 checksums
 * Accurate ripping verification of partially damaged tracks
 * Automatic drive offset finding

Installation
------------
**Every package and build in this section, up to *Compiling*, is upstream
cyanrip's or a distribution's, built from upstream's releases: none is this
fork's, and none reports `+platterpus`** (review C item 5.4). This fork is
built from source, by *Compiling* below, at the commit `release-manifest.json`
names for a channel: its `install` field is that commit's source archive and
its `build` field the commands. *Flatpak*, after it, builds the checkout it
runs in, so from this repository it builds this fork.

### Alpine Linux
```bash
apk add cyanrip
```

### Archlinux
```bash
pacaur -S cyanrip
```
Or use your favorite AUR installation method.

### Debian (and derivatives)
```bash
apt install cyanrip
```

### OpenSUSE
```bash
zypper install cyanrip
```

### Void Linux
```bash
xbps-install -S cyanrip
```

### FreeBSD
```bash
pkg install cyanrip
```
Or via ports: `cd /usr/ports/audio/cyanrip && make install clean`.

### NixOS
```bash
nix-env -iA nixos.cyanrip
```

### Docker
```bash
docker pull ep76/cyanrip
```

### Automated Windows builds ![upstream cyanreg/cyanrip Windows CI](https://github.com/cyanreg/cyanrip/workflows/CI/badge.svg)
**That badge and every link in this section are UPSTREAM's**, and are left here
because upstream is where the Windows builds come from. It is not a status for
this fork: `platterpus-fork` publishes no Windows build, and the badge of its
own checks is at the top of this page. A green badge on a fork's README reads as
the fork's, which is why this one says whose it is.

[Latest release Windows build](https://github.com/cyanreg/cyanrip/releases/latest/download/cyanrip-win64.exe)

[Latest Windows build](https://github.com/cyanreg/cyanrip/releases/download/nightly/cyanrip-win64-latest.exe)

If the latest build is broken, you can find older ones in the [nightly release page](https://github.com/cyanreg/cyanrip/releases/tag/nightly)

### Compiling
Complete list of dependencies:

 * Meson 0.62 or later and Python 3.11 or later, to build (`meson.build`)
 * FFmpeg 6.1 or later (libavcodec, libswresample, libavutil, libavformat, libavfilter; libavcodec at least 60.31.102, every minimum in `src/meson.build`)
 * libcdio (at least 2.1.0) and libcdio-paranoia
 * libmusicbrainz5
 * libcurl (at least 8.5.0)

Optional dependencies:

 * libqrencode (to print MusicBrainz submission URLs as scannable QR codes)
 * libchromaprint (to fingerprint tracks for [AcoustID](#acoustid))

All are available on any up-to-date Linux distribution's package repositories. The packages this repository's CI installs, which build it with every test:

 * Debian and Ubuntu: `apt-get install meson ninja-build pkg-config ffmpeg libavcodec-dev libavformat-dev libavfilter-dev libavutil-dev libswresample-dev libcdio-dev libcdio-cdda-dev libcdio-paranoia-dev libmusicbrainz5-dev libcurl4-openssl-dev libqrencode-dev`
 * Fedora: `dnf install meson ninja-build gcc pkgconf-pkg-config ffmpeg-free 'pkgconfig(libavcodec)' 'pkgconfig(libavformat)' 'pkgconfig(libswresample)' 'pkgconfig(libavfilter)' 'pkgconfig(libavutil)' 'pkgconfig(libcdio)' 'pkgconfig(libcdio_paranoia)' 'pkgconfig(libmusicbrainz5)' 'pkgconfig(libcurl)'`

`ffmpeg` is only for the tests' `ffprobe`. To compile and install on any *NIX platform:

`meson setup build`

`ninja -C build`

`sudo ninja -C build install`

That is a development build: every log it writes says `NOT a released build`. A release is the commit `release-manifest.json` names, built with that channel's `build` command, which adds `-Ddeclare_released=true` (see [Releases](#releases)).

cyanrip can be also built and ran under Windows using MinGW


### Flatpak
You can build and install with flatpak, on the freedesktop runtime 26.08.
The first 2 steps only need to be done once.

```bash
flatpak remote-add --if-not-exists --user flathub https://dl.flathub.org/repo/flathub.flatpakrepo

flatpak install -y --user flathub org.flatpak.Builder

flatpak run --command=flathub-build org.flatpak.Builder --install com.github.cyanreg.cyanrip.yaml

flatpak run com.github.cyanreg.cyanrip
```

CLI
---
This table follows the tip of `platterpus-fork`, which can be ahead of the release you run: an option marked with a fork release (`.37`) is not in an older build, and `cyanrip --version` says which you have. It is written by hand, and carries the detail `--help` leaves out; the authoritative list is P1 of `PROVIDER-CONTRACT.md`, derived from the binary's own `--help`. Each row gives an option's letter, where it has one, and its long name, which work alike: `-s 6` is `--offset 6`. Since `.37` a value may also follow `--name=` (`--offset=6`), single-letter switches may be grouped (`-NAU` is `-N -A -U`, though a letter that takes a value may not be grouped), and `--` ends the options; cyanrip takes no file arguments, so any argument after `--`, or any not starting with `-`, is refused, as is an unknown option, which names the nearest one where only one is within two letters. Arguments are optional, except `-s` on a drive: without `-s`, `-I` or `-f`, a rip there stops at `Offset is unset!` (`-s 0` rips with none), and a disc image needs no offset. By default cyanrip will rip all tracks from the default CD drive, output to flac only, enables all cd-paranoia error checking, performs a MusicBrainz lookup, and downloads and embeds the cover art if one is found.

| Argument             | Description                                                                                 |
|----------------------|---------------------------------------------------------------------------------------------|
|                      | **Ripping options**                                                                         |
| -d, --device `string` | The path or name for a specific device, otherwise uses the default device. It may also name a disc image's `.cue`, `.toc` or `.nrg` file, which needs no offset; run cyanrip from a `.toc` image's own folder, since libcdio looks for its data file from the current one (`docs/KNOWN-ISSUES.md`) |
| -s, --offset `int` | Specifies the CD drive offset in samples, the same number EAC uses. A drive needs it, `-s 0` included; a disc image does not |
| -r, --retries `int` | How many times to retry a frame/ripping if it fails (default 10). The per-frame limit is rounded up to a multiple of 5, minimum 5, because libcdio-paranoia only checks it there |
| -Z, --repeat-rips `int` | Rips tracks until their checksums match `<int>` number of times. For very damaged CDs. Refused when `-r` is too small to ever allow it (fork, `.19`) |
| --prefer-accuraterip-match | At the `-Z` repeat limit, keep the read AccurateRip matches at the highest confidence over the read made most often; with no match the rule is unchanged (fork) |
| --reread-time-limit `s` | Under `-Z`, once a track's reads have taken `s` seconds, start no further read of it: checked between whole-track reads, so the first read always runs and none is stopped mid-read; the track keeps the read the repeat limit would, and its log names the time limit. Refused without `-Z` (fork) |
| --reread-until-accuraterip `n` | Under `-Z`, an agreement on a read AccurateRip does not match, on a track it holds at confidence `n` or more, does not end the track: reading goes on until a read AccurateRip matches at `n` or more, which is kept, or until `-r` or `--reread-time-limit`, where `--prefer-accuraterip-match`'s keep rule applies. A match at frame 450 alone is no match. The `Done;` line names the agreement overruled, and so does the track's `Secure re-read:` row when a read AccurateRip matches ends the track. Refused without `-Z` (fork) |
| --keep-every-read `dir` | Under `-Z`, save every distinct read of each track, the kept one too, as `dir/NN-CRC.wav`, the bytes its EAC CRC32 covers; the folder is made if it is not there. Each read not kept has an `Other read:` line in its track block and every read is in the `--diagnostics` record either way. Refused without `-Z` (fork) |
| --read-vendor-settings | Send the drive one read-only vendor settings query, only where a row of cyanrip's table names the drive's INQUIRY vendor (so far Pioneer's settings block, READ BUFFER buffer `F4h`), and keep its reply whole in the `--diagnostics` record with PureRead's support and mode read from it. Any other drive is sent nothing more. Refused without `--diagnostics` (fork) |
| -S, --speed `int` | Asks the drive to read at this speed; without it nothing is asked. A drive may accept the request and ignore it: a Pioneer BDR-209D does (`docs/rig-2026-12-26b-quietmode/`). The log's `Speed:` is what was asked, and each track's `Extraction speed:` is what the drive did. As cyanrip exits it asks the drive for its best speed again, and `Speed at exit:` says what came of that |
| -p, --pregap `number=string` | Specifies what to do with the pregap, syntax is described below                             |
| -P, --paranoia `int` | Sets the [paranoia level](#paranoia-level), default is max, 0 disables checking completely  |
| -O, --overread | Overread into lead-in/lead-out areas, if unsupported by drive may freeze ripping            |
| --stall-secs `int`   | Seconds a frame read must stall before liveness is reported (default 10, 0 disables)        |
| --cache-probe        | Measure the drive's readback cache (off by default, costs seconds; with `-I`, measure without ripping). Builds before `.20` reported a figure about fifteen times too large, see `docs/KNOWN-ISSUES.md` |
| --measure-accurate-stream | Read one span of the longest audio track five times, each read starting a sector earlier, and compare each re-read with the first byte for byte at every shift up to 1176 samples. `Accurate stream measured:` says how many lined up, any shift, and any re-read too fast to be anything but the drive's cache. Off by default. On a Pioneer BDR-209D, 2026-12-14, 4 of 4 re-reads lined up byte for byte with the first (`docs/rig-2026-12-14-6366c07/`) (fork, `.38`) |
| -H, --hdcd | Enable HDCD decoding, read below for details                                                |
| -E, --force-deemphasis | Force CD deemphasis, for CDs mastered with preemphasis without actually signalling it       |
| -W, --no-deemphasis | Disable automatic CD deemphasis. Read [below](#deemphasis) for details.                     |
| -K, --no-replaygain | Disable ReplayGain tag generation. Read [replaygain](#replaygain) for details.              |
| -X, --no-data-tracks | Skip data tracks rather than ripping them, read [below](#data-tracks) for details           |
| --read-c2            | Read each sector with its C2 error pointers: READ CD with byte 9 = `12h`, as round 42's probe sent it. The audio is the same command's, as the read without the flag returns it; each read whose pointers flag a byte goes into the `--diagnostics` record, which the flag needs, with each flagged byte's offset, and a read the drive refuses in that form is read again without it and counted. A pointer is the drive's claim, not a byte known to be wrong. Not on a disc image, which has no C2 decoder. On a Pioneer BDR-209D, 2026-12-05, it recorded flagged bytes on two tracks of a pressed disc, and the drive refused none; on 2026-12-19 it recorded 59,080 flagged positions on a damaged disc, again with none refused, and the refused C2 reads on file are the reference disc's track 3, each beside a SATA link reset (`docs/rig-2026-12-19-b01dfff/`; `docs/KNOWN-ISSUES.md`, HW-24) (fork, `.37`) |
| --no-progress        | Draw no progress line while reading; every other line, blank ones included, is printed as before. The log never had the progress line (fork, `.37`) |
| --lock-tray          | Once the drive opens, send it PREVENT ALLOW MEDIUM REMOVAL with Prevent set, which asks it to refuse to give up the disc, and clear it on every exit cyanrip runs: a refusal, an error, the end of a rip and the stop after a first Ctrl-C. A second Ctrl-C, or a kill, sends nothing. Under the flag the header says what the lock came to once the drive opened (`Tray lock:`). Where it was held, the end of the log says what it had come to by the exit (`Lock at exit:`, from `.40`), since a press of the drive's own button can still open the tray. On Linux, from `.38`, the flag opens the drive for writing, which Linux needs before it passes the command from a process without `CAP_SYS_RAWIO`; where that open fails, the drive opens read-only as without the flag, nothing is sent, and `Tray lock:` says `not held: opening the drive for writing failed (<reason>), so the lock was not sent`. `.37`, opening read-only, printed `not held: libcdio returned "driver operation not permitted"` in every rip. **On a Pioneer BDR-209D under Linux, `.38` to `.40` print `held by cyanrip (--lock-tray)`** in every run since 2026-12-10, and a software eject is refused while the rip reads. **The lock is the drive's, and the host can take it off:** on 2026-12-19 our owner pressed the drive's own button during such a rip, the tray opened, and the record's lock state read unlocked at exit; systemd's udev answers a drive's eject request by unlocking and ejecting, which fits and is not shown (`docs/rig-2026-12-19-b01dfff/`, point 5). So on such a host the lock stops a software eject while the rip reads, and not the button; a second press, on 2026-12-26, did the same, and `.40`'s log said `Lock at exit:   NOT held` (`docs/rig-2026-12-26-9559c6f/`). A rip whose tray opens ends as a failure, exit 74. A disc image has no tray (fork, `.37`) |
| --stop-disc-at-exit  | Ask the drive to stop the disc spinning as cyanrip exits: START STOP UNIT once, with the tray left where it is. A `Disc stop:` line says what the drive answered (fork, `.38`) |
| --stop-track-file `file` | Stop reading a track once this file names its number, and go on to the next: the caller writes the number, and cyanrip never writes or removes the file. It is read where a signal's stop is checked, between frames and, from `.43`, before each read of one, at most once a second and first a second into the track, and at each `-Z` read boundary; the numbers are the runs of digits in its first 4 KiB, so `12` names track 12 alone, and a file that is not there names none. A named track keeps the read the `-Z` repeat limit's rules keep, or is left unripped, `Track N not read whole: stopped on request before a whole read finished`, when no read finished. A read the drive holds is not cut short: the stop comes when it returns. On a Pioneer BDR-209D, 2026-12-19, it stopped the damaged disc's track 18 5.7 s after the file named it, when the drive returned a frame it had held for 20 s (`docs/rig-2026-12-19-b01dfff/`). An empty name is refused, exit 64 (fork, `.39`) |
|                      | **Output options**                                                                          |
| -o, --outputs `list` | Comma separated list of output formats (encodings). Use "help" to list all. Default is flac |
| -b, --bitrate `int` | Bitrate in kbps for lossy formats, 256 by default                                           |
| --encoder-option `k=v` | Pass an option to every output's encoder, as FFmpeg names it, e.g. `compression_level=0`; repeatable, the last of a key wins, and one an encoder refuses ends the run in its words before anything is read (fork) |
| -D, --folder-scheme `string` | Directory naming scheme, see [below](#naming-scheme)                                        |
| -F, --track-scheme `string` | File naming scheme, see [below](#naming-scheme)                                             |
| -L, --log-scheme `string` | Log naming scheme, see [below](#naming-scheme)                                              |
| -M, --cue-scheme `string` | CUE file naming scheme, see [below](#naming-scheme)                                         |
| -l, --tracks `list` | Comma separated list of track numbers to rip, (default is it rips all)                      |
| -T, --sanitize `string` | Filename sanitation, default is unicode, see [below](#filename-sanitation)                  |
| --overwrite-existing | Overwrite a file this rip would write that is already there. Without it, since `.37`, a rip refuses at exit 64, naming the file: the log and the CUE sheet before anything is read, each track and cover art before any track is read, and a name that takes what its track's read returns, such as the disc's ISRC, when its file is opened (fork) |
|                      | **Metadata options**                                                                        |
| -I, --info | Only print CD metadata and information, will not rip or eject the CD                        |
| -a, --album-meta `string` | Album metadata, syntax is described below                                                   |
| -t, --track-meta `number=string` | Track metadata, syntax is described below                                                   |
| --prefer-disc-isrc   | Accepted and ignored: since `.35` a track's ISRC read from the disc is used over one given with `-t` or CD-TEXT, where it is a valid ISO 3901 code; one that is not is written to no file (fork) |
| -R, --release `int` or `string` | Sets the MusicBrainz release to use, as an index from 1 or an ID, read [below](#metadata)   |
| -c, --disc `int/int` | Tag multi-disc albums as such, syntax is `disc/totaldiscs`, read below                      |
| -C, --cover `path` or `url` | Sets cover image to embed into each track, syntax is described below                        |
| -N, --no-musicbrainz | Disables MusicBrainz lookup and ignores lack of manual metadata to continue                 |
| -A, --no-accurip | Disables AccurateRip database query and comparison                                          |
| -B, --no-acoustid | Disables AcoustID fingerprinting, read [below](#acoustid) for details                       |
| --acoustid-key `str` | AcoustID user API key, to submit fingerprints of verified rips, read [below](#acoustid)     |
| -U, --no-coverart-db | Disables Cover art DB database query and retrieval                                          |
| -m, --cover-size | Lookup cover art with max size: 250, 500, 1200, -1 (no limit, default)                      |
| -G, --no-coverart-embed | Disables embedding of cover art images                                                      |
| -J, --cue-only | Write only the CUE sheet, into the output folder, and print it; rip nothing. Incompatible with -I |
|                      | **Misc. options**                                                                           |
| -Q, --eject | Eject CD tray if ripping has been successfully completed                                    |
| -Y, --verify-log `file` | Verify that a rip log's checksum matches its contents                                       |
| --consumer `string`  | Identify the calling program in the log, recorded verbatim and not verified (fork) |
| --diagnostics `path` | Write a machine-readable JSON record, even for a run that opens no log (fork) |
| -v, -V, --version | Print version (`-V` is a fork-only alias, see below)                                    |
| -h, --help | Print usage (this)                                                                          |
| -f, --find-offset | Find drive offset (requires a disc with an AccurateRip entry)                               |


Metadata
--------
If the disc is on MusicBrainz under several releases, cyanrip lists them, and `-R` picks one, by its index in the list or its ID.

`-R` also takes the ID of a release the disc isn't attached to, such as a release whose disc isn't on MusicBrainz yet, or a pseudo-release with translated titles. The release's tracks are then matched to the disc's in order. Of a multi-disc release, the disc with as many tracks as this one is used, or the one given via `-c`. Fingerprints of such rips are never submitted to [AcoustID](#acoustid), as nothing ties the disc to the release.

In case the MusicBrainz database doesn't contain the disc information, is incomplete, or incorrect, you can manually add metadata via the -a argument for album metadata and -t argument for track metadata:

`-a album="Name":album_artist="Artist":date="2018":random_tag="Value"`

`-t 1=artist="Track Artist":lyrics="Name":random_tag="Value" -t 3=artist="Someone Else"`

All key=value pair tags must be separated by `:`. For track tags, the syntax is `-t track_number=key=value:key=value`. You need to specify the -t argument separately for each track. To use `:` or `=` inside a value, escape it with a backslash: `-t "1=title=One\: Two"`.

For convenience, if any of the first 2 metadata tags of tracks are missing a key, such as with `-t 2=some_title:some_artist:key=value`, cyanrip will automatically prepend `title=` and `artist=` such that it becomes `-t title=some_title:artist=some_artist:key=value`.
A missing key in tag 1 is always considered a title while a missing key in tag 2 is always considered artist, so either can be skipped with no effect.

The same goes for album tags, with `album=` and `album_artist=` being omitable.

For album tags, if either `artist` or `album_artist` are unset, their values will be mirrored if one is available.

The precedence of tags is Track tags > Album tags > MusicBrainz tags.


Output
------
The output encoding(s) can be set via the `-o` option as a comma-separated list. Currently, the following formats are available:

| Format name | Description                                     | Extension | Cover art embedding | Notes                                                     |
|-------------|-------------------------------------------------|-----------|---------------------|-----------------------------------------------------------|
| `flac`      | Standard FLAC files                             | `.flac`   | :heavy_check_mark:  | Default compression level 11; `--encoder-option` sets another |
| `tta`       | TTA (True Audio) files                          | `.tta`    | ⬜                  | Always uses maximum compression                           |
| `opus`      | Standard Opus files (in an Ogg container)       | `.opus`   | ⬜                  | VBR, use -b to adjust the bitrate, default is 256 (kbps)  |
| `aac`       | Standard AAC files, an ADTS stream              | `.m4a`    | ⬜                  | Use -b to adjust the bitrate, default is 256 (kbps)       |
| `wavpack`   | Standard lossless WavPack files                 | `.wv`     | ⬜                  | Default compression level 3; `--encoder-option` sets another |
| `alac`      | Standard ALAC files                             | `.m4a`    | ⬜                  | Default maximum compression; `--encoder-option` sets another |
| `mp3`       | Standard MP3 files                              | `.mp3`    | :heavy_check_mark:  | VBR, use -b to adjust the bitrate, default is 256 (kbps)  |
| `vorbis`    | Standard Ogg/Vorbis files (in an OGG container) | `.ogg`    | ⬜                  | Use -b to adjust the bitrate, default is 256 (kbps)       |
| `wav`       | Standard WAV files                              | `.wav`    | ⬜                  | 16-bit little endian signed audio, or 32-bit in HDCD mode |
| `alac_mp4`  | Standard MP4 files (with ALAC encoding)         | `.mp4`    | :heavy_check_mark:  | Default maximum compression; `--encoder-option` sets another |
| `aac_mp4`   | Standard MP4 files (with AAC encoding)          | `.mp4`    | :heavy_check_mark:  | Use -b to adjust the bitrate, default is 256 (kbps)       |
| `opus_mp4`  | Standard MP4 files (with Opus encoding)         | `.mp4`    | :heavy_check_mark:  | Use -b to adjust the bitrate, default is 256 (kbps)       |
| `pcm`       | Raw audio, 16-bits (32 under `-H`), two channel, little-endian | `.pcm` | ⬜     |                                                           |

For example, to make both FLAC and MP3 files simultaneously, use `-o flac,mp3`. Encodings are done in parallel during ripping, so adding more does not slow down the process.

To adjust the directories and filenames, read the [naming scheme](#naming-scheme) section below.


Pregap handling
---------------
By default, track 1 pregap is ignored, while any other track's pregap is merged into the previous track. This is identical to EAC's default behaviour.

You can override what's done with each pregap on a per-track basis using the `-p track_number=action` argument. This argument must be specified separately for each track.

| *action* | Description                                |
|----------|--------------------------------------------|
| default  | Merge into previous track, drop on track 1 |
| drop     | Drop the pregap entirely                   |
| merge    | Merge into current track                   |
| track    | Split into a new track before the current  |

If the pregap offset isn't available for a given track, this argument will do nothing.

Splitting off track 1's pregap, the hidden track of discs which have one, gives it its own file as track 0. As CUE sheets have no track 0, the sheet gives that file as track 1's `INDEX 00`.

cyanrip guarantees that there will be no discontinuities between tracks, unless the drop action is used to delete a pregap.


Data tracks
-----------
Mixed mode CDs and Enhanced CDs (CD-Extra) carry one or more data tracks alongside the audio. cyanrip rips those too, as raw 2352 byte sectors written to a `.bin` file next to the audio tracks, and references them from the generated CUE sheet, as `MODE1/2352`, or `MODE2/2352` for the CD-ROM XA tracks of Enhanced CDs. Sectors are read whole, with their sync pattern, header and EDC/ECC intact, so the result is what a disc image would contain rather than just the 2048 bytes of user data per sector.

Data tracks are read directly rather than through cd-paranoia, which only knows how to read audio. There is no drive offset correction: a data sector is addressed by its own header, so unlike audio it is never off by a fraction of a sector. Damaged sectors are retried as many times as `-r` allows, and a sector that never reads is written out as zeroes and counted as an error. Every sector is also checked against its EDC, as some drives return damaged sectors without reporting an error, and the log says how many matched. One that never does is kept as read, and counted as an error.

A data track's own pregap is dropped by default, as it holds no user data. Pass `-p track_number=merge` to prepend it to the `.bin` instead, which the CUE sheet will reflect. The [pregap handling](#pregap-handling) section covers the rest.

Pass `-X` to skip data tracks entirely. Since `.36` the CUE sheet leaves a skipped data track out, so it names no file the rip did not write; it used to reference a `.bin` that was never written.


Cover art embedding
-------------------
cyanrip supports embedding album and track cover art.

To embed cover art for the whole album, specify it with the `-C path` or `-C destination=path` parameter. `path` can be a URL, in which case it will be automatically downloaded.

If `destination` is a number, the cover art will be embedded only for the track with that number. Otherwise, `destination` should be a descriptor like `Front` or `Back` or `Disc`. If `destination` is omitted, `Front`, then `Back` will be used.

Cover arts which are not attached to a track will be copied to each output directory as `destination` with an autodetected extension.

If multiple cover arts are present and no track cover art is specified, only the cover art with `Front` destination will be embedded, or the first cover art specified if no `Front` exists. Otherwise, only the specified track cover art will be embedded.


Cover art downloading
---------------------
If a release ID is specified or detected, and no `Front` or `Back` cover arts were specified, a query will be made to the [Cover Art Archive](https://coverartarchive.org/) and if found, the archive cover art will be downloaded and used.


Multi-disc albums
-----------------
cyanrip supports ripping multi-disc albums in the same output folder. To enable this manually, specify the `-c` argument followed by `disc/totaldiscs` (`/totaldiscs` is optional), otherwise it'll be done automatically if the MusicBrainz tags indicate so.

The track filenames will be `disc.track - title.ext`. The logfile will be `Album name CD<disc>.log`.

As well as using the `-c` argument, you can also specify the `disc=number:totaldiscs=number` in the album/track metadata.

If each disc has a title, you should use the `discname` tag if you're manually setting tags, which is what MusicBrainz will set if available.


HDCD decoding
-------------
cyanrip can decode and detect HDCD encoded discs. To check if a suspected disc contains HDCD audio, rip a single track with `-H -l 1` and look at the log; without `-H` nothing looks for HDCD, and the log says nothing of it. A disc without HDCD will have:

```
HDCD detected: no
```

If the CD does contain HDCD audio something similar to the following will be printed:

```
HDCD detected: yes, peak_extend: never enabled, max_gain_adj: 0.0 dB, transient_filter: not detected, detectable errors: 0
```

Should a track be detected as HDCD, it would be safe to proceed decoding all of the disc. The resulting encoded files will have a bit depth of at least 24 bits.

**On a disc without HDCD, `-H` makes the file 6.02 dB quieter.** FFmpeg's
`hdcd` filter shifts every sample left by 15 bits into 32, leaving the top
bit for peak extension whether or not the disc carries HDCD, so 16-bit full
scale lands at -6.02 dBFS; nothing else about the audio changes. The log's
checksums and AccurateRip verdicts are of the read, before the filter, and
each track's `Filtered:` line says so. Use `-H` on a disc the log shows as
HDCD.


Deemphasis
----------
Old (and not so old) CDs may require deemphasis. cyanrip is able to detect such discs (using both the TOC and track subcode) and will apply a correction filter automatically.
To check whether the CD contains emphasised audio, you can simply run `cyanrip -I` and read the printout.

```
Preemphasis:      <status> <action>
```

for each track.

`status` is one of six, since `.36`, which reads the subcode's flag on every audio track: `none detected`, `none detected (TOC; subcode not read)`, `present (TOC and subcode)`, `present (TOC; subcode says none)`, `present (TOC; subcode not read)` or `present (subcode; TOC says none)`. `subcode not read` is a disc image, a drive that does not report reading the sub-channel, a read that failed, or one that answered for another track; a data track prints `none detected`.

Action may be either `(deemphasis applied)`, which applies a deemphasis filter to the audio (default), `(deemphasis forced)` which does the same, even if no preemphasis is signalled
(can be activated via the `-E` flag, or blank, which deactivates automatic deemphasis, preserving audio data as-is (activated via the `-W` flag).

The `-E` flag can be useful for some CDs, which may have been mastered with preemphasis, but don't actually signal it via the track substream properties.

An incomplete list of releases mastered with preemphasis can be found at [this wiki page](https://www.studio-nibble.com/cd/index.php?title=Pre-emphasis_(release_list)).

ReplayGain
----------
cyanrip will automatically compute ReplayGain tags and add them to all files while ripping. Note, that this requires to hold all **compressed** audio data for the entire CD in RAM while ripping, which may be from 300 to 600 megabytes, depending on the output used. Low-power and low-RAM devices can turn this off via the `-K` switch, along with [AcoustID](#acoustid) fingerprinting via `-B`, which needs the same. The album's tags are known only once its last track is read. From `.42` each track's file is written as soon as the track is ripped, and again at the end with those tags: whole, beside the first and under a name ending in `.part`, which then takes the first one's place. So a rip that is killed outright keeps the tracks it had finished, which until then it lost, and the disk needs room for one more track than the album. With `-K`, and `-B` too in a build that has AcoustID, each track is written once, as it is read.

Measured on this fork on 2026-11-26, from the source of `+platterpus.35`: ripping a 74-minute disc image of white noise to FLAC, the worst case at 725 MB of output, peaked at 905 MiB resident at the defaults and 162 MiB with `-K` (`ru_maxrss` of the cyanrip process). Music compresses further than noise, so it needs less.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/replaygain-memory-dark.svg">
  <img alt="Peak memory for a 74-minute disc image ripped to FLAC: 905 MiB at the defaults, 162 MiB with -K." src="docs/images/replaygain-memory-light.svg">
</picture>

The tags generated are ReplayGain 2.0 compliant, which is backwards-compatible with ReplayGain 1.0. The **true peak** value is calculated and used.

AcoustID
--------
When built with libchromaprint, cyanrip computes an [AcoustID](https://acoustid.org/) fingerprint of every audio track while ripping. Like `fpcalc` and MusicBrainz Picard, it fingerprints the first 2 minutes of each track.

If the whole disc checks out, the fingerprints are submitted to AcoustID, each linked to its MusicBrainz recording. Every audio track must be accurately ripped according to AccurateRip, and must have a MusicBrainz recording within 30 seconds of the track's length. Submitting needs your own user API key, found on your [AcoustID account page](https://acoustid.org/api-key) and given via `--acoustid-key` (long-only on this fork, where `-k` was `--stall-secs` until 2026-10-12 and is now given to nothing) or, kept out of the process list that any user of the machine can read, the environment variable `CYANRIP_ACOUSTID_KEY`, less any trailing space or line break; the flag wins when both are given. Nothing is submitted without it. The key is never written to the log, stdout or the diagnostics record: `Invoked as:` shows `[withheld]` in its place, after the flag and wherever else its value appears. A misspelt flag is refused, and every argument after one cyanrip refuses is withheld too, as is the value of a refused `--flag=value`, since nothing read them to know which is the key.

Otherwise, the fingerprints are saved in the files' tags instead, in the same tag Picard uses: `ACOUSTID_FINGERPRINT`, or `TXXX:Acoustid Fingerprint` for MP3. Picard submits a fingerprint it finds there, rather than computing it again. MP4 based outputs don't get the tag, as FFmpeg can't write freeform iTunes tags.

Whether to submit or tag is only known once the whole disc is ripped, so like ReplayGain, this holds the compressed audio in RAM until the end. `-B` disables fingerprinting.


Fork differences
----------------
`platterpus-fork` exists to feed [Platterpus](https://github.com/rmccann-hub/Platterpus),
which parses this program's log as an archival record. That makes the log an
interface, so the fork's additions are mostly *reporting* rather than behaviour,
and it never renumbers upstream's version.

```mermaid
flowchart LR
    up["cyanreg/cyanrip<br/>upstream"]
    fork["platterpus-fork<br/>this repository"]
    app["Platterpus<br/>desktop app"]
    up -- "its changes, merged in" --> fork
    fork -- "defect reports" --> up
    fork -- "the log, the CUE sheet and exit codes" --> app
    app -- "test runs on a real drive" --> fork
```

### Which build you have

`cyanrip --version` prints upstream's version with this fork's release after it:
`cyanrip 0.9.4-rc2+platterpus.14 (platterpus-fork-g3e01bb3)` is upstream's
0.9.4-rc2, fork release 14, at commit `3e01bb3`. That is an example; the newest
releases are at the top of this page and in `release-manifest.json`.

- **To tell it from upstream,** look for `platterpus-fork` or `+platterpus.`:
  upstream's version alone fits both.
- **To tell which of two builds is newer,** compare `release_seq` in
  `release-manifest.json`, never the version text. The part that counts up is
  SemVer build metadata, which the specification says to ignore in ordering.

### What behaves differently

**This list is kept by hand and names the main ones**; the complete, dated
record is `Changelog.md`, and the defects found here that upstream still has are
in `docs/upstream/defect-reports.md`.

#### Reading the disc

 * **Disc images rip correctly at the default paranoia level.** Upstream sets
   paranoia's cache model to 1 sector for image drivers; because that size is
   also the read chunk size, the verification logic is left no overlap and
   returns one correct sector followed by silence. This fork uses 16. Real
   drives are unaffected either way, and `-P 0` is byte-perfect on both.
 * **`-r` is rounded up to a multiple of 5 for the per-frame limit**, because
   libcdio-paranoia checks the limit only there: upstream's `-r 3` never returns
   on an unreadable sector. The `Retry limit:` line says both numbers when they
   differ. **`-Z N` with an `-r` too small to let it converge is refused** at
   argument parsing, with the `-r` that would work.
 * **Read liveness while a frame read is blocked.** A single frame read can sit
   inside libcdio-paranoia for minutes on a damaged sector, and until it returns
   the rip prints nothing -- indistinguishable, from outside, from a wedged
   process. A watchdog thread reports the outstanding read to stdout while it is
   blocked. It is a thread and not a paranoia callback because a drive grinding
   on a bad sector blocks inside one SCSI command, where paranoia never calls
   back; the callback version shipped in r2 and was silent through two real
   three-minute stalls. **`--stall-secs`** sets the threshold in seconds (default
   10, 0 disables). These lines go to stdout only; the count of stalls and the
   longest one reach the log as `Read stalls:`.
 * **`--cache-probe`** (`-x` until 2026-10-12) measures the drive's readback
   cache at rip time, on the disc in the drive. Off by default because it costs seconds of drive time, and it refuses
   to report a number for a disc image, which has no cache to measure. It has
   run on hardware (`-x -I` on 2026-08-25, `-x` ripping on 2026-09-11). Up to
   `.19` **the number it reported was wrong by roughly fifteen times**:
   `cd-paranoia -A` measured 137 to 140 sectors on the drive reported as *at
   least 2048*. `.20` fixed the calibration (`394ab17`); on one drive it has since reported
   `128 to 255 sectors` beside `cd-paranoia -A`'s figure. Every run, with its
   figures, is a row of the cache table in `docs/KNOWN-ISSUES.md`, and the
   mechanism is there too; do not cite a figure from `.19` or earlier.

#### Stopping and failing

 * **A signal stops a rip with a complete, checksummed record.** SIGINT and
   SIGTERM, and from `.20` SIGHUP, end the read, write the completion footer
   naming the signal, the `Log FUN512:` checksum and the `--diagnostics` record. Upstream
   handles only SIGINT, and logs from inside its signal handler, which can
   deadlock. SIGQUIT and SIGKILL still end the process with no footer, and
   SIGPIPE does not stop it at all: libneon, linked through libmusicbrainz5,
   ignores SIGPIPE process-wide, so a caller that stops reading keeps the rip
   running. From `.39` the handlers stay installed: a second SIGTERM or SIGHUP
   during a stop asks the same stop, which still writes its footer and record,
   and only a second Ctrl-C quits at once. Upstream's handler is one-shot in
   its own build, so a second Ctrl-C kills it by the signal (upstream report
   40 in `docs/upstream/defect-reports.md`).
 * **A rip that is killed outright keeps the tracks it had finished** (`.42`).
   ReplayGain's album tags are known only at the end, so upstream writes every
   file then, and a SIGKILL before it leaves them all empty. Here each file is
   written when its track is ripped and again with those tags
   ([ReplayGain](#replaygain)).
 * **The completion footer is written on the abort paths too**: upstream's
   `goto end` skips it on every one. A process killed outright still leaves
   none, above.
 * **Log and cue files are line-buffered**, so a cancelled rip leaves a partial
   record rather than an empty file.

#### Audio, tags and AccurateRip

 * **`-H` with de-emphasis applies both**, and `(deemphasis applied)` is printed
   only when it happened. Upstream's filter string is a ternary cascade that
   drops de-emphasis under `-H`. `media` is tagged `CD` under `-H`, not `HDCD`.
 * **`-a`/`-t` values keep apostrophes and colons**, and an invalid UTF-8 byte
   no longer truncates a name.
 * **AccurateRip**: an interrupted track is left out of the tally, an
   `AccurateRip 450` lookup compares only 450 checksums, and the disc-level
   `AccurateRip:` line can read `mismatch` or `not found` as well as `found`.
 * **Tag keys are written in capitals**, with `DISCTOTAL` beside `TOTALDISCS`
   (`.19`).

#### The command line

 * **`-V` is accepted as an alias for `--version`.** Upstream moved this flag
   from `-V` to `-v` when it replaced getopt with genopt after 0.9.3, which
   makes any caller probing with `-V` see exit 1 and a parse error -- which
   reads as "not installed" rather than "flag renamed". **Do not "prefer
   `--version`" either**: builds before genopt use plain `getopt()` with no long
   options and reject `--version` outright. Across stock builds `-V` and
   `--version` are exactly complementary, so a probe that must work on both
   needs both; this fork accepts `--version`, `-v` and `-V`. The measured matrix
   is `PROVIDER-CONTRACT.md` P6.

### What the log adds

P2 of `PROVIDER-CONTRACT.md` is the complete list, derived from the source.

 * `Handshake:` and `Consumer:`, saying which agreed pair a rip came from; a
   build not configured with `-Ddeclare_released=true`, or built from a dirty
   tree, says `NOT a released build`, whatever the round's state
 * CD-TEXT, disc level and per track, kept verbatim and separate from the
   metadata dictionaries. It fills metadata only where nothing else claimed it:
   user `-a`/`-t` > MusicBrainz > CD-TEXT > defaults.
 * Per-track paranoia status counters. **Under `-Z` a track's counters describe
   its last read, while the disc totals sum every read**, so the two agree only
   when every track was read once; the `Scope:` line says so on a rip where
   they cannot agree.
 * Pregap provenance per track (`Pregap source:`), distinguishing `none` from
   `unknown (reason)`; what the sub-channel search saw (`Pregap search:`); and,
   where it left one sector undecided, or up to four from `.41`, what reading
   them again came to (`Pregap re-read:`, `.38`). From `.40` that can decide the sector from reads
   one bit from passing their check, and says so: on one drive it settled a
   pregap `.39` left as `94 or 95 frames (undecided)`
 * `-Z` convergence per track (`Secure re-read:`), the repeat loop's checksum
   printed as the track's EAC CRC32, and per-track extraction speed and elapsed
   time
 * `Final tags:`, how many of the files that can hold them were given the tags
   known only at the end (`.42`)
 * `Encoder:`, naming the libavformat/libavcodec that wrote the audio;
   `Encoder errors:` and `Partial files:`, counting whole tracks encoded and
   partial files left
 * `Cache model:`, reporting the size paranoia models and whether the drive's
   cache was probed (`not probed`, `probed separately` under `--cache-probe`, or
   `disc image, no drive cache`) -- deliberately not phrased as a cache defeat
 * `Retry limit:`, `Read stalls:`, and on an interrupted rip `Interrupted at:`
 * `Sample peak level:`, `True peak level:`, `Integrated loudness (R128):` and
   `Loudness range (R128):`
 * `Recordable:`, from the drive's current profile and, from `.39`, the disc's
   own ATIP where it answers one; `Read libraries:`, the libcdio and
   libcdio-paranoia loaded at run time (`.39`); and, under their flags,
   `Tray lock:`, `Lock at exit:`, `Speed at exit:`, `Disc stop:` and
   `Accurate stream measured:`

`PROVIDER-CONTRACT.md` is generated from the source and the built binary by
`tools/gen-provider-contract.py`, and documents every flag, every stable log
line, the exit codes and the full error-message inventory. Regenerate it rather
than editing it.

### Development

Build and test with `meson setup build`, `ninja -C build` and
`meson test -C build`. The suite needs no CD drive: it rips disc images
through libcdio's image drivers. `CLAUDE.md` holds the rules every change to
this fork follows, `.github/workflows/ci.yml` and `macos.yml` are its CI, and
`docs/DEPENDENCIES.md` lists what the build and the tools need.

### Releases

A release is the commit `release-manifest.json` names for a channel, `stable`
or `beta`, with the commands that build it, and a consumer pins that commit.
Order releases by `release_seq`, never by the version string.
`docs/release-ledger.tsv` records each one.

- **`beta`** is the newest release, under review in a round with Platterpus
  until that round closes.
- **`stable`**, the default channel, is a release a closed round approved,
  moved there on the owner's word.
- How a release is cut is in `docs/handshake/README.md`, *Cutting a release*.

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | A failure no class below names; the output says which |
| `64` | An argument refused, or a flag this build lacks |
| `74` | The disc or drive failed: no device, unopenable, TOC unreadable, medium changed |
| `128 + N` | Stopped by signal N, after the log and its footer were written |

`-Y` (`--verify-log`) has its own: `0` the footer matches, `2` it does not
(modified), `3` no footer (incomplete, not a tamper claim), `4` content after
the footer, `5` unreadable. P4 of `PROVIDER-CONTRACT.md` derives them all
from the source.

### When something fails: what to keep

Run the same command again with `--diagnostics report.json` added. The file is
written on every exit cyanrip runs, a failure before any log exists included,
and holds the messages, what the drive answered about itself, and, from `.40`,
the operating system and the versions of libcdio and libcdio-paranoia. With the
rip's log, where there is one, that is what a report needs. For a drive cyanrip
has not met, `cyanrip -I --diagnostics report.json` with a disc in it reads what
the drive declares and rips nothing.

**Read it before you share it.** It holds the command as typed, folder names
included, and the drive's raw answers, among them its serial number on most
drives (GET CONFIGURATION, feature `0108h`).

**Send it to https://github.com/rmccann-hub/Platterpus/issues**, whether or not
you use Platterpus, and say it is about cyanrip: this repository takes no issues
of its own. In Platterpus, **Help → Report a problem** gathers the files for you.
A security weakness goes the private way `SECURITY.md` gives, not there.

### Documentation

- `man cyanrip`, generated from `--help` (`cyanrip.1`).
- `Changelog.md`: what each fork release changed.
- `PROVIDER-CONTRACT.md`: every flag, log line and message, derived.
- `docs/README.md`: a map of `docs/`, and which files are current.
- `docs/OPEN-ITEMS.md`: everything still open.
- `docs/OWNER-GUIDE.md`: running a test on the rig and sending the results.
- `docs/handshake/README.md`: the rounds with Platterpus, and the procedures.

### Security

Report a vulnerability privately, as `SECURITY.md` says.

### License

LGPL-2.1-or-later, as upstream's (`LICENSE.md`). A built binary links libcdio
and libcdio-paranoia, both GPL-3.0-or-later, so it is subject to the GPL's
terms too (`docs/DEPENDENCIES.md`).

Paranoia level
--------------
cyanrip can apply four levels of `cdparanoia` error detection and correction:

| Argument         | Description                   | Purpose                                                                           | `cdparanoia` CLI equivalent |
|------------------|-------------------------------|-----------------------------------------------------------------------------------|-----------------------------|
| -P `0` or `none` | Disabled                      | Fastest ripping with no error correction                                          | -Z                          |
| -P `1`           | Overlapped reads              | Correct errors when optical drives skip sectors while reading audio discs         | -Y                          |
| -P `2`           | Overlapped and verified reads | Re-read sectors to correct for optical drives that supply inconsistent audio data | *n/a*                       |
| -P `3` or `max`  | All paranoia features         | At present, same as `-P 2`, but includes future `cdparanoia` improvements         | *default*                   |


Paranoia status count
---------------------
At the end of the ripping process, cyanrip will print and log a summary of cdparanoia's status during ripping. This can be used to estimate the disc/drive's health.

An idealized disc and drive will only log `READ: $number$` and nothing else. This happens while ripping from a file. In general `READ`/`VERIFY`/`OVERLAP` are normal and will happen when
ripping a brand new CD with a new drive. `FIXUP_EDGE`/`FIXUP_ATOM` usually happen if cdparanoia is somewhat struggling, but both are recoverable and lossless. `FIXUP_DROPPED`/`FIXUP_DUPED`
indicate more severe errors, but are still recoverable and lossless, though a hard read error will often follow. `READERR` indicates that cdparanoia gave up after all retries and
outputted zeroes for all samples it couldn't recover.


Naming scheme
-------------
cyanrip supports highly flexible naming schemes via a custom syntax. You can extensively customize how all files and directories are named.

The default naming scheme for albums is `Album name [Format]` if the `releasecomment` tag is empty or `Album name (Release comment) [Format]` if it isn't.
For tracks, its `Track number - Track title.Extension` if there's a single disc in the album or `Disc Number.Track number - Track title.Extension` if there are multiple.
The log file will be named `Album name.log` in each of the output folders unless there are multiple CDs in the album, in which case it'll be `Album name CD1.log` for the first CD and so on.

If you would like something different, read on. If for a one-off you'd like to specify a different directory name, you can just use `-D Directory` and not read further.

The syntax is as follows: everything not inside `{` or `}` tags gets copied as-is unconditionally.
Everything inside `{` or `}` tags is interpreted: if what's inside the tags matches a metadata key,
the tag along with its outer brackets is replaced as-is. Otherwise only the tag brackets are removed and what's inside is copied literally.

Conditions are possible and must follow this syntax: `{if #token1# != #token2#album name is |album|}`. Condition tokens must be wrapped in `#` tags, and both must exist.
In between the 2 tokens must be either `>` or `<` or `==` or `!=`. If any of the tokens inside the `#` tags matches a metadata key, it is replaced with a value, otherwise its taken literally (so if the `album` tag exists, `#album#` resolves to the album name, otherwise to just `album`).

If the condition is a direct comparison (`==` or `!=`), then the 2 tokens are compared as strings. If arithmetic comparison is used and the 2 tokens are integers, they're compared arithmetically.

If an arithmetic comparison is used when both tokens are strings, the result of `strcmp` is used. If only one is a string, its pointer (always above 0, __unless__ the token did not match a metadata key, in which case 0) is used.

If the condition is true, everything after the last token's `#` is copied, with any metadata tags there wrapped with `|`. Otherwise, nothing is copied. Braces don't nest: inside a condition, a tag is written as `|year|`, never as `{year}`, and cyanrip refuses schemes which try.

Examples are easier to understand, by default the folder value of `{album}{if #releasecomment# > #0# (|releasecomment|)} [{format}]` is used. This resolves to `Album [FLAC]` if there's nothing in the `releasecomment` key, or `Album (Release comment) [FLAC]` if there is.

The default track file name syntax is: `{if #totaldiscs# > #1#|disc|.}{track} - {title}`. So this resolves to `1 - Title.flac` if there's a single CD, or `1.1 - Title.flac` if there are more than 1 CDs and you're ripping the first one.

The track number is only zero-padded to the number of digits the disc's track count needs: `1` on a disc of 9 tracks, but `01` on one of 12. For two digits regardless, use `{if #tracktotal# < #10#0}{track}`.

A useful example is to have separate directories for each disc: `-D "{album}{if #totaldiscs# > #1# CD|disc|} [{format}]" -F "{track} - {title}"`.

Characters a file name can't hold are replaced in the literal text of a scheme too, except for the drive letter of an absolute Windows path, as in `-D "D:/Music/{album}"`. Use `/` to separate directories.

Whitespace at the edges of every path component, and between the file name and its extension, is trimmed. Conditional bodies containing spaces (like the example above, when used as its own subdirectory) would otherwise leave dangling spaces on one of their branches.

Besides any tags given via `-a` and `-t`, these metadata keys are available:

| Key | Value |
|-----|-------|
| `album`, `album_artist`, `date`, `releasecomment` | The release's, from MusicBrainz |
| `year` | The year part of `date` |
| `label`, `catalognumber`, `barcode`, `country`, `packaging`, `releasestatus` | The release's, from MusicBrainz |
| `disc`, `totaldiscs`, `discname` | The disc's position in the release, and its title if it has one |
| `track`, `tracktotal` | The track's number (padded as described above), and the disc's track count |
| `title`, `artist`, `isrc` | The track's |
| `mbid`, `musicbrainz_trackid` | The track's MusicBrainz recording ID, the latter being the tag taggers and players read it from |
| `musicbrainz_albumid`, `musicbrainz_discid`, `cddb`, `disc_mcn` | The release and disc IDs, and the barcode the disc itself carries |
| `format` | The output format, e.g. `FLAC` |

The ripping log name and location can be modified via the `-L` argument. By default its set to `{album}{if #totaldiscs# > #1# CD|disc|}`, which resolves to `Album name.log` for 1 CD and `Album name CD1.log` if there are multiple CDs and you're ripping the first.


Filename sanitation
-------------------
If invalid symbols are found in a file or a folder, such as `:` or `/`, the symbol is by default substituted with a unicode lookalike, such as `∶` or `∕` respectively. If this is undesirable, this can be overridden via the `-T simple` argument. This will replace all invalid symbols with `_`. `-T os_simple` passes through what the operating system allows, as `-T os_unicode` below does, and writes `_` for the rest. Two things are substituted in every mode, because a CUE sheet has no way to write them in a file's name: a quotation mark, so a title like `"Heroes"` gives a file `“Heroes”`, or `'Heroes'` in the simple modes, and a line break or other control character in a tag. In the `os_` modes a quotation mark in what `-D` itself says is kept, so that the rip goes into the folder named.
In case you're on an operating system with more liberal allowance on filenames, you can use the `-T os_unicode` option to allow symbols like `:` not supported on Windows to be passed through. Note that this will make files like these not accessible on Windows, unless renamed, so use this only if you're sure.


CUE sheet
---------
cyanrip will generate a CUE sheet from which a byte-exact duplicate of the disc can be made. By default, pregaps are kept in the CUE sheet as being appended to the previous track (except for the first track, where the pregap is dropped and signalled as silence). This is referred to as "noncompliant" by [hydrogenaudio](https://wiki.hydrogenaud.io/index.php?title=Cue_sheet#Multiple_files_with_gaps_.28Noncompliant.29).

Data tracks are referenced as `BINARY` files holding `MODE1/2352` or `MODE2/2352` sectors, unless skipped with `-X`, in which case the CUE sheet leaves the track out (since `.36`; it used to name a file that isn't there).

Custom changes in the way pregaps are handled will be reflected in the CUE file. For example, dropping a pregap will signal [silence](https://wiki.hydrogenaud.io/index.php?title=Cue_sheet#Multiple_files_with_gaps_left_out) in the CUE sheet. Appending a pregap to the track will accordingly mark the track as [having two audio indices](https://wiki.hydrogenaud.io/index.php?title=Cue_sheet#Multiple_files_with_corrected_gaps).


Links
=====
You can talk about the project and get in touch with developers on:
 - IRC: **`#cyanrip`** on the [Libera.Chat](ircs://irc.libera.chat:6697) network
  - [Libera.Chat’s guide on how to connect](https://libera.chat/guides/connect)
    - Or use the [Kiwi web client](https://kiwiirc.com/nextclient/irc.libera.chat/?#cyanrip)
