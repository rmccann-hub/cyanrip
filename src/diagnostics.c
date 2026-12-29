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

/* The machine-readable record. See diagnostics.h for what it is for.
 *
 * Two decisions in here are worth reading before changing anything.
 *
 * 1. NO SEVERITY IS CLAIMED. cyanrip_log() carries no severity argument -- its
 *    `verbose` parameter is unused throughout -- so this module has no way to
 *    know whether a message is a failure, a warning or progress. The tempting
 *    fix is to classify by wording, and this repository has already shipped
 *    that defect once: the provider contract's fatal inventory was filtered by
 *    a list of opening words, so every differently-worded fatal message
 *    vanished from a document that presented itself as derived. Messages are
 *    therefore recorded in order and left unclassified, and the file says so in
 *    a field rather than leaving a consumer to assume. The structured facts
 *    beside them -- exit code, error counts, stall statistics, per-track
 *    completion -- are the things actually known, and they are what a consumer
 *    should judge a rip by.
 *
 * 2. PROGRESS IS COLLAPSED BY MODELLING THE TERMINAL, NOT BY MATCHING TEXT.
 *    The rip loop rewrites one line thousands of times with a leading '\r'.
 *    Recording each rewrite would bury the file in noise, but deciding which
 *    messages are "progress" from their content is the same guess as (1). So
 *    this keeps one line buffer and does what a terminal does: '\r' discards
 *    the line being built, '\n' commits it. What survives is exactly what a
 *    person watching would have been left looking at, and no knowledge of any
 *    message's wording is involved.
 */

#include "diagnostics.h"
#include "cyanrip_main.h"
#include "stall_watchdog.h"
#include "cache_probe.h"
#include "version.h"
#include "handshake_state.h"
#include "cdtext.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <inttypes.h>
#include <time.h>
#ifndef _WIN32
#include <sys/utsname.h>
#endif
#include <libavutil/mem.h>
#include <libavutil/bprint.h>
#include <libavutil/time.h>

/* Bounded so a long rip cannot grow this without limit. Overflow is counted
 * and reported rather than silently discarded: a diagnostics file that quietly
 * drops the message explaining a failure is worse than no file.
 *
 * HEAD *AND* TAIL, not head alone. The first version kept the first 20000 lines
 * and dropped everything after, which is the same sentence above inverted: **a
 * tool's fatal message is the last thing it prints**, so a head-only cap
 * discards precisely the line that explains the failure while
 * `messages_dropped` still makes the record look accounted for. Platterpus
 * found this by reading the design rather than the file (round 7 lap 11 §D),
 * and it is their mitigation for our stdout that they were describing.
 *
 * The two halves are separate fields rather than one array with an elision
 * marker in it. A synthetic "--- N elided ---" string sitting among real
 * messages would be a line the program never printed, in the record of what the
 * program printed. */
#define DIAG_MAX_HEAD 10000
#define DIAG_MAX_TAIL 10000
#define DIAG_MAX_LINE 8192

static const char *diag_path;
/* Room for "YYYY-MM-DDTHH:MM:SS+HH:MM" and its NUL, with slack. */
static char diag_started_at[40];
static int diag_written;
static int diag_registered;

static char **diag_lines;
static int diag_nb_lines;
static int diag_dropped_lines;

/* Ring of the most recent lines, once the head is full. diag_tail_next is where
 * the next one goes; diag_tail_count saturates at DIAG_MAX_TAIL. */
static char *diag_tail[DIAG_MAX_TAIL];
static int diag_tail_next;
static int diag_tail_count;

static char diag_cur[DIAG_MAX_LINE];
static size_t diag_cur_len;
static int diag_cur_truncated;

static int diag_exit_code = -1;
static int diag_have_exit;

/* The structured snapshot. `have` distinguishes "no disc was ever opened" from
 * "zero tracks", which are different claims. */
static int diag_have_snapshot;
static int snap_nb_tracks;
static int snap_nb_cd_tracks;
static int snap_tracks_completed;
static uint64_t snap_ripping_errors;
static uint64_t snap_paranoia_skips;
static char *snap_device;
static char *snap_consumer;
static int snap_paranoia_level;
static int snap_max_retries;
static int snap_offset;
static int snap_ripping_retries;
static char **snap_track_state;
static int snap_nb_track_state;
/* Built at snapshot time, as the track lines are: the record is written from
 * atexit, after the context and its dictionaries are gone. */
static char *snap_cdtext;
static int snap_offset_search;
static char *snap_drive_declared;
static int snap_offset_samples;
static int snap_offset_confidence;
static char *snap_stop_disc;

/* .38's clock (crip_diag_note_open()): the drive's open, by the monotonic
 * clock and the wall clock, and the first audio read asked of the cdda
 * layer after it */
static int64_t diag_open_mono_us = -1;
static int64_t diag_open_wall_us;
static int diag_first_read_seen;
static int32_t diag_first_read_lsn;
static int64_t diag_first_read_ms;
static int64_t diag_first_read_wall_us;

static void diag_json_str(AVBPrint *b, const char *s);

static void diag_json_str_or_null(AVBPrint *b, const char *s)
{
    if (s)
        diag_json_str(b, s);
    else
        av_bprintf(b, "null");
}

/* One CD-TEXT block as a JSON object: every key cyanrip reads, in libcdio's
 * order, null where nothing was read -- so the key set is the list in
 * cdtext.c and not whatever this disc carried (round 32, Platterpus's lap 2
 * S8). The values are verbatim, the same strings the log prints. */
static void diag_cdtext_fields(AVBPrint *b, const AVDictionary *d)
{
    const char *key;
    for (int i = 0; (key = crip_cdtext_key(i)); i++) {
        const AVDictionaryEntry *e = d ? av_dict_get(d, key, NULL, 0) : NULL;
        av_bprintf(b, "%s", i ? "," : "");
        diag_json_str(b, key);
        av_bprintf(b, ":");
        diag_json_str_or_null(b, e ? e->value : NULL);
    }
}

static void diag_commit_line(void)
{
    if (!diag_cur_len && !diag_cur_truncated)
        return;

    if (diag_nb_lines < DIAG_MAX_HEAD) {
        char **grown = av_realloc_array(diag_lines, diag_nb_lines + 1,
                                        sizeof(*diag_lines));
        if (!grown) {
            diag_dropped_lines++;
        } else {
            diag_lines = grown;
            diag_lines[diag_nb_lines] = av_strdup(diag_cur);
            if (diag_lines[diag_nb_lines])
                diag_nb_lines++;
            else
                diag_dropped_lines++;
        }
    } else {
        /* Past the head: keep the newest, so the last thing said survives.
         * Whatever this evicts is what "dropped" counts. */
        char *copy = av_strdup(diag_cur);
        if (!copy) {
            diag_dropped_lines++;
        } else {
            if (diag_tail[diag_tail_next]) {
                av_freep(&diag_tail[diag_tail_next]);
                diag_dropped_lines++;
            }
            diag_tail[diag_tail_next] = copy;
            diag_tail_next = (diag_tail_next + 1) % DIAG_MAX_TAIL;
            if (diag_tail_count < DIAG_MAX_TAIL)
                diag_tail_count++;
        }
    }

    diag_cur[0] = '\0';
    diag_cur_len = 0;
    diag_cur_truncated = 0;
}

/* One character through the terminal model. */
static void diag_feed(char c)
{
    if (c == '\r') {
        /* The line just built is about to be overwritten on screen, so it was
         * never something a reader saw. Drop it. */
        diag_cur[0] = '\0';
        diag_cur_len = 0;
        diag_cur_truncated = 0;
        return;
    }

    if (c == '\n') {
        diag_commit_line();
        return;
    }

    if (diag_cur_len + 1 >= sizeof(diag_cur)) {
        diag_cur_truncated = 1;
        return;
    }

    diag_cur[diag_cur_len++] = c;
    diag_cur[diag_cur_len] = '\0';
}

void crip_diag_record(const char *format, va_list args)
{
    char buf[DIAG_MAX_LINE];
    va_list copy;
    va_copy(copy, args);
    const int n = vsnprintf(buf, sizeof(buf), format, copy);
    va_end(copy);

    if (n < 0)
        return;

    crip_diag_record_text(buf, (size_t)n);
}

void crip_diag_record_text(const char *text, size_t len)
{
    if (len > DIAG_MAX_LINE - 1)
        len = DIAG_MAX_LINE - 1;
    for (size_t i = 0; i < len; i++)
        diag_feed(text[i]);
}

int crip_diag_enabled(void)
{
    return !!diag_path;
}

void crip_diag_enable(const char *path)
{
    diag_path = path;
    if (path && !diag_registered) {
        /* TWO INSTANTS, CAPTURED AT TWO TIMES, BECAUSE THEY ARE TWO AGES.
         * This record is written from atexit, so a single timestamp taken
         * there would name when the process ENDED and a reader would take it
         * for when the rip HAPPENED. Event time and processing time are
         * independent, and collapsing them is the exact failure this project
         * already found in its own log -- a superseded track's creation_time
         * describing the read that was thrown away.
         *
         * The record's reason to exist is the runs that open NO LOGFILE AT
         * ALL. Until now such a run carried no wall clock anywhere: the file
         * could say what happened and never when. Round 15 lap 14 §5 item 7
         * named this half and fixed only the other one -- the two log lines --
         * which is why it is called out rather than folded in.
         *
         * Captured HERE rather than in main() because -j is what creates the
         * record; a start time recorded for a run that writes no record is a
         * measurement with nowhere to go. -j is found by a pre-pass before
         * genopt, so this still runs before any ripping. */
        crip_iso8601_now(diag_started_at, sizeof(diag_started_at));
        atexit(crip_diag_write);
        diag_registered = 1;
    }
}

/* UX F16: our round 42 lap 1 S19, which Platterpus's lap 2 S11 accepted,
 * amending their round 36 lap 15 S7 for the open only. A path that cannot be
 * opened was found only at exit, after the rip, so a run that could never
 * keep its record read the disc first. Asked here, before the drive opens.
 *
 * Opened to append, so a record already there is untouched, and created only
 * where nothing is, with O_EXCL, so a file this removes is one it made. A link
 * to nothing fails both opens, and is opened as the write at exit opens it,
 * through the link; the empty file that makes is left for that write. */
