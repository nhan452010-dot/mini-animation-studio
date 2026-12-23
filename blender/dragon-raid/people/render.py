"""Render the villagers of one shot as depth-tagged light-group layers.
Usage: python people/render.py <shot> <first> <last> [--scale 1.0] [--spp 16] [--threads 2] [--shake f.npy] [--out dir] [--step n] [--bake] [--png]
Frames first..last-1. The performance (skeleton + cloth) is baked once into <work>/people/bake; --bake forces it and stops. --shake: (frames, 6) dx, dy, dz in metres, yaw (left +), pitch (up +), roll in radians.
Output npz: box (x0, y0, x1, y1), a, sun, sky, fire, z; gsun, gsky (half size, whole frame) for S02, S03, S08, S09."""
import argparse, io, os, pickle, sys, time, zipfile
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from people import cast, choreo, motion as mo
from people.body import B
from shots import timeline as tl
from assets import world as w

HERE = os.path.dirname(os.path.abspath(__file__)); BAKE = cast.WORK + "/bake"; LANE = ("S03", "S08", "S09"); FIRE = ("S07", "S08", "S09"); GROUND = ("S02", "S03", "S04", "S05", "S08", "S09"); DAY = dict(field="env_field.exr", lane="env_lane.exr")
SUN = (16.15, 12.0, 7.5); FCOL = (1., .42, .12)


def nframes(shot): return int(round((tl.SHOTS[shot][1] - tl.SHOTS[shot][0]) * tl.FPS))


def _bake_one(a):
    shot, i = a; f = f"{BAKE}/{shot}_{i:02d}"; show, G = choreo.SHOW[shot](); n, m = show[i]; t = time.time(); p = cast.build(n); d = cast.bake(p, m, choreo.wind(shot), G, list(range(nframes(shot)))); sim = d.pop("sim"); d["simnames"] = list(sim)
    for k, v in sim.items(): np.save(f"{f}_{k}.npy", v)
    pickle.dump(d, open(f + ".pkl", "wb"), 4); print("BAKE", shot, n, round(time.time() - t, 1), "s", flush=True)


def bake(shot, force=False, procs=2, only=None):
    """Bake whoever is missing (all of them with force)."""
    os.makedirs(BAKE, exist_ok=True); count = f"{BAKE}/{shot}.count"
    if force or not os.path.exists(count): show = choreo.SHOW[shot]()[0]; [cast.build(n) for n in {n for n, _ in show}]; open(count, "w").write(str(len(show)))
    n = int(open(count).read()); todo = [(shot, i) for i in range(n) if (only is None or i in only) and (force or not os.path.exists(f"{BAKE}/{shot}_{i:02d}.pkl"))]
    if todo:
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(procs) as P: P.map(_bake_one, todo, chunksize=1)
    return [load(shot, i) for i in (range(n) if only is None else only)]


def load(shot, i):
    d = pickle.load(open(f"{BAKE}/{shot}_{i:02d}.pkl", "rb")); d["sim"] = {k: np.load(f"{BAKE}/{shot}_{i:02d}_{k}.npy", mmap_mode="r") for k in d["simnames"]}; return d


def camera_at(shot, t, shake=None):
    """Position, rows (right, up, forward) and vertical field of view, with optional hand-held shake."""
    p, a, fov = tl.camera(shot, t); R = tl.cam_matrix(p, a)
    if shake is not None:
        f = np.clip(t * tl.FPS, 0, len(shake) - 1); s = np.array([np.interp(f, np.arange(len(shake)), shake[:, k]) for k in range(6)]); p = np.asarray(p) + s[:3]; r, u, f = R; f = f + np.tan(s[4]) * u - np.tan(s[3]) * r; R = tl.cam_matrix(p, p + f / np.linalg.norm(f), s[5])
    return np.asarray(p, float), R, fov


def cam4(p, R): M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = R[0], R[1], -R[2], p; return M


def fires(shot):
    """Fire lights: (position, aim, width, height, ignition time)."""
    g = lambda x, y, z: np.array([x, y, float(w.height(x, y)) + z])
    if shot == "S07": T0 = tl.SHOTS[shot][0]; return [(g(x, y, 2.0), g(x, y - 20, 1.2), 9., 3.4, t - T0) for t, x, y in tl.IGNITE]
    return [(g(s * 4.55, y, 3.0), g(0, y - 2.5, 1.2), 5., 3.6, -9.) for s, y in ((-1, 146.5), (1, 143.5), (-1, 157.5), (1, 155.), (-1, 168.5), (1, 167.))]


