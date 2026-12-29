"""Validate the complete series before changing a fresh Wine source tree."""
from pathlib import Path
import argparse
import re
import subprocess

BASE = Path(__file__).resolve().parent


def load_series(base):
    root = base / 'patches'
    names = set()
    paths = []
    for number, line in enumerate((base / 'series').read_text().splitlines(), 1):
        fields = line.partition('#')[0].split()
        if not fields:
            continue
        relative, *requires = fields
        if not re.fullmatch(r'[0-9]{2}-[a-z0-9-]+/[a-z0-9-]+\.patch', relative):
            raise ValueError(f'series {number}행 경로 오류 {relative}')
        path = root / relative
        if path.stem in names:
            raise ValueError(f'series 중복 {relative}')
        if not path.is_file() or path.resolve() != path or not path.stat().st_size:
            raise ValueError(f'패치 파일 확인 실패 {relative}')
        missing = set(requires) - names
        if missing:
            raise ValueError(f'{relative} 선행 패치 확인 필요 {sorted(missing)}')
        names.add(path.stem)
        paths.append(path)
    extra = sorted(set(root.rglob('*.patch')) - set(paths))
    if not paths or extra:
        raise ValueError(f'series가 비었거나 미등록 패치가 있습니다 {extra}')
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', nargs='?', type=Path, help='생략하면 목록만 확인')
    args = parser.parse_args()
    paths = load_series(BASE)
    print(f'패치 {len(paths)}개, 기능 그룹 {len({p.parent for p in paths})}개', flush=True)
    if args.source is None:
        return
    version = (args.source / 'VERSION').read_text().strip()
    for path in paths:
        label = path.relative_to(BASE / 'patches')
        print(f'패치 적용  {label}', flush=True)
        with path.open('rb') as stream:
            result = subprocess.run(['patch', '--forward', '--batch', '--no-backup-if-mismatch',
                                     '--fuzz=0', '-d', args.source, '-p1'], stdin=stream)
        if result.returncode:
            raise SystemExit(f'호환성 검사 실패  {label} ({version})')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(f'호환성 검사 실패  {error}')
