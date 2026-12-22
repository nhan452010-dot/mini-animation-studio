# Capability registry

What the studio can already do, where it lives, and how far it is validated. Search here (and in the
selected Style Pack) before building anything new. Capability ids match `core/capabilities.ts`, which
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
| (tooling) | Programmatic render + JSON logs + metrics; frame extraction; hashing; benchmark; verification | `core/render/node/*.ts`, `scripts/` | RENDERING.md | Validated | all | — | `npm run render:verify` |
| `style.registry` | Style Pack manifest spec v1, validation, discovery, versions, engine/capability checks, dependency graph | `core/style-registry/` | STYLE_PACK_SPEC.md | Validated (neutral fixtures) | all | no real pack registered yet | `StyleRegistry.from(installedStylePacks)` |
| `style.resource-resolution` | Resource lookup through extends/dependencies; token deep-merge | `core/style-registry/registry.ts` | STYLE_PACK_SPEC.md | Validated (neutral fixtures) | all | resource values untyped at registry level | `registry.resolveResource(pack, "lighting", id)` |
| `style.scene-selection` | Project selection with version locking, mixability, scene-level `StyleScope` | `core/style-registry/react.tsx` | STYLE_PACK_SPEC.md | Validated (render demo) | all | — | `<StyleScope styleId="…">` |

### Animation (`core/animation/`, docs: `core/animation/README.md`)

Pure TypeScript functions of frame and seed, no React or Three.js. Evidence: unit tests and
`docs/evidence/animation/`.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `animation.easing` | 31 named easings, cubic Bézier, steps, combinators; `progress`, `tween`, `keyframes`, loops | `easing.ts`, `time.ts` | Validated | — | `progress(frame, 0, 20, { easing: Easing.sine.out })` |
| `animation.spring` | Closed-form damped springs, independent of frame rate | `spring.ts` | Validated | — | `springFromDuration(0.6, 0.2)` |
| `animation.random-noise` | Seeded random, simplex, fBm, ridged, curl and loopable noise | `random.ts`, `noise.ts` | Validated | CPU only; no GLSL version in core | `hashRandom("scene-3", i)` |
| `animation.principles` | Anticipation, follow-through, overlap, inertia, drag chains, smooth follow, oscillation | `principles.ts`, `oscillate.ts` | Validated | — | `anticipate`, `dragChain` |
| `animation.timeline` | Timeline with relative placement and markers, list and grid stagger, blending of live animations | `timeline.ts`, `stagger.ts`, `blend.ts` | Validated | Beat times come from `audio.sync` | `staggeredProgress(frame, i, 12, 30, 18, { each: 3 })` |
| `animation.path-morph` | Constant-speed paths, shape morphing, SVG path output, linear-light colour mixing | `path.ts`, `shape.ts`, `color.ts` | Validated | 2D outlines only for morphing | `createMorph`, `createCatmullRomPath` |
| `animation.fields-particles` | Wind field with gusts, closed-form particles, fixed-step simulation with checkpoints | `wind.ts`, `particles.ts`, `simulation.ts` | Validated | No collisions or cloth | `createParticleSystem({ seed: "dust", … })` |

### Camera (`core/camera/`, docs: `core/camera/README.md`)

Evidence: unit tests, 10 demo shots and `docs/evidence/camera/`. The demos were rendered at preview size,
not at 1440×2560.

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `camera.moves` | Static, dolly, orbit, crane, fly-through, tracking, reveal, macro, spline, keyframes, dolly zoom | `moves.ts` | Validated | Neutral fixtures, no artistic presets | `orbit({ durationInFrames: 150, center, radius: 8, azimuth: [-60, 60] })` |
| `camera.rig-modifiers` | Physical-style rig, seeded handheld shake, focus follow, speed ramps | `rig.ts`, `modifiers.ts` | Validated | — | `withShake(shot, { seed: 3 })` |
| `camera.sequence` | Shots joined by cuts or live blends; cuts are recorded for QA | `sequence.ts` | Validated | — | `cameraSequence([{ shot }, …])` |
| `camera.lens` | Focal length and FOV, rack focus, depth-of-field maths | `lens.ts` | Technical implementation | Depth of field is computed but not drawn | `rackFocus`, `fovForFraming` |
| `camera.validation` | Speed, acceleration, jumps, FOV rate, invalid lenses, clearance; path plots | `validation.ts`, `visualize.ts` | Validated | Obstacles are axis-aligned boxes | `validateCameraShot(shot, fps)` |
| `camera.three` | Applies a shot to the Three.js camera inside a Remotion canvas | `adapter.ts`, `react/ShotCamera.tsx` | Validated | — | `<ShotCamera shot={shot} />` |

### Shared assets (`core/assets/`, docs: `ASSETS.md`)

| Capability id | What | Location | Maturity | Known limitations | Example |
|---|---|---|---|---|---|
| `assets.metadata` | Metadata schema v1: id, creator, license, source, units | `metadata.ts` | Technical implementation | No type, scope, status, compatible styles, dependencies or preview | `assetMetadata.parse(json)` |
| `assets.publish` | Publishes models to `public/` before every bundle; Meshopt compression with a material report | `node/library.ts`, `scripts/assets/manage.ts` | Validated | Shared scope only; deleted assets are not pruned; no texture compression or LOD | `npm run assets:compress -- <id>` |
| `assets.gltf` | Loads a shared GLB (Meshopt) in React Three Fiber | `SharedModel.tsx` | Technical implementation (one sample) | No rigged characters or animation clips | `<SharedModel id="orbit-study" />` |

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
| `audio.config` | Schemas for narration, tracks, master and the sound identity of a Style Pack; neutral identity | `schema.ts` | Validated | No Style Pack defines an identity yet | `AudioMixSchema.parse(json)` |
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
| CELESTIAL | — | Phase 01 in progress (not registered yet) | `styles/celestial/` | First official Style Pack; artistic decisions pending owner approval |

## Shared assets

| Asset | What | Location | Status |
|---|---|---|---|
| `orbit-study` | Neutral orbital instrument, sample for the asset pipeline | `assets/shared/orbit-study/` | Technical sample, not final artwork |
