# SPDX-License-Identifier: MIT
"""Check the kit before installation, including entries omitted from SHA256SUMS."""
from pathlib import Path
import re
import subprocess

REQUIRED = set("""
COPYING.LIB LICENSES/MIT.txt LICENSES/Wine.txt LICENSES/Scope.txt README.md
build.sh full-build.sh install.sh isolate.sh masks.sh smoke.sh installer.py
update.py patchset.py runner.py deps.py launcher.sh.in series touch-device.c
docs/patches.md tests/session.sh tests/check-focus.py tests/check-menu.py tests/check-restore.py
tests/check-series.py tests/direct.c tests/focus.h tests/menu.c tests/metrics.c tests/restore.c
tests/sweep.c tests/touch.c tests/watcher.py
""".split())


def verify(root, *, previous=False):
    if root.resolve() != root or not root.is_dir():
        raise RuntimeError('관리 도구 경로를 확인하세요.')
    entries = set()
    for line in (root/'SHA256SUMS').read_text().splitlines():
        name = line[66:]
        if (not re.fullmatch(r'[a-f0-9]{64}  [a-zA-Z0-9_./-]+', line)
                or name in entries or Path(name).is_absolute() or '..' in Path(name).parts
                or str(Path(name)) != name or name == 'SHA256SUMS'):
            raise RuntimeError('관리 도구 목록 오류')
        entries.add(name)
    required = REQUIRED if previous else REQUIRED | {
        'inventory.py', 'upgrade.py', 'transition.py', 'cleanup.py',
        'tests/check-visual.py', 'tests/visual.c', 'tests/check-files.py', 'tests/files.c', 'tests/paste.h'
    }
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*')
              if p.is_symlink() or not p.is_dir()}
    if (not required <= entries or actual != entries | {'SHA256SUMS'}
            or any(not (root/f).is_file() or (root/f).resolve() != root/f for f in actual)):
        raise RuntimeError('관리 도구 파일 누락 또는 미등록 파일 발견')
    subprocess.run(['sha256sum','--check','--strict','--quiet','SHA256SUMS'], cwd=root, check=True)


if __name__ == '__main__':
    try:
        verify(Path(__file__).resolve().parent)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
