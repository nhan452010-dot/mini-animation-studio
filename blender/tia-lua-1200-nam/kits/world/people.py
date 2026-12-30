"""People the way this film shows them: at night, against the light, from behind or from far away. Version 0 works; card B1 makes it better.

    meshes = figures(["watch", "point", dict(who="mai", pose="stand", arms="cover", hat=None)])     one mesh each, made once and kept on disk
    crowd("crowd", meshes, places, yaw)                                                             many copies of them; places (n, 3), yaw in degrees (n,)

Both run inside `build(scene)`. A figure stands on height 0 at the origin and looks towards +y, away from a camera that looks along +y. yaw turns it to the left.
A recipe is a name of RECIPES or a dict with these keys:
    who     somebody of realkit's cast (`lan nam mai tam ba-sau ong-tu ...`): body, face, hair       pose   stand · walk · run · sit · squat
    arms    down · up · wide · point · cover (hands on the ears) · clap · carry · phone               look   where the eyes go, metres from the figure (x, y, z)
    hat     None · top (1830) · tricorn (1750) · hood (1100 to 1500) · cap (soft beret, 1480) · futou (Song official, two long wings) · wrap (Song guard) · bun · knot (small) · helmet (today's crew, white)
    robe    None or metres from hip to hem (0.9: to the ankles); arms and legs are then covered too      sleeves   True: wide hanging sleeves      dye    colour of the clothes, linear rgb, dark
    lean    radians forward       at      second of the walk        seed
The body comes from styles/realistic (MakeHuman and ICT-FaceKit, downloaded once from GitHub, about 5 minutes the first time). Nobody has readable features: skin
and hair have plain dark materials. For somebody close to the lens (the hand of S27) use realkit directly, see styles/realistic/docs/PEOPLE.md.
"""
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

DARK = (0.030, 0.028, 0.030)
RECIPES = {
    "watch": dict(who="nam"), "watch2": dict(who="lan"), "watch3": dict(who="ong-tu", lean=0.05), "child": dict(who="mai", size=0.68),
    "point": dict(who="tam", arms="point"), "cheer": dict(who="tam", arms="up"), "wide": dict(who="mai", arms="wide"), "cover": dict(who="lan", arms="cover"),
    "clap": dict(who="ba-sau", arms="clap"), "sit": dict(who="mai", pose="sit"), "walk": dict(who="nam", pose="walk", look=(0, 30, 1.6)),
    "official": dict(who="ong-tu", hat="futou", robe=0.92, sleeves=True), "guard": dict(who="nam", hat="wrap", robe=0.62), "lady": dict(who="lan", hat="bun", robe=0.95, sleeves=True),
    "runner": dict(who="tam", pose="run", hat="knot", robe=0.75, sleeves=True, arms="up", look=(0, 30, 1.5)),
    "hood": dict(who="nam", hat="hood", robe=0.8), "cap": dict(who="tam", hat="cap", robe=0.45), "gown": dict(who="lan", hat="hood", robe=0.95),
    "crew": dict(who="tam", hat="helmet", robe=0.20), "crew2": dict(who="tam", hat="helmet", robe=0.20, arms="carry", lean=0.06),
    "tricorn": dict(who="nam", hat="tricorn", robe=0.5), "top": dict(who="tam", hat="top", robe=0.42), "bonnet": dict(who="lan", hat="hood", robe=0.95),
}


def _work() -> Path:
    from .api import WORK
    return WORK / "people"


def _made(r: dict) -> Path:
    """The file of a figure; made first if it is not there, in a process of its own, so that nothing stays behind in the open Blender scene."""
    text, here = json.dumps(r, sort_keys=True), Path(__file__).resolve().parents[2]
    path = _work() / f"{hashlib.sha1((text + Path(__file__).read_text(encoding='utf-8')).encode()).hexdigest()[:14]}.npz"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-m", "kits.world.people", text, str(path)], check=True, cwd=here, env={**os.environ, "PYTHONPATH": str(here)}, stdout=subprocess.DEVNULL)
    return path


