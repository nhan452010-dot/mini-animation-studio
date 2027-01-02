"""Two positions on the promenade. Only the shells light the people and the far bank."""
from functools import lru_cache

import numpy as np

from film import Light, camera_at, shot
from kits import world
from kits.world import people

S = shot('S21')
CAST = ['watch', 'watch2', 'child', 'cheer', 'point', 'clap', 'wave', 'heart']


def build(scene):
    from realkit import bl, geo

    rng = np.random.default_rng(71)
    quay = geo.Geo()
    panes = geo.Geo()
    stone = bl.material("basalt", lambda n: n.out(n.bsdf("diffuse", (.075, .09, .12, 1))))
    glass = bl.material("glass", lambda n: n.out(n.principled(Base_Color=(.045, .065, .09, 1), Metallic=.36, Roughness=.32)))
    lamps = [bl.material("window", lambda n: n.out(n.bsdf("emit", (*tone, 1), power)))
             for tone in ((1., .58, .26), (.48, .77, 1.), (1., .85, .64)) for power in (.32, 1.7, 4.)]
    quay.add(*geo.box(140, 75, 2, center=(0, -427, -.06)))
    quay.add(*geo.box(2400, 450, 4, center=(0, 435, 1)))
    for row in range(2):
        for x in np.arange(-650, 650, 20):
            y = 215 + row * 64 + rng.uniform(0, 14)
            w = rng.uniform(11, 19)
            h = int(rng.uniform(4, 10) + rng.uniform() ** 5 * (18 + row*10)) * 3.4
            quay.add(*geo.box(w, 22, h, center=(x, y+11, h/2+3)), mat=1)
            quay.add(*geo.box(.63*w, 14, rng.uniform(2, 7), center=(x, y+10, h+3)), mat=1)
            hue = rng.integers(3)
            for z in np.arange(5, h+2, 3.4):
                for u in np.arange(x-w/2+1.5, x+w/2-1., 2.7):
                    if rng.random() < .28:
                        k = hue if rng.random() < .8 else rng.integers(3)
                        panes.add(((u-1,y-.1,z),(u+1,y-.1,z),(u+1,y-.1,z+1.55),(u-1,y-.1,z+1.55)), quads=[[0,1,2,3]], mat=3*k+int(3*rng.random()**2))
    for x in range(-600, 600, 12):
        panes.add(*geo.box(.8, .7, .75, center=(x, 210, 4)), mat=2)
    bl.obj("waterfront", bl.mesh("quay", quay, [stone, glass], smooth=False))
    bl.obj("occupied rooms", bl.mesh("windows", panes, lamps, smooth=False), lightgroup="own")
    world.river([(-1600,-391), (1600,-391), (1600,211), (-1600,211)])
    cast = people.figures(CAST)
    places = [(x+rng.uniform(-.25,.25), y+rng.uniform(-.7,.7), .94)
              for y in (-392, -397, -402) for x in np.arange(-29,29,1.12)
              if rng.random() < .71 and abs(x) > (1.8 if y > -400 else 4)]
    people.crowd("spectators", cast, places, rng.uniform(-26,26,len(places)), seed=721)


@lru_cache(1)
def plates(size, quality):
    # Cluster by horizontal position, keeping the two banks of colour distinct.
    centres = np.array([c["pos"] for c in S["pyro"] if c["kind"] == "shell"])
    places = [Light(group.mean(0), np.ones(3), 42.) for group in np.array_split(centres[centres[:,0].argsort()], 3)]
    return [world.plates("s21", build, camera_at(S, t), size, places, heart=(0, -394, 2), spp={"look":24, "draft":48, "final":96}[quality])
            for t in (S["t0"], S["t1"])]
