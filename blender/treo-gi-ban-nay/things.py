"""Things that only this clip needs: the big basket on the bent sales pole, its price sign, the flowered shorts on the line, the palm
frond that means "this boat is for sale", and the phone with the poor balance."""

import os
import urllib.request
import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from realkit import bl
from realkit.delta import goods, materials, timber
from realkit.delta.craft import FORE
from realkit.geo import Geo, box, grid_quads, multi_ribbons, norm, rot, tube, xform
from realkit.native import WORK
from realkit.people import fabrics

R, H = 0.48, 0.27  # of the basket
HIGH = 1.45  # its bottom over the foredeck
KNOT = 1.66  # where its ropes meet, over its bottom
FONT = "https://raw.githubusercontent.com/google/fonts/main/ofl/"


def font(name, size):
    path = f"{WORK}/fonts/{os.path.basename(name)}"
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        urllib.request.urlretrieve(FONT + name, path)
    return ImageFont.truetype(path, size)


def picture(name, im, rough=0.75):
    """Material that shows a picture at the places of the attribute uv2. In this sun a screen reads as print, so it needs no light."""
    path = f"{WORK}/paintings/clip-{name}.png"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.convert("RGB").save(path)

    def f(n):
        t = n.new("ShaderNodeTexImage", image=bpy.data.images.load(path), interpolation="Cubic", extension="EXTEND")
        n.link(n.attr("uv2", out="Vector"), t.inputs[0])
        n.out(n.principled(Base_Color=t.outputs["Color"], Roughness=rough, Specular_IOR_Level=0.3))

    return bl.material(name, f)


def _plate(w, h, y):
    """Quad that faces -y, with its picture upright for who looks along +y."""
    V = np.array([[-w / 2, y, -h / 2], [w / 2, y, -h / 2], [w / 2, y, h / 2], [-w / 2, y, h / 2]])
    return dict(V=V, quads=[[0, 1, 2, 3]], uv2=np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]))


def cardboard(text, size=(1200, 620), seed=3):
    """A price written with a brush on the side of a carton."""
    rng = np.random.default_rng(seed)
    W, H_ = size
    n = rng.normal(0, 3.5, (H_, W, 1)) + 5 * np.sin(np.arange(W) / 5.5)[None, :, None] + rng.normal(0, 4, (H_, 1, 1))
    im = Image.fromarray(np.clip(np.array([206, 164, 108]) + n, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    lines = text.split("\n")
    pt = 460
    while True:
        F = font("bangers/Bangers-Regular.ttf", pt)
        B = [d.textbbox((0, 0), q, font=F) for q in lines]
        if max(b[2] - b[0] for b in B) < W * 0.88 and sum(b[3] - b[1] for b in B) + 40 * (len(B) - 1) < H_ * 0.80:
            break
        pt -= 10
    y = (H_ - sum(b[3] - b[1] for b in B) - 40 * (len(B) - 1)) / 2
    for q, b in zip(lines, B):
        d.text(((W - b[2] + b[0]) / 2 - b[0], y - b[1]), q, font=F, fill=(178, 14, 12))
        y += b[3] - b[1] + 40
    return im


def balance(size=(720, 1480)):
    """Screen of an invented banking app."""
    W, H_ = size
    im = Image.new("RGB", size, (244, 246, 250))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 560], fill=(16, 122, 96))
    heavy, plain = "bevietnampro/BeVietnamPro-Black.ttf", "bevietnampro/BeVietnamPro-SemiBold.ttf"
    d.text((W / 2, 150), "Ví Của Tâm", font=font(plain, 62), fill="white", anchor="mm")
    d.text((W / 2, 285), "Số dư", font=font(plain, 66), fill=(200, 240, 225), anchor="mm")
    d.text((W / 2, 430), "47.000đ", font=font(heavy, 138), fill="white", anchor="mm")
    for i, (a, b) in enumerate((("Trà sữa", "-65.000đ"), ("Trà sữa", "-65.000đ"), ("Xem bói tình", "-99.000đ"), ("Trà sữa", "-65.000đ"))):
        y = 680 + 190 * i
        d.rounded_rectangle([36, y - 76, W - 36, y + 76], 30, fill="white")
        d.text((76, y), a, font=font(plain, 50), fill=(40, 48, 60), anchor="lm")
        d.text((W - 76, y), b, font=font(plain, 50), fill=(205, 40, 40), anchor="rm")
    return im


