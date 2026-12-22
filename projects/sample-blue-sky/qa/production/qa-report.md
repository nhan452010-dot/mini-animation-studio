# Technical QA report — PASS

- Video: `out/projects/sample-blue-sky/sample-blue-sky-production.mp4` (Vì sao bầu trời màu xanh? (mẫu thử quy trình))
- Format: 1440×2560, 30/1 fps, 700 frames, h264 yuv420p; audio: aac 48000 Hz
- Created: 2026-12-22T02:35:52.640Z; analysis took 9.4 s
- Style thresholds: test-neutral-base; non-default thresholds: none

> Automated technical QA only. It does not judge art direction, composition or motion quality; those need artistic review.

## Checks

| Check | Result | Summary |
|---|---|---|
| format | PASS | no findings |
| missing-frames | PASS | no findings |
| black-frames | PASS | no findings |
| frozen-frames | PASS | no findings |
| flicker | PASS | no findings |
| discontinuity | PASS | no findings |
| audio-presence | PASS | no findings |
| audio-silence | PASS | 5 intentional |
| audio-clipping | PASS | no findings |
| audio-stereo | PASS | no findings |
| audio-loudness | PASS | 1 info |
| av-duration | PASS | no findings |
| camera | SKIPPED | no camera samples supplied |
| layout-safe-area | PASS | no findings |
| layout-overflow | PASS | no findings |
| assets | PASS | no findings |
| thresholds | PASS | no findings |

## Findings

| Severity | Check | Where | Finding |
|---|---|---|---|
| intentional | audio-silence | 0–0.8 s | Silence for 0.8 s (below -50 dBFS) (declared intentional). |
| intentional | audio-silence | 3.4–4.45 s | Silence for 1.05 s (below -50 dBFS) (declared intentional). |
| intentional | audio-silence | 9.05–10.05 s | Silence for 1 s (below -50 dBFS) (declared intentional). |
| intentional | audio-silence | 16.15–16.9 s | Silence for 0.75 s (below -50 dBFS) (declared intentional). |
| intentional | audio-silence | 21.9–23.34 s | Silence for 1.44 s (below -50 dBFS) (declared intentional). |
| info | audio-loudness | — | Integrated loudness -14.1 LUFS, true peak -1.4 dBTP, LRA 2.7 LU. |

## Measurements

- Mean luma 38.17; mean frame-to-frame change 0.48
- Audio RMS -17.5 dBFS, sample peak 0.85, -14.1 LUFS integrated, true peak -1.4 dBTP

## Contact sheet

![contact sheet](contact-sheet.jpg)

## Audio waveform

Shaded: silence. Red: clipping.

![waveform](waveform.png)
