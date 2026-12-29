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


/* THE STEP THAT WRITES EACH FILE AGAIN, KILLED OR FAILED PART WAY.
 *
 * From `.42` a finished track's file is written once its track is ripped, and
 * again at the end with the tags known only then: whole beside the old one,
 * under a name ending in `.part`, which then takes its name (US-102;
 * crip_write_final(), src/cyanrip_encode.c). Its promise is that a kill at
 * any moment of it leaves every file whole. No timer can aim at a moment that
 * lasts milliseconds, so this LD_PRELOAD shim acts at a named call of it.
 *
 *   CRIP_LAST_CALL  the call acted on, before it is made: `open` that makes a
 *                   `.part` file, `write` to one, `fsync` of one, or `rename`
 *                   of one; or `empty`, the open of a `.flac` that empties
 *                   it, or `sync`, the fsync of one
 *   CRIP_LAST_NTH   which such call of the run, from 1
 *   CRIP_LAST_DO    `kill`, which raises SIGKILL, or `fail`, which returns
 *                   the call's failure with ENOSPC, or with the number
 *                   CRIP_LAST_ERRNO gives
 *   CRIP_LAST_SLOW  the end of a file's name, each write() to which takes
 *                   20 ms, or CRIP_LAST_SLOW_MS: the last track's own file, so
 *                   that a step begun before it was whole is killed before it is
 *
 *   CRIP_SYNC_ERRNO  what every fsync() of a file of the rip fails with, as a
 *                   number, for a disk that failed and for a file system that
 *                   has none
 *   CRIP_CLOSE_LOST  the end of a file's name whose close() after writing says
 *                   EDQUOT, as a network drive reports a write it lost
 *   CRIP_CLOSE_OUT  a file made at the first close(), with a line for each one
 *                   of a descriptor that is not the program's to close: 0,
 *                   which the test holds open, or one that is not open
 *   CRIP_NO_EOF     set, a filter graph asked for its end answers `nothing
 *                   yet`, as one that holds a frame back would
 *   CRIP_DISK       a folder that is a disk of CRIP_DISK_SIZE bytes: a write()
 *                   there, and the log's fwrite(), fail with ENOSPC once what
 *                   its files hold comes to that, and go through again when a
 *                   file is emptied or removed
 *   CRIP_NOT_ROOT   set, a file whose mode lets nobody write it does not open
 *                   to be written: root's would, and a test may be run by root
 *   CRIP_NO_MEMORY  a call that fails as with no memory left, from its
 *                   CRIP_LAST_NTH time on: `swr_init`, `avfilter_graph_config`
 *                   or `av_buffer_create`, which makes a queue
 *
 * A run it kills ends by SIGKILL, which nothing else in a test sends, so its
 * exit status is the proof that it fired. A descriptor's path is read through
 * /proc/self/fd, which is Linux's, as the shims are.
 */

/* open() and open64() are two names here, as the program that calls them sees
 * them, and not one renamed to the other */
#undef _FILE_OFFSET_BITS
#undef _FORTIFY_SOURCE
#define _GNU_SOURCE
#include <dirent.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static atomic_int calls;

static int ends_in(const char *path, const char *end)
{
    const size_t n = strlen(path), e = strlen(end);
    return n >= e && !strcmp(path + n - e, end);
}

static int fd_ends_in(int fd, const char *end)
{
    char link[64], path[PATH_MAX];
    const int err = errno;

    snprintf(link, sizeof(link), "/proc/self/fd/%d", fd);
    const ssize_t n = readlink(link, path, sizeof(path) - 1);
    errno = err;
    if (n <= 0)
        return 0;
    path[n] = '\0';
    return ends_in(path, end);
}

static int wanted(const char *call)
{
    const char *want = getenv("CRIP_LAST_CALL");
    return want && !strcmp(want, call);
}

/* How many of `n` more bytes the disk CRIP_DISK has room for, where `fd` is a
 * file on it, or `n`. Its folder has one level of folders, as -D FORMAT has. */
static size_t held_by(const char *folder, int depth)
{
    size_t sum = 0;
    DIR *dir = opendir(folder);
    const struct dirent *e;

    while (dir && (e = readdir(dir))) {
        char path[PATH_MAX];
        struct stat st;
        if (snprintf(path, sizeof(path), "%s/%s", folder, e->d_name) >= (int)sizeof(path) ||
            e->d_name[0] == '.' || lstat(path, &st))
            continue;
        if (S_ISDIR(st.st_mode) && depth)
            sum += held_by(path, depth - 1);
        else if (S_ISREG(st.st_mode))
            sum += st.st_size;
    }
    if (dir)
        closedir(dir);
    return sum;
}

