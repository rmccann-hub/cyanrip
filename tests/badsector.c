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

/* ONE UNREADABLE SECTOR, WITHOUT A DRIVE.
 *
 * An LD_PRELOAD shim for a disc-image rip. libcdio's image drivers read the
 * .bin through stdio, so interposing fread() lets a test declare one sector
 * bad: any read of the image whose byte range overlaps CRIP_BAD_SECTOR fails
 * with EIO, the way a drive fails the whole command. Every other read passes
 * through untouched.
 *
 * It exists because "damaged media" was on the hardware-only list, and part of
 * it is not. The MMC read itself and C2 still need a drive. What cyanrip and
 * libcdio-paranoia do once a read fails -- retry, skip, count, report -- is the
 * same code on an image, and this shim is how it got measured. That is how the
 * per-frame retry hang behind crip_frame_retry_limit() was found.
 *
 *   CRIP_BAD_PATH    substring of the image path to fail (e.g. "basic.bin")
 *   CRIP_BAD_SECTOR  the sector index within that file
 *   CRIP_BAD_RUN     how many sectors from it on are bad, 1 without this
 *   CRIP_BAD_TIMES   how many reads of it fail, all of them without this: a
 *                    drive often gets a bad sector on a later try
 *   CRIP_BAD_GIVES   each bad sector is given at one try in so many and refused
 *                    at the rest, each on a turn of its own, so a read of
 *                    several rarely gets them all: a sector at the edge of a
 *                    scratch, which one read more may get
 *   CRIP_BAD_CHANCE  or at so many tries in a hundred refused, by a die of this
 *                    file's own that CRIP_BAD_SEED sets, the same everywhere
 *   CRIP_BAD_DEAD    how many of the first of them are never given even so
 *   CRIP_BAD_ALONE   set to anything, each is given when it is asked for by
 *                    itself, and refused in a longer read
 *   CRIP_BAD_ALSO    one more sector that is never given, elsewhere
 *   CRIP_MUTE_ONCE   a sector whose first read gives silence and no error, as
 *                    some drives do for what they could not read
 *   CRIP_MUTE_ALWAYS set to anything, so does every other read of it
 *   CRIP_MUTE_CHANCE or so does each of its reads at so many in a hundred, by
 *                    the same die
 *   CRIP_MUTE_RUN    for how many sectors from it on, 1 without this, each on a
 *                    throw of its own
 *   CRIP_TERM_ALONE  a sector whose first read by itself is followed by a
 *                    SIGTERM, before the read returns
 *   CRIP_BAD_OUT     where to write the number of reads failed, at exit, so a
 *                    test can prove the shim was active and not vacuous
 *   CRIP_READS_OUT   where to write how many sectors of it were read, at exit
 *   CRIP_DISC_GONE   set to anything, the first read of CRIP_BAD_SECTOR is the
 *                    moment the tray opens: it fails, and so does every read
 *                    after it, wherever it is
 *
 * AND READS THAT DISAGREE, ON A SCHEDULE. An image reads the same bytes every
 * time, so `-Z` always converges on one and the repeat limit is unreachable.
 * With CRIP_FLIP_SECTOR set, the k-th read of that sector has its first byte
 * XORed with (k / CRIP_FLIP_RUN % CRIP_FLIP_CYCLE) + 1, so a cycle of 2 gives
 * reads A, B, A, a long cycle gives reads that all differ, and a run of 2 with
 * a cycle of 2 gives A, A, B. It never fails a read, and it
 * is independent of CRIP_BAD_SECTOR. Round 29 lap 1 S38's repeat-limit line is
 * what it was added for.
 *
 *   CRIP_FLIP_SECTOR the sector index within the file to vary
 *   CRIP_FLIP_SECTORS how many sectors from it on, each read of any of them
 *                    a version of its own, 1 without this
 *   CRIP_FLIP_CYCLE  how many distinct versions of it to cycle through
 *   CRIP_FLIP_RUN    how many reads in a row get each version (default 1)
 *   CRIP_FLIP_CACHE  the drive's cache: a version is given again until this
 *                    many sectors have been read since (none without it), so
 *                    with 1 each sector of one read has the same
 *   CRIP_FLIP_SOUND  set to anything, the whole sector comes back as one made-up
 *                    sound, begun up to 250 samples on by the version
 *   CRIP_FLIP_WORN   or at one version in three, four stretches of 300 samples'
 *                    words changed, elsewhere each time: a worn sector
 *   CRIP_FLIP_OUT    where to write the number of reads varied, at exit
 *
 * AND READS THAT MOVE ABOUT, as a drive's do that cannot say where it reads.
 * With CRIP_READS_MOVE set to so many samples, each read of the image that is
 * not refused begins up to that many early or late, the next one elsewhere.
 *
 * And CRIP_NO_TMPFILE, set to anything, makes tmpfile() fail with ENOSPC.
 *
 * AND READS THAT TAKE TIME. An image reads at memory speed, so a -Z track's
 * passes take no time worth measuring and one pass cannot be told from all
 * of them. With CRIP_READ_DELAY_US set, every read of the image sleeps that
 * many microseconds for each sector it covers, so each pass of a track takes
 * a known, equal time. Round 36's kept-read `Extraction speed:` is what it
 * was added for.
 *
 *   CRIP_READ_DELAY_US microseconds to sleep per sector read from the image
 *   CRIP_READ_HOLD     a path: while it exists, a read of the image waits
 *                      before it returns, so a test can stop a rip mid-read
 *                      at the moment it chooses and know the reader is there
 *                      (.39's repeated SIGTERM, sc_repeated_sigterm). The
 *                      wait sleeps in short steps and resumes after a signal,
 *                      so a signal cannot cut it short; only removing the
 *                      file ends it
 *   CRIP_READ_HOLD_OUT a file created when a read first waits there
 *
 * AND SENSE DATA, AS A DRIVE WOULD RETURN IT. An image driver runs no MMC
 * command, so libcdio holds no sense and mmc_last_cmd_sense() returns none.
 * With CRIP_BAD_SENSE set to hex bytes, this returns those bytes instead,
 * as libcdio's Linux driver returns a failed command's sense, so the record's
 * failed_reads can be shown carrying one (US-14, our round 44 lap 3 S16). It
 * changes nothing a read returns.
 *
 *   CRIP_BAD_SENSE     the sense bytes, in hex, e.g. 70000300...
 *   CRIP_BAD_SENSE_OUT where to write how many times it was asked, at exit
 *
 * AND A TRAY LOCK THAT AN IMAGE CANNOT HOLD. libcdio's image drivers send no
 * MMC command, so --lock-tray's PREVENT ALLOW MEDIUM REMOVAL comes back
 * unsupported and the rest of its life, the release on each exit, never runs.
 * With CRIP_TRAY_RC set, mmc_prevent_allow_medium_removal() returns that
 * value instead, 0 as a drive that holds the tray, and each call appends its
 * Prevent bit to CRIP_TRAY_OUT, one `prevent=N` line a call, so a test reads
 * the lock and each release in order (our round 44 lap 3 S18).
 *
 *   CRIP_TRAY_RC  the driver_return_code_t to return, e.g. 0 or -1
 *   CRIP_TRAY_OUT the file each call's `prevent=N` line is appended to
 *
 * AND AN IMAGE TAKEN FOR A DRIVE TO OPEN FOR WRITING (.38, our round 45 lap
 * 1 S9). On Linux, --lock-tray opens a device with libcdio's MMC_RDWR access
 * mode, which no image reaches. With CRIP_TRAY_WRITE_OPEN set,
 * cdio_is_device() says the image is a device, and cdio_open_am() appends
 * `open_am=<mode>` to CRIP_TRAY_OUT and, for `ok`, opens the CUE sheet as
 * libcdio's image driver does, or for `fail` returns NULL, as libcdio does
 * when the device will not open. CRIP_TRAY_WRITE_ERRNO then fails cyanrip's
 * own open of CRIP_TRAY_WRITE_PATH for reading and writing with that errno,
 * appending `write_open=refused`, as a device without write permission does.
 *
 *   CRIP_TRAY_WRITE_OPEN  ok or fail
 *   CRIP_TRAY_WRITE_PATH  the path whose write open fails
 *   CRIP_TRAY_WRITE_ERRNO the errno it fails with, e.g. 13 for EACCES
 *
 * AND C2 ERROR POINTERS, AS A DRIVE ANSWERS READ CD WITH THEM. --read-c2 sends
 * READ CD with C2 error bits through mmc_read_cd(), which an image driver
 * cannot run. With CRIP_C2_MODE set, a call asking for C2 bits is answered
 * here: `flag` reads the sectors' audio through the image driver, as the cdda
 * layer's own read does, and appends each sector's 294 C2 bytes, all zero but
 * for a sector CRIP_C2_FLAG_LSNS names, whose bits flag its bytes 0, 7 and
 * 2351; `refuse` returns DRIVER_OP_ERROR, as a drive that refuses the form.
 * A call that asks for no C2 bits, the pregap search's, is libcdio's own.
 * Each answered call appends `lsn=N sectors=M` to CRIP_C2_OUT (our round 44
 * lap 3 S17).
 *
 *   CRIP_C2_MODE       flag or refuse
 *   CRIP_C2_FLAG_LSNS  the flagged sectors, comma-separated
 *   CRIP_C2_OUT        the file each call's line is appended to
 */

