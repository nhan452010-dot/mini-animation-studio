"""Storyboard sheets from the stills: python sheet.py FOLDER_WITH_STILLS OUT_FOLDER"""

import sys
from PIL import Image, ImageDraw, ImageFont

SRC, OUT = sys.argv[1:3]
BOLD, PLAIN = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
ROWS = [
    ("1a", "Cảnh 1a", "0–3 s", "Mắt Tâm", "Mở màn giữa cuộc đua, kênh dừa nước lao vào mặt."),
    ("1b", "Cảnh 1b", "0–3 s", "Mắt Tâm", "Ngoái lại: ngoại tỉnh bơ. MC: “Khứa này xin quá giang. Quá giang thôi đó.”"),
    ("2", "Cảnh 2", "3–9 s", "Máy ngoài", "Tâm: “Chậm thôi nghen ngoại, con yếu tim.” Ngoại: “Ờ. Ngoại già rồi, chạy chậm lắm.”"),
    ("3", "Cảnh 3", "9–12 s", "Máy ngoài", "Ngoại khựng lại: “Chết cha. Nồi cơm.”"),
    ("4", "Cảnh 4", "12–18 s", "Mắt Tâm", "Chen vô vạch xuất phát. Bảy: “Ngoại đi đâu đây ngoại?” Ngoại: “Dìa nấu cơm.”"),
    ("5", "Cảnh 5", "18–27 s", "Mắt Tâm", "Vượt ghe anh Bảy. Ngoại: “Bảy! Má con khỏe hôn?”"),
    ("6", "Cảnh 6", "27–32 s", "Mắt Tâm", "Quay chậm: chú Ba rút chân lên. “Ngoại mới đi chợ dìa hả?”"),
    ("7", "Cảnh 7", "32–38 s", "Mắt Tâm", "Đường tắt, quần bông úp mặt. Tâm: “Thơm mùi nắng…” Chú Ba: “Quần tao!”"),
    ("8", "Cảnh 8", "38–44 s", "Mắt Tâm", "Loa: “Hạng nhất! Ngoại ơi, dừng!” Ngoại: “Nhà ngoại đâu có ở đây.”"),
    ("9", "Cảnh 9", "44–50 s", "Máy ngoài", "Ngoại mở nắp: “Ủa. Chưa cắm điện.” MC: “Cả giải đua thua một cái phích cắm.”"),
    ("10", "Cảnh 10", "50–54 s", "Máy ngoài", "Ngoại: “Chết cha. Gạo để quên ngoài chợ.” Tâm lắc đầu, nối lại cảnh 1."),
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


for n, part in enumerate((ROWS[:6], ROWS[6:]), 1):
    im = Image.new("RGB", (3 * W + 4 * GAP, 2 * (H + TEXT) + GAP), (250, 247, 240))
    d = ImageDraw.Draw(im)
    for i, (key, name, time, view, text) in enumerate(part):
        x, y = GAP + i % 3 * (W + GAP), GAP + i // 3 * (H + TEXT)
        im.paste(Image.open(f"{SRC}/st_{key}.png").convert("RGB"), (x, y))
        d.text((x, y + H + 12), name, font=big, fill=(170, 40, 20))
        tag = f"{time} · {view}"
        d.text((x + W - d.textlength(tag, font=small), y + H + 21), tag, font=small, fill=(90, 90, 90))
        for k, line in enumerate(wrap(d, text, body, W)):
            d.text((x, y + H + 64 + 35 * k), line, font=body, fill=(30, 30, 30))
    im.save(f"{OUT}/bang-phan-canh-{n}.jpg", quality=90)
