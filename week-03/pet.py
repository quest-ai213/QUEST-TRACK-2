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
- 펭귄을 클릭하면 깜짝 놀란다: 두 팔 번쩍 + 폴짝 뛰기 + "!" 말풍선 (자고 있었으면 깬다)
- 오른쪽 클릭 → "선글라스 쓰기": 선글라스를 쓰고 몸을 좌우로 까딱까딱 꺼드럭댄다 ("훗")

키를 "몇 번" 눌렀는지만 센다.
어떤 키를 눌렀는지는 보지도, 저장하지도, 보내지도 않는다.

실행: .venv\\Scripts\\python pet.py
"""
import sys
from pathlib import Path

from pynput import keyboard
from PySide6.QtCore import (
    QEasingCurve, QObject, QPoint, QPropertyAnimation, QRectF, QSequentialAnimationGroup,
    Qt, QTimer, Signal,
)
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
SURPRISE_MS = 1000  # 클릭했을 때 놀란 얼굴을 보여 줄 시간 (밀리초)
JUMP_HEIGHT = 14    # 놀라서 폴짝 뛰는 높이 (픽셀)
SWAG_ANGLES = (-7, 0, 7, 0)  # 꺼드럭댈 때 몸을 기울이는 각도 순서 (도)
SWAG_STEP_MS = 260  # 꺼드럭 한 번 움직이는 빠르기 (밀리초)
BRAG_MS = 1500      # 선글라스 쓸 때 "훗" 말풍선을 보여 줄 시간 (밀리초)

# .exe 로 묶으면 그림이 임시 폴더(sys._MEIPASS)에 풀린다. 그냥 실행하면 이 파일 옆 frames 폴더.
BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
FRAMES = BASE / "frames"
CHEER_FRAME = 1         # 만세
TYPING_FRAMES = (2, 3)  # 키를 누를 때마다 번갈아 보여 줄 그림
SLEEP_FRAME = 4         # 졸기
SURPRISE_FRAME = 1      # 깜짝 놀람 (두 팔 번쩍)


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


def draw_sunglasses(pixmap):
    """원본 그림(640x640) 위 두 눈 자리에 까만 선글라스를 그린다.

    네 그림 모두 눈 위치가 같다: 왼쪽 눈 (247, 244), 오른쪽 눈 (405, 243) 쯤.
    """
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(pixmap.width() / 640, pixmap.height() / 640)
    outline = QColor("#1a1a22")

    # 안경다리 (양옆) 와 코걸이 (가운데)
    painter.setPen(QPen(outline, 10, Qt.SolidLine, Qt.RoundCap))
    painter.drawLine(212, 236, 176, 228)
    painter.drawLine(440, 235, 476, 227)
    painter.drawLine(282, 238, 370, 238)

    # 렌즈 두 개 (까만 둥근 네모)
    painter.setPen(QPen(outline, 7))
    painter.setBrush(QColor("#25252f"))
    painter.drawRoundedRect(QRectF(206, 218, 82, 56), 20, 20)
    painter.drawRoundedRect(QRectF(364, 217, 82, 56), 20, 20)

    # 반짝이는 빛 (렌즈 왼쪽 위에 흰 줄)
    painter.setPen(QPen(QColor(255, 255, 255, 200), 8, Qt.SolidLine, Qt.RoundCap))
    painter.drawLine(224, 244, 240, 230)
    painter.drawLine(382, 243, 398, 229)
    painter.setPen(QPen(QColor(255, 255, 255, 140), 6, Qt.SolidLine, Qt.RoundCap))
    painter.drawLine(236, 252, 248, 241)
    painter.drawLine(394, 251, 406, 240)
    painter.end()


class Bubble(QWidget):
    """생각 풍선 모양 말풍선. 둥근 네모 + 펭귄 머리 쪽으로 작은 동그라미 2개."""

    def __init__(self, parent):
        super().__init__(parent)
        self.text = "zzz"
        self.color = QColor("#555577")
        self.resize(62, BUBBLE_SPACE + 4)

    def set_text(self, text, color="#555577"):
        self.text = text
        self.color = QColor(color)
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
        painter.setPen(self.color)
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
        self.cool_frames = {n: self.load_frame(n, sunglasses=True) for n in range(1, 5)}
        self.cool = False        # 선글라스를 썼는지
        self.asleep = False      # 자고 있는지
        self.current_frame = 1   # 지금 보여 주는 그림 번호
        self.tilt = 0            # 지금 기울어진 각도 (꺼드럭)

        # 맨 위는 말풍선 자리, 그 아래에 펭귄
        self.picture = QLabel(self)
        self.picture.setPixmap(self.frames[1])
        self.picture.setGeometry(0, BUBBLE_SPACE, PET_SIZE, PET_SIZE)

        # 말풍선 (졸 때 zzz, 놀랄 때 !). 펭귄 머리 오른쪽 위에 둔다.
        self.bubble = Bubble(self)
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

        # 깜짝 놀람: 정해진 시간이 지나면 원래대로
        self.surprised = False
        self.surprise_timer = QTimer(self)
        self.surprise_timer.setSingleShot(True)
        self.surprise_timer.timeout.connect(self.end_surprise)

        # 폴짝 뛰기: 창 안에서 펭귄 그림만 위로 살짝 올라갔다가 통통 튀며 내려온다
        ground = QPoint(0, BUBBLE_SPACE)
        air = QPoint(0, BUBBLE_SPACE - JUMP_HEIGHT)
        up = QPropertyAnimation(self.picture, b"pos", self)
        up.setStartValue(ground)
        up.setEndValue(air)
        up.setDuration(110)
        up.setEasingCurve(QEasingCurve.OutQuad)
        down = QPropertyAnimation(self.picture, b"pos", self)
        down.setStartValue(air)
        down.setEndValue(ground)
        down.setDuration(420)
        down.setEasingCurve(QEasingCurve.OutBounce)
        self.jump = QSequentialAnimationGroup(self)
        self.jump.addAnimation(up)
        self.jump.addAnimation(down)

        # 꺼드럭 타이머: 몸을 왼쪽 → 가운데 → 오른쪽 → 가운데 로 기울인다
        self.swag_step = 0
        self.swag_timer = QTimer(self)
        self.swag_timer.timeout.connect(self.next_swag)

        # "훗" 말풍선을 잠깐만 보여 주는 타이머
        self.brag_timer = QTimer(self)
        self.brag_timer.setSingleShot(True)
        self.brag_timer.timeout.connect(self.end_brag)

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
        self.current_frame = number
        self.render_picture()

    def render_picture(self):
        """지금 그림 번호 + 선글라스 여부 + 기울기를 합쳐서 화면에 보여 준다."""
        base = (self.cool_frames if self.cool else self.frames)[self.current_frame]
        if self.tilt == 0:
            self.picture.setPixmap(base)
            return
        # 엉덩이(아래 가운데)를 축으로 몸을 기울인 그림을 새로 만든다
        tilted = QPixmap(base.size())
        tilted.fill(Qt.transparent)
        painter = QPainter(tilted)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        pivot_x, pivot_y = base.width() / 2, base.height() * 0.93
        painter.translate(pivot_x, pivot_y)
        painter.rotate(self.tilt)
        painter.translate(-pivot_x, -pivot_y)
        painter.drawPixmap(0, 0, base)
        painter.end()
        self.picture.setPixmap(tilted)

    # ---- 선글라스 + 꺼드럭 ----
    def toggle_cool(self):
        self.cool = not self.cool
        if self.cool:
            if not self.asleep:
                self.start_swag()
                self.surprise_timer.stop()
                self.surprised = False
                self.zzz_timer.stop()
                self.bubble.set_text("훗", "#333344")
                self.bubble.show()
                self.brag_timer.start(BRAG_MS)
        else:
            self.stop_swag()
            self.end_brag()
        self.render_picture()

    def end_brag(self):
        if self.bubble.text == "훗":
            self.bubble.hide()

    def start_swag(self):
        if self.cool and not self.swag_timer.isActive():
            self.swag_step = -1
            self.next_swag()  # 기다리지 않고 바로 첫 번째로 기울인다
            self.swag_timer.start(SWAG_STEP_MS)

    def stop_swag(self):
        self.swag_timer.stop()
        self.tilt = 0

    def next_swag(self):
        self.swag_step = (self.swag_step + 1) % len(SWAG_ANGLES)
        self.tilt = SWAG_ANGLES[self.swag_step]
        self.render_picture()

    def show_typing_frame(self):
        """누른 횟수가 짝수면 ②, 홀수면 ③ → 누를 때마다 앞발이 번갈아 바뀐다."""
        self.show_frame(TYPING_FRAMES[self.press_count % 2])

    def fall_asleep(self):
        self.cheer_timer.stop()
        self.brag_timer.stop()
        self.asleep = True
        self.stop_swag()             # 잘 때는 꺼드럭 멈춤 (선글라스는 그대로)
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
        self.brag_timer.stop()
        self.bubble.hide()
        self.asleep = False
        self.start_swag()            # 선글라스를 썼으면 다시 꺼드럭

    def surprise(self):
        """클릭당했다! 두 팔 번쩍 + 폴짝 + "!" 말풍선."""
        self.wake_up()               # 자고 있었으면 깬다
        self.cheer_timer.stop()
        self.surprised = True
        self.show_frame(SURPRISE_FRAME)
        self.bubble.set_text("!", "#e0505a")
        self.bubble.show()
        self.jump.stop()
        self.jump.start()
        self.surprise_timer.start(SURPRISE_MS)
        self.sleep_timer.start(SLEEP_SECONDS * 1000)  # 놀란 뒤 5초 지나면 다시 졸기

    def end_surprise(self):
        if not self.surprised:
            return
        self.surprised = False
        self.bubble.hide()
        self.show_typing_frame()

    def on_key(self):
        """키가 한 번 눌릴 때마다: 횟수 +1, 그림 바꾸기, 졸기 타이머 다시 시작."""
        self.press_count += 1
        self.update_count_label()
        self.wake_up()
        if self.surprised:           # 놀란 중에 타자를 치면 바로 원래대로
            self.surprise_timer.stop()
            self.surprised = False
        self.sleep_timer.start(SLEEP_SECONDS * 1000)

        if self.press_count % CHEER_EVERY == 0:
            # 100, 200, 300 ... 번째: 만세!
            self.show_frame(CHEER_FRAME)
            self.cheer_timer.start(CHEER_SECONDS * 1000)
        elif not self.cheer_timer.isActive():
            # 만세 중에는 1초가 끝날 때까지 만세 자세를 유지한다
            self.show_typing_frame()

    def load_frame(self, number, sunglasses=False):
        """frames/번호.png 를 (선글라스를 씌워서) 펫 크기로 부드럽게 줄여서 돌려준다."""
        pixmap = QPixmap(str(FRAMES / f"{number}.png"))
        if sunglasses:
            draw_sunglasses(pixmap)  # 큰 그림에 그린 뒤 줄여야 선이 깔끔하다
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
            self.surprise()

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_offset = None

    # ---- 오른쪽 클릭 메뉴 ----
    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("선글라스 벗기" if self.cool else "😎 선글라스 쓰기", self.toggle_cool)
        menu.addSeparator()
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
