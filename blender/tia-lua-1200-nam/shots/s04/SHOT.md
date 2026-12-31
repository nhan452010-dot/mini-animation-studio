# S04 · Thuốc lửa: "fire medicine"
**Feeling.** A breath and a punch line: they named the disaster "medicine".
**Picture.** Mulberry paper in raking light, every fibre visible. A brush tip loaded with ink that glows like a fuse writes two characters, one under the other: 火藥. The strokes are written in the right order between 16.1 and 17.35; the spark sits on the tip of the brush. Then the wet ink takes fire in the same order, stroke after stroke (17.35 to 17.7); the paper chars from the ink outwards, curls, and a hole opens in the middle of the upper character 火, the one that means fire: through it we see the lane and the red string of the next scene.
**Wide picture.** The characters stay one column as they were written; ruled red lines, stains and fibres carry the width. When it burns, the hole opens to both sides.
**Camera.** Square on, then it pushes through the hole.
**Light.** One low lamp from the left at 8 degrees; when the paper burns, its glowing rim is the lamp.
**Build.** Procedural in 2.5D (numpy): the strokes with their order and width are in `previs/past.py: STROKES`, keep them (they were checked against the standard order). Paper: fibres as thousands of thin curves, height map lit from the side. Burn: a distance field from the strokes plus noise; rim 2 mm wide, black char behind it, holes open 0.4 s later. Embers fly off the rim. What stands behind the hole is the first picture of S05 (`previs/past.py: _next_picture`; use the real one as soon as it exists).
**Cut in / out.** In: the brush tip is S03's spark. Out at 18.5: the hole is wider than the picture and the spark is the first cracker of S05.
**Sound.** Bristles on paper, close. A soft inhale of fire at 17.35.
**Never.** Do not change the characters, the stroke order or the size. 藥 is the traditional form on purpose.
**Done when.** A person who reads Chinese finds no mistake; the paper looks like paper at full size; no frame shows a polygon edge along the burn.
