"""Looks for the faults that showed up at full size in finished clips, before the long render. docs/CHECKLIST.md says what to look for.

    python check.py SCENE.py                              measures only, about a minute: hands, boats
    python check.py SCENE.py --at 0,1.2,3 --out check/    also full-size pictures with every face and hand cut out: check/sheet.jpg

Measured: hands that do not arrive where they were sent, hands in the own body, in somebody else's or in the side of a boat, boats that run
into each other; in the pictures: faces that are dark, small, cut off by the edge or below the subtitles, hands below the subtitles. What it cannot see, such as
fingers that go through a phone, a pinched elbow or a leaf in a boat, is for the eye: look at the sheet."""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("OIDN_QUALITY", "5")
sys.path.insert(0, HERE)
import numpy as np

TIPS = ("index_03", "middle_03", "ring_03", "thumb_03", "middle_01")
BUTTONS, WORDS = 130 / 1080, (0.72, 0.80)  # TikTok: buttons at the right edge; subtitles lie in this band, its own words below
DARK = 62  # brightness of the skin, 0 to 255; darker faces are lost on a phone
SMALL = 0.06  # of the height of the picture: below, a mood is hard to read


def surface(p):
    """The body of a person below the clothes, without the arms, as shown now, in the world. Clothes would not do: they give way to a hand.
    Returns (tree, faces at the shoulders, where inside and outside mean nothing)."""
    from mathutils.bvhtree import BVHTree
    from realkit.people import body, rig

    if not hasattr(p, "torso"):
        V, arm, F = p.sk.V[: body.SKIN], p.tailor.arm[: body.SKIN], body.base()["F"]["body"]
        F = F[(arm[F] < 0.02).all(1)]
        ids, F = body.compact(F)
        n = np.bincount(F.ravel(), minlength=len(ids))  # faces around each vertex
        p.torso = (
            rig.Skin(V[ids], p.sk.weights[ids]),
            F.tolist(),
            set(np.flatnonzero((n[F] < 4).any(1) & (arm[ids][F] > 1e-4).any(1)).tolist()),
        )
    skin, F, edge = p.torso
    k = p.frames[p.now]
    return BVHTree.FromPolygons(p._world(skin.at(*p.sk.transforms(p.P[k], p.motion.R[k]))).tolist(), F), edge


def hands(p):
    """Points of both hands as shown now, in the world: {"l": (n, 3), "r": (n, 3)}."""
    P = p.P[p.frames[p.now]]
    return {s: p._world(np.array([P[p.sk.index[f"{k}_{s}"]] for k in TIPS])) for s in "lr"}


def inside(body, X):
    """How deep the deepest of the points X lies in a body of surface(), in metres; 0 outside."""
    (tree, edge), deep = body, 0.0
    for x in X.tolist():
        at, n, face, d = tree.find_nearest(x, 0.10)
        if at is not None and face not in edge and (np.array(x) - at) @ np.array(n) < 0:
            deep = max(deep, d)
    return deep


def in_wall(b, X):
    """How deep the points X lie in the side of a boat, in metres. The planks are about 5 cm thick."""
    q = (X - b.M[:3, 3]) @ b.M[:3, :3]
    h = b.hull.h
    on = (np.abs(q[:, 1]) < 0.47 * b.L) & (q[:, 2] < h.sheer(-q[:, 1] / b.L + 0.5)) & (q[:, 2] > 0)
    into = np.abs(q[:, 0]) - h.width(-q[:, 1], q[:, 2])
    return float(np.where(on & (into > 0) & (into < 0.06), np.minimum(into, 0.06 - into) + 0.01, 0).max())


def measure(s, step=0.2):
    """Faults that need no picture: [(who, what, second, metres)], the worst moment of each."""
    from realkit.delta import craft

    found = {}

    def note(who, what, t, size):
        if size > found.get((who, what), (0, 0))[1]:
            found[who, what] = (round(float(t), 2), round(float(size), 3))

    near = [p for p in s.people if p.detail]
    for p in near:
        for side, t, off in p.motion.misses():
            note(p.name, f"{'left' if side == 'l' else 'right'} hand is not where it should be", t, off)
    for t in np.arange(0, s.seconds, step):
        for q in [*s.boats, *s.rafts]:
            q.drift(t)
        bodies = {p.name: surface(p.show(t)) for p in near}
        for p in near:
            for side, X in hands(p).items():
                hand = f"{'left' if side == 'l' else 'right'} hand"
                for other, torso in bodies.items():
                    if (d := inside(torso, X)) > 0.003:
                        note(p.name, f"{hand} is in the {'own body' if other == p.name else other}", t, d)
                for b in s.boats:
                    if np.hypot(*(b.M[:2, 3] - X[0, :2])) < 0.6 * b.L and (d := in_wall(b, X)) > 0.015:
                        note(p.name, f"{hand} is in the side of {b.name}", t, d)
    for a, b, t, d in craft.clashes(s.boats, np.linspace(0, s.seconds, 8)):
        note(a, f"runs into {b}", t, d)
    return [(who, what, *v) for (who, what), v in found.items()]


