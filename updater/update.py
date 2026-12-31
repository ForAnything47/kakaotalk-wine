#!/usr/bin/python3 -I
# SPDX-License-Identifier: MIT
"""Manage independently built Wine releases for KakaoTalk."""
import argparse
import fcntl
import tarfile
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time

BASE = Path(__file__).resolve().parent
HOME = Path.home()
OPT = HOME / '.local/opt'
STATE = HOME / '.local/state/kakaotalk-runner/updates'
PREFIX = HOME / '.local/share/wineprefixes/kakaotalk'
LAUNCH = HOME / '.local/bin/kakaotalk-wine'
VERSION = '11.23'
PIN = {'11.23': '8e44c3759cf8eaf123f18b447c42afa198ffa674033408717f65f54e2ad177a6'}
ALIASES = 'msidb msiexec notepad regedit regsvr32 wineboot winecfg wineconsole winedbg winefile winemine winepath'.split()
FLAGS = 'QT_TOOLTIP_ALPHA DWRITE_CBDT_PNG CLIPBOARD_DIB_PNG QT_NOTIFICATION_ALPHA KWIN_RESTORE KWIN_KEEP_GL_SIZE KWIN_TRAY_MENU KWIN_TRAY_TIME KWIN_RESYNC QT_MENU_NOFOCUS'.split()
RUNTIME = re.compile(r'^runtime="\$HOME/\.local/opt/(kakaotalk-wine-[\w.+-]+)"$', re.M)
MANIFEST = 'runtime.sha256'
TOUCH_PROBE = """unset WINE_KAKAO_DIRECT_TOUCH
if /usr/bin/timeout -k 1s 2s "$runtime/bin/kakao-touch-device"; then
    export WINE_KAKAO_DIRECT_TOUCH=1
fi
"""
SOURCE = 'source/patch-kit'
PATHS = ['bin/wine', 'bin/wineserver','lib/wine/x86_64-unix/wine',
         'lib/wine/x86_64-unix/wine-preloader','share/wine/nls/locale.nls']
MODULES = [f'{arch}-windows/{name}' for arch in ('x86_64','i386')
           for name in ('user32.dll','explorer.exe','dwrite.dll')]

def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def output(*cmd):
    return sp.check_output(cmd, text=True).strip()

def write(path, text, mode=0o600):
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as f:
            f.write(text)
            os.fchmod(fd, mode)
            f.flush()
            os.fsync(fd)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)

def record(path, content):
    write(path, json.dumps(content, ensure_ascii=False, indent=2)+'\n')

def checked_kit(folder):
    sp.run(['sha256sum','--check','--strict','--quiet','SHA256SUMS'], cwd=folder, check=True)

def check_series():
    sp.run(['/usr/bin/python3', '-I', BASE/'patchset.py'], check=True)

def launcher_info(txt, *, upgraded=False):
    matches = RUNTIME.findall(txt)
    require(len(matches)==1, '전용 실행기의 runtime 경로 형식이 변경되었습니다.')
    root = OPT / matches[0]
    require(root.resolve()==root and root.is_dir(), f'전용 러너 경로 확인 실패 {root}')
    digest = sha(root/MANIFEST)
    require(txt.count("'"+digest+"'")==1, '실행기와 러너 무결성 목록이 다릅니다.')
    # Allow both earlier launcher formats, and retain them verbatim for rollback.
    optional = ('KWIN_TRAY_TIME','KWIN_RESYNC','QT_MENU_NOFOCUS')
    for key in FLAGS:
        var = 'WINE_'+key
        if key in optional and not upgraded and var not in txt:
            continue
        require(len(re.findall(r'\b'+var+r'=', txt)) == 1 and
                re.search(r'^export (?:\w+=1 )*'+var+r'=1(?: |$)', txt, re.M),
                '실행기 패치 옵션 확인 실패 '+var)
    if any('WINE_'+key not in txt for key in optional):
        require(txt.splitlines().count('cd "$app"')==1, '실행기 옵션 추가 위치 확인 실패')
    require('WINEPREFIX="$HOME/.local/share/wineprefixes/kakaotalk"' in txt, '전용 prefix 경로가 바뀌었습니다.')
    if upgraded or 'WINE_KAKAO_DIRECT_TOUCH' in txt or (root/'bin/kakao-touch-device').exists():
        require(txt.count(TOUCH_PROBE)==1 and txt.count('WINE_KAKAO_DIRECT_TOUCH')==2,
                '터치 장치 감지 코드 확인 실패')
        helper = root/'bin/kakao-touch-device'
        require(helper.resolve()==helper and helper.is_file() and os.access(helper,os.X_OK)
                and sha(helper)+'  bin/kakao-touch-device' in (root/MANIFEST).read_text().splitlines(),
                '터치 장치 검사 파일 확인 실패')
    for a in ALIASES:
        require(os.readlink(root/'bin'/a)=='wine', f'비정상 별칭 {a}')
    for path in PATHS:
        require((root/path).is_file() and (root/path).resolve()==root/path, f'파일 확인 실패 {path}')
    sp.run(['sha256sum','--check','--strict','--quiet',MANIFEST], cwd=root, check=True)
    return root, digest