static size_t disk_room(int fd, size_t n)
{
    static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
    const char *disk = getenv("CRIP_DISK"), *size = getenv("CRIP_DISK_SIZE");
    char link[64], path[PATH_MAX];
    const int err = errno;

    if (!disk || !size)
        return n;
    snprintf(link, sizeof(link), "/proc/self/fd/%d", fd);
    const ssize_t len = readlink(link, path, sizeof(path) - 1);
    if (len > 0 && (size_t)len > strlen(disk) && !strncmp(path, disk, strlen(disk))) {
        pthread_mutex_lock(&lock);
        const size_t held = held_by(disk, 1), all = strtoul(size, NULL, 10);
        pthread_mutex_unlock(&lock);
        n = held >= all ? 0 : all - held < n ? all - held : n;
    }
    errno = err;
    return n;
}

/* 1 where the call is to fail */
static int act(void)
{
    const char *nth = getenv("CRIP_LAST_NTH"), *what = getenv("CRIP_LAST_DO");

    if (atomic_fetch_add(&calls, 1) + 1 != atoi(nth ? nth : "1"))
        return 0;
    if (what && !strcmp(what, "kill"))
        kill(getpid(), SIGKILL);
    const char *err = getenv("CRIP_LAST_ERRNO");
    errno = err ? atoi(err) : ENOSPC;
    return 1;
}

static int open_real(const char *sym, const char *path, int flags, mode_t mode)
{
    int (*real)(const char *, int, ...);

    *(void **)&real = dlsym(RTLD_NEXT, sym);
    if (wanted("open") && (flags & O_EXCL) && ends_in(path, ".part") && act())
        return -1;
    struct stat st;
    if (getenv("CRIP_NOT_ROOT") && (flags & O_ACCMODE) != O_RDONLY &&
        !stat(path, &st) && S_ISREG(st.st_mode) && !(st.st_mode & 0222)) {
        errno = EACCES;
        return -1;
    }
    if (wanted("empty") && (flags & O_TRUNC) && ends_in(path, ".flac") && act())
        return -1;
    return real(path, flags, mode);
}