def cut_outs(s, t, im):
    """Every face and hand of the people near the camera in a finished picture: [(label, box, note)], the largest first."""
    H, W = im.shape[:2]
    p0, _, _, _, R, f = s._view(t, W, H)
    out = []

    def box(X, room):
        c = (X - p0) @ R.T
        if (c[:, 2] < 0.05).any():
            return None
        x, y = W / 2 + f * c[:, 0] / c[:, 2], H / 2 - f * c[:, 1] / c[:, 2]
        r = max(np.ptp(x), np.ptp(y)) / 2 * room
        cx, cy = (x.min() + x.max()) / 2, (y.min() + y.max()) / 2
        return tuple(int(v) for v in (cx - r, cy - r, cx + r, cy + r))

    for p in (p for p in s.people if p.detail):
        q = box(p.crown(), 1.35)
        if q and q[2] > 0 and q[0] < W and q[3] > 0 and q[1] < H:
            high = (q[3] - q[1]) / 1.35 / H
            notes = []
            if min(q[0], q[1], W - q[2], H - q[3]) < -0.2 * (q[2] - q[0]):
                notes.append("cut off by the edge")
            mid = (q[1] + q[3]) / 2 / H
            if high >= SMALL and WORDS[0] - 0.4 * high < mid < WORDS[1] + 0.3 * high:
                notes.append("below the subtitles")
            if (q[0] + q[2]) / 2 > W * (1 - BUTTONS) and 0.4 < mid < 0.85:
                notes.append("below the buttons of TikTok")
            face = box(
                p.eyes(t) + np.array([[-0.035, -0.07], [0.035, 0.0]]) @ R[:2], 1.0
            )  # from the eyes to the mouth, as the camera sees it
            skin = im[max(face[1], 0) : max(face[3], 0), max(face[0], 0) : max(face[2], 0)] if face else im[:0]
            if skin.size:
                light = float(np.median(skin @ [0.2126, 0.7152, 0.0722]))
                notes += [f"dark: {light:.0f}"] if light < DARK else []
            if high < SMALL:
                notes.append("small")
            out.append((f"{p.name} face", q, ", ".join(notes)))
        for side, X in hands(p).items():
            q = box(X, 2.4)
            if q and q[2] > 0 and q[0] < W and q[3] > 0 and q[1] < H and q[2] - q[0] > 24:
                hidden = WORDS[0] < (q[1] + q[3]) / 2 / H < WORDS[1]
                out.append(
                    (f"{p.name} {'left' if side == 'l' else 'right'} hand", q, "below the subtitles, if it matters" if hidden else "")
                )
    return sorted(out, key=lambda v: v[1][0] - v[1][2])


def sheet(rows, tile=300, most=8):
    """One picture: a row for each second with the whole frame and its faces and hands enlarged."""
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(17)
    h = 2 * (tile + 26)
    w = max(int(im.shape[1] * h / im.shape[0]) for _, im, _ in rows)
    o = Image.new("RGB", (w + 12 + most // 2 * (tile + 6), len(rows) * (h + 10)), (18, 18, 20))
    d = ImageDraw.Draw(o)
    for i, (t, im, cuts) in enumerate(rows):
        y = i * (h + 10)
        full = Image.fromarray(im)
        o.paste(full.resize((int(full.width * h / full.height), h), Image.LANCZOS), (0, y))
        d.text((8, y + 6), f"{t:.2f} s", font=font, fill=(255, 230, 120))
        for k, (label, box, note) in enumerate(cuts[:most]):
            x, v = w + 12 + k % (most // 2) * (tile + 6), y + k // (most // 2) * (tile + 26)
            o.paste(full.crop(box).resize((tile, tile), Image.LANCZOS), (x, v))
            d.text(
                (x + 3, v + tile + 2), f"{label}{': ' + note if note else ''}", font=font, fill=(255, 150, 120) if note else (225, 225, 225)
            )
    return o


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("scene")
    a.add_argument("--at", help="seconds to look at, such as 0,1.2,3")
    a.add_argument("--out", default="check")
    a.add_argument("--scale", type=float, default=1.0)
    a.add_argument("--spp", type=int, default=8)
    a = a.parse_args()
    from PIL import Image
    from render import load

    s = load(a.scene)
    faults = measure(s)
    for who, what, t, size in faults:
        print(f"LOOK {t:5.2f} s  {who}: {what} ({100 * size:.1f} cm)", flush=True)
    print(f"measured: {len(faults)} places to look at", flush=True)
    if a.at:
        os.makedirs(a.out, exist_ok=True)
        rows = []
        for t in map(float, a.at.split(",")):
            im = s.picture(t, a.scale, a.spp)
            Image.fromarray(im).save(f"{a.out}/{t:05.2f}.png", compress_level=1)
            rows.append((t, im, cut_outs(s, t, im)))
            for label, _, note in rows[-1][2]:
                if note:
                    print(f"LOOK {t:5.2f} s  {label}: {note}", flush=True)
        sheet(rows).save(f"{a.out}/sheet.jpg", quality=92)
        print(f"{a.out}/sheet.jpg", flush=True)


if __name__ == "__main__":
    main()
