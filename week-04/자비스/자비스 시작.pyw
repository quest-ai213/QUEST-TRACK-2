# 자비스 시작.pyw · 바탕화면 오른쪽 위의 "살짝 벗겨진 벽지"
#  - 평소: 일반 바탕화면. 벽지 끝을 마우스 왼쪽 버튼으로 잡아 당기면
#          → 자비스가 진짜 바탕화면(아이콘 층 바로 밑)으로 깔리고, 바탕화면 아이콘은 모두 숨겨짐
#  - 자비스가 켜져 있을 때 모서리를 다시 당기면 → 원래 바탕화면과 아이콘으로 돌아옴
#  - 오른쪽 클릭 → 메뉴 (자비스 시작/끄기, 런처 끄기) · 컴퓨터를 켜면 자동으로 실행됨
import ctypes, json, math, os, secrets, subprocess, sys, threading, time, urllib.request
try: ctypes.windll.shcore.SetProcessDpiAwareness(1)   # 화면 배율 때문에 흐려지지 않게
except Exception: pass
import tkinter as tk
from tkinter import messagebox
import desktop

HERE = os.path.dirname(os.path.abspath(__file__))
BG = os.path.join(HERE, '..', 'AI-홀로그램-배경화면.png')
W = 380              # 벗겨질 수 있는 최대 크기
LAUNCH = 170         # 이만큼 넘게 당기면 실행
KEY = '#010203'      # 이 색은 투명 처리 (클릭도 뒤로 통과)
URL = 'http://127.0.0.1:7777'
TOKEN = secrets.token_hex(16)   # 서버에 '런처가 보낸 부탁'임을 알리는 열쇠 (실행할 때마다 새로 만듦)
NOWIN = 0x08000000
MY_PID = os.getpid()

_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, 'Local\\QuestJarvisPeel')   # 한 번만 실행
if ctypes.windll.kernel32.GetLastError() == 183: sys.exit()

desktop.restore_icons()   # 지난번에 비정상 종료돼서 아이콘이 숨겨진 채라면 되살리기
server = subprocess.Popen(['node', 'server.js', str(MY_PID)], cwd=HERE, creationflags=NOWIN,
                          env={**os.environ, 'JARVIS_LAUNCHER_TOKEN': TOKEN})

root = tk.Tk()
root.overrideredirect(True)
root.attributes('-topmost', True)
root.attributes('-transparentcolor', KEY)
root.geometry(f'{W}x{W}+{root.winfo_screenwidth() - W}+0')
cv = tk.Canvas(root, width=W, height=W, bg=KEY, highlightthickness=0, cursor='hand2')
cv.pack()
full = tk.PhotoImage(file=BG)
under = tk.PhotoImage()
under.tk.call(under, 'copy', full, '-from', 1672 - W, 0, 1672, W)   # 벽지 밑에 보일 홀로그램 조각
root.update_idletasks()
TOP = desktop.u.GetParent(root.winfo_id()) or root.winfo_id()
desktop.no_focus(TOP)    # 모서리를 눌러도 포커스를 안 가져감 → 다른 창이 앞으로 튀어나오지 않음

# mode: idle(일반 바탕화면) → launching → running(자비스 바탕화면) → closing → idle
st = dict(mode='idle', s=46.0, v=0.0, drag=False, hover=False, hidden=False, pid=None, hwnd=None,
          paused=None, deadline=0.0, tick=0, t0=time.time())


def call(path, done=None):
    def work():
        try:
            req = urllib.request.Request(URL + path, headers={'X-Launcher-Token': TOKEN})
            with urllib.request.urlopen(req, timeout=10) as r: res = json.loads(r.read() or b'{}')
        except Exception: res = None
        if done: root.after(0, lambda: done(res))
    threading.Thread(target=work, daemon=True).start()

def kill_edge(pid):
    if pid: subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], creationflags=NOWIN, capture_output=True)

def show_peel():
    _, corner = desktop.scan(MY_PID)
    st['hidden'] = not corner                # 상태를 반대로 두고 아래에서 확실히 바꿈
    set_hidden(corner)                       # 오른쪽 위가 비어 있으면 새로 나타남

def set_hidden(hide):
    # 창을 숨기면(withdraw) 윈도우가 다른 창을 앞으로 꺼내므로, 창은 그대로 두고 그림만 지움 (투명 = 클릭도 통과)
    if hide == st['hidden']: return
    st['hidden'] = hide
    if hide: cv.delete('all')
    else:
        st['s'], st['v'] = 0.0, 0.0          # 모서리가 살짝 벗겨지며 나타남
        root.attributes('-topmost', True)

