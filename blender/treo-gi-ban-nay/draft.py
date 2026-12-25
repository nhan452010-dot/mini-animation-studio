"""Renders the shots of clip.py.

    python draft.py 4b --at 0,.5,1 --out look/     single small pictures
    python draft.py 4b --out frames/               a draft of the shot: small, 15 pictures a second
    python draft.py 4b --out film/ --final         as in the film: 1080x1920, 30 a second, then film/4b.mkv

Pictures that are already there are kept, so a run that was stopped goes on where it was. A draft gives heads no samples of their
own, which saves a third of its time but leaves dots where hair stands against the sky. The noise filter runs at its middle quality. Two
final shots at once need about 12 GB."""

import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("TREO_FPS", "30" if "--final" in sys.argv else "15")
os.environ.setdefault("OIDN_QUALITY", "5")
sys.path[:0] = [os.path.join(HERE, "../../styles/realistic/blender"), HERE]
from PIL import Image


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("shot")
    a.add_argument("--at")
    a.add_argument("--out", default="draft")
    a.add_argument("--scale", type=float, default=0.375)
    a.add_argument("--spp", type=int, default=10)
    a.add_argument("--final", action="store_true")
    a = a.parse_args()
    if a.final:
        a.scale, a.spp = 1.0, 8
    import clip

    t0 = time.time()
    s = clip.make(a.shot)
    if not a.final:
        s._heads = lambda *_: []
    print(f"{a.shot}: built in {time.time() - t0:.0f} s", flush=True)
    os.makedirs(a.out, exist_ok=True)
    first, last = (round(v * clip.FPS) for v in clip.SHOTS[a.shot])  # numbered through the whole clip, so that nothing drifts
    times = (
        [(f"{a.shot}_{float(v):05.2f}", float(v)) for v in a.at.split(",")]
        if a.at
        else [(f"{f:05d}", (f - first) / clip.FPS) for f in range(first, last)]
    )
    for name, t in times:
        out = f"{a.out}/{name}.png"
        if a.at or not os.path.exists(out):
            t0 = time.time()
            Image.fromarray(s.picture(t, a.scale, a.spp)).save(f"{out}.tmp", "PNG", compress_level=1)
            os.replace(f"{out}.tmp", out)
            print(f"{out}: {time.time() - t0:.0f} s", flush=True)
    if a.final and not a.at:  # nearly lossless, a tenth of the size of the pictures
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(clip.FPS), "-start_number", str(first), "-i", f"{a.out}/%05d.png"]
        cmd += [
            "-frames:v",
            str(last - first),
            "-c:v",
            "libx264",
            "-crf",
            "8",
            "-preset",
            "slow",
            "-pix_fmt",
            "yuv444p",
            f"{a.out}/{a.shot}.mkv",
        ]
        subprocess.run(cmd, check=True)
    print(f"{a.shot}: done", flush=True)


if __name__ == "__main__":
    main()
