import dbus,dbus.service,dbus.mainloop.glib
from gi.repository import GLib
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus=dbus.SessionBus()
iface='org.kde.StatusNotifierWatcher'
class Watch(dbus.service.Object):
 @dbus.service.method(iface,in_signature='s',out_signature='',sender_keyword='sender')
 def RegisterStatusNotifierItem(self,svc,sender=None):
  print('registered',sender,svc,flush=True)
  open('db','w').write(str(svc) if svc.startswith(":") else str(sender))
 @dbus.service.method('org.freedesktop.DBus.Properties',in_signature='ss',out_signature='v')
 def Get(self,iface,p):
  if p=='ProtocolVersion':return dbus.Int32(0)
  if p=='IsStatusNotifierHostRegistered':return dbus.Boolean(True)
  return dbus.Array([],signature='s')
n=dbus.service.BusName(iface,bus)
w=Watch(bus,'/StatusNotifierWatcher')
GLib.MainLoop().run()
