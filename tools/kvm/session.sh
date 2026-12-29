#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
[[ $(systemd-detect-virt) == kvm && -e /data/mode && $HOME == /home/lab && $(ls /sys/class/net) == lo ]]
echo "KVM-SESSION desktop=$XDG_CURRENT_DESKTOP type=$XDG_SESSION_TYPE runtime=$XDG_RUNTIME_DIR display=${DISPLAY:-none} sw=${LIBGL_ALWAYS_SOFTWARE-unset}"

wait_for_desktop_service() {
    local service=$1 path=$2 start=$SECONDS attempts=0 err
    while (( SECONDS - start < 60 )); do
        attempts=$((attempts+1))
        if err=$(busctl --user --timeout=2 --auto-start=no call "$service" "$path" org.freedesktop.DBus.Peer Ping 2>&1); then
            echo "KVM-PEER ready service=$service attempt=$attempts seconds=$((SECONDS-start))"
            return 0
        fi
        if ((attempts == 1)); then echo "KVM-PEER waiting service=$service reason=$err"; fi
        sleep .5
    done
    echo "KVM-PEER timeout service=$service attempts=$attempts reason=$err"
    return 1
}

if [[ $(cat /data/mode) != live ]]; then
    busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation | sed 's/\\n/\n/g'|grep -Ei '^(Compositing |OpenGL renderer|OpenGL vendor)' || :
    if [[ $(cat /data/mode) == userbus ]]; then
        busctl --user --timeout=5 call org.a11y.Bus /org/a11y/bus org.a11y.Bus GetAddress | grep -q '^s "unix:'
        echo KVM-ATSPI-OK
    fi
    exec /src/tools/lifecycle-session.sh
fi
if [[ $(cat /data/target) =~ ^(kub|fed)$ ]]; then
    wait_for_desktop_service org.kde.KWin /KWin
    busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation | sed 's/\\n/\n/g'|grep -Ei '^(Compositing |OpenGL renderer|OpenGL vendor)'|sed 's/^OpenGL/KWin/' || :
else
    wait_for_desktop_service org.gnome.Shell /org/gnome/Shell
    wait_for_desktop_service org.gnome.Mutter.DisplayConfig /org/gnome/Mutter/DisplayConfig
    echo KVM-GNOME-SHELL-MUTTER-OK
fi
if busctl --user --timeout=5 call org.a11y.Bus /org/a11y/bus org.a11y.Bus GetAddress |grep -q '^s "unix:'; then echo KVM-ATSPI-OK; else echo KVM-ATSPI-FAILED; fi

# XWayland can start slightly later than the desktop service.
for attempt in {1..8}; do
    if timeout 10s python3 -I /data/renderer.py 2>/tmp/kw-glx-error; then break; fi
    if ((attempt == 8)); then cat /tmp/kw-glx-error; exit 1; fi
    sleep 1
done
exec /src/tools/lifecycle-session.sh
