# core/animation — procedural animation & motion mathematics

Style-independent, deterministic animation library for the Core Engine (Layer A).
Pure TypeScript: no React, Remotion or Three.js dependency in the math, so it runs
in Node tests, Remotion compositions, React Three Fiber scenes and plain SVG/Canvas.

**Status:** technical implementation, unit-tested (see `*.test.ts`), with rendered
neutral demos (`demo/`). Not a Style Pack: nothing here encodes CELESTIAL or any
other artistic choice. Style Packs build their own presets on top of these primitives.

## Determinism rules

Every function is a pure function of `(frame, fps)` or `(time in seconds)` plus an
explicit seed:

- no `Date.now()`, `performance.now()`, `Math.random()` or `requestAnimationFrame`;
- no hidden state that depends on which frames were rendered before, so Remotion can
  render frames out of order, in parallel, on several machines and get identical pixels;
- springs, inertia, ballistic particles are solved in **closed form**, not integrated
  step by step at the render frame rate (frame 15 @ 30 fps == frame 30 @ 60 fps);
- where integration is unavoidable, `createFixedStepSimulation` integrates from t = 0
  with a fixed dt and checkpoints, so results never depend on query order;
- smoothing/lag (`smoothFollow`) is evaluated over a fixed window of past frames.

## Modules

| Module | What it provides |
|---|---|
| `math/scalar` | clamp, lerp, invLerp, remap, smoothstep, mod, angle helpers |
| `math/vec` | immutable `Vec2`/`Vec3` tuple math, spherical coordinates |
| `math/quat` | quaternions `[x,y,z,w]` (Three.js order): lookAt, slerp, squad, log/exp, yaw/pitch/roll, blend |
| `easing` | 31 named easings (`getEasing('cubic.inOut')`), `cubicBezier`, `steps`, `power`, combinators |
| `time` | `progress`, `tween`, `keyframes` (any value type with a mixer), loops, ping-pong |
| `random` | `createRandom(seed)` (mulberry32) and stateless `hashRandom(seed, ...keys)` |
| `noise` | seeded simplex 2D/3D, fBm, ridged, curl 2D/3D (divergence-free), loopable noise |
| `spring` | closed-form damped spring (under/critical/over-damped), settle time, `springFromDuration(duration, bounce)` |
| `oscillate` | `wave` (sine/triangle/saw/square), `dampedOscillation`, `wiggle`, `pulse` |
| `principles` | `anticipate`, `followThrough`, `overlapFrame`, `dragChain`, `inertia`, `smoothFollow` |
| `stagger` | list/grid stagger from start/end/center/edges/index/random, staggered progress |
| `timeline` | GSAP-style placement (`'+=10'`, `'<'`, `'@name'`, `'>name+=5'`), segment progress, markers |
| `blend` | weighted number/vector blends, cross-fades of live animations, additive layers |
| `path` | arc-length parameterized polyline / centripetal Catmull-Rom / Bezier paths, rotation-minimizing frames |
| `shape` | resampling, polygon alignment, morphing (`createMorph`), SVG path output |
| `color` | hex parse/format, linear-light color mixing, gradients |
| `wind` | wind field: direction + travelling gusts + curl turbulence, loopable; `windBend` |
| `particles` | closed-form particle systems (continuous/burst, emitters, gravity + drag, turbulence) |
| `simulation` | fixed-step deterministic simulation with checkpoint cache |

Import everything from `core/animation` (index) or individual modules.

## Examples

```ts
import { spring, springFromDuration, Easing, progress, staggeredProgress, createRandom, hashRandom } from '../core/animation';

// Inside a Remotion component
const frame = useCurrentFrame();
const { fps } = useVideoConfig();

const scale = spring({ frame, fps, delay: 10, config: springFromDuration(0.6, 0.2) });
const fade = progress(frame, 0, 20, { easing: Easing.sine.out });
const itemIn = (i: number) => staggeredProgress(frame, i, 12, 30, 18, { each: 3, from: 'center' });

// Per-item randomness that never changes between renders:
const jitter = (i: number) => hashRandom('scene-3', i) * 2 - 1;
```

```ts
import { createParticleSystem } from '../core/animation';
const dust = createParticleSystem({ seed: 'dust', count: 400, lifetime: [3, 6], emitter: { type: 'box', size: [10, 1, 10] },
  direction: [0, 1, 0], speed: [0.1, 0.4], drag: 0.5, turbulence: 0.6, prewarm: true });
const states = dust.at(frame / fps); // pure: same frame -> same particles
```

```ts
import { createTimeline } from '../core/animation';
const tl = createTimeline().add('title', 45).add('subtitle', 30, '-=15').add('outro', 20, '>title+=60').build();
const titleIn = tl.progress('title', frame, Easing.cubic.out);
```

## Demos (neutral technical previews)

`demo/index.ts` exports `compositions` (ids `Core-Animation-*`), registered by `src/Root.tsx`:
Easing, Springs, Stagger, Fields, Morph. Pure SVG, 1440x2560 @ 30 fps.

## Known limitations

- Noise is simplex 2D/3D only (no 4D), so `loopingNoise2` loops a 1D domain in time;
  seamless looping 2D fields would need 4D noise.
- `squad` orientation splines are C1 only for evenly timed keys (camera keyframes
  with explicit quaternions); target-based camera keys avoid this.
- Particles use an analytic motion model (gravity + linear drag + turbulence
  displacement). Collisions or inter-particle forces need `createFixedStepSimulation`.
- Turbulence on particles is a displacement, not an integrated force (cheap and
  deterministic, but not physically exact).
- `smoothFollow` costs O(window) per evaluation; keep `timeConstant` reasonable or
  cache per frame when evaluating many objects.
