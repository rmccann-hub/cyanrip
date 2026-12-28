/*
 * This file is part of cyanrip.
 *
 * cyanrip is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 2.1 of the License, or (at your option) any later version.
 *
 * cyanrip is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public
 * License along with cyanrip; if not, write to the Free Software
 * Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA
 */

#pragma once

#include <stddef.h>
#include <stdint.h>

/* What the drive's MMC capabilities page (mode page 2Ah) declares about
 * accurate stream, byte 5 bit 1, "CD-DA Stream is Accurate". It is the
 * drive's own declaration, read once before ripping; nothing here measures
 * whether a stream is in fact accurate, and the log line says so. */
enum CripAccurateStream {
    CRIP_ACCURATE_STREAM_IMAGE = 0,  /* a disc image: no drive to ask */
    CRIP_ACCURATE_STREAM_UNREADABLE, /* MODE SENSE failed, or no page 2Ah in its reply */
    CRIP_ACCURATE_STREAM_SUPPORTED,
    CRIP_ACCURATE_STREAM_UNSUPPORTED,
};

/* Reads a MODE SENSE (10) reply: the 8-byte mode parameter header, any block
 * descriptors it declares, then the pages. Returns SUPPORTED or UNSUPPORTED
 * from page 2Ah, or UNREADABLE when the reply is too short to hold byte 5 of
 * that page, or holds no page 2Ah at all. Pure, so it is tested on built
 * replies; the read itself needs a drive. */
enum CripAccurateStream crip_accurate_stream_parse(const uint8_t *buf, size_t len);

/* The value of the `Accurate stream:` line, as round 32 lap 1 S19 proposed it. */
const char *crip_accurate_stream_text(enum CripAccurateStream s);

/* --MEASURE-ACCURATE-STREAM: WHETHER THE DRIVE'S READS LINE UP, MEASURED
 * (Platterpus's ask P3, for .38). `Accurate stream:` is what page 2Ah
 * declares; this reads the disc. One span of audio is read
 * CRIP_STREAM_READS times, each read starting a sector earlier than the one
 * before it, and each later read is compared byte for byte with the first
 * where the two overlap. A drive whose stream is accurate returns every
 * sector's bytes at the same place in each read; one whose stream is not
 * returns them shifted by some samples between reads, which is the jitter
 * libcdio-paranoia's overlap matching exists to absorb. EAC's Detect read
 * features tests the same property; its method is not published, and
 * nothing here claims to be it.
 *
 * THE READ IS THE ONE A RIP MAKES, WITHOUT PARANOIA: cdio_read_audio_sectors(),
 * which libcdio-paranoia's cdda layer calls for every read (read_blocks(),
 * lib/cdda_interface/cddap_interface.c:89 at libcdio-paranoia
 * release-10.2+2.0.1, db4dfff), and which on Linux is READ CD (BEh) with the
 * CD-DA sector type (libcdio 2.1.0 lib/driver/read.c:131-146,
 * lib/driver/gnu_linux.c:908-918, lib/driver/mmc/mmc.c:1224-1250). Raw:
 * nothing is corrected or retried. One command per read, of
 * CRIP_STREAM_READ_SECTORS, the most those two comments say libcdio reads
 * in one; cache_probe.c's PROBE_CHUNK_SECTORS for the same reason.
 *
 * THE CACHE. A read the drive serves from its cache returns the bytes of an
 * earlier read, so it would line up whatever the drive's stream does.
 * Before each read, `flush_sectors` sectors are read just past the span, in
 * commands of the same size, so each read of the span is a seek back to it;
 * libcdio-paranoia's model of a drive's cache takes a backseek to flush it,
 * and a sector the reads have moved more than the model's size past to be
 * out of it (cdrom_cache_update(), lib/paranoia/paranoia.c:2573-2596, and
 * CACHEMODEL_SECTORS, 1200, lib/paranoia/p_block.h:34, at the same tag);
 * cyanrip passes the model's size, which it leaves at 1200 for a drive. A
 * drive whose cache holds more can still serve a read from it, and that
 * read is then faster than any seek: a re-read under
 * CRIP_STREAM_CACHED_BELOW_US, cd-paranoia's
 * MIN_SEEK_MS (paranoia.c:114) as CRIP_CACHE_HIT_BELOW_US in cache_probe.h
 * is, is counted as from the cache and not compared. A slower read is not
 * proved to have come off the disc: a slow bus can make a cached read slow.
 *
 * WHAT IT CANNOT SHOW. Shifts are whole stereo samples of 4 bytes, up to
 * CRIP_STREAM_MAX_SHIFT either way; a drive that shifts by part of a sample
 * or further reads as matching at no shift. Audio that matches itself at
 * more than one shift, digital silence or a signal repeating exactly,
 * places nothing, and is counted as such. Every read is measured against
 * the first, so a drive that returns all five shifted alike, its read
 * offset among them, lines up: accurate stream is the reads agreeing, not
 * their absolute position. Run on no drive yet: drive I/O, verified here
 * only on synthetic reads (tests/accuratestream.c) and on an image taken for
 * a drive (tests/imagecap.c). */
