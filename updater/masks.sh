# SPDX-License-Identifier: MIT
masks=()
# Mirror the host loader layout, e.g. Fedora's /lib64 -> usr/lib64.
for dir in bin lib lib64; do
    if [[ -L /$dir ]]; then
        masks+=(--symlink "$(readlink "/$dir")" "/$dir")
    elif [[ -d /$dir ]]; then
        masks+=(--ro-bind "/$dir" "/$dir")
    fi
done
for item in /usr/lib/wine /usr/share/wine /usr/include/wine /usr/lib64/wine /usr/lib/*-linux-gnu/wine; do
    if [[ -d "$item" && $(realpath "$item") == "$item" ]]; then masks+=(--tmpfs "$item"); fi
done
for item in /usr/bin/{wine*,widl,wmc,wrc,pacman}; do
    if [[ -f "$item" && ! -L "$item" ]]; then masks+=(--ro-bind /dev/null "$item"); fi
done
