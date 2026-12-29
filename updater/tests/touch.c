/* Confined to the private test prefix. Queue real Wine touch messages
 * before retrieval so draining pending updates would be detected. */
#include <windows.h>
#include <ntuser.h>
__declspec(dllimport) int __cdecl printf(const char*,...);
static BOOL (WINAPI *skip)(UINT32);
static DWORD WINAPI foreign(void *p)
{
    return !skip(73) && GetLastError() == ERROR_INVALID_PARAMETER;
}
static void touch(HWND w, UINT msg, UINT id, int x, int y)
{
    /* In the new WoW64 mode wow64_NtUserCallHwndParam passes this
     * buffer through to the native Wine driver without conversion. */
    struct { DWORD type, pad; HARDWAREINPUT hi; DWORD reserved[6]; } input = {.type=INPUT_HARDWARE};
    input.hi.uMsg=msg;
    input.hi.wParamL=id;
    input.hi.wParamH=POINTER_MESSAGE_FLAG_INRANGE|POINTER_MESSAGE_FLAG_INCONTACT;
    if (msg==WM_POINTERDOWN) input.hi.wParamH |= POINTER_MESSAGE_FLAG_NEW;
    if (NtUserSendHardwareInput(w,0,(const INPUT *)&input,MAKELPARAM(x,y))) ExitProcess(10);
}
void start(void)
{
    WNDCLASSW wc={.lpfnWndProc=DefWindowProcW,.hInstance=GetModuleHandleW(NULL),.lpszClassName=L"FrameTest"};
    MSG msg;
    HWND w;
    UINT32 i=0,prev=0;
    DWORD deadline;
    UINT seq[]={WM_POINTERDOWN,WM_POINTERUPDATE,WM_POINTERDOWN,WM_POINTERUP,WM_POINTERUP};
    UINT ids[]={73,73,74,74,73};
    if(!RegisterClassW(&wc)) ExitProcess(1);
    w=CreateWindowW(wc.lpszClassName,L"FrameTest",WS_VISIBLE|WS_OVERLAPPEDWINDOW,
                    80,80,600,480,NULL,NULL,wc.hInstance,NULL);
    if(!w) ExitProcess(2);
    skip=(void*)GetProcAddress(GetModuleHandleW(L"user32.dll"),"SkipPointerFrameMessages");
    if(!skip) ExitProcess(3);
    if(skip(0xffffffff) || GetLastError()!=ERROR_INVALID_PARAMETER) ExitProcess(4);
    SetForegroundWindow(w);
    Sleep(250);
    for(i=0;i<5;i++) touch(w,seq[i],ids[i],17000+i*700,18000);
    i=0;
    deadline=GetTickCount()+4000;
    while(i<5 && (LONG)(deadline-GetTickCount())>0)
    {
        POINTER_INFO info,after;
        UINT id;
        if(!PeekMessageW(&msg,0,0,0,PM_REMOVE)){Sleep(2);continue;}
        if(msg.message!=WM_POINTERDOWN && msg.message!=WM_POINTERUPDATE && msg.message!=WM_POINTERUP)
        { DispatchMessageW(&msg); continue; }
        id=GET_POINTERID_WPARAM(msg.wParam);
        if(id!=ids[i] || msg.message!=seq[i]) ExitProcess(5);
        if(!GetPointerInfo(id,&info) || info.frameId==prev || info.pointerType!=PT_TOUCH) ExitProcess(6);
        if(!skip(id) || !GetPointerInfo(id,&after) || after.frameId!=info.frameId) ExitProcess(7);
        if(!i)
        {
            DWORD result;
            HANDLE thread=CreateThread(NULL,0,foreign,NULL,0,NULL);
            if(!thread || WaitForSingleObject(thread,2000)!=0 || !GetExitCodeThread(thread,&result) || !result) ExitProcess(8);
            CloseHandle(thread);
        }
        prev=info.frameId;
        i++;
    }
    if(i!=5) ExitProcess(9);
    DestroyWindow(w);
    printf("PASS %u-bit SkipPointerFrameMessages: 5 frames, 2 contacts, invalid ID, thread isolation\n",(unsigned)sizeof(void*)*8);
    ExitProcess(0);
}