#define CRIP_STREAM_READS           5
#define CRIP_STREAM_READ_SECTORS    25
#define CRIP_STREAM_SECTOR_BYTES    2352  /* CDIO_CD_FRAMESIZE_RAW, asserted in cyanrip_main.c */
#define CRIP_STREAM_MAX_SHIFT       1176  /* samples either way: two sectors */
#define CRIP_STREAM_MIN_OVERLAP     (16 * CRIP_STREAM_SECTOR_BYTES)
#define CRIP_STREAM_CACHED_BELOW_US 6000  /* CRIP_CACHE_HIT_BELOW_US, asserted in cyanrip_main.c */
#define CRIP_STREAM_READ_STOP       1     /* a read callback's answer: a signal stopped the run */

enum CripStreamMatch {
    CRIP_STREAM_MATCH_NONE,  /* the bytes agree at no shift in the range */
    CRIP_STREAM_MATCH_ONE,   /* at exactly one shift, in *shift */
    CRIP_STREAM_MATCH_MANY,  /* at more than one, which places nothing */
};

/* Where a later read lines up with the first. `ref` holds `sectors` sectors
 * read from `ref_lsn`, `got` as many read from `got_lsn`. At a shift s, in
 * samples, `got`'s byte j is taken to be the disc's byte
 * got_lsn * 2352 + 4 s + j, and `ref`'s byte i the disc's ref_lsn * 2352 + i:
 * s > 0 says the later read's audio started s samples later on the disc than
 * the first read's would have for the same LSN. Every s from -max_shift to
 * max_shift whose overlap holds `min_overlap` bytes or more is tried, and
 * matches when every byte of that overlap agrees. Sets *shift only for
 * CRIP_STREAM_MATCH_ONE. Pure. */
enum CripStreamMatch crip_stream_compare(const uint8_t *ref, int32_t ref_lsn,
                                         const uint8_t *got, int32_t got_lsn,
                                         int sectors, int max_shift,
                                         size_t min_overlap, int *shift);

enum CripStreamMeasureState {
    CRIP_STREAM_MEASURE_NOT_ASKED = 0, /* the flag not given: no line */
    CRIP_STREAM_MEASURE_IMAGE,         /* a disc image: no drive to measure */
    CRIP_STREAM_MEASURE_NO_ROOM,       /* no audio track holds need_sectors */
    CRIP_STREAM_MEASURE_NO_MEMORY,
    CRIP_STREAM_MEASURE_READ_FAILED,   /* failed_lsn, failed_sectors, failed_rc */
    CRIP_STREAM_MEASURE_STOPPED,       /* a signal stopped the run between reads */
    CRIP_STREAM_MEASURE_ALL_CACHED,    /* every re-read faster than a seek */
    CRIP_STREAM_MEASURE_DONE,
};

typedef struct CripStreamTrack {
    int32_t first;  /* the track's first and last sector, as the rip reads it */
    int32_t last;
    int audio;      /* 0 for a data track, which READ CD of CD-DA cannot read */
} CripStreamTrack;

