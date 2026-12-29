# SPDX-License-Identifier: MIT
"""Prepare an isolated Ubuntu 22.04 build root. No system package installation."""
import argparse
import concurrent.futures
import hashlib
import os
from pathlib import Path
import subprocess as sp
import tempfile

BASE = Path(__file__).resolve().parent
IMAGE = 'ubuntu-base-22.04.5-base-amd64.tar.gz'
DIGEST = '242cd8898b33ea806ef5f13b1076ed7c76f9f989d18384452f7166692438ff1a'
URL = 'https://cdimage.ubuntu.com/ubuntu-base/releases/22.04/release/' + IMAGE


def sha(file):
    with file.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def prepare(args):
    if os.getuid() == 0:
        raise SystemExit('Run without sudo')
    cache = args.cache.resolve()
    root = args.root.absolute()
    if root.exists() or root.is_symlink():
        raise SystemExit(f'Choose a new directory for the build root: {root}')
    cache.mkdir(parents=True, exist_ok=True)
    root.parent.mkdir(parents=True, exist_ok=True)
    packages = [line.split() for line in (BASE/'jammy.lock').read_text().splitlines()]
    if not packages or len({name for _,name,_ in packages}) != len(packages):
        raise SystemExit('Invalid package inventory')

    def acquire(entry):
        digest, name, url = entry
        if not (url == URL or url.startswith(('https://archive.ubuntu.com/ubuntu/pool/',
                                             'https://security.ubuntu.com/ubuntu/pool/'))):
            raise ValueError(url)
        if name != Path(name).name or name in ('.','..'):
            raise ValueError(name)
        path = cache/name
        if args.download and not path.exists():
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                file = Path(tmp)/'part'
                sp.run(['curl','-q','-fsSL','--proto','=https','--retry','2','--max-time','300',
                        url,'-o',file],check=True)
                if sha(file) != digest:
                    raise ValueError(f'Digest mismatch: {name}')
                os.link(file, path)
        if path.is_symlink() or not path.is_file() or sha(path) != digest:
            raise ValueError(f'Missing or incorrect file: {name}')
        return path

    image = acquire((DIGEST, IMAGE, URL))
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        files = list(pool.map(acquire, packages))
    print('Verified Ubuntu Base and', len(files), 'packages', flush=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        stage = Path(tmp)/'stage'
        stage.mkdir()
        sp.run(['tar','--no-same-owner','-xzf',image,'-C',stage],check=True)
        for subdir in ('packages','kit','build','home/build'):
            (stage/subdir).mkdir(parents=True, exist_ok=True)
        for name in ('extract','input.tar.gz'):
            (stage/name).touch()
        # Only verified packages are visible. Ignore other files in the cache.
        cmd = ['bwrap','--new-session','--die-with-parent','--unshare-user','--uid','0','--gid','0',
               '--unshare-net','--unshare-pid','--unshare-ipc','--clearenv','--bind',stage,'/',
               '--dev','/dev','--proc','/proc','--tmpfs','/tmp','--tmpfs','/run','--chdir','/',
               '--setenv','PATH','/usr/bin:/bin:/usr/sbin:/sbin','--setenv','LC_ALL','C.UTF-8',
               '--ro-bind',BASE/'extract.sh','/extract']
        for file in files:
            cmd += ['--ro-bind',file,'/packages/'+file.name]
        sp.run(cmd+['bash','/extract'],check=True)
        for file in (stage/'packages').iterdir():
            file.unlink()
        (stage/'baseline.sha256').write_text(sha(BASE/'jammy.lock')+'\n')
        stage.rename(root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--download', action='store_true', help='Explicitly fetch missing pinned inputs')
    os.umask(0o022)
    prepare(parser.parse_args())
