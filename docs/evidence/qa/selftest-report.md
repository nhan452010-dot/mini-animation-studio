# QA self-test report

Generated 2026-12-22T02:25:15.393Z by `npm run qa:selftest`. Every video below is a real render of
`Core-QA-TestPattern` (720x1280, 30 fps, 120 frames, preview preset) or an FFmpeg edit of it; camera
cases use synthetic samples through `checkCameraPath`; layout boxes are measured in the render browser.

**40/40 cases passed** — 63/63 expected findings detected, 0 unexpected errors/warnings (false positives). Total 145.4 s.

A case passes when every expected finding is reported with the expected severity (and roughly the
expected frames/seconds) and no other error or warning appears.

| Result | Case | Defect | Expected → found | Unexpected | QA status |
|---|---|---|---|---|---|
| PASS | `clean` | Clean control render | nothing | — | pass |
| PASS | `black-undeclared` | 8 black frames (40-47) | ✅ black-frames:error | — | fail |
| PASS | `black-declared` | Same video, black declared intentional | ✅ black-frames:intentional | — | pass |
| PASS | `freeze-undeclared` | Animation stall: content frozen 30-59, then jumps | ✅ frozen-frames:warning<br>✅ discontinuity:warning | — | warn |
| PASS | `freeze-declared` | Same video, static shot + cut declared | ✅ frozen-frames:intentional<br>✅ discontinuity:intentional | — | pass |
| PASS | `flicker` | Strobing exposure on frames 60-75 | ✅ flicker:error | — | fail |
| PASS | `flicker-local` | One small block blinks on frames 60-75 | ✅ flicker:error | — | fail |
| PASS | `flicker-local-declared` | Same video, blinking declared intentional | ✅ flicker:intentional | — | pass |
| PASS | `flicker-colour` | Red/green strobe of equal brightness on frames 60-75 | ✅ flicker:error | — | fail |
| PASS | `glitch` | One corrupted frame (50) | ✅ discontinuity:error | — | fail |
| PASS | `cut-undeclared` | Hard cut at frame 70, not declared | ✅ discontinuity:warning | — | warn |
| PASS | `cut-declared` | Same video, cut declared | ✅ discontinuity:intentional | — | pass |
| PASS | `dropped-frames` | Frames 40-42 removed (117 frames) | ✅ missing-frames:error<br>✅ format:error<br>✅ format:error | — | fail |
| PASS | `duplicated-frames-code` | Frames 40-42 replaced by copies of 39 (frame code) | ✅ missing-frames:error<br>✅ missing-frames:error | — | fail |
| PASS | `duplicated-frames-motion` | Same video analysed without frame code | ✅ missing-frames:warning | — | warn |
| PASS | `wrong-resolution` | Encoded at 718x1276 instead of 720x1280 | ✅ format:error<br>✅ format:error | — | fail |
| PASS | `wrong-fps` | Same 120 frames retimed to 25 fps | ✅ format:error<br>✅ format:error | — | fail |
| PASS | `short-duration` | Truncated to 100 frames | ✅ format:error<br>✅ format:error<br>✅ missing-frames:error | — | fail |
| PASS | `audio-clean` | 440 Hz tone at -12 dBFS peak, full length | ✅ audio-loudness:info | — | pass |
| PASS | `audio-gap` | Tone with 1.5 s of silence (1.5-3.0 s) | ✅ audio-silence:warning<br>✅ audio-loudness:info | — | warn |
| PASS | `audio-gap-declared` | Same audio, pause declared | ✅ audio-silence:intentional<br>✅ audio-loudness:info | — | pass |
| PASS | `audio-clipped` | Tone driven into hard clipping (gain 1.6, clipped at ±1) | ✅ audio-clipping:error<br>✅ audio-clipping:warning<br>✅ audio-loudness:info | — | fail |
| PASS | `audio-clipped-one-channel` | Clipping in the right channel only | ✅ audio-clipping:error<br>✅ audio-clipping:warning<br>✅ audio-loudness:info | — | fail |
| PASS | `audio-opposite-phase` | Channels in opposite phase | ✅ audio-stereo:error<br>✅ audio-loudness:info | — | fail |
| PASS | `audio-dead-channel` | Sound in the left channel only | ✅ audio-stereo:warning<br>✅ audio-loudness:info | — | warn |
| PASS | `audio-loudness-target` | Quieter than the delivery loudness | ✅ audio-loudness:error<br>✅ audio-loudness:info | — | fail |
| PASS | `audio-av-mismatch` | 3.0 s of audio on a 4.0 s video | ✅ av-duration:error<br>✅ audio-loudness:info | — | fail |
| PASS | `audio-silent-track` | Audio track present but digitally silent | ✅ audio-silence:error<br>✅ audio-loudness:info | — | fail |
| PASS | `audio-missing` | No audio stream, project requires audio | ✅ audio-presence:error | — | fail |
| PASS | `layout-clean` | Title and caption inside the safe area, caption fits | nothing | — | pass |
| PASS | `layout-defects` | Title pushed off-frame, caption text overflows its box | ✅ layout-safe-area:error<br>✅ layout-safe-area:error<br>✅ layout-overflow:error<br>✅ layout-overflow:error | — | fail |
| PASS | `camera-clean` | Smooth orbit, 120 samples | nothing | — | pure |
| PASS | `camera-defects` | FOV snap at 30, position jump at 60, 90° rotation snap at 90, NaN at 100 | ✅ camera:error<br>✅ camera:error<br>✅ camera:error<br>✅ camera:error | — | pure |
| PASS | `camera-declared-cut` | Position jump at 60 declared as a cut | nothing | — | pure |
| PASS | `assets-fixture` | Fixture with one present, one missing and one dynamic staticFile() | ✅ assets:error<br>✅ assets:info | — | pure |
| PASS | `assets-repo` | Real scan of core/, styles/, projects/, src/ | nothing | — | pure |
| PASS | `style-thresholds` | Freeze video, Style Pack allows 1.5 s holds (+ one typo key) | ✅ frozen-frames:info<br>✅ discontinuity:intentional<br>✅ thresholds:warning | — | warn |
| PASS | `project-overrides-style` | Same, but the project tightens it back to 0.5 s | ✅ frozen-frames:warning<br>✅ discontinuity:intentional | — | warn |

