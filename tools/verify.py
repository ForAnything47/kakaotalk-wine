# SPDX-License-Identifier: MIT
"""Build complete Wine in isolation, run regression tests, optionally produce a local release."""
from argparse import ArgumentParser, Namespace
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
sys.path.insert(0, str(ROOT/'updater'))
sys.dont_write_bytecode = True
import update as core
import runner
sys.path.insert(0, str(ROOT/'tools'))
import release as bundle


def archive(path, add):
    with tarfile.open(path, 'w:gz', compresslevel=1, dereference=False) as tar:
        def normalized(member):
            member.uid = member.gid = 0
            member.uname = member.gname = ''
            member.mode &= 0o755
            return member
        for file, name in add:
            tar.add(file, arcname=name, filter=normalized)
    digest = core.sha(path)
    path.with_name(path.name+'.sha256').write_text(f'{digest}  {path.name}\n')
    print(digest, path.name, flush=True)


def release(root, work, output, revision, commit=None):
    """Keep executable contents separate from the corresponding modified source."""
    name = 'kakaotalk-wine-'+core.VERSION+'-'+revision
    output.mkdir(parents=True, exist_ok=True)
    final = output/name
    if final.exists() or final.is_symlink():
        raise RuntimeError('Choose a different revision or output directory')
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        out = Path(tmp)/'release'
        out.mkdir()
        files = [(p, str(p.relative_to(root))) for p in sorted(root.rglob('*'))
                 if not p.is_symlink() and p.is_file()]
        archive(out/(name+'.tar.gz'), files)
        flags = Path(tmp)/'build-flags.txt'
        flags.write_text('\n'.join(line for line in (work/'obj/Makefile').read_text().splitlines()
                       if line.startswith(('CFLAGS =','x86_64_CFLAGS =','i386_CFLAGS =','LDFLAGS =')))+'\n')
        archive(out/(name+'-source.tar.gz'), [(work/'src','wine'),
                *[(ROOT/item,item) for item in bundle.project_files()], (flags, flags.name)])
        sp.run(['bash', ROOT/'tools/compile-notice.sh', work/'stage/opt/kakaotalk-wine',
                output/'testing'/revision], check=True)
        if commit:
            core.require(bundle.clean_commit() == commit, '빌드 도중 저장소가 변경됐습니다.')
            bundle.write_build_record(out, commit, revision)
        out.rename(final)
    print('Local release', final)


def verify(args):
    if not 1 <= args.jobs <= 128 or os.getuid() == 0 or not re.fullmatch(r'[\w-]{1,48}', args.revision, re.ASCII):
        raise RuntimeError('Check revision, jobs and non-root user')
    os.umask(0o077)
    core.checked_kit(core.BASE)
    commit = None
    if args.sysroot and args.output and not args.stage and args.opt == 2:
        try:
            commit = bundle.clean_commit()
        except (OSError, ValueError, sp.CalledProcessError):
            print('깨끗한 Git 커밋이 없어 개발 빌드로만 저장합니다.')
    if args.sysroot:
        args.sysroot = args.sysroot.resolve(strict=True)
        lock = core.sha(ROOT/'tools/baseline/jammy.lock')
        if (args.sysroot/'baseline.sha256').read_text().strip() != lock:
            raise RuntimeError('Build root does not match jammy.lock')
        if not (args.sysroot/'usr/bin/msgfmt').is_file():
            raise RuntimeError('Build root lacks gettext')
    with tempfile.TemporaryDirectory(prefix='kakao-verify-') as temp:
        lab = Path(temp)
        home = lab/'home'
        home.mkdir()
        os.environ.clear()
        os.environ.update(HOME=str(home), PATH='/usr/bin', LANG='C.UTF-8')
        work = lab/'work'
        if args.stage:
            # Explicit developer-only input, never accepted by the user installer.
            work = args.stage.resolve(strict=True)
            core.require(core.sha(work/'wine.tar.gz') == core.PIN[core.VERSION], 'Wrong input archive')
        else:
            if not args.archive or not args.archive.is_file():
                raise RuntimeError('Set WINE_ARCHIVE to a local source tarball')
            work.mkdir()
            core.source(Namespace(archive=args.archive, sha256=None), core.VERSION, work)
        root = lab/'runner'
        root.mkdir()
        try:
            if not args.stage:
                core.compile_wine(work, args.jobs, lab/'build.log', args.opt, args.sysroot)
            runner.assemble(core, work, lab, root, args.revision)
            if args.sysroot:
                version = json.loads((root/'release.json').read_text())['glibc']
                core.require(tuple(map(int, version.split('.'))) <= (2, 35), 'GLIBC floor exceeds 2.35')
                core.require((work/'obj/po/ko.mo').is_file(), 'Missing Korean translation')
                print('PASS Jammy build requirements, GLIBC_' + version)
            if args.output:
                release(root, work, args.output.resolve(), args.revision, commit)
        except Exception:
            for log in ('build.log','smoke.log','session.log'):
                if (lab/log).is_file():
                    print(log, *(lab/log).read_text(errors='replace').splitlines()[-15:], sep='\n')
            raise
        print('PASS full Wine build and virtual KWin tests')


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--opt', type=int, choices=(1,2), default=int(os.environ.get('UNIX_OPT','2')))
    parser.add_argument('--jobs',type=int,default=int(os.environ.get('JOBS','6')))
    parser.add_argument('--archive',type=Path,default=os.getenv('WINE_ARCHIVE'))
    parser.add_argument('--sysroot',type=Path,default=os.getenv('WINE_SYSROOT'))
    parser.add_argument('--stage',type=Path,help='Trusted complete developer build, including src/ and stage/')
    parser.add_argument('--revision',default=os.getenv('REVISION','local1'))
    parser.add_argument('--output',type=Path)
    try:
        verify(parser.parse_args())
    except (RuntimeError, OSError, ValueError, sp.CalledProcessError) as exc:
        raise SystemExit(str(exc))
