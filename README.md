# Multi-Style Motion Graphics Studio

A reusable motion graphics production studio built on **Remotion + Three.js (React Three Fiber)**.
The first Style Pack is **CELESTIAL** (`styles/celestial/`), an original celestial fantasy identity for
Vietnamese educational, scientific and narrative videos. The second is **REALISTIC** (`styles/realistic/`):
photoreal pictures from a Blender library, for entertainment clips ([how to make one](styles/realistic/docs/HOW_TO.md)).

Default output: 9:16 · 1440×2560 · 30 fps (configurable per job).

## Quick start

```bash
npm install
npm run diagnose               # check the render environment (browser, WebGL, FFmpeg)
npm run studio                 # Remotion Studio
npm run render -- Core-Render-TestCard --quality preview
npm test                       # unit tests (vitest)
npm run styles:check           # validate Style Packs
npm run qa -- out/x.mp4        # technical QA of a rendered video
npm run library:search -- "subtitles"      # what the studio can already do
npm run project:status -- sample-blue-sky  # where a video project stands
```

On Linux machines without a GPU, WebGL renders through ANGLE + SwiftShader (`STUDIO_GL=swangle`, the
default). See `docs/RENDERING.md` for presets, benchmarks and environment variables.

## Layout (three layers)

| Path | Layer | Purpose |
|---|---|---|
| `core/` | A · Core Engine | Style-independent rendering, style registry, animation, camera, QA… |
| `styles/<style-id>/` | B · Style Packs | Art direction, tokens, materials, shaders, presets, demos |
| `projects/<project-id>/` | C · Video projects | Brief, script, storyboard, scenes, render config, QA, outputs |
| `assets/shared/<id>/` | — | Assets any style may use, with source, rights and metadata |
| `blender/<clip>/` | — | Photoreal clips made with Blender and own C++ code, without Remotion; first one: [dragon-raid](blender/dragon-raid/README.md). Finished films stay as they are; new ones use `styles/realistic/` |
| `src/` | — | Remotion entry and `Root.tsx` (registers compositions of all layers) |
| `scripts/` | — | Node CLIs: render, diagnose, probe, benchmark, verify, styles |
| `docs/` | — | Status, decisions, capability registry, specs, benchmarks, evidence |

`core/` never imports from `styles/` or `projects/`. Details: `docs/ARCHITECTURE_DECISIONS.md`.

## Key documents

- `AGENTS.md` — rules for AI coding agents; `docs/HANDOFF.md` — current state and next steps
- `docs/PROJECT_STATUS.md` — workstreams, owners, dependencies, blockers
- `docs/ARCHITECTURE_DECISIONS.md` — architecture decision log
- `docs/CAPABILITY_REGISTRY.md` — what exists, where, and how validated
- `docs/RENDERING.md` — rendering infrastructure, presets, benchmarks, limitations
- `docs/STYLE_PACK_SPEC.md` — Style Pack manifest and registry
- `docs/PRODUCTION_WORKFLOW.md` — how a request becomes a finished video
- `docs/RESOURCE_LIBRARY.md` — finding, reusing and promoting resources
- `docs/ASSETS.md` — assets and their metadata; `docs/QA.md` — automated technical QA

Work is organised in phases; each phase is reviewed and approved by the project owner before the next one starts.
