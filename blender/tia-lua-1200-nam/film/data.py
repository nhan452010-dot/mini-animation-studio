"""The film's data. film.json holds what everybody shares (times, lines, labels, who builds what), shots/sNN/shot.json what belongs to one shot (camera, spark, fire).
Read numbers from here, never copy them into code. All times are film seconds: there is one clock."""
import json
from pathlib import Path

import numpy as np

from .curves import sample

HERE = Path(__file__).resolve().parent.parent
FILM = json.loads((HERE / "film.json").read_text(encoding="utf-8"))
for _s in FILM["shots"]:
    _s.update(json.loads((HERE / "shots" / _s["id"].lower() / "shot.json").read_text(encoding="utf-8")))
    for _c in _s.get("pyro", []):
        if _c.get("path") == "spark":                     # sparks that fly off the one spark
            _c["path"] = _s["spark"]
_SHOTS = {s["id"]: s for s in FILM["shots"]}


def shot(shot_id: str) -> dict:
    return _SHOTS[shot_id.upper()]


def shot_at(t: float) -> dict:
    """The shot on screen at film second t. The last shot also owns the very end."""
    for s in FILM["shots"]:
        if s["t0"] <= t < s["t1"]:
            return s
    return FILM["shots"][-1] if t >= FILM["seconds"] else FILM["shots"][0]


def line_at(t: float) -> dict | None:
    """The spoken line at film second t."""
    return next((line for line in FILM["lines"] if line["t0"] <= t < line["t1"]), None)


def path_at(keys: list[dict], t: float) -> np.ndarray:
    """Position on a path [{"t", "pos"}, ...] at film second t."""
    return sample([k["t"] for k in keys], [k["pos"] for k in keys], t)


def spark_at(s: dict, t: float) -> dict | None:
    """The one spark that runs through the whole film: position (m), radius (m), temperature (K), tint and power at film second t. None while the shot has none."""
    keys = s.get("spark")
    if not keys or t < keys[0]["t"] - 1e-6 or t > keys[-1]["t"] + 1e-6:
        return None
    v = sample([k["t"] for k in keys], [[*k["pos"], k["r"], k.get("kelvin", 1900), *k.get("tint", (1, 1, 1)), k.get("power", 1)] for k in keys], t)
    return {"pos": v[:3], "r": float(v[3]), "kelvin": float(v[4]), "tint": np.clip(v[5:8], 0, None), "power": float(max(v[8], 0))}
