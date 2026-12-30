"""Everything about one shot on one page:   ./tia brief s08"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

from film import FILM, camera_at, focus_at, shot, spark_at  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    s = shot(sys.argv[1])
    shots = FILM["shots"]
    i, t0, t1 = [q["id"] for q in shots].index(s["id"]), s["t0"], s["t1"]
    before, after = shots[i - 1], shots[(i + 1) % len(shots)]
    cut = {c["t"]: c for c in FILM["cuts"]}
    first, last = cut[FILM["seconds"]] if i == 0 else cut[t0], cut[t1]
    print(f'{s["id"]}  {s["name"]}   {t0} to {t1} s, {round((t1 - t0) * FILM["fps"])} pictures, card {s["card"]}\n')
    print(f'cut in   from {before["id"]} ({before["name"]}): {first["kind"]}, {first["how"]}')
    print(f'cut out  to {after["id"]} ({after["name"]}): {last["kind"]}, {last["how"]}\n')
    print("seconds   camera at (m)               lens   speed      focus     spark on the picture (x, y, width in %)")
    for t in np.linspace(t0, t1, 9):
        c, k = camera_at(s, t), spark_at(s, t)
        d = 0.02
        a, b = camera_at(s, max(t - d, t0)), camera_at(s, min(t + d, t1))
        speed = float(np.linalg.norm(b.pos - a.pos)) / (min(t + d, t1) - max(t - d, t0))
        x, y, z = c.project(k["pos"], (1080, 1920)) if k else (0, 0, 1)
        where = f'{100 * float(x) / 1080:4.0f} {100 * float(y) / 1920:4.0f} {200 * k["r"] * c.focal(1920) / max(float(z), 1e-3) / 1080:6.1f}' if k else "none"
        print(f'{t:7.2f}   {c.pos[0]:8.2f} {c.pos[1]:8.2f} {c.pos[2]:8.2f}   {18 / math.tan(math.radians(c.vfov) / 2):3.0f} mm  {speed:7.2f} m/s  {focus_at(s, t):7.2f} m   {where}')
    print("\nwhat happens")
    for e in s.get("events", []):
        print(f'{e["t"]:7.2f}   {e["what"]}')
    said = [v for v in FILM["lines"] if v["t0"] < t1 and v["t1"] > t0]
    shown = [v for v in FILM["labels"] if v["t0"] < t1 and v["t1"] > t0]
    print("\nwords")
    for v in said:
        print(f'{v["t0"]:7.2f} to {v["t1"]:6.2f}   voice    {v["text"]}')
    for v in shown:
        print(f'{v["t0"]:7.2f} to {v["t1"]:6.2f}   {v["style"]:8} {v["text"]}')
    print("\nfire")
    for c in s.get("pyro", []):
        print(f'{c["t"]:7.2f}   {c["kind"]:10}', ", ".join(f"{k} {v}" for k, v in c.items() if k not in ("t", "kind", "path"))[:170])
    print("\nlook", s["look"], "\n")
    known = {"id", "t0", "t1", "lane", "card", "name", "camera", "spark", "events", "pyro", "look"}
    for k in s:
        if k not in known:
            print(f"{k}: {json.dumps(s[k], ensure_ascii=False)}"[:400])
    print()
    print((HERE / "shots" / s["id"].lower() / "SHOT.md").read_text(encoding="utf-8"))
    print("state:", "real shot exists (shot.py)" if (HERE / "shots" / s["id"].lower() / "shot.py").exists() else "storyboard only")


if __name__ == "__main__":
    main()