def phone():
    """In the frame of a palm: width along x, height along y, screen towards +z."""
    g = Geo()
    V, T, Q = box(0.090, 0.186, 0.010, bevel=0.003)
    g.add(V, T, Q, mat=0)
    w, h, z = 0.0425, 0.0895, 0.0057
    g.add([[-w, -h, z], [w, -h, z], [w, h, z], [-w, h, z]], quads=[[0, 1, 2, 3]], mat=1, uv2=np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]))
    dark = bl.material("phone", lambda n: n.out(n.principled(Base_Color=(0.015, 0.015, 0.018, 1), Roughness=0.25)))
    return bl.mesh("phone", g, [dark, picture("balance", balance(), rough=0.35)], smooth=False)


# ---------------------------------------------------------------- the basket on the pole
def undress(b):
    """Take the sales pole with its samples off a boat."""
    hung = {o.name for o, *_ in b.swinging}
    for o in [o for o in b.objects if o.name in hung or o.name.endswith("_beo")]:
        b.objects.remove(o)
        bpy.data.objects.remove(o)
    b.swinging = []
    return b


def foot(b):
    return FORE[:3, :3] @ b.hull.pole


def basket_at(b, side=1):
    """Middle of the bottom of the basket, in the frame of the boat. side: 1 over the port gunwale."""
    return foot(b) + [side * 1.15, -0.55, HIGH]


def hang_basket(b, side=1, samples=("pineapple", "pumpkin")):
    """The pole bends under a man-sized basket. Returns the middle of its bottom, in the frame of the boat."""
    s, p, c = b.scene, foot(b), basket_at(b, side)
    knot = c + [0, 0, KNOT]
    out = c - p
    way = lambda k, z: p + [out[0] * k, out[1] * k, z]
    top = knot[2] - p[2]
    P = np.array([way(0, -0.35), way(0.02, 0.9), way(0.12, 1.9), way(0.36, top - 0.12), way(0.68, top + 0.20), way(1.0, top + 0.10)])
    g = Geo()
    timber.bamboo_pole(g, P, 0.048, 0.026, mat=0, seed=4)
    timber.rope(g, [P[-1] + [0, 0, 0.02], knot], 0.010, mat=1)
    for k in range(4):
        th = np.linspace(0, 2 * np.pi, 13)
        timber.rope(g, np.stack([0.036 * np.cos(th), 0.036 * np.sin(th), 0 * th + 0.018 * k - 0.02], 1) + P[-1], 0.008, mat=1)
    for a in np.radians((38, 142, 218, 322)):
        timber.rope(g, [knot, c + [R * np.cos(a), R * np.sin(a), H]], 0.009, mat=1)
    b._own("bent pole", bl.mesh("bent pole", g, s.kit.list(("bamboo", "rope"))))
    b._own("big basket", s.mesh(f"basket {R} {H}", lambda: goods.basket(R, H), ["basket"], (goods,)), xform(None, c))
    for j, kind in enumerate(samples):
        q = way(0.10 + 0.05 * j, 1.75 - 0.55 * j) + [0.10 * (-1) ** j, -0.05, 0]
        b.swinging.append((b._own(f"extra{j}", s.sample(kind, j)), q, np.eye(3), 0.9, 1.3 * j))
    b.top = max(b.top, P[:, 2].max())
    return c