/* Both names: 64-bit file offsets make a program's open() open64() */
#define OPEN(sym)                                                             \
    int sym(const char *path, int flags, ...)                                 \
    {                                                                         \
        va_list ap;                                                           \
        va_start(ap, flags);                                                  \
        const mode_t mode = flags & (O_CREAT | O_TMPFILE) ? va_arg(ap, mode_t) : 0; \
        va_end(ap);                                                           \
        return open_real(#sym, path, flags, mode);                            \
    }
OPEN(open)
OPEN(open64)

ssize_t write(int fd, const void *buf, size_t n)
{
    static ssize_t (*real)(int, const void *, size_t);

    if (!real)
        *(void **)&real = dlsym(RTLD_NEXT, "write");
    const char *slow = getenv("CRIP_LAST_SLOW");
    if (slow && fd_ends_in(fd, slow)) {
        const char *ms = getenv("CRIP_LAST_SLOW_MS");
        usleep(1000 * (ms ? atoi(ms) : 20));
    }
    if (wanted("write") && fd_ends_in(fd, ".part") && act())
        return -1;
    const size_t room = disk_room(fd, n);
    if (n && !room) {
        errno = ENOSPC;
        return -1;
    }
    return real(fd, buf, room);
}

/* stdio's own write() is not a call a shim sees, so the log's is this one */
size_t fwrite(const void *buf, size_t size, size_t n, FILE *to)
{
    static size_t (*real)(const void *, size_t, size_t, FILE *);

    if (!real)
        *(void **)&real = dlsym(RTLD_NEXT, "fwrite");
    if (disk_room(fileno(to), size * n) < size * n) {
        errno = ENOSPC;
        return 0;
    }
    return real(buf, size, n, to);
}

int fsync(int fd)
{
    static int (*real)(int);

    if (!real)
        *(void **)&real = dlsym(RTLD_NEXT, "fsync");
    if (wanted("fsync") && fd_ends_in(fd, ".part") && act())
        return -1;
    if (wanted("sync") && fd_ends_in(fd, ".flac") && act())
        return -1;
    const char *err = getenv("CRIP_SYNC_ERRNO");
    if (err) {
        errno = atoi(err);
        return -1;
    }
    return real(fd);
}

int rename(const char *from, const char *to)
{
    static int (*real)(const char *, const char *);

    if (!real)
        *(void **)&real = dlsym(RTLD_NEXT, "rename");
    if (wanted("rename") && ends_in(from, ".part") && act())
        return -1;
    return real(from, to);
}

int close(int fd)
{
    static int (*real)(int);

    if (!real)
        *(void **)&real = dlsym(RTLD_NEXT, "close");
    const char *lost = getenv("CRIP_CLOSE_LOST");
    const int say = lost && (fcntl(fd, F_GETFL) & O_ACCMODE) != O_RDONLY && fd_ends_in(fd, lost);
    const char *out = getenv("CRIP_CLOSE_OUT");
    if (out) {
        /* Past this file's own open(), and left open: it is read when the
         * run has ended */
        static atomic_int note = -1;
        int none = -1;
        int (*real_open)(const char *, int, ...);
        *(void **)&real_open = dlsym(RTLD_NEXT, "open");
        const int made = atomic_load(&note) < 0 ?
                         real_open(out, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0644) : -1;
        if (made >= 0 && !atomic_compare_exchange_strong(&note, &none, made))
            real(made);
        const int bad = !fd ? 1 : fcntl(fd, F_GETFD) < 0 ? 2 : 0;
        char line[64];
        const int n = snprintf(line, sizeof(line), bad == 1 ? "closed 0\n" :
                               "closed %d, which is not open\n", fd);
        if (bad && write(atomic_load(&note), line, n) < 0) {
            /* the test finds no file and says so */
        }
    }
    const int ret = real(fd);
    if (!say)
        return ret;
    errno = EDQUOT;
    return -1;
}

/* FFmpeg's, by their C names and types enough: AVERROR_EOF is -'EOF ' */
#define AV_EOF (-0x20464f45)
int avfilter_graph_request_oldest(void *graph);
int av_buffersink_get_frame_flags(void *sink, void *frame, int flags);

int avfilter_graph_request_oldest(void *graph)
{
    int (*real)(void *);

    *(void **)&real = dlsym(RTLD_NEXT, "avfilter_graph_request_oldest");
    const int ret = real(graph);
    return ret == AV_EOF && getenv("CRIP_NO_EOF") ? 0 : ret;
}

int av_buffersink_get_frame_flags(void *sink, void *frame, int flags)
{
    int (*real)(void *, void *, int);

    *(void **)&real = dlsym(RTLD_NEXT, "av_buffersink_get_frame_flags");
    const int ret = real(sink, frame, flags);
    return ret == AV_EOF && getenv("CRIP_NO_EOF") ? -EAGAIN : ret;
}

/* 1 where CRIP_NO_MEMORY names this call, from its CRIP_LAST_NTH time on */
static int no_memory(const char *call)
{
    static atomic_int nth;
    const char *want = getenv("CRIP_NO_MEMORY"), *from = getenv("CRIP_LAST_NTH");
    return want && !strcmp(want, call) &&
           atomic_fetch_add(&nth, 1) + 1 >= atoi(from ? from : "1");
}

int swr_init(void *swr);
int swr_init(void *swr)
{
    int (*real)(void *);

    *(void **)&real = dlsym(RTLD_NEXT, "swr_init");
    return no_memory("swr_init") ? -ENOMEM : real(swr);
}

int avfilter_graph_config(void *graph, void *log);
int avfilter_graph_config(void *graph, void *log)
{
    int (*real)(void *, void *);

    *(void **)&real = dlsym(RTLD_NEXT, "avfilter_graph_config");
    return no_memory("avfilter_graph_config") ? -ENOMEM : real(graph, log);
}

void *av_buffer_create(uint8_t *data, size_t size, void (*free_it)(void *, uint8_t *),
                       void *opaque, int flags);
void *av_buffer_create(uint8_t *data, size_t size, void (*free_it)(void *, uint8_t *),
                       void *opaque, int flags)
{
    void *(*real)(uint8_t *, size_t, void (*)(void *, uint8_t *), void *, int);

    *(void **)&real = dlsym(RTLD_NEXT, "av_buffer_create");
    return no_memory("av_buffer_create") ? NULL : real(data, size, free_it, opaque, flags);
}
