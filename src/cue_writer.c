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
#include <stdarg.h>

#include <libavutil/bprint.h>

#include "cyanrip_log.h"
#include "cue_writer.h"
#include "os_compat.h"

int cyanrip_cue_init(cyanrip_ctx *ctx)
{
    for (int i = 0; i < ctx->settings.outputs_num; i++) {
        char *cuefile = crip_get_path(ctx, CRIP_PATH_CUE, 1,
                                      &crip_fmt_info[ctx->settings.outputs[i]],
                                      NULL);

        ctx->cuefile[i] = fopen(cuefile, "wb+");

        /* Line buffered for the same reason as the log: a killed rip should
         * not leave a zero byte CUE sheet behind, which reads as a valid but
         * empty sheet rather than as a missing one. */
        if (ctx->cuefile[i])
            setvbuf(ctx->cuefile[i], NULL, _IOLBF, 0);

        if (!ctx->cuefile[i]) {
            cyanrip_log(ctx, 0, "Couldn't open path \"%s\" for writing: %s!\n"
                        "Invalid folder name? Try -D <folder>.\n",
                        cuefile, av_err2str(AVERROR(errno)));
            av_freep(&cuefile);
            return 1;
        }

        av_freep(&cuefile);
    }

    return 0;
}

/* Every line of a sheet is written here, so the first write that fails is
 * kept and cyanrip_cue_end() can name the sheet and say why. Review C item
 * 1.3: no write was checked, and a sheet on a full disk came out empty with
 * the run exiting 0. */
static av_printf_format(3, 4) void cue_printf(cyanrip_ctx *ctx, int Z,
                                              const char *format, ...)
{
    va_list args;
    va_start(args, format);
    errno = 0;
    if (vfprintf(ctx->cuefile[Z], format, args) < 0 && !ctx->cuefile_err[Z])
        ctx->cuefile_err[Z] = errno ? errno : EIO;
    va_end(args);
}

/* A line that could not be made for want of memory is text the sheet lost:
 * kept as a failed write is, and named with it at the end (from the check of
 * #65; it was dropped with nothing said) */
static void cue_lost(cyanrip_ctx *ctx, int Z)
{
    if (!ctx->cuefile_err[Z])
        ctx->cuefile_err[Z] = ENOMEM;
}

/* CUE sheets have no way of escaping a quote inside a quoted string, so
 * replace them the way file names get them, and keep values on one line */
static char *cue_str(cyanrip_ctx *ctx, const char *str)
{
    int unicode = ctx->settings.sanitize_method == CRIP_SANITIZE_UNICODE ||
                  ctx->settings.sanitize_method == CRIP_SANITIZE_OS_UNICODE;
    int quote = 0;
    char *ret = NULL;
    AVBPrint bp;

    if (!str)
        return NULL;

    av_bprint_init(&bp, 0, AV_BPRINT_SIZE_UNLIMITED);
    for (; *str; str++) {
        if (*str == '"') {
            av_bprintf(&bp, "%s", !unicode ? "'" : quote ? "”" : "“");
            quote ^= 1;
        } else if (*str == '\n' || *str == '\r') {
            av_bprint_chars(&bp, ' ', 1);
        } else {
            av_bprint_chars(&bp, *str, 1);
        }
    }

    av_bprint_finalize(&bp, &ret);
    return ret;
}

/* A metadata key's byte as a REM line's key: a letter in capitals, a digit or
 * `_` as it is, and any other byte as `_`. The key reached the sheet raw, so
 * `-a 'we"ird<newline>key=v1'` wrote `REM WE"IRD` and then a line `KEY "v1"`
 * (US-49, from the outside audit; our round 43 lap 1 S61). That set is what
 * Platterpus's REM reader takes; every key cyanrip sets itself is in it. */
static char cue_key_byte(char c)
{
    if (c >= 'a' && c <= 'z')
        return c - 'a' + 'A';
    if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_')
        return c;
    return '_';
}