def sign(b, c, yaw, price, name="price", drop=0.0, back=None):
    """Carton with a price on the front of the basket; yaw: which way that front looks, in degrees."""
    w, h = 0.60, 0.28
    g = Geo()
    V, T, Q = box(w, 0.008, h)
    g.add(V, T, Q, mat=0)
    g.add(mat=1, **_plate(w - 0.004, h - 0.004, -0.0046))
    for x in (-0.24, 0.24):
        timber.rope(g, [[x, -0.006, h / 2 - 0.03], [x * 0.95, 0.03, h / 2 + 0.10]], 0.004, mat=2)
    card = bl.material("carton", lambda n: n.out(n.principled(Base_Color=(0.42, 0.27, 0.13, 1), Roughness=0.9)))
    mats = [card, picture(f"price {price}", cardboard(price)), b.kit["rope"]]
    A = rot((0, 0, 1), np.radians(yaw))
    M = xform(A @ rot((1, 0, 0), 0.10) @ rot((0, 1, 0), 0.05), c + A @ [0, -R - 0.03, H - 0.17 - drop])
    if back:  # written on the other side, to be read when the card has turned
        q = _plate(w - 0.004, h - 0.004, -0.0046)
        q["V"] = q["V"] * [-1, -1, 1]
        g.add(mat=3, **q)
        mats.append(picture(f"price {back}", cardboard(back, seed=5)))
    return b._own(name, bl.mesh(name, g, mats, smooth=False), M)


# ---------------------------------------------------------------- the shorts
def shorts(b, middle, yaw=0.0, k=1.0):
    """Flowered shorts that dry on a line: hung at their waistband from `middle`, seen from the front at yaw 0."""
    g = Geo()
    n, m = 44, 26
    a = np.arange(n) * 2 * np.pi / n
    v = np.linspace(0, 1, m)
    for side in (-1, 1):
        x1 = side * (0.205 + 0.095 * v + 0.012 * np.sin(5 * v + side))
        x0 = side * np.where(v < 0.52, -0.004, 0.012 + 0.10 * (v - 0.52))
        z = -0.46 * v
        mid, half = (x0 + x1) / 2, np.abs(x1 - x0) / 2
        X = mid[:, None] + half[:, None] * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.75
        deep = 0.020 + 0.045 * v[:, None]
        Y = deep * np.sin(a) + 0.013 * v[:, None] * np.sin(X * 38 + side) + 0.05 * v[:, None] ** 2
        Z = z[:, None] + 0.010 * np.sin(X * 22) * v[:, None]
        V = np.stack([X, Y, Z], -1).reshape(-1, 3) * k
        show = np.column_stack([V[:, 0], V[:, 2], 0 * V[:, 0]])
        g.add(V, quads=grid_quads(m, n), mat=0, rest=V, print=show, edge=np.repeat((1 - v) * 0.46 * k, n), uvw=V)
    band = np.linspace(0, 2 * np.pi, 160)
    P = np.stack([0.208 * np.cos(band), 0.024 * np.sin(band) + 0.004 * np.sin(band * 40), 0 * band - 0.012], 1) * k
    V, T, Q = tube(P, np.array([[0.004, 0.017]]) * k, 8, ref=(0, 0, 1))
    g.add(V, T, Q, mat=1, rest=V, print=V, edge=1.0, uvw=V)
    for x in (-0.15, 0.15):
        V, T, Q = box(0.014, 0.05, 0.07, (x * k, 0, 0.012))
        g.add(V, T, Q, mat=2, uvw=V)
    print_ = ("floral", dict(petals=((0.78, 0.60, 0.05), (0.80, 0.05, 0.10)), leaf=(0.02, 0.22, 0.12), size=3.4, heart=(0.85, 0.80, 0.60)))
    cloth = fabrics.fabric("cotton", (0.03, 0.20, 0.52), pattern=print_, flat=True)
    mats = [cloth, fabrics.fabric("cotton", (0.55, 0.54, 0.50), flat=True), b.kit["red"]]
    return b._own("shorts", bl.mesh("shorts", g, mats), xform(rot((0, 0, 1), np.radians(yaw)), middle))


