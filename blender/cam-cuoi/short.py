"""Scenes 6 and 7 as an upright film of 26 seconds: the duet of duet.py with an egret, a slipper that flies off, and an ending of our own.

    python short.py --at 2,8.3,12,17,22,25.6 --out look/    single pictures
    python short.py --out frames/                           every second picture of 30 a second, shot after shot
    python short.py --all --size 1080x1920 --spp 24 ...     the sharp one
    python edit.py frames/ source.mp4 out.mp4               words, zooms and sound

Up to second 23 both people do exactly what they do in the source. Pictures that are already there are kept."""

import argparse
import copy
import os
import time

import arms
import duet
import egret
import moves
import numpy as np
import things
from PIL import Image
from realkit import Scene
from realkit.delta.bank import River
from realkit.delta.market import WIND, river_front
from realkit.geo import smooth
from realkit.people import body, motion, rig
from realkit.people.rig import ARM, LEG, T, Z, blend, mv, norm, turn, yaw_of
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.spatial.transform import Rotation

SECONDS = 26.4
FPS = duet.FPS
FLOOR = duet.FLOOR
OFF = 8.17  # the kick throws the slipper
DRIFT = (20.35, 26.6, (-1.42, -1.42), (1.35, -1.50), 1.0)  # and this is when and where it comes back
# the laugh after the song: second of every "ha" and how loud it is, measured in the recording that edit.py lays under it
HA = [
    (23.16, 0.9),
    (23.44, 0.9),
    (23.74, 0.75),
    (24.03, 0.7),
    (24.30, 0.6),
    (24.57, 0.3),
    (25.17, 1.0),
    (25.46, 1.0),
    (25.76, 0.9),
    (26.04, 0.8),
    (26.33, 0.7),
]
BREATH = (24.78, 25.08)  # between the two bursts he draws breath
# first second, camera: place, target, width of the picture in metres at the two people
SHOTS = [
    (0.0, (0.05, -8.0, 1.50), (-0.12, 0.0, 1.32), 2.08),
    (0.73, (0.05, -8.0, 1.50), (-0.12, 0.0, 1.32), 2.08),
    (6.93, (-0.15, -8.0, 1.90), (-0.12, 0.0, 0.98), 2.26),
    (16.4, (-0.45, -7.9, 1.80), (-0.10, 0.0, 0.86), 2.16),
]


def make(size=(1080, 1920)):
    s = Scene(sky="hazy", seconds=SECONDS, fps=FPS, wind=WIND, size=size, blur=True, exposure=0.90)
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
    duet.stage(s)
    top = things.banner(s, ("HỘI THI SONG CA NOEL", "CHỢ NỔI CÁI RĂNG"), -1.36, 1.10, 2.5, 2.38, 0.56, FLOOR)
    things.star((-1.42, 2.47, top + 0.05))
    things.star((1.16, 2.47, top + 0.05))
    things.post(s, (0.11, 1.62), FLOOR, 1.16)

    ba = s.person("chu-ba", clothes=clothes())
    tam = s.person("tam")
    m = performances([ba.sk, tam.sk])
    f = [moves.face(m[who], who, m[1 - who]) for who in (0, 1)]
    s.egret = egret.Egret(s, (0.11, 1.62), 24, 1.16).act(bird(m[0]))
    faces(m, f)
    mic = duet.microphone(s)
    for who, p in enumerate((ba, tam)):
        for side in dict.fromkeys(h[2] for h in moves.HOLD[who]):
            p.hold(mic, side, at=(0.0, 0.0, 0.010))
        duet.pass_on(p, who)
    s.slipper = things.Slipper(s, ba, m[0], OFF, (-0.75, -1.5, 7.2), ((0.75, 0.2, 0.6), 2.3), DRIFT)
    duet.hide_when(ba, {o: (lambda t: t >= OFF) for o in s.slipper.worn})
    s.lamp((-2.6, -4.5, 2.6), (-0.6, 0.0, 1.9), 0.38, size=1.6)
    s.duet, s.parts, s.now = (ba, tam), (m, f), None
    return s