#define CLOG(FORMAT, DICT, TAG)                                                \
    do {                                                                       \
        const char *raw = dict_get(DICT, TAG);                                 \
        char *val = cue_str(ctx, raw);                                         \
        for (int Z = 0; Z < ctx->settings.outputs_num; Z++) {                  \
            if (val)                                                           \
                cue_printf(ctx, Z, FORMAT, val);                               \
            else if (raw)                                                      \
                cue_lost(ctx, Z);                                              \
        }                                                                      \
        av_free(val);                                                          \
    } while (0)

void cyanrip_cue_start(cyanrip_ctx *ctx)
{
    CLOG("REM MUSICBRAINZ_ID \"%s\"\n", ctx->meta, "musicbrainz_discid");
    CLOG("REM DISCID \"%s\"\n", ctx->meta, "cddb");

    const AVDictionaryEntry *d = NULL;
    while ((d = av_dict_get(ctx->meta, "", d, AV_DICT_IGNORE_SUFFIX))) {
        if (strcmp(d->key, "musicbrainz_discid") && strcmp(d->key, "cddb") &&
            strcmp(d->key, "disc_mcn") && strcmp(d->key, "album_artist") &&
            strcmp(d->key, "album") && strcmp(d->key, "title")) {
            for (int Z = 0; Z < ctx->settings.outputs_num; Z++) {
                char *tmp = av_strdup(d->key);
                char *val = cue_str(ctx, d->value);
                if (tmp && val) {
                    for (int i = 0; tmp[i]; i++)
                        tmp[i] = cue_key_byte(tmp[i]);
                    cue_printf(ctx, Z, "REM %s \"%s\"\n", tmp, val);
                } else {
                    cue_lost(ctx, Z);
                }
                av_free(val);
                av_free(tmp);
            }
        }
    }

    CLOG("CATALOG %s\n", ctx->meta, "disc_mcn");
    CLOG("PERFORMER \"%s\"\n", ctx->meta, "album_artist");
    CLOG("TITLE \"%s\"\n", ctx->meta, "album");
}

