"""Recipes of the effect library and the driver that simulates them into the cache: python sim/elements.py wildfire_a [frames=60] [key=value ...]

Cache of one element: meta.json (size, origin, voxel, scales, offsets) + frames.bin (per frame lz4 blocks: density grid, flame grid; uint8, value = scale * (q / 255)^2, z fastest)."""
import json, os, subprocess, sys, time
import numpy as np, lz4.block

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.environ.get("DRAGON_WORK", "/home/user/work/dragon"); VOL = OUT + "/vol"; THREADS = os.environ.get("SIM_THREADS", "2")
LAYER, BALL, SPRAY = 0, 1, 2


def src(kind, c, r, v=(0, 0, 0), fuel=0, heat=0, soot=0, dust=0, vmix=0, nf=0, ns=0, thr=.5, div=0, spread=0, rate=20, env=()):
    """One source: centre, half extents, velocity (mixed in at vmix 1/s), target values (approached at rate 1/s), noise frequency 1/m, noise speed, threshold (higher = patchier), gas expansion 1/s, radial spread, strength envelope (t, v, ...)."""
    return [kind, *c, *r, *v, fuel, heat, soot, dust, vmix, nf, ns, thr, div, spread, rate], list(env)


FIRE = dict(buoy=20, burn=2.4, rich=.22, heat=1.5, ysoot=.55, expn=1.6, rad=1.3, cool=.4, flup=6, fldn=2.4, conf=.45, force=14, fscale=.35)
WILD = dict(vox=.1, n=(224, 80, 160), org=(-6.4, -4, 0), wind=(5.5, 0, 0), prof=.22, zref=6, gust=.18, frames=240, **FIRE)
wild = lambda dx: [src(LAYER, (dx, 0, 0), (5.2, 1.35, .3), (1.5, 0, 2), fuel=1, heat=.6, vmix=5, nf=.95, ns=1.1, thr=.60, env=(0, 0, .1, 1)),
                   src(LAYER, (dx, 0, 0), (4.6, 1.2, .5), (2, 0, 10), fuel=1, heat=.8, vmix=14, nf=.55, ns=1.4, thr=.50, div=1.5, env=(0, 0, .08, 1, .45, 1, 1.1, 0))]
