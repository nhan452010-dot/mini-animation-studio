"""Random numbers without state: the same (seed, index, channel) always gives the same number, on every machine and for every frame order."""
import numpy as np

_M = np.uint64(0xFFFFFFFFFFFFFFFF)


def uniform(seed: int, index, channel: int) -> np.ndarray:
    """Uniform numbers in [0, 1) for an array of indices (splitmix64)."""
    with np.errstate(over="ignore"):
        x = (np.asarray(index).astype(np.int64).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)
             + np.uint64((seed * 1_000_003 + channel * 7_919 + 12_345) & 0xFFFFFFFFFFFFFFFF))
        x ^= x >> np.uint64(30)
        x *= np.uint64(0xBF58476D1CE4E5B9)
        x ^= x >> np.uint64(27)
        x *= np.uint64(0x94D049BB133111EB)
        x ^= x >> np.uint64(31)
    return (x >> np.uint64(11)).astype(np.float64) / 9007199254740992.0


def gauss(seed: int, index, channel: int) -> np.ndarray:
    a, b = uniform(seed, index, channel), uniform(seed, index, channel + 501)
    return np.sqrt(-2 * np.log(1 - a)) * np.cos(2 * np.pi * b)


def directions(seed: int, index, channel: int = 0) -> np.ndarray:
    """Unit vectors spread evenly over the sphere at random."""
    z = 2 * uniform(seed, index, channel) - 1
    a = 2 * np.pi * uniform(seed, index, channel + 1)
    s = np.sqrt(1 - z * z)
    return np.stack([s * np.cos(a), s * np.sin(a), z], -1)


def sphere(n: int, seed: int, jitter: float = 0.25) -> np.ndarray:
    """n unit vectors in a regular pattern (Fibonacci), slightly disturbed: the order that makes a Japanese shell look perfect."""
    i = np.arange(n)
    z = 1 - (2 * i + 1) / n
    a = i * np.pi * (3 - np.sqrt(5)) + 2 * np.pi * uniform(seed, np.array([0]), 90)[0]
    s = np.sqrt(np.maximum(0, 1 - z * z))
    d = np.stack([s * np.cos(a), s * np.sin(a), z], -1)
    d = d + jitter * np.sqrt(4 * np.pi / max(n, 1)) * np.stack([gauss(seed, i, c) for c in (91, 92, 93)], -1)
    return d / np.linalg.norm(d, axis=1, keepdims=True)
