# B1 · Plate preparation time in docs/PIPELINE.md

Please qualify the 2–3 minute plate estimate by scene, quality and CPU load.
S17 at 960×540 took 122 s to prepare. At 1920×1080 with 128 samples it took 578 s
on four CPU cores with 16 GiB, including contention with a draft compositor during part of the run.
The three developed frames then took 4.14–4.86 s each.
We used one Blender process and reused the disk cache for subsequent runs.
The documented calls still work. Optionally mention world.slide for translating cameras.
