"""Words in the picture. A letter catches fire where the pen passes, cools to gold, and goes out as embers.

    write(picture, t)      picture: BGR, 8 bit, the finished frame of film second t. Returns the same frame with the words of that second.
    write(picture, t, c)   the same with one caption of your own: the title of the cover picture.

The words, their places and times are "captions" in film.json. Everything is a closed formula of t and a seed: pictures can be made in any order."""
import json
import zlib
from functools import lru_cache

import cv2
import numpy as np

from film import FILM, shot

from . import letters

# Light in linear units, blue green red. settle: the letter once it is cool. warm, hot: what it was before.
INKS = {
    "fire": dict(settle=(.30, .74, 1.25), warm=(.05, .55, 1.9), hot=(2.6, 6.0, 9.0), edge=(.12, 1.1, 4.2)),
    "red": dict(settle=(.10, .07, 1.35), warm=(.15, .08, 1.9), hot=(5., 4.5, 9.0), edge=(.1, .1, 4.)),
    "green": dict(settle=(.22, 1.05, .12), warm=(.1, 1.6, .1), hot=(5., 9., 5.0), edge=(.2, 4., .2)),
    "blue": dict(settle=(1.5, .55, .16), warm=(2., .5, .1), hot=(9., 6.5, 4.5), edge=(4., 1.2, .2)),
    "yellow": dict(settle=(.06, .86, 1.05), warm=(.05, .9, 1.5), hot=(2.6, 6., 9.), edge=(.1, 1.4, 4.)),
    "frost": dict(settle=(1.0, .92, .80), warm=(1.2, .8, .6), hot=(7., 7., 6.), edge=(2., 1.4, 1.2)),
    "light": dict(settle=(1.15, .98, .84), warm=(1.5, .9, .45), hot=(9., 7.5, 5.5), edge=(4., 2.0, .9)),
}
AFTER = 1.5      # seconds in which the last embers fly


