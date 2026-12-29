#!/bin/bash
# SPDX-License-Identifier: MIT
# Only run inside the network-isolated, RAM-backed VirtualBox guest.
set -euo pipefail
[[ $HOME == /home/lab && $XDG_RUNTIME_DIR == /tmp/runtime && $(systemd-detect-virt) == oracle ]]
[[ $XDG_SESSION_TYPE == wayland && :$XDG_CURRENT_DESKTOP: == *:GNOME:* ]]
export GSETTINGS_BACKEND=memory XDG_SESSION_DESKTOP=gnome
export XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
mkdir -p "$XDG_CONFIG_HOME"
touch "$XDG_CONFIG_HOME/gnome-initial-setup-done"
help=$(timeout 10s gnome-shell --help-all 2>&1)
opts=(--headless --virtual-monitor 1280x1024 --wayland-display kw-gnome)
if grep -qE -- '--wayland[[:space:]]' <<<"$help"; then opts+=(--wayland);fi
if [[ $help == *--x11-display* ]]; then opts+=(--x11-display :94);fi
grep -E -- '--(x11|wayland|virtual-monitor|headless)' <<<"$help" || true
echo "KW-GNOME ${opts[*]}"
gnome-shell "${opts[@]}" >/tmp/shell.log 2>&1 &
shellpid=$!
trap 'kill "$shellpid" 2>/dev/null || true' EXIT
export WAYLAND_DISPLAY=kw-gnome
# Wait for the guest shell's own XWayland listener and its EWMH window manager.
ready=0
shopt -s nullglob
while (( SECONDS < 60 )); do
    kill -0 "$shellpid" 2>/dev/null || { tail -25 /tmp/shell.log; exit 1; }
    sleep .5
    [[ -S $XDG_RUNTIME_DIR/$WAYLAND_DISPLAY ]] || continue
    for auth in "$XDG_RUNTIME_DIR"/.mutter-Xwaylandauth.* "$XDG_RUNTIME_DIR"/mutter-Xwaylandauth.*; do
        [[ -f $auth && -O $auth ]] || continue
        export XAUTHORITY="$auth"
        # The additional X socket is private to Mutter's managed services.
        number=$(sed -nE 's/.*Using (public )?X11 display :([0-9]+).*/\2/p' /tmp/shell.log | head -1)
        for sock in /tmp/.X11-unix/X${number:-0}; do
            [[ -S $sock && -O $sock ]] || continue
            export DISPLAY=:${sock##*/X}
            if timeout 5s python3 -u - >/tmp/xcheck.log 2>&1 <<'PY'
from Xlib import X, display
print('Checking EWMH on guest display')
d = display.Display()
print('Connected to XWayland')
root = d.screen().root
p = root.get_full_property(d.intern_atom('_NET_SUPPORTING_WM_CHECK'),X.AnyPropertyType)
if not p:
    raise SystemExit('No EWMH manager')
w = d.create_resource_object('window',p.value[0])
name = w.get_full_property(d.intern_atom('_NET_WM_NAME'),X.AnyPropertyType).value.decode()
assert name in ('GNOME Shell', 'Mutter'), name
print('KW-GNOME X11 window manager',name,d.screen().width_in_pixels,d.screen().height_in_pixels)
PY
            then tail -1 /tmp/xcheck.log; ready=1;break 3
            else
                echo "XWayland display $DISPLAY check failed ($?)"
                tail -6 /tmp/xcheck.log
            fi
        done
    done
done
if (( !ready ));then
    echo 'No GNOME XWayland display'
    ls -la /tmp/.X11-unix "$XDG_RUNTIME_DIR"
    tail -10 /tmp/xcheck.log || true
    exit 1
fi
for service in org.gnome.Shell org.gnome.Mutter.DisplayConfig; do
    result=$(gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus --method org.freedesktop.DBus.NameHasOwner "$service")
    [[ $result == '(true,)' ]]
done
pgrep -u "$(id -u)" -x Xwayland >/dev/null
echo "PASS GNOME Shell and Mutter on Wayland with XWayland ($XDG_CURRENT_DESKTOP)"
bash /src/tools/lifecycle-session.sh
kill -0 "$shellpid"