def performances(skeletons, arms_=True):
    """The motions of both people for the whole film. arms_: with the arms kept out of the trunk."""
    m = [moves.perform(sk, who, floor=FLOOR, seconds=SECONDS) for who, sk in enumerate(skeletons)]
    for q in m:
        stand_firm(q)
    look_again(m[0])
    collapse(m[1])
    for q in m:
        toes_up(q)
    if arms_:
        for who, q in enumerate(m):
            arms.clear(q, who, [x[0] for x in SHOTS] + [SECONDS + 1])
    return m


def clothes():
    """Chú Ba in black, on white slippers with blue straps: dark ones cannot be seen on the river."""
    return [(k, dict(o, colour=(0.78, 0.76, 0.68), strap=(0.02, 0.13, 0.55)) if k == "sandals" else o) for k, o in duet.black()]


def shot(t):
    return max(k for k, q in enumerate(SHOTS) if t >= q[0] - 1e-6)


def from_here(m, second):
    """This motion as if it began at that second: until then the first pose is held. At a cut both people jump into another pose, and
    without this their clothes would fly for half a second."""
    out = copy.copy(m)
    k = _at(m, second)
    for name in ("root", "R", "gaze"):
        x = getattr(m, name).copy()
        x[:k] = x[k]
        setattr(out, name, x)
    return out


def aim(s, t):
    """The camera and the performance of the shot at second t; the camera stands still, so that what does not move is drawn once."""
    k = shot(t)
    start, at, to, width = SHOTS[k]
    if k != s.now:
        for p, m, f in zip(s.duet, *s.parts):
            p.act(from_here(m, start + 1 / FPS if k else 0.0), f, floor=FLOOR)
        s.now = k
    far = np.linalg.norm(np.subtract(to, at))
    s.camera(at, to, float(np.degrees(2 * np.arctan(width * s.size[1] / s.size[0] / 2 / far))))
    return k


# ---------------------------------------------------------------- the seconds after the source
def _at(m, second):
    return int(np.argmin(np.abs(m.t - second)))


def _keep_feet(m, sides, k, w):
    """The feet stay where they are at step k, while w is 1."""
    P = m.P
    for s in sides:
        foot, ball = (m.sk.index[b] for b in LEG[s][2:])
        place, R = P[k, foot].copy(), {b: m.R[k, b].copy() for b in (foot, ball)}
        m.ik(LEG[s], place, w=w)
        for b in (foot, ball):
            m.R[:, b] = blend(m.R[:, b], np.broadcast_to(R[b], m.R[:, b].shape), w)


def stand_firm(m, cut=16.4, until=17.35):
    """From the last cut on the source does not show the feet, and moves.py slides them in half a second into their new place. Here they
    are in the picture: they stand there from the start."""
    on = ((m.t >= cut - 1e-6) & (m.t < until)).astype(float)
    _keep_feet(m, "lr", _at(m, until), on)


def toes_up(m, steps=np.radians(np.arange(0, 41, 1.0))):
    """No toes under the deck. The lift often points a standing foot down as one stiff piece: bend the toes up at the ball of the foot
    until they lie on the deck, and raise the ankle by the little that is left. Everything else stays exactly as it is, because the
    clothes would fall another way."""
    sk = m.sk
    W = sk.weights[: body.SKIN]
    W = np.asarray(W.todense()) if hasattr(W, "todense") else np.asarray(W)
    A, s = sk.transforms(m.P[0], m.R[0])
    skin = rig.Skin(sk.V[: body.SKIN], sk.weights[: body.SKIN]).at(A, s)
    cuts = np.searchsorted(m.t, [q[0] - 1e-6 for q in SHOTS[1:]])
    each = lambda f, v: np.concatenate([f(x) for x in np.split(v, cuts)])  # nothing is smoothed over a cut
    wide = lambda v, k: maximum_filter1d(v, int(2 * k * motion.HZ), mode="nearest")
    soft = lambda v, k: each(lambda x: gaussian_filter1d(wide(x, k), k * motion.HZ, mode="nearest"), v)
    for side in "lr":
        foot, ball = (sk.index[b] for b in LEG[side][2:])
        P = m.P
        floor = m.floor(P[:, ball, 0], P[:, ball, 1])
        V = {}
        for b in (foot, ball):  # the lowest points of the resting foot, turned as its bone is
            v = skin[W[:, b] > 0.8]
            v = v[np.argsort(v[:, 2])[:250]]
            V[b] = np.einsum("tij,vj->tvi", m.R[:, b], (v - P[0, b]) @ m.R[0, b])
        axis = np.cross(norm((P[:, ball] - P[:, foot]) * [1, 1, 0]), Z)
        z, x = V[ball][..., 2], np.cross(axis[:, None], V[ball])[..., 2]  # a point turned by a round the axis is z cos a + x sin a high
        low = lambda a: (z * np.cos(a) + x * np.sin(a)).min(1) + P[:, ball, 2] - floor
        fine = np.stack([low(a) for a in steps], 1) > -0.002
        a = soft(np.where(fine.any(1), steps[fine.argmax(1)], steps[-1]), 0.04)
        sunk = np.maximum(-np.minimum(low(a[:, None]), V[foot][..., 2].min(1) + P[:, foot, 2] - floor), 0)
        raised = soft(sunk, 0.03)
        depth = each(lambda x: np.full(len(x), x.max()), -low(0.0))  # the worst of the shot
        as_it_was = (depth < 0.01) | (a < 1e-3) & (raised < 1e-4)
        R = m.R[as_it_was].copy()
        m.rot(LEG[side][3], turn(axis, a))
        m.ik(LEG[side], P[:, foot] + Z * raised[:, None])
        m.R[as_it_was] = R