typedef struct CripStreamMeasure {
    enum CripStreamMeasureState state;
    int32_t span_lsn;      /* where the first read starts; read k starts k sectors before */
    int32_t flush_lsn;     /* where each read's flush starts, just past the span */
    int flush_sectors;     /* read there before each read of the span */
    int need_sectors;      /* the audio track length the layout needs */
    int compared;          /* re-reads compared with the first */
    int lined_up;          /* of them, matching it at shift 0 alone */
    int no_match;          /* matching it at no shift in the range */
    int ambiguous;         /* matching it at more than one */
    int cached;            /* re-reads faster than a seek, not compared */
    int nb_shifted;
    int shift[CRIP_STREAM_READS - 1];   /* each shifted re-read's, in samples, in order */
    int64_t read_us[CRIP_STREAM_READS]; /* each read of the span, -1 where not timed */
    int32_t failed_lsn;
    int failed_sectors;
    int failed_rc;              /* libcdio's driver_return_code_t */
    const char *failed_rc_text; /* cdio_driver_errmsg() of it, set by the caller */
} CripStreamMeasure;

/* Lays the reads out in the longest audio track, the first of equals, so
 * that the span and the sectors read past it lie inside it, centred: sets
 * span_lsn, flush_lsn, flush_sectors and need_sectors and returns 1, or sets
 * the state to CRIP_STREAM_MEASURE_NO_ROOM and returns 0 when no audio track
 * holds need_sectors, CRIP_STREAM_READS - 1 + CRIP_STREAM_READ_SECTORS +
 * flush_sectors. Pure. */
int crip_stream_plan(CripStreamMeasure *m, const CripStreamTrack *tracks,
                     int nb_tracks, int flush_sectors);

/* One read: `sectors` sectors from `lsn` into `buf`, and, where `us` is not
 * NULL, how long it took in microseconds, -1 if it could not be timed.
 * Returns 0, CRIP_STREAM_READ_STOP, or libcdio's negative return. */
typedef int (*CripStreamRead)(void *opaque, uint8_t *buf, int32_t lsn,
                              int sectors, int64_t *us);

/* The reads, on a plan crip_stream_plan() laid out, then the comparisons;
 * sets the state and the counts. Every read goes through `read`, so the
 * whole of it runs on synthetic reads. Allocates and frees its own
 * buffers. */
void crip_stream_measure(CripStreamMeasure *m, CripStreamRead read_fn, void *opaque);

/* The value of the `Accurate stream measured:` line, printed under
 * --measure-accurate-stream below `Accurate stream:`. Writes into buf, which
 * 512 bytes always holds, and returns it. Pure. */
const char *crip_stream_measured_text(char *buf, size_t size,
                                      const CripStreamMeasure *m);

/* Whether the drive reports the disc as recordable, from its current
 * profile (GET CONFIGURATION): CD-ROM is pressed, CD-R and CD-RW were
 * written. It is the drive's report of the medium, not a judgement of the
 * disc; Platterpus's F9 asked for it as a tri-state. */
#define CRIP_PROFILE_IMAGE      (-1)  /* a disc image: no drive to ask */
#define CRIP_PROFILE_UNREADABLE (-2)  /* GET CONFIGURATION failed */

/* Reads a GET CONFIGURATION reply's feature header: bytes 0-3 the length of
 * what follows them, bytes 6-7 the drive's current profile, which MMC defines
 * there for this purpose. Returns that profile, or CRIP_PROFILE_UNREADABLE when
 * the reply is too short to hold it. Pure, so it is tested on built replies.
 *
 * Not libcdio's mmc_get_disctype(), which searches the profile list for one
 * with its current bit set: its loop stops one descriptor short of the list's
 * end, so a drive that lists CD-ROM last never answers, and it returns
 * success with its 0xffff placeholder whether or not it found one (the same
 * at 2.1.1, 2.3.0, 2.4.0 and master 68ea374). The rig's BDR-209D gave 0xffff
 * in all 38 logs of round 36's runs (our round 36 lap 8 S4). */
int crip_current_profile_parse(const uint8_t *buf, size_t len);


/* The `Speed:` value: `speed` is -S's (0 when not given), `is_image` that
 * the device is a disc image, and `failed` that libcdio could not set the
 * speed. Without -S nothing asks the drive whether it can change speed; with
 * it, a speed that could not be set reads at the drive's own speed and says
 * so, and an image has no speed to set (our round 36 lap 12 S11 (a) and
 * round 37 lap 1 S8, accepted by Platterpus's round 36 lap 13 S5 and round
 * 37 lap 2 S6). A speed that was taken says it was asked, not that it is the
 * speed: the BDR-209D accepts 4x and reads on as it was, so `4x` alone said
 * what no one had seen (US-89; our round 48 lap 3 S18, Platterpus's lap 4
 * S8). Writes into buf and returns it. */
