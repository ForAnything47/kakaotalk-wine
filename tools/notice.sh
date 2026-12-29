#!/bin/bash
set -euo pipefail
[[ "$HOME" == /home/lab && "$XDG_RUNTIME_DIR" == /tmp/runtime && -f /data/setup.exe ]]
# Wait for the NSIS installer to start in the fresh prefix, never start a server during wineboot.
for i in {1..1200}; do
    for file in "$HOME"/.local/share/wineprefixes/.kakao-setup-*/prefix/drive_c/users/*/AppData/Local/Temp/ns*.tmp/UserInfo.dll; do
        if [[ -f "$file" ]]; then
            export WINEPREFIX="${file%/drive_c/*}" WINEDEBUG=-all
            runners=()
            for candidate in "$HOME"/.local/opt/kakaotalk-wine-*/bin; do
                for previous in "$@"; do
                    if [[ "$previous" == "$candidate" ]]; then continue 2; fi
                done
                runners+=("$candidate")
            done
            [[ ${#runners[@]} == 1 ]]
            export WINELOADER="${runners[0]}/wine" WINESERVER="${runners[0]}/wineserver"
            timeout 58s "$WINELOADER" /data/notice.exe
            echo "PASS per-user notice"
            exit 0
        fi
    done
    sleep .5
done
exit 1
