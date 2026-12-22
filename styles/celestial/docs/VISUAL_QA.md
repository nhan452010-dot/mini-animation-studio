# CELESTIAL — Visual QA (Phase 01)

Status: self-assessment by the Phase 01 author, 2026-12-22. **The owner has final authority.**
Everything scored here was rendered and inspected in this phase; file names point to the renders.

## Result

| | |
|---|---|
| **Score** | **79 / 100** |
| Band | 75–84: **revision required** (Phase 01 approval needs ≥ 85) |
| Critical failures | none found (one flicker defect was found by technical QA and fixed, see §3) |
| Technical QA | all 5 motion studies PASS `npm run qa` (format, black, frozen, global/local/colour flicker, discontinuity) |

The look is coherent and original, the science and typography layers are solid, and nothing reads as sparse
low-poly. It falls short of 85 mainly on material detail at close range, a few weaker frames (SF08, SF01,
SF05), the LUMI wing silhouette, and the small amount of motion tested. §4 lists what would close the gap.

## 1. Rubric

| Category | Max | Score | Evidence (renders) | What holds it back |
|---|---:|---:|---|---|
| Art Direction Consistency | 15 | **13** | 12 hero frames share one atmosphere model, split-tone grade, light logic and LUMI (`out/heroes/*`, contact sheet in evidence); worlds board shows one palette system | Celestial Blue still the most saturated world; SF12 is 2D by design and stands apart |
| Original Visual Identity | 10 | **8** | Own character (comma hood, petal wings, star-seed), ring and sanctuary vocabulary, editorial science layer; no copied asset (ASSET_MANIFEST) | Cloud seas, floating islands and a small hooded flyer are close to the reference genre; petals can read as insect wings |
| Cinematic Composition | 15 | **12** | Strong: SF02, SF04, SF07, SF10, SF11, SF12 (thirds, depth planes, safe areas) | SF08 subject and towers merge into haze; SF01 LUMI small against a busy grass field; SF05 symmetrical and static |
| Lighting and Color | 15 | **12** | Backlight and rim in SF02, SF04, SF07, SF11; lighting board separates 8 presets cleanly | SF08 washed; SF05 flat even after the contrast pass; overcast preset not used in any shot |
| Environmental Depth | 10 | **8** | Aerial perspective and volumetric cloud seas (SF02, SF03, SF06, Proto B); layered islands; forest mist | Near-camera cloud sea is soft and lacks billow detail; distant ridges in SF01 faint |
| Geometry and Materials | 10 | **7** | Dense grass (up to 420k blades), smooth-normal stones, island strata and spires, fluted columns, faceted crystals, reflective water; material board renders all 10 families | Tree canopies are stylised cards; the SF06 cliff is smooth up close; sanctuary steps plain; molecule atoms slightly glossy; LUMI hood reads clay-like close up |
| Character Consistency | 5 | **4** | One rig, one scale, four palettes; turnaround and 10-pose sheet | Sitting pose: rigid tunic bunches into a sack shape; wing silhouette front/back |
| Motion Quality | 10 | **7** | Proto A/B/C, SF07, SF12 motion studies: eased, continuous, deterministic, no flicker after the fix | Only five 3–5 s studies; camera moves are simple dollies; no in-scene walk/run or transition test |
| Mobile Readability | 5 | **4** | All video text ≥ 38 px @1440 (kicker 34 px caps exception), bottom 440 px kept clear, plated labels, checked at 720×1280 | Four labels in SF10 compete with the busy grana; board metadata text is small (boards only) |
| Technical Feasibility | 5 | **4** | Everything renders on a 4-vCPU CPU-only machine; full-size stills 0.8–22 s; registered Style Pack; CI-tested | Heavy shots are slow: SF08 at 22 s per full-size frame would need ~11 h for 60 s at 1440×2560 on this machine |
| **Total** | **100** | **79** | | |

## 2. Critical-failure checklist

