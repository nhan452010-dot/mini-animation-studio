# Project status

Last updated: 2026-12-31 (Vietnam time). See [CAPABILITY_REGISTRY.md](CAPABILITY_REGISTRY.md) for what
exists and for maturity definitions.

## Overview

| Id | Workstream | Priority | Thread | Status | Branch / isolation | Integration readiness |
|---|---|---|---|---|---|---|
| P01 | CELESTIAL art direction | Critical | Phase 01 | Approved by the owner on 2026-12-22 (self-score 86/100, needs 85) | `claude/project-thread-k7kfs9` | Design direction approved |
| P02 | CELESTIAL photosynthesis | Critical | Phase 02 | Stage 1 merged (PR #17) and reviewed: storyboard needs corrections. Set aside by the owner on 2026-12-22 | — | Waits for the owner's word; storyboard not approved |
| A | Rendering infrastructure | Critical | Core | Merged | PR #3 | On main |
| I | Style Pack architecture & registry | Critical | Core | Merged | PR #3 | On main |
| B | Cinematic camera system | Critical | Animation | Merged | PR #2 | On main |
| C | Animation & motion mathematics | Critical | Animation | Merged | PR #2 | On main |
| D | Asset production pipeline | Critical | Assets | First version merged, metadata format 2 added with J + K | [PR #7](https://github.com/nhan452010-dot/mini-animation-studio/pull/7) (replaces #4) | On main; follow-ups below |
| E | Automated QA | High | QA | Merged | [PR #5](https://github.com/nhan452010-dot/mini-animation-studio/pull/5), [PR #9](https://github.com/nhan452010-dot/mini-animation-studio/pull/9) | On main, runs in CI |
| F | Advanced rendering & shader research | High | Studio completion | First version: 21 techniques rendered, measured and evaluated | `core/effects`, [SHADER_RESEARCH.md](SHADER_RESEARCH.md) | Neutral building blocks; no video uses them yet |
| G | Audio foundation | Medium | Audio | First version merged; sound identity of a style now in `style.json` | [PR #13](https://github.com/nhan452010-dot/mini-animation-studio/pull/13) | On main; follow-ups below |
| H | Typography foundation | Medium | Typography | First version merged | [PR #11](https://github.com/nhan452010-dot/mini-animation-studio/pull/11) | On main; follow-ups below |
| J | Production workflow architecture | High | Workflow | First version complete; reusable segments added | [PR #14](https://github.com/nhan452010-dot/mini-animation-studio/pull/14) | Connected to G |
| K | Resource reusability & library growth | High | Workflow | First version complete | [PR #14](https://github.com/nhan452010-dot/mini-animation-studio/pull/14) | No open dependency |
| L | Photoreal clips with Blender | High | Dragon raid | First film finished and accepted by the owner on 2026-12-23 | PR #18, #19 | Stands alone in [`blender/dragon-raid`](../blender/dragon-raid/README.md) |
| M | REALISTIC Style Pack | High | Realistic style | Blender library with link to text, sound and QA; 14 people who act and speak ([PEOPLE.md](../styles/realistic/docs/PEOPLE.md)); the floating market of Cai Rang ([FLOATING_MARKET.md](../styles/realistic/docs/FLOATING_MARKET.md)) | PR #20, people: PR #22, market: PR #23 | Gestures, framings, presets and fault check for new clips: [CLIPS.md](../styles/realistic/docs/CLIPS.md). Usable; the owner chose realistic faces and has not reviewed the rest of the library |
| N | Comedy clip "Treo gì bán nấy" | High | TikTok comedy | Final picture (62 s, 1080 × 1920) handed to the owner on 2026-12-25; storyboard and motion draft were approved | PR #24 | First clip made with the REALISTIC library: [`blender/treo-gi-ban-nay`](../blender/treo-gi-ban-nay/README.md) |
| O | Comedy clip "Cấm cười" (duet) | High | TikTok comedy | Scenes 6 and 7 (26 s, 1080 × 1920) handed to the owner on 2026-12-26, opinion pending; the dance and the draft were approved, the script of 88 s as a whole is not | #26 | Two people move as in a clip of the owner: [`blender/cam-cuoi`](../blender/cam-cuoi/README.md) |
| P | Comedy clip "Nồi cơm của ngoại" (boat race) | High | TikTok comedy | Whole film (63 s, 1080 × 1920, 60 pictures a second) handed to the owner on 2026-12-29, opinion pending | - | A race seen through the passenger's eyes: [`blender/dua-ghe`](../blender/dua-ghe/README.md) |
| Q | Fireworks film "Tia lửa 1.200 năm" | High | Fireworks script | Script, 28 shots, moving storyboard, first kits and one worked example (116 s, 1920 × 1080, wide since 2026-12-31 as the owner wished). The owner said yes to the script on 2026-12-31 and asked for far more beautiful, overwhelming pictures ("The bar" in `docs/LOOK.md` of the film). Cut into 18 cards for several Codex accounts at the same time | #29 | A film that plays from end to end from the first day, storyboard where a shot is not built: [`blender/tia-lua-1200-nam`](../blender/tia-lua-1200-nam/README.md) |

## Order of work

On 2026-12-24 the owner decided to **finish the studio before any new clip**. Open, in this order:

1. People who can act, for the realistic style: first version done on 2026-12-24, waits for the owner's opinion.
2. Cai Rang boats, goods and clothes into the realistic library: done on 2026-12-24, waits for the owner's opinion.
3. The chosen narration voice (Nhật Phong): a sample video with it was made on 2026-12-24 and waits for the owner's
   opinion. The free ElevenLabs plan has no commercial licence.
4. CELESTIAL Phase 02 (photosynthesis): on hold. Its stages are storyboard, science scenes, preview, full-size render
   with the remaining worlds; each needs the owner's review. Only Stage 1 was ever authorized.

Left out on purpose until a scene needs them: automatic levels of detail, KTX2 textures, rigged GLB characters in the
browser renderer.

### Photosynthesis, Stage 1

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
- **Added 2026-12-24:** rendering in segments that are kept, reused and shared between machines. On the sample video, a
  change of sound alone rendered 0 of 700 frames again, a change in one scene 212 of 700; all passed technical QA.
- **Remaining:** music in a project (proven by tests only); sharing tried with two processes on one
  machine, not yet with two machines.
- **Next action:** a first production project with owner approval gates.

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
- **Added 2026-12-24:** the sound identity has its place in `style.json` (field `sound`), is inherited and checked, and
  gives a video named cues. REALISTIC uses it.
- **Voice:** the owner chose Nhật Phong (ElevenLabs library) on 2026-12-24. A copy of the sample video with this voice
  exists outside git, because the repository is public. A published video needs a paid plan.
- **Remaining:** the owner's opinion on that sample; real music.
- **Not decided on purpose:** CELESTIAL's sound identity.
- **Next action:** the first video with this voice, once a plan with a commercial licence is decided.

## F — Advanced rendering and shader research

- **Completed:** `core/effects`: full-screen effects, material additions, scene elements and cloth, all neutral and driven
  by frame and seed; laboratory `Core-Effects-*` (21 techniques, each with an off switch); `npm run effects:benchmark`.
- **Validation evidence:** unit tests; stills and full-size crops inspected; every technique identical in every pixel when
  a frame is rendered alone or in a series; costs in [SHADER_RESEARCH.md](SHADER_RESEARCH.md).
- **Findings:** cloud layer, depth of field and the painterly filter cost 3 to 8 s per full-size frame on this machine.
  The grain of CELESTIAL followed a clock; fixed, same look.
- **Remaining:** first use in a real scene; measurements on a graphics card, if one is ever rented.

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
- **Added 2026-12-24:** segments and several browsers, about twice as fast on 4 vCPU ([RENDERING.md](RENDERING.md#segments-and-several-browsers)).
- **Remaining:** GPU-machine benchmark when one exists.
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
- **Next action:** none open.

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
