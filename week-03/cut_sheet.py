"""art/sheet.png (2칸 x 2칸) 를 잘라 frames/1.png ~ 4.png 로 저장한다.

1 = 왼쪽 위 (두 팔 들기)   2 = 오른쪽 위 (오른팔 들기)
3 = 왼쪽 아래 (왼팔 들기)  4 = 오른쪽 아래 (눈 감기)

실행: .venv\\Scripts\\python cut_sheet.py
"""
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
SHEET = HERE / "art" / "sheet.png"
OUT = HERE / "frames"


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # 한글이 깨지지 않게
    sheet = Image.open(SHEET).convert("RGBA")
    w, h = sheet.size
    cell_w, cell_h = w // 2, h // 2
    OUT.mkdir(exist_ok=True)

    # 왼쪽 위 → 오른쪽 위 → 왼쪽 아래 → 오른쪽 아래 순서
    number = 1
    for row in range(2):
        for col in range(2):
            box = (col * cell_w, row * cell_h, (col + 1) * cell_w, (row + 1) * cell_h)
            frame = sheet.crop(box)

            # 펭귄이 칸 가장자리에 닿으면 잘렸을 수 있으니 알려 준다
            bbox = frame.getchannel("A").getbbox()
            if bbox is None:
                print(f"{number}.png: 빈 칸이에요!")
            elif bbox[0] == 0 or bbox[1] == 0 or bbox[2] == cell_w or bbox[3] == cell_h:
                print(f"{number}.png: 펭귄이 칸 가장자리에 닿아요. 잘렸는지 확인해 주세요.")

            # 배경(네 귀퉁이)이 투명한지 확인한다
            corners = [(0, 0), (cell_w - 1, 0), (0, cell_h - 1), (cell_w - 1, cell_h - 1)]
            clear = all(frame.getpixel(p)[3] == 0 for p in corners)

            frame.save(OUT / f"{number}.png")
            print(f"{number}.png 저장 · {cell_w}x{cell_h} · 배경 투명: {'예' if clear else '아니오'}")
            number += 1


if __name__ == "__main__":
    main()
