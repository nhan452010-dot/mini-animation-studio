# C6 · Identical endpoint grain

For the look maintainer, please map the print grain and dither seed at exactly 116.0 s to the seed at 0.0 s if byte-identical endpoint stills are required.
At 1920×1080 the independent seeds in `kits/look/api.py` leave a mean difference of 0.18/255. With a common seed, both prints are identical.
C6 keeps the shared print untouched and ends on frame 3479. Playback goes straight to frame 0 and never encodes 3480.
