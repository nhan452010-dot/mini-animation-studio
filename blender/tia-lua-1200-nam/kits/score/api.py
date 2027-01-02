"""Score kit: the music of the film, played by recorded instruments in a hall made of numbers.

    music() -> (2, n)              the whole score, at 48 kHz, before the mix with the fireworks
    sections() -> {name: (2, n)}   strings, brass, choir, solo, keys, drums, synth: the same music in parts

The film is cut into acts at the written silences. Each act is played on its own, so no room sound leaks through a silence into the next act. The last act runs on over the first
picture: the film is a ring. Played parts are kept in $TIA_SCORE_CACHE (default ~/.cache/tia-score) and played again only if their notes or the code changed.
"""
import hashlib
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
from numba import njit
from scipy import ndimage, signal

from . import hall, library, piece, player
from .library import SR

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "styles" / "realistic" / "blender"))
from realkit import synth  # noqa: E402

SECONDS = 116.0
LOUD = -15.0  # LUFS of the music alone
N = int(SECONDS * SR)
# (first second, last second, seconds of fade that end there). The fade is short where the silence is a blow, long where the music may die away.
ACTS = [(0.0, 10.75, 0.03), (11.0, 12.4, 0.01), (12.5, 25.32, 0.03), (25.75, 44.78, 0.012), (45.0, 59.0, 0.006),
        (59.5, 65.3, 0.9), (65.9, 66.97, 0.012), (67.0, 82.5, 0.02), (82.52, 102.3, 0.04), (102.5, SECONDS, 0.0)]
WET = {"strings": -3.5, "brass": -2.5, "choir": -1.0, "solo": -3.0, "keys": -4.0, "drums": -5.5}
LEVEL = {"strings": 0.0, "brass": 0.0, "choir": -2.0, "solo": 0.0, "keys": 0.0, "drums": 5.0, "synth": 0.0}
# Tone of the whole: weight under 160 Hz, a little less honk around 600, air on top. Set by measuring, third octave by third octave, against published film scores.
TONE = ((20, 0), (40, 1), (63, 4), (100, 4.5), (160, 3), (250, 0), (400, 0), (630, -2.5), (1000, -1.5), (1600, 1), (2500, 2), (4000, 3), (6300, 5), (10000, 7), (16000, 6), (24000, 0))
CACHE = Path(os.environ.get("TIA_SCORE_CACHE", "~/.cache/tia-score")).expanduser()


def _code():
    here = Path(__file__).parent
    return hashlib.sha256(b"".join((here / f"{m}.py").read_bytes() for m in ("player", "hall", "library"))).hexdigest()


