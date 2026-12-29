# SPDX-License-Identifier: MIT
"""Exercise the real two archives and release assembler with tiny, inert build inputs."""
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import release
import verify

commit = 'a'*40
rev = 'fixture'
first, second = 'v1.0.0-rc.1', 'v1.0.0'


def reject(fn, *args):
    try:
        fn(*args)
    except (ValueError, FileNotFoundError):
        return
    raise AssertionError('unexpected acceptance')


def fixture(base, notices='fixture'):
    root = base/'runner'
    work = base/'work'
    for name in (*release.core.PATHS, *('lib/wine/'+m for m in release.core.MODULES),
                 'bin/kakao-touch-device','share/wine/wine.inf','licenses/MIT.txt',
                 'licenses/wine/COPYING.LIB','licenses/wine/LICENSE','licenses/wine/AUTHORS'):
        (root/name).parent.mkdir(parents=True, exist_ok=True)
        (root/name).write_text('fixture')
    if notices is not None:
        (root/'licenses/wine/NOTICES.md').write_text(notices)
    core = release.core
    core.record(root/'release.json', dict(format=1,architecture='x86_64',wine=core.VERSION,
                source=core.PIN[core.VERSION],patches=release.runner.patch_digest(core),
                revision=rev,glibc='2.35'))
    (root/'runtime.sha256').write_text(release.sums({str(p.relative_to(root)):core.sha(p)
                                       for p in root.rglob('*') if p.is_file()}))
    (work/'src').mkdir(parents=True)
    (work/'obj').mkdir()
    (work/'obj/Makefile').write_text('CFLAGS = -O2\n')
    for name in ('COPYING.LIB','LICENSE','AUTHORS','NOTICES.md'):
        (work/'src'/name).write_text('fixture')
    (work/'src/VERSION').write_text('Wine version '+core.VERSION)
    with patch.object(verify.sp, 'run') as notice:
        verify.release(root,work,release.OUT.parent,rev,commit)
        assert notice.call_count == 1 and notice.call_args.args[0][1].name == 'compile-notice.sh'


with tempfile.TemporaryDirectory() as tmp, patch.object(release,'clean_commit',return_value=commit):
    base = Path(tmp)
    release.OUT = base/'dist/releases'
    # Rebuild the inner and outer checksums to test the notice check itself.
    for index, notices in enumerate((None, '', 'different')):
        bad = base/str(index)
        with patch.object(release, 'OUT', bad/'dist/releases'):
            fixture(bad, notices)
            try:
                release.create(first, rev, commit)
            except ValueError as error:
                assert '제삼자 고지' in str(error), error
            else:
                raise AssertionError('invalid Wine notices accepted')
            assert not (release.OUT/first).exists()
    print('PASS missing, empty and mismatched Wine notices rejected')
    fixture(base)
    binary, source = release.build_names(rev)
    assert release.release_names(first) == ('kakaotalk-wine-1.0.0-rc.1-x86_64.tar.gz',
                                            'kakaotalk-wine-1.0.0-rc.1-source.tar.gz')
    for invalid in ('v1.0', 'v1.0.0-rc.0', 'v1.0.0-rc.01', '../v1.0.0'):
        reject(release.release_names,invalid)
    build = release.OUT.parent/binary.removesuffix('.tar.gz')
    release.create(first,rev,commit)
    one = release.OUT/first
    for src, dest in zip((binary,source), release.release_names(first), strict=True):
        assert (build/src).read_bytes() == (one/dest).read_bytes()
    before = release.hashes(one,[p.name for p in one.iterdir()])
    reject(release.create, first,rev,commit)
    reject(release.create, second,rev,'b'*40)
    archive = build/source
    data = archive.read_bytes()
    archive.write_bytes(data+b'changed')
    reject(release.create, second,rev,commit)
    assert not (release.OUT/second).exists()
    archive.write_bytes(data)
    release.create(second,rev,commit)
    two = release.OUT/second
    release.verify(two,second,commit)
    reject(release.verify, two,first,commit)
    assert release.release_names(second) == ('kakaotalk-wine-1.0.0-x86_64.tar.gz',
                                             'kakaotalk-wine-1.0.0-source.tar.gz')
    for name in (release.KIT, *release.release_names(second), release.SUMS):
        path = two/name
        data = path.read_bytes()
        path.write_bytes(data+b'changed')
        reject(release.verify,two,second,commit)
        path.write_bytes(data)
    (two/'notice.exe').touch()
    reject(release.verify,two,second,commit)
    (two/'notice.exe').unlink()
    shutil.copyfile(one/release.MANIFEST,two/release.MANIFEST)
    reject(release.verify,two,second,commit)
    assert release.hashes(one,before) == before
    release.verify(one,first,commit)
    print('PASS two candidates, overwrite refusal, commit, contents and checksums')