int crip_diag_check_path(void)
{
    if (!diag_path)
        return 0;

    errno = 0;
    int fd = open(diag_path, O_WRONLY | O_APPEND);
    if (fd >= 0) {
        close(fd);
        return 0;
    }
    if (errno != ENOENT)
        return errno ? errno : EIO;

    errno = 0;
    fd = open(diag_path, O_WRONLY | O_CREAT | O_EXCL, 0666);
    if (fd >= 0) {
        close(fd);
        unlink(diag_path);
        return 0;
    }
    if (errno != EEXIST)
        return errno ? errno : EIO;

    errno = 0;
    FILE *f = fopen(diag_path, "ab");
    if (!f)
        return errno ? errno : EIO;
    fclose(f);
    return 0;
}

/* Head and tail, for the reason the message list keeps both: a cap that
 * keeps only the first entries loses exactly the ones at a track's end, and
 * a run of errors there is what a damaged disc's last track looks like.
 * Platterpus's round 35 lap 8 S8 asked for it in those words. Storage is
 * taken on the first position, so a clean track costs nothing. */
void crip_error_pos_add(cyanrip_track *t, long lsn, int kind)
{
    if (!t->error_pos) {
        t->error_pos = av_calloc(2 * CRIP_ERROR_POS_HALF, sizeof(*t->error_pos));
        if (!t->error_pos) {
            t->error_pos_dropped++;
            return;
        }
    }

    const CRIPErrorPos e = { .lsn = (lsn_t)lsn, .kind = kind };
    if (t->nb_error_pos_head < CRIP_ERROR_POS_HALF) {
        t->error_pos[t->nb_error_pos_head++] = e;
        return;
    }

    /* Past the head: a ring of the newest. What it overwrites is what
     * "dropped" counts. */
    if (t->nb_error_pos_tail == CRIP_ERROR_POS_HALF)
        t->error_pos_dropped++;
    else
        t->nb_error_pos_tail++;
    t->error_pos[CRIP_ERROR_POS_HALF + t->error_pos_tail_next] = e;
    t->error_pos_tail_next = (t->error_pos_tail_next + 1) % CRIP_ERROR_POS_HALF;
}

void crip_error_pos_free(cyanrip_track *t)
{
    av_freep(&t->error_pos);
    t->nb_error_pos_head = t->nb_error_pos_tail = t->error_pos_tail_next = 0;
    t->error_pos_dropped = 0;
}

/* The same head and tail as crip_error_pos_add(), for the same reason. */
void crip_failed_read_add(cyanrip_track *t, const CRIPFailedRead *e)
{
    if (!t->failed_reads) {
        t->failed_reads = av_calloc(2 * CRIP_FAILED_READS_HALF,
                                    sizeof(*t->failed_reads));
        if (!t->failed_reads) {
            t->failed_reads_dropped++;
            return;
        }
    }

    if (t->nb_failed_reads_head < CRIP_FAILED_READS_HALF) {
        t->failed_reads[t->nb_failed_reads_head++] = *e;
        return;
    }

    if (t->nb_failed_reads_tail == CRIP_FAILED_READS_HALF)
        t->failed_reads_dropped++;
    else
        t->nb_failed_reads_tail++;
    t->failed_reads[CRIP_FAILED_READS_HALF + t->failed_reads_tail_next] = *e;
    t->failed_reads_tail_next = (t->failed_reads_tail_next + 1) % CRIP_FAILED_READS_HALF;
}

/* Kept while there is room: the first CRIP_C2_READS_MAX reads, each with the
 * first CRIP_C2_FLAGGED_MAX offsets of the `kept` given; the rest counted */
void crip_c2_read_add(cyanrip_track *t, int32_t lsn, long sectors,
                      const uint32_t *offsets, int kept, uint32_t nb_flagged)
{
    if (!t->c2_reads)
        t->c2_reads = av_calloc(CRIP_C2_READS_MAX, sizeof(*t->c2_reads));
    if (!t->c2_reads || t->nb_c2_reads >= CRIP_C2_READS_MAX) {
        t->c2_reads_dropped++;
        return;
    }
    CRIPC2Read *e = &t->c2_reads[t->nb_c2_reads];
    kept = FFMIN(kept, CRIP_C2_FLAGGED_MAX);
    e->flagged = av_malloc_array(FFMAX(kept, 1), sizeof(*e->flagged));
    if (!e->flagged) {
        t->c2_reads_dropped++;
        return;
    }
    memcpy(e->flagged, offsets, kept * sizeof(*offsets));
    e->lsn = lsn;
    e->sectors = sectors;
    e->nb_kept = kept;
    e->nb_flagged = nb_flagged;
    crip_diag_clock(&e->ms, &e->wall_us);
    t->nb_c2_reads++;
}

void crip_c2_refused_add(cyanrip_track *t, int32_t lsn, long sectors)
{
    if (!t->c2_refusals)
        t->c2_refusals = av_calloc(CRIP_C2_READS_MAX, sizeof(*t->c2_refusals));
    if (!t->c2_refusals || t->nb_c2_refusals >= CRIP_C2_READS_MAX)
        return;
    CRIPC2Refused *e = &t->c2_refusals[t->nb_c2_refusals++];
    e->lsn = lsn;
    e->sectors = sectors;
    crip_diag_clock(&e->ms, &e->wall_us);
}

void crip_diag_note_open(void)
{
    diag_open_mono_us = av_gettime_relative();
    diag_open_wall_us = av_gettime();
    diag_first_read_seen = 0;
}

void crip_diag_clock(int64_t *ms_since_open, int64_t *wall_us)
{
    /* Before the open there is nothing a read could be, nor a time to count
     * from: both unknown, which the record writes as null */
    if (diag_open_mono_us < 0) {
        *ms_since_open = -1;
        *wall_us = 0;
        return;
    }
    *ms_since_open = (av_gettime_relative() - diag_open_mono_us) / 1000;
    *wall_us = av_gettime();
}

void crip_diag_note_cdda_read(int32_t lsn)
{
    if (diag_first_read_seen)
        return;
    diag_first_read_seen = 1;
    diag_first_read_lsn = lsn;
    crip_diag_clock(&diag_first_read_ms, &diag_first_read_wall_us);
}

/* An instant as ISO 8601 in UTC to the millisecond, `2026-12-08T09:30:59.123Z`,
 * quoted, or null when it cannot be converted. gmtime(), as utils.h's
 * crip_iso8601_utc() explains. */
static void diag_utc(AVBPrint *b, int64_t wall_us)
{
    const time_t s = (time_t)(wall_us / 1000000);
    const struct tm *t = gmtime(&s);
    char buf[32];
    if (wall_us <= 0 || !t || !strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%S", t)) {
        av_bprintf(b, "null");
        return;
    }
    av_bprintf(b, "\"%s.%03iZ\"", buf, (int)(wall_us / 1000 % 1000));
}

/* `"ms_since_open":N,"utc":"..."`, each null where it is not known */
static void diag_when(AVBPrint *b, int64_t ms, int64_t wall_us)
{
    if (ms < 0)
        av_bprintf(b, "\"ms_since_open\":null,\"utc\":");
    else
        av_bprintf(b, "\"ms_since_open\":%" PRId64 ",\"utc\":", ms);
    diag_utc(b, wall_us);
}

void crip_c2_reads_free(cyanrip_track *t)
{
    for (int i = 0; i < t->nb_c2_reads; i++)
        av_free(t->c2_reads[i].flagged);
    av_freep(&t->c2_reads);
    t->nb_c2_reads = 0;
    t->c2_reads_dropped = t->c2_refused_reads = 0;
    av_freep(&t->c2_refusals);
    t->nb_c2_refusals = 0;
}

void crip_failed_reads_free(cyanrip_track *t)
{
    av_freep(&t->failed_reads);
    t->nb_failed_reads_head = t->nb_failed_reads_tail = 0;
    t->failed_reads_tail_next = 0;
    t->failed_reads_dropped = 0;
}

/* One failed read. The sense data is written as the bytes libcdio returned,
 * in hex, and its sense key, ASC and ASCQ are read from it where
 * crip_sense_codes() can; otherwise the three are null and the bytes are
 * still there. Nothing here says what a
 * sense means: the record reports what the drive answered, not a verdict. */
static void diag_failed_read_entry(AVBPrint *b, const CRIPFailedRead *e, int first)
{
    av_bprintf(b, "%s{\"lsn\":%i,\"sectors\":%li,", first ? "" : ",",
               (int)e->lsn, e->sectors);
    diag_when(b, e->ms, e->wall_us);
    av_bprintf(b, ",\"sense\":");
    if (e->sense_state != CRIP_SENSE_PRESENT) {
        av_bprintf(b, "null,\"sense_reason\":");
        diag_json_str(b, e->sense_state == CRIP_SENSE_NONE ?
                         "libcdio returned none" : "not read on this platform");
        av_bprintf(b, "}");
        return;
    }

    av_bprintf(b, "\"");
    for (int k = 0; k < e->sense_len; k++)
        av_bprintf(b, "%02x", e->sense[k]);
    av_bprintf(b, "\"");

    int key, asc, ascq;
    if (!crip_sense_codes(e->sense, e->sense_len, &key, &asc, &ascq))
        av_bprintf(b, ",\"sense_key\":null,\"asc\":null,\"ascq\":null}");
    else
        av_bprintf(b, ",\"sense_key\":%i,\"asc\":%i,\"ascq\":%i}", key, asc, ascq);
}

static void diag_error_pos_entry(AVBPrint *b, const CRIPErrorPos *e, int first)
{
    av_bprintf(b, "%s{\"lsn\":%i,\"kind\":\"%s\"}", first ? "" : ",",
               (int)e->lsn,
               e->kind == CRIP_ERROR_POS_SKIP ? "skip" : "read_error");
}

/* The log's per-track counter names, every one, in its order, 0 where
 * nothing was counted, so the key set is fixed rather than whatever this
 * track happened to need. */
