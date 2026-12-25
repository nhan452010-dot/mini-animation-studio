"""Framings and camera moves that held up in a finished film. A framing is what Scene.camera takes: dict(at, to, vfov).

    face = p.eyes()                                        # where the eyes are at second 0, in the world; after p.perform
    s.lamp(**shots.key(face)).camera(**shots.on(face, "chest"))
    s.camera(move=shots.cut_to(shots.on(face, "chest"), shots.wide(face), 1.2, 2.0))     # the camera flies from one to the other
    s.camera(move=shots.push(shots.on(face, "waist"), 0, 3))

A moving camera renders the whole picture for every frame; a fixed one only what moves. On the river, where water and people fill the
picture, both cost the same; on land a fixed camera is many times cheaper.

For a tall picture (9:16): the eyes lie a little above the middle, so that title words fit above and subtitles below."""

import numpy as np
from .geo import rot, smooth

# name -> (metres from the face, vertical angle, metres the target lies below the eyes), at 9:16
SIZES = {
    "close": (1.9, 27.0, 0.06),  # head and shoulders: a face that changes its mind
    "chest": (2.4, 34.0, 0.10),  # one person who talks, hands just in the picture
    "waist": (2.6, 38.0, 0.16),  # talks with the hands
    "body": (3.4, 42.0, 0.30),  # jumps, cheers, has something at the feet
    "full": (4.6, 46.0, 0.70),  # head to toe with the place around
}


def on(face, size="chest", side=0.25, low=0.12, around=0.0):
    """One person. face: the eyes, in the world. side: how far the camera stands to the right (metres at 2.5 m distance); low: how far below
    the eyes, which makes people funnier and grander, negative looks down on them. around: degrees that the whole camera walks round the
    person to the right; 0 stands on the side of -y."""
    d, vfov, below = SIZES[size]
    k = d / 2.5
    away = rot((0, 0, 1), np.radians(around)) @ np.array([side * k, -d, -low * k])
    face = np.asarray(face, float)
    return dict(at=face + away, to=face - [0, 0, below], vfov=vfov)


def two(a, b, vfov=44.0, side=0.0, low=0.05, room=1.35):
    """Two people side by side. In a tall picture that needs a camera far away; if they stand more than a metre apart, take past(). a, b:
    their eyes. The camera stands on the side of -y, far enough for both. room: 1 puts the faces at the edges."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    c = (a + b) / 2
    half = abs(a[0] - b[0]) / 2 + 0.22
    d = room * half / np.tan(np.radians(vfov) / 2) * 16 / 9 + abs(a[1] - b[1]) / 2
    return dict(at=c + [side, -d, -low], to=c - [0, 0, 0.06 * d], vfov=vfov)


def past(near, far, size="waist", apart=11.0, low=0.10):
    """Two people one behind the other, which fills a tall picture better than side by side: `near` large, `far` smaller beside them. near,
    far: their eyes. apart: degrees between the two faces. Turn the near one a little to the far one (Motion.look), or both to us."""
    d, vfov, below = SIZES[size]
    near, far = np.asarray(near, float), np.asarray(far, float)
    v = (near - far) * [1, 1, 0]
    away = float(np.linalg.norm(v))
    turns = np.radians(np.arange(2.0, 120.0))
    seen = np.degrees(np.arctan2(away * np.sin(turns), d + away * np.cos(turns)))
    a = float(turns[np.argmin(np.abs(seen - apart))])
    places = [near + rot((0, 0, 1), k * a) @ v / away * d - [0, 0, low] for k in (1, -1)]
    at = min(places, key=lambda q: q[1])  # the one in front, on the side of -y
    to_near, to_far = (np.arctan2(*(q - at)[:2]) for q in (near, far))
    aim = to_near + 0.32 * (to_far - to_near)
    return dict(at=at, to=at + [d * np.sin(aim), d * np.cos(aim), near[2] - below - at[2]], vfov=vfov)


def wide(face, back=3.5, up=0.3, vfov=52.0, side=0.6):
    """The person in the place: for the end of a joke that needs the whole picture."""
    face = np.asarray(face, float)
    return dict(at=face + [side, -back - 2.0, up], to=face + [0, 0, 0.1], vfov=vfov)


def cut_to(first, last, a, b):
    """The camera flies from one framing to another between seconds a and b. In less than a second it is a joke, in more than two a look around."""

    def move(t):
        w = float(smooth(a, b, t))
        at, to = (np.asarray(first[k], float) * (1 - w) + np.asarray(last[k], float) * w for k in ("at", "to"))
        return at, to, first["vfov"] * (1 - w) + last["vfov"] * w

    return move


def push(shot, a, b, amount=0.18):
    """Slowly closer (amount > 0) or away: the share of the distance between seconds a and b."""
    at, to = np.asarray(shot["at"], float), np.asarray(shot["to"], float)
    return cut_to(shot, dict(shot, at=at + (to - at) * amount), a, b)


def rise(shot, start, a, b, vfov=21.0, back=1.0):
    """Begins close on a thing at `start`, then travels to the framing: the reveal of who or what is there."""
    start, at = np.asarray(start, float), np.asarray(shot["at"], float)
    return cut_to(dict(at=at + [0, 0, 0.5 * (start[2] - shot["to"][2])] - [0, back, 0], to=start, vfov=vfov), shot, a, b)


def drift(shot, speed=(0.10, 0.0, 0.0)):
    """A camera that glides sideways, metres a second, and keeps looking at the same place."""
    at, to, v = np.asarray(shot["at"], float), np.asarray(shot["to"], float), np.asarray(speed, float)
    return lambda t: (at + v * t, to, shot["vfov"])


def follow(shot, path):
    """The camera goes along with somebody. path: function second -> how far they are from where they were at second 0."""
    at, to = np.asarray(shot["at"], float), np.asarray(shot["to"], float)
    return lambda t: (at + path(t), to + path(t), shot["vfov"])


def key(face, strength=0.6, side=0.6, up=0.4, far=2.0):
    """Film light for a face, as Scene.lamp takes it: from the side of the camera, a little above. strength: 0.4 to 0.9 in the open, 3 under a
    palm-leaf hat or with the sun behind."""
    face = np.asarray(face, float)
    return dict(at=face + [side, -far, up], to=face, strength=strength)
