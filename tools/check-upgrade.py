# SPDX-License-Identifier: MIT
"""Disposable homes only. No downloads or Wine installation."""
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
kit = root/'updater'
sys.dont_write_bytecode = True
sys.path.insert(0, str(kit))
import update
import upgrade


def invoke(home, *cmd, success=True):
    result = sp.run(cmd, env={'HOME':str(home),'LANG':'C.UTF-8','PATH':'/usr/bin'},
                    capture_output=True, text=True)
    if (result.returncode == 0) != success or 'Traceback' in result.stderr:
        raise RuntimeError((cmd, result.stdout, result.stderr))


with tempfile.TemporaryDirectory() as temp:
    base = Path(temp)
    home = base/'isolated home'
    home.mkdir()
    broken = base/'broken'
    shutil.copytree(kit,broken)
    sums = broken/'SHA256SUMS'
    sums.write_text(''.join(line for line in sums.read_text().splitlines(True)
                            if not line.endswith('  installer.py\n')))
    invoke(home, 'bash', broken/'install.sh', success=False)
    (broken/'installer.py').unlink()
    invoke(home, 'bash', broken/'install.sh', success=False)
    assert not list(home.iterdir())
    print('PASS missing manifest entry and missing required payload rejected')

    previous = base/'previous'
    shutil.copytree(kit,previous)
    doc = previous/'README.md'
    original = update.sha(doc)
    doc.write_text(doc.read_text()+'\nFixture\n')
    sums = previous/'SHA256SUMS'
    sums.write_text(sums.read_text().replace(original,update.sha(doc)))
    invoke(home,'bash',previous/'install.sh')
    installed = home/'.local/share/kakaotalk-wine-update'
    command = [root/'install.sh','--upgrade-tool','--tool-only']
    invoke(home,*command)
    assert (installed/'SHA256SUMS').read_bytes()==(kit/'SHA256SUMS').read_bytes()
    invoke(home,*command,success=False)
    invoke(home,*command,'--undo-tool')
    assert (installed/'SHA256SUMS').read_bytes()==sums.read_bytes()
    prefix = home/'.local/share/wineprefixes/kakaotalk'
    prefix.mkdir(parents=True)
    invoke(home,*command,success=False)
    assert (installed/'SHA256SUMS').read_bytes()==sums.read_bytes()
    print('PASS orphan kit upgrade, undo and existing prefix protection')

    # Interrupt the launcher commit after the tool directory exchange.
    state = home/'.local/state/kakaotalk-runner/updates'
    run = state/'20260101-000000-test'
    run.mkdir()
    launch = home/'.local/bin/kakaotalk-wine'
    launch.write_text('old')
    (prefix/'system.reg').write_text('test')
    (run/'before').write_text('old')
    (run/'after').write_text('new')
    (run/'build.json').write_text(json.dumps(dict(version=update.VERSION,
        previous_tool=update.sha(sums), kit=update.sha(kit/'SHA256SUMS'),
        before=update.sha(run/'before'), after=update.sha(run/'after'))))
    saved = upgrade.backup(installed,run)
    shutil.copytree(kit,saved)
    real_write = update.write

    def fail_commit(path, content, *args):
        if path == launch:
            assert launch.read_text()=='old'
            assert update.sha(installed/'SHA256SUMS')==update.sha(kit/'SHA256SUMS')
            raise OSError('synthetic interruption')
        real_write(path,content,*args)

    with patch.multiple(update, HOME=home, STATE=state, LAUNCH=launch, PREFIX=prefix,
                        launcher_info=lambda text:(root,None), idle=lambda runtime:None,
                        SOURCE='updater', write=fail_commit):
        try:
            update.switch(upgrade_run=run)
        except OSError as exc:
            assert str(exc)=='synthetic interruption'
        else:
            raise AssertionError('did not intercept launcher commit')
        assert (state/'transition.json').is_file()
        update.resolve_pending('recover')
        assert not (state/'transition.json').exists()
    assert update.sha(installed/'SHA256SUMS') == update.sha(sums)
    assert launch.read_text()=='old' and not (state/'current').exists()
    assert (prefix/'system.reg').read_text()=='test'
    print('PASS interrupted activation restores launcher and prior tool')
    # The exact same prepared tool and runner must work on retry.
    with patch.multiple(update, HOME=home, STATE=state, LAUNCH=launch, PREFIX=prefix,
                        launcher_info=lambda text:(root,None), idle=lambda runtime:None,
                        SOURCE='updater'):
        def interrupt(phase, rollback=False):
            pid = os.fork()
            if not pid:
                real_exchange = update.exchange

                def cut_exchange(first, second):
                    real_exchange(first, second)
                    if phase == 'tool':
                        os._exit(77)

                def cut_write(path, *args):
                    real_write(path, *args)
                    if phase == 'launcher' and path == launch:
                        os._exit(77)

                with patch.multiple(update, exchange=cut_exchange, write=cut_write):
                    update.switch(rollback=rollback, upgrade_run=None if rollback else run)
                os._exit(1)
            assert os.waitpid(pid, 0)[1] == 77 << 8
            assert (state/'transition.json').is_file()
            update.resolve_pending('recover')
            assert not (state/'transition.json').exists()

        interrupt('tool')
        assert launch.read_text() == 'old' and not (state/'current').exists()
        assert update.sha(installed/'SHA256SUMS') == update.sha(sums)
        interrupt('launcher')
        assert launch.read_text() == 'new' and (state/'current').read_text() == run.name
        assert update.sha(installed/'SHA256SUMS') == update.sha(kit/'SHA256SUMS')
        interrupt('tool', True)
        assert launch.read_text() == 'new' and (state/'current').read_text() == run.name
        assert update.sha(installed/'SHA256SUMS') == update.sha(kit/'SHA256SUMS')
        interrupt('launcher', True)
        assert launch.read_text() == 'old' and not (state/'current').exists()
        assert update.sha(installed/'SHA256SUMS') == update.sha(sums)
    print('PASS interrupted paired tool and launcher activation and rollback')
