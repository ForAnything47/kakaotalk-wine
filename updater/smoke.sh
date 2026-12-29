#!/bin/bash
set -euo pipefail
base=$(cd "$(dirname "$0")" && pwd)
args=()
duration=140
if [[ ${3:-} == --probe ]]; then
    args+=(--setenv KAKAO_PROBE_ONLY 1)
    duration=30
fi
for key in WINE_QT_TOOLTIP_ALPHA WINE_DWRITE_CBDT_PNG WINE_CLIPBOARD_DIB_PNG WINE_QT_NOTIFICATION_ALPHA WINE_KWIN_RESTORE WINE_KWIN_KEEP_GL_SIZE WINE_KWIN_TRAY_MENU WINE_KWIN_TRAY_TIME WINE_KWIN_RESYNC WINE_QT_MENU_NOFOCUS; do
    args+=(--setenv "$key" 1)
done
source "$base/masks.sh"
timeout --kill-after=5s "${duration}s" bwrap --die-with-parent --unshare-pid --unshare-ipc --unshare-net --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc /etc --dir /home --ro-bind /sys /sys \
    "${masks[@]}" \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --tmpfs /var \
    --ro-bind "$1" /runner --ro-bind "$base/tests" /checks --bind "$2" /test --chdir /test \
    --setenv HOME /tmp/home --setenv XDG_RUNTIME_DIR /tmp/runtime --setenv PATH /usr/bin --setenv LANG C.UTF-8 \
    --setenv NO_AT_BRIDGE 1 --setenv USER "$(id -un)" --setenv LIBGL_ALWAYS_SOFTWARE 1 "${args[@]}" \
    bash -ec 'mkdir -m700 /tmp/home /tmp/runtime;mkdir -m1777 /tmp/.X11-unix
    mkdir -p /tmp/home/.config;printf "[Xwayland]\nXwaylandEisNoPromptApps=python3,python\n" >/tmp/home/.config/kwinrc
    extra=()
    if [[ $(kwin_wayland --help 2>&1) == *--no-kactivities* ]]; then extra+=(--no-kactivities); fi
    exec dbus-run-session -- kwin_wayland --virtual --width 1200 --height 900 --xwayland \
        --no-global-shortcuts --no-lockscreen "${extra[@]}" --exit-with-session /checks/session.sh'
grep -qx PASS "$2/passed"
