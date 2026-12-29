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

#include <errno.h>
#include <libavutil/dict.h>

/* Over a disk's quota, which Windows calls a full disk */
#ifndef EDQUOT
#define EDQUOT ENOSPC
#endif

#ifdef _WIN32
#include <direct.h>
#include <fcntl.h>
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

static inline int cyanrip_remove(const char *filename_utf8)
{
    wchar_t *filename_w;
    utf8towchar(filename_utf8, &filename_w);
    const int ret = _wremove(filename_w);
    av_free(filename_w);
    return ret;
}

/* rename() refuses a name that is taken here */
static inline int cyanrip_replace(const char *from_utf8, const char *to_utf8)
{
    wchar_t *from_w, *to_w;
    utf8towchar(from_utf8, &from_w);
    utf8towchar(to_utf8, &to_w);
    const int ok = MoveFileExW(from_w, to_w, MOVEFILE_REPLACE_EXISTING |
                                             MOVEFILE_WRITE_THROUGH);
    const DWORD err = ok ? 0 : GetLastError();
    av_free(from_w);
    av_free(to_w);
    /* A program that has the file open, a player say, keeps it from being
     * replaced here */
    if (!ok)
        errno = err == ERROR_ACCESS_DENIED || err == ERROR_SHARING_VIOLATION ? EACCES :
                err == ERROR_DISK_FULL ? ENOSPC : EIO;
    return ok ? 0 : -1;
}

/* A new, empty file, made by this call and by no other: 0, or -1 and errno,
 * EEXIST where something has the name. It takes its folder's permissions, so
 * there is nothing of `like` to give it. */
static inline int cyanrip_make_like(const char *filename_utf8, const char *like)
{
    wchar_t *filename_w;
    utf8towchar(filename_utf8, &filename_w);
    const int fd = _wopen(filename_w, _O_WRONLY | _O_CREAT | _O_EXCL | _O_BINARY,
                          _S_IREAD | _S_IWRITE);
    const int err = errno;
    av_free(filename_w);
    if (fd >= 0)
        return _close(fd);
    errno = err;
    return -1;
}

static inline int cyanrip_finish_like(const char *filename_utf8, const char *like)
{
    return 0;
}

/* MOVEFILE_WRITE_THROUGH is as much as is asked for here */
static inline int cyanrip_sync(const char *filename_utf8)
{
    return 0;
}

static inline int cyanrip_lone_file(const char *filename_utf8)
{
    cyanrip_stat_t st;
    return !cyanrip_stat(filename_utf8, &st) && S_ISREG(st.st_mode);
}

