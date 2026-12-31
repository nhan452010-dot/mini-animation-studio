import sys
from pathlib import Path

import numpy as np

from .api import mix, stems, synth

path = Path(sys.argv[1] if len(sys.argv) > 1 else "out/temp.wav")
folder = path.parent / (path.stem + "-stems")
folder.mkdir(parents=True, exist_ok=True)
tracks = stems()
for name, track in tracks.items():
    synth.write_wav24(folder / f"{name}.wav", track)
# The empty lane is ready for the owner's recording. No cue tones.
synth.write_wav24(folder / "voice.wav", np.zeros_like(tracks["beat"]))
x = mix(tracks)
synth.write_wav24(path, x)
print(path, f"{x.shape[1] / synth.SR:.3f} s, {synth.loudness(x):.2f} LUFS, stems in {folder}")
