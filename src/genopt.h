/*
 * Copyright © 2024, Lynne
 *
 * Permission to use, copy, modify, and/or distribute this software for any
 * purpose with or without fee is hereby granted.
 *
 * THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
 * WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
 * MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY
 * SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER
 * RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF
 * CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN
 * CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
 */

/* genopt:
 * A small option parsing library in a single header, written in standard C11
 * License is a zero-clause MIT, feel free to use this wherever with no credit */

/* General usage:
 *
 * // optional, maximum list length that a single option may have (default: 64)
 * #define GEN_OPT_MAX_ARR 16
 *
 * // optional, logging callback (otherwise uses standard printf)
 * #define GEN_OPT_LOG avt_log
 *
 * // optional, second value given to the logging callback when printing
 * #define GEN_OPT_LOG_INFO AVT_LOG_INFO
 *
 * // optional, second value given to the logging callback on error
 * #define GEN_OPT_LOG_ERROR AVT_LOG_ERROR
 *
 * // optional, a rational value type containing `num` and `den`-named ints.
 * #define GEN_OPT_RATIONAL AVTRational
 *
 * // optional, defines a name and version to be used with --help and --version
 * #define GEN_OPT_HELPSTRING "project name " "0.1"
 *
 * #include "genopt.h"
 *
 * int main(int argc, char **argv)
 * {
 *     // Creates an option list with at most 16 entries
 *     GEN_OPT_INIT(opts_list, 16);
 *     // Adds an optional boolean option called unround, with a -u flag
 *     GEN_OPT_ONE(opts_list, bool  , unround, "u", 0, 0, 0, 0, "Boolean option called unround");
 *     // An empty flag string gives a long-only option (--verbose)
 *     GEN_OPT_ONE(opts_list, bool  , verbose, "",  0, 0, 0, 0, "Long-only boolean option");
 *     // Adds a mandatory string option called output
 *     GEN_OPT_ONE(opts_list, char *, output,  "o", 1, 1, 0, 0, "Destination file");
 *     // Adds a mandatory string option array called input, with at most 8
 *     // comma-separated values. Options with a separator take their whole
 *     // list as a single argument (-i one,two), and respecifying the option
 *     // replaces the previous list. Options with no separator (0) take one
 *     // value per flag, and respecifying the option appends to the list.
 *     GEN_OPT_ARR(opts_list, char *, input,   "i", ',', 1, 8, 0, 0, "Input");
 *
 *     if (GEN_OPT_PARSE(NULL, opts_list, argc, argv) < 0)
 *         return EINVAL;
 *
 *     printf("Output was: %s\n", output);
 *     printf("Unround was: %i\n", unround);
 *
 *     and so on
 */

#ifndef GENOPT_HEADER
#define GENOPT_HEADER

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdarg.h>
#include <errno.h>

#ifndef GEN_OPT_MAX_ARR
#define GEN_OPT_MAX_ARR 64
#endif

#ifndef GEN_OPT_LOG
static inline void genopt_log(void *ctx, int error, const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    vprintf(fmt, args);
    va_end(args);
}
#define GEN_OPT_LOG genopt_log
#define GEN_OPT_LOG_INFO 0
#define GEN_OPT_LOG_ERROR 1
#endif

#ifndef GEN_OPT_HELPSTRING
#define GEN_OPT_HELPSTRING "Program help"
#endif

/* The fork's additions (cyanrip's round 44 lap 3 S26 to S28). Each is a hook a
 * program may set before including this file; left unset, the output is the
 * same shape with no program's name in it. */

/* The program's name, in "takes no file arguments" */
#ifndef GEN_OPT_PROGNAME
#define GEN_OPT_PROGNAME "this program"
#endif

/* Appended to each argument error after its full stop, such as
 * " See prog --help." */
#ifndef GEN_OPT_ERROR_TAIL
#define GEN_OPT_ERROR_TAIL ""
#endif

/* --help prints GEN_OPT_HELP_HEAD first (a usage line and examples, ending in
 * a blank line), then GEN_OPT_HELP_GENERAL as the heading over -h and -v, and
 * GEN_OPT_HELP_FOOT last, after a blank line. Unset, it opens with
 * GEN_OPT_HELPSTRING as upstream's did. */
#ifndef GEN_OPT_HELP_HEAD
#define GEN_OPT_HELP_HEAD NULL
#endif
#ifndef GEN_OPT_HELP_GENERAL
#define GEN_OPT_HELP_GENERAL NULL
#endif
#ifndef GEN_OPT_HELP_FOOT
#define GEN_OPT_HELP_FOOT NULL
#endif

