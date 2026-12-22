# Handoff report — Mini Animation Studio

Written 2026-12-21 (≈12:10 UTC / 19:10 ICT) for the AI coding agent that continues this project
(OpenAI Codex or another agent). Read `AGENTS.md` first for the rules; this file gives the state.

> **Update 2026-12-22:** this report is a snapshot from before the merges. PR #5 (QA) is merged, PR #7
> replaced PR #4 (assets), and CI, flicker checks and a complete capability registry were added. §5.2 and
> §5.3 are out of date. Current state: [PROJECT_STATUS.md](PROJECT_STATUS.md). Phase 01 (§5.1) is finished and approved.

**How to read the evidence markers**

- ✅ **Verified by the handoff author**: re-run or inspected while writing this file (commands in §10).
- 📄 **Reported**: stated by the thread or PR that did the work (commit message, PR body, evidence file,
  project notes), not re-run for this handoff.
- ❓ **Unverified / open**: not checked or not decided.

---

## 1. Project vision

The repository is meant to become a **reusable, multi-style motion graphics production studio**, not a
single video. The owner wants to request a video by giving a topic, script/brief, Style Pack, duration,
narration needs and output resolution, and have the studio reuse existing engine capabilities, Style Pack
resources and assets instead of rebuilding them.

- **CELESTIAL** is the first official Style Pack: original celestial fantasy for Vietnamese educational,
  scientific and narrative videos, inspired by the *mood* of *Sky: Children of the Light* (luminous skies,
  soft stylized 3D, vast scale, a small silent explorer character called LUMI). No copied assets.
- Future packs (FLOW, MICROCOSM, ANALOG, SATIRE, PAPERWORLD, KINETIC, NATURE, TECHNO, MINIMAL) are only
  architectural requirements. **Do not start them.**
- Default output: 9:16, 1440×2560, 30 fps, Vietnamese, Remotion + Three.js.

Two owner briefs define the work (both 2026-12-21): the **Phase 01 brief** (CELESTIAL art direction and
visual development, including the Visual QA rubric reproduced in `AGENTS.md`) and the **V2.0 multi-style
brief** (three layers and workstreams A–K, summarized in §6).

## 2. Architecture (three layers)

| Layer | Path | Contents | Rule |
|---|---|---|---|
| A · Core Engine | `core/` | render, style-registry, animation, camera, qa, assets, (audio, typography later) | No artistic decisions; never imports `styles/` or `projects/` |
| B · Style Packs | `styles/<id>/` | manifest `style.json`, `index.ts`, tokens, art docs, shaders, components, demos | May import `core/` |
| C · Video projects | `projects/<id>/` | brief, script, storyboard, scenes, render config, QA, outputs | May import both (none exist yet) |
| Entry | `src/` | `index.ts`, `Root.tsx` registers every layer's `compositions` | Only file that imports all layers |

Decisions are logged in `docs/ARCHITECTURE_DECISIONS.md` (ADR-001…014). Key ones: Node-only code in
`node/` folders (ADR-002); Style Pack = zod-validated `style.json` + `defineStylePack()` module, explicit
list in `styles/index.ts` (ADR-003); semver + version locking (ADR-005); author at full canvas size and let
presets scale output (ADR-007); `StudioCanvas` sets WebGL dpr to the render scale (ADR-008, 1.7× faster
previews); default concurrency 50 % of cores (ADR-009); browser/GL resolved in one place (ADR-012).
**ADR-013 is still Proposed**: CELESTIAL is registered as a Style Pack by adding `styles/celestial/style.json`
+ `index.ts` + one line in `styles/index.ts`, without moving files, resources marked `research`/`experimental`
until the owner approves.

## 3. Directory layout and conventions (main @ `8908ced`)

