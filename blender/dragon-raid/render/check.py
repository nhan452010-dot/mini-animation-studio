"""Look for faults in the finished full-size pieces of one shot. Usage: python check.py SHOT [every=15] [folder] [--out strip.jpg]
Compares the pictures with the length of the shot in shots/timeline.py (exit code 1 when some are missing), prints the strongest single-picture flashes (measured per 80 px tile, so a small patch that lights up for one picture counts too) and saves a strip with every n-th picture."""
import argparse, glob, os, sys
import cv2
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shots import timeline as T

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("shot", choices=T.SHOTS); a.add_argument("every", type=int, nargs="?", default=15); a.add_argument("folder", nargs="?", default="/mnt/project-files/dragon-raid/farm/final"); a.add_argument("--out"); a = a.parse_args()
start, end = T.SHOTS[a.shot]; total = round((min(end, T.BLACK) - start) * T.FPS)      # the black end of the film is added by assemble_final.py
pieces = sorted(glob.glob(f"{a.folder}/{a.shot}_*.mp4")); last = []; flashes = []; strip = []; due = 0; gaps = []
for p in pieces:
    f = int(os.path.splitext(p)[0][-4:]); film = cv2.VideoCapture(p)
    if f != due: gaps.append((due, f)); last = []
    while True:
        ok, im = film.read()
        if not ok: break
        last.append(cv2.resize(cv2.resize(im, (144, 256), interpolation=cv2.INTER_AREA).astype(np.float32), (18, 32), interpolation=cv2.INTER_AREA))
        if len(last) == 3:      # a flash: the middle picture differs from both neighbours while these two agree
            x, y, z = last; r = np.minimum(np.abs(y - x).mean(2), np.abs(z - y).mean(2)) - np.abs(z - x).mean(2); q = np.unravel_index(r.argmax(), r.shape); flashes.append((float(r.max()), f - 1, int(q[1] * 80), int(q[0] * 80))); last.pop(0)
        if f % a.every == 0: v = cv2.resize(im, (270, 480), interpolation=cv2.INTER_AREA); cv2.putText(v, f"{a.shot} {f}", (5, 18), 0, .55, (255, 255, 255), 1); strip.append(v)
        f += 1
    due = f
if due != total: gaps.append((due, total))
print(f"{a.shot}: {len(pieces)} pieces, {total} pictures expected,", "none missing" if not gaps else "FAULTY: " + ", ".join(f"{i} to {j - 1} missing" if j > i else f"{j} to {i - 1} too many" for i, j in gaps)); print("strongest flashes (strength 0-255, picture, x, y):", [(round(s, 1), f, x, y) for s, f, x, y in sorted(flashes)[::-1][:8]])
if a.out and strip: strip += [np.zeros_like(strip[0])] * (-len(strip) % 7); cv2.imwrite(a.out, np.vstack([np.hstack(strip[i:i + 7]) for i in range(0, len(strip), 7)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
sys.exit(bool(gaps))
