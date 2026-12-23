"""Fire, smoke and dust: recipes for the fluid solver (sim/fluid.cpp) and how each one is lit.

    python -m realkit.effects                 list the elements
    python -m realkit.effects campfire ...    simulate now (scenes do it by themselves on first use)

A simulation runs once per machine and is kept in $REALISTIC_WORK/vol/<name>: meta.json and frames.bin (per frame two lz4 blocks,
density and flame; uint8, value = scale * (q / 255)^2). Same recipe, same pictures: all noise is seeded."""

import hashlib, json, os, subprocess, sys, time
import numpy as np, lz4.block
from . import volumes
from .native import native

LAYER, BALL = 0, 1  # source on the surface below, or in free air
THREADS = os.environ.get("SIM_THREADS", str(os.cpu_count() or 2))


def src(kind, c, r, v=(0, 0, 0), fuel=0, heat=0, soot=0, dust=0, vmix=0, nf=0, ns=0, thr=0.5, div=0, spread=0, rate=20, env=()):
    """One source: centre, half extents (m), velocity (mixed in at vmix 1/s), target values (approached at rate 1/s), noise
    frequency 1/m, noise speed, threshold (higher = patchier), gas expansion 1/s, radial spread, strength over time (t, v, ...)."""
    return [kind, *c, *r, *v, fuel, heat, soot, dust, vmix, nf, ns, thr, div, spread, rate], list(env)


FIRE = dict(
    buoy=20, burn=2.4, rich=0.22, heat=1.5, ysoot=0.55, expn=1.6, rad=1.3, cool=0.4, flup=6, fldn=2.4, conf=0.45, force=14, fscale=0.35
)
FREE = (1,) * 6  # the box is open on all six sides

