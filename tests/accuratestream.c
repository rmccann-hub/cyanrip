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

/* --MEASURE-ACCURATE-STREAM ON SYNTHETIC READS (drive_caps.h).
 *
 * The comparison, the layout, the reads and every wording of `Accurate
 * stream measured:`, on a disc made here of pseudo-random bytes and a drive
 * that is a function: one that returns each sector where it was asked for,
 * one that drifts by a schedule of shifts, one too fast to have sought, one
 * whose read fails and one a signal stops. No drive is in reach, and an
 * image returns every byte where it was asked for, so this is where a
 * shifted read is first seen at all. What a real drive returns is the rig's
 * to find. */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "drive_caps.h"

#define SECTOR CRIP_STREAM_SECTOR_BYTES

static int fails = 0;

static void check(int ok, const char *what)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

/* A disc of pseudo-random bytes, so no shift but the true one matches */
static uint8_t *noise(int sectors, uint32_t seed)
{
    uint8_t *d = malloc((size_t)sectors * SECTOR);
    for (size_t i = 0; d && i < (size_t)sectors * SECTOR; i++) {
        seed = seed * 1664525u + 1013904223u;
        d[i] = seed >> 24;
    }
    return d;
}

/* `sectors` sectors of `disc` from `lsn`, the audio `shift` samples later */
static void take(uint8_t *dst, const uint8_t *disc, int32_t lsn, int sectors, int shift)
{
    memcpy(dst, disc + (int64_t)lsn * SECTOR + 4 * (int64_t)shift, (size_t)sectors * SECTOR);
}

static const char *match_name(enum CripStreamMatch m)
{
    return m == CRIP_STREAM_MATCH_NONE ? "none" : m == CRIP_STREAM_MATCH_ONE ? "one" : "many";
}

static void expect_match(const char *what, enum CripStreamMatch got, int got_shift,
                         enum CripStreamMatch want, int want_shift)
{
    if (got != want || (want == CRIP_STREAM_MATCH_ONE && got_shift != want_shift)) {
        printf("FAIL: %s: matched %s at %i, want %s at %i\n", what, match_name(got),
               got_shift, match_name(want), want_shift);
        fails++;
    }
}

/* The comparison, then the check, in that order: as one call's arguments
 * the shift could be read before the comparison sets it */
static void expect_cmp(const char *what, const uint8_t *ref, int32_t ref_lsn,
                       const uint8_t *got, int32_t got_lsn, size_t min_overlap,
                       enum CripStreamMatch want, int want_shift)
{
    int s = 99;
    const enum CripStreamMatch m =
        crip_stream_compare(ref, ref_lsn, got, got_lsn, CRIP_STREAM_READ_SECTORS,
                            CRIP_STREAM_MAX_SHIFT, min_overlap, &s);
    expect_match(what, m, s, want, want_shift);
}

