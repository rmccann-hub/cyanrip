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

/* Q sub-channel decoding tests.
 *
 * These cover the one part of pregap detection a disc image can never reach:
 * images resolve pregaps straight from the TOC, so the sub-channel search,
 * its CRC validation, and the raw-binary drive workaround are dead code under
 * tests/rip_images.py no matter how many fixtures it rips. Everything below
 * runs on synthetic sectors, or on copies of sectors a drive read and the rig
 * filed, and needs neither a drive nor a disc.
 *
 * The functions under test are static, so this includes the translation unit
 * rather than linking it. Nothing here calls the I/O paths. */
#include "pregap.c"

#include <stddef.h>
#include <stdio.h>
#include <string.h>

static int failures;

#define CHECK(cond, ...)                                                      \
    do {                                                                      \
        if (!(cond)) {                                                        \
            failures++;                                                       \
            fprintf(stderr, "FAIL %s:%d: ", __func__, __LINE__);              \
            fprintf(stderr, __VA_ARGS__);                                     \
            fprintf(stderr, "\n");                                            \
        }                                                                     \
    } while (0)

/* A spec-compliant Mode-1 Q sub-channel sector: adr 1, track 12, index 1,
 * relative 12:34:56, absolute 13:45:67, every numeric field BCD-encoded. The
 * CRC was computed independently (CRC-16/GSM: poly 0x1021, init 0x0000,
 * xorout 0xFFFF, unreflected, over the first 10 bytes), not by this code, so
 * it pins the polynomial rather than merely agreeing with itself. */
static const uint8_t sector_bcd[12] = {
    0x01, 0x12, 0x01, 0x12, 0x34, 0x56, 0x00, 0x13, 0x45, 0x67, 0x10, 0xB9,
};

/* The same sector as firmware that ignores the BCD requirement returns it:
 * identical CRC bytes (the CRC lives on the disc and is not recomputed by the
 * drive), but the numeric fields carry raw binary. */
static const uint8_t sector_binary[12] = {
    0x01, 0x0C, 0x01, 0x0C, 0x22, 0x38, 0x00, 0x0D, 0x2D, 0x43, 0x10, 0xB9,
};

static void test_crc(void)
{
    CHECK(crc_subq(sector_bcd) == 0x10B9,
          "crc_subq(BCD sector) = 0x%04X, wanted 0x10B9", crc_subq(sector_bcd));

    /* The whole reason the workaround exists: the binary form does not check
     * out against the CRC the disc carries. */
    CHECK(crc_subq(sector_binary) != 0x10B9,
          "binary-form sector must not validate against the on-disc CRC");
}

static void test_bcd_conversion(void)
{
    CHECK(bcd_to_bin(0x00) == 0,  "bcd_to_bin(0x00) = %u", bcd_to_bin(0x00));
    CHECK(bcd_to_bin(0x12) == 12, "bcd_to_bin(0x12) = %u", bcd_to_bin(0x12));
    CHECK(bcd_to_bin(0x99) == 99, "bcd_to_bin(0x99) = %u", bcd_to_bin(0x99));

    /* MMC-3 4.1.3.2.1: values from 0xA0 up are illegal BCD and pass through
     * untouched rather than being converted. */
    CHECK(subq_bcd_to_bin(0x99) == 99,   "subq_bcd_to_bin(0x99) = %u", subq_bcd_to_bin(0x99));
    CHECK(subq_bcd_to_bin(0xA0) == 0xA0, "subq_bcd_to_bin(0xA0) = %u", subq_bcd_to_bin(0xA0));
    CHECK(subq_bcd_to_bin(0xFF) == 0xFF, "subq_bcd_to_bin(0xFF) = %u", subq_bcd_to_bin(0xFF));
}

static void test_verify_compliant_drive(void)
{
    uint8_t buf[12];
    int fixup = 0;

    memcpy(buf, sector_bcd, sizeof(buf));
    CHECK(verify_subq_crc(buf, &fixup) == 1, "spec-compliant sector rejected");
    CHECK(fixup == 0, "compliant sector wrongly flagged as needing the fixup");
    CHECK(!memcmp(buf, sector_bcd, sizeof(buf)),
          "compliant sector must not be rewritten");
}

static void test_verify_binary_drive(void)
{
    uint8_t buf[12];
    int fixup = 0;

    /* Without the workaround this sector is indistinguishable from corruption,
     * and detection can only ever report "unknown (CRC mismatches)". */
    memcpy(buf, sector_binary, sizeof(buf));
    CHECK(verify_subq_crc(buf, &fixup) == 1, "raw-binary sector not recovered");
    CHECK(fixup == 1, "raw-binary sector did not set the sticky fixup flag");

    /* Recovery must leave the buffer in the encoding decode_subq() expects. */
    CHECK(!memcmp(buf, sector_bcd, sizeof(buf)),
          "recovered sector was not re-encoded to BCD");

    subq_t subq;
    decode_subq(&subq, buf);
    CHECK(subq.adr == 1,           "adr = %u",          subq.adr);
    CHECK(subq.track_number == 12, "track_number = %u", subq.track_number);
    CHECK(subq.index_number == 1,  "index_number = %u", subq.index_number);
    CHECK(subq.min == 12,          "min = %u",          subq.min);
    CHECK(subq.sec == 34,          "sec = %u",          subq.sec);
    CHECK(subq.frame == 56,        "frame = %u",        subq.frame);
    CHECK(subq.amin == 13,         "amin = %u",         subq.amin);
    CHECK(subq.asec == 45,         "asec = %u",         subq.asec);
    CHECK(subq.aframe == 67,       "aframe = %u",       subq.aframe);

    /* Once detected the flag is sticky, so later sectors take the fixup path
     * directly instead of paying for the detection retry every time. */
    memcpy(buf, sector_binary, sizeof(buf));
    CHECK(verify_subq_crc(buf, &fixup) == 1,
          "sticky fixup did not validate a later binary sector");
    CHECK(!memcmp(buf, sector_bcd, sizeof(buf)),
          "sticky fixup did not re-encode a later binary sector");
}

static void test_verify_rejects(void)
{
    uint8_t buf[12];
    int fixup = 0;

    /* A drive that returns no Q sub-channel data at all leaves zeroes. That is
     * an absence of data, not a sector that happens to check out. Ten zero
     * bytes do not checksum to 0x0000, so this block fails the CRC with or
     * without the zero-CRC rule below; it is kept as the drive's case. */
    memset(buf, 0, sizeof(buf));
    CHECK(verify_subq_crc(buf, &fixup) == 0, "all-zero sector accepted");
    CHECK(fixup == 0, "all-zero sector set the fixup flag");

    /* THE ZERO-CRC RULE ITSELF: a stored CRC of 0x0000 is refused even where
     * the other ten bytes checksum to exactly that. Found here rather than
     * hard-coded, by varying two bytes until crc_subq() gives 0x0000; with the
     * rule removed such a block is accepted. The all-zero block above never
     * reached it (the review of 2026-11-16: it passed with the rule gone). */
    int found = 0;
    for (unsigned v = 0; v < 0x10000 && !found; v++) {
        memset(buf, 0, sizeof(buf));
        buf[0] = 0x01;
        buf[8] = v >> 8;
        buf[9] = v & 0xff;
        found = crc_subq(buf) == 0x0000;
    }
    CHECK(found, "no two bytes found that checksum ten bytes to 0x0000");
    if (found) {
        fixup = 0;
        CHECK(verify_subq_crc(buf, &fixup) == 0,
              "a block whose stored CRC 0x0000 matches its data was accepted");
    }

    /* Genuine corruption stays rejected -- the workaround must not turn a bad
     * sector into a good one. */
    memcpy(buf, sector_bcd, sizeof(buf));
    buf[4] ^= 0xFF;
    CHECK(verify_subq_crc(buf, &fixup) == 0, "corrupt sector accepted");
    CHECK(fixup == 0, "corrupt sector set the fixup flag");

    /* A wrong CRC with otherwise sane fields must also be rejected. */
    memcpy(buf, sector_bcd, sizeof(buf));
    buf[11] ^= 0x01;
    CHECK(verify_subq_crc(buf, &fixup) == 0, "sector with bad CRC accepted");
}

