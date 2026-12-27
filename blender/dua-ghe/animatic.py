"""Moving storyboard: the stills with their drawn effects on the beat, camera shake, lines as subtitles.

python animatic.py FOLDER_WITH_STILLS mix.wav OUT.mp4       # from a copy of styles/realistic/blender; 12 drawings a second"""

import math
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
import cv2
import numpy as np
from PIL import Image, ImageDraw
from fx import PINK, WHITE, YELLOW, Sheet, impact
from fx_board import EYES, FX
from realkit import signs
from timing import BEAT, END, LINES, SHOTS

FPS, W, H = 12, 540, 960
# where the picture pushes in to, how much larger it gets, how hard it shakes
MOVE = {"1a": ((290, 340), 0.16, 5), "1b": ((250, 480), 0.05, 4), "2": ((300, 480), 0.05, 0), "3a": ((272, 400), 0.22, 0), "3b": ((235, 330), 0.06, 1), "3c": ((330, 470), 0.05, 5),
        "4": ((385, 480), 0.12, 1), "5": ((350, 480), 0.06, 4), "6a": ((330, 520), 0.16, 5), "6b": ((120, 560), -0.10, 6), "7a": ((230, 480), 0.14, 5), "7b": ((252, 385), 0.10, 6),
        "8": ((290, 360), 0.30, 1), "9": ((180, 400), 0.25, 5), "10": ((280, 480), 0.22, 5), "11": ((270, 480), 0.03, 0), "12": ((330, 430), 0.08, 0)}  # fmt: skip
COLOUR = dict(MC=(255, 255, 255), Tâm=(120, 225, 255), Ngoại=(255, 225, 70), Bảy=(255, 150, 90), Loa=(255, 120, 180))
COLOUR["Chú Ba"] = (160, 240, 120)


def subtitle(im, who, text):
    d, f = ImageDraw.Draw(im), signs.font(signs.PLAIN, 27)
    lines = [""]
    for w in f"{who}: {text}".split():
        if d.textlength((lines[-1] + " " + w).strip(), font=f) > 410:
            lines.append("")
        lines[-1] = (lines[-1] + " " + w).strip()
    for i, q in enumerate(lines):
        d.text((W / 2, 768 + 36 * i), q, font=f, fill=COLOUR[who], anchor="mm", stroke_width=4, stroke_fill=(10, 10, 14))
    return im


def drawing(i):
    t = i / FPS
    name, t0 = [(n, a) for n, a in SHOTS if a <= t + 1e-6][-1]
    t1 = min([a for _, a in SHOTS if a > t0] + [END])
    a, u = t - t0, (t - t0) / (t1 - t0)
    pic = Image.open(f"{SRC}/st_{name}.png").convert("RGB").resize((W, H))
    boil = i // 1
    if name == "3b" and 2.80 <= a < 2.97:
        im = Sheet(impact(pic, (235, 290), boil=boil, negative=a > 2.87), boil).eyes(*EYES).finish()
    elif name == "9" and 1.60 <= a < 1.77:
        im = impact(pic, (180, 380), boil=boil, negative=a > 1.67)
    elif name == "9" and 1.77 <= a < 3.2:  # the shorts lie over his face
        z = cv2.getRotationMatrix2D((110, 400), 3 * math.sin(a * 9), 4.4)
        z[:, 2] += [W / 2 - 110, H / 2 - 400]
        im = Image.fromarray((cv2.warpAffine(np.asarray(pic), z, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT) * 0.55).astype(np.uint8))
        s = Sheet(im, boil, t=a)
        im = (s.at(1.77).word("BỘP!", (270, 420), 150, YELLOW, -9) if a < 2.4 else s.spiral((270, 330), 70, WHITE, 2.6, 9)).finish()
    elif name in FX:
        s = Sheet(pic, boil, over=2, t=a if name != "9" or a < 1.77 else 9.0)
        if name == "9" and a >= 3.2:  # past it: only the rush
            s.rush((180, 400), 34, (270, 400), (WHITE, YELLOW, PINK), (6, 22))
        else:
            FX[name](s)
        im = s.finish()
    else:
        im = pic
    if not (name == "9" and 1.6 <= a < 3.2):
        c, push, shake = MOVE[name]
        beat = math.exp(-((t / BEAT) % 1) * 3.5) * 0.018 * (shake > 3)  # the picture jumps with the kick
        z = 1.035 + (push * u if push > 0 else -push * (1 - u)) + beat
        r = np.random.default_rng(i)
        M = cv2.getRotationMatrix2D(c, r.normal(0, 0.10) * shake, z)
        M[:, 2] += r.normal(0, 0.8, 2) * shake
        im = Image.fromarray(cv2.warpAffine(np.asarray(im), M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT))
    if a < 0.07 and name in ("3a", "3c", "5", "6a", "6b", "7a", "7b", "9", "10"):  # one light drawing on the cut
        im = Image.blend(im, Image.new("RGB", (W, H), WHITE), 0.55)
    for p, q, who, text in LINES:
        if p <= t < q:
            im = subtitle(im, who, text)
    im.save(f"{TMP}/{i:04d}.jpg", quality=93)


SRC, SOUND, OUT = sys.argv[1:4]
TMP = os.path.join(SRC, "animatic")
if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    cv2.setNumThreads(1)
    want = range(int(END * FPS))
    if len(sys.argv) > 4:
        want = [int(float(q) * FPS) for q in sys.argv[4].split(",")]
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(drawing, want, chunksize=6 if len(want) > 60 else 1))
    if len(sys.argv) <= 4:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{TMP}/%04d.jpg", "-i", SOUND, "-vf", "scale=720:1280:flags=lanczos,fps=24,format=yuv420p",
                        "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT], check=True)  # fmt: skip
