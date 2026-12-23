# Project status

Last updated: 2026-12-23 (Vietnam time). See [CAPABILITY_REGISTRY.md](CAPABILITY_REGISTRY.md) for what
exists and for maturity definitions.

## Overview

| Id | Workstream | Priority | Thread | Status | Branch / isolation | Integration readiness |
|---|---|---|---|---|---|---|
| P01 | CELESTIAL art direction | Critical | Phase 01 | Approved by the owner on 2026-12-22 (self-score 86/100, needs 85) | `claude/project-thread-k7kfs9` | Design direction approved |
| P02 | CELESTIAL photosynthesis | Critical | Phase 02 | Stage 1 submitted for review | `codex/phase02-stage1` | Await owner storyboard review before Stage 2 |
| A | Rendering infrastructure | Critical | Core | Merged | PR #3 | On main |
| I | Style Pack architecture & registry | Critical | Core | Merged | PR #3 | On main |
| B | Cinematic camera system | Critical | Animation | Merged | PR #2 | On main |
| C | Animation & motion mathematics | Critical | Animation | Merged | PR #2 | On main |
| D | Asset production pipeline | Critical | Assets | First version merged, metadata format 2 added with J + K | [PR #7](https://github.com/nhan452010-dot/mini-animation-studio/pull/7) (replaces #4) | On main; follow-ups below |
| E | Automated QA | High | QA | Merged | [PR #5](https://github.com/nhan452010-dot/mini-animation-studio/pull/5), [PR #9](https://github.com/nhan452010-dot/mini-animation-studio/pull/9) | On main, runs in CI |
| F | Advanced rendering & shader research | High | — | Not started | — | — |
| G | Audio foundation | Medium | Audio | First version merged | [PR #13](https://github.com/nhan452010-dot/mini-animation-studio/pull/13) | On main; follow-ups below |
| H | Typography foundation | Medium | Typography | First version merged | [PR #11](https://github.com/nhan452010-dot/mini-animation-studio/pull/11) | On main; follow-ups below |
| J | Production workflow architecture | High | Workflow | First version complete | [PR #14](https://github.com/nhan452010-dot/mini-animation-studio/pull/14) | Connected to G |
| K | Resource reusability & library growth | High | Workflow | First version complete | [PR #14](https://github.com/nhan452010-dot/mini-animation-studio/pull/14) | No open dependency |
| L | Photoreal clips with Blender | High | Dragon raid | First film finished and accepted by the owner on 2026-12-23 | PR #18, #19 | Stands alone in [`blender/dragon-raid`](../blender/dragon-raid/README.md) |
| M | REALISTIC Style Pack | High | Realistic style | First version: Blender library and link to text, sound and QA | `claude/project-thread-qinesh` | Usable; the owner has not reviewed the library. People, more building styles and faster rendering are later work |

## Order of work

The owner approved the Phase 02 plan. Only **Stage 1** is authorized. F remains separate.

1. Storyboard and technical foundation for [photosynthesis](../projects/photosynthesis/): research, estimated
   voice timing, rough frames, grass benchmark, camera study and sound options. Stop for storyboard approval.
2. LUMI and science scenes (blocked).
3. Assembly and 720×1280 preview (blocked).
4. Full-size render, remaining four worlds and library (blocked).

[Stage 1 storyboard and inspection notes](../projects/photosynthesis/README.md) ·
[Clip QA](evidence/photosynthesis/qa-report.md) · [Grass data](evidence/photosynthesis/grass.md).
The project has five storyboard panels, a four-second camera study and seven estimated lines over
29 seconds. The experimental manifest still triggers the registry's generic approval warning. The
owner approved the Phase 01 direction, while production assets and the storyboard remain unapproved.

Each stage needs its own owner review. No voice generation or audio selection in Stage 1.
CI (`.github/workflows/ci.yml`) runs the unit tests, a render and the QA self-test on every PR.

## D — Asset pipeline

- **Completed:** assets with metadata format 2 (type, scope, status, rights, compatible styles, dependencies,
  preview) for the shared, style and project scopes; Blender sample, Meshopt compression, publishing to
  `public/` before every bundle, R3F loading (`SharedModel`, `assetUrl`), demo `Core-Asset-Demo`.
- **Validation evidence:** unit tests; sample rebuilt with Blender 4.3.0 and 5.3.1 with identical materials;
  renders from a clean checkout in CI.
- **Remaining:** LOD, texture compression, instancing comparison, rigged character with clips. No Style Pack
  owns an asset with metadata yet.
- **Next action:** branch `claude/project-thread-u939qo` (`48ec81f`) has two Blender generators that were never
  run; its schema is superseded by format 2.

## J — Production workflow

- **Completed:** `core/workflow`: schemas for brief, script, storyboard, project settings, reviews and render
  records; timing from narration; one composition per video and per scene; the sixteen steps derived from the
  files; two owner approvals; preview and production render with the sound mix and technical QA; project template
  and commands.
- **Validation evidence:** unit tests; `projects/sample-blue-sky/`, a neutral 23 s test video with a
  synthetic Vietnamese voice, taken through all steps, with its QA reports and artistic reviews in the same folder.
- **Remaining:** a natural voice; music in a project (proven by tests only); a way to change only the sound of a
  long video without rendering its pictures again.
- **Next action:** a first production project with owner approval gates, CELESTIAL photosynthesis (25–30 s).

## K — Resource reusability

- **Completed:** `core/library`: one search over engine, Style Packs, assets and project-made things; resource
  plans checked against the library; promotion with five checks and a review.
- **Validation evidence:** unit tests; `npm run library:check` in CI; the plan of the sample video (seven
  reused, two new and deliberately not promoted).
- **Remaining:** no resource has been promoted yet, so that path is proven by tests only. A shared library pack
  is created with its first resource.

## H — Typography foundation

- **Completed:** `core/typography`: font sets with a loading gate and coverage check, measured layout with
  Vietnamese line breaking and shrink-to-fit, chemistry and maths markup, number formats and counting
  numbers, text reveals, subtitles from word timings, SRT/VTT, six neutral demos.
- **Validation evidence:** unit tests; `npm run typography:verify` (13 frames: measured and painted widths
  differ by at most 0.045 px, no overflow, all boxes in the safe area); `docs/evidence/typography/`.
- **Remaining:** a test with a natural voice (see G); fractions; a dictionary for compound words if passing
  them by hand proves tedious.
- **Next action:** in Phase 02, CELESTIAL can move its fonts and `ChemText` onto `FontSet` and
  `\ce{…}`. Phase 01 code was not changed.

## G — Audio foundation

- **Completed:** `core/audio`: narration and mix schemas, word timings (TTS characters, Whisper forced alignment,
  pauses), loudness-based levels, ducking, fades, loops, mastered mixdown, beats and band levels for motion, sound
  identity schema for Style Packs, `--audio` in the renderer, stereo and loudness-target checks in QA.
- **Validation evidence:** unit tests; `npm run audio:verify` ([report](evidence/audio/verify-report.md)); the demo
  video `Core-Audio-Mix` passes `npm run qa` at the −14 LUFS target.
- **Remaining:** a natural Vietnamese voice and real music. The owner allowed ElevenLabs credits for voice tests
  (2026-12-22); the speech tools of the connector are still switched off in the owner's settings. The free plan has
  no commercial licence, so a published video needs a plan or another voice.
- **Not decided on purpose:** CELESTIAL's sound identity.
- **Next action:** defer voice tests until separately authorized.

## E — Automated QA

- **Completed:** picture, audio, camera, layout and asset checks, render comparison, reports, self-test.
- **Validation evidence:** `npm run qa:selftest` 40/40 cases, 63/63 findings, no false positives.
- **Remaining:** no CLI option for camera samples.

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
- **Remaining:** GPU-machine benchmark when one exists; render queue /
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

Approved by the owner on 2026-12-22 after the revision round. Report: `styles/celestial/docs/PHASE_01_REPORT.md`.

- Delivered: tokens, LUMI turnaround and pose sheet, hero frames SF01–SF12 with AI prompts, prototypes A–C,
  lighting / materials / typography / worlds boards, ART_BIBLE, CHARACTER_BIBLE, VISUAL_QA, ASSET_MANIFEST.
- CELESTIAL is registered as a Style Pack; all resources are `experimental`.
- Revision round: sculpted cumulus clouds, LUMI hood/mantle/hands, weathered rock, masonry, ferns and bark, a
  foot-locked walk and a world-to-world cloud passage.
- Technical QA: 13 motion clips pass `npm run qa`.
- Visual QA self-score: **86/100** (first submission 79). No critical failure.
- Next: Phase 02 Stage 1 only, as recorded above.

## B, C — Camera and animation

PR #2 added `core/animation/`, `core/camera/` and demo compositions in
`src/Root.tsx`. The handover records 180 passing tests and 15 rendered demos.
