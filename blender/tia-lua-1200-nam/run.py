"""One door for everything you can render.

    ./tia sheet                          a sheet of the film, three pictures per shot            (--shots s08,s09  --per 5)
    ./tia still 30.5 31.6                single pictures at film seconds                         (--preset draft)
    ./tia clip s08                       one shot as a video                                     (--preset look|draft|final)
    ./tia film                           the whole film                                          (--words writes the captions on it)
    ./tia loop                           seconds 114 to 116 and 0 to 2 in one go: is the seam visible?
    ./tia cover                          the cover picture with the film's title ("cover" in film.json)   (--preset final)

Presets: look 480x270 at 15 pictures a second, draft 960x540 at 30, final 1920x1080 at 30. A shot comes from shots/sNN/shot.py; as long as that file
does not exist, or with --previs, the moving storyboard stands in. Finished pictures are kept, in a folder named after the code that made them: a second run
only makes what is missing, a changed line of code starts again. So never edit while a long render runs. Captions are written while the video is put together:
a new text needs no new picture.
Several machines: --part 2/3 renders the second third. Everything goes to out/ (never into git). `./tia` is this program in the right Python.
"""
import argparse
import hashlib
import importlib.util
import json
import multiprocessing as mp
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT = Path(os.environ.get("TIA_OUT", HERE / "out"))
PRESETS = {"look": ((480, 270), 15), "draft": ((960, 540), 30), "final": ((1920, 1080), 30)}


def real(shot_id: str):
    """The module of a finished shot, or None. It has frame(t, size, quality) -> film.Frame, and may have prepare(size, quality)."""
    path = HERE / "shots" / shot_id.lower() / "shot.py"
    if not path.exists():
        return None
    name = f"shot_{shot_id.lower()}"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, path)
        sys.modules[name] = module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(path.parent))
        spec.loader.exec_module(module)
    return sys.modules[name]


def home(name: str, kind: str, previs: bool) -> Path:
    """The folder for the pictures of a shot. Its name holds a short code of everything the pictures depend on; of older versions only the last one is kept."""
    own = HERE / "shots" / name.lower()
    drawn = previs or not (own / "shot.py").exists()
    files = [*own.rglob("*.json"), *(HERE / "film").glob("*.py")]
    files += [*(HERE / "previs").glob("*.py")] if drawn else [*own.rglob("*.py")]
    # A shot may draw with the code or the data of another one (S23 stands on the jetty of S22, S26 ends in the first sparks of S27).
    text = "" if drawn else "".join(p.read_text() for p in own.rglob("*.py"))
    others = {a or b or c for a, b, c in re.findall(r'shots\.s(\d\d)|\bs(\d\d)_\w+ import|shot\("s(\d\d)"\)', text, re.I)} - {own.name[1:]}
    files += [p for n in others for p in (HERE / "shots" / f"s{n}").rglob("*") if p.suffix in (".py", ".json")]
    files += [p for k in (HERE / "kits").iterdir() if k.is_dir() and k.name not in ("sound", "score", "words") for p in k.rglob("*.py")]
    from film import FILM, shot
    code = hashlib.sha1(json.dumps([FILM["seconds"], FILM["fps"], shot(name)]).encode())
    for p in sorted(files):
        code.update(p.relative_to(HERE).as_posix().encode() + p.read_bytes())
    folder = OUT / kind / f"{name.lower()}-{code.hexdigest()[:8]}"
    older = sorted((p for p in (OUT / kind).glob(f"{name.lower()}-*") if p != folder), key=lambda p: p.stat().st_mtime)
    for old in older[:-1]:
        shutil.rmtree(old)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def picture(t: float, preset: str, previs: bool = False, words: bool = False):
    """The finished picture (h, w, 3) uint8 sRGB at film second t."""
    from film import shot_at
    from kits.look import api as look
    size, _ = PRESETS[preset]
    s = shot_at(t)
    module = None if previs else real(s["id"])
    if module is None:
        from previs.render import frame
        f = frame(s, t, size, 2 if preset == "look" else 1)
    else:
        f = module.frame(t, size, preset)
    img = look.develop(f.hdr, s, t)
    if words:
        from kits.words.api import write
        img = write(img[..., ::-1], t)[..., ::-1]
    return img


def _work(job):
    import cv2
    times, folder, preset, previs, fps = job
    cv2.setNumThreads(1)
    for t in times:
        path = Path(folder) / f"{round(t * fps):05d}.png"
        if not path.exists():
            part = path.with_suffix(".part.png")
            cv2.imwrite(str(part), picture(t, preset, previs)[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 2])
            part.replace(path)
    return len(times)


