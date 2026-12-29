/* Wolfenstein FX Builder: the window. Drop files on it, press Build. The work is done by builder.py (see there for the
   lines it sends). The window is one small picture, 400 dots wide, drawn here line by line and shown at least twice as big,
   in the manner of the game's menus. Nothing in it comes from the game. Build: tools/builder/package.py. License: GNU GPL v3. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <shellapi.h>
#include <dwmapi.h>
#include <wchar.h>
#include <stdlib.h>

#define WM_LINE (WM_APP + 1)            /* lParam: a line of text from builder.py, to be freed */
#define WM_OVER (WM_APP + 2)
enum { ID_CHOOSE = 100, ID_ENGINE, ID_BUILD, ID_OPEN, ID_MARK = 200, ID_OPTION = 300 };

/* What is needed, and what can be built. More games and mission packs: more rows here (and in builder.py). */
enum { WOLF, SPEAR, WAD, ENGINE, ITEMS };
static const WCHAR *item[ITEMS] = {L"wolf", L"spear", L"wad", L"engine"};
static const struct { const WCHAR *name, *more; int game; } pack[] = {
    {L"The Original Missions", L"Episodes 1 to 3", WOLF},
    {L"The Nocturnal Missions", L"Episodes 4 to 6", WOLF},
    {L"Spear of Destiny", L"All 21 floors", SPEAR},
};
static const struct { const WCHAR *name, *what; int doom2; } look[] = {
    {L"Classic", L"the textures you remember from the DOS original", 0},
    {L"Enhanced", L"uses enhanced textures from Doom II (needs DOOM2.WAD)", 1},
};
enum { PACKS = sizeof pack / sizeof *pack, LOOKS = sizeof look / sizeof *look, OPTIONS = PACKS * LOOKS };
static const WCHAR *option[OPTIONS] = {L"classic", L"enhanced", L"nocturnal-classic", L"nocturnal-enhanced", L"spear-classic", L"spear-enhanced"};

/* The picture, in dots */
enum { WIDE = 400, FILES = 66, ROW = 16, ROMS = FILES + ROW * ITEMS + 28, LINE = 27, WHAT = ROMS + LINE * PACKS + 10,
       BAR = WHAT + 13 * LOOKS + 8, TALL = BAR + 54, COL = 206, STEP = 88 };
enum { BACK = 0x8A0000, PANEL = 0x590000, LIGHT = 0xD42020, DARK = 0x340000, GREY = 0xC4B8B0, WHITE = 0xFFFFFF, GOLD = 0xFCD848,
       DIM = 0xB87C70, GREEN = 0x58D858, BLUE = 0x20206C, KEY = 0xFF00FF };

static HWND win, text[ITEMS], box[OPTIONS], line, bChoose, bEngine, bBuild, bOpen, hot;
static HFONT font, bold, big;
static HDC cv;
static DWORD *dot;
static int zoom = 2, tick[OPTIONS], done_;      /* done_: of the progress bar, 0 to 1000 */
static HANDLE job, proc;
static WCHAR root[MAX_PATH * 2];
static int have[ITEMS], busy, failed;   /* have: 0 no, 1 warn, 2 ok, 3 not there, but not needed either */
static const WCHAR *TITLE = L"Wolfenstein FX Builder";

static int there(int i) { return have[i] == 1 || have[i] == 2; }

static int possible(int i) { return there(pack[i / LOOKS].game) && there(ENGINE) && (!look[i % LOOKS].doom2 || there(WAD)); }

/* ---- the picture ---- */
static COLORREF rgb(DWORD c) { return RGB(c >> 16 & 255, c >> 8 & 255, c & 255); }

static void fill(int x, int y, int w, int h, DWORD c)
{
    int i, j;
    for (j = max(0, y); j < min(TALL, y + h); j++) for (i = max(0, x); i < min(WIDE, x + w); i++) dot[j * WIDE + i] = c;
}

static void frame(int x, int y, int w, int h, DWORD top, DWORD bottom)
{
    fill(x, y, w, 1, top); fill(x, y, 1, h, top);
    fill(x, y + h - 1, w, 1, bottom); fill(x + w - 1, y, 1, h, bottom);
}

