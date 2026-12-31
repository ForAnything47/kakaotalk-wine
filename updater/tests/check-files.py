# SPDX-License-Identifier: MIT
"""Publish synthetic file lists to Wine on smoke.sh's private X server."""
import os
import shutil
from PIL import Image
from pathlib import Path
import subprocess
import time

from Xlib import X, Xatom, display
from Xlib.protocol import event

if (os.getenv('WINEPREFIX'), os.getenv('HOME'), Path.cwd()) != ('/tmp/prefix', '/tmp/home', Path('/test')):
    raise SystemExit('only run in smoke.sh')

d = display.Display()
clip = d.intern_atom('CLIPBOARD')
targets = d.intern_atom('TARGETS')
uris = d.intern_atom('text/uri-list')
effect = d.intern_atom('Preferred DropEffect')


def check(mode, data):
    owner = d.screen().root.create_window(0, 0, 1, 1, 0, X.CopyFromParent)
    payload = {uris: data}
    if mode in 'pgrhwf':
        payload[d.intern_atom('UTF8_STRING')] = data
    if mode == 't':
        payload = {d.intern_atom('UTF8_STRING'): '한글'.encode()}
    if mode == 'i':
        payload = {d.intern_atom('image/png'): data}
    if mode == 'n':
        payload[effect] = (4).to_bytes(4, 'little')  # preserve an explicit DROPEFFECT_LINK
    owner.set_selection_owner(clip, X.CurrentTime)
    d.sync()
    if d.get_selection_owner(clip) != owner:
        raise RuntimeError('failed to own isolated clipboard')
    exe = 'paste/KakaoTalkUI.exe' if mode in 'pgrhtif' else 'files.exe'
    proc = subprocess.Popen(['wine', exe], env=dict(os.environ, KW_FILE_TEST=mode))
    try:
        until = time.monotonic() + 12
        while proc.poll() is None:
            if time.monotonic() >= until:
                raise RuntimeError(('clipboard timeout', mode))
            while d.pending_events():
                e = d.next_event()
                if e.type != X.SelectionRequest or e.owner != owner:
                    continue
                prop = e.property or e.target
                if e.target == targets:
                    e.requestor.change_property(prop, Xatom.ATOM, 32, [targets, *payload])
                elif e.target in payload:
                    e.requestor.change_property(prop, e.target, 8, payload[e.target])
                else:
                    prop = X.NONE
                e.requestor.send_event(event.SelectionNotify(time=e.time, requestor=e.requestor,
                    selection=e.selection, target=e.target, property=prop))
                d.flush()
            time.sleep(.005)
        if proc.returncode:
            raise RuntimeError(('clipboard fixture', mode, proc.returncode))
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        owner.destroy()
        d.sync()


pdf = Path('sample.pdf')
md = Path('한글 파일.md')
dest = Path('received')
dest.mkdir(exist_ok=True)
for path, data in [(pdf, b'%PDF-1.4\n'), (md, b'# test\n')]:
    path.write_bytes(data)
    (dest / path).unlink(missing_ok=True)
first = pdf.absolute().as_uri().encode()
check('s', first + b'\n' + md.absolute().as_uri().encode() + b'\n')
for path in (pdf, md):
    if (dest / path).read_bytes() != path.read_bytes():
        raise RuntimeError('shell paste changed file contents')
check('c', first)
# Exceed the initial 4096-WCHAR buffer and keep the last path intact.
check('l', (first + b'\n') * 256)
for suffix in (b'%00other', b'\0other', b'%GG', b'%'):
    check('u', first + suffix)
check('n', first + b'\r\n')
check('u', b'https://example.invalid/document\r\n')
# Only the disposable fixture uses the same process and window class as the client.
photo = Path('photo.png')
Image.new('RGB', (2, 2), 'green').save(photo)
Path('paste').mkdir(exist_ok=True)
shutil.copyfile('files.exe', 'paste/KakaoTalkUI.exe')
files = b'\r\n'.join(p.absolute().as_uri().encode() for p in (pdf, md, photo))
for mode in 'pgrhw':
    check(mode, files)
# A web URL or directory must not intercept a normal paste or its repeats.
check('f', b'https://example.invalid/document')
check('f', dest.absolute().as_uri().encode())
check('t', b'')
check('i', photo.read_bytes())
print('PASS Ctrl+V file drop, both message APIs, refusal, repeat, modifiers, other app, text and PNG')
d.close()
print('PASS shell file paste, Unicode paths, copy effect, native effect, long list, invalid paths and non-file URL')
