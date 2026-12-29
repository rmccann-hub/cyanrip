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

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <signal.h>
#include <limits.h>
#include "../config.h"
#include "version.h"

#include "utils.h"
#include "drive_caps.h"
#include "owed_text.h"

#include <cdio/paranoia/paranoia.h>
#include <cdio/logging.h>
#include <cdio/audio.h>
#include <libavutil/mem.h>
#include <libavutil/dict.h>
#include <libavutil/avstring.h>
#include <libavutil/intreadwrite.h>
#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>

/* Session 1's lead-out, session 2's lead-in and the pregap, the gap that
 * separates a trailing data track from the audio. libdiscid calls this
 * XA_INTERVAL and applies it to the lead-out used for the disc IDs. */
#define CRIP_XA_INTERVAL ((60 + 90 + 2) * 75)

enum cyanrip_output_formats {
    CYANRIP_FORMAT_FLAC = 0,
    CYANRIP_FORMAT_TTA,
    CYANRIP_FORMAT_OPUS,
    CYANRIP_FORMAT_AAC,
    CYANRIP_FORMAT_WAVPACK,
    CYANRIP_FORMAT_ALAC,
    CYANRIP_FORMAT_ALAC_MP4,
    CYANRIP_FORMAT_MP3,
    CYANRIP_FORMAT_VORBIS,
    CYANRIP_FORMAT_WAV,
    CYANRIP_FORMAT_AAC_MP4,
    CYANRIP_FORMAT_OPUS_MP4,
    CYANRIP_FORMAT_PCM,

    CYANRIP_FORMATS_NB,
};

enum cyanrip_pregap_action {
    CYANRIP_PREGAP_DEFAULT = 0,
    CYANRIP_PREGAP_DROP,
    CYANRIP_PREGAP_MERGE,
    CYANRIP_PREGAP_TRACK,
};

enum CRIPDataReadMethod {
    CRIP_DATA_READ_UNKNOWN = 0,
    CRIP_DATA_READ_MMC,  /* Raw reads via MMC READ CD */
    CRIP_DATA_READ_CDIO, /* libcdio's raw reads, used by the image drivers */
};

enum CRIPAccuDBStatus {
    CYANRIP_ACCUDB_DISABLED = 0,
    CYANRIP_ACCUDB_NOT_FOUND,
    CYANRIP_ACCUDB_ERROR,
    CYANRIP_ACCUDB_MISMATCH,
    CYANRIP_ACCUDB_FOUND,
};

/* Where a track's pregap LSN came from, or why it isn't known. Recorded
 * during disc enumeration, which runs before the log file is open, and
 * reported later by the log writer. */
enum cyanrip_pregap_source {
    CYANRIP_PREGAP_SRC_NONE = 0, /* No pregap, and none looked for */
    CYANRIP_PREGAP_SRC_TOC, /* The disc's TOC signalled it */
    CYANRIP_PREGAP_SRC_LEADIN, /* First track, the standard lead-in */
    CYANRIP_PREGAP_SRC_SUBCHANNEL, /* Found by reading Q sub-channel data */
    CYANRIP_PREGAP_SRC_ERR_READ, /* Sub-channel unreadable, pregap unknown */
    CYANRIP_PREGAP_SRC_ERR_CRC, /* Search bounds never met, unknown */
};

/* What a sub-channel pregap search saw, for the log's `Pregap search:` line.
 * Its `unknown (sub-channel search bounds did not meet)` is given whenever the
 * bounds do not meet, which frames for other sectors can cause as well as frames that
 * fail their CRC, and round 36's runs read the reference disc's track 9 as 95
 * or unknown where .25 and EAC read 94 (our round 36 lap 8 S5): these counts
 * are what tells the causes apart. All zero when no search ran. */
struct cyanrip_pregap_stats {
    int searched;     /* a sub-channel search ran */
    int asked;        /* sectors asked for, each read until its CRC checked or retries ran out */
    int crc_failed;   /* reads whose Q frame failed its CRC, retries included */
    int no_frame;     /* sectors asked for that gave no frame passing its CRC */
    int no_address;   /* frames passing their CRC with an address no disc has */
    int elsewhere;    /* frames placed at another sector than the one wanted */
    int shift;        /* how far from the sector asked for the drive answered, settled */
    int harder;       /* the 200-retry pass ran */
    lsn_t left;       /* when it stopped, the last sector known to be the previous track's */
    lsn_t right;      /* and the first known to be this track's */
    /* The counts above are the formatted-Q search's (READ CD sub-channel
     * selection 010b). Where it left a few sectors undecided, those are read
     * again as raw P-W (001b), and these say what those reads saw: all zero
     * where none ran, and left and right stay the first search's. */
    int rawpw;            /* enum cyanrip_pregap_rawpw */
    int rawpw_reads;      /* raw P-W reads sent, a refused one included */
    int rawpw_crc_failed; /* of those, reads whose Q failed its CRC */
    int rawpw_elsewhere;  /* frames placed at another sector than the one wanted */
    int rawpw_one_bit;    /* of those failing, the reads that decided it for ONE_BIT, else 0 */
    lsn_t rawpw_left;     /* for UNDECIDED, the bounds as the raw reads left them, */
    lsn_t rawpw_right;    /* which they may have moved closer; else left and right */
};

/* What reading the few sectors a formatted-Q search left undecided as raw P-W
 * came to, for the track block's `Pregap re-read:` line. */
enum cyanrip_pregap_rawpw {
    CYANRIP_PREGAP_RAWPW_NONE = 0,  /* not read: no search, or it did not end a few sectors undecided */
    CYANRIP_PREGAP_RAWPW_DECIDED,   /* frames passing their CRC said where it starts */
    CYANRIP_PREGAP_RAWPW_UNDECIDED, /* the frames that passed did not say, if any did */
    CYANRIP_PREGAP_RAWPW_REFUSED,   /* the drive refused a raw P-W read */
    CYANRIP_PREGAP_RAWPW_ONE_BIT,   /* those did not, and reads each one bit from passing
                                     * said it and agreed (pw_one_bit_start()) */
};

enum cyanrip_secure_rip_state {
    CYANRIP_SECURE_RIP_NA = 0, /* -Z was not requested for this track */
    CYANRIP_SECURE_RIP_CONVERGED, /* Matching checksums were found */
    CYANRIP_SECURE_RIP_LIMIT_HIT, /* Repeat limit hit before checksums matched */
    CYANRIP_SECURE_RIP_TIME_LIMIT, /* --reread-time-limit reached before they matched */
    CYANRIP_SECURE_RIP_AR_MATCHED, /* --reread-until-accuraterip: an agreement AccurateRip
                                    * does not match was overruled, and a read it matches
                                    * ended the track */
    CYANRIP_SECURE_RIP_STOPPED, /* --stop-track-file named the track after a whole read
                                 * finished and before the reads agreed: a read was kept
                                 * by the repeat limit's rules (round 46 lap 1 S44) */
    /* There is deliberately NO "interrupted" state, and the absence is load
     * bearing rather than an omission. An interrupted track emits no track
     * block at all -- cyanrip_rip_track()'s `if (!quit_now && !ret)` guard --
     * because its checksums would be over a partial read and its files are
     * unfinalised, so every measurement in that block would be a wrong claim.
     * A state added here therefore has nowhere to be printed.
     *
     * One WAS added, in this round, before generating a sample artifact showed
     * the line never appears. That the rest of the suite stayed green is the
     * point: no test asserted a line nobody emits. What a consumer loses by
     * this -- there is no record of WHICH track was in progress when the rip
     * stopped -- is real, and is round 12 §J rather than something to invent
     * here. */
};

