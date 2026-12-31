/* SPDX-License-Identifier: MIT
 * Consume synthetic X11 file lists only in the disposable smoke session. */
#define COBJMACROS
#define INITGUID
#include <windows.h>
#include <ole2.h>
#include <shlobj.h>
#include <shellapi.h>

__declspec(dllimport) int __cdecl printf(const char *, ...);
#define CHECK(x) do { if (!(x)) { printf("file paste failed at line %d\n", __LINE__); ExitProcess(1); } } while (0)

#include "paste.h"

static void paste(void)
{
    LPITEMIDLIST pidl;
    LPCITEMIDLIST child;
    IShellFolder *parent;
    IContextMenu *menu;
    CMINVOKECOMMANDINFO cmd = {.cbSize=sizeof(cmd), .lpVerb="paste", .nShow=SW_SHOWNORMAL};

    CHECK(SUCCEEDED(SHParseDisplayName(L"Z:\\test\\received", NULL, &pidl, 0, NULL)));
    CHECK(SUCCEEDED(SHBindToParent(pidl, &IID_IShellFolder, (void **)&parent, &child)));
    CHECK(SUCCEEDED(IShellFolder_GetUIObjectOf(parent, NULL, 1, &child, &IID_IContextMenu, NULL, (void **)&menu)));
    /* The shell may return success even when the copy failed. Check the files in Python. */
    CHECK(SUCCEEDED(IContextMenu_InvokeCommand(menu, &cmd)));
    IContextMenu_Release(menu);
    IShellFolder_Release(parent);
    CoTaskMemFree(pidl);
}

void start(void)
{
    WCHAR mode[16], path[MAX_PATH];
    UINT id, i;
    HDROP files;
    HGLOBAL handle;
    DWORD *effect;

    CHECK(GetEnvironmentVariableW(L"KW_FILE_TEST", mode, 16) == 1);
    CHECK(SUCCEEDED(OleInitialize(NULL)));
    if (wcschr(L"pgrhwtif", *mode))
    {
        paste_test(*mode);
        OleUninitialize();
        ExitProcess(0);
    }
    id = RegisterClipboardFormatW(L"Preferred DropEffect");
    CHECK(id);
    for (i = 0; i < 150 && !IsClipboardFormatAvailable(CF_HDROP); ++i) Sleep(10);
    CHECK(IsClipboardFormatAvailable(CF_HDROP));
    if (*mode == 's') paste(); /* Requests the effect before the paths. */
    CHECK(OpenClipboard(NULL));
    files = GetClipboardData(CF_HDROP);
    if (*mode == 'u')
    {
        CHECK(!files && !GetClipboardData(id));
    }
    else
    {
        UINT expected = *mode == 's' ? 2 : *mode == 'l' ? 256 : 1;
        CHECK(files && DragQueryFileW(files, ~0u, NULL, 0) == expected);
        if (*mode == 'l')
            CHECK(DragQueryFileW(files, expected - 1, path, MAX_PATH) && !lstrcmpW(path, L"Z:\\test\\sample.pdf"));
        CHECK(DragQueryFileW(files, 0, path, MAX_PATH) && !lstrcmpW(path, L"Z:\\test\\sample.pdf"));
        handle = GetClipboardData(id);
        CHECK(handle && GlobalSize(handle) >= sizeof(DWORD));
        effect = GlobalLock(handle);
        CHECK(effect && *effect == (*mode == 'n' ? DROPEFFECT_LINK : DROPEFFECT_COPY));
        GlobalUnlock(handle);
    }
    CloseClipboard();
    OleUninitialize();
    ExitProcess(0);
}
