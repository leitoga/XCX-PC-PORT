// Native Windows x64 launcher for Xenoblade Chronicles X: Definitive Edition PC Port Installer.
// Spawns installer\backend.py --auto-exit, waits for XCX_INSTALLER_READY <url>,
// and opens Edge/Chrome in standalone --app mode (with isolated profile and background throttling disabled).
#define UNICODE
#define _UNICODE
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <shlobj.h>

#include <cstdio>
#include <string>
#include <vector>

static bool file_exists(const std::wstring& p) {
    DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

static std::wstring dir_of(const std::wstring& p) {
    size_t pos = p.find_last_of(L"\\/");
    return pos == std::wstring::npos ? L"." : p.substr(0, pos);
}

static std::wstring parent_of(const std::wstring& p) {
    if (p.empty()) return p;
    std::wstring s = p;
    while (s.size() > 1 && (s.back() == L'\\' || s.back() == L'/')) s.pop_back();
    return dir_of(s);
}

static std::wstring widen_utf8(const std::string& s) {
    if (s.empty()) return {};
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    std::wstring w(n, L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), n);
    return w;
}

static std::wstring find_python() {
    auto test_cmd = [](const std::wstring& exe, const std::wstring& args) -> bool {
        std::wstring cmd = L"\"" + exe + L"\" " + args;
        STARTUPINFOW si{};
        si.cb = sizeof(si);
        PROCESS_INFORMATION pi{};
        std::vector<wchar_t> buf(cmd.begin(), cmd.end());
        buf.push_back(L'\0');
        if (!CreateProcessW(nullptr, buf.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi))
            return false;
        DWORD wr = WaitForSingleObject(pi.hProcess, 4000);
        DWORD code = 1;
        if (wr == WAIT_OBJECT_0) GetExitCodeProcess(pi.hProcess, &code);
        else TerminateProcess(pi.hProcess, 1);
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
        return code == 0;
    };

    // 1. Check PATH via SearchPathW
    const wchar_t* names[] = {L"python.exe", L"python3.exe", L"py.exe"};
    for (const wchar_t* nm : names) {
        wchar_t found[MAX_PATH] = {};
        if (SearchPathW(nullptr, nm, nullptr, MAX_PATH, found, nullptr)) {
            std::wstring exe(found);
            // Skip WindowsApps Microsoft Store stub if not real Python
            std::wstring args = (std::wstring(nm) == L"py.exe") ? L"-3 -c \"import sys\"" : L"-c \"import sys\"";
            if (test_cmd(exe, args)) {
                return (std::wstring(nm) == L"py.exe") ? (L"\"" + exe + L"\" -3") : (L"\"" + exe + L"\"");
            }
        }
    }

    // 2. Scan standard Program Files & LocalAppData Python installs
    wchar_t local_app[MAX_PATH] = {}, prog_files[MAX_PATH] = {};
    GetEnvironmentVariableW(L"LOCALAPPDATA", local_app, MAX_PATH);
    GetEnvironmentVariableW(L"ProgramFiles", prog_files, MAX_PATH);
    const std::wstring roots[] = {
        std::wstring(local_app) + L"\\Programs\\Python",
        std::wstring(prog_files),
        L"C:\\",
    };
    const wchar_t* vers[] = {L"Python314", L"Python313", L"Python312", L"Python311", L"Python310"};
    for (const auto& r : roots) {
        for (const wchar_t* v : vers) {
            std::wstring cand = r + L"\\" + v + L"\\python.exe";
            if (file_exists(cand) && test_cmd(cand, L"-c \"import sys\""))
                return L"\"" + cand + L"\"";
        }
    }
    return L"";
}

