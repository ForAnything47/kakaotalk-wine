/* Private KWin fixture. Use different titles from the real menus. */
static void focus_fixture(void)
{
    WNDCLASSW wc = {.lpfnWndProc=DefWindowProcW, .hInstance=GetModuleHandleW(NULL),
                    .lpszClassName=L"Qt6103QWindowPopupSaveBitsOwnDC"};
    const DWORD popup = WS_POPUP | WS_CAPTION | WS_CLIPSIBLINGS | WS_CLIPCHILDREN;
    const DWORD ex = WS_EX_WINDOWEDGE | WS_EX_NOACTIVATE;
    MSG msg;
    HWND windows[3];
    unsigned i;
    DWORD start;

    if (!RegisterClassW(&wc)) ExitProcess(11);
    windows[0] = CreateWindowExW(ex, wc.lpszClassName, L"probe-menu", popup, 50,80,170,100,
                                 NULL,NULL,wc.hInstance,NULL);
    windows[1] = CreateWindowExW(WS_EX_WINDOWEDGE, wc.lpszClassName, L"probe-active", popup,
                                 300,80,170,100,NULL,NULL,wc.hInstance,NULL);
    wc.lpszClassName=L"Qt6103QWindowOwnDCIcon";
    if (!RegisterClassW(&wc)) ExitProcess(12);
    windows[2] = CreateWindowExW(ex, wc.lpszClassName, L"probe-other", popup, 550,80,170,100,
                                 NULL,NULL,wc.hInstance,NULL);
    for (i=0;i<3;++i)
    {
        if (!windows[i]) ExitProcess(13);
        ShowWindow(windows[i],SW_SHOWNOACTIVATE);
    }
    start=GetTickCount();
    while (GetTickCount()-start<2000)
    {
        while (PeekMessageW(&msg,NULL,0,0,PM_REMOVE)) DispatchMessageW(&msg);
        Sleep(10);
    }
    ExitProcess(0);
}