## Render comparison

| Result | Case | Detail |
|---|---|---|
| PASS | `compare-rerender` | 120/120 frames identical, min PSNR ∞ (identical) |
| PASS | `compare-glitch` | worst frame 50 at 9.1 dB; next worst 51 (47.4 dB), 52 (48.0 dB), 53 (48.5 dB), 54 (48.7 dB); 42/120 identical |

## Findings per case

### PASS — `clean`: Clean control render

No false positives on continuous motion.

- no findings

### PASS — `black-undeclared`: 8 black frames (40-47)

Black frames are an error when not declared.

- ✅ expected **black-frames / error**: 8 black frame(s).

### PASS — `black-declared`: Same video, black declared intentional

A declared fade/black hold is reported as intentional, not as a defect.

- ✅ expected **black-frames / intentional**: 8 black frame(s) (declared intentional).

### PASS — `freeze-undeclared`: Animation stall: content frozen 30-59, then jumps

A 1 s freeze is a warning (could be deliberate); the jump after it is an undeclared cut.

- ✅ expected **frozen-frames / warning**: Picture frozen for 0.97 s (29 frames). If this is a deliberate static shot, declare it in intentional.static.
- ✅ expected **discontinuity / warning**: Unexpected hard cut or jump at frame 60. Declare it in intentional.cuts if it is a deliberate cut.

### PASS — `freeze-declared`: Same video, static shot + cut declared

A deliberately static shot is not a failure.

- ✅ expected **frozen-frames / intentional**: Static for 0.97 s (declared intentional static shot).
- ✅ expected **discontinuity / intentional**: Hard cut at frame 60 (declared).

### PASS — `flicker`: Strobing exposure on frames 60-75

Alternating brightness is detected as flicker.

- ✅ expected **flicker / error**: Brightness flicker over 25 frames (alternating jumps up to 95.3 luma levels).

### PASS — `flicker-local`: One small block blinks on frames 60-75

Flicker in 2 % of the picture is found although the frame brightness hardly changes.

- ✅ expected **flicker / error**: Local flicker over 17 frames in 3.7 % of the frame (x 56-81 %, y 21-38 %); alternating brightness by up to 178.1, colour by up to 10.4 levels.

### PASS — `flicker-local-declared`: Same video, blinking declared intentional

Deliberate blinking is reported as intentional.

- ✅ expected **flicker / intentional**: Local flicker over 17 frames in 3.7 % of the frame (x 56-81 %, y 21-38 %); alternating brightness by up to 178.1, colour by up to 10.4 levels.

### PASS — `flicker-colour`: Red/green strobe of equal brightness on frames 60-75

Colour flicker is found without a brightness change.

