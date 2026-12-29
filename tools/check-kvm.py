# SPDX-License-Identifier: MIT
"""Exercise KVM result checks with in-memory guest logs, without /dev/kvm."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kvm.check import check, inspect_guest


def sample(target='kub', mode='live'):
    gnome = target in ('ubu', 'fws')
    desktop = 'ubuntu:GNOME' if gnome else 'KDE'
    sw = mode in ('baseline', 'userbus')
    lines = [
        f'KVM-BOOT mode={mode} target={target} virt=kvm kernel=test net=lo',
        'a.tar.gz: OK', 'b.tar.gz: OK', 'setup.exe: OK', 'notice.exe: OK',
        f'KVM-SESSION desktop={desktop} type=x11 runtime=/test display=:0 sw={"1" if sw else "unset"}',
        'OpenGL renderer string: ' + ('llvmpipe' if sw else 'virgl'),
    ]
    if target == 'kub':
        lines.append('KVM-CASPER session=plasma.desktop')
    if target in ('fed', 'fws'):
        lines.append('SELinux Enforcing')
    if gnome:
        lines.append('KVM-GNOME-SHELL-MUTTER-OK')
    if mode == 'live':
        lines.extend(['KVM-BUS ready', 'KVM-LIVE account=guest'])
    if mode in ('live', 'userbus'):
        lines.extend(['KVM-ATSPI-OK', 'KW-JOURNAL kms=0 dconf=0 atspi_denied=0 rc=0'])
    for phase in ('install', 'update', 'rollback'):
        lines.extend([f'KW-DIAG phase={phase} ms=5312 visible xid=14 width=585 height=960',
                      'PASS KakaoTalk window 585x960', 'PASS selected winex11.so mapped',
                      'PASS installed 32-bit and 64-bit PE modules match selected runner'])
        if gnome:
            lines.append('PASS GNOME profile, common flags on, KWin flags off test')
        if phase == 'install':
            lines.extend(['PASS fresh install, duplicate guard and repair',
                          'PASS invalid signature blocked without switching',
                          'PASS pending status, recover and cancel', 'PASS rollback before migration'])
        elif phase == 'update':
            lines.append('PASS updated runner and prefix migration')
    lines.extend(['PASS rollback, backup retention and relaunch', 'PASS lifecycle',
                  'KW-SESSION-WARNINGS kms=2 dconf=1', 'KW-PASS', '[ 105] reboot: Power down'])
    return '\n'.join(lines)


class KVMTest(unittest.TestCase):
    def test_modes(self):
        for target in ('kub', 'fed', 'ubu', 'fws'):
            result = inspect_guest(sample(target), target, 'live')
            self.assertEqual(result['window_ms']['rollback'], 5312)
        for mode in ('baseline', 'userbus', 'virgl'):
            result = inspect_guest(sample('fed', mode), 'fed', mode)
            self.assertEqual(result['session_counts'], [2, 1])

    def test_incomplete(self):
        for marker in ('virt=kvm', 'net=lo', 'setup.exe: OK', 'virgl', 'KVM-ATSPI-OK',
                       'KVM-GNOME-SHELL-MUTTER-OK', 'PASS GNOME profile', 'SELinux Enforcing',
                       'phase=rollback', 'width=585', 'PASS selected', 'PASS installed',
                       'PASS lifecycle', 'KW-PASS', 'Power down'):
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                inspect_guest(sample('fws').replace(marker, 'missing', 1), 'fws', 'live')

    def test_iso_rejection(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/'not-created'
            for target in ('kub', 'fed', 'ubu', 'fws'):
                proc = subprocess.run(['bash', '-ec',
                    'source tools/vm-inputs.sh; vm_inputs "$@"',
                    'fixture', target, 'README.md', dest], cwd=root,
                    capture_output=True, text=True)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn('Unexpected live ISO', proc.stderr)
                self.assertFalse(dest.exists())

    def test_output_ignored(self):
        helper = Path(__file__).resolve().parent/'vm-inputs.sh'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
            for name in ('work/test', 'custom lab'):
                lab = root/name
                lab.parent.mkdir(exist_ok=True)
                call = ['bash', '-ec', 'source "$1"; vm_new_lab "$2"', 'fixture', helper, lab]
                subprocess.run(call, check=True)
                (lab/'args.bin').write_bytes(b'fixture')
                (lab/'media/fonts').mkdir(parents=True)
                (lab/'media/fonts/font.ttf').touch()
                self.assertNotEqual(subprocess.run(call, stderr=subprocess.PIPE).returncode, 0)
                self.assertEqual((lab/'args.bin').read_bytes(), b'fixture')
            self.assertEqual(subprocess.check_output(['git', 'status', '--porcelain', '-uall'], cwd=root), b'')

    def test_shared_payload(self):
        # Neither a hypervisor nor the host's installed fonts are needed.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('python/Xlib/__init__.py', 'python/six.py', 'fonts/DejaVuSans.ttf',
                         'fonts/NotoSansCJK-Regular.ttc', 'fonts/NotoColorEmoji.ttf',
                         'a', 'b', 'notice', 'installer'):
                (root/name).parent.mkdir(parents=True, exist_ok=True)
                (root/name).write_text(name)
            script = r"""
                set -euo pipefail
                repo=$PWD
                source tools/vm-inputs.sh
                VM_ASSETS=$1
                RUNNER_A=$1/a
                RUNNER_B=$1/b
                NOTICE_EXE=$1/notice
                KAKAO_INSTALLER=$1/installer
                KW_TEST_DAMAGED=1 vm_payload "$1/media"
                test -f "$1/media/test-damaged"
                cd "$1/media"
                sha256sum --quiet -c SHA256SUMS
                cmp a.tar.gz "$RUNNER_A"
                cmp b.tar.gz "$RUNNER_B"
                test -x src/tools/lifecycle-session.sh
                test -f python/Xlib/__init__.py
                test -f fonts/NotoSansCJK-Regular.ttc
            """
            subprocess.run(['bash', '-c', script, 'fixture', root], check=True,
                           cwd=Path(__file__).resolve().parents[1])

    def test_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            media = folder/'media'
            media.mkdir()
            (media/'target').write_text('kub')
            (media/'mode').write_text('live')
            (folder/'guest.log').write_text(sample())
            (folder/'iso.sha256').write_text('1'*64)
            sums = ''.join(f'{i:064x}  {name}\n' for i, name in
                           enumerate(('setup.exe', 'notice.exe', 'a.tar.gz', 'b.tar.gz')))
            for path in (folder, media):
                (path/'SHA256SUMS').write_text(sums)
            args = ['-nodefaults', '-no-user-config', '-accel', 'kvm', '-nic', 'none',
                    '-monitor', 'none', '-device', 'virtio-vga-gl']
            for name in ('data', 'live'):
                args.extend(['-drive', f'file={name},format=raw,readonly=on,media=cdrom'])
            serial = '\0'.join(args)
            (folder/'args.bin').write_text(serial)
            self.assertEqual(check(folder)['desktop'], 'KDE')
            (media/'test-damaged').touch()
            with self.assertRaisesRegex(ValueError, 'damaged reinstall'):
                check(folder)
            (folder/'guest.log').write_text('PASS damaged archive and fresh reinstall\n' + sample())
            self.assertEqual(check(folder)['desktop'], 'KDE')
            for old, new in [('readonly=on', 'readonly=off'), ('none', 'user'), ('kvm', 'tcg')]:
                (folder/'args.bin').write_text(serial.replace(old, new, 1))
                with self.assertRaises(ValueError):
                    check(folder)


if __name__ == '__main__':
    unittest.main()