static void test_compare(void)
{
    const int n = CRIP_STREAM_READ_SECTORS;
    uint8_t *disc = noise(200, 1);
    uint8_t *ref = malloc((size_t)n * SECTOR), *got = malloc((size_t)n * SECTOR);

    take(ref, disc, 100, n, 0);

    /* Aligned, from the same start and from four sectors earlier: a partial
     * overlap, 21 sectors of the 25 */
    take(got, disc, 100, n, 0);
    expect_cmp("same start, aligned", ref, 100, got, 100, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_ONE, 0);
    take(got, disc, 96, n, 0);
    expect_cmp("four sectors earlier, aligned", ref, 100, got, 96, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_ONE, 0);

    /* Shifted, either way, by a sample, by part of a sector, at the edge */
    const int shifts[] = { 1, -1, 3, -12, 587, -588, CRIP_STREAM_MAX_SHIFT,
                           -CRIP_STREAM_MAX_SHIFT };
    for (size_t i = 0; i < sizeof(shifts) / sizeof(shifts[0]); i++) {
        char what[64];
        take(got, disc, 98, n, shifts[i]);
        snprintf(what, sizeof(what), "shifted %i samples", shifts[i]);
        expect_cmp(what, ref, 100, got, 98, CRIP_STREAM_MIN_OVERLAP,
                   CRIP_STREAM_MATCH_ONE, shifts[i]);
    }

    /* Past the range either way: no shift in it matches */
    take(got, disc, 98, n, CRIP_STREAM_MAX_SHIFT + 1);
    expect_cmp("one sample past the range", ref, 100, got, 98, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_NONE, 0);
    take(got, disc, 98, n, -CRIP_STREAM_MAX_SHIFT - 1);
    expect_cmp("one sample past the range, earlier", ref, 100, got, 98,
               CRIP_STREAM_MIN_OVERLAP, CRIP_STREAM_MATCH_NONE, 0);

    /* Partly right is not a match: one byte off, at either end of the overlap */
    take(got, disc, 100, n, 0);
    got[(size_t)n * SECTOR - 1] ^= 1;
    expect_cmp("last byte differs", ref, 100, got, 100, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_NONE, 0);
    take(got, disc, 96, n, 0);
    got[4 * SECTOR] ^= 0x80;  /* the overlap's first byte, the first read's byte 0 */
    expect_cmp("first overlapping byte differs", ref, 100, got, 96, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_NONE, 0);
    got[4 * SECTOR] ^= 0x80;
    got[4 * SECTOR - 1] ^= 0x80;  /* outside the overlap: no effect */
    expect_cmp("a byte outside the overlap differs", ref, 100, got, 96, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_ONE, 0);

    /* Silence, and a signal repeating every 100 samples, place nothing */
    memset(ref, 0, (size_t)n * SECTOR);
    memset(got, 0, (size_t)n * SECTOR);
    expect_cmp("digital silence", ref, 100, got, 98, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_MANY, 0);
    for (size_t i = 0; i < (size_t)n * SECTOR; i++)
        ref[i] = got[i] = (uint8_t)((i / 4) % 100 * 2 + (i & 3));
    expect_cmp("a 100-sample period", ref, 0, got, 0, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_MANY, 0);

    /* The minimum overlap: the true shift leaves 2 sectors in common, so it
     * counts only when the minimum allows 2 */
    take(ref, disc, 100, n, 0);
    take(got, disc, 77, n, 0);
    expect_cmp("an overlap under the minimum", ref, 100, got, 77, CRIP_STREAM_MIN_OVERLAP,
               CRIP_STREAM_MATCH_NONE, 0);
    expect_cmp("the same overlap, its minimum lowered", ref, 100, got, 77, 2 * SECTOR,
               CRIP_STREAM_MATCH_ONE, 0);

    free(disc);
    free(ref);
    free(got);
}

static void test_plan(void)
{
    CripStreamMeasure m;
    const int need = CRIP_STREAM_READS - 1 + CRIP_STREAM_READ_SECTORS + 1200;

    /* The longest audio track, the data track longer still passed over */
    const CripStreamTrack disc[] = {
        { 0, 1999, 1 }, { 2000, 7999, 1 }, { 8000, 9999, 1 }, { 21400, 99999, 0 },
    };
    memset(&m, 0, sizeof(m));
    check(crip_stream_plan(&m, disc, 4, 1200), "plan: a disc with room");
    check(m.need_sectors == need, "plan: the sectors needed");
    check(m.flush_sectors == 1200, "plan: the sectors read past the span");
    check(m.span_lsn - (CRIP_STREAM_READS - 1) >= 2000 &&
          m.flush_lsn + 1200 - 1 <= 7999, "plan: the reads inside the longest audio track");
    check(m.flush_lsn == m.span_lsn + CRIP_STREAM_READ_SECTORS,
          "plan: the sectors read past the span start where the first read ends");
    check(m.span_lsn == 2000 + (6000 - need) / 2 + CRIP_STREAM_READS - 1, "plan: centred");

    /* Exactly long enough, and a sector short */
    const CripStreamTrack exact[] = { { 500, 500 + need - 1, 1 } };
    memset(&m, 0, sizeof(m));
    check(crip_stream_plan(&m, exact, 1, 1200) &&
          m.span_lsn == 500 + CRIP_STREAM_READS - 1 &&
          m.flush_lsn + 1200 - 1 == 500 + need - 1, "plan: a track exactly long enough");
    const CripStreamTrack short_by_one[] = { { 500, 500 + need - 2, 1 }, { 0, 99999, 0 } };
    memset(&m, 0, sizeof(m));
    check(!crip_stream_plan(&m, short_by_one, 2, 1200) &&
          m.state == CRIP_STREAM_MEASURE_NO_ROOM && m.need_sectors == need,
          "plan: a sector short, and the data track not used");
    memset(&m, 0, sizeof(m));
    check(!crip_stream_plan(&m, NULL, 0, 1200) && m.state == CRIP_STREAM_MEASURE_NO_ROOM,
          "plan: no tracks");
}

/* A drive: the disc, a shift for each read of the span in order, a time for
 * each, and a read to fail or a call at which a signal arrives. Each call is
 * kept, so the order of the reads can be checked. */
