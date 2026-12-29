# SPDX-License-Identifier: MIT
"""Validate a completed KVM run without booting a guest or reading user data."""
import json
from pathlib import Path
import re
import sys

STEPS = (
    'PASS fresh install, duplicate guard and repair',
    'PASS invalid signature blocked without switching',
    'PASS pending status, recover and cancel',
    'PASS rollback before migration',
    'PASS updated runner and prefix migration',
    'PASS rollback, backup retention and relaunch',
    'PASS lifecycle',
    'KW-PASS',
)
MODULES = (
    'PASS selected winex11.so mapped',
    'PASS installed 32-bit and 64-bit PE modules match selected runner',
)
PAYLOAD = {'a.tar.gz', 'b.tar.gz', 'notice.exe', 'setup.exe'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def inspect_guest(text, target, mode):
    lines = text.splitlines()
    require(target in ('kub', 'fed', 'ubu', 'fws'), 'unknown distribution')
    require(mode == 'live' or (target == 'fed' and mode in ('baseline', 'virgl', 'userbus')),
            'unknown mode for this guest')
    require(re.search(fr'KVM-BOOT mode={mode} target={target} virt=kvm kernel=\S+ net=lo$', text, re.M),
            'guest boot or network mismatch')
    for name in PAYLOAD:
        require(name + ': OK' in lines, 'missing input check for ' + name)
    for error in ('KW-FAIL', 'observer-error', 'FAILED at line'):
        require(error not in text, error)
    for marker in STEPS:
        require(lines.count(marker) == 1, 'expected once: ' + marker)
    require('reboot: Power down' in text.partition('\nKW-PASS\n')[2], 'missing final poweroff')
    windows = re.findall(r'^KW-DIAG phase=(\w+) ms=(\d+) visible xid=\d+ width=(\d+) height=(\d+)$', text, re.M)
    require([p for p, *_ in windows] == ['install', 'update', 'rollback'], 'unexpected window sequence')
    sizes = [(width, height) for _, _, width, height in windows]
    require(all(int(w) >= 350 and int(h) >= 450 for w, h in sizes)
            and sizes == re.findall(r'^PASS KakaoTalk window (\d+)x(\d+)$', text, re.M),
            'window dimensions or visibility mismatch')
    gnome = target in ('ubu', 'fws')
    for marker in MODULES:
        require(lines.count(marker) == 3, 'expected three times: ' + marker)
    if gnome:
        require(text.count('PASS GNOME profile, common flags on, KWin flags off') == 3
                and 'KVM-GNOME-SHELL-MUTTER-OK' in lines, 'GNOME readiness or profile')
    if target == 'kub':
        require('KVM-CASPER session=plasma.desktop' in lines, 'Kubuntu session')
    if target in ('fed', 'fws'):
        require('SELinux Enforcing' in lines, 'unexpected SELinux state')
    session = re.search(r'^KVM-SESSION desktop=(\S+) type=(x11|wayland) .* sw=(\S+)$', text, re.M)
    require(session and ('GNOME' if gnome else 'KDE') in session[1].split(':'), 'desktop mismatch')
    renderer = re.search(r'^OpenGL renderer string: (.+)$', text, re.M)
    software = mode in ('baseline', 'userbus')
    require(renderer and ('llvmpipe' if software else 'virgl') in renderer[1].lower()
            and session[3] == ('1' if software else 'unset'), 'renderer mismatch')
    if mode == 'live':
        require('KVM-LIVE ' in text and 'KVM-BUS ready' in lines, 'live session unavailable')
    counts = re.search(r'KW-SESSION-WARNINGS kms=(\d+) dconf=(\d+)', text)
    journal = re.search(r'KW-JOURNAL kms=(\d+) dconf=(\d+) atspi_denied=(\d+) rc=0', text)
    require(counts, 'missing session warning counts')
    if mode in ('live', 'userbus'):
        require(journal and 'KVM-ATSPI-OK' in lines, 'missing journal or accessibility bus')
    return dict(target=target, mode=mode, desktop=session[1], protocol=session[2], renderer=renderer[1],
                window_ms={phase: int(ms) for phase, ms, *_ in windows},
                session_counts=list(map(int, counts.groups())),
                journal_counts=list(map(int, journal.groups())) if journal else None)


def check(folder):
    media = folder / 'media'
    target = (media/'target').read_text().strip()
    mode = (media/'mode').read_text().strip()
    args = (folder/'args.bin').read_bytes().decode().rstrip('\0').split('\0')
    for option, value in (('-accel', 'kvm'), ('-nic', 'none'), ('-monitor', 'none')):
        require(args.count(option) == 1 and args[args.index(option)+1] == value, option)
    require('-nodefaults' in args and '-no-user-config' in args
            and not set(args).intersection(('-netdev', '-virtfs', '-fsdev', '-spice', '-vnc', '-chardev')),
            'unexpected host connection')
    drives = [args[i+1] for i, arg in enumerate(args) if arg == '-drive']
    require(len(drives) == 2 and all(d.endswith(',format=raw,readonly=on,media=cdrom') for d in drives),
            'expected two read-only CDs')
    accelerated = mode in ('live', 'virgl')
    require(('virtio-vga-gl' if accelerated else 'virtio-vga') in args, 'wrong GPU')
    iso = (folder/'iso.sha256').read_text().strip()
    require(re.fullmatch('[0-9a-f]{64}', iso), 'missing ISO hash')
    manifest = (folder/'SHA256SUMS').read_bytes()
    require(manifest == (media/'SHA256SUMS').read_bytes(), 'manifest mismatch')
    pairs = re.findall(r'^([0-9a-f]{64})  (\S+)$', manifest.decode(), re.M)
    hashes = {name: digest for digest, name in pairs}
    require(len(pairs) == len(PAYLOAD) and hashes.keys() == PAYLOAD, 'invalid payload')
    require(hashes['a.tar.gz'] != hashes['b.tar.gz'], 'expected distinct runners')
    text = (folder/'guest.log').read_text(errors='replace')
    if (media/'test-damaged').exists():
        require('PASS damaged archive and fresh reinstall' in text.splitlines(), 'damaged reinstall missing')
    return dict(**inspect_guest(text, target, mode), sha256=hashes, iso_sha256=iso)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: python3 -I tools/kvm/check.py LAB')
    try:
        print(json.dumps(check(Path(sys.argv[1])), indent=2))
    except (OSError, ValueError, IndexError) as exc:
        sys.exit(f'KVM check failed: {exc}')
