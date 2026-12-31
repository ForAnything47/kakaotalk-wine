/* SPDX-License-Identifier: MIT
 * Synthetic Qt-style drop target. Never send input to another window. */
static unsigned int entered, over, left, dropped;
static WCHAR test_mode;
static HWND owner;

static HRESULT WINAPI query(IDropTarget *self, REFIID iid, void **out)
{
    *out = NULL;
    if (!IsEqualIID(iid, &IID_IUnknown) && !IsEqualIID(iid, &IID_IDropTarget)) return E_NOINTERFACE;
    *out = self;
    return S_OK;
}

static ULONG WINAPI retain(IDropTarget *self) { return 2; }
static ULONG WINAPI release(IDropTarget *self) { return 1; }

static HRESULT WINAPI enter(IDropTarget *self, IDataObject *data, DWORD keys, POINTL pt, DWORD *effect)
{
    RECT r;
    POINT p = {pt.x, pt.y};
    CHECK(GetClientRect(owner, &r) && ScreenToClient(owner, &p) && PtInRect(&r, p));
    CHECK(keys == MK_LBUTTON && *effect == DROPEFFECT_COPY);
    ++entered;
    return S_OK;
}

static HRESULT WINAPI drag_over(IDropTarget *self, DWORD keys, POINTL pt, DWORD *effect)
{
    ++over;
    *effect = test_mode == 'r' ? DROPEFFECT_NONE : DROPEFFECT_COPY;
    return S_OK;
}

static HRESULT WINAPI leave(IDropTarget *self)
{
    ++left;
    return S_OK;
}

static HRESULT WINAPI drop(IDropTarget *self, IDataObject *data, DWORD keys, POINTL pt, DWORD *effect)
{
    FORMATETC fmt = {CF_HDROP, NULL, DVASPECT_CONTENT, -1, TYMED_HGLOBAL};
    STGMEDIUM m;
    WCHAR path[MAX_PATH];
    CHECK(keys == MK_LBUTTON && *effect == DROPEFFECT_COPY);
    CHECK(SUCCEEDED(IDataObject_GetData(data, &fmt, &m)));
    CHECK(DragQueryFileW(m.hGlobal, ~0u, NULL, 0) == 3);
    CHECK(DragQueryFileW(m.hGlobal, 0, path, MAX_PATH) && !lstrcmpW(path, L"Z:\\test\\sample.pdf"));
    CHECK(DragQueryFileW(m.hGlobal, 1, path, MAX_PATH) && !lstrcmpW(path, L"Z:\\test\\\xd55c\xae00 \xd30c\xc77c.md"));
    CHECK(DragQueryFileW(m.hGlobal, 2, path, MAX_PATH) && !lstrcmpW(path, L"Z:\\test\\photo.png"));
    ReleaseStgMedium(&m);
    fmt.cfFormat = CF_UNICODETEXT;
    CHECK(FAILED(IDataObject_QueryGetData(data, &fmt)));
    CHECK(OpenClipboard(NULL) && IsClipboardFormatAvailable(CF_UNICODETEXT) && CloseClipboard());
    ++dropped;
    return S_OK;
}

static IDropTargetVtbl methods = {query, retain, release, enter, drag_over, leave, drop};
static IDropTarget receiver = {&methods};

static void paste_test(WCHAR mode)
{
    WNDCLASSW wc = {.lpfnWndProc = DefWindowProcW, .hInstance = GetModuleHandleW(NULL),
                    .lpszClassName = L"Qt6103QWindowOwnDCIcon"};
    BYTE state[256] = {0};
    MSG msg;
    UINT i;
    test_mode = mode;
    CHECK(RegisterClassW(&wc));
    owner = CreateWindowW(wc.lpszClassName, L"Clipboard test", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                          100, 70, 480, 350, NULL, NULL, wc.hInstance, NULL);
    CHECK(owner && SUCCEEDED(RegisterDragDrop(owner, &receiver)));
    SetForegroundWindow(owner);
    SetFocus(owner);
    for (i=0; i<50; ++i)
    {
        while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) DispatchMessageW(&msg);
        if (GetForegroundWindow() == owner && GetFocus() == owner && i >= 10) break;
        Sleep(10);
    }
    CHECK(GetForegroundWindow() == owner && GetFocus() == owner);
    if (mode != 't' && mode != 'i') CHECK(IsClipboardFormatAvailable(CF_HDROP));
    if (mode == 'i') CHECK(IsClipboardFormatAvailable(RegisterClipboardFormatW(L"PNG")));
    if (mode == 't') CHECK(IsClipboardFormatAvailable(CF_UNICODETEXT));
    state[VK_CONTROL] = state[VK_LCONTROL] = 0x80;
    if (mode == 'h') state[VK_SHIFT] = 0x80;
    CHECK(SetKeyboardState(state));
    CHECK(PostMessageW(owner, WM_KEYDOWN, 'V', 1));
    CHECK(PeekMessageW(&msg, owner, WM_KEYDOWN, WM_KEYDOWN, PM_NOREMOVE));
    CHECK(msg.message == WM_KEYDOWN && !entered);
    if (mode == 'g') CHECK(GetMessageW(&msg, owner, WM_KEYDOWN, WM_KEYDOWN) > 0);
    else CHECK(PeekMessageW(&msg, owner, WM_KEYDOWN, WM_KEYDOWN, PM_REMOVE));
    if (mode == 'p' || mode == 'g')
    {
        CHECK(msg.message == WM_NULL && dropped == 1 && entered == 1 && over == 1 && !left);
        CHECK(PostMessageW(owner, WM_KEYDOWN, 'V', 0x40000001));
        CHECK(PeekMessageW(&msg, owner, WM_KEYDOWN, WM_KEYDOWN, PM_REMOVE));
        CHECK(msg.message == WM_NULL && dropped == 1 && entered == 1);
        CHECK(PostMessageW(owner, WM_KEYDOWN, 'V', 1));
        CHECK(PeekMessageW(&msg, owner, WM_KEYDOWN, WM_KEYDOWN, PM_REMOVE));
        CHECK(msg.message == WM_NULL && dropped == 2 && entered == 2 && over == 2 && !left);
    }
    else
    {
        CHECK(msg.message == WM_KEYDOWN && msg.wParam == 'V' && !dropped);
        if (mode == 'r') CHECK(entered == 1 && over == 1 && left == 1);
        else CHECK(!entered);
        CHECK(PostMessageW(owner, WM_KEYDOWN, 'V', 0x40000001));
        CHECK(PeekMessageW(&msg, owner, WM_KEYDOWN, WM_KEYDOWN, PM_REMOVE));
        CHECK(msg.message == WM_KEYDOWN && msg.wParam == 'V' && !dropped);
        CHECK(entered == (mode == 'r' ? 1 : 0));
    }
    CHECK(SUCCEEDED(RevokeDragDrop(owner)));
    DestroyWindow(owner);
}
