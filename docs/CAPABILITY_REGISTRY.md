# Capability registry

What the studio can already do, where it lives, and how far it is validated. Search here (and in the
selected Style Pack) before building anything new; `npm run library:search -- "<words>"` searches this
document, the Style Packs and the assets together ([RESOURCE_LIBRARY.md](RESOURCE_LIBRARY.md)). Capability ids match `core/capabilities.ts`, which
Style Packs reference in `requires.capabilities`.

Maturity ladder: **Research** → **Experimental prototype** → **Technical implementation** →
**Validated component** → **Production-ready** (used in a delivered video) → **Artistically approved**
(owner sign-off; style-specific only).

## Core Engine (Layer A)

| Capability id | What | Location | Docs | Maturity | Styles | Known limitations | Example |
|---|---|---|---|---|---|---|---|
| `render.formats` | Canvas formats (9:16 default, 16:9, 1:1, 4:5, custom aspect), even-size rounding, platform-neutral safe areas | `core/render/formats.ts` | RENDERING.md | Validated | all | fps limited to 24/25/30/48/50/60 | `makeFormat("4:5", 2000)` |
| `render.presets` | Quality presets, render job schema, settings resolution with overrides | `core/render/presets.ts` | RENDERING.md | Validated | all | H.264 video, AAC sound | `resolveRenderSettings("preview", comp)` |
| `render.three` | `StudioCanvas`: ThreeCanvas sized to the composition, dpr = render scale | `core/render/components/StudioCanvas.tsx` | RENDERING.md, ADR-008 | Validated | all | CPU WebGL (SwiftShader) on the render box | `<StudioCanvas camera={…}>…</StudioCanvas>` |
| `render.postprocessing` | `@react-three/postprocessing` 3 / `postprocessing` 6.39 (bloom, tone mapping) | dependency; `src/diagnostics/WebGLSmokeTest.tsx` | RENDERING.md | Technical implementation (smoke render only) | all | pins three to 0.187 (postprocessing needs < 0.188) | `<EffectComposer><Bloom/></EffectComposer>` |
| `render.test-card` | Neutral test compositions: bars, gray steps, ramp, Vietnamese glyphs, 3D load, motion, safe areas | `core/render/components/TestCard.tsx` | RENDERING.md | Validated | none (technical) | system fonts (DejaVu) | `npm run render -- Core-Render-TestCard` |
| `render.frame-code` | Frame number encoded in the picture + decoder + sequence check | `core/render/frame-code.ts`, `FrameCodeStrip.tsx`, `node/frames.ts` | RENDERING.md, ADR-011 | Validated | none (technical) | test compositions only | `verifyFrameCodes(mp4, frames)` |
| `render.diagnostics` | Environment diagnostics incl. WebGL probe inside the render browser | `core/render/node/diagnostics.ts` | RENDERING.md | Validated | all | memory sampler Linux-only | `npm run diagnose` |
| `render.ffprobe` | FFprobe wrapper and output validation (size, fps, frames, duration, codec, pix_fmt, color, audio drift) | `core/render/node/ffprobe.ts` | RENDERING.md | Validated | all | — | `npm run probe -- file.mp4 --fps 30` |
| `render.segments` | Renders a video in short segments with several browsers, keeps and reuses them, shares them with other machines, joins them without encoding again | `core/render/segments.ts`, `node/segments.ts` | RENDERING.md, ADR-025 | Validated (test card, sample video; two processes sharing one folder, not yet two machines) | all | Used by `project:render`; `npm run render` still renders in one piece | `npm run project:render -- my-video --share <folder>` |
| (tooling) | Programmatic render + JSON logs + metrics; frame extraction; hashing; benchmark; verification | `core/render/node/*.ts`, `scripts/` | RENDERING.md | Validated | all | — | `npm run render:verify` |
| `style.registry` | Style Pack manifest spec v1, validation, discovery, versions, engine/capability checks, dependency graph | `core/style-registry/` | STYLE_PACK_SPEC.md | Validated (neutral fixtures) | all | — | `StyleRegistry.from(installedStylePacks)` |
| `style.resource-resolution` | Resource lookup through extends/dependencies; token deep-merge | `core/style-registry/registry.ts` | STYLE_PACK_SPEC.md | Validated (neutral fixtures) | all | resource values untyped at registry level | `registry.resolveResource(pack, "lighting", id)` |
| `style.scene-selection` | Project selection with version locking, mixability, scene-level `StyleScope` | `core/style-registry/react.tsx` | STYLE_PACK_SPEC.md | Validated (render demo) | all | — | `<StyleScope styleId="…">` |

