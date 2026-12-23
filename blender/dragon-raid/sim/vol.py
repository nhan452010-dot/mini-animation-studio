"""Volumetric elements for the compositor: Element (one cached simulation), Stage (the instances of one picture) with render, lights and transmit. See sim/elements.py for the library."""
import collections, ctypes, json, os
import numpy as np, lz4.block

VOL = os.environ.get("DRAGON_WORK", "/home/user/work/dragon") + "/vol"; _fp = ctypes.POINTER(ctypes.c_float); _lib = None
RAMPS = dict(fire=0, violet=1)
WILD = dict(edge=(0, 6, 1.5, 1.5, 0, 0), foot=1.1)
LOOK = dict(wildfire_a=WILD, wildfire_b=WILD, roof=dict(ext=1.5, edge=(0, 9, 5, 2, 2.8, 6)), roofx=dict(ext=1.5, edge=(2.5, 5, 0, 8, 2.8, 6)), roofy=dict(ext=1.5, edge=(2.5, 5, 0, 8, 2.8, 6)), collapse=dict(edge=(0, 3, 1.5, 1, 0, 3)), breath=dict(edge=(0, 6, 2.5, 2.5, 2, 8)), dust=dict(ext=1.6), wash=dict(ext=.9), column=dict(ext=.35, edge=(0, 32, 10, 10, 0, 40)), trail=dict(ext=3.0, edge=(1.8, 1.8, 1.8, 1.8, 0, 8)), wake=dict(ext=3.0, edge=(0, 9, 2.4, 2.4, 1.8, 2.4), mip=1, soft=.5), violet=dict(fext=1.5, ext=3.0, foot=.30), vstream=dict(tip=(3.0, 5.4), fext=1.5, ext=2.4, mip=1, soft=.28, hot=.6), vtail=dict(tip=(3.6, 6.0), fext=1.5, ext=2.4, mip=1, soft=.22, hot=.6), vjet=dict(fext=1.5, ext=2.4, mip=1, soft=.10, hot=2.2), blast=dict(fext=1.6), glass=dict(fext=6.0, ext=12.0, peel=.03, hollow=(.35, 1.5)))          # extinction 1/m per unit of density (default 2.6) and of flame (default 0.8); edge: widths in metres over which the density fades towards the six sides of the box; foot: height in metres above the source below which the flames thin out in uneven tongues instead of standing on a flat floor; mip: read reduced grids where a pixel covers several voxels (thin flames far away would flicker as dots); soft: metres over which the element thins out in front of the surface that cuts it off; tip: the flames dissolve between these two distances along the x axis instead of ending in long threads; hollow: no smoke within the first and all of it beyond the second distance from the x axis; peel: metres cut away at the x+ wall, where a film of still gas sticks to it; hot: extra brightness at the root (x = 0), gone after a metre or two


class InstC(ctypes.Structure):
    _fields_ = [("g", ctypes.c_void_p), ("vox", ctypes.c_float), ("org", ctypes.c_float * 3), ("W2L", ctypes.c_float * 12), ("L2W", ctypes.c_float * 12), ("sd", ctypes.c_float), ("sf", ctypes.c_float), ("ext", ctypes.c_float), ("fext", ctypes.c_float), ("dens", ctypes.c_float), ("emis", ctypes.c_float), ("fade", ctypes.c_float), ("smoke", ctypes.c_float * 3), ("ramp", ctypes.c_int), ("bend", ctypes.c_float * 4), ("mip", ctypes.c_int), ("soft", ctypes.c_float), ("hot", ctypes.c_float)]


def lib():
    """The compiled marcher (built on demand)."""
    global _lib
    if _lib is None:
        try: from sim.elements import build, OUT
        except ImportError: from elements import build, OUT
        build(("vol.so",)); _lib = ctypes.CDLL(OUT + "/vol.so"); _lib.grid_make.restype = _lib.stage_make.restype = ctypes.c_void_p
    return _lib


def _p(a): return a.ctypes.data_as(ctypes.c_void_p)
def _v(x): return np.ascontiguousarray(x, np.float32)


