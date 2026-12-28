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

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <libavutil/attributes.h>

#include "drive_caps.h"

#define MODE_HEADER_10   8    /* MODE SENSE (10) parameter header */
#define CAPS_PAGE        0x2a
#define CAPS_STREAM_BYTE 5    /* byte 5 of page 2Ah... */
#define CAPS_STREAM_BIT  0x02 /* ...bit 1, CD-DA Stream is Accurate */
#define CAPS_LOCK_BYTE   6    /* byte 6... */
#define CAPS_LOCK_BIT    0x02 /* ...bit 1, Lock State: the tray is locked */

/* Byte `at` of page 2Ah in a MODE SENSE (10) reply, or -1 where the reply is
 * too short to hold it or holds no such page */
static int caps_page_byte(const uint8_t *buf, size_t len, size_t at)
{
    if (!buf || len < MODE_HEADER_10)
        return -1;

    /* Bytes 0-1 are the length of what follows them; a reply can be cut
     * short by the allocation length, so read no further than either. */
    size_t data = ((size_t)buf[0] << 8 | buf[1]) + 2;
    if (data < len)
        len = data;

    /* Bytes 6-7 are the length of the block descriptors before the pages.
     * Drives send none for page 2Ah, but a reply that declares some is read
     * past them rather than taken as a page. */
    size_t off = MODE_HEADER_10 + ((size_t)buf[6] << 8 | buf[7]);

    while (off + 2 <= len) {
        const uint8_t code = buf[off] & 0x3f;
        const size_t plen = buf[off + 1];
        if (code == CAPS_PAGE) {
            if (plen < at - 1 || off + at >= len)
                return -1;
            return buf[off + at];
        }
        off += plen + 2;
    }

    return -1;
}

enum CripAccurateStream crip_accurate_stream_parse(const uint8_t *buf, size_t len)
{
    const int b = caps_page_byte(buf, len, CAPS_STREAM_BYTE);
    if (b < 0)
        return CRIP_ACCURATE_STREAM_UNREADABLE;
    return b & CAPS_STREAM_BIT ? CRIP_ACCURATE_STREAM_SUPPORTED :
                                 CRIP_ACCURATE_STREAM_UNSUPPORTED;
}

enum CripLockAtExit crip_lock_at_exit_parse(const uint8_t *buf, size_t len)
{
    const int b = caps_page_byte(buf, len, CAPS_LOCK_BYTE);
    if (b < 0)
        return CRIP_LOCK_EXIT_NO_BIT;
    return b & CAPS_LOCK_BIT ? CRIP_LOCK_EXIT_HELD : CRIP_LOCK_EXIT_NOT_HELD;
}

const char *crip_lock_at_exit_text(enum CripLockAtExit s)
{
    switch (s) {
    case CRIP_LOCK_EXIT_HELD:
        return "held (the drive's lock state, read before cyanrip released it)";
    case CRIP_LOCK_EXIT_NOT_HELD:
        return "NOT held (the drive's lock state read unlocked before cyanrip released it)";
    case CRIP_LOCK_EXIT_NO_BIT:
        return "not read (the drive's page 2Ah came back without its lock state)";
    case CRIP_LOCK_EXIT_NOT_ANSWERED:
        return "not read (the drive did not answer MODE SENSE for page 2Ah)";
    case CRIP_LOCK_EXIT_SIGNAL:
        return "not read (the run was stopped by a signal)";
    case CRIP_LOCK_EXIT_NOT_ASKED:
        break;
    }
    return "not read (the drive was not asked)";
}

#define CONF_HEADER 8 /* GET CONFIGURATION's feature header */

int crip_current_profile_parse(const uint8_t *buf, size_t len)
{
    if (!buf || len < CONF_HEADER)
        return CRIP_PROFILE_UNREADABLE;

    /* Bytes 0-3 are the length of what follows them; a header that declares
     * less than its own last four bytes holds no current profile. */
    const uint32_t data = (uint32_t)buf[0] << 24 | (uint32_t)buf[1] << 16 |
                          (uint32_t)buf[2] << 8 | buf[3];
    if (data < CONF_HEADER - 4)
        return CRIP_PROFILE_UNREADABLE;

    return buf[6] << 8 | buf[7];
}