```
AGENTS.md                 agent rules (read first)
README.md                 quick start
core/render/              formats, presets, StudioCanvas, test cards, frame code; node/ = render, ffprobe, frames, diagnostics
core/style-registry/      manifest schema, registry, React StyleProvider/StyleScope; node/ = disk discovery
core/animation/           easing, closed-form springs, seeded random, noise/curl, principles, stagger, timeline, path, morph, wind, particles
core/camera/              moves (dolly/orbit/crane/fly/tracking/reveal/macro/spline/keyframe/dolly-zoom), rig, shake, blend, lens/DOF, validation
core/capabilities.ts, core/version.ts   capability ids + engine version (0.1.0)
styles/index.ts           installed packs (EMPTY list on main); styles/_template/ = pack template
src/Root.tsx              registers Core compositions in a <Folder name="Core">
scripts/                  render, probe, diagnose, benchmark, verify-render, styles-check, styles-schema
docs/                     PROJECT_STATUS, ARCHITECTURE_DECISIONS, CAPABILITY_REGISTRY, RENDERING, STYLE_PACK_SPEC, benchmarks/, evidence/
out/                      gitignored render output
```

Conventions: TypeScript strict, ESM, `moduleResolution: bundler`, relative imports, no aliases; vitest
`*.test.ts` next to sources; every module exports `compositions: CompositionDef[]`; IDs `Core-*`,
`Style-Celestial-*`, `Project-<id>-*`; render big files into `out/`, curated evidence into
`docs/evidence/<area>/`. Agreed but not yet built: `assets/shared/<id>/`, `styles/<pack>/assets/`,
`projects/<id>/assets/` as canonical sources, staged into a gitignored `public/` (see §5.3).

## 4. What is merged on `main`