def figures(recipes) -> list:
    """Blender meshes, one for each recipe. A new figure takes 2 to 7 seconds on 4 cores, three are made at a time."""
    from .api import _realkit
    bl = _realkit()
    recipes = [{"seed": 0, **(RECIPES[r] if isinstance(r, str) else r)} for r in recipes]
    if recipes and not (_work().parent / "realkit" / "people" / "joined").exists():
        _made(recipes[0])                                             # alone, because it downloads the bodies
    with ThreadPoolExecutor(3) as pool:
        paths = list(pool.map(_made, recipes))
    out = []
    for r, path in zip(recipes, paths):
        d = np.load(path)
        dye = tuple(r.get("dye", DARK))
        m = [_matt(bl, "skin", (0.20, 0.125, 0.085), 0.5), _matt(bl, f"cloth{dye}", dye, 0.9), _matt(bl, "hair", (0.010, 0.008, 0.007), 0.38), _matt(bl, "helmet", (0.50, 0.49, 0.46), 0.35) if r.get("hat") == "helmet" else _matt(bl, "hat", (0.022, 0.018, 0.016), 0.8)]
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
    for z in np.linspace(hip + 0.06, hip - length, 16):
        s = V[np.abs(V[:, 2] - z) < 0.045][:, :2] - mid
        reach = np.percentile(s @ way.T, 99.5, axis=0) if len(s) > 8 else last
        u = (hip + 0.06 - z) / (length + 0.06)
        last = np.maximum(last * (1 + 0.012), reach + 0.012)
        r = np.convolve(np.r_[last[-6:], last, last[:6]], np.ones(13) / 13, "valid") + 0.028 * u * folds
        rings.append(np.concatenate([mid + way * r[:, None], np.full((k, 1), z)], -1))
    return _loft(np.array(rings))


