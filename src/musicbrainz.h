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

#include <cyanrip_main.h>

/* How a MusicBrainz lookup ended, which decides the exit code (UX F2: our
 * round 42 lap 1 S17, which Platterpus's lap 2 S10 accepted). Each is given
 * its value, which the provider contract's generator reads to tell a stop
 * from going on. */
enum CRIPMbResult {
    CRIP_MB_OK       = 0, /* go on: metadata found, or not needed */
    CRIP_MB_FAILED   = 1, /* the lookup itself failed, so nothing is known: exit 1 */
    CRIP_MB_UNUSABLE = 2, /* MusicBrainz answered, and the run cannot go on
                           * without -a or -t, -N or -R: not found, a stub,
                           * several releases, a refused -R: exit 64 */
};

/* Returns an enum CRIPMbResult */
int crip_fill_metadata(cyanrip_ctx *ctx, int manual_metadata_specified,
                       int release_idx, char *release_str, int discnumber);
