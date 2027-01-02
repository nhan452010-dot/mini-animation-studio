"""One gesture each, with the same cast, height and gaze as on the landing."""

from functools import lru_cache

import numpy as np

from film import shot
from shots.s22 import s22_jetty as jetty

HANDS = shot("S23")["hands"]


@lru_cache(1)
def performers():
    _, still = jetty.place()
    from realkit.people.person import Person

    cast = []
    for i, (name, side, scale, centre) in enumerate((("mai", "l", 0.68, jetty.CHILD), ("ong-tu", "r", 1.0, jetty.MAN))):
        hand = HANDS[i]
        duration = hand["duration"]
        person = Person(name, detail=0, seconds=duration + 0.28, fps=30, wind=(0, 0, 0))
        motion = person.stand(at=(0, 0), yaw=180)
        if i:
            motion.lean(np.ones(len(motion.t)), pitch=0.05)
        motion.look(np.array([1.096, 40, 24]), body=0.25)
        target = (np.array(hand["pos"]) - centre) / scale
        sign = -1 if not i else 1
        motion.reach(
            side,
            target,
            duration + 0.1,
            10.0,
            palm=(0, 1, 0.15),
            fingers=(sign * 0.32, 0.05, 1),
            pole=(sign, -0.38, -0.44),
            shape="open",
            ease=duration,
        )
        person.act(motion)
        # The gaze is fixed. Keep the same hair as the still figures, down to individual flyaways.
        v, tri, mat = still[i]
        hair = mat == 6
        ids, faces = np.unique(tri[hair], return_inverse=True)
        cast.append((person, scale, centre, (v[ids], faces.reshape(-1, 3), mat[hair])))
    return cast


@lru_cache(10)
def pose(i, frame):
    person, scale, centre, hair = performers()[i]
    person.show(frame / 30)
    import bpy

    deps = bpy.context.evaluated_depsgraph_get()
    parts = [hair]
    cloth = {g.o.name for g in person.garments + person.rigid}
    for o in person.objects:
        if o.type != "MESH":
            continue
        obj = o.evaluated_get(deps)
        v, tri = jetty.mesh_data(obj.data)
        matrix = np.array(obj.matrix_world)
        v = (v @ matrix[:3, :3].T + matrix[:3, 3]) * scale + centre
        parts.append((v, tri, np.full(len(tri), 5 if o.name in cloth else 4, "i")))
    offset = np.cumsum([0] + [len(a) for a, _, _ in parts])
    return (
        np.vstack([a for a, _, _ in parts]),
        np.vstack([b + o for o, (_, b, _) in zip(offset, parts)]),
        np.concatenate([m for _, _, m in parts]),
    )


def actors(t):
    return [pose(i, round(30 * (0.1 + np.clip(t - k["t"], 0, k["duration"])))) for i, k in enumerate(HANDS)]
