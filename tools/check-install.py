"""Offline failure cases for the first-install entry point."""
import os
import shutil
from pathlib import Path
import subprocess as sp
import tempfile

root = Path(__file__).resolve().parents[1]


def invoke(home, *args, success=False):
    env = dict(HOME=str(home), PATH='/usr/bin', LANG='C.UTF-8')
    p = sp.run([root/'install.sh', *args], env=env, text=True, capture_output=True)
    if (p.returncode == 0) != success:
        raise RuntimeError(p.stdout + p.stderr)
    return p.stdout + p.stderr


with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)/'test home'
    home.mkdir()
    invoke(home, '--help', success=True)
    assert not list(home.iterdir())
    for path in ('.local/bin/kakaotalk-wine', '.local/share/wineprefixes/kakaotalk',
                 '.local/share/applications/kakaotalk-wine.desktop', '.local/bin/kakaotalk-wine-update'):
        target = home/path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'keep')
        assert '기존' in invoke(home)
        assert target.read_bytes() == b'keep'
        target.unlink()
    manager = home/'.local/bin/kakaotalk-wine-update'
    for _ in range(2):
        err = invoke(home, '--installer', 'absent', '--archive', 'absent')
        assert '디스플레이' in err or '필요한 도구' in err or 'pacman' in err, err
        assert manager.is_symlink()
        assert not (home/'.local/bin/kakaotalk-wine').exists()
        assert not (home/'.local/share/wineprefixes/kakaotalk').exists()
    print('PASS non-destructive guard, help, missing display and retry')

# These checks use plain files only and never spawn the supplied installer.
with tempfile.TemporaryDirectory() as tmp:
    from argparse import Namespace
    from types import SimpleNamespace
    import runpy

    installer = runpy.run_path(str(root/'updater/installer.py'))
    core = SimpleNamespace(**runpy.run_path(str(root/'updater/update.py')))
    source = Path(tmp)/'invalid installer.exe'
    source.write_bytes(b'not a KakaoTalk binary')
    args = Namespace(installer=source, installer_sha256=None)
    try:
        installer['installer_file'](core, args, Path(tmp)/'copy')
    except RuntimeError as exc:
        assert 'SHA-256' in str(exc)
    else:
        raise RuntimeError('unexpected installer accepted')
    link = Path(tmp)/'dangling'
    link.symlink_to(Path(tmp)/'missing')
    try:
        installer['free'](link)
    except RuntimeError:
        pass
    else:
        raise RuntimeError('dangling symlink accepted')
    assert link.is_symlink()
    print('PASS unexpected installer digest and dangling symlink rejected')

# Management commands must never start the GUI or fall back to system Wine.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)/'test home'
    command = home/'.local/bin/kakaotalk-wine-update'
    command.parent.mkdir(parents=True)
    command.write_text('#!/bin/bash\nprintf "%s\\n" "$@"\n')
    command.chmod(0o700)
    env = dict(HOME=str(home), PATH='/usr/bin', LANG='C.UTF-8')
    for action in 'update status doctor repair build activate cancel recover rollback clean uninstall'.split():
        args = ['bash', root/'updater/launcher.sh.in', action, 'a b', '--option']
        result = sp.check_output(args, env=env, text=True)
        assert result.splitlines() == ['apply' if action == 'update' else action, 'a b', '--option']
    print('PASS launcher action routing and argument quoting')

# Exercise launcher migration independently of the compiler and installed Wine.
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    old, new = work/'old', work/'new'
    new.mkdir()
    (new/core.MANIFEST).write_text('new')
    build = core.build
    build.__globals__.update(STATE=work, prepare_runner=lambda *a: (new, 'pkg', 'ver', 'hash'),
                             launcher_info=lambda *a, **kw: (new, None), kit_path=lambda root: new/core.MANIFEST)
    template = (root/'updater/launcher.sh.in').read_text()
    template = template.replace('@RUNTIME@', old.name).replace('@MANIFEST@', 'old-hash')
    overrides = 'winemenubuilder.exe=;mscoree=;mshtml='
    assert overrides in template
    for value, expected in [('winemenubuilder.exe=', overrides), (overrides, overrides),
                            ('winemenubuilder.exe=;custom=n', 'winemenubuilder.exe=;custom=n')]:
        before = template.replace(overrides, value)
        build(None, work, before, old, 'old-hash')
        assert (work/'before').read_text() == before
        after = (work/'after').read_text()
        assert f'WINEDLLOVERRIDES="{expected}"' in after
        assert '/new"' in after and core.sha(new/core.MANIFEST) in after
    print('PASS stock launcher migration and custom override preservation')

# Copying a kit directly from read-only media must not inherit 0555 on nested paths.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)/'home'
    home.mkdir()
    media = Path(tmp)/'media'
    shutil.copytree(root/'updater', media)
    directories = [p for p in media.rglob('*') if p.is_dir()]
    try:
        for directory in directories:
            directory.chmod(0o555)
        sp.run(['bash',media/'install.sh'],check=True,
               env=dict(HOME=str(home), PATH='/usr/bin', LANG='C.UTF-8'))
        installed = home/'.local/share/kakaotalk-wine-update'
        assert (installed/'update.py').stat().st_mode & 0o777 == 0o700
        assert (installed/'patches').stat().st_mode & 0o200
    finally:
        for directory in directories:
            directory.chmod(0o700)
    print('PASS install from read-only directories')
