"""The motion draft: rendered clips, drawn effects that follow what moves, subtitles, sound.

python film.py CLIPS MARKS mix.wav OUT.mp4               # from a copy of styles/realistic/blender
python film.py CLIPS MARKS look OUT.jpg 5:3.9,4.1 9:1.6  # only some pictures, side by side; CLIPS may hold stills SHOT__03.90.png
CLIPS holds SHOT.mp4 from render.py, MARKS the SHOT.json that board.py writes (RACE_MARKS), in pixels of a picture 540 x 960."""

import glob
import json
import math
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
import cv2
import numpy as np
from PIL import Image, ImageDraw
from fx import CYAN, INK, PINK, PURPLE, RED, WHITE, YELLOW, Sheet, impact
from realkit import signs
from timing import BEAT, END, FREEZE, HOOK, LINES, SHOTS, length

FPS, W = 60, int(os.environ.get("FILM_WIDTH", "720"))  # 1080 for the sharp film
H = W * 16 // 9
K = W / 540
COLOUR = dict(MC=(255, 255, 255), Tâm=(120, 225, 255), Ngoại=(255, 225, 70), Bảy=(255, 150, 90), Loa=(255, 120, 180))
COLOUR["Chú Ba"] = (160, 240, 120)
PUNCH = ("3c", "5", "9", "10")  # the picture swells with the kick, and a light drawing lies on the cut
SHORTS = 1.70, 3.20  # of shot 9: they lie over his face
LATER = {"9b": SHORTS[1], "10b": 2.4, "0": -HOOK}  # shot 0 is a piece of shot 6


class Places:
    """Where the moving things are in the picture at second a."""

    def __init__(self, folder, shot):
        f = f"{folder}/{shot}.json"
        self.rows = json.load(open(f)) if os.path.exists(f) else {}

    def __call__(self, name, a):
        """x, y, metres from the camera; None if it is behind the camera or far outside the picture."""
        rows = self.rows.get(name)
        if not rows:
            return None
        q = min(max(a * self.rows.get("fps", 30), 0), len(rows) - 1)
        i = min(int(q), len(rows) - 2)
        p, r = np.array(rows[i]), np.array(rows[i + 1])
        v = p + (r - p) * (q - i)
        return v if v[2] > 0.4 and -250 < v[0] < 790 and -250 < v[1] < 1210 else None


def streaks(s, a, *how, **more):
    """Lines of motion that rush by: others in other places six times a second."""
    calls = s.calls
    s.calls += 40 * (1 + int(a * 6))
    s.dashes(*how, **more)
    s.calls = calls + 1


def blows(s, *seconds):
    """Splinters from below at every blow of the small waves."""
    for t0 in seconds:
        s.at(t0, t0 + 0.2).rush((280, 500), 18, (370, 500), (WHITE, CYAN, WHITE), (4, 13), (20, 160))


# ---------------------------------------------------------------- the drawings of each shot: s the sheet, a second in the shot, m the places
def f3a(s, a, m):
    s.at(0.0).shock((262, 385), 105, 160, (185, 300), 7, WHITE, 11)
    s.at(0.0).word("!!!", (105, 330), 120, RED, -14, second=YELLOW)


def f3b(s, a, m):
    h = m("head", a)  # up to 2.97 the engine is over her head, then it stands on the stern
    s.at(1.2, 2.97).rush((250, 250), 34, (290, 420), (WHITE, YELLOW, YELLOW), (5, 22), (150, 390))
    s.at(1.2, 2.97).shock((250, 250), 175, 235, (175, 365), 13, PURPLE, 13)
    s.at(1.6, 2.97).bolt((70, 270), 72, 16).at(2.0, 2.97).bolt((470, 235), 76, -14, CYAN).at(1.2, 2.97).embers((250, 290), 250, 22)
    s.at(1.2, 2.97).word("HÂY DA!", (282, 90), 94, YELLOW, -6, plate=RED)
    if h is not None:
        root = h[:2] + [0, -4]
        s.at(1.6).eyes(root, root + [-98, -22], 44)
        s.at(1.6, 2.97).drops(root + [-190, -140], 5, (190, 300), (52, 90), (6, 11))


