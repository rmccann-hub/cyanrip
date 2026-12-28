#!/bin/bash
#
# This file is part of cyanrip.
#
# cyanrip is free software; you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License as published by the Free Software Foundation; either
# version 2.1 of the License, or (at your option) any later version.
#
# cyanrip is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public
# License along with cyanrip; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA
#
# platterpus-gather.sh: packs everything from the Platterpus tests run since
# the last time it ran into ONE file,
# ~/Downloads/output-platterpus/bundles/send-<time>.tar.gz.
#
# What goes in:
#   - each test session folder, and each folder of a script run by hand,
#     started since the last gather: its bundle if the test made one, else the
#     folder's text files (logs, transcripts, .json records, .cue, .toc), never
#     audio or pictures;
#   - any rip's report bundle Platterpus saved since the last gather;
#   - the app log (log.txt), its log of warnings, errors and crashes alone
#     (problems.txt, from 0.7.144), any older part of either, and the
#     drive-speed history.
# Platterpus keeps tests and bundles in output-platterpus/ in Downloads from
# 0.7.143, and kept them in ~/platterpus-rig/ and ~/.local/share/platterpus/
# before. Its logs are in ~/.local/state/platterpus/ from 0.7.144, which leaves
# copies in output-platterpus/logs, where 0.7.143 kept them. Every place is
# read, since neither side deletes an old one by itself.
# It only copies. Nothing is moved or deleted, so the speed history keeps
# building from test to test.
set -euo pipefail

