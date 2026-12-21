# Render verification

Overall: PASS

| Check | Result | Detail |
|---|---|---|
| still-determinism-f0 | PASS | pixel-identical across two browser launches |
| still-determinism-f45 | PASS | pixel-identical across two browser launches |
| still-determinism-f120 | PASS | pixel-identical across two browser launches |
| frame-completeness-c1 | PASS | 60/60 frame codes decoded in order, min contrast margin 126 |
| frame-completeness-c2 | PASS | 60/60 frame codes decoded in order, min contrast margin 126 |
| video-determinism-c1-vs-c2 | PASS | 60/60 decoded frames identical between concurrency 1 and 2 |
| levels-png-capture | PASS | max deviation 0 of 255 across 11 gray steps |
| levels-h264-bt709 | PASS | max deviation 1 of 255 after JPEG capture + H.264 yuv420p (color_space=bt709, range=tv) |
| configurable-format | PASS | 960x540 @ 24/1 (24 frames) from a 1440x2560@30 composition |
