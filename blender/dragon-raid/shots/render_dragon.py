"""Dragon layers with light groups: python shots/render_dragon.py <shot> <first> <last> [--step 1] [--scale 1] [--spp 16] [--threads 2] [--lod hi|lo] [--out DIR]
One file per frame: <out>/<frame:04d>.npz with box (x0, y0, x1, y1 in frame pixels at --scale), one half-float (h, w, 3) image per group, alpha a and depth z.
Groups: base (sun and sky, already weighted with LIGHT of the shot), violet (own wounds and eyes), fire (burning village or field), maw (light from its own jaws)."""
import argparse, os, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from assets import dragon as dg, dragon_skin as ds, world as w
from shots import dragon as sd, timeline as T, plates as P

WORK = os.environ.get("DRAGON_WORK", "/home/user/work/dragon"); ORANGE = (1.0, .42, .11)
GLOW = [((7.6, .75, -5.0), 130, .7), ((2.0, 3.7, -1.3), 80, .5), ((2.0, -3.7, -1.0), 80, .5), ((9.6, 2.6, .2), 36, .4), ((12.0, -2.4, .0), 30, .4), ((-4.8, 4.5, -2.2), 50, .5), ((-4.6, -4.5, -1.8), 50, .5)]      # lamps just outside the largest wounds (rest space), watts, radius
GROUPS = dict(S05=("sun", "sky", "violet"), S06=("sun", "sky", "violet"), S07=("sun", "sky", "violet", "fire", "maw"), S08=("sun", "sky", "violet", "fire"), S09=("sun", "sky", "violet", "fire", "maw"), S10=("sun", "sky", "violet", "fire", "maw"))


