"""The duet of the source clip on a floating stage at the market: chú Ba dances, Tâm laughs. Same seconds, moves and framing as the source.

    python duet.py --at 4.6,8,17.6 --out look/              single pictures
    python duet.py --out frames/ --part 1/3                 every third picture of the whole test, for one of three processes
    python join.py frames/ source.mp4 out.mp4               film with the sound of the source, and beside it

Pictures that are already there are kept."""

import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("OIDN_QUALITY", "5")
sys.path[:0] = [os.path.join(HERE, "../../styles/realistic/blender"), HERE]
import moves
import numpy as np
from PIL import Image
from realkit import Scene, bl
from realkit.delta import timber
from realkit.delta.bank import River
from realkit.delta.market import WIND, river_front
from realkit.geo import Geo, box, rot
from realkit.people import cast

FPS = 30
FLOOR = 0.50  # of the stage over the water
FAR = 6.0  # metres from the camera to the two
BLACK = (0.022, 0.022, 0.026)


def stage(s, x0=-3.6, x1=3.6, y0=-1.0, y1=1.9):
    """A floor of planks on beams and tyres, floating."""
    rng = np.random.default_rng(4)
    g = Geo()
    y = y0
    while y < y1:
        w = rng.uniform(0.19, 0.25)
        timber.board(g, (0, y + w / 2, FLOOR - 0.02 - rng.uniform(0, 0.003)), x1 - x0 + rng.uniform(-0.06, 0.06), w - 0.008, 0.04, 0)
        y += w
    for y in (y0 + 0.05, (y0 + y1) / 2, y1 - 0.05):
        timber.beam(g, (x0, y, FLOOR - 0.11), (x1, y, FLOOR - 0.11), 0.12, 0.14, 1)
    for x in np.arange(x0 + 0.5, x1, 0.9):
        timber.tyre(g, (x, y0 - 0.06, FLOOR - 0.36), mat=2)
    V, T, Q = box(x1 - x0 - 0.3, y1 - y0 - 0.3, 0.42, (0, (y0 + y1) / 2, FLOOR - 0.38))
    g.add(V, T, Q, mat=3, uvw=V)
    bl.obj("stage", bl.mesh("stage", g, s.kit.list(("deck", "trim", "tyre", "dark")), smooth=False))


def microphone(s):
    """Along x, its head towards the thumb; the middle of the hand is at 0."""
    g = Geo()
    timber.lathe(g, [(0.0, -0.125), (0.0105, -0.125), (0.0120, -0.115), (0.0135, 0.0), (0.0175, 0.066), (0.0185, 0.074)], 0, 28)
    timber.lathe(g, [(0.0225, 0.074), (0.0235, 0.077), (0.0235, 0.083), (0.0225, 0.086)], 2, 28)
    a = np.linspace(-0.95, np.pi / 2, 14)
    timber.lathe(g, np.stack([0.0245 * np.cos(a), moves.GRASP + 0.0245 * np.sin(a)], 1), 1, 28)
    m = bl.mesh("microphone", g, s.kit.list(("dark", "metal", "alu")))
    X = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", X)
    m.vertices.foreach_set("co", (X.reshape(-1, 3) @ rot((0, 1, 0), np.pi / 2).T).astype(np.float32).ravel())
    m.update()
    return m


def black():
    """The clothes of chú Ba with a black blouse. Of cotton: black silk looks like leather in this sun."""
    out = []
    for kind, o in cast.CAST["chu-ba"]["clothes"]:
        out.append((kind, dict(o, fabric="cotton", colour=BLACK) if kind in ("shirt", "trousers") else o))
    return out