def idle(root=None):
    # Check both prefix users and the selected runtime, including wineserver.
    marker = os.fsencode('WINEPREFIX='+str(PREFIX))
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid!=os.getuid():
                continue
            exe = os.readlink(proc/'exe')
            if (root and exe.startswith(str(root)+'/')) or marker in (proc/'environ').read_bytes().split(b'\0'):
                raise RuntimeError(f'전용 Wine 사용 중 (PID {proc.name}). 트레이에서 완전히 종료한 후 다시 실행하세요.')
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue

def source(args, ver, work):
    file = work/'wine.tar.gz'
    if args.archive:
        shutil.copyfile(args.archive, file)
    else:
        url = f'https://codeload.github.com/wine-mirror/wine/tar.gz/refs/tags/wine-{ver}'
        require(shutil.which('curl'), 'Wine 다운로드에는 curl이 필요합니다. 로컬 원본은 --archive로 지정하세요.')
        print('Wine 소스 다운로드',url)
        sp.run(['curl','-q','--proto','=https','-fLSs','--retry','2','--max-time','600',url,'-o',file], check=True)
    digest = sha(file)
    print('소스 SHA-256',digest)
    for expected in (PIN.get(ver),args.sha256):
        if expected:
            require(digest==expected.lower(), '소스 SHA-256 불일치')
    return digest

def compile_wine(work, jobs, log, opt=2, sysroot=None):
    print('격리 환경에서 Wine 전체 빌드 중', log)
    with log.open('w') as f:
        code = sp.run(['bash', BASE/'isolate.sh', work/'wine.tar.gz', work, str(jobs), str(opt),
                       str(sysroot) if sysroot else ""],
                      stdout=f, stderr=sp.STDOUT).returncode
    require(not code, f'Wine 빌드 실패. 상세 기록 {log}')

def user32_exports(path):
    try:
        import pefile
    except ImportError:
        raise RuntimeError("USER32 내보내기 검증에 python-pefile이 필요합니다.") from None
    with pefile.PE(str(path), fast_load=True) as pe:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXPORT']])
        require(hasattr(pe, 'DIRECTORY_ENTRY_EXPORT'), f'USER32 내보내기 정보 없음 {path}')
        return {e.ordinal:e.name for e in pe.DIRECTORY_ENTRY_EXPORT.symbols}

