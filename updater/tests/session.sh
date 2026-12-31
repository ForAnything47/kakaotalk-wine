#!/bin/bash
set -euo pipefail
cd /test
exec > /test/session.log 2>&1
export PATH="/runner/bin:/usr/bin" WINEPREFIX=/tmp/prefix WINELOADER=/runner/bin/wine WINESERVER=/runner/bin/wineserver
export WINEDLLOVERRIDES="winemenubuilder.exe=;mscoree=;mshtml=" WINEDEBUG=-all
export TEST_WAYLAND="$WAYLAND_DISPLAY"
unset WAYLAND_DISPLAY
test -n "$DISPLAY"
if [[ ${KAKAO_PROBE_ONLY:-0} == 1 ]]; then
    python3 -I -c 'from Xlib.display import Display; d = Display(); d.sync(); d.close()'
    echo PASS > passed
    exit 0
fi
python3 -u /checks/watcher.py >watcher.log 2>&1 &
sleep .35
xembedsniproxy >proxy.log 2>&1 &
wineboot -i
wineserver -w
wineserver -p40
trap 'wineserver -k || true; wineserver -w' EXIT
group=05-touchscreen
trap 'echo "FAIL $group (line $LINENO)" >&2' ERR
# The isolated KWin instance has no direct-touch input.
if /runner/bin/kakao-touch-device; then exit 1; else [[ $? == 1 ]]; fi
for arch in x86_64 i386;do
    group=05-touchscreen/$arch
    env -u WINE_KAKAO_DIRECT_TOUCH TEST_EXPECT_TOUCH=0 wine "metrics-$arch.exe"
    WINE_KAKAO_DIRECT_TOUCH=1 TEST_EXPECT_TOUCH=1 wine "metrics-$arch.exe"
    WINE_KAKAO_DIRECT_TOUCH=0 TEST_EXPECT_TOUCH=0 wine "metrics-$arch.exe"
    wine "touch-$arch.exe" || { echo "touch-$arch failed $?"; exit 1; }
    echo "PASS $group"
    group=06-emoji/$arch
    wine "sweep-$arch.exe" > "$arch.out"
    tail -1 "$arch.out" | grep -E '^OK [1-9][0-9]* glyphs, [1-9][0-9]* images'
done
group=06-emoji
cmp x86_64.out i386.out
group=01-qt-transparency/07-clipboard
python3 /checks/check-visual.py
group=07-clipboard
python3 /checks/check-files.py
group=04-menu-focus
python3 /checks/check-focus.py
python3 /checks/check-menu.py
group=03-tray-activation/02-window-management
python3 -u /checks/check-restore.py
echo PASS > passed
