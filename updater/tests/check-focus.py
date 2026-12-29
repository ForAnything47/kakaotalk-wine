"""Only the opt-in, nonactivating Qt popup should use ICCCM No Input."""
import os
import subprocess
import time
from Xlib import display, X, error

d = display.Display()
root = d.screen().root
if os.environ.get('WINEPREFIX') != '/tmp/prefix' or os.environ.get('HOME') != '/tmp/home':
    raise RuntimeError('only run in smoke.sh')
for enabled in ('0', '1'):
    proc = subprocess.Popen(['wine','KakaoTalkUI.exe'],
        env=dict(os.environ, KAKAO_FOCUS_FIXTURE='1', WINE_QT_MENU_NOFOCUS=enabled))
    observed = {}
    for attempt in range(250):
        time.sleep(.025)
        try:
            for w in root.query_tree().children:
                if w.get_attributes().map_state != X.IsViewable:
                    continue
                prop = w.get_full_property(d.intern_atom('_NET_WM_NAME'), X.AnyPropertyType)
                name = bytes(prop.value).decode('utf-8',errors='replace') if prop else ''
                if name not in ('probe-menu','probe-active','probe-other'):
                    continue
                protocols = {d.get_atom_name(a) for a in w.get_wm_protocols()}
                observed[name] = (w.get_wm_hints().input, protocols)
        except error.BadWindow:
            continue
        if len(observed) == 3:
            break
    if proc.wait(timeout=6) or len(observed) != 3:
        raise RuntimeError(('missing focus fixture', observed))
    for name, (accept, protocols) in observed.items():
        expected = {'WM_DELETE_WINDOW','_NET_WM_PING','WM_TAKE_FOCUS'}
        if enabled == '1' and name == 'probe-menu':
            expected.remove('WM_TAKE_FOCUS')
        if accept or protocols != expected:
            raise RuntimeError((enabled,name,accept,protocols))
print('PASS Qt popup focus protocol and controls')