/* The build passes -D_FILE_OFFSET_BITS=64, under which glibc renames fopen
 * to fopen64 by asm label, so defining both collides. Both are defined here
 * on purpose, because libcdio may call either, and the shim must catch
 * whichever it calls. */
#undef _FILE_OFFSET_BITS
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

/* Each stream open on the image: a cdrdao .toc's driver has one for each track,
 * where a .cue's has one in all */
static FILE *victims[16];

static int is_victim(const FILE *f)
{
    for (int i = 0; f && i < 16; i++)
        if (victims[i] == f)
            return 1;
    return 0;
}
static long bad_sector = -1;
static long bad_run = 1;
static long bad_gives, bad_dead, bad_chance;
static unsigned bad_die = 1;
static int bad_alone;
static long bad_also = -1, mute_once = -1, term_alone = -1;
static long bad_asked[256];
static int disc_leaves, disc_gone;
static long failed_reads;
static long flip_sector = -1;
static long flip_sectors = 1;
static int mute_always;
static long mute_chance = -1, mute_run = 1;
static long flip_cycle = 1;
static long flip_run = 1;
static long flipped_reads;
static long flip_cache, flip_read_at = -1, sectors_read;
static unsigned char flip_last;
static long read_delay_us;
static long reads_move;
static long bad_times = LONG_MAX;
static const char *read_hold, *read_hold_out;
static long sense_asked;

