# SPDX-License-Identifier: MIT
"""Compare Git-visible paths with the corresponding source and repository metadata."""
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import release

METADATA = {'AGENTS.md', '.gitignore', '.gitattributes', '.github/workflows/check.yml',
            '.github/ISSUE_TEMPLATE/bug.yml', '.github/ISSUE_TEMPLATE/feature.yml',
            '.github/ISSUE_TEMPLATE/config.yml', '.github/PULL_REQUEST_TEMPLATE.md'}


def main():
    root = release.ROOT
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root)
    if Path(os.fsdecode(git('rev-parse', '--show-toplevel')).rstrip('\n')) != root:
        sys.exit('프로젝트 Git 저장소에서 실행하세요.')
    paths = git('ls-files', '-z', '--cached', '--others', '--exclude-standard')
    found = {os.fsdecode(name) for name in paths.split(b'\0') if name}
    expected = set(release.project_files()) | METADATA
    invalid = {name for name in expected if not (root/name).is_file() or
               (root/name).resolve() != root/name}
    if found != expected or invalid:
        for label, diff in [('미등록', found-expected), ('누락 또는 경로 변경', expected-found | invalid)]:
            for name in sorted(diff):
                print(label, repr(name), file=sys.stderr)
        sys.exit('공개할 파일 목록을 확인하세요.')
    print(f'PASS public file inventory ({len(expected)})')


if __name__ == '__main__':
    main()
