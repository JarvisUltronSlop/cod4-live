#include "desktop_ui.hpp"
#include "install_package.hpp"
#include "release_version.h"
#include "runtime_terms.hpp"
#include <thread>
#include <atomic>
#include <memory>

using namespace live::desktop;
namespace {
enum {
    Source = 101,
    BrowseSource,
    Destination,
    BrowseDestination,
    Next,
    Cancel,
    LaunchGame,
    LaunchManager,
    RuntimeTerms
};
constexpr UINT ProgressMessage = WM_APP + 1, FinishedMessage = WM_APP + 2;
constexpr auto SetupTitle = L"cod4-live v" COD4LIVE_VERSION_WIDE L" Setup";
struct Progress {
    unsigned percent;
    std::string text;
};
struct Wizard {
    HWND window{}, source{}, destination{}, description{}, progress{}, status{}, next{},
        cancel{};
    HFONT font{}, titleFont{};
    unsigned dpi = 96;
    bool proton = false;
    bool busy = false, finished = false, runtimeTermsAccepted = false;
    std::atomic_bool cancellation = false;
    std::thread worker;
    live::setup::Plan plan;
    std::string error;
    ~Wizard() {
        cancellation = true;
        if (worker.joinable())
            worker.join();
    }
    HWND C(const wchar_t *type, const wchar_t *text, int id, int x, int y, int w, int h,
           DWORD style = 0) {
        return Control(window, type, text, id, x, y, w, h, style, font, dpi);
    }
    void Create() {
        const auto ntdll = GetModuleHandleW(L"ntdll.dll");
        proton = ntdll && GetProcAddress(ntdll, "wine_get_version");
        DarkTitleBar(window);
        dpi = GetDpiForWindow(window);
        font = CreateFontW(-MulDiv(15, dpi, 96), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0,
                           CLEARTYPE_QUALITY, 0, L"Segoe UI");
        titleFont = CreateFontW(-MulDiv(26, dpi, 96), 0, 0, 0, FW_SEMIBOLD, 0, 0, 0,
                                DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
        auto title = C(L"STATIC", L"Install cod4-live v" COD4LIVE_VERSION_WIDE, 0, 28, 24, 610, 42);
        SendMessageW(title, WM_SETFONT, reinterpret_cast<WPARAM>(titleFont), TRUE);
        description = C(L"STATIC", L"", 0, 28, 84, 615, 60);
        const auto detected = live::setup::DetectSteam();
        source = C(L"EDIT", detected.c_str(), Source, 28, 178, 495, 29,
                   WS_TABSTOP | ES_AUTOHSCROLL);
        C(L"BUTTON", L"Browse…", BrowseSource, 535, 178, 105, 30, WS_TABSTOP);
        wchar_t local[32768];
        DWORD n = GetEnvironmentVariableW(L"LOCALAPPDATA", local, std::size(local));
        auto output = n && n < std::size(local) ? std::filesystem::path(local) / "cod4-live"
                        : std::filesystem::path(L"C:\\Games\\cod4-live");
        destination =
            C(L"EDIT", output.c_str(), Destination, 28, 247, 495, 29, WS_TABSTOP | ES_AUTOHSCROLL);
        C(L"BUTTON", L"Browse…", BrowseDestination, 535, 247, 105, 30, WS_TABSTOP);
        C(L"STATIC", L"Steam Call of Duty 4 (2007) folder", 0, 28, 151, 600, 22);
        C(L"STATIC", proton ? L"Standalone output folder (keep the default for Proton)"
                            : L"Standalone output folder", 0, 28, 220, 600, 22);
        progress = C(PROGRESS_CLASSW, L"", 0, 28, 299, 612, 22);
        status = C(L"STATIC", L"", 0, 28, 333, 612, 30);
        next = C(L"BUTTON", L"Install", Next, 405, 416, 115, 32, WS_TABSTOP | BS_DEFPUSHBUTTON);
        cancel = C(L"BUTTON", L"Cancel", Cancel, 535, 416, 105, 32, WS_TABSTOP);
        C(L"BUTTON", L"Microsoft runtime terms…", RuntimeTerms, 28, 375, 260, 30, WS_TABSTOP);
        ShowFolders();
        SetWindowTextW(status, detected.empty()
            ? L"Steam CoD4 was not detected. Browse to its installed folder."
            : L"Steam CoD4 detected. Choose where to install cod4-live.");
    }
    void ShowFolders() {
        SetWindowTextW(description, proton
                       ? L"Steam Deck / Proton: keep the default output folder inside the CoD4 prefix.\r\n"
                         L"Your original Steam game installation will remain unchanged."
                       : L"Select your Steam CoD4 installation and a separate empty output folder.\r\n"
                         L"Your original game installation will remain unchanged.");
        EnableWindow(source, TRUE);
        EnableWindow(GetDlgItem(window, BrowseSource), TRUE);
        EnableWindow(destination, TRUE);
        EnableWindow(GetDlgItem(window, BrowseDestination), TRUE);
        SetWindowTextW(next, L"Install");
    }
    void Start() {
        error.clear();
        if (!live::setup::Inspect(Text(source), Text(destination), plan, error)) {
            DarkMessageBox(window, Wide(error).c_str(), L"Installation folder check",
                        MB_OK | MB_ICONWARNING);
            return;
        }
        if (!runtimeTermsAccepted) {
            runtimeTermsAccepted = live::setup::ReviewRuntimeTerms(window, font);
            if (!runtimeTermsAccepted) return;
        }
        const std::wstring confirmation =
            std::wstring(plan.repair ? L"Repair cod4-live in this folder?\n\n"
                                    : L"Install cod4-live in this folder?\n\n") +
            plan.destination.wstring();
        if (DarkMessageBox(window, confirmation.c_str(), SetupTitle,
                        MB_OKCANCEL | MB_ICONQUESTION) != IDOK)
            return;
        busy = true;
        cancellation = false;
        EnableWindow(next, FALSE);
        EnableWindow(source, FALSE);
        EnableWindow(destination, FALSE);
        EnableWindow(GetDlgItem(window, BrowseSource), FALSE);
        EnableWindow(GetDlgItem(window, BrowseDestination), FALSE);
        EnableWindow(GetDlgItem(window, RuntimeTerms), FALSE);
        SetWindowTextW(description, plan.repair
                                        ? L"Repairing the installed project files…"
                                        : L"Installing the standalone game and dedicated server…");
        worker = std::thread([this] {
            bool ok = live::setup::Install(
                plan, cancellation,
                [this](unsigned n, const std::string &text) {
                    auto update = new Progress{n, text};
                    if (!PostMessageW(window, ProgressMessage, 0, reinterpret_cast<LPARAM>(update)))
                        delete update;
                },
                error);
            PostMessageW(window, FinishedMessage, ok, 0);
        });
    }
    void Command(int id) {
        if (id == RuntimeTerms && !busy && !finished) {
            runtimeTermsAccepted = live::setup::ReviewRuntimeTerms(window, font);
            return;
        }
        if (id == BrowseSource || id == BrowseDestination) {
            if (busy || finished)
                return;
            auto folder = Pick(window, true);
            if (!folder.empty())
                SetWindowTextW(id == BrowseSource ? source : destination, folder.c_str());
            return;
        }
        if (id == Next && !busy) {
            if (finished) {
                DestroyWindow(window);
                return;
            }
            Start();
            return;
        }
        if (id == Cancel) {
            if (busy) {
                cancellation = true;
                SetWindowTextW(status, L"Cancelling safely after the current file…");
                EnableWindow(cancel, FALSE);
            } else
                DestroyWindow(window);
            return;
        }
        if (id == LaunchGame || id == LaunchManager) {
            Launch(plan.destination /
                       (id == LaunchGame ? L"cod4-live.exe" : L"cod4-live_server.exe"),
                   id == LaunchManager ? L"+set dedicated 2 +exec server.cfg +map mp_crash" : L"", plan.destination);
        }
    }
} wizard;
LRESULT CALLBACK Proc(HWND window, UINT msg, WPARAM w, LPARAM l) {
    LRESULT themeResult;
    if (DarkMessage(window, msg, w, l, themeResult)) return themeResult;
    switch (msg) {
    case WM_CREATE:
        wizard.window = window;
        wizard.Create();
        return 0;
    case WM_DPICHANGED:
        ScaleDpi(window, wizard.dpi, HIWORD(w), wizard.font, wizard.titleFont,
                 *reinterpret_cast<RECT *>(l));
        wizard.dpi = HIWORD(w);
        return 0;
    case WM_COMMAND:
        wizard.Command(LOWORD(w));
        return 0;
    case ProgressMessage: {
        std::unique_ptr<Progress> update(reinterpret_cast<Progress *>(l));
        SendMessageW(wizard.progress, PBM_SETPOS, update->percent, 0);
        SetText(wizard.status, update->text);
        return 0;
    }
    case FinishedMessage:
        if (wizard.worker.joinable())
            wizard.worker.join();
        wizard.busy = false;
        EnableWindow(wizard.cancel, TRUE);
        EnableWindow(wizard.next, TRUE);
        EnableWindow(GetDlgItem(window, RuntimeTerms), TRUE);
        if (w) {
            wizard.finished = true;
            ShowWindow(GetDlgItem(window, RuntimeTerms), SW_HIDE);
            SetWindowTextW(wizard.description,
                           L"Installation complete.\r\nLaunch cod4-live.exe for normal play, or "
                           L"dedicated server to host a server.");
            SetWindowTextW(wizard.next, L"Finish");
            SetWindowTextW(wizard.cancel, L"Close");
            wizard.C(L"BUTTON", L"Launch game", LaunchGame, 28, 366, 170, 32, WS_TABSTOP);
            wizard.C(L"BUTTON", L"Host server", LaunchManager, 214, 366, 220, 32,
                     WS_TABSTOP);
        } else {
            SetText(wizard.status, wizard.error);
            wizard.ShowFolders();
        }
        return 0;
    case WM_CLOSE:
        wizard.Command(Cancel);
        return 0;
    case WM_DESTROY:
        DeleteObject(wizard.font);
        DeleteObject(wizard.titleFont);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(window, msg, w, l);
}
} // namespace
int WINAPI wWinMain(HINSTANCE instance, HINSTANCE, LPWSTR, int show) {
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    INITCOMMONCONTROLSEX common{sizeof(common), ICC_PROGRESS_CLASS | ICC_STANDARD_CLASSES};
    InitCommonControlsEx(&common);
    WNDCLASSW cls{};
    cls.hInstance = instance;
    cls.lpszClassName = L"COD4LiveSetup";
    cls.lpfnWndProc = Proc;
    cls.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    cls.hIcon = LoadIconW(instance, MAKEINTRESOURCEW(1));
    cls.hbrBackground = DarkBrush();
    RegisterClassW(&cls);
    auto dpi = GetDpiForSystem();
    auto window = CreateWindowExW(WS_EX_CONTROLPARENT, cls.lpszClassName, SetupTitle,
                                  WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
                                  CW_USEDEFAULT, CW_USEDEFAULT, MulDiv(690, dpi, 96),
                                  MulDiv(515, dpi, 96), nullptr, nullptr, instance, nullptr);
    ShowWindow(window, show);
    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0) > 0) {
        if (!IsDialogMessageW(window, &msg)) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
    CoUninitialize();
    return int(msg.wParam);
}
