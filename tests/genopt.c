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

#include <stdio.h>
#include <stdarg.h>
#include <string.h>

#include <libavutil/attributes.h>

/* Keep the parser's messages, rather than printing them: the last one, and
 * all of them since reset_out() */
static char last_msg[512];
static char all_out[16384];
static void reset_out(void) { last_msg[0] = all_out[0] = '\0'; }
static void test_log(void *ctx, int level, const char *fmt, ...)
    av_printf_format(3, 4);
static void test_log(void *ctx, int level, const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    vsnprintf(last_msg, sizeof(last_msg), fmt, args);
    va_end(args);
    strncat(all_out, last_msg, sizeof(all_out) - strlen(all_out) - 1);
}
#define GEN_OPT_LOG test_log
#define GEN_OPT_LOG_INFO 0
#define GEN_OPT_LOG_ERROR 1

/* As cyanrip sets them (its round 44 lap 3 S26 to S28) */
#define GEN_OPT_PROGNAME "prog"
#define GEN_OPT_ERROR_TAIL " See prog --help."
#define GEN_OPT_HELP_HEAD "Usage: prog [options]\n\nExamples:\n    prog -s 6\n\n"
#define GEN_OPT_HELP_GENERAL "General options"
#define GEN_OPT_HELP_FOOT "The rest: see the README."
#define GEN_OPT_HELP_WIDTH() 40
#define GEN_OPT_WITHHOLD_REFUSED_VALUE

#include "genopt.h"

static int fails = 0;

