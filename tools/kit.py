"""Check and package only the reviewed updater payload, without a Wine prefix."""
import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'updater'
NAME = 'kakaotalk-wine-update'
EXECUTABLES = {'install.sh', 'update.py', 'tests/session.sh'}
PATTERNS = (
    'COPYING.LIB LICENSES/MIT.txt LICENSES/Wine.txt LICENSES/Scope.txt README.md build.sh full-build.sh install.sh isolate.sh '
    'masks.sh smoke.sh installer.py update.py patchset.py runner.py deps.py upgrade.py inventory.py transition.py cleanup.py launcher.sh.in series '
    'touch-device.c docs/*.md patches/*/*.patch tests/*.c tests/*.h '
    'tests/*.py tests/*.sh'
).split()


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def inventory():
    files = []
    for pattern in PATTERNS:
        matches = sorted(KIT.glob(pattern))
        require(matches, f'Missing input: {pattern}')
        for path in matches:
            name = path.relative_to(KIT).as_posix()
            require(re.fullmatch(r'[A-Za-z0-9_./-]+', name), f'Invalid path: {name}')
            require(path.is_file() and path.resolve() == path, f'Not a regular file: {name}')
            files.append(name)
    actual = {p.relative_to(KIT).as_posix() for p in KIT.rglob('*')
              if p.is_symlink() or not p.is_dir()}
    extra = actual - set(files) - {'SHA256SUMS'}
    require(not extra, f'Unexpected files in updater/: {sorted(extra)}')
    require(not (KIT / 'SHA256SUMS').is_symlink(), 'Invalid checksum path')
    return files


def check(refresh):
    files = inventory()
    manifest = ''.join(f'{hashlib.sha256((KIT / name).read_bytes()).hexdigest()}  {name}\n'
                       for name in files)
    sums = KIT / 'SHA256SUMS'
    if not refresh:
        require(sums.read_bytes() == manifest.encode(), 'Review changes before make refresh')
    for name in files:
        path = KIT / name
        if name.endswith('.py'):
            compile(path.read_bytes(), name, 'exec')
        elif name.endswith(('.sh', '.sh.in')):
            subprocess.run(['bash', '-n', path], check=True)
        elif name.endswith('.patch'):
            subprocess.run(['git', 'apply', '--numstat', path], cwd=ROOT,
                           stdout=subprocess.DEVNULL, check=True)
    for script in ('patchset.py', 'tests/check-series.py', 'update.py'):
        args = ['--help'] if script == 'update.py' else []
        subprocess.run([sys.executable, '-I', KIT / script, *args], check=True,
                       stdout=subprocess.DEVNULL if args else None)
    for path in [ROOT/'install.sh', *sorted((ROOT/'tools').rglob('*'))]:
        if path.suffix == '.py':
            compile(path.read_bytes(), str(path), 'exec')
        elif path.suffix == '.sh':
            subprocess.run(['bash','-n',path], check=True)
    if refresh:
        sums.write_text(manifest)
    print(f'PASS {len(files)} files, checksums, scripts and patch syntax')
    return files + ['SHA256SUMS']


def package(files, dist=None):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        archive = folder / (NAME + '.tar.gz')
        with archive.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode='w') as tar:
                for name in files:
                    data = (KIT / name).read_bytes()
                    info = tarfile.TarInfo(f'{NAME}/{name}')
                    info.size = len(data)
                    info.mode = 0o755 if name in EXECUTABLES else 0o644
                    tar.addfile(info, io.BytesIO(data))
        with tarfile.open(archive) as tar:
            tar.extractall(folder, filter='data')
        home = folder / 'home'
        home.mkdir()
        env = {'HOME': str(home), 'PATH': os.defpath, 'LANG': 'C.UTF-8'}
        # Confirm the documented entry point in the unpacked kit, without installing the app.
        help_text = subprocess.check_output(['./install.sh', '--setup', '--help'],
                                            cwd=folder / NAME, env=env, text=True)
        require('--runner-sha256' in help_text and '--build-from-source' in help_text
                and not any(home.iterdir()), 'Unexpected packaged installer help or side effect')
        subprocess.run(['bash', folder / NAME / 'install.sh'], env=env, check=True,
                       stdout=subprocess.DEVNULL)
        installed = home / '.local/share' / NAME
        command = home / '.local/bin' / NAME
        require(command.resolve() == installed / 'update.py', 'Command link mismatch')
        subprocess.run([command, '--help'], env=env, check=True, stdout=subprocess.DEVNULL)
        subprocess.run([command, 'doctor'], env=env, check=True, stdout=subprocess.DEVNULL)
        actual = {p.relative_to(installed).as_posix() for p in installed.rglob('*') if p.is_file()}
        require(actual == set(files), 'Installed contents differ from manifest')
        for name in files:
            require((installed / name).read_bytes() == (KIT / name).read_bytes(), name)
        data = archive.read_bytes()
    dist = dist or ROOT / 'dist/development'
    require(not dist.is_symlink(), 'dist must be a local directory')
    dist.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()
    for name, payload in [(archive.name, data), (archive.name + '.sha256',
                           f'{digest}  {archive.name}\n'.encode())]:
        with tempfile.NamedTemporaryFile(dir=dist, delete=False) as out:
            out.write(payload)
        os.replace(out.name, dist / name)
    print(f'PASS isolated install, {dist.name}/{archive.name}  {digest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('check', 'refresh', 'package'))
    action = parser.parse_args().command
    payload = check(action == 'refresh')
    if action == 'package':
        package(payload)
