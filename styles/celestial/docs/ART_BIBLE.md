# CELESTIAL — Art Bible

Status: **Phase 01 art direction, approved by the owner on 2026-12-22.** Resources are still experimental.
Version 0.2.0 (revision round) · 2026-12-22 · Tokens: [`tokens/DESIGN_TOKENS.json`](../tokens/DESIGN_TOKENS.json) ·
Character: [CHARACTER_BIBLE.md](CHARACTER_BIBLE.md) · QA: [VISUAL_QA.md](VISUAL_QA.md) ·
Hero frames and prompts: [HERO_FRAME_PROMPTS.md](HERO_FRAME_PROMPTS.md)

CELESTIAL is an original celestial-fantasy look for Vietnamese 9:16 educational and narrative motion graphics:
luminous skies, seas of clouds, floating islands, soft painterly light, a small silent guide called LUMI, and a
precise editorial layer for science. It takes the *mood* of contemplative sky-exploration games as a starting
point and builds its own vocabulary.

---

## 1. Audit (start of Phase 01, 2026-12-21)

| Item | Finding |
|---|---|
| Repository | Empty at the start of Phase 01 (no Phase 0, no style guide, no references). The Phase 01 thread bootstrapped a minimal Remotion + Three.js foundation; the core engine threads later added `core/` (render, registry, animation, camera, assets, typography, QA). |
| References | None supplied. Research uses general published knowledge of the reference game's art direction. Nothing was traced, sampled or reproduced. |
| Generation tools | No image, 3D, texture or audio generation available. Every image is a real render of procedural code in this repository. |
| Render machine | 4 vCPU, no GPU. WebGL through ANGLE + SwiftShader. Full-size hero stills take 1–22 s each; 120-frame motion tests at 720×1280 take 1–6 min. |
| Fonts | Be Vietnam Pro and Cormorant Garamond (OFL-1.1) with Vietnamese subsets. |

## 2. Research: retain, adapt, avoid

The reference is the emotional experience of a contemplative sky-exploration game: a small figure in a vast,
luminous world, light as the reward, wordless warmth. CELESTIAL keeps principles, never assets.

### Retain (principles)

- **Scale contrast**: a small figure against a huge sky or landscape creates awe without words.
- **Light as meaning**: the sun, glow and motes mark what matters; darkness is never threatening for long.
- **Soft painterly lighting** with strong aerial perspective; colour carries most of the depth.
- **Colour scripting** by place, so each world has an emotion.
- **Gentle, floating motion**: wind, drifting clouds, slow camera moves.
- **Wordless warmth**: the character has no dialogue; posture and light tell the story.

### Adapt (reinterpreted in our own terms)

| Reference idea | CELESTIAL version |
|---|---|
| Caped flying children | LUMI flies with a **petal mantle** (one amber cloth with five broad petals), wears a short capelet and a tunic. Silhouette: comma-curled pointed hood. |
| Light collection as progress | **Knowledge as light**: the star-seed emblem, motes and light trails mark explanations and discoveries. |
| Realm-by-realm colour progression | **Six worlds mapped to narrative roles** of an educational video (opening, explanation, biology, cosmos, climax, conclusion). |
| Ancient sacred architecture | **Ivory Sanctuary**: circles and rings, terraces, fluted columns with entasis, gold inlay; no temple or shrine shapes from the reference. |
| Cloud seas and floating land | Kept as a genre element, built with our own volumetric clouds, island strata, spires and satellites. |

### Avoid (never)

- The reference game's character designs: masks, cape patterns, hairstyles, outfits, emotes.
- Its iconography: candles, winged-light symbols, constellation menus, spirit figures, its UI.
- Its creatures (dark dragons, mantas, jellyfish, crabs) and its named landmarks or realm layouts.
- Its music, sound, logo, fonts or typography.
- Generic low-poly mobile-game geometry, flat shading, plastic gloss, emoji as visuals, slideshow cuts.

## 3. Visual DNA

