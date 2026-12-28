# server.py · Node.js 가 없는 컴퓨터에서 server.js 대신 일하는 작은 서버 (내 컴퓨터 안에서만: 127.0.0.1)
#  · 화면·그림 보내 주기, 배경화면 창 켜고 끄기, 정해진 음성 명령을 server.js 와 똑같이 함
#  · 정해진 말(quick)은 server.js 에 적힌 것을 그대로 읽어 씀 → 새 명령은 server.js 의 quick() 에만 적으면 됨
#    (새로운 '행동'을 만들었다면 아래 ALLOWED 와 run() 에도 적기)
#  · Claude 와 하는 자유 대화, "클로드한테 …" 는 Node.js 가 있어야 해서 여기서는 안 됨
import ctypes, json, os, queue, re, secrets, shutil, socket, socketserver, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 7777
NOWIN = 0x08000000
LOG = os.path.join(HERE, 'jarvis.log')
k32 = ctypes.windll.kernel32
BROWSERS = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
            r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
            r'C:\Program Files\Google\Chrome\Application\chrome.exe']
ALLOWED = {'none', 'shutdown', 'restart', 'cancel', 'lock', 'exit', 'open_app', 'open_url', 'voice_en', 'voice_ko',
           'suit_iron', 'suit_spider', 'suit_doom', 'suit_thanos', 'suit_hulk', 'snap'}
APPS = {'notepad': ['notepad.exe'], 'calc': ['calc.exe'], 'explorer': ['explorer.exe'], 'settings': ['explorer.exe', 'ms-settings:']}
CLAUDE_WORD = re.compile(r'(클\s*로\s*드(?!(가|는|란|랑|를|의|라는|라고)(\s|\?|$))|클라우드\s*(한테|에게)|claude)', re.I)

# 화면에 끼워 넣는 조각: "/ask" 로 물어보기 전에 quick() 을 화면에서 먼저 돌려 답을 같이 보냄
HOOK = '''<script>(()=>{let pendingPower=null;
%s
const real=window.fetch.bind(window);
window.fetch=async(u,o)=>{if(u!=='/ask')return real(u,o);
 const b=JSON.parse(o.body);b.quick=quick(String(b.text||'').slice(0,300));
 const r=await real(u,{...o,body:JSON.stringify(b)}),a=(await r.clone().json().catch(()=>({}))).action;
 if(a==='shutdown'||a==='restart')pendingPower=a;else if(a==='cancel')pendingPower=null;
 return r}})()</script>
'''


def dump(obj): return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))

def read(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as f: return f.read()

def quick_source():
    """server.js 안의 quick() 함수 글자를 그대로 꺼냄"""
    s = read('server.js'); a = s.index('function quick(text) {')
    return s[a:s.index('\n}\n', a) + 2]

def log_line(s):
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 300000:   # 너무 커지면 뒤쪽 절반만 남김
            old = read('jarvis.log')[-150000:]
            with open(LOG, 'w', encoding='utf-8') as f: f.write(old)
        with open(LOG, 'a', encoding='utf-8') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + s + '\n')
    except (OSError, ValueError): pass

def start_quiet(cmd):
    try: subprocess.Popen(cmd, creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e: log_line(f'[서버 오류] 실행 실패 {cmd[0]} {e.winerror}')

def tie_to_me(proc):
    """런처가 갑자기 꺼져도(작업 관리자 등) 배경화면 창이 혼자 남지 않게, 이 프로그램이 끝나면 윈도우가 같이 끄도록 묶음"""
    k32.CreateJobObjectW.restype = ctypes.c_void_p
    job = ctypes.c_void_p(k32.CreateJobObjectW(None, None))
    info = (ctypes.c_byte * 144)(); ctypes.c_uint32.from_buffer(info, 16).value = 0x2000   # KILL_ON_JOB_CLOSE
    k32.SetInformationJobObject(job, 9, info, 144)
    k32.AssignProcessToJobObject(job, ctypes.c_void_p(int(proc._handle)))

def run(action, target):   # 실제 명령 (허락된 것만)
    if action == 'shutdown': start_quiet(['shutdown', '/s', '/t', '10'])
    elif action == 'restart': start_quiet(['shutdown', '/r', '/t', '10'])
    elif action == 'cancel': start_quiet(['shutdown', '/a'])
    elif action == 'lock': start_quiet(['rundll32.exe', 'user32.dll,LockWorkStation'])
    elif action == 'open_app' and target in APPS: start_quiet(APPS[target])
    elif action == 'open_url' and re.match(r'https://[^\s"]+$', str(target)): start_quiet(['explorer.exe', target])


# ---------- 계기판에 보일 컴퓨터 상태 (숫자만) ----------
class _Mem(ctypes.Structure):
    _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ('total', 'free', 'a', 'b', 'c', 'd', 'e')]
_cpu = [None]