### Animation (`core/animation/`, docs: `core/animation/README.md`)

Pure TypeScript functions of frame and seed, no React or Three.js. Evidence: unit tests and
`docs/evidence/animation/`.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `animation.easing` | 31 named easings, cubic Bézier, steps, combinators; `progress`, `tween`, `keyframes`, loops | `easing.ts`, `time.ts` | Validated | — | `progress(frame, 0, 20, { easing: Easing.sine.out })` |
| `animation.spring` | Closed-form damped springs, independent of frame rate | `spring.ts` | Validated | — | `springFromDuration(0.6, 0.2)` |
| `animation.random-noise` | Seeded random, simplex, fBm, ridged, curl and loopable noise | `random.ts`, `noise.ts` | Validated | CPU only; the GLSL noise in `effects.materials` gives other values | `hashRandom("scene-3", i)` |
| `animation.principles` | Anticipation, follow-through, overlap, inertia, drag chains, smooth follow, oscillation | `principles.ts`, `oscillate.ts` | Validated | — | `anticipate`, `dragChain` |
| `animation.timeline` | Timeline with relative placement and markers, list and grid stagger, blending of live animations | `timeline.ts`, `stagger.ts`, `blend.ts` | Validated | Beat times come from `audio.sync` | `staggeredProgress(frame, i, 12, 30, 18, { each: 3 })` |
| `animation.path-morph` | Constant-speed paths, shape morphing, SVG path output, linear-light colour mixing | `path.ts`, `shape.ts`, `color.ts` | Validated | 2D outlines only for morphing | `createMorph`, `createCatmullRomPath` |
| `animation.fields-particles` | Wind field with gusts, closed-form particles, fixed-step simulation with checkpoints | `wind.ts`, `particles.ts`, `simulation.ts` | Validated | No collisions; cloth: `effects.cloth` | `createParticleSystem({ seed: "dust", … })` |

### Camera (`core/camera/`, docs: `core/camera/README.md`)

Evidence: unit tests, 10 demo shots and `docs/evidence/camera/`. The demos were rendered at preview size,
not at 1440×2560.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `camera.moves` | Static, dolly, orbit, crane, fly-through, tracking, reveal, macro, spline, keyframes, dolly zoom | `moves.ts` | Validated | Neutral fixtures, no artistic presets | `orbit({ durationInFrames: 150, center, radius: 8, azimuth: [-60, 60] })` |
| `camera.rig-modifiers` | Physical-style rig, seeded handheld shake, focus follow, speed ramps | `rig.ts`, `modifiers.ts` | Validated | — | `withShake(shot, { seed: 3 })` |
| `camera.sequence` | Shots joined by cuts or live blends; cuts are recorded for QA | `sequence.ts` | Validated | — | `cameraSequence([{ shot }, …])` |
| `camera.lens` | Focal length and FOV, rack focus, depth-of-field maths | `lens.ts` | Technical implementation | Drawn by `LensBlur` (`effects.post`) | `rackFocus`, `fovForFraming` |
| `camera.validation` | Speed, acceleration, jumps, FOV rate, invalid lenses, clearance; path plots | `validation.ts`, `visualize.ts` | Validated | Obstacles are axis-aligned boxes | `validateCameraShot(shot, fps)` |
| `camera.three` | Applies a shot to the Three.js camera inside a Remotion canvas | `adapter.ts`, `react/ShotCamera.tsx` | Validated | — | `<ShotCamera shot={shot} />` |

