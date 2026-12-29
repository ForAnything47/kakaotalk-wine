# SPDX-License-Identifier: MIT
"""Plan first, then remove only verified, per-user installation artifacts."""
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

import installer
import inventory
import transition
import upgrade

RUN = re.compile(r'\d{8}-\d{6}-[A-Za-z0-9_-]+')
LOGS = set('build.log smoke.log session.log menu.trace restore.trace import.json'.split())
RECORDS = set('initial install.json before after build.json previous activated-ready rollback-ready tool.json'.split())
RECORDS.add(transition.ROLLBACK_RECORD)
exists = os.path.lexists


def check(ok, path):
    if not ok:
        raise RuntimeError(f'소유 또는 사용 상태를 확인할 수 없어 정리를 중단합니다. {path}')


def owned(path):
    check(path.resolve() == path and path.stat().st_uid == os.getuid(), path)


def read(path):
    owned(path)
    check(path.is_file(), path)
    return path.read_text()


def runs(state):
    for run in sorted(state.glob('*')):
        if RUN.fullmatch(run.name):
            owned(run)
            check(run.is_dir(), run)
            yield run


def protected(core):
    """Keep the active chain all the way back to the first install, plus pending."""
    state = core.STATE
    keep = set()
    marker = state.parent/'installation.json'
    core.require(exists(marker), '설치 해제 후에는 uninstall --remove-runners --dry-run으로 확인하세요.')
    expected, root = installer.remembered_launcher(core, json.loads(read(marker)))
    check(read(core.LAUNCH) == expected, core.LAUNCH)
    keep.add(root)

    def protect(run):
        info = json.loads(read(run/'build.json'))
        for key in ('before', 'after'):
            text = read(run/key)
            check(core.sha(run/key) == info[key], run/key)
            keep.add(core.launcher_info(text)[0])

    if exists(state/'ready'):
        protect(core.find_run('ready'))
    if exists(state/'current'):
        run = core.find_run('current')
        seen = set()
        while True:
            check(run not in seen, run)
            seen.add(run)
            protect(run)
            previous = read(run/'previous')
            if not previous:
                break
            check(RUN.fullmatch(previous), run)
            run = state/previous
    return keep


def check_runner(core, root):
    owned(root)
    # Never run binaries during removal. Check all files, including the embedded kit.
    kit = root/core.SOURCE
    inventory.verify(kit, previous=True)
    manifest = read(root/core.MANIFEST).splitlines()
    files = {line[66:] for line in manifest}
    aliases = {'bin/'+name for name in core.ALIASES}
    check(set(core.PATHS) | {'release.json'} <= files, root)
    for name in aliases:
        check((root/name).readlink() == Path('wine'), root/name)
    actual = set()
    for path in root.rglob('*'):
        name = str(path.relative_to(root))
        if path.is_symlink():
            check(name in aliases, path)
        elif not path.is_dir() and not path.is_relative_to(kit) and name != core.MANIFEST:
            check(path.is_file(), path)
            actual.add(name)
    check(actual == files, root)
    subprocess.run(['sha256sum','--check','--strict','--quiet',core.MANIFEST], cwd=root, check=True)


def runner_targets(core, jobs, old, temporary_only):
    keep = protected(core) if old else set()
    for run in jobs:
        failed = run/'failed-runner'
        if exists(failed):
            check_runner(core, failed)
            yield failed
        if temporary_only:
            continue
        for record, key in [('install.json','initial'), ('build.json','after')]:
            if not exists(run/record):
                continue
            info = json.loads(read(run/record))
            check(re.fullmatch(r'[A-Za-z0-9_.+-]+', info['package']), run)
            root = core.OPT/('kakaotalk-wine-'+info['package']+'-'+run.name)
            if not exists(root) or root in keep:
                continue
            text = read(run/key)
            check(core.sha(run/key) == info[key] and core.RUNTIME.findall(text) == [root.name], run)
            check_runner(core, root)
            check(text.count("'"+core.sha(root/core.MANIFEST)+"'")==1, root)
            yield root


def prefix(path, firsts):
    owned(path)
    owned(path/'system.reg')
    check(read(path/'.kakaotalk-install') in firsts and (path/'system.reg').is_file(), path)


