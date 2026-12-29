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

#include <errno.h>
#include <string.h>

#include <libavutil/mem.h>

#include "owed_text.h"

FILE *crip_owed_open(const char *path)
{
    FILE *f = fopen(path, "wb+");
    if (f)
        setvbuf(f, NULL, _IONBF, 0);
    return f;
}

void crip_owed_lost(CRIPOwed *o, int err)
{
    /* The first, which says what went wrong */
    if (!o->lost)
        o->err = err ? err : EIO;
    o->lost = 1;
}

void crip_owed_pay(FILE *f, CRIPOwed *o)
{
    const int saved_errno = errno;

    if (!o->len)
        return;
    clearerr(f);
    errno = 0;
    if (!fseek(f, o->at, SEEK_SET) && fwrite(o->text, 1, o->len, f) == o->len) {
        av_freep(&o->text);
        o->len = 0;
        if (!o->lost)
            o->err = 0;
    } else {
        if (!o->lost)
            o->err = errno ? errno : EIO;
        clearerr(f);
    }
    errno = saved_errno;
}

void crip_owed_put(FILE *f, CRIPOwed *o, const char *str, size_t len)
{
    const int saved_errno = errno;

    if (!len)
        return;
    const int ends_line = str[len - 1] == '\n';
    if (!o->len) {
        o->at = ftell(f);
        const int lands = (ends_line || o->at < 0) && fwrite(str, 1, len, f) == len;
        if (!lands && o->at < 0)
            crip_owed_lost(o, errno);
        if (lands || o->at < 0) {
            errno = saved_errno;
            return;
        }
    }

    char *grown = av_realloc(o->text, o->len + len);
    if (grown) {
        memcpy(grown + o->len, str, len);
        o->text = grown;
        o->len += len;
        if (ends_line)
            crip_owed_pay(f, o);
    } else {
        crip_owed_lost(o, errno);
    }
    errno = saved_errno;
}

int crip_owed_close(FILE *f, CRIPOwed *o)
{
    crip_owed_pay(f, o);
    av_freep(&o->text);
    o->len = 0;
    /* A network drive may say only now that what was written is lost */
    errno = 0;
    if (fclose(f) == EOF && !o->err)
        crip_owed_lost(o, errno);
    return o->err;
}