/* Round 8, 2026-08-13. Neither cdio_get_track_lsn() return value was checked
 * before the pregap search used them in arithmetic. CDIO_INVALID_LSN is a
 * sentinel, not a sector, and a pregap LSN computed from one is a number that
 * was never measured. Unreachable from any fixture -- it needs a live libcdio
 * handle whose track lookup fails -- so the decision is tested here instead. */
static void test_track_lsns_usable(void)
{
    CHECK(track_lsns_usable(0, 0) == 1, "two valid LSNs rejected");
    CHECK(track_lsns_usable(150, 32000) == 1, "two valid LSNs rejected");
    CHECK(track_lsns_usable(CDIO_INVALID_LSN, 32000) == 0,
          "invalid current-track LSN accepted");
    CHECK(track_lsns_usable(150, CDIO_INVALID_LSN) == 0,
          "invalid previous-track LSN accepted");
    CHECK(track_lsns_usable(CDIO_INVALID_LSN, CDIO_INVALID_LSN) == 0,
          "two invalid LSNs accepted");
}

/* A drive of the test's own making, for the search itself. The disc has the
 * track before the one searched, from prev_start, this track's pregap from
 * pregap, and its INDEX 01 at start, so the right answer is always pregap.
 * Frames more than 300 sectors before prev_start belong to the track before
 * that, and one sector's frame can be mode 3 (an ISRC), which names no
 * track. What varies is which sector's frame answers a request, the case the
 * search could not tell before 2026-10-21 (subchannel-pregap-varies). */
struct fake_disc {
    track_t track;
    lsn_t prev_start;
    lsn_t pregap;
    lsn_t start;
    lsn_t mode3;
    /* What the mode-3 frame carries in its bytes 1 to 8, or NULL for bytes
     * no ISRC has. */
    const uint8_t *isrc;
};

enum fake_answer {
    FAKE_ALIGNED,   /* every frame is the sector asked for */
    FAKE_SHIFTED,   /* every frame is `shift` sectors from the one asked for */
    FAKE_FLAKY,     /* one read in `every`, from `phase`, answers `shift` off */
    FAKE_STALE,     /* read number `stale_read` answers with `stale`'s frame */
    FAKE_STUCK,     /* every read of sector `stale` answers `shift` sectors off */
};

struct fake_drive {
    struct fake_disc disc;
    enum fake_answer answer;
    int shift;
    int every;
    int phase;
    int stale_read;
    lsn_t stale;
    /* Frames of sectors bad_from..bad_to fail their CRC on their first
     * bad_reads reads; a negative bad_reads fails every read. */
    lsn_t bad_from;
    lsn_t bad_to;
    int bad_reads;
    int bad_seen[64];
    int read_fails;
    int reads;
    lsn_t lowest_ask;
    lsn_t highest_ask;
    struct cyanrip_pregap_stats stats; /* what the search said it saw */
    /* Its raw P-W reads, fake_read_pw(): every sector's own frame, wherever
     * formatted Q answers, but pw_bad's failing its CRC on every read, and
     * every read refused with pw_refuses. pw_bad's frame has four bits
     * wrong; with pw_one_bit set, every read in pw_one_bit_every has one
     * wrong instead. With pw_disagree 1, the first of those says the other
     * side of the boundary's track at the same address; with 2, each is the
     * frame of the sector before. With pw_bad_to past pw_bad, every sector
     * to it is as pw_bad is, but only pw_one_bit_at's has frames one bit
     * wrong where that is set; pw_one_bit_sent counts those sent, by sector
     * from pw_bad. */
    lsn_t pw_bad;
    lsn_t pw_bad_to;
    lsn_t pw_one_bit_at;
    int pw_one_bit_sent[8];
    int pw_one_bit;
    int pw_one_bit_every;
    int pw_disagree;
    int pw_refuses;
    int pw_reads;
    /* With filed set, sectors filed_from to filed_from + 15 answer, in both
     * forms, with the rig's reads of those sectors (test_filed_reads()), and
     * pw_flip, when not negative, is one bit of filed_flip_lsn's raw P-W
     * flipped, as a P-W byte index whose bit 6, Q's, is inverted. */
    int filed;
    lsn_t filed_from;
    lsn_t filed_flip_lsn;
    int pw_flip;
};

#define FILED_SECTORS 16
#define FILED_FROM 145560
/* The rig's reads of the reference disc's LSN 145560 to 145575, 2026-11-09,
 * each one READ CD of the 16 sectors with the cache flushed before it: raw
 * P-W (selection 001b), 2448 bytes a sector, and formatted Q (010b), 2368.
 * The fixtures are byte-for-byte copies (tests/fixtures/evidence/SOURCES.tsv);
 * the session filed three of each, and the three are byte-identical. */
static uint8_t filed_pw[FILED_SECTORS * CYANRIP_CD_FRAMESIZE_RAW_AND_PW];
static uint8_t filed_q[FILED_SECTORS * CYANRIP_CD_FRAMESIZE_RAW_AND_SUBQ];
static int filed_loaded;

static uint8_t to_bcd(int v)
{
    return (uint8_t)(((v / 10) << 4) | (v % 10));
}

static void fake_frame(const struct fake_disc *disc, lsn_t at, uint8_t *q)
{
    const int addr = at + CDIO_PREGAP_SECTORS;

    memset(q, 0, 16);
    if (at == disc->mode3) {
        q[0] = 0x03;
        for (int i = 1; i < 9; i++)
            q[i] = disc->isrc ? disc->isrc[i - 1] : 0x40 + i;
    } else {
        const int in_pregap = at >= disc->pregap && at < disc->start;
        track_t t = disc->track;
        lsn_t from = disc->start;
        if (at < disc->prev_start - 300) {
            t = disc->track - 2;
            from = disc->prev_start - 2000;
        } else if (at < disc->pregap) {
            t = disc->track - 1;
            from = disc->prev_start;
        }
        int rel = in_pregap ? disc->start - at : at - from;
        if (rel < 0)
            rel = -rel;
        q[0] = 0x01;
        q[1] = to_bcd(t);
        q[2] = to_bcd(in_pregap ? 0 : 1);
        q[3] = to_bcd(rel / 4500);
        q[4] = to_bcd((rel / 75) % 60);
        q[5] = to_bcd(rel % 75);
        q[7] = to_bcd(addr / 4500);
        q[8] = to_bcd((addr / 75) % 60);
    }
    q[9] = to_bcd(addr % 75);

    const unsigned crc = crc_subq(q);
    q[10] = crc >> 8;
    q[11] = crc & 0xFF;
}

static driver_return_code_t fake_read(void *opaque, uint8_t *audio_subq_buf, lsn_t ask)
{
    struct fake_drive *d = opaque;

    d->reads++;
    if (ask < d->lowest_ask)
        d->lowest_ask = ask;
    if (ask > d->highest_ask)
        d->highest_ask = ask;
    if (d->read_fails)
        return DRIVER_OP_ERROR;

    if (d->filed && ask >= d->filed_from && ask < d->filed_from + FILED_SECTORS) {
        memcpy(audio_subq_buf,
               filed_q + (ask - d->filed_from) * CYANRIP_CD_FRAMESIZE_RAW_AND_SUBQ,
               CYANRIP_CD_FRAMESIZE_RAW_AND_SUBQ);
        return DRIVER_OP_SUCCESS;
    }

    lsn_t at = ask;
    if (d->answer == FAKE_SHIFTED)
        at = ask + d->shift;
    else if (d->answer == FAKE_FLAKY && d->reads % d->every == d->phase)
        at = ask + d->shift;
    else if (d->answer == FAKE_STALE && d->reads == d->stale_read)
        at = d->stale;
    else if (d->answer == FAKE_STUCK && ask == d->stale)
        at = ask + d->shift;

    uint8_t *q = audio_subq_buf + CDIO_CD_FRAMESIZE_RAW;
    fake_frame(&d->disc, at, q);
    if (at >= d->bad_from && at <= d->bad_to &&
        (d->bad_reads < 0 || d->bad_seen[at - d->bad_from]++ < d->bad_reads))
        q[10] ^= 0x55;

    return DRIVER_OP_SUCCESS;
}