| Axis | Rule |
|---|---|
| **Shape** | Soft rounded masses (clouds, stones, canopies) against tapering verticals (spires, trunks, crystals). Circles and rings mean the sacred and the cosmic. Petals and leaves mean life. No hard boxes. |
| **Scale** | Every environment shot has a human-scale cue (LUMI, a tree, a column). LUMI ≈ 1.0 m tall without the hood tip; hero islands are 40–120 m across. |
| **Light** | Low or back light by default (rim, translucency, silver lining). Sun just outside frame or behind the subject. Physically scaled intensity (irradiance/π) so presets stay comparable. |
| **Colour** | Warm key, cool shade. Multiplicative split-tone grade (shadow tint, highlight tint). Saturation lives in the sky and the light; materials stay muted. |
| **Atmosphere** | Analytic exponential height fog, sun-tinted toward the sun, lavender or blue away from it. Distance is always readable. |
| **Material** | Matte, soft, slightly translucent. Roughness ≥ 0.8 except water and crystal. Never glossy plastic. |
| **Motion** | Slow, floating, wind-driven, continuous. Ease in and out on every move. Nothing pops. |
| **Typography** | Cormorant Garamond for poetic titles, Be Vietnam Pro for everything that must be read fast. Full Vietnamese diacritics. |
| **Composition (9:16)** | Subject on a third; horizon on the upper or lower third; title zone at the top, editorial block above the bottom safe area (440 px @1440). Horizontal field of view is narrow (≈ 24° at vertical fov 42°), so keep subjects within ±10° of the aim point. |

## 4. The six worlds

Colours come from `tokens.worlds`; the board `Style-Celestial-Board-Worlds` shows them.

| World | Emotion | Narrative role | Lighting preset | Environment | Hero frames |
|---|---|---|---|---|---|
| **W01 Golden Dawn** · Bình minh vàng | hope, discovery, wonder | opening, hook | goldenSunrise | rolling meadows, ivory clouds, blue ridges, standing stones | SF01, SF08 |
| **W02 Celestial Blue** · Thiên thanh | curiosity, knowledge, exploration | explanation | softDaylight | floating islands, cloud sea, waterfalls | SF03, SF06 |
| **W03 Enchanted Forest** · Rừng huyền bí | life, nature, mystery | biology | forestFiltered | tall trunks, layered canopy, mist, light shafts | SF04, SF11 |
| **W04 Astral Night** · Đêm tinh tú | infinity, silence, contemplation | cosmos, micro-scale science | moonlight / scientificMacro | mirror water, star fields, rings, crystals | SF07, SF09, SF10, SF12 |
| **W05 Crimson Horizon** · Chân trời đỏ thắm | tension, transformation, climax | turning point | sunset | cloud sea at sunset, silhouettes, lone figure | SF02 |
| **W06 Ivory Sanctuary** · Thánh đường ngà | clarity, understanding, resolution | conclusion, summary | celestialIllumination | ivory terraces, ring gate, orb, negative space | SF05 |

A typical 60–90 s video moves Golden Dawn → Celestial Blue or Enchanted Forest → Astral Night → (Crimson
Horizon) → Ivory Sanctuary: wonder, understanding, climax, resolution.

## 5. Lighting system (8 setups)

Each preset is a token (`tokens.lighting.<key>`). **Artistic target** is the intended look (a description, not
a measurement). **Validated parameters** are values that were actually rendered: the preset values on the
lighting board (`Style-Celestial-Board-Lighting`, one identical test set, no overrides) and the per-shot
overrides recorded in `usedIn`. Azimuth is camera-relative and is set per shot.

