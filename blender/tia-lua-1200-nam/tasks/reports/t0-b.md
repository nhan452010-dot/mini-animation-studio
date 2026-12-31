# T0 · Account B

The Cloud machine installed the pinned dependencies, rendered stills and a draft clip, and sent them to the owner's private repository through `./tia share`. The tested studio revision was `d378464`.

- Machine: 5 logical CPUs visible to `nproc`, a 4-CPU cgroup quota, 17 GiB RAM, no swap, and 30 GiB free on a 32 GiB workspace filesystem at the start.
- Software: Python 3.13.5, Blender 5.3.1 with Cycles on CPU, and FFmpeg 7.1.5.

| Command | Wall time | Result |
| --- | ---: | --- |
| `bash setup.sh` after seeding the environment | 135.162 s | Setup and quick check passed. |
| `./tia check` | 9.240 s | Passed. |
| `./tia still 0 --preset final` | 5.107 s | One 1080 × 1920 storyboard frame. |
| `./tia still 66.5 --preset draft` | 26.990 s | One 540 × 960 S17 frame including the initial Cycles plates. |
| `./tia still 66.0 --preset draft` | 1.323 s | One 540 × 960 S17 frame with plates reused from disk. |
| `kits.world.people` for Nam, seed 0 | 147.626 s | Cold download and mesh build. `out/nam.npz` contains 56,057 vertices and 109,852 triangles. |
| `./tia clip s17 --preset draft` | 19.972 s | 75 frames at 30 fps. The renderer reported 0.24 s/frame in parallel. Including encoding, the wall time averaged 0.27 s/frame. |

Opened and inspected both requested stills. The 0.0 s frame shows the orange ember against black. The 66.5 s frame shows a gold burst over a valley and village. The S17 clip was decoded in full and five samples were inspected. It is a 2.5 s H.264 video at 540 × 960. The clip render ran while the figure's asset downloads were in progress.

The first setup failed because the system Python lacked `ensurepip`. For a fresh Cloud environment, install Debian's `python3.13-venv` during Environment Setup, or seed the project environment with `uv venv --python /usr/bin/python3.13 --seed .venv` before running setup. The latter recovered this run after replacing the incomplete environment. Blender also reported a read-only extension cache under `/home/agent/.config/blender/5.3`. Rendering still succeeded.

`./tia share --test` passed in 1.424 s. The two JPEGs and the MP4 were shared under `t0-b/` and their presence was confirmed on GitHub. The repository was confirmed private.
