/* Wolfenstein FX Builder: the window. Drop files on it, press Build. The work is done by builder.py (see there for the
   lines it sends). Build: tools/builder/package.py. License: GNU GPL v3. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <shellapi.h>
#include <wchar.h>
#include <stdlib.h>

#define WM_LINE (WM_APP + 1)            /* lParam: a line of text from builder.py, to be freed */
#define WM_OVER (WM_APP + 2)
enum { ID_CHOOSE = 100, ID_ENGINE, ID_BUILD, ID_OPEN, ID_MARK = 200, ID_OPTION = 300 };

/* What is needed, and what can be built. More games and mission packs: more rows here (and in builder.py). */
enum { WOLF, WAD, ENGINE, ITEMS };
static const WCHAR *item[ITEMS] = {L"wolf", L"wad", L"engine"};
static const struct { const WCHAR *arg, *name, *what; int game, doom2; } option[] = {
    {L"classic", L"Classic Wolf 3D", L"The textures you remember from the DOS original", WOLF, 0},
    {L"enhanced", L"Enhanced Wolf 3D", L"Uses enhanced textures from Doom II (a Doom2.wad file is required)", WOLF, 1},
};
enum { OPTIONS = sizeof option / sizeof *option };

static HWND win, mark[ITEMS], text[ITEMS], box[OPTIONS], what[OPTIONS], bar, line, note, bChoose, bEngine, bBuild, bOpen;
static HFONT font, bold, big, small_;
static HANDLE job, proc;
static WCHAR root[MAX_PATH * 2];
static int have[ITEMS], dpi = 96, busy, failed; /* have: 0 no, 1 warn, 2 ok, 3 not there, but not needed either */
static COLORREF colour[4] = {RGB(190, 40, 30), RGB(190, 120, 0), RGB(20, 130, 50), RGB(130, 130, 130)};
static const WCHAR *TITLE = L"Wolfenstein FX Builder";

static int px(int v) { return MulDiv(v, dpi, 96); }

static int there(int i) { return have[i] == 1 || have[i] == 2; }

static int possible(int i) { return there(option[i].game) && there(ENGINE) && (!option[i].doom2 || there(WAD)); }

static void refresh(void)
{
    int i, any = 0;
    for (i = 0; i < ITEMS; i++) {
        SetWindowText(mark[i], have[i] == 3 ? L"\x2013" : have[i] == 2 ? L"\x2714" : have[i] == 1 ? L"!" : L"\x2716");
        InvalidateRect(mark[i], 0, TRUE);
    }
    for (i = 0; i < OPTIONS; i++) {
        int can = !busy && possible(i);
        if (!can && !busy) SendMessage(box[i], BM_SETCHECK, BST_UNCHECKED, 0);
        EnableWindow(box[i], can);
        any |= SendMessage(box[i], BM_GETCHECK, 0, 0) == BST_CHECKED;
    }
    EnableWindow(bChoose, !busy);
    EnableWindow(bEngine, !busy && have[ENGINE] != 2);
    EnableWindow(bBuild, !busy && any);
}

static DWORD WINAPI reader(void *pipe)
{
    char buf[4096]; DWORD n; static char l[8192]; int k = 0; DWORD i;
    while (ReadFile(pipe, buf, sizeof buf, &n, 0) && n)
        for (i = 0; i < n; i++) {
            if (buf[i] == '\n' || k == sizeof l - 1) {
                int len = MultiByteToWideChar(CP_UTF8, 0, l, k, 0, 0);
                WCHAR *w = calloc(len + 1, sizeof *w);
                MultiByteToWideChar(CP_UTF8, 0, l, k, w, len);
                PostMessage(win, WM_LINE, 0, (LPARAM)w);
                k = 0;
            } else if (buf[i] != '\r') l[k++] = buf[i];
        }
    CloseHandle(pipe);
    WaitForSingleObject(proc, INFINITE);
    PostMessage(win, WM_OVER, 0, 0);
    return 0;
}

