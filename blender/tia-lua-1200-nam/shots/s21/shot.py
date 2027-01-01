"""A single wing above the river. Break up the formation as the volley overtakes it."""
from film import camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s21.s21_flock import leds
from shots.s21.s21_quay import plates

S = shot("S21")


def prepare(size, quality):
    plates(size, quality)


def frame(t, size, quality):
    cam = camera_at(S, t)
    cues = S["pyro"]
    lights = pyro.lights(cues, t)
    view = world.slide(*plates(size, quality), lights, cam, S["look"])
    return world.finish(S, t, cam, view, pyro.segments(cues, t), lights, pyro.puffs(cues, t), paint=leds(t, S["drones"]))
