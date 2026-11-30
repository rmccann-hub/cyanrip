#!/bin/bash
# Strict: a failed command, an unset name or a failed stage of a pipe stops
# the build where it happened, rather than at a later step that cannot say
# why (review C item 4.6). Bash ignores -e inside a function called from an
# && list or an if, as each build_* is, so those stop by their own && links,
# and buildCyanrip stops when one fails. tests/mingw_build.py runs these
# functions on Linux.
set -euo pipefail

# The six libraries this build compiles, each pinned to one commit and named
# by the release it is (I16, round 34), so two runs build the same sources and
# a new version is a change to this file. ci.yml caches what they install under
# a key made from this file's hash, so a pin moved here is a fresh build, and a
# restored cache carries the stamp written once all six installed.
# cyanreg/libmusicbrainz has no releases: its commit is its default branch's
# on 2026-10-16. Resolved with `git ls-remote` on 2026-10-16; FFmpeg moved
# from n8.1.3 to n9.0.2 on 2026-10-20, when the other four were still their
# newest. n8.1.3 is the newer tag by date and an older branch by version.
# FFmpeg moved to n9.1, released 2026-11-20, on 2026-11-30, the other four
# still their newest by `git ls-remote` that day; n9.0.3, of 2026-11-28, was
# inside the three-day wait the weekly dependency check keeps.
# LAME keeps its sources in Subversion, so its release tarball is pinned by
# its SHA-256 instead: 4.0's, the one MSYS2's own package of 4.0 checks
# (its PKGBUILD's sha256sums, read 2026-11-02), as we downloaded it.
CURL_COMMIT=3163ec065643ba20709f190111f42c3e1fe95273
NEON_COMMIT=170c36704bfc2ac8b0e5607c3e1fdd4c159674db
LIBMUSICBRAINZ_COMMIT=2398b8765ed8fa2644bdcef70f764ce6ec209431
LIBQRENCODE_COMMIT=715e29fd4cd71b6e452ae0f4e36d917b43122ce8
FFMPEG_COMMIT=74e4393595cf2b5857f0da925c4e0dd74ea306e5
LAME_SHA256=3df5124d5ad3a98312ffd7ba6a9b36230e4f8a3e66d3ce0f425e336c32d216eb

buildCyanrip() {
    cyan_prepare
    if [[ -f $CYANRIPINSTALLDIR/.libs-built ]]; then
        echo "curl, neon, libmusicbrainz, libqrencode, LAME and FFmpeg: restored from the cache"
    else
        # A failed list here had gone on to build cyanrip against whatever
        # MSYS2 had installed. The last "name: release" line above this
        # message is the library that failed.
        if ! { build_lame &&
               build_curl &&
               build_neon &&
               build_libmusicbrainz &&
               build_libqrencode &&
               build_ffmpeg; }; then
            echo "A library failed to build; the last line naming one is it" >&2
            exit 1
        fi
        touch "$CYANRIPINSTALLDIR/.libs-built"
    fi
    # AccurateRip and the Cover Art DB are fetched over HTTPS only (review C
    # item 1.5), so a curl without it would fail every fetch. Checked on
    # every run, a cached build included, from the file meson reads. Read
    # into a name rather than piped: grep -q may close the pipe before
    # pkg-config has written its newline, and pipefail would count that.
    local protocols
    protocols=$(pkg-config --variable=supported_protocols libcurl)
    if ! grep -qw HTTPS <<< "$protocols"; then
        echo "curl was built without HTTPS: $protocols" >&2
        exit 1
    fi
    build_cyanrip
}

