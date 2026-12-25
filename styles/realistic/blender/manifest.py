"""Writes the library into ../style.json, so `npm run library:search` finds every house, boat, tree, person, sky and fire. What is new
gets the version of the style as its `since`.

python manifest.py           after adding, renaming or removing something in realkit
python manifest.py --check   fails when style.json is out of date
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from realkit import effects, ground, shots, sky, trees, water
from realkit.delta import craft, goods, pieces
from realkit.people import acting, cast, headwear, motion, moves
from realkit.scene import BUILDINGS, PROPS
from sounds import SOUNDS

MANIFEST = os.path.join(HERE, "..", "style.json")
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
GOODS = {
    "pineapple": "Pineapples (khom)",
    "pumpkin": "Pumpkins",
    "watermelon": "Watermelons",
    "cabbage": "White cabbages",
    "potato": "Sweet potatoes",
    "cassava": "Cassava roots",
    "tomato": "Tomatoes",
    "onion": "Onions",
    "coconut": "Green coconuts",
    "orange": "Oranges",
    "jicama": "Jicama (cu san)",
    "mango": "Mangoes",
    "carrot": "Carrots",
    "pomelo": "Pomelos",
    "greens": "Bundles of mustard greens",
    "dragonfruit": "Dragon fruit",
}
HEADWEAR = {
    "non-la": "Palm-leaf hat (non la) with a cloth ribbon under the chin",
    "cap": "Baseball cap",
    "khan-ran": "Checked scarf (khan ran) wound round the head",
}
SHOT = {
    "on": "One person: close, chest, waist, body or full, the camera a little below the eyes",
    "two": "Two people side by side, the camera far enough for both faces",
    "past": "Two people one behind the other: the near one large, the far one beside them",
    "wide": "The person in the place, for the end of a joke",
    "cut-to": "The camera flies from one framing to another",
    "push": "Slowly closer or away",
    "rise": "From a thing up to who is there: the reveal",
    "drift": "Glides sideways and keeps looking at the same place",
    "follow": "Goes along with somebody",
    "key": "Film light for a face, from the side of the camera",
}
SOUND = {
    "fire": "Crackling camp fire",
    "house-fire": "Large fire: roar, crackle, falling timber snaps",
    "wind": "Wind through grass and leaves in gusts",
    "water": "Small waves lapping at a calm bank",
    "crickets": "Evening crickets",
    "birds": "Morning birds",
}


def entries(prefix, file, about, tags):
    return [
        dict(id=f"{prefix}-{k}", status="experimental", description=v, file=f"blender/{file}", since=None, tags=["blender", *tags])
        for k, v in about.items()
    ]


def library():
    for name, items, texts in (
        ("BUILDING", set(BUILDINGS) - set(pieces.HOUSES), BUILDING),
        ("TREE", trees.CATALOG, TREE),
        ("PROP", set(PROPS) - set(pieces.PROPS), PROP),
        ("GOODS", goods.KINDS, GOODS),
        ("HEADWEAR", headwear.WEAR, HEADWEAR),
        ("SOUND", SOUNDS, SOUND),
    ):
        if set(items) != set(texts):
            sys.exit(f"{name} in manifest.py does not match the library: {sorted(set(items) ^ set(texts))}")
    if missing := [k for k in SHOT if not hasattr(shots, k.replace("-", "_"))]:
        sys.exit(f"SHOT in manifest.py names what shots.py does not have: {missing}")
    about = lambda table: {k: v["about"] for k, v in table.items()}
    piece = lambda table: {k: v.about for k, v in table.items()}
    return {
        "environments": [
            *entries(
                "house", "realkit/houses.py", {k: v for k, v in BUILDING.items() if k not in ("church", "windmill")}, ["house", "building"]
            ),
            *entries("building", "realkit/props.py", {k: BUILDING[k] for k in ("church", "windmill")}, ["building"]),
            *entries("house", "realkit/delta/pieces.py", piece(pieces.HOUSES), ["building", "vietnam", "river"]),
            *entries("tree", "realkit/trees.py", TREE, ["tree", "plant"]),
            *entries("tree", "realkit/delta/pieces.py", piece(pieces.TREES), ["tree", "plant", "vietnam"]),
            *entries("ground", "realkit/ground.py", about(ground.GROUNDS), ["ground", "grass"]),
            *entries("water", "realkit/water.py", about(water.WATERS), ["water"]),
            *entries("sky", "realkit/sky.py", about(sky.SKIES), ["sky", "light"]),
            *entries("effect", "realkit/effects.py", about(effects.EFFECTS), ["simulation", "fire", "smoke"]),
            *entries("prop", "realkit/props.py", PROP, ["prop"]),
            *entries("prop", "realkit/delta/pieces.py", piece(pieces.PROPS), ["prop", "vietnam", "market"]),
            *entries("boat", "realkit/delta/craft.py", {k: v[2] for k, v in craft.BOATS.items()}, ["boat", "vietnam", "river", "market"]),
            *entries("goods", "realkit/delta/goods.py", GOODS, ["food", "vietnam", "market"]),
            *entries("person", "realkit/people/cast.py", about(cast.CAST), ["person", "character"]),
            *entries("headwear", "realkit/people/headwear.py", HEADWEAR, ["person", "clothes", "vietnam"]),
        ],
        "motion": [
            *entries("acting", "realkit/people/motion.py", {k: v[3] for k, v in motion.CLIPS.items()}, ["person", "motion-capture"]),
            *entries("gesture", "realkit/people/moves.py", {k: v[0] for k, v in moves.GESTURES.items()}, ["person", "gesture"]),
            *entries("mood", "realkit/people/acting.py", {k: f"Face: {k}" for k in acting.MOODS}, ["person", "face"]),
            *entries("shot", "realkit/shots.py", SHOT, ["camera"]),
        ],
        "audio": [
            dict(
                id="realistic-sound",
                status="experimental",
                description="Sound identity: levels, ducking and loudness of the style",
                file="src/sound.ts",
                since=None,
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
    known = {e["id"]: e["since"] for part in new["provides"].values() for e in part}
    found = library()
    for e in (e for part in found.values() for e in part):
        e["since"] = known.get(e["id"], new["version"])
    new["provides"].update(found)
    new = json.dumps(new, indent=2, ensure_ascii=False) + "\n"
    if a.check and new != old:
        sys.exit("style.json is out of date: run python manifest.py")
    if new != old:
        with open(MANIFEST, "w", encoding="utf-8") as f:
            f.write(new)
    print(f"style.json: {sum(len(v) for v in json.loads(new)['provides'].values())} resources")


if __name__ == "__main__":
    main()
