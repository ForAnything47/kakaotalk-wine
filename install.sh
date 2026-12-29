#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
case "${1:-}" in
    --upgrade-tool) exec bash "$(dirname "$0")/updater/install.sh" "$@" ;;
    --check-deps|--check-build-deps|--install-deps)
        exec /usr/bin/python3 -I "$(dirname "$0")/updater/deps.py" "$@" ;;
    -h|--help)
        echo '새 관리 도구로 전환  ./install.sh --upgrade-tool --runner FILE --runner-sha256 HASH'
        echo '실행 환경 검사  ./install.sh --check-deps [--download] [--signature]'
        echo '개발 환경 검사  ./install.sh --check-build-deps'
        echo 'Arch 계열의 실행 패키지 설치  ./install.sh --install-deps' ;;
esac
exec bash "$(dirname "$0")/updater/install.sh" --setup "$@"
