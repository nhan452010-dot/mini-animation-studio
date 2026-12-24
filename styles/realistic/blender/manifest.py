"""Writes the library into ../style.json, so `npm run library:search` finds every house, tree, person, sky and fire.

python manifest.py           after adding, renaming or removing something in realkit
python manifest.py --check   fails when style.json is out of date
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from realkit import effects, ground, sky, trees, water
from realkit.people import cast, motion
from realkit.scene import BUILDINGS, PROPS
from sounds import SOUNDS

MANIFEST = os.path.join(HERE, "..", "style.json")
SINCE, NEW = "0.1.0", "0.2.0"
BUILDING = {
    "cottage": "Thatched timber-framed cottage with a chimney",
    "cottage-small": "Small thatched cottage, one room",
    "cottage-hipped": "Thatched cottage with a hipped roof and a tall chimney",
    "longhouse": "Long low thatched farm house",
    "farmhouse": "Two-storey thatched farm house with an overhanging upper floor",
    "farmhouse-hipped": "Two-storey thatched farm house with a hipped roof",
    "church": "Stone village church with a spire",
    "windmill": "Tower windmill on a stone base with a gallery; the sails are a separate mesh",
}
TREE = {
    "oak": "Broad full crown, 9 m",
    "ash": "Tall open crown with visible branches, 10 m",
    "apple": "Low wide crown on a thick trunk, 6 m",
    "poplar": "Narrow tall tree, 12 m",
    "bare": "Tree without leaves for winter or burnt land",
    "bush": "Bush, 1.2 m",
    "shrub": "Low shrub, 0.7 m",
}
PROP = {
    "well": "Stone well with a roof",
    "cart": "Wooden hand cart loaded with sheaves",
    "cart-empty": "Empty wooden cart",
    "barrel": "Wooden barrel",
    "bucket": "Wooden bucket",
    "haystack": "Haystack",
    "logs": "Fire wood in a ring of stones, for the campfire",
}
SOUND = {
    "fire": "Crackling camp fire",
    "house-fire": "Large fire: roar, crackle, falling timber snaps",
    "wind": "Wind through grass and leaves in gusts",
    "water": "Small waves lapping at a calm bank",
    "crickets": "Evening crickets",
    "birds": "Morning birds",
}


def entries(prefix, file, about, tags, since=SINCE):
    return [
        dict(id=f"{prefix}-{k}", status="experimental", description=v, file=f"blender/{file}", since=since, tags=["blender", *tags])
        for k, v in about.items()
    ]


def library():
    for name, items, texts in (
        ("BUILDING", BUILDINGS, BUILDING),
        ("TREE", trees.CATALOG, TREE),
        ("PROP", PROPS, PROP),
        ("SOUND", SOUNDS, SOUND),
    ):
        if set(items) != set(texts):
            sys.exit(f"{name} in manifest.py does not match the library: {sorted(set(items) ^ set(texts))}")
    about = lambda table: {k: v["about"] for k, v in table.items()}
    return {
        "environments": [
            *entries(
                "house", "realkit/houses.py", {k: v for k, v in BUILDING.items() if k not in ("church", "windmill")}, ["house", "building"]
            ),
            *entries("building", "realkit/props.py", {k: BUILDING[k] for k in ("church", "windmill")}, ["building"]),
            *entries("tree", "realkit/trees.py", TREE, ["tree", "plant"]),
            *entries("ground", "realkit/ground.py", about(ground.GROUNDS), ["ground", "grass"]),
            *entries("water", "realkit/water.py", about(water.WATERS), ["water"]),
            *entries("sky", "realkit/sky.py", about(sky.SKIES), ["sky", "light"]),
            *entries("effect", "realkit/effects.py", about(effects.EFFECTS), ["simulation", "fire", "smoke"]),
            *entries("prop", "realkit/props.py", PROP, ["prop"]),
            *entries("person", "realkit/people/cast.py", about(cast.CAST), ["person", "character"], NEW),
        ],
        "motion": [
            *entries("acting", "realkit/people/motion.py", {k: v[3] for k, v in motion.CLIPS.items()}, ["person", "motion-capture"], NEW),
        ],
        "audio": [
            dict(
                id="realistic-sound",
                status="experimental",
                description="Sound identity: levels, ducking and loudness of the style",
                file="src/sound.ts",
                since=SINCE,
                tags=["mix"],
            ),
            *entries("ambience", "sounds.py", SOUND, ["ambience"]),
        ],
    }


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--check", action="store_true")
    a = a.parse_args()
    with open(MANIFEST, encoding="utf-8") as f:
        old = f.read()
    new = json.loads(old)
    new["provides"].update(library())
    new = json.dumps(new, indent=2, ensure_ascii=False) + "\n"
    if a.check and new != old:
        sys.exit("style.json is out of date: run python manifest.py")
    if new != old:
        with open(MANIFEST, "w", encoding="utf-8") as f:
            f.write(new)
    print(f"style.json: {sum(len(v) for v in json.loads(new)['provides'].values())} resources")


if __name__ == "__main__":
    main()