/* A Q frame spread over the 96 bytes of a raw P-W block, bit 6 of each byte,
 * the first byte's the most significant bit of Q's first byte. The other
 * seven bits of each byte, P and R to W, carry a pattern of their own, which
 * the decoding must ignore. */
static void pack_pw(const uint8_t *q, uint8_t *pw)
{
    for (int k = 0; k < 96; k++) {
        const int bit = (q[k / 8] >> (7 - k % 8)) & 1;
        pw[k] = (uint8_t)(((k * 37 + 11) & 0xBF) | (bit << 6));
    }
}

static driver_return_code_t fake_read_pw(void *opaque, uint8_t *audio_pw_buf, lsn_t ask)
{
    struct fake_drive *d = opaque;

    d->pw_reads++;
    if (d->pw_refuses)
        return DRIVER_OP_ERROR;

    if (d->filed && ask >= d->filed_from && ask < d->filed_from + FILED_SECTORS) {
        memcpy(audio_pw_buf,
               filed_pw + (ask - d->filed_from) * CYANRIP_CD_FRAMESIZE_RAW_AND_PW,
               CYANRIP_CD_FRAMESIZE_RAW_AND_PW);
        if (ask == d->filed_flip_lsn && d->pw_flip >= 0)
            audio_pw_buf[CDIO_CD_FRAMESIZE_RAW + d->pw_flip] ^= 0x40;
        return DRIVER_OP_SUCCESS;
    }

    uint8_t q[16];
    fake_frame(&d->disc, ask, q);
    if (ask == d->pw_bad || (ask > d->pw_bad && ask <= d->pw_bad_to)) {
        if (d->pw_one_bit && d->pw_reads % d->pw_one_bit_every == 0 &&
            (d->pw_one_bit_at == CDIO_INVALID_LSN || ask == d->pw_one_bit_at)) {
            d->pw_one_bit_sent[ask - d->pw_bad]++;
            if (d->pw_disagree == 2) {
                fake_frame(&d->disc, ask - 1, q);
            } else if (d->pw_disagree && d->pw_reads == d->pw_one_bit_every) {
                q[1] = q[1] == to_bcd(d->disc.track) ? to_bcd(d->disc.track - 1) :
                                                       to_bcd(d->disc.track);
                const unsigned crc = crc_subq(q);
                q[10] = crc >> 8;
                q[11] = crc & 0xff;
            }
            q[7] ^= 0x40;
        } else {
            q[10] ^= 0x55;
        }
    }
    memset(audio_pw_buf, 0, CDIO_CD_FRAMESIZE_RAW);
    pack_pw(q, audio_pw_buf + CDIO_CD_FRAMESIZE_RAW);
    return DRIVER_OP_SUCCESS;
}

/* Track 9 of the reference disc, whose pregap read 94 frames in 46 filed rips
 * and 95 in 5: track 8 starts at 145662 - 16905 = 128757. */
static struct fake_drive fake_track9(void)
{
    struct fake_drive d = {
        .disc = { .track = 9, .prev_start = 128757, .pregap = 145568,
                  .start = 145662, .mode3 = -1 },
        .answer = FAKE_ALIGNED,
        .bad_from = 1,
        .bad_to = 0,
        .lowest_ask = 1 << 30,
        .highest_ask = -(1 << 30),
        .pw_bad = CDIO_INVALID_LSN,
        .pw_bad_to = CDIO_INVALID_LSN,
        .pw_one_bit_at = CDIO_INVALID_LSN,
        .filed_from = FILED_FROM,
        .filed_flip_lsn = CDIO_INVALID_LSN,
        .pw_flip = -1,
    };
    return d;
}

static lsn_t fake_search(struct fake_drive *d, enum cyanrip_pregap_source *src)
{
    return pregap_search_subq(fake_read, d, d->disc.track, d->disc.prev_start,
                              d->disc.start, src, &d->stats);
}

static void test_search_aligned(void)
{
    static const int lengths[] = { 0, 1, 2, 94, 95, 149, 150, 151, 158, 300 };
    for (size_t i = 0; i < sizeof(lengths)/sizeof(lengths[0]); i++) {
        struct fake_drive d = fake_track9();
        d.disc.pregap = d.disc.start - lengths[i];
        enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
        lsn_t got = fake_search(&d, &src);
        CHECK(got == d.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL,
              "%i-frame pregap read as %i (source %i)", lengths[i],
              got == CDIO_INVALID_LSN ? -1 : d.disc.start - got, src);
        CHECK(d.lowest_ask >= d.disc.prev_start && d.highest_ask < d.disc.start,
              "%i-frame pregap: asked for %i to %i, outside %i to %i", lengths[i],
              d.lowest_ask, d.highest_ask, d.disc.prev_start, d.disc.start - 1);
    }

    /* A previous track of one sector leaves nothing to read. */
    struct fake_drive d = fake_track9();
    d.disc.prev_start = d.disc.start - 1;
    d.disc.pregap = d.disc.start;
    enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
    CHECK(fake_search(&d, &src) == d.disc.start && d.reads == 0 &&
          src == CYANRIP_PREGAP_SRC_SUBCHANNEL,
          "single-sector previous track: %i reads", d.reads);
}

/* A drive whose every frame is one sector off answered the old search with a
 * pregap one frame long or short, every time. */
static void test_search_shifted(void)
{
    static const int shifts[] = { 1, -1, 2, -3 };
    for (size_t i = 0; i < sizeof(shifts)/sizeof(shifts[0]); i++) {
        struct fake_drive d = fake_track9();
        d.answer = FAKE_SHIFTED;
        d.shift = shifts[i];
        enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
        lsn_t got = fake_search(&d, &src);
        CHECK(got == d.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL,
              "drive %+i sectors off read the 94-frame pregap as %i (source %i)",
              shifts[i], got == CDIO_INVALID_LSN ? -1 : d.disc.start - got, src);
    }
}

/* One read in a few answering for the next sector is the shape that fits
 * track 9's 94 and 95: the old search's answer depended on which read the
 * drive slipped on. Every phase of the slip must give the same answer. */
static void test_search_flaky(void)
{
    for (int shift = -1; shift <= 1; shift += 2) {
        for (int every = 2; every <= 7; every++) {
            for (int phase = 0; phase < every; phase++) {
                struct fake_drive d = fake_track9();
                d.answer = FAKE_FLAKY;
                d.shift = shift;
                d.every = every;
                d.phase = phase;
                enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
                lsn_t got = fake_search(&d, &src);
                CHECK(got == d.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL,
                      "one read in %i answering %+i off, from read %i: 94 read as %i",
                      every, shift, phase,
                      got == CDIO_INVALID_LSN ? -1 : d.disc.start - got);
            }
        }
    }
}

/* Track 4 of the reference disc: a 158-frame pregap read as none in two filed
 * rips. That needs the first read, the sector before INDEX 01, to have
 * answered with a frame of track 3, so from 158 or more sectors away. */
static void test_search_stale(void)
{
    struct fake_drive d = fake_track9();
    d.disc.track = 4;
    d.disc.prev_start = 28067;
    d.disc.start = 49920;
    d.disc.pregap = 49762;
    d.answer = FAKE_STALE;
    d.stale_read = 1;
    d.stale = 40000;
    enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
    lsn_t got = fake_search(&d, &src);
    CHECK(got == d.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL,
          "stale first frame: the 158-frame pregap read as %i",
          got == CDIO_INVALID_LSN ? -1 : d.disc.start - got);

    /* A stale frame of the track before the previous one, while backtracking,
     * tripped an assert in the old search, which ends the process. */
    for (int n = 2; n <= 3; n++) {
        d = fake_track9();
        d.answer = FAKE_STALE;
        d.stale_read = n;
        d.stale = d.disc.prev_start - 1000;
        src = CYANRIP_PREGAP_SRC_NONE;
        got = fake_search(&d, &src);
        CHECK(got == d.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL,
              "track 7 frame on read %i: 94 read as %i", n,
              got == CDIO_INVALID_LSN ? -1 : d.disc.start - got);
    }
}

