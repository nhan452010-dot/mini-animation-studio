# Rendering techniques: what works here and what it costs (Workstream F)

Which picture techniques can the studio use in Remotion, on a machine without a graphics card, and what do they cost?
Each one below was built or connected in a neutral grey scene, rendered, looked at and measured. The code is
`core/effects/`; the look of a video still belongs to its Style Pack. **Nothing here is approved artwork, and no video
uses it yet.**

- See one: composition `Core-Effects-<Name>` in the Studio, or `npm run render -- Core-Effects-Water --quality preview`.
  The input `{ "off": true }` shows the same scene without the technique.
- Measure: `npm run effects:benchmark -- --only Water`. Numbers behind this page: [costs.json](evidence/effects/costs.json).

![Every technique, off and on](evidence/effects/off-on.jpg)

## Cost and evaluation

Measured 2026-12-24 at 1440×2560 with one browser tab on 4 vCPU (Xeon), no GPU, SwiftShader. **Cost** is the extra time
per frame compared with the same scene without the technique; the scene alone takes about 0.5 to 0.6 s, most of it for
taking the picture out of the browser. Differences under 0.1 s are within the noise of the measurement. A half-size
preview costs about a quarter of that or less (four techniques measured; Painterly a ninth).

| Technique | Cost, s/frame | Quality in the test | Origin | Good for | Limits |
|---|---:|---|---|---|---|
| Film grain (`FilmGrain`) | < 0.1 | Good | own | Any style; hides banding in soft gradients | Video compression removes fine grain at low bitrates |
| Height fog (`HeightFog`) | < 0.1 | Good | own | Depth, morning mist, scale; brighter towards the sun | Even fog, no wisps; nothing casts a shadow in it |
| Outlines (`InkOutline`) | < 0.1 | Good | own, from depth | Comic, technical drawing, explainers | Same width at every distance; thin objects fill with ink; colours without a depth step get no line |
| Painterly (`Kuwahara`) | **8.2** | Fair: soft patches, not brush strokes | library | Watercolour-like stills | Too slow for a whole video at full size; cost grows with the radius |
| Depth of field (`LensBlur`) | **3.4** | Good after a second version; soft in front and behind, no ghost images | own, with the lens maths of `core/camera` | Focus pulls, macro, miniature look | What is hidden behind a blurred object in front is not known, so its edge is slightly too firm |
| Bloom | 0.2 | Good | library | Light sources, magic, night | Needs values above 1, so before tone mapping |
| Light shafts (`LightShafts`) | 0.8 | Good while the sun is in or near the picture | own, screen space | Sun through trees or clouds | Vanishes when the sun leaves the picture |
| Volumetric light (`VolumetricLight`) | 1.3 | Good, correct from any side | own, through the shadow map | Halls, forests, dust, stage light | One directional light with a normal shadow map (not VSM); needs its range set to the scene |
| Ambient occlusion (`N8AO`) | 1.4 | Good: objects stand on the ground | library | Everything with contact and corners | +340 MB memory |
| Soft sunlight (`SoftSun`, 8 lights) | 1.4 | Good: sharp at the foot, soft further away | own, from standard lights | Large calm shadows | The scene is drawn once more per light; with a wide sun the single shadows show as steps |
| Blurred shadow map (VSM) | 0.2 | Fair: even softness, light leaks under objects | Three.js | Cheap softness | Same softness everywhere |
| Daylight sky (`DaylightSky`) | < 0.1 | Good for realistic days | Three.js (Preetham) | Sunrise to noon | One look; very bright near the sun; no night |
| Cloud layer (`CloudLayer`) | **3.7** | Good: volume, light and shadow, passes behind objects | own ray marcher | Skies that move, flights through clouds | Soft at full size; 4.5 s extra on the first frame of a browser |
| Grass (`Grass`, 60 000 blades) | 0.9 | Good, gusts can be seen travelling | own | Meadows, fields, fur-like surfaces | Blades look like wires close up; the edge of the field needs hiding |
| Water (`WaterSurface`) | 0.4 | Good for open water; the buoy sits right in the waves | own | Sea, rivers, floating objects | No refraction, no shore line, mirrors only one sky colour |
| Falling water (`FallingSheet`) | < 0.1 | Fair: reads as a waterfall, flat from the side | own | Waterfalls, sand, light curtains | No spray or splash; add particles |
| Cloth (`ClothMesh`) | 0.2 | Good: folds, wind, falls over a ball | own simulation | Flags, curtains, capes | No collision with itself; 2.6 s before the first frame, more for late frames |
| Light through thin material (`addTranslucency`) | < 0.1 | Good | own, after Barré-Brisebois | Leaves, petals, wax, ears | Same thickness everywhere, directional lights only |
| Clear material (`transmission`) | 0.5 | Good | Three.js | Glass, drops, ice | The scene is drawn twice; clear objects do not show each other; +260 MB |
| Procedural surface (`addNoiseSurface`) | < 0.1 | Fair to good: stone and bark at medium distance | own | Rocks, soil, wood without picture files | Relief only in the lighting; the outline stays smooth |
| Particles (`DriftingParticles`, 4 000) | < 0.1 | Good | own | Dust, snow, pollen, embers | Soft round dots only; no collisions |

**Reading the table.** Complexity: everything marked "own" is 30 to 150 lines and has unit tests. Memory: 10 to 45 MB
where nothing else is said. Environment: all of it runs on software WebGL; a graphics card would mainly help the slow
rows, but none was available to measure.

## What this means for a video

A 30-second video has 900 frames. One second more per frame is 15 minutes with one tab and roughly half of that with
the several browsers of `project:render` ([RENDERING.md](RENDERING.md#segments-and-several-browsers)).

- **Use freely:** grain, height fog, outlines, bloom, daylight sky, translucency, procedural surfaces, particles, water.
- **Use where it matters:** volumetric light, ambient occlusion, soft sunlight, grass, glass.
- **Single shots only:** cloud layer, depth of field. Lower `steps` or `samples` first when a shot takes too long.
- **Avoid at full size:** the painterly filter. Paint the look into materials and textures instead, as CELESTIAL does.

Order inside `<EffectComposer>`: ambient occlusion, clouds, fog and beams, depth of field, bloom, **tone mapping**, then
outlines, painterly filter and grain.

## Same frame, same picture

Segments are rendered by several browsers, in any order, perhaps on several machines (ADR-025). So a frame must not
depend on what was drawn before it. Checked for all 21 techniques: frame 46 rendered alone in a fresh page and rendered
as the seventh of a series are **identical in every pixel**.

Two traps were found on the way:

- The `Noise` effect of `postprocessing` follows a running clock. CELESTIAL used it for its grain, and two renders of the
  same frame differed by up to 4/255. It now uses the same formula with the time of the frame: identical every time, and
  no further from the old picture than two old renders were from each other.
- `EffectPass` does not tell its effects which camera is used. An effect that rebuilds positions from depth must be given
  it (`mainCamera`), or it silently works with an empty one.

## Topics of the brief that already existed

CELESTIAL has its own approved versions of clouds (three kinds), sky, atmosphere, grass, water, waterfall, light trails and
organic materials (`styles/celestial/src/`). They carry its look and stay there. The versions here are neutral, so that
another style does not have to borrow from CELESTIAL. Particles and wind for the CPU: `core/animation`.

**Not tried:** screen-space reflections, temporal techniques (they need the previous frame, which contradicts the section
above), fluid simulation in the browser (REALISTIC does it in Blender), and anything on a real graphics card.