const char *crip_speed_text(char *buf, size_t size, int speed, int is_image,
                            int failed);

/* The `C2 errors:` value, which says what the drive declares, naming where, and
 * never what the drive can do: on 2026-11-11 the BDR-209D, whose page denies
 * C2, returned C2 pointers that flagged track 5's error (our round 39 lap 3
 * S11 and S14). `caps_failed` that the capabilities query failed, which sets
 * every capability word to CDIO_DRIVE_CAP_ERROR, so the C2 bit's absence
 * says nothing (our round 36 lap 12 S11 (c), accepted by Platterpus's lap 13
 * S5), and decides first, since a failure is the stronger fact and an image
 * with a failed query is how tests/imagecap.c reaches that arm; `is_image`
 * that the device is a disc image, which has no page to ask; `c2` that the
 * page declares C2 reporting. `feature_c2` that the CD Read feature does
 * (crip_c2_feature()), which decides only where the page answered and does
 * not: every record of the BDR-209D holds the feature's C2 Flags set beside
 * a page that denies C2, and until `.41` the line read as if the drive had
 * declared nothing (US-85). The other wordings are our round
 * 39 lap 3 S14's, which Platterpus's 0.7.123 reads (their lap 4 S3) and our
 * lap 5 S4 announced; an image's is the `unknown (image)` of the lines
 * beside it, which that reader takes as `unknown` with its reason.
 * `read_c2` that --read-c2 is in effect, which an image never has: then it
 * says the pointers are read, as our round 44 lap 3 S17 gives it, whatever
 * the page declares, since they are asked for whatever it declares; a drive
 * that refuses them is counted in the record's c2_refused_reads. */
const char *crip_c2_text(int is_image, int caps_failed, int c2, int feature_c2,
                         int read_c2);

/* --LOCK-TRAY: WHAT THE TRAY LOCK CYANRIP ASKED FOR CAME TO (our round 44 lap
 * 3 S18, Platterpus's R223, accepted in their lap 4 S7). After the drive
 * opens, cyanrip sends PREVENT ALLOW MEDIUM REMOVAL (1Eh) with Prevent = 1,
 * and Prevent = 0 on each exit it runs. The header's `Tray lock:` line says
 * which of these the first send came to, and is printed only under the flag.
 *
 * `held` is libcdio's success. `refused` is any other answer, given with the
 * sense data libcdio held when there was one, since only then did a drive
 * answer: with none, the line names libcdio's return and claims no refusal
 * by the drive. `image` is a disc image, which libcdio's image drivers send
 * no command to. The last two are wordings S18 did not give, which our
 * round 44 lap 5 sends.
 *
 * `no write open` is .38's (our round 45 lap 1 S9, accepted in Platterpus's
 * lap 2 S6): on Linux, under the flag, the drive is opened for writing,
 * since Linux passes the command from an unprivileged process only on a
 * write open (drivers/scsi/scsi_ioctl.c); when that open fails, the drive is
 * opened read-only as without the flag and the lock is not sent. `rc_text` is
 * then the failed open's reason, strerror()'s, or NULL when cyanrip's own
 * open for writing succeeded and only libcdio's failed. */
enum CripTrayLock {
    CRIP_TRAY_LOCK_HELD,
    CRIP_TRAY_LOCK_REFUSED,
    CRIP_TRAY_LOCK_IMAGE,
    CRIP_TRAY_LOCK_NO_WRITE_OPEN,
};
enum CripSenseRead {
    CRIP_SENSE_READ_NONE,     /* libcdio returned no sense data */
    CRIP_SENSE_READ_PRESENT,  /* sense[0..sense_len) is what it returned */
    CRIP_SENSE_READ_NOT_ASKED /* not asked on this platform (cyanrip_main.c) */
};
/* A sense key, ASC and ASCQ, read from sense data in the two formats SPC
 * defines (response code 70h or 71h, fixed; 72h or 73h, descriptor) when it is
 * long enough to hold them: returns 1, or 0 with the three left alone. */
int crip_sense_codes(const uint8_t *sense, int sense_len, int *key, int *asc, int *ascq);

