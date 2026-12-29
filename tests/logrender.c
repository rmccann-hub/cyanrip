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

/* Drives the record writer directly and reads back what it wrote.
 *
 * WHY THIS EXISTS, and it is a measurement rather than a hunch. A mutation
 * sweep of src/cyanrip_log.c -- the file that writes the archival record --
 * scored 44.3%: of 88 single-operator changes to the program, 49 were changes
 * that the ENTIRE suite agreed were fine. Twenty of those were in this block,
 * the AccurateRip verdict, which is the strongest claim the log makes about a
 * rip. Flip one comparison and a track that was never compared against
 * anything is reported as accurately ripped, and every one of the 55 tests
 * passes.
 *
 * The reason is not carelessness. It is that every scenario passes -A, because
 * the verdict needs the AccurateRip database and the suite has no network --
 * so the whole surface was unreachable and therefore untested. The same is
 * true of four of the six pregap provenances, which need a drive's Q
 * sub-channel.
 *
 * THE WAY OUT IS THE ONE CLAUDE.md ALREADY NAMES: before accepting "no fixture
 * can reach this", check whether something else can. cyanrip_log_track_end()
 * reads `ctx->settings` and the track struct and calls no drive and no network,
 * so the states can simply be BUILT. Point ctx->logfile[0] at a tmpfile, fill
 * in the track, call the real function, and compare the real bytes it wrote.
 *
 * WHAT THIS IS AND IS NOT. It is not a mock: cyanrip_log.c and accurip.c are
 * the shipped objects, linked unmodified, and the assertions are against the
 * exact contract wording in PROVIDER-CONTRACT.md P2 -- not against a branch
 * index, which would prove only that a switch has arms. It does not prove a
 * disc is in the AccurateRip database, or that a drive returns a sub-channel;
 * those are still the network's and the hardware's to establish. It proves
 * that GIVEN a state, the record says the right thing about it -- which is
 * exactly the half that was unguarded.
 *
 * EVERY ASSERTION HERE WAS BORN KILLING A MUTANT. Each block names the
 * src/cyanrip_log.c line whose mutation survived before it existed, so the
 * revert-proof is not a separate ceremony: re-apply that operator and this
 * test fails. tools/mutate.py regenerates the list.
 */

#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include <string.h>

#include <unistd.h>
#ifndef _WIN32
#include <sys/resource.h>
#endif

#include <libavcodec/avcodec.h>
#include <libavcodec/packet.h>
#include <libavutil/dict.h>

/* The real headers, so a stub whose signature drifts from the declaration it
 * stands in for is a compile error rather than a silent mismatch at link
 * time. */
#include "cyanrip_main.h"
#include "cyanrip_log.h"
#include "cyanrip_encode.h"
#include "diagnostics.h"
#include "fun512.h"
#include "stall_watchdog.h"
#include "accurip.h"
#include "acoustid.h"
#include "cue_writer.h"

static int failures;
static char captured[65536];

/* ---- the handful of externals cyanrip_log.c refers to and this test does
 * not exercise. Stubbed rather than linked so the test pulls in neither the
 * encoder (libavformat/libavfilter) nor the option table. A stub that is ever
 * actually reached is a bug in the test, so the ones that return values
 * return something a wrong assertion would notice. ---- */
volatile sig_atomic_t quit_now = 0;
volatile sig_atomic_t quit_signal = 0;
char *crip_invocation = NULL;
const int crip_max_paranoia_level = 2;
const char *vcstag = "logrender-test";
uint64_t paranoia_status[PARANOIA_CB_FINISHED + 1] = { 0 };
/* The two rows the cover-art tests need, as src/cyanrip_main.c gives them:
 * an output that embeds covers and one that does not */
const cyanrip_out_fmt crip_fmt_info[CYANRIP_FORMATS_NB] = {
    [CYANRIP_FORMAT_FLAC] = { "flac", "FLAC", "flac", "flac", 1, 11, 1, AV_CODEC_ID_FLAC },
    [CYANRIP_FORMAT_PCM]  = { "pcm",  "PCM",  "pcm",  "s16le", 0, 0, 1, AV_CODEC_ID_NONE },
};

const char *cyanrip_fmt_desc(enum cyanrip_output_formats format)
{
    (void)format;
    return "STUB-FORMAT";
}

/* A track file's name while a cue sheet test sets one; NULL otherwise, as
 * every other caller here has always had */
static const char *stub_track_path = NULL;

char *crip_get_path(cyanrip_ctx *ctx, enum CRIPPathType type, int create_dirs,
                    const cyanrip_out_fmt *fmt, void *arg)
{
    (void)ctx; (void)create_dirs; (void)fmt; (void)arg;
    if (stub_track_path && type == CRIP_PATH_TRACK)
        return av_strdup(stub_track_path);
    if (type == CRIP_PATH_COVERART)
        return av_asprintf("%s/Front.png", fmt && fmt->name ? fmt->name : "?");
    return NULL;
}

void crip_diag_record_text(const char *text, size_t len)
{
    (void)text; (void)len;
}

/* Called only in a build with libchromaprint, where the test failed to link
 * without it, and so did `ninja`, from .23 to .41 */
int crip_acoustid_enabled(cyanrip_ctx *ctx)
{
    (void)ctx;
    return 0;
}

void crip_log_fun512(const uint8_t *sha512_digest, int idx,
                     char digest_str[CRIP_FUN512_STR_SIZE])
{
    (void)sha512_digest; (void)idx;
    snprintf(digest_str, CRIP_FUN512_STR_SIZE, "STUB");
}

void crip_stall_stats(crip_stall_stats_t *s)
{
    if (s)
        memset(s, 0, sizeof(*s));
}

void crip_stall_summary_line(char *buf, size_t buf_size,
                             const crip_stall_stats_t *s)
{
    (void)s;
    snprintf(buf, buf_size, "none");
}

/* ---- harness ---- */

#define FAIL(...) do {                                                        \
        printf("FAIL: ");                                                     \
        printf(__VA_ARGS__);                                                  \
        printf("\n");                                                         \
        failures++;                                                           \
    } while (0)

static cyanrip_ctx *new_ctx(void)
{
    cyanrip_ctx *ctx = calloc(1, sizeof(*ctx));
    if (!ctx) {
        printf("FAIL: out of memory\n");
        exit(1);
    }
    ctx->settings.outputs_num = 1;
    /* Every track asked, as main() leaves it without -l */
    ctx->settings.rip_indices_count = -1;
    ctx->logfile[0] = tmpfile();
    if (!ctx->logfile[0]) {
        printf("FAIL: could not open a tmpfile to capture the log\n");
        exit(1);
    }
    return ctx;
}

static void free_ctx(cyanrip_ctx *ctx)
{
    if (ctx->logfile[0])
        fclose(ctx->logfile[0]);
    free(ctx);
}

/* Everything the writer put in the logfile since the last call. Read back from
 * the FILE the program actually wrote to, not from a buffer this test filled:
 * a test that compares a string to itself proves only that a constant can be
 * printed. */
static const char *drain(cyanrip_ctx *ctx)
{
    fflush(ctx->logfile[0]);
    rewind(ctx->logfile[0]);
    size_t n = fread(captured, 1, sizeof(captured) - 1, ctx->logfile[0]);
    captured[n] = '\0';
    /* Truncate for the next call. */
    if (ftruncate(fileno(ctx->logfile[0]), 0) != 0) { /* fall through */ }
    rewind(ctx->logfile[0]);
    return captured;
}

/* Substring is the wrong primitive for most of this file -- "assert against
 * the position, not the file" -- so every caller passes a whole line, and this
 * matches a whole line between newlines. A trailing-space or indentation
 * change is then a failure, which is the point: indentation is contract. */
static int has_line(const char *hay, const char *line)
{
    size_t len = strlen(line);
    const char *p = hay;
    while (*p) {
        const char *eol = strchr(p, '\n');
        size_t this_len = eol ? (size_t)(eol - p) : strlen(p);
        if (this_len == len && !memcmp(p, line, len))
            return 1;
        if (!eol)
            break;
        p = eol + 1;
    }
    return 0;
}

static void expect_line(const char *hay, const char *line, const char *what)
{
    if (!has_line(hay, line))
        FAIL("%s: no line %s", what, line);
}

static void expect_no_line(const char *hay, const char *line, const char *what)
{
    if (has_line(hay, line))
        FAIL("%s: line %s should not have been written", what, line);
}

/* A minimal audio track that renders without tripping anything. Callers
 * override the fields their case is about. */
static void base_track(cyanrip_track *t)
{
    memset(t, 0, sizeof(*t));
    t->number = 2;
    t->cd_track_number = 2;
    t->nb_samples = 176400;              /* 00:04.00 exactly */
    t->frames = 300;
    t->start_lsn = t->start_lsn_sig = 450;
    t->end_lsn = t->end_lsn_sig = 749;
    t->pregap_lsn = CDIO_INVALID_LSN;
    t->pregap_lsn_second = CDIO_INVALID_LSN;
    /* As cyanrip_main.c sets them for a track whose pregap was neither
     * dropped nor merged. 0 is an LSN, so a zeroed track says otherwise. */
    t->dropped_pregap_start = CDIO_INVALID_LSN;
    t->merged_pregap_end = CDIO_INVALID_LSN;
    t->ebu_sample_peak = -1.0;
    t->ebu_true_peak = -0.5;
    t->direct_sample_peak = -1.0;
    t->input_sample_peak = -1.0;
    t->sample_peak_rel_amp = pow(10.0, -1.0 / 20.0);
    t->ebu_integrated = -12.0;
    t->ebu_range = 3.0;
    t->ebu_lra_low = -14.0;
    t->ebu_lra_high = -11.0;
}

/* =====================================================================
 * The AccurateRip verdict.
 *
 * crip_find_ar() is three-valued and the whole block turns on it:
 *      0   the disc is not in the database at all
 *     >0   this checksum matched, and that is the confidence
 *     -1   the disc IS in the database and this checksum did not match
 *
 * so "no comparison was possible" and "compared and disagreed" are different
 * claims, and the log has separate words for them. Twenty mutants lived in
 * here.
 * ===================================================================== */

static CRIPAccuDBEntry ar_entries[4];

static void give_db(cyanrip_track *t, int nb, int max_conf)
{
    t->ar_db_status = CYANRIP_ACCUDB_FOUND;
    t->ar_db_entries = ar_entries;
    t->ar_db_nb_entries = nb;
    t->ar_db_max_confidence = max_conf;
    t->computed_crcs = 1;
}

static void test_accurip_disabled_says_disabled(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    t.computed_crcs = 1;
    t.ar_db_status = CYANRIP_ACCUDB_DISABLED;
    ctx->settings.disable_accurip = 1;

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    /* "disabled" and "not found" are different claims about why there is no
     * verdict, and collapsing them is the defect this project is built to
     * avoid. Nothing asserted either until now. */
    expect_line(out, "  AccurateRip:   disabled", "accurip/disabled");
    expect_no_line(out, "  AccurateRip:   not found", "accurip/disabled");
    free_ctx(ctx);
}

static void test_accurip_disc_absent_says_not_found(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    t.computed_crcs = 1;
    t.ar_db_status = CYANRIP_ACCUDB_NOT_FOUND;

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out, "  AccurateRip:   not found", "accurip/absent");
    /* No database, so no verdict may be attached to either checksum. */
    expect_line(out, "    AccurateRip v1:  00000000", "accurip/absent");
    expect_line(out, "    AccurateRip v2:  00000000", "accurip/absent");
    free_ctx(ctx);
}

/* cyanrip_log.c:511 [> to >=], :511 [&& to ||], :519 [> to >=],
 * :519 [&& to ||] -- the "accurately ripped" verdict itself. */
static void test_accurip_exact_match_reports_confidence(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 7,
                                       .checksum = 0xAAAABBBB,
                                       .checksum_450 = 0x11112222 };
    give_db(&t, 1, 7);
    t.acurip_checksum_v1 = 0xAAAABBBB;
    t.acurip_checksum_v2 = 0xCCCCDDDD;    /* no entry, so -1 */

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out, "  AccurateRip:   disc found in database (max confidence: 7)",
                "accurip/v1-exact");
    expect_line(out, "    AccurateRip v1:  AAAABBBB (accurately ripped, confidence 7)",
                "accurip/v1-exact");
    /* The v2 line must stay BARE. v2 did not match, but v1 did, so the track
     * is verified and v2 has nothing of its own to report -- "not found,
     * either a new pressing, or bad rip" beside a verified track would read as
     * a defect in a rip that is exactly right. */
    expect_line(out, "    AccurateRip v2:  CCCCDDDD", "accurip/v1-exact");
    expect_no_line(out,
                   "    AccurateRip v2:  CCCCDDDD (not found, either a new pressing, or bad rip)",
                   "accurip/v1-exact");
    /* And frame 450's value with no lookup of its own, since `.43` (US-101):
     * said, or its absence would read as a comparison that found nothing. */
    char line[96];
    snprintf(line, sizeof(line), "    AccurateRip 450: %08X (not looked up: the whole track matched)",
             t.acurip_checksum_v1_450);
    expect_line(out, line, "accurip/v1-exact");
    free_ctx(ctx);
}

/* The mirror of the case above, which is spelled differently in the source
 * (`match_v2 < 1` on the v1 line, `match_v1 < 0` on the v2 line) and must
 * still behave the same way. */
static void test_accurip_v2_match_reports_confidence(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 3,
                                       .checksum = 0xCCCCDDDD,
                                       .checksum_450 = 0x0 };
    give_db(&t, 1, 3);
    t.acurip_checksum_v1 = 0xAAAABBBB;    /* no entry, so -1 */
    t.acurip_checksum_v2 = 0xCCCCDDDD;

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out, "    AccurateRip v2:  CCCCDDDD (accurately ripped, confidence 3)",
                "accurip/v2-exact");
    /* The v1 line stays BARE, and the first version of this test asserted the
     * opposite -- that v1 would say "not found, either a new pressing, or bad
     * rip". It does not, and the rule is worth stating because it is not
     * obvious from either line on its own: the "not found" note is attached
     * only when NEITHER version matched. v1 and v2 are two checksums over the
     * same audio, so a track that verified through one of them is verified,
     * and printing "bad rip" beside the other would be a scarier claim than
     * the evidence supports. This is the exact mirror of the v1-match case
     * above, and the source spells the two conditions differently
     * (`match_v2 < 1` against `match_v1 < 0`) which is what made it look
     * asymmetric. */
    expect_line(out, "    AccurateRip v1:  AAAABBBB", "accurip/v2-exact");
    expect_no_line(out,
                   "    AccurateRip v1:  AAAABBBB (not found, either a new pressing, or bad rip)",
                   "accurip/v2-exact");
    free_ctx(ctx);
}

/* The one input on which those two spellings genuinely diverge, pinned so a
 * change to it is visible.
 *
 * `match_v2 < 1` and `match_v1 < 0` agree over everything crip_find_ar() can
 * return when the disc IS in the database -- -1, or a confidence of at least
 * one. They part on a confidence of exactly 0, which a malformed database
 * response can produce: then the v1 line calls it not-found and the v2 line
 * does not, for one and the same pair of checksums.
 *
 * THIS TEST DOCUMENTS, IT DOES NOT ENDORSE. Unifying the two spellings is a
 * change to a P2 line's contents and belongs in a handshake round, not in a
 * test that noticed it. What the test buys meanwhile is that the divergence
 * cannot change by accident, and that the next person to read the two
 * conditions finds out it is real rather than guessing as I did. */
static void test_zero_confidence_entry_is_spelled_asymmetrically(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 0,
                                       .checksum = 0xAAAABBBB,
                                       .checksum_450 = 0x0 };
    give_db(&t, 1, 0);
    t.acurip_checksum_v1 = 0xAAAABBBB;   /* matches, confidence 0 */
    t.acurip_checksum_v2 = 0xAAAABBBB;   /* same, so also 0 */

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out,
                "    AccurateRip v1:  AAAABBBB (not found, either a new pressing, or bad rip)",
                "accurip/zero-confidence");
    expect_line(out, "    AccurateRip v2:  AAAABBBB", "accurip/zero-confidence");
    expect_no_line(out,
                   "    AccurateRip v2:  AAAABBBB (not found, either a new pressing, or bad rip)",
                   "accurip/zero-confidence");
    /* And the 450 fallback is NOT reached: it is gated on both versions having
     * been compared and disagreed (`< 0`), which a confidence of 0 is not.
     * Asserting that it was not looked up is what pins the `< 0` -- the
     * presence assertions above are satisfied by `<= 0` just as well. And it
     * does not say that the whole track matched, under a v1 line that says
     * `not found`: it did until the fresh reader of `.43`'s code, 2026-12-29. */
    if (!strstr(out, "(not looked up: AccurateRip lists the whole track at confidence 0)\n"))
        FAIL("accurip/zero-confidence: the 450 fallback was reached for "
             "checksums that DID match the database, or its line calls them matched");
    free_ctx(ctx);
}

