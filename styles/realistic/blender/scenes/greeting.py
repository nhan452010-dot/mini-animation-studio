"""Two people on a village lane: he asks something, she is surprised, shrugs and laughs. Sample scene for people, see docs/HOW_TO.md.

The words come from a narration file of the studio: REALISTIC_VOICE=narration.json, line "question". Without it he only gestures."""

import os
from realkit import Scene
from realkit.people import acting, speech

VOICE = os.environ.get("REALISTIC_VOICE", "")
LINE, AT = "question", 0.45  # the sound mix starts the recording at the same second


def scene():
    s = Scene(sky="morning", seconds=5.4, wind=(1.2, 0.4), size=(1080, 1920), seed=5)
    s.ground("meadow", paths=[[(-3, -6), (0.5, 3), (3, 14), (2, 30)]], width=2.6, hills=0.25)
    s.house("cottage", at=(-5.5, 17), yaw=20, chimney=True)
    s.tree("oak", at=(8.5, 19))
    s.tree("ash", at=(-12, 27))
    s.tree("shrub", at=(3.4, 10))
    s.woods(lambda x, y: y > 60, n=700, area=(-160, 160, 60, 260))

    nam, lan = s.person("nam"), s.person("lan")
    here, there = dict(at=(-0.42, 3.6), yaw=52), dict(at=(0.42, 3.72), yaw=-50)
    s.lamp(at=(1.6, 0.3, 2.3), to=(-0.4, 3.6, 1.3), strength=0.6)  # his face is on the shady side
    line = speech.Speech(*speech.narration(VOICE, LINE), AT) if VOICE else None
    end = line.end if line else 2.5

    # a calm pose of each, with the gestures of recorded people on top
    him, talk = nam.stand(**here), nam.play("talk", start=0.2, keep_place=True, **here)
    him.upper_from(talk, 0.35 * him.span(0.3, end)).arms_from(talk, 0.5 * him.span(0.4, end, ease=0.4)).sway(0.8, 1).breathe()
    her, shrug = lan.stand(**there), lan.play("shrug", start=0.0, rate=1.0, keep_place=True, **there)
    her.upper_from(shrug, 0.8 * her.span(end + 0.1, 4.6)).arms_from(shrug, her.span(end + 0.1, 4.5, ease=0.4)).sway(1.0, 2).breathe(
        phase=0.4
    )

    # they look at each other; he nods on the stressed words, she turns to us at the end
    her.look(him.eyes()).look((0.0, 0.0, 1.45), 4.2, 9).plant().hand("l", "open", end, 4.4).hand("r", "open", end, 4.4).fingers(seed=3)
    him.look(her.eyes())
    if line:
        him.nod(*zip(*line.accents(0.25)))
    him.plant().hand("l", "explain", 0.5, end).hand("r", "explain", 0.5, end).fingers()

    face = acting.Face(him.t, seed=4).look(him.gaze).feel("friendly").feel("thinking", 0.5, end, amount=0.5).feel("happy", end + 0.9, 9)
    nam.act(him, face.say(line) if line else face)
    face = acting.Face(her.t, seed=9).look(her.gaze)
    face.feel("friendly", amount=0.6).feel("surprised", 1.6, end + 0.3, amount=0.6).feel("doubtful", end + 0.3, 3.7, amount=0.9)
    lan.act(her, face.feel("laughing", 3.8, 9, amount=0.85))
    return s.camera(at=(0.0, 0.0, 1.45), to=(0.0, 3.7, 1.22), vfov=36)
