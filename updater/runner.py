# SPDX-License-Identifier: MIT
"""Create and import a complete WoW64 runner without the host Wine package."""
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess as sp
import tarfile
import tempfile
import time


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def glibc_floor(files):
    # ELF version requirements only. This does not cover dynamically opened modules.
    versions = set()
    for path in files:
        text = sp.check_output(['readelf', '--version-info', path], text=True,
                               env=dict(os.environ, LC_ALL='C'))
        versions.update(tuple(map(int, v.split('.'))) for v in re.findall(r'Name: GLIBC_([0-9.]+)', text))
    return '.'.join(map(str, max(versions)))


def package(core, root, work, revision):
    """Select runtime files from DESTDIR. Do not distribute build-time tools."""
    stage = work/'stage/opt/kakaotalk-wine'
    for name in ('bin/wine', 'bin/wineserver', 'lib/wine', 'share/wine'):
        src, out = stage/name, root/name
        out.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, out, symlinks=True, ignore=shutil.ignore_patterns('*.a'))
        else:
            shutil.copy(src, out)
    shutil.copy(work/'kakao-touch-device', root/'bin')
    for name in ('COPYING.LIB', 'LICENSE', 'AUTHORS', 'NOTICES.md'):
        dest = root/'licenses/wine'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work/'src'/name, dest)
    shutil.copyfile(core.BASE/'LICENSES/MIT.txt', root/'licenses/MIT.txt')
    elf = [root/'bin'/n for n in ('wine','wineserver','kakao-touch-device')]
    elf.extend((root/'lib/wine/x86_64-unix').glob('*.so'))
    elf.append(root/'lib/wine/x86_64-unix/wine')
    core.record(root/'release.json', dict(format=1, glibc=glibc_floor(elf), architecture='x86_64', revision=revision,
                wine=core.VERSION, source=core.PIN[core.VERSION], patches=patch_digest(core)))
    for file in root.rglob('*'):
        require(not file.is_symlink() and (file.is_dir() or file.is_file()), f'Unexpected file {file}')
    files = sorted(p for p in root.rglob('*') if p.is_file())
    core.write(root/core.MANIFEST, ''.join(f'{core.sha(p)}  {p.relative_to(root)}\n' for p in files))
    for name in core.ALIASES:
        (root/'bin'/name).symlink_to('wine')


def patch_digest(core):
    import hashlib
    h = hashlib.sha256()
    for p in [core.BASE/'series', *sorted((core.BASE/'patches').rglob('*.patch'))]:
        h.update(str(p.relative_to(core.BASE)).encode()+b'\0'+p.read_bytes()+b'\0')
    return h.hexdigest()


def verify_archive(core, args, file):
    digest = core.sha(file)
    require(args.runner_sha256 or (args.signature and args.public_key),
            '신뢰할 수 있는 --runner-sha256 또는 --signature와 --public-key가 필요합니다.')
    if args.runner_sha256:
        require(digest == args.runner_sha256.lower(), '러너 SHA-256 불일치')
    if args.signature or args.public_key:
        require(args.signature and args.public_key, '공개키와 서명을 모두 지정하세요.')
        require(shutil.which('openssl'), '러너 서명 검증에는 OpenSSL이 필요합니다.')
        sp.run(['openssl', 'dgst', '-sha256', '-verify', args.public_key.resolve(),
                '-signature', args.signature.resolve(), file], check=True)
    return digest


def unpack(file, root):
    # The format contains regular files only. Wine aliases are rebuilt locally.
    seen = set()
    total = 0
    with tarfile.open(file, 'r:gz') as archive:
        for entry in archive:
            path = Path(entry.name)
            total += entry.size
            require(entry.isfile() and not entry.issparse() and not path.is_absolute()
                    and '..' not in path.parts and str(path) == entry.name and path not in seen
                    and path.parts and path.parts[0] in ('bin','lib','share','licenses','runtime.sha256','release.json')
                    and '\n' not in entry.name and '\\' not in entry.name and len(seen) < 20000
                    and 0 <= entry.size <= 512*1024**2 and total <= 4*1024**3,
                    '지원하지 않는 러너 압축 항목')
            seen.add(path)
            dest = root/path
            dest.parent.mkdir(exist_ok=True, parents=True)
            with archive.extractfile(entry) as src, dest.open('xb') as out:
                shutil.copyfileobj(src, out)
            dest.chmod(0o700 if entry.mode & 0o111 else 0o600)