def purge_targets(core, jobs, active, rollback_records):
    """Validate all archives and history before allowing any permanent removal."""
    state = core.STATE
    kit = upgrade.installed(core)
    link = core.HOME/'.local/bin/kakaotalk-wine-update'
    check(link.parent.resolve() == link.parent and kit == core.BASE, link)
    firsts = {r.name for r in jobs if (r/'install.json').is_file() and
              json.loads(read(r/'install.json'))['initial'] == core.sha(r/'initial')}
    if active:
        first = json.loads(read(state.parent/'installation.json'))['first']
        check(first in firsts, core.PREFIX)
        prefix(core.PREFIX, {first})
        yield from (p for p in active if not p.is_relative_to(state.parent))
    if state.parent.exists():
        for item in state.parent.iterdir():
            if item == state or item in active:
                continue
            owned(item)
            check(re.fullmatch(r'uninstalled-[\w-]+', item.name), item)
            first = json.loads(read(item/'installation.json'))['first']
            check(first in firsts, item)
            prefix(item/'kakaotalk', {first})
            print('포함된 이전 설치', item)
            for p in item.iterdir():
                if p.name != 'kakaotalk':
                    check(p.name in ('installation.json','current','ready',core.LAUNCH.name,installer.DESKTOP.name)
                          and p.is_file() and not p.is_symlink(), p)
    for item in state.glob('*'):
        if item not in jobs:
            check(item.name in ('lock','current','ready','tool-only') and item.is_file()
                  and not item.is_symlink(), item)
    for run in jobs:
        for item in run.iterdir():
            owned(item)
            if item.name == 'failed-runner':
                continue  # Already verified by runner_targets.
            if item.name == 'prefix.before' or item.name.startswith('.kakao-copy-'):
                prefix(item, firsts)
                print('포함된 백업', item)
            elif item.name.startswith('interrupted-'):
                check(list(item.iterdir()) == [item/'prefix.before'], item)
                prefix(item/'prefix.before', firsts)
            else:
                check(item.is_file() and item.name in LOGS | RECORDS, item)
        backup = upgrade.backup(kit, run)
        if exists(backup):
            info = json.loads(read(run/('tool.json' if exists(run/'tool.json') else 'build.json')))
            inventory.verify(backup, previous=True)
            check(core.sha(backup/'SHA256SUMS') in (info['kit'],info['previous_tool']), backup)
            yield backup
        record = run/transition.ROLLBACK_RECORD
        if exists(record):
            info = json.loads(read(record))
            check(isinstance(info, dict) and transition.backup_name(run, info.get('name')), record)
            saved = core.PREFIX.parent/info['name']
            if not exists(saved) or transition.backup_record(saved) != info:
                continue  # Moved, replaced or modified. Never guess from the name.
            check((run/'build.json').is_file() and (run/'prefix.before').is_dir(), saved)
            prefix(saved, firsts)
            rollback_records[saved] = info
            yield saved
    if state.parent.exists():
        yield state.parent
    yield link
    yield kit


def size(path):
    # GNU du skips symlink targets and counts hard links once within each tree.
    return int(subprocess.check_output(['du','-sb','--',path]).split(b'\t')[0])


def manage(core, args, active):
    purge = getattr(args, 'purge', False)
    remove = getattr(args, 'remove_runners', False)
    old = getattr(args, 'old', False)
    dry = getattr(args, 'dry_run', False)
    for path in active:
        owned(path)
        if path in (core.STATE/'current', core.STATE/'ready'):
            check(path.is_file() and RUN.fullmatch(read(path)), path)
    if not active and (purge or remove):
        for path in (core.LAUNCH, installer.DESKTOP, core.PREFIX, core.STATE/'current',
                     core.STATE/'ready', core.STATE.parent/'installation.json'):
            check(not exists(path), path)
    jobs = list(runs(core.STATE)) if (args.command == "clean" or remove or purge) else []
    targets = []
    if args.command == 'clean' or purge or remove:
        targets = list(runner_targets(core, jobs, old, not (old or purge or remove)))
    runners = targets.copy()
    rollback_records = {}
    if purge:
        targets = [p for p in targets if not p.is_relative_to(core.STATE)]
        targets.extend(purge_targets(core, jobs, active, rollback_records))
        print('영구 삭제 대상에 개인 데이터, 이전 설치와 원복 백업이 포함됩니다.')
    elif remove:
        print('러너 제거 후 기존 전환 기록으로 바로 원복할 수 없습니다.')
    if args.command == 'clean' or remove or purge:
        core.idle()
    for root in runners:
        core.idle(root)
    # A bind mount may point outside the installation even on the same filesystem.
    mounts = [Path(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1],8)), line.split()[4]))
              for line in Path('/proc/self/mountinfo').read_text().splitlines()]
    verified = {}
    total = 0
    for path in targets:
        if path != core.HOME/'.local/bin/kakaotalk-wine-update':
            owned(path)
        check(not any(m.is_relative_to(path) for m in mounts), path)
        verified[path] = path.lstat()
        count = size(path)
        total += count
        print('삭제', path, f'({count:,} B)')
    if not purge:
        for path in active:
            print('보관', path)
    print(f'삭제 대상 합계 {total:,} B ({total / 1024**2:.1f} MiB)')
    if dry:
        print('미리보기 완료. 파일 변경 없음')
        return
    # Detach the app before removing any runner. A failure during runner
    # removal must leave the prefix in the archive, not an unusable live install.
    if active:
        saved = installer.archive(core, active)
        if not purge:
            print('설치 해제 완료. 사용자 데이터 보관', saved)
    for path, original in verified.items():
        if path in active:
            continue  # Now in the validated state directory, removed last.
        check(os.path.samestat(original, path.lstat()), path)
        if path in rollback_records:
            check(transition.backup_record(path) == rollback_records[path], path)
        if stat.S_ISDIR(original.st_mode):
            shutil.rmtree(path)
        else:
            path.unlink()
    if purge:
        print('완전 삭제 완료')
    elif verified:
        print('정리 완료')