/* THE DRIVE ANSWERING A READ WITH "THERE IS NO DISC" (US-83, `.41`): sense key
 * 2, NOT READY, with ASC 3Ah, MEDIUM NOT PRESENT, which an opened tray gives
 * every read (ASCQ 02h; docs/rig-2026-12-26-9559c6f/, point 4). Returns that
 * sense's ASCQ, 0 to 255, or -1 for any other sense. It is the drive's
 * answer: the disc may be lying on the tray. crip_no_disc_tray() is what the
 * line says of the tray: SPC's TRAY CLOSED for ASCQ 01h, TRAY OPEN for 02h,
 * and nothing for any other. */
int crip_no_disc_ascq(const uint8_t *sense, int sense_len);
const char *crip_no_disc_tray(int ascq);

/* `rc_text` is libcdio's cdio_driver_errmsg() for the return, used only when
 * no sense data names the drive's answer. */
const char *crip_tray_lock_text(char *buf, size_t size, enum CripTrayLock state,
                                enum CripSenseRead sense_read,
                                const uint8_t *sense, int sense_len,
                                const char *rc_text);

/* WHAT THE LOCK HAD COME TO BY THE END (.40, US-79; our round 46 lap 9 S10,
 * read as a proposal in Platterpus's lap 10 S8). `Tray lock:` says what the
 * lock came to at the open, and the tray can open after it: on 2026-12-19 a
 * press of the drive's own button did, 85 s into a rip whose header said
 * `held`, and the host's udev answers that press by unlocking the drive
 * (docs/rig-2026-12-19-b01dfff/, point 5). So where the lock was held at the
 * open, the closing block gives page 2Ah's Lock State, byte 6 bit 1, from the
 * declarations at exit, asked before cyanrip releases its own lock.
 *
 * It is the drive's lock, not cyanrip's claim to it: a host that locks the
 * tray itself on each media event, as that udev rule does, reads held too. */
enum CripLockAtExit {
    CRIP_LOCK_EXIT_HELD,
    CRIP_LOCK_EXIT_NOT_HELD,
    CRIP_LOCK_EXIT_NO_BIT,       /* the reply has no page 2Ah, or one too short */
    CRIP_LOCK_EXIT_NOT_ANSWERED, /* MODE SENSE failed */
    CRIP_LOCK_EXIT_SIGNAL,       /* a signal's stop asks nothing more */
    CRIP_LOCK_EXIT_NOT_ASKED,    /* not a drive the declarations are asked of */
};
/* HELD, NOT_HELD or NO_BIT from a MODE SENSE (10) reply; pure, as
 * crip_accurate_stream_parse() is */
enum CripLockAtExit crip_lock_at_exit_parse(const uint8_t *buf, size_t len);
/* The value of the `Lock at exit:` line */
const char *crip_lock_at_exit_text(enum CripLockAtExit s);

/* The value of `Speed at exit:` (US-91; Platterpus's round 48 lap 4 S7, our
 * lap 5 S6), printed only where -S asked a speed of the drive and the drive
 * reported no error: what came of asking for its best speed again. Like
 * `Speed:`, what was asked and what was answered, not what the drive did. */
const char *crip_speed_at_exit_text(int failed);

/* --STOP-DISC-AT-EXIT (.38; Platterpus's round 45 lap 2 S11, answering our
 * lap 1 S15): START STOP UNIT (1Bh) with Start = 0, LoEj = 0 and Immed = 1,
 * sent once as cyanrip exits, after the declarations at exit, so the disc
 * stops spinning on the caller's word rather than the drive's standby
 * timer. Immed asks the drive to answer before the disc has stopped, so
 * `accepted` says the drive took the command, not that the disc stopped.
 * Not sent to a disc image, nor after a signal's stop. The header's `Disc
 * stop:` line says which, printed only under the flag; a refusal is worded
 * as `Tray lock:`'s. cyanrip's first command that changes the drive's
 * state. */
enum CripStopDisc {
    CRIP_STOP_DISC_ACCEPTED,
    CRIP_STOP_DISC_REFUSED,
    CRIP_STOP_DISC_IMAGE,
    CRIP_STOP_DISC_SIGNAL,
};
const char *crip_stop_disc_text(char *buf, size_t size, enum CripStopDisc state,
                                enum CripSenseRead sense_read,
                                const uint8_t *sense, int sense_len,
                                const char *rc_text);

