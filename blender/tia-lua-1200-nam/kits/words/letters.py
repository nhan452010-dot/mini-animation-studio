"""The lettering: open fonts (SIL Open Font License, free for commercial films) and the drawn words as masks.

Fonts never go into the repository: `fetch()` loads them once into TIA_WORK/fonts and compares their checksum."""
import hashlib
import os
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from film import HERE

SITE = "https://fonts.gstatic.com/s/"
HOME = Path(os.environ.get("TIA_WORK", HERE / "work")) / "fonts"
# One hand for each world of the film. "voice" tells the story from the first picture to the last.
FACES = {
    "title": ("WaterBrush.ttf", "waterbrush/v6/AYCPpXPqc8cJWLhp4hywKHJq.ttf", "1957b6660b1fda5c8c31cbc0532dd3917f929366a701332d25561e0051111669"),  # the name of the film: one wet stroke
    "brush": ("ProtestRevolution.ttf", "protestrevolution/v2/11hcGofZ0kXBbxQXFB7MJsjtqnVw6Z2s8A.ttf", "78104844700421cda4ae3e06e60019751745b559c493b1181ba849df8dea2c29"),  # China, Japan: a dry brush on paper
    "poem": ("Caramel.ttf", "caramel/v8/P5sCzZKBbMTf_ShyxCQ.ttf", "f97f1841d5102be202bd0e868dd42d842fc1abcde20d4fcea0b806757180f40b"),  # what the film says by itself: a brush that runs
    "voice": ("Charm-700.ttf", "charm/v14/7cHrv4oii5K0Md6TDss8.ttf", "75ebbd6a8b692d3257bba668c99316e2ee278d0db74ef624cdc38ae4daa82de3"),  # the story: a broad pen, easy to read
    "roman": ("PlayfairDisplaySC-700.ttf", "playfairdisplaysc/v18/ke80OhoaMkR6-hSn7kbHVoFf7ZfgMPr_nQIpNcs.ttf", "eda5769882ffd0d5f13b831af3d2b3695b1b845a89423bbe7dfafe902418c691"),  # Rome, the 1830s: cut in copper
    "salt": ("PlayfairDisplay-700.ttf", "playfairdisplay/v40/nuFvD-vYSZviVYUb_rj3ij__anPXJzDwcbmjWBN2PKeiukDQ.ttf", "adefc53e7b3d483f1fa5e85edd82b7689ca79db25a1f6786bd7949cdcfeec601"),  # chemical signs: Sr must not become SR
    "court": ("ImperialScript.ttf", "imperialscript/v8/5DCPAKrpzy_H98IV2ISnZBbGrVNvPQ.ttf", "b6abc024745c722351e0f7a3148013325790863a03ce693a3f91db3a5f7327c4"),  # London 1749: an engraver's round hand
    "light": ("Unbounded-300.ttf", "unbounded/v12/Yq6F-LOTXCb04q32xlpat-6uR42XTqtG60bx040.ttf", "789c1e3061d62c2176a94ba56699b1b27cb6a52c6e986850d86a3aaadb44bad2"),  # our time and the future: a line of light
    "fleet": ("Unbounded-700.ttf", "unbounded/v12/Yq6F-LOTXCb04q32xlpat-6uR42XTqtG6__2040.ttf", "0587b7ea8407976e5feda03dcba410dde297fa203ae115eb1098d64186efef5c"),  # wide enough for three rows of drones
}
BIG = 2          # letters are drawn this many times larger, then made small: clean edges


@lru_cache(64)
def font(face, size):
    return ImageFont.truetype(str(HOME / FACES[face][0]), size)


@lru_cache(128)
def mask(text, face, size, track=0.0, tabular=False):
    """The word as a picture (0 to 1) with an edge of half a letter, and the place of its base line start in it. `track` is extra space between letters, in parts of the size."""
    f = font(face, size * BIG)
    cell = max(f.getlength(c) for c in "0123456789") if tabular else 0
    if track or tabular:
        x, put = 0.0, []
        for k, c in enumerate(text):
            wide = cell if tabular and c.isdigit() else f.getlength(text[k:k + 2]) - f.getlength(text[k + 1:k + 2])
            put.append((x + (wide - f.getlength(c)) / 2 if tabular and c.isdigit() else x, c))
            x += wide + track * size * BIG
        long = x - track * size * BIG
    else:
        put, long = [(0.0, text)], f.getlength(text)
    pad = size * BIG // 2
    w, h = int(long) + 2 * pad, int(size * BIG * 2.2)
    im = Image.new("L", (w + w % BIG, h + h % BIG))
    d = ImageDraw.Draw(im)
    for x, c in put:
        d.text((pad + x, size * BIG * 1.35), c, font=f, fill=255, anchor="ls")
    a = np.asarray(im, np.float32) / 255
    a = a.reshape(a.shape[0] // BIG, BIG, a.shape[1] // BIG, BIG).mean((1, 3))
    return a, pad // BIG, round(size * 1.35), long / BIG


def fetch():
    HOME.mkdir(parents=True, exist_ok=True)
    for name, url, digest in FACES.values():
        path = HOME / name
        if not path.exists():
            with urllib.request.urlopen(SITE + url) as r:
                path.write_bytes(r.read())
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            path.unlink()
            raise SystemExit(f"{name}: not the font this film was made with")