def f3c(s, a, m):
    h = m("hand", a)
    for t0 in (0.06, 0.56, 1.20):  # the three pulls
        if h is not None:
            s.at(t0, t0 + 0.3).shock(h[:2], 40, 74, (150, 330), 5, WHITE, 9)
        if t0 < 1:
            s.at(t0 + 0.12, t0 + 0.42).puff((492, 235), 46 + 40 * (a - t0))
    s.at(0.16, 1.3).word("PẠCH PẠCH", (190, 165), 66, WHITE, -8, second=(120, 120, 130))
    if a < 2.0:
        s.at(1.34).flame((np.interp(a, (1.6, 1.9), (440, 440)), np.interp(a, (1.6, 1.9), (250, 180))), 66, 200, 40)
    s.at(1.6).rush((250, 520), 26, (350, 470), (WHITE, WHITE, YELLOW), (5, 18), (180, 360))
    s.at(1.6).word("BRỪMMM!", (228, 160), 88, YELLOW, -10, grow=0.05, plate=RED)


def f4(s, a, m):
    f = m("face", a)
    if f is not None and a < 2.4:
        s.at(0.4, 1.9).word("?", f[:2] + [98, -120], 120, YELLOW, 10)
    s.at(4.4).rush((275, 420), 30, (330, 470), (WHITE, WHITE, YELLOW), (4, 15))


def f5(s, a, m):
    f = m("face", a)
    if a < 3.7:
        streaks(s, a, (640, 900), n=7, slope=0.24)
        if f is not None and f[0] < 540:
            s.at(1.2, 2.1).word("!?", f[:2] + [-105, -90], 84, WHITE, -12, second=RED)
    else:
        s.at(3.7).rush((275, 420), 30, (330, 470), (WHITE, WHITE, YELLOW), (4, 15))
        s.at(3.8).word("VÚT!", (285, 215), 124, YELLOW, -10, grow=0.08, plate=RED)


def f6(s, a, m):
    """The take: few drawings, so that the flight itself is seen. They follow what moves in every picture."""
    pipe, face, hers, tip = (m(k, a) for k in ("pipe", "face", "hers", "tip"))
    size = lambda q, near, most=2.2: min(near / q[2], most)
    if not s.opening:
        s.at(0.0, 1.0).word("RỒ RỒ RỒ!", (270, 180), 74, YELLOW, -9, grow=0.05, plate=RED)
    s.at(1.35, 2.0).rush((270, 430), 30, (330, 470), (WHITE, WHITE, YELLOW), (5, 18)).at(1.5, 2.15).word("VÚÚÚT!", (285, 205), 108, YELLOW, -10, grow=0.10, plate=RED)
    if pipe is not None and 2.12 < a < 2.6:
        z = size(pipe, 3.0, 1.6)
        s.flame(pipe[:2] - [0, 10 * z], 100, 120 * z, 34 * z)
    if 2.84 <= a < 3.05:  # off the water
        s.at(2.84).rush((270, 420), 30, (300, 440), (WHITE, CYAN, WHITE), (4, 16))
    if face is not None and 3.2 <= a < 5.0:  # nothing but his scream in the slow air
        z = size(face, 4.2, 1.4)
        s.at(3.25).shock(face[:2] - [0, 22 * z], 62 * z, 88 * z, (195, 345), 6, YELLOW, 8 * z)
        s.at(3.45).drops(face[:2] - [0, 20 * z], 5, (200, 340), (95 * z, 140 * z), (6, 11))
        s.at(3.5).word("Á Á Á Á!", (285, 215), 66 + 20 * (a - 3.5), WHITE, -7, second=RED)
    if hers is not None and 3.95 <= a < 5.0:  # she wears the crown
        z = size(hers, 8.3, 1.2)
        s.at(3.95).crown(hers[:2] - [0, 46 * z], 21 * z, YELLOW)
    if 5.2 <= a < 5.75:
        if face is not None and hers is not None and a < 5.6:
            u = np.linspace(-0.2, 0.9, 5)[:, None]
            s.at(5.2).splash(face[:2] + (hers[:2] - face[:2]) * u + [0, 130], 105, CYAN, 9, 0.2)
        s.at(5.2).rush((270, 500), 30, (320, 460), (WHITE, YELLOW, RED), (6, 22)).word("ẦMMM!", (270, 225), 98, YELLOW, -7, grow=0.12, plate=RED)
    s.at(6.72, 7.22).rush((290, 560), 34, (300, 470), (WHITE, WHITE, CYAN), (4, 15))
    if tip is not None and 7.5 <= a < 8.25:
        s.at(7.5).shock(tip[:2], 34, 56, (180, 360), 6, YELLOW, 8)
    blows(s, 7.365, 7.925)
    s.at(8.0).word("KÉÉÉT!", (285, 175), 104, YELLOW, 8, grow=0.06, plate=RED)
    s.at(8.35).rush((275, 470), 26, (360, 480), (WHITE, YELLOW, WHITE), (4, 14))


