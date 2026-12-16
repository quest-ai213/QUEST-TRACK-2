"""frames/1~4.png (art/sheet.png 를 자른 그림) 로 '타자 치다가 조는' 움직이는 GIF 를 만든다.

순서: 빠르게 타자 → 점점 느려짐 → 눈 감고 졸기 (zzz 말풍선) → 처음부터 반복
실행: .venv\\Scripts\\python make_gif.py   →   pet.gif
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
FRAMES = HERE / "frames"
OUT = HERE / "pet.gif"

PET = 256                 # 펭귄 크기
TOP = 64                  # 위쪽 말풍선 자리
W, H = PET + 40, TOP + PET + 8
BG = (243, 236, 226)      # 바탕색 (연한 베이지)
INK = (51, 51, 68)

font = ImageFont.load_default(size=24)
pets = {
    n: Image.open(FRAMES / f"{n}.png").convert("RGBA").resize((PET, PET), Image.LANCZOS)
    for n in range(1, 5)
}


def bubble(draw, text):
    """펭귄 머리 오른쪽 위 생각 풍선."""
    x, y = W - 112, 6
    draw.rounded_rectangle((x, y, x + 96, y + 40), radius=20, fill="white", outline=INK, width=3)
    draw.ellipse((x + 4, y + 42, x + 16, y + 54), fill="white", outline=INK, width=2)
    draw.ellipse((x - 8, y + 56, x, y + 64), fill="white", outline=INK, width=2)
    draw.text((x + 48, y + 20), text, font=font, fill=(85, 85, 119), anchor="mm")


def make(n, text=None):
    img = Image.new("RGBA", (W, H), BG + (255,))
    img.alpha_composite(pets[n], ((W - PET) // 2, TOP))
    if text:
        bubble(ImageDraw.Draw(img), text)
    return img.convert("RGB")


# (그림 번호, 말풍선 글씨, 보여 줄 시간 ms)
timeline = []
for i in range(12):                       # 빠르게 타닥타닥
    timeline.append((2 + i % 2, None, 120))
timeline += [(2, None, 220), (3, None, 320), (2, None, 480)]   # 점점 느려짐
timeline.append((4, None, 600))           # 스르륵 눈 감기
for _ in range(2):                        # 쿨쿨
    for text in ("z", "zz", "zzz"):
        timeline.append((4, text, 450))
timeline.append((4, None, 400))

images = [make(n, t) for n, t, _ in timeline]
durations = [d for _, _, d in timeline]
images[0].save(
    OUT, save_all=True, append_images=images[1:], duration=durations, loop=0, optimize=True
)
print(f"{OUT.name} 저장 · {W}x{H} · {len(images)}장 · 한 바퀴 {sum(durations) / 1000:.1f}초")
