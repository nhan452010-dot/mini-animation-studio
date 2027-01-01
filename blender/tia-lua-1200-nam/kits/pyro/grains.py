"""What a burning star really leaves behind: hundreds of single glowing grains, packed and white at the star, loose and dark at the end of the trail.

A smooth trail seen from near is a neon tube. Pictures taken inside real shells show no line at all: a white point, behind it a crowd of sparks so dense that they melt together, then
single ones that drift apart, cool and go out. Use this wherever the camera comes nearer than about 200 m (key `grains` of a shell).

A trail has a fixed list of places in line. Place j sheds a grain every `tail` seconds, always at the same moments, so a grain never jumps: position, light and colour are closed
formulas of its age. The first places of the list are drawn from any distance, the later ones only near the lens; the light of the trail stays the same."""
import numba as nb
import numpy as np

from film.types import Segments

GOLDEN = 0.6180339887498949
BREAK = 1.9              # 1/s, how fast the arms of a broken star lose their push
FULL = 1.095             # so that a grown trail of grains gives as much light as a smooth trail of the same power


@nb.njit(cache=True, inline="always")
def _u(key, channel):
    x = np.uint64(key) * np.uint64(0x9E3779B97F4A7C15) + np.uint64(channel) * np.uint64(0xD1B54A32D192ED03) + np.uint64(12345)
    x ^= x >> np.uint64(30)
    x *= np.uint64(0xBF58476D1CE4E5B9)
    x ^= x >> np.uint64(27)
    x *= np.uint64(0x94D049BB133111EB)
    x ^= x >> np.uint64(31)
    return float(x >> np.uint64(11)) / 9007199254740992.0


@nb.njit(cache=True, inline="always")
def _normal(key, channel):
    return np.sqrt(-2 * np.log(1 - _u(key, channel))) * np.cos(2 * np.pi * _u(key, channel + 1))


@nb.njit(cache=True, parallel=True)
def _shed(start, x0, v0, impulse, when, k, breeze, sink, settle, lives, power, first, second, turn, age, tail, shutter, eye, near, most, scatter, grain, metal, short, pale, seed, a, b, rgb, r):
    for i in nb.prange(len(sink)):
        for j in range(start[i + 1] - start[i]):
            at = start[i] + j
            r[at] = 0.0
            phase = (j * GOLDEN + _u(seed * 7_919 + i, 1)) % 1.0
            cycle = np.floor(age / tail - phase)
            born = (cycle + phase) * tail
            old = age - born
            key = ((seed * 1_000_003 + i) * 100_003 + j) * 64 + int(cycle) + 1
            life = tail * (0.04 + 0.96 * _u(key, 2) ** short)
            if born <= 0.02 or born >= lives[i] or old >= life:
                continue
            e, q = np.exp(-k * born), np.exp(-born / settle)
            ge, gq = np.exp(-2.6 * old), 1 / 2.6                                      # the grain brakes at once, then it drifts
            past = max(old - shutter, 0.0)
            pe = np.exp(-2.6 * past)
            heavy = 2.0 + 5.0 * _u(key, 3)                                            # m/s, how fast this grain falls
            kick = scatter * (0.35 + 1.3 * _u(key, 4))
            d2 = 0.0
            part = max(born - when[i], 0.0)                                           # since the star broke into arms
            ae = np.exp(-BREAK * part)
            for c in range(3):
                down = -1.0 if c == 2 else 0.0
                p = x0[c] + v0[i, c] * (1 - e) / k + breeze[i, c] * (born - (1 - e) / k) + down * sink[i] * (born - settle * (1 - q)) + impulse[i, c] * (1 - ae)
                v = v0[i, c] * e + breeze[i, c] * (1 - e) + down * sink[i] * (1 - q) + (impulse[i, c] * BREAK * ae if part > 0 else 0.0)
                v = 0.10 * v + kick * _normal(key, 5 + 2 * c)
                w = breeze[i, c] + down * heavy
                a[at, c] = p + (v - w) * (1 - ge) * gq + w * old
                b[at, c] = p + (v - w) * (1 - pe) * gq + w * past
            # The wake curls: neighbours drift the same way, the older the further.
            x, y, z = a[at, 0], a[at, 1], a[at, 2]
            curl = 1.1 * scatter * old * old / (old + 0.6) * 0.5
            for c, (f, g, h) in enumerate(((0.071, 0.113, 1.7), (0.083, 0.061, 4.1), (0.057, 0.097, 2.9))):
                s = curl * (np.sin(f * (y if c == 0 else x) + g * z + h) + 0.5 * np.sin(2.7 * f * z + 2.1 * g * x + 2 * h + i))
                a[at, c] += s
                b[at, c] += s
            for c in range(3):
                d2 += (a[at, c] - eye[c]) ** 2
            d = np.sqrt(d2)
            n = min(max(near * 60.0 / d, 60.0), most)
            share = min(1.0, (n - j) / (0.25 * n))
            if share <= 0:
                continue
            u = old / life
            light = (0.30 + 0.7 * _u(key, 11) ** 2 + 5.0 * _u(key, 11) ** 14) * (1 - u) ** 1.3 * (1 + 3.0 * np.exp(-old / 0.07))
            light *= 1 + 0.55 * np.sin(2 * np.pi * (_u(key, 12) + old * (5 + 14 * _u(key, 13))))
            light *= FULL / (0.04 + 0.96 / (1 + short)) * power[i] * share / (0.875 * n)
            if _u(key, 14) < metal:                                                   # iron and titanium: they do not take the colour of the star
                heat = 1 - 0.75 * u
                col = (1.0, 0.16 + 0.62 * heat, 0.02 + 0.50 * heat ** 2.2)
                for c in range(3):
                    rgb[at, c] = light * 1.5 * col[c]
            else:
                w = min(max((born / lives[i] - turn[i]) / 0.05 + 0.5, 0.0), 1.0)
                deep = 1 + 0.8 * u                                                    # a cooling grain loses its weaker colours first
                wan = pale * (0.30 * np.exp(-old / 0.12) + 0.10 * _u(key, 16))        # fresh from the star it is almost white
                for c in range(3):
                    own = max(first[c] + (second[c] - first[c]) * w, 1e-4) ** deep
                    rgb[at, c] = light * (own + (1 - own) * wan)
            r[at] = grain * (0.6 + 0.9 * _u(key, 15)) * (1 - 0.5 * u)


