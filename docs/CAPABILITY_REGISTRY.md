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
| `render.presets` | Quality presets, render job schema, settings resolution with overrides | `core/render/presets.ts` | RENDERING.md | Validated | all | H.264 only; no audio settings yet | `resolveRenderSettings("preview", comp)` |
| `render.three` | `StudioCanvas`: ThreeCanvas sized to the composition, dpr = render scale | `core/render/components/StudioCanvas.tsx` | RENDERING.md, ADR-008 | Validated | all | CPU WebGL (SwiftShader) on the render box | `<StudioCanvas camera={…}>…</StudioCanvas>` |
| `render.postprocessing` | `@react-three/postprocessing` 3 / `postprocessing` 6.39 (bloom, tone mapping) | dependency; `src/diagnostics/WebGLSmokeTest.tsx` | RENDERING.md | Technical implementation (smoke render only) | all | pins three to 0.187 (postprocessing needs < 0.188) | `<EffectComposer><Bloom/></EffectComposer>` |
| `render.test-card` | Neutral test compositions: bars, gray steps, ramp, Vietnamese glyphs, 3D load, motion, safe areas | `core/render/components/TestCard.tsx` | RENDERING.md | Validated | none (technical) | system fonts (DejaVu) | `npm run render -- Core-Render-TestCard` |
| `render.frame-code` | Frame number encoded in the picture + decoder + sequence check | `core/render/frame-code.ts`, `FrameCodeStrip.tsx`, `node/frames.ts` | RENDERING.md, ADR-011 | Validated | none (technical) | test compositions only | `verifyFrameCodes(mp4, frames)` |
| `render.diagnostics` | Environment diagnostics incl. WebGL probe inside the render browser | `core/render/node/diagnostics.ts` | RENDERING.md | Validated | all | memory sampler Linux-only | `npm run diagnose` |
| `render.ffprobe` | FFprobe wrapper and output validation (size, fps, frames, duration, codec, pix_fmt, color, audio drift) | `core/render/node/ffprobe.ts` | RENDERING.md | Validated | all | audio checks untested with real audio | `npm run probe -- file.mp4 --fps 30` |
| (tooling) | Programmatic render + JSON logs + metrics; frame extraction; hashing; benchmark; verification | `core/render/node/*.ts`, `scripts/` | RENDERING.md | Validated | all | — | `npm run render:verify` |
| `style.registry` | Style Pack manifest spec v1, validation, discovery, versions, engine/capability checks, dependency graph | `core/style-registry/` | STYLE_PACK_SPEC.md | Validated (neutral fixtures) | all | no real pack registered yet | `StyleRegistry.from(installedStylePacks)` |
| `style.resource-resolution` | Resource lookup through extends/dependencies; token deep-merge | `core/style-registry/registry.ts` | STYLE_PACK_SPEC.md | Validated (neutral fixtures) | all | resource values untyped at registry level | `registry.resolveResource(pack, "lighting", id)` |
| `style.scene-selection` | Project selection with version locking, mixability, scene-level `StyleScope` | `core/style-registry/react.tsx` | STYLE_PACK_SPEC.md | Validated (render demo) | all | — | `<StyleScope styleId="…">` |

Reserved for the animation/camera thread (Workstreams B, C): `core/animation/`, `core/camera/`. That
thread adds its rows and capability ids when its modules land.

## Style Packs (Layer B)

| Style | Version | Status | Location | Notes |
|---|---|---|---|---|
| CELESTIAL | — | Phase 01 in progress (not registered yet) | `styles/celestial/` | First official Style Pack; artistic decisions pending owner approval |

## Shared assets

None yet (Workstream D defines the asset metadata schema).