/* A mode-3 frame names no track. One right after the previous track's last
 * sector has always been taken as the previous track's, so a pregap that
 * starts on one reads a frame short; that is the convention carried from
 * upstream's PR #115 and this pins it, on an aligned drive and a slipping
 * one alike. */
static void test_search_mode3(void)
{
    for (int every = 0; every <= 5; every++) {
        for (int phase = 0; phase < (every ? every : 1); phase++) {
            struct fake_drive d = fake_track9();
            d.disc.mode3 = d.disc.pregap;
            if (every) {
                d.answer = FAKE_FLAKY;
                d.shift = 1;
                d.every = every;
                d.phase = phase;
            }
            enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
            lsn_t got = fake_search(&d, &src);
            CHECK(got == d.disc.pregap + 1 && src == CYANRIP_PREGAP_SRC_SUBCHANNEL,
                  "mode-3 frame first in the pregap, slip 1 in %i from %i: read %i",
                  every, phase, got == CDIO_INVALID_LSN ? -1 : d.disc.start - got);
        }
    }

    /* Inside the previous track, or inside the pregap, it changes nothing. */
    static const int at[] = { -1, -2, 1, 40 };
    for (size_t i = 0; i < sizeof(at)/sizeof(at[0]); i++) {
        struct fake_drive d = fake_track9();
        d.disc.mode3 = d.disc.pregap + at[i];
        enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
        lsn_t got = fake_search(&d, &src);
        CHECK(got == d.disc.pregap, "mode-3 frame at pregap %+i: read %i",
              at[i], got == CDIO_INVALID_LSN ? -1 : d.disc.start - got);
    }
}

static void test_search_bad_frames(void)
{
    /* Frames around the boundary that fail a few times are read again. */
    struct fake_drive d = fake_track9();
    d.bad_from = d.disc.pregap - 2;
    d.bad_to = d.disc.pregap + 2;
    d.bad_reads = 10;
    enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
    lsn_t got = fake_search(&d, &src);
    CHECK(got == d.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL,
          "boundary frames failing ten times: read %i (source %i)",
          got == CDIO_INVALID_LSN ? -1 : d.disc.start - got, src);

    /* One that never reads leaves the answer unknown, and says why. */
    d = fake_track9();
    d.bad_from = d.bad_to = d.disc.pregap - 1;
    d.bad_reads = -1;
    src = CYANRIP_PREGAP_SRC_NONE;
    got = fake_search(&d, &src);
    CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC,
          "unreadable boundary frame: got %i, source %i", got, src);

    /* A driver error ends the search as unreadable. */
    d = fake_track9();
    d.read_fails = 1;
    src = CYANRIP_PREGAP_SRC_NONE;
    got = fake_search(&d, &src);
    CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_READ,
          "failing drive: got %i, source %i", got, src);
}

/* What the search says it saw, for the log's `Pregap search:` line. The
 * `unknown (sub-channel search bounds did not meet)` the log gives is reached
 * whenever the bounds do not meet (our round 36 lap 8 S5): these counts tell
 * a frame that failed its CRC from one that answered for another sector. */
static void test_search_stats(void)
{
    /* Clean: every sector asked once, nothing failed or misplaced, and the
     * bounds met at the pregap */
    struct fake_drive d = fake_track9();
    enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
    lsn_t got = fake_search(&d, &src);
    struct cyanrip_pregap_stats st = d.stats;
    CHECK(got == d.disc.pregap && st.searched && st.asked == d.reads &&
          st.asked > 0 && !st.crc_failed && !st.no_frame && !st.elsewhere &&
          !st.no_address && !st.shift && !st.harder &&
          st.left == d.disc.pregap - 1 && st.right == d.disc.pregap,
          "clean search: asked %i of %i reads, crc %i, none %i, elsewhere %i, "
          "shift %i, harder %i, bounds %i-%i", st.asked, d.reads, st.crc_failed,
          st.no_frame, st.elsewhere, st.shift, st.harder, st.left, st.right);

    /* A drive one sector off: the shift it settled on, and the frames that
     * came back for another sector before it did */
    d = fake_track9();
    d.answer = FAKE_SHIFTED;
    d.shift = 1;
    got = fake_search(&d, &src);
    st = d.stats;
    CHECK(got == d.disc.pregap && st.shift == 1 && st.elsewhere > 0 &&
          !st.crc_failed && !st.no_frame,
          "drive +1 off: shift %i, elsewhere %i, crc %i", st.shift,
          st.elsewhere, st.crc_failed);

    /* Boundary frames failing ten times: the reads that failed are counted,
     * and the answer is still right. The re-asks of the first pass reach
     * them, so the 200-retry pass does not run. */
    d = fake_track9();
    d.bad_from = d.disc.pregap - 2;
    d.bad_to = d.disc.pregap + 2;
    d.bad_reads = 10;
    got = fake_search(&d, &src);
    st = d.stats;
    CHECK(got == d.disc.pregap && st.crc_failed >= 10 && st.no_frame > 0 &&
          !st.harder && !st.elsewhere,
          "boundary failing ten times: crc %i, none %i, harder %i, elsewhere %i",
          st.crc_failed, st.no_frame, st.harder, st.elsewhere);

    /* A frame that never passes its CRC: unknown, and the counts and the
     * bounds say a CRC is what stopped it */
    d = fake_track9();
    d.bad_from = d.bad_to = d.disc.pregap - 1;
    d.bad_reads = -1;
    got = fake_search(&d, &src);
    st = d.stats;
    CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
          st.crc_failed > 200 && st.no_frame > 0 && !st.elsewhere && st.harder &&
          st.left == d.disc.pregap - 2 && st.right == d.disc.pregap,
          "unreadable boundary frame: crc %i, none %i, elsewhere %i, harder %i, "
          "bounds %i-%i", st.crc_failed, st.no_frame, st.elsewhere, st.harder,
          st.left, st.right);

    /* A sector the drive always answers with its neighbour's frame: no CRC
     * ever fails, yet the bounds never meet and the source is the one the
     * log words `sub-channel search bounds did not meet`. Only the counts
     * tell it from the case above. */
    d = fake_track9();
    d.answer = FAKE_STUCK;
    d.stale = d.disc.pregap - 1;
    d.shift = 1;
    got = fake_search(&d, &src);
    st = d.stats;
    CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
          !st.crc_failed && !st.no_frame && st.elsewhere > 200 && st.harder &&
          st.right - st.left == 2,
          "sector answered by its neighbour: got %i, source %i, crc %i, none %i, "
          "elsewhere %i, harder %i, bounds %i-%i", got, src, st.crc_failed,
          st.no_frame, st.elsewhere, st.harder, st.left, st.right);

    /* A search that ends on a driver error says what it saw before it */
    d = fake_track9();
    d.read_fails = 1;
    got = fake_search(&d, &src);
    st = d.stats;
    CHECK(src == CYANRIP_PREGAP_SRC_ERR_READ && st.searched && st.asked == 1,
          "failing drive: searched %i, asked %i", st.searched, st.asked);
}

static lsn_t fake_search_pw(struct fake_drive *d, enum cyanrip_pregap_source *src)
{
    return pregap_search_subq_then_pw(fake_read, fake_read_pw, d, d->disc.track,
                                      d->disc.prev_start, d->disc.start, src, &d->stats);
}

/* The first search's part of the record, everything before the raw P-W
 * fields, which the raw re-read must leave as the search wrote it */
#define FIRST_SEARCH_STATS offsetof(struct cyanrip_pregap_stats, rawpw)

/* Whether a raw Q frame passes its CRC, as the raw re-read checks it: never
 * re-encoded to BCD, and on a copy */
static int pw_frame_valid(const uint8_t *q)
{
    uint8_t copy[12];
    int never = -1;
    memcpy(copy, q, sizeof(copy));
    return verify_subq_crc(copy, &never);
}

/* Raw P-W decoding on synthetic blocks: each bit of Q from bit 6 of its own
 * byte, in order, and nothing from the other seven channels. */
