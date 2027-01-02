"""Shorthand for writing music in film seconds."""
import numpy as np

from .player import HOME, Score, pitch

CHORDS = {"": (0, 4, 7), "m": (0, 3, 7), "5": (0, 7), "sus4": (0, 5, 7), "sus2": (0, 2, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11), "add9": (0, 4, 7, 14), "madd9": (0, 3, 7, 14), "dim": (0, 3, 6)}


def notes(text):
    return [pitch(w) for w in text.split()]


class Pen(Score):
    def n(self, patch, p, t, dur, d, art="sus", shape=(1.0,), **k):
        """One note, or several at once when p holds several names."""
        for q in (notes(p) if isinstance(p, str) else np.atleast_1d(p)):
            if patch == "women" and q > 81:
                q -= 12  # no section sings a high B flat all day
            if patch == "vln1" and q > 96 and art != "hrm":  # above the recorded violins only their harmonics sound real
                if art == "stc":
                    continue
                self.add(t=t, dur=dur, pitch=float(q), d=d, patch=patch, art="hrm", shape=tuple(np.atleast_1d(shape)), **k)
                continue
            self.add(t=t, dur=dur, pitch=float(q), d=d, patch=patch, art=art, shape=tuple(np.atleast_1d(shape)), **k)

    def line(self, patch, text, t, d, unit=0.5, art="sus", oct=0, shape=None, attack=None, gain=0.0, **k):
        """A melody: 'F5:1 E5:.5 -:.5 A5:2'. Lengths count in units of `unit` seconds, '-' rests, '~' after a length breathes before the next note."""
        linked = False
        items = text.split()
        total = sum(float(i.split(":")[1].rstrip("~!")) for i in items)
        at = 0.0
        for item in items:
            name, length = item.split(":")
            hard, breathe = length.endswith("!"), length.endswith("~")
            length = float(length.rstrip("~!"))
            if name != "-":
                u = (at + 0.5 * length) / total
                level = d if np.isscalar(d) else float(np.interp(u, np.linspace(0, 1, len(d)), d))
                own = shape or ((0.92, 1.0, 0.94) if length * unit > 0.4 else (1.0, 0.95))
                long = length * unit * (0.9 if breathe else 1.0)
                joined = linked and not hard and art == "sus"
                self.n(patch, pitch(name) + 12 * oct, t + at * unit, long, level, art, own, legato=joined, gain=gain, **k)
                if (attack is not None or hard) and not joined and patch in HARD:
                    self.n(patch, pitch(name) + 12 * oct, t + at * unit, 0.12, level, "stc", gain=gain + (attack or 0) - 3, **k)
                linked = not breathe
            else:
                linked = False
            at += length

    def tutti(self, parts, t, dur, d, shape=(1.0, 0.92), hard=0.0, gain=0.0, **k):
        """A chord for many: {'cb': 'D2', 'vc': 'D3 A3'}. `hard` adds struck or short attacks on top, in dB."""
        for patch, text in parts.items():
            for q in notes(text):
                self.n(patch, q, t, dur, d, "sus", shape, gain=gain, **k)
                if hard is not None and patch in HARD:
                    self.n(patch, q, t, 0.15, d, "stc", gain=gain + hard - 2)

    def motor(self, patch, text, t0, t1, d, step=0.125, accents=(1, 0.8, 0.86, 0.8), art="stc", oct=0, **k):
        """A repeated figure of short notes from t0 to t1. '-' rests."""
        cells = [None if w == "-" else pitch(w) + 12 * oct for w in text.split()]
        for i in range(int(round((t1 - t0) / step))):
            q = cells[i % len(cells)]
            if q is None:
                continue
            u = i * step / max(t1 - t0, 1e-6)
            level = d if np.isscalar(d) else float(np.interp(u, np.linspace(0, 1, len(d)), d))
            self.n(patch, q, t0 + i * step, step * 0.8, level * accents[i % len(accents)], art, **k)

    def hit(self, patch, t, d, gain=0.0, pan=0.0, rate=1.0, dur=0.0, shape=(1.0,), **k):
        self.add(t=t, dur=dur, pitch=0.0, d=d, patch=patch, art="hit", gain=gain, pan=pan, rate=rate, shape=tuple(np.atleast_1d(shape)), **k)

    def taiko(self, t, d, size=1.0, gain=0.0):
        """A row of big drums struck by several players, never quite together."""
        k = self.seeded(t)
        self.hit("giant", t, min(1, d), gain + 1, -0.15, 0.62 / size ** 0.3)
        self.hit("giant.stick", t + k.uniform(0.002, 0.010), d * 0.95, gain - 4, 0.25, 0.72 / size ** 0.3)
        self.hit("tom.lo", t + k.uniform(0.003, 0.012), d, gain - 2, -0.38, 0.66 / size ** 0.3)
        self.hit("tom.lo", t + k.uniform(0.004, 0.014), d * 0.96, gain - 4, 0.42, 0.58 / size ** 0.3)
        if d > 0.55:
            self.hit("gran", t, d, gain - 1, 0.0, 0.9)

    def tap(self, t, d, gain=0.0, pan=0.0):
        """One player on a smaller drum, for the figures between the big strokes."""
        k = self.seeded(t + pan)
        self.hit(("tom.hi", "tom.hi.stk")[int(k.integers(2))], t, d, gain - 3, pan, 0.78)
        self.hit("giant.stick", t + k.uniform(0, 0.006), d * 0.9, gain - 8, -pan, 0.95)

    def drums(self, pattern, t0, step, d, gain=0.0, t1=None):
        """'X' row of big drums, 'x' soft row, 'o' small drum right, 'c' small drum left, '.' rest."""
        i, t = 0, t0
        end = t1 if t1 is not None else t0 + step * len(pattern)
        while t < end - 1e-6:
            c = pattern[i % len(pattern)]
            u = (t - t0) / max(end - t0, 1e-6)
            level = d if np.isscalar(d) else float(np.interp(u, np.linspace(0, 1, len(d)), d))
            if c == "X":
                self.taiko(t, level, gain=gain)
            elif c == "x":
                self.taiko(t, level * 0.75, 0.7, gain - 2)
            elif c in "oc":
                self.tap(t, level * 0.8, gain, 0.4 if c == "o" else -0.4)
            i, t = i + 1, t + step

    def swell(self, peak, d=0.8, gain=0.0, length=2.0):
        """A cymbal roll that arrives exactly at `peak`."""
        self.add(t=peak - length, dur=length, pitch=0.0, d=d, patch="cym.roll", art="hit", gain=gain, shape=(0.0, 0.2, 0.5, 1.0), pan=0.3, release=0.03, skip=max(0.01, 2.08 - length))

    def gliss(self, t, d, key, down=False, gain=0.0, dur=0.0, pan=0.1, shape=(1.0,)):
        """The đàn tranh swept over all strings. Recorded in B pentatonic; `key` moves it to another five notes, in semitones."""
        self.hit("gliss.down" if down else "gliss.up", t, d, gain, pan, 2 ** (key / 12), dur, shape, stem="keys")

    @staticmethod
    def seeded(t):
        return np.random.default_rng([9, int(round(t * 4000)) & 0xFFFFFFF])


HARD = {"vln1", "vln2", "vla", "vc", "cb", "horns", "tpts", "tbns", "tuba"}
assert HARD <= set(HOME)