def look_again(m, pose=8.42):
    """Chú Ba looks down at his feet, sees the bare one, and takes the pose of the egret from the dance again."""
    t, sk = m.t, m.sk
    k, q = _at(m, 23.0), _at(m, pose)
    w = smooth(24.25, 24.85, t)
    P = m.P
    left, bare = sk.index["foot_l"], sk.index["ball_r"]
    m.look(P[k, bare] + [0, 0, 0.02], 23.45, 24.3, body=0.30, eyes=0.35, ease=0.30)
    wave = q + np.round(10 * np.sin(2 * np.pi * 0.55 * (t - 24.8))).astype(int)  # it is not a frozen pose
    root, R = m.root[wave].copy(), m.R[wave].copy()
    root[:, :2] += P[k, left, :2] - P[q, left, :2]
    other = motion.Motion(sk, t, root, R, FLOOR)
    arms = {b: (_on_chest(m, b), _on_chest(other, b)) for s in "lr" for b in _limb(sk, s)}
    m.mix(other, w)
    for b, (x, y) in arms.items():
        m.R[:, sk.index[b]] = m.bone("spine_03") @ _along(x, y, w)
    m.lean(np.exp(-(((t - 24.45) / 0.22) ** 2)), pitch=0.10)
    _keep_feet(m, "l", k, smooth(23.0, 23.05, t))
    shoulder = m.P[:, sk.index["upperarm_r"]]
    m.reach("r", shoulder + mv(turn(Z, yaw_of(m.bone("spine_03"))), np.array([-0.56, -0.10, 0.02])), 24.95, 99, palm=(0, 0, -1), ease=0.45)
    eye = np.array(SHOTS[-1][1])
    m.look(eye, 25.15, 99, body=0.0, eyes=0.35, ease=0.25)


def laugh(t):
    """Curves over the seconds t: 1 at every "ha", and 1 while he draws breath."""
    ha = np.max([v * np.where(t < q, np.exp(-(((t - q) / 0.045) ** 2)), np.exp(-(((t - q) / 0.10) ** 2))) for q, v in HA], 0)
    a, b = BREATH
    return ha, smooth(a, a + 0.18, t) * (1 - smooth(b, b + 0.10, t))


