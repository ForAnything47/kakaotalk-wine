#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
# The ISO boot stub owns the serial console. Refuse to run on the host.
[[ $(systemd-detect-virt) == kvm && $(ls /sys/class/net) == lo && ! -e /home/lab && ! -e /src ]]
[[ $(findmnt -n -o FSTYPE /data) == iso9660 ]]
trap 'echo "KW-FAIL code=$? line=$LINENO"' ERR
mode=$(cat /data/mode)
target=$(cat /data/target)
echo "KVM-BOOT mode=$mode target=$target virt=$(systemd-detect-virt) kernel=$(uname -r) net=$(ls /sys/class/net)"
cd /data
sha256sum -c SHA256SUMS
source /etc/os-release
echo "KW-OS $PRETTY_NAME"
getconf GNU_LIBC_VERSION
case $target in
    fed) [[ $ID == fedora ]]; echo "SELinux $(getenforce)"; rpm -q kwin mesa-dri-drivers dconf ;;
    fws) [[ $ID == fedora ]]; echo "SELinux $(getenforce)"; rpm -q gnome-shell mutter mesa-dri-drivers ;;
    kub|ubu) [[ $ID == ubuntu ]]; dpkg-query -W kwin-wayland kwin-x11 gnome-shell libgl1-mesa-dri || : ;;
    *) exit 1;;
esac
if [[ $mode != live ]]; then
    [[ $target == fed && $mode =~ ^(baseline|virgl|userbus)$ ]]
    exec bash /data/diagnostic.sh
fi

proc=gnome-shell
if [[ $target == kub || $target == fed ]]; then proc=plasmashell; fi
ready=0
if [[ $target == kub ]]; then
    # Choose the stock live Plasma session instead of stopping at the installer chooser.
    ls -1 /usr/share/{x,wayland-}sessions/ || :
    grep -E '^(Session|User)=' /etc/sddm.conf /etc/sddm.conf.d/*.conf || :
    [[ -e /usr/share/xsessions/plasma.desktop && -n $(getent passwd kubuntu) ]]
    mkdir -p /etc/sddm.conf.d
    for file in /etc/sddm.conf /etc/sddm.conf.d/*.conf; do
        [[ -f $file ]] || continue
        sed -i '/^\[Autologin\]/,/^\[/{s/^Session=.*/Session=plasma.desktop/;}' "$file"
    done
    printf '\n[Autologin]\nUser=kubuntu\nSession=plasma.desktop\n' > /etc/sddm.conf.d/zz-kvm-live.conf
    echo KVM-CASPER session=plasma.desktop
fi

echo KVM-START-GRAPHICAL
systemctl --no-block start graphical.target
for i in {1..110}; do
    uid=$(ps -o uid= -C "$proc" |awk '$1>=900 && $1<60000 {print $1;exit}' || :)
    if [[ -n $uid && -S /run/user/$uid/bus ]]; then
        user=$(id -nu "$uid")
        bus=(runuser -u "$user" -- env XDG_RUNTIME_DIR="/run/user/$uid" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus")
        vars=$("${bus[@]}" systemctl --user show-environment |grep -E '^(XDG_SESSION_TYPE|XDG_CURRENT_DESKTOP|DISPLAY|WAYLAND_DISPLAY)=' || :)
        if grep -q '^DISPLAY=.' <<<"$vars" && grep -q '^XDG_CURRENT_DESKTOP=.' <<<"$vars"; then ready=1; break; fi
    fi
    if (( i%20 == 0 )); then
        echo KVM-WAIT "$i"
        systemctl is-active graphical.target display-manager.service || :
        loginctl list-sessions --no-legend || :
        ps -eo uid,comm |grep -E 'plasma|gnome-shell|Xorg|Xwayland|gdm|sddm|kubuntu|kwin|ubiquity|installer|calamares' || :
        echo "${vars:-empty}"
    fi
    sleep 1
done
loginctl list-sessions --no-legend || :
if (( !ready )); then
    systemctl --failed --no-pager || :
    journalctl -b --no-pager -n 14 -u display-manager.service || :
    exit 4
fi
echo "KVM-LIVE account=$user uid=$uid"
echo "$vars"
busctl --system --timeout=5 call org.freedesktop.login1 /org/freedesktop/login1 org.freedesktop.DBus.Peer Ping
echo KVM-BUS ready

mkdir /home/lab
mount -t tmpfs -o "size=7G,mode=0700,uid=$uid,gid=$(id -g "$uid")" tmpfs /home/lab
mkdir -p /home/lab/.local/share/fonts
cp /data/fonts/* /home/lab/.local/share/fonts/
chown -R "$uid:$(id -g "$uid")" /home/lab
if ! locale -a | grep -ix ko_KR.utf8; then localedef -i ko_KR -f UTF-8 ko_KR.UTF-8; fi

# Adapt only the disposable guest tests' fixed runtime-path checks.
mkdir /src
ln -s /data/src/{install.sh,updater} /src/
cp -r /data/src/tools /src/
sed -i "s|/tmp/runtime|/run/user/$uid|g" /src/tools/{window.py,startup.py,lifecycle-session.sh,notice.sh}
rc=0
timeout -k 10s 520s "${bus[@]}" systemd-run --user --wait --pipe --collect \
    --unit=kw-validation --setenv=HOME=/home/lab --setenv=PYTHONPATH=/data/python \
    --setenv=LANG=C.UTF-8 --working-directory=/home/lab /data/session.sh >/tmp/out 2>&1 || rc=$?
cat /home/lab/lifecycle.log 2>/dev/null || :
head -40 /tmp/out
if [[ $rc != 0 ]]; then journalctl -b -n 10 --no-pager -u user@$uid.service | cut -c1-190 || :; fi

# Keep the journal in the guest. Emit counts and a bounded warning sample.
journalctl -b --no-pager -o cat >/tmp/kw-journal.log
livehome=$(getent passwd "$uid" |cut -d: -f6)
for f in "$livehome"/.local/share/{sddm,plasmalogin}/wayland-session.log; do
    if [[ -f $f ]]; then
        echo "KVM-LOGINLOG kms=$(grep -c DRM_IOCTL_MODE_CREATE_DUMB "$f") dconf=$(grep -c dconf-CRITICAL "$f")"
    fi
done
for pid in $(pgrep -x "kwin_wayland|kwin_x11|gnome-shell" || :); do
    echo "KVM-COMPOSITOR stderr=$(readlink /proc/$pid/fd/2 || :)"
done
echo "KW-JOURNAL kms=$(grep -c DRM_IOCTL_MODE_CREATE_DUMB /tmp/kw-journal.log)" \
    "dconf=$(grep -icE 'dconf-CRITICAL|dconf will not work properly' /tmp/kw-journal.log)" \
    "atspi_denied=$(grep -ic 'avc:.*denied.*at-spi' /tmp/kw-journal.log) rc=$rc"
echo "KW-SESSION-WARNINGS kms=$(grep -c DRM_IOCTL_MODE_CREATE_DUMB /tmp/out) dconf=$(grep -c dconf-CRITICAL /tmp/out)"
grep -Ei 'DRM_IOCTL_MODE_CREATE_DUMB|dconf-CRITICAL|dconf will not work properly' /tmp/kw-journal.log |head -4 || :
ls -ldZ /run/user/"$uid"/dconf* || :
[[ $rc == 0 ]]
grep -qx 'PASS lifecycle' /home/lab/lifecycle.log
echo KW-PASS
