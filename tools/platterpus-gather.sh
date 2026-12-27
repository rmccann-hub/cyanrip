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
# ~/Downloads/output-gather/send-<time>.tar.gz.
#
# What goes in:
#   - each test session folder started since the last gather: its bundle if
#     the test made one, else the folder's text files (logs, transcripts,
#     .json records, .cue, .toc), never audio or pictures;
#   - any rip bundle Platterpus saved under ~/.local/share/platterpus/bundles
#     since the last gather;
#   - the app log (log.txt, and any rotated log.txt.N) and the drive-speed
#     history.
# It only copies. Nothing is moved or deleted, so the speed history keeps
# building from test to test.
set -euo pipefail

rig="$HOME/platterpus-rig"
data="$HOME/.local/share/platterpus"
# In Downloads, in a folder named for what made it: our owner's rule of
# 2026-12-26, "i want to keep my shit clean". It was ~/platterpus-send before.
out="$HOME/Downloads/output-gather"
mark="$out/.last-gather"

mkdir -p "$out"
if [ ! -f "$mark" ] && [ -f "$HOME/platterpus-send/.last-gather" ]; then
    cp -p "$HOME/platterpus-send/.last-gather" "$mark"
fi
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

# 1. The app log and the drive-speed history, copied.
for f in "$data"/log.txt "$data"/log.txt.* "$data"/drive-speed-history.jsonl; do
    if [ -f "$f" ]; then cp -p "$f" "$dest/app/"; fi
done

# 2. Each test session started since the last gather. Session folders are
#    named by their start time in UTC, so the names sort by time.
sessions=0
if [ -d "$rig" ]; then
    for s in "$rig"/platterpustestsession*/; do
        [ -d "$s" ] || continue
        name=$(basename "$s")
        stamp=${name#platterpustestsession}
        if [[ ! "$stamp" > "$since" ]]; then continue; fi
        mkdir -p "$dest/sessions/$name"
        # Platterpus 0.7.133 names a bundle platterpusbundle<stamp>.tar.gz
        # (evidence_bundle.py:197). Any *bundle*.tar.gz, in any case, is taken,
        # so a bundle renamed on the way is not dropped for its loose files.
        mapfile -d '' bundles < <(find "$s" -maxdepth 2 -type f \
            -iname '*bundle*.tar.gz' -print0)
        if [ "${#bundles[@]}" -gt 0 ]; then
            cp -p "${bundles[@]}" "$dest/sessions/$name/"
            echo "  $name: its bundle, $(basename -a "${bundles[@]}" | paste -sd ' ')"
        else
            (cd "$rig" && find "$name" -type f \( -name '*.txt' -o -name '*.log' \
                -o -name '*.json' -o -name '*.jsonl' -o -name '*.cue' \
                -o -name '*.toc' -o -name '*.md' -o -name '*.tsv' \) \
                -exec cp -p --parents {} "$dest/sessions/" \;)
            n=$(find "$dest/sessions/$name" -type f | wc -l)
            echo "  $name: no bundle, so its $n text file(s)"
        fi
        sessions=$((sessions + 1))
    done
fi

# 3. Rip bundles saved outside a test session since the last gather.
rips=0
if [ -d "$data/bundles" ]; then
    if [ -f "$mark" ]; then newer=(-newer "$mark"); else newer=(-mmin -1440); fi
    while IFS= read -r -d '' b; do
        mkdir -p "$dest/rip-bundles"
        cp -p "$b" "$dest/rip-bundles/"
        rips=$((rips + 1))
    done < <(find "$data/bundles" -maxdepth 1 -type f "${newer[@]}" -print0)
fi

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