def f8(s, a, m):
    f = m("face", a)
    s.at(4.0).rush((275, 640), 26, (380, 480), (WHITE, WHITE, YELLOW), (4, 14))
    if f is not None and 2.9 < a < 4.2:
        z = min(3 / f[2], 2)
        s.at(3.0).shock(f[:2] - [0, 18 * z], 66 * z, 92 * z, (190, 350), 6, WHITE, 9)
    s.at(3.6).word("HÚ HỒN!", (270, 560), 92, YELLOW, -8, plate=RED)


def f9(s, a, m):
    s.rush((270, 410), 34, (300, 430), (WHITE, YELLOW, PINK), (5, 20))
    q = m("shorts", a)
    if q is not None:
        z = min(6 / q[2], 2.5)
        s.at(0.8, 1.55).shock(q[:2] + [0, 20], 45 * z, 66 * z, (0, 360), 8, PINK, 8)


def f9b(s, a, m):
    s.at(0.25).rush((270, 440), 34, (300, 430), (WHITE, YELLOW, PINK), (5, 20))


def f10(s, a, m):
    s.at(0.0, 1.3).rush((275, 420), 26, (380, 500), (WHITE, YELLOW, CYAN), (4, 14))
    blows(s, 1.32, 1.94)
    s.at(0.8).star((70, 200), 38, YELLOW).at(1.0).star((478, 330), 30, PINK, 0.4).at(1.2).star((60, 440), 22, CYAN, 0.2)
    s.at(0.8).word("HẠNG NHẤT!", (272, 545), 78, YELLOW, -4, plate=RED)


def f10b(s, a, m):
    s.rush((270, 440), 22, (420, 520), (WHITE, YELLOW, PURPLE), (5, 16), (180, 360))
    s.flame((np.interp(a, (0, 2.4), (418, 418)), 200), 84, 130, 30)


def f11(s, a, m):
    for i in range(3):  # the silence
        if 0.4 + 0.35 * i <= a < 1.7:
            s.dot((196 + 46 * i, 215), 17, INK).dot((196 + 46 * i, 215), 11, WHITE)
    if a >= 2.55:  # the plug lies on the table
        u = np.linspace(0, 2 * np.pi * min((a - 2.5) / 0.25, 1.08), 24)
        s.brush(np.stack([345 + 34 * np.cos(u - 1), 621 + 21 * np.sin(u - 1)], 1), 7, RED, 3, dry=0.2, taper=(0.05, 0.1))
    if a >= 2.75:  # an arrow that taps on it
        tip = np.array([394, 642]) + 9 * abs(math.sin((a - 2.75) * 9)) * np.array([0.72, 0.69])
        P = np.array([(0, 0), (46, -26), (46, -11), (128, -15), (128, 15), (46, 11), (46, 26)]) @ np.array([[0.72, 0.69], [-0.69, 0.72]])
        s.shape(tip + P, YELLOW, 6)


def f12(s, a, m):
    f = m("face", a)
    if f is not None and a < 1.9:
        s.at(0.8, 1.9).shock(f[:2], 78, 108, (200, 330), 6, WHITE, 8)
    s.at(4.0).drops((162, 296), 1, (335, 345), (62, 70), (20, 22))


FX = {k[1:]: v for k, v in globals().items() if k[0] == "f" and k[1:2].isdigit()}