/* cyanrip_log.c:513 [< to <=] -- the boundary of "did the other version
 * match", which is spelled `match_v2 < 1` and therefore turns at a confidence
 * of exactly one. Every other case in this file uses a larger confidence, so
 * this is the single input that separates `< 1` from `<= 1`. */
static void test_accurip_other_matched_at_confidence_one(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 1,
                                       .checksum = 0xCCCCDDDD,
                                       .checksum_450 = 0x0 };
    give_db(&t, 1, 1);
    t.acurip_checksum_v1 = 0xAAAABBBB;   /* absent, so -1 */
    t.acurip_checksum_v2 = 0xCCCCDDDD;   /* present at exactly 1 */

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out, "    AccurateRip v2:  CCCCDDDD (accurately ripped, confidence 1)",
                "accurip/confidence-one");
    /* One agreeing submission is thin evidence, but it IS a match, so the v1
     * line must stay bare exactly as it does at confidence 3. */
    expect_line(out, "    AccurateRip v1:  AAAABBBB", "accurip/confidence-one");
    expect_no_line(out,
                   "    AccurateRip v1:  AAAABBBB (not found, either a new pressing, or bad rip)",
                   "accurip/confidence-one");
    free_ctx(ctx);
}

/* The ZERO-checksum arm at a confidence the match threshold does not credit.
 *
 * The arm used to share the match arm's 3/4 threshold, and this test pinned
 * that copy of it (a mutant that survived a sweep, round 7): a zero checksum
 * found exactly ON the threshold printed `(not found)`. That was the defect
 * and not the contract. The entry WAS found, and a zero is meaningless at any
 * confidence, so the caveat now holds from confidence 1 up. Round 30. */
static void test_accurip_450_zero_checksum_at_the_threshold(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    /* max confidence 7 -> threshold 3*(7+1)/4 = 6. Confidence exactly 6 is
     * NOT over it. */
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 6,
                                       .checksum = 0x12345678,
                                       .checksum_450 = 0x0 };
    give_db(&t, 1, 7);
    t.acurip_checksum_v1 = 0xDEADBEEF;
    t.acurip_checksum_v2 = 0xFEEDFACE;
    t.acurip_checksum_v1_450 = 0x0;

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out,
                "    AccurateRip 450: 00000000 (no comparison possible, a checksum of 0 is meaningless)",
                "accurip/450-zero-at-threshold");
    expect_no_line(out, "    AccurateRip 450: 00000000 (not found)",
                   "accurip/450-zero-at-threshold");
    free_ctx(ctx);
}

/* cyanrip_log.c:526 [< to <=], [&& to ||] -- whether the 450 block is
 * reached, i.e. whether BOTH versions failed. */
static void test_accurip_both_fail_reaches_the_450_block(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 9,
                                       .checksum = 0x12345678,
                                       .checksum_450 = 0x9ABCDEF0 };
    give_db(&t, 1, 9);
    t.acurip_checksum_v1 = 0xDEADBEEF;
    t.acurip_checksum_v2 = 0xFEEDFACE;
    t.acurip_checksum_v1_450 = 0x0BADF00D;   /* no entry, so -1 */

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out,
                "    AccurateRip v1:  DEADBEEF (not found, either a new pressing, or bad rip)",
                "accurip/both-fail");
    expect_line(out,
                "    AccurateRip v2:  FEEDFACE (not found, either a new pressing, or bad rip)",
                "accurip/both-fail");
    expect_line(out, "    AccurateRip 450: 0BADF00D (not found)", "accurip/both-fail");
    free_ctx(ctx);
}

/* accurip.c crip_find_ar() -- a 450 lookup must compare only 450 checksums.
 *
 * The loop tested `is_450 && e->checksum_450 == checksum` and then fell
 * through to `else if (e->checksum == checksum)`, so a 450 lookup that missed
 * an entry's frame checksum went on to compare the one-frame value against
 * that entry's WHOLE-TRACK checksum. Found by Platterpus, round 27 lap 2 B1a,
 * reading our source; it is upstream's too. One chance in 2^32 per entry, so
 * no rip has shown it -- which is why only a constructed track can.
 *
 * Both callers are reached: the log's 450 line, and -- through the same
 * function -- the offset search in cyanrip_main.c, which scans thousands of
 * offsets per track and is not otherwise reachable here. */
static void test_accurip_450_never_compares_the_whole_track_checksum(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 9,
                                       .checksum = 0x0BADF00D,
                                       .checksum_450 = 0x9ABCDEF0 };
    give_db(&t, 1, 9);

    /* The function itself, all four pairings. */
    if (crip_find_ar(&t, 0x0BADF00D, 1) != -1)
        FAIL("accurip/450-lookup: a 450 lookup matched an entry's whole-track "
             "checksum (got %i, want -1)", crip_find_ar(&t, 0x0BADF00D, 1));
    if (crip_find_ar(&t, 0x9ABCDEF0, 1) != 9)
        FAIL("accurip/450-lookup: a 450 lookup missed the entry's 450 checksum");
    if (crip_find_ar(&t, 0x0BADF00D, 0) != 9)
        FAIL("accurip/450-lookup: a whole-track lookup missed the entry");
    if (crip_find_ar(&t, 0x9ABCDEF0, 0) != -1)
        FAIL("accurip/450-lookup: a whole-track lookup matched a 450 checksum");

    /* And what the log says. v1 and v2 both miss, so the 450 line is printed,
     * and its checksum equals the entry's whole-track value only. */
    t.acurip_checksum_v1 = 0xDEADBEEF;
    t.acurip_checksum_v2 = 0xFEEDFACE;
    t.acurip_checksum_v1_450 = 0x0BADF00D;

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out, "    AccurateRip 450: 0BADF00D (not found)", "accurip/450-lookup");
    if (strstr(out, "matches AccurateRip"))
        FAIL("accurip/450-lookup: the log claims a 450 match for a checksum "
             "that equals only an entry's whole-track checksum");
    free_ctx(ctx);
}

/* The partial-match threshold, 3*(max confidence + 1)/4 in integers, from
 * both sides, and what the line says under it.
 *
 * Under the threshold this printed `(not found)` for an entry that WAS found,
 * here and upstream: the record denied a lookup result it had. It now says
 * found, with the confidence and the threshold, and never in the shape
 * `confidence N`, which Platterpus reads in this parenthetical as a match
 * (their round 27 lap 2 B1). Confidence 1 is the input that separates the
 * found arm's `> 0` from `> 1`. Round 30. */
static void test_accurip_450_partial_needs_three_quarters(void)
{
    /* max_conf 7 -> threshold is 3*(7+1)/4 = 6, so 7 is over and 6 is not.
     * Both sides of the boundary, because a threshold tested from one side
     * only is satisfied by any threshold at all. */
    const struct { int conf; int partial; } cases[] = {
        { 7, 1 },
        { 6, 0 },
        { 1, 0 },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        ar_entries[0] = (CRIPAccuDBEntry){ .confidence = cases[i].conf,
                                           .checksum = 0x12345678,
                                           .checksum_450 = 0x0BADF00D };
        give_db(&t, 1, 7);
        t.acurip_checksum_v1 = 0xDEADBEEF;
        t.acurip_checksum_v2 = 0xFEEDFACE;
        t.acurip_checksum_v1_450 = 0x0BADF00D;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);

        char want[160], found[200], bare[32];
        snprintf(want, sizeof(want),
                 "    AccurateRip 450: 0BADF00D (matches AccurateRip, confidence %i, "
                 "one frame only; whole-track checksums not found)", cases[i].conf);
        snprintf(found, sizeof(found),
                 "    AccurateRip 450: 0BADF00D (found in AccurateRip with a confidence of %i, "
                 "not above 6, the threshold for a one-frame match; whole-track "
                 "checksums not found)", cases[i].conf);
        snprintf(bare, sizeof(bare), "confidence %i", cases[i].conf);
        if (cases[i].partial) {
            expect_line(out, want, "accurip/450-over-threshold");
            if (strstr(out, "accurately ripped"))
                FAIL("accurip/450-over-threshold: a one-frame match is "
                     "described as the track being accurately ripped");
        } else {
            expect_no_line(out, want, "accurip/450-under-threshold");
            expect_line(out, found, "accurip/450-under-threshold");
            expect_no_line(out, "    AccurateRip 450: 0BADF00D (not found)",
                           "accurip/450-under-threshold");
            /* The shape a consumer reads as a match must not appear. */
            if (strstr(out, bare))
                FAIL("accurip/450-under-threshold: an uncounted entry was "
                     "published as `confidence N`, the shape of a match");
        }
        free_ctx(ctx);
    }
}

/* cyanrip_log.c:530 [== to !=] -- the zero-checksum guard.
 *
 * A checksum of zero compares equal to every other zero in the database, so a
 * "match" is an artifact of the value and not evidence about this audio. The
 * old wording carried "confidence 200" in the same parenthetical as the
 * caveat, so a consumer keying on (result, confidence) read a verification for
 * audio nothing was compared against. Nothing has asserted the fix since it
 * shipped. */
static void test_accurip_450_zero_checksum_claims_nothing(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 200,
                                       .checksum = 0x12345678,
                                       .checksum_450 = 0x0 };
    give_db(&t, 1, 7);
    t.acurip_checksum_v1 = 0xDEADBEEF;
    t.acurip_checksum_v2 = 0xFEEDFACE;
    t.acurip_checksum_v1_450 = 0x0;

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out,
                "    AccurateRip 450: 00000000 (no comparison possible, a checksum of 0 is meaningless)",
                "accurip/450-zero");
    /* The number must not appear anywhere on that line: the machine-readable
     * shape has to agree with the prose, or a consumer reading (result,
     * confidence) still sees a confidence. */
    if (strstr(out, "confidence 200"))
        FAIL("accurip/450-zero: a confidence figure was published for a "
             "checksum that was never compared against anything");
    free_ctx(ctx);
}

/* cyanrip_log.c:526 [< to <=] -- the gate on the 450 fallback, which asks
 * whether BOTH versions were compared and disagreed.
 *
 * `match < 0` is "compared, did not match"; a confidence of 0 is "matched, but
 * nobody agrees", which is a different thing and must not open the fallback.
 * The two comparisons are separate operators, so a single-operator mutation
 * flips only one of them -- and the case that separates them therefore needs
 * the two versions to differ. Both orders, because mutating the other
 * comparison is a different mutant. */
static void test_accurip_450_gate_needs_both_compared_and_failed(void)
{
    for (int zero_is_v1 = 0; zero_is_v1 < 2; zero_is_v1++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 0,
                                           .checksum = 0xAAAABBBB,
                                           .checksum_450 = 0x33334444 };
        give_db(&t, 1, 5);
        /* One version matches at confidence 0, the other is absent (-1). */
        t.acurip_checksum_v1 = zero_is_v1 ? 0xAAAABBBB : 0x99998888;
        t.acurip_checksum_v2 = zero_is_v1 ? 0x99998888 : 0xAAAABBBB;
        t.acurip_checksum_v1_450 = 0x33334444;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);

        if (!strstr(out, "    AccurateRip 450: 33334444 (not looked up: AccurateRip lists the whole track at confidence 0)\n"))
            FAIL("accurip/450-gate: the fallback was reached with %s matched "
                 "at confidence 0 -- that is a match, not a disagreement",
                 zero_is_v1 ? "v1" : "v2");
        free_ctx(ctx);
    }
}

/* cyanrip_log.c:607 [> to >=] -- the `Scope:` line.
 *
 * This is the line that stops a consumer adding the per-track paranoia
 * counters up and expecting the disc total. They only sum when nothing
 * re-read: the per-track baseline is snapshotted after `repeat_ripping:`, so a
 * -Z re-read resets it and the per-track figure describes the LAST pass while
 * the disc counters are process-global and sum every pass. Round 5 recorded
 * the opposite as a verified invariant and it survived four checks, because
 * every artifact anyone checked it against had read each track exactly once.
 *
 * The line exists to say so, and it is printed only when a track was actually
 * re-read -- so a single-pass rip stays byte-identical. Both halves are
 * asserted: a re-read must carry the caveat, and a single read must not. */
static void test_scope_line_marks_a_re_read(void)
{
    const struct { int repeats; int want_scope; } cases[] = {
        { 0, 0 }, { 1, 0 }, { 3, 1 },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.total_repeats = cases[i].repeats;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);

        expect_line(out, "  Paranoia status counts:", "scope/block");
        char want[160];
        snprintf(want, sizeof(want),
                 "    Scope:         the last of %i reads; the disc totals "
                 "below sum all of them", cases[i].repeats);
        if (cases[i].want_scope)
            expect_line(out, want, "scope/present");
        else if (strstr(out, "Scope:"))
            FAIL("scope: a Scope: line was written for a track read %i time(s), "
                 "which makes a single-pass rip differ from every previous one",
                 cases[i].repeats);
        free_ctx(ctx);
    }
}

/* =====================================================================
 * Pregap provenance. Four of the six states need a drive's Q sub-channel and
 * no disc image can produce them, so until now the only wordings any artifact
 * had ever shown were `unknown (sub-channel unreadable)` and a plain LSN.
 * cyanrip_log.c:315 [== to !=] swapped two REASONS and nothing noticed.
 * ===================================================================== */

static void test_pregap_reasons_are_distinct(void)
{
    const struct {
        enum cyanrip_pregap_source src;
        lsn_t lsn;
        const char *reason;
        const char *provenance;    /* NULL when none is printed */
    } cases[] = {
        { CYANRIP_PREGAP_SRC_ERR_READ, CDIO_INVALID_LSN,
          "    Pregap LSN:  unknown (sub-channel unreadable)", NULL },
        { CYANRIP_PREGAP_SRC_ERR_CRC, CDIO_INVALID_LSN,
          "    Pregap LSN:  unknown (sub-channel search bounds did not meet)", NULL },
        { CYANRIP_PREGAP_SRC_NONE, CDIO_INVALID_LSN,
          "    Pregap LSN:  none", NULL },
        { CYANRIP_PREGAP_SRC_TOC, 300,
          "    Pregap LSN:  300 (duration: 00:02.00)",
          "    Pregap source: TOC" },
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 300,
          "    Pregap LSN:  300 (duration: 00:02.00)",
          "    Pregap source: sub-channel (not signalled by TOC)" },
        { CYANRIP_PREGAP_SRC_LEADIN, 300,
          "    Pregap LSN:  300 (duration: 00:02.00)",
          "    Pregap source: lead-in" },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.pregap_source = cases[i].src;
        t.pregap_lsn = cases[i].lsn;
        t.start_lsn = t.start_lsn_sig = 450;   /* 450 - 300 = 150 frames */

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);

        expect_line(out, cases[i].reason, "pregap/reason");
        if (cases[i].provenance)
            expect_line(out, cases[i].provenance, "pregap/provenance");

        /* Each reason excludes the other two. `none` and `unknown (reason)`
         * are different claims and a log that could say either must never say
         * the wrong one. */
        for (size_t j = 0; j < sizeof(cases)/sizeof(*cases); j++)
            if (strcmp(cases[j].reason, cases[i].reason))
                expect_no_line(out, cases[j].reason, "pregap/reason-exclusive");

        free_ctx(ctx);
    }
}

/* The track-1 lead-in, counted from the start of the disc.
 *
 * From round 32 (our lap 1 S13, Platterpus's lap 2 S10) track 1's length is the
 * 2-second lead-in, LSN -150..-1, plus the span from LSN 0 to its start: 150 on
 * an ordinary disc, 300 on pregap.cue's two seconds before track 1. Until then
 * the lead-in was added only when that span was 0, so both read 150. The third
 * case starts track 1 a few frames past LSN 0, which a rule of "add 150 when
 * the span is 0" also gets wrong; and a later track never gets the lead-in. */
static void test_track_one_counts_from_disc_start(void)
{
    const struct { int number; lsn_t pregap; lsn_t start; int want; } cases[] = {
        { 1, 0,   0,   150 },   /* ordinary disc: the lead-in is all of it */
        { 1, 0,   150, 300 },   /* two seconds before track 1: lead-in plus span */
        { 1, 0,   33,  183 },   /* a short span: lead-in plus 33 */
        { 2, 300, 450, 150 },   /* a later track: no lead-in involved */
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.number = cases[i].number;
        t.pregap_source = CYANRIP_PREGAP_SRC_TOC;
        t.pregap_lsn = cases[i].pregap;
        t.start_lsn = t.start_lsn_sig = cases[i].start;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);

        char want[80];
        snprintf(want, sizeof(want), "    Pregap length: %i frames", cases[i].want);
        expect_line(out, want, "pregap/lead-in");
        free_ctx(ctx);
    }
}

