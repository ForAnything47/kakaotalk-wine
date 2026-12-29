# SPDX-License-Identifier: MIT
"""Host diagnostics. Installation of system packages is always explicit."""
import argparse
import ctypes
import importlib.util
import os
import platform
import shlex
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

# Runtime suggestions only. Source toolchains depend on the build image.
PACKAGES = {
    'arch': ('pacman -S --needed', 'python curl openssl libxi libx11 libxext libxrender libpng '
             'fontconfig desktop-file-utils xorg-xwayland ttf-dejavu noto-fonts-emoji noto-fonts-cjk'),
    'debian': ('apt-get install', 'python3 curl openssl libxi6 libx11-6 libxext6 libxrender1 libpng16-16 '
               'fontconfig desktop-file-utils xwayland fonts-dejavu-core fonts-noto-color-emoji fonts-noto-cjk'),
    'fedora': ('dnf install', 'python3 curl openssl libXi libX11 libXext libXrender libpng fontconfig '
               'desktop-file-utils xorg-x11-server-Xwayland dejavu-sans-fonts google-noto-color-emoji-fonts google-noto-sans-cjk-fonts'),
    'suse': ('zypper install', 'python3 curl openssl libXi6 libX11-6 libXext6 libXrender1 libpng16-16 '
             'fontconfig desktop-file-utils xwayland dejavu-fonts google-noto-coloremoji-fonts google-noto-sans-cjk-fonts'),
}


def family(info):
    for name in [info.get('ID',''), *info.get('ID_LIKE','').split()]:
        key = {'cachyos':'arch','endeavouros':'arch','ubuntu':'debian','linuxmint':'debian',
               'opensuse':'suse','opensuse-tumbleweed':'suse','opensuse-leap':'suse'}.get(name,name)
        if key in PACKAGES:
            return key
    return 'unknown'


def development_headers():
    # Use the selected compiler and pkg-config instead of distribution-specific paths.
    probes = {'x11':'X11/Xlib.h', 'xi':'X11/extensions/XInput2.h', 'xext':'X11/extensions/Xext.h',
              'xrender':'X11/extensions/Xrender.h', 'freetype2':'ft2build.h',
              'fontconfig':'fontconfig/fontconfig.h', 'libpng':'png.h', 'gl':'GL/gl.h'}
    missing = []
    for package, header in probes.items():
        flags = sp.run(['pkg-config', '--cflags', '--libs', package], capture_output=True, text=True)
        if flags.returncode:
            missing.append('pkg-config:'+package)
            continue
        prelude = '#include <X11/Xlib.h>\n' if package == 'xext' else ''
        code = prelude + f'#include <{header}>\nint main(void) {{return 0;}}\n'
        if sp.run(['gcc','-x','c','-','-o','/dev/null',*shlex.split(flags.stdout)],
                  input=code, text=True, capture_output=True).returncode:
            missing.append('개발 헤더·링크:'+package)
    return missing


def probe_session():
    with tempfile.TemporaryDirectory() as tmp:
        empty = Path(tmp)/'empty'
        empty.mkdir()
        cmd = ['bash', Path(__file__).resolve().parent/'smoke.sh', empty, tmp, '--probe']
        return sp.run(cmd, capture_output=True).returncode == 0


def space_hint(build):
    home = Path.home()
    target = home/'.local/opt'
    while not target.exists():
        target = target.parent
    free = shutil.disk_usage(target).free / 1024**3
    reserve = 20 if build else 5
    print(f'홈 설치 경로의 여유 공간 {free:.1f} GiB, 작업 전 권장 여유 {reserve} GiB 이상 (백업 별도)')
    if free < reserve:
        print('주의 — 설치 파일, 빌드 임시 파일과 기존 prefix 백업 용량을 확인하세요.')


def optional_commands(build, download, signature):
    commands = []
    if download:
        commands.append('curl')
    if signature:
        commands.append('openssl')
    if build or os.environ.get('XDG_SESSION_TYPE', '').lower() == 'wayland' or (
            not os.environ.get('XDG_SESSION_TYPE') and os.environ.get('WAYLAND_DISPLAY')):
        commands.append('Xwayland')
    return tuple(commands)