#define MAX_CALLS 512
typedef struct Drive {
    const uint8_t *disc;
    int32_t span_lsn;
    const int *shifts;      /* one per read of the span, NULL for none */
    int64_t span_us;        /* each read of the span takes this long */
    int32_t fail_lsn;       /* -1 for none */
    int stop_at;            /* the call a signal arrives before, -1 for none */
    int nb_span;
    int nb_calls;
    int32_t call_lsn[MAX_CALLS];
    int call_sectors[MAX_CALLS];
    int call_timed[MAX_CALLS];
} Drive;

static int drive_read(void *opaque, uint8_t *buf, int32_t lsn, int sectors, int64_t *us)
{
    Drive *d = opaque;
    if (d->nb_calls == d->stop_at)
        return CRIP_STREAM_READ_STOP;
    if (d->nb_calls < MAX_CALLS) {
        d->call_lsn[d->nb_calls] = lsn;
        d->call_sectors[d->nb_calls] = sectors;
        d->call_timed[d->nb_calls] = !!us;
    }
    d->nb_calls++;
    if (lsn == d->fail_lsn)
        return -1;  /* DRIVER_OP_ERROR */
    int shift = 0;
    const int span = lsn <= d->span_lsn && lsn > d->span_lsn - CRIP_STREAM_READS;
    if (span && d->shifts)
        shift = d->shifts[d->nb_span];
    if (span)
        d->nb_span++;
    take(buf, d->disc, lsn, sectors, shift);
    if (us)
        *us = span ? d->span_us : 1;
    return 0;
}

/* The plan on a 3000-sector audio track, then the measurement */
static CripStreamMeasure run(Drive *d, const uint8_t *disc, const int *shifts,
                             int64_t span_us, int32_t fail_lsn, int stop_at)
{
    const CripStreamTrack t[] = { { 0, 2999, 1 } };
    CripStreamMeasure m;
    memset(&m, 0, sizeof(m));
    memset(d, 0, sizeof(*d));
    crip_stream_plan(&m, t, 1, 1200);
    *d = (Drive){ .disc = disc, .span_lsn = m.span_lsn, .shifts = shifts,
                  .span_us = span_us, .fail_lsn = fail_lsn, .stop_at = stop_at };
    crip_stream_measure(&m, drive_read, d);
    return m;
}

static void expect_text(const char *what, const CripStreamMeasure *m, const char *want)
{
    char buf[512];
    const char *got = crip_stream_measured_text(buf, sizeof(buf), m);
    if (strcmp(got, want)) {
        printf("FAIL: %s reads\n  \"%s\", want\n  \"%s\"\n", what, got, want);
        fails++;
    }
}