### Effects (`core/effects/`, docs: `SHADER_RESEARCH.md`)

Neutral building blocks for any style: colours, strengths and sizes are parameters. Evidence: unit tests, one
laboratory composition per technique (`Core-Effects-*`), `docs/evidence/effects/` and measured costs. No video uses them yet.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `effects.post` | Full-screen: film grain by frame number, height fog, outlines, depth of field of the shot's lens, light shafts, volumetric light through the shadow map, ray-marched cloud layer | `post.ts`, `cloud-noise.ts`, `react/post.tsx` | Technical implementation | Depth of field, volumetric light and clouds cost seconds per full-size frame on the CPU | `<EffectComposer><HeightFog density={0.1} />…</EffectComposer>` |
| `effects.materials` | Additions to Three.js materials that keep lights, shadows and fog: wind bend, light through thin material, procedural surface, water; GLSL noise | `materials.ts`, `glsl.ts` | Technical implementation | Translucency for directional lights only | `addTranslucency(material)` |
| `effects.elements` | Grass, open water with floating height, falling water, drifting particles, daylight sky, soft sunlight | `react/scene.tsx` | Technical implementation | Water has no refraction or shore line | `<Grass count={60000} gust={0.8} />` |
| `effects.cloth` | Hanging cloth with wind, pins and balls to fall over; the same at any frame order | `cloth.ts`, `ClothMesh` | Technical implementation | No collision with itself or other shapes; a late frame first simulates everything before it | `<ClothMesh options={BANNER} />` |

### Assets (`core/assets/`, docs: `ASSETS.md`)

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `assets.metadata` | Metadata format 2 for every asset type: scope (shared, style, project), status, source, rights, compatible styles, dependencies, files with levels of detail, preview, review | `metadata.ts` | Validated | One real asset uses it so far | `assetMetadata.parse(json)` |
| `assets.publish` | Copies shared, style and project assets to `public/` before every bundle and removes what no longer exists; Meshopt compression with a material report; address helpers | `node/library.ts`, `urls.ts`, `scripts/assets/manage.ts` | Validated | No texture compression, no automatic levels of detail | `npm run assets:sync` |
| `assets.gltf` | Loads a shared GLB (Meshopt) in React Three Fiber | `SharedModel.tsx` | Technical implementation (one sample) | No rigged characters or animation clips | `<SharedModel id="orbit-study" />` |

### Resource library (`core/library/`, docs: `RESOURCE_LIBRARY.md`)

Evidence: unit tests, `npm run library:check` (also in CI) and the resource plan of `projects/sample-blue-sky/`.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `library.search` | One search over engine capabilities, Style Pack resources, assets and things made in projects, in reuse order, with compatibility and maturity filters | `cards.ts`, `search.ts`, `node/load.ts`, `scripts/library.ts` | Validated | Matches words, not meaning: descriptions are English, so search in English | `npm run library:search -- "wind grass" --style celestial` |
| `library.promotion` | Resource plan of a project (reuse, adapt, create) with evidence for each decision, and a reviewed promotion of new things into the library | `plan.ts`, `check.ts` | Validated | Nothing has been promoted yet; moving the files is done by hand | `projects/<id>/resources.json` |

### Video projects (`core/workflow/`, docs: `PRODUCTION_WORKFLOW.md`)

