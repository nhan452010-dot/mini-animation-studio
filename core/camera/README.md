# core/camera — cinematic camera system

Style-independent, deterministic camera system for the Core Engine (Layer A).
The math is pure TypeScript (no Three.js/React); `adapter.ts` applies a state to any
Three.js-like camera and `react/ShotCamera.tsx` binds a shot to Remotion + R3F.

**Status:** technical implementation, unit-tested, every demo shot passes the motion
validator, low-res motion previews rendered (see `docs/evidence/camera/`). The demo
shots are neutral test fixtures, **not** artistic presets: Style Pack camera presets
(e.g. CELESTIAL) are defined later by each pack on top of these primitives.

## Model

- `CameraState`: `position`, `quaternion` (`[x,y,z,w]`), `fov` (vertical, degrees),
  `near`, `far`, `focusDistance`, `aperture` (f-stop), optional `target`.
- `CameraShot`: `{ name, durationInFrames, evaluate(frame, fps) => CameraState }`.
  A shot is a pure function of the frame, so any frame renders identically in any order.
- Conventions: right-handed, +Y up, camera looks down local -Z (same as Three.js);
  world units are treated as meters for lens/DOF math; public angles are degrees.

## Moves (`moves.ts`)

| Move | Notes |
|---|---|
| `staticShot` | locked-off camera (validator reports it as an intentional static shot) |
| `dolly` | straight travel; with `target` the subject stays centered, without it a pure push along the travel axis; also covers truck/pedestal |
| `orbit` | radius, azimuth, elevation, roll can all animate |
| `crane` | camera on a pivoting arm (`boom`, `swing`, `columnHeight`, `armLength`), real jib arc |
| `flyThrough` | centripetal Catmull-Rom path, constant speed, look-ahead aim, optional banking from turn rate |
| `tracking` | follows `subject(seconds)` with deterministic positional and aim lag; world or heading-relative offset |
| `framingMove` / `reveal` | interpolates position and aim separately; reveal kinds `rise`, `pullBack`, `pan` |
| `macro` | close range, fov 20, aperture 2, focus locked to the subject, seeded micro drift |
| `splineCamera` | position and aim each follow a spline in sync |
| `keyframeCamera` | time-knotted Catmull-Rom (smooth through unevenly timed keys), aim splines or squad orientation, global easing |
| `dollyZoom` | FOV compensates distance so the subject's frame height stays constant |

All moves take `durationInFrames`, `easing` (acceleration/deceleration, default
`sine.inOut`), `lens` and an optional animated `fov` range.

## Rigs, modifiers, sequencing

- `rigState` / `rigShot`: pivot -> yaw -> pitch -> arm -> roll, like a physical rig.
- `withShake` (seeded fBm handheld, optional envelope), `withFocusOn` (focus follows a
  subject's view depth), `withLens`, `withRetime` (speed ramps), `withOffset`.
- `blendCameraStates`: position lerp, quaternion slerp, FOV lerp, focus in diopters.
- `cameraSequence([{ shot }, { shot, transition: { type: 'blend', durationInFrames: 30 } }, { shot, transition: { type: 'cut' } }])`:
  blends overlap both shots while they keep moving; cuts are recorded in `cuts` for QA.

## Lens and focus (`lens.ts`)

`focalLengthToFov` / `fovToFocalLength` (sensor height 24 mm by default),
`rackFocus` (interpolates in diopters), `depthOfField`, `hyperfocalDistance`,
`circleOfConfusion`, `fovForFraming`.

## Validation (`validation.ts`)

`validateCameraShot(shot, fps, limits)` samples every frame and reports NaN/Infinity,
non-normalized quaternions, invalid lens values, speed / angular speed / acceleration
limits, position and rotation "pops" (step much larger than the local median) and
upside-down frames, plus an optional FOV-rate limit (`maxFovRate`, deg/s). Limits are configurable per Style Pack or project. Intentional cuts
(from `cameraSequence`) are excluded from continuity checks, and static shots pass.
`formatCameraReport` renders a Markdown summary for QA reports. `checkClearance`
adds a scene-aware check against bounding boxes (camera clipping through geometry).

During development the validator caught two real defects in our own fixtures (a
velocity jump at keys with per-segment easing, and a too-fast whip in a fly path),
which led to the time-knotted keyframe spline and a smoother demo path.

## Visualization (`visualize.ts`)

`sampleCameraPath`, `frustumCorners` (for 3D debug lines) and `cameraPathSvg`
(top/side/front SVG plot with speed-colored path, frustum wedges, markers, current
frame highlight) plus `seriesSvg` for speed graphs. The demo HUD uses both.

## Remotion usage

```tsx
import { ThreeCanvas } from '@remotion/three';
import { ShotCamera } from '../core/camera/react/ShotCamera';
import { orbit } from '../core/camera';

const shot = orbit({ durationInFrames: 150, center: [0, 1, 0], radius: 8, azimuth: [-60, 60], elevation: [8, 25] });

export const Scene: React.FC = () => {
  const { width, height } = useVideoConfig();
  return (
    <ThreeCanvas width={width} height={height}>
      <ShotCamera shot={shot} />
      {/* scene */}
    </ThreeCanvas>
  );
};
```

## Demos

`demo/index.ts` exports `compositions` (ids `Core-Camera-*`): Dolly, Orbit, Crane,
FlyThrough, Tracking, Reveal, Macro, DollyZoom, Keyframes, Sequence. Each renders the
neutral grey test scene (`demo/NeutralScene.tsx`) with a technical HUD: pose, lens,
speed, validation result, a top-view path plot and a speed graph.

## Known limitations

- `focusDistance`/`aperture` are carried in the state, but no depth-of-field
  post-processing is applied by the core yet (that belongs to rendering/Style Packs).
- Banking in `flyThrough` is derived from heading change rate; it is a technical
  approximation, not a physical flight model.
- `tracking` lag cost grows with `lag` (fixed history window evaluated per frame).
- There is no automatic collision avoidance. `checkClearance(states, boxes, minDistance)`
  detects a camera passing through simplified obstacles (axis-aligned boxes supplied by
  the scene); it found several clipping cases in early versions of the demo shots.