const char *crip_recordable_text(char *buf, size_t size, int profile,
                                 const CripAtip *atip)
{
    /* A disc that answers an ATIP is recordable: only a recordable disc
     * has one. Its Disc Type answers, and the profile is named beside it
     * when it says something else (US-74: round 44's census disc 4,
     * read by `.38` on 2026-12-14, answered an ATIP of CD-R while the
     * drive's profile said CD-ROM, docs/rig-2026-12-14-6366c07/, point 6). */
    if (atip) {
        const char *type = atip->cd_rw ? "CD-RW" : "CD-R";
        const int same = profile == (atip->cd_rw ? 0x000a : 0x0009);
        if (same)
            snprintf(buf, size, "yes, %s (drive's current profile and the disc's ATIP)", type);
        else if (profile == 0x0008 || profile == 0x0009 || profile == 0x000a)
            snprintf(buf, size, "yes, %s (the disc's ATIP; the drive's current profile says %s)",
                     type, profile == 0x0008 ? "CD-ROM" : profile == 0x0009 ? "CD-R" : "CD-RW");
        else if (profile == CRIP_PROFILE_UNREADABLE)
            snprintf(buf, size, "yes, %s (the disc's ATIP; the drive's current profile was not readable)", type);
        else
            snprintf(buf, size, "yes, %s (the disc's ATIP; the drive's current profile 0x%04x is not a CD profile)",
                     type, (unsigned)profile & 0xffff);
        return buf;
    }

    switch (profile) {
    case CRIP_PROFILE_IMAGE:
        snprintf(buf, size, "unknown (image)");
        break;
    case CRIP_PROFILE_UNREADABLE:
        snprintf(buf, size, "unknown (profile not readable)");
        break;
    case 0x0008:
        snprintf(buf, size, "no, CD-ROM (drive's current profile)");
        break;
    case 0x0009:
        snprintf(buf, size, "yes, CD-R (drive's current profile)");
        break;
    case 0x000a:
        snprintf(buf, size, "yes, CD-RW (drive's current profile)");
        break;
    default:
        snprintf(buf, size, "unknown (profile 0x%04x is not a CD profile)",
                 (unsigned)profile & 0xffff);
        break;
    }
    return buf;
}

const char *crip_speed_text(char *buf, size_t size, int speed, int is_image,
                            int failed)
{
    if (!speed)
        snprintf(buf, size, "default (drive not asked whether it can change speed)");
    else if (is_image)
        snprintf(buf, size, "default (disc image, %ix not applied)", speed);
    else if (failed)
        snprintf(buf, size, "default (setting %ix failed)", speed);
    else
        snprintf(buf, size, "%ix asked of the drive, which reported no error", speed);
    return buf;
}

const char *crip_speed_at_exit_text(int failed)
{
    return failed ? "asking the drive for its best speed again failed" :
                    "best speed asked of the drive again, which reported no error";
}

const char *crip_c2_text(int is_image, int caps_failed, int c2, int feature_c2,
                         int read_c2)
{
    if (read_c2)
        return "read with each sector (--read-c2); positions in the --diagnostics record";
    if (caps_failed)
        return "unknown (capabilities query failed)";
    if (is_image)
        return "unknown (image)";
    if (c2)
        return "declared supported by drive (capabilities page), not used";
    return feature_c2 ?
           "declared supported by drive (CD Read feature, not the capabilities page), not used" :
           "not declared by drive (capabilities page, not measured)";
}

int crip_sense_codes(const uint8_t *sense, int sense_len, int *key, int *asc, int *ascq)
{
    const int code = sense && sense_len > 0 ? sense[0] & 0x7f : -1;

    if ((code == 0x70 || code == 0x71) && sense_len >= 14) {
        *key = sense[2] & 0x0f;
        *asc = sense[12];
        *ascq = sense[13];
        return 1;
    }
    if ((code == 0x72 || code == 0x73) && sense_len >= 4) {
        *key = sense[1] & 0x0f;
        *asc = sense[2];
        *ascq = sense[3];
        return 1;
    }
    return 0;
}

int crip_no_disc_ascq(const uint8_t *sense, int sense_len)
{
    int key, asc, ascq;

    if (!crip_sense_codes(sense, sense_len, &key, &asc, &ascq) || key != 0x02 || asc != 0x3a)
        return -1;
    return ascq;
}

