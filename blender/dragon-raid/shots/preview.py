"""Motion preview of the low-resolution dragon layers: python shots/preview.py S09 [--scale .2] [--dir DIR]. Writes <shot>.mp4 and <shot>.png (contact sheet) to /home/user/work/tests/prev."""
import argparse, glob, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from comp import comp as c
from shots import timeline as T

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("shot"); a.add_argument("--scale", type=float, default=.2); a.add_argument("--dir", default="/home/user/work/dragon/preview"); a = a.parse_args(); O = "/home/user/work/tests/prev"; os.makedirs(O, exist_ok=True); fs = sorted(int(os.path.basename(p)[:4]) for p in glob.glob(f"{a.dir}/{a.shot}/*.npz")); step = min(np.diff(fs)); ims = []
    for f in fs:
        F = c.Frame(a.shot, f, a.scale); p = c.PLATE_OF.get(a.shot, "-"); sky = os.path.exists(f"{c.PL}/sky_{a.shot}.json"); F.fb[...] = np.array([.14, .16, .19, 1], np.float32) * (1.6 if a.shot in ("S05", "S06", "S07") else 1)
        if sky: F.plate(f"sky_{a.shot}", dict(sky=1.0), drift=(9 * F.t, -3 * F.t)); F.zb[:] = 1e6
        if a.shot in ("S05", "S07"): F.dragon(f"{a.dir}/{a.shot}/{f:04d}.npz")
        if os.path.exists(f"{c.PL}/{p}.json"):
            G, z, pc, m = c.load_plate(p); F.plate(p, {k: dict(sun=F.ksun, sky=F.ksky).get(k, .25) for k in G if k != "maw"}, over=True)
            if p in ("P4", "P7"): F.barley(c.field(a.shot, f, F.frames), dict(S05=41.35, S07=21.9)[a.shot])
        if a.shot not in ("S05", "S07"): F.zb[:] = 1e6; F.dragon(f"{a.dir}/{a.shot}/{f:04d}.npz")
        if a.shot == "S06": F.zb[:] = 1e6; F.barley(c.field("S06", f, F.frames), 38.10, growth=0, cut=.018)
        ims.append(F.finish())
    e = c.subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ims[0].shape[1]}x{ims[0].shape[0]}", "-r", str(T.FPS / step), "-i", "-", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", f"{O}/{a.shot}.mp4"], stdin=c.subprocess.PIPE); [e.stdin.write(i.tobytes()) for i in ims]; e.stdin.close(); e.wait(); k = np.linspace(0, len(ims) - 1, min(12, len(ims))).astype(int); R = [np.concatenate([ims[i] for i in k[j:j + 6]], 1) for j in range(0, len(k), 6)]; from PIL import Image; Image.fromarray(np.concatenate([r for r in R if r.shape == R[0].shape], 0)).save(f"{O}/{a.shot}.png"); print(a.shot, len(ims), "frames, step", step, "shown", [fs[i] for i in k])
