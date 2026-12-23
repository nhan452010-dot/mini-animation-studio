"""Single source of truth for the edit: shot times, cameras, light, wind, dragon flight and event cues. World metres, seconds, 30 fps, 1440x2560.

World frame: see assets/world.py (+y up the slope towards the village, z up, height(x, y) = ground)."""
import numpy as np
from assets import world as w

FPS, W, H = 30, 1440, 2560
#            start  end    what
SHOTS = dict(S01=(0.0, 5.0), S02=(5.0, 9.5), S03=(9.5, 14.0), S04=(14.0, 17.0), S05=(17.0, 21.5), S06=(21.5, 24.5), S07=(24.5, 30.0), S08=(30.0, 35.5), S09=(35.5, 39.5), S10=(39.5, 46.5))
BLACK = 45.8      # the dragon's light and the last embers are gone: black until the end
# direction to the sun per shot (azimuth from +y towards +x, elevation), sun and sky gains relative to the clear golden morning
LIGHT = dict(S01=dict(sun=(-104, 20), ksun=1.0, ksky=1.0), S02=dict(sun=(-104, 20), ksun=1.0, ksky=1.0), S03=dict(sun=(-157, 27), ksun=1.0, ksky=1.0), S04=dict(sun=(-104, 20), ksun=.55, ksky=.8), S05=dict(sun=(-104, 20), ksun=.28, ksky=.55),
             S06=dict(sun=(-104, 20), ksun=.30, ksky=.60), S07=dict(sun=(-104, 20), ksun=.24, ksky=.5), S08=dict(sun=(-157, 27), ksun=.18, ksky=.42), S09=dict(sun=(-157, 27), ksun=.12, ksky=.38), S10=dict(sun=(-157, 27), ksun=.12, ksky=.38))
# mean wind (m/s) as (x, y); the dragon's downwash comes on top in S04, S06, S07 and S09
WIND = dict(S01=(3.0, -.4), S02=(3.0, -.4), S03=(2.0, -.3), S04=(3.5, -7.0), S05=(4.0, -6.0), S06=(4.0, -9.0), S07=(5.5, -2.0), S08=(4.5, -1.5), S09=(4.0, -2.0), S10=(3.0, -1.0))
# harvested patch beside the lane: x0, x1, y0, y1 (stubble, swaths, stooks); uncut barley everywhere else for y < 124 outside the lane
PATCH = (-3.2, 9.5, 45.0, 64.0)


def ease(t): t = np.clip(t, 0, 1); return t * t * t * (t * (6 * t - 15) + 10)
def lerp(a, b, t): return np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * t
def gz(x, y): return float(w.height(x, y))
def ramp(y): return float(10.5 * w.S(18, 138, y) + 15.5 * w.S(118, 222, y))      # the slope without bumps: flight paths must be smooth