/* The columns --help wraps each description to */
#ifndef GEN_OPT_HELP_WIDTH
#define GEN_OPT_HELP_WIDTH() 80
#endif

#ifndef GEN_OPT_RATIONAL
typedef struct GenOptRational {
    int num;
    int den;
} GenOptRational;
#define GEN_OPT_RATIONAL GenOptRational
#endif

enum GenOptType {
    GEN_OPT_TYPE_NONE         = (0 << 0),
    GEN_OPT_TYPE_FLOAT        = (1 << 1),
    GEN_OPT_TYPE_DOUBLE       = (1 << 2),
    GEN_OPT_TYPE_I32          = (1 << 3),
    GEN_OPT_TYPE_U32          = (1 << 4),
    GEN_OPT_TYPE_U16          = (1 << 5),
    GEN_OPT_TYPE_I16          = (1 << 6),
    GEN_OPT_TYPE_I64          = (1 << 7),
    GEN_OPT_TYPE_U64          = (1 << 8),
    GEN_OPT_TYPE_BOOL         = (1 << 9),
    GEN_OPT_TYPE_NUM          = (GEN_OPT_TYPE_BOOL - 1) & (~1),

    GEN_OPT_TYPE_STRING       = (1 << 10),
    GEN_OPT_TYPE_RATIONAL     = (1 << 11),

    GEN_OPT_TYPE_SECTION      = (1 << 30),

    GEN_OPT_TYPE_UNKNOWN      = (1 << 29),
};

typedef struct GenOpt {
    const char *name;
    const char *flag;
    const char *flagname;

    enum GenOptType type;
    int min_vals;
    int max_vals;
    char sep;
    const char *help;
    void *val[GEN_OPT_MAX_ARR];

    double range_low_f;
    int64_t range_low_i;
    uint64_t range_low_u;
    double range_high_f;
    int64_t range_high_i;
    uint64_t range_high_u;

    /* --help prints no default for it (GEN_OPT_HIDE_DEFAULT()) */
    bool hide_default;

    /* Set at parse-time */
    bool present;
    int nb_vals;
    /* The flag as the caller typed it, the last time: "-s", "--offset", or
     * "--offset" from "--offset=6", which each message about it names */
    char typed[64];
} GenOpt;

#define GEN_OPT_SET(optlist, val, valname, valflag,                            \
                    minvals, maxvals, rangelow, rangehigh, helpstr)            \
    do {                                                                       \
        optlist[opts_list_nb] = (GenOpt) {                                     \
            .name = #valname,                                                  \
            .flag = (valflag)[0] ? "-"valflag : NULL,                          \
            .flagname = "--"#valname,                                          \
            .type = _Generic((val),                                            \
                bool:                 GEN_OPT_TYPE_BOOL,                       \
                bool *:               GEN_OPT_TYPE_BOOL,                       \
                float:                GEN_OPT_TYPE_FLOAT,                      \
                float *:              GEN_OPT_TYPE_FLOAT,                      \
                double:               GEN_OPT_TYPE_DOUBLE,                     \
                double *:             GEN_OPT_TYPE_DOUBLE,                     \
                int32_t:              GEN_OPT_TYPE_I32,                        \
                int32_t *:            GEN_OPT_TYPE_I32,                        \
                uint32_t:             GEN_OPT_TYPE_U32,                        \
                uint32_t *:           GEN_OPT_TYPE_U32,                        \
                uint16_t:             GEN_OPT_TYPE_U16,                        \
                uint16_t *:           GEN_OPT_TYPE_U16,                        \
                int16_t:              GEN_OPT_TYPE_I16,                        \
                int16_t *:            GEN_OPT_TYPE_I16,                        \
                int64_t:              GEN_OPT_TYPE_I64,                        \
                int64_t *:            GEN_OPT_TYPE_I64,                        \
                uint64_t:             GEN_OPT_TYPE_U64,                        \
                uint64_t *:           GEN_OPT_TYPE_U64,                        \
                char *:               GEN_OPT_TYPE_STRING,                     \
                char **:              GEN_OPT_TYPE_STRING,                     \
                GEN_OPT_RATIONAL:     GEN_OPT_TYPE_RATIONAL,                   \
                GEN_OPT_RATIONAL *:   GEN_OPT_TYPE_RATIONAL,                   \
                default:              GEN_OPT_TYPE_UNKNOWN),                   \
            .help = helpstr,                                                   \
            .min_vals = minvals,                                               \
            .max_vals = maxvals,                                               \
        };                                                                     \
        switch (optlist[opts_list_nb].type) {                                  \
        case GEN_OPT_TYPE_FLOAT:                                               \
        case GEN_OPT_TYPE_DOUBLE:                                              \
        case GEN_OPT_TYPE_RATIONAL:                                            \
            optlist[opts_list_nb].range_low_f  = (double)(rangelow);           \
            optlist[opts_list_nb].range_high_f = (double)(rangehigh);          \
            break;                                                             \
        case GEN_OPT_TYPE_I16:                                                 \
        case GEN_OPT_TYPE_I32:                                                 \
        case GEN_OPT_TYPE_I64:                                                 \
            optlist[opts_list_nb].range_low_i  = rangelow;                     \
            optlist[opts_list_nb].range_high_i = rangehigh;                    \
            break;                                                             \
        case GEN_OPT_TYPE_U16:                                                 \
        case GEN_OPT_TYPE_U32:                                                 \
        case GEN_OPT_TYPE_U64:                                                 \
            optlist[opts_list_nb].range_low_u  = rangelow;                     \
            optlist[opts_list_nb].range_high_u = rangehigh;                    \
            break;                                                             \
        default:                                                               \
            break;                                                             \
        };                                                                     \
    } while (0)

