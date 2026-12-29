# SPDX-License-Identifier: MIT
"""Query GLX on Wine's X display. The live ISOs do not all include glxinfo."""
import ctypes as c

ptr, xid, integer = c.c_void_p, c.c_ulong, c.c_int
x11 = c.CDLL('libX11.so.6')
gl = c.CDLL('libGL.so.1')


class VisualInfo(c.Structure):
    # Prefix of XVisualInfo returned by glXChooseVisual.
    _fields_ = [('visual', ptr), ('visualid', xid), ('screen', integer), ('depth', integer)]


def bind(lib, name, result, *args):
    func = getattr(lib, name)
    func.restype, func.argtypes = result, args
    return func


display = bind(x11, 'XOpenDisplay', ptr, c.c_char_p)(None)
if not display:
    raise SystemExit('No X display')
screen = bind(x11, 'XDefaultScreen', integer, ptr)(display)
attrs = (integer * 2)(4, 0)  # GLX_RGBA, None
visual = bind(gl, 'glXChooseVisual', c.POINTER(VisualInfo), ptr, integer, ptr)(display, screen, attrs)
if not visual:
    raise SystemExit('No GLX RGB visual')
root = bind(x11, 'XDefaultRootWindow', xid, ptr)(display)
pixmap = bind(x11, 'XCreatePixmap', xid, ptr, xid, integer, integer, integer)(
    display, root, 16, 16, visual.contents.depth)
buf = bind(gl, 'glXCreateGLXPixmap', xid, ptr, ptr, xid)(display, visual, pixmap)
ctx = bind(gl, 'glXCreateContext', ptr, ptr, ptr, ptr, integer)(display, visual, None, 1)
current = bind(gl, 'glXMakeCurrent', integer, ptr, xid, ptr)
if not ctx or not buf or not current(display, buf, ctx):
    raise SystemExit('Cannot bind GLX context')
renderer = bind(gl, 'glGetString', c.c_char_p, integer)(0x1F01)
print('OpenGL renderer string:', renderer.decode(), flush=True)
current(display, 0, None)
bind(gl, 'glXDestroyContext', None, ptr, ptr)(display, ctx)
bind(gl, 'glXDestroyGLXPixmap', None, ptr, xid)(display, buf)
bind(x11, 'XFreePixmap', None, ptr, xid)(display, pixmap)
bind(x11, 'XFree', integer, ptr)(visual)
bind(x11, 'XCloseDisplay', integer, ptr)(display)