cyan_prepare() {
    local rootdir
    rootdir="$(pwd)"
    CYANRIPREPODIR="${GITHUB_WORKSPACE:-$(realpath "$rootdir/..")}"
    CYANRIPINSTALLDIR="$(realpath "$rootdir/_install")"
    CYANRIPBUILDDIR="$(realpath "$rootdir/_build")"
    PKG_CONFIG_PATH=$CYANRIPINSTALLDIR/lib/pkgconfig:${PKG_CONFIG_PATH:-}
    CPATH="$(cygpath -pm "$CYANRIPINSTALLDIR/include:$MINGW_PREFIX/include")"
    LIBRARY_PATH="$(cygpath -pm "$CYANRIPINSTALLDIR/lib:$MINGW_PREFIX/lib")"
    CPPFLAGS="-D_FORTIFY_SOURCE=0 -D__USE_MINGW_ANSI_STDIO=1"
    CFLAGS="-mthreads -mtune=generic -O2 -pipe"
    CXXFLAGS="${CFLAGS}"
    LDFLAGS="-pipe -static-libgcc -static-libstdc++"
    export CYANRIPREPODIR CYANRIPBUILDDIR CYANRIPINSTALLDIR PKG_CONFIG_PATH CPATH LIBRARY_PATH CPPFLAGS CFLAGS CXXFLAGS LDFLAGS
    mkdir -p "$CYANRIPBUILDDIR" "$CYANRIPINSTALLDIR"

    cyan_do_hide_all_sharedlibs
}

# One commit of a repository, by its full SHA, and nothing else; the release
# it is goes in the log, so a run says what it built.
cyan_do_vcs() {
    local vcsURL=$1 vcsCommit=$2 vcsRelease=$3
    local vcsFolder
    vcsFolder=$(basename "$vcsURL" .git)

    echo "$vcsFolder: $vcsRelease at $vcsCommit"
    # :? stops on an empty name. `cd ""` succeeds in Bash and stays put, so
    # an empty build directory would have the rm remove a folder of this
    # name wherever the script ran
    cd "${CYANRIPBUILDDIR:?}" &&
    rm -rf "${vcsFolder:?}" &&
    git init -q "$vcsFolder" &&
    cd "$vcsFolder" &&
    git fetch -q --depth 1 "$vcsURL" "$vcsCommit" &&
    git checkout -q FETCH_HEAD
}

# One release tarball, by its SHA-256, checked before anything in it is used,
# for a library whose sources are not in git.
cyan_do_tarball() {
    local url=$1 sha256=$2 release=$3
    local file folder
    file=$(basename "$url")
    folder=${file%.tar.gz}

    echo "$folder: $release, $file with SHA-256 $sha256"
    cd "${CYANRIPBUILDDIR:?}" &&
    rm -rf "${folder:?}" "${file:?}" &&
    # A stalled mirror is retried, not waited on: under 1 KiB/s for 60 s
    # fails the attempt (curl exit 28), which --retry repeats.
    curl -fsSL --retry 3 --connect-timeout 30 --speed-limit 1024 --speed-time 60 \
        -o "$file" "$url" &&
    echo "$sha256  $file" | sha256sum -c - &&
    tar -xzf "$file" &&
    cd "$folder"
}