static void test_measure(void)
{
    uint8_t *disc = noise(3000 + 4, 7);
    Drive d;
    CripStreamMeasure m;
    char tail[192];

    /* The reads, in order: before each read of the span, the sectors past
     * it, forward, in commands of the read's size, untimed; then the read,
     * timed, each a sector earlier than the one before */
    m = run(&d, disc, NULL, 20000, -1, -1);
    const int per = (1200 + CRIP_STREAM_READ_SECTORS - 1) / CRIP_STREAM_READ_SECTORS + 1;
    check(d.nb_calls == CRIP_STREAM_READS * per, "measure: the number of reads");
    int order_ok = d.nb_calls <= MAX_CALLS;
    for (int c = 0; order_ok && c < d.nb_calls; c++) {
        const int k = c / per, i = c % per;
        if (i < per - 1)
            order_ok = d.call_lsn[c] == m.flush_lsn + i * CRIP_STREAM_READ_SECTORS &&
                       d.call_sectors[c] == CRIP_STREAM_READ_SECTORS && !d.call_timed[c] &&
                       d.call_lsn[c] >= m.span_lsn + CRIP_STREAM_READ_SECTORS;
        else
            order_ok = d.call_lsn[c] == m.span_lsn - k &&
                       d.call_sectors[c] == CRIP_STREAM_READ_SECTORS && d.call_timed[c];
    }
    check(order_ok, "measure: the sectors past the span before each read, then the read");
    check(m.state == CRIP_STREAM_MEASURE_DONE && m.compared == 4 && m.lined_up == 4 &&
          m.nb_shifted == 0 && m.no_match == 0 && m.ambiguous == 0 && m.cached == 0,
          "measure: a drive whose stream is accurate");
    check(m.read_us[0] == 20000 && m.read_us[4] == 20000, "measure: each read's time kept");
    snprintf(tail, sizeof(tail), " (5 reads of 25 sectors, starting 0 to 4 sectors before "
             "LSN %i, each after reading 1200 sectors from LSN %i)",
             (int)m.span_lsn, (int)m.flush_lsn);
    char want[512];
    snprintf(want, sizeof(want), "4 of 4 re-reads lined up byte for byte with the first read%s", tail);
    expect_text("an accurate drive", &m, want);

    /* A drive that drifts: two re-reads where the first was, one 3 samples
     * later, one 12 earlier; the first read itself where it was asked */
    const int drift[CRIP_STREAM_READS] = { 0, 0, 3, 0, -12 };
    m = run(&d, disc, drift, 20000, -1, -1);
    check(m.state == CRIP_STREAM_MEASURE_DONE && m.compared == 4 && m.lined_up == 2 &&
          m.nb_shifted == 2 && m.shift[0] == 3 && m.shift[1] == -12,
          "measure: a drive that drifts");
    snprintf(want, sizeof(want), "2 of 4 re-reads lined up byte for byte with the first "
             "read; 1 started 3 samples later, 1 started 12 samples earlier%s", tail);
    expect_text("a drifting drive", &m, want);

    /* The first read shifted: every other is measured against it */
    const int first_off[CRIP_STREAM_READS] = { 5, 0, 0, 0, 1 };
    m = run(&d, disc, first_off, 20000, -1, -1);
    snprintf(want, sizeof(want), "0 of 4 re-reads lined up byte for byte with the first "
             "read; 3 started 5 samples earlier, 1 started 4 samples earlier%s", tail);
    expect_text("a drive whose first read drifted", &m, want);

    /* One sample later; and past the search either way */
    const int far[CRIP_STREAM_READS] = { 0, 1, CRIP_STREAM_MAX_SHIFT + 1, 0,
                                         -CRIP_STREAM_MAX_SHIFT - 1 };
    m = run(&d, disc, far, 20000, -1, -1);
    snprintf(want, sizeof(want), "1 of 4 re-reads lined up byte for byte with the first "
             "read; 1 started 1 sample later; 2 matched it at no shift up to 1176 samples "
             "either way%s", tail);
    expect_text("a drive past the search", &m, want);

    /* Faster than a seek: from the cache, and not compared; then all */
    m = run(&d, disc, drift, CRIP_STREAM_CACHED_BELOW_US - 1, -1, -1);
    check(m.state == CRIP_STREAM_MEASURE_ALL_CACHED && m.cached == 4 && m.compared == 0,
          "measure: every re-read under 6 ms");
    snprintf(want, sizeof(want), "not measured: all 4 re-reads took under 6 ms, faster than "
             "a seek, so came from the drive's cache%s", tail);
    expect_text("every re-read cached", &m, want);
    m = run(&d, disc, drift, CRIP_STREAM_CACHED_BELOW_US, -1, -1);
    check(m.state == CRIP_STREAM_MEASURE_DONE && m.cached == 0 && m.compared == 4,
          "measure: a re-read of exactly 6 ms is compared");
    m = run(&d, disc, drift, -1, -1, -1);
    check(m.state == CRIP_STREAM_MEASURE_DONE && m.cached == 0 && m.compared == 4,
          "measure: a re-read not timed is compared");

    /* A read that fails: of the span, then of the sectors past it */
    m = run(&d, disc, NULL, 20000, -1, -1);
    const int32_t span = m.span_lsn, flush = m.flush_lsn;
    m = run(&d, disc, NULL, 20000, span - 2, -1);
    m.failed_rc_text = "driver I/O error";
    check(m.state == CRIP_STREAM_MEASURE_READ_FAILED && m.failed_lsn == span - 2 &&
          m.failed_sectors == 25 && m.failed_rc == -1, "measure: a read of the span fails");
    snprintf(want, sizeof(want), "not measured: libcdio returned \"driver I/O error\" "
             "reading 25 sectors at LSN %i", (int)(span - 2));
    expect_text("a failed read", &m, want);
    m = run(&d, disc, NULL, 20000, flush + 25, -1);
    check(m.state == CRIP_STREAM_MEASURE_READ_FAILED && m.failed_lsn == flush + 25 &&
          d.nb_calls == 2, "measure: a read past the span fails, and nothing follows it");

    /* A signal between reads */
    m = run(&d, disc, NULL, 20000, -1, per + 3);
    check(m.state == CRIP_STREAM_MEASURE_STOPPED && d.nb_calls == per + 3,
          "measure: a signal stops the reads");
    expect_text("a stopped measurement", &m, "not measured: the run was stopped by a signal");

    free(disc);
}