- ✅ expected **flicker / error**: Local flicker over 16 frames in 94 % of the frame (x 0-100 %, y 0-94 %); alternating brightness by up to 5, colour by up to 71.6 levels.

### PASS — `glitch`: One corrupted frame (50)

A single-frame glitch is an error, distinguished from a cut.

- ✅ expected **discontinuity / error**: Single-frame glitch at frame 50: it differs from both neighbours, which match each other.

### PASS — `cut-undeclared`: Hard cut at frame 70, not declared

An unexpected cut is a warning.

- ✅ expected **discontinuity / warning**: Unexpected hard cut or jump at frame 70. Declare it in intentional.cuts if it is a deliberate cut.

### PASS — `cut-declared`: Same video, cut declared

A declared cut is intentional.

- ✅ expected **discontinuity / intentional**: Hard cut at frame 70 (declared).

### PASS — `dropped-frames`: Frames 40-42 removed (117 frames)

Frame code proves which frames are missing; the frame count check fails too.

- ✅ expected **missing-frames / error**: 3 frame(s) missing: 40, 41, 42.
- ✅ expected **format / error** (frame count): 117 frames, expected 120.
- ✅ expected **format / error** (duration): Duration 3.900 s, expected 4.000 s ± 0.033.

### PASS — `duplicated-frames-code`: Frames 40-42 replaced by copies of 39 (frame code)

Frame code finds the duplicates and the frames they replaced.

- ✅ expected **missing-frames / error** (missing): 3 frame(s) missing: 40, 41, 42.
- ✅ expected **missing-frames / error** (duplicated): Frame(s) present more than once: 39.

### PASS — `duplicated-frames-motion`: Same video analysed without frame code

Without a frame code, repeated frames inside motion are still flagged (stutter).

- ✅ expected **missing-frames / warning**: Duplicated frame inside motion (possible stutter or dropped frame): frames 39-42 are identical.

### PASS — `wrong-resolution`: Encoded at 718x1276 instead of 720x1280

Resolution mismatch is an error.

- ✅ expected **format / error** (width): Width 718, expected 720.
- ✅ expected **format / error** (height): Height 1276, expected 1280.

### PASS — `wrong-fps`: Same 120 frames retimed to 25 fps

Frame-rate mismatch (and the resulting duration) is an error.

- ✅ expected **format / error** (fps): Frame rate 25/1, expected 30.
- ✅ expected **format / error** (duration): Duration 4.800 s, expected 4.000 s ± 0.033.

### PASS — `short-duration`: Truncated to 100 frames

A truncated render fails duration, frame count and frame completeness.

- ✅ expected **format / error** (frame count): 100 frames, expected 120.
- ✅ expected **format / error** (duration): Duration 3.333 s, expected 4.000 s ± 0.033.
- ✅ expected **missing-frames / error**: 20 frame(s) missing: 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, … (20 total).

### PASS — `audio-clean`: 440 Hz tone at -12 dBFS peak, full length

No false positives on healthy audio (loudness reported as info).

- ✅ expected **audio-loudness / info**: Integrated loudness -15.7 LUFS, true peak -11.9 dBTP, LRA 0 LU.

### PASS — `audio-gap`: Tone with 1.5 s of silence (1.5-3.0 s)

A gap in the audio is a warning.

- ✅ expected **audio-silence / warning**: Silence for 1.5 s (below -50 dBFS).
- ✅ expected **audio-loudness / info**: Integrated loudness -16.3 LUFS, true peak -11.9 dBTP, LRA 0 LU.

### PASS — `audio-gap-declared`: Same audio, pause declared

A deliberate pause in narration/music is intentional.

- ✅ expected **audio-silence / intentional**: Silence for 1.5 s (below -50 dBFS) (declared intentional).
- ✅ expected **audio-loudness / info**: Integrated loudness -16.3 LUFS, true peak -11.9 dBTP, LRA 0 LU.

### PASS — `audio-clipped`: Tone driven into hard clipping (gain 1.6, clipped at ±1)

Clipped samples are an error; the true peak above -1 dBTP is a warning.

- ✅ expected **audio-clipping / error**: 15 clipping event(s) (≥ 3 consecutive samples at ≥ 0.99 full scale), first at 0 s.
- ✅ expected **audio-clipping / warning** (true peak): True peak 0.2 dBTP exceeds -1 dBTP (risk of clipping after encoding).
- ✅ expected **audio-loudness / info**: Integrated loudness -2.5 LUFS, true peak 0.2 dBTP, LRA 0 LU.