const char *crip_no_disc_tray(int ascq)
{
    return ascq == 0x01 ? ", tray closed" : ascq == 0x02 ? ", tray open" : "";
}

const char *crip_tray_lock_text(char *buf, size_t size, enum CripTrayLock state,
                                enum CripSenseRead sense_read,
                                const uint8_t *sense, int sense_len,
                                const char *rc_text)
{
    if (state == CRIP_TRAY_LOCK_HELD) {
        snprintf(buf, size, "held by cyanrip (--lock-tray)");
        return buf;
    }
    if (state == CRIP_TRAY_LOCK_IMAGE) {
        snprintf(buf, size, "not held: a disc image has no tray");
        return buf;
    }
    if (state == CRIP_TRAY_LOCK_NO_WRITE_OPEN) {
        if (rc_text)
            snprintf(buf, size, "not held: opening the drive for writing failed (%s), "
                     "so the lock was not sent", rc_text);
        else
            snprintf(buf, size, "not held: libcdio could not open the drive for writing, "
                     "so the lock was not sent");
        return buf;
    }
    if (!rc_text)
        rc_text = "an error";

    /* The drive answered only when sense data came back. SPC's two formats
     * give its key, ASC and ASCQ; any other is given as its bytes. */
    if (sense_read == CRIP_SENSE_READ_PRESENT && sense && sense_len > 0) {
        int key, asc, ascq;
        if (crip_sense_codes(sense, sense_len, &key, &asc, &ascq)) {
            snprintf(buf, size, "not held: the drive refused it (sense key %Xh, ASC %02Xh, ASCQ %02Xh)",
                     key, asc, ascq);
        } else {
            int n = snprintf(buf, size, "not held: the drive refused it (sense");
            for (int i = 0; i < sense_len && n > 0 && (size_t)n < size; i++)
                n += snprintf(buf + n, size - n, " %02x", sense[i]);
            if (n > 0 && (size_t)n < size)
                snprintf(buf + n, size - n, ")");
        }
    } else if (sense_read == CRIP_SENSE_READ_NOT_ASKED) {
        snprintf(buf, size, "not held: libcdio returned \"%s\" (sense data not read on this platform)",
                 rc_text);
    } else {
        snprintf(buf, size, "not held: libcdio returned \"%s\", with no sense data", rc_text);
    }
    return buf;
}

const char *crip_stop_disc_text(char *buf, size_t size, enum CripStopDisc state,
                                enum CripSenseRead sense_read,
                                const uint8_t *sense, int sense_len,
                                const char *rc_text)
{
    switch (state) {
    case CRIP_STOP_DISC_ACCEPTED:
        snprintf(buf, size, "sent at exit and accepted by the drive, "
                 "without waiting for the disc to stop");
        return buf;
    case CRIP_STOP_DISC_IMAGE:
        snprintf(buf, size, "not sent: a disc image has no disc to stop");
        return buf;
    case CRIP_STOP_DISC_SIGNAL:
        snprintf(buf, size, "not sent: the run was stopped by a signal");
        return buf;
    case CRIP_STOP_DISC_REFUSED:
        break;
    }
    if (!rc_text)
        rc_text = "an error";

    /* As crip_tray_lock_text(): the drive answered only when sense came back */
    if (sense_read == CRIP_SENSE_READ_PRESENT && sense && sense_len > 0) {
        int key, asc, ascq;
        if (crip_sense_codes(sense, sense_len, &key, &asc, &ascq)) {
            snprintf(buf, size, "sent at exit and refused by the drive (sense key %Xh, ASC %02Xh, ASCQ %02Xh)",
                     key, asc, ascq);
        } else {
            int n = snprintf(buf, size, "sent at exit and refused by the drive (sense");
            for (int i = 0; i < sense_len && n > 0 && (size_t)n < size; i++)
                n += snprintf(buf + n, size - n, " %02x", sense[i]);
            if (n > 0 && (size_t)n < size)
                snprintf(buf + n, size - n, ")");
        }
    } else if (sense_read == CRIP_SENSE_READ_NOT_ASKED) {
        snprintf(buf, size, "sent at exit; libcdio returned \"%s\" (sense data not read on this platform)",
                 rc_text);
    } else {
        snprintf(buf, size, "sent at exit; libcdio returned \"%s\", with no sense data", rc_text);
    }
    return buf;
}