def _play(job):
    section, act, notes, wet, path = job
    a, b, fade = ACTS[act]
    last = act == len(ACTS) - 1
    n = int(round((b - a) * SR)) + (piece.TAIL if last else int(0.5 * SR))
    x = player.play([replace(q, t=q.t - a) for q in notes], n)
    if act:
        x[:, :192] *= np.linspace(0, 1, 192)  # 4 ms: a bow that was already moving in the silence must not click
    x = hall.put_in(section, x, wet)
    if not last:
        end = int(round((b - a) * SR))
        x = x[:, :end]
        k = int(fade * SR)
        x[:, end - k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    np.save(path, x.astype(np.float32))
    return path


def _act(t):
    return max(i for i, (a, _, _) in enumerate(ACTS) if t >= a - 0.06)


def _fold(track):
    out = track[:, :N].copy()
    over = track[:, N:]
    out[:, : over.shape[1]] += over
    return out


def sections(workers=None):
    CACHE.mkdir(parents=True, exist_ok=True)
    written, air = piece.write(N)
    parts = {}
    for q in written.notes:
        parts.setdefault((player.stem_of(q), _act(q.t)), []).append(q)
    code, jobs, files = _code(), [], {}
    for (section, act), notes in parts.items():
        name = hashlib.sha256(f"{code}{section}{ACTS[act]}{WET[section]}{[replace(q, seed=0) for q in notes]}".encode()).hexdigest()[:20]
        for i, q in enumerate(notes):
            q.seed = i + 1000 * act
        files[section, act] = CACHE / f"{name}.npy"
        if not files[section, act].exists():
            jobs.append((section, act, notes, WET[section], files[section, act]))
    jobs.sort(key=lambda j: -len(j[2]))
    if jobs:
        missing = [f"{key}: {error}" for key, _, error in library.measure_all() if error]  # every recording is measured before four processes ask for it at the same time
        if missing:
            raise FileNotFoundError("Recordings are missing, run kits/score/get.sh first.\n" + "\n".join(missing))
        with ProcessPoolExecutor(workers or os.cpu_count()) as pool:
            list(pool.map(_play, jobs))
    out = {s: np.zeros((2, N + piece.TAIL)) for s in WET}
    for (section, act), path in files.items():
        x = np.load(path)
        i = int(round(ACTS[act][0] * SR))
        out[section][:, i:i + x.shape[1]] += x[:, : out[section].shape[1] - i]
    out = {s: _fold(x) * 10 ** (LEVEL[s] / 20) for s, x in out.items()}
    out["synth"] = _fold(air.track) * 10 ** (LEVEL["synth"] / 20)
    return out


def tone(x, points=TONE):
    f = np.fft.rfftfreq(4096, 1 / SR)
    gain = np.interp(np.log2(np.maximum(f, 15)), np.log2([p[0] for p in points]), [p[1] for p in points])
    ir = np.fft.fftshift(np.fft.irfft(10 ** (gain / 20))) * np.hanning(4096)
    return np.stack([signal.oaconvolve(c, ir)[2048:2048 + len(c)] for c in x])


@njit(cache=True)
def _follow(level, up, down):
    """Level in dB, followed quickly when it rises and slowly when it falls."""
    out = np.empty_like(level)
    g = level[0]
    for i in range(len(level)):
        a = up if level[i] > g else down
        g += a * (level[i] - g)
        out[i] = g
    return out


def _power_db(x, seconds):
    k = int(seconds * SR)
    total = np.cumsum(np.concatenate([np.zeros(k // 2 + 1), (x ** 2).sum(0), np.zeros(k - k // 2)]))
    return 10 * np.log10((total[k:] - total[:-k])[: x.shape[1]] / k + 1e-9)


def ride(x, amount=0.28, top=-3.0, floor=-36.0):
    """The hand on the fader: lifts what is quiet, so that the cello in space is still heard on a phone. Moves over about a second and never during a silence."""
    level = np.clip(_power_db(x, 1.2), floor, top)
    gain = ndimage.gaussian_filter1d(level[::480], 45, mode="wrap")
    return x * 10 ** (amount * (top - np.interp(np.arange(x.shape[1]), np.arange(len(gain)) * 480, gain)) / 20)


def glue(x, threshold=-2.5, ratio=1.7, up=0.025, down=0.32):
    """Gentle compression of the whole orchestra, as a film mixer would do on the way to the final."""
    level = _follow(_power_db(x, 0.01), 1 - np.exp(-1 / (up * SR)), 1 - np.exp(-1 / (down * SR)))
    over = np.logaddexp(0, (level - threshold) / 3) * 3
    return x * 10 ** (-over * (1 - 1 / ratio) / 20)


def music(parts=None):
    parts = dict(parts or sections())
    parts["drums"] = 3.5 * np.tanh(parts["drums"] / 3.5)  # the sharpest tips of the drums, rounded as tape would do it
    x = sum(parts.values())
    more = 4 * SR
    x = tone(np.hstack((x[:, -more:], x, x[:, :more])))  # the ring again: whatever has a memory must come round to where it began
    x = signal.sosfilt(signal.butter(2, 26, "highpass", fs=SR, output="sos"), x, axis=1)
    x = glue(ride(x))[:, more:-more]
    for (_, a, fade), (b, _, _) in zip(ACTS, ACTS[1:]):  # the written silences stay empty
        i, j, k = int(a * SR), int(b * SR), int(min(fade, 0.01) * SR)
        x[:, i - k:i] *= np.linspace(1, 0, k)
        x[:, i:j] = 0
    x *= synth.db(LOUD - synth.loudness(x))
    return x * synth.limiter_gain(x, ceiling_db=-1.2)
