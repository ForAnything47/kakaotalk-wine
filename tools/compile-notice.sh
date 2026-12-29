#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
source "$root/updater/masks.sh"
mkdir -p "$2"
bwrap --die-with-parent --unshare-pid --unshare-ipc --unshare-net --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc /etc \
    "${masks[@]}" --dev /dev --proc /proc --tmpfs /tmp --tmpfs /var --setenv PATH /usr/bin \
    --ro-bind "$1" /sdk --bind "$2" /output --ro-bind "$root/tools/setup-dialog.c" /notice.c --chdir /tmp \
    bash -ec '
clang -target x86_64-w64-windows-gnu -isystem /sdk/include/wine/msvcrt -isystem /sdk/include/wine/windows \
    -D__WINESRC__ -fno-stack-protector -O1 -c /notice.c -o /tmp/notice.obj
lld-link -entry:start -subsystem:console -nodefaultlib -out:/output/notice.exe /tmp/notice.obj \
    -libpath:/sdk/lib/wine/x86_64-windows libkernel32.a libuser32.a libmsvcrt.a
'
