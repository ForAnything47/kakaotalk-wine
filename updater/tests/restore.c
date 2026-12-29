/* Local tray fixture, named for the driver's process allowlist. */
#include <windows.h>
#include <shellapi.h>
#include "focus.h"

static LRESULT CALLBACK callback(HWND w, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_APP + 1)
    {
        if (lp == WM_LBUTTONDBLCLK)
        {
            if (IsIconic(w)) ShowWindow(w, SW_RESTORE);
            SetForegroundWindow(w);
        }
        return 0;
    }
    if (msg == WM_LBUTTONDOWN && !IsIconic(w))
    {
        POINT point = {(SHORT)LOWORD(lp), (SHORT)HIWORD(lp)};
        RECT box;
        DWORD written;
        HANDLE f;
        GetWindowRect(w, &box);
        if (ClientToScreen(w, &point))
        {
            POINT values[2] = {{box.left, box.top}, point};
            f = CreateFileW(L"position.bin", GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
            if (f != INVALID_HANDLE_VALUE)
            {
                WriteFile(f, values, sizeof(values), &written, NULL);
                CloseHandle(f);
            }
        }
    }
    if (msg == WM_CLOSE) { PostQuitMessage(0); return 0; }
    return DefWindowProcW(w, msg, wp, lp);
}
void start(void)
{
    WNDCLASSW wc = {.style=CS_OWNDC, .lpfnWndProc=callback,
                    .lpszClassName=L"Qt6103QWindowOwnDCIcon", .hInstance=GetModuleHandleW(NULL)};
    WCHAR mode[2];
    if (GetEnvironmentVariableW(L"KAKAO_FOCUS_FIXTURE",mode,2)==1) focus_fixture();
    if (GetEnvironmentVariableW(L"RESTORE_TEST_MODE", mode, 2) == 1)
    {
        HWND test = FindWindowW(wc.lpszClassName, L"restore-test");
        if (!test) ExitProcess(5);
        if (*mode == 'H') ExitProcess(!ShowWindowAsync(test, SW_HIDE));
        if (*mode == 'M') ExitProcess(!ShowWindowAsync(test, SW_SHOWMINNOACTIVE));
        if (*mode == 'Q') ExitProcess(!IsWindowVisible(test) || IsIconic(test));
        ExitProcess(6);
    }
    if (!RegisterClassW(&wc)) ExitProcess(1);
    HWND w = CreateWindowExW(0, wc.lpszClassName, L"restore-test", WS_OVERLAPPEDWINDOW,
                             150,120,480,370,NULL,NULL,wc.hInstance,NULL);
    if (!w) ExitProcess(2);
    NOTIFYICONDATAW ni = {.cbSize=sizeof(ni), .hWnd=w, .uID=1, .uFlags=NIF_ICON|NIF_MESSAGE,
                           .uCallbackMessage=WM_APP+1, .hIcon=LoadIconW(NULL,MAKEINTRESOURCEW(32512))};
    if (!Shell_NotifyIconW(NIM_ADD,&ni)) ExitProcess(3);
    ShowWindow(w, SW_SHOWNORMAL);
    MSG msg;
    while (GetMessageW(&msg, 0, 0, 0) > 0) DispatchMessageW(&msg);
    Shell_NotifyIconW(NIM_DELETE,&ni);
    DestroyWindow(w);
    ExitProcess(0);
}