def make():
    s = Scene(sky="hazy", seconds=moves.SECONDS, fps=FPS, wind=WIND, size=(1040, 664), blur=True, exposure=0.90)
    river = River()
    s.ground("mud", height=river.height, grass=0).water("river")
    a = s.boat("ghe-awning", (-1.5, 6.4), 84, "pineapple", 0.62, None, "CT - 03609", "grey", load=0.55, seed=0)
    a.pole(["pineapple"] * 4, height=5.2, lean=(0.07, -0.03))
    s.boat(
        "ghe-open", (7.6, 15.5), 62, ["pumpkin", "potato"], 0.95, ["pumpkin", "potato", "pumpkin"], "VL - 11043", "pale", load=0.55, seed=1
    )
    s.boat("ghe-house", (-9.5, 20.0), 40, "watermelon", 0.8, ["watermelon"] * 3, "CT - 08827", "dark", seed=2)
    s.boat("ghe-house", (3.0, 34.0), 20, "coconut", 0.8, ["coconut"] * 5, "ST - 03378", "blue", seed=3)
    river_front(s, river)
    stage(s)
    ba = s.person("chu-ba", clothes=black())
    tam = s.person("tam")
    m = [moves.perform(p.sk, who, floor=FLOOR) for who, p in enumerate((ba, tam))]
    f = [moves.face(m[who], who, m[1 - who]) for who in (0, 1)]
    mic = microphone(s)
    for who, p in enumerate((ba, tam)):
        for side in dict.fromkeys(h[2] for h in moves.HOLD[who]):
            p.hold(mic, side, at=(0.0, 0.0, 0.010))
        p.act(m[who], f[who], floor=FLOOR)
        pass_on(p, who)
    mid = np.mean([q.P[:, 0, 0] for q in m], 0)
    high = np.mean([q.P[:, q.sk.index[f"upperarm_{x}"], 2] for q in m for x in "lr"], 0)
    aspect = s.size[0] / s.size[1]

    def camera(t):
        x, z, width = moves.camera(t)
        c = np.array([np.interp(t, m[0].t, mid) + x, 0.0, np.interp(t, m[0].t, high) + z])
        return c + [0, -FAR, 0.0], c, float(np.degrees(2 * np.arctan(width / aspect / 2 / FAR)))

    s.lamp((-2.6, -4.5, 2.6), (-0.6, 0.0, 1.9), 0.38, size=1.6)
    s.camera(move=camera)
    s.duet = (ba, tam)
    return s


def pass_on(p, who):
    """Only the hand that holds the microphone at the moment shows it."""
    hide_when(
        p, {o: (lambda t, hand=hand: not any(a <= t < b and side == hand for a, b, side in moves.HOLD[who])) for o, _, hand, *_ in p.held}
    )


def hide_when(p, rules):
    """Things of a person that are not always there: {object: function second -> gone?}."""
    show, visible, now = p.show, p.visible, [0.0]

    def hide():
        for o, gone in rules.items():
            o.hide_render = o.hide_render or gone(now[0])

    def shown(second, blur=False):
        now[0] = second
        for o in rules:
            o.hide_render = False
        out = show(second, blur)
        hide()
        return out

    def seen(yes):
        out = visible(yes)
        hide()
        return out

    p.show, p.visible = shown, seen


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--at")
    a.add_argument("--out", default="look")
    a.add_argument("--scale", type=float, default=0.5)
    a.add_argument("--spp", type=int, default=10)
    a.add_argument("--part", default="1/1")
    a.add_argument("--face", type=int, help="look at the face of 0 (chú Ba) or 1 (Tâm) from near by")
    a = a.parse_args()
    t0 = time.time()
    s = make()
    if a.face is not None:
        m = s.duet[a.face].motion
        eyes = m.eyes()

        def near(t):
            c = np.array([np.interp(t, m.t, eyes[:, k]) for k in range(3)]) - [0, 0, 0.03]
            return c + [0, -2.5, 0.0], c, 11.0

        s.size = (600, 600)
        s.camera(move=near)
    print(f"built in {time.time() - t0:.0f} s", flush=True)
    os.makedirs(a.out, exist_ok=True)
    k, n = map(int, a.part.split("/"))
    count = int(moves.SECONDS * FPS)
    every = [*range(0, count, 2)][k - 1 :: n] + [*range(1, count, 2)][k - 1 :: n]  # first a film of 15 pictures a second, then the rest
    times = [(f"{float(v):05.2f}", float(v)) for v in a.at.split(",")] if a.at else [(f"{i:05d}", i / FPS) for i in every]
    for name, t in times:
        out = f"{a.out}/{name}.png"
        if a.at or not os.path.exists(out):
            t0 = time.time()
            Image.fromarray(s.picture(t, a.scale, a.spp)).save(f"{out}.tmp", "PNG", compress_level=1)
            os.replace(f"{out}.tmp", out)
            print(f"{out}: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