/* Whether the die falls so, at `chance` in a hundred */
static int falls(long chance)
{
    bad_die = bad_die * 1103515245u + 12345u;
    return (long)(bad_die >> 16) % 100 < chance;
}

/* Whether one of the sectors from `lo` to `hi`, in bytes, refuses this read */
static int refuses(long lo, long hi)
{
    int no = 0;

    if (bad_also >= 0 && lo < (bad_also + 1) * 2352 && hi > bad_also * 2352)
        return 1;
    if (failed_reads >= bad_times || (bad_alone && hi - lo == 2352))
        return 0;
    for (long s = bad_sector; s < bad_sector + bad_run; s++) {
        if (lo >= (s + 1) * 2352 || hi <= s * 2352)
            continue;
        if (bad_chance > 0) {
            no |= falls(bad_chance);
        } else if (bad_gives <= 0 || s < bad_sector + bad_dead)
            no = 1;
        else if ((++bad_asked[(s - bad_sector) & 255] + s) % bad_gives)
            no = 1;
    }
    return no;
}

static void report(void)
{
    const char *out = getenv("CRIP_BAD_OUT");
    FILE *(*real_fopen)(const char *, const char *) = dlsym(RTLD_NEXT, "fopen");
    FILE *f;
    if (!out || !real_fopen || !(f = real_fopen(out, "w")))
        return;
    fprintf(f, "%ld\n", failed_reads);
    fclose(f);
}

