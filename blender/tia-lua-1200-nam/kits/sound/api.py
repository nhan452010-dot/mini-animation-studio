"""Sound kit. Deterministic stereo for all 28 shots.

    stems(score=None) -> {"hits", "texture", "beat", "music"}   each (2, n) float at 48 kHz, n = the whole film
    mix(stems) -> (2, n)                                        finished mix at -14 LUFS, true peak below -1 dB

`score` is the film music of kits/score, played by recorded instruments. Without it a synthesised sketch stands in, so that everybody can make a draft with sound.

Every hit is read from the fireworks cues and beats in the shot files, so sound and picture cannot drift apart. Silence is written, not left over: see QUIET.
"""
import numpy as np
from scipy import ndimage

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


def stems(score: np.ndarray | None = None) -> dict[str, np.ndarray]:
    out = {}
    for name, make in (("hits", _hits), ("texture", _texture), ("beat", _beat), ("music", _music)):
        if name == "music" and score is not None:
            if score.shape != (2, N) or not np.isfinite(score).all():
                raise ValueError(f"Expected a finite stereo score (2, {N}) at {SR} Hz")
            loud = synth.loudness(score) if synth.short_loudness(score, 0.4, 0.1).max() > -65 else -15.0  # a silent score stays silent: fireworks and ambience alone
            out[name] = score * synth.db(-15.0 - loud)  # its silences are its own: it plays in space and gives the breath before the great shell
            continue
        track = np.zeros((2, N))
        make(track)
        rests = DEAD + [SPACE] if name == "texture" else QUIET
        track *= _gate(rests)
        out[name] = track
    return out


def _balance(stem):
    """The music leads, because nobody speaks. Bangs stand in front of it, and under the largest of them it gives way for a moment, so that fire is heard as fire."""
    hits = stem["hits"] * synth.db(1.5)
    level = np.repeat(synth.short_loudness(hits, 0.05, 0.05), synth.ns(0.05))
    push = ndimage.maximum_filter1d(np.clip(np.pad(level, (0, max(0, N - len(level))), constant_values=-99)[:N] + 20, 0, 10), synth.ns(0.08))
    room = ndimage.gaussian_filter1d(push[::48], 35)
    music = stem["music"] * synth.db(-0.3 * np.interp(np.arange(N), np.arange(len(room)) * 48, room))
    # Wind, water and small crackle step back behind the orchestra and come forward again when it is silent.
    heard = np.repeat(synth.short_loudness(stem["music"], 0.1, 0.1), synth.ns(0.1))
    heard = np.clip((np.pad(heard, (0, max(0, N - len(heard))), constant_values=-99)[:N] + 40) / 12, 0, 1)
    heard = ndimage.gaussian_filter1d(ndimage.maximum_filter1d(heard[::480], 41, mode="wrap"), 30, mode="wrap")
    texture = stem["texture"] * synth.db(-1 - 5 * np.interp(np.arange(N), np.arange(len(heard)) * 480, heard))
    return hits + 0.87 * stem["beat"] + texture + music


def mix(stem: dict[str, np.ndarray]) -> np.ndarray:
    x = _balance(stem) * _gate(DEAD)
    for iteration in range(6):
        correction = -14 - synth.loudness(x)
        if abs(correction) < 0.06 and iteration:
            break
        x *= synth.db(correction)
        x *= synth.limiter_gain(x, ceiling_db=-1.35)
    return x
