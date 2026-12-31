"""Sound kit. Deterministic stereo for all 28 shots.

    stems() -> {"hits", "texture", "beat", "music"}   each (2, n) float at 48 kHz, n = the whole film
    mix(stems, voice=None) -> (2, n)                  finished mix at -14 LUFS, true peak below -1 dB; `voice` (2, n) ducks the rest

Every hit is read from the fireworks cues and beats in the shot files, so sound and picture cannot drift apart. Silence is written, not left over: see QUIET.
"""
import numpy as np

from film import shot

from ._common import C as C, N, SR, note, put, synth
from ._hits import boom as boom, hits as _hits
from ._music import music as _music
from ._texture import texture as _texture

DEAD = [(10.75, 11.0), (12.4, 12.5), (25.32, 25.75), (44.78, 45.0), (59.0, 59.5)]
SPACE = (102.3, shot("S26")["ignite"]["t"])
QUIET = DEAD + [(64.5, 67.0), (82.5, 86.7), SPACE]


def heart(strong=1.0):
    t = synth.tt(synth.ns(0.235))
    phase = 2 * np.pi * np.cumsum(note("D", 2) * (1 + 0.41 * np.exp(-t / 0.026))) / SR
    wave = np.sin(phase) + 0.22 * np.sin(2 * phase) + 0.16 * np.sin(3 * phase)
    return strong * wave * synth.perc(len(t), 0.009, 0.355)


def _beat(track):
    for a, b, level in ((0, 11, 0.32), (49, 53, 0.29), (114, 116, 0.32)):
        for t in range(a, b):
            put(track, heart(), t, level)
            put(track, heart(0.58), t + 0.24, level)
    for sid in ("S15", "S23"):
        for t in shot(sid)["beats"]:
            put(track, heart(), t, 0.39)
            put(track, heart(0.62), t + 0.24, 0.39)
    for t in (63.5, 64.0):
        put(track, heart(), t, 0.25)


def _gate(windows, close=0.005):
    """Close just before a rest. Leave the next attack intact, including its first 2 ms."""
    gate = np.ones(N)
    fade = np.cos(np.linspace(0, np.pi / 2, synth.ns(close)))**2
    for a, b in windows:
        start = round(a * SR)
        gate[start - len(fade):start] *= fade
        gate[start:round(b * SR)] = 0
    return gate


def stems() -> dict[str, np.ndarray]:
    out = {}
    for name, make in (("hits", _hits), ("texture", _texture), ("beat", _beat), ("music", _music)):
        track = np.zeros((2, N))
        make(track)
        rests = DEAD + [SPACE] if name == "texture" else QUIET
        track *= _gate(rests)
        out[name] = track
    return out


def mix(stem: dict[str, np.ndarray], voice: np.ndarray | None = None) -> np.ndarray:
    x = 0.95 * stem["hits"] + 0.8 * stem["texture"] + 0.9 * stem["beat"] + 0.62 * stem["music"]
    if voice is not None:
        level = np.sqrt(synth.lp(np.maximum(voice ** 2, 0).sum(0), 4, 1).clip(0))
        x = x / (1 + 1.6 * np.clip(level / 0.05, 0, 1)) + voice
    for _ in range(3):                                                        # the limiter lowers the loudness, so correct it a few times
        x = x * synth.db(-14.0 - synth.loudness(x))
        x = x * synth.limiter_gain(x)
    return x
