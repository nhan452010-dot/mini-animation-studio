"""Renders a scene of the REALISTIC style.

    python render.py SCENE.py --preset look --still 0,1.5,4 --out look.png    stills at half size, to judge picture and faces
    python render.py SCENE.py --preset draft --clip draft.mp4                 small, 15 pictures a second, to judge movement
    python render.py SCENE.py --preset final --clip film.mp4 --jobs 2         full size with two processes (about 12 GB on the river)
    python render.py SCENE.py --scale .375 --spp 16 --clip out.mp4            or any size and number of samples

SCENE.py defines `def scene(): ... return Scene(...)`. Finished frames are kept in $REALISTIC_WORK/frames, so a stopped clip continues
where it was. A change in the scene file, in realkit, in what people do and say, in the size or in the samples starts a new set.
Several machines or processes can share a clip: --part 1/3, 2/3, 3/3 render their share; the plain command then joins everything.
--jobs 2 does that on one machine. --minutes 110 stops in time where a command may not run longer; the same command goes on. In clips with people, patches of skin and hair that flash for one picture are taken out on the way (steady.py); the kept frames stay as
rendered."""

import argparse, glob, hashlib, importlib.util, json, os, subprocess, sys, time

# preset -> size, samples, every how manieth picture, heads with samples of their own, quality of the noise filter (6 best, 5 middle)
PRESETS = {"look": (0.5, 12, 1, True, 6), "draft": (0.375, 10, 2, False, 5), "final": (1.0, 8, 1, True, 5)}
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from steady import steady


def load(path):
    spec = importlib.util.spec_from_file_location("scene_file", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.scene()


def fingerprint(path, *more):
    h = hashlib.sha256()
    for f in [path, *sorted(glob.glob(f"{HERE}/realkit/**/*.*", recursive=True))]:
        if f.endswith((".py", ".cpp", ".hpp")):
            h.update(open(f, "rb").read())
    h.update(repr(more).encode())
    return h.hexdigest()[:12]


def encode(frames, W, H, fps, crf, out):
    """Pictures (H, W, 3) uint8 to H.264 in BT.709."""
    source = f"-f rawvideo -pix_fmt rgb24 -s {W}x{H} -framerate {fps} -i -"
    colour = "-pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart"
    size = "-vf scale=out_color_matrix=bt709:out_range=tv"
    command = f"ffmpeg -y -loglevel error {source} {size} -c:v libx264 -crf {crf} -preset slow {colour}".split()
    with subprocess.Popen([*command, out], stdin=subprocess.PIPE) as p:
        for f in frames:
            p.stdin.write(f.tobytes())
    if p.returncode:
        raise RuntimeError(f"ffmpeg stopped with code {p.returncode}")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("scene")
    a.add_argument("--still")
    a.add_argument("--clip")
    a.add_argument("--out", default="still.png")
    a.add_argument("--preset", choices=PRESETS)
    a.add_argument("--scale", type=float)
    a.add_argument("--spp", type=int)
    a.add_argument("--part", default="1/1")
    a.add_argument("--jobs", type=int, default=1)
    a.add_argument("--minutes", type=float, default=1e9)
    a.add_argument("--crf", type=int, default=15)
    a = a.parse_args()
    began = time.time()
    scale, spp, step, heads, quality = PRESETS.get(a.preset, (1.0, 48, 1, True, None))
    a.scale, a.spp = a.scale or scale, a.spp or spp
    if quality:
        os.environ.setdefault("OIDN_QUALITY", str(quality))
    if a.jobs > 1 and a.clip:
        share = [*sys.argv, "--jobs", "1", "--part"]
        jobs = [subprocess.Popen([sys.executable, *share, f"{i + 1}/{a.jobs}"]) for i in range(a.jobs)]
        if any([j.wait() for j in jobs]):
            sys.exit("a process stopped with an error; the pictures so far are kept")
    from PIL import Image
    from realkit.native import WORK

    t0 = time.time()
    s = load(a.scene)
    s.fine_heads = heads
    s.stamp = os.environ.get("REALISTIC_STAMP") or fingerprint(a.scene)
    print(f"scene built in {time.time() - t0:.0f} s", flush=True)
    if a.still:
        ts = [float(v) for v in a.still.split(",")]
        for t in ts:
            t0 = time.time()
            out = a.out if len(ts) == 1 else f"{os.path.splitext(a.out)[0]}_{t:05.2f}{os.path.splitext(a.out)[1]}"
            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
            Image.fromarray(s.picture(t, a.scale, a.spp)).save(out)
            print(f"{out}: {time.time() - t0:.0f} s", flush=True)
    if a.clip:
        n = round(s.seconds * s.fps)
        key = fingerprint(a.scene, a.scale, a.spp, heads, os.environ.get("OIDN_QUALITY"), *(p.signature for p in s.people))
        d = f"{WORK}/frames/{os.path.splitext(os.path.basename(a.scene))[0]}_{key}"
        os.makedirs(d, exist_ok=True)
        part, parts = map(int, a.part.split("/"))
        t0 = time.time()
        done = 0
        every = range(0, n, step)
        mine = every[len(every) * (part - 1) // parts : len(every) * part // parts]  # neighbours: they share the layers of a fixed camera
        for f in mine:
            out = f"{d}/{f:05d}.png"
            if os.path.exists(out):
                continue
            if time.time() - began > 60 * a.minutes:
                break
            Image.fromarray(s.picture(f / s.fps, a.scale, a.spp)).save(out + ".tmp", "PNG", compress_level=1)
            os.replace(out + ".tmp", out)
            done += 1
            if done in (1, 3) or done % 20 == 0:
                print(f"frame {f} ({done} made, {(time.time() - t0) / done:.1f} s each)", flush=True)
        missing = [f for f in every if not os.path.exists(f"{d}/{f:05d}.png")]
        if missing or parts > 1:
            print(f"{len(missing)} frames still missing in all parts; no clip written: the command without --part joins them", flush=True)
            return
        os.makedirs(os.path.dirname(os.path.abspath(a.clip)), exist_ok=True)
        W, H = (int(round(v * a.scale / 2)) * 2 for v in s.size)
        read = lambda i: np.asarray(Image.open(f"{d}/{every[i]:05d}.png").convert("RGB"))
        n, fps = len(every), s.fps / step
        encode(steady(read, n) if s.people else map(read, range(n)), W, H, fps, a.crf, a.clip)
        json.dump(
            dict(
                scene=os.path.basename(a.scene),
                fingerprint=key,
                width=W,
                height=H,
                fps=fps,
                frames=n,
                spp=a.spp,
                seconds_per_frame=round((time.time() - t0) / done, 2) if done else None,
            ),
            open(os.path.splitext(a.clip)[0] + ".json", "w"),
            indent=2,
        )
        print(f"{a.clip}: {n} frames", flush=True)


if __name__ == "__main__":
    main()
