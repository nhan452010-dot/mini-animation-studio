"""Two people talk on a village lane: one explains, the other listens, nods and laughs. The words come from a narration file of the
studio (REALISTIC_VOICE, see docs/HOW_TO.md); without one nobody speaks and only the gestures play."""

import os
from realkit import Scene
from realkit.people import acting, speech

VOICE = os.environ.get("REALISTIC_VOICE", "")
SECONDS = 8.6


def said(names, at=0.55, gap=0.35):
    """The lines one after another. Their start times are also those of the sound mix."""
    out = []
    for name in names if VOICE else ():
        out.append(speech.Speech(*speech.narration(VOICE, name), at))
        at = out[-1].end + gap
    return out


def scene():
    s = Scene(sky="morning", seconds=SECONDS, wind=(1.2, 0.4), size=(1080, 1920), seed=5)
    s.ground("meadow", paths=[[(-3, -6), (0.5, 3), (3, 14), (2, 30)]], width=2.6, hills=0.25)
    s.house("cottage", at=(-5.5, 17), yaw=20, chimney=True)
    s.tree("oak", at=(8.5, 19))
    s.tree("ash", at=(-12, 27))
    s.tree("shrub", at=(3.4, 10))
    s.woods(lambda x, y: y > 60, n=700, area=(-160, 160, 60, 260))

    nam, lan = s.person("nam"), s.person("lan")
    here, there = dict(at=(-0.47, 3.6), yaw=52), dict(at=(0.50, 3.75), yaw=-50)
    lines = said(("question", "white-light"))
    end = lines[-1].end if lines else 6.5

    s.lamp(at=(1.6, 0.3, 2.3), to=(-0.4, 3.6, 1.3), strength=0.9)  # his face is on the shady side

    # he: a still pose, the gestures of a recorded talker, eyes on her and once on us
    m, talk = nam.stand(**here), nam.play("talk", start=0.2, keep_place=True, **here)
    m.upper_from(talk, 0.35 * m.span(0.4, end)).arms_from(talk, 0.62 * m.span(0.5, end, ease=0.5)).sway(0.8, 1).breathe()
    # she: a recorded listener
    w, hear = lan.stand(**there), lan.play("listen", keep_place=True, **there)
    w.upper_from(hear, 0.4 + 0 * w.t).sway(1.0, 2).breathe(phase=0.4)

    w.look(m.eyes()).nod([3.0, 5.2], [0.9, 0.6]).plant().fingers(seed=3)
    m.look(w.eyes()).look((0.0, 0.0, 1.5), 3.3, 4.6)
    for q in lines:
        m.nod(*zip(*q.accents(0.25)))
    m.plant().hand("l", "explain", 0.6, end).hand("r", "explain", 0.6, end).fingers()

    f = acting.Face(m.t, seed=4).look(m.gaze).feel("friendly").feel("thinking", 0.6, 2.4, amount=0.5).feel("happy", end, 99)
    for q in lines:
        f.say(q)
    nam.act(m, f)
    f = acting.Face(w.t, seed=9).look(w.gaze)
    f.feel("friendly", amount=0.6).feel("surprised", 2.6, 4.2, amount=0.45).feel("laughing", end + 0.1, 99, amount=0.8)
    lan.act(w, f)
    return s.camera(at=(0.0, 0.0, 1.45), to=(0.02, 3.7, 1.27), vfov=32)
