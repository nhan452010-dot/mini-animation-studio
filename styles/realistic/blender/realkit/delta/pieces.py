"""What Scene.house, Scene.tree and Scene.prop can place from the delta, by name. Boats have a class of their own (craft.py).

A piece may come in variants: other sizes, colours and patches. Houses on stilts stand in the water: their height counts from the
water level, their front edge (yaw 0 faces -y, like every building of the library) goes over the river."""

from dataclasses import dataclass
from typing import Callable
import numpy as np
from ..geo import Geo, xform
from .. import trees
from . import bank, gear, goods, timber


@dataclass(frozen=True)
class Piece:
    about: str
    make: Callable  # variant -> Geo
    slots: Callable  # variant -> names of materials (materials.TABLE), in the order of the mesh slots
    foot: tuple  # half footprint in metres; of the houses: half their width, and how far they go back from the front
    height: float
    variants: int = 1
    level: bool = False  # stands in the water: z counts from the water level


CLOTHES = ("wash-red", "wash-white", "wash-blue")
SHED = [3.6 + 0.75 * (i % 5) for i in range(9)]  # widths of the variants
TOWN = [(5.2, 2), (6.6, 3), (7.4, 2), (6.0, 3), (8.2, 2)]  # width, floors


def _middle(g, width):
    """Move a house that was built from x = 0 to its width so that it stands around x = 0."""
    out = Geo()
    out.merge(g, xform(None, (-width / 2, 0, 0)))
    return out


def _stilt_slots(i):
    wash = [CLOTHES[(i + k) % 3] for k in range(3)]
    painted = ("tin-teal", "tin-blue", "tin-zinc")[i % 3]
    return ["tin-zinc", "tin-rust", painted, "boards" if i % 2 else "boards-teal", "dark", "stilts", *wash, "cement", "plastic-blue"]


def _thing(build, *args, **options):
    """A piece of gear.py as a mesh of its own."""

    def make(i):
        g = Geo()
        build(g, (0, 0, 0), *args, **options)
        return g

    return make


def _coloured(build):
    """Gear in red, blue or green plastic."""

    def make(i):
        g = Geo()
        build(g, (0, 0, 0), mat=(gear.RED, gear.BLUE, gear.GREEN)[i % 3])
        return g

    return make


def _flowerpot(i):
    g = Geo()
    gear.flowerpot(g, (0, 0, 0), np.random.default_rng(90 + i), 0.85 + 0.15 * (i % 3))
    return g


def _board():
    g = Geo()
    timber.board(g, np.array([0, 0, 0.011]), 0.86, 0.40, 0.022, 0)
    return g


