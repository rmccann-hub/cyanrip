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

#include "utils.h"
#include <libavutil/avstring.h>
#include <libavutil/mem.h>

int64_t cr_sliding_win(CRSlidingWinCtx *ctx, int64_t num, int64_t pts,
                       AVRational tb, int64_t len, int do_avg)
{
    if (pts != INT64_MIN) {
        while (ctx->num_entries) {
            const struct CRSlidingWinEntry *old = &ctx->entries[ctx->first];
            const int64_t until = av_add_stable(old->tb, old->pts, tb, len);

            if (ctx->num_entries < MAX_ROLLING_WIN_ENTRIES &&
                av_compare_ts(until, old->tb, pts, tb) >= 0)
                break;
            ctx->sum -= old->num;
            ctx->first = (ctx->first + 1) % MAX_ROLLING_WIN_ENTRIES;
            ctx->num_entries--;
        }

        ctx->entries[(ctx->first + ctx->num_entries++) % MAX_ROLLING_WIN_ENTRIES] =
            (struct CRSlidingWinEntry){ .num = num, .pts = pts, .tb = tb };
        ctx->sum += num;
    }

    return do_avg && ctx->num_entries ? ctx->sum / ctx->num_entries : ctx->sum;
}

char *cr_ffmpeg_file_path(const char *path)
{
    const char *file_proto = "file:";
    const int len = strlen(path) + strlen(file_proto) + 1;
    char *rep_str = av_mallocz(len);
    if (!rep_str)
        return NULL;

    av_strlcpy(rep_str, file_proto, len);
    av_strlcat(rep_str, path, len);
    return rep_str;
}
