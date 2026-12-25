"""Puts the draft pictures of draft.py together: cuts, zooms, the rewind, words on the picture, subtitles, sound.

    python edit.py --frames frames/ --out nhap.mp4             (whole clip)
    python edit.py --frames film/ --final --out film.mp4       (from final pictures, 1080x1920)
    python edit.py --frames frames/ --still 7.3,21.7 --out look/

Reads timing.json and mix.wav of the sound mix from $TREO_AUDIO, fonts from $TREO_FONTS."""

import argparse
import json
import math
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

AUDIO = os.environ.get("TREO_AUDIO", os.path.expanduser("~/treo/audio"))
FONTS = os.environ.get("TREO_FONTS", os.path.expanduser("~/fonts"))
TIMING = json.load(open(f"{AUDIO}/timing.json", encoding="utf8"))
W, H, FPS = 720, 1280, 30
S, RATE, FINAL = 1.0, 15, False  # size of lettering against 720 x 1280; pictures a second in the folder; see main()
YELLOW, INK, RED = "#ffe14a", "#14181f", "#ff4b3e"
COLOUR = dict(mc=YELLOW, tam="#ffffff", ut="#7df0df", ba="#ffb877", tu="#efb0ff", bay="#a5cfff", ngoai="#ffb3c4")

CUTS = [0, 1.95, 4.267, 4.95, 8.5, 9.70, 10.44, 11.1, 14.70, 16.0, 16.72, 18.2, 20.1, 21.80, 24.15, 26.267, 27.25, 29.76, 31.86, 36.267, 39.05,
        41.12, 44.87, 46.65, 47.467, 48.95, 50.13, 51.233, 53.10, 54.90, 57.52, 58.333, 62.133]  # fmt: skip
REWIND = (4.267, 4.95)

# second, until, how much, where (share of width and height)
ZOOMS = [
    (1.95, 4.267, 1.14, (0.46, 0.62)),
    (7.746, 8.5, 1.10, (0.55, 0.60)),
    (13.35, 14.70, 1.12, (0.25, 0.55)),
    (16.761, 18.2, 1.25, (0.33, 0.44)),
    (21.80, 21.958, 1.12, (0.60, 0.38)),
    (21.958, 23.099, 1.30, (0.60, 0.38)),
    (23.099, 23.647, 1.48, (0.60, 0.38)),
    (23.647, 24.15, 1.75, (0.60, 0.38)),
    (28.012, 29.76, 1.22, (0.52, 0.45)),
    (45.60, 46.65, 1.18, (0.45, 0.35)),
    (47.016, 47.467, 1.25, (0.70, 0.45)),
    (54.05, 54.90, 1.75, (0.95, 0.27)),
    (56.45, 57.52, 1.22, (0.50, 0.35)),
    (61.35, 62.133, 1.12, (0.47, 0.68)),
]
# from, until, words, height on the picture, size, colour
WORDS = [
    (5.95, 7.10, "TÂM, 25 TUỔI", 0.17, 84, YELLOW),
    (7.172, 8.45, "KINH NGHIỆM:\n3 NĂM LÀM LỐP", 0.17, 84, YELLOW),
    (9.744, 10.44, "TREO KHÓM\n= BÁN KHÓM", 0.56, 104, YELLOW),
    (10.477, 11.1, "TREO BÍ\n= BÁN BÍ", 0.56, 104, YELLOW),
    (16.761, 18.15, "CHƯA GIẶT", 0.16, 130, RED),
    (36.084, 37.45, "ĐÃ CHỐT\n1 CHIẾC GHE", 0.17, 104, YELLOW),
    (46.716, 47.467, "cạp.", 0.20, 70, "#ffffff"),
    (55.0, 55.52, "( tiếng dế )", 0.17, 54, "#ffffff"),
]
LOW = 0.735  # of the subtitles; TikTok's own words cover what is below 0.8
HIGH_SUBS = [(1.95, 4.267), (8.5, 9.70), (47.467, 51.233), (58.333, 62.133)]  # the price sign is where they would be


def font(name, size, cache={}):
    if (name, size) not in cache:
        cache[name, size] = ImageFont.truetype(f"{FONTS}/{name}.ttf", size)
    return cache[name, size]


