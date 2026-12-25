"""Paintings on boats: eyes below the wings, the white anchor, number plates. Drawn with Pillow, used as decals."""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .. import store


def lettering(path, text, col=(236, 232, 220), size=(1024, 188)):
    """Painted lettering such as "CT - 03609"."""
    im = Image.new("RGBA", size, (*col, 0))
    d = ImageDraw.Draw(im)
    bold = dict(stroke_width=5)
    b = d.textbbox((0, 0), text, font=ImageFont.load_default(142), **bold)
    k = min(1.0, (size[0] - 40) / (b[2] - b[0]))
    d.text((size[0] / 2, size[1] / 2), text, font=ImageFont.load_default(142 * k), fill=(*col, 255), anchor="mm", **bold)
    store.picture(path, im)


def eye(path, style=0):
    """Painted field below the wing: red leaf with cream edge, blue-green tail, wide open eye. The bow lies to the right."""

    S = 2
    W, H = 1536 * S, 430 * S
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    red, cream, teal = [
        ((176, 24, 20), (226, 214, 180), (52, 110, 112)),
        ((186, 30, 24), (232, 222, 196), (40, 84, 128)),
        ((168, 28, 26), (220, 206, 170), (196, 158, 70)),
    ][style % 3]
    t = np.linspace(0, 1, 60)
    lo = np.concatenate([np.stack([0.02 + 0.60 * t, 0.06 + 0.86 * t**1.35], 1), np.stack([0.62 + 0.38 * t, 0.92 - 0.40 * t**0.8], 1)])
    field = np.concatenate([[[0.02, 0.0]], lo, [[1.0, 0.0]]])
    px = lambda P: [(x * W, y * H) for x, y in np.asarray(P)]
    d.polygon(px(field), fill=(*red, 255))
    tail = np.concatenate(
        [np.stack([0.05 + 0.47 * t, 0.07 + 0.20 * np.sin(np.pi * t**0.8) + 0.10 * t], 1), np.stack([0.52 - 0.47 * t, 0.10 - 0.05 * t], 1)]
    )
    d.polygon(px(tail), fill=(*teal, 255))
    d.line(px(tail[:60]), fill=(*cream, 255), width=int(0.030 * H))
    d.line(px(lo), fill=(*cream, 255), width=int(0.075 * H), joint="curve")
    e = lambda x, y, rx, ry, c: d.ellipse([(x - rx) * W, (y - ry) * H, (x + rx) * W, (y + ry) * H], fill=c)
    e(0.765, 0.41, 0.098, 0.245, (22, 18, 18, 255))
    e(0.765, 0.41, 0.090, 0.220, (236, 230, 208, 255))
    e(0.775, 0.42, 0.048, 0.135, (14, 12, 12, 255))
    store.picture(path, im.resize((1536, 430), Image.LANCZOS))


def anchor(path):

    im = Image.new("RGBA", (800, 1200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = (236, 230, 214, 255)
    d.ellipse([320, 60, 480, 220], outline=c, width=44)
    d.line([(400, 210), (400, 1050)], fill=c, width=58)
    d.line([(240, 330), (560, 330)], fill=c, width=52)
    d.arc([130, 420, 670, 1080], 18, 162, fill=c, width=58)
    for s in (-1, 1):
        x = 400 + s * 268
        d.polygon([(x - 95, 880), (x + 95, 880), (x + s * 20, 700)], fill=c)
    store.picture(path, im.resize((400, 600), Image.LANCZOS))