def write(path, **k):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for n, a in k.items(): b = io.BytesIO(); np.lib.format.write_array(b, np.ascontiguousarray(a)); z.writestr(n + ".npy", b.getvalue())
    os.replace(path + ".tmp", path)


def islands(a, pad=20, cell=16):
    """Merged pixel boxes around everything that is not empty, so that the denoiser skips empty sky."""
    from scipy.ndimage import label, find_objects
    h, w = a.shape; H, W = -(-h // cell), -(-w // cell); m = np.zeros((H * cell, W * cell), bool); m[:h, :w] = a > 0; m = m.reshape(H, cell, W, cell).any((1, 3)); L, n = label(m, np.ones((3, 3))); B_ = [[max(0, s[0].start * cell - pad), max(0, s[1].start * cell - pad), min(h, s[0].stop * cell + pad), min(w, s[1].stop * cell + pad)] for s in find_objects(L)]; i = 0
    while i < len(B_):
        for j in range(i + 1, len(B_)):
            p, q = B_[i], B_[j]
            if p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]: B_[i] = [min(p[0], q[0]), min(p[1], q[1]), max(p[2], q[2]), max(p[3], q[3])]; B_.pop(j); i = -1; break
        i += 1
    return B_


def clean(E, groups):
    """Denoise the light groups with shared auxiliary passes (balanced quality, which is enough for these small areas). Returns {group: rgb}, alpha."""
    from lib import oidn
    a = E["Combined"][..., 3]; out = {g: np.zeros(a.shape + (3,), np.float32) for g in groups}
    for y0, x0, y1, x1 in islands(a):
        cut = lambda k: oidn._c(E[k][y0:y1, x0:x1]); al, no = cut("Denoising Albedo"), cut("Denoising Normal"); A, N = np.empty_like(al), np.empty_like(no); oidn._run({"albedo": al}, A, hdr=False, quality=5); oidn._run({"normal": no}, N, hdr=False, quality=5)
        for g in groups: c = cut(f"Combined_{g}"); o = np.empty_like(c); oidn._run({"color": c, "albedo": A, "normal": N}, o, True, True, quality=5); out[g][y0:y1, x0:x1] = o
    return out, a


