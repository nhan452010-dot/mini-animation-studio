"""Is the film whole? Times, cuts, cameras, fire, kits, and one small storyboard picture of every shot. Needs no Blender, some seconds.

    ./tia check              everything
    ./tia check --quick      only the data, two seconds
    ./tia check --loop       also draws the last and the first picture and compares them
    ./tia check --shot s17   the contract of a real shot: right sizes, finite numbers, the same second gives the same picture, seconds per picture
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
KINDS = {"match", "flash", "black", "wipe", "beat", "shape", "free", "loop"}
NEAR = 0.06                                                          # how far the spark may jump at a cut, as part of the picture's height
wrong: list[str] = []


def need(ok, text: str) -> None:
    if not ok:
        wrong.append(text)


def on_grid(t: float, step: float) -> bool:
    return abs(t / step - round(t / step)) < 1e-6


def rises(keys: list[dict]) -> bool:
    return all(a["t"] < b["t"] for a, b in zip(keys, keys[1:]))


def finite(x) -> bool:
    if isinstance(x, dict):
        return all(finite(v) for v in x.values())
    if isinstance(x, list):
        return all(finite(v) for v in x)
    return not isinstance(x, float) or math.isfinite(x)


def data() -> None:
    film = json.loads((HERE / "film.json").read_text(encoding="utf-8"))
    shots, end = film["shots"], film["seconds"]
    need(shots[0]["t0"] == 0 and shots[-1]["t1"] == end, "film.json: the shots must run from 0 to the end")
    for a, b in zip(shots, shots[1:]):
        need(a["t1"] == b["t0"], f'film.json: gap or overlap between {a["id"]} and {b["id"]}')
    for s in shots:
        need(on_grid(s["t0"], film["grid"]) and s["t1"] > s["t0"], f'film.json: {s["id"]} is not on the grid of {film["grid"]} s')
        need((HERE / "tasks" / f'{s["card"]}.md').exists(), f'film.json: no card tasks/{s["card"]}.md for {s["id"]}')
    need([c["t"] for c in film["cuts"]] == [s["t1"] for s in shots], "film.json: one cut for the end of every shot, in order")
    need(all(c["kind"] in KINDS for c in film["cuts"]), f"film.json: kinds of cuts are {sorted(KINDS)}")
    need(film["cuts"][-1]["kind"] == "loop", "film.json: the film must end in a loop")
    folders = {p.name for p in (HERE / "shots").iterdir() if p.is_dir()}
    need(folders == {s["id"].lower() for s in shots}, "shots/: one folder for each shot, no others")
    for s in shots:
        folder = HERE / "shots" / s["id"].lower()
        for p in folder.rglob("*.py"):
            need(p.name == "shot.py" or p.name.startswith(s["id"].lower() + "_"), f'{p.relative_to(HERE)}: call it {s["id"].lower()}_{p.name}, or two shots with a "{p.name}" get mixed up')
        d, name = json.loads((folder / "shot.json").read_text(encoding="utf-8")), f'shots/{s["id"].lower()}/shot.json'
        need((folder / "SHOT.md").exists(), f'{s["id"]}: SHOT.md is missing')
        need(d["id"] == s["id"], f"{name}: wrong id")
        need(finite(d), f"{name}: a number is not finite")
        cam = d["camera"]
        need(rises(cam) and cam[0]["t"] <= s["t0"] + 1e-6 and cam[-1]["t"] >= s["t1"] - 1e-6, f"{name}: the camera must cover {s['t0']} to {s['t1']} in rising order")
        need(all(5 <= k["vfov"] <= 110 for k in cam), f"{name}: vfov must lie between 5 and 110 degrees")
        need(rises(d.get("spark", [])), f"{name}: the keys of the spark must rise")
        need(all(s["t0"] - 1e-6 <= e["t"] <= s["t1"] + 1e-6 for e in d.get("events", [])), f"{name}: an event lies outside the shot")


def captions() -> None:
    """Words on the picture: one after the other, inside the frame, in letters that the font has, and long enough to read."""
    from film import FILM, shot
    from kits.words import letters
    from kits.words.api import INKS, pace
    fonts = all((letters.HOME / f[0]).exists() for f in letters.FACES.values())
    last = -1.0
    for cap in FILM["captions"]:
        name = f'film.json: caption "{cap["rows"][0]["text"]}" at {cap["t0"]}'
        need(last <= cap["t0"] < cap["t1"] <= FILM["seconds"] - 1, f"{name} starts before the one above it has gone, or its embers would reach the loop")
        last = cap["t1"]
        for row in cap["rows"]:
            need(row["face"] in letters.FACES and row.get("ink", cap.get("ink", "fire")) in {*INKS, "ink"}, f"{name}: unknown face or ink")
            need(0.03 <= row["at"][0] <= 0.97 and 0.05 <= row["at"][1] <= 0.95, f"{name}: too near the edge")
            _, whole, rate = pace(cap, row)
            need(cap.get("cut") or (whole >= 0.6 and rate <= 4.8), f'{name}: "{row["text"]}" stands whole for {whole:.2f} s and asks for {rate:.1f} syllables a second')
            if fonts:
                from PIL import ImageFont
                f = ImageFont.truetype(str(letters.HOME / letters.FACES[row["face"]][0]), 40)
                none = bytes(f.getmask("\uffff"))
                need(all(c == " " or bytes(f.getmask(c)) != none for c in row["text"]), f'{name}: {row["face"]} lacks a letter of "{row["text"]}"')
    if fonts:
        import numpy as np
        from kits.words.api import write
        grey = np.full((270, 480, 3), 40, np.uint8)
        a, _, b = (write(grey, t) for t in (6.6, 15.0, 6.6))
        need(np.array_equal(a, b) and not np.array_equal(a, grey), "kits/words: the same second gives two different pictures, or none")
        need(all(np.array_equal(write(grey, t), grey) for t in (0.0, FILM["seconds"] - 1 / FILM["fps"])), "kits/words: letters or embers lie on the seam of the loop")
        dark = [t for s in FILM["shots"] for a, b in shot(s["id"]).get("black", []) for t in (a, (a + b) / 2, b - 1 / FILM["fps"])]
        need(all(np.array_equal(write(grey, t), grey) for t in dark), "kits/words: letters or embers glow where a shot is black")
    else:
        print("the fonts of the captions are missing (setup.sh fetches them): their letters were not checked")


def cuts() -> None:
    """At a match cut the one spark stands at the same place of the picture in both shots."""
    from film import FILM, camera_at, spark_at
    size, shots = (1920, 1080), FILM["shots"]

    def place(s, t, point):
        k = {"pos": point, "r": 0} if point else spark_at(s, t)
        if k is None:
            return None
        x, y, d = camera_at(s, t).project(k["pos"], size)
        return float(x) / 1080, float(y) / 1080, 2 * k["r"] * camera_at(s, t).focal(1080) / float(d) / 1080
    for c, a, b in zip(FILM["cuts"], shots, shots[1:] + shots[:1]):
        if c["kind"] not in ("match", "loop"):
            continue
        p, q = place(a, a["t1"], c.get("before")), place(b, b["t0"], c.get("after"))
        name = f'cut {a["id"]} to {b["id"]} at {c["t"]}'
        if p is None or q is None:
            wrong.append(f"{name}: no spark on one side")
            continue
        far = math.hypot(p[0] - q[0], p[1] - q[1])
        need(0.03 < q[0] < 1.75 and 0.02 < q[1] < 0.98, f"{name}: the spark is outside the picture")
        need(far <= (0.004 if c["kind"] == "loop" else NEAR), f"{name}: the spark jumps by {100 * far:.1f} % of the height (allowed {100 * NEAR:.0f} %)")
        need(c["kind"] != "loop" or abs(p[2] - q[2]) < 0.004, f"{name}: the ember changes its size")


def kits() -> None:
    """The frozen names exist and behave: same answer in any order, light and picture made of the same numbers."""
    import numpy as np
    from film import FILM, shot
    from kits.look import api as look
    from kits.pyro import api as pyro
    from kits.pyro.kinds import KINDS as fire
    for s in FILM["shots"]:
        for c in s.get("pyro", []):
            need(c["kind"] in fire, f'{s["id"]}: unknown fire "{c["kind"]}"')
    cues = shot("S12")["pyro"]
    a = pyro.segments(cues, 46.9)
    pyro.segments(cues, 45.2)
    b = pyro.segments(cues, 46.9)
    need(np.array_equal(a.rgb, b.rgb) and np.array_equal(a.a, b.a), "kits/pyro: the same second gives two different pictures")
    need(all(np.isfinite(getattr(a, k)).all() for k in ("a", "b", "rgb", "r")), "kits/pyro: a number is not finite")
    total, lamps = a.rgb.sum(), sum(float(np.sum(li.rgb)) for li in pyro.lights(cues, 46.9))
    need(0.3 < lamps / total < 3, f"kits/pyro: lights() must carry the light of segments(), now {lamps / total:.2f} of it")
    grey = np.full((54, 96, 3), 0.18, np.float32)
    out = look.develop(grey.copy(), {"look": {"exposure": 1.0, "bloom": 0.2}}, 0.0)
    need(out.dtype == np.uint8 and out.shape == grey.shape and 70 < out.mean() < 150, f"kits/look: middle grey comes out as {out.mean():.0f}")


def pictures(loop: bool) -> None:
    """Every shot of the storyboard can be drawn, and none is empty."""
    import numpy as np
    import run
    from film import FILM
    run.PRESETS["check"] = ((160, 90), 30)
    for s in FILM["shots"]:
        t = s["t0"] + 0.62 * (s["t1"] - s["t0"])
        img = run.picture(t, "check", previs=True)
        need(img.std() > 1.5 or s["id"] == "S15", f'{s["id"]}: the picture at {t:.2f} is empty')
    if loop:
        run.PRESETS["check"] = ((480, 270), 30)
        real = all((HERE / "shots" / k / "shot.py").exists() for k in ("s01", "s28"))
        a, b = (run.picture(t, "check", previs=not real).astype(float) for t in (FILM["seconds"] - 1e-4, 0.0))
        need(np.abs(a - b).mean() < 1.0, f"loop: the last and the first picture differ by {np.abs(a - b).mean():.1f} of 255 on average")


def contract(name: str) -> None:
    """What every shot.py promises (README: "How a shot becomes real")."""
    import numpy as np
    import run
    from film import shot
    s, module = shot(name), run.real(name)
    if module is None:
        sys.exit(f"shots/{name.lower()}/shot.py does not exist")
    size, quality = run.PRESETS["look"][0], "look"
    start = time.time()
    if hasattr(module, "prepare"):
        module.prepare(size, quality)
    print(f"prepare: {time.time() - start:.1f} s")
    span = s["t1"] - s["t0"]
    times = [s["t0"], s["t0"] + 0.37 * span, s["t0"] + 0.71 * span, s["t1"] - 1 / 30]
    first = {}
    for t in times:
        start = time.time()
        f = first[t] = module.frame(t, size, quality)
        print(f"{t:7.3f} s of the film: {time.time() - start:.1f} s, brightness {f.hdr.mean():.3f}")
        need(f.hdr.shape == (size[1], size[0], 3) and f.z.shape == (size[1], size[0]), f"{name}: frame({t:.2f}) has the wrong size {f.hdr.shape} {f.z.shape}")
        need(np.isfinite(f.hdr).all() and (f.hdr >= 0).all() and not np.isnan(f.z).any(), f"{name}: frame({t:.2f}) holds impossible numbers")
        dark = any(a <= t < b for a, b in s.get("black", []))
        need(dark or f.hdr.std() > 0, f"{name}: frame({t:.2f}) is one flat colour. If it is meant to be black, write it into shot.json: \"black\": [[from, to]]")
    again = module.frame(times[1], size, quality)
    far = float(np.abs(again.hdr - first[times[1]].hdr).mean() / max(first[times[1]].hdr.mean(), 1e-6))
    need(far < 0.02, f"{name}: the same second gives another picture the second time ({100 * far:.1f} % apart): something remembers, or a random number has no seed")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--quick", action="store_true")
    p.add_argument("--loop", action="store_true")
    p.add_argument("--shot", default="")
    a = p.parse_args()
    data()
    if a.shot:
        contract(a.shot.upper())
    elif not a.quick:
        captions()
        cuts()
        kits()
        pictures(a.loop)
    for w in wrong:
        print("WRONG ", w)
    print("all right" if not wrong else f"{len(wrong)} things to repair")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
