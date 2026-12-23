"""Medieval village kit: rubble-stone plinths, oak frames with plaster infill, thatched roofs, chimneys, doors and windows.
Local frame: ridge along x, front facade faces -y, z up, metres. CATALOG lists what a scene can place."""

import numpy as np
from .geo import Geo, sweep, rect_section, cube_sphere, tube, norm, fbm, smooth

STONE, MORTAR, PLASTER, WOOD, THATCH, GLASS, DARK, IRON, PAINT, STRAW = range(10)
_CS = {n: cube_sphere(n) for n in (3, 4, 5)}


def stones(g, rng, C, S, frame, rough=0.10, box_e=0.55, n=4, mat=STONE):
    """Many irregular rounded blocks. C (m,3) centres, S (m,3) sizes in the (u,v,n) frame, frame 3x3 rows u,v,n."""
    B, Q = _CS[n]
    m = len(C)
    if m == 0:
        return
    sp = norm(B)
    P = np.sign(B) * np.abs(B) ** 1.0
    P = sp * (1 - 0.74) + B * 0.74  # rounded box
    P = P[None] * (np.asarray(S)[:, None] / 2)
    off = rng.uniform(0, 100, (m, 1, 3))
    nz = fbm(P * 5.5 + off, 3)
    P = P * (1 + rough * nz[..., None])
    P = P + 0.10 * P[..., [1, 0, 2]] * rng.normal(0, 0.7, (m, 1, 3)) * np.array([1, 0.5, 0])
    a = rng.normal(0, 0.05, m)
    ca, sa = np.cos(a)[:, None], np.sin(a)[:, None]
    P = np.stack([ca * P[..., 0] - sa * P[..., 1], sa * P[..., 0] + ca * P[..., 1], P[..., 2]], -1)
    V = P @ np.asarray(frame) + np.asarray(C)[:, None]
    q = (Q[None] + (np.arange(m) * len(B))[:, None, None]).reshape(-1, 4)
    g.add(V.reshape(-1, 3), quads=q, mat=mat, rnd=np.repeat(rng.uniform(0, 1, m), len(B)))


def stone_wall(g, rng, o, u, n, length, z0, z1, thick=0.10, skip=(), course=0.19, detail=4, mortar=True, taper=0.0):
    """Coursed rubble face starting at o running along u, outward normal n. skip: list of (u0,u1,z0,z1) openings."""
    o = np.asarray(o, float)
    u = np.asarray(u, float)
    n = np.asarray(n, float)
    up = np.array([0, 0, 1.0])
    C = []
    S = []
    z = z0
    while z < z1 - 0.02:
        h = min(course * rng.uniform(0.75, 1.35), z1 - z)
        if z1 - z - h < 0.06:
            h = z1 - z
        x = -rng.uniform(0, 0.2)
        while x < length:
            w = h * rng.uniform(1.1, 2.6)
            a, b = max(x, 0), min(x + w, length)
            x += w
            if b - a < 0.05:
                continue
            cx, cz = (a + b) / 2, z + h / 2
            if any(s0 < cx < s1 and t0 < cz < t1 for s0, s1, t0, t1 in skip):
                continue
            C.append(o + u * cx + up * cz + n * (0.015 + rng.uniform(-0.015, 0.025) - taper * (cz - z0)))
            S.append([(b - a) * 0.985, h * 0.975, thick * 2 * rng.uniform(0.85, 1.2)])
        z += h
    stones(g, rng, np.array(C), np.array(S), np.stack([u, up, n]), n=detail)
    if mortar:
        q = [
            o + up * z0 - n * 0.035,
            o + u * length + up * z0 - n * 0.035,
            o + u * length + up * z1 - n * (0.035 + taper * (z1 - z0)),
            o + up * z1 - n * (0.035 + taper * (z1 - z0)),
        ]
        if not skip:
            g.add(q, quads=[(0, 1, 2, 3)], mat=MORTAR, rnd=0.5)
        else:
            panel(g, o - n * 0.035, u, n, length, z0, z1, skip, MORTAR)


def panel(g, o, u, n, length, z0, z1, skip, mat, bulge=0.0, step=0.25):
    """Flat wall panel tessellated on a grid, leaving rectangular openings."""
    up = np.array([0, 0, 1.0])
    xs = sorted({0.0, length, *[c for s in skip for c in s[:2] if 0 < c < length]})
    zs = sorted({z0, z1, *[c for s in skip for c in s[2:] if z0 < c < z1]})

    def ref(a):
        r = []
        for p, q in zip(a[:-1], a[1:]):
            k = max(1, int(np.ceil((q - p) / step)))
            r += list(np.linspace(p, q, k + 1)[:-1])
        return np.array(r + [a[-1]])

    X, Z = ref(xs), ref(zs)
    XX, ZZ = np.meshgrid(X, Z)
    P = o + XX[..., None] * u + ZZ[..., None] * up
    P = P + n * (0.012 * fbm(P * 1.7, 3) + bulge)[..., None]
    i, j = np.meshgrid(np.arange(len(X) - 1), np.arange(len(Z) - 1))
    cx, cz = (X[i] + X[i + 1]) / 2, (Z[j] + Z[j + 1]) / 2
    keep = np.ones(cx.shape, bool)
    for a, b, c, d in skip:
        keep &= ~((cx > a) & (cx < b) & (cz > c) & (cz < d))
    i, j = i[keep], j[keep]
    W = len(X)
    q = np.stack([j * W + i, j * W + i + 1, (j + 1) * W + i + 1, (j + 1) * W + i], -1)
    g.add(P.reshape(-1, 3), quads=q, mat=mat, rnd=0.5)


