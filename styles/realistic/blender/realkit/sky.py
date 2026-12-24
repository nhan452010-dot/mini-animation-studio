"""Skies from a physical atmosphere with ray-marched clouds (sim/sky.cpp): light for Blender and the picture behind the scene."""

import os, subprocess
import numpy as np
from .native import WORK, native

# az: degrees from +y (where cameras usually look) towards +x; el: height of the sun. clouds: arguments of sim/sky.cpp.
# sun, sky: gains; tint: colour of both; expo: exposure of the picture; clear: metres at which haze hides 63 %; sat: saturation; fill: extra light from the sky on the scene only; soft: size of the sun (degrees).
SKIES = {
    "morning": dict(
        about="Clear morning, sun from the left behind the camera",
        az=-110,
        el=22,
        expo=0.50,
        clear=5200,
        clouds=dict(cov=0.16, seed=0.61, erode=0.45, cloudsun=1.8, dark=1.25, wx=-900),
    ),
    "hazy": dict(
        about="Humid tropical morning: sun behind the camera, the distance fades after a few hundred metres",
        az=-128,
        el=24,
        expo=0.50,
        clear=430,
        clouds=dict(cov=0.04, seed=0.31, haze=3.6, cscale=1.1, cirrus=0.42, z0=2300, z1=2900),
    ),
    "golden": dict(
        about="Low warm sun from the side, long shadows",
        az=-72,
        el=8,
        expo=0.78,
        clear=3600,
        clouds=dict(cov=0.20, seed=0.34, haze=2.6, cscale=1.2, cirrus=0.45, z0=1500, z1=2900, cloudsun=1.5),
    ),
    "dawn": dict(
        about="Sun just over the horizon in front of the camera, misty",
        az=17,
        el=5,
        expo=0.80,
        clear=700,
        sky=1.2,
        clouds=dict(cov=0.22, seed=0.52, haze=3.0, cscale=1.6, cirrus=0.7, z0=1700, z1=2700),
    ),
    "overcast": dict(
        about="Closed cloud, soft light, no hard shadows",
        az=-60,
        el=42,
        expo=1.25,
        clear=2600,
        sun=0.10,
        sky=1.15,
        soft=25,
        sat=0.80,
        tint=(1.10, 1.0, 0.86),
        clouds=dict(cov=0.60, seed=0.29, dark=0.8, erode=0.5, gain=1.8, cloudsun=1.3),
    ),
    "storm": dict(
        about="Dark storm clouds with thin bright places",
        az=-60,
        el=38,
        expo=1.10,
        clear=1400,
        sun=0.05,
        soft=12,
        sat=0.96,
        clouds=dict(cov=0.36, seed=0.83, cscale=1.1, dark=0.50, z0=800, z1=5200, erode=0.6, gain=3.0, cloudsun=1.3, und=260, topl=2.5),
    ),
    "dusk": dict(
        about="Blue hour after sunset with a warm rest of light; made for fires and lit windows",
        az=35,
        el=1.2,
        expo=2.6,
        clear=3000,
        sun=0.0,
        sky=0.42,
        fill=1.8,
        tint=(0.86, 0.95, 1.18),
        sat=1.0,
        clouds=dict(cov=0.18, seed=0.47, haze=2.2, cirrus=0.6, z0=1900, z1=2900, cscale=1.3),
    ),
    "moonlight": dict(
        about="Night with a high moon (a day sky, dimmed and cooled)",
        az=-65,
        el=34,
        expo=1.7,
        clear=2400,
        sun=0.095,
        sky=0.040,
        tint=(0.55, 0.74, 1.25),
        sat=0.80,
        clouds=dict(cov=0.22, seed=0.71, erode=0.5, cloudsun=1.2),
    ),
}


def direction(az, el):
    az, el = np.radians(az), np.radians(el)
    return np.array([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)])


def dome(name, width):
    """The whole sky as a latitude-longitude EXR (rendered once). Returns its path and the sunlight on a surface that faces the sun."""
    import OpenEXR

    s = SKIES[name]
    out = f"{WORK}/sky/{name}_{width}.exr"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    args = [f"{k}={v}" for k, v in dict(mode="latlong", w=width, h=width // 2, sunaz=s["az"], sunel=s["el"], **s["clouds"]).items()]
    key = " ".join(args)
    if not (os.path.exists(out) and os.path.exists(out + ".txt") and open(out + ".txt").readline().strip() == key):
        raw, part = f"{out}.{os.getpid()}.raw", f"{out[:-4]}.{os.getpid()}.exr"
        said = subprocess.run([native("sky"), f"out={raw}", *args], capture_output=True, text=True, check=True, timeout=900).stdout
        I = np.fromfile(raw, np.float32).reshape(width // 2, width, 4)[..., :3]
        os.remove(raw)
        h = width // 2
        rim = I[h // 2 - max(2, h // 300) : h // 2 - 1].mean(0)
        I[h // 2 - 1 :] = rim * 0.35 * np.array([1.0, 0.90, 0.72])  # below the horizon: light thrown back by the land
        I = np.roll(I, -width // 4, 1)  # Blender's zero direction
        OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage}, {"RGB": np.ascontiguousarray(I)}).write(part)
        with open(part + ".txt", "w") as f:
            f.write(key + "\n" + said)
        os.replace(part, out)  # whole files only: another process may be reading
        os.replace(part + ".txt", out + ".txt")
    sun = next(l.split() for l in open(out + ".txt") if l.startswith("SUN"))
    return out, np.array([float(x) for x in sun[1:]])


class Backdrop:
    """Looks up the sky, and the haze colour above the horizon, for the rays of a picture."""

    def __init__(self, name, width):
        import OpenEXR

        self.s = SKIES[name]
        self.I = np.asarray(OpenEXR.File(dome(name, width)[0]).channels()["RGB"].pixels, np.float32) * np.float32(
            self.s.get("sky", 1.0) * np.array(self.s.get("tint", (1, 1, 1)))
        )

    def look(self, d, drift=(0.0, 0.0)):
        """Radiance along directions d (..., 3). drift: how far the clouds have moved, in metres at 1500 m height."""
        import cv2

        H, W = self.I.shape[:2]
        x, y, z = d[..., 0], d[..., 1], np.maximum(d[..., 2], 1e-3)
        k = 1500.0 / z
        q = x * k - drift[0], y * k - drift[1]
        az = np.arctan2(q[1], q[0])
        el = np.where(d[..., 2] > 0.004, np.arctan2(1500.0, np.hypot(*q)), np.radians(0.25))
        return np.maximum(
            cv2.remap(
                self.I,
                (((0.5 - az / (2 * np.pi)) % 1.0) * W - 0.5).astype(np.float32),
                ((0.5 - el / np.pi) * H - 0.5).astype(np.float32),
                cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_WRAP,
            ),
            0,
        )

    def rim(self, d):
        """Colour of the haze in the azimuth of d."""
        flat = np.stack([d[..., 0], d[..., 1], np.zeros_like(d[..., 0])], -1)
        flat /= np.linalg.norm(flat, axis=-1, keepdims=True) + 1e-9
        return np.mean([self.look(flat + [0, 0, np.tan(np.radians(e))]) for e in (1.0, 2.0, 3.2)], 0)
