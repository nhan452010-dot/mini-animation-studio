"""S17: through the fire. The camera flies low over a river, breaks into the largest shell of the film, passes its seven colours one after another, slows down in the
violet heart, and leaves in an arc while the shell comes down like a willow. The worked example of a shot with a flying camera: read it before you build your own.

A real shot has two functions: prepare(size, quality) does once what is slow, frame(t, size, quality) returns one picture as film.Frame.
Camera, fire and look come from shot.json; nothing here repeats those numbers."""
import numpy as np

from film import Light, Segments, camera_at, sample, shot
from film.camera import Camera
from kits import world
from kits.pyro import api as pyro
from kits.world import valley

S = shot("S17")
SAMPLES = {"look": 12, "draft": 16, "final": 16}
BALL = S["pyro"][0]                                                              # the outermost of the seven layers
LAMP = Light(np.array([0.0, 0.0, 740.0]), np.ones(3), 130.0)                     # for the land the whole shell is one lamp, 130 m thick


def land(t, size, quality):
    """The valley from where the camera is now, in white light: traced once for every picture and kept on disk, so fire and look can change without a new trace."""
    return world.plates("valley", valley.build, camera_at(S, t), size, [LAMP], heart=(0, -700, 0), spp=SAMPLES[quality])


def prepare(size, quality):
    land(S["t0"], size, quality)


def veil(seg: Segments, eye, t) -> Segments:
    """Smoke in the shell swallows the light of what is far behind it. That gives the inside its depth: near threads burn, far ones only glimmer."""
    age = t - BALL["t"]
    heart = np.array(BALL["pos"], float) - [0, 0, BALL["sink"] * 0.6 * max(age - 1.0, 0)]
    r = 1 + BALL["radius"] * (1 - np.exp(-BALL["drag"] * age))
    way = 0.5 * (seg.a + seg.b) - eye
    d = np.linalg.norm(way, axis=1)
    b = (way @ (eye - heart)) / np.maximum(d, 1e-6)
    q = b * b - ((eye - heart) @ (eye - heart) - r * r)
    root = np.sqrt(np.maximum(q, 0))
    inside = np.where(q > 0, np.clip(np.minimum(d, root - b) - np.maximum(0, -b - root), 0, None), 0)
    near = np.clip((d - 2) / 40, 0.0, 1)                                      # a thread that the lens touches would be a flat band across the picture: single sparks ("dust") do that job
    return Segments(seg.a, seg.b, seg.rgb * (1.6 * near * np.exp(-inside / S["look"]["smokeReach"]))[:, None], seg.r, seg.one)


def key(name, t):
    """A value of shot.json that changes during the shot: "iris": [{"t": .., "is": ..}, ..]."""
    return sample([k["t"] for k in S[name]], [k["is"] for k in S[name]], t)


def frame(t, size, quality):
    cam = camera_at(S, t)
    lens = lambda s: (lambda c: Camera(c.pos, c.right, c.up, c.forward, cam.vfov))(camera_at(S, float(np.clip(s, S["t0"], S["t1"] - 1e-3)), jolt=t))
    lights = pyro.lights(S["pyro"], t)
    iris = key("iris", t)                                                        # the lens stops down inside the fire
    view = world.relit(land(t, size, quality), lights, cam, S["look"], own=1.8)
    view.hdr *= key("valley", t)
    puffs = pyro.puffs(S["pyro"], t)
    puffs.density = puffs.density * np.clip(np.linalg.norm(puffs.pos - cam.pos, axis=1) / np.maximum(puffs.r, 1e-6) - 0.4, 0, 1)      # smoke that we enter opens, it does not pop
    shells, dust = ([c for c in S["pyro"] if (c["kind"] == "dust") == k] for k in (False, True))
    shut = key("shutter", t)
    lamps = valley.lanterns(t, key("lanterns", t))
    lamps.one = np.ones(len(lamps.r), np.uint8)                                  # small flames: from this fast a camera each one is a needle of light
    fire = Segments.join([veil(pyro.segments(shells, t, shut), cam.pos, t), pyro.segments(dust, t, shut), lamps])
    half = 0.5 * shut                                               # seconds. Long on the way in: threads of light. Short in the turn, else the sparks smear to ribbons
    out = world.finish(S, t, cam, view, fire, lights, puffs, move=(lens(t - half), lens(t + half)))
    out.hdr *= iris
    return out
