/*
 * various OS-feature replacement utilities
 * copyright (c) 2000, 2001, 2002 Fabrice Bellard
 *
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

#pragma once

/* A raw descriptor write and an immediate exit, for the one caller that may
 * not use stdio: the quit signal handler. printf() and friends take locks, and
 * taking a lock the interrupted frame already holds is a self-deadlock -- see
 * on_quit_signal() in cyanrip_main.c, where it was one.
 *
 * write()/_exit() are async-signal-safe by POSIX; _write()/_exit() are the
 * MSVCRT spellings and Windows never delivers these signals asynchronously
 * anyway, so what matters there is only that it compiles and behaves. */
#ifdef _WIN32
#include <io.h>
#include <process.h>
#define CRIP_STDOUT_FD 1
#define crip_write_fd(fd, buf, n) _write((fd), (buf), (unsigned int)(n))
#else
#include <unistd.h>
#define CRIP_STDOUT_FD STDOUT_FILENO
#define crip_write_fd(fd, buf, n) write((fd), (buf), (n))
#endif

#include <libavutil/dict.h>

#ifdef _WIN32
#include <direct.h>
#include <sys/stat.h>
#include <windows.h>
#include <wchar.h>
#include <libavutil/mem.h>

typedef struct __stat64 cyanrip_stat_t;

static inline int utf8towchar(const char *filename_utf8, wchar_t **filename_w)
{
    int num_chars = MultiByteToWideChar(CP_UTF8, 0, filename_utf8, -1, NULL, 0);
    if (num_chars <= 0)
        abort();
    *filename_w = (wchar_t *)av_calloc(num_chars, sizeof(wchar_t));
    MultiByteToWideChar(CP_UTF8, 0, filename_utf8, -1, *filename_w, num_chars);
    return 0;
}

static inline int win32_mkdir(const char *filename_utf8)
{
    wchar_t *filename_w;
    int ret;
    if (utf8towchar(filename_utf8, &filename_w))
        return -1;
    ret = _wmkdir(filename_w);
    av_free(filename_w);
    return ret;
}

static inline int cyanrip_stat(const char *filename_utf8, cyanrip_stat_t* statbuf)
{
    wchar_t *filename_w;
    int ret;
    if (utf8towchar(filename_utf8, &filename_w))
        return -1;
    /* Assume struct stat is the same as struct _stat64, which should be true
     * because Meson sets _FILE_OFFSET_BITS=64 for mingw64 */
    ret = _wstat64(filename_w, statbuf);
    av_free(filename_w);
    return ret;
}

#define mkdir(path, mode) win32_mkdir(path)
#else
#include <sys/stat.h>
typedef struct stat cyanrip_stat_t;
#define cyanrip_stat stat
#endif

/* A file is at `path`: what cyanrip refuses to overwrite without
 * --overwrite-existing (our round 44 lap 3 S33). A directory is not one: a rip
 * cannot overwrite it, and opening it fails with its own line. */
static inline int cyanrip_file_exists(const char *path)
{
    cyanrip_stat_t st;
    return path && !cyanrip_stat(path, &st) && !S_ISDIR(st.st_mode);
}

/* S33's check at a file's open: a file is there that this run did not write.
 * One it wrote is not refused: a -Z re-read reopens its own, and two tracks a
 * naming scheme sends to one file are warned of as overwriting each other.
 * `written` holds each path this run opened (cyanrip_note_written()). */
static inline int cyanrip_would_overwrite(int overwrite_existing,
                                          const AVDictionary *written,
                                          const char *path)
{
    return !overwrite_existing && cyanrip_file_exists(path) &&
           !av_dict_get(written, path, NULL, AV_DICT_MATCH_CASE);
}

static inline void cyanrip_note_written(AVDictionary **written, const char *path)
{
    av_dict_set(written, path, "", AV_DICT_MATCH_CASE);
}

#if defined(__MACH__)
#define HAS_CH_COLUMN 0
#endif

#if defined(HAVE_WMAIN)
#define HAS_CH_LESS 0
#define HAS_CH_MORE 0
#define HAS_CH_COLUMN 0
#define HAS_CH_OR 0
#define HAS_CH_Q 0
#define HAS_CH_ANY 0
#define HAS_CH_FWDSLASH 0
#define HAS_CH_BWDSLASH 0
#define HAS_CH_QUOTES 0
#define HAS_CH_CONTROL 0
#define HAS_NAME_DEVICES 0
#endif

#ifndef HAS_CH_LESS
#define HAS_CH_LESS 1
#endif
#ifndef HAS_CH_MORE
#define HAS_CH_MORE 1
#endif
#ifndef HAS_CH_COLUMN
#define HAS_CH_COLUMN 1
#endif
#ifndef HAS_CH_OR
#define HAS_CH_OR 1
#endif
#ifndef HAS_CH_Q
#define HAS_CH_Q 1
#endif
#ifndef HAS_CH_ANY
#define HAS_CH_ANY 1
#endif
#ifndef HAS_CH_FWDSLASH
#define HAS_CH_FWDSLASH 0 // default should be 0 here
#endif
#ifndef HAS_CH_BWDSLASH
#define HAS_CH_BWDSLASH 1
#endif
#ifndef HAS_CH_QUOTES
#define HAS_CH_QUOTES 1
#endif
#ifndef HAS_CH_CONTROL
#define HAS_CH_CONTROL 1 // U+0001 to U+001F
#endif
#ifndef HAS_NAME_DEVICES
#define HAS_NAME_DEVICES 1 // a file may be named CON, NUL...
#endif
#ifndef OS_DIR_CHAR
#define OS_DIR_CHAR '/'
#endif