static void run(const WCHAR *args)
{
    static WCHAR cmd[32000];
    SECURITY_ATTRIBUTES sa = {sizeof sa, 0, TRUE};
    HANDLE r, w, nul;
    STARTUPINFO si = {sizeof si};
    PROCESS_INFORMATION pi;
    if (busy) return;
    _snwprintf(cmd, 31999, L"\"%ls\\python\\python.exe\" -E -s -P -B \"%ls\\tools\\builder\\builder.py\" %ls", root, root, args);
    CreatePipe(&r, &w, &sa, 0);
    SetHandleInformation(r, HANDLE_FLAG_INHERIT, 0);
    nul = CreateFile(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, OPEN_EXISTING, 0, 0);
    si.dwFlags = STARTF_USESTDHANDLES; si.hStdInput = nul; si.hStdOutput = si.hStdError = w;
    if (!CreateProcess(0, cmd, 0, 0, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED, 0, root, &si, &pi)) {
        CloseHandle(r); CloseHandle(w); CloseHandle(nul);
        MessageBox(win, L"The builder's files are missing.\n\nPlease unpack the whole zip first, then start the builder from "
                   L"the unpacked folder.", TITLE, MB_ICONERROR);
        return;
    }
    AssignProcessToJobObject(job, pi.hProcess);
    ResumeThread(pi.hThread);
    CloseHandle(pi.hThread); CloseHandle(w); CloseHandle(nul);
    if (proc) CloseHandle(proc);
    proc = pi.hProcess; busy = 1; failed = 0;
    refresh();
    CloseHandle(CreateThread(0, 0, reader, r, 0, 0));
}

static void add(WCHAR *list, const WCHAR *path)
{
    if (wcslen(list) + wcslen(path) + 8 > 30000) return;
    wcscat(list, L" \""); wcscat(list, path);
    if (list[wcslen(list) - 1] == L'\\') wcscat(list, L"\\");
    wcscat(list, L"\"");
}

static void got(WCHAR *s)
{
    WCHAR *rest; int i;
    if (!wcsncmp(s, L"@item ", 6)) {
        for (i = 0; i < ITEMS; i++) if (!wcsncmp(s + 6, item[i], wcslen(item[i]))) {
            rest = s + 7 + wcslen(item[i]);
            have[i] = !wcsncmp(rest, L"ok", 2) ? 2 : !wcsncmp(rest, L"warn", 4) ? 1 : !wcsncmp(rest, L"free", 4) ? 3 : 0;
            rest = wcschr(rest, L' ');
            if (rest) SetWindowText(text[i], rest + 1);
        }
    } else if (!wcsncmp(s, L"@progress ", 10)) {
        SendMessage(bar, PBM_SETPOS, _wtoi(s + 10), 0);
        rest = wcschr(s + 10, L' ');
        if (rest) SetWindowText(line, rest + 1);
    } else if (!wcsncmp(s, L"@done ", 6)) {
        SendMessage(bar, PBM_SETPOS, 1000, 0);
        SetWindowText(line, s + 6);
        ShowWindow(bOpen, SW_SHOW);
        FlashWindow(win, TRUE);
        MessageBeep(MB_OK);
    } else if (!wcsncmp(s, L"@note ", 6)) MessageBox(win, s + 6, TITLE, MB_ICONINFORMATION);
    else if (!wcsncmp(s, L"@browser ", 9)) {
        failed = 1;
        SendMessage(bar, PBM_SETPOS, 0, 0);
        SetWindowText(line, L"The download did not work.");
        if (MessageBox(win, L"The download did not work. Are you online?\n\nYour web browser may have more luck. Get the file there "
                       L"now? When it is finished, drop the zip on this window (no need to unpack it).", TITLE,
                       MB_YESNO | MB_ICONWARNING) == IDYES && !wcsncmp(s + 9, L"https://github.com/", 19))
            ShellExecute(win, L"open", s + 9, 0, 0, SW_SHOWNORMAL);
    } else if (!wcsncmp(s, L"@error ", 7)) {
        failed = 1;
        SendMessage(bar, PBM_SETPOS, 0, 0);
        SetWindowText(line, L"Stopped.");
        MessageBox(win, s + 7, TITLE, MB_ICONWARNING);
    }
}

static HWND make(const WCHAR *cls, const WCHAR *txt, DWORD style, int x, int y, int w, int h, int id, HFONT f)
{
    HWND c = CreateWindow(cls, txt, WS_CHILD | WS_VISIBLE | style, px(x), px(y), px(w), px(h), win, (HMENU)(INT_PTR)id,
                          GetModuleHandle(0), 0);
    SendMessage(c, WM_SETFONT, (WPARAM)f, 0);
    return c;
}

