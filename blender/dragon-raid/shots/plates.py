"""Static world plates, relit later: python shots/plates.py <plate|sky|env|sails> [...] [--scale 1] [--spp 32] [--threads 2]
Every plate is saved with its own off-centre pinhole camera, one half-float image per light group (premultiplied) and a depth map."""
import argparse, json, os, subprocess, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from assets import world as w
from shots import timeline as T
from sim import elements

WORK = os.environ.get("DRAGON_WORK", "/home/user/work/dragon"); OUT = f"{WORK}/plates"
FAIR = dict(cov=.14, seed=.61, cscale=1.0, erode=.45, cloudsun=1.8, dark=1.25, wx=-900)      # the same sky in S01-S03
TURN = dict(cov=.42, seed=.29, dark=.8, erode=.5, gain=1.6, cloudsun=1.4); STORM = dict(cov=.36, seed=.83, cscale=1.1, dark=.50, z0=800, z1=5200, erode=.6, gain=3.0, cloudsun=1.3, und=260, topl=2.5)
#           shot, time of the reference camera, vfov that sets the pixel scale, pitch window (deg), half yaw (deg), light, extras
PLATES = dict(P1=dict(shot="S01", t=3.6, vfov=38.5, el=(-5.5, 17.5), half=13.2, sky="fair"), P2=dict(shot="S02", t=2.2, vfov=44, el=(-17, 17.5), half=16.0, sky="fair", patch=1), P4=dict(shot="S04", t=0, vfov=48, el=(-17, 18.5), half=16.8, sky="fair", patch=1),
              P7=dict(shot="S07", t=0, vfov=54, el=(-12, 18.5), half=18.5, sky="storm", patch=1), P3=dict(shot="S03", t=2.2, vfov=58, el=(-24, 45), half=21.0, sky="fair", split=1, grass=1), P8=dict(shot="S08", t=2.2, vfov=62, el=(-26, 48), half=22.5, sky="storm", split=1, grass=1, burnt=1),
              P9=dict(shot="S09", t=0, vfov=64, el=(-27, 52), half=25.5, sky="storm", grass=1, burnt=1, violet=1, scale=.86, maw=(1.35, 147.0, 8.2)), P10=dict(shot="S10", t=2.2, vfov=50, el=(-18, 57), half=18.5, sky="storm", grass=1, burnt=1, violet=1, scale=.62, maw=(1.2, 143.4, 2.0)))
SKIES = dict(S01=(FAIR, 14, 40, 46, 1), S02=(FAIR, 14, 44, 46, 1), S03=(FAIR, 16, 60, 58, 1), S04=(TURN, 24, 48, 66, 1), S04b=(STORM, 24, 48, 66, .6), S05=(STORM, 24, 50, 76, .7), S06=(STORM, 58, 62, 118, .5), S07=(STORM, 16, 54, 58, .7), S08=(STORM, 16, 62, 66, .6), S09=(STORM, 42, 64, 112, .5))      # clouds, pitch, vfov for the pixel scale, vfov covered, resolution
BURNT = {0: 1.15, 1: .95, 2: 1.05, 3: 1.2, 4: 1.0, 5: .8, 6: .9, 7: 1.0}


def sun_of(shot): return T.LIGHT[shot[:3]]["sun"]


def sky_cmd(out, W, H, sun, **kw): elements.build(("sky",)); r = subprocess.run([f"{WORK}/sky", f"w={W}", f"h={H}", f"out={out}", f"sunaz={sun[0]}", f"sunel={sun[1]}"] + [f"{k}={v}" for k, v in kw.items()], capture_output=True, text=True); assert r.returncode == 0, r.stderr; a = np.fromfile(out, np.float32).reshape(H, W, 4); os.remove(out); return a


