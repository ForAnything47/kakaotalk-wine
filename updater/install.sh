#!/bin/bash
set -euo pipefail
umask 077
base=$(cd "$(dirname "$0")" && pwd)
[[ $EUID != 0 ]] || { echo 'sudo 없이 설치하세요.' >&2; exit 1; }
dest="$HOME/.local/share/kakaotalk-wine-update"
link="$HOME/.local/bin/kakaotalk-wine-update"
setup=0
if [[ ${1:-} == --upgrade-tool ]]; then
    shift
    exec /usr/bin/python3 -I "$base/update.py" upgrade-tool "$@"
fi
if [[ ${1:-} == --setup ]]; then
    setup=1; shift
    if [[ ${1:-} == --help || ${1:-} == -h ]]; then exec "$base/update.py" install --help; fi
    for path in "$HOME/.local/bin/kakaotalk-wine" "$HOME/.local/share/wineprefixes/kakaotalk" "$HOME/.local/share/applications/kakaotalk-wine.desktop"; do
        [[ ! -e "$path" && ! -L "$path" ]] || { echo "기존 설치를 보존합니다. $path" >&2; exit 1; }
    done
elif (( $# )); then
    echo '사용법  install.sh [--setup ...]' >&2
    exit 2
fi
(cd "$base"; python3 -I inventory.py; python3 -I patchset.py)
if (( setup )) && [[ -d "$dest" && ! -L "$dest" && -L "$link" && $(readlink "$link") == "$dest/update.py" ]] && cmp -s "$dest/SHA256SUMS" "$base/SHA256SUMS"; then
    (cd "$dest"; python3 -I inventory.py)
else
    for path in "$dest" "$link"; do
        [[ ! -e "$path" && ! -L "$path" ]] || { echo "기존 도구를 보존합니다. $path" >&2; exit 1; }
    done
    mkdir -p "$HOME/.local/bin" "$HOME/.local/share"
    stage=$(mktemp -d "$HOME/.local/share/.kakaotalk-kit-XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT
    # ISO media can have read-only directory modes. Create private, writable parents.
    (cd "$base"; while IFS= read -r line; do
        path=${line:66}
        [[ "$path" =~ ^[a-zA-Z0-9_./-]+$ && "$path" != /* && "/$path/" != */../* ]]
        install -D -m 600 -- "$path" "$stage/$path"
    done < SHA256SUMS; install -m 600 SHA256SUMS "$stage/")
    chmod 700 "$stage/update.py" "$stage/tests/session.sh" "$stage/install.sh"
    (cd "$stage"; python3 -I inventory.py)
    mv -T --no-clobber "$stage" "$dest"
    [[ ! -d "$stage" ]]
    trap - EXIT
    ln -sT "$dest/update.py" "$link"
    echo "관리 도구 설치 완료  $link"
fi
if (( setup )); then exec "$link" install "$@"; fi