static void report_reads(void)
{
    const char *out = getenv("CRIP_READS_OUT");
    FILE *(*real_fopen)(const char *, const char *) = dlsym(RTLD_NEXT, "fopen");
    FILE *f;
    if (!out || !real_fopen || !(f = real_fopen(out, "w")))
        return;
    fprintf(f, "%ld\n", sectors_read);
    fclose(f);
}

static void report_flips(void)
{
    const char *out = getenv("CRIP_FLIP_OUT");
    FILE *(*real_fopen)(const char *, const char *) = dlsym(RTLD_NEXT, "fopen");
    FILE *f;
    if (!out || !real_fopen || !(f = real_fopen(out, "w")))
        return;
    fprintf(f, "%ld\n", flipped_reads);
    fclose(f);
}

static void report_sense(void)
{
    const char *out = getenv("CRIP_BAD_SENSE_OUT");
    FILE *(*real_fopen)(const char *, const char *) = dlsym(RTLD_NEXT, "fopen");
    FILE *f;
    if (!out || !real_fopen || !(f = real_fopen(out, "w")))
        return;
    fprintf(f, "%ld\n", sense_asked);
    fclose(f);
}

/* libcdio's mmc_last_cmd_sense(const CdIo_t *, cdio_mmc_request_sense_t **),
 * declared with void pointers so this file needs no libcdio header: the
 * loader matches the name. Without CRIP_BAD_SENSE it is libcdio's own. */
int mmc_last_cmd_sense(const void *p_cdio, void **pp_sense);
int mmc_last_cmd_sense(const void *p_cdio, void **pp_sense)
{
    static int (*real)(const void *, void **);
    static int registered;
    const char *hex = getenv("CRIP_BAD_SENSE");

    if (!hex) {
        if (!real)
            real = (int (*)(const void *, void **))dlsym(RTLD_NEXT, "mmc_last_cmd_sense");
        if (real)
            return real(p_cdio, pp_sense);
        *pp_sense = NULL;
        return 0;
    }

    if (!registered) {
        atexit(report_sense);
        registered = 1;
    }
    sense_asked++;

    const size_t n = strlen(hex) / 2;
    unsigned char *s = n ? calloc(1, n) : NULL;
    *pp_sense = s;
    if (!s)
        return 0;
    for (size_t i = 0; i < n; i++) {
        unsigned v;
        if (sscanf(hex + 2 * i, "%2x", &v) != 1) {
            free(s);
            *pp_sense = NULL;
            return 0;
        }
        s[i] = (unsigned char)v;
    }
    return (int)n;
}

/* libcdio's mmc_prevent_allow_medium_removal(const CdIo_t *, bool, bool,
 * unsigned int), with void pointers for the same reason as above. */
int mmc_prevent_allow_medium_removal(const void *p_cdio, _Bool b_persistent,
                                     _Bool b_prevent, unsigned int i_timeout_ms);
int mmc_prevent_allow_medium_removal(const void *p_cdio, _Bool b_persistent,
                                     _Bool b_prevent, unsigned int i_timeout_ms)
{
    static int (*real)(const void *, _Bool, _Bool, unsigned int);
    const char *rc = getenv("CRIP_TRAY_RC");
    const char *out = getenv("CRIP_TRAY_OUT");

    if (!rc) {
        if (!real)
            real = (int (*)(const void *, _Bool, _Bool, unsigned int))
                   dlsym(RTLD_NEXT, "mmc_prevent_allow_medium_removal");
        return real ? real(p_cdio, b_persistent, b_prevent, i_timeout_ms) : -2;
    }
    if (out) {
        FILE *(*real_fopen)(const char *, const char *) = dlsym(RTLD_NEXT, "fopen");
        FILE *f = real_fopen ? real_fopen(out, "a") : NULL;
        if (f) {
            fprintf(f, "prevent=%d\n", b_prevent ? 1 : 0);
            fclose(f);
        }
    }
    return atoi(rc);
}

