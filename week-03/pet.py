"""타자 치는 펭귄 데스크톱 펫.

2단계: 테두리 없는 투명 창에 펭귄(1.png)을 띄운다.
- 처음 위치: 화면 오른쪽 아래, 작업 표시줄 바로 위
- 항상 다른 창 위에 떠 있음
- 마우스 왼쪽 버튼으로 끌어서 옮기기
- 오른쪽 클릭 → "종료"

실행: .venv\\Scripts\\python pet.py
"""
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QWidget

# ---- 바꾸기 쉬운 숫자들 ----
PET_SIZE = 160      # 펭귄 크기 (가로 = 세로, 픽셀)
EDGE_MARGIN = 16    # 화면 가장자리에서 떨어진 거리 (픽셀)

FRAMES = Path(__file__).parent / "frames"


class Pet(QWidget):
    def __init__(self):
        super().__init__()

        # 테두리 없음 + 항상 위 + 작업 표시줄에 안 보임
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        # 창 배경을 투명하게 → 펭귄만 보인다
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.picture = QLabel(self)
        self.picture.setPixmap(self.load_frame(1))
        self.picture.resize(PET_SIZE, PET_SIZE)
        self.resize(PET_SIZE, PET_SIZE)

        self.drag_offset = None
        self.move_to_corner()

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
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