def check_modules(root):
    for name in MODULES:
        path = root/'lib/wine'/name
        if name.endswith('/explorer.exe'):
            require('WINE_KWIN_TRAY_TIME'.encode('utf-16le') in path.read_bytes(), f'Explorer 패치 누락 {name}')
        if name.endswith('/user32.dll'):
            require(b'SkipPointerFrameMessages' in path.read_bytes(), f'포인터 프레임 API 누락 {name}')
        if name.endswith('/dwrite.dll'):
            require('WINE_DWRITE_CBDT_PNG'.encode('utf-16le') in path.read_bytes(), f'DirectWrite 패치 누락 {name}')
    unix = root/'lib/wine/x86_64-unix'
    data = (unix/'winex11.so').read_bytes()
    for key in FLAGS:
        if key!='DWRITE_CBDT_PNG':
            require(('WINE_'+key).encode() in data, '드라이버 옵션 누락 '+key)
    input_driver = (unix/'win32u.so').read_bytes()
    require(b'WINE_KWIN_TRAY_TIME' in input_driver and b'tray input credit hwnd' in input_driver,
            '트레이 포커스 패치 누락 win32u.so')
    require(b'WINE_KAKAO_DIRECT_TOUCH' in input_driver, '터치 장치 인식 패치 누락')
    require(b'armed KWin restore check' in data and b'dispatching KWin restore timer' in input_driver,
            '빠른 복원 재확인 패치 누락 winex11.so 또는 win32u.so')
    for so in ['winex11.so','dwrite.so','win32u.so','ntdll.so','wine',root/'bin/wine',
               root/'bin/wineserver',root/'bin/kakao-touch-device']:
        deps = output('env','LD_LIBRARY_PATH='+str(unix),'ldd',unix/so)
        require('not found' not in deps and '/usr/lib/wine/' not in deps, deps)

def smoke(work, root, run):
    test = work/'test'
    test.mkdir(exist_ok=True)
    (test/'passed').unlink(missing_ok=True)
    for exe in ['visual.exe','files.exe','menu.exe','KakaoTalkUI.exe','sweep-x86_64.exe','sweep-i386.exe','touch-x86_64.exe','touch-i386.exe','metrics-i386.exe','metrics-x86_64.exe']:
        shutil.copy(work/exe,test)
    with (run/'smoke.log').open('w') as f:
        try:
            sp.run(['bash',BASE/'smoke.sh',root,test], stdout=f, stderr=sp.STDOUT, check=True)
        finally:
            for name in ['session.log','menu.trace','restore.trace']:
                if (test/name).is_file():
                    shutil.copyfile(test/name,run/name)
    print((run/'session.log').read_text().strip())

def prepare_runner(args, run, old=None):
    import runner
    return runner.prepare(sys.modules[__name__], args, run, old)

def build(args, run, old, root, old_hash, previous_tool=None):
    new, pkg, ver, digest = prepare_runner(args, run, old)
    fresh = old.replace('/'+root.name+'"','/'+new.name+'"').replace(old_hash,sha(new/MANIFEST))
    # Upgrade only the old stock override. Preserve custom launcher settings.
    fresh = fresh.replace('export WINEDLLOVERRIDES="winemenubuilder.exe=" WINEDEBUG=-all',
                          'export WINEDLLOVERRIDES="winemenubuilder.exe=;mscoree=;mshtml=" WINEDEBUG=-all')
    for var in ['WINE_KWIN_TRAY_TIME','WINE_KWIN_RESYNC','WINE_QT_MENU_NOFOCUS']:
        if var not in fresh:
            fresh = fresh.replace('\ncd "$app"\n', f'\nexport {var}=1\ncd "$app"\n')
    if 'WINE_KAKAO_DIRECT_TOUCH' not in fresh:
        require(fresh.splitlines().count('cd "$app"')==1, '장치 감지 위치 확인 실패')
        fresh = fresh.replace('\ncd "$app"\n', '\n'+TOUCH_PROBE+'cd "$app"\n')
    if previous_tool:
        import installer
        relative = installer.app_path(PREFIX).parent.relative_to(PREFIX)
        fresh = installer.render(sys.modules[__name__],new,relative)
    write(run/'before',old,0o700)
    write(run/'after',fresh,0o700)
    sp.run(['bash','-n',run/'after'],check=True)
    require(launcher_info(fresh, upgraded=True)[0]==new,'새 러너 경로 확인 실패')
    record(run/'build.json',dict(package=pkg, version=ver, source_sha256=digest,
           before=sha(run/'before'),after=sha(run/'after'),kit=sha(kit_path(new)),previous_tool=previous_tool))
    if not previous_tool:
        write(STATE/'ready',run.name)
    print('검증 완료',new)

def kit_path(root):
    return root/SOURCE/'SHA256SUMS'

def find_run(key):
    name = STATE/key
    require(name.is_file(),f'{key} 기록이 없습니다.')
    value = name.read_text()
    require(re.fullmatch(r'\d{8}-\d{6}-[A-Za-z0-9_-]+',value),'실행 기록 이름 오류')
    run=STATE/value
    require(run.resolve()==run, '실행 기록 경로 오류')
    return run

