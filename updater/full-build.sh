#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
jobs=$1
opt=${2:-2}
[[ $opt == 1 || $opt == 2 ]]
[[ ! -x /usr/bin/wine && ! -e /usr/include/wine/windows && ! -e /usr/lib/wine/x86_64-unix ]]
echo 'PASS no host Wine loader, SDK or libraries'
if [[ ! -d src ]]; then
    mkdir src
    tar -xzf /input.tar.gz --strip-components=1 -C src
    grep -Fx 'Wine version 11.23' src/VERSION
    python3 -I /kit/tests/check-series.py
    if grep -Eq 'SM_DIGITIZER|SM_MAXIMUMTOUCHES' src/dlls/{win32u,user32}/sysparams.c; then
        echo 'Review upstream touch support' >&2
        exit 1
    fi
    python3 -I /kit/patchset.py src
    grep -Fq '.frameId = InterlockedIncrement( &last_frame )' src/dlls/win32u/input.c
    grep -Fq '*pointer_count = 1;' src/dlls/win32u/input.c
    # Record changes in the files distributed with the runner.
    for file in $(awk '/^\+\+\+ b\// {print substr($2,3)}' /kit/patches/*/*.patch | sort -u); do
        case "$file" in
            dlls/winex11.drv/clipboard.c|dlls/user32/clipboard.c|dlls/user32/message.c|dlls/user32/user_private.h)
                echo '/* Modified by KakaoTalk Wine contributors, 2026-12-31. */' ;;
            *.spec|*/Makefile.in) echo '# Modified by KakaoTalk Wine contributors, 2026-12-27.' ;;
            *) echo '/* Modified by KakaoTalk Wine contributors, 2026-12-27. */' ;;
        esac >>"src/$file"
    done
fi
mkdir -p obj
cd obj
if [[ ! -f Makefile ]]; then
    ../src/configure --enable-archs=i386,x86_64 --disable-tests --prefix=/opt/kakaotalk-wine \
        --libdir=/opt/kakaotalk-wine/lib CFLAGS="-O$opt -g0 -march=x86-64 -fstack-protector-strong" \
        CROSSCFLAGS="-O1 -g0 -march=x86-64" LDFLAGS="-Wl,-z,relro,-z,now"
fi
make -j"$jobs" -s
make -j"$jobs" -s install DESTDIR=/build/stage
cd /build
bash /kit/build.sh