def collapse(m):
    """Tâm gives up: a burst, down on the heels with a hand on the belly, and the laugh goes on shaking him."""
    t, sk = m.t, m.sk
    k = _at(m, 23.0)
    I = sk.index
    P0 = m.P
    feet = P0[k, [I["foot_l"], I["foot_r"]]]
    yaw = float(yaw_of(m.bone("pelvis"))[k])
    ahead = turn(Z, yaw) @ np.array([0, -1.0, 0])
    middle = feet.mean(0) + ahead * 0.09
    low = motion.squat(sk, SECONDS, at=middle[:2], yaw=np.degrees(yaw), floor=FLOOR, lean=0.62)
    rel = {s: T(m.bone("spine_03"))[:, None] @ m.R[:, [I[b] for b in _limb(sk, s)]] for s in "lr"}
    own = {s: T(m.bone(f"hand_{s}"))[:, None] @ m.R[:, [I[b] for b in _limb(sk, s)[3:]]] for s in "lr"}
    chest = low.bone("spine_03")[:, None]
    low.R[:, [I[b] for b in _limb(sk, "l")]] = chest @ rel["l"]  # this hand stays on the belly
    low.R[:, [I[b] for b in _limb(sk, "r")[3:]]] = low.bone("hand_r")[:, None] @ own["r"]  # and this one keeps the microphone
    fall = smooth(23.30, 24.00, t)
    away = smooth(23.08, 23.60, t)  # the microphone leaves the mouth before the head goes down
    for b in _limb(sk, "r"):
        m.R[:, I[b]] = blend(m.R[:, I[b]], m.bone("spine_03") @ T(low.bone("spine_03")) @ low.R[:, I[b]], away)
    m.mix(low, fall)
    m.lean(np.exp(-(((t - 23.32) / 0.20) ** 2)), pitch=-0.30)  # first thrown back
    m.lean(np.exp(-(((t - 24.05) / 0.16) ** 2)), pitch=0.16)  # then folded over
    ha, breath = laugh(t)
    m.lean(ha - 0.25, pitch=0.11)
    m.lean(breath, pitch=-0.16)
    for s, x in (("l", 1), ("r", -1)):
        front = mv(m.bone("spine_03"), np.array([0, -1.0, 0]))
        m.rot(f"clavicle_{s}", turn(front, -x * (0.14 * ha + 0.16 * breath)))
    m.root[:, 2] += 0.014 * ha
    m.nod([q for q, _ in HA], size=[1.1 * v for _, v in HA], length=0.26)
    _keep_feet(m, "lr", k, smooth(23.0, 23.05, t))
    out = {s: turn(Z, yaw) @ np.array([x * 0.45, -0.9, 0.9]) for s, x in (("l", 1), ("r", -1))}
    P = m.P
    for s in "lr":  # knees apart, not together
        m.ik(LEG[s], P[:, I[f"foot_{s}"]], pole=out[s], w=fall)
    m.look(np.array([-0.45, 0.0, 2.0]), 24.95, 25.65, body=0.15, eyes=0.3, ease=0.25)  # one more look at him, and it starts again
    # the hand follows the belly
    P = m.P
    b = I["spine_02"]
    inside = m.R[k, b].T @ (P0[k, I["hand_l"]] - P0[k, b])
    R = m.bone("hand_l").copy()
    m.ik(ARM["l"], P[:, b] + mv(m.R[:, b], inside + np.array([0, -0.012, 0.0])), w=smooth(23.0, 23.3, t), soft=0.99)
    m.rot("hand_l", R @ T(m.bone("hand_l")))


def _on_chest(m, bone):
    return T(m.bone("spine_03")) @ m.bone(bone)


def _along(A, B, w):
    """From A to B the shortest way round. blend() would jump where they are half a turn apart."""
    a, b = Rotation.from_matrix(A), Rotation.from_matrix(B)
    way = (a.inv() * b).as_rotvec()
    for i in range(1, len(way)):  # at half a turn the axis can change its sign from one step to the next
        if way[i] @ way[i - 1] < 0:
            size = np.linalg.norm(way[i])
            way[i] *= (size - 2 * np.pi) / max(size, 1e-9)
    return (a * Rotation.from_rotvec(way * w[:, None])).as_matrix()


