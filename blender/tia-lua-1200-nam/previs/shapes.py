"""Plain bodies for the moving storyboard. A Mesh is a bag of flat triangles with a colour; `glow` is light that a surface gives off itself."""
from dataclasses import dataclass

import numpy as np


@dataclass
class Mesh:
    tri: np.ndarray       # (n, 3, 3) metres
    albedo: np.ndarray    # (n, 3)
    glow: np.ndarray      # (n, 3)
    water: np.ndarray     # (n,) bool: a surface that mirrors, at z = 0
    normal: np.ndarray    # (n, 3)

    @staticmethod
    def of(tri, albedo=(0.2, 0.2, 0.2), glow=(0, 0, 0), water=False) -> "Mesh":
        tri = np.asarray(tri, float).reshape(-1, 3, 3)
        n = len(tri)
        nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-30
        return Mesh(tri, np.broadcast_to(np.asarray(albedo, float), (n, 3)).copy(), np.broadcast_to(np.asarray(glow, float), (n, 3)).copy(), np.full(n, water), nn)

    def moved(self, by=(0, 0, 0), turn=0.0, scale=1.0) -> "Mesh":
        """Scaled, turned about z (degrees) and moved."""
        a = np.radians(turn)
        m = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        out = Mesh.of((self.tri * scale) @ m.T + np.asarray(by, float))
        out.albedo, out.glow, out.water = self.albedo, self.glow, self.water
        return out


def _flat(parts):
    for p in parts:
        if isinstance(p, (list, tuple)):
            yield from _flat(p)
        elif p is not None and len(p.tri):
            yield p


def join(*parts) -> Mesh:
    """One mesh from meshes and (nested) lists of meshes; None is skipped."""
    flat = list(_flat(parts))
    if not flat:
        return Mesh.of(np.zeros((0, 3, 3)))
    return Mesh(*(np.concatenate([getattr(p, k) for p in flat]) for k in ("tri", "albedo", "glow", "water", "normal")))


def quad(a, b, c, d, colour=(0.2, 0.2, 0.2), glow=(0, 0, 0), water=False) -> Mesh:
    a, b, c, d = (np.asarray(p, float) for p in (a, b, c, d))
    return Mesh.of([[a, b, c], [a, c, d]], colour, glow, water)


def ground(size, z=0.0, colour=(0.12, 0.12, 0.12), water=False, centre=(0, 0)) -> Mesh:
    x, y, s = centre[0], centre[1], size / 2
    return quad((x - s, y - s, z), (x + s, y - s, z), (x + s, y + s, z), (x - s, y + s, z), colour, water=water)


def box(lo, hi, colour=(0.2, 0.2, 0.2), glow=(0, 0, 0)) -> Mesh:
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    p = np.array([[x, y, z] for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], float)
    f = [(0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5), (4, 5, 7, 6), (0, 2, 3, 1)]
    return Mesh.of([[p[a], p[b], p[c]] for q in f for a, b, c in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))], colour, glow)


def beam(a, b, width, colour=(0.2, 0.2, 0.2), glow=(0, 0, 0)) -> Mesh:
    """A square bar from a to b."""
    return tube([a, b], [width / 2 * 1.2] * 2, colour, glow, 4)


def tube(path, radii, colour=(0.2, 0.2, 0.2), glow=(0, 0, 0), sides=10, caps=True) -> Mesh:
    """A round body along a path; radii per point. Bottles, trunks, limbs, robes, bowls."""
    p, r = np.asarray(path, float), np.asarray(radii, float)
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
    ref = np.where(np.abs(d[:, 2:3]) > 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]]))
    u = np.cross(d, ref)
    u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-12
    v = np.cross(d, u)
    a = 2 * np.pi * np.arange(sides) / sides
    ring = p[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * v[:, None])
    q = np.roll(ring, -1, 1)
    t = [np.stack([ring[:-1], q[:-1], q[1:]], 2).reshape(-1, 3, 3), np.stack([ring[:-1], q[1:], ring[1:]], 2).reshape(-1, 3, 3)]
    if caps:
        for k in (0, -1):
            t.append(np.stack([np.repeat(p[k][None], sides, 0), ring[k], q[k]], 1))
    return Mesh.of(np.concatenate(t), colour, glow)


