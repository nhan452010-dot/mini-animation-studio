# Dragon raid: a photoreal clip made with Blender

A 46.5 s vertical film (1440 × 2560, 30 fps, 1395 pictures): a peaceful hill village among ripe barley is burnt by a huge red-brown western dragon with violet fire burning in holes in its body. Every camera stands at ground level. No text, no logos. Everything in it is modelled, simulated, composited and synthesised by the code in this folder, apart from the two free data sets listed under [Sources](#sources).

This folder does not use Remotion and is not a video project in the sense of `docs/PRODUCTION_WORKFLOW.md`, so it lives outside `projects/`. Renders and data packages are not in the repository.

The owner's brief, word for word:

> làm cho mình clip ngôi làng trên vùng đồi, với cánh đồng lúa mạch vàng chín gió thoảng nhẹ, người dân trong làng đang đi lại và làm việc nông chào nhau. Bỗng có một con rồng (kiểu rồng phương tây) màu nâu đỏ với những ngọn lửa, lỗ hổng lửa trên người màu tím kèm khói hừng hực (tạo hình ác độc) gai góc, sừng dài bay xuống và đốt cánh đồng và làng mạc, người dân chạy hoảng loạn. Góc máy quay đặt ở mặt đất, có một số cảnh góc nhìn người dân nhìn lên để thấy được sự khủng khiếp và khổng lồ của con rồng. Các hiệu ứng gió, lửa, gió quật các chi tiết xung quanh, lửa thiêu, khói bay theo gió, lá cỏ lúa đất đá làm chi tiết và phản ánh đúng quy luật vật lý nhé.

## Storyboard

| Shot | Seconds | What happens |
|---|---|---|
| S01 | 0–5 | The field in the morning wind, the village behind it |
| S02 | 5–9.5 | Harvest; the villagers wave to each other |
| S03 | 9.5–14 | The village lane, people on their way |
| S04 | 14–17 | The wind turns, a winged shadow crosses the field |
| S05 | 17–21.5 | The dragon breaks out of the storm clouds |
| S06 | 21.5–24.5 | It passes right over the camera; the downwash flattens the barley |
| S07 | 24.5–30 | The strafing run: the field burns |
| S08 | 30–35.5 | The lane is on fire, everybody runs |
| S09 | 35.5–39.5 | The claws hit the ground, the camera tilts up to the head |
| S10 | 39.5–46.5 | The head comes down to the lens, the fire swallows it; the dragon stares out of the dark; black from 45.8 s |

## How a picture is made

The machines have 4 CPU cores and no GPU; path tracing one full scene would take about 500 s per picture. So the film is layered:

1. **Plates** (`shots/plates.py`): the static world, rendered once per shot with Cycles, one image per light group (sun, sky, fire, violet) and a depth map. The light is mixed later.
2. **Villagers** (`people/`) and **dragon** (`shots/render_dragon.py`): rendered with Cycles for every picture, also with light groups and depth.
3. **Barley** (`assets/render_barley.py`, `comp/core.cpp`): strips of real rendered stalks, bent by the wind row by row and sorted by depth with the people in between.
4. **Fire, smoke, dust** (`sim/`): own fluid solver and ray marcher in C++. **Loose matter** (`comp/particles.py`): embers, straw, leaves, clods, each integrated from its forces.
5. **Compositing** (`comp/scenes.py`, `comp/comp.py`): everything is merged by depth in linear HDR, then motion blur, bloom, grade and grain.
6. **Sound** (`audio/`): synthesised from noise and oscillators, placed from the same time line as the picture.

Details worth knowing:

- **Violet fire** (`comp/scenes.py: dragon_fire`): in flight it is weak and the air lays it along the skin towards the tail (`stream`, elements `vstream`, `vtail`); when the dragon lands and roars it is under pressure (state `press`, bursts `BURSTS` in `shots/dragon.py`) and shoots straight out (`jet`, element `vjet`).
- **Wing beat** (`assets/dragon.py: beat, flap, wing`): a wave that travels from the shoulder to the tip and from the leading to the trailing edge.
- **Following camera** (S06, S10; `FOLLOW` in `comp/comp.py`): the dragon layer is rendered with its movement relative to the lens, so the head stays sharp while the camera moves with it and the background smears.
- **Ending** (`comp/scenes.py: finale, stare, cinders`): layered from back to front: white violet heart, puffs of orange and violet fire that rush past the lens, fire that spreads over the lens (element `glass`), soft tongues close to it, sparks; then the dragon in the dark, lit only by its own fire, which bursts out once more.

## Conventions

- World: metres, z up, +y up the slope towards the village; cameras look mostly along +y. Ground height `assets/world.py: height(x, y)`; lane centre line `LANE`, `lane_x(y)`, `lane_dist(x, y)`; houses, trees and props are placed in the same file. Barley (about 0.95 m tall) covers y < 124 outside the lane (2.4 m either side of the centre line) and outside `PATCH`.
- `shots/timeline.py` is the single source of truth: shot times, `camera(shot, t)`, `cam_matrix`, `fpx`, `LIGHT`, `WIND`, `dragon_path`, `CUES`, `IGNITE`. The particle caches depend on it; after a change they are computed again.
- Pixel (x, y) with y down: ray = r·(x−cx)/f + u·(cy−y)/f + fwd; f = `fpx(vfov)` at H = 2560, cx = 720, cy = 1280. Depth `z` is the distance along the camera's forward axis. The C++ structs `Cam` and `Haze` are in `comp/common.hpp`.
- Linear Rec.709 radiance. The clear morning sun gives (16.15, 12.0, 7.5) on a surface facing it, the sky about .1–.3 at the zenith and .7–1.2 near the horizon; about 2.5 is display white in the morning shots and about 1.5 in the dark ones. Flames: core about 30–50 in the red channel, edges 3–10.
- Images with alpha are premultiplied. Frame numbers are local to the shot and start at 0. Same frame number, same picture: seeded noise only.

## Render it

Work data goes to `DRAGON_WORK` (default `/home/user/work/dragon`), never into the repository. Python 3.13, g++ 13, FFmpeg; `pip install -r requirements.txt` plus the `bpy` 5.3.1 wheel from Blender's package index. The C++ parts compile themselves on first use.

| Step | Command |
|---|---|
| World plates, skies, windmill sails | `python shots/plates.py P1 P2 P3 P4 P7 P8 P9 P10 sky sails_P1 …` |
| Barley strips | `python assets/render_barley.py day\|fire\|burnt FIRST LAST` |
| Simulations | `python sim/elements.py wildfire_a …` (names in the file) |
| Villagers' cloth | `python people/render.py S01 --bake`, one call per shot with people |
| Dragon model | built by `shots/render_dragon.py` on first use (half a minute) and kept as `$DRAGON_WORK/dragon.pkl` |
| Sound | `python audio/mix.py --out mix.wav` |
| Test pictures | `python comp/scenes.py S09 --frames 0:120:30 --scale .5` |
| Full-size pieces | `bash render/final.sh S02:0:135 S10:0:88 …` |
| Look for flashes and missing pictures | `python render/check.py S06 --out strip.jpg` |
| Join with the sound | `python render/assemble_final.py OUT.mp4` |

`render/setup.sh` and `render/full.sh` put the finished data packages from the project's shared folder on a new machine; `render/queue.sh NAME` then shares the pieces of the film between any number of machines through claim files. Pieces are 11 to 45 pictures long, finished ones are skipped, so a machine can stop and start again at any time.

Measured at full size on 4 cores, per picture: villagers 8–26 s, dragon 85–185 s, compositing 2–23 s; about 3 GB of memory per process. Six machines needed a little over three hours of work for the film. The element `glass` (2.5 GB) is needed for S10 from picture 88 on.

### Traps

- After a change in `people/clothes.py` or `people/choreo.py`, bake the cloth again **on every machine** (`--bake`) or renew the shared data package: a machine with old bakes rendered a headscarf over a face.
- Night and fire shots need a dark, ember-coloured sky and light from behind; with daylight plates the dragon turned orange and the smoke pink.
- `skimage.marching_cubes` already winds faces outwards for a signed distance field.
- Judge pictures at full size: glowing cracks, straws and motion blur look fine small and wrong large, or the other way round.

## Sources

| What | Source | Rights |
|---|---|---|
| Body base mesh, rigs, morph targets, skin textures | MakeHuman community data (`mpfb2`) | CC0 |
| Walking, running and working movements | CMU Graphics Lab motion capture database, BVH conversion | Free to use, also commercially; not to be resold as data |
| Dragon, village, plants, clothes, effects, sound | Made by this code | The owner's |

The dragon's proportions follow a reference picture chosen by the owner.
