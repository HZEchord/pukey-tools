//! The always-on-top window: plain Win32 + GDI, drawn from a `View`.
use crate::view::{View, DIM, FG, HOT, SAFE};
use std::ptr::{null, null_mut};
use windows_sys::Win32::Foundation::*;
use windows_sys::Win32::Graphics::Gdi::*;
use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::UI::HiDpi::*;
use windows_sys::Win32::UI::WindowsAndMessaging::*;

const BG: u32 = 0x1b1418;
const BOX: u32 = 0x2a2026;
const W: i32 = 440; // client width at 96 dpi
const PAD: i32 = 10;
const TIMER: usize = 1;

pub fn w(s: &str) -> Vec<u16> { s.encode_utf16().chain(std::iter::once(0)).collect() }
fn rgb(c: u32) -> u32 { ((c & 0xff) << 16) | (c & 0xff00) | (c >> 16) } // 0xRRGGBB -> COLORREF

pub struct Events { pub toggle_mute: bool, pub toggle_log: bool, pub open_folder: bool }

pub struct App {
    pub view: View,
    pub mute: bool,
    pub log: bool,
    pub tick: Box<dyn FnMut(&mut App) -> Option<Events>>, // called every 100 ms; may update view
    pub on_event: Box<dyn FnMut(&mut App, Events)>,
    pub on_close: Box<dyn FnMut(&mut App, i32, i32)>,
    hit_mute: RECT, hit_log: RECT, hit_open: RECT,
    fonts: Option<(u32, [HFONT; 5])>,
    height: i32,
}

const F_UI: usize = 0; const F_UI_B: usize = 1; const F_NAME: usize = 2; const F_NUM: usize = 3; const F_SMALL: usize = 4;

unsafe fn font(dpi: u32, pt: i32, bold: bool, face: &str) -> HFONT {
    CreateFontW(-(pt * dpi as i32 + 36) / 72, 0, 0, 0, if bold { 700 } else { 400 }, 0, 0, 0, 1, 0, 0, 5, 0, w(face).as_ptr())
}

impl App {
    pub fn new(view: View, mute: bool, log: bool, tick: Box<dyn FnMut(&mut App) -> Option<Events>>,
               on_event: Box<dyn FnMut(&mut App, Events)>, on_close: Box<dyn FnMut(&mut App, i32, i32)>) -> App {
        let z = RECT { left: 0, top: 0, right: 0, bottom: 0 };
        App { view, mute, log, tick, on_event, on_close, hit_mute: z, hit_log: z, hit_open: z, fonts: None, height: 0 }
    }

    unsafe fn fonts(&mut self, dpi: u32) -> [HFONT; 5] {
        if let Some((d, f)) = self.fonts { if d == dpi { return f; } for h in f { DeleteObject(h); } }
        let ui = "Microsoft JhengHei UI";
        let f = [font(dpi, 9, false, ui), font(dpi, 10, true, ui), font(dpi, 11, true, ui), font(dpi, 22, true, "Consolas"), font(dpi, 10, false, ui)];
        self.fonts = Some((dpi, f));
        f
    }