/* Append one line to CRIP_TRAY_OUT, through the real fopen(). */
static void tray_note(const char *line)
{
    const char *out = getenv("CRIP_TRAY_OUT");
    if (!out)
        return;
    FILE *(*real_fopen)(const char *, const char *) = dlsym(RTLD_NEXT, "fopen");
    FILE *f = real_fopen ? real_fopen(out, "a") : NULL;
    if (f) {
        fprintf(f, "%s\n", line);
        fclose(f);
    }
}

/* libcdio's bool cdio_is_device(const char *, driver_id_t) */
_Bool cdio_is_device(const char *psz_source, int driver_id);
_Bool cdio_is_device(const char *psz_source, int driver_id)
{
    static _Bool (*real)(const char *, int);
    if (getenv("CRIP_TRAY_WRITE_OPEN"))
        return 1;
    if (!real)
        real = (_Bool (*)(const char *, int))dlsym(RTLD_NEXT, "cdio_is_device");
    return real ? real(psz_source, driver_id) : 0;
}

/* libcdio's CdIo_t *cdio_open_am(const char *, driver_id_t, const char *) */
void *cdio_open_am(const char *psz_source, int driver_id, const char *psz_access_mode);
void *cdio_open_am(const char *psz_source, int driver_id, const char *psz_access_mode)
{
    static void *(*real)(const char *, int, const char *);
    const char *mode = getenv("CRIP_TRAY_WRITE_OPEN");
    if (mode) {
        char line[96];
        snprintf(line, sizeof(line), "open_am=%s", psz_access_mode ? psz_access_mode : "(null)");
        tray_note(line);
        if (strcmp(mode, "ok"))
            return NULL;
        void *(*open_cue)(const char *) = (void *(*)(const char *))dlsym(RTLD_NEXT, "cdio_open_cue");
        return open_cue ? open_cue(psz_source) : NULL;
    }
    if (!real)
        real = (void *(*)(const char *, int, const char *))dlsym(RTLD_NEXT, "cdio_open_am");
    return real ? real(psz_source, driver_id, psz_access_mode) : NULL;
}

/* open() and open64(), failing only CRIP_TRAY_WRITE_PATH's open for reading
 * and writing; every other open is the real one's. */
static int tray_write_refused(const char *path, int flags)
{
    const char *want = getenv("CRIP_TRAY_WRITE_PATH");
    const char *e = getenv("CRIP_TRAY_WRITE_ERRNO");
    if (!want || !e || !path || strcmp(path, want) || (flags & O_ACCMODE) != O_RDWR)
        return 0;
    tray_note("write_open=refused");
    errno = atoi(e);
    return 1;
}

int open(const char *path, int flags, ...)
{
    static int (*real)(const char *, int, ...);
    int mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap;
        va_start(ap, flags);
        mode = va_arg(ap, int);
        va_end(ap);
    }
    if (tray_write_refused(path, flags))
        return -1;
    if (!real)
        real = (int (*)(const char *, int, ...))dlsym(RTLD_NEXT, "open");
    return real(path, flags, mode);
}

int open64(const char *path, int flags, ...)
{
    static int (*real)(const char *, int, ...);
    int mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap;
        va_start(ap, flags);
        mode = va_arg(ap, int);
        va_end(ap);
    }
    if (tray_write_refused(path, flags))
        return -1;
    if (!real)
        real = (int (*)(const char *, int, ...))dlsym(RTLD_NEXT, "open64");
    return real(path, flags, mode);
}

