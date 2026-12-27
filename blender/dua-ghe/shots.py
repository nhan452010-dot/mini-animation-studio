"""One small scene file for each shot, so that render.py keeps the pictures of a shot as long as nothing that it uses has changed.

python shots.py FOLDER [SHOT...]      # -> FOLDER/5.py ...; then: realistic render.py FOLDER/5.py --preset draft --clip 5.mp4 --jobs 2"""

import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = ("race.py", "chop.py", "take.py", "wash.py", "engine.py", "timing.py", "words.py")
FILM = ("1a", "1b", "2", "3a", "3b", "3c", "4", "5", "6", "6a", "6b", "7a", "7b", "8", "9", "9b", "10", "10b", "11", "12")


def main(folder, *shots):
    os.makedirs(folder, exist_ok=True)
    pieces = re.split(r"\n\n\n(?=def |[A-Z]|# ---)", open(f"{HERE}/board.py").read())
    common = "".join(p for p in pieces if "def scene_" not in p) + "".join(open(f"{HERE}/{k}").read() for k in KIT)
    for shot in shots or FILM:
        own = "".join(p for p in pieces if f"def scene_{shot}()" in p)
        key = hashlib.sha1((common + own).encode()).hexdigest()
        with open(f"{folder}/{shot}.py", "w") as q:
            q.write(f'# {key}\nimport os\nimport sys\n\nos.environ["RACE_SHOT"] = "{shot}"\nsys.path.insert(0, "{HERE}")\nfrom board import scene  # noqa: E402, F401\n')


if __name__ == "__main__":
    main(*sys.argv[1:])