#define GEN_OPT_ONE(optlist, valtype, valname, valflag,                        \
                    has_arg, req_val, def, rangelow, rangehigh, helpstr)       \
    valtype valname = def;                                                     \
    do {                                                                       \
        GEN_OPT_SET(optlist, valname, valname, valflag,                        \
                    ((has_arg) && (req_val)),                                  \
                    has_arg, rangelow, rangehigh, helpstr);                    \
        optlist[opts_list_nb].val[0] = _Generic((valname),                     \
                                                char *: (&(valname)),          \
                                                default: (&(valname)));        \
        opts_list_nb++;                                                        \
    } while (0)

#define GEN_OPT_ARR(optlist, valtype, valname, valflag, sepchar,               \
                    minvals, maxvals, rangelow, rangehigh, helpstr)            \
    valtype valname[maxvals];                                                  \
    memset(valname, 0, sizeof(valname));                                       \
    do {                                                                       \
        GEN_OPT_SET(optlist, valname, valname, valflag,                        \
                    minvals, maxvals, rangelow, rangehigh, helpstr);           \
        optlist[opts_list_nb].sep = sepchar;                                   \
                                                                               \
        for (int genopt_i = 0; genopt_i < maxvals; genopt_i++) {               \
            optlist[opts_list_nb].val[genopt_i] =                              \
                _Generic((valname[genopt_i]),                                  \
                         char *: (&(valname[genopt_i])),                       \
                         default: (&(valname[genopt_i])));                     \
        }                                                                      \
        opts_list_nb++;                                                        \
    } while (0)

#define GEN_OPT_SEC(optlist, section_name)   \
    do {                                     \
        optlist[opts_list_nb++] = (GenOpt) { \
            .name = section_name,            \
            .type = GEN_OPT_TYPE_SECTION,    \
        };                                   \
    } while (0)

/* --help prints no default for the option declared last: one whose default is
 * not a value a caller should take as one, such as an offset left unset */
#define GEN_OPT_HIDE_DEFAULT(optlist)                \
    do {                                             \
        optlist[opts_list_nb - 1].hide_default = 1; \
    } while (0)

/* Set option in an array/struct, rather than creating one */
#define GEN_OPT_VAR(optlist, struc, valname, valflag,                          \
                    has_arg, req_val, rangelow, rangehigh, helpstr)            \
    memset(&(struc.valname), 0, sizeof(struc.valname));                        \
    do {                                                                       \
        GEN_OPT_SET(optlist, struc.valname, valname, valflag,                  \
                    ((has_arg) && (req_val)), has_arg,                         \
                    rangelow, rangehigh, helpstr);                             \
        optlist[opts_list_nb].val[0] = &(struc.valname);                       \
        opts_list_nb++;                                                        \
    } while (0)

