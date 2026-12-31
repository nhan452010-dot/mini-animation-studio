# T0 · Account B

Account B installed the dependencies, passed the full film check, rendered three stills and
the S17 draft clip, generated the test figure, and shared the requested media through the
private render repository. Tested source commit: `d378464`.

The Cloud machine reports 5 logical CPUs (`nproc`), with a 4 CPU quota, 17 GiB of RAM
(`free -g`), a 16 GiB memory limit and no swap. The workspace filesystem is 32 GiB,
with 30 GiB available before setup.

| Command | Wall time | Result |
|---|---:|---|
| `bash setup.sh` after seeding the virtual environment | 59.68 s | Installed dependencies and passed the quick check |
| `./tia check` | 23.76 s | Passed |
| `./tia still 0 --preset final` | 14.26 s | One 1080 × 1920 storyboard frame |
| `./tia still 66.5 --preset draft` | 99.02 s | One 540 × 960 S17 frame, including the first Cycles plate render |
| `./tia still 66.0 --preset draft` | 3.47 s | One 540 × 960 S17 frame using the cached plates |
| `python -m kits.world.people …` | 196.00 s | First run with downloads. Produced `out/nam.npz` with 56,057 vertices and 109,852 triangles |
| `./tia clip s17 --preset draft` | 106.26 s | 75 frames at 30 fps, 540 × 960, 2.5 s. Render averaged 1.31 s/frame, or 1.42 s/frame including H.264 encoding |

The clip and the figure job overlapped. I opened the stills at film seconds 0 and 66.5
and checked samples decoded from the clip. At 0 s the storyboard shows the glowing
ember on black. At 66.5 s the firework is visible over the river valley. The final preset
timing is for the storyboard at 0 s. Final-quality S17 was outside this test.

The first setup attempt failed with `ensurepip is not available` for system Python 3.13.
On this machine I ran `uv venv --python /usr/bin/python3.13 --seed --allow-existing .venv`
in the film folder, then reran setup. For fresh instances, the Cloud Environment Install
script can install `python3.13-venv` where system package installation is available, or
seed the virtual environment with `uv` before running setup. Blender warned that its
extensions cache under `~/.config/blender/5.3` was read-only. The renders and figure
completed. No additional network host was required for the figure.

`./tia share --test` succeeded. I shared both inspected stills and the S17 draft under
`t0-b` using `./tia share` and verified that the remote JPEGs and MP4 matched the
local files (JPEG conversion at quality 93). No media was committed to the studio repository.