| Failure condition | Status | Evidence |
|---|---|---|
| Inconsistent art direction | not found | contact sheet; worlds and lighting boards |
| Copyrighted assets reproduced | not found | ASSET_MANIFEST.json: no external images, textures, models or audio |
| Plastic-looking materials | not found (molecules slightly glossy, noted) | material board |
| Environments without intentional composition | not found | hero frames |
| Inconsistent character proportions | not found | turnaround, pose sheet, heroes use one rig and scale |
| Unreadable typography | not found | typography board; SF09–SF12 crops |
| Significant rendering artifacts | one found and fixed: local flicker on the SF07 water (see §3) | QA reports |
| Severe flicker or discontinuities | none after the fix | `npm run qa` PASS on all 5 studies |
| Misleading scientific content | not found | on-screen disclaimers in SF10/SF11; facts listed in HERO_FRAME_PROMPTS.md |
| Claims not backed by renders | none: every claim cites a render | this file |
| Sparse low-poly look | not found | hero frames |

## 3. Technical QA (automated, `core/qa`)

Command: `npm run qa -- <video> --expect 720x1280@30 --style celestial`.

| Motion study | Frames | Render time | Result |
|---|---:|---:|---|
| Prototype A: Golden Meadow | 120 | 322.7 s | PASS |
| Prototype B: Cloud Kingdom | 120 | 127.1 s | PASS |
| Prototype C: Celestial Science (re-rendered after the label size change) | 120 | 72.9 s | PASS |
| SF07: Astral Ocean | 90 | 58.1 s | PASS (after fix) |
| SF12: Editorial Motion | 150 | 7.6 s | PASS (two short holds reported as info) |

**Defect found and fixed.** The first SF07 render failed local flicker (3 errors, up to 35 levels, bottom of
frame). Investigation: the alternation was in the whole reflection and in the ripple rings, deterministic
(same with concurrency 1), and reduced but not removed by 2× supersampling. Removing motes, ripple glow or
reflection distortion changed nothing. Cause: `AstralWater` was a single 2-triangle plane 4 km wide;
near-plane clipping made its interpolated varyings (world position and projective reflection coordinates)
jitter from frame to frame. Fix: subdivide the plane (256×256). Alternating tile count fell from 659 to 14 in
a 30-frame test and the full clip passes. The reflection also gained MSAA and a tent filter, the ripple glow a
pixel-footprint width, and the SF07 sky rings became soft additive bands.

## 4. Path to ≥ 85 (proposed revision round, still inside Phase 01)

| Fix | Expected gain |
|---|---|
| Redesign LUMI wings (fewer, broader, overlapping panels) and make the tunic deform when sitting | Character +1, Identity +1 |
| SF08: give the cloud towers defined, lit silhouettes (volume detail or lobe hybrid) and darker shadow sides | Composition +1, Lighting +1 |
| Close-range rock detail (normal/strata breakup) for SF06; leaf-cluster canopies instead of cards | Materials +1–2 |
| Two more motion studies: a walk/run of LUMI in the meadow, and a world-to-world transition | Motion +1–2 |
| SF05: stronger directional light and step detail; SF01: lower haze, clearer ridges | Lighting +1 |

Estimated result after the round: 85–88, to be confirmed by re-rendering and re-scoring, not assumed.

## 5. Per-frame notes

| Frame | Verdict | Note |
|---|---|---|
| SF01 Golden Meadow | good | grass and backlight strong; haze heavy, LUMI small |
| SF02 Ocean of Clouds | strong | best mood of the set; near clouds soft |
| SF03 Floating Islands | good | sky softened this round; cirrus strokes still small |
| SF04 Enchanted Forest | strong | shafts and mist; canopy cards visible |
| SF05 Ancient Sanctuary | fair | clear design, flat light, plain steps |
| SF06 Celestial Waterfall | good | water and mist work; cliff smooth up close |
| SF07 Astral Ocean | strong | reflection, crystals and rings; now flicker-free |
| SF08 Flight Through Light | fair | trail and pose read; towers dissolve into haze |
| SF09 Celestial Molecule | strong | correct geometry, readable labels and equation |
| SF10 Microscopic Universe | good | correct structure and scale bar; labels compete with detail |
| SF11 Living Energy | strong | transmitted light; labels plated, caption on a scrim |
| SF12 Editorial Motion | strong | type system, verified facts, clean motion |
