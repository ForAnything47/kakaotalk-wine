# SPDX-License-Identifier: MIT
"""Assemble and check versioned local artifacts. No publication or key generation."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/'tools'))
sys.path.insert(0, str(ROOT/'updater'))
import kit
import runner
import update as core

OUT = ROOT/'dist/releases'
KIT = kit.NAME + '.tar.gz'
MANIFEST = 'manifest.json'
SUMS = 'SHA256SUMS'
LOCK = ROOT/'tools/baseline/jammy.lock'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def clean_commit():
    def git(*args):
        return sp.check_output(['git', *args], cwd=ROOT, text=True, stderr=sp.DEVNULL).strip()
    check(Path(git('rev-parse','--show-toplevel')) == ROOT, '저장소 루트를 확인하세요.')
    check(not git('status','--porcelain','--untracked-files=all'), '깨끗한 커밋에서 실행하세요.')
    return git('rev-parse','HEAD')


def build_names(revision):
    check(re.fullmatch(r'[A-Za-z0-9_-]{1,48}', revision), '러너 리비전을 확인하세요.')
    stem = f'kakaotalk-wine-{core.VERSION}-{revision}'
    return stem + '.tar.gz', stem + '-source.tar.gz'


def release_names(version):
    check(re.fullmatch(r'v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-rc\.[1-9][0-9]*)?',version),
          'VERSION=v1.0.0-rc.1 또는 v1.0.0 형식을 사용하세요.')
    stem = f'kakaotalk-wine-{version[1:]}'
    return stem + '-x86_64.tar.gz', stem + '-source.tar.gz'


def metadata(commit, revision):
    return dict(commit=commit, revision=revision, wine=core.VERSION, source=core.PIN[core.VERSION],
                patches=runner.patch_digest(core), baseline=core.sha(LOCK), unix_opt=2)


def hashes(directory, files):
    return {name:core.sha(directory/name) for name in files}


def write_build_record(directory, commit, revision):
    core.record(directory/'build-record.json', dict(**metadata(commit, revision),
                files=hashes(directory, build_names(revision))))


def project_files():
    paths = """LICENSE NOTICE.md install.sh Makefile CONTRIBUTING.md README.md CHANGELOG.md SECURITY.md
        docs/troubleshooting.md docs/releasing.md docs/architecture.md docs/verification.md docs/faq.md
        tools/vm-inputs.sh tools/check-kvm.py tools/kvm/run.sh tools/kvm/guest.sh
        tools/kvm/diagnostic.sh tools/kvm/session.sh tools/kvm/check.py tools/kvm/renderer.py
        tools/virtualbox/run.sh tools/virtualbox/guest.sh tools/virtualbox/gnome.sh
        tools/virtualbox/headless.sh tools/virtualbox/login1.py
        tools/baseline/prepare.py tools/baseline/extract.sh tools/baseline/jammy.lock
        tools/release.py tools/check-public.py tools/check-release.py tools/check-recovery.py tools/check-cleanup.py tools/check-install.py
        tools/check-login1.py tools/check-upgrade.py tools/check-portable.py tools/check-startup.py
        tools/compile-notice.sh tools/kit.py tools/lifecycle-session.sh tools/lifecycle.sh tools/notice.sh
        tools/setup-dialog.c tools/startup.py tools/verify.py tools/window.py tools/check-docs.py""".split()
    return paths + ['updater/'+file for file in kit.inventory()+['SHA256SUMS']]


def check_runner(path, revision):
    files = {}
    meta = manifest = None
    with tarfile.open(path, 'r|gz') as archive:
        for entry in archive:
            name = entry.name
            check(entry.isfile() and name not in files and name.startswith(
                  ('bin/', 'lib/wine/', 'share/wine/', 'licenses/','runtime.sha256','release.json')),
                  '러너 파일 목록 오류')
            with archive.extractfile(entry) as stream:
                if name == 'runtime.sha256':
                    check(manifest is None, '중복된 파일 목록')
                    manifest = stream.read()
                elif name == 'release.json':
                    data = stream.read()
                    meta = json.loads(data)
                    files[name] = hashlib.sha256(data).hexdigest()
                else:
                    files[name] = hashlib.file_digest(stream,'sha256').hexdigest()
    required = set(core.PATHS) | {'lib/wine/'+m for m in core.MODULES}
    required.update(('bin/kakao-touch-device','licenses/wine/COPYING.LIB','licenses/wine/LICENSE',
                     'licenses/wine/AUTHORS','licenses/MIT.txt','share/wine/wine.inf'))
    notices = files.get('licenses/wine/NOTICES.md')
    check(notices and notices != hashlib.sha256(b'').hexdigest(), '러너에 Wine 제삼자 고지가 없거나 비어 있습니다.')
    check(required <= files.keys() and manifest == sums(files).encode(), '러너 내부 체크섬 또는 필수 파일 오류')
    check(meta and meta['revision'] == revision and meta['wine'] == core.VERSION
          and meta['source'] == core.PIN[core.VERSION] and meta['patches'] == runner.patch_digest(core)
          and meta['architecture'] == 'x86_64' and meta['format'] == 1
          and tuple(map(int,meta['glibc'].split('.'))) <= (2,35), '러너 빌드 정보 불일치')
    return notices


def check_archives(directory, revision, version):
    binary, source = release_names(version)
    notices = check_runner(directory/binary,revision)
    required = {'wine/VERSION', 'wine/COPYING.LIB', 'wine/LICENSE', 'wine/AUTHORS', 'wine/NOTICES.md', 'build-flags.txt'}
    expected = set(project_files())
    with tarfile.open(directory/source, 'r|gz') as archive:
        for entry in archive:
            name = entry.name
            if name in required and entry.isfile():
                if name == 'wine/VERSION':
                    check(archive.extractfile(entry).read().strip() == f'Wine version {core.VERSION}'.encode(),
                          'Wine 소스 버전 불일치')
                elif name == 'wine/NOTICES.md':
                    check(hashlib.file_digest(archive.extractfile(entry), 'sha256').hexdigest() == notices,
                          '러너와 대응 소스의 Wine 제삼자 고지가 다릅니다.')
                required.remove(name)
            elif name in expected and entry.isfile():
                check(archive.extractfile(entry).read() == (ROOT/name).read_bytes(), '대응 소스 불일치 '+name)
                expected.remove(name)
            else:
                check(name == 'wine' or name.startswith('wine/'), '대응 소스 미등록 항목 '+name)
    check(not (required or expected), '필수 대응 소스 누락')
    with tarfile.open(directory/KIT, 'r:gz') as archive:
        expected = {kit.NAME+'/'+name for name in kit.inventory()+['SHA256SUMS']}
        for member in archive:
            check(member.isfile() and member.name in expected, '관리 도구 미등록 항목')
            expected.remove(member.name)
            rel = member.name.split('/',1)[1]
            mode = 0o755 if rel in kit.EXECUTABLES else 0o644
            check(member.mode == mode and archive.extractfile(member).read() == (ROOT/'updater'/rel).read_bytes(),
                  '관리 도구 내용 또는 권한 불일치 '+rel)
        check(not expected, '관리 도구 누락')


def sums(data):
    return ''.join(f'{digest}  {name}\n' for name,digest in sorted(data.items()))


def verify(directory, version, commit, public_key=None):
    check(directory.is_dir() and not directory.is_symlink(), '후보 경로 오류')
    manifest = json.loads((directory/MANIFEST).read_text())
    rev = manifest['revision']
    build_names(rev)  # Validate the internal revision independently of the public names.
    files = (*release_names(version), KIT)
    allowed = set(files) | {MANIFEST, SUMS}
    if public_key:
        allowed.add(SUMS+'.sig')
    check({p.name for p in directory.iterdir()} == allowed and
          all(p.is_file() and not p.is_symlink() for p in directory.iterdir()),
          '미등록 파일, 누락 또는 서명 옵션 오류')
    if public_key:
        sp.run(['openssl','dgst','-sha256','-verify',public_key,'-signature',
                directory/(SUMS+'.sig'),directory/SUMS], check=True)
    data = hashes(directory, files)
    check(manifest == dict(**metadata(commit,rev),version=version,files=data), '커밋, 버전 또는 파일 해시 불일치')
    data[MANIFEST] = core.sha(directory/MANIFEST)
    check((directory/SUMS).read_bytes() == sums(data).encode(), '체크섬 목록 불일치')
    check_archives(directory,rev,version)


def create(version, revision, commit):
    inputs = build_names(revision)
    assets = release_names(version)
    build = OUT.parent/inputs[0].removesuffix('.tar.gz')
    destination = OUT/version
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT.parent/'.release.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        check(not destination.exists() and not destination.is_symlink(), '이미 존재하는 버전입니다.')
        record = json.loads((build/'build-record.json').read_text())
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            stage = Path(tmp)/'bundle'
            stage.mkdir()
            for name, asset in zip(inputs, assets, strict=True):
                shutil.copyfile(build/name, stage/asset)
            data = hashes(stage, assets)
            original = {name:data[asset] for name, asset in zip(inputs, assets, strict=True)}
            check(record == dict(**metadata(commit,revision),files=original), '빌드 기록과 커밋 또는 산출물이 다릅니다.')
            kit.package(kit.check(False), stage)
            (stage/(KIT+'.sha256')).unlink()
            data[KIT] = core.sha(stage/KIT)
            core.record(stage/MANIFEST, dict(**metadata(commit, revision),version=version,files=data))
            data[MANIFEST] = core.sha(stage/MANIFEST)
            (stage/SUMS).write_text(sums(data))
            verify(stage, version, commit)
            check(clean_commit() == commit, '작업 중 커밋이 변경됐습니다.')
            stage.rename(destination)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['release','verify-release'])
    args = parser.parse_args()
    version = os.getenv('VERSION','')
    release_names(version)
    check(OUT.resolve()==OUT, '결과물 경로 오류')
    commit = clean_commit()
    if args.action == 'release':
        create(version, os.getenv('REVISION',''), commit)
    else:
        verify(OUT/version,version,commit,os.getenv('PUBLIC_KEY'))
    print('PASS',args.action,version,commit, '서명 확인' if args.action=='verify-release' and
          os.getenv('PUBLIC_KEY') else '서명 미확인')


if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, sp.SubprocessError, tarfile.TarError) as exc:
        raise SystemExit(f'배포 검사 중단 — {exc}')
