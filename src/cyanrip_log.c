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
#include <string.h>
#include <time.h>
#include <pthread.h>
#include <inttypes.h>

#include <libavutil/avutil.h>
#include <libavformat/avformat.h>
#include <libavutil/sha512.h>
#include <libavutil/base64.h>

#include "cyanrip_encode.h"
#include "cyanrip_log.h"
#include "os_compat.h"
#include "handshake_state.h"
#include "fun512.h"
#include "accurip.h"
#include "stall_watchdog.h"
#include "diagnostics.h"
#include "log_escape.h"
#include "acoustid.h"

#define CLOG(FORMAT, DICT, TAG)                                                \
    if (dict_get(DICT, TAG))                                                   \
        cyanrip_log(ctx, 0, FORMAT, dict_get(DICT, TAG));                      \

/* Defined with the early-diagnostic buffer further down, next to the state it
 * owns; declared here because cyanrip_log_init() drains it. */
static void crip_early_flush(cyanrip_ctx *ctx);

/* Prints one CD-TEXT dictionary as an aligned key: value block, matching the
 * Metadata block's layout. Returns nothing; an empty dictionary prints
 * nothing, so callers decide whether a heading is warranted. */
static void print_cdtext_fields(cyanrip_ctx *ctx, AVDictionary *cdtext,
                                const char *indent)
{
    int max_key_len = 0;
    const AVDictionaryEntry *d = NULL;
    while ((d = av_dict_get(cdtext, "", d, AV_DICT_IGNORE_SUFFIX)))
        max_key_len = FFMAX(strlen(d->key), max_key_len);

    d = NULL;
    while ((d = av_dict_get(cdtext, "", d, AV_DICT_IGNORE_SUFFIX))) {
        cyanrip_log(ctx, 0, "%s%s: ", indent, d->key);
        for (int i = 0; i < (max_key_len - (int)strlen(d->key)); i++)
            cyanrip_log(ctx, 0, " ");
        cyanrip_log(ctx, 0, "%s\n", d->value);
    }
}

static void print_cdtext(cyanrip_ctx *ctx)
{
    if (ctx->cdtext_status != CYANRIP_CDTEXT_PRESENT) {
        /* Not "the disc has none": libcdio returns the same nothing for a disc
         * without a CD-TEXT block and for a driver that cannot read one, and
         * exposes no way to tell the two apart. Say what was observed. */
        cyanrip_log(ctx, 0, "CD-TEXT:        none reported by libcdio "
                            "(absent, or unreadable by this driver)\n");
        return;
    }

    cyanrip_log(ctx, 0, "CD-TEXT:        present (%s, %i disc %s, %i of %i tracks tagged)\n",
                ctx->cdtext_language ? ctx->cdtext_language : "unknown language",
                ctx->cdtext_nb_disc_fields,
                ctx->cdtext_nb_disc_fields == 1 ? "field" : "fields",
                ctx->cdtext_nb_tagged_tracks, ctx->nb_tracks);

    print_cdtext_fields(ctx, ctx->cdtext, "    ");
}

/* Paranoia defeats a drive's read cache by modelling its size and seeking back
 * further than that before a re-read. Report the model that is in force.
 *
 * The label is "Cache model", not "Cache defeat", and deliberately not EAC's
 * "Defeat audio cache : Yes". We report the size paranoia *models*; we never
 * probe the drive for its real cache the way cd-paranoia -A does. A field named
 * for the defeating would assert an outcome no part of this run established,
 * and a reader who greps the field name would be entitled to believe it -- the
 * qualifier in the value cannot undo a claim the label already made. */