class Stage:
    """One Blender scene that is re-posed for every frame."""

    def __init__(self, shot, scale=1.0, spp=16, threads=2, lod="hi", blur=True, groups=None):
        from lib import bl; import bpy, pickle
        self.bl, self.bpy, self.shot, self.S, self.blur = bl, bpy, shot, scale, blur; p = f"{WORK}/dragon{'' if lod == 'hi' else '_lo'}.pkl"
        if not os.path.exists(p): D = dg.build(**(dict(h=.075) if lod == "hi" else dict(h=.15, dens=.62))); pickle.dump(D, open(p + ".new", "wb"), 4); os.replace(p + ".new", p)
        self.D = pickle.load(open(p, "rb")); self.rig = dg.Rig(self.D); topo = dg.topology(self.D); self.sc = sc = bl.reset(); self.mats = ds.materials(bl); self.groups = groups or GROUPS[shot]; self.cache = {}; X = self.points(0 if T.dragon_path(shot, 0) is not None else 1); self.ob = {}
        for m in self.mats: m.cycles.emission_sampling = "NONE"
        for k, v in X.items(): t = topo[k]; me = bl.mesh_from_arrays(k, v, t["T"], t["Q"], t["TM"], t["QM"], t["A"], self.mats); me.attributes.new("velocity", "FLOAT_VECTOR", "POINT"); self.ob[k] = bl.obj(k, me, lightgroup="violet")
        self.nodes = [n for m in self.mats for n in m.node_tree.nodes if n.name.startswith(("TIME", "GLOW"))]; sun = T.LIGHT[shot]["sun"]; bl.sun(w.sun_dir(*sun), (1, .743, .466), 16.1, angle_deg=6.0, group="sun"); bl.world_env(P.env("storm", sun), 1.0, group="sky"); bl.sun((.15, -.35, -1), (1, .74, .40), 2.2 if shot in ("S05", "S06", "S07") else .8, angle_deg=130, group="sky", name="bounce"); self.lamps = {}; self.lights(); bl.setup_render(64, 64, spp, groups=self.groups, threshold=.05, min_spp=min(6, spp)); sc.render.threads_mode = "FIXED"; sc.render.threads = threads; sc.render.fps = T.FPS; sc.render.use_motion_blur = blur; sc.render.motion_blur_position = "CENTER"; self.shutter(sc); sc.cycles.max_bounces = 3; sc.cycles.transparent_max_bounces = 12; self.cam = None

    def shutter(self, sc, open_=.68, ramp=.38):
        """Exposure of about half a frame that opens and closes gradually: what glows leaves streaks with soft ends, not bars."""
        sc.render.motion_blur_shutter = open_; m = sc.render.motion_blur_shutter_curve; c = m.curves[0]
        while len(c.points) > 2: c.points.remove(c.points[1])
        c.points[0].location, c.points[1].location = (0, 0), (1, 0)
        for x in (ramp, 1 - ramp): c.points.new(x, 1)
        for q in c.points: q.handle_type = "AUTO_CLAMPED"
        m.update()

    def points(self, f):
        """Posed vertices of a frame (fractional frames allowed), with a small cache for the velocities."""
        k = round(f * 100)
        if k not in self.cache:
            t = f / T.FPS; X = self.rig.pose(sd.pose(self.shot, t), t); self.cache[k] = {q: np.asarray(v, np.float32) for q, v in X.items()}
            for q in sorted(self.cache)[:-3]: del self.cache[q]
        return self.cache[k]

    def lamp(self, name, group, energy, radius, color=ORANGE):
        L = self.bpy.data.lights.new(name, "POINT"); L.energy = energy; L.color = color; L.shadow_soft_size = radius; o = self.bl.obj(name, L, lightgroup=group); o.visible_camera = False; self.lamps[name] = o; return o

    def lights(self):
        """Fire around the dragon, per shot; positions that move are set in frame()."""
        g = lambda x, y, dz: (x, y, float(w.height(x, y)) + dz)
        for i, (q, e, r) in enumerate(GLOW): self.lamp(f"v{i}", "violet", e, r, (.52, .07, 1.0))
        if self.shot in ("S09", "S10"):
            for i, (x, y, yaw, k) in enumerate(w.HOUSES):
                if i in P.BURNT:
                    for dx, dz, e, r in ((0, 7.6, 5200, 1.7), (-np.sign(x) * 3.6, 3.0, 1300, .7)): self.lamp(f"f{i}{dz}", "fire", e * P.BURNT[i], r).location = g(x + dx, y, dz)
            for i, (x, y, dz, e) in enumerate(((-13, 176, 5.5, 45000), (14, 177, 5.5, 45000), (4, 192, 9, 40000), (-11, 171, 17, 22000), (13, 172, 18, 22000), (-9, 134, 5.5, 1300), (10, 133, 5.5, 1300))): self.lamp(f"b{i}", "fire", e, 3.0).location = g(x, y, dz)      # mostly from behind: lit edges and glowing wing webs
            self.lamp("maw", "maw", 3600, .24)
        if self.shot == "S08":
            for i, (x, y) in enumerate(((-30, 170), (-9, 172), (9, 178), (30, 172), (-22, 205), (20, 210), (0, 225))): self.lamp(f"b{i}", "fire", 240000, 5.0).location = g(x, y, 14)
        if self.shot == "S07":
            for i in range(4): self.lamp(f"j{i}", "maw", (9000, 26000, 42000, 60000)[i], (.4, 1.2, 2.2, 3.4)[i])
            for i, (gt, x, y) in enumerate(T.IGNITE): self.lamp(f"b{i}", "fire", 0, 5.0).location = g(x, y, 5)

    def frame(self, f, spp=None):
        """Render frame f. Returns box, group images, alpha, depth, or None when the dragon is out of the picture."""
        from comp import comp as c; from mathutils import Matrix
        bl, sc, t = self.bl, self.sc, f / T.FPS
        if sd.pose(self.shot, t) is None: return None
        X = self.points(f); s = sd.state(self.shot, t); cam, pos, R, fp = c.camera(self.shot, t, self.S); Wf, Hf = int(T.W * self.S), int(T.H * self.S); near = self.blur and self.shot in c.FOLLOW; V1 = self.points(f + (.25 if near else 1)) if self.blur else None; V0 = None if not self.blur else self.points(f - .25) if near else self.points(f - 1) if f and sd.pose(self.shot, (f - 1) / T.FPS) is not None else None; lo, hi = np.array([1e9, 1e9]), np.array([-1e9, -1e9])
        # V0 and V1 come from the neighbouring moments themselves, never from what happened to be rendered before: same picture, same blur
        def seen(x, n):          # the camera follows the dragon: movement relative to the lens
            _, o, Q, _ = c.camera(self.shot, (f + n) / T.FPS, self.S); return (pos + (x - o) @ Q.T @ R).astype(np.float32)
        for k, v in X.items():
            vel = None
            if self.blur: a, b = V1[k], None if V0 is None else V0[k]
            if near: vel = (seen(a, .25) - seen(b, -.25)) * (4 * c.OPEN * T.FPS)          # exposed as long as the camera's own movement
            elif self.blur: vel = (a - b) * (T.FPS / 2) if b is not None else (a - v) * T.FPS
            me = self.ob[k].data; me.vertices.foreach_set("co", v.ravel()); a = me.attributes["velocity"]; a.data.foreach_set("vector", (vel if vel is not None else np.zeros_like(v)).ravel()); me.update()
            for off in ((-.25, .25) if vel is not None else (0,)):
                q = ((v if vel is None else v + vel * off / T.FPS) - pos) @ R.T; z = q[:, 2]; m = z > .15
                if m.any(): x, y = cam.cx + fp * q[m, 0] / z[m], cam.cy - fp * q[m, 1] / z[m]; lo = np.minimum(lo, [x.min(), y.min()]); hi = np.maximum(hi, [x.max(), y.max()])
        self.rig.pose(sd.pose(self.shot, t), t) if self.rig.head_frame is None or self.blur else None; x0, y0 = np.maximum(np.floor(lo) - 4, 0).astype(int); x1, y1 = np.minimum(np.ceil(hi) + 4, [Wf, Hf]).astype(int)
        if x1 - x0 < 4 or y1 - y0 < 4: return None
        for n in self.nodes: n.outputs[0].default_value = (t * .55 + 3.0) if n.name.startswith("TIME") else 1.0
        self.place(t, s); cd = dict(p=list(map(float, pos)), R=R.tolist(), f=fp, cx=float(cam.cx - x0), cy=float(cam.cy - y0), w=int(x1 - x0), h=int(y1 - y0)); old = self.cam; self.cam = P.bl_camera(bl, cd)
        if old is not None: self.bpy.data.objects.remove(old)
        sc.render.resolution_x, sc.render.resolution_y = cd["w"], cd["h"]
        if spp: sc.cycles.samples = spp
        tmp = f"{WORK}/dragon/_{self.shot}_{os.getpid()}.exr"; bl.render_exr(tmp); E = bl.read_exr(tmp); os.remove(tmp); G, al = bl.denoised_groups(E, self.groups); al = smooth(al); K = T.LIGHT[self.shot]; out = dict(base=G["sun"] * K["ksun"] + G["sky"] * K["ksky"], **{k: v for k, v in G.items() if k not in ("sun", "sky")}); return dict(box=np.array([x0, y0, x1, y1]), a=al, z=E["Depth"], **out)

    def place(self, t, s):
        """Lamps that follow the dragon: jaws and breath."""
        m, d = sd.mouth(self.rig)
        for i, (q, e, r) in enumerate(GLOW): self.lamps[f"v{i}"].location = tuple(self.rig.spine.map(np.array([q], float))[0])
        if "maw" in self.lamps: self.lamps["maw"].location = tuple(m - d * 1.9 - np.array([0, 0, .12]))      # deep in the throat, so that tongue and palate are lit from behind
        if "j0" in self.lamps:
            a = sd.aim_point(t); u = a - m; self.lamps["j0"].location = tuple(m + d * 1.5)
            for i, k in ((1, .22), (2, .55), (3, .93)): self.lamps[f"j{i}"].location = tuple(m + u * k + np.array([0, 0, 2.5]))
            g = t + T.SHOTS["S07"][0]
            for i, (gt, x, y) in enumerate(T.IGNITE): self.lamps[f"b{i}"].data.energy = 52000 * float(w.S(gt, gt + 1.6, g))