### PASS — `audio-clipped-one-channel`: Clipping in the right channel only

Channels are checked separately: averaging them would hide the clipping.

- ✅ expected **audio-clipping / error**: 257 clipping event(s) in the right channel (≥ 3 consecutive samples at ≥ 0.99 full scale), first at 0.01 s.
- ✅ expected **audio-clipping / warning** (true peak): True peak 0.6 dBTP exceeds -1 dBTP (risk of clipping after encoding).
- ✅ expected **audio-loudness / info**: Integrated loudness -2.6 LUFS, true peak 0.6 dBTP, LRA 0 LU.

### PASS — `audio-opposite-phase`: Channels in opposite phase

The track is audible on headphones, so it is not silence, but it disappears on a phone speaker.

- ✅ expected **audio-stereo / error**: The channels cancel each other: on one speaker (most phones) the sound is 101.1 dB quieter.
- ✅ expected **audio-loudness / info**: Integrated loudness -12.7 LUFS, true peak -11.9 dBTP, LRA 0 LU.

### PASS — `audio-dead-channel`: Sound in the left channel only

A silent channel is a warning.

- ✅ expected **audio-stereo / warning**: There is no sound in the right channel.
- ✅ expected **audio-loudness / info**: Integrated loudness -15.7 LUFS, true peak -10.3 dBTP, LRA 0 LU.

### PASS — `audio-loudness-target`: Quieter than the delivery loudness

A project that declares its loudness gets an error when the video misses it.

- ✅ expected **audio-loudness / error**: Loudness is -29.7 LUFS, expected -14 ± 1.
- ✅ expected **audio-loudness / info**: Integrated loudness -29.7 LUFS, true peak -25.1 dBTP, LRA 0 LU.

### PASS — `audio-av-mismatch`: 3.0 s of audio on a 4.0 s video

Audio/video duration mismatch is an error.

- ✅ expected **av-duration / error**: Audio lasts 3 s, video 4 s (difference 1 s > 0.1 s).
- ✅ expected **audio-loudness / info**: Integrated loudness -15.7 LUFS, true peak -11.9 dBTP, LRA 20 LU.

### PASS — `audio-silent-track`: Audio track present but digitally silent

A silent track is an error (e.g. muted export).

- ✅ expected **audio-silence / error**: The audio track is silent for its whole duration.
- ✅ expected **audio-loudness / info**: Integrated loudness -70 LUFS, true peak -inf dBTP, LRA 0 LU.

### PASS — `audio-missing`: No audio stream, project requires audio

Missing required audio is an error.

- ✅ expected **audio-presence / error**: No audio stream, but the project requires audio.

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

### PASS — `assets-fixture`: Fixture with one present, one missing and one dynamic staticFile()

Missing assets are errors; dynamic references are flagged for render-time checking.

- ✅ expected **assets / error** (missing-on-purpose.png): Missing asset "qa-fixture/missing-on-purpose.png" referenced in core/qa/__fixtures__/assets/src/FixtureScene.ts:10 (not found in /home/user/mini-animation-studio/core/qa/__fixtures__/assets/public/).
- ✅ expected **assets / info** (dynamic): Dynamic staticFile() reference in core/qa/__fixtures__/assets/src/FixtureScene.ts:11 cannot be verified statically; a render will reveal a missing file.

### PASS — `assets-repo`: Real scan of core/, styles/, projects/, src/

The repository itself references no missing asset (comments are ignored).

- other assets / info: Dynamic staticFile() reference in core/assets/SharedModel.tsx:9 cannot be verified statically; a render will reveal a missing file.

### PASS — `style-thresholds`: Freeze video, Style Pack allows 1.5 s holds (+ one typo key)

Style Pack thresholds change the verdict; unknown keys are reported, not silently ignored.

- ✅ expected **frozen-frames / info** (brief hold below threshold): Brief hold of 0.97 s (29 frames), below the 1.5 s frozen threshold.
- ✅ expected **discontinuity / intentional**: Hard cut at frame 60 (declared).
- ✅ expected **thresholds / warning** (unknown key): Unknown QA threshold key ignored: style:test-slow: frozen.minRunSecs.

### PASS — `project-overrides-style`: Same, but the project tightens it back to 0.5 s

Project overrides win over Style Pack thresholds.

- ✅ expected **frozen-frames / warning**: Picture frozen for 0.97 s (29 frames). If this is a deliberate static shot, declare it in intentional.static.
- ✅ expected **discontinuity / intentional**: Hard cut at frame 60 (declared).