/* WHAT THE DRIVE DECLARES, ASKED IN FULL AND KEPT AS IT ANSWERED (round 38,
 * for +platterpus.30; docs/history/2026-11-04-drive-settings.md). Three
 * standard read-only commands any MMC drive answers, new or legacy: INQUIRY,
 * GET CONFIGURATION for every feature, and MODE SENSE (10) for every mode
 * page (3Fh) under each page control. Kept whole and raw, so nothing has to
 * know in advance which byte matters on which drive: the CD Read feature's
 * DAP and C2 Flags bits, the error recovery and caching pages, and whatever a
 * later reader needs are read from these replies afterwards.
 *
 * Each is what the drive SAYS. Pioneer's BDR-203 command reference says that
 * drive ignores most of the error recovery page and that the caching page has
 * no effect, so nothing kept here measures what a drive does, and nothing
 * here writes a page or sends a vendor command. */
#define CRIP_FEATURE_CD_READ 0x001e
#define CRIP_REPLY_MAX       8192 /* bytes asked for, and at most kept, of a reply */
#define CRIP_INQUIRY_MAX     255  /* INQUIRY's: one byte, for drives that read one */
#define CRIP_DECLARED_MAX    64   /* bytes of one feature descriptor kept */

enum CripReplyKind {
    CRIP_REPLY_INQUIRY,
    CRIP_REPLY_CONFIGURATION,
    CRIP_REPLY_MODE_SENSE_10,
    CRIP_REPLY_FIXED,      /* no length header: the length asked is the reply's */
    CRIP_REPLY_PERFORMANCE,
    CRIP_REPLY_TOC,        /* READ TOC/PMA/ATIP and GET EVENT STATUS NOTIFICATION */
    CRIP_REPLY_LOG_SENSE,
};

typedef struct CripReply {
    int asked;     /* the command was sent; 0 for a disc image */
    int answered;  /* it succeeded */
    int length;    /* the reply's whole length, as its own header declares it */
    int nb_bytes;  /* of it kept: that length, at most the allocation asked */
    uint8_t bytes[CRIP_REPLY_MAX];
} CripReply;

/* The whole length a reply declares in its own header: INQUIRY's byte 4 plus
 * 5, GET CONFIGURATION's and GET PERFORMANCE's bytes 0-3 plus 4, MODE SENSE
 * (10)'s, READ TOC/PMA/ATIP's and GET EVENT STATUS NOTIFICATION's bytes 0-1
 * plus 2, LOG SENSE's bytes 2-3 plus 4. 0 when `len` is too short to hold
 * that header. Pure. */
size_t crip_reply_length(enum CripReplyKind kind, const uint8_t *buf, size_t len);

/* .38'S DECLARATIONS AT OPEN AND AT EXIT (our round 45 lap 1 S11 and S13,
 * accepted in Platterpus's lap 2 S9 and S11), each a read-only command any
 * MMC drive may answer or refuse, kept whole in the --diagnostics record and
 * read here only as far as MMC defines the bytes. Linux passes each on a
 * read-only open (v6.12 drivers/scsi/scsi_ioctl.c:272-302).
 *
 * THE ATIP: READ TOC/PMA/ATIP (43h), format 0100b, asked once at open. Only
 * a recordable disc has one; a pressed disc's drive refuses it or answers
 * with no descriptor, and either is kept as such. MMC's descriptor follows a
 * 4-byte header: its byte 2 (the reply's byte 6) holds Disc Type, bit 6, 0
 * for CD-R and 1 for CD-RW; its bytes 4-6 the ATIP start time of the
 * lead-in and bytes 8-10 the last possible start time of the lead-out, each
 * minute, second and frame. Returns 1 and fills `out` when the reply holds
 * all three, read no further than its header declares; 0 otherwise. Pure. */
typedef struct CripAtip {
    int cd_rw;                 /* Disc Type: 0 CD-R, 1 CD-RW */
    uint8_t lead_in[3];        /* minute, second, frame */
    uint8_t last_lead_out[3];  /* minute, second, frame */
} CripAtip;
int crip_atip_decode(const uint8_t *buf, size_t len, CripAtip *out);

/* The value of the `Recordable:` line for a profile, or for one of the two
 * negatives above (CRIP_PROFILE_IMAGE, CRIP_PROFILE_UNREADABLE), with the
 * disc's decoded ATIP or NULL when it answered none. Without an ATIP the
 * profile answers, as before `.39`; with one the ATIP answers, since only a
 * recordable disc has one, and the profile is named beside it where it
 * says otherwise. Every reason fits in one parenthetical with none inside
 * it. Writes into buf, which 128 bytes always holds. Pure. */