static const char *const diag_paranoia_keys[PARANOIA_CB_FINISHED + 1] = {
    [PARANOIA_CB_READ]          = "READ",
    [PARANOIA_CB_VERIFY]        = "VERIFY",
    [PARANOIA_CB_FIXUP_EDGE]    = "FIXUP_EDGE",
    [PARANOIA_CB_FIXUP_ATOM]    = "FIXUP_ATOM",
    [PARANOIA_CB_SCRATCH]       = "SCRATCH",
    [PARANOIA_CB_REPAIR]        = "REPAIR",
    [PARANOIA_CB_SKIP]          = "SKIP",
    [PARANOIA_CB_DRIFT]         = "DRIFT",
    [PARANOIA_CB_BACKOFF]       = "BACKOFF",
    [PARANOIA_CB_OVERLAP]       = "OVERLAP",
    [PARANOIA_CB_FIXUP_DROPPED] = "FIXUP_DROPPED",
    [PARANOIA_CB_FIXUP_DUPED]   = "FIXUP_DUPED",
    [PARANOIA_CB_READERR]       = "READERR",
    [PARANOIA_CB_CACHEERR]      = "CACHEERR",
    [PARANOIA_CB_WROTE]         = "WROTE",
    [PARANOIA_CB_FINISHED]      = "FINISHED",
};

void crip_diag_set_exit(int code)
{
    diag_exit_code = code;
    diag_have_exit = 1;
}

/* One reply as the drive answered it: answered, the whole length its header
 * declares, whether that is more than was kept, and the bytes kept, as
 * uppercase hex from the first; the last three null where it did not
 * answer. */
static void diag_reply(AVBPrint *b, const CripReply *r)
{
    av_bprintf(b, "\"answered\":%s,", r->answered ? "true" : "false");
    if (!r->answered) {
        av_bprintf(b, "\"length\":null,\"truncated\":null,\"bytes\":null");
        return;
    }
    const int kept = r->nb_bytes < (int)sizeof(r->bytes) ? r->nb_bytes
                                                         : (int)sizeof(r->bytes);
    av_bprintf(b, "\"length\":%i,\"truncated\":%s,\"bytes\":\"", r->length,
               r->length > kept ? "true" : "false");
    for (int i = 0; i < kept; i++)
        av_bprintf(b, "%02X", r->bytes[i]);
    av_bprintf(b, "\"");
}

static const char *diag_tri(enum CripTriState t)
{
    return t == CRIP_YES ? "\"supported\"" : t == CRIP_NO ? "\"unsupported\""
                                                          : "\"not determined\"";
}

/* --read-vendor-settings (drive_caps.h): whether it was asked for; the table
 * row the drive's INQUIRY vendor matched, with its source and command, null
 * for none; the reply as for every other command; and, for Pioneer's
 * settings block, PureRead read from it: whether the block passed its own
 * shape check, support as supported, unsupported or not determined, and the
 * mode where it is supported, null otherwise; a block that fails its shape
 * check leaves support not determined (crip_pioneer_f4_decode()). A row is
 * set only as its query is sent, so a drive no row names was sent nothing,
 * and everything after "requested" is null. */
static void diag_vendor_settings(AVBPrint *b, const cyanrip_ctx *ctx)
{
    const CripVendorQuery *q = ctx->drive_vendor_query;
    av_bprintf(b, "{\"requested\":%s,",
               ctx->settings.read_vendor_settings ? "true" : "false");
    if (!q) {
        av_bprintf(b, "\"query\":null,\"source\":null,\"cdb\":null,"
                      "\"answered\":null,\"length\":null,\"truncated\":null,"
                      "\"bytes\":null,\"pureread\":null}");
        return;
    }
    av_bprintf(b, "\"query\":");
    diag_json_str(b, q->id);
    av_bprintf(b, ",\"source\":");
    diag_json_str(b, q->source);
    av_bprintf(b, ",\"cdb\":\"");
    for (size_t i = 0; i < sizeof(q->cdb); i++)
        av_bprintf(b, "%02X", q->cdb[i]);
    av_bprintf(b, "\",");
    diag_reply(b, &ctx->drive_vendor);
    if (!ctx->drive_vendor.answered || strcmp(q->id, "pioneer-f4")) {
        av_bprintf(b, ",\"pureread\":null}");
        return;
    }
    CripPureRead p;
    crip_pioneer_f4_decode(ctx->drive_vendor.bytes, ctx->drive_vendor.nb_bytes, &p);
    av_bprintf(b, ",\"pureread\":{\"block_valid\":%s,\"support\":%s,\"mode\":",
               p.block_valid ? "true" : "false",
               diag_tri(p.supported));
    if (p.supported == CRIP_YES)
        av_bprintf(b, "\"%s\"}}", p.mode ? p.mode : "not determined");
    else
        av_bprintf(b, "null}}");
}

/* GET PERFORMANCE's nominal read performance (/14, for +platterpus.33;
 * drive_caps.h): null where it was not asked, because the drive did not
 * open; otherwise the reply as for every other command, and its descriptors
 * read from it, each a start and end LBA with the kilobytes of 1000 bytes per
 * second the drive declares there, null where it did not answer or the reply
 * cannot hold the 8-byte header. What the drive says, not what it did. */
static void diag_read_performance(AVBPrint *b, const CripReply *r)
{
    if (!r->asked) {
        av_bprintf(b, "null");
        return;
    }
    av_bprintf(b, "{");
    diag_reply(b, r);
    CripPerformance d[CRIP_PERFORMANCE_DESCRIPTORS];
    const int n = r->answered ? crip_performance_take(r->bytes, r->nb_bytes, d,
                                                      CRIP_PERFORMANCE_DESCRIPTORS)
                              : -1;
    if (n < 0) {
        av_bprintf(b, ",\"descriptors\":null}");
        return;
    }
    av_bprintf(b, ",\"descriptors\":[");
    for (int i = 0; i < n && i < CRIP_PERFORMANCE_DESCRIPTORS; i++)
        av_bprintf(b, "%s{\"start_lba\":%u,\"start_kb_per_s\":%u,"
                      "\"end_lba\":%u,\"end_kb_per_s\":%u}", i ? "," : "",
                   (unsigned)d[i].start_lba, (unsigned)d[i].start_kb_per_s,
                   (unsigned)d[i].end_lba, (unsigned)d[i].end_kb_per_s);
    av_bprintf(b, "]}");
}

/* A reply as an object, or null where it was not asked */
static void diag_reply_obj(AVBPrint *b, const CripReply *r)
{
    if (!r->asked) {
        av_bprintf(b, "null");
        return;
    }
    av_bprintf(b, "{");
    diag_reply(b, r);
    av_bprintf(b, "}");
}

static void diag_msf(AVBPrint *b, const uint8_t *msf)
{
    av_bprintf(b, "\"%02u:%02u:%02u\"", msf[0], msf[1], msf[2]);
}

/* /16, the ATIP (drive_caps.h): the reply, and its disc type and two times
 * where the reply holds them, null otherwise */
static void diag_atip(AVBPrint *b, const CripReply *r)
{
    CripAtip a;
    if (!r->asked) {
        av_bprintf(b, "null");
        return;
    }
    av_bprintf(b, "{");
    diag_reply(b, r);
    if (r->answered && crip_atip_decode(r->bytes, r->nb_bytes, &a)) {
        av_bprintf(b, ",\"disc_type\":\"%s\",\"lead_in_start\":", a.cd_rw ? "CD-RW" : "CD-R");
        diag_msf(b, a.lead_in);
        av_bprintf(b, ",\"last_lead_out_start\":");
        diag_msf(b, a.last_lead_out);
    } else {
        av_bprintf(b, ",\"disc_type\":null,\"lead_in_start\":null,"
                      "\"last_lead_out_start\":null");
    }
    av_bprintf(b, "}");
}

/* /16: the Temperature log page as answered, and its degrees, null where
 * it gives none */
static void diag_temperature(AVBPrint *b, const CripReply *r)
{
    if (!r->asked) {
        av_bprintf(b, "null");
        return;
    }
    av_bprintf(b, "{");
    diag_reply(b, r);
    const int c = r->answered ? crip_log_temperature(r->bytes, r->nb_bytes) : -1;
    if (c < 0)
        av_bprintf(b, ",\"celsius\":null}");
    else
        av_bprintf(b, ",\"celsius\":%i}", c);
}

/* /16: the power management event as answered, and its status's name */
static void diag_power(AVBPrint *b, const CripReply *r)
{
    if (!r->asked) {
        av_bprintf(b, "null");
        return;
    }
    av_bprintf(b, "{");
    diag_reply(b, r);
    const char *s = r->answered ? crip_power_status(r->bytes, r->nb_bytes) : NULL;
    av_bprintf(b, ",\"status\":");
    diag_json_str_or_null(b, s);
    av_bprintf(b, "}");
}

/* WHAT THE DRIVE DECLARES, asked in full and kept as it answered
 * (drive_caps.h; /13, for +platterpus.30): its INQUIRY, its GET
 * CONFIGURATION for every feature, the CD Read feature (001Eh) found in that
 * reply with its current bit and byte 4's DAP, C2 Flags and CD-Text bits,
 * null where the reply held none, MODE SENSE (10) for every page under
 * each page control, and from /14 GET PERFORMANCE's read performance. A
 * drive may refuse one, often the saved values, which
 * is kept as not answered. Declarations, not measurements: nothing here says
 * what the drive does, and nothing was written to it. */