void cyanrip_cue_track(cyanrip_ctx *ctx, cyanrip_track *t)
{
    char time_00[16];
    char time_01[16];

    /* -X writes no file for a data track, so the sheet names none: it wrote
     * `FILE "1 - Unknown track.bin" BINARY` and the track's TRACK line for a
     * file the rip never wrote (US-46; our round 43 lap 1 S5). -J's sheet is
     * the one the same rip writes, so it leaves the track out too. Its FILE
     * never being written, no next track's INDEX 00 is placed in it. */
    if (t->track_is_data && ctx->settings.disable_data_tracks)
        return;

    /* Finish over the pregap which has been appended to the last track */
    const lsn_t pregap_lsn = crip_cue_pregap_lsn(t);
    int write_appended_pregap = crip_track_has_appended_pregap(
        pregap_lsn, t->start_lsn_sig, t->dropped_pregap_start,
        t->merged_pregap_end, !!t->pt,
        t->pt && t->pt->cue_file_written);

    /* The invariant, independent of the predicate above: an INDEX 00 is an
     * offset into the FILE it is nested under, so it cannot be negative and
     * cannot reach that file's end. Kept as a separate belt because it catches
     * the whole class rather than the one case just fixed -- the earlier
     * one-frame-past-EOF variant (start_lsn vs start_lsn_sig) would have been
     * caught here too, and a cue is an archival artifact that a burner or
     * tracker will either error on or mis-seek. */
    if (write_appended_pregap) {
        const lsn_t off = pregap_lsn - t->pt->start_lsn_sig;
        if (off < 0 || off >= t->pt->frames) {
            cyanrip_log(ctx, 0, "Refusing an INDEX 00 of %i frames into a "
                        "%i frame file for track %i, writing none\n",
                        (int)off, (int)t->pt->frames, t->number);
            write_appended_pregap = 0;
        }
    }

    if (write_appended_pregap) {
        for (int Z = 0; Z < ctx->settings.outputs_num; Z++)
            cue_printf(ctx, Z, "  TRACK %02d AUDIO\n", t->number);

        CLOG("    TITLE \"%s\"\n", t->meta, "title");
        CLOG("    PERFORMER \"%s\"\n", t->meta, "artist");
        /* ISRC belongs here too, and for a long time it did not: the branch
         * below emits it and this one forked from that branch without it, so a
         * track with an appended pre-gap silently lost its ISRC. Found by
         * Platterpus in round 7 lap 29 by reading our cue back -- 9 of 14 gone
         * on a real disc, exactly the tracks that got an INDEX 00.
         *
         * Position matters: the CUE grammar puts ISRC in the TRACK block before
         * any INDEX line, so it goes above the INDEX 00 written just below. */
        CLOG("    ISRC %s\n", t->meta, "isrc");

        /* INDEX 00 at the earlier bound of an undecided pregap says nothing
         * of the other bound, so the TRACK block says it is undecided, in the
         * two lengths the log's `Pregap length:` gives for the track, the
         * shorter first: our round 43 lap 1 S13, which Platterpus's lap 2 S6
         * accepted. Their cue reader keeps a REM whose key is letters, digits
         * and `_` as metadata. Only beside the INDEX 00 it qualifies. */
        const lsn_t undecided = crip_pregap_undecided_lsn(t);
        if (t->pregap_lsn == CDIO_INVALID_LSN && undecided != CDIO_INVALID_LSN)
            for (int Z = 0; Z < ctx->settings.outputs_num; Z++)
                cue_printf(ctx, Z, "    REM PREGAP_UNDECIDED \"%i or %i frames\"\n",
                           t->start_lsn_sig - (undecided + 1),
                           t->start_lsn_sig - undecided);

        cyanrip_frames_to_cue(pregap_lsn - t->pt->start_lsn_sig, time_00);
        for (int Z = 0; Z < ctx->settings.outputs_num; Z++)
            cue_printf(ctx, Z, "    INDEX 00 %s\n", time_00);
    }

    /* A hidden track split off track 1 can't be track 0, which CUE sheets
     * don't have, so its file holds track 1's INDEX 00 instead, and track
     * 1's own file only its INDEX 01 */
    const int htoa = t->number == 0 && t->nt && !t->track_is_data;
    const int after_htoa = t->pt && t->pt->number == 0 && !t->pt->track_is_data;
    const cyanrip_track *tm = htoa ? t->nt : t; /* Whose TRACK this file starts */

    for (int Z = 0; Z < ctx->settings.outputs_num; Z++) {
        char *path = crip_get_path(ctx,
                                   t->track_is_data ? CRIP_PATH_DATA : CRIP_PATH_TRACK,
                                   0, &crip_fmt_info[ctx->settings.outputs[Z]],
                                   t);
        /* Reference the file relative to the CUE sheet's own directory */
        char *name = path;
        char *cuepath = crip_get_path(ctx, CRIP_PATH_CUE, 0,
                                      &crip_fmt_info[ctx->settings.outputs[Z]],
                                      NULL);
        if (cuepath) {
            char *sep = strrchr(cuepath, OS_DIR_CHAR);
            size_t plen = sep ? (sep - cuepath) + 1 : 0;
            if (plen && !strncmp(path, cuepath, plen))
                name = path + plen;
            av_free(cuepath);
        }

        /* A name has no `"` (naming.c), and a line break only where the
         * scheme's own text has one, which the sheet cannot say */
        char *quoted = cue_str(ctx, name);
        if (quoted)
            cue_printf(ctx, Z, "FILE \"%s\" %s\n", quoted,
                       ctx->settings.outputs[Z] == CYANRIP_FORMAT_MP3 ? "MP3" :
                       t->track_is_data ? "BINARY" : "WAVE");
        else
            cue_lost(ctx, Z);
        av_free(quoted);

        if (!write_appended_pregap && !after_htoa)
            cue_printf(ctx, Z, "  TRACK %02d %s\n", tm->number,
                    !t->track_is_data ? "AUDIO" :
                    t->data_mode == 2 ? "MODE2/2352" : "MODE1/2352");

        av_free(path);
    }

    /* This track's FILE now exists in the cue, so the NEXT track's appended
     * pre-gap has something real to be an offset into. */
    t->cue_file_written = 1;

    if (!t->track_is_data && !write_appended_pregap && !after_htoa) {
        CLOG("    TITLE \"%s\"\n", tm->meta, "title");
        CLOG("    PERFORMER \"%s\"\n", tm->meta, "artist");
        CLOG("    ISRC %s\n", tm->meta, "isrc");
    }

    if (t->dropped_pregap_start != CDIO_INVALID_LSN) {
        cyanrip_frames_to_cue(t->start_lsn_sig - t->dropped_pregap_start, time_00);
        cyanrip_frames_to_cue(0, time_01);
    } else if (t->merged_pregap_end != CDIO_INVALID_LSN) {
        cyanrip_frames_to_cue(0, time_00);
        cyanrip_frames_to_cue(t->merged_pregap_end - t->start_lsn_sig, time_01);
    } else {
        cyanrip_frames_to_cue(0, time_01);
    }

    for (int Z = 0; Z < ctx->settings.outputs_num; Z++) {
        /* FLAGS PRE says the AUDIO IN THE FILE is still pre-emphasised, so
         * it is the exact negation of "de-emphasis was applied" -- one
         * predicate, not a second hand-spelled copy of the same three terms.
         * Of the track whose TRACK this file starts, which a hidden track's
         * file hands to track 1. */
        if (!after_htoa && tm->preemphasis && !crip_deemphasis_active(ctx, tm))
            cue_printf(ctx, Z, "    FLAGS PRE\n");

        if (htoa) {
            cue_printf(ctx, Z, "    INDEX 00 %s\n", time_01);
        } else if (t->dropped_pregap_start != CDIO_INVALID_LSN &&
            t->dropped_pregap_start != t->start_lsn) {
            cue_printf(ctx, Z, "    PREGAP %s\n",   time_00);
            cue_printf(ctx, Z, "    INDEX 01 %s\n", time_01);
        } else if (t->merged_pregap_end != CDIO_INVALID_LSN) {
            cue_printf(ctx, Z, "    INDEX 00 %s\n", time_00);
            cue_printf(ctx, Z, "    INDEX 01 %s\n", time_01);
        } else {
            cue_printf(ctx, Z, "    INDEX 01 %s\n", time_01);
        }
    }
}