#define GEN_OPT_PARSE_FLT(opt, idx, data, type, fn)                            \
    do {                                                                       \
        type lval = fn(data, &endp);                                           \
        if (endp == data || *endp != '\0') {                                   \
            GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                            \
                        "%s: \"%s\" is not a number." GEN_OPT_ERROR_TAIL "\n",  \
                        l->typed, data);                                       \
            return -EINVAL;                                                    \
        }                                                                      \
        /* Written so that NaN is out of range too. The value is printed as  \
         * typed, as upstream's b40c1f0 prints it, and the bounds in %g:      \
         * cyanrip's round 44 lap 3 S27 */                                     \
        if (!(lval >= l->range_low_f && lval <= l->range_high_f)) {            \
            GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                            \
                        "%s: %s is outside %g to %g." GEN_OPT_ERROR_TAIL "\n",  \
                        l->typed, data, l->range_low_f, l->range_high_f);      \
            return -EINVAL;                                                    \
        }                                                                      \
        *((type *)opt->val[idx]) = lval;                                       \
    } while (0)

#define GEN_OPT_PARSE_INT(opt, idx, data, type, fn, base)                      \
    do {                                                                       \
        errno = 0;                                                             \
        int64_t lval = fn(data, &endp, base);                                  \
        if (endp == data || *endp != '\0') {                                   \
            GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                            \
                        "%s: \"%s\" is not a whole number."                     \
                        GEN_OPT_ERROR_TAIL "\n", l->typed, data);              \
            return -EINVAL;                                                    \
        }                                                                      \
        if (errno == ERANGE ||                                                 \
            lval > l->range_high_i || lval < l->range_low_i) {                 \
            GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                            \
                        "%s: %s is outside %" PRIi64 " to %" PRIi64 "."         \
                        GEN_OPT_ERROR_TAIL "\n",                               \
                        l->typed, data, l->range_low_i, l->range_high_i);      \
            return -EINVAL;                                                    \
        }                                                                      \
        *((type *)opt->val[idx]) = lval;                                       \
    } while (0)

#define GEN_OPT_PARSE_UINT(opt, idx, data, type, fn, base)                     \
    do {                                                                       \
        errno = 0;                                                             \
        uint64_t lval = fn(data, &endp, base);                                 \
        if (endp == data || *endp != '\0') {                                   \
            GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                            \
                        "%s: \"%s\" is not a whole number."                     \
                        GEN_OPT_ERROR_TAIL "\n", l->typed, data);              \
            return -EINVAL;                                                    \
        }                                                                      \
        /* strtoull() takes negative numbers, wrapping them around */          \
        if (errno == ERANGE || data[strspn(data, " \t")] == '-' ||             \
            lval > l->range_high_u || lval < l->range_low_u) {                 \
            GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                            \
                        "%s: %s is outside %" PRIu64 " to %" PRIu64 "."         \
                        GEN_OPT_ERROR_TAIL "\n",                               \
                        l->typed, data, l->range_low_u, l->range_high_u);      \
            return -EINVAL;                                                    \
        }                                                                      \
        *((type *)opt->val[idx]) = lval;                                       \
    } while (0)

