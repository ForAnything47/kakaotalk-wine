#!/bin/bash
set -euo pipefail
[[ "$HOME" == /home/lab && "$XDG_RUNTIME_DIR" == /tmp/runtime && -x /src/install.sh ]]
cd "$HOME"
exec >lifecycle.log 2>&1
trap 'echo "FAILED at line $LINENO"' ERR
export PATH="$HOME/.local/bin:/usr/bin"
app="$HOME/.local/bin/kakaotalk-wine"
entry="$HOME/.local/share/applications/kakaotalk-wine.desktop"
prefix="$HOME/.local/share/wineprefixes/kakaotalk"
state="$HOME/.local/state/kakaotalk-runner/updates"
runner() { sed -n 's|^runtime="$HOME/.local/opt/\([^"]*\)"$|\1|p' "${1:-$app}"; }
launch_test() {
    local runtime="$HOME/.local/opt/$(runner)"
    [[ "$runtime" == */kakaotalk-wine-* && -f "$runtime/runtime.sha256" ]]
    local phase=$1 start pid
    start=$(python3 -c 'import time; print(time.monotonic())')
    if [[ -f /data/wine-trace || ${KW_WINE_TRACE:-0} == 1 ]]; then
        # Trace only a temporary copy. Filter stderr in memory, never save the raw stream.
        grep -q 'WINEDEBUG=-all$' "$app"
        sed 's/WINEDEBUG=-all$/WINEDEBUG=-all,trace+x11drv,trace+wgl/' "$app" >/tmp/trace-launch.sh
        bash /tmp/trace-launch.sh 2> >(python3 /src/tools/startup.py "$phase" "$start" trace) >/dev/null &
        pid=$!
    else
        "$app" >/dev/null 2>&1 &
        pid=$!
    fi
    python3 /src/tools/startup.py "$phase" "$start" "$pid" || return 1
    # Check the loaded Linux driver, independently of the launcher text.
    grep -Fq "$runtime/lib/wine/x86_64-unix/winex11.so" /proc/[0-9]*/maps 2>/dev/null
    echo 'PASS selected winex11.so mapped'
    if [[ :${XDG_CURRENT_DESKTOP:-}: == *:GNOME:* ]]; then
        # Only inspect the isolated Wine child. Never log its environment.
        python3 - "$pid" "$runtime" <<'PY'
import os, sys
from pathlib import Path
child = Path('/proc') / sys.argv[1]
env = dict(pair.split(b'=', 1) for pair in (child/'environ').read_bytes().split(bytes(1)) if b'=' in pair)
assert env[b'XDG_CURRENT_DESKTOP'] == os.fsencode(os.environ['XDG_CURRENT_DESKTOP'])
assert env[b'WINELOADER'] == os.fsencode(sys.argv[2] + '/bin/wine')
assert env[b'WINE_DWRITE_CBDT_PNG'] == env[b'WINE_CLIPBOARD_DIB_PNG'] == b'1'
assert not any(k.startswith((b'WINE_KWIN_', b'WINE_QT_')) for k in env)
print('PASS GNOME profile, common flags on, KWin flags off',Path(sys.argv[2]).name.split('-')[3])
PY
    fi
    if kakaotalk-wine repair >/tmp/busy 2>&1; then return 1; fi
    grep -q '사용 중' /tmp/busy
    # The only Wine server accessible here is the disposable test instance.
    (
        export WINEPREFIX="$prefix" WINELOADER="$runtime/bin/wine" WINESERVER="$runtime/bin/wineserver"
        export PATH="$runtime/bin:/usr/bin" WINEDEBUG=-all WINEDLLOVERRIDES="winemenubuilder.exe=;mscoree=;mshtml="
        # Let the fresh application finish startup and ask for a session end first.
        sleep 2
        timeout 15s "$runtime/bin/wineboot" -e || true
        if ! timeout 8s "$WINESERVER" -w; then
            "$WINESERVER" -k
            "$WINESERVER" -w
        fi
    )
    wait "$pid" || true
    local module
    for module in user32.dll dwrite.dll explorer.exe; do
        cmp "$runtime/lib/wine/x86_64-windows/$module" "$prefix/drive_c/windows/system32/$module"
        cmp "$runtime/lib/wine/i386-windows/$module" "$prefix/drive_c/windows/syswow64/$module"
    done
    echo 'PASS installed 32-bit and 64-bit PE modules match selected runner'
}
[[ ! -e "$prefix" && ! -e "$app" ]]
[[ ! -x /usr/bin/pacman && ! -x /usr/bin/wine && ! -e /usr/include/wine/windows && ! -e /usr/lib/wine/x86_64-unix ]]
echo 'PASS no host Wine, SDK or pacman'
# Disposable signing key for this offline test only.
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /tmp/test.pem 2>/dev/null
openssl pkey -in /tmp/test.pem -pubout -out /tmp/test.pub
openssl dgst -sha256 -sign /tmp/test.pem -out /tmp/b.sig /data/b.tar.gz
sig=(--signature /tmp/b.sig --public-key /tmp/test.pub)
a=$(sha256sum /data/a.tar.gz)
bash /src/tools/notice.sh &
notice=$!
setup=/src/install.sh
if [[ -x /previous/install.sh ]]; then setup=/previous/install.sh; fi
"$setup" --runner /data/a.tar.gz --runner-sha256 "${a%% *}" --installer /data/setup.exe --silent --dpi 144
wait "$notice"
desktop-file-validate "$entry"
kakaotalk-wine doctor
kakaotalk-wine status
cp "$app" original
cp "$entry" desktop
initial=$(runner)
[[ -n "$initial" ]]
grep -Fq '"LogPixels"=dword:00000090' "$prefix/user.reg"
grep -Fq '"Segoe UI Symbol"="DejaVu Sans"' "$prefix/user.reg"
grep -Fq '"DoubleClickWidth"="10"' "$prefix/user.reg"
grep -Fq '"DoubleClickHeight"="10"' "$prefix/user.reg"
if /src/install.sh >/tmp/duplicate 2>&1; then exit 1; fi
cmp original "$app"
mv "$entry" /tmp/removed.desktop
kakaotalk-wine repair
cmp desktop "$entry"
launch_test install
echo 'PASS fresh install, duplicate guard and repair'
echo old >"$prefix/marker"
if kakaotalk-wine update --runner /data/a.tar.gz "${sig[@]}" >/tmp/invalid 2>&1; then exit 1; fi
grep -q 'Verification failure' /tmp/invalid
cmp original "$app"
[[ ! -e "$state/ready" ]]
echo 'PASS invalid signature blocked without switching'
if [[ -x /previous/install.sh ]]; then
    kit="$HOME/.local/share/kakaotalk-wine-update"
    cmp "$kit/SHA256SUMS" /previous/updater/SHA256SUMS
    if /src/install.sh --upgrade-tool --runner /data/a.tar.gz "${sig[@]}" >/tmp/rejected 2>&1; then exit 1; fi
    grep -q 'Verification failure' /tmp/rejected
    cmp original "$app"
    cmp "$kit/SHA256SUMS" /previous/updater/SHA256SUMS
    [[ ! -e "$state/ready" && ! -e "$state/current" ]]
    /src/install.sh --upgrade-tool --runner /data/b.tar.gz "${sig[@]}"
    cmp "$kit/SHA256SUMS" /src/updater/SHA256SUMS
    [[ "$(runner)" != "$initial" ]]
    grep -q 'upgrade-tool)' "$app"
    kakaotalk-wine doctor
    echo 'PASS paired tool and runner activation'
