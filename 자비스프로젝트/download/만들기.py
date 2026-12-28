# 다운로드용 jarvis-desktop.zip 을 만듭니다. 자비스를 고친 뒤 이 파일을 한 번 실행하고 GitHub 에 올리면 새 버전이 받아져요.
#  · 받는 사람은 아무것도 설치하지 않아도 돼요. python.org 의 공식 파일을 같이 넣어서 "자비스 시작" 만 누르면 켜져요.
#  · 그 공식 파일(engine)은 지금 있는 zip 에서 그대로 옮겨 담아요. 없으면 python.org 에서 받고, 확인값이 다르면 멈춰요.
#  · 아래에 적힌 파일만 넣음 (카메라 프로필·기록 파일 같은 개인 파일은 안 들어감)
import hashlib, io, os, re, urllib.request, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
JARVIS = os.path.join(ROOT, '자비스')
OUT = os.path.join(HERE, 'jarvis-desktop.zip')
TOP = '자비스-바탕화면/'   # 한 겹 감싸서, 클로드 연결이 볼 수 있는 곳이 이 폴더 안으로 묶이게 함

# ---------- 설치 없이 켜지게 해 주는 공식 파이썬 ----------
VER = '3.13.17'
SHA = {   # https://www.python.org/ftp/python/index-windows.json 에 적힌 확인값(SHA-256)
    f'python-{VER}-embeddable-amd64.zip': '0ba1ee4bfcbdc3a559d27e2e9ce76d04a7839947a23f46375872c755c0d463b8',
    f'python-{VER}-amd64.zip': 'b26ca4b4ee51e157836049934d2b8eabd55939be296f3130254251b6df96ec2f',
}
ROOT_FILES = {'pythonw.exe': '자비스 시작.exe', 'python313.dll': 'python313.dll', 'vcruntime140.dll': 'vcruntime140.dll'}
BASE = ['python313.zip', '_ctypes.pyd', 'libffi-8.dll', '_socket.pyd', 'select.pyd', '_queue.pyd', 'unicodedata.pyd']
TK = ['_tkinter.pyd', 'tcl86t.dll', 'tk86t.dll', 'zlib1.dll']   # 벗겨지는 모서리를 그리는 부분

def fetch(name):
    print('python.org 에서 받는 중:', name)
    data = urllib.request.urlopen(f'https://www.python.org/ftp/python/{VER}/{name}', timeout=60).read()
    if hashlib.sha256(data).hexdigest() != SHA[name]: raise SystemExit('받은 파일의 확인값이 달라서 멈췄어요: ' + name)
    return zipfile.ZipFile(io.BytesIO(data))

def engine():
    """{zip 안의 이름: 내용}  (파이썬 버전을 바꾸려면 위의 VER·SHA 를 고치고, zip 을 다른 곳으로 옮긴 뒤 실행)"""
    if os.path.exists(OUT):
        with zipfile.ZipFile(OUT) as z:
            old = {n: z.read(n) for n in z.namelist() if n.startswith(TOP + 'engine/') or n[len(TOP):] in ROOT_FILES.values()}
        if TOP + 'engine/python313.zip' in old: return old
    small, full = (fetch(n) for n in SHA)
    got = {TOP + new: small.read(name) for name, new in ROOT_FILES.items()}
    got |= {TOP + 'engine/' + n: small.read(n) for n in BASE}
    got |= {TOP + 'engine/' + n: full.read('DLLs/' + n) for n in TK}
    got[TOP + 'engine/LICENSE-python.txt'] = small.read('LICENSE.txt')
    got[TOP + 'engine/LICENSE-tcl-tk.txt'] = full.read('tcl/tk8.6/license.terms')
    for n in full.namelist():
        m = re.match(r'(?:Lib/(?=tkinter/)|(?=tcl/(?:tcl8\.6|tcl8|tk8\.6)/))(.+[^/])$', n)
        if m and not re.search(r'/(tzdata|msgs|demos|images|__pycache__|test)/', n): got[TOP + 'engine/' + m[1]] = full.read(n)
    return got

# ---------- 자비스 ----------
files = engine()
files[TOP + 'python313._pth'] = b'engine/python313.zip\nengine\nimport site\n'
files[TOP + 'engine/sitecustomize.py'] = open(os.path.join(HERE, '시작.py'), 'rb').read()
note = open(os.path.join(HERE, '먼저 읽어 주세요.txt'), encoding='utf-8').read()
files[TOP + '먼저 읽어 주세요.txt'] = note.replace('\n', '\r\n').encode('utf-8-sig')   # 메모장에서 잘 보이게
add = {'AI-홀로그램-배경화면.png': os.path.join(ROOT, 'AI-홀로그램-배경화면.png'),
       'jarvis/launcher.pyw': os.path.join(JARVIS, '자비스 시작.pyw')}   # "자비스 시작" 이 둘이면 헷갈리니까 이름을 바꿔 넣음
add |= {'jarvis/' + f: os.path.join(JARVIS, f) for f in ('desktop.py', 'server.py', 'server.js', 'claude-bridge.js', 'claude-gate.js', 'jarvis.html')}
add |= {'jarvis/heroes/' + f: os.path.join(JARVIS, 'heroes', f) for f in sorted(os.listdir(os.path.join(JARVIS, 'heroes'))) if f.endswith(('.jpg', '.md'))}
for name, src in add.items(): files[TOP + 'files/' + name] = open(src, 'rb').read()

# ---------- 짧은 주소 …/QUEST-TRACK-2/jarvis/ ----------
# 다운로드 페이지를 한 벌 더 만들어 둠. <base> 덕분에 받는 파일·그림·링크는 download 폴더 것을 그대로 씀
page = open(os.path.join(HERE, 'index.html'), encoding='utf-8').read()
mark = '<meta charset="utf-8">\n'
assert mark in page
short = os.path.join(os.path.dirname(ROOT), 'jarvis')
os.makedirs(short, exist_ok=True)
with open(os.path.join(short, 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
    f.write(page.replace(mark, mark + '<!-- 만들기.py 가 만든 복사본이에요. 고칠 때는 자비스프로젝트/download/index.html 을 고쳐요 -->\n'
                                      '<base href="../자비스프로젝트/download/">\n', 1))

with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for name in sorted(files): z.writestr(name, files[name])
print(f'jarvis-desktop.zip 을 만들었어요 ({len(files)}개 파일, {os.path.getsize(OUT) / 1048576:.1f} MB)')