Evidence: unit tests, `npm run project:check` (also in CI) and the test video `projects/sample-blue-sky/`, which
went through all sixteen steps with the neutral fixture style.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `workflow.project` | Data files of a video project (configuration, brief, script with sources, storyboard, narration, sound, reviews, renders), checked one by one and against each other; template and generator | `schemas.ts`, `check.ts`, `node/create.ts`, `projects/_template/` | Validated | Written by hand or by an agent; no editor | `npm run project:new -- my-video --style <id> --duration 60` |
| `workflow.timeline` | Scene and line timing from the narration: whole frames, transitions, one recording per line or one continuous recording, subtitle cues, intent for QA | `timeline.ts` | Validated | Tested with a synthetic voice, not yet with a natural one | `buildTimeline({ project, script, storyboard })` |
| `workflow.video` | One composition for the video and one per scene, built from the storyboard; hooks for project, scene, line and word timing; plays the sound in the Studio | `define.tsx`, `sound.ts`, `react/` | Validated | CELESTIAL has no sound identity yet, so its videos use the neutral one | `defineVideoProject({ … })` |
| `workflow.status` | The sixteen steps derived from the files: done, open, outdated after a change, or waiting for the owner; approvals tied to what was approved | `steps.ts`, `node/load.ts` | Validated | — | `npm run project:status -- my-video` |
| `workflow.render` | Preview and production render in reusable segments with the mastered sound mix, technical QA, a record (commit, versions, hash) and a QA report beside the project; production is refused while earlier steps are open | `node/render.ts`, `scripts/project.ts` | Validated | One render at a time; a change in shared code renders everything again | `npm run project:render -- my-video --quality production` |

### Typography and subtitles (`core/typography/`, docs: `core/typography/README.md`)

Evidence: unit tests, `npm run typography:verify` (also in CI) and `docs/evidence/typography/`. Neutral styling
only; each Style Pack defines its own look.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `typography.fonts` | Font sets loaded before any text is measured; coverage check on the font files; neutral Vietnamese + Greek + maths set | `font-loading.tsx`, `fonts/neutral.ts`, `node/font-coverage.ts` | Validated | One weight for maths symbols; no font with "‰" | `<FontGate fonts={[neutralFonts]}>` |
| `typography.layout` | Measured wrapping, balanced lines, Vietnamese break rules, shrink-to-fit, overflow errors, safe-area anchoring, presets by canvas size | `layout.ts`, `placement.ts`, `presets.ts`, `components/TextBlock.tsx` | Validated | No dictionary: compound words come from `keepTogether`; HTML text, not WebGL | `<TextBlock text style width height minFontSize />` |
| `typography.formulas` | Chemistry (`\ce{…}`) and maths (`\m{…}`) inline in any text | `markup.ts` | Validated | No fractions or matrices | `\ce{2H2 + O2 ->[t°] 2H2O}` |
| `typography.numbers` | Vietnamese and English number formats, compact and scientific notation, counting numbers | `numbers.ts`, `components/AnimatedNumber.tsx` | Validated | Scientific notation does not animate | `formatNumber(2.5e6, { notation: "compact", decimals: 1 })` |
| `typography.reveal` | Block, line, word and grapheme reveals and exits | `reveal.ts` | Validated | Neutral building blocks, no artistic presets | `reveal={{ unit: "word", start: 0, duration: 14, dy: 0.4 }}` |
| `typography.subtitles` | Word timings to cues, SRT/VTT, reading-speed and timing checks, subtitle track with word highlight | `subtitles/`, `components/SubtitleTrack.tsx` | Validated with estimated and recorded timings | Recorded with a synthetic test voice only | `buildCues(words, SUBTITLE_RULES.vertical)` |

### Audio (`core/audio/`, docs: `core/audio/README.md`)

