"""Offline manifest checks. Do not modify the installed patch kit."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

base = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    copy = Path(tmp)
    shutil.copytree(base / 'patches', copy / 'patches')
    shutil.copyfile(base / 'patchset.py', copy / 'patchset.py')
    lines = (base / 'series').read_text().splitlines()
    entries = [line for line in lines if line.partition('#')[0].strip()]

    def check(series, error=None):
        (copy / 'series').write_text('\n'.join(series) + '\n')
        result = subprocess.run([sys.executable, '-I', copy / 'patchset.py'],
                                capture_output=True, text=True)
        if (result.returncode == 0) != (error is None) or (error and error not in result.stderr):
            raise RuntimeError((error, result.stdout, result.stderr))

    check(lines)
    check(entries + entries[:1], '중복')
    check(entries[:-1], '미등록')
    check(['../outside.patch'], '경로 오류')
    check(['00-none/missing.patch'], '파일 확인 실패')
    dependent = next(line for line in entries if len(line.split()) > 1)
    check([dependent] + [line for line in entries if line != dependent], '선행 패치')
    print('PASS series inventory, duplicate, omission, path, missing file, dependencies')
