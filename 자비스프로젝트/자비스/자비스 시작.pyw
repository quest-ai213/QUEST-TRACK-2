# 자비스 시작.pyw · 바탕화면 오른쪽 위의 "살짝 벗겨진 벽지"
#  - 평소: 일반 바탕화면. 벽지 끝을 마우스 왼쪽 버튼으로 잡아 당기면
#          → 자비스가 진짜 바탕화면(아이콘 층 바로 밑)으로 깔리고, 바탕화면 아이콘은 모두 숨겨짐
#  - 자비스가 켜져 있을 때 모서리를 다시 당기면 → 원래 바탕화면과 아이콘으로 돌아옴
#  - 당기다 놓으면 벽지가 멈추지 않고 화면 끝까지 부드럽게 넘어가면서 바뀜
#  - 오른쪽 클릭 → 메뉴 (자비스 시작/끄기, 아이언맨·스파이더맨·닥터 둠·타노스·헐크 모드, 런처 끄기) · 컴퓨터를 켜면 자동으로 실행됨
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
def start_server():
    try:
        return subprocess.Popen(['node', 'server.js', str(MY_PID)], cwd=HERE, creationflags=NOWIN,
                                env={**os.environ, 'JARVIS_LAUNCHER_TOKEN': TOKEN})
    except FileNotFoundError:   # Node.js 가 없는 컴퓨터: 파이썬 서버가 대신함 (Claude 대화만 빠짐. 예전엔 여기서 말없이 꺼졌음)
        import server as light
        return light.start(TOKEN)
server = start_server()
srv = dict(n=0, last=0.0, next=0.0)   # 서버를 다시 켠 횟수·시각 (서버가 꺼졌을 때)

