"""Puts the pictures of short.py together: slow zooms, the words on the picture, the sound of the source and the laugh after it.

    python edit.py frames/ source.mp4 laugh.wav out.mp4            draft, 720x1280, pictures 15 a second
    python edit.py frames/ source.mp4 laugh.wav out.mp4 --final --lids lids.npz    1080x1920, pictures 30 a second
    python edit.py frames/ - - look/ --still 1,8.6,22.8            single pictures

Up to second 23 the sound is that of the source and nothing else. The laugh: "Male Laughter.wav" by Eneasz, freesound.org/s/119459, CC0,
taken from the copy in the ESC-50 collection (3-119459-A-26.wav). Fonts are taken from Google Fonts by things.font()."""

import argparse
import math
import os
import subprocess

import lids
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = os.environ.get("CAM_CUOI_FONTS", os.path.expanduser("~/fonts"))  # Bangers-Regular, BeVietnamPro-Black, BeVietnamPro-SemiBold
SECONDS, FPS, SONG = 26.4, 30, 23.03
LAUGH = 23.02  # second at which the recording of the laugh starts; short.HA is measured from here
W, H, S = 720, 1280, 1.0
LIDS = None
YELLOW, WHITE, INK, RED, GREEN = "#ffe14a", "#ffffff", "#14181f", "#ff4b3e", "#3fd46b"
CUTS = (0.0, 0.73, 6.93, 16.4, SECONDS)
# second, size, middle (share of width and height): eased from one to the next, except over a cut
ZOOM = [
    [(0.0, 1.10, 0.50, 0.50), (0.73, 1.12, 0.50, 0.50)],
    [(0.73, 1.00, 0.50, 0.50), (6.93, 1.05, 0.50, 0.50)],
    [(6.93, 1.00, 0.50, 0.45), (9.2, 1.00, 0.50, 0.45), (13.0, 1.07, 0.55, 0.42), (16.4, 1.10, 0.60, 0.40)],
    [(16.4, 1.02, 0.50, 0.42), (18.7, 1.12, 0.62, 0.36), (20.2, 1.02, 0.50, 0.50), (23.05, 1.02, 0.50, 0.50), (23.25, 1.09, 0.52, 0.44), (24.2, 1.09, 0.52, 0.46),
     (24.7, 1.00, 0.50, 0.50), (SECONDS, 1.03, 0.50, 0.50)],
]  # fmt: skip
# the meter: second, per cent
METER = [
    (0, 100),
    (2.6, 96),
    (3.0, 88),
    (4.3, 80),
    (4.6, 61),
    (6.9, 55),
    (7.1, 38),
    (7.8, 34),
    (8.4, 12),
    (9.4, 9),
    (9.7, 4),
    (11.5, 2),
    (15.4, 2),
    (15.7, 1),
    (99, 1),
]
BREAK = 22.78  # the slipper passes between the two, and the meter gives up
# from, until, words, place, size, colour, tip of an arrow (all in shares of the picture)
WORDS = [
    (0.25, 2.55, "LUẬT: CƯỜI LÀ RỚT", (0.50, 0.800), 92, YELLOW, None),
    (8.30, 8.95, "VÚT!", (0.17, 0.215), 74, WHITE, None),  # the slipper leaves the picture here
    (8.95, 10.15, "THIÊN THẦN?", (0.33, 0.702), 80, WHITE, (0.262, 0.630)),
    (10.25, 11.9, "CÒ?", (0.585, 0.700), 100, YELLOW, (0.585, 0.575)),
    (21.35, 22.7, "ủa, dép?", (0.0, 0.0), 40, WHITE, "slipper"),
    (23.45, 24.55, "RỚT!", (0.74, 0.672), 130, RED, None),
    (25.0, SECONDS, "SONG CÒ", (0.40, 0.690), 130, YELLOW, None),
]
SLIPPER = ((21.35, 0.27), (22.7, 0.60))  # the words go beside it, to its right
SLIPPER_Y = 0.803
METER_Y = (0.800, 0.800, 0.782, 0.722)  # in every shot below the feet
METER_FROM = 2.55  # until then the rule of the contest stands there