static HFONT mkfont(int pt, int weight)
{
    return CreateFont(-MulDiv(pt, dpi, 72), 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
}

static void create(void)
{
    int i;
    font = mkfont(10, FW_NORMAL); bold = mkfont(12, FW_BOLD); big = mkfont(18, FW_BOLD); small_ = mkfont(9, FW_NORMAL);
    make(L"STATIC", TITLE, 0, 24, 16, 500, 36, 0, big);
    make(L"STATIC", L"Makes SNES ROMs from your own copy of Wolfenstein 3D. Drop your files on this window.", 0,
         24, 54, 560, 22, 0, font);
    for (i = 0; i < ITEMS; i++) {
        mark[i] = make(L"STATIC", L"", SS_CENTER, 24, 90 + 32 * i, 26, 26, ID_MARK + i, bold);
        text[i] = make(L"STATIC", L"...", SS_NOPREFIX, 56, 93 + 32 * i, i == ENGINE ? 398 : 520, 24, 0, font);
    }
    bEngine = make(L"BUTTON", L"Download", WS_TABSTOP, 460, 90 + 32 * ENGINE - 2, 116, 28, ID_ENGINE, font);
    bChoose = make(L"BUTTON", L"Choose files...", WS_TABSTOP, 24, 192, 130, 28, ID_CHOOSE, font);
    for (i = 0; i < OPTIONS; i++) {
        box[i] = make(L"BUTTON", option[i].name, BS_AUTOCHECKBOX | WS_TABSTOP, 28, 236 + 48 * i, 370, 24, ID_OPTION + i, bold);
        what[i] = make(L"STATIC", option[i].what, SS_NOPREFIX, 46, 260 + 48 * i, 400, 20, 0, small_);
    }
    bBuild = make(L"BUTTON", L"Build", WS_TABSTOP | BS_DEFPUSHBUTTON, 456, 242, 120, 72, ID_BUILD, bold);
    i = 48 * OPTIONS;
    bar = make(PROGRESS_CLASS, L"", 0, 24, 246 + i, 552, 16, 0, font);
    SendMessage(bar, PBM_SETRANGE32, 0, 1000);
    line = make(L"STATIC", L"", SS_NOPREFIX, 24, 268 + i, 400, 22, 0, font);
    bOpen = make(L"BUTTON", L"Open ROMs folder", WS_TABSTOP, 436, 268 + i, 140, 28, ID_OPEN, font);
    ShowWindow(bOpen, SW_HIDE);
    note = make(L"STATIC", L"Free and unofficial. Your files stay on this computer. Please don't share the ROMs.", 0,
                24, 306 + i, 560, 22, 0, font);
}

static LRESULT CALLBACK proc_(HWND h, UINT m, WPARAM w, LPARAM l)
{
    static WCHAR list[32000], buf[32000];
    int i, n;
    switch (m) {
    case WM_CREATE: win = h; create(); return 0;
    case WM_DROPFILES:
        n = DragQueryFile((HDROP)w, 0xFFFFFFFF, 0, 0);
        wcscpy(list, L"add");
        for (i = 0; i < n; i++) { DragQueryFile((HDROP)w, i, buf, 32000); add(list, buf); }
        DragFinish((HDROP)w);
        if (busy) MessageBeep(MB_ICONWARNING); else run(list);
        return 0;
    case WM_COMMAND:
        switch (LOWORD(w)) {
        case ID_CHOOSE: {
            OPENFILENAME o = {sizeof o};
            buf[0] = 0;
            o.hwndOwner = h; o.lpstrFile = buf; o.nMaxFile = 32000;
            o.lpstrFilter = L"Wolfenstein 3D, Doom II, DOOM-FX (*.wl6;*.exe;*.wad;*.zip)\0*.wl6;*.exe;*.wad;*.zip\0All files\0*.*\0";
            o.Flags = OFN_EXPLORER | OFN_ALLOWMULTISELECT | OFN_FILEMUSTEXIST | OFN_NOCHANGEDIR | OFN_HIDEREADONLY;
            if (!GetOpenFileName(&o)) return 0;
            wcscpy(list, L"add");
            WCHAR *f = buf + wcslen(buf) + 1;
            if (!*f) add(list, buf);
            for (; *f; f += wcslen(f) + 1) {
                static WCHAR one[2048];
                _snwprintf(one, 2047, L"%ls%ls%ls", buf, buf[wcslen(buf) - 1] == L'\\' ? L"" : L"\\", f);
                add(list, one);
            }
            run(list);
            return 0; }
        case ID_ENGINE:
            if (MessageBox(h, L"Download the DOOM-FX engine (about 22 MB) from GitHub?\n\nIt is Randy Linden's SNES Doom source "
                           L"code, in SunlitSpace542's version.", TITLE, MB_OKCANCEL | MB_ICONQUESTION) == IDOK) run(L"engine");
            return 0;
        case ID_BUILD:
            wcscpy(list, L"build");
            for (i = 0; i < OPTIONS; i++) if (SendMessage(box[i], BM_GETCHECK, 0, 0) == BST_CHECKED) { wcscat(list, L" "); wcscat(list, option[i].arg); }
            ShowWindow(bOpen, SW_HIDE);
            run(list);
            return 0;
        case ID_OPEN: {
            WCHAR *e;
            wcscpy(buf, root); e = wcsrchr(buf, L'\\'); if (e) wcscpy(e, L"\\ROMs");
            ShellExecute(h, L"open", buf, 0, 0, SW_SHOWNORMAL);
            return 0; }
        default:
            if (LOWORD(w) >= ID_OPTION && LOWORD(w) < ID_OPTION + OPTIONS) { refresh(); return 0; }
        }
        break;
    case WM_LINE: got((WCHAR *)l); free((void *)l); return 0;
    case WM_OVER: {
        DWORD code = 0;
        static int first = 1;
        GetExitCodeProcess(proc, &code);
        busy = 0;
        if (code && !failed) { SetWindowText(line, L"Stopped."); MessageBox(h, L"The builder stopped unexpectedly. Please try again.", TITLE, MB_ICONERROR); }
        for (i = 0; i < OPTIONS; i++) {         /* tick what can be built, the first time it can */
            static int offered[OPTIONS];
            if (possible(i) && !offered[i]) { offered[i] = 1; SendMessage(box[i], BM_SETCHECK, BST_CHECKED, 0); }
        }
        refresh();
        GetWindowText(line, buf, 200);
        if (!wcsncmp(buf, L"Looking at", 10) || !wcsncmp(buf, L"Unpacking", 9) || !buf[0] || !wcsncmp(buf, L"Downloading", 11) || (!code && !wcsncmp(buf, L"The download", 12))) {
            SendMessage(bar, PBM_SETPOS, 0, 0);
            SetWindowText(line, possible(0) ? L"Ready to build. About 3 minutes for each version." : L"Waiting for your files.");
        }
        if (first) { first = 0; if (__argc > 1) { wcscpy(list, L"add"); for (i = 1; i < __argc; i++) add(list, __wargv[i]); run(list); } }
        return 0; }
    case WM_CTLCOLORSTATIC:
        SetBkColor((HDC)w, GetSysColor(COLOR_WINDOW));
        for (i = 0; i < ITEMS; i++) if ((HWND)l == mark[i]) SetTextColor((HDC)w, colour[have[i]]);
        for (i = 0; i < OPTIONS; i++) if ((HWND)l == what[i]) SetTextColor((HDC)w, RGB(90, 90, 90));
        if ((HWND)l == note) SetTextColor((HDC)w, RGB(110, 110, 110));
        return (LRESULT)GetSysColorBrush(COLOR_WINDOW);
    case WM_CLOSE:
        if (busy && MessageBox(h, L"The builder is still working. Stop it?", TITLE, MB_YESNO | MB_ICONQUESTION) != IDYES) return 0;
        DestroyWindow(h);
        return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProc(h, m, w, l);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, WCHAR *args, int show)
{
    INITCOMMONCONTROLSEX ic = {sizeof ic, ICC_PROGRESS_CLASS | ICC_STANDARD_CLASSES};
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION ji = {0};
    WNDCLASS wc = {0};
    RECT rc = {0, 0, 0, 0};
    MSG msg;
    WCHAR *e;
    HDC dc = GetDC(0);
    (void)prev; (void)args;
    dpi = GetDeviceCaps(dc, LOGPIXELSX); ReleaseDC(0, dc);
    InitCommonControlsEx(&ic);
    GetModuleFileName(0, root, MAX_PATH * 2);
    e = wcsrchr(root, L'\\'); if (e) wcscpy(e, L"\\files");
    job = CreateJobObject(0, 0);                /* closing the window stops everything it started */
    ji.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    SetInformationJobObject(job, JobObjectExtendedLimitInformation, &ji, sizeof ji);
    wc.lpfnWndProc = proc_; wc.hInstance = inst; wc.lpszClassName = L"WolfensteinFxBuilder";
    wc.hCursor = LoadCursor(0, IDC_ARROW); wc.hbrBackground = GetSysColorBrush(COLOR_WINDOW);
    wc.hIcon = LoadIcon(inst, MAKEINTRESOURCE(1));
    RegisterClass(&wc);
    rc.right = px(600); rc.bottom = px(338 + 48 * OPTIONS);
    AdjustWindowRect(&rc, WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX, FALSE);
    win = CreateWindowEx(WS_EX_ACCEPTFILES, wc.lpszClassName, TITLE, WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
                         CW_USEDEFAULT, CW_USEDEFAULT, rc.right - rc.left, rc.bottom - rc.top, 0, 0, inst, 0);
    ShowWindow(win, show);
    refresh();
    run(L"status");
    while (GetMessage(&msg, 0, 0, 0) > 0)
        if (!IsDialogMessage(win, &msg)) { TranslateMessage(&msg); DispatchMessage(&msg); }
    return 0;
}