static void test_text(void)
{
    CripStreamMeasure m;
    char buf[512];

    memset(&m, 0, sizeof(m));
    expect_text("not asked", &m, "not measured: --measure-accurate-stream not given");
    m.state = CRIP_STREAM_MEASURE_IMAGE;
    expect_text("an image", &m, "not measured: a disc image has no drive to measure");
    m.state = CRIP_STREAM_MEASURE_NO_MEMORY;
    expect_text("no memory", &m, "not measured: out of memory");
    m.state = CRIP_STREAM_MEASURE_NO_ROOM;
    m.need_sectors = 1229;
    expect_text("no room", &m, "not measured: the reads need an audio track of 1229 "
                "sectors or more, and the disc has none");
    m.state = CRIP_STREAM_MEASURE_READ_FAILED;
    m.failed_lsn = 7;
    m.failed_sectors = 1;
    m.failed_rc_text = NULL;
    expect_text("a failed read with no text", &m,
                "not measured: libcdio returned \"an error\" reading 1 sector at LSN 7");

    /* Every clause at once, a shift seen twice, singulars */
    memset(&m, 0, sizeof(m));
    m.state = CRIP_STREAM_MEASURE_DONE;
    m.span_lsn = 1000;
    m.flush_lsn = 1025;
    m.flush_sectors = 1;
    m.compared = 3;
    m.nb_shifted = 2;
    m.shift[0] = -1;
    m.shift[1] = -1;
    m.ambiguous = 1;
    m.cached = 1;
    expect_text("every clause", &m, "0 of 3 re-reads lined up byte for byte with the first "
                "read; 2 started 1 sample earlier; 1 matched it at more than one shift, so "
                "cannot be placed; 1 more took under 6 ms, faster than a seek, so came from "
                "the drive's cache, and was not compared (5 reads of 25 sectors, starting 0 "
                "to 4 sectors before LSN 1000, each after reading 1 sector from LSN 1025)");
    m.compared = 1;
    m.lined_up = 1;
    m.nb_shifted = m.ambiguous = 0;
    m.cached = 3;
    m.flush_sectors = 1200;
    expect_text("plurals", &m, "1 of 1 re-read lined up byte for byte with the first read; "
                "3 more took under 6 ms, faster than a seek, so came from the drive's cache, "
                "and were not compared (5 reads of 25 sectors, starting 0 to 4 sectors before "
                "LSN 1000, each after reading 1200 sectors from LSN 1025)");

    /* Every line crip_stream_measure() can leave fits the 512 bytes the
     * header promises: each of the four re-reads lined up, shifted by the
     * widest shifts, matching nowhere or everywhere, or cached, with the
     * widest numbers. A short buffer is cut, not overrun. */
    const int widest[] = { CRIP_STREAM_MAX_SHIFT, -CRIP_STREAM_MAX_SHIFT,
                           CRIP_STREAM_MAX_SHIFT - 1, 1 - CRIP_STREAM_MAX_SHIFT };
    size_t longest = 0;
    int all_fit = 1;
    for (int mix = 0; mix < 5 * 5 * 5 * 5; mix++) {
        memset(&m, 0, sizeof(m));
        for (int k = 0, v = mix; k < CRIP_STREAM_READS - 1; k++, v /= 5) {
            switch (v % 5) {
            case 0: m.lined_up++; m.compared++; break;
            case 1: m.shift[m.nb_shifted] = widest[m.nb_shifted]; m.nb_shifted++;
                    m.compared++; break;
            case 2: m.no_match++; m.compared++; break;
            case 3: m.ambiguous++; m.compared++; break;
            case 4: m.cached++; break;
            }
        }
        m.state = m.compared ? CRIP_STREAM_MEASURE_DONE : CRIP_STREAM_MEASURE_ALL_CACHED;
        m.span_lsn = m.flush_lsn = -2147483647;
        m.flush_sectors = 2147483647;
        crip_stream_measured_text(buf, sizeof(buf), &m);
        all_fit &= strlen(buf) < sizeof(buf) - 1 && buf[strlen(buf) - 1] == ')';
        longest = strlen(buf) > longest ? strlen(buf) : longest;
    }
    check(all_fit && longest > 400, "text: the longest line fits in 512 bytes");
    char small[24];
    memset(small, 'x', sizeof(small));
    crip_stream_measured_text(small, 16, &m);
    check(strlen(small) == 15 && small[16] == 'x', "text: a short buffer is cut, not overrun");
}

int main(void)
{
    test_compare();
    test_plan();
    test_measure();
    test_text();
    if (fails)
        printf("%i check(s) failed\n", fails);
    else
        printf("accurate stream measured: the comparison, the layout, the reads and every wording pinned\n");
    return !!fails;
}