#define GEN_OPT_PARSE_VAL(opt, idx, data)                                      \
    do {                                                                       \
        char *endp;                                                            \
        switch (opt->type) {                                                   \
        case GEN_OPT_TYPE_FLOAT:                                               \
            GEN_OPT_PARSE_FLT(opt, idx, data, float, strtof);                  \
            break;                                                             \
        case GEN_OPT_TYPE_DOUBLE:                                              \
            GEN_OPT_PARSE_FLT(opt, idx, data, double, strtod);                 \
            break;                                                             \
        case GEN_OPT_TYPE_I16:                                                 \
            GEN_OPT_PARSE_INT(opt, idx, data, int16_t, strtoll, 10);            \
            break;                                                             \
        case GEN_OPT_TYPE_I32:                                                 \
            GEN_OPT_PARSE_INT(opt, idx, data, int32_t, strtoll, 10);            \
            break;                                                             \
        case GEN_OPT_TYPE_I64:                                                 \
            GEN_OPT_PARSE_INT(opt, idx, data, int64_t, strtoll, 10);            \
            break;                                                             \
        case GEN_OPT_TYPE_U16:                                                 \
            GEN_OPT_PARSE_UINT(opt, idx, data, uint16_t, strtoull, 10);        \
            break;                                                             \
        case GEN_OPT_TYPE_U32:                                                 \
            GEN_OPT_PARSE_UINT(opt, idx, data, uint32_t, strtoull, 10);        \
            break;                                                             \
        case GEN_OPT_TYPE_U64:                                                 \
            GEN_OPT_PARSE_UINT(opt, idx, data, uint64_t, strtoull, 10);        \
            break;                                                             \
        case GEN_OPT_TYPE_RATIONAL: {                                          \
            char *end1, *end2;                                                 \
            int32_t arg1i, arg2i;                                              \
            char *arg1 = data;                                                 \
            char *arg2 = strchr(data, '/');                                    \
            GEN_OPT_RATIONAL *out;                                             \
            if (!arg2) {                                                       \
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                        \
                            "%s: \"%s\" is not a ratio such as 1/2."          \
                            GEN_OPT_ERROR_TAIL "\n", l->typed, data);          \
                return -EINVAL;                                                \
            }                                                                  \
            *arg2++ = '\0';                                                    \
            arg1i = strtol(arg1, &end1, 10);                                   \
            arg2i = strtol(arg2, &end2, 10);                                   \
            if (end1 == arg1 || *end1 != '\0' ||                               \
                end2 == arg2 || *end2 != '\0') {                               \
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                        \
                            "%s: \"%s/%s\" is not a ratio such as 1/2."       \
                            GEN_OPT_ERROR_TAIL "\n", l->typed, arg1, arg2);    \
                return -EINVAL;                                                \
            }                                                                  \
            out = (GEN_OPT_RATIONAL *)opt->val[idx];                           \
            out->num = arg1i;                                                  \
            out->den = arg2i;                                                  \
            if ((out->num/(double)out->den) > l->range_high_f ||               \
                (out->num/(double)out->den) < l->range_low_f) {                \
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,                        \
                            "%s: %s/%s is outside %g to %g."                   \
                            GEN_OPT_ERROR_TAIL "\n", l->typed, arg1, arg2,     \
                            l->range_low_f, l->range_high_f);                  \
                return -EINVAL;                                                \
            }                                                                  \
            break;                                                             \
        }                                                                      \
        case GEN_OPT_TYPE_STRING:                                              \
            *((char **)opt->val[idx]) = data;                                  \
        break;                                                                 \
        default:                                                               \
            break;                                                             \
        }                                                                      \
    } while (0)

/* The default --help prints after an option's description, into buf, or
 * nothing (0). A switch prints none when it is off, which every one is by
 * default; a float prints in %g, so 256 and not 256.000000 (cyanrip's round 44
 * lap 3 S26). */
static inline int gen_opt_default_str(const GenOpt *opt, char *buf, size_t n)
{
    if (opt->max_vals > 1 || opt->hide_default)
        return 0;
    switch (opt->type) {
    case GEN_OPT_TYPE_FLOAT:
        return snprintf(buf, n, "%g", *((float *)opt->val[0])) > 0;
    case GEN_OPT_TYPE_DOUBLE:
        return snprintf(buf, n, "%g", *((double *)opt->val[0])) > 0;
    case GEN_OPT_TYPE_I16:
        return snprintf(buf, n, "%" PRIi16, *((int16_t *)opt->val[0])) > 0;
    case GEN_OPT_TYPE_I32:
        return snprintf(buf, n, "%" PRIi32, *((int32_t *)opt->val[0])) > 0;
    case GEN_OPT_TYPE_I64:
        return snprintf(buf, n, "%" PRIi64, *((int64_t *)opt->val[0])) > 0;
    case GEN_OPT_TYPE_U16:
        return snprintf(buf, n, "%" PRIu16, *((uint16_t *)opt->val[0])) > 0;
    case GEN_OPT_TYPE_U32:
        return snprintf(buf, n, "%" PRIu32, *((uint32_t *)opt->val[0])) > 0;
    case GEN_OPT_TYPE_U64:
        return snprintf(buf, n, "%" PRIu64, *((uint64_t *)opt->val[0])) > 0;
    case GEN_OPT_TYPE_BOOL:
        return *((bool *)opt->val[0]) && snprintf(buf, n, "true") > 0;
    case GEN_OPT_TYPE_RATIONAL: {
        GEN_OPT_RATIONAL *r = (GEN_OPT_RATIONAL *)opt->val[0];
        return snprintf(buf, n, "%i/%i", r->num, r->den) > 0;
    }
    case GEN_OPT_TYPE_STRING:
        return *(char **)opt->val[0] &&
               snprintf(buf, n, "%s", *(char **)opt->val[0]) > 0;
    default:
        return 0;
    }
}

/* text, wrapped at its spaces to `width` columns, each line indented by
 * `indent`. A word longer than a line has its own. Joining the lines with one
 * space gives the text back. */
