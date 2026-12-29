#define TEST_TOUCH_DEVICE
#include "../touch-device.c"
#include <assert.h>
int main(void)
{
    XITouchClassInfo touch = {.type=XITouchClass, .mode=XIDirectTouch};
    XIAnyClassInfo *classes[] = {(XIAnyClassInfo *)&touch};
    XIDeviceInfo info = {.enabled=True, .use=XISlavePointer, .attachment=2,
                         .num_classes=1, .classes=classes};
    assert(!direct_touch(NULL,0));
    assert(direct_touch(&info,1));
    touch.mode = XIDependentTouch;
    assert(!direct_touch(&info,1));
    touch.mode = XIDirectTouch;
    info.enabled = False;
    assert(!direct_touch(&info,1));
    info.enabled = True;
    info.use = XIMasterPointer;
    assert(!direct_touch(&info,1));
    info.use = XISlavePointer;
    info.attachment = 0;
    assert(!direct_touch(&info,1));
    return 0;
}