def line(b, a, c, posts=(0.0, 0.0)):
    """A washing line between two bamboo posts that stand on the planks at heights posts."""
    g = Geo()
    a, c = np.array(a, float), np.array(c, float)
    timber.rope(g, timber.sag(a, c, 0.03), 0.004, mat=0)
    for p, z in zip((a, c), posts):
        timber.bamboo_pole(
            g, np.array([[p[0], p[1], z - 0.05], [p[0], p[1], (z + p[2]) / 2], [p[0], p[1], p[2] + 0.12]]), 0.02, 0.016, mat=1, seed=2
        )
    return b._own("line", bl.mesh("line", g, b.kit.list(("nylon", "bamboo"))))


# ---------------------------------------------------------------- the frond
def frond(b, at, L=2.3, seed=2):
    """A coconut frond tied to the pole at `at` by its stalk, tip down."""
    rng = np.random.default_rng(seed)
    g = Geo()
    s = np.linspace(0, 1, 16)
    e = 0.95 - 2.3 * s**0.75
    d = np.stack([-np.cos(e), -0.35 * np.cos(e), np.sin(e)], 1)
    M = np.concatenate([[[0, 0, 0]], np.cumsum(norm(d)[:-1] * L / 15, 0)])
    V, T, Q = tube(M, 0.020 * (1 - 0.8 * s), 6)
    g.add(V, T, Q, mat=0, rnd=0.2, tip=0.0)
    m = 84
    u = np.linspace(0.08, 1.0, m)
    c = np.stack([np.interp(u, s, M[:, j]) for j in range(3)], 1)
    tg = norm(np.stack([np.interp(u, s, norm(d)[:, j]) for j in range(3)], 1))
    sd = norm(np.cross(tg, [0.3, -1.0, 0.2]))
    up = np.cross(sd, tg)
    C, Wd, rn = [], [], []
    for sg in (-1, 1):
        l = 0.62 * np.sin(np.pi * (u * 0.82 + 0.12)) ** 0.7 * rng.uniform(0.85, 1.1, m)
        dr = norm(sd * sg + tg * 0.75 + up * rng.normal(0, 0.10, m)[:, None])
        sag = np.array([0, 0, 1.0]) * (l * (0.18 + 0.2 * rng.uniform(0, 1, m)))[:, None]
        C.append(np.stack([c, c + dr * (l * 0.5)[:, None], c + dr * l[:, None] - sag], 1))
        wv = norm(tg * 0.8 - up * 0.3)
        Wd.append(np.stack([wv * 0.011, wv * 0.019, wv * 0.003], 1))
        rn.append(rng.uniform(0, 0.55, m))
    C, Wd, rn = map(np.concatenate, (C, Wd, rn))
    V, Q = multi_ribbons(C, Wd)
    g.add(V, quads=Q, mat=0, rnd=np.repeat(rn, 6), tip=np.tile([0, 0, 0.4, 0.4, 0.9, 0.9], len(C)))
    leaf = materials.leaf("cut frond", ((0.075, 0.165, 0.028), (0.135, 0.235, 0.045)))
    b.top = max(b.top, at[2] + 0.4)
    o = b._own("frond", bl.mesh("frond", g, [leaf]))
    b.swinging.append((o, np.asarray(at, float), np.eye(3), 1.4, 0.5))
    return o


def frond_pole(b, height=4.6, seed=3):
    """A pole with nothing on it but a palm frond: the boat itself is for sale."""
    p, g = foot(b), Geo()
    P = np.array([p + [0, 0, -0.3], p + [0.05, 0, height * 0.5], p + [0.22, -0.10, height]])
    timber.bamboo_pole(g, P, 0.036, 0.020, mat=0, seed=seed)
    b._own("frond pole", bl.mesh("frond pole", g, b.kit.list(("bamboo",))))
    b.top = max(b.top, P[-1, 2] + 0.3)
    return frond(b, P[-1] - [0.02, 0.0, 0.08])