    /// Draw everything (or just measure when `dc_draw` is false). Returns the content height in px.
    unsafe fn layout(&mut self, dc: HDC, dpi: u32, draw: bool) -> i32 {
        let s = |v: i32| v * dpi as i32 / 96;
        let f = self.fonts(dpi);
        let (pad, width) = (s(PAD), s(W));
        SetBkMode(dc, TRANSPARENT as _);
        let text = |dc: HDC, font: HFONT, color: u32, t: &str, x: i32, y: i32, wd: i32, flags: u32| -> i32 {
            if t.is_empty() { return 0; }
            SelectObject(dc, font);
            SetTextColor(dc, rgb(color));
            let mut r = RECT { left: x, top: y, right: x + wd, bottom: y };
            let ws = w(t);
            DrawTextW(dc, ws.as_ptr(), -1, &mut r, flags | DT_CALCRECT | DT_NOPREFIX);
            let h = r.bottom - r.top;
            if draw { let mut r2 = RECT { left: x, top: y, right: x + wd, bottom: y + h }; DrawTextW(dc, ws.as_ptr(), -1, &mut r2, flags | DT_NOPREFIX); }
            h
        };
        let extent = |dc: HDC, font: HFONT, t: &str| -> (i32, i32) {
            SelectObject(dc, font);
            let ws: Vec<u16> = t.encode_utf16().collect();
            let mut sz = SIZE { cx: 0, cy: 0 };
            GetTextExtentPoint32W(dc, ws.as_ptr(), ws.len() as i32, &mut sz);
            (sz.cx, sz.cy)
        };
        let mut y = s(8);
        // --- top row: status on the left, check boxes on the right
        let row_h = extent(dc, f[F_SMALL], "回").1;
        let mut right = width - pad;
        let mut check = |dc: HDC, label: &str, on: bool, right: &mut i32| -> RECT {
            let (tw, _) = extent(dc, f[F_UI], label);
            let bx = s(11);
            let x0 = *right - tw - bx - s(5);
            let r = RECT { left: x0, top: y, right: *right, bottom: y + row_h };
            if draw {
                let by = y + (row_h - bx) / 2;
                let pen = CreatePen(PS_SOLID as _, 1, rgb(DIM));
                let old = SelectObject(dc, pen);
                let ob = SelectObject(dc, GetStockObject(NULL_BRUSH));
                Rectangle(dc, x0, by, x0 + bx, by + bx);
                SelectObject(dc, ob); SelectObject(dc, old); DeleteObject(pen);
                if on {
                    let br = CreateSolidBrush(rgb(SAFE));
                    let rr = RECT { left: x0 + s(3), top: by + s(3), right: x0 + bx - s(3) + 1, bottom: by + bx - s(3) + 1 };
                    FillRect(dc, &rr, br); DeleteObject(br);
                }
                SelectObject(dc, f[F_UI]); SetTextColor(dc, rgb(if on { FG } else { DIM }));
                let ws: Vec<u16> = label.encode_utf16().collect();
                TextOutW(dc, x0 + bx + s(5), y + (row_h - extent(dc, f[F_UI], label).1) / 2, ws.as_ptr(), ws.len() as i32);
            }
            *right = x0 - s(12);
            r
        };
        self.hit_mute = check(dc, "背景靜音", self.mute, &mut right);
        right += s(6);
        let (ow, oh) = extent(dc, f[F_UI], "開啟");
        self.hit_open = RECT { left: right - ow, top: y, right, bottom: y + row_h };
        if draw {
            SelectObject(dc, f[F_UI]); SetTextColor(dc, rgb(DIM));
            let ws: Vec<u16> = "開啟".encode_utf16().collect();
            let ty = y + (row_h - oh) / 2;
            TextOutW(dc, right - ow, ty, ws.as_ptr(), ws.len() as i32);
            let pen = CreatePen(PS_SOLID as _, 1, rgb(DIM)); let old = SelectObject(dc, pen);
            MoveToEx(dc, right - ow, ty + oh - 1, null_mut()); LineTo(dc, right, ty + oh - 1);
            SelectObject(dc, old); DeleteObject(pen);
        }
        right -= ow + s(4);
        self.hit_log = check(dc, "對局記錄", self.log, &mut right);
        let status = self.view.status.clone();
        let sh = text(dc, f[F_SMALL], DIM, &status, pad, y, (right - pad).max(s(120)), DT_WORDBREAK);
        y += sh.max(row_h) + s(6);
        // --- three glasses
        let gap = s(8);
        let bw = (width - 2 * pad - 2 * gap) / 3;
        let (nh, ah, th) = (extent(dc, f[F_NAME], "酒").1, extent(dc, f[F_NUM], "0").1, extent(dc, f[F_UI], "得").1);
        let bh = s(6) + nh + ah + th + s(6);
        for i in 0..3 {
            let x = pad + i as i32 * (bw + gap);
            if draw { let br = CreateSolidBrush(rgb(BOX)); FillRect(dc, &RECT { left: x, top: y, right: x + bw, bottom: y + bh }, br); DeleteObject(br); }
            let c = self.view.cups.get(i).cloned();
            let fl = DT_CENTER | DT_SINGLELINE | DT_END_ELLIPSIS;
            match c {
                Some(c) => {
                    text(dc, f[F_NAME], FG, &c.name, x, y + s(6), bw, fl);
                    text(dc, f[F_NUM], c.color, &c.alc, x, y + s(6) + nh, bw, fl);
                    text(dc, f[F_UI], DIM, &c.tag, x, y + s(6) + nh + ah, bw, fl);
                }
                None => { text(dc, f[F_NAME], FG, "—", x, y + s(6), bw, fl); }
            }
        }
        y += bh + s(6);
        let inner = width - 2 * pad;
        for (t, color) in [(self.view.extra.clone(), DIM), (self.view.margin.clone(), FG), (self.view.famrule.clone(), HOT)] {
            let h = text(dc, f[F_UI], color, &t, pad, y, inner, DT_WORDBREAK);
            if h > 0 { y += h + s(3); }
        }
        // --- hand: one run per card so unusable cards can be red; wraps between cards
        if !self.view.hand.is_empty() {
            let lh = extent(dc, f[F_UI], "手").1;
            let mut x = pad;
            let mut run = |dc: HDC, t: &str, color: u32, x: &mut i32, y: &mut i32| {
                let (tw, _) = extent(dc, f[F_UI], t);
                if *x + tw > pad + inner && *x > pad { *x = pad; *y += lh + s(1); }
                if draw { SetTextColor(dc, rgb(color)); let ws: Vec<u16> = t.encode_utf16().collect(); TextOutW(dc, *x, *y, ws.as_ptr(), ws.len() as i32); }
                *x += tw;
            };
            run(dc, "手牌：", DIM, &mut x, &mut y);
            for (i, (t, ok)) in self.view.hand.clone().iter().enumerate() {
                if i > 0 { run(dc, "、", DIM, &mut x, &mut y); }
                run(dc, t, if *ok { FG } else { HOT }, &mut x, &mut y);
            }
            y += lh + s(4);
        }
        let advice = self.view.advice.clone();
        let h = text(dc, f[F_UI_B], SAFE, &advice, pad, y, inner, DT_WORDBREAK);
        if h > 0 { y += h; }
        y + s(10)
    }