| Preset | Artistic target | Board values (sun el° / I / ambient) | Used in hero frames (overrides) |
|---|---|---|---|
| goldenSunrise | low warm sun, lavender shade, backlit grass | 9° / 3.2 / 1.6 | Proto A / SF01 (el 8.5); SF08 (el 11, az 9, ambient 1.2) |
| softDaylight | clear high daylight, readable strata | 38° / 2.6 / 1.2 | Proto B (el 9, I 3.0); SF03, SF06 (el 18–20, I 3.0, side-lit az −100) |
| overcastAtmospheric | diffuse, dense air, silvery | 55° / 0.9 / 1.7 | board only; **not yet used in a shot** |
| forestFiltered | canopy shafts, green-gold bounce, ground mist | 52° / 2.4 / 0.75 | SF04 (el 58, I 1.7, amb 0.7); SF11 (el 34 backlight, I 3.2) |
| sunset | grazing red-orange sun, violet shade | 4° / 3.6 / 0.8 | SF02 (el 3.5, I 3.2, amb 1.25) |
| moonlight | cool moon key, cyan rim, emissive carries frame | 28° / 0.7 / 0.6 | SF07 (I 1.3, amb 1.25, colour #C8D2FF) |
| celestialIllumination | bright ivory light, pale sky, haze | 48° / 2.2 / 1.5 | SF05 (el 24, az 112 side light, I 4.2, amb 0.55, bluer sky) |
| scientificMacro | neutral-cool key, inner glow, dark ground | 35° / 1.6 / 0.9 | Proto C / SF09 (none); SF10 (el 40) |

Findings from the board: the presets separate clearly by colour and mood; moonlight and scientificMacro need
emissive elements to carry a frame; the board clouds follow the scene light, so they darken at night and warm
at sunset.

## 6. Materials (10 families)

All materials are shader code in this pack. The board `Style-Celestial-Board-Materials` renders each family in
isolation with its production component.

| Family | Look | Implementation | Key parameters |
|---|---|---|---|
| celestialGrass | dense blades, translucent tips when backlit, wind waves | `Grass.tsx` (instanced, 420k in Prototype A) | translucency 0.3–0.5, gust field from motion tokens |
| softStone | rounded, matte, warm-cool | `Stones.tsx`, `FloatingIsland.tsx` (bedding ledges, blocks and grain as procedural bump; occlusion under ledges) | smooth normals after merge; `rockBump` 0.35 (0.09 and low `rim` against a grazing sun, or the folds light up like veins) |
| ancientArchitecture | ivory fluted stone, grain, veins, gold inlay | `Sanctuary.tsx` | entasis, broken tops, emissive gold; terrace masonry with joints, bevels, per-block tilt and moss |
| flowingCloth | capelet, skirt and petal mantle with follow-through | `Lumi.tsx`, `mantle.ts` | wind amplitude, mantle lift |
| atmosphericClouds | sculpted volumetric cumulus for hero clouds, raymarched slab for cloud seas, lobe clusters for distant fields | `CumulusClouds.tsx`, `VolumetricClouds.tsx`, `Clouds.tsx` | baked sun depth, silver lining, billow relief, `baseFade` into the sea |
| mysticWater | mirror reflection, ripple rings, fresnel | `AstralWater.tsx` (three Reflector), `Waterfall.tsx` | reflection at half resolution |
| luminousCrystal | faceted prisms, emissive core, fresnel edge | `Crystals.tsx` | core/edge/deep colours, glow |
| organicTranslucency | light through leaf and membranes | `Leaf.tsx`, `Chloroplast.tsx` | transmitted backlight, areoles, fresnel membranes |
| scientificMolecules | glowing glass atoms, correct geometry | `Molecule.tsx` + RDKit coordinates | coreGlow, opacity, CPK-derived colours |
| livingEnergy | additive motes, trails, flowing points | `Motes.tsx`, `LightTrail.tsx`, `Leaf.tsx` flow | intensity, size, bloom threshold |

## 7. Vietnamese typography system

Board: `Style-Celestial-Board-Typography` (sizes read from tokens). All sizes at 1440 px width.

| Role | Family / size / weight | Use |
|---|---|---|
| Kicker | Be Vietnam Pro 34 / 600, caps, tracking 0.32em | topic line above a title (only role below 38 px) |
| Main title | Cormorant Garamond 140–156 / 600 | poetic titles |
| Section title | Be Vietnam Pro 76 / 600 | questions, section heads |
| Numeric data | Be Vietnam Pro 120–200 / 300, `tnum` | hero numbers |
| Formula | Be Vietnam Pro 64 / 500, subscripts 0.62em | chemistry (`ChemText`) |
| Scientific label | Be Vietnam Pro 40–42 / 500 | 3D-anchored callouts (`AnchoredLabels`) |
| Caption | Be Vietnam Pro 42 / 400 | editorial body |
| Highlight | Be Vietnam Pro 46 / 600 on gold | one key phrase |
| Subtitle | Be Vietnam Pro 54 / 500 on a dark pill | narration |
| Note | Be Vietnam Pro 38 / 400 | model disclaimers ("Mô hình minh hoạ…") |

Rules: minimum 38 px (kicker exception documented in tokens); Vietnamese numbers use "." for thousands and ","
for decimals; a non-breaking space joins numbers and units; nothing in the bottom 440 px; text over busy or
bright backgrounds gets a soft scrim (blocks) or a small translucent plate (3D labels), never an opaque box.
Callout text sits beside the subject, not on it: set `side`, `rise` and `reach`, and break long labels by hand so
they do not re-wrap while the anchor moves.
Stacked diacritics (Ấ Ầ Ẩ Ẫ Ậ Ứ Ự …) render without clipping in both families (checked on the board).

## 8. Motion language

| Element | Rule | Token |
|---|---|---|
| Easing | `celestialInOut` (0.45, 0, 0.2, 1) for moves; `gentleOut` for reveals; `settle` for landings | `motion.easing` |
| Durations @30 fps | micro 9, short 18, medium 36, long 72, establishing 150 frames | `motion.durationsFrames30` |
| Camera | slow dollies and drifts (human scale 0.3–1.5 m/s, flight 6–8 m/s), small roll ≤ 3°, no whip pans, no cuts inside a shot | per shot |
| Wind | base 0.55, gusts every ~6.5 s, one global direction | `motion.wind` |
| Clouds | drift 0.6 m/s, slow morph | `motion.clouds` |
| Walk | foot-locked cycle ≈ 0.94 s, travel from the stride, glance and blink layered on top | `locomotion.ts` |
| World change | one guiding light and one unbroken forward flight through a cloud; the cut hides under full cover (`cloudPassState`) | `CloudVeil.tsx` |
| Particles | rise 0.12 m/s, twinkle 2.5–6 s | `motion.particles` |
| Text | fade + 16–28 px rise + slight deblur over 18–22 frames, staggered kicker → title → caption → note | `EditorialBlock` |
| Science | build-ups (atoms pop in sequence, bonds grow; grana stack height reveal), labels draw their leader then fade in | `Molecule`, `Chloroplast`, `AnchoredLabels` |

Determinism: every value derives from the frame number and explicit seeds (mulberry32, simplex noise);
shaders read `uTime` from `CelestialWorld`. No `useFrame`, no wall clock.

Motion studies rendered at 720×1280, 30 fps: Prototype A (grass wind, camera drift, LUMI cloth), Prototype B
(cloud sea, island flight), Prototype C (molecule build-up, labels, equation), study D (LUMI walking a
footpath, tracking camera), study E (passage through a cloud from Golden Dawn to Astral Night), SF12
(editorial type motion), and motion checks of SF03–SF08. Technical QA results: [VISUAL_QA.md](VISUAL_QA.md) §3.

## 9. Do and don't

| Do | Don't |
|---|---|
| Keep the sun just outside frame or behind the subject | Front-light everything flat |
| Give every wide shot a scale cue | Leave a landscape without a reference size |
| Let fog separate depth planes | Stack elements at the same value |
| Use emissive and bloom for meaning | Bloom everything |
| State simplifications on screen in science shots | Present a model as exact |
| Reuse pack components and tokens | Hard-code a new look per shot |
