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

/* A SPURIOUS WAKEUP IS CONSTRUCTIBLE, so it does not have to be waited for.
 *
 * pthread_cond_wait() is permitted by POSIX to return without the predicate
 * holding, and the FIFO's three waits were guarded by a single `if` rather
 * than a `while`. That is not a style point here: with the `if`, fifo_pop()
 * fell through to `out = ctx->queued[0]` with num_queued still 0 -- reading a
 * slot nothing had written -- and then decremented num_queued to -1.
 *
 * Waiting for a real spurious wakeup would give a test that fails once a year
 * on somebody else's machine. But from the WAITER's point of view a spurious
 * wakeup is exactly "the condition variable was signalled and the predicate
 * did not change", and that can be produced deliberately: signal cond_in with
 * the queue still empty. The waiter cannot tell the difference, which is the
 * whole point -- it must not be able to.
 *
 * This includes fifo_frame.h rather than linking it, for the same reason
 * tests/subq.c includes pregap.c: the struct and its condition variables are
 * private to the translation unit, and reaching them is what makes the
 * scenario constructible at all.
 */

#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

/* The .c, not the .h: SNAME (CRFrameFIFO) and its condition
 * variables are defined inside fifo_template.c and are private to
 * the translation unit that includes it. Reaching them is what makes
 * a spurious wakeup constructible, and this is the same move
 * tests/subq.c makes with pregap.c. */
#include "../src/fifo_frame.c"

/* nanosleep, not usleep: the build compiles with -D_XOPEN_SOURCE=700, and
 * POSIX 2008 removed usleep -- so it is not declared and -Werror=implicit-
 * function-declaration turns that into a build failure. Compiling this file
 * with a bare `gcc` outside the project's flags did NOT catch it, which is
 * the reason to build the way the build builds. */
static void nap_ms(long ms)
{
    struct timespec ts = { ms / 1000, (ms % 1000) * 1000000L };
    nanosleep(&ts, NULL);
}

static int failures;

static void check(int cond, const char *what)
{
    printf("%-58s %s\n", what, cond ? "ok" : "FAIL");
    if (!cond)
        failures++;
}

/* The waiter's result, so the main thread can see what it got back. */
struct popper {
    AVBufferRef *fifo;
    AVFrame *got;
    /* ATOMIC, because the popper thread writes it and main reads it in a spin
     * loop with no lock between them. That is a data race even though every
     * run of it happens to work, and ThreadSanitizer says so: it was the ONLY
     * warning this test produced, and it was in the harness rather than in the
     * FIFO under test. A test that races is not a test of anything. */
    atomic_int returned;
};

static void *pop_thread(void *arg)
{
    struct popper *p = arg;
    p->got = cr_frame_fifo_pop(p->fifo);
    atomic_store(&p->returned, 1);
    return NULL;
}

/* Signal the condition variable a blocked popper waits on, with the queue
 * still empty. This is not a trick: from the waiter's side it is exactly what
 * a spurious return looks like, and the waiter must not be able to tell.
 *
 * The lock is held across the signal so this cannot race with the waiter
 * re-acquiring it -- and so the waiter is genuinely inside pthread_cond_wait
 * when the signal lands. cr_frame_fifo_create() returns an AVBufferRef whose
 * data is the CRFrameFIFO, which is how every function in the template
 * reaches it; this is the same access rather than a new one. */
static void signal_in_with_nothing_queued(AVBufferRef *ref)
{
    CRFrameFIFO *ctx = (CRFrameFIFO *)ref->data;
    pthread_mutex_lock(&ctx->lock);
    pthread_cond_signal(&ctx->cond_in);
    pthread_mutex_unlock(&ctx->lock);
}

/* EVERY FRAME COMES OUT ONCE AND IN ORDER, whatever the pushes and pops
 * between, with a count for each queued frame the queue still holds. Runs of
 * pushes and pops of many lengths, so the queue is emptied, half emptied and
 * grown with its first places free. */
static void order(AVBufferRef *fifo, AVFrame *f)
{
    int64_t in = 0, out = 0;
    int wrong = 0;

    for (int run = 1; run < 400; run++) {
        for (int i = 0; i < run * 7 % 61; i++) {
            f->pts = in++;
            wrong += cr_frame_fifo_push(fifo, f) != 0;
        }
        for (int i = 0; i < run * 13 % 59 && out < in; i++) {
            AVFrame *p = cr_frame_fifo_peek(fifo), *g = cr_frame_fifo_pop(fifo);
            wrong += !p || !g || p->pts != out || g->pts != out;
            out++;
            av_frame_free(&p);
            av_frame_free(&g);
        }
        wrong += cr_frame_fifo_get_size(fifo) != in - out;
    }
    check(in > 10000 && in > out, "frames were pushed, and some are still queued");
    check(!wrong, "every frame popped is the next one pushed");
    /* What is left is freed with the queue, which a sanitizer build checks */
}