def beam(g, rng, p0, p1, w=0.18, h=0.18, ref=(0, 0, 1), wob=0.010, mat=WOOD, seg=0.35, bev=0.014, rnd=None):
    """Hand-hewn timber."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    L = np.linalg.norm(p1 - p0)
    k = max(3, int(L / seg) + 1)
    t = np.linspace(0, 1, k)[:, None]
    P = p0 + (p1 - p0) * t
    f = rng.uniform(0, 50)
    bow = np.sin(np.pi * t) * rng.normal(0, 0.004 * L, 3)
    P = (
        P
        + bow
        + wob
        * np.stack([fbm(np.concatenate([t * L * 0.9 + f, t * 0 + i * 9.1, t * 0], 1), 2) for i in range(3)], 1)
        * np.minimum(1, 6 * np.minimum(t, 1 - t) + 0.2)
    )
    sc = 1 + 0.06 * fbm(np.concatenate([t * L * 1.3, t * 0 + f, t * 0], 1), 2)
    V, T, Q, uv = sweep(P, rect_section(w, h, bev), ref, scale=np.stack([sc, sc[::-1]], 1))
    g.add(V, T, Q, mat, rnd=rng.uniform() if rnd is None else rnd, wuv=np.concatenate([uv, np.full((len(uv), 1), f)], 1))


def plank_panel(g, rng, o, u, v, n, w, h, pw=0.13, th=0.03, mat=WOOD):
    x = 0
    base = getattr(g, "tone", 0.4)
    while x < w - 0.02:
        a = min(pw * rng.uniform(0.8, 1.25), w - x)
        c = o + u * (x + a / 2) + n * rng.uniform(0, 0.006)
        beam(
            g,
            rng,
            c,
            c + v * h * rng.uniform(0.985, 1.0),
            a * 0.965,
            th,
            ref=n,
            wob=0.002,
            mat=mat,
            bev=0.005,
            seg=0.5,
            rnd=np.clip(base + rng.normal(0, 0.035), 0, 0.9) if mat == PAINT else None,
        )
        x += a


def window(g, rng, c, u, n, w, h, shutters=True, lit=0.0, flowers=False):
    """c: bottom centre on the wall plane."""
    up = np.array([0, 0, 1.0])
    c = np.asarray(c, float)
    fw = 0.085
    for s in (-1, 1):
        beam(g, rng, c + u * s * (w / 2 + fw / 2) + n * 0.02, c + u * s * (w / 2 + fw / 2) + up * h + n * 0.02, fw, 0.14, ref=n, wob=0.003)
    beam(
        g, rng, c - u * (w / 2 + 0.16) + n * 0.05 - up * 0.03, c + u * (w / 2 + 0.16) + n * 0.05 - up * 0.03, 0.20, 0.075, ref=up, wob=0.003
    )
    beam(
        g,
        rng,
        c - u * (w / 2 + 0.12) + up * (h + 0.04) + n * 0.03,
        c + u * (w / 2 + 0.12) + up * (h + 0.04) + n * 0.03,
        0.16,
        0.10,
        ref=up,
        wob=0.003,
    )
    beam(g, rng, c + n * -0.02, c + up * h + n * -0.02, 0.05, 0.05, ref=n, wob=0.001, bev=0.006)
    beam(
        g,
        rng,
        c - u * w / 2 + up * h * 0.56 - n * 0.02,
        c + u * w / 2 + up * h * 0.56 - n * 0.02,
        0.04,
        0.045,
        ref=up,
        wob=0.001,
        bev=0.006,
    )
    # leaded panes
    nx, nz = max(2, int(w / 0.13)), max(3, int(h / 0.16))
    for i in range(1, nx):
        p = c + u * (-w / 2 + w * i / nx) - n * 0.035
        g.add(*box_between(p, p + up * h, 0.010, 0.012), mat=IRON, rnd=0.5)
    for i in range(1, nz):
        p = c + up * (h * i / nz) - n * 0.035
        g.add(*box_between(p - u * w / 2, p + u * w / 2, 0.010, 0.012), mat=IRON, rnd=0.5)
    q = [c - u * w / 2 - n * 0.045, c + u * w / 2 - n * 0.045, c + u * w / 2 + up * h - n * 0.045, c - u * w / 2 + up * h - n * 0.045]
    g.add(q, quads=[(0, 1, 2, 3)], mat=GLASS, rnd=rng.uniform(), lit=lit)
    if shutters:
        for s in (-1, 1):
            a = rng.uniform(0.15, 0.6)
            d = norm(u * s * np.cos(a) + n * np.sin(a))
            nn = norm(np.cross(d, up)) * (1 if np.dot(np.cross(d, up), n) > 0 else -1)
            o = c + u * s * (w / 2 + fw) + n * 0.06
            plank_panel(g, rng, o, d, up, nn, w * 0.56, h, 0.12, 0.026, PAINT)
            for z in (0.18, 0.82):
                beam(
                    g,
                    rng,
                    o + up * h * z + nn * 0.025,
                    o + d * w * 0.54 + up * h * z + nn * 0.025,
                    0.07,
                    0.022,
                    ref=nn,
                    wob=0.001,
                    mat=PAINT,
                    bev=0.004,
                    rnd=getattr(g, "tone", 0.4),
                )


def box_between(p0, p1, w, h):
    V, T, Q, _ = sweep(
        np.stack([p0, p1]), rect_section(w, h, 0.002), (0.3, 0.2, 1) if abs((p1 - p0)[2]) < 0.5 * np.linalg.norm(p1 - p0) else (1, 0.2, 0)
    )
    return V, T, Q


def door(g, rng, c, u, n, w=0.95, h=1.95, open_=0.0):
    up = np.array([0, 0, 1.0])
    c = np.asarray(c, float)
    for s in (-1, 1):
        beam(g, rng, c + u * s * (w / 2 + 0.08) + n * 0.03, c + u * s * (w / 2 + 0.08) + up * (h + 0.06) + n * 0.03, 0.16, 0.18, ref=n)
    beam(g, rng, c - u * (w / 2 + 0.2) + up * (h + 0.1) + n * 0.04, c + u * (w / 2 + 0.2) + up * (h + 0.1) + n * 0.04, 0.2, 0.2, ref=up)
    d = norm(u * np.cos(open_) - n * np.sin(open_))
    nn = norm(np.cross(up, d))
    nn = nn if np.dot(nn, n) > 0 else -nn
    o = c - u * w / 2 - n * 0.05
    plank_panel(g, rng, o, d, up, nn, w, h, 0.16, 0.045)
    for z in (0.2, 0.55, 0.84):
        p = o + up * h * z + nn * 0.03
        g.add(*box_between(p, p + d * w * 0.82, 0.055, 0.012), mat=IRON, rnd=0.4)
    V, T, Q = tube(
        (o + d * w * 0.84 + up * h * 0.5 + nn * 0.045)[None]
        + 0.05 * np.stack([np.cos(np.linspace(0, 6.28, 13))[:, None] * d + np.sin(np.linspace(0, 6.28, 13))[:, None] * up], 0)[0],
        0.008,
        6,
        cap=False,
    )
    g.add(V, T, Q, IRON, rnd=0.4)
    if open_ > 0.05:
        g.add(
            [c - u * w / 2 - n * 0.3, c + u * w / 2 - n * 0.3, c + u * w / 2 + up * h - n * 0.3, c - u * w / 2 + up * h - n * 0.3],
            quads=[(0, 1, 2, 3)],
            mat=DARK,
        )
    B, Q = _CS[4]
    g.add(
        B * [0.62, 0.22, 0.07] + c - [0, 0, -0.05] + n * 0.3 if abs(n[1]) > 0.5 else B * [0.22, 0.62, 0.07] + c + [0, 0, 0.05] + n * 0.3,
        quads=Q,
        mat=STONE,
        rnd=0.3,
    )


def facade(g, rng, o, u, n, length, z0, z1, bays, zs=1.05, frame=0.17, braces=True):
    """Oak frame with plaster infill between z0 and z1. bays: string per bay: '.'=plain 'w'=window 'd'=door 'x'=brace."""
    up = np.array([0, 0, 1.0])
    o = np.asarray(o, float)
    m = len(bays)
    bw = length / m
    skip = []
    for i, b in enumerate(bays):
        a = i * bw
        mid = o + u * (a + bw / 2)
        if b in "wW":
            ww, hh = min(0.86, bw - 0.45), min(1.0, z1 - zs - 0.35)
            lo = max(z0 + 0.25, zs + (0.12 if z0 < zs else 0.3))
            skip.append((a + bw / 2 - ww / 2, a + bw / 2 + ww / 2, lo, lo + hh))
            window(g, rng, mid + up * lo, u, n, ww, hh, shutters=bw > 1.5, lit=1.0 if b == "W" else 0.0)
        if b == "d":
            skip.append((a + bw / 2 - 0.5, a + bw / 2 + 0.5, 0, 2.0))
            door(g, rng, mid, u, n, open_=rng.choice([0, 0, 0.9]))
        if b == "x":
            s = rng.choice([-1, 1])
            beam(
                g,
                rng,
                mid - u * s * bw * 0.40 + up * (z0 + 0.08) + n * 0.015,
                mid + u * s * bw * 0.40 + up * (z1 - 0.08) + n * 0.015,
                0.13,
                0.15,
                ref=n,
            )
    panel(g, o - n * 0.02, u, n, length, z0, z1, skip, PLASTER)
    for i in range(m + 1):
        p = o + u * np.clip(i * bw, frame / 2, length - frame / 2)
        beam(g, rng, p + up * z0 + n * 0.02, p + up * z1 + n * 0.02, frame, frame + 0.03, ref=n)
    beam(
        g, rng, o + up * (z0 + 0.06) + n * 0.03, o + u * length + up * (z0 + 0.06) + n * 0.03, 0.16, 0.2, ref=up
    ) if "d" not in bays else None
    beam(g, rng, o - u * 0.06 + up * (z1 - 0.06) + n * 0.03, o + u * (length + 0.06) + up * (z1 - 0.06) + n * 0.03, 0.19, 0.21, ref=up)
    if z1 - z0 > 1.7:
        for i, b in enumerate(bays):
            if b == ".":
                beam(
                    g,
                    rng,
                    o + u * (i * bw) + up * (z0 + (z1 - z0) * 0.52) + n * 0.012,
                    o + u * ((i + 1) * bw) + up * (z0 + (z1 - z0) * 0.52) + n * 0.012,
                    0.13,
                    0.15,
                    ref=up,
                )
    return skip


class Roof:
    """Thatched roof as a height field over the footprint; ridge along x, optional half hips."""

    def __init__(self, rng, L, D, ze, pitch=50, over=0.55, hip=0.0, sag=0.10, thick=0.36, eye=()):
        self.L, self.D, self.ze, self.t, self.over, self.hip, self.sag, self.thick, self.eye = (
            L,
            D,
            ze,
            np.tan(np.radians(pitch)),
            over,
            hip,
            sag,
            thick,
            eye,
        )
        self.zr = ze + D / 2 * self.t
        self.f = rng.uniform(0, 100)

    def z(self, x, y):
        a = np.abs(y) * self.t
        if self.hip > 0:
            b = (np.abs(x) - (self.L / 2 - self.hip)) * self.t * 1.25
            k = 0.35
            h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
            a = a * (1 - h) + b * h + k * h * (1 - h)
        a = np.sqrt(a * a + 0.10)  # rounded ridge
        z = (
            self.zr
            - a
            - self.sag * np.cos(np.pi * np.clip(x / self.L, -0.5, 0.5))
            + 0.05 * fbm(np.stack([x * 0.5 + self.f, y * 0.5, x * 0], -1), 3)
        )
        for ex, w, h in self.eye:  # eyebrow dormers over windows on the front
            z = (
                z
                + h
                * np.exp(-(((x - ex) / w) ** 2))
                * smooth(0, -1, y / (self.D / 2))
                * smooth(-self.D / 2 - self.over - 0.2, -self.D / 2 + 0.3, y)
                * 1.0
            )
        return z

    def grad(self, x, y, e=0.02):
        return (self.z(x + e, y) - self.z(x - e, y)) / (2 * e), (self.z(x, y + e) - self.z(x, y - e)) / (2 * e)

    def build(self, g, rng, tufts=True, dens=62, burn=None):
        hx, hy = self.L / 2 + self.over * (0.75 if self.hip == 0 else 0.9), self.D / 2 + self.over
        nx, ny = int(2 * hx / 0.16), int(2 * hy / 0.13)
        X, Y = np.meshgrid(np.linspace(-hx, hx, nx), np.linspace(-hy, hy, ny))
        Z = self.z(X, Y)
        gx, gy = self.grad(X, Y)
        N = norm(np.stack([-gx, -gy, np.ones_like(gx)], -1))
        top = np.stack([X, Y, Z], -1)
        bot = top - N * self.thick * np.array([0.4, 0.4, 1.0])
        i, j = np.meshgrid(np.arange(nx - 1), np.arange(ny - 1))
        q = np.stack([j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i], -1).reshape(-1, 4)
        c = None if burn is None else burn(X, Y)
        keep = np.ones(len(q), bool) if c is None else (c.reshape(-1)[q].max(1) < 1.0)
        ba = dict(burn=np.zeros(nx * ny) if c is None else np.clip(c, 0, 1).reshape(-1))
        g.add(top.reshape(-1, 3), quads=q[keep], mat=THATCH, rnd=0.5, **ba)
        g.add(bot.reshape(-1, 3), quads=q[keep][:, ::-1], mat=THATCH, rnd=0.5, **ba)
        edge = np.concatenate(
            [np.arange(nx), (np.arange(1, ny) * nx + nx - 1), ((ny - 1) * nx + np.arange(nx - 1)[::-1]), (np.arange(1, ny - 1)[::-1] * nx)]
        )
        ne = len(edge)
        k = np.arange(ne)
        E = np.concatenate([top.reshape(-1, 3)[edge], bot.reshape(-1, 3)[edge]])
        eb = {} if c is None else dict(burn=np.tile(np.clip(c, 0, 1).reshape(-1)[edge], 2))
        q2 = np.stack([(k + 1) % ne, k, k + ne, (k + 1) % ne + ne], -1)
        if c is not None:
            q2 = q2[(c.reshape(-1)[edge][k] < 1) & (c.reshape(-1)[edge][(k + 1) % ne] < 1)]
        g.add(E, quads=q2, mat=THATCH, rnd=0.5, **eb)
        if tufts:
            self.tufts(g, rng, hx, hy, dens, burn)

    def tufts(self, g, rng, hx, hy, dens, burn):
        n = int(4 * hx * hy * dens * 1.5)
        x = rng.uniform(-hx, hx, n)
        y = rng.uniform(-hy, hy, n)
        # courses: straw ends line up in soft bands
        gx, gy = self.grad(x, y)
        sl = np.sqrt(gx**2 + gy**2) + 1e-6
        dn = norm(np.stack([-gx / sl, -gy / sl, -sl], -1))
        N = norm(np.stack([-gx, -gy, np.ones_like(gx)], -1))
        B = np.cross(N, dn)
        P = np.stack([x, y, self.z(x, y)], -1)
        self._blades(g, rng, P, dn, N, B, rng.uniform(0.26, 0.46, n), burn, lift=0.10)
        # thick fringe at eaves and gables
        m = int(2 * (2 * hx + 2 * hy) * 60)
        s = rng.integers(0, 4, m)
        a = rng.uniform(-1, 1, m)
        x = np.where(s < 2, a * hx, np.where(s == 2, -hx, hx))
        y = np.where(s < 2, np.where(s == 0, -hy, hy), a * hy)
        gx, gy = self.grad(x, y)
        sl = np.sqrt(gx**2 + gy**2) + 1e-6
        dn = norm(np.stack([-gx / sl, -gy / sl, -sl], -1))
        N = norm(np.stack([-gx, -gy, np.ones_like(gx)], -1))
        out = np.stack([np.where(s == 2, -1.0, np.where(s == 3, 1.0, 0)), np.where(s == 0, -1.0, np.where(s == 1, 1.0, 0)), 0 * a], -1)
        d2 = norm(dn + out * 0.35 - np.array([0, 0, 0.35]))
        P = np.stack([x, y, self.z(x, y)], -1) - N * (rng.uniform(0, 1, m) * self.thick)[:, None] - out * 0.08
        self._blades(g, rng, P, d2, out, np.cross(out, d2), rng.uniform(0.10, 0.24, m), burn, lift=0.12)

    def _blades(self, g, rng, P, d, N, B, L, burn, nb=7, lift=0.1):
        if burn is not None:
            c = burn(P[:, 0], P[:, 1]) + rng.normal(0, 0.06, len(P))
            k = c < 1
            P, d, N, B, L, c = P[k], d[k], N[k], B[k], L[k], np.clip(c[k], 0, 1)
        m = len(P)
        o = P[:, None] + B[:, None] * rng.normal(0, 0.035, (m, nb, 1)) + d[:, None] * rng.normal(0, 0.06, (m, nb, 1)) - N[:, None] * 0.012
        dd = norm(d[:, None] + B[:, None] * rng.normal(0, 0.13, (m, nb, 1)) + N[:, None] * rng.uniform(-0.02, lift, (m, nb, 1)))
        l = L[:, None] * rng.uniform(0.6, 1.2, (m, nb))
        w = rng.uniform(0.0022, 0.0048, (m, nb))
        s = np.array([0, 0.55, 1.0])
        C = o[:, :, None] + dd[:, :, None] * (l[..., None] * s)[..., None] - np.array([0, 0, 1.0]) * (0.10 * l[..., None] * s**2)[..., None]
        W = norm(np.cross(dd, N[:, None]))[:, :, None] * (w[..., None] * np.array([1, 0.9, 0.25]))[..., None]
        M = m * nb
        C, W = C.reshape(M, 3, 3), W.reshape(M, 3, 3)
        V = np.stack([C - W, C + W], 2).reshape(-1, 3)
        q = np.array([[0, 1, 3, 2], [2, 3, 5, 4]])
        Q = (q[None] + (np.arange(M) * 6)[:, None, None]).reshape(-1, 4)
        at = {} if burn is None else dict(burn=np.repeat(c, nb * 6))
        g.add(V, quads=Q, mat=STRAW, rnd=np.repeat(np.repeat(rng.uniform(0, 1, m), nb) * 0.6 + rng.uniform(0, 0.4, M), 6), **at)


def gable(g, rng, roof, x, sgn, D, z0, burnt=False):
    """Triangular gable wall under the roof end."""
    np.array([sgn, 0, 0.0])
    ys = np.linspace(-D / 2, D / 2, 13)
    zt = roof.z(np.full(13, x), ys) - roof.thick * 0.9
    zt = np.maximum(zt, z0 + 0.01)
    P = []
    Q = []
    for i, (y, z) in enumerate(zip(ys, zt)):
        for t in np.linspace(0, 1, 5):
            P.append([x - sgn * 0.02, y, z0 + (z - z0) * t])
    for i in range(12):
        for j in range(4):
            a = i * 5 + j
            Q.append([a, a + 5, a + 6, a + 1] if sgn > 0 else [a, a + 1, a + 6, a + 5])
    g.add(P, quads=Q, mat=PLASTER, rnd=0.5)
    zc = zt[6]
    beam(g, rng, (x + sgn * 0.02, 0, z0), (x + sgn * 0.02, 0, zc), 0.17, 0.18, ref=(sgn, 0, 0))
    for s in (-1, 1):
        beam(g, rng, (x + sgn * 0.03, s * D / 2, z0 + 0.05), (x + sgn * 0.03, 0, zc), 0.16, 0.2, ref=(sgn, 0, 0))
        beam(
            g,
            rng,
            (x + sgn * 0.015, s * D * 0.27, z0),
            (x + sgn * 0.015, s * D * 0.27, np.interp(s * D * 0.27, ys, zt)),
            0.14,
            0.15,
            ref=(sgn, 0, 0),
        )
        beam(
            g,
            rng,
            (x + sgn * 0.012, s * D * 0.25, z0 + 0.1),
            (x + sgn * 0.012, 0.02 * s, z0 + (zc - z0) * 0.62),
            0.12,
            0.13,
            ref=(sgn, 0, 0),
        )
    beam(g, rng, (x + sgn * 0.035, -D / 2 - 0.05, z0), (x + sgn * 0.035, D / 2 + 0.05, z0), 0.2, 0.2, ref=(0, 0, 1))


def chimney(g, rng, x, y, z0, z1, a=0.72, b=0.56, pots=2):
    for u, n, L, o in (
        ((1, 0, 0), (0, -1, 0), a, (x - a / 2, y - b / 2, 0)),
        ((-1, 0, 0), (0, 1, 0), a, (x + a / 2, y + b / 2, 0)),
        ((0, 1, 0), (1, 0, 0), b, (x + a / 2, y - b / 2, 0)),
        ((0, -1, 0), (-1, 0, 0), b, (x - a / 2, y + b / 2, 0)),
    ):
        stone_wall(g, rng, o, u, n, L, z0, z1, thick=0.05, course=0.13, detail=3)
        stone_wall(
            g, rng, np.array(o) + np.array(n) * 0.06 - np.array(u) * 0.05, u, n, L + 0.1, z1 - 0.12, z1, thick=0.06, course=0.12, detail=3
        )
    g.add(
        [(x - a / 2, y - b / 2, z1), (x + a / 2, y - b / 2, z1), (x + a / 2, y + b / 2, z1), (x - a / 2, y + b / 2, z1)],
        quads=[(0, 1, 2, 3)],
        mat=MORTAR,
        rnd=0.5,
    )
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * 0.32
        V, T, Q = tube(
            [(px, y, z1), (px, y, z1 + 0.1), (px, y, z1 + 0.30), (px, y, z1 + 0.34), (px, y, z1 + 0.34), (px, y, z1 + 0.1)],
            np.array([0.12, 0.115, 0.095, 0.11, 0.085, 0.08]),
            14,
            cap=False,
        )
        g.add(V, T, Q, PAINT, rnd=0.95)


def cottage(
    seed,
    L=8.5,
    D=5.4,
    h=2.75,
    plinth=0.95,
    pitch=50,
    front="xwdwx",
    back="x.w.x",
    side=".w.",
    hip=0.0,
    chim=0.32,
    lean=False,
    tufts=True,
    dens=62,
    burn=None,
    detail=4,
    storeys=1,
    lit=False,
):
    """A complete cottage. burn: callable (x,y)->0..1+ over the roof (>=1 removes thatch)."""
    rng = np.random.default_rng(seed)
    g = Geo()
    g.tone = rng.choice([0.12, 0.2, 0.45, 0.8])
    up = np.array([0, 0, 1.0])
    z1 = h
    if lit:
        front, back, side = [s.replace("w", "W") for s in (front, back, side)]
    F = [
        ((-L / 2, -D / 2, 0), (1, 0, 0), (0, -1, 0), L, front),
        ((L / 2, D / 2, 0), (-1, 0, 0), (0, 1, 0), L, back),
        ((L / 2, -D / 2, 0), (0, 1, 0), (1, 0, 0), D, side),
        ((-L / 2, D / 2, 0), (0, -1, 0), (-1, 0, 0), D, side),
    ]
    for o, u, n, ln, bays in F:
        o, u, n = (np.array(v, float) for v in (o, u, n))
        bw = ln / len(bays)
        sk = [((i + 0.5) * bw - 0.62, (i + 0.5) * bw + 0.62, 0, 2.2) for i, b in enumerate(bays) if b == "d"]
        stone_wall(g, rng, o, u, n, ln, -0.35, plinth, skip=sk, detail=detail)
        facade(g, rng, o + 0 * n, u, n, ln, plinth, z1, bays, zs=plinth)
        if storeys == 2:
            j = 0.28
            o2 = o + n * j - u * j
            facade(g, rng, o2, u, n, ln + 2 * j, z1 + 0.12, z1 + 2.2, bays.replace("d", "x"), zs=z1 + 0.25)
            for t in np.linspace(0.1, 0.9, int(ln / 0.7)):
                p = o + u * ln * t + up * (z1 + 0.03)
                beam(g, rng, p - n * 0.3, p + n * (j + 0.08), 0.13, 0.15, ref=up)
    ze = z1 if storeys == 1 else z1 + 2.2
    e = 0 if storeys == 1 else 0.28
    roof = Roof(rng, L + 2 * e, D + 2 * e, ze + 0.46, pitch, hip=hip, over=0.50)
    roof.build(g, rng, tufts, dens, burn)
    if hip < D * 0.3:
        for s in (-1, 1):
            gable(g, rng, roof, s * (L / 2 + e), s, D + 2 * e, ze - 0.05)
    if burn is not None:  # rafters and battens that show through burnt holes
        for x in np.arange(-L / 2, L / 2 + 0.1, 0.62):
            for s in (-1, 1):
                beam(
                    g,
                    rng,
                    (x, s * (D / 2 + 0.3), roof.z(np.array([x]), np.array([s * (D / 2 + 0.3)]))[0] - 0.42),
                    (x, 0, roof.zr - roof.sag - 0.5),
                    0.10,
                    0.13,
                    rnd=2.0,
                )
        beam(g, rng, (-L / 2, 0, roof.zr - 0.6), (L / 2, 0, roof.zr - 0.6), 0.16, 0.18, rnd=2.0)
        for k in np.linspace(0.15, 0.9, 6):
            for s in (-1, 1):
                y = s * k * D / 2
                z = roof.z(np.array([0.0]), np.array([y]))[0] - 0.33
                beam(g, rng, (-L / 2, y, z), (L / 2, y, z), 0.05, 0.035, rnd=2.0)
    if chim is not None:
        cx = (chim if abs(chim) < 1 else np.sign(chim) * 0.5) * L
        chimney(g, rng, cx, 0.25, ze if abs(chim) < 0.48 else 0, roof.zr + 0.75)
    g.roof = roof
    return g


# ---------------------------------------------------------------- materials
def materials(bl, night=0.0, soot=0.0):
    def stone(n):
        r = n.attr("rnd")
        p = n.geo()
        a = n.noise(p, 9.0, 5, 0.6)
        b = n.noise(p, 55.0, 4, 0.65)
        l = n.noise(p, 2.2, 4, 0.6)
        c = n.ramp(
            r,
            [
                (0, (0.20, 0.17, 0.135)),
                (0.3, (0.30, 0.255, 0.20)),
                (0.55, (0.235, 0.215, 0.19)),
                (0.8, (0.36, 0.30, 0.22)),
                (1, (0.26, 0.21, 0.16)),
            ],
        )
        c = n.mix(n.mr(a, 0.35, 0.7, 0, 0.55), c, (0.13, 0.115, 0.095, 1))
        c = n.mix(n.mr(b, 0.55, 0.8, 0, 0.5), c, (0.46, 0.42, 0.34, 1))
        c = n.mix(n.mr(l, 0.58, 0.72, 0, 0.55), c, (0.20, 0.215, 0.09, 1))
        c = soots(n, c)
        n.out(
            n.principled(
                Base_Color=c,
                Roughness=n.mr(b, 0.3, 0.7, 0.95, 0.7),
                Specular_IOR_Level=0.35,
                Normal=n.bump(n.add(n.mul(a, 0.8), n.mul(b, 0.35)), 0.75, 0.022),
            )
        )

    def soots(n, c):
        if soot <= 0:
            return c
        p = n.geo()
        n.sep(p)[2]
        s = n.noise(n.v("MULTIPLY", p, (1, 1, 0.25)), 1.3, 4, 0.6)
        return n.mix(n.mul(n.mr(s, 0.30, 0.62), soot), c, (0.018, 0.015, 0.013, 1))

    def mortar(n):
        p = n.geo()
        a = n.noise(p, 30.0, 5, 0.7)
        n.out(
            n.principled(
                Base_Color=soots(n, n.mix(a, (0.17, 0.14, 0.105, 1), (0.34, 0.29, 0.22, 1))), Roughness=0.95, Normal=n.bump(a, 0.8, 0.02)
            )
        )

    def plaster(n):
        p = n.geo()
        a = n.noise(p, 1.4, 5, 0.62)
        b = n.noise(p, 40.0, 4, 0.6)
        st = n.noise(n.v("MULTIPLY", p, (3.0, 3.0, 0.35)), 2.4, 4, 0.6)
        z = n.sep(n.coord("Object"))[2]
        c = n.mix(n.mr(a, 0.3, 0.75), (0.66, 0.575, 0.43, 1), (0.50, 0.41, 0.285, 1))
        c = n.mix(n.mr(st, 0.50, 0.78, 0, 0.6), c, (0.30, 0.235, 0.155, 1))
        c = n.mix(n.mr(z, 1.9, 0.85, 0, 0.45), c, (0.30, 0.235, 0.16, 1))
        cr = n.voro(n.v("ADD", p, n.v("SCALE", n.noise(p, 3.0, 3, color=True), scale=0.35)), 2.6, "DISTANCE_TO_EDGE")
        c = n.mix(n.mr(cr, 0.010, 0.0, 0, 0.55), c, (0.16, 0.12, 0.08, 1))
        n.out(
            n.principled(
                Base_Color=soots(n, c),
                Roughness=0.92,
                Specular_IOR_Level=0.2,
                Normal=n.bump(n.add(n.mul(a, 1.2), n.mul(b, 0.18)), 0.55, 0.03),
            )
        )

    def wood(n, base=(0.105, 0.062, 0.034, 1), alt=(0.20, 0.125, 0.07, 1), paint=None):
        w = n.attr("wuv", out="Vector")
        r = n.attr("rnd")
        s = n.sep(w)
        q = n.comb(n.mul(s[0], 1.1), n.mul(s[1], 17.0), n.add(s[2], n.mul(r, 9.0)))
        gr = n.noise(q, 2.2, 6, 0.62, 0.6)
        fine = n.noise(n.comb(n.mul(s[0], 6.0), n.mul(s[1], 130.0), s[2]), 1.0, 3, 0.5)
        c = n.mix(n.mr(gr, 0.3, 0.7), base, alt)
        c = n.mix(n.mr(r, 0, 1, 0, 0.35), c, (0.27, 0.20, 0.135, 1))
        ck = n.mr(gr, 0.30, 0.22)
        c = n.mix(n.mul(ck, 0.85), c, (0.02, 0.013, 0.009, 1))
        grey = n.noise(n.geo(), 1.1, 3)
        c = n.mix(n.mr(grey, 0.45, 0.75, 0, 0.4), c, (0.24, 0.205, 0.165, 1))
        if paint is not None:
            wear = n.noise(n.comb(n.mul(s[0], 2.0), n.mul(s[1], 9.0), s[2]), 2.0, 6, 0.7)
            pc = n.mix(n.mr(r, 0.1, 0.9), paint[0], paint[1])
            c = n.mix(n.mr(wear, 0.60, 0.50), c, pc)
            c = n.mix(n.m("GREATER_THAN", r, 0.93), c, (0.27, 0.115, 0.062, 1))
        c = n.mix(n.m("GREATER_THAN", r, 1.5), c, (0.012, 0.010, 0.009, 1))
        em = n.mul(n.m("GREATER_THAN", r, 1.5), n.mr(n.noise(n.geo(), 11.0, 4, 0.6), 0.60, 0.75))
        n.out(
            n.principled(
                Base_Color=soots(n, c),
                Roughness=n.mr(gr, 0.3, 0.7, 0.82, 0.6),
                Specular_IOR_Level=0.35,
                Normal=n.bump(n.add(gr, n.mul(fine, 0.30)), 0.65, 0.012),
                Emission_Color=(1.0, 0.22, 0.03, 1),
                Emission_Strength=n.mul(em, 9.0 * soot),
            )
        )

    def thatch(n):
        p = n.geo()
        a = n.noise(n.v("MULTIPLY", p, (9, 9, 2.0)), 3.0, 5, 0.7)
        b = n.noise(p, 0.8, 4, 0.6)
        c = n.mix(n.mr(a, 0.3, 0.7), (0.13, 0.085, 0.042, 1), (0.36, 0.255, 0.125, 1))
        c = n.mix(n.mr(b, 0.45, 0.72, 0, 0.5), c, (0.17, 0.155, 0.085, 1))
        fire(n, c, n.bump(a, 1.0, 0.05), 0.95)

    def fire(n, c, nrm, rough, trans=None):
        bu = n.attr("burn")
        p = n.geo()
        k = n.add(bu, n.mul(n.sub(n.noise(p, 5.0, 4, 0.65), 0.5), 0.55))
        c = n.mix(n.mr(k, 0.18, 0.50), c, (0.011, 0.009, 0.008, 1))
        g = n.mul(n.mul(n.mr(k, 0.60, 0.92), n.mr(n.noise(p, 16.0, 4, 0.7), 0.42, 0.66)), n.m("GREATER_THAN", bu, 0.02))
        s = n.principled(
            Base_Color=c,
            Roughness=rough,
            Specular_IOR_Level=0.25,
            Emission_Color=n.mix(g, (1.0, 0.13, 0.012, 1), (1.0, 0.42, 0.08, 1)),
            Emission_Strength=n.mul(g, 14.0),
            **({} if nrm is None else dict(Normal=nrm)),
        )
        if trans is not None:
            s = n.mixs(n.mul(n.mr(k, 0.5, 0.2), 0.22), s, n.bsdf("trans", trans))
        n.out(s)

    def straw(n):
        r = n.attr("rnd")
        p = n.geo()
        b = n.noise(p, 0.7, 4, 0.6)
        c = n.ramp(r, [(0, (0.17, 0.115, 0.06)), (0.35, (0.34, 0.245, 0.125)), (0.7, (0.50, 0.37, 0.19)), (1, (0.64, 0.50, 0.28))])
        c = n.mix(n.mr(b, 0.42, 0.75, 0, 0.55), c, (0.20, 0.185, 0.11, 1))
        fire(n, c, None, 0.6, c)

    def glass(n):
        l = n.attr("lit")
        n.attr("rnd")
        c = n.mix(n.noise(n.geo(), 1.7, 2), (1.0, 0.50, 0.16, 1), (1.0, 0.68, 0.30, 1))
        n.out(
            n.principled(
                Base_Color=(0.012, 0.014, 0.016, 1),
                Roughness=0.09,
                Specular_IOR_Level=0.8,
                Normal=n.bump(n.noise(n.geo(), 6.0, 2), 0.10, 0.02),
                Emission_Color=c,
                Emission_Strength=n.mul(l, 2.2 + 3 * night),
            )
        )

    M = bl.material
    return [
        M("stone", stone),
        M("mortar", mortar),
        M("plaster", plaster),
        M("wood", wood),
        M("thatch", thatch),
        M("glass", glass),
        M("dark", lambda n: n.out(n.principled(Base_Color=(0.01, 0.008, 0.007, 1), Roughness=1.0))),
        M(
            "iron",
            lambda n: n.out(
                n.principled(
                    Base_Color=(0.035, 0.032, 0.03, 1), Roughness=0.55, Metallic=0.6, Normal=n.bump(n.noise(n.geo(), 60.0, 3), 0.4, 0.004)
                )
            ),
        ),
        M("paint", wood, paint=((0.10, 0.17, 0.16, 1), (0.24, 0.085, 0.05, 1))),
        M("straw", straw),
    ]


# ---------------------------------------------------------------- catalogue
# name -> (arguments of cottage(), half length and half depth of the footprint in metres)
CATALOG = {
    "cottage": (dict(seed=5, L=8.5, D=5.4, front="xwdwx"), (4.9, 3.3)),
    "cottage-small": (dict(seed=31, L=6.6, D=4.8, front="xdw", chim=0.5), (3.9, 3.0)),
    "cottage-hipped": (dict(seed=12, L=7.4, D=5.0, front=".wdw", hip=1.3, chim=0.5), (4.3, 3.1)),
    "longhouse": (dict(seed=17, L=10.2, D=5.8, front="wxwdw.", chim=0.2), (5.7, 3.5)),
    "farmhouse": (dict(seed=9, L=9.6, D=5.6, front="wxdww", storeys=2, chim=-0.3), (5.4, 3.7)),
    "farmhouse-hipped": (dict(seed=23, L=8.0, D=5.4, front="wdxw", storeys=2, hip=1.4, chim=-0.5), (4.6, 3.6)),
}


def burnt(seed, amount):
    """Roof damage for cottage(burn=...): amount 0.5 is singed, 1.2 has large holes with glowing edges."""
    r = np.random.default_rng(seed)
    spots = [(r.uniform(-3.2, 3.2), r.uniform(-1.6, 1.6), r.uniform(1.3, 2.6), r.uniform(1.0, 2.0)) for _ in range(3)]

    def damage(x, y):
        d = np.max([amount * (1.55 - np.sqrt(((x - a) / u) ** 2 + ((y - b) / v) ** 2)) for a, b, u, v in spots], 0)
        return d + 0.34 * fbm(np.stack([x * 1.3, y * 1.3, x * 0 + seed], -1), 4)

    return damage


def chimney_top(name):
    """Local position of the chimney pots, where smoke leaves the house."""
    k = CATALOG[name][0]
    c = k.get("chim", 0.32)
    two = k.get("storeys", 1) == 2
    h = k.get("h", 2.75)
    e = 0.28 if two else 0
    ridge = (h + 2.2 if two else h) + 0.46 + (k["D"] + 2 * e) / 2 * np.tan(np.radians(k.get("pitch", 50)))
    return np.array([(c if abs(c) < 1 else np.sign(c) * 0.5) * k["L"], 0.0, ridge + 0.75 + 0.34])


def eaves(name):
    """Local height of the eaves, where the fire of a burning roof stands."""
    k = CATALOG[name][0]
    return k.get("h", 2.75) + (2.2 if k.get("storeys", 1) == 2 else 0) + 0.46