static void test_pw_decode(void)
{
    static const uint8_t zero[4] = { 0 };
    uint8_t pw[96], q[16];

    pack_pw(sector_bcd, pw);
    subq_from_pw(pw, q);
    CHECK(!memcmp(q, sector_bcd, 12) && !memcmp(q + 12, zero, 4),
          "a packed Q frame decoded as %02X %02X %02X ... %02X %02X",
          q[0], q[1], q[2], q[10], q[11]);

    int wrong = 0;
    for (int k = 0; k < 96; k++) {
        uint8_t flipped[96], got[16];
        memcpy(flipped, pw, sizeof(flipped));
        flipped[k] ^= 0x40;
        subq_from_pw(flipped, got);
        for (int i = 0; i < 12; i++)
            wrong += got[i] != (uint8_t)(sector_bcd[i] ^ (i == k / 8 ? 0x80 >> (k % 8) : 0));
        memcpy(flipped, pw, sizeof(flipped));
        flipped[k] ^= 0xBF;
        subq_from_pw(flipped, got);
        wrong += !!memcmp(got, sector_bcd, 12);
    }
    CHECK(!wrong, "%i bytes decoded wrong over the 96 bytes' bit 6 and other bits", wrong);

    /* A raw frame is never re-encoded to BCD: a binary-encoded one fails
     * and is left as it was, where formatted Q would be recovered */
    uint8_t buf[12];
    int never = -1;
    memcpy(buf, sector_binary, sizeof(buf));
    CHECK(verify_subq_crc(buf, &never) == 0 && never == -1 &&
          !memcmp(buf, sector_binary, sizeof(buf)),
          "a raw frame in binary passed or was rewritten (fixup flag %i)", never);
    memcpy(buf, sector_bcd, sizeof(buf));
    CHECK(verify_subq_crc(buf, &never) == 1 && never == -1,
          "a raw frame passing its CRC was refused");
}

/* The rig's reads of the reference disc's LSN 145560 to 145575 (FILED_FROM).
 * The drive's formatted Q is the oracle for the raw P-W decoding, the same
 * channel rendered by the drive's firmware rather than by this code: for 15
 * of the 16 sectors the two agree byte for byte and pass their CRC. The 16th
 * is LSN 145567, as docs/KNOWN-ISSUES.md gives it: its raw Q,
 * 01090000012000722267C872, fails its CRC, and its formatted Q is LSN
 * 145566's frame, which passes. Of the 96 one-bit changes to that raw Q,
 * exactly one passes the CRC, the absolute minute 72 to 32, and the frame it
 * makes says track 9, index 00, at LSN 145567 itself. */
static void test_filed_reads(void)
{
    static const uint8_t own_145567[12] = {
        0x01, 0x09, 0x00, 0x00, 0x01, 0x20, 0x00, 0x72, 0x22, 0x67, 0xC8, 0x72,
    };
    const int i7 = 145567 - FILED_FROM;
    int agree = 0, valid = 0;
    uint8_t q[16];

    if (!filed_loaded)
        return;

    for (int i = 0; i < FILED_SECTORS; i++) {
        const uint8_t *fq = filed_q + i * CYANRIP_CD_FRAMESIZE_RAW_AND_SUBQ +
                            CDIO_CD_FRAMESIZE_RAW;
        subq_from_pw(filed_pw + i * CYANRIP_CD_FRAMESIZE_RAW_AND_PW +
                     CDIO_CD_FRAMESIZE_RAW, q);
        if (i == i7)
            continue;
        agree += !memcmp(q, fq, 12);
        valid += pw_frame_valid(q) && subq_frame_valid(fq);
    }
    CHECK(agree == FILED_SECTORS - 1 && valid == FILED_SECTORS - 1,
          "of the 15 sectors but 145567, raw Q is the drive's formatted Q in %i "
          "and both pass their CRC in %i", agree, valid);

    subq_from_pw(filed_pw + i7 * CYANRIP_CD_FRAMESIZE_RAW_AND_PW + CDIO_CD_FRAMESIZE_RAW, q);
    CHECK(!memcmp(q, own_145567, 12) && !pw_frame_valid(q),
          "LSN 145567's raw Q is not 01090000012000722267C872 failing its CRC");

    const uint8_t *f6 = filed_q + (i7 - 1) * CYANRIP_CD_FRAMESIZE_RAW_AND_SUBQ +
                        CDIO_CD_FRAMESIZE_RAW;
    const uint8_t *f7 = filed_q + i7 * CYANRIP_CD_FRAMESIZE_RAW_AND_SUBQ +
                        CDIO_CD_FRAMESIZE_RAW;
    CHECK(!memcmp(f7, f6, 12) && subq_frame_valid(f7),
          "LSN 145567's formatted Q is not LSN 145566's frame passing its CRC");

    int passing = 0, at = -1;
    for (int k = 0; k < 96; k++) {
        uint8_t c[12];
        memcpy(c, q, sizeof(c));
        c[k / 8] ^= 0x80 >> (k % 8);
        if (pw_frame_valid(c)) {
            passing++;
            at = k;
        }
    }
    CHECK(passing == 1 && at == 7 * 8 + 1,
          "%i one-bit changes to LSN 145567's raw Q pass its CRC, the last at bit %i",
          passing, at);

    uint8_t c[12];
    subq_t sq;
    memcpy(c, q, sizeof(c));
    c[7] ^= 0x40;
    decode_subq(&sq, c);
    CHECK(sq.adr == 1 && sq.track_number == 9 && sq.index_number == 0 &&
          subq_frame_lsn(&sq, 145567) == 145567,
          "the frame a bit away says track %u index %u at LSN %i",
          sq.track_number, sq.index_number, subq_frame_lsn(&sq, 145567));
}

/* subq_one_bit_repair() puts back any one bit of a frame, the CRC's own
 * included, and never answers for a frame with two wrong: every bit and every
 * pair of bits of two frames, so the claim that at most one bit can make the
 * CRC check is held by counting and not by the code's theory. */
static void test_one_bit_repair(void)
{
    static const uint8_t at_145567[12] = {
        0x01, 0x09, 0x00, 0x00, 0x01, 0x20, 0x00, 0x32, 0x22, 0x67, 0xC8, 0x72,
    };
    const uint8_t *const frames[] = { sector_bcd, at_145567 };
    int one = 0, two = 0, touched = 0;

    CHECK(pw_frame_valid(at_145567), "LSN 145567's frame, its bit put back, fails its CRC");
    for (int f = 0; f < 2; f++) {
        for (int a = 0; a < 96; a++) {
            uint8_t q[12], was[12];
            memcpy(q, frames[f], sizeof(q));
            q[a / 8] ^= 0x80 >> (a % 8);
            one += subq_one_bit_repair(q) && !memcmp(q, frames[f], sizeof(q));
            for (int b = a + 1; b < 96; b++) {
                memcpy(q, frames[f], sizeof(q));
                q[a / 8] ^= 0x80 >> (a % 8);
                q[b / 8] ^= 0x80 >> (b % 8);
                memcpy(was, q, sizeof(was));
                two += !subq_one_bit_repair(q);
                touched += !!memcmp(q, was, sizeof(q));
            }
        }
    }
    CHECK(one == 2 * 96, "%i of 192 frames with one wrong bit put back", one);
    CHECK(two == 2 * 96 * 95 / 2 && !touched, "%i of 9120 frames with two wrong bits "
          "refused, %i of them changed", two, touched);
}

/* The search on a drive that answers LSN 145560 to 145575 as the rig's reads
 * did, and every other sector with its own frame. Formatted Q leaves LSN
 * 145567 undecided, as the rig's searches have since `.27`. Raw P-W fails its
 * CRC on every read, 207 of them, the walk's 1 and 5 retries and then its 1
 * and 200, as in five of the rig's seven whole-disc rips of 2026-12-19; since
 * `.40` those reads, each the same bit from passing, decide it at 145567, 95
 * frames, as the rig's two rips with a read that passed did. That every read
 * of a rip is this frame is the fake drive's, not the rig's. With that bit
 * put back in the raw block itself, the first read passes and decides it,
 * and none is counted one bit off. */