def fail(msg):
    st.update(mode='idle', pid=None, hwnd=None)
    desktop.restore_icons(); show_peel()
    messagebox.showwarning('자비스', msg)


# ---------- 자비스 켜기: 엔진을 화면 밖에서 켠 뒤, 그 창을 바탕화면 층에 붙임 ----------
def launch():
    if st['mode'] != 'idle': return
    st.update(mode='launching', drag=False)
    sw, sh = desktop.screen()
    bottom = max(0, sh - desktop.work_area()[3])         # 작업표시줄 높이 (자막이 가리지 않게)
    def done(r):
        if not r or not r.get('ok'): fail('배경화면을 켜지 못했어요. 잠시 후 다시 당겨 주세요.'); return
        st['pid'], st['deadline'] = r['pid'], time.time() + 15
        try_attach()
    call(f'/launch?bottom={bottom}', done)

def try_attach():
    if st['mode'] != 'launching': return
    h = desktop.find_app_window(st['pid'])
    if h:
        if desktop.attach(h):
            desktop.set_icons(False)                      # 바탕화면 아이콘 모두 숨기기
            st.update(mode='running', hwnd=h, paused=None)
            show_peel()
        else:
            kill_edge(st['pid']); fail('바탕화면에 붙이지 못했어요.')
        return
    if time.time() > st['deadline']:
        kill_edge(st['pid']); fail('자비스 화면을 찾지 못했어요.'); return
    root.after(25, try_attach)

# ---------- 자비스 끄기: 화면이 스스로 닫히면 원래 바탕화면·아이콘 되살림 ----------
def close_jarvis():
    if st['mode'] != 'running': return
    st['mode'] = 'closing'
    call('/close')
    pid = st['pid']
    root.after(4000, lambda: st['mode'] == 'closing' and st['pid'] == pid and kill_edge(pid))

def edge_gone():
    desktop.restore_icons()
    st.update(mode='idle', pid=None, hwnd=None, paused=None)
    show_peel()


# ---------- 0.3초마다: 모서리 숨김/보임, 자비스가 가려졌는지(→ 쉬기), 자비스가 닫혔는지 ----------
def watch():
    try:
        covered, corner = desktop.scan(MY_PID)
        if st['mode'] in ('idle', 'running') and not st['drag']:
            set_hidden(corner)                           # 다른 창이 오른쪽 위를 덮으면 모서리 숨김
        if st['mode'] in ('running', 'closing'):
            if not desktop.alive(st['hwnd']):
                edge_gone()
            elif st['mode'] == 'running':
                if covered != st['paused']:
                    st['paused'] = covered; call(f'/pause?on={int(covered)}')
                st['tick'] += 1
                if st['tick'] % 7 == 0: desktop.keep(st['hwnd'])
    except Exception:
        pass
    root.after(300, watch)


# ---------- 벗겨진 모서리 그리기 ----------
def mix(c1, c2, f):
    f = max(0.0, min(1.0, f))
    return '#%02x%02x%02x' % tuple(int(c1[i] + (c2[i] - c1[i]) * f) for i in range(3))

def bands(p0, p1, q0, q1, colors, n=14):
    """p0→p1 쪽에서 q0→q1 쪽으로 색이 바뀌는 띠들로 사각형/삼각형 채우기"""
    for i in range(n):
        f0, f1 = i / n, (i + 1) / n
        A0 = (p0[0] + (q0[0] - p0[0]) * f0, p0[1] + (q0[1] - p0[1]) * f0)
        B0 = (p1[0] + (q1[0] - p1[0]) * f0, p1[1] + (q1[1] - p1[1]) * f0)
        A1 = (p0[0] + (q0[0] - p0[0]) * f1, p0[1] + (q0[1] - p0[1]) * f1)
        B1 = (p1[0] + (q1[0] - p1[0]) * f1, p1[1] + (q1[1] - p1[1]) * f1)
        col = colors((f0 + f1) / 2)
        cv.create_polygon(*A0, *B0, *B1, *A1, fill=col, outline=col)

