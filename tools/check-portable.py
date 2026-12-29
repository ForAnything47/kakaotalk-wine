# SPDX-License-Identifier: MIT
"""Local-only safety and profile tests. No display, Wine, or package manager."""
from argparse import Namespace
from unittest.mock import patch
import io
from pathlib import Path
import subprocess as sp
import sys
import tarfile
import tempfile

kit = Path(__file__).resolve().parents[1]/'updater'
sys.dont_write_bytecode = True
sys.path.insert(0, str(kit))
import deps
import runner
import update


def rejected(fn, *args):
    try:
        fn(*args)
    except RuntimeError:
        return
    raise AssertionError(f'unexpected acceptance by {fn.__name__}')


for key, parent, expected in [('cachyos','arch','arch'), ('ubuntu','debian','debian'),
                              ('kubuntu','ubuntu debian','debian'), ('fedora','','fedora'),
                              ('opensuse-leap','suse','suse'), ('other','','unknown')]:
    assert deps.family({'ID':key, 'ID_LIKE':parent}) == expected
print('PASS distro selection with fake os-release data')

body = (kit/'launcher.sh.in').read_text()
script = body[body.index('unset WINE_QT_TOOLTIP_ALPHA'):body.index('unset WINE_KAKAO_DIRECT_TOUCH')]
for session, profile, expected in [('KDE','auto','kde'), ('ubuntu:GNOME','auto','gnome'),
                                   ('X-Cinnamon','auto','generic'), ('KDE','generic','generic'),
                                   ('','kde','kde')]:
    env = {'XDG_CURRENT_DESKTOP':session, 'KAKAO_WINE_PROFILE':profile, 'WINE_KWIN_RESTORE':'1'}
    lines = sp.check_output(['bash','-euc',script+'echo "$profile"; env'], env=env, text=True).splitlines()
    assert lines[0] == expected
    for flag in update.FLAGS:
        common = flag in ('DWRITE_CBDT_PNG','CLIPBOARD_DIB_PNG')
        assert ('WINE_'+flag+'=1' in lines) == (common or expected == 'kde')
print('PASS desktop profile selection, override and inherited KWin flag clearing')

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    target = root/'runner'
    file = root/'fixture.tar.gz'
    for name, kind in [('../escape',tarfile.REGTYPE),('/absolute',tarfile.REGTYPE),
                       ('bin/wine',tarfile.SYMTYPE),('share/bad',tarfile.LNKTYPE),
                       ('lib/bad',tarfile.FIFOTYPE), ('bin/../../bad',tarfile.REGTYPE)]:
        with tarfile.open(file,'w:gz') as archive:
            item = tarfile.TarInfo(name)
            item.type = kind
            item.linkname = '../escape'
            archive.addfile(item)
        rejected(runner.unpack,file,target)
        assert not target.exists() and not (root/'escape').exists()
    with tarfile.open(file,'w:gz') as archive:
        item = tarfile.TarInfo('bin/wine')
        item.size, item.mode = 4, 0o4755
        archive.addfile(item, io.BytesIO(b'test'))
    runner.unpack(file,target)
    assert (target/'bin/wine').stat().st_mode & 0o7777 == 0o700
    args = Namespace(runner_sha256=None, signature=None, public_key=None)
    rejected(runner.verify_archive,update,args,file)
    args.runner_sha256='0'*64
    rejected(runner.verify_archive,update,args,file)
    args.runner_sha256=update.sha(file)
    runner.verify_archive(update,args,file)
    print('PASS archive bounds, link refusal, permission normalization and digest checks')
    one, two = root/'one', root/'two'
    one.mkdir()
    two.mkdir()
    (one/'data').write_text('a')
    (two/'data').write_text('b')
    for expected in ('b','a'):
        update.exchange(one,two)
        assert (one/'data').read_text() == expected
    print('PASS atomic prefix exchange and reverse exchange')

tools = kit.parent/'tools'
sys.path.insert(0, str(tools))
from startup import filter_trace

events = []
request = (b'000c:trace:x11drv:window_set_wm_state window 0000000000010020/e0000a, '
           b'requesting WM_STATE 0 -> 0x1 serial 422, foreground 0000, activate 1\n')
