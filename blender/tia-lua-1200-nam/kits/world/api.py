"""World kit: real places under the light of fire, path traced with Cycles through styles/realistic/blender/realkit.

World coordinates are in metres. Camera depth is measured along the view axis.

    lamps(cues, t0, t1, n)                        where the light of a shot comes from: n places, found from the fire itself
    plates(name, build, cam, size, lamps, ...)    a place rendered once in white light, one picture per lamp; kept on disk
    relit(plates, lights, cam, look)              that place under the lights of this moment, for any camera that only turned or zoomed
    slide(a, b, lights, cam, look, plates_c=...)  move between two or three sets of plates, with occlusion
    traced(name, build, cam, size, lights, ...)   one path traced picture, for a camera that travels or things that move
    finish(shot, t, cam, view, ...)               sky, haze, water, smoke, sparks and lens on top -> film.Frame
    lake(cam, size)                               nothing but water under the sky: the empty View for painted shots
    over(front, back)                             one View in front of another
    burn(p, spread, t)                            fire that eats paper: hole, char, glowing rim (kits/world/burn.py)

Why plates: light adds up. A picture lit by ten bursts is the sum of ten pictures lit by one burst each, and a red burst is a white one times red. So the
expensive part, light that finds its way through a crowd or a street, is computed once per place of a burst, without noise, and every frame is a weighted sum.

`build(scene)` fills an empty Blender scene. It may return a function update(t) that moves things (only for `traced`). Things that shine by themselves
(windows, lanterns) belong to the light group "own". Water: `river(...)`, a perfect mirror at height 0; waves come later, in `finish`.
"""
import hashlib
import inspect
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from film import HERE, Camera, Frame, Light, Segments, lens_at, spark_at
from kits.look import api as look_kit
from kits.look.sweep import smear, sweep
from kits.pyro import api as pyro
from kits.pyro.palette import black_body

from .burn import burn
from .paint import cover, ripple, smoke_over
from .sky import directions, halo, mirror
from .slide import slide

__all__ = ["Plates", "View", "burn", "finish", "lake", "lamps", "over", "plates", "relit", "river", "slide", "traced"]

WORK = Path(os.environ.get("TIA_WORK", HERE / "out" / "work"))
WATTS = 4 * np.pi                                                    # a Blender point light of this many watts has the intensity 1 of film/types.py (measured)


def _realkit():
    os.environ.setdefault("REALISTIC_WORK", str(WORK / "realkit"))
    path = str(HERE.parents[1] / "styles" / "realistic" / "blender")
    if path not in sys.path:
        sys.path.insert(0, path)
    if "bpy" not in sys.modules:                                     # a worker inherits the search path of a parent that has Blender open, and would find Blender's inside first
        sys.path[:] = [p for p in sys.path if not p.replace("\\", "/").endswith("scripts/modules")]
    from realkit import bl
    return bl


@dataclass
class View:
    """A place as the lens sees it, without sky and fire. hdr (h, w, 3): light from solid things; z (h, w): metres along the view axis, inf = nothing there;
    sky (h, w): part of the pixel that shows the sky; wet (h, w): 1 on water, where hdr and sky are what a perfect mirror would show."""
    hdr: np.ndarray
    z: np.ndarray
    sky: np.ndarray
    wet: np.ndarray


@dataclass
class Plates:
    cam: Camera
    lamps: list[Light]
    heart: np.ndarray
    lit: np.ndarray          # (n, h, w, 3): under lamp k alone, with the irradiance 1 at the heart
    dome: np.ndarray         # under an even white sky of radiance 1
    key: np.ndarray          # under look["key"], white
    own: np.ndarray          # windows, lanterns
    z: np.ndarray
    sky: np.ndarray
    wet: np.ndarray
    border: "Plates | None" = None