/* Whether the disc carries CD-TEXT. libcdio hands back one NULL for both "the
 * disc has no CD-TEXT block" and "this driver cannot read one", and gives us no
 * way to tell them apart, so ABSENT means exactly "libcdio reported none" and
 * the log says so rather than claiming the disc is bare. */
enum cyanrip_cdtext_status {
    CYANRIP_CDTEXT_ABSENT = 0, /* libcdio reported no CD-TEXT */
    CYANRIP_CDTEXT_PRESENT, /* At least one field was read */
};

enum CRIPPathType {
    CRIP_PATH_COVERART, /* arg must be a CRIPArt * */
    CRIP_PATH_TRACK, /* arg must be a cyanrip_track * */
    CRIP_PATH_DATA, /* arg must be a cyanrip_track * */
    CRIP_PATH_LOG, /* arg must be NULL */
    CRIP_PATH_CUE, /* arg must be NULL */
};

enum CRIPSanitize {
    CRIP_SANITIZE_SIMPLE, /* Replace unacceptable symbols with _ */
    CRIP_SANITIZE_OS_SIMPLE, /* Same as above, but only replaces symbols not allowed on current OS */
    CRIP_SANITIZE_UNICODE, /* Replace unacceptable symbols with visually identical unicode equivalents */
    CRIP_SANITIZE_OS_UNICODE, /* Same as above, but only replaces symbols not allowed on current OS */
};

enum coverart_lookup_sizes {
    COVERART_LOOKUP_SIZE_ORIGINAL = 0,
    COVERART_LOOKUP_SIZE_250,
    COVERART_LOOKUP_SIZE_500,
    COVERART_LOOKUP_SIZE_1200
};

typedef struct cyanrip_settings {
    char *dev_path;
    char *folder_name_scheme;
    char *track_name_scheme;
    char *log_name_scheme;
    char *cue_name_scheme;
    enum CRIPSanitize sanitize_method;
    int speed;
    int max_retries;
    int offset;
    int over_under_read_frames;
    int print_info_only;
    int disable_mb;
    float bitrate;
    int decode_hdcd;
    int disable_accurip;
    int disable_coverart_db;
    int overread_leadinout;
    int eject_on_success_rip;
    enum cyanrip_pregap_action pregap_action[198];
    int rip_indices_count;
    int rip_indices[198];
    int paranoia_level;
    int deemphasis;
    int force_deemphasis;
    int ripping_retries;
    int disable_coverart_embedding;
    enum coverart_lookup_sizes coverart_lookup_size;
    int enable_replaygain;
    int cache_probe;
    char *consumer_id; /* --consumer: the caller's name for itself, recorded verbatim */
    int prefer_disc_isrc; /* --prefer-disc-isrc: accepted, a no-op since .35 */
    int prefer_ar_match; /* --prefer-accuraterip-match: at the -Z repeat limit, a read AccurateRip matches first */
    char *keep_every_read; /* --keep-every-read DIR: every distinct -Z read's audio, as WAV, in DIR */
    int read_vendor_settings; /* --read-vendor-settings: send a vendor's read-only settings query (drive_caps.h) */
    int read_c2;              /* --read-c2: read each sector with its C2 error pointers (crip_read_audio_c2()) */
    int lock_tray;            /* --lock-tray: hold the tray shut from the open to the exit (crip_tray_lock()) */
    int stop_disc_at_exit;    /* --stop-disc-at-exit: START STOP UNIT, Start 0, as cyanrip exits */
    int measure_accurate_stream; /* --measure-accurate-stream: read one span from several starts (drive_caps.h) */
    int no_progress;          /* --no-progress: draw no progress line (crip_progress_draw()) */
    int overwrite_existing;   /* --overwrite-existing: replace files the rip would write (crip_refuse_overwrite()) */
    int reread_time_limit; /* --reread-time-limit: seconds a -Z track's reads may take; 0 is none */
    char *stop_track_file; /* --stop-track-file PATH: a track whose number it holds stops being read */
    int reread_until_ar; /* --reread-until-accuraterip: the AccurateRip confidence at which an
                          * agreement it does not match is overruled; 0 is off */
    int generate_cue_only;
    int disable_data_tracks;
    int disable_acoustid;
    char *acoustid_key; /* User API key, to submit fingerprints with */
    AVDictionary *encoder_opts; /* --encoder-option, to every output's encoder */

    enum cyanrip_output_formats outputs[CYANRIP_FORMATS_NB];
    int outputs_num;
} cyanrip_settings;

typedef struct CRIPAccuDBEntry {
    int confidence;
    uint32_t checksum; /* We don't know which version it is */
    uint32_t checksum_450;
} CRIPAccuDBEntry;

typedef struct CRIPArt {
    AVDictionary *meta;
    char *source_url;
    char *title; /* Temporary, used during parsing only, copied to meta, do not free */

    AVPacket *pkt;
    AVCodecParameters *params;

    uint8_t *data;
    size_t size;
    char *extension;
} CRIPArt;

/* The widest read offset -s will accept, in samples: ~23.8 seconds, three
 * orders of magnitude past any real drive. The bound exists so offset*4 and
 * -offset stay defined; see the note at the option table. */
#define CRIP_MAX_OFFSET_SAMPLES 1048576

/* The process's exit status, round 35 (our lap 7 S19, Platterpus's lap 8 S9).
 * Three classes beside the generic failure, each clear of 125 to 127, which
 * podman exec takes for errors of its own; --verify-log's 2 to 5 are its own
 * enum (fun512.h) and do not move. The comment on each line is its meaning in
 * PROVIDER-CONTRACT.md's P4, which is derived from it. */
enum CRIPExitCode {
    CRIP_EXIT_FAILURE     = 1,   /* every failure no class below names */
    CRIP_EXIT_USAGE       = 64,  /* an argument refused, or a flag this build lacks (EX_USAGE) */
    CRIP_EXIT_IOERR       = 74,  /* the disc or drive failed: no device, unopenable, TOC unreadable, medium changed (EX_IOERR) */
    CRIP_EXIT_SIGNAL_BASE = 128, /* plus N: a run stopped by signal N, after its log and footer were written */
};

/* WHAT CAUSED EACH ERROR `Ripping errors:` COUNTS: the parts the line names
 * after its count (our round 43 lap 1 S7, which Platterpus's round 42
 * lap 2 S7 and S8 accepted). Every increment of total_error_count goes through
 * crip_count_error() with one of these, so the parts sum to the count by
 * construction. Paranoia's skips are the line's third part and are counted
 * apart, in paranoia_skips. In the line's order; the line names each part
 * that is not zero. */
enum CRIPErrorCause {
    CRIP_ERR_FRAME_READ = 0,    /* frame reads with errors: libcdio reported an error, or returned no data */
    CRIP_ERR_EDC,               /* sectors failing EDC, on a data track */
    CRIP_ERR_TRACK_UNFINISHED,  /* tracks not finished: a track's read failed outright */
    CRIP_ERR_DISC_LOOKUP,       /* disc lookups failed: nothing feeds it since UX F2 (S8) */
    CRIP_ERR_DISC_ID,           /* disc IDs not computed */
    CRIP_ERR_ARGUMENT,          /* arguments refused, once the disc is known */
    CRIP_ERR_ALLOCATION,        /* allocations failed */
    CRIP_ERR_COVER_LOAD,        /* cover art loads failed */
    CRIP_ERR_COVER_WRITE,       /* cover art writes failed */
    CRIP_ERR_DECODER_SETUP,     /* decoder setups failed */
    CRIP_ERR_ENCODER_SETUP,     /* encoder setups failed */
    CRIP_ERR_ENCODER,           /* encoders failed */
    CRIP_ERR_FINAL_TAGS,        /* final tag writes failed, over files that are whole without them */
    CRIP_ERR_NB,
};

/* One position paranoia's status callback reported, as the sector it names:
 * the callback passes a position in 16-bit words, which cd-paranoia itself
 * divides by CD_FRAMEWORDS. */