static inline void gen_opt_print_wrapped(void *log_ctx, int indent, int width,
                                         const char *text)
{
    int room = width - indent;
    if (room < 20)
        room = 20;
    while (*text) {
        int len = (int)strlen(text), cut = len;
        if (len > room) {
            cut = room;
            while (cut > 0 && text[cut] != ' ')
                cut--;
            if (!cut) {
                cut = room;
                while (text[cut] && text[cut] != ' ')
                    cut++;
            }
        }
        GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_INFO, "%*s%.*s\n", indent, "",
                    cut, text);
        text += cut;
        if (*text == ' ')
            text++;
    }
}

/* One option in --help: its names on a line, then its description and
 * default under it, wrapped */
static inline void gen_opt_print_entry(void *log_ctx, int width,
                                       const char *flagname, const char *flag,
                                       const char *help, const char *def)
{
    char text[2048];
    GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_INFO, "    %s%s%s%s:\n", flagname,
                flag ? " (" : "", flag ? flag : "", flag ? ")" : "");
    if (def)
        snprintf(text, sizeof(text), "%s (default: %s)", help, def);
    else
        snprintf(text, sizeof(text), "%s", help);
    if (*text)
        gen_opt_print_wrapped(log_ctx, 8, width, text);
}

/* Match argv flag against a registered flagname, translating '_' in the
 * registered name to '-'. So a variable named foo_bar registers as --foo-bar,
 * and only --foo-bar matches (--foo_bar does not). Only the first `len` bytes
 * of argv_str are compared, so that --foo-bar=value matches. */
static inline int genopt_flagname_eqn(const char *argv_str, size_t len,
                                      const char *flagname)
{
    size_t i = 0;
    while (flagname[i]) {
        char c = flagname[i] == '_' ? '-' : flagname[i];
        if (i >= len || argv_str[i] != c)
            return 0;
        i++;
    }
    return i == len;
}

static inline int genopt_flagname_eq(const char *argv_str, const char *flagname)
{
    return genopt_flagname_eqn(argv_str, strlen(argv_str), flagname);
}

/* Copy a registered flagname into buf, translating '_' to '-' for display. */
static inline const char *genopt_flagname_fmt(char *buf, size_t buflen,
                                              const char *s)
{
    size_t n = 0;
    while (s[n] && n + 1 < buflen) {
        buf[n] = s[n] == '_' ? '-' : s[n];
        n++;
    }
    buf[n] = '\0';
    return buf;
}

/* Edits (insertions, deletions, substitutions) between a[0..an) and b,
 * stopping at 3: only "within two" is asked */
static inline int genopt_edits(const char *a, size_t an, const char *b)
{
    size_t bn = strlen(b);
    int row[66];
    if (an > 64 || bn > 64)
        return 3;
    for (size_t j = 0; j <= bn; j++)
        row[j] = (int)j;
    for (size_t i = 1; i <= an; i++) {
        int diag = row[0];
        row[0] = (int)i;
        for (size_t j = 1; j <= bn; j++) {
            int up = row[j];
            int cost = a[i - 1] == (b[j - 1] == '_' ? '-' : b[j - 1]) ? 0 : 1;
            int best = diag + cost;
            if (row[j - 1] + 1 < best)
                best = row[j - 1] + 1;
            if (up + 1 < best)
                best = up + 1;
            row[j] = best;
            diag = up;
        }
    }
    return row[bn] < 3 ? row[bn] : 3;
}

/* The one long option within two edits of an unknown argument's name, or
 * NULL when none is or more than one is. A single letter is within two of
 * every other, so a name of fewer than three letters gets none. */
static inline const char *genopt_suggest(const GenOpt *opts_list, int opts_list_nb,
                                         const char *arg)
{
    static const char *const builtin[] = { "--help", "--version" };
    const char *name = arg + strspn(arg, "-");
    size_t len = strcspn(name, "=");
    const char *found = NULL;
    int nb_found = 0;
    if (len < 3)
        return NULL;
    for (int j = 0; j < opts_list_nb + 2; j++) {
        const char *cand = j < 2 ? builtin[j] : opts_list[j - 2].flagname;
        if (j >= 2 && opts_list[j - 2].type == GEN_OPT_TYPE_SECTION)
            continue;
        if (genopt_edits(name, len, cand + 2) <= 2) {
            found = cand;
            nb_found++;
        }
    }
    return nb_found == 1 ? found : NULL;
}