def smooth(al):
    """Coverage without its sampling noise: the edges of what moves fast would look dotted in front of bright clouds."""
    from lib import oidn; a = np.clip(oidn.denoise(np.repeat(al[..., None], 3, -1).astype(np.float32), hdr=False).mean(-1), 0, 1); a[(al > .9999) & (a > .97)] = 1; a[(al <= 0) & (a < .02)] = 0; return a.astype(np.float32)


def save(path, r):
    os.makedirs(os.path.dirname(path), exist_ok=True); np.savez(path + ".new.npz", box=r["box"], z=r["z"].astype(np.float32), **{k: np.clip(v, 0, 60000).astype(np.float16) for k, v in r.items() if k not in ("box", "z")}); os.replace(path + ".new.npz", path)


def main():
    a = argparse.ArgumentParser(); a.add_argument("shot"); a.add_argument("first", type=int); a.add_argument("last", type=int); a.add_argument("--step", type=int, default=1); a.add_argument("--scale", type=float, default=1.0); a.add_argument("--spp", type=int, default=16); a.add_argument("--threads", type=int, default=2); a.add_argument("--lod", default="hi"); a.add_argument("--out"); a.add_argument("--no-blur", action="store_true"); a = a.parse_args(); out = a.out or f"{WORK}/dragon/{a.shot}"; os.environ.setdefault("OMP_NUM_THREADS", str(a.threads)); os.makedirs(f"{WORK}/dragon", exist_ok=True); st = Stage(a.shot, a.scale, a.spp, a.threads, a.lod, not a.no_blur)
    for f in range(a.first, a.last, a.step):
        p = f"{out}/{f:04d}.npz"
        if os.path.exists(p): continue
        t = time.time(); r = st.frame(f)
        if r is not None: save(p, r)
        print("DRAGON", a.shot, f, "none" if r is None else r["box"].tolist(), round(time.time() - t, 1), "s", flush=True)


if __name__ == "__main__": main()