# ------------------------------------------------------------------------------------------------------------------------------------- lamps
def lamps(cues: list[dict], t0: float, t1: float, n: int = 4) -> list[Light]:
    """The n places that stand for all the fire between t0 and t1 (a weighted k-means, always the same answer)."""
    found = [(li.pos, float(np.max(li.rgb)), li.size) for t in np.arange(t0, t1, 0.1) for li in pyro.lights(cues, t)]
    if not found:
        return []
    p, w, size = np.array([f[0] for f in found]), np.array([f[1] for f in found]), np.array([f[2] for f in found])
    c = p[[int(np.argmax(w))]]
    while len(c) < n:
        d2 = ((p[:, None] - c[None]) ** 2).sum(-1).min(1)
        if d2.max() < 1e-2:
            break
        c = np.concatenate([c, p[[int(np.argmax(w * d2))]]])
    for _ in range(12):
        k = ((p[:, None] - c[None]) ** 2).sum(-1).argmin(1)
        c = np.array([np.average(p[k == j], axis=0, weights=w[k == j]) if (k == j).any() else c[j] for j in range(len(c))])
    k = ((p[:, None] - c[None]) ** 2).sum(-1).argmin(1)
    return [Light(c[j], np.ones(3), float(np.average(size[k == j], weights=w[k == j]))) for j in range(len(c)) if (k == j).any()]


# ----------------------------------------------------------------------------------------------------------------------------------- Blender
_open: dict = {}


def river(corners, name: str = "river"):
    """Water: a perfect mirror. corners: (x, y) points around it, at height 0. Leave the ground lower than 0 there."""
    bl = _realkit()
    from realkit.geo import Geo
    g, n = Geo(), len(corners)
    g.add(np.array([(x, y, 0.0) for x, y in corners], float), np.array([(0, i, i + 1) for i in range(1, n - 1)]))
    m = bl.material("mirror", lambda n: n.out(n.bsdf("glossy", (1, 1, 1, 1), 0.0), aovs={"wet": 1.0}))
    return bl.obj(name, bl.mesh(name, g, [m], smooth=False))


def _scene(name: str, build):
    """The Blender scene of a place: built once in each process."""
    bl = _realkit()
    if _open.get("name") != name or _open.get("build") is not build:
        import bpy
        scene = bl.reset()
        _open.clear()
        scene.cycles.use_animated_seed = False
        _open.update(name=name, build=build, scene=scene, update=build(scene), lamps=[])
        _open["code"] = _fingerprint(name, build)
        if scene.world is None:
            bl.world_env(None, 1.0, (1, 1, 1), group="dome")
        sun = bpy.data.lights.new("key", "SUN")
        sun.energy, sun.angle = 1.0, np.radians(2.0)
        _open["key"] = bl.obj("key", sun, lightgroup="key")
        _open["cam"] = bl.camera(np.eye(4), vfov=45)
    return bl


def _aim(bl, cam: Camera):
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = cam.right, cam.up, -cam.forward, cam.pos
    _open["cam"].matrix_world = bl.Matrix(m.tolist())
    _open["cam"].data.lens = 18.0 / np.tan(np.radians(cam.vfov) / 2)


def _lamp(bl, k: int, pos, rgb, size: float, group: str, shine: bool):
    import bpy
    while len(_open["lamps"]) <= k:
        data = bpy.data.lights.new(f"lamp{len(_open['lamps'])}", "POINT")
        _open["lamps"].append(bl.obj(data.name, data))
        _open["lamps"][-1].visible_camera = False
    _open["lamps"][k].visible_glossy = shine
    o, top = _open["lamps"][k], float(np.max(rgb))
    o.location, o.lightgroup = [float(v) for v in pos], group
    o.data.energy, o.data.color, o.data.shadow_soft_size = WATTS * top, [float(v) / max(top, 1e-12) for v in rgb], max(float(size), 1e-3)


