"""Words on the storyboard: the spoken line, the label and the shot number. The finished film gets its text in Remotion, not here."""
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from film import FILM, line_at, shot_at

FONTS = [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]


@lru_cache(16)
def _font(size):
    for f in FONTS:
        if f.exists():
            return ImageFont.truetype(str(f), size)
    return ImageFont.load_default(size)


def _rows(words, font, width):
    out, line = [], ""
    for word in words:
        if font.getlength(f"{line} {word}".strip()) <= width:
            line = f"{line} {word}".strip()
        else:
            out.append(line)
            line = word
    return out + [line]


def _wrap(text, font, width):
    """As few rows as possible, all about equally long: no word stands alone in the last one."""
    words = text.split()
    best = _rows(words, font, width)
    for k in range(1, 12):
        r = _rows(words, font, width * (1 - 0.05 * k))
        if len(r) > len(best):
            break
        best = r
    return best


def _page(line, font, width, t):
    """The two rows of a spoken line that belong to second t. Vietnamese words are syllables, so their number is the time; a page likes to end at a comma."""
    words = line["text"].split()
    n = -(-len(_wrap(line["text"], font, width)) // 2)
    ends = []
    for k in range(1, n):
        middle = k * len(words) / n
        near = [i for i in range(1, len(words)) if words[i - 1][-1] in ",.…?" and abs(i - middle) <= 3 and len(_rows(words[:i], font, width)) <= 2 * k]
        ends.append(min(near, key=lambda i: abs(i - middle)) if near else round(middle))
    now = (t - line["t0"]) / (line["t1"] - line["t0"]) * len(words)
    a = max([0] + [e for e in ends if e <= now])
    return _wrap(" ".join(words[a:min([len(words)] + [e for e in ends if e > now])]), font, width)


def write(img: np.ndarray, t: float) -> np.ndarray:
    h, w = img.shape[:2]
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    s = shot_at(t)
    small = _font(max(9, round(h * 0.022)))
    d.text((w * 0.03, h * 0.012), f'{s["id"]}  {t:06.2f}', font=small, fill=(150, 150, 150))
    big = _font(round(h * 0.044))
    line = line_at(t)
    if line:
        rows = _page(line, big, w * 0.72, t)
        for k, row in enumerate(rows):
            d.text((w / 2, h * (0.945 - 0.056 * (len(rows) - 1 - k))), row, font=big, fill=(255, 255, 255), stroke_width=max(1, h // 400), stroke_fill=(0, 0, 0), anchor="mm")
    y = 0.11
    for lab in FILM["labels"]:
        if lab["t0"] <= t < lab["t1"]:
            f = _font(round(h * {"title": 0.085, "metal": 0.062, "note": 0.027}.get(lab["style"], 0.038)))
            text = lab["text"]
            if lab["style"] == "counter":
                a, b = (int(x) for x in text.split(" → "))
                text = str(round(a + (b - a) * min(1, (t - lab["t0"]) / (lab["t1"] - lab["t0"] - 0.5))))
            if lab["style"] == "word":                                               # beside the written characters, not on them
                d.text((w * 0.76, h * 0.43), text, font=f, fill=(60, 34, 20), anchor="mm")
                continue
            middle = lab["style"] == "title"                                           # all others stand in the upper left corner: the fire is in the middle
            for row in _wrap(text, f, w * (0.8 if middle else 0.4)):
                d.text((w * (0.5 if middle else 0.06), h * y), row, font=f, fill=(255, 226, 180), stroke_width=max(1, h // 480), stroke_fill=(0, 0, 0), anchor="mm" if middle else "lm")
                y += 0.095 if lab["style"] == "title" else 0.052
    return np.asarray(im)
