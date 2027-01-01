# From storyboard to real shot

Read this once, before your first shot. Times were measured on 4 cores with 16 GB and no graphics card on 30 December 2026.

## Four ways to make a picture

| Way | When | What it costs at 1920×1080 | Shots |
|---|---|---|---|
| **Plates** | the camera stands, turns or zooms (a small push is a zoom); people hold still | the place once 2 to 10 minutes (B1 measured 578 s for five lamps at 128 samples), then 4 to 5 s a picture | S03 S07 S08 S10 S11 S12 S15 S18 S21 S27 |
| **Flight** | the camera flies fast through the place and only the fire lights it | one white picture of the land with one lamp for every picture, then the fire on top: at 960×540 about 11 s a picture (three at a time on 4 cores), and only half a second when just the fire or the look changes: settle the camera first, then play with the fire | S17 |
| **Traced** | the camera travels through the place, or things near the lens move | every picture 40 to 50 s (24 samples) | S01 S05 S06 S13 S14 S16 S20, jetty and people of S22 until 86 |
| **Painted** | light, sky, space, paper, screens: a formula per pixel (numpy, numba) | 1 to 25 s a picture | S04 S19 S22 (from 86) S23 S24 S25 S26 S28, the flame of S11 |

Most shots are mixed: a plate for the land, a traced layer for what moves, fire and smoke from the kit on top. Choose the cheapest way that looks right, not the most honest one.
**Plates are the trick of this film.** Light adds up: the place is rendered once under white light from each place where fire will be, without noise, and every picture is a weighted sum of these, coloured by the
real fire of that moment. A thousand burning stars light a crowd correctly for the price of a multiplication.

## The skeleton

**Plates:**

```python
import numpy as np
from film import camera_at, shot
from kits import world
from kits.pyro import api as pyro

S = shot("S08")
SAMPLES = {"look": 24, "draft": 48, "final": 128}

def build(scene):                       # fills an empty Blender scene; runs once in each process; metres, z up, y away from the camera
    from realkit import bl, geo, ground
    ...
    world.river([(-90, 4), (90, 4), (90, 70), (-90, 70)])        # water is always at height 0

def plates(size, quality):
    places = world.lamps(S["pyro"], S["t0"], S["t1"], 5)         # five places that stand for all the fire of the shot
    return world.plates("s08", build, camera_at(S, S["t0"]), size, places, heart=(0, 60, 10), spp=SAMPLES[quality])

def prepare(size, quality):             # called once before many pictures are made in parallel
    plates(size, quality)

_kept = {}

def frame(t, size, quality):
    if size not in _kept:
        _kept[size] = plates(size, quality)
    lights, cam = pyro.lights(S["pyro"], t), camera_at(S, t)
    view = world.relit(_kept[size], lights, cam, S["look"])      # cam: same place as the plates, may be turned, rolled, zoomed
    return world.finish(S, t, cam, view, pyro.segments(S["pyro"], t), lights, pyro.puffs(S["pyro"], t))
```

**Traced**: `view = world.traced("s20", build, cam, size, lights, S["look"], t, spp=24)` instead of `relit`. `build` may return a function `update(t)` that moves things before each picture.
Render with `--jobs 1`: Blender uses all cores by itself, and two of them fill the memory.