/* A merged pregap ends where the merge ended, at the track's INDEX 01.
 *
 * Merging moves start_lsn back to the pregap and keeps the old start in
 * merged_pregap_end, and since upstream's a95bc41 the signature LSNs are taken
 * after that, so start_lsn_sig is the pregap's own start. Measuring from it
 * gives 0 frames; the gap is pregap_lsn to merged_pregap_end. Track 1 adds the
 * lead-in to that as it does to any other end (round 32, our lap 1 S13). */
static void test_merged_pregap_counts_to_index_01(void)
{
    const struct { int number; lsn_t pregap; lsn_t merged_end; int want; } cases[] = {
        { 2, 300, 450, 150 },   /* a later track, two seconds merged in */
        { 1, 0,   150, 300 },   /* track 1: lead-in plus the merged span */
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.number = cases[i].number;
        t.pregap_source = CYANRIP_PREGAP_SRC_TOC;
        t.pregap_lsn = cases[i].pregap;
        t.start_lsn = t.start_lsn_sig = cases[i].pregap;
        t.merged_pregap_end = cases[i].merged_end;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);

        char want[80];
        snprintf(want, sizeof(want), "    Pregap length: %i frames", cases[i].want);
        expect_line(out, want, "pregap/merged");
        free_ctx(ctx);
    }
}

/* A pregap the TOC does not signal is searched for twice
 * (subchannel-pregap-varies): track 9 of the reference disc reads 94 frames in
 * some rips and 95 in others, and track 4's 158 reads 0 in a few. The first
 * search's answer is ripped, as before; when the second disagrees, the
 * provenance line gives both counts against the same end Pregap length: uses,
 * and otherwise it reads exactly as it did. */
static void test_pregap_two_searches(void)
{
    const char *plain = "    Pregap source: sub-channel (not signalled by TOC)";
    const struct {
        enum cyanrip_pregap_source src;
        lsn_t first, second, start, merged_end;
        const char *want;      /* the provenance line */
        const char *length;    /* the Pregap length: line, NULL when none */
    } cases[] = {
        /* track 9: 94 then 95 */
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 356, 355, 450, CDIO_INVALID_LSN,
          "    Pregap source: sub-channel (not signalled by TOC; two searches read 94 and 95 frames, the first is used)",
          "    Pregap length: 94 frames" },
        /* track 4: no pregap found, then 158 */
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 450, 292, 450, CDIO_INVALID_LSN,
          "    Pregap source: sub-channel (not signalled by TOC; two searches read 0 and 158 frames, the first is used)",
          "    Pregap length: 0 frames" },
        /* merged: both counted to where the merge ended, INDEX 01 */
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 356, 355, 356, 450,
          "    Pregap source: sub-channel (not signalled by TOC; two searches read 94 and 95 frames, the first is used)",
          "    Pregap length: 94 frames" },
        /* the searches agree, or the second did not complete: as before */
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 356, 356, 450, CDIO_INVALID_LSN, NULL,
          "    Pregap length: 94 frames" },
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 356, CDIO_INVALID_LSN, 450, CDIO_INVALID_LSN, NULL,
          "    Pregap length: 94 frames" },
        /* split off into a track of its own, which leaves no pregap here */
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, CDIO_INVALID_LSN, 355, 450, CDIO_INVALID_LSN, NULL,
          NULL },
        /* only a sub-channel search is searched twice */
        { CYANRIP_PREGAP_SRC_TOC, 300, 299, 450, CDIO_INVALID_LSN,
          "    Pregap source: TOC", "    Pregap length: 150 frames" },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.number = 9;
        t.pregap_source = cases[i].src;
        t.pregap_lsn = cases[i].first;
        t.pregap_lsn_second = cases[i].second;
        t.start_lsn = t.start_lsn_sig = cases[i].start;
        t.merged_pregap_end = cases[i].merged_end;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);

        const char *want = cases[i].want;
        if (!want && cases[i].src == CYANRIP_PREGAP_SRC_SUBCHANNEL)
            want = plain;
        expect_line(out, want, "pregap/two-searches");
        if (want != plain)
            expect_no_line(out, plain, "pregap/two-searches-plain");
        if (cases[i].length)
            expect_line(out, cases[i].length, "pregap/two-searches-length");
        if (!cases[i].want && strstr(out, "two searches"))
            FAIL("pregap/two-searches: case %zu names two searches it should not", i);
        free_ctx(ctx);
    }
}

/* What the sub-channel search saw (our round 36 lap 8 S5): a line for every
 * track a search ran on, found or not, and none for a TOC or a lead-in. Its
 * `unknown` arm says which stretch it left undecided. */
static void test_pregap_search_line(void)
{
    const struct {
        enum cyanrip_pregap_source src;
        lsn_t lsn;
        struct cyanrip_pregap_stats st;
        const char *want;      /* NULL when no search line is printed */
    } cases[] = {
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 356,
          { .searched = 1, .asked = 37, .crc_failed = 2, .elsewhere = 3,
            .left = 355, .right = 356 },
          "    Pregap search: 37 sectors asked; 2 reads failed the CRC; 0 sectors "
          "gave no frame passing it; 3 frames were another sector's; 0 had no "
          "address; frames answer +0 sectors off" },
        /* every frame for the stuck sector its neighbour's: no CRC failed */
        { CYANRIP_PREGAP_SRC_ERR_CRC, CDIO_INVALID_LSN,
          { .searched = 1, .asked = 412, .elsewhere = 408, .shift = 1,
            .harder = 1, .left = 145566, .right = 145568 },
          "    Pregap search: 412 sectors asked; 0 reads failed the CRC; 0 sectors "
          "gave no frame passing it; 408 frames were another sector's; 0 had no "
          "address; frames answer +1 sectors off; 200-retry pass ran; LSN 145567 "
          "to 145567 undecided" },
        { CYANRIP_PREGAP_SRC_ERR_READ, CDIO_INVALID_LSN,
          { .searched = 1, .asked = 1, .shift = -2, .left = 128757, .right = 145662 },
          "    Pregap search: 1 sectors asked; 0 reads failed the CRC; 0 sectors "
          "gave no frame passing it; 0 frames were another sector's; 0 had no "
          "address; frames answer -2 sectors off; LSN 128758 to 145661 undecided" },
        { CYANRIP_PREGAP_SRC_TOC, 300, { 0 }, NULL },
        { CYANRIP_PREGAP_SRC_LEADIN, 0, { 0 }, NULL },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.pregap_source = cases[i].src;
        t.pregap_lsn = cases[i].lsn;
        t.pregap_lsn_second = CDIO_INVALID_LSN;
        t.merged_pregap_end = CDIO_INVALID_LSN;
        t.pregap_stats = cases[i].st;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);

        if (cases[i].want)
            expect_line(out, cases[i].want, "pregap/search");
        else if (strstr(out, "Pregap search:"))
            FAIL("pregap/search: case %zu printed a search line with no search", i);
        free_ctx(ctx);
    }
}

/* A search narrowed to one sector without deciding it prints both lengths,
 * in the track block and the `Gaps:` row, and the cue sheet takes the
 * earlier bound for INDEX 00: our round 38 lap 1 S8, which Platterpus's lap 2
 * S5 accepted, with their S8 (c)'s answer for `Pregap LSN:` and `Gaps:`. The
 * numbers are the reference disc's track 9 since `.27`: LSN 145567 left
 * between bounds 145566 and 145568, INDEX 01 at 145662. A stretch of two
 * sectors stays `unknown`. No image reaches either: its sub-channel is
 * unreadable. */
static void test_pregap_undecided(void)
{
    const struct {
        lsn_t left, right;
        enum cyanrip_pregap_source src;
        const char *block1, *block2, *gap;
        lsn_t cue;
    } cases[] = {
        { 145566, 145568, CYANRIP_PREGAP_SRC_ERR_CRC,
          "    Pregap LSN:  145567 or 145568 (undecided)",
          "    Pregap length: 94 or 95 frames (undecided)",
          "    pregap of track 9: 94 or 95 frames (undecided)", 145567 },
        { 145565, 145568, CYANRIP_PREGAP_SRC_ERR_CRC,
          "    Pregap LSN:  unknown (sub-channel search bounds did not meet)", NULL,
          "    pregap of track 9 unknown (sub-channel search bounds did not meet)",
          CDIO_INVALID_LSN },
        { 145566, 145568, CYANRIP_PREGAP_SRC_ERR_READ,
          "    Pregap LSN:  unknown (sub-channel unreadable)", NULL,
          "    pregap of track 9 unknown (sub-channel unreadable)", CDIO_INVALID_LSN },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.number = 9;
        t.pregap_source = cases[i].src;
        t.pregap_lsn = t.pregap_lsn_second = CDIO_INVALID_LSN;
        t.merged_pregap_end = t.dropped_pregap_start = CDIO_INVALID_LSN;
        t.start_lsn = t.start_lsn_sig = 145662;
        t.pregap_stats = (struct cyanrip_pregap_stats){ .searched = 1, .asked = 412,
                                                        .left = cases[i].left,
                                                        .right = cases[i].right };

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);
        expect_line(out, cases[i].block1, "pregap/undecided block");
        if (cases[i].block2)
            expect_line(out, cases[i].block2, "pregap/undecided length");
        else if (strstr(out, "Pregap length:"))
            FAIL("pregap/undecided: case %zu printed a length for no pregap", i);

        cyanrip_log_gap_not_found(ctx, &t);
        expect_line(drain(ctx), cases[i].gap, "pregap/undecided Gaps row");

        /* INDEX 00 at the earlier bound, into the previous track's file,
         * which the TOC leaves the pregap at: B frames before INDEX 01 */
        if (crip_cue_pregap_lsn(&t) != cases[i].cue)
            FAIL("pregap/undecided cue: case %zu places INDEX 00 at %i, not %i",
                 i, (int)crip_cue_pregap_lsn(&t), (int)cases[i].cue);
        if (cases[i].cue != CDIO_INVALID_LSN &&
            (!crip_track_has_appended_pregap(crip_cue_pregap_lsn(&t), t.start_lsn_sig,
                                             t.dropped_pregap_start, t.merged_pregap_end,
                                             1, 1) ||
             t.start_lsn_sig - crip_cue_pregap_lsn(&t) != 95))
            FAIL("pregap/undecided cue: case %zu writes no INDEX 00 95 frames before "
                 "INDEX 01", i);
        free_ctx(ctx);
    }
}

/* Since `.38`, where the formatted-Q search left one sector undecided, that
 * sector is read again as raw P-W (src/pregap.c,
 * pregap_search_subq_then_pw()), and a `Pregap re-read:` line directly below
 * `Pregap search:` says what those reads saw and came to. `Pregap search:`
 * itself says what the formatted-Q search came to, undecided sector and all,
 * since `.40` where the re-read decided it too: Platterpus reads its value
 * whole, that clause included. Decided,
 * `Pregap source:` names the sector the formatted-Q search left and says the
 * re-read decided it, under the 200 characters Platterpus keeps of it, and the
 * rest of the block reads as for any decided pregap; undecided or refused,
 * every line but the new one reads as it did, the `Gaps:` row and the cue's
 * INDEX 00 included. With no re-read there is no such line and no such
 * source. The numbers are the reference disc's track 9: LSN 145567 between
 * bounds 145566 and 145568, INDEX 01 at 145662. No image reaches any of it:
 * its sub-channel is unreadable. */
static void test_pregap_rawpw(void)
{
    static const char *const search =
        "    Pregap search: 412 sectors asked; 0 reads failed the CRC; 0 sectors "
        "gave no frame passing it; 408 frames were another sector's; 0 had no "
        "address; frames answer +1 sectors off; 200-retry pass ran";
    static const char *const plain = "    Pregap source: sub-channel (not signalled by TOC)";
    const struct {
        enum cyanrip_pregap_source src;
        lsn_t lsn, second;
        int rawpw, reads, failed;
        const char *lsn_line, *length, *source, *undecided, *reread, *gap;
        lsn_t cue;
    } cases[] = {
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145567, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_DECIDED, 1, 0,
          "    Pregap LSN:  145567 (duration: 00:01.20)",
          "    Pregap length: 95 frames",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 undecided, a raw P-W re-read decided it)",
          "; LSN 145567 to 145567 undecided",
          "    Pregap re-read: raw P-W of LSN 145567: 1 read; 0 failed the CRC; 0 "
          "frames were another sector's; decided it", NULL, 145567 },
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145568, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_DECIDED, 3, 2,
          "    Pregap LSN:  145568 (duration: 00:01.19)",
          "    Pregap length: 94 frames",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 undecided, a raw P-W re-read decided it)",
          "; LSN 145567 to 145567 undecided",
          "    Pregap re-read: raw P-W of LSN 145567: 3 reads; 2 failed the CRC; 0 "
          "frames were another sector's; decided it", NULL, 145568 },
        /* the second search disagreeing: both said, the first used */
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145567, 145568,
          CYANRIP_PREGAP_RAWPW_DECIDED, 1, 0,
          "    Pregap LSN:  145567 (duration: 00:01.20)",
          "    Pregap length: 95 frames",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 undecided, a raw P-W re-read decided it; two searches read 95 and "
          "94 frames, the first is used)", "; LSN 145567 to 145567 undecided",
          "    Pregap re-read: raw P-W of LSN 145567: 1 read; 0 failed the CRC; 0 "
          "frames were another sector's; decided it", NULL, 145567 },
        /* no raw read passed, and those a bit away from it agreed (.40), on
         * either side of the boundary, and with the longest source line */
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145567, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_ONE_BIT, 207, 207,
          "    Pregap LSN:  145567 (duration: 00:01.20)",
          "    Pregap length: 95 frames",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 undecided, raw P-W reads one bit from passing the CRC decided it)",
          "; LSN 145567 to 145567 undecided",
          "    Pregap re-read: raw P-W of LSN 145567: 207 reads; 207 failed the CRC; 0 "
          "frames were another sector's; decided it from 201 failed reads, each one bit "
          "from passing the CRC", NULL, 145567 },
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145568, 145567,
          CYANRIP_PREGAP_RAWPW_ONE_BIT, 207, 207,
          "    Pregap LSN:  145568 (duration: 00:01.19)",
          "    Pregap length: 94 frames",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 undecided, raw P-W reads one bit from passing the CRC decided it; two "
          "searches read 94 and 95 frames, the first is used)",
          "; LSN 145567 to 145567 undecided",
          "    Pregap re-read: raw P-W of LSN 145567: 207 reads; 207 failed the CRC; 0 "
          "frames were another sector's; decided it from 201 failed reads, each one bit "
          "from passing the CRC", NULL, 145568 },
        { CYANRIP_PREGAP_SRC_ERR_CRC, CDIO_INVALID_LSN, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_UNDECIDED, 207, 207,
          "    Pregap LSN:  145567 or 145568 (undecided)",
          "    Pregap length: 94 or 95 frames (undecided)", NULL,
          "; LSN 145567 to 145567 undecided",
          "    Pregap re-read: raw P-W of LSN 145567: 207 reads; 207 failed the CRC; 0 "
          "frames were another sector's; left it undecided",
          "    pregap of track 9: 94 or 95 frames (undecided)", 145567 },
        { CYANRIP_PREGAP_SRC_ERR_CRC, CDIO_INVALID_LSN, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_REFUSED, 2, 0,
          "    Pregap LSN:  145567 or 145568 (undecided)",
          "    Pregap length: 94 or 95 frames (undecided)", NULL,
          "; LSN 145567 to 145567 undecided",
          "    Pregap re-read: raw P-W of LSN 145567: 2 reads; 0 failed the CRC; 0 "
          "frames were another sector's; ended by a read the drive refused",
          "    pregap of track 9: 94 or 95 frames (undecided)", 145567 },
        /* no re-read: as before, and no line for one */
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145568, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_NONE, 0, 0,
          "    Pregap LSN:  145568 (duration: 00:01.19)",
          "    Pregap length: 94 frames", plain, "", NULL, NULL, 145568 },
        { CYANRIP_PREGAP_SRC_ERR_CRC, CDIO_INVALID_LSN, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_NONE, 0, 0,
          "    Pregap LSN:  145567 or 145568 (undecided)",
          "    Pregap length: 94 or 95 frames (undecided)", NULL,
          "; LSN 145567 to 145567 undecided", NULL,
          "    pregap of track 9: 94 or 95 frames (undecided)", 145567 },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        char want[1024];
        base_track(&t);
        t.number = 9;
        t.pregap_source = cases[i].src;
        t.pregap_lsn = cases[i].lsn;
        t.pregap_lsn_second = cases[i].second;
        t.start_lsn = t.start_lsn_sig = 145662;
        t.pregap_stats = (struct cyanrip_pregap_stats){
            .searched = 1, .asked = 412, .elsewhere = 408, .shift = 1, .harder = 1,
            .left = 145566, .right = 145568, .rawpw = cases[i].rawpw,
            .rawpw_left = cases[i].rawpw ? 145566 : 0,
            .rawpw_right = cases[i].rawpw ? 145568 : 0,
            .rawpw_reads = cases[i].reads, .rawpw_crc_failed = cases[i].failed,
            .rawpw_one_bit = cases[i].rawpw == CYANRIP_PREGAP_RAWPW_ONE_BIT ? 201 : 0 };

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);
        expect_line(out, cases[i].lsn_line, "pregap/rawpw LSN");
        expect_line(out, cases[i].length, "pregap/rawpw length");
        if (cases[i].source) {
            expect_line(out, cases[i].source, "pregap/rawpw source");
            /* Platterpus keeps up to 200 characters of the value */
            const size_t value = strlen(cases[i].source) - strlen("    Pregap source: ");
            if (value > 200)
                FAIL("pregap/rawpw: case %zu's source value is %zu characters", i, value);
        } else if (strstr(out, "Pregap source:")) {
            FAIL("pregap/rawpw: case %zu gives a source for no pregap", i);
        }
        if (cases[i].source != plain)
            expect_no_line(out, plain, "pregap/rawpw plain source");

        /* `Pregap search:` as the search ended, whatever the re-read then
         * came to, and the re-read's line, when there is one, after it */
        snprintf(want, sizeof(want), "%s%s", search, cases[i].undecided);
        expect_line(out, want, "pregap/rawpw search");
        if (cases[i].reread) {
            snprintf(want, sizeof(want), "\n%s%s\n%s\n", search, cases[i].undecided,
                     cases[i].reread);
            if (!strstr(out, want))
                FAIL("pregap/rawpw: case %zu has no line\n%s\ndirectly below "
                     "Pregap search:", i, cases[i].reread);
        } else if (strstr(out, "Pregap re-read:")) {
            FAIL("pregap/rawpw: case %zu prints a re-read no search made", i);
        }
        if (cases[i].src == CYANRIP_PREGAP_SRC_SUBCHANNEL && strstr(out, "undecided)"))
            FAIL("pregap/rawpw: case %zu, decided, prints an (undecided) line", i);

        if (cases[i].gap) {
            cyanrip_log_gap_not_found(ctx, &t);
            expect_line(drain(ctx), cases[i].gap, "pregap/rawpw Gaps row");
        }
        if (crip_cue_pregap_lsn(&t) != cases[i].cue)
            FAIL("pregap/rawpw cue: case %zu places INDEX 00 at %i, not %i",
                 i, (int)crip_cue_pregap_lsn(&t), (int)cases[i].cue);
        if ((crip_pregap_undecided_lsn(&t) != CDIO_INVALID_LSN) !=
            (cases[i].src == CYANRIP_PREGAP_SRC_ERR_CRC))
            FAIL("pregap/rawpw: case %zu is %sundecided for the cue's REM", i,
                 crip_pregap_undecided_lsn(&t) == CDIO_INVALID_LSN ? "not " : "");
        free_ctx(ctx);
    }
}

