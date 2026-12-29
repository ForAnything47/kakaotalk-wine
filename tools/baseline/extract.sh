#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
umask 022
for deb in /packages/*.deb; do dpkg-deb --fsys-tarfile "$deb" | tar --keep-directory-symlink --no-same-owner -xf - -C /; done
for pair in cc:gcc c++:g++ yacc:bison.yacc clang:clang-15 clang++:clang++-15 lld-link:lld-link-15 ld.lld:ld.lld-15 llvm-ar:llvm-ar-15 llvm-dlltool:llvm-dlltool-15 llvm-windres:llvm-windres-15 llvm-strip:llvm-strip-15; do
    ln -sfn "${pair#*:}" /usr/bin/"${pair%:*}"
done
ldconfig
getconf GNU_LIBC_VERSION
gcc --version|head -1
clang --version|head -1
python3 -V
