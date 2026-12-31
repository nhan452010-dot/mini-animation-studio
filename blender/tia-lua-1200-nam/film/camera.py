"""The camera. World: metres, right-handed, x right, y away from the first camera, z up. Pixels: x right, y down, (0, 0) top left corner.

vfov is the VERTICAL angle of view in degrees; the picture is wide (16:9), so the horizontal angle is much larger:
hfov = 2 atan(tan(vfov / 2) * 16 / 9). Sizes "as part of the picture" are always parts of its HEIGHT. A positive roll turns the camera clockwise, so the picture turns counter-clockwise.
"""
from dataclasses import dataclass

import numpy as np

from .curves import glide, sample

NEAR = 0.005
FILM_HEIGHT = 0.02025    # metres: a full frame camera, 36 mm wide, cut to 16:9


@dataclass(frozen=True)
class Camera:
    pos: np.ndarray
    right: np.ndarray
    up: np.ndarray
    forward: np.ndarray
    vfov: float

    @staticmethod
    def looking(pos, look, vfov, roll=0.0) -> "Camera":
        pos, look = np.asarray(pos, float), np.asarray(look, float)
        f = look - pos
        f /= np.linalg.norm(f)
        world_up = np.array([0.0, 0.0, 1.0])
        if abs(f[2]) > 0.9995:            # straight up or down: the top of the picture is +y (down) or -y (up)
            world_up = np.array([0.0, -np.sign(f[2]), 0.0])
        r = np.cross(f, world_up)
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        a = np.radians(roll)
        return Camera(pos, r * np.cos(a) - u * np.sin(a), u * np.cos(a) + r * np.sin(a), f, float(vfov))

    def focal(self, height: int) -> float:
        """Focal length in pixels."""
        return 0.5 * height / np.tan(np.radians(self.vfov) / 2)

    def view(self, p) -> np.ndarray:
        """World points (n, 3) -> camera space (right, up, depth)."""
        q = np.asarray(p, float) - self.pos
        return np.stack([q @ self.right, q @ self.up, q @ self.forward], -1)

    def project(self, p, size):
        """World points -> x, y in pixels and depth in metres. Points with depth <= NEAR are behind the lens."""
        w, h = size
        q, f = self.view(p), self.focal(h)
        z = np.maximum(q[..., 2], NEAR)
        return w / 2 + f * q[..., 0] / z, h / 2 - f * q[..., 1] / z, q[..., 2]


def _keys(shot: dict, t: float) -> np.ndarray:
    """x, y, z of the camera, x, y, z of the point it looks at, vfov, roll. "flight": true in shot.json joins the keys without any jerk."""
    keys = shot["camera"]
    return (glide if shot.get("flight") else sample)([k["t"] for k in keys], [[*k["pos"], *k["look"], k["vfov"], k.get("roll", 0)] for k in keys], t)


def camera_at(shot: dict, t: float, jolt: float | None = None) -> Camera:
    """The camera of a shot at film second t, from its keys in shot.json, with the shake that the shot asks for.
    jolt: take the shake of this second instead. For the two ends of an open shutter: a bang that starts in between must not smear the picture."""
    v = _keys(shot, t)
    pos, look, roll = v[:3].copy(), v[3:6].copy(), v[7]
    for s in shot.get("shake", []):
        age = (t if jolt is None else jolt) - s["t"]
        if 0 <= age < s["seconds"]:
            a = s["degrees"] * (1 - age / s["seconds"]) ** 2
            d = np.linalg.norm(look - pos)
            wob = [np.sin(age * w + p) for w, p in ((61, 0.3), (47, 1.9), (39, 4.1))]
            look = look + d * np.radians(a) * np.array([wob[0], 0, wob[1]])
            roll += a * 0.6 * wob[2]
    return Camera.looking(pos, look, v[6], roll)


def lens_at(shot: dict, t: float) -> tuple[float, float]:
    """(focus distance, width of the aperture), both in metres. For Blender: f-stop = focal length / width of the aperture.
    Close to things the aperture is held to 12 % of the focus distance, else a macro picture would be nothing but blur."""
    focus = focus_at(shot, t)
    return focus, min(FILM_HEIGHT / 2 / np.tan(np.radians(_keys(shot, t)[6]) / 2) / shot.get("fstop", 4.0), 0.12 * focus)


def focus_at(shot: dict, t: float) -> float:
    """Focus distance in metres: on the spark ("focus": "spark"), the shot's own "focus" keys, else the point the camera looks at."""
    if shot.get("focus") == "spark" and shot["spark"][0]["t"] <= t <= shot["spark"][-1]["t"]:
        k = shot["spark"]
        v = sample([q["t"] for q in k], [[*q["pos"], q["r"]] for q in k], t)
        return max(float(camera_at(shot, t).view(v[:3])[2]) - 0.9 * float(v[3]), 2 * NEAR)          # the side of the ember that we see, not its middle
    if isinstance(shot.get("focus"), list):
        return sample([k["t"] for k in shot["focus"]], [k["metres"] for k in shot["focus"]], t)
    v = _keys(shot, t)
    return float(np.linalg.norm(v[3:6] - v[:3]))