static std::wstring find_chromium_browser() {
    wchar_t pf[MAX_PATH] = {}, pf86[MAX_PATH] = {}, local_app[MAX_PATH] = {};
    GetEnvironmentVariableW(L"ProgramFiles", pf, MAX_PATH);
    GetEnvironmentVariableW(L"ProgramFiles(x86)", pf86, MAX_PATH);
    GetEnvironmentVariableW(L"LOCALAPPDATA", local_app, MAX_PATH);
    const std::wstring cands[] = {
        std::wstring(pf86) + L"\\Microsoft\\Edge\\Application\\msedge.exe",
        std::wstring(pf) + L"\\Microsoft\\Edge\\Application\\msedge.exe",
        std::wstring(pf) + L"\\Google\\Chrome\\Application\\chrome.exe",
        std::wstring(pf86) + L"\\Google\\Chrome\\Application\\chrome.exe",
        std::wstring(local_app) + L"\\Google\\Chrome\\Application\\chrome.exe",
        std::wstring(pf) + L"\\BraveSoftware\\Brave-Browser\\Application\\brave.exe",
        std::wstring(local_app) + L"\\BraveSoftware\\Brave-Browser\\Application\\brave.exe",
    };
    for (const auto& c : cands) {
        if (file_exists(c)) return c;
    }
    return L"";
}

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
    wchar_t exe_buf[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe_buf, MAX_PATH);
    std::wstring exe_dir = dir_of(exe_buf);

    // Locate installer\backend.py (either next to exe in root, or sibling when exe sits in installer\)
    std::wstring backend = exe_dir + L"\\installer\\backend.py";
    std::wstring work_dir = exe_dir;
    if (!file_exists(backend)) {
        std::wstring alt = exe_dir + L"\\backend.py";
        if (file_exists(alt)) {
            backend = alt;
            work_dir = parent_of(exe_dir);
        } else {
            MessageBoxW(nullptr,
                        L"Could not find installer\\backend.py next to this executable.\n"
                        L"Please extract the entire ZIP archive before running the installer.",
                        L"Xenoblade Chronicles X: Definitive Edition", MB_ICONERROR | MB_OK);
            return 1;
        }
    }

    std::wstring py_prefix = find_python();
    if (py_prefix.empty()) {
        int r = MessageBoxW(nullptr,
                            L"Python 3.10+ is required to run the installer and ARM64 recompiler.\n\n"
                            L"Download Python from https://www.python.org/downloads/ (check 'Add Python to PATH') "
                            L"and run this installer again.\n\nOpen python.org download page now?",
                            L"Xenoblade Chronicles X: Definitive Edition — Python Required", MB_ICONWARNING | MB_YESNO);
        if (r == IDYES) {
            ShellExecuteW(nullptr, L"open", L"https://www.python.org/downloads/", nullptr, nullptr, SW_SHOWNORMAL);
        }
        return 1;
    }

    // Create stdout pipe for backend readiness line
    SECURITY_ATTRIBUTES sa{};
    sa.nLength = sizeof(sa);
    sa.bInheritHandle = TRUE;
    HANDLE rd_pipe = nullptr, wr_pipe = nullptr;
    if (!CreatePipe(&rd_pipe, &wr_pipe, &sa, 0)) return 1;
    SetHandleInformation(rd_pipe, HANDLE_FLAG_INHERIT, 0);

    std::wstring cmd = py_prefix + L" -u \"" + backend + L"\" --auto-exit";
    std::vector<wchar_t> cmd_buf(cmd.begin(), cmd.end());
    cmd_buf.push_back(L'\0');

    STARTUPINFOW si{};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    si.hStdOutput = wr_pipe;
    si.hStdError = wr_pipe;
    si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);

    PROCESS_INFORMATION pi{};
    if (!CreateProcessW(nullptr, cmd_buf.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, work_dir.c_str(), &si, &pi)) {
        CloseHandle(rd_pipe);
        CloseHandle(wr_pipe);
        MessageBoxW(nullptr, L"Failed to start installer backend (Python).", L"Xenoblade Chronicles X: Definitive Edition", MB_ICONERROR | MB_OK);
        return 1;
    }
    CloseHandle(wr_pipe);

    // Read until ready marker
    const std::string marker = "XCX_INSTALLER_READY ";
    std::string acc;
    std::string url;
    char buf[512];
    DWORD nread = 0;
    while (ReadFile(rd_pipe, buf, sizeof(buf) - 1, &nread, nullptr) && nread > 0) {
        acc.append(buf, nread);
        size_t pos = acc.find(marker);
        if (pos != std::string::npos) {
            size_t eol = acc.find_first_of("\r\n", pos);
            if (eol != std::string::npos) {
                url = acc.substr(pos + marker.size(), eol - (pos + marker.size()));
                break;
            }
        }
        if (acc.size() > 32768) break;
    }
    CloseHandle(rd_pipe);

    if (url.empty()) {
        TerminateProcess(pi.hProcess, 1);
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
        std::wstring msg = L"Installer backend failed to start.\n\nDetails:\n" + widen_utf8(acc.substr(0, 800));
        MessageBoxW(nullptr, msg.c_str(), L"Xenoblade Chronicles X: Definitive Edition", MB_ICONERROR | MB_OK);
        return 1;
    }

    std::wstring wurl = widen_utf8(url);
    std::wstring browser = find_chromium_browser();
    if (!browser.empty()) {
        wchar_t local_app[MAX_PATH] = {};
        GetEnvironmentVariableW(L"LOCALAPPDATA", local_app, MAX_PATH);
        std::wstring prof = std::wstring(local_app) + L"\\XenobladeX-Switch2-Port\\webview";
        SHCreateDirectoryExW(nullptr, prof.c_str(), nullptr);
        std::wstring bcmd =
            L"\"" + browser + L"\" --app=\"" + wurl + L"\" --window-size=1120,760 "
            L"--user-data-dir=\"" + prof + L"\" "
            L"--disable-background-timer-throttling --disable-renderer-backgrounding "
            L"--disable-features=CalculateNativeWinOcclusion --no-first-run --no-default-browser-check";
        std::vector<wchar_t> bbuf(bcmd.begin(), bcmd.end());
        bbuf.push_back(L'\0');
        STARTUPINFOW bsi{};
        bsi.cb = sizeof(bsi);
        PROCESS_INFORMATION bpi{};
        if (CreateProcessW(nullptr, bbuf.data(), nullptr, nullptr, FALSE, 0, nullptr, work_dir.c_str(), &bsi, &bpi)) {
            CloseHandle(bpi.hThread);
            CloseHandle(bpi.hProcess);
        } else {
            ShellExecuteW(nullptr, L"open", wurl.c_str(), nullptr, nullptr, SW_SHOWNORMAL);
        }
    } else {
        ShellExecuteW(nullptr, L"open", wurl.c_str(), nullptr, nullptr, SW_SHOWNORMAL);
    }

    WaitForSingleObject(pi.hProcess, INFINITE);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return 0;
}
