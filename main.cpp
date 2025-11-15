#include <windows.h>
#include <iostream>

int main() {
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;

    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE; // Ẩn cửa sổ console
    ZeroMemory(&pi, sizeof(pi));

    // Chú ý: nếu Python không nằm trong PATH, hãy dùng đường dẫn đầy đủ
    const char* cmd = "python main.py";

    if (CreateProcessA(
        NULL,           // ứng dụng
        (LPSTR)cmd,     // command line
        NULL,           // process security
        NULL,           // thread security
        FALSE,          // inherit handles
        0,              // flags
        NULL,           // environment
        NULL,           // current directory
        &si,
        &pi
    )) {
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
        std::cout << "Python is running in the background.\n";
    } else {
        std::cerr << "Failed to start Python. Error: " << GetLastError() << "\n";
    }

    return 0;
}
