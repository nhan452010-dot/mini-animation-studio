"""The few sounds no orchestra makes: pressure below the basses, a machine's pulse, air that rises. Used sparingly."""
import numpy as np
from scipy import signal

from .library import SR, hertz
from .player import _darken, _place, pitch


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def _fade(x, a, b):
    i, j = int(a * SR), int(b * SR)
    if i:
        x[..., :i] *= np.sin(np.linspace(0, np.pi / 2, i)) ** 2
    if j:
        x[..., -j:] *= np.cos(np.linspace(0, np.pi / 2, j)) ** 2
    return x


class Synth:
    def __init__(self, total):
        self.track = np.zeros((2, total))

    def put(self, x, t, gain):
        _place(self.track, np.atleast_2d(x) * np.ones((2, 1)) * 10 ** (gain / 20), int(round(t * SR)))

    def drop(self, t, p="D1", gain=-10, sec=2.4):
        """A deep fall of pressure under a blow, with enough second harmonic for small speakers."""
        u = _t(sec)
        f = hertz(pitch(p)) * (1 + 1.1 * np.exp(-u / 0.05))
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = (np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.16 * np.sin(3 * ph)) * np.exp(-u / (sec * 0.28))
        self.put(_fade(np.tanh(1.3 * x), 0.004, 0.2), t, gain)

    def bed(self, t, dur, chord, gain=-24, dark=500, shape=(0.0, 1.0, 1.0, 0.0), seed=1):
        """Slow warm tone under everything: many slightly mistuned voices behind a low pass."""
        g = np.random.default_rng([3, seed])
        u = _t(dur)
        out = np.zeros((2, len(u)))
        for p in chord.split():
            for k in range(6):
                f = hertz(pitch(p) + g.normal(0, 0.05)) * (1 + 0.0012 * np.sin(2 * np.pi * g.uniform(0.1, 0.35) * u + g.uniform(0, 6)))
                ph = 2 * np.pi * np.cumsum(f) / SR + g.uniform(0, 6)
                wave = sum(np.sin(h * ph) / h ** 1.25 for h in range(1, 13) if h * hertz(pitch(p)) < 5000)
                a = g.uniform(0.15, 0.85) * np.pi / 2
                out += np.stack([np.cos(a) * wave, np.sin(a) * wave])
        level = np.interp(u, np.linspace(0, dur, len(shape)), shape)
        _darken(out, np.maximum(80.0, dark * (0.45 + 0.55 * level) * np.ones(len(u))), SR)
        out /= np.sqrt((out ** 2).mean()) + 1e-9
        self.put(_fade(out * level, 0.02, 0.02), t, gain)

    def pulse(self, t0, t1, roots, step=0.125, gain=-16, open_=(400, 1800), accents=(1, 0.5, 0.7, 0.5)):
        """A machine's sixteenth notes. roots: [(from second, note)]."""
        n = int(round((t1 - t0) / step))
        for i in range(n):
            t = t0 + i * step
            p = [r for s, r in roots if s <= t + 1e-6][-1]
            u = _t(step * 0.92)
            f = hertz(pitch(p))
            x = np.zeros((2, len(u)))
            for ch, det in ((0, 0.997), (1, 1.003)):
                saw = signal.sawtooth(2 * np.pi * f * det * u) + 0.6 * signal.sawtooth(2 * np.pi * 2 * f * u) + 0.8 * np.sin(2 * np.pi * f * u)
                x[ch] = saw
            v = (t - t0) / max(t1 - t0, 1e-6)
            top = open_[0] + (open_[1] - open_[0]) * v
            a = accents[i % len(accents)]
            _darken(x, 120 + top * a * np.exp(-u / 0.06), SR)
            self.put(_fade(x * np.exp(-u / 0.11), 0.002, 0.012), t, gain + 20 * np.log10(a))

    def rise(self, t0, t1, gain=-20, lo=300, hi=6000, tone=None):
        """Air, and if wanted a tone, that climbs to t1 and stops dead."""
        u = _t(t1 - t0)
        v = u / u[-1]
        g = np.random.default_rng([5, int(t0 * 100)])
        x = g.standard_normal((2, len(u)))
        x = signal.sosfilt(signal.butter(2, 150, "highpass", fs=SR, output="sos"), x, axis=1) * 0.4
        _darken(x, lo * (hi / lo) ** v, SR)
        if tone:
            a, b = (pitch(p) for p in tone)
            ph = 2 * np.pi * np.cumsum(hertz(a + (b - a) * v ** 1.5)) / SR
            x += 0.25 * sum(np.sin(h * ph) / h for h in (1, 2, 3))
        self.put(_fade(x * v ** 2.2, 0.02, 0.006), t0, gain)