def dragon_path(shot, t):
    """Body centre (shoulder height) and heading of the dragon at local time t; None when it is not in the shot."""
    if shot == "S04": z = 113 - 17 * min(t, 1.5); y = 180 - 76 * t; h = z - ramp(y); return np.array([8 - 7 * t - .46 * h, y, z]), (-.09, -.97, -.2 if t < 1.5 else 0)      # always above the frame: only its shadow (light from azimuth -60, elevation 62) sweeps over village and field, over the camera at t = 1.45
    if shot == "S05": u = float(np.clip((t - .6) / 3.9, 0, 1)); k = 1.55 * u - .55 * u * u; v = np.array([-41, -410, -202.]); return lerp((44, 560, 268), (3, 150, 66), k), tuple(v / np.linalg.norm(v))      # out of the storm clouds, straight at the village, braking at the end
    if shot == "S06": d = 57.6 - 48.0 * t; return np.array([2.2 - 1.6 * t, 38 + d, gz(0, 38) + 14.8 + (22 * (max(d, 0) / 57.6) ** 1.6 if d > 0 else 9 * (-d / 60) ** 1.4)]), (-.03, -1, 0)      # overhead at t = 1.2
    if shot == "S07": y = 202.6 - 22.6 * t; return np.array([6.5 - 5.5 * ease(t / 5.0), y, ramp(y) + gz(0, 160) - ramp(160) + 22 + 24 * (1 - ease(t / 2.4))]), (-.05, -.98, -.12)      # strafing run: the mouth stays about 26 m behind the point that burns
    if shot == "S08": u = t / 5.5; return np.array([-45 + 94 * u, 235 - 11 * u, 67 - 5 * np.sin(np.pi * u)]), (.99, -.12, 0)       # silhouette in the smoke behind the church
    if shot == "S09": k = ease((t - .15) / 1.0); return np.array([1.0, 164.7 - 4.7 * k, gz(1.0, 160) + ramp(160 + 4.7 * (1 - k)) - ramp(160) + 7.95 - .5 * np.exp(-((t - .42) / .16) ** 2) - .7 * np.exp(-((t - 1.12) / .18) ** 2)]), (0, -1, 0)      # two heavy steps down the lane towards the camera
    if shot == "S10": return np.array([1.0, 158.8, gz(1.0, 160) + 7.75]), (0, -1, 0)
    return None


def camera(shot, t):
    """(position, look-at target, vertical field of view in degrees) without the hand-held shake that the compositor adds."""
    d = 4.5 if shot == "S10" else SHOTS[shot][1] - SHOTS[shot][0]; u = min(t / d, 1.0); e = ease(u)      # S10: the camera stands still once it is inside the fire
    if shot == "S01": p = lerp((-1.3, -2.0, gz(-1, -2) + .60), (-.5, 1.6, gz(-.5, 1.6) + 1.62), ease(u * .96 + .02)); return p, lerp((-.5, 150, 21.0), (0, 150, 24.0), e), 40 - 1.5 * e
    if shot == "S02": p = lerp((.7, 42.2, gz(.7, 42.2) + 1.28), (.35, 42.5, gz(.35, 42.5) + 1.34), e); return p, lerp((.4, 62, 6.0), (.15, 62, 6.15), e), 44
    if shot == "S03": p = lerp((-.42, 128.6, gz(-.4, 128.6) + 1.53), (-.33, 129.75, gz(-.33, 129.75) + 1.55), e); return p, lerp((.6, 165, 19.3), (.6, 165, 19.6), e), 58      # short moves: the plate was seen from the middle of the path
    if shot == "S04": p = np.array([.2, 41.2, gz(.2, 41.2) + 1.38]); k = ease((t - 1.7) / 1.3); return p, lerp((.3, 120, 17.0), (.4, 120, 46.0), k), 48
    if shot == "S05":
        p = np.array([.2, 41.0, gz(.2, 41) + 1.30]); c, _ = dragon_path(shot, max(t, .6)); a = p + np.array([.3, 100, 30.]); k = ease(t / 1.5); return p, lerp(a, c * np.array([.3, 1, 1]) - np.array([0, 0, 8.]), k), 50 - 4 * ease((t - 1.) / 3)
    if shot == "S06":
        p = np.array([.1, 38.0, gz(.1, 38) + .50]); c, _ = dragon_path(shot, t); el = np.degrees(np.arctan2(c[2] - p[2], c[1] - p[1])); el = np.clip(el, 20, 80) if c[1] > p[1] else 80; k = 80 - 57 * ease((t - 1.30) / 1.10) if t > 1.2 else min(el, 80); f = np.radians(k); return p, p + np.array([.01, np.cos(f), np.sin(f)]) * 50, 62
    if shot == "S07": p = np.array([.8, 21.5, gz(.8, 21.5) + 1.50]); return p, lerp((.8, 120, 27.5), (.5, 120, 23.0), e), 54
    if shot == "S08": p = lerp((-.32, 130.2, gz(-.32, 130.2) + 1.36), (-.36, 129.1, gz(-.36, 129.1) + 1.32), u); return p, lerp((.6, 165, 20.6), (.5, 165, 21.4), e), 62
    if shot == "S09": p = np.array([1.4, 143.7, gz(1.4, 143.7) + .34]); k = ease((t - 1.35) / 2.0); return p, lerp((1.0, 165.5, gz(1, 161.5) + 1.6), (1.0, 159.5, gz(1, 161.5) + 21.0), k), 64
    if shot == "S10": p = lerp((1.3, 138.2, gz(1.3, 138.2) + .95), (1.3, 138.8, gz(1.3, 138.8) + 1.0), e); return p, lerp((1.0, 152.6, gz(1, 150.6) + 9.5), (1.0, 152.6, gz(1, 150.6) + 3.4), ease(t / 2.6)), 50
    raise KeyError(shot)