# ---------------------------------------------------------------- one picture
def subtitle(im, who, text):
    d, f = ImageDraw.Draw(im), signs.font(signs.PLAIN, int(28 * K))
    words = f"{who}: {text}".split()
    lines = [" ".join(words)]
    if d.textlength(lines[0], font=f) > 410 * K:  # two lines of about the same length, better cut where a sentence ends
        cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(2, len(words))]
        lines = min(cuts, key=lambda q: max(d.textlength(x, font=f) for x in q) - 70 * K * (q[0][-1] in ".!?,"))
    for i, q in enumerate(lines):
        d.text((W / 2, (768 + 36 * i) * K), q, font=f, fill=COLOUR[who], anchor="mm", stroke_width=int(4 * K), stroke_fill=INK)
    return im


def under_shorts(last, a, boil):
    """What Tâm sees while the shorts lie over his face: cloth against the light, near and moving with his breath."""
    z = 2.55 + 0.07 * math.sin(a * 9)
    M = cv2.getRotationMatrix2D((W * 0.765, H * 0.69), 4 * math.sin(a * 6.3), z)  # one leg of the shorts, no gap
    M[:, 2] += [6 * K * math.sin(a * 13) - 0.265 * W, 9 * K * math.sin(a * 8 + 1) - 0.19 * H]
    im = cv2.GaussianBlur(cv2.warpAffine(np.asarray(last), M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT), (0, 0), 1.6 * K)
    s = Sheet(Image.fromarray((im * 0.62).astype(np.uint8)), boil, 1, t=a)
    if a < SHORTS[0] + 0.75:
        return s.at(SHORTS[0]).word("BỘP!", (270, 420), 150, YELLOW, -9, plate=RED).finish()
    return s.at(SHORTS[0] + 0.75).spiral((270, 330), 80, WHITE, 2.6, 9).finish()


def standstill(im, w):
    """Shot 8 while time stands still: the colours pale, the edges sink into shade. w: how much, 0 to 1."""
    x = np.asarray(im).astype(np.float32)
    grey = x @ np.float32([0.299, 0.587, 0.114])
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    shade = 1 - 0.42 * w * np.clip(np.hypot((xx / W - 0.5) * 1.5, (yy / H - 0.42) * 1.25) - 0.35, 0, 1) ** 1.3 * 1.6
    x += (grey[..., None] * np.float32([0.96, 1.0, 1.05]) - x) * 0.42 * w
    return Image.fromarray(np.clip(x * shade[..., None], 0, 255).astype(np.uint8))


def drawing(shot, part, a, pic, places):
    """The finished picture of second a of a shot. part: the scene file it comes from."""
    t = dict(SHOTS)[shot] + a
    pic = pic.convert("RGB").resize((W, H), Image.LANCZOS)
    boil = int(t * 12 + 1e-6)
    if shot == "8":
        p, q, r, z = FREEZE
        w = float(np.clip((a - p) / (q - p), 0, 1) * np.clip((z - a) / (z - r), 0, 1))
        pic = standstill(pic, w * w * (3 - 2 * w)) if w > 0 else pic
    if shot == "3b" and 2.80 <= a < 2.97:
        h = places("head", a)
        root = h[:2] + [0, -4]
        im = Sheet(impact(pic, (250, 250), boil=boil, negative=a > 2.87), boil, 1).eyes(root, root + [-98, -22], 44).finish()
    elif shot == "9" and 1.56 <= a < SHORTS[0]:
        im = impact(pic, (270, 430), boil=boil, negative=a > 1.63)
    elif shot == "9" and SHORTS[0] <= a < SHORTS[1] + 0.05:
        im = under_shorts(pic, a, boil)
    elif shot in "06" and 5.2 <= a - LATER.get(shot, 0) + 1e-6 < 5.2 + 5 / 60:  # the hull hits the water
        im = impact(pic, (290, 520), boil=boil, negative=a - LATER.get(shot, 0) > 5.2 + 2.5 / 60)
    elif part in FX:
        s = Sheet(pic, boil, 1)
        s.t, s.opening = a - LATER.get(shot if shot == "0" else part, 0), shot == "0"  # the second half of a shot counts from its own start
        FX[part](s, s.t, places)
        im = s.finish()
    else:
        im = pic
    if shot in PUNCH and not (shot == "9" and 1.5 <= a < SHORTS[1]):
        z = 1.004 + math.exp(-((t / BEAT) % 1) * 3.5) * 0.018
        M = cv2.getRotationMatrix2D((W / 2, H * 0.45), 0, z)
        im = Image.fromarray(cv2.warpAffine(np.asarray(im), M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT))
    if a < 0.05 and shot in ("3a", "3c", "5", "6", "9", "10") and not os.environ.get("ONLY"):
        im = Image.blend(im, Image.new("RGB", (W, H), WHITE), 0.5)
    for p, q, who, text in LINES:
        if p <= t < q + 0.08 and not (os.environ.get("ONLY") and p < dict(SHOTS)[shot]):
            im = subtitle(im, who, text)
    return im


