#include <windows.h>
/* A synthetic owner with the same class name as the KakaoTalk tray owner. */
static void pump(void)
{
    MSG msg;
    DWORD start = GetTickCount();
    do {
        while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        Sleep(10);
    } while (GetTickCount()-start < 650);
}

void start(void)
{
    WNDCLASSW cls = {0};
    HWND owner, main;
    HMENU menu;
    cls.hInstance = GetModuleHandleW(NULL);
    cls.lpfnWndProc = DefWindowProcW;
    cls.lpszClassName = L"TrayContextMenuMessageWindow";
    if (!RegisterClassW(&cls)) ExitProcess(10);
    main = CreateWindowW(L"STATIC", L"Wine test", WS_OVERLAPPEDWINDOW|WS_VISIBLE,
                         50, 50, 320, 240, NULL, NULL, cls.hInstance, NULL);
    owner = CreateWindowW(cls.lpszClassName, L"", WS_POPUP,
                          0, 0, 0, 0, NULL, NULL, cls.hInstance, NULL);
    menu = CreatePopupMenu();
    if (!main || !owner || !AppendMenuW(menu, MF_STRING, 1, L"Menu")) ExitProcess(11);
    ShowWindow(main, SW_SHOW);
    SetForegroundWindow(main);
    pump();
    TrackPopupMenuEx(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON, 160, 300, owner, NULL);
    DestroyMenu(menu);
    pump();
    ExitProcess(0);
}
