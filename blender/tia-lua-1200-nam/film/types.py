"""What the kits hand to each other. Everything is linear light (Rec.709 primaries, scene referred; 1.0 = white paper in the exposure of the shot).

One unit runs through the whole film: the radiant intensity of a light, per colour channel. A light of intensity I at distance d
    gives a picture of focal length f (pixels) the energy I (f / d)^2, spread over the pixels it covers, and
    gives a surface the irradiance I cos(a) / d^2; a matt surface of albedo A then has the radiance A / pi times that.
So the stars that are drawn and the lamps that light the world are the same numbers, and a small preview equals the shrunk final picture.
"""
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Segments:
    """Glowing streaks. a, b (n, 3): the two ends in metres; rgb (n, 3): intensity of the whole streak, averaged over the shutter; r (n,): radius in metres.
    one (n,), may be missing: 1 for a single spark that flew from b to a while the shutter was open, 0 for a trail that glows along its whole length,
    2 for the line of a single spark as sweep() leaves it, drawn as a needle."""
    a: np.ndarray
    b: np.ndarray
    rgb: np.ndarray
    r: np.ndarray
    one: np.ndarray | None = None

    @staticmethod
    def join(parts: list["Segments"]) -> "Segments":
        parts = [p for p in parts if p is not None and len(p.a)]
        if not parts:
            return Segments(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0))
        one = np.concatenate([np.zeros(len(p.a), np.uint8) if p.one is None else p.one for p in parts])
        return Segments(*(np.concatenate([getattr(p, k) for p in parts]) for k in ("a", "b", "rgb", "r")), one)


@dataclass
class Light:
    """A burst seen as a lamp: position (m), intensity rgb, size (m): nearer than its size it gets no brighter."""
    pos: np.ndarray
    rgb: np.ndarray
    size: float = 1.0


@dataclass
class Puffs:
    """Smoke as soft balls. pos (n, 3), r (n,), density (n,): optical depth through the middle, seed (n,)."""
    pos: np.ndarray
    r: np.ndarray
    density: np.ndarray
    seed: np.ndarray


@dataclass
class Frame:
    """A picture of a shot before the look: hdr (h, w, 3) float32 linear, z (h, w) float32 depth in metres along the view axis (inf = sky)."""
    hdr: np.ndarray
    z: np.ndarray
    notes: dict = field(default_factory=dict)
