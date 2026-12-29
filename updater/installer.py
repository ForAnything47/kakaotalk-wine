"""First install and per-user maintenance. Never change the system Wine or IME."""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile
import time

URL = 'https://lk.kakaocdn.net/talkpc/talk/qwin64/KakaoTalk_Setup.exe'
# Reviewed Windows installers. Fail closed when the rolling URL changes.
INSTALLERS = {
    '686250d40937f09786c0dd840be1874ea13bb766ec780f9c8ee82439a40e0216',  # 26.11.0.552
    '75be4e9cc02201f2d2dacc9ec54aa9cec085330acf5ae68cf914176d46815ffa',
}
PROGRAM = 'AppData/Local/Programs/Kakao/KakaoTalk/bin/KakaoTalkUI.exe'
HOME = Path.home()
DESKTOP = HOME / '.local/share/applications/kakaotalk-wine.desktop'
TOOLS = ('fc-list', 'desktop-file-validate', 'sha256sum', 'ldd', 'locale')
BUILD_TOOLS = ('bwrap','patch','readelf','tar','make','gcc','clang','lld-link','flex','bison',
               'kwin_wayland','Xwayland','dbus-run-session','kscreen-doctor','xembedsniproxy')


def free(path):
    if path.exists() or path.is_symlink() or path.resolve() != path:
        raise RuntimeError(f'기존 경로를 보존합니다. {path}')


def app_path(prefix):
    matches = list((prefix / 'drive_c/users').glob('*/' + PROGRAM))
    if len(matches) != 1 or not matches[0].is_file() or matches[0].resolve() != matches[0]:
        raise RuntimeError('카카오톡 설치가 취소됐거나 실행 파일을 찾지 못했습니다.')
    return matches[0]


def font_name():
    fonts = sp.check_output(['fc-list', ':lang=ko', 'family'], text=True)
    families = set(fonts.replace(',', '\n').splitlines())
    return next((x for x in ('NanumBarunGothic', '나눔바른고딕', 'Noto Sans CJK KR',
                            'NanumGothic', 'Noto Sans KR') if x in families), None)


def screen_dpi():
    if shutil.which('xrdb') and os.getenv('DISPLAY'):
        text = sp.run(['xrdb', '-query'], capture_output=True, text=True, timeout=5).stdout
        match = re.search(r'^Xft\.dpi:\s*([0-9.]+)', text, re.M)
        if match and 96 <= float(match[1]) <= 288:
            return round(float(match[1]))
    return 96


def inspect_env(core, args):
    tools = TOOLS if args.runner else TOOLS + BUILD_TOOLS
    import deps
    tools += deps.optional_commands(not args.runner, not args.installer or
                                    not (args.runner or args.archive), bool(args.signature))
    missing = [cmd for cmd in dict.fromkeys(tools) if not shutil.which(cmd)]
    core.require(not missing, '필요한 도구가 없습니다. ' + ', '.join(missing))
    core.require(os.getenv('DISPLAY'), 'XWayland 또는 X11 디스플레이가 필요합니다.')
    core.require('ko_kr.utf8' in core.output('locale', '-a').lower(), 'ko_KR.UTF-8 로케일이 필요합니다.')
    font = font_name()
    core.require(font, '한글 글꼴을 설치하세요. 예) noto-fonts-cjk')
    families = core.output('fc-list', ':', 'family')
    for family in ('DejaVu Sans', 'Noto Color Emoji'):
        core.require(family in families, '글꼴 확인 필요 ' + family)
    return font


def installer_file(core, args, out):
    if args.installer:
        shutil.copyfile(args.installer, out)
    else:
        sp.run(['curl', '-q', '--proto', '=https', '-fSs', '--max-time', '600',
                URL, '-o', out], check=True)
    digest = core.sha(out)
    allowed = {args.installer_sha256.lower()} if args.installer_sha256 else INSTALLERS
    core.require(digest in allowed, '설치 파일 SHA-256 불일치. 자동 실행을 중단합니다. ' + digest)
    return digest


