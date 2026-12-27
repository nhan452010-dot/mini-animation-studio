# Boat race comedy: test of the first-person view

`pov.py` is a test of speed, not a shot of the film: a motor canoe (vo lai) at 12 m/s on a narrow canal between nipa palms, seen through the
eyes of the passenger at the bow. It uses the REALISTIC library unchanged (`styles/realistic/docs/HOW_TO.md`).

```sh
cp -r styles/realistic/blender /tmp/kit && cp blender/dua-ghe/pov.py /tmp/kit/scenes/ && cd /tmp/kit
realistic render.py scenes/pov.py --preset look --scale 0.375 --spp 10 --clip fast.mp4
POV_CAM=high POV_CANAL=wide POV_BODY=0 POV_RACER=0 realistic render.py scenes/pov.py --preset look --scale 0.375 --spp 10 --clip slow.mp4
```

The second command is the comparison: the same speed on a wide river, from 2.6 m, with a narrower lens.

What it adds to the library, inside the file: a canal that bends (`Canal`), a boat that follows it, leans and hops (`follow`), a monkey bridge,
spray (`Spray`), and motion blur of the camera from depth (`blurred`; the library blurs only people).

Known faults: the wood grain inside the hull is stretched, the overtaken canoe leaves no wake, and other boats are blurred as if they stood still.
