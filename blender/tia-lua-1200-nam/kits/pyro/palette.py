"""Colours of fire, linear Rec.709. Salts give the colour of their glowing vapour, sparks the colour of hot metal (black body)."""
import numpy as np

SALTS = {                              # what burns in the star
    "red": (1.00, 0.055, 0.045),       # strontium
    "green": (0.16, 1.00, 0.20),       # barium
    "blue": (0.10, 0.22, 1.00),        # copper
    "yellow": (1.00, 0.62, 0.05),      # sodium
    "violet": (0.62, 0.16, 1.00),      # strontium + copper; saltpetre itself burns lilac
    "teal": (0.08, 0.95, 0.75),        # barium + copper
    "pink": (1.00, 0.24, 0.42),
    "white": (1.00, 0.93, 0.84),       # magnesium, aluminium
    "silver": (0.90, 0.95, 1.00),      # titanium
    "gold": (1.00, 0.50, 0.13),        # charcoal and iron
    "amber": (1.00, 0.33, 0.06),
    "ember": (1.00, 0.19, 0.022),
    "living": (0.35, 0.95, 1.00),      # the future: light that is not fire
}


def colour(name) -> np.ndarray:
    return np.array(SALTS[name] if isinstance(name, str) else name, float)


def black_body(kelvin) -> np.ndarray:
    """Colour of glowing matter, brightest channel 1. Good enough between 900 and 7000 K."""
    k = np.asarray(kelvin, float)
    um = np.array([0.61, 0.55, 0.465])
    e = np.exp(-14388.0 / (um * k[..., None])) / um ** 5
    e = e / e.max(-1, keepdims=True)
    return np.clip(np.stack([1.10 * e[..., 0] - 0.05 * e[..., 1], e[..., 1] * 0.92, e[..., 2] * 0.85], -1), 0, None)
