#!/bin/sh
# Install a CI job's packages, from another mirror where the first is slow:
#
#   .github/apt-install.sh PACKAGE...
#
# On 2026-12-28 three jobs died in this step at its ten-minute limit with no
# test run. Their mirror, Azure's, was sending, at a few kilobytes a second:
# .github/apt-retries.conf gives up on one that sends nothing, and apt itself
# never on one that is slow. So each try has a limit of its own, and after the
# first the runner's Azure mirror is left out, for the next on its list. What a
# try has downloaded is kept for the one after it.
#
# Only the fetching is timed and tried again. Unpacking is not: a dpkg that is
# killed half way leaves the machine to be repaired.
set -eu
mirrors=${APT_MIRRORS:-/etc/apt/apt-mirrors.txt}
sources=${APT_SOURCES:-/etc/apt/sources.list.d}

sudo cp "$(dirname "$0")/apt-retries.conf" /etc/apt/apt.conf.d/80-ci-retries

# The update and the download, within one limit
fetched() {
    # shellcheck disable=SC2016 # expanded by the inner shell
    sudo timeout --kill-after=10 "$limit" sh -c \
        'apt-get update && exec apt-get install -y --download-only "$@"' sh "$@"
}

for limit in 180 240 300; do
    if fetched "$@"; then
        sudo apt-get install -y "$@"
        exit
    fi
    echo "the packages were not fetched within ${limit}s: another mirror next" >&2
    # The runner lists its mirrors in a file, or names one in each source
    if [ -f "$mirrors" ] && grep -qv 'azure\.archive' "$mirrors"; then
        sudo sed -i '/azure\.archive/d' "$mirrors"
    fi
    for f in "$sources"/*.sources "$sources"/*.list; do
        if [ -f "$f" ]; then
            sudo sed -i 's/azure\.archive\.ubuntu\.com/archive.ubuntu.com/' "$f"
        fi
    done
done
echo "the packages could not be fetched in three tries" >&2
exit 1
