"""People of the library. Each has a line about them, a face (measurements in standard deviations, see face.identity, plus a seed),
a skin, a build, hair and clothes. They are invented: no real person was used as a model."""

from . import headwear

VIET = dict(
    nose_bridge=-1.6, nose_width=1.0, eyes_forward=0.9, eye_slant=0.5, lip_upper=0.5, lip_lower=0.6, brow_height=0.6, face_width=0.7,
    cheeks_forward=0.6, nose_forward=-0.8,
)  # fmt: skip
WOMAN = dict(VIET, jaw_width=-0.8, chin_width=-0.8, eye_open=0.3, face_length=-0.6)
MAN = dict(VIET, jaw_width=0.9, chin_width=0.5, face_length=0.2, eye_open=-0.4)
MAN_LIPS = (0.86, 0.66, 0.68)

BLACK, NAVY, PLUM, BROWN = (0.016, 0.015, 0.017), (0.055, 0.10, 0.20), (0.15, 0.042, 0.105), (0.115, 0.058, 0.034)
TEAL, CREAM, KHAKI, BRICK = (0.045, 0.16, 0.20), (0.60, 0.57, 0.50), (0.17, 0.14, 0.095), (0.36, 0.085, 0.05)
NARROW = "torso/measure-shoulder-dist-decr"  # shoulders
JEANS, SKY, DARK = (0.045, 0.075, 0.13), (0.27, 0.42, 0.56), (0.10, 0.09, 0.09)
BA_BA = dict(fabric="silk", buttons=True, hem=-0.02, below=0.075, sleeve=0.90, drop=0.035, wide=0.045, slit=0.10)  # the southern blouse
SILK_TROUSERS = ("trousers", dict(fabric="silk", colour=BLACK, cuff=0.07))

# the Mekong delta: blouses with two pockets, printed suits (do bo), checked scarves (khan ran), palm-leaf hats (non la)
ROSE, SEA, OCHRE, SLATE = (0.42, 0.075, 0.13), (0.055, 0.12, 0.27), (0.40, 0.27, 0.10), (0.10, 0.15, 0.17)
WHITE, PINK, LEAF, VIOLET = (0.62, 0.60, 0.55), (0.46, 0.11, 0.17), (0.055, 0.20, 0.13), (0.20, 0.055, 0.16)
BLOUSE = dict(BA_BA, pockets=True)
ROSES = ("floral", dict(petals=((0.70, 0.55, 0.50), (0.62, 0.20, 0.28)), leaf=(0.10, 0.15, 0.08)))
ORANGE_FLOWERS = ("floral", dict(petals=((0.60, 0.62, 0.66), (0.60, 0.30, 0.12)), leaf=(0.06, 0.22, 0.20)))
RED_FLOWERS = ("floral", dict(petals=((0.62, 0.12, 0.08), (0.65, 0.60, 0.50)), leaf=(0.12, 0.22, 0.07)))


def scarf(red=False, **options):
    return "scarf", dict(headwear.RED_CHECK if red else headwear.CHECK, fabric="cotton", **options)


def suit(colour, pattern, sleeve=0.55):
    """Do bo: a loose top and trousers of the same printed cotton, worn at home and at the market."""
    cloth = dict(fabric="cotton", colour=colour, pattern=pattern)
    top = dict(cloth, buttons=True, pockets=True, hem=-0.02, below=0.06, sleeve=sleeve, drop=0.02, wide=0.05, ease=0.018, sleeve_ease=0.024)
    return [("shirt", top), ("trousers", dict(cloth, cuff=0.08, flare=0.034))]