const char *crip_accurate_stream_text(enum CripAccurateStream s)
{
    switch (s) {
    case CRIP_ACCURATE_STREAM_SUPPORTED:
        return "declared supported by drive (capabilities page, not measured)";
    case CRIP_ACCURATE_STREAM_UNSUPPORTED:
        return "declared unsupported by drive";
    case CRIP_ACCURATE_STREAM_IMAGE:
        return "unknown (image)";
    case CRIP_ACCURATE_STREAM_UNREADABLE:
        break;
    }
    return "unknown (capabilities page not readable)";
}

enum CripStreamMatch crip_stream_compare(const uint8_t *ref, int32_t ref_lsn,
                                         const uint8_t *got, int32_t got_lsn,
                                         int sectors, int max_shift,
                                         size_t min_overlap, int *shift)
{
    const int64_t len = (int64_t)sectors * CRIP_STREAM_SECTOR_BYTES;
    int found = 0, at = 0;

    if (!ref || !got || sectors < 1)
        return CRIP_STREAM_MATCH_NONE;
    if (max_shift < 0)
        max_shift = 0;

    for (int s = -max_shift; s <= max_shift; s++) {
        /* got's byte j is ref's byte j + delta, where both hold it */
        const int64_t delta = ((int64_t)got_lsn - ref_lsn) * CRIP_STREAM_SECTOR_BYTES +
                              4 * (int64_t)s;
        const int64_t lo = delta < 0 ? -delta : 0;
        const int64_t hi = delta > 0 ? len - delta : len;
        if (hi - lo < (int64_t)min_overlap || hi <= lo)
            continue;
        if (memcmp(got + lo, ref + lo + delta, (size_t)(hi - lo)))
            continue;
        /* A second match decides it: the audio cannot place the read */
        if (found++)
            return CRIP_STREAM_MATCH_MANY;
        at = s;
    }
    if (!found)
        return CRIP_STREAM_MATCH_NONE;
    *shift = at;
    return CRIP_STREAM_MATCH_ONE;
}

int crip_stream_plan(CripStreamMeasure *m, const CripStreamTrack *tracks,
                     int nb_tracks, int flush_sectors)
{
    const int64_t need = (int64_t)CRIP_STREAM_READS - 1 + CRIP_STREAM_READ_SECTORS +
                         (flush_sectors > 0 ? flush_sectors : 0);
    int best = -1;
    int64_t best_len = 0;

    m->flush_sectors = flush_sectors > 0 ? flush_sectors : 0;
    m->need_sectors = (int)need;
    for (int i = 0; i < nb_tracks; i++) {
        const int64_t len = (int64_t)tracks[i].last - tracks[i].first + 1;
        if (tracks[i].audio && len > best_len) {
            best = i;
            best_len = len;
        }
    }
    if (best < 0 || best_len < need) {
        m->state = CRIP_STREAM_MEASURE_NO_ROOM;
        return 0;
    }

    /* The earliest read starts CRIP_STREAM_READS - 1 sectors before the
     * first; the sectors read past them follow the first read's end */
    const int32_t start = tracks[best].first + (int32_t)((best_len - need) / 2);
    m->span_lsn = start + CRIP_STREAM_READS - 1;
    m->flush_lsn = m->span_lsn + CRIP_STREAM_READ_SECTORS;
    return 1;
}

/* Records the read that failed, or the signal that stopped the reads */
static void stream_read_failed(CripStreamMeasure *m, int rc, int32_t lsn,
                               int sectors)
{
    if (rc == CRIP_STREAM_READ_STOP) {
        m->state = CRIP_STREAM_MEASURE_STOPPED;
        return;
    }
    m->state = CRIP_STREAM_MEASURE_READ_FAILED;
    m->failed_lsn = lsn;
    m->failed_sectors = sectors;
    m->failed_rc = rc;
}