#define CRIP_ERROR_POS_HALF 500
enum CRIPErrorPosKind {
    CRIP_ERROR_POS_READ_ERROR,  /* PARANOIA_CB_READERR */
    CRIP_ERROR_POS_SKIP,        /* PARANOIA_CB_SKIP */
};
typedef struct CRIPErrorPos {
    lsn_t lsn;
    enum CRIPErrorPosKind kind;
} CRIPErrorPos;

/* One read the cdda layer failed while a track was being read, and the sense
 * data libcdio held when it returned: the record's failed_reads (US-14, our
 * round 44 lap 3 S16). See crip_read_audio_recording(). CRIP_SENSE_MAX is the
 * size of libcdio's own copy (generic_img_private_t.scsi_mmc_sense), the most
 * mmc_last_cmd_sense() returns. */
#define CRIP_FAILED_READS_HALF 32
#define CRIP_SENSE_MAX 263
enum CRIPSenseState {
    CRIP_SENSE_NONE,        /* mmc_last_cmd_sense() returned none */
    CRIP_SENSE_PRESENT,     /* sense[0..sense_len) is what it returned */
    CRIP_SENSE_NOT_READ,    /* not asked: see crip_read_audio_recording() */
};
typedef struct CRIPFailedRead {
    lsn_t lsn;              /* the first sector asked for */
    long sectors;           /* how many the cdda layer was asked for */
    enum CRIPSenseState sense_state;
    int sense_len;
    uint8_t sense[CRIP_SENSE_MAX];
    int64_t ms;             /* .38: when it returned, ms since the drive's open */
    int64_t wall_us;        /* and the wall clock then, us since the epoch */
} CRIPFailedRead;

/* One read --read-c2 made whose C2 error pointers flagged a byte: the
 * record's c2_reads (our round 44 lap 3 S17). See crip_read_audio_c2(). The
 * first CRIP_C2_READS_MAX a track are kept and the rest counted in
 * c2_reads_dropped; an entry keeps the first CRIP_C2_FLAGGED_MAX offsets and
 * counts every flagged byte in nb_flagged, so a list cut short says so. */
#define CRIP_C2_READS_MAX 256
#define CRIP_C2_FLAGGED_MAX 2352
typedef struct CRIPC2Read {
    lsn_t lsn;              /* the first sector read */
    long sectors;           /* how many */
    uint32_t nb_flagged;    /* the bytes the pointers flagged, all of them */
    int nb_kept;            /* how many of their offsets flagged[] holds */
    uint32_t *flagged;      /* each flagged byte's offset in the read */
    int64_t ms;             /* .38: when it returned, ms since the drive's open */
    int64_t wall_us;        /* and the wall clock then, us since the epoch */
} CRIPC2Read;

/* .38: one read whose C2 form did not complete and was read again without
 * it, the record's c2_refusals; the first CRIP_C2_READS_MAX a track are kept,
 * and c2_refused_reads counts every one (crip_read_audio_c2()). */
typedef struct CRIPC2Refused {
    lsn_t lsn;
    long sectors;
    int64_t ms;
    int64_t wall_us;
} CRIPC2Refused;

/* One whole read of a -Z track, in read_times: its number counting from 1,
 * its EAC CRC32 as the log prints it, how long its frames took to read, the
 * time `Extraction speed:` uses under -Z, and when it began (round 46 lap 1
 * S45). */
typedef struct crip_read_time {
    int read;
    uint32_t crc;
    int64_t us;
    time_t began;
} crip_read_time;

/* Where --stop-track-file ended a track's reads (round 46 lap 1 S44) */
enum crip_stopped_on_request {
    CRIP_STOPPED_NO = 0,
    CRIP_STOPPED_BETWEEN_READS,  /* at a -Z read boundary: the read just finished counts */
    CRIP_STOPPED_DURING_READ,    /* during a -Z read, after one or more whole reads */
    CRIP_STOPPED_NO_WHOLE_READ,  /* before any whole read: the track is not ripped */
};

/* One distinct read of a -Z track: its checksum, how many whole-track reads
 * gave it, the newest of them, whether it is the read kept, its AccurateRip
 * checksums, the EAC CRC32's algorithm over each second of it as block_crcs
 * holds for the kept read (NULL when memory for them could not be had), and
 * the file --keep-every-read saved it to (NULL when none was saved). */
typedef struct crip_read {
    uint32_t crc;          /* EAC CRC32, as the log prints it */
    int count;
    int last_read;
    int kept;
    uint32_t ar_v1, ar_v2;
    uint32_t *block_crcs;
    int nb_block_crcs;
    char *file;
} crip_read;

/* Frames of one whole read of a track that paranoia gave no verified audio
 * for, or not from where it was asked, so read without it, and those of them
 * that read did not settle: the drive gave nothing, or audio that did not fit
 * what paranoia had of the frame. They hold what paranoia gave, its silence
 * among it, or silence (crip_fill_silence(), cyanrip_main.c) */
typedef struct CRIPFilledIn {
    int frames;
    int not_filled;
} CRIPFilledIn;

