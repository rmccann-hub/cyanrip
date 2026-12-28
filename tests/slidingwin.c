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

/* cr_sliding_win(), the time-left estimate's window, against a plain list.
 *
 * It went through every entry twice for each frame read, up to 16,384 of
 * them, and took most of a disc image's rip (US-103). It is a ring with a
 * running sum now, and what a ring gets wrong is its ends: the wrap, a full
 * window, and dropping several at once. So each answer is compared with one
 * worked out from a list of everything ever added, across several times the
 * ring's length, with steps short enough to fill it and long enough to empty
 * it, and with entries added in two time bases.
 */

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

#include "utils.h"

#define N (MAX_ROLLING_WIN_ENTRIES * 5)

static int64_t nums[N], at[N]; /* microseconds */

int main(void)
{
    CRSlidingWinCtx *ctx = calloc(1, sizeof(*ctx));
    const AVRational us = { 1, 1000000 }, ms = { 1, 1000 };
    const int64_t len = 1200;    /* ms, the unit a window's length is given in */
    int64_t now = 0, sum = 0;
    int first = 0, most = 0, emptied = 0, full = 0;
    uint32_t seed = 1;

    if (!ctx || cr_sliding_win(ctx, 0, INT64_MIN, us, len, 1) != 0) {
        printf("FAIL: an empty window is not 0\n");
        return 1;
    }

    for (int i = 0; i < N; i++) {
        seed = seed * 1103515245 + 12345;
        const int r = (seed >> 16) & 0x7fff;
        /* A stretch that fills the window, then steps of up to 40 ms, some
         * past the whole window */
        now += i < N / 2 ? 0 : (r % 997 ? r % 40 : 5000) * 1000;
        nums[i] = r - 9000;
        at[i] = now;
        sum += nums[i];

        const int before = first;
        while (i - first >= MAX_ROLLING_WIN_ENTRIES || now - at[first] > len * 1000)
            sum -= nums[first++];
        const int n = i - first + 1;
        most = FFMAX(most, n);
        full += n == MAX_ROLLING_WIN_ENTRIES;
        emptied += n == 1 && first - before > 1;

        const int64_t mean = i & 1 ? cr_sliding_win(ctx, nums[i], now, us, len * 1000, 1)
                                   : cr_sliding_win(ctx, nums[i], now / 1000, ms, len, 1);
        const int64_t total = cr_sliding_win(ctx, 0, INT64_MIN, ms, len, 0);
        if (mean != sum / n || total != sum) {
            printf("FAIL: entry %d: mean %" PRId64 " and sum %" PRId64 ", want %" PRId64
                   " and %" PRId64 " over %d\n", i, mean, total, sum / n, sum, n);
            return 1;
        }
    }
    free(ctx);

    if (most != MAX_ROLLING_WIN_ENTRIES || full < 1000 || emptied < 5) {
        printf("FAIL: the run never filled or emptied the window: most %d, full %d times, "
               "emptied %d times\n", most, full, emptied);
        return 1;
    }
    printf("ok: %d entries, full %d times, emptied %d times\n", N, full, emptied);
    return 0;
}