root = tk.Tk()
root.overrideredirect(True)
root.attributes('-topmost', True)
root.attributes('-transparentcolor', KEY)
root.geometry(f'{W}x{W}+{root.winfo_screenwidth() - W}+0')
cv = tk.Canvas(root, width=W, height=W, bg=KEY, highlightthickness=0, cursor='hand2')
cv.pack()
SW, SH = desktop.screen()
full = tk.PhotoImage(file=BG)
# 화면 전체 크기 홀로그램 (자비스 화면과 똑같은 크기·위치로 맞춤) → 벽지가 끝까지 넘어갈 때 밑에 보임
_S = max(SW / 1672, SH / 941) * 1.04
_z, _d = min(((z, d) for d in range(1, 13) for z in range(1, 25)), key=lambda p: abs(p[0] / p[1] - _S))
# 한 번에 늘렸다 줄이면 뭉개지므로: 띠(strip)마다 먼저 _z 배로 늘린 뒤 _d 로 줄임 (메모리도 아낌)
_big = tk.PhotoImage(width=1672 * _z // _d, height=941 * _z // _d)
_strip = _d * 8
for _y in range(0, 941, _strip):
    _h = min(_strip, 941 - _y)
    _zm = tk.PhotoImage(); _zm.tk.call(_zm, 'copy', full, '-from', 0, _y, 1672, _y + _h, '-zoom', _z, _z)
    _sm = tk.PhotoImage(); _sm.tk.call(_sm, 'copy', _zm, '-subsample', _d, _d)
    _big.tk.call(_big, 'copy', _sm, '-to', 0, _y * _z // _d)
    del _zm, _sm
holo = tk.PhotoImage(width=SW, height=SH)
_ox, _oy = max(0, (_big.width() - SW) // 2), max(0, (_big.height() - SH) // 2)
holo.tk.call(holo, 'copy', _big, '-from', _ox, _oy, _ox + SW, _oy + SH)
del _big
under = tk.PhotoImage()
under.tk.call(under, 'copy', holo, '-from', SW - W, 0, SW, W)   # 평소 모서리 밑에 보일 홀로그램 조각
CW = W               # 지금 캔버스 너비 (넘어가는 동안엔 화면 전체)
END = SW + SH + 40   # 이만큼 벗기면 화면 전체가 넘어감
root.update_idletasks()
TOP = desktop.u.GetParent(root.winfo_id()) or root.winfo_id()
desktop.no_focus(TOP)    # 모서리를 눌러도 포커스를 안 가져감 → 다른 창이 앞으로 튀어나오지 않음

# mode: idle(일반 바탕화면) → launching → running(자비스 바탕화면) → closing → idle
st = dict(mode='idle', s=46.0, v=0.0, drag=False, hover=False, hidden=False, pid=None, hwnd=None,
          paused=None, deadline=0.0, tick=0, t0=time.time(),
          trans=None, ts0=0.0, tt0=0.0, tdone=False, tready=0.0, fade=1.0)   # trans: 'open' | 'close' (벽지가 화면 끝까지 넘어가는 중)


def call(path, done=None):
    def work():
        try:
            req = urllib.request.Request(URL + path, headers={'X-Launcher-Token': TOKEN})
            with urllib.request.urlopen(req, timeout=10) as r: res = json.loads(r.read() or b'{}')
        except Exception: res = None
        if done: root.after(0, lambda: done(res))
    threading.Thread(target=work, daemon=True).start()

def note(s):   # jarvis.log 에 한 줄 기록 (서버 기록과 같은 파일)
    try:
        with open(os.path.join(HERE, 'jarvis.log'), 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + s + '\n')
    except Exception: pass

def keep_server():
    """서버(node)가 어떤 이유로든 꺼져 있으면 다시 켬 → 예전엔 런처를 껐다 켜야 했음.
    다시 켜도 바로 꺼지면 2초, 4초, 8초 … 최대 1분 간격으로만 다시 시도함."""
    global server
    now = time.time()
    if server.poll() is None or now < srv['next']: return
    srv['n'] = srv['n'] + 1 if now - srv['last'] < 300 else 1
    srv['last'], srv['next'] = now, now + min(60, 2 ** srv['n'])
    try:
        server = start_server(); note(f'[런처] 서버가 꺼져 있어서 다시 켰어요 ({srv["n"]}번째)')
    except Exception as e: note(f'[런처] 서버를 다시 켜지 못했어요: {e}')

def kill_edge(pid):
    if pid: subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], creationflags=NOWIN, capture_output=True)

def show_peel():
    if st['trans']: return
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
    end_trans()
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
        st['pid'], st['deadline'] = r['pid'], time.time() + 30   # 느린 컴퓨터는 처음 켤 때 오래 걸림
        try_attach()
    call(f'/launch?bottom={bottom}', done)

def try_attach():
    if st['mode'] != 'launching': return
    h = desktop.find_app_window(st['pid'])
    if h:
        if desktop.attach(h):
            desktop.set_icons(False)                      # 바탕화면 아이콘 모두 숨기기
            st.update(mode='running', hwnd=h, paused=None, tready=time.time() + 1.2)   # 화면이 그려질 시간을 조금 줌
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
        keep_server()
        covered, corner = desktop.scan(MY_PID)
        if st['mode'] in ('idle', 'running') and not st['drag'] and not st['trans']:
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
    X, Y = CW, (SH if st['trans'] else W)
    a, b, corner, tip = (X - s, 0), (X, s), (X, 0), (X - s, s)
    jarvis_on = st['mode'] in ('running', 'closing') if not st['trans'] else st['trans'] == 'close'
    # 1) 벗겨진 자리로 보이는 것: 평소엔 자비스 홀로그램, 자비스가 켜져 있으면 원래 바탕화면
    if st['trans'] == 'open':        # 벗겨진 곳 = 홀로그램, 나머지 = 투명(지금 바탕화면 그대로)
        cv.create_image(0, 0, image=holo, anchor='nw')
        cv.create_polygon(0, 0, *a, *b, X, Y, 0, Y, fill=KEY, outline=KEY)
    elif st['trans'] == 'close':     # 벗겨진 곳 = 투명(원래 바탕화면이 드러남), 나머지 = 홀로그램
        cv.create_image(0, 0, image=holo, anchor='nw')
        cv.create_polygon(*corner, *a, *b, fill=KEY, outline=KEY)
    elif not jarvis_on:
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


# ---------- 놓으면 벽지가 멈추지 않고 화면 끝까지 부드럽게 넘어감 ----------
DUR = 1.15   # 끝까지 넘어가는 데 걸리는 시간(초)

def begin_trans(kind):
    global CW
    if st['trans']: return
    st.update(trans=kind, ts0=max(30.0, st['s']), tt0=time.time(), tdone=False, drag=False, hidden=False, fade=1.0)
    CW = SW
    root.geometry(f'{SW}x{SH}+0+0'); cv.config(width=SW, height=SH)
    root.attributes('-topmost', True)
    draw(st['ts0'], 0)
    if kind == 'open': launch()
    else: root.after(80, close_jarvis)                   # 홀로그램 그림이 먼저 덮은 뒤에 진짜 자비스를 닫음

def end_trans():
    global CW
    if not st['trans']: return
    st.update(trans=None, fade=1.0, s=0.0, v=0.0)
    root.attributes('-alpha', 1.0)
    CW = W
    cv.config(width=W, height=W); root.geometry(f'{W}x{W}+{SW - W}+0')
    st['hidden'] = False
    show_peel()

def trans_step():
    k = min(1.0, (time.time() - st['tt0']) / DUR)
    e = 1 - (1 - k) ** 3 if st['ts0'] > 120 else (k * k * (3 - 2 * k))   # 이미 당긴 힘을 이어받아 부드럽게 감속
    st['s'] = st['ts0'] + (END - st['ts0']) * e
    if k >= 1: st['tdone'] = True
    if st['trans'] == 'open':
        if st['tdone'] and st['mode'] == 'running' and time.time() > st['tready']:
            st['fade'] -= .08                              # 진짜 자비스가 다 그려졌으면 그림을 서서히 걷어냄
            root.attributes('-alpha', max(0.0, st['fade']))
            if st['fade'] <= 0: end_trans(); return
    elif st['tdone']:
        end_trans(); return                               # 다 넘어가면 원래 바탕화면만 남음
    draw(st['s'], time.time() - st['t0'])

def frame():
    t = time.time() - st['t0']
    if st['trans']:
        trans_step(); root.after(16, frame); return
    if st['mode'] in ('launching', 'closing'):
        pass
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
        if st['mode'] == 'idle': begin_trans('open')
        elif st['mode'] == 'running': begin_trans('close')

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
    if st['mode'] == 'idle': menu.add_command(label='자비스 시작', command=lambda: begin_trans('open'))
    elif st['mode'] == 'running':
        menu.add_command(label='아이언맨 모드', command=lambda: call('/suit?m=iron'))
        menu.add_command(label='스파이더맨 모드', command=lambda: call('/suit?m=spider'))
        menu.add_command(label='닥터 둠 모드', command=lambda: call('/suit?m=doom'))
        menu.add_command(label='타노스 모드', command=lambda: call('/suit?m=thanos'))
        menu.add_command(label='헐크 모드', command=lambda: call('/suit?m=hulk'))
        menu.add_command(label='핑거 스냅 (타노스)', command=lambda: call('/suit?m=snap'))
        menu.add_separator()
        menu.add_command(label='자비스 끄기 (원래 바탕화면으로)', command=lambda: begin_trans('close'))
    menu.add_separator()
    menu.add_command(label='런처 끄기', command=quit_all)
    menu.tk_popup(e.x_root, e.y_root)

cv.bind('<ButtonPress-1>', press); cv.bind('<B1-Motion>', move); cv.bind('<ButtonRelease-1>', release)
cv.bind('<Enter>', lambda e: st.update(hover=True)); cv.bind('<Leave>', lambda e: st.update(hover=False))
cv.bind('<Button-3>', popup)

frame(); watch()
if '--start' in sys.argv: root.after(1500, lambda: begin_trans('open'))     # 시험용: 켜자마자 자비스 실행
try:
    root.mainloop()
finally:
    kill_edge(st['pid']) if st['mode'] != 'idle' else None
    desktop.restore_icons()
    try: server.terminate()
    except Exception: pass