def exchange(first, second):
    """Atomic directory exchange, including systems without mv --exchange."""
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    require(hasattr(libc, 'renameat2'), '원자적 원복에 renameat2가 필요합니다.')
    if libc.renameat2(-100, os.fsencode(first), -100, os.fsencode(second), 2):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))

def pending():
    """Read-only diagnosis. Only a record matching this installation can activate."""
    import transition
    if transition.active(sys.modules[__name__]):
        return None, '미완료 전환. 앱을 닫고 recover를 실행하세요.'
    if not (STATE/'ready').exists():
        return None, '없음'
    run = find_run('ready')
    if (run/'prefix.before').exists():
        return run, '중단된 전환 기록'
    if (run/'before').read_text() != LAUNCH.read_text():
        return run, '기준 실행기 변경'
    info = json.loads((run/'build.json').read_text())
    if info.get('previous_tool') or info['version'] != VERSION or info['kit'] != sha(BASE/'SHA256SUMS'):
        return run, '도구 또는 버전 변경'
    for name in ('before', 'after'):
        require(sha(run/name) == info[name], '대기 기록 손상 '+name)
    root = launcher_info((run/'after').read_text())[0]
    require(sha(kit_path(root)) == info['kit'], '대기 러너의 도구 불일치')
    checked_kit(root/SOURCE)
    return run, '전환 가능'


def resolve_pending(action):
    # Called under the updater lock. Do not guess which prefix is authoritative.
    import transition
    core = sys.modules[__name__]
    if transition.active(core):
        require(action == 'recover', '미완료 전환을 먼저 복구하세요.')
        transition.recover(core)
        return
    import installer
    marker = STATE.parent/'installation.json'
    text, root = installer.remembered_launcher(sys.modules[__name__], json.loads(marker.read_text()))
    require(LAUNCH.read_text() == text and sha(kit_path(root)) == sha(BASE/'SHA256SUMS'),
            '현재 설치와 기록이 다릅니다. 자동 변경 없이 중단합니다.')
    idle(root)
    require(PREFIX.resolve()==PREFIX and (PREFIX/'system.reg').is_file(), '현재 prefix를 확인하세요.')
    if action == 'cancel':
        require((STATE/'ready').exists(), '취소할 대기 기록이 없습니다.')
        run = find_run('ready')
    else:
        installer.app_path(PREFIX)
        run, reason = pending()
        print('대기 상태', reason)
        if not run or reason == '전환 가능':
            print('변경 없음')
            return
    # Preserve every run, snapshot and runner. Remove only the pending pointer.
    (STATE/'ready').unlink()
    print('전환 대기 해제. 러너와 작업 기록 보존', run)


