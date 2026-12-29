#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Run only under make check-startup in the empty, networkless KWin session."""
import os
from pathlib import Path
import socket
import subprocess as sp
import sys
import time

from Xlib import X, display
from Xlib.xobject.drawable import Window
from unittest.mock import patch

if Path.cwd() != Path('/home/lab') or os.getenv('XDG_RUNTIME_DIR') != '/tmp/runtime':
    raise SystemExit('Expected isolated lab')

with open('lifecycle.log', 'w') as output:
    os.dup2(output.fileno(), 1)
    os.dup2(output.fileno(), 2)


def launch(phase, name, **env):
    with open(name, 'w') as capture:
        return sp.Popen([sys.executable, '/src/tools/startup.py', phase, str(time.monotonic()),
                         str(os.getpid())], env=dict(os.environ, **env), stdout=capture)


def client(size):
    win = root.create_window(5, 5, size, size, 0, X.CopyFromParent, X.InputOutput, X.CopyFromParent)
    win.set_wm_class('kakaotalkui.exe', 'KakaoTalkUI.exe')
    win.set_wm_name('PRIVATE-FIXTURE-TITLE')
    d.sync()
    return win


d = display.Display()
root = d.screen().root
# The client can disappear after WM_CLASS was read but before GetGeometry.
# Force that race and require an independently mapped successor to pass.
from window import observe
from startup import Log


def check_disappearing_client():
    transient = client(50)
    successor = client(585)
    original = Window.get_geometry
    events = []
    log = Log('install', time.monotonic())

    def capture(kind, **fields):
        events.append((kind, fields.get('xid')))
        log(kind, **fields)

    capture.start = log.start

    def destroy_before_query(window):
        if window.id == transient.id:
            transient.destroy()
            successor.map()
            d.sync()
        return original(window)

    with patch.object(Window, 'get_geometry', destroy_before_query):
        observe(d, capture)
    assert ('gone-before-geometry', transient.id) in events
    assert ('visible', successor.id) in events
    successor.destroy()
    d.sync()
    print('PASS vanished client skipped, visible successor required', flush=True)


check_disappearing_client()
# A non-responsive X endpoint must not block the independent watchdog.
with socket.socket(socket.AF_UNIX) as stalled:
    stalled.bind('/tmp/.X11-unix/X182')
    stalled.listen(10)
    frozen = launch('rollback', 'stalled.log', DISPLAY=':182')
    hidden = client(585)
    slow = launch('update', 'slow.log')
    time.sleep(1)
    small = client(50)
    time.sleep(.4)
    small.map()
    d.sync()
    time.sleep(.5)
    small.unmap()
    d.sync()
    time.sleep(.5)
    small.destroy()
    d.sync()
    time.sleep(10)
    assert slow.poll() is None
    hidden.map()
    d.sync()
    assert slow.wait(timeout=6) == 0
    text = Path('slow.log').read_text()
    print(text, flush=True)
    for mark in ('create', 'map', 'unmap', 'destroy', 'geometry', 'visible'):
        assert ' '+mark+' xid=' in text, mark
    assert 'PRIVATE-FIXTURE-TITLE' not in text
    assert 'ping at=10 x11=ok wm=org.kde.KWin dbus=ok' in text
    assert text.count('PASS KakaoTalk window 585x585') == 1
    hidden.destroy()
    d.sync()
    print('PASS delayed mapping, small window, live X11 and KWin, title excluded', flush=True)
    # Reproduce the original symptom with a live server and only unmapped clients.
    small = client(1)
    secondary = client(894)
    secondary.configure(height=630)
    d.sync()
    unseen = launch('install', 'unseen.log')
    assert frozen.wait(timeout=88) == 1
    text = Path('stalled.log').read_text()
    print(text, flush=True)
    assert 'timeout seconds=90' in text and 'PASS KakaoTalk' not in text
    for mark in (10, 30, 80):
        assert f'ping at={mark} x11=timeout wm=org.kde.KWin dbus=ok' in text
    assert text.count('thread tid=') >= 3
    print('PASS stalled X server, independent watchdog', flush=True)
    assert unseen.wait(timeout=30) == 1
    text = Path('unseen.log').read_text()
    print(text, flush=True)
    assert 'width=894 height=630 state=0' in text and 'width=1 height=1 state=0' in text
    assert 'timeout seconds=90' in text and 'PASS KakaoTalk' not in text
    assert 'PRIVATE-FIXTURE-TITLE' not in text
    for mark in (10, 30, 80):
        assert f'ping at={mark} x11=ok wm=org.kde.KWin dbus=ok' in text
    print('PASS unmapped clients on responsive X server', flush=True)
    print('PASS diagnostic fixtures', flush=True)
