"""타자 치는 펭귄 데스크톱 펫.

- 처음 위치: 화면 오른쪽 아래, 작업 표시줄 바로 위
- 항상 다른 창 위에 떠 있음
- 마우스 왼쪽 버튼으로 끌어서 옮기기
- 오른쪽 클릭 → "종료"
- 키를 누를 때마다 앞발이 번갈아 내려간다 (2.png ↔ 3.png)

키를 "몇 번" 눌렀는지만 센다.
어떤 키를 눌렀는지는 보지도, 저장하지도, 보내지도 않는다.

실행: .venv\\Scripts\\python pet.py
"""
import sys
from pathlib import Path

from pynput import keyboard
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QWidget

# ---- 바꾸기 쉬운 숫자들 ----
PET_SIZE = 160      # 펭귄 크기 (가로 = 세로, 픽셀)
EDGE_MARGIN = 16    # 화면 가장자리에서 떨어진 거리 (픽셀)

FRAMES = Path(__file__).parent / "frames"
TYPING_FRAMES = (2, 3)  # 키를 누를 때마다 번갈아 보여 줄 그림


class KeyCounter(QObject):
    """키보드를 듣다가, 키가 눌릴 때마다 '눌렸다' 신호만 보낸다.

    pynput 은 따로 떨어진 줄(스레드)에서 돌아가서 창을 직접 건드리면 안 된다.
    그래서 신호(Signal)로 창에게 알려 준다.
    """

    pressed = Signal()

    def __init__(self):
        super().__init__()
        self.listener = keyboard.Listener(on_press=self.on_press)
        self.listener.daemon = True  # 프로그램이 꺼지면 같이 꺼진다

    def start(self):
        self.listener.start()

    def on_press(self, _key):
        # _key(어떤 키인지)는 쓰지 않고 버린다. 눌렸다는 사실만 알린다.
        self.pressed.emit()


class Pet(QWidget):
    def __init__(self):
        super().__init__()

        # 테두리 없음 + 항상 위 + 작업 표시줄에 안 보임
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        # 창 배경을 투명하게 → 펭귄만 보인다
        self.setAttribute(Qt.WA_TranslucentBackground)

        # 그림 4장을 미리 줄여 둔다 (누를 때마다 새로 읽으면 느리다)
        self.frames = {n: self.load_frame(n) for n in range(1, 5)}

        self.picture = QLabel(self)
        self.picture.setPixmap(self.frames[1])
        self.picture.resize(PET_SIZE, PET_SIZE)
        self.resize(PET_SIZE, PET_SIZE)

        self.press_count = 0  # 지금까지 누른 횟수 (숫자 하나만 기억한다)

        self.drag_offset = None
        self.move_to_corner()

    def on_key(self):
        """키가 한 번 눌릴 때마다: 횟수 +1, 앞발 바꾸기."""
        self.press_count += 1
        frame = TYPING_FRAMES[self.press_count % 2]
        self.picture.setPixmap(self.frames[frame])

    def load_frame(self, number):
        """frames/번호.png 를 펫 크기로 부드럽게 줄여서 돌려준다."""
        pixmap = QPixmap(str(FRAMES / f"{number}.png"))
        return pixmap.scaled(
            PET_SIZE, PET_SIZE, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )

    def move_to_corner(self):
        """오른쪽 아래, 작업 표시줄 바로 위로 옮긴다."""
        area = QApplication.primaryScreen().availableGeometry()  # 작업 표시줄을 뺀 영역
        x = area.right() - self.width() - EDGE_MARGIN
        y = area.bottom() - self.height() - EDGE_MARGIN
        self.move(x, y)

    # ---- 끌어서 옮기기 ----
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_offset = None

    # ---- 오른쪽 클릭 메뉴 ----
    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("종료", QApplication.quit)
        menu.exec(event.globalPos())


def main():
    app = QApplication(sys.argv)
    pet = Pet()
    pet.show()

    counter = KeyCounter()
    counter.pressed.connect(pet.on_key)
    counter.start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
