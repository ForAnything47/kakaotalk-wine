# SPDX-License-Identifier: MIT
"""Reconcile an interrupted runner switch under the updater lock.

The atomic launcher replacement is the commit decision. Before it, undo
ancillary exchanges. After it, finish the pointer writes. Never infer a
prefix's identity from its contents, or delete a copy during recovery.
"""
import json
import os
from pathlib import Path
import re


ROLLBACK_RECORD = 'rollback-prefix.json'


def path(core):
    return core.STATE/'transition.json'


def active(core):
    return os.path.lexists(path(core))


def guard(core):
    core.require(not active(core), '미완료 전환이 있습니다. 앱을 닫고 status와 recover를 확인하세요.')


def identity(directory):
    if directory.resolve() != directory or not directory.is_dir() or not (directory/'system.reg').is_file():
        raise RuntimeError('프리픽스 위치가 달라졌습니다. 원본과 백업을 보존하세요.')
    stat = directory.stat()
    return [stat.st_dev, stat.st_ino]


def pointer(core, name):
    file = core.STATE/name
    core.require(file.resolve() == file, '전환 기록 경로가 달라졌습니다.')
    return core.find_run(name).name if os.path.lexists(file) else ''


def begin(core, run, rollback, staged, saved):
    guard(core)
    state = dict(format=1, run=run.name, rollback=rollback, build=core.sha(run/'build.json'),
                 current=pointer(core, 'current'), ready=pointer(core, 'ready'),
                 previous=(run/'previous').read_text(), prefix=identity(core.PREFIX),
                 snapshot=identity(run/'prefix.before' if rollback else staged),
                 saved=saved.name if saved else '', restored=identity(saved) if saved else None)
    core.require(state['current'] == (run.name if rollback else state['previous']),
                 '전환 기준 기록이 변경됐습니다.')
    core.record(path(core), state)
    fd = os.open(core.STATE, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return state


def backup_name(run, name):
    return isinstance(name, str) and re.fullmatch('kakaotalk-before-rollback-'+re.escape(run.name)+r'-[\w-]+', name)


def backup_record(folder):
    # A copy can have identical contents, including the installation marker.
    stat = folder.lstat()
    return dict(name=folder.name, identity=[stat.st_dev, stat.st_ino], ctime_ns=stat.st_ctime_ns)


def finish(core, run, tx):
    if tx['saved']:
        saved = core.PREFIX.parent/tx['saved']
        record = backup_record(saved)
        core.require(record['identity'] == tx['prefix'], '원복 직전 백업의 위치가 달라졌습니다.')
        core.record(run/ROLLBACK_RECORD, record)
    path(core).unlink()


def recover(core):
    import upgrade

    def check(ok):
        core.require(ok, '전환 상태를 확정할 수 없습니다. 실행기, 도구, 전환 기록과 프리픽스를 보존하세요.')

    journal = path(core)
    check(journal.resolve() == journal and journal.is_file())
    tx = json.loads(journal.read_text())
    check(isinstance(tx, dict) and tx.get('format') == 1 and type(tx['rollback']) is bool)
    check(isinstance(tx['saved'], str) and bool(tx['saved']) == (tx['restored'] is not None))
    rollback = tx['rollback']
    for key in ('run', 'previous', 'current', 'ready'):
        check(isinstance(tx[key], str) and (not tx[key] or re.fullmatch(r'\d{8}-\d{6}-[\w-]+', tx[key], re.ASCII)))
    run = core.STATE/tx['run']
    check(tx['run'] and run.resolve() == run and tx['build'] == core.sha(run/'build.json'))
    check(tx['previous'] == (run/'previous').read_text())
    check(tx['current'] == (run.name if rollback else tx['previous']))
    info = json.loads((run/'build.json').read_text())
    check(isinstance(info, dict))
    before, after = [run/name for name in ('before', 'after')]
    check(core.sha(before) == info['before'] and core.sha(after) == info['after'] and info['before'] != info['after'])
    original, target = (after, before) if rollback else (before, after)
    check(core.LAUNCH.resolve() == core.LAUNCH)
    launch = core.LAUNCH.read_bytes()
    check(launch in (original.read_bytes(), target.read_bytes()))
    committed = launch == target.read_bytes()
    final = tx['previous'] if rollback else run.name
    current = pointer(core, 'current')
    check(current == tx['current'] or (committed and current == final))
    ready = pointer(core, 'ready')
    cleared = run/('rollback-ready' if rollback else 'activated-ready')
    check(ready == tx['ready'] or (committed and not ready and cleared.read_text() == tx['ready']))
    if ready:
        check(not os.path.lexists(cleared))

    for file in (original, target):
        runtime = core.launcher_info(file.read_text())[0]
        core.idle(runtime)
    snapshot = run/'prefix.before'
    if rollback or committed or os.path.lexists(snapshot):
        check(identity(snapshot) == tx['snapshot'])
    prefix = identity(core.PREFIX)
    exchanged = False
    if tx['saved']:
        check(rollback and backup_name(run, tx['saved']))
        saved = core.PREFIX.parent/tx['saved']
        exchanged = prefix == tx['restored']
        check(prefix == tx['prefix'] or exchanged)
        check(not committed or exchanged)
        check(identity(saved) == (tx['prefix'] if exchanged else tx['restored']))
    else:
        check(prefix == tx['prefix'])

    swap_tool = False
    if info.get('previous_tool'):
        kit = upgrade.installed(core)
        other = upgrade.backup(kit, run)
        upgrade.inventory.verify(other, previous=True)
        old, new = info['previous_tool'], info['kit']
        initial = (new, old) if rollback else (old, new)
        actual = tuple(core.sha(folder/'SHA256SUMS') for folder in (kit, other))
        check(actual in (initial, initial[::-1]))
        swap_tool = actual != initial
        check(not committed or swap_tool)
    else:
        check(info['kit'] == core.sha(core.BASE/'SHA256SUMS'))

    # All checks precede the first change. Repeating recover is safe even
    # if the process exits between two of the operations below.
    if committed:
        if ready:
            (core.STATE/'ready').rename(cleared)
        if current != final:
            if final:
                core.write(core.STATE/'current', final)
            else:
                (core.STATE/'current').unlink()
        finish(core, run, tx)
    else:
        if exchanged:
            core.exchange(saved, core.PREFIX)
        if swap_tool:
            upgrade.exchange_pair(core, run, info, not rollback)
        if not rollback and snapshot.exists():
            # Keep the copy, allowing a fresh backup on the next activation.
            import tempfile
            dest = Path(tempfile.mkdtemp(prefix='interrupted-', dir=run))
            snapshot.rename(dest/'prefix.before')
        journal.unlink()
    print('전환 기록 복구 완료' if committed else '전환 전 상태 복구 완료', run)
    if tx['saved']:
        print('별도 보관된 프리픽스', saved)
