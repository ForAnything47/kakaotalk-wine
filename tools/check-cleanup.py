# SPDX-License-Identifier: MIT
"""Exercise the installed commands against throwaway homes, never the login home."""
from pathlib import Path
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'updater'))
import installer
import update as core


class Cleanup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)/'lab home'
        self.home.mkdir()
        self.env = dict(HOME=str(self.home), LANG='C.UTF-8', PATH='/usr/bin')
        self.local = self.home/'.local'
        self.kit = self.local/'share/kakaotalk-wine-update'
        self.cmd = self.local/'bin/kakaotalk-wine-update'
        self.launch = self.local/'bin/kakaotalk-wine'
        self.entry = self.local/'share/applications/kakaotalk-wine.desktop'
        self.state = self.local/'state/kakaotalk-runner/updates'
        self.prefix = self.local/'share/wineprefixes/kakaotalk'
        subprocess.run(['bash',core.BASE/'install.sh'],env=self.env,check=True,stdout=subprocess.DEVNULL)
        self.state.mkdir(parents=True)
        (self.state/'lock').touch()
        self.first, self.runner = self.prepare('a')
        self.launch.write_text((self.first/'initial').read_text())
        self.entry.parent.mkdir()
        self.entry.write_text(installer.desktop(self.launch))
        core.record(self.state.parent/'installation.json', dict(first=self.first.name,desktop=core.sha(self.entry)))
        exe = self.prefix/'drive_c/users/lab'/installer.PROGRAM
        exe.parent.mkdir(parents=True)
        exe.touch()
        (self.prefix/'.kakaotalk-install').write_text(self.first.name)
        (self.prefix/'system.reg').write_text('prefix')
        self.keep = self.home/'.wine/keep'
        self.keep.parent.mkdir()
        self.keep.write_text('keep')
        (self.prefix/'external').symlink_to(self.keep.parent)

    def prepare(self, suffix):
        run = self.state/('20261229-000000-'+suffix)
        run.mkdir()
        pkg = core.VERSION+'-test'
        root = self.local/'opt'/('kakaotalk-wine-'+pkg+'-'+run.name)
        shutil.copytree(self.kit,root/core.SOURCE)
        lines = []
        for name in core.PATHS+['release.json','bin/kakao-touch-device']:
            file = root/name
            file.parent.mkdir(exist_ok=True,parents=True)
            file.write_text(suffix)
            file.chmod(0o700)
            lines.append(core.sha(file)+'  '+name+'\n')
        (root/core.MANIFEST).write_text(''.join(lines))
        for name in core.ALIASES:
            (root/'bin'/name).symlink_to('wine')
        key = 'after' if self.launch.exists() else 'initial'
        (run/key).write_text(installer.render(core,root,'drive_c/app'))
        info = dict(package=pkg,version=core.VERSION,kit=core.sha(self.kit/'SHA256SUMS'))
        info[key] = core.sha(run/key)
        if key == 'after':
            shutil.copy(self.launch,run/'before')
            info['before'] = core.sha(run/'before')
            (self.state/'ready').write_text(run.name)
        core.record(run/('install.json' if key=='initial' else 'build.json'),info)
        return run,root

    def invoke(self, *args, ok=True):
        result = subprocess.run([self.cmd,*args],env=self.env,text=True,capture_output=True)
        self.assertEqual(result.returncode == 0,ok, result.stdout+result.stderr)
        self.assertNotIn('Traceback',result.stderr)
        self.assertEqual(self.keep.read_text(),'keep')
        return result.stdout+result.stderr

    def test_history(self):
        chain = [self.runner]
        for name in ('b','c'):
            _,root = self.prepare(name)
            self.invoke('activate')
            chain.append(root)
        _,unused = self.prepare('d')
        self.invoke('cancel')
        _,pending = self.prepare('e')
        plan = self.invoke('clean','--old','--dry-run')
        self.assertIn(str(unused),plan)
        self.assertTrue(unused.exists())
        self.invoke('clean','--old')
        self.assertFalse(unused.exists())
        self.assertTrue(all(r.exists() for r in [*chain,pending]))
        self.invoke('cancel')
        for name in ('b','a'):
            self.invoke('rollback')
            self.assertIn('000000-'+name,self.launch.read_text())

    def test_preview_and_archives(self):
        for options in [[],['--remove-runners'],['--purge']]:
            plan = self.invoke('uninstall',*options,'--dry-run')
            self.assertIn(str(self.prefix),plan)
            self.assertTrue(self.launch.exists() and self.runner.exists() and self.prefix.exists())
            self.assertFalse(list(self.state.parent.glob('uninstalled-*')))
        self.invoke('uninstall','--remove-runners','--yes')
        self.assertFalse(self.runner.exists() or self.launch.exists() or self.entry.exists())
        self.assertTrue(self.cmd.is_file())
        saved, = self.state.parent.glob('uninstalled-*/kakaotalk/system.reg')
        self.assertEqual(saved.read_text(),'prefix')
        self.invoke('uninstall','--purge','--yes')
        self.assertFalse(self.state.parent.exists() or self.kit.exists() or self.cmd.is_symlink())

    def test_full_purge(self):
        unrelated = self.runner.parent/'kakaotalk-wine-unrelated'
        unrelated.mkdir()
        self.prepare('b')
        self.invoke('activate')
        self.invoke('rollback','--restore-prefix')
        self.assertTrue(list(self.prefix.parent.glob('kakaotalk-before-rollback-*')))
        self.invoke('uninstall','--purge','--yes')
        for p in [self.launch,self.entry,self.kit,self.state.parent,self.prefix,self.cmd,self.runner]:
            self.assertFalse(os.path.lexists(p),p)
        self.assertEqual(list(self.prefix.parent.iterdir()),[])
        self.assertTrue(unrelated.is_dir())

    def rollback_backup(self):
        run, _ = self.prepare('b')
        self.invoke('activate')
        self.invoke('rollback','--restore-prefix')
        saved, = self.prefix.parent.glob('kakaotalk-before-rollback-*')
        return run, saved

    def test_purge_preserves_manual_rollback_copies(self):
        run, saved = self.rollback_backup()
        copies = [saved.with_name(saved.name+'-manual'),
                  saved.with_name('kakaotalk-before-rollback-'+run.name+'-copy1234')]
        for copy in copies:
            shutil.copytree(saved, copy, symlinks=True)
            (copy/'private-note').write_text('keep')
        plan = self.invoke('uninstall','--purge','--dry-run')
        self.assertIn('삭제 '+str(saved)+' (', plan)
        self.assertTrue(saved.exists())
        for copy in copies:
            self.assertNotIn(str(copy), plan)
        self.invoke('uninstall','--purge','--yes')
        self.assertFalse(saved.exists())
        for copy in copies:
            self.assertEqual((copy/'private-note').read_text(), 'keep')

    def test_purge_preserves_replacement_at_original_name(self):
        _, saved = self.rollback_backup()
        moved = self.home/'my-backup'
        saved.rename(moved)
        shutil.copytree(moved, saved, symlinks=True)
        self.assertNotIn(str(saved), self.invoke('uninstall','--purge','--dry-run'))
        self.invoke('uninstall','--purge','--yes')
        for folder in (saved, moved):
            self.assertEqual((folder/'system.reg').read_text(), 'prefix')

    def test_purge_preserves_unregistered_rollback_backup(self):
        run, saved = self.rollback_backup()
        (run/'rollback-prefix.json').unlink(missing_ok=True)  # Legacy tool.
        self.assertNotIn(str(saved), self.invoke('uninstall','--purge','--dry-run'))
        self.invoke('uninstall','--purge','--yes')
        self.assertEqual((saved/'system.reg').read_text(), 'prefix')

    def test_purge_rejects_redirected_backup_record(self):
        run, saved = self.rollback_backup()
        record = run/'rollback-prefix.json'
        info = json.loads(record.read_text())
        info['name'] = str(saved)
        core.record(record, info)
        self.invoke('uninstall','--purge','--yes',ok=False)
        self.assertTrue(saved.exists() and self.prefix.exists() and self.runner.exists())

    def test_refuse_unknown_targets(self):
        for p in [self.state/'foreign', self.runner/'foreign',self.kit/'foreign']:
            p.write_text('not owned')
            self.invoke('uninstall','--purge','--yes',ok=False)
            self.assertEqual(p.read_text(),'not owned')
            p.unlink()
        (self.prefix/'.kakaotalk-install').write_text('foreign')
        self.invoke('uninstall','--purge','--yes',ok=False)
        self.assertTrue(self.launch.exists() and self.runner.exists() and self.prefix.exists())

    def test_refuse_runner_link(self):
        _,old = self.prepare('d')
        self.invoke('cancel')
        target = self.home/'other'
        old.rename(target)
        old.symlink_to(target)
        self.invoke('clean','--old',ok=False)
        self.invoke('uninstall','--purge','--yes',ok=False)
        self.assertTrue(old.is_symlink() and target.exists() and self.runner.exists())

    def test_confirm_and_guard(self):
        for args in [('uninstall','--purge'), ('uninstall','--purge','--yes','--dry-run'),
                     ('uninstall','--purge','--remove-runners','--yes'),('clean','--purge'),
                     ('uninstall','--old','--yes'),('activate','--dry-run')]:
            self.invoke(*args,ok=False)
        (self.state/'transition.json').write_text('{}')
        self.invoke('clean','--old',ok=False)
        self.invoke('uninstall','--purge','--yes',ok=False)
        self.assertTrue(self.runner.exists() and self.launch.exists())

    def test_failed_install_and_lock(self):
        run,unused = self.prepare('failed')
        self.invoke('cancel')
        failed = run/'failed-runner'
        unused.rename(failed)
        with (self.state/'lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.invoke('clean',ok=False)
            self.invoke('uninstall','--purge','--yes',ok=False)
        self.assertIn(str(failed),self.invoke('clean','--dry-run'))
        self.assertTrue(failed.exists())
        self.invoke('clean')
        self.assertFalse(failed.exists())
        self.assertTrue(self.runner.exists() and self.prefix.exists())

    def test_purge_checks_archive_before_deleting(self):
        self.invoke('uninstall','--yes')
        saved, = self.state.parent.glob('uninstalled-*/kakaotalk')
        proof = saved/'.kakaotalk-install'
        original = proof.read_text()
        proof.unlink()
        proof.symlink_to(self.keep)
        self.invoke('uninstall','--purge','--yes',ok=False)
        self.assertTrue(self.runner.exists() and saved.exists() and self.cmd.exists())
        proof.unlink()
        proof.write_text(original)
        self.invoke('uninstall','--purge','--yes')
        self.assertFalse(self.runner.exists() or saved.exists() or self.cmd.is_symlink())

    def test_tool_only_cleanup(self):
        home = self.home/'tool-only'
        home.mkdir()
        env = dict(self.env,HOME=str(home))
        cmd = home/'.local/bin/kakaotalk-wine-update'
        subprocess.run(['bash',core.BASE/'install.sh'],env=env,check=True,capture_output=True)
        for choice in ('--dry-run','--yes'):
            subprocess.run([cmd,'uninstall','--purge',choice],env=env,check=True,capture_output=True)
            self.assertFalse((home/'.local/state').exists())
            self.assertEqual(cmd.is_symlink(),choice=='--dry-run')

    def test_busy(self):
        with subprocess.Popen(['sleep','30'],env=dict(self.env,WINEPREFIX=str(self.prefix))) as app:
            try:
                self.invoke('uninstall','--purge','--yes',ok=False)
                self.invoke('clean','--old',ok=False)
                self.assertTrue(self.runner.exists() and self.launch.exists())
            finally:
                app.terminate()


if __name__ == '__main__':
    unittest.main()
