"""The floating market of Cai Rang on a hazy morning: trading boats with their sales poles, a noodle boat, a rower crossing the lane.

    REALISTIC_VIEW=noodles python render.py scenes/market.py --still 2 --out look.png     # another camera of delta/market.py"""

import os
import numpy as np
from realkit import Scene
from realkit.delta.market import VIEWS, WIND, crew, floating_market

VIEW = os.environ.get("REALISTIC_VIEW", "lane")
PUSH = np.array([0.05, 0.16, 0.0])  # metres a second


def scene():
    s = Scene(sky="hazy", seconds=4, wind=WIND, size=(1080, 1920))
    crew(s, floating_market(s))
    v = VIEWS[VIEW]
    if VIEW != "lane":
        return s.camera(**v)
    return s.camera(move=lambda t: (np.array(v["at"]) + PUSH * t, np.array(v["to"]) + PUSH * t, v["vfov"]))
