# Project status

Last updated: 2026-12-21 (core thread). The coordinator owns thread assignment; each thread updates
its own rows when it lands work. Maturity terms: see `CAPABILITY_REGISTRY.md`.

## Overview

| Id | Workstream | Priority | Thread | Status | Branch / isolation | Integration readiness |
|---|---|---|---|---|---|---|
| P01 | CELESTIAL Art Direction & Visual Dev | Critical | Build Phase 01 art direction for Celestial | In progress | `claude/project-thread-k7kfs9` (local; bundle backup) | Scaffold PR first, once `main` exists |
| A | Rendering infrastructure | Critical | Build core engine and style registry | Validated, awaiting PR | `claude/project-thread-x487k7` (local until `main` exists) | Ready after scaffold merge |
| I | Style Pack architecture & registry | Critical | Build core engine and style registry | Validated, awaiting PR | same branch as A | Ready after scaffold merge |
| B | Cinematic camera system | Critical | Build animation and camera libraries | In progress | own `claude/...` branch | After core PR |
| C | Animation & motion mathematics | Critical | Build animation and camera libraries | In progress | own `claude/...` branch | After core PR |
| D | Asset production pipeline | Critical | — | Not started | — | — |
| E | Automated QA | High | — | Not started | — | — |
| F | Advanced rendering & shader research | High | — | Not started | — | — |
| G | Audio foundation | Medium | — | Not started | — | — |
| H | Typography foundation | Medium | — | Not started | — | — |
| J | Production workflow architecture | High | — | Not started | — | — |
| K | Resource reusability & library growth | High | — | Not started | — | — |

Merge order: Phase 01 scaffold → core (A + I) → animation/camera (B + C) → others.

## Global blockers

- **No `main` branch on GitHub yet.** The repo is empty; the first branch pushed would become the default,
  so no thread pushes until the owner creates `main` (web UI: "Add a README"). Work is backed up as git
  bundles in the project files folder (`backups/`).
- Render box: 4 vCPU, no GPU (WebGL through SwiftShader). Plan render time with `docs/RENDERING.md` benchmarks.
- No AI image generation, Blender or TTS credentials verified in the environment yet (relevant to D, F, G).

## Dependency map

```
Phase 01 scaffold (package.json, Remotion root) ─┬─> A Rendering ──┬─> E QA (frame tools, ffprobe, test card)
                                                 │                 ├─> F Shader research (StudioCanvas, benchmarks)
                                                 │                 └─> G Audio (render presets, A/V validation)
                                                 ├─> I Style registry ──> CELESTIAL pack registration (P01)
                                                 │                    ├─> J Production workflow (style selection)
                                                 │                    └─> K Reusability (promotion targets)
                                                 └─> B/C Animation + camera ──> F, H, CELESTIAL motion presets
D Asset pipeline ──> K (asset metadata), CELESTIAL characters/environments (after P01 approval)
H Typography ──> CELESTIAL typography styles (after P01 approval)
```

## A — Rendering infrastructure

- **Objective:** reliable, style-independent rendering for Remotion + Three.js on CPU and GPU machines.
- **Completed:** formats and quality presets (configurable size/fps), render job schema, `StudioCanvas`
  (dpr fix), test card + light card + WebGL diagnostics compositions, browser/GL/FFmpeg resolution,
  diagnostics CLI, programmatic render with JSON logs, resource metrics and FFprobe validation, frame
  extraction / hashing / frame-code verification, benchmark CLI, verification CLI, docs.
- **Validation evidence:** 47 unit tests (with registry); `docs/benchmarks/2026-12-21-4cpu-vm.md`
  (10 configurations, all frames verified); `docs/evidence/core-render/verify-report.md` (still and video
  determinism, frame completeness, levels, 16:9@24 fps) — all PASS; production render 1440×2560, 90 frames, 4.6 fps.
- **Remaining:** audio settings in presets (with G); GPU-machine benchmark when one exists; render queue /
  scheduling for long videos (only if needed).
- **Modified files:** `core/render/**`, `core/version.ts`, `core/capabilities.ts`, `scripts/*`,
  `remotion.config.ts`, `package.json`, `tsconfig.json`, `vitest.config.ts`, `src/Root.tsx`, `docs/*`.
- **Next action:** open PR when `main` + scaffold exist; then integrate B/C demo compositions in `Root.tsx`.

## I — Style Pack architecture & registry

- **Objective:** let the studio host many independently selectable, versioned Style Packs.
- **Completed:** manifest spec v1 + JSON Schema, registry (validation, versions, compatibility, dependency
  graph and cycles, resource resolution, token merge, project/scene selection, mixability), React
  `StyleProvider`/`StyleScope`/`useStyle`, Node discovery + file checks, `styles/index.ts`, `styles/_template/`,
  `npm run styles:check`, neutral fixtures, render demo `Core-StyleRegistry-Demo`.
- **Validation evidence:** unit tests in `core/style-registry/**.test.ts`; demo stills in
  `docs/evidence/style-registry/`; demo video with frame code verified (90/90 frames).
- **Remaining:** register CELESTIAL (Phase 01 thread, ADR-013); typed resource helpers once real packs exist.
- **Next action:** share spec with Phase 01 thread; review its `style.json` when it lands.

## P01 — CELESTIAL Phase 01

Owned by the Phase 01 thread; see `styles/celestial/docs/PHASE_01_PLAN.md`. Must stop after Phase 01 for
owner approval (Visual QA ≥ 85 on real renders). Core work does not finalize any CELESTIAL art decision.

## B, C — Camera and animation

Owned by the animation/camera thread: pure TypeScript under `core/animation/` and `core/camera/`, vitest
tests, neutral demo compositions exported as `CompositionDef[]` for `Root.tsx`. Root config changes go
through the core thread.
