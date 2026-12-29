/* Test only. Acknowledge the Korean per-user notice on the virtual desktop.
 * Leave every other installer or consent dialog for manual review. */
#include <windows.h>

static BOOL CALLBACK notice(HWND window, LPARAM unused)
{
    static WCHAR name[64], path[1024], message[1024];
    DWORD pid, length = 1024;
    HWND label = NULL, button;
    HANDLE process;
    if (!IsWindowVisible(window) || !GetClassNameW(window, name, 64)
            || lstrcmpW(name,L"#32770")) return TRUE;
    GetWindowThreadProcessId(window, &pid);
    process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!process) return TRUE;
    BOOL ok = QueryFullProcessImageNameW(process, 0, path, &length);
    CloseHandle(process);
    if (!ok || !wcsrchr(path, L'\\') ||
        lstrcmpiW(wcsrchr(path,L'\\')+1, L"KakaoTalk_Setup.exe")) return TRUE;
    button = GetDlgItem(window, IDOK);
    if (!button || GetDlgItem(window, IDCANCEL)) return TRUE;
    while ((label = FindWindowExW(window, label, L"Static", NULL)))
    {
        if (!SendMessageW(label, WM_GETTEXT, 1024, (LPARAM)message)) continue;
        if (!wcsstr(message, L"카카오톡 설치는 현재 사용자 전용입니다.") ||
            !wcsstr(message, L"확인을 누르면 설치가 계속 진행됩니다.")) continue;
        PostMessageW(button, BM_CLICK, 0, 0);
        return FALSE;
    }
    return TRUE;
}

void start(void)
{
    for (int i=0; i<180; i++) {
        if (!EnumWindows(notice, 0)) ExitProcess(0);
        Sleep(250);
    }
    ExitProcess(1);
}