class Stage:
    """One persistent Blender scene for a shot."""

    def __init__(s, shot, scale, spp, threads):
        import bpy
        from lib import bl
        from people import scene
        s.bpy, s.bl, s.sc, s.shot, s.spp = bpy, bl, scene, shot, spp; s.W, s.H = int(tl.W * scale), int(tl.H * scale); sc = bl.reset(); s.scene = sc; sc.render.threads_mode = "FIXED"; sc.render.threads = threads; sc.render.fps = tl.FPS; r = sc.render; r.use_motion_blur = True; r.motion_blur_shutter = .5; r.motion_blur_position = "CENTER"; sc.cycles_curves.shape = "RIBBONS"; c = sc.cycles; c.max_bounces = 3; c.diffuse_bounces = 1; c.glossy_bounces = 1; c.adaptive_threshold = .05; c.transparent_max_bounces = 4; sc.frame_set(1)
        s.data = bake(shot); M = scene.materials(); people = {}; s.pup = []
        for i, d in enumerate(s.data): p = people.setdefault(d["name"], cast.build(d["name"])); s.pup.append(scene.Puppet(p, d, M, f"{d['name']}{i}"))
        s.prox = scene.proxies(shot); L = tl.LIGHT[shot]["sun"]; bl.sun(w.sun_dir(*L), tuple(np.array(SUN) / SUN[0]), SUN[0], group="sun"); bl.world_env(cast.WORK + "/../" + DAY["lane" if shot in LANE else "field"], 1., group="sky"); s.fire = []
        if shot in FIRE:
            sc.cycles.use_light_tree = True
            for i, (p, a, x, y, t0) in enumerate(fires(shot)): A = bpy.data.lights.new(f"fire{i}", "AREA"); A.shape = "RECTANGLE"; A.size, A.size_y, A.color = x, y, FCOL; o = bl.obj(f"fire{i}", A, bl.look(p, a), lightgroup="fire"); o.visible_camera = False; s.fire.append((o, t0, i))
        s.cam = bl.camera(np.eye(4), vfov=50); s.groups = ("sun", "sky", "fire") if shot in FIRE else ("sun", "sky")

    def light(s, t):
        for o, t0, i in s.fire: k = min(1, max(0, (t - t0) / .7)) ** 1.5; fl = 1 + .16 * np.sin(17. * t + 2.1 * i) + .11 * np.sin(29. * t + 4.7 * i) + .07 * np.sin(47. * t + i); o.data.energy = max(1e-3, 2827. * k * fl); o.hide_render = k <= 0

    def objs(s, q): return q.ob + [q.eye] + [o for o, _ in q.rigid] + [o for o, _ in q.tools]

    def shoot(s, W, H, spp, box, passes, tmp, groups):
        """Render a pixel box (x0, y0, x1, y1) of a W x H frame."""
        r = s.scene.render; s.bl.setup_render(W, H, spp, passes=passes, groups=groups, threshold=.04); x0, y0, x1, y1 = box; r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0 / W, x1 / W, 1 - y1 / H, 1 - y0 / H; s.bl.render_exr(tmp, None); E = s.bl.read_exr(tmp); os.remove(tmp); return E

    def frame(s, j, shake, out, png=False):
        t = j / tl.FPS; bl = s.bl; cams = [camera_at(s.shot, t + d, shake) for d in (-1 / 120, 1 / 120)]; p, R, fov = camera_at(s.shot, t, shake); s.scene_cam = (p, R, fov); s.sc.key(s.cam, [cam4(c[0], c[1]) for c in cams]); s.cam.data.lens = 18. / np.tan(np.radians(fov) / 2); s.light(t); W, H = s.W, s.H; f = tl.fpx(fov, H); lo, hi = np.array([1e9, 1e9]), np.array([-1e9, -1e9]); seen = []
        for q in s.pup:
            P = q.points(j).reshape(-1, 3); c = (P - p) @ R.T; z = c[:, 2]; front = z > .35; ok = False
            if front.any():
                x = np.column_stack([W / 2 + f * c[front, 0] / z[front], H / 2 - f * c[front, 1] / z[front]]); m = np.minimum(.32 * f / z[front], .6 * W)[:, None]; a, b = (x - m).min(0), (x + m).max(0); ok = a[0] < W and b[0] > 0 and a[1] < H and b[1] > 0
                if ok: lo, hi = np.minimum(lo, a), np.maximum(hi, b)
            near = z.max() > -1. and np.abs(c[:, 0]).min() < 12; vis = ok or near; seen.append(ok)
            if vis: q.pose(j)
            for o in s.objs(q): o.hide_render = not vis
        path = f"{out}/{j:04d}.npz"; tmp = f"{out}/_{j:04d}_{os.getpid()}.exr"; os.makedirs(out, exist_ok=True); S = tl.W / W
        if not any(seen): z = np.zeros((1, 1, 3), "f2"); write(path, box=np.array([0, 0, 1, 1]), a=z[..., 0], sun=z, sky=z, fire=z, z=np.full((1, 1), 6e4, "f2")); return
        x0, y0 = np.maximum(np.floor(lo), 0).astype(int); x1, y1 = np.minimum(np.ceil(hi), (W, H)).astype(int); E = s.shoot(W, H, s.spp, (x0, y0, x1, y1), ("z", "albedo", "normal"), tmp, s.groups); C, a = clean(E, s.groups); z = E["Depth"]
        from scipy.ndimage import distance_transform_edt
        hole = z > 1e4
        if hole.any() and not hole.all(): i = distance_transform_edt(hole, return_distances=False, return_indices=True); z = np.where(a > 0, z[tuple(i)], 6e4)
        z = np.minimum(z, 6e4); use = np.argwhere(a > 1e-3); (v0, u0), (v1, u1) = (use.min(0), use.max(0) + 1) if len(use) else ((0, 0), (1, 1)); cut = lambda A: A[v0:v1, u0:u1].astype("f2"); m = (a > 0)[..., None]; C = {g: np.maximum(np.nan_to_num(v), 0) * m for g, v in C.items()}; C.setdefault("fire", np.zeros_like(C["sun"])); D = dict(box=np.round(np.array([x0 + u0, y0 + v0, x0 + u1, y0 + v1]) * S).astype(int), a=cut(a), z=z[v0:v1, u0:u1].astype("f2"), **{g: cut(C[g]) for g in ("sun", "sky", "fire")})
        if s.shot in GROUND: D["gsun"], D["gsky"] = s.shadows(tmp, (p, R, f), j)
        write(path, **D)
        if png: k = tl.LIGHT[s.shot]; I = C["sun"] * k["ksun"] + C["sky"] * k["ksky"] + C["fire"] * .5; bg = np.array([.35, .42, .5]) * (.8 if s.shot not in FIRE else .25); F = np.ones((H, W, 3)) * bg; F[y0:y1, x0:x1] = I + (1 - a[..., None]) * bg; bl.save_png(f"{out}/{j:04d}.png", bl.tonemap(F, .42 if s.shot not in FIRE else .8))

    def shadows(s, tmp, cam, j):
        """Sun and sky light on bare ground with the people divided by the same without them (half size)."""
        p, R, f = cam; W, H = s.W // 2, s.H // 2; f = f / 2; pts = np.concatenate([q.points(j).reshape(-1, 3) for q in s.pup]); g = pts.copy(); g[:, 2] = w.height(g[:, 0], g[:, 1]); d = w.sun_dir(*tl.LIGHT[s.shot]["sun"]); sh = g - np.array([d[0], d[1], 0]) / np.tan(np.arcsin(d[2])) * np.maximum(pts[:, 2:] - g[:, 2:], 0); sh[:, 2] = w.height(sh[:, 0], sh[:, 1]); q = np.concatenate([g, sh]); c = (q - p) @ R.T; ok = c[:, 2] > .5; one = np.ones((H, W, 3), "f2"); gs, gk = one.copy(), one.copy()
        if not ok.any(): return gs, gk
        x = np.column_stack([W / 2 + f * c[ok, 0] / c[ok, 2], H / 2 - f * c[ok, 1] / c[ok, 2]]); m = np.minimum(.5 * f / c[ok, 2], 120)[:, None]; x0, y0 = np.clip((x - m).min(0), 0, (W, H)).astype(int); x1, y1 = np.clip((x + m).max(0), 0, (W, H)).astype(int)
        if x1 - x0 < 8 or y1 - y0 < 8: return gs, gk
        x0, y0, x1, y1 = x0 // 4 * 4, y0 // 4 * 4, x1 // 4 * 4, y1 // 4 * 4; hid = [o.hide_render for o, _, _ in s.fire]
        for o, _, _ in s.fire: o.hide_render = True
        obs = [o for q in s.pup for o in s.objs(q)]
        for o in obs: o.visible_camera = False
        s.prox[0].visible_camera = True; r = s.scene.render; r.use_motion_blur = False; gr = ("sun", "sky"); A = s.shoot(W, H, 12, (x0, y0, x1, y1), ("albedo", "normal"), tmp, s.groups); keep = [o.hide_render for o in obs]
        for o in obs: o.hide_render = True
        B_ = s.shoot(W, H, 12, (x0, y0, x1, y1), ("albedo", "normal"), tmp, s.groups)      # same size and seed: the two pictures differ only where somebody shades the ground
        for o, h in zip(obs, keep): o.hide_render = h; o.visible_camera = True
        for (o, _, _), h in zip(s.fire, hid): o.hide_render = h
        s.prox[0].visible_camera = False; r.use_motion_blur = True; a, _ = clean(A, gr); b, _ = clean(B_, gr); al = A["Combined"][..., 3:] > .5
        for G, k in ((gs, "sun"), (gk, "sky")): n = a[k].shape; u, v = a[k].mean(-1), b[k].mean(-1); e = .02 * np.median(v) + 1e-6; q = np.where(v > e * 3, (u + e) / (v + e), 1.); q = np.clip(q, 0, 1); q = np.where(q > .94, 1 + (q - 1) * smoothfade(q), q); G[y0:y0 + n[0], x0:x0 + n[1]] = np.where(al, q[..., None], 1)
        return gs, gk


