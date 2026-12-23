"""Pre-render tileable barley curtains with separate light groups. Usage: python render_barley.py <kind> <first> <last>
kind: day (sun + sky) | fire (light from behind / from the front) | burnt (charred stand, sky + fire)."""
import os, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from lib import bl, geo
from assets import barley
import bpy

OUT = os.environ.get("DRAGON_WORK", "/home/user/work/dragon") + "/barley"
W, H, PX = 2.4, 1.25, 1100


def scene(seed, kind):
    bl.reset(); burnt = 0.9 if kind == "burnt" else 0.0
    mats = barley.materials(bl, burnt)
    dens = 330 if not burnt else 210
    bl.obj("strip", bl.mesh("strip", barley.patch(np.random.default_rng(100 + seed), W, 0.4, dens, burnt=burnt), mats))
    for k, y in enumerate((-0.42, 0.42, 0.84)):
        g = barley.patch(np.random.default_rng(200 + 10 * seed + k), W, 0.4, dens, detail=0.6, burnt=burnt)
        o = bl.obj(f"ctx{k}", bl.mesh(f"ctx{k}", g, mats), geo.xform(t=(0, y, 0))); o.visible_camera = False
        if kind != "day" and k == 0:
            o.hide_render = True
    soil = bl.material("soil", lambda n: n.out(n.principled(Base_Color=(.10, .062, .03, 1), Roughness=.95)))
    g = geo.Geo(); g.add([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], quads=[(0, 1, 2, 3)])
    o = bl.obj("ground", bl.mesh("ground", g, [soil])); o.visible_camera = False
    bl.camera(bl.look((0, -8, H / 2 - .05 + 8 * np.tan(np.radians(4))), (0, 0, H / 2 - .05)), ortho=H)


def area(name, pos, target, sx, sy, power, group):
    L = bpy.data.lights.new(name, "AREA"); L.shape = "RECTANGLE"; L.size = sx; L.size_y = sy; L.energy = power
    o = bl.obj(name, L, bl.look(pos, target), lightgroup=group); o.visible_camera = False
    return o


def main(kind, a, b):
    os.makedirs(OUT, exist_ok=True)
    for seed in range(a, b):
        t = time.time(); scene(seed, kind)
        if kind == "day":
            az, el = np.radians(-50), np.radians(16)
            bl.sun((np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)), (1, 1, 1), 1.0, group="sun")
            bl.world_env(None, 1.0, (1, 1, 1), group="sky"); groups = ("sun", "sky")
        else:
            area("back", (0, 3.2, 0.9), (0, 0, 0.6), 9, 2.6, 60, "back"); area("front", (0.6, -3.4, 1.1), (0, 0, 0.6), 7, 2.0, 60, "front")
            groups = ("back", "front")
            if kind == "burnt":
                bl.world_env(None, 1.0, (1, 1, 1), group="sky"); groups += ("sky",)
        bl.setup_render(W * PX, H * PX, 40, groups=groups, threshold=.03)
        tmp = f"{OUT}/_{kind}_{seed}.exr"; bl.render_exr(tmp); E = bl.read_exr(tmp)
        G, al = bl.denoised_groups(E, groups)
        np.savez(f"{OUT}/{kind}_{seed}.npz", a=al.astype("f2"), **{k: v.astype("f2") for k, v in G.items()}); os.remove(tmp)
        c = sum(G.values()); bl.save_png(f"{OUT}/{kind}_{seed}.png", bl.tonemap(c + .4 * (1 - al[..., None]), 1.2), .4)
        print("STRIP", kind, seed, round(time.time() - t, 1), "s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
