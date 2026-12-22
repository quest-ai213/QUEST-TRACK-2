# desktop.py · 자비스 화면을 '진짜 바탕화면' 층(바탕화면 아이콘 바로 밑)에 붙이고,
#              바탕화면 아이콘을 숨기거나 되살리는 도구 (Windows 전용, 설치 필요 없음)
import ctypes, time, winreg
from ctypes import wintypes as wt

u = ctypes.WinDLL('user32', use_last_error=True)
dwm = ctypes.WinDLL('dwmapi')
H = wt.HWND
ENUM = ctypes.WINFUNCTYPE(wt.BOOL, H, wt.LPARAM)
for _name, _args, _res in [
    ('FindWindowW', [wt.LPCWSTR, wt.LPCWSTR], H),
    ('FindWindowExW', [H, H, wt.LPCWSTR, wt.LPCWSTR], H),
    ('GetParent', [H], H),
    ('SetParent', [H, H], H),
    ('GetWindowThreadProcessId', [H, ctypes.POINTER(wt.DWORD)], wt.DWORD),
    ('GetClassNameW', [H, wt.LPWSTR, ctypes.c_int], ctypes.c_int),
    ('GetWindowRect', [H, ctypes.POINTER(wt.RECT)], wt.BOOL),
    ('IsWindow', [H], wt.BOOL),
    ('IsWindowVisible', [H], wt.BOOL),
    ('IsIconic', [H], wt.BOOL),
    ('GetWindowLongW', [H, ctypes.c_int], ctypes.c_long),
    ('SetWindowLongW', [H, ctypes.c_int, ctypes.c_long], ctypes.c_long),
    ('SetWindowPos', [H, H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint], wt.BOOL),
    ('SetLayeredWindowAttributes', [H, wt.DWORD, ctypes.c_ubyte, wt.DWORD], wt.BOOL),
    ('ShowWindow', [H, ctypes.c_int], wt.BOOL),
    ('SetForegroundWindow', [H], wt.BOOL),
    ('ScreenToClient', [H, ctypes.POINTER(wt.POINT)], wt.BOOL),
    ('SendMessageTimeoutW', [H, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_uint, ctypes.c_uint,
                             ctypes.POINTER(ctypes.c_size_t)], ctypes.c_ssize_t),
    ('GetSystemMetrics', [ctypes.c_int], ctypes.c_int),
    ('SystemParametersInfoW', [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint], wt.BOOL),
    ('EnumWindows', [ENUM, wt.LPARAM], wt.BOOL),
    ('EnumChildWindows', [H, ENUM, wt.LPARAM], wt.BOOL),
]:
    _f = getattr(u, _name); _f.argtypes = _args; _f.restype = _res
dwm.DwmGetWindowAttribute.argtypes = [H, wt.DWORD, ctypes.c_void_p, wt.DWORD]


# ---------- 작은 도구들 ----------
def _s32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= (1 << 31) else v

def classname(h):
    b = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, b, 256); return b.value

def rect(h):
    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r)); return r.left, r.top, r.right, r.bottom

def pid_of(h):
    p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p)); return p.value

def screen():
    return u.GetSystemMetrics(0), u.GetSystemMetrics(1)

def work_area():
    r = wt.RECT(); u.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0); return r.left, r.top, r.right, r.bottom

def windows(parent=None):
    """창 목록 (위에 있는 창부터)"""
    out = []
    cb = ENUM(lambda h, _: out.append(h) or True)
    if parent: u.EnumChildWindows(parent, cb, 0)
    else: u.EnumWindows(cb, 0)
    return out

def alive(h):
    return bool(h and u.IsWindow(h))

def no_focus(h):
    """눌러도 포커스를 가져가지 않는 창으로 (그래야 바탕화면 보기 상태가 안 풀림)"""
    u.SetWindowLongW(h, -20, _s32((u.GetWindowLongW(h, -20) & 0xFFFFFFFF) | 0x08000000 | 0x80))


# ---------- 바탕화면 아이콘 층 ----------
def _defview():
    prog = u.FindWindowW('Progman', None)
    d = u.FindWindowExW(prog, None, 'SHELLDLL_DefView', None) if prog else None
    if d: return d
    for h in windows():                       # 옛날 Windows 는 아이콘 층이 WorkerW 안에 있음
        if classname(h) == 'WorkerW':
            d = u.FindWindowExW(h, None, 'SHELLDLL_DefView', None)
            if d: return d
    return None

def _icon_list():
    d = _defview()
    return u.FindWindowExW(d, None, 'SysListView32', None) if d else None

def set_icons(show):
    lv = _icon_list()
    if lv: u.ShowWindow(lv, 8 if show else 0)  # 8=보이기(포커스 안 뺏음), 0=숨기기

