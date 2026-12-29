/* SPDX-License-Identifier: MIT
 * Private XWayland test. Publish a padded, bottom-up DIB and Unicode text.
 * Hold both Qt-style windows unpainted until the observer has sampled them. */
#include <windows.h>

/* Only the GL 1.1 entry points exported by opengl32 are needed. */
__declspec(dllimport) void WINAPI glClearColor(float,float,float,float);
__declspec(dllimport) void WINAPI glClear(unsigned);
__declspec(dllimport) void WINAPI glEnable(unsigned);
__declspec(dllimport) void WINAPI glScissor(int,int,int,int);
__declspec(dllimport) void WINAPI glFinish(void);

static void first_frame(HWND w)
{
    HDC dc = GetDC(w);
    HGLRC context;
    PIXELFORMATDESCRIPTOR fmt = {.nSize=sizeof(fmt), .nVersion=1,
        .dwFlags=PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER,
        .iPixelType=PFD_TYPE_RGBA, .cColorBits=24, .cAlphaBits=8};
    int pixel = ChoosePixelFormat(dc,&fmt);
    if (!pixel || !SetPixelFormat(dc,pixel,&fmt)) ExitProcess(18);
    context = wglCreateContext(dc);
    if (!context || !wglMakeCurrent(dc,context)) ExitProcess(19);
    glClearColor(0,0,0,0);
    glClear(0x4000);  /* GL_COLOR_BUFFER_BIT */
    glEnable(0x0c11); /* GL_SCISSOR_TEST */
    glScissor(8,8,114,54);
    glClearColor(0,1,0,1);
    glClear(0x4000);
    glFinish();
    if (!SwapBuffers(dc)) ExitProcess(20);
    wglMakeCurrent(NULL,NULL);
    wglDeleteContext(context);
    ReleaseDC(w,dc);
}

static void publish(HWND owner)
{
    static const BYTE bgr[] = {255,0,0, 255,255,255, 0,0,0, 0,0,0,
                               0,0,255, 0,255,0, 0,255,255, 0,0,0};
    static const WCHAR text[] = {0xd55c,0xae00,0x20,0x41,0};
    HGLOBAL dib = GlobalAlloc(GHND, sizeof(BITMAPINFOHEADER)+sizeof(bgr));
    HGLOBAL str = GlobalAlloc(GHND, sizeof(text));
    BITMAPINFOHEADER *h = GlobalLock(dib);
    void *s = GlobalLock(str);
    int i;
    if (!h || !s) ExitProcess(10);
    h->biSize = sizeof(*h);
    h->biWidth = 3;
    h->biHeight = 2;
    h->biPlanes = 1;
    h->biBitCount = 24;
    h->biSizeImage = sizeof(bgr);
    memcpy(h+1,bgr,sizeof(bgr));
    memcpy(s,text,sizeof(text));
    GlobalUnlock(dib);
    GlobalUnlock(str);
    for (i=0; i<100 && !OpenClipboard(owner); i++) Sleep(10);
    if (i==100 || !EmptyClipboard() || !SetClipboardData(CF_DIB,dib) ||
        !SetClipboardData(CF_UNICODETEXT,str) || !CloseClipboard()) ExitProcess(11);
}

void start(void)
{
    WNDCLASSW wc = {.style=CS_OWNDC, .lpfnWndProc=DefWindowProcW, .hInstance=GetModuleHandleW(NULL)};
    const WCHAR *classes[] = {L"Qt6103QWindowToolTipSaveBitsOwnDC",L"Qt6103QWindowToolSaveBitsOwnDC",
                              L"Qt6103QWindowOther"};
    const WCHAR *names[] = {L"probe-tooltip",L"probe-notification",L"probe-control"};
    DWORD ex = WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST;
    HWND w[3];
    DWORD start_time = GetTickCount();
    WCHAR guard[2];
    int i;
    BOOL painted = FALSE;
    MSG msg;
    if (GetEnvironmentVariableW(L"KW_VISUAL_TEST",guard,2)!=1 || *guard!='1') ExitProcess(12);
    /* Qt initializes the EGL driver before creating its transient windows. */
    {
        HDC dc = GetDC(NULL);
        PIXELFORMATDESCRIPTOR fmt = {.nSize=sizeof(fmt), .nVersion=1,
            .dwFlags=PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER,
            .iPixelType=PFD_TYPE_RGBA, .cColorBits=24, .cAlphaBits=8};
        if (!ChoosePixelFormat(dc,&fmt)) ExitProcess(17);
        ReleaseDC(NULL,dc);
    }
    for (i=0; i<3; ++i)
    {
        wc.lpszClassName=classes[i];
        if (!RegisterClassW(&wc)) ExitProcess(13);
        w[i]=CreateWindowExW(ex,classes[i],names[i],WS_POPUP,60+180*i,90,130,70,NULL,NULL,wc.hInstance,NULL);
        if (!w[i]) ExitProcess(14);
        if (i==1)
        {
            SetWindowLongW(w[i],GWL_EXSTYLE,ex|WS_EX_LAYERED);
            if (!SetLayeredWindowAttributes(w[i],0,255,LWA_ALPHA)) ExitProcess(15);
        }
        ShowWindow(w[i], SW_SHOWNOACTIVATE);
    }
    publish(w[0]);
    while (GetTickCount()-start_time<15000)
    {
        while (PeekMessageW(&msg,NULL,0,0,PM_REMOVE)) DispatchMessageW(&msg);
        if (!painted && GetFileAttributesW(L"visual.paint")!=INVALID_FILE_ATTRIBUTES)
        {
            first_frame(w[0]);
            first_frame(w[1]);
            painted = TRUE;
        }
        if (GetFileAttributesW(L"visual.done")!=INVALID_FILE_ATTRIBUTES) ExitProcess(0);
        Sleep(10);
    }
    ExitProcess(16);
}