def find_missing(build, download=False, signature=False):
    import installer
    commands = installer.TOOLS + ('bash','mv','cp','timeout') + optional_commands(build, download, signature)
    if build:
        commands += installer.BUILD_TOOLS + ('pkg-config','timeout','msgfmt')
    missing = [c for c in dict.fromkeys(commands) if not shutil.which(c)]
    for lib in ['libXi.so.6','libX11.so.6','libXext.so.6','libpng16.so.16','libXrender.so.1','libGL.so.1']:
        try:
            ctypes.CDLL(lib)
        except OSError:
            missing.append(lib)
    if build:
        if not {'gcc','pkg-config'}.intersection(missing):
            missing.extend(development_headers())
        for mod in ('Xlib','gi','dbus','pefile','PIL'):
            if importlib.util.find_spec(mod) is None:
                missing.append('python:'+mod)
    if shutil.which('fc-list'):
        families = sp.check_output(['fc-list',':','family'], text=True)
        if not installer.font_name():
            missing.append('Korean font')
        missing += [f for f in ('Noto Color Emoji','DejaVu Sans') if f not in families]
    if shutil.which('locale') and 'ko_kr.utf8' not in sp.check_output(['locale','-a'],text=True).lower():
        missing.append('ko_KR.UTF-8')
    return missing


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    sys.dont_write_bytecode = True
    info = platform.freedesktop_os_release()
    key = family(info)
    print(info.get('PRETTY_NAME'), platform.machine(), key)
    if sys.version_info < (3,11) or platform.machine() != 'x86_64':
        raise SystemExit('Python 3.11 이상과 x86_64 환경이 필요합니다.')
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check-deps', action='store_true')
    group.add_argument('--check-build-deps', action='store_true')
    group.add_argument('--install-deps', action='store_true')
    parser.add_argument('--download', action='store_true', help='다운로드용 curl 검사')
    parser.add_argument('--signature', action='store_true', help='서명 확인용 OpenSSL 검사')
    args = parser.parse_args()
    build = args.check_build_deps
    space_hint(build)
    missing = find_missing(build, args.download, args.signature)
    if build and not missing:
        if not probe_session():
            raise SystemExit('격리된 KWin/XWayland 기동 실패. 사용자 네임스페이스와 KWin 가상 출력 지원을 확인하세요.')
        print('격리된 가상 KWin과 XWayland 연결 확인')
    if not missing:
        print('기본 의존성 검사 통과. 러너의 공유 라이브러리는 전환 전에 다시 검사합니다.')
        sys.exit(0)
    print('필요 항목', ', '.join(missing))
    if key not in PACKAGES:
        raise SystemExit('시스템 패키지 관리자로 누락된 항목을 준비하세요.')
    command, packages = PACKAGES[key]
    required = optional_commands(build, args.download, args.signature)
    optional = {'curl':'curl', 'openssl':'openssl', 'xorg-xwayland':'Xwayland',
                'xwayland':'Xwayland', 'xorg-x11-server-Xwayland':'Xwayland'}
    packages = ' '.join(p for p in packages.split() if p not in optional or optional[p] in required)
    print('실행 환경용 패키지 예시 (버전별 이름 확인 필요)', command, packages)
    if args.install_deps and key == 'arch' and sys.stdin.isatty() and os.getuid():
        # The only tested package manager on this host. No upgrades or auto-confirmation.
        todo = sp.run(['/usr/bin/pacman','-T',*packages.split()], capture_output=True, text=True)
        if todo.returncode == 127 and todo.stdout.split() and set(todo.stdout.split()) <= set(packages.split()):
            sys.exit(sp.call(['/usr/bin/sudo','/usr/bin/pacman','-S','--needed',*todo.stdout.split()]))
    raise SystemExit('누락된 항목을 확인하세요. 로케일과 개발 패키지는 별도로 준비합니다.')