def user_hides_icons():
    """사용자가 원래 '바탕화면 아이콘 표시'를 꺼 둔 경우엔 되살리지 않기 위해 확인"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced') as k:
            return winreg.QueryValueEx(k, 'HideIcons')[0] == 1
    except OSError:
        return False

def restore_icons():
    if not user_hides_icons(): set_icons(True)


# ---------- 자비스 창을 바탕화면 층에 붙이기 ----------
def find_app_window(pid):
    for h in windows():
        if pid_of(h) == pid and classname(h) == 'Chrome_WidgetWin_1' and u.IsWindowVisible(h):
            return h
    return None

def _wait_child(h, cls, timeout):
    end = time.time() + timeout
    while time.time() < end:
        for c in windows(h):
            if classname(c) == cls: return c
        time.sleep(0.05)
    return None

def place(hwnd):
    """화면 전체를 덮게 배치. 엔진이 그리는 제목줄은 화면 밖으로 밀어내서 웹 내용만 딱 맞게 보이게 함"""
    parent, defv = u.GetParent(hwnd), _defview()
    sw, sh = screen()
    pt = wt.POINT(0, 0); u.ScreenToClient(parent, ctypes.byref(pt))
    flags = 0x0010 | 0x0040                                    # 포커스 안 뺏기 | 보이기
    u.SetWindowPos(hwnd, defv, pt.x, pt.y, sw, sh, flags | 0x0020)
    for _ in range(3):
        content = _wait_child(hwnd, 'Chrome_RenderWidgetHostHWND', 2.0)
        if not content: return
        f, c = rect(hwnd), rect(content)
        if c[0] <= 0 and c[1] <= 0 and c[2] >= sw and c[3] >= sh: return
        left, top, right, bottom = c[0] - f[0], c[1] - f[1], f[2] - c[2], f[3] - c[3]
        u.SetWindowPos(hwnd, defv, pt.x - left, pt.y - top, sw + left + right + 2, sh + top + bottom + 2, flags)
        time.sleep(0.25)

def attach(hwnd):
    prog = u.FindWindowW('Progman', None)
    if not prog: return False
    res = ctypes.c_size_t()                                    # 바탕화면 층 준비 (라이브 배경화면 앱들이 쓰는 신호)
    u.SendMessageTimeoutW(prog, 0x052C, 0xD, 0, 2, 1000, ctypes.byref(res))
    u.SendMessageTimeoutW(prog, 0x052C, 0xD, 1, 2, 1000, ctypes.byref(res))
    defv = _defview()
    if not defv: return False
    parent = u.GetParent(defv)
    style = u.GetWindowLongW(hwnd, -16) & 0xFFFFFFFF          # 테두리·제목줄·최소화 버튼 없애고 '자식 창'으로
    style = (style & ~(0x80000000 | 0x00C00000 | 0x00040000 | 0x00080000 | 0x00030000)) | 0x40000000
    u.SetWindowLongW(hwnd, -16, _s32(style))
    ex = u.GetWindowLongW(hwnd, -20) & 0xFFFFFFFF             # 작업표시줄·Alt+Tab 에서 빼고, 클릭해도 포커스 안 가게
    ex = (ex | 0x00080000 | 0x00000080 | 0x08000000) & ~0x00040000   # LAYERED 는 Windows 11 바탕화면 층에서 보이려면 필요
    u.SetWindowLongW(hwnd, -20, _s32(ex))
    u.SetLayeredWindowAttributes(hwnd, 0, 255, 2)
    u.SetParent(hwnd, parent)
    if u.GetParent(hwnd) != parent: return False
    place(hwnd)
    return True

def keep(hwnd):
    """다른 배경화면 앱이 위로 올라오거나 아이콘이 다시 나타나면 바로잡기"""
    defv = _defview()
    if defv: u.SetWindowPos(hwnd, defv, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    lv = _icon_list()
    if lv and u.IsWindowVisible(lv): u.ShowWindow(lv, 0)


# ---------- 바탕화면이 보이는지 검사 ----------
_SKIP = {'Progman', 'WorkerW', 'Shell_TrayWnd', 'Shell_SecondaryTrayWnd', 'tooltips_class32',
         'Windows.UI.Core.CoreWindow', 'NotifyIconOverflowWindow', 'XamlExplorerHostIslandWindow'}

def scan(my_pid):
    """(바탕화면이 다른 창에 완전히 가려졌나, 오른쪽 위 모서리가 가려졌나)"""
    sw, _ = screen(); wa = work_area(); cx, cy = sw - 30, 30
    covered = corner = False
    for h in windows():
        if not u.IsWindowVisible(h) or u.IsIconic(h) or pid_of(h) == my_pid: continue
        c = classname(h)
        if c == 'Progman': break                               # 바탕화면까지 내려왔으면 끝
        if c in _SKIP: continue
        if u.GetWindowLongW(h, -20) & (0x80 | 0x20): continue  # 도구 창, 클릭이 통과하는 오버레이는 무시
        cloaked = ctypes.c_int(0); dwm.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), 4)
        if cloaked.value: continue                             # 다른 가상 데스크톱 등 안 보이는 창
        l, t, r, b = rect(h)
        if r - l < 50 or b - t < 50: continue
        if l <= cx < r and t <= cy < b: corner = True
        if l <= wa[0] + 2 and t <= wa[1] + 2 and r >= wa[2] - 2 and b >= wa[3] - 2:
            covered = corner = True; break
    return covered, corner