static int words(HFONT f, const WCHAR *s, int x, int y, int w, DWORD c, UINT how)       /* -> its width */
{
    RECT r = {x, y, x + w, y + 40};
    SIZE z;
    SelectObject(cv, f); SetTextColor(cv, rgb(c));
    DrawText(cv, s, -1, &r, DT_SINGLELINE | DT_NOPREFIX | DT_END_ELLIPSIS | how);
    GetTextExtentPoint32(cv, s, (int)wcslen(s), &z);
    GdiFlush();
    return z.cx;
}

/* our own little pistol, it points at the line in question */
static void pistol(int x, int y)
{
    static const char *p[] = {"..............k..", ".kkkkkkkkkkkkkkk", "kwwwwwwwwwwwwwsk", "kssssssssssssssk", "kggggggggkkkkkkk", "kkkbbkgkgk......",
                              ".kbbbkkkk.......", ".kbbk...........", "kbbbk...........", "kbbbk...........", "kkkkk..........."};
    int i, j;
    for (j = 0; j < (int)(sizeof p / sizeof *p); j++) for (i = 0; p[j][i]; i++) {
        char c = p[j][i];
        if (c != '.') fill(x + i, y + j, 1, 1, c == 'k' ? 0x100808 : c == 'w' ? 0xE8E8F0 : c == 's' ? 0xA0A0B0 : c == 'g' ? 0x686878 : 0x8C5428);
    }
}

static int is_hot(HWND h) { return IsWindowEnabled(h) && (h == hot || (!hot && h == GetFocus())); }

static RECT place(HWND h)               /* where a control lies in the picture */
{
    RECT r;
    GetWindowRect(h, &r);
    MapWindowPoints(0, win, (POINT *)&r, 2);
    r.left /= zoom; r.top /= zoom; r.right /= zoom; r.bottom /= zoom;
    return r;
}

static void button(HWND h, HFONT f, int dy)
{
    static WCHAR s[64];
    RECT r = place(h);
    int w = r.right - r.left, t = r.bottom - r.top, down = SendMessage(h, BM_GETSTATE, 0, 0) & BST_PUSHED ? 1 : 0, on = IsWindowEnabled(h);
    if (!IsWindowVisible(h)) return;
    fill(r.left, r.top, w, t, 0x200000);
    fill(r.left + 1, r.top + 1, w - 2, t - 2, !on ? 0x6C1010 : is_hot(h) ? 0xB01818 : 0x9C1010);
    frame(r.left + 1, r.top + 1, w - 2, t - 2, !on ? 0x7C2020 : down ? DARK : 0xE84840, !on ? 0x5C0808 : down ? 0xE84840 : 0x580000);
    GetWindowText(h, s, 64);
    if (on) words(f, s, r.left + 1 + down, r.top + dy + 1 + down, w, 0x300000, DT_CENTER);
    words(f, s, r.left + down, r.top + dy + down, w, !on ? DIM : is_hot(h) ? WHITE : h == bBuild ? GOLD : 0xE8DCD4, DT_CENTER);
}

static void panel(int y, int h) { fill(10, y, WIDE - 20, h, PANEL); frame(10, y, WIDE - 20, h, DARK, LIGHT); }

