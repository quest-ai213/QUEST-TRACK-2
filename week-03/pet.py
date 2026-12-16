"""타자 치는 펭귄 데스크톱 펫.

- 처음 위치: 화면 오른쪽 아래, 작업 표시줄 바로 위
- 항상 다른 창 위에 떠 있음
- 마우스 왼쪽 버튼으로 끌어서 옮기기
- 오른쪽 클릭 → "종료"
- 키를 누를 때마다 앞발이 번갈아 내려간다 (2.png ↔ 3.png)
- 100번 칠 때마다 1초 동안 만세 (1.png)
- 5초 동안 안 치면 졸기 (4.png), 다시 치면 깨어남
- 펭귄 아래에 누른 횟수를 작게 보여 줌 (예: 123타). 끄면 0부터 다시 시작
- 졸 때 머리 위에 말풍선으로 zzz 가 뜬다 (z → zz → zzz 반복)

키를 "몇 번" 눌렀는지만 센다.
어떤 키를 눌렀는지는 보지도, 저장하지도, 보내지도 않는다.

실행: .venv\\Scripts\\python pet.py
"""
import sys
from pathlib import Path

from pynput import keyboard
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QWidget

# ---- 바꾸기 쉬운 숫자들 ----
PET_SIZE = 160      # 펭귄 크기 (가로 = 세로, 픽셀)
EDGE_MARGIN = 16    # 화면 가장자리에서 떨어진 거리 (픽셀)
CHEER_EVERY = 100   # 몇 번 칠 때마다 만세할지
CHEER_SECONDS = 1   # 만세를 몇 초 동안 할지
SLEEP_SECONDS = 5   # 몇 초 동안 안 치면 졸지
COUNT_HEIGHT = 22   # 펭귄 아래 횟수 글씨 칸의 높이 (픽셀)
BUBBLE_SPACE = 34   # 펭귄 위 zzz 말풍선 자리의 높이 (픽셀)
ZZZ_STEP_MS = 500   # z → zz → zzz 가 바뀌는 빠르기 (밀리초)

# .exe 로 묶으면 그림이 임시 폴더(sys._MEIPASS)에 풀린다. 그냥 실행하면 이 파일 옆 frames 폴더.
BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
FRAMES = BASE / "frames"
CHEER_FRAME = 1         # 만세
TYPING_FRAMES = (2, 3)  # 키를 누를 때마다 번갈아 보여 줄 그림
SLEEP_FRAME = 4         # 졸기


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


class SleepBubble(QWidget):
    """생각 풍선 모양 말풍선. 둥근 네모 + 펭귄 머리 쪽으로 작은 동그라미 2개."""

    def __init__(self, parent):
        super().__init__(parent)
        self.text = "zzz"
        self.resize(62, BUBBLE_SPACE + 4)

    def set_text(self, text):
        self.text = text
        self.update()  # 다시 그리기

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#333344"), 1.5))
        painter.setBrush(QColor(255, 255, 255, 235))

        # 몸통 (둥근 네모)
        painter.drawRoundedRect(8, 1, 52, 24, 12, 12)
        # 꼬리 (왼쪽 아래 = 펭귄 머리 쪽으로 작아지는 동그라미)
        painter.drawEllipse(9, 25, 7, 7)
        painter.drawEllipse(3, 32, 4, 4)

        # 글씨
        font = QFont()
        font.setPixelSize(14)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#555577"))
        painter.drawText(8, 1, 52, 24, Qt.AlignCenter, self.text)


