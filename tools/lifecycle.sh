#!/bin/bash
# Mount only the project payload, fixture inputs and a disposable, empty HOME.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
[[ $EUID != 0 ]]
if [[ ${1:-} == --diagnostics ]]; then
    session=/src/tools/check-startup.py
    expected='PASS diagnostic fixtures'
    inputs=()
else
    session=/src/tools/lifecycle-session.sh
    expected='PASS lifecycle'
    : "${RUNNER_A:?Supply first local release tarball}"
    : "${RUNNER_B:?Supply second local release tarball}"
    : "${NOTICE_EXE:?Supply local testing fixture compiled with the independent SDK}"
    : "${KAKAO_INSTALLER:?Supply the approved KakaoTalk_Setup.exe}"
    [[ -f "$RUNNER_A" && -f "$RUNNER_B" && -f "$KAKAO_INSTALLER" && -f "$NOTICE_EXE" ]]
    inputs=(
        --ro-bind "$(realpath "$RUNNER_A")" /data/a.tar.gz --ro-bind "$(realpath "$RUNNER_B")" /data/b.tar.gz
        --ro-bind "$(realpath "$NOTICE_EXE")" /data/notice.exe --ro-bind "$(realpath "$KAKAO_INSTALLER")" /data/setup.exe
    )
    if [[ -n ${PREVIOUS_SOURCE:-} ]]; then
        [[ -x "$PREVIOUS_SOURCE/install.sh" && -f "$PREVIOUS_SOURCE/updater/SHA256SUMS" ]]
        inputs+=(--ro-bind "$(realpath "$PREVIOUS_SOURCE/updater")" /previous/updater
                 --ro-bind "$(realpath "$PREVIOUS_SOURCE/install.sh")" /previous/install.sh)
    fi
fi
source updater/masks.sh
lab=$(mktemp -d)
trap 'rm -rf -- "$lab"' EXIT
timeout -k 10s 1800s bwrap --die-with-parent --unshare-pid --unshare-ipc --unshare-net --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc /etc \
    --ro-bind /sys /sys --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --tmpfs /var \
    "${masks[@]}" --ro-bind "$PWD/updater" /src/updater \
    --ro-bind "$PWD/install.sh" /src/install.sh --ro-bind "$PWD/tools" /src/tools \
    "${inputs[@]}" --setenv LAB_SESSION "$session" --setenv KW_CLEANUP_TEST 1 \
    --bind "$lab" /home/lab --chdir /home/lab --setenv HOME /home/lab --setenv PATH /usr/bin \
    --setenv KW_WINE_TRACE "${KW_WINE_TRACE:-0}" --setenv XDG_RUNTIME_DIR /tmp/runtime --setenv LANG C.UTF-8 --setenv USER "$(id -un)" \
    --setenv NO_AT_BRIDGE 1 --setenv LIBGL_ALWAYS_SOFTWARE 1 --setenv XDG_CURRENT_DESKTOP KDE \
    bash -ec 'mkdir -m700 /tmp/runtime; mkdir -m1777 /tmp/.X11-unix
        exec dbus-run-session -- kwin_wayland --virtual --width 1200 --height 900 --xwayland \
        --no-global-shortcuts --no-lockscreen --no-kactivities --exit-with-session "$LAB_SESSION"' \
    >"$lab/kwin.log" 2>&1 || { tail -20 "$lab/kwin.log"; cat "$lab/lifecycle.log"; exit 1; }
cat "$lab/lifecycle.log"
if ! grep -Fxq "$expected" "$lab/lifecycle.log"; then
    tail -10 "$lab/kwin.log"
    for file in "$lab"/.local/state/kakaotalk-runner/updates/*/{session,build}.log; do
        if [[ -f "$file" ]]; then tail -5 "$file"; fi
    done
    exit 1
fi
