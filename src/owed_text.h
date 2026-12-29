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

#pragma once

#include <stddef.h>
#include <stdio.h>

/* TEXT A FULL DISK HAS NO ROOM FOR YET (US-112).
 *
 * The log and the CUE sheet are written line by line while the tracks fill the
 * same disk. A line that did not fit was lost, though a moment later a track's
 * file that could not be whole was emptied and gave its room back: the log
 * came out with a hole in it and unsigned beside two free megabytes.
 *
 * So what a file did not take is kept, with the place it belongs at, and is
 * written there with the next line that is put, or by crip_owed_pay() as the
 * file ends. `err` is why the last write failed, 0 once the file has it all,
 * and stays where text was lost for good. A run that is killed in between
 * loses what is owed, as it lost it before.
 *
 * A line put in pieces waits here too until its end comes, so a run that is
 * killed leaves whole lines.
 *
 * A pipe or a terminal has no place to go back to: there each piece is written
 * as it is put, and one that did not go is lost. */
typedef struct CRIPOwed {
    char  *text;
    size_t len;
    long   at;
    int    err;
    int    lost;
} CRIPOwed;

/* fopen(path, "wb+") with nothing held back by stdio, which could not be told
 * from what the disk refused: a run that is killed keeps every line it put */
FILE *crip_owed_open(const char *path);

/* Both leave errno as they found it: a library that logs and then reads errno
 * must find its own value there, as crip_read_audio_salvaging() does */
void crip_owed_put(FILE *f, CRIPOwed *o, const char *str, size_t len);
void crip_owed_pay(FILE *f, CRIPOwed *o);

/* Text that will not reach the file, for `err` */
void crip_owed_lost(CRIPOwed *o, int err);

/* Pays, closes `f`, and gives why the file is not whole, or 0 */
int crip_owed_close(FILE *f, CRIPOwed *o);
