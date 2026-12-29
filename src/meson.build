build_opts = [
    '-D_ISOC11_SOURCE', '-D_XOPEN_SOURCE=700', '-U__STRICT_ANSI__',

    # Warnings
    '-Wundef', '-Wmissing-prototypes', '-Wshadow', '-Wparentheses',
    '-Wpointer-arith', '-Wno-pointer-sign',

    # -Wextra, less two of its checks, so tools/warn-gate.py holds the rest of
    # it at zero like everything above: missing initialisers, type limits,
    # empty bodies, implicit fall-through. The two left off were read site by
    # site on 2026-11-03 (`tools/warn-gate.py --extra` lists them):
    # -Wunused-parameter's 16 are callbacks and upstream signatures with a
    # fixed shape, and stubs for a library a build may lack; -Wsign-compare's
    # 13 compare a non-negative int with a length, a byte, an enum or the -Z
    # repeat count, whose limit -r's option table floors at 0. None is a
    # defect. The cost of leaving them off: a new site of either kind fails
    # nothing and shows only in --extra's list.
    # Meson's configure says "Consider using the built-in warning_level
    # option" for this line, and that is deliberate: warning_level=2 would
    # add -Wextra only to a build directory set up after the change, and a
    # -Dwarning_level=1 would take it away without a word.
    '-Wextra', '-Wno-unused-parameter', '-Wno-sign-compare',

    # Warnings to treat as errors
    '-Werror=implicit-function-declaration',

    # cyanrip_log() and friends carry av_printf_format() so that -Wformat
    # applies to them at all -- until it was added, not one format string in
    # the program had ever been checked. An error rather than a warning
    # because the output is an archival record: a mismatch here is a wrong
    # number, or adjacent process memory, printed into a file nobody can
    # re-take a measurement for.
    '-Werror=format', '-Werror=format-extra-args',

    # The rest of -Wformat's checks: a non-literal format, %n, and a format
    # with no arguments to check (review C item 3.9)
    '-Wformat=2',
]

#fix for MinGW32
if host_machine.system() == 'windows' and cc.sizeof('void*') == 4
  build_opts += '-D__MINGW_USE_VC2005_COMPAT'
endif

# Hardening, asked for here rather than left to the compiler's vendor:
# Ubuntu's GCC supplies these, MinGW's and macOS's Clang do not (review C item
# 3.5; the set is the coding skill's c-build module at claude-code-skills
# 951bf00). Each must link, not only compile: a static MinGW link can lack
# __stack_chk_fail. FORTIFY needs optimisation, sanitizers do not support it,
# and the Windows build sets it to 0 itself (.github/mingw-build.sh); -U first,
# so a vendor's own level is replaced rather than redefined.
hardening = [ '-fstack-protector-strong', '-fstack-clash-protection',
              '-fcf-protection=full' ]
if get_option('b_sanitize') == 'none' and \
   get_option('optimization') not in [ '0', 'plain' ] and \
   host_machine.system() != 'windows'
  hardening += [ '-U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=3' ]
endif
# Clang only warns about a flag it ignores on the target, as Apple's does with
# -fstack-clash-protection on arm64, so a link check alone let that one in and
# every compile on macOS then warned; checked as an error, it is left out. GCC
# has no such warning, and is checked as before.
#
# The error is only worth asking for while the probe links without any flag.
# An argument in LDFLAGS that Clang ignores, -mmacosx-version-min on Linux,
# passes the compile-only check above and then fails every link check below,
# which until 2026-11-03 left out all four flags with setup succeeding. (In
# CFLAGS it fails the check above, and the flags are checked as for GCC.)
# Clang is then checked without the error, and the setup says why.
hardening_probe = 'int main(int c, char **v) { char b[64]; b[c & 63] = 0; return v[0][0] + b[1]; }'
strict_check = cc.get_supported_arguments('-Werror=unused-command-line-argument')
if strict_check.length() > 0 and \
   not cc.links(hardening_probe, args: strict_check,
                name: 'the hardening probe, with no flag')
  warning('The hardening probe does not link with ' +
          '-Werror=unused-command-line-argument even without a hardening ' +
          'flag, so this compiler ignores an argument in LDFLAGS or CFLAGS. ' +
          'The flags are checked without that error, and one the target ' +
          'ignores will warn on every compile.')
  strict_check = []
endif
foreach flag : hardening
  if cc.links(hardening_probe, args: strict_check + flag.split(), name: flag)
    build_opts += flag.split()
  endif
endforeach
add_project_link_arguments(
    cc.get_supported_link_arguments('-Wl,-z,relro', '-Wl,-z,now',
                                    '-Wl,-z,noexecstack'),
    language: 'c')

static_build = get_option('default_library') == 'static'

# Required dependencies
dependencies = [
    # ffmpeg libs. Each minimum is the oldest a CI job builds: FFmpeg 6.1.1's
    # libraries, libcdio 2.1.0 and libcurl 8.5.0 are Ubuntu 24.04's, which the
    # Linux job builds with; every other job builds newer ones. Raised from
    # FFmpeg 5.1, libcdio 2.0 and curl 7.66.0, which no job built, for .29
    # (docs/history/DEPENDENCY-PLAN.md section 3).
    dependency('libavcodec', version: '>= 60.31.102'),
    dependency('libavformat', version: '>= 60.16.100'),
    dependency('libswresample', version: '>= 4.12.100'),
    dependency('libavfilter', version: '>= 9.12.100'),
    dependency('libavutil', version: '>= 58.29.100'),

    # other dependencies
    dependency('libcdio', version: '>= 2.1.0'),
    dependency('libcdio_paranoia', version: '>= 10.2'),
    dependency('libmusicbrainz5', version: '>= 5.1', static: static_build),
    # static: a static curl with Schannel needs secur32 and crypt32 from
    # its Libs.private, which only a static lookup reads (review C item 1.5)
    dependency('libcurl', version: '>= 8.5.0', static: static_build),

    # misc
    dependency('threads'),
    cc.find_library('m', required : true),
]