def env(kind, sun):
    """Latitude-longitude EXR for image-based light. Returns its path."""
    os.makedirs(OUT, exist_ok=True); p = f"{OUT}/env_{kind}_{int(sun[0])}.exr"
    if not os.path.exists(p):
        import cv2; os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"; import OpenEXR; a = sky_cmd(p + ".raw", 1024, 512, sun, mode="latlong", steps=90, **dict(fair=FAIR, turn=TURN, storm=STORM)[kind]); g = a[300:, :, :3]; a[256:, :, :3] = np.maximum(a[256:, :, :3], np.array([.34, .24, .11]) * (1.0 if kind == "fair" else .35))       # light bounced from the straw-coloured land
        OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage}, {"RGB": np.ascontiguousarray(a[..., :3])}).write(p)
    return p


def sky(shot, scale=1.0):
    k, pitch, vf, cover, q = SKIES[shot]; f = T.fpx(vf) * scale * q; H = int(2 * f * np.tan(np.radians(cover / 2))); half = np.radians(min(34, cover * .30 + 4)); Wd = int(min(2 * f * np.tan(half), H * 1.1)); p = np.radians(pitch); fw = np.array([0, np.cos(p), np.sin(p)]); r = np.array([1., 0, 0]); u = np.cross(r, fw); a = sky_cmd(f"{OUT}/sky_{shot}.raw", Wd, H, sun_of(shot), mode="persp", cam=",".join("%.7f" % v for v in (*r, *u, *fw, f)), steps=260, **k); from lib import oidn; a[..., :3] = oidn.denoise(np.ascontiguousarray(a[..., :3]))
    save(f"sky_{shot}", dict(sky=a), None, dict(p=[0, 0, 0], R=[list(r), list(u), list(fw)], f=f, cx=Wd / 2, cy=H / 2, w=Wd, h=H)); return a


def save(name, groups, depth, cam):
    os.makedirs(OUT, exist_ok=True); meta = dict(cam=cam, groups=list(groups))
    for k, v in groups.items(): np.save(f"{OUT}/{name}_{k}.npy", np.ascontiguousarray(np.clip(v, -60000, 60000).astype(np.float16)))
    if depth is not None: np.save(f"{OUT}/{name}_z.npy", depth.astype(np.float32))
    json.dump(meta, open(f"{OUT}/{name}.json", "w"))


def plate_cam(P, scale=1.0):
    """Off-centre pinhole that covers the yaw and pitch window of a plate."""
    pos, tg, _ = T.camera(P["shot"], P["t"]); R = T.cam_matrix(pos, tg); f = T.fpx(P["vfov"]) * scale * P.get("scale", 1.0); p0 = np.degrees(np.arcsin(R[2][2])); t = lambda a: np.tan(np.radians(a)); x = f * t(P["half"]) / np.cos(np.radians(max(abs(P["el"][0] - p0), abs(P["el"][1] - p0)) * .35)); up, dn = f * t(P["el"][1] - p0), f * t(p0 - P["el"][0]); return dict(p=[float(v) for v in pos], R=R.tolist(), f=float(f), cx=float(int(x)), cy=float(int(up)), w=int(2 * int(x)), h=int(up) + int(dn))


def bl_camera(bl, cam):
    import bpy
    R = np.array(cam["R"]); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = R[0], R[1], -R[2], cam["p"]; o = bl.camera(M, lens=cam["f"] * 36.0 / cam["h"]); o.data.shift_x = (cam["w"] / 2 - cam["cx"]) / cam["h"]; o.data.shift_y = (cam["cy"] - cam["h"] / 2) / cam["h"]; return o


