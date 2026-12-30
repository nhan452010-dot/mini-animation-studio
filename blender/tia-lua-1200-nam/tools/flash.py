"""Is the light safe to look at? Counts strong flashes in a rendered film (the rule is in docs/LOOK.md).

    ./tia flash out/film-draft.mp4

A flash is a pair of opposite changes of at least 10 % of full white in relative luminance, on more than a quarter of the picture at once,
where the darker side is below 80 %. More than three of them within one second are not allowed (WCAG 2.3.1; the picture counts as the whole field of view)."""
import subprocess
import sys

import numpy as np

W, H, FPS = 72, 128, 30


def luminance(path: str):
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"scale={W}:{H}:flags=area,fps={FPS}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    while len(raw := p.stdout.read(W * H * 3)) == W * H * 3:
        c = np.frombuffer(raw, np.uint8).reshape(H, W, 3) / 255
        c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        yield c @ [0.2126, 0.7152, 0.0722]


def main() -> int:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    low = high = way = None
    turns = []                                                       # (picture, share of the picture that turned up, down)
    for n, y in enumerate(luminance(sys.argv[1])):
        if low is None:
            low, high, way = y.copy(), y.copy(), np.zeros_like(y)
            continue
        low, high = np.minimum(low, y), np.maximum(high, y)
        up, down = (y - low >= 0.1) & (low < 0.8) & (way <= 0), (high - y >= 0.1) & (y < 0.8) & (way >= 0)
        turns.append((n, up.mean(), down.mean()))
        way = np.where(up, 1, np.where(down, -1, way))
        high, low = np.where(up, y, high), np.where(down, y, low)
        high, low = np.where(way > 0, np.maximum(high, y), high), np.where(way < 0, np.minimum(low, y), low)
    if not turns:
        sys.exit("no pictures")
    t = np.array(turns)
    near = np.ones(3)                                                # changes within three pictures belong together
    up, down = np.convolve(t[:, 1], near, "same"), np.convolve(t[:, 2], near, "same")
    marks = []
    for k in range(len(t)):
        for share, sign in ((up, 1), (down, -1)):
            if share[k] > 0.25 and share[k] == share[max(k - 2, 0):k + 3].max() and (not marks or marks[-1][1] != sign):
                marks.append((t[k, 0] / FPS, sign))
    worst, at = 0, 0.0
    for i, (a, _) in enumerate(marks):
        n = sum(1 for b, _ in marks[i:] if b - a <= 1.0) // 2
        if n > worst:
            worst, at = n, a
    print(f"{len(marks) // 2} strong flashes in {len(t) / FPS:.1f} s; most within one second: {worst} (at {at:.2f} s), allowed: 3")
    return worst > 3


if __name__ == "__main__":
    sys.exit(main())