else
    kakaotalk-wine build --runner /data/b.tar.gz "${sig[@]}"
    cmp original "$app"
    kakaotalk-wine recover
    [[ -f "$state/ready" ]]
    kakaotalk-wine status > /tmp/pending-status
    grep -Fq '전환 가능' /tmp/pending-status
    pending="$HOME/.local/opt/$(runner "$state/$(cat "$state/ready")/after")"
    [[ "$pending" == */kakaotalk-wine-* && -d "$pending" ]]
    kakaotalk-wine clean --old
    [[ -d "$pending" && -d "$HOME/.local/opt/$initial" ]]
    kakaotalk-wine cancel
    [[ ! -e "$state/ready" ]]
    cmp original "$app"
    echo 'PASS pending status, recover and cancel'
    kakaotalk-wine build --runner /data/b.tar.gz "${sig[@]}"
    kakaotalk-wine activate
    [[ "$(runner)" != "$initial" && -n "$(runner)" ]]
    first="$HOME/.local/opt/$initial"
    second="$HOME/.local/opt/$(runner)"
    kakaotalk-wine clean --old --dry-run >/tmp/plan
    grep -Fq "$pending" /tmp/plan
    [[ -d "$pending" ]]
    kakaotalk-wine clean --old
    [[ ! -e "$pending" && -d "$first" && -d "$second" ]]
    echo 'PASS preview and old runner removal, pending, active and rollback protection'
    if cmp -s "$first/lib/wine/x86_64-unix/winex11.so" "$second/lib/wine/x86_64-unix/winex11.so"; then
        echo "Expected different driver builds" >&2
        exit 1
    fi
    kakaotalk-wine rollback
    cmp original "$app"
    echo 'PASS rollback before migration'
    kakaotalk-wine update --runner /data/b.tar.gz "${sig[@]}"
    [[ "$(runner)" != "$initial" ]]
fi
snapshot="$state/$(cat "$state/current")/prefix.before"
cmp "$snapshot/marker" "$prefix/marker"
kakaotalk-wine status
launch_test update
echo 'PASS updated runner and prefix migration'
echo new >"$prefix/marker"
echo '; test registry change' >>"$prefix/user.reg"
if kakaotalk-wine rollback >/tmp/blocked 2>&1; then exit 1; fi
grep -Fq 'prefix가 변경' /tmp/blocked
kakaotalk-wine rollback --restore-prefix
cmp "$prefix/marker" "$snapshot/marker"
grep -qx new "$prefix"-before-rollback-*/marker
cmp original "$app"
cmp desktop "$entry"
if [[ -x /previous/install.sh ]]; then
    cmp "$kit/SHA256SUMS" /previous/updater/SHA256SUMS
    [[ ! -e "$state/current" ]]
    echo 'PASS paired tool and runner rollback'