def sys_stats():
    idle, kern, user = (ctypes.c_ulonglong() for _ in range(3))
    k32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user))   # kern 에는 쉬는 시간도 들어 있음
    now, old = (idle.value, kern.value + user.value), _cpu[0]
    _cpu[0] = now
    cpu = round(100 * (1 - (now[0] - old[0]) / (now[1] - old[1]))) if old and now[1] > old[1] else None
    m = _Mem(); m.size = ctypes.sizeof(m); k32.GlobalMemoryStatusEx(ctypes.byref(m))
    k32.GetTickCount64.restype = ctypes.c_ulonglong
    try: d = shutil.disk_usage(HERE); disk = {'total': d.total, 'free': d.free}
    except OSError: disk = None
    return {'cpu': cpu, 'cores': os.cpu_count(), 'mem': {'total': m.total, 'free': m.free}, 'disk': disk, 'up': k32.GetTickCount64() // 1000}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False      # 윈도우에서는 켜 두면 이미 쓰는 번호에도 겹쳐 열림
    request_queue_size = 32

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        socketserver.TCPServer.server_bind(self)   # (컴퓨터 이름을 찾느라 기다리지 않게)
        self.server_name, self.server_port = self.server_address

    def __init__(self, launcher_token):
        self.launcher, self.token = launcher_token, secrets.token_hex(16)
        self.browser, self.closing, self.paused = None, False, False
        self.clients, self.lock = set(), threading.Lock()
        super().__init__(('127.0.0.1', PORT), Handler)

    # 런처가 쓰는 두 가지 (subprocess 로 켠 node 와 똑같이 다룰 수 있게)
    def poll(self): return None if self.thread.is_alive() else 0
    def terminate(self): self.shutdown(); self.server_close()

    # ---------- 배경화면 엔진 켜고 끄기 ----------
    def on(self): return self.browser is not None and self.browser.poll() is None

    def launch(self, bottom):
        for _ in range(50):                        # 닫히는 중이면 다 꺼질 때까지 기다림
            if not (self.on() and self.closing): break
            time.sleep(.1)
        with self.lock:
            if self.on(): return 0 if self.closing else self.browser.pid
            exe = next((p for p in BROWSERS if os.path.exists(p)), None)
            if not exe: return 0
            self.paused = self.closing = False
            try:
                self.browser = subprocess.Popen([
                    exe, f'--app=http://127.0.0.1:{PORT}/?bottom={bottom}', '--user-data-dir=' + os.path.join(HERE, '.edge-profile'),
                    '--no-first-run', '--no-default-browser-check',
                    '--window-position=-32000,-32000', '--window-size=1280,720',
                    '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required',
                    '--disable-features=CalculateNativeWinOcclusion',
                    '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding', '--disable-background-timer-throttling',
                    '--disable-extensions', '--hide-crash-restore-bubble',
                ], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as e:
                log_line(f'[서버 오류] 엔진 실행 실패 {e.winerror}'); return 0
            tie_to_me(self.browser)
            return self.browser.pid

    def close_soon(self, tell=True):               # 화면이 스스로 닫히게 하고, 3초 안에 안 닫히면 강제로
        me = self.browser
        if not self.on(): return
        self.closing = True
        if tell: self.broadcast({'exit': True})
        t = threading.Timer(3, lambda: me.poll() is None and start_quiet(['taskkill', '/PID', str(me.pid), '/T', '/F']))
        t.daemon = True; t.start()

    def broadcast(self, msg):
        for q in list(self.clients): q.put(msg)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass                # 창이 없는 프로그램이라 화면에 적지 않음

    def reply(self, code, kind, body):
        if isinstance(body, str): body = body.encode('utf-8')
        self.send_response(code)
        for k, v in (('Content-Type', kind), ('Cache-Control', 'no-store'), ('Content-Length', str(len(body)))): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def json(self, obj): self.reply(200, 'application/json', dump(obj))
    def no(self, code=403): self.reply(code, 'text/plain', 'no')

    def file(self, path, kind):
        try:
            with open(path, 'rb') as f: self.reply(200, kind, f.read())
        except FileNotFoundError: self.no(404)

    def do_GET(self): self.safe(self.get)
    def do_POST(self): self.safe(self.post)

    def safe(self, work):                          # 요청 하나에서 오류가 나도 서버는 계속 돎
        # 주소창에 이 컴퓨터(127.0.0.1)로 적힌 요청만 받음 (다른 웹사이트가 이름을 속여 부르는 것을 막음)
        if self.headers.get('Host') not in (f'127.0.0.1:{PORT}', f'localhost:{PORT}'): return self.no()
        try: work()
        except ConnectionError: pass
        except Exception as e:
            log_line('[서버 오류] ' + f'{type(e).__name__}: {e}'[:200])
            try: self.reply(500, 'text/plain', 'error')
            except OSError: pass

    def get(self):
        app, u = self.server, urlsplit(self.path)
        url, q = u.path, {k: v[0] for k, v in parse_qs(u.query).items()}
        if url == '/':
            page = read('jarvis.html').replace('__TOKEN__', app.token, 1)
            return self.reply(200, 'text/html; charset=utf-8', page.replace('<script type="module">', HOOK % quick_source() + '<script type="module">', 1))
        if url == '/bg.png': return self.file(os.path.join(HERE, '..', 'AI-홀로그램-배경화면.png'), 'image/png')
        hero = re.fullmatch(r'/heroes/([a-z-]+\.jpg)', url)
        if hero: return self.file(os.path.join(HERE, 'heroes', hero[1]), 'image/jpeg')
        if url == '/status': return self.json({'running': app.on(), 'pid': app.browser.pid if app.on() else 0, 'paused': app.paused})
        if url == '/events': return self.events()
        if url == '/sys': return self.json(sys_stats()) if self.headers.get('X-Jarvis-Token') == app.token else self.no()
        if url in ('/launch', '/pause', '/close', '/suit'):   # 런처만 부를 수 있는 것
            if not app.launcher or self.headers.get('X-Launcher-Token') != app.launcher: return self.no()
            if url == '/launch':
                b = q.get('bottom', '0'); pid = app.launch(min(400, int(b)) if b.isdecimal() else 0)
                return self.json({'ok': bool(pid), 'pid': pid})
            if url == '/pause':
                app.paused = q.get('on') == '1'; app.broadcast({'pause': app.paused}); return self.json({'paused': app.paused})
            if url == '/close': app.close_soon()
            elif q.get('m') in ('iron', 'spider', 'doom', 'thanos', 'hulk', 'snap'): app.broadcast({'suit': q['m']})
            return self.json({'ok': True})
        self.no(404)

    def events(self):                              # 화면에 '잠깐 쉬어' / '닫아' 를 바로 알려 주는 통로
        app, q = self.server, queue.Queue()
        q.put({'pause': app.paused}); app.clients.add(q)
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream'); self.send_header('Cache-Control', 'no-store'); self.end_headers()
            while True:
                try: text = 'data: ' + dump(q.get(timeout=20))
                except queue.Empty: text = ':'     # 가끔 빈 줄을 보내서 화면이 닫혔는지 확인
                self.wfile.write((text + '\n\n').encode())
        except OSError: pass
        finally: app.clients.discard(q)

    def post(self):
        app, url = self.server, urlsplit(self.path).path
        size = int(self.headers.get('Content-Length') or 0)
        if self.headers.get('X-Jarvis-Token') != app.token or size > 100000: return self.no()
        try: d = json.loads(self.rfile.read(size) or b'{}')
        except ValueError: d = {}
        if not isinstance(d, dict): d = {}
        if url == '/log': log_line('[화면] ' + str(d.get('text', ''))[:200]); return self.json({'ok': True})
        if url == '/exit': app.close_soon(False); return self.json({'ok': True})
        if url in ('/approve', '/claude-stop'): return self.json({'ok': False})
        if url == '/ask': return self.json(self.ask(d))
        self.no(404)

    def ask(self, d):
        said, karen = str(d.get('text', ''))[:300], d.get('mode') == 'spider'   # 스파이더맨 모드면 캐런이 대답
        if CLAUDE_WORD.search(said):
            r = {'say': '클로드 연결은 Node.js 와 Claude Code 를 설치한 컴퓨터에서만 돼요.', 'en': 'That link needs Claude Code on this computer, sir.', 'action': 'none'}
        elif isinstance(d.get('quick'), dict): r = d['quick']
        else: r = {'say': '그 말에는 아직 대답하지 못해요. "슈트 입어", "몇 시야", "메모장 열어"처럼 말해 보세요.', 'en': 'I am afraid that one is beyond me here, sir.', 'action': 'none'}
        if r.get('action') not in ALLOWED: r['action'] = 'none'
        say, en = str(r.get('say') or '')[:300], str(r.get('en') or '')[:300]
        if karen:
            say = say.replace('주인님', '스파이디').replace('자비스', '캐런')
            en = re.sub('jarvis', 'Karen', re.sub(r'\bsir\b', 'Spidey', en, flags=re.I), flags=re.I)
        run(r['action'], r.get('target'))
        return {**r, 'say': say, 'en': en}


class Failed:                                      # 켜지 못했을 때: 런처가 '꺼져 있음'으로 보고 잠시 뒤 다시 켬
    def poll(self): return 1
    def terminate(self): pass

def start(launcher_token):
    try: s = Server(launcher_token)
    except OSError as e:
        log_line(f'[서버 오류] {PORT}번을 열지 못했어요 {e.winerror}'); return Failed()
    s.thread = threading.Thread(target=s.serve_forever, daemon=True); s.thread.start()
    return s