HOUSES = {
    "river-shed": Piece(
        "Patched tin shed on crooked stilts, as they stand in rows on the Can Tho river",
        lambda i: _middle(bank.shed_row(i, SHED[i]), SHED[i]),
        _stilt_slots,
        (3.6, 7.4),
        6.0,
        9,
        True,
    ),
    "stilt-house": Piece(
        "Boarded house on stilts with a veranda and steps down to the water",
        lambda i: _middle(bank.stilt_house(i), 6.0),
        lambda i: [*_stilt_slots(i), "boards-green" if i % 2 else "boards-teal", "frame"],
        (3.4, 6.9),
        6.4,
        6,
        True,
    ),
    "town-house": Piece(
        "Narrow concrete house with barred windows, balcony and a steel water tank on the roof",
        lambda i: _middle(bank.concrete_house(i, TOWN[i][0], 9.0, TOWN[i][1]), TOWN[i][0]),
        lambda i: [
            ("plaster-ochre", "plaster-white", "plaster-green", "plaster-brown")[i % 4],
            "cement",
            "window",
            "frame",
            "metal",
            ("boards-teal", "frame", "boards-green")[i % 3],
            "hyacinth-leaf",
            "plastic-blue",
        ],
        (4.2, 9.1),
        17.0,
        5,
        True,
    ),
    "road-bridge": Piece(
        "Long concrete road bridge; the middle bays rise so that boats can pass",
        lambda i: bank.bridge(150.0),
        lambda i: ["cement", "metal", "alu"],
        (135.0, 6.0),
        18.0,
        1,
        True,
    ),
}
TREES = {
    "coconut": Piece(
        "Coconut palm, leaning, with nuts",
        lambda i: bank.coconut_palm(i, 8.2 + 1.1 * i),
        lambda i: ["trunk", "coconut-leaf", "nut"],
        (0.5, 0.5),
        13.4,
        4,
    ),
    "nipa": Piece(
        "Nipa palm (dua nuoc): fronds that rise straight out of the mud",
        lambda i: bank.nipa(i),
        lambda i: ["nipa-leaf"] * 3,
        (1.2, 1.2),
        4.4,
        4,
    ),
    "bank-tree": Piece(
        "Dark green broad-leaved tree, as they fill the gaps between the houses",
        lambda i: trees.tree(i + 3, h=8.0 + i, leaves=15000, leaf=0.13, trunk=0.26),
        lambda i: ["bark", "bank-leaf"],
        (0.5, 0.5),
        9.0,
        3,
    ),
}
_gear = lambda i: list(gear.SLOTS)
PROPS = {
    "stool": Piece("Low plastic stool", _coloured(gear.stool), _gear, (0.14, 0.14), 0.27, 3),
    "crate": Piece("Plastic crate", _coloured(gear.crate), _gear, (0.27, 0.19), 0.26, 3),
    "plastic-bucket": Piece("Plastic bucket with a wire handle", _coloured(gear.bucket), _gear, (0.16, 0.16), 0.27, 3),
    "stove": Piece("Clay charcoal stove", _thing(gear.stove), _gear, (0.18, 0.18), 0.2),
    "noodle-pot": Piece("Aluminium pot full of broth", _thing(gear.pot), _gear, (0.22, 0.22), 0.25),
    "lidded-pot": Piece("Aluminium pot with a lid", _thing(gear.pot, 0.15, 0.18, True), _gear, (0.18, 0.18), 0.27),
    "kettle": Piece("Tin kettle", _thing(gear.kettle), _gear, (0.18, 0.12), 0.25),
    "bowls": Piece("Stack of eight noodle bowls", _thing(gear.bowls), _gear, (0.09, 0.09), 0.22),
    "bowl": Piece("One noodle bowl", _thing(gear.bowls, 1, 0.095), _gear, (0.1, 0.1), 0.07),
    "ladle": Piece("Soup ladle; its middle is where the hand holds it", _thing(gear.ladle), _gear, (0.1, 0.2), 0.3),
    "glass-case": Piece("Glass case of a noodle seller, filled", _thing(gear.glass_case), _gear, (0.31, 0.17), 0.42),
    "serving-board": Piece(
        "Board across the gunwales that serves as a table",
        lambda i: _board(),
        lambda i: ["woods"],
        (0.43, 0.20),
        0.03,
    ),
    "parasol": Piece(
        "Market umbrella in two colours",
        _thing(gear.parasol),
        lambda i: ["parasol-blue" if i and s == "parasol" else s for s in gear.SLOTS],
        (1.05, 1.05),
        2.1,
        2,
    ),
    "flowerpot": Piece(
        "Bougainvillea in a clay pot",
        _flowerpot,
        lambda i: ["clay", "bougainvillea-leaf", "bougainvillea-orange" if i % 3 == 0 else "bougainvillea", "twig"],
        (0.35, 0.35),
        0.6,
        6,
    ),
    "bamboo-basket": Piece(
        "Woven bamboo basket for carrying goods", lambda i: goods.basket(0.36, 0.30), lambda i: ["basket"], (0.36, 0.36), 0.3
    ),
}
PIECES = {**HOUSES, **TREES, **PROPS}