cyan_do_hide_all_sharedlibs() {
    local files
    # The environment's own prefix, so this holds under UCRT64 as under MINGW64
    # One of the two directories may not exist, which find reports and which
    # is not a failure here
    files="$(find "$MINGW_PREFIX/lib" "$MINGW_PREFIX/$MINGW_CHOST/lib" -name "*.dll.a" 2> /dev/null || true)"
    local tomove=()
    for file in $files; do
        if [[ -f ${file%*.dll.a}.a ]]; then
            tomove+=("$file")
        fi
    done
    # Nothing to hide is nothing to move, not a move of ''
    if (( ${#tomove[@]} )); then
        printf '%s\0' "${tomove[@]}" | xargs -0ri mv -f '{}' '{}.dyn'
    fi
}

cyan_hide_files() {
    local opt
    for opt; do
        if [[ -f $opt ]]; then
            mv -f "$opt" "$opt.bak"
        fi
    done
}
cyan_hide_conflicting_libs() {
    local -a installed
    mapfile -t installed < <(find "$CYANRIPINSTALLDIR/lib" -maxdepth 1 -name "*.a")
    cyan_hide_files "${installed[@]//$CYANRIPINSTALLDIR/$MINGW_PREFIX}"
}

# CYAN_INSTALL_TARGETS names the make targets that install, `install` unless
# a caller says otherwise. It is expanded unquoted, one word per target.
# shellcheck disable=SC2086
cyan_do_separate_confmakeinstall() {
    rm -rf ./_build &&
    mkdir _build && cd _build &&
    ../configure --disable-shared --enable-static --prefix="$CYANRIPINSTALLDIR" "$@" &&
    make && make ${CYAN_INSTALL_TARGETS:-install}
}

cyan_do_cmakeinstall() {
    PKG_CONFIG=pkg-config cmake -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -B _build -G Ninja -DBUILD_SHARED_LIBS=off \
            -DCMAKE_INSTALL_PREFIX="$CYANRIPINSTALLDIR" -DUNIX=on \
            -DCMAKE_FIND_ROOT_PATH="$(cygpath -pm "$CYANRIPINSTALLDIR:$MINGW_PREFIX:$MINGW_PREFIX/$MINGW_CHOST")" \
            -DCMAKE_PREFIX_PATH="$(cygpath -pm "$CYANRIPINSTALLDIR:$MINGW_PREFIX:$MINGW_PREFIX/$MINGW_CHOST")" \
            -DCMAKE_FIND_ROOT_PATH_MODE_LIBRARY=ONLY \
            -DCMAKE_FIND_ROOT_PATH_MODE_INCLUDE=ONLY \
            -DCMAKE_BUILD_TYPE=Release "$@" &&
        ninja -C _build && ninja -C _build install
}

build_lame() {
    # MSYS2's lame moved to 4.0 by 2026-10-26, whose libmp3lame links an
    # external libmpg123 as its decoder (its configure.ac:572-586). FFmpeg's
    # check links -lmp3lame alone against the static library, so it stopped
    # with `libmp3lame >= 3.98.3 not found` on the first build after the
    # cache moved, in our pull request #60. 3.100 is what MSYS2 shipped until
    # then and what the Linux job's Ubuntu 24.04 ships. Without its decoder
    # and the lame program it needs nothing else; ours is found before
    # MSYS2's, and cyan_hide_conflicting_libs hides theirs from cyanrip's link.
    # Moved to 4.0 on 2026-11-02, still built without its decoder, so still
    # needing no libmpg123: 3.101 fixed a buffer overflow in the encoder
    # (LAME bug #500), a crash in init_xrpow_core_sse (#496) and an ABR
    # assertion (#501), all in the library this links; 4.0 fixed building
    # with recent GCC and the version every MP3's LAME tag carries, which
    # 3.101 cut short. 4.0's two security fixes, in the Blade DLL and the
    # AIFF reader, are in parts this build does not compile.
    cyan_do_tarball "https://downloads.sourceforge.net/lame/lame-4.0.tar.gz" "$LAME_SHA256" 4.0 &&
    cyan_do_separate_confmakeinstall --build="$MINGW_CHOST" --host="$MINGW_CHOST" \
        --disable-{decoder,frontend}
}

build_curl() {
    cyan_do_vcs "https://github.com/curl/curl.git" "$CURL_COMMIT" curl-8_23_0 &&
    autoreconf -fi &&
    sed -ri "s;(^SUBDIRS = lib) src (include) scripts;\1 \2;" Makefile.in &&
#    CPPFLAGS+=" -DNGHTTP2_STATICLIB" \
    # Schannel, Windows' own TLS. The option was --with-winssl, which this
    # curl's configure no longer has: it ignored it, and --without-ssl then
    # built curl with no TLS at all, so every HTTPS fetch failed. configure
    # refuses --without-ssl beside a TLS backend, so ssl left that list too.
    cyan_do_separate_confmakeinstall --with-{schannel,winidn,nghttp2} \
        --without-{gnutls,mbedtls,libssh2,random,ca-bundle,ca-path,librtmp,brotli,debug,libpsl,zstd,nghttp2,ldap,ldap-lib} \
        --disable-{ldap,ldaps}
}

build_neon() {
    # Its library, headers and neon.pc only. `make install` also installs the
    # man pages, which a git checkout lacks (a release tarball ships them
    # built), so it fails at install-man. The script ignored that until each
    # step's failure stopped the build: every earlier Windows log carries
    # "cannot stat 'doc/man/*.3'" (2026-10-16).
    cyan_do_vcs "https://github.com/notroj/neon.git" "$NEON_COMMIT" 0.37.1 &&
    ./autogen.sh &&
    CYAN_INSTALL_TARGETS="install-lib install-headers install-config" \
        cyan_do_separate_confmakeinstall --disable-{nls,debug,webdav}
}

build_libmusicbrainz() {
    cyan_do_vcs "https://github.com/cyanreg/libmusicbrainz.git" "$LIBMUSICBRAINZ_COMMIT" "no release" &&
    cyan_do_cmakeinstall
}

build_libqrencode() {
    # The MSYS2 package only ships an import library, which would leave the
    # binary needing a DLL, so build it here. The tools pull in libpng and are
    # of no use to us.
    cyan_do_vcs "https://github.com/fukuchi/libqrencode.git" "$LIBQRENCODE_COMMIT" v4.1.1 &&
    cyan_do_cmakeinstall -DWITH_TOOLS=NO -DWITH_TESTS=NO -DWITHOUT_PNG=YES &&
    pkg-config --exists libqrencode
}

build_ffmpeg() {
    cyan_do_vcs "https://github.com/FFmpeg/FFmpeg.git" "$FFMPEG_COMMIT" n9.1 &&
    cyan_do_separate_confmakeinstall --pkg-config-flags=--static \
        --disable-{programs,devices,filters,decoders,hwaccels,encoders,muxers} \
        --disable-{debug,protocols,demuxers,parsers,doc,swscale,network} \
        --disable-{avdevice,autodetect} \
        --disable-bsfs --enable-protocol=file,data \
        --enable-encoder=flac,tta,aac,wavpack,alac,pcm_s16le,pcm_s32le \
        --enable-muxer=flac,tta,ipod,wv,mp3,opus,ogg,wav,pcm_s16le,pcm_s32le,image2,singlejpeg \
        --enable-parser=png,mjpeg --enable-decoder=mjpeg,png \
        --enable-demuxer={image2,image_jpeg_pipe,image_png_pipe} \
        --enable-{bzlib,zlib,lzma,iconv} \
        --enable-filter={hdcd,aemphasis,ebur128,anullsink,aresample} \
        --enable-lib{mp3lame,vorbis,opus} \
        --enable-encoder={libmp3lame,libvorbis,libopus}
}

build_cyanrip() {
    cd "$CYANRIPREPODIR"
    cyan_hide_conflicting_libs
    PKG_CONFIG=pkg-config \
    CFLAGS+=" -DLIBXML_STATIC -DCURL_STATICLIB $(printf ' -I%s' "$(cygpath -m "$CYANRIPINSTALLDIR/include")")" \
        LDFLAGS+="$(printf ' -L%s' "$(cygpath -m "$CYANRIPINSTALLDIR/lib")")" \
        meson setup build --default-library=static --buildtype=release --prefix="$CYANRIPINSTALLDIR" --backend=ninja &&
    # The program this job ships, not every target: tests/diagrecord.c uses
    # fork() and <sys/wait.h>, which Windows lacks, and this job never ran the
    # tests. The suite runs on the Linux and macOS jobs.
    ninja -C build src/cyanrip.exe && strip --strip-all build/src/cyanrip.exe -o cyanrip.exe
}

# Built when run; tests/mingw_build.py sources it for its functions alone
if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    cd "$(dirname "$0")"
    buildCyanrip
fi