static void diag_drive_declared(AVBPrint *b, const cyanrip_ctx *ctx)
{
    static const char *const controls[4] = { "current", "changeable",
                                             "default", "saved" };
    CripDeclared f = { 0 };
    if (ctx->drive_configuration.answered)
        crip_feature_take(ctx->drive_configuration.bytes,
                          ctx->drive_configuration.nb_bytes,
                          CRIP_FEATURE_CD_READ, &f);

    av_bprintf(b, "{\n    \"inquiry\": {");
    diag_reply(b, &ctx->drive_inquiry);
    av_bprintf(b, "},\n    \"configuration\": {");
    diag_reply(b, &ctx->drive_configuration);
    av_bprintf(b, "},\n    \"cd_read_feature\": {\"found\":%s,",
               f.found ? "true" : "false");
    if (f.found && f.nb_bytes >= 5) {
        av_bprintf(b, "\"bytes\":\"");
        for (int i = 0; i < f.nb_bytes; i++)
            av_bprintf(b, "%02X", f.bytes[i]);
        av_bprintf(b, "\",\"current\":%s,\"dap\":%s,\"c2_flags\":%s,\"cd_text\":%s},",
                   f.bytes[2] & 0x01 ? "true" : "false",
                   f.bytes[4] & 0x80 ? "true" : "false",
                   f.bytes[4] & 0x02 ? "true" : "false",
                   f.bytes[4] & 0x01 ? "true" : "false");
    } else {
        av_bprintf(b, "\"bytes\":null,\"current\":null,\"dap\":null,"
                      "\"c2_flags\":null,\"cd_text\":null},");
    }
    av_bprintf(b, "\n    \"mode_sense_all_pages\": [");
    for (int pc = 0; pc < 4; pc++) {
        av_bprintf(b, "%s\n      {\"page_control\":\"%s\",", pc ? "," : "",
                   controls[pc]);
        diag_reply(b, &ctx->drive_mode_pages[pc]);
        av_bprintf(b, "}");
    }
    av_bprintf(b, "\n    ],\n    \"read_performance\": ");
    diag_read_performance(b, &ctx->drive_performance);
    av_bprintf(b, ",\n    \"vendor_settings\": ");
    diag_vendor_settings(b, ctx);

    /* /16 (our round 45 lap 1 S11 and S13): the ATIP at open; the log
     * pages the drive supports, its temperature and its power state, at
     * open and at exit; and page 2Ah and GET PERFORMANCE again at exit,
     * which say whether the read-speed cap moved within the run. Each
     * at_exit is null, and declared_at_exit, where the exit's were not
     * asked: a run that ended before its end, by exit() or a signal's
     * second stop. Declarations, as everything here. */
    av_bprintf(b, ",\n    \"atip\": ");
    diag_atip(b, &ctx->drive_atip);
    av_bprintf(b, ",\n    \"log_pages_supported\": {\"at_open\":");
    diag_reply_obj(b, &ctx->drive_log_pages[0]);
    av_bprintf(b, ",\"at_exit\":");
    diag_reply_obj(b, &ctx->drive_log_pages[1]);
    av_bprintf(b, "},\n    \"temperature\": {\"at_open\":");
    diag_temperature(b, &ctx->drive_temperature[0]);
    av_bprintf(b, ",\"at_exit\":");
    diag_temperature(b, &ctx->drive_temperature[1]);
    av_bprintf(b, "},\n    \"power_state\": {\"at_open\":");
    diag_power(b, &ctx->drive_power[0]);
    av_bprintf(b, ",\"at_exit\":");
    diag_power(b, &ctx->drive_power[1]);
    av_bprintf(b, "},\n    \"declared_at_exit\": ");
    if (!ctx->drive_exit_asked) {
        av_bprintf(b, "null");
    } else {
        av_bprintf(b, "{\"capabilities_page\":");
        diag_reply_obj(b, &ctx->drive_caps_page_exit);
        av_bprintf(b, ",\"read_performance\":");
        diag_read_performance(b, &ctx->drive_performance_exit);
        av_bprintf(b, "}");
    }
    av_bprintf(b, "\n  }");
}

/* /16, --stop-disc-at-exit: null without the flag; else whether it was sent,
 * and, where it was, whether the drive accepted it and, where it did not,
 * libcdio's return and the sense it held, as `Tray lock:` gives them */
static void diag_stop_disc(AVBPrint *b, const cyanrip_ctx *ctx)
{
    if (!ctx->settings.stop_disc_at_exit) {
        av_bprintf(b, "null");
        return;
    }
    if (!ctx->stop_disc_sent) {
        av_bprintf(b, "{\"sent\":false,\"accepted\":null,\"libcdio_returned\":null,"
                      "\"sense\":null}");
        return;
    }
    av_bprintf(b, "{\"sent\":true,\"accepted\":%s,\"libcdio_returned\":",
               ctx->stop_disc_accepted ? "true" : "false");
    diag_json_str_or_null(b, ctx->stop_disc_accepted ? NULL : ctx->stop_disc_rc_text);
    av_bprintf(b, ",\"sense\":");
    if (ctx->stop_disc_accepted || ctx->stop_disc_sense_read != CRIP_SENSE_READ_PRESENT) {
        av_bprintf(b, "null}");
        return;
    }
    av_bprintf(b, "\"");
    for (int i = 0; i < ctx->stop_disc_sense_len; i++)
        av_bprintf(b, "%02x", ctx->stop_disc_sense[i]);
    av_bprintf(b, "\"}");
}

void crip_diag_snapshot_drive(const cyanrip_ctx *ctx)
{
    av_freep(&snap_drive_declared);
    if (ctx->drive_inquiry.asked) {
        AVBPrint b;
        av_bprint_init(&b, 0, AV_BPRINT_SIZE_UNLIMITED);
        diag_drive_declared(&b, ctx);
        if (av_bprint_is_complete(&b))
            snap_drive_declared = av_strdup(b.str);
        av_bprint_finalize(&b, NULL);
    }
}