void crip_stream_measure(CripStreamMeasure *m, CripStreamRead read_fn, void *opaque)
{
    const size_t one = (size_t)CRIP_STREAM_READ_SECTORS * CRIP_STREAM_SECTOR_BYTES;
    uint8_t *buf = malloc(one * CRIP_STREAM_READS);

    m->compared = m->lined_up = m->no_match = m->ambiguous = 0;
    m->cached = m->nb_shifted = 0;
    for (int k = 0; k < CRIP_STREAM_READS; k++)
        m->read_us[k] = -1;
    if (!buf) {
        m->state = CRIP_STREAM_MEASURE_NO_MEMORY;
        return;
    }

    for (int k = 0; k < CRIP_STREAM_READS; k++) {
        uint8_t *dst = buf + one * k;

        /* Past the span and forward, so the read below is a seek back to
         * it; into the slot that read then overwrites */
        for (int done = 0; done < m->flush_sectors;) {
            const int n = m->flush_sectors - done < CRIP_STREAM_READ_SECTORS ?
                          m->flush_sectors - done : CRIP_STREAM_READ_SECTORS;
            const int rc = read_fn(opaque, dst, m->flush_lsn + done, n, NULL);
            if (rc) {
                stream_read_failed(m, rc, m->flush_lsn + done, n);
                goto end;
            }
            done += n;
        }

        const int32_t lsn = m->span_lsn - k;
        int64_t us = -1;
        const int rc = read_fn(opaque, dst, lsn, CRIP_STREAM_READ_SECTORS, &us);
        if (rc) {
            stream_read_failed(m, rc, lsn, CRIP_STREAM_READ_SECTORS);
            goto end;
        }
        m->read_us[k] = us;
    }

    for (int k = 1; k < CRIP_STREAM_READS; k++) {
        /* A re-read no seek could be as fast as came from the cache, a copy
         * of an earlier read; one that could not be timed is compared */
        if (m->read_us[k] >= 0 && m->read_us[k] < CRIP_STREAM_CACHED_BELOW_US) {
            m->cached++;
            continue;
        }
        m->compared++;
        int s = 0;
        switch (crip_stream_compare(buf, m->span_lsn, buf + one * k, m->span_lsn - k,
                                    CRIP_STREAM_READ_SECTORS, CRIP_STREAM_MAX_SHIFT,
                                    CRIP_STREAM_MIN_OVERLAP, &s)) {
        case CRIP_STREAM_MATCH_NONE:
            m->no_match++;
            break;
        case CRIP_STREAM_MATCH_MANY:
            m->ambiguous++;
            break;
        case CRIP_STREAM_MATCH_ONE:
            if (s)
                m->shift[m->nb_shifted++] = s;
            else
                m->lined_up++;
            break;
        }
    }
    m->state = m->compared ? CRIP_STREAM_MEASURE_DONE : CRIP_STREAM_MEASURE_ALL_CACHED;

end:
    free(buf);
}

/* snprintf() at buf + *n, keeping *n at most size - 1, so a cut line stays
 * terminated and later appends write nothing */
static void stream_append(char *buf, size_t size, size_t *n, const char *fmt, ...)
    av_printf_format(4, 5);
static void stream_append(char *buf, size_t size, size_t *n, const char *fmt, ...)
{
    if (*n + 1 >= size)
        return;
    va_list ap;
    va_start(ap, fmt);
    const int w = vsnprintf(buf + *n, size - *n, fmt, ap);
    va_end(ap);
    if (w > 0)
        *n = *n + (size_t)w < size ? *n + (size_t)w : size - 1;
}

