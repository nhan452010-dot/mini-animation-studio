"""Sound kit. Deterministic stereo for all 28 shots.

    stems() -> {"hits", "texture", "beat", "music"}   each (2, n) float at 48 kHz, n = the whole film
    mix(stems, voice=None) -> (2, n)                  finished mix at -14 LUFS, true peak below -1 dB; `voice` (2, n) ducks the rest

Every hit is read from the fireworks cues and beats in the shot files, so sound and picture cannot drift apart. Silence is written, not left over: see QUIET.
"""
import numpy as np

from film import FILM, shot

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


def _speech():
    """Reserve the line even without a recording. Overlapping ramps never double the cut."""
    key = np.zeros(N)
    for line in FILM.get("lines", []):
        a, b = round(SR * line["t0"]), round(SR * line["t1"])
        i, j = max(0, a - synth.ns(0.09)), min(N, b + synth.ns(0.25))
        key[i:a] = np.maximum(key[i:a], np.linspace(0, 1, a - i))
        key[a:b] = 1
        key[b:j] = np.maximum(key[b:j], np.linspace(1, 0, j - b))
    return key


def _balance(stem, voice):
    key = _speech()
    bed = stem["music"] * synth.db(-1.5 - 5.5 * key) + stem["texture"] * synth.db(-1 - 3 * key)
    front = stem["hits"] + 0.87 * stem["beat"]
    if voice is not None:
        if voice.shape != (2, N) or not np.isfinite(voice).all():
            raise ValueError(f"Expected a finite stereo voice (2, {N}) at {SR} Hz")
        voice = np.asarray(voice, dtype=float) * _gate(DEAD)
        if np.max(np.abs(voice)) > 0.001:
            voice *= synth.db(-17 - synth.loudness(voice))
            # A real take can spill outside its line. Measure speech and accompaniment
            # together in 300 ms windows and make extra room for soft words.
            v = synth.short_loudness(voice, 0.3, 0.05)
            b = synth.short_loudness(bed, 0.3, 0.05)
            attenuation = np.where(v > -40, np.clip(b - v + 10.5, 0, 24), 0)
            centres = np.arange(len(v)) * synth.ns(0.05) + synth.ns(0.15)
            bed *= np.interp(np.arange(N), centres, synth.db(-attenuation))
            front *= np.interp(np.arange(N), centres, synth.db(-4 * np.clip((v + 40) / 13, 0, 1)))
            return front + bed + voice
    return front + bed


def mix(stem: dict[str, np.ndarray], voice: np.ndarray | None = None) -> np.ndarray:
    """Master a copy, so the same stems can also be used with the private narration."""
    x = _balance(stem, voice)
    for iteration in range(6):
        correction = -14 - synth.loudness(x)
        if abs(correction) < 0.06 and iteration:
            break
        x *= synth.db(correction)
        x *= synth.limiter_gain(x, ceiling_db=-1.35)
    return x
