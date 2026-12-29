#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
exec >/dev/ttyS0 2>&1
trap 'echo "KW-FAIL code=$? line=$LINENO"' ERR
[[ $(systemd-detect-virt) == oracle && -e /dev/sr2 && ! -e /home/lab && ! -e /src && ! -e /data ]]
source /etc/os-release
echo "KW-OS $PRETTY_NAME kernel=$(uname -r) virtualbox=$(cat /sys/class/dmi/id/product_name)"
getconf GNU_LIBC_VERSION
ls /sys/class/net
[[ $(ls /sys/class/net) == lo ]]
mkdir /data
mount -t iso9660 -o ro,exec /dev/sr2 /data
ln -s /data/src /src
cd /data
sha256sum -c SHA256SUMS
if [[ -f /data/gnome.sh ]]; then
    gnome-shell --version
    # systemd.run boots a minimal target, GNOME needs a system bus as well.
    if [[ ! -S /run/dbus/system_bus_socket ]]; then echo 'KW-GNOME starting guest system bus';fi
    start_rc=0
    timeout -k 1s 35s systemctl start dbus.socket systemd-logind.service || start_rc=$?
    python3 -I /data/login1.py "$start_rc"
    echo 'KW-GNOME system bus and logind ready'
    if [[ $ID == fedora ]]; then
        rpm -q mutter gnome-shell xorg-x11-server-Xwayland desktop-file-utils || true
    else
        dpkg-query -W libmutter-14-0 gnome-shell xwayland desktop-file-utils || true
    fi
else
    kwin_wayland --version
fi
useradd -G video,render -M -d /home/lab -s /bin/bash lab
mkdir /home/lab /tmp/runtime
mount -t tmpfs -o size=7G,mode=0700 tmpfs /home/lab
chown lab:lab /home/lab /tmp/runtime
chmod 700 /tmp/runtime
mkdir -p /tmp/.X11-unix
chmod 1777 /tmp/.X11-unix
if ! locale -a | grep -ix 'ko_KR.utf8'; then
    localedef -i ko_KR -f UTF-8 ko_KR.UTF-8
fi
mkdir -p /home/lab/.local/share/fonts
cp /data/fonts/* /home/lab/.local/share/fonts/
chown -R lab:lab /home/lab
if [[ -f /data/gnome.sh ]]; then
    desktop=GNOME
    if [[ $ID == ubuntu ]]; then desktop=ubuntu:GNOME; fi
    session=(bash /data/gnome.sh)
    if [[ $ID == fedora ]]; then
        uid=$(id -u lab)
        timeout 25s systemctl start "user@$uid.service"
        [[ -S /run/user/$uid/bus ]]
    fi
    echo "KW-XWAYLAND $(command -v Xwayland || true)"
else
    desktop=KDE
    opts=(--virtual --width 1200 --height 900 --xwayland --no-global-shortcuts --no-lockscreen)
    help=$(timeout 10s kwin_wayland --help)
    if [[ "$help" == *--no-kactivities* ]]; then opts+=(--no-kactivities);fi
    session=(kwin_wayland "${opts[@]}" --exit-with-session /src/tools/lifecycle-session.sh)
fi
cd /home/lab
rc=0
echo "KW-SESSION $desktop ${session[*]}"
(
    sleep 15
    if [[ ! -s lifecycle.log ]]; then
        echo 'KW-SESSION-WAIT'
        tail -25 /tmp/session.log || true
        if [[ -f /tmp/shell.log ]]; then tail -20 /tmp/shell.log; fi
        ps -u lab -o comm,wchan || true
    fi
) &
tail -n +1 -F lifecycle.log 2>/dev/null &
logger_pid=$!
graphics=()
if [[ $desktop == KDE && $ID == ubuntu ]];then graphics=(KWIN_COMPOSE=Q XWAYLAND_NO_GLAMOR=1);fi
bus=(dbus-run-session --)
if [[ $desktop == GNOME && $ID == fedora ]]; then
    bus=(env DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus")
fi
runuser -u lab -- env -i LANG=C.UTF-8 HOME=/home/lab USER=lab PATH=/usr/bin:/bin \
    XDG_CURRENT_DESKTOP="$desktop" XDG_SESSION_TYPE=wayland XDG_RUNTIME_DIR=/tmp/runtime \
    PYTHONPATH=/data/python NO_AT_BRIDGE=1 LIBGL_ALWAYS_SOFTWARE=1 "${graphics[@]}" \
    timeout -k 10s 540s "${bus[@]}" "${session[@]}" > /tmp/session.log 2>&1 || rc=$?
echo "KW-SESSION-WARNINGS kms=$(grep -c DRM_IOCTL_MODE_CREATE_DUMB /tmp/session.log) dconf=$(grep -c dconf-CRITICAL /tmp/session.log)"
sleep 2
kill "$logger_pid" || true
grep -aE "^(PASS GNOME Shell|KW-GNOME)" /tmp/session.log || true
if ((rc != 0)) || ! grep -qx 'PASS lifecycle' lifecycle.log; then
    echo KW-AFTER-SESSION
    tail -45 /tmp/session.log
    if [[ -f /tmp/shell.log ]]; then tail -40 /tmp/shell.log; fi
    ps -u lab -o comm,wchan || true
    for f in /tmp/{busy,invalid,blocked};do if test -f "$f";then tail -4 "$f";fi;done
    echo "KW-CHECK-FAILED $rc"
    exit 1
fi
echo 'KW-PASS'