typedef struct cyanrip_track {
    int number; /* Human readable track number, may be 0 */
    int cd_track_number; /* Actual track on the CD, may be 0 */
    AVDictionary *meta; /* Disc's AVDictionary gets copied here */
    AVDictionary *cdtext; /* This track's CD-TEXT, verbatim, never overwritten */
    int total_repeats; /* How many times the track was re-ripped */
    /* This track's share of the paranoia callback counters, taken as a
     * before/after delta around the read so a disc total can be attributed to
     * the track that earned it.
     *
     * THE LAST PASS ONLY, and this comment used to claim the opposite. The
     * baseline is snapshotted AFTER the `repeat_ripping:` label, so every -Z
     * re-read resets it and what survives describes the read whose audio was
     * kept -- not the work the track cost. The disc-level counters are the
     * process-global ones and DO sum every pass.
     *
     * So per-track figures do NOT sum to the disc totals whenever anything
     * re-read, which is round 5's invariant and it is false in general.
     * Platterpus measured it on our own golden reference (15+10+5 against 90,
     * three reads a track, ratio exactly 3) and it is confirmed here from the
     * source. Both prior verifications of that invariant ran on artifacts
     * where every track reported `not attempted`, which is the one condition
     * that forces the sum arithmetically. */
    uint64_t paranoia_status[PARANOIA_CB_FINISHED + 1];
    /* The same counters over EVERY read of this track, -Z re-reads included,
     * from a baseline taken once, before `repeat_ripping:`. The record's
     * paranoia_all_reads (round 35, our lap 7 S20, Platterpus's lap 8 S10).
     * For a track read once it equals paranoia_status. Meaningful only when
     * read_attempted is set. */
    uint64_t paranoia_status_all[PARANOIA_CB_FINISHED + 1];
    /* The track's read ran and reached its end, interrupted or not: what
     * separates "read, nothing counted" from "never read" in the record. */
    int read_attempted;
    /* Where paranoia reported a hard read error or a skip, over every read of
     * this track: the record's error_positions (round 35, our lap 7 S18,
     * Platterpus's lap 8 S8). The first CRIP_ERROR_POS_HALF entries, then a
     * ring of the last CRIP_ERROR_POS_HALF, so a run of errors near the end
     * of a track is not what a cap loses; error_pos_dropped counts the middle.
     * See crip_error_pos_add(). */
    CRIPErrorPos *error_pos;
    int nb_error_pos_head;
    int nb_error_pos_tail;
    int error_pos_tail_next;
    uint64_t error_pos_dropped;
    /* Each read the cdda layer failed while this track was being read, over
     * every read of it as error_pos is: the record's failed_reads (US-14, our
     * round 44 lap 3 S16). The first CRIP_FAILED_READS_HALF, then a ring of
     * the last, the middle counted in failed_reads_dropped. See
     * crip_failed_read_add(). */
    CRIPFailedRead *failed_reads;
    int nb_failed_reads_head;
    int nb_failed_reads_tail;
    int failed_reads_tail_next;
    uint64_t failed_reads_dropped;
    /* --read-c2 (our round 44 lap 3 S17): whether this track was read with
     * C2 pointers, each read they flagged a byte in, those past the cap, and
     * each read the C2 form did not complete, read again without it. See
     * crip_read_audio_c2(). */
    int c2_read;
    CRIPC2Read *c2_reads;
    int nb_c2_reads;
    uint64_t c2_reads_dropped;
    uint64_t c2_refused_reads;
    CRIPC2Refused *c2_refusals;
    int nb_c2_refusals;
    enum cyanrip_secure_rip_state secure_rip_state; /* -Z convergence verdict */
    uint32_t secure_rip_overruled; /* the first agreement --reread-until-accuraterip
                                    * overruled, as printed; set with AR_MATCHED */
    /* Whether this track's audio was ripped AND finalised. Set beside one of
     * the two places ctx->tracks_completed is incremented, data_ripped beside
     * the other, so the disc counter is the sum of the two per-track flags by
     * construction rather than by two readings of the same condition.
     *
     * Named for what it is, not "completed": a DATA track is false here and
     * nothing went wrong -- it has no audio; data_ripped says whether its
     * sectors were copied. An interrupted audio track is
     * also false, and the diagnostics record uses this to decide that its
     * checksum fields carry nothing. Before that, a rip stopped mid-track
     * published `crcs_computed: true` and an eac_crc computed over a partial
     * read, for audio that is not on disk: a confident wrong field in an
     * archival record, which is worse than a missing one. */
    int audio_ripped;
    /* Whether this DATA track's sectors were all copied to its .bin, errors
     * or not, as audio_ripped says it of an audio track's read. 0 under -X,
     * which copies nothing. Data tracks are copied from the upstream sync of
     * 2026-10-12; until then a disc with one could never report all of its
     * tracks completed, and from then the footer said `2 of 3 tracks` over a
     * rip that had written all three until this was added. */
    int data_ripped;
    /* Frames removed from end_lsn as a CD-Extra inter-session gap, else 0.
     * end_lsn differs from end_lsn_sig for TWO independent reasons -- the read
     * offset and this -- and the log said "with offset" for both, so an
     * 11400-frame session adjustment read as a read offset that is normally
     * one frame. This is what lets the two be told apart. */
    int end_lsn_session_gap;
    /* The session gap above was cut because the last-session query failed,
     * not because it answered: an assumption, which the block says. */
    int session_gap_assumed;
    int64_t rip_time_us; /* Wall clock time spent ripping and encoding */
    int64_t kept_read_us; /* Under -Z, how long the kept read took to read;
                           * 0 without -Z or with no kept read */
    time_t kept_read_began; /* When the read the files carry began; 0 if none finished */
    /* --stop-track-file (round 46 lap 1 S44): where the request ended the
     * track's reads, CRIP_STOPPED_*, CRIP_STOPPED_NO when it did not; and,
     * when it stopped a read midway, that read's number, how long it had
     * run and when it began (0 when none was stopped midway). */
    int stopped_on_request;
    int stopped_read;
    int64_t stopped_read_us;
    time_t stopped_read_began;
    /* Every whole read of a -Z track, in the order read, with its own time
     * (round 46 lap 1 S45): NULL, 0 for a track read without -Z; -1 when
     * memory for one could not be had, and then none is kept. */
    struct crip_read_time *read_times;
    int nb_read_times;
    int index; /* Array position + 1 */

    int track_is_data;
    int data_mode; /* Sector mode of a data track, 1 or 2 */
    /* Pre-emphasis as the TOC flags it and as the sub-code does, both read
     * for every audio track since .36 (our round 43 lap 1 S14, Platterpus's
     * lap 2 S7): .35 read the sub-code only where the TOC's flag was off.
     * `preemphasis` is either, which de-emphasis and the cue's FLAGS PRE act
     * on as before; `preemphasis_subcode_read` is whether the sub-code's flag
     * was read for this track at all, so `says none` and `not read` are two
     * claims. An image has no sub-code to read. */
    int preemphasis;
    int preemphasis_in_toc;
    int preemphasis_in_subcode;
    int preemphasis_subcode_read;
    /* Whether track_read_extra() ran for this track, so the -j record can say
     * `null` for a pre-emphasis and an ISRC nobody read rather than `none`. */
    int extra_read;
    /* The ISRC read from the disc's sub-channel, whatever the files carry,
     * since round 32 (our lap 1 S10): read for every audio track, one passed
     * in with -t included. NULL with the reason beside it when there is none;
     * the reason is a string literal and is never freed, or it points at
     * isrc_disc_reason_owned, which is freed with the track (a reason that
     * gives counts from reading the track's Q frames). isrc_disc_none is
     * set beside the reasons that mean libcdio answered with no usable ISRC,
     * so the log can say `none` for those and `unknown` for a read that was
     * not made, without classifying a reason by its wording. */
    char *isrc_disc;
    const char *isrc_disc_reason;
    char *isrc_disc_reason_owned;
    int isrc_disc_none;
    /* A code the disc returned that is not an ISO 3901 code (round 35,
     * Platterpus's lap 2 S7, our lap 4 S4 and S5): kept in isrc_disc, as
     * the measurement it is, with its reason beside it, and never written to
     * the files, with or without --prefer-disc-isrc. */
    int isrc_disc_malformed;
    /* Which read gave isrc_disc, for the record's isrc_disc_read (/11, our
     * round 36 lap 4 S12 and lap 10 S12, Platterpus's lap 3 S5 and lap 11
     * S7): "read sub-channel", "q frames", "read sub-channel, again" or, on
     * a disc image, where libcdio answers from the image's own file and
     * sends no command, "disc image". NULL when isrc_disc is. A literal. */
    const char *isrc_disc_read;

    size_t nb_samples; /* Track duration in samples */

    int frames_before_disc_start;
    lsn_t frames; /* Actual number of frames to read, != samples */
    int frames_after_disc_end;
    /* Under -O, the frames of this track's last read that lay outside the
     * disc, each read once (crip_read_frame_beyond_disc()), and how many of
     * them were refused and written as silence. */
    int overread_frames;
    int overread_refused;
    CRIPFilledIn filled_in; /* in the read the track keeps */

    lsn_t pregap_lsn;
    enum cyanrip_pregap_source pregap_source; /* Provenance of pregap_lsn */
    struct cyanrip_pregap_stats pregap_stats; /* What the first search saw */
    /* A second sub-channel search's answer, made after every first search;
     * CDIO_INVALID_LSN when none was made or it did not complete. Reported
     * beside pregap_lsn when the two disagree, and never used to rip. */
    lsn_t pregap_lsn_second;
    lsn_t start_lsn;
    lsn_t start_lsn_sig;
    lsn_t end_lsn;
    lsn_t end_lsn_sig;

    /* CUE sheet generator only */
    /* Whether this track's own FILE line has been written to the cue. An
     * appended pre-gap's INDEX 00 is an offset into the PREVIOUS track's FILE,
     * so under -l the only honest question is "did we write that FILE", and
     * the rip set alone cannot answer it at this point. */
    int cue_file_written;
    lsn_t dropped_pregap_start;
    lsn_t merged_pregap_end;

    /* The span from LSN 0 to the first track's start, in a rip that neither
     * merges it nor splits it off and so writes it to no file: its sample
     * peak, for that track's `Pregap sample peak:` line (.36; our round 36
     * lap 1 S17 and round 43 lap 1 S60, Platterpus's lap 2 S11). NONE when no
     * read was made, READ with the peak in pregap_peak_rel_amp, linear 0.0 to
     * 1.0 as sample_peak_rel_amp is, or UNKNOWN with the reason, which holds
     * no parenthesis. */
    enum crip_pregap_peak {
        CRIP_PREGAP_PEAK_NONE = 0,
        CRIP_PREGAP_PEAK_READ,
        CRIP_PREGAP_PEAK_UNKNOWN,
    } pregap_peak_state;
    double pregap_peak_rel_amp;
    char pregap_peak_reason[64];

    ptrdiff_t partial_frame_byte_offs;

    CRIPArt art; /* One cover art, will not be saved */

    int computed_crcs;
    uint32_t eac_crc;
    /* The EAC CRC32's algorithm over each 75 frames of the same bytes, a
     * second of audio, the last over what remains; for the --diagnostics
     * record's block_crcs (our round 38 lap 1 S10, which Platterpus's lap 2
     * S7 accepted). Rewritten by each checksum pass, so the kept read's are
     * what stays. block_crcs_failed: memory for one could not be had. */
    uint32_t *block_crcs;
    int nb_block_crcs;
    int block_crcs_alloc;
    int block_crcs_failed;
    /* Every distinct read of a -Z track, the kept one among them, copied
     * from its spool when the track's reads end: for the log's `Other
     * read:` lines and the record's reads (round 38, Platterpus's
     * docs/eac-parity.md Part G.5, for rebuilding a disputed second from
     * several reads). NULL, 0 for a track read without -Z. */
    struct crip_read *reads;
    int nb_reads;
    int edc_sectors; /* Data track sectors with an EDC to check */
    int edc_errors; /* Of those, the ones that never matched it */
    uint32_t acurip_checksum_v1;
    uint32_t acurip_checksum_v1_450;
    uint32_t acurip_checksum_v2;
    int acurip_track_is_first;
    int acurip_track_is_last;

    enum CRIPAccuDBStatus ar_db_status;
    CRIPAccuDBEntry *ar_db_entries;
    int ar_db_nb_entries;
    int ar_db_max_confidence;

    /* EBUR128 values */
    double ebu_integrated;
    double ebu_range;
    double ebu_lra_low;
    double ebu_lra_high;
    double ebu_sample_peak;
    double ebu_true_peak;
    /* FOUR measurements, two pairs, and each pair is one fact measured by two
     * routes, so a disagreement localises a defect instead of merely
     * announcing one.
     *
     *   ebu_sample_peak      libavfilter's ebur128, dBFS, over the frames the
     *                        encoders receive
     *   direct_sample_peak   our own max |sample| over those same frames, dBFS
     *   input_sample_peak    our own max |sample| over the frames built from
     *                        the read buffer, before any filter, dBFS
     *   sample_peak_rel_amp  upstream's max |int16| over the raw bytes read
     *                        from the disc, linear 0.0-1.0
     *
     * The first pair is the DELIVERED audio: after de-emphasis or HDCD when
     * either runs, so the log's peak lines and the REPLAYGAIN_* tags describe
     * what is in the file. The second pair is the READ audio, and asks whether
     * the bytes survived into an AVFrame. With no filter all four measure the
     * same samples.
     *
     * This block said the first two were over the read audio too, "checked in
     * cyanrip_encode.c:filter_frame()", and that was true of the code and was
     * the defect: ebur128 was fed the frame before the filter, so on a
     * de-emphasised track every loudness figure described audio that was not
     * in the file (docs/KNOWN-ISSUES.md, fixed for .20).
     *
     * NONE of the three is printed unconditionally beside another. Two
     * always-present numbers for one fact invite a consumer to pick one, and
     * whichever it picks will occasionally be the wrong one silently (H6,
     * Platterpus round 7). Agreement is not information; a disagreement is a
     * finding, and only the finding is logged.
     *
     * direct_sample_peak and input_sample_peak are -INFINITY until measured;
     * sample_peak_rel_amp is 0.0 until measured. All are reset per -Z attempt
     * so a discarded pass cannot leave a peak behind. */
    double direct_sample_peak;
    double input_sample_peak;
    double sample_peak_rel_amp;

    char *acoustid_fingerprint;
    int mb_length_ms; /* Length of the track on MusicBrainz, 0 if unknown */

    struct cyanrip_track *pt;
    struct cyanrip_track *nt;

    /* How many of this track's encoders returned a failure, filled in by the
     * collection loop in cyanrip_main.c that joins them -- so it is zero until
     * every track has been read and cannot be consulted from the per-track
     * block, which prints long before.
     *
     * THAT IS THE WHOLE POINT. The per-track block used to say `Track N ripped
     * and encoded successfully!` at a moment when the encoders had been handed
     * a flush signal and not yet joined, so the fact it asserted was not merely
     * unchecked, it did not exist. No rewording of a line printed at time T can
     * report a fact that comes into being at T+1; the only honest fix is to
     * split the claim, and this field is the half that lands in the footer. */
    int encode_failures;
    uint32_t encode_failed_outputs; /* bit f: outputs[f]'s encoder failed */
    /* Whether this track had at least one encoder to join, read from the
     * encoder contexts themselves by the collection loop. With audio_ripped it
     * splits the files on disk in two: a track that had an encoder and whose
     * read completed has WHOLE files, and one whose read did not complete has
     * files holding the part that was read. `Encoder errors:` counts the first
     * and `Partial files:` names the second; counting both as "tracks encoded"
     * read an interrupted track's partial file as a whole one. */
    int had_encoder;
    /* Set by the read, when handing a frame to an encoder returned that
     * encoder's own failure and the read stopped for it. That track's failure
     * is then counted once, as an encoder failure where the encoder is joined,
     * and not again as a track not finished (US-41: our round 42 lap 1 S15,
     * which Platterpus's lap 2 S9 accepted). */
    int encoder_stopped_read;
    /* For `Final tags:`, where files are written before every tag is known
     * (separate_writeout), counted as the encoders are joined: this track's
     * files, those given the final tags, those that could not be, and those
     * in a format that cannot hold them, which `files_written` leaves out */
    int files_written;
    int files_final;
    int final_failures;
    int files_untaggable;

    struct cyanrip_dec_ctx *dec_ctx;
    struct cyanrip_enc_ctx *enc_ctx[CYANRIP_FORMATS_NB];
} cyanrip_track;