**Flight** (the full example is `shots/s17/shot.py`): `world.plates` with the camera of this very second and one lamp that stands for the whole shell, then `relit`. Four things make speed look like speed:
`"flight": true` in `shot.json` (one curve through all camera keys, no jerk), `world.finish(..., move=(camera before, camera after))` (fire and land smear along the way the camera moves while the shutter is open; give both cameras `jolt=t`, else a shake that starts in between smears the picture),
`dust` cues (single sparks at arm's length: they show how fast we are; `size` .012, else they become bars) and something of known size that races by below. Slow down once, in the most beautiful place, or nobody sees it.
A shell that the camera comes near to gets `grains` (head of `kits/pyro/api.py`): its trails are then thousands of single sparks. Give `pyro.segments` the same shutter as the camera has, and keep the field `one` when you make new
`Segments` from old ones (it says "a single spark": the flight draws it as one needle). About 10 s a picture at full size inside a shell of 1,000 stars, on top of the land.
A flight of a traced shot works the same way: `world.traced` for the picture of this second, then `world.finish(..., move=...)`. The storyboard draws shots with `"flight": true` with the same open shutter: `./tia clip s20 --preset look` shows how a flight should feel.

**Painted**: make `hdr` (h, w, 3) and `z` (h, w) yourself and return `film.Frame(hdr, z)`. With sky and water around it: `view = world.lake(cam, size)`, then `world.finish(...)`.

**Layers**: `view = world.over(front, back)` puts one View in front of another (a traced shell over a plate of the valley).

## The kits at a glance

| Call | Gives |
|---|---|
| `film.camera_at(S, t)` `spark_at(S, t)` `lens_at(S, t)` | camera, the one spark, focus and aperture of this second |
| `film.sample(times, values, t)` | a smooth curve through keys: use it for everything that moves |
| `pyro.segments(cues, t)` `lights(cues, t)` `puffs(cues, t)` | the fire as streaks, as lamps, and its smoke. Same numbers, so picture and light always agree |
| `kits.world.valley` | the valley of S16 to S18: `build` for plates and traced layers, `lanterns(t, power)` for the lights on the river |
| `world.lamps` `plates` `relit` `traced` `lake` `over` `finish` | see above |
| `world.burn(p, spread, t)` | burning paper: hole, char, glowing rim |
| `kits.world.people`: `figures([...])` `crowd(name, meshes, places, yaw)` | people from behind and against the light, standing, sitting, running, with hats and robes of their time |
| `kits.ember.draw(hdr, z, cam, at, r, t, ...)` | the ember, close |
| `look.sparks` `look.defocus` | `finish` calls them for you. `develop` is called by `run.py`: never call it in a shot |
| `realkit` (`styles/realistic/blender`) | `ground`, `trees`, `houses`, `water`, `effects` (fire and smoke that were simulated), `people`: read `styles/realistic/docs/HOW_TO.md`, then the head of the module |

`S["look"]`: `exposure` · `lightGain` (light of the fire on the world) · `ambient` (sky light) · `key` (moon: direction, colour) · `horizon` `zenith` `stars` · `haze` (r, g, b, metres until a third is left) ·
`haloGain` (glow of bursts in the haze) · `bloom` · `sparkLight` · `crisp` (1: no softening at full size, for fires of thousands of thin sparks) · `whiteAt` [12] (light at which a spark starts to bleach to white; 3 gives white-hot stars). Your own `shot.json` is yours: change these when the real picture needs it, and keep camera, spark and events.
`"black": [[44.78, 45.0]]` and `"white": [...]` in a `shot.json` are written darkness and flashes: `run.py` makes them, whatever `frame` returns.

## Small answers to questions that came up

- **Which keys does a fire cue have?** The table at the head of `kits/pyro/api.py`. `"colour"` takes a name of `SALTS` (`red` strontium, `green` barium, `blue` copper …).
- **How bright does the fire make the place?** As in nature: `rgb / distance²`, times `look.lightGain`. `heart` is the point where this is exact (the thing the eye looks at). `world.lamps` finds good places for the lamps;
  a list of your own works too: `[Light(pos, (1, 1, 1), size)]`, `size` is the radius of the lamp in metres and makes the shadows soft.
- **Brass, lacquer, glass, wet stone?** `plates(..., shine=True)` or `traced(..., shine=True)`: then polished things mirror the lamps. Leave it off where there is water: `finish` already draws the fire in the water.
- **Things that shine by themselves** (windows, lanterns, a lamp of your own): give them an emitting material and `ob.lightgroup = "own"`. `relit(..., own=0.5)` dims them, `own=np.array([1, .1, .1])` colours them.
- **The camera creeps a few centimetres and I want plates:** put it at one place and zoom instead (`vfov`). `./tia check` says whether the spark still fits at the cuts.
- **Objects from the realistic library:** the makers in `realkit.geo` (`tube`, `box`, `icosphere`, `sweep` …) return `(V, tris, quads)`:

  ```python
  from realkit import bl
  from realkit.geo import Geo, tube
  brass = bl.material("brass", lambda n: n.out(n.principled(Base_Color=(.70, .45, .15, 1), Metallic=1.0, Roughness=.28)))
  g = Geo()
  g.add(*tube(points, radii, n=32))                        # points (m, 3) along the axis, radii (m,)
  bl.obj("burner", bl.mesh("burner", g, [brass]))
  ```

## What to look at, in this order

1. **Size.** Put a figure of 1.7 m next to everything. Fire behind a church must be larger than the church.
2. **Light.** Only then materials. Grey blocks under the right light already look like a film.
3. **Edges.** Nothing in the world has a sharp edge: bevel, bend, break, dirt. The eye finds the one perfect line.
4. **Unevenness.** Stars, trees, people, bricks: vary size, turn, colour, place. Never a grid, never a repeat that can be seen.
5. **Movement.** `./tia clip sNN --preset look`, then single pictures one after the other. Look for popping, swimming noise, things that glide.
6. **Full size.** Three stills at `--preset final`, opened at 1920×1080, not scaled down. Hands, robes, edges against the sky, the waterline, thin cables.

## Costs

- `look` 480×270 at 15 pictures a second for thinking, `draft` 960×540 at 30 for movement and for the owner, `final` 1920×1080 at 30.
- The whole film has 3,480 pictures. With the costs above that is about 23 hours on one machine, 8 hours on three. The target: no shot over 60 s a picture.
- Seconds per picture are printed while it renders. Write them into your report.
- Pictures are stored in a folder named after the code that made them. If you edit a kit or your shot, they are made again: do not edit while a long render runs.

## What went wrong before, so that you need not find out

- **Beads on a string**: tails made of dots. Streaks must overlap; `segments` gives lines, not points.
- **White mush**: too much exposure or bloom. Lower `lightGain` and `exposure` first, then look at colours.
- **Fire in front of leaves and hair**: coverage, not depth, decides. `finish` does it from `view.sky`; layers of your own must pass it on.
- **Noise that swims** in traced shots: more samples for dark areas, fewer lamps, bigger lamp size; not a stronger denoiser.
- **Dead water**: a mirror without waves looks like glass, too many waves lose the picture. `water.calm` 0.3 to 0.7; look at it moving.
- **Two processes read a file that one of them is still writing**: write to `name.part` and rename.
- **A shot looks fine alone and wrong in the film**: always render the last half second of the shot before and the first of the shot after with yours.
- **A small thing in the middle and two empty sides**: the picture is wide. Fill the sides with depth (near dark shapes, middle, far lights) and let the fire run across it, see "The bar" in `docs/LOOK.md`.
- **A machine stops**: commit and push after every step; finished pictures are found again.
- One full-size still before each long render, always.

## Final render

Only when the owner has approved the draft film: card `F0`. Finished clips go to the owner's private repository; never into this one.