def render(times, folder: Path, preset, previs, jobs, fps):
    todo = [t for t in times if not (folder / f"{round(t * fps):05d}.png").exists()]
    if not todo:
        return
    start, step = time.time(), max(1, min(24, len(todo) // jobs + 1))
    batches = [(todo[i:i + step], str(folder), preset, previs, fps) for i in range(0, len(todo), step)]
    done = 0
    with mp.get_context("spawn").Pool(min(jobs, len(batches))) as pool:
        for n in pool.imap_unordered(_work, batches):
            done += n
            print(f"{done}/{len(todo)} pictures, {(time.time() - start) / done:.2f} s each", flush=True)


def _worded(job):
    """A finished picture with the captions of its second."""
    import cv2
    from kits.words.api import write
    cv2.setNumThreads(1)
    return write(cv2.imread(str(job[0])), job[1])


def encode(files, fps: int, path: Path, sound: Path | None = None, words: bool = False, jobs: int = 1):
    """A video of finished pictures; files: (path, film second), in order."""
    import cv2
    h, w = cv2.imread(str(files[0][0])).shape[:2]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-framerate", str(fps), "-i", "-"]
    cmd += ["-i", str(sound), "-c:a", "aac", "-b:a", "192k", "-shortest"] if sound else []
    cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-crf", "10" if "final" in path.stem else "18", "-preset", "medium", str(path)]          # finished shots are cut together later: keep them nearly lossless
    video = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    if words:
        with mp.get_context("spawn").Pool(jobs) as pool:
            for i in range(0, len(files), 16 * jobs):                 # in portions: a slow ffmpeg must not fill the memory with waiting pictures
                for img in pool.imap(_worded, files[i:i + 16 * jobs], chunksize=4):
                    video.stdin.write(img.tobytes())
    else:
        for file, _ in files:
            video.stdin.write(cv2.imread(str(file)).tobytes())
    video.stdin.close()
    if video.wait():
        raise SystemExit("ffmpeg could not make the video")
    print(path)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["sheet", "still", "clip", "film", "loop", "cover"])
    p.add_argument("args", nargs="*")
    p.add_argument("--preset", choices=PRESETS, default="look")
    p.add_argument("--previs", action="store_true", help="always draw the storyboard")
    p.add_argument("--words", action="store_true", help="write the captions of film.json on the pictures")
    p.add_argument("--shots", default="")
    p.add_argument("--per", type=int, default=3)
    p.add_argument("--jobs", type=int, default=os.cpu_count())
    p.add_argument("--part", default="1/1")
    p.add_argument("--sound", type=Path)
    a = p.parse_args()

    import cv2
    import numpy as np

    from film import FILM, shot
    fps = PRESETS[a.preset][1]
    OUT.mkdir(parents=True, exist_ok=True)
    if a.what == "still":
        for t in map(float, a.args):
            path = OUT / f"still-{t:07.3f}-{a.preset}{'-previs' if a.previs else ''}.png"
            cv2.imwrite(str(path), picture(t, a.preset, a.previs, a.words)[..., ::-1])
            print(path)
        return
    if a.what == "cover":
        from kits.words.api import write
        t, path = FILM["cover"]["at"], OUT / f"cover-{a.preset}.png"
        cv2.imwrite(str(path), write(picture(t, a.preset)[..., ::-1], t, FILM["cover"]["title"]))
        print(path)
        return
    ids = [i.upper() for i in (a.args or [i for i in a.shots.split(",") if i])] or [s["id"] for s in FILM["shots"]]
    kind = f"{a.preset}{'-previs' if a.previs else ''}"
    video = lambda name: OUT / f"{name}-{kind}{'-words' if a.words else ''}.mp4"
    if a.what == "sheet":
        for name in ids:                                              # slow things once, not in every process
            module = None if a.previs else real(name)
            if module is not None and hasattr(module, "prepare"):
                module.prepare(PRESETS[a.preset][0], a.preset)
        times = [round((s["t0"] + (s["t1"] - s["t0"]) * (k + 0.5 if a.per > 1 else 0.6) / a.per) * 60) / 60 for s in map(shot, ids) for k in range(a.per)]
        with mp.get_context("spawn").Pool(a.jobs) as pool:
            tiles = pool.starmap(picture, [(t, a.preset, a.previs, a.words) for t in times], chunksize=2)
        cols = a.per * max(1, round(4 / a.per))
        tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % cols)
        sheet = np.vstack([np.hstack([np.pad(t, ((2, 2), (2, 2), (0, 0))) for t in tiles[i:i + cols]]) for i in range(0, len(tiles), cols)])
        path = OUT / f"sheet-{kind}{'-words' if a.words else ''}.png"
        cv2.imwrite(str(path), sheet[..., ::-1])
        print(path)
        return
    i, n = map(int, a.part.split("/"))
    wanted = {s["id"]: list(range(round(s["t0"] * fps), round(s["t1"] * fps))) for s in map(shot, ids)}
    if a.what == "loop":
        end, two = round(FILM["seconds"] * fps), 2 * fps
        wanted = {k: v for k in (s["id"] for s in FILM["shots"]) if (v := [f for f in wanted.get(k, []) if f >= end - two or f < two])}
    folders = {}
    for name, frames in wanted.items():
        folder = folders[name] = home(name, kind, a.previs)
        part = frames[len(frames) * (i - 1) // n:len(frames) * i // n]
        module = None if a.previs else real(name)
        if module is not None and hasattr(module, "prepare"):
            module.prepare(PRESETS[a.preset][0], a.preset)
        print(name, shot(name)["name"], f"{len(part)} pictures", flush=True)
        render([f / fps for f in part], folder, a.preset, a.previs, a.jobs, fps)
        if a.what == "clip" and n == 1:
            encode([(folder / f"{f:05d}.png", f / fps) for f in frames], fps, video(name.lower()), words=a.words, jobs=a.jobs)
    if a.what in ("film", "loop") and n == 1:
        numbers = [(name, f) for name, frames in wanted.items() for f in frames]
        if a.what == "loop":
            numbers.sort(key=lambda x: (x[1] < two, x[1]))
        encode([(folders[name] / f"{f:05d}.png", f / fps) for name, f in numbers], fps, video(a.what), a.sound, a.words, a.jobs)


if __name__ == "__main__":
    main()