int cyanrip_cue_end(cyanrip_ctx *ctx)
{
    int lost = 0;

    for (int i = 0; i < ctx->settings.outputs_num; i++) {
        if (!ctx->cuefile[i])
            continue;

        /* Each line goes out as it is written (cyanrip_cue_init()), so a full
         * disk has mostly failed one by now; a network drive may say so only
         * as the file is closed. An error flag with none recorded is not expected, since
         * every line is checked; it is still a lost write. */
        int *err = &ctx->cuefile_err[i];
        errno = 0;
        if (fflush(ctx->cuefile[i]) == EOF && !*err)
            *err = errno ? errno : EIO;
        if (ferror(ctx->cuefile[i]) && !*err)
            *err = EIO;
        errno = 0;
        if (fclose(ctx->cuefile[i]) == EOF && !*err)
            *err = errno ? errno : EIO;
        ctx->cuefile[i] = NULL;

        if (!*err)
            continue;
        char *path = crip_get_path(ctx, CRIP_PATH_CUE, 0,
                                   &crip_fmt_info[ctx->settings.outputs[i]],
                                   NULL);
        cyanrip_log(ctx, 0, "Unable to write the CUE sheet \"%s\": %s!\n",
                    path ? path : "", av_err2str(AVERROR(*err)));
        av_free(path);
        lost++;
    }

    return lost;
}