ROOFX = dict(vox=.125, n=(128, 168, 208), org=(-8, -6.5, -2.5), wind=(1.5, 4.5, 0), prof=.15, zref=6, gust=.2, gable=(4.5, 3, 0, 3.8), frames=240, ftop=9, **{**FIRE, "force": 13, "fscale": .45, "ysoot": .8})      # the same roof with the wind across the ridge
roofx = lambda d, k: [src(LAYER, (d, 0, 0), (4.5, 3.0, .6), (0, .6, 2.5), fuel=1, heat=.6, vmix=5, nf=.8 * k, ns=1.0, thr=.52, env=(0, .6, .4, 1)), src(LAYER, (-d, 0, 0), (4.3, 1.1, .6), (0, .6, 4.5), fuel=1, heat=.75, vmix=6, nf=.7 * k, ns=1.2, thr=.50, env=(0, .5, .5, 1))]
RECIPES = dict(
    roofx=(ROOFX, roofx(0, 1)), roofy=(dict(ROOFX, gust=.28, fscale=.55), roofx(.4, .84)),
    wildfire_a=(WILD, wild(0)),
    wildfire_b=(dict(WILD, gust=.24, fscale=.42), [[[*w[0][:1], w[0][1] + .35, w[0][2] - .2, *w[0][3:15], w[0][15] * .85, w[0][16] * 1.2, *w[0][17:]], w[1]] for w in wild(.2)]),
    roof=(dict(vox=.125, n=(160, 112, 208), org=(-7.5, -8, -2.5), wind=(4.5, -1.5, 0), prof=.15, zref=6, gust=.2, gable=(4.5, 3, 0, 3.8), frames=240, ftop=9, **{**FIRE, "force": 13, "fscale": .45, "ysoot": .8}),
          [src(LAYER, (0, 0, 0), (4.5, 3.0, .6), (.6, 0, 2.5), fuel=1, heat=.6, vmix=5, nf=.8, ns=1.0, thr=.52, env=(0, .6, .4, 1)),
           src(LAYER, (0, 0, 0), (4.3, 1.1, .6), (.6, 0, 4.5), fuel=1, heat=.75, vmix=6, nf=.7, ns=1.2, thr=.50, env=(0, .5, .5, 1))]),
    window=(dict(vox=.05, n=(64, 64, 128), org=(-1.6, -3.2, -.6), open=(1, 1, 1, 0, 1, 1), wind=(.6, -.2, 0), gust=.3, frames=200, warm=1, ftop=1.6, fside=.5, **{**FIRE, "burn": 3.2, "force": 16, "fscale": .22, "ysoot": .8}),
            [src(BALL, (0, -.02, .1), (.52, .12, .62), (0, -3.2, .8), fuel=1, heat=.7, vmix=25, nf=1.6, ns=2.5, thr=.36)]),
    column=(dict(vox=.9, n=(112, 64, 176), org=(-22, -29, 0), wind=(3.4, -.9, 0), prof=.35, zref=50, gust=.2, frames=240, warm=16, sdens=5, ftop=55, fside=9, sponge=6, minsub=1, **{**FIRE, "buoy": 22, "burn": 1.5, "heat": 1.0, "ysoot": .9, "rad": .3, "cool": .03, "flup": 3, "fldn": 1.2, "force": 5, "fscale": 5, "conf": .5, "sdec": .006, "wsoot": .15}),
            [src(LAYER, (0, 0, 0), (7, 5, 1.8), (0, 0, 9), fuel=.4, heat=.8, soot=1.1, vmix=2, nf=.16, ns=.5, thr=.45)]),
    breath=(dict(vox=.135, n=(320, 112, 144), org=(-1.2, -7.56, -6.5), up=(-.707, 0, .707), wind=(-12, 0, 0), gust=.05, open=(1,) * 6, frames=170, maxsub=5, cfl=3.5, ftop=1.5, fside=1.5, **{**FIRE, "burn": 1.9, "force": 45, "fscale": .6, "conf": .5, "ysoot": .7, "expn": 1.4, "flup": 7, "fldn": 2.2, "buoy": 24}),
            [src(SPRAY, (0, 0, 0), (32, .55, .5), (45, 0, 0), fuel=.95, heat=.5, vmix=18, nf=1.0, thr=.54, spread=.095, rate=6, env=(0, .5, .12, 1))]),
    blast=(dict(vox=.075, n=(192, 128, 128), org=(-1.0, -4.8, -4.4), open=(1,) * 6, gust=0, core=.92, frames=75, maxsub=7, cfl=3.5, ftop=1, fside=1, **{**FIRE, "burn": 2.6, "force": 110, "fscale": .5, "conf": .6, "ysoot": 1.6, "expn": 1.4, "flup": 6, "fldn": 4.4}),
           [src(BALL, (0, 0, 0), (.45, .5, .5), (1.5, 0, 1), fuel=1, heat=.7, vmix=12, nf=1.6, ns=2, thr=.45, rate=30, env=(0, 1, .5, 1, .56, 0)),
            src(SPRAY, (0, 0, 0), (15, .6, .5), (42, 0, 0), fuel=.95, heat=.6, vmix=20, nf=2.6, thr=.74, spread=.27, rate=7, env=(.48, 0, .62, 1))]),
    glass=(dict(vox=.01, n=(96, 384, 672), org=(0, -1.92, -3.56), open=(1, 0, 1, 1, 1, 1), gust=0, frames=84, maxsub=14, minsub=3, cfl=5.5, ftop=.25, fside=.2, sponge=6, core=.88, tol=.03, drag=0, fmix=.16, **{**FIRE, "buoy": 14, "burn": 2.6, "rich": .16, "force": 120, "fscale": .34, "conf": .55, "ysoot": 2.2, "expn": 1.2, "flup": 8, "fldn": 6.0, "rad": 1.5}),
           [src(BALL, (.10, 0, 0), (.22, .72, .72), (26, 0, 0), fuel=1, heat=.60, vmix=220, nf=4.6, ns=13, thr=.56, spread=.35, rate=170, env=(0, 1, 1.05, 1, 1.75, 0)),
            src(BALL, (.10, -.85, 1.15), (.20, .36, .36), (20, 0, 0), fuel=1, heat=.60, vmix=200, nf=5.0, ns=12, thr=.55, spread=.4, rate=150, env=(.10, 0, .20, 1, .62, 1, .90, 0)),
            src(BALL, (.10, .90, -1.25), (.20, .38, .38), (21, 0, 0), fuel=1, heat=.60, vmix=200, nf=5.0, ns=12, thr=.55, spread=.4, rate=150, env=(.34, 0, .44, 1, 1.10, 1, 1.60, 0)),
            src(BALL, (.10, .75, 1.75), (.20, .30, .30), (18, 0, 0), fuel=1, heat=.60, vmix=200, nf=5.0, ns=12, thr=.55, spread=.4, rate=150, env=(.62, 0, .72, 1, 1.15, 1, 1.50, 0)),
            src(BALL, (.10, -.65, -2.1), (.20, .32, .32), (19, 0, 0), fuel=1, heat=.60, vmix=200, nf=5.0, ns=12, thr=.55, spread=.4, rate=150, env=(.16, 0, .26, 1, .90, 1, 1.30, 0))]),      # the breath hits the lens (wall at the x+ side) and spreads over it
    dust=(dict(vox=.125, n=(160, 160, 56), org=(-10, -10, 0), wind=(1.5, -.8, 0), prof=.2, zref=4, gust=.3, frames=110, ftop=1.5, fside=1.5, buoy=9, conf=.6, force=26, fscale=.9, ero=7, eth=4, erad=8, etime=.55, wdust=.55, ddec=.55, cool=.8, sdens=2),
          [src(LAYER, (0, 0, 0), (2.0, 2.0, .5), (0, 0, 2), dust=1.8, heat=.2, vmix=60, div=6, nf=1.3, ns=0, thr=.40, rate=30, spread=4.5, env=(0, 1, .16, 1, .26, 0)),
           src(BALL, (0, 0, .8), (1.5, 1.5, .9), (0, 0, 8), dust=1.4, heat=.4, vmix=20, nf=1.5, ns=0, thr=.50, spread=.35, env=(0, 0, .1, .6, .2, 1, .4, 0))]),
    wash=(dict(vox=.21, n=(192, 192, 32), org=(-20.16, -20.16, 0), wind=(1.5, -1, 0), prof=.2, zref=4, gust=.3, frames=90, ftop=1.6, fside=2.5, conf=.6, force=22, fscale=1.3, ero=2, etime=1.5, eth=5, erad=17, wdust=.35, ddec=.55, drag=.6),
          [src(BALL, (0, 0, 5), (4.2, 4.2, 1.6), (0, 0, -24), vmix=40, nf=.35, ns=3, thr=.25, env=(0, .4, .1, 1, .45, 1, .7, .35, 1.2, 0))]),
    violet=(dict(vox=.0375, n=(64, 64, 144), org=(-1.2, -1.2, -.35), wind=(0, 0, 7), gust=.12, open=(1,) * 6, frames=200, warm=1, ftop=.9, fside=.35, sponge=6, core=.9, **{**FIRE, "buoy": 5, "burn": 4.6, "force": 42, "fscale": .26, "conf": .5, "ysoot": .45, "flup": 6, "fldn": 3.4, "expn": .5}),
            [src(BALL, (0, 0, 0), (.5, .5, .14), (0, 0, 10), fuel=1, heat=.6, vmix=60, nf=2.7, ns=4, thr=.62, rate=80)]),
    vstream=(dict(vox=.03, n=(256, 80, 64), org=(-.70, -1.2, -.03), open=(1, 1, 1, 1, 0, 1), wind=(17, 0, 0), prof=.18, zref=.8, gust=.16, frames=200, warm=1.0, ftop=.5, fside=.3, sponge=6, core=.85, maxsub=6, cfl=3.4, drag=.4, **{**FIRE, "buoy": 4, "burn": 3.6, "force": 62, "fscale": .34, "conf": .6, "ysoot": .4, "flup": 7, "fldn": 5.5, "expn": .45}),
             [src(BALL, (0, 0, .05), (.40, .30, .13), (5, 0, 5), fuel=1, heat=.6, vmix=40, nf=3.0, ns=6, thr=.54, rate=95)]),      # weak fire in a strong wind that runs along the skin (z = 0) towards +x
    vtail=(dict(vox=.03, n=(256, 80, 80), org=(-.70, -1.2, -1.2), open=(1,) * 6, wind=(17, 0, 0), gust=.14, frames=200, warm=1.0, ftop=.5, fside=.3, sponge=6, core=.85, maxsub=6, cfl=3.4, **{**FIRE, "buoy": 4, "burn": 3.4, "force": 60, "fscale": .36, "conf": .6, "ysoot": .4, "flup": 7, "fldn": 5.0, "expn": .5}),
           [src(BALL, (0, 0, 0), (.36, .27, .25), (7, 0, 3), fuel=1, heat=.6, vmix=40, nf=3.0, ns=6, thr=.50, rate=95)]),      # the same around thin limbs: free on all sides
    vjet=(dict(vox=.02, n=(272, 128, 128), org=(-.20, -1.28, -1.28), open=(1,) * 6, frames=170, maxsub=6, cfl=5.0, ftop=.4, fside=.35, sponge=6, core=.80, **{**FIRE, "buoy": 6, "burn": 3.4, "force": 70, "fscale": .24, "conf": .7, "ysoot": .5, "flup": 9, "fldn": 6.5, "expn": .6}),
          [src(BALL, (0, 0, 0), (.12, .21, .21), (31, 0, 0), fuel=1, heat=.65, vmix=220, nf=5.5, ns=14, thr=.50, spread=1.55, rate=170, env=(0, 1.25, .12, 1.25, .30, .85, .52, 1.15, .75, .8, 1.0, 1.1, 1.3, .85, 1.55, 1.2, 1.9, .85, 2.3, 1.1, 2.7, .8, 3.2, 1.15, 3.8, .85, 4.4, 1.1, 5.7, .9))]),      # fire under pressure: shoots out along +x, splits into tongues and fans out
    wake=(dict(vox=.09, n=(288, 112, 112), org=(-1.2, -5.04, -4.4), open=(1,) * 6, wind=(17, 0, 0), gust=.12, frames=200, warm=1.7, ftop=1.5, fside=1.4, sponge=6, core=.9, maxsub=5, cfl=3.6, buoy=0, drag=.2, force=85, fscale=.85, dforce=1, conf=.6, sdec=.10, wsoot=0),
          [src(BALL, (0, 0, 0), (.55, .60, .50), (9, 0, 2.2), soot=1.6, vmix=30, nf=1.1, ns=9, thr=.42, rate=60, spread=.5)]),      # smoke torn off the body in a strong wind towards +x
    trail=(dict(vox=.15, n=(48, 48, 208), org=(-3.6, -3.6, -1.2), wind=(0, 0, 18), gust=.10, open=(1,) * 6, frames=200, warm=2, ftop=7, fside=.7, sponge=5, maxsub=4, buoy=0, force=110, fscale=.8, dforce=1, conf=.5, sdec=.25, wsoot=0),
           [src(BALL, (0, 0, 0), (.5, .5, .4), (0, 0, 9), soot=1.4, vmix=30, nf=1.0, ns=9, thr=.40, rate=60)]),
    collapse=(dict(vox=.1, n=(112, 80, 160), org=(-4.6, -4, 0), wind=(3, -1, 0), prof=.2, zref=6, gust=.2, frames=100, ftop=5, **{**FIRE, "burn": 1.7, "ysoot": .8, "force": 14}),
              [src(BALL, (0, 0, .4), (2.6, 1.9, .9), (0, 0, 10), fuel=1, heat=.8, soot=.5, vmix=12, nf=.6, ns=1.5, thr=.45, div=2.5, env=(0, 1, .3, 1, .6, 0)),
               src(LAYER, (0, 0, 0), (2.8, 2.0, .3), (.8, 0, 2), fuel=1, heat=.6, vmix=4, nf=.9, ns=1, thr=.55, env=(0, 0, .4, 1))]),
)