static void test_search_filed(void)
{
    enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;

    if (!filed_loaded)
        return;

    struct fake_drive d = fake_track9();
    d.filed = 1;
    lsn_t got = fake_search(&d, &src);
    const struct cyanrip_pregap_stats first = d.stats;
    CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
          first.left == 145566 && first.right == 145568 && !d.pw_reads,
          "formatted Q of the rig's reads: got %i, source %i, bounds %i-%i",
          got, src, first.left, first.right);

    d = fake_track9();
    d.filed = 1;
    got = fake_search_pw(&d, &src);
    struct cyanrip_pregap_stats st = d.stats;
    const int walk = 1 + SUBQ_RETRY_MAX + 1 + SUBQ_HARDER_RETRY_MAX;
    CHECK(got == 145567 && d.disc.start - got == 95 &&
          src == CYANRIP_PREGAP_SRC_SUBCHANNEL &&
          st.rawpw == CYANRIP_PREGAP_RAWPW_ONE_BIT && st.rawpw_one_bit == walk &&
          st.rawpw_reads == walk && d.pw_reads == walk &&
          st.rawpw_crc_failed == walk && !st.rawpw_elsewhere,
          "raw P-W of the rig's reads: got %i, source %i, outcome %i, %i reads "
          "(%i sent), %i failed, %i elsewhere, %i one bit off", got, src, st.rawpw,
          st.rawpw_reads, d.pw_reads, st.rawpw_crc_failed, st.rawpw_elsewhere,
          st.rawpw_one_bit);
    CHECK(!memcmp(&st, &first, FIRST_SEARCH_STATS),
          "the raw re-read changed the formatted-Q search's record");

    d = fake_track9();
    d.filed = 1;
    d.filed_flip_lsn = 145567;
    d.pw_flip = 7 * 8 + 1;
    got = fake_search_pw(&d, &src);
    st = d.stats;
    CHECK(got == 145567 && d.disc.start - got == 95 &&
          src == CYANRIP_PREGAP_SRC_SUBCHANNEL &&
          st.rawpw == CYANRIP_PREGAP_RAWPW_DECIDED && st.rawpw_reads == 1 &&
          !st.rawpw_crc_failed && !st.rawpw_one_bit &&
          !memcmp(&st, &first, FIRST_SEARCH_STATS),
          "the raw frame a bit away: got %i, source %i, outcome %i, %i reads",
          got, src, st.rawpw, st.rawpw_reads);
}

/* Formatted Q standing the frame before in for one sector, the rig's
 * drive's answer at LSN 145567, with raw P-W reading every sector's own: the
 * search leaves that sector undecided, and the raw re-read decides it, on
 * either side of the boundary. Where its raw frame fails too, by more than a
 * bit, or the drive refuses raw P-W, it stays undecided, and the record says
 * which. Where some reads are one bit from passing, three that agree decide
 * it, on either side; two do not, nor four with a fifth saying the other
 * track, nor any number of the sector before's frame. */
static void test_search_pw(void)
{
    for (int side = -1; side <= 0; side++) {
        enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
        struct fake_drive base = fake_track9();
        base.answer = FAKE_STUCK;
        base.stale = base.disc.pregap + side;
        base.shift = -1;

        struct fake_drive d = base;
        lsn_t got = fake_search(&d, &src);
        const struct cyanrip_pregap_stats first = d.stats;
        CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
              first.right - first.left == 2 && first.left + 1 == base.stale,
              "pregap %+i answered by the frame before: got %i, source %i, "
              "bounds %i-%i", side, got, src, first.left, first.right);

        d = base;
        got = fake_search_pw(&d, &src);
        struct cyanrip_pregap_stats st = d.stats;
        CHECK(got == base.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL &&
              st.rawpw == CYANRIP_PREGAP_RAWPW_DECIDED && st.rawpw_reads == 1 &&
              d.pw_reads == 1 && !st.rawpw_crc_failed && !st.rawpw_elsewhere &&
              !memcmp(&st, &first, FIRST_SEARCH_STATS),
              "pregap %+i, raw P-W clean: got %i (pregap %i), source %i, "
              "outcome %i, %i reads", side, got, base.disc.pregap, src, st.rawpw,
              st.rawpw_reads);

        d = base;
        d.pw_bad = base.stale;
        got = fake_search_pw(&d, &src);
        st = d.stats;
        const int walk = 1 + SUBQ_RETRY_MAX + 1 + SUBQ_HARDER_RETRY_MAX;
        CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
              st.rawpw == CYANRIP_PREGAP_RAWPW_UNDECIDED && st.rawpw_reads == walk &&
              st.rawpw_crc_failed == walk && !memcmp(&st, &first, FIRST_SEARCH_STATS),
              "pregap %+i, raw frame failing: got %i, source %i, outcome %i, "
              "%i reads, %i failed", side, got, src, st.rawpw, st.rawpw_reads,
              st.rawpw_crc_failed);

        /* of the 207 reads: 3; 2; 5, one of them disagreeing; and 3 of the
         * sector before */
        const struct { int every, disagree, decides; } some[] = {
            { 69, 0, 3 }, { 100, 0, 0 }, { 40, 1, 0 }, { 69, 2, 0 },
        };
        for (size_t i = 0; i < sizeof(some) / sizeof(some[0]); i++) {
            const int decides = some[i].decides;
            d = base;
            d.pw_bad = base.stale;
            d.pw_one_bit = 1;
            d.pw_one_bit_every = some[i].every;
            d.pw_disagree = some[i].disagree;
            got = fake_search_pw(&d, &src);
            st = d.stats;
            CHECK(got == (decides ? base.disc.pregap : CDIO_INVALID_LSN) &&
                  src == (decides ? CYANRIP_PREGAP_SRC_SUBCHANNEL : CYANRIP_PREGAP_SRC_ERR_CRC) &&
                  st.rawpw == (decides ? CYANRIP_PREGAP_RAWPW_ONE_BIT :
                                         CYANRIP_PREGAP_RAWPW_UNDECIDED) &&
                  st.rawpw_one_bit == decides &&
                  st.rawpw_reads == walk && st.rawpw_crc_failed == walk &&
                  !memcmp(&st, &first, FIRST_SEARCH_STATS),
                  "pregap %+i, one read in %i a bit off, disagree %i: got %i (pregap %i), "
                  "source %i, outcome %i, %i one bit off", side, some[i].every,
                  some[i].disagree, got, base.disc.pregap, src, st.rawpw, st.rawpw_one_bit);
        }

        /* A refused read is sent once more before the refusal ends the
         * walk, as every read of the search is
         * (read_audio_subq_sector_with_retries()) */
        d = base;
        d.pw_refuses = 1;
        got = fake_search_pw(&d, &src);
        st = d.stats;
        CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
              st.rawpw == CYANRIP_PREGAP_RAWPW_REFUSED && st.rawpw_reads == 2 &&
              d.pw_reads == 2 && !memcmp(&st, &first, FIRST_SEARCH_STATS),
              "pregap %+i, raw P-W refused: got %i, source %i, outcome %i, %i reads",
              side, got, src, st.rawpw, st.rawpw_reads);
    }
}

/* Formatted Q failing its CRC in `n` sectors in a row, two to four, with the
 * pregap starting at each place the search cannot rule out: at the first of
 * them, inside them, or right after the last. Raw P-W reading every sector's
 * own frame decides it wherever it is (US-82). Where every raw frame fails
 * too it stays undecided over the whole stretch; where the first passes it is
 * undecided over the rest, or decided if that one is this track's; and reads
 * one bit from passing decide it by the two sectors either side of the start,
 * and never where one of those two has none or a read says the other track.
 * Undecided over one sector, crip_pregap_undecided_lsn() names it. */