void crip_diag_snapshot(cyanrip_ctx *ctx)
{
    if (!ctx)
        return;

    diag_have_snapshot     = 1;
    snap_nb_tracks         = ctx->nb_tracks;
    snap_nb_cd_tracks      = ctx->nb_cd_tracks;
    snap_tracks_completed  = ctx->tracks_completed;
    snap_ripping_errors    = crip_ripping_errors(ctx);
    snap_paranoia_skips    = ctx->paranoia_skips;
    snap_paranoia_level    = ctx->settings.paranoia_level;
    snap_max_retries       = ctx->settings.max_retries;
    snap_offset            = ctx->settings.offset;
    snap_ripping_retries   = ctx->settings.ripping_retries;

    av_freep(&snap_device);
    if (ctx->settings.dev_path)
        snap_device = av_strdup(ctx->settings.dev_path);
    av_freep(&snap_consumer);
    if (ctx->settings.consumer_id)
        snap_consumer = av_strdup(ctx->settings.consumer_id);

    /* Per-track completion, so a partial rip says which tracks are missing
     * rather than only how many -- and, since /3, so that the ones that are
     * missing carry no measurement of the audio nobody has.
     *
     * `audio_ripped` is the discriminator and the checksum fields are
     * meaningful only when it is true. A rip stopped mid-track used to
     * publish `crcs_computed: true` with an eac_crc taken over a partial
     * read: the checksums really were computed, so the field was true about
     * the program and false about the track, and a consumer reading it got a
     * checksum for audio that was never written. null, not 00000000 -- a
     * zero checksum is a value somebody will compare against, and this
     * project has already had an all-zero CRC read downstream as a
     * confidence-200 match. */
    for (int i = 0; i < snap_nb_track_state; i++)
        av_freep(&snap_track_state[i]);
    av_freep(&snap_track_state);
    snap_nb_track_state = 0;

    if (ctx->nb_tracks > 0) {
        snap_track_state = av_calloc(ctx->nb_tracks, sizeof(*snap_track_state));
        if (snap_track_state) {
            snap_nb_track_state = ctx->nb_tracks;
            for (int i = 0; i < ctx->nb_tracks; i++) {
                cyanrip_track *t = &ctx->tracks[i];
                AVBPrint b;
                char crc[16];
                if (t->audio_ripped && t->computed_crcs)
                    snprintf(crc, sizeof(crc), "\"%08X\"", t->eac_crc);
                else
                    snprintf(crc, sizeof(crc), "null");
                av_bprint_init(&b, 0, AV_BPRINT_SIZE_UNLIMITED);
                av_bprintf(&b,
                           "{\"number\":%i,\"cd_track\":%i,\"repeats\":%i,"
                           "\"audio_ripped\":%s,\"crcs_computed\":%s,"
                           "\"eac_crc\":%s,\"rip_time_us\":%lli",
                           t->number, t->cd_track_number, t->total_repeats,
                           t->audio_ripped ? "true" : "false",
                           (t->audio_ripped && t->computed_crcs) ? "true" : "false",
                           crc, (long long)t->rip_time_us);

                /* /9. The other half of tracks_completed: a data track whose
                 * sectors were all copied. Its CRC32 is in the log; eac_crc
                 * and crcs_computed stay about audio, so they are null and
                 * false for it as they always were. */
                av_bprintf(&b, ",\"data_ripped\":%s",
                           t->data_ripped ? "true" : "false");

                /* /8, round 32 (our lap 1 S10, Platterpus's lap 2 S7). Each
                 * is null where it was never read, which is a different claim
                 * from `none`: track_read_extra() reads pre-emphasis and the
                 * disc's ISRC, and an -I run or a data track never calls it.
                 *
                 * `preemphasis` is which flags the log's `Preemphasis:` line
                 * says are set, and `deemphasis_applied` is the one predicate
                 * behind both `(deemphasis applied)` and the cue's FLAGS PRE.
                 *
                 * `both` is .36's, since the sub-code is read whatever the
                 * TOC says (our round 43 lap 1 S14, Platterpus's lap 2 S7): a
                 * value added to a field, as `isrc_disc_reason` gained one at
                 * /9 (72a7a8b1), so the schema stays. `toc` no longer says
                 * the sub-code was not read; the log's line says whether it
                 * was. */
                av_bprintf(&b, ",\"preemphasis\":");
                if (!t->extra_read)
                    av_bprintf(&b, "null");
                else
                    diag_json_str(&b, !t->preemphasis ? "none" :
                                      t->preemphasis_in_toc &&
                                      t->preemphasis_in_subcode ? "both" :
                                      t->preemphasis_in_subcode ? "subcode" : "toc");
                av_bprintf(&b, ",\"deemphasis_applied\":%s",
                           !t->extra_read ? "null" :
                           crip_deemphasis_active(ctx, t) ? "true" : "false");

                /* The ISRC the files carry, which is the tag the encoders were
                 * handed, and only when there are files of this track; and the
                 * disc's own, read whatever the files carry, with the reason
                 * when there is none. */
                av_bprintf(&b, ",\"isrc_written\":");
                diag_json_str_or_null(&b, t->audio_ripped ? dict_get(t->meta, "isrc")
                                                          : NULL);
                av_bprintf(&b, ",\"isrc_disc\":");
                diag_json_str_or_null(&b, t->isrc_disc);
                av_bprintf(&b, ",\"isrc_disc_reason\":");
                diag_json_str_or_null(&b, t->isrc_disc && !t->isrc_disc_malformed ? NULL :
                                          t->track_is_data ? "data track" :
                                          !t->extra_read ? "not read" :
                                          t->isrc_disc_reason);
                /* /11. Which read gave isrc_disc, null where it is null:
                 * `read sub-channel`, `q frames`, `read sub-channel, again`,
                 * or `disc image` when libcdio answered from an image's own
                 * file (our round 36 lap 4 S12 and lap 10 S12, Platterpus's
                 * lap 3 S5 and lap 11 S7). */
                av_bprintf(&b, ",\"isrc_disc_read\":");
                diag_json_str_or_null(&b, t->isrc_disc ? t->isrc_disc_read : NULL);
                /* /11. When the read the files carry began, in UTC, as the
                 * log's `Kept read began:` gives it, null when no read
                 * finished (our round 36 lap 4 S13 and lap 7 S15,
                 * Platterpus's lap 3 S6). */
                char began[32];
                av_bprintf(&b, ",\"kept_read_began\":");
                diag_json_str_or_null(&b, t->kept_read_began &&
                                          !crip_iso8601_utc(began, sizeof(began),
                                                            t->kept_read_began) ?
                                          began : NULL);
                /* /17. --stop-track-file (round 46 lap 1 S44; these names
                 * are our lap 3's): where a request ended this track's
                 * reads, `between_reads` or `during_read` of a -Z track,
                 * which kept a whole read, or `before_a_whole_read`, which
                 * left the track unripped; null when no request did. And the
                 * read it stopped midway: its number counting from 1, when
                 * it began in UTC and how long it had run in microseconds;
                 * null when it stopped none midway, between reads too. */
                static const char *const stopped_names[] = {
                    [CRIP_STOPPED_BETWEEN_READS] = "between_reads",
                    [CRIP_STOPPED_DURING_READ]   = "during_read",
                    [CRIP_STOPPED_NO_WHOLE_READ] = "before_a_whole_read",
                };
                av_bprintf(&b, ",\"stopped_on_request\":");
                diag_json_str_or_null(&b, t->stopped_on_request > 0 &&
                                          t->stopped_on_request < (int)FF_ARRAY_ELEMS(stopped_names) ?
                                          stopped_names[t->stopped_on_request] : NULL);
                av_bprintf(&b, ",\"stopped_read\":");
                if (t->stopped_read) {
                    av_bprintf(&b, "{\"read\":%i,\"began\":", t->stopped_read);
                    diag_json_str_or_null(&b, !crip_iso8601_utc(began, sizeof(began),
                                                                t->stopped_read_began) ?
                                              began : NULL);
                    av_bprintf(&b, ",\"us\":%" PRId64 "}", t->stopped_read_us);
                } else {
                    av_bprintf(&b, "null");
                }
                /* /12. A CRC32 per 75 frames of the read the files carry, a
                 * second of audio, so two rips of a track can be compared
                 * region by region without the audio (our round 38 lap 1 S10,
                 * which Platterpus's lap 2 S7 accepted; the 2026-11-03 run
                 * needed it to place track 3's wrong reads). Each entry is the
                 * EAC CRC32's algorithm, written as eac_crc is, an 8-digit hex
                 * string, over the same bytes: the read after offset
                 * correction, before any filter. The last covers what
                 * remains, fewer than 75 frames unless the track is a whole
                 * number of seconds. Under -Z they are the kept read's. null
                 * where eac_crc is, and as a whole if memory for them could
                 * not be had; no entry is ever left out on its own. */
                av_bprintf(&b, ",\"block_crcs\":");
                if (t->audio_ripped && t->computed_crcs && !t->block_crcs_failed) {
                    av_bprintf(&b, "[");
                    for (int j = 0; j < t->nb_block_crcs; j++)
                        av_bprintf(&b, "%s\"%08X\"", j ? "," : "", t->block_crcs[j]);
                    av_bprintf(&b, "]");
                } else {
                    av_bprintf(&b, "null");
                }

                /* reads: every distinct read of a -Z track, the kept one
                 * among them, in the order first read (round 38, Platterpus's
                 * docs/eac-parity.md Part G.5). Each gives its eac_crc, how
                 * many whole-track reads gave it (count), the newest of them
                 * counting from 1 (last_read), whether it is the read kept,
                 * its AccurateRip v1 and v2 checksums, its block_crcs as the
                 * track's own are written (null when memory for them could
                 * not be had), the file --keep-every-read saved it to, null
                 * when none was, and from /17 the times of the reads that
                 * gave it. null for a track read without -Z. */
                av_bprintf(&b, ",\"reads\":");
                if (t->nb_reads) {
                    av_bprintf(&b, "[");
                    for (int j = 0; j < t->nb_reads; j++) {
                        const crip_read *r = &t->reads[j];
                        av_bprintf(&b, "%s{\"eac_crc\":\"%08X\",\"count\":%i,"
                                       "\"last_read\":%i,\"kept\":%s,"
                                       "\"accurip_v1\":\"%08X\",\"accurip_v2\":\"%08X\","
                                       "\"block_crcs\":",
                                   j ? "," : "", r->crc, r->count, r->last_read,
                                   r->kept ? "true" : "false", r->ar_v1, r->ar_v2);
                        if (r->block_crcs) {
                            av_bprintf(&b, "[");
                            for (int k = 0; k < r->nb_block_crcs; k++)
                                av_bprintf(&b, "%s\"%08X\"", k ? "," : "", r->block_crcs[k]);
                            av_bprintf(&b, "]");
                        } else {
                            av_bprintf(&b, "null");
                        }
                        av_bprintf(&b, ",\"file\":");
                        if (r->file)
                            diag_json_str(&b, r->file);
                        else
                            av_bprintf(&b, "null");
                        /* /17. Each whole read that gave this checksum, in
                         * the order read: its number counting from 1, when
                         * it began in UTC, and how long its frames took to
                         * read in microseconds, the time Extraction speed:
                         * uses (round 46 lap 1 S45, for Platterpus's
                         * unreadable verdict). null when memory for one
                         * could not be had: then none is kept. */
                        av_bprintf(&b, ",\"times\":");
                        if (t->nb_read_times < 0) {
                            av_bprintf(&b, "null");
                        } else {
                            int n = 0;
                            av_bprintf(&b, "[");
                            for (int k = 0; k < t->nb_read_times; k++) {
                                const crip_read_time *rt = &t->read_times[k];
                                if (rt->crc != r->crc)
                                    continue;
                                av_bprintf(&b, "%s{\"read\":%i,\"began\":",
                                           n++ ? "," : "", rt->read);
                                diag_json_str_or_null(&b, !crip_iso8601_utc(began, sizeof(began),
                                                                            rt->began) ?
                                                          began : NULL);
                                av_bprintf(&b, ",\"us\":%" PRId64 "}", rt->us);
                            }
                            av_bprintf(&b, "]");
                        }
                        av_bprintf(&b, "}");
                    }
                    av_bprintf(&b, "]");
                } else {
                    av_bprintf(&b, "null");
                }

                /* The count behind the footer's `Encoder errors:` (Platterpus's
                 * F5, accepted as an addition to S10). */
                av_bprintf(&b, ",\"encode_failures\":%i", t->encode_failures);

                /* /10, round 35. Both cover EVERY read of the track, -Z
                 * re-reads included, and both are null for a track whose
                 * read never ran, which is a different claim from a read that
                 * counted nothing.
                 *
                 * paranoia_all_reads is the log's per-track counter block
                 * summed over every read, where that block is the last read
                 * alone (its `Scope:` line says so); for a track read once
                 * the two are equal (our lap 7 S20, their lap 8 S10).
                 *
                 * error_positions is where paranoia's callback reported a
                 * hard read error or a skip, as a sector, one entry per
                 * report, so an unamended list is as long as READERR plus
                 * SKIP in paranoia_all_reads (our lap 7 S18, their lap 8
                 * S8). A READERR names the first sector of the read that
                 * failed, and a SKIP the end of what paranoia had verified,
                 * or 0 when it had verified nothing: each is the position
                 * paranoia passed, not a sector we located. A -Z re-read
                 * that disagreed has no position, since -Z compares
                 * whole-track checksums, so it is not here. */
                /* /15, US-14 (our round 44 lap 3 S16). failed_reads is each
                 * read the cdda layer failed while the track was being read,
                 * over every read of it, in order: the first sector asked
                 * for, how many sectors, and the sense data libcdio held
                 * when the read returned. See crip_read_audio_recording()
                 * for which reads those are and when the sense is the
                 * read's own. null, as the two above, for a track whose read
                 * never ran. */
                /* /15, --read-c2 (our round 44 lap 3 S17). c2_reads is each
                 * read whose C2 error pointers flagged a byte: its first
                 * sector, how many sectors, each flagged byte's offset in the
                 * read, at most CRIP_C2_FLAGGED_MAX, and flagged_total, all
                 * of them. c2_reads_dropped counts those past
                 * CRIP_C2_READS_MAX, and c2_refused_reads each read whose
                 * C2 form did not complete, refused or failed by the drive
                 * or with no memory for it, and was read again without it.
                 * A flagged byte is what the drive's pointers say, not a
                 * byte known to be wrong. All three null for a track not
                 * read with C2 pointers: no --read-c2, a disc image, or a
                 * read that never ran. See crip_read_audio_c2().
                 *
                 * /16 (our round 45 lap 1 S17): each c2_reads entry, and
                 * each failed_reads entry below, carries ms_since_open and
                 * utc, when the read returned; c2_refusals lists each
                 * refused read with its time, the first CRIP_C2_READS_MAX,
                 * c2_refused_reads counting them all; null with the rest. */
                if (!t->read_attempted || !t->c2_read) {
                    av_bprintf(&b, ",\"c2_reads\":null,\"c2_reads_dropped\":null"
                                   ",\"c2_refused_reads\":null,\"c2_refusals\":null");
                } else {
                    av_bprintf(&b, ",\"c2_reads\":[");
                    for (int k = 0; k < t->nb_c2_reads; k++) {
                        const CRIPC2Read *e = &t->c2_reads[k];
                        av_bprintf(&b, "%s{\"lsn\":%i,\"sectors\":%li,",
                                   k ? "," : "", (int)e->lsn, e->sectors);
                        diag_when(&b, e->ms, e->wall_us);
                        av_bprintf(&b, ",\"flagged\":[");
                        for (int f = 0; f < e->nb_kept; f++)
                            av_bprintf(&b, "%s%" PRIu32, f ? "," : "", e->flagged[f]);
                        av_bprintf(&b, "],\"flagged_total\":%" PRIu32 "}", e->nb_flagged);
                    }
                    av_bprintf(&b, "],\"c2_reads_dropped\":%" PRIu64
                                   ",\"c2_refused_reads\":%" PRIu64,
                               t->c2_reads_dropped, t->c2_refused_reads);
                    av_bprintf(&b, ",\"c2_refusals\":[");
                    for (int k = 0; k < t->nb_c2_refusals; k++) {
                        const CRIPC2Refused *e = &t->c2_refusals[k];
                        av_bprintf(&b, "%s{\"lsn\":%i,\"sectors\":%li,",
                                   k ? "," : "", (int)e->lsn, e->sectors);
                        diag_when(&b, e->ms, e->wall_us);
                        av_bprintf(&b, "}");
                    }
                    av_bprintf(&b, "]");
                }

                if (!t->read_attempted) {
                    av_bprintf(&b, ",\"paranoia_all_reads\":null"
                                   ",\"error_positions\":null"
                                   ",\"error_positions_dropped\":null"
                                   ",\"failed_reads\":null"
                                   ",\"failed_reads_dropped\":null"
                                   ",\"filled_in_frames\":null}");
                } else {
                    av_bprintf(&b, ",\"paranoia_all_reads\":{");
                    for (int k = 0; k <= PARANOIA_CB_FINISHED; k++)
                        av_bprintf(&b, "%s\"%s\":%" PRIu64, k ? "," : "",
                                   diag_paranoia_keys[k],
                                   t->paranoia_status_all[k]);
                    av_bprintf(&b, "},\"error_positions\":[");
                    int n = 0;
                    for (int k = 0; k < t->nb_error_pos_head; k++)
                        diag_error_pos_entry(&b, &t->error_pos[k], !n++);
                    /* The ring, oldest first: once full, the next slot to
                     * be overwritten holds the oldest entry. */
                    const int from = t->nb_error_pos_tail == CRIP_ERROR_POS_HALF ?
                                     t->error_pos_tail_next : 0;
                    for (int k = 0; k < t->nb_error_pos_tail; k++)
                        diag_error_pos_entry(&b, &t->error_pos[CRIP_ERROR_POS_HALF +
                                             (from + k) % CRIP_ERROR_POS_HALF], !n++);
                    av_bprintf(&b, "],\"error_positions_dropped\":%" PRIu64,
                               t->error_pos_dropped);

                    av_bprintf(&b, ",\"failed_reads\":[");
                    n = 0;
                    for (int k = 0; k < t->nb_failed_reads_head; k++)
                        diag_failed_read_entry(&b, &t->failed_reads[k], !n++);
                    const int ffrom = t->nb_failed_reads_tail == CRIP_FAILED_READS_HALF ?
                                      t->failed_reads_tail_next : 0;
                    for (int k = 0; k < t->nb_failed_reads_tail; k++)
                        diag_failed_read_entry(&b, &t->failed_reads[CRIP_FAILED_READS_HALF +
                                               (ffrom + k) % CRIP_FAILED_READS_HALF], !n++);
                    av_bprintf(&b, "],\"failed_reads_dropped\":%" PRIu64
                                   ",\"filled_in_frames\":{\"frames\":%i,\"not_filled\":%i}}",
                               t->failed_reads_dropped,
                               t->filled_in.frames, t->filled_in.not_filled);
                }

                if (av_bprint_is_complete(&b))
                    snap_track_state[i] = av_strdup(b.str);
                av_bprint_finalize(&b, NULL);
            }
        }
    }

    /* The disc's CD-TEXT, kept verbatim and apart from the tags, written by
     * an -I run too. `status` says what the log's `CD-TEXT:` line says:
     * libcdio hands back one NULL for "the disc has none" and "the driver
     * cannot read it", so the absent arm claims only what libcdio reported. */
    av_freep(&snap_cdtext);
    {
        AVBPrint b;
        av_bprint_init(&b, 0, AV_BPRINT_SIZE_UNLIMITED);
        const int present = ctx->cdtext_status == CYANRIP_CDTEXT_PRESENT;
        av_bprintf(&b, "{\n    \"status\": ");
        diag_json_str(&b, present ? "present" : "none reported by libcdio");
        av_bprintf(&b, ",\n    \"language\": ");
        diag_json_str_or_null(&b, present ? ctx->cdtext_language : NULL);
        av_bprintf(&b, ",\n    \"disc\": {");
        diag_cdtext_fields(&b, ctx->cdtext);
        av_bprintf(&b, "},\n    \"tracks\": [");
        for (int i = 0; i < ctx->nb_tracks; i++) {
            const cyanrip_track *t = &ctx->tracks[i];
            av_bprintf(&b, "%s\n      {\"number\":%i,", i ? "," : "", t->number);
            diag_cdtext_fields(&b, t->cdtext);
            av_bprintf(&b, "}");
        }
        av_bprintf(&b, "%s]\n  }", ctx->nb_tracks ? "\n    " : "");
        if (av_bprint_is_complete(&b))
            snap_cdtext = av_strdup(b.str);
        av_bprint_finalize(&b, NULL);
    }

    snap_offset_search     = ctx->offset_search;
    snap_offset_samples    = ctx->offset_search_samples;
    snap_offset_confidence = ctx->offset_search_confidence;

    av_freep(&snap_stop_disc);
    {
        AVBPrint b;
        av_bprint_init(&b, 0, AV_BPRINT_SIZE_UNLIMITED);
        diag_stop_disc(&b, ctx);
        if (av_bprint_is_complete(&b))
            snap_stop_disc = av_strdup(b.str);
        av_bprint_finalize(&b, NULL);
    }

    /* What the drive declares, as it answered (drive_caps.h), formatted now,
     * while the context that holds the replies is alive. */
    crip_diag_snapshot_drive(ctx);
}