# Base files
# Regenerated on every build, because the header must notice a round file being
# *added* and not only one it already knew about changing. A configure-time glob
# and a depfile both enumerate what existed last time, so a new lap file appears
# and the header goes on describing the previous one -- this shipped a binary
# reporting "lap 2" from a tree whose latest lap was 3.
#
# The generator rewrites the file only when its content changes, so running
# always costs a python invocation rather than a rebuild of everything that
# includes it.
# Round 10 §J1(b). Built as a list rather than a ternary so the flag is either
# present or absent: passing a placeholder like '--no-op' to make both branches
# the same shape would be an argument the tool must then accept, and a tool that
# accepts a meaningless flag will one day accept a misspelt meaningful one.
handshake_declare_args = []
if get_option('declare_released')
    handshake_declare_args += '--declare-released'
endif

handshake_state_h = custom_target('handshake_state.h',
    output: 'handshake_state.h',
    build_always_stale: true,
    command: [ python3,
               meson.project_source_root() / 'tools/gen-handshake-state.py',
               handshake_declare_args,
               '@OUTPUT@' ],
    build_by_default: true,
)

sources = [
    'cyanrip_encode.c',
    'cyanrip_log.c',
    'log_escape.c',
    'owed_text.c',
    'cyanrip_main.c',
    'naming.c',
    'fun512.c',
    'utils.c',

    'fifo_frame.c',
    'fifo_packet.c',

    'discid.c',
    'musicbrainz.c',
    'qrcode.c',
    'coverart.c',
    'accurip.c',
    'acoustid.c',
    'json.c',

    'cue_writer.c',

    'cdtext.c',
    'cache_probe.c',
    'drive_caps.c',
    'stall_watchdog.c',
    'diagnostics.c',

    'pregap.c',

    # Handshake state, compiled in so a rip can report whether it came from a
    # mutually-verified build or a mid-round working tree. Regenerated whenever
    # a round file changes, so it cannot go stale against the record.
    handshake_state_h,

    # Version
    # A9 (Platterpus, round 7): mark a dirty tree in the build tag. Two golden
    # references have carried a banner naming a commit three behind their stated
    # pin. Both were provable from content so nothing was lost -- but a stale
    # banner on a reference generated from a build that still has the defect is
    # the one failure mode that looks like success.
    # No .git (a source tarball) used to land here as "-dirty" with an EMPTY
    # sha: git rev-parse printed nothing, git diff failed, and the sh -c still
    # exited 0 -- so meson's fallback never fired and the banner read
    # "platterpus-fork-g-dirty". That names no build and asserts a modification
    # that did not happen, permanently, in every logfile it writes.
    #
    # git archive substitutes the commit into src/archive-version.txt via
    # .gitattributes export-subst, so an archive can still name itself. In a
    # working tree that file still holds the literal placeholder, which starts
    # with '$' and so fails the hex test below.
    #
    # THE TAG'S LENGTH MUST NOT DEPEND ON THE CLONE (2026-11-04). `git
    # rev-parse --short` takes its length from the repository's object count:
    # seven characters until about 16,000 objects, eight after. This
    # repository passed that line with .29, so a full clone built
    # `platterpus-fork-g8d2ca726` where the release manifest, the ledger, our
    # laps and Platterpus's pin all say `8d2ca72`, and their installer refused
    # the owner's install of .29 with their 0.7.120 (platterpus@7fdc33a1, which
    # pins seven in their clone). Seven is what every record of ours writes, so
    # the build asks for it: `--short=7` is lengthened only for a prefix that is
    # ambiguous. An archive's `%h` is sized by whichever git made the archive,
    # so the file carries the full hash and the first seven are taken here.
    vcs_tag(command: ['sh', '-c',
                      'cd ' + meson.project_source_root() +
                      ''' && if git rev-parse --short=7 HEAD >/dev/null 2>&1; then
                             printf %s "$(git rev-parse --short=7 HEAD)$(git diff --quiet HEAD || printf -- -dirty)"
                           else
                             a=$(cat src/archive-version.txt 2>/dev/null | tr -d " \n")
                             case "$a" in
                               [0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]*) printf %s "$(printf %s "$a" | cut -c1-7)" ;;
                               *) printf %s "unknown" ;;
                             esac
                           fi'''],
                      input: 'version.c.in', output: 'version.c',
                      fallback: 'release')
]

# Optional, for printing MusicBrainz submission URLs as QR codes
qrencode = dependency('libqrencode', version: '>= 4.0', required: false,
                      static: static_build)
if qrencode.found()
    conf.set('HAVE_QRENCODE', 1)
    dependencies += qrencode
else
    message('libqrencode not found, MusicBrainz URLs won\'t be printed as QR codes')
endif

# Optional, for AcoustID fingerprinting
chromaprint = dependency('libchromaprint', version: '>= 1.4', required: false,
                         static: static_build)
if chromaprint.found()
    conf.set('HAVE_CHROMAPRINT', 1)
    dependencies += chromaprint
else
    message('libchromaprint not found, tracks won\'t be fingerprinted for AcoustID')
endif

# Check for wmain support (Windows/MinGW)
if cc.links('int wmain() { return 0; }', args: '-municode')
     conf.set('HAVE_WMAIN', 1)
     build_opts += '-municode'
endif

add_project_arguments(build_opts, language: 'c')

cyanrip_exe = executable('cyanrip',
    install: true,
    sources: sources,
    dependencies: dependencies,
)