def configure(core, runner, prefix, setup, dpi, font, silent):
    wine = runner / 'bin/wine'
    server = runner / 'bin/wineserver'
    env = dict(os.environ, WINEPREFIX=str(prefix), WINELOADER=str(wine), WINESERVER=str(server),
               PATH=str(runner / 'bin') + ':/usr/bin', WINEDEBUG='-all',
               LANG='ko_KR.UTF-8', LC_ALL='ko_KR.UTF-8', QSG_RHI_BACKEND='opengl',
               QSG_RENDER_LOOP='basic', WINEDLLOVERRIDES='winemenubuilder.exe=;mscoree=;mshtml=')
    env.pop('WAYLAND_DISPLAY', None)
    env.pop('WINE_KAKAO_DIRECT_TOUCH', None)
    for key in core.FLAGS:
        env.pop('WINE_'+key, None)
    env.update(WINE_DWRITE_CBDT_PNG='1', WINE_CLIPBOARD_DIB_PNG='1')
    def call(*cmd, timeout=150):
        sp.run(cmd, env=env, cwd=setup.parent, check=True, timeout=timeout, stdout=sp.DEVNULL if 'reg' in cmd else None)
    def reg(key, name, value):
        kind = 'REG_DWORD' if isinstance(value, int) else 'REG_SZ'
        call(wine, 'reg', 'add', key, '/v', name, '/t', kind, '/d', str(value), '/f')
    try:
        call(runner / 'bin/wineboot', '-i')
        call(server, '-w')
        call(server, '-p60')
        for key in (r'HKCU\Control Panel\Desktop',
                    r'HKLM\System\CurrentControlSet\Hardware Profiles\Current\Software\Fonts'):
            reg(key, 'LogPixels', dpi)
        for name in ('DoubleClickWidth', 'DoubleClickHeight'):
            reg(r'HKCU\Control Panel\Mouse', name, '10')
        for name, family in [('Gulim', font), ('Malgun Gothic', font), ('Segoe UI Symbol', 'DejaVu Sans')]:
            reg(r'HKCU\Software\Wine\Fonts\Replacements', name, family)
        call(server, '-k')
        call(server, '-w')
        if silent:
            print('설치 파일이 사용자 전용 설치 안내를 표시하면 확인해 주세요.')
        else:
            print('카카오톡 설치를 마친 뒤 자동 실행을 해제하고 설치 창을 닫아 주세요.')
        call(wine, setup, *(['/S'] if silent else []), timeout=300 if silent else None)
        call(server, '-w', timeout=90)
        exe = app_path(prefix)
        core.require((prefix / 'system.reg').is_file() and exe.stat().st_size > 0, '설치 결과 확인 실패')
        return exe.parent.relative_to(prefix)
    finally:
        # Only this invocation's freshly allocated temporary prefix.
        if (prefix / 'system.reg').is_file():
            sp.run([server, '-k'], env=env, timeout=10, check=False)
            call(server, '-w', timeout=30)


def render(core, runner, app):
    path = str(app)
    core.require(not any(c in path for c in '"$\x60\\\r\n'), '지원하지 않는 설치 경로')
    text = (core.BASE / 'launcher.sh.in').read_text()
    return (text.replace('@APP@', path).replace('@RUNTIME@', runner.name)
            .replace('@MANIFEST@', core.sha(runner / core.MANIFEST)))


def desktop(launch):
    quoted = str(launch).replace('%', '%%')
    if any(c in quoted for c in '"$\x60\\\r\n'):
        raise RuntimeError('지원하지 않는 홈 경로')
    return f"""[Desktop Entry]
Type=Application
Name=KakaoTalk (Wine)
Name[ko]=카카오톡 (Wine)
Exec="{quoted}"
Icon=internet-chat
Terminal=false
StartupWMClass=kakaotalkui.exe
Categories=Network;InstantMessaging;Chat;
Keywords=Kakao;KakaoTalk;Wine;
"""


