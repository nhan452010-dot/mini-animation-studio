# Evidence — core/animation (Workstream C)

Real renders and test runs on the render machine (4 vCPU, no GPU, Remotion 4.0.550).

## Unit tests

`vitest run core` → 132 / 132 tests pass, 2026-12-21. Notable checks:

- springs match an RK4 reference integration in all three damping regimes and are
  frame-rate independent (frame 15 @ 30 fps == frame 30 @ 60 fps);
- `hashRandom`, particles, wind and the fixed-step simulation give identical results
  regardless of evaluation order;
- curl noise is numerically divergence-free; looping noise repeats exactly;
- arc-length paths sample at constant speed (spacing error < 1 %);
- squad orientation is smooth across keys where plain slerp is not.

## Demo previews

`previews/Core-Animation-*.mp4` (rendered at 720x1280, re-encoded to 360x640 for size)
and 6-frame contact sheets `Core-Animation-*.jpg`:

| Composition | Shows |
|---|---|
| Core-Animation-Easing | all 31 easings: curve, current value, output bar |
| Core-Animation-Springs | spring bounce parameter, anticipation + overshoot, follow-through, 12-link overlapping chain, inertia |
| Core-Animation-Stagger | 8x8 grid stagger from center, edges and seeded-random rows, timeline segments with playhead |
| Core-Animation-Fields | wind field (velocity + gust envelope), 260-slot closed-form particle system with trails |
| Core-Animation-Morph | star/circle/square/triangle morph (128 aligned points), constant-speed closed spline following |

## Render benchmark

Concurrency 3, scale 0.5 (720x1280), pure SVG: Easing 120 f / 5.2 s, Springs 150 f / 5.2 s,
Stagger 150 f / 5.5 s, Fields 180 f / 10.1 s, Morph 150 f / 5.8 s (0.035–0.056 s per frame).

Visual review of the first render found layout issues (last easing row overlapping the
footer, wind arrows and particles spilling out of their panels, a label overlapped by
the grid); they were fixed and re-rendered.
