"""Trial for card A3: one moment of S13 with real shadows. Same geometry as shots/s13, traced by world.traced instead of s13_raster.
From the folder of the film:   .venv/bin/python tasks/trials/a3_s13.py 50.4 960x540 out/a3-trial.jpg
It shows the light only. Still to do in shots/s13: let it run through time (build returns update(t)), gravel and wheel tracks, no straight line at the horizon."""
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from film import Light, camera_at, path_at  # noqa: E402
from kits import world  # noqa: E402
from kits.look import api as look  # noqa: E402
from kits.pyro.palette import black_body  # noqa: E402
from shots.s13 import shot as s13  # noqa: E402

T = float(sys.argv[1]) if len(sys.argv) > 1 else 50.4
SIZE = tuple(int(v) for v in sys.argv[2].split("x")) if len(sys.argv) > 2 else (960, 540)
OUT = Path(sys.argv[3] if len(sys.argv) > 3 else "out/a3-trial.jpg")
# metal, roughness, noise scale, bump: by the number of the colour in s13.COLOUR
STEEL, SACK, HELMET, CLOTH = (.75, .42, 16, .001), (0, .90, 25, .003), (0, .35, 5, .0002), (0, .75, 14, .002)


def surface(n, rgb, metal, rough, scale, bump):
    p = n.coord()
    rgb = np.array(rgb)
    colour = n.mix(n.mr(n.noise(p, scale, 6, .65), .3, .7), (*(rgb * .62), 1), (*np.minimum(rgb * 1.25, 1), 1))
    return n.out(n.principled(Base_Color=colour, Metallic=metal, Roughness=rough, Normal=n.bump(n.noise(p, scale * 9, 4), .6, bump)))


def build(scene):
    from realkit import bl, geo
    crew, ground, rig = s13.models()
    kind = {0: STEEL, 2: SACK, 6: HELMET}
    mats = [bl.material(f"c{i}", lambda n, c=c, k=kind.get(i, CLOTH): surface(n, c, *k)) for i, c in enumerate(s13.COLOUR)]
    dirt = bl.material("dirt", lambda n: surface(n, (.13, .10, .075), 0, .85, 2.2, .02))

    def put(name, v, tri, mat, smooth):
        g = geo.Geo()
        g.add(np.asarray(v, float), np.asarray(tri), mat=np.asarray(mat))
        bl.obj(name, bl.mesh(name, g, mats, smooth=smooth))

    put("site", *ground, False)
    put("crane", *rig, False)
    body = path_at(s13.S["body"], T)
    men = []
    s13.guides(body, T, lambda *man: men.append(man), crew)
    for i, man in enumerate(men):
        put(f"man{i}", *man, True)
    v, tri, mat = s13.load()
    put("shell", v @ geo.rot([0, 0, 1], .083 * np.sin(2 * T)).T + body, tri, mat, False)
    a = np.linspace(0, 2 * np.pi, 97)[:-1]
    g = geo.Geo()
    for near, far in ((.85, 4), (4, 15), (15, 300)):
        g.add(np.vstack([np.c_[r * np.cos(a), r * np.sin(a), 0 * a] for r in (near, far)]), None, geo.grid_quads(2, 96))
    bl.obj("ground", bl.mesh("ground", g, [dirt]))


def picture():
    cam = camera_at(s13.S, T)
    lamp = np.array(s13.WORK, float)
    light = dict(s13.S["look"], key={"dir": [.35, .9, .16], "rgb": (1.1 * np.array([1, .42, .18])).tolist()})
    light["ambient"] = (1.6 * np.array(light["ambient"])).tolist()
    # The work lamp in the picture, and a second one behind us to the left, as SHOT.md says.
    lights = [Light(lamp + [0, -.35, 0], 8 * black_body(2940), .15), Light(np.array([-6., -6.5, 3.4]), 170 * black_body(3200), .35)]
    view = world.traced(f"a3trial{T}", build, cam, SIZE, lights, light, 0., spp=24)
    near = view.sky[..., None] < .5
    fog = near * (1 - np.exp(-.018 * np.maximum(0, np.where(np.isfinite(view.z), view.z, 0) - 9)))[..., None]
    hdr = (view.hdr + s13.dusk(cam, SIZE) * view.sky[..., None]) * (1 - fog) + fog * [.075, .05, .06]
    hdr = np.ascontiguousarray(hdr, np.float32)
    x, y, d = cam.project(lamp, SIZE)
    if d > .1:
        r = cam.focal(SIZE[1]) / d
        for row in range(-2, 3):
            for col in range(-3, 4):
                cv2.circle(hdr, (round(x + col * .053 * r), round(y + row * .054 * r)), round(.023 * r), (48., 31., 12.), -1)
    return look.develop(hdr, s13.S, T)


if __name__ == "__main__":
    start = time.time()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT), picture()[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(f"{OUT}  {SIZE[0]}x{SIZE[1]}  {time.time() - start:.0f} s")
