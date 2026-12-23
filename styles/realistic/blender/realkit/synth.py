"""Building blocks of the soundtrack: noise, filters, envelopes, grains, modes, voices, space, loudness and file output (48 kHz)."""

import zlib
import numpy as np
from numba import njit
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d

SR = 48000
SEED = 1307


def rng(name):
    """Deterministic generator for one named sound."""
    return np.random.default_rng([SEED, zlib.crc32(name.encode())])


def ns(sec):
    return max(1, int(round(sec * SR)))


def tt(n):
    return np.arange(n) / SR


def db(x):
    return 10.0 ** (np.asarray(x, float) / 20)


def env(n, pts):
    """Piecewise linear envelope through (time s, value) points."""
    p = np.array(pts, float)
    return np.interp(tt(n), p[:, 0], p[:, 1])


def perc(n, attack, t60):
    """Fast rise then exponential decay reaching -60 dB after t60 seconds."""
    t = tt(n)
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-6.91 * np.maximum(t - attack, 0) / t60)


def fade(x, fin=0.005, fout=0.005):
    """Raised-cosine fades at both ends (last axis)."""
    x = np.array(x, float)
    n = x.shape[-1]
    for k, s in ((min(ns(fin), n), 1), (min(ns(fout), n), -1)):
        w = 0.5 - 0.5 * np.cos(np.pi * np.arange(k) / k)
        if s > 0:
            x[..., :k] *= w
        else:
            x[..., n - k :] *= w[::-1]
    return x


def wander(g, n, rate):
    """Smooth irregular modulator in about [-1, 1] with roughly `rate` turning points per second."""
    step = SR / rate
    m = int(n / step * 1.6) + 5
    pos = np.cumsum(g.uniform(0.45, 1.55, m) * step) - 2 * step
    val = g.uniform(-1, 1, m)
    while pos[-1] < n:
        pos = np.append(pos, pos[-1] + step)
        val = np.append(val, g.uniform(-1, 1))
    x = np.arange(n)
    i = np.clip(np.searchsorted(pos, x, side="right") - 1, 0, len(pos) - 2)
    u = np.clip((x - pos[i]) / (pos[i + 1] - pos[i]), 0, 1)
    u = u * u * (3 - 2 * u)
    return val[i] * (1 - u) + val[i + 1] * u


def white(g, n):
    return g.standard_normal(n)


def coloured(g, n, a=1.0):
    """Noise with power 1/f^a (1 pink, 2 brown), unit rms, flat below 20 Hz."""
    m = 1 << int(np.ceil(np.log2(n + 16)))
    f = np.fft.rfftfreq(m, 1 / SR)
    s = np.fft.rfft(g.standard_normal(m)) * np.maximum(f, 20.0) ** (-a / 2)
    s[0] = 0
    x = np.fft.irfft(s, m)[:n]
    return x / (np.std(x) + 1e-12)


def _sos(kind, fc, order):
    return signal.butter(order, fc, kind, fs=SR, output="sos")


def lp(x, fc, order=2):
    return signal.sosfilt(_sos("lowpass", min(fc, 0.46 * SR), order), x)


def hp(x, fc, order=2):
    return signal.sosfilt(_sos("highpass", fc, order), x)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(_sos("bandpass", [lo, min(hi, 0.46 * SR)], order), x)


@njit(cache=False)
def _svf(x, fc, q, mode):
    y = np.empty_like(x)
    a = 0.0
    b = 0.0
    k = 1.0 / q
    for i in range(x.size):
        g = np.tan(np.pi * min(max(fc[i], 10.0), 21000.0) / 48000.0)
        v1 = (a + g * (x[i] - b)) / (1.0 + g * (g + k))
        v2 = b + g * v1
        a = 2 * v1 - a
        b = 2 * v2 - b
        y[i] = v2 if mode == 0 else (v1 * k if mode == 1 else x[i] - k * v1 - v2)
    return y


def svf(x, fc, q=0.707, mode="lp"):
    """Time-varying state-variable filter; fc may be a scalar or an array, band-pass has unit peak gain."""
    x = np.ascontiguousarray(x, float)
    fc = np.broadcast_to(np.asarray(fc, float), x.shape).copy()
    return _svf(x, fc, float(q), {"lp": 0, "bp": 1, "hp": 2}[mode])


def norm(x, peak=1.0):
    return x * (peak / (np.max(np.abs(x)) + 1e-12))


def modes(g, dur, freqs, t60s, amps, attack=0.0005, detune=0.0):
    """Modal synthesis: sum of decaying sines (optionally each doubled and detuned so that it beats)."""
    n = ns(dur)
    t = tt(n)
    y = np.zeros(n)
    for f, d, a in zip(freqs, t60s, amps):
        m = min(n, ns(d * 1.2 + attack))
        for df in (0,) if not detune else (-detune, detune * g.uniform(0.6, 1.4)):
            y[:m] += a * np.sin(2 * np.pi * f * (1 + df) * t[:m] + g.uniform(0, 6.3)) * np.exp(-6.91 * t[:m] / d)
    return y * np.minimum(1, t / attack)


