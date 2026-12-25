"""Things with writing or a picture on them: price cards of cardboard, a phone with its screen. Vietnamese letters with all marks.

    o = b.put("price", signs.card("120 TRIỆU", back="LỐP"), at=(0.4, -5.2, 1.6), yaw=20)       # on a boat
    p.hold(signs.phone(signs.lettering("47.000đ", (720, 1480))), "r", at=moves.FLAT_THING)     # or moves.show(p, m, signs.phone(...))

A picture is a PIL image, so anything can be drawn on it. Invent brands, numbers and apps."""

import hashlib
import os
import urllib.request
import numpy as np
from . import bl, store
from .delta import timber
from .geo import Geo, box
from .native import WORK

FONT = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
BRUSH, PLAIN = "bangers/Bangers-Regular.ttf", "bevietnampro/BeVietnamPro-Black.ttf"  # SIL Open Font License


def font(name, size):
    """A font of the Google Fonts repository, downloaded once."""
    from PIL import ImageFont

    path = f"{WORK}/fonts/{os.path.basename(name)}"
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        part = f"{path}.{os.getpid()}"
        urllib.request.urlretrieve(FONT + name, part)
        os.replace(part, path)
    return ImageFont.truetype(path, size)


def lettering(text, size=(1200, 620), paper=(206, 164, 108), ink=(178, 14, 12), face=BRUSH, seed=3, lines=()):
    """Words as large as they fit, on cardboard by default. Lines are divided by a line break. lines: how large each one is beside the
    others; "500K\\n/TRÁI" with (1, 0.55) shouts the number."""
    from PIL import Image, ImageDraw

    W, H = size
    rng = np.random.default_rng(seed)
    grain = rng.normal(0, 3.5, (H, W, 1)) + 5 * np.sin(np.arange(W) / 5.5)[None, :, None] + rng.normal(0, 4, (H, 1, 1))
    im = Image.fromarray(np.clip(np.array(paper) + grain, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    words, gap = text.split("\n"), 40
    lines = [*lines, *[1.0] * (len(words) - len(lines))]
    for pt in range(int(0.75 * H), 20, -10):
        F = [font(face, max(int(pt * k), 8)) for k in lines]
        B = [d.textbbox((0, 0), q, font=f) for q, f in zip(words, F)]
        tall = sum(b[3] - b[1] for b in B) + gap * (len(B) - 1)
        if max(b[2] - b[0] for b in B) < W * 0.88 and tall < H * 0.80:
            break
    y = (H - tall) / 2
    for q, b, f in zip(words, B, F):
        d.text(((W - b[2] + b[0]) / 2 - b[0], y - b[1]), q, font=f, fill=ink)
        y += b[3] - b[1] + gap
    return im


def picture(im, rough=0.75):
    """Material that shows a PIL image where a mesh has the attribute uv2."""
    im = im.convert("RGB")
    name = "picture " + hashlib.sha1(im.tobytes()).hexdigest()[:12]
    path = f"{WORK}/paintings/{name.replace(' ', '-')}.png"
    if not os.path.exists(path):
        store.picture(path, im)

    def f(n):
        import bpy

        t = n.new("ShaderNodeTexImage", image=bpy.data.images.load(path), interpolation="Cubic", extension="EXTEND")
        n.link(n.attr("uv2", out="Vector"), t.inputs[0])
        n.out(n.principled(Base_Color=t.outputs["Color"], Roughness=rough, Specular_IOR_Level=0.3))

    return bl.material(name, f)


UV = np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]])


def card(text, back=None, size=(0.60, 0.28), strings=True, lines=()):
    """A cardboard sign that faces -y. text, back: words or a PIL image for the front and the other side. strings: to hang it by. lines: as
    in lettering()."""
    w, h = size
    pixels = (1200, int(1200 * h / w))
    g = Geo()
    V, T, Q = box(w, 0.008, h)
    g.add(V, T, Q, mat=0)
    x, z = w / 2 - 0.002, h / 2 - 0.002
    face = np.array([[-x, -0.0046, -z], [x, -0.0046, -z], [x, -0.0046, z], [-x, -0.0046, z]])
    mats = [bl.material("carton", lambda n: n.out(n.principled(Base_Color=(0.42, 0.27, 0.13, 1), Roughness=0.9)))]
    for i, words in enumerate(q for q in (text, back) if q is not None):
        mats.append(picture(lettering(words, pixels, seed=3 + 2 * i, lines=lines) if isinstance(words, str) else words))
        g.add(face * ([-1, -1, 1] if i else 1), quads=[[0, 1, 2, 3]], mat=1 + i, uv2=UV)
    if strings:
        for s in (-1, 1):
            timber.rope(g, [[0.4 * w * s, -0.006, h / 2 - 0.03], [0.38 * w * s, 0.03, h / 2 + 0.10]], 0.004, mat=len(mats))
        mats.append(bl.material("string", lambda n: n.out(n.principled(Base_Color=(0.30, 0.22, 0.13, 1), Roughness=0.95))))
    return bl.mesh(f"card {text if isinstance(text, str) else ''}", g, mats, smooth=False)


def phone(screen):
    """A phone in the frame of a palm: width along x, height along y, the screen towards +z. screen: PIL image, about 720 x 1480."""
    g = Geo()
    V, T, Q = box(0.090, 0.186, 0.010, bevel=0.003)
    g.add(V, T, Q, mat=0)
    w, h, z = 0.0425, 0.0895, 0.0057
    g.add([[-w, -h, z], [w, -h, z], [w, h, z], [-w, h, z]], quads=[[0, 1, 2, 3]], mat=1, uv2=UV)
    dark = bl.material("phone", lambda n: n.out(n.principled(Base_Color=(0.015, 0.015, 0.018, 1), Roughness=0.25)))
    return bl.mesh("phone", g, [dark, picture(screen, rough=0.35)], smooth=False)