const char *crip_recordable_text(char *buf, size_t size, int profile,
                                 const CripAtip *atip);

/* The same from the replies as kept: the profile, and the ATIP reply as
 * asked at open, or NULL. A reply not answered, or too short to hold a
 * descriptor, as a pressed disc's is, counts as no ATIP. This is the whole of
 * what the log decides, so tests/drivecaps.c can feed it a drive's own bytes.
 * Pure. */
const char *crip_recordable_value(char *buf, size_t size, int profile,
                                  const CripReply *atip);

/* THE DRIVE'S TEMPERATURE: LOG SENSE (4Dh) of the Temperature page (0Dh),
 * current cumulative values, asked at open and at exit beside the Supported
 * Log Pages page (00h), which says whether the drive has it. SPC's page: a
 * 4-byte header whose bytes 2-3 are the length of what follows, then
 * parameters, each a 2-byte code, a control byte, a length and its value;
 * parameter 0000h is the temperature, its value's byte 1 in degrees Celsius,
 * FFh where the drive cannot give one. Returns the degrees, or -1 when the
 * reply is not page 0Dh, holds no parameter 0000h whole, or gives FFh.
 * Pure. */
int crip_log_temperature(const uint8_t *buf, size_t len);

/* THE DRIVE'S POWER STATE: GET EVENT STATUS NOTIFICATION (4Ah), polled, for
 * the power management class only, asked at open and at exit. MMC's reply:
 * a 4-byte header, bytes 0-1 the length of what follows, byte 2's bit 7 set
 * when no event class asked for is supported (NEA) and its bits 0-2 the
 * class of the descriptor that follows, 2 for power management; then the
 * descriptor, whose byte 1 (the reply's byte 5) is the power status, 1
 * active, 2 idle, 3 standby, 4 sleep. Returns that word, or NULL for any
 * other reply, a status MMC does not name among them. Polled, it may mark a
 * pending power event as reported; it changes no power state. Pure. */
const char *crip_power_status(const uint8_t *buf, size_t len);

/* THE READ PERFORMANCE THE DRIVE DECLARES, for +platterpus.33 (our round 38
 * lap 8 S19, accepted in Platterpus's lap 9 S12 as a record field first). GET
 * PERFORMANCE (ACh), type 00h, nominal read performance from LBA 0, as MMC
 * defines it: an 8-byte header, bytes 0-3 the length of what follows them and
 * byte 4 its Write and Except bits, then descriptors of 16 bytes, each a
 * start LBA, the performance there, an end LBA and the performance there,
 * big-endian, in kilobytes of 1000 bytes per second. Asked once, after any -S
 * was sent, so it is what the drive says it will do for the read that
 * follows. A declaration, not a measurement: Pioneer's BDR-203 command
 * reference says the speed a drive declares "does not reflect the actual
 * read speed", and the log's `Extraction speed:` is the measurement. */
#define CRIP_PERFORMANCE_DESCRIPTORS 32
#define CRIP_PERFORMANCE_ALLOC       (8 + 16 * CRIP_PERFORMANCE_DESCRIPTORS)

typedef struct CripPerformance {
    uint32_t start_lba;
    uint32_t start_kb_per_s;
    uint32_t end_lba;
    uint32_t end_kb_per_s;
} CripPerformance;

/* The whole descriptors in a GET PERFORMANCE reply of `len` bytes, read no
 * further than its header declares: copies at most `max` into `out` and
 * returns how many the reply holds whole, or -1 when `len` cannot hold the
 * 8-byte header. A trailing part of a descriptor is not one. Pure. */
int crip_performance_take(const uint8_t *buf, size_t len, CripPerformance *out,
                          int max);

