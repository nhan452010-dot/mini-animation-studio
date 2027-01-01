"""One storyboard picture: set + cameras + fireworks -> film.Frame."""
import numpy as np

from film import Frame, Light, Segments, camera_at, lens_at, sample, spark_at
from kits.ember import draw as ember
from kits.look import api as look
from kits.look.sweep import smear, sweep
from kits.pyro import api as pyro
from kits.pyro.palette import black_body

from . import future, past, raster, today
from .scene import Scene, join

SETS = {k.upper(): f for m in (past, today, future) for k, f in vars(m).items() if len(k) == 3 and k[0] == "s" and k[1:].isdigit()}


def _spark(s, t, cam, size):
    """The one spark: a lump of charcoal when it is large in the picture, else a point that always stays readable, and a small lamp."""
    k = spark_at(s, t)
    if k is None:
        return None, None, None
    depth = float(cam.view(k["pos"])[2])
    if depth < 0.006:
        return None, None, None
    wide = k["r"] * cam.focal(size[1]) / depth / size[1]                      # radius as part of the picture's height
    rgb = black_body(np.array(k["kelvin"])) * k["tint"] * k["power"]
    shine = 2.2 + 38 * np.clip(1 - wide / 0.03, 0, 1) ** 2                    # small sparks are allowed to be blinding
    lamp = Light(k["pos"], rgb * 40 * np.pi * k["r"] ** 2 * s["look"].get("sparkLight", 6.0), k["r"] * 2)
    if wide > 0.012 and k["kelvin"] < 3000:
        return k, None, lamp
    least = 0.0016 * size[1] * depth / cam.focal(size[1])
    r = max(k["r"], least)
    return None, Segments(k["pos"][None], k["pos"][None] + 1e-6, (rgb * shine * np.pi * r * r)[None], np.array([r])), lamp


def frame(s: dict, t: float, size=(480, 270), over: int = 2) -> Frame:
    w, h = size
    big = (w * over, h * over)
    cam = camera_at(s, t)
    scene: Scene = SETS[s["id"]](t, s)
    cues = s.get("pyro", [])
    body, point, lamp = _spark(s, t, cam, big)
    mesh = join(scene.mesh)
    close = (body["pos"], body["r"], t, body["kelvin"], body["tint"], body["power"]) if body else None
    lights = pyro.lights(cues, t) + scene.lights + ([lamp] if lamp else [])
    seg = Segments.join([pyro.segments(cues, t), scene.seg, point])
    smoke = pyro.puffs(cues, t)
    if scene.smoke is not None:
        smoke = type(smoke)(*(np.concatenate([getattr(smoke, k), getattr(scene.smoke, k)]) for k in ("pos", "r", "density", "seed")))
    sky = scene.sky(cam, big) if scene.sky else None
    hdr, z, water = raster.render(cam, big, mesh, lights, smoke, s["look"], sky)
    if water.any():
        calm = s.get("water", {}).get("calm", 0.5)
        m = raster.mirror(cam)
        above = join(type(mesh)(mesh.tri[~mesh.water], mesh.albedo[~mesh.water], mesh.glow[~mesh.water], mesh.water[~mesh.water], mesh.normal[~mesh.water]))
        img, mz, _ = raster.render(m, big, above, lights, smoke, s["look"], None)
        if close:
            ember(img, mz, m, *close)
        look.sparks(img, mz, m, seg)
        yy, xx = np.nonzero(water)
        d = z[yy, xx]
        f = cam.focal(big[1])
        px, py = (xx + .5 - big[0] / 2) / f, (big[1] / 2 - yy - .5) / f
        p = cam.pos + (cam.forward + px[:, None] * cam.right + py[:, None] * cam.up) * d[:, None]
        rough = (1.15 - calm) * 0.035
        far = np.clip(6.0 / d, 0, 1) ** 0.35
        wave = (np.sin(p[:, 0] * 1.9 + p[:, 1] * 3.1 + 1.7 * t) + np.sin(p[:, 0] * -2.7 + p[:, 1] * 5.3 + 2.3 * t) + 0.8 * np.sin(p[:, 1] * 11 + 3.1 * t + 2 * np.sin(p[:, 0] * 2))) * rough
        out = np.zeros((len(yy), 3))
        for k in (-1.5, -.5, .5, 1.5):                                            # ripples smear the mirror picture up and down
            y2 = np.clip(yy + (wave + k * rough * 0.9) * f * 0.30 * (0.35 + far), 0, big[1] - 1).astype(int)
            x2 = np.clip(xx + wave * f * 0.05, 0, big[0] - 1).astype(int)
            out += img[y2, x2] / 4
        ray = cam.forward + px[:, None] * cam.right + py[:, None] * cam.up
        c = np.clip(-ray[:, 2] / np.linalg.norm(ray, axis=1), 0, 1)
        fres = 0.03 + 0.97 * (1 - c) ** 5
        fres = np.clip(fres * 0.85 + 0.12, 0, 0.92)
        haze = np.exp(-d / s["look"].get("haze", (0, 0, 0, 4000))[3])[:, None]
        hdr[yy, xx] = hdr[yy, xx] * (1 - fres[:, None]) + out * fres[:, None] * (0.35 + 0.65 * haze)
    if scene.paint:
        scene.paint(hdr, z, cam, big)
    if "room" in s:                                                           # everything but the spark and the fire comes out of the dark or goes into it
        hdr *= sample([k["t"] for k in s["room"]], [k["light"] for k in s["room"]], t)
    if close:
        ember(hdr, z, cam, *close)
    lens = lens_at(s, t)
    hdr = look.defocus(hdr, z, cam, lens)
    if s.get("flight"):                                                       # fast cameras: the way of 1/60 s is in the picture, or the flight cannot be judged
        way = [camera_at(s, min(max(t + d, s["t0"]), s["t1"] - 1e-3), jolt=t) for d in (-1 / 120, 1 / 120)]
        hdr, seg = smear(hdr, z, cam, *way), sweep(seg, cam, *way, big)
    look.sparks(hdr, z, cam, seg, lens=lens)
    if over > 1:
        hdr = hdr.reshape(h, over, w, over, 3).mean((1, 3))
        z = z[::over, ::over]
    return Frame(hdr.astype(np.float32), z)
