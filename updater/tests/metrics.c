#include <windows.h>
__declspec(dllimport) int __cdecl printf(const char*,...);
void start(void)
{
    WCHAR expected[4] = {0};
    int mask = GetSystemMetrics(SM_DIGITIZER), count = GetSystemMetrics(SM_MAXIMUMTOUCHES);
    int dpi_mask = GetSystemMetricsForDpi(SM_DIGITIZER,144);
    int dpi_count = GetSystemMetricsForDpi(SM_MAXIMUMTOUCHES,144);
    if (GetEnvironmentVariableW(L"TEST_EXPECT_TOUCH",expected,4)!=1) ExitProcess(2);
    printf("%u-bit touch metrics %d/%d at 144 dpi %d/%d\n",(unsigned)sizeof(void*)*8,mask,count,dpi_mask,dpi_count);
    if (dpi_mask != mask || dpi_count != count ||
        mask != (expected[0]=='1' ? NID_INTEGRATED_TOUCH | NID_READY : 0) ||
        count != (expected[0]=='1')) ExitProcess(3);
    ExitProcess(0);
}