def new_file(path, text, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    free(path)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        staged.write_text(text)
        staged.chmod(mode)
        if path == DESKTOP:
            sp.run(['desktop-file-validate', staged], check=True)
        else:
            sp.run(['bash', '-n', staged], check=True)
        os.link(staged, path)


def install(core, args):
    marker = core.STATE.parent / 'installation.json'
    reserved = [core.LAUNCH, core.PREFIX, DESKTOP, marker, core.STATE/'current', core.STATE/'ready']
    for path in reserved:
        free(path)
    entry = desktop(core.LAUNCH)
    font = inspect_env(core, args)
    dpi = args.dpi if args.dpi is not None else screen_dpi()
    core.require(96 <= dpi <= 288, 'DPI 범위는 96~288입니다.')
    print(f'Wine {core.VERSION}, {font}, {dpi} DPI')
    core.PREFIX.parent.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'), dir=core.STATE))
    print('설치 기록', run)
    with tempfile.TemporaryDirectory(dir=core.PREFIX.parent, prefix='.kakao-setup-') as tmp:
        setup = Path(tmp) / 'KakaoTalk_Setup.exe'
        digest = installer_file(core, args, setup)
        prefix = Path(tmp) / 'prefix'
        runner, pkg, version, source = core.prepare_runner(args, run)
        made = []
        try:
            app = configure(core, runner, prefix, setup, dpi, font, args.silent)
            # Copied along with the prefix on rollback. A different Wine
            # installation at the same path must never be archived by mistake.
            with (prefix/'.kakaotalk-install').open('x') as proof:
                proof.write(run.name)
            text = render(core, runner, app)
            core.launcher_info(text, upgraded=True)
            for path in reserved:
                free(path)
            core.write(run/'initial', text, 0o700)
            core.record(run/'install.json', dict(package=pkg, source_sha256=source, installer=digest,
                                                 dpi=dpi, font=font, initial=core.sha(run/'initial')))
            sp.run(['mv', '-T', '--no-clobber', prefix, core.PREFIX], check=True)
            core.require(not prefix.exists(), '기존 prefix를 보존합니다.')
            try:
                new_file(core.LAUNCH, text, 0o755)
                made.append(core.LAUNCH)
                new_file(DESKTOP, entry, 0o644)
                made.append(DESKTOP)
                core.record(marker, dict(first=run.name, desktop=core.sha(DESKTOP)))
            except BaseException:
                for name in reversed(made):
                    name.unlink(missing_ok=True)
                core.PREFIX.rename(prefix)
                raise
        except BaseException:
            if runner.stat().st_dev == run.stat().st_dev:
                runner.rename(run/'failed-runner')
            raise
    print('설치 완료. 애플리케이션 메뉴에서 카카오톡 (Wine)을 실행하세요.')


def manage(core, args):
    if args.command == 'doctor':
        diagnostics(core)
        return
    maintenance_mode = args.command in ('clean', 'uninstall')
    for path in (core.STATE, core.OPT):
        core.require(path.resolve() == path, '설치 경로의 심볼릭 링크를 확인하세요.')
        if not maintenance_mode:
            path.mkdir(parents=True, exist_ok=True)
    lockfile = core.STATE/'lock'
    core.require(lockfile.resolve() == lockfile, '잠금 파일 경로를 확인하세요.')
    # Read-only previews must not even create a lock file.
    if maintenance_mode and not lockfile.exists():
        core.require(not core.STATE.exists(), '기존 설치의 잠금 파일을 확인하세요.')
        core.require(args.command == 'clean' or args.remove_runners or args.purge,
                     '설치 기록을 찾을 수 없습니다.')
        import cleanup
        cleanup.manage(core, args, [])
        return
    with lockfile.open('rb' if maintenance_mode else 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        import transition
        transition.guard(core)
        if args.command == 'install':
            install(core, args)
        else:
            maintenance(core, args)


def remembered_launcher(core, marker):
    first = marker['first']
    core.require(re.fullmatch(r'\d{8}-\d{6}-[\w-]+', first), '설치 이력 오류')
    if (core.STATE/'current').exists():
        run = core.find_run('current')
        file = run/'after'
        record = run/'build.json'
    else:
        run = core.STATE/first
        file = run/'initial'
        record = run/'install.json'
    core.require(run.resolve() == run and core.sha(file) == json.loads(record.read_text())[file.name],
                 '실행기 백업 확인 실패')
    text = file.read_text()
    return text, core.launcher_info(text)[0]


def diagnostics(core):
    import deps
    missing = [cmd for cmd in TOOLS + deps.optional_commands(False, False, False) if not shutil.which(cmd)]
    print('필수 명령', ', '.join(missing) if missing else 'OK')
    print('한글 글꼴', font_name() if shutil.which('fc-list') else '미확인')
    print('X11 디스플레이', '있음' if os.getenv('DISPLAY') else '없음')
    print('Fcitx5', '설치됨' if shutil.which('fcitx5') else '미감지')
    if shutil.which("fc-list"):
        fonts = core.output("fc-list", ":", "family")
        for name in ("Noto Color Emoji", "DejaVu Sans"):
            print(name, "OK" if name in fonts else "없음")
    if not core.LAUNCH.is_file():
        print('실행기 없음')
        return
    root, _ = core.launcher_info(core.LAUNCH.read_text())
    print('전용 Wine 무결성 OK')
    if os.getenv("DISPLAY") and (root/"bin/kakao-touch-device").is_file():
        found = sp.run([root/"bin/kakao-touch-device"], timeout=3).returncode == 0
        print("터치스크린", "감지" if found else "미감지")
    print('전용 Wine', core.output(root/'bin/wine', '--version').strip())
    core.require((core.PREFIX/'system.reg').is_file(), 'prefix 확인 실패')
    app_path(core.PREFIX)
    print('카카오톡 설치 확인 OK')
    print('바로가기', '있음' if DESKTOP.is_file() else '없음')


def maintenance(core, args):
    marker = core.STATE.parent / 'installation.json'
    import cleanup
    if args.command == 'clean' or (not os.path.lexists(marker) and
            (getattr(args, 'purge', False) or getattr(args, 'remove_runners', False))):
        cleanup.manage(core, args, [])
        return
    core.require(marker.is_file() and marker.resolve() == marker, '이 도구로 신규 설치한 환경에서만 가능합니다.')
    data = json.loads(marker.read_text())
    text, runner = remembered_launcher(core, data)
    core.idle(runner)
    if getattr(args, 'archive_damaged', False):
        core.require(args.command == 'uninstall' and (args.yes or args.dry_run), '보관 동의를 확인하세요.')
        users = core.PREFIX/'drive_c/users'
        reg = core.PREFIX/'system.reg'
        core.require(core.PREFIX.resolve() == core.PREFIX and users.resolve() == users and users.is_dir()
                     and reg.resolve() == reg and reg.is_file() and core.PREFIX.stat().st_uid == os.getuid(),
                     '기존 전용 프리픽스 확인 실패. 백업을 보존하세요.')
        proof = core.PREFIX/'.kakaotalk-install'
        core.require(proof.resolve() == proof and proof.is_file() and proof.read_text() == data['first'],
                     '전용 설치 표식이 없습니다. 기존 프리픽스를 보존하고 수동으로 확인하세요.')
        core.require(not list(users.glob('*/' + PROGRAM)),
                     '실행 파일이 남아 있습니다. 일반 설치 해제를 사용하세요.')
        core.require(not (core.STATE/'ready').exists(), '대기 상태를 먼저 확인하고 cancel을 실행하세요.')
    else:
        app_path(core.PREFIX)
    entry = desktop(core.LAUNCH)
    for file, value in ((core.LAUNCH, text), (DESKTOP, entry)):
        if file.exists() or file.is_symlink():
            core.require(file.resolve() == file and file.is_file() and file.read_text() == value,
                         '수정된 파일을 보존합니다. ' + file.name)
    if args.command == 'repair':
        for path, content, mode in [(core.LAUNCH, text, 0o755), (DESKTOP, entry, 0o644)]:
            if not path.exists():
                new_file(path, content, mode)
        print('실행기 및 바로가기 확인 완료')
        return
    core.require(args.command == 'uninstall' and (args.yes or args.dry_run),
                 '설치를 보관하고 실행기를 해제하려면 uninstall --yes를 사용하세요.')
    paths = [core.LAUNCH, DESKTOP, core.PREFIX, marker, core.STATE/'current', core.STATE/'ready']
    cleanup.manage(core, args, [path for path in paths if os.path.lexists(path)])


def archive(core, paths):
    saved = Path(tempfile.mkdtemp(dir=core.STATE.parent, prefix='uninstalled-'))
    moved = []
    try:
        for path in paths:
            if path.exists():
                core.require(path.resolve() == path, '심볼릭 링크를 보존합니다.')
                path.rename(saved/path.name)
                moved.append(path)
    except BaseException:
        for path in reversed(moved):
            (saved/path.name).rename(path)
        raise
    return saved