def cam_matrix(pos, target, roll=0.0):
    """Rows: right, up, forward."""
    f = np.asarray(target, float) - pos; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f); c, s = np.cos(roll), np.sin(roll); return np.stack([c * r + s * u, -s * r + c * u, f])


def fpx(vfov, h=H): return h / 2 / np.tan(np.radians(vfov) / 2)


# sound and picture must agree on these moments: (global time s, name, details)
CUES = [(0.0, "ambience_field", "light wind in barley, skylarks, distant windmill creak, faint village"), (3.2, "church_bell", "one far bell stroke"), (5.0, "scythe", "strokes at 5.2 6.5 (then the farmer stops to wave)"), (6.9, "greeting", "warm murmured hello, two voices, no words"), (9.5, "ambience_village", "hens, footsteps on dirt, broom, chatter, cart wheel, children laughing"),
        (14.0, "wind_turns", "birds stop, wind swells, barley hisses, low sub rumble grows"), (15.3, "shadow_pass", "deep whoomph of air as the shadow crosses"), (17.6, "distant_roar", "first roar inside the clouds"), (19.4, "wing_beats", "heavy wing whooshes getting closer: 19.4 20.3 21.1"), (21.6, "dive", "rising air scream"), (22.75, "flyover", "huge doppler pass over the camera, leather snap, sub drop"), (23.0, "downwash", "wind blast, straw and grit flying, cloth flapping"),
        (24.9, "roar", "full roar"), (25.4, "breath", "fire jet until 30.0, roaring gas flame"), (25.9, "ignitions", "field catches fire: thumps at the times of IGNITE + LAG"), (26.0, "crowd_panic", "people shouting and running, no words"), (30.0, "village_burning", "big fire bed, crackle, timber pops, screams, bell ringing wildly"), (33.0, "roof_collapse", "beams crack, crash, ember burst"), (35.8, "claw_1", "impact: earth slam, stones, sub"), (36.5, "claw_2", "second impact, closer"), (37.35, "growl", "it rears up and roars, fire bursts out of its wounds"),
        (39.8, "claw_3", "it drops from its hind legs onto both wing claws: the heaviest impact"), (40.1, "growl_2", "rumble rising"), (41.6, "inhale", "air sucked in, embers rattling"), (42.45, "final_fire", "flame bursts at the camera and swallows everything"), (44.0, "fire_dies", "the breath ends, the fire on the lens burns out in scraps"), (44.3, "stare", "the dragon in the dark, lit by its violet fire: ringing ears, two heart beats, a slow breath, ticking embers"), (45.6, "light_out", "its light goes out on one deep stroke"), (BLACK, "cut_to_black", "last embers go out, the stroke rings until the end")]
IGNITE = [(25.9, 4.0, 128), (26.5, 3.0, 112), (27.1, 2.4, 97), (27.7, 1.6, 83), (28.3, 1.0, 70), (28.9, .6, 59), (29.4, .2, 49)]     # global time, x, y where the breath touches the field in S07
LAG = .42      # s from there to the first flames of the field