trace = (b'PRIVATE-NAME\n' + b'x'*10000 + b'\n'
         b'0010:trace:wgl:egldrv_context_create attrs PRIVATE-ATTRS\n'
         b'0010:trace:wgl:x11drv_context_activate context PRIVATE-CONTEXT\n'
         b'0010:trace:x11drv:window_set_wm_state window 12/x, requesting WM_STATE 0 -> 0x1 serial 5,\n')
filter_trace(io.BytesIO(trace + request*70), lambda kind, **data: events.append((kind, data)))
assert events[:2] == [('gl-create', {'backend': 'egl'}), ('gl-bind', {'backend': 'glx'})]
assert events[2:66] == [('wine-wm', dict(xid=0xe0000a, old=0, new=1, serial=422))]*64
assert events[66:] == [('wine-limit', {'limit': 64})]
print('PASS startup trace format, redaction and event cap')

for script in [tools/'baseline/extract.sh', tools/'lifecycle.sh', tools/'lifecycle-session.sh', *sorted((tools/'virtualbox').glob('*.sh'))]:
    sp.run(['bash', '-n', script], check=True)
with tempfile.TemporaryDirectory() as tmp:
    cache = Path(tmp)/'cache'
    cache.mkdir()
    root = Path(tmp)/'root'
    (cache/'ubuntu-base-22.04.5-base-amd64.tar.gz').write_bytes(b'broken')
    prepare = [sys.executable, '-I', tools/'baseline/prepare.py', '--cache', cache, '--root', root]
    for message in ('Missing or incorrect file', 'Choose a new directory'):
        result = sp.run(prepare, capture_output=True, text=True)
        assert result.returncode and message in result.stderr, result.stderr
        if not root.exists():
            root.mkdir()
            (root/'baseline.sha256').write_text('old')
    result = sp.run([sys.executable, '-I', tools/'verify.py', '--sysroot', root],
                    capture_output=True, text=True)
    assert result.returncode and 'does not match jammy.lock' in result.stderr
    assert (root/'baseline.sha256').read_text() == 'old'
print('PASS offline cache integrity, existing root protection and lock mismatch')

# Header checks must report which package or compiler probe failed.

def probe_result(cmd, **kwargs):
    if cmd[0] == 'pkg-config':
        return sp.CompletedProcess(cmd, int(cmd[-1] == 'xi'), '')
    assert cmd[0] == 'gcc'
    return sp.CompletedProcess(cmd, int('png.h' in kwargs['input']))

with patch.object(deps.sp,'run',probe_result):
    assert deps.development_headers() == ['pkg-config:xi','개발 헤더·링크:libpng']
assert 'cjk' in deps.PACKAGES['fedora'][1]
print('PASS development header, link and Fedora font diagnostics')

for session, expected in [('x11', ()), ('wayland', ('Xwayland',))]:
    with patch.dict(deps.os.environ, {'XDG_SESSION_TYPE': session}, clear=True):
        assert deps.optional_commands(False, False, False) == expected
        assert deps.optional_commands(False, True, False) == ('curl', *expected)
        assert deps.optional_commands(False, False, True) == ('openssl', *expected)
        assert deps.optional_commands(True, False, False) == ('Xwayland',)
print('PASS download, signature, desktop and build dependencies')

# Check the installer itself, including the offline path on an X11 desktop.
import installer
args = Namespace(runner='local', archive=None, installer='local', signature=None)
def available(command):
    return None if command in {'curl', 'openssl', 'Xwayland'} else command

with patch.dict(deps.os.environ, {'DISPLAY': ':1', 'XDG_SESSION_TYPE': 'x11'}, clear=True), \
        patch.object(installer.shutil, 'which', available), \
        patch.object(installer, 'font_name', return_value='test'), \
        patch.object(update, 'output', return_value='ko_KR.utf8 DejaVu Sans Noto Color Emoji'):
    assert installer.inspect_env(update, args) == 'test'
    for option, value, expected in [('signature', 'file', 'openssl'), ('installer', None, 'curl'),
                                    ('runner', None, 'Xwayland')]:
        with patch.object(args, option, value):
            try:
                installer.inspect_env(update, args)
            except RuntimeError as error:
                assert expected in str(error)
            else:
                raise AssertionError(option)
    deps.os.environ['XDG_SESSION_TYPE'] = 'wayland'
    rejected(installer.inspect_env, update, args)
print('PASS offline X11 installation and conditional missing tool errors')
