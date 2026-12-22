# Project status

Last updated: 2026-12-22 (Vietnam time). See [CAPABILITY_REGISTRY.md](CAPABILITY_REGISTRY.md) for what
exists and for maturity definitions.

## Overview

| Id | Workstream | Priority | Thread | Status | Branch / isolation | Integration readiness |
|---|---|---|---|---|---|---|
| P01 | CELESTIAL art direction | Critical | Phase 01 | Revision round done, resubmitted for owner review (self-score 86/100, needs 85) | `claude/project-thread-k7kfs9` | Owner decision: approve Phase 01, or name further changes |
| A | Rendering infrastructure | Critical | Core | Merged | PR #3 | On main |
| I | Style Pack architecture & registry | Critical | Core | Merged | PR #3 | On main |
| B | Cinematic camera system | Critical | Animation | Merged | PR #2 | On main |
| C | Animation & motion mathematics | Critical | Animation | Merged | PR #2 | On main |
| D | Asset production pipeline | Critical | Assets | First version merged | [PR #7](https://github.com/nhan452010-dot/mini-animation-studio/pull/7) (replaces #4) | On main; follow-ups below |
| E | Automated QA | High | QA | Merged | [PR #5](https://github.com/nhan452010-dot/mini-animation-studio/pull/5), [PR #9](https://github.com/nhan452010-dot/mini-animation-studio/pull/9) | On main, runs in CI |
| F | Advanced rendering & shader research | High | — | Not started | — | — |
| G | Audio foundation | Medium | — | Not started | — | — |
| H | Typography foundation | Medium | Typography | First version merged | [PR #11](https://github.com/nhan452010-dot/mini-animation-studio/pull/11) | On main; follow-ups below |
| J | Production workflow architecture | High | — | Not started | — | — |
| K | Resource reusability & library growth | High | — | Not started | — | — |

## Order of work

Phase 01 and H (style-independent typography and subtitles) run in parallel, as the owner asked on
2026-12-22. Phase 01 is still the only authorized art phase. The remaining queue is F, J + K, then G.
CI (`.github/workflows/ci.yml`) runs the unit tests, a render and the QA self-test on every PR.

## D — Asset pipeline

- **Completed:** `assets/shared/<id>` with metadata v1, Blender sample, Meshopt compression, publishing to
  `public/` before every bundle, R3F loading (`SharedModel`, `assetUrl`), demo `Core-Asset-Demo`.
- **Validation evidence:** sample rebuilt with Blender 4.3.0 and 5.3.1 with identical materials; renders
  from a clean checkout in CI.
- **Remaining:** metadata for type, scope, approval status, compatible styles, dependencies and preview;
  style and project scopes; LOD, texture compression, instancing comparison, rigged character with clips.
- **Next action:** branch `claude/project-thread-u939qo` (`48ec81f`) has a richer schema and two Blender
  generators that were never run. Bring them in and migrate `orbit-study/metadata.json`.

## H — Typography foundation

- **Completed:** `core/typography`: font sets with a loading gate and coverage check, measured layout with
  Vietnamese line breaking and shrink-to-fit, chemistry and maths markup, number formats and counting
  numbers, text reveals, subtitles from word timings, SRT/VTT, six neutral demos.
- **Validation evidence:** unit tests; `npm run typography:verify` (13 frames: measured and painted widths
  differ by at most 0.045 px, no overflow, all boxes in the safe area); `docs/evidence/typography/`.
- **Remaining:** real narration timings (needs G); fractions; a dictionary for compound words if passing
  them by hand proves tedious.
- **Next action:** after Phase 01 approval, CELESTIAL can move its fonts and `ChemText` onto `FontSet` and
  `\ce{…}`. Phase 01 code was not changed.

## E — Automated QA

- **Completed:** picture, audio, camera, layout and asset checks, render comparison, reports, self-test.
- **Validation evidence:** `npm run qa:selftest` 36/36 cases, 54/54 findings, no false positives.
- **Remaining:** audio channels are mixed to mono, so clipping in one channel is only a warning and
  opposite-phase stereo reads as silence; no CLI option for camera samples; no unit tests for the audio
  detectors.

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
- **Next action:** maintain render verification as new compositions land.

## I — Style Pack architecture & registry

- **Objective:** let the studio host many independently selectable, versioned Style Packs.
- **Completed:** manifest spec v1 + JSON Schema, registry (validation, versions, compatibility, dependency
  graph and cycles, resource resolution, token merge, project/scene selection, mixability), React
  `StyleProvider`/`StyleScope`/`useStyle`, Node discovery + file checks, `styles/index.ts`, `styles/_template/`,
  `npm run styles:check`, neutral fixtures, render demo `Core-StyleRegistry-Demo`.
- **Validation evidence:** unit tests in `core/style-registry/**.test.ts`; demo stills in
  `docs/evidence/style-registry/`; demo video with frame code verified (90/90 frames).
- **Remaining:** typed resource helpers once real packs exist. CELESTIAL is registered (`styles/celestial/style.json`, 57 experimental resources).
- **Next action:** share spec with Phase 01 thread; review its `style.json` when it lands.

## P01 — CELESTIAL Phase 01

Resubmitted for owner review on 2026-12-22 after the revision round. Report: `styles/celestial/docs/PHASE_01_REPORT.md`.

- Delivered: tokens, LUMI turnaround and pose sheet, hero frames SF01–SF12 with AI prompts, prototypes A–C,
  lighting / materials / typography / worlds boards, ART_BIBLE, CHARACTER_BIBLE, VISUAL_QA, ASSET_MANIFEST.
- CELESTIAL is registered as a Style Pack; all resources are `experimental`.
- Revision round: sculpted cumulus clouds, LUMI hood/mantle/hands, weathered rock, masonry, ferns and bark, a
  foot-locked walk and a world-to-world cloud passage.
- Technical QA: 13 motion clips pass `npm run qa`.
- Visual QA self-score: **86/100** (first submission 79). No critical failure.
- Next: owner approves Phase 01 or names further changes. Phase 02 needs explicit approval.

## B, C — Camera and animation

PR #2 added `core/animation/`, `core/camera/` and demo compositions in
`src/Root.tsx`. The handover records 180 passing tests and 15 rendered demos.
