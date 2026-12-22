# Golden Meadow grass · Stage 1

Keep the 256-blade patches with five segments and both gust frequencies. They cut elapsed render time
by **32.8%** on this machine. The two-segment experiment shifts too many foreground highlights and
silhouettes, particularly around the gust at frame 67.

## Measurements

SF01, 420,000 blades requested, 720 × 1280, two Remotion workers, software WebGL (ANGLE / SwiftShader),
Chromium 156.0.8078.79 on Linux, AMD EPYC 9V74, CPU quota 400000/100000 (four cores). One sequential run per
variant on the same host. 32 lossless PNG frames per run, four consecutive samples starting at each of
0, 16, 32, 48, 64, 80, 96 and 116. Same camera, depth of field, seeds, lighting and exposure.
Wall time includes worker startup, field generation and PNG capture. Bundle, composition selection and
video encoding are excluded. These are per-frame costs for the whole scene. Other hosts, frame sequences
and encoders will give different numbers.

| Version | Total s | s/frame | Time saved | Full RGB MAE | Lower half RGB MAE | Lower half pixels over 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Original](grass/original.json) | 191.48 | 5.984 | — | — | — | — |
| [256 blades, five segments](grass/patch.json) | 128.72 | 4.022 | 32.8% | 0.366 | 0.145 | 0% |
| [256 blades, two segments, simpler gust](grass/fast.json) | 89.70 | 2.803 | 53.2% | 4.545 | 8.381 | 49.78% |

MAE is the mean absolute channel difference against the original in 8-bit RGB. The lower 640 rows
approximate the grass area. The last column counts a pixel once if any channel differs by more than 8.
The images include SF01's original postprocessing grain. The selected variant is visually close, with a
maximum channel difference of 4 in the lower half across the sample. Pixel identity is not claimed.
See the [five-segment measurements](grass/patch.csv) and [two-segment measurements](grass/fast.csv).

Rows, top to bottom: original, selected patch, faster experiment. Columns: frames 0, 32, 64 and 119.
The JPEGs are for inspection only. All measurements used the PNGs.

![Four positions through the shot](grass/fields.jpg)
![Foreground details at x=240, y=855, w=320, h=220](grass/detail.jpg)

## Implementation and reproduction

The renderer previously instanced a single blade and allocated a matrix and colour object per blade.
The new indexed mesh repeats a blade 256 times per instance. WebGL 2 vertex fetch reads three RGBA32F
texels per blade for position, rotation, shape and tint. Blade order, placement rejection, yaw, lean,
noise, colour and the lighting path stay intact. The last instance is zero-padded. At 420,000 blades the
texture is 1536 × 821. Larger fields must fit the device texture height at 512 blades per row.

The supplied prototype file was absent from the workspace. These are independent implementations of
the described approaches. The experiment retains the first noise octave and flutter, replaces the fine
gust with a sine, places the middle vertex at 54% and compensates for the straighter bend.

Use clean worktrees and the same browser for all runs. Run `npm ci` first. The benchmark writes under
`out/grass/<label>`. For the baseline use the benchmark script with the original Grass.tsx from
`76140d3`. For the fast experiment apply [the experimental diff](grass/experiment.patch) to the selected
implementation in a separate checkout. No experiment switch ships in the material.

```sh
export STUDIO_BROWSER_EXECUTABLE=/usr/bin/chromium STUDIO_GL=swangle
npx tsx scripts/grass-benchmark.ts patch
```

To reproduce the comparison, put the original, patch and fast PNG directories under the same
`out/grass/` and run this with Pillow and NumPy:

```python
from pathlib import Path
import numpy as np
from PIL import Image

root = Path("out/grass")
for variant in ["patch", "fast"]:
    for file in sorted((root / "original").glob("element-*.png")):
        a, b = (np.asarray(Image.open(root / d / file.name).convert("RGB"), dtype=np.int16)
                for d in ("original", variant))
        delta = np.abs(a - b)
        lower = delta[640:]
        print(file.name, delta.mean(), lower.mean(), (lower.max(axis=2) > 8).mean() * 100, lower.max())
```