static void paint(void)
{
    static const WCHAR *NAME = L"WOLFENSTEIN FX BUILDER";
    static WCHAR s[400];
    int i, x, y;
    fill(0, 0, WIDE, TALL, BACK);
    fill(0, 4, WIDE, 28, 0); fill(0, 33, WIDE, 1, 0);                   /* the title on its black band, in gold */
    words(big, NAME, 0, 3, WIDE, KEY, DT_CENTER);
    for (y = 4; y < 32; y++) for (x = 0; x < WIDE; x++) if (dot[y * WIDE + x] == KEY) {
        int k = max(0, min(255, (y - 8) * 255 / 19));
        dot[y * WIDE + x] = (252 - k / 8) << 16 | (244 - k * 118 / 255) << 8 | (150 - k * 134 / 255);
    }
    words(font, L"Makes SNES ROMs from your own games. Drop your files on this window.", 0, 35, WIDE, 0xE8C8B8, DT_CENTER);

    words(bold, L"Your files", 14, FILES - 14, 200, GOLD, 0);
    panel(FILES, ROW * ITEMS + 6);
    for (i = 0; i < ITEMS; i++) {
        static const DWORD lamp[4] = {0xF03828, 0xF0A020, GREEN, 0x80504C};
        y = FILES + 3 + ROW * i;
        fill(20, y + 4, 8, 8, 0x180000); fill(21, y + 5, 6, 6, lamp[have[i]]);
        if (have[i] != 3) fill(22, y + 6, 2, 2, 0xFFF0E0);
        GetWindowText(text[i], s, 400);
        words(font, s, 36, y + 1, i == ENGINE ? 262 : 340, have[i] == 3 ? DIM : have[i] ? WHITE : GREY, 0);
    }
    words(bold, L"Your cartridges", 14, ROMS - 14, 200, GOLD, 0);
    panel(ROMS, LINE * PACKS + 6);
    for (i = 0; i < PACKS; i++) {
        int can = possible(i * LOOKS), point = 0, k;
        y = ROMS + 3 + LINE * i;
        if (pack[i].game == SPEAR) {                                    /* its menus are blue */
            fill(11, y - 1, WIDE - 22, LINE + 3, BLUE); fill(11, y - 1, WIDE - 22, 1, 0x101040);
        }
        for (k = 0; k < LOOKS; k++) point |= is_hot(box[i * LOOKS + k]);
        if (point) pistol(15, y + 7);
        words(bold, pack[i].name, 38, y + 1, 166, can ? WHITE : DIM, 0);
        words(font, pack[i].more, 38, y + 13, 166, can ? GREY : DIM, 0);
    }
    for (i = 0; i < OPTIONS; i++) {
        RECT r = place(box[i]);
        int on = IsWindowEnabled(box[i]), h = is_hot(box[i]);
        x = r.left + 3; y = r.top + 5;
        fill(x, y, 11, 11, 0x100000); frame(x, y, 11, 11, DARK, on ? 0xC88070 : 0x704040);
        if (tick[i]) { fill(x + 2, y + 2, 7, 7, on ? 0xF0B818 : 0x907040); fill(x + 3, y + 3, 3, 2, on ? 0xFFF4B0 : 0xA88858); }
        words(font, look[i % LOOKS].name, x + 16, y - 1, 70, !on && !(busy && tick[i]) ? DIM : h ? WHITE : tick[i] ? GOLD : GREY, 0);
    }
    for (i = 0; i < LOOKS; i++) {
        x = 14 + words(bold, look[i].name, 14, WHAT + 13 * i, 100, 0xF0C8A0, 0);
        words(font, look[i].what, x + 7, WHAT + 13 * i, WIDE - x - 16, 0xE8C8B8, 0);
    }
    fill(14, BAR, 270, 12, 0); frame(14, BAR, 270, 12, DARK, LIGHT);    /* how far it is */
    i = done_ * 266 / 1000;
    if (i > 0) { fill(16, BAR + 2, i, 8, done_ == 1000 ? 0x209820 : 0xC87808); fill(16, BAR + 3, max(0, i - 1), 2, done_ == 1000 ? 0x88F088 : 0xFCDC70); }
    GetWindowText(line, s, 400);
    words(font, s, 14, BAR + 16, 270, WHITE, 0);
    words(font, L"Free and unofficial. Your files stay on this PC. Please don't share the ROMs.", 0, TALL - 16, WIDE, 0xE0A898, DT_CENTER);
    button(bEngine, font, 1); button(bChoose, font, 1); button(bOpen, font, 1); button(bBuild, big, 1);
}

static void show(HDC dc, const RECT *r)         /* r: the part of the picture that comes to the corner of dc, or all of it */
{
    RECT a = {0, 0, WIDE, TALL};
    if (r) a = *r;
    paint();
    SetStretchBltMode(dc, COLORONCOLOR);
    StretchBlt(dc, 0, 0, (a.right - a.left) * zoom, (a.bottom - a.top) * zoom, cv, a.left, a.top, a.right - a.left, a.bottom - a.top, SRCCOPY);
}