def switch(rollback=False,restore=False,upgrade_run=None):
    import transition
    core = sys.modules[__name__]
    transition.guard(core)
    run=upgrade_run or find_run('current' if rollback else 'ready')
    info=json.loads((run/'build.json').read_text())
    for name in ['before','after']:
        require(sha(run/name)==info[name], f'실행기 기록 손상 {name}')
    before,after=(run/'before').read_text(),(run/'after').read_text()
    original, target=(after,before) if rollback else (before,after)
    require(LAUNCH.read_text()==original,'빌드 이후 실행기가 바뀌었습니다. 현재 상태를 확인하세요.')
    old=launcher_info(original)[0]
    new=launcher_info(target)[0]
    idle(old)
    idle(new)
    require(PREFIX.resolve()==PREFIX and (PREFIX/'system.reg').is_file(), '기존 카카오톡 prefix 확인 실패')
    snapshot=run/'prefix.before'
    if not rollback:
        require(info['version'] == VERSION, '러너 버전이 다릅니다. 다시 준비하세요.')
        require(sha(kit_path(new))==info['kit']==sha(BASE/'SHA256SUMS'), '패치 묶음 변경. 다시 빌드하세요.')
        checked_kit(new/SOURCE)
        require(not snapshot.exists() and not snapshot.is_symlink(),
                '이미 전환을 진행한 기록입니다. status와 recover를 확인하세요.')
        previous=(STATE/'current').read_text() if (STATE/'current').exists() else ''
        write(run/'previous',previous)
    else:
        require((snapshot/'system.reg').is_file(), '이전 prefix 백업 확인 실패')
        previous=(run/'previous').read_text()
        if not restore:
            for name in ['system.reg','user.reg','userdef.reg','.update-timestamp']:
                a,b=PREFIX/name,snapshot/name
                if a.exists()!=b.exists() or (a.exists() and sha(a)!=sha(b)):
                    raise RuntimeError('prefix가 변경됐습니다. 백업 시점 복원을 원할 때만 rollback --restore-prefix 를 사용하세요.')

    # Never put a directory that might contain user data in an auto-cleaning context.
    staged = None
    if restore or not rollback:
        source = snapshot if restore else PREFIX
        parent = PREFIX.parent if restore else run
        label = 'kakaotalk-before-rollback-'+run.name+'-' if restore else '.kakao-copy-'
        staged = Path(tempfile.mkdtemp(dir=parent, prefix=label))
        try:
            sp.run(['cp','-aT','--reflink=auto',source,staged],check=True)
            require(sha(staged/'system.reg') == sha(source/'system.reg'), '백업 중 prefix가 변경되었습니다.')
        except BaseException:
            shutil.rmtree(staged)
            raise
    # After begin, only recover may undo a switch. An interrupted exchange
    # can leave the original user data at the path of the staged copy.
    saved = staged if restore else None
    try:
        idle(old)
        idle(new)
        require(LAUNCH.read_text()==original,'교체 직전 실행기가 변경되었습니다.')
        tx = transition.begin(core, run, rollback, staged, saved)
        if not rollback:
            staged.rename(snapshot)
        if info.get('previous_tool'):
            import upgrade
            upgrade.exchange_pair(core,run,info,rollback)
        if restore:
            exchange(saved, PREFIX)
        write(LAUNCH,target,0o755)
        require(LAUNCH.read_text()==target,'실행기 교체 실패')
        ready = STATE/'ready'
        if ready.exists():
            cleared_path = run/('rollback-ready' if rollback else 'activated-ready')
            require(not cleared_path.exists(), '이전 대기 기록을 확인하세요.')
            ready.rename(cleared_path)
        if rollback and not previous:
            (STATE/'current').unlink()
        else:
            write(STATE/'current',previous if rollback else run.name)
        transition.finish(core, run, tx)
    except BaseException:
        if transition.active(core):
            print('미완료 전환입니다. 카카오톡을 닫은 채 status → recover → status 순서로 확인하세요.', file=sys.stderr)
        raise
    if restore:
        print('원복 직전 prefix 보관',saved)
    print('원복 완료' if rollback else '전환 완료',new)
    print('기존 바로가기로 카카오톡을 실행하세요. 작업 기록',run)

