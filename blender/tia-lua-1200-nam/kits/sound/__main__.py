import sys
from pathlib import Path

from .api import mix, stems, synth

path = Path(sys.argv[1] if len(sys.argv) > 1 else "out/temp.wav")
path.parent.mkdir(parents=True, exist_ok=True)
x = mix(stems())
synth.write_wav24(path, x)
print(path, f"{x.shape[1] / synth.SR:.2f} s, {synth.loudness(x):.1f} LUFS")