def _sleeve(elbow, wrist, k=28):
    """A wide sleeve: round at the elbow, at the wrist hanging down a hand's length."""
    d = wrist - elbow
    d = d / np.linalg.norm(d)
    x = np.cross(d, [0, 0, 1.0])
    x = x / max(np.linalg.norm(x), 1e-3)
    y = np.cross(x, d)
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    rings = []
    for u in np.linspace(-0.25, 1.0, 9):
        c, r = elbow + (wrist - elbow) * u, 0.066 + 0.035 * max(u, 0)
        ring = c + r * (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y)
        ring[:, 2] -= 0.30 * max(u, 0) ** 1.3 * np.clip(-np.sin(a), 0, 1) ** 0.7
        rings.append(ring)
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
        wing = lambda s: _loft(np.array([[(s * x, 0.02 + dy, 0.205 + dz + 0.02 * (x / 0.4) ** 2) for dy, dz in ((-.012, -.018), (.012, -.018), (.012, .018), (-.012, .018))] for x in np.linspace(0.05, 0.42, 7)]))
        return [_lathe([(0.001, 0.265), (0.060, 0.262), (0.082, 0.235), (0.098, 0.17), (0.100, 0.135), (0.092, 0.13)], squash=1.12), _lathe([(0.001, 0.315), (0.05, 0.31), (0.062, 0.27), (0.062, 0.22)], squash=0.8), wing(1), wing(-1)]
    if kind == "wrap":
        tail = lambda s: _loft(np.array([[(s * 0.02 + dx + s * 0.03 * u, -0.085 - 0.02 * u + dy, 0.16 - 0.17 * u) for dx, dy in ((-.013, -.002), (.013, -.002), (.013, .002), (-.013, .002))] for u in np.linspace(0, 1, 5)]))
        return [_lathe([(0.001, 0.262), (0.045, 0.258), (0.078, 0.238), (0.101, 0.19), (0.106, 0.14), (0.102, 0.105), (0.094, 0.10)], squash=1.14),
                _lathe([(0.001, 0.300), (0.030, 0.294), (0.046, 0.270), (0.048, 0.235)], squash=0.8), tail(1), tail(-1)]
    if kind == "cap":
        V, T = _lathe([(0.001, 0.248), (0.080, 0.245), (0.142, 0.215), (0.145, 0.195), (0.100, 0.165), (0.096, 0.145)], squash=1.05)
        V[:, 2] += 0.22 * V[:, 0]
        return [(V, T)]
    if kind == "hood":
        V, T = _lathe([(0.001, 0.236), (0.050, 0.228), (0.090, 0.195), (0.110, 0.135), (0.116, 0.06), (0.116, -0.01), (0.125, -0.07), (0.165, -0.115), (0.215, -0.155), (0.235, -0.215)], squash=1.12)
        V[:, 1] -= 0.045 * np.clip((V[:, 2] - 0.10) / 0.12, 0, 1)                                        # the point of the hood falls backwards
        return [(V, T)]
    if kind == "bun":
        V, T = _lathe([(0.001, 0.312), (0.034, 0.305), (0.056, 0.272), (0.054, 0.232), (0.040, 0.200), (0.046, 0.150)])
        return [(V - [0, 0.030, 0], T)]
    if kind == "knot":
        V, T = _lathe([(0.001, 0.262), (0.020, 0.257), (0.029, 0.236), (0.024, 0.212), (0.026, 0.180)])
        return [(V - [0, 0.022, 0], T)]
    if kind == "helmet":
        V, T = _lathe([(0.001, 0.270), (0.050, 0.264), (0.085, 0.242), (0.106, 0.205), (0.112, 0.165), (0.113, 0.150), (0.122, 0.146), (0.122, 0.141), (0.106, 0.140)], k=80, squash=1.16)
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
        m = p.walk(lambda s: np.stack([0 * np.asarray(s), np.asarray(s)], -1), speed=speed, begin=begin)
    else:
        m = {"stand": p.stand, "sit": p.sit, "squat": p.squat}[pose](**at)
    if r.get("lean"):
        m.lean(np.ones(len(m.t)), pitch=r["lean"])
    if pose not in ("walk", "run"):
        m.look(np.array(r.get("look", (4 * rng.uniform(-1, 1), 40, 24)), float), body=0.25)
        here, way = moves.around(m)
        for s, x in (("l", 1), ("r", -1)):
            how = r.get("arms", "down")
            if how == "up":
                m.reach(s, here(0.26 * x, -0.08, 0.50), palm=way(-x, -0.3, 0), fingers=way(0.15 * x, -0.1, 1), pole=way(x, 0.2, -0.4), shape="open")
            elif how == "cover":
                m.reach(s, here(0.115 * x, 0.0, 0.20), palm=way(-x, 0, 0), fingers=way(-0.1 * x, 0.35, 1), pole=way(x, -0.3, 0.1), shape="flat")
            elif how == "clap":
                m.reach(s, here(0.05 * x, -0.34, -0.05), palm=way(-x, 0, 0), fingers=way(0, -0.6, 1), shape="flat")
            elif how == "carry":
                m.reach(s, here(0.16 * x, -0.36, -0.28), palm=way(-0.5 * x, 0, 1), fingers=way(-0.3 * x, -1, 0), shape="open")
            elif how == "phone" and s == "r":
                m.reach(s, here(0.05 * x, -0.40, 0.22), palm=way(0, -1, 0.1), fingers=way(-0.2 * x, 0, 1), shape="grip")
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
        parts = [(V, T, np.where((V[T].mean(1)[:, 2] < J[bone["neck_01"]][2]) & ~hand(V[T].mean(1)), 1, 0) if m == 0 else m) for V, T, m in parts]           # old clothes: long sleeves and stockings
        parts.append((*_robe(body[far(body).min(1) > 0.24], hip, r["robe"], r["seed"]), 1))          # hands beside the body do not blow up the skirt
    if r.get("sleeves"):
        for s in "lr":
            parts.append((*_sleeve(J[bone[f"lowerarm_{s}"]], J[bone[f"hand_{s}"]]), 1))
    n = np.cumsum([0] + [len(V) for V, _, _ in parts])
    V = np.concatenate([q[0] for q in parts]) * r.get("size", 1.0)
    if pose in ("walk", "run"):
        V[:, :2] -= J[bone["pelvis"]][:2] * r.get("size", 1.0)
    return dict(V=V.astype(np.float32), T=np.concatenate([q[1] + n[i] for i, q in enumerate(parts)]).astype(np.int32), M=np.concatenate([np.broadcast_to(q[2], len(q[1])).astype(np.uint8) for q in parts]))


if __name__ == "__main__":
    recipe, target = json.loads(sys.argv[1]), Path(sys.argv[2])
    d = _make(recipe)
    tmp = target.with_suffix(".part.npz")
    np.savez(tmp, **d)
    tmp.replace(target)
