"""Quick pictures of the shots of clip.py.

    python draft.py 4b --at 0,.5,1 --out look/     single pictures
    python draft.py 4b --out frames/               all of the shot, 15 a second; finished pictures are kept

A draft gives faces no extra samples of their own, which makes it three times as fast as render.py."""

import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("TREO_FPS", "15")
sys.path[:0] = [os.path.join(HERE, "../../styles/realistic/blender"), HERE]
from PIL import Image


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("shot")
    a.add_argument("--at")
    a.add_argument("--out", default="draft")
    a.add_argument("--scale", type=float, default=0.375)
    a.add_argument("--spp", type=int, default=10)
    a.add_argument("--fine", action="store_true", help="faces as in the finished film")
    a = a.parse_args()
    import clip

    t0 = time.time()
    s = clip.make(a.shot)
    if not a.fine:
        s._heads = lambda *_: []
    print(f"{a.shot}: built in {time.time() - t0:.0f} s", flush=True)
    os.makedirs(a.out, exist_ok=True)
    first, last = (round(v * clip.FPS) for v in clip.SHOTS[a.shot])  # numbered through the whole clip, so that nothing drifts
    times = [(f"{a.shot}_{float(v):05.2f}", float(v)) for v in a.at.split(",")] if a.at else [(f"{f:05d}", (f - first) / clip.FPS) for f in range(first, last)]
    for name, t in times:
        out = f"{a.out}/{name}.png"
        if a.at or not os.path.exists(out):
            t0 = time.time()
            Image.fromarray(s.picture(t, a.scale, a.spp)).save(f"{out}.tmp", "PNG")
            os.replace(f"{out}.tmp", out)
            print(f"{out}: {time.time() - t0:.0f} s", flush=True)
    print(f"{a.shot}: done", flush=True)


if __name__ == "__main__":
    main()