/* The same where the formatted-Q search left more than one sector undecided,
 * which `.41` reads again raw too (US-82): `LSN A to B` where one sector is
 * `LSN A`, in the source and in both re-read lines, and an outcome of its own
 * where the raw reads left a shorter stretch, `left LSN C undecided`, whose
 * one sector `Pregap LSN:`, `Pregap length:`, the `Gaps:` row and the cue's
 * INDEX 00 are then given by. */
static void test_pregap_rawpw_stretch(void)
{
    static const char *const search =
        "    Pregap search: 221 sectors asked; 35 reads failed the CRC; 0 sectors "
        "gave no frame passing it; 217 frames were another sector's; 0 had no "
        "address; frames answer +0 sectors off; 200-retry pass ran; LSN 145567 to 145568 "
        "undecided";
    const struct {
        enum cyanrip_pregap_source src;
        lsn_t lsn, second;
        int rawpw;
        lsn_t left, right;
        const char *lsn_line, *source, *outcome, *gap;
        lsn_t cue;
    } cases[] = {
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145568, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_DECIDED, 145566, 145569,
          "    Pregap LSN:  145568 (duration: 00:01.19)",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 to 145568 undecided, a raw P-W re-read decided it)",
          "decided it", NULL, 145568 },
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145567, 145568,
          CYANRIP_PREGAP_RAWPW_DECIDED, 145566, 145569,
          "    Pregap LSN:  145567 (duration: 00:01.20)",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 to 145568 undecided, a raw P-W re-read decided it; two searches read 95 "
          "and 94 frames, the first is used)", "decided it", NULL, 145567 },
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145569, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_ONE_BIT, 145566, 145569,
          "    Pregap LSN:  145569 (duration: 00:01.18)",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 to 145568 undecided, raw P-W reads one bit from passing the CRC decided it)",
          "decided it from 201 failed reads, each one bit from passing the CRC", NULL, 145569 },
        { CYANRIP_PREGAP_SRC_SUBCHANNEL, 145568, 145567,
          CYANRIP_PREGAP_RAWPW_ONE_BIT, 145566, 145569,
          "    Pregap LSN:  145568 (duration: 00:01.19)",
          "    Pregap source: sub-channel (not signalled by TOC; formatted Q left LSN "
          "145567 to 145568 undecided, raw P-W reads one bit from passing the CRC decided "
          "it; two searches read 94 and 95 frames, the first is used)",
          "decided it from 201 failed reads, each one bit from passing the CRC", NULL, 145568 },
        { CYANRIP_PREGAP_SRC_ERR_CRC, CDIO_INVALID_LSN, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_UNDECIDED, 145566, 145569,
          "    Pregap LSN:  unknown (sub-channel search bounds did not meet)", NULL,
          "left it undecided",
          "    pregap of track 9 unknown (sub-channel search bounds did not meet)",
          CDIO_INVALID_LSN },
        { CYANRIP_PREGAP_SRC_ERR_CRC, CDIO_INVALID_LSN, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_UNDECIDED, 145567, 145569,
          "    Pregap LSN:  145568 or 145569 (undecided)", NULL, "left LSN 145568 undecided",
          "    pregap of track 9: 93 or 94 frames (undecided)", 145568 },
        { CYANRIP_PREGAP_SRC_ERR_CRC, CDIO_INVALID_LSN, CDIO_INVALID_LSN,
          CYANRIP_PREGAP_RAWPW_REFUSED, 145566, 145569,
          "    Pregap LSN:  unknown (sub-channel search bounds did not meet)", NULL,
          "ended by a read the drive refused",
          "    pregap of track 9 unknown (sub-channel search bounds did not meet)",
          CDIO_INVALID_LSN },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track *t = &ctx->tracks[0];
        char want[1024];
        base_track(t);
        ctx->nb_tracks = 1;
        t->number = t->cd_track_number = 9;
        t->pregap_source = cases[i].src;
        t->pregap_lsn = cases[i].lsn;
        t->pregap_lsn_second = cases[i].second;
        t->start_lsn = t->start_lsn_sig = 145662;
        t->pregap_stats = (struct cyanrip_pregap_stats){
            .searched = 1, .asked = 221, .crc_failed = 35, .elsewhere = 217, .harder = 1,
            .left = 145566, .right = 145569, .rawpw = cases[i].rawpw,
            .rawpw_left = cases[i].left, .rawpw_right = cases[i].right,
            .rawpw_reads = 414, .rawpw_crc_failed = 410,
            .rawpw_one_bit = cases[i].rawpw == CYANRIP_PREGAP_RAWPW_ONE_BIT ? 201 : 0 };

        cyanrip_log_track_end(ctx, t);
        const char *out = drain(ctx);
        expect_line(out, cases[i].lsn_line, "pregap/stretch LSN");
        if (cases[i].source) {
            expect_line(out, cases[i].source, "pregap/stretch source");
            const size_t value = strlen(cases[i].source) - strlen("    Pregap source: ");
            if (value > 200)
                FAIL("pregap/stretch: case %zu's source value is %zu characters", i, value);
        }
        snprintf(want, sizeof(want), "\n%s\n    Pregap re-read: raw P-W of LSN 145567 to "
                 "145568: 414 reads; 410 failed the CRC; 0 frames were another sector's; "
                 "%s\n", search, cases[i].outcome);
        if (!strstr(out, want))
            FAIL("pregap/stretch: case %zu does not print%sit printed\n%s", i, want, out);

        cyanrip_log_pregap_searches(ctx);
        out = drain(ctx);
        snprintf(want, sizeof(want), "\nPregap re-reads:\n    track 9: raw P-W of LSN 145567 "
                 "to 145568: 414 reads; 410 failed the CRC; 0 frames were another sector's; "
                 "%s\n", cases[i].outcome);
        if (!strstr(out, want))
            FAIL("pregap/stretch: case %zu's block does not print%sit printed\n%s", i, want, out);

        if (cases[i].gap) {
            cyanrip_log_gap_not_found(ctx, t);
            expect_line(drain(ctx), cases[i].gap, "pregap/stretch Gaps row");
        }
        if (crip_cue_pregap_lsn(t) != cases[i].cue)
            FAIL("pregap/stretch cue: case %zu places INDEX 00 at %i, not %i",
                 i, (int)crip_cue_pregap_lsn(t), (int)cases[i].cue);
        free_ctx(ctx);
    }
}

/* The header's `C2 errors:` on a drive whose page 2Ah denies C2 and whose CD
 * Read feature declares it, as the BDR-209D's do (US-85): the descriptor is
 * that drive's, 001E090403000000, in a reply of its own header and nothing
 * else. With no reply it reads as it did. No image reaches either. */
static void test_c2_from_the_feature(void)
{
    static const uint8_t conf[16] = { 0, 0, 0, 12, 0, 0, 0, 0x08,
                                      0x00, 0x1e, 0x09, 0x04, 0x03, 0, 0, 0 };
    for (int answered = 0; answered < 2; answered++) {
        cyanrip_ctx *ctx = new_ctx();
        cdrom_drive_t *drive = calloc(1, sizeof(*drive)); /* names no model */
        if (!drive) {
            printf("FAIL: out of memory\n");
            exit(1);
        }
        ctx->drive = drive;
        ctx->settings.dev_path = "/dev/sr0";
        ctx->drive_configuration.answered = answered;
        ctx->drive_configuration.nb_bytes = sizeof(conf);
        memcpy(ctx->drive_configuration.bytes, conf, sizeof(conf));
        cyanrip_log_start_report(ctx);
        expect_line(drain(ctx), answered ?
                    "C2 errors:      declared supported by drive (CD Read feature, not the "
                    "capabilities page), not used" :
                    "C2 errors:      not declared by drive (capabilities page, not measured)",
                    "C2 from the feature");
        free(drive);
        free_ctx(ctx);
    }
}

#ifndef _WIN32
/* TEXT A FULL DISK HAS NO ROOM FOR IS WRITTEN WHERE IT BELONGS ONCE THERE IS
 * (US-112, owed_text.h). The disk is a limit on the file's size, which fails a
 * write past it, and one that crosses it writes what fits first. A line put in
 * pieces waits for its end. */
static void expect_file(FILE *f, const char *want, const CRIPOwed *o, int err, const char *what)
{
    char got[256];
    fseek(f, 0, SEEK_SET);
    const size_t n = fread(got, 1, sizeof(got) - 1, f);
    got[n] = '\0';
    fseek(f, 0, SEEK_END);
    if (strcmp(got, want))
        FAIL("owed text: %s: the file holds \"%s\", not \"%s\"", what, got, want);
    if (o->err != err)
        FAIL("owed text: %s: err %i, not %i", what, o->err, err);
}

/* A pipe has no place to go back to, where ftell() fails, so what is put there
 * goes straight out, and what does not is lost: `.43`'s first code lost all of
 * a log written to one (its second reader, 2026-12-29) */
static void test_owed_pipe(void)
{
    CRIPOwed o = { 0 };
    char got[32] = "";
    int fd[2];
    FILE *f = pipe(fd) ? NULL : fdopen(fd[1], "w");
    if (!f) {
        FAIL("owed text: no pipe to test with");
        return;
    }
    setvbuf(f, NULL, _IONBF, 0);
    errno = EDOM;
    crip_owed_put(f, &o, "one\n", 4);
    crip_owed_put(f, &o, "tw", 2);
    crip_owed_put(f, &o, "o\n", 2);
    if (errno != EDOM)
        FAIL("owed text: a pipe: errno is %i after a write that went", errno);
    /* Empty, it would wait for a writer that is this test */
    fcntl(fd[0], F_SETFL, O_NONBLOCK);
    if (read(fd[0], got, sizeof(got) - 1) < 0 || strcmp(got, "one\ntwo\n"))
        FAIL("owed text: a pipe holds \"%s\", not two lines", got);
    if (o.err || o.lost || o.len)
        FAIL("owed text: a pipe that took it all: err %i, lost %i", o.err, o.lost);

    void (*was)(int) = signal(SIGPIPE, SIG_IGN);
    close(fd[0]);
    crip_owed_put(f, &o, "three\n", 6);
    crip_owed_put(f, &o, "four\n", 5);
    if (crip_owed_close(f, &o) != EPIPE || !o.lost || o.text)
        FAIL("owed text: a pipe nobody reads: err %i, lost %i", o.err, o.lost);
    signal(SIGPIPE, was);
}

static void test_owed_text(void)
{
    struct rlimit had, small;
    CRIPOwed o = { 0 };
    FILE *f = tmpfile();
    if (!f || getrlimit(RLIMIT_FSIZE, &had)) {
        FAIL("owed text: no file or no limit to test with");
        return;
    }
    setvbuf(f, NULL, _IONBF, 0);
    void (*was)(int) = signal(SIGXFSZ, SIG_IGN);

    crip_owed_put(f, &o, "one\n", 4);
    crip_owed_put(f, &o, "tw", 2);
    expect_file(f, "one\n", &o, 0, "a line without its end");
    crip_owed_put(f, &o, "o\n", 2);
    expect_file(f, "one\ntwo\n", &o, 0, "its end");

    small = had;
    small.rlim_cur = 10;
    setrlimit(RLIMIT_FSIZE, &small);
    errno = EDOM;
    crip_owed_put(f, &o, "three\n", 6);
    if (errno != EDOM)
        FAIL("owed text: errno is %i after a write that failed", errno);
    crip_owed_put(f, &o, "four\n", 5);
    expect_file(f, "one\ntwo\nth", &o, EFBIG, "no room");
    setrlimit(RLIMIT_FSIZE, &had);
    crip_owed_put(f, &o, "five\n", 5);
    expect_file(f, "one\ntwo\nthree\nfour\nfive\n", &o, 0, "room again");

    crip_owed_put(f, &o, "end", 3);
    crip_owed_pay(f, &o);
    expect_file(f, "one\ntwo\nthree\nfour\nfive\nend", &o, 0, "the last piece");
    crip_owed_lost(&o, ENOMEM);
    crip_owed_put(f, &o, "x", 1);
    crip_owed_put(f, &o, "\n", 1);
    if (crip_owed_close(f, &o) != ENOMEM || o.text || o.len)
        FAIL("owed text: lost text was forgotten, or its memory kept");

    signal(SIGXFSZ, was);
}
#endif

/* `Filled in:`, the frames paranoia gave no audio for (US-97): both numbers
 * always, so a reader need not work one out, and no line for a read that had
 * none, which is every read of an undamaged disc. */
static void test_filled_in(void)
{
    static const struct { int frames, not_filled; const char *want; } cases[] = {
        { 10, 1, "    Filled in:   10 frames read without paranoia: 9 used, unverified; 1 not filled" },
        { 1, 1, "    Filled in:   1 frame read without paranoia: 0 used, unverified; 1 not filled" },
        { 2, 0, "    Filled in:   2 frames read without paranoia: 2 used, unverified; 0 not filled" },
        { 0, 0, NULL },
    };
    for (int i = 0; i < FF_ARRAY_ELEMS(cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.filled_in.frames = cases[i].frames;
        t.filled_in.not_filled = cases[i].not_filled;
        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);
        if (cases[i].want)
            expect_line(out, cases[i].want, "filled in");
        else if (strstr(out, "Filled in:"))
            FAIL("filled in: a line for a read that filled in nothing");
        free_ctx(ctx);
    }
}

/* The two disc-level blocks after `Gaps:`, for tracks ripped or not: every
 * searched track's record, the search's own ending in it, then, only where a
 * raw P-W re-read ran, those tracks' re-reads, word for word as each track's
 * own block has them. Nothing at all where no search ran. */