/* The `Drive speed:` value, in the header after `Speed:` (R41-2; our round
 * 43 lap 1 S12, which Platterpus's round 42 lap 2 S17 accepted): the read
 * speed GET PERFORMANCE declares, from `r`, the reply kept for the record's
 * `drive_declared.read_performance`, in multiples of 176.4 kB/s, the 75
 * sectors of 2352 bytes a second of 1x. The lowest and the highest speed of
 * every descriptor's start and end, `5.7x to 14.0x declared by drive (GET
 * PERFORMANCE), not measured`, or one value where they print alike;
 * `not declared (GET PERFORMANCE not answered)` where the drive refused it;
 * and on an image, which nothing asks, `unknown (image)`, as `C2 errors:`
 * reads there. Two forms S12 does not give, so that neither says more than
 * happened: a reply with no whole descriptor, `not declared (GET PERFORMANCE
 * answered with no descriptor)`, and a drive not asked, `unknown (GET
 * PERFORMANCE not asked)`, which cannot happen, since every drive is.
 * Writes into buf, which 96 bytes always holds, and returns it. Pure. */
const char *crip_drive_speed_text(char *buf, size_t size, int is_image,
                                  const CripReply *r);

/* One feature descriptor, found in a GET CONFIGURATION reply. */
typedef struct CripDeclared {
    int found;     /* the reply held a whole descriptor for it */
    int length;    /* the descriptor's whole length, as declared */
    int nb_bytes;  /* of it kept in bytes[], at most CRIP_DECLARED_MAX */
    uint8_t bytes[CRIP_DECLARED_MAX];
} CripDeclared;

/* Finds feature `code` in a GET CONFIGURATION reply: the 8-byte feature
 * header, bytes 0-3 the length of what follows them, then descriptors of 4
 * bytes plus their byte 3. Copies the descriptor into `out` and returns 1,
 * or returns 0 when the reply holds no whole descriptor for it. Pure. */
int crip_feature_take(const uint8_t *buf, size_t len, unsigned code,
                      CripDeclared *out);

/* Whether a GET CONFIGURATION reply's CD Read feature (001Eh) has its C2 Flags
 * bit set, byte 4 bit 1: 0 also where the reply holds no such feature, or no
 * reply came, so 0 is never "the feature says no". */
int crip_c2_feature(const CripReply *configuration);

/* VENDOR SETTINGS, ASKED ONLY ON --read-vendor-settings (the owner's word of
 * 2026-11-05, "Yes do this.", to "should cyanrip send Pioneer's read-only
 * settings query itself, opt-in and only to Pioneer drives?", relayed in
 * Platterpus's round 38 lap 11 S1). A table of read-only vendor queries, each
 * row matched on INQUIRY's vendor identification and citing where its command
 * and its decoding come from. A drive no row matches is sent nothing. No row
 * may be a write: READ BUFFER (3Ch) reads, and Linux lets any user who can
 * open the device send it (drivers/scsi/scsi_ioctl.c, scsi_cmd_allowed()).
 *
 * Pioneer's settings block is the first row. Whether a given Pioneer drive
 * implements it is not known until it answers: pioneer-optical calls the
 * command "a protocol probe, not a claim that all Pioneer firmware implements
 * F4" (src/settings/f4.rs:88 at d2cbbf2). So the reply is kept whole, and what is read from it is tri-state. */
typedef struct CripVendorQuery {
    const char *id;       /* the row's name in the record */
    const char *vendor;   /* INQUIRY bytes 8-15, trailing spaces dropped */
    const char *source;   /* where the command and its decoding come from */
    uint8_t cdb[10];
    int alloc;            /* bytes asked for; the reply has no length header */
} CripVendorQuery;

const CripVendorQuery *crip_vendor_query_for(const uint8_t *inquiry, size_t len);

enum CripTriState {
    CRIP_UNDETERMINED = 0,
    CRIP_YES,
    CRIP_NO,
};

/* Pioneer's 256-byte settings block, decoded as pioneer-optical decodes it
 * (src/settings/f4.rs:11-23 and 53-66 at d2cbbf2; src/settings.rs:21-27). A
 * block that fails its own shape check (bytes 0 and 1 both FFh, or each 0, 1
 * or FFh with bytes 11 to 14 all FFh; and not every byte FFh) holds no state:
 * zero-filled or refused buffers look like that. Byte 9 is PureRead's
 * support: 1 supported, 0 not, anything else undetermined. Bytes 4 and 5 are
 * its mode, read only where it is supported. */
typedef struct CripPureRead {
    int block_valid;
    enum CripTriState supported;
    const char *mode; /* "standard", "master", "perfect"; NULL undetermined */
} CripPureRead;

void crip_pioneer_f4_decode(const uint8_t *buf, size_t len, CripPureRead *out);