/* RFC 8259 string escaping. Anything below 0x20 becomes \uXXXX, so a stray
 * control character in a filename cannot produce a file that will not parse. */
static void diag_json_str(AVBPrint *b, const char *s)
{
    av_bprint_chars(b, '"', 1);
    for (const unsigned char *p = (const unsigned char *)s; s && *p; p++) {
        switch (*p) {
        case '"':  av_bprintf(b, "\\\""); break;
        case '\\': av_bprintf(b, "\\\\"); break;
        case '\b': av_bprintf(b, "\\b");  break;
        case '\f': av_bprintf(b, "\\f");  break;
        case '\n': av_bprintf(b, "\\n");  break;
        case '\r': av_bprintf(b, "\\r");  break;
        case '\t': av_bprintf(b, "\\t");  break;
        default:
            if (*p < 0x20)
                av_bprintf(b, "\\u%04x", *p);
            else
                av_bprint_chars(b, (char)*p, 1);
            break;
        }
    }
    av_bprint_chars(b, '"', 1);
}

void crip_diag_write(void)
{
    if (!diag_path || diag_written)
        return;
    diag_written = 1;

    /* Whatever was still being built when the process ended -- a fatal message
     * with no trailing newline is exactly the case that matters. */
    diag_commit_line();

    AVBPrint b;
    av_bprint_init(&b, 0, AV_BPRINT_SIZE_UNLIMITED);

    av_bprintf(&b, "{\n");
    /* /3 added rip.interrupted_by; /4 added started_at and finished_at; /5
     * RENAMES frame_retries to retry_limit, with the log line it mirrors
     * (round 20 lap 2 §0.2). A rename is not additive: a consumer keyed on the
     * old name silently gets nothing, which is strictly worse than an unknown
     * key it can ignore. So the version moves.
     *
     * THE REASON IS OUR OWN HONESTY, NOT A CLAIM ABOUT THEIR PARSER, and this
     * comment used to say otherwise. It asserted that "Platterpus ... allowlists
     * schema strings" and cited SUPPORTED_SCHEMAS = {1, 2} as the reason a
     * change here would be fatal to them. READ AT platterpus@d94bd113:
     * src/platterpus/deps/ripper_manifest.py:89, that constant gates
     * "platterpus-fork/release-manifest.json" -- its own docstring says so, and
     * that document's schema is 2, which is in the set. It has nothing to do
     * with this record. Nothing in their tree parses cyanrip-diagnostics at
     * all: the only files naming it are their changelog, task list, handshake
     * docs and filed artifacts.
     *
     * THAT IS ROUND 12'S DEFECT, RE-IMPORTED INTO OUR OWN SOURCE. Round 12 was
     * a whole round spent establishing that every sentence either side wrote
     * about SUPPORTED_SCHEMAS was in release-manifest context; this comment
     * then carried the same confusion forward for four rounds. It survived
     * because of its own last clause -- "we cannot read their source and do not
     * claim to" -- which was false from 2026-09-13, when the git proxy was
     * measured to serve anonymous reads of their public repository. An
     * unfalsifiable excuse is what kept a checkable claim unchecked.
     *
     * So the bump stands on the reason that never needed them: two different
     * records both calling themselves /4 is the same defect as two builds
     * answering to one version string, which this fork already fixed once with
     * +platterpus.N.
     *
     * /7 REPLACES cache_probe.hit_ratio WITH cache_probe.hit_below_us (round
     * 30): the probe no longer scores a re-read against a quarter of one
     * calibration read but against cd-paranoia's absolute 6 ms, so the ratio
     * no longer exists to record. A removed key is not additive. In the same
     * version, which no released build has written, rip.ripping_errors counts
     * paranoia's skips as the log line does and rip.paranoia_skips says how
     * many of it they are.
     *
     * /8 ADDS, round 32 (our lap 1 S10, Platterpus's lap 2 S7 and S8): per
     * track preemphasis, deemphasis_applied, isrc_written, isrc_disc with
     * isrc_disc_reason, and encode_failures; and at the top level cdtext and
     * offset_search. Every field is an addition, and the exit codes do not
     * move. The version moves anyway, for the reason /4 did: two different
     * records must not both call themselves /7.
     *
     * /9 ADDS per track data_ripped, from the upstream sync of 2026-10-12,
     * which made data tracks copied at all, and tracks_completed counts them.
     * An addition; the version moves for the same reason.
     *
     * /10 ADDS per track paranoia_all_reads, error_positions and
     * error_positions_dropped, round 35 (our lap 7 S18 and S20, Platterpus's
     * lap 8 S8 and S10). Additions; the version moves for the same reason.
     *
     * /11 ADDS per track isrc_disc_read and kept_read_began, round 36 (our
     * lap 4 S12 and S13, lap 7 S15 and lap 10 S12; Platterpus's lap 3 S5 and
     * S6 and lap 11 S7, whose 0.7.113 reads both). Additions; the version
     * moves for the same reason.
     *
     * /12 ADDS per track block_crcs, round 38 (our lap 1 S10, Platterpus's
     * lap 2 S7, whose readers match the cyanrip-diagnostics/ prefix and not
     * the number). An addition; the version moves for the same reason.
     *
     * /13 ADDS per track reads, every distinct -Z read with its block_crcs,
     * round 38 (Platterpus's docs/eac-parity.md Part G.5, for their rebuild of
     * a disputed second), and drive_declared, what the drive declares, asked
     * in full (docs/history/2026-11-04-drive-settings.md). Additions; the
     * version moves for the same reason.
     *
     * /14 ADDS drive_declared's read_performance, the read speed the drive
     * declares through GET PERFORMANCE, round 41 (our round 38 lap 8 S19,
     * accepted in Platterpus's lap 9 S12 as a record field first). An
     * addition; the version moves for the same reason.
     *
     * /15 ADDS per track failed_reads and failed_reads_dropped, US-14 (our
     * round 44 lap 3 S16): each read the cdda layer failed, with the sense
     * data libcdio held; and c2_reads, c2_reads_dropped and
     * c2_refused_reads, --read-c2's (S17). Additions; the version moves for
     * the same reason.
     *
     * /16 ADDS, for .38 (our round 45 lap 1 S11, S13 and S17, accepted in
     * Platterpus's lap 2 S9, S11 and S12): drive_declared's atip,
     * log_pages_supported, temperature, power_state and declared_at_exit;
     * per track ms_since_open and utc on each failed_reads and c2_reads
     * entry, and c2_refusals, each refused C2 read with its time; and at the
     * top level drive_opened_at, first_cdda_read and stop_disc_at_exit.
     * Additions; the version moves for the same reason.
     *
     * /17 ADDS, for .39 rebuilt (our round 46 lap 1 S44 and S45, accepted in
     * Platterpus's lap 2 S31): per track stopped_on_request and
     * stopped_read, --stop-track-file's, and times on each entry of reads,
     * each read's own. Additions; the version moves for the same reason.
     *
     * /18 ADDS, for .40 (US-81), system: the operating system and the two
     * libraries that read the disc, which a record from a run that failed
     * before the log's header had nowhere else. And drive_declared is filled
     * where the drive answered and the run then failed to set the disc up,
     * where /17 said null, as for a drive never asked.
     *
     * /19 ADDS, for .43 (US-97), per track filled_in_frames: the frames of the
     * read the track keeps that were read without paranoia, which gave no
     * verified audio for them, and how many of those that did not fill in. An
     * addition; the version moves for the same reason. */
    av_bprintf(&b, "  \"schema\": \"cyanrip-diagnostics/19\",\n");

    av_bprintf(&b, "  \"cyanrip\": {\n");
    av_bprintf(&b, "    \"version\": ");
    diag_json_str(&b, PROJECT_VERSION_STRING);
    av_bprintf(&b, ",\n    \"fork_id\": ");
    diag_json_str(&b, PROJECT_FORK_ID);
    av_bprintf(&b, ",\n    \"vcs\": ");
    diag_json_str(&b, vcstag);
    av_bprintf(&b, ",\n    \"handshake\": ");
    diag_json_str(&b, HANDSHAKE_STATE);
    /* `released_build_declared`, not `released_build`. Round 10 made this a
     * build-time assertion rather than a derivation, and the logfile says so
     * in words -- "declared at build time, not verified by cyanrip". The JSON
     * key said `released_build`, which asserts a verified fact, so the two
     * surfaces disagreed about the same bit: the human one disclaimed and the
     * machine one did not.
     *
     * A label asserts even when its value disclaims, and here the value could
     * not disclaim at all -- a bare `true` has nowhere to put a qualifier. The
     * provenance has to be in the name. Same defect and same remedy as
     * `Cache defeat:` -> `Cache model:`. */
    av_bprintf(&b, ",\n    \"released_build_declared\": %s\n",
               HANDSHAKE_RELEASED ? "true" : "false");
    av_bprintf(&b, "  },\n");

    /* /18: what a drive nobody here has was read through. The machine's own
     * name, uname()'s nodename, is left out: it is a person's, not a fact
     * about the drive. */
    {
        const char *os = NULL, *release = NULL, *machine = NULL;
#ifdef _WIN32
        os = "Windows";
#else
        struct utsname un;
        if (uname(&un) >= 0) {
            os = un.sysname;
            release = un.release;
            machine = un.machine;
        }
#endif
        av_bprintf(&b, "  \"system\": {\n    \"os\": ");
        diag_json_str_or_null(&b, os);
        av_bprintf(&b, ",\n    \"release\": ");
        diag_json_str_or_null(&b, release);
        av_bprintf(&b, ",\n    \"machine\": ");
        diag_json_str_or_null(&b, machine);
        av_bprintf(&b, ",\n    \"libcdio\": ");
        diag_json_str_or_null(&b, cdio_version_string);
        av_bprintf(&b, ",\n    \"libcdio_paranoia\": ");
        diag_json_str_or_null(&b, cdio_paranoia_version());
        av_bprintf(&b, "\n  },\n");
    }

    av_bprintf(&b, "  \"invocation\": ");
    diag_json_str(&b, crip_invocation ? crip_invocation : "");
    av_bprintf(&b, ",\n");

    /* started_at is when -j was enabled, which is before any ripping;
     * finished_at is when this file was written, from atexit. Both carry a UTC
     * offset, so each names an INSTANT rather than a wall clock -- two rips on
     * machines in different zones can be ordered, and a DST fall-back does not
     * give two instants an hour apart the same text.
     *
     * Never one field. A reader given one timestamp on a record written at
     * exit would read it as the time of the rip, and for a long rip or a hung
     * one those differ by exactly the interval a consumer most wants. */
    av_bprintf(&b, "  \"started_at\": ");
    diag_json_str(&b, diag_started_at);
    av_bprintf(&b, ",\n  \"finished_at\": ");
    {
        char now[40];
        crip_iso8601_now(now, sizeof(now));
        diag_json_str(&b, now);
    }
    av_bprintf(&b, ",\n");

    if (diag_have_exit)
        av_bprintf(&b, "  \"exit_code\": %i,\n", diag_exit_code);
    else
        /* The process left by a route that did not set it -- a signal, or an
         * exit() somewhere that does not know about this module. Saying null
         * is a smaller claim than guessing zero, and a consumer can tell the
         * two apart. */
        av_bprintf(&b, "  \"exit_code\": null,\n");

    /* Stall statistics, in the same three states the log reports: a threshold
     * of 0 means the watchdog was off, which is "we did not look" and not
     * "there were none". */
    /* THE CACHE PROBE'S EVIDENCE, not its verdict. The verdict is in the log;
     * what was never anywhere is the series it was formed from -- eight rig
     * sessions reported `at least 2048 sectors` and none recorded the dozen
     * timings behind it, so none of them can be used to fix the calibration
     * they demonstrate. A read time is a measurement of a drive at a moment
     * and cannot be re-taken.
     *
     * `ran: false` is "the probe did not get that far", which is a different
     * claim from an empty series, and both are different from `-x` not being
     * passed at all -- the reader can tell those apart from `settings`. */
    const crip_cache_evidence_t *ev = crip_cache_evidence();
    av_bprintf(&b, "  \"cache_probe\": {\n");
    av_bprintf(&b, "    \"ran\": %s", ev->ran ? "true" : "false");
    if (ev->ran) {
        av_bprintf(&b, ",\n    \"calibration_us\": [%" PRId64 ", %" PRId64
                       ", %" PRId64 "],\n", ev->calib_us[0], ev->calib_us[1],
                       ev->calib_us[2]);
        av_bprintf(&b, "    \"miss_cost_us\": %" PRId64 ",\n", ev->miss_cost_us);
        av_bprintf(&b, "    \"hit_below_us\": %" PRId64 ",\n", ev->hit_below_us);
        av_bprintf(&b, "    \"steps\": [");
        for (int i = 0; i < ev->nb_steps; i++)
            av_bprintf(&b, "%s\n      {\"run_sectors\": %i, \"reread_us\": %"
                           PRId64 ", \"scored_hit\": %s}",
                       i ? "," : "", ev->step_run[i], ev->step_us[i],
                       ev->step_hit[i] ? "true" : "false");
        av_bprintf(&b, "%s]", ev->nb_steps ? "\n    " : "");
    }
    av_bprintf(&b, "\n  },\n");

    crip_stall_stats_t st;
    crip_stall_stats(&st);
    av_bprintf(&b, "  \"read_stalls\": {\n");
    if (!st.threshold_us) {
        av_bprintf(&b, "    \"watched\": false,\n");
        av_bprintf(&b, "    \"reason\": \"stall reporting disabled with --stall-secs 0\",\n");
        av_bprintf(&b, "    \"count\": null, \"longest_seconds\": null,\n");
        av_bprintf(&b, "    \"longest_track\": null, \"longest_lsn\": null\n");
    } else {
        av_bprintf(&b, "    \"watched\": true,\n");
        av_bprintf(&b, "    \"threshold_seconds\": %lli,\n",
                   (long long)(st.threshold_us / 1000000LL));
        av_bprintf(&b, "    \"count\": %i,\n", st.count);
        av_bprintf(&b, "    \"longest_seconds\": %lli,\n",
                   (long long)(st.longest_us / 1000000LL));
        if (st.count) {
            av_bprintf(&b, "    \"longest_track\": %i, \"longest_lsn\": %i\n",
                       st.longest_track, (int)st.longest_lsn);
        } else {
            av_bprintf(&b, "    \"longest_track\": null, \"longest_lsn\": null\n");
        }
    }
    av_bprintf(&b, "  },\n");

    /* null rather than absent when no disc was ever opened, so a refusal is
     * distinguishable from a rip that found nothing. */
    if (!diag_have_snapshot) {
        av_bprintf(&b, "  \"rip\": null,\n");
    } else {
        av_bprintf(&b, "  \"rip\": {\n");
        av_bprintf(&b, "    \"device\": ");
        if (snap_device)
            diag_json_str(&b, snap_device);
        else
            av_bprintf(&b, "null");
        av_bprintf(&b, ",\n    \"consumer\": ");
        if (snap_consumer)
            diag_json_str(&b, snap_consumer);
        else
            av_bprintf(&b, "null");
        av_bprintf(&b, ",\n");
        av_bprintf(&b, "    \"consumer_verified\": false,\n");
        av_bprintf(&b, "    \"paranoia_level\": %i,\n", snap_paranoia_level);
        av_bprintf(&b, "    \"retry_limit\": %i,\n", snap_max_retries);
        av_bprintf(&b, "    \"offset_samples\": %i,\n", snap_offset);
        av_bprintf(&b, "    \"rip_repeats\": %i,\n", snap_ripping_retries);
        av_bprintf(&b, "    \"cd_tracks\": %i,\n", snap_nb_cd_tracks);
        av_bprintf(&b, "    \"tracks\": %i,\n", snap_nb_tracks);
        av_bprintf(&b, "    \"tracks_completed\": %i,\n", snap_tracks_completed);
        /* The log's `Ripping errors:`, skips included from round 30, and how
         * many of it are skips, so the record never needs the log to split
         * them. */
        av_bprintf(&b, "    \"ripping_errors\": %" PRIu64 ",\n", snap_ripping_errors);
        av_bprintf(&b, "    \"paranoia_skips\": %" PRIu64 ",\n", snap_paranoia_skips);
        /* Deliberately no "success" field. cyanrip_ctx has one and nothing
         * in the program ever assigns it, so emitting it would have put a
         * permanent "success": false into every record of a rip that
         * succeeded. More to the point a success flag is a verdict, and
         * verdicts belong downstream -- tracks_completed against tracks,
         * ripping_errors, interrupted and exit_code are the measurements
         * a consumer needs to reach one. */
        av_bprintf(&b, "    \"interrupted\": %s,\n", quit_now ? "true" : "false");
        /* Which signal, beside the bool, for the reason the logfile names it
         * too: SIGINT is a person at a terminal and SIGTERM is a supervising
         * process, and a record that says only "interrupted" invites the
         * consumer to assume the first. It is null when the rip was not
         * interrupted -- absence of an interruption, not an unknown signal --
         * and the two are distinguishable because `interrupted` is beside it.
         *
         * A name and not a number: a signal number is not portable and the
         * record is archival. crip_signal_name() answers NULL for a signal we
         * do not install, which becomes the number, so an unrecognised value
         * is reported rather than mis-named. */
        av_bprintf(&b, "    \"interrupted_by\": ");
        if (!quit_now) {
            av_bprintf(&b, "null");
        } else {
            const char *signame = crip_signal_name(quit_signal);
            if (signame) {
                diag_json_str(&b, signame);
            } else {
                char num[32];
                snprintf(num, sizeof(num), "signal %i", (int)quit_signal);
                diag_json_str(&b, num);
            }
        }
        av_bprintf(&b, ",\n");
        av_bprintf(&b, "    \"track_state\": [");
        for (int i = 0; i < snap_nb_track_state; i++) {
            av_bprintf(&b, "%s\n      %s", i ? "," : "",
                       snap_track_state[i] ? snap_track_state[i] : "null");
        }
        av_bprintf(&b, "%s]\n", snap_nb_track_state ? "\n    " : "");
        av_bprintf(&b, "  },\n");
    }

    /* The disc's CD-TEXT, null when no disc was opened. */
    av_bprintf(&b, "  \"cdtext\": %s,\n",
               diag_have_snapshot && snap_cdtext ? snap_cdtext : "null");

    /* How a -f search ended: null on any run that did not search. The offset
     * and its confidence are null unless one was found, so a stopped search
     * cannot be read as offset 0 at confidence 0. */
    if (!diag_have_snapshot || snap_offset_search == CRIP_OFFSET_SEARCH_NONE) {
        av_bprintf(&b, "  \"offset_search\": null,\n");
    } else {
        const int found = snap_offset_search == CRIP_OFFSET_SEARCH_FOUND;
        av_bprintf(&b, "  \"offset_search\": {\n    \"result\": ");
        diag_json_str(&b, found ? "found" :
                          snap_offset_search == CRIP_OFFSET_SEARCH_NO_AR ? "no AccurateRip entry" :
                          snap_offset_search == CRIP_OFFSET_SEARCH_NO_TRACK ? "no track long enough" :
                          "stopped");
        if (found)
            av_bprintf(&b, ",\n    \"offset_samples\": %i,\n    \"confidence\": %i\n  },\n",
                       snap_offset_samples, snap_offset_confidence);
        else
            av_bprintf(&b, ",\n    \"offset_samples\": null,\n    \"confidence\": null\n  },\n");
    }

    /* What the drive declares, asked in full (diag_drive_declared()). null
     * for a disc image, which has no drive to ask, and for a run that opened
     * none. */
    av_bprintf(&b, "  \"drive_declared\": %s,\n",
               snap_drive_declared ? snap_drive_declared : "null");

    /* /16 (our round 45 lap 1 S13 (f) and S17): when the device opened, a
     * drive or an image, in UTC, which every ms_since_open counts from; the
     * first audio read asked of the cdda layer after it, which paranoia,
     * -f, the cache probe and -O's reads go through, and which the pregap
     * search's and the ISRC's sub-channel reads do not; and
     * --stop-disc-at-exit's outcome. null where there was none. */
    av_bprintf(&b, "  \"drive_opened_at\": ");
    if (diag_open_mono_us < 0)
        av_bprintf(&b, "null");
    else
        diag_utc(&b, diag_open_wall_us);
    av_bprintf(&b, ",\n  \"first_cdda_read\": ");
    if (!diag_first_read_seen) {
        av_bprintf(&b, "null");
    } else {
        av_bprintf(&b, "{\"lsn\":%i,", (int)diag_first_read_lsn);
        diag_when(&b, diag_first_read_ms, diag_first_read_wall_us);
        av_bprintf(&b, "}");
    }
    av_bprintf(&b, ",\n  \"stop_disc_at_exit\": %s,\n",
               diag_have_snapshot && snap_stop_disc ? snap_stop_disc : "null");

    /* Every message, in order, unclassified -- and saying so, because a
     * consumer must not read the absence of a severity field as "nothing here
     * was serious". */
    av_bprintf(&b, "  \"messages_are_classified\": false,\n");
    av_bprintf(&b, "  \"messages_note\": \"cyanrip_log() carries no severity, "
                   "so no severity is asserted here. Progress lines that were "
                   "overwritten on the terminal are collapsed to the final "
                   "state of each line.\",\n");
    av_bprintf(&b, "  \"messages_dropped\": %i,\n", diag_dropped_lines);
    /* What the array is complete *with respect to*, stated before the boolean
     * that answers it.
     *
     * `messages_are_complete` used to sit here and it was a wrong claim.
     * The computation is `!diag_dropped_lines` -- did the retention cap fire
     * -- but the name asserts the array holds everything cyanrip printed, and
     * it does not: the capture hook wraps cyanrip_log(), while libavfilter's
     * ebur128 blocks reach the logfile through av_log and never pass through
     * it. Measured on our own golden reference: 55 non-blank log lines absent
     * from messages[], 52 of them ebur128 content, beside `dropped: 0` and
     * `complete: true`. Platterpus found it (2026-08-14 hand-off §7) and
     * reproduced it across two builds; we reproduced it at the current one.
     *
     * The remedy is the rename, not a qualifier. This project has already
     * settled that a label asserts even when its value disclaims -- `Cache
     * defeat:` became `Cache model:` for exactly this reason -- so a scope
     * field beside a boolean called `..._are_complete` would not have undone
     * the claim the name already made.
     *
     * `messages_dropped` deliberately keeps its meaning: lines this record saw
     * and discarded. The ebur128 lines were never seen, so they cannot be
     * counted here, and counting an unknown quantity into a field that means
     * something else would be the same defect one field over. */
    av_bprintf(&b, "  \"messages_scope\": \"cyanrip_log() only. Output "
                   "libavfilter writes directly -- the ebur128 loudness "
                   "blocks -- reaches the logfile and not this array, and is "
                   "not counted in messages_dropped because it was never "
                   "seen here.\",\n");
    av_bprintf(&b, "  \"messages_complete_within_scope\": %s,\n",
               diag_dropped_lines ? "false" : "true");
    av_bprintf(&b, "  \"messages\": [");
    for (int i = 0; i < diag_nb_lines; i++) {
        av_bprintf(&b, "%s\n    ", i ? "," : "");
        diag_json_str(&b, diag_lines[i]);
    }
    av_bprintf(&b, "%s],\n", diag_nb_lines ? "\n  " : "");

    /* The last lines said, in order. Empty whenever nothing overflowed the
     * head, so the ordinary case is one array and the field is still present
     * rather than appearing only on failure. */
    av_bprintf(&b, "  \"messages_tail\": [");
    for (int i = 0; i < diag_tail_count; i++) {
        const int idx = diag_tail_count < DIAG_MAX_TAIL
                      ? i : (diag_tail_next + i) % DIAG_MAX_TAIL;
        av_bprintf(&b, "%s\n    ", i ? "," : "");
        diag_json_str(&b, diag_tail[idx] ? diag_tail[idx] : "");
    }
    av_bprintf(&b, "%s]\n", diag_tail_count ? "\n  " : "");
    av_bprintf(&b, "}\n");

    FILE *f = fopen(diag_path, "wb");
    if (!f) {
        /* Not through cyanrip_log(): this runs from atexit, after the logfile
         * has been closed, and a message that goes nowhere is the failure this
         * whole module exists to prevent. Column 0, on stderr, so a caller
         * capturing either stream sees it. */
        fprintf(stderr, "Couldn't open diagnostics path \"%s\" for writing!\n",
                diag_path);
        av_bprint_finalize(&b, NULL);
        return;
    }

    /* Each checked, since a record cut short on a full disk is a lost one
     * (review C item 1.3). Named as the open's failure is, on stderr, and,
     * like it, without changing the exit code: docs/seam-commands.md §7, a
     * shared document, records a record that is not written as exit 0 with a
     * line saying why. A failing code for both is a change both sides ship. */
    int err = 0;
    errno = 0;
    if (fwrite(b.str, 1, b.len, f) != b.len)
        err = errno ? errno : EIO;
    errno = 0;
    if (fclose(f) == EOF && !err)
        err = errno ? errno : EIO;
    if (err)
        fprintf(stderr, "Couldn't write diagnostics path \"%s\": %s!\n",
                diag_path, strerror(err));
    av_bprint_finalize(&b, NULL);
}