def shed(x0, v0, k, breeze, sink, settle, lives, power, first, second, turn, age, tail, shutter, eye, seed, near=6000, most=40000, scatter=1.6, grain=0.03, metal=0.06, short=2.4, pale=1.0, arms=None) -> Segments:
    """near: grains of one trail for a lens 60 m away (twice as near: twice as many). scatter: m/s sideways. metal: part of the grains that burn white and gold.
    short: above 1 most grains die near the star and few reach the end of the tail; the smaller, the longer the trail looks.
    pale: how much white is in a young grain. 1 near the lens, where every grain is a point; about 0.2 for a wide picture, where thousands melt and white would wash out the colour.
    arms: (metres sideways (n, 3), second of the break (n,)) for a star that breaks into arms on its way."""
    impulse, when = arms or (np.zeros_like(v0), np.full(len(v0), np.inf))
    s = np.linspace(max(age - tail, 0), min(age, float(lives.max())), 24)[None, :, None]
    e, q = np.exp(-k * s), np.exp(-s / settle)
    p = x0 + v0[:, None] * (1 - e) / k + breeze[:, None] * (s - (1 - e) / k) - np.array([0, 0, 1.0]) * sink[:, None, None] * (s - settle * (1 - q))
    p = p + impulse[:, None] * (1 - np.exp(-BREAK * np.maximum(s - when[:, None, None], 0)))
    gap = np.linalg.norm(p[:, 1:] - p[:, :-1], axis=2).max(1) * 0.5
    d = np.maximum(np.linalg.norm(p - eye, axis=2).min(1) - gap, 4.0)
    count = np.where(power > 0, np.clip(near * 60 / d, 60, most), 0).astype(np.int64) + 1
    start = np.concatenate([[0], np.cumsum(count)])
    n = start[-1]
    a, b, rgb, r = np.empty((n, 3)), np.empty((n, 3)), np.zeros((n, 3)), np.empty(n)
    _shed(start, np.asarray(x0, float), v0, impulse, when, float(k), breeze, sink, float(settle), lives, power, np.asarray(first, float), np.asarray(second, float), turn, float(age), float(tail),
          float(shutter), np.asarray(eye, float), float(near), float(most), float(scatter), float(grain), float(metal), float(short), float(pale), int(seed), a, b, rgb, r)
    on = r > 0
    return Segments(a[on], b[on], rgb[on], r[on], np.ones(on.sum(), np.uint8))
