# SPDX-License-Identifier: MIT
"""Observe only synthetic windows and the disposable Wine clipboard in smoke.sh."""
import io
import os
from pathlib import Path
import subprocess
import time
from PIL import Image
from Xlib import display, X, error

if (os.getenv('WINEPREFIX'), os.getenv('HOME'), Path.cwd()) != ('/tmp/prefix','/tmp/home',Path('/test')):
    raise SystemExit('only run in smoke.sh')
d = display.Display()
root = d.screen().root
receiver = root.create_window(0,0,1,1,0,X.CopyFromParent)
atom = d.intern_atom
clip = atom('CLIPBOARD')
done = Path('visual.done')
paint = Path('visual.paint')
clients = {}


def read(name):
    target = atom(name)
    prop = atom('KW_FIXTURE')
    receiver.delete_property(prop)
    receiver.convert_selection(clip, target, prop, X.CurrentTime)
    d.flush()
    until = time.monotonic()+3
    while time.monotonic()<until:
        while d.pending_events():
            e = d.next_event()
            if e.type == X.SelectionNotify and e.target == target:
                if e.property != prop:
                    raise RuntimeError('format unavailable: '+name)
                return receiver.get_full_property(prop, X.AnyPropertyType).value
        time.sleep(.01)
    raise RuntimeError('clipboard timeout: '+name)


def windows(proc):
    found = {}
    until = time.monotonic()+6
    while time.monotonic()<until and proc.poll() is None:
        for w in root.query_tree().children:
            try:
                if w.get_attributes().map_state != X.IsViewable:
                    continue
                prop = w.get_full_property(atom('_NET_WM_NAME'), X.AnyPropertyType)
                name = bytes(prop.value).decode(errors='replace') if prop else ''
                if name in ('probe-tooltip','probe-notification','probe-control') and name not in found:
                    # The client has not painted. Check the transparent background itself.
                    image = w.get_image(0,0,4,4,X.ZPixmap,0xffffffff)
                    clients[name] = w
                    found[name] = (image.depth, set(image.data[3::4]))
            except error.BadWindow:
                continue
        if len(found)==3 and d.get_selection_owner(clip):
            return found
        time.sleep(.02)
    raise RuntimeError(('missing windows',found,proc.poll()))


def check_frame(name):
    parent = clients[name]
    until = time.monotonic()+4
    samples = []
    while time.monotonic()<until:
        samples.clear()
        for w in [parent, *parent.query_tree().children]:
            if w.get_attributes().map_state != X.IsViewable:
                continue
            geom = w.get_geometry()
            if geom.width < 32 or geom.height < 32:
                continue
            center = w.get_image(geom.width//2,geom.height//2,1,1,X.ZPixmap,0xffffffff)
            edge = w.get_image(1,1,1,1,X.ZPixmap,0xffffffff)
            samples.append((center.depth,center.data.hex(),edge.data.hex()))
            if center.data.hex() == '00ff00ff':
                if center.depth!=32 or edge.data[3]!=0:
                    raise RuntimeError(('opaque edge',name,samples))
                return
        time.sleep(.03)
    raise RuntimeError(('missing first GL frame',name,samples))


for enabled in ('0','1'):
    paint.unlink(missing_ok=True)
    done.unlink(missing_ok=True)
    env = dict(os.environ, KW_VISUAL_TEST='1', WINE_QT_TOOLTIP_ALPHA=enabled,
               WINE_QT_NOTIFICATION_ALPHA=enabled)
    proc = subprocess.Popen(['wine','visual.exe'],env=env)
    try:
        observed = windows(proc)
        for name, (depth, alpha) in observed.items():
            transparent = enabled=='1' and name!='probe-control'
            if depth != (32 if transparent else 24) or (transparent and alpha!={0}):
                raise RuntimeError(('unexpected popup alpha',enabled,observed))
        if enabled=='1':
            paint.touch()
            for name in ('probe-tooltip','probe-notification'):
                check_frame(name)
            print('PASS first GL frame, transparent edge and opaque center')
            targets = list(read('TARGETS'))
            expected = bytes.fromhex('ff0000 00ff00 ffff00 0000ff ffffff 000000')
            for mime, fmt in [('image/png','PNG'),('image/bmp','BMP')]:
                if targets.count(atom(mime)) != 1:
                    raise RuntimeError(('unexpected targets',mime,targets.count(atom(mime))))
                with Image.open(io.BytesIO(read(mime))) as image:
                    if image.format!=fmt or image.size!=(3,2) or image.convert('RGB').tobytes()!=expected:
                        raise RuntimeError('pixel mismatch: '+mime)
            if bytes(read('UTF8_STRING')).decode().rstrip('\0') != '한글 A':
                raise RuntimeError('clipboard text mismatch')
            print('PASS clipboard PNG/BMP pixels and Korean text')
    finally:
        done.touch()
        try:
            code = proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
    if code:
        raise RuntimeError(('fixture',code))
    time.sleep(.25)
print('PASS tooltip and notification unpainted alpha, disabled and ordinary controls')