def ease(a, b, t):
    x = min(max((t - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def pop(u):
    """Size of something that jumps onto the picture u seconds ago."""
    return 1 + 0.35 * math.exp(-u / 0.05) * math.cos(u * 38) if u > 0 else 1.35


def chunks():
    """A few words at a time, with the second of each word: up to a comma or full stop, long phrases in even parts."""
    out = []
    for line in TIMING["lines"]:
        who, phrase = line["id"].split("-")[-1], []
        for q in line["words"]:
            phrase.append((q["text"], line["start"] + q["start"], line["start"] + q["end"]))
            if q["text"][-1] in ".?!,:" or q is line["words"][-1]:
                long_ = sum(len(w[0]) + 1 for w in phrase)
                parts, room = [[]], long_ / math.ceil(long_ / 23)
                for w in phrase:
                    if sum(len(v[0]) + 1 for v in parts[-1]) + len(w[0]) / 2 > room:
                        parts.append([])
                    parts[-1].append(w)
                out += [[who, p] for p in parts]
                phrase = []
    for a, b in zip(out, out[1:] + [None]):
        last = a[1][-1][2]
        end = min([last + 0.25, *(c for c in CUTS if c >= last - 0.05)])  # not into the next shot
        a.append(min(end, b[1][0][1] - 0.03) if b else end)
    return out


def source(folder, t):
    """The draft picture of second t; its number counts RATE a second through the clip."""
    a, b = next((a, b) for a, b in zip(CUTS, CUTS[1:]) if a <= t + 1e-6 < b or b == CUTS[-1])
    f = min(max(int(t * RATE + 1e-4), round(a * RATE)), round(b * RATE) - 1)
    for k in range(40):  # while a shot is not finished, its last picture stands in
        if os.path.exists(p := f"{folder}/{f - k:05d}.png"):
            im = Image.open(p).convert("RGB")
            return im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)
    return Image.new("RGB", (W, H), "#556")


def zoomed(im, k, c, shift=(0, 0)):
    w, h = W / k, H / k
    x = min(max(c[0] * W * (1 - 1 / k) + S * shift[0], 0), W - w)
    y = min(max(c[1] * H * (1 - 1 / k) + S * shift[1], 0), H - h)
    return im.resize((W, H), Image.BICUBIC, (x, y, x + w, y + h))


def tape(im, t):
    """Old video cassette, winding back."""
    rng, n = np.random.default_rng(int(t * FPS)), round(3 * S)
    a = np.asarray(im).copy()
    for _ in range(5):
        y, h = rng.integers(0, int(H - 90 * S)), rng.integers(int(12 * S), int(90 * S))
        a[y : y + h] = np.roll(a[y : y + h], int(rng.integers(-90, 90) * S), 1)
        a[y : y + n] = 235
    a[..., 0], a[..., 2] = np.roll(a[..., 0], 3 * n, 1), np.roll(a[..., 2], -3 * n, 1)
    a[(np.arange(H) / S).astype(int) % 4 == 0] = a[(np.arange(H) / S).astype(int) % 4 == 0] * 0.72
    im = ImageEnhance.Color(Image.fromarray(a)).enhance(0.6)
    d = ImageDraw.Draw(im)
    for x in (250, 340):
        d.polygon([(S * (x + 86), S * 560), (S * (x + 86), S * 700), (S * x, S * 630)], fill="white", outline=INK)
    label(im, "10 PHÚT TRƯỚC", 0.62, 74, "#ffffff", 1)
    return im


def label(im, text, y, size, fill, k, tilt=-3):
    rows = text.split("\n")
    name = "Bangers-Regular" if size > 72 else "BeVietnamPro-Black"
    size = int(size * S)
    while max(font(name, size).getlength(q) for q in rows) > W - 90 * S:
        size -= 2
    f, step = font(name, size), int(size * 1.28)  # room for the two marks of letters like Ố
    edge = round(30 * S + 0.3 * size)
    pad = Image.new("RGBA", (W, step * len(rows) + 2 * edge))
    d = ImageDraw.Draw(pad)
    for i, q in enumerate(rows):
        d.text((W / 2, edge + step * (i + 0.5)), q, font=f, fill=fill, anchor="mm", stroke_width=round(8 * S), stroke_fill=INK)
    pad = pad.rotate(tilt, Image.BICUBIC, expand=True)
    pad = pad.resize((max(int(pad.width * k * 0.95), 1), max(int(pad.height * k * 0.95), 1)), Image.BICUBIC)
    im.paste(pad, (int(W / 2 - pad.width / 2), int(y * H - pad.height / 2)), pad)


def subtitle(im, who, words, t, y):
    # TikTok puts its buttons over the right 130 of 1080 pixels at this height, so no line reaches them
    f = font("BeVietnamPro-Black", int(56 * S))
    d = ImageDraw.Draw(im)
    gap = 1.5 * f.getlength(" ")
    wide = [f.getlength(q[0]) for q in words]
    k = min(1, (W - 176 * S) / (sum(wide) + gap * (len(words) - 1)))
    if k < 1:
        f = font("BeVietnamPro-Black", int(56 * S * k))
        gap, wide = 1.5 * f.getlength(" "), [f.getlength(q[0]) for q in words]
    x = W / 2 - (sum(wide) + gap * (len(words) - 1)) / 2
    for (text, a, b), w in zip(words, wide):
        hot = a <= t < max(b, a + 0.12)
        g = font("BeVietnamPro-Black", int(f.size * (1.08 if hot else 1)))
        d.text(
            (x + w / 2, y * H - (5 * S if hot else 0)),
            text,
            font=g,
            fill=COLOUR.get(who, "#ffffff"),
            anchor="mm",
            stroke_width=round(7 * S),
            stroke_fill=INK,
        )
        x += w + gap


def star(d, x, y, r):
    d.polygon([(x, y - r), (x + r * 0.16, y - r * 0.16), (x + r, y), (x + r * 0.16, y + r * 0.16), (x, y + r), (x - r * 0.16, y + r * 0.16), (x - r, y), (x - r * 0.16, y - r * 0.16)], fill="#fff6c8")  # fmt: skip


def frame(folder, t, subs, vignette):
    if REWIND[0] <= t < REWIND[1]:
        u = (t - REWIND[0]) / (REWIND[1] - REWIND[0])
        return tape(source(folder, max(4.2 * (1 - u), 0)), t)
    im = source(folder, t)
    a, b = next((a, b) for a, b in zip(CUTS, CUTS[1:]) if a <= t + 1e-6 < b or b == CUTS[-1])
    k, c = 1.012 + 0.03 * (t - a) / (b - a), (0.5, 0.42)  # never quite still
    shift = (0, 0)
    for z0, z1, much, where in ZOOMS:
        if z0 <= t < z1:
            u = t - z0
            k, c = 1.0 + (much - 1) * (ease(0, 0.10, u) + 0.05 * u), where
            shake = 9 * math.exp(-u / 0.07)
            shift = (shake * math.sin(u * 95), shake * math.cos(u * 80))
    im = zoomed(im, k, c, shift)
    grey = ease(23.09, 23.14, t) * 0.55 + ease(23.64, 23.67, t) * 0.40 if t < 24.15 else 0
    if grey:  # his heart stops
        im = ImageEnhance.Color(im).enhance(1 - grey)
    if 41.12 <= t < 44.858:  # a spotlight for the song
        im = Image.composite(im, ImageEnhance.Brightness(im).enhance(0.38), vignette)
    if 26.267 <= t < 28.0:
        d = ImageDraw.Draw(im)
        for i in range(9):
            x, y = (97 * i * 3.7) % 720, 260 + (61 * i * 5.3) % 420
            star(d, S * x, S * y, S * 6 + S * 30 * max(math.sin((t - 26.267) * 6 + i * 1.9), 0))
    for a, b, text, y, size, fill in WORDS:
        if a <= t < b:
            label(im, text, y, size, fill, pop(t - a))
    for who, words, end in subs:
        if words[0][1] - 0.03 <= t < end:
            up = any(a <= t < b for a, b in HIGH_SUBS)
            subtitle(im, who, words, t, 0.235 if up else LOW)
    if not FINAL:
        d = ImageDraw.Draw(im)
        d.text(
            (W - 18, 18), "BẢN NHÁP", font=font("BeVietnamPro-SemiBold", 22), fill="#ffffff", anchor="ra", stroke_width=2, stroke_fill=INK
        )
    return im


def main():
    global W, H, S, RATE, FINAL
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--frames", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--still")
    a.add_argument("--final", action="store_true")
    a = a.parse_args()
    if a.final:
        W, H, S, RATE, FINAL = 1080, 1920, 1.5, 30, True
    subs = chunks()
    y, x = np.mgrid[0:H, 0:W]
    r = np.hypot((x / S - 400) / 400, (y / S - 640) / 700)
    vignette = Image.fromarray((np.clip(1.6 - r * 1.25, 0, 1) * 255).astype(np.uint8))
    if a.still:
        os.makedirs(a.out, exist_ok=True)
        for t in map(float, a.still.split(",")):
            frame(a.frames, t, subs, vignette).save(f"{a.out}/e_{t:06.2f}.png")
        return
    n = TIMING["frames"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += [
        "-i",
        f"{AUDIO}/mix.wav",
        "-vf",  # say which colours the file has: a player that has to guess turns skin and water a little off
        "scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
        "-c:v",
        "libx264",
        "-crf",
        "21" if FINAL else "20",
        "-preset",
        "slow" if FINAL else "medium",  # about 60 MB a minute
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
    ]
    p = subprocess.Popen([*cmd, "-t", f"{n / FPS:.3f}", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    for f in range(n):
        p.stdin.write(frame(a.frames, f / FPS, subs, vignette).tobytes())
    p.stdin.close()
    raise SystemExit(p.wait())


if __name__ == "__main__":
    main()
