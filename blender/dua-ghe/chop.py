"""Small waves under a fast boat. The hull is carried by the water only where it touches: it is thrown up by a crest, falls freely and
slams into the next one, and the people on it are shaken with it. Solved once in small steps, then read at any second.

    chop = Chop(way, hits=[(1.2, 0.09, 5.0, 2.5)])      # way(t): metres along the canal; a group of waves that is met at second 1.2"""

import numpy as np

G, STEP = 9.81, 1 / 480
FORE = np.array([2.6, 1.2, -0.4, -2.2])  # places along the hull that the water carries, metres before the middle
SHARE = np.array([0.16, 0.26, 0.28, 0.30])
DEEP = 0.07  # how deep they sit at rest: this gives a natural swing of about two a second
TURN = 1.9**2  # inertia against pitching, for each kilogram


class Chop:
    def __init__(self, way, hits, seconds=6.0, seat=1.62, slant=0.25, ripple=0.007):
        """hits: (second, height of a crest over the calm water, metres from crest to crest, crests in the group). seat: where the one sits
        whose eyes we see, metres before the middle. slant: how much the crests lie across the canal."""
        self.way, self.slant, self.ripple = way, slant, ripple
        self.hits = [(at, float(way(at)), high, 2 * np.pi / long, long, 0.42 * n * long) for at, high, long, n in hits]
        self._solve(np.arange(-1.5, seconds + 0.5, STEP), seat)

    def height(self, x, y, t):
        """Height of these waves over the calm water. They run towards the boat."""
        h = np.zeros(np.broadcast(x, y).shape)
        for at, y0, high, k, long, wide in self.hits:
            u = y - y0 + np.sqrt(G / k) * (t - at)
            h = h + high * np.exp(-((u / wide) ** 2)) * np.cos(k * (u + self.slant * x))
        return h + self.ripple * (np.sin(2.1 * y + 5.0 * t) + np.sin(3.3 * y + 1.7 * x + 6.4 * t + 1.0))

    def _solve(self, T, seat):
        z = pitch = vz = vp = low = vl = 0.0
        out = np.zeros((len(T), 5))
        old = None
        w, calm = 2 * np.pi * 2.2, float((SHARE * FORE).sum()) * G
        for i, t in enumerate(T):
            y = float(self.way(t))
            h = self.height(0.0, y + FORE, t)
            dh = (h - old) / STEP if old is not None else 0 * h
            old = h
            d = DEEP + h - z - FORE * pitch
            dd = dh - vz - FORE * vp
            push = SHARE * (G * np.minimum((np.maximum(d, 0) / DEEP) ** 1.25, 6.0) + (d > 0) * dd * np.where(dd > 0, 11.0, 3.5))
            push = np.maximum(push, 0)  # water does not hold on to the boat
            az, ap = push.sum() - G, ((push * FORE).sum() - calm) / TURN
            vz, vp = vz + az * STEP, vp + ap * STEP
            z, pitch = z + vz * STEP, pitch + vp * STEP
            shock = az + seat * ap
            vl += (-shock - 2 * 0.42 * w * vl - w * w * low) * STEP  # back and neck give like a spring
            low += vl * STEP
            out[i] = z, pitch, 0.13 * np.tanh(low / 0.13), shock, d.max()
        self.T, self.out = T, out

    def at(self, t):
        """Lift of the middle (m), pitch (rad, bow up), how far the head of a rider moves against the seat (m)."""
        return tuple(float(np.interp(t, self.T, self.out[:, i])) for i in range(3))

    def slams(self, least=9.0):
        """(second, strength in g) of every blow."""
        a = self.out[:, 3]
        top = np.flatnonzero((a[1:-1] > a[:-2]) & (a[1:-1] >= a[2:]) & (a[1:-1] > least)) + 1
        keep = []
        for i in top:
            if keep and self.T[i] - self.T[keep[-1]] < 0.15:
                keep[-1] = i if a[i] > a[keep[-1]] else keep[-1]
            else:
                keep.append(i)
        return [(float(self.T[i]), float(a[i] / G)) for i in keep]