static void test_pregap_searches(void)
{
    static const char *const want =
        "Pregap searches:\n"
        "    track 4: 90 sectors asked; 0 reads failed the CRC; 0 sectors gave no frame "
        "passing it; 0 frames were another sector's; 0 had no address; frames answer +0 "
        "sectors off\n"
        "    track 9: 175 sectors asked; 201 reads failed the CRC; 1 sectors gave no frame "
        "passing it; 117 frames were another sector's; 0 had no address; frames answer +0 "
        "sectors off; 200-retry pass ran; LSN 145567 to 145567 undecided\n"
        "    track 10: 12 sectors asked; 9 reads failed the CRC; 2 sectors gave no frame "
        "passing it; 0 frames were another sector's; 0 had no address; frames answer +0 "
        "sectors off; LSN 160001 to 160004 undecided\n"
        "\n";
    static const char *const rereads =
        "Pregap re-reads:\n"
        "    track 9: raw P-W of LSN 145567: 142 reads; 141 failed the CRC; 0 frames were "
        "another sector's; decided it\n"
        "\n";

    for (int rawpw = 0; rawpw < 2; rawpw++) {
        cyanrip_ctx *ctx = new_ctx();
        ctx->nb_tracks = 11;
        for (int i = 0; i < 11; i++) {
            base_track(&ctx->tracks[i]);
            ctx->tracks[i].number = ctx->tracks[i].cd_track_number = i + 1;
        }
        cyanrip_log_pregap_searches(ctx);
        if (drain(ctx)[0])
            FAIL("pregap searches: a block with no search run");

        cyanrip_track *t = &ctx->tracks[3];
        t->pregap_source = CYANRIP_PREGAP_SRC_SUBCHANNEL;
        t->pregap_stats = (struct cyanrip_pregap_stats){
            .searched = 1, .asked = 90, .left = 60000, .right = 60001 };
        t = &ctx->tracks[8];
        t->pregap_source = rawpw ? CYANRIP_PREGAP_SRC_SUBCHANNEL : CYANRIP_PREGAP_SRC_ERR_CRC;
        t->pregap_stats = (struct cyanrip_pregap_stats){
            .searched = 1, .asked = 175, .crc_failed = 201, .no_frame = 1, .elsewhere = 117,
            .harder = 1, .left = 145566, .right = 145568,
            .rawpw = rawpw ? CYANRIP_PREGAP_RAWPW_DECIDED : CYANRIP_PREGAP_RAWPW_NONE,
            .rawpw_reads = rawpw ? 142 : 0, .rawpw_crc_failed = rawpw ? 141 : 0 };
        t = &ctx->tracks[9];
        t->pregap_source = CYANRIP_PREGAP_SRC_ERR_READ;
        t->pregap_stats = (struct cyanrip_pregap_stats){
            .searched = 1, .asked = 12, .crc_failed = 9, .no_frame = 2,
            .left = 160000, .right = 160005 };

        char all[2048];
        snprintf(all, sizeof(all), "%s%s", want, rawpw ? rereads : "");
        cyanrip_log_pregap_searches(ctx);
        const char *out = drain(ctx);
        if (strcmp(out, all))
            FAIL("pregap searches: with%s a re-read, got\n%s\nwant\n%s",
                 rawpw ? "" : "out", out, all);
        free_ctx(ctx);
    }
}

/* The cue sheet itself, through cyanrip_cue_track(): an undecided pregap's
 * INDEX 00 is the earlier bound, under the previous track's FILE, the
 * longer length before INDEX 01 (our round 38 lap 1 S8, Platterpus's lap 2
 * S5). Track 8 starts at LSN 130000, so 145567 is 15567 frames into its
 * file, 03:27:42. Before `.29` the track had no INDEX 00.
 *
 * Since `.36` the TRACK block says so before INDEX 00, in the log's words:
 * `    REM PREGAP_UNDECIDED "94 or 95 frames"`, our round 43 lap 1 S13, which
 * Platterpus's lap 2 S6 accepted, written out there for the reference
 * disc's track 9, these numbers. The REM's lengths are also held against
 * the `Pregap length:` line cyanrip_log_track_end() prints for the same
 * track, and a pregap the search decided, at the same LSN, writes none. */
static void cue_track_text(cyanrip_ctx *ctx, cyanrip_track *t, char *cue,
                           size_t size)
{
    ctx->cuefile[0] = tmpfile();
    cue[0] = '\0';
    if (!ctx->cuefile[0]) {
        FAIL("cue/undecided: no tmpfile");
        return;
    }
    stub_track_path = "09.flac";
    cyanrip_cue_track(ctx, t);
    stub_track_path = NULL;
    rewind(ctx->cuefile[0]);
    size_t n = fread(cue, 1, size - 1, ctx->cuefile[0]);
    cue[n] = '\0';
    fclose(ctx->cuefile[0]);
    ctx->cuefile[0] = NULL;
}

static void test_cue_undecided_pregap(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track pt, t;
    base_track(&pt);
    base_track(&t);
    pt.number = 8;
    pt.start_lsn = pt.start_lsn_sig = 130000;
    pt.frames = 145662 - 130000;
    pt.cue_file_written = 1;
    t.number = 9;
    t.pt = &pt;
    t.pregap_source = CYANRIP_PREGAP_SRC_ERR_CRC;
    t.pregap_lsn = t.pregap_lsn_second = CDIO_INVALID_LSN;
    t.merged_pregap_end = t.dropped_pregap_start = CDIO_INVALID_LSN;
    t.start_lsn = t.start_lsn_sig = 145662;
    t.pregap_stats = (struct cyanrip_pregap_stats){ .searched = 1, .asked = 412,
                                                    .left = 145566, .right = 145568 };

    char cue[1024];
    cue_track_text(ctx, &t, cue, sizeof(cue));
    const char *want = "  TRACK 09 AUDIO\n"
                       "    REM PREGAP_UNDECIDED \"94 or 95 frames\"\n"
                       "    INDEX 00 03:27:42\n"
                       "FILE \"09.flac\" WAVE\n    INDEX 01 00:00:00\n";
    if (strcmp(cue, want))
        FAIL("cue/undecided: the cue reads\n%s\nnot\n%s", cue, want);

    /* The REM's value is the log's own: the track block's `Pregap length:`
     * less its ` (undecided)` */
    cyanrip_log_track_end(ctx, &t);
    const char *log = drain(ctx);
    const char *len = strstr(log, "\n    Pregap length: ");
    const char *rem = strstr(cue, "    REM PREGAP_UNDECIDED \"");
    if (!len || !rem) {
        FAIL("cue/undecided: the log %s a Pregap length: line and the cue %s "
             "a REM PREGAP_UNDECIDED line", len ? "has" : "lacks",
             rem ? "has" : "lacks");
    } else {
        len += strlen("\n    Pregap length: ");
        rem += strlen("    REM PREGAP_UNDECIDED \"");
        const char *len_end = strstr(len, " (undecided)\n");
        const char *rem_end = strstr(rem, "\"\n");
        if (!len_end || !rem_end || len_end - len != rem_end - rem ||
            memcmp(len, rem, len_end - len))
            FAIL("cue/undecided: the REM's lengths are not the log's "
                 "Pregap length: line's");
    }

    /* Decided at the same LSN: INDEX 00 there, and no REM */
    t.pregap_source = CYANRIP_PREGAP_SRC_SUBCHANNEL;
    t.pregap_lsn = 145567;
    t.pregap_stats = (struct cyanrip_pregap_stats){ 0 };
    cue_track_text(ctx, &t, cue, sizeof(cue));
    want = "  TRACK 09 AUDIO\n    INDEX 00 03:27:42\n"
           "FILE \"09.flac\" WAVE\n    INDEX 01 00:00:00\n";
    if (strcmp(cue, want))
        FAIL("cue/decided: the cue reads\n%s\nnot\n%s", cue, want);
    free_ctx(ctx);
}

/* =====================================================================
 * Pre-emphasis, and the two independent flags that can de-emphasise.
 * cyanrip_log.c:410 [|| to &&] survived: the fixture with pre-emphasis is
 * never ripped with -f/--deemphasis, so only one of the four states was ever
 * rendered.
 * ===================================================================== */

/* .36's six forms, each with and without its suffix, word for word our
 * round 43 lap 1 S14, which Platterpus's lap 2 S7 accepted. A drive's
 * sub-code read is the only way to four of them and no image has one, so
 * the state is built here; `preemphasis` is set as track_read_extra() sets
 * it, either flag. A data track is read for neither flag and keeps .35's
 * line. */
static void test_preemphasis_states(void)
{
    const struct {
        int toc, sub, sub_read, data, deemph, force;
        const char *want;
    } cases[] = {
        { 0, 0, 1, 0, 0, 0, "  Preemphasis:   none detected" },
        { 0, 0, 1, 0, 0, 1, "  Preemphasis:   none detected (deemphasis forced)" },
        { 0, 0, 0, 0, 0, 0, "  Preemphasis:   none detected (TOC; subcode not read)" },
        { 0, 0, 0, 0, 0, 1, "  Preemphasis:   none detected (TOC; subcode not read) (deemphasis forced)" },
        { 1, 1, 1, 0, 0, 0, "  Preemphasis:   present (TOC and subcode)" },
        { 1, 1, 1, 0, 1, 0, "  Preemphasis:   present (TOC and subcode) (deemphasis applied)" },
        { 1, 0, 1, 0, 0, 0, "  Preemphasis:   present (TOC; subcode says none)" },
        { 1, 0, 1, 0, 1, 0, "  Preemphasis:   present (TOC; subcode says none) (deemphasis applied)" },
        { 0, 1, 1, 0, 0, 0, "  Preemphasis:   present (subcode; TOC says none)" },
        { 0, 1, 1, 0, 0, 1, "  Preemphasis:   present (subcode; TOC says none) (deemphasis applied)" },
        { 1, 0, 0, 0, 0, 0, "  Preemphasis:   present (TOC; subcode not read)" },
        { 1, 0, 0, 0, 1, 0, "  Preemphasis:   present (TOC; subcode not read) (deemphasis applied)" },
        { 0, 0, 0, 1, 0, 0, "  Preemphasis:   none detected" },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.preemphasis_in_toc = cases[i].toc;
        t.preemphasis_in_subcode = cases[i].sub;
        t.preemphasis_subcode_read = cases[i].sub_read;
        t.preemphasis = cases[i].toc || cases[i].sub;
        t.track_is_data = cases[i].data;
        ctx->settings.deemphasis = cases[i].deemph;
        ctx->settings.force_deemphasis = cases[i].force;

        cyanrip_log_track_end(ctx, &t);
        expect_line(drain(ctx), cases[i].want, "preemphasis");
        free_ctx(ctx);
    }
}

/* =====================================================================
 * `Pregap sample peak:`, .36: our round 36 lap 1 S17's wording, its example
 * value among the cases, put in our round 43 lap 1 S60 and accepted in
 * Platterpus's lap 2 S11. sc_pregap_sample_peak() reads the measured and
 * the unknown forms off images; this pins each form's text, and that no line
 * prints where no read was made.
 * ===================================================================== */

static void test_pregap_peak_line(void)
{
    const struct {
        enum crip_pregap_peak state;
        double amp;
        const char *reason;
        const char *want;
    } cases[] = {
        { CRIP_PREGAP_PEAK_READ, 0.123, NULL,
          "    Pregap sample peak: 12.3% (-18.2 dBFS), not ripped" },
        { CRIP_PREGAP_PEAK_READ, 0.0, NULL,
          "    Pregap sample peak: 0.0% (-inf dBFS), not ripped" },
        { CRIP_PREGAP_PEAK_READ, 1.0, NULL,
          "    Pregap sample peak: 100.0% (0.0 dBFS), not ripped" },
        { CRIP_PREGAP_PEAK_UNKNOWN, 0.0, "the read of LSN 40 failed",
          "    Pregap sample peak: unknown (the read of LSN 40 failed)" },
        { CRIP_PREGAP_PEAK_NONE, 0.5, NULL, NULL },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.number = t.cd_track_number = 1;
        t.pregap_peak_state = cases[i].state;
        t.pregap_peak_rel_amp = cases[i].amp;
        if (cases[i].reason)
            snprintf(t.pregap_peak_reason, sizeof(t.pregap_peak_reason), "%s",
                     cases[i].reason);

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);
        if (cases[i].want)
            expect_line(out, cases[i].want, "pregap peak");
        else if (strstr(out, "Pregap sample peak:"))
            FAIL("pregap peak: a line printed where no read was made");
        free_ctx(ctx);
    }
}

/* =====================================================================
 * The ISRC read from the disc (round 35, Platterpus's TASKS R20). An image
 * reaches a code, `none` and the driver's `unknown` through the imagecap
 * shim (sc_disc_isrc_line()); the arms built here are the ones no rip
 * reaches: a track whose read never ran, whatever a stale flag says, and a
 * data track, which has no line at all.
 * ===================================================================== */

static void test_disc_isrc_states(void)
{
    const struct {
        int extra_read, none, malformed;
        const char *isrc, *reason, *want;
    } cases[] = {
        { 1, 0, 0, "USRC17607839", NULL, "  Disc ISRC:     USRC17607839" },
        { 1, 1, 0, NULL, "libcdio returned none",
          "  Disc ISRC:     none (libcdio returned none)" },
        { 1, 1, 0, NULL, "libcdio returned an all-zero ISRC",
          "  Disc ISRC:     none (libcdio returned an all-zero ISRC)" },
        { 1, 0, 0, NULL, "the driver does not report reading ISRC",
          "  Disc ISRC:     unknown (the driver does not report reading ISRC)" },
        { 1, 0, 0, NULL, "out of memory", "  Disc ISRC:     unknown (out of memory)" },
        { 0, 1, 0, NULL, "libcdio returned none", "  Disc ISRC:     unknown (not read)" },
        { 0, 0, 0, NULL, NULL, "  Disc ISRC:     unknown (not read)" },
        /* A code that is not an ISO 3901 code: the code where `none` or
         * `unknown` stands, with its reason (round 35, our lap 4 S5). */
        { 1, 0, 1, "1234567890AB", "not an ISO 3901 code, so not used",
          "  Disc ISRC:     1234567890AB (not an ISO 3901 code, so not used)" },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.extra_read = cases[i].extra_read;
        t.isrc_disc_none = cases[i].none;
        t.isrc_disc_malformed = cases[i].malformed;
        t.isrc_disc = (char *)cases[i].isrc;
        t.isrc_disc_reason = cases[i].reason;

        cyanrip_log_track_end(ctx, &t);
        expect_line(drain(ctx), cases[i].want, "disc-isrc");
        free_ctx(ctx);
    }

    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    t.track_is_data = 1;
    t.frames = 1000;
    cyanrip_log_track_end(ctx, &t);
    if (strstr(drain(ctx), "Disc ISRC:"))
        FAIL("disc-isrc: a data track was given a Disc ISRC: line");
    free_ctx(ctx);
}

/* crip_isrc_is_iso3901(): two letters, three letters or digits, seven digits,
 * and nothing after (round 35, our lap 4 S4). Each rejected code breaks one
 * position's class, and each accepted one has a digit or a letter where only
 * the wider class allows it, so moving a boundary by one fails a case. */
static void test_isrc_iso3901(void)
{
    const struct { const char *code; int want; } cases[] = {
        { "USRC17607839", 1 },
        { "GBAYE0601498", 1 },  /* a letter at 4, the registrant's last */
        { "FR6V81200001", 1 },  /* a digit at 2, the registrant's first */
        { "usrc17607839", 0 },  /* lower case */
        { "1234567890AB", 0 },  /* digits where the country is */
        { "U1RC17607839", 0 },  /* a digit at 1, in the country */
        { "USRC1A607839", 0 },  /* a letter at 5, the year's first */
        { "USRC1760783A", 0 },  /* a letter at 11, the designation's last */
        { "USR-17607839", 0 },
        { "USRC1760783", 0 },   /* eleven */
        { "USRC176078390", 0 }, /* thirteen */
        { "", 0 },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++)
        if (crip_isrc_is_iso3901(cases[i].code) != cases[i].want)
            FAIL("isrc-iso3901: %s gave %i, not %i", cases[i].code,
                 !cases[i].want, cases[i].want);
}

/* =====================================================================
 * Under -O, the frames a track read outside the disc (round 35). An image
 * refuses every one, which sc_overread_bounded() rips; a drive that reads
 * them, and a track that read none, are built here.
 * ===================================================================== */

static void test_beyond_disc_states(void)
{
    const struct {
        int frames, refused;
        const char *want;
    } cases[] = {
        { 2, 2, "    Beyond disc: 2 of 2 frames refused (written as silence)" },
        { 2, 0, "    Beyond disc: 0 of 2 frames refused (written as silence)" },
        { 3, 1, "    Beyond disc: 1 of 3 frames refused (written as silence)" },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.overread_frames = cases[i].frames;
        t.overread_refused = cases[i].refused;

        cyanrip_log_track_end(ctx, &t);
        expect_line(drain(ctx), cases[i].want, "beyond-disc");
        free_ctx(ctx);
    }

    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    cyanrip_log_track_end(ctx, &t);
    if (strstr(drain(ctx), "Beyond disc:"))
        FAIL("beyond-disc: a track that read nothing outside the disc has the line");
    free_ctx(ctx);
}

/* =====================================================================
 * The secure re-read verdict, all three arms. `not attempted` and `did NOT
 * converge` are the two a consumer must never confuse, and only `converged`
 * appears in any committed artifact.
 * ===================================================================== */