/* libcdio's mmc_read_cd(), with void pointers as above */
int mmc_read_cd(const void *p_cdio, void *p_buf, int32_t i_lsn,
                int expected_sector_type, _Bool b_digital_audio_play,
                _Bool b_sync, uint8_t header_codes, _Bool b_user_data,
                _Bool b_edc_ecc, uint8_t c2_error_information,
                uint8_t subchannel_selection, uint16_t i_blocksize,
                uint32_t i_blocks);
int mmc_read_cd(const void *p_cdio, void *p_buf, int32_t i_lsn,
                int expected_sector_type, _Bool b_digital_audio_play,
                _Bool b_sync, uint8_t header_codes, _Bool b_user_data,
                _Bool b_edc_ecc, uint8_t c2_error_information,
                uint8_t subchannel_selection, uint16_t i_blocksize,
                uint32_t i_blocks)
{
    static int (*real)(const void *, void *, int32_t, int, _Bool, _Bool, uint8_t,
                       _Bool, _Bool, uint8_t, uint8_t, uint16_t, uint32_t);
    const char *mode = getenv("CRIP_C2_MODE");
    if (!mode || !c2_error_information) {
        if (!real)
            real = (int (*)(const void *, void *, int32_t, int, _Bool, _Bool,
                            uint8_t, _Bool, _Bool, uint8_t, uint8_t, uint16_t,
                            uint32_t))dlsym(RTLD_NEXT, "mmc_read_cd");
        return real ? real(p_cdio, p_buf, i_lsn, expected_sector_type,
                           b_digital_audio_play, b_sync, header_codes,
                           b_user_data, b_edc_ecc, c2_error_information,
                           subchannel_selection, i_blocksize, i_blocks) : -2;
    }

    const char *out = getenv("CRIP_C2_OUT");
    if (out) {
        FILE *(*real_fopen)(const char *, const char *) = dlsym(RTLD_NEXT, "fopen");
        FILE *f = real_fopen ? real_fopen(out, "a") : NULL;
        if (f) {
            fprintf(f, "lsn=%ld sectors=%lu\n", (long)i_lsn, (unsigned long)i_blocks);
            fclose(f);
        }
    }
    if (strcmp(mode, "flag") || i_blocksize != 2352 + 294)
        return -1;   /* DRIVER_OP_ERROR */

    int (*read_audio)(const void *, void *, int32_t, uint32_t) =
        (int (*)(const void *, void *, int32_t, uint32_t))
        dlsym(RTLD_NEXT, "cdio_read_audio_sectors");
    uint8_t *audio = malloc((size_t)i_blocks * 2352);
    if (!read_audio || !audio || read_audio(p_cdio, audio, i_lsn, i_blocks) != 0) {
        free(audio);
        return -1;
    }
    const char *flag = getenv("CRIP_C2_FLAG_LSNS");
    for (uint32_t s = 0; s < i_blocks; s++) {
        uint8_t *dst = (uint8_t *)p_buf + (size_t)s * i_blocksize;
        memcpy(dst, audio + (size_t)s * 2352, 2352);
        memset(dst + 2352, 0, 294);
        for (const char *c = flag; c && *c;) {
            char *end;
            long lsn = strtol(c, &end, 10);
            if (end == c)
                break;
            if (lsn == i_lsn + (long)s) {
                dst[2352] = 0x81;        /* bytes 0 and 7 */
                dst[2352 + 293] = 0x01;  /* byte 2351 */
            }
            c = *end == ',' ? end + 1 : end;
        }
    }
    free(audio);
    return 0;
}

