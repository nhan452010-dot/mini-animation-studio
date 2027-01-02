"""python -m kits.sound [out/temp.wav] [--score out/nhac.wav]"""
import argparse
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from .api import mix, stems, synth

ask = argparse.ArgumentParser()
ask.add_argument("path", nargs="?", type=Path, default=Path("out/temp.wav"))
ask.add_argument("--score", type=Path, help="film music from `python -m kits.score`; without it the synthesised sketch is used")
ask = ask.parse_args()
score = None
if ask.score:
    _, score = wavfile.read(ask.score)
    score = score.T / (1.0 if score.dtype.kind == "f" else float(np.iinfo(score.dtype).max))
folder = ask.path.parent / (ask.path.stem + "-stems")
folder.mkdir(parents=True, exist_ok=True)
tracks = stems(score)
for name, track in tracks.items():
    synth.write_wav24(folder / f"{name}.wav", track)
x = mix(tracks)
synth.write_wav24(ask.path, x)
print(ask.path, f"{x.shape[1] / synth.SR:.3f} s, {synth.loudness(x):.2f} LUFS, stems in {folder}")