CAST = {
    "lan": dict(
        about="Woman of about 30, bun, plum ao ba ba",
        face=WOMAN,
        face_seed=3,
        look=dict(tone=(0.50, 0.335, 0.245), age=0.30, sex=0.0, red=1.0),
        build=dict(sex=0.0, age=0.45, muscle=0.45, weight=0.45, stature=1.58, details=[(NARROW, 0.5)]),
        head=dict(style=("tied", dict(knot="bun", volume=0.017, sides=0.15)), brow=0.8, seed=1, lashes=0.9),
        clothes=[("shirt", dict(BA_BA, colour=PLUM)), SILK_TROUSERS, ("sandals", dict(colour=DARK))],
    ),
    "nam": dict(
        about="Man of about 40, sturdy, navy T-shirt, shorts",
        face=MAN,
        face_seed=3,
        look=dict(tone=(0.44, 0.285, 0.205), age=0.55, sex=1.0, red=0.7, beard=0.45, lip=MAN_LIPS),
        build=dict(sex=1.0, age=0.60, muscle=0.60, weight=0.45, stature=1.67, details=[(NARROW, 0.35)]),
        head=dict(style=("short", {}), brow=1.2, stubble=7000, seed=2, lashes=0.6),
        clothes=[
            ("shirt", dict(fabric="jersey", colour=NAVY, hem=-0.03, sleeve=0.42, ease=0.013, sleeve_ease=0.016, flare=0.008, ribbing=True)),
            ("trousers", dict(fabric="cotton", colour=KHAKI, cuff=0.46, flare=0.022)),
            ("sandals", dict(colour=(0.10, 0.16, 0.30), strap=(0.05, 0.08, 0.16))),
        ],
    ),
    "mai": dict(
        about="Woman of about 20, pony tail, light blue shirt, jeans",
        face=dict(WOMAN, face_width=0.2, eye_open=0.6, lip_upper=0.8, nose_bridge=-1.2),
        face_seed=11,
        look=dict(tone=(0.56, 0.385, 0.29), age=0.10, sex=0.0, red=1.1),
        build=dict(sex=0.0, age=0.42, muscle=0.45, weight=0.36, stature=1.60, details=[(NARROW, 0.6)]),
        head=dict(style=("tied", dict(knot="tail", length=0.26, volume=0.014, bangs=0.052, sides=0.17)), brow=0.8, seed=5, lashes=1.0),
        clothes=[
            ("shirt", dict(fabric="cotton", colour=SKY, buttons=True, hem=-0.03, sleeve=0.36, ease=0.010, sleeve_ease=0.012, flare=0.010)),
            ("trousers", dict(fabric="denim", colour=JEANS, cuff=0.08, ease=0.007, flare=0.012)),
            ("sandals", dict(colour=(0.45, 0.42, 0.38), strap=(0.30, 0.07, 0.06))),
        ],
    ),
    "tam": dict(
        about="Man of about 25, thin, white T-shirt, jeans",
        face=dict(MAN, jaw_width=0.2, face_width=-0.2, face_length=0.7, eye_open=0.1, nose_width=0.6),
        face_seed=21,
        look=dict(tone=(0.48, 0.32, 0.235), age=0.15, sex=1.0, red=0.9, lip=MAN_LIPS),
        build=dict(sex=1.0, age=0.48, muscle=0.55, weight=0.32, stature=1.71, details=[(NARROW, 0.5)]),
        head=dict(style=("short", dict(top=0.055, side=0.016, part=-1, fringe=1.0)), brow=1.1, seed=7, lashes=0.7),
        clothes=[
            (
                "shirt",
                dict(
                    fabric="jersey",
                    colour=(0.62, 0.61, 0.58),
                    hem=-0.03,
                    sleeve=0.40,
                    ease=0.019,  # narrower, it sinks in between his ribs in close pictures
                    sleeve_ease=0.014,
                    flare=0.006,
                    ribbing=True,
                ),
            ),
            ("trousers", dict(fabric="denim", colour=JEANS, cuff=0.07, ease=0.009, flare=0.016)),
            ("sandals", dict(colour=(0.05, 0.05, 0.055))),
        ],
    ),
    "ba-sau": dict(
        about="Woman of about 65, grey bun, teal ao ba ba",
        face=dict(WOMAN, face_width=1.2, jaw_width=0.4, eye_open=-0.5, lip_upper=-0.4, lip_lower=-0.2, nose_width=1.4),
        face_seed=31,
        look=dict(tone=(0.48, 0.32, 0.23), age=1.0, sex=0.0, red=0.8),
        build=dict(sex=0.0, age=0.85, muscle=0.40, weight=0.62, stature=1.52, details=[(NARROW, 0.4)]),
        head=dict(style=("tied", dict(knot="bun", high=0.004)), grey=0.55, brow=0.6, seed=9, lashes=0.5),
        clothes=[("shirt", dict(BA_BA, colour=TEAL)), SILK_TROUSERS, ("sandals", dict(colour=(0.16, 0.10, 0.07)))],
    ),
    "ong-tu": dict(
        about="Man of about 70, white hair, brown ao ba ba",
        face=dict(MAN, face_width=0.2, face_length=0.8, eye_open=-0.7, lip_upper=-0.6, lip_lower=-0.4, nose_width=1.5),
        face_seed=41,
        look=dict(tone=(0.43, 0.28, 0.20), age=1.0, sex=1.0, red=0.7, beard=0.2, lip=MAN_LIPS),
        build=dict(sex=1.0, age=0.90, muscle=0.42, weight=0.36, stature=1.62, details=[(NARROW, 0.7)]),
        head=dict(
            style=("short", dict(top=0.022, side=0.010, high=0.012, n=32000)), grey=0.85, brow=1.0, stubble=5000, seed=12, lashes=0.4
        ),
        clothes=[("shirt", dict(BA_BA, colour=BROWN)), SILK_TROUSERS, ("sandals", dict(colour=(0.07, 0.06, 0.05)))],
    ),
    # ---------------------------------------------------------------- of the floating market
    "ut": dict(
        about="Woman of about 25 who rows: palm-leaf hat, teal ao ba ba, checked scarf",
        face=dict(WOMAN, face_width=1.0, eye_open=0.2, lip_upper=0.7, nose_bridge=-2.0, nose_width=1.5, eye_slant=0.9),
        face_seed=52,
        look=dict(tone=(0.46, 0.30, 0.21), age=0.15, sex=0.0, red=1.0),
        build=dict(sex=0.0, age=0.44, muscle=0.50, weight=0.40, stature=1.60, details=[(NARROW, 0.5)]),
        head=dict(style=("tied", dict(knot="bun", sides=0.14)), brow=0.8, seed=15, lashes=0.9, wear=[("non-la", dict(ribbon=WHITE))]),
        clothes=[("shirt", dict(BLOUSE, colour=TEAL)), SILK_TROUSERS, scarf(), ("sandals", dict(colour=DARK))],
    ),
    "chi-hai": dict(
        about="Woman of about 40 who cooks noodles: rose do bo with flowers, palm-leaf hat, red checked scarf",
        face=dict(WOMAN, face_width=1.3, cheeks_forward=1.0, nose_width=1.6, nose_bridge=-2.0, eye_slant=0.8),
        face_seed=63,
        look=dict(tone=(0.47, 0.31, 0.22), age=0.45, sex=0.0, red=1.1),
        build=dict(sex=0.0, age=0.54, muscle=0.45, weight=0.52, stature=1.57, details=[(NARROW, 0.4)]),
        head=dict(style=("tied", dict(knot="bun")), brow=0.7, seed=18, lashes=0.7, wear=[("non-la", dict(ribbon=(0.045, 0.16, 0.22)))]),
        clothes=[*suit(ROSE, ROSES, 0.93), scarf(red=True), ("sandals", dict(colour=(0.30, 0.07, 0.06)))],
    ),
    "di-tu": dict(
        about="Woman of about 50 who sells fruit: violet ao ba ba, palm-leaf hat with a pink ribbon",
        face=dict(WOMAN, face_width=1.4, jaw_width=0.3, lip_lower=0.2, nose_width=1.5),
        face_seed=74,
        look=dict(tone=(0.45, 0.295, 0.21), age=0.65, sex=0.0, red=0.9),
        build=dict(sex=0.0, age=0.62, muscle=0.45, weight=0.62, stature=1.55, details=[(NARROW, 0.3)]),
        head=dict(
            style=("tied", dict(knot="bun", high=0.002)), grey=0.15, brow=0.6, seed=21, lashes=0.6, wear=[("non-la", dict(ribbon=PINK))]
        ),
        clothes=[("shirt", dict(BLOUSE, colour=VIOLET)), SILK_TROUSERS, ("sandals", dict(colour=(0.16, 0.10, 0.07)))],
    ),
    "ba-ngoai": dict(
        about="Woman of about 70: checked scarf round the head, brown ao ba ba",
        face=dict(WOMAN, face_width=0.6, eye_open=-0.7, lip_upper=-0.6, lip_lower=-0.4, nose_width=1.3, face_length=0.2),
        face_seed=85,
        look=dict(tone=(0.44, 0.285, 0.20), age=1.0, sex=0.0, red=0.7),
        build=dict(sex=0.0, age=0.92, muscle=0.40, weight=0.45, stature=1.50, details=[(NARROW, 0.6)]),
        head=dict(style=("tied", dict(knot="bun", high=0.004)), grey=0.75, brow=0.5, seed=24, lashes=0.4, wear=[("khan-ran", {})]),
        clothes=[("shirt", dict(BLOUSE, colour=BROWN)), SILK_TROUSERS, ("sandals", dict(colour=(0.07, 0.06, 0.05)))],
    ),
    "chu-ba": dict(
        about="Man of about 55, boat owner: brown ao ba ba, checked scarf round the neck",
        face=dict(MAN, face_length=0.5, eye_open=-0.6, nose_width=1.4),
        face_seed=96,
        look=dict(tone=(0.39, 0.25, 0.18), age=0.80, sex=1.0, red=0.7, beard=0.35, lip=MAN_LIPS),
        build=dict(sex=1.0, age=0.72, muscle=0.58, weight=0.44, stature=1.66, details=[(NARROW, 0.4)]),
        head=dict(style=("short", dict(top=0.028, side=0.010)), grey=0.45, brow=1.1, stubble=6000, seed=27, lashes=0.5),
        clothes=[("shirt", dict(BLOUSE, colour=BROWN)), SILK_TROUSERS, scarf(), ("sandals", dict(colour=(0.05, 0.05, 0.055)))],
    ),
    "anh-bay": dict(
        about="Man of about 35 who loads fruit: plaid shirt, cap, shorts",
        face=dict(MAN, jaw_width=1.2, face_width=0.9, nose_width=1.2),
        face_seed=107,
        look=dict(tone=(0.40, 0.255, 0.18), age=0.40, sex=1.0, red=0.8, beard=0.4, lip=MAN_LIPS),
        build=dict(sex=1.0, age=0.54, muscle=0.66, weight=0.48, stature=1.69, details=[(NARROW, 0.2)]),
        head=dict(style=("short", {}), brow=1.2, stubble=6000, seed=30, lashes=0.6, wear=[("cap", dict(colour=(0.38, 0.085, 0.05)))]),
        clothes=[
            (
                "shirt",
                dict(
                    fabric="cotton",
                    colour=(0.13, 0.24, 0.40),
                    pattern="plaid",
                    buttons=True,
                    hem=-0.02,
                    below=0.05,
                    sleeve=0.42,
                    drop=0.02,
                    ease=0.016,
                    sleeve_ease=0.020,
                ),
            ),
            ("trousers", dict(fabric="cotton", colour=KHAKI, cuff=0.46, flare=0.022)),
            ("sandals", dict(colour=(0.10, 0.16, 0.30), strap=(0.05, 0.08, 0.16))),
        ],
    ),
    "anh-tam": dict(
        about="Man of about 45 who buys fruit: white shirt, palm-leaf hat with a checked ribbon, rolled-up jeans",
        face=dict(MAN, face_width=1.3, face_length=-0.3, nose_width=1.6),
        face_seed=118,
        look=dict(tone=(0.41, 0.26, 0.185), age=0.60, sex=1.0, red=0.7, beard=0.4, lip=MAN_LIPS),
        build=dict(sex=1.0, age=0.64, muscle=0.58, weight=0.58, stature=1.64, details=[(NARROW, 0.3)]),
        head=dict(
            style=("short", dict(top=0.030)), grey=0.10, brow=1.1, stubble=7000, seed=33, lashes=0.5, wear=[("non-la", dict(ribbon=SLATE))]
        ),
        clothes=[
            (
                "shirt",
                dict(
                    fabric="cotton",
                    colour=WHITE,
                    buttons=True,
                    hem=-0.02,
                    below=0.05,
                    sleeve=0.45,
                    drop=0.03,
                    ease=0.018,
                    sleeve_ease=0.022,
                ),
            ),
            ("trousers", dict(fabric="denim", colour=JEANS, cuff=0.34, flare=0.020)),
            ("sandals", dict(colour=(0.07, 0.06, 0.05))),
        ],
    ),
    "di-bay": dict(
        about="Woman of about 45 who buys for her stall: blue do bo with flowers, palm-leaf hat",
        face=dict(WOMAN, face_width=1.6, jaw_width=0.0, cheeks_forward=1.2, nose_width=1.2),
        face_seed=129,
        look=dict(tone=(0.47, 0.31, 0.225), age=0.55, sex=0.0, red=1.0),
        build=dict(sex=0.0, age=0.58, muscle=0.45, weight=0.66, stature=1.54, details=[(NARROW, 0.3)]),
        head=dict(style=("tied", dict(knot="bun")), brow=0.7, seed=36, lashes=0.6, wear=[("non-la", dict(ribbon=PINK))]),
        clothes=[*suit(SEA, ORANGE_FLOWERS), ("sandals", dict(colour=(0.45, 0.42, 0.38), strap=(0.30, 0.07, 0.06)))],
    ),
}