fi
kakaotalk-wine status
launch_test rollback
kakaotalk-wine clean
echo 'PASS rollback, backup retention and relaunch'
kakaotalk-wine uninstall --yes
[[ ! -e "$prefix" && ! -e "$app" && ! -e "$entry" ]]
grep -qx old "$state"/../uninstalled-*/kakaotalk/marker
if [[ -f /data/test-damaged && ! -e /previous/install.sh ]]; then
    # Disposable VM only. Keep both archived prefixes and the moved test EXE.
    [[ $(systemd-detect-virt) =~ ^(kvm|oracle)$ && $(ls /sys/class/net) == lo ]]
    reinstall() {
        bash /src/tools/notice.sh "$HOME"/.local/opt/kakaotalk-wine-*/bin &
        local observer=$!
        /src/install.sh --runner /data/a.tar.gz --runner-sha256 "${a%% *}" --installer /data/setup.exe --silent --dpi 144
        wait "$observer"
        kakaotalk-wine doctor
    }
    reinstall
    echo preserve >"$prefix/test-data"
    mv "$prefix"/drive_c/users/*/AppData/Local/Programs/Kakao/KakaoTalk/bin/KakaoTalkUI.exe /home/lab/test-ui.exe
    if kakaotalk-wine uninstall --yes; then exit 1; fi
    kakaotalk-wine uninstall --archive-damaged --yes
    grep -qx preserve "$state"/../uninstalled-*/kakaotalk/test-data
    [[ ! -e "$prefix" && ! -e "$entry" && ! -e "$app" ]]
    reinstall
    kakaotalk-wine uninstall --yes
    grep -qx preserve "$state"/../uninstalled-*/kakaotalk/test-data
    echo 'PASS damaged archive and fresh reinstall'
fi
if [[ ${KW_CLEANUP_TEST:-0} == 1 && ! -e /previous/install.sh && ! -e /data/test-damaged ]]; then
    kit="$HOME/.local/share/kakaotalk-wine-update"
    command="$HOME/.local/bin/kakaotalk-wine-update"
    mkdir -p "$HOME/.wine" "$HOME/.local/opt/kakaotalk-wine-unmanaged"
    touch "$HOME/.wine/keep" "$HOME/.local/opt/kakaotalk-wine-unmanaged/keep"
    "$command" uninstall --remove-runners --dry-run
    [[ -d "$first" && -d "$second" ]]
    "$command" uninstall --remove-runners --yes
    [[ ! -e "$first" && ! -e "$second" && -d "$kit" ]]
    grep -qx old "$state"/../uninstalled-*/kakaotalk/marker
    grep -qx new "$prefix"-before-rollback-*/marker
    echo 'PASS post-uninstall runner removal and retained data'
    "$command" uninstall --purge --dry-run
    [[ -d "$kit" && -d "$state" ]]
    "$command" uninstall --purge --yes
    [[ ! -e "$kit" && ! -L "$command" && ! -e "$HOME/.local/state/kakaotalk-runner" ]]
    ! compgen -G "$prefix-before-rollback-*" >/dev/null || exit 1
    [[ -f "$HOME/.wine/keep" && -f "$HOME/.local/opt/kakaotalk-wine-unmanaged/keep" ]]
    echo 'PASS purge removed archives, kit, backups and state, preserved unrelated files'
    bash /src/tools/notice.sh &
    notice=$!
    /src/install.sh --runner /data/a.tar.gz --runner-sha256 "${a%% *}" --installer /data/setup.exe --silent --dpi 144
    wait "$notice"
    kakaotalk-wine doctor
    live="$HOME/.local/opt/$(runner)"
    [[ "$live" == */kakaotalk-wine-* && -d "$live" ]]
    kakaotalk-wine uninstall --purge --dry-run >/tmp/direct-plan
    [[ -f "$app" && -f "$entry" && -d "$prefix" && -d "$live" ]]
    kakaotalk-wine uninstall --purge --yes >/tmp/direct-result
    diff <(grep '^삭제 ' /tmp/direct-plan) <(grep '^삭제 ' /tmp/direct-result)
    [[ ! -e "$app" && ! -e "$entry" && ! -e "$prefix" && ! -e "$live" ]]
    [[ ! -e "$kit" && ! -L "$command" && ! -e "$HOME/.local/state/kakaotalk-runner" ]]
    [[ -f "$HOME/.wine/keep" && -f "$HOME/.local/opt/kakaotalk-wine-unmanaged/keep" ]]
    echo 'PASS fresh reinstall, direct purge preview matches removal'
fi
echo 'PASS lifecycle'