static void test_secure_reread_verdicts(void)
{
    const struct {
        enum cyanrip_secure_rip_state state;
        int repeats;
        const char *want;
    } cases[] = {
        { CYANRIP_SECURE_RIP_NA,        0, "  Secure re-read:  not attempted" },
        { CYANRIP_SECURE_RIP_CONVERGED, 3, "  Secure re-read:  converged after 3 reads" },
        { CYANRIP_SECURE_RIP_LIMIT_HIT, 9,
          "  Secure re-read:  did NOT converge after 9 reads (repeat limit hit)" },
    };

    for (size_t i = 0; i < sizeof(cases)/sizeof(*cases); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.secure_rip_state = cases[i].state;
        t.total_repeats = cases[i].repeats;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);
        expect_line(out, cases[i].want, "secure-reread");
        for (size_t j = 0; j < sizeof(cases)/sizeof(*cases); j++)
            if (j != i)
                expect_no_line(out, cases[j].want, "secure-reread-exclusive");
        free_ctx(ctx);
    }
}

/* cyanrip_log.c:607 [> to >=] -- the EAC CRC's "(after N rips)" suffix, which
 * must appear only when the track was actually re-read. */
static void test_eac_crc_repeat_suffix(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    t.computed_crcs = 1;
    t.eac_crc = 0x1234ABCD;
    t.total_repeats = 0;
    t.ar_db_status = CYANRIP_ACCUDB_NOT_FOUND;

    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "  EAC CRC32:     1234ABCD", "eac-crc/single");

    base_track(&t);
    t.computed_crcs = 1;
    t.eac_crc = 0x1234ABCD;
    t.total_repeats = 4;
    t.ar_db_status = CYANRIP_ACCUDB_NOT_FOUND;

    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "  EAC CRC32:     1234ABCD (after 4 rips)",
                "eac-crc/repeated");
    free_ctx(ctx);
}

/* cyanrip_log.c:466 [> to >=] -- the timing block is written only when a time
 * was actually measured. Zero is "not measured", and printing "0.00 s" and an
 * infinite speed for it would be a confident wrong field. */
static void test_timing_block_only_when_measured(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    t.rip_time_us = 0;

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);
    if (strstr(out, "Extraction speed") || strstr(out, "Elapsed:"))
        FAIL("timing: a timing block was written for a track that was never timed");

    base_track(&t);
    t.frames = 300;                 /* 300/75 = 4.0 s of audio */
    t.rip_time_us = 2000000;        /* in 2.0 s, so 2.0x */
    cyanrip_log_track_end(ctx, &t);
    out = drain(ctx);
    expect_line(out, "    Extraction speed:  2.0x", "timing/speed");
    expect_line(out, "    Elapsed:            2.00 s", "timing/elapsed");

    /* Below 1x, two significant figures. Track 18 of the 2026-10-04 run read
     * 267 s of audio in 8,161 s and printed `0.0x`. Each case sits on one side
     * of a boundary, so moving either one fails a line. */
    static const struct { int frames; int64_t us; const char *want; } slow[] = {
        { 300,   4000000, "    Extraction speed:  1.0x"   }, /* exactly 1x */
        { 300,   5000000, "    Extraction speed:  0.80x"  },
        { 300,  40000000, "    Extraction speed:  0.10x"  }, /* exactly 0.1x */
        { 300,  50000000, "    Extraction speed:  0.080x" },
        { 20025, 8161000000LL, "    Extraction speed:  0.033x" }, /* track 18 */
    };
    for (size_t i = 0; i < sizeof(slow) / sizeof(slow[0]); i++) {
        base_track(&t);
        t.frames = slow[i].frames;
        t.rip_time_us = slow[i].us;
        cyanrip_log_track_end(ctx, &t);
        expect_line(drain(ctx), slow[i].want, "timing/slow");
    }
    free_ctx(ctx);
}

/* =====================================================================
 * The two independent reasons End LSN can differ from End LSN sig. One label
 * for two causes is the defect that made an 11400-frame CD-Extra session gap
 * read as a read offset, a field normally worth one frame.
 * ===================================================================== */

static void test_end_lsn_suffixes_name_their_cause(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;

    base_track(&t);                              /* neither */
    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "    End LSN:     749", "end-lsn/plain");

    base_track(&t);                              /* read offset only */
    t.end_lsn = 750;
    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "    End LSN:     749 (with offset: 750)",
                "end-lsn/offset");

    base_track(&t);                              /* session gap */
    t.end_lsn = 749 - 11400;
    t.end_lsn_session_gap = 11400;
    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);
    expect_line(out,
                "    End LSN:     749 (less 11400 frame CD-Extra session gap, read to: -10651)",
                "end-lsn/session-gap");
    expect_no_line(out, "    End LSN:     749 (with offset: -10651)",
                   "end-lsn/session-gap");

    free_ctx(ctx);
}

/* The lead-in/lead-out padding lines, which say how many samples of the file
 * are silence this program wrote rather than audio it read, and how many
 * frames the offset reached outside the disc (US-50; our round 43 lap 1 S60,
 * word for word, with `sample` and `frame` for a count of 1 by its lap 3
 * S3). The byte offsets are setup_track_lsn()'s for -667 and +667 samples,
 * -2668 + 2352 and 2668 - 2352, and for -1 and +1, -4 and 4; the rips that
 * write them are sc_offset_silence(). */
static void test_padding_lines(void)
{
    static const struct {
        int before, after;
        ptrdiff_t offs;
        const char *want, *what;
    } cases[] = {
        { 2, 0, -316, "    Prepended:   667 samples of silence (2 frames before LSN 0, not read)",
          "padding/before" },
        { 0, 2, 316, "    Appended:    667 samples of silence (2 frames past the last audio sector, not read)",
          "padding/after" },
        { 1, 0, -4, "    Prepended:   1 sample of silence (1 frame before LSN 0, not read)",
          "padding/before, one" },
        { 0, 1, 4, "    Appended:    1 sample of silence (1 frame past the last audio sector, not read)",
          "padding/after, one" },
    };
    for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
        cyanrip_ctx *ctx = new_ctx();
        cyanrip_track t;
        base_track(&t);
        t.frames_before_disc_start = cases[i].before;
        t.frames_after_disc_end = cases[i].after;
        t.partial_frame_byte_offs = cases[i].offs;
        t.pregap_source = CYANRIP_PREGAP_SRC_TOC;
        t.pregap_lsn = 300;

        cyanrip_log_track_end(ctx, &t);
        const char *out = drain(ctx);
        expect_line(out, cases[i].want, cases[i].what);
        free_ctx(ctx);
    }
}

/* A data track is never decoded, so it reports its size and stops. The
 * `Data bytes:` line is in P2 and appears in no committed artifact. */
static void test_data_track_reports_bytes_and_stops(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    t.track_is_data = 1;
    t.frames = 1000;

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);
    expect_line(out, "    Data bytes:  2352000 (2.24 Mib)", "data-track");
    /* And none of the audio-only blocks. */
    if (strstr(out, "Duration:") || strstr(out, "Sample peak level")
        || strstr(out, "Secure re-read"))
        FAIL("data-track: an audio-only block was written for a data track");
    free_ctx(ctx);
}

/* =====================================================================
 * The disc-level AccurateRip tally: `Tracks ripped accurately: i/N`.
 *
 * cyanrip_log_finish_report() touches no drive either, so the same technique
 * reaches it. Seven mutants lived here -- :819, :821, :822 twice, :823 and
 * :825 twice -- and this is the disc's headline verdict, the one a consumer
 * shows a user.
 * ===================================================================== */

static void setup_disc(cyanrip_ctx *ctx, int nb)
{
    ctx->ar_db_status = CYANRIP_ACCUDB_FOUND;
    ctx->nb_tracks = nb;
    for (int i = 0; i < nb; i++) {
        base_track(&ctx->tracks[i]);
        ctx->tracks[i].number = i + 1;
        /* A finished read, which is what a track in the tally must be. The
         * interrupted case clears it deliberately. */
        ctx->tracks[i].audio_ripped = 1;
    }
}

static void test_disc_tally_counts_over_one_population(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 3);

    /* Track 1 verified exactly through v1, track 2 through v2, track 3 only
     * partially -- so 2 exact and 1 partial out of 3. */
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 8, .checksum = 0x11111111,
                                       .checksum_450 = 0x44444444 };
    ar_entries[1] = (CRIPAccuDBEntry){ .confidence = 8, .checksum = 0x22222222,
                                       .checksum_450 = 0x44444444 };
    for (int i = 0; i < 3; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        t->ar_db_status = CYANRIP_ACCUDB_FOUND;
        t->ar_db_entries = ar_entries;
        t->ar_db_nb_entries = 2;
        t->ar_db_max_confidence = 8;      /* threshold 3*(8+1)/4 = 6 */
    }
    ctx->tracks[0].acurip_checksum_v1 = 0x11111111;
    ctx->tracks[1].acurip_checksum_v2 = 0x22222222;
    ctx->tracks[2].acurip_checksum_v1_450 = 0x44444444;   /* conf 8 > 6 */

    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);

    /* BOTH denominators are the disc's track count, so the two lines are
     * counts over one population and a consumer can add them. The partial line
     * once divided by (nb_tracks - verified), so a disc with 13 exact and one
     * partial printed "13/14" above "1/1" -- self-referential, and read as a
     * disc-level tally it over-reports. */
    expect_line(out, "Tracks ripped accurately: 2/3", "disc-tally/exact");
    expect_line(out, "Tracks matched on one frame only: 1/3", "disc-tally/partial");
    /* Round 31's rename: the old wording claimed the track was partly
     * verified, where one frame's checksum is all that was compared. */
    if (strstr(out, "Tracks ripped partially accurately"))
        FAIL("disc-tally/partial: the one-frame tally still uses the wording "
             "round 31 replaced");
    free_ctx(ctx);
}

/* Both tallies count over the disc's AUDIO tracks. A data track never gets
 * an AccurateRip status, so it can never be in a numerator, and with every
 * track in the denominator a mixed disc whose audio all verified read `2/3`:
 * mixed.cue's shape, built here, printed that before the fix. Platterpus's
 * round 36 lap 3 S8 asked; our lap 5 S4 proposed this, their lap 6 S2
 * accepted it. */
static void test_disc_tally_counts_audio_tracks_only(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 3);
    ctx->tracks[0].track_is_data = 1;
    ctx->tracks[0].audio_ripped = 0;
    ctx->tracks[0].data_ripped = 1;
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 8, .checksum = 0x11111111,
                                       .checksum_450 = 0x44444444 };
    ar_entries[1] = (CRIPAccuDBEntry){ .confidence = 8, .checksum = 0x22222222 };
    for (int i = 1; i < 3; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        t->ar_db_status = CYANRIP_ACCUDB_FOUND;
        t->ar_db_entries = ar_entries;
        t->ar_db_nb_entries = 2;
        t->ar_db_max_confidence = 8;
    }
    ctx->tracks[1].acurip_checksum_v1 = 0x11111111;
    ctx->tracks[2].acurip_checksum_v1_450 = 0x44444444;   /* one frame only */

    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    expect_line(out, "Tracks ripped accurately: 1/2", "disc-tally/data-track exact");
    expect_line(out, "Tracks matched on one frame only: 1/2", "disc-tally/data-track partial");
    free_ctx(ctx);
}

/* The tallies divide by the audio tracks the run asked for, and -f prints
 * neither: our round 38 lap 1 S6 (a) and (b), which Platterpus's lap 2 S3
 * accepted. Before `.29`, `-l 2` on this disc printed `1/3` over the one
 * track it read and matched, and an offset search printed a tally of tracks
 * no rip read. */
/* `Secure re-reads:` under -Z, directly above `Ripping errors:`: our round
 * 38 lap 1 S5, which Platterpus's lap 2 S2 accepted. Every arm: tracks that
 * did not converge, named in one and in several; every track converged; a
 * rip that stopped with none named, which prints nothing because `every
 * track converged` would be false of the track it stopped in; and no -Z. */
static void secure_rereads_case(const int *states, const int *ripped, int n,
                                int retries, const char *want, const char *what)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, n);
    ctx->settings.ripping_retries = retries;
    for (int i = 0; i < n; i++) {
        ctx->tracks[i].secure_rip_state = states[i];
        ctx->tracks[i].audio_ripped = ripped[i];
    }
    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    const char *at = strstr(out, "\nRipping errors: ");
    const char *line = strstr(out, "Secure re-reads:");
    if (!want) {
        if (line)
            FAIL("%s: printed a `Secure re-reads:` line", what);
    } else if (!at || !line) {
        FAIL("%s: no `Secure re-reads:` line, or no `Ripping errors:`", what);
    } else {
        /* The line, whole, ends where `Ripping errors:` begins */
        size_t len = strlen(want);
        if (strncmp(line, want, len) || line + len != at)
            FAIL("%s: want `%s` directly above `Ripping errors:`", what, want);
    }
    free_ctx(ctx);
}

static void test_secure_rereads_line(void)
{
    const int C = CYANRIP_SECURE_RIP_CONVERGED, L = CYANRIP_SECURE_RIP_LIMIT_HIT,
              T = CYANRIP_SECURE_RIP_TIME_LIMIT, N = CYANRIP_SECURE_RIP_NA,
              M = CYANRIP_SECURE_RIP_AR_MATCHED;
    const int all[3] = { 1, 1, 1 };
    secure_rereads_case((int[]){ C, L, T }, all, 3, 2,
                        "Secure re-reads: 2 tracks did not converge (tracks 2, 3)",
                        "secure-rereads/two");
    secure_rereads_case((int[]){ C, L, C }, all, 3, 2,
                        "Secure re-reads: 1 track did not converge (track 2)",
                        "secure-rereads/one");
    secure_rereads_case((int[]){ C, C, C }, all, 3, 2,
                        "Secure re-reads: every track converged",
                        "secure-rereads/all");
    secure_rereads_case((int[]){ C, C, N }, (int[]){ 1, 1, 0 }, 3, 2, NULL,
                        "secure-rereads/stopped with none named");
    secure_rereads_case((int[]){ C, L, N }, (int[]){ 1, 1, 0 }, 3, 2,
                        "Secure re-reads: 1 track did not converge (track 2)",
                        "secure-rereads/stopped with one named");
    secure_rereads_case((int[]){ N, N, N }, all, 3, 0, NULL,
                        "secure-rereads/no -Z");
    /* --reread-until-accuraterip (our round 39 lap 1 S7, Platterpus's lap 2
     * S5, our lap 3 S2): a matched track makes the third form when none
     * failed; a failed one keeps the named form, which names only the
     * limit tracks; a matched track with one that stopped prints nothing. */
    secure_rereads_case((int[]){ C, M, C }, all, 3, 2,
                        "Secure re-reads: every track converged or matched AccurateRip",
                        "secure-rereads/one matched");
    secure_rereads_case((int[]){ M, M, M }, all, 3, 2,
                        "Secure re-reads: every track converged or matched AccurateRip",
                        "secure-rereads/all matched");
    secure_rereads_case((int[]){ C, M, L }, all, 3, 2,
                        "Secure re-reads: 1 track did not converge (track 3)",
                        "secure-rereads/matched beside a failed one");
    secure_rereads_case((int[]){ C, M, N }, (int[]){ 1, 1, 0 }, 3, 2, NULL,
                        "secure-rereads/matched beside one that stopped");
}

static void test_disc_tally_counts_tracks_asked(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 3);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 8, .checksum = 0x11111111 };
    for (int i = 0; i < 3; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        t->ar_db_status = CYANRIP_ACCUDB_FOUND;
        t->ar_db_entries = ar_entries;
        t->ar_db_nb_entries = 1;
        t->ar_db_max_confidence = 8;
        t->audio_ripped = (i == 1);
    }
    ctx->tracks[1].acurip_checksum_v1 = 0x11111111;
    ctx->settings.rip_indices_count = 1;
    ctx->settings.rip_indices[0] = 2;

    cyanrip_log_finish_report(ctx);
    expect_line(drain(ctx), "Tracks ripped accurately: 1/1", "disc-tally/-l 2");

    /* The same disc under -f, which reads no track to rip it */
    ctx->settings.rip_indices_count = -1;
    ctx->not_a_rip = CRIP_OFFSET_SEARCH_ONLY;
    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    if (strstr(out, "Tracks ripped accurately:") ||
        strstr(out, "Tracks matched on one frame only:"))
        FAIL("disc-tally/-f: an offset search printed an AccurateRip tally");
    expect_line(out, "Rip completed:  no (offset search only, 0 of 3 tracks)",
                "disc-tally/-f footer");
    free_ctx(ctx);
}

/* The footer's one-frame tally counts exactly the per-track `AccurateRip 450:`
 * lines that say `matches AccurateRip`. The per-track block is printed only when
 * both whole-track lookups MISSED (< 0); the tally tested "neither > 0", and
 * the two part on a confidence of exactly 0, which only a malformed response
 * carries. Here v1 matches such an entry, so no 450 line is printed, while
 * another entry carries this track's frame checksum at a confidence over the
 * threshold: the footer counted a match the track's lines never showed.
 * Round 30. */