static void redraw(void) { RedrawWindow(win, 0, 0, RDW_INVALIDATE | RDW_ALLCHILDREN); }

static void refresh(void)
{
    int i, any = 0;
    for (i = 0; i < OPTIONS; i++) {
        int can = !busy && possible(i);
        if (!can && !busy) tick[i] = 0;
        EnableWindow(box[i], can);
        any |= tick[i];
    }
    EnableWindow(bChoose, !busy);
    EnableWindow(bEngine, !busy && have[ENGINE] != 2);
    EnableWindow(bBuild, !busy && any);
    redraw();
}

static void say(int far_, const WCHAR *s)
{
    if (far_ >= 0) done_ = min(1000, far_);
    if (s) SetWindowText(line, s);
    redraw();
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
            redraw();
        }
    } else if (!wcsncmp(s, L"@progress ", 10)) {
        rest = wcschr(s + 10, L' ');
        say(_wtoi(s + 10), rest ? rest + 1 : 0);
    } else if (!wcsncmp(s, L"@done ", 6)) {
        ShowWindow(bOpen, SW_SHOW);
        say(1000, s + 6);
        FlashWindow(win, TRUE);
        MessageBeep(MB_OK);
    } else if (!wcsncmp(s, L"@note ", 6)) MessageBox(win, s + 6, TITLE, MB_ICONINFORMATION);
    else if (!wcsncmp(s, L"@browser ", 9)) {
        failed = 1;
        say(0, L"The download did not work.");
        if (MessageBox(win, L"The download did not work. Are you online?\n\nYour web browser may have more luck. Get the file there "
                       L"now? When it is finished, drop the zip on this window (no need to unpack it).", TITLE,
                       MB_YESNO | MB_ICONWARNING) == IDYES && !wcsncmp(s + 9, L"https://github.com/", 19))
            ShellExecute(win, L"open", s + 9, 0, 0, SW_SHOWNORMAL);
    } else if (!wcsncmp(s, L"@error ", 7)) {
        failed = 1;
        say(0, L"Stopped.");
        MessageBox(win, s + 7, TITLE, MB_ICONWARNING);
    }
}

/* The controls are real ones (keyboard, screen readers), but each shows its part of the picture. */
static LRESULT CALLBACK watch(HWND h, UINT m, WPARAM w, LPARAM l, UINT_PTR id, DWORD_PTR ref)
{
    (void)id; (void)ref;
    if (m == WM_MOUSEMOVE && hot != h) {
        TRACKMOUSEEVENT t = {sizeof t, TME_LEAVE, h, 0};
        hot = h; TrackMouseEvent(&t); redraw();
    } else if (m == WM_MOUSELEAVE && hot == h) { hot = 0; redraw(); }
    else if (m == WM_SETFOCUS || m == WM_KILLFOCUS || m == BM_SETSTATE) {
        LRESULT r = DefSubclassProc(h, m, w, l);
        redraw();
        return r;
    }
    return DefSubclassProc(h, m, w, l);
}

static HWND make(const WCHAR *cls, const WCHAR *txt, int x, int y, int w, int h, int id)
{
    int b = *cls == L'B';
    HWND c = CreateWindow(cls, txt, WS_CHILD | WS_VISIBLE | (b ? BS_OWNERDRAW | WS_TABSTOP : SS_OWNERDRAW), x * zoom, y * zoom, w * zoom,
                          h * zoom, win, (HMENU)(INT_PTR)id, GetModuleHandle(0), 0);
    if (b) SetWindowSubclass(c, watch, 0, 0);
    return c;
}

static HFONT mkfont(const WCHAR *name, int dots, int weight)
{
    return CreateFont(-dots, 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0, NONANTIALIASED_QUALITY, 0, name);
}

