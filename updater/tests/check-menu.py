from pathlib import Path
import time
import subprocess
import os
from Xlib import X, display, protocol

d = display.Display()
root = d.screen().root
def atom(s):
    return d.intern_atom(s)
def prop(w, s):
    value = w.get_full_property(atom(s), X.AnyPropertyType)
    return list(value.value) if value else []

other = root.create_window(500, 150, 210, 200, 0, X.CopyFromParent)
other.set_wm_class('test', 'test')
other.map()
d.sync()
with open('menu.trace', 'w') as out:
    p = subprocess.Popen(['wine', 'menu.exe'], stderr=out,
                         env=dict(os.environ, WINEDEBUG='-all,+x11drv,+event,+msg'))
    for _ in range(200):
        active = prop(root, '_NET_ACTIVE_WINDOW')
        if active and active[0]:
            w = d.create_resource_object('window', active[0])
            if atom('_NET_WM_WINDOW_TYPE_POPUP_MENU') in prop(w, '_NET_WM_WINDOW_TYPE'):
                if w.get_attributes().override_redirect:
                    raise RuntimeError('unmanaged menu')
                break
        time.sleep(.05)
    else:
        raise RuntimeError('missing active popup')
    time.sleep(.2)
    ev = protocol.event.ClientMessage(window=other, client_type=atom('_NET_ACTIVE_WINDOW'),
                                     data=(32, [2, 0, 0, 0, 0]))
    root.send_event(ev, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
    d.sync()
    if p.wait(timeout=8) or prop(root, '_NET_ACTIVE_WINDOW') != [other.id]:
        raise RuntimeError('focus was not retained')
log = Path('menu.trace').read_text(errors='replace')
if not all(x in log for x in ['managed tray menu', 'lost focus', 'WM_CANCELMODE']):
    raise RuntimeError('menu event missing')
print('PASS tray menu')