def validate(core, root):
    meta = json.loads((root/'release.json').read_text())
    require(meta.get('format') == 1 and meta.get('architecture') == 'x86_64'
            and meta.get('wine') == core.VERSION and meta.get('source') == core.PIN[core.VERSION]
            and meta.get('patches') == patch_digest(core)
            and re.fullmatch(r'[A-Za-z0-9_-]{1,48}', meta.get('revision','')),
            '러너와 관리 도구의 Wine 버전, 패치 또는 형식을 확인하세요.')
    libc, _, current = os.confstr('CS_GNU_LIBC_VERSION').partition(' ')
    minimum = meta['glibc']
    require(libc == 'glibc' and tuple(map(int, current.split('.'))) >= tuple(map(int, minimum.split('.'))),
            f'이 러너는 glibc {minimum} 이상이 필요합니다. 현재 {current}')
    print(f'Wine {meta["wine"]} {meta["revision"]}, glibc {current} (최소 {minimum})', flush=True)
    actual = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()
              and not p.is_symlink() and p != root/core.MANIFEST}
    entries = (root/core.MANIFEST).read_text().splitlines()
    require(len(actual) == len(entries) and all(re.fullmatch('[0-9a-f]{64}  .+', l) for l in entries)
            and {l[66:] for l in entries} == actual, '러너 파일 목록 불일치')
    sp.run(['sha256sum','--check','--strict','--quiet',core.MANIFEST], cwd=root, check=True)
    for name in core.PATHS + ['share/wine/wine.inf', 'bin/kakao-touch-device']:
        require(name in actual, f'러너 파일 누락 {name}')
    for name in core.ALIASES:
        require((root/'bin'/name).readlink() == Path('wine'), '러너 별칭 오류')
    core.check_modules(root)
    require(core.output(root/'bin/wine', '--version') == 'wine-'+core.VERSION, 'Wine 버전 불일치')
    return meta['revision']


def assemble(core, work, run, root, revision):
    package(core, root, work, revision)
    validate(core, root)
    for arch in ('i386', 'x86_64'):
        exports = core.user32_exports(root/f'lib/wine/{arch}-windows/user32.dll')
        require(exports.get(2805) == b'SkipPointerFrameMessages', 'USER32 ordinal mismatch')
    core.smoke(work, root, run)


def prepare(core, args, run, old):
    require(platform.machine() == 'x86_64', 'x86_64 환경이 필요합니다.')
    ver = core.VERSION
    require(not args.version or args.version == ver, '지원하지 않는 Wine 버전')
    core.checked_kit(core.BASE)
    with tempfile.TemporaryDirectory(dir=core.OPT, prefix='.kakao-build-') as tmp:
        tmp = Path(tmp)
        root = tmp/'runner'
        root.mkdir()
        if args.runner:
            local = tmp/'runner.tar.gz'
            shutil.copyfile(args.runner, local)
            digest = verify_archive(core, args, local)
            unpack(local, root)
            for name in core.ALIASES:
                (root/'bin'/name).symlink_to('wine')
            revision = validate(core, root)
            core.record(run/'import.json', dict(archive=digest, revision=revision))
        else:
            work = tmp/'work'
            work.mkdir()
            core.source(args, ver, work)
            core.compile_wine(work, args.jobs, run/'build.log')
            revision = 'source'
            assemble(core, work, run, root, revision)
        pkg = ver+'-'+revision
        new = core.OPT/('kakaotalk-wine-'+pkg+'-'+run.name)
        # Wine compares the timestamp at second granularity even across builds.
        stamp = int(time.time())
        if old is not None:
            previous = core.launcher_info(old)[0]/'share/wine/wine.inf'
            if int(previous.stat().st_mtime) == stamp:
                stamp += 1
        os.utime(root/'share/wine/wine.inf', (stamp, stamp))
        kit = root/core.SOURCE
        for line in (core.BASE/'SHA256SUMS').read_text().splitlines()+['  SHA256SUMS']:
            name = line.split('  ',1)[1]
            (kit/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copy(core.BASE/name,kit/name)
        core.checked_kit(kit)
        require(old is None or core.LAUNCH.read_text() == old, '실행기가 변경되었습니다.')
        require(not new.exists() and not new.is_symlink(), '러너 경로 충돌')
        root.rename(new)
    return new, pkg, ver, core.PIN[ver]
