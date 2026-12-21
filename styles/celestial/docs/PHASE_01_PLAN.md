# CELESTIAL — Phase 01 Execution Plan

Status: active · Author: Claude (Art Director / Technical Artist role) · Date: 2026-12-21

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

## 3. Architecture (reusable, deterministic)

```
design/DESIGN_TOKENS.json      single source of truth: worlds, lighting, materials, type, motion
src/celestial/                 reusable framework layer
  tokens.ts                    typed access to DESIGN_TOKENS.json
  core/                        PRNG, noise (JS + GLSL), easing, deterministic time
  shaders/                     GLSL chunks: noise, aerial-perspective fog, wrap lighting
  env/                         SkyDome, Terrain, Grass, Clouds, Mountains, Water, Particles, Islands, Waterfall, Flora, Architecture, LightRibbons
  character/                   LUMI procedural model, rig, pose library, secondary motion
  science/                     Molecule (RDKit coordinates), RedBloodCell (Evans–Fung shape)
  post/                        CinematicPost (bloom, tone mapping, vignette, grain, DOF)
  camera/                      deterministic cinematic camera rigs
  typography/                  Vietnamese title / label / formula / subtitle components
src/compositions/              style frames, prototypes, boards, motion studies
scripts/                       batch render + contact-sheet tooling
renders/phase01/               inspected outputs (stills, motion previews, boards)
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