static void test_search_pw_stretch(void)
{
    int narrowed_to_one = 0;

    for (int n = 2; n <= SUBQ_RAWPW_MAX_SECTORS; n++) {
        for (int k = 0; k <= n; k++) {
            enum cyanrip_pregap_source src = CYANRIP_PREGAP_SRC_NONE;
            struct fake_drive base = fake_track9();
            const lsn_t from = base.disc.pregap - k;
            base.bad_from = from;
            base.bad_to = from + n - 1;
            base.bad_reads = -1;

            struct fake_drive d = base;
            lsn_t got = fake_search(&d, &src);
            const struct cyanrip_pregap_stats first = d.stats;
            CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
                  first.left == from - 1 && first.right == from + n && !d.pw_reads,
                  "%i failing, pregap at %i: got %i, source %i, bounds %i-%i", n, k,
                  got, src, first.left, first.right);

            d = base;
            got = fake_search_pw(&d, &src);
            struct cyanrip_pregap_stats st = d.stats;
            CHECK(got == base.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL &&
                  st.rawpw == CYANRIP_PREGAP_RAWPW_DECIDED &&
                  st.rawpw_reads == FFMIN(k + 1, n) && d.pw_reads == st.rawpw_reads &&
                  !memcmp(&st, &first, FIRST_SEARCH_STATS),
                  "%i failing, pregap at %i, raw P-W clean: got %i (pregap %i), source "
                  "%i, outcome %i, %i reads", n, k, got, base.disc.pregap, src, st.rawpw,
                  st.rawpw_reads);

            d = base;
            d.pw_bad = from;
            d.pw_bad_to = from + n - 1;
            struct fake_drive bad = d;
            got = fake_search_pw(&d, &src);
            st = d.stats;
            CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
                  st.rawpw == CYANRIP_PREGAP_RAWPW_UNDECIDED &&
                  st.rawpw_left == first.left && st.rawpw_right == first.right &&
                  st.rawpw_reads == n * (1 + SUBQ_RETRY_MAX + 1 + SUBQ_HARDER_RETRY_MAX) &&
                  st.rawpw_crc_failed == st.rawpw_reads &&
                  !memcmp(&st, &first, FIRST_SEARCH_STATS),
                  "%i failing, pregap at %i, raw failing: got %i, source %i, outcome %i, "
                  "bounds %i-%i, %i reads", n, k, got, src, st.rawpw, st.rawpw_left,
                  st.rawpw_right, st.rawpw_reads);

            d = bad;
            d.pw_bad++;
            got = fake_search_pw(&d, &src);
            st = d.stats;
            cyanrip_track t = { .pregap_source = src, .pregap_stats = st };
            const lsn_t one = crip_pregap_undecided_lsn(&t);
            if (!k) {
                CHECK(got == base.disc.pregap && src == CYANRIP_PREGAP_SRC_SUBCHANNEL &&
                      st.rawpw == CYANRIP_PREGAP_RAWPW_DECIDED && one == CDIO_INVALID_LSN,
                      "%i failing, first raw frame this track's: got %i, outcome %i, "
                      "undecided %i", n, got, st.rawpw, one);
            } else {
                CHECK(got == CDIO_INVALID_LSN && src == CYANRIP_PREGAP_SRC_ERR_CRC &&
                      st.rawpw == CYANRIP_PREGAP_RAWPW_UNDECIDED &&
                      st.rawpw_left == from && st.rawpw_right == first.right &&
                      one == (n == 2 ? from + 1 : CDIO_INVALID_LSN) &&
                      !memcmp(&st, &first, FIRST_SEARCH_STATS),
                      "%i failing, pregap at %i, first raw frame passing: got %i, outcome "
                      "%i, bounds %i-%i, undecided %i", n, k, got, st.rawpw, st.rawpw_left,
                      st.rawpw_right, one);
                narrowed_to_one += one == from + 1;
            }

            for (int disagree = 0; disagree <= 1; disagree++) {
                d = bad;
                d.pw_one_bit = 1;
                d.pw_one_bit_every = 7;
                d.pw_disagree = disagree;
                got = fake_search_pw(&d, &src);
                st = d.stats;
                const int said = (k ? d.pw_one_bit_sent[k - 1] : 0) +
                                 (k < n ? d.pw_one_bit_sent[k] : 0);
                CHECK(disagree ? got == CDIO_INVALID_LSN &&
                                 st.rawpw == CYANRIP_PREGAP_RAWPW_UNDECIDED :
                                 got == base.disc.pregap &&
                                 st.rawpw == CYANRIP_PREGAP_RAWPW_ONE_BIT &&
                                 st.rawpw_one_bit == said && said >= 25 &&
                                 st.rawpw_crc_failed == st.rawpw_reads,
                      "%i failing, pregap at %i, one raw read in 7 a bit off, disagree %i: "
                      "got %i (pregap %i), outcome %i, %i one bit off of %i", n, k, disagree,
                      got, base.disc.pregap, st.rawpw, st.rawpw_one_bit, said);
            }

            /* Only one sector's reads a bit off: enough where the start is at
             * the stretch's end on that sector's side, else not */
            for (int only = 0; only < n; only++) {
                d = bad;
                d.pw_one_bit = d.pw_one_bit_every = 1;
                d.pw_one_bit_at = from + only;
                got = fake_search_pw(&d, &src);
                st = d.stats;
                const int decides = (!k && !only) || (k == n && only == n - 1);
                CHECK(got == (decides ? base.disc.pregap : CDIO_INVALID_LSN) &&
                      st.rawpw == (decides ? CYANRIP_PREGAP_RAWPW_ONE_BIT :
                                             CYANRIP_PREGAP_RAWPW_UNDECIDED),
                      "%i failing, pregap at %i, only sector %i a bit off: got %i "
                      "(pregap %i), outcome %i", n, k, only, got, base.disc.pregap, st.rawpw);
            }
        }
    }
    CHECK(narrowed_to_one == 2, "%i stretches of two narrowed to one", narrowed_to_one);
}

/* No raw read is sent unless the search ended a few sectors undecided, and
 * then the answer and the record are exactly the search's: drives decided,
 * a wider stretch unknown, and unreadable. */
static void test_search_pw_not_needed(void)
{
    struct fake_drive cases[16];
    int n = 0;
    static const int lengths[] = { 0, 1, 94, 95, 150, 300 };
    for (size_t i = 0; i < sizeof(lengths)/sizeof(lengths[0]); i++) {
        cases[n] = fake_track9();
        cases[n].disc.pregap = cases[n].disc.start - lengths[i];
        n++;
    }
    cases[n] = fake_track9();
    cases[n].answer = FAKE_SHIFTED;
    cases[n++].shift = -1;
    cases[n] = fake_track9();
    cases[n].answer = FAKE_FLAKY;
    cases[n].shift = 1;
    cases[n].every = 3;
    cases[n++].phase = 1;
    cases[n] = fake_track9();
    cases[n].disc.mode3 = cases[n].disc.pregap;
    n++;
    cases[n] = fake_track9();
    cases[n].bad_from = cases[n].disc.pregap - 2;
    cases[n].bad_to = cases[n].disc.pregap + 2;
    cases[n++].bad_reads = 10;
    /* one sector more than is read again raw never passing its CRC: unknown */
    cases[n] = fake_track9();
    cases[n].bad_from = cases[n].disc.pregap - SUBQ_RAWPW_MAX_SECTORS - 1;
    cases[n].bad_to = cases[n].disc.pregap - 1;
    cases[n++].bad_reads = -1;
    cases[n] = fake_track9();
    cases[n++].read_fails = 1;

    int decided = 0, wider = 0, unreadable = 0;
    for (int i = 0; i < n; i++) {
        enum cyanrip_pregap_source s1 = CYANRIP_PREGAP_SRC_NONE, s2 = s1;
        struct fake_drive a = cases[i], b = cases[i];
        const lsn_t got1 = fake_search(&a, &s1);
        const lsn_t got2 = fake_search_pw(&b, &s2);
        decided += s1 == CYANRIP_PREGAP_SRC_SUBCHANNEL;
        const int left = a.stats.right - a.stats.left - 1;
        wider += s1 == CYANRIP_PREGAP_SRC_ERR_CRC && left == SUBQ_RAWPW_MAX_SECTORS + 1;
        unreadable += s1 == CYANRIP_PREGAP_SRC_ERR_READ;
        CHECK(!(s1 == CYANRIP_PREGAP_SRC_ERR_CRC && left <= SUBQ_RAWPW_MAX_SECTORS),
              "case %i ended %i sectors undecided, which this test is not for", i, left);
        CHECK(got1 == got2 && s1 == s2 && !memcmp(&a.stats, &b.stats, sizeof(a.stats)) &&
              a.reads == b.reads && !b.pw_reads && !b.stats.rawpw,
              "case %i: %i and %i, source %i and %i, %i and %i reads, %i raw P-W",
              i, got1, got2, s1, s2, a.reads, b.reads, b.pw_reads);
    }
    CHECK(decided == n - 2 && wider == 1 && unreadable == 1,
          "%i decided, %i wider, %i unreadable of %i", decided, wider, unreadable, n);
}

