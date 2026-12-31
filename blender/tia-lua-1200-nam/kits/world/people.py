"""People the way this film shows them: at night, against the light, from behind or from far away.

    meshes = figures(["watch", "point", dict(who="mai", pose="stand", arms="cover", hat=None)])     one mesh each, made once and kept on disk
    crowd("crowd", meshes, places, yaw)                                                             many copies of them; places (n, 3), yaw in degrees (n,)

Both run inside `build(scene)`. A figure stands on height 0 at the origin and looks towards +y, away from a camera that looks along +y. yaw turns it to the left.
A recipe is a name of RECIPES or a dict with these keys:
    who     somebody of realkit's cast (`lan nam mai tam ba-sau ong-tu ...`): body, face, hair       pose   stand · walk · run · sit · squat
    arms    down · up · wide · point · cover (hands on the ears) · clap · carry · phone · shield · wave · heart
    look    where the eyes go, metres from the figure (x, y, z)
    hat     None · top (1830) · tricorn (1750) · hood (1100 to 1500) · cap (soft beret, 1480) · futou (Song official, two long wings)
            wrap (Song guard) · bun · knot (small) · helmet (today's crew, white)
    robe    None or metres from hip to hem (0.9: to the ankles); arms and legs are then covered too
    sleeves   True: wide hanging sleeves      dye    colour of the clothes, linear rgb, dark
    lean    radians forward       at      second of the walk        seed
The body comes from styles/realistic (MakeHuman and ICT-FaceKit, downloaded once from GitHub, about 5 minutes the first time). Nobody has readable features: skin
and hair have plain dark materials. For somebody close to the lens (the hand of S27) use realkit directly, see styles/realistic/docs/PEOPLE.md.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

DARK = (0.030, 0.028, 0.030)
RECIPES = {
    "watch": dict(who="nam"), "watch2": dict(who="lan"), "watch3": dict(who="ong-tu", lean=0.05), "child": dict(who="mai", size=0.68),
    "point": dict(who="tam", arms="point"), "cheer": dict(who="tam", arms="up"), "wide": dict(who="mai", arms="wide"), "cover": dict(who="lan", arms="cover"),
    "clap": dict(who="ba-sau", arms="clap"), "sit": dict(who="mai", pose="sit"), "walk": dict(who="nam", pose="walk", look=(0, 30, 1.6)),
    "shield": dict(who="nam", arms="shield", lean=-0.08), "wave": dict(who="lan", arms="wave"),
    "heart": dict(who="mai", arms="heart"), "crouch": dict(who="tam", pose="squat", arms="cover"),
    "official": dict(who="ong-tu", hat="futou", robe=0.92, sleeves=True), "guard": dict(who="nam", hat="wrap", robe=0.62),
    "lady": dict(who="lan", hat="bun", robe=0.95, sleeves=True),
    "runner": dict(who="tam", pose="run", hat="knot", robe=0.75, sleeves=True, arms="up", look=(0, 30, 1.5)),
    "hood": dict(who="nam", hat="hood", robe=0.8), "cap": dict(who="tam", hat="cap", robe=0.45), "gown": dict(who="lan", hat="hood", robe=0.95),
    "crew": dict(who="tam", hat="helmet", robe=0.20), "crew2": dict(who="tam", hat="helmet", robe=0.20, arms="carry", lean=0.06),
    "tricorn": dict(who="nam", hat="tricorn", robe=0.5), "top": dict(who="tam", hat="top", robe=0.42), "bonnet": dict(who="lan", hat="hood", robe=0.95),
}


def _work() -> Path:
    from .api import WORK
    return WORK / "people"


def _path(recipe):
    key = json.dumps(recipe, sort_keys=True).encode() + Path(__file__).read_bytes()
    return _work() / f"{hashlib.sha1(key).hexdigest()[:14]}.npz"


def _save(recipe, path):
    data = _make(recipe)
    tmp = path.with_suffix(f".{os.getpid()}.part.npz")
    np.savez(tmp, **data)
    tmp.replace(path)


def _prepare(recipes):
    """One isolated Blender worker for all missing meshes. Do not reset the shot in the parent."""
    paths = [_path(r) for r in recipes]
    missing = {path: r for path, r in zip(paths, recipes) if not path.exists()}
    if missing:
        _work().mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-m", "kits.world.people", "--batch"], check=True, cwd=Path(__file__).resolve().parents[2],
                       input=json.dumps(list(missing.values())).encode(), stdout=subprocess.DEVNULL)
    return paths


def _made(r: dict) -> Path:
    return _prepare([r])[0]


def figures(recipes) -> list:
    """Blender meshes, one for each recipe. All repeated recipes share one disk entry."""
    from .api import _realkit
    recipes = [{"seed": 0, **(RECIPES[r] if isinstance(r, str) else r)} for r in recipes]
    paths = _prepare(recipes)
    bl = _realkit()
    out = []
    for r, path in zip(recipes, paths):
        with np.load(path) as cache:
            d = dict(cache)
        dye = tuple(r.get("dye", DARK))
        hat = _matt(bl, "helmet", (0.50, 0.49, 0.46), 0.35) if r.get("hat") == "helmet" else _matt(bl, "hat", (0.022, 0.018, 0.016), 0.8)
        m = [_matt(bl, "skin", (0.20, 0.125, 0.085), 0.5), _matt(bl, f"cloth{dye}", dye, 0.9), _matt(bl, "hair", (0.010, 0.008, 0.007), 0.38), hat]
        me = bl.mesh_from_arrays(path.stem, d["V"], d["T"], np.zeros((0, 4), int), mats=m)
        me.polygons.foreach_set("material_index", d["M"].astype(np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(d["T"]), bool))
        me.update()
        out.append(me)
    return out


def _matt(bl, name, colour, rough):
    import bpy
    name = f"people {name}"
    return bpy.data.materials.get(name) or bl.material(name, lambda n: n.out(n.principled(Base_Color=(*colour, 1), Roughness=rough)))


def crowd(name: str, meshes, places, yaw=0.0, size=1.0, seed: int = 1):
    """Copies of the figures at `places`; which one stands where is random but always the same. Neighbours differ by up to 6 % in height."""
    from .api import _realkit
    bl = _realkit()
    p, rng = np.asarray(places, float).reshape(-1, 3), np.random.default_rng(seed)
    a, k = np.radians(np.broadcast_to(yaw, len(p)).astype(float)), size * rng.uniform(0.94, 1.06, len(p))
    m = np.zeros((len(p), 3, 3))
    m[:, 0, 0], m[:, 0, 1], m[:, 1, 0], m[:, 1, 1], m[:, 2, 2] = np.cos(a), -np.sin(a), np.sin(a), np.cos(a), 1
    return bl.instancer(name, meshes, p, rng.permutation(np.arange(len(p)) % len(meshes)), M=m * k[:, None, None])


# ------------------------------------------------------------------------------------------------------ from here on: one figure, made in a process of its own
def _loft(rings):
    """Rings (m, k, 3) -> vertices and triangles of a tube."""
    m, k = rings.shape[:2]
    i, j = np.meshgrid(np.arange(m - 1), np.arange(k), indexing="ij")
    a, b, c, d = i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j
    return rings.reshape(-1, 3), np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])


def _robe(V, hip, length, seed, k=72):
    """Cloth that hangs from the hips over the posed legs: never narrower than what is above it, with folds that open downwards."""
    rng = np.random.default_rng(seed)
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    way = np.stack([np.cos(a), np.sin(a)], -1)
    mid = V[np.abs(V[:, 2] - hip) < 0.05][:, :2].mean(0)
    low = V[(V[:, 2] < hip) & (V[:, 2] > hip - length)][:, :2]
    mid = 0.6 * mid + 0.4 * 0.5 * (low.min(0) + low.max(0))
    folds = sum(rng.uniform(0.4, 1) * np.sin(n * a + rng.uniform(0, 6.3)) for n in (7, 11, 13, 17)) / 2.6
    rings, last = [], np.zeros(k)
    # Stop above the floor even on short figures, and turn the last few millimetres under.
    hem = max(0.035, hip - length)
    for z in [*np.linspace(hip + 0.06, hem, 22), hem + 0.004]:
        section = V[np.abs(V[:, 2] - z) < 0.045, :2] - mid
        reach = np.percentile(section @ way.T, 99.5, axis=0) if len(section) > 8 else last
        u = (hip + 0.06 - z) / (hip + 0.06 - hem)
        last = np.maximum(last * 1.005, reach + 0.014)
        r = np.convolve(np.r_[last[-6:], last, last[:6]], np.ones(13) / 13, "valid")
        r += u * (0.013 + 0.024 * folds) - (0.009 if z > hem and len(rings) == 22 else 0)
        hemline = z + u ** 3 * (0.009 * folds + 0.008 * np.cos(3 * a))
        rings.append(np.column_stack((mid + way * r[:, None], hemline)))
    return _loft(np.array(rings))


def _sleeve(shoulder, elbow, wrist, k=36):
    """One bent sleeve. Transport the seam around the elbow, drape the lower panel under gravity."""
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    centres = np.vstack([np.linspace(shoulder, elbow, 7), np.linspace(elbow, wrist, 11)[1:]])
    rings = []
    seam = np.array([0., 1., 0.])
    for i, (c, axis) in enumerate(zip(centres, np.gradient(centres, axis=0))):
        axis /= np.linalg.norm(axis)
        if abs(seam @ axis) > 0.98:
            seam = np.eye(3)[np.argmin(abs(axis))]
        seam = seam - axis * (seam @ axis)
        seam /= np.linalg.norm(seam)
        direction = np.cos(a)[:, None] * seam + np.sin(a)[:, None] * np.cross(axis, seam)
        u = max(0., (i - 6) / 10)
        width = 0.077 + 0.020 * u + 0.006 * np.sin(6 * a + 1.5 * u)
        ring = c + width[:, None] * direction
        ring[:, 2] -= (0.035 + 0.21 * u ** 1.35) * np.maximum(-direction[:, 2], 0)
        rings.append(ring)
    rings.append(0.93 * rings[-1] + 0.07 * wrist - 0.006 * axis)
    return _loft(np.array(rings))


def _lathe(profile, k=40, squash=1.0):
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    return _loft(np.array([np.stack([r * np.cos(a), squash * r * np.sin(a), np.full(k, z)], -1) for r, z in profile]))


def _hat(kind):
    """In the frame of the head bone: x to the side, y forward (0.02 is the middle of the skull), z up, the crown of the head with its hair at 0.205."""
    if kind == "top":
        return [_lathe([(0.001, 0.335), (0.102, 0.335), (0.098, 0.27), (0.096, 0.175), (0.150, 0.168), (0.150, 0.162), (0.090, 0.165)], squash=1.12)]
    if kind == "tricorn":
        V, T = _lathe([(0.001, 0.262), (0.070, 0.255), (0.094, 0.215), (0.097, 0.165), (0.185, 0.160), (0.185, 0.154), (0.090, 0.155)], k=90)
        r, a = np.hypot(V[:, 0], V[:, 1]), np.arctan2(V[:, 1], V[:, 0])
        up = np.clip((r - 0.10) / 0.085, 0, 1)
        side = 0.5 - 0.5 * np.cos(3 * (a - np.pi / 2))
        V[:, 2] += 0.105 * up * side
        V[:, :2] *= (1 - 0.34 * up * side)[:, None]
        return [(V, T)]
    if kind == "futou":
        corners = ((-.012, -.018), (.012, -.018), (.012, .018), (-.012, .018))
        wing = lambda s: _loft(np.array([[(s * x, 0.02 + dy, 0.205 + dz + 0.02 * (x / 0.4) ** 2) for dy, dz in corners] for x in np.linspace(0.05, 0.42, 7)]))
        return [_lathe([(0.001, 0.265), (0.060, 0.262), (0.082, 0.235), (0.098, 0.17), (0.100, 0.135), (0.092, 0.13)], squash=1.12),
                _lathe([(0.001, 0.315), (0.05, 0.31), (0.062, 0.27), (0.062, 0.22)], squash=0.8), wing(1), wing(-1)]
    if kind == "wrap":
        corners = ((-.013, -.002), (.013, -.002), (.013, .002), (-.013, .002))
        tail = lambda s: _loft(np.array([[(s * 0.02 + dx + s * 0.03 * u, -0.085 - 0.02 * u + dy, 0.16 - 0.17 * u) for dx, dy in corners] for u in np.linspace(0, 1, 5)]))
        return [_lathe([(0.001, 0.262), (0.045, 0.258), (0.078, 0.238), (0.101, 0.19), (0.106, 0.14), (0.102, 0.105), (0.094, 0.10)], squash=1.14),
                _lathe([(0.001, 0.300), (0.030, 0.294), (0.046, 0.270), (0.048, 0.235)], squash=0.8), tail(1), tail(-1)]
    if kind == "cap":
        V, T = _lathe([(0.001, 0.248), (0.080, 0.245), (0.142, 0.215), (0.145, 0.195), (0.100, 0.165), (0.096, 0.145)], squash=1.05)
        V[:, 2] += 0.22 * V[:, 0]
        return [(V, T)]
    if kind == "hood":
        profile = [(0.001, 0.244), (0.055, 0.233), (0.095, 0.196), (0.113, 0.134), (0.119, 0.061), (0.124, -0.012),
                   (0.132, -0.065), (0.176, -0.107), (0.214, -0.143), (0.239, -0.186), (0.232, -0.190)]
        V, T = _lathe(profile, k=64, squash=1.12)
        x, y, z = V.T
        a = np.arctan2(y, x)
        fall = np.clip((0.09 - z) / 0.25, 0, 1)
        pleat = np.sin(8 * a + 2 * fall) + 0.42 * np.sin(13 * a - fall)
        V[:, :2] *= (1 + fall * 0.075 * pleat)[:, None]
        y -= 0.050 * np.clip((z - 0.10) / 0.12, 0, 1)
        z += fall ** 2 * (0.023 * np.sin(a) + 0.008 * pleat)
        # Open the hood at the brow and cheeks. Keep the back and shoulder cape continuous.
        front = (y > 0.055) & (z > -0.04) & (z < 0.18) & (np.abs(x) < 0.081)
        return [(V, T[~front[T].all(1)])]
    if kind == "bun":
        V, T = _lathe([(0.001, 0.312), (0.034, 0.305), (0.056, 0.272), (0.054, 0.232), (0.040, 0.200), (0.046, 0.150)])
        return [(V - [0, 0.030, 0], T)]
    if kind == "knot":
        V, T = _lathe([(0.001, 0.262), (0.020, 0.257), (0.029, 0.236), (0.024, 0.212), (0.026, 0.180)])
        return [(V - [0, 0.022, 0], T)]
    if kind == "helmet":
        V, T = _lathe([(0.001, 0.270), (0.050, 0.264), (0.085, 0.242), (0.106, 0.205), (0.112, 0.165), (0.113, 0.150),
                       (0.122, 0.146), (0.122, 0.141), (0.106, 0.140)], k=80, squash=1.16)
        r = np.hypot(V[:, 0], V[:, 1] / 1.16)
        V[:, 1] += 0.036 * np.clip((r - 0.114) / 0.007, 0, 1) * np.clip(V[:, 1] / 0.12, 0, 1)            # the brim is long over the eyes only
        V[:, 2] += 0.007 * (np.abs(V[:, 0]) < 0.016) * np.clip((V[:, 2] - 0.18) / 0.05, 0, 1)            # the ridge from front to back
        return [(V, T)]
    raise KeyError(kind)


def _hair(bpy, bl, points, matrix):
    """A solid shape round the strands: balls at the strands, melted together."""
    rng = np.random.default_rng(1)
    p = np.concatenate(points)
    p = p[rng.permutation(len(p))[:9000]]
    o = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]) * 0.011
    f = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
    V, T = (p[:, None] + o).reshape(-1, 3), (f + 6 * np.arange(len(p))[:, None, None]).reshape(-1, 3)
    ob = bl.obj("hairball", bl.mesh_from_arrays("hairball", V, T, np.zeros((0, 4), int)))
    m = ob.modifiers.new("melt", "REMESH")
    m.mode, m.voxel_size = "VOXEL", 0.0065
    s = ob.modifiers.new("soft", "SMOOTH")
    s.factor, s.iterations = 0.5, 4
    V, T = _evaluated(bpy, ob)
    ob.hide_render = True
    return V @ matrix[:3, :3].T + matrix[:3, 3], T


def _evaluated(bpy, o):
    """Vertices (world) and triangles of an object as it would be rendered."""
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = e.to_mesh()
    me.calc_loop_triangles()
    V, T = np.empty(len(me.vertices) * 3, np.float32), np.empty(len(me.loop_triangles) * 3, np.int32)
    me.vertices.foreach_get("co", V)
    me.loop_triangles.foreach_get("vertices", T)
    M = np.array(e.matrix_world)
    e.to_mesh_clear()
    return V.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3], T.reshape(-1, 3)


def _make(r: dict) -> dict:
    from .api import _realkit
    bl = _realkit()
    import bpy
    from realkit.people import moves
    from realkit.people.person import Person
    bl.reset()
    rng = np.random.default_rng(r["seed"])
    p = Person(r.get("who", "nam"), detail=0, seconds=0.3, fps=30, wind=(0, 0, 0))
    pose, at = r.get("pose", "stand"), dict(at=(0, 0), yaw=180)
    if pose in ("walk", "run"):
        speed = 1.3 if pose == "walk" else 2.6
        begin = r.get("at", 0.35 + 0.5 * rng.uniform())
        m = p.walk(lambda s: np.stack([0 * np.asarray(s), np.asarray(s)], -1), speed=speed, phase=begin % 1.0, begin=begin)
    else:
        m = {"stand": p.stand, "sit": p.sit, "squat": p.squat}[pose](**at)
    if r.get("lean"):
        m.lean(np.ones(len(m.t)), pitch=r["lean"])
    if pose not in ("walk", "run") or r.get("arms"):
        m.look(np.array(r.get("look", (4 * rng.uniform(-1, 1), 40, 24)), float), body=0.25)
        here, way = moves.around(m)
        for s, x in (("l", 1), ("r", -1)):
            how = r.get("arms", "down")
            if how == "down" and r.get("robe") and pose == "stand":
                # Hands beside the hem, elbows outside the torso even with a deep sleeve.
                m.reach(s, here(0.31 * x, -0.13, -0.54), palm=way(-x, 0, 0), fingers=way(0, -0.1, -1), pole=way(x, 0.6, 0), shape="flat")
            elif how == "shield" and s == "r":
                m.reach(s, here(-0.03, -0.22, 0.20), palm=way(0, -0.8, 0.5), fingers=way(1, 0, 0.2), pole=way(-1, 0, 0), shape="flat")
            elif how == "wave" and s == "l":
                m.reach(s, here(0.47, -0.14, 0.38), palm=way(0, -1, 0), fingers=way(0.3, 0, 1), pole=way(1, 0, -0.3), shape="open")
            elif how == "up":
                m.reach(s, here(0.26 * x, -0.08, 0.50), palm=way(-x, -0.3, 0), fingers=way(0.15 * x, -0.1, 1), pole=way(x, 0.2, -0.4), shape="open")
            elif how == "cover":
                m.reach(s, here(0.115 * x, 0.0, 0.20), palm=way(-x, 0, 0), fingers=way(-0.1 * x, 0.35, 1), pole=way(x, -0.3, 0.1), shape="flat")
            elif how == "clap":
                m.reach(s, here(0.05 * x, -0.34, -0.05), palm=way(-x, 0, 0), fingers=way(0, -0.6, 1), shape="flat")
            elif how == "carry":
                m.reach(s, here(0.16 * x, -0.36, -0.28), palm=way(-0.5 * x, 0, 1), fingers=way(-0.3 * x, -1, 0), shape="open")
            elif how == "phone" and s == "r":
                m.reach(s, here(0.05 * x, -0.40, 0.22), palm=way(0, -1, 0.1), fingers=way(-0.2 * x, 0, 1), shape="grip")
        if r.get("arms") == "heart":
            moves.on_heart(m)
        if r.get("arms") == "point":
            moves.point(m, np.array([1.0, 40, 26]))
        if r.get("arms") == "wide":
            moves.arms_wide(m)
    p.act(m)
    p.show(0.1)
    parts = []                                                        # (vertices, triangles, material of all or of each: 0 skin, 1 cloth, 2 hair, 3 hat)
    cloth = {g.o.name for g in p.garments} | {q.o.name for q in p.rigid}
    for o in p.objects:
        if o.type == "MESH":
            V, T = _evaluated(bpy, o)
            if len(T):
                parts.append((V, T, 1 if o.name in cloth else 0))
    k = p.frames[p.now]
    J, R, bone = p.P[k], p.motion.R[k], p.sk.index
    root = np.array(p.figure.head.root.matrix_basis)
    if p.figure.head.hair_points and r.get("hat") != "hood":
        parts.append((*_hair(bpy, bl, p.figure.head.hair_points, root), 2))
    if r.get("hat"):
        head = (np.concatenate([V for V, _, _ in parts]) - J[bone["head"]]) @ R[bone["head"]]
        crown = head[(np.abs(head[:, 0]) < 0.06) & (np.abs(head[:, 1]) < 0.09)][:, 2].max()
        for V, T in _hat(r["hat"]):
            V = (V + [0, 0.018, crown - 0.205]) * [1, -1, 1]
            low = np.clip((0.02 - V[:, 2:]) / 0.12, 0, 1)                                            # what hangs down to the shoulders follows the chest, not the head
            parts.append((((1 - low) * (V @ R[bone["head"]].T) + low * (V @ R[bone["spine_03"]].T)) + J[bone["head"]], T[:, ::-1], 3))
    if r.get("robe"):
        body, hands, hip = np.concatenate([V for V, _, m in parts if m < 2]), np.array([J[bone[f"hand_{s}"]] for s in "lr"]), J[bone["pelvis"]][2]
        arms = hands - np.array([J[bone[f"lowerarm_{s}"]] for s in "lr"])
        far = lambda q: np.linalg.norm(q[:, None] - hands[None], axis=-1)
        hand = lambda q: ((np.einsum("nak,ak->na", q[:, None] - hands[None], arms) > 0) & (far(q) < 0.24)).any(1)
        # Long sleeves and stockings leave only the head and hands bare.
        cover = lambda q: ((q[:, 2] < J[bone["neck_01"]][2]) & ~hand(q)).astype(np.uint8)
        parts = [(V, T, cover(V[T].mean(1)) if m == 0 else m) for V, T, m in parts]
        parts.append((*_robe(body[far(body).min(1) > 0.24], hip, r["robe"], r["seed"]), 1))          # hands beside the body do not blow up the skirt
    if r.get("sleeves"):
        for s in "lr":
            joints = [J[bone[f"{part}_{s}"]] for part in ("upperarm", "lowerarm", "hand")]
            parts.append((*_sleeve(*joints), 1))
    n = np.cumsum([0] + [len(V) for V, _, _ in parts])
    V = np.concatenate([q[0] for q in parts]) * r.get("size", 1.0)
    if pose in ("walk", "run"):
        V[:, :2] -= J[bone["pelvis"]][:2] * r.get("size", 1.0)
    T = np.concatenate([q[1] + n[i] for i, q in enumerate(parts)])
    M = np.concatenate([np.broadcast_to(q[2], len(q[1])).astype(np.uint8) for q in parts])
    return dict(V=V.astype(np.float32), T=T.astype(np.int32), M=M)


if __name__ == "__main__":
    if sys.argv[1] == "--batch":
        for recipe in json.load(sys.stdin):
            _save(recipe, _path(recipe))
    else:
        _save(json.loads(sys.argv[1]), Path(sys.argv[2]))