def font(name, size, cache={}):
    size = max(int(size), 6)
    if (name, size) not in cache:
        cache[name, size] = ImageFont.truetype(f"{FONTS}/{name}.ttf", size)
    return cache[name, size]


def ease(a, b, t):
    x = min(max((t - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def pop(u):
    """Size of something that jumps onto the picture u seconds ago."""
    return 1 + 0.35 * math.exp(-u / 0.05) * math.cos(u * 38) if u > 0 else 1.35


def camera(t):
    """Size and middle of the part of the picture that is shown at second t."""
    k = max(i for i, c in enumerate(CUTS[:-1]) if t >= c - 1e-6)
    rows = ZOOM[k]
    for p, q in zip(rows, rows[1:]):
        if t <= q[0]:
            u = ease(p[0], q[0], t)
            k, x, y = (a + (b - a) * u for a, b in zip(p[1:], q[1:]))
            break
    else:
        k, x, y = rows[-1][1:]
    if 23.08 < t < 23.7:  # the burst shakes the camera
        u = t - 23.08
        x += 0.030 * math.exp(-u / 0.16) * math.sin(u * 70)
        y += 0.022 * math.exp(-u / 0.16) * math.cos(u * 61)
    return k, x, y


def corner(k, x, y):
    w, h = W / k, H / k
    return min(max(x * W - w / 2, 0), W - w), min(max(y * H - h / 2, 0), H - h), w, h


def zoomed(im, k, x, y):
    a, b, w, h = corner(k, x, y)
    f = im.width / W
    return im.resize((W, H), Image.LANCZOS if im.width > W else Image.BICUBIC, (a * f, b * f, (a + w) * f, (b + h) * f))


def there(p, cam):
    """A place of the unzoomed picture in the zoomed one."""
    a, b, w, h = corner(*cam)
    return (p[0] * W - a) * W / w, (p[1] * H - b) * H / h


def label(im, text, at, size, fill, k=1.0, tilt=-3):
    name = "Bangers-Regular" if size > 72 else "BeVietnamPro-Black"
    size = int(size * S)
    while font(name, size).getlength(text) > W - 80 * S:
        size -= 2
    f, edge = font(name, size), round(24 * S)
    pad = Image.new("RGBA", (int(f.getlength(text)) + 2 * edge, int(size * 1.35) + 2 * edge))
    ImageDraw.Draw(pad).text(
        (pad.width / 2, pad.height / 2),
        text,
        font=f,
        fill=fill,
        anchor="mm",
        stroke_width=round(max(5, min(8, size / S / 11)) * S),
        stroke_fill=INK,
    )
    pad = pad.rotate(tilt, Image.BICUBIC, expand=True)
    pad = pad.resize((max(int(pad.width * k), 1), max(int(pad.height * k), 1)), Image.BICUBIC)
    x = min(max(at[0], pad.width / 2 - 8 * S), W - pad.width / 2 + 8 * S)
    im.paste(pad, (int(x - pad.width / 2), int(at[1] - pad.height / 2)), pad)


def arrow(im, tail, tip, fill):
    """A short thick arrow, drawn at three times the size for smooth edges."""
    q = 3
    x0, y0, x1, y1 = (
        int(v)
        for v in (
            min(tail[0], tip[0]) - 40 * S,
            min(tail[1], tip[1]) - 40 * S,
            max(tail[0], tip[0]) + 40 * S,
            max(tail[1], tip[1]) + 40 * S,
        )
    )
    pad = Image.new("RGBA", ((x1 - x0) * q, (y1 - y0) * q))
    d = ImageDraw.Draw(pad)
    a, b = np.array(tail, float) - (x0, y0), np.array(tip, float) - (x0, y0)
    u = (b - a) / np.linalg.norm(b - a)
    n = np.array([-u[1], u[0]])
    for grow, colour in ((5 * S, INK), (0, fill)):
        r, w, h = 6 * S + grow, 17 * S + grow * 1.5, 24 * S
        neck = b - u * h
        shape = [
            a - n * r - u * grow,
            neck - n * r,
            neck - n * w - u * grow,
            b + u * grow * 1.6,
            neck + n * w - u * grow,
            neck + n * r,
            a + n * r - u * grow,
        ]
        d.polygon([tuple(p * q) for p in shape], fill=colour)
    pad = pad.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    im.paste(pad, (x0, y0), pad)


def meter(im, t):
    """ĐỘ NHỊN CƯỜI: a bar that empties; it trembles near the end and falls to pieces when the slipper passes."""
    q = 2
    w, h = int(500 * S), int(96 * S)
    v = float(np.interp(t, *zip(*METER)))
    pad = Image.new("RGBA", (w * q, h * q))
    d = ImageDraw.Draw(pad)
    s = S * q
    d.rounded_rectangle((0, 0, w * q - 1, h * q - 1), 22 * s, fill=(20, 24, 31, 225))
    broken = t >= BREAK
    d.text((22 * s, 27 * s), "ĐỘ NHỊN CƯỜI", font=font("BeVietnamPro-Black", 27 * s), fill=WHITE, anchor="lm")
    d.text(
        (w * q - 22 * s, 27 * s),
        "0%" if broken else f"{v:.0f}%",
        font=font("BeVietnamPro-Black", 31 * s),
        fill=GREEN if v > 60 else YELLOW if v > 20 else RED,
        anchor="rm",
    )
    box = (22 * s, 52 * s, w * q - 22 * s, 78 * s)
    d.rounded_rectangle(box, 13 * s, fill="#3a4150")
    long_ = max((box[2] - box[0]) * v / 100, 0)
    if long_ > 3 * s and not broken:
        d.rounded_rectangle(
            (box[0], box[1], box[0] + max(long_, 14 * s), box[3]),
            min(13 * s, 7 * s if long_ < 26 * s else 13 * s),
            fill=GREEN if v > 60 else YELLOW if v > 20 else RED,
        )
    k = pop(t - METER_FROM)
    w, h = int(w * k), int(h * k)
    pad = pad.resize((w, h), Image.LANCZOS)
    x, y = W / 2 - w / 2, METER_Y[max(i for i, c in enumerate(CUTS[:-1]) if t >= c - 1e-6)] * H - h / 2
    if not broken:
        if v <= 12 and not 15.75 < t < 18.8:  # in the silence nothing moves
            a = 2.2 * S * (1.6 if v <= 2 else 1)
            x += a * math.sin(t * 61)
            y += a * math.cos(t * 53)
        im.paste(pad, (int(x), int(y)), pad)
        return
    u = t - BREAK
    if u > 1.1:
        return
    rng = np.random.default_rng(8)
    n = 7
    for i in range(n):  # pieces with slanting edges
        for j in range(2):
            m = Image.new("L", (w, h))
            e = lambda k, r: (k * w / n + (18 * S if r % 2 else -18 * S) * (0 < k < n), r * h / 2)
            ImageDraw.Draw(m).polygon([e(i, j), e(i + 1, j), e(i + 1, j + 1), e(i, j + 1)], fill=255)
            piece = pad.copy()
            piece.putalpha(Image.fromarray((np.asarray(m, np.uint16) * np.asarray(pad)[..., 3] // 255).astype(np.uint8)))
            b = m.getbbox()
            piece = piece.crop(b).rotate(u * rng.uniform(-260, 260), Image.BICUBIC, expand=True)
            vx, vy = rng.uniform(-60, 60) + (i - n / 2 + 0.5) * 70, rng.uniform(-420, -120)
            cx, cy = x + (b[0] + b[2]) / 2 + vx * S * u, y + (b[1] + b[3]) / 2 + (vy * u + 1500 * u * u) * S
            im.paste(piece, (int(cx - piece.width / 2), int(cy - piece.height / 2)), piece)


def source(folder, t, step):
    i = min(int(t * FPS + 1e-4), int(SECONDS * FPS) - 1) // step * step
    for k in range(0, 60, step):  # while pictures are missing, the last one stands in
        if os.path.exists(p := f"{folder}/{i - k:05d}.png"):
            im = Image.open(p).convert("RGB")
            return Image.fromarray(lids.paint(np.asarray(im), LIDS, i - k)) if LIDS else im
    return Image.new("RGB", (W, H), "#556")


def frame(folder, t, step, final):
    cam = camera(t)
    im = zoomed(source(folder, t, step), *cam)
    if METER_FROM <= t < BREAK + 1.1:
        meter(im, t)
    for a, b, text, at, size, fill, tip in WORDS:
        if a <= t < b:
            if tip == "slipper":
                p = there((np.interp(t, *zip(*SLIPPER)), SLIPPER_Y), cam)
                label(im, text, (p[0], p[1]), size, fill, pop(t - a), 0)
                continue
            p = (at[0] * W, at[1] * H)
            if tip:
                q = there(tip, cam)
                away = 0.40 * size * S
                arrow(im, (p[0] + (q[0] - p[0]) * 0.3, p[1] - away), q, fill)
            label(im, text, p, size, fill, pop(t - a))
    if not final:
        ImageDraw.Draw(im).text(
            (W - 18, 18), "BẢN NHÁP", font=font("BeVietnamPro-SemiBold", 22), fill=WHITE, anchor="ra", stroke_width=2, stroke_fill=INK
        )
    return im


def main():
    global W, H, S, LIDS
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("frames")
    a.add_argument("source")
    a.add_argument("laugh")
    a.add_argument("out")
    a.add_argument("--still")
    a.add_argument("--final", action="store_true")
    a.add_argument("--lids", help="file of lids.py: shut eyes and brows of Tâm are drawn over pictures of 1080x1920")
    a = a.parse_args()
    if a.lids:
        LIDS = dict(np.load(a.lids))
    if a.final:
        W, H, S = 1080, 1920, 1.5
    step = 1 if a.final else 2
    if a.still:
        os.makedirs(a.out, exist_ok=True)
        for q in a.still.split(","):
            frame(a.frames, float(q), step, a.final).save(f"{a.out}/{float(q):05.2f}.png", compress_level=1)
        return
    # the song as it is, a very short fade at its end, then the laugh. Both in stereo: a mix with one
    # channel would fold the song into it, 1.4 times as loud and clipped. All of it 2 dB down, because the
    # song reaches 1.27 and the encoder turns down the pieces above 1, each by its own amount
    sound = f"[1:a]atrim=0:{SONG},afade=t=out:st={SONG - 0.03}:d=0.03[s];[2:a]volume=9.5,alimiter=limit=0.9:level=0,aresample=48000,adelay={int(LAUGH * 1000)}:all=1,pan=stereo|c0=c0|c1=c0[l];[s]aresample=48000,aformat=channel_layouts=stereo[t];[t][l]amix=2:normalize=0:duration=longest,apad,atrim=0:{SECONDS},afade=t=out:st={SECONDS - 0.25}:d=0.25,volume=0.78[a]"
    # colours as players expect them in a picture of this size; without this the red of the banner shifts
    film = (
        "[0:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709[v];"
    )
    code = f"-c:v libx264 -crf {17 if a.final else 20} -preset {'slow' if a.final else 'medium'} -pix_fmt yuv420p -c:a aac -b:a 256k -movflags +faststart -t {SECONDS}".split()
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", a.source, "-i", a.laugh,
                          "-filter_complex", film + sound, "-map", "[v]", "-map", "[a]", *code, a.out], stdin=subprocess.PIPE)  # fmt: skip
    for i in range(int(round(SECONDS * FPS))):
        p.stdin.write(frame(a.frames, i / FPS, step, a.final).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed")


if __name__ == "__main__":
    main()