static void test_disc_tally_matches_the_per_track_450_gate(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 1);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 0, .checksum = 0x11111111,
                                       .checksum_450 = 0x0 };
    ar_entries[1] = (CRIPAccuDBEntry){ .confidence = 8, .checksum = 0x22222222,
                                       .checksum_450 = 0x44444444 };
    cyanrip_track *t = &ctx->tracks[0];
    t->ar_db_status = CYANRIP_ACCUDB_FOUND;
    t->ar_db_entries = ar_entries;
    t->ar_db_nb_entries = 2;
    t->ar_db_max_confidence = 8;              /* threshold 3*(8+1)/4 = 6 */
    t->acurip_checksum_v1 = 0x11111111;       /* the confidence-0 entry */
    t->acurip_checksum_v2 = 0xFEEDFACE;       /* no entry, so -1 */
    t->acurip_checksum_v1_450 = 0x44444444;   /* entry 1's, at 8 > 6 */

    /* Without it the block prints no AccurateRip line of any kind, which is
     * all this looked for until `.43`: the absence of one it could not have. */
    t->computed_crcs = 1;

    cyanrip_log_track_end(ctx, t);
    const char *track = drain(ctx);
    if (!strstr(track, "    AccurateRip 450: 44444444 (not looked up: AccurateRip lists the whole track at confidence 0)\n"))
        FAIL("disc-tally/450-gate: the per-track 450 checksum was looked up, so "
             "this input no longer separates the two gates");

    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    expect_line(out, "Tracks ripped accurately: 0/1", "disc-tally/450-gate");
    if (strstr(out, "Tracks matched on one frame only") ||
        strstr(out, "Tracks ripped partially accurately"))
        FAIL("disc-tally/450-gate: the footer counted a one-frame match that "
             "the track's own lines never printed");
    free_ctx(ctx);
}

/* cyanrip_log.c:825 [&& to ||] -- a zero 450 checksum must not be counted as a
 * partial match, for the same reason it carries no confidence figure on the
 * per-track line: zero compares equal to every other zero in the database. */
static void test_disc_tally_ignores_a_zero_450_checksum(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 2);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 90, .checksum = 0x11111111,
                                       .checksum_450 = 0x0 };
    for (int i = 0; i < 2; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        t->ar_db_status = CYANRIP_ACCUDB_FOUND;
        t->ar_db_entries = ar_entries;
        t->ar_db_nb_entries = 1;
        t->ar_db_max_confidence = 90;
        t->acurip_checksum_v1 = 0xDEADBEEF;
        t->acurip_checksum_v2 = 0xFEEDFACE;
        t->acurip_checksum_v1_450 = 0x0;     /* matches at 90, meaninglessly */
    }

    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);

    expect_line(out, "Tracks ripped accurately: 0/2", "disc-tally/zero-450");
    if (strstr(out, "Tracks matched on one frame only") ||
        strstr(out, "Tracks ripped partially accurately"))
        FAIL("disc-tally/zero-450: a zero 450 checksum was counted as a "
             "partial match -- it compares equal to every other zero");
    free_ctx(ctx);
}

/* cyanrip_log.c:821 [== to !=] -- a track that is not itself in the database
 * is not counted, even on a disc that is. */
static void test_disc_tally_skips_tracks_not_in_the_database(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 2);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 4, .checksum = 0x11111111,
                                       .checksum_450 = 0x44444444 };
    ctx->tracks[0].ar_db_status = CYANRIP_ACCUDB_FOUND;
    ctx->tracks[0].ar_db_entries = ar_entries;
    ctx->tracks[0].ar_db_nb_entries = 1;
    ctx->tracks[0].ar_db_max_confidence = 4;
    ctx->tracks[0].acurip_checksum_v1 = 0x11111111;
    /* Track 2 stays CYANRIP_ACCUDB_DISABLED with the same checksum, which
     * would count if the status were not checked. */
    ctx->tracks[1].acurip_checksum_v1 = 0x11111111;

    cyanrip_log_finish_report(ctx);
    expect_line(drain(ctx), "Tracks ripped accurately: 1/2", "disc-tally/skip");
    free_ctx(ctx);
}

/* A disc that is not in the database gets no tally at all -- not a tally of
 * zero, which would read as "checked, and nothing matched". */
static void test_disc_absent_reports_no_tally(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 2);
    ctx->ar_db_status = CYANRIP_ACCUDB_NOT_FOUND;

    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    if (strstr(out, "Tracks ripped"))
        FAIL("disc-tally/absent: a tally was printed for a disc that is not in "
             "the database, which reads as 0 of N verified rather than as no "
             "comparison having been possible");
    free_ctx(ctx);
}

/* cyanrip_log.c:819 [< to <=] -- the tally counts exactly the disc's tracks.
 *
 * ctx->tracks is a fixed 198-entry array, so one past nb_tracks is a live slot
 * rather than a fault, and on a real rip it holds whatever the previous disc
 * or the zero-fill left. Planting a would-count track there is the only way to
 * tell a correct bound from an off-by-one: with a zeroed slot the two agree. */
static void test_disc_tally_stops_at_the_track_count(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 2);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 5, .checksum = 0x11111111,
                                       .checksum_450 = 0x44444444 };
    /* Three tracks are prepared and only two are declared. */
    base_track(&ctx->tracks[2]);
    ctx->tracks[2].audio_ripped = 1;
    for (int i = 0; i < 3; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        t->ar_db_status = CYANRIP_ACCUDB_FOUND;
        t->ar_db_entries = ar_entries;
        t->ar_db_nb_entries = 1;
        t->ar_db_max_confidence = 5;
        t->acurip_checksum_v1 = 0x11111111;    /* all three would count */
    }

    cyanrip_log_finish_report(ctx);
    expect_line(drain(ctx), "Tracks ripped accurately: 2/2",
                "disc-tally/track-count");
    free_ctx(ctx);
}

/* cyanrip_log.c:822 and :823 [> to >=] -- a confidence of ZERO is not a
 * verification.
 *
 * crip_find_ar() returns the database's confidence, and zero means the disc is
 * listed but nobody's rip agreed. `> 0` is what separates that from a real
 * match; `>= 0` would also swallow it, and would additionally count every
 * track on a disc that is not in the database at all. Both comparisons are in
 * one expression and a single-operator mutation flips one, so both versions
 * are given the zero-confidence entry. */
static void test_disc_tally_zero_confidence_is_not_a_verification(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 2);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 0, .checksum = 0x11111111,
                                       .checksum_450 = 0x44444444 };
    for (int i = 0; i < 2; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        t->ar_db_status = CYANRIP_ACCUDB_FOUND;
        t->ar_db_entries = ar_entries;
        t->ar_db_nb_entries = 1;
        t->ar_db_max_confidence = 0;
        t->acurip_checksum_v1 = 0x11111111;   /* both match, at confidence 0 */
        t->acurip_checksum_v2 = 0x11111111;
    }

    cyanrip_log_finish_report(ctx);
    expect_line(drain(ctx), "Tracks ripped accurately: 0/2",
                "disc-tally/zero-confidence");
    free_ctx(ctx);
}

/* cyanrip_log.c:825 [> to >=] -- the disc tally's copy of the 3/4 threshold,
 * which is a third writing of the same rule and needs its own boundary. */
static void test_disc_tally_450_threshold_boundary(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 1);
    /* max confidence 7 -> threshold 6, and the entry sits exactly on it. */
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 6, .checksum = 0x11111111,
                                       .checksum_450 = 0x44444444 };
    cyanrip_track *t = &ctx->tracks[0];
    t->ar_db_status = CYANRIP_ACCUDB_FOUND;
    t->ar_db_entries = ar_entries;
    t->ar_db_nb_entries = 1;
    t->ar_db_max_confidence = 7;
    t->acurip_checksum_v1 = 0xDEADBEEF;
    t->acurip_checksum_v2 = 0xFEEDFACE;
    t->acurip_checksum_v1_450 = 0x44444444;

    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    expect_line(out, "Tracks ripped accurately: 0/1", "disc-tally/450-boundary");
    if (strstr(out, "Tracks matched on one frame only") ||
        strstr(out, "Tracks ripped partially accurately"))
        FAIL("disc-tally/450-boundary: a 450 match sitting exactly ON the 3/4 "
             "threshold was counted as partially accurate; the rule is above "
             "it, and it is written out three separate times");
    free_ctx(ctx);
}

/* An interrupted track is not in the tally at all, and the partial line is
 * the one that proved it.
 *
 * Round 26's real test: a SIGTERM mid-way through track 1 left the log
 * printing `Tracks ripped partially accurately: 1/14` above `0 of 14 tracks`,
 * with no track block to hold a matching `AccurateRip 450` line. The read had
 * passed sector 450, so that one-sector checksum was complete and matched; v1
 * and v2 over a partial read could not. Both arms are given a would-count
 * checksum here, so the gate is tested on the exact line as well as on the
 * partial one. */
static void test_disc_tally_skips_an_interrupted_track(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 3);
    ar_entries[0] = (CRIPAccuDBEntry){ .confidence = 8, .checksum = 0x11111111,
                                       .checksum_450 = 0x44444444 };
    for (int i = 0; i < 3; i++) {
        cyanrip_track *t = &ctx->tracks[i];
        t->ar_db_status = CYANRIP_ACCUDB_FOUND;
        t->ar_db_entries = ar_entries;
        t->ar_db_nb_entries = 1;
        t->ar_db_max_confidence = 8;      /* threshold 6, so 8 counts */
    }
    /* Track 1 finished and matched exactly: the control. */
    ctx->tracks[0].acurip_checksum_v1 = 0x11111111;
    /* Track 2 was interrupted with only its 450 sector matching -- the rig's
     * case. */
    ctx->tracks[1].audio_ripped = 0;
    ctx->tracks[1].acurip_checksum_v1 = 0xDEADBEEF;
    ctx->tracks[1].acurip_checksum_v1_450 = 0x44444444;
    /* Track 3 was interrupted with a v1 match, which a partial read cannot
     * really produce; it is here so the exact arm is gated too. */
    ctx->tracks[2].audio_ripped = 0;
    ctx->tracks[2].acurip_checksum_v1 = 0x11111111;

    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    expect_line(out, "Tracks ripped accurately: 1/3", "disc-tally/interrupted");
    if (strstr(out, "Tracks matched on one frame only") ||
        strstr(out, "Tracks ripped partially accurately"))
        FAIL("disc-tally/interrupted: a track whose read did not finish was "
             "counted as partially accurate -- it has no track block, and the "
             "footer says it was not ripped");
    free_ctx(ctx);
}

/* =====================================================================
 * `Encoder errors:` and `Partial files:` with an encoder failure.
 *
 * No disc image makes an encoder fail, so the arms that print a failed
 * count were reached by no scenario: the round-28 mutation sweep left
 * cyanrip_log.c:323, :325 and :337 [== to !=] alive, each the singular or
 * plural of a count in one of those arms. Each count is taken at 1 and at 2,
 * so both directions of every one of them are asserted, and the expected
 * text is written out in full rather than matched with a pattern that would
 * accept either spelling.
 * ===================================================================== */

static void set_encoded(cyanrip_track *t, int read_done, int nb_failures)
{
    t->had_encoder = 1;
    t->audio_ripped = read_done;
    t->encode_failures = nb_failures;
}

static void test_encoder_failure_counts_say_one_and_many(void)
{
    /* One of each: track 1 whole and failed, track 2 whole and clean, track 3
     * partial and failed, track 4 never given an encoder. From `.36` the
     * partial track's failure is counted too (US-41), and named as the one
     * whose read did not complete; this mix is a wording no lap has written
     * out. */
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 4);
    set_encoded(&ctx->tracks[0], 1, 1);
    set_encoded(&ctx->tracks[1], 1, 0);
    set_encoded(&ctx->tracks[2], 0, 1);

    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    expect_line(out, "Encoder errors: 2 tracks failed (1, 3), read not completed "
                     "for track 3; 2 tracks encoded",
                "encoder-summary/one-failed");
    expect_line(out, "Partial files:  1 track (3), read not completed; "
                     "encoder failures: 1", "encoder-summary/one-partial");
    free_ctx(ctx);

    /* Two of each, and a single whole track: tracks 1 and 2 partial and
     * failed, track 3 whole and failed. */
    ctx = new_ctx();
    setup_disc(ctx, 3);
    set_encoded(&ctx->tracks[0], 0, 1);
    set_encoded(&ctx->tracks[1], 0, 2);
    set_encoded(&ctx->tracks[2], 1, 1);

    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Encoder errors: 3 tracks failed (1, 2, 3), read not "
                     "completed for tracks 1, 2; 1 track encoded",
                "encoder-summary/one-whole");
    expect_line(out, "Partial files:  2 tracks (1, 2), read not completed; "
                     "encoder failures: 2", "encoder-summary/two-partial");
    free_ctx(ctx);

    /* US-41's case, our round 43 lap 1 S9 word for word: under -K one write
     * failed track 1 mid-read, and no track was read whole. */
    ctx = new_ctx();
    setup_disc(ctx, 2);
    set_encoded(&ctx->tracks[0], 0, 1);

    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Encoder errors: 1 track failed (1), read not completed; "
                     "no whole track was encoded", "encoder-summary/us-41");
    expect_line(out, "Partial files:  1 track (1), read not completed; "
                     "encoder failures: 1", "encoder-summary/us-41-partial");
    free_ctx(ctx);

    /* The same failure after a whole track: S9's clause, then the whole
     * tracks as the population, as every other arm counts them. */
    ctx = new_ctx();
    setup_disc(ctx, 2);
    set_encoded(&ctx->tracks[0], 1, 0);
    set_encoded(&ctx->tracks[1], 0, 1);

    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Encoder errors: 1 track failed (2), read not completed; "
                     "1 track encoded", "encoder-summary/partial-after-whole");
    free_ctx(ctx);

    /* Two partial failures, and none whole */
    ctx = new_ctx();
    setup_disc(ctx, 2);
    set_encoded(&ctx->tracks[0], 0, 1);
    set_encoded(&ctx->tracks[1], 0, 1);

    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Encoder errors: 2 tracks failed (1, 2), read not completed; "
                     "no whole track was encoded", "encoder-summary/two-partial-only");
    free_ctx(ctx);

    /* Two failed out of two whole. */
    ctx = new_ctx();
    setup_disc(ctx, 2);
    set_encoded(&ctx->tracks[0], 1, 1);
    set_encoded(&ctx->tracks[1], 1, 3);

    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Encoder errors: 2 tracks failed (1, 2); 2 tracks encoded",
                "encoder-summary/two-failed");
    if (strstr(out, "Partial files:"))
        FAIL("encoder-summary/two-failed: a Partial files: line was written "
             "for a rip whose every encoded track was read whole");
    free_ctx(ctx);
}

/* =====================================================================
 * `Ripping errors:` and the parts of its count.
 *
 * Our round 43 lap 1 S7, which Platterpus's round 42 lap 2 S7 and S8
 * accepted: the count, then each part that is not zero, in one order,
 * plural, and singular at 1. Every expected line is written out from S7's
 * list, not built from the table the writer uses, so a name, a plural or a
 * place that drifts from the lap fails here. The last, `final tag writes
 * failed`, is `.42`'s (our round 48 lap 9). No disc image reaches most of
 * the fourteen causes, so the counts are set as the counting leaves them:
 * total_error_count the sum of error_parts, the skips apart.
 * ===================================================================== */

static void set_parts(cyanrip_ctx *ctx, int n, uint64_t skips)
{
    ctx->total_error_count = 0;
    for (int i = 0; i < CRIP_ERR_NB; i++) {
        ctx->error_parts[i] = n;
        ctx->total_error_count += n;
    }
    ctx->paranoia_skips = skips;
}