def patch(bl, M, seed=8):
    """The harvested strip: stubble in drill rows, swaths of cut barley, stooks and tied sheaves."""
    from lib import geo; from assets import props; import numpy as np
    rng = np.random.default_rng(seed); x0, x1, y0, y1 = T.PATCH; protos = []
    for k in range(6):
        g = geo.Geo(); n = 20; h = rng.uniform(.07, .16, n); p = np.stack([rng.normal(0, .030, n), rng.normal(0, .034, n), 0 * h], 1); d = rng.normal(0, .10, (n, 2)); C = p[:, None] + np.stack([d[:, :1] * np.array([0, .5, 1]) * h[:, None], d[:, 1:] * np.array([0, .5, 1]) * h[:, None], h[:, None] * np.array([-.1, .5, 1])], -1); a = rng.uniform(0, 6.28, n); W_ = np.stack([np.cos(a), np.sin(a), 0 * a], 1)[:, None] * .0018 * np.ones((1, 3, 1)); props.ribbons(g, C, W_, 0, rng.uniform(.25, .95, n)); protos.append(bl.mesh(f"stub{k}", g, [M[9]]))
    X, Y = np.meshgrid(np.arange(x0 + .1, x1, .155), np.arange(y0 + .1, y1, .085)); X = X.ravel() + rng.normal(0, .022, X.size); Y = Y.ravel() + rng.normal(0, .03, Y.size); k = rng.uniform(0, 1, X.size) < .93; X, Y = X[k], Y[k]; n = len(X); a = rng.uniform(0, 6.28, n); s = rng.uniform(.7, 1.25, n); Mx = np.zeros((n, 3, 3)); Mx[:, 0, 0] = np.cos(a) * s; Mx[:, 0, 1] = -np.sin(a) * s; Mx[:, 1, 0] = np.sin(a) * s; Mx[:, 1, 1] = np.cos(a) * s; Mx[:, 2, 2] = s; bl.instancer("stubble", protos, np.stack([X, Y, w.height(X, Y)], 1), rng.integers(0, 6, n), M=Mx)
    g = geo.Geo(); n = 82000; row = rng.integers(0, 6, n); y = rng.uniform(y0, y1 - .6, n); cx = x0 + 1.3 + row * 2.05 + .16 * np.sin(y * .9 + row); loose = rng.uniform(0, 1, n) < .16; x = cx + rng.normal(0, np.where(loose, .9, .26), n); q = np.exp(-((x - cx) / .36) ** 2); a = np.where(loose, rng.uniform(0, 6.28, n), rng.normal(.25, .38, n)); L = rng.uniform(.45, .92, n); z = w.height(x, y) + .02 + rng.uniform(0, 1, n) ** 1.6 * .17 * q; t = np.linspace(-.5, .5, 5); dz = rng.normal(0, .05, n); C = np.stack([x[:, None] + np.cos(a)[:, None] * L[:, None] * t, y[:, None] + np.sin(a)[:, None] * L[:, None] * t, z[:, None] + dz[:, None] * t * 2 + .03 * np.sin(t * 3 + 1)], -1); C[..., 2] = np.maximum(C[..., 2], (w.height(x, y) + .008)[:, None]); wd = np.array([1, 1, 1, 1.4, 2.9]) * .0016; W_ = np.stack([-np.sin(a), np.cos(a), rng.normal(0, .5, n)], 1)[:, None] * wd[None, :, None]; props.ribbons(g, C, W_, STRAW_, rng.uniform(.3, 1, n)); bl.obj("swath", bl.mesh("swath", g, M))
    for i, (x, y) in enumerate(((7.6, 52.5), (8.3, 57.5), (5.6, 61.3), (2.4, 62.2), (-1.2, 61.6), (7.9, 62.5), (-2.4, 57.2))): a = w.cached(f"stook{i % 3}", props.stook, i % 3 + 2); bl.obj(f"stook{i}", bl.mesh_from_arrays(f"stook{i}", *a[:5], a[5], M), geo.xform(geo.rot((0, 0, 1), i * 1.1), (x, y, float(w.height(x, y)))))
    for i, (x, y, a) in enumerate(((3.7, 52.0, .3), (4.1, 55.2, 1.9), (.6, 58.0, .8), (-1.9, 52.0, 2.6), (5.9, 56.6, .1), (2.4, 57.6, 2.2), (-.7, 48.9, 1.2))): s = w.cached(f"sheaf{i % 3}", props.sheaf, i % 3 + 5); bl.obj(f"sheaf{i}", bl.mesh_from_arrays(f"sheaf{i}", *s[:5], s[5], M), geo.xform(geo.rot((0, 0, 1), a) @ geo.rot((0, 1, 0), 1.47), (x, y, float(w.height(x, y)) + .15)))


