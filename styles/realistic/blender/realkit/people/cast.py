"""People of the library. Each is a face (measurements in standard deviations, see face.identity, plus a seed), a skin, a build, hair and
clothes. They are invented: no real person was used as a model."""

VIET = dict(
    nose_bridge=-1.6, nose_width=1.0, eyes_forward=0.9, eye_slant=0.5, lip_upper=0.5, lip_lower=0.6, brow_height=0.6, face_width=0.7,
    cheeks_forward=0.6, nose_forward=-0.8,
)  # fmt: skip
WOMAN = dict(VIET, jaw_width=-0.8, chin_width=-0.8, eye_open=0.3, face_length=-0.6)
MAN = dict(VIET, jaw_width=0.9, chin_width=0.5, face_length=0.2, eye_open=-0.4)
MAN_LIPS = (0.86, 0.66, 0.68)

BLACK, NAVY, PLUM, BROWN = (0.016, 0.015, 0.017), (0.055, 0.10, 0.20), (0.20, 0.055, 0.16), (0.115, 0.058, 0.034)
TEAL, CREAM, KHAKI, BRICK = (0.045, 0.16, 0.20), (0.60, 0.57, 0.50), (0.17, 0.14, 0.095), (0.36, 0.085, 0.05)
BA_BA = dict(fabric="silk", buttons=True, hem=-0.02, below=0.075, sleeve=0.90, drop=0.035, wide=0.045, slit=0.10)  # the southern blouse
SILK_TROUSERS = ("trousers", dict(fabric="silk", colour=BLACK, cuff=0.07))

CAST = {
    "lan": dict(  # a woman of about 30
        face=WOMAN,
        face_seed=3,
        look=dict(tone=(0.50, 0.335, 0.245), age=0.30, sex=0.0, red=1.0),
        build=dict(sex=0.0, age=0.45, muscle=0.45, weight=0.45, stature=1.58),
        head=dict(style=("tied", dict(knot="bun")), brow=0.8, seed=1, lashes=0.9),
        clothes=[("shirt", dict(BA_BA, colour=PLUM)), SILK_TROUSERS, ("sandals", dict(colour=(0.10, 0.09, 0.09)))],
    ),
    "nam": dict(  # a man of about 40
        face=MAN,
        face_seed=3,
        look=dict(tone=(0.37, 0.235, 0.165), age=0.55, sex=1.0, red=0.7, beard=0.45, lip=MAN_LIPS),
        build=dict(sex=1.0, age=0.60, muscle=0.60, weight=0.45, stature=1.67),
        head=dict(style=("short", {}), brow=1.2, stubble=7000, seed=2, lashes=0.6),
        clothes=[
            ("shirt", dict(fabric="jersey", colour=NAVY, hem=-0.03, sleeve=0.42, flare=0.008, ribbing=True)),
            ("trousers", dict(fabric="cotton", colour=KHAKI, cuff=0.46, flare=0.022)),
            ("sandals", dict(colour=(0.10, 0.16, 0.30), strap=(0.05, 0.08, 0.16))),
        ],
    ),
}