static void test_ripping_errors_names_every_part(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 1);

    /* Nothing counted: the count alone */
    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    expect_line(out, "Ripping errors: 0", "ripping-errors/zero");

    /* Every part at 1: each singular, in S7's order */
    set_parts(ctx, 1, 1);
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Ripping errors: 14 (1 frame read with errors, "
                     "1 sector failing EDC, 1 paranoia skip, 1 track not finished, "
                     "1 disc lookup failed, 1 disc ID not computed, "
                     "1 argument refused, 1 allocation failed, "
                     "1 cover art load failed, 1 cover art write failed, "
                     "1 decoder setup failed, 1 encoder setup failed, "
                     "1 encoder failed, 1 final tag write failed)",
                "ripping-errors/every-singular");

    /* Every part at 2: each plural */
    set_parts(ctx, 2, 2);
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Ripping errors: 28 (2 frame reads with errors, "
                     "2 sectors failing EDC, 2 paranoia skips, 2 tracks not finished, "
                     "2 disc lookups failed, 2 disc IDs not computed, "
                     "2 arguments refused, 2 allocations failed, "
                     "2 cover art loads failed, 2 cover art writes failed, "
                     "2 decoder setups failed, 2 encoder setups failed, "
                     "2 encoders failed, 2 final tag writes failed)",
                "ripping-errors/every-plural");

    /* S7's own examples, word for word */
    set_parts(ctx, 0, 2586);
    ctx->error_parts[CRIP_ERR_FRAME_READ] = 28;
    ctx->total_error_count = 28;
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Ripping errors: 2614 (28 frame reads with errors, "
                     "2586 paranoia skips)", "ripping-errors/s7-example-1");
    /* `.35`'s skip suffix is gone, not printed beside the parts */
    if (strstr(out, "(including"))
        FAIL("ripping-errors: `(including N paranoia skips)` is still written");

    set_parts(ctx, 0, 0);
    ctx->error_parts[CRIP_ERR_FRAME_READ] = 1;
    ctx->total_error_count = 1;
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Ripping errors: 1 (1 frame read with errors)",
                "ripping-errors/s7-example-2");

    set_parts(ctx, 0, 0);
    ctx->error_parts[CRIP_ERR_ENCODER] = 1;
    ctx->total_error_count = 1;
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Ripping errors: 1 (1 encoder failed)",
                "ripping-errors/s7-example-3");

    /* A part between two others keeps its place: `disc lookups failed`
     * after `tracks not finished` and before `disc IDs not computed`, the
     * place S8 keeps for a source not yet fed */
    set_parts(ctx, 0, 0);
    ctx->error_parts[CRIP_ERR_TRACK_UNFINISHED] = 1;
    ctx->error_parts[CRIP_ERR_DISC_LOOKUP] = 3;
    ctx->error_parts[CRIP_ERR_DISC_ID] = 1;
    ctx->total_error_count = 5;
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Ripping errors: 5 (1 track not finished, 3 disc lookups "
                     "failed, 1 disc ID not computed)", "ripping-errors/s8-place");

    free_ctx(ctx);
}

/* `Final tags:` (US-102; our round 48 lap 9): a count of every file of every
 * track, only where tags wait for the end, and only when a file was written */
static void test_final_tags(void)
{
    cyanrip_ctx *ctx = new_ctx();
    setup_disc(ctx, 3);
    for (int i = 0; i < 3; i++) {
        ctx->tracks[i].files_written = 2;
        ctx->tracks[i].files_final = i ? 2 : 1;
    }

    ctx->separate_writeout = 0;
    cyanrip_log_finish_report(ctx);
    const char *out = drain(ctx);
    if (strstr(out, "Final tags:"))
        FAIL("final-tags/none-wait: a line, and no tag waits for the end");

    ctx->separate_writeout = 1;
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Final tags:     given to 5 of 6 files", "final-tags/plural");

    for (int i = 0; i < 3; i++)
        ctx->tracks[i].files_written = ctx->tracks[i].files_final = 0;
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    if (strstr(out, "Final tags:"))
        FAIL("final-tags/no-file: a line, and no file was written");

    ctx->tracks[1].files_written = 1;
    cyanrip_log_finish_report(ctx);
    out = drain(ctx);
    expect_line(out, "Final tags:     given to 0 of 1 file", "final-tags/singular");

    ctx->separate_writeout = 0;
    free_ctx(ctx);
}

/* =====================================================================
 * Embedded cover art: which art is described, and whether any is.
 *
 * NOT covered, and deliberately: cyanrip_log.c:626 `art->pkt && art->params`
 * is an EQUIVALENT mutant, not a gap. demux_image() sets params and then
 * `if (info_only) goto end;` before allocating pkt, and both callers in
 * cyanrip_main.c pass ctx->settings.print_info_only -- so a NULL pkt happens
 * only in -I, which takes the branch that uses neither pkt nor the codec name,
 * and params is never NULL while pkt is set. Mutating && to || therefore
 * changes no output in any reachable state. Established by reading the call
 * sites, because a mutant that cannot be killed and a mutant that is equivalent
 * look identical from the sweep.
 * ===================================================================== */

static AVCodecParameters *art_params(int w, int h)
{
    AVCodecParameters *p = avcodec_parameters_alloc();
    p->codec_id = AV_CODEC_ID_MJPEG;
    p->width = w;
    p->height = h;
    return p;
}

/* cyanrip_log.c:620 and :623 -- the disc-wide art a track inherits is the one
 * titled "Front", and the index expression falls back to entry 0 only when no
 * Front exists. `i == nb_cover_arts` is the not-found sentinel, so mutating it
 * inverts the fallback: every disc with a Front would get the wrong picture
 * described, and every disc without one would read past the array. */
static void test_embedded_cover_art_picks_front(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);

    ctx->nb_cover_arts = 2;
    av_dict_set(&ctx->cover_arts[0].meta, "title", "Back", 0);
    ctx->cover_arts[0].params = art_params(100, 100);
    ctx->cover_arts[0].pkt = av_packet_alloc();
    av_dict_set(&ctx->cover_arts[1].meta, "title", "Front", 0);
    ctx->cover_arts[1].params = art_params(600, 600);
    ctx->cover_arts[1].pkt = av_packet_alloc();

    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);

    expect_line(out, "  Embedded cover art:", "cover-art/heading");
    expect_line(out, "    Front: 600x600 Motion JPEG", "cover-art/front");
    expect_no_line(out, "    Back: 100x100 Motion JPEG", "cover-art/front");

    /* With no Front at all, entry 0 is the documented fallback. */
    av_dict_set(&ctx->cover_arts[1].meta, "title", "Media", 0);
    cyanrip_log_track_end(ctx, &t);
    out = drain(ctx);
    expect_line(out, "    Back: 100x100 Motion JPEG", "cover-art/fallback");

    for (int i = 0; i < 2; i++) {
        av_dict_free(&ctx->cover_arts[i].meta);
        avcodec_parameters_free(&ctx->cover_arts[i].params);
        av_packet_free(&ctx->cover_arts[i].pkt);
    }
    free_ctx(ctx);
}

/* `Embedded cover art:` says what the files hold (the review of 2026-11-03,
 * B6; our round 38 lap 1 S9, Platterpus's lap 2 S6, our lap 3 S14 and S15).
 * A PNG in a FLAC is held; in PCM, which holds no picture, the line says
 * none and where the disc's cover was saved, and says no file for a track's
 * own cover, which is not saved; with both outputs, the cover is listed and
 * the PCM file named as not holding it. */
static void test_embedded_cover_art_held(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    ctx->nb_cover_arts = 1;
    av_dict_set(&ctx->cover_arts[0].meta, "title", "Front", 0);
    ctx->cover_arts[0].params = art_params(8, 8);
    ctx->cover_arts[0].params->codec_id = AV_CODEC_ID_PNG;
    ctx->cover_arts[0].pkt = av_packet_alloc();

    ctx->settings.outputs[0] = CYANRIP_FORMAT_PCM;
    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "  Embedded cover art: none (the output cannot hold a PNG "
                            "picture; saved as pcm/Front.png)", "cover-art/pcm disc");

    ctx->settings.outputs[0] = CYANRIP_FORMAT_FLAC;
    ctx->settings.outputs[1] = CYANRIP_FORMAT_PCM;
    ctx->settings.outputs_num = 2;
    cyanrip_log_track_end(ctx, &t);
    const char *out = drain(ctx);
    expect_line(out, "    Front: 8x8 PNG (Portable Network Graphics) image", "cover-art/mixed");
    expect_line(out, "    not in the pcm file: the output cannot hold a PNG picture",
                "cover-art/mixed pcm");
    expect_no_line(out, "    not in the flac file: the output cannot hold a PNG picture",
                   "cover-art/mixed flac");

    /* A GIF in a FLAC: FFmpeg's FLAC muxer drops it */
    ctx->cover_arts[0].params->codec_id = AV_CODEC_ID_GIF;
    ctx->settings.outputs_num = 1;
    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "  Embedded cover art: none (the output cannot hold a GIF "
                            "picture; saved as flac/Front.png)", "cover-art/gif in flac");

    /* A track's own cover is not saved, so no file is named */
    ctx->settings.outputs[0] = CYANRIP_FORMAT_PCM;
    t.art.source_url = (char *)"cover.png";
    av_dict_set(&t.art.meta, "title", "Front", 0);
    t.art.params = art_params(8, 8);
    t.art.params->codec_id = AV_CODEC_ID_PNG;
    t.art.pkt = av_packet_alloc();
    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "  Embedded cover art: none (the output cannot hold a PNG picture)",
                "cover-art/track own");

    av_dict_free(&t.art.meta);
    avcodec_parameters_free(&t.art.params);
    av_packet_free(&t.art.pkt);
    av_dict_free(&ctx->cover_arts[0].meta);
    avcodec_parameters_free(&ctx->cover_arts[0].params);
    av_packet_free(&ctx->cover_arts[0].pkt);
    free_ctx(ctx);
}

/* cyanrip_log.c:615 [|| to &&] -- the block is written when the track has its
 * own art OR the disc has some, and not at all when embedding is off. */
static void test_embedded_cover_art_gating(void)
{
    cyanrip_ctx *ctx = new_ctx();
    cyanrip_track t;
    base_track(&t);
    t.art.source_url = (char *)"file:///cover.jpg";
    av_dict_set(&t.art.meta, "title", "Front", 0);
    t.art.params = art_params(300, 300);
    t.art.pkt = av_packet_alloc();

    /* A track's own art, with no disc-wide art at all. */
    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "    Front: 300x300 Motion JPEG", "cover-art/track-own");

    /* -I names the source instead of the decoded dimensions. */
    ctx->settings.print_info_only = 1;
    cyanrip_log_track_end(ctx, &t);
    expect_line(drain(ctx), "    Front: file:///cover.jpg", "cover-art/info-only");
    ctx->settings.print_info_only = 0;

    /* Embedding off: no block, whatever art exists. */
    ctx->settings.disable_coverart_embedding = 1;
    cyanrip_log_track_end(ctx, &t);
    if (strstr(drain(ctx), "Embedded cover art"))
        FAIL("cover-art/disabled: art was reported as embedded with embedding "
             "switched off");

    av_dict_free(&t.art.meta);
    avcodec_parameters_free(&t.art.params);
    av_packet_free(&t.art.pkt);
    free_ctx(ctx);
}

/* cyanrip_log.c:1152 [< to <=] -- the routing loop in cyanrip_vlog().
 *
 * A log line goes to the logfile of every REQUESTED output format and to no
 * other. One past the end is a read of a slot the run never asked for, and
 * with several -o formats that slot belongs to a different rip's file. The
 * assertion is on the second file staying EMPTY, which no existing test could
 * make: every scenario opens exactly the logs it asked for and never looks at
 * the ones it did not. */
static void test_log_reaches_only_requested_outputs(void)
{
    cyanrip_ctx *ctx = new_ctx();
    FILE *unrequested = tmpfile();
    ctx->logfile[1] = unrequested;        /* open, but outputs_num is 1 */

    cyanrip_log(ctx, 0, "a line\n");

    fflush(unrequested);
    fseek(unrequested, 0, SEEK_END);
    long n = ftell(unrequested);
    if (n != 0)
        FAIL("routing: %ld byte(s) reached the logfile of a format this run "
             "never requested", n);
    expect_line(drain(ctx), "a line", "routing/requested");

    fclose(unrequested);
    ctx->logfile[1] = NULL;
    free_ctx(ctx);
}

/* The value a library leaves for its caller to read: EDOM, the one
 * crip_read_audio_salvaging() reads, where the platform has it */
#ifdef EDOM
#define LIBRARY_ERRNO EDOM
#else
#define LIBRARY_ERRNO ENXIO
#endif

/* A library that logs and then reads errno must find its own value there:
 * libcdio may log during a failed read, and crip_read_audio_salvaging() tells
 * a missing disc by EDOM. Each checked write cleared errno and left it at
 * 0, so a missing disc would have been taken for a bad sector and filled with
 * zeros (the check of #68, item 1). Each path a library's message takes is
 * run as it is, and again with stdout's descriptor on /dev/full, so that the
 * write itself fails and sets errno. */
static void test_logging_keeps_errno(void)
{
    static const char *const path[] = {
        "cyanrip_log() to a log",
        "cyanrip_log() with no log, as libcdio's handler calls it",
        "av_log() through the capture",
    };
    cyanrip_ctx *ctx = new_ctx();

    for (int full = 0; full < 2; full++) {
        int kept_fd = -1;
        if (full) {
            int fd = open("/dev/full", O_WRONLY);
            if (fd < 0) {
                printf("UNPROBED: errno after a failed write to stdout: no /dev/full\n");
                break;
            }
            if (cyanrip_log_stdout_error())
                FAIL("errno: stdout had failed before this test, so a failure "
                     "here cannot be told from that one");
            fflush(stdout);
            kept_fd = dup(STDOUT_FILENO);
            dup2(fd, STDOUT_FILENO);
            close(fd);
        }

        int after[3];
        errno = LIBRARY_ERRNO;
        cyanrip_log(ctx, 0, "errno check\n");
        after[0] = errno;
        errno = LIBRARY_ERRNO;
        cyanrip_log(NULL, 0, "errno check\n");
        after[1] = errno;
        cyanrip_set_av_log_capture(ctx, 1, AV_LOG_INFO);
        errno = LIBRARY_ERRNO;
        av_log(NULL, AV_LOG_ERROR, "errno check\n");
        after[2] = errno;
        cyanrip_set_av_log_capture(ctx, 0, AV_LOG_QUIET);

        if (full) {
            fflush(stdout);
            clearerr(stdout);
            dup2(kept_fd, STDOUT_FILENO);
            close(kept_fd);
            if (!cyanrip_log_stdout_error())
                FAIL("errno: no write to stdout failed on /dev/full, so that "
                     "half proved nothing");
        }
        for (int i = 0; i < 3; i++)
            if (after[i] != LIBRARY_ERRNO)
                FAIL("errno: %s%s left it at %i (%s), not the caller's %i",
                     path[i], full ? " with stdout failing" : "", after[i],
                     strerror(after[i]), LIBRARY_ERRNO);
    }

    drain(ctx);
    free_ctx(ctx);
}

int main(void)
{
    test_accurip_disabled_says_disabled();
    test_accurip_disc_absent_says_not_found();
    test_accurip_exact_match_reports_confidence();
    test_accurip_v2_match_reports_confidence();
    test_zero_confidence_entry_is_spelled_asymmetrically();
    test_accurip_other_matched_at_confidence_one();
    test_accurip_450_zero_checksum_at_the_threshold();
    test_accurip_450_gate_needs_both_compared_and_failed();
    test_scope_line_marks_a_re_read();
    test_accurip_both_fail_reaches_the_450_block();
    test_accurip_450_partial_needs_three_quarters();
    test_accurip_450_never_compares_the_whole_track_checksum();
    test_accurip_450_zero_checksum_claims_nothing();

    test_pregap_reasons_are_distinct();
    test_pregap_two_searches();
    test_pregap_search_line();
    test_pregap_undecided();
    test_pregap_rawpw();
    test_pregap_rawpw_stretch();
    test_c2_from_the_feature();
    test_filled_in();
#ifndef _WIN32
    test_owed_text();
    test_owed_pipe();
#endif
    test_pregap_searches();
    test_cue_undecided_pregap();
    test_merged_pregap_counts_to_index_01();
    test_track_one_counts_from_disc_start();

    test_preemphasis_states();
    test_pregap_peak_line();
    test_disc_isrc_states();
    test_isrc_iso3901();
    test_beyond_disc_states();
    test_secure_reread_verdicts();
    test_eac_crc_repeat_suffix();
    test_timing_block_only_when_measured();

    test_end_lsn_suffixes_name_their_cause();
    test_padding_lines();
    test_data_track_reports_bytes_and_stops();

    test_disc_tally_counts_over_one_population();
    test_disc_tally_counts_audio_tracks_only();
    test_disc_tally_counts_tracks_asked();
    test_secure_rereads_line();
    test_disc_tally_ignores_a_zero_450_checksum();
    test_disc_tally_matches_the_per_track_450_gate();
    test_disc_tally_skips_tracks_not_in_the_database();
    test_disc_absent_reports_no_tally();
    test_disc_tally_stops_at_the_track_count();
    test_disc_tally_zero_confidence_is_not_a_verification();
    test_disc_tally_450_threshold_boundary();
    test_disc_tally_skips_an_interrupted_track();

    test_encoder_failure_counts_say_one_and_many();
    test_ripping_errors_names_every_part();
    test_final_tags();

    test_embedded_cover_art_picks_front();
    test_embedded_cover_art_gating();
    test_embedded_cover_art_held();
    test_log_reaches_only_requested_outputs();
    test_logging_keeps_errno();

    if (failures) {
        printf("%i check(s) failed\n", failures);
        return 1;
    }
    printf("log rendering: all checks passed\n");
    return 0;
}
