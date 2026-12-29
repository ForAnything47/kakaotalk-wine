# SPDX-License-Identifier: MIT
"""Observe X11 transitions without changing the mapped-window pass criterion."""
from collections import defaultdict, deque
import os
import sys
import time
from Xlib import X, Xatom, display, error
from startup import LIMIT, Log

EVENTS = {X.CreateNotify: 'create', X.MapNotify: 'map', X.UnmapNotify: 'unmap',
          X.DestroyNotify: 'destroy', X.ReparentNotify: 'reparent'}


def observe(d, log):
    root = d.screen().root
    clients = d.intern_atom('_NET_CLIENT_LIST')
    root.change_attributes(event_mask=X.SubstructureNotifyMask)
    d.sync()
    log('x-ready')
    known = {}
    pending = defaultdict(lambda: deque(maxlen=8))
    budget = 128

    def record(event, xid, **fields):
        nonlocal budget
        if budget:
            log(event, xid=xid, **fields)
            budget -= 1
            if not budget:
                log('x-limit', limit=128)

    def drain_events():
        # Root catches creation. Track the client itself once KWin reparents it.
        for _ in range(min(512, d.pending_events())):
            event = d.next_event()
            if event.type not in EVENTS:
                continue
            xid = event.window.id
            kind = EVENTS[event.type]
            if xid in known:
                if getattr(event, 'event', None) != root:
                    record(kind, xid)
            elif kind != 'destroy' and len(pending) < 256:
                pending[xid].append((kind, round(1000*(time.monotonic()-log.start))))
            if kind == 'destroy':
                known.pop(xid, None)
                pending.pop(xid, None)

    while time.monotonic() - log.start < LIMIT:
        drain_events()
        prop = root.get_full_property(clients, Xatom.WINDOW)
        ids = {w.id for w in root.query_tree().children}
        if prop is not None:
            ids.update(prop.value)
        visible = None
        for xid in ids:
            try:
                window = d.create_resource_object('window', xid)
                if xid not in known:
                    if 'kakaotalkui.exe' not in (v.lower() for v in window.get_wm_class() or ()):
                        continue
                    window.change_attributes(event_mask=X.StructureNotifyMask)
                    known[xid] = None
                    for kind, stamp in pending.pop(xid, ()):
                        record(kind, xid, observed_ms=stamp)
                # A transient client may be destroyed between discovery and GetGeometry.
                try:
                    rect = window.get_geometry()
                except error.BadDrawable:
                    record('gone-before-geometry', xid)
                    known.pop(xid, None)
                    continue
                state = window.get_attributes().map_state
                current = (rect.width, rect.height, state)
                if known[xid] != current:
                    record('geometry', xid, width=rect.width, height=rect.height, state=state)
                    known[xid] = current
                if state == X.IsViewable and rect.width >= 350 and rect.height >= 450:
                    visible = xid, rect.width, rect.height
            except error.BadWindow:
                continue
        # A MapNotify can arrive during the geometry/attribute round trips.
        # Drain the queue again before returning the successful observation.
        drain_events()
        if visible and time.monotonic() - log.start < LIMIT:
            xid, width, height = visible
            log('visible', xid=xid, width=width, height=height)
            print(f'PASS KakaoTalk window {width}x{height}', flush=True)
            return
        time.sleep(.1)
    sys.exit(2)


if __name__ == '__main__':
    if os.environ.get('HOME') != '/home/lab' or os.environ.get('XDG_RUNTIME_DIR') != '/tmp/runtime':
        raise SystemExit('Expected isolated lab')
    connection = display.Display()
    if sys.argv[1:] == ['--ping']:
        connection.sync()
    else:
        log = Log(sys.argv[1], float(sys.argv[2]))
        try:
            observe(connection, log)
        except Exception as exc:
            frame = exc.__traceback__
            line = 0
            while frame:
                if frame.tb_frame.f_code.co_filename == __file__:
                    line = frame.tb_lineno
                frame = frame.tb_next
            log('observer-exception', kind_name=type(exc).__name__, line=line)
            raise
