# SPDX-License-Identifier: MIT
"""Explicit offline kit replacement. Keep its rollback in the runner transaction."""
from pathlib import Path
import fcntl
import json
import os
import subprocess
import tempfile
import time
import installer
import inventory


def installed(core):
    kit = core.HOME/'.local/share/kakaotalk-wine-update'
    link = core.HOME/'.local/bin/kakaotalk-wine-update'
    core.require(link.is_symlink() and link.readlink()==kit/'update.py' and
                 link.resolve()==kit/'update.py' and os.access(link,os.X_OK),
                 '기존 관리 도구 연결을 확인하세요.')
    inventory.verify(kit, previous=True)
    return kit


def backup(kit, run):
    return kit.parent/('.kakaotalk-tool-'+run.name)


def exchange_pair(core, run, info, rollback):
    kit = installed(core)
    saved = backup(kit, run)
    inventory.verify(saved, previous=True)
    expected = (info['previous_tool'],info['kit'])
    if rollback:
        expected = expected[::-1]
    core.require(tuple(core.sha(x/'SHA256SUMS') for x in (kit,saved)) == expected,
                 '관리 도구가 전환 기록과 다릅니다.')
    core.require(os.access(saved/'update.py',os.X_OK), '관리 도구 실행 권한을 확인하세요.')
    core.exchange(kit,saved)
    return kit,saved


def stage(core, kit, run):
    saved = backup(kit,run)
    installer.free(saved)
    with tempfile.TemporaryDirectory(dir=kit.parent) as temp:
        subprocess.run(['bash',core.BASE/'install.sh'],check=True,stdout=subprocess.DEVNULL,
                       env={'PATH':'/usr/bin','HOME':temp,'LANG':'C.UTF-8'})
        new = Path(temp)/'.local/share/kakaotalk-wine-update'
        inventory.verify(new)
        core.require(core.sha(new/'SHA256SUMS')==core.sha(core.BASE/'SHA256SUMS'),
                     '준비 중 관리 도구가 바뀌었습니다.')
        new.rename(saved)


def run_upgrade(core, args):
    inventory.verify(core.BASE)
    core.check_series()
    core.require(core.STATE.resolve()==core.STATE and core.OPT.resolve()==core.OPT,
                 '관리 경로의 심볼릭 링크를 확인하세요.')
    core.STATE.mkdir(parents=True,exist_ok=True)
    with (core.STATE/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        import transition
        transition.guard(core)
        kit = installed(core)
        previous = core.sha(kit/'SHA256SUMS')
        digest = core.sha(core.BASE/'SHA256SUMS')
        marker = core.STATE.parent/'installation.json'
        installer.free(core.STATE/'ready')
        if args.tool_only:
            # Recover an interrupted first install. No managed application may exist.
            for path in (core.LAUNCH, core.PREFIX, installer.DESKTOP, marker, core.STATE/'current'):
                installer.free(path)
            if args.undo_tool:
                run = core.find_run('tool-only')
                info = json.loads((run/'tool.json').read_text())
                exchange_pair(core,run,info,True)
                (core.STATE/'tool-only').unlink()
                print('관리 도구 원복 완료')
                return
        else:
            core.require(marker.is_file() and marker.resolve()==marker and
                         core.LAUNCH.resolve()==core.LAUNCH and core.LAUNCH.is_file(),
                         '독립 러너 신규 설치 이력이 필요합니다.')
            old, root = installer.remembered_launcher(core,json.loads(marker.read_text()))
            core.require(core.LAUNCH.read_text()==old and (root/'release.json').is_file()
                         and core.sha(core.kit_path(root))==previous,
                         '설치된 실행기 또는 관리 도구가 변경되었습니다.')
            core.idle(root)
            installer.app_path(core.PREFIX)
        core.require(previous!=digest, '이미 같은 관리 도구가 설치되어 있습니다.')
        run = Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'),dir=core.STATE))
        print('관리 도구 전환 기록',run)
        if args.tool_only:
            stage(core,kit,run)
            info = dict(previous_tool=previous,kit=digest)
            core.record(run/'tool.json',info)
            pair = exchange_pair(core,run,info,False)
            try:
                core.write(core.STATE/'tool-only',run.name)
            except BaseException:
                core.exchange(*pair)
                raise
            print('관리 도구 교체 완료. 설치를 다시 진행하세요.')
            return
        core.build(args,run,old,root,core.sha(root/core.MANIFEST),previous_tool=previous)
        stage(core,kit,run)
        core.switch(upgrade_run=run)