static inline int gen_opt_unknown(void *log_ctx, const GenOpt *opts_list,
                                  int opts_list_nb, const char *arg)
{
    char fnbuf[64];
    /* not `near`: Windows' headers define it, and `far`, as empty macros */
    const char *closest = genopt_suggest(opts_list, opts_list_nb, arg);
    char hint[96] = "";
    if (closest)
        snprintf(hint, sizeof(hint), " Did you mean %s?",
                 genopt_flagname_fmt(fnbuf, sizeof(fnbuf), closest));
#ifdef GEN_OPT_WITHHOLD_REFUSED_VALUE
    /* A refused `--flag=value`: nothing read the value, so whether it is a
     * secret is not known, and it is not repeated */
    const char *eq = strchr(arg, '=');
    if (eq) {
        GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                    "Unknown option %.*s[withheld].%s" GEN_OPT_ERROR_TAIL "\n",
                    (int)(eq - arg) + 1, arg, hint);
        return -EINVAL;
    }
#endif
    GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                "Unknown option %s.%s" GEN_OPT_ERROR_TAIL "\n", arg, hint);
    return -EINVAL;
}

static inline int gen_opt_parse_fn(void *log_ctx, GenOpt *opts_list,
                                   int opts_list_nb, int argc, char **argv)
{
    int options_ended = 0;

    for (int i = 1; i < argc; i++) {
        GenOpt *l = NULL;
        char *arg = argv[i];

#ifdef GEN_OPT_READING
        /* Where parsing stopped, if it stops: nothing after it was read */
        GEN_OPT_READING(i);
#endif

        /* Not an option: after `--`, a word with no dash, or a dash alone
         * (cyanrip's round 44 lap 3 S28) */
        if (options_ended || arg[0] != '-' || !arg[1]) {
#ifdef GEN_OPT_WITHHOLD_REFUSED_VALUE
            const char *eq = strchr(arg, '=');
            if (eq) {
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                            "Unexpected argument \"%.*s[withheld]\": "
                            GEN_OPT_PROGNAME " takes no file arguments."
                            GEN_OPT_ERROR_TAIL "\n", (int)(eq - arg) + 1, arg);
                return -EINVAL;
            }
#endif
            GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                        "Unexpected argument \"%s\": " GEN_OPT_PROGNAME
                        " takes no file arguments." GEN_OPT_ERROR_TAIL "\n", arg);
            return -EINVAL;
        }
        if (!strcmp(arg, "--")) {
            options_ended = 1;
            continue;
        }

        /* -V is accepted as an alias for -v. cyanrip 0.9.3 and earlier parsed
         * options with getopt and spelled this flag -V; replacing getopt with
         * genopt moved it to -v, which silently broke every caller that probed
         * for the version with -V -- they get "Unable to parse command line
         * argument: -V" and exit 1, which reads as "cyanrip is not installed"
         * rather than as "that flag was renamed". Platterpus hit exactly that.
         * -V is otherwise unused, so accepting both costs nothing and no
         * upstream-compatible invocation changes meaning. Prefer --version:
         * it has never changed and never will. */
        if (!strcmp(arg, "-v") || !strcmp(arg, "-V") ||
            !strcmp(arg, "--version")) {
            GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_INFO, "%s\n", GEN_OPT_HELPSTRING);
            return -EAGAIN;
        } else if (!strcmp(arg, "-h") || !strcmp(arg, "--help")) {
            const int width = GEN_OPT_HELP_WIDTH();
            const char *head = GEN_OPT_HELP_HEAD;
            const char *general = GEN_OPT_HELP_GENERAL;
            const char *foot = GEN_OPT_HELP_FOOT;
            /* A line per call: a logger may treat a line break inside one
             * message as data (cyanrip's escapes it) */
            for (const char *h = head; h && *h;) {
                int n = (int)strcspn(h, "\n");
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_INFO, "%.*s\n", n, h);
                h += n + (h[n] == '\n');
            }
            if (!head)
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_INFO, "%s\n", GEN_OPT_HELPSTRING);
            if (general)
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_INFO, "%s:\n", general);
            gen_opt_print_entry(log_ctx, width, "--help", "-h",
                                "Print this text", NULL);
            gen_opt_print_entry(log_ctx, width, "--version", "-v",
                                "Print the version number (-V accepted as an alias)",
                                NULL);
            for (int j = 0; j < opts_list_nb; j++) {
                if (opts_list[j].type == GEN_OPT_TYPE_SECTION) {
                    GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_INFO, "\n%s:\n",
                                opts_list[j].name);
                    continue;
                }
                char fnbuf[64], def[1024];
                gen_opt_print_entry(log_ctx, width,
                                    genopt_flagname_fmt(fnbuf, sizeof(fnbuf),
                                                        opts_list[j].flagname),
                                    opts_list[j].flag, opts_list[j].help,
                                    gen_opt_default_str(&opts_list[j], def,
                                                        sizeof(def)) ? def : NULL);
            }
            if (foot)
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_INFO, "\n%s\n", foot);
            return -EAGAIN;
        }

        /* --name=value: the name is what is before the '=' (S28) */
        const char *eq = arg[1] == '-' ? strchr(arg, '=') : NULL;
        size_t name_len = eq ? (size_t)(eq - arg) : strlen(arg);

        for (int j = 0; j < opts_list_nb; j++) {
            if ((!eq && opts_list[j].flag && !strcmp(arg, opts_list[j].flag)) ||
                (opts_list[j].flagname &&
                 genopt_flagname_eqn(arg, name_len, opts_list[j].flagname))) {
                l = &opts_list[j];
                break;
            }
        }

        /* Single-letter switches grouped, -NAI as -N -A -I (S28). Every
         * letter must be a switch: one that takes a value is refused by name,
         * and a letter that is no option makes the whole an unknown one. */
        if (!l && arg[1] != '-' && arg[2]) {
            GenOpt *group[64];
            int nb = 0;
            for (const char *c = arg + 1; *c; c++) {
                GenOpt *g = NULL;
                for (int j = 0; j < opts_list_nb && !g; j++)
                    if (opts_list[j].flag && opts_list[j].flag[1] == *c &&
                        !opts_list[j].flag[2])
                        g = &opts_list[j];
                if (!g || nb >= 64)
                    return gen_opt_unknown(log_ctx, opts_list, opts_list_nb, arg);
                group[nb++] = g;
            }
            for (int k = 0; k < nb; k++) {
                if (group[k]->max_vals) {
                    GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                                "%s: %s takes a value, so it cannot be grouped."
                                GEN_OPT_ERROR_TAIL "\n", arg, group[k]->flag);
                    return -EINVAL;
                }
            }
            for (int k = 0; k < nb; k++) {
                *((bool *)group[k]->val[0]) = 1;
                group[k]->present = 1;
                snprintf(group[k]->typed, sizeof(group[k]->typed), "%s",
                         group[k]->flag);
            }
            continue;
        }

        if (!l)
            return gen_opt_unknown(log_ctx, opts_list, opts_list_nb, arg);

        snprintf(l->typed, sizeof(l->typed), "%.*s", (int)name_len, arg);

        if (l->max_vals == 0) {
            if (l->type != GEN_OPT_TYPE_BOOL) {
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                            "Programming error, incorrect type for: %s\n",
                            l->name);
                return -EINVAL;
            }
            if (eq) {
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                            "%s takes no value." GEN_OPT_ERROR_TAIL "\n",
                            l->typed);
                return -EINVAL;
            }
            bool *valptr = (bool *)l->val[0];
            *valptr = 1;
            l->present = 1;
        } else if (l->max_vals >= 1) {
            if (!eq && (i + 1) >= argc) {
                GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                            "%s needs a value." GEN_OPT_ERROR_TAIL "\n",
                            l->typed);
                return -EINVAL;
            }

            /* Separator-split lists and single-value options replace any
             * previous occurrence; separator-less arrays accumulate */
            if ((l->sep || l->max_vals == 1) && l->nb_vals) {
                if (l->type == GEN_OPT_TYPE_STRING)
                    for (int j = 0; j < l->nb_vals; j++)
                        *((char **)l->val[j]) = NULL;
                l->nb_vals = 0;
            }

            char *data = eq ? arg + name_len + 1 : argv[++i];
            while (data) {
                char *next = NULL;
                if (l->sep && ((next = strchr(data, l->sep)) != NULL))
                    *next++ = '\0';

                if (l->nb_vals >= l->max_vals) {
                    GEN_OPT_LOG(log_ctx, GEN_OPT_LOG_ERROR,
                                "%s takes at most %i values."
                                GEN_OPT_ERROR_TAIL "\n",
                                l->typed, l->max_vals);
                    return -EINVAL;
                }

                GEN_OPT_PARSE_VAL(l, l->nb_vals, data);
                l->nb_vals++;
                data = next;
            }

            l->present = 1;
        }
    }

    return 0;
}

#define GEN_OPT_INIT(optlist, max) \
    GenOpt optlist[max];           \
    int optlist##_nb;              \
    do {                           \
        optlist##_nb = 0;          \
    } while (0)

#define GEN_OPT_PARSE(log_ctx, optlist, argc, argv)                   \
    gen_opt_parse_fn(log_ctx, optlist, optlist##_nb, argc, argv)      \

#endif
