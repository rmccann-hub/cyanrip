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

/* Every value of the `Accurate stream:` line, and the parse of page 2Ah that
 * decides it. The read is a MODE SENSE (10) only a drive answers, so its
 * replies are built here byte by byte; the image arm is pinned by the
 * golden reference, which every image rip writes. */

#include <stdio.h>
#include <string.h>

#include "drive_caps.h"

static int fails = 0;

/* A MODE SENSE (10) reply: the 8-byte header with `bdlen` bytes of block
 * descriptors, then page 2Ah with `plen` bytes after its first two, byte 5
 * set to `byte5`. Returns the reply's length. */
static size_t reply(uint8_t *buf, size_t size, int bdlen, int plen, uint8_t byte5)
{
    memset(buf, 0, size);
    size_t page = 8 + bdlen;
    size_t len = page + 2 + plen;
    buf[0] = (len - 2) >> 8;
    buf[1] = (len - 2) & 0xff;
    buf[6] = bdlen >> 8;
    buf[7] = bdlen & 0xff;
    buf[page] = 0x2a;
    buf[page + 1] = plen;
    if (plen >= 4)
        buf[page + 5] = byte5;
    return len;
}

static void expect(const char *what, enum CripAccurateStream got,
                   enum CripAccurateStream want)
{
    if (got != want) {
        printf("FAIL: %s: got \"%s\", want \"%s\"\n", what,
               crip_accurate_stream_text(got), crip_accurate_stream_text(want));
        fails++;
    }
}

static void expect_text(enum CripAccurateStream s, const char *want)
{
    if (strcmp(crip_accurate_stream_text(s), want)) {
        printf("FAIL: value %i reads \"%s\", want \"%s\"\n", (int)s,
               crip_accurate_stream_text(s), want);
        fails++;
    }
}

/* `Speed:` and `C2 errors:`, every arm, the drive's among them, which no
 * image reaches: our round 36 lap 12 S11 (a) and (c) and round 37 lap 1 S8,
 * accepted by Platterpus's round 36 lap 13 S5 and round 37 lap 2 S6. */
static void expect_speed(int speed, int is_image, int failed, const char *want)
{
    char buf[64];
    const char *got = crip_speed_text(buf, sizeof(buf), speed, is_image, failed);
    if (strcmp(got, want)) {
        printf("FAIL: speed %i, image %i, failed %i reads \"%s\", want \"%s\"\n",
               speed, is_image, failed, got, want);
        fails++;
    }
}

static void expect_c2_feature(int is_image, int caps_failed, int c2, int feature_c2,
                              const char *want)
{
    const char *got = crip_c2_text(is_image, caps_failed, c2, feature_c2, 0);
    if (strcmp(got, want)) {
        printf("FAIL: image %i, caps failed %i, C2 %i, feature %i reads \"%s\", want \"%s\"\n",
               is_image, caps_failed, c2, feature_c2, got, want);
        fails++;
    }
}

/* Whatever the CD Read feature says (US-85), but where the page answered and
 * denies C2, which the feature then decides */
static void expect_c2(int is_image, int caps_failed, int c2, const char *want)
{
    expect_c2_feature(is_image, caps_failed, c2, 0, want);
    if (is_image || caps_failed || c2)
        expect_c2_feature(is_image, caps_failed, c2, 1, want);
}

/* `Tray lock:` (--lock-tray, our round 44 lap 3 S18): each arm, the drive's
 * among them, which no image reaches without a shim. `hex` is the sense
 * libcdio returned, or NULL. */
static void expect_tray(enum CripTrayLock state, enum CripSenseRead read,
                        const char *hex, const char *rc_text, const char *want)
{
    uint8_t sense[64];
    int n = 0;
    char buf[192];
    for (; hex && hex[0] && hex[1] && n < (int)sizeof(sense); hex += 2) {
        unsigned v;
        sscanf(hex, "%2x", &v);
        sense[n++] = (uint8_t)v;
    }
    const char *got = crip_tray_lock_text(buf, sizeof(buf), state, read,
                                          n ? sense : NULL, n, rc_text);
    if (strcmp(got, want)) {
        printf("FAIL: tray lock %i, sense %i reads \"%s\", want \"%s\"\n",
               state, read, got, want);
        fails++;
    }
}

/* `Drive speed:` (R41-2; our round 43 lap 1 S12, Platterpus's round 42
 * lap 2 S17). A reply of GET PERFORMANCE with `nb` descriptors, each a
 * start and an end in kB/s, at LBA 0 and 268706 as the BDR-209D gave them;
 * `asked` and `answered` as the record keeps them. */
static void expect_drive_speed(int is_image, int asked, int answered,
                               const uint32_t (*kb)[2], int nb, const char *want)
{
    static CripReply r;
    char buf[96];
    memset(&r, 0, sizeof(r));
    r.asked = asked;
    r.answered = answered;
    const int len = 8 + 16 * nb;
    r.bytes[3] = (uint8_t)(len - 4);
    r.bytes[2] = (uint8_t)((len - 4) >> 8);
    for (int i = 0; i < nb; i++) {
        uint8_t *d = r.bytes + 8 + 16 * i;
        const uint32_t v[4] = { 0, kb[i][0], 268706, kb[i][1] };
        for (int j = 0; j < 4; j++) {
            d[4 * j]     = (uint8_t)(v[j] >> 24);
            d[4 * j + 1] = (uint8_t)(v[j] >> 16);
            d[4 * j + 2] = (uint8_t)(v[j] >> 8);
            d[4 * j + 3] = (uint8_t)v[j];
        }
    }
    r.length = r.nb_bytes = answered ? len : 0;
    const char *got = crip_drive_speed_text(buf, sizeof(buf), is_image, &r);
    if (strcmp(got, want)) {
        printf("FAIL: drive speed, image %i, asked %i, answered %i, %i "
               "descriptor(s) reads \"%s\", want \"%s\"\n", is_image, asked,
               answered, nb, got, want);
        fails++;
    }
}

/* The drive's declarations kept for the record (drive_caps.h): a check
 * of what crip_feature_take() or crip_mode_page_take() kept. */
static void expect_taken(const char *what, int got, const CripDeclared *d,
                         int want, int length, const uint8_t *bytes, int nb)
{
    if (got != want || d->found != want || (want && (d->length != length ||
        d->nb_bytes != nb || memcmp(d->bytes, bytes, nb)))) {
        printf("FAIL: %s: returned %i, found %i, length %i, %i bytes kept; "
               "want %i, length %i, %i bytes\n", what, got, d->found,
               d->length, d->nb_bytes, want, length, nb);
        fails++;
    }
}

