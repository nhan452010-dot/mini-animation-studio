"""Storyboard sheets from the stills: python sheet.py FOLDER_WITH_STILLS OUT_FOLDER"""

import os
import sys
from PIL import Image, ImageDraw, ImageFont

SRC, OUT = sys.argv[1:3]
BOLD, PLAIN = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
ROWS = [
    ("1a", "0 s", "Mắt Tâm", "Mở màn giữa cuộc đua. MC: “Khứa này xin quá giang.”"),
    ("1b", "1,6 s", "Mắt Tâm", "Ngoái lại: ngoại tỉnh bơ, động cơ khổng lồ phun lửa."),
    ("2", "3,2 s", "Máy ngoài", "Tâm: “Chậm thôi nghen ngoại.” Ngoại: “Ờ. Ngoại già rồi, chạy chậm lắm.” Máy còn nhỏ xíu."),
    ("3a", "8 s", "Máy ngoài", "Ngoại khựng lại: “Chết cha. Nồi cơm!”"),
    ("3b", "9,6 s", "Máy ngoài", "Ngoại quay ra sau, lôi động cơ dưới ghe lên, quăng máy cũ. Tâm lòi mắt ra nhìn."),
    ("3c", "12,8 s", "Máy ngoài", "Giật máy: pạch, pạch, BRỪMMM! Nhạc bung ở giây 14,4."),
    ("4", "16 s", "Mắt Tâm", "Vạch xuất phát. Bảy: “Ngoại đi đâu đây ngoại?” Ngoại: “Dìa nấu cơm.”"),
    ("5", "20,8 s", "Mắt Tâm", "Vượt anh Bảy. “Bảy! Má con khỏe hôn?”"),
    ("6a", "25,6 s", "Máy trên bờ", "Ghe lao thẳng tới, nước túa phía sau."),
    ("6b", "27,2 s", "Máy trên bờ", "Ghe vút qua, cột nước 2–3 m trùm lên máy quay."),
    ("7a", "28,8 s", "Máy trên bờ", "Ngoại ôm cua, ghe nghiêng, nước quạt ngang."),
    ("7b", "31,2 s", "Mắt ngoại", "Tâm bám cứng ở mũi ghe: “Ngoại ơi, cua kìa!”"),
    ("8", "33,6 s", "Mắt Tâm", "Quay chậm: chú Ba rút chân lên. “Ngoại mới đi chợ dìa hả?”"),
    ("9", "38,4 s", "Mắt Tâm", "Quần bông úp mặt, nhạc nghẹt lại. “Thơm mùi nắng…” “Quần tao!”"),
    ("10", "43,2 s", "Mắt Tâm", "Loa: “Hạng nhất! Ngoại ơi, dừng!” Ngoại: “Nhà ngoại đâu có ở đây.”"),
    ("11", "48 s", "Máy ngoài", "Nhạc tắt phụt, dế kêu. “Ủa. Chưa cắm điện.”"),
    ("12", "54,4 s", "Máy ngoài", "“Chết cha. Gạo để quên ngoài chợ.” Máy nổ lại, nối về cảnh 1."),
]
W, H, GAP, TEXT = 540, 960, 24, 250
big, small, body = ImageFont.truetype(BOLD, 34), ImageFont.truetype(PLAIN, 24), ImageFont.truetype(PLAIN, 26)


def wrap(d, text, font, width):
    lines = [""]
    for word in text.split():
        if d.textlength(lines[-1] + " " + word, font=font) > width:
            lines.append("")
        lines[-1] = (lines[-1] + " " + word).strip()
    return lines


for n, part in enumerate((ROWS[:6], ROWS[6:12], ROWS[12:]), 1):
    im = Image.new("RGB", (3 * W + 4 * GAP, 2 * (H + TEXT) + GAP), (250, 247, 240))
    d = ImageDraw.Draw(im)
    for i, (key, time, view, text) in enumerate(part):
        x, y = GAP + i % 3 * (W + GAP), GAP + i // 3 * (H + TEXT)
        im.paste(Image.open(f"{SRC}/{'fx' if os.path.exists(f'{SRC}/fx_{key}.png') else 'st'}_{key}.png").convert("RGB"), (x, y))
        d.text((x, y + H + 12), f"Cảnh {key}", font=big, fill=(170, 40, 20))
        tag = f"{time} · {view}"
        d.text((x + W - d.textlength(tag, font=small), y + H + 21), tag, font=small, fill=(90, 90, 90))
        for k, line in enumerate(wrap(d, text, body, W)):
            d.text((x, y + H + 64 + 35 * k), line, font=body, fill=(30, 30, 30))
    im.save(f"{OUT}/bang-phan-canh-{n}.jpg", quality=90)