FILE *fopen(const char *path, const char *mode)
{
    static FILE *(*real)(const char *, const char *);
    const char *want = getenv("CRIP_BAD_PATH");
    FILE *f;

    if (!real) {
        const char *s = getenv("CRIP_BAD_SECTOR");
        real = dlsym(RTLD_NEXT, "fopen");
        if (s)
            bad_sector = atol(s);
        if ((s = getenv("CRIP_BAD_RUN")) && atol(s) > 0)
            bad_run = atol(s);
        if ((s = getenv("CRIP_BAD_TIMES")))
            bad_times = atol(s);
        if ((s = getenv("CRIP_BAD_GIVES")))
            bad_gives = atol(s);
        if ((s = getenv("CRIP_BAD_CHANCE")))
            bad_chance = atol(s);
        if ((s = getenv("CRIP_BAD_SEED")))
            bad_die = (unsigned)atol(s);
        bad_alone = getenv("CRIP_BAD_ALONE") != NULL;
        if ((s = getenv("CRIP_BAD_ALSO")))
            bad_also = atol(s);
        if ((s = getenv("CRIP_MUTE_ONCE")))
            mute_once = atol(s);
        if ((s = getenv("CRIP_TERM_ALONE")))
            term_alone = atol(s);
        if ((s = getenv("CRIP_BAD_DEAD")))
            bad_dead = atol(s);
        disc_leaves = getenv("CRIP_DISC_GONE") != NULL;
        if ((s = getenv("CRIP_FLIP_SECTOR")))
            flip_sector = atol(s);
        mute_always = getenv("CRIP_MUTE_ALWAYS") != NULL;
        if ((s = getenv("CRIP_MUTE_CHANCE")))
            mute_chance = atol(s);
        if ((s = getenv("CRIP_MUTE_RUN")) && atol(s) > 0)
            mute_run = atol(s);
        if ((s = getenv("CRIP_FLIP_SECTORS")) && atol(s) > 0)
            flip_sectors = atol(s);
        if ((s = getenv("CRIP_FLIP_CYCLE")) && atol(s) > 0)
            flip_cycle = atol(s);
        if ((s = getenv("CRIP_FLIP_RUN")) && atol(s) > 0)
            flip_run = atol(s);
        if ((s = getenv("CRIP_FLIP_CACHE")))
            flip_cache = atol(s);
        if ((s = getenv("CRIP_READ_DELAY_US")) && atol(s) > 0)
            read_delay_us = atol(s);
        if ((s = getenv("CRIP_READS_MOVE")))
            reads_move = atol(s);
        read_hold = getenv("CRIP_READ_HOLD");
        read_hold_out = getenv("CRIP_READ_HOLD_OUT");
        atexit(report);
        atexit(report_flips);
        atexit(report_reads);
    }
    f = real(path, mode);
    if (f && want && strstr(path, want))
        for (int i = 0; i < 16; i++)
            if (!victims[i]) {
                victims[i] = f;
                break;
            }
    return f;
}

/* A closed stream's address can be another file's next */
int fclose(FILE *f)
{
    static int (*real)(FILE *);

    if (!real)
        real = dlsym(RTLD_NEXT, "fclose");
    for (int i = 0; i < 16; i++)
        if (victims[i] == f)
            victims[i] = NULL;
    return real(f);
}

FILE *fopen64(const char *path, const char *mode)
{
    return fopen(path, mode);
}

/* CRIP_NO_TMPFILE makes tmpfile() fail with ENOSPC, as a full disk would, so
 * the refusal of the -Z spool (round 30) can be driven with no full disk.
 * Both names, for the same reason as fopen above. */
FILE *tmpfile(void)
{
    static FILE *(*real)(void);
    if (getenv("CRIP_NO_TMPFILE")) {
        errno = ENOSPC;
        return NULL;
    }
    if (!real)
        real = dlsym(RTLD_NEXT, "tmpfile");
    return real ? real() : NULL;
}

FILE *tmpfile64(void)
{
    return tmpfile();
}

