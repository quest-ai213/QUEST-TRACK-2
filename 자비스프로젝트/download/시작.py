# 받은 폴더의 "자비스 시작.exe" 를 두 번 클릭하면 맨 먼저 실행되는 부분 (만들기.py 가 engine/sitecustomize.py 로 넣음)
#  · 그 exe 는 python.org 의 공식 pythonw.exe 를 이름만 바꾼 것 (서명: Python Software Foundation)
#    → 받는 사람이 Python 이나 Node.js 를 설치하지 않아도 되고, 윈도우의 앱 차단에도 안 걸림
#  · 무슨 일이 생기면 말없이 꺼지지 않고 꼭 창으로 알려 줌
import ctypes, os, runpy, sys, time, traceback

ROOT = os.path.dirname(sys.executable)
APP = os.path.join(ROOT, 'files', 'jarvis')
FIRST = '''자비스를 바탕화면에 깔까요?

· 켜져 있는 동안 카메라와 마이크를 계속 써요.
· 말소리는 Edge의 온라인 음성 인식으로 보내져요.
· 바탕화면에 깔리니까, 창을 모두 내리면 보여요. (윈도우 키 + D)
· 끌 때는 바탕화면 오른쪽 위 모서리를 마우스로 당겨요.

"예"를 누르면 바로 켜져요.'''
ALREADY = '''자비스는 이미 켜져 있어요.

창을 모두 내리고(윈도우 키 + D), 바탕화면 오른쪽 위의 벗겨진 모서리를 마우스로 당겨 보세요.'''


def box(text, kind=0x40):   # 0x40 안내 · 0x30 주의 · 0x24 예/아니요
    return ctypes.windll.user32.MessageBoxW(None, text, '자비스', kind | 0x50000)   # 다른 창보다 앞에

def running():
    h = ctypes.windll.kernel32.OpenMutexW(0x100000, False, 'Local\\QuestJarvisPeel')   # 런처가 켜져 있으면 있는 표시
    if h: ctypes.windll.kernel32.CloseHandle(h)
    return bool(h)

def main():
    try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except OSError: pass
    if running(): box(ALREADY); return
    if not os.path.isdir(os.path.join(APP, '.edge-profile')) and box(FIRST, 0x24) != 6: return   # 처음 한 번만 물어봄
    os.environ['TCL_LIBRARY'] = os.path.join(ROOT, 'engine', 'tcl', 'tcl8.6')
    os.environ['TK_LIBRARY'] = os.path.join(ROOT, 'engine', 'tcl', 'tk8.6')
    sys.path.insert(0, APP); os.chdir(APP)
    sys.argv = [os.path.join(APP, 'launcher.pyw'), '--start']
    runpy.run_path(sys.argv[0], run_name='__main__')

try: main()
except SystemExit: pass
except BaseException as e:
    try:
        with open(os.path.join(APP, 'jarvis.log'), 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + '[런처] ' + traceback.format_exc() + '\n')
    except OSError: pass
    box(f'자비스를 켜지 못했어요.\n\n압축을 모두 푼 폴더에서 켰는지 확인해 주세요.\n그래도 안 되면 이 창을 찍어서 보내 주세요.\n\n{type(e).__name__}: {e}', 0x30)
os._exit(0)   # 파이썬이 이어서 다른 일을 하지 않게 여기서 끝냄