def smoothfade(q): t = np.clip((1. - q) / .06, 0, 1); return t * t * (3 - 2 * t) * (q < 1)


def main():
    a = argparse.ArgumentParser(); a.add_argument("shot"); a.add_argument("first", type=int, nargs="?", default=0); a.add_argument("last", type=int, nargs="?", default=None); a.add_argument("--scale", type=float, default=1.); a.add_argument("--spp", type=int, default=16); a.add_argument("--threads", type=int, default=2); a.add_argument("--shake"); a.add_argument("--out"); a.add_argument("--step", type=int, default=1); a.add_argument("--bake", action="store_true"); a.add_argument("--only", help="comma list of person indices for --bake"); a.add_argument("--png", action="store_true"); a.add_argument("--skip", action="store_true", help="keep frames that exist"); a = a.parse_args()
    if a.bake: bake(a.shot, True, only=[int(x) for x in a.only.split(",")] if a.only else None); return
    t = time.time(); S = Stage(a.shot, a.scale, a.spp, a.threads); print("STAGE", a.shot, round(time.time() - t, 1), "s", flush=True); sh = np.load(a.shake) if a.shake else None; out = a.out or f"{cast.WORK}/{a.shot}"
    for j in range(a.first, min(a.last if a.last is not None else 10 ** 6, nframes(a.shot)), a.step):
        if a.skip and os.path.exists(f"{out}/{j:04d}.npz"): continue
        t = time.time(); S.frame(j, sh, out, a.png); import resource; print("FRAME", a.shot, j, round(time.time() - t, 1), "s", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, "MB", flush=True)


if __name__ == "__main__": main()
