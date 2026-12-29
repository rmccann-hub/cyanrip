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

/* AN IMAGE THAT REPORTS READING ISRC, AS ONE DOES FROM LIBCDIO 2.3.0.
 *
 * libcdio 998d123 ("Image driver supports ISRC", first released in 2.3.0)
 * added CDIO_DRIVE_CAP_READ_ISRC to the capabilities its three image drivers
 * report. cyanrip used that bit to tell a drive from an image, so on 2.3.0
 * and later every image rip without -s stopped at "Offset is unset!", and
 * every track tried a sub-channel read no image driver implements. CI's first
 * macOS run, on Homebrew's libcdio 2.4, is where it showed. The Linux jobs
 * build against 2.1 and could never see it.
 *
 * An LD_PRELOAD shim that reports the bit the way 2.3.0 does, for an image
 * driver only, so the `image_reports_isrc` scenario can hold the fix on 2.1.
 *
 *   CRIP_IMAGE_CAP_OUT  a file to create when the bit is added, so a test can
 *                       prove the shim took effect and the run was not vacuous
 *   CRIP_IMAGE_CAP_NO_MCN  clear CDIO_DRIVE_CAP_READ_MCN, as a driver that
 *                       cannot read an MCN reports it, for `Disc MCN:`'s
 *                       `unknown (the driver does not report reading MCN)`
 *   CRIP_IMAGE_MCN      what cdio_get_mcn() returns for an image: a code,
 *                       thirteen zeros, or "" for an empty one; see below
 *   CRIP_IMAGE_MCN_OUT  a file to create when it does, as CRIP_IMAGE_CAP_OUT
 *   CRIP_INVALID_END_LSN  a track whose end libcdio cannot place; see below
 *   CRIP_FAIL_CDDA      fail one call of libcdio-paranoia's set-up, as a
 *                       drive with no readable disc can: `open` makes
 *                       cdio_cddap_open() return -1, `paranoia` makes
 *                       cdio_paranoia_init() return NULL, and `tracks` makes
 *                       cdio_cddap_tracks() count none, so each refusal and
 *                       its next step (US-62) is reached on an image
 *   CRIP_IMAGE_AS_DRIVE  answer cdio_get_driver_id() for an image as Linux's
 *                       drive driver, so cyanrip takes the image for a drive
 *                       where only a drive is checked: with the ISRC bit
 *                       above, `Offset is unset!` and its hint (our round 44
 *                       lap 3 S21), which no image otherwise reaches
 *   CRIP_IMAGE_INQUIRY  answer an MMC INQUIRY sent to an image as a CD-ROM
 *                       device's, so the commands asked only of a device
 *                       that answered it are sent; every other command is
 *                       left to the image driver, which cannot run it
 *   CRIP_IMAGE_CAPS_PAGE  hex bytes answering a MODE SENSE (10) for page 2Ah
 *                       sent to an image, as a drive's whole reply: the
 *                       declarations at exit, and `Lock at exit:` from them
 *   CRIP_IMAGE_SPEED_RC  what each cdio_set_speed() on an image returns, in
 *                       turn, from a comma-separated list whose last value
 *                       repeats: 0 for a drive that takes the speed, -1 for
 *                       one that does not
 *   CRIP_IMAGE_SPEED_OUT  a file each speed asked of an image is appended to,
 *                       as `speed=N`; CRIP_IMAGE_MMC_OUT's own file, to have
 *                       both in the order they were sent
 *   CRIP_IMAGE_MMC_OUT  a file each MMC command sent to an image is appended
 *                       to, its opcode as two hex digits on a line: what was
 *                       sent, whatever the record says was asked
 *
 * AND AUDIO READS AS A DRIVE RETURNS THEM, for --measure-accurate-stream,
 * which no image can otherwise fail: an image returns every read at once,
 * and every byte where it was asked for. Each acts on an image driver's
 * cdio_read_audio_sectors() only, and only on a read starting from
 * CRIP_IMAGE_READ_FROM to CRIP_IMAGE_READ_TO, both LSNs:
 *   CRIP_IMAGE_READ_DELAY_US  sleep this long first, as a drive's seek takes
 *   CRIP_IMAGE_READ_SHIFTS    the n-th such read's audio is taken this many
 *                       samples later, or earlier for a negative number,
 *                       from a comma-separated list, at most 588 either way,
 *                       as a drive whose stream is not accurate returns it;
 *                       reads past the list are not shifted
 *   CRIP_IMAGE_READ_OUT  a file each such read is appended to, as
 *                       `lsn=N sectors=M shift=S`: what was read
 * and on any read:
 *   CRIP_IMAGE_READ_FAIL_LSN  a read starting at this LSN fails with
 *                       DRIVER_OP_ERROR, as a drive's read of a damaged
 *                       sector does
 * and on every measurement of time:
 *   CRIP_STILL_CLOCK    set, av_gettime_relative() gives one time for the
 *                       whole run, so that each read took none: no machine is
 *                       always fast enough for a test to rely on it
 */

