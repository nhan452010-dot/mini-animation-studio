# Automated technical QA

Run from the repository root after `npm ci`. The media tools use FFmpeg and FFprobe.
Browser-based checks use the render environment from [RENDERING.md](RENDERING.md).
On a Linux host with system Chromium, set `export STUDIO_BROWSER_EXECUTABLE=/usr/bin/chromium`.

```sh
npm run qa:selftest
npm run qa -- out/qa-selftest/videos/clean.mp4 --frame-code --expect 720x1280@30 --frames 120
npm run qa:compare -- out/qa-selftest/videos/clean.mp4 out/qa-selftest/videos/glitch.mp4 --width 720
```

The self-test renders labeled defects and clean controls. Inspect
`out/qa-selftest/selftest-report.md` for missed and unexpected findings. Use
`--only camera` for synthetic paths, or `--reuse` to reanalyze existing fixtures
when the renderer and fixture code have not changed.

## Reading a report

Open `out/qa/<video-name>/qa-report.html` or read the adjacent Markdown and JSON.
Use `--out` to keep separate runs. Errors fail the CLI with exit code 1. Warnings
require review. Skipped checks have no verdict. Review the contact sheet and the
marked frames in the source video. Technical QA does not assign a visual score.

- Format, black frames, freezes, flicker and abrupt changes use the decoded video.
  Only enable `--frame-code` on compositions that draw the frame strip. Ordinary
  videos cannot prove frame order by image analysis alone.
- Flicker is checked three ways: brightness of the whole frame, brightness of small tiles
  (1/16 of the frame width) and colour of the same tiles. A tile counts when it jumps back
  and forth at least three times in a row and each jump brings the earlier picture back, so
  ordinary fast motion does not count. At least three tiles must flicker together. The
  limits are `flicker.minTileLumaDelta`, `flicker.minTileChromaDelta` and `flicker.minTiles`.
  Not detected: slow pulses, jumps below 5 levels, and small areas that flicker irregularly.
  A regular pattern that sweeps past quickly, such as the checkerboard floor in
  `Core-Camera-FlyThrough`, strobes on screen and is reported.
- Audio checks include silence, clipping, loudness, stereo and duration drift. Add
  `--require-audio` if a missing track should fail. Clipping is counted per channel.
  Stereo that loses more than 6 dB when played on one speaker is reported, and channels
  in opposite phase, which vanish there, fail. An empty channel is a warning.
- `--lufs=-14` (with the equals sign, because of the minus) or `expected.lufs` in the context
  fails a video whose loudness is more than 1 LU off the delivery target.
- Comparison writes `compare.json` under `out/qa/compare` and can produce a diff
  image. Check both frame counts as well as PSNR. The default width is 360 px.
  For native resolution, specify the original width of equally sized inputs.

## Project context

Pass a JSON file with `--context`. Use inclusive, zero-based frame ranges for
black frames and static shots. A cut marks the first frame of a new shot.
Silence ranges use seconds. `flicker` ranges mark deliberate strobing or blinking.

```json
{
  "expected": { "width": 720, "height": 1280, "fps": 30, "frames": 120 },
  "intentional": { "black": [[0, 3]], "static": [[10, 24]], "cuts": [60], "flicker": [[80, 90]], "silence": [[0, 0.5]] },
  "thresholds": { "camera.maxFovRate": 90, "frozen.minRunSeconds": 0.8 }
}
```

Project thresholds override the manifest supplied by `--style <id>`, which overrides
[core defaults](../core/qa/config.ts). Unknown dotted keys produce warnings.

## Checks that need extra inputs

- For layout, place `<QaLayoutProbe />` inside the composition root and mark DOM
  boxes with `data-qa-id`. Supply fixed bounds for text overflow. Use
  `--layout Core-QA-TestPattern --layout-frames 0,60` with matching `--props`
  JSON. The probe measures composition pixels and uses 10% safe margins by default.
  It cannot measure text drawn into WebGL.
- Use `--assets core,styles,projects,src` for literal `staticFile()` references.
  Dynamic paths need a render check.
- In Node, call `runQa({video, camera: samples, context})` from
  `core/qa/node/run-qa.ts`. Each sample contains a frame number, position and
  quaternion in Three.js order (x, y, z, w). Supply FOV in degrees for zoom checks.
  The adapter uses `validateCameraStates`. Gaps warn and interrupt continuity.
  Position and rotation jumps, invalid states and FOV snaps fail. The default FOV
  limit of 60 degrees per second matches 2 degrees per frame at 30 fps. Speed and
  acceleration warnings use scene units or degrees per second and per second squared.

## Handover validation

The [full fixture run](evidence/qa/selftest-report.md) detected all 63 expected
findings across 40 cases with no unexpected errors or warnings. The two control
renders matched on all 120 frames at the comparison width. After tightening
the handling of secondary camera warnings and absent layout inputs, the
[focused run](evidence/qa/camera-layout.md) passed all five camera and layout
cases. The former layout false positives did not reproduce in system Chromium.