# name -> solver settings, sources, look. `n` cells of `vox` metres, `org` corner of the box relative to the foot of the element.
# look: ext/fext extinction per metre of smoke/flame, edge: widths over which smoke fades towards the box sides, foot: height below
# which flames thin out unevenly, mip/soft: see volumes.py. `loop` is the usable span in seconds (start, end).
EFFECTS = {
    "campfire": dict(
        about="Camp or cooking fire, about 1 m high",
        glow=0.16,
        loop=(1.0, 8.0),
        smoke=(0.10, 0.09, 0.08),
        cfg=dict(
            vox=0.025,
            n=(64, 64, 112),
            org=(-0.8, -0.8, 0),
            wind=(0.30, 0.1, 0),
            prof=0.2,
            zref=2,
            gust=0.25,
            frames=240,
            ftop=0.4,
            fside=0.2,
            **{**FIRE, "burn": 4.2, "rich": 0.30, "force": 11, "fscale": 0.20, "buoy": 10, "ysoot": 0.12, "fldn": 4.2, "expn": 1.2},
        ),
        src=[src(BALL, (0, 0, 0.10), (0.40, 0.40, 0.12), (0, 0, 0.6), fuel=1, heat=0.6, vmix=6, nf=3.4, ns=1.3, thr=0.50, rate=26)],
        look=dict(fext=2.2, ext=1.4, edge=(0.2, 0.2, 0.2, 0.2, 0, 0.7)),
    ),
    "roof-fire": dict(
        about="Burning roof of a cottage (footprint 9 x 6 m)",
        loop=(1.4, 8.0),
        smoke=(0.085, 0.070, 0.060),
        cfg=dict(
            vox=0.125,
            n=(160, 112, 208),
            org=(-7.5, -8, -2.5),
            wind=(4.5, -1.5, 0),
            prof=0.15,
            zref=6,
            gust=0.2,
            gable=(4.5, 3, 0, 3.8),
            frames=240,
            ftop=9,
            **{**FIRE, "force": 13, "fscale": 0.45, "ysoot": 0.8},
        ),
        src=[
            src(LAYER, (0, 0, 0), (4.5, 3.0, 0.6), (0.6, 0, 2.5), fuel=1, heat=0.6, vmix=5, nf=0.8, ns=1.0, thr=0.52, env=(0, 0.6, 0.4, 1)),
            src(
                LAYER, (0, 0, 0), (4.3, 1.1, 0.6), (0.6, 0, 4.5), fuel=1, heat=0.75, vmix=6, nf=0.7, ns=1.2, thr=0.50, env=(0, 0.5, 0.5, 1)
            ),
        ],
        look=dict(ext=1.5, edge=(0, 9, 5, 2, 2.8, 6)),
    ),
    "window-fire": dict(
        about="Flames out of a window or door towards -y",
        loop=(0.6, 6.6),
        smoke=(0.05, 0.045, 0.04),
        cfg=dict(
            vox=0.05,
            n=(64, 64, 128),
            org=(-1.6, -3.2, -0.6),
            open=(1, 1, 1, 0, 1, 1),
            wind=(0.6, -0.2, 0),
            gust=0.3,
            frames=200,
            warm=1,
            ftop=1.6,
            fside=0.5,
            **{**FIRE, "burn": 3.2, "force": 16, "fscale": 0.22, "ysoot": 0.8},
        ),
        src=[src(BALL, (0, -0.02, 0.1), (0.52, 0.12, 0.62), (0, -3.2, 0.8), fuel=1, heat=0.7, vmix=25, nf=1.6, ns=2.5, thr=0.36)],
        look=dict(),
    ),
    "wildfire": dict(
        about="Fire front in grass or crop, 10 m wide, wind towards +x",
        loop=(1.6, 8.0),
        smoke=(0.10, 0.085, 0.075),
        cfg=dict(vox=0.1, n=(224, 80, 160), org=(-6.4, -4, 0), wind=(5.5, 0, 0), prof=0.22, zref=6, gust=0.18, frames=240, **FIRE),
        src=[
            src(LAYER, (0, 0, 0), (5.2, 1.35, 0.3), (1.5, 0, 2), fuel=1, heat=0.6, vmix=5, nf=0.95, ns=1.1, thr=0.60, env=(0, 0, 0.1, 1)),
            src(
                LAYER,
                (0, 0, 0),
                (4.6, 1.2, 0.5),
                (2, 0, 10),
                fuel=1,
                heat=0.8,
                vmix=14,
                nf=0.55,
                ns=1.4,
                thr=0.50,
                div=1.5,
                env=(0, 0, 0.08, 1, 0.45, 1, 1.1, 0),
            ),
        ],
        look=dict(edge=(0, 6, 1.5, 1.5, 0, 0), foot=1.1),
    ),
    "chimney-smoke": dict(
        about="Thin pale smoke of a hearth, drifting towards +x",
        loop=(0.0, 8.0),
        smoke=(0.80, 0.82, 0.86),
        cfg=dict(
            vox=0.08,
            n=(96, 48, 112),
            org=(-1.6, -1.92, 0),
            wind=(1.1, 0.15, 0),
            prof=0.3,
            zref=6,
            gust=0.25,
            open=FREE,
            frames=240,
            warm=8,
            ftop=2.5,
            fside=0.6,
            sponge=5,
            buoy=5,
            conf=0.5,
            force=5,
            fscale=0.5,
            dforce=1,
            sdec=0.22,
            wsoot=0,
            cool=0.5,
        ),
        src=[src(BALL, (0, 0, 0.16), (0.18, 0.18, 0.16), (0, 0, 1.5), heat=0.35, soot=1.3, vmix=20, nf=2.0, ns=1.4, thr=0.40, rate=30)],
        look=dict(ext=2.8, edge=(0, 2.4, 0.8, 0.8, 0, 2.5)),
    ),
    "smoke-column": dict(
        about="Tall dark smoke of a large fire, about 150 m high",
        loop=(1.0, 8.0),
        smoke=(0.11, 0.095, 0.085),
        cfg=dict(
            vox=0.9,
            n=(112, 64, 176),
            org=(-22, -29, 0),
            wind=(3.4, -0.9, 0),
            prof=0.35,
            zref=50,
            gust=0.2,
            frames=240,
            warm=16,
            sdens=5,
            ftop=55,
            fside=9,
            sponge=6,
            minsub=1,
            **{
                **FIRE,
                "buoy": 22,
                "burn": 1.5,
                "heat": 1.0,
                "ysoot": 0.9,
                "rad": 0.3,
                "cool": 0.03,
                "flup": 3,
                "fldn": 1.2,
                "force": 5,
                "fscale": 5,
                "conf": 0.5,
                "sdec": 0.006,
                "wsoot": 0.15,
            },
        ),
        src=[src(LAYER, (0, 0, 0), (7, 5, 1.8), (0, 0, 9), fuel=0.4, heat=0.8, soot=1.1, vmix=2, nf=0.16, ns=0.5, thr=0.45)],
        look=dict(ext=0.35, edge=(0, 32, 10, 10, 0, 40)),
    ),
    "dust-burst": dict(
        about="Something heavy hits dry ground: one ring of dust, does not loop",
        loop=None,
        smoke=(0.42, 0.33, 0.23),
        cfg=dict(
            vox=0.125,
            n=(160, 160, 56),
            org=(-10, -10, 0),
            wind=(1.5, -0.8, 0),
            prof=0.2,
            zref=4,
            gust=0.3,
            frames=110,
            ftop=1.5,
            fside=1.5,
            buoy=9,
            conf=0.6,
            force=26,
            fscale=0.9,
            ero=7,
            eth=4,
            erad=8,
            etime=0.55,
            wdust=0.55,
            ddec=0.55,
            cool=0.8,
            sdens=2,
        ),
        src=[
            src(
                LAYER,
                (0, 0, 0),
                (2.0, 2.0, 0.5),
                (0, 0, 2),
                dust=1.8,
                heat=0.2,
                vmix=60,
                div=6,
                nf=1.3,
                ns=0,
                thr=0.40,
                rate=30,
                spread=4.5,
                env=(0, 1, 0.16, 1, 0.26, 0),
            ),
            src(
                BALL,
                (0, 0, 0.8),
                (1.5, 1.5, 0.9),
                (0, 0, 8),
                dust=1.4,
                heat=0.4,
                vmix=20,
                nf=1.5,
                ns=0,
                thr=0.50,
                spread=0.35,
                env=(0, 0, 0.1, 0.6, 0.2, 1, 0.4, 0),
            ),
        ],
        look=dict(ext=1.6),
    ),
}
FLAMES = ("campfire", "roof-fire", "window-fire", "wildfire")  # these also light the scene
volumes.LOOK.update({k: e["look"] for k, e in EFFECTS.items()})


