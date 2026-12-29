# SPDX-License-Identifier: MIT
"""Bounded startup diagnostics for a single application in the disposable lab."""
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import time

STAGES = ('install', 'update', 'rollback')
CHECKPOINTS = (10, 30, 80)
LIMIT = 90
MODULES = ('winex11.so', 'qt6core.dll', 'qt6gui.dll', 'qt6quick.dll', 'qwindows.dll',
           'opengl32.dll', 'libglx.so.0', 'libegl.so.1', 'libgl.so.1', 'libgallium')
WM_REQUEST = re.compile(rb':trace:x11drv:window_set_wm_state window [0-9a-fA-Fx]+/([0-9a-fA-F]{1,8}), '
                        rb'requesting WM_STATE (?:0x)?([013]) -> (?:0x)?([013]) serial ([0-9]{1,12}),')
WGL = {b'x11drv_context_create': ('gl-create', 'glx'),
       b'x11drv_context_activate': ('gl-bind', 'glx'),
       b'egldrv_context_create': ('gl-create', 'egl'),
       b'egldrv_context_activate': ('gl-bind', 'egl')}


class Log:
    def __init__(self, stage, start):
        if stage not in STAGES:
            raise ValueError('unknown launch phase')
        self.stage, self.start = stage, start

    def __call__(self, kind, **fields):
        ms = round(1000 * (time.monotonic() - self.start))
        print('KW-DIAG', 'phase='+self.stage, 'ms='+str(ms), kind,
              *(f'{k}={v}' for k, v in fields.items()), flush=True)


def filter_trace(stream, log):
    """Only emit allowlisted markers. Always drain the pipe, even after the cap."""
    seen = set()
    requests = 0
    for line in iter(lambda: stream.readline(8192), b''):
        if b':trace:wgl:' in line:
            fn = line.partition(b':trace:wgl:')[2].split(b' ', 1)[0]
            if fn in WGL and fn not in seen:
                kind, backend = WGL[fn]
                log(kind, backend=backend)
                seen.add(fn)
        elif b'requesting WM_STATE' in line:
            match = WM_REQUEST.search(line)
            if match and requests < 64:
                xid, old, new, serial = match.groups()
                log('wine-wm', xid=int(xid, 16), old=int(old), new=int(new), serial=int(serial))
                requests += 1
                if requests == 64:
                    log('wine-limit', limit=64)


def modules(proc):
    with (proc/'maps').open('rb') as maps:
        names = {line.rsplit(b'/', 1)[-1].strip().lower() for line in maps if b'/' in line}
    return {key for key in MODULES if any(name.startswith(key.encode()) for name in names)}


def threads(proc, log):
    try:
        entries = sorted((proc/'task').iterdir(), key=lambda path: int(path.name))
    except OSError:
        log('threads', status='unavailable')
        return
    log('threads', total=len(entries), limit=128, hz=os.sysconf('SC_CLK_TCK'))
    for task in entries[:128]:
        try:
            # No command lines, thread names, titles or contents of memory.
            fields = (task/'stat').read_bytes().rsplit(b') ', 1)[1].split()
            wait = (task/'wchan').read_text().strip()
            log('thread', tid=int(task.name), state=fields[0].decode('ascii'),
                ticks=int(fields[11])+int(fields[12]),
                wait=wait if re.fullmatch('[a-zA-Z0-9_.]{1,64}', wait) else 'unknown')
        except (OSError, IndexError, ValueError):
            continue  # short-lived thread


def probe(command):
    try:
        result = sp.run(command, stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=1)
        return 'ok' if not result.returncode else 'error'
    except sp.TimeoutExpired:
        return 'timeout'
    except OSError:
        return 'unavailable'


def snapshot(proc, log, checkpoint):
    log('sample', at=checkpoint, alive=int(proc.is_dir()))
    try:
        memory = Path('/proc/meminfo').read_text().splitlines()
        for line in memory:
            if line.startswith('MemAvailable:'):
                log('memory', available_kib=int(line.split()[1]))
    except (OSError, ValueError, IndexError):
        pass
    threads(proc, log)
    gnome = 'GNOME' in os.environ.get('XDG_CURRENT_DESKTOP', '').split(':')
    name, path = ('org.gnome.Shell', '/org/gnome/Shell') if gnome else ('org.kde.KWin', '/KWin')
    x11 = probe([sys.executable, str(Path(__file__).with_name('window.py')), '--ping'])
    wm = probe(['gdbus', 'call', '--session', '--dest', name, '--object-path', path,
                '--method', 'org.freedesktop.DBus.Peer.Ping'])
    log('ping', at=checkpoint, x11=x11, wm=name, dbus=wm)


def monitor(pid, log):
    proc = Path('/proc')/str(pid)
    checkpoints = iter(CHECKPOINTS)
    next_sample = next(checkpoints)
    seen = set()
    log('start', pid=pid, timeout=LIMIT)
    # A stalled X server must not block thread snapshots or the 90 s verdict.
    with sp.Popen([sys.executable, str(Path(__file__).with_name('window.py')),
                   log.stage, str(log.start)], stderr=sp.DEVNULL) as watcher:
        try:
            while True:
                elapsed = time.monotonic() - log.start
                if elapsed >= LIMIT:
                    log('timeout', seconds=LIMIT)
                    snapshot(proc, log, 'timeout')
                    return 1
                if elapsed >= next_sample:
                    snapshot(proc, log, next_sample)
                    next_sample = next(checkpoints, LIMIT)
                try:
                    new = modules(proc) - seen
                    if new:
                        log('mapped', modules=','.join(sorted(new)))
                        seen.update(new)
                except OSError:
                    pass
                try:
                    rc = watcher.wait(timeout=min(.2, next_sample - elapsed))
                except sp.TimeoutExpired:
                    continue
                if rc and time.monotonic() - log.start >= LIMIT:
                    continue
                if rc:
                    log('observer-error', rc=rc)
                    snapshot(proc, log, 'error')
                    return 1
                return 0
        finally:
            if watcher.poll() is None:
                watcher.kill()


if __name__ == '__main__':
    if os.environ.get('HOME') != '/home/lab' or os.environ.get('XDG_RUNTIME_DIR') != '/tmp/runtime':
        raise SystemExit('Expected isolated lab')
    _, stage, start, source = sys.argv
    logger = Log(stage, float(start))
    if source == 'trace':
        filter_trace(sys.stdin.buffer, logger)
    else:
        sys.exit(monitor(int(source), logger))