def simulate(name, **over):
    """Run the solver for one element and pack its frames into the cache."""
    cfg, srcs = RECIPES[name]; cfg = {**cfg, **{k: v for k, v in over.items() if k != "tag"}}; d = f"{VOL}/{name}{over.get('tag', '')}"; os.makedirs(d, exist_ok=True)
    fmt = lambda v: ",".join(f"{x:g}" for x in v) if isinstance(v, (tuple, list)) else str(v)
    args = [f"{k}={fmt(v)}" for k, v in cfg.items()]
    for i, (s, e) in enumerate(srcs): args += [f"s{i}={fmt(s)}"] + ([f"e{i}={fmt(e)}"] if e else [])
    n = [int(x) for x in cfg["n"]]; N = int(np.prod(n)); t0 = time.time(); off = []; pos = 0
    p = subprocess.Popen(["nice", "-n", "10", OUT + "/fluid", *args], stdout=subprocess.PIPE, env={**os.environ, "OMP_NUM_THREADS": THREADS, "OMP_WAIT_POLICY": "passive"})
    with open(d + "/frames.tmp", "wb") as f:
        for _ in range(int(cfg["frames"])):
            row = []
            for _ in range(2):
                b = p.stdout.read(N)
                if len(b) < N: raise RuntimeError(f"solver stopped early: {name}")
                c = lz4.block.compress(b, store_size=False); f.write(c); row += [pos, len(c)]; pos += len(c)
            off.append(row)
    p.wait(); os.replace(d + "/frames.tmp", d + "/frames.bin"); sec = (time.time() - t0) / len(off)
    json.dump(dict(n=n, voxel=cfg["vox"], origin=list(cfg["org"]), up=list(cfg.get("up", (0, 0, 1))), frames=len(off), sdens=cfg.get("sdens", 1.5), sflame=cfg.get("sflame", 1.2), sec_per_frame=sec, offsets=off), open(d + "/meta.json", "w"))
    print(f"{name}: {n} {len(off)} frames, {sec:.2f} s/frame, {pos / 1e6:.0f} MB", flush=True)


def build(which=("fluid", "vol.so")):
    """Compile the solver, the marcher or the sky renderer when their sources are newer."""
    for out, s, fl in (r for r in (("fluid", "fluid.cpp", []), ("vol.so", "vol.cpp", ["-shared", "-fPIC", "-fvisibility=hidden"]), ("sky", "sky.cpp", [])) if r[0] in which):
        o, s = f"{OUT}/{out}", f"{HERE}/{s}"; deps = [s, HERE + "/vol.hpp", HERE + "/../comp/common.hpp"]
        if not os.path.exists(o) or os.path.getmtime(o) < max(map(os.path.getmtime, deps)): subprocess.run(["g++", "-O3", "-march=native", "-ffast-math", "-fopenmp", *fl, "-o", f"{o}.{os.getpid()}", s], check=True); os.replace(f"{o}.{os.getpid()}", o)


if __name__ == "__main__":
    build(); names = [a for a in sys.argv[1:] if "=" not in a]; kv = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
    for k, v in kv.items(): kv[k] = v if k == "tag" else tuple(float(x) for x in v.split(",")) if "," in v else float(v) if "." in v else int(v)
    for m in names: simulate(m, **kv)