def _key(name):
    e = EFFECTS[name]
    return hashlib.md5(repr((e["cfg"], e["src"])).encode()).hexdigest()[:10]


def simulate(name):
    """Run the solver for one element and pack its frames into the cache."""
    cfg, sources = EFFECTS[name]["cfg"], EFFECTS[name]["src"]
    d = f"{volumes.VOL}/{name}"
    os.makedirs(d, exist_ok=True)
    text = lambda v: ",".join(f"{x:g}" for x in v) if isinstance(v, (tuple, list)) else str(v)
    args = [f"{k}={text(v)}" for k, v in cfg.items()]
    for i, (s, env) in enumerate(sources):
        args += [f"s{i}={text(s)}"] + ([f"e{i}={text(env)}"] if env else [])
    n = [int(x) for x in cfg["n"]]
    cells = int(np.prod(n))
    offsets = []
    pos = 0
    t0 = time.time()
    part = f"{d}/frames.{os.getpid()}"
    p = subprocess.Popen(
        [native("fluid"), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "OMP_NUM_THREADS": THREADS, "OMP_WAIT_POLICY": "passive"},
    )
    with open(part, "wb") as f:
        for _ in range(int(cfg["frames"])):
            row = []
            for _ in range(2):
                b = p.stdout.read(cells)
                if len(b) < cells:
                    raise RuntimeError(f"the solver stopped early: {name}")
                c = lz4.block.compress(b, store_size=False)
                f.write(c)
                row += [pos, len(c)]
                pos += len(c)
            offsets.append(row)
    p.wait()
    os.replace(part, f"{d}/frames.bin")
    meta = dict(
        key=_key(name),
        n=n,
        voxel=cfg["vox"],
        origin=list(cfg["org"]),
        up=[0, 0, 1],
        frames=len(offsets),
        sdens=cfg.get("sdens", 1.5),
        sflame=cfg.get("sflame", 1.2),
        offsets=offsets,
    )
    with open(f"{d}/meta.json", "w") as f:
        json.dump(meta, f)
    print(f"simulated {name}: {len(offsets)} frames in {time.time() - t0:.0f} s, {pos / 1e6:.0f} MB", flush=True)


def element(name):
    """The simulated element; simulates it first when the cache is missing or belongs to another recipe."""
    if name not in EFFECTS:
        raise KeyError(f'no effect "{name}"; there are: {", ".join(EFFECTS)}')
    m = f"{volumes.VOL}/{name}/meta.json"
    if not os.path.exists(m) or json.load(open(m)).get("key") != _key(name):
        simulate(name)
    return volumes.Element(name)


def takes(name, t, offset=0.0, speed=1.0):
    """Simulation frames to show at second t: [(frame, weight), ...]. A looping element cross-fades between two passes for a second,
    so a shot can be longer than its simulation. `offset` (s) shifts elements that stand side by side."""
    span = EFFECTS[name]["loop"]
    if span is None:
        return [(t * speed * 30, 1.0)] if t >= 0 else []
    a, b = span
    fade = 1.0
    period = (b - a) - fade
    u = (t * speed + offset) % period
    if u >= fade:
        return [((a + u) * 30, 1.0)]
    w = u / fade
    w = w * w * (3 - 2 * w)
    return [((a + u) * 30, w), ((a + u + period) * 30, 1 - w)]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("\n".join(f"{k:15s} {e['about']}" for k, e in EFFECTS.items()))
    for k in sys.argv[1:]:
        simulate(k)