    unsafe fn paint(&mut self, hwnd: HWND) {
        let mut ps: PAINTSTRUCT = std::mem::zeroed();
        let dc = BeginPaint(hwnd, &mut ps);
        let mut rc: RECT = std::mem::zeroed();
        GetClientRect(hwnd, &mut rc);
        let mem = CreateCompatibleDC(dc);
        let bmp = CreateCompatibleBitmap(dc, rc.right, rc.bottom);
        let old = SelectObject(mem, bmp);
        let br = CreateSolidBrush(rgb(BG));
        FillRect(mem, &rc, br);
        DeleteObject(br);
        let dpi = GetDpiForWindow(hwnd);
        self.layout(mem, dpi, true);
        BitBlt(dc, 0, 0, rc.right, rc.bottom, mem, 0, 0, SRCCOPY);
        SelectObject(mem, old);
        DeleteObject(bmp);
        DeleteDC(mem);
        EndPaint(hwnd, &ps);
    }

    /// Resize the window to fit the content, then repaint.
    unsafe fn refresh(&mut self, hwnd: HWND) {
        let dpi = GetDpiForWindow(hwnd);
        let dc = GetDC(hwnd);
        let h = self.layout(dc, dpi, false);
        ReleaseDC(hwnd, dc);
        if h != self.height {
            self.height = h;
            let mut r = RECT { left: 0, top: 0, right: W * dpi as i32 / 96, bottom: h };
            AdjustWindowRectExForDpi(&mut r, GetWindowLongW(hwnd, GWL_STYLE) as u32, 0, GetWindowLongW(hwnd, GWL_EXSTYLE) as u32, dpi);
            SetWindowPos(hwnd, null_mut(), 0, 0, r.right - r.left, r.bottom - r.top, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
        }
        InvalidateRect(hwnd, null(), 0);
    }
}

unsafe extern "system" fn wndproc(hwnd: HWND, msg: u32, wp: WPARAM, lp: LPARAM) -> LRESULT {
    let app = GetWindowLongPtrW(hwnd, GWLP_USERDATA) as *mut App;
    if app.is_null() { return DefWindowProcW(hwnd, msg, wp, lp); }
    let app = &mut *app;
    match msg {
        WM_TIMER => {
            let before = app.view.clone();
            let mut tick = std::mem::replace(&mut app.tick, Box::new(|_| None));
            tick(app);
            app.tick = tick;
            if app.view != before { app.refresh(hwnd); }
            0
        }
        WM_PAINT => { app.paint(hwnd); 0 }
        WM_ERASEBKGND => 1,
        WM_DPICHANGED => {
            let r = &*(lp as *const RECT);
            SetWindowPos(hwnd, null_mut(), r.left, r.top, r.right - r.left, r.bottom - r.top, SWP_NOZORDER | SWP_NOACTIVATE);
            app.height = 0;
            app.refresh(hwnd);
            0
        }
        WM_LBUTTONUP => {
            let pt = POINT { x: (lp & 0xffff) as i16 as i32, y: ((lp >> 16) & 0xffff) as i16 as i32 };
            let inside = |r: &RECT| pt.x >= r.left && pt.x < r.right && pt.y >= r.top && pt.y < r.bottom;
            let ev = Events { toggle_mute: inside(&app.hit_mute), toggle_log: inside(&app.hit_log), open_folder: inside(&app.hit_open) };
            if ev.toggle_mute || ev.toggle_log || ev.open_folder {
                let mut f = std::mem::replace(&mut app.on_event, Box::new(|_, _| {}));
                f(app, ev);
                app.on_event = f;
                InvalidateRect(hwnd, null(), 0);
            }
            0
        }
        WM_SETCURSOR if (lp & 0xffff) as u32 == HTCLIENT => {
            let mut pt: POINT = std::mem::zeroed();
            GetCursorPos(&mut pt);
            windows_sys::Win32::Graphics::Gdi::ScreenToClient(hwnd, &mut pt);
            let inside = |r: &RECT| pt.x >= r.left && pt.x < r.right && pt.y >= r.top && pt.y < r.bottom;
            let hand = inside(&app.hit_mute) || inside(&app.hit_log) || inside(&app.hit_open);
            SetCursor(LoadCursorW(null_mut(), if hand { IDC_HAND } else { IDC_ARROW }));
            1
        }
        WM_CLOSE => {
            let mut r: RECT = std::mem::zeroed();
            GetWindowRect(hwnd, &mut r);
            let mut f = std::mem::replace(&mut app.on_close, Box::new(|_, _, _| {}));
            f(app, r.left, r.top);
            DestroyWindow(hwnd);
            0
        }
        WM_DESTROY => { PostQuitMessage(0); 0 }
        _ => DefWindowProcW(hwnd, msg, wp, lp),
    }
}

/// Create the window at (x, y) and run the message loop until it is closed.
pub fn run(app: App, x: i32, y: i32) {
    unsafe {
        SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
        let hinst = GetModuleHandleW(null());
        let class = w("PukeyOverlayWindow");
        let wc = WNDCLASSW { style: 0, lpfnWndProc: Some(wndproc), cbClsExtra: 0, cbWndExtra: 0, hInstance: hinst,
                             hIcon: { let h = LoadIconW(hinst, 1 as *const u16); if h.is_null() { LoadIconW(null_mut(), IDI_APPLICATION) } else { h } }, hCursor: LoadCursorW(null_mut(), IDC_ARROW),
                             hbrBackground: null_mut(), lpszMenuName: null(), lpszClassName: class.as_ptr() };
        RegisterClassW(&wc);
        let hwnd = CreateWindowExW(WS_EX_TOPMOST | WS_EX_LAYERED, class.as_ptr(), w("Pukey 牌底").as_ptr(),
                                   WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX, x, y, 460, 220, null_mut(), null_mut(), hinst, null());
        if hwnd.is_null() { return; }
        SetLayeredWindowAttributes(hwnd, 0, 235, LWA_ALPHA);
        let app = Box::into_raw(Box::new(app));
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, app as isize);
        (*app).refresh(hwnd);
        ShowWindow(hwnd, SW_SHOWNOACTIVATE);
        SetTimer(hwnd, TIMER, 100, None);
        let mut msg: MSG = std::mem::zeroed();
        while GetMessageW(&mut msg, null_mut(), 0, 0) > 0 {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        drop(Box::from_raw(app));
    }
}
