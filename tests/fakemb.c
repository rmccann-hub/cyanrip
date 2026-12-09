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

/* A MUSICBRAINZ ANSWER WITHOUT THE NETWORK.
 *
 * Every image scenario passes -N, so no run of the suite had asked
 * MusicBrainz anything, and how a lookup ends decides the exit code (UX F2:
 * our round 42 lap 1 S16 and S17, which Platterpus's lap 2 S10 accepted). An
 * LD_PRELOAD shim for libmusicbrainz5's C interface, answering every query
 * the way CRIP_FAKEMB names, with nothing leaving the machine:
 *
 *   notfound  no answer and HTTP 404, eQuery_ResourceNotFound: MusicBrainz
 *             answered that the DiscID is not in its database
 *   stub      an answer that holds no disc, as a DiscID with only a stub
 *             gets
 *   fail      no answer and no HTTP code, eQuery_ConnectionError: the lookup
 *             itself failed, as with no network, so it is not retried
 *
 *   CRIP_FAKEMB_OUT  a file to create when a query is answered, so a test can
 *                    prove the shim answered and the run was not vacuous
 *   CRIP_FAKEMB_UA   a file each User-Agent cyanrip gives mb5_query_new() is
 *                    appended to, a line each (US-71)
 *
 * Unset, every call goes to the library. mb5_query_new() is always the
 * library's own, which connects to nothing. */

#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include <musicbrainz5/mb5_c.h>

/* What `stub` answers with: never dereferenced, since every call that takes
 * it is answered here */
static char stub_metadata;

static const char *mode(void)
{
    return getenv("CRIP_FAKEMB");
}

static void mark(void)
{
    const char *out = getenv("CRIP_FAKEMB_OUT");
    if (!out)
        return;
    int fd = open(out, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd >= 0) {
        if (write(fd, "answered\n", 9) < 0) {
            /* the marker is evidence, not a requirement */
        }
        close(fd);
    }
}

Mb5Query mb5_query_new(const char *UserAgent, const char *Server, int Port)
{
    static Mb5Query (*real)(const char *, const char *, int);
    const char *out = getenv("CRIP_FAKEMB_UA");
    if (out) {
        FILE *f = fopen(out, "a");
        if (f) {
            fprintf(f, "%s\n", UserAgent ? UserAgent : "(null)");
            fclose(f);
        }
    }
    if (!real)
        real = (Mb5Query (*)(const char *, const char *, int))
               dlsym(RTLD_NEXT, "mb5_query_new");
    return real(UserAgent, Server, Port);
}

Mb5Metadata mb5_query_query(Mb5Query Query, const char *Entity, const char *ID,
                            const char *Resource, int NumParams,
                            char **ParamNames, char **ParamValues)
{
    static Mb5Metadata (*real)(Mb5Query, const char *, const char *,
                               const char *, int, char **, char **);
    const char *m = mode();
    if (!m) {
        if (!real)
            real = (Mb5Metadata (*)(Mb5Query, const char *, const char *,
                                    const char *, int, char **, char **))
                   dlsym(RTLD_NEXT, "mb5_query_query");
        return real(Query, Entity, ID, Resource, NumParams, ParamNames,
                    ParamValues);
    }
    mark();
    return !strcmp(m, "stub") ? (Mb5Metadata)&stub_metadata : NULL;
}

tQueryResult mb5_query_get_lastresult(Mb5Query Query)
{
    static tQueryResult (*real)(Mb5Query);
    const char *m = mode();
    if (!m) {
        if (!real)
            real = (tQueryResult (*)(Mb5Query))
                   dlsym(RTLD_NEXT, "mb5_query_get_lastresult");
        return real(Query);
    }
    if (!strcmp(m, "notfound"))
        return eQuery_ResourceNotFound;
    if (!strcmp(m, "fail"))
        return eQuery_ConnectionError;
    return eQuery_Success;
}

int mb5_query_get_lasthttpcode(Mb5Query Query)
{
    static int (*real)(Mb5Query);
    const char *m = mode();
    if (!m) {
        if (!real)
            real = (int (*)(Mb5Query))dlsym(RTLD_NEXT, "mb5_query_get_lasthttpcode");
        return real(Query);
    }
    if (!strcmp(m, "notfound"))
        return 404;
    if (!strcmp(m, "fail"))
        return 0;
    return 200;
}

int mb5_query_get_lasterrormessage(Mb5Query Query, char *str, int len)
{
    static int (*real)(Mb5Query, char *, int);
    static const char msg[] = "no network (tests/fakemb.c)";
    if (!mode()) {
        if (!real)
            real = (int (*)(Mb5Query, char *, int))
                   dlsym(RTLD_NEXT, "mb5_query_get_lasterrormessage");
        return real(Query, str, len);
    }
    if (str && len > 0) {
        strncpy(str, msg, len - 1);
        str[len - 1] = '\0';
    }
    return (int)strlen(msg);
}

Mb5Disc mb5_metadata_get_disc(Mb5Metadata Metadata)
{
    static Mb5Disc (*real)(Mb5Metadata);
    if (Metadata == (Mb5Metadata)&stub_metadata)
        return NULL;
    if (!real)
        real = (Mb5Disc (*)(Mb5Metadata))dlsym(RTLD_NEXT, "mb5_metadata_get_disc");
    return real(Metadata);
}

void mb5_metadata_delete(Mb5Metadata Metadata)
{
    static void (*real)(Mb5Metadata);
    if (Metadata == (Mb5Metadata)&stub_metadata)
        return;
    if (!real)
        real = (void (*)(Mb5Metadata))dlsym(RTLD_NEXT, "mb5_metadata_delete");
    real(Metadata);
}