def resonate(x, freqs, t60s, gains):
    """Excite a bank of fixed resonances with signal x (wood, iron, stone bodies)."""
    y = np.zeros(len(x))
    for f, d, a in zip(freqs, t60s, gains):
        r = 10 ** (-3 / (d * SR))
        w = 2 * np.pi * f / SR
        y += a * signal.lfilter([np.sin(w)], [1, -2 * r * np.cos(w), r * r], x)
    return y


def grain(g, dur, lo, hi):
    """One short band-limited noise click with a random decay."""
    n = ns(dur)
    return fade(bp(white(g, n + 64), lo, hi, 1)[64:] * perc(n, 0.0004, dur * g.uniform(0.5, 1.0)), 0.0003, 0.001)


def crackle(g, n, rate, lo, hi, dur, tail=1.6, kinds=6):
    """Poisson clicks: `rate` per second (scalar or array), heavy-tailed loudness, several click colours between lo and hi Hz."""
    rate = np.broadcast_to(np.asarray(rate, float), (n,))
    y = np.zeros(n)
    for k in range(kinds):
        hit = np.flatnonzero(g.random(n) < rate / kinds / SR)
        if not len(hit):
            continue
        imp = np.zeros(n)
        imp[hit] = np.minimum(g.pareto(tail, len(hit)) * 0.25 + 0.06, 1.0) * g.choice([-1, 1], len(hit))
        f = lo * (hi / lo) ** ((k + g.random()) / kinds)
        y += signal.oaconvolve(imp, norm(grain(g, dur * g.uniform(0.5, 1.7), f * 0.65, min(f * 1.7, 21000))))[:n]
    return y


def harm(f0, nh, tilt, g=None, fmax=6000.0):
    """Band-limited harmonic source following the frequency array f0, partial k at k^-tilt."""
    ph = 2 * np.pi * np.cumsum(f0) / SR
    y = np.zeros(len(f0))
    for k in range(1, nh + 1):
        ok = np.clip((fmax - k * f0) / 500, 0, 1)
        if not ok.any():
            break
        y += ok * k**-tilt * np.sin(k * ph + (g.uniform(0, 6.3) if g is not None else 0))
    return y


def voice(g, dur, f0, vowels, scale=1.0, breath=0.12, jitter=0.025, tilt=1.1, attack=0.04, release=0.08):
    """Formant voice: f0 [(t, Hz)], vowels [(t, 'a'|'e'|'i'|'o'|'u'|'m')] glide into each other; scale shortens the vocal tract."""
    V = dict(
        a=(760, 1180, 2700, 1.0),
        o=(480, 880, 2550, 1.0),
        e=(500, 1750, 2500, 0.9),
        i=(320, 2150, 2950, 0.7),
        u=(340, 820, 2350, 0.8),
        m=(270, 1050, 2350, 0.35),
    )
    n = ns(dur)
    t = tt(n)
    f = env(n, f0) * (1 + jitter * wander(g, n, 24) + 0.012 * np.sin(2 * np.pi * 5.3 * t + g.uniform(0, 6)))
    src = harm(f, 45, tilt, None, 5000) + breath * bp(white(g, n), 400, 5000) * 1.6
    vt = [v[0] for v in vowels]
    tab = np.array([V[v[1]] for v in vowels])
    out = np.zeros(n)
    for k, (bw, gn) in enumerate(((90, 1.0), (120, 0.6), (200, 0.22))):
        fc = np.interp(t, vt, tab[:, k]) * scale * (1 + 0.02 * wander(g, n, 9))
        out += gn * svf(src, fc, float(np.mean(fc)) / bw, "bp")
    out = out * np.interp(t, vt, tab[:, 3]) * env(n, [(0, 0), (attack, 1), (max(attack, dur - release), 0.85), (dur, 0)])
    return norm(out)


def stick_slip(g, dur, rate, body, decays, gains):
    """Creak of wood under load: irregular slip impulses (rate [(t, Hz)]) ringing a resonant body."""
    n = ns(dur)
    r = env(n, rate) * (1 + 0.5 * wander(g, n, 14))
    ph = np.cumsum(r) / SR
    i = np.flatnonzero(np.diff(np.floor(ph)) > 0)
    imp = np.zeros(n)
    imp[i] = g.uniform(0.35, 1.0, len(i))
    imp = signal.lfilter([1], [1, -0.6], imp)
    return norm(resonate(imp, body, decays, gains) * env(n, [(0, 0), (0.08, 1), (dur * 0.75, 0.8), (dur, 0)]))


@njit(cache=False)
def _pluck(buf, n, damp):
    y = np.empty(n)
    m = buf.size
    prev = 0.0
    for i in range(n):
        j = i % m
        v = buf[j]
        y[i] = v
        buf[j] = damp * 0.5 * (v + prev)
        prev = v
    return y


def pluck(g, f, dur, bright=0.5):
    """Karplus-Strong plucked string."""
    m = int(round(SR / f - 0.5))
    b = lp(white(g, m + 200), 800 + 5000 * bright)[200:]
    b -= b.mean()
    return norm(_pluck(np.ascontiguousarray(b), ns(dur), 0.996)) * perc(ns(dur), 0.002, dur * 1.3)