const char *crip_stream_measured_text(char *buf, size_t size,
                                      const CripStreamMeasure *m)
{
    size_t n = 0;

    if (!size)
        return buf;
    buf[0] = '\0';
    switch (m->state) {
    case CRIP_STREAM_MEASURE_NOT_ASKED:
        stream_append(buf, size, &n, "not measured: --measure-accurate-stream not given");
        return buf;
    case CRIP_STREAM_MEASURE_IMAGE:
        stream_append(buf, size, &n, "not measured: a disc image has no drive to measure");
        return buf;
    case CRIP_STREAM_MEASURE_NO_ROOM:
        stream_append(buf, size, &n, "not measured: the reads need an audio track of "
                      "%i sectors or more, and the disc has none", m->need_sectors);
        return buf;
    case CRIP_STREAM_MEASURE_NO_MEMORY:
        stream_append(buf, size, &n, "not measured: out of memory");
        return buf;
    case CRIP_STREAM_MEASURE_READ_FAILED:
        stream_append(buf, size, &n, "not measured: libcdio returned \"%s\" reading "
                      "%i sector%s at LSN %i",
                      m->failed_rc_text ? m->failed_rc_text : "an error",
                      m->failed_sectors, m->failed_sectors == 1 ? "" : "s",
                      (int)m->failed_lsn);
        return buf;
    case CRIP_STREAM_MEASURE_STOPPED:
        stream_append(buf, size, &n, "not measured: the run was stopped by a signal");
        return buf;
    case CRIP_STREAM_MEASURE_ALL_CACHED:
        stream_append(buf, size, &n, "not measured: all %i re-reads took under %i ms, "
                      "faster than a seek, so came from the drive's cache",
                      m->cached, CRIP_STREAM_CACHED_BELOW_US / 1000);
        break;
    case CRIP_STREAM_MEASURE_DONE:
        stream_append(buf, size, &n, "%i of %i re-read%s lined up byte for byte "
                      "with the first read", m->lined_up, m->compared,
                      m->compared == 1 ? "" : "s");
        /* Each shift once, with how many re-reads it was, in the order seen */
        for (int i = 0; i < m->nb_shifted; i++) {
            int seen = 0, count = 0;
            for (int j = 0; j < m->nb_shifted; j++) {
                seen |= j < i && m->shift[j] == m->shift[i];
                count += m->shift[j] == m->shift[i];
            }
            if (seen)
                continue;
            const int mag = m->shift[i] < 0 ? -m->shift[i] : m->shift[i];
            stream_append(buf, size, &n, "%s%i started %i sample%s %s",
                          i ? ", " : "; ", count, mag, mag == 1 ? "" : "s",
                          m->shift[i] > 0 ? "later" : "earlier");
        }
        if (m->no_match)
            stream_append(buf, size, &n, "; %i matched it at no shift up to %i samples "
                          "either way", m->no_match, CRIP_STREAM_MAX_SHIFT);
        if (m->ambiguous)
            stream_append(buf, size, &n, "; %i matched it at more than one shift, "
                          "so cannot be placed", m->ambiguous);
        if (m->cached)
            stream_append(buf, size, &n, "; %i more took under %i ms, faster than a "
                          "seek, so came from the drive's cache, and %s not compared",
                          m->cached, CRIP_STREAM_CACHED_BELOW_US / 1000,
                          m->cached == 1 ? "was" : "were");
        break;
    }
    stream_append(buf, size, &n, " (%i reads of %i sectors, starting 0 to %i sectors "
                  "before LSN %i, each after reading %i sector%s from LSN %i)",
                  CRIP_STREAM_READS, CRIP_STREAM_READ_SECTORS, CRIP_STREAM_READS - 1,
                  (int)m->span_lsn, m->flush_sectors, m->flush_sectors == 1 ? "" : "s",
                  (int)m->flush_lsn);
    return buf;
}

size_t crip_reply_length(enum CripReplyKind kind, const uint8_t *buf, size_t len)
{
    if (!buf)
        return 0;
    switch (kind) {
    case CRIP_REPLY_INQUIRY:
        return len >= 5 ? (size_t)buf[4] + 5 : 0;
    case CRIP_REPLY_CONFIGURATION:
    case CRIP_REPLY_PERFORMANCE:
        return len >= 4 ? ((size_t)buf[0] << 24 | (size_t)buf[1] << 16 |
                           (size_t)buf[2] << 8 | buf[3]) + 4 : 0;
    case CRIP_REPLY_MODE_SENSE_10:
    case CRIP_REPLY_TOC:
        return len >= 2 ? ((size_t)buf[0] << 8 | buf[1]) + 2 : 0;
    case CRIP_REPLY_LOG_SENSE:
        return len >= 4 ? ((size_t)buf[2] << 8 | buf[3]) + 4 : 0;
    case CRIP_REPLY_FIXED:
        return len;
    }
    return 0;
}

