# 다운로드용 jarvis-desktop.zip 을 만듭니다. 자비스를 고친 뒤 이 파일을 한 번 실행하고 GitHub 에 올리면 새 버전이 받아져요.
#  · 아래에 적힌 파일만 넣음 (카메라 프로필·기록 파일 같은 개인 파일은 안 들어감)
import os, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOP = '자비스-바탕화면/'   # 한 겹 감싸서, 클로드 연결이 볼 수 있는 곳이 이 폴더 안으로 묶이게 함
APP = ['자비스 시작.pyw', 'desktop.py', 'server.js', 'claude-bridge.js', 'claude-gate.js', 'jarvis.html']
files = [(os.path.join(HERE, '먼저 읽어 주세요.txt'), '먼저 읽어 주세요.txt'),
         (os.path.join(ROOT, 'AI-홀로그램-배경화면.png'), '자비스프로젝트/AI-홀로그램-배경화면.png')]
files += [(os.path.join(ROOT, '자비스', f), '자비스프로젝트/자비스/' + f) for f in APP]
heroes = os.path.join(ROOT, '자비스', 'heroes')
files += [(os.path.join(heroes, f), '자비스프로젝트/자비스/heroes/' + f) for f in sorted(os.listdir(heroes)) if f.endswith(('.jpg', '.md'))]
out = os.path.join(HERE, 'jarvis-desktop.zip')
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for src, name in files:
        if name.endswith('.txt'):
            text = open(src, encoding='utf-8').read()
            z.writestr(TOP + name, text.replace('\n', '\r\n').encode('utf-8-sig'), zipfile.ZIP_DEFLATED)   # 메모장에서 잘 보이게
        else: z.write(src, TOP + name)
print(f'jarvis-desktop.zip 을 만들었어요 ({len(files)}개 파일, {os.path.getsize(out) / 1048576:.1f} MB)')
