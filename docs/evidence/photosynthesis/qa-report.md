# Technical QA report — PASS

- Video: `out/stage1/leaf.mp4` (Leaf camera study — intentional landing hold)
- Format: 720×1280, 30/1 fps, 120 frames, h264 yuv420p; audio: none
- Created: 2026-12-22T06:53:23.098Z; analysis took 1.9 s
- Style thresholds: celestial; non-default thresholds: none

> Automated technical QA only. It does not judge art direction, composition or motion quality; those need artistic review.

## Checks

| Check | Result | Summary |
|---|---|---|
| format | PASS | no findings |
| missing-frames | PASS | no findings |
| black-frames | PASS | no findings |
| frozen-frames | PASS | 1 intentional |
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
| intentional | frozen-frames | f108–119 (00:00:03:18–00:00:03:29) | Static for 0.4 s (declared intentional static shot). |

## Measurements

- Mean luma 148.1; mean frame-to-frame change 5.2

## Contact sheet

![contact sheet](contact-sheet.jpg)