#define CHECK(cond)                                                    \
    do {                                                               \
        if (!(cond)) {                                                 \
            printf("FAIL: %s:%i: %s\n", __func__, __LINE__, #cond);    \
            fails++;                                                   \
        }                                                              \
    } while (0)

/* The parser writes into its arguments, so give it copies */
static char argbuf[32][128];
static char *args[33];
static int set_args(const char *first, ...)
{
    va_list ap;
    int argc = 0;
    args[argc] = strcpy(argbuf[argc], "prog");
    argc++;

    va_start(ap, first);
    for (const char *a = first; a; a = va_arg(ap, const char *)) {
        args[argc] = strcpy(argbuf[argc], a);
        argc++;
    }
    va_end(ap);
    args[argc] = NULL;

    return argc;
}

/* The options under test, as cyanrip declares its own */
#define DECLARE_OPTS                                                                  \
    GEN_OPT_INIT(opts_list, 16);                                                      \
    GEN_OPT_ONE(opts_list, int32_t, offset, "s", 1, 1, 0, INT32_MIN, INT32_MAX, "");  \
    GEN_OPT_ONE(opts_list, int32_t, repeat_rips, "Z", 1, 1, 0, 0, INT32_MAX, "");     \
    GEN_OPT_ONE(opts_list, int64_t, big, "g", 1, 1, 0, INT64_MIN, INT64_MAX, "");     \
    GEN_OPT_ONE(opts_list, uint32_t, unsig, "u", 1, 1, 7, 0, UINT32_MAX, "");         \
    GEN_OPT_ONE(opts_list, float, bitrate, "b", 1, 1, 256.0f, 0.0f, 10000.0f, "");    \
    GEN_OPT_ONE(opts_list, char *, device, "d", 1, 1, NULL, 0, 0, "");                \
    GEN_OPT_ONE(opts_list, bool, no_accurip, "A", 0, 0, 0, 0, 0, "");                 \
    GEN_OPT_ONE(opts_list, bool, no_musicbrainz, "N", 0, 0, 0, 0, 0, "");             \
    GEN_OPT_ONE(opts_list, GEN_OPT_RATIONAL, rate, "q", 1, 1, ((GEN_OPT_RATIONAL){ 1, 1 }), \
                0, 1000, "");                                                         \
    GEN_OPT_ARR(opts_list, char *, outputs, "o", ',', 0, 4, 0, 0, "");                \
    GEN_OPT_ARR(opts_list, int32_t, tracks, "l", ',', 0, 8, 0, 198, "");              \
    GEN_OPT_ARR(opts_list, char *, track_meta, "t", 0, 0, 4, 0, 0, "")

static void test_values(void)
{
    DECLARE_OPTS;
    int argc = set_args("-s", "-6", "--repeat-rips", "3", "-b", "320.5", "-d",
                        "/dev/sr1", "-A", "-q", "30000/1001", NULL);
    CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
    CHECK(offset == -6);
    CHECK(repeat_rips == 3);
    CHECK(bitrate == 320.5f);
    CHECK(device && !strcmp(device, "/dev/sr1"));
    CHECK(no_accurip && !no_musicbrainz);
    CHECK(rate.num == 30000 && rate.den == 1001);

    /* Untouched options keep their defaults */
    CHECK(unsig == 7 && big == 0);
    CHECK(!opts_list[2].present && !opts_list[3].present);
}

static void test_arrays(void)
{
    /* A separator splits one argument, and respecifying replaces the list */
    {
        DECLARE_OPTS;
        int argc = set_args("-o", "flac,mp3", "-l", "1,2,3", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
        CHECK(opts_list[9].nb_vals == 2);
        CHECK(!strcmp(outputs[0], "flac") && !strcmp(outputs[1], "mp3"));
        CHECK(opts_list[10].nb_vals == 3 && tracks[2] == 3);
    }
    {
        DECLARE_OPTS;
        int argc = set_args("-o", "flac,mp3,opus", "-o", "wav", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
        CHECK(opts_list[9].nb_vals == 1);
        CHECK(!strcmp(outputs[0], "wav") && !outputs[1] && !outputs[2]);
    }

    /* No separator takes one value per flag, appending */
    {
        DECLARE_OPTS;
        int argc = set_args("-t", "1=title=a:artist=b", "-t", "2=title=c,d", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
        CHECK(opts_list[11].nb_vals == 2);
        CHECK(!strcmp(track_meta[0], "1=title=a:artist=b"));
        CHECK(!strcmp(track_meta[1], "2=title=c,d"));
    }

    /* Too many values, either way */
    {
        DECLARE_OPTS;
        int argc = set_args("-o", "a,b,c,d,e", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == -EINVAL);
    }
    {
        DECLARE_OPTS;
        int argc = set_args("-t", "1", "-t", "2", "-t", "3", "-t", "4", "-t", "5", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == -EINVAL);
    }

    /* Array elements are range checked one by one */
    {
        DECLARE_OPTS;
        int argc = set_args("-l", "1,199", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == -EINVAL);
    }
}

static void test_respecified(void)
{
    DECLARE_OPTS;
    int argc = set_args("-s", "6", "--offset", "12", "-d", "a", "-d", "b", NULL);
    CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
    CHECK(offset == 12);
    CHECK(!strcmp(device, "b"));
}

/* Each must fail to parse */
static void test_rejected(const char *what, ...)
{
    va_list ap;
    const char *a[8] = { NULL };
    int n = 0;
    va_start(ap, what);
    while (n < 7 && (a[n] = va_arg(ap, const char *)))
        n++;
    va_end(ap);

    DECLARE_OPTS;
    int argc = set_args(a[0], a[1], a[2], a[3], a[4], a[5], a[6], NULL);
    if (GEN_OPT_PARSE(NULL, opts_list, argc, args) != -EINVAL) {
        printf("FAIL: %s was accepted\n", what);
        fails++;
    }
}

static void test_errors(void)
{
    test_rejected("unknown flag", "-x", NULL);
    test_rejected("missing value", "-s", NULL);
    test_rejected("not a number", "-s", "abc", NULL);
    test_rejected("trailing garbage", "-s", "12a", NULL);
    test_rejected("empty number", "-s", "", NULL);
    test_rejected("out of range", "-Z", "-1", NULL);
    test_rejected("int32 overflow", "-s", "2147483648", NULL);
    test_rejected("int64 overflow", "-g", "99999999999999999999", NULL);
    test_rejected("int64 underflow", "-g", "-99999999999999999999", NULL);
    test_rejected("negative unsigned", "-u", "-1", NULL);
    test_rejected("unsigned overflow", "-u", "4294967296", NULL);
    test_rejected("float out of range", "-b", "10001", NULL);
    test_rejected("float NaN", "-b", "nan", NULL);
    test_rejected("float infinity", "-b", "inf", NULL);
    test_rejected("rational without slash", "-q", "30", NULL);
    test_rejected("rational garbage", "-q", "30/x", NULL);

    /* The one compromise left against getopt: no value attached to a short
     * flag, and no letter that takes a value in a group */
    test_rejected("attached short value", "-s100", NULL);
    test_rejected("value-taking letter grouped", "-NAs", "6", NULL);
    test_rejected("unknown letter grouped", "-NAx", NULL);
    test_rejected("value given to a switch", "--no-accurip=1", NULL);
    test_rejected("a word, not an option", "file.cue", NULL);
    test_rejected("a dash alone", "-", NULL);
    test_rejected("an option after --", "--", "-A", NULL);

    /* Long names take dashes, not the underscores of the variable names */
    test_rejected("underscored long name", "--repeat_rips", "1", NULL);
}

/* Each refusal names the flag as typed and ends by pointing at --help, and a
 * value nothing read is not repeated (S27, S28) */
static void test_messages(void)
{
    static const struct { const char *a[4]; const char *want; } cases[] = {
        { { "-s", "abc" },        "-s: \"abc\" is not a whole number. See prog --help.\n" },
        { { "--offset=abc" },     "--offset: \"abc\" is not a whole number. See prog --help.\n" },
        { { "-Z", "-1" },         "-Z: -1 is outside 0 to 2147483647. See prog --help.\n" },
        { { "-u", "-1" },         "-u: -1 is outside 0 to 4294967295. See prog --help.\n" },
        { { "-b", "x" },          "-b: \"x\" is not a number. See prog --help.\n" },
        { { "--bitrate", "1e9" }, "--bitrate: 1e9 is outside 0 to 10000. See prog --help.\n" },
        { { "-q", "30" },         "-q: \"30\" is not a ratio such as 1/2. See prog --help.\n" },
        { { "-s" },               "-s needs a value. See prog --help.\n" },
        { { "-o", "a,b,c,d,e" },  "-o takes at most 4 values. See prog --help.\n" },
        { { "--bogus" },          "Unknown option --bogus. See prog --help.\n" },
        { { "--ofset", "6" },     "Unknown option --ofset. Did you mean --offset? See prog --help.\n" },
        { { "--ofset=secret" },   "Unknown option --ofset=[withheld]. Did you mean --offset? See prog --help.\n" },
        { { "-offset" },          "Unknown option -offset. Did you mean --offset? See prog --help.\n" },
        { { "--no-acurip" },      "Unknown option --no-acurip. Did you mean --no-accurip? See prog --help.\n" },
        { { "-NAs", "6" },        "-NAs: -s takes a value, so it cannot be grouped. See prog --help.\n" },
        { { "-NAx" },             "Unknown option -NAx. See prog --help.\n" },
        { { "--no-accurip=1" },   "--no-accurip takes no value. See prog --help.\n" },
        { { "file.cue" },         "Unexpected argument \"file.cue\": prog takes no file arguments. See prog --help.\n" },
        { { "--", "--key=v" },    "Unexpected argument \"--key=[withheld]\": prog takes no file arguments. See prog --help.\n" },
    };
    for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
        DECLARE_OPTS;
        int argc = set_args(cases[i].a[0], cases[i].a[1], cases[i].a[2], NULL);
        reset_out();
        int r = GEN_OPT_PARSE(NULL, opts_list, argc, args);
        if (r != -EINVAL || strcmp(last_msg, cases[i].want)) {
            printf("FAIL: %s: returned %i, said \"%s\", want \"%s\"\n",
                   cases[i].a[0], r, last_msg, cases[i].want);
            fails++;
        }
    }

    /* Two options within two edits of the name: neither is suggested */
    {
        GEN_OPT_INIT(opts_list, 4);
        GEN_OPT_ONE(opts_list, bool, abcd, "", 0, 0, 0, 0, 0, "");
        GEN_OPT_ONE(opts_list, bool, abce, "", 0, 0, 0, 0, 0, "");
        int argc = set_args("--abcf", NULL);
        reset_out();
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == -EINVAL);
        CHECK(!strcmp(last_msg, "Unknown option --abcf. See prog --help.\n"));
        CHECK(abcd == 0 && abce == 0);
    }
}

/* The GNU forms (S28), each meaning what its spelled-out form does */
static void test_gnu_forms(void)
{
    {
        DECLARE_OPTS;
        int argc = set_args("--offset=-6", "-NA", "--device=/dev/sr1",
                            "--outputs=flac,mp3", "--device=", "--", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
        CHECK(offset == -6 && opts_list[0].present);
        CHECK(!strcmp(opts_list[0].typed, "--offset"));
        CHECK(no_accurip && no_musicbrainz);
        CHECK(!strcmp(opts_list[6].typed, "-A") && !strcmp(opts_list[7].typed, "-N"));
        CHECK(device && !strcmp(device, ""));
        CHECK(opts_list[9].nb_vals == 2 && !strcmp(outputs[1], "mp3"));
    }
    /* A value after -- is still a value, and -- as a value is one */
    {
        DECLARE_OPTS;
        int argc = set_args("-d", "--", "-A", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
        CHECK(!strcmp(device, "--") && no_accurip);
    }
}

/* --help's layout (S26): the head, -h and -v under their heading, each
 * option's words on the lines under it wrapped to the width, a default in %g,
 * none for a switch that is off or one declared hidden, and the foot */
static void test_help_layout(void)
{
    GEN_OPT_INIT(opts_list, 8);
    GEN_OPT_SEC(opts_list, "Ripping options");
    GEN_OPT_ONE(opts_list, int32_t, offset, "s", 1, 1, 0, -10, 10,
                "Drive read offset in samples, which is a long sentence");
    GEN_OPT_HIDE_DEFAULT(opts_list);
    GEN_OPT_ONE(opts_list, float, bitrate, "b", 1, 1, 256.0f, 0.0f, 1000.0f, "Bitrate");
    GEN_OPT_ONE(opts_list, bool, quiet, "", 0, 0, 0, 0, 0, "Say less");
    int argc = set_args("--help", NULL);
    reset_out();
    CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == -EAGAIN);
    const char *want =
        "Usage: prog [options]\n"
        "\n"
        "Examples:\n"
        "    prog -s 6\n"
        "\n"
        "General options:\n"
        "    --help (-h):\n"
        "        Print this text\n"
        "    --version (-v):\n"
        "        Print the version number (-V\n"
        "        accepted as an alias)\n"
        "\n"
        "Ripping options:\n"
        "    --offset (-s):\n"
        "        Drive read offset in samples,\n"
        "        which is a long sentence\n"
        "    --bitrate (-b):\n"
        "        Bitrate (default: 256)\n"
        "    --quiet:\n"
        "        Say less\n"
        "\n"
        "The rest: see the README.\n";
    if (strcmp(all_out, want)) {
        printf("FAIL: --help printed:\n%s---\nwant:\n%s---\n", all_out, want);
        fails++;
    }
    (void)offset; (void)bitrate; (void)quiet;
}

static void test_limits(void)
{
    DECLARE_OPTS;
    int argc = set_args("-s", "-2147483648", "-g", "-9223372036854775808",
                        "-u", "4294967295", NULL);
    CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
    CHECK(offset == INT32_MIN);
    CHECK(big == INT64_MIN);
    CHECK(unsig == UINT32_MAX);
}

static void test_help(void)
{
    /* Values are taken as they are, even ones that look like flags */
    {
        DECLARE_OPTS;
        int argc = set_args("-d", "-h", "-o", "--version", NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == 0);
        CHECK(!strcmp(device, "-h") && !strcmp(outputs[0], "--version"));
    }

    const char *quit[] = { "-h", "--help", "-v", "--version" };
    for (int i = 0; i < 4; i++) {
        DECLARE_OPTS;
        int argc = set_args(quit[i], NULL);
        CHECK(GEN_OPT_PARSE(NULL, opts_list, argc, args) == -EAGAIN);
    }
}

int main(void)
{
    test_values();
    test_arrays();
    test_respecified();
    test_errors();
    test_messages();
    test_gnu_forms();
    test_help_layout();
    test_limits();
    test_help();

    if (fails) {
        printf("%i check(s) failed\n", fails);
        return 1;
    }
    printf("all checks passed\n");
    return 0;
}