def pan(x, p):
    """Constant-power panning of a mono signal; p in [-1, 1], scalar or array."""
    a = (np.clip(p, -1, 1) + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)]) * np.sqrt(2) * 0.8


def wide(g, make, width=0.6):
    """Stereo noise bed from make(generator): a shared part plus independent sides, so that mono never cancels."""
    c, l, r = make(g), make(g), make(g)
    k = np.sqrt(1 - width * width)
    return np.stack([k * c + width * l, k * c + width * r])


def doppler(src, src_t0, times, dist, c=343.0):
    """Signal heard from a moving source: src starts at src_t0, dist(times) is source-listener distance at emission time."""
    arrive = times + dist / c
    t = np.arange(ns(arrive[-1] - arrive[0])) / SR + arrive[0]
    te = np.interp(t, arrive, times)
    return np.interp((te - src_t0) * SR, np.arange(len(src)), src, left=0, right=0), te, arrive[0]


def impulse_response(name, rt60, bright, pre, echoes, diffuse, length=None):
    """Synthetic stereo IR: discrete echoes (time s, gain) from distant surfaces plus a diffuse tail that darkens as it decays."""
    g = rng("ir" + name)
    n = ns(length or rt60 * 1.1 + pre)
    out = np.zeros((2, n))
    t = tt(n)
    for ch in range(2):
        tail = sum(
            bp(white(g, n), lo, hi, 1) * np.exp(-6.91 * t / (rt60 * k)) * a
            for lo, hi, k, a in ((60, 500, 1.2, 1.0), (500, 2500, 1.0, 0.8), (2500, 9000, 0.5, bright))
        )
        tail *= np.clip((t - pre) / 0.06, 0, 1)
        tail *= diffuse / (np.sqrt(np.sum(tail**2)) + 1e-12)
        out[ch] = tail
        for d, a in echoes:
            i = ns(d * g.uniform(0.93, 1.07))
            k = grain(g, 0.006, 150, 3500 + 6000 * bright)
            k *= a / (np.sqrt(np.sum(k**2)) + 1e-12)
            out[ch, i : i + len(k)] += k[: max(0, n - i)]
    return fade(out, 0.001, 0.1)


def convolve(x, ir):
    """Stereo send buffer through a stereo IR, same length as the input."""
    return np.stack([signal.oaconvolve(x[c], ir[c])[: x.shape[1]] for c in range(2)])


K_B = ([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
K_A = ([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])


def _kpower(x, block, hop):
    y = signal.lfilter(*K_A, signal.lfilter(*K_B, x, axis=1), axis=1)
    c = np.concatenate([[0], np.cumsum(np.sum(y**2, 0))])
    i = np.arange(0, x.shape[1] - block + 1, hop)
    return (c[i + block] - c[i]) / block


def loudness(x):
    """Integrated loudness after ITU-R BS.1770-4 (stereo, gated), LUFS."""
    p = _kpower(x, ns(0.4), ns(0.1))
    l = -0.691 + 10 * np.log10(p + 1e-20)
    p1 = p[l > -70]
    rel = -0.691 + 10 * np.log10(p1.mean()) - 10
    return float(-0.691 + 10 * np.log10(p[(l > -70) & (l > rel)].mean()))


def short_loudness(x, win=1.0, hop=1.0):
    """Ungated K-weighted loudness per window."""
    return -0.691 + 10 * np.log10(_kpower(x, ns(win), ns(hop)) + 1e-20)


def peak4(x):
    """Per-sample true peak (4x oversampled), maximum over channels."""
    up = np.abs(signal.resample_poly(x, 4, 1, axis=1, window=("kaiser", 8.0))).max(0)
    return np.maximum(up[: x.shape[1] * 4].reshape(-1, 4).max(1), np.abs(x).max(0))


@njit(cache=False)
def _release(g, k):
    y = np.empty_like(g)
    s = 1.0
    for i in range(g.size):
        s = min(g[i], s + (1.0 - s) * k)
        y[i] = s
    return y


def limiter_gain(x, ceiling_db=-1.2, look=0.004, release=0.12):
    """Gain curve of a look-ahead true-peak limiter."""
    g = np.minimum(1.0, db(ceiling_db) / (peak4(x) + 1e-12))
    n = ns(look)
    g = _release(minimum_filter1d(g, 2 * n + 1), 1 / (release * SR))
    return uniform_filter1d(g, n)


def write_wav24(path, x):
    """Stereo float array (2, n) to a 24-bit WAV."""
    q = np.round(np.clip(x.T.ravel(), -1, 1 - 2**-23) * 2**23).astype("<i4")
    data = q.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    head = (
        b"RIFF"
        + (36 + len(data)).to_bytes(4, "little")
        + b"WAVEfmt "
        + b"".join(v.to_bytes(s, "little") for v, s in ((16, 4), (1, 2), (2, 2), (SR, 4), (SR * 6, 4), (6, 2), (24, 2)))
    )
    with open(path, "wb") as f:
        f.write(head + b"data" + len(data).to_bytes(4, "little") + data)