#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <cdio/cdio.h>
#include <cdio/mmc.h>

int64_t av_gettime_relative(void);
int64_t av_gettime_relative(void)
{
    static int64_t (*real)(void);
    if (!real)
        *(void **)&real = dlsym(RTLD_NEXT, "av_gettime_relative");
    return getenv("CRIP_STILL_CLOCK") ? 1000000 : real();
}

/* libcdio's own answer, for this shim's checks, whatever it answers cyanrip */
static driver_id_t real_driver_id(const CdIo_t *p_cdio)
{
    static driver_id_t (*real)(const CdIo_t *);
    if (!real)
        real = (driver_id_t (*)(const CdIo_t *))dlsym(RTLD_NEXT, "cdio_get_driver_id");
    return real ? real(p_cdio) : DRIVER_UNKNOWN;
}

driver_id_t cdio_get_driver_id(const CdIo_t *p_cdio)
{
    const driver_id_t id = real_driver_id(p_cdio);
    if (getenv("CRIP_IMAGE_AS_DRIVE") &&
        (id == DRIVER_BINCUE || id == DRIVER_NRG || id == DRIVER_CDRDAO))
        return DRIVER_LINUX;
    return id;
}

driver_return_code_t cdio_set_speed(const CdIo_t *p_cdio, int i_speed)
{
    static driver_return_code_t (*real)(const CdIo_t *, int);
    static int nth;
    const char *list = getenv("CRIP_IMAGE_SPEED_RC");
    if (!real)
        real = (driver_return_code_t (*)(const CdIo_t *, int))dlsym(RTLD_NEXT, "cdio_set_speed");
    switch (real_driver_id(p_cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        break;
    default:
        return real(p_cdio, i_speed);
    }
    const char *out = getenv("CRIP_IMAGE_SPEED_OUT");
    FILE *f = out ? fopen(out, "a") : NULL;
    if (f) {
        fprintf(f, "speed=%i\n", i_speed);
        fclose(f);
    }
    if (!list)
        return real(p_cdio, i_speed);
    for (int i = 0; i < nth && strchr(list, ','); i++)
        list = strchr(list, ',') + 1;
    nth++;
    return atoi(list);
}

void cdio_get_drive_cap(const CdIo_t *p_cdio,
                        cdio_drive_read_cap_t  *p_read_cap,
                        cdio_drive_write_cap_t *p_write_cap,
                        cdio_drive_misc_cap_t  *p_misc_cap)
{
    static void (*real)(const CdIo_t *, cdio_drive_read_cap_t *,
                        cdio_drive_write_cap_t *, cdio_drive_misc_cap_t *);
    if (!real)
        real = dlsym(RTLD_NEXT, "cdio_get_drive_cap");
    real(p_cdio, p_read_cap, p_write_cap, p_misc_cap);

    switch (real_driver_id(p_cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        break;
    default:
        return;
    }
    if (!p_read_cap)
        return;
    /* CRIP_IMAGE_CAP_ERROR: answer as libcdio does when MODE SENSE fails,
     * every word CDIO_DRIVE_CAP_ERROR and nothing else (libcdio 68ea374,
     * lib/driver/mmc/mmc.c), for the arms of our round 36 lap 12 S11 (c). */
    if (getenv("CRIP_IMAGE_CAP_ERROR")) {
        *p_read_cap = CDIO_DRIVE_CAP_ERROR;
        if (p_write_cap)
            *p_write_cap = CDIO_DRIVE_CAP_ERROR;
        if (p_misc_cap)
            *p_misc_cap = CDIO_DRIVE_CAP_ERROR;
    } else {
        *p_read_cap |= CDIO_DRIVE_CAP_READ_ISRC;
        if (getenv("CRIP_IMAGE_CAP_NO_MCN"))
            *p_read_cap &= ~CDIO_DRIVE_CAP_READ_MCN;
    }

    const char *out = getenv("CRIP_IMAGE_CAP_OUT");
    if (out) {
        int fd = open(out, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        if (fd >= 0) {
            if (write(fd, "added\n", 6) < 0) {
                /* the marker is evidence, not a requirement */
            }
            close(fd);
        }
    }
}

/* CRIP_LAST_SESSION: answer the last-session query, which no image driver
 * does, with this LSN, so both arms of the CD-Extra cut are reached on an
 * image: an answer past track 1 is a second session, cut on the answer; no
 * answer is the cut by assumption that `Session gap:` names (our round 41
 * lap 3 S25, Platterpus's lap 4 S17). */
driver_return_code_t cdio_get_last_session(CdIo_t *p_cdio, lsn_t *i_last_session)
{
    static driver_return_code_t (*real)(CdIo_t *, lsn_t *);
    const char *v = getenv("CRIP_LAST_SESSION");
    if (v) {
        *i_last_session = atoi(v);
        return DRIVER_OP_SUCCESS;
    }
    if (!real)
        real = dlsym(RTLD_NEXT, "cdio_get_last_session");
    return real(p_cdio, i_last_session);
}

/* CRIP_MEDIA_CHANGED: what the media-change query answers on an image, which
 * otherwise never reports a change, so the stop's two arms can be reached:
 * 1 for a change the drive reports, a negative libcdio error for a query
 * that failed (our round 36 lap 12 S11 (d)).
 *
 * CRIP_MEDIA_CHANGED_WAIT_US: how long the first query sleeps before it
 * answers. cyanrip asks once when it opens the disc, discards that answer,
 * and then asks at most once a second, so a stop that comes before the read
 * loop, as -I's after each track's block does, is past that second only if
 * the first query took it (our round 43 lap 1 S16's four sites). */
int cdio_get_media_changed(CdIo_t *p_cdio)
{
    static int (*real)(CdIo_t *);
    static int asked;
    const char *wait = getenv("CRIP_MEDIA_CHANGED_WAIT_US");
    if (wait && !asked++) {
        const long us = atol(wait);
        const struct timespec ts = { us / 1000000, (us % 1000000) * 1000 };
        nanosleep(&ts, NULL);
    }
    const char *v = getenv("CRIP_MEDIA_CHANGED");
    if (v)
        return atoi(v);
    if (!real)
        real = dlsym(RTLD_NEXT, "cdio_get_media_changed");
    return real(p_cdio);
}

/* CRIP_IMAGE_MCN: answer cdio_get_mcn() for an image driver with this string,
 * newly allocated, as libcdio does, and freed by the caller's cdio_free().
 * `disc_mcn_always` put the code in a cue's CATALOG line until libcdio
 * versions disagreed: 2.1 returns it, and Fedora's 2.3.0 returned none for
 * the same cue (#127's fedora job, 2026-11-17). What the program prints
 * follows what libcdio returns, which this sets, so the test no longer rests
 * on which libcdio parses the cue. */
char *cdio_get_mcn(const CdIo_t *p_cdio)
{
    static char *(*real)(const CdIo_t *);
    if (!real)
        real = (char *(*)(const CdIo_t *))dlsym(RTLD_NEXT, "cdio_get_mcn");
    const char *v = getenv("CRIP_IMAGE_MCN");
    if (!v)
        return real(p_cdio);
    switch (real_driver_id(p_cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        break;
    default:
        return real(p_cdio);
    }
    const char *out = getenv("CRIP_IMAGE_MCN_OUT");
    if (out) {
        int fd = open(out, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        if (fd >= 0) {
            if (write(fd, "answered\n", 9) < 0) {
                /* the marker is evidence, not a requirement */
            }
            close(fd);
        }
    }
    return strdup(v);
}

/* CRIP_INVALID_END_LSN: answer cdio_get_track_last_lsn() for this track with
 * CDIO_INVALID_LSN, as libcdio does when it cannot place a track's end, so
 * `CDIO returned invalid track N end LSN` is reached on an image: no image
 * libcdio reads gives a track other than the last an end it cannot place.
 * The refusal tears the context down from `.36`, as its neighbours do
 * (US-30, our round 43 lap 1 S61). */
lsn_t cdio_get_track_last_lsn(const CdIo_t *p_cdio, track_t i_track)
{
    static lsn_t (*real)(const CdIo_t *, track_t);
    const char *v = getenv("CRIP_INVALID_END_LSN");
    if (v && atoi(v) == i_track)
        return CDIO_INVALID_LSN;
    if (!real)
        real = (lsn_t (*)(const CdIo_t *, track_t))dlsym(RTLD_NEXT, "cdio_get_track_last_lsn");
    return real(p_cdio, i_track);
}

/* CRIP_FAIL_CDDA (above). libcdio-paranoia's types are not needed to answer,
 * so its drive is a void pointer, and track_t is libcdio's uint8_t. */
static int fail_cdda(const char *which)
{
    const char *v = getenv("CRIP_FAIL_CDDA");
    return v && !strcmp(v, which);
}

int cdio_cddap_open(void *d);
int cdio_cddap_open(void *d)
{
    static int (*real)(void *);
    if (fail_cdda("open"))
        return -1;
    if (!real)
        real = (int (*)(void *))dlsym(RTLD_NEXT, "cdio_cddap_open");
    return real(d);
}

void *cdio_paranoia_init(void *d);
void *cdio_paranoia_init(void *d)
{
    static void *(*real)(void *);
    if (fail_cdda("paranoia"))
        return NULL;
    if (!real)
        real = (void *(*)(void *))dlsym(RTLD_NEXT, "cdio_paranoia_init");
    return real(d);
}

unsigned char cdio_cddap_tracks(void *d);
unsigned char cdio_cddap_tracks(void *d)
{
    static unsigned char (*real)(void *);
    if (fail_cdda("tracks"))
        return 0;
    if (!real)
        real = (unsigned char (*)(void *))dlsym(RTLD_NEXT, "cdio_cddap_tracks");
    return real(d);
}

/* CRIP_IMAGE_INQUIRY and CRIP_IMAGE_MMC_OUT (above), for an image driver
 * only. The INQUIRY answer: peripheral device type 05h, removable, version
 * 0, response format 2, additional length 31, and a vendor, product and
 * revision no drive_caps.h row names. */
driver_return_code_t mmc_run_cmd(const CdIo_t *p_cdio, unsigned int i_timeout_ms,
                                 const mmc_cdb_t *p_cdb,
                                 cdio_mmc_direction_t e_direction,
                                 unsigned int i_buf, void *p_buf)
{
    static driver_return_code_t (*real)(const CdIo_t *, unsigned int,
                                        const mmc_cdb_t *, cdio_mmc_direction_t,
                                        unsigned int, void *);
    if (!real)
        real = (driver_return_code_t (*)(const CdIo_t *, unsigned int,
                                         const mmc_cdb_t *, cdio_mmc_direction_t,
                                         unsigned int, void *))
               dlsym(RTLD_NEXT, "mmc_run_cmd");
    switch (real_driver_id(p_cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        break;
    default:
        return real(p_cdio, i_timeout_ms, p_cdb, e_direction, i_buf, p_buf);
    }

    const char *out = getenv("CRIP_IMAGE_MMC_OUT");
    if (out && p_cdb) {
        int fd = open(out, O_WRONLY | O_CREAT | O_APPEND, 0644);
        if (fd >= 0) {
            static const char hex[] = "0123456789abcdef";
            const char line[3] = { hex[p_cdb->field[0] >> 4],
                                   hex[p_cdb->field[0] & 0xf], '\n' };
            if (write(fd, line, sizeof(line)) < 0) {
                /* the list is evidence, not a requirement */
            }
            close(fd);
        }
    }

    if (getenv("CRIP_IMAGE_INQUIRY") && p_cdb && p_buf &&
        p_cdb->field[0] == CDIO_MMC_GPCMD_INQUIRY) {
        static const uint8_t answer[36] = {
            0x05, 0x80, 0x00, 0x02, 31, 0, 0, 0,
            'C', 'R', 'I', 'P', 'T', 'E', 'S', 'T',
            'I', 'M', 'A', 'G', 'E', ' ', 'A', 'S', ' ', 'D', 'R', 'I', 'V', 'E',
            ' ', ' ', '0', '0', '0', '1',
        };
        memset(p_buf, 0, i_buf);
        memcpy(p_buf, answer, i_buf < sizeof(answer) ? i_buf : sizeof(answer));
        return DRIVER_OP_SUCCESS;
    }

    const char *page = getenv("CRIP_IMAGE_CAPS_PAGE");
    if (page && p_cdb && p_buf && p_cdb->field[0] == CDIO_MMC_GPCMD_MODE_SENSE_10 &&
        (p_cdb->field[2] & 0x3f) == 0x2a) {
        memset(p_buf, 0, i_buf);
        for (unsigned int i = 0; i < i_buf && page[2*i] && page[2*i + 1]; i++) {
            const char byte[3] = { page[2*i], page[2*i + 1], '\0' };
            ((uint8_t *)p_buf)[i] = (uint8_t)strtol(byte, NULL, 16);
        }
        return DRIVER_OP_SUCCESS;
    }
    return real(p_cdio, i_timeout_ms, p_cdb, e_direction, i_buf, p_buf);
}

/* CRIP_IMAGE_READ_* (above). For a shift, the real read, through libcdio's
 * image driver, reads one sector more, from a sector earlier for a negative
 * shift, and the bytes asked for are taken from it 4 bytes a sample along. */
driver_return_code_t cdio_read_audio_sectors(const CdIo_t *p_cdio, void *p_buf,
                                             lsn_t i_lsn, uint32_t i_blocks)
{
    static driver_return_code_t (*real)(const CdIo_t *, void *, lsn_t, uint32_t);
    static int nth;
    if (!real)
        real = (driver_return_code_t (*)(const CdIo_t *, void *, lsn_t, uint32_t))
               dlsym(RTLD_NEXT, "cdio_read_audio_sectors");
    switch (real_driver_id(p_cdio)) {
    case DRIVER_BINCUE:
    case DRIVER_NRG:
    case DRIVER_CDRDAO:
        break;
    default:
        return real(p_cdio, p_buf, i_lsn, i_blocks);
    }

    const char *fail = getenv("CRIP_IMAGE_READ_FAIL_LSN");
    if (fail && atoi(fail) == i_lsn)
        return DRIVER_OP_ERROR;
    const char *from = getenv("CRIP_IMAGE_READ_FROM");
    const char *to = getenv("CRIP_IMAGE_READ_TO");
    if (!from || !to || i_lsn < atoi(from) || i_lsn > atoi(to))
        return real(p_cdio, p_buf, i_lsn, i_blocks);

    const char *delay = getenv("CRIP_IMAGE_READ_DELAY_US");
    if (delay) {
        const long us = atol(delay);
        const struct timespec ts = { us / 1000000, (us % 1000000) * 1000 };
        nanosleep(&ts, NULL);
    }

    int shift = 0;
    const char *list = getenv("CRIP_IMAGE_READ_SHIFTS");
    for (int i = 0; list && *list; i++) {
        char *end;
        const long v = strtol(list, &end, 10);
        if (end == list)
            break;
        if (i == nth) {
            shift = (int)v;
            break;
        }
        list = *end == ',' ? end + 1 : end;
    }
    nth++;

    const char *out = getenv("CRIP_IMAGE_READ_OUT");
    if (out) {
        int fd = open(out, O_WRONLY | O_CREAT | O_APPEND, 0644);
        if (fd >= 0) {
            char line[96];
            const int n = snprintf(line, sizeof(line), "lsn=%i sectors=%u shift=%i\n",
                                   (int)i_lsn, (unsigned)i_blocks, shift);
            if (n > 0 && write(fd, line, (size_t)n) < 0) {
                /* the list is evidence, not a requirement */
            }
            close(fd);
        }
    }
    if (!shift || shift > 588 || shift < -588)
        return real(p_cdio, p_buf, i_lsn, i_blocks);

    uint8_t *wide = malloc((size_t)(i_blocks + 1) * CDIO_CD_FRAMESIZE_RAW);
    if (!wide)
        return DRIVER_OP_ERROR;
    const lsn_t first = shift > 0 ? i_lsn : i_lsn - 1;
    const driver_return_code_t rc = real(p_cdio, wide, first, i_blocks + 1);
    if (rc == DRIVER_OP_SUCCESS)
        memcpy(p_buf, wide + (shift > 0 ? 4 * shift : CDIO_CD_FRAMESIZE_RAW + 4 * shift),
               (size_t)i_blocks * CDIO_CD_FRAMESIZE_RAW);
    free(wide);
    return rc;
}
