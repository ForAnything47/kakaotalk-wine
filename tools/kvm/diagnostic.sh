#!/bin/bash
# SPDX-License-Identifier: MIT
# Fedora KDE only. Compare virtual KWin rendering and user bus selection.
set -euo pipefail
trap 'echo "KW-FAIL diagnostic=$? line=$LINENO"' ERR
mode=$(cat /data/mode)
[[ $(systemd-detect-virt) == kvm && $(cat /data/target) == fed && $(ls /sys/class/net) == lo ]]
ln -s /data/src /src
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
cd /home/lab
flags=(LIBGL_ALWAYS_SOFTWARE=1)
if [[ $mode == virgl ]]; then flags=(); fi
bus=(dbus-run-session --)
if [[ $mode == userbus ]]; then
    uid=$(id -u lab)
    timeout 35s systemctl start dbus.socket systemd-logind.service
    timeout 25s systemctl start "user@$uid.service"
    bus=(env DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus")
fi
rc=0
runuser -u lab -- env -i LANG=C.UTF-8 HOME=/home/lab USER=lab PATH=/usr/bin:/bin \
    XDG_CURRENT_DESKTOP=KDE XDG_SESSION_TYPE=wayland XDG_RUNTIME_DIR=/tmp/runtime PYTHONPATH=/data/python \
    NO_AT_BRIDGE=1 "${flags[@]}" timeout -k 10s 540s "${bus[@]}" \
    kwin_wayland --virtual --width 1200 --height 900 --xwayland \
    --no-global-shortcuts --no-lockscreen --no-kactivities \
    --exit-with-session /data/session.sh >/tmp/session.log 2>&1 || rc=$?
cat lifecycle.log 2>/dev/null || :
echo "KW-SESSION-WARNINGS kms=$(grep -c DRM_IOCTL_MODE_CREATE_DUMB /tmp/session.log) dconf=$(grep -c dconf-CRITICAL /tmp/session.log) rc=$rc"
grep -E '^(KVM-|Compositing|OpenGL |.*dconf-CRITICAL|KMS:|.*glamor)' /tmp/session.log |awk '!seen[$0]++' |head -22 || :
if [[ $mode == userbus ]]; then
    journalctl -b --no-pager -o cat >/tmp/kw-journal.log
    echo "KW-JOURNAL kms=$(grep -c DRM_IOCTL_MODE_CREATE_DUMB /tmp/kw-journal.log) dconf=$(grep -icE 'dconf-CRITICAL|dconf will not work properly' /tmp/kw-journal.log) atspi_denied=$(grep -ic 'avc:.*denied.*at-spi' /tmp/kw-journal.log) rc=$rc"
fi
dmesg|grep 'avc:.*at-spi'|head -1 || :
if [[ $rc != 0 ]] || ! grep -qx 'PASS lifecycle' lifecycle.log; then tail -20 /tmp/session.log; exit 1; fi
echo KW-PASS