typedef struct CRIPFingerprint CRIPFingerprint;

typedef struct cyanrip_ctx {
    cdrom_drive_t     *drive;
    cdrom_paranoia_t  *paranoia;
    CdIo_t            *cdio;
    int64_t            last_media_check; /* When get_media_changed() last asked the drive */
    FILE              *logfile[CYANRIP_FORMATS_NB];
    /* F8, our round 44 lap 3 S23: a file of the rip (a track, a data track,
     * cover art or the cue sheet; never the log) was made in this format's
     * folder, so the footer names the folder (`Output folder:`). */
    const struct cyanrip_out_fmt *folders_written[CYANRIP_FORMATS_NB];
    int nb_folders_written;
    /* F18, our round 44 lap 3 S29: each naming scheme and tag already warned of
     * as having no value, so each is said once (crip_warn_missing_tag()). */
    AVDictionary *naming_warned;
    /* Each file this run opened to write, so S33's check at an open does not
     * refuse one of its own (cyanrip_would_overwrite()). */
    AVDictionary *files_written;
    /* A file's open refused to overwrite what was there (S33's third stage):
     * the caller stops the rip at 64, as the other two stages do, and counts
     * no encoder or cover-art error, since nothing failed */
    int overwrite_refused;
    FILE              *cuefile[CYANRIP_FORMATS_NB];
    /* What each log or CUE sheet has not been given room for, and why, so the
     * end of the run can name the file that lost text (owed_text.h) */
    CRIPOwed           log_owed[CYANRIP_FORMATS_NB];
    CRIPOwed           cue_owed[CYANRIP_FORMATS_NB];
    cyanrip_settings   settings;

    cyanrip_track tracks[198];
    int nb_tracks; /* Total number of output tracks */
    int nb_cd_tracks; /* Total tracks the CD signals */

    /* How a -f search ended, for the -j record (round 32, our lap 1 S10):
     * NONE when -f did not run. Set where each ending prints its line. */
    enum {
        CRIP_OFFSET_SEARCH_NONE = 0,
        CRIP_OFFSET_SEARCH_FOUND,
        CRIP_OFFSET_SEARCH_NO_AR,
        CRIP_OFFSET_SEARCH_NO_TRACK,
        CRIP_OFFSET_SEARCH_STOPPED,
    } offset_search;
    int offset_search_samples;
    int offset_search_confidence;

    char *mb_submission_url;
    int mb_release_forced; /* Release given via -R, rather than found by the DiscID */

    /* Non-track bound cover art */
    CRIPArt cover_arts[32];
    int nb_cover_arts;

    /* How data track sectors are read, latched on the first success */
    enum CRIPDataReadMethod data_read_method;

    /* Drive caps */
    cdio_drive_read_cap_t  rcap;
    cdio_drive_write_cap_t wcap;
    cdio_drive_misc_cap_t  mcap;
    enum CripAccurateStream accurate_stream; /* page 2Ah's declaration, or why there is none */
    CripStreamMeasure stream_measured; /* --measure-accurate-stream's reads, or why there were none */
    int is_image;       /* The device is a disc image (crip_is_image_driver()) */
    int speed_failed;   /* -S was given and libcdio could not set the speed */
    /* --lock-tray: what the first send came to, for `Tray lock:`; the
     * sense libcdio held when it failed; libcdio's message for its return.
     * tray_lock_asked is 0 without the flag, when no line prints. */
    int tray_lock_asked;
    /* --read-c2 is in effect: asked for, and the device is not an image */
    int read_c2_active;
    enum CripTrayLock tray_lock;
    enum CripSenseRead tray_lock_sense_read;
    uint8_t tray_lock_sense[CRIP_SENSE_MAX];
    int tray_lock_sense_len;
    const char *tray_lock_rc_text;
    /* .38 (our round 45 lap 1 S9): on Linux under --lock-tray, whether the
     * drive was opened for writing (cyanrip_ctx_init()), and when it was
     * tried and failed, errno from cyanrip's own attempt, 0 when that one
     * opened and only libcdio's failed. */
    int tray_write_open_tried;
    int tray_write_open_ok;
    int tray_write_open_errno;
    int disc_profile; /* the drive's current profile, or CRIP_PROFILE_IMAGE/_UNREADABLE */
    /* What the drive declares, asked in full and kept as it answered, for
     * the --diagnostics record (drive_caps.h): its INQUIRY, every feature,
     * and every mode page under each page control, current, changeable,
     * default and saved. Not asked of a disc image. */
    CripReply drive_inquiry;
    CripReply drive_configuration;
    CripReply drive_mode_pages[4];
    /* --read-vendor-settings: the table row the drive's INQUIRY matched, NULL
     * for none, and its reply; not asked unless both */
    const CripVendorQuery *drive_vendor_query;
    CripReply drive_vendor;
    /* GET PERFORMANCE's nominal read performance (drive_caps.h), asked once
     * after any -S; not asked of a disc image, nor when the drive did not
     * open */
    CripReply drive_performance;
    /* .38 (our round 45 lap 1 S11 and S13; drive_caps.h): the ATIP, asked
     * once at open; LOG SENSE's Supported Log Pages and Temperature pages
     * and the power state, each at open [0] and at exit [1]; and page 2Ah
     * and GET PERFORMANCE again at exit. Asked of a drive the declarations
     * were asked of; drive_exit_asked says the exit's were. */
    CripReply drive_atip;
    CripReply drive_log_pages[2];
    CripReply drive_temperature[2];
    CripReply drive_power[2];
    CripReply drive_caps_page_exit;
    CripReply drive_performance_exit;
    int drive_exit_asked;
    /* --stop-disc-at-exit: asked for and sent to a drive; whether the drive
     * accepted it; libcdio's message for its return; the sense it held */
    int stop_disc_sent;
    int stop_disc_accepted;
    const char *stop_disc_rc_text;
    enum CripSenseRead stop_disc_sense_read;
    uint8_t stop_disc_sense[CRIP_SENSE_MAX];
    int stop_disc_sense_len;
    char stop_disc_line[192]; /* `Disc stop:`'s value, "" until it is known */
    /* `Lock at exit:`'s value (.40), NULL until it is known and wherever the
     * open's lock was not held, when no line prints */
    const char *lock_exit_text;
    /* `Speed at exit:`'s value (crip_speed_at_exit_text()), NULL where -S
     * asked nothing of a drive, or the drive did not take it */
    const char *speed_exit_text;

    /* Metadata */
    AVDictionary *meta;
    enum CRIPAccuDBStatus ar_db_status;

    /* Disc-level CD-TEXT, verbatim. Kept apart from meta so it stays
     * reportable no matter what later overwrites the tags. */
    AVDictionary *cdtext;
    enum cyanrip_cdtext_status cdtext_status;
    int cdtext_nb_disc_fields;
    int cdtext_nb_tagged_tracks;
    const char *cdtext_language; /* Owned by libcdio, do not free */
    /* Why `Disc MCN:` names no code, when it names none: crip_fill_mcn()'s
     * reason, a static string, and whether libcdio answered (none) or was
     * not asked (unknown). NULL until the MCN is asked for. */
    const char *mcn_reason;
    int mcn_none;

    /* State */
    int success;
    /* Some tags are known only once the disc is ripped, so each file is written
     * when its track is ripped and again with them at the end */
    int separate_writeout;
    /* Never incremented directly: crip_count_error() moves it and its cause's
     * part in error_parts together */
    int total_error_count;
    int error_parts[CRIP_ERR_NB];
    /* Frames read outside the disc under -O, and those refused, over the
     * whole run; a track's share is taken as a delta. overread_resync makes
     * the next read inside the disc seek paranoia first, because a frame
     * read outside it does not move paranoia's cursor, nor does one it gave
     * up (crip_read_frame_unplaced()). */
    int overread_frames;
    int overread_refused;
    int overread_resync;
    /* Paranoia's SKIP callbacks over the whole run, every -Z read included,
     * which is the disc block's `SKIP:`. Copied from the process-global
     * counter at `end:`, because diagnostics.c reads the context and does not
     * link the read loop. See crip_ripping_errors(). */
    uint64_t paranoia_skips;
    int tracks_completed; /* Tracks fully ripped, audio or data, for the completion line */
    /* CD track number of a read that STARTED and has not completed, else 0.
     * Set as the read loop is entered and cleared only when that loop exits
     * normally, so every abort out of it -- a signal, an error, a goto --
     * leaves the track named rather than needing its own clear. Reported by
     * `Interrupted at:`; a consumer could otherwise only infer it by counting
     * track blocks against the disc's track count. */
    int track_read_incomplete;
    /* --stop-track-file's last reading: when, for which track, and whether
     * the file named it. Read at most once a second within a read, and
     * always at a -Z read boundary (crip_stop_requested()). */
    int64_t stop_file_read_us;
    int stop_file_track;
    int stop_file_named;
    /* Set at the ONE point where the rip loop falls out normally, immediately
     * before `end:`. Everything else in cyanrip_run() leaves it 0 -- and there
     * are twenty-four `goto end` sites, so a per-site flag would be twenty-four
     * chances to forget one. The single assignment is the discriminator, in the
     * same shape and for the same reason as track_read_incomplete above.
     *
     * `Rip completed:` needs THREE states and had two. `no (interrupted by
     * SIGTERM…)` was the only "no", so every abort that was not a signal --
     * every one of those twenty-four -- fell to the `else` and printed
     * `yes`. That never showed, because the footer sat above `end:` and no
     * abort reached it at all; moving the footer where aborts can reach it
     * turned a silent omission into a confident false claim, which is worse.
     * Both halves are fixed together for that reason. */
    int rip_ran_to_completion;

    /* A run that is not a rip by design, which reached its own end: -J wrote
     * its cue sheet, or -f finished its search. The footer then says what the
     * run was instead of `aborted`, which was false of both. Set at the one
     * place each mode finishes, so a refusal on the way still reads
     * `aborted`. Round 30. */
    enum {
        CRIP_A_RIP = 0,
        CRIP_CUE_SHEET_ONLY,
        CRIP_OFFSET_SEARCH_ONLY,
    } not_a_rip;
    /* The exit class a failure set where it happened, CRIP_EXIT_USAGE or
     * CRIP_EXIT_IOERR, or 0 for the generic one; cyanrip_run() reads it at
     * the end, before the context is freed. Round 35. */
    int exit_class;
    lsn_t start_lsn;
    lsn_t end_lsn;
    /* The last sector an audio read may take from the drive: end_lsn, or,
     * on an Enhanced CD, the last audio track's end, before the session gap
     * cut from it. A frame an offset needs past it is treated as past the
     * disc's end: silence, or under -O one read. Upstream issue 168. */
    lsn_t audio_end_lsn;
    lsn_t duration_frames;
    lsn_t id_leadout_lsn; /* Lead-out the MusicBrainz and CDDB IDs derive from */

    /* ETA */
    CRSlidingWinCtx eta_ctx;
    lsn_t frames_read;
    lsn_t frames_to_read;

    /* AcoustID fingerprinter, reused for every track */
    CRIPFingerprint *fingerprint;

    /* Album EBUR128 values */
    struct cyanrip_dec_ctx *peak_ctx;
    double ebu_integrated;
    double ebu_range;
    double ebu_lra_low;
    double ebu_lra_high;
    double ebu_sample_peak;
    double ebu_true_peak;
    /* The same sample peak measured a second way -- max |sample| over the
     * frames handed to the ebur128 filter, in dBFS. Reported only when the two
     * disagree (H6, Platterpus round 7): agreement is the expected case and a
     * second always-present number invites a consumer to pick one, which will
     * occasionally be the wrong one silently. -INFINITY until measured. */
    double direct_sample_peak;
    /* Set once the banner and the lines after it have been written. They go
     * out as soon as the logs exist, so a run that fails before the header
     * still says which build wrote its log; cyanrip_log_start_report() then
     * skips them rather than writing them twice. */
    int identity_logged;
} cyanrip_ctx;

