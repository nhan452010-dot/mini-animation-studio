# Technical QA report — PASS

- Video: `out/motion/sf12.mp4`
- Format: 720×1280, 30/1 fps, 150 frames, h264 yuvj420p; audio: none
- Created: 2026-12-22T03:24:08.670Z; analysis took 1.0 s
- Style thresholds: celestial; non-default thresholds: none

> Automated technical QA only. It does not judge art direction, composition or motion quality; those need artistic review.

## Checks

| Check | Result | Summary |
|---|---|---|
| format | PASS | no findings |
| missing-frames | PASS | no findings |
| black-frames | PASS | no findings |
| frozen-frames | PASS | 2 info |
| flicker | PASS | no findings |
| discontinuity | PASS | no findings |
| audio-presence | PASS | no findings |
| audio-silence | SKIPPED | no audio stream |
| audio-clipping | SKIPPED | no audio stream |
| audio-stereo | SKIPPED | no audio stream |
| audio-loudness | SKIPPED | no audio stream |
| av-duration | SKIPPED | no audio stream |
| camera | SKIPPED | no camera samples supplied |
| layout-safe-area | SKIPPED | no layout measurements supplied |
| layout-overflow | SKIPPED | no layout measurements supplied |
| assets | SKIPPED | no asset scan supplied |
| thresholds | PASS | no findings |

## Findings

| Severity | Check | Where | Finding |
|---|---|---|---|
| info | frozen-frames | f0–7 (00:00:00:00–00:00:00:07) | Brief hold of 0.27 s (8 frames), below the 0.4 s frozen threshold. |
| info | frozen-frames | f24–28 (00:00:00:24–00:00:00:28) | Brief hold of 0.17 s (5 frames), below the 0.4 s frozen threshold. |

## Measurements

- Mean luma 51.99; mean frame-to-frame change 0.73

## Contact sheet

![contact sheet](contact-sheet.jpg)