@lru_cache(8)
def noise(h, w, cell, seed):
    rng = np.random.default_rng(seed)
    a = rng.random((h // cell + 3, w // cell + 3)).astype(np.float32)
    return cv2.resize(a, None, fx=cell, fy=cell, interpolation=cv2.INTER_CUBIC)[:h, :w]


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def pace(cap, row):
    """Seconds: the pen writes, the whole row stands; and the syllables a second that a reader needs."""
    text, t0, t1 = row["text"], row.get("t0", cap["t0"]), row.get("t1", cap["t1"])
    pen = row.get("pen", float(np.clip(.022 * len(text), .2, .7)))
    out = 0 if cap.get("cut") else burn(text)
    return pen, t1 - out - pen - t0, len(text.split()) / (t1 - out - t0)


def burn(text):
    """Seconds in which a row goes out."""
    return min(.55, .3 + .007 * len(text))


class Row:
    """One row of a caption: where it stands, when the pen passes each point, when the point goes out."""

    def __init__(self, cap, row, text, size):
        w, h = size
        k = h / 1080
        self.ink, self.cap, self.row = row.get("ink", cap.get("ink", "fire")), cap, row
        px = round(row["size"] * k)
        self.px = px
        m, x0, y0, long = letters.mask(text, row["face"], px, row.get("track", 0), "count" in row)
        self.m = m
        x, y = row["at"][0] * w, row["at"][1] * h
        x -= {"left": 0, "middle": long / 2, "right": long}[row.get("anchor", cap.get("anchor", "left"))]
        self.left, self.top = round(x) - x0, round(y + .34 * px) - y0
        self.t0 = row.get("t0", cap["t0"])
        self.t1 = row.get("t1", cap["t1"])
        mh, mw = m.shape
        self.seed = zlib.crc32(f'{cap["t0"]}{row["text"]}'.encode())
        u = (np.arange(mw, dtype=np.float32) - x0) / max(1, long)
        v = (np.arange(mh, dtype=np.float32) - y0) / px
        grain = noise(mh, mw, max(3, px // 9), self.seed % 1000)
        self.pen, out = pace(cap, row)[0], burn(row["text"])
        self.born = self.t0 + self.pen * np.clip(u, 0, 1)[None] - .05 * v[:, None] * (1 if px > 60 else .5) + .07 * (grain - .5)
        self.dies = self.t1 - out + out * (.45 * np.clip(u, 0, 1)[None] + .55 * noise(mh, mw, max(4, px // 5), self.seed % 1000 + 7))
        if cap.get("cut"):                                    # the cut of the film puts it out
            self.dies = np.full(m.shape, 1e9, np.float32)
        self.grain = grain


def sparks(r, t):
    """Needles that fly off the pen, embers that leave the burning letters. (n, 2) starts, ends, (n, 3) light."""
    ys, xs = np.nonzero(r.m > .5)
    if not len(ys) or r.row.get("quiet"):
        return None
    rng = np.random.default_rng(r.seed)
    fine = r.px / 90
    many = int(np.clip(len(r.row["text"]) * 26 * fine ** .5, 40, 700))
    pick = rng.integers(len(ys), size=2 * many)
    x, y = xs[pick] + r.left, ys[pick] + r.top
    ink = INKS.get(r.ink, INKS["fire"])
    hot, edge = np.array(ink["hot"]), np.array(ink["edge"])
    # the pen throws them up and back; they fall
    age = t - (r.born[ys[pick], xs[pick]] + rng.uniform(0, .05, 2 * many))
    life = rng.uniform(.25, 1., 2 * many)
    speed = rng.lognormal(5.75, .5, 2 * many) * (.6 + .4 * fine)
    turn = rng.normal(-1.75, .75, 2 * many)
    vx, vy = np.cos(turn) * speed, np.sin(turn) * speed
    gone = (1 - np.exp(-2.2 * age)) / 2.2
    a = np.stack([x + vx * gone, y + vy * gone + 260 * age ** 2], 1)
    v = np.stack([vx * np.exp(-2.2 * age), vy * np.exp(-2.2 * age) + 520 * age], 1)
    live = (age > 0) & (age < life) & (np.arange(2 * many) < many)
    q = np.clip(age / life, 0, 1)[:, None]
    light = (hot * np.exp(-5 * q) * .55 + edge * (1 - q) ** 1.5 * .5) * rng.uniform(.25, 1, 2 * many)[:, None]
    # the embers of the burning letters rise and sway
    old = t - (r.dies[ys[pick], xs[pick]] + rng.uniform(-.05, .1, 2 * many))
    last = rng.uniform(.45, AFTER - .15, 2 * many) * r.cap.get("embers", 1)
    wave = rng.uniform(0, 6.3, 2 * many)
    up = rng.uniform(30, 130, 2 * many)
    drift = rng.normal(14, 24, 2 * many)
    b = np.stack([x + drift * old + 7 * np.sin(5 * old + wave) * old, y - up * old], 1)
    bv = np.stack([drift + 20 * np.cos(5 * old + wave), -up], 1)
    fly = (old > 0) & (old < last) & (np.arange(2 * many) >= many)
    p = np.clip(old / last, 0, 1)[:, None]
    glow = edge * (1 - p) ** 1.4 * rng.uniform(.15, .9, 2 * many)[:, None] * (.75 + .25 * np.sin(31 * old + wave))[:, None]
    a = np.concatenate([a[live], b[fly]])
    v = np.concatenate([v[live], bv[fly]])
    return a, a - v / 40, np.concatenate([light[live] * 2.6, glow[fly] * 3.4])


def splat(img, a, b, light, k):
    """Short needles of light, drawn as rows of small soft points."""
    h, w = img.shape[:2]
    n = 28                # a needle is up to 25 pixels long: fewer points would show as a row of dots
    s = np.linspace(0, 1, n)[None, :, None]
    p = a[:, None] * (1 - s) + b[:, None] * s
    e = np.repeat(light[:, None] * (1 - .75 * s), 1, 1) / n * 2.4 * k
    p, e = p.reshape(-1, 2), np.broadcast_to(e, (*p.shape[:2], 3)).reshape(-1, 3)
    i = np.floor(p).astype(int)
    f = p - i
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        x, y = i[:, 0] + dx, i[:, 1] + dy
        ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
        g = np.abs(1 - dx - f[:, 0]) * np.abs(1 - dy - f[:, 1])
        np.add.at(img, (y[ok], x[ok]), (e * g[:, None])[ok].astype(np.float32))


def dots(r, t, k):
    """The word as a formation of drones: each light flies to its place, and leaves it again."""
    step = max(4, round(r.px / 17))
    ys, xs = np.nonzero(r.m[step // 2::step, step // 2::step] > .45)
    rng = np.random.default_rng(r.seed)
    n = len(ys)
    home = np.stack([xs * step + step // 2 + r.left, ys * step + step // 2 + r.top], 1).astype(float)
    far = home + np.stack([rng.normal(0, 210 * k, n), rng.normal(-30, 120 * k, n)], 1)
    come = smooth((t - r.t0 - rng.uniform(0, .25, n)) / .75)
    go = smooth((t - r.t1 + .45 + rng.uniform(-.1, .1, n)) / .7)
    p = far + (home - far) * (come * (1 - .5 * go))[:, None] + [0, 0]
    on = np.clip((t - r.t0) / .15, 0, 1) * (1 - go)
    return p + .35 * k * np.sin(3 * t + rng.uniform(0, 6.3, (n, 2))), on * rng.uniform(.7, 1.15, n)


def count(row, t):
    """A number that runs: [from, to] between seconds c0 and c1. Or along keys: [[t, value], …]"""
    c = row["count"]
    if isinstance(c[0], list):
        v = np.interp(t, [k[0] for k in c], [k[1] for k in c])
    else:
        u = np.clip((t - row["c0"]) / (row["c1"] - row["c0"]), 0, 1)
        v = c[0] + (c[1] - c[0]) * u
    s = f"{round(float(v)):,}".replace(",", "." if row.get("point") else "")
    return row["text"].replace("#", s)


@lru_cache(96)
def gone(ci):
    """The film second at which the last ember of a caption is out. Where a shot is black by order, nothing glows any more."""
    cap = FILM["captions"][ci]
    black = [a for s in FILM["shots"] for a, _ in shot(s["id"]).get("black", []) if a >= cap["t1"] - 1e-6]
    return min([cap["t1"] + (0 if cap.get("cut") else AFTER), *black])


@lru_cache(96)
def made(ci, ri, text, size):
    cap = FILM["captions"][ci]
    return Row(cap, cap["rows"][ri], text, size)


def standing(t, size):
    """The rows of film.json that stand, write themselves or go out at film second t."""
    rows = []
    for ci, cap in enumerate(FILM["captions"]):
        if not cap["t0"] - .1 <= t < gone(ci) - 1e-6:
            continue
        for ri, row in enumerate(cap["rows"]):
            if row.get("t0", cap["t0"]) - .1 <= t < row.get("t1", cap["t1"]) + (0 if cap.get("cut") else AFTER):
                rows.append(made(ci, ri, count(row, t) if "count" in row else row["text"], size))
    return rows


def write(img, t, only=None):
    """only: one caption of your own instead of those of the film, such as the title of the cover."""
    h, w = img.shape[:2]
    rows = [Row(only, row, row["text"], (w, h)) for row in only["rows"]] if only else standing(t, (w, h))
    if not rows:
        return img
    k = h / 1080
    light = np.zeros((h, w, 3), np.float32)
    shade = np.zeros((h, w), np.float32)
    dark = None
    for r in rows:
        ink = INKS.get(r.ink, INKS["fire"])
        mh, mw = r.m.shape
        y0, x0 = max(0, r.top), max(0, r.left)
        y1, x1 = min(h, r.top + mh), min(w, r.left + mw)
        cut = np.s_[y0 - r.top:y1 - r.top, x0 - r.left:x1 - r.left]
        here = np.s_[y0:y1, x0:x1]
        m, born, dies, grain = r.m[cut], r.born[cut], r.dies[cut], r.grain[cut]
        if r.row.get("dots"):
            p, on = dots(r, t, k)
            splat(light, p, p + [.01, 0], np.array(ink["settle"]) * on[:, None] * 19, 1)
            shade[here] = np.maximum(shade[here], m * .5 * np.clip((t - r.t0) / .5, 0, 1) * np.clip((r.t1 - t) / .4, 0, 1))
            continue
        age, old = t - born, t - dies
        seen = np.clip(age / .05, 0, 1) * (1 - np.clip(old / .06, 0, 1)) * m
        if not r.cap.get("cut"):
            burning = np.exp(-(old / .07) ** 2) * m * (age > 0)
        else:
            burning = 0 * m
        age = np.maximum(age, 0)
        flash = sum(np.exp(-(t - f) / .22) for f in r.row.get("flash", []) if t >= f)
        if r.ink == "ink":                                    # drawn on paper: it takes light away
            dark = np.zeros((h, w), np.float32) if dark is None else dark
            dark[here] = np.maximum(dark[here], seen)
            light[here] += (.25 * np.exp(-age / .12) * seen + 1. * burning)[..., None] * np.array(INKS["fire"]["edge"], np.float32)
        else:
            live = 1 + .30 * (noise(*r.m.shape, max(4, r.px // 7), 5)[cut] - .5) * np.sin(2.3 * t + 9 * grain)
            # the cool letter is no flat colour: gold that darkens to ember in its grain
            deep = np.array(ink["settle"], np.float32) * (1 - .55 * smooth(1.7 * grain - .35)[..., None] * np.array([1, .8, .25], np.float32))
            light[here] += seen[..., None] * ((live + .5 * flash)[..., None] * deep
                                              + np.exp(-age / .13)[..., None] * np.array(ink["hot"], np.float32)
                                              + np.exp(-age / .55)[..., None] * np.array(ink["warm"], np.float32))
            light[here] += burning[..., None] * np.array(ink["edge"], np.float32)
            shade[here] = np.maximum(shade[here], seen)
        s = sparks(r, t)
        if s and len(s[0]):
            splat(light, *s, 1.)
    # only the part of the picture that changes
    busy = np.nonzero((light.max(2) > 1e-4) | (shade > 1e-3) | (0 if dark is None else dark > 1e-3))
    if not len(busy[0]):
        return img
    e = round(90 * k)
    y0, y1, x0, x1 = max(0, busy[0].min() - e), busy[0].max() + e, max(0, busy[1].min() - e), busy[1].max() + e
    part = np.s_[y0:y1, x0:x1]
    light, shade = light[part], shade[part]
    base = (img[part].astype(np.float32) / 255) ** 2.2
    # a soft dark bed, so that the words also read on fire; deeper under the title of the cover, which is seen as small as a stamp
    wide, deep = (70, .86) if only else (30, .42)
    bed = np.maximum(np.clip(2.4 * cv2.GaussianBlur(shade, (0, 0), 7 * k), 0, 1) * .7, np.clip(2.2 * cv2.GaussianBlur(shade, (0, 0), wide * k), 0, 1) * deep)
    base *= 1 - bed[..., None]
    if dark is not None:
        base *= 1 - .93 * dark[part][..., None] * np.array([1, .97, .9], np.float32)
    glow = np.minimum(light, 6) * np.clip(light.max(2, keepdims=True) / 4, .22, 1)      # what is hot shines, what is cool only a little
    light += .32 * cv2.GaussianBlur(glow, (0, 0), 4 * k) + .34 * cv2.GaussianBlur(glow, (0, 0), 20 * k)
    lit = 1 - np.exp(-1.15 * light)
    out = img.copy()
    out[part] = np.clip(255 * (1 - (1 - base) * (1 - lit)) ** (1 / 2.2) + .5, 0, 255).astype(np.uint8)
    return out


def words(path):
    """Another set of captions, to try them."""
    FILM["captions"] = json.loads(path.read_text())
    made.cache_clear()
    gone.cache_clear()
