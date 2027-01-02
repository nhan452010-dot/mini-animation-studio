"""python -m kits.score [out/nhac.wav]   plays the whole score; about a minute the first time, seconds after a small change."""
import sys
from pathlib import Path

from .api import music, sections, synth

if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "out/nhac.wav")
    folder = path.parent / (path.stem + "-stems")
    folder.mkdir(parents=True, exist_ok=True)
    parts = sections()
    for name, track in parts.items():
        synth.write_wav24(folder / f"{name}.wav", track / 8)  # 18 dB of headroom: these are for a mixer, not for listening
    x = music(parts)
    synth.write_wav24(path, x)
    print(path, f"{x.shape[1] / synth.SR:.3f} s, {synth.loudness(x):.2f} LUFS, parts in {folder}")
