# Technical QA report — WARN

- Video: `out/projects/sample-blue-sky/sample-blue-sky-preview.mp4` (Vì sao bầu trời màu xanh? (mẫu thử quy trình))
- Format: 720×1280, 30/1 fps, 702 frames, h264 yuv420p; audio: none
- Created: 2026-12-22T02:27:51.372Z; analysis took 6.4 s
- Style thresholds: test-neutral-base; non-default thresholds: none

> Automated technical QA only. It does not judge art direction, composition or motion quality; those need artistic review.

## Checks

| Check | Result | Summary |
|---|---|---|
| format | PASS | no findings |
| missing-frames | PASS | no findings |
| black-frames | PASS | no findings |
| frozen-frames | WARN | 1 warning, 1 info |
| flicker | PASS | no findings |
| discontinuity | PASS | 1 intentional |
| audio-presence | PASS | no findings |
| audio-silence | SKIPPED | no audio stream |
| audio-clipping | SKIPPED | no audio stream |
| audio-loudness | SKIPPED | no audio stream |
| av-duration | SKIPPED | no audio stream |
| camera | SKIPPED | no camera samples supplied |
| layout-safe-area | PASS | no findings |
| layout-overflow | PASS | no findings |
| assets | PASS | no findings |
| thresholds | PASS | no findings |

## Findings

| Severity | Check | Where | Finding |
|---|---|---|---|
| warning | frozen-frames | f149–201 (00:00:04:29–00:00:06:21) | Picture frozen for 1.77 s (53 frames). If this is a deliberate static shot, declare it in intentional.static. |
| info | frozen-frames | f206–215 (00:00:06:26–00:00:07:05) | Brief hold of 0.33 s (10 frames), below the 0.4 s frozen threshold. |
| intentional | discontinuity | f295 (00:00:09:25) | Hard cut at frame 295 (declared). |

## Measurements

- Mean luma 37.98; mean frame-to-frame change 0.44

## Contact sheet

![contact sheet](contact-sheet.jpg)

## Scene thumbnails

![scenes](scenes.jpg)