int crip_atip_decode(const uint8_t *buf, size_t len, CripAtip *out)
{
    const size_t whole = crip_reply_length(CRIP_REPLY_TOC, buf, len);
    if (whole < len)
        len = whole;
    if (!buf || !out || len < 15)
        return 0;
    out->cd_rw = !!(buf[6] & 0x40);
    memcpy(out->lead_in, buf + 8, 3);
    memcpy(out->last_lead_out, buf + 12, 3);
    return 1;
}

const char *crip_recordable_value(char *buf, size_t size, int profile,
                                  const CripReply *atip)
{
    CripAtip decoded;
    const int has = atip && atip->answered &&
                    crip_atip_decode(atip->bytes, (size_t)atip->nb_bytes, &decoded);
    return crip_recordable_text(buf, size, profile, has ? &decoded : NULL);
}

int crip_log_temperature(const uint8_t *buf, size_t len)
{
    const size_t whole = crip_reply_length(CRIP_REPLY_LOG_SENSE, buf, len);
    if (whole < len)
        len = whole;
    if (!buf || len < 4 || (buf[0] & 0x3f) != 0x0d)
        return -1;
    for (size_t off = 4; off + 4 <= len; ) {
        const unsigned code = (unsigned)buf[off] << 8 | buf[off + 1];
        const size_t plen = buf[off + 3];
        if (off + 4 + plen > len)
            return -1;
        if (code == 0x0000)
            return plen >= 2 && buf[off + 5] != 0xff ? buf[off + 5] : -1;
        off += 4 + plen;
    }
    return -1;
}

const char *crip_power_status(const uint8_t *buf, size_t len)
{
    static const char *const names[] = { NULL, "active", "idle", "standby", "sleep" };
    const size_t whole = crip_reply_length(CRIP_REPLY_TOC, buf, len);
    if (whole < len)
        len = whole;
    if (!buf || len < 6 || (buf[2] & 0x80) || (buf[2] & 0x07) != 2)
        return NULL;
    return buf[5] < sizeof(names) / sizeof(names[0]) ? names[buf[5]] : NULL;
}

static uint32_t be32(const uint8_t *p)
{
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}

int crip_performance_take(const uint8_t *buf, size_t len, CripPerformance *out,
                          int max)
{
    if (!buf || len < 8)
        return -1;

    /* Read no further than the reply declares, or than was returned. */
    const size_t data = crip_reply_length(CRIP_REPLY_PERFORMANCE, buf, len);
    if (data < len)
        len = data;
    if (len < 8)
        return 0;

    int n = 0;
    for (size_t off = 8; off + 16 <= len; off += 16, n++) {
        if (n < max && out)
            out[n] = (CripPerformance){ .start_lba      = be32(buf + off),
                                        .start_kb_per_s = be32(buf + off + 4),
                                        .end_lba        = be32(buf + off + 8),
                                        .end_kb_per_s   = be32(buf + off + 12) };
    }
    return n;
}

const char *crip_drive_speed_text(char *buf, size_t size, int is_image,
                                  const CripReply *r)
{
    CripPerformance d[CRIP_PERFORMANCE_DESCRIPTORS];

    if (is_image) {
        snprintf(buf, size, "unknown (image)");
        return buf;
    }
    if (!r->asked) {
        snprintf(buf, size, "unknown (GET PERFORMANCE not asked)");
        return buf;
    }
    if (!r->answered) {
        snprintf(buf, size, "not declared (GET PERFORMANCE not answered)");
        return buf;
    }
    int n = crip_performance_take(r->bytes, r->nb_bytes, d,
                                  CRIP_PERFORMANCE_DESCRIPTORS);
    if (n > CRIP_PERFORMANCE_DESCRIPTORS)
        n = CRIP_PERFORMANCE_DESCRIPTORS;
    if (n < 1) {
        snprintf(buf, size, "not declared (GET PERFORMANCE answered with no descriptor)");
        return buf;
    }

    uint32_t lo = UINT32_MAX, hi = 0;
    for (int i = 0; i < n; i++) {
        const uint32_t kb[2] = { d[i].start_kb_per_s, d[i].end_kb_per_s };
        for (int j = 0; j < 2; j++) {
            lo = kb[j] < lo ? kb[j] : lo;
            hi = kb[j] > hi ? kb[j] : hi;
        }
    }

    char low[32], high[32];
    snprintf(low, sizeof(low), "%.1fx", lo / 176.4);
    snprintf(high, sizeof(high), "%.1fx", hi / 176.4);
    if (!strcmp(low, high))
        snprintf(buf, size, "%s declared by drive (GET PERFORMANCE), not measured", low);
    else
        snprintf(buf, size, "%s to %s declared by drive (GET PERFORMANCE), not measured",
                 low, high);
    return buf;
}