# The desktop's own Downloads folder, whatever its name and wherever it is, read
# as Platterpus's user_dirs.py reads it: a value that is not under $HOME or /,
# or is the home folder itself, is passed over, and a Downloads that is there
# and is no folder gives the home folder.
downloads="$HOME/Downloads"
while IFS= read -r v; do
    while [ "${v%/}" != "$v" ]; do v=${v%/}; done
    if [[ "$v" == "\$HOME/"* ]]; then
        v=${v#??????}
        while [ "${v#/}" != "$v" ]; do v=${v#/}; done
        downloads="$HOME/$v"; break
    fi
    if [[ "$v" == /* ]]; then downloads="$v"; break; fi
done < <(sed -nE 's/^[[:space:]]*XDG_DOWNLOAD_DIR[[:space:]]*=[[:space:]]*"([^"]*)"[[:space:]]*$/\1/p' \
    "${XDG_CONFIG_HOME:-$HOME/.config}/user-dirs.dirs" 2>/dev/null)
if { [ -e "$downloads" ] || [ -L "$downloads" ]; } && [ ! -d "$downloads" ]; then
    downloads="$HOME"
fi
if [ "${1:-}" = "--downloads-folder" ]; then echo "$downloads"; exit; fi

# One folder for what both programs write: our owner's word of 2026-12-26,
# "pick a spot, common for cyanrip fork to also save to if needed" (US-86)
top="$downloads/output-platterpus"
rig="$HOME/platterpus-rig"
data="$HOME/.local/share/platterpus"
out="$top/bundles"
mark="$out/.last-gather"

mkdir -p "$out"
# When it last ran, from where this script kept that before
for old in "$downloads/output-gather" "$HOME/platterpus-send"; do
    if [ ! -f "$mark" ] && [ -f "$old/.last-gather" ]; then
        cp -p "$old/.last-gather" "$mark"
    fi
done
now=$(date -u +%Y%m%dt%H%M%Sz)
if [ -f "$mark" ]; then
    since=$(cat "$mark")
else
    since=$(date -u -d '24 hours ago' +%Y%m%dt%H%M%Sz)
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
dest="$work/send-$now"
mkdir -p "$dest/app" "$dest/sessions"

# 1. The app's logs and the drive-speed history, copied from the newest place
#    that has a log: each version moves them to its own when it first starts,
#    and only the state folder has every older part.
for logs in "${XDG_STATE_HOME:-$HOME/.local/state}/platterpus" "$top/logs" "$data"; do
    if [ -f "$logs/log.txt" ]; then break; fi
done
for f in "$logs"/log.txt "$logs"/log.txt.* "$logs"/problems.txt "$logs"/problems.txt.* \
         "$logs"/drive-speed-history.jsonl; do
    if [ -f "$f" ]; then cp -p "$f" "$dest/app/"; fi
done

# 2. Each test session started since the last gather, and from 0.7.144 each
#    script run by hand. Their folders are named by their start time in UTC, so
#    the names sort by time.
sessions=0
for tests in "$top/tests" "$rig"; do
    for s in "$tests"/platterpustestsession*/ "$tests"/scriptrun*/; do
        [ -d "$s" ] || continue
        name=$(basename "$s")
        stamp=${name#platterpustestsession}
        stamp=${stamp#scriptrun}
        if [[ ! "$stamp" > "$since" ]]; then continue; fi
        mkdir -p "$dest/sessions/$name"
        # Platterpus 0.7.133 names a bundle platterpusbundle<stamp>.tar.gz
        # (evidence_bundle.py:197). Any *bundle*.tar.gz, in any case, is taken,
        # so a bundle renamed on the way is not dropped for its loose files.
        mapfile -d '' bundles < <(find "$s" -maxdepth 2 -type f \
            -iname '*bundle*.tar.gz' -print0)
        # From 0.7.135 it is in the one folder of files to send, named for the
        # test, with the session's stamp.
        if [ "${#bundles[@]}" -eq 0 ]; then
            mapfile -d '' bundles < <(find "$out" "$rig/bundles" -maxdepth 1 \
                -type f -name "platterpus*$stamp.tar.gz" \
                ! -name 'platterpusReportbundle*' -print0 2>/dev/null)
        fi
        if [ "${#bundles[@]}" -gt 0 ]; then
            cp -p "${bundles[@]}" "$dest/sessions/$name/"
            echo "  $name: its bundle, $(basename -a "${bundles[@]}" | paste -sd ' ')"
        else
            (cd "$tests" && find "$name" -type f \( -name '*.txt' -o -name '*.log' \
                -o -name '*.json' -o -name '*.jsonl' -o -name '*.cue' \
                -o -name '*.toc' -o -name '*.md' -o -name '*.tsv' \) \
                -exec cp -p --parents {} "$dest/sessions/" \;)
            n=$(find "$dest/sessions/$name" -type f | wc -l)
            echo "  $name: no bundle, so its $n text file(s)"
        fi
        sessions=$((sessions + 1))
    done
done

# 3. Rip bundles saved outside a test session since the last gather: every file
#    of the oldest place, and by name in the two that hold tests' bundles too.
rips=0
if [ -f "$mark" ]; then newer=(-newer "$mark"); else newer=(-mmin -1440); fi
while IFS= read -r -d '' b; do
    mkdir -p "$dest/rip-bundles"
    cp -p "$b" "$dest/rip-bundles/"
    rips=$((rips + 1))
done < <({ find "$data/bundles" -maxdepth 1 -type f "${newer[@]}" -print0 || true
           find "$out" "$rig/bundles" -maxdepth 1 -type f "${newer[@]}" \
               -name 'platterpusReportbundle*.tar.gz' -print0; } 2>/dev/null)

(cd "$dest" && find . -type f ! -name SHA256SUMS -exec sha256sum {} + | sort -k2) \
    > "$work/SHA256SUMS"
mv "$work/SHA256SUMS" "$dest/SHA256SUMS"

file="$out/send-$now.tar.gz"
# --numeric-owner writes no user or group name into the file
tar -C "$work" --owner=0 --group=0 --numeric-owner -czf "$file" "send-$now"
echo "$now" > "$mark"

echo
app=$(find "$dest/app" -maxdepth 1 -type f -printf '%f ')
echo "Packed $sessions test session(s), $rips rip bundle(s), and from the app: ${app:-nothing, as neither the log nor the history was found}"
echo "UPLOAD THIS ONE FILE: $file"
if command -v xdg-open >/dev/null 2>&1; then
    (xdg-open "$out" >/dev/null 2>&1 &)
fi
