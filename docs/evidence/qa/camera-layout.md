# QA self-test report

Generated 2026-12-21T09:26:25.576Z by `npm run qa:selftest`. Every video below is a real render of
`Core-QA-TestPattern` (720x1280, 30 fps, 120 frames, preview preset) or an FFmpeg edit of it; camera
cases use synthetic samples through `checkCameraPath`; layout boxes are measured in the render browser.

**5/5 cases passed** — 8/8 expected findings detected, 0 unexpected errors/warnings (false positives). Total 33.3 s.

A case passes when every expected finding is reported with the expected severity (and roughly the
expected frames/seconds) and no other error or warning appears.

| Result | Case | Defect | Expected → found | Unexpected | QA status |
|---|---|---|---|---|---|
| PASS | `layout-clean` | Title and caption inside the safe area, caption fits | nothing | — | pass |
| PASS | `layout-defects` | Title pushed off-frame, caption text overflows its box | ✅ layout-safe-area:error<br>✅ layout-safe-area:error<br>✅ layout-overflow:error<br>✅ layout-overflow:error | — | fail |
| PASS | `camera-clean` | Smooth orbit, 120 samples | nothing | — | pure |
| PASS | `camera-defects` | FOV snap at 30, position jump at 60, 90° rotation snap at 90, NaN at 100 | ✅ camera:error<br>✅ camera:error<br>✅ camera:error<br>✅ camera:error | — | pure |
| PASS | `camera-declared-cut` | Position jump at 60 declared as a cut | nothing | — | pure |

## Render comparison

| Result | Case | Detail |
|---|---|---|

## Findings per case

### PASS — `layout-clean`: Title and caption inside the safe area, caption fits

No false positives from measured layout.

- no findings

### PASS — `layout-defects`: Title pushed off-frame, caption text overflows its box

Safe-zone violations and typography overflow are measured in the render browser.

- ✅ expected **layout-safe-area / error** (title, x = -60 vs safe 144): "title" leaves the frame at frame 0 (left by 204 px).
- ✅ expected **layout-safe-area / error** (title): "title" leaves the frame at frame 60 (left by 204 px).
- ✅ expected **layout-overflow / error** (caption): Text in "caption" overflows its box at frame 0 (80 px vertically).
- ✅ expected **layout-overflow / error** (caption): Text in "caption" overflows its box at frame 60 (80 px vertically).

### PASS — `camera-clean`: Smooth orbit, 120 samples

No false positives on a smooth camera path.

- no findings

### PASS — `camera-defects`: FOV snap at 30, position jump at 60, 90° rotation snap at 90, NaN at 100

Camera transform discontinuities and invalid values are errors.

- ✅ expected **camera / error** (fov): Camera at frame 30: fov-rate (FOV rate 450.0 deg/s, limit 60).
- ✅ expected **camera / error** (position): Camera at frame 60: speed (Speed 61.18 u/s, limit 50); acceleration (Acceleration 1798.3 u/s^2, limit 200); discontinuity (Position jump 2.0393 vs local median 0.1000).
- ✅ expected **camera / error** (rotation): Camera at frame 90: angular-speed (Angular speed 2734.4 deg/s, limit 180); angular-acceleration (Angular acceleration 81000 deg/s^2, limit 2000); rotation-discontinuity (Rotation jump 91.146 deg vs local median 1.146).
- ✅ expected **camera / error** (NaN): Camera at frame 100: non-finite (Camera has NaN/Infinity values).

### PASS — `camera-declared-cut`: Position jump at 60 declared as a cut

A camera cut declared in intentional.cuts is not a discontinuity.

- no findings
