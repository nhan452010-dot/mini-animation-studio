# REALISTIC: how to make a clip

The pictures come from Blender (Python, no Blender window), the text, sound and checks from the studio.

```
blender/scenes/<name>.py  ->  render.py  ->  public/footage/<name>.mp4  ->  Remotion composition + audio mix  ->  npm run qa
```

## 1. Set up once (Linux, Python 3.13, g++, ffmpeg)

```sh
python3.13 -m venv ~/realistic-venv
~/realistic-venv/bin/pip install -r styles/realistic/blender/requirements.txt
export REALISTIC_WORK=~/realistic-work      # caches: skies, simulations, finished frames. Several GB; safe to delete
alias realistic="$HOME/realistic-venv/bin/python"
```

The C++ parts compile themselves on first use. A simulation is computed the first time a scene needs it (table below).

## 2. Describe the scene

```python
from realkit import Scene

def scene():
    s = Scene(sky="golden", seconds=5, wind=(1.6, .5))
    s.ground("meadow", paths=[[(-1, -5), (0, 12)]])
    s.house("cottage", at=(2, 14), yaw=-15, chimney=True)
    s.tree("oak", at=(-6, 16))
    s.effect("campfire", at=(-1.5, 7))
    return s.camera(at=(0, 0, 1.7), to=(0, 14, 2.6), vfov=42)
```

`+y` is away from the camera, `z` is up, `at=(x, y)` stands on the ground by itself. A moving camera is a function of the
second: `s.camera(move=lambda t: (position, target, vfov))`. Water: `s.ground(height=...)` below zero, then `s.water("pond")`.
Any other mesh goes in with `s.add(...)`. The full example is `blender/scenes/lakeside.py`.

To choose from the library, make the picture sheets (or run `npm run library:search -- "tree" --style realistic`):

```sh
cd styles/realistic/blender
realistic catalog.py buildings trees props waters skies effects --out ../../../out/realistic/sheets
```

## 3. Render

```sh
realistic render.py scenes/lakeside.py --still 1.5 --scale .375 --spp 16 --out ../../../out/realistic/look.png
realistic render.py scenes/lakeside.py --clip ../../../public/footage/lakeside.mp4
```

Work with stills, then a small draft clip, then full size. Finished frames are kept, so a stopped render continues.
`--part 1/3` lets several machines share a clip. `public/footage/` is not in git: this repository is public.

## 4. Text, sound, checks

```sh
realistic sounds.py fire water crickets --seconds 12 --out ../../../out/realistic/sound
cd ../../..
npm run audio -- mix styles/realistic/blender/scenes/lakeside.audio.json --root out/realistic/sound --seconds 5 --out out/realistic/lakeside.wav
npm run render -- Style-Realistic-Lakeside --quality production --props '{"footage":"footage/lakeside.mp4"}' \
  --audio out/realistic/lakeside.wav --out out/realistic/lakeside.mp4
npm run qa -- out/realistic/lakeside.mp4 --expect 1440x2560@30 --frames 150 --require-audio --lufs=-18
```

In a video project, use `<Footage>`, `<FilmTitle>` and `<FilmSubtitles>` inside a scene component and pass `realisticFonts`
to `defineVideoProject`. Keep the footage outside git and note where it is stored.

## What it costs

@@COST@@

## Adding to the library

- A building, tree or prop: a function that returns a `Geo`, plus one line in the catalogue of its file.
- A sky, water, ground or fire: one entry in `SKIES`, `WATERS`, `GROUNDS` or `EFFECTS`.
- Then `realistic catalog.py <sheet> --only <name>` to look at it, and `realistic manifest.py` to list it in `style.json`.

## Known limits

- No people or animals yet. The villagers and the dragon stay in `blender/dragon-raid`.
- Leaves and grass move by shifting pixels: right for wind, not for a storm.
- A moving camera needs every frame path traced, so it costs many times more than a fixed one.
- Reflections of fire in water are exact, but water does not blur things below its surface.
- Buildings are European village houses. Vietnamese houses, boats and stalls exist only in the Cai Rang market setting.
- The same seed gives the same picture on one machine; other processors may differ in the last digits.