static void create(void)
{
    static WCHAR s[200];
    BITMAPINFO bi = {{sizeof bi.bmiHeader, WIDE, -TALL, 1, 32, BI_RGB}};
    int i;
    cv = CreateCompatibleDC(0);
    SelectObject(cv, CreateDIBSection(cv, &bi, DIB_RGB_COLORS, (void **)&dot, 0, 0));
    SetBkMode(cv, TRANSPARENT);
    font = mkfont(L"Tahoma", 11, FW_NORMAL); bold = mkfont(L"Tahoma", 11, FW_BOLD); big = mkfont(L"Arial Black", 20, FW_BLACK);
    for (i = 0; i < ITEMS; i++) text[i] = make(L"STATIC", L"...", 36, FILES + 4 + ROW * i, i == ENGINE ? 262 : 340, 14, ID_MARK + i);
    bChoose = make(L"BUTTON", L"Choose files...", WIDE - 98, FILES - 18, 88, 16, ID_CHOOSE);
    bEngine = make(L"BUTTON", L"Download", WIDE - 86, FILES + 3 + ROW * ENGINE, 72, 16, ID_ENGINE);
    for (i = 0; i < OPTIONS; i++) {
        _snwprintf(s, 199, L"%ls: %ls", pack[i / LOOKS].name, look[i % LOOKS].name);
        box[i] = make(L"BUTTON", s, COL + STEP * (i % LOOKS), ROMS + 6 + LINE * (i / LOOKS), STEP - 2, 21, ID_OPTION + i);
    }
    bBuild = make(L"BUTTON", L"BUILD", WIDE - 106, BAR - 1, 96, 32, ID_BUILD);
    line = make(L"STATIC", L"", 14, BAR + 16, 270, 14, 0);
    bOpen = make(L"BUTTON", L"Open ROMs folder", 184, BAR + 15, 100, 16, ID_OPEN);
    ShowWindow(bOpen, SW_HIDE);
}

