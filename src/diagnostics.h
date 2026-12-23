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

#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>

#include <libavutil/attributes.h>

struct cyanrip_ctx;

/* A machine-readable record of what a run said and how it ended.
 *
 * Off unless -j names a path. It is deliberately not an unconditional extra
 * file in the output directory: a consumer that asserts the exact set of files
 * a rip produced would break, and our own cue_only test scenario is such a
 * consumer. Taking a path rather than deriving one from the naming scheme also
 * means it cannot collide with a track and the caller always knows where to
 * look.
 *
 * The point is the runs that produce no logfile at all. Every refusal between
 * argument parsing and cyanrip_log_init() exits with its reason on stdout and
 * nothing on disk, so a consumer that captures artifacts rather than terminals
 * has no record of why a rip did not happen. This file is written for those
 * runs too -- with the fields it cannot know set to null rather than omitted,
 * so "no disc was opened" and "this build does not report that" stay
 * distinguishable. */

/* Path to write to; NULL or unset disables writing. Recording happens
 * regardless and costs a bounded amount of memory, because messages are
 * printed before the command line has been parsed. */
void crip_diag_enable(const char *path);

/* Whether a record will be written */
int crip_diag_enabled(void);

/* Whether the path crip_diag_enable() was given can be opened for writing,
 * asked before the drive opens: 0, or the errno that says why not. Nothing
 * already at the path is changed, and a file the check made is removed. 0
 * when no path was given. */
int crip_diag_check_path(void);

/* Every cyanrip_log() message, before it is routed anywhere. */
void crip_diag_record(const char *format, va_list args) av_printf_format(1, 0);

/* The same, for a message already formatted: cyanrip_vlog() hands over the
 * text the log received, its values escaped, so the record says what the log
 * says. */
void crip_diag_record_text(const char *text, size_t len);

/* Copy the structured facts out of ctx while it is still alive. Safe to call
 * more than once; the last call wins. Nothing else in this module dereferences
 * ctx, so the file can still be written after it has been freed. */
void crip_diag_snapshot(struct cyanrip_ctx *ctx);

/* Of that, only what the drive declared, for a run that ends before there is
 * a rip to snapshot: the drive answers before the disc is set up, and until
 * .40 a failure between the two left a record naming no drive (US-81). */
void crip_diag_snapshot_drive(const struct cyanrip_ctx *ctx);

/* Add one position paranoia reported for track t, keeping the first
 * CRIP_ERROR_POS_HALF and the last CRIP_ERROR_POS_HALF and counting the
 * middle in t->error_pos_dropped. Called from the paranoia status callback,
 * so it never logs; an allocation that fails counts as a dropped entry
 * rather than vanishing. Freed by crip_error_pos_free(). */
struct cyanrip_track;
void crip_error_pos_add(struct cyanrip_track *t, long lsn, int kind);
void crip_error_pos_free(struct cyanrip_track *t);

/* The same, for one read the cdda layer failed (US-14), keeping the first and
 * last CRIP_FAILED_READS_HALF and counting the middle in
 * t->failed_reads_dropped. Called from inside the cdda layer's read, so it
 * never logs. Freed by crip_failed_reads_free(). */
struct CRIPFailedRead;
void crip_failed_read_add(struct cyanrip_track *t, const struct CRIPFailedRead *e);
void crip_failed_reads_free(struct cyanrip_track *t);
/* --read-c2's record (our round 44 lap 3 S17): a read whose C2 pointers
 * flagged `nb_flagged` bytes, the first `kept` of whose offsets are given.
 * Freed by crip_c2_reads_free(). */
void crip_c2_read_add(struct cyanrip_track *t, int32_t lsn, long sectors,
                      const uint32_t *offsets, int kept, uint32_t nb_flagged);
void crip_c2_reads_free(struct cyanrip_track *t);
/* .38: a read whose C2 form did not complete, kept with its time among the
 * first CRIP_C2_READS_MAX; the caller counts it in c2_refused_reads. Freed
 * by crip_c2_reads_free(). */
void crip_c2_refused_add(struct cyanrip_track *t, int32_t lsn, long sectors);

/* .38's times (our round 45 lap 1 S13 (f) and S17, accepted in Platterpus's
 * lap 2 S11 and S12). crip_diag_note_open() is called once the drive opens;
 * crip_diag_clock() then gives the milliseconds since, from a monotonic
 * clock, and the wall clock in microseconds since the epoch, -1 and 0, both
 * unknown, before the open; crip_diag_note_cdda_read() notes the first audio
 * read asked of the cdda layer, and the rest are ignored. Neither logs. */
void crip_diag_note_open(void);
void crip_diag_clock(int64_t *ms_since_open, int64_t *wall_us);
void crip_diag_note_cdda_read(int32_t lsn);

/* The value main() is about to return. */
void crip_diag_set_exit(int code);

/* Write the file. Registered with atexit() by crip_diag_enable(), so every
 * path out of main() is covered rather than the ones someone remembered.
 * Idempotent. */
void crip_diag_write(void);
