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

#include <errno.h>
#include <setjmp.h>
#include <string.h>
#include <time.h>
#include <inttypes.h>
#include <limits.h>
#include <pthread.h>
#include <sys/stat.h>
#include <fcntl.h>
#ifndef _WIN32
#include <grp.h>
#include <sys/ioctl.h>
#include <unistd.h>
#endif

#ifdef _WIN32
#include <locale.h>
#endif

#include <cdio/mmc.h>
#include <cdio/mmc_ll_cmds.h>
#include <cdio/mmc_hl_cmds.h>
#include <cdio/read.h>
#include <cdio/util.h>

#include <libavutil/avconfig.h>
#include <libavutil/bprint.h>
#include <libavutil/bswap.h>
#include <libavutil/avstring.h>
#include <libavutil/crc.h>
#include <libavutil/time.h>

#include "cyanrip_main.h"
#include "cyanrip_log.h"
#include "fun512.h"
#include "cue_writer.h"
#include "cdtext.h"
#include "cache_probe.h"
#include "stall_watchdog.h"
#include "diagnostics.h"
#include "checksums.h"
#include "discid.h"
#include "musicbrainz.h"
#include "qrcode.h"
#include "coverart.h"
#include "accurip.h"
#include "acoustid.h"
#include "os_compat.h"
#include "cyanrip_encode.h"
#include "pregap.h"
#include "spool.h"

static char cyanrip_helpstr[128];

/* Route genopt's own output through ours. Left undefined, genopt vprintf()s
 * directly, so every argument-parsing error and the whole of --help reached
 * the terminal and nothing else -- not the logfile, not the diagnostics
 * record. That is the class of failure a consumer cannot explain: the message
 * that once read to Platterpus as "cyanrip is not installed" was one of them.
 *
 * genopt's level is discarded rather than translated. cyanrip_log() has no
 * severity to translate it into, and inventing one here would be a severity
 * this program does not actually carry. */
static inline void crip_genopt_log(void *log_ctx, int level, const char *fmt, ...)
    av_printf_format(3, 4);
static inline void crip_genopt_log(void *log_ctx, int level, const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    cyanrip_vlog(NULL, 0, fmt, args);
    va_end(args);
}

#define GEN_OPT_LOG crip_genopt_log
#define GEN_OPT_LOG_INFO 0
#define GEN_OPT_LOG_ERROR 1
#define GEN_OPT_MAX_ARR 198
#define GEN_OPT_HELPSTRING cyanrip_helpstr

/* The argument genopt was reading when it stopped, at one it refused or at -h
 * or -v. It read none after that one, so record_invocation() cannot know
 * which of them is the AcoustID key under a spelling genopt does not take,
 * and withholds them all; genopt's own refusal of a `--flag=value` withholds
 * the value (review C item 1.4; the check of #68, item 2). */
static int crip_genopt_reading;
#define GEN_OPT_READING(i) (crip_genopt_reading = (i))
#define GEN_OPT_WITHHOLD_REFUSED_VALUE

/* --help's layout and the argument errors' wording: our round 44 lap 3 S26 to
 * S28, accepted in Platterpus's lap 4 S8 (UX F11, F12, F14 and F15). Each
 * argument error names the flag as typed and ends by pointing at --help. */
#define GEN_OPT_PROGNAME "cyanrip"
#define GEN_OPT_ERROR_TAIL " See cyanrip --help."
#define GEN_OPT_HELP_HEAD                                                          \
    "Usage: cyanrip [options]\n"                                                \
    "\n"                                                                        \
    "Examples:\n"                                                               \
    "    cyanrip -s 6\n"                                                        \
    "        Rip the disc in the default drive, with a read offset of 6 samples\n" \
    "    cyanrip -N -s 6 -o flac,mp3\n"                                         \
    "        The same without MusicBrainz, writing FLAC and MP3\n"              \
    "\n"
#define GEN_OPT_HELP_GENERAL "General options"
/* US-63: the README is not installed, so its address. --help's footer is
 * printed unwrapped, as one value whose newline the log would escape, so it
 * is one line short enough for 60 columns. */
#define GEN_OPT_HELP_FOOT "More in the README: https://github.com/rmccann-hub/cyanrip"

/* The terminal's width when stdout is one, else 80 (S26) */
static int crip_help_width(void)
{
#ifdef _WIN32
    CONSOLE_SCREEN_BUFFER_INFO csbi;
    if (_isatty(_fileno(stdout)) &&
        GetConsoleScreenBufferInfo(GetStdHandle(STD_OUTPUT_HANDLE), &csbi) &&
        csbi.srWindow.Right > csbi.srWindow.Left)
        return csbi.srWindow.Right - csbi.srWindow.Left + 1;
#else
    struct winsize ws;
    if (isatty(STDOUT_FILENO) && !ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws) &&
        ws.ws_col > 0)
        return ws.ws_col;
#endif
    return 80;
}
#define GEN_OPT_HELP_WIDTH() crip_help_width()

#include "genopt.h"

static int genopt_nb_vals(GenOpt *opts_list, int n, const char *name)
{
    for (int i = 0; i < n; i++)
        if (opts_list[i].name && !strcmp(opts_list[i].name, name))
            return opts_list[i].present ? opts_list[i].nb_vals : 0;
    return 0;
}

/* The flag as the caller typed it for option `name` (-P or --paranoia), or
 * `dflt` when it was not given: what a message about its value names (S27) */
static const char *genopt_typed(GenOpt *opts_list, int n, const char *name,
                                const char *dflt)
{
    for (int i = 0; i < n; i++)
        if (opts_list[i].name && !strcmp(opts_list[i].name, name))
            return opts_list[i].present && opts_list[i].typed[0] ?
                   opts_list[i].typed : dflt;
    return dflt;
}

volatile sig_atomic_t quit_now = 0;
volatile sig_atomic_t quit_signal = 0;

const cyanrip_out_fmt crip_fmt_info[] = {
    [CYANRIP_FORMAT_FLAC]     = { "flac",     "FLAC", "flac",  "flac",  1, 11, 1, 1, AV_CODEC_ID_FLAC,      },
    [CYANRIP_FORMAT_MP3]      = { "mp3",      "MP3",  "mp3",   "mp3",   1,  0, 0, 1, AV_CODEC_ID_MP3,       },
    [CYANRIP_FORMAT_TTA]      = { "tta",      "TTA",  "tta",   "tta",   0,  0, 1, 1, AV_CODEC_ID_TTA,       },
    [CYANRIP_FORMAT_OPUS]     = { "opus",     "OPUS", "opus",  "ogg",   0, 10, 0, 1, AV_CODEC_ID_OPUS,      },
    [CYANRIP_FORMAT_AAC]      = { "aac",      "AAC",  "m4a",   "adts",  0,  0, 0, 0, AV_CODEC_ID_AAC,       },
    [CYANRIP_FORMAT_AAC_MP4]  = { "aac_mp4",  "AAC",  "mp4",   "mp4",   1,  0, 0, 0, AV_CODEC_ID_AAC,       },
    [CYANRIP_FORMAT_WAVPACK]  = { "wavpack",  "WV",   "wv",    "wv",    0,  3, 1, 1, AV_CODEC_ID_WAVPACK,   },
    [CYANRIP_FORMAT_VORBIS]   = { "vorbis",   "OGG",  "ogg",   "ogg",   0,  0, 0, 1, AV_CODEC_ID_VORBIS,    },
    [CYANRIP_FORMAT_ALAC]     = { "alac",     "ALAC", "m4a",   "ipod",  0,  2, 1, 0, AV_CODEC_ID_ALAC,      },
    [CYANRIP_FORMAT_ALAC_MP4] = { "alac_mp4", "ALAC", "mp4",   "mp4",   1,  2, 1, 0, AV_CODEC_ID_ALAC,      },
    [CYANRIP_FORMAT_WAV]      = { "wav",      "WAV",  "wav",   "wav",   0,  0, 1, 0, AV_CODEC_ID_NONE,      },
    [CYANRIP_FORMAT_OPUS_MP4] = { "opus_mp4", "OPUS", "mp4",   "mp4",   1, 10, 0, 0, AV_CODEC_ID_OPUS,      },
    [CYANRIP_FORMAT_PCM]      = { "pcm",      "PCM",  "pcm",   "s16le", 0,  0, 1, 0, AV_CODEC_ID_NONE,      },
};

static int crip_is_image_driver(cyanrip_ctx *ctx);

/* Some drives take several ms to answer, and the rip loops ask once per frame */
#define MEDIA_CHECK_INTERVAL_US 1000000 /* one second */

/* 1 when the drive reports a change, 0 when it does not or cannot say, and
 * libcdio's negative error code when the query failed. Every answer but 0
 * and unsupported stopped the rip as `Drive media changed`, a change the
 * drive never reported; the stop is kept and says which it was (our round
 * 36 lap 12 S11 (d), accepted by Platterpus's lap 13 S5). A failed query's
 * four stops say the drive stopped answering and nothing more is read,
 * where they said only `stopping!` and a lost drive read as a query that
 * failed (US-38; our round 43 lap 1 S16, Platterpus's lap 2 S9). */
static int get_media_changed(cyanrip_ctx *ctx) {
    const int64_t now = av_gettime_relative();
    if (ctx->last_media_check && now - ctx->last_media_check < MEDIA_CHECK_INTERVAL_US)
        return 0;
    ctx->last_media_check = now;
    const int ret = cdio_get_media_changed(ctx->cdio);
    if (ret == DRIVER_OP_UNSUPPORTED)
        return 0;
    return ret > 0 ? 1 : ret;
}

static void free_track(cyanrip_ctx *ctx, cyanrip_track *t)
{
    if (quit_now)
        cyanrip_immediate_stop_encoding(ctx, t);

    for (int i = 0; i < ctx->settings.outputs_num; i++)
        cyanrip_end_track_encoding(&t->enc_ctx[i]);

    cyanrip_free_dec_ctx(ctx, &t->dec_ctx);

    crip_free_art(&t->art);
    av_dict_free(&t->meta);
    av_dict_free(&t->cdtext);
    av_freep(&t->isrc_disc);
    av_freep(&t->isrc_disc_reason_owned);
    av_freep(&t->block_crcs);
    for (int i = 0; i < t->nb_reads; i++) {
        av_free(t->reads[i].block_crcs);
        av_free(t->reads[i].file);
    }
    av_freep(&t->reads);
    t->nb_reads = 0;
    av_freep(&t->read_times);
    t->nb_read_times = 0;
    crip_error_pos_free(t);
    crip_failed_reads_free(t);
    crip_c2_reads_free(t);
    av_free(t->ar_db_entries);
    av_free(t->acoustid_fingerprint);
}

/* --LOCK-TRAY (our round 44 lap 3 S18, Platterpus's R223 and lap 4 S7).
 *
 * crip_tray_lock() sends PREVENT ALLOW MEDIUM REMOVAL (1Eh) with Prevent = 1
 * once the drive is open, and crip_tray_unlock() sends Prevent = 0 on every
 * exit cyanrip runs: from cyanrip_ctx_end(), which each return from
 * cyanrip_run() after the open passes through, a refusal, an error, the end
 * of a rip and the orderly stop after a first SIGINT or SIGTERM alike; and
 * from atexit, for the one exit() after the open that does not return,
 * libcdio's error in crip_cdio_log_handler(). A second signal's _exit(),
 * abort() and SIGKILL send nothing, and what the drive and the kernel do with
 * the lock then is theirs. Persistent is never set: the lock is the ordinary
 * kind a drive drops when the device is closed or reset.
 *
 * Only a lock that was held is released, and only once. A release that fails
 * is said on stdout, since the log is closed by then and a tray left shut is
 * a thing the person meets at the drive. The sense is asked on Linux only, as
 * crip_read_audio_recording() explains. */
static CdIo_t *crip_tray_locked_cdio;

static void crip_tray_unlock(void)
{
    CdIo_t *cdio = crip_tray_locked_cdio;
    if (!cdio)
        return;
    crip_tray_locked_cdio = NULL;
    driver_return_code_t rc = mmc_prevent_allow_medium_removal(cdio, false, false, 0);
    if (rc != DRIVER_OP_SUCCESS)
        cyanrip_log(NULL, 0, "Unable to release the tray lock: libcdio returned \"%s\"; "
                    "the tray may stay shut until the drive is closed or reset\n",
                    cdio_driver_errmsg(rc));
}

static void crip_tray_lock(cyanrip_ctx *ctx)
{
    static int registered;
    driver_return_code_t rc;

    ctx->tray_lock_asked = 1;
    /* .38: a drive Linux would not open for writing is not sent the lock,
     * which Linux refuses on a read-only open; the line says which open
     * failed and why (cyanrip_ctx_init()). */
    if (ctx->tray_write_open_tried && !ctx->tray_write_open_ok) {
        ctx->tray_lock = CRIP_TRAY_LOCK_NO_WRITE_OPEN;
        ctx->tray_lock_rc_text = ctx->tray_write_open_errno ?
                                 strerror(ctx->tray_write_open_errno) : NULL;
        return;
    }
    crip_stall_wait_begin("the tray lock");
    rc = mmc_prevent_allow_medium_removal(ctx->cdio, false, true, 0);
    crip_stall_wait_end();

    if (rc == DRIVER_OP_SUCCESS) {
        ctx->tray_lock = CRIP_TRAY_LOCK_HELD;
        crip_tray_locked_cdio = ctx->cdio;
        if (!registered) {
            atexit(crip_tray_unlock);
            registered = 1;
        }
        return;
    }
    if (ctx->is_image && rc == DRIVER_OP_UNSUPPORTED) {
        ctx->tray_lock = CRIP_TRAY_LOCK_IMAGE;
        return;
    }

    ctx->tray_lock = CRIP_TRAY_LOCK_REFUSED;
    ctx->tray_lock_rc_text = cdio_driver_errmsg(rc);
#ifdef __linux__
    cdio_mmc_request_sense_t *sense = NULL;
    const int n = mmc_last_cmd_sense(ctx->cdio, &sense);
    if (n > 0 && sense) {
        ctx->tray_lock_sense_read = CRIP_SENSE_READ_PRESENT;
        ctx->tray_lock_sense_len = FFMIN(n, CRIP_SENSE_MAX);
        memcpy(ctx->tray_lock_sense, sense, ctx->tray_lock_sense_len);
    } else {
        ctx->tray_lock_sense_read = CRIP_SENSE_READ_NONE;
    }
    free(sense);
#else
    ctx->tray_lock_sense_read = CRIP_SENSE_READ_NOT_ASKED;
#endif
}

/* THE SPEED -S ASKED FOR IS PUT BACK (US-91; Platterpus's round 48 lap 4 S7,
 * our lap 5 S6). A drive that obeys -S reads on at that speed after cyanrip
 * has gone, so the next rip, without -S, would start slow under a log that
 * says the drive was not asked. The drive's best speed is asked for again on
 * every exit cyanrip runs, as crip_tray_unlock() releases the lock: by
 * crip_speed_at_exit() where the closing block can say what came of it, and
 * otherwise by cyanrip_ctx_end() or atexit, which speak only of a failure.
 * Only where the drive took -S without an error, and only once. A speed some
 * other program had set before -S is not asked for, so it does not come back.
 *
 * libcdio's 0 is that request on Linux, where the kernel sends FFFFh for it
 * (v6.12 drivers/scsi/sr_ioctl.c:436), and wherever libcdio sends the
 * command itself (2.1.0 lib/driver/mmc/mmc_hl_cmds.c:209). Its FreeBSD
 * driver multiplies whatever it is given by 177, so there the largest number
 * that stays under FFFFh is asked. Drive I/O, verified on no drive here. */
#ifdef __FreeBSD__
#define CRIP_BEST_SPEED (0xffff / 177)
#else
#define CRIP_BEST_SPEED 0
#endif
static CdIo_t *crip_speed_set_cdio;

/* 1 if the drive's best speed was asked for and it reported no error, -1 if
 * asking failed, 0 where there was no speed to put back */
static int crip_speed_put_back(void)
{
    CdIo_t *cdio = crip_speed_set_cdio;
    if (!cdio)
        return 0;
    crip_speed_set_cdio = NULL;
    return cdio_set_speed(cdio, CRIP_BEST_SPEED) == DRIVER_OP_SUCCESS ? 1 : -1;
}

static void crip_speed_put_back_unlogged(void)
{
    if (crip_speed_put_back() < 0)
        cyanrip_log(NULL, 0, "Unable to ask the drive for its best speed again: it may "
                    "keep the speed -S asked for until it is set again or reset\n");
}

static void crip_speed_was_set(cyanrip_ctx *ctx)
{
    static int registered;
    crip_speed_set_cdio = ctx->cdio;
    if (!registered) {
        atexit(crip_speed_put_back_unlogged);
        registered = 1;
    }
}

/* After the declarations at exit, which are to be the rip's own speed, and
 * before a disc stop, which a command after it could undo. A signal's stop
 * sends it too: it is one command, and what it leaves behind outlasts the
 * run. */
static void crip_speed_at_exit(cyanrip_ctx *ctx)
{
    if (!crip_speed_set_cdio)
        return;
    crip_stall_wait_begin("the speed setting at exit");
    const int r = crip_speed_put_back();
    crip_stall_wait_end();
    ctx->speed_exit_text = crip_speed_at_exit_text(r < 0);
    /* -I has no closing block, as crip_stop_disc_at_exit() says */
    if (ctx->settings.print_info_only)
        cyanrip_log(ctx, 0, "Speed at exit:  %s\n", ctx->speed_exit_text);
}

/* .38'S DECLARATIONS AT EXIT (our round 45 lap 1 S13 (a) to (c), accepted in
 * Platterpus's lap 2 S11 and S12): the temperature and power state again,
 * and page 2Ah and GET PERFORMANCE, as the open asked them, so the record
 * says whether the read-speed cap moved within the run. Asked of a drive
 * the open's declarations were asked of, at the end of every run that
 * reaches it, -I's included; not after a signal's stop, which this would
 * lengthen, nor of a disc image. Read-only. */
static void crip_reply_ask(cyanrip_ctx *ctx, CripReply *r, enum CripReplyKind kind,
                           const uint8_t *cdb_bytes, int cdb_len, size_t alloc);
static void crip_read_drive_state(cyanrip_ctx *ctx, int at);
static void crip_read_exit_declarations(cyanrip_ctx *ctx)
{
    if (!ctx->drive_inquiry.asked || ctx->is_image || quit_now)
        return;
    ctx->drive_exit_asked = 1;
    crip_stall_wait_begin("the declarations at exit");
    crip_read_drive_state(ctx, 1);
    const uint8_t caps[10] = { 0x5a, 0, CDIO_MMC_CAPABILITIES_PAGE, 0, 0, 0, 0,
                               CRIP_REPLY_MAX >> 8, CRIP_REPLY_MAX & 0xff, 0 };
    crip_reply_ask(ctx, &ctx->drive_caps_page_exit, CRIP_REPLY_MODE_SENSE_10,
                   caps, sizeof(caps), CRIP_REPLY_MAX);
    const uint8_t perf[12] = { 0xac, 0x10, 0, 0, 0, 0, 0, 0,
                               CRIP_PERFORMANCE_DESCRIPTORS >> 8,
                               CRIP_PERFORMANCE_DESCRIPTORS & 0xff, 0x00, 0 };
    crip_reply_ask(ctx, &ctx->drive_performance_exit, CRIP_REPLY_PERFORMANCE,
                   perf, sizeof(perf), CRIP_PERFORMANCE_ALLOC);
    crip_stall_wait_end();
}

/* --STOP-DISC-AT-EXIT (drive_caps.h): START STOP UNIT with Immed = 1, Start
 * and LoEj 0, so the disc stops and the tray does not move, sent once after
 * the declarations at exit, and `Disc stop:` says what it came to. Linux
 * passes the command on a read-only open (v6.12
 * drivers/scsi/scsi_ioctl.c:274). The sense is asked on Linux only, as
 * crip_read_audio_recording() explains. Drive I/O, verified on no drive
 * here. */
static void crip_stop_disc_at_exit(cyanrip_ctx *ctx)
{
    char text[160];
    enum CripStopDisc state;

    if (!ctx->settings.stop_disc_at_exit)
        return;
    ctx->stop_disc_sense_read = CRIP_SENSE_READ_NONE;
    if (ctx->is_image) {
        state = CRIP_STOP_DISC_IMAGE;
    } else if (quit_now) {
        state = CRIP_STOP_DISC_SIGNAL;
    } else {
        mmc_cdb_t cdb = { { 0 } };
        uint8_t none[1] = { 0 };
        cdb.field[0] = 0x1b;  /* START STOP UNIT */
        cdb.field[1] = 0x01;  /* Immed */
        cdb.field[4] = 0x00;  /* Start 0, LoEj 0 */
        crip_stall_wait_begin("the disc stop");
        const driver_return_code_t rc = mmc_run_cmd(ctx->cdio, mmc_timeout_ms, &cdb,
                                                    SCSI_MMC_DATA_NONE, 0, none);
        crip_stall_wait_end();
        ctx->stop_disc_sent = 1;
        ctx->stop_disc_accepted = rc == DRIVER_OP_SUCCESS;
        state = ctx->stop_disc_accepted ? CRIP_STOP_DISC_ACCEPTED : CRIP_STOP_DISC_REFUSED;
        if (!ctx->stop_disc_accepted) {
            ctx->stop_disc_rc_text = cdio_driver_errmsg(rc);
#ifdef __linux__
            cdio_mmc_request_sense_t *sense = NULL;
            const int n = mmc_last_cmd_sense(ctx->cdio, &sense);
            if (n > 0 && sense) {
                ctx->stop_disc_sense_read = CRIP_SENSE_READ_PRESENT;
                ctx->stop_disc_sense_len = FFMIN(n, CRIP_SENSE_MAX);
                memcpy(ctx->stop_disc_sense, sense, ctx->stop_disc_sense_len);
            }
            free(sense);
#else
            ctx->stop_disc_sense_read = CRIP_SENSE_READ_NOT_ASKED;
#endif
        }
    }
    /* A rip's line goes in its closing block, after `Read stalls:`, which
     * cyanrip_log_finish_report() prints; -I has no closing block, so its
     * line is printed here, last before the footer */
    snprintf(ctx->stop_disc_line, sizeof(ctx->stop_disc_line), "%s",
             crip_stop_disc_text(text, sizeof(text), state, ctx->stop_disc_sense_read,
                                 ctx->stop_disc_sense, ctx->stop_disc_sense_len,
                                 ctx->stop_disc_rc_text));
    if (ctx->settings.print_info_only)
        cyanrip_log(ctx, 0, "Disc stop:      %s\n", ctx->stop_disc_line);
}

/* `Lock at exit:` (.40; drive_caps.h), from page 2Ah as
 * crip_read_exit_declarations() just read it, before cyanrip_ctx_end() sends
 * the release: only where the header said the lock was held, since every
 * other `Tray lock:` already says there was none. Sends nothing itself. */
static void crip_read_lock_at_exit(cyanrip_ctx *ctx)
{
    const CripReply *page = &ctx->drive_caps_page_exit;
    enum CripLockAtExit s;

    if (!ctx->tray_lock_asked || ctx->tray_lock != CRIP_TRAY_LOCK_HELD)
        return;
    if (ctx->drive_exit_asked)
        s = page->answered ? crip_lock_at_exit_parse(page->bytes, page->nb_bytes) :
                             CRIP_LOCK_EXIT_NOT_ANSWERED;
    else
        s = quit_now ? CRIP_LOCK_EXIT_SIGNAL : CRIP_LOCK_EXIT_NOT_ASKED;
    ctx->lock_exit_text = crip_lock_at_exit_text(s);
    /* -I has no closing block, as crip_stop_disc_at_exit() says */
    if (ctx->settings.print_info_only)
        cyanrip_log(ctx, 0, "Lock at exit:   %s\n", ctx->lock_exit_text);
}

/* --MEASURE-ACCURATE-STREAM (drive_caps.h). The two constants drive_caps.h
 * keeps without libcdio's or cache_probe.h's headers, held to theirs. */
_Static_assert(CRIP_STREAM_SECTOR_BYTES == CDIO_CD_FRAMESIZE_RAW,
               "a read's sector is libcdio's raw audio sector");
_Static_assert(CRIP_STREAM_CACHED_BELOW_US == CRIP_CACHE_HIT_BELOW_US,
               "a cached re-read is timed as --cache-probe times one");

/* One read of the measurement: cdio_read_audio_sectors(), as the cdda layer
 * reads without --read-c2, bracketed for the stall watchdog as
 * cache_probe.c's reads are, on its track 0, which says no track is being
 * ripped. Nothing more is read once a signal has asked the run to stop. */
static int crip_stream_read(void *opaque, uint8_t *buf, int32_t lsn, int sectors,
                            int64_t *us)
{
    cyanrip_ctx *ctx = opaque;
    if (quit_now)
        return CRIP_STREAM_READ_STOP;
    crip_stall_read_begin(0, lsn);
    const int64_t t0 = av_gettime_relative();
    const driver_return_code_t rc = cdio_read_audio_sectors(ctx->cdio, buf, lsn, sectors);
    const int64_t took = av_gettime_relative() - t0;
    crip_stall_read_end();
    if (us)
        *us = took;
    return rc;
}

/* Before the header, so `Accurate stream measured:` can follow `Accurate
 * stream:` in it; after the TOC, for the tracks, and after any -S, so the
 * reads are at the speed the rip reads at. In the longest audio track, from
 * its first sector to its last as the rip reads them, a CD-Extra's session
 * gap already cut. The sectors read past the span before each read are
 * paranoia's cache model's, the size `Cache model:` prints when paranoia is
 * on. Drive I/O, verified on no drive here. */
static void crip_measure_accurate_stream(cyanrip_ctx *ctx)
{
    CripStreamMeasure *m = &ctx->stream_measured;
    CripStreamTrack tracks[CDIO_CD_MAX_TRACKS];

    if (ctx->is_image) {
        m->state = CRIP_STREAM_MEASURE_IMAGE;
        return;
    }
    const int nb = FFMIN(ctx->nb_cd_tracks, CDIO_CD_MAX_TRACKS);
    for (int i = 0; i < nb; i++) {
        const cyanrip_track *t = &ctx->tracks[i];
        tracks[i] = (CripStreamTrack){
            .first = FFMAX(t->start_lsn, ctx->start_lsn),
            .last  = FFMIN(t->end_lsn, ctx->audio_end_lsn),
            .audio = !t->track_is_data,
        };
    }
    if (!crip_stream_plan(m, tracks, nb, cdio_paranoia_cachemodel_size(ctx->paranoia, -1)))
        return;
    crip_stream_measure(m, crip_stream_read, ctx);
    if (m->state == CRIP_STREAM_MEASURE_READ_FAILED)
        m->failed_rc_text = cdio_driver_errmsg(m->failed_rc);
}

/* F1, OUR ROUND 44 LAP 3 S20: A CAUSE AND A NEXT STEP AFTER A FAILED OPEN.
 *
 * libcdio says only that it could not open the path. This opens it itself,
 * read-only and without waiting for a disc (O_NONBLOCK, as a drive with no
 * medium must be opened), closes it at once, and says what the system said:
 * its reason, or that the open succeeded, in which case the refusal was
 * libcdio's and any lines above are its own. Where the reason is a
 * permission and the path's group is not one of this process's groups, it
 * names the group. Nothing is read or sent to a drive. After an open that
 * succeeded, a .toc's next step follows (crip_toc_folder_hint()). */
static void crip_toc_folder_hint(cyanrip_ctx *ctx, const char *path);

static void crip_explain_open_failure(cyanrip_ctx *ctx, const char *path)
{
#ifdef O_NONBLOCK
    const int flags = O_RDONLY | O_NONBLOCK;
#else
    const int flags = O_RDONLY;
#endif
    errno = 0;
    int fd = open(path, flags);
    const int err = errno;
    if (fd >= 0) {
        close(fd);
        cyanrip_log(ctx, 0, "open(2) of %s: succeeded, so the refusal is libcdio's "
                    "(any lines above are its own)\n", path);
        crip_toc_folder_hint(ctx, path);
        return;
    }
    cyanrip_log(ctx, 0, "open(2) of %s: %s\n", path, strerror(err));
#ifndef _WIN32
    struct stat st;
    if ((err != EACCES && err != EPERM) || stat(path, &st))
        return;
    if (st.st_gid == getegid())
        return;
    int n = getgroups(0, NULL);
    gid_t *groups = n > 0 ? calloc(n, sizeof(*groups)) : NULL;
    if (groups)
        n = getgroups(n, groups);
    for (int i = 0; groups && i < n; i++) {
        if (groups[i] == st.st_gid) {
            free(groups);
            return;
        }
    }
    free(groups);
    const struct group *g = getgrgid(st.st_gid);
    if (g && g->gr_name)
        cyanrip_log(ctx, 0, "%s belongs to group %s, and this user is not in it.\n",
                    path, g->gr_name);
    else
        cyanrip_log(ctx, 0, "%s belongs to group %u, and this user is not in it.\n",
                    path, (unsigned)st.st_gid);
#endif
}

/* F24'S SECOND STEP, OUR ROUND 44 LAP 3 S33: A RIP NEVER OVERWRITES A FILE
 * WITHOUT BEING TOLD TO.
 *
 * Without --overwrite-existing, each file this run would write is looked for
 * in each output format's folder, and the first there is named and the run
 * refuses, at 64. In three places, because a name is known in three stages:
 *
 *  - before the log opens, the log (unless -J) and the cue sheet
 *    (crip_refuse_overwrite_records()). Opening the log would truncate an
 *    earlier rip's, the one file a refusal must not cost, so this refusal is
 *    on stdout only, and nothing has been read: S33's own line.
 *  - once every tag a name can use is set, after -t's and before any track
 *    is read, each track to be ripped (each data track too, unless they are
 *    skipped) and each cover art (crip_refuse_overwrite_files()). The TOC,
 *    and the Gaps searches, have been read by then, so the line says no
 *    track was, and the log has it.
 *  - at each file's open (cyanrip_encode.c, coverart.c, crip_copy_data_track()),
 *    for a name that took a tag the track's own read set, the disc's ISRC
 *    among them, or a file made since: that track stops the rip.
 *
 * A path that cannot be rendered is left to the code that renders it. */
/* Names `path`, with `read` saying what was read, when a file is there; frees
 * the path either way. Nonzero when one is. */
static int crip_refuse_existing(cyanrip_ctx *ctx, char *path, const char *read)
{
    const int exists = cyanrip_file_exists(path);
    if (exists)
        cyanrip_log(ctx, 0, "%s already exists and this rip would overwrite it; "
                    "%s. Pass --overwrite-existing to replace it, "
                    "or choose another folder with -D.\n", path, read);
    av_free(path);
    return exists;
}

static int crip_refuse_overwrite_records(cyanrip_ctx *ctx)
{
    for (int f = 0; f < ctx->settings.outputs_num; f++) {
        const cyanrip_out_fmt *fmt = &crip_fmt_info[ctx->settings.outputs[f]];
        if (!ctx->settings.generate_cue_only &&
            crip_refuse_existing(ctx, crip_get_path(ctx, CRIP_PATH_LOG, 0, fmt, NULL),
                                 "nothing was read"))
            return 1;
        if (crip_refuse_existing(ctx, crip_get_path(ctx, CRIP_PATH_CUE, 0, fmt, NULL),
                                 "nothing was read"))
            return 1;
    }
    return 0;
}

/* Whether this run is to write a file for the track */
static int crip_track_wanted(const cyanrip_ctx *ctx, const cyanrip_track *t)
{
    if (t->track_is_data && ctx->settings.disable_data_tracks)
        return 0;
    int wanted = ctx->settings.rip_indices_count == -1;
    for (int k = 0; !wanted && k < ctx->settings.rip_indices_count; k++)
        wanted = ctx->settings.rip_indices[k] == t->number;
    return wanted;
}

static char *crip_track_path(cyanrip_ctx *ctx, const cyanrip_out_fmt *fmt, cyanrip_track *t)
{
    return crip_get_path(ctx, t->track_is_data ? CRIP_PATH_DATA : CRIP_PATH_TRACK, 0, fmt, t);
}

/* TWO TRACKS WHOSE FILES HAVE ONE NAME (US-114, Platterpus's round 48 lap 10
 * S18). With -F "{title}" and one title for both, the second was written over
 * the first, under a warning, and the rip ended `yes (2 of 2 tracks)` at exit
 * 0 with one of them lost. That is a rip overwriting a file of its own, so it
 * is refused where S33's are: here, before any track is read, and at the
 * second file's open where the name has a tag that only the track's own read
 * sets, which is its ISRC. Nothing overrides it: --overwrite-existing is for
 * what was there before. */
static int crip_refuse_shared_names(cyanrip_ctx *ctx)
{
    const char *schemes[] = { ctx->settings.folder_name_scheme, ctx->settings.track_name_scheme };
    for (int i = 0; i < FF_ARRAY_ELEMS(schemes); i++)
        if (schemes[i] && strstr(schemes[i], "isrc"))
            return 0;

    int shared = 0;
    for (int f = 0; !shared && f < ctx->settings.outputs_num; f++) {
        const cyanrip_out_fmt *fmt = &crip_fmt_info[ctx->settings.outputs[f]];
        char *paths[FF_ARRAY_ELEMS(ctx->tracks)] = { NULL };
        for (int i = 0; !shared && i < ctx->nb_tracks; i++) {
            if (!crip_track_wanted(ctx, &ctx->tracks[i]))
                continue;
            paths[i] = crip_track_path(ctx, fmt, &ctx->tracks[i]);
            for (int j = 0; !shared && paths[i] && j < i; j++) {
                shared = paths[j] && !strcmp(paths[i], paths[j]);
                if (shared)
                    cyanrip_log(ctx, 0, "Tracks %i and %i would both be written to %s; "
                                "no track was read. Put {track} in the naming scheme "
                                "with -F, so that each has a name of its own.\n",
                                ctx->tracks[j].number, ctx->tracks[i].number, paths[i]);
            }
        }
        for (int i = 0; i < ctx->nb_tracks; i++)
            av_free(paths[i]);
    }
    return shared;
}

static int crip_refuse_overwrite_files(cyanrip_ctx *ctx)
{
    const char *read = "no track was read";
    for (int f = 0; f < ctx->settings.outputs_num; f++) {
        const cyanrip_out_fmt *fmt = &crip_fmt_info[ctx->settings.outputs[f]];
        for (int i = 0; i < ctx->nb_tracks; i++) {
            cyanrip_track *t = &ctx->tracks[i];
            if (crip_track_wanted(ctx, t) &&
                crip_refuse_existing(ctx, crip_track_path(ctx, fmt, t), read))
                return 1;
        }
        for (int i = 0; i < ctx->nb_cover_arts; i++)
            if (crip_refuse_existing(ctx, crip_get_path(ctx, CRIP_PATH_COVERART, 0, fmt,
                                                        &ctx->cover_arts[i]), read))
                return 1;
    }
    return 0;
}

static void cyanrip_ctx_end(cyanrip_ctx **s)
{
    cyanrip_ctx *ctx;
    if (!s || !*s)
        return;
    ctx = *s;

    /* Before the drive is closed or ejected: a held tray refuses an eject. */
    if (ctx->cdio && crip_tray_locked_cdio == ctx->cdio)
        crip_tray_unlock();
    if (ctx->cdio && crip_speed_set_cdio == ctx->cdio)
        crip_speed_put_back_unlogged();

    for (int i = 0; i < ctx->nb_tracks; i++)
        free_track(ctx, &ctx->tracks[i]);

    for (int i = 0; i < ctx->nb_cover_arts; i++)
        crip_free_art(&ctx->cover_arts[i]);

    cyanrip_finalize_ebur128(ctx, 0);
    crip_free_fingerprint(ctx);
    av_free(ctx->mb_submission_url);

    if (ctx->paranoia)
        cdio_paranoia_free(ctx->paranoia);
    if (ctx->drive)
        cdio_cddap_close_no_free_cdio(ctx->drive);
    if (ctx->settings.eject_on_success_rip && !ctx->total_error_count &&
        (ctx->mcap & CDIO_DRIVE_CAP_MISC_EJECT) && ctx->cdio && !quit_now)
        cdio_eject_media(&ctx->cdio);
    else if (ctx->cdio)
        cdio_destroy(ctx->cdio);

    free(ctx->settings.dev_path);
    av_dict_free(&ctx->settings.encoder_opts);
    av_dict_free(&ctx->meta);
    av_dict_free(&ctx->cdtext);
    av_dict_free(&ctx->naming_warned);
    av_dict_free(&ctx->files_written);
    av_freep(&ctx);

    *s = NULL;
}

static const paranoia_mode_t paranoia_level_map[] = {
    [0] = PARANOIA_MODE_DISABLE, /* Disable everything */
    [1] = PARANOIA_MODE_OVERLAP, /* Perform overlapped reads */
    [2] = PARANOIA_MODE_OVERLAP | PARANOIA_MODE_VERIFY, /* Perform and verify overlapped reads */
    [3] = PARANOIA_MODE_FULL ^ PARANOIA_MODE_NEVERSKIP, /* Maximum, but do allow skipping sectors */
};
const int crip_max_paranoia_level = (sizeof(paranoia_level_map) / sizeof(paranoia_level_map[0])) - 1;

/*
* Whether the string ends with suffix
*/
static int cyanrip_ends_with(const char *str, const char *suffix)
{
    size_t lenstr = strlen(str);
    size_t lensuffix = strlen(suffix);

    if (lensuffix > lenstr)
        return 0;

    return !strncmp(str + lenstr - lensuffix, suffix, lensuffix);
}

/*
* Open device
 */
static CdIo_t *cyanrip_open_dev(const char *dev_path)
{
    if (cyanrip_ends_with(dev_path, ".bin"))
        return cdio_open_bincue(dev_path);
    else if (cyanrip_ends_with(dev_path, ".cue"))
        return cdio_open_cue(dev_path);
    else if (cyanrip_ends_with(dev_path, ".nrg"))
        return cdio_open_nrg(dev_path);
    else if (cyanrip_ends_with(dev_path, ".toc"))
        return cdio_open_cdrdao(dev_path);

    return cdio_open(dev_path, DRIVER_UNKNOWN);
}

/* US-62'S LAST PART, FINDING 13 OF THE DOCS AUDIT OF 2026-12-05: A .TOC
 * OPENED FROM ANOTHER FOLDER.
 *
 * libcdio's cdrdao driver joins each file a .toc names to the .toc's folder
 * and then opens the name as written (lib/driver/image/cdrdao.c gives
 * cdio_stdio_new() psz_field, not psz_filename), so a relative name is found
 * from the current folder; docs/KNOWN-ISSUES.md has it. Read in libcdio
 * 2.1.0, 2.2.0, 2.3.0 and 2.4.0; libcdio's master after 2.4.0 opens the
 * joined name, so the line is printed only where the libcdio running is
 * 2.4.0 or older. Called after a refusal of a path open(2) opened, it names
 * the next step when the path is a .toc outside the current folder: run from
 * the .toc's folder. The folders are compared by device and inode, which
 * have no meaning in Windows' stat(), so not on Windows. */
static void crip_toc_folder_hint(cyanrip_ctx *ctx, const char *path)
{
#ifndef _WIN32
    if (!cyanrip_ends_with(path, ".toc") || libcdio_version_num > 20400)
        return;
    const char *slash = strrchr(path, '/');
    if (!slash)
        return; /* named from the current folder */
    char *dir = slash == path ? av_strdup("/") : av_strndup(path, slash - path);
    struct stat in, here;
    if (dir && !stat(dir, &in) && !stat(".", &here) &&
        (in.st_dev != here.st_dev || in.st_ino != here.st_ino))
        cyanrip_log(ctx, 0, "libcdio opens the files a .toc names relative to the "
                    "current folder, not the .toc's own: change to %s, then run "
                    "cyanrip again with -d %s.\n", dir, slash + 1);
    av_free(dir);
#else
    (void)ctx;
    (void)path;
#endif
}

/* WITH PARANOIA DISABLED (-P 0), A READ THAT FAILS OUTRIGHT NEVER RETURNED.
 *
 * In disable mode libcdio-paranoia starts every block read with
 * paranoia_resetall(), so a block in which no sector reads leaves its root
 * empty. Its skip then writes the zero frame it fills with at word 0, not at
 * the cursor, because an empty root gives it nothing else to go by
 * (verify_skip_case()), and the next read resets the root again: the loop
 * never reaches the sector it was asked for. Read from libcdio-paranoia at
 * 384f4da (lib/paranoia/paranoia.c, i_read_c_block() and verify_skip_case()),
 * and seen on the installed 10.2+2.0.1: one sector failed by tests/badsector.c
 * gave 17,498 of the same one-sector seek in six seconds and no return. On an
 * image the block is the 16-sector cache model below, one read request, so one
 * bad sector was enough; on a drive at the default 1200 it takes a stretch
 * long enough to fail every request in a block. Every other level keeps
 * paranoia's own handling, which does return.
 *
 * So at -P 0 the cdda layer's read is wrapped, and a request that comes back
 * short is completed one sector at a time. A sector that still will not read
 * is filled with zeros, the way paranoia pads a short read itself; the cdda
 * layer has already logged it ("Unable to access sector N: skipping"), and
 * cyanrip_read_frame() reports that and counts the error, so the track reads
 * `with errors`. Reads that succeed take exactly the path they took before,
 * so paranoia's counters and every checksum are unchanged. A missing medium is
 * passed back as a failure, so paranoia still stops on it. */
static long (*crip_cdda_read_audio)(cdrom_drive_t *d, void *p, lsn_t begin,
                                    long sectors);
/* The cdda layer's own read, beneath crip_read_audio_recording(). */
static long (*crip_cdda_read_audio_lib)(cdrom_drive_t *d, void *p, lsn_t begin,
                                        long sectors);
static long crip_read_audio_recording(cdrom_drive_t *d, void *p, lsn_t begin,
                                      long sectors);
/* --read-c2's read, and the cdda layer's beneath it: crip_read_audio_c2() */
static long (*crip_cdda_read_audio_c2_lib)(cdrom_drive_t *d, void *p, lsn_t begin,
                                           long sectors);
static long crip_read_audio_c2(cdrom_drive_t *d, void *p, lsn_t begin, long sectors);

static long crip_read_audio_salvaging(cdrom_drive_t *d, void *p, lsn_t begin,
                                      long sectors)
{
    long got = crip_cdda_read_audio(d, p, begin, sectors);

    /* A NULL buffer is paranoia's cache-defeat seek, which only times a read
     * and checks for one sector; it is not data and is passed through. */
    if (!p || sectors <= 0 || got >= sectors)
        return got;
#ifdef ENOMEDIUM
    if (got < 0 && errno == ENOMEDIUM)
        return got;
#endif
    if (got < 0)
        got = 0;

    for (long i = got; i < sectors; i++) {
        uint8_t *dst = (uint8_t *)p + i * CDIO_CD_FRAMESIZE_RAW;
        if (crip_cdda_read_audio(d, dst, begin + i, 1) == 1)
            continue;
#ifdef ENOMEDIUM
        if (errno == ENOMEDIUM)
            return -1;
#endif
        memset(dst, 0, CDIO_CD_FRAMESIZE_RAW);
    }

    return sectors;
}

/* Logs a library's multi-line message one line at a time, so each of its own
 * line breaks is still a line break while everything inside a line is escaped
 * as every value is (log_escape.c). For a message with nothing to escape this
 * writes exactly what "%s" did.
 *
 * Used for paranoia's identify messages and its read errors ("010: Unable to
 * access sector N: skipping..."), which arrive as one string of lines.
 *
 * A VALUE'S NEWLINE IS THE VALUE'S (US-1, our round 44 lap 3 S13). The
 * identify message names the source libcdio opened, "Checking <source> for
 * cdrom...", and the drive's INQUIRY strings, "CDROM sensed: <vendor> <model>
 * <revision>" (libcdio-paranoia 10.2+2.0.2, lib/cdda_interface/
 * scan_devices.c:199-200 and :320-321). Until `.37` a newline inside either
 * started a line of its own here. `values` lists those strings as paranoia
 * holds them, given at the identify calls and none for its read errors. A
 * newline inside an occurrence of one stays in its line and is escaped,
 * `<U+000A>`, as every value's is, and only the newlines between them end a
 * line. A value with no newline changes nothing. */
static void crip_log_library_text(cyanrip_ctx *ctx, const char *text,
                                  const char *const *values, int nb_values)
{
    const size_t len = strlen(text);
    char *held = NULL;   /* held[i]: byte i is inside a value with a newline */

    for (int v = 0; v < nb_values; v++) {
        const char *val = values[v];
        if (!val || !strchr(val, '\n'))
            continue;
        const size_t vlen = strlen(val);
        if (!held && !(held = calloc(len ? len : 1, 1)))
            break;   /* out of memory: every newline ends a line, as before */
        for (const char *at = strstr(text, val); at; at = strstr(at + 1, val))
            memset(held + (at - text), 1, vlen);
    }

    size_t start = 0;
    for (size_t i = 0; i < len; i++) {
        if (text[i] != '\n' || (held && held[i]))
            continue;
        cyanrip_log(ctx, 0, "%.*s\n", (int)(i - start), text + start);
        start = i + 1;
    }
    if (start < len)
        cyanrip_log(ctx, 0, "%s", text + start);
    free(held);
}


/* WHAT THE DRIVE DECLARES, ASKED IN FULL (drive_caps.h), once before ripping
 * and kept as it answered, for the --diagnostics record. Six standard
 * read-only commands: INQUIRY, GET CONFIGURATION for every feature from
 * feature 0, and MODE SENSE (10) for every page (3Fh) under each of the four
 * page controls. libcdio's mmc_mode_sense_10() masks the page control off,
 * so these CDBs are built here. A drive may refuse one, often the saved
 * values; that is kept as asked and not answered. Nothing here sends MODE
 * SELECT, since a page a ripper changes is a drive state every later program
 * inherits, nor any vendor command. */
static void crip_reply_ask(cyanrip_ctx *ctx, CripReply *r, enum CripReplyKind kind,
                           const uint8_t *cdb_bytes, int cdb_len, size_t alloc)
{
    mmc_cdb_t cdb = { { 0 } };

    memcpy(cdb.field, cdb_bytes, cdb_len);
    memset(r->bytes, 0, sizeof(r->bytes));
    r->asked = 1;
    r->answered = mmc_run_cmd(ctx->cdio, mmc_timeout_ms, &cdb, SCSI_MMC_DATA_READ,
                              alloc, r->bytes) == DRIVER_OP_SUCCESS;
    if (!r->answered)
        return;
    const size_t whole = crip_reply_length(kind, r->bytes, alloc);
    r->length = (int)whole;
    r->nb_bytes = (int)(whole < alloc ? whole : alloc);
}

/* .38 (our round 45 lap 1 S13 (a) and (b); drive_caps.h): LOG SENSE's
 * Supported Log Pages (00h) and Temperature (0Dh) pages, current cumulative
 * values, and GET EVENT STATUS NOTIFICATION's power management class,
 * polled, into slot `at` of each: 0 at open, 1 at exit. Read-only; a drive
 * that refuses one is kept as not answered.
 *
 * LOG SENSE goes only to a device that answered INQUIRY, as the vendor query
 * below does, and is otherwise not asked: its record fields are then null.
 * libcdio's Linux driver names a failed command for its info log with
 * mmc_cmd2str(), which strdup()s a name for an opcode outside its table and
 * nobody frees it (KNOWN-ISSUES.md, *Known external bugs*). LOG SENSE, 4Dh,
 * is outside it; GET EVENT STATUS NOTIFICATION is inside. `-d /dev/null -I`
 * under AddressSanitizer is where the leak showed, 13 bytes a refusal. */
#define CRIP_ATIP_ALLOC  64
#define CRIP_LOG_ALLOC   252
#define CRIP_EVENT_ALLOC 8
static void crip_read_drive_state(cyanrip_ctx *ctx, int at)
{
    const uint8_t pages[10] = { 0x4d, 0, 0x40 | 0x00, 0, 0, 0, 0,
                                CRIP_LOG_ALLOC >> 8, CRIP_LOG_ALLOC & 0xff, 0 };
    const uint8_t temp[10]  = { 0x4d, 0, 0x40 | 0x0d, 0, 0, 0, 0,
                                CRIP_LOG_ALLOC >> 8, CRIP_LOG_ALLOC & 0xff, 0 };
    const uint8_t power[10] = { 0x4a, 0x01, 0, 0, 0x04, 0, 0,
                                CRIP_EVENT_ALLOC >> 8, CRIP_EVENT_ALLOC & 0xff, 0 };
    if (ctx->drive_inquiry.answered) {
        crip_reply_ask(ctx, &ctx->drive_log_pages[at], CRIP_REPLY_LOG_SENSE,
                       pages, sizeof(pages), CRIP_LOG_ALLOC);
        crip_reply_ask(ctx, &ctx->drive_temperature[at], CRIP_REPLY_LOG_SENSE,
                       temp, sizeof(temp), CRIP_LOG_ALLOC);
    }
    crip_reply_ask(ctx, &ctx->drive_power[at], CRIP_REPLY_TOC, power,
                   sizeof(power), CRIP_EVENT_ALLOC);
}

static void crip_read_declarations(cyanrip_ctx *ctx)
{
    const uint8_t inquiry[6] = { 0x12, 0, 0, 0, CRIP_INQUIRY_MAX, 0 };
    const uint8_t config[10] = { 0x46, 0, 0, 0, 0, 0, 0,
                                 CRIP_REPLY_MAX >> 8, CRIP_REPLY_MAX & 0xff, 0 };

    crip_reply_ask(ctx, &ctx->drive_inquiry, CRIP_REPLY_INQUIRY, inquiry,
                   sizeof(inquiry), CRIP_INQUIRY_MAX);
    crip_reply_ask(ctx, &ctx->drive_configuration, CRIP_REPLY_CONFIGURATION,
                   config, sizeof(config), CRIP_REPLY_MAX);
    for (int pc = 0; pc < 4; pc++) {
        const uint8_t sense[10] = { 0x5a, 0, (uint8_t)(pc << 6 | 0x3f), 0, 0, 0, 0,
                                    CRIP_REPLY_MAX >> 8, CRIP_REPLY_MAX & 0xff, 0 };
        crip_reply_ask(ctx, &ctx->drive_mode_pages[pc], CRIP_REPLY_MODE_SENSE_10,
                       sense, sizeof(sense), CRIP_REPLY_MAX);
    }

    /* .38 (our round 45 lap 1 S11): the ATIP, READ TOC/PMA/ATIP format
     * 0100b with MSF set, which only a recordable disc answers with a
     * descriptor (drive_caps.h). Then the state the exit asks again. */
    const uint8_t atip[10] = { 0x43, 0x02, 0x04, 0, 0, 0, 0,
                               CRIP_ATIP_ALLOC >> 8, CRIP_ATIP_ALLOC & 0xff, 0 };
    crip_reply_ask(ctx, &ctx->drive_atip, CRIP_REPLY_TOC, atip, sizeof(atip),
                   CRIP_ATIP_ALLOC);
    crip_read_drive_state(ctx, 0);

    /* The one exception to "nor any vendor command" above: a read-only
     * vendor query from drive_caps.h's table, sent only when the caller asks
     * with --read-vendor-settings, and only to a drive whose INQUIRY vendor a
     * row names. Every other drive is sent nothing more. */
    if (!ctx->settings.read_vendor_settings || !ctx->drive_inquiry.answered)
        return;
    ctx->drive_vendor_query = crip_vendor_query_for(ctx->drive_inquiry.bytes,
                                                    ctx->drive_inquiry.nb_bytes);
    if (ctx->drive_vendor_query)
        crip_reply_ask(ctx, &ctx->drive_vendor, CRIP_REPLY_FIXED,
                       ctx->drive_vendor_query->cdb,
                       sizeof(ctx->drive_vendor_query->cdb),
                       ctx->drive_vendor_query->alloc);
}

/* Name a drive command after the open for the stall watchdog, which prints
 * `Still waiting: <name> has not returned after Ns` if it blocks. Measured
 * 2026-11-05 and 2026-11-06 on the BDR-209D: a `-I` read sat silent for 110 s
 * after `Opening drive...`, and again after `Track 2 info:`, inside commands
 * no heartbeat covered, so the capture could not say what it waited on. */
static void crip_wait_begin_track(const char *what, int track)
{
    char name[64];
    snprintf(name, sizeof(name), "%s for track %i", what, track);
    crip_stall_wait_begin(name);
}

/* A run that ends between the drive's open and the disc's set-up, the most
 * likely end on a drive this program has not met (US-81). The record keeps
 * what the drive had answered, which went with the context until .40, and
 * where no record was asked for, the last line says how to get one: a person
 * reporting such a failure had no way to know it existed. Not for a disc
 * image, which has no drive to answer. Each caller returns its own error,
 * so tools/gen-provider-contract.py still reads its message as fatal. */
static void crip_setup_failed(cyanrip_ctx **s)
{
    cyanrip_ctx *ctx = *s;
    crip_diag_snapshot_drive(ctx);
    if (!ctx->is_image && !crip_diag_enabled())
        cyanrip_log(ctx, 0, "To report this, run the same command again with "
                    "--diagnostics FILE added: the file records what the drive answered.\n");
    cyanrip_ctx_end(s);
}

/* An image's byte order from the sectors of it that read, where the library
 * gave it up for one that does not: 1 for the high byte first. Music moves
 * little from one sample to the next, and read the wrong way round it jumps,
 * so it is the order that jumps less than half as much as the other. The five
 * first sectors of each audio track that read and are not silent, looked for
 * in its first ten seconds. Where that does not say, as for noise, the low
 * byte first, as a drive gives it. */
static int crip_guess_bigendian(cdrom_drive_t *d)
{
    int16_t buf[CD_FRAMEWORDS];
    uint64_t jumps[2] = { 0 }; /* as it is held, and swapped */

    /* This machine's own order, so that a read swaps nothing */
    d->bigendianp = AV_HAVE_BIGENDIAN;

    for (int i = 1; i <= d->tracks; i++) {
        if (cdio_cddap_track_audiop(d, i) != 1)
            continue;
        const lsn_t first = cdio_cddap_track_firstsector(d, i);
        const lsn_t last = FFMIN(cdio_cddap_track_lastsector(d, i), first + 749);
        int got = 0;
        for (lsn_t lsn = first; lsn <= last && got < 5; lsn++) {
            uint64_t j[2] = { 0 };
            if (cdio_cddap_read(d, buf, lsn, 1) != 1)
                continue;
            for (int w = 2; w < CD_FRAMEWORDS; w++) {
                j[0] += FFABS(buf[w] - buf[w - 2]);
                j[1] += FFABS((int16_t)av_bswap16(buf[w]) - (int16_t)av_bswap16(buf[w - 2]));
            }
            got += j[0] || j[1];
            jumps[0] += j[0];
            jumps[1] += j[1];
        }
    }

    char *msg = cdio_cddap_errors(d);
    if (msg)
        cdio_cddap_free_messages(msg);
    return jumps[!AV_HAVE_BIGENDIAN] * 2 < jumps[AV_HAVE_BIGENDIAN];
}

static int cyanrip_ctx_init(cyanrip_ctx **s, cyanrip_settings *settings)
{
    cyanrip_ctx *ctx = av_mallocz(sizeof(cyanrip_ctx));
    if (!ctx)
        return AVERROR(ENOMEM);

    memcpy(&ctx->settings, settings, sizeof(cyanrip_settings));

    if (ctx->settings.print_info_only)
        ctx->settings.eject_on_success_rip = 0;

    /* Some ReplayGain and AcoustID tags are only known once every track has
     * been ripped, so each file is written again then */
    ctx->separate_writeout = ctx->settings.enable_replaygain ||
                             crip_acoustid_enabled(ctx);

    cdio_init();

    if (!ctx->settings.dev_path) {
        ctx->settings.dev_path = cdio_get_default_device(NULL);
        if (!ctx->settings.dev_path) {
            cyanrip_log(ctx, 0, "No device specified and unable to get default device!\n");
            /* F1, our round 44 lap 3 S20: the next step. */
            cyanrip_log(ctx, 0, "libcdio found no CD drive; connect one, or name it with -d, for example -d /dev/sr0.\n");
            cyanrip_ctx_end(&ctx);
            return AVERROR(EINVAL);
        }
    }

    /* --LOCK-TRAY OPENS A LINUX DRIVE FOR WRITING (.38, our round 45 lap 1
     * S6 to S9, accepted in Platterpus's lap 2 S6). Linux passes PREVENT
     * ALLOW MEDIUM REMOVAL from a process without CAP_SYS_RAWIO only on a
     * device opened for writing (v6.12 drivers/scsi/scsi_ioctl.c:335-341),
     * and libcdio opens one read-only unless asked for its MMC_RDWR access
     * mode, O_RDWR | O_NONBLOCK (lib/driver/gnu_linux.c, 2.1.0 to 2.3.0).
     * Audio is read with READ CD in every access mode, so a rip reads the
     * same. The kernel drops the lock on the device's last close, so it ends
     * with the process, SIGKILL included, once nothing else holds the drive
     * open (drivers/cdrom/cdrom.c:1268-1270).
     *
     * When the write open fails, the drive is opened read-only as without
     * the flag and crip_tray_lock() sends nothing; the reason comes from an
     * open of cyanrip's own, since libcdio returns none. Only a device is
     * tried, never an image, and only on Linux, whose access mode this is.
     * Drive I/O, verified on no drive here: HW-26. */
#ifdef __linux__
    if (ctx->settings.lock_tray &&
        cdio_is_device(ctx->settings.dev_path, DRIVER_LINUX)) {
        ctx->tray_write_open_tried = 1;
        ctx->cdio = cdio_open_am(ctx->settings.dev_path, DRIVER_LINUX, "MMC_RDWR");
        ctx->tray_write_open_ok = !!ctx->cdio;
        if (!ctx->cdio) {
            int fd = open(ctx->settings.dev_path, O_RDWR | O_NONBLOCK);
            ctx->tray_write_open_errno = fd < 0 ? errno : 0;
            if (fd >= 0)
                close(fd);
        }
    }
#endif
    if (!ctx->cdio)
        ctx->cdio = cyanrip_open_dev(ctx->settings.dev_path);
    if (!ctx->cdio) {
        cyanrip_log(ctx, 0, "Unable to open device: %s\n", ctx->settings.dev_path);
        crip_explain_open_failure(ctx, ctx->settings.dev_path);
        cyanrip_ctx_end(&ctx);
        return AVERROR(EINVAL);
    }
    /* .38: what each time in the record counts from (diagnostics.h) */
    crip_diag_note_open();

    cdio_get_drive_cap(ctx->cdio, &ctx->rcap, &ctx->wcap, &ctx->mcap);
    ctx->is_image = crip_is_image_driver(ctx);

    /* What the drive declares about accurate stream, for the log's header.
     * libcdio reads page 2Ah for the caps above but keeps no bit for it, so
     * the page is asked for again. An image has no drive to ask. */
    switch (cdio_get_driver_id(ctx->cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        ctx->accurate_stream = CRIP_ACCURATE_STREAM_IMAGE;
        ctx->disc_profile = CRIP_PROFILE_IMAGE;
        break;
    default: {
        /* GET CONFIGURATION's current profile, from its feature header. The
         * command is the one libcdio's mmc_get_disctype() sends, every
         * feature into 500 bytes from feature 0, with a timeout of 0 for
         * libcdio's default, mmc_timeout_ms; its search of the reply is not
         * used, for the reason crip_current_profile_parse() gives. */
        uint8_t conf[500] = { 0 };
        ctx->disc_profile = mmc_get_configuration(ctx->cdio, conf, sizeof(conf),
                                                  CDIO_MMC_GET_CONF_ALL_FEATURES,
                                                  0, 0) == DRIVER_OP_SUCCESS ?
                            crip_current_profile_parse(conf, sizeof(conf)) :
                            CRIP_PROFILE_UNREADABLE;
        uint8_t caps[256] = { 0 };
        ctx->accurate_stream = CRIP_ACCURATE_STREAM_UNREADABLE;
        if (mmc_mode_sense_10(ctx->cdio, caps, sizeof(caps),
                              CDIO_MMC_CAPABILITIES_PAGE) == DRIVER_OP_SUCCESS)
            ctx->accurate_stream = crip_accurate_stream_parse(caps, sizeof(caps));
        crip_read_declarations(ctx);
        break;
    }
    }

    char *msg = NULL;
    if (!(ctx->drive = cdio_cddap_identify_cdio(ctx->cdio, CDDA_MESSAGE_LOGIT, &msg))) {
        cyanrip_log(ctx, 0, "Unable to init cddap context!\n");
        /* US-81, as "Unable to open device!" below: this one had no step */
        cyanrip_log(ctx, 0, "libcdio-paranoia does not take this for a CD drive it can "
                    "read audio from: check that -d names the CD drive, for example "
                    "-d /dev/sr0, then run cyanrip again.\n");
        if (msg) {
            /* No drive was built, so only the source is named */
            const char *named[] = { cdio_get_arg(ctx->cdio, "source") };
            cyanrip_log(ctx, 0, "cdio: \"");
            crip_log_library_text(ctx, msg, named, FF_ARRAY_ELEMS(named));
            cyanrip_log(ctx, 0, "\"\n");
            cdio_cddap_free_messages(msg);
        }
        crip_setup_failed(&ctx);
        return AVERROR(EINVAL);
    }

    if (msg) {
        const char *named[] = { cdio_get_arg(ctx->cdio, "source"),
                                ctx->drive->drive_model };
        crip_log_library_text(ctx, msg, named, FF_ARRAY_ELEMS(named));
        cyanrip_log(ctx, 0, "\n");
        cdio_cddap_free_messages(msg);
    }

    cyanrip_log(ctx, 0, "Opening drive...\n");
    /* Started here rather than only before the rip loop: this call can block
     * indefinitely on a drive that will not spin up, and until 2026-08-14 it
     * did so with no liveness output of any kind -- a rig session sat for its
     * whole 300s timeout on `Opening drive...` and left an artifact that could
     * not distinguish a wedged drive from a wedged program. start() is
     * idempotent, so the later call is a no-op. */
    crip_stall_watchdog_start();
    crip_stall_wait_begin("the drive open");
    int ret = cdio_cddap_open(ctx->drive);
    crip_stall_wait_end();
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Unable to open device!\n");
        /* US-62 (our round 45 lap 1 S20 (4), Platterpus's lap 2 S15): the
         * next step on a line of its own, the line above unchanged */
        cyanrip_log(ctx, 0, "libcdio-paranoia could not open the disc for reading: "
                    "check that a disc is in the drive and has finished loading, "
                    "then run cyanrip again.\n");
        crip_setup_failed(&ctx);
        return AVERROR(EINVAL);
    }

    cdio_cddap_verbose_set(ctx->drive, CDDA_MESSAGE_LOGIT, CDDA_MESSAGE_FORGETIT);

    /* AN UNKNOWN BYTE ORDER IS THE STANDARD'S, NOT THE REVERSE (US-96).
     *
     * The open above guesses the drive's byte order from the first five
     * sectors of each audio track (data_bigendianp(), libcdio-paranoia's
     * lib/cdda_interface/common_interface.c), and where one of them cannot be
     * read it gives the order up as -1. cdio_cddap_read_timed() then swaps
     * whatever is not the host's order, so on a little-endian host -1 is
     * swapped: one unreadable sector at the start of track 2 gave every
     * sector of track 1 byte-reversed, on a disc image (2026-12-28). It also
     * asks the five sectors again before every read, each refused again.
     * READ CD returns a sample's low byte first (MMC), which 0 says. An image
     * may hold either, a cdrdao .bin the high byte first, so there it is asked
     * of the sectors that read. An order that was guessed, or that the
     * library's list of old drives gives, is left as it is. */
    if (ctx->drive->bigendianp == -1)
        ctx->drive->bigendianp = ctx->is_image ? crip_guess_bigendian(ctx->drive) : 0;

    if (settings->lock_tray)
        crip_tray_lock(ctx);

    /* Drives may not advertise a speed setting they honour, so try anyway.
     * A speed that could not be set no longer stops the rip: it reads at the
     * drive's own speed, as without -S, and the header's `Speed:` says the
     * setting failed, or that an image has no speed to set (our round 36
     * lap 13 S5 and round 37 lap 1 S8, accepted by Platterpus's lap 2 S6).
     * libcdio reports a drive that refuses and a driver that cannot send
     * the command alike, so the line does not say which. */
    if (settings->speed) {
        crip_stall_wait_begin("the speed setting");
        ret = cdio_cddap_speed_set(ctx->drive, settings->speed);
        crip_stall_wait_end();
        msg = cdio_cddap_errors(ctx->drive);
        if (msg) {
            cyanrip_log(ctx, 0, "cdio error: ");
            crip_log_library_text(ctx, msg, NULL, 0);
            cyanrip_log(ctx, 0, "\n");
            cdio_cddap_free_messages(msg);
        }
        ctx->speed_failed = !!ret;
        if (!ret)
            crip_speed_was_set(ctx);
    }

    /* What the drive declares it will read at, once any -S above was sent
     * (drive_caps.h): for the --diagnostics record only, asked of a drive
     * the declarations were asked of, never of an image. Read-only. Byte
     * 1 is 10h: tolerance 10b, Write 0 for read, Except 00b for nominal
     * performance; bytes 2-5 start at LBA 0; bytes 8-9 are the descriptors
     * asked for; byte 10 is type 00h, performance. */
    if (ctx->drive_inquiry.asked) {
        const uint8_t perf[12] = { 0xac, 0x10, 0, 0, 0, 0, 0, 0,
                                   CRIP_PERFORMANCE_DESCRIPTORS >> 8,
                                   CRIP_PERFORMANCE_DESCRIPTORS & 0xff, 0x00, 0 };
        crip_stall_wait_begin("the read performance query");
        crip_reply_ask(ctx, &ctx->drive_performance, CRIP_REPLY_PERFORMANCE,
                       perf, sizeof(perf), CRIP_PERFORMANCE_ALLOC);
        crip_stall_wait_end();
    }

    /* Paranoia's setup finds the track its cursor starts in, which asks
     * libcdio for the lead-out address before our own lookup below does
     * (cdio_paranoia_init() -> i_paranoia_firstlast() ->
     * cdio_cddap_sector_gettrack() -> cdio_get_track()). Named, as the calls
     * after it are, so that a setup which blocks is seen. */
    crip_stall_wait_begin("the paranoia setup");
    ctx->paranoia = cdio_paranoia_init(ctx->drive);
    crip_stall_wait_end();
    if (!ctx->paranoia) {
        cyanrip_log(ctx, 0, "Unable to init paranoia!\n");
        /* US-62, as "Unable to open device!" above */
        cyanrip_log(ctx, 0, "libcdio-paranoia could not be set up to read this disc: "
                    "run cyanrip again, and if this repeats, try the disc in "
                    "another drive.\n");
        crip_setup_failed(&ctx);
        return AVERROR(EINVAL);
    }

    cdio_paranoia_modeset(ctx->paranoia, paranoia_level_map[settings->paranoia_level]);

    /* See crip_read_audio_recording(): installed first, so the salvaging hook
     * below reads through it. */
    if (ctx->drive->read_audio) {
        /* See crip_read_audio_c2(): beneath the recorder, so a read its C2
         * form does not complete and the cdda layer then fails is recorded */
        if (settings->read_c2 && !ctx->is_image) {
            crip_cdda_read_audio_c2_lib = ctx->drive->read_audio;
            ctx->drive->read_audio = crip_read_audio_c2;
            ctx->read_c2_active = 1;
        }
        crip_cdda_read_audio_lib = ctx->drive->read_audio;
        ctx->drive->read_audio = crip_read_audio_recording;
    }

    /* See crip_read_audio_salvaging(): disable mode alone cannot get past a
     * block in which nothing reads. */
    if (!settings->paranoia_level && ctx->drive->read_audio) {
        crip_cdda_read_audio = ctx->drive->read_audio;
        ctx->drive->read_audio = crip_read_audio_salvaging;
    }

    /* Disc images have no hardware cache to defeat; paranoia's cache probe
     * reads cachemodel sectors past the seek target on backseeks, which
     * beyond the leadout gets counted as a read error.
     *
     * The value cannot simply be minimised, because the cachemodel size is
     * also paranoia's c_block read chunk size, and a chunk too small leaves
     * the verification logic no overlap to work with. Upstream used 1, which
     * is in that range: at the default paranoia level a BIN/CUE image then
     * returned one correct sector followed by silence -- 99.7% of samples
     * zeroed, with "Ripping errors: 0". Measured on tests/fixtures/basic.cue:
     *
     *      cachemodel   audio        ripping errors
     *      1 - 4        CORRUPTED    0
     *      5 - 256      correct      0
     *      512          correct      1
     *      1200 (deflt) correct      2
     *
     * 16 sits an order of magnitude clear of the corruption boundary and an
     * order of magnitude below where over-reading the leadout starts costing
     * errors. The upper bound scales with the image's size, so the margin
     * below it matters more than the exact figure. */
    switch (cdio_get_driver_id(ctx->cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        cdio_paranoia_cachemodel_size(ctx->paranoia, 16);
        break;
    default:
        break;
    }

    ctx->start_lsn = 0;

    /* The calls between the drive open and the first pregap search each
     * name themselves to the stall watchdog, as the open and the searches
     * do. On 2026-11-11 a lone `cyanrip -I` printed nothing after `Opening
     * drive...` for 300 s: past the named open, in a call no wait named,
     * which one not known (docs/rig-2026-11-11b-c2probe/; our round 39 lap
     * 3 S13 and S16). The open has read the TOC and asked the last session
     * already. On Linux the last-session query asks the kernel again
     * (CDROMMULTISESSION); the lookups and the track format queries answer
     * from libcdio's copy of the TOC, in libcdio 2.1.0 and 2.3.0 alike. Each
     * is named all the same, so that one which blocks is seen. */
    crip_stall_wait_begin("the lead-out address lookup");
    ctx->end_lsn = cdio_get_track_lsn(ctx->cdio, CDIO_CDROM_LEADOUT_TRACK) - 1;
    crip_stall_wait_end();
    ctx->audio_end_lsn = ctx->end_lsn;
    ctx->duration_frames = ctx->end_lsn - ctx->start_lsn + 1;

    ctx->nb_tracks = ctx->nb_cd_tracks = cdio_cddap_tracks(ctx->drive);
    if ((ctx->nb_tracks < 1) || (ctx->nb_tracks > CDIO_CD_MAX_TRACKS)) {
        cyanrip_log(ctx, 0, "Invalid number of tracks: %i!\n", ctx->nb_tracks);
        /* US-62, as "Unable to open device!" above */
        cyanrip_log(ctx, 0, "An audio CD lists 1 to 99 tracks: check that the disc "
                    "is an audio CD and has finished loading, then run cyanrip "
                    "again.\n");
        ctx->nb_tracks = 0;
        crip_setup_failed(&ctx);
        return AVERROR(EINVAL);
    }

    crip_stall_wait_begin("the first track number lookup");
    int first_track_nb = cdio_get_first_track_num(ctx->cdio);
    crip_stall_wait_end();

    /* Drives report where the last session starts, disc images usually don't */
    lsn_t last_session_lsn;
    crip_stall_wait_begin("the last-session query");
    const int session_answered =
        cdio_get_last_session(ctx->cdio, &last_session_lsn) == DRIVER_OP_SUCCESS;
    int single_session = session_answered &&
        last_session_lsn <= cdio_get_track_lsn(ctx->cdio, first_track_nb);
    crip_stall_wait_end();

    for (int i = 0; i < ctx->nb_cd_tracks; i++) {
        cyanrip_track *t = &ctx->tracks[i];

        t->index = i + 1;
        t->number = t->cd_track_number = i + first_track_nb;
        crip_wait_begin_track("the track format query", t->number);
        t->track_is_data = !cdio_cddap_track_audiop(ctx->drive, t->number);
        crip_stall_wait_end();
        if (t->track_is_data) {
            crip_wait_begin_track("the track format query", t->number);
            track_format_t format = cdio_get_track_format(ctx->cdio, t->number);
            crip_stall_wait_end();
            t->data_mode = (format == TRACK_FORMAT_XA || format == TRACK_FORMAT_CDI ||
                            format == TRACK_FORMAT_PSX) ? 2 : 1;
        }
        crip_wait_begin_track("the pregap search", t->number);
        t->pregap_lsn = cyanrip_get_track_pregap_lsn(ctx->cdio, t->number,
                                                     &t->pregap_source,
                                                     &t->pregap_stats);
        crip_stall_wait_end();
        t->pregap_lsn_second = CDIO_INVALID_LSN;
        t->dropped_pregap_start = CDIO_INVALID_LSN;
        t->merged_pregap_end = CDIO_INVALID_LSN;
        t->start_lsn = cdio_get_track_lsn(ctx->cdio, t->number);
        t->end_lsn = cdio_get_track_last_lsn(ctx->cdio, t->number);

        if ((i == (ctx->nb_cd_tracks - 1)) && (t->end_lsn == CDIO_INVALID_LSN)) {
            t->end_lsn = ctx->end_lsn;
        } else if (t->end_lsn == CDIO_INVALID_LSN) {
            /* Torn down as its neighbours are, which also closes the drive:
             * it returned bare, so the context and the open device were
             * left behind (US-30, our round 43 lap 1 S61) */
            cyanrip_log(ctx, 0, "CDIO returned invalid track %i end LSN\n", t->index);
            crip_setup_failed(&ctx);
            return AVERROR(EINVAL);
        }

        t->start_lsn_sig = t->start_lsn;
        t->end_lsn_sig = t->end_lsn;

        /* A track must start after the one before it, as the TOC gives them.
         * A CUE sheet whose track 1 started after track 2 ripped with exit
         * 0, `Duration: 142840:54.21`, an empty track 1 and `Rip completed:
         * yes`: paranoia repairs its own copy of the TOC, and nothing here
         * read its note (the review of 2026-11-16's audit candidates). */
        if (i && t->start_lsn <= ctx->tracks[i - 1].start_lsn_sig) {
            cyanrip_log(ctx, 0, "Invalid TOC: track %i starts at LSN %i, not after track %i at LSN %i!\n",
                        t->number, t->start_lsn, ctx->tracks[i - 1].number,
                        ctx->tracks[i - 1].start_lsn_sig);
            crip_setup_failed(&ctx);
            return AVERROR(EINVAL);
        }

        /* An image's pregap must lie in its own track's run up: after the
         * track before starts, and not after its own INDEX 01. An INDEX 00
         * after INDEX 01 logged `Pregap length: -75 frames`, and one before
         * the previous track's start, with `-p 2=merge`, left track 1 empty
         * at exit 0 (US-2). Such a sheet describes no disc, so it is refused
         * as an unordered TOC is, naming the track and both positions, as
         * Platterpus's lap 4 S16 answered our lap 3 S24. An image only: a
         * drive's pregap is read, not declared, and nothing here changes
         * what a drive does. */
        if (crip_is_image_driver(ctx) && t->pregap_lsn != CDIO_INVALID_LSN) {
            if (t->pregap_lsn > t->start_lsn) {
                cyanrip_log(ctx, 0, "Invalid pregap: track %i's pregap starts at LSN %i, "
                            "after the track itself at LSN %i!\n",
                            t->number, t->pregap_lsn, t->start_lsn);
                cyanrip_ctx_end(&ctx);
                return AVERROR(EINVAL);
            }
            if (i && t->pregap_lsn <= ctx->tracks[i - 1].start_lsn_sig) {
                cyanrip_log(ctx, 0, "Invalid pregap: track %i's pregap starts at LSN %i, "
                            "not after track %i at LSN %i!\n",
                            t->number, t->pregap_lsn, ctx->tracks[i - 1].number,
                            ctx->tracks[i - 1].start_lsn_sig);
                cyanrip_ctx_end(&ctx);
                return AVERROR(EINVAL);
            }
        }

        if (t->track_is_data) {
            if (ctx->settings.pregap_action[t->number - 1] == CYANRIP_PREGAP_DEFAULT)
                ctx->settings.pregap_action[t->number - 1] = CYANRIP_PREGAP_DROP;
            if (ctx->settings.pregap_action[t->number - 0] == CYANRIP_PREGAP_DEFAULT)
                ctx->settings.pregap_action[t->number - 0] = CYANRIP_PREGAP_DROP;
            /* A trailing data track is a CD-Extra second session, and libcdio
             * reports the inter-session link area as part of the last audio
             * track -- so the standard gap comes off that track's end.
             *
             * Only when the TOC gave the data track no pregap to go by, and the
             * drive did not say the disc is single session, which a mixed mode
             * CD is (upstream's b40c1f0; tests/fixtures/trailing.cue is the
             * disc it keeps whole). "No pregap" is libcdio's, the TOC source,
             * and deliberately not t->pregap_lsn: this fork also finds a pregap
             * from the sub-channel, which upstream never asks for here, so
             * testing the LSN would skip the gap on exactly the drives
             * upstream applies it to.
             *
             * The subtraction used to be unguarded, and on a TOC where the gap
             * does not FIT it ran the LSN negative: discid.c then left-shifted
             * a negative int (undefined behaviour, and UBSan says so) and the
             * run published `toc=1+2+4294956496+150+375` and
             * `CDDB ID: FFFF6E02` at exit 0 with no diagnostic at all in a
             * default build. A confident wrong field in an archival record is
             * the one outcome this program must not produce, so when the
             * assumption cannot hold we say so and leave the TOC alone.
             * Measured on tests/fixtures/ecd.cue, not reasoned about.
             *
             * i > 0 is defence, not a fix: a data-only disc never reaches here
             * because cdio_cddap_open() refuses it first ("Unable to open
             * device!", exit 1). Written down because nothing else asserts
             * that ordering. */
            if ((i == (ctx->nb_cd_tracks - 1)) && (i > 0) &&
                (t->pregap_source != CYANRIP_PREGAP_SRC_TOC) && !single_session) {
                cyanrip_track *pt = &ctx->tracks[i - 1];
                if ((pt->end_lsn - CRIP_XA_INTERVAL) >= pt->start_lsn) {
                    pt->end_lsn -= CRIP_XA_INTERVAL;
                    pt->end_lsn_session_gap = CRIP_XA_INTERVAL;
                    /* Cut without an answer: kept, so no rip a user has made
                     * changes, and said, as Platterpus's lap 4 S17 answered
                     * our lap 3 S25 (US-2). libcdio's macOS, FreeBSD and AIX
                     * drivers never answer, and no image driver does. */
                    pt->session_gap_assumed = !session_answered;
                    ctx->audio_end_lsn = pt->end_lsn;
                    t->pregap_lsn = pt->end_lsn + 1;
                } else {
                    cyanrip_log(ctx, 0, "Track %i is data and last, but track "
                                "%i is %i frames and the %i frame CD-Extra "
                                "session gap does not fit; TOC left unadjusted\n",
                                t->number, pt->number,
                                pt->end_lsn - pt->start_lsn + 1,
                                CRIP_XA_INTERVAL);
                }
            }
        }
    }

    /* Each pregap the TOC does not signal is searched for a second time, and
     * the log gives both counts when the two searches disagree. Track 9 of
     * the reference disc reads 94 frames in some rips and 95 in others, and
     * track 4's 158 reads 0 in a few, each search returning rather than
     * failing, so one search states one value of a measurement that varies
     * (subchannel-pregap-varies). The second pass runs after every first
     * search, so another track's reads come between a track's two searches
     * on a disc with more than one; whether a drive answers the second from
     * its cache is not known, and agreement prints nothing. The first
     * search's answer is the one ripped, as before. */
    for (int i = 0; i < ctx->nb_cd_tracks; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        if (t->track_is_data || t->pregap_source != CYANRIP_PREGAP_SRC_SUBCHANNEL)
            continue;
        enum cyanrip_pregap_source source;
        crip_wait_begin_track("the second pregap search", t->number);
        lsn_t lsn = cyanrip_get_track_pregap_lsn(ctx->cdio, t->number, &source, NULL);
        crip_stall_wait_end();
        if (source == CYANRIP_PREGAP_SRC_SUBCHANNEL)
            t->pregap_lsn_second = lsn;
    }

    /* MusicBrainz and CDDB identify a disc by its audio tracks alone.
     * libdiscid's mb_disc_load_toc() stands the first track following the
     * last audio one in for the lead-out, one session gap earlier, no
     * matter whether the disc really has a second session. Do the same,
     * or neither ID will match. AccurateRip keeps the real lead-out. */
    ctx->id_leadout_lsn = ctx->end_lsn + 1;
    for (int i = ctx->nb_cd_tracks - 1; i >= 0; i--) {
        if (ctx->tracks[i].track_is_data)
            continue;
        if (i < (ctx->nb_cd_tracks - 1))
            ctx->id_leadout_lsn = ctx->tracks[i + 1].start_lsn - CRIP_XA_INTERVAL;
        break;
    }

    for (int i = 0; i < ctx->nb_cd_tracks; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        if (t->track_is_data)
            continue;
        t->acurip_track_is_first = 1;
        break;
    }

    for (int i = ctx->nb_cd_tracks - 1; i >= 0; i--) {
        cyanrip_track *t = &ctx->tracks[i];
        if (t->track_is_data)
            continue;
        t->acurip_track_is_last = 1;
        break;
    }

    /* For hot removal detection - init this so we can detect changes */
    get_media_changed(ctx);

    *s = ctx;
    return 0;
}

#define REPLAYGAIN_REF_LOUDNESS (-18.0)

static int crip_replaygain_meta_track(cyanrip_ctx *ctx, cyanrip_track *t)
{
    char temp[32];

    snprintf(temp, sizeof(temp), "%.2f dB", REPLAYGAIN_REF_LOUDNESS - t->ebu_integrated);
    av_dict_set(&t->meta, "REPLAYGAIN_TRACK_GAIN", temp, 0);

    av_dict_set_int(&t->meta, "R128_TRACK_GAIN", lrintf((REPLAYGAIN_REF_LOUDNESS - t->ebu_integrated + 5) * 256), 0);

    snprintf(temp, sizeof(temp), "%.2f dB", t->ebu_range);
    av_dict_set(&t->meta, "REPLAYGAIN_TRACK_RANGE", temp, 0);

    snprintf(temp, sizeof(temp), "%.6f", powf(10, t->ebu_true_peak / 20.0));
    av_dict_set(&t->meta, "REPLAYGAIN_TRACK_PEAK", temp, 0);

    snprintf(temp, sizeof(temp), "%.2f LUFS", REPLAYGAIN_REF_LOUDNESS);
    av_dict_set(&t->meta, "REPLAYGAIN_REFERENCE_LOUDNESS", temp, 0);

    return 0;
}

/* Wait for the files asked for so far, but `not`'s, and log what their
 * encoders said: before a block of the log's, so that nothing is being written
 * to the disk while it is. A disk that does not answer is named after the
 * stall limit, as a drive is, where the rip would stand still unexplained. */
static void crip_wait_files(cyanrip_ctx *ctx, const cyanrip_track *not)
{
    crip_stall_wait_begin("the writing of the tracks already read");
    for (int i = 0; i < ctx->nb_tracks; i++)
        for (int j = 0; j < ctx->settings.outputs_num; j++)
            if (&ctx->tracks[i] != not)
                cyanrip_wait_written(ctx->tracks[i].enc_ctx[j]);
    crip_stall_wait_end();
}

/* Start the album's loudness measurement, which every frame goes through: 1,
 * or 0 where it cannot start and no track is to be read. The answer was not
 * looked at until 2026-12-29, and the first frame read ended in a crash. */
static int crip_begin_album_loudness(cyanrip_ctx *ctx)
{
    const int ret = cyanrip_initialize_ebur128(ctx);
    if (ret < 0)
        cyanrip_log(ctx, 0, "Unable to start the loudness measurement: %s; no track was read\n",
                    av_err2str(ret));
    return ret >= 0;
}

/* Every tag is known: ask for each file again with them. Every finished track
 * is whole on the disk by now (crip_wait_files(), before the album's lines),
 * so nothing that ends the process in this step costs one. An interrupted
 * track's file is asked for here first. */
static void crip_ask_final_files(cyanrip_ctx *ctx)
{
    for (int i = 0; i < ctx->nb_tracks; i++)
        for (int j = 0; j < ctx->settings.outputs_num; j++)
            cyanrip_writeout_track(ctx, ctx->tracks[i].enc_ctx[j], 1);
}

/* The album's gain, on every track, one split off a pregap (-p N=track) among
 * them, which nb_cd_tracks does not count: it went without until `.42`. And on
 * none where no track finished, since then nothing measured the album: the log
 * says `unknown`, and the tags said -18.00 dB with a peak of 1.000000. */
static int crip_replaygain_meta_album(cyanrip_ctx *ctx)
{
    char temp[32];

    if (!crip_audio_track_finished(ctx))
        return 0;

    for (int i = 0; i < ctx->nb_tracks; i++) {
        cyanrip_track *t = &ctx->tracks[i];

        snprintf(temp, sizeof(temp), "%.2f dB", REPLAYGAIN_REF_LOUDNESS - ctx->ebu_integrated);
        av_dict_set(&t->meta, "REPLAYGAIN_ALBUM_GAIN", temp, 0);

        av_dict_set_int(&t->meta, "R128_ALBUM_GAIN", lrintf((REPLAYGAIN_REF_LOUDNESS - ctx->ebu_integrated + 5) * 256), 0);

        snprintf(temp, sizeof(temp), "%.2f dB", ctx->ebu_range);
        av_dict_set(&t->meta, "REPLAYGAIN_ALBUM_RANGE", temp, 0);

        snprintf(temp, sizeof(temp), "%.6f", powf(10, ctx->ebu_true_peak / 20.0));
        av_dict_set(&t->meta, "REPLAYGAIN_ALBUM_PEAK", temp, 0);
    }

    return 0;
}

/* An MCN or ISRC of nothing but zeroes is none at all */
static int crip_code_is_set(const char *code)
{
    return code[strspn(code, "0")] != '\0';
}

/* The disc's MCN, or why there is none. `Disc MCN:` printed only a code
 * until .35, so a disc with none, a driver that cannot read one and a failed
 * capabilities query all printed no line, and a reader could not tell them
 * apart. Now each says so, as `Disc ISRC:` does: our round 38 lap 3 S17's
 * three reasons, which Platterpus's lap 4 S11 accepted and their 0.7.127
 * reads, and an empty or all-zero code named as what libcdio returned, as an
 * ISRC's is, rather than called none it did not return. */
static void crip_fill_mcn(cyanrip_ctx *ctx)
{
    /* A failed capabilities query sets every word to CDIO_DRIVE_CAP_ERROR,
     * which says nothing about the MCN (our round 36 lap 12 S11 (c)). */
    if (ctx->rcap & CDIO_DRIVE_CAP_ERROR) {
        ctx->mcn_reason = "capabilities query failed";
        return;
    }
    if (!(ctx->rcap & CDIO_DRIVE_CAP_READ_MCN)) {
        ctx->mcn_reason = "the driver does not report reading MCN";
        return;
    }

    crip_stall_wait_begin("the MCN read");
    const char *mcn = cdio_get_mcn(ctx->cdio);
    crip_stall_wait_end();

    ctx->mcn_none = 1;
    if (!mcn) {
        ctx->mcn_reason = "libcdio returned none";
        return;
    }
    if (!mcn[0]) {
        ctx->mcn_reason = "libcdio returned an empty MCN";
    } else if (!crip_code_is_set(mcn)) {
        ctx->mcn_reason = "libcdio returned an all-zero MCN";
    } else if (av_dict_set(&ctx->meta, "disc_mcn", mcn, 0) < 0) {
        ctx->mcn_reason = "out of memory";
    } else {
        ctx->mcn_none = 0;
    }
    cdio_free((void *)mcn);
}

static void track_set_creation_time(cyanrip_ctx *ctx, cyanrip_track *t)
{
    if (dict_get(t->meta, "creation_time"))
        return;

    char t_s[64];
    crip_iso8601_now(t_s, sizeof(t_s));
    av_dict_set(&t->meta, "creation_time", t_s, 0);
}

static void copy_album_to_track_meta(cyanrip_ctx *ctx)
{
    for (int i = 0; i < ctx->nb_tracks; i++) {
        av_dict_set_int(&ctx->tracks[i].meta, "track", ctx->tracks[i].number, 0);
        av_dict_set_int(&ctx->tracks[i].meta, "tracktotal", ctx->nb_tracks, 0);
        av_dict_copy(&ctx->tracks[i].meta, ctx->meta, AV_DICT_DONT_OVERWRITE);
    }
}

static const uint8_t silent_frame[CDIO_CD_FRAMESIZE_RAW] = { 0 };

uint64_t paranoia_status[PARANOIA_CB_FINISHED + 1] = { 0 };

/* The stall heartbeat lives in stall_watchdog.c: it needs its own thread, and
 * splitting it out is what lets tests/stall.c prove the heartbeat fires while
 * a read is blocked and nothing is calling back. See that file's header for
 * why the earlier callback-driven version could not. */
static int crip_reading_track;

/* The track whose read is in progress, for the positions the callback
 * reports; NULL outside a track's read. The callback carries no context
 * pointer, as the counters above say. */
static cyanrip_track *crip_positions_track;

/* A FRAME PARANOIA CANNOT START FROM IS TAKEN BACK (US-94).
 *
 * Paranoia keeps the audio it has verified, its root, and where a frame will
 * not verify within the retry limit, verify_skip_case() fills in after the
 * root's end. A seek empties the root, as each track and each pass of -Z
 * begins, and the end of an empty root is taken as word 0, the start of the
 * disc (lib/paranoia/paranoia.c:2411, the same at 10.2+2.0.1, 10.2+2.0.2 and
 * master on 2026-12-28). So with one unreadable sector among the first few
 * after a seek it wrote silence from the start of the disc, two sectors a
 * time with the whole retry limit before each, and the frame did not come
 * back: on a disc image, not in 70 s at LSN 600, 1800 or 12000, where the
 * same sector in the middle of a track costs 1.3 s. At the start of the disc
 * itself it takes a block it has read as the root, half of it copied (:2466,
 * fixed on master), and the rip crashed. Both on an image and on no drive.
 *
 * verify_skip_case() calls back before it changes anything, with 0 for an
 * empty root's end, which no root that holds audio has. So the callback jumps
 * out of the read there: cyanrip_read_frame() reads the frame by itself,
 * once, counts it as read with an error whether or not that read passed,
 * since nothing verified it, and seeks for the next, which frees what
 * paranoia held. Nothing is allocated on the way out: the block just read is
 * in paranoia's own cache by then. */
static jmp_buf crip_frame_unplaced;
static int crip_frame_armed;
static lsn_t crip_frame_lsn;

/* WHERE PARANOIA'S SILENCE IS ITS OWN (US-97).
 *
 * Zeros it made up reach a frame three ways. Two are verify_skip_case()'s,
 * where the audio will not verify within the retry limit. Holding nothing for
 * the place, it puts two frames of zeros after the end of what it has
 * verified. Holding a block that covers it, it takes audio from that block
 * unverified, and where a read of the block failed the whole of that read is
 * zeros (i_read_c_block()). A read asks for many sectors at once, so for one
 * that is unreadable up to ten came back silent, nine of which read
 * (docs/KNOWN-ISSUES.md). The third comes with no skip: where what it has
 * verified ends in a silence and the next audio it has verified begins with
 * one, i_silence_match() takes up to 32 sectors between them for silence too,
 * read or not. Each silence is of CRIP_BRIDGE_WORDS at least. And at -P 1 a
 * failed read's zeros are handed over like any audio.
 *
 * A skip is told to the callback with its place, before it is made, and a
 * failed read as READERR where it begins and READ at its last sector. So each
 * stretch is kept here, in 16-bit words from the start of the disc, until the
 * frames it covers are handed over; crip_fill_silence() looks for them there.
 * A seek empties paranoia, and this with it. */
#define CRIP_BRIDGE_WORDS 1024 /* MIN_SILENCE_BOUNDARY, lib/paranoia/p_block.h */
static int crip_nothing_verified; /* -P 1 */
#define CRIP_FILL_WORDS (2 * CD_FRAMEWORDS)
static struct { long from, to; } crip_fills[64];
static int crip_nb_fills;
static long crip_fill_failed_from = -1; /* a failed read not yet ended */

static void crip_fill_note(long from, long to)
{
    /* Taken as one with every stretch it touches. With no room for another,
     * it is taken as one with the last, which only widens where zeros are
     * looked for. */
    for (int i = 0; i < crip_nb_fills; i++) {
        if (from > crip_fills[i].to || to < crip_fills[i].from)
            continue;
        from = FFMIN(from, crip_fills[i].from);
        to = FFMAX(to, crip_fills[i].to);
        crip_fills[i--] = crip_fills[--crip_nb_fills];
    }
    if (crip_nb_fills == FF_ARRAY_ELEMS(crip_fills)) {
        crip_nb_fills--;
        from = FFMIN(from, crip_fills[crip_nb_fills].from);
        to = FFMAX(to, crip_fills[crip_nb_fills].to);
    }
    crip_fills[crip_nb_fills].from = from;
    crip_fills[crip_nb_fills++].to = to;
}

static void crip_fill_status(long n, paranoia_cb_mode_t status)
{
    if (status == PARANOIA_CB_SKIP) {
        crip_fill_note(n, n + CRIP_FILL_WORDS);
    } else if (status == PARANOIA_CB_READERR) {
        crip_fill_failed_from = n;
    } else if (status == PARANOIA_CB_READ && crip_fill_failed_from >= 0) {
        crip_fill_note(crip_fill_failed_from, n + CD_FRAMEWORDS);
        crip_fill_failed_from = -1;
    }
}

/* WHAT THE DRIVE GAVE, for the last sectors read, more than one of paranoia's
 * blocks holds. Of each word, which values: a bit for one in sixteen of them,
 * set by every read that succeeded. What paranoia hands over for a sector is
 * made of those, however much its reads differ, or it is not from there
 * (crip_given_denies()). And which words were zero in a read, whichever read,
 * and which in two: what tells the disc's silence from paranoia's. Two, since that is what paranoia takes to
 * verify anything, and a drive can give zeros once for audio it did not read;
 * one at -P 1, where nothing is read twice. By each read of -Z anew, or one
 * silence in each of two came to the two that make it the disc's. */
#define CRIP_GIVEN_SECTORS 4096 /* a power of two */
static struct CRIPGiven {
    lsn_t   lsn;
    int     read;
    uint8_t zero[2][CD_FRAMEWORDS / 8]; /* in one read, and in two */
    uint8_t audio[CD_FRAMEWORDS / 8];   /* in a read, anything else */
    uint16_t seen[CD_FRAMEWORDS];       /* crip_word_bit() of each it had */
    int16_t last[CD_FRAMEWORDS];        /* as the cdda layer hands it over */
} crip_given[CRIP_GIVEN_SECTORS];

static unsigned crip_word_bit(int16_t word)
{
    return 1u << ((uint16_t)((uint16_t)word * 0x9E37u) >> 12);
}

/* What was noted of this sector, or NULL where no read of it succeeded */
static const struct CRIPGiven *crip_given_of(lsn_t lsn)
{
    const struct CRIPGiven *g = &crip_given[lsn & (CRIP_GIVEN_SECTORS - 1)];
    return g->read && g->lsn == lsn ? g : NULL;
}

/* WHETHER THIS DRIVE'S READS MOVE ABOUT: whether more of its reads of sectors
 * read before gave them moved than where they were. Moved is one of them whole,
 * up to CRIP_MOVED_WORDS off, and none in that read as it was. One read does not
 * tell: bad sectors in a row can come back as one sound begun elsewhere each
 * time, and taken for such a drive's, audio 4 samples off went into 98 good
 * sectors after them. */
#define CRIP_MOVED_WORDS (CD_FRAMEWORDS / 2)
static int crip_reads_move, crip_reads_moved, crip_reads_still;

/* Whether `a` is `b` moved. Not where the audio is the same as itself that far
 * on, as a steady tone is. */
static int crip_frame_moved(const int16_t *a, const int16_t *b)
{
    for (int by = 2; by <= CRIP_MOVED_WORDS; by += 2) {
        const size_t len = (CD_FRAMEWORDS - by) * sizeof(*a);
        if ((!memcmp(a + by, b, len) || !memcmp(a, b + by, len)) && memcmp(a, a + by, len))
            return 1;
    }
    return 0;
}

/* How far two frames are one audio. 1: half their words are the same, of those
 * that are not zero in both. A worn sector reads with some changed; noise, or
 * the audio of another place, has few in common. 2: and no CRIP_DENIED_WORDS in
 * a row differ, as they do where a frame goes over to another place: that can
 * be 32 words before its end.
 * Where this drive's reads move about, that far apart at most. Zeros of `a`
 * where paranoia may have made them up (`lsn`, or -1) are not looked at. */
#define CRIP_ALIKE_WORDS 64
#define CRIP_DENIED_WORDS 8
static int crip_fill_covers(long word);

static int crip_frame_alike(const int16_t *a, const int16_t *b, long lsn)
{
    const int far = crip_reads_move ? CRIP_MOVED_WORDS : 0;
    int found = 0;

    if (!memcmp(a, b, CD_FRAMEWORDS * sizeof(*a)))
        return 2;
    for (int i = 0; i <= far && found < 2; i++) { /* 0, 2, -2, 4, -4 */
        const int by = i & 1 ? i + 1 : -i;
        int alike = 0, words = 0, run = 0, longest = 0;
        for (int w = FFMAX(0, -by); w < FFMIN(CD_FRAMEWORDS, CD_FRAMEWORDS - by); w++) {
            if (!a[w] && (!b[w + by] || (lsn >= 0 && crip_fill_covers(lsn * CD_FRAMEWORDS + w))))
                continue;
            words++;
            alike += a[w] == b[w + by];
            run = a[w] == b[w + by] ? 0 : run + 1;
            longest = FFMAX(longest, run);
        }
        /* So few at the edge of a silence are like any others some way off */
        if (2 * alike >= words && (!by || alike >= CRIP_ALIKE_WORDS))
            found = FFMAX(found, 1 + (longest < CRIP_DENIED_WORDS));
    }
    return found;
}

/* The words as the drive gave them, `swap` where the cdda layer swaps their
 * bytes after this */
static void crip_given_note(lsn_t lsn, long sectors, const int16_t *words, int swap)
{
    int moved = 0, still = 0;

    for (; sectors > 0; sectors--, lsn++) {
        struct CRIPGiven *g = &crip_given[lsn & (CRIP_GIVEN_SECTORS - 1)];
        int16_t now[CD_FRAMEWORDS];
        for (int w = 0; w < CD_FRAMEWORDS; w++)
            now[w] = swap ? (int16_t)av_bswap16(words[w]) : words[w];
        if (!crip_given_of(lsn))
            *g = (struct CRIPGiven){ .lsn = lsn, .read = 1 };
        else if (memcmp(now, g->last, sizeof(now)))
            moved |= crip_frame_moved(now, g->last);
        else /* and neither silent nor a steady level, which moved is the same */
            still |= !!memcmp(now, now + 2, sizeof(now) - 2 * sizeof(*now));
        memcpy(g->last, now, sizeof(now));
        for (int w = 0; w < CD_FRAMEWORDS; w++)
            g->seen[w] |= crip_word_bit(now[w]);
        for (int i = 0; i < CD_FRAMEWORDS / 8; i++, words += 8) {
            uint8_t zero = 0;
            for (int w = 0; w < 8; w++)
                zero |= (words[w] == 0) << w;
            g->zero[1][i] |= g->zero[0][i] & zero;
            g->zero[0][i] |= zero;
            g->audio[i] |= ~zero;
        }
    }
    crip_reads_moved += moved && !still;
    crip_reads_still += still;
    crip_reads_move = crip_reads_moved > crip_reads_still;
}

static int crip_given_silent(lsn_t lsn, int w)
{
    const struct CRIPGiven *g = crip_given_of(lsn);
    return g && g->zero[!crip_nothing_verified][w / 8] >> w % 8 & 1;
}

/* Whether `in` cannot be this sector, by the drive's own reads of it: audio
 * where none that succeeded gave any, or silence where each gave audio, for
 * some words in a row; or CRIP_DENIED_WORDS in a row that none gave there. What
 * paranoia hands over came from a read, so where one has failed as many tell of
 * the first kind too. Where none has and paranoia matched two reads (`matched`)
 * it takes more than the reads of a drive that moves about differ by at the
 * edges of a silence.
 *
 * It needs no read that fails: after a sector that reads two ways, or is silent
 * at some reads, paranoia went on from another place for 152 sectors. And a
 * worn sector is never denied for being worn, or a disc with many costs twelve
 * times the reads: what it was compared with was the last read alone, once.
 *
 * A drive whose reads move about gives a word at more than one place. There the
 * last read has to be other audio too, some words off or not
 * (crip_frame_alike()), and at the edge of a silence as few words tell as few
 * zeros do. Silence where paranoia may have made it up is
 * crip_fill_silence()'s to look at. */
static int crip_fill_covers(long word)
{
    for (int i = 0; i < crip_nb_fills; i++)
        if (word >= crip_fills[i].from && word < crip_fills[i].to)
            return 1;
    return 0;
}

static int crip_given_denies(lsn_t lsn, const int16_t *in, int matched)
{
    const struct CRIPGiven *g = crip_given_of(lsn);
    const int words = matched ? CRIP_MOVED_WORDS : CRIP_DENIED_WORDS;

    if (g && !memcmp(in, g->last, sizeof(g->last)))
        return 0;
    for (int w = 0, run = 0; w < CD_FRAMEWORDS; w++) {
        int denied = !g ? in[w] != 0 :
                     !((in[w] ? g->audio : g->zero[0])[w / 8] >> w % 8 & 1);
        if (denied && !in[w])
            denied = !crip_fill_covers((long)lsn * CD_FRAMEWORDS + w);
        run = denied ? run + 1 : 0;
        if (run == words)
            return 1;
    }
    int unseen = 0, longest = 0;
    for (int w = 0, run = 0; g && w < CD_FRAMEWORDS; w++) {
        if (!in[w] && crip_fill_covers((long)lsn * CD_FRAMEWORDS + w))
            continue;
        run = g->seen[w] & crip_word_bit(in[w]) ? 0 : run + 1;
        unseen += !!run;
        longest = FFMAX(longest, run);
    }
    if (longest < CRIP_DENIED_WORDS)
        return 0;
    if (!crip_reads_move)
        return 1;
    return (!matched || unseen >= CRIP_MOVED_WORDS) &&
           crip_frame_alike(in, g->last, lsn) < (matched ? 1 : 2);
}

/* WHERE SILENCE IS THE LIKELIER. The zeros handed over up to `next`, where that
 * frame begins, as far as the disc gave them: how many from where they began,
 * up to CRIP_BRIDGE_WORDS, and `cut` where one it did not give came before
 * that many. A disc that was silent so long is taken to go on so, and audio
 * the drive then gives in place of silence paranoia made up has to come twice,
 * from two reads of the disc: a bad sector can come back as noise. Audio that
 * nothing verified, from where paranoia made something up, does not end such a
 * silence unless it came twice: it can be that noise, and one frame of it that
 * got by let in 55 more, each read once. */
static struct { lsn_t next; int words, cut; } crip_silence;
static int crip_frame_doubtful; /* the frame just read was not verified, nor given twice */

/* The zeros of `in` from word `w` on, `words` of them before it */
static int crip_silence_count(lsn_t lsn, const int16_t *in, int w, int words, int *cut)
{
    for (; !*cut && words < CRIP_BRIDGE_WORDS && w < CD_FRAMEWORDS && !in[w]; w++) {
        if (crip_given_silent(lsn, w))
            words++;
        else
            *cut = 1;
    }
    return words;
}

/* Whether the zeros that begin at word `w` of this frame, or go on there from
 * the one before, began with so much of the disc's own */
static int crip_silence_likely(lsn_t lsn, const int16_t *in, int w)
{
    const int on = !w && crip_silence.next == lsn;
    int cut = on && crip_silence.cut;
    return crip_silence_count(lsn, in, w, on ? crip_silence.words : 0, &cut) >= CRIP_BRIDGE_WORDS;
}

static void crip_silence_note(lsn_t lsn, const int16_t *in)
{
    int w = CD_FRAMEWORDS;
    if (crip_frame_doubtful && crip_silence_likely(lsn, (const int16_t *)silent_frame, 0)) {
        crip_silence.words = CRIP_BRIDGE_WORDS;
        crip_silence.cut = 0;
        crip_silence.next = lsn + 1;
        return;
    }
    while (w && !in[w - 1])
        w--;
    if (w || crip_silence.next != lsn)
        crip_silence.words = crip_silence.cut = 0;
    crip_silence.words = crip_silence_count(lsn, in, w, crip_silence.words, &crip_silence.cut);
    crip_silence.next = lsn + 1;
}

/* What this read of a track has filled in so far, and whether it has counted
 * a frame that could not be read */
static CRIPFilledIn crip_filled_in;
static int crip_read_counted;

/* A DRIFT LEARNED AFTER A SKIP IS PARANOIA'S OWN (US-111, US-113). Where the
 * audio will not verify it puts in silence and goes on after it, and it can
 * take the difference between that and what the drive gives next for a drift
 * of the drive's. It adds each to the place of every block it reads from then
 * on (dyndrift, lib/paranoia/overlap.c and paranoia.c at 10.2+2.0.1). In a
 * silence that contradicts nothing, and when the audio starts again it is out
 * of place: on a disc image at -P 3, one bad sector moved the rest of its
 * track by 3840 samples, and on what is taken for a drive all of the next
 * track by 256, under `read with no error reported`, since a seek empties
 * what paranoia has read and keeps what it has learned.
 *
 * So once it reports a drift after a skip (crip_place_lost), or a skip alone
 * at -P 1, where nothing verifies what follows, what it gives is taken only up
 * to the first skip. From there each frame is read by itself until the drive
 * gives one, and a new paranoia with the same settings goes on after it, from
 * where the drive says it is, as every rip starts. A drift with no skip
 * before it can be the drive's, and is left alone. So is a skip with no drift,
 * which can be a sector that reads differently each time: one disc has had
 * 13,966 in a rip, and each new start costs some 1,150 sectors read again, with
 * the bad ones among them. What such a skip does put out of place
 * crip_given_denies() sees. Where there is no memory for a new one the old goes
 * on.
 *
 * AND A NEW ONE STARTS AT A SEEK, where the old has anything to carry over. A
 * seek empties the root alone. The blocks paranoia has read stay, the zeros of
 * a failed read among them, and so does what it has learned of the drive's
 * drift. So a track with no bad sector lost two frames of its music, silent
 * under `read with no error reported`, to one bad sector in the track before
 * it (US-116); and where a drive's reads move about, the first frame after a
 * seek could end the program, since a drift is then reported from the root's
 * block, and there is none (offset_adjust_settings(), overlap.c:149; US-117).
 * Each needs paranoia to have reported something other than a read, a match
 * and its overlap, so the next track after a clean one goes on with the blocks
 * it has: a new start costs some 1,150 sectors read again. A track read once
 * more by -Z always starts anew, or a short one is compared with the read
 * before it and not with the disc. */
static long crip_first_skip = LONG_MAX; /* since the last seek, in words */
static int crip_place_lost;
static int crip_paranoia_spent;    /* a skip since it started */
static int crip_paranoia_reported; /* or anything else a clean read has not */
static int crip_read_failed;       /* or a read that failed */

static void crip_paranoia_afresh(cyanrip_ctx *ctx)
{
    cdrom_paranoia_t *p = cdio_paranoia_init(ctx->drive);

    crip_paranoia_spent = crip_paranoia_reported = crip_read_failed = 0;
    if (!p)
        return;
    cdio_paranoia_modeset(p, paranoia_level_map[ctx->settings.paranoia_level]);
    cdio_paranoia_cachemodel_size(p, cdio_paranoia_cachemodel_size(ctx->paranoia, -1));
    cdio_paranoia_free(ctx->paranoia);
    ctx->paranoia = p;
}

static void crip_seek(cyanrip_ctx *ctx, lsn_t lsn, int again)
{
    if (crip_paranoia_spent || crip_paranoia_reported || again)
        crip_paranoia_afresh(ctx);
    cdio_paranoia_seek(ctx->paranoia, lsn, SEEK_SET);
    crip_nb_fills = 0;
    crip_fill_failed_from = -1;
    crip_first_skip = LONG_MAX;
    crip_place_lost = 0;
    crip_nothing_verified = ctx->settings.paranoia_level == 1;
}

static void status_cb(long int n, paranoia_cb_mode_t status)
{
    if (status >= PARANOIA_CB_READ && status <= PARANOIA_CB_FINISHED)
        paranoia_status[status]++;
    if (status == PARANOIA_CB_SKIP && !n && crip_frame_armed) {
        crip_frame_armed = 0;
        if (crip_positions_track)
            crip_error_pos_add(crip_positions_track, crip_frame_lsn, CRIP_ERROR_POS_SKIP);
        longjmp(crip_frame_unplaced, 1);
    }
    crip_paranoia_reported |= status != PARANOIA_CB_READ && status != PARANOIA_CB_VERIFY &&
                              status != PARANOIA_CB_OVERLAP && status != PARANOIA_CB_CACHEERR;
    crip_read_failed |= status == PARANOIA_CB_READERR;
    if (status == PARANOIA_CB_SKIP) {
        crip_first_skip = FFMIN(crip_first_skip, n);
        crip_paranoia_spent = 1;
    }
    crip_place_lost |= crip_paranoia_spent && (status == PARANOIA_CB_DRIFT || crip_nothing_verified);
    crip_fill_status(n, status);
    /* n is in 16-bit words for both, as cd-paranoia reads it: the first
     * sector of a read that failed, and the end of what was verified. */
    if (crip_positions_track &&
        (status == PARANOIA_CB_READERR || status == PARANOIA_CB_SKIP))
        crip_error_pos_add(crip_positions_track, n / CD_FRAMEWORDS,
                           status == PARANOIA_CB_SKIP ? CRIP_ERROR_POS_SKIP :
                                                        CRIP_ERROR_POS_READ_ERROR);
}

/* --READ-C2: EACH SECTOR READ WITH ITS C2 ERROR POINTERS (our round 44 lap 3
 * S17, Platterpus's lap 4 S8; *Needs a drive* HW-1).
 *
 * Installed beneath crip_read_audio_recording() when --read-c2 is given and
 * the device is not a disc image, so it is the cdda layer's read for every
 * read made while a track is read. Each such read is sent as one MMC READ CD
 * (BEh) for CD-DA sectors with byte 9 = 12h, user data and the C2 error bits,
 * as round 42's probe read them: each sector comes back as its 2352 bytes of
 * audio and 294 bytes holding one bit a byte, set where the drive's C2 decoder
 * flagged that byte, the first byte's bit the most significant (MMC). The
 * audio goes to paranoia as the cdda layer's own read would have returned it,
 * the same command with byte 9 = 10h on Linux; its order is the drive's, and
 * the cdda layer's byte swapping comes after this, as after its own read.
 *
 * A read whose pointers flag a byte is recorded with each flagged byte's
 * offset in the read (crip_c2_read_add()). A read the C2 form does not
 * complete, refused or failed by the drive, or with no memory for it, is
 * counted in c2_refused_reads and read again through the cdda layer's own
 * read, with its retries, so paranoia gets what it got without the flag and a
 * failure is the cdda layer's to report (failed_reads). Only reads made while
 * a track is read are sent this way; any other passes through.
 *
 * A pointer is the drive's claim, and the record says so: nothing here or in
 * the log says a byte was wrong. Every C2 field differs between drives, and
 * a drive may refuse the form or answer it with zeros, which is why this needs
 * a drive (HW-1): tests/badsector.c answers in that form for an image. */
#define CRIP_C2_BYTES 294
#define CRIP_C2_SECTOR (CDIO_CD_FRAMESIZE_RAW + CRIP_C2_BYTES)

static long crip_read_audio_c2(cdrom_drive_t *d, void *p, lsn_t begin, long sectors)
{
    cyanrip_track *t = crip_positions_track;
    if (!p || sectors <= 0 || !t)
        return crip_cdda_read_audio_c2_lib(d, p, begin, sectors);

    uint8_t *buf = av_malloc(sectors * CRIP_C2_SECTOR);
    uint32_t *offsets = av_malloc(CRIP_C2_FLAGGED_MAX * sizeof(*offsets));
    driver_return_code_t rc = DRIVER_OP_ERROR;
    if (buf && offsets)
        rc = mmc_read_cd(d->p_cdio, buf, begin, 1 /* CD-DA */, false, false,
                         0, true, false, 1 /* C2 error bits */, 0,
                         CRIP_C2_SECTOR, sectors);
    if (rc != DRIVER_OP_SUCCESS) {
        av_free(buf);
        av_free(offsets);
        t->c2_refused_reads++;
        crip_c2_refused_add(t, begin, sectors);
        return crip_cdda_read_audio_c2_lib(d, p, begin, sectors);
    }

    uint32_t nb_flagged = 0;
    int kept = 0;
    for (long s = 0; s < sectors; s++) {
        const uint8_t *sector = buf + s * CRIP_C2_SECTOR;
        const uint8_t *c2 = sector + CDIO_CD_FRAMESIZE_RAW;
        memcpy((uint8_t *)p + s * CDIO_CD_FRAMESIZE_RAW, sector, CDIO_CD_FRAMESIZE_RAW);
        for (int k = 0; k < CRIP_C2_BYTES; k++) {
            if (!c2[k])
                continue;
            for (int bit = 0; bit < 8; bit++) {
                if (!(c2[k] & (0x80 >> bit)))
                    continue;
                nb_flagged++;
                if (kept < CRIP_C2_FLAGGED_MAX)
                    offsets[kept++] = s * CDIO_CD_FRAMESIZE_RAW + k * 8 + bit;
            }
        }
    }
    if (nb_flagged)
        crip_c2_read_add(t, begin, sectors, offsets, kept, nb_flagged);
    av_free(buf);
    av_free(offsets);
    return sectors;
}

/* EACH READ THE CDDA LAYER FAILS, AND WHAT LIBCDIO HELD WHEN IT RETURNED
 * (US-14, our round 44 lap 3 S16): the record's failed_reads.
 *
 * Installed as the cdda layer's read once paranoia is set up, beneath -P 0's
 * salvaging hook, so every read made through the cdda layer while a track is
 * being read passes through it: paranoia's own, its cache-defeat reads, -O's
 * reads beyond the disc and the pregap peak read. It sends nothing to the
 * drive itself and changes nothing it returns. A read is failed when the cdda
 * layer returns a negative count; a short count is a read that succeeded in
 * part, not a failure.
 *
 * WHAT ONE ENTRY IS. libcdio-paranoia's cdda layer (read_blocks() in
 * lib/cdda_interface/cddap_interface.c, read at 10.2+2.0.2) retries a failed
 * request up to 8 times before it returns, shrinking it after the fifth, and
 * the command libcdio built for it is never handed back. So an entry is one
 * failed cdda-layer read, as asked: its first sector and the sectors asked
 * for. It is not one command, and carries no command block: one this program
 * never saw would be a guess.
 *
 * WHEN THE SENSE IS THE READ'S OWN. mmc_last_cmd_sense() returns libcdio's
 * copy of the sense data of the last MMC command it ran. Its Linux driver
 * reads audio by MMC READ CD only (read_audio_sectors_linux() calls
 * mmc_read_sectors(), lib/driver/gnu_linux.c, read at 2.4.0-116-gf94c9cae and
 * unchanged since 2013), and clears that copy before each command it runs
 * (run_mmc_cmd_linux()), and nothing else is
 * sent between the cdda layer's last attempt and the line below. So on Linux
 * what it returns is the last attempt's sense, or none. Other platforms'
 * drivers can read audio by an ioctl that leaves an earlier command's sense in
 * place, so there it is not asked, and the record says so. An image driver
 * holds no sense, so on an image libcdio returns none.
 *
 * A SENSE THAT SAYS THERE IS NO DISC ENDS THE RIP (US-83, `.41`). The rip loop
 * asks about the disc between frames, and libcdio-paranoia retried the frame
 * in hand: on 2026-12-26 a tray opened mid-rip drew 490 refused reads over 65
 * seconds, every one 2/3A/02, before `Drive media changed, stopping!`
 * (docs/rig-2026-12-26-9559c6f/, point 4). ENOMEDIUM is the one error paranoia
 * gives a frame up for at once, and libcdio's Linux driver never sets it for a
 * refused MMC read, so it is set here, and crip_no_disc keeps the sense's
 * ASCQ, -1 until then, for the line the rip stops with. Not where sense is
 * not read. In every read made through the cdda layer, whether or not a track
 * is being ripped: until US-95 it was a track's reads alone, and -f's search,
 * which reads the same way, went on asking an empty drive.
 *
 * NOR IS A FRAME READ ON ONCE A STOP IS ASKED FOR (US-115, `.43`). The rip
 * loop looks for a signal and at --stop-track-file between frames, and
 * paranoia retries the frame in hand: where a sector reads, and differently
 * each time, 280 seconds passed from a SIGTERM to the end of the rip on a
 * disc image. So from then on each read of the frame is refused here, without
 * asking the drive, as if there were no disc, and the loop stops as it did
 * between frames. crip_frame_stopped says that a read was, and nothing it
 * did not read counts as an error. */
static int crip_no_disc = -1;
static cyanrip_ctx *crip_frame_ctx; /* while cyanrip_read_frame() reads */
static int crip_frame_stopped;

static int crip_stop_requested(cyanrip_ctx *ctx, int number, int force);

static int crip_stop_in_frame(void)
{
    if (crip_frame_ctx && !crip_frame_stopped)
        crip_frame_stopped = quit_now || (crip_positions_track &&
            crip_stop_requested(crip_frame_ctx, crip_positions_track->number, 0));
    return crip_frame_ctx && crip_frame_stopped;
}

static long crip_read_audio_recording(cdrom_drive_t *d, void *p, lsn_t begin,
                                      long sectors)
{
    if (crip_stop_in_frame()) {
#ifdef ENOMEDIUM
        errno = ENOMEDIUM;
#endif
        return -1;
    }
    crip_diag_note_cdda_read(begin);
    const long got = crip_cdda_read_audio_lib(d, p, begin, sectors);
    if (p)
        crip_given_note(begin, got, p, d->b_swap_bytes && d->bigendianp == !AV_HAVE_BIGENDIAN);
    if (got >= 0)
        return got;

    /* The salvaging hook reads errno for ENOMEDIUM after this returns. */
    const int saved_errno = errno;
    CRIPFailedRead e = { .lsn = begin, .sectors = sectors };
    crip_diag_clock(&e.ms, &e.wall_us);
#ifdef __linux__
    cdio_mmc_request_sense_t *sense = NULL;
    const int n = mmc_last_cmd_sense(d->p_cdio, &sense);
    if (n > 0 && sense) {
        e.sense_state = CRIP_SENSE_PRESENT;
        e.sense_len = FFMIN(n, CRIP_SENSE_MAX);
        memcpy(e.sense, sense, e.sense_len);
    } else {
        e.sense_state = CRIP_SENSE_NONE;
    }
    free(sense);
#else
    e.sense_state = CRIP_SENSE_NOT_READ;
#endif
    if (crip_positions_track)
        crip_failed_read_add(crip_positions_track, &e);
    errno = saved_errno;
#ifdef ENOMEDIUM
    if (e.sense_state == CRIP_SENSE_PRESENT &&
        (crip_no_disc = crip_no_disc_ascq(e.sense, e.sense_len)) >= 0)
        errno = ENOMEDIUM;
#endif
    return got;
}

/* Under -O, a frame outside the disc is read once, through the cdda layer
 * and not through paranoia, and a refused one is written as silence (round
 * 35; proposed in our round 32 lap 1 S18, first in Platterpus's order of
 * their lap 2 S19). Through paranoia it was retried to the retry limit with
 * no timeout of ours, and on a disc image at -P 0 the read of the first
 * frame past the disc never returned at all: cdio_paranoia_read_limited()
 * spun until killed, through a SIGTERM.
 *
 * cdio_cddap_read() is what paranoia reads through, so the frame gets the
 * byte order the rest of the track gets. The -P 0 salvaging hook is set
 * aside for the one sector, because it zeroes a sector it cannot read and
 * reports it read, and the refusal is the thing being counted. A refusal is
 * not a ripping error: the track's `Beyond disc:` line counts it, and the
 * cdda layer's message for it is drained rather than logged. */
static const uint8_t *crip_read_frame_beyond_disc(cyanrip_ctx *ctx, lsn_t lsn)
{
    static uint8_t frame[CDIO_CD_FRAMESIZE_RAW];
    long (*hook)(cdrom_drive_t *, void *, lsn_t, long) = ctx->drive->read_audio;

    if (hook == crip_read_audio_salvaging)
        ctx->drive->read_audio = crip_cdda_read_audio;

    crip_stall_read_begin(crip_reading_track, lsn);
    long got = cdio_cddap_read(ctx->drive, frame, lsn, 1);
    crip_stall_read_end();

    ctx->drive->read_audio = hook;

    char *msg = cdio_cddap_errors(ctx->drive);
    if (msg)
        cdio_cddap_free_messages(msg);

    ctx->overread_frames++;
    ctx->overread_resync = 1;
    if (got != 1) {
        ctx->overread_refused++;
        return silent_frame;
    }
    return frame;
}

/* The next frame through paranoia, `lsn` where it is; or NULL and *unplaced
 * set where paranoia could not start from it, by status_cb()'s jump. In a
 * function of its own, so the jump passes over none of the caller's. */
static const uint8_t *crip_paranoia_read(cyanrip_ctx *ctx, lsn_t lsn, int *unplaced)
{
    crip_frame_lsn = lsn;
    crip_frame_armed = 1;
    if (setjmp(crip_frame_unplaced)) {
        *unplaced = 1;
        return NULL;
    }
    const uint8_t *data = (void *)cdio_paranoia_read_limited(ctx->paranoia, &status_cb,
                                      crip_frame_retry_limit(ctx->settings.max_retries));
    crip_frame_armed = 0;
    return data;
}

/* One frame read without paranoia, through the cdda layer it reads through, so
 * in the same byte order. Whether the drive gave it.
 *
 * That layer asks a drive up to nine times for a sector it will not give. After
 * CRIP_REFUSED_RUN in a row that stayed so, each more is asked for once, until
 * one is given: over a hundred bad sectors in a row, nine for each came to more
 * reads than paranoia's own had. Not from the second on: beside a dead sector
 * there can be some that read at the third try. */
#define CRIP_REFUSED_RUN 8
static int crip_read_frame_alone(cyanrip_ctx *ctx, lsn_t lsn, uint8_t *frame)
{
    static lsn_t refused = CDIO_INVALID_LSN;
    static int run;
    const int retries = ctx->drive->error_retry;

    if (refused == CDIO_INVALID_LSN || lsn != refused + 1)
        run = 0;
    if (run >= CRIP_REFUSED_RUN)
        ctx->drive->error_retry = 0;
    crip_stall_read_begin(crip_reading_track, lsn);
    const long got = cdio_cddap_read(ctx->drive, frame, lsn, 1);
    crip_stall_read_end();
    ctx->drive->error_retry = retries;
    refused = got == 1 ? CDIO_INVALID_LSN : lsn;
    run++;
    char *msg = cdio_cddap_errors(ctx->drive);
    if (msg)
        cdio_cddap_free_messages(msg);
    return got == 1;
}

/* Has the drive read as much as paranoia takes its cache to hold, on from `lsn`
 * and at the end of the disc from its start, so that its next answer for `lsn`
 * is a new read of the disc and not the last one again. Whether what it reads
 * there is good is no matter. */
static void crip_empty_drive_cache(cyanrip_ctx *ctx, lsn_t lsn)
{
    const int retries = ctx->drive->error_retry;
    long left = cdio_paranoia_cachemodel_size(ctx->paranoia, -1);
    uint8_t *buf = ctx->is_image ? NULL :
                   av_malloc_array(ctx->drive->nsectors, CDIO_CD_FRAMESIZE_RAW);

    ctx->drive->error_retry = 0;
    crip_stall_read_begin(crip_reading_track, lsn);
    for (lsn_t at = lsn + 1; buf && left > 0;) {
        if (at > ctx->audio_end_lsn)
            at = ctx->start_lsn;
        const long n = FFMIN3(left, ctx->drive->nsectors, ctx->audio_end_lsn - at + 1);
        cdio_cddap_read(ctx->drive, buf, at, n);
        at += n;
        left -= n;
    }
    crip_stall_read_end();
    ctx->drive->error_retry = retries;
    char *msg = cdio_cddap_errors(ctx->drive);
    if (msg)
        cdio_cddap_free_messages(msg);
    av_free(buf);
}

/* Whether the drive gives `frame` for `lsn` once more, the same or, where
 * `heard` is set, the same audio (crip_frame_alike()). A drive whose reads move
 * about never gives a frame twice the same, nor does a worn sector, and while
 * nothing else ended a silence, one bad sector at the end of one had the music
 * after it written as silence, 267 frames of it to the end of a disc. */
static int crip_read_frame_again(cyanrip_ctx *ctx, lsn_t lsn, const uint8_t *frame, int heard)
{
    static int16_t again[CD_FRAMEWORDS];

    crip_empty_drive_cache(ctx, lsn);
    return crip_read_frame_alone(ctx, lsn, (uint8_t *)again) &&
           (!memcmp(frame, again, sizeof(again)) ||
            (heard && crip_frame_alike((const int16_t *)frame, again, -1)));
}

/* The frame paranoia could not start from (status_cb()), or has lost its
 * place at, or `had`, which it may have taken from another place: the drive's
 * audio if it gives any, twice where silence is the likelier, else silence. One
 * that paranoia had right is not counted, nor one that a stop kept from being
 * read. Paranoia goes on after the first frame the drive gives. `alone` is
 * where the frame read by itself is, or goes: `got`, or -1 where it has not
 * been asked for yet. */
static const uint8_t *crip_read_frame_unplaced(cyanrip_ctx *ctx, lsn_t lsn,
                                               const uint8_t *had, uint8_t *alone, int got)
{
    const int likely = crip_silence_likely(lsn, (const int16_t *)silent_frame, 0);

    if (got < 0)
        got = crip_read_frame_alone(ctx, lsn, alone);

    if (got && likely && memcmp(alone, silent_frame, CDIO_CD_FRAMESIZE_RAW))
        crip_frame_doubtful = !(got = crip_read_frame_again(ctx, lsn, alone, 1));
    if (!crip_frame_stopped) {
        crip_filled_in.frames += !got || !had || memcmp(alone, had, CDIO_CD_FRAMESIZE_RAW);
        crip_filled_in.not_filled += !got;
    }
    ctx->overread_resync = got;
    crip_place_lost = !got;
    crip_first_skip = FFMIN(crip_first_skip, (long)lsn * CD_FRAMEWORDS);
    crip_paranoia_spent = 1;
    return got ? alone : silent_frame;
}

/* PARANOIA CAN LOSE ITS PLACE AND SAY NOTHING (US-118). Where a read has failed
 * beside a silence, it can take the zeros it put in for the failed read for that
 * silence, and go on with the audio after them: 208 frames, to the end of a
 * track, came 14,481 samples early on what was taken for a drive, with no skip,
 * no drift and no error, and every read of -Z agreed on them. Music that repeats
 * itself is matched with its own next bar as well. What the drive gave tells
 * (crip_given_denies()), at no read more, and then the frame read by itself.
 *
 * Where that is as unlike paranoia's, the drive's is taken: a frame of it is
 * where the drive says it is. But where no read has failed paranoia matched two
 * reads, and where half of the two is the same it can be a worn sector. There
 * paranoia is let be unless the drive gives its own twice the same. At -P 1 it
 * matched nothing. Where the drive will not give the frame it is silence.
 *
 * To ask twice empties the drive's cache, some 1,150 sectors read each time. So
 * once CRIP_DENIED_IN_VAIN frames in a row did not come twice, a frame whose
 * last two reads differ is not asked for again: a drive whose reads move
 * further than crip_frame_alike() looks had each frame of a disc cost so.
 *
 * `data` where it is right, else what crip_read_frame_unplaced() makes of it,
 * and *unplaced set. */
#define CRIP_DENIED_IN_VAIN 4
static int crip_denied_in_vain;

static const uint8_t *crip_read_frame_denied(cyanrip_ctx *ctx, lsn_t lsn,
                                             const uint8_t *data, int matched, int *unplaced)
{
    static uint8_t frame[CDIO_CD_FRAMESIZE_RAW];
    int16_t before[CD_FRAMEWORDS] = { 0 };
    const struct CRIPGiven *g = crip_given_of(lsn);

    if (g)
        memcpy(before, g->last, sizeof(before));
    const int got = crip_read_frame_alone(ctx, lsn, frame);
    const int alike = got ? crip_frame_alike((const int16_t *)data, (const int16_t *)frame, -1) : 0;

    if (crip_frame_stopped || alike == 2)
        return data;
    if (got && (matched || (alike && !crip_nothing_verified))) {
        if (crip_denied_in_vain >= CRIP_DENIED_IN_VAIN &&
            memcmp(before, frame, sizeof(before)))
            return data;
        if (!crip_read_frame_again(ctx, lsn, frame, 0)) {
            crip_denied_in_vain++;
            return data;
        }
    }
    crip_denied_in_vain = 0;
    *unplaced = 1;
    return crip_read_frame_unplaced(ctx, lsn, data, frame, got);
}

/* `data`, a frame from paranoia, with what the drive gives for it by itself
 * wherever its silence is paranoia's own. Only zeros that the disc did not give
 * are replaced: the rest of the frame was verified, or read and handed over as it
 * was, and the drive's has to agree with it, or the drive did not return the
 * sector where it was asked and its audio does not fit here. Where the drive
 * gives silence too it is the disc's, and is not counted.
 *
 * After a skip, and at -P 1, any such zero may be paranoia's. With no skip it
 * is only one between two silences paranoia did verify, so a run of zeros
 * shorter than those is audio. There, and wherever else silence is the
 * likelier, what the drive gives in its place has to come twice
 * (crip_read_frame_again()).
 *
 * Else read once, since paranoia has asked for it at least five times already
 * and the cdda layer asks up to eight times more for each. Nothing verifies
 * it, so the errors the skip counted stand, and the track's block says how
 * many frames were read so (`Filled in:`). */
static const uint8_t *crip_fill_silence(cyanrip_ctx *ctx, lsn_t lsn, const uint8_t *data)
{
    static int16_t out[CD_FRAMEWORDS];
    const long begin = (long)lsn * CD_FRAMEWORDS, end = begin + CD_FRAMEWORDS;
    const int bridged = !crip_nothing_verified && crip_first_skip >= end;
    const int16_t *in = (const int16_t *)data;
    uint8_t own[CD_FRAMEWORDS] = { 0 };
    int zeros = 0, likely = bridged;

    for (int i = 0; i < crip_nb_fills; i++)
        for (long w = FFMAX(crip_fills[i].from, begin); w < FFMIN(crip_fills[i].to, end); w++)
            own[w - begin] = !in[w - begin] && !crip_given_silent(lsn, w - begin);

    for (int w = 0, run = 0; w < CD_FRAMEWORDS; w += FFMAX(run, 1)) {
        for (run = 0; w + run < CD_FRAMEWORDS && !in[w + run]; run++)
            ;
        if (bridged && run < CRIP_BRIDGE_WORDS)
            memset(own + w, 0, FFMAX(run, 1));
        else if (run && !likely && memchr(own + w, 1, run))
            likely = crip_silence_likely(lsn, in, w);
    }
    for (int w = 0; w < CD_FRAMEWORDS; w++)
        zeros += own[w];

    /* Those whose last frame this is are done with */
    for (int i = 0; i < crip_nb_fills; i++)
        if (crip_fills[i].to <= end)
            crip_fills[i--] = crip_fills[--crip_nb_fills];

    if (!zeros)
        return data;

    int fits = crip_read_frame_alone(ctx, lsn, (uint8_t *)out), differs = 0;
    for (int w = 0; fits && w < CD_FRAMEWORDS; w++) {
        fits = own[w] || out[w] == in[w];
        differs |= out[w] != in[w];
    }
    if (fits && !differs)
        return data;
    if (fits && likely)
        crip_frame_doubtful = !(fits = crip_read_frame_again(ctx, lsn, (const uint8_t *)out, 1));
    if (crip_frame_stopped)
        return data;
    crip_filled_in.frames++;
    crip_filled_in.not_filled += !fits;
    return fits ? (const uint8_t *)out : data;
}

static const uint8_t *crip_read_frame(cyanrip_ctx *ctx, lsn_t lsn)
{
    int err = 0;
    char *msg = NULL;

    const uint8_t *data;
    int unplaced = 0;
    const int not_filled = crip_filled_in.not_filled;
    const long next = (lsn + 1L) * CD_FRAMEWORDS;
    uint8_t image[CDIO_CD_FRAMESIZE_RAW];
    static uint8_t alone[CDIO_CD_FRAMESIZE_RAW];

    if (ctx->settings.overread_leadinout &&
        (lsn < ctx->start_lsn || lsn > ctx->audio_end_lsn))
        return crip_read_frame_beyond_disc(ctx, lsn);

    if (ctx->overread_resync) {
        crip_seek(ctx, lsn, 0);
        ctx->overread_resync = 0;
    }

    crip_stall_read_begin(crip_reading_track, lsn);

    data = crip_place_lost && crip_first_skip < next ? NULL :
           crip_paranoia_read(ctx, lsn, &unplaced);

    crip_stall_read_end();
    unplaced |= crip_place_lost && crip_first_skip < next;
    crip_frame_doubtful = unplaced;
    for (int i = 0; i < crip_nb_fills; i++)
        crip_frame_doubtful |= crip_fills[i].from < next && crip_fills[i].to > next - CD_FRAMEWORDS;

    msg = cdio_cddap_errors(ctx->drive);
    if (crip_no_disc >= 0) {
        /* The caller stops with the drive's own reason. The cdda layer's lines
         * for the same read say `Unknown, unrecoverable error`. */
        if (msg)
            cdio_cddap_free_messages(msg);
        crip_count_error(ctx, CRIP_ERR_FRAME_READ, 1);
        return silent_frame;
    }
    if (msg) {
        cyanrip_log(ctx, 0, "\ncdio error: ");
        crip_log_library_text(ctx, msg, NULL, 0);
        cyanrip_log(ctx, 0, "\n");
        cdio_cddap_free_messages(msg);
        err = 1;
    }
    if (crip_frame_stopped) {
        crip_count_error(ctx, CRIP_ERR_FRAME_READ, err);
        return silent_frame;
    }

    const int matched = !crip_read_failed && !crip_nothing_verified;
    if (unplaced) {
        data = crip_read_frame_unplaced(ctx, lsn, data, alone, -1);
        /* A frame of an image is where it says it is: at -P 1 what paranoia
         * could not place there is no error of the disc's, where no read failed */
        err |= !ctx->is_image || !crip_nothing_verified || crip_read_failed ||
               crip_filled_in.not_filled != not_filled;
    } else if (ctx->is_image && crip_nothing_verified && data &&
               (!crip_read_frame_alone(ctx, lsn, image) || memcmp(image, data, sizeof(image)))) {
        /* A frame of an image is where it says it is, and what paranoia gives
         * at -P 1 need not be, with or without a skip (US-111) */
        data = crip_read_frame_unplaced(ctx, lsn, data, alone, -1);
        unplaced = 1;
    } else if (data && crip_given_denies(lsn, (const int16_t *)data, matched)) {
        data = crip_read_frame_denied(ctx, lsn, data, matched, &unplaced);
        /* At -P 1 it is no error of the disc's, where no read failed */
        err |= unplaced && (crip_read_failed || !crip_nothing_verified);
    }

    if (!data) {
        if (!msg) {
            cyanrip_log(ctx, 0, "\nFrame read failed!\n");
            err = 1;
        }
        data = silent_frame;
    }

    if (crip_nb_fills && !unplaced)
        data = crip_fill_silence(ctx, lsn, data);

    /* A frame that would not read by itself either is an error, whether or
     * not the library said one: at -P 1, for a sector among the last few of
     * the disc, it says none, and the track was `read with no error reported`
     * over its silence (US-110). Only where this read has counted no other,
     * since a message for the same sector may have come with an earlier frame. */
    if (crip_filled_in.not_filled != not_filled && !crip_read_counted)
        err = 1;
    crip_read_counted |= err;

    crip_count_error(ctx, CRIP_ERR_FRAME_READ, err);

    return data;
}

static const uint8_t *cyanrip_read_frame(cyanrip_ctx *ctx, lsn_t lsn)
{
    crip_frame_ctx = ctx;
    crip_frame_stopped = 0;
    const uint8_t *data = crip_read_frame(ctx, lsn);
    crip_frame_ctx = NULL;
    crip_silence_note(lsn, (const int16_t *)data);
    return data;
}

/* Whether the drive answered the last read with no disc present, or says the
 * disc has changed or stops answering: said, as a rip's own loop says it, and
 * the run's exit code set. For -f's search, which reads as a rip does and
 * until US-95 asked neither. */
static int crip_search_lost_disc(cyanrip_ctx *ctx)
{
    if (crip_no_disc >= 0) {
        cyanrip_log(ctx, 0, "\nDrive answered a read with no disc present (sense key 2h, ASC 3Ah, ASCQ %02Xh%s), stopping!\n",
                    crip_no_disc, crip_no_disc_tray(crip_no_disc));
    } else {
        const int changed = get_media_changed(ctx);
        if (!changed)
            return 0;
        if (changed > 0)
            cyanrip_log(ctx, 0, "\nDrive media changed, stopping!\n");
        else
            cyanrip_log(ctx, 0, "\nDrive media change query failed (libcdio error %i): the drive stopped answering, so nothing more is read; stopping!\n", changed);
    }
    ctx->exit_class = CRIP_EXIT_IOERR;
    return 1;
}

static int search_for_offset(cyanrip_track *t, int *offset_found,
                             const uint8_t *mem, int dir,
                             int guess, int bytes)
{
    /* The guess first, 0 included: it was tried only when not 0, and the
     * scan below skips it, so an offset of 0 was never tested and a drive
     * that needs none ended `No track was long enough` (the review of
     * 2026-11-16's audit candidates; upstream's 648b1dd too). */
    {
        const uint8_t *start_addr = mem + guess*4;
        uint32_t accurip_v1 = 0x0;
        for (int j = 0; j < (CDIO_CD_FRAMESIZE_RAW >> 2); j++)
            accurip_v1 += AV_RL32(&start_addr[j*4]) * (j + 1);
        if (crip_find_ar(t, accurip_v1, 1) == t->ar_db_max_confidence && accurip_v1) {
            *offset_found = guess;
            return 1;
        }
    }

    /* Each window is a frame, 588 samples read forward from where it starts,
     * and mem is the buffer's middle, `bytes` from either end. Forward, the
     * scan stops where the window would leave the buffer: it ran on to
     * `bytes`, so for an offset above (radius - 1) * 588 samples it read up
     * to 2348 bytes past the buffer, which valgrind reports (US-55; our
     * round 43 lap 3 S4; upstream's 648b1dd too). An offset in that last
     * frame is tested at the next radius, twice as wide, and no read of the
     * drive changes. Backward, every window ends at or before the middle.
     * The guess above is an offset this radius's scans found, so its window
     * is inside the buffer too. */
    const int last = dir > 0 ? bytes - CDIO_CD_FRAMESIZE_RAW : bytes - 4;
    for (int byte_off = ((dir < 0) * 4); byte_off <= last; byte_off += 4) {
        if (quit_now)
            return 0;

        int offset = dir * (byte_off >> 2);
        if (guess == offset)
            continue;

        const uint8_t *start_addr = mem + dir * byte_off;
        uint32_t accurip_v1 = 0x0;
        for (int j = 0; j < (CDIO_CD_FRAMESIZE_RAW >> 2); j++)
            accurip_v1 += AV_RL32(&start_addr[j*4]) * (j + 1);
        if (crip_find_ar(t, accurip_v1, 1) == t->ar_db_max_confidence && accurip_v1) {
            *offset_found = offset;
            return 1;
        }
    }

    return 0;
}

/* Returns 0 when it printed `Drive offset of ... found`, else 1: a search that
 * ends without an offset exits 1 from round 30, so the exit code says whether
 * the search succeeded (cyanrip_run()). 0 for success, as everywhere else here:
 * the provider contract reads a `return 1` after a message as that message's
 * failure path, and with 1 for success it filed `Drive offset ... found` as a
 * fatal message and the two lines that end a failed search as neither. */
static int search_for_drive_offset(cyanrip_ctx *ctx, int range)
{
    int had_ar = 0, did_check = 0, stopped = 0, lost = 0;
    int offset_found = 0, offset_found_samples = 0;
    uint8_t *mem = av_malloc(2 * range * CDIO_CD_FRAMESIZE_RAW);

    if (ctx->ar_db_status != CYANRIP_ACCUDB_FOUND)
        goto end;

    for (int t_idx = 0; t_idx < ctx->nb_tracks; t_idx++) {
        cyanrip_track *t = &ctx->tracks[t_idx];
        /* By the track's number on the disc, as AccurateRip's entry for it
         * is. It asked for track t_idx + 1, which is that track only when
         * the disc starts at 1: from a CUE sheet numbered from 3, which
         * libcdio before 2.2.1 keeps, it compared track 3's audio with track
         * 5's entry and read sectors before the disc for a track it does not
         * have (the review of 2026-11-16's audit candidates; upstream's
         * 648b1dd too). */
        lsn_t start = cdio_get_track_lsn(ctx->cdio, t->cd_track_number);
        lsn_t end = cdio_get_track_last_lsn(ctx->cdio, t->cd_track_number);

        if (t->ar_db_status != CYANRIP_ACCUDB_FOUND)
            continue;
        else
            had_ar |= 1;

        if (start == CDIO_INVALID_LSN || end == CDIO_INVALID_LSN ||
            (end - start) < (450 + range))
            continue;

        did_check |= 1;

        /* Set start/end ranges */
        start += 450 - range;
        end = start + 2*range;

        size_t bytes = 0;

        cyanrip_log(ctx, 0, "Loading data for track %i...\n", t->number);
        crip_seek(ctx, start, 0);

        crip_reading_track = t->number;

        for (int i = 0; i < 2*range; i++) {
            const uint8_t *data = cyanrip_read_frame(ctx, start + i);
            memcpy(mem + bytes, data, CDIO_CD_FRAMESIZE_RAW);
            bytes += CDIO_CD_FRAMESIZE_RAW;
            if ((lost = crip_search_lost_disc(ctx)))
                goto end;
            if (quit_now) {
                cyanrip_log(ctx, 0, "Stopping, offset finding incomplete!\n");
                stopped = 1;
                goto end;
            }
        }

        int found, offset;
        int dir = (offset_found && (offset_found_samples < 0)) ? -1 : +1;

        cyanrip_log(ctx, 0, "Data loaded, searching for offsets...\n");

        found = search_for_offset(t, &offset, mem + (bytes >> 1), dir, offset_found_samples,
                                  range * CDIO_CD_FRAMESIZE_RAW);
        if (!found)
            found = search_for_offset(t, &offset, mem + (bytes >> 1), -dir, 0,
                                      range * CDIO_CD_FRAMESIZE_RAW);

        if (!found) {
            cyanrip_log(ctx, 0, "Nothing found for track %i%s\n", t->number,
                        t_idx != (ctx->nb_tracks - 1) ? ", trying another track" : "");
        } else if (!offset_found) {
            offset_found_samples = offset;
            offset_found++;
            cyanrip_log(ctx, 0, "Offset of %c%i found in track %i%s\n",
                        offset >= 0 ? '+' : '-', abs(offset), t->number,
                        t_idx != (ctx->nb_tracks - 1) ? ", trying to confirm with another track" : "");
        } else if (offset_found_samples == offset) {
            offset_found++;
            cyanrip_log(ctx, 0, "Offset of %c%i confirmed (confidence: %i) in track %i%s\n",
                        offset >= 0 ? '+' : '-', abs(offset), offset_found, t->number,
                        t_idx != (ctx->nb_tracks - 1) ? ", trying to confirm with another track" : "");
        } else {
            cyanrip_log(ctx, 0, "New offset of %c%i found at track %i, scrapping old offset of %c%i%s\n",
                        offset >= 0 ? '+' : '-', abs(offset), t->number,
                        offset_found_samples >= 0 ? '+' : '-', abs(offset_found_samples),
                        t_idx != (ctx->nb_tracks - 1) ? ", trying to confirm with another track" : "");
            offset_found_samples = offset;
            offset_found = 1;
        }
    }

end:
    av_free(mem);

    /* A STOP ENDS THE SEARCH. It used to fall through to the retry below
     * whenever no offset had been found yet, so a stopped -f printed `trying
     * again with a larger radius`, read a frame, stopped again, and repeated
     * until the radius outgrew every track. Upstream's structure is the same
     * (`src/cyanrip_main.c:524-575` at f8ebf48). A stop that lands outside
     * the read loop, while a track's data is searched, is said here, so every
     * stopped search prints the line. Read from the source, not run: no
     * fixture's disc is in AccurateRip, which the search needs. Round 30. */
    if (quit_now && !stopped && !lost)
        cyanrip_log(ctx, 0, "Stopping, offset finding incomplete!\n");

    /* Nor is an offset some tracks agreed on before the disc went claimed as
     * found: the search did not end */
    if (lost) {
        ctx->offset_search = CRIP_OFFSET_SEARCH_STOPPED;
        return 1;
    }

    /* Each ending also records itself for the -j record's offset_search
     * (round 32, our lap 1 S10), where it prints its line, so the two cannot
     * name different endings. A retry with a larger radius records nothing:
     * the search it calls ends somewhere, and that is what is recorded. */
    if (!offset_found) {
        if (quit_now) {
            ctx->offset_search = CRIP_OFFSET_SEARCH_STOPPED;
            return 1;
        }
        if (!had_ar) {
            ctx->offset_search = CRIP_OFFSET_SEARCH_NO_AR;
            cyanrip_log(ctx, 0, "No track has an AccurateRip entry, so the offset cannot be found.\n");
            return 1;
        }
        if (!did_check) {
            ctx->offset_search = CRIP_OFFSET_SEARCH_NO_TRACK;
            cyanrip_log(ctx, 0, "No track was long enough, unable to find drive offset!\n");
            return 1;
        }
        cyanrip_log(ctx, 0, "Was not able to find drive offset with a radius of %i frames"
                    ", trying again with a larger radius...\n", range);
        return search_for_drive_offset(ctx, 2*range);
    }

    ctx->offset_search = CRIP_OFFSET_SEARCH_FOUND;
    ctx->offset_search_samples = offset_found_samples;
    ctx->offset_search_confidence = offset_found;
    cyanrip_log(ctx, 0, "Drive offset of %c%i found (confidence: %i)!\n",
                offset_found_samples >= 0 ? '+' : '-', abs(offset_found_samples), offset_found);
    return 0;
}

/* Whether the device is a disc image. The offset check and the subcode
 * preemphasis read below used CDIO_DRIVE_CAP_READ_ISRC to tell a drive from
 * an image, which held until libcdio 2.3.0 began reporting that bit for all
 * three image drivers (libcdio 998d123, "Image driver supports ISRC"). From
 * then on every image rip without -s stopped at "Offset is unset!", and every
 * track tried a sub-channel read no image driver implements. Ask the driver. */
static int crip_is_image_driver(cyanrip_ctx *ctx)
{
    switch (cdio_get_driver_id(ctx->cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        return 1;
    default:
        return 0;
    }
}

static void track_read_extra(cyanrip_ctx *ctx, cyanrip_track *t)
{
    if (!t->track_is_data) {
        /* ISRC code. Since round 32 (our lap 1 S10, Platterpus's lap 2 S7)
         * the disc's own ISRC is read for every audio track, one passed in
         * with -t included, and kept apart from the one the files carry, so
         * the -j record states both. It is one sub-channel read a track, made
         * once. Which ISRC the files carry is decided exactly as before: the
         * disc's, only when -t gave none and no earlier track reported none. */
        if (!t->extra_read) {
            /* A failed capabilities query sets every word to
             * CDIO_DRIVE_CAP_ERROR, which says nothing about ISRC (our round
             * 36 lap 12 S11 (c), accepted by Platterpus's lap 13 S5). */
            if (ctx->rcap & CDIO_DRIVE_CAP_ERROR) {
                t->isrc_disc_reason = "the capabilities query failed";
            } else if (!(ctx->rcap & CDIO_DRIVE_CAP_READ_ISRC)) {
                t->isrc_disc_reason = "the driver does not report reading ISRC";
            } else {
                crip_wait_begin_track("the ISRC read", t->number);
                const char *isrc_str = cdio_get_track_isrc(ctx->cdio, t->cd_track_number);
                crip_stall_wait_end();
                /* None from the drive's READ SUB-CHANNEL, as the BDR-209D
                 * answered for every track of a disc whose ISRCs EAC's cue
                 * gives (the claude-code-skills session's known fixes of
                 * 2026-10-21, item 8): read the track's own Q frames for a
                 * mode-3 one, then, if none carried a code, ask libcdio again
                 * with the drive's head inside the track, since a drive may
                 * answer for wherever it last read, as the pre-emphasis read
                 * below allows for. Not on an image, which has no sub-channel
                 * and whose answer is the cue sheet's. */
                struct cyanrip_subq_isrc scan = { 0 };
                int scanned = 0, again = 0;
                if (!isrc_str && !crip_is_image_driver(ctx)) {
                    const lsn_t start = cdio_get_track_lsn(ctx->cdio, t->cd_track_number);
                    const lsn_t last = cdio_get_track_last_lsn(ctx->cdio, t->cd_track_number);
                    if (start != CDIO_INVALID_LSN && last != CDIO_INVALID_LSN && last > start) {
                        /* A second in, clear of the pregap and of a drive
                         * answering a sector or more off, for 200 sectors: an
                         * ISRC the disc carries is in at least one frame of
                         * every hundred. */
                        lsn_t first = start + 75 <= last ? start + 75 : start;
                        int count = last - first + 1 < 200 ? last - first + 1 : 200;
                        crip_wait_begin_track("the ISRC search of the Q frames", t->number);
                        cyanrip_read_isrc_subq(ctx->cdio, first, count, &scan);
                        crip_stall_wait_end();
                        scanned = 1;
                        if (!scan.found) {
                            crip_wait_begin_track("the second ISRC read", t->number);
                            isrc_str = cdio_get_track_isrc(ctx->cdio, t->cd_track_number);
                            crip_stall_wait_end();
                            again = 1;
                        }
                    }
                }
                if (scan.found && !crip_code_is_set(scan.isrc)) {
                    t->isrc_disc_reason = "libcdio returned none, and a Q frame of the "
                                          "track carried an all-zero ISRC";
                    t->isrc_disc_none = 1;
                } else if (scan.found) {
                    t->isrc_disc_read = "q frames";
                    if (!(t->isrc_disc = av_strdup(scan.isrc))) {
                        t->isrc_disc_read = NULL;
                        t->isrc_disc_reason = "out of memory";
                    } else if (!crip_isrc_is_iso3901(scan.isrc)) {
                        t->isrc_disc_reason = "not an ISO 3901 code, so not used";
                        t->isrc_disc_malformed = 1;
                    }
                } else if (!isrc_str && scanned) {
                    char reason[160];
                    cyanrip_subq_isrc_reason(&scan, reason, sizeof(reason));
                    t->isrc_disc_reason_owned = av_strdup(reason);
                    t->isrc_disc_reason = t->isrc_disc_reason_owned ?
                                          t->isrc_disc_reason_owned : "libcdio returned none";
                    t->isrc_disc_none = 1;
                } else if (!isrc_str) {
                    t->isrc_disc_reason = "libcdio returned none";
                    t->isrc_disc_none = 1;
                } else {
                    /* All zeroes is what a drive returns for a track with
                     * no ISRC, so it is none (upstream's crip_code_is_set(),
                     * b40c1f0), with its own reason: the record says what
                     * libcdio returned and why it was not taken. */
                    if (!isrc_str[0]) {
                        t->isrc_disc_reason = "libcdio returned an empty ISRC";
                        t->isrc_disc_none = 1;
                    } else if (!crip_code_is_set(isrc_str)) {
                        t->isrc_disc_reason = "libcdio returned an all-zero ISRC";
                        t->isrc_disc_none = 1;
                    } else if (!(t->isrc_disc = av_strdup(isrc_str))) {
                        t->isrc_disc_reason = "out of memory";
                    } else if (!crip_isrc_is_iso3901(isrc_str)) {
                        t->isrc_disc_reason = "not an ISO 3901 code, so not used";
                        t->isrc_disc_malformed = 1;
                    }
                    if (t->isrc_disc)
                        t->isrc_disc_read = crip_is_image_driver(ctx) ? "disc image" :
                                            again ? "read sub-channel, again" :
                                                    "read sub-channel";
                    cdio_free((void *)isrc_str);
                }
            }
        }
        /* THE DISC'S CODE WINS, since .35: an ISRC the disc returned is what
         * the files carry, over one -t or CD-TEXT gave, track by track, so a
         * track whose read returned none keeps theirs. A MusicBrainz ISRC
         * names a recording, which can carry several; the disc's is a
         * measurement of this pressing. Until .35 that took
         * --prefer-disc-isrc (round 35, Platterpus's TASKS R20), and without
         * it CD-TEXT's ISRC outranked the disc's checked code, against
         * cdtext.c's own rule that CD-TEXT only fills gaps (US-2). Our round
         * 41 lap 3 S22 asked; Platterpus's lap 4 S14 answered that the disc's
         * should win by default, and asked us to keep accepting the flag,
         * which every rip of theirs sends: it is now a no-op. A code that is
         * not an ISO 3901 code is never written (round 35, Platterpus's lap 2
         * S7, our lap 4 S5): the record and the Disc ISRC: line keep it,
         * saying it was not used. */
        const char *disc_isrc_usable = t->isrc_disc && !t->isrc_disc_malformed ?
                                       t->isrc_disc : NULL;
        if (disc_isrc_usable)
            av_dict_set(&t->meta, "isrc", disc_isrc_usable, 0);

        /* TOC preemphasis flag*/
        t->preemphasis_in_toc = !!cdio_cddap_track_preemp(ctx->drive, t->cd_track_number);

        /* Subcode preemphasis flag, read on every audio track since .36,
         * whatever the TOC's says, so the log can give both (our round 43
         * lap 1 S14, Platterpus's lap 2 S7); .35 read it only where the TOC's
         * was off. The subchannel is given for wherever the drive last read,
         * so read from inside the track first, and only take it if it's this
         * track's (upstream's 59b3f2d): an answer for another track is not
         * this track's flag read. No image driver implements this read.
         * Named to the stall watchdog, as the ISRC read above is. */
        t->preemphasis_in_subcode = 0;
        t->preemphasis_subcode_read = 0;
        if ((ctx->rcap & CDIO_DRIVE_CAP_READ_ISRC) && !crip_is_image_driver(ctx)) {
            uint8_t frame[CDIO_CD_FRAMESIZE_RAW];
            cdio_subchannel_t subchannel_data = { 0 };
            lsn_t lsn = cdio_get_track_lsn(ctx->cdio, t->cd_track_number) + 75;
            crip_wait_begin_track("the pre-emphasis sub-code read", t->number);
            driver_return_code_t ret = cdio_read_audio_sectors(ctx->cdio, frame, lsn, 1);
            if (ret == DRIVER_OP_SUCCESS)
                ret = cdio_audio_read_subchannel(ctx->cdio, &subchannel_data);
            crip_stall_wait_end();
            if (ret != DRIVER_OP_SUCCESS) {
                cyanrip_log(ctx, 0, "Unable to read track %i subchannel info!\n", t->number);
            } else if (subchannel_data.track == t->cd_track_number ||
                       subchannel_data.track == cdio_to_bcd8(t->cd_track_number)) {
                t->preemphasis_subcode_read = 1;
                t->preemphasis_in_subcode = subchannel_data.control & 0x01;
            }
        }
        t->preemphasis = t->preemphasis_in_toc || t->preemphasis_in_subcode;

        t->extra_read = 1;
    }
}

/* Terminal progress line state, shared by the audio and data track rippers */
typedef struct CRIPRipProgress {
    char line[4096];
    int line_len;
    int max_line_len;
    int64_t frame_last_read;
    /* The newest frame's state, drawn or not, and when a line was last
     * drawn: 0 before the first */
    const char *action;
    int track_number;
    int done;
    int total;
    uint64_t errors;
    int64_t eta_us;
    int pending;
    int64_t last_drawn;
} CRIPRipProgress;

/* THE LINE IS REDRAWN AT MOST EVERY 250 MS, and always on a read's first and
 * last frame and where an interrupt stopped it, on a terminal and a pipe
 * alike (UX F20; our round 42 lap 1 S25, Platterpus's lap 2 S14, our round
 * 43 lap 1 S5). It was redrawn on every frame read: 300 redraws for a
 * 4-second track on an image, 75 a second from a drive, to a reader that
 * sees a few. The estimate is still taken on every frame. */
#define CRIP_PROGRESS_INTERVAL_US 250000

static void crip_progress_init(CRIPRipProgress *p)
{
    memset(p, 0, sizeof(*p));
    p->frame_last_read = av_gettime_relative();
}

/* --no-progress (F26, our round 44 lap 3 S34): no progress line is drawn,
 * every other line as before. Set once from the settings before any rip. */
static int crip_progress_off;

/* Draws the newest state, over the line last drawn */
static void crip_progress_draw(CRIPRipProgress *p)
{
    if (crip_progress_off) {
        p->pending = 0;
        return;
    }
    if (p->line_len > 0) {
        cyanrip_log(NULL, 0, "\r");
        p->line_len = 0;
    }

    p->line_len += snprintf(p->line, sizeof(p->line),
                            "%s track %i, progress - %0.2f%%",
                            p->action, p->track_number,
                            ((double)p->done/p->total)*100.0f);

    int64_t seconds = p->eta_us;

    int hours = 0;
    while (seconds >= (3600LL * 1000000LL)) {
        seconds -= (3600LL * 1000000LL);
        hours++;
    }

    int minutes = 0;
    while (seconds >= (60LL * 1000000LL)) {
        seconds -= (60LL * 1000000LL);
        minutes++;
    }

    seconds = av_rescale(seconds, 1, 1000000);

    if (seconds == 60) {
        minutes++;
        seconds = 0;
    }

    if (minutes == 60) {
        hours++;
        minutes = 0;
    }

    /* What the estimate covers, in the line: the frames left to read in
     * the whole rip, each read once at the recent rate. It restarts with
     * each -Z pass and counts no re-read, so `ETA` claimed an arrival it
     * does not know (UX F20; our round 43 lap 1 S11, Platterpus's round 42
     * lap 2 S14). */
    if (hours)
        p->line_len += snprintf(p->line + p->line_len, sizeof(p->line) - p->line_len,
                                ", rest of rip read once - %ih %im", hours, minutes);
    else if (minutes)
        p->line_len += snprintf(p->line + p->line_len, sizeof(p->line) - p->line_len,
                                ", rest of rip read once - %im", minutes);
    else
        p->line_len += snprintf(p->line + p->line_len, sizeof(p->line) - p->line_len,
                                ", rest of rip read once - %" PRId64 "s", seconds);

    if (p->errors)
        p->line_len += snprintf(p->line + p->line_len, sizeof(p->line) - p->line_len,
                                ", errors - %" PRIu64, p->errors);

    p->max_line_len = FFMAX(p->line_len, p->max_line_len);
    for (int c = p->line_len; c < p->max_line_len; c++)
        p->line_len += snprintf(p->line + p->line_len, sizeof(p->line) - p->line_len, " ");

    cyanrip_log(NULL, 0, "%s", p->line);

    p->pending = 0;
    p->last_drawn = av_gettime_relative();
}

/* Notes that a track has just read frame "done" out of "total", and redraws
 * the progress line when it is due. ctx->frames_read must already account
 * for the frame. */
static void crip_progress_report(cyanrip_ctx *ctx, CRIPRipProgress *p,
                                 const char *action, int track_number,
                                 int done, int total, uint64_t errors)
{
    int64_t cur_time   = av_gettime_relative();
    int64_t frame_diff = cur_time - p->frame_last_read;
    p->frame_last_read = cur_time;

    int64_t diff = cr_sliding_win(&ctx->eta_ctx, frame_diff, cur_time,
                                  av_make_q(1, 1000000),
                                  1000000LL * 1200LL, 1);

    p->action       = action;
    p->track_number = track_number;
    p->done         = done;
    p->total        = total;
    p->errors       = errors;
    p->eta_us       = (ctx->frames_to_read - ctx->frames_read) * diff;
    p->pending      = 1;

    if (done == 1 || done == total || !p->last_drawn ||
        cur_time - p->last_drawn >= CRIP_PROGRESS_INTERVAL_US)
        crip_progress_draw(p);
}

/* Where an interrupt stopped a read: the frames it read since the line was
 * last drawn, drawn, so the line ends where the read did. */
static void crip_progress_stopped(CRIPRipProgress *p)
{
    if (p->pending)
        crip_progress_draw(p);
}

/* --stop-track-file (round 46 lap 1 S44): whether the file names track
 * `number`. A signal ends the whole run, and through a container it may not
 * reach the reader at all; this ends one track's reads and the rip goes on.
 *
 * Read at most once a second while a track is read, where the frame loop
 * checks for a signal's stop, the first time a second after the track began
 * (crip_stop_clock()), and again whenever `force` is set, at each -Z read
 * boundary; in between, the last answer for this track stands. The
 * numbers are the runs of digits in the file's first 4 KiB, so `12` names
 * track 12 and neither 1 nor 2, and any separator will do. A file that is not
 * there, or cannot be read, names no track: that is how a caller says go on.
 * cyanrip never writes or removes it. */
static int crip_stop_requested(cyanrip_ctx *ctx, int number, int force)
{
    if (!ctx->settings.stop_track_file)
        return 0;

    const int64_t now = av_gettime_relative();
    if (!force && ctx->stop_file_track == number &&
        now - ctx->stop_file_read_us < 1000000)
        return ctx->stop_file_named;

    ctx->stop_file_read_us = now;
    ctx->stop_file_track = number;
    ctx->stop_file_named = 0;

    FILE *f = fopen(ctx->settings.stop_track_file, "r");
    if (!f)
        return 0;
    char buf[4096];
    const size_t n = fread(buf, 1, sizeof(buf), f);
    fclose(f);

    for (size_t i = 0; i < n;) {
        if (buf[i] < '0' || buf[i] > '9') {
            i++;
            continue;
        }
        int64_t v = 0;
        for (; i < n && buf[i] >= '0' && buf[i] <= '9'; i++)
            if (v < 1000)
                v = v * 10 + (buf[i] - '0');
        if (v == number) {
            ctx->stop_file_named = 1;
            break;
        }
    }
    return ctx->stop_file_named;
}

/* A track's reads begin: --stop-track-file's clock starts again, with no
 * track named, so it is first read a second in, or at the first -Z read
 * boundary, whichever comes first */
static void crip_stop_clock(cyanrip_ctx *ctx, int number)
{
    ctx->stop_file_read_us = av_gettime_relative();
    ctx->stop_file_track = number;
    ctx->stop_file_named = 0;
}

static double sample_peak_rel_amp(const uint8_t *data, const int bytes)
{
    const int16_t* samples = (int16_t*)data;
    const int sample_num = bytes / 2;

    int sample_peak = 0;
    for (int i = 0; i < sample_num; ++i) {
        sample_peak = FFMAX(sample_peak, abs(samples[i]));
    }

    /* The greatest sample absolute value is abs(INT16_MIN) = 32768 */
    return (double)sample_peak/32768.0;
}

/* THE -Z SPOOL. Round 30: our lap 5 S23 proposed it, Platterpus's lap 6 S9
 * accepted its disk cost, and our lap 9 S18 lands it.
 *
 * -Z used to encode while it read, from the pass that might be the last, and
 * start again whenever that pass did not converge. Two things followed. The
 * album loudness graph was fed the FIRST encoded pass of each track, since it
 * spans every track and cannot be reset, so when a later pass was kept the
 * album rows and REPLAYGAIN_ALBUM_* described a read that was not on disk.
 * And at the repeat limit the read kept was simply the last one, whichever
 * read the most passes agreed on.
 *
 * Now no pass is encoded while it is read. Each pass's bytes, exactly as they
 * are checksummed, go to an anonymous temporary file, one per distinct
 * checksum: a read whose checksum is already spooled adds a count and keeps
 * no second copy. When the track is decided, ONE spool is encoded, and the
 * album graph sees only that. Converged: the read that converged. At the
 * repeat limit: the read the most reads agreed on, and of those the one read
 * most recently. The checksums are derived again from the spool's bytes and
 * must equal the ones it was filed under, so the log's EAC CRC32 and
 * AccurateRip values are the kept read's.
 *
 * tmpfile() leaves no name on disk, so a run that dies leaves nothing behind.
 * It costs at most one track's audio per distinct checksum while that track
 * is read, and no extra drive time. */
static int crip_spool_write(cyanrip_ctx *ctx, FILE *f, const uint8_t *data, int bytes)
{
    errno = 0;
    if (bytes <= 0 || fwrite(data, 1, bytes, f) == (size_t)bytes)
        return 0;
    int err = AVERROR(errno ? errno : EIO);
    cyanrip_log(ctx, 0, "\nError writing the -Z spool: %s!\n", av_err2str(err));
    return err;
}

/* EVERY DISTINCT READ OF A -Z TRACK, KEPT AFTER THE TRACK IS DECIDED.
 * Round 38: Platterpus's docs/eac-parity.md Part G.5 asks for the audio and
 * the per-second CRCs of every -Z read, not only the kept one, so that one rip
 * yields several reads of a second that reads disagree on, to rebuild it from
 * (their G.4 item 2, accepted only where AccurateRip then verifies the track).
 * The summaries are copied onto the track whatever stopped the reads; the
 * audio is saved only when the track's reads ended normally and
 * --keep-every-read names a folder. A read that cannot be saved is said so in
 * the log and keeps no file; it fails nothing, since the rip itself is whole.
 * The bytes saved are the spool's: the read after offset correction, exactly
 * as its EAC CRC32 was computed, as 16-bit stereo 44.1 kHz WAV. */
static int crip_write_wav(FILE *out, FILE *in)
{
    uint8_t hdr[44] = { 'R', 'I', 'F', 'F', 0, 0, 0, 0, 'W', 'A', 'V', 'E',
                        'f', 'm', 't', ' ', 16, 0, 0, 0, 1, 0, 2, 0,
                        0x44, 0xAC, 0, 0, 0x10, 0xB1, 0x02, 0, 4, 0, 16, 0,
                        'd', 'a', 't', 'a', 0, 0, 0, 0 };
    uint8_t buf[CDIO_CD_FRAMESIZE_RAW * 16];
    size_t n;
    uint64_t data = 0;

    if (fseek(in, 0, SEEK_END) || (data = ftell(in)) > UINT32_MAX - 36 ||
        fseek(in, 0, SEEK_SET))
        return AVERROR(errno ? errno : EIO);
    AV_WL32(hdr + 4, (uint32_t)(data + 36));
    AV_WL32(hdr + 40, (uint32_t)data);
    if (fwrite(hdr, 1, sizeof(hdr), out) != sizeof(hdr))
        return AVERROR(errno ? errno : EIO);
    while ((n = fread(buf, 1, sizeof(buf), in)) > 0)
        if (fwrite(buf, 1, n, out) != n)
            return AVERROR(errno ? errno : EIO);
    return ferror(in) ? AVERROR(EIO) : 0;
}

/* The `Done;` line of a -Z track --stop-track-file ended after one or more
 * whole reads (round 46 lap 1 S44; this wording is our lap 3's). Where the
 * request landed and how many whole reads there were; then the limit lines'
 * clauses, in their order: how many agreed, an agreement AccurateRip
 * overruled; then the read kept, always, since no agreement chose it, with
 * AccurateRip's confidence when it matches; and the last whole read when it
 * is not the one kept. A read the request stopped midway is in none of them:
 * it was not finished, so it has no checksum.
 *
 * Composed in one buffer, as `Ripping errors:` is, so the provider
 * contract's P2a shows every part. Its seven parts, each number at its
 * widest, fill 263 bytes, so 512 never cuts it. */
static void crip_log_stopped_done(cyanrip_ctx *ctx, int during,
                                  uint32_t whole, int agreed,
                                  int overruled, uint32_t overruled_crc,
                                  const crip_spool *ks, int ks_conf,
                                  int last_not_kept, uint32_t last_crc)
{
    char line[512];
    int len;

    if (during)
        len = snprintf(line, sizeof(line), "during read %u, after %u whole read%s",
                       whole + 1, whole, whole == 1 ? "" : "s");
    else
        len = snprintf(line, sizeof(line), "between reads, after %u whole read%s",
                       whole, whole == 1 ? "" : "s");
    len += snprintf(line + len, sizeof(line) - len, "; at most %i read%s agreed",
                    agreed, agreed == 1 ? "" : "s");
    if (overruled)
        len += snprintf(line + len, sizeof(line) - len,
                        "; agreement on %08X overruled by AccurateRip", overruled_crc);
    len += snprintf(line + len, sizeof(line) - len, "; kept %08X, read %i time%s",
                    ks->crc ^ UINT32_MAX, ks->reads, ks->reads == 1 ? "" : "s");
    if (ks_conf >= 1)
        len += snprintf(line + len, sizeof(line) - len,
                        ", which AccurateRip matches at confidence %i", ks_conf);
    if (last_not_kept)
        len += snprintf(line + len, sizeof(line) - len,
                        "; last whole read %08X, not kept", last_crc);
    snprintf(line + len, sizeof(line) - len, ")");

    cyanrip_log(ctx, 0, "\nDone; (stopped on request %s\n", line);
}

static void crip_keep_reads(cyanrip_ctx *ctx, cyanrip_track *t,
                            crip_spool *spools, int nb_spools, int kept,
                            int finished)
{
    if (!nb_spools || !(t->reads = av_calloc(nb_spools, sizeof(*t->reads))))
        return;
    t->nb_reads = nb_spools;
    for (int i = 0; i < nb_spools; i++) {
        crip_read *r = &t->reads[i];
        r->crc = spools[i].crc ^ UINT32_MAX;
        r->count = spools[i].reads;
        r->last_read = spools[i].last_read;
        r->kept = i == kept;
        r->ar_v1 = spools[i].ar_v1;
        r->ar_v2 = spools[i].ar_v2;
        r->block_crcs = spools[i].block_crcs; /* moved, not copied */
        r->nb_block_crcs = spools[i].nb_block_crcs;
        spools[i].block_crcs = NULL;
    }
    if (!finished || !ctx->settings.keep_every_read)
        return;

    /* The folder, made as mkdir -p would, when it is not there */
    char *dir = av_strdup(ctx->settings.keep_every_read);
    for (char *s = dir ? dir + 1 : NULL; s && *s; s++) {
        if (*s != '/')
            continue;
        *s = '\0';
        mkdir(dir, 0755);
        *s = '/';
    }
    if (dir)
        mkdir(dir, 0755);
    av_free(dir);

    /* The folder as given, less any trailing slash: `reads/` printed
     * `reads//01-2FFECF45.wav`, which opens but matches no path a reader
     * compares it with. `/` alone leaves nothing, and the file is `/NN-…` */
    const char *given = ctx->settings.keep_every_read;
    int given_len = strlen(given);
    while (given_len > 0 && given[given_len - 1] == '/')
        given_len--;

    for (int i = 0; i < nb_spools; i++) {
        crip_read *r = &t->reads[i];
        char *path = av_asprintf("%.*s/%02d-%08X.wav", given_len, given,
                                 t->number, r->crc);
        errno = 0;
        FILE *out = path ? fopen(path, "wb") : NULL;
        int err = out ? crip_write_wav(out, spools[i].f) :
                  AVERROR(path && errno ? errno : ENOMEM);
        if (out && fclose(out) && !err)
            err = AVERROR(errno ? errno : EIO);
        if (err < 0) {
            cyanrip_log(ctx, 0, "Error saving read %08X of track %i: %s!\n",
                        r->crc, t->number, av_err2str(err));
            if (path)
                remove(path);
            av_free(path);
            continue;
        }
        r->file = path;
    }
}

/* Reads one raw 2352 byte sector. Data tracks can't go through paranoia,
 * which only knows how to read audio, so go to the device directly. */
static int crip_read_raw_frame(cyanrip_ctx *ctx, uint8_t *data, lsn_t lsn)
{
    int ret = AVERROR_EXTERNAL;

    /* Watched like an audio read: a drive can block on a data sector exactly
     * as it can on an audio one, and nothing calls back while it does. */
    crip_stall_read_begin(crip_reading_track, lsn);

    /* MMC READ CD asking for every field but the subchannel. Sync (12),
     * header (4), subheader (8, mode 2 only), user data and EDC/ECC add up
     * to a full frame no matter which mode the sector turns out to be in. */
    if (ctx->data_read_method != CRIP_DATA_READ_CDIO &&
        mmc_read_cd(ctx->cdio, data, lsn, CDIO_MMC_READ_TYPE_ANY, false, true,
                    0x3, true, true, 0, 0, CDIO_CD_FRAMESIZE_RAW,
                    1) == DRIVER_OP_SUCCESS) {
        ctx->data_read_method = CRIP_DATA_READ_MMC;
        ret = 0;
    }

    /* Disc images and anything else without raw MMC reads. Despite the name
     * the image drivers hand back whole unprocessed sectors here. */
    else if (ctx->data_read_method != CRIP_DATA_READ_MMC &&
             cdio_read_audio_sectors(ctx->cdio, data, lsn, 1) == DRIVER_OP_SUCCESS) {
        ctx->data_read_method = CRIP_DATA_READ_CDIO;
        ret = 0;
    }

    crip_stall_read_end();

    return ret;
}

/* Whether a raw sector's EDC matches its contents, -1 if it has none: mode 0,
 * formless mode 2, or a mode 2 form 2 sector without the optional EDC */
static int data_sector_edc_ok(const AVCRC *edc, const uint8_t *s)
{
    static const uint8_t sync[12] = { 0x00, 0xff, 0xff, 0xff, 0xff, 0xff,
                                      0xff, 0xff, 0xff, 0xff, 0xff, 0x00 };
    if (memcmp(s, sync, sizeof(sync)))
        return 0;

    switch (s[15]) {
    case 1:
        return av_crc(edc, 0, s, 2064) == AV_RL32(&s[2064]);
    case 2:
        /* CD-ROM XA repeats the subheader, formless mode 2 has none */
        if (memcmp(&s[16], &s[20], 4))
            return -1;
        if (!(s[18] & 0x20))
            return av_crc(edc, 0, &s[16], 2056) == AV_RL32(&s[2072]);
        if (!AV_RL32(&s[2348]))
            return -1;
        return av_crc(edc, 0, &s[16], 2332) == AV_RL32(&s[2348]);
    default:
        return -1;
    }
}

/* Copies a data track out sector by sector, as a raw 2352 byte binary,
 * which is what the CUE sheet the rip generates references. */
static int cyanrip_rip_data_track(cyanrip_ctx *ctx, cyanrip_track *t)
{
    int ret = 0;
    int nb_files = 0;
    char *paths[CYANRIP_FORMATS_NB] = { NULL };
    FILE *files[CYANRIP_FORMATS_NB] = { NULL };
    uint8_t *data = NULL;

    /* One file per output format, but nothing stops the naming scheme from
     * pointing several formats at the same file, so write each path once */
    for (int i = 0; i < ctx->settings.outputs_num; i++) {
        char *path = crip_get_path(ctx, CRIP_PATH_DATA, 1,
                                   &crip_fmt_info[ctx->settings.outputs[i]], t);
        if (!path) {
            ret = AVERROR(ENOMEM);
            goto end;
        }

        int duplicate = 0;
        for (int j = 0; j < nb_files; j++)
            duplicate |= !strcmp(paths[j], path);

        if (duplicate) {
            av_free(path);
            continue;
        }

        /* errno cleared first and EIO when the call set none, here and at
         * each write and close below: AVERROR(0) is 0, and a track whose
         * file was never written counted as copied (the check of #68,
         * item 3) */
        if (crip_refuse_at_open(ctx, path)) {
            ret = AVERROR(EEXIST);
            av_free(path);
            goto end;
        }
        cyanrip_note_written(&ctx->files_written, path);
        errno = 0;
        files[nb_files] = fopen(path, "wb");
        if (!files[nb_files]) {
            ret = AVERROR(errno ? errno : EIO);
            cyanrip_log(ctx, 0, "Couldn't open path \"%s\" for writing: %s!\n"
                        "Invalid folder name? Try -D <folder>.\n",
                        path, av_err2str(ret));
            av_free(path);
            goto end;
        }

        paths[nb_files++] = path;
    }

    data = av_malloc(CDIO_CD_FRAMESIZE_RAW);
    if (!data) {
        ret = AVERROR(ENOMEM);
        goto end;
    }

    track_set_creation_time(ctx, t);

    const AVCRC *crc_table = av_crc_get_table(AV_CRC_32_IEEE_LE);
    uint32_t crc = UINT32_MAX;

    /* ECMA-130's EDC, x^32 + x^31 + x^16 + x^15 + x^4 + x^3 + x + 1, LSB first */
    AVCRC edc_table[257];
    av_crc_init(edc_table, 1, 32, 0xD8018001, sizeof(edc_table));

    t->edc_sectors = t->edc_errors = 0;

    /* What the TOC says the track is can be wrong, the sectors can't */
    int nb_mode[3] = { 0 };

    const int start_err = ctx->total_error_count;

    CRIPRipProgress prog;
    crip_progress_init(&prog);

    for (int i = 0; i < t->frames; i++) {
        /* Detect disc removals */
        const int changed = get_media_changed(ctx);
        if (changed > 0) {
            cyanrip_log(ctx, 0, "\nDrive media changed, stopping!\n");
            ctx->exit_class = CRIP_EXIT_IOERR;
            ret = AVERROR(EIO);
            goto end;
        } else if (changed < 0) {
            cyanrip_log(ctx, 0, "\nDrive media change query failed (libcdio error %i): the drive stopped answering, so nothing more is read; stopping!\n", changed);
            ctx->exit_class = CRIP_EXIT_IOERR;
            ret = AVERROR(EIO);
            goto end;
        }

        /* Some drives return damaged sectors without signalling an error,
         * which only the EDC tells apart */
        int err = crip_read_raw_frame(ctx, data, t->start_lsn + i);
        int edc = err ? 0 : data_sector_edc_ok(edc_table, data);
        for (int j = 0; (err || !edc) && (j < ctx->settings.max_retries); j++) {
            err = crip_read_raw_frame(ctx, data, t->start_lsn + i);
            edc = err ? 0 : data_sector_edc_ok(edc_table, data);
        }

        if (err) {
            cyanrip_log(ctx, 0, "\nFrame read failed at LSN %i!\n", t->start_lsn + i);
            memset(data, 0, CDIO_CD_FRAMESIZE_RAW);
            crip_count_error(ctx, CRIP_ERR_FRAME_READ, 1);
        } else {
            if (data[15] == 1 || data[15] == 2)
                nb_mode[data[15]]++;

            if (edc >= 0)
                t->edc_sectors++;
            if (!edc) {
                cyanrip_log(ctx, 0, "\nSector EDC mismatch at LSN %i!\n", t->start_lsn + i);
                t->edc_errors++;
                crip_count_error(ctx, CRIP_ERR_EDC, 1);
            }
        }

        /* Stop now if requested. A cancel is not a ripping error, on a data
         * track as on an audio one since `.29` (our round 38 lap 1 S6 (c),
         * Platterpus's lap 2 S3): a sector that failed still counts where it
         * failed, and `Rip completed:` says the rip was interrupted. */
        if (quit_now) {
            crip_progress_stopped(&prog);
            cyanrip_log(ctx, 0, "\nStopping, ripping incomplete!\n");
            goto end;
        }

        crc = av_crc(crc_table, crc, data, CDIO_CD_FRAMESIZE_RAW);

        for (int j = 0; j < nb_files; j++) {
            errno = 0;
            if (fwrite(data, CDIO_CD_FRAMESIZE_RAW, 1, files[j]) != 1) {
                ret = AVERROR(errno ? errno : EIO);
                cyanrip_log(ctx, 0, "\nError writing to \"%s\": %s!\n",
                            paths[j], av_err2str(ret));
                goto end;
            }
        }

        ctx->frames_read++;

        /* Report progress */
        crip_progress_report(ctx, &prog, "Ripping", t->number, i + 1, t->frames,
                             ctx->total_error_count - start_err);
    }

    if (nb_mode[1] || nb_mode[2])
        t->data_mode = nb_mode[2] > nb_mode[1] ? 2 : 1;

    t->eac_crc = crc ^ UINT32_MAX;
    t->computed_crcs = 1;

    /* Ends the progress line, so not under --no-progress (S34) */
    if (!crip_progress_off)
        cyanrip_log(NULL, 0, "\n");

    if (ctx->total_error_count - start_err)
        cyanrip_log(ctx, 0, "Track %i ripped with errors.\n", t->number);
    else
        cyanrip_log(ctx, 0, "Track %i ripped successfully!\n", t->number);

end:
    for (int i = 0; i < nb_files; i++) {
        errno = 0;
        if (fclose(files[i]) && !ret) {
            ret = AVERROR(errno ? errno : EIO);
            cyanrip_log(ctx, 0, "Error writing to \"%s\": %s!\n",
                        paths[i], av_err2str(ret));
        }
        av_free(paths[i]);
    }

    av_free(data);

    if (ret)
        crip_count_error(ctx, CRIP_ERR_TRACK_UNFINISHED, 1);

    return ret;
}

/* One read for crip_read_pregap_peak(), through the cdda layer with -P 0's
 * salvaging hook set aside, as crip_read_frame_beyond_disc() reads: the hook
 * zeroes a sector it cannot read and reports it read, and here a sector that
 * does not read must say so. The cdda layer's message is drained, not
 * logged: the track block's line gives the sector. 1 if all n were read. */
static int crip_pregap_peak_read(cyanrip_ctx *ctx, const cyanrip_track *t,
                                 uint8_t *buf, lsn_t lsn, long n)
{
    long (*hook)(cdrom_drive_t *, void *, lsn_t, long) = ctx->drive->read_audio;

    if (hook == crip_read_audio_salvaging)
        ctx->drive->read_audio = crip_cdda_read_audio;

    crip_wait_begin_track("the pregap sample peak read", t->number);
    long got = cdio_cddap_read(ctx->drive, buf, lsn, n);
    crip_stall_wait_end();

    ctx->drive->read_audio = hook;

    char *msg = cdio_cddap_errors(ctx->drive);
    if (msg)
        cdio_cddap_free_messages(msg);

    return got == n;
}

/* THE SPAN BEFORE THE FIRST TRACK, MEASURED AND NOT RIPPED, since .36. A disc
 * whose first track starts after LSN 0 holds a span the TOC gives to no
 * track: a hidden track, or silence. A rip that leaves it as the first
 * track's pregap writes it to no file, so that track's block says how loud
 * it is, `Pregap sample peak:` (print_offsets()): our round 36 lap 1 S17
 * proposed it, our round 43 lap 1 S60 put it for .36, and Platterpus's lap 2
 * S11 accepted it.
 *
 * THE SAMPLES THE TRACKS' OWN READ OFFSET GIVES. The track's first sample is
 * the read offset's sample past its start LSN (setup_track_lsn()), so the
 * span is from that sample of LSN 0 to the track's first, and the two meet.
 * Samples the offset reaches before LSN 0 are ones a track writes as
 * silence, and are silence here: not read, or under -O read once, and
 * silence if refused, as crip_read_frame_beyond_disc() leaves them.
 *
 * THROUGH THE CDDA LAYER, NOT PARANOIA. cdio_cddap_read() is what paranoia
 * reads through, so these samples have the byte order the tracks get. Not
 * through paranoia itself, because its counters, the error positions and
 * `Ripping errors:` describe what was ripped, and this span was not. A
 * request that fails is read again a sector at a time, once, and a sector
 * that still does not read makes the line `unknown`, naming it: never
 * silence, never a peak of the sectors that did read.
 *
 * Only for the first track in the rip's list, only when it is audio, and only
 * when it starts after LSN 0 once the pregap actions have run: `-p 1=merge`
 * rips the span into it and `-p 1=track` rips it as a track of its own, each
 * with its own `Sample peak level:`, and a line saying `not ripped` would be
 * false. NEEDS A DRIVE: no disc with such a span has been read here, so this
 * has run on images only. Its row, HW-21, closed on 2026-12-04 as not
 * testable here: no disc in our owner's census starts track 1 after LSN 0. */
static void crip_read_pregap_peak(cyanrip_ctx *ctx, cyanrip_track *t)
{
    t->pregap_peak_state = CRIP_PREGAP_PEAK_NONE;
    if (t != &ctx->tracks[0] || t->track_is_data ||
        t->start_lsn_sig <= ctx->start_lsn)
        return;

    const int64_t fs = CDIO_CD_FRAMESIZE_RAW;
    const int64_t offs = (int64_t)ctx->settings.offset * 4;
    /* Bytes counted from LSN 0's first, the span being [begin, end) */
    const int64_t begin = (int64_t)ctx->start_lsn * fs + offs;
    const int64_t end = (int64_t)t->start_lsn_sig * fs + offs;
    /* The sectors holding it, rounded down, the offset being signed */
    const lsn_t first = (lsn_t)(begin >= 0 ? begin / fs : -((-begin + fs - 1) / fs));
    const lsn_t last = (lsn_t)(end - 1 >= 0 ? (end - 1) / fs : -((-(end - 1) + fs - 1) / fs));
    const long chunk = FFMAX(ctx->drive->nsectors, 1);

    uint8_t *buf = av_malloc(chunk * fs);
    if (!buf) {
        av_strlcpy(t->pregap_peak_reason, "out of memory",
                   sizeof(t->pregap_peak_reason));
        t->pregap_peak_state = CRIP_PREGAP_PEAK_UNKNOWN;
        return;
    }

    double peak = 0.0;
    for (lsn_t lsn = first; lsn <= last;) {
        /* A rip stopped here prints no track block to carry the line */
        if (quit_now)
            goto end;

        const uint8_t *data = buf;
        long n = 1;
        if (lsn < ctx->start_lsn || lsn > ctx->audio_end_lsn) {
            if (!ctx->settings.overread_leadinout ||
                !crip_pregap_peak_read(ctx, t, buf, lsn, 1))
                data = silent_frame;
        } else {
            n = FFMIN(chunk, (long)FFMIN(last, ctx->audio_end_lsn) - lsn + 1);
            if (!crip_pregap_peak_read(ctx, t, buf, lsn, n)) {
                for (long i = 0; i < n; i++) {
                    if (crip_pregap_peak_read(ctx, t, buf + i * fs, lsn + i, 1))
                        continue;
                    snprintf(t->pregap_peak_reason, sizeof(t->pregap_peak_reason),
                             "the read of LSN %li failed", (long)(lsn + i));
                    t->pregap_peak_state = CRIP_PREGAP_PEAK_UNKNOWN;
                    goto end;
                }
            }
        }

        for (long i = 0; i < n; i++) {
            const int64_t at = (int64_t)(lsn + i) * fs;
            const int64_t lo = FFMAX(begin, at), hi = FFMIN(end, at + fs);
            if (hi > lo)
                peak = FFMAX(peak, sample_peak_rel_amp(data + i * fs + (lo - at),
                                                       (int)(hi - lo)));
        }
        lsn += n;
    }

    t->pregap_peak_rel_amp = peak;
    t->pregap_peak_state = CRIP_PREGAP_PEAK_READ;

end:
    av_free(buf);
}

static int cyanrip_rip_track(cyanrip_ctx *ctx, cyanrip_track *t)
{
    int ret = 0;
    CRIPRipProgress prog;

    if (t->track_is_data) {
        if (ctx->settings.disable_data_tracks) {
            cyanrip_log(ctx, 0, "Track %i is data, skipping:\n", t->number);
        } else {
            cyanrip_log(ctx, 0, "Track %i is data:\n", t->number);
            /* Named while its sectors are read, as an audio track is, so an
             * interrupt here says `mid-read` and the stall heartbeat names
             * the track. A failed copy leaves it set, as a failed audio read
             * does: the read did not finish. */
            ctx->track_read_incomplete = t->number;
            crip_reading_track = t->number;
            ret = cyanrip_rip_data_track(ctx, t);
            if (ret < 0 || quit_now)
                return ret;
            t->data_ripped = 1;
            ctx->tracks_completed++;
            ctx->track_read_incomplete = 0;
        }

        cyanrip_log_track_end(ctx, t);
        cyanrip_cue_track(ctx, t);
        return 0;
    }

    /* The span before the first track, once, before its clock starts: it is
     * not this track's read, so it is not in its Elapsed: or its counters */
    crip_read_pregap_peak(ctx, t);

    /* Set creation time at the start of ripping */
    track_set_creation_time(ctx, t);

    uint32_t start_frames_read;
    uint32_t *last_checksums = NULL;
    uint32_t nb_last_checksums = 0;
    uint32_t total_repeats = 0;
    int calc_global_peak = !ctx->settings.ripping_retries;
    crip_spool *spools = NULL;
    int nb_spools = 0, kept = -1;
    FILE *pass_spool = NULL;
    /* --reread-until-accuraterip overruled an agreement, and the first one
     * it overruled, as printed */
    int overruled = 0;
    uint32_t overruled_crc = 0;
    /* --stop-track-file (round 46 lap 1 S44): where a request ended this
     * track's reads, CRIP_STOPPED_*; the newest whole read's spool, and its
     * paranoia counters, which stand for the track when a read after it is
     * stopped midway, since that one was never finished */
    int stopped = CRIP_STOPPED_NO;
    int last_filed = -1;
    uint64_t whole_paranoia[PARANOIA_CB_FINISHED + 1] = { 0 };
    t->secure_rip_state = CYANRIP_SECURE_RIP_NA;
    t->secure_rip_overruled = 0;
    t->stopped_on_request = CRIP_STOPPED_NO;
    t->stopped_read = 0;
    t->stopped_read_us = 0;
    t->stopped_read_began = 0;
    int64_t track_start_time = av_gettime_relative();

    /* Named from here until this track FINISHES, and cleared beside
     * audio_ripped and tracks_completed because those three say one thing.
     *
     * It was first cleared at `finalize_ripping:`, on the reasoning that the
     * read loop had ended there. That is wrong and the test said so
     * immediately: three `goto finalize_ripping` sites reach it, and the first
     * of them is `if (quit_now)`. So an interrupted rip cleared the field on
     * its way out and the summary then reported `between tracks` for a signal
     * that landed mid-read -- the exact wrong claim the line exists to
     * prevent. Every other path out of the read loop leaves it set, which is
     * correct: the read did not finish. */
    ctx->track_read_incomplete = t->number;
    crip_stop_clock(ctx, t->number);

    /* Every read of this track, taken once, before the label a -Z re-read
     * returns to: paranoia_all_reads, error_positions and failed_reads cover
     * them all. */
    uint64_t start_paranoia_all[PARANOIA_CB_FINISHED + 1];
    memcpy(start_paranoia_all, paranoia_status, sizeof(start_paranoia_all));
    crip_error_pos_free(t);
    crip_failed_reads_free(t);
    crip_positions_track = t;
    int crip_pass = 0;

repeat_ripping:;
    /* When this read began, for `Kept read began:`: a -Z track's kept read
     * can be any pass, and Elapsed: says how long, never when (our round 36
     * lap 4 S13, Platterpus's lap 3 S6). */
    const time_t pass_began = time(NULL);
    /* And how long it took, for a -Z track's `Extraction speed:`: the
     * track's clock runs over every pass and the encode, so its speed was
     * a rate the drive never read at (our round 36 lap 8 S27, accepted by
     * Platterpus's lap 9 S18). From here to the end of the frame loop. */
    const int64_t pass_start_us = av_gettime_relative();
    const int frames_before_disc_start = t->frames_before_disc_start;
    const int frames = t->frames;
    const int frames_after_disc_end = t->frames_after_disc_end;
    const ptrdiff_t offs = t->partial_frame_byte_offs;
    start_frames_read = ctx->frames_read;

    if (crip_pass) /* this read is to say by itself what the disc gives */
        memset(crip_given, 0, sizeof(crip_given));
    crip_seek(ctx, t->start_lsn, crip_pass++);
    crip_filled_in = (CRIPFilledIn){ 0 };
    crip_read_counted = 0;

    int start_err = ctx->total_error_count;

    /* Snapshot the paranoia counters so this track's share can be recovered as
     * a delta. They are process-global because libcdio-paranoia's callback
     * carries no context pointer to hang them off. */
    uint64_t start_paranoia[PARANOIA_CB_FINISHED + 1];
    memcpy(start_paranoia, paranoia_status, sizeof(start_paranoia));
    const int start_overread = ctx->overread_frames;
    const int start_overread_refused = ctx->overread_refused;

    crip_reading_track = t->number;

    /* Checksum */
    cyanrip_checksum_ctx checksum_ctx;
    crip_init_checksum_ctx(ctx, &checksum_ctx, t);

    if (ctx->settings.ripping_retries) {
        errno = 0;
        pass_spool = tmpfile();
        if (!pass_spool) {
            ret = AVERROR(errno ? errno : EIO);
            cyanrip_log(ctx, 0, "Error creating the -Z spool: %s!\n", av_err2str(ret));
            goto fail;
        }
    }

    /* AcoustID fingerprints the read that is KEPT. Without -Z that is this
     * one, as it is read. Under -Z it is the kept spool, at spool_encode:
     * the kept read need not be the last, and upstream, which fingerprints
     * every pass, has no spool to keep an earlier one. */
    if (!ctx->settings.ripping_retries) {
        ret = crip_init_fingerprint(ctx);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error initializing fingerprinting: %s\n", av_err2str(ret));
            goto fail;
        }
    }

    /* Reset sample peak for this attempt - a bad sample from a discarded
     * (non-matching) repeat ripping pass must not stick around forever. */
    t->sample_peak_rel_amp = 0.0;

    /* Fill with silence to maintain track length */
    for (int i = 0; i < frames_before_disc_start; i++) {
        int bytes = CDIO_CD_FRAMESIZE_RAW;
        const uint8_t *data = silent_frame;

        if (!i && offs) {
            data += CDIO_CD_FRAMESIZE_RAW + offs;
            bytes = -offs;
        }

        crip_process_checksums(&checksum_ctx, data, bytes);
        if (!ctx->settings.ripping_retries)
            crip_process_fingerprint(ctx, data, bytes);

        if (!ctx->settings.ripping_retries) {
            ret = cyanrip_send_pcm_to_encoders(ctx, t->enc_ctx, ctx->settings.outputs_num,
                                               t->dec_ctx, data, bytes, calc_global_peak);
            if (ret) {
                cyanrip_log(ctx, 0, "Error in decoding/sending frame: %s\n", av_err2str(ret));
                goto fail;
            }
        } else if ((ret = crip_spool_write(ctx, pass_spool, data, bytes)) < 0) {
            goto fail;
        }
    }

    crip_progress_init(&prog);

    /* Read the actual CD data */
    for (int i = 0; i < frames; i++) {
        /* Detect disc removals. Each stop returns EIO, which the caller's
         * `Error ripping:` line prints: until `.29` it was EINVAL, and a
         * drive lost mid-rip read `Error ripping: Invalid argument`, a bad
         * argument nobody passed (Platterpus's round 38 lap 2 S12, on the
         * run of 2026-11-03 from 23:05Z). The data-track loop's stops are
         * the same. */
        const int changed = get_media_changed(ctx);
        if (changed > 0) {
            cyanrip_log(ctx, 0, "\nDrive media changed, stopping!\n");
            ctx->exit_class = CRIP_EXIT_IOERR;
            ret = AVERROR(EIO);
            goto fail;
        } else if (changed < 0) {
            cyanrip_log(ctx, 0, "\nDrive media change query failed (libcdio error %i): the drive stopped answering, so nothing more is read; stopping!\n", changed);
            ctx->exit_class = CRIP_EXIT_IOERR;
            ret = AVERROR(EIO);
            goto fail;
        }

        /* Flush paranoia cache if overreading into lead-out - no idea why */
        if ((t->start_lsn + i) > ctx->audio_end_lsn)
            crip_seek(ctx, t->start_lsn + i, 0);

        int bytes = CDIO_CD_FRAMESIZE_RAW;
        const uint8_t *data = cyanrip_read_frame(ctx, t->start_lsn + i);

        /* The drive answered this frame's read with no disc present: stop as
         * the check above does, without asking for another
         * (crip_read_audio_recording(); US-83) */
        if (crip_no_disc >= 0) {
            cyanrip_log(ctx, 0, "\nDrive answered a read with no disc present (sense key 2h, ASC 3Ah, ASCQ %02Xh%s), stopping!\n",
                        crip_no_disc, crip_no_disc_tray(crip_no_disc));
            ctx->exit_class = CRIP_EXIT_IOERR;
            ret = AVERROR(EIO);
            goto fail;
        }

        /* Account for partial frames caused by the offset */
        if (offs > 0) {
            if (!i) {
                data  += offs;
                bytes -= offs;
            } else if ((i == (frames - 1)) && !frames_after_disc_end) {
                bytes = offs;
            }
        } else if (offs < 0) {
            if (!i && !frames_before_disc_start) {
                data += CDIO_CD_FRAMESIZE_RAW + offs;
                bytes = -offs;
            } else if (i == (frames - 1)) {
                bytes += offs;
            }
        }

        /* Stop now if requested. The line saying so is printed at `fail:`,
         * which every signal exit from this read reaches. */
        if (quit_now) {
            crip_progress_stopped(&prog);
            break;
        }

        /* --stop-track-file, read here at most once a second, so a single
         * read of hours can be stopped too (round 46 lap 1 S44). After a
         * whole -Z read the track keeps one; before any, it is not ripped. */
        if (crip_frame_stopped || crip_stop_requested(ctx, t->number, 0)) {
            crip_progress_stopped(&prog);
            stopped = nb_spools ? CRIP_STOPPED_DURING_READ
                                : CRIP_STOPPED_NO_WHOLE_READ;
            break;
        }

        /* Update checksums */
        crip_process_checksums(&checksum_ctx, data, bytes);
        if (!ctx->settings.ripping_retries)
            crip_process_fingerprint(ctx, data, bytes);

         /* Update sample peak */
        t->sample_peak_rel_amp = FFMAX(sample_peak_rel_amp(data, bytes), t->sample_peak_rel_amp);

        /* Decode and encode, or under -Z keep the bytes for later */
        if (!ctx->settings.ripping_retries) {
            ret = cyanrip_send_pcm_to_encoders(ctx, t->enc_ctx, ctx->settings.outputs_num,
                                               t->dec_ctx, data, bytes, calc_global_peak);
            if (ret < 0) {
                cyanrip_log(ctx, 0, "\nError in decoding/sending frame: %s\n", av_err2str(ret));
                goto fail;
            }
        } else if ((ret = crip_spool_write(ctx, pass_spool, data, bytes)) < 0) {
            goto fail;
        }

        ctx->frames_read++;

        /* Report progress. The error count is this read's share of what
         * `Ripping errors:` counts, skips included from round 30, so the live
         * figure and the disc's agree in kind. */
        crip_progress_report(ctx, &prog,
                             !ctx->settings.ripping_retries ? "Ripping and encoding" : "Ripping",
                             t->number, i + 1, frames,
                             (uint64_t)(ctx->total_error_count - start_err) +
                             paranoia_status[PARANOIA_CB_SKIP] -
                             start_paranoia[PARANOIA_CB_SKIP]);
    }

    /* A read --stop-track-file stopped midway is not finished, so nothing
     * below, which describes a finished read, is taken from it: not its
     * frames outside the disc, its checksums or its spool. Its number, how
     * long it ran and when it began are kept for the record. */
    if (stopped) {
        t->stopped_read = total_repeats + 1;
        t->stopped_read_us = av_gettime_relative() - pass_start_us;
        t->stopped_read_began = pass_began;
        if (stopped == CRIP_STOPPED_DURING_READ) {
            fclose(pass_spool);
            pass_spool = NULL;
            ctx->frames_read = start_frames_read + frames;
            goto stop_requested;
        }
        goto finalize_ripping;
    }

    /* This read's frames outside the disc, the last read's under -Z, as the
     * per-track paranoia counters are, since each read reads them again. */
    t->overread_frames = ctx->overread_frames - start_overread;
    t->overread_refused = ctx->overread_refused - start_overread_refused;

    /* Fill with silence to maintain track length */
    for (int i = 0; i < frames_after_disc_end; i++) {
        int bytes = CDIO_CD_FRAMESIZE_RAW;
        const uint8_t *data = silent_frame;

        if ((i == (frames_after_disc_end - 1)) && offs)
            bytes = offs;

        crip_process_checksums(&checksum_ctx, data, bytes);
        if (!ctx->settings.ripping_retries)
            crip_process_fingerprint(ctx, data, bytes);

        if (!ctx->settings.ripping_retries) {
            ret = cyanrip_send_pcm_to_encoders(ctx, t->enc_ctx, ctx->settings.outputs_num,
                                               t->dec_ctx, data, bytes, calc_global_peak);
            if (ret < 0) {
                cyanrip_log(ctx, 0, "Error in decoding/sending frame: %s\n", av_err2str(ret));
                goto fail;
            }
        } else if ((ret = crip_spool_write(ctx, pass_spool, data, bytes)) < 0) {
            goto fail;
        }
    }

    calc_global_peak = 0;
    const int64_t pass_us = av_gettime_relative() - pass_start_us;

    crip_finalize_checksums(&checksum_ctx, t);
    if (!ctx->settings.ripping_retries) {
        crip_finalize_fingerprint(ctx, t);
        t->kept_read_began = pass_began;
        t->filled_in = crip_filled_in;
    }

    if (ctx->settings.ripping_retries) {
        /* Stop repeating when we have been told to stop. Without this the
         * quit_now break above ends the READ, the partial pass then fails to
         * match, and the loop goes round again -- for as many passes as -r
         * allows, each one tearing down and rebuilding the encoders in what
         * was then cyanrip_reset_encoding(), each one breaking out of the read
         * immediately. A cancelled `-Z 200 -r 200` therefore did 200 encoder
         * resets before it would exit, which is felt as "the ripper ignored
         * the kill" and is what a supervisor's timeout gives up waiting for
         * (Platterpus 2026-08-21, and the same shape as their -x report: a
         * flag that keeps working after the operator has stopped asking).
         *
         * It also stops the log making a false claim. Reaching the repeat
         * limit this way reported `did NOT converge after N reads (repeat
         * limit hit)`, which blames the disc for a decision the operator
         * made. */
        if (quit_now)
            goto finalize_ripping;

        /* File this read's bytes under its checksum: a checksum already
         * spooled gains a read and keeps its one copy. */
        int filed = -1;
        for (int i = 0; i < nb_spools; i++)
            if (spools[i].crc == checksum_ctx.eac_crc)
                filed = i;
        if (filed >= 0) {
            spools[filed].reads++;
            spools[filed].last_read = total_repeats + 1;
            spools[filed].began = pass_began;
            spools[filed].filled_in = crip_filled_in.frames;
            spools[filed].not_filled = crip_filled_in.not_filled;
            spools[filed].read_us = pass_us;
            fclose(pass_spool);
        } else {
            crip_spool *grown = av_realloc_array(spools, nb_spools + 1, sizeof(*spools));
            if (!grown) {
                ret = AVERROR(ENOMEM);
                goto end;
            }
            spools = grown;
            /* t's AccurateRip checksums are this read's: they were finalised
             * from it above. A track AccurateRip has no entry for answers 0,
             * which is no match. */
            int ar_conf = 0;
            if (ctx->settings.prefer_ar_match || ctx->settings.reread_until_ar)
                ar_conf = FFMAX(crip_find_ar(t, t->acurip_checksum_v1, 0),
                                crip_find_ar(t, t->acurip_checksum_v2, 0));
            spools[nb_spools] = (crip_spool){ .crc = checksum_ctx.eac_crc,
                                              .reads = 1,
                                              .last_read = total_repeats + 1,
                                              .began = pass_began,
                                              .read_us = pass_us,
                                              .ar_conf = ar_conf,
                                              .filled_in = crip_filled_in.frames,
                                              .not_filled = crip_filled_in.not_filled,
                                              .f = pass_spool,
                                              .ar_v1 = t->acurip_checksum_v1,
                                              .ar_v2 = t->acurip_checksum_v2 };
            /* This read's per-second CRCs, which the next pass's checksums
             * overwrite on the track: kept for the `Other read:` lines and
             * the record's reads. Without memory for them the read is still
             * filed, with none. */
            if (!t->block_crcs_failed && t->nb_block_crcs) {
                spools[nb_spools].block_crcs = av_memdup(t->block_crcs,
                                                         t->nb_block_crcs * sizeof(*t->block_crcs));
                if (spools[nb_spools].block_crcs)
                    spools[nb_spools].nb_block_crcs = t->nb_block_crcs;
            }
            filed = nb_spools++;
        }
        pass_spool = NULL;
        last_filed = filed;
        /* This read's own time, for the record's reads (round 46 lap 1 S45):
         * a filed read keeps only its newest read's. Without memory for one,
         * none is kept, and the record says so rather than leave reads out. */
        if (t->nb_read_times >= 0) {
            crip_read_time *rt = av_realloc_array(t->read_times,
                                                  t->nb_read_times + 1,
                                                  sizeof(*rt));
            if (rt) {
                t->read_times = rt;
                rt[t->nb_read_times++] = (crip_read_time){
                    .read = total_repeats + 1,
                    .crc = checksum_ctx.eac_crc ^ UINT32_MAX,
                    .us = pass_us, .began = pass_began };
            } else {
                av_freep(&t->read_times);
                t->nb_read_times = -1;
            }
        }
        for (int i = 0; i <= PARANOIA_CB_FINISHED; i++)
            whole_paranoia[i] = paranoia_status[i] - start_paranoia[i];

        int matches = 0;
        for (int i = 0; i < nb_last_checksums; i++)
            matches += last_checksums[i] == checksum_ctx.eac_crc;

        /* The checksum these lines print is the EAC CRC32 the track block
         * prints for the same read. checksum_ctx.eac_crc is the running CRC
         * before its final XOR (crip_finalize_checksums(), checksums.h), and
         * printing it raw gave the complement: A62CAD22 here beside
         * "EAC CRC32: 59D352DD" for one read, found by Platterpus in round 28
         * lap 9 S9. Comparisons above keep the raw value, which is equal
         * whenever the finalised one is. Announced in round 29 lap 1. */
        const uint32_t shown_crc = checksum_ctx.eac_crc ^ UINT32_MAX;

        total_repeats++;
        /* --reread-time-limit, checked here, between whole-track reads: a
         * read in progress is never stopped, so the first read always runs
         * and one read can run past the limit. Measured from the first read's
         * start, so it is the time the track's reads have taken (our round 36
         * lap 10 S11, accepted by Platterpus's lap 11 S6). */
        const int time_up = ctx->settings.reread_time_limit &&
                            av_gettime_relative() - track_start_time >=
                            ctx->settings.reread_time_limit * INT64_C(1000000);
        /* --reread-until-accuraterip CONF (our round 38 lap 16 S13, accepted
         * by Platterpus's lap 17 S8): an agreement on a read AccurateRip does
         * not match, on a track it holds at confidence CONF or more, does not
         * end the track. The Repeating line below still prints the agreement
         * it reached, and the Done; line that ends the track names it. */
        const int ar_max = t->ar_db_status == CYANRIP_ACCUDB_FOUND ?
                           t->ar_db_max_confidence : 0;
        if (matches >= ctx->settings.ripping_retries &&
            crip_agreement_overruled(ctx->settings.reread_until_ar, ar_max,
                                     spools[filed].ar_conf)) {
            if (!overruled)
                overruled_crc = shown_crc;
            overruled = 1;
        } else if (matches >= ctx->settings.ripping_retries) {
            /* The state and the kept read are settled BEFORE the line, so the
             * goto stays beside it: tools/gen-provider-contract.py credits a
             * log call with the jump that follows it within 320 characters,
             * and with the assignments between them the limit's line below
             * fell out of P5a (contract_fatal_inventory caught it). */
            t->secure_rip_state = CYANRIP_SECURE_RIP_CONVERGED;
            kept = filed;
            cyanrip_log(ctx, 0, "\nDone; (%i out of %i matches for current checksum %08X)\n",
                        matches, ctx->settings.ripping_retries, shown_crc);
            goto spool_encode;
        }
        /* Once overruled, the track ends at a read AccurateRip matches at
         * CONF or more, this one or an earlier one, which is kept. */
        const int verified = overruled ?
                             crip_spool_ar_verified(spools, nb_spools,
                                                    ctx->settings.reread_until_ar) : -1;
        if (verified >= 0) {
            const crip_spool *vs = &spools[verified];
            t->secure_rip_state = CYANRIP_SECURE_RIP_AR_MATCHED;
            t->secure_rip_overruled = overruled_crc;
            kept = verified;
            cyanrip_log(ctx, 0, "\nDone; (read %i matches AccurateRip at confidence %i; agreement on %08X overruled by AccurateRip; kept %08X, read %i time%s)\n",
                        vs->last_read, vs->ar_conf, overruled_crc,
                        vs->crc ^ UINT32_MAX, vs->reads, vs->reads == 1 ? "" : "s");
            goto spool_encode;
        }
        /* --stop-track-file, read again at every read boundary, where the
         * time limit is checked (round 46 lap 1 S44). An agreement above
         * ends the track first; so does a limit reached with this read,
         * which would have ended it whatever the file said. */
        if (total_repeats < ctx->settings.max_retries && !time_up &&
            crip_stop_requested(ctx, t->number, 1)) {
            stopped = CRIP_STOPPED_BETWEEN_READS;
            goto stop_requested;
        }
        if (total_repeats >= ctx->settings.max_retries || time_up) {
            /* The largest number of reads that agree on one checksum, this
             * read included, which is at least 1. The line said "no matches
             * found" whatever that number was, so it was false of a track
             * whose earlier reads agreed: the round-28 Full run's track 5
             * printed "1 out of 2 matches" and then "no matches found".
             * Found in round 29 lap 1 (S37); this wording is S38's, and
             * Platterpus's 0.6.63 reads it beside the old one. */
            int agreed = 0;
            for (uint32_t i = 0; i <= nb_last_checksums; i++) {
                const uint32_t ci = i < nb_last_checksums ? last_checksums[i]
                                                          : checksum_ctx.eac_crc;
                int n = 0;
                for (uint32_t j = 0; j <= nb_last_checksums; j++)
                    n += (j < nb_last_checksums ? last_checksums[j]
                                                : checksum_ctx.eac_crc) == ci;
                agreed = FFMAX(agreed, n);
            }
            /* The repeat limit is named when both are reached at once: it is
             * the one the read count alone decides. */
            const int by_time = total_repeats < ctx->settings.max_retries;
            t->secure_rip_state = by_time ? CYANRIP_SECURE_RIP_TIME_LIMIT
                                          : CYANRIP_SECURE_RIP_LIMIT_HIT;
            /* After an overrule, --prefer-accuraterip-match's keep rule
             * applies whether or not it was given (our lap 16 S13). */
            const int use_ar = ctx->settings.prefer_ar_match || overruled;
            kept = crip_spool_kept_at_limit(spools, nb_spools, use_ar);
            /* --prefer-accuraterip-match kept a read AccurateRip matches: the
             * line names it, how many reads gave it and the confidence, in
             * our round 36 lap 4 S11's form, which Platterpus's lap 3 S4
             * accepted and their parser reads. The last read's clause is
             * appended as below when the kept read is not the last. */
            const crip_spool *ks = &spools[kept];
            const int ks_conf = use_ar ? ks->ar_conf : 0;
            /* After an overrule, each of the lines below with one clause more,
             * `agreement on %08X overruled by AccurateRip`, after `agreed`, so
             * before the kept clause where there is one (our lap 16 S13). */
            if (overruled && by_time && ks_conf >= 1 && kept != filed) {
                cyanrip_log(ctx, 0, "\nDone; (time limit of %i s reached after %u read%s; at most %i read%s agreed; agreement on %08X overruled by AccurateRip; kept %08X, read %i time%s, which AccurateRip matches at confidence %i; last read %08X, not kept)\n",
                            ctx->settings.reread_time_limit,
                            total_repeats, total_repeats == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", overruled_crc,
                            ks->crc ^ UINT32_MAX, ks->reads,
                            ks->reads == 1 ? "" : "s", ks->ar_conf, shown_crc);
                goto spool_encode;
            }
            if (overruled && by_time && ks_conf >= 1) {
                cyanrip_log(ctx, 0, "\nDone; (time limit of %i s reached after %u read%s; at most %i read%s agreed; agreement on %08X overruled by AccurateRip; kept %08X, read %i time%s, which AccurateRip matches at confidence %i)\n",
                            ctx->settings.reread_time_limit,
                            total_repeats, total_repeats == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", overruled_crc,
                            ks->crc ^ UINT32_MAX, ks->reads,
                            ks->reads == 1 ? "" : "s", ks->ar_conf);
                goto spool_encode;
            }
            if (overruled && by_time && kept != filed) {
                cyanrip_log(ctx, 0, "\nDone; (time limit of %i s reached after %u read%s; at most %i read%s agreed; agreement on %08X overruled by AccurateRip; last read %08X, not kept)\n",
                            ctx->settings.reread_time_limit,
                            total_repeats, total_repeats == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", overruled_crc,
                            shown_crc);
                goto spool_encode;
            }
            if (overruled && by_time) {
                cyanrip_log(ctx, 0, "\nDone; (time limit of %i s reached after %u read%s; at most %i read%s agreed; agreement on %08X overruled by AccurateRip)\n",
                            ctx->settings.reread_time_limit,
                            total_repeats, total_repeats == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", overruled_crc);
                goto spool_encode;
            }
            if (overruled && ks_conf >= 1 && kept != filed) {
                cyanrip_log(ctx, 0, "\nDone; (repeat limit of %i read%s reached; at most %i read%s agreed; agreement on %08X overruled by AccurateRip; kept %08X, read %i time%s, which AccurateRip matches at confidence %i; last read %08X, not kept)\n",
                            ctx->settings.max_retries,
                            ctx->settings.max_retries == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", overruled_crc,
                            ks->crc ^ UINT32_MAX, ks->reads,
                            ks->reads == 1 ? "" : "s", ks->ar_conf, shown_crc);
                goto spool_encode;
            }
            if (overruled && ks_conf >= 1) {
                cyanrip_log(ctx, 0, "\nDone; (repeat limit of %i read%s reached; at most %i read%s agreed; agreement on %08X overruled by AccurateRip; kept %08X, read %i time%s, which AccurateRip matches at confidence %i)\n",
                            ctx->settings.max_retries,
                            ctx->settings.max_retries == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", overruled_crc,
                            ks->crc ^ UINT32_MAX, ks->reads,
                            ks->reads == 1 ? "" : "s", ks->ar_conf);
                goto spool_encode;
            }
            if (overruled && kept != filed) {
                cyanrip_log(ctx, 0, "\nDone; (repeat limit of %i read%s reached; at most %i read%s agreed; agreement on %08X overruled by AccurateRip; last read %08X, not kept)\n",
                            ctx->settings.max_retries,
                            ctx->settings.max_retries == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", overruled_crc,
                            shown_crc);
                goto spool_encode;
            }
            if (overruled) {
                cyanrip_log(ctx, 0, "\nDone; (repeat limit of %i read%s reached; at most %i read%s agreed; agreement on %08X overruled by AccurateRip)\n",
                            ctx->settings.max_retries,
                            ctx->settings.max_retries == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", overruled_crc);
                goto spool_encode;
            }
            /* The time limit keeps the read the repeat limit would, and its
             * line takes the repeat limit's two clauses as they are, with
             * its own words for what stopped the loop, so the log names the
             * caller's limit and does not blame the disc. */
            if (by_time && ks_conf >= 1 && kept != filed) {
                cyanrip_log(ctx, 0, "\nDone; (time limit of %i s reached after %u read%s; at most %i read%s agreed; kept %08X, read %i time%s, which AccurateRip matches at confidence %i; last read %08X, not kept)\n",
                            ctx->settings.reread_time_limit,
                            total_repeats, total_repeats == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s",
                            ks->crc ^ UINT32_MAX, ks->reads,
                            ks->reads == 1 ? "" : "s", ks->ar_conf, shown_crc);
                goto spool_encode;
            }
            if (by_time && ks_conf >= 1) {
                cyanrip_log(ctx, 0, "\nDone; (time limit of %i s reached after %u read%s; at most %i read%s agreed; kept %08X, read %i time%s, which AccurateRip matches at confidence %i)\n",
                            ctx->settings.reread_time_limit,
                            total_repeats, total_repeats == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s",
                            ks->crc ^ UINT32_MAX, ks->reads,
                            ks->reads == 1 ? "" : "s", ks->ar_conf);
                goto spool_encode;
            }
            if (by_time && kept != filed) {
                cyanrip_log(ctx, 0, "\nDone; (time limit of %i s reached after %u read%s; at most %i read%s agreed; last read %08X, not kept)\n",
                            ctx->settings.reread_time_limit,
                            total_repeats, total_repeats == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", shown_crc);
                goto spool_encode;
            }
            if (by_time) {
                cyanrip_log(ctx, 0, "\nDone; (time limit of %i s reached after %u read%s; at most %i read%s agreed)\n",
                            ctx->settings.reread_time_limit,
                            total_repeats, total_repeats == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s");
                goto spool_encode;
            }
            if (ks_conf >= 1 && kept != filed) {
                cyanrip_log(ctx, 0, "\nDone; (repeat limit of %i read%s reached; at most %i read%s agreed; kept %08X, read %i time%s, which AccurateRip matches at confidence %i; last read %08X, not kept)\n",
                            ctx->settings.max_retries,
                            ctx->settings.max_retries == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s",
                            ks->crc ^ UINT32_MAX, ks->reads,
                            ks->reads == 1 ? "" : "s", ks->ar_conf, shown_crc);
                goto spool_encode;
            }
            if (ks_conf >= 1) {
                cyanrip_log(ctx, 0, "\nDone; (repeat limit of %i read%s reached; at most %i read%s agreed; kept %08X, read %i time%s, which AccurateRip matches at confidence %i)\n",
                            ctx->settings.max_retries,
                            ctx->settings.max_retries == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s",
                            ks->crc ^ UINT32_MAX, ks->reads,
                            ks->reads == 1 ? "" : "s", ks->ar_conf);
                goto spool_encode;
            }
            /* Every read but the last prints its checksum on a `Repeating`
             * line, and the track block prints the kept read's. Since the
             * spool, the kept read can be an earlier one, and then the last
             * read was in no line at all: A, A, B, B, C keeps B and C was
             * lost. Found in round 30 lap 15 (S9); this wording is round 31
             * lap 1 S26's, which Platterpus's lap 2 S14 accepted and their
             * 0.7.101 reads. */
            if (kept != filed) {
                cyanrip_log(ctx, 0, "\nDone; (repeat limit of %i read%s reached; at most %i read%s agreed; last read %08X, not kept)\n",
                            ctx->settings.max_retries,
                            ctx->settings.max_retries == 1 ? "" : "s",
                            agreed, agreed == 1 ? "" : "s", shown_crc);
                goto spool_encode;
            }
            cyanrip_log(ctx, 0, "\nDone; (repeat limit of %i read%s reached; at most %i read%s agreed)\n",
                        ctx->settings.max_retries,
                        ctx->settings.max_retries == 1 ? "" : "s",
                        agreed, agreed == 1 ? "" : "s");
            goto spool_encode;
        }

        cyanrip_log(ctx, 0, "\nRepeating ripping (%i out of %i matches for current checksum %08X)\n",
                    matches, ctx->settings.ripping_retries, shown_crc);

        /* A temporary, so a failed realloc keeps the list to free at the end */
        uint32_t *grown = av_realloc(last_checksums,
                                     (nb_last_checksums + 1)*sizeof(*last_checksums));
        if (!grown) {
            ret = AVERROR(ENOMEM);
            goto end;
        }
        last_checksums = grown;

        last_checksums[nb_last_checksums] = checksum_ctx.eac_crc;
        nb_last_checksums++;

        ctx->frames_read = start_frames_read;
        goto repeat_ripping;
    }
    goto finalize_ripping;

    /* --stop-track-file named this -Z track after one or more whole reads
     * (round 46 lap 1 S44): its reads end there, and the read the repeat
     * limit's rules keep is kept, AccurateRip's included where they apply,
     * since no agreement chose one. */
stop_requested: {
        int agreed = 0;
        for (int i = 0; i < nb_spools; i++)
            agreed = FFMAX(agreed, spools[i].reads);
        const int use_ar = ctx->settings.prefer_ar_match || overruled;
        kept = crip_spool_kept_at_limit(spools, nb_spools, use_ar);
        t->secure_rip_state = CYANRIP_SECURE_RIP_STOPPED;
        crip_log_stopped_done(ctx, stopped == CRIP_STOPPED_DURING_READ,
                              total_repeats, agreed, overruled, overruled_crc,
                              &spools[kept], use_ar ? spools[kept].ar_conf : 0,
                              kept != last_filed,
                              spools[last_filed].crc ^ UINT32_MAX);
        goto spool_encode;
    }

    /* The one encode of a -Z track: the kept read, from its spool, with the
     * album graph fed. Its checksums are derived again from these bytes and
     * must be the ones the read was filed under. */
spool_encode: {
        crip_spool *k = &spools[kept];
        t->kept_read_began = k->began;
        t->filled_in = (CRIPFilledIn){ k->filled_in, k->not_filled };
        t->kept_read_us = k->read_us;
        cyanrip_checksum_ctx kept_ctx;
        uint8_t buf[CDIO_CD_FRAMESIZE_RAW];
        size_t n;

        crip_init_checksum_ctx(ctx, &kept_ctx, t);
        ret = crip_init_fingerprint(ctx);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error initializing fingerprinting: %s\n", av_err2str(ret));
            goto fail;
        }
        t->sample_peak_rel_amp = 0.0;
        rewind(k->f);
        while (!quit_now && (n = fread(buf, 1, sizeof(buf), k->f)) > 0) {
            crip_process_checksums(&kept_ctx, buf, n);
            crip_process_fingerprint(ctx, buf, n);
            t->sample_peak_rel_amp = FFMAX(sample_peak_rel_amp(buf, n), t->sample_peak_rel_amp);
            ret = cyanrip_send_pcm_to_encoders(ctx, t->enc_ctx, ctx->settings.outputs_num,
                                               t->dec_ctx, buf, n, 1);
            if (ret < 0) {
                cyanrip_log(ctx, 0, "\nError in decoding/sending frame: %s\n", av_err2str(ret));
                goto fail;
            }
        }
        if (!quit_now) {
            if (ferror(k->f)) {
                ret = AVERROR(EIO);
                cyanrip_log(ctx, 0, "\nError reading the -Z spool: %s!\n", av_err2str(ret));
                goto fail;
            }
            crip_finalize_checksums(&kept_ctx, t);
            if (kept_ctx.eac_crc != k->crc) {
                ret = AVERROR_BUG;
                cyanrip_log(ctx, 0, "\nError verifying the -Z spool: it does not match the read it was kept for!\n");
                goto fail;
            }
            crip_finalize_fingerprint(ctx, t);
        }
    }

finalize_ripping:
    /* The newline ends the progress line; with none drawn (--no-progress)
     * it would only print an empty line. */
    if (!crip_progress_off)
        cyanrip_log(NULL, 0, "\n");
    cyanrip_log(NULL, 0, "Flushing encoders...\n");

    /* Flush encoders */
    ret = cyanrip_send_pcm_to_encoders(ctx, t->enc_ctx, ctx->settings.outputs_num,
                                       t->dec_ctx, NULL, 0, 0);
    if (ret) {
        cyanrip_log(ctx, 0, "Error sending flush signal to encoders: %s\n", av_err2str(ret));
        return ret;
    }

fail:
    /* The files of the tracks before it, written while it was read: one that
     * failed is said here, above this track's block and not when the disc
     * ends. The track's time is taken first: it is the drive's, and a slow
     * disk's is not (`Extraction speed:`, `Elapsed:` and the record). */
    t->rip_time_us = av_gettime_relative() - track_start_time;
    crip_wait_files(ctx, t);

    /* ONE PLACE FOR THE STOP MARKER, because every exit a signal can take
     * out of this track's read reaches this label with ret still 0: the frame
     * loop's break, the -Z repeat check above, and the end of a pass, where a
     * signal landing after the last frame's check falls through to here.
     *
     * It was printed inside the frame loop only, so a signal in either of the
     * other two left `Interrupted at: track N, mid-read` in the log with no
     * `Stopping, ripping incomplete!` beside it. The interrupted sample's
     * freshness check caught that three times, one of them between two -Z
     * passes (docs/KNOWN-ISSUES.md). Nothing reaches the logfile between the
     * frame loop and here, so the path that already printed it writes the
     * same log as before. Every `goto fail` above sets ret. */
    if (!ret && quit_now)
        cyanrip_log(ctx, 0, "\nStopping, ripping incomplete!\n");

    /* --stop-track-file named the track before a whole read finished, so
     * there is no read to keep: the track is not ripped, which is not an
     * error, and the rip goes on (round 46 lap 1 S44). `Partial files:`
     * names what its encoders were given, as for a track a signal stops. */
    if (!ret && !quit_now && stopped == CRIP_STOPPED_NO_WHOLE_READ)
        cyanrip_log(ctx, 0, "Track %i not read whole: stopped on request before a whole read finished\n",
                    t->number);
    else if (!ret && !quit_now) {
        /* IT SAYS `read`, NOT `ripped and encoded`, AND THAT IS A P2 CHANGE.
         *
         * This line prints immediately after the flush signal goes to the
         * encoders and long before they are joined -- the collection loop that
         * learns whether they succeeded is at the bottom of cyanrip_rip(), by
         * which point every track has been read. So the old wording asserted a
         * fact that did not yet exist, and a 32 KiB write cap demonstrates it:
         * `Track 2 ripped and encoded successfully!` over a 32768-byte file
         * whose intact form is 253742.
         *
         * No rewording of a line printed at time T can report a fact that comes
         * into being at T+1, so the claim is split rather than softened: the
         * per-track block reports the READ, and `Encoder errors:` in the footer
         * reports the ENCODE, where the outcome is known.
         *
         * The condition is unchanged and already measured the read alone --
         * ctx->total_error_count cannot have moved for an encoder yet -- so
         * this is the line catching up with what it was always computing.
         *
         * Announced to Platterpus in round 22; `docs/history/ROUND-22-PLAN.md` §1 has
         * the two options that were rejected and why.
         *
         * A PARANOIA SKIP IS A READ ERROR, even though the drive reported
         * none. A skip is paranoia giving up on verifying a stretch and
         * keeping what it had. It never reaches total_error_count, which
         * moves only when the drive reports an error or returns no data, so
         * the 2026-10-04 run on `.19` printed `Track 18 read successfully!`
         * over 2,586 skips. The condition was upstream's. Counted over the
         * LAST read, the baseline of the per-track paranoia block (its
         * `Scope:` line says so), so this line and that block describe the
         * same read. That was the kept read until the -Z spool; at the repeat
         * limit the kept read can now be an earlier one, and the limit arm
         * says `with errors` there whatever the counts. Round 30.
         *
         * SO IS A -Z READ THAT NEVER AGREED. -Z N is the check the caller
         * asked for, and at the repeat limit it failed: the same run printed
         * `read successfully!` over tracks read five times with five
         * different checksums. The track block's `Secure re-read:` line says
         * the limit was hit; this arm no longer contradicts it.
         *
         * AND THE OTHER ARM SAYS ONLY WHAT IT KNOWS. It printed
         * `read successfully!` until round 36, over tracks 11, 12, 14 and
         * 16 of the damaged disc on 2026-10-21, which read no skip and no
         * error and which AccurateRip then rejected. The line prints before
         * AccurateRip is looked up, and all it measured was that nothing
         * was reported, so that is what it says now: our round 36 lap 8 S26,
         * accepted by Platterpus's lap 9 S17, whose 0.7.113 reads both
         * wordings. Logs filed before `.27` carry the old one. */
        const uint64_t skips = paranoia_status[PARANOIA_CB_SKIP] -
                               start_paranoia[PARANOIA_CB_SKIP];
        if ((ctx->total_error_count - start_err) || skips ||
            t->secure_rip_state == CYANRIP_SECURE_RIP_LIMIT_HIT ||
            t->secure_rip_state == CYANRIP_SECURE_RIP_TIME_LIMIT ||
            t->secure_rip_state == CYANRIP_SECURE_RIP_STOPPED)
            cyanrip_log(ctx, 0, "Track %i read with errors.\n", t->number);
        else
            cyanrip_log(ctx, 0, "Track %i read with no error reported.\n",
                        t->number);
    }

end:
    av_free(last_checksums);
    if (pass_spool)
        fclose(pass_spool);
    crip_keep_reads(ctx, t, spools, nb_spools, kept, !quit_now && !ret);
    for (int i = 0; i < nb_spools; i++) {
        fclose(spools[i].f);
        av_free(spools[i].block_crcs);
    }
    av_free(spools);

    t->total_repeats = total_repeats;
    if (!t->rip_time_us) /* no memory: the two exits that pass `fail:` by */
        t->rip_time_us = av_gettime_relative() - track_start_time;
    t->stopped_on_request = stopped;
    /* The last WHOLE read's counters, as the block's `Scope:` says, when a
     * read after it was stopped midway */
    for (int i = 0; i <= PARANOIA_CB_FINISHED; i++) {
        t->paranoia_status[i] = stopped == CRIP_STOPPED_DURING_READ ?
                                whole_paranoia[i] :
                                paranoia_status[i] - start_paranoia[i];
        t->paranoia_status_all[i] = paranoia_status[i] - start_paranoia_all[i];
    }
    t->read_attempted = 1;
    t->c2_read = ctx->read_c2_active;
    crip_positions_track = NULL;
    if (stopped == CRIP_STOPPED_NO_WHOLE_READ && !ret) {
        /* Its read ended on request: none is in progress, whatever follows */
        ctx->track_read_incomplete = 0;
    } else if (!quit_now && !ret) {
        cyanrip_finalize_encoding(ctx, t);
        if (ctx->settings.enable_replaygain)
            crip_replaygain_meta_track(ctx, t);
        cyanrip_log_track_end(ctx, t);
        cyanrip_cue_track(ctx, t);
        /* Its files, whatever ends the process from here (US-102) */
        for (int i = 0; i < ctx->settings.outputs_num; i++)
            cyanrip_writeout_track(ctx, t->enc_ctx[i], 0);
        t->audio_ripped = 1;
        ctx->tracks_completed++;
        ctx->track_read_incomplete = 0;
    } else if (ret) {
        /* A track that did not finish is a ripping error when something
         * failed it. One a cancel stopped, with nothing failed, is not: it
         * added one here until `.29`, so every interrupted rip read
         * `Ripping errors: 1` over reads that had all succeeded. The cancel
         * is reported by `Rip completed:  no (interrupted by ...)` and
         * `Partial files:`, and a read error inside the track still counts
         * where it happened. Our round 38 lap 1 S6 (c), which Platterpus's
         * lap 2 S3 accepted: nothing of theirs relied on the one.
         *
         * Nor is one an encoder's failure stopped. That failure is the
         * encoder's, and the collection loop counts it when it joins the
         * encoder, as `encoders failed`: under -K one write that failed read
         * `Ripping errors: 2` for one fault, this one and that one (US-41,
         * our round 42 lap 1 S15, which Platterpus's lap 2 S9 accepted). */
        if (!t->encoder_stopped_read)
            crip_count_error(ctx, CRIP_ERR_TRACK_UNFINISHED, 1);
    }

    return ret;
}

/* Write straight to a descriptor, because a signal handler may not use stdio.
 * The return value is deliberately ignored and said to be: there is nothing a
 * handler can do about a short write, and the alternative -- retrying -- can
 * block forever in the one place that must not. */
static void sig_write(const char *s, size_t n)
{
    ssize_t r = crip_write_fd(CRIP_STDOUT_FD, s, n);
    (void)r;
}

#define SIG_WRITE_LIT(s) sig_write("" s, sizeof(s) - 1)

/* ASYNC-SIGNAL-SAFE ONLY. Nothing here may take a lock or touch stdio.
 *
 * This used to call cyanrip_log(), and that was a real deadlock, found by
 * running the interrupt regression test in a loop until it hung and reading
 * the backtrace rather than by reasoning about it:
 *
 *   Thread 1  cyanrip_rip_track -> cyanrip_log("\r") -> cyanrip_vlog
 *                                  holds log_lock, inside fflush(stdout)
 *             <signal delivered>
 *             on_quit_signal -> cyanrip_log("Trying to quit") -> cyanrip_vlog
 *                                  pthread_mutex_lock(&log_lock)   <-- itself
 *
 * log_lock is not recursive, so the process wedges forever with the drive
 * held, and the operator's only remaining move is SIGKILL -- which leaves the
 * truncated, footerless log this same round is trying to stop producing. The
 * window is every frame, because a progress line is printed per frame, which
 * is why it reproduces under load and why a fixed-delay test misses it.
 *
 * This is almost certainly the real cause of Platterpus's "the child could not
 * be reaped (exit: null), so the drive stayed held" on 2026-08-19. They
 * reported it against -x and diagnosed it as -x not exiting after measuring;
 * -x was behaving as documented and the ripper was deadlocking in its own
 * handler. The finding was right, the diagnosis was not, and the diagnosis is
 * the half you would have acted on.
 *
 * WHAT IS LOST, rather than left to be discovered: the two notices no longer
 * enter the diagnostics message ring or the early-replay buffer, because
 * reaching those means taking log_lock. Both were stdout-only in practice, and
 * the fact they carried is now in the record as structured fields --
 * rip.interrupted and rip.interrupted_by -- which is a better place for it.
 * On a SECOND SIGINT we _exit() rather than exit(): exit() runs the atexit
 * diagnostics writer, which uses stdio, so it can wedge in exactly the way
 * above. Today's behaviour there is "sometimes writes the record, sometimes
 * hangs forever"; this is "never writes the record on a double signal, always
 * terminates". The single-signal path still writes it, and that is the path
 * that matters -- a second Ctrl-C means the operator has already decided the
 * first one did not work. A repeated SIGTERM or SIGHUP means no such thing,
 * so from .39 it is noted and the stop goes on (the handler below says why).
 *
 * ONE CAVEAT, and it is a caveat rather than a defect: crip_write_fd() blocks
 * if stdout is a pipe nobody is draining. That is not a new failure mode --
 * the interrupted frame was already blocked in the same write on the same
 * descriptor, so a consumer that has stopped reading had already stopped the
 * program. It is only reachable by a consumer that spawns cyanrip and then
 * ignores its output, which is a thing to fix in the consumer. It is NOT the
 * deadlock above: draining the pipe releases it, whereas nothing released the
 * mutex. sc_interrupt_deadlock() constructs exactly that state to tell the
 * two apart. */
static void on_quit_signal(int signo)
{
    /* ONLY A SECOND SIGINT QUITS AT ONCE, from .39. A repeated SIGTERM or
     * SIGHUP is the same request again, not a decision that the first one
     * failed: a container wrapper forwards a consumer's SIGTERM to the reader
     * and the consumer's own rescue then sends one of its own. On 2026-12-13
     * Platterpus's rescue did exactly that 5 s into a stop on the damaged
     * disc, and the reader died 74 ms later with no footer and no record
     * (docs/rig-2026-12-12-6366c07/, point 3; HW-22). Ctrl-C twice is the
     * gesture the first notice names, and SIGKILL still ends anything. */
    if (quit_now && signo != SIGINT) {
        SIG_WRITE_LIT("Still stopping after this read: a repeated stop signal asks "
                      "the same; only a second Ctrl-C quits at once.\n");
        return;
    }
    if (quit_now) {
        SIG_WRITE_LIT("Quitting at once; the log is not finished.\n");
        _exit(1);
    }
    /* F19, our round 44 lap 3 S30: what each Ctrl-C does, in words. */
    SIG_WRITE_LIT("\r\nStopping after this read; press Ctrl-C again to quit at once, "
                  "which leaves the log unfinished.\n");
    quit_signal = signo;
    quit_now = 1;
}

static void setup_track_lsn(cyanrip_ctx *ctx, cyanrip_track *t)
{
    lsn_t first_frame = t->start_lsn;
    lsn_t last_frame  = t->end_lsn;

    /* Duration doesn't depend on adjustments we make to frames */
    int frames = last_frame - first_frame + 1;

    t->nb_samples = frames*(CDIO_CD_FRAMESIZE_RAW >> 2);

    /* Move the seek position coarsely */
    const int extra_frames = ctx->settings.over_under_read_frames;
    int sign = (extra_frames < 0) ? -1 : ((extra_frames > 0) ? +1 : 0);
    first_frame += sign*FFMAX(FFABS(extra_frames) - 1, 0);
    last_frame += sign*FFMAX(FFABS(extra_frames) - 1, 0);

    /* Bump the lower/higher frame in the offset direction */
    first_frame -= sign < 0;
    last_frame  += sign > 0;

    /* Don't read into the lead in/out. On an Enhanced CD the last audio
     * track ends at the session gap, and the frame an offset needs past it
     * is session 1's lead-out, so it is bounded there, as at the disc's end:
     * against end_lsn it was read from the drive, the gap's bytes went into
     * the track, and a read that failed there marked the track read with
     * errors. Upstream issue 168 is the same read hanging at -P 0 -Z 2;
     * here crip_read_audio_salvaging() kept it from hanging on an image. */
    if (!ctx->settings.overread_leadinout) {
        t->frames_before_disc_start = FFMAX(ctx->start_lsn - first_frame, 0);
        t->frames_after_disc_end = FFMAX(last_frame - ctx->audio_end_lsn, 0);

        first_frame += t->frames_before_disc_start;
        last_frame  -= t->frames_after_disc_end;
    } else {
        t->frames_before_disc_start = 0;
        t->frames_after_disc_end = 0;
    }

    /* Offset accounted start/end sectors */
    t->start_lsn = first_frame;
    t->end_lsn = last_frame;
    t->frames = last_frame - first_frame + 1;

    /* Last/first frame partial offset */
    ptrdiff_t offs = ctx->settings.offset*4;
    offs -= sign*FFMAX(FFABS(extra_frames) - 1, 0)*CDIO_CD_FRAMESIZE_RAW;

    t->partial_frame_byte_offs = offs;
}

/* A user's own cover that an output embedding covers cannot hold, refused
 * before the rip with exit 64: our round 38 lap 1 S9, which Platterpus's lap
 * 2 S6 accepted, as our lap 3 S15 builds it. Every cover -C gave, the disc's
 * and each track's, against every output that embeds; a cover the Cover Art
 * Archive supplied is not refused, since nobody chose it, and the track
 * block says the file holds none. Nothing under -G, which embeds nothing, or
 * -I, which rips nothing. Returns 1 after the line, else 0. */
static int crip_refuse_unheld_covers(cyanrip_ctx *ctx)
{
    if (ctx->settings.disable_coverart_embedding || ctx->settings.print_info_only)
        return 0;
    for (int f = 0; f < ctx->settings.outputs_num; f++) {
        const cyanrip_out_fmt *cfmt = &crip_fmt_info[ctx->settings.outputs[f]];
        if (!cfmt->coverart_supported)
            continue;
        for (int i = -ctx->nb_cover_arts; i < ctx->nb_tracks; i++) {
            const CRIPArt *art = i < 0 ? &ctx->cover_arts[-i - 1] : &ctx->tracks[i].art;
            const char *source = dict_get(art->meta, "source");
            if (!art->params || (i < 0 && source && !strcmp(source, "Cover Art DB")) ||
                crip_fmt_holds_picture(cfmt, art->params->codec_id))
                continue;
            char name[32];
            const char *article;
            crip_picture_name(art->params->codec_id, name, sizeof(name), &article);
            if (i < 0)
                cyanrip_log(ctx, 0, "Cover art \"%s\": the %s output cannot hold %s %s picture!\n",
                            dict_get(art->meta, "title"), cfmt->name, article, name);
            else
                cyanrip_log(ctx, 0, "Cover art of track %i: the %s output cannot hold %s %s picture!\n",
                            ctx->tracks[i].number, cfmt->name, article, name);
            return 1;
        }
    }
    return 0;
}

/* Whether a rip writes this track's file */
static int crip_track_written(cyanrip_ctx *ctx, const cyanrip_track *t)
{
    if (ctx->settings.print_info_only || ctx->settings.generate_cue_only)
        return 0;
    if (t->track_is_data && ctx->settings.disable_data_tracks)
        return 0;
    return crip_track_asked(ctx, t);
}

/* Every path component a tag value is part of that was shortened to fit 255
 * bytes, the fourth of our round 36 lap 12 S10's rules, which Platterpus's
 * lap 13 S4 added, in the wording our round 37 lap 1 S7 gave and their lap
 * 2 S5 accepted: `    <what>: <name as written> (<N> bytes as rendered)`.
 * Folders come first, in path order, then each track's file in track order,
 * then the cue sheet and the log, each file or folder once. Nothing is
 * printed when no name was shortened, or when no file is written, as under
 * -I. The names come from crip_get_path()'s own rendering, of the tags
 * known when the header is written: a scheme naming a tag set during the
 * rip, as `isrc` is by track_read_extra(), renders it then, and its file's
 * name can differ from the one printed here, as the same-file warning's
 * can. */
static void crip_log_short_names(cyanrip_ctx *ctx)
{
    if (ctx->settings.print_info_only)
        return;

    enum { SN_FOLDER, SN_TRACK, SN_CUE, SN_LOG, SN_NB };
    struct { int kind; char what[64]; char *dir, *name; size_t rendered; } *e = NULL;
    int nb_e = 0;

    for (int pass = SN_TRACK; pass < SN_NB; pass++) {
        if (pass == SN_LOG && ctx->settings.generate_cue_only)
            continue;
        for (int i = 0; i < (pass == SN_TRACK ? ctx->nb_tracks : 1); i++) {
            cyanrip_track *t = &ctx->tracks[i];
            if (pass == SN_TRACK && !crip_track_written(ctx, t))
                continue;
            for (int f = 0; f < ctx->settings.outputs_num; f++) {
                const cyanrip_out_fmt *cfmt = &crip_fmt_info[ctx->settings.outputs[f]];
                CRIPShortName *names = NULL;
                int nb_names = 0;
                crip_get_short_names(ctx, pass == SN_LOG ? CRIP_PATH_LOG :
                                          pass == SN_CUE ? CRIP_PATH_CUE :
                                          t->track_is_data ? CRIP_PATH_DATA :
                                          CRIP_PATH_TRACK,
                                     cfmt, pass == SN_TRACK ? t : NULL,
                                     &names, &nb_names);
                for (int j = 0; j < nb_names; j++) {
                    int seen = 0;
                    for (int k = 0; k < nb_e && !seen; k++)
                        seen = !strcmp(e[k].dir, names[j].dir);
                    void *tmp = seen ? NULL :
                                av_realloc_array(e, nb_e + 1, sizeof(*e));
                    if (!tmp)
                        continue;
                    e = tmp;
                    e[nb_e].kind = names[j].is_file ? pass : SN_FOLDER;
                    if (e[nb_e].kind == SN_TRACK)
                        snprintf(e[nb_e].what, sizeof(e[nb_e].what), "track %i, %s",
                                 t->cd_track_number,
                                 cyanrip_fmt_desc(ctx->settings.outputs[f]));
                    else
                        av_strlcpy(e[nb_e].what,
                                   e[nb_e].kind == SN_FOLDER ? "folder" :
                                   e[nb_e].kind == SN_CUE ? "cue sheet" : "log",
                                   sizeof(e[nb_e].what));
                    e[nb_e].rendered = names[j].rendered;
                    e[nb_e].dir = names[j].dir;
                    e[nb_e].name = names[j].name;
                    names[j].dir = names[j].name = NULL;
                    nb_e++;
                }
                crip_free_short_names(&names, &nb_names);
            }
        }
    }

    if (nb_e) {
        cyanrip_log(ctx, 0, "Names shortened:\n");
        for (int kind = SN_FOLDER; kind < SN_NB; kind++)
            for (int k = 0; k < nb_e; k++)
                if (e[k].kind == kind)
                    cyanrip_log(ctx, 0, "    %s: %s (%zu bytes as rendered)\n",
                                e[k].what, e[k].name, e[k].rendered);
        cyanrip_log(ctx, 0, "\n");
    }
    for (int k = 0; k < nb_e; k++) {
        av_free(e[k].dir);
        av_free(e[k].name);
    }
    av_free(e);
}

static void setup_track_offsets_and_report(cyanrip_ctx *ctx)
{
    int gaps = 0;

    cyanrip_log(ctx, 0, "Gaps:\n");

    /* Before pregap */
    if (ctx->tracks[0].pregap_lsn != CDIO_INVALID_LSN &&
        ctx->tracks[0].pregap_lsn > ctx->start_lsn) {
        cyanrip_log(ctx, 0, "    %i frame gap between lead-in and track 1 pregap, merging into pregap\n",
                    ctx->tracks[0].pregap_lsn - ctx->start_lsn);
        gaps++;

        ctx->tracks[0].pregap_lsn = ctx->start_lsn;
    } else if (ctx->tracks[0].pregap_lsn == CDIO_INVALID_LSN &&
               ctx->tracks[0].start_lsn > ctx->start_lsn) {
        cyanrip_log(ctx, 0, "    %i frame unmarked gap between lead-in and track 1, marking as a pregap\n",
                    ctx->tracks[0].start_lsn - ctx->start_lsn);
        gaps++;

        ctx->tracks[0].pregap_lsn = ctx->start_lsn;
    }

    /* Pregaps */
    for (int i = 0; i < ctx->nb_tracks; i++) {
        cyanrip_track *ct = &ctx->tracks[i - 0];
        cyanrip_track *lt = i ? &ctx->tracks[i - 1] : NULL;

        /* A search that failed: its row, cyanrip_log_gap_not_found() */
        if (ct->pregap_lsn == CDIO_INVALID_LSN &&
            (ct->pregap_source == CYANRIP_PREGAP_SRC_ERR_READ ||
             ct->pregap_source == CYANRIP_PREGAP_SRC_ERR_CRC)) {
            cyanrip_log_gap_not_found(ctx, ct);
            gaps++;
            continue;
        }

        if (ct->pregap_lsn == CDIO_INVALID_LSN)
            continue;

        /* A zero length pregap is not a gap: there is nothing to drop, merge
         * or split off, so every action below would be a no-op. Track 1 hits
         * this whenever its pregap LSN is the disc start, in which case the
         * only real pregap is the lead-in, which the per-track block reports. */
        if (ct->start_lsn == ct->pregap_lsn)
            continue;

        cyanrip_log(ctx, 0, "    %i frame pregap in track %i, ",
                    ct->start_lsn - ct->pregap_lsn, ct->number);
        gaps++;

        switch (ctx->settings.pregap_action[ct->number - 1]) {
        case CYANRIP_PREGAP_DEFAULT:
            if (!lt)
                cyanrip_log(ctx, 0, "unmerged\n");
            else
                cyanrip_log(ctx, 0, "merging into track %i\n", lt->number);

            if (!lt)
                ct->dropped_pregap_start = ct->pregap_lsn;
            break;
        case CYANRIP_PREGAP_DROP:
            cyanrip_log(ctx, 0, "dropping\n");
            ct->dropped_pregap_start = ct->pregap_lsn;
            if (lt)
                lt->end_lsn = ct->pregap_lsn - 1;
            break;
        case CYANRIP_PREGAP_MERGE:
            cyanrip_log(ctx, 0, "merging\n");
            ct->merged_pregap_end = ct->start_lsn;
            ct->start_lsn = ct->pregap_lsn;
            if (lt)
                lt->end_lsn = ct->pregap_lsn - 1;
            break;
        case CYANRIP_PREGAP_TRACK:
            cyanrip_log(ctx, 0, "splitting off into a new track, number %i\n",
                        lt ? ct->number : ct->number - 1);

            /* The first track's pregap gets the number before it, others
             * push the numbers up */
            if (lt) {
                lt->end_lsn = ct->pregap_lsn - 1;
                for (int j = i; j < ctx->nb_tracks; j++)
                    ctx->tracks[j].number++;
            }

            memmove(&ctx->tracks[i + 1], &ctx->tracks[i],
                    sizeof(cyanrip_track)*(ctx->nb_tracks - i));

            ct = &ctx->tracks[i + 1];

            ctx->nb_tracks++;
            cyanrip_track *nt = &ctx->tracks[i];

            memset(nt, 0, sizeof(*nt));

            nt->number = ct->number - 1;
            nt->pregap_lsn = CDIO_INVALID_LSN;
            nt->pregap_lsn_second = CDIO_INVALID_LSN;
            nt->dropped_pregap_start = CDIO_INVALID_LSN;
            nt->merged_pregap_end = CDIO_INVALID_LSN;
            nt->start_lsn = ct->pregap_lsn;
            nt->end_lsn = ct->start_lsn - 1;
            nt->cd_track_number = ct->cd_track_number;

            ct->pregap_lsn = CDIO_INVALID_LSN;
        }
    }

    /* Between tracks */
    for (int i = 1; i < ctx->nb_tracks; i++) {
        cyanrip_track *ct = &ctx->tracks[i - 0];
        cyanrip_track *lt = &ctx->tracks[i - 1];

        if (ct->start_lsn == (lt->end_lsn + 1))
            continue;

        int discont_frames = ct->start_lsn - lt->end_lsn - 1;

        cyanrip_log(ctx, 0, "    %i frame discontinuity between tracks %i and %i, ",
                    discont_frames, ct->number, lt->number);
        gaps++;

        if (ctx->settings.pregap_action[ct->number - 1] != CYANRIP_PREGAP_DROP) {
            cyanrip_log(ctx, 0, "padding track %i\n", lt->number);
            lt->end_lsn = ct->start_lsn - 1;
        } else {
            cyanrip_log(ctx, 0, "ignoring\n");
        }
    }

    /* After last track */
    cyanrip_track *lt = &ctx->tracks[ctx->nb_tracks - 1];
    if (ctx->end_lsn > lt->end_lsn && !lt->track_is_data) {
        int discont_frames = ctx->end_lsn - lt->end_lsn;
        cyanrip_log(ctx, 0, "    %i frame gap between last track and lead-out, padding track\n",
                    discont_frames);
        gaps++;

        lt->end_lsn = ctx->end_lsn;
    }

    /* Finally set up the internals with the set start_lsn/end_lsn */
    for (int i = 0; i < ctx->nb_tracks; i++) {
        cyanrip_track *t = &ctx->tracks[i];

        /* What the log and CUE sheet report: the files' bounds, with the
         * pregaps handled, but before the offset shifts them.
         *
         * Except for a CD-Extra session gap, whose end stays where the TOC
         * put it. The cut is not a pregap but a correction of libcdio's TOC,
         * made before this, and `End LSN: ... (less N frame CD-Extra session
         * gap, read to: ...)` is the log's only record that it happened. With
         * the cut inside the signature, as upstream's a95bc41 alone has it,
         * that line prints a bare 599 for a track the TOC ends at 11999 and
         * says nothing about the 11400 frames between. */
        t->start_lsn_sig = t->start_lsn;
        t->end_lsn_sig = t->end_lsn + t->end_lsn_session_gap;

        if (t->track_is_data)
            t->frames = t->end_lsn - t->start_lsn + 1;
        else
            setup_track_lsn(ctx, t);
    }

    /* Setup next/previous pointers and redo track indices */
    for (int i = 0; i < ctx->nb_tracks; i++) {
        cyanrip_track *t = &ctx->tracks[i];

        t->index = i + 1;
        t->pt = i ? &ctx->tracks[i - 1] : NULL;
        t->nt = i != (ctx->nb_tracks - 1) ? &ctx->tracks[i + 1] : NULL;
    }

    if (!gaps)
        cyanrip_log(ctx, 0, "    None signalled\n");
    cyanrip_log(ctx, 0, "\n");

    cyanrip_log_pregap_searches(ctx);
}

/* The command line as this process actually received it, recorded so a log
 * states what was run rather than what a caller believes it ran. */
char *crip_invocation = NULL;

/* argv as received, copied before genopt parses it: genopt splits a list
 * option's value in place, so `-o flac,mp3` would read back as `-o flac` */
static char **crip_copy_argv(int argc, char **argv)
{
    size_t size = (argc + 1) * sizeof(char *);
    for (int i = 0; i < argc; i++)
        size += strlen(argv[i]) + 1;

    char **copy = av_malloc(size);
    if (!copy)
        return NULL;
    char *p = (char *)(copy + argc + 1);
    for (int i = 0; i < argc; i++) {
        size_t n = strlen(argv[i]) + 1;
        copy[i] = memcpy(p, argv[i], n);
        p += n;
    }
    copy[argc] = NULL;
    return copy;
}

/* The first len bytes of s, each occurrence of key in them withheld */
static void crip_bprint_withholding(AVBPrint *buf, const char *s, size_t len,
                                    const char *key)
{
    size_t n = key ? strlen(key) : 0, from = 0, at = 0;
    while (n && at + n <= len) {
        if (memcmp(s + at, key, n)) {
            at++;
            continue;
        }
        av_bprintf(buf, "%.*s[withheld]", (int)(at - from), s + from);
        from = at = at + n;
    }
    av_bprintf(buf, "%.*s", (int)(len - from), s + from);
}

/* The AcoustID key is a credential, and this line goes to the log, stdout and
 * the diagnostics record, so its value is withheld (review C item 1.4): after
 * the flag genopt took as the key's, and wherever else in any argument it
 * appears. A misspelt flag is one genopt refuses, and genopt reads nothing
 * after an argument it refuses, so every argument after the one it stopped at
 * (stop, or argc when it read them all) is withheld, and so is the value of
 * that one in the `--flag=value` form, which genopt does not take: that the
 * key is not among them cannot be known (the check of #68, item 2). Upstream's
 * -k, the same option there, is refused here, so its value is one of them. */
static void record_invocation(int argc, char **argv, int stop, const char *key)
{
    AVBPrint buf;
    av_bprint_init(&buf, 0, AV_BPRINT_SIZE_UNLIMITED);

    for (int i = 0; i < argc; i++) {
        if (i)
            av_bprintf(&buf, " ");
        if (i > stop ||
            (i > 0 && genopt_flagname_eq(argv[i - 1], "--acoustid_key"))) {
            av_bprintf(&buf, "[withheld]");
            continue;
        }
        const char *eq = i == stop ? strchr(argv[i], '=') : NULL;
        size_t shown = eq ? (size_t)(eq - argv[i]) + 1 : strlen(argv[i]);
        /* Quote anything a reader could not paste back verbatim */
        int quote = strcspn(argv[i], " \t\"'\\") < shown;
        if (quote)
            av_bprintf(&buf, "\"");
        crip_bprint_withholding(&buf, argv[i], shown, key);
        if (eq)
            av_bprintf(&buf, "[withheld]");
        if (quote)
            av_bprintf(&buf, "\"");
    }

    av_bprint_finalize(&buf, &crip_invocation);
}

/* CYANRIP_ACOUSTID_KEY, without a trailing space or line break, which a file
 * read into it can leave and which no key has; NULL when unset or empty.
 *
 * ENV CYANRIP_ACOUSTID_KEY: the AcoustID user API key, as --acoustid-key
 * takes it, to submit fingerprints of verified rips; kept out of the
 * process list. */
static char *crip_acoustid_key_from_env(void)
{
    static char *key = NULL;
    const char *v = getenv("CYANRIP_ACOUSTID_KEY");
    size_t n = v ? strlen(v) : 0;
    while (n && strchr(" \t\r\n", v[n - 1]))
        n--;
    if (!n)
        return NULL;
    av_free(key);
    key = av_strndup(v, n);
    return key;
}

/* libcdio's own messages, routed through ours.
 *
 * Without this they go straight to stderr from inside the library and cyanrip
 * never sees them, so nothing libcdio says about why a disc would not open
 * reaches the logfile or the diagnostics record. That is the whole of the
 * explanation for most open failures: "++ WARN: init failed" is libcdio's, not
 * ours.
 *
 * The terminating behaviour is libcdio's and is preserved exactly. Its default
 * handler exits on CDIO_LOG_ERROR and aborts on CDIO_LOG_ASSERT, and its
 * internal callers are written on that assumption -- code after a cdio_error()
 * call runs in a state its author never intended it to reach. Measured, not
 * assumed: `-d` on an unparseable CUE printed libcdio's "**ERROR:" and the
 * process was gone before main() could return, which is why that run's
 * diagnostics record reported a null exit code. The only thing that changes
 * here is that the reason is written down first.
 *
 * The level is named rather than folded into a severity of our own, because
 * libcdio's idea of an error is libcdio's and we do not re-judge it. */
static void crip_cdio_log_handler(cdio_log_level_t level, const char message[])
{
    const char *name;
    switch (level) {
    case CDIO_LOG_DEBUG:  name = "debug";  break;
    case CDIO_LOG_INFO:   name = "info";   break;
    case CDIO_LOG_WARN:   name = "warning"; break;
    case CDIO_LOG_ERROR:  name = "error";  break;
    case CDIO_LOG_ASSERT: name = "assert"; break;
    default:              name = "message"; break;
    }

    cyanrip_log(NULL, 0, "libcdio %s: %s\n", name, message);

    /* crip_diag_write() is idempotent, and abort() does not run atexit
     * handlers -- so the record has to be written here or not at all. */
    if (level == CDIO_LOG_ERROR) {
        /* libcdio is the disc and drive layer, so its error is one of those:
         * an image it cannot parse, a device it cannot open (round 35). */
        crip_diag_set_exit(CRIP_EXIT_IOERR);
        crip_diag_write();
        exit(CRIP_EXIT_IOERR);
    }
    if (level == CDIO_LOG_ASSERT) {
        /* No exit code is set: abort() does not produce one, and claiming a
         * number here would invent it. Null says we do not know, which is the
         * true statement and a distinguishable one. */
        crip_diag_write();
        abort();
    }
}

/* strtoll()'s reading of s, which is how every number option read its value,
 * and in *whole whether s is a whole decimal number and nothing else: its
 * digits from the first character, after a '-' at most. strtoll() also skips
 * leading white space and takes a '+', which a caller typing " 2" or "+2"
 * did not mean as a number either.
 *
 * With no end pointer, "abc" read as 0 and "2junk" as 2, so -P abc ran at
 * paranoia none and -c 2junk/3 tagged disc 2 (review C item 2.2). Each caller
 * checks its range on this reading FIRST, with its old message, so an input
 * refused before is refused in the same words, which docs/seam-commands.md
 * section 7 records and both sides own; only an input that reading accepted
 * is then refused for not being whole, named as typed. "-p =drop" still says
 * "0", the index strtoll() read from "drop", av_strtok() having skipped the
 * empty one: imprecise, recorded, and its rewording is for a round. */
static long long crip_parse_ll(const char *s, int *whole)
{
    char *end = NULL;
    errno = 0;
    long long v = strtoll(s, &end, 10);
    int digits_first = av_isdigit(s[0]) || (s[0] == '-' && av_isdigit(s[1]));
    *whole = digits_first && end != s && *end == '\0' && errno != ERANGE;
    return v;
}

static int cyanrip_run(int argc, char **argv)
{
    cyanrip_ctx *ctx = NULL;
    cyanrip_settings settings = { 0 };

#ifdef _WIN32
    setlocale(LC_ALL, ".UTF8");
#endif

    /* Recorded once genopt has said what it read */
    char **argv_received = crip_copy_argv(argc, argv);
    if (!argv_received) {
        cyanrip_log(NULL, 0, "Unable to allocate memory for the command line!\n");
        return CRIP_EXIT_FAILURE;
    }

    cdio_log_set_handler(crip_cdio_log_handler);

    av_log_set_level(AV_LOG_QUIET);

    /* SIGTERM as well as SIGINT, and the difference was measured rather than
     * argued (Platterpus standing status 2026-08-21, ask 1). Before this only
     * SIGINT was handled, so a supervising process's kill took the default
     * disposition and the program died where it stood. Ripping a fixture and
     * signalling it mid-track:
     *
     *   SIGINT   146-line log ending `Rip completed: no (...)` and a valid
     *            `Log FUN512:` footer; the -j diagnostics record written.
     *   SIGTERM   76-line log cut off mid-sentence; NO footer; NO diagnostics
     *            record at all, because it is written from atexit and the
     *            default disposition does not run atexit handlers.
     *
     * -j exists for runs that open no logfile, and a killed run is exactly
     * such a run, so losing the record there loses it where it was most
     * needed. The footer's absence is also what Platterpus has to tell apart
     * from a tampered log, and we were manufacturing the ambiguous case.
     *
     * A failure to install is reported per signal. Reporting "can't init
     * signal handler" once for two installs cannot say which, and a program
     * that will not stop on the signal a supervisor sends is worth naming
     * precisely.
     *
     * SIGHUP too, from 2026-09-30 (round 30, their lap 2 S22), measured the
     * same way on a fixture ripping mid-read: SIGHUP, SIGQUIT and SIGKILL each
     * left a 54-line log with no footer, no `Log FUN512:` and no -j record.
     * A hangup is a way a rip really ends -- the terminal or session that
     * started it goes away -- so it gets the same attested record as SIGTERM.
     * A SIGHUP that arrives already IGNORED is left ignored: that is what
     * `nohup` asks for, and installing a handler over it would turn a request
     * to keep running into a stop.
     *
     * Not handled, and said out loud rather than left to inference: SIGQUIT,
     * whose default -- quit and dump core -- is the debugging path it exists
     * for, and SIGKILL, which cannot be caught by anyone. A rip killed by
     * either still leaves a footerless log, which is a real state a consumer
     * must handle -- see -Y's exit code 3.
     *
     * And SIGPIPE, which this code never touches and which is IGNORED anyway:
     * libneon, linked through libmusicbrainz5, calls signal(SIGPIPE, SIG_IGN)
     * from ne_sock_init() as a library constructor, before main() runs, under
     * -N too (strace -k, 2026-09-30). So a consumer that stops reading our
     * stdout does not stop the rip; it runs on, holding the drive, and writes
     * its footer at the end. That is inherited, not chosen.
     *
     * Windows has neither SIGHUP nor sigaction(): its C runtime delivers
     * SIGINT and SIGTERM, and those two are installed there as here. */
    static const int quit_signals[] = {
        SIGINT, SIGTERM,
#ifdef SIGHUP
        SIGHUP,
#endif
    };
    for (size_t i = 0; i < FF_ARRAY_ELEMS(quit_signals); i++) {
#ifdef SIGHUP
        struct sigaction was;
        if (quit_signals[i] == SIGHUP && sigaction(SIGHUP, NULL, &was) == 0 &&
            was.sa_handler == SIG_IGN)
            continue;
        /* sigaction(), and not signal(), wherever it exists. glibc's signal()
         * gives System V semantics, a handler reset to the default as it is
         * delivered, in a build that does not define _DEFAULT_SOURCE
         * (signal(2), Portability), and -D_XOPEN_SOURCE=700 is such a build.
         * So every handler here ran once: a second signal took the default
         * action and killed the process where it stood, with no footer, no
         * record and no "Quitting at once" either, which therefore never ran
         * on Linux. Measured 2026-12-13, two SIGINTs 0.1 s apart into a slowed
         * read: killed by SIGINT, log cut off (sc_repeated_sigterm). No
         * SA_RESETHAND, so it stays; no SA_RESTART, as before, so a blocked
         * read still returns to see the stop. */
        struct sigaction sa;
        memset(&sa, 0, sizeof(sa));
        sa.sa_handler = on_quit_signal;
        sigemptyset(&sa.sa_mask);
        if (sigaction(quit_signals[i], &sa, NULL) != 0)
            cyanrip_log(ctx, 0, "Can't init %s handler!\n",
                        crip_signal_name(quit_signals[i]));
#else
        if (signal(quit_signals[i], on_quit_signal) == SIG_ERR)
            cyanrip_log(ctx, 0, "Can't init %s handler!\n",
                        crip_signal_name(quit_signals[i]));
#endif
    }

    /* Default settings */
    settings.dev_path = NULL;
    settings.folder_name_scheme = "{album}{if #releasecomment# > #0# (|releasecomment|)} [{format}]";
    settings.track_name_scheme = "{if #totaldiscs# > #1#|disc|.}{track} - {title}";
    settings.log_name_scheme = "{album}{if #totaldiscs# > #1# CD|disc|}";
    settings.cue_name_scheme = "{album}{if #totaldiscs# > #1# CD|disc|}";
    settings.sanitize_method = CRIP_SANITIZE_UNICODE;
    settings.speed = 0;
    settings.max_retries = 10;
    settings.over_under_read_frames = 0;
    settings.offset = 0;
    settings.ripping_retries = 0;
    settings.print_info_only = 0;
    settings.disable_mb = 0;
    settings.disable_coverart_db = 0;
    settings.coverart_lookup_size = COVERART_LOOKUP_SIZE_ORIGINAL;
    settings.decode_hdcd = 0;
    settings.deemphasis = 1;
    settings.force_deemphasis = 0;
    settings.bitrate = 256.0f;
    settings.overread_leadinout = 0;
    settings.rip_indices_count = -1;
    settings.disable_accurip = 0;
    settings.eject_on_success_rip = 0;
    settings.outputs[0] = CYANRIP_FORMAT_FLAC;
    settings.outputs_num = 1;
    settings.disable_coverart_embedding = 0;
    settings.enable_replaygain = 1;
    settings.disable_data_tracks = 0;
    settings.paranoia_level = FF_ARRAY_ELEMS(paranoia_level_map) - 1;

    memset(settings.pregap_action, CYANRIP_PREGAP_DEFAULT, 198*sizeof(*settings.pregap_action));

    /* Set on any path that diagnoses a problem and stops. Separate from
     * total_error_count, which counts read errors and says nothing about
     * whether the program did what it was asked. */
    int fatal_abort = 0;

    int idx;
    char *p_save, *p;
    int mb_release_idx = -1;
    char *mb_release_str = NULL;
    int discnumber = 0, totaldiscs = 0;
    char *album_metadata_ptr = NULL;
    char *track_metadata_ptr[198] = { NULL };
    int track_metadata_ptr_cnt = 0;
    int find_drive_offset_range = 0;
    int offset_set = 0;

    CRIPArt cover_arts[32] = { 0 };
    int nb_cover_arts = 0;

    CRIPArt track_cover_arts[198] = { 0 };
    int track_cover_arts_map[198] = { 0 };
    int nb_track_cover_arts = 0;

    snprintf(cyanrip_helpstr, sizeof(cyanrip_helpstr),
             "cyanrip %s (%s-g%s)", PROJECT_VERSION_STRING, PROJECT_FORK_ID,
             vcstag);

    GEN_OPT_INIT(opts_list, 64);

    GEN_OPT_SEC(opts_list, "Ripping options");
    GEN_OPT_ONE(opts_list, char *,  device, "d", 1, 1, NULL, 0, 0,
                "Set device path (can be a TOC file)");
    /* Bounded, and the bound is not cosmetic. -s took the full int32 range, and
     * UBSAN reaches three distinct undefined behaviours on INT32_MIN alone:
     * the negation at line ~1476 here, the abs() in cyanrip_log.c's Offset:
     * line, and `offset*4` in setup_track_lsn(). The last is signed overflow in
     * arithmetic a rip actually performs.
     *
     * CRIP_MAX_OFFSET_SAMPLES is ~23.8 seconds of audio, three orders of
     * magnitude past any real drive (the largest in the AccurateRip database is
     * around +/-1500 samples), so nothing legitimate is refused -- and *4 stays
     * far inside int32. Found by tools/probe-argv-surface.py; reported to
     * Platterpus in round 7 lap 30. */
    GEN_OPT_ONE(opts_list, int32_t, offset, "s", 1, 1, 0,
                -CRIP_MAX_OFFSET_SAMPLES, CRIP_MAX_OFFSET_SAMPLES,
                "Drive read offset in samples (find it with -f; images need none)");
    /* Its 0 is not an offset to take (our round 44 lap 3 S21) */
    GEN_OPT_HIDE_DEFAULT(opts_list);
    GEN_OPT_ONE(opts_list, int32_t, retries, "r", 1, 1, 10, 0, INT32_MAX,
                "Maximum number of retries for frames and repeated rips");
    GEN_OPT_ONE(opts_list, int32_t, repeat_rips, "Z", 1, 1, 0, 0, INT32_MAX,
                "Rip tracks until checksums match N times (for damaged CDs)");
    GEN_OPT_ONE(opts_list, int32_t, speed, "S", 1, 1, 0, 0, INT32_MAX,
                "Set drive speed");
    /* 0 is "not asked", not a speed (UX F12) */
    GEN_OPT_HIDE_DEFAULT(opts_list);
    GEN_OPT_ONE(opts_list, int32_t, stall_secs, "", 1, 1, 10, 0, INT32_MAX,
                "Report a frame read stalled this many seconds (0 disables)");
    /* "with -I to measure without ripping" is not padding. -x is a MODIFIER,
     * not a command: it measures and then rips, which is what its old help
     * said and what the code does. Platterpus read the name as a command,
     * ran `-x -N -s 0` on the rig expecting a measurement, and got a rip with
     * a 1h03m ETA (standing status 2026-08-21, ask 1). The defect was
     * discoverability, and -x -I already measures and exits -- the same
     * "only do this" idiom -I and -J already use -- so the fix is to say so
     * where a caller reads it, rather than to change what a documented flag
     * does. sc_cache_probe_only() runs both halves so this stays true. */
    GEN_OPT_ONE(opts_list, bool,    cache_probe, "", 0, 0, 0, 0, 0,
                "Measure the drive's cache first (-I to measure without ripping)");
    /* Off by default for the reason --cache-probe is: it costs drive time,
     * five reads of the span and the sectors past it before each, about
     * 6,000 sectors. -I measures without ripping, as there. */
    GEN_OPT_ONE(opts_list, bool,    measure_accurate_stream, "", 0, 0, 0, 0, 0,
                "Measure accurate stream first, by reading one span from several starts");
    GEN_OPT_ONE(opts_list, char *,  consumer, "", 1, 1, NULL, 0, 0,
                "Name the calling program in the log, verbatim and unverified");
    GEN_OPT_ONE(opts_list, char *,  diagnostics, "", 1, 1, NULL, 0, 0,
                "Write a machine-readable diagnostics record to this path (JSON)");
    /* `is always used` said more than the rip does: a code the disc returned
     * that is not an ISO 3901 code is written to no file (US-47; our round
     * 43 lap 1 S5) */
    GEN_OPT_ONE(opts_list, bool,    prefer_disc_isrc, "", 0, 0, 0, 0, 0,
                "Ignored since .35: the disc's ISRC is used where it is valid ISO 3901");
    GEN_OPT_ONE(opts_list, bool,    prefer_accuraterip_match, "", 0, 0, 0, 0, 0,
                "At -Z's limit, keep the read AccurateRip matches with most confidence");
    GEN_OPT_ONE(opts_list, int32_t, reread_time_limit, "", 1, 1, 0, 1, INT32_MAX,
                "Seconds a -Z track's reads may take before none starts");
    /* 0 is "no limit", and refused when given (UX F12) */
    GEN_OPT_HIDE_DEFAULT(opts_list);
    GEN_OPT_ONE(opts_list, int32_t, reread_until_accuraterip, "", 1, 1, 0, 1, INT32_MAX,
                "Under -Z, read on until AccurateRip matches at this confidence");
    /* 0 is "off", and refused when given */
    GEN_OPT_HIDE_DEFAULT(opts_list);
    GEN_OPT_ONE(opts_list, bool,    read_vendor_settings, "", 0, 0, 0, 0, 0,
                "Read a Pioneer drive's settings into the --diagnostics record");
    GEN_OPT_ONE(opts_list, bool,    no_progress, "", 0, 0, 0, 0, 0,
                "Print no progress line while reading; every other line as before");
    GEN_OPT_ONE(opts_list, bool,    read_c2, "", 0, 0, 0, 0, 0,
                "Read each sector with its C2 error pointers, into --diagnostics");
    GEN_OPT_ONE(opts_list, bool,    lock_tray, "", 0, 0, 0, 0, 0,
                "Ask the drive to hold its tray shut until exit (see Tray lock:)");
    GEN_OPT_ONE(opts_list, bool,    stop_disc_at_exit, "", 0, 0, 0, 0, 0,
                "Ask the drive to stop the disc spinning as cyanrip exits");
    GEN_OPT_ONE(opts_list, char *,  keep_every_read, "", 1, 1, NULL, 0, 0,
                "Save each distinct -Z read, the kept one too, as WAV here");
    GEN_OPT_ONE(opts_list, char *,  stop_track_file, "", 1, 1, NULL, 0, 0,
                "Stop reading a track once this file holds its number");
    GEN_OPT_ARR(opts_list, char *,  encoder_option, "", 0, 0, 32, 0, 0,
                "Pass key=value to every encoder, in FFmpeg's names (repeatable)");
    GEN_OPT_ARR(opts_list, char *,  pregap, "p", 0, 0, 198, 0, 0,
                "Track pregap handling: N=default|drop|merge|track (repeatable)");
    GEN_OPT_ONE(opts_list, char *,  paranoia, "P", 1, 1, NULL, 0, 0,
                "Paranoia level (0..max, or 'none'/'max')");
    GEN_OPT_ONE(opts_list, bool,    overread, "O", 0, 0, 0, 0, 0,
                "Enable overreading into lead-in and lead-out");
    GEN_OPT_ONE(opts_list, bool,    hdcd, "H", 0, 0, 0, 0, 0,
                "Enable HDCD decoding; a disc without HDCD comes out 6.02 dB quieter");
    GEN_OPT_ONE(opts_list, bool,    force_deemphasis, "E", 0, 0, 0, 0, 0,
                "Force CD deemphasis");
    GEN_OPT_ONE(opts_list, bool,    no_deemphasis, "W", 0, 0, 0, 0, 0,
                "Disable automatic CD deemphasis");
    GEN_OPT_ONE(opts_list, bool,    no_replaygain, "K", 0, 0, 0, 0, 0,
                "Disable ReplayGain tagging");
    GEN_OPT_ONE(opts_list, bool,    no_data_tracks, "X", 0, 0, 0, 0, 0,
                "Skip data tracks instead of ripping them to raw binaries");

    GEN_OPT_SEC(opts_list, "Output options");
    GEN_OPT_ARR(opts_list, char *,  outputs, "o", ',', 0, 32, 0, 0,
                "Comma separated list of output formats ('help' lists all)");
    GEN_OPT_ONE(opts_list, float,   bitrate, "b", 1, 1, 256.0f, 0.0f, 10000.0f,
                "Bitrate of lossy files in kbps");
    GEN_OPT_ONE(opts_list, char *,  folder_scheme, "D", 1, 1,
                settings.folder_name_scheme, 0, 0,
                "Directory naming scheme");
    GEN_OPT_ONE(opts_list, char *,  track_scheme, "F", 1, 1,
                settings.track_name_scheme, 0, 0,
                "Track naming scheme");
    GEN_OPT_ONE(opts_list, char *,  log_scheme, "L", 1, 1,
                settings.log_name_scheme, 0, 0,
                "Log file name scheme");
    GEN_OPT_ONE(opts_list, char *,  cue_scheme, "M", 1, 1,
                settings.cue_name_scheme, 0, 0,
                "CUE file name scheme");
    GEN_OPT_ARR(opts_list, int32_t, tracks, "l", ',', 0, 198, 0, 198,
                "Comma separated list of tracks to rip (default: all)");
    GEN_OPT_ONE(opts_list, char *,  sanitize, "T", 1, 1, NULL, 0, 0,
                "Filename sanitation: simple, os_simple, unicode, os_unicode");
    /* UX F24. Its first step, in `.36`, accepted the flag and ignored it, so a
     * caller could send it before this build: our round 42 lap 1 S21, which
     * Platterpus's lap 2 S12 accepted. Its second, our round 44 lap 3 S33,
     * accepted in their lap 4 S8: without it, a rip refuses before reading
     * when a file it would write exists (crip_refuse_overwrite()). Long-only,
     * as every option this fork adds (CLAUDE.md, "Watching upstream"). */
    GEN_OPT_ONE(opts_list, bool,    overwrite_existing, "", 0, 0, 0, 0, 0,
                "Overwrite files this rip would write that already exist");

    GEN_OPT_SEC(opts_list, "Metadata options");
    GEN_OPT_ONE(opts_list, bool,    info, "I", 0, 0, 0, 0, 0,
                "Only print CD and track info");
    GEN_OPT_ONE(opts_list, bool,    cue_only, "J", 0, 0, 0, 0, 0,
                "Write only the CUE sheet, to the output folder; rip nothing");
    GEN_OPT_ONE(opts_list, char *,  album_meta, "a", 1, 1, NULL, 0, 0,
                "Album metadata, key=value:key=value");
    GEN_OPT_ARR(opts_list, char *,  track_meta, "t", 0, 0, 198, 0, 0,
                "Track metadata as N=key=value:key=value (repeatable)");
    GEN_OPT_ONE(opts_list, char *,  release, "R", 1, 1, NULL, 0, 0,
                "MusicBrainz release: 1-based index or ID string");
    GEN_OPT_ONE(opts_list, char *,  disc, "c", 1, 1, NULL, 0, 0,
                "Multi-disc tag: disc/totaldiscs");
    GEN_OPT_ARR(opts_list, char *,  cover, "C", 0, 0, 32, 0, 0,
                "Cover art: title=path (or N=path per-track, repeatable)");
    GEN_OPT_ONE(opts_list, bool,    no_musicbrainz, "N", 0, 0, 0, 0, 0,
                "Disable MusicBrainz lookup");
    GEN_OPT_ONE(opts_list, bool,    no_accurip, "A", 0, 0, 0, 0, 0,
                "Disable AccurateRip database query and validation");
    GEN_OPT_ONE(opts_list, bool,    no_acoustid, "B", 0, 0, 0, 0, 0,
                "Disable AcoustID fingerprinting");
    /* Long-only for now: upstream gives it -k, which was --stall-secs here
     * until 2026-10-12. Every option this fork adds is long-only from that day
     * (CLAUDE.md, "Watching upstream"), so -k is now refused, and stays refused
     * for a release before it means anything else: an old `-k 10` must not
     * become an AcoustID key. tests/option_letters.py records the choice. */
    GEN_OPT_ONE(opts_list, char *,  acoustid_key, "", 1, 1, NULL, 0, 0,
                "AcoustID user API key, to submit fingerprints of verified rips; or set CYANRIP_ACOUSTID_KEY, which keeps the key out of the process list");
    GEN_OPT_ONE(opts_list, bool,    no_coverart_db, "U", 0, 0, 0, 0, 0,
                "Disable Cover art DB query and retrieval");
    GEN_OPT_ONE(opts_list, int32_t, cover_size, "m", 1, 1, -1, -1, 1200,
                "Cover art max size: 250, 500, 1200, or -1 for original");
    GEN_OPT_ONE(opts_list, bool,    no_coverart_embed, "G", 0, 0, 0, 0, 0,
                "Disable embedding of cover art images");

    GEN_OPT_SEC(opts_list, "Misc. options");
    GEN_OPT_ONE(opts_list, bool,    eject, "Q", 0, 0, 0, 0, 0,
                "Eject tray once successfully done");
    GEN_OPT_ONE(opts_list, bool,    find_offset, "f", 0, 0, 0, 0, 0,
                "Find drive offset (requires a disc with an AccurateRip entry)");
    GEN_OPT_ONE(opts_list, char *,  verify_log, "Y", 1, 1, NULL, 0, 0,
                "Verify a rip log's FUN512 checksum");

    {
        int r = GEN_OPT_PARSE(NULL, opts_list, argc, argv);
        /* From the environment when not on the command line, where any user
         * of the machine can read it in the process list (review C item 1.4) */
        if (!acoustid_key)
            acoustid_key = crip_acoustid_key_from_env();
        record_invocation(argc, argv_received, r < 0 ? crip_genopt_reading : argc,
                          acoustid_key);
        av_free(argv_received);
        if (r == -EAGAIN)
            return 0;
        if (r < 0)
            return CRIP_EXIT_USAGE;
    }

    /* genopt's own record, so --offset=6 counts as -s 6 does (S28) */
    for (int i = 0; i < opts_list_nb; i++)
        if (opts_list[i].name && !strcmp(opts_list[i].name, "offset"))
            offset_set = opts_list[i].present;

    if (verify_log) {
        /* One exit code per verdict, never a shared 1 (Platterpus ask 2). The
         * messages are unchanged and stay the human-facing answer; the code is
         * the machine-readable one, so a consumer no longer has to match our
         * wording to tell an incomplete record from a modified one.
         *
         * Every enumerator is listed with no `default:`, so adding a verdict
         * to CRIPLogVerify is a compile error here rather than a silent fall
         * through to some other verdict's code. The switch is exhaustive and
         * the `return 1` after it is unreachable in practice -- it is what a
         * value from outside the enum would get, which is the "we did not
         * reach a verdict" reading 1 already carries everywhere else. */
        int ec = 1;
        switch (cyanrip_verify_log(verify_log)) {
        case CRIP_LOG_VALID:
            cyanrip_log(NULL, 0, "Log \"%s\" checksum valid.\n", verify_log);
            return CRIP_LOG_EXIT_VALID;
        case CRIP_LOG_MISMATCH:
            cyanrip_log(NULL, 0, "Log \"%s\" checksum mismatch, "
                        "the file has been modified!\n", verify_log);
            ec = CRIP_LOG_EXIT_MISMATCH;
            break;
        case CRIP_LOG_TRAILING_DATA:
            cyanrip_log(NULL, 0, "Log \"%s\" has data after the checksum, "
                        "the file has been modified!\n", verify_log);
            ec = CRIP_LOG_EXIT_TRAILING_DATA;
            break;
        case CRIP_LOG_NO_CHECKSUM:
            cyanrip_log(NULL, 0, "No FUN512 checksum found in \"%s\"!\n",
                        verify_log);
            ec = CRIP_LOG_EXIT_NO_CHECKSUM;
            break;
        case CRIP_LOG_IO_ERROR:
            cyanrip_log(NULL, 0, "Couldn't read \"%s\"!\n", verify_log);
            ec = CRIP_LOG_EXIT_IO_ERROR;
            break;
        }
        return ec;
    }

    settings.offset = offset;
    settings.over_under_read_frames =
        (offset < 0 ? -1 : 1) *
        (int)ceilf(abs(offset) / (float)(CDIO_CD_FRAMESIZE_RAW >> 2));

    settings.max_retries                = retries;
    settings.cache_probe                = cache_probe;
    settings.consumer_id                = consumer;
    settings.prefer_disc_isrc           = prefer_disc_isrc;
    settings.prefer_ar_match            = prefer_accuraterip_match;
    settings.keep_every_read            = keep_every_read;
    settings.stop_track_file            = stop_track_file;
    settings.read_vendor_settings       = read_vendor_settings;
    settings.read_c2                    = read_c2;
    settings.lock_tray                  = lock_tray;
    settings.stop_disc_at_exit          = stop_disc_at_exit;
    settings.measure_accurate_stream    = measure_accurate_stream;
    settings.overwrite_existing         = overwrite_existing;
    settings.no_progress                = no_progress;
    crip_progress_off                   = no_progress;
    settings.reread_time_limit          = reread_time_limit;
    settings.reread_until_ar            = reread_until_accuraterip;
    /* Registers the atexit writer, so every route out of main() is covered
     * rather than the ones someone remembered to instrument. Messages are
     * recorded from process start regardless; this only decides whether they
     * are written anywhere. */
    crip_diag_enable(diagnostics);
    crip_stall_watchdog_config(stall_secs * 1000000LL, stall_secs * 1000000LL);
    settings.ripping_retries            = repeat_rips;
    settings.speed                      = speed;
    settings.bitrate                    = bitrate;
    settings.overread_leadinout         = overread;
    settings.decode_hdcd                = hdcd;
    settings.force_deemphasis           = force_deemphasis;
    settings.deemphasis                 = !no_deemphasis;
    settings.enable_replaygain          = !no_replaygain;
    settings.disable_data_tracks        = no_data_tracks;
    settings.disable_mb                 = no_musicbrainz;
    settings.disable_accurip            = no_accurip;
    settings.disable_acoustid           = no_acoustid;
    settings.acoustid_key               = acoustid_key;
    settings.disable_coverart_db        = no_coverart_db;
    settings.disable_coverart_embedding = no_coverart_embed;
    settings.print_info_only            = info;
    settings.generate_cue_only          = cue_only;
    settings.eject_on_success_rip       = eject;
    settings.folder_name_scheme         = folder_scheme;
    settings.track_name_scheme          = track_scheme;
    settings.log_name_scheme            = log_scheme;
    settings.cue_name_scheme            = cue_scheme;

    find_drive_offset_range = find_offset ? 6 : 0;
    album_metadata_ptr = album_meta;

    /* A limit on -Z's re-reads bounds nothing without -Z, so it is refused
     * rather than ignored (our round 36 lap 10 S11, accepted by Platterpus's
     * lap 11 S6). */
    if (reread_time_limit && !repeat_rips) {
        cyanrip_log(ctx, 0, "--reread-time-limit needs -Z: it limits -Z's re-reads, and without -Z there are none!\n");
        return CRIP_EXIT_USAGE;
    }

    /* Likewise an AccurateRip test of -Z's agreement: without -Z there is no
     * agreement to test (our round 38 lap 16 S13). */
    if (reread_until_accuraterip && !repeat_rips) {
        cyanrip_log(ctx, 0, "--reread-until-accuraterip needs -Z: it tests -Z's agreement against AccurateRip, and without -Z there is none!\n");
        return CRIP_EXIT_USAGE;
    }

    /* Likewise a folder for -Z's reads: without -Z each track is read once,
     * and that read is the output. An empty name would save every read in
     * the root directory. */
    if (keep_every_read && !repeat_rips) {
        cyanrip_log(ctx, 0, "--keep-every-read needs -Z: it saves -Z's reads, and without -Z there is one read, the output!\n");
        return CRIP_EXIT_USAGE;
    }
    if (keep_every_read && !*keep_every_read) {
        cyanrip_log(ctx, 0, "--keep-every-read needs a folder name, and was given an empty one!\n");
        return CRIP_EXIT_USAGE;
    }

    /* A file that is not there names no track, so an empty name would be
     * read as "stop nothing" for the whole rip, which nobody asked for */
    if (stop_track_file && !*stop_track_file) {
        cyanrip_log(ctx, 0, "--stop-track-file needs a file name, and was given an empty one!\n");
        return CRIP_EXIT_USAGE;
    }

    /* A vendor's settings go only into the record, so without one the query
     * would be sent to the drive for nothing. */
    /* Likewise the C2 pointers, which go only into the record (S17) */
    if (read_c2 && !diagnostics) {
        cyanrip_log(ctx, 0, "--read-c2 needs --diagnostics: the C2 pointers are kept only in the record!\n");
        return CRIP_EXIT_USAGE;
    }

    if (read_vendor_settings && !diagnostics) {
        cyanrip_log(ctx, 0, "--read-vendor-settings needs --diagnostics: the drive's answer is kept only in the record!\n");
        return CRIP_EXIT_USAGE;
    }

    /* The integers below that genopt does not parse are read wide and
     * range-checked before they are narrowed to an int. strtol() straight
     * into an int wrapped past INT_MAX, so -P 4294967296 ran at paranoia
     * none, -c 4294967297/4294967297 tagged disc 1 of 1, and -t or -p
     * 4294967297= meant track 1, each with exit 0. Each message prints the
     * value as read, so a refusal names the number the caller typed. */
    if (paranoia) {
        long long level;
        int whole = 1;
        if (!strcmp(paranoia, "none"))
            level = 0;
        else if (!strcmp(paranoia, "max"))
            level = crip_max_paranoia_level;
        else
            level = crip_parse_ll(paranoia, &whole);
        /* As genopt's own (S27): digits that are not a level are outside
         * the range, as typed, and anything else is not a whole number */
        const char *flag = genopt_typed(opts_list, opts_list_nb, "paranoia", "-P");
        const int digits = paranoia[0] &&
                           strspn(paranoia + (paranoia[0] == '-'), "0123456789") ==
                           strlen(paranoia + (paranoia[0] == '-')) &&
                           paranoia[paranoia[0] == '-'];
        if (!whole && !digits && strcmp(paranoia, "none") && strcmp(paranoia, "max")) {
            cyanrip_log(ctx, 0, "%s: \"%s\" is not a whole number. "
                        "See cyanrip --help.\n", flag, paranoia);
            return CRIP_EXIT_USAGE;
        }
        if (!whole || level < 0 || level > crip_max_paranoia_level) {
            cyanrip_log(ctx, 0, "%s: %s is outside 0 to %i. See cyanrip --help.\n",
                        flag, paranoia, crip_max_paranoia_level);
            return CRIP_EXIT_USAGE;
        }
        settings.paranoia_level = level;
    }

    switch (cover_size) {
    case -1:   settings.coverart_lookup_size = COVERART_LOOKUP_SIZE_ORIGINAL; break;
    case 250:  settings.coverart_lookup_size = COVERART_LOOKUP_SIZE_250;      break;
    case 500:  settings.coverart_lookup_size = COVERART_LOOKUP_SIZE_500;      break;
    case 1200: settings.coverart_lookup_size = COVERART_LOOKUP_SIZE_1200;     break;
    default:
        cyanrip_log(ctx, 0,
                    "Invalid max coverart size %i (must be 250, 500, 1200 or -1)\n",
                    cover_size);
        return CRIP_EXIT_USAGE;
    }

    if (sanitize) {
        if      (!strcmp(sanitize, "simple"))     settings.sanitize_method = CRIP_SANITIZE_SIMPLE;
        else if (!strcmp(sanitize, "os_simple"))  settings.sanitize_method = CRIP_SANITIZE_OS_SIMPLE;
        else if (!strcmp(sanitize, "unicode"))    settings.sanitize_method = CRIP_SANITIZE_UNICODE;
        else if (!strcmp(sanitize, "os_unicode")) settings.sanitize_method = CRIP_SANITIZE_OS_UNICODE;
        else {
            /* US-62 (our round 45 lap 1 S20 (4)): the values and the
             * parser's own ending, after the text Platterpus matches */
            cyanrip_log(ctx, 0, "Invalid sanitation method %s (simple, os_simple, "
                        "unicode or os_unicode)." GEN_OPT_ERROR_TAIL "\n", sanitize);
            return CRIP_EXIT_USAGE;
        }
    }

    if (release) {
        p = NULL;
        long long wide = strtoll(release, &p, 10);
        if (p != NULL && p[0] != ' ' && p[0] != '\0') {
            mb_release_str = release;
            mb_release_idx = -1;
        } else if (wide <= 0 || wide > INT_MAX) {
            cyanrip_log(ctx, 0, "Invalid release index %lli!\n", wide);
            return CRIP_EXIT_USAGE;
        } else {
            /* A number and a space read as the number, so -R "2 x" was
             * release 2; " 2" and "+2" were too. What an index's old reading
             * refused keeps its words above, as with -P (review C 2.2). */
            int whole;
            crip_parse_ll(release, &whole);
            if (!whole) {
                cyanrip_log(ctx, 0, "Invalid release index %s!\n", release);
                return CRIP_EXIT_USAGE;
            }
            mb_release_idx = wide;
        }
    }

    if (disc) {
        p = av_strtok(disc, "/", &p_save);
        /* A string of nothing but delimiters yields no token at all, so this
         * is NULL for "-c /" and strtol() then dereferences it. The second
         * av_strtok below has always been checked; the first never was.
         * And av_strtok skips a leading delimiter, so "-c /2" read the total
         * as the disc number and tagged disc 2 of nothing. */
        if (!p || disc[0] == '/') {
            cyanrip_log(ctx, 0, "Missing discnumber\n");
            return CRIP_EXIT_USAGE;
        }
        int whole;
        long long wide = crip_parse_ll(p, &whole);
        if (wide <= 0 || wide > INT_MAX) {
            cyanrip_log(ctx, 0, "Invalid discnumber %lli\n", wide);
            return CRIP_EXIT_USAGE;
        }
        if (!whole) {
            cyanrip_log(ctx, 0, "Invalid discnumber %s\n", p);
            return CRIP_EXIT_USAGE;
        }
        discnumber = wide;
        p = av_strtok(NULL, "/", &p_save);
        if (p) {
            wide = crip_parse_ll(p, &whole);
            if (wide <= 0 || wide > INT_MAX) {
                cyanrip_log(ctx, 0, "Invalid totaldiscs %lli\n", wide);
                return CRIP_EXIT_USAGE;
            }
            if (!whole) {
                cyanrip_log(ctx, 0, "Invalid totaldiscs %s\n", p);
                return CRIP_EXIT_USAGE;
            }
            totaldiscs = wide;
            if (discnumber > totaldiscs) {
                cyanrip_log(ctx, 0,
                            "discnumber %i is larger than totaldiscs %i\n",
                            discnumber, totaldiscs);
                return CRIP_EXIT_USAGE;
            }
        }
    }

    int nb_outputs = 0;
    while (nb_outputs < 32 && outputs[nb_outputs])
        nb_outputs++;
    if (nb_outputs > 0) {
        if (!strcmp(outputs[0], "help")) {
            cyanrip_log(ctx, 0, "Supported output codecs:\n");
            cyanrip_print_codecs();
            return 0;
        }
        settings.outputs_num = 0;
        for (int i = 0; i < nb_outputs; i++) {
            int res = cyanrip_validate_fmt(outputs[i]);
            if (res == -1) {
                cyanrip_log(ctx, 0, "%s: \"%s\" is not a format cyanrip writes; "
                            "-o help lists them. See cyanrip --help.\n",
                            genopt_typed(opts_list, opts_list_nb, "outputs", "-o"),
                            outputs[i]);
                return CRIP_EXIT_USAGE;
            }
            for (int k = 0; k < settings.outputs_num; k++) {
                if (settings.outputs[k] == res) {
                    cyanrip_log(ctx, 0, "Duplicated format \"%s\"\n", outputs[i]);
                    return CRIP_EXIT_USAGE;
                }
            }
            settings.outputs[settings.outputs_num++] = res;
        }
    }

    int nb_track_indices = genopt_nb_vals(opts_list, opts_list_nb, "tracks");
    if (nb_track_indices > 0) {
        settings.rip_indices_count = 0;
        for (int i = 0; i < nb_track_indices; i++) {
            int t = tracks[i];
            for (int k = 0; k < settings.rip_indices_count; k++) {
                if (settings.rip_indices[k] == t) {
                    cyanrip_log(ctx, 0, "Duplicated rip idx %i\n", t);
                    return CRIP_EXIT_USAGE;
                }
            }
            settings.rip_indices[settings.rip_indices_count++] = t;
        }
        qsort(settings.rip_indices, settings.rip_indices_count,
              sizeof(int), cmp_numbers);
    }

    /* The indices the CALLER gave -p, kept so they can be checked against the
     * disc once there is one.
     *
     * Not derivable from settings.pregap_action[] afterwards: cyanrip writes
     * into that array itself while setting tracks up -- including into slot
     * `number`, one past the track's own -- so a non-default slot does not
     * imply a user asked for it. Checking the array would have graded our own
     * writes as bad input.
     *
     * Why it needs checking at all: the bound below is `idx > 197`, a fixed
     * cap and not a disc-relative one, because -p is parsed before the TOC is
     * read. So `-p 99=drop` on a 2-track disc was accepted, exited 0, and the
     * directive went into a slot no track would ever read -- no message, no
     * exit code, no effect. Measured 2026-08-15 on a 3-track image: exit 0,
     * zero diagnostics. Reported by Platterpus (2026-08-14 hand-off §9), who
     * also noted -t rejects the same shape outright, so the two flags
     * disagreed about the same mistake. */
    int pregap_idx_seen[198];
    int nb_pregap_idx = 0;

    for (int i = 0; i < 198 && pregap[i]; i++) {
        p = av_strtok(pregap[i], "=", &p_save);
        /* Same shape as -c above: "-p =" tokenises to nothing. */
        if (!p) {
            cyanrip_log(ctx, 0, "Missing track idx for pregap\n");
            return CRIP_EXIT_USAGE;
        }
        int whole;
        long long wide = crip_parse_ll(p, &whole);
        if (wide < 1 || wide > 197) {
            cyanrip_log(ctx, 0, "Invalid track idx for pregap: %lli\n", wide);
            return CRIP_EXIT_USAGE;
        }
        if (!whole) {
            cyanrip_log(ctx, 0, "Invalid track idx for pregap: %s\n", p);
            return CRIP_EXIT_USAGE;
        }
        idx = wide;
        enum cyanrip_pregap_action act = CYANRIP_PREGAP_DEFAULT;
        p = av_strtok(NULL, "=", &p_save);
        if (!p) {
            cyanrip_log(ctx, 0, "Missing pregap action\n");
            return CRIP_EXIT_USAGE;
        }
        if      (!strncmp(p, "default", strlen("default"))) act = CYANRIP_PREGAP_DEFAULT;
        else if (!strncmp(p, "drop",    strlen("drop")))    act = CYANRIP_PREGAP_DROP;
        else if (!strncmp(p, "merge",   strlen("merge")))   act = CYANRIP_PREGAP_MERGE;
        else if (!strncmp(p, "track",   strlen("track")))   act = CYANRIP_PREGAP_TRACK;
        else {
            /* US-62, as -T's above */
            cyanrip_log(ctx, 0, "Invalid pregap action %s (default, drop, merge "
                        "or track)." GEN_OPT_ERROR_TAIL "\n", p);
            return CRIP_EXIT_USAGE;
        }
        settings.pregap_action[idx - 1] = act;
        pregap_idx_seen[nb_pregap_idx++] = idx;
    }

    for (int i = 0; i < 198 && track_meta[i]; i++)
        track_metadata_ptr[track_metadata_ptr_cnt++] = track_meta[i];

    for (int i = 0; i < 32 && cover[i]; i++) {
        /* Split on the first "=" only, paths may contain them */
        char *next = strchr(cover[i], '=');
        if (next)
            *next++ = '\0';
        p = cover[i];
        CRIPArt *dst = NULL;

        if (!next) {
            int have_front = 0;
            int have_back = 0;
            for (int k = 0; k < nb_cover_arts; k++) {
                if (!strcmp(cover_arts[k].title, "Front")) have_front = 1;
                if (!strcmp(cover_arts[k].title, "Back"))  have_back  = 1;
            }
            if (!have_front) {
                next = p;
                p = "Front";
            } else if (!have_back) {
                next = p;
                p = "Back";
            } else {
                cyanrip_log(ctx, 0,
                            "No cover art location specified for \"%s\"\n", p);
                return CRIP_EXIT_USAGE;
            }
        }

        if (crip_is_integer(p)) {
            long long wide = strtoll(p, NULL, 10);
            if (wide < 0 || wide > 198) {
                cyanrip_log(ctx, 0,
                            "Invalid track idx for cover art: %lli\n", wide);
                return CRIP_EXIT_USAGE;
            }
            idx = wide;
            for (int k = 0; k < nb_track_cover_arts; k++) {
                if (track_cover_arts_map[k] == idx) {
                    cyanrip_log(ctx, 0,
                                "Cover art already specified for track idx %i!\n",
                                idx);
                    return CRIP_EXIT_USAGE;
                }
            }
            track_cover_arts_map[nb_track_cover_arts] = idx;
            dst = &track_cover_arts[nb_track_cover_arts++];
            p = "title";
        } else {
            for (int k = 0; k < nb_cover_arts; k++) {
                if (!strcmp(cover_arts[k].title, p)) {
                    cyanrip_log(ctx, 0, "Cover art \"%s\" already specified!\n", p);
                    return CRIP_EXIT_USAGE;
                }
            }
            dst = &cover_arts[nb_cover_arts++];
            if (nb_cover_arts > 31) {
                cyanrip_log(ctx, 0, "Too many cover arts specified!\n");
                return CRIP_EXIT_USAGE;
            }
        }
        dst->source_url = next;
        dst->title = p;
    }


    if (settings.outputs_num > 1 && !strstr(settings.folder_name_scheme, "{format}")) {
        cyanrip_log(ctx, 0, "Directory name scheme must contain {format} with multiple output formats!\n");
        return CRIP_EXIT_USAGE;
    }

    if (settings.print_info_only && settings.generate_cue_only) {
        cyanrip_log(ctx, 0, "-J (only generate a CUE sheet) cannot be used with -I (only print info)!\n");
        return CRIP_EXIT_USAGE;
    }

    /* -Z N converges when N + 1 whole-track reads agree, the latest matching N
     * earlier ones, and -r stops re-reading after that many reads, counting
     * the first. So -r of N or less reads every track -r times and verifies
     * none, on any disc, and each value was in range on its own. Found in
     * round 29 lap 1 (S40); Platterpus refuses the same pair before it reaches
     * us. 64-bit, because -Z INT32_MAX + 1 does not fit an int. */
    if (settings.ripping_retries > 0 &&
        settings.max_retries <= settings.ripping_retries) {
        /* Each arm returns on its own, so the contract's fatal inventory
         * (P5) can see both messages: an `else` hides the first arm's exit
         * from its scan, and a consumer builds its error matcher from P5. */
        const long long need = (long long)settings.ripping_retries + 1;
        if (need <= INT32_MAX) {
            cyanrip_log(ctx, 0, "-Z %i can never converge with -r %i: it needs %lli reads "
                        "to agree, and -r %i never allows that many. Use -r %lli or more!\n",
                        settings.ripping_retries, settings.max_retries, need,
                        settings.max_retries, need);
            return CRIP_EXIT_USAGE;
        }
        cyanrip_log(ctx, 0, "-Z %i can never converge with -r %i: it needs %lli reads "
                    "to agree, more than any -r allows. Use a smaller -Z!\n",
                    settings.ripping_retries, settings.max_retries, need);
        return CRIP_EXIT_USAGE;
    }

    if (settings.generate_cue_only) {
        /* No audio is read or checksummed, and no files to embed art into */
        settings.disable_accurip = 1;
        settings.disable_coverart_db = 1;
    }

    if (find_drive_offset_range) {
        settings.disable_accurip = 0;
        settings.disable_mb = 1;
        settings.disable_coverart_db = 1;
        settings.offset = 0;
        settings.eject_on_success_rip = 0;
        cyanrip_log(ctx, 0, "Searching for the drive offset, with AccurateRip on and MusicBrainz and cover art off...\n");
    }

    /* Allocated here rather than with the rest of the settings, and the
     * position is the fix rather than an accident: twenty argument-validation
     * refusals return between the option table and this line, and every one of
     * them leaked it. Only cyanrip_ctx_end() frees dev_path, and none of those
     * paths reach it.
     *
     * Freeing on each refusal would work until the twenty-first is added.
     * Nothing between the option table and here reads dev_path, so allocating
     * after the last refusal cannot leak by construction. Found by running the
     * suite under ASAN, which aborts on the leak and so cannot be used at all
     * until it is gone. */
    /* --encoder-option, round 35 (our lap 7 S21, Platterpus's lap 8 S11).
     * Built here, after the last refusal above, for dev_path's reason below,
     * and tried on every chosen output's encoder before anything is opened,
     * so a key an encoder refuses ends the run in the encoder's own words
     * rather than at the first track. A key given twice keeps the last. */
    for (int i = 0; i < 32 && encoder_option[i]; i++) {
        const char *eq = strchr(encoder_option[i], '=');
        if (!eq || eq == encoder_option[i]) {
            cyanrip_log(ctx, 0, "Invalid encoder option \"%s\", must be key=value!\n",
                        encoder_option[i]);
            av_dict_free(&settings.encoder_opts);
            return CRIP_EXIT_USAGE;
        }
        char *key = av_strndup(encoder_option[i], eq - encoder_option[i]);
        if (!key || av_dict_set(&settings.encoder_opts, key, eq + 1,
                                AV_DICT_DONT_STRDUP_KEY) < 0) {
            cyanrip_log(ctx, 0, "Unable to store encoder option \"%s\"!\n",
                        encoder_option[i]);
            av_dict_free(&settings.encoder_opts);
            return CRIP_EXIT_FAILURE;
        }
    }
    if (settings.encoder_opts &&
        crip_check_encoder_options(settings.encoder_opts, settings.outputs,
                                   settings.outputs_num, settings.bitrate,
                                   settings.decode_hdcd) < 0) {
        av_dict_free(&settings.encoder_opts);
        return CRIP_EXIT_USAGE;
    }

    /* --diagnostics' path, after every argument is checked and before the
     * drive opens (UX F16: our round 42 lap 1 S18 and S19, which
     * Platterpus's lap 2 S11 accepted). It was found only at exit, after the
     * rip, and the run exited 0 with a line on stderr, which a write that
     * fails at the end still does (crip_diag_write()). Here nothing was read,
     * so it is refused as an argument is. The record is then not attempted,
     * which would only say the same thing again on stderr. */
    const int diag_err = crip_diag_check_path();
    if (diag_err) {
        cyanrip_log(ctx, 0, "Couldn't open diagnostics path \"%s\" for writing: %s! "
                    "Nothing was read; name a writable path, or leave out "
                    "--diagnostics.\n", diagnostics, strerror(diag_err));
        crip_diag_enable(NULL);
        av_dict_free(&settings.encoder_opts);
        return CRIP_EXIT_USAGE;
    }

    if (device)
        settings.dev_path = strdup(device);

    if (cyanrip_ctx_init(&ctx, &settings))
        return CRIP_EXIT_IOERR;

    /* Syntax errors would otherwise only come up mid-rip, for every path */
    const char *schemes[][2] = {
        { "directory", ctx->settings.folder_name_scheme },
        { "track",     ctx->settings.track_name_scheme  },
        { "log",       ctx->settings.log_name_scheme    },
        { "CUE",       ctx->settings.cue_name_scheme    },
    };
    for (int i = 0; i < FF_ARRAY_ELEMS(schemes); i++) {
        if (crip_check_scheme(ctx, schemes[i][1]) < 0) {
            cyanrip_log(ctx, 0, "Invalid %s naming scheme \"%s\"!\n",
                        schemes[i][0], schemes[i][1]);
            /* A refusal to start, so fatal_abort, as `Offset is unset!`
             * below: upstream counts it in total_error_count, which here is
             * `Ripping errors:`, and nothing failed to read. */
            fatal_abort = 1;
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }
    }

    if (!settings.offset && !offset_set && !settings.print_info_only &&
        !find_drive_offset_range && (ctx->rcap & CDIO_DRIVE_CAP_READ_ISRC) &&
        !crip_is_image_driver(ctx)) {
        cyanrip_log(ctx, 0, "Offset is unset! To continue with an offset of 0, run with -s 0!\n");
        /* F3, our round 44 lap 3 S21: the next step, after the line itself,
         * which is unchanged. */
        cyanrip_log(ctx, 0, "Find this drive's offset with -f, on a disc AccurateRip knows, then pass it with -s.\n");
        fatal_abort = 1;
        ctx->exit_class = CRIP_EXIT_USAGE;
        goto end;
    }

    /* Fill disc MCN */
    crip_fill_mcn(ctx);

    /* Fill discid */
    if (crip_fill_discid(ctx)) {
        crip_count_error(ctx, CRIP_ERR_DISC_ID, 1);
        goto end;
    }

    /* Read the disc's own CD-TEXT before anything that could mask it. The
     * fields are kept verbatim for the log either way; crip_cdtext_to_meta()
     * only fills tags nothing else has claimed, so MusicBrainz below and the
     * user's -a/-t further down still win. */
    crip_stall_wait_begin("the CD-TEXT read");
    crip_fill_cdtext(ctx);
    crip_stall_wait_end();
    crip_cdtext_to_meta(ctx);

    /* A disc that named itself in CD-TEXT does not get the "Unknown disc"
     * placeholder, nor the fourcc suffix that disambiguates placeholders --
     * same as when MusicBrainz supplies the title further down. */
    const int album_from_cdtext = !!dict_get(ctx->meta, "album");

    /* Default album title */
    av_dict_set(&ctx->meta, "album", "Unknown disc", AV_DICT_DONT_OVERWRITE);
    av_dict_set(&ctx->meta, "comment", "cyanrip "PROJECT_VERSION_STRING, 0);
    /* "CD", whatever -H says. -H is a request to DECODE, not a statement
     * about the disc, and this tag is written into every file's header
     * before a sample is read -- so it cannot wait for the hdcd filter's
     * `HDCD detected:` verdict, which is the line that reports HDCD. It was
     * `decode_hdcd ? "HDCD" : "CD"`, upstream's, and the round-26 real test
     * shows what that claims: `HDCD detected: no` above `media: HDCD` in the
     * same track block, on a disc that is not HDCD, in all eight filed P3
     * transcripts. Same shape as `(deemphasis applied)` printed from the
     * settings. "CD" is true of every disc cyanrip reads, an HDCD one
     * included. */
    av_dict_set(&ctx->meta, "media", "CD", 0);
    const char *barcode_id = dict_get(ctx->meta, "barcode");
    const char *mcn_id = dict_get(ctx->meta, "disc_mcn");
    const char *did_id = dict_get(ctx->meta, "musicbrainz_discid");

    if (!album_from_cdtext && (barcode_id || mcn_id || did_id)) {
        char fourcc_id[5] = { '0', '0', '0', '0', '\0' };
        const char *id = NULL;

        /* Try the barcode first */
        if (barcode_id)
            id = barcode_id;

        /* Try MCN */
        if (!id && mcn_id) {
            /* Check MCN is not all zeroes (this happens often) */
            for (int i = 0; i < strlen(mcn_id); i++) {
                if (mcn_id[i] != '0') {
                    id = mcn_id;
                    break;
                }
            }
        }

        /* Otherwise just grab the discid */
        if (!id)
            id = did_id;

        strncpy(fourcc_id, id, 4);
        for (int i = 0; i < 4; i++)
            fourcc_id[i] = av_toupper(fourcc_id[i]);

        av_dict_set(&ctx->meta, "album", " (", AV_DICT_APPEND);
        av_dict_set(&ctx->meta, "album", fourcc_id, AV_DICT_APPEND);
        av_dict_set(&ctx->meta, "album", ")", AV_DICT_APPEND);
    }

    /* Set default track title */
    for (int i = 0; i < ctx->nb_tracks; i++)
        av_dict_set(&ctx->meta, "title", "Unknown track", 0);

    /* Fill musicbrainz metadata. Neither way of stopping here is a ripping
     * error, since nothing was read (UX F2: our round 42 lap 1 S16 and S17,
     * which Platterpus's lap 2 S10 accepted). A disc MusicBrainz answered for
     * that the run cannot use without -a or -t, -N or -R is refused as an
     * argument is, at 64, as `Offset is unset!` is; a lookup that failed
     * exits 1. Each counted one in `Ripping errors:` and exited 1 until
     * `.36`. */
    const int mb_ret = crip_fill_metadata(ctx,
                                          !!album_metadata_ptr || track_metadata_ptr_cnt,
                                          mb_release_idx, mb_release_str, discnumber);
    if (mb_ret) {
        fatal_abort = 1;
        if (mb_ret == CRIP_MB_UNUSABLE)
            ctx->exit_class = CRIP_EXIT_USAGE;
        goto end;
    }

    /* Print this for easy access */
    if (ctx->settings.print_info_only && ctx->mb_submission_url) {
        cyanrip_log(ctx, 0, "MusicBrainz URL:\n%s\n", ctx->mb_submission_url);
        crip_print_qrcode(ctx->mb_submission_url);
    }

    /* Copy album cover arts */
    ctx->nb_cover_arts = nb_cover_arts;
    for (int i = 0; i < nb_cover_arts; i++) {
        ctx->cover_arts[i].source_url = av_strdup(cover_arts[i].source_url);
        av_dict_set(&ctx->cover_arts[i].meta, "title", cover_arts[i].title, 0);
    }

    /* Album cover art (down)loading, and DB quering */
    if (crip_fill_coverart(ctx, ctx->settings.print_info_only) < 0) {
        crip_count_error(ctx, CRIP_ERR_COVER_LOAD, 1);
        goto end;
    }

    /* Fill in accurip data */
    if (crip_fill_accurip(ctx)) {
        crip_count_error(ctx, CRIP_ERR_DISC_LOOKUP, 1);
        goto end;
    }

    if (find_drive_offset_range) {
        /* A SEARCH THAT FINDS NO OFFSET EXITS 1. It exited 0, so the code
         * did not say whether the search succeeded, and a caller had to read
         * the text. fatal_abort and not total_error_count, because nothing
         * failed to read and `Ripping errors:` must not claim it did. The
         * footer still says `offset search only`. By the operator's word of
         * 2026-10-05, with the `-f` row of the shared docs/seam-commands.md
         * section 7 moving in the same change. */
        if (search_for_drive_offset(ctx, find_drive_offset_range))
            fatal_abort = 1;
        ctx->not_a_rip = CRIP_OFFSET_SEARCH_ONLY;
        goto end;
    }

    if (mb_release_str && !dict_get(ctx->meta, "musicbrainz_albumid"))
        av_dict_set(&ctx->meta, "musicbrainz_albumid", mb_release_str, 0);

    if (discnumber)
        av_dict_set_int(&ctx->meta, "disc", discnumber, 0);

    if (totaldiscs)
        av_dict_set_int(&ctx->meta, "totaldiscs", totaldiscs, 0);

    /* Read user album metadata */
    if (album_metadata_ptr) {
        /* Fixup */
        char *esc = crip_escape_bare_quotes(album_metadata_ptr);
        char *copy = append_missing_keys(esc, "album=", "album_artist=");
        av_free(esc);
        if (!copy) {
            cyanrip_log(ctx, 0, "Error reading album tags: %s\n",
                        av_err2str(AVERROR(ENOMEM)));
            crip_count_error(ctx, CRIP_ERR_ALLOCATION, 1);
            goto end;
        }

        /* Parse */
        int err = av_dict_parse_string(&ctx->meta, copy, "=", ":", 0);
        av_free(copy);
        if (err) {
            cyanrip_log(ctx, 0, "Error reading album tags: %s\n",
                        av_err2str(err));
            crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }

        /* Fixup title tag mistake */
        const char *title = dict_get(ctx->meta, "title");
        const char *album = dict_get(ctx->meta, "album");
        if (title && !album) {
            av_dict_set(&ctx->meta, "album", title, 0);
            av_dict_set(&ctx->meta, "title", "", 0);
        }

        /* Populate artist tag if missing/unspecified */
        const char *album_artist = dict_get(ctx->meta, "album_artist");
        const char *artist = dict_get(ctx->meta, "artist");
        if (album_artist && !artist)
            av_dict_set(&ctx->meta, "artist", album_artist, 0);
        else if (artist && !album_artist)
            av_dict_set(&ctx->meta, "album_artist", artist, 0);
    }

    /* Create log file */
    /* Every -l index is checked here, before the log opens: the same
     * refusal came after the disc header, some 44 lines of it, and left
     * a log and a CUE sheet for a rip that never started (the UX review
     * of 2026-11-17, F17). The check in the rip loop below stays, as the
     * one that decides what is read. -J ignores -l, and still does. */
    if (!ctx->settings.generate_cue_only) {
        for (int i = 0; i < ctx->settings.rip_indices_count; i++) {
            int j = 0;
            while (j < ctx->nb_tracks &&
                   ctx->tracks[j].number != ctx->settings.rip_indices[i])
                j++;
            if (j >= ctx->nb_tracks) {
                cyanrip_log(ctx, 0, "Invalid rip index %i, list has %i tracks!\n",
                            ctx->settings.rip_indices[i], ctx->nb_tracks);
                fatal_abort = 1;
                ctx->exit_class = CRIP_EXIT_USAGE;
                goto end;
            }
        }
    }

    if (!ctx->settings.print_info_only) {
        /* These two returns used to be bare, bypassing `end:` entirely -- the
         * only two exits from this function that did. All twenty-four `goto
         * end` sites reach the teardown; these did not, so the context
         * allocated above was never freed and, far more to the point,
         * cyanrip_ctx_end() ALSO closes the drive
         * (cdio_cddap_close_no_free_cdio) and destroys the libcdio handle.
         * The failure paths on which the archival record could not be OPENED
         * were the ones that never closed the drive.
         *
         * `end:` emits the completion footer while rip_ran_to_completion is
         * still 0, so `goto end` ADDS a `Rip completed:  no (aborted...)` line
         * to a log that had none. That is contract surface, so it was held and
         * ANNOUNCED in round 15 lap 14 §5 item 1 rather than shipped -- and
         * Platterpus assented in their lap 15 §C3: their pattern is
         * `^Rip completed:\s+(?P<verdict>yes|no)`, which ignores the
         * parenthetical, so the added line costs them nothing. Announced
         * first, shipped second.
         *
         * The footer is the whole point. Round 14 found 24 `goto end` sites
         * that skipped it, producing a log with no `Ripping errors:`, no
         * `Read stalls:` and no `Rip completed:` -- which cyanrip_log_end()
         * then signed with a FUN512 as though it were whole. These two were
         * the last exits still doing that.
         *
         * fatal_abort, NOT total_error_count++. The exit code is
         * `(err_cnt || fatal_abort) ? 1 : 0`, and the first draft of this
         * change set neither -- so the footer appeared and the process exited
         * **0**, reporting success for a run that produced no audio. That is
         * strictly worse than the missing footer it was fixing. total_error_count
         * counts READ errors and this is an operational refusal to start, which
         * is the distinction `fatal_abort` exists to carry. */
        if (!ctx->settings.overwrite_existing && crip_refuse_overwrite_records(ctx)) {
            fatal_abort = 1;
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }
        if (!ctx->settings.generate_cue_only && cyanrip_log_init(ctx)) {
            fatal_abort = 1;
            goto end;
        }
        if (cyanrip_cue_init(ctx)) {
            fatal_abort = 1;
            goto end;
        }
    } else {
        cyanrip_log(ctx, 0, "Log(s) will be written to:\n");
        for (int f = 0; f < ctx->settings.outputs_num; f++) {
            char *logfile = crip_get_path(ctx, CRIP_PATH_LOG, 0,
                                          &crip_fmt_info[ctx->settings.outputs[f]],
                                          NULL);
            cyanrip_log(ctx, 0, "    %s\n", logfile);
            av_free(logfile);
        }
        cyanrip_log(ctx, 0, "CUE files will be written to:\n");
        for (int f = 0; f < ctx->settings.outputs_num; f++) {
            char *cuefile = crip_get_path(ctx, CRIP_PATH_CUE, 0,
                                          &crip_fmt_info[ctx->settings.outputs[f]],
                                          NULL);
            cyanrip_log(ctx, 0, "    %s\n", cuefile);
            av_free(cuefile);
        }
    }

    /* Read-only, before any track is ripped; before the header, which
     * prints what it found (crip_measure_accurate_stream()) */
    if (ctx->settings.measure_accurate_stream)
        crip_measure_accurate_stream(ctx);

    cyanrip_log_start_report(ctx);

    /* Read-only, before any track is ripped, so it cannot touch the audio.
     * Off unless asked for: it costs seconds of drive time. */
    /* Started BEFORE the cache probe, not after.
     *
     * The probe issues raw cdio_read_audio_sectors() calls, on hardware, on a
     * path that has never executed anywhere -- which makes it the single most
     * likely thing in this program to hang on a real drive. Starting the
     * watchdog after it meant the one read most able to wedge was the one read
     * with no liveness reporting at all. The probe brackets its own reads so
     * the heartbeat has something to report on.
     *
     * From here until the "end:" cleanup every other drive read goes through
     * cyanrip_read_frame(), including the -f offset search, which reads the
     * disc the same way and can stall the same way. */
    crip_stall_watchdog_start();

    if (ctx->settings.cache_probe) {
        int measured = 0;
        crip_probe_drive_cache(ctx, &measured);
    }

    if (!ctx->settings.print_info_only)
        cyanrip_cue_start(ctx);
    setup_track_offsets_and_report(ctx);

    copy_album_to_track_meta(ctx);

    /* Read user track metadata */
    /* Now the disc is known, re-check the -p indices against it. Same policy
     * and the same message shape as the -t check immediately below, so one
     * consumer matcher covers both and the two flags stop disagreeing about
     * an out-of-range track.
     *
     * Whether that policy should be fatal at all is a real question and is
     * deliberately NOT decided here: -t aborting a rip over a surplus tag has
     * measured cost (a 16-track disc, an 18-track MusicBrainz medium, two
     * seconds, nothing written). Changing it is a behavioural change to a
     * documented fatal path and belongs in a round, not in the commit that
     * closes the silent hole. Refusing is what -t already does; matching it is
     * the smaller claim. */
    for (int i = 0; i < nb_pregap_idx; i++) {
        int track_idx = 0;
        for (; track_idx < ctx->nb_tracks; track_idx++) {
            if (ctx->tracks[track_idx].number == pregap_idx_seen[i])
                break;
        }
        if (track_idx >= ctx->nb_tracks) {
            cyanrip_log(ctx, 0, "Invalid track number %i for pregap, list has "
                        "%i tracks!\n", pregap_idx_seen[i], ctx->nb_tracks);
            crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }
    }

    for (int i = 0; i < track_metadata_ptr_cnt; i++) {
        if (!track_metadata_ptr[i])
            continue;

        char *end = NULL;
        long long u_nb = strtoll(track_metadata_ptr[i], &end, 10);

        /* Verify all indices */
        int track_idx = 0;
        for (; track_idx < ctx->nb_tracks; track_idx++) {
            if (ctx->tracks[track_idx].number == u_nb)
                break;
        }
        if (track_idx >= ctx->nb_tracks) {
            cyanrip_log(ctx, 0, "Invalid track number %lli, list has %i tracks!\n",
                        u_nb, ctx->nb_tracks);
            crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }
        /* strtoll() skipped a leading space or '+', so " 2=" and "+2=" were
         * track 2; refused as typed, after the reading above, as -P is */
        if (!av_isdigit(track_metadata_ptr[i][0])) {
            cyanrip_log(ctx, 0, "Invalid track number %.*s, list has %i tracks!\n",
                        (int)(end - track_metadata_ptr[i]), track_metadata_ptr[i],
                        ctx->nb_tracks);
            crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }

        /* Check the equal sign is actually there before stepping past it.
         * "-t 12" leaves end on the terminator, so the step below walked off
         * the end of the argv string and append_missing_keys() then copied
         * whatever followed it in memory into this track's metadata -- which
         * reaches the tags, the log and the cue. Found by Platterpus in
         * round 7 lap 31. */
        if (*end != '=') {
            cyanrip_log(ctx, 0, "Missing \"=\" in track metadata \"%s\"\n",
                        track_metadata_ptr[i]);
            crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }

        end += 1; /* Move past equal sign */

        /* Fixup */
        char *esc = crip_escape_bare_quotes(end);
        char *copy = append_missing_keys(esc, "title=", "artist=");
        av_free(esc);
        if (!copy) {
            cyanrip_log(ctx, 0, "Error reading track tags: %s\n",
                        av_err2str(AVERROR(ENOMEM)));
            crip_count_error(ctx, CRIP_ERR_ALLOCATION, 1);
            goto end;
        }

        /* Parse */
        int err = av_dict_parse_string(&ctx->tracks[track_idx].meta,
                                       copy, "=", ":", 0);
        av_free(copy);
        if (err) {
            cyanrip_log(ctx, 0, "Error reading track tags: %s\n",
                        av_err2str(err));
            crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }
    }

    /* After every tag a name can use is set, and before anything else is
     * logged, so the block follows Pregap searches: as our round 37 lap 1 S7
     * placed it */
    crip_log_short_names(ctx);

    /* S33's second stage: every name a track or a cover art takes is known
     * now, and no track has been read */
    if (!ctx->settings.print_info_only && !ctx->settings.generate_cue_only &&
        (crip_refuse_shared_names(ctx) ||
         (!ctx->settings.overwrite_existing && crip_refuse_overwrite_files(ctx)))) {
        fatal_abort = 1;
        ctx->exit_class = CRIP_EXIT_USAGE;
        goto end;
    }

    /* Only generate the CUE sheet, print it, and exit */
    if (ctx->settings.generate_cue_only) {
        for (int i = 0; i < ctx->nb_tracks; i++) {
            cyanrip_track *t = &ctx->tracks[i];
            track_read_extra(ctx, t); /* ISRC and preemphasis flags */
            cyanrip_cue_track(ctx, t);
        }

        /* Print it to the terminal too. The log files were never
         * opened in this mode, so this only goes to stdout. */
        if (ctx->cuefile[0]) {
            char line[4096];
            cyanrip_log(ctx, 0, "\n");
            rewind(ctx->cuefile[0]);
            while (fgets(line, sizeof(line), ctx->cuefile[0])) {
                const size_t n = strcspn(line, "\n");
                if (line[n] == '\n')
                    cyanrip_log(ctx, 0, "%.*s\n", (int)n, line);
                else
                    cyanrip_log(ctx, 0, "%s", line);
            }
        }

        ctx->not_a_rip = CRIP_CUE_SHEET_ONLY;
        goto end;
    }

    /* Copy track cover arts */
    for (int i = 0; i < nb_track_cover_arts; i++) {
        idx = track_cover_arts_map[i];
        int track_idx = 0;
        for (; track_idx < ctx->nb_tracks; track_idx++) {
            if (ctx->tracks[track_idx].number == idx)
                break;
        }
        if (track_idx >= ctx->nb_tracks) {
            cyanrip_log(ctx, 0, "Invalid track number %i, list has %i tracks!\n",
                        idx, ctx->nb_tracks);
            crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
            ctx->exit_class = CRIP_EXIT_USAGE;
            goto end;
        }
        ctx->tracks[track_idx].art.source_url = av_strdup(track_cover_arts[i].source_url);
        av_dict_set(&ctx->tracks[track_idx].art.meta, "title", "Front", 0);
    }

    /* Track cover art (down)loading */
    if (crip_fill_track_coverart(ctx, ctx->settings.print_info_only) < 0) {
        crip_count_error(ctx, CRIP_ERR_COVER_LOAD, 1);
        goto end;
    }

    if (crip_refuse_unheld_covers(ctx)) {
        crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
        ctx->exit_class = CRIP_EXIT_USAGE;
        goto end;
    }

    /* Write non-track cover arts */
    if (ctx->nb_cover_arts) {
        cyanrip_log(ctx, 0, "Cover art destination(s):\n");
        for (int f = 0; f < ctx->settings.outputs_num; f++) {
            for (int i = 0; i < ctx->nb_cover_arts; i++) {
                char *file = crip_get_path(ctx, CRIP_PATH_COVERART, 0,
                                           &crip_fmt_info[ctx->settings.outputs[f]],
                                           &ctx->cover_arts[i]);
                cyanrip_log(ctx, 0, "    %s\n", file);
                av_free(file);

                if (!ctx->settings.print_info_only) {
                    int err = crip_save_art(ctx, &ctx->cover_arts[i],
                                            &crip_fmt_info[ctx->settings.outputs[f]]);
                    if (err && ctx->overwrite_refused) {
                        fatal_abort = 1;
                        ctx->exit_class = CRIP_EXIT_USAGE;
                        goto end;
                    }
                    if (err) {
                        crip_count_error(ctx, CRIP_ERR_COVER_WRITE, 1);
                        goto end;
                    }
                }
            }
        }
        cyanrip_log(ctx, 0, "\n");
    }

    cyanrip_log(ctx, 0, "Tracks:\n");
    if (ctx->settings.rip_indices_count == -1) {
        ctx->frames_to_read = ctx->duration_frames;

        if (ctx->settings.disable_data_tracks)
            for (int i = 0; i < ctx->nb_tracks; i++)
                if (ctx->tracks[i].track_is_data)
                    ctx->frames_to_read -= ctx->tracks[i].frames;

        if (!ctx->settings.print_info_only && !crip_begin_album_loudness(ctx)) {
            fatal_abort = 1;
            goto end;
        }

        for (int i = 0; i < ctx->nb_tracks; i++) {
            cyanrip_track *t = &ctx->tracks[i];
            if (ctx->settings.print_info_only) {
                cyanrip_log(ctx, 0, "Track %i info:\n", t->number);
                track_read_extra(ctx, t);
                cyanrip_log_track_end(ctx, t);

                const int changed = get_media_changed(ctx);
                if (changed > 0) {
                    cyanrip_log(ctx, 0, "Drive media changed, stopping!\n");
                    ctx->exit_class = CRIP_EXIT_IOERR;
                    break;
                } else if (changed < 0) {
                    cyanrip_log(ctx, 0, "Drive media change query failed (libcdio error %i): the drive stopped answering, so nothing more is read; stopping!\n", changed);
                    ctx->exit_class = CRIP_EXIT_IOERR;
                    break;
                }
            } else {
                /* Initialize, unless the track is data, which is never
                 * decoded or encoded */
                if (!t->track_is_data) {
                    /* Read ISRC and the preemphasis flags before creating
                     * the decoder, which needs them to decide on deemphasis */
                    track_read_extra(ctx, t);

                    int ret = cyanrip_create_dec_ctx(ctx, &t->dec_ctx, t);
                    if (ret < 0) {
                        cyanrip_log(ctx, 0, "Error initializing decoder: %s\n", av_err2str(ret));
                        crip_count_error(ctx, CRIP_ERR_DECODER_SETUP, 1);
                        goto end;
                    }

                    for (int j = 0; j < ctx->settings.outputs_num; j++) {
                        ret = cyanrip_init_track_encoding(ctx, &t->enc_ctx[j], t,
                                                          ctx->settings.outputs[j]);
                        if (ret < 0 && ctx->overwrite_refused) {
                            fatal_abort = 1;
                            ctx->exit_class = CRIP_EXIT_USAGE;
                            goto end;
                        }
                        if (ret < 0) {
                            cyanrip_log(ctx, 0, "Error initializing encoder: %s\n", av_err2str(ret));
                            crip_count_error(ctx, CRIP_ERR_ENCODER_SETUP, 1);
                            goto end;
                        }
                    }
                }

                /* A failed track ABORTS, as it does when -l lists the
                 * tracks. This loop broke out instead, fell through to the
                 * one assignment of rip_ran_to_completion below, and the
                 * footer said `Rip completed:  yes (0 of 2 tracks)` over a
                 * run that exited 1, where the -l loop says `aborted`. Found
                 * in round 30 by the -Z spool's refusal; reached by any
                 * failed track, a changed medium included. */
                int rip_ret = cyanrip_rip_track(ctx, t);
                if (rip_ret && ctx->overwrite_refused) {
                    fatal_abort = 1;
                    ctx->exit_class = CRIP_EXIT_USAGE;
                    goto end;
                }
                if (rip_ret) {
                    cyanrip_log(ctx, 0, "Error ripping: %s\n", av_err2str(rip_ret));
                    fatal_abort = 1;
                    goto end;
                }
            }

            if (quit_now)
                break;
        }

        if (!ctx->settings.print_info_only) {
            crip_wait_files(ctx, NULL);
            cyanrip_finalize_ebur128(ctx, 1);
        }

        if (ctx->separate_writeout &&
            !ctx->settings.print_info_only) {
            if (ctx->settings.enable_replaygain)
                crip_replaygain_meta_album(ctx);
            crip_acoustid_finish(ctx);

            crip_ask_final_files(ctx);
        }
    } else {
        for (int i = 0; i < ctx->settings.rip_indices_count; i++) {
            idx = ctx->settings.rip_indices[i];

            /* Verify all indices */
            int j = 0;
            for (; j < ctx->nb_tracks; j++) {
                if (ctx->tracks[j].number == idx)
                    break;
            }
            if (j >= ctx->nb_tracks) {
                cyanrip_log(ctx, 0, "Invalid rip index %i, list has %i tracks!\n",
                            idx, ctx->nb_tracks);
                crip_count_error(ctx, CRIP_ERR_ARGUMENT, 1);
                ctx->exit_class = CRIP_EXIT_USAGE;
                goto end;
            }

            if (!ctx->tracks[j].track_is_data || !ctx->settings.disable_data_tracks)
                ctx->frames_to_read += ctx->tracks[j].frames;
        }

        /**
         * Print-only mode, if requested.
         */
        if (ctx->settings.print_info_only) {
            for (int i = 0; i < ctx->settings.rip_indices_count; i++) {
                idx = ctx->settings.rip_indices[i];

                int j = 0;
                for (; j < ctx->nb_tracks; j++) {
                    if (ctx->tracks[j].number == idx)
                        break;
                }

                cyanrip_track *t = &ctx->tracks[j];

                cyanrip_log(ctx, 0, "Track %i info:\n", t->number);
                track_read_extra(ctx, t);
                cyanrip_log_track_end(ctx, t);

                const int changed = get_media_changed(ctx);
                if (changed > 0) {
                    cyanrip_log(ctx, 0, "Drive media changed, stopping!\n");
                    ctx->exit_class = CRIP_EXIT_IOERR;
                    break;
                } else if (changed < 0) {
                    cyanrip_log(ctx, 0, "Drive media change query failed (libcdio error %i): the drive stopped answering, so nothing more is read; stopping!\n", changed);
                    ctx->exit_class = CRIP_EXIT_IOERR;
                    break;
                }
            }

            goto end;
        }

        if (!crip_begin_album_loudness(ctx)) {
            fatal_abort = 1;
            goto end;
        }

        /**
         * Rip tracks.
         */
        for (int i = 0; i < ctx->settings.rip_indices_count; i++) {
            idx = ctx->settings.rip_indices[i];

            int j = 0;
            for (; j < ctx->nb_tracks; j++) {
                if (ctx->tracks[j].number == idx)
                    break;
            }

            cyanrip_track *t = &ctx->tracks[j];

            /* Initialize, unless the track is data, which is never
             * decoded or encoded */
            int ret = 0;
            if (!t->track_is_data) {
                /* Read ISRC and the preemphasis flags before creating
                 * the decoder, which needs them to decide on deemphasis */
                track_read_extra(ctx, t);

                ret = cyanrip_create_dec_ctx(ctx, &t->dec_ctx, t);
                if (ret < 0) {
                    cyanrip_log(ctx, 0, "Error initializing decoder: %s\n", av_err2str(ret));
                    crip_count_error(ctx, CRIP_ERR_DECODER_SETUP, 1);
                    goto end;
                }

                for (j = 0; j < ctx->settings.outputs_num; j++) {
                    ret = cyanrip_init_track_encoding(ctx, &t->enc_ctx[j], t,
                                                      ctx->settings.outputs[j]);
                    if (ret < 0 && ctx->overwrite_refused) {
                        fatal_abort = 1;
                        ctx->exit_class = CRIP_EXIT_USAGE;
                        goto end;
                    }
                    if (ret < 0) {
                        cyanrip_log(ctx, 0, "Error initializing encoder: %s\n", av_err2str(ret));
                        crip_count_error(ctx, CRIP_ERR_ENCODER_SETUP, 1);
                        goto end;
                    }
                }
            }

            /* Rip */
            ret = cyanrip_rip_track(ctx, t);
            if (ret < 0 && ctx->overwrite_refused) {
                fatal_abort = 1;
                ctx->exit_class = CRIP_EXIT_USAGE;
                goto end;
            }
            if (ret < 0) {
                cyanrip_log(ctx, 0, "Error ripping: %s\n", av_err2str(ret));
                fatal_abort = 1;
                goto end;
            }

            if (quit_now)
                break;
        }

        crip_wait_files(ctx, NULL);
        cyanrip_finalize_ebur128(ctx, 1);

        if (ctx->separate_writeout) {
            if (ctx->settings.enable_replaygain)
                crip_replaygain_meta_album(ctx);
            crip_acoustid_finish(ctx);

            crip_ask_final_files(ctx);
        }
    }

    /* The ONE place the rip loop falls out normally. Every other route to
     * `end:` is a `goto`, so this single assignment tells the footer below
     * whether the run finished or aborted -- see the field's declaration. */
    ctx->rip_ran_to_completion = 1;
end:
    /* No more disc reads past this point; join before anything else so the
     * watchdog cannot print into the middle of the final report. */
    crip_stall_watchdog_end();

    /* THE COMPLETION FOOTER, AND IT IS INSIDE `end:` ON PURPOSE.
     *
     * It used to sit immediately ABOVE this label, so only the fall-through
     * path reached it -- and there are TWENTY-FOUR `goto end` sites in this
     * function, every one of which jumped straight past it. A run that took any
     * of them wrote a log with no `Ripping errors:`, no `Read stalls:`, no
     * `Rip completed:` and no `Interrupted at:` -- and then `cyanrip_log_end()`
     * below signed that truncated body with a FUN512 as though it were whole.
     *
     * Found on hardware, round 14: Platterpus cancelled a rip mid-track and
     * their library audit reported *"the ripper's completion footer is absent
     * -- the log was cut off"* on BOTH cancelled rips in their library. Every
     * image test passed throughout, because `sc_interrupt()`'s signal arrives
     * where the loop breaks and falls through rather than where anything jumps.
     *
     * Placed AFTER the watchdog join for the reason the comment above gives. */

    /* Wait for the encoders to finish and collect their status */
    for (int i = 0; i < ctx->nb_tracks; i++)
        for (int j = 0; j < ctx->settings.outputs_num; j++)
            cyanrip_wait_track_encoding(ctx->tracks[i].enc_ctx[j]);
    for (int i = 0; i < ctx->nb_tracks; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        int had_encoder = 0;
        for (int j = 0; j < ctx->settings.outputs_num; j++) {
            /* Read BEFORE the join: cyanrip_end_track_encoding() frees the
             * context and NULLs the pointer, so asking afterwards would report
             * every track as never encoded. */
            if (t->enc_ctx[j])
                had_encoder = 1;
            if (cyanrip_end_track_encoding(&t->enc_ctx[j]) < 0) {
                crip_count_error(ctx, CRIP_ERR_ENCODER, 1);
                /* WHICH track, not just how many -- the same ask that put
                 * `Interrupted at:` in the footer. Without this the count is a
                 * disc-level total and a reader holding the log cannot tell
                 * which files are untrustworthy, which is the only question
                 * they have. */
                t->encode_failures++;
                /* And WHICH FILE, for the footer's `not written whole:`. */
                t->encode_failed_outputs |= 1u << j;
            }
        }
        t->had_encoder = had_encoder;
        if (t->final_failures)
            crip_count_error(ctx, CRIP_ERR_FINAL_TAGS, t->final_failures);
    }

    /* THE FOOTER IS NOW BELOW THE ENCODER LOOP, AND THAT IS THE CHANGE.
     *
     * It sat above the loop deliberately, and the comment said why: so that
     * `Ripping errors:` counted "exactly what it counted before -- moving it
     * below would silently fold encoder failures into a contract line". The
     * reasoning was right about the risk and wrong about which way it pointed.
     * What the old placement actually produced, demonstrated rather than
     * argued in `sc_encode_failure_reaches_the_log()` -- named
     * `sc_encode_failure_is_absent_from_the_log()` when this comment was
     * written, and renamed in the same round the failure stopped being absent.
     * Cap every write at 32 KiB, and the muxer's trailer write fails, the
     * failure IS caught, `-j` records ripping_errors 2, the process exits 1
     * -- and the log says
     * `Ripping errors: 0` and `Rip completed:  yes`, over a 32768-byte file
     * whose intact form is 253742.
     *
     * TWO RECORDS OF ONE RUN, DISAGREEING, AND THE HUMAN-READABLE ONE WRONG.
     * The log is the archival record: it is the one that outlives the exit
     * code, and a consumer that reads only the log was being told a truncated
     * rip was clean. `Error writing trailer: File too large!` was in the same
     * file six lines above the zero, so the rule that every failure prints a
     * diagnosable line held -- what failed is that no FIELD reflected it, and a
     * parser grades fields.
     *
     * The move is not a drive-by reword: `Ripping errors:` is a P2 contract
     * line, it was announced in round 20 §5.4, and Platterpus confirmed in
     * round 20 lap 2 §F that they parse it -- `_take_rip_errors` turns 0 into
     * `health_status = "No errors occurred"`, the string their EAC-compatible
     * export writes. So the old behaviour stamped "No errors occurred" onto an
     * archival artifact for a rip that lost data.
     *
     * Still inside `end:`, so the round-14 property is untouched: all
     * twenty-four `goto end` sites still reach it. */
    ctx->paranoia_skips = paranoia_status[PARANOIA_CB_SKIP];

    /* .38: the drive's declarations at exit, then --stop-disc-at-exit,
     * whose line goes in the log before its footer */
    crip_read_exit_declarations(ctx);
    crip_speed_at_exit(ctx);
    crip_stop_disc_at_exit(ctx);
    crip_read_lock_at_exit(ctx);

    if (!ctx->settings.print_info_only)
        cyanrip_log_finish_report(ctx);

    /* Each names the file that lost text, and a run that lost any is not a
     * success (review C item 1.3) */
    const int lost_writes = cyanrip_log_end(ctx) + cyanrip_cue_end(ctx);

    int err_cnt = ctx->total_error_count;
    const int exit_class = ctx->exit_class;

    /* Before the context is freed: the diagnostics file is written from
     * atexit, long after this pointer is invalid, so it must own its copy. */
    crip_diag_snapshot(ctx);

    cyanrip_ctx_end(&ctx);

    /* total_error_count counts *read* errors. An operational abort -- a refusal
     * to start, a rip that failed outright -- increments nothing, so before
     * this every diagnosed abort printed its reason and then exited 0. A
     * consumer checking the exit code saw success on a run that produced no
     * audio. Our own contract flagged `goto end` as the class that could not be
     * classified from control flow and needed a run to settle it; this is that
     * run.
     *
     * {0, 1} was Platterpus's standing requirement 3 until their round 35
     * lap 8 S9 asked for classes, and this is where they are chosen. A run a
     * signal stopped exits 128 plus the signal, as a shell reports one: its
     * footer has just said `interrupted by` that signal, and the code agrees
     * with it. A second signal's forced quit (on_quit_signal()) writes no
     * footer and keeps 1. Otherwise the class a failure set where it happened,
     * and the generic 1 for any failure without one. */
    if (quit_now && quit_signal > 0)
        return CRIP_EXIT_SIGNAL_BASE + quit_signal;
    if (exit_class)
        return exit_class;
    return (err_cnt || fatal_abort || lost_writes) ? CRIP_EXIT_FAILURE : 0;
}

/* main() is a wrapper so that the exit code reaches the diagnostics record
 * from *every* route out, not the ones someone remembered to instrument.
 * cyanrip_run() refuses in a dozen places before a logfile exists, and those
 * are precisely the runs whose only record is this file. */
int main(int argc, char **argv)
{
    /* Find -j before genopt runs, so a run that refuses *during* argument
     * parsing still leaves a record -- that refusal writes no logfile either,
     * so without this it is a non-zero exit with nothing on disk explaining
     * it. Deliberately a scan and not a parse: it must not change which
     * arguments are accepted, only when the sink becomes known. genopt takes
     * a value after its flag or, since .37, after `--diagnostics=`, and
     * nothing after `--`, so those two forms up to `--` are the whole grammar.
     * cyanrip_run() calls crip_diag_enable() again with genopt's value.
     *
     * TAKE THE LAST --diagnostics, NOT THE FIRST: GENOPT TAKES THE LAST. This
     * loop used to `break` on the first one while genopt kept the last, so a
     * repeated -j armed two different sinks and WHICH FILE GOT THE RECORD
     * DEPENDED ON WHEN THE PROCESS DIED: before genopt, the first path; after
     * it, the second. The pre-pass exists precisely for deaths in that
     * window, so the disagreement was worst exactly where it mattered.
     *
     * Measured in Platterpus's 2026-09-07 hardware run, whose rig-check
     * passed `-j <probe>` while their argv builder appended its own
     * `-j cyanrip-diagnostics.json`. The record was written -- to the second
     * path -- and their check watched the first, reporting that cyanrip
     * "wrote no -j diagnostics record". It had. Nothing on either side could
     * see which file won, because nothing said. */
    const char *diag_arg = NULL;
    int diag_given = 0;
    for (int i = 1; i < argc && strcmp(argv[i], "--"); i++) {
        if (!strcmp(argv[i], "--diagnostics") && i + 1 < argc) {
            diag_arg = argv[++i];
            diag_given++;
        } else if (!strncmp(argv[i], "--diagnostics=", strlen("--diagnostics="))) {
            /* the `--name=value` form genopt takes since .37 (S28) */
            diag_arg = argv[i] + strlen("--diagnostics=");
            diag_given++;
        }
    }
    if (diag_arg)
        crip_diag_enable(diag_arg);

    /* Not an error: appending a default -j to a caller-supplied one is a
     * reasonable thing for a front-end to do, and refusing would break a
     * working consumer to punish a duplicate. But a silently discarded sink
     * is a file somebody is watching that will never appear, so say which one
     * won. Emitted after crip_diag_enable() so the record carries it too. */
    if (diag_given > 1)
        cyanrip_log(NULL, 0, "--diagnostics given %i times; the diagnostics "
                    "record goes to the last one: \"%s\"\n", diag_given,
                    diag_arg);

    int rc = cyanrip_run(argc, argv);

    /* stdout carries every line the log does, and is what a caller without
     * the log reads, so a write to it that failed is a lost one too (review C
     * item 1.3). stderr, as the diagnostics record's own failures are named. */
    int out_err = cyanrip_log_stdout_error();
    errno = 0;
    if (fflush(stdout) == EOF && !out_err)
        out_err = errno ? errno : EIO;
    if (ferror(stdout) && !out_err)
        out_err = EIO;
    if (out_err) {
        fprintf(stderr, "Unable to write to stdout: %s!\n", strerror(out_err));
        if (!rc)
            rc = CRIP_EXIT_FAILURE;
    }

    crip_diag_set_exit(rc);
    return rc;
}

#ifdef HAVE_WMAIN
int wmain(int argc, wchar_t *argv[])
{
    char *argstr_flat, **win32_argv_utf8 = NULL;
    int i, ret, buffsize = 0, offset = 0;

    /* determine the UTF-8 buffer size (including NULL-termination symbols) */
    for (i = 0; i < argc; i++)
        buffsize += WideCharToMultiByte(CP_UTF8, 0, argv[i], -1,
                                        NULL, 0, NULL, NULL);

    win32_argv_utf8 = av_mallocz(sizeof(char *) * (argc + 1) + buffsize);
    argstr_flat     = (char *)win32_argv_utf8 + sizeof(char *) * (argc + 1);

    for (i = 0; i < argc; i++) {
        win32_argv_utf8[i] = &argstr_flat[offset];
        offset += WideCharToMultiByte(CP_UTF8, 0, argv[i], -1,
                                      &argstr_flat[offset],
                                      buffsize - offset, NULL, NULL);
    }
    win32_argv_utf8[i] = NULL;

    ret = main(argc, win32_argv_utf8);

    av_free(win32_argv_utf8);
    return ret;
}
#endif