static LRESULT CALLBACK proc_(HWND h, UINT m, WPARAM w, LPARAM l)
{
    static WCHAR list[32000], buf[32000];
    static HWND last;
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
        case IDOK:                      /* Enter */
            if (GetFocus() != h) SendMessage(GetFocus(), BM_CLICK, 0, 0);
            return 0;
        case ID_CHOOSE: {
            OPENFILENAME o = {sizeof o};
            buf[0] = 0;
            o.hwndOwner = h; o.lpstrFile = buf; o.nMaxFile = 32000;
            o.lpstrFilter = L"Wolfenstein 3D, Spear of Destiny, Doom II, DOOM-FX\0*.wl6;*.sod;*.sd1;*.exe;*.wad;*.zip\0All files\0*.*\0";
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
            for (i = 0; i < OPTIONS; i++) if (tick[i]) { wcscat(list, L" "); wcscat(list, option[i]); }
            ShowWindow(bOpen, SW_HIDE);
            run(list);
            return 0;
        case ID_OPEN: {
            WCHAR *e;
            wcscpy(buf, root); e = wcsrchr(buf, L'\\'); if (e) wcscpy(e, L"\\ROMs");
            ShellExecute(h, L"open", buf, 0, 0, SW_SHOWNORMAL);
            return 0; }
        default:
            if (LOWORD(w) >= ID_OPTION && LOWORD(w) < ID_OPTION + OPTIONS) { tick[LOWORD(w) - ID_OPTION] ^= 1; refresh(); return 0; }
        }
        break;
    case WM_LINE: got((WCHAR *)l); free((void *)l); return 0;
    case WM_OVER: {
        DWORD code = 0;
        static int first = 1;
        GetExitCodeProcess(proc, &code);
        busy = 0;
        if (code && !failed) { say(-1, L"Stopped."); MessageBox(h, L"The builder stopped unexpectedly. Please try again.", TITLE, MB_ICONERROR); }
        for (i = 0; i < OPTIONS; i++) {         /* tick what can be built, the first time it can */
            static int offered[OPTIONS];
            if (possible(i) && !offered[i]) { offered[i] = 1; tick[i] = 1; }
        }
        refresh();
        GetWindowText(line, buf, 200);
        if (!wcsncmp(buf, L"Looking at", 10) || !wcsncmp(buf, L"Unpacking", 9) || !buf[0] || !wcsncmp(buf, L"Downloading", 11) || (!code && !wcsncmp(buf, L"The download", 12))) {
            for (n = i = 0; i < OPTIONS; i++) n |= possible(i);
            say(0, n ? L"Ready. About 3 minutes for each ROM." : L"Waiting for your files.");
        }
        if (first) { first = 0; if (__argc > 1) { wcscpy(list, L"add"); for (i = 1; i < __argc; i++) add(list, __wargv[i]); run(list); } }
        return 0; }
    case WM_PAINT: {
        PAINTSTRUCT ps;
        show(BeginPaint(h, &ps), 0);
        EndPaint(h, &ps);
        return 0; }
    case WM_DRAWITEM: {
        DRAWITEMSTRUCT *d = (DRAWITEMSTRUCT *)l;
        RECT r = place(d->hwndItem);
        show(d->hDC, &r);
        return TRUE; }
    case WM_ERASEBKGND: return 1;
    case WM_ACTIVATE:                   /* the focus stays where it was */
        if (LOWORD(w) == WA_INACTIVE) last = GetFocus(); else if (last && IsWindowEnabled(last)) SetFocus(last); else SetFocus(h);
        return 0;
    case WM_CLOSE:
        if (busy && MessageBox(h, L"The builder is still working. Stop it?", TITLE, MB_YESNO | MB_ICONQUESTION) != IDYES) return 0;
        DestroyWindow(h);
        return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProc(h, m, w, l);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, WCHAR *args, int how)
{
    INITCOMMONCONTROLSEX ic = {sizeof ic, ICC_STANDARD_CLASSES};
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION ji = {0};
    WNDCLASS wc = {0};
    RECT rc = {0, 0, 0, 0}, desk;
    COLORREF dark = RGB(60, 0, 0), light = RGB(252, 216, 72);
    DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_CLIPCHILDREN;
    MSG msg;
    WCHAR *e;
    HDC dc = GetDC(0);
    (void)prev; (void)args;
    SystemParametersInfo(SPI_GETWORKAREA, 0, &desk, 0);
    zoom = max(2, (GetDeviceCaps(dc, LOGPIXELSX) + 24) / 48);   /* 2 at 100 %, 3 at 150 %, 4 at 200 %: whole dots only */
    while (zoom > 1 && (TALL * zoom + 40 > desk.bottom - desk.top || WIDE * zoom + 16 > desk.right - desk.left)) zoom--;
    ReleaseDC(0, dc);
    InitCommonControlsEx(&ic);
    GetModuleFileName(0, root, MAX_PATH * 2);
    e = wcsrchr(root, L'\\'); if (e) wcscpy(e, L"\\files");
    job = CreateJobObject(0, 0);                /* closing the window stops everything it started */
    ji.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    SetInformationJobObject(job, JobObjectExtendedLimitInformation, &ji, sizeof ji);
    wc.lpfnWndProc = proc_; wc.hInstance = inst; wc.lpszClassName = L"WolfensteinFxBuilder";
    wc.hCursor = LoadCursor(0, IDC_ARROW); wc.hbrBackground = 0;
    wc.hIcon = LoadIcon(inst, MAKEINTRESOURCE(1));
    RegisterClass(&wc);
    rc.right = WIDE * zoom; rc.bottom = TALL * zoom;
    AdjustWindowRect(&rc, style, FALSE);
    win = CreateWindowEx(WS_EX_ACCEPTFILES, wc.lpszClassName, TITLE, style,
                         CW_USEDEFAULT, CW_USEDEFAULT, rc.right - rc.left, rc.bottom - rc.top, 0, 0, inst, 0);
    DwmSetWindowAttribute(win, 35, &dark, sizeof dark);         /* the title bar's colours (Windows 11) */
    DwmSetWindowAttribute(win, 36, &light, sizeof light);
    ShowWindow(win, how);
    refresh();
    run(L"status");
    while (GetMessage(&msg, 0, 0, 0) > 0)
        if (!IsDialogMessage(win, &msg)) { TranslateMessage(&msg); DispatchMessage(&msg); }
    return 0;
}
