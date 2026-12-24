"""Boats of the Can Tho river: trading boat (ghe), sampan (xuong), long motor canoe (vo lai).
Boat frame: +x to the bow, +y to port, z = 0 at the waterline. Shapes follow photographs of the Cai Rang market."""

import numpy as np
from ..geo import Geo, box, grid_quads, norm, rect_section, rot, smooth, sweep, tube
from .timber import HULL, INNER, DECK, TRIM, CABIN, DARK, METAL, FRAME, EYE, PLATE, RED, WHITE, SHUTTER, TARP, SHADE, EMBLEM, STRAW
from .timber import antenna, beam, board, corrugated, ladder, rope, tarp, tyre


class Hull:
    """Lofted hull. u: 0 stern .. 1 bow, v: 0 keel .. 1 gunwale."""

    def __init__(
        self,
        L,
        beam_,
        top,
        draft,
        bow_rise,
        stern_rise,
        rake=1.0,
        stern_rake=0.5,
        full=0.62,
        stern=0.55,
        bow=0.10,
        flare=0.35,
        thick=0.045,
        power=2.4,
    ):
        (
            self.L,
            self.b,
            self.top,
            self.d,
            self.br,
            self.sr,
            self.rake,
            self.srake,
            self.full,
            self.stern,
            self.bow,
            self.flare,
            self.t,
            self.pw,
        ) = (
            L,
            beam_ / 2,
            top,
            draft,
            bow_rise,
            stern_rise,
            rake,
            stern_rake,
            full,
            stern,
            bow,
            flare,
            thick,
            power,
        )

    def half(self, u):
        m = self.full * 0.72
        a = smooth(0, 1, np.clip(u / m, 0, 1))
        f = np.clip((u - m) / (1 - m), 0, 1)
        return self.b * np.where(u < m, self.stern + (1 - self.stern) * a, self.bow + (1 - self.bow) * (1 - f**self.pw))

    def sheer(self, u):
        return self.top + self.br * np.clip((u - 0.45) / 0.55, 0, 1) ** 2.6 + self.sr * np.clip((0.40 - u) / 0.40, 0, 1) ** 2.2

    def keel(self, u):
        return (
            -self.d
            + (self.d + 0.62 * (self.top + self.br)) * np.clip((u - 0.72) / 0.28, 0, 1) ** 2.3
            + (self.d + 0.25 * self.top) * np.clip((0.22 - u) / 0.22, 0, 1) ** 2.0
        )

    def surf(self, u, v, inset=0.0):
        """Points of the port side; inset moves the shell inwards."""
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        zk, zs = self.keel(u), self.sheer(u)
        b = np.maximum(self.half(u) - inset, 0.004)
        sec = (1 - (1 - v) ** 2.3) ** 0.62
        sec = sec * (1 - self.flare * 0.22 * (1 - v))
        e = np.clip((u - 0.80) / 0.20, 0, 1) ** 1.5
        y = b * (sec * (1 - 0.55 * e) + 0.55 * e * v)
        z = zk + inset * (1 - v) + (zs - zk - inset * (1 - v)) * v ** (1.25 - 0.25 * e)
        x = (
            self.L * (u - 0.5)
            + self.rake * np.clip((u - 0.55) / 0.45, 0, 1) ** 2 * v**1.2
            - self.srake * np.clip((0.35 - u) / 0.35, 0, 1) ** 2 * v
        )
        return np.stack([x, y, z], -1)

    def width(self, x, z):
        """Half width of the inside at boat position x and height z (approximate)."""
        u = np.clip(x / self.L + 0.5, 0.02, 0.97)
        v = np.clip((z - self.keel(u)) / (self.sheer(u) - self.keel(u)), 0, 1) ** 0.8
        return np.maximum(self.surf(u, v, self.t)[..., 1], 0.01)

    def wall(self, x):
        """Where the side wall of a cabin stands at boat position x (metres from the middle)."""
        return float(np.minimum(self.width(x, self.sheer(np.clip(x / self.L + 0.5, 0, 1)) - 0.02), self.b * 0.94)) + self.t * 0.6

    def eaves(self, x0, x1):
        """Half width of the roof over a cabin from x0 to x1."""
        return max(self.wall(x0), self.wall(x1), self.wall((x0 + x1) / 2)) + 0.17

    def shell(self, g, nu=96, nv=18, mat=HULL, inner=INNER):
        u = np.linspace(0, 1, nu)
        v = np.linspace(0, 1, nv)
        U, V_ = np.meshgrid(u, v, indexing="ij")
        for side in (1, -1):
            for ins, m in ((0.0, mat), (self.t, inner)):
                P = self.surf(U, V_, ins)
                dv = np.concatenate([np.zeros((nu, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
                du = np.concatenate([np.zeros((1, nv)), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0)], 0)
                below = dv[:, -1:] - dv
                P = P * [1, side, 1]
                q = grid_quads(nu, nv, wrap_b=False)
                q = q if (side > 0) == (ins > 0) else q[:, ::-1]
                g.add(P.reshape(-1, 3), quads=q, mat=m, uvw=np.stack([du, below, np.full_like(du, side * 3.0)], -1).reshape(-1, 3))
        # stern transom and stem
        for uu, flip in ((0.0, 0), (1.0, 1)):
            A = self.surf(np.full(nv, uu), v)
            Bm = A * [1, -1, 1]
            q = np.array([[i, i + 1, nv + i + 1, nv + i] for i in range(nv - 1)])
            g.add(
                np.concatenate([A, Bm]), quads=q if flip else q[:, ::-1], mat=mat, uvw=np.concatenate([A[:, [1, 2, 0]], Bm[:, [1, 2, 0]]])
            )
        return g

    def rail(self, g, w=0.085, h=0.055, mat=TRIM, lift=0.012, ub=(0.0, 1.0)):
        """Gunwale timber along both sides."""
        u = np.linspace(*ub, 60)
        for side in (1, -1):
            P = self.surf(u, 1.0) * [1, side, 1] + [0, -side * self.t * 0.5, lift]
            V, T, Q, uv = sweep(P, rect_section(w, h, 0.012), ref=(0, 0, 1))
            g.add(V, T, Q, mat=mat, uvw=np.column_stack([uv, np.full(len(V), side)]))
        return g

    def strake(self, g, below, w=0.07, h=0.05, mat=TRIM, ub=(0.02, 0.98)):
        """Rubbing strake: a half-proud timber some way below the gunwale."""
        u = np.linspace(*ub, 60)
        v = 1 - below / (self.sheer(u) - self.keel(u))
        for side in (1, -1):
            P = self.surf(u, np.clip(v, 0.05, 1)) * [1, side, 1] + [0, side * 0.012, 0]
            V, T, Q, uv = sweep(P, rect_section(h, w, 0.012), ref=(0, 0, 1))
            g.add(V, T, Q, mat=mat, uvw=np.column_stack([uv, np.full(len(V), side)]))

    def patch(self, g, x0, x1, z0, z1, side, mat, n=20, off=0.006):
        """Decal patch on the outer shell between boat x0..x1 and heights z0..z1 (image upright, reading left to right from outside)."""
        X, Zz = np.meshgrid(np.linspace(x0, x1, n), np.linspace(z0, z1, n), indexing="ij")
        U, V_ = X / self.L + 0.5, np.full_like(X, 0.7)
        for _ in range(12):
            P = self.surf(np.clip(U, 0, 1), np.clip(V_, 0, 1))
            U = U - (P[..., 0] - X) / self.L
            V_ = V_ - (P[..., 2] - Zz) / (self.sheer(np.clip(U, 0, 1)) - self.keel(np.clip(U, 0, 1)))
        P = self.surf(np.clip(U, 0, 1), np.clip(V_, 0, 1))
        du = np.gradient(P, axis=0)
        dv = np.gradient(P, axis=1)
        N = norm(np.cross(dv, du))
        N = N * np.sign(N[..., 1:2])
        P = (P + N * off) * [1, side, 1]
        a = np.linspace(0, 1, n)
        A, Bz = np.meshgrid(a, a, indexing="ij")
        A = 1 - A if side > 0 else A
        q = grid_quads(n, n, wrap_b=False)
        g.add(P.reshape(-1, 3), quads=q if side < 0 else q[:, ::-1], mat=mat, uv2=np.stack([A, Bz], -1).reshape(-1, 2))

    def floor(self, g, z, x0, x1, bw=0.17, mat=DECK, gap=0.008, seed=0, inset=0.03):
        """Cross planks at height z between boat x0 and x1, cut to the hull width."""
        rng = np.random.default_rng(seed)
        for x in np.arange(x0 + bw / 2, x1, bw):
            w = float(np.min(self.width(x + bw * np.array([-0.5, 0, 0.5]), z - 0.013))) - inset
            board(g, np.array([x, 0, z + rng.normal(0, 0.003)]), bw - gap, 2 * w, 0.026, mat)

    def ribs(self, g, xs, z_top=0.98, mat=TRIM, w=0.05):
        for x in xs:
            u = x / self.L + 0.5
            v = np.linspace(0.04, z_top, 14)
            A = self.surf(np.full(14, u), v, self.t + 0.012)
            P = np.concatenate([(A * [1, -1, 1])[::-1], A])
            V, T, Q, uv = sweep(P, rect_section(w, 0.045, 0.008), ref=(1, 0, 0))
            g.add(V, T, Q, mat=mat, uvw=np.column_stack([uv, np.full(len(V), x)]))


class Spoon(Hull):
    """Hull whose sections open into a wide V towards the bow, so that the planks fan out below the headboard."""

    def surf(self, u, v, inset=0.0):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        zk, zs = self.keel(u), self.sheer(u)
        b = np.maximum(self.half(u) - inset, 0.004)
        sec = (1 - (1 - v) ** 2.6) ** 0.60 * (1 - self.flare * 0.16 * (1 - v))
        e = smooth(0, 1, np.clip((u - 0.62) / 0.36, 0, 1))
        y = b * (sec * (1 - e) + e * v**0.80)
        z = zk + inset * (1 - v) + (zs - zk - inset * (1 - v)) * v ** (1.22 - 0.22 * e)
        x = (
            self.L * (u - 0.5)
            + self.rake * np.clip((u - 0.55) / 0.45, 0, 1) ** 2 * v**1.1
            - self.srake * np.clip((0.35 - u) / 0.35, 0, 1) ** 2 * v
        )
        return np.stack([x, y, z], -1)

    def band(self, g, u0, u1, d0, d1, side, mat, n=30, off=0.010, read=False):
        """Painting on the planks between stations u0..u1, from d0 to d1 metres below the gunwale. The bow lies at image right, mirrored on the other side; read keeps lettering readable."""
        u = np.linspace(u0, u1, n)
        d = np.linspace(d1, d0, n // 2)
        U, Dp = np.meshgrid(u, d, indexing="ij")
        V_ = 1 - Dp / (self.sheer(U) - self.keel(U))
        for _ in range(4):
            P = self.surf(U, np.clip(V_, 0.02, 1))
            V_ = V_ + (self.sheer(U) - Dp - P[..., 2]) / (self.sheer(U) - self.keel(U))
        P = self.surf(U, np.clip(V_, 0.02, 1))
        N = norm(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
        N = N * np.where(N[..., 1:2] < 0, -1.0, 1.0)
        P = (P + N * off) * [1, side, 1]
        a, b = np.linspace(0, 1, n), np.linspace(0, 1, n // 2)
        A, Bz = np.meshgrid(a, b, indexing="ij")
        A = 1 - A if read and side > 0 else A
        g.add(P.reshape(-1, 3), quads=grid_quads(n, n // 2, wrap_b=False), mat=mat, uv2=np.stack([A, Bz], -1).reshape(-1, 2))


def cabin(g, h, x0, x1, z0, z1, seed=0, roof_rise=0.22, windows=3, over=0.28, mat=CABIN, bw=0.13, open_front=True):
    """Boarded cabin that follows the hull, with shuttered windows and an arched tin roof."""
    rng = np.random.default_rng(seed)
    xs = np.arange(x0, x1, bw)
    wid = h.wall
    win = [(a, a + 0.62) for a in np.linspace(x0 + 0.45, x1 - 1.1, windows)]
    zw0, zw1 = z0 + (z1 - z0) * 0.46, z0 + (z1 - z0) * 0.84
    for side in (1, -1):
        for x in xs:
            xc = x + bw / 2
            y = side * wid(xc)
            a = np.arctan2(side * (wid(xc + 0.1) - wid(xc - 0.1)), 0.2)
            R = rot((0, 0, 1), a)
            hole = [q for q in win if q[0] < xc < q[1]]
            dz = rng.normal(0, 0.004)
            for za, zb in ((z0 - 0.05, zw0), (zw1, z1)) if hole else ((z0 - 0.05, z1),):
                board(g, np.array([xc, y, (za + zb) / 2 + dz]), bw - 0.004, 0.022, zb - za, mat, R, 0.003)
        for a, b in win:
            y = side * wid((a + b) / 2)
            ya, yb = side * wid(a), side * wid(b)
            q = side * 0.016
            for zz in (zw0, zw1):
                beam(g, (a - 0.04, ya + q, zz), (b + 0.04, yb + q, zz), 0.045, 0.05, FRAME)
            for xx, yy in ((a, ya), (b, yb)):
                beam(g, (xx, yy + q, zw0), (xx, yy + q, zw1), 0.045, 0.045, FRAME, up=(1, 0, 0))
            k = rng.uniform()
            if k < 0.45:  # shutter propped open
                t = rng.uniform(0.7, 1.15)
                H = zw1 - zw0
                d = np.array([0, side * np.sin(t), -np.cos(t)])
                c = np.array([(a + b) / 2, y + q, zw1]) + d * H / 2
                R = rot((1, 0, 0), side * t)
                board(g, c, b - a, 0.018, H, SHUTTER, R, 0.003)
                beam(g, ((a + b) / 2, y, zw0), c + d * H * 0.42, 0.018, 0.018, FRAME, up=(1, 0, 0))
            elif k < 0.75:  # bars
                for xx in np.linspace(a, b, 6)[1:-1]:
                    beam(g, (xx, y, zw0), (xx, y, zw1), 0.016, 0.016, FRAME, up=(1, 0, 0))
        for zz in (z0, z1 - 0.03):
            beam(g, (x0, side * (wid(x0) - 0.03), zz), (x1, side * (wid(x1) - 0.03), zz), 0.05, 0.06, FRAME)
        for xx in np.linspace(x0 + 0.03, x1 - 0.03, 5):
            beam(g, (xx, side * (wid(xx) - 0.035), z0), (xx, side * (wid(xx) - 0.035), z1), 0.06, 0.06, FRAME, up=(1, 0, 0))
    for xe, o in ((x0, 0), (x1, open_front)):
        W = wid(xe)
        for y in np.arange(-W + bw / 2, W, bw):
            if o and abs(y) < W * 0.55:
                continue
            board(
                g,
                np.array([xe, y, (z0 + z1) / 2 + 0.04 + 0.6 * roof_rise * (1 - (y / W) ** 2)]),
                0.022,
                bw - 0.004,
                z1 - z0 + 1.1 * roof_rise * (1 - (y / W) ** 2),
                mat,
                None,
                0.003,
            )
    W = h.eaves(x0, x1)
    for xx in np.arange(x0 - 0.1, x1 + over, 0.8):
        t = np.linspace(-1, 1, 15)
        P = np.column_stack([np.full(15, xx), t * (W - 0.04), z1 + roof_rise * (1 - t**2) - 0.02])
        V, T, Q, uv = sweep(P, rect_section(0.04, 0.035, 0.005), ref=(1, 0, 0))
        g.add(V, T, Q, mat=FRAME, uvw=np.column_stack([uv, uv[:, 0] * 0 + xx]))
    corrugated(g, x0 - 0.22, x1 + over, W, z1 + 0.03, z1 + 0.03 + roof_rise, seed=seed)


def _prow(h):
    """Top of the prow, the direction down along it, and the one out of the bow."""
    A, Bm = h.surf(1.0, 1.0), h.surf(1.0, 0.0)
    D = norm((Bm - A) * [1, 0, 1])
    N = np.array([-D[2], 0, D[0]])
    return A * [1, 0, 1], D, N if N[0] > 0 else -N


def headboard(g, h, seed=0):
    """The red board across the bow: wide top, two arches over the eyes, a tongue with the white anchor; wings run back along the gunwale."""
    O, D, N = _prow(h)
    W = h.surf(1.0, 1.0)[1] + 0.07
    tw = 0.20
    tl = min(0.64, 0.86 * np.linalg.norm(h.surf(1.0, 0.0) - O))
    y = np.unique(np.concatenate([np.linspace(-W, W, 41), [s * (tw + k) for s in (-1, 1) for k in (-0.03, 0.0, 0.012, 0.03, 0.05, 0.08)]]))
    a = np.abs(y)
    q = np.clip((a - tw - 0.05) / (W - tw - 0.05), 0, 1)
    low = np.where(a <= tw, tl - 0.5 * np.maximum(a - tw + 0.03, 0), tl + (0.23 - tl) * smooth(0, 1, np.clip((a - tw) / 0.08, 0, 1)))
    low = np.where(a > tw + 0.05, 0.23 - 0.11 * np.sin(np.pi * q**0.8) - 0.02 * q, low)

    def slab(top, bot, t0, t1, mat, w=1.0):
        P = lambda s, t: O + np.outer(y * w, [0, 1, 0]) + np.outer(np.broadcast_to(s, y.shape), D) + N * t
        n = len(y)
        F = [P(bot, t0), P(bot, t1), P(top, t1), P(top, t0)]
        V = np.concatenate(F)
        g.add(V, quads=grid_quads(4, n, wrap_b=False), mat=mat, uvw=np.column_stack([V[:, 1], V[:, 2], V[:, 0]]), rnd=0.5)
        for i in (0, n - 1):
            V = np.array([F[k][i] for k in range(4)])
            g.add(V, quads=np.array([[0, 1, 2, 3]]), mat=mat, uvw=V[:, [2, 0, 1]], rnd=0.5)

    slab(np.full(len(y), -0.02), low + 0.035, -0.03, 0.045, WHITE, 0.995)
    slab(np.full(len(y), -0.12), low, -0.02, 0.075, RED)
    beam(g, O - D * 0.12 + [-0.06, -W - 0.02, 0.02], O - D * 0.12 + [-0.06, W + 0.02, 0.02], 0.20, 0.055, RED)
    k = 0.30
    c = O + D * (tl * 0.56) + N * 0.081
    V = np.array(
        [
            c - [0, k / 2, 0] + D * k * 0.75,
            c + [0, k / 2, 0] + D * k * 0.75,
            c + [0, k / 2, 0] - D * k * 0.75,
            c - [0, k / 2, 0] - D * k * 0.75,
        ]
    )
    g.add(V, quads=np.array([[0, 1, 2, 3]]), mat=EMBLEM, uv2=np.array([[1, 0], [0, 0], [0, 1], [1, 1.0]]))
    n = 26
    u = np.linspace(0.835, 1.0, n)
    k = ((u - 0.835) / 0.165) ** 1.1
    S = h.surf(u, 1.0)
    dd = 0.05 + 0.20 * k
    L_ = h.surf(u, np.clip(1 - dd / (h.sheer(u) - h.keel(u)), 0, 1))
    out = np.array([0, 0.055, 0])
    up = np.outer(0.05 + 0.14 * k, [0, 0, 1.0])
    for sd in (1, -1):
        m = np.array([1, sd, 1])
        R = [L_ + out, S + out * 1.1 + up, S + [0, -0.10, 0] + up, S + [0, -0.10, 0]]
        V = np.concatenate([r * m for r in R])
        g.add(V, quads=grid_quads(4, n, wrap_b=False), mat=RED, uvw=np.column_stack([V[:, 0], V[:, 2], V[:, 1]]), rnd=0.5)
        V, T, Q = tube((L_ + out * 0.9 - [0, 0, 0.012]) * m, 0.016, 6)
        g.add(V, T, Q, mat=WHITE, uvw=V, rnd=0.5)
        h.band(g, 0.862, 0.998, 0.05, 0.62, sd, EYE)


def plain_prow(g, h, seed=0):
    """Unpainted bow of the smaller traders: timber cap, round white disc, tyre slung over the prow."""
    A = h.surf(1.0, 1.0)
    beam(g, A * [1, -1, 1] + [0, -0.05, 0.03], A + [0, 0.05, 0.03], 0.20, 0.09, TRIM)
    A, D, N = _prow(h)
    c = A + D * 0.42 + N * 0.03
    a = np.linspace(0, 2 * np.pi, 33)[:-1]
    e1 = np.array([0, 1.0, 0])
    V = np.concatenate([[c], c + 0.15 * (np.outer(np.cos(a), e1) + np.outer(np.sin(a), D))])
    g.add(V, np.array([[0, i + 1, (i + 1) % 32 + 1] for i in range(32)]), mat=WHITE, uvw=V, rnd=0.5)
    if seed % 2:
        tyre(g, A + D * 0.25 + N * 0.12 + [0, 0.02, 0], 0.29, 0.09, np.pi / 2)
        rope(g, [A + [-0.1, 0, 0.09], A + N * 0.10 + [0, 0, 0.06], A + D * 0.10 + N * 0.13])


def wheelhouse(g, x0, x1, w, z0, h=1.15, mat=SHUTTER, seed=0):
    """Low pilot house with open windows and a flat boarded roof on top of the living house."""
    zs = z0 + 0.42
    zt = z0 + h
    X = np.linspace(x0, x1, 4)
    for s in (-1, 1):
        for x in X:
            beam(g, (x, s * w, z0), (x, s * w, zt), 0.07, 0.07, mat, up=(1, 0, 0))
        for x in np.arange(x0, x1 - 0.01, 0.16):
            board(g, np.array([x + 0.08, s * w, (z0 + zs) / 2]), 0.156, 0.022, zs - z0, mat)
        for z, k in ((zs, 0.06), (zt - 0.10, 0.16)):
            beam(g, (x0, s * w, z), (x1, s * w, z), 0.05, k, mat)
    for x in (x0, x1):
        for y in np.linspace(-w, w, 4)[1:-1]:
            beam(g, (x, y, z0), (x, y, zt), 0.06, 0.06, mat, up=(1, 0, 0))
        for y in np.arange(-w, w - 0.01, 0.16):
            board(g, np.array([x, y + 0.08, (z0 + zs) / 2]), 0.022, 0.156, zs - z0, mat)
        for z, k in ((zs, 0.06), (zt - 0.10, 0.16)):
            beam(g, (x, -w, z), (x, w, z), 0.05, k, mat)
    for y in np.arange(-w - 0.20, w + 0.19, 0.17):
        board(g, np.array([(x0 + x1) / 2 + 0.06, y + 0.085, zt + 0.05 - 0.05 * (y / w) ** 2]), x1 - x0 + 0.55, 0.166, 0.028, DECK)
    for s in (-1, 1):
        beam(g, (x0 - 0.22, s * (w + 0.21), zt + 0.01), (x1 + 0.34, s * (w + 0.21), zt + 0.01), 0.03, 0.10, FRAME)
    beam(g, (x1 + 0.34, -w - 0.21, zt + 0.02), (x1 + 0.34, w + 0.21, zt + 0.02), 0.03, 0.11, FRAME)


def fence(g, h, x0, x1, top, seed=0):
    """Stakes, rails and dry leaf mats that keep a high load of melons in the hold."""
    rng = np.random.default_rng(seed)
    for s in (-1, 1):
        w = lambda x: s * (float(h.width(x, h.top)) + 0.02)
        xs = np.arange(x0, x1 + 0.1, 0.55)
        for x in xs:
            beam(
                g,
                (x, w(x), h.top - 0.1),
                (x + rng.normal(0, 0.03), w(x) * 1.02, top + rng.uniform(0, 0.10)),
                0.05,
                0.05,
                TRIM,
                up=(1, 0, 0),
            )
        for z in (h.top + 0.25, top - 0.05):
            beam(g, (x0, w(x0), z), (x1, w(x1), z), 0.04, 0.05, TRIM)
        for x in np.arange(x0, x1, 0.045):
            z1 = top - rng.uniform(0, 0.10)
            c = np.array([x, w(x) + s * 0.03, h.top + 0.02])
            d = np.array([rng.normal(0, 0.05), s * 0.02, z1 - c[2]])
            V, T, Q, uv = sweep(
                np.linspace(c, c + d, 4) + rng.normal(0, 0.006, (4, 3)), rect_section(rng.uniform(0.035, 0.06), 0.004, 0.001), ref=(0, 1, 0)
            )
            g.add(V, T, Q, mat=STRAW, uvw=np.column_stack([uv, np.full(len(V), x)]), rnd=rng.uniform())


GHE = {  # kinds of trading boat: length of the cabin (share of the hull), wall height, roof rise, windows, roof over the hold (metres)
    "awning": dict(cabin=0.40, wall=1.58, rise=0.20, windows=3, over=0.28),
    "house": dict(cabin=0.46, wall=1.32, rise=0.06, windows=4, over=0.20),
    "open": dict(cabin=0.24, wall=1.50, rise=0.10, windows=1, over=0.35),
}


class Ghe:
    """Trading boat of the Cai Rang market. kind: "awning" (arched tin house, awning over the hold), "house" (long timber house with a
    ladder and a wheelhouse on top) or "open" (open hold with a high load, small shelter aft). load: 0 empty .. 1 deep in the water.
    red: with the red headboard and the painted eyes, else a plain prow. The numbers below are known without building the mesh."""

    def __init__(self, L=14.0, seed=0, load=0.55, kind="awning", red=True):
        self.L, self.seed, self.load, self.kind, self.red = L, seed, load, kind, red
        self.h = h = Spoon(
            L,
            L * 0.245,
            0.62 + 0.018 * L - load * 0.20,
            0.60 + load * 0.22,
            0.50 + 0.036 * L,
            0.30,
            rake=0.55,
            stern_rake=0.45,
            full=0.60,
            stern=0.64,
            bow=0.37 if red else 0.27,
            thick=0.06,
            power=3.7,
        )
        k = GHE[kind]
        self.top = float(h.top)
        self.cabin = -L / 2 + 1.25, -L / 2 + 1.25 + L * k["cabin"]
        self.fore = L / 2 - L * 0.165  # the foredeck starts here
        self.wall = self.top + k["wall"]
        self.roof = self.wall + 0.05 + k["rise"]  # ridge
        self.eaves = h.eaves(*self.cabin)
        self.hold = dict(x0=self.cabin[1] + 0.5, x1=self.fore - 0.1, z=0.02 - load * 0.05)
        zb = float(h.sheer(np.array(0.90))) - 0.06
        self.bitts = zb + 0.22  # height of the crossbar that the anchor rope is tied to
        self.pole = np.array([L / 2 - 1.45, 0.30, zb - 0.05])
        self.deck = np.array([L / 2 - 1.9, 0, float(h.sheer(np.array(0.86))) - 0.07])
        self.stern = np.array([-L / 2 + 0.7, 0, self.top - 0.04])

    @property
    def key(self):
        return f"ghe {self.L} {self.seed} {self.load} {self.kind} {self.red}"

    @property
    def bow(self):
        """Where the anchor rope leaves the boat."""
        A, D, N = _prow(self.h)
        return A - D * 0.15 + N * 0.09 if self.red else A + [0.02, 0, 0.10]

    def floor(self, x):
        """Height of the planks at boat position x: aft deck, hold or foredeck."""
        if x > self.fore:
            u = min((x - 0.15) / self.L + 0.5, 0.985)
            return float(self.h.sheer(np.array(u))) - 0.075
        return self.top - 0.045 if x < self.hold["x0"] else self.hold["z"] + 0.015

    def build(self):
        L, seed, h, T_ = self.L, self.seed, self.h, self.top
        kind = GHE[self.kind]
        rng = np.random.default_rng(seed + 11)
        g = Geo()
        h.shell(g, 132, 24)
        h.rail(g, 0.12, 0.07, ub=(0.0, 0.97 if self.red else 1.0))
        h.strake(g, 0.27, w=0.05, h=0.035, ub=(0.02, 0.83))
        h.strake(g, 0.50, w=0.05, h=0.03, ub=(0.02, 0.80))
        xc0, xc1 = self.cabin
        xf = self.fore
        h.floor(g, T_ - 0.06, -L / 2 + 0.15, xc1 + 0.5, seed=seed)
        n = int((L / 2 + 0.25 - xf) / 0.16)
        for i in range(n):  # foredeck follows the sheer
            x = xf + (i + 0.5) * 0.16
            u = min((x - 0.15) / L + 0.5, 0.985)
            z = float(h.sheer(np.array(u))) - 0.09
            w = float(h.half(np.array(u))) - 0.04
            board(g, np.array([x, 0, z]), 0.152, 2 * w, 0.03, DECK, rot((0, 1, 0), -0.10 - 0.22 * i / n))
        zh = self.wall
        cabin(g, h, xc0, xc1, T_ - 0.05, zh, seed, roof_rise=kind["rise"], windows=kind["windows"], over=kind["over"])
        h.ribs(g, np.arange(xc1 + 0.6, xf, 0.62))
        zt = T_ + 0.02
        hold = self.hold
        h.floor(g, hold["z"], hold["x0"] - 0.4, hold["x1"] + 0.5, bw=0.2, seed=seed + 3)
        for x in (xf, xc1 + 0.5):
            beam(g, (x, -float(h.width(x, zt)) - 0.02, zt + 0.02), (x, float(h.width(x, zt)) + 0.02, zt + 0.02), 0.13, 0.11, TRIM)
        if self.kind == "house":
            wheelhouse(g, xc0 + 0.25, xc0 + 2.35, min(self.eaves - 0.45, 1.05), zh + 0.10, seed=seed)
            W = h.wall(xc1)
            ladder(g, (xc1 + 0.75, W * 0.62, T_ + 0.02), (xc1 + 0.12, W * 0.62, zh + 0.30))
        if self.kind == "awning":
            tarp(g, xc1 + 0.2, xc1 + 2.5, self.eaves - 0.15, zh + 0.16, zh + 0.02, seed, (TARP, SHADE)[seed % 2])
        if self.kind == "open":
            W = float(h.width(hold["x0"] + 1.0, T_)) + 0.05
            fence(g, h, hold["x0"], hold["x0"] + (hold["x1"] - hold["x0"]) * 0.72, T_ + 0.62, seed)
            for x in (hold["x0"] + 0.1, hold["x0"] + 2.6):
                for s in (-1, 1):
                    beam(g, (x, s * W, T_), (x, s * W, zh + 0.05), 0.06, 0.06, TRIM, up=(1, 0, 0))
            tarp(g, xc1 + 0.2, hold["x0"] + 2.75, W + 0.10, zh + 0.16, zh + 0.08, seed + 1, (SHADE, TARP)[seed % 2], 0.10)
        if seed % 3 != 1:
            antenna(g, (xc0 + 0.9, -0.5, self.roof - 0.1), 2.4 + 0.3 * (seed % 3), seed)
        (headboard if self.red else plain_prow)(g, h, seed)
        self._number(g)
        self._fenders(g, rng)
        board(g, np.array([-L / 2 - 0.55, 0, 0.05]), 0.55, 0.05, 1.5, TRIM)  # rudder
        beam(g, (-L / 2 - 0.45, 0, 0.8), (-L / 2 - 0.25, 0, T_ + 0.75), 0.07, 0.07, TRIM, up=(1, 0, 0))
        beam(g, (-L / 2 - 0.38, 0, T_ + 0.72), (-L / 2 + 0.7, 0.1, T_ + 0.86), 0.05, 0.05, TRIM)
        zb = self.bitts - 0.22
        for s in (1, -1):
            beam(g, (L / 2 - 1.15, s * 0.34, zb - 0.2), (L / 2 - 1.15, s * 0.34, zb + 0.36), 0.10, 0.10, TRIM, up=(1, 0, 0))
        beam(g, (L / 2 - 1.15, -0.50, zb + 0.22), (L / 2 - 1.15, 0.50, zb + 0.22), 0.09, 0.09, TRIM)
        return g

    def _number(self, g):
        """The number is painted on the wall of a timber house, else on the bow planks."""
        h, x = self.h, self.cabin[1] - 1.75
        for s in (1, -1):
            if self.kind != "house":
                h.band(g, 0.70, 0.79, 0.10, 0.34, s, PLATE, read=True)
                continue
            y0, y1 = (s * (h.wall(q) + 0.022) for q in (x, x + 1.25))
            z = self.top + 1.05
            V = np.array([(x, y0, z), (x + 1.25, y1, z), (x + 1.25, y1, z + 0.24), (x, y0, z + 0.24)])
            uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]) if s < 0 else np.array([[1, 0], [0, 0], [0, 1], [1, 1.0]])
            g.add(V, quads=np.array([[0, 1, 2, 3]]), mat=PLATE, uv2=uv)

    def _fenders(self, g, rng):
        """Old tyres on ropes along the sides."""
        L, h = self.L, self.h
        for i, s in enumerate((1, -1, 1, -1, 1, -1)):
            x = (-0.30, -0.26, 0.02, 0.06, 0.27, 0.24)[i] * L + rng.uniform(-0.4, 0.4)
            u = x / L + 0.5
            d = rng.uniform(0.42, 0.60)
            v = 1 - d / float(h.sheer(np.array(u)) - h.keel(np.array(u)))
            p = h.surf(u, v)
            y = p[1] + 0.10
            z = p[2]
            e = 0.05
            yaw = np.arctan2(float(h.half(np.array(u + e)) - h.half(np.array(u - e))), 2 * e * L)
            tyre(g, np.array([x, s * y, z]), yaw=s * yaw + rng.normal(0, 0.05))
            rope(g, [(x, s * (y - 0.06), z + d + 0.05), (x, s * (y + 0.01), z + d - 0.12), (x, s * y, z + 0.22)])


class Sampan:
    """Small rowing sampan (xuong ba la): broad planks, cross thwarts, floor boards, open ends that lift off the water."""

    def __init__(self, L=5.4, width=1.22, seed=0, load=0.3, rise=0.30):
        self.L, self.seed, self.load, self.args = L, seed, load, (width, rise)
        self.h = Hull(
            L,
            width,
            0.34 - 0.08 * load,
            0.12 + 0.08 * load,
            rise,
            rise * 0.72,
            rake=0.55,
            stern_rake=0.42,
            full=0.70,
            stern=0.36,
            bow=0.13,
            flare=0.9,
            thick=0.024,
            power=2.1,
        )
        self.top = float(self.h.top)
        self.thwarts = [-L * 0.33, -L * 0.13, L * 0.10, L * 0.31]

    @property
    def key(self):
        return f"sampan {self.L} {self.seed} {self.load} {self.args}"

    def floor(self, x):
        """Height of the planks at boat position x: floor boards, or the little deck at either end."""
        u = x / self.L + 0.5
        return -0.030 if 0.10 < u < 0.90 else float(self.h.sheer(np.clip(u, 0.02, 0.98))) - 0.01

    def seat(self, x):
        """Height of a thwart at x."""
        return float(self.h.sheer(np.array(x / self.L + 0.5))) - 0.032

    def build(self):
        L, h = self.L, self.h
        g = Geo()
        h.shell(g, 84, 14)
        h.rail(g, 0.050, 0.032, lift=0.006)
        for x in self.thwarts:
            z = self.seat(x) - 0.013
            board(g, np.array([x, 0, z]), 0.17, 2 * float(h.width(x, z)), 0.026, DECK)
        h.ribs(g, np.arange(-L * 0.40, L * 0.41, 0.42), w=0.034)
        h.floor(g, -0.045, -L * 0.34, L * 0.34, bw=0.12, seed=self.seed, inset=0.02)
        for s, u0, u1 in ((1, 0.90, 0.995), (-1, 0.005, 0.10)):
            for u in np.linspace(u0, u1, 5):
                w = float(h.half(np.array(u))) - 0.012
                p = h.surf(np.array(u), np.array(1.0))
                board(g, np.array([p[0], 0, p[2] - 0.018]), L * 0.024, 2 * w, 0.020, DECK, rot((0, 1, 0), -s * 0.16))
        return g


class Canoe:
    """Vo lai: long narrow motor canoe with a long-tail engine."""

    def __init__(self, L=8.2, seed=0, load=0.0):
        self.L, self.seed, self.load = L, seed, load
        self.h = Hull(
            L, 1.15, 0.30, 0.12, 0.42, 0.05, rake=0.9, stern_rake=0.05, full=0.52, stern=0.86, bow=0.05, flare=0.6, thick=0.02, power=1.8
        )
        self.top = float(self.h.top)
        self.thwarts = [-L * 0.36, -L * 0.18, 0.0, L * 0.18]
        self.engine = np.array([-L / 2 + 1.07, 0.06, self.top + 0.44])  # the handle of the engine

    @property
    def key(self):
        return f"canoe {self.L} {self.seed}"

    def floor(self, x):
        return -0.035

    def seat(self, x):
        return float(self.h.sheer(np.array(x / self.L + 0.5))) - 0.038

    def build(self):
        L, h = self.L, self.h
        g = Geo()
        h.shell(g, 90, 12)
        h.rail(g, 0.045, 0.03, mat=WHITE, lift=0.004)
        h.ribs(g, np.arange(-L * 0.42, L * 0.34, 0.8), w=0.03)
        h.floor(g, -0.05, -L * 0.42, L * 0.28, bw=0.14, seed=self.seed)
        for x in self.thwarts:
            z = self.seat(x) - 0.012
            board(g, np.array([x, 0, z]), 0.20, 2 * float(h.width(x, z)), 0.024, DECK)
        x = -L / 2 + 0.12
        z = h.top + 0.20
        for size, c, bevel, mat in (((0.42, 0.30, 0.30), (x, 0, z), 0.03, RED), ((0.22, 0.36, 0.10), (x, 0, z + 0.20), 0.02, DARK)):
            V, T, Q = box(*size, c, bevel)
            g.add(V, T, Q, mat=mat, uvw=V)
        for P, r in (
            ([(x + 0.1, 0.1, z + 0.1), (x + 0.2, 0.2, z + 0.28), (x + 0.02, 0.24, z + 0.30)], 0.025),  # exhaust
            ([(x - 0.15, 0, z - 0.02), (x - 1.4, 0, z - 0.42), (x - 2.5, 0, -0.12)], 0.022),  # shaft
            ([(x + 0.15, 0, z + 0.05), (x + 0.7, 0.05, z + 0.22), (x + 1.0, 0.06, z + 0.24)], 0.014),  # handle
        ):
            V, T, Q = tube(np.array(P), r, 8)
            g.add(V, T, Q, mat=METAL, uvw=V)
        return g