STRAW_ = 9


def fire_lights(bl):
    """Fixed lamps where houses burn: two flicker groups; intensities are unit-like and scaled per frame."""
    import bpy
    for i, (x, y, yaw, k) in enumerate(w.HOUSES):
        if i not in BURNT: continue
        z = float(w.height(x, y)); g = "fireL" if x < 0 else "fireR"
        for dx, dz, e, r in ((0, 7.6, 5200, 1.7), (-np.sign(x) * 3.6, 3.0, 1300, .7)):
            L = bpy.data.lights.new(f"f{i}{dz}", "POINT"); L.energy = e * BURNT[i]; L.color = (1.0, .40, .10); L.shadow_soft_size = r; o = bl.obj(f"f{i}{dz}", L, lightgroup=g); o.location = (x + dx, y, z + dz); o.visible_camera = False


def render(name, scale=1.0, spp=32, threads=2):
    from lib import bl, geo, oidn; import bpy
    P = PLATES[name]; t0 = time.time(); sc = bl.reset(); cam = plate_cam(P, scale); x, y = cam["p"][:2]; burnt = BURNT if P.get("burnt") else {}; W_ = w.build(bl, soot=.85 if burnt else 0.0, burnt=burnt, grass_at=(x, y, np.radians(P["half"] + 5), 62) if P.get("grass") else None, grass_n=60000); w.dress(bl, W_, skip=("cart_a", "bucket") if P.get("violet") else ()); before = set(bpy.data.objects)
    w.ground(bl, (x, y), half=np.radians(P["half"] + 6), near=.35, na=int(cam["w"] / 3.2), nr=900, **(dict(ash=.9) if burnt else {})); ground = set(bpy.data.objects) - before
    if P.get("patch") or name == "P1": patch(bl, W_["mats"])
    sun = sun_of(P["shot"]); bl.sun(w.sun_dir(*sun), (1, .743, .466), 16.1, angle_deg=1.0 if P["sky"] == "fair" else 9.0, group="sun"); bl.world_env(env(P["sky"], sun), 1.0, group="sky"); groups = ["sun", "sky"]
    if burnt: fire_lights(bl); groups += ["fireL", "fireR"]
    if P.get("violet"):
        for nm, pos, e, c, r in (("violet", (1.0, 154.5, w.height(1, 154) + 6.8), 7000, (.55, .10, 1.0), 1.6), ("maw", (mw := P.get("maw", (1.1, 145.5, 4.2)))[:2] + (float(w.height(*mw[:2])) + mw[2],), 7000, (1.0, .42, .12), 1.2)): L = bpy.data.lights.new(nm, "POINT"); L.energy = e; L.color = c; L.shadow_soft_size = r; o = bl.obj(nm, L, lightgroup=nm); o.location = pos; o.visible_camera = False; groups.append(nm)
    bl_camera(bl, cam); bl.setup_render(cam["w"], cam["h"], spp, groups=groups, threshold=.035, min_spp=8); sc.render.threads_mode = "FIXED"; sc.render.threads = threads; layers = [("", None)]
    if P.get("split"):
        near = [o for o in bpy.data.objects if o.type == "MESH" and o not in ground and not o.name.startswith(("grass", "fartrees", "swath")) and np.linalg.norm(np.array(o.matrix_world.translation)[:2] - (0, 141)) < 15.5 and o.matrix_world.translation.length > 1]
        near += [o for o in bpy.data.objects if o.name.startswith(("dry0", "dry1", "dry2", "dry3", "wat0", "wat1"))]; layers = [("b", set(near)), ("a", None)]
    print(name, "setup", round(time.time() - t0, 1), "size", cam["w"], cam["h"], flush=True)
    for tag, hide in layers:
        for o in bpy.data.objects:
            if o.type == "MESH": o.visible_camera = (o not in hide) if tag == "b" else (o in layers[0][1]) if tag == "a" else True
        for o in bpy.data.objects:
            if o.type == "MESH" and (o in ground or o.name.startswith("grass")): o.visible_camera = True; o.is_holdout = tag == "a"
        t1 = time.time(); tmp = f"{OUT}/_{name}{tag}.exr"; os.makedirs(OUT, exist_ok=True); bl.render_exr(tmp); t2 = time.time(); E = bl.read_exr(tmp); G, al = bl.denoised_groups(E, groups); os.remove(tmp); G = {k: np.concatenate([v, al[..., None]], -1) for k, v in G.items()}; z = E["Depth"]; save(name + tag, G, np.where(z > 9e4, 1e6, z), cam)
        c = sum(G[k][..., :3] * s for k, s in dict(sun=1 if not burnt else .15, sky=1 if not burnt else .5, fireL=.9, fireR=.9, violet=.15, maw=.0).items() if k in G); bl.save_png(f"{OUT}/{name}{tag}.png", bl.tonemap(c + (1 - al[..., None]) * np.array([.5, .8, 1.2]), .42 if not burnt else .8), min(1, 900 / cam["w"])); print("PLATE", name + tag, "render", round(t2 - t1, 1), "denoise+save", round(time.time() - t2, 1), flush=True)