/* A POP COSTS THE SAME AT ANY LENGTH. A file is written from a queue that
 * already holds the track whole. Each pop moved all that was behind it until
 * 2026-12-29: a 74-minute track took 25 s where it takes 2. The time of a
 * queue four times as long is compared, which no slow machine changes: about
 * 4 times where a pop costs the same, 16 or more where it does not. */
static double empty_queue(int n)
{
    AVBufferRef *fifo = cr_frame_fifo_create(-1, 0);
    struct timespec a, b;
    int bad = !fifo;

    for (int i = 0; !bad && i < n; i++)
        bad = cr_frame_fifo_push(fifo, NULL) != 0;
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (int i = 0; !bad && i < n; i++)
        bad = cr_frame_fifo_pop(fifo) != NULL;
    clock_gettime(CLOCK_MONOTONIC, &b);
    check(!bad && !cr_frame_fifo_get_size(fifo), "a long queue is filled and emptied");
    av_buffer_unref(&fifo);
    return (b.tv_sec - a.tv_sec) + (b.tv_nsec - a.tv_nsec) / 1e9;
}

static void cost(void)
{
    const int n = 50000;
    double best = INFINITY;

    for (int i = 0; i < 5 && best >= 10; i++) {
        const double one = empty_queue(n), four = empty_queue(4 * n);
        printf("  %i entries: %.4f s, %i: %.4f s\n", n, one, 4 * n, four);
        best = FFMIN(best, four / one);
    }
    check(best < 10, "a queue four times as long takes under ten times as long");
}

int main(void)
{
    /* BLOCK_NO_INPUT: a pop on an empty queue waits rather than returning. */
    AVBufferRef *fifo = cr_frame_fifo_create(-1, FRAME_FIFO_BLOCK_NO_INPUT);
    check(!!fifo, "fifo_create returns a fifo");
    if (!fifo)
        return 1;

    struct popper p = { .fifo = fifo, .got = NULL };
    atomic_init(&p.returned, 0);
    pthread_t th;
    check(pthread_create(&th, NULL, pop_thread, &p) == 0,
          "a popper thread starts and blocks on an empty queue");

    /* Let it reach the wait. There is no portable way to observe that it has,
     * so this sleeps generously and then checks it has NOT returned -- which
     * is itself the assertion that it really did block. */
    nap_ms(200);
    check(atomic_load(&p.returned) == 0, "the popper is still blocked before any signal");

    /* THE SPURIOUS WAKEUP. Signal the condition variable the popper waits on,
     * without queueing anything. Indistinguishable, to the waiter, from the
     * spurious return POSIX allows. */
    signal_in_with_nothing_queued(fifo);
    nap_ms(200);

    check(atomic_load(&p.returned) == 0,
          "a signal with nothing queued does NOT wake the popper through");

    /* Now a real push. The popper must come back with the frame, and exactly
     * once -- so this also proves the loop above did not eat the real wakeup. */
    /* A REAL frame, with a buffer. An empty av_frame_alloc() clones to NULL,
     * so the push would queue NULL -- the end-of-stream sentinel -- and the
     * popper would correctly return NULL, which reads exactly like the defect
     * this test is here to catch. Checked, not assumed: that is what the first
     * run of this file did. */
    AVFrame *f = av_frame_alloc();
    check(!!f, "a frame is allocated for the real push");
    if (f) {
        f->format = AV_SAMPLE_FMT_S16;
        f->nb_samples = 64;
        f->sample_rate = 44100;
        av_channel_layout_default(&f->ch_layout, 2);
        check(av_frame_get_buffer(f, 0) == 0, "the frame gets a real buffer");
    }
    check(cr_frame_fifo_push(fifo, f) == 0, "the real push succeeds");

    for (int i = 0; i < 200 && !atomic_load(&p.returned); i++)
        nap_ms(10);
    check(atomic_load(&p.returned) == 1, "the popper returns once something is queued");
    pthread_join(th, NULL);
    check(p.got != NULL, "the popper returns a frame, not NULL");

    check(cr_frame_fifo_get_size(fifo) == 0,
          "the queue is empty again, so num_queued did not go negative");

    order(fifo, f);
    cost();

    av_frame_free(&f);
    av_frame_free(&p.got);
    av_buffer_unref(&fifo);

    printf("\n%s\n", failures ? "FAILURES" : "all checks passed");
    return failures ? 1 : 0;
}
