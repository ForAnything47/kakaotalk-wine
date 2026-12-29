#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
base=$(cd "$(dirname "$0")" && pwd)
if [[ -n ${5:-} ]]; then
    root=$(realpath -e "$5")
    [[ "$root" != / && -x "$root/usr/bin/gcc" && -r "$root/etc/os-release" ]]
    layout=(--ro-bind "$root" /)
else
    source "$base/masks.sh"
    layout=(--ro-bind /usr /usr --ro-bind /etc /etc "${masks[@]}")
fi
exec bwrap --die-with-parent --unshare-pid --unshare-ipc --unshare-net --new-session --clearenv \
    "${layout[@]}" --dev /dev --proc /proc --tmpfs /tmp --tmpfs /var --dir /home/build \
    --setenv PATH /usr/bin:/bin --setenv HOME /home/build --setenv LANG C.UTF-8 \
    --ro-bind "$base" /kit --ro-bind "$(realpath "$1")" /input.tar.gz --bind "$(realpath "$2")" /build --chdir /build \
    bash /kit/full-build.sh "$3" "${4:-2}"