def sails(name, scale=1.0, n=60, spp=24, threads=2):
    """Windmill sails over a quarter turn, cropped around the hub as seen by the plate camera."""
    from lib import bl, geo; from assets import props, house; import bpy
    P = PLATES[name]; cam = plate_cam(P, scale); sc = bl.reset(); M = house.materials(bl); Rm = geo.rot((0, 0, 1), w.MILL_YAW); hub = np.array([*w.MILL, float(w.height(*w.MILL))]) + Rm @ np.array([0, -3.95, 10.6]); R = np.array(cam["R"]); q = R @ (hub - np.array(cam["p"])); cx, cy = cam["cx"] + cam["f"] * q[0] / q[2], cam["cy"] - cam["f"] * q[1] / q[2]; r = int(cam["f"] * 8.9 / q[2]) + 4; c = dict(cam, cx=float(cam["cx"] - (int(cx) - r)), cy=float(cam["cy"] - (int(cy) - r)), w=2 * r, h=2 * r)
    o = bl.obj("sails", bl.mesh("sails", props.sails(), M)); sun = sun_of(P["shot"]); bl.sun(w.sun_dir(*sun), (1, .743, .466), 16.1, group="sun"); bl.world_env(env(P["sky"], sun), 1.0, group="sky"); bl_camera(bl, c); bl.setup_render(2 * r, 2 * r, spp, groups=("sun", "sky"), threshold=.05); sc.render.threads_mode = "FIXED"; sc.render.threads = threads; S = []; K = []; t0 = time.time()
    from mathutils import Matrix
    for i in range(n): o.matrix_world = Matrix(geo.xform(Rm @ geo.rot((0, 1, 0), -i / n * np.pi / 2), hub).tolist()); bl.render_exr(f"{OUT}/_s.exr"); E = bl.read_exr(f"{OUT}/_s.exr"); a = E["Combined"][..., 3:]; S.append(np.concatenate([E["Combined_sun"][..., :3], a], -1)); K.append(np.concatenate([E["Combined_sky"][..., :3], a], -1))
    save(f"sails_{name}", dict(sun=np.array(S), sky=np.array(K)), None, dict(c, dist=float(q[2]), n=n)); print("SAILS", name, 2 * r, round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("what", nargs="+"); a.add_argument("--scale", type=float, default=1.0); a.add_argument("--spp", type=int, default=32); a.add_argument("--threads", type=int, default=2); a = a.parse_args(); os.environ.setdefault("OMP_NUM_THREADS", str(a.threads))
    for q in a.what:
        if q in PLATES: render(q, a.scale, a.spp, a.threads)
        elif q == "sky":
            for s in SKIES: t = time.time(); sky(s, a.scale); print("SKY", s, round(time.time() - t, 1), flush=True)
        elif q.startswith("sky_"): sky(q[4:], a.scale)
        elif q.startswith("sails_"): sails(q[6:], a.scale, threads=a.threads)
