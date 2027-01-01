"""Dive between two fans of stays and through four curtains."""
from film import camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s20.s20_span import traced

S = shot("S20")
SHUTTER = 1 / 60


def prepare(size, quality):
    traced(camera_at(S, S["t0"]), size)


def frame(t, size, quality):
    cam = camera_at(S, t)
    move = tuple(camera_at(S, t + dt, jolt=t) for dt in (-SHUTTER/2, SHUTTER/2))
    cues = [c for c in S["pyro"] if c["kind"] == "fountain"]
    return world.finish(S, t, cam, traced(cam, size), pyro.segments(cues, t, SHUTTER), move=move)