def draw(s, t):
    cv.delete('all')
    a, b, corner, tip = (W - s, 0), (W, s), (W, 0), (W - s, s)
    jarvis_on = st['mode'] in ('running', 'closing')
    # 1) 벗겨진 자리로 보이는 것: 평소엔 자비스 홀로그램, 자비스가 켜져 있으면 원래 바탕화면(파란색)
    if not jarvis_on:
        cv.create_image(0, 0, image=under, anchor='nw')
        cv.create_polygon(0, 0, *a, *b, W, W, 0, W, fill=KEY, outline=KEY)
    else:
        bands(corner, corner, a, b, lambda f: mix((0x8c, 0xc4, 0xff), (0x1f, 0x52, 0xc4), f))
    # 2) 접힌 선을 따라 은은하게 빛나기
    glow = mix((0x0a, 0x60, 0x70), (0x20, 0xed, 0xff), .5 + .5 * math.sin(t * 3)) if not jarvis_on else \
           mix((0x60, 0x90, 0xd0), (0xe0, 0xf0, 0xff), .5 + .5 * math.sin(t * 3))
    cv.create_line(*a, *b, fill=glow, width=3)
    # 3) 접힌 벽지의 그림자
    cv.create_polygon(a[0] - 3, a[1] + 4, b[0] - 3, b[1] + 4, tip[0] - 5, tip[1] + 7, fill='#05080c', outline='')
    # 4) 벽지 뒷면: 평소엔 하얀 종이, 자비스일 땐 어두운 홀로그램 필름
    if not jarvis_on:
        paper = lambda f: mix((0xc4, 0xce, 0xd6), (0xf6, 0xf9, 0xfb), f / .45) if f < .45 else mix((0xf6, 0xf9, 0xfb), (0xd6, 0xde, 0xe4), (f - .45) / .55)
        edge = '#ffffff'
    else:
        paper = lambda f: mix((0x06, 0x12, 0x20), (0x12, 0x3a, 0x55), f / .45) if f < .45 else mix((0x12, 0x3a, 0x55), (0x08, 0x1a, 0x2a), (f - .45) / .55)
        edge = '#20edff'
    bands(a, b, tip, tip, paper)
    cv.create_line(*a, *tip, *b, fill=edge, width=1)

def frame():
    t = time.time() - st['t0']
    if st['mode'] in ('launching', 'closing'):
        st['s'] += (W * 2.2 - st['s']) * .14              # 벽지가 확 벗겨지면서 사라짐
        if st['s'] > W * 2: set_hidden(True)
    elif not st['drag']:
        base = 44 if st['mode'] == 'idle' else 40
        target = (base + 30 if st['hover'] else base) + math.sin(t * 2.2) * 4   # 살랑살랑 손짓
        st['v'] = (st['v'] + (target - st['s']) * .18) * .72
        st['s'] += st['v']
    if not st['hidden']: draw(max(0.0, min(st['s'], W * 2.2)), t)
    root.after(16, frame)


# ---------- 마우스 ----------
def press(e): st['drag'] = st['mode'] in ('idle', 'running')
def move(e):
    if st['drag']: st['s'] = max(30, min(W, ((W - e.x) + e.y) / 2))   # 종이 끝이 마우스를 따라오게
def release(e):
    if not st['drag']: return
    st['drag'] = False
    if st['s'] > LAUNCH:
        if st['mode'] == 'idle': launch()
        elif st['mode'] == 'running': close_jarvis()

def quit_all():
    kill_edge(st['pid'])
    desktop.restore_icons()
    try: server.terminate()
    except Exception: pass
    root.destroy()

menu = tk.Menu(root, tearoff=0)
def popup(e):
    desktop.u.SetForegroundWindow(TOP)       # 메뉴가 바깥을 누르면 잘 닫히도록
    menu.delete(0, 'end')
    if st['mode'] == 'idle': menu.add_command(label='자비스 시작', command=launch)
    elif st['mode'] == 'running': menu.add_command(label='자비스 끄기 (원래 바탕화면으로)', command=close_jarvis)
    menu.add_separator()
    menu.add_command(label='런처 끄기', command=quit_all)
    menu.tk_popup(e.x_root, e.y_root)

cv.bind('<ButtonPress-1>', press); cv.bind('<B1-Motion>', move); cv.bind('<ButtonRelease-1>', release)
cv.bind('<Enter>', lambda e: st.update(hover=True)); cv.bind('<Leave>', lambda e: st.update(hover=False))
cv.bind('<Button-3>', popup)

frame(); watch()
if '--start' in sys.argv: root.after(1500, launch)     # 시험용: 켜자마자 자비스 실행
try:
    root.mainloop()
finally:
    kill_edge(st['pid']) if st['mode'] != 'idle' else None
    desktop.restore_icons()
    try: server.terminate()
    except Exception: pass