Evidence: unit tests, `npm run audio:verify` (also in CI) and `docs/evidence/audio/`. Tested with synthetic music
and an eSpeak NG voice; not yet with a natural voice or real music.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `audio.config` | Schemas for narration, tracks, master and the sound identity of a Style Pack; neutral identity | `schema.ts` | Validated | REALISTIC defines one, CELESTIAL does not yet | `AudioMixSchema.parse(json)` |
| `audio.mix` | Levels by measured loudness, ducking from known word times, fades, loops, automation; Studio playback | `plan.ts`, `gain.ts`, `components/AudioMix.tsx` | Validated | Studio playback is coarser than the mixdown | `<AudioMix mix narration resolveUrl />` |
| `audio.mixdown` | One mastered WAV (loudness target, true-peak limiter); sound track on a video without rendering it again | `node/mixdown.ts`, `limiter.ts` | Validated | Mono and stereo; no equalizer, reverb or noise reduction | `npm run audio -- mix audio.json …` |
| `audio.narration-timing` | Word times from TTS characters, Whisper or pauses, matched to the script | `timing.ts`, `scripts/audio/align_whisper.py` | Validated with a test voice | 30 s per file; TTS characters tested on made-up data only | `npm run audio -- align line.mp3 …` |
| `audio.analysis` | Loudness, speech and silence, tempo and beats, band levels | `analysis.ts`, `node/measure.ts` | Validated on synthetic sound | Steady tempo only; above about 160 BPM it may report half | `npm run audio -- analyze music.mp3 --out music.json` |
| `audio.sync` | Beats in video time, beat pulses, snapping cuts to beats, band level at a time | `sync.ts` | Validated | — | `beatPulse(beats, frame / fps)` |

### Technical QA (`core/qa/`, docs: `QA.md`)

Evidence: `npm run qa:selftest` (40 cases, also in CI) and `docs/evidence/qa/`. It never replaces artistic review.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `qa.picture` | Format, missing, black and frozen frames, flicker (whole frame, local, colour), glitches and cuts | `video-detectors.ts` | Validated | Slow pulses and small irregular flicker are not detected | `npm run qa -- out/x.mp4` |
| `qa.audio` | Silence, clipping per channel, loudness and delivery target, stereo that cancels or misses a channel, audio/video duration | `audio-detectors.ts` | Validated on test tones | Mono and stereo only | `--require-audio --lufs=-14` |
| `qa.camera` | Adapter over `camera.validation` with QA severities | `camera-check.ts` | Validated | From Node only, no CLI option | `runQa({ video, camera: samples })` |
| `qa.layout` | Safe areas and text overflow measured in the render browser | `layout-check.ts`, `components/QaLayoutProbe.tsx` | Validated | Text drawn inside WebGL is not measured | `--layout <id> --layout-frames 0,60` |
| `qa.asset-references` | Checks literal `staticFile()` paths | `node/assets.ts` | Validated | Dynamic paths need a render | `--assets core,styles,projects,src` |
| `qa.compare` | PSNR comparison of two renders with a difference image | `node/compare.ts` | Validated | Compares at 360 px width by default | `npm run qa:compare -- a.mp4 b.mp4` |

## Style Packs (Layer B)

| Style | Version | Status | Location | Notes |
|---|---|---|---|---|
| CELESTIAL | 0.2.0 | Registered, all resources `experimental`; Phase 01 approved by the owner | `styles/celestial/` | First official Style Pack; 57 experimental resources |
| REALISTIC | 0.3.0 | Registered, all resources `experimental`; not yet reviewed by the owner | `styles/realistic/` | Blender library (houses, trees, water, skies, fire, smoke, props, ambience; people who act and speak Vietnamese; boats, goods and people of the Cai Rang floating market) rendered to footage; text, sound and QA from `core/` |

## Video projects (Layer C)

| Project | Purpose | Style | Location |
|---|---|---|---|
| `sample-blue-sky` | Test of the production workflow, 23 s, Vietnamese; not artwork | neutral fixture | `projects/sample-blue-sky/` |

## Shared assets

| Asset | What | Location | Status |
|---|---|---|---|
| `orbit-study` | Neutral orbital instrument, sample for the asset pipeline | `assets/shared/orbit-study/` | Technical sample, not final artwork |