size_t fread(void *ptr, size_t size, size_t n, FILE *f)
{
    static size_t (*real)(void *, size_t, size_t, FILE *);
    if (!real)
        real = dlsym(RTLD_NEXT, "fread");
    if (is_victim(f) && read_delay_us > 0)
        usleep(read_delay_us * (long)((size * n + 2351) / 2352));
    if (is_victim(f) && read_hold) {
        int told = 0;
        while (access(read_hold, F_OK) == 0) {
            if (!told && read_hold_out) {
                int fd = open(read_hold_out, O_WRONLY | O_CREAT, 0644);
                if (fd >= 0)
                    close(fd);
                told = 1;
            }
            struct timespec step = { 0, 10 * 1000 * 1000 };
            while (nanosleep(&step, &step) != 0 && errno == EINTR)
                ;
        }
    }
    if (is_victim(f))
        sectors_read += (long)(size * n) / 2352;
    if (is_victim(f) && bad_sector >= 0) {
        long a = ftell(f), b = a + (long)(size * n);
        if (disc_gone || (a >= 0 && refuses(a, b))) {
            disc_gone = disc_leaves;
            failed_reads++;
            errno = EIO;
            return 0;
        }
    }
    if (is_victim(f) && reads_move > 0) {
        static unsigned moved = 12345;
        moved = moved * 1103515245u + 12345u;
        const long a = ftell(f), by = (long)(moved >> 16) % (2 * reads_move + 1) - reads_move;
        if (a + by * 4 >= 0 && !fseek(f, a + by * 4, SEEK_SET)) {
            const size_t got = real(ptr, size, n, f);
            fseek(f, a + (long)(size * n), SEEK_SET);
            /* The last sectors, moved on, end past the image's end */
            if (got < n)
                memset((char *)ptr + got * size, 0, (n - got) * size);
            return n;
        }
        fseek(f, a, SEEK_SET);
    }
    if (is_victim(f) && (mute_once >= 0 || term_alone >= 0)) {
        long a = ftell(f), b = a + (long)(size * n);
        size_t got = real(ptr, size, n, f);
        for (long s = mute_once, end = s + mute_run; a >= 0 && s >= 0 && s < end; s++) {
            if (s * 2352 < a || (s + 1) * 2352 > b)
                continue;
            if (mute_chance < 0 || falls(mute_chance))
                memset((char *)ptr + (s * 2352 - a), 0, 2352);
            if (!mute_always && mute_chance < 0)
                mute_once = -1;
        }
        if (term_alone >= 0 && a == term_alone * 2352 && b == a + 2352) {
            term_alone = -1;
            raise(SIGTERM);
        }
        return got;
    }
    if (is_victim(f) && flip_sector >= 0) {
        long a = ftell(f);
        size_t got = real(ptr, size, n, f);
        long b = a + (long)(size * got);
        for (long lo = flip_sector * 2352; lo < (flip_sector + flip_sectors) * 2352; lo += 2352) {
            if (a < 0 || lo < a || lo >= b)
                continue;
            if (flip_read_at < 0 || sectors_read - flip_read_at >= flip_cache) {
                flip_last = (unsigned char)(flipped_reads / flip_run % flip_cycle + 1);
                flipped_reads++;
                flip_read_at = sectors_read;
            }
            if (getenv("CRIP_FLIP_SOUND") && lo + 2352 <= b) {
                int16_t sound[1176];
                uint32_t x = 1;
                for (int i = 2 * (int)((flip_last * 2654435761u >> 16) % 250); i > 0; i--)
                    x = x * 1664525 + 1013904223;
                for (int i = 0; i < 1176; i++) {
                    x = x * 1664525 + 1013904223;
                    sound[i] = (int16_t)(x >> 18) * (i & 1 ? 1 : -1);
                }
                memcpy((unsigned char *)ptr + (lo - a), sound, sizeof(sound));
                continue;
            }
            if (getenv("CRIP_FLIP_WORN") && lo + 2352 <= b) {
                uint32_t x = (uint32_t)(flipped_reads * 7919 + lo);
                for (int k = 0; k < 4 && flipped_reads % 3 == 0; k++) {
                    x = x * 1664525 + 1013904223;
                    unsigned char *at = (unsigned char *)ptr + (lo - a) + 4 * (x >> 16) % 1752;
                    for (int i = 0; i < 300; i++) {
                        x = x * 1664525 + 1013904223;
                        at[2 * i] = (unsigned char)(x >> 20);
                    }
                }
                continue;
            }
            ((unsigned char *)ptr)[lo - a] ^= flip_last;
        }
        return got;
    }
    return real(ptr, size, n, f);
}