/* What stat() calls a file's number is 0 for every file here */
static inline int win32_file_id(const char *filename_utf8, BY_HANDLE_FILE_INFORMATION *id)
{
    wchar_t *filename_w;
    utf8towchar(filename_utf8, &filename_w);
    const HANDLE file = CreateFileW(filename_w, 0,
                                    FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                                    NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
    av_free(filename_w);
    if (file == INVALID_HANDLE_VALUE)
        return -1;
    const int ok = GetFileInformationByHandle(file, id);
    CloseHandle(file);
    return ok ? 0 : -1;
}

static inline int cyanrip_same_file(const char *a_utf8, const char *b_utf8)
{
    BY_HANDLE_FILE_INFORMATION a, b;
    return !win32_file_id(a_utf8, &a) && !win32_file_id(b_utf8, &b) &&
           a.dwVolumeSerialNumber == b.dwVolumeSerialNumber &&
           a.nFileIndexHigh == b.nFileIndexHigh && a.nFileIndexLow == b.nFileIndexLow;
}
#else
#include <fcntl.h>
#include <stdio.h>
#include <sys/stat.h>
typedef struct stat cyanrip_stat_t;
#define cyanrip_stat stat
#define cyanrip_remove remove
#define cyanrip_replace rename

/* What was written to `path` is on the disk and not only in the system's
 * memory, or -1 and errno where the disk says it is not: EIO, ENOSPC or
 * EDQUOT. Any other answer is a file system, a network one say, that cannot
 * do it or cannot tell, and the writes themselves were each checked. */
static inline int cyanrip_sync(const char *path)
{
    const int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return 0;
    const int ret = fsync(fd), err = errno;
    close(fd);
    errno = err;
    return ret && (err == EIO || err == ENOSPC || err == EDQUOT) ? -1 : 0;
}

/* A new, empty file, made by this call and by no other, with the owner, group
 * and mode of `like`, which it is to replace: 0, or -1 and errno, EEXIST where
 * something has the name. EPERM where it cannot be made alike, as where `like`
 * is another person's: then there is none. Its owner can write it whatever the
 * mode of `like`, until cyanrip_finish_like(): a umask of 0222 makes every
 * file of a rip read-only, and the new one is opened again to be written. */
static inline int cyanrip_make_like(const char *path, const char *like)
{
    struct stat want, got;
    if (stat(like, &want))
        return -1;
    const int fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0666);
    if (fd < 0)
        return -1;
    /* The owner first, since changing it can clear bits of the mode. What
     * came of each is asked and not assumed: a mounted folder may give every
     * file one owner and mode and refuse to change them. */
    int err = fstat(fd, &got) ? errno : 0;
    if (!err && (got.st_uid != want.st_uid || got.st_gid != want.st_gid) &&
        fchown(fd, want.st_uid, want.st_gid))
        err = EPERM;
    const mode_t mode = (want.st_mode & 07777) | S_IRUSR | S_IWUSR;
    if (!err && (got.st_mode & 07777) != mode && fchmod(fd, mode))
        err = EPERM;
    if (close(fd) && !err)
        err = errno;
    if (!err)
        return 0;
    remove(path);
    errno = err;
    return -1;
}

/* Once it is written, the mode of `like` as it is now: 0, or -1 and errno */
static inline int cyanrip_finish_like(const char *path, const char *like)
{
    struct stat want, got;
    if (stat(like, &want) || stat(path, &got))
        return -1;
    return got.st_mode == want.st_mode ? 0 : chmod(path, want.st_mode & 07777);
}

/* `path` is an ordinary file with this one name: one a rename can replace
 * and leave nothing else changed. A symbolic link, a second hard link or a
 * device is not. */
static inline int cyanrip_lone_file(const char *path)
{
    struct stat st;
    return !lstat(path, &st) && S_ISREG(st.st_mode) && st.st_nlink == 1;
}

/* Two names of one file that is there: what no comparison of the names can
 * tell, since a file system may take Intro.flac and intro.flac for one, as
 * those of macOS and Windows do, or a letter with its accent apart from it */
static inline int cyanrip_same_file(const char *a, const char *b)
{
    struct stat sa, sb;
    return !stat(a, &sa) && !stat(b, &sb) && sa.st_dev == sb.st_dev && sa.st_ino == sb.st_ino;
}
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
 * One it wrote is not for this to refuse: a cover's can be the same for two
 * formats, and a track's is refused before it (crip_refuse_at_open()).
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
#define HAS_CH_FOLDER_QUOTES 0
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
/* Kept in no name, on any system: a CUE sheet's FILE has no way to write
 * either, so `"Heroes".flac` ended its name at the second quote, and a line
 * break in a title began a line of the sheet's own */
#ifndef HAS_CH_QUOTES
#define HAS_CH_QUOTES 0
#endif
/* But in what -D itself says: a sheet names no folder of -D's, and with one in
 * it, `/music/12" singles`, the rip has to go there and not beside it */
#ifndef HAS_CH_FOLDER_QUOTES
#define HAS_CH_FOLDER_QUOTES 1
#endif
#ifndef HAS_CH_CONTROL
#define HAS_CH_CONTROL 0 // U+0001 to U+001F
#endif
#ifndef HAS_NAME_DEVICES
#define HAS_NAME_DEVICES 1 // a file may be named CON, NUL...
#endif
#ifndef OS_DIR_CHAR
#define OS_DIR_CHAR '/'
#endif