def main():
    p=argparse.ArgumentParser(allow_abbrev=False, description='카카오톡 전용 Wine 패치 일괄 빌드 및 전환')
    p.add_argument('command',nargs='?',default='status',choices=['install','upgrade-tool','doctor','repair','uninstall','clean','cancel','recover','status','build','apply','activate','rollback'],
        help='install 최초 설치, doctor 환경 검사, repair 바로가기 복구, clean 임시 파일 정리, uninstall 설치 보관 후 해제, status 상태 확인, cancel 전환 대기 취소, recover 중단된 전환 복구 및 무효 대기 정리, build 별도 빌드, apply 빌드 및 전환, activate 검증본 전환, rollback 이전 러너 복구')
    p.add_argument('--version',help='지원 원본 버전 11.23')
    p.add_argument('--runner', type=Path, help='로컬 독립 러너 .tar.gz')
    p.add_argument('--runner-sha256', help='별도로 확인한 러너 SHA-256')
    p.add_argument('--signature', type=Path, help='러너의 분리 서명')
    p.add_argument('--public-key', type=Path, help='신뢰하는 서명자의 PEM 공개키')
    p.add_argument('--build-from-source', action='store_true', help='시스템 Wine 없이 전체 빌드')
    p.add_argument('--archive',type=Path,help='로컬 wine-mirror 태그 tar.gz')
    p.add_argument('--sha256',help='기대한 소스 SHA-256')
    p.add_argument('-j','--jobs',type=int,default=min(6,os.cpu_count() or 1))
    p.add_argument('--restore-prefix',action='store_true',help='rollback 시 백업 시점의 prefix도 복구하고 현재 데이터 별도 보관')
    p.add_argument('--installer',type=Path,help='로컬 KakaoTalk_Setup.exe')
    p.add_argument('--installer-sha256',help='별도로 검토한 로컬 설치 파일의 SHA-256')
    p.add_argument('--dpi',type=int,help='전용 화면 DPI (96~288, 기본값은 Xft 또는 96)')
    p.add_argument('--silent',action='store_true',help='자동 설치 요청 (설치기 자체 확인창이 표시될 수 있음)')
    p.add_argument('--yes',action='store_true',help='설치 해제 또는 지정한 영구 삭제에 동의')
    p.add_argument('--dry-run',action='store_true',help='clean 또는 uninstall 대상과 용량만 표시')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--old',action='store_true',help='clean 시 원복·대기·현재 사용 중인 러너를 제외한 이전 러너 정리')
    mode.add_argument('--remove-runners',action='store_true',help='설치 해제 후 전용 러너 제거, 데이터와 관리 도구 보존')
    mode.add_argument('--purge',action='store_true',help='모든 설치·보관 데이터, 러너와 관리 도구 영구 삭제')
    p.add_argument('--archive-damaged', action='store_true', help='실행 파일이 사라진 설치만 보관 (uninstall --yes 전용)')
    p.add_argument('--tool-only', action='store_true', help='설치가 중단되어 관리 도구만 남았을 때 갱신')
    p.add_argument('--undo-tool', action='store_true', help='--tool-only로 교체한 관리 도구 원복')
    args=p.parse_args()
    if (args.tool_only or args.undo_tool) and args.command!='upgrade-tool':
        p.error('관리 도구 교체 옵션은 upgrade-tool 전용입니다.')
    if args.undo_tool and not args.tool_only:
        p.error('--undo-tool에는 --tool-only가 필요합니다.')
    if args.command=='upgrade-tool':
        if args.tool_only and (args.runner or args.archive or args.build_from_source or args.version or args.sha256):
            p.error('--tool-only에는 러너 입력을 지정할 수 없습니다.')
        if not args.tool_only and not (args.runner or args.archive):
            p.error('새 관리 도구에 맞는 로컬 --runner 또는 --archive를 지정하세요.')
    if args.command != 'install' and (args.installer or args.installer_sha256 or args.dpi is not None or args.silent):
        p.error('설치 옵션은 install 전용입니다.')
    if args.installer_sha256 and not args.installer:
        p.error('--installer-sha256은 로컬 --installer와 함께 지정하세요.')
    if args.dry_run and (args.command not in ('clean','uninstall') or args.yes):
        p.error('--dry-run은 clean 또는 uninstall에서 --yes 없이 사용하세요.')
    if args.old and args.command != 'clean':
        p.error('--old는 clean 전용입니다.')
    if (args.purge or args.remove_runners or args.archive_damaged) and args.command != 'uninstall':
        p.error('설치 해제 옵션은 uninstall 전용입니다.')
    if args.archive_damaged and (args.purge or args.remove_runners):
        p.error('손상 설치는 먼저 --archive-damaged로 별도 보관하세요.')
    if args.command == 'uninstall' and not (args.yes or args.dry_run):
        p.error('먼저 --dry-run으로 확인하고 실행하려면 --yes를 지정하세요.')
    if args.yes and args.command != 'uninstall':
        p.error('--yes는 uninstall 전용입니다.')
    if args.restore_prefix and args.command!='rollback':
        p.error('--restore-prefix는 rollback 전용입니다.')
    if args.runner and (args.build_from_source or args.archive or args.sha256):
        p.error('러너와 소스 빌드 옵션을 함께 사용할 수 없습니다.')
    if (args.runner_sha256 or args.signature or args.public_key) and not args.runner:
        p.error('러너 검증 옵션에는 --runner가 필요합니다.')
    if bool(args.signature) != bool(args.public_key):
        p.error('공개키와 서명을 함께 지정하세요.')
    if args.runner and not (args.runner_sha256 or args.signature):
        p.error('신뢰한 --runner-sha256 또는 --signature와 --public-key를 지정하세요.')
    if args.version and args.version != VERSION:
        p.error('지원하지 않는 Wine 버전입니다.')
    if (args.version or args.archive or args.sha256 or args.runner or args.build_from_source) and args.command not in ('install','apply','build','upgrade-tool'):
        p.error('소스 옵션은 install, apply, build, upgrade-tool 전용입니다.')
    require(1<=args.jobs<=128,'병렬 빌드 개수는 1~128로 지정하세요.')
    require(os.getuid()!=0,'sudo 없이 일반 사용자로 실행하세요.')
    os.umask(0o077)
    os.environ['PATH']='/usr/bin'
    for key in ['WINEPREFIX','WINEARCH','WINESERVER','WINELOADER','WINEDLLPATH','LD_LIBRARY_PATH','LD_PRELOAD','BASH_ENV','TAR_OPTIONS','MAKEFLAGS']:
        os.environ.pop(key,None)
    sys.dont_write_bytecode=True
    sys.path.insert(0, str(BASE))
    if args.command=='upgrade-tool':
        import upgrade
        upgrade.run_upgrade(sys.modules[__name__],args)
        return
    if args.command in ('install','doctor','repair','clean','uninstall'):
        checked_kit(BASE)
        check_series()
        import installer
        installer.manage(sys.modules[__name__], args)
        return
    require(LAUNCH.is_file() and LAUNCH.resolve()==LAUNCH, f'실행기를 찾을 수 없습니다. {LAUNCH}')
    old=LAUNCH.read_text()
    if args.command=='status':
        import transition
        if transition.active(sys.modules[__name__]):
            print('미완료 전환 기록', transition.path(sys.modules[__name__]))
            print('앱을 완전히 닫고 recover를 실행하세요.')
            return
        checked_kit(BASE)
        check_series()
        active, _ = launcher_info(old)
        print('현재 러너',active)
        marker = STATE.parent/'installation.json'
        if marker.exists():
            import installer
            recorded = installer.remembered_launcher(sys.modules[__name__], json.loads(marker.read_text()))[0]
            require(old == recorded, '설치 기록과 실행기가 다릅니다. 실행기와 백업을 보존하세요.')
        print('실행기 및 파일 무결성 정상')
        meta = active/'release.json'
        if meta.exists():
            release = json.loads(meta.read_text())
            print('독립 Wine', release['wine'], release['revision'])
        if (STATE/'current').is_file():
            print('current',find_run('current'))
        try:
            run, reason = pending()
            print('대기 상태', reason, run or '')
        except (OSError, ValueError, RuntimeError, KeyError, sp.SubprocessError) as exc:
            print('대기 기록 확인 실패', exc)
            print('현재 설치를 확인한 뒤 cancel로 대기만 해제할 수 있습니다.')
            raise
        return
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    require(STATE.resolve()==STATE and OPT.resolve()==OPT,'업데이트 경로의 심볼릭 링크를 확인하세요.')
    with (STATE/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        import transition
        if args.command != 'recover':
            transition.guard(sys.modules[__name__])
        if args.command=='rollback':
            switch(True,args.restore_prefix)
            return
        checked_kit(BASE)
        check_series()
        if args.command in ('cancel','recover'):
            resolve_pending(args.command)
            return
        if args.command=='activate':
            switch()
            return
        root,old_hash=launcher_info(old)
        if args.command=='apply':
            idle(root)
        run=Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'),dir=STATE))
        print('작업 기록',run)
        build(args,run,old,root,old_hash)
        if args.command=='apply':
            switch()
        else:
            print('기존 러너 유지. 전환 명령  kakaotalk-wine-update activate')

if __name__=='__main__':
    try:
        sys.stdout.reconfigure(line_buffering=True)
        main()
    except (RuntimeError,OSError,ValueError,KeyError,tarfile.TarError,sp.SubprocessError) as e:
        print('중단 —',e,file=sys.stderr)
        sys.exit(1)