class Element:
    """One cached simulation: frames, n (cells), size and origin (local metres), voxel."""
    cache = collections.OrderedDict(); limit = 1.2e9                                   # decoded grids shared by all elements, bytes

    def __init__(self, name):
        self.name = name; self.look = name if name in LOOK else name.split("_t")[0]; m = json.load(open(f"{VOL}/{name}/meta.json")); self.meta = m; self.frames = m["frames"]; self.voxel = m["voxel"]; self.n = m["n"]; self.origin = np.array(m["origin"], float); self.size = np.array(m["n"]) * self.voxel; self.up = np.array(m["up"], float); self.path = f"{VOL}/{name}/frames.bin"; self._span = None

    def raw(self, i):
        """Codes of frame i: (2, nx, ny, nz) uint8 (density, flame)."""
        a, la, b, lb = self.meta["offsets"][i]; N = int(np.prod(self.n)); o = np.empty(2 * N, np.uint8)
        with open(self.path, "rb") as f: f.seek(a); d = f.read(la + lb)
        o[:N] = np.frombuffer(lz4.block.decompress(d[:la], uncompressed_size=N), np.uint8); o[N:] = np.frombuffer(lz4.block.decompress(d[la:], uncompressed_size=N), np.uint8); o = o.reshape(2, *self.n)
        for s, w in enumerate(LOOK.get(self.look, {}).get("edge", ())):
            if w: k = int(w / self.voxel); t = (np.arange(k) + .5) / k; f = np.sqrt(t * t * (3 - 2 * t)).astype(np.float32); v = np.moveaxis(o[0], s // 2, 0); v = v[::-1] if s % 2 else v; v[:k] = v[:k] * f[:, None, None] + .5
        if q := LOOK.get(self.look, {}).get("peel"): q = int(np.ceil(q / self.voxel)); o[:, -q:] = 0
        if h := LOOK.get(self.look, {}).get("tip"): t = np.clip(((np.arange(self.n[0]) + .5) * self.voxel + self.origin[0] - h[0]) / (h[1] - h[0]), 0, 1); o[1] = o[1] * (1 - t * t * (3 - 2 * t)).astype(np.float32)[:, None, None] + .5
        if h := LOOK.get(self.look, {}).get("hollow"): y, z = np.meshgrid(*((np.arange(self.n[a]) + .5) * self.voxel + self.origin[a] for a in (1, 2)), indexing="ij"); t = np.clip((np.hypot(y, z) - h[0]) / (h[1] - h[0]), 0, 1); o[0] = o[0] * (t * t * (3 - 2 * t)).astype(np.float32) + .5
        if h := LOOK.get(self.look, {}).get("foot"):
            from lib.geo import fbm
            k = int((1.6 * h - self.origin[2]) / self.voxel); x, y = np.meshgrid(*((np.arange(n) + .5) * self.voxel / h for n in self.n[:2]), indexing="ij"); t = np.clip((((np.arange(k) + .5) * self.voxel + self.origin[2]) / h - (.55 + 1.1 * fbm(np.stack([x / 1.2 - i * .03, y / .8, x * 0 + i * .05], -1), 3).clip(-.5, .5))[..., None]) / .55 + .5, 0, 1); o[:, :, :, :k] = o[:, :, :, :k] * np.sqrt(t * t * (3 - 2 * t))[None].astype(np.float32) + .5
        return o

    def span(self):
        """Range along the longest axis (local metres) that holds the flames over the whole simulation (empty when there are none); fixed slots for Stage.lights."""
        if self._span is None:
            ax = int(np.argmax(self.size)); p = sum(np.moveaxis(self.raw(i)[1, ::2, ::2, ::2].astype(np.float32) ** 2, ax, 0).reshape((self.n[ax] + 1) // 2, -1).sum(1) for i in range(0, self.frames, max(1, self.frames // 12)))
            c = np.cumsum(p) / max(p.sum(), 1e-9); a, b = np.searchsorted(c, (.01, .99)); self._span = (self.origin[ax] + 2 * a * self.voxel, self.origin[ax] + (2 * b + 2) * self.voxel) if p.sum() > 0 else ()
        return self._span

    def grid(self, frame):
        """Decoded grid handle at a (fractional, clamped) frame, kept in a small shared cache."""
        t = min(max(float(frame), 0.0), self.frames - 1.0); i = int(t); w = round((t - i) * 64) / 64; key = (self.name, i, w); c = Element.cache
        if key in c: c.move_to_end(key); return c[key]
        a = self.raw(i); b = self.raw(i + 1) if w > 0 else a; h = _Grid(lib().grid_make(_p(a), _p(b), ctypes.c_float(w), (ctypes.c_int * 3)(*self.n)), a.size * 1.6); c[key] = h
        while sum(g.bytes for g in c.values()) > Element.limit and len(c) > 1: c.popitem(last=False)
        return h


class _Grid:
    def __init__(self, h, b): self.h = h; self.bytes = b
    def __del__(self): _lib.grid_free(ctypes.c_void_p(self.h))


class Stage:
    """The volumes of one picture. Add instances, then render, lights and transmit in any order."""

    def __init__(self): self.items = []; self.lamps = []; self._st = None; self._key = None; self._lit = False

    def add(self, el, frame, M, dens=1.0, emis=1.0, ramp="fire", smoke=(.05, .045, .04), fade=1.0, bend=(0, 0, 0, 0)):
        """Place element `el` at `frame` with M (4x4, local metres -> world). dens scales smoke, emis flame radiance, fade everything; smoke is its scattering colour (albedo). Before frame 0 it is empty, after the last frame it is held. bend (b0, b1, b2, b3): the element follows a curve along its x axis, y += b0 x^2 + b1 x^3 and z += b2 x^2 + b3 x^3 for x > 0."""
        if frame < 0 or fade <= 0: return
        M = np.asarray(M, float); g = el.grid(frame); lk = LOOK.get(el.look, {}); inv = np.linalg.inv(M); c = InstC(g.h, el.voxel, tuple(el.origin), tuple(inv[:3].ravel()), tuple(M[:3].ravel()), el.meta["sdens"], el.meta["sflame"], lk.get("ext", 2.6), lk.get("fext", .8), dens, emis, fade, tuple(smoke), RAMPS[ramp], tuple(float(b) for b in bend), int(lk.get("mip", 0)), lk.get("soft", 0) * float(np.cbrt(abs(np.linalg.det(M[:3, :3])))), lk.get("hot", 0)); self.items.append((c, g, el, M)); self._free()

    def _free(self):
        if self._st: lib().stage_free(ctypes.c_void_p(self._st))
        self._st = self._key = None; self._lit = False

    def __del__(self): self._free()

    def _make(self, sun=None):
        k = None if sun is None else tuple(np.round(np.asarray(sun, float) / np.linalg.norm(sun), 7))
        if self._st is None or (k is not None and k != self._key): self._free(); k = k or (0., 0., 1.); s = _v(k); self._st = lib().stage_make((InstC * max(1, len(self.items)))(*[i[0] for i in self.items]), len(self.items), _p(s)); self._key = k
        return ctypes.c_void_p(self._st)

    def render(self, cam, W, H, scale=.5, sun_dir=(0, 0, 1), sun_rgb=(0, 0, 0), sky_rgb=(.1, .1, .1), zmin=None, zmax=None, haze=None, step=1.0, seed=0, cross=True):
        """Premultiplied linear radiance + alpha, (H, W, 4) float32, of the slab zmin..zmax (camera-axis depth: None, float or (H, W) map). sun_dir points to the sun; haze: 12 floats or a structure laid out as Haze in comp/common.hpp; cross: flames (and self.lamps: x, y, z, power rgb, radius) also light the smoke of the other elements."""
        out = np.zeros((H, W, 4), np.float32)
        if not self.items: return out
        p, R, f, cx, cy = cam; c = _v(np.concatenate([np.ravel(p), np.ravel(R), [f, cx, cy]])); w, h = max(1, round(W * scale)), max(1, round(H * scale)); a = [None, None]; z = [0.0, 1e9]
        for i, q in enumerate((zmin, zmax)):
            if q is not None and np.ndim(q): a[i] = _v(q); assert a[i].shape == (H, W)
            elif q is not None: z[i] = min(float(q), 1e9)
        if cross: self._cross(sun_dir)
        hz = None if haze is None else ctypes.cast(ctypes.byref(haze), ctypes.c_void_p) if isinstance(haze, ctypes.Structure) else _p(hv := _v(haze)); s, k = _v(sun_rgb), _v(sky_rgb)
        lib().stage_render(self._make(sun_dir), _p(c), W, H, w, h, _p(s), _p(k), None if a[0] is None else _p(a[0]), None if a[1] is None else _p(a[1]), ctypes.c_float(z[0]), ctypes.c_float(z[1]), hz, ctypes.c_float(step), int(seed), _p(out)); return out

    def _cross(self, sun):
        """Add the light of every flame, and of extra lamps, to the smoke of the other elements (once per built stage)."""
        st = self._make(sun)
        if self._lit: return
        L, own = self.lights(per=2, owner=True); X = np.array(self.lamps, np.float32).reshape(-1, 7); L = np.ascontiguousarray(np.concatenate([L, X])); own = np.concatenate([own, np.full(len(X), -1)]).astype(np.int32); self._lit = True
        if len(L): lib().stage_glow(st, _p(L), _p(own), len(L))

    def lights(self, n=6, per=None, items=None, owner=False):
        """Point lights that stand for the flames: (k, 7) x, y, z, power r, g, b, radius. Irradiance at distance d is power * cos / (4 pi (d^2 + radius^2)). Fixed soft slots along each element's longest axis, so they move and dim smoothly. per: lights per element instead of n in total; items: only these instances; owner: also return the index of the element of every light."""
        out = []; own = []; per = per or max(1, round(n / max(1, len(self.items)))); st = self._make()
        for i, (c, g, el, M) in enumerate(self.items):
            if not el.span() or (items is not None and i not in items): continue
            q = (ctypes.c_int * 3)(); lib().stage_emission(st, i, q, None); e = np.empty((*q, 4), np.float32); lib().stage_emission(st, i, q, _p(e)); s = np.cbrt(abs(np.linalg.det(M[:3, :3]))); h = 4 * el.voxel; ax = int(np.argmax(el.size)); X = [el.origin[a] + (np.arange(q[a]) + .5) * h for a in range(3)]
            x0, x1 = el.span(); t = np.clip((X[ax] - x0) / (x1 - x0) * per - .5, 0, per - 1); hat = np.maximum(0, 1 - abs(t[None] - np.arange(per)[:, None]))
            lum = e[..., :3].sum(-1); cen = [np.moveaxis(lum, a, 0).reshape(q[a], -1).sum(1) for a in range(3)]
            for k in range(per):
                w = hat[k].reshape([-1 if a == ax else 1 for a in range(3)]); E = lum * w; tot = E.sum(); P = np.einsum("ijkc,ijk->c", e[..., :3], np.broadcast_to(w, E.shape)) * (h * s) ** 3 * 4 * np.pi
                mid = np.array([(X[a] * hat[k]).sum() / hat[k].sum() if a == ax else (X[a] * cen[a]).sum() / (cen[a].sum() + 1e-9) for a in range(3)]); eps = 1e-3; m = [np.moveaxis(E, a, 0).reshape(q[a], -1).sum(1) for a in range(3)]
                p = np.array([((X[a] * m[a]).sum() + eps * mid[a]) / (tot + eps) for a in range(3)]); var = [(((X[a] - p[a]) ** 2) * m[a]).sum() / (tot + eps) for a in range(3)]; r = np.sqrt(sum(var) / 3 + (.5 * h) ** 2) * s
                A = P.sum() / (40 * np.pi * (2 * r) ** 2 * np.pi + 1e-9); P = P / (1 + A); x = max(p[0], 0); p = p + np.array([0, x * x * (c.bend[0] + c.bend[1] * x), x * x * (c.bend[2] + c.bend[3] * x)]); own.append(i); out.append([*(M[:3, :3] @ p + M[:3, 3]), *P, r])                       # dense flames shine from their surface only
        L = np.array(out, np.float32).reshape(-1, 7); return (L, np.array(own, int)) if owner else L

    def transmit(self, P, sun_dir):
        """Sunlight transmittance through all volumes at world points P (n, 3)."""
        P = _v(P).reshape(-1, 3); out = np.ones(len(P), np.float32)
        if self.items: s = _v(np.asarray(sun_dir, float) / np.linalg.norm(sun_dir)); lib().stage_transmit(self._make(sun_dir), _p(P), ctypes.c_int64(len(P)), _p(s), _p(out))
        return out
