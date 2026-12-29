# SPDX-License-Identifier: MIT
"""Transaction tests use private directories, real exchanges and simulated I/O errors."""
from pathlib import Path
import json
import os
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'updater'))
import update as core
import installer


class Recovery(unittest.TestCase):
    def setUp(self):
        lab = tempfile.TemporaryDirectory()
        self.addCleanup(lab.cleanup)
        self.home = Path(lab.name)
        self.state = self.home/'updates'
        self.launch = self.home/'launch'
        self.prefix = self.home/'prefix'
        self.state.mkdir()
        self.prefix.mkdir()
        self.reg = self.prefix/'system.reg'
        self.reg.write_text('old')
        self.launch.write_text('v1')
        app = self.prefix/'drive_c/users/lab'/installer.PROGRAM
        app.parent.mkdir(parents=True)
        app.touch()
        self.enterContext(patch.multiple(core, HOME=self.home, STATE=self.state, PREFIX=self.prefix,
            LAUNCH=self.launch, SOURCE='updater', launcher_info=lambda text: (root, None),
            idle=lambda runtime: None))
        self.ready = self.state/'ready'
        self.current = self.state/'current'
        self.run = self.prepare('v1', 'v2')
        (self.run/'initial').write_text('v1')
        core.record(self.run/'install.json', dict(initial=core.sha(self.run/'initial')))
        core.record(self.home/'installation.json', dict(first=self.run.name))

    def prepare(self, before, after):
        run = self.state/('20261227-000000-'+after)
        run.mkdir()
        (run/'before').write_text(before)
        (run/'after').write_text(after)
        core.record(run/'build.json', dict(version=core.VERSION, kit=core.sha(core.BASE/'SHA256SUMS'),
            before=core.sha(run/'before'), after=core.sha(run/'after')))
        self.ready.write_text(run.name)
        return run

    def fail_write(self, target):
        write = core.write
        def inject(path, *args):
            if path == target:
                raise OSError('simulated write error')
            write(path, *args)
        return patch.object(core, 'write', inject)

    def test_interrupt_after_prefix_exchange(self):
        core.switch()
        latest = self.prefix/'latest-data'
        latest.write_text('keep')
        exchange = core.exchange

        def interrupt(a, b):
            exchange(a, b)
            raise KeyboardInterrupt

        with patch.object(core, 'exchange', interrupt), self.assertRaises(KeyboardInterrupt):
            core.switch(True, True)
        copies = list(self.home.glob('kakaotalk-before-rollback-*/latest-data'))
        self.assertEqual([p.read_text() for p in copies], ['keep'])
        self.assertIn('미완료', core.pending()[1])
        core.resolve_pending('recover')
        self.assertEqual(latest.read_text(), 'keep')
        self.assertEqual(self.launch.read_text(), 'v2')
        self.assertEqual(self.current.read_text(), self.run.name)
        self.assertFalse((self.state/'transition.json').exists())

    def test_recover_rollback_backup_record(self):
        core.switch()
        self.reg.write_text('latest')
        record = self.run/'rollback-prefix.json'
        with self.fail_write(record), self.assertRaises(OSError):
            core.switch(True, True)
        self.assertTrue((self.state/'transition.json').exists())
        core.resolve_pending('recover')
        saved, = self.home.glob('kakaotalk-before-rollback-*')
        info = json.loads(record.read_text())
        self.assertEqual(info['name'], saved.name)
        self.assertEqual(info['identity'], [saved.stat().st_dev, saved.stat().st_ino])
        self.assertEqual(info['ctime_ns'], saved.stat().st_ctime_ns)
        self.assertEqual((saved/'system.reg').read_text(), 'latest')
        self.assertFalse((self.state/'transition.json').exists())

    def test_interrupt_after_current_write(self):
        write = core.write

        def interrupt(path, *args):
            write(path, *args)
            if path == self.current:
                raise KeyboardInterrupt

        with patch.object(core, 'write', interrupt), self.assertRaises(KeyboardInterrupt):
            core.switch()
        self.assertIn('미완료', core.pending()[1])
        core.resolve_pending('recover')
        self.assertEqual(self.launch.read_text(), 'v2')
        self.assertEqual(self.current.read_text(), self.run.name)
        self.assertFalse(self.ready.exists())
        self.assertFalse((self.state/'transition.json').exists())

    def test_activate_retry(self):
        with self.fail_write(self.launch), self.assertRaises(OSError):
            core.switch()
        core.resolve_pending('recover')
        self.assertEqual(self.launch.read_text(), 'v1')
        self.assertFalse((self.run/'prefix.before').exists())
        self.assertEqual(core.pending()[1], '전환 가능')
        self.reg.write_text('new backup')
        core.switch()
        self.assertEqual((self.run/'prefix.before/system.reg').read_text(), 'new backup')
        self.assertFalse(self.ready.exists())

    def test_restore_retry(self):
        core.switch()
        second = self.prepare('v2', 'v3')
        core.switch()
        self.reg.write_text('latest')
        old = self.home/('kakaotalk-before-rollback-'+second.name)
        old.mkdir()
        (old/'marker').write_text('keep')
        def incomplete(cmd, **kw):
            self.assertEqual(cmd[0], 'cp')
            (Path(cmd[-1])/'partial').touch()
            raise OSError('disk full')
        with patch.object(subprocess,'run',incomplete), self.assertRaises(OSError):
            core.switch(True, True)
        self.assertFalse((self.state/'transition.json').exists())
        self.assertEqual(list(self.home.glob('kakaotalk-before-*')), [old])
        with self.fail_write(self.launch), self.assertRaises(OSError):
            core.switch(True, True)
        core.resolve_pending('recover')
        self.assertEqual(self.reg.read_text(), 'latest')
        self.assertEqual(self.current.read_text(), second.name)
        self.assertEqual(self.launch.read_text(), 'v3')
        self.assertFalse(list(self.home.glob('.kakao-copy-*')))
        with self.fail_write(self.current), self.assertRaises(OSError):
            core.switch(True, True)
        core.resolve_pending('recover')
        self.assertEqual(self.launch.read_text(), 'v2')
        self.assertEqual(self.reg.read_text(), 'old')
        self.assertEqual(self.current.read_text(), self.run.name)
        self.assertEqual((old/'marker').read_text(), 'keep')
        self.assertCountEqual([p.read_text() for p in self.home.glob('kakaotalk-before-*/system.reg')], ['old','latest'])

    def test_rollback_invalidates_pending_only_on_success(self):
        core.switch()
        pending = self.prepare('v2', 'v3')
        self.reg.write_text('latest')
        with self.assertRaises(RuntimeError):
            core.switch(True)
        self.assertEqual(self.ready.read_text(), pending.name)
        core.switch(True, True)
        self.assertFalse(self.ready.exists())
        self.assertTrue(pending.is_dir())

    def test_recover_and_cancel(self):
        core.resolve_pending('recover')
        self.assertTrue(self.ready.exists())
        self.launch.write_text('custom')
        with self.assertRaises(RuntimeError):
            core.resolve_pending('recover')
        self.assertTrue(self.ready.exists())
        self.launch.write_text('v1')
        core.resolve_pending('cancel')
        self.assertTrue(self.run.exists())
        self.assertFalse(self.ready.exists())
        stale = self.prepare('v2', 'v3')
        self.assertEqual(core.pending()[1], '기준 실행기 변경')
        core.resolve_pending('recover')
        self.assertFalse(self.ready.exists())
        self.assertTrue(stale.exists())
        self.ready.write_text(self.run.name)
        (self.run/'prefix.before').mkdir()
        core.resolve_pending('recover')
        self.assertFalse(self.ready.exists())
        self.assertTrue((self.run/'prefix.before').exists())


    def interrupt(self, change, point):
        pid = os.fork()
        if not pid:
            original = core.write
            def stop(path, *args):
                if point == 'ready' and path == self.current:
                    os._exit(45)
                original(path, *args)
                if (point == 'launcher' and path == self.launch or
                        point == 'current' and path == self.current):
                    os._exit(45)
            swap = core.exchange
            def stop_exchange(a, b):
                swap(a, b)
                if point == 'exchange':
                    os._exit(45)
            try:
                with patch.object(core, 'write', stop), patch.object(core, 'exchange', stop_exchange):
                    change()
            finally:
                os._exit(46)
        self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), 45)
        self.assertIn('미완료', core.pending()[1])
        with self.assertRaises(RuntimeError):
            core.resolve_pending('cancel')

    def test_crash_after_launcher(self):
        self.interrupt(core.switch, 'launcher')
        core.resolve_pending('recover')
        self.assertEqual(self.current.read_text(), self.run.name)
        self.assertFalse(self.ready.exists())
        core.switch(True)
        self.assertEqual(self.launch.read_text(), 'v1')

    def test_crash_before_current(self):
        self.interrupt(core.switch, 'ready')
        self.assertFalse(self.ready.exists())
        core.resolve_pending('recover')
        self.assertEqual(self.current.read_text(), self.run.name)
        core.resolve_pending('recover')

    def test_crash_after_current(self):
        self.interrupt(core.switch, 'current')
        core.resolve_pending('recover')
        self.assertEqual(self.current.read_text(), self.run.name)

    def test_ambiguous_crash(self):
        self.interrupt(core.switch, 'ready')
        self.launch.write_text('custom')
        with self.assertRaises(RuntimeError):
            core.resolve_pending('recover')
        self.assertFalse(self.current.exists())
        self.assertEqual(self.launch.read_text(), 'custom')
        self.assertIn('미완료', core.pending()[1])

    def test_crash_after_prefix_swap(self):
        core.switch()
        self.reg.write_text('latest')
        self.interrupt(lambda: core.switch(True, True), 'exchange')
        core.resolve_pending('recover')
        self.assertEqual(self.reg.read_text(), 'latest')
        self.assertEqual(self.launch.read_text(), 'v2')
        self.assertEqual(self.current.read_text(), self.run.name)

    def test_crash_rollback(self):
        core.switch()
        self.reg.write_text('latest')
        self.interrupt(lambda: core.switch(True, True), 'launcher')
        core.resolve_pending('recover')
        self.assertFalse(self.current.exists())
        self.assertEqual(self.launch.read_text(), 'v1')
        self.assertEqual(self.reg.read_text(), 'old')
        self.assertEqual([p.read_text() for p in self.home.glob('kakaotalk-before-*/system.reg')], ['latest'])

    def test_status_interrupted_and_inconsistent(self):
        from contextlib import redirect_stdout
        from io import StringIO
        def status():
            buf = StringIO()
            with patch.object(sys, 'argv', ['update.py', 'status']), patch.dict(os.environ), \
                    patch.object(sys, 'path', sys.path[:]), redirect_stdout(buf):
                core.main()
            return buf.getvalue()
        self.interrupt(core.switch, 'ready')
        output = status()
        self.assertIn('미완료', output)
        self.assertNotIn('무결성 정상', output)
        core.resolve_pending('recover')
        self.assertIn('무결성 정상', status())
        self.current.unlink()
        with self.assertRaisesRegex(RuntimeError, '설치 기록과 실행기가 다릅니다'):
            status()

    def test_interrupted_recovery_retry(self):
        self.interrupt(core.switch, 'launcher')
        self.interrupt(lambda: core.resolve_pending('recover'), 'ready')
        core.resolve_pending('recover')
        self.assertFalse(self.ready.exists())
        self.assertEqual(self.current.read_text(), self.run.name)
        self.assertEqual(self.launch.read_text(), 'v2')

    def test_changed_snapshot_preserved(self):
        self.interrupt(core.switch, 'launcher')
        snapshot = self.run/'prefix.before'
        snapshot.rename(self.home/'original')
        snapshot.mkdir()
        (snapshot/'system.reg').write_text('another prefix')
        with self.assertRaises(RuntimeError):
            core.resolve_pending('recover')
        self.assertTrue((self.state/'transition.json').exists())
        self.assertEqual((snapshot/'system.reg').read_text(), 'another prefix')
        self.assertEqual((self.home/'original/system.reg').read_text(), 'old')
        self.assertFalse(self.current.exists())
        self.assertTrue(self.ready.exists())

    def test_damaged_uninstall(self):
        with patch.object(installer, 'DESKTOP', self.home/'test.desktop'):
            exe = next(self.prefix.rglob('KakaoTalkUI.exe'))
            proof = self.prefix/'.kakaotalk-install'
            proof.write_text(self.run.name)
            args = SimpleNamespace(command='uninstall', yes=True, archive_damaged=True)
            with self.assertRaises(RuntimeError):
                installer.maintenance(core, args)
            exe.unlink()
            with self.assertRaisesRegex(RuntimeError, 'cancel'):
                installer.maintenance(core, args)
            core.resolve_pending('cancel')
            self.assertFalse(self.ready.exists())
            self.assertTrue(self.run.is_dir())
            self.assertEqual(self.reg.read_text(), 'old')
            args.archive_damaged = False
            with self.assertRaises(RuntimeError):
                installer.maintenance(core, args)
            args.archive_damaged = True
            proof.write_text('other-installation')
            with self.assertRaises(RuntimeError):
                installer.maintenance(core, args)
            proof.write_text(self.run.name)
            installer.DESKTOP.write_text('keep')
            with self.assertRaises(RuntimeError):
                installer.maintenance(core, args)
            self.assertEqual(installer.DESKTOP.read_text(), 'keep')
            installer.DESKTOP.unlink()
            self.reg.rename(self.home/'reg')
            with self.assertRaises(RuntimeError):
                installer.maintenance(core, args)
            (self.home/'reg').rename(self.reg)
            installer.maintenance(core, args)
            self.assertFalse(self.prefix.exists())
            self.assertEqual([p.read_text() for p in self.home.glob('uninstalled-*/prefix/system.reg')], ['old'])


if __name__ == '__main__':
    unittest.main()