typedef struct cyanrip_out_fmt {
    const char *name;
    const char *folder_suffix;
    const char *ext;
    const char *lavf_name;
    int coverart_supported;
    int compression_level;
    int lossless;
    /* Its file keeps a tag of any name, and so ReplayGain's and AcoustID's: a
     * muxer keeps the names it knows, or all, or none. Measured, and held
     * against the FFmpeg the build links by sc_final_tags_by_format(). */
    int any_tag;
    enum AVCodecID codec;
} cyanrip_out_fmt;

extern const cyanrip_out_fmt crip_fmt_info[];

/* WHETHER AN OUTPUT HOLDS A COVER OF THIS PICTURE FORMAT, as measured, not as
 * a muxer's name suggests. FFmpeg 6.1.1 (libavformat 60.16.100), through this
 * program's encoder with the table set aside, on 2026-11-16: the FLAC and MP3
 * muxers keep PNG, JPEG, BMP and TIFF, the MP3 muxer GIF as well, and the
 * MP4 muxer PNG, JPEG and BMP. Handed any other, the FLAC muxer fails its
 * header on a GIF ("Not yet implemented in FFmpeg") and writes the file
 * without the picture on WebP, JPEG XL and AV1; the MP3 muxer fails a packet
 * write with EINVAL on those three; the MP4 muxer fails its header with
 * EINVAL. An output that embeds no cover holds none.
 *
 * The FLAC and MP3 lists are FFmpeg's ff_id3v2_mime_tags, which gained WebP
 * in FFmpeg 8.0 (4401e4b606, libavformat 61.9.107 on master) and JPEG XL in
 * 9.0 (5242bdae82, 62.14.100), neither backported to an earlier release:
 * read in FFmpeg's source, and for WebP seen on Fedora 45's 9.0.2, whose
 * ffmpeg kept a WebP cover in both. The version tested is the libavformat
 * loaded, which can be newer than the headers built against.
 * `Embedded cover art:` said a FLAC held an AV1 cover its muxer had dropped
 * (the review of 2026-11-03, B6). sc_cover_art_formats holds every pair
 * against the FFmpeg the build links, so a newer one that keeps more fails it
 * rather than being refused here. */