/* GBAAM7800003, the ISRC EAC's cue gives for track 1 of the reference disc,
 * as a mode-3 frame's bytes 1 to 8, worked by hand from cdrdao's encoder
 * (SubChannel::encodeIsrcCode(), dao/SubChannel.cc:160-186 at cdrdao
 * 4b9e97f, with ascii2Isrc() mapping 'A' to 17), not from the decoder under
 * test: G 23, B 18, A 17, A 17, M 29 in six bits each, then 7 8 0 0 0 0 3. */
static const uint8_t isrc_gbaam7800003[8] = {
    0x5D, 0x24, 0x51, 0x74, 0x78, 0x00, 0x00, 0x30,
};

static void test_isrc_decode(void)
{
    uint8_t q[12] = { 0x03 };
    char isrc[CDIO_ISRC_SIZE + 1];

    memcpy(q + 1, isrc_gbaam7800003, 8);
    CHECK(subq_decode_isrc(q, isrc) && !strcmp(isrc, "GBAAM7800003"),
          "cdrdao's encoding of GBAAM7800003 decoded as %s", isrc);

    /* Six-bit values 10 to 16 and above 42 are no character. */
    q[1] = 10 << 2;
    CHECK(!subq_decode_isrc(q, isrc), "six-bit value 10 decoded as a character");
    q[1] = 43 << 2;
    CHECK(!subq_decode_isrc(q, isrc), "six-bit value 43 decoded as a character");

    /* A digit nibble above 9 is no digit. */
    memcpy(q + 1, isrc_gbaam7800003, 8);
    q[6] = 0x0A;
    CHECK(!subq_decode_isrc(q, isrc), "digit nibble 10 decoded as a digit");
}

static void scan_track(struct fake_drive *d, struct cyanrip_subq_isrc *res)
{
    subq_isrc_scan(fake_read, d, d->disc.start + 75, 200, res);
}

static void test_isrc_scan(void)
{
    struct cyanrip_subq_isrc res;
    char reason[160];

    /* The frame 50 sectors into the scan carries the code. */
    struct fake_drive d = fake_track9();
    d.disc.mode3 = d.disc.start + 75 + 50;
    d.disc.isrc = isrc_gbaam7800003;
    scan_track(&d, &res);
    CHECK(res.found && !strcmp(res.isrc, "GBAAM7800003") && res.frames_read == 51 &&
          res.frames_valid == 51 && res.isrc_frames == 1,
          "ISRC frame 50 in: found %i, %s, %i read, %i valid, %i ISRC",
          res.found, res.isrc, res.frames_read, res.frames_valid, res.isrc_frames);

    /* It is found on a drive a sector off too: placement does not matter
     * here, only that the frame is the track's. */
    d = fake_track9();
    d.answer = FAKE_SHIFTED;
    d.shift = 1;
    d.disc.mode3 = d.disc.start + 75 + 50;
    d.disc.isrc = isrc_gbaam7800003;
    scan_track(&d, &res);
    CHECK(res.found && !strcmp(res.isrc, "GBAAM7800003"),
          "drive a sector off: found %i", res.found);

    /* A frame failing its CRC is passed over. */
    d = fake_track9();
    d.disc.mode3 = d.disc.start + 75 + 50;
    d.disc.isrc = isrc_gbaam7800003;
    d.bad_from = d.bad_to = d.disc.mode3;
    d.bad_reads = -1;
    scan_track(&d, &res);
    CHECK(!res.found && res.frames_read == 200 && res.frames_valid == 199 &&
          !res.isrc_frames, "ISRC frame failing its CRC: found %i, %i valid, %i ISRC",
          res.found, res.frames_valid, res.isrc_frames);

    /* No mode-3 frame, as from a drive that builds its Q from the TOC. */
    d = fake_track9();
    scan_track(&d, &res);
    cyanrip_subq_isrc_reason(&res, reason, sizeof(reason));
    CHECK(!res.found && res.frames_read == 200 && res.frames_valid == 200 &&
          !strcmp(reason, "libcdio returned none, also after reading 200 Q frames "
                          "of the track, none an ISRC frame"),
          "no ISRC frame: %s", reason);

    /* A mode-3 frame whose bytes are no ISRC. */
    d = fake_track9();
    d.disc.mode3 = d.disc.start + 75 + 10;
    scan_track(&d, &res);
    cyanrip_subq_isrc_reason(&res, reason, sizeof(reason));
    CHECK(!res.found && res.isrc_frames == 1 &&
          !strcmp(reason, "libcdio returned none, also after reading 200 Q frames "
                          "of the track, 1 ISRC frames, none well formed"),
          "malformed ISRC frame: %s", reason);

    /* Every frame failing its CRC. */
    d = fake_track9();
    d.bad_from = d.disc.start;
    d.bad_to = d.disc.start + 1000;
    d.bad_reads = -1;
    scan_track(&d, &res);
    cyanrip_subq_isrc_reason(&res, reason, sizeof(reason));
    CHECK(!res.found && res.frames_read == 200 && !res.frames_valid &&
          !strcmp(reason, "libcdio returned none, also after reading 200 Q frames "
                          "of the track, none passing its CRC"),
          "every frame bad: %s", reason);

    /* A drive refusing the read. */
    d = fake_track9();
    d.read_fails = 1;
    scan_track(&d, &res);
    cyanrip_subq_isrc_reason(&res, reason, sizeof(reason));
    CHECK(!res.found && res.read_failed && !res.frames_read &&
          !strcmp(reason, "libcdio returned none, also after the drive refused to "
                          "read the track's Q frames"),
          "refused read: %s", reason);
    CHECK(strlen(reason) < 120, "reason of %zu characters", strlen(reason));
}

/* A file of exactly size bytes */
static int load_exact(const char *path, uint8_t *buf, size_t size)
{
    FILE *f = fopen(path, "rb");
    if (!f)
        return 0;
    const size_t n = fread(buf, 1, size, f);
    const int more = fgetc(f) != EOF;
    fclose(f);
    return n == size && !more;
}

int main(int argc, char **argv)
{
    /* tests/meson.build passes the rig's two reads, raw P-W then formatted Q */
    filed_loaded = argc > 2 && load_exact(argv[1], filed_pw, sizeof(filed_pw)) &&
                   load_exact(argv[2], filed_q, sizeof(filed_q));
    CHECK(filed_loaded, "the rig's reads of 2026-11-09 did not load (%s, %s), so "
          "nothing ran on them", argc > 1 ? argv[1] : "no raw P-W path",
          argc > 2 ? argv[2] : "no formatted Q path");

    test_crc();
    test_bcd_conversion();
    test_verify_compliant_drive();
    test_verify_binary_drive();
    test_verify_rejects();
    test_track_lsns_usable();
    test_search_aligned();
    test_search_shifted();
    test_search_flaky();
    test_search_stale();
    test_search_mode3();
    test_search_bad_frames();
    test_search_stats();
    test_pw_decode();
    test_filed_reads();
    test_one_bit_repair();
    test_search_filed();
    test_search_pw();
    test_search_pw_stretch();
    test_search_pw_not_needed();
    test_isrc_decode();
    test_isrc_scan();

    if (failures) {
        fprintf(stderr, "%d check(s) failed\n", failures);
        return 1;
    }

    printf("Q sub-channel decoding: all checks passed\n");
    return 0;
}