int main(void)
{
    uint8_t buf[256];
    size_t len;

    expect_speed(0, 0, 0, "default (drive not asked whether it can change speed)");
    expect_speed(0, 1, 0, "default (drive not asked whether it can change speed)");
    expect_speed(8, 0, 0, "8x asked of the drive, which reported no error");
    expect_speed(8, 0, 1, "default (setting 8x failed)");
    expect_speed(8, 1, 1, "default (disc image, 8x not applied)");
    expect_speed(48, 1, 0, "default (disc image, 48x not applied)");
    if (strcmp(crip_speed_at_exit_text(0),
               "best speed asked of the drive again, which reported no error") ||
        strcmp(crip_speed_at_exit_text(1),
               "asking the drive for its best speed again failed")) {
        printf("FAIL: Speed at exit: reads \"%s\" and \"%s\"\n",
               crip_speed_at_exit_text(0), crip_speed_at_exit_text(1));
        fails++;
    }
    expect_c2(0, 0, 1, "declared supported by drive (capabilities page), not used");
    expect_c2(0, 0, 0, "not declared by drive (capabilities page, not measured)");
    expect_c2_feature(0, 0, 0, 1, "declared supported by drive (CD Read feature, not the "
                      "capabilities page), not used");
    /* An image has no capabilities page: whatever libcdio's image driver
     * fills in, the line says so (on cdda.nrg it said "unsupported by
     * drive", where there is no drive) */
    expect_c2(1, 0, 0, "unknown (image)");
    expect_c2(1, 0, 1, "unknown (image)");
    /* ...unless the query failed, which decides first: tests/imagecap.c
     * reaches that arm through an image, and a failure is the stronger
     * fact (sc_drive_answers_as_answers, case (c)) */
    expect_c2(1, 1, 0, "unknown (capabilities query failed)");
    /* A failed query's words carry CDIO_DRIVE_CAP_ERROR alone, so the C2
     * bit cannot be set beside it; the failure decides either way */
    expect_c2(0, 1, 0, "unknown (capabilities query failed)");
    expect_c2(0, 1, 1, "unknown (capabilities query failed)");
    /* --read-c2 in effect (our round 44 lap 3 S17), whatever the page says */
    for (int k = 0; k < 8; k++)
        if (strcmp(crip_c2_text(0, k & 1, k >> 1 & 1, k >> 2, 1), "read with each "
                   "sector (--read-c2); positions in the --diagnostics record")) {
            printf("FAIL: --read-c2's C2 errors: reads \"%s\"\n",
                   crip_c2_text(0, k & 1, k >> 1 & 1, k >> 2, 1));
            fails++;
        }

    /* `Tray lock:`: held, an image, and a refusal with each sense form */
    expect_tray(CRIP_TRAY_LOCK_HELD, CRIP_SENSE_READ_NONE, NULL, NULL,
                "held by cyanrip (--lock-tray)");
    expect_tray(CRIP_TRAY_LOCK_IMAGE, CRIP_SENSE_READ_NONE, NULL, "driver unsupported",
                "not held: a disc image has no tray");
    /* Fixed format: ILLEGAL REQUEST, INVALID FIELD IN CDB (24h/00h) */
    expect_tray(CRIP_TRAY_LOCK_REFUSED, CRIP_SENSE_READ_PRESENT,
                "700005000000000a000000002400000000000000", "driver I/O error",
                "not held: the drive refused it (sense key 5h, ASC 24h, ASCQ 00h)");
    /* Descriptor format: NOT READY, MEDIUM NOT PRESENT (3Ah/01h) */
    expect_tray(CRIP_TRAY_LOCK_REFUSED, CRIP_SENSE_READ_PRESENT,
                "72023a0100000000", "driver I/O error",
                "not held: the drive refused it (sense key 2h, ASC 3Ah, ASCQ 01h)");
    /* Neither format, or too short to hold the three: the bytes */
    expect_tray(CRIP_TRAY_LOCK_REFUSED, CRIP_SENSE_READ_PRESENT,
                "7000050000", "driver I/O error",
                "not held: the drive refused it (sense 70 00 05 00 00)");
    expect_tray(CRIP_TRAY_LOCK_REFUSED, CRIP_SENSE_READ_NONE, NULL,
                "driver operation not permitted",
                "not held: libcdio returned \"driver operation not permitted\", with no sense data");
    expect_tray(CRIP_TRAY_LOCK_REFUSED, CRIP_SENSE_READ_NOT_ASKED, NULL, "driver I/O error",
                "not held: libcdio returned \"driver I/O error\" (sense data not read on this platform)");
    /* .38's write open under the flag (our round 45 lap 1 S9): its reason,
     * and libcdio's failure when cyanrip's own open for writing succeeded */
    expect_tray(CRIP_TRAY_LOCK_NO_WRITE_OPEN, CRIP_SENSE_READ_NONE, NULL, "Permission denied",
                "not held: opening the drive for writing failed (Permission denied), "
                "so the lock was not sent");
    expect_tray(CRIP_TRAY_LOCK_NO_WRITE_OPEN, CRIP_SENSE_READ_NONE, NULL, NULL,
                "not held: libcdio could not open the drive for writing, so the lock was not sent");

    /* `Drive speed:`, each form of our round 43 lap 1 S12 word for word.
     * The first is the BDR-209D's one descriptor, 1012 to 2469 kB/s, as
     * all 37 `.34` records of 2026-11-17 hold it (docs/OPEN-ITEMS.md
     * HW-12), which S12 gives as 5.7x to 14.0x. */
    const uint32_t bdr[1][2] = { { 1012, 2469 } };
    expect_drive_speed(0, 1, 1, bdr, 1,
                       "5.7x to 14.0x declared by drive (GET PERFORMANCE), not measured");
    /* One value: 8 x 176.4 = 1411.2, so 1411 and 1412 both print 8.0x */
    const uint32_t single[1][2] = { { 1411, 1411 } };
    expect_drive_speed(0, 1, 1, single, 1,
                       "8.0x declared by drive (GET PERFORMANCE), not measured");
    const uint32_t alike[1][2] = { { 1411, 1412 } };
    expect_drive_speed(0, 1, 1, alike, 1,
                       "8.0x declared by drive (GET PERFORMANCE), not measured");
    /* Several descriptors, which no drive has given (HW-12): the lowest and
     * highest of them all, whatever their order */
    const uint32_t several[2][2] = { { 1764, 2822 }, { 706, 1764 } };
    expect_drive_speed(0, 1, 1, several, 2,
                       "4.0x to 16.0x declared by drive (GET PERFORMANCE), not measured");
    expect_drive_speed(0, 1, 0, NULL, 0, "not declared (GET PERFORMANCE not answered)");
    expect_drive_speed(1, 0, 0, NULL, 0, "unknown (image)");
    /* The two forms S12 does not give, neither claiming more than happened */
    expect_drive_speed(0, 1, 1, NULL, 0,
                       "not declared (GET PERFORMANCE answered with no descriptor)");
    expect_drive_speed(0, 0, 0, NULL, 0, "unknown (GET PERFORMANCE not asked)");

    /* The four wordings, as round 32 lap 1 S19 proposed them */
    expect_text(CRIP_ACCURATE_STREAM_SUPPORTED,
                "declared supported by drive (capabilities page, not measured)");
    expect_text(CRIP_ACCURATE_STREAM_UNSUPPORTED, "declared unsupported by drive");
    expect_text(CRIP_ACCURATE_STREAM_UNREADABLE,
                "unknown (capabilities page not readable)");
    expect_text(CRIP_ACCURATE_STREAM_IMAGE, "unknown (image)");

    /* Byte 5 bit 1 alone decides it: every other bit of byte 5 is set in
     * the clear case, so a test of the wrong bit cannot pass */
    len = reply(buf, sizeof(buf), 0, 20, 0x02);
    expect("bit 1 set", crip_accurate_stream_parse(buf, len),
           CRIP_ACCURATE_STREAM_SUPPORTED);
    len = reply(buf, sizeof(buf), 0, 20, 0xfd);
    expect("bit 1 clear, the rest set", crip_accurate_stream_parse(buf, len),
           CRIP_ACCURATE_STREAM_UNSUPPORTED);

    /* The page code's top two bits are flags, not part of the code */
    len = reply(buf, sizeof(buf), 0, 20, 0x02);
    buf[8] |= 0x80;
    expect("PS bit set on the page code", crip_accurate_stream_parse(buf, len),
           CRIP_ACCURATE_STREAM_SUPPORTED);

    /* Block descriptors before the page are skipped, not read as a page: an
     * 8-byte descriptor whose first byte is 0x2a and whose sixth has bit 1
     * clear would read as an unsupported page */
    len = reply(buf, sizeof(buf), 8, 20, 0x02);
    buf[8] = 0x2a;
    buf[9] = 6;
    buf[13] = 0x00;
    expect("block descriptors skipped", crip_accurate_stream_parse(buf, len),
           CRIP_ACCURATE_STREAM_SUPPORTED);

    /* Page 2Ah after another page is found by walking the page lengths */
    memset(buf, 0, sizeof(buf));
    buf[8] = 0x01;            /* page 01h, 10 bytes */
    buf[9] = 10;
    buf[20] = 0x2a;           /* then page 2Ah */
    buf[21] = 20;
    buf[25] = 0x02;
    len = 20 + 2 + 20;
    buf[0] = (len - 2) >> 8;
    buf[1] = (len - 2) & 0xff;
    expect("page 2Ah after page 01h", crip_accurate_stream_parse(buf, len),
           CRIP_ACCURATE_STREAM_SUPPORTED);

    /* A reply with no page 2Ah: unknown, never unsupported */
    memset(buf, 0, sizeof(buf));
    buf[8] = 0x01;
    buf[9] = 10;
    len = 8 + 2 + 10;
    buf[1] = len - 2;
    expect("no page 2Ah", crip_accurate_stream_parse(buf, len),
           CRIP_ACCURATE_STREAM_UNREADABLE);

    /* A page too short to hold byte 5, and a reply cut off before it */
    len = reply(buf, sizeof(buf), 0, 3, 0x02);
    expect("page 2Ah of 3 bytes", crip_accurate_stream_parse(buf, len),
           CRIP_ACCURATE_STREAM_UNREADABLE);
    len = reply(buf, sizeof(buf), 0, 20, 0x02);
    expect("reply cut before byte 5", crip_accurate_stream_parse(buf, 8 + 5),
           CRIP_ACCURATE_STREAM_UNREADABLE);
    expect("reply holding byte 5 exactly", crip_accurate_stream_parse(buf, 8 + 6),
           CRIP_ACCURATE_STREAM_SUPPORTED);

    /* The header's own length bounds the read, even in a larger buffer: a
     * 2Ah page beyond it is not part of the reply */
    memset(buf, 0, sizeof(buf));
    buf[1] = 6;               /* the header and nothing else */
    buf[8] = 0x2a;
    buf[9] = 20;
    buf[13] = 0x02;
    expect("page beyond the declared length", crip_accurate_stream_parse(buf, sizeof(buf)),
           CRIP_ACCURATE_STREAM_UNREADABLE);

    /* Every value of the `Recordable:` line: the three CD profiles, one
     * that is not a CD's, and the two reasons there is no profile */
    {
        const struct { int profile; const char *want; } rec[] = {
            { 0x0008, "no, CD-ROM (drive's current profile)" },
            { 0x0009, "yes, CD-R (drive's current profile)" },
            { 0x000a, "yes, CD-RW (drive's current profile)" },
            { 0x0010, "unknown (profile 0x0010 is not a CD profile)" },
            { CRIP_PROFILE_UNREADABLE, "unknown (profile not readable)" },
            { CRIP_PROFILE_IMAGE, "unknown (image)" },
        };
        for (size_t i = 0; i < sizeof(rec)/sizeof(*rec); i++) {
            char got[128];
            crip_recordable_text(got, sizeof(got), rec[i].profile, NULL);
            if (strcmp(got, rec[i].want)) {
                printf("FAIL: profile %i reads \"%s\", want \"%s\"\n",
                       rec[i].profile, got, rec[i].want);
                fails++;
            }
        }
    }

    /* .39: a disc that answers an ATIP is recordable, whatever the drive's
     * profile says. The ATIP's Disc Type answers; the profile is named beside
     * it where it disagrees. Round 44's census disc 4, read by `.38` on
     * 2026-12-14, is the second row: CD-R by its ATIP, CD-ROM by the
     * BDR-209D's profile (docs/rig-2026-12-14-6366c07/, point 6; US-74).
     * Every reason must fit Platterpus's reader: one parenthetical of at
     * most 120 characters with none inside it
     * (platterpus@4eee661a:src/platterpus/parsers/cyanrip_log.py:279). */
    {
        const CripAtip cdr = { 0, { 97, 26, 66 }, { 79, 59, 71 } };
        const CripAtip cdrw = { 1, { 97, 26, 66 }, { 79, 59, 71 } };
        const struct { int profile; const CripAtip *atip; const char *want; } rec[] = {
            { 0x0009, &cdr, "yes, CD-R (drive's current profile and the disc's ATIP)" },
            { 0x0008, &cdr, "yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)" },
            { 0x000a, &cdr, "yes, CD-R (the disc's ATIP; the drive's current profile says CD-RW)" },
            { 0x000a, &cdrw, "yes, CD-RW (drive's current profile and the disc's ATIP)" },
            { 0x0009, &cdrw, "yes, CD-RW (the disc's ATIP; the drive's current profile says CD-R)" },
            { 0x0008, &cdrw, "yes, CD-RW (the disc's ATIP; the drive's current profile says CD-ROM)" },
            { CRIP_PROFILE_UNREADABLE, &cdr, "yes, CD-R (the disc's ATIP; the drive's current profile was not readable)" },
            { 0x0010, &cdrw, "yes, CD-RW (the disc's ATIP; the drive's current profile 0x0010 is not a CD profile)" },
        };
        for (size_t i = 0; i < sizeof(rec)/sizeof(*rec); i++) {
            char got[128];
            crip_recordable_text(got, sizeof(got), rec[i].profile, rec[i].atip);
            const char *open = strchr(got, '('), *close = strrchr(got, ')');
            if (strcmp(got, rec[i].want)) {
                printf("FAIL: profile %i with an ATIP reads \"%s\", want \"%s\"\n",
                       rec[i].profile, got, rec[i].want);
                fails++;
            } else if (!open || !close || close[1] || close - open - 1 > 120 ||
                       memchr(open + 1, '(', close - open - 1) || memchr(open + 1, ')', close - open - 1)) {
                printf("FAIL: \"%s\" is not one parenthetical of at most 120 characters\n", got);
                fails++;
            }
        }
    }

    /* .39, the whole decision the log makes, fed the BDR-209D's own replies
     * for round 44's census disc 4 from the record of 2026-12-15T10:01:31Z
     * (docs/rig-2026-12-14-6366c07/, ripperdiagnostics/): GET
     * CONFIGURATION's header, whose bytes 6-7 say CD-ROM, and the 28-byte
     * ATIP reply, which says CD-R. Each of that run's 80 logs printed the
     * line the no-ATIP arm gives; .39 prints the ATIP's answer. A pressed
     * disc's reply, a header declaring no descriptor, is no ATIP. */
    {
        static const uint8_t config[8] = { 0x00, 0x00, 0x01, 0xb0, 0x00, 0x00, 0x00, 0x08 };
        static const char hex[] = "001A0000D0009800611A42004F3B4700FFFFFF00FFFFFF00FFFFFF00";
        CripReply atip = { 1, 1, 28, 28, { 0 } };
        for (int i = 0; i < 28; i++) {
            unsigned v;
            sscanf(hex + 2 * i, "%2x", &v);
            atip.bytes[i] = (uint8_t)v;
        }
        const int profile = crip_current_profile_parse(config, sizeof(config));
        CripReply pressed = { 1, 1, 4, 4, { 0x00, 0x02, 0x00, 0x00 } };
        CripReply refused = atip;
        refused.answered = 0;
        const struct { const CripReply *r; const char *want; } rec[] = {
            { &atip, "yes, CD-R (the disc's ATIP; the drive's current profile says CD-ROM)" },
            { &refused, "no, CD-ROM (drive's current profile)" },
            { &pressed, "no, CD-ROM (drive's current profile)" },
            { NULL, "no, CD-ROM (drive's current profile)" },
        };
        for (size_t i = 0; i < sizeof(rec)/sizeof(*rec); i++) {
            char got[128];
            crip_recordable_value(got, sizeof(got), profile, rec[i].r);
            if (strcmp(got, rec[i].want)) {
                printf("FAIL: census disc 4's replies, case %zu, read \"%s\", want \"%s\"\n",
                       i, got, rec[i].want);
                fails++;
            }
        }
    }

    /* The current profile comes from the feature header's bytes 6-7. The
     * reply below is shaped as a BD drive lists its profiles, highest first,
     * CD-ROM last and current: libcdio's mmc_get_disctype() stops one
     * descriptor short of the list's end and returns its 0xffff placeholder
     * for it, which is what the rig's BDR-209D printed in round 36's runs.
     * The header says 0x0008 whatever the list holds. */
    {
        const uint16_t listed[] = { 0x0043, 0x0042, 0x0041, 0x0040, 0x0010,
                                    0x000a, 0x0009, 0x0008 };
        const size_t n = sizeof(listed)/sizeof(*listed);
        memset(buf, 0, sizeof(buf));
        const size_t conf_len = 8 + 4 + 4*n;   /* header, feature 0, its list */
        buf[3] = conf_len - 4;
        buf[6] = 0x00;
        buf[7] = 0x08;
        buf[8 + 3] = 4*n;                       /* feature 0's additional length */
        for (size_t i = 0; i < n; i++) {
            buf[12 + 4*i] = listed[i] >> 8;
            buf[12 + 4*i + 1] = listed[i] & 0xff;
            buf[12 + 4*i + 2] = i == n - 1;     /* the current bit */
        }

        /* libcdio's search, as mmc_hl_cmds.c has it at 68ea374, on the same
         * reply: shows the defect the header parse is not subject to */
        int libcdio = 0xffff;
        const uint8_t *p = buf + 8, *q = p + 4;
        while (libcdio == 0xffff && q < p + p[3]) {
            if (q[2] & 0x01)
                libcdio = q[0] << 8 | q[1];
            q += 4;
        }

        const struct { const char *what; int got, want; } prof[] = {
            { "libcdio's search, CD-ROM listed last", libcdio, 0xffff },
            { "header, CD-ROM current", crip_current_profile_parse(buf, conf_len), 0x0008 },
            { "header alone", crip_current_profile_parse(buf, 8), 0x0008 },
            { "reply shorter than the header", crip_current_profile_parse(buf, 7),
              CRIP_PROFILE_UNREADABLE },
            { "NULL reply", crip_current_profile_parse(NULL, 0), CRIP_PROFILE_UNREADABLE },
        };
        for (size_t i = 0; i < sizeof(prof)/sizeof(*prof); i++) {
            if (prof[i].got != prof[i].want) {
                printf("FAIL: %s: profile 0x%04x, want 0x%04x\n", prof[i].what,
                       (unsigned)prof[i].got & 0xffff, (unsigned)prof[i].want & 0xffff);
                fails++;
            }
        }

        /* A header declaring fewer bytes than its own holds no profile */
        buf[3] = 3;
        if (crip_current_profile_parse(buf, conf_len) != CRIP_PROFILE_UNREADABLE) {
            printf("FAIL: a header declaring 3 bytes still gave a profile\n");
            fails++;
        }

        /* A CD-R current, the header's other value */
        buf[3] = conf_len - 4;
        buf[7] = 0x09;
        if (crip_current_profile_parse(buf, conf_len) != 0x0009) {
            printf("FAIL: header naming CD-R did not give 0x0009\n");
            fails++;
        }
    }

    /* No reply at all */
    expect("NULL", crip_accurate_stream_parse(NULL, 0), CRIP_ACCURATE_STREAM_UNREADABLE);
    expect("shorter than the header", crip_accurate_stream_parse(buf, 7),
           CRIP_ACCURATE_STREAM_UNREADABLE);

    /* The CD Read feature, GET CONFIGURATION 001Eh, found by walking the
     * descriptors: 0000h (profile list, 8 bytes), then 001Eh (8 bytes) with
     * DAP and C2 Flags set; the walk must skip the first by its own length */
    {
        uint8_t c[64] = { 0 }, want[8] = { 0x00, 0x1e, 0x09, 0x04, 0x82, 0, 0, 0 };
        CripDeclared d = { 0 };
        c[3] = 8 + 12 + 8 - 4;
        c[7] = 0x08;                         /* current profile: CD-ROM */
        c[8 + 3] = 8;                        /* 0000h, 4 + 8 bytes */
        memcpy(c + 8 + 12, want, sizeof(want));
        expect_taken("feature 001Eh after 0000h",
                     crip_feature_take(c, sizeof(c), CRIP_FEATURE_CD_READ, &d), &d,
                     1, 8, want, 8);
        memset(&d, 0, sizeof(d));
        expect_taken("feature 001Eh beyond the declared length",
                     crip_feature_take(c, 8 + 12 + 4, CRIP_FEATURE_CD_READ, &d), &d,
                     0, 0, NULL, 0);

        /* Its C2 Flags bit, in the descriptor above and in the two either side
         * of the BDR-209D's, 001E090403000000 (its record of 2026-12-26):
         * CD-Text alone, the drive's own, and nothing without the feature */
        const struct { uint8_t byte4; int answered, len, want; } c2[] = {
            { 0x82, 1, 28, 1 }, { 0x03, 1, 28, 1 }, { 0x02, 1, 28, 1 }, { 0x01, 1, 28, 0 },
            { 0x81, 1, 28, 0 }, { 0x03, 0, 28, 0 }, { 0x03, 1, 24, 0 },
        };
        for (size_t i = 0; i < sizeof(c2) / sizeof(c2[0]); i++) {
            CripReply r = { .answered = c2[i].answered, .nb_bytes = c2[i].len };
            memcpy(r.bytes, c, sizeof(c));
            r.bytes[8 + 12 + 4] = c2[i].byte4;
            if (crip_c2_feature(&r) != c2[i].want) {
                printf("FAIL: C2 Flags of byte %02X, answered %i, %i bytes: %i, want %i\n",
                       c2[i].byte4, c2[i].answered, c2[i].len, crip_c2_feature(&r), c2[i].want);
                fails++;
            }
        }
        memset(&d, 0, sizeof(d));
        c[3] = 8 + 12 - 4;                   /* the header ends before it */
        expect_taken("feature 001Eh past the header's length",
                     crip_feature_take(c, sizeof(c), CRIP_FEATURE_CD_READ, &d), &d,
                     0, 0, NULL, 0);
        memset(&d, 0, sizeof(d));
        expect_taken("no reply", crip_feature_take(NULL, 0, CRIP_FEATURE_CD_READ, &d),
                     &d, 0, 0, NULL, 0);
    }

    /* The whole length each reply declares in its own header, read from the
     * header's own bytes and never from the buffer's size */
    {
        uint8_t r[8] = { 0 };
        const struct { enum CripReplyKind kind; uint8_t b[4]; size_t len, want;
                       const char *what; } lens[] = {
            { CRIP_REPLY_INQUIRY, { 0, 0, 0, 0 }, 8, 5, "INQUIRY, additional length 0" },
            { CRIP_REPLY_INQUIRY, { 0x12, 0x34, 0x56, 0x78 }, 4, 0, "INQUIRY cut before byte 4" },
            { CRIP_REPLY_CONFIGURATION, { 0x00, 0x01, 0x02, 0x03 }, 8, 0x010203 + 4,
              "GET CONFIGURATION, all four length bytes" },
            { CRIP_REPLY_CONFIGURATION, { 0x00, 0x01, 0x02, 0x03 }, 3, 0,
              "GET CONFIGURATION cut before byte 3" },
            { CRIP_REPLY_MODE_SENSE_10, { 0x01, 0x02, 0xff, 0xff }, 8, 0x0102 + 2,
              "MODE SENSE (10), two length bytes only" },
            { CRIP_REPLY_MODE_SENSE_10, { 0x01, 0x02 }, 1, 0,
              "MODE SENSE (10) cut before byte 1" },
        };
        for (size_t k = 0; k < sizeof(lens)/sizeof(*lens); k++) {
            memset(r, 0, sizeof(r));
            memcpy(r, lens[k].b, 4);
            size_t got = crip_reply_length(lens[k].kind, r, lens[k].len);
            if (got != lens[k].want) {
                printf("FAIL: %s: length %zu, want %zu\n", lens[k].what, got, lens[k].want);
                fails++;
            }
        }
        memset(r, 0, sizeof(r));
        r[4] = 91;                           /* additional length: a 96-byte INQUIRY */
        if (crip_reply_length(CRIP_REPLY_INQUIRY, r, 8) != 96) {
            printf("FAIL: INQUIRY of additional length 91 is not 96 bytes long\n");
            fails++;
        }
        if (crip_reply_length(CRIP_REPLY_INQUIRY, NULL, 8) != 0) {
            printf("FAIL: no reply has a length\n");
            fails++;
        }
        if (crip_reply_length(CRIP_REPLY_FIXED, r, 256) != 256) {
            printf("FAIL: a reply with no header is the length asked\n");
            fails++;
        }
    }

    /* --read-vendor-settings: the table row an INQUIRY's vendor names, by
     * exact match on bytes 8 to 15 less their padding, and nothing for any
     * other drive or a reply too short to name one */
    {
        static const uint8_t f4[10] = { 0x3c, 0x02, 0xf4, 0, 0, 0, 0, 0x01, 0, 0 };
        const struct { const char *vendor; size_t len; int match; const char *what; } v[] = {
            { "PIONEER ", 36, 1, "PIONEER, space-padded" },
            { "PIONEER\0", 36, 1, "PIONEER, NUL-padded" },
            { "PIONEER ", 16, 1, "a reply just long enough" },
            { "PIONEER ", 15, 0, "a reply too short to hold the vendor" },
            { "PIONEERX", 36, 0, "a longer vendor that starts the same" },
            { "PIONEE  ", 36, 0, "a shorter vendor" },
            { "pioneer ", 36, 0, "another case" },
            { "PLEXTOR ", 36, 0, "another vendor" },
            { "        ", 36, 0, "no vendor" },
        };
        for (size_t i = 0; i < sizeof(v) / sizeof(v[0]); i++) {
            uint8_t inq[36] = { 0x05, 0x80, 0x00, 0x32, 31 };
            memcpy(inq + 8, v[i].vendor, 8);
            memcpy(inq + 16, "BD-RW   BDR-209D", 16);
            const CripVendorQuery *q = crip_vendor_query_for(inq, v[i].len);
            if (!!q != v[i].match) {
                printf("FAIL: vendor table, %s: %s\n", v[i].what,
                       q ? "a row matched" : "no row matched");
                fails++;
            }
        }
        if (crip_vendor_query_for(NULL, 36)) {
            printf("FAIL: vendor table: no reply matched a row\n");
            fails++;
        }
        uint8_t inq[36] = { 0 };
        memcpy(inq + 8, "PIONEER ", 8);
        const CripVendorQuery *q = crip_vendor_query_for(inq, sizeof(inq));
        if (!q || strcmp(q->id, "pioneer-f4") || memcmp(q->cdb, f4, sizeof(f4)) ||
            q->alloc != 256 || !strstr(q->source, "pioneer-optical@d2cbbf2")) {
            printf("FAIL: Pioneer's row is not READ BUFFER mode 02h buffer F4h for 256 bytes, cited\n");
            fails++;
        }
        if (q && q->cdb[0] != 0x3c) {
            printf("FAIL: Pioneer's row is not a READ BUFFER\n");
            fails++;
        }
    }

    /* Pioneer's settings block, decoded as pioneer-optical decodes it: the
     * shape check first, then byte 9's support, then bytes 4 and 5's mode
     * only where supported */
    {
        const struct { int b0, b1, tail_ff, b4, b5, b9; size_t len; int valid;
                       enum CripTriState sup; const char *mode; const char *what; } c[] = {
            { 1, 0, 1, 1, 8,   1, 256, 1, CRIP_YES, "master", "Master" },
            { 1, 0, 1, 0, 0,   1, 256, 1, CRIP_YES, "standard", "Standard" },
            { 1, 0, 1, 0, 77,  1, 256, 1, CRIP_YES, "standard", "Standard, byte 5 not read" },
            { 1, 0, 1, 1, 254, 1, 256, 1, CRIP_YES, "perfect", "Perfect" },
            { 1, 0, 1, 1, 7,   1, 256, 1, CRIP_YES, NULL, "an unknown level" },
            { 1, 0, 1, 255, 0, 1, 256, 1, CRIP_YES, NULL, "mode not reported" },
            { 1, 0, 1, 2, 8,   1, 256, 1, CRIP_YES, NULL, "an unknown mode byte" },
            { 1, 0, 1, 1, 8,   0, 256, 1, CRIP_NO, NULL, "unsupported, mode not read" },
            { 1, 0, 1, 1, 8,   2, 256, 1, CRIP_UNDETERMINED, NULL, "support byte 2" },
            { 1, 0, 1, 1, 8, 255, 256, 1, CRIP_UNDETERMINED, NULL, "support byte FFh" },
            { 255, 255, 0, 1, 8, 1, 256, 1, CRIP_YES, "master", "the sentinel prefix" },
            { 0, 1, 1, 1, 8,   1, 256, 1, CRIP_YES, "master", "feature flags 0 and 1" },
            { 1, 0, 0, 1, 8,   1, 256, 0, CRIP_UNDETERMINED, NULL, "bytes 11 to 14 not FFh" },
            { 2, 0, 1, 1, 8,   1, 256, 0, CRIP_UNDETERMINED, NULL, "byte 0 not a flag" },
            { 1, 3, 1, 1, 8,   1, 256, 0, CRIP_UNDETERMINED, NULL, "byte 1 not a flag" },
            { 1, 0, 1, 1, 8,   1, 255, 0, CRIP_UNDETERMINED, NULL, "a block one byte short" },
            { 0, 0, 0, 0, 0,   0, 256, 0, CRIP_UNDETERMINED, NULL, "a zero-filled buffer" },
        };
        for (size_t i = 0; i < sizeof(c) / sizeof(c[0]); i++) {
            uint8_t b[256];
            memset(b, 0x5a, sizeof(b));
            if (!strcmp(c[i].what, "a zero-filled buffer"))
                memset(b, 0, sizeof(b));
            b[0] = c[i].b0; b[1] = c[i].b1;
            if (c[i].tail_ff)
                memset(b + 11, 0xff, 4);
            b[4] = c[i].b4; b[5] = c[i].b5; b[9] = c[i].b9;
            CripPureRead p;
            crip_pioneer_f4_decode(b, c[i].len, &p);
            const int mode_ok = c[i].mode ? p.mode && !strcmp(p.mode, c[i].mode) : !p.mode;
            if (p.block_valid != c[i].valid || p.supported != c[i].sup || !mode_ok) {
                printf("FAIL: F4h block, %s: valid %i support %i mode %s\n", c[i].what,
                       p.block_valid, (int)p.supported, p.mode ? p.mode : "(none)");
                fails++;
            }
        }
        uint8_t one[256];
        memset(one, 0x5a, sizeof(one));
        one[0] = 1; one[1] = 0; one[4] = 1; one[5] = 8; one[9] = 1;
        for (int k = 11; k <= 14; k++) {
            memset(one + 11, 0xff, 4);
            one[k] = 0x5a;
            CripPureRead p1;
            crip_pioneer_f4_decode(one, sizeof(one), &p1);
            if (p1.block_valid) {
                printf("FAIL: F4h block, byte %i alone not FFh: read as state\n", k);
                fails++;
            }
        }
        uint8_t ff[256];
        memset(ff, 0xff, sizeof(ff));
        CripPureRead p;
        crip_pioneer_f4_decode(ff, sizeof(ff), &p);
        if (p.block_valid || p.supported != CRIP_UNDETERMINED || p.mode) {
            printf("FAIL: F4h block, every byte FFh: read as state\n");
            fails++;
        }
        crip_pioneer_f4_decode(NULL, 256, &p);
        if (p.block_valid || p.supported != CRIP_UNDETERMINED || p.mode) {
            printf("FAIL: F4h block, no reply: read as state\n");
            fails++;
        }
    }

    /* GET PERFORMANCE's nominal read performance (drive_caps.h). A reply is
     * the 8-byte header, bytes 0-3 the length after them, then 16-byte
     * descriptors; only a drive answers, so each shape is built here. */
    {
        uint8_t r[8 + 3 * 16];
        memset(r, 0, sizeof(r));
        r[3] = 4 + 2 * 16;                        /* two descriptors declared */
        const uint8_t d0[16] = { 0, 0, 0, 0,       0, 0, 0x05, 0x83,   /* 0, 1411 kB/s */
                                 0, 0x05, 0x2b, 0x0f, 0, 0, 0x0c, 0x3c }; /* 338703, 3132 */
        memcpy(r + 8, d0, 16);
        memcpy(r + 24, d0, 16);
        r[24 + 7] = 0x84;                          /* the second differs */
        memset(r + 40, 0xee, 16);                  /* past what is declared */
        CripPerformance d[4];
        memset(d, 0, sizeof(d));
        int n = crip_performance_take(r, sizeof(r), d, 4);
        if (n != 2 || d[0].start_lba != 0 || d[0].start_kb_per_s != 1411 ||
            d[0].end_lba != 338703 || d[0].end_kb_per_s != 3132 ||
            d[1].start_kb_per_s != 1412) {
            printf("FAIL: GET PERFORMANCE, two declared: %i, %u %u %u %u, %u\n", n,
                   d[0].start_lba, d[0].start_kb_per_s, d[0].end_lba,
                   d[0].end_kb_per_s, d[1].start_kb_per_s);
            fails++;
        }
        if (crip_reply_length(CRIP_REPLY_PERFORMANCE, r, sizeof(r)) != 40) {
            printf("FAIL: GET PERFORMANCE's length is not bytes 0-3 plus 4\n");
            fails++;
        }
        /* More whole than asked for: counted, at most `max` copied */
        memset(d, 0, sizeof(d));
        n = crip_performance_take(r, sizeof(r), d, 1);
        if (n != 2 || d[0].start_kb_per_s != 1411 || d[1].start_kb_per_s != 0) {
            printf("FAIL: GET PERFORMANCE, max 1: %i, %u, %u\n", n,
                   d[0].start_kb_per_s, d[1].start_kb_per_s);
            fails++;
        }
        /* Declared longer than returned: only whole descriptors kept */
        n = crip_performance_take(r, 8 + 16 + 5, d, 4);
        if (n != 1) {
            printf("FAIL: GET PERFORMANCE, cut inside the second: %i\n", n);
            fails++;
        }
        /* No descriptors, and a header alone */
        r[3] = 4;
        if ((n = crip_performance_take(r, sizeof(r), d, 4)) != 0) {
            printf("FAIL: GET PERFORMANCE, none declared: %i\n", n);
            fails++;
        }
        if ((n = crip_performance_take(r, 7, d, 4)) != -1 ||
            (n = crip_performance_take(NULL, 64, d, 4)) != -1) {
            printf("FAIL: GET PERFORMANCE, no header read as a reply: %i\n", n);
            fails++;
        }
    }

    /* .38 (our round 45 lap 1 S11 and S13): the ATIP, read only as far as
     * its header declares and only whole */
    {
        CripAtip a;
        uint8_t atip[16] = { 0x00, 0x0e, 0, 0, 0x80, 0x00, 0x80, 0x00,
                             97, 34, 23, 0, 79, 59, 74, 0 };
        if (!crip_atip_decode(atip, sizeof(atip), &a) || a.cd_rw ||
            a.lead_in[0] != 97 || a.lead_in[1] != 34 || a.lead_in[2] != 23 ||
            a.last_lead_out[0] != 79 || a.last_lead_out[1] != 59 || a.last_lead_out[2] != 74) {
            printf("FAIL: ATIP, a CD-R's not read as given\n");
            fails++;
        }
        atip[6] = 0xc0;
        if (!crip_atip_decode(atip, sizeof(atip), &a) || !a.cd_rw) {
            printf("FAIL: ATIP, Disc Type 1 not read as a CD-RW\n");
            fails++;
        }
        if (crip_atip_decode(atip, 14, &a) || crip_atip_decode(NULL, 16, &a)) {
            printf("FAIL: ATIP, a reply without the last lead-out's frame read as one\n");
            fails++;
        }
        atip[1] = 0x0c;  /* the header declares 14 bytes of the 16 held */
        if (crip_atip_decode(atip, sizeof(atip), &a)) {
            printf("FAIL: ATIP, read past what its header declares\n");
            fails++;
        }
    }
    /* The Temperature log page: parameter 0000h's degrees, FFh for none */
    {
        uint8_t page[16] = { 0x0d, 0x00, 0x00, 0x0c,
                             0x00, 0x00, 0x03, 0x02, 0x00, 42,
                             0x00, 0x01, 0x03, 0x02, 0x00, 60 };
        int c;
        if ((c = crip_log_temperature(page, sizeof(page))) != 42) {
            printf("FAIL: temperature: %i, want 42\n", c);
            fails++;
        }
        page[9] = 0xff;
        if ((c = crip_log_temperature(page, sizeof(page))) != -1) {
            printf("FAIL: temperature: FFh read as %i, want none\n", c);
            fails++;
        }
        /* the reference temperature first, then the temperature */
        const uint8_t swapped[16] = { 0x0d, 0x00, 0x00, 0x0c,
                                      0x00, 0x01, 0x03, 0x02, 0x00, 60,
                                      0x00, 0x00, 0x03, 0x02, 0x00, 37 };
        if ((c = crip_log_temperature(swapped, sizeof(swapped))) != 37) {
            printf("FAIL: temperature, after the reference: %i, want 37\n", c);
            fails++;
        }
        page[9] = 42;
        page[0] = 0x0c;
        if ((c = crip_log_temperature(page, sizeof(page))) != -1) {
            printf("FAIL: temperature read from page 0Ch: %i\n", c);
            fails++;
        }
        page[0] = 0x0d;
        page[7] = 0x20;  /* a parameter longer than the page */
        if ((c = crip_log_temperature(page, sizeof(page))) != -1) {
            printf("FAIL: temperature read from a parameter past the page: %i\n", c);
            fails++;
        }
        const uint8_t ref_only[10] = { 0x0d, 0x00, 0x00, 0x06,
                                       0x00, 0x01, 0x03, 0x02, 0x00, 60 };
        if ((c = crip_log_temperature(ref_only, sizeof(ref_only))) != -1 ||
            (c = crip_log_temperature(NULL, 16)) != -1) {
            printf("FAIL: temperature without parameter 0000h: %i\n", c);
            fails++;
        }
    }
    /* The power state: MMC's four names, and nothing for any other reply */
    {
        static const char *const want[] = { NULL, "active", "idle", "standby", "sleep", NULL };
        uint8_t ev[8] = { 0x00, 0x06, 0x02, 0x04, 0x00, 0x00, 0x00, 0x00 };
        for (int s = 0; s < 6; s++) {
            ev[5] = (uint8_t)s;
            const char *got = crip_power_status(ev, sizeof(ev));
            if ((got || want[s]) && (!got || !want[s] || strcmp(got, want[s]))) {
                printf("FAIL: power status %i reads %s\n", s, got ? got : "(none)");
                fails++;
            }
        }
        ev[5] = 1;
        ev[2] = 0x82;  /* NEA: no class asked for is supported */
        if (crip_power_status(ev, sizeof(ev))) {
            printf("FAIL: power status read with NEA set\n");
            fails++;
        }
        ev[2] = 0x04;  /* the media class's descriptor */
        if (crip_power_status(ev, sizeof(ev)) || crip_power_status(ev, 5)) {
            printf("FAIL: power status read from another class or a short reply\n");
            fails++;
        }
    }
    /* `Lock at exit:` (.40): the rig's own page 2Ah, at the open and at the
     * exit of the rip whose tray a person's press opened (2026-12-19,
     * cyanrip-diagnostics-20261219T162417Z.json), whose byte 6 went 2Bh to
     * 29h; the page after another; a reply without that byte, or without the
     * page; and each value of the line */
    {
        static const uint8_t opened[] = {
            0x00, 0x4a, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x2a, 0x42, 0x3f, 0x17,
            0xf1, 0x63, 0x29, 0x23, 0x56, 0x90, 0x01, 0x00, 0x0f, 0xa0, 0x56, 0x90,
        };
        uint8_t at_open[sizeof(opened)], shorter[sizeof(opened)], after[40] = { 0 };
        memcpy(at_open, opened, sizeof(opened));
        at_open[14] = 0x2b;
        memcpy(shorter, opened, sizeof(opened));
        shorter[1] = 12;             /* the header declares bytes 0 to 13 only */
        after[1] = 38;
        after[8] = 0x01;             /* page 01h, 10 bytes, then page 2Ah */
        after[9] = 10;
        after[14] = 0x02;            /* where byte 6 of the first page would be */
        after[20] = 0x2a;
        after[21] = 18;
        const struct { const char *what; const uint8_t *buf; size_t len;
                       enum CripLockAtExit want; } cases[] = {
            { "the rig's page at the open", at_open, sizeof(at_open), CRIP_LOCK_EXIT_HELD },
            { "the rig's page at exit", opened, sizeof(opened), CRIP_LOCK_EXIT_NOT_HELD },
            { "page 2Ah after page 01h", after, sizeof(after), CRIP_LOCK_EXIT_NOT_HELD },
            { "a reply ending before byte 6", shorter, sizeof(shorter), CRIP_LOCK_EXIT_NO_BIT },
            { "a reply of the header alone", opened, 8, CRIP_LOCK_EXIT_NO_BIT },
            { "no reply", NULL, 0, CRIP_LOCK_EXIT_NO_BIT },
        };
        for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
            const enum CripLockAtExit got = crip_lock_at_exit_parse(cases[i].buf, cases[i].len);
            if (got != cases[i].want) {
                printf("FAIL: lock at exit, %s: got \"%s\", want \"%s\"\n", cases[i].what,
                       crip_lock_at_exit_text(got), crip_lock_at_exit_text(cases[i].want));
                fails++;
            }
        }
        const struct { enum CripLockAtExit s; const char *want; } texts[] = {
            { CRIP_LOCK_EXIT_HELD,
              "held (the drive's lock state, read before cyanrip released it)" },
            { CRIP_LOCK_EXIT_NOT_HELD,
              "NOT held (the drive's lock state read unlocked before cyanrip released it)" },
            { CRIP_LOCK_EXIT_NO_BIT,
              "not read (the drive's page 2Ah came back without its lock state)" },
            { CRIP_LOCK_EXIT_NOT_ANSWERED,
              "not read (the drive did not answer MODE SENSE for page 2Ah)" },
            { CRIP_LOCK_EXIT_SIGNAL, "not read (the run was stopped by a signal)" },
            { CRIP_LOCK_EXIT_NOT_ASKED, "not read (the drive was not asked)" },
        };
        for (size_t i = 0; i < sizeof(texts) / sizeof(texts[0]); i++) {
            if (strcmp(crip_lock_at_exit_text(texts[i].s), texts[i].want)) {
                printf("FAIL: lock at exit text %zu reads \"%s\", want \"%s\"\n", i,
                       crip_lock_at_exit_text(texts[i].s), texts[i].want);
                fails++;
            }
        }
    }
    /* `Disc stop:`, each arm (Platterpus's round 45 lap 2 S11) */
    {
        char line[192];
        const uint8_t fixed[20] = { 0x70, 0, 0x05, 0, 0, 0, 0, 0x0a, 0, 0, 0, 0, 0x24, 0x00 };
        const struct { enum CripStopDisc s; enum CripSenseRead r; const uint8_t *sense;
                       int len; const char *rc; const char *want; } cases[] = {
            { CRIP_STOP_DISC_ACCEPTED, CRIP_SENSE_READ_NONE, NULL, 0, NULL,
              "sent at exit and accepted by the drive, without waiting for the disc to stop" },
            { CRIP_STOP_DISC_IMAGE, CRIP_SENSE_READ_NONE, NULL, 0, NULL,
              "not sent: a disc image has no disc to stop" },
            { CRIP_STOP_DISC_SIGNAL, CRIP_SENSE_READ_NONE, NULL, 0, NULL,
              "not sent: the run was stopped by a signal" },
            { CRIP_STOP_DISC_REFUSED, CRIP_SENSE_READ_PRESENT, fixed, 20, "driver I/O error",
              "sent at exit and refused by the drive (sense key 5h, ASC 24h, ASCQ 00h)" },
            { CRIP_STOP_DISC_REFUSED, CRIP_SENSE_READ_NONE, NULL, 0, "driver I/O error",
              "sent at exit; libcdio returned \"driver I/O error\", with no sense data" },
            { CRIP_STOP_DISC_REFUSED, CRIP_SENSE_READ_NOT_ASKED, NULL, 0, "driver I/O error",
              "sent at exit; libcdio returned \"driver I/O error\" (sense data not read on this platform)" },
        };
        for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
            const char *got = crip_stop_disc_text(line, sizeof(line), cases[i].s, cases[i].r,
                                                  cases[i].sense, cases[i].len, cases[i].rc);
            if (strcmp(got, cases[i].want)) {
                printf("FAIL: Disc stop %zu reads \"%s\", want \"%s\"\n", i, got, cases[i].want);
                fails++;
            }
        }
    }

    /* The stop for a read answered with no disc present (US-83): only sense
     * key 2 with ASC 3Ah, in either of SPC's formats, the tray named where
     * the ASCQ names it, and every near miss left alone */
    {
        const struct { uint8_t sense[18]; int len, want; const char *tray; } cases[] = {
            { { 0x70, 0, 0x02, 0, 0, 0, 0, 0x0a, 0, 0, 0, 0, 0x3a, 0x02 }, 18, 2, ", tray open" },
            { { 0xf0, 0, 0x02, 0, 0, 0, 0, 0x0a, 0, 0, 0, 0, 0x3a, 0x01 }, 18, 1, ", tray closed" },
            { { 0x72, 0x02, 0x3a, 0x00 }, 8, 0, "" },
            { { 0x70, 0, 0x02, 0, 0, 0, 0, 0x0a, 0, 0, 0, 0, 0x04, 0x01 }, 18, -1, "" }, /* becoming ready */
            { { 0x70, 0, 0x06, 0, 0, 0, 0, 0x0a, 0, 0, 0, 0, 0x28, 0x00 }, 18, -1, "" }, /* medium changed */
            { { 0x70, 0, 0x03, 0, 0, 0, 0, 0x0a, 0, 0, 0, 0, 0x11, 0x00 }, 18, -1, "" }, /* unrecovered read */
            { { 0x70, 0, 0x05, 0, 0, 0, 0, 0x0a, 0, 0, 0, 0, 0x3a, 0x02 }, 18, -1, "" }, /* another key */
            { { 0x70, 0, 0x02, 0, 0, 0, 0, 0x0a, 0, 0, 0, 0, 0x3a, 0x02 }, 13, -1, "" }, /* cut short */
            { { 0 }, 0, -1, "" },
        };
        for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
            const int got = crip_no_disc_ascq(cases[i].sense, cases[i].len);
            if (got != cases[i].want || strcmp(crip_no_disc_tray(got), cases[i].tray)) {
                printf("FAIL: no disc %zu gives %i \"%s\", want %i \"%s\"\n", i, got,
                       crip_no_disc_tray(got), cases[i].want, cases[i].tray);
                fails++;
            }
        }
    }

    if (fails)
        printf("%i check(s) failed\n", fails);
    else
        printf("accurate stream, recordable, the declarations kept, the vendor table, the read performance, the ATIP, temperature, power state, lock at exit and disc stop: every wording and parse pinned\n");
    return !!fails;
}