def part_of(shot, a):
    """The scene file that shows second a of a shot, and the second in it. Under the shorts the last picture of shot 9 stays."""
    if shot == "9" and a >= 1.66:
        return ("9b", a - SHORTS[1]) if a >= SHORTS[1] - 1e-6 else ("9", 1.62)
    if shot == "0":
        return "6", a + HOOK
    return ("10b", a - 2.4) if shot == "10" and a >= 2.4 - 1e-6 else (shot, a)


def read(folder, part, second):
    """One picture of a clip. The reader stays open: the pictures are asked for one after the other."""
    f = f"{folder}/{part}.mp4"
    if os.path.exists(f):
        if OPEN.get("file") != f:
            v = cv2.VideoCapture(f)
            OPEN.update(file=f, video=v, at=-1, rate=v.get(cv2.CAP_PROP_FPS), n=int(v.get(cv2.CAP_PROP_FRAME_COUNT)), last=None)
        v, i = OPEN["video"], min(int(second * OPEN["rate"] + 0.01), OPEN["n"] - 1)
        if not OPEN["at"] <= i <= OPEN["at"] + 90 or OPEN["last"] is None and i == OPEN["at"]:
            v.set(cv2.CAP_PROP_POS_FRAMES, i)
            OPEN["at"] = i - 1
        while OPEN["at"] < i:
            good, row = v.read()
            if not good:
                raise RuntimeError(f"{f}: no picture {i}")
            OPEN.update(at=OPEN["at"] + 1, last=row[:, :, ::-1])
        return Image.fromarray(np.ascontiguousarray(OPEN["last"]))
    stills = glob.glob(f"{folder}/{part}__*.png")
    return Image.open(min(stills, key=lambda f: abs(float(f.rsplit("__", 1)[1][:-4]) - second)))


OPEN = {}


def one(job):
    clips, marks, shot, a, out = job
    part, second = part_of(shot, a)
    drawing(shot, part, a, read(clips, part, second), Places(marks, part)).save(out, quality=95)
    return out


def main(clips, marks, sound, out, *want):
    only = os.environ.get("ONLY")  # one shot alone, with its piece of the sound
    cv2.setNumThreads(1)
    folder = os.path.splitext(out)[0] + "-pictures"
    os.makedirs(folder, exist_ok=True)
    if sound == "look":
        jobs = [(clips, marks, w.split(":")[0], float(a), f"{folder}/{w.split(':')[0]}_{float(a):05.2f}.jpg") for w in want for a in w.split(":")[1].split(",")]
    else:
        jobs = []
        for i in range(round(END * FPS)):
            shot, t0 = [q for q in SHOTS if q[1] <= i / FPS + 1e-6][-1]
            if only and shot != only:
                continue
            jobs.append((clips, marks, shot, max(0.0, min(i / FPS - t0, length(shot))), f"{folder}/{len(jobs):05d}.jpg"))
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "4"))) as pool:
        files = list(pool.map(one, jobs, chunksize=1 if sound == "look" else 12))
    if sound == "look":
        ims = [Image.open(f).resize((W // 2, H // 2)) for f in files]
        n = 7
        sheet = Image.new("RGB", (n * (W // 2 + 4), -(-len(ims) // n) * (H // 2 + 4)))
        for i, im in enumerate(ims):
            sheet.paste(im, (i % n * (W // 2 + 4), i // n * (H // 2 + 4)))
        return sheet.save(out, quality=88)
    start = str(dict(SHOTS)[only]) if only else "0"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{folder}/%05d.jpg", "-ss", start, "-i", sound, "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "192k", "-t", str(length(only) if only else END), "-movflags", "+faststart", out], check=True)  # fmt: skip


if __name__ == "__main__":
    main(*sys.argv[1:])
