"""Exercise the private virtual Xwayland server and the local tray fixture only."""
from pathlib import Path
import os
import subprocess
import time
import struct
import dbus
from Xlib import X, Xatom, display, protocol
from Xlib.ext import xtest

d = display.Display()
r = d.screen().root
atom = d.intern_atom

def wait(test, step):
    for _ in range(200):
        if test():
            return
        time.sleep(.04)
    raise RuntimeError(step)

def prop(w, name):
    p = w.get_full_property(atom(name), X.AnyPropertyType)
    return p.value[0] if p else None

def send(w, name, value):
    ev = protocol.event.ClientMessage(window=w, client_type=atom(name), data=(32,[value,0,0,0,0]))
    r.send_event(ev, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
    d.sync()

def click(w):
    send(w, '_NET_ACTIVE_WINDOW', 2)
    wait(lambda: prop(r, '_NET_ACTIVE_WINDOW') == w.id, 'cannot focus fixture')
    time.sleep(.3)
    pos = r.translate_coords(w, 60, 95)
    xtest.fake_input(d, X.MotionNotify, x=pos.x, y=pos.y)
    for t in (X.ButtonPress, X.ButtonRelease):
        d.sync()
        time.sleep(.1)
        xtest.fake_input(d, t, 1)
    d.sync()
    time.sleep(.3)

def main_window():
    return next((w for w in r.query_tree().children if w.get_wm_name() == 'restore-test'), None)

with open('restore.trace','w') as log:
    p = subprocess.Popen(['wine','KakaoTalkUI.exe'], stderr=log,
                         env=dict(os.environ, WINEDEBUG='-all,+x11drv,+event,+win'))
    wait(lambda: Path('db').exists() and Path('db').stat().st_size, 'tray registration')
    wait(main_window, 'fixture missing')
    w = main_window()
    bus = dbus.SessionBus()
    sni = dbus.Interface(bus.get_object(Path('db').read_text(), '/StatusNotifierItem'),
                         'org.kde.StatusNotifierItem')
    click(w)
    # Seed a real, deliberately old X timestamp before moving to the other app.
    w.change_attributes(event_mask=X.PropertyChangeMask)
    w.change_property(atom("_TEST_CLOCK"), Xatom.CARDINAL, 32, [1])
    d.sync()
    while True:
        ev = d.next_event()
        if ev.type == X.PropertyNotify and ev.atom == atom("_TEST_CLOCK"):
            break
    w.change_property(atom("_NET_WM_USER_TIME"), Xatom.CARDINAL, 32, [ev.time])
    d.sync()
    old = prop(w, '_NET_WM_USER_TIME')
    if not old:
        raise RuntimeError('missing initial time')
    send(w, 'WM_CHANGE_STATE', 3)
    wait(lambda: prop(w, 'WM_STATE') == 3, 'minimize')
    other = r.create_window(30,100,280,280,0,X.CopyFromParent, event_mask=X.ButtonPressMask)
    other.set_wm_class('user-app','user-app')
    other.map()
    d.sync()
    time.sleep(.4)
    click(other)
    sni.Activate(600,780)
    time.sleep(.18)
    if prop(w, 'WM_STATE') != 3 or prop(r, '_NET_ACTIVE_WINDOW') != other.id:
        raise RuntimeError('unexpected activation on first click')
    sni.Activate(600,780)
    time.sleep(.65)
    new = prop(w, '_NET_WM_USER_TIME')
    if (not new or not 0 < ((new-old) & 0xffffffff) < 30000 or prop(w, 'WM_STATE') != 1 or
            prop(r, '_NET_ACTIVE_WINDOW') != w.id):
        raise RuntimeError(f'restore failed {old} -> {new}, active={prop(r,"_NET_ACTIVE_WINDOW")==w.id}')
    # Keep the main window mapped. Only focus moves to a different client.
    click(w)
    click(other)
    if prop(w, 'WM_STATE') != 1 or w.get_attributes().map_state != X.IsViewable:
        raise RuntimeError('expected a visible background window')
    sni.Activate(600,780)
    time.sleep(.18)
    if prop(r, '_NET_ACTIVE_WINDOW') != other.id:
        raise RuntimeError('background window activated on single click')
    sni.Activate(600,780)
    time.sleep(.65)
    if prop(r, '_NET_ACTIVE_WINDOW') != w.id or prop(w, 'WM_STATE') != 1:
        raise RuntimeError('tray focus failed for unminimized window')
    if Path('restore.trace').read_text(errors='replace').count('tray input credit hwnd') != 1:
        raise RuntimeError('expected exactly one tray input credit')
    print('PASS tray focus without minimizing')
    # A restored window must follow KWin moves, including Win32 client hit tests.
    for x, y in ((475,230), (110,95)):
        ev = protocol.event.ClientMessage(window=w, client_type=atom('_NET_MOVERESIZE_WINDOW'),
            data=(32,[1 | (1<<8) | (1<<9) | (2<<12), x, y, 0, 0]))
        r.send_event(ev, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        d.sync()
        wait(lambda: abs(r.translate_coords(w,0,0).x-x)<50, 'window failed to move')
        time.sleep(.4)
        mark = Path('position.bin')
        mark.unlink(missing_ok=True)
        click(w)
        wait(lambda: mark.exists() and mark.stat().st_size == 16, 'missing Win32 click after move')
        left, top, px, py = struct.unpack('<4i',mark.read_bytes())
        origin = r.translate_coords(w,0,0)
        if abs(px-origin.x-60)>2 or abs(py-origin.y-95)>2 or abs(left-origin.x)>48 or abs(top-origin.y)>72:
            raise RuntimeError(f'stale Win32 geometry {left},{top} click {px},{py} X11 {origin.x},{origin.y}')
    print('PASS Win32 client clicks after moving restored window')
    # The virtual display belongs to the private KWin and D-Bus in smoke.sh.
    assert os.environ['WINEPREFIX']=='/tmp/prefix' and os.environ['XDG_RUNTIME_DIR']=='/tmp/runtime'
    def dpms(state):
        subprocess.run(['kscreen-doctor','--dpms',state], check=True, timeout=6,
            env=dict(os.environ, WAYLAND_DISPLAY=os.environ['TEST_WAYLAND'], QT_QPA_PLATFORM='wayland'))
    def client(mode):
        subprocess.run(['wine','KakaoTalkUI.exe'], check=True, timeout=6,
            env=dict(os.environ, RESTORE_TEST_MODE=mode))
    client('H')
    wait(lambda: prop(w,'WM_STATE') is None and w.get_attributes().map_state == X.IsUnmapped, 'fixture not hidden')
    dpms('off')
    try:
        time.sleep(.5)
        client('M')
        wait(lambda: atom('_NET_WM_STATE_HIDDEN') in getattr(
             w.get_full_property(atom('_NET_WM_STATE'), X.AnyPropertyType), 'value', []), 'no hidden state')
        missing = prop(w, 'WM_STATE') is None
    finally:
        dpms('on')
    send(w, '_NET_ACTIVE_WINDOW', 2)
    wait(lambda: prop(w,'WM_STATE')==1 and prop(r,'_NET_ACTIVE_WINDOW')==w.id, 'desktop failed to restore')
    time.sleep(.8)
    client('Q')  # Verify Win32 state before any mouse or configure event.
    trace = Path('restore.trace').read_text(errors='replace')
    if missing and 'armed KWin restore check' in trace:
        if trace.count('armed KWin restore check')!=1 or trace.count('checking deferred KWin restore')!=1:
            raise RuntimeError('one-shot restore check did not run exactly once')
        print('PASS one-shot KWin restore without input')
    else:
        print('PASS Win32 restore without input (no deferred timer needed)')
    send(w, '_NET_CLOSE_WINDOW', 0)
    if p.wait(timeout=6):
        raise RuntimeError('fixture exit')
if Path('restore.trace').read_text(errors='replace').count('tray restore user time') != 1:
    raise RuntimeError('expected one user time update')
print('PASS tray double click and KWin focus')
