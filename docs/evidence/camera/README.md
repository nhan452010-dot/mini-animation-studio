# Evidence — core/camera (Workstream B)

All files here were produced by real runs on the render machine (4 vCPU, no GPU,
Chromium headless shell with `--gl=swangle`, Remotion 4.0.550, three 0.187.0,
@react-three/fiber 9). Nothing is mocked.

## Unit tests

`vitest run core` → 133 / 133 tests pass (animation + camera), 2026-12-21.

## Motion validation

[validation-report.md](validation-report.md): every demo shot passes the technical
motion validator with default limits, and the clearance check against the demo
scene's bounding boxes (no camera clipping through geometry).

Defects the validator found in our own fixtures during development (and that were fixed):

| Defect | Detected by | Fix |
|---|---|---|
| Velocity jump at a keyframe with per-segment easing | `acceleration`, `angular-acceleration` | `keyframeCamera` now uses a time-knotted Catmull-Rom and global easing |
| Too-fast heading whip in the fly-through path (245 deg/s) | `angular-speed` | smoother demo path, longer look-ahead |
| Cameras passing through pillars in 5 demo shots | `checkClearance` | pillars moved; test added so demos stay clear |
| Reveal shot never actually revealed the subject | visual review of rendered frames | wall height/position and end pose adjusted |

## Motion previews

`previews/Core-Camera-*.mp4`: 360x640 (scale 0.25 of the 1440x2560 composition),
30 fps, H.264 CRF 26. Each contact sheet `Core-Camera-*.jpg` shows 6 evenly spaced
frames with frame numbers. The HUD in every frame shows pose, lens, speed, the
validator result, a top-view path plot (speed-colored, frustum wedges, current
position) and a speed graph.

Demo scene and shots are neutral technical fixtures, not CELESTIAL presets.

## Render benchmark (final run)

Concurrency 3, scale 0.25, includes encoding, excludes the one-time bundle.

| Composition | Frames | Seconds | s / frame |
|---|---:|---:|---:|
| Core-Camera-Dolly | 90 | 18.3 | 0.20 |
| Core-Camera-Orbit | 150 | 34.4 | 0.23 |
| Core-Camera-Crane | 120 | 24.3 | 0.20 |
| Core-Camera-FlyThrough | 180 | 27.5 | 0.15 |
| Core-Camera-Tracking | 150 | 37.5 | 0.25 |
| Core-Camera-Reveal | 120 | 32.2 | 0.27 |
| Core-Camera-Macro | 120 | 40.5 | 0.34 |
| Core-Camera-DollyZoom | 120 | 46.5 | 0.39 |
| Core-Camera-Keyframes | 150 | 38.8 | 0.26 |
| Core-Camera-Sequence | 240 | 51.8 | 0.22 |

Frames with large pillars/sphere filling the frame (Macro, DollyZoom) cost the most
under SwiftShader. The previous run without the mipmapped ground texture was ~35% faster.

## Deterministic rendering check

`Core-Camera-Tracking` (the move with a lag history window) frame 100 was rendered
(a) twice as an isolated still and (b) as the last frame of a sequential render of
frames 90–100. All three PNGs are byte-identical
(md5 `e3b72c074d20bfe8b879b5905230dacc`), so a frame does not depend on which frames
were rendered before it.

## Not yet validated

- Production-resolution (1440x2560) renders of the camera demos (only representative
  low-res previews so far).
- Visual judgement of "cinematic feel": this is a Style Pack / artistic review topic.
