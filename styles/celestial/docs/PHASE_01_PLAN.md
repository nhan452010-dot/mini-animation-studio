# CELESTIAL — Phase 01 Execution Plan

Status: **completed, submitted for owner review** (see [PHASE_01_REPORT.md](PHASE_01_REPORT.md)) · Author: Claude (Art Director / Technical Artist role) · Started 2026-12-21, submitted 2026-12-22

## 1. Repository audit (facts, 2026-12-21 06:35 UTC+0)

| Item | Finding |
|---|---|
| Repository contents | **Empty.** No commits, no branches on GitHub, no `CLAUDE.md`, `STYLE_GUIDE.md`, `README.md`, `docs/VISUAL_QA.md`. |
| Phase 0 rendering foundation | **Not present in this repository.** A minimal Remotion + Three.js foundation is bootstrapped in Phase 01 only to the extent the prototypes need it. |
| Visual references | **None supplied** (no images in repo or project files). Reference analysis uses published, general knowledge of *Sky: Children of the Light*'s art direction; no game asset is copied, traced or reproduced. |
| Image-generation tools | **None available** in this session (no text-to-image connector). Concept exploration is therefore done as (a) written generation prompts for later use and (b) real rendered Three.js prototypes. No image in this phase is AI-generated. |
| 3D asset generation / audio generation | None available. All geometry is procedural code in this repo. |
| Render hardware | 4 vCPU, 15 GB RAM, **no GPU**. WebGL runs through ANGLE + SwiftShader (CPU). |
| Render stack (validated by smoke test) | Remotion 4.0.550, @remotion/three, React Three Fiber 9, three 0.187, postprocessing 6.39 (bloom, tone mapping, vignette). 40k instanced blades + bloom rendered at 720×1280 in ≈15 s including bundling. |
| Fonts | Be Vietnam Pro, Cormorant Garamond, Fraunces, Lora, Playfair Display, Literata via @fontsource (OFL), all ship Vietnamese subsets. |

## 2. Technical limitations that shape the plan

1. CPU-only WebGL: true raymarched volumetrics are slow. Strategy: validate both a stylized mesh/sprite cloud and a raymarched cloud at preview resolution, and measure.
2. No image generation: hero frames are **rendered prototypes**, not paintings. Where a frame falls short of the concept, the gap is documented and an AI prompt is supplied for future concept exploration.
3. Preview renders use 720×1280 (motion) and 1440×2560 (hero stills where render time allows).

## 3. Architecture (as built, inside the V2.0 studio layout)

The original plan used `design/` and `src/celestial/`. After the studio adopted the three-layer layout
(ADR-001), everything lives in the Style Pack folder `styles/celestial/`:

```
styles/celestial/
  style.json, index.ts        Style Pack manifest + runtime module (registered in styles/index.ts)
  tokens/DESIGN_TOKENS.json   worlds, lighting, materials, typography, motion
  src/world.tsx               CelestialWorld: sun, sky, height fog, rim, cloud shadows
  src/lib/, src/shaders/      PRNG, noise (JS + GLSL), atmosphere chunks
  src/env/                    sky, terrain, grass, clouds (lobe + volumetric), islands, trees, shafts,
                              stones, mountains, waterfall, light trail, astral water, crystals, sanctuary
  src/character/              LUMI model, rig, poses
  src/science/                molecule (RDKit data), chloroplast, leaf
  src/post/, src/camera/      CinematicPost, CameraRig
  src/typography/             fonts, editorial block, anchored labels, chemical text
  src/scenes/                 meadow, archipelago
  compositions/               prototypes, heroes (SF01–SF12), boards
  data/molecules/, scripts/   generated coordinates, render + molecule scripts
  docs/                       this plan, art bible, character bible, prompts, QA, report, asset manifest
```

Rule: every animated value derives from `useCurrentFrame()`; no `useFrame`, no wall-clock time, seeded randomness only.

## 4. Work order

1. Design tokens + Visual DNA (art bible skeleton).
2. Core environment layer → **Prototype A — Golden Meadow** (terrain, grass, light, aerial perspective, camera). Iterate on renders until it stops reading as low-poly.
3. LUMI: design, procedural model, rig, turnaround, pose sheet.
4. Clouds → **Prototype B — Cloud Kingdom** (mesh vs raymarched comparison).
5. Science + typography → **Prototype C — Celestial Science**.
6. Remaining hero style frames SF01–SF12, built from the same components.
7. Boards: world palettes, lighting reference, material reference, typography.
8. Motion studies (wind/grass, fabric, particles, camera, scientific transform).
9. Visual QA on actual renders, fixes, honest scoring.
10. Documentation, asset manifest, commit.

## 5. Out of scope (Phase 02+)

Production animation engine, timeline/scene graph system, audio, voice-over, full-length videos. Phase 01 stops after review.
