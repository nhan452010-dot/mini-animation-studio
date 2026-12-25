# REALISTIC: how to make a clip

A clip with people or at the market: begin with [CLIPS.md](CLIPS.md), the short way, and [CHECKLIST.md](CHECKLIST.md).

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
    s.ground("meadow", paths=[[(-1, -5), (2, 21)]])
    s.house("cottage", at=(2, 26), yaw=-15, chimney=True)
    s.tree("oak", at=(-6, 28))
    s.prop("logs", at=(-2.5, 14))
    s.effect("campfire", at=(-2.5, 14))
    return s.camera(at=(0, 0, 1.7), to=(0, 26, 4.5), vfov=50)
```

`+y` is away from the camera, `z` is up, `at=(x, y)` stands on the ground by itself. A moving camera is a function of the
second: `s.camera(move=lambda t: (position, target, vfov))`. Water: `s.ground(height=...)` below zero, then `s.water("pond")`.
People: `s.person("nam")`, see [PEOPLE.md](PEOPLE.md). Boats, goods and the whole Cai Rang market: [FLOATING_MARKET.md](FLOATING_MARKET.md). Any other mesh goes in with `s.add(...)`. The full example is `blender/scenes/lakeside.py`.

To choose from the library, make the picture sheets (or run `npm run library:search -- "tree" --style realistic`):

```sh
cd styles/realistic/blender
realistic catalog.py buildings trees props waters skies effects --out ../../../out/realistic/sheets
realistic catalog.py river-houses boats goods headwear people portraits faces hands --out ../../../out/realistic/sheets
```

## 3. Render

```sh
realistic render.py scenes/lakeside.py --preset look --still 1.5 --out ../../../out/realistic/look.png
realistic check.py scenes/sale.py --at 0.2,1.5,2.8 --out ../../../out/realistic/check
realistic render.py scenes/lakeside.py --clip ../../../public/footage/lakeside.mp4
```

Work with stills, then a small draft clip, then full size. Finished frames are kept, so a stopped render continues.
`--part 1/3` lets several machines share a clip, `--jobs 2` two processes of one machine. `public/footage/` is not in git: this repository is public.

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

Measured on 4 CPU cores without a GPU (Blender 5.3.1, 2026-12-23):

| What | Time |
|---|---|
| Still at 540x960, 16 samples | 15 to 20 s |
| Sample clip `lakeside`, fixed camera, water in a third of the picture, 1080x1920, 12 samples | about 90 s for the first frame, then about 20 s each |
| The same at 360x640, 6 samples (motion draft) | 2.3 s a frame |
| A simulation, once per machine | campfire 31 s, dust 35 s, window fire 84 s, smoke column 91 s, wildfire 157 s, roof fire 215 s |
| Text and sound in Remotion, 150 frames at 720x1280 | 12 s |

Without water a fixed camera costs only the fire, smoke and wind per frame. With a moving camera every frame costs as much
as the first one.

## Adding to the library

- A building, tree or prop: a function that returns a `Geo`, plus one line in the catalogue of its file.
- Something of the Mekong delta: one `Piece` in `delta/pieces.py`, a kind of goods in `goods.KINDS`, a boat in `craft.BOATS`.
- A person: one entry in `people/cast.py` ([PEOPLE.md](PEOPLE.md)).
- A sky, water, ground or fire: one entry in `SKIES`, `WATERS`, `GROUNDS` or `EFFECTS`.
- Then `realistic catalog.py <sheet> --only <name>` to look at it, and `realistic manifest.py` to list it in `style.json`.
- `realistic test_people.py` and `realistic test_delta.py` check people and market without rendering.

## Known limits

- No animals yet. The dragon stays in `blender/dragon-raid`. Limits of the people: [PEOPLE.md](PEOPLE.md).
- Leaves and grass move by shifting pixels: right for wind, not for a storm.
- A moving camera needs every frame path traced, so it costs many times more than a fixed one.
- Reflections of fire in water are exact, but water does not blur things below its surface.
- Vietnamese buildings are those of the river front at Cai Rang. Village houses on land are European.
- The same seed gives the same picture on one machine; other processors may differ in the last digits.