def _limb(sk, s):
    """Names of the bones of an arm: shoulder, upper arm, forearm, hand, fingers."""
    arm = [f"clavicle_{s}", *ARM[s]]
    fingers = [b for b in sk.index if b.endswith(f"_{s}") and b.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky")]
    return arm + fingers


def faces(m, f):
    """What the faces do besides the source: Tâm's eyes follow the slipper, then the big laugh; chú Ba stays innocent."""
    t = m[1].t
    a, b, p, q, _ = DRIFT
    u = ((t - a) / (b - a)).clip(0, 1)[:, None]
    way = np.concatenate([np.array(p) + (np.array(q) - p) * u, 0 * u], 1)
    m[1].look(way, 20.75, 23.05, body=0.0, eyes=0.86, ease=0.22)
    f[1].look(m[1].gaze)
    f[1].moods.append((dict(eyeBlink=-0.42, eyeWide=0.45, browOuterUp=0.45, browInnerUp=0.2), m[1].span(20.8, 23.0, 0.18)))
    ha, breath = laugh(t)
    f[1].feel(moves.BURST, 23.12, None, amount=1.0, ease=0.16)
    f[1].moods.append(
        (dict(jawOpen=0.55, mouthUpperUp=0.25, noseSneer=0.25), m[1].span(23.1, 99, 0.12) * (0.10 + 0.85 * ha + 0.55 * breath))
    )
    f[0].look(m[0].gaze)
    f[0].moods.append(
        (dict(browInnerUp=0.55, browOuterUp=0.55, eyeWide=0.40, eyeBlink=-0.15), m[0].span(23.75, 24.35, 0.15))
    )  # so that is where it went
    f[0].feel(moves.INNOCENT, 24.4, None, amount=1.0, ease=0.3)


def bird(ba):
    """What the egret does: it draws up a leg whenever chú Ba does, and keeps it up longer."""
    k = np.array([[0, 24], [2.0, 24], [2.5, -30], [4.6, -30], [5.0, 20], [6.9, 20], [7.3, -34], [9.9, -34], [10.35, -4], [13.0, -4], [13.4, 28],
                  [16.0, 28], [16.5, 40], [18.6, 40], [19.0, -2], [20.6, -2], [21.0, -40], [23.4, 14], [24.6, 14], [24.85, -34], [25.35, -34], [25.7, -4], [30, -4]])  # fmt: skip
    return egret.keys(
        dict(
            leg=[(7.86, 0), (8.22, 1), (13.0, 1), (13.7, 0), (24.35, 0), (24.8, 1)],
            yaw=[tuple(q) for q in k],
            pitch=[(20.7, 0), (21.0, -22), (23.3, -22), (23.7, 0)],
            tall=[
                (0, 0.35),
                (7.2, 0.35),
                (7.6, 0.75),
                (10.0, 0.75),
                (10.6, 0.5),
                (15.4, 0.5),
                (15.8, 0.95),
                (18.4, 0.95),
                (19.2, 0.4),
                (23.1, 0.4),
                (23.35, 1.0),
                (24.6, 0.9),
            ],
            roll=[(10.6, 0), (10.9, 14), (12.2, 14), (12.5, 0), (25.8, 0), (26.05, 12)],
            ruffle=[(15.5, 0), (15.7, 1), (16.2, 0.2), (23.1, 0), (23.3, 1), (24.2, 0.1)],
        )
    )


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--at")
    a.add_argument("--out", default="look")
    a.add_argument("--size", default="405x720")
    a.add_argument("--spp", type=int, default=10)
    a.add_argument("--part", default="1/1")
    a.add_argument("--all", action="store_true", help="30 pictures a second, not 15")
    a.add_argument("--shots", help="only these, such as 1,2")
    a = a.parse_args()
    t0 = time.time()
    s = make(tuple(int(v) for v in a.size.split("x")))
    print(f"built in {time.time() - t0:.0f} s", flush=True)
    os.makedirs(a.out, exist_ok=True)
    k, n = map(int, a.part.split("/"))
    if a.at:
        times = [(f"{float(v):05.2f}", float(v)) for v in a.at.split(",")]
    else:
        times = [(f"{i:05d}", i / FPS) for i in range(0, int(round(SECONDS * FPS)), 1 if a.all else 2)]
    if a.shots:
        times = [q for q in times if str(shot(q[1])) in a.shots.split(",")]
    for name, t in times[(k - 1) * len(times) // n : k * len(times) // n]:
        out = f"{a.out}/{name}.png"
        if a.at or not os.path.exists(out):
            t0 = time.time()
            aim(s, t)
            Image.fromarray(s.picture(t, 1.0, a.spp)).save(f"{out}.tmp", "PNG", compress_level=1)
            os.replace(f"{out}.tmp", out)
            print(f"{out}: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