def _render(bl, size, spp: int, groups: list[str], sky: bool = True, mix=None):
    """One run of Cycles -> {group: hdr}, z, sky, wet."""
    import bpy
    have = [a.name for a in _open["scene"].view_layers[0].aovs]
    bl.setup_render(*size, spp, passes=("z", "albedo", "normal"), groups=groups, aovs=[a for a in ("wet",) if a not in have], threshold=0.02)
    path = str(WORK / f"{_open['code']}-{os.getpid()}.exr")
    bl.render_exr(path, 1)
    e = bl.read_exr(path)
    if mix is None:
        pictures, alpha = bl.denoised_groups(e, groups)
    else:
        # Traced frames need one image. Denoise the actual exposure, preserving colour at dim edges.
        from realkit import oidn
        raw = sum(e[f"Combined_{g}"][..., :3] * np.asarray(k, np.float32) for g, k in zip(groups, mix))
        pictures = oidn.denoise(raw, e["Denoising Albedo"], e["Denoising Normal"]).clip(0) if raw.any() else raw
        alpha = e["Combined"][..., 3]
    one = lambda k: e[k] if e[k].ndim == 2 else e[k][..., 0]
    z, wet = one("Depth").astype(np.float32), np.clip(one("wet"), 0, 1).astype(np.float32)
    z[z > 1e6] = np.inf
    # Alpha gives exact coverage in a transparent film, except for the sky seen through a mirror.
    scene = _open["scene"]
    seen = np.clip(1 - alpha, 0, 1) if sky else None
    if sky and (wet.any() or not scene.render.film_transparent):                                                          # black things under a white sky: what is left is the sky, straight and in the mirror
        kept = []
        for m in bpy.data.materials:
            if m.name.startswith("mirror") or not m.use_nodes or m.node_tree is None:
                continue
            tree = m.node_tree
            for out in [n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"]:
                src = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
                black = tree.nodes.new("ShaderNodeEmission")
                black.inputs["Strength"].default_value = 0.0
                tree.links.new(black.outputs[0], out.inputs["Surface"])
                kept.append((tree, out, src, black))
        world, film = scene.world, scene.render
        old = film.film_transparent, world.cycles_visibility.camera
        try:
            film.film_transparent, world.cycles_visibility.camera = False, True
            bl.setup_render(*size, 32, passes=("z",), groups=groups, threshold=0.0)
            bl.render_exr(path, 1)
            seen = np.clip(bl.read_exr(path)["Combined_dome"][..., 0], 0, 1).astype(np.float32)
        finally:
            film.film_transparent, world.cycles_visibility.camera = old
            for tree, out, src, black in kept:
                if src is not None:
                    tree.links.new(src, out.inputs["Surface"])
                tree.nodes.remove(black)
    os.remove(path)
    return pictures, z, seen, wet


def _fingerprint(name, build, *more) -> str:
    h = hashlib.sha1(repr((name, [np.asarray(m, float).tolist() for m in more])).encode())
    module = inspect.getmodule(build)
    source = getattr(module, "__file__", None)
    if source and Path(source).is_file():
        h.update(Path(source).read_bytes())
        for data in sorted(Path(source).parent.glob("*.json")):
            h.update(data.read_bytes())
    else:
        h.update(build.__code__.co_code)
    h.update(build.__qualname__.encode())
    # Include both the plate renderer and the mesh recipes in the disk key.
    h.update(Path(__file__).read_bytes())
    if source and Path(source).is_file() and b"people" in Path(source).read_bytes():
        h.update(Path(__file__).with_name("people.py").read_bytes())
    return h.hexdigest()[:12]


def plates(name: str, build, cam: Camera, size, places: list[Light], key=(0.3, -0.5, 0.8), heart=None, spp: int = 64, shine: bool = False) -> Plates:
    """Render the place once (or read it back). places: from lamps(). heart: the point whose light should be right when a burst is not exactly at a lamp.
    shine: polished things mirror the lamps (brass, lacquer, glass). Not together with water: finish() draws the fire in the water."""
    heart = cam.pos if heart is None else np.asarray(heart, float)
    what = np.concatenate([cam.pos, cam.right, cam.up, [cam.vfov], size, [spp, shine], heart, key, *[[*p.pos, p.size] for p in places]])
    # Small turns and zoom-outs need real scenery beyond the crop, especially along the lower edge.
    w, h = size
    pad = int(np.ceil(0.025 * h))
    full = (w + 2 * pad, h + 2 * pad)
    angle = np.degrees(2 * np.arctan(full[1] / (2 * cam.focal(h))))
    wide = Camera(cam.pos, cam.right, cam.up, cam.forward, angle)
    path = WORK / "plates" / f"{name}-{_fingerprint(name, build, what)}.npz"
    if not path.exists():
        bl = _scene(name, build)
        _aim(bl, wide)
        groups = [f"lamp{k}" for k in range(len(places))] + ["dome", "key", "own"]
        for k, p in enumerate(places):
            _lamp(bl, k, p.pos, np.ones(3) * float(((p.pos - heart) ** 2).sum()), p.size, f"lamp{k}", shine)
        for unused in _open["lamps"][len(places):]:
            unused.data.energy = 0
        _open["key"].matrix_world = bl.Matrix(bl.look((0, 0, 0), -np.asarray(key, float)).tolist())
        pic, z, seen, wet = _render(bl, full, spp, groups)
        path.parent.mkdir(parents=True, exist_ok=True)
        half = lambda x: np.minimum(x, 6e4).astype(np.float16)
        part = path.with_suffix(f".{os.getpid()}.part.npz")
        np.savez(part, lit=half(np.stack([pic[f"lamp{k}"] for k in range(len(places))])) if places else np.zeros((0, full[1], full[0], 3), np.float16),
                 dome=half(pic["dome"]), key=half(pic["key"]), own=half(pic["own"]), z=z, sky=half(seen), wet=half(wet))
        part.replace(path)
    with np.load(path) as d:
        arrays = [d[k].astype(np.float32) for k in ("lit", "dome", "key", "own", "z", "sky", "wet")]
    border = Plates(wide, places, heart, *arrays)
    crop = np.s_[pad:-pad, pad:-pad]
    return Plates(cam, places, heart, border.lit[:, pad:-pad, pad:-pad], *(x[crop] for x in arrays[1:]), border)


def relit(p: Plates, lights: list[Light], cam: Camera, look: dict, own=1.0) -> View:
    """The plates under the lights of this moment. cam: may be turned, rolled or zoomed against the camera of the plates, but must stand at the same place.
    own: brightness, or colour (3,), of the things that shine by themselves (light group "own")."""
    shape = p.z.shape
    if p.border is not None and (cam.vfov > p.cam.vfov or not np.array_equal(cam.right, p.cam.right) or not np.array_equal(cam.up, p.cam.up)):
        p = p.border
    k = np.zeros((len(p.lamps), 3))
    if len(p.lamps):
        at = np.array([q.pos for q in p.lamps])
        for li in lights:
            near = 1 / (((at - li.pos) ** 2).sum(1) + 1e-3) ** 2
            k += near[:, None] / near.sum() * li.rgb / float(((li.pos - p.heart) ** 2).sum() + li.size ** 2)
    hdr = p.own * own + p.dome * np.array(look.get("ambient", (0.01, 0.012, 0.02)), np.float32) + p.key * np.array(look.get("key", {}).get("rgb", (0, 0, 0)), np.float32)
    for lit, c in zip(p.lit, k * float(look.get("lightGain", 1.0))):
        if c.max() > 1e-9:
            hdr = hdr + lit * c.astype(np.float32)
    return View(*_turned(p.cam, cam, hdr.astype(np.float32), p.z, p.sky, p.wet, shape))


def _turned(a: Camera, b: Camera, hdr, z, sky, wet, shape):
    """The picture of camera a as camera b sees it, from the same place."""
    import cv2
    h, w = shape
    ra, rb = (np.stack([c.right, -c.up, c.forward]) for c in (a, b))
    def intrinsics(c, rows, cols):
        f = c.focal(rows)
        return np.array([[f, 0, cols / 2 - .5], [0, f, rows / 2 - .5], [0, 0, 1]])

    ka, kb = intrinsics(a, *z.shape), intrinsics(b, h, w)
    m = kb @ rb @ ra.T @ np.linalg.inv(ka)
    if np.abs(m / m[2, 2] - np.eye(3)).max() < 1e-7:
        return hdr, z, sky, wet
    bend = lambda x, how: cv2.warpPerspective(x, m, (w, h), flags=how, borderMode=cv2.BORDER_REPLICATE)
    out = bend(np.where(np.isfinite(z), z, 1e9).astype(np.float32), cv2.INTER_NEAREST)
    # The z pass is axial. A ray one metre deep in b is not one metre deep in a.
    inv = np.linalg.inv(m)[2]
    ratio = inv[0] * np.arange(w, dtype=np.float32) + inv[1] * np.arange(h, dtype=np.float32)[:, None] + inv[2]
    depth = np.where(out > 1e8, np.inf, out / np.maximum(ratio, 1e-6))
    return bend(hdr, cv2.INTER_CUBIC).clip(0), depth.astype(np.float32), bend(sky, cv2.INTER_LINEAR), bend(wet, cv2.INTER_LINEAR)


def traced(name: str, build, cam: Camera, size, lights: list[Light], look: dict, t: float = 0.0, spp: int = 24, own=1.0, most: int = 12, shine: bool = False) -> View:
    """One picture with real lamps: for a camera that travels. Costs a full render each frame. Only the `most` strongest lights are used. own, shine: see relit, plates."""
    bl = _scene(name, build)
    if _open["update"]:
        _open["update"](t)
    _aim(bl, cam)
    WORK.mkdir(parents=True, exist_ok=True)
    order = sorted(range(len(lights)), key=lambda i: -float(np.max(lights[i].rgb)) / (float(((lights[i].pos - cam.pos) ** 2).sum()) + lights[i].size ** 2 + 1e-6))
    chosen = [lights[i] for i in order[:most]]
    for k in range(max(len(chosen), len(_open["lamps"]))):
        li = chosen[k] if k < len(chosen) else Light(np.zeros(3), np.zeros(3), 1.0)
        _lamp(bl, k, li.pos, np.asarray(li.rgb) * float(look.get("lightGain", 1.0)), li.size, "fire", shine)
    _open["key"].matrix_world = bl.Matrix(bl.look((0, 0, 0), -np.asarray(look.get("key", {}).get("dir", (0.3, -0.5, 0.8)), float)).tolist())
    mix = (1.0, look.get("ambient", (0.01, 0.012, 0.02)), look.get("key", {}).get("rgb", (0, 0, 0)), own)
    hdr, z, seen, wet = _render(bl, size, spp, ["fire", "dome", "key", "own"], mix=mix)
    return View(hdr, z, seen, wet)


# --------------------------------------------------------------------------------------------------------------------------------- the picture
def lake(cam: Camera, size) -> View:
    """Water at height 0 up to the horizon and nothing else."""
    d = directions(cam, size)
    wet = d[..., 2] < -1e-5
    z = np.where(wet, cam.pos[2] / np.maximum(-d[..., 2], 1e-5) * (d @ cam.forward), np.inf)
    return View(np.zeros((*wet.shape, 3), np.float32), z.astype(np.float32), np.ones(wet.shape, np.float32), wet.astype(np.float32))


def over(front: View, back: View) -> View:
    """What moves (traced, front.sky = where one looks past it) before what stands (plates)."""
    free = front.sky
    return View(front.hdr + back.hdr * free[..., None], np.where(free < 0.5, front.z, back.z), free * back.sky, free * back.wet)


def the_spark(shot: dict, t: float, cam: Camera, size) -> tuple[Segments | None, Light | None]:
    """The one spark as something that glows, and as a small lamp. In close-ups the shot models the lump itself and passes own_spark=True."""
    k = spark_at(shot, t)
    if k is None or (depth := float(cam.view(k["pos"])[2])) < 0.006:
        return None, None
    rgb = black_body(np.array(k["kelvin"])) * k["tint"] * k["power"]
    f = cam.focal(size[1])
    shine = 2.2 + 38 * np.clip(1 - k["r"] * f / depth / min(size) / 0.03, 0, 1) ** 2
    r = max(k["r"], 0.0016 * min(size) * depth / f)
    return Segments(k["pos"][None], k["pos"][None] + 1e-6, (rgb * shine * np.pi * r * r)[None], np.array([r])), Light(k["pos"], rgb * 40 * np.pi * k["r"] ** 2 * shot["look"].get("sparkLight", 6.0), k["r"] * 2)


def finish(shot: dict, t: float, cam: Camera, view: View, segments: Segments | None = None, lights: list[Light] = (), puffs=None, own_spark: bool = False, paint=None, move: tuple[Camera, Camera] | None = None) -> Frame:
    """Everything that is not solid: night sky, glow of the haze, the river with its waves, smoke, sparks, blur by depth. `lights` as given to relit() or traced().
    paint(hdr, z, camera): your own function that draws something into the picture and its depth, for example the ember; it is called for the mirror picture too.
    move: the cameras at the moments when the shutter opens and closes, for a camera that flies: sparks near the lens become streaks, land and sky smear along the flight."""
    look, (h, w) = shot["look"], view.z.shape
    size, reach = (w, h), float(look.get("haze", (0, 0, 0, 4000.0))[3])
    point = None if own_spark else the_spark(shot, t, cam, size)[0]
    seg = Segments.join([segments, point])
    gain = [Light(li.pos, li.rgb * float(look.get("haloGain", 0.2)), li.size) for li in lights]

    def moving(c: Camera, flip=lambda k: k):
        """The fire as camera c sees it while the shutter is open."""
        return seg if move is None else sweep(seg, c, *(flip(k) for k in move), (w, h))

    def through(c: Camera, hdr, z, sky, seg):
        """A picture of the world for one camera, straight or mirrored: solid things in haze, sky behind, fire in between."""
        air = np.exp(-np.where(np.isfinite(z), z, 0) / reach)[..., None]
        scatter = halo(c, size, gain, reach)
        fog = np.array(look.get("haze", (0.006, 0.008, 0.014, 0))[:3], np.float32) + scatter
        back = cover(directions(c, size), look) + scatter
        out = hdr * air + (1 - sky[..., None]) * fog * (1 - air) + sky[..., None] * back
        out = out.astype(np.float32)
        if paint is not None:
            z = np.array(z, np.float32)
            paint(out, z, c)
        if puffs is not None and len(puffs.r):
            smoke_over(out, z, c, puffs, lights, look)
        fire = np.zeros_like(out)
        look_kit.sparks(fire, z, c, seg, lens=lens_at(shot, t))
        edge = (sky > 0.02) & np.isfinite(z)                          # leaves and hair in front of the fire: use the share of sky, not the depth
        if edge.any():
            free = np.zeros_like(out)
            look_kit.sparks(free, np.full_like(z, np.inf), c, seg, lens=lens_at(shot, t))
            fire = np.where(edge[..., None], np.maximum(fire, free * sky[..., None]), fire)
        return out, fire, z

    hdr, fire, depth = through(cam, view.hdr, view.z, view.sky, moving(cam))
    if (view.wet > 0.02).any():
        m = mirror(cam)
        far = np.where(view.sky > 0.5, np.inf, view.z * 1.6).astype(np.float32)      # how far the mirrored things are is not known: a guess for the haze
        drawn = moving(m, mirror)
        img, glow, _ = through(m, *(_down(a, view.wet) for a in (view.hdr, far, view.sky)), drawn)
        wet = np.where(depth < view.z - 1e-5, 0, view.wet)[..., None]              # what was painted stands in front of the water
        water = shot.get("water", {})
        calm = float(water.get("calm", 0.5))
        reflection = img + glow
        # A steep facet can see a star below the bottom of the flat mirror (notably the high shell of S17).
        pad = int(h * 0.46 * (1 - calm))
        if pad > 0 and len(seg.a):
            import cv2
            angle = np.degrees(2 * np.arctan((h + 2 * pad) / (2 * m.focal(h))))
            wide = Camera(m.pos, m.right, m.up, m.forward, angle)
            extra = np.zeros((h + 2 * pad, w, 3), np.float32)
            look_kit.sparks(extra, np.full(extra.shape[:2], np.inf, np.float32), wide, drawn, lens=lens_at(shot, t))
            # A rough surface integrates subpixel trails. Avoid a different hot pixel on every frame.
            offscreen = cv2.GaussianBlur(extra[pad + h:], (0, 0), max(0.8, h / 670), sigmaY=max(1.0, h / 350))
            reflection = np.concatenate((reflection, img[-1:] + offscreen))
        river_, fres = ripple(reflection, cam, size, t, calm, drops=water.get("drops", ()), wet=view.wet)
        air = np.exp(-view.z / reach)[..., None]
        shown = (river_ * fres[..., None] + np.array(look.get("deep", (0.0008, 0.0012, 0.0016)), np.float32)) * air + np.array(look.get("haze", (0.006, 0.008, 0.014, 0))[:3], np.float32) * (1 - air)
        hdr = hdr * (1 - wet) + shown * wet
        fire = fire * (1 - wet) + np.where(wet > 0.5, fire, 0) * wet
    if move is not None:
        hdr = smear(hdr, depth, cam, *move)
    hdr = look_kit.defocus(hdr.astype(np.float32), depth, cam, lens_at(shot, t)) + fire
    return Frame(hdr.astype(np.float32), depth)


def _down(a, wet):
    """What the mirror shows, continued over the shore, so that a wave may look a little too far."""
    out, mask = a.copy(), wet > 0.5
    if not mask.any():
        return out
    h, w = mask.shape
    rows = np.where(mask, np.arange(h)[:, None], -1)
    below = np.where(mask, np.arange(h)[:, None], h)
    down = np.minimum.accumulate(below[::-1], 0)[::-1]                # next wet row under the pixel
    up = np.maximum.accumulate(rows, 0)
    pick = np.where(down < h, down, np.where(up >= 0, up, np.arange(h)[:, None]))
    return np.take_along_axis(out, pick[..., None] if out.ndim == 3 else pick, 0)