class Pet(QWidget):
    def __init__(self):
        super().__init__()

        # 테두리 없음 + 항상 위 + 작업 표시줄에 안 보임
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        # 창 배경을 투명하게 → 펭귄만 보인다
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.press_count = 0  # 지금까지 누른 횟수 (숫자 하나만 기억한다)

        # 그림 4장을 미리 줄여 둔다 (누를 때마다 새로 읽으면 느리다)
        self.frames = {n: self.load_frame(n) for n in range(1, 5)}

        # 맨 위는 말풍선 자리, 그 아래에 펭귄
        self.picture = QLabel(self)
        self.picture.setPixmap(self.frames[1])
        self.picture.setGeometry(0, BUBBLE_SPACE, PET_SIZE, PET_SIZE)

        # zzz 말풍선 (졸 때만 보인다). 펭귄 머리 오른쪽 위에 둔다.
        self.bubble = SleepBubble(self)
        self.bubble.move(PET_SIZE - self.bubble.width() - 2, 0)
        self.bubble.hide()
        self.zzz_step = 0
        self.zzz_timer = QTimer(self)
        self.zzz_timer.timeout.connect(self.next_zzz)

        # 펭귄 아래 횟수 글씨 (반투명 흰 바탕이라 어떤 배경에서도 잘 보인다)
        self.count_label = QLabel("0타", self)
        self.count_label.setAlignment(Qt.AlignCenter)
        self.count_label.setStyleSheet(
            "QLabel {"
            " background: rgba(255, 255, 255, 210);"
            " color: #333344;"
            " border-radius: 9px;"
            " font-size: 12px; font-weight: bold;"
            " padding: 0 8px; }"
        )
        self.update_count_label()

        self.resize(PET_SIZE, BUBBLE_SPACE + PET_SIZE + COUNT_HEIGHT)

        # 만세 타이머: 만세가 끝나면 다시 타자 그림으로
        self.cheer_timer = QTimer(self)
        self.cheer_timer.setSingleShot(True)
        self.cheer_timer.timeout.connect(self.show_typing_frame)

        # 졸기 타이머: 키를 누를 때마다 처음부터 다시 잰다
        self.sleep_timer = QTimer(self)
        self.sleep_timer.setSingleShot(True)
        self.sleep_timer.timeout.connect(self.fall_asleep)
        self.sleep_timer.start(SLEEP_SECONDS * 1000)

        self.drag_offset = None
        self.move_to_corner()

    def update_count_label(self):
        """숫자를 바꾸고, 글씨 길이에 맞춰 펭귄 아래 가운데에 놓는다."""
        self.count_label.setText(f"{self.press_count:,}타")
        self.count_label.adjustSize()
        w = self.count_label.width()
        h = COUNT_HEIGHT - 4
        self.count_label.setGeometry((PET_SIZE - w) // 2, BUBBLE_SPACE + PET_SIZE + 2, w, h)

    def show_frame(self, number):
        self.picture.setPixmap(self.frames[number])

    def show_typing_frame(self):
        """누른 횟수가 짝수면 ②, 홀수면 ③ → 누를 때마다 앞발이 번갈아 바뀐다."""
        self.show_frame(TYPING_FRAMES[self.press_count % 2])

    def fall_asleep(self):
        self.cheer_timer.stop()
        self.show_frame(SLEEP_FRAME)
        # zzz 말풍선 켜기
        self.zzz_step = 0
        self.next_zzz()
        self.bubble.show()
        self.zzz_timer.start(ZZZ_STEP_MS)

    def next_zzz(self):
        """z → zz → zzz → z → ... 순서로 바꾼다."""
        self.zzz_step = self.zzz_step % 3 + 1
        self.bubble.set_text("z" * self.zzz_step)

    def wake_up(self):
        self.zzz_timer.stop()
        self.bubble.hide()

    def on_key(self):
        """키가 한 번 눌릴 때마다: 횟수 +1, 그림 바꾸기, 졸기 타이머 다시 시작."""
        self.press_count += 1
        self.update_count_label()
        self.wake_up()
        self.sleep_timer.start(SLEEP_SECONDS * 1000)

        if self.press_count % CHEER_EVERY == 0:
            # 100, 200, 300 ... 번째: 만세!
            self.show_frame(CHEER_FRAME)
            self.cheer_timer.start(CHEER_SECONDS * 1000)
        elif not self.cheer_timer.isActive():
            # 만세 중에는 1초가 끝날 때까지 만세 자세를 유지한다
            self.show_typing_frame()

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