static void print_cache_model(cyanrip_ctx *ctx)
{
    if (!ctx->paranoia || !ctx->settings.paranoia_level) {
        cyanrip_log(ctx, 0, "Cache model:    not in use (paranoia disabled)\n");
        return;
    }

    /* -1 queries without setting, so this does not disturb the rip. */
    const int sectors = cdio_paranoia_cachemodel_size(ctx->paranoia, -1);

    /* The parenthetical is crip_cache_model_note()'s, and it is a separate
     * function because this branch is unreachable from every fixture: all
     * three image drivers take the image arm. Its header carries the defect
     * that put "(drive cache size not probed)" in a log that also carried a
     * probe result. */
    int is_image;
    switch (cdio_get_driver_id(ctx->cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO: is_image = 1; break;
    default:            is_image = 0; break;
    }

    /* Three literal formats rather than one with a %s, and that is a decision
     * the contract forces. P2 is generated from these call sites, so a
     * parenthetical passed in as %s vanishes from the document a consumer
     * parses -- the first version of this fix did exactly that and turned two
     * enumerated wordings into `Cache model: %i sector%s (%s)`.
     *
     * So the helper chooses and the arms carry the words: the test covers the
     * CHOICE, P2 covers the WORDING, and neither duplicates the other. */
    switch (crip_cache_model_note(is_image, ctx->settings.cache_probe)) {
    case CRIP_CACHE_NOTE_IMAGE:
        cyanrip_log(ctx, 0, "Cache model:    %i sector%s "
                            "(disc image, no drive cache)\n",
                    sectors, sectors == 1 ? "" : "s");
        break;
    case CRIP_CACHE_NOTE_PROBED:
        cyanrip_log(ctx, 0, "Cache model:    %i sector%s "
                            "(drive cache probed separately, "
                            "see \"Cache probe:\")\n",
                    sectors, sectors == 1 ? "" : "s");
        break;
    default:
        cyanrip_log(ctx, 0, "Cache model:    %i sector%s "
                            "(drive cache size not probed)\n",
                    sectors, sectors == 1 ? "" : "s");
        break;
    }
}

/* Prints the paranoia callback counters that are non-zero, aligned on the
 * longest name. Shared by the disc summary and the per-track block so the two
 * cannot drift apart in wording or padding. Returns how many were printed, so
 * a caller can tell "all zero" from "printed nothing". */
/* The sample peak, cross-checked against a second measurement of the same
 * frames -- ebur128's figure against a direct max |sample| scan (H6,
 * Platterpus round 7).
 *
 * Printed ONLY when they disagree, at their request and for their reason: two
 * always-present numbers for one fact invite a consumer to pick one, and
 * whichever it picks will occasionally be the wrong one silently. Agreement is
 * the expected case and is not information; a disagreement is a finding.
 *
 * The line names which value came from which method, because a bare "they
 * disagree" is not actionable -- also their condition, and it is right.
 *
 * The decision itself is crip_peaks_disagree() in utils.h, kept pure so
 * tests/peak.c can exercise it: the firing path is unreachable from a disc
 * image, because two correct measurements of the same frames agree, so the
 * logic has to be testable on its own or the feature has never run. */
static void print_peak_disagreement(cyanrip_ctx *ctx, const char *indent,
                                    double ebu_db, double direct_db)
{
    double delta;
    if (!crip_peaks_disagree(ebu_db, direct_db, &delta))
        return;

    cyanrip_log(ctx, 0,
                "%sSample peak disagreement: ebur128 %.2f dBFS, "
                "direct scan %.2f dBFS (%.2f dB apart)\n",
                indent, ebu_db, direct_db, delta);
}

/* The second cross-check, and it answers a DIFFERENT question from the one
 * above. That one asks "is ebur128 measuring what we think it is?"; this one
 * asks "did the bytes survive the trip from the read buffer into an AVFrame?"
 *
 * Two lines rather than one three-way line, for that reason. A single
 * "three figures, one disagrees" line names a discrepancy without localising
 * it, and localising it is the whole value of having a third witness: the two
 * scans here bracket the frame construction, so a disagreement puts the defect
 * between the read and the filter rather than inside the filter.
 *
 * sample_peak_rel_amp arrives with the upstream rc2 merge and is upstream's own
 * hand-rolled scan over the bytes read from the disc, in linear 0.0-1.0. It is
 * consumed here rather than printed as upstream prints it because an
 * unconditional `Sample peak:` would (a) collide by prefix with our
 * `Sample peak level:` so a consumer grepping the field name matches two
 * different lines, and (b) be a third always-present number for one fact -- the
 * exact shape H6 asked us not to emit. Leaving the field unused was the other
 * option and is worse: a computed-then-discarded peak is the dead-field defect
 * this project already had once, in ebu_sample_peak.
 *
 * 0.0 means "not measured" (a data track, or a track that never ripped) and
 * becomes -INFINITY, which crip_peaks_disagree() treats as absence rather than
 * as a disagreement. Digital silence lands in the same place and is likewise
 * not a finding: the other scan reports -INFINITY for it too. */
static void print_read_path_disagreement(cyanrip_ctx *ctx, const char *indent,
                                         double direct_db, double raw_rel_amp)
{
    const double raw_db = crip_rel_amp_to_dbfs(raw_rel_amp);
    double delta;
    if (!crip_peaks_disagree(direct_db, raw_db, &delta))
        return;

    cyanrip_log(ctx, 0,
                "%sRead-path peak disagreement: direct scan %.2f dBFS, "
                "read-buffer scan %.2f dBFS (%.2f dB apart)\n",
                indent, direct_db, raw_db, delta);
}

/* How long the drive made us wait, as a measurement rather than a verdict.
 *
 * A stall is not recoverable after the fact: put the disc back in and it may
 * read clean, so if it is not recorded at rip time it is gone. Before this the
 * only record was the heartbeat on stdout, and a consumer that archives the
 * log and not the terminal kept nothing.
 *
 * Three states, not two. Zero stalls is "we watched and saw none"; a disabled
 * watchdog is "we did not watch". Collapsing the second into the first would
 * turn an absence of evidence into evidence of absence, on exactly the field a
 * reader would use to call a disc healthy. The threshold is printed with the
 * count because a count alone cannot be compared against another run's. */
static void print_stall_summary(cyanrip_ctx *ctx)
{
    crip_stall_stats_t s;
    char line[160];

    crip_stall_stats(&s);
    crip_stall_summary_line(line, sizeof(line), &s);

    cyanrip_log(ctx, 0, "Read stalls:    %s\n", line);
}

/* `Encoder errors:` -- THE HALF OF THE PER-TRACK CLAIM THAT CANNOT BE PRINTED
 * PER TRACK.
 *
 * The per-track block runs while the encoders are still in flight, so it now
 * reports the READ alone (`Track N read with no error reported.`). The
 * encode outcome exists only after the collection loop at the bottom of
 * cyanrip_run() joins every encoder thread, which is a disc-level moment --
 * so this is where it lands, and it names the tracks rather than only
 * counting them, for the same reason `Interrupted at:` names the track.
 *
 * THREE STATES, NOT TWO, exactly as `Read stalls:` has three. `none` over an
 * unstated population is an absence of evidence read as evidence of absence:
 * a rip interrupted after two clean tracks of fourteen would otherwise render
 * identically to a clean fourteen-track disc. So the population is always
 * printed, and a run in which nothing was encoded at all says so instead of
 * saying `none`.
 *
 * The plural is derived from the count rather than spelled `track(s)`. A
 * pattern that matches both arms asserts nothing about either, and this
 * repository has already shipped a test that killed none of three `sectors`
 * mutants for exactly that reason.
 *
 * It is NOT a verdict. It reports which tracks had an encoder return a
 * failure; whether the rip is usable is the consumer's judgement.
 *
 * ITS POPULATION IS THE TRACKS WHOSE READ COMPLETED, since `.18`. It counted
 * every track that had an encoder, so an interrupted rip read `Encoder errors:
 * none; 1 track encoded` two lines above `0 of 14 tracks`: true of an encoder
 * that closed cleanly over a partial read, and read as a whole track. Agreed in
 * round 28 (our lap 1 S15, Platterpus's lap 2 S16): count only tracks whose
 * read completed, and name a partial file on its own line, `Partial files:`,
 * printed only when there is one. */
static void append_track(char *buf, size_t size, int *len, int *truncated,
                         int number)
{
    if (*truncated)
        return;
    /* Bounded, and the bound is reported rather than silently applied. A
     * list that stops without saying so is a count a reader would believe. */
    int n = snprintf(buf + *len, size - *len, "%s%i", *len ? ", " : "", number);
    if (n < 0 || (size_t)n >= size - *len)
        *truncated = 1;
    else
        *len += n;
}

/* `Secure re-reads:`, under -Z only, directly above `Ripping errors:` (the
 * lines below `Encoder errors:` are claimed by Platterpus's not-written-whole
 * rule). Our round 38 lap 1 S5, which their lap 2 S2 accepted.
 *
 * `Ripping errors:` counts what the drive and paranoia reported, and a track
 * whose re-reads never agreed reported nothing to either: before this line,
 * a -Z rip that kept a read at its repeat limit could end on `Ripping errors:
 * 0` with nothing at disc level saying a track had not converged (the review
 * of 2026-11-03, A5). The count stays as it is, so their read-speed ladder,
 * which takes it less the skips as the drive's, is not moved by a
 * disagreement no drive reported.
 *
 * Over the audio tracks the run asked for and read to the end, each of
 * whose blocks carries its own `Done;` line: a track at its repeat limit or
 * time limit is named; `every track converged` only when every asked audio
 * track finished and converged. A rip that stopped with none named prints no
 * line, because that sentence would be false of the track it stopped in, and
 * `Rip completed:` and `Partial files:` say what stopped. At most 99 tracks
 * joined by ", " fill 394 bytes, so the list is never cut.
 *
 * A track --reread-until-accuraterip ended on an AccurateRip match neither
 * converged nor failed, so `.31` printed no line when one did and none
 * failed. `every track converged or matched AccurateRip` says so: printed
 * only when at least one track matched and every other converged, as our
 * round 39 lap 1 S7 proposed and Platterpus's lap 2 S5 accepted, with their
 * two requests our lap 3 S2 took: the `did not converge` form names only
 * repeat-limit and time-limit tracks, and without a match the line is
 * `every track converged`.
 *
 * From `.39` it names a track --stop-track-file ended after a whole read
 * too (round 46 lap 1 S44): its reads did not agree either. One it ended
 * before a whole read is not ripped, so it is in neither count, and
 * `Partial files:` names it, as it names a track a signal stopped. */
static void print_secure_reread_summary(cyanrip_ctx *ctx)
{
    char tracks[512];
    int len = 0, truncated = 0, nb_asked = 0, nb_converged = 0, nb_failed = 0;
    int nb_matched = 0;

    if (!ctx->settings.ripping_retries)
        return;
    tracks[0] = '\0';
    for (int i = 0; i < ctx->nb_tracks; i++) {
        const cyanrip_track *t = &ctx->tracks[i];
        if (t->track_is_data || !crip_track_asked(ctx, t))
            continue;
        nb_asked++;
        if (!t->audio_ripped)
            continue;
        if (t->secure_rip_state == CYANRIP_SECURE_RIP_CONVERGED) {
            nb_converged++;
        } else if (t->secure_rip_state == CYANRIP_SECURE_RIP_AR_MATCHED) {
            nb_matched++;
        } else if (t->secure_rip_state == CYANRIP_SECURE_RIP_LIMIT_HIT ||
                   t->secure_rip_state == CYANRIP_SECURE_RIP_TIME_LIMIT ||
                   t->secure_rip_state == CYANRIP_SECURE_RIP_STOPPED) {
            nb_failed++;
            append_track(tracks, sizeof(tracks), &len, &truncated, t->number);
        }
    }

    if (nb_failed)
        cyanrip_log(ctx, 0, "Secure re-reads: %i track%s did not converge "
                            "(track%s %s%s)\n",
                    nb_failed, nb_failed == 1 ? "" : "s",
                    nb_failed == 1 ? "" : "s",
                    tracks, truncated ? ", list truncated" : "");
    else if (nb_asked && nb_matched && nb_converged + nb_matched == nb_asked)
        cyanrip_log(ctx, 0, "Secure re-reads: every track converged or matched AccurateRip\n");
    else if (nb_asked && nb_converged == nb_asked)
        cyanrip_log(ctx, 0, "Secure re-reads: every track converged\n");
}

/* FROM `.36` IT COUNTS A FAILED PARTIAL TRACK TOO (US-41: our round 42 lap 1
 * S15, which Platterpus's lap 2 S9 accepted). Under -K the encoder writes as
 * the track is read, so one write that fails stops the read, and `.35` printed
 * `Encoder errors: not applicable; no whole track was encoded` over the
 * encoder that failed, which only `Partial files:` named. Now `Encoder errors:
 * 1 track failed (1), read not completed; no whole track was encoded`: the
 * failed tracks, whole or not, then, where any read was not completed, which.
 * The population after the `;` is unchanged, the whole tracks encoded, and so
 * is `Partial files:`, which still names every partial file. */
static void print_encode_failure_summary(cyanrip_ctx *ctx)
{
    char tracks[512], partial[512], partial_failed[512];
    int nb_whole = 0, nb_failed = 0, len = 0, truncated = 0;
    int nb_partial = 0, nb_partial_failed = 0, plen = 0, ptruncated = 0;
    int pflen = 0, pftruncated = 0;

    tracks[0] = partial[0] = partial_failed[0] = '\0';

    for (int i = 0; i < ctx->nb_tracks; i++) {
        const cyanrip_track *t = &ctx->tracks[i];
        if (!t->had_encoder)
            continue;
        if (!t->audio_ripped) {
            nb_partial++;
            append_track(partial, sizeof(partial), &plen, &ptruncated,
                         t->number);
            if (t->encode_failures) {
                nb_partial_failed++;
                append_track(tracks, sizeof(tracks), &len, &truncated,
                             t->number);
                append_track(partial_failed, sizeof(partial_failed), &pflen,
                             &pftruncated, t->number);
            }
            continue;
        }
        nb_whole++;
        if (!t->encode_failures)
            continue;
        nb_failed++;
        append_track(tracks, sizeof(tracks), &len, &truncated, t->number);
    }

    const int nb_any_failed = nb_failed + nb_partial_failed;
    if (!nb_any_failed && !nb_whole) {
        /* Two zero arms, because "no track was encoded" is false the moment a
         * partial file exists, and it is kept verbatim where it is true. */
        cyanrip_log(ctx, 0, "Encoder errors: not applicable; no %strack was "
                            "encoded\n", nb_partial ? "whole " : "");
    } else if (!nb_any_failed) {
        cyanrip_log(ctx, 0, "Encoder errors: none; %i track%s encoded\n",
                    nb_whole, nb_whole == 1 ? "" : "s");
    } else if (!nb_partial_failed) {
        cyanrip_log(ctx, 0, "Encoder errors: %i track%s failed (%s%s); "
                            "%i track%s encoded\n",
                    nb_failed, nb_failed == 1 ? "" : "s",
                    tracks, truncated ? ", list truncated" : "",
                    nb_whole, nb_whole == 1 ? "" : "s");
    } else if (!nb_failed && !nb_whole) {
        cyanrip_log(ctx, 0, "Encoder errors: %i track%s failed (%s%s), read not "
                            "completed; no whole track was encoded\n",
                    nb_any_failed, nb_any_failed == 1 ? "" : "s",
                    tracks, truncated ? ", list truncated" : "");
    } else if (!nb_failed) {
        cyanrip_log(ctx, 0, "Encoder errors: %i track%s failed (%s%s), read not "
                            "completed; %i track%s encoded\n",
                    nb_any_failed, nb_any_failed == 1 ? "" : "s",
                    tracks, truncated ? ", list truncated" : "",
                    nb_whole, nb_whole == 1 ? "" : "s");
    } else {
        /* Some failed over a whole read and some over a partial one, so the
         * partial ones are named; a wording no lap has written out yet */
        cyanrip_log(ctx, 0, "Encoder errors: %i track%s failed (%s%s), read not "
                            "completed for track%s %s%s; %i track%s encoded\n",
                    nb_any_failed, nb_any_failed == 1 ? "" : "s",
                    tracks, truncated ? ", list truncated" : "",
                    nb_partial_failed == 1 ? "" : "s", partial_failed,
                    pftruncated ? ", list truncated" : "",
                    nb_whole, nb_whole == 1 ? "" : "s");
    }

    if (nb_failed) {
        /* Each file a failed encoder left, by path. A track block's File(s):
         * prints before the encoders are joined, so it is the request and
         * names a path whatever happened to it; only here is the outcome
         * known (item 22: our round 36 lap 4 S12, which Platterpus's lap 3
         * S5 accepted). The path is built as File(s): builds it. */
        for (int i = 0; i < ctx->nb_tracks; i++) {
            cyanrip_track *t = &ctx->tracks[i];
            if (!t->had_encoder || !t->audio_ripped || !t->encode_failures)
                continue;
            for (int f = 0; f < ctx->settings.outputs_num; f++) {
                if (!(t->encode_failed_outputs & (1u << f)))
                    continue;
                char *path = crip_get_path(ctx, CRIP_PATH_TRACK, 0,
                                           &crip_fmt_info[ctx->settings.outputs[f]],
                                           t);
                cyanrip_log(ctx, 0, "    not written whole: %s\n", path);
                av_free(path);
            }
        }
    }

    if (!nb_partial)
        return;

    /* A file that holds part of a track: its read did not complete, and its
     * encoder was closed over what was read. Its encoder's outcome is stated
     * as a count, `none` included, rather than left out when it is zero. */
    if (nb_partial_failed)
        cyanrip_log(ctx, 0, "Partial files:  %i track%s (%s%s), read not "
                            "completed; encoder failures: %i\n",
                    nb_partial, nb_partial == 1 ? "" : "s", partial,
                    ptruncated ? ", list truncated" : "", nb_partial_failed);
    else
        cyanrip_log(ctx, 0, "Partial files:  %i track%s (%s%s), read not "
                            "completed; encoder failures: none\n",
                    nb_partial, nb_partial == 1 ? "" : "s", partial,
                    ptruncated ? ", list truncated" : "");
}

/* `Ripping errors:`, the count, then each part of it that is not zero, in one
 * order, plural, and singular at 1: `Ripping errors: 0`, `Ripping errors:
 * 2614 (28 frame reads with errors, 2586 paranoia skips)`. Our round 43 lap 1
 * S7, which Platterpus's round 42 lap 2 S7 and S8 accepted; round 41's five
 * parts (our round 41 lap 1 S16) did not sum to the count, and these do, since
 * every increment names its cause (crip_count_error()). `.35` printed only the
 * skips, `(including N paranoia skips)`.
 *
 * `disc lookups failed` keeps its place with nothing to feed it: MusicBrainz
 * no longer counts (UX F2), and AccurateRip's lookup returns no error (our
 * round 43 lap 1 S8). So it never prints today.
 *
 * Each part is its own write, so the provider contract's composed row (P2a)
 * shows every name. 14 parts of at most 2 + 20 + 1 + 24 bytes and a count of
 * at most 20 fill under 700 bytes, so the line is never cut. */
static void print_ripping_errors(cyanrip_ctx *ctx)
{
    const int *p = ctx->error_parts;
    const uint64_t skips = ctx->paranoia_skips;
    char line[1024];
    int parts = 0;
    int len = snprintf(line, sizeof(line), "%" PRIu64, crip_ripping_errors(ctx));

    if (p[CRIP_ERR_FRAME_READ])
        len += snprintf(line + len, sizeof(line) - len, "%s%i frame read%s with errors",
                        parts++ ? ", " : " (", p[CRIP_ERR_FRAME_READ],
                        p[CRIP_ERR_FRAME_READ] == 1 ? "" : "s");
    if (p[CRIP_ERR_EDC])
        len += snprintf(line + len, sizeof(line) - len, "%s%i sector%s failing EDC",
                        parts++ ? ", " : " (", p[CRIP_ERR_EDC],
                        p[CRIP_ERR_EDC] == 1 ? "" : "s");
    if (skips)
        len += snprintf(line + len, sizeof(line) - len, "%s%" PRIu64 " paranoia skip%s",
                        parts++ ? ", " : " (", skips, skips == 1 ? "" : "s");
    if (p[CRIP_ERR_TRACK_UNFINISHED])
        len += snprintf(line + len, sizeof(line) - len, "%s%i track%s not finished",
                        parts++ ? ", " : " (", p[CRIP_ERR_TRACK_UNFINISHED],
                        p[CRIP_ERR_TRACK_UNFINISHED] == 1 ? "" : "s");
    if (p[CRIP_ERR_DISC_LOOKUP])
        len += snprintf(line + len, sizeof(line) - len, "%s%i disc lookup%s failed",
                        parts++ ? ", " : " (", p[CRIP_ERR_DISC_LOOKUP],
                        p[CRIP_ERR_DISC_LOOKUP] == 1 ? "" : "s");
    if (p[CRIP_ERR_DISC_ID])
        len += snprintf(line + len, sizeof(line) - len, "%s%i disc ID%s not computed",
                        parts++ ? ", " : " (", p[CRIP_ERR_DISC_ID],
                        p[CRIP_ERR_DISC_ID] == 1 ? "" : "s");
    if (p[CRIP_ERR_ARGUMENT])
        len += snprintf(line + len, sizeof(line) - len, "%s%i argument%s refused",
                        parts++ ? ", " : " (", p[CRIP_ERR_ARGUMENT],
                        p[CRIP_ERR_ARGUMENT] == 1 ? "" : "s");
    if (p[CRIP_ERR_ALLOCATION])
        len += snprintf(line + len, sizeof(line) - len, "%s%i allocation%s failed",
                        parts++ ? ", " : " (", p[CRIP_ERR_ALLOCATION],
                        p[CRIP_ERR_ALLOCATION] == 1 ? "" : "s");
    if (p[CRIP_ERR_COVER_LOAD])
        len += snprintf(line + len, sizeof(line) - len, "%s%i cover art load%s failed",
                        parts++ ? ", " : " (", p[CRIP_ERR_COVER_LOAD],
                        p[CRIP_ERR_COVER_LOAD] == 1 ? "" : "s");
    if (p[CRIP_ERR_COVER_WRITE])
        len += snprintf(line + len, sizeof(line) - len, "%s%i cover art write%s failed",
                        parts++ ? ", " : " (", p[CRIP_ERR_COVER_WRITE],
                        p[CRIP_ERR_COVER_WRITE] == 1 ? "" : "s");
    if (p[CRIP_ERR_DECODER_SETUP])
        len += snprintf(line + len, sizeof(line) - len, "%s%i decoder setup%s failed",
                        parts++ ? ", " : " (", p[CRIP_ERR_DECODER_SETUP],
                        p[CRIP_ERR_DECODER_SETUP] == 1 ? "" : "s");
    if (p[CRIP_ERR_ENCODER_SETUP])
        len += snprintf(line + len, sizeof(line) - len, "%s%i encoder setup%s failed",
                        parts++ ? ", " : " (", p[CRIP_ERR_ENCODER_SETUP],
                        p[CRIP_ERR_ENCODER_SETUP] == 1 ? "" : "s");
    if (p[CRIP_ERR_ENCODER])
        len += snprintf(line + len, sizeof(line) - len, "%s%i encoder%s failed",
                        parts++ ? ", " : " (", p[CRIP_ERR_ENCODER],
                        p[CRIP_ERR_ENCODER] == 1 ? "" : "s");
    if (p[CRIP_ERR_FINAL_TAGS])
        len += snprintf(line + len, sizeof(line) - len, "%s%i final tag write%s failed",
                        parts++ ? ", " : " (", p[CRIP_ERR_FINAL_TAGS],
                        p[CRIP_ERR_FINAL_TAGS] == 1 ? "" : "s");
    if (parts)
        snprintf(line + len, sizeof(line) - len, ")");

    cyanrip_log(ctx, 0, "Ripping errors: %s\n", line);
}

/* `Final tags:`, where some tags are known only after the last track
 * (separate_writeout), and only there: under ReplayGain, the default, the
 * album's gain, range and peak, and AcoustID's fingerprint. From `.42` each
 * file is written once its track is ripped and again with those at the end
 * (US-102), so a rip that stopped before then leaves files without them,
 * and nothing else in the log says so. A file that cannot hold them, a WAV
 * or an MP4, is named as one and not counted as given them, which it was
 * until 2026-12-29. No line where no file waits for them: none that can hold
 * them was written, or no track finished, since then there are none. */
static void print_final_tags(cyanrip_ctx *ctx)
{
    int written = 0, final = 0, cannot = 0, finished = 0;
    char more[48] = "";

    if (!ctx->separate_writeout)
        return;
    for (int i = 0; i < ctx->nb_tracks; i++) {
        const cyanrip_track *t = &ctx->tracks[i];
        written += t->files_written;
        final += t->files_final;
        cannot += t->files_untaggable;
        finished |= t->audio_ripped && !t->track_is_data;
    }
    if (cannot)
        snprintf(more, sizeof(more), " (%i more cannot hold them)", cannot);
    if (written && finished)
        cyanrip_log(ctx, 0, "Final tags:     given to %i of %i file%s%s\n",
                    final, written, written == 1 ? "" : "s", more);
}

static int print_paranoia_counts(cyanrip_ctx *ctx, const uint64_t *counts,
                                 const char *indent)
{
    int printed = 0;

#define PCHECK(PROP)                                                           \
    if (counts[PARANOIA_CB_ ## PROP]) {                                        \
        const char *pstr = #PROP ": ";                                         \
        cyanrip_log(ctx, 0, "%s%s", indent, pstr);                             \
        int padding = strlen("FIXUP_DROPPED: ") - strlen(pstr);                \
        for (int i = 0; i < padding; i++)                                      \
            cyanrip_log(ctx, 0, " ");                                          \
        cyanrip_log(ctx, 0, "%llu\n",                                          \
                    (unsigned long long)counts[PARANOIA_CB_ ## PROP]);         \
        printed++;                                                             \
    }

    PCHECK(READ)
    PCHECK(VERIFY)
    PCHECK(FIXUP_EDGE)
    PCHECK(FIXUP_ATOM)
    PCHECK(SCRATCH)
    PCHECK(REPAIR)
    PCHECK(SKIP)
    PCHECK(DRIFT)
    PCHECK(BACKOFF)
    PCHECK(OVERLAP)
    PCHECK(FIXUP_DROPPED)
    PCHECK(FIXUP_DUPED)
    PCHECK(READERR)
    PCHECK(CACHEERR)
    PCHECK(WROTE)
    PCHECK(FINISHED)

#undef PCHECK

    return printed;
}

/* THE SILENCE A TRACK'S READ WRITES OUTSIDE THE DISC, in samples, for the
 * `frames` frames its offset reached before LSN 0 or past the last audio
 * sector. `Prepended:` and `Appended:` counted those frames and called them
 * silence: at +667 samples the offset reaches 2 frames past the last audio
 * sector, and the silence is 667 samples, 1 frame and 79, the earlier of the
 * two frames holding 509 samples of disc audio (US-50; our round 43 lap 1
 * S60, Platterpus's lap 2 S11). Worked out from cyanrip_rip_track()'s two
 * fill loops as they are written, not from the offset: each writes a whole
 * frame of silence for every frame but one, and for that one, the first
 * before the disc and the last after it, the partial frame's bytes, -offs
 * before the disc and offs after it, or a whole frame when offs is 0. offs
 * is t->partial_frame_byte_offs, which setup_track_lsn() leaves in (-2352,
 * 0) for a negative offset and (0, 2352] for a positive one. */
static long crip_silence_samples(int frames, ptrdiff_t offs, int before)
{
    const long whole = CDIO_CD_FRAMESIZE_RAW;
    const long part = offs ? (before ? -offs : offs) : whole;
    return ((frames - 1) * whole + part) / 4;
}

/* `; LSN A to B undecided`, the stretch a formatted-Q search ended without
 * deciding, or nothing. Of the search alone: since `.40` it is printed where
 * a raw P-W re-read then decided the sector too, which until then left the
 * search's own record saying nothing was left over, above a line re-reading
 * what was. */
static const char *pregap_search_undecided(char *buf, size_t size, const cyanrip_track *t)
{
    const struct cyanrip_pregap_stats *st = &t->pregap_stats;
    buf[0] = '\0';
    if (t->pregap_source == CYANRIP_PREGAP_SRC_ERR_CRC ||
        t->pregap_source == CYANRIP_PREGAP_SRC_ERR_READ ||
        st->rawpw != CYANRIP_PREGAP_RAWPW_NONE)
        snprintf(buf, size, "; LSN %i to %i undecided", st->left + 1, st->right - 1);
    return buf;
}

/* One read is `1 read` since `.43`, and was `1 reads` (US-98; Platterpus's
 * round 48 lap 8 S7, whose 0.7.144 reads both) */
static const char *crip_reads(int n)
{
    return n == 1 ? "read" : "reads";
}

/* ` to B` after `LSN A`, into buf, for a stretch of more than one sector
 * between two bounds, and nothing for one, whose lines so read as they did
 * before `.41` (US-82) */
static const char *pregap_lsn_to(char *buf, size_t size, lsn_t left, lsn_t right)
{
    buf[0] = '\0';
    if (right - left > 2)
        snprintf(buf, size, " to %i", right - 1);
    return buf;
}

/* Whether a raw P-W re-read that did not decide the stretch it read left a
 * shorter one undecided */
static int pregap_reread_narrowed(const struct cyanrip_pregap_stats *st)
{
    return st->rawpw == CYANRIP_PREGAP_RAWPW_UNDECIDED &&
           (st->rawpw_left != st->left || st->rawpw_right != st->right);
}

/* What a raw P-W re-read came to, into buf, in the words `Pregap re-read:`
 * ends with; 0 and nothing where none ran */
static int pregap_reread_outcome(char *buf, size_t size,
                                 const struct cyanrip_pregap_stats *st)
{
    char to[32];

    switch (st->rawpw) {
    case CYANRIP_PREGAP_RAWPW_DECIDED:
        snprintf(buf, size, "decided it");
        return 1;
    case CYANRIP_PREGAP_RAWPW_UNDECIDED:
        if (pregap_reread_narrowed(st))
            snprintf(buf, size, "left LSN %i%s undecided", st->rawpw_left + 1,
                     pregap_lsn_to(to, sizeof(to), st->rawpw_left, st->rawpw_right));
        else
            snprintf(buf, size, "left it undecided");
        return 1;
    case CYANRIP_PREGAP_RAWPW_REFUSED:
        snprintf(buf, size, "ended by a read the drive refused");
        return 1;
    case CYANRIP_PREGAP_RAWPW_ONE_BIT:
        snprintf(buf, size, "decided it from %i failed reads, each one bit from passing the CRC",
                 st->rawpw_one_bit);
        return 1;
    }
    buf[0] = '\0';
    return 0;
}

static void print_offsets(cyanrip_ctx *ctx, cyanrip_track *t)
{
    if (t->pregap_lsn != CDIO_INVALID_LSN) {
        char pregap_duration[16];
        /* Track 1's length counts from the start of the disc, LSN -150: the
         * 2-second lead-in, which occupies LSN -150..-1 and cannot be expressed
         * by the pregap LSN, plus any span from LSN 0 to track 1's start. An
         * ordinary disc reads 150; a disc with two seconds before track 1, the
         * pregap.cue fixture, reads 300. That is EAC's convention for track 1's
         * `Pre-gap length`, and round 32 agreed it (our lap 1 S13, Platterpus's
         * lap 2 S10). Every other line about the span is unchanged: the Gaps:
         * row, the LSN arithmetic and the cue sheet state LSN 0 to the start.
         *
         * Until round 32 the lead-in was added only when that span was 0, after
         * round 7 lap 13 §C read 300 as the same sectors counted twice, on the
         * reasoning that an HTOA is audio recorded inside the lead-in. The two
         * cover different sectors: the lead-in is LSN -150..-1, and the span
         * the TOC signals is LSN 0 to the start, so the line then printed 150 for an
         * ordinary disc and for one with two seconds before track 1 alike,
         * told apart only by `Pregap source:` (round 32 lap 1 S12). */
        const int lead_in_sectors = 2*75;
        /* Where the pregap ends: the track's INDEX 01, which for a merged
         * pregap is where the merge ended rather than where the file starts
         * (upstream's a95bc41, which takes the signature LSNs after the
         * pregap handling). */
        lsn_t pregap_end = t->merged_pregap_end != CDIO_INVALID_LSN ?
                           t->merged_pregap_end : t->start_lsn_sig;
        int pregap_frames = pregap_end - t->pregap_lsn;
        if (t->number == 1)
            pregap_frames = pregap_end + lead_in_sectors;

        cyanrip_frames_to_duration(pregap_frames, pregap_duration);

        cyanrip_log(ctx, 0, "    Pregap LSN:  %i (duration: %s)\n",
                    t->pregap_lsn, pregap_duration);
        cyanrip_log(ctx, 0, "    Pregap length: %i frames\n", pregap_frames);
    } else if (t->pregap_source == CYANRIP_PREGAP_SRC_ERR_READ) {
        cyanrip_log(ctx, 0, "    Pregap LSN:  unknown (sub-channel unreadable)\n");
    } else if (t->pregap_source == CYANRIP_PREGAP_SRC_ERR_CRC) {
        /* Reached whenever the search's bounds do not meet, by frames that
         * fail their CRC or frames that answer for another sector alike, so
         * the words say what happened and not why. They read `sub-channel CRC
         * mismatches` until our round 37 lap 1 S6, which Platterpus's lap 2
         * S4 accepted, after round 36's run of 2026-10-28 showed the old
         * words over a record in which no sector failed its CRC (our round 36
         * lap 16 S9). The `Gaps:` list gives the same words, which
         * sc_unknown_pregap_reasons_agree() holds. */
        const lsn_t undecided = crip_pregap_undecided_lsn(t);
        if (undecided == CDIO_INVALID_LSN)
            cyanrip_log(ctx, 0, "    Pregap LSN:  unknown (sub-channel search bounds did not meet)\n");
        else {
            /* Narrowed to one sector and not decided: the pregap starts at
             * it or at the next, so both, and the shorter length first. It
             * read `unknown` with the reason above, while `Pregap search:`
             * named the one sector left (our round 38 lap 1 S8,
             * which Platterpus's lap 2 S5 accepted; their S8 (c) asked what
             * this line prints). Counted to INDEX 01, as the known case is:
             * no action moved a pregap nobody found. */
            const lsn_t end = t->start_lsn_sig;
            cyanrip_log(ctx, 0, "    Pregap LSN:  %i or %i (undecided)\n",
                        undecided, undecided + 1);
            cyanrip_log(ctx, 0, "    Pregap length: %i or %i frames (undecided)\n",
                        end - (undecided + 1), end - undecided);
        }
    } else {
        cyanrip_log(ctx, 0, "    Pregap LSN:  none\n");
    }

    /* Say where a pregap came from when it wasn't the TOC, so a reader can
     * tell a value this drive worked out from one the disc declared. Since
     * `.38`, one the raw P-W re-read decided says so, naming the sector the
     * formatted-Q search left undecided, so the length is not taken for that
     * search's; the two lines without it read as they did. Since `.40` it
     * says apart one that no raw read passing its CRC decided. */
    const int rawpw_decided = t->pregap_stats.rawpw == CYANRIP_PREGAP_RAWPW_DECIDED;
    const int one_bit_decided = t->pregap_stats.rawpw == CYANRIP_PREGAP_RAWPW_ONE_BIT;
    char left_to[32]; /* ` to B` where the search left more than one sector (US-82) */
    pregap_lsn_to(left_to, sizeof(left_to), t->pregap_stats.left, t->pregap_stats.right);
    if (t->pregap_source == CYANRIP_PREGAP_SRC_SUBCHANNEL &&
        t->pregap_lsn != CDIO_INVALID_LSN &&
        t->pregap_lsn_second != CDIO_INVALID_LSN &&
        t->pregap_lsn_second != t->pregap_lsn) {
        /* Both counts against the same end, the one Pregap length: uses */
        lsn_t pregap_end = t->merged_pregap_end != CDIO_INVALID_LSN ?
                           t->merged_pregap_end : t->start_lsn_sig;
        if (rawpw_decided)
            cyanrip_log(ctx, 0, "    Pregap source: sub-channel (not signalled by TOC; "
                        "formatted Q left LSN %i%s undecided, a raw P-W re-read decided it; "
                        "two searches read %i and %i frames, the first is used)\n",
                        t->pregap_stats.left + 1, left_to, pregap_end - t->pregap_lsn,
                        pregap_end - t->pregap_lsn_second);
        else if (one_bit_decided)
            cyanrip_log(ctx, 0, "    Pregap source: sub-channel (not signalled by TOC; "
                        "formatted Q left LSN %i%s undecided, raw P-W reads one bit from "
                        "passing the CRC decided it; two searches read %i and %i frames, "
                        "the first is used)\n",
                        t->pregap_stats.left + 1, left_to, pregap_end - t->pregap_lsn,
                        pregap_end - t->pregap_lsn_second);
        else
            cyanrip_log(ctx, 0, "    Pregap source: sub-channel (not signalled by TOC; "
                        "two searches read %i and %i frames, the first is used)\n",
                        pregap_end - t->pregap_lsn, pregap_end - t->pregap_lsn_second);
    } else if (t->pregap_source == CYANRIP_PREGAP_SRC_SUBCHANNEL && rawpw_decided)
        cyanrip_log(ctx, 0, "    Pregap source: sub-channel (not signalled by TOC; "
                    "formatted Q left LSN %i%s undecided, a raw P-W re-read decided it)\n",
                    t->pregap_stats.left + 1, left_to);
    else if (t->pregap_source == CYANRIP_PREGAP_SRC_SUBCHANNEL && one_bit_decided)
        cyanrip_log(ctx, 0, "    Pregap source: sub-channel (not signalled by TOC; "
                    "formatted Q left LSN %i%s undecided, raw P-W reads one bit from "
                    "passing the CRC decided it)\n",
                    t->pregap_stats.left + 1, left_to);
    else if (t->pregap_source == CYANRIP_PREGAP_SRC_SUBCHANNEL)
        cyanrip_log(ctx, 0, "    Pregap source: sub-channel (not signalled by TOC)\n");
    else if (t->pregap_source == CYANRIP_PREGAP_SRC_LEADIN)
        cyanrip_log(ctx, 0, "    Pregap source: lead-in\n");
    else if (t->pregap_source == CYANRIP_PREGAP_SRC_TOC)
        cyanrip_log(ctx, 0, "    Pregap source: TOC\n");

    /* How loud the span before the first track is, which this rip wrote to
     * no file, so a reader can tell silence from a hidden track without
     * ripping it: the wording our round 36 lap 1 S17 proposed and our round
     * 43 lap 1 S60 put for .36, which Platterpus's lap 2 S11 accepted. The
     * percent and dBFS as `Sample peak level:` prints them, so digital
     * silence is `0.0% (-inf dBFS)`. Only where the span was read or its read
     * failed (crip_read_pregap_peak()); a disc whose first track starts at
     * LSN 0 has no span and no line. */
    if (t->pregap_peak_state == CRIP_PREGAP_PEAK_READ)
        cyanrip_log(ctx, 0, "    Pregap sample peak: %.1f%% (%.1f dBFS), not ripped\n",
                    100.0 * t->pregap_peak_rel_amp,
                    crip_rel_amp_to_dbfs(t->pregap_peak_rel_amp));
    else if (t->pregap_peak_state == CRIP_PREGAP_PEAK_UNKNOWN)
        cyanrip_log(ctx, 0, "    Pregap sample peak: unknown (%s)\n",
                    t->pregap_peak_reason);

    /* What the sub-channel search saw, whether it found the pregap or not.
     * Its `unknown (sub-channel search bounds did not meet)` is given
     * whenever its bounds do not meet, which frames for other sectors can cause as well as frames
     * that fail their CRC; round 36's runs read the reference disc's track 9
     * as 95 or unknown where .25 and EAC read 94 (our round 36 lap 8 S5), and
     * these counts are what a drive run needs to tell the causes apart. The
     * stretch the search could not decide is printed when it ended without
     * an answer. */
    if (t->pregap_stats.searched) {
        const struct cyanrip_pregap_stats *st = &t->pregap_stats;
        char undecided[64];
        cyanrip_log(ctx, 0, "    Pregap search: %i sectors asked; %i reads failed the CRC; "
                    "%i sectors gave no frame passing it; %i frames were another "
                    "sector's; %i had no address; frames answer %+i sectors off%s%s\n",
                    st->asked, st->crc_failed, st->no_frame, st->elsewhere,
                    st->no_address, st->shift,
                    st->harder ? "; 200-retry pass ran" : "",
                    pregap_search_undecided(undecided, sizeof(undecided), t));

        /* Since `.38`, where those counts' search, which reads formatted Q,
         * left one sector undecided, that sector is read again as raw P-W
         * (src/pregap.c, pregap_search_subq_then_pw()), and what those reads
         * saw and came to is this line; since `.41` a stretch of up to four
         * sectors, given as `LSN A to B` (US-82). Not on `Pregap search:`, whose value
         * Platterpus reads whole, with only its two clauses above optional
         * (platterpus@bb5fe683:src/platterpus/pregap_search.py:56-67). A
         * track not ripped has it in `Pregap re-reads:`. Each outcome is a
         * call of its own, so P2 of the provider contract, which a consumer
         * copies its readers from, gives each wording. */
        if (st->rawpw == CYANRIP_PREGAP_RAWPW_DECIDED)
            cyanrip_log(ctx, 0, "    Pregap re-read: raw P-W of LSN %i%s: %i %s; %i failed "
                        "the CRC; %i frames were another sector's; decided it\n",
                        st->left + 1, left_to, st->rawpw_reads,
                        crip_reads(st->rawpw_reads), st->rawpw_crc_failed,
                        st->rawpw_elsewhere);
        else if (st->rawpw == CYANRIP_PREGAP_RAWPW_ONE_BIT)
            cyanrip_log(ctx, 0, "    Pregap re-read: raw P-W of LSN %i%s: %i %s; %i failed "
                        "the CRC; %i frames were another sector's; decided it from %i "
                        "failed reads, each one bit from passing the CRC\n",
                        st->left + 1, left_to, st->rawpw_reads,
                        crip_reads(st->rawpw_reads), st->rawpw_crc_failed,
                        st->rawpw_elsewhere, st->rawpw_one_bit);
        else if (pregap_reread_narrowed(st)) {
            char still[32];
            cyanrip_log(ctx, 0, "    Pregap re-read: raw P-W of LSN %i%s: %i %s; %i failed "
                        "the CRC; %i frames were another sector's; left LSN %i%s undecided\n",
                        st->left + 1, left_to, st->rawpw_reads,
                        crip_reads(st->rawpw_reads), st->rawpw_crc_failed,
                        st->rawpw_elsewhere, st->rawpw_left + 1,
                        pregap_lsn_to(still, sizeof(still), st->rawpw_left, st->rawpw_right));
        } else if (st->rawpw == CYANRIP_PREGAP_RAWPW_UNDECIDED)
            cyanrip_log(ctx, 0, "    Pregap re-read: raw P-W of LSN %i%s: %i %s; %i failed "
                        "the CRC; %i frames were another sector's; left it undecided\n",
                        st->left + 1, left_to, st->rawpw_reads,
                        crip_reads(st->rawpw_reads), st->rawpw_crc_failed,
                        st->rawpw_elsewhere);
        else if (st->rawpw == CYANRIP_PREGAP_RAWPW_REFUSED)
            cyanrip_log(ctx, 0, "    Pregap re-read: raw P-W of LSN %i%s: %i %s; %i failed "
                        "the CRC; %i frames were another sector's; ended by a read the "
                        "drive refused\n",
                        st->left + 1, left_to, st->rawpw_reads,
                        crip_reads(st->rawpw_reads), st->rawpw_crc_failed,
                        st->rawpw_elsewhere);
    }

    if (t->frames_before_disc_start) {
        const long n = crip_silence_samples(t->frames_before_disc_start,
                                            t->partial_frame_byte_offs, 1);
        cyanrip_log(ctx, 0, "    Prepended:   %li %s of silence (%i %s before LSN 0, not read)\n",
                    n, n == 1 ? "sample" : "samples", t->frames_before_disc_start,
                    t->frames_before_disc_start == 1 ? "frame" : "frames");
    }
    cyanrip_log(ctx, 0,     "    Start LSN:   %i", t->start_lsn_sig);
    if (t->start_lsn != t->start_lsn_sig)
        cyanrip_log(ctx, 0, " (with offset: %i)\n", t->start_lsn);
    else
        cyanrip_log(ctx, 0, "\n");

    /* `end_lsn` differs from `end_lsn_sig` for two independent reasons: the
     * read offset, and the CD-Extra inter-session gap removed from the last
     * audio track when the disc's last track is data. Both used to print
     * ` (with offset: %i)`, so on an Enhanced CD an 11400-frame session
     * adjustment was reported as a read offset -- a field normally worth one
     * frame. One label, two causes, and the reader cannot tell which.
     *
     * The offset-only wording is UNCHANGED, byte for byte, because that is the
     * case on every disc without a trailing data track and Platterpus parses
     * it. The session-gap case gets its own suffix rather than a reword, so
     * this adds a shape instead of breaking one.
     *
     * "read to" rather than attributing the whole delta to the gap: when a
     * read offset is also in play the number carries both, and naming the gap
     * as the sole cause would be the same defect one step over. The two
     * clauses are each separately true -- that subtraction happened, and the
     * read ended there. */
    cyanrip_log(ctx, 0,     "    End LSN:     %i", t->end_lsn_sig);
    if (t->end_lsn == t->end_lsn_sig)
        cyanrip_log(ctx, 0, "\n");
    else if (t->end_lsn_session_gap)
        cyanrip_log(ctx, 0, " (less %i frame CD-Extra session gap, read to: %i)\n",
                    t->end_lsn_session_gap, t->end_lsn);
    else
        cyanrip_log(ctx, 0, " (with offset: %i)\n", t->end_lsn);

    /* The gap cut above with no answer to say there is a second session: the
     * last-session query failed, which a drive on macOS, FreeBSD or AIX and
     * every image does, and the frames came off by assumption. Since .35, as
     * Platterpus's lap 4 S17 answered our lap 3 S25: the cut is kept, and
     * the block says the session layout was not determined. */
    if (t->session_gap_assumed)
        cyanrip_log(ctx, 0, "    Session gap: not determined (the last-session query failed; "
                            "%i frames cut by assumption)\n", t->end_lsn_session_gap);

    if (t->frames_after_disc_end) {
        const long n = crip_silence_samples(t->frames_after_disc_end,
                                            t->partial_frame_byte_offs, 0);
        cyanrip_log(ctx, 0, "    Appended:    %li %s of silence (%i %s past the last audio sector, not read)\n",
                    n, n == 1 ? "sample" : "samples", t->frames_after_disc_end,
                    t->frames_after_disc_end == 1 ? "frame" : "frames");
    }

    /* Under -O, the frames this track read outside the disc, each read once,
     * and how many the drive refused (round 35). Not `Overread:`, which is the
     * disc header's frame count from the offset: a second line of one name at
     * another level is the ambiguity this log has already paid for twice. */
    if (t->overread_frames)
        cyanrip_log(ctx, 0, "    Beyond disc: %i of %i frames refused (written as silence)\n",
                    t->overread_refused, t->overread_frames);

    /* Frames paranoia gave no audio for, silent until `.43`: with one bad
     * sector in them, nine in ten read when asked for by themselves (US-97;
     * our round 49 lap 1). Not said to be right: nothing verified them. Nor
     * is the rest said to be silent: one that would not read, or did not fit
     * what paranoia had of it, can hold audio in part. */
    if (t->filled_in.frames)
        cyanrip_log(ctx, 0, "    Filled in:   %i %s read without paranoia: "
                            "%i used, unverified; %i not filled\n",
                    t->filled_in.frames, t->filled_in.frames == 1 ? "frame" : "frames",
                    t->filled_in.frames - t->filled_in.not_filled, t->filled_in.not_filled);
}

void cyanrip_log_gap_not_found(cyanrip_ctx *ctx, const cyanrip_track *t)
{
    /* A search that failed has no LSN either, and skipping it silently
     * made the list's silence read as no pregap: a rip of selected tracks
     * prints only their blocks, so for every other track this list is
     * the only record, and with every search failed it said `None
     * signalled`. Found in round 30 lap 15 (S10); this wording is round
     * 31 lap 1 S27's, which Platterpus's lap 2 S15 accepted and their
     * 0.7.101 reads. Its reason is the track block's, in the same words.
     *
     * Narrowed to one sector, it gives both lengths as the track block does,
     * counted to the same INDEX 01 (our round 38 lap 1 S8; Platterpus's lap
     * 2 S8 (c) asked what this row prints). Here since `.29`, from
     * cyanrip_main.c, so tests/logrender.c can build the state no image
     * reaches: an image's sub-channel is unreadable. */
    const lsn_t undecided = crip_pregap_undecided_lsn(t);
    if (undecided != CDIO_INVALID_LSN)
        cyanrip_log(ctx, 0, "    pregap of track %i: %i or %i frames (undecided)\n",
                    t->number, t->start_lsn_sig - (undecided + 1),
                    t->start_lsn_sig - undecided);
    else
        cyanrip_log(ctx, 0, "    pregap of track %i unknown (%s)\n", t->number,
                    t->pregap_source == CYANRIP_PREGAP_SRC_ERR_READ ?
                    "sub-channel unreadable" : "sub-channel search bounds did not meet");
}

void cyanrip_log_pregap_searches(cyanrip_ctx *ctx)
{
    /* Every track a sub-channel search ran on, ripped or not, with what that
     * search saw. `Pregap search:` is printed only in a ripped track's block,
     * while `Gaps:` names every track, so on round 36's Full run of
     * 2026-10-28 the 21 .27 logs that did not rip the reference disc's track 9
     * listed its pregap as unknown or 95 with nothing saying why (our round
     * 36 lap 16 S10, which Platterpus's lap 17 S4 accepted). Each line is the
     * track block's record word for word, which
     * sc_pregap_search_record_listed() holds, and names the disc's track,
     * which a -p split leaves as it was. Nothing is printed when no search
     * ran, as when the TOC gave every pregap. Here since `.40`, from
     * cyanrip_main.c, so tests/logrender.c can build what no image reaches. */
    int searched = 0, reread = 0;
    for (int i = 0; i < ctx->nb_tracks; i++) {
        searched += !!ctx->tracks[i].pregap_stats.searched;
        reread += ctx->tracks[i].pregap_stats.rawpw != CYANRIP_PREGAP_RAWPW_NONE;
    }
    if (!searched)
        return;

    /* The record's, not a person's at a terminal (S22) */
    cyanrip_log_hold_stdout(ctx, 1);
    cyanrip_log(ctx, 0, "Pregap searches:\n");
    for (int i = 0; i < ctx->nb_tracks; i++) {
        const cyanrip_track *t = &ctx->tracks[i];
        const struct cyanrip_pregap_stats *st = &t->pregap_stats;
        char undecided[64];
        if (!st->searched)
            continue;
        cyanrip_log(ctx, 0, "    track %i: %i sectors asked; %i reads failed the CRC; "
                    "%i sectors gave no frame passing it; %i frames were another "
                    "sector's; %i had no address; frames answer %+i sectors off%s%s\n",
                    t->cd_track_number, st->asked, st->crc_failed, st->no_frame,
                    st->elsewhere, st->no_address, st->shift,
                    st->harder ? "; 200-retry pass ran" : "",
                    pregap_search_undecided(undecided, sizeof(undecided), t));
    }
    cyanrip_log(ctx, 0, "\n");

    /* The re-reads the same way, since `.40`: `Pregap re-read:` too is only
     * in a ripped track's block, so where one decided a pregap of a track not
     * ripped, `Gaps:` gave the length and nothing said what had read it. A
     * block of its own, since a line in the one above that is not a search's
     * record ends Platterpus's reading of it
     * (platterpus@bb5fe683:src/platterpus/parsers/cyanrip_disc_blocks.py:39). */
    if (reread) {
        cyanrip_log(ctx, 0, "Pregap re-reads:\n");
        for (int i = 0; i < ctx->nb_tracks; i++) {
            const cyanrip_track *t = &ctx->tracks[i];
            const struct cyanrip_pregap_stats *st = &t->pregap_stats;
            char outcome[96], to[32];
            if (pregap_reread_outcome(outcome, sizeof(outcome), st))
                cyanrip_log(ctx, 0, "    track %i: raw P-W of LSN %i%s: %i %s; %i failed "
                            "the CRC; %i frames were another sector's; %s\n",
                            t->cd_track_number, st->left + 1,
                            pregap_lsn_to(to, sizeof(to), st->left, st->right), st->rawpw_reads,
                            crip_reads(st->rawpw_reads), st->rawpw_crc_failed,
                            st->rawpw_elsewhere, outcome);
        }
        cyanrip_log(ctx, 0, "\n");
    }
    cyanrip_log_hold_stdout(ctx, 0);
}

void cyanrip_log_track_end(cyanrip_ctx *ctx, cyanrip_track *t)
{
    /* What's read includes the frames the offset needs, the track doesn't */
    char length[16];

    /* From nb_samples, not t->frames. setup_track_lsn() widens t->frames by a
     * frame at whichever end the read offset shifts into, so with a nonzero -s
     * an interior track's t->frames is one greater than the track really is and
     * the duration printed a frame (13.3 ms) long. The sample count is
     * deliberately taken before that adjustment, which is why the same log
     * simultaneously reported "Samples: 176400" (exactly 00:04.00) and
     * "Duration: 00:04.01". Found on bovinemagnet/cyanrip 3eb6e22 and
     * reproduced here.
     *
     * The error is not always +1. The offset shifts both ends of the range; a
     * track clamped at a disc boundary has the shift removed at one end only,
     * so its error inverts -- measured -1 on the last track at -s +667 and on
     * the first track at -s -667. Anything that "adds a frame back" is
     * therefore wrong on the boundary track of every disc.
     *
     * Not from end_lsn_sig - start_lsn_sig either, which is what the Frames:
     * line below prints. Since upstream's a95bc41 those are taken after the
     * pregap handling, but a CD-Extra session gap is left inside them (see
     * where they are set), so on that track they describe the TOC's span and
     * not what was ripped. nb_samples is computed after the merge and before
     * the offset, which is exactly the span whose duration this is.
     *
     * A data track has no samples, and no offset moves it: its frames are its
     * length (upstream's 7ba4a3f, the same fix, with this branch). */
    cyanrip_frames_to_duration(t->track_is_data ? t->frames :
                               t->nb_samples / (CDIO_CD_FRAMESIZE_RAW >> 2),
                               length);

    /* Both flags, since .36 reads the sub-code's on every audio track (our
     * round 43 lap 1 S14, Platterpus's lap 2 S7, whose reader takes a value
     * starting `none` as no pre-emphasis). A bare `none detected` is both
     * read and neither set; `(TOC; subcode not read)` is an image, a drive
     * that does not report reading the sub-channel, a read that failed, or
     * one that answered for another track. A data track's line is .35's: it
     * is read for neither flag. */
    cyanrip_log(ctx, 0, "  Preemphasis:   ");
    if (!t->preemphasis) {
        if (t->preemphasis_subcode_read || t->track_is_data)
            cyanrip_log(ctx, 0, "none detected");
        else
            cyanrip_log(ctx, 0, "none detected (TOC; subcode not read)");

        if (ctx->settings.force_deemphasis)
            cyanrip_log(ctx, 0, " (deemphasis forced)\n");
        else
            cyanrip_log(ctx, 0, "\n");
    } else {
        if (t->preemphasis_in_toc && t->preemphasis_in_subcode)
            cyanrip_log(ctx, 0, "present (TOC and subcode)");
        else if (t->preemphasis_in_toc && t->preemphasis_subcode_read)
            cyanrip_log(ctx, 0, "present (TOC; subcode says none)");
        else if (t->preemphasis_in_toc)
            cyanrip_log(ctx, 0, "present (TOC; subcode not read)");
        else
            cyanrip_log(ctx, 0, "present (subcode; TOC says none)");

        if (crip_deemphasis_active(ctx, t))
            cyanrip_log(ctx, 0, " (deemphasis applied)\n");
        else
            cyanrip_log(ctx, 0, "\n");
    }

    /* The ISRC read from the disc, as the --diagnostics record's isrc_disc
     * and isrc_disc_reason give it (round 35, Platterpus's TASKS R20). The
     * Metadata block's ISRC: is what the files carry, which a caller's -t
     * decides unless --prefer-disc-isrc is given, so it says nothing of what
     * the disc holds; this line does. `none` is libcdio answering with no
     * usable ISRC, and `unknown` a read that was not made or did not finish:
     * each with its reason, word for word the record's. A code that is not
     * an ISO 3901 code is printed with its reason in the same shape, the code
     * where `none` or `unknown` stands (round 35, our lap 4 S5). */
    if (!t->track_is_data) {
        if (t->isrc_disc && !t->isrc_disc_malformed)
            cyanrip_log(ctx, 0, "  Disc ISRC:     %s\n", t->isrc_disc);
        else
            cyanrip_log(ctx, 0, "  Disc ISRC:     %s (%s)\n",
                        t->isrc_disc ? t->isrc_disc :
                        t->extra_read && t->isrc_disc_none ? "none" : "unknown",
                        t->extra_read && t->isrc_disc_reason ?
                        t->isrc_disc_reason : "not read");
    }

    cyanrip_log(ctx, 0, "\n  Properties:\n");

    if (t->track_is_data) {
        cyanrip_log(ctx, 0, "    Data bytes:  %i (%.2f Mib)\n",
                    t->frames*CDIO_CD_FRAMESIZE_RAW,
                    t->frames*CDIO_CD_FRAMESIZE_RAW / (1024.0 * 1024.0));
        cyanrip_log(ctx, 0, "    Frames:      %u\n", t->end_lsn_sig - t->start_lsn_sig + 1);
        print_offsets(ctx, t);

        if (t->computed_crcs) {
            cyanrip_log(ctx, 0, "\n  CRC32:         %08X\n", t->eac_crc);
            if (!t->edc_sectors)
                cyanrip_log(ctx, 0, "  Sector EDC:    none to check\n");
            else if (t->edc_errors)
                cyanrip_log(ctx, 0, "  Sector EDC:    %i of %i sectors mismatched\n",
                            t->edc_errors, t->edc_sectors);
            else
                cyanrip_log(ctx, 0, "  Sector EDC:    all %i sectors match\n", t->edc_sectors);
        }

        if (!ctx->settings.disable_data_tracks) {
            cyanrip_log(ctx, 0, "\n  File(s):\n");
            for (int f = 0; f < ctx->settings.outputs_num; f++) {
                char *path = crip_get_path(ctx, CRIP_PATH_DATA, 0,
                                           &crip_fmt_info[ctx->settings.outputs[f]],
                                           t);
                cyanrip_log(ctx, 0, "    %s\n", path);
                av_free(path);
            }
        }

        cyanrip_log(ctx, 0, "\n");
        return;
    }

    cyanrip_log(ctx, 0, "    Duration:    %s\n", length);
    cyanrip_log(ctx, 0, "    Samples:     %zu\n", t->nb_samples);
    cyanrip_log(ctx, 0, "    Frames:      %u\n", t->end_lsn_sig - t->start_lsn_sig + 1);
    if (t->computed_crcs) {
        /* "Sample peak level", not "Peak level": a bare "Peak level" does not
         * say *which* peak, and a true peak is reported directly below it.
         * Both are named "... peak level" rather than "... peak" so neither can
         * be confused with libavfilter's own "  Sample peak:" / "  True peak:"
         * headings, which are FFmpeg's wording and move when FFmpeg does. */
        cyanrip_log(ctx, 0, "    Sample peak level: %.1f%% (%.1f dBFS)\n",
                    100.0 * pow(10.0, t->ebu_sample_peak / 20.0),
                    t->ebu_sample_peak);
        cyanrip_log(ctx, 0, "    True peak level:   %.1f dBFS\n", t->ebu_true_peak);
        print_peak_disagreement(ctx, "    ", t->ebu_sample_peak,
                                t->direct_sample_peak);
        print_read_path_disagreement(ctx, "    ", t->input_sample_peak,
                                     t->sample_peak_rel_amp);
        /* EBU R128 loudness, ours rather than libavfilter's. The values were
         * already computed and held per track and then discarded -- the same
         * dead-field shape as the sample and true peaks above. Until now the
         * only place a consumer could read integrated loudness or loudness
         * range was FFmpeg's own summary block, whose wording is not ours and
         * moves when FFmpeg does (Platterpus, round 5 A5).
         *
         * "(R128)" is not decoration. libavfilter's own summary block already
         * prints headings spelled exactly "Integrated loudness:" and "Loudness
         * range:", so an unqualified label here would collide with it and a
         * consumer grepping the field name would match two different lines --
         * the same defect that made a bare "Peak level" ambiguous once a true
         * peak was printed beneath it.
         *
         * Units are not interchangeable: loudness is LUFS (absolute), range is
         * LU (a difference), and the LRA bounds are LUFS again. */
        cyanrip_log(ctx, 0, "    Integrated loudness (R128): %.1f LUFS\n",
                    t->ebu_integrated);
        cyanrip_log(ctx, 0, "    Loudness range (R128):      %.1f LU (%.1f to %.1f LUFS)\n",
                    t->ebu_range, t->ebu_lra_low, t->ebu_lra_high);
    }
    if (t->rip_time_us > 0) {
        /* Two significant figures below 1x, and one decimal from 1x up as
         * before. One decimal printed `0.0x` for track 18 of the 2026-10-04
         * run, 267 s of audio in 8,161 s, which is 0.033x: a speed of zero.
         * Three decimals at most, because Platterpus's `_TRACK_SPEED` reads
         * `\.\d{1,3}`, so below 0.0005x this still prints 0.000x. Round 30.
         *
         * UNDER -Z, THE KEPT READ'S SPEED ALONE. The track's clock runs from
         * before the first pass to after the encode, so five reads at about
         * 7x each printed 1.4x for track 11 of the damaged disc's securing
         * pass on 2026-10-21: a rate the drive never read at. Platterpus
         * folds the value into its estimate of the drive's speed, which wants
         * the read's own rate (our round 36 lap 8 S27, their lap 9 S18).
         * Elapsed: below stays the time the track took. A track block prints
         * only for a track that finished, which under -Z means a kept read,
         * so the line is left out only in a case no finished track reaches. */
        const int64_t read_us = ctx->settings.ripping_retries ? t->kept_read_us
                                                             : t->rip_time_us;
        if (read_us > 0) {
            const double speed = (t->frames / 75.0) / (read_us / 1000000.0);
            cyanrip_log(ctx, 0, "    Extraction speed:  %.*fx\n",
                        speed >= 1.0 ? 1 : speed >= 0.1 ? 2 : 3, speed);
        }
        cyanrip_log(ctx, 0, "    Elapsed:            %.2f s\n", t->rip_time_us / 1000000.0);
        /* When the read the files carry began, in UTC. Elapsed: says how
         * long the track took and never when, and a -Z track's kept read can
         * be any of its passes, so a log that supersedes a track had no read
         * time to stand on. Our round 36 lap 4 S13 proposed this line and
         * Platterpus's lap 3 S6 accepted it as given; marking a track
         * superseded stays theirs. No line when the time cannot be read. */
        char began[32];
        if (t->kept_read_began &&
            !crip_iso8601_utc(began, sizeof(began), t->kept_read_began))
            cyanrip_log(ctx, 0, "    Kept read began:    %s\n", began);
    }

    print_offsets(ctx, t);

    int has_ar = t->ar_db_status == CYANRIP_ACCUDB_FOUND;

    if (t->computed_crcs) {
        cyanrip_log(ctx, 0, "\n  EAC CRC32:     %08X", t->eac_crc);
        if (t->total_repeats)
            cyanrip_log(ctx, 0, " (after %i rips)\n", t->total_repeats);
        else
            cyanrip_log(ctx, 0, "\n");
    }

    switch (t->secure_rip_state) {
    case CYANRIP_SECURE_RIP_CONVERGED:
        cyanrip_log(ctx, 0, "  Secure re-read:  converged after %i reads\n", t->total_repeats);
        break;
    case CYANRIP_SECURE_RIP_LIMIT_HIT:
        cyanrip_log(ctx, 0, "  Secure re-read:  did NOT converge after %i reads (repeat limit hit)\n",
                    t->total_repeats);
        break;
    case CYANRIP_SECURE_RIP_TIME_LIMIT:
        cyanrip_log(ctx, 0, "  Secure re-read:  did NOT converge after %i read%s (time limit of %i s reached)\n",
                    t->total_repeats, t->total_repeats == 1 ? "" : "s",
                    ctx->settings.reread_time_limit);
        break;
    case CYANRIP_SECURE_RIP_STOPPED:
        /* --stop-track-file (round 46 lap 1 S44): the whole reads only; a
         * read it stopped midway is in the Done; line, not this count */
        cyanrip_log(ctx, 0, "  Secure re-read:  did NOT converge after %i read%s (stopped on request)\n",
                    t->total_repeats, t->total_repeats == 1 ? "" : "s");
        break;
    case CYANRIP_SECURE_RIP_AR_MATCHED:
        /* --reread-until-accuraterip (our round 38 lap 16 S13) */
        cyanrip_log(ctx, 0, "  Secure re-read:  matched AccurateRip after %i reads (agreement on %08X overruled)\n",
                    t->total_repeats, t->secure_rip_overruled);
        break;
    case CYANRIP_SECURE_RIP_NA:
    default:
        cyanrip_log(ctx, 0, "  Secure re-read:  not attempted\n");
        break;
    }

    /* EVERY OTHER DISTINCT READ OF A -Z TRACK, AND WHERE IT DIFFERS (round 38;
     * Platterpus's docs/eac-parity.md Part G.5 asks for a line when a read of
     * a second disagrees with the kept one). One line per read that was not
     * kept: its EAC CRC32, how many reads gave it, the seconds of the track
     * whose per-second CRCs differ from the kept read's, counted from 0 with
     * their mm:ss, the first 8 named and the rest counted, and the file
     * --keep-every-read saved it to. A read whose per-second CRCs could not be
     * kept says so instead of naming seconds. One call per line, so the
     * contract row is whole. */
    const crip_read *kr = NULL;
    for (int i = 0; i < t->nb_reads; i++)
        if (t->reads[i].kept)
            kr = &t->reads[i];
    for (int i = 0; kr && i < t->nb_reads; i++) {
        const crip_read *r = &t->reads[i];
        if (r->kept)
            continue;
        AVBPrint where;
        av_bprint_init(&where, 0, AV_BPRINT_SIZE_UNLIMITED);
        if (!r->block_crcs || !kr->block_crcs || r->nb_block_crcs != kr->nb_block_crcs) {
            av_bprintf(&where, "differs from the kept read; which seconds is not known (per-second CRCs not kept)");
        } else {
            int nb = 0;
            for (int j = 0; j < r->nb_block_crcs; j++)
                nb += r->block_crcs[j] != kr->block_crcs[j];
            av_bprintf(&where, "differs from the kept read in second%s ", nb == 1 ? "" : "s");
            for (int j = 0, shown = 0; j < r->nb_block_crcs && shown < 8; j++) {
                if (r->block_crcs[j] == kr->block_crcs[j])
                    continue;
                av_bprintf(&where, "%s%i (%02i:%02i)", shown ? ", " : "", j, j / 60, j % 60);
                shown++;
            }
            if (nb > 8)
                av_bprintf(&where, ", and %i more", nb - 8);
        }
        cyanrip_log(ctx, 0, "  Other read:      %08X, read %i time%s, %s%s%s\n",
                    r->crc, r->count, r->count == 1 ? "" : "s",
                    av_bprint_is_complete(&where) ? where.str : "",
                    r->file ? "; saved as " : "", r->file ? r->file : "");
        av_bprint_finalize(&where, NULL);
    }

    cyanrip_log(ctx, 0, "  AccurateRip:   %s",
                ctx->settings.disable_accurip ? "disabled" :
                has_ar ? "disc found in database" : "not found");
    if (has_ar)
        cyanrip_log(ctx, 0, " (max confidence: %i)\n", t->ar_db_max_confidence);
    else
        cyanrip_log(ctx, 0, "\n");

    if (t->computed_crcs) {
        int match_v1 = has_ar ? crip_find_ar(t, t->acurip_checksum_v1, 0) : 0;
        int match_v2 = has_ar ? crip_find_ar(t, t->acurip_checksum_v2, 0) : 0;

        cyanrip_log(ctx, 0, "    AccurateRip v1:  %08X", t->acurip_checksum_v1);
        if (has_ar && match_v1 > 0)
            cyanrip_log(ctx, 0, " (accurately ripped, confidence %i)\n", match_v1);
        else if (has_ar && (match_v2 < 1))
            cyanrip_log(ctx, 0, " (not found, either a new pressing, or bad rip)\n");
        else
            cyanrip_log(ctx, 0, "\n");

        cyanrip_log(ctx, 0, "    AccurateRip v2:  %08X", t->acurip_checksum_v2);
        if (has_ar && (match_v2 > 0))
            cyanrip_log(ctx, 0, " (accurately ripped, confidence %i)\n", match_v2);
        else if (has_ar && (match_v1 < 0))
            cyanrip_log(ctx, 0, " (not found, either a new pressing, or bad rip)\n");
        else
            cyanrip_log(ctx, 0, "\n");

        if (!has_ar || ((match_v1 < 0) && (match_v2 < 0))) {
            int match_450 = has_ar ? crip_find_ar(t, t->acurip_checksum_v1_450, 1) : 0;
            int threshold_450 = 3*(t->ar_db_max_confidence+1)/4;

            cyanrip_log(ctx, 0, "    AccurateRip 450: %08X", t->acurip_checksum_v1_450);
            /* A zero checksum is meaningless at ANY confidence, not only above
             * the threshold: this arm used to share the match arm's threshold,
             * so a zero found below it printed `(not found)`. */
            if (has_ar && (match_450 > 0) && (t->acurip_checksum_v1_450 == 0x0)) {
                /* A zero checksum compares equal to every other zero in the
                 * database, so the "match" is an artifact of the value and not
                 * evidence about this audio. The old wording said so -- in a
                 * sentence, INSIDE the same parenthetical that carried
                 * "match found, confidence 200". A consumer keying on the
                 * structured parts (a result plus a confidence integer, the
                 * only format-agnostic way to read the line) therefore saw a
                 * confidence-200 verification for audio nothing was compared
                 * against, and a human skimming the log saw one too.
                 *
                 * Now the machine-readable shape agrees with the prose: no
                 * match, no confidence figure. Platterpus, 2026-08-14 hand-off
                 * §3 -- who note they key on the zero CRC rather than on our
                 * wording precisely so their guard survives a backend that
                 * omits the caveat, which is the stronger invariant and is why
                 * this is a log-shape fix rather than a correctness one. */
                cyanrip_log(ctx, 0, " (no comparison possible, a checksum of 0 is meaningless)\n");
            } else if (has_ar && (match_450 > threshold_450)) {
                /* The 450 checksum covers one frame, 588 samples, and this
                 * block is reached only after v1 and v2 both missed. The old
                 * tail, "track is partially accurately ripped", read as mostly
                 * right, and round 26's real test showed it said of a track
                 * whose bytes were wrong. The parenthetical now says what was
                 * matched and what was not. Platterpus reads only
                 * "confidence N" in it, and that stays on the match alone
                 * (their round 27 lap 2 B1). Announced in round 27 lap 4. */
                cyanrip_log(ctx, 0, " (matches AccurateRip, confidence %i, one frame only; whole-track checksums not found)\n",
                            match_450);
            } else if (has_ar && (match_450 > 0)) {
                /* FOUND, AND NOT COUNTED. An entry carries this checksum, at a
                 * confidence the threshold above does not credit, and this
                 * printed `(not found)`, here and upstream (f8ebf48), so the
                 * record denied a lookup result it had. Said with both numbers,
                 * because the threshold is 3*(max+1)/4 in integers and no
                 * fraction of the `max confidence` printed above names it.
                 * "a confidence of %i", never "confidence %i": Platterpus reads
                 * `confidence\s+\d+` in this parenthetical as a match (their
                 * round 27 lap 2 B1), and this is not one. Round 30. */
                cyanrip_log(ctx, 0, " (found in AccurateRip with a confidence of %i, not above %i, "
                            "the threshold for a one-frame match; whole-track checksums not found)\n",
                            match_450, threshold_450);
            } else if (has_ar) {
                cyanrip_log(ctx, 0, " (not found)\n");
            } else {
                cyanrip_log(ctx, 0, "\n");
            }
        } else {
            /* The value all the same, since `.43`: it is one of the four a
             * submission to AccurateRip carries, and a track that ripped well
             * had none in the log. Not looked up, and said so, so that a bare
             * value is not taken for a comparison that found nothing (US-101;
             * our round 48 lap 7 S9, Platterpus's lap 8 S9). */
            cyanrip_log(ctx, 0, "    AccurateRip 450: %08X (not looked up: the whole track matched)\n",
                        t->acurip_checksum_v1_450);
        }

        /* WHEN A FILTER CHANGED THE AUDIO WRITTEN, the lines above describe
         * a different signal from the file's. Every checksum and AccurateRip
         * verdict is of the read, before the filter graph; -H's hdcd puts
         * each 16-bit sample into s32 shifted by 15, so on a disc without
         * HDCD the file is 6.02 dB quieter than the read the checksums
         * matched (our round 37 lap 7 S4), and de-emphasis changes every
         * sample. Nothing in the block said so (the review of 2026-11-03,
         * A6). The filters are named in the order they run, hdcd first,
         * joined by ", ". Our round 38 lap 1 S7, which Platterpus's lap 2 S4
         * accepted; not printed when no filter ran on the track. */
        const int hdcd = ctx->settings.decode_hdcd;
        const int deemph = crip_deemphasis_active(ctx, t);
        if (!t->track_is_data && (hdcd || deemph))
            cyanrip_log(ctx, 0, "  Filtered:      %s%s%s; the checksums and AccurateRip "
                                "verdicts above are of the read, before the filter\n",
                        hdcd ? "hdcd" : "", hdcd && deemph ? ", " : "",
                        deemph ? "de-emphasis" : "");
    }

    cyanrip_log(ctx, 0, "\n  Metadata:\n");

    /* The tags as the muxer was handed them, so the block says what the files
     * carry: keys in capitals, DISCTOTAL beside TOTALDISCS (utils.h). */
    AVDictionary *out_meta = NULL;
    if (crip_output_tags(&out_meta, t->meta) < 0) {
        av_dict_free(&out_meta);
        cyanrip_log(ctx, 0, "    (not listed: out of memory)\n");
    }

    int max_key_len = 0;
    const AVDictionaryEntry *d = NULL;
    while ((d = av_dict_get(out_meta, "", d, AV_DICT_IGNORE_SUFFIX)))
        max_key_len = FFMAX(strlen(d->key), max_key_len);

    d = NULL;
    while ((d = av_dict_get(out_meta, "", d, AV_DICT_IGNORE_SUFFIX))) {
        int key_len = strlen(d->key);
        cyanrip_log(ctx, 0, "    %s: ", d->key);
        for (int i = 0; i < (max_key_len - key_len); i++)
            cyanrip_log(ctx, 0, " ");
        cyanrip_log(ctx, 0, "%s\n", d->value);
    }
    av_dict_free(&out_meta);

    /* The disc's own words for this track, verbatim and separate from the
     * Metadata block above, which by now may have been overwritten by
     * MusicBrainz or by a -t value. Absent when the disc tagged no fields for
     * this track -- the disc-level CD-TEXT line says how many tracks were
     * tagged, so a missing block here is not ambiguous. */
    if (av_dict_count(t->cdtext)) {
        cyanrip_log(ctx, 0, "\n  CD-TEXT:\n");
        print_cdtext_fields(ctx, t->cdtext, "    ");
    }

    /* This track's share of the disc's paranoia work. The disc-level totals at
     * the end say how much effort the rip cost; these say which track cost it,
     * which is the difference between "this disc needed 1749 verifies" and
     * "track 3 needed 1400 of them".
     *
     * THE LAST PASS ONLY when -Z re-read the track, and this comment used to
     * say the opposite -- see the field's declaration in cyanrip_main.h for
     * why. Two blocks in this log carry the heading `Paranoia status counts:`
     * and they mean different things: this one describes the read whose audio
     * was kept, the disc-level one sums every pass of every track. A reader
     * who adds these up expecting the disc total is short by the re-read
     * factor, and nothing said so.
     *
     * The `Scope:` line is printed ONLY when the track was actually re-read,
     * so a single-pass rip -- which is every rip without -Z, and every disc
     * where -Z converged first time -- is byte-identical to before. It is
     * additive for the same reason the End LSN session-gap suffix is: this
     * removes an ambiguity without moving a line anybody parses.
     *
     * Data tracks are read outside paranoia, so they have none. */
    if (!t->track_is_data) {
        cyanrip_log(ctx, 0, "\n  Paranoia status counts:\n");
        if (t->total_repeats > 1)
            cyanrip_log(ctx, 0, "    Scope:         the last of %i reads; "
                                "the disc totals below sum all of them\n",
                        t->total_repeats);
        if (!print_paranoia_counts(ctx, t->paranoia_status, "    "))
            cyanrip_log(ctx, 0, "    none\n");
    }

    if (!ctx->settings.disable_coverart_embedding && (t->art.source_url || ctx->nb_cover_arts)) {
        const char *codec_name = NULL;
        CRIPArt *art = &t->art;
        if (!art->source_url) {
            int i;
            for (i = 0; i < ctx->nb_cover_arts; i++)
                if (!strcmp(dict_get(ctx->cover_arts[i].meta, "title"), "Front"))
                    break;
            art = &ctx->cover_arts[i == ctx->nb_cover_arts ? 0 : i];
        }

        if (art->pkt && art->params) {
            const AVCodecDescriptor *cd = avcodec_descriptor_get(art->params->codec_id);
            if (cd)
                codec_name = cd->long_name;
            else
                codec_name = avcodec_get_name(art->params->codec_id);
        }

        /* WHAT THE FILES HOLD, not what was asked for. The line named an AV1
         * cover in a FLAC whose muxer had dropped it (the review of
         * 2026-11-03, B6). An output holds a picture as
         * crip_fmt_holds_picture() says; every output holding it prints the
         * cover, none prints `none` with why and where the cover went, and
         * some prints the cover and names each output that does not. A
         * track's own cover is not saved, so its `none` names no file. Our
         * round 38 lap 1 S9, which Platterpus's lap 2 S6 accepted, with the
         * two cases our lap 3 S14 and S15 add. -I rips nothing and says
         * what it would have embedded, as before. */
        int nb_hold = 0;
        for (int f = 0; f < ctx->settings.outputs_num && art->params; f++)
            nb_hold += crip_fmt_holds_picture(&crip_fmt_info[ctx->settings.outputs[f]],
                                              art->params->codec_id);
        char name[32] = "";
        const char *article = "a";
        if (art->params)
            crip_picture_name(art->params->codec_id, name, sizeof(name), &article);

        if (ctx->settings.print_info_only) {
            cyanrip_log(ctx, 0, "\n  Embedded cover art:\n    %s: %s\n",
                        dict_get(art->meta, "title"), art->source_url);
        } else if (!art->params) {
            /* Not reached: a cover that cannot be read ends the run in
             * crip_fill_coverart(), before any track. Nothing is claimed. */
        } else if (!nb_hold && art == &t->art) {
            cyanrip_log(ctx, 0, "\n  Embedded cover art: none (the output cannot hold %s %s picture)\n",
                        article, name);
        } else if (!nb_hold) {
            /* Each output's copy of the disc's cover, in one value, so the
             * line is one call and one contract row */
            AVBPrint saved;
            av_bprint_init(&saved, 0, AV_BPRINT_SIZE_UNLIMITED);
            for (int f = 0; f < ctx->settings.outputs_num; f++) {
                char *path = crip_get_path(ctx, CRIP_PATH_COVERART, 0,
                                           &crip_fmt_info[ctx->settings.outputs[f]], art);
                av_bprintf(&saved, "%s%s", f ? ", " : "", path ? path : "");
                av_free(path);
            }
            cyanrip_log(ctx, 0, "\n  Embedded cover art: none (the output cannot hold %s %s picture; saved as %s)\n",
                        article, name, av_bprint_is_complete(&saved) ? saved.str : "");
            av_bprint_finalize(&saved, NULL);
        } else {
            cyanrip_log(ctx, 0, "\n  Embedded cover art:\n    %s: %ix%i %s\n",
                        dict_get(art->meta, "title"), art->params->width, art->params->height, codec_name);
            for (int f = 0; f < ctx->settings.outputs_num; f++) {
                const cyanrip_out_fmt *cfmt = &crip_fmt_info[ctx->settings.outputs[f]];
                if (!crip_fmt_holds_picture(cfmt, art->params->codec_id))
                    cyanrip_log(ctx, 0, "    not in the %s file: the output cannot hold %s %s picture\n",
                                cfmt->ext, article, name);
            }
        }
    }

    cyanrip_log(ctx, 0, "\n  File(s):\n");
    for (int f = 0; f < ctx->settings.outputs_num; f++) {
        char *path = crip_get_path(ctx, CRIP_PATH_TRACK, 0,
                                   &crip_fmt_info[ctx->settings.outputs[f]],
                                   t);
        cyanrip_log(ctx, 0, "    %s\n", path);
        av_free(path);
    }

    cyanrip_log(ctx, 0, "\n");
}

/* WHICH BUILD WROTE THIS LOG, for whom, and in what round state: the banner,
 * which is contractually the logfile's first line, and the three lines after
 * it. Written as soon as the logs exist, not with the rest of the header.
 *
 * Round 27 found why, through the black-box sweep once every probe had its own
 * sandbox. An invalid -M scheme fails in cyanrip_cue_init(), after
 * cyanrip_log_init() has opened the log and before cyanrip_log_start_report()
 * ran, so the log began with the error, carried no banner and no Handshake:
 * line, and still ended with a full footer and a FUN512. A log that cannot say
 * which build wrote it is the one record a consumer cannot place. Any exit
 * between the two calls did the same.
 *
 * Once only: cyanrip_log_start_report() calls this too, which is what prints
 * the banner on -I and -J runs, where no log is opened. */
static void crip_log_identity(cyanrip_ctx *ctx)
{
    if (ctx->identity_logged)
        return;
    ctx->identity_logged = 1;

    cyanrip_log(ctx, 0, "cyanrip %s (%s-g%s)\n", PROJECT_VERSION_STRING,
                PROJECT_FORK_ID, vcstag);
    if (crip_invocation)
        cyanrip_log(ctx, 0, "Invoked as:     %s\n", crip_invocation);

    /* Whether this build came from a tree whose handshake round had closed --
     * i.e. whether both projects had affirmatively agreed on this pair. A rip
     * from a mid-round working tree is a different provenance from a rip by a
     * mutually-verified release, and a record read months later cannot tell
     * them apart unless the log says. Compiled in from docs/handshake/ by
     * tools/gen-handshake-state.py, so the round state is derived rather than
     * asserted.
     *
     * The RELEASE half cannot be derived and now says so. No artifact inside a
     * commit can name that commit, so a build cannot establish from its own
     * tree that it is the published one -- round 10 measured the previous
     * attempt at 0 for 16. It is declared at build time instead, and carries
     * the same disclaimer `Consumer:` does, for the same reason: an assertion
     * we did not check must never render as one we did.
     *
     * Silence would have been the trap. Before round 10 a released build
     * printed no suffix at all, so the strongest claim in the line was made by
     * omission -- the `Cache defeat:` defect exactly inverted, where a reader
     * who greps the field is entitled to believe more than we established. */
    /* For the record, not for a person at a terminal (S22) */
    cyanrip_log_hold_stdout(ctx, 1);
    cyanrip_log(ctx, 0, "Handshake:      %s%s\n", HANDSHAKE_STATE,
                HANDSHAKE_RELEASED ? " -- released build"
                                   : " -- NOT a released build");
    /* And beneath the other arm, why: `NOT a released build` said more than
     * an undeclared build knows, since a build of the released commit made
     * without the declaration prints it, as round 43's runs did (US-48;
     * our round 43 lap 1 S54, Platterpus's lap 2 S10). The arm is kept,
     * since Platterpus reads it by substring, and the qualifier says which
     * of the two ways tools/gen-handshake-state.py came to it. A declared
     * build with no handshake record to read is neither, and has none. */
    if (HANDSHAKE_RELEASED)
        cyanrip_log(ctx, 0, "                (declared at build time, not verified by cyanrip)\n");
    else if (HANDSHAKE_WITHDRAWN)
        cyanrip_log(ctx, 0, "                (declared at build time, withdrawn: git reported changes in the tree)\n");
    else if (!HANDSHAKE_DECLARED)
        cyanrip_log(ctx, 0, "                (not declared at build time; whether this commit was published is not checked by cyanrip)\n");

    /* Who asked for this rip, verbatim as they identified themselves. We
     * cannot check it: this is what the caller said, not what we verified, and
     * the line says so rather than implying we confirmed a peer version. */
    cyanrip_log(ctx, 0, "Consumer:       %s\n",
                ctx->settings.consumer_id ? ctx->settings.consumer_id
                                          : "not identified (no --consumer given)");
    if (ctx->settings.consumer_id)
        cyanrip_log(ctx, 0, "                (reported by the caller, not verified by cyanrip)\n");
    cyanrip_log_hold_stdout(ctx, 0);
}

void cyanrip_log_start_report(cyanrip_ctx *ctx)
{
    crip_log_identity(ctx);
    cdio_hwinfo_t hwinfo;
    const int hwinfo_success = cdio_get_hwinfo(ctx->cdio, &hwinfo);
    /* On a disc image libcdio's hwinfo names its own image driver, `libcdio
     * CDRWIN`, where a drive's vendor and model would be, so the line said a
     * drive was used. It says none was, and which driver read the image (our
     * round 36 lap 12 S11 (b), accepted by Platterpus's lap 13 S5), keeping
     * the revision, libcdio's CDIO_VERSION cut to four characters, which is
     * the only place a log names libcdio's version and which the golden
     * reference's library check reads (our round 37 lap 3). */
    if (!hwinfo_success)
        cyanrip_log(ctx, 0, "Drive used:     error retrieving drive info\n");
    else if (ctx->is_image)
        cyanrip_log(ctx, 0, "Drive used:     none (disc image, read by libcdio's %s driver, revision %s)\n",
                    hwinfo.psz_model, hwinfo.psz_revision);
    else
        cyanrip_log(ctx, 0, "Drive used:     %s %s (revision %s)\n", hwinfo.psz_vendor, hwinfo.psz_model, hwinfo.psz_revision);
    cyanrip_log(ctx, 0, "System device:  %s\n", ctx->settings.dev_path);
    if (ctx->drive->drive_model)
        cyanrip_log(ctx, 0, "Device model:   %s\n", ctx->drive->drive_model);
    /* Sign printed separately, so the magnitude is taken as unsigned: abs() on
     * INT32_MIN is undefined and printed "--2147483648" here before -s was
     * bounded. The bound makes that unreachable; this makes it undefined-free
     * regardless, because a log line is an archival claim and must not depend
     * on a caller staying in range. */
    const uint32_t offs_mag = ctx->settings.offset < 0
                              ? -(uint32_t)ctx->settings.offset
                              : (uint32_t)ctx->settings.offset;
    cyanrip_log(ctx, 0, "Offset:         %c%u %s\n",
                ctx->settings.offset >= 0 ? '+' : '-', offs_mag,
                offs_mag == 1 ? "sample" : "samples");
    cyanrip_log(ctx, 0, "%s%c%i %s\n",
                ctx->settings.over_under_read_frames < 0 ? "Underread:      " : "Overread:       ",
                ctx->settings.over_under_read_frames >= 0 ? '+' : '-',
                abs(ctx->settings.over_under_read_frames),
                abs(ctx->settings.over_under_read_frames) == 1 ? "frame" : "frames");
    cyanrip_log(ctx, 0, "%s%s\n",
                ctx->settings.over_under_read_frames < 0 ? "Underread mode: " : "Overread mode:  ",
                ctx->settings.overread_leadinout ? "read in lead-in/lead-out" : "fill with silence in lead-in/lead-out");
    /* Without -S nothing asks the drive whether it can change speed:
     * libcdio's MMC page parser never sets CDIO_DRIVE_CAP_MISC_SELECT_SPEED,
     * and on macOS it is set for every drive whose features it reads, so the
     * line said `unchangeable` or `changeable` of no answer. The wordings are
     * crip_speed_text()'s and crip_c2_text()'s, which tests/drivecaps.c holds
     * on the arms no image reaches. */
    char speed[64];
    cyanrip_log(ctx, 0, "Speed:          %s\n",
                crip_speed_text(speed, sizeof(speed), ctx->settings.speed,
                                ctx->is_image, ctx->speed_failed));
    /* What the drive declares it reads at, after any -S was sent, beside
     * what was asked of it; never a measurement, which is `Extraction
     * speed:` (crip_drive_speed_text()). */
    char drive_speed[96];
    cyanrip_log(ctx, 0, "Drive speed:    %s\n",
                crip_drive_speed_text(drive_speed, sizeof(drive_speed),
                                      ctx->is_image, &ctx->drive_performance));
    cyanrip_log(ctx, 0, "C2 errors:      %s\n",
                crip_c2_text(ctx->is_image,
                             !!(ctx->rcap & CDIO_DRIVE_CAP_ERROR),
                             !!(ctx->rcap & CDIO_DRIVE_CAP_READ_C2_ERRS),
                             crip_c2_feature(&ctx->drive_configuration),
                             ctx->read_c2_active));
    cyanrip_log(ctx, 0, "Accurate stream: %s\n", crip_accurate_stream_text(ctx->accurate_stream));
    /* --measure-accurate-stream only: what reading the disc found, under the
     * line that says what the drive declares, which stays as it was
     * (crip_stream_measured_text(), whose every wording
     * tests/accuratestream.c holds) */
    if (ctx->settings.measure_accurate_stream) {
        char measured[512];
        cyanrip_log(ctx, 0, "Accurate stream measured: %s\n",
                    crip_stream_measured_text(measured, sizeof(measured),
                                              &ctx->stream_measured));
    }
    char recordable[128];
    cyanrip_log(ctx, 0, "Recordable:     %s\n",
                crip_recordable_value(recordable, sizeof(recordable), ctx->disc_profile,
                                      &ctx->drive_atip));
    /* --lock-tray only (our round 44 lap 3 S18): what the lock cyanrip asked
     * for came to, crip_tray_lock_text()'s wordings, which tests/drivecaps.c
     * holds on every arm. */
    if (ctx->tray_lock_asked) {
        char tray[192];
        cyanrip_log(ctx, 0, "Tray lock:      %s\n",
                    crip_tray_lock_text(tray, sizeof(tray), ctx->tray_lock,
                                        ctx->tray_lock_sense_read, ctx->tray_lock_sense,
                                        ctx->tray_lock_sense_len, ctx->tray_lock_rc_text));
    }
    print_cdtext(ctx);
    /* Name the library that actually encodes the audio, not just the ripper.
     * cyanrip encodes in-process through libavformat/libavcodec, so the FLAC
     * vendor string in the output files reads "LavfNN.nn.nn" and the log --
     * the archival record -- named the ripper and not the encoder. Two rips
     * made against different FFmpeg majors were indistinguishable from the log
     * alone. */
    cyanrip_log(ctx, 0, "Encoder:        libavformat %i.%i.%i, libavcodec %i.%i.%i (%s)\n",
                LIBAVFORMAT_VERSION_MAJOR, LIBAVFORMAT_VERSION_MINOR, LIBAVFORMAT_VERSION_MICRO,
                LIBAVCODEC_VERSION_MAJOR, LIBAVCODEC_VERSION_MINOR, LIBAVCODEC_VERSION_MICRO,
                av_version_info());
    /* .39 (round 46): the libraries that read the disc, as the loaded
     * libraries report themselves at run time, not as built. EAC's log
     * opens by naming its engine; ours named the encoder only, so two rips
     * read through different libcdio-paranoia releases could not be told
     * apart from the log: *"libcdio-paranoia's version is still not
     * printed"* (platterpus@4eee661a:docs/eac-parity.md:432, Part B's
     * "Extraction engine"). Each string is printed whole, escaped as every
     * value is, since the library writes it. */
    cyanrip_log(ctx, 0, "Read libraries: libcdio %s; libcdio-paranoia %s\n",
                cdio_version_string, cdio_paranoia_version());
    if (ctx->settings.paranoia_level == crip_max_paranoia_level)
        cyanrip_log(ctx, 0, "Paranoia level: %s\n", "max");
    else if (ctx->settings.paranoia_level == 0)
        cyanrip_log(ctx, 0, "Paranoia level: %s\n", "none");
    else
        cyanrip_log(ctx, 0, "Paranoia level: %i\n", ctx->settings.paranoia_level);
    /* `Frame retries:` named half of what -r does: it caps paranoia's
     * per-frame retries at cyanrip_main.c:534 AND the whole-track repeat
     * ceiling at :1011, and the log printed a bare number with nothing
     * saying they were one knob. Renamed with Platterpus's assent, round
     * 20 lap 2 §0.2; their parser accepts both labels permanently so the
     * eight acceptance logs already filed under docs/ still read. */
    /* And one knob is not always one number: the per-frame half is rounded up
     * to a multiple of 5 before it reaches libcdio-paranoia, which checks the
     * limit only at multiples of 5 (crip_frame_retry_limit()). When the two
     * differ the line says both, because "per frame" would otherwise claim a
     * limit the library never applies. The leading number stays the -r value,
     * which is what tools/probe-argv-surface.py and every consumer read. */
    if (crip_frame_retry_limit(ctx->settings.max_retries) == ctx->settings.max_retries)
        cyanrip_log(ctx, 0, "Retry limit:    %i (per frame, and per whole-track re-read)\n",
                    ctx->settings.max_retries);
    else
        cyanrip_log(ctx, 0, "Retry limit:    %i (per whole-track re-read; %i per frame, "
                    "rounded up to a multiple of 5, the only values libcdio-paranoia checks)\n",
                    ctx->settings.max_retries,
                    crip_frame_retry_limit(ctx->settings.max_retries));
    /* Printed only when the option is given, so a log without it reads as
     * every log before it (our round 36 lap 10 S11). */
    if (ctx->settings.reread_time_limit)
        cyanrip_log(ctx, 0, "Re-read limit:  %i s a track, checked between whole-track reads\n",
                    ctx->settings.reread_time_limit);
    print_cache_model(ctx);
    cyanrip_log(ctx, 0, "HDCD decoding:  %s\n", ctx->settings.decode_hdcd ? "enabled" : "disabled");

    cyanrip_log(ctx, 0, "Album Art:      %s", ctx->nb_cover_arts == 0 ? "none" : "");
    for (int i = 0; i < ctx->nb_cover_arts; i++) {
        const char *title = dict_get(ctx->cover_arts[i].meta, "title");
        const char *source = dict_get(ctx->cover_arts[i].meta, "source");
        cyanrip_log(ctx, 0, "%s%s%s%s%s", title,
                    source ? " (From: " : "",
                    source ? source : "",
                    source ? ")" : "",
                    i != (ctx->nb_cover_arts - 1) ? ", " : "");
    }
    cyanrip_log(ctx, 0, "\n");

    cyanrip_log(ctx, 0, "Outputs:        ");
    for (int i = 0; i < ctx->settings.outputs_num; i++)
        cyanrip_log(ctx, 0, "%s%s", cyanrip_fmt_desc(ctx->settings.outputs[i]), i != (ctx->settings.outputs_num - 1) ? ", " : "");
    cyanrip_log(ctx, 0, "\n");
    CLOG("Disc number:    %s\n", ctx->meta, "disc");
    CLOG("Total discs:    %s\n", ctx->meta, "totaldiscs");
    cyanrip_log(ctx, 0, "Disc tracks:    %i\n", ctx->nb_cd_tracks);
    cyanrip_log(ctx, 0, "Tracks to rip:  %s", (ctx->settings.rip_indices_count == -1) ? "all" : !ctx->settings.rip_indices_count ? "none" : "");
    if (ctx->settings.rip_indices_count != -1) {
        for (int i = 0; i < ctx->settings.rip_indices_count; i++)
            cyanrip_log(ctx, 0, "%i%s", ctx->settings.rip_indices[i], i != (ctx->settings.rip_indices_count - 1) ? ", " : "");
    }
    cyanrip_log(ctx, 0, "\n");

    char duration[16];
    cyanrip_frames_to_duration(ctx->duration_frames, duration);

    CLOG("DiscID:         %s\n", ctx->meta, "musicbrainz_discid")
    CLOG("Release ID:     %s\n", ctx->meta, "musicbrainz_albumid")
    CLOG("CDDB ID:        %s\n", ctx->meta, "cddb")
    /* Always, since .35: the code, or `none` (libcdio answered with no usable
     * code) or `unknown` (it was not asked), each with its reason, in
     * `Disc ISRC:`'s shape (crip_fill_mcn()). */
    if (dict_get(ctx->meta, "disc_mcn"))
        cyanrip_log(ctx, 0, "Disc MCN:       %s\n", dict_get(ctx->meta, "disc_mcn"));
    else
        cyanrip_log(ctx, 0, "Disc MCN:       %s (%s)\n",
                    ctx->mcn_none ? "none" : "unknown",
                    ctx->mcn_reason ? ctx->mcn_reason : "not read");
    CLOG("Album:          %s\n", ctx->meta, "album")
    CLOG("Album artist:   %s\n", ctx->meta, "album_artist")

    uint32_t ar_id1, ar_id2, ar_cddb;
    if (crip_get_accurip_ids(ctx, &ar_id1, &ar_id2, &ar_cddb))
        cyanrip_log(ctx, 0, "AccurateRip ID: %08x-%08x-%08x\n", ar_id1, ar_id2, ar_cddb);

    cyanrip_log(ctx, 0, "AccurateRip:    %s\n", ctx->ar_db_status == CYANRIP_ACCUDB_ERROR ? "error" :
                                                ctx->ar_db_status == CYANRIP_ACCUDB_NOT_FOUND ? "not found" :
                                                ctx->ar_db_status == CYANRIP_ACCUDB_FOUND ? "found" :
                                                ctx->ar_db_status == CYANRIP_ACCUDB_MISMATCH ? "mismatch" :
                                                "disabled");

#ifdef HAVE_CHROMAPRINT
    cyanrip_log(ctx, 0, "AcoustID:       %s\n", !crip_acoustid_enabled(ctx) ? "disabled" :
                                                ctx->settings.acoustid_key ? "fingerprinting, submitting accurate rips" :
                                                "fingerprinting, no user API key to submit with");
#else
    cyanrip_log(ctx, 0, "AcoustID:       unsupported (built without libchromaprint)\n");
#endif

    cyanrip_log(ctx, 0, "Total time:     %s\n", duration);

    cyanrip_log(ctx, 0, "\n");

    /* Replay anything said before the logfile existed, so a diagnostic's fate
     * does not depend on *when* it fired.
     *
     * Deliberately here and not in cyanrip_log_init(): flushing at open time
     * put the replay ahead of the version banner, and the banner is
     * contractually the logfile's first line -- the only reliable answer to
     * "is this the fork?". Measured, not assumed: the first version of this
     * produced a log whose first line was the block marker. Emitting it after
     * the header's trailing blank line leaves every header byte where it was
     * and makes the replay its own section. */
    crip_early_flush(ctx);
}

void cyanrip_log_finish_report(cyanrip_ctx *ctx)
{
    char t_s[64];
    crip_iso8601_now(t_s, sizeof(t_s));

    /* A run that failed before the header never replayed what it said before
     * the log opened -- that happens at the end of cyanrip_log_start_report().
     * Replay it here instead, ahead of the footer, so the lines explaining an
     * early failure reach the log. On every other run it has already happened
     * and this does nothing. */
    crip_early_flush(ctx);

    /* Not under -f, which reads to search for an offset and rips nothing, so
     * a tally there counted tracks no rip read (our round 38 lap 1 S6 (b),
     * which Platterpus's lap 2 S3 accepted). */
    if (ctx->ar_db_status == CYANRIP_ACCUDB_FOUND &&
        ctx->not_a_rip != CRIP_OFFSET_SEARCH_ONLY) {
        int accurip_verified = 0;
        int accurip_partial = 0;
        for (int i = 0; i < ctx->nb_tracks; i++) {
            cyanrip_track *t = &ctx->tracks[i];
            /* Only a track whose read FINISHED is in the tally, which makes it
             * a count of per-track `AccurateRip:` lines by construction: the track
             * block is written at the one place audio_ripped is set.
             *
             * It used to count every track in the database. A read interrupted
             * past sector 450 leaves a complete 450 checksum (`Accurip 450:`) -- one
             * sector, so it matches -- beside v1 and v2 over a partial read,
             * which cannot. So every interrupted rip on the rig printed
             * `Tracks ripped partially accurately: 1/14` above `Rip completed:
             * no (interrupted by SIGTERM, 0 of 14 tracks)`, for a track with
             * no block at all: eight filed logs, 2026-09-10 to the round-26
             * real test, and Platterpus's report flagged the disagreement
             * before we did. The -j record already gates its checksums on the
             * same flag for the same reason. */
            if (t->ar_db_status == CYANRIP_ACCUDB_FOUND && t->audio_ripped) {
                int match_v1 = crip_find_ar(t, t->acurip_checksum_v1, 0);
                int match_v2 = crip_find_ar(t, t->acurip_checksum_v2, 0);
                /* A one-frame match counts only where the track's own
                 * `AccurateRip 450:` line says `matches AccurateRip`, which is
                 * printed only when BOTH whole-track lookups missed (< 0).
                 * This tested "not > 0", and the two part on a confidence of
                 * exactly 0, which only a malformed response carries: the
                 * footer then counted a one-frame match the track's lines
                 * never printed. Round 30. */
                if (match_v1 > 0 || match_v2 > 0)
                    accurip_verified++;
                else if (match_v1 < 0 && match_v2 < 0 &&
                         crip_find_ar(t, t->acurip_checksum_v1_450, 1) > (3*(t->ar_db_max_confidence+1)/4) &&
                         t->acurip_checksum_v1_450)
                    accurip_partial++;
            }
        }
        /* Both denominators are the disc's track count, so the two lines are
         * counts over one population and a consumer can add them. The partial
         * line used to divide by (nb_tracks - accurip_verified), i.e. by the
         * tracks that were *not* fully verified, so a disc with 13 of 14 exact
         * and the 14th partial printed "13/14" above "1/1" -- self-referential,
         * and read as a disc-level tally it over-reports. Proposed to
         * Platterpus in round 7 lap 25; the numerators are unchanged.
         *
         * The second line said `Tracks ripped partially accurately`, which
         * claims more than one frame's checksum can: the rest of the track was
         * never compared. Renamed in round 31, as agreed in round 30 (our lap
         * 11 S16, their lap 12 S11), after Platterpus's 0.6.66b1 read both
         * wordings: round 20's order. Same numerator and denominator.
         *
         * The denominator is the disc's AUDIO tracks. It was every track the
         * drive reports, data tracks among them, while a data track never
         * gets an AccurateRip status and so never reaches the numerator: a
         * mixed disc whose audio all verified read `2/3`. Asked by
         * Platterpus's round 36 lap 3 S8; our lap 5 S4 proposed this and
         * their lap 6 S2 accepted it as given.
         *
         * And only the audio tracks the run asked for: every track, or the
         * ones -l names. It divided by the disc's audio tracks whatever -l
         * said, so `-l 1` printed `1/14` over a rip that read one track and
         * matched it (our round 38 lap 1 S6 (a), which Platterpus's lap 2 S3
         * accepted: nothing of theirs read the denominator as the disc). An
         * aborted rip still divides by what was asked. Upstream divides by
         * the disc. */
        int nb_audio = 0;
        for (int i = 0; i < ctx->nb_tracks; i++)
            nb_audio += !ctx->tracks[i].track_is_data &&
                        crip_track_asked(ctx, &ctx->tracks[i]);
        cyanrip_log(ctx, 0, "Tracks ripped accurately: %i/%i\n", accurip_verified, nb_audio);
        if (accurip_partial)
            cyanrip_log(ctx, 0, "Tracks matched on one frame only: %i/%i\n",
                        accurip_partial, nb_audio);
        cyanrip_log(ctx, 0, "\n");
    }

    cyanrip_log(ctx, 0, "Paranoia status counts:\n");
    if (!print_paranoia_counts(ctx, paranoia_status, "  "))
        cyanrip_log(ctx, 0, "  none\n");
    cyanrip_log(ctx, 0, "\n");

    /* FROM ROUND 30 THIS COUNTS PARANOIA'S SKIPS (crip_ripping_errors()).
     * The leading count is unchanged in form, and Platterpus's pattern is a
     * prefix match (platterpus@bd508bf1:src/platterpus/parsers/cyanrip_log.py:542,
     * 2470). */
    print_secure_reread_summary(ctx);
    print_ripping_errors(ctx);

    /* Directly below `Ripping errors:`, because since round 21 that count
     * INCLUDES encoder failures and this is the breakdown of that part of it.
     * No existing line's text, indentation or units change and no two existing
     * lines swap order; a new line between two of them is the smallest delta
     * available, and there is no position that preserves every adjacency. */
    print_encode_failure_summary(ctx);

    /* Beside the encoders' own lines, and above `Read stalls:`, since the
     * lines from there to `Rip completed:` each stand where a round put them:
     * `Disc stop:`, `Lock at exit:` and `Speed at exit:` */
    print_final_tags(ctx);
    print_stall_summary(ctx);
    /* --stop-disc-at-exit (.38): what the stop came to, in this block, whose
     * labels it aligns with; set by crip_stop_disc_at_exit() just before */
    if (ctx->stop_disc_line[0])
        cyanrip_log(ctx, 0, "Disc stop:      %s\n", ctx->stop_disc_line);
    /* --lock-tray, where the header said held (.40): the same block, set by
     * crip_read_lock_at_exit() just before */
    if (ctx->lock_exit_text)
        cyanrip_log(ctx, 0, "Lock at exit:   %s\n", ctx->lock_exit_text);
    /* -S, where the drive took it (US-91): the same block, set by
     * crip_speed_at_exit() just before */
    if (ctx->speed_exit_text)
        cyanrip_log(ctx, 0, "Speed at exit:  %s\n", ctx->speed_exit_text);

    /* State plainly whether the rip ran to completion. Without this a rip
     * stopped part way through is only distinguishable from a whole one by
     * counting track blocks against the disc's track count, which a reader
     * can only do if it knows both. */
    if (quit_now) {
        /* Name the signal, not the presumed sender. "interrupted by user" was
         * accurate while SIGINT was the only signal handled; the moment
         * SIGTERM was handled too it became a wrong claim on every rip a
         * supervising process stopped -- and a supervisor's timeout is exactly
         * the case Platterpus hits. The observation is which signal arrived;
         * who sent it is an inference we cannot make.
         *
         * crip_signal_name() returns NULL for a signal we did not install, so
         * the number is printed rather than a plausible-looking name. That
         * cannot happen today and is not written as if it cannot: the handler
         * is generic and the next signal added would otherwise be reported as
         * whichever name the switch fell through to. */
        const char *signame = crip_signal_name(quit_signal);
        if (signame)
            cyanrip_log(ctx, 0, "Rip completed:  no (interrupted by %s, %i of %i tracks)\n",
                        signame, ctx->tracks_completed, ctx->nb_tracks);
        else
            cyanrip_log(ctx, 0, "Rip completed:  no (interrupted by signal %i, %i of %i tracks)\n",
                        (int)quit_signal, ctx->tracks_completed, ctx->nb_tracks);

        /* WHICH track, not just how many. Platterpus asked for this across two
         * rounds: the `-j` record has always answered it and the log has not,
         * so a consumer holding only the log could tell that a rip stopped
         * after N tracks but not which track the drive was on. Inferring it by
         * counting track blocks needs the disc's track count AND the
         * assumption that blocks are contiguous from track 1, which `-l` makes
         * false.
         *
         * Both arms print. `none` and `unknown` are different claims and so
         * are "mid-read" and "between tracks" -- an interrupt that lands
         * between tracks means no audio was in flight, which is a materially
         * better position for the operator than one that lands mid-read, and
         * omitting the line in that case would leave them unable to tell which
         * happened. */
        if (ctx->track_read_incomplete)
            cyanrip_log(ctx, 0, "Interrupted at: track %i, mid-read\n",
                        ctx->track_read_incomplete);
        else
            cyanrip_log(ctx, 0, "Interrupted at: between tracks, no read in progress\n");
    } else if (!ctx->rip_ran_to_completion) {
        /* THE THIRD STATE. A run that aborted without a signal is neither
         * "yes" nor "interrupted by" anything -- it stopped because cyanrip
         * itself refused or failed, and the reason is already at column 0
         * further up this log. Before this it printed `yes`, which on a run
         * that ripped nothing is a false claim in an archival record.
         *
         * The wording says `aborted` and not `failed`: some of the paths that
         * reach it are deliberate refusals -- an unset offset, an unusable
         * argument -- and calling those a failure would assert more than the
         * control flow supports. What is known is that the rip did not run to
         * the end, and that is what it says. */
        if (ctx->not_a_rip == CRIP_CUE_SHEET_ONLY)
            cyanrip_log(ctx, 0, "Rip completed:  no (cue sheet only, %i of %i tracks)\n",
                        ctx->tracks_completed, ctx->nb_tracks);
        else if (ctx->not_a_rip == CRIP_OFFSET_SEARCH_ONLY)
            cyanrip_log(ctx, 0, "Rip completed:  no (offset search only, %i of %i tracks)\n",
                        ctx->tracks_completed, ctx->nb_tracks);
        else
            cyanrip_log(ctx, 0, "Rip completed:  no (aborted, %i of %i tracks)\n",
                        ctx->tracks_completed, ctx->nb_tracks);
    } else
        cyanrip_log(ctx, 0, "Rip completed:  yes (%i of %i tracks)\n",
                    ctx->tracks_completed, ctx->nb_tracks);

    /* F8, our round 44 lap 3 S23: each format's folder the rip made a file
     * in, in -o's order: the folder its log is written to, which is the
     * one -D names. None where no file was made, as under -I or a refusal. */
    for (int i = 0; i < ctx->settings.outputs_num; i++) {
        const cyanrip_out_fmt *fmt = &crip_fmt_info[ctx->settings.outputs[i]];
        int written = 0;
        for (int k = 0; k < ctx->nb_folders_written; k++)
            written |= ctx->folders_written[k] == fmt;
        if (!written)
            continue;
        char *log_path = crip_get_path(ctx, CRIP_PATH_LOG, 0, fmt, NULL);
        if (!log_path)
            continue;
        char *sep = strrchr(log_path, OS_DIR_CHAR);
        if (sep)
            *sep = '\0';
        cyanrip_log(ctx, 0, "Output folder:  %s\n", sep ? log_path : ".");
        av_free(log_path);
    }

    cyanrip_log(ctx, 0, "Ripping finished at %s\n", t_s);
}

int cyanrip_log_init(cyanrip_ctx *ctx)
{
    for (int i = 0; i < ctx->settings.outputs_num; i++) {
        char *logfile = crip_get_path(ctx, CRIP_PATH_LOG, 1,
                                      &crip_fmt_info[ctx->settings.outputs[i]],
                                      NULL);

        ctx->logfile[i] = fopen(logfile, "wb+");

        /* Line buffer the log so a rip that is killed rather than ended
         * cleanly still leaves every completed track on disk. Ripping is
         * bound by the drive, so the extra write syscalls cost nothing
         * next to a 1x read. */
        if (ctx->logfile[i])
            setvbuf(ctx->logfile[i], NULL, _IOLBF, 0);

        if (!ctx->logfile[i]) {
            /* errno first: writing the identity lines can change it. Then the
             * identity, so any log that DID open starts with the banner. */
            const int err = errno;
            crip_log_identity(ctx);
            cyanrip_log(ctx, 0, "Couldn't open path \"%s\" for writing: %s!\n"
                        "Invalid folder name? Try -D <folder>.\n",
                        logfile, av_err2str(AVERROR(err)));
            av_freep(&logfile);
            return 1;
        }

        av_freep(&logfile);
    }

    crip_log_identity(ctx);
    return 0;
}

/* The first failed write to log i is the one kept: a full disk fails every
 * write after it, and the first says what went wrong. Review C item 1.3: no
 * write to a log was checked, so one that ran out of room stopped mid-line,
 * with no footer, and the run still exited 0. The caller clears errno before
 * the call that failed, so a value left by an earlier one is not given as
 * the reason; a failure that sets none is EIO. */
static void crip_log_write_failed(cyanrip_ctx *ctx, int i)
{
    if (!ctx->logfile_err[i])
        ctx->logfile_err[i] = errno ? errno : EIO;
}

/* Each put leaves errno as it found it. FFmpeg's and libcdio's log callbacks
 * come through here, and a library that logs and then reads errno must find
 * its own value there: libcdio may log during a failed read, and
 * crip_read_audio_salvaging() tells a missing disc by ENOMEDIUM. The clear
 * alone set it to 0 on every line (the check of #68, item 1). */
static void crip_log_put(cyanrip_ctx *ctx, int i, const char *str, size_t len)
{
    int saved_errno = errno;
    errno = 0;
    if (fwrite(str, 1, len, ctx->logfile[i]) != len)
        crip_log_write_failed(ctx, i);
    errno = saved_errno;
}

/* The same for stdout, which carries every line a log does and is what a
 * caller without the log reads; main() reports it */
static int crip_stdout_err = 0;

static void crip_stdout_put(const char *str, size_t len)
{
    int saved_errno = errno;
    errno = 0;
    if (fwrite(str, 1, len, stdout) != len && !crip_stdout_err)
        crip_stdout_err = errno ? errno : EIO;
    errno = 0;
    if (fflush(stdout) == EOF && !crip_stdout_err)
        crip_stdout_err = errno ? errno : EIO;
    errno = saved_errno;
}

int cyanrip_log_stdout_error(void)
{
    return crip_stdout_err;
}

int cyanrip_log_end(cyanrip_ctx *ctx)
{
    uint8_t digest[64];
    char digest_str[AV_BASE64_SIZE(64)];

    uint8_t *str_data = NULL;
    struct AVSHA512 *shactx = av_sha512_alloc();

    for (int i = 0; i < ctx->settings.outputs_num; i++) {
        if (!ctx->logfile[i])
            continue;

        /* The signature says this file is the log the run wrote. One that
         * lost a write is not, and a signature over what did reach the disc
         * would have -Y call it valid (review C item 1.3). It is left
         * unsigned, which -Y reports as no checksum, and the loss is named
         * below. Flushed first, so a write still buffered is counted. */
        errno = 0;
        if (fflush(ctx->logfile[i]) == EOF)
            crip_log_write_failed(ctx, i);
        if (ferror(ctx->logfile[i]) && !ctx->logfile_err[i])
            ctx->logfile_err[i] = EIO;
        if (ctx->logfile_err[i] || !shactx)
            goto fail;

        av_sha512_init(shactx, 512);

        long int pos = ftell(ctx->logfile[i]);
        uint8_t *str_data_new = av_realloc(str_data, pos);
        if (!str_data_new)
            goto fail;
        str_data = str_data_new;

        rewind(ctx->logfile[i]);
        long int read_bytes = fread(str_data, 1, pos, ctx->logfile[i]);
        fseek(ctx->logfile[i], 0, SEEK_END);

        av_sha512_update(shactx, str_data, read_bytes);
        av_sha512_final(shactx, digest);

        crip_log_fun512(digest, i, digest_str);

        errno = 0;
        if (fprintf(ctx->logfile[i], CRIP_LOG_FUN512_MARKER "%s\n", digest_str) < 0)
            crip_log_write_failed(ctx, i);
fail:
        /* The close flushes, so it can be the first write to fail. Every
         * write is checked where it is made, so an error flag with none
         * recorded is not expected; it is still a lost write. */
        errno = 0;
        if (fflush(ctx->logfile[i]) == EOF)
            crip_log_write_failed(ctx, i);
        if (ferror(ctx->logfile[i]) && !ctx->logfile_err[i])
            ctx->logfile_err[i] = EIO;
        errno = 0;
        if (fclose(ctx->logfile[i]) == EOF)
            crip_log_write_failed(ctx, i);
        ctx->logfile[i] = NULL;
    }

    av_free(str_data);
    av_free(shactx);

    /* Once every log is closed, so the line goes to stdout and the
     * diagnostics record, not into a log it describes */
    int lost = 0;
    for (int i = 0; i < ctx->settings.outputs_num; i++) {
        if (!ctx->logfile_err[i])
            continue;
        char *path = crip_get_path(ctx, CRIP_PATH_LOG, 0,
                                   &crip_fmt_info[ctx->settings.outputs[i]],
                                   NULL);
        cyanrip_log(ctx, 0, "Unable to write the log \"%s\": %s!\n",
                    path ? path : "", av_err2str(AVERROR(ctx->logfile_err[i])));
        av_free(path);
        lost++;
    }

    return lost;
}

static cyanrip_ctx *av_global_ctx = NULL;
static int av_max_log_level = AV_LOG_QUIET;
static pthread_mutex_t log_lock = PTHREAD_MUTEX_INITIALIZER;
/* See cyanrip_log_hold_stdout() */
static int crip_stdout_held;
static int crip_stdout_tty = -1;

/* Everything printed before the logfile exists, kept so it can be replayed into
 * it the moment it opens.
 *
 * Without this, a diagnostic's fate depends on *when* it fired. Seven refusal
 * paths in cyanrip_main.c run between argument parsing and cyanrip_log_init(),
 * so their messages existed on stdout and nowhere else -- and a consumer that
 * archives the logfile and not the terminal lost them entirely. An aborted rip
 * could look like a quiet success from the archive.
 *
 * Buffering rather than opening the log earlier, deliberately: some of those
 * paths abort before the log's own path can be resolved, and creating a file for
 * a run that then refuses is a worse shape than replaying into one that opens.
 *
 * Correct by construction rather than by enumeration -- there is no list of
 * "early call sites" to keep up to date, which is the kind of list that rots. */
#define CRIP_EARLY_MAX (256 * 1024)
static char *crip_early;
static size_t crip_early_len;
static size_t crip_early_dropped;
static int crip_early_sealed;

/* Caller must hold log_lock. */
static void crip_early_append(const char *text, size_t len)
{
    if (crip_early_sealed)
        return;

    if (!crip_early) {
        crip_early = av_mallocz(CRIP_EARLY_MAX);
        if (!crip_early) {
            crip_early_dropped++;
            return;
        }
    }

    /* Truncation is recorded rather than hidden: a buffer that silently drops
     * the message explaining a failure is worse than no buffer. */
    const size_t space = CRIP_EARLY_MAX - crip_early_len;
    if (len >= space) {
        crip_early_dropped++;
        crip_early_len = CRIP_EARLY_MAX - 1;
        return;
    }
    memcpy(crip_early + crip_early_len, text, len);
    crip_early_len += len;
}

/* Replay everything said before the log existed into it, then stop buffering.
 * Caller must NOT hold log_lock. */
static void crip_early_flush(cyanrip_ctx *ctx)
{
    pthread_mutex_lock(&log_lock);

    if (crip_early && crip_early_len) {
        for (int i = 0; i < ctx->settings.outputs_num; i++) {
            if (!ctx->logfile[i])
                continue;
            static const char head[] = "--- output before this log was opened ---\n";
            static const char foot[] = "--- end of pre-log output ---\n";
            crip_log_put(ctx, i, head, sizeof(head) - 1);
            crip_log_put(ctx, i, crip_early, crip_early_len);
            /* fprintf() itself, where the contract's generator reads a log
             * line's format; checked as crip_log_put() is */
            errno = 0;
            if (crip_early_dropped &&
                fprintf(ctx->logfile[i],
                        "--- %zu earlier message(s) dropped: buffer full ---\n",
                        crip_early_dropped) < 0)
                crip_log_write_failed(ctx, i);
            crip_log_put(ctx, i, foot, sizeof(foot) - 1);
        }
    }

    crip_early_sealed = 1;
    av_freep(&crip_early);
    crip_early_len = 0;

    pthread_mutex_unlock(&log_lock);
}

/* Where this thread's messages wait, or NULL: cyanrip_log_hold_thread() */
static _Thread_local AVBPrint *thread_held;

/* av_printf_format(3, 0): FFmpeg's format, passed on as a va_list. GCC lets
 * that pass -Wformat-nonliteral (-Wformat=2, review C item 3.9) as it is;
 * clang, CI's macOS compiler, does only for a function marked as one. */
static av_printf_format(3, 0) void av_log_capture(void *ptr, int lvl,
                                                  const char *format,
                                                  va_list args)
{
    /* Capture is on while the main thread frees a filter graph, for what the
     * graph says then. What a muxer says at that moment, on an encoder's
     * thread, is no more wanted than at any other. */
    if (thread_held)
        return;

    pthread_mutex_lock(&log_lock);

    if (lvl > av_max_log_level)
        goto end;

    /* A library's message carries our values too -- a filter's or a muxer's
     * error can name a file, and a file is named from a title -- so it is
     * escaped as cyanrip_vlog() escapes. */
    AVBPrint msg;
    av_bprint_init(&msg, 0, AV_BPRINT_SIZE_UNLIMITED);
    crip_vbprintf_escaped(&msg, format, args);

    if (av_global_ctx) {
        for (int i = 0; i < av_global_ctx->settings.outputs_num; i++) {
            if (!av_global_ctx->logfile[i])
                continue;
            crip_log_put(av_global_ctx, i, msg.str, msg.len);
        }
    }

    if (!crip_stdout_held)
        crip_stdout_put(msg.str, msg.len);
    av_bprint_finalize(&msg, NULL);

    /* The flush cyanrip_vlog() does and this function did not. Capture is
     * switched on around avfilter_graph_free(), so this is the path the
     * ebur128/astats summary blocks arrive on -- not incidental output.
     *
     * Stated at the strength it was actually established: this is a
     * consistency fix, not a measured improvement. A probe that piped a whole
     * image rip and counted read() chunks could not tell the two builds apart
     * (955 chunks without, 981 with, and the summary block landed in its own
     * chunk either way), because cyanrip_vlog() flushes after every message
     * and messages alternate constantly, so stdout never accumulates. The one
     * window where it can matter is a process killed between an av_log message
     * and the next cyanrip_log() -- the 2026-08-10 hang was killed at 120s and
     * its caller recorded no output at all. That window is a race and a flaky
     * test is worse than none, so there is no test for it. */
    fflush(stdout);

end:
    pthread_mutex_unlock(&log_lock);
}

void cyanrip_set_av_log_capture(cyanrip_ctx *ctx, int enable,
                                int max_av_lvl)
{
    pthread_mutex_lock(&log_lock);

    if (enable) {
        av_global_ctx = ctx;
        av_max_log_level = max_av_lvl;
        av_log_set_callback(av_log_capture);
    } else {
        av_log_set_callback(av_log_default_callback);
        av_global_ctx = NULL;
        av_max_log_level = AV_LOG_QUIET;
    }

    pthread_mutex_unlock(&log_lock);
}

/* F5 AND F6, OUR ROUND 44 LAP 3 S22: LINES FOR A PERSON AT A TERMINAL ONLY.
 *
 * While held, stdout leaves a message out and the log file, the diagnostics
 * record and the replay of early output keep it, so nothing is lost from the
 * record. It holds only when stdout is a terminal and no --consumer was given:
 * a pipe, which is how any program reads cyanrip, and every caller that names
 * itself get every line on stdout as before. The callers that hold it are the
 * identity lines a person cannot act on (`Handshake:`, `Consumer:` and their
 * qualifiers), the `Pregap searches:` block and libavfilter's loudness block
 * after each track and the album. */
void cyanrip_log_hold_stdout(cyanrip_ctx *ctx, int hold)
{
    if (crip_stdout_tty < 0)
        crip_stdout_tty = !!isatty(CRIP_STDOUT_FD);
    pthread_mutex_lock(&log_lock);
    crip_stdout_held = hold && crip_stdout_tty && ctx && !ctx->settings.consumer_id;
    pthread_mutex_unlock(&log_lock);
}

void cyanrip_log(cyanrip_ctx *ctx, int verbose, const char *format, ...)
{
    va_list args;
    va_start(args, format);
    cyanrip_vlog(ctx, verbose, format, args);
    va_end(args);
}

static void log_formatted(cyanrip_ctx *ctx, const char *str, unsigned len);

void cyanrip_vlog(cyanrip_ctx *ctx, int verbose, const char *format,
                  va_list args)
{
    /* Formatted once, with every value escaped (log_escape.c says why), and
     * the same bytes then go to every destination, so the logfile, the
     * terminal and the diagnostics record cannot disagree about a value. */
    AVBPrint msg;
    av_bprint_init(&msg, 0, AV_BPRINT_SIZE_UNLIMITED);
    crip_vbprintf_escaped(&msg, format, args);

    if (thread_held)
        av_bprint_append_data(thread_held, msg.str, msg.len);
    else
        log_formatted(ctx, msg.str, msg.len);

    av_bprint_finalize(&msg, NULL);
}

void cyanrip_log_hold_thread(AVBPrint *to)
{
    thread_held = to;
}

void cyanrip_log_held(cyanrip_ctx *ctx, const AVBPrint *held)
{
    if (held->len)
        log_formatted(ctx, held->str, held->len);
}

/* One message, or several held ones, already formatted and escaped */
static void log_formatted(cyanrip_ctx *ctx, const char *str, unsigned len)
{
    pthread_mutex_lock(&log_lock);

    /* Before any routing decision, so the diagnostics record is a record of
     * what the program said and not of what happened to reach a file. */
    crip_diag_record_text(str, len);

    int reached_a_logfile = 0;

    if (ctx) {
        for (int i = 0; i < ctx->settings.outputs_num; i++) {
            if (!ctx->logfile[i])
                continue;

            crip_log_put(ctx, i, str, len);
            reached_a_logfile = 1;
        }
    }

    /* No logfile took it -- either none is open yet, or the caller passed no
     * ctx. Keep it so it can be replayed once one exists. */
    if (!reached_a_logfile)
        crip_early_append(str, len);

    if (!crip_stdout_held)
        crip_stdout_put(str, len);

    pthread_mutex_unlock(&log_lock);
}
