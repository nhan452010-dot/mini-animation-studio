import sys
from pathlib import Path

import numpy as np

from film import FILM

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "styles" / "realistic" / "blender"))
from realkit import synth  # noqa: E402

SR, N = synth.SR, int(round(FILM["seconds"] * synth.SR))
C = {n: 440 * 2 ** ((i - 9) / 12) for i, n in enumerate("C Db D Eb E F Gb G Ab A Bb B".split())}


def note(name: str, octave: int) -> float:
    return C[name] * 2.0 ** (octave - 4)


def put(track, x, t, gain=1.0, pan=0.0):
    """Adds a mono or stereo sound that starts at film second t."""
    x = synth.pan(x, pan) if np.ndim(x) == 1 else x
    i = int(round(t * SR))
    a, b = max(0, -i), min(x.shape[1], track.shape[1] - i)
    if b > a:
        track[:, i + a:i + b] += gain * x[:, a:b]