#define CRIP_LAVF_ID3_WEBP AV_VERSION_INT(61, 9, 107)
#define CRIP_LAVF_ID3_JPEGXL AV_VERSION_INT(62, 14, 100)

static inline int crip_fmt_holds_picture(const cyanrip_out_fmt *f, enum AVCodecID id)
{
    if (!f->coverart_supported)
        return 0;
    const int id3 = !strcmp(f->lavf_name, "flac") || !strcmp(f->lavf_name, "mp3");
    switch (id) {
    case AV_CODEC_ID_PNG:
    case AV_CODEC_ID_MJPEG:
    case AV_CODEC_ID_BMP:
        return 1;
    case AV_CODEC_ID_TIFF:
        return id3;
    case AV_CODEC_ID_GIF:
        return !strcmp(f->lavf_name, "mp3");
    case AV_CODEC_ID_WEBP:
        return id3 && avformat_version() >= CRIP_LAVF_ID3_WEBP;
    case AV_CODEC_ID_JPEGXL:
        return id3 && avformat_version() >= CRIP_LAVF_ID3_JPEGXL;
    default:
        return 0;
    }
}

/* A picture format as the log names it, FFmpeg's codec name in capitals
 * (PNG, MJPEG, GIF, AV1), with its article: "an" before a name read letter by
 * letter from A, E, F, H, I, L, M, N, O, R, S or X, "a" otherwise. */
static inline void crip_picture_name(enum AVCodecID id, char *name, size_t size,
                                     const char **article)
{
    av_strlcpy(name, avcodec_get_name(id), size);
    for (char *p = name; *p; p++)
        *p = av_toupper(*p);
    *article = name[0] && strchr("AEFHILMNORSX", name[0]) ? "an" : "a";
}

/* Whether a naming scheme parses, which doesn't depend on the metadata,
 * logging why not */
int crip_check_scheme(cyanrip_ctx *ctx, const char *scheme);

char *crip_get_path(cyanrip_ctx *ctx, enum CRIPPathType type, int create_dirs,
                    const cyanrip_out_fmt *fmt, void *arg);

/* A path component crip_get_path() shortened to fit 255 bytes */
typedef struct CRIPShortName {
    char *dir;       /* the path up to and including the component */
    char *name;      /* the component as written */
    size_t rendered; /* its length in bytes as rendered */
    int is_file;     /* the path's last component */
} CRIPShortName;

/* Appends each component of the path crip_get_path() gives that was
 * shortened, left to right; free with crip_free_short_names() */
int crip_get_short_names(cyanrip_ctx *ctx, enum CRIPPathType type,
                         const cyanrip_out_fmt *fmt, void *arg,
                         CRIPShortName **names, int *nb_names);
void crip_free_short_names(CRIPShortName **names, int *nb_names);