| PR | Squash commit | Content | Evidence |
|---|---|---|---|
| — | `199127f` | "Create README.md" (owner created `main` via GitHub UI) | — |
| [#1](https://github.com/nhan452010-dot/mini-animation-studio/pull/1) | `741fc41` | Remotion + Three.js scaffold, `WebGLSmokeTest` | — |
| [#3](https://github.com/nhan452010-dot/mini-animation-studio/pull/3) | `73cff9d` | Workstream A rendering infrastructure + I Style Pack registry | 📄 47 tests at merge; benchmarks + verify report in `docs/` |
| [#2](https://github.com/nhan452010-dot/mini-animation-studio/pull/2) | `8908ced` | Workstreams C animation + B camera, 15 neutral demos registered in `Root.tsx` | 📄 180/180 tests at merge; `docs/evidence/camera/validation-report.md` |

✅ On `main` @ `8908ced` (2026-12-21, this container): `npm ci` OK, `npm run typecheck` clean,
`npm test` → **15 files, 180 tests passed**.

📄 Measured render facts (4 vCPU Xeon, 16.9 GB RAM, no GPU, `gl=swangle`; `docs/RENDERING.md`,
`docs/benchmarks/2026-12-21-4cpu-vm.md`):

- Test card preview 720×1280: 7.33 fps at concurrency 1, **10.94 fps at 2**, 9.57 fps at 4 (so 2 is the optimum).
- Production PNG 1440×2560: 3.6–4.6 fps. R3F default dpr instead of `StudioCanvas`: 4.29 fps (vs 7.33).
- `render:verify`: stills pixel-identical across browser launches; concurrency 1 vs 2 gives 60/60
  identical frames; frame code 60/60 in order; gray levels within 1/255 after H.264.
- Camera demos at 360×640 ≈ 0.13–0.25 s/frame; 2D SVG demos at 720×1280 ≈ 0.04–0.06 s/frame.
- Byte-identical PNG for frame 100 rendered alone vs in sequence (animation/camera thread).
- Camera validator caught real defects in the thread's own demos (keyframe velocity jumps, a 245°/s whip,
  5 shots passing through pillars), all fixed before merge.
- Known gaps: camera/animation demos not rendered at 1440×2560; DOF is computed but not drawn.

Large render files live outside git in the project files folder (`renders/core-engine/`,
`animation-camera/`), which the next agent may not have; the repo keeps small evidence only.

## 5. Unmerged work: branches, state, exact next steps

Summary (✅ all checked while writing this file):

| Branch | Head | Base | Open PR | State |
|---|---|---|---|---|
| `claude/project-thread-k7kfs9` | `a1ab55c` | `741fc41` (scaffold only) | none | Phase 01 WIP, paused |
| `codex/qa-validation` | `a7916dd` | `8908ced` | [#5](https://github.com/nhan452010-dot/mini-animation-studio/pull/5) | Workstream E completed on top of Claude WIP `a40cc7e` |
| `codex/asset-pipeline` | `8e7d81a` | `8908ced` | [#4](https://github.com/nhan452010-dot/mini-animation-studio/pull/4) | Workstream D first version |
| `claude/project-thread-x487k7` | `a40cc7e` | `8908ced` | none | QA WIP snapshot, superseded by `codex/qa-validation` (which contains it) |
| `claude/project-thread-u939qo` | `48ec81f` | `8908ced` | none (#2 merged earlier from this branch) | Workstream D WIP by Claude (schema + Blender generators, never run); overlaps PR #4 |

PRs #4 and #5 were opened from the owner's account at ≈09:26 UTC, after the Claude threads paused; they
were not written by the Claude threads. Both are mergeable (`mergeable_state: clean`).

Git bundles of the Claude branches are in the project files folder `backups/` (`phase01-wip.bundle` →
`a1ab55c`, `core-qa-wip.bundle` → `a40cc7e`, `core-engine-wip.bundle` → `845d244` pre-merge core,
`animation-camera-wip.bundle` → `8de8a4c` pre-merge animation, `asset-pipeline-wip.bundle` → `48ec81f`,
needs `8908ced` as prerequisite). The remote branches are the source of truth.

### 5.1 Phase 01 — CELESTIAL art direction (`claude/project-thread-k7kfs9`) — authorized phase, NOT finished

**Content** (all under `styles/celestial/`, plus a `src/Root.tsx` registration):

- `tokens/DESIGN_TOKENS.json` v0.1: 6 worlds (goldenDawn, celestialBlue, enchantedForest, astralNight,
  crimsonHorizon, ivorySanctuary), 8 lighting setups (goldenSunrise, softDaylight, overcastAtmospheric,
  forestFiltered, sunset, moonlight, celestialIllumination, scientificMacro), 10 material families,
  typography, motion, video safe area. `src/tokens.ts` gives typed access.
- `src/env/`: SkyDome, Terrain, instanced Grass with wind, Mountains, Motes, Stones, Clouds (lobe clusters),
  VolumetricClouds (raymarched slab), FloatingIsland, Trees (forest, untested); `src/lib/` atmosphere,
  noise (JS + GLSL), noiseVolume, seeded rng, frame time; `src/post/CinematicPost.tsx` (bloom, tone
  mapping, multiplicative split-tone grade, vignette).
- `src/character/`: LUMI procedural model, geometry, rig, 10 poses.
- `src/science/Molecule.tsx` + `data/molecules/{glucose,caffeine}.json` (RDKit coordinates;
  `scripts/make_molecule.py`), `src/typography/` (ChemText, @fontsource fonts with Vietnamese subsets,
  Greek fallback from Literata).
- Compositions: `Style-Celestial-ProtoA-GoldenMeadow`, `-ProtoB-CloudKingdom`, `-ProtoC-CelestialScience`
  (120 frames each), `-Board-LumiTurnaround`, `-Board-LumiPoseSheet`. **All are authored at 720×1280**
  (`PREVIEW` constant), which deviates from ADR-007 (author at 1440×2560 and scale output).
- `scripts/render.mjs`: own bundle-once render helper with a hardcoded headless-shell path
  (`chromium_headless_shell-1243`) and `gl: swangle`. Main's `npm run render` now does the same job.
- `docs/PHASE_01_PLAN.md`: audit facts and work order.

**Integration check** ✅: merging `origin/main` into this branch conflicts only in `src/Root.tsx`
(branch uses a flat map, main uses `CompositionDef[]` + `<Folder>`). With main's `Root.tsx` taken,
`tsc` is clean and 180 tests pass (Phase 01 has no unit tests). The CELESTIAL compositions must then be
re-registered, for example in a `<Folder name="Styles">`.

**Rendered evidence** 📄 (project files `celestial-phase01/evidence/`, not in git): ProtoA stills f0/60/119;
ProtoB stills f0/60/119 plus lobe vs hybrid cloud comparison at f60; ProtoC stills f30/100 and
`protoC_motion.mp4`; LUMI turnaround and pose sheet; `render-log.jsonl`. Decisions taken from these renders:
hybrid clouds (lobe clusters near + raymarched slab far) for Cloud Kingdom; split-tone grade must be
multiplicative (additive crushed shadows to black); in 9:16 at fov 42 the horizontal FOV is only ≈24°, so
keep the subject within ±10° of the aim; glide-pose petals must open sideways like wings. Raymarched
clouds cost ≈3 s/frame at preview size.

**Known issues** 📄: floating islands read a bit like inverted cones; lobe clouds show a faint edge halo;
LUMI's rear view reads "bee-like"; carbon colour was just changed to neutral `#30323E` and not re-rendered;
token "validated" statuses must be corrected to match what was actually rendered.

**Remaining Phase 01 deliverables** (from the owner's brief and the paused thread's resume note):

1. Rebase/merge onto current `main`; fix `Root.tsx`; decide whether to move compositions to 1440×2560
   canvas (ADR-007) and render previews with `--scale 0.5`.
2. Motion tests for ProtoA and ProtoB (3–5 s; previously `node styles/celestial/scripts/render.mjs video
   <id> out/x.mp4 --concurrency=2`, ≈4 min each) and inspect them for flicker/temporal artifacts.
3. SF04 Enchanted Forest (code written, untested) and the remaining **12 hero style frames SF01–SF12**
   (Golden Meadow, Ocean of Clouds, Floating Islands, Enchanted Forest, Ancient Sanctuary, Celestial
   Waterfall, Astral Ocean, Flight Through Light, Celestial Molecule, Microscopic Universe, Living Energy,
   Editorial Motion Graphics), 9:16 targeting 1440×2560, each with a written AI-generation prompt because no
   image generator is available. Frames that are not built must be listed as pending, not faked.
4. Boards: six-world palette board, lighting reference board, material reference board, typography system
   (titles, section titles, scientific labels, subtitles, numbers, chemical formulas, highlights; Vietnamese).
5. Motion studies where feasible: wind/grass, fabric, particles, camera, scientific transformation.
6. Documents: ART_BIBLE, CHARACTER_BIBLE, VISUAL_QA (scored report), PHASE_01_REPORT, DESIGN_TOKENS,
   ASSET_MANIFEST (origin + usage of every asset). ❓ The brief names `docs/ART_BIBLE.md`,
   `docs/CHARACTER_BIBLE.md`, `docs/VISUAL_QA.md`, `docs/PHASE_01_REPORT.md`, `design/DESIGN_TOKENS.json`,
   `design/ASSET_MANIFEST.json`, written before the multi-style layout existed. Recommended: keep the
   files in `styles/celestial/` (`docs/`, `tokens/`) and add short pointer files at the brief's paths;
   confirm with the owner if unsure.
7. Register CELESTIAL as a Style Pack (ADR-013): `styles/celestial/style.json` + `index.ts`, resources
   marked `research`/`experimental`; `npm run styles:check` must pass.
8. Honest Visual QA on real renders (rubric in `AGENTS.md`), fix what fails, open the Phase 01 PR with the
   final review package (art direction summary, 6 worlds, 12 frames or pending list, character sheets,
   lighting/material boards, typography, 3 prototypes, motion studies, QA report, limitations, Phase 02
   priorities). **Then STOP and wait for owner approval.** Score ≥ 85 is required; the owner decides.

### 5.2 Workstream E — automated QA (`codex/qa-validation`, PR #5)

History: the Claude core thread built the QA toolkit and paused at WIP `a40cc7e` ("not for merge", did
not typecheck). Its last full self-test was **30/33 cases passed, 51/51 expected findings detected**; the
3 failures were **false positives** (unexpected warnings) in the layout cases and the camera case, caused
by the camera check being mid-migration to `core/camera`'s validator. PR #5 continues from `a40cc7e`.

Content: `core/qa/` (video detectors: black, frozen, flicker, discontinuity, missing frames, format; audio
detectors: silence, clipping, loudness, A/V duration; camera adapter `checkCameraPath` over
`validateCameraStates` incl. `maxFovRate`; layout probe for safe area/overflow; asset reference check;
contact sheets, compare, HTML/Markdown/JSON reports; thresholds merged core → style → project);
`scripts/qa.ts`, `qa-compare.ts`, `qa-selftest.ts`; `npm run qa | qa:compare | qa:selftest`;
`docs/QA.md`; `docs/evidence/qa/`. It also rewrites `docs/PROJECT_STATUS.md`.

- ✅ typecheck clean, **185 tests passed** (16 files).
- 📄 Full self-test 2026-12-21 09:27Z: **33/33 cases, 51/51 findings, 0 unexpected**, 312.6 s
  (`docs/evidence/qa/selftest-report.md`). Not re-run for this handoff.
- 📄 The PR says the earlier layout false positives "did not reproduce with system Chromium";
  `docs/QA.md` suggests `STUDIO_BROWSER_EXECUTABLE=/usr/bin/chromium`. ❓ Not confirmed with the
  default `/opt/pw-browsers` headless shell; re-run `npm run qa:selftest` with the default browser before
  relying on the layout checks.

**Next steps:** review PR #5, re-run `npm run qa:selftest` in your environment, merge. Then add rows to
`docs/CAPABILITY_REGISTRY.md` for the QA capabilities.

### 5.3 Workstream D — asset pipeline (`codex/asset-pipeline`, PR #4)

There are **two overlapping D implementations**: the Claude WIP on `claude/project-thread-u939qo`
(`48ec81f`, pushed 07:34 UTC at the pause) and Codex's PR #4. They do not touch the same files.

**Claude WIP `48ec81f`** ✅ (diff read; 4 files, +541 lines; on its base `8908ced` typecheck is clean and 180 tests pass, no new tests):
`core/assets/schema.ts` (richer metadata: `type` model/character/animation/texture/hdri/material/shader/
font/audio/video/image/data; **scope** shared|style|project × **status** experimental|candidate|approved|
deprecated; source kind procedural/handmade/ai-generated/scanned/third-party/converted with tool, version,
seed parameters and origin; usage rights with license, commercialUse, attributionRequired, restrictions;
files with roles main/lod/texture/preview/source/variant; technical limits such as maxTriangles/maxBytes;
`validateMetadata`; one `asset.json` per asset folder), `core/assets/blender/common.py`, `make_rock.py`
(LOD), `make_crate.py` (Cycles texture bake + preview + manifest). 📄 **The Blender generators were
written but never run**, so their output is unverified. Its resume plan: `make_mannequin.py` (neutral rig
with idle/wave/walk clips), `build_all.py`, run and inspect; Node tools in `core/assets/node` (stage into
`public/` via hard links, inspect, validate, optimize: dedup/weld/meshopt LOD/quantize/WebP/KTX2, with
real measurements); `registry.ts` + `assetUrl()`; R3F glTF hook with `delayRender` and
`AnimationMixer.setTime(frame / fps)`; `Core-Assets-*` demos (gallery, rig, instancing benchmark); JSON
Schema, tests, devDeps, `prestudio`/`prerender` hooks, evidence.

Tool facts from that thread 📄: Blender 5.3.1 as Python module (`bpy` wheel in a venv, headless) works,
Cycles CPU works, EEVEE does not (no GPU/EGL); bpy lacks Draco/meshopt, so compression goes through
glTF Transform 4.5.1; `meshoptimizer`, `sharp`, `ktx2-encoder` (npm) install; `toktx` cannot be downloaded
(GitHub release blocked by proxy); no AI 3D/texture service. Agreed design with the core thread: canonical
sources in `assets/shared/<id>/`, `styles/<pack>/assets/`, `projects/<id>/assets/`; a stage step
hard-links them (copy fallback) into gitignored `public/shared|styles|projects/...`; one `assetUrl(scope,
id, file)` helper over `staticFile`; npm `prestudio`/`prerender` hooks. ❓ Blender is not installed in a
fresh container (`which blender` finds nothing); the bpy venv was local to that thread.

PR #4 content: `assets/shared/orbit-study/` (Blender `generate.py`, `metadata.json`, Meshopt-compressed
`model.glb` 65,568 bytes), `core/assets/` (zod metadata schema v1, `SharedModel` R3F loader with Meshopt
decoder, `AssetDemo`), `scripts/assets/` (`assets:sync` hard-links into `public/assets/shared/`,
`assets:compress`), `docs/ASSETS.md`, devDeps `@gltf-transform/*` 4.5.1 + `meshoptimizer`.

- ✅ typecheck clean, **182 tests passed** (16 files). ✅ Merging #4 and #5 together: no conflicts,
  typecheck clean, **187 tests passed**.
- 📄 Blender **4.3.2** headless export 256,252 → 65,568 bytes (−74.4 %); 30 frames at 720×720 in 14.1 s
  (2.12 fps) while QA ran concurrently.

Gaps against the V2.0 brief and the agreed design (✅ from the diff), to address in follow-ups:

- Metadata lacks asset **type**, **scope** (shared/style/project) × **status** (experimental/approved/
  deprecated), **compatible styles**, **dependencies**, **approval status**, **preview image**, technical
  specs; only `license`/`creator` cover rights.
- Only shared scope; staging path is `public/assets/shared/`, not the agreed namespaced
  `public/shared|styles|projects/`; `assetUrl(id)` takes no scope. No prune of deleted assets.
- `Core-Asset-Demo` is registered as a bare `<Composition>` outside the `Core` folder instead of through a
  `CompositionDef[]` export.
- Not yet covered: LOD, instancing vs separate meshes comparison, texture baking, KTX2/WebP texture
  compression, rigged character + animation clip (neutral rig, deterministic `AnimationMixer` driven by
  frame), real measurements of those.

Most of these gaps are exactly what the Claude WIP `48ec81f` schema and plan cover.

**Next steps (recommended):**

1. Review and merge PR #4 (after or with #5): it is the working, tested path (export → Meshopt →
   staging → R3F loading).
2. In a follow-up PR, bring in `core/assets/schema.ts` and the Blender generators from `48ec81f`
   (`git checkout origin/claude/project-thread-u939qo -- core/assets/schema.ts core/assets/blender`),
   replace the v1 metadata with it (migrate `orbit-study/metadata.json`), and generalize staging to
   `public/shared|styles|projects/` with a scoped `assetUrl(scope, id, file)`.
3. Run the Blender generators for real (install `bpy` in a Python 3.13 venv, or use a local Blender),
   inspect the GLBs and Cycles previews, then add the mannequin rig + clips, LOD/instancing/KTX2
   comparisons with measured numbers, and `Core-Assets-*` demos registered via `CompositionDef[]`.

Keep all assets neutral; no CELESTIAL characters or environments before Phase 01 approval.

## 6. Workstreams not started

Scopes are from the owner's V2.0 brief. Queue agreed by the coordinator: **F → J + K (together) → G → H**.
Each needs real validation (renders, tests) and neutral fixtures, not CELESTIAL final art.

| Id | Priority | Scope | Depends on |
|---|---|---|---|
| F · Advanced rendering & shader research | High | Volumetric clouds, raymarching, atmospheric scattering, procedural sky/grass, instancing, wind, stylized water/waterfalls, cloth, soft shadows, bloom, god rays, fog, particles, translucency, painterly/outline/screen-space effects. For each: quality, perf, complexity, memory, Remotion/CPU compatibility, reuse. Isolated prototypes with real renders; never "approved". | A (merged). Start after Phase 01 prototypes to avoid duplicating `styles/celestial/src/env` (sky, clouds, grass already exist there: generalize, do not rewrite) |
| G · Audio foundation | Medium | Voice-over, timeline sync, music, SFX, ducking, fades, loudness normalization, clipping prevention, silence detection, narration timing, beat detection, music-driven animation, audio presets in render (A gap). TTS (e.g. ElevenLabs) only if the owner provides credentials. No CELESTIAL sound identity yet. | A, E (audio QA exists in #5) |
| H · Typography foundation | Medium | Vietnamese/Unicode, font loading, measurement, wrapping, overflow prevention, subtitles timing, safe-zone placement, scientific notation, chemical formulas, math symbols, animated numbers, text animation; neutral presets. Reuse Phase 01 `ChemText`/font loading ideas without moving them. | A; E layout probe |
| J · Production workflow | High | Schemas for brief, `project.json` (projectId, primaryStyle, styleVersion, secondaryStyles, language, durationSeconds, width, height, fps), script, storyboard, scene metadata, narration timing, asset needs, render config, QA reports, status, deliverables; the 16-step process from brief to delivery. No automation before capabilities are validated. | I (style selection), A |
| K · Reusability & library growth | High | Search order (core → pack → shared assets → components → adapt → create); promotion process with review, metadata, compatible styles; never auto-promote project code. | D (asset metadata), I, J |

## 7. Ownership and merge rules

The Claude threads used these rules; keep them even with a single agent:

- **Root config** (`package.json`, `package-lock.json`, `tsconfig.json`, `remotion.config.ts`,
  `vitest.config.ts`, `src/Root.tsx`) changes go in small, clearly described commits; adding a module's
  compositions to `Root.tsx` is one line.
- `core/*` areas: render + style-registry + qa (core owner), animation + camera + assets (animation
  owner). `styles/celestial/**` belongs to Phase 01; do not restructure it without need.
- **Merge order now:** PR #5 (QA) → PR #4 (assets) (they merge cleanly in either order) → D follow-up
  that ports the Claude WIP `48ec81f` (§5.3) → Phase 01 branch rebased on the result → later workstreams.
  Phase 01 is independent of D/E and may be rebased at any time. Each PR: typecheck + tests + the relevant renders, then merge.
- The owner allowed agents to merge their own PRs after a sound self-review. A merged phase PR is not
  approval of the next phase.
- No force-push or history rewrite on shared branches; do not delete the Claude branches (they are the
  backup of the paused work).
- Update `docs/PROJECT_STATUS.md` and `docs/CAPABILITY_REGISTRY.md` when work lands (PR #5 already
  refreshes `PROJECT_STATUS.md`; on main it is stale and still says D/E not started and `main` missing).

## 8. Environment facts and gotchas

- **CPU only**: 4 vCPU, no GPU. WebGL = ANGLE on SwiftShader, Chromium flag `--gl=swangle`
  (`STUDIO_GL`, default `swangle`; on a GPU machine try `angle-egl`, `angle`, `egl`).
- **Render browser**: Remotion cannot download its browser here (`remotion.media` blocked). The engine
  picks the newest local headless shell under `/opt/pw-browsers/` (✅ `chromium_headless_shell-1243`
  present); override with `STUDIO_BROWSER_EXECUTABLE`. Phase 01's `render.mjs` hardcodes
  `/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell`.
- Concurrency 2 (= `"50%"`) is the fastest on 4 vCPU; 4 is slower. Use `StudioCanvas` (dpr fix).
- System FFmpeg 6.1.1 (`/usr/bin/ffmpeg` ✅) has the analysis filters QA needs; Remotion's bundled
  FFmpeg does not (`STUDIO_FFMPEG`, `STUDIO_FFPROBE` override).
- **three is pinned to 0.187.0** (and `@types/three` 0.187.0) because `postprocessing` 6.39 requires
  three < 0.188. Remotion packages are pinned to **4.0.550** and must stay equal.
- Toolchain ✅: Node v22.23.5, TypeScript ^7.1.2, vitest ^5.1.2, tsx, zod 4, Python 3.13.
- Remotion `renderMedia` needs `outputLocation`, otherwise the video is silently not written (Phase 01
  found this). `Config.*` in `remotion.config.ts` only affects the Remotion CLI; scripts pass options
  explicitly.
- Blender: 5.3.1 `bpy` wheel worked headless (Cycles CPU only, no EEVEE) in one session; not preinstalled.
  PR #4 used Blender 4.3.2 elsewhere.
- **No image generation, no AI 3D/texture service, no TTS credentials.** Hero frames are real Three.js
  renders plus written prompts; never present a render as an AI concept or vice versa.
- Fonts: @fontsource Be Vietnam Pro, Cormorant Garamond, Fraunces, Literata, Lora, Playfair Display (OFL,
  Vietnamese subsets). The test card uses system DejaVu.
- **Empty-repo lesson**: the repo started empty. The first branch pushed to an empty GitHub repo becomes
  the default branch, so nothing was pushed until the owner created `main` with "Add a README" in the web
  UI. In the Claude sandbox, git pushes were allowed only to the session's own `claude/...` branch; PRs
  were squash-merged with `gh api -X PUT repos/.../pulls/N/merge`.
- Remotion license (4.0.550): free for individuals, companies up to 3 employees and non-profits; larger
  for-profit organisations need a Company License. ❓ The owner's status was not checked.
- Determinism verified on one machine and browser build only; other Chrome/SwiftShader versions may
  differ by a few pixels.

## 9. How to run things

```sh
npm ci
npm run typecheck                 # tsc --noEmit
npm test                          # vitest run
npm run diagnose                  # environment + WebGL probe in the render browser (--quick, --json f)
npm run studio                    # Remotion Studio
npm run render -- Core-Render-TestCard --quality preview          # draft|preview|standard|production
npm run render -- <CompositionId> --still 45 --quality standard   # one still
npm run render -- <CompositionId> --frames 0-89 --scale 0.5 --out out/x.mp4
npm run probe -- out/x.mp4 --width 720 --height 1280 --fps 30
npm run render:verify             # determinism / completeness / levels report → out/verify/report.md
npm run benchmark                 # → docs/benchmarks/<date>-<host>.{json,md}
npm run styles:check              # validate Style Packs
# after PR #5:
npm run qa -- out/x.mp4 --expect 720x1280@30 --frames 120 [--context ctx.json] [--style celestial]
npm run qa:selftest               # ~5 min, renders defective fixtures
# after PR #4:
npm run assets:sync && npm run render -- Core-Asset-Demo --quality standard --frames 0-29
```

Presets: draft 0.25 scale JPEG 70 CRF 30 · preview 0.5 JPEG 85 CRF 23 · standard 1.0 JPEG 92 CRF 20 ·
production 1.0 PNG CRF 16; all H.264 yuv420p bt709. Every render writes a JSON log to `out/logs/`.

## 10. How this report was verified

On 2026-12-21 ≈12:05–12:10 UTC in a fresh container: `git fetch` of all branches; `npm ci`, typecheck and
vitest on `main`, on `codex/qa-validation`, on `codex/asset-pipeline`, on a temporary merge of the two and on `claude/project-thread-u939qo` (`48ec81f`);
a temporary merge of `main` into the Phase 01 branch (conflict check, typecheck, tests); `gh api` for PR
states; reading the three paused threads, the owner's two briefs and the project notes. No render was run
for this report, and no project code was changed.
