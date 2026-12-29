/* One-shot XInput2 capability check. No event selection or input logging. */
#include <X11/Xlib.h>
#include <X11/extensions/XInput2.h>

static int direct_touch(const XIDeviceInfo *devices, int n)
{
    for (int i = 0; i < n; ++i)
    {
        const XIDeviceInfo *dev = &devices[i];
        if (!dev->enabled || dev->use != XISlavePointer || !dev->attachment) continue;
        for (int j = 0; j < dev->num_classes; ++j)
        {
            const XIAnyClassInfo *cls = dev->classes[j];
            if (cls->type == XITouchClass && ((const XITouchClassInfo *)cls)->mode == XIDirectTouch)
                return 1;
        }
    }
    return 0;
}

#ifndef TEST_TOUCH_DEVICE
int main(void)
{
    Display *display = XOpenDisplay(NULL);
    int op, event, error, major = 2, minor = 2, n = 0, status = 2;
    if (!display) return status;
    if (XQueryExtension(display, "XInputExtension", &op, &event, &error) &&
        XIQueryVersion(display, &major, &minor) == Success &&
        (major > 2 || (major == 2 && minor >= 2)))
    {
        XIDeviceInfo *devices = XIQueryDevice(display, XIAllDevices, &n);
        if (devices)
        {
            status = !direct_touch(devices, n);
            XIFreeDeviceInfo(devices);
        }
    }
    XCloseDisplay(display);
    return status;
}
#endif
