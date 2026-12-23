# Dragon raid: shared technical brief

46.5 s vertical film (1440x2560, 30 fps): a peaceful hill village among ripe barley is burnt by a huge red-brown western dragon with violet fire burning in holes in its body. Every camera stands at ground level. Look: photoreal, golden-hour light that turns into storm, smoke and fire. No text, no logos.

The owner's brief, word for word: "làm cho mình clip ngôi làng trên vùng đồi, với cánh đồng lúa mạch vàng chín gió thoảng nhẹ, người dân trong làng đang đi lại và làm việc nông chào nhau. Bỗng có một con rồng (kiểu rồng phương tây) màu nâu đỏ với những ngọn lửa, lỗ hổng lửa trên người màu tím kèm khói hừng hực (tạo hình ác độc) gai góc, sừng dài bay xuống và đốt cánh đồng và làng mạc, người dân chạy hoảng loạn. Góc máy quay đặt ở mặt đất, có một số cảnh góc nhìn người dân nhìn lên để thấy được sự khủng khiếp và khổng lồ của con rồng. Các hiệu ứng gió, lửa, gió quật các chi tiết xung quanh, lửa thiêu, khói bay theo gió, lá cỏ lúa đất đá làm chi tiết và phản ánh đúng quy luật vật lý nhé. [...] yêu cầu chất lượng phải cực chi tiết, cực rõ ràng và đẹp mắt nhất, không bị lỗi hiển thị vặt nhé."

## How the picture is made
CPU only (4 vCPU, 15 GB), so a frame is not path traced as one scene. Static plates, people and dragon are rendered in Cycles as separate layers with **light groups** (sun, sky, fire, violet), barley is drawn as wind-bent rows in C++, fire and smoke are simulated and ray marched in C++, then everything is merged by depth in linear HDR (`comp/core.cpp`) and graded.

- **Violet fire** (`comp/scenes.py: dragon_fire`): in flight it is weak and the air lays it along the skin towards the tail (`stream`, elements `vstream`, `vtail`); when the dragon lands and roars it is under pressure (state `press`, bursts `BURSTS` in `shots/dragon.py`) and shoots straight out (`jet`, element `vjet`).
- **Wing beat** (`assets/dragon.py: beat, flap, wing`): a wave that travels from the shoulder to the tip and from the leading to the trailing edge.
- **Ending** (`comp/scenes.py: finale, stare, cinders`): the breath is layered from back to front: white violet heart, puffs of orange and violet fire that rush past the lens, fire that spreads over the lens (element `glass`), soft tongues close to it, sparks; then the dragon in the dark, lit only by its own violet fire. The element `glass` takes 45 minutes and 3 GB, so frames from S10:93 on are made on the machine that holds it.

## Conventions
- World: metres, z up, +y up the slope towards the village, camera looks mostly along +y. Ground height: `assets/world.py: height(x, y)`; lane centre line `LANE`, `lane_x(y)`, `lane_dist(x, y)`; houses, trees and props are placed in the same file. Barley (about 0.95 m tall) covers y < 124 outside the lane (2.4 m either side of the centre line) and outside `PATCH`.
- `shots/timeline.py` is the single source of truth: shot times, `camera(shot, t)`, `cam_matrix`, `fpx`, `LIGHT`, `WIND`, `dragon_path`, `CUES`, `IGNITE`. Do not edit it; report a problem instead.
- Pixel (x, y) with y down: ray = r*(x-cx)/f + u*(cy-y)/f + fwd; f = `fpx(vfov)` at H = 2560, cx = 720, cy = 1280. Depth `z` = distance along the camera's forward axis. C++ structs `Cam` and `Haze` are in `comp/common.hpp`.
- Linear Rec.709 radiance. Clear-morning sun irradiance is (16.15, 12.0, 7.5) on a surface facing it, sky radiance about .1-.3 at the zenith and .7-1.2 near the horizon; the picture is exposed so that about 2.5 is display white in the morning shots and about 1.5 in the dark ones. Flames: core about 30-50 (red channel), edges 3-10.
- Images with alpha are premultiplied. Frame numbers are local to the shot, starting at 0. Everything must be deterministic: same frame number, same picture (seeded noise only).
- Motion must obey physics: gravity, inertia, drag, buoyancy, wind from `WIND[shot]`.

## The full-size film
- `render/final.sh S10:0:93 S02:0:135 ...` renders pieces of a shot on one machine: villagers, dragon, pictures, encoding, check. Layers stay on that machine and are deleted piece by piece; only the encoded pieces go to `farm/final`. It can be stopped and started again.
- `render/assemble_final.py OUT.mp4` joins the pieces without encoding them again, adds the black end (from `timeline.BLACK`) and the sound, and compares every picture with the pieces.

## Working rules
- Python: `. /home/user/work/bpyenv/bin/activate` (bpy 5.3.1, numpy, scipy, numba, opencv, pillow, OpenEXR, scikit-image, lz4). C++: g++ 13, `-O3 -march=native -ffast-math -fopenmp`. Helpers: `lib/geo.py`, `lib/bl.py` (Blender scene, materials, light groups, EXR), `lib/oidn.py` (denoiser), `lib/sdf.py`. Read them before writing your own.
- Source goes to this folder (in your own sub-folder only); caches, frames and tests go to `/home/user/work/dragon/<your area>/` and `/home/user/work/tests/<your area>/`. Never put renders into the git repository, never commit or push, never publish or upload anything, never write under a path that is not listed here.
- Four workers share 4 cores and 15 GB: at most 2 threads and 3.5 GB each, long jobs with `nice -n 10`. Tests should finish within about a minute; no command over 9 minutes in the foreground. Never kill a process you did not start; do not use `ps aux` (use `ps -eo pid,pcpu,etime,rss,comm`).
- Code style: compact, readable, a one-line docstring per public function, no dead code, no new dependencies.
- Look at your own pictures (Read tool on PNG files) at full size and be a harsh critic: popping, sliding feet, clipping, flicker, repeated patterns, plastic look. Fix what you see before you report.