int crip_feature_take(const uint8_t *buf, size_t len, unsigned code,
                      CripDeclared *out)
{
    if (!buf || len < CONF_HEADER)
        return 0;

    /* Read no further than the reply declares, or than was returned. */
    const size_t data = crip_reply_length(CRIP_REPLY_CONFIGURATION, buf, len);
    if (data < len)
        len = data;

    for (size_t off = CONF_HEADER; off + 4 <= len;) {
        const size_t whole = 4 + (size_t)buf[off + 3];
        if (off + whole > len)
            return 0;
        if (((unsigned)buf[off] << 8 | buf[off + 1]) == code) {
            out->found = 1;
            out->length = (int)whole;
            out->nb_bytes = (int)(whole < CRIP_DECLARED_MAX ? whole : CRIP_DECLARED_MAX);
            memcpy(out->bytes, buf + off, out->nb_bytes);
            return 1;
        }
        off += whole;
    }
    return 0;
}

int crip_c2_feature(const CripReply *configuration)
{
    CripDeclared f = { 0 };

    return configuration->answered &&
           crip_feature_take(configuration->bytes, configuration->nb_bytes,
                             CRIP_FEATURE_CD_READ, &f) &&
           f.nb_bytes >= 5 && !!(f.bytes[4] & 0x02);
}

/* The table. One row so far; a row is added only with its source, and only
 * for a command that reads. */
static const CripVendorQuery vendor_queries[] = {
    {
        .id     = "pioneer-f4",
        .vendor = "PIONEER",
        .source = "pioneer-optical@d2cbbf2:src/settings/f4.rs:92-94 "
                  "(READ BUFFER, mode 02h, buffer F4h, 256 bytes)",
        .cdb    = { 0x3c, 0x02, 0xf4, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00 },
        .alloc  = 256,
    },
};

const CripVendorQuery *crip_vendor_query_for(const uint8_t *inquiry, size_t len)
{
    /* INQUIRY's vendor identification is bytes 8 to 15, ASCII, padded with
     * spaces (SPC-4 6.4.2). A reply too short to hold it matches nothing. */
    if (!inquiry || len < 16)
        return NULL;
    size_t n = 8;
    while (n && (inquiry[8 + n - 1] == ' ' || inquiry[8 + n - 1] == '\0'))
        n--;
    for (size_t i = 0; i < sizeof(vendor_queries) / sizeof(vendor_queries[0]); i++) {
        const CripVendorQuery *q = &vendor_queries[i];
        if (strlen(q->vendor) == n && !memcmp(q->vendor, inquiry + 8, n))
            return q;
    }
    return NULL;
}

void crip_pioneer_f4_decode(const uint8_t *buf, size_t len, CripPureRead *out)
{
    memset(out, 0, sizeof(*out));
    if (!buf || len < 256)
        return;

    int all_ff = 1;
    for (int i = 0; i < 256; i++)
        all_ff &= buf[i] == 0xff;
    const int sentinel = buf[0] == 0xff && buf[1] == 0xff;
    const int feature = (buf[0] <= 1 || buf[0] == 0xff) &&
                        (buf[1] <= 1 || buf[1] == 0xff) &&
                        buf[11] == 0xff && buf[12] == 0xff &&
                        buf[13] == 0xff && buf[14] == 0xff;
    if ((!sentinel && !feature) || all_ff)
        return;
    out->block_valid = 1;

    out->supported = buf[9] == 1 ? CRIP_YES : buf[9] == 0 ? CRIP_NO
                                                          : CRIP_UNDETERMINED;
    if (out->supported != CRIP_YES)
        return;
    if (buf[4] == 0)
        out->mode = "standard";
    else if (buf[4] == 1 && buf[5] == 8)
        out->mode = "master";
    else if (buf[4] == 1 && buf[5] == 254)
        out->mode = "perfect";
}