/* Prepend key1= and key2= to the first two keyless entries of a
 * key=value:key=value string, minding escapes. Key 1 and 2 must be set. */
char *append_missing_keys(const char *src, const char *key1, const char *key2);
char *crip_escape_bare_quotes(const char *src);

int crip_is_integer(const char *src);

/* Is de-emphasis applied to this track? ONE PREDICATE, because the same
 * condition was spelled out at five sites in three files -- the decode
 * context, the encoder, the swr setup, the log's "(deemphasis applied)" and
 * the cue's FLAGS PRE -- and nothing made them agree. They happened to, which
 * is not the same thing: what disagreed was the FILTER GRAPH, whose ternary
 * cascade dropped de-emphasis whenever -H was also given while all five sites
 * went on reporting it. Round 15 lap 14 §5 item 2.
 *
 * It reads settings and one track field, so it answers identically before a
 * rip and after one -- which matters because -J writes a cue sheet without
 * ever building a decode context, and a predicate keyed on what the graph did
 * would flip FLAGS PRE between a cue-only run and a real one. */
/* The earlier of the two sectors a pregap may start at, when a sub-channel
 * search's bounds narrowed to one sector without deciding it: that sector,
 * or the one after it. CDIO_INVALID_LSN for every other outcome, a wider
 * undecided stretch included, which stays `unknown`. The reference disc's
 * track 9 has ended here since `.27`, LSN 145567 undecided between 95 and 94
 * frames. Our round 38 lap 1 S8, which Platterpus's lap 2 S5 accepted: the
 * pregap is printed as both lengths, never as either, and the cue sheet's
 * INDEX 00 goes at this, the earlier bound. Since `.41` the bounds are the
 * raw P-W re-read's where one ran, since it can narrow two sectors to one. */
static inline lsn_t crip_pregap_undecided_lsn(const cyanrip_track *t)
{
    const struct cyanrip_pregap_stats *st = &t->pregap_stats;
    const lsn_t left  = st->rawpw ? st->rawpw_left  : st->left;
    const lsn_t right = st->rawpw ? st->rawpw_right : st->right;

    if (t->pregap_source != CYANRIP_PREGAP_SRC_ERR_CRC || !st->searched || right - left != 2)
        return CDIO_INVALID_LSN;
    return left + 1;
}

static inline int crip_deemphasis_active(const cyanrip_ctx *ctx,
                                         const cyanrip_track *t)
{
    return (ctx->settings.deemphasis && t->preemphasis) ||
            ctx->settings.force_deemphasis;
}

/* Set from a signal handler, so volatile sig_atomic_t rather than int: an int
 * written in a handler and read from the rip loop may be cached in a register
 * and never re-read, which is the compiler being allowed to ignore the only
 * thing telling it to stop. It has always behaved here; that is not the same
 * as being correct, and the fix costs a type. */
extern volatile sig_atomic_t quit_now;

/* Which signal set quit_now, or 0 if none has. Recorded rather than inferred
 * because the log has to say *what* stopped the rip: SIGINT is a person at a
 * terminal, SIGTERM is a supervising process, and calling a supervisor's
 * timeout "interrupted by user" is a wrong claim in an archival record. */
extern volatile sig_atomic_t quit_signal;
/* crip_signal_name() turns it into text, and lives in utils.h so tests/diag.c
 * can use the same one rather than carrying a second copy. */

/* The command line as received, or NULL before it is recorded */
extern char *crip_invocation;

extern uint64_t paranoia_status[PARANOIA_CB_FINISHED + 1];
extern const int crip_max_paranoia_level;

/* What `Ripping errors:` counts: total_error_count -- reads the drive failed
 * or returned nothing for, encoder failures, operational errors -- plus
 * paranoia's skips. A skip is paranoia giving up on verifying a stretch and
 * keeping what it had, and the drive reports nothing, so the 2026-10-04 run
 * on `.19` printed `Ripping errors: 0` over 2,586 of them. Counted from round
 * 30, by the operator's word of 2026-10-05.
 *
 * THE EXIT CODE DOES NOT FOLLOW IT, deliberately. It stays keyed on
 * total_error_count, so a rip whose only errors are skips now prints a
 * non-zero `Ripping errors:` and exits 0, which no earlier build could do.
 * Exiting 1 there would make Platterpus treat the rip as failed and skip the
 * securing pass that re-reads exactly those tracks
 * (platterpus@bd508bf1:src/platterpus/workers/rip_worker.py:2536 and 1905).
 * Which way it should go is put to them in round 30 lap 9. */
/* Whether the run asked for this track: every track without -l, otherwise
 * the tracks -l names. The footer's AccurateRip tallies divide by the audio
 * tracks this is true of (our round 38 lap 1 S6 (a), which Platterpus's lap 2
 * S3 accepted), and crip_track_written() starts from it. */
static inline int crip_track_asked(const cyanrip_ctx *ctx, const cyanrip_track *t)
{
    if (ctx->settings.rip_indices_count == -1)
        return 1;
    for (int i = 0; i < ctx->settings.rip_indices_count; i++)
        if (ctx->settings.rip_indices[i] == t->number)
            return 1;
    return 0;
}

static inline uint64_t crip_ripping_errors(const cyanrip_ctx *ctx)
{
    return (uint64_t)ctx->total_error_count + ctx->paranoia_skips;
}

/* The one way an error reaches `Ripping errors:`: n of them, of one cause */
static inline void crip_count_error(cyanrip_ctx *ctx, enum CRIPErrorCause cause, int n)
{
    ctx->total_error_count += n;
    ctx->error_parts[cause] += n;
}

/* ISO 3901: a country code of two letters, a registrant of three letters or
 * digits, then seven digits, the year's two and a designation's five. The
 * pattern Platterpus's report applies to a disc's code
 * (platterpus@9872c0b:src/platterpus/isrc_provenance.py:62-64), so a code this
 * passes is never one their report calls malformed (our round 35 lap 4 S4).
 * Not the converse: theirs removes hyphens and spaces and upper-cases first
 * (lines 114-122), and this reads the bytes libcdio returned, as they would
 * be written. Upper case only: the standard's letters are capitals. */
static inline int crip_isrc_is_iso3901(const char *code)
{
    for (int i = 0; i < 12; i++) {
        const char c = code[i];
        const int letter = c >= 'A' && c <= 'Z';
        const int digit  = c >= '0' && c <= '9';
        if (!(i < 2 ? letter : i < 5 ? letter || digit : digit))
            return 0;
    }
    return code[12] == '\0';
}

/* The per-frame retry limit actually handed to libcdio-paranoia.
 *
 * cdio_paranoia_read_limited() compares its retry counter with max_retries
 * only when the counter is a multiple of 5 -- `if (retry_count % 5 == 0)`,
 * then `retry_count == max_retries` (libcdio-paranoia lib/paranoia/paranoia.c,
 * read at upstream 384f4da; the installed 10.2+2.0.1 behaves the same). Any
 * other value is never matched, so the skip it gates never happens, and on a
 * sector that will not read the call does not return. Measured 2026-09-23
 * with one injected bad sector at the default paranoia level: -r 3 did not
 * finish in 90 s, while -r 10 and -r 20 finished in about a second with the
 * sector counted in `Ripping errors:`. Platterpus exposes -r to its users,
 * and its rig was left at 3.
 *
 * So the value is rounded UP to a multiple of 5, with 5 as the floor: -r 0
 * hung the same way. The whole-track re-read ceiling (-Z) is cyanrip's own
 * loop and keeps the value as given, and the log says so when they differ. */
static inline int crip_frame_retry_limit(int max_retries)
{
    if (max_retries <= 5)
        return 5;
    if (max_retries > INT_MAX - 4)
        return INT_MAX - INT_MAX % 5;
    return (max_retries + 4) / 5 * 5;
}
