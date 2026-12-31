#!/bin/bash
# SPDX-License-Identifier: MIT
# Called only inside the full-build sandbox, using the newly installed SDK.
set -euo pipefail
base=/kit
gcc -O2 -march=x86-64 -Wall -Wextra "$base/touch-device.c" -o kakao-touch-device -lXi -lX11
gcc -O2 -Wall -Wextra "$base/tests/direct.c" -o direct-test
./direct-test
echo 'PASS direct touch device filter'
for arch in x86_64 i386; do
    clang -target "$arch-w64-windows-gnu" -isystem /build/stage/opt/kakaotalk-wine/include/wine/msvcrt -isystem /build/stage/opt/kakaotalk-wine/include/wine/windows \
        -D__WINESRC__ -fno-stack-protector -O1 -c "$base/tests/sweep.c" -o "sweep-$arch.obj"
    lld-link -safeseh:no -entry:start -subsystem:console -nodefaultlib -out:"sweep-$arch.exe" \
        "sweep-$arch.obj" -libpath:"/build/stage/opt/kakaotalk-wine/lib/wine/$arch-windows" libkernel32.a libmsvcrt.a libdwrite.a
done
clang -target x86_64-w64-windows-gnu -isystem /build/stage/opt/kakaotalk-wine/include/wine/msvcrt -isystem /build/stage/opt/kakaotalk-wine/include/wine/windows \
    -D__WINESRC__ -fno-stack-protector -O1 -c "$base/tests/menu.c" -o menu.obj
lld-link -entry:start -subsystem:console -nodefaultlib -out:menu.exe menu.obj \
    -libpath:/build/stage/opt/kakaotalk-wine/lib/wine/x86_64-windows libkernel32.a libuser32.a libmsvcrt.a
clang -target x86_64-w64-windows-gnu -isystem /build/stage/opt/kakaotalk-wine/include/wine/msvcrt -isystem /build/stage/opt/kakaotalk-wine/include/wine/windows \
    -D__WINESRC__ -fno-stack-protector -O1 -c "$base/tests/restore.c" -o restore.obj
lld-link -entry:start -subsystem:console -nodefaultlib -out:KakaoTalkUI.exe restore.obj \
    -libpath:/build/stage/opt/kakaotalk-wine/lib/wine/x86_64-windows libkernel32.a libuser32.a libmsvcrt.a libshell32.a
for arch in x86_64 i386; do
    clang -target "$arch-w64-windows-gnu" -isystem /build/stage/opt/kakaotalk-wine/include/wine/msvcrt -isystem /build/stage/opt/kakaotalk-wine/include/wine/windows \
        -D__WINESRC__ -fno-stack-protector -O1 -c "$base/tests/touch.c" -o "touch-$arch.obj"
    lld-link -safeseh:no -entry:start -subsystem:console -nodefaultlib -out:"touch-$arch.exe" \
        "touch-$arch.obj" -libpath:"/build/stage/opt/kakaotalk-wine/lib/wine/$arch-windows" libkernel32.a libmsvcrt.a libuser32.a libwin32u.a
done
for arch in x86_64 i386; do
    clang -target "$arch-w64-windows-gnu" -isystem /build/stage/opt/kakaotalk-wine/include/wine/msvcrt -isystem /build/stage/opt/kakaotalk-wine/include/wine/windows \
        -D__WINESRC__ -fno-stack-protector -O1 -c "$base/tests/metrics.c" -o "metrics-$arch.obj"
    lld-link -safeseh:no -entry:start -subsystem:console -nodefaultlib -out:"metrics-$arch.exe" \
        "metrics-$arch.obj" -libpath:"/build/stage/opt/kakaotalk-wine/lib/wine/$arch-windows" libkernel32.a libmsvcrt.a libuser32.a libwin32u.a
done
clang -target x86_64-w64-windows-gnu -isystem /build/stage/opt/kakaotalk-wine/include/wine/msvcrt -isystem /build/stage/opt/kakaotalk-wine/include/wine/windows \
    -D__WINESRC__ -fno-stack-protector -O1 -c "$base/tests/visual.c" -o visual.obj
lld-link -entry:start -subsystem:console -nodefaultlib -out:visual.exe visual.obj \
    -libpath:/build/stage/opt/kakaotalk-wine/lib/wine/x86_64-windows libkernel32.a libuser32.a libmsvcrt.a libgdi32.a libopengl32.a
clang -target x86_64-w64-windows-gnu -isystem /build/stage/opt/kakaotalk-wine/include/wine/msvcrt -isystem /build/stage/opt/kakaotalk-wine/include/wine/windows \
    -D__WINESRC__ -fno-stack-protector -O1 -c "$base/tests/files.c" -o files.obj
lld-link -entry:start -subsystem:console -nodefaultlib -out:files.exe files.obj \
    -libpath:/build/stage/opt/kakaotalk-wine/lib/wine/x86_64-windows libkernel32.a libuser32.a libmsvcrt.a libole32.a libshell32.a