def ball(at, r, colour=(0.2, 0.2, 0.2), glow=(0, 0, 0), detail=10, squash=(1, 1, 1)) -> Mesh:
    th = np.linspace(0, np.pi, detail // 2 + 2)
    m = tube(np.stack([0 * th, 0 * th, -np.cos(th)], -1), np.sin(th) + 1e-6, colour, glow, detail, caps=False)
    out = Mesh.of(m.tri * r * np.asarray(squash, float) + np.asarray(at, float), colour, glow)
    return out


def pillar(at, r, h, colour=(0.2, 0.2, 0.2), glow=(0, 0, 0), sides=12, top=None) -> Mesh:
    x, y, z = at
    return tube([(x, y, z), (x, y, z + h)], [r, r if top is None else top], colour, glow, sides)


def heap(at, r, h, colour, sides=18, lumps=0.12, seed=1) -> Mesh:
    """A small pile of powder."""
    x, y, z = at
    u = np.linspace(0, 1, 6)
    m = tube(np.stack([0 * u + x, 0 * u + y, z + h * u], -1), r * (1 - u) ** 0.8 + 1e-6, colour, sides=sides, caps=False)
    n = np.sin(m.tri[..., 0] * 900 + seed) * np.sin(m.tri[..., 1] * 1100) * lumps * h
    m.tri[..., 2] += n
    return Mesh.of(m.tri, colour)


def ridge(y, height, width, colour, seed=1, base=0.0, n=60, x0=0.0) -> Mesh:
    """A far line of hills."""
    x = np.linspace(-width / 2, width / 2, n) + x0
    u = np.linspace(0, 1, n)
    rng = np.random.default_rng(seed)
    z = sum(rng.uniform(0.3, 1) / k * np.sin(2 * np.pi * (k * u * rng.uniform(0.7, 1.3) + rng.uniform())) for k in (1, 2, 3, 5, 8))
    z = base + height * (0.55 + 0.45 * z / np.abs(z).max())
    lo, hi = np.stack([x, 0 * x + y, 0 * x + base - 5], -1), np.stack([x, 0 * x + y, z], -1)
    return Mesh.of(np.concatenate([np.stack([lo[:-1], lo[1:], hi[1:]], 1), np.stack([lo[:-1], hi[1:], hi[:-1]], 1)]), colour)


def person(at, turn=0.0, height=1.7, robe=False, colour=(0.03, 0.03, 0.035), arms=(20, 20), lean=0.0, sit=False, hat=None) -> Mesh:
    """A standing or sitting figure, facing -y before `turn`. arms: how far each arm is lifted sideways and up, in degrees (0 hangs, 180 straight up)."""
    k = height / 1.7
    parts = []
    hip = 0.92 if not sit else 0.48
    top = hip + 0.52
    if robe:
        parts.append(tube([(0, 0, 0.0), (0, 0, 0.35), (0, 0, hip + 0.1), (0, 0, top)], [0.34, 0.27, 0.17, 0.20], colour, sides=10))
    else:
        for s in (-1, 1):
            foot = (s * 0.11, 0, 0) if not sit else (s * 0.13, -0.42, 0)
            knee = (s * 0.10, -0.01, 0.47) if not sit else (s * 0.13, -0.42, 0.46)
            parts.append(tube([foot, knee, (s * 0.09, 0, hip)], [0.05, 0.06, 0.085], colour, sides=7))
        parts.append(tube([(0, 0, hip - 0.05), (0, 0, hip + 0.25), (0, 0, top)], [0.15, 0.14, 0.18], colour, sides=8))
    parts.append(tube([(0, 0, top), (0, 0, top + 0.12)], [0.06, 0.055], colour, sides=7))
    parts.append(ball((0, -0.01, top + 0.22), 0.105, colour, detail=8, squash=(0.88, 1.0, 1.15)))
    for s, up in zip((-1, 1), arms):
        a = np.radians(up)
        sh = np.array([s * 0.19, 0, top - 0.04])
        el = sh + 0.29 * np.array([s * np.sin(a), -0.10, -np.cos(a)])
        ha = el + 0.27 * np.array([s * np.sin(a * 1.05), -0.25, -np.cos(a * 1.05)])
        parts.append(tube([sh, el, ha], [0.055, 0.05, 0.04 if not robe else 0.13], colour, sides=7))
    if hat == "wide":
        parts.append(tube([(0, 0, top + 0.27), (0, 0, top + 0.40)], [0.30, 0.02], colour, sides=10))
    if hat in ("top", "helmet", "hood", "bonnet", "tricorn"):
        z = top + 0.27
        parts += {"top": lambda: [tube([(0, 0, z), (0, 0, z + 0.015)], [0.165, 0.165], colour, sides=12), tube([(0, 0, z), (0, 0, z + 0.20)], [0.095, 0.105], colour, sides=10)],
                  "helmet": lambda: [ball((0, 0, z - 0.02), 0.13, colour, detail=10, squash=(1, 1.15, 0.85))],
                  "hood": lambda: [tube([(0, 0, top), (0, 0, top + 0.20), (0, 0.03, top + 0.43)], [0.19, 0.14, 0.01], colour, sides=9)],
                  "bonnet": lambda: [ball((0, 0.05, top + 0.25), 0.165, colour, detail=10, squash=(1, 1, 1)), tube([(0, -0.02, top + 0.25), (0, -0.12, top + 0.27)], [0.14, 0.21], colour, sides=12)],
                  "tricorn": lambda: [tube([(0, 0, z + 0.03), (0, 0, z + 0.07)], [0.21, 0.24], colour, sides=3), ball((0, 0, z + 0.02), 0.11, colour, detail=8, squash=(1, 1, 0.8))]}[hat]()
    if hat == "crown":
        parts.append(box((-0.17, -0.06, top + 0.31), (0.17, 0.06, top + 0.47), colour))
        parts += [ball((s * 0.20, 0, top + 0.36), 0.04, colour, detail=6) for s in (-1, 1)]
    m = join(parts)
    m.tri[..., 1] -= np.tan(np.radians(lean)) * m.tri[..., 2]
    return m.moved(at, turn, k)


def crowd(n, x, y, z=0.0, seed=3, colour=(0.02, 0.02, 0.025), turn=180, up=0.12) -> Mesh:
    """n figures in the rectangle x = (from, to), y = (from, to), looking away from the camera."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        lift = rng.uniform(60, 160, 2) if rng.uniform() < up else rng.uniform(5, 22, 2)
        out.append(person((rng.uniform(*x), rng.uniform(*y), z), turn + rng.uniform(-25, 25), rng.uniform(1.5, 1.82), colour=colour, arms=lift))
    return join(out)
