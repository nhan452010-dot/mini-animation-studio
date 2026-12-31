# AGENTS.md — rules for AI coding agents (Codex, Claude, others)

Read this file first, then **`docs/PROJECT_STATUS.md`**. `docs/HANDOFF.md` is historical.
The project owner is **Kazan** (GitHub `nhan452010-dot`). The owner writes in Vietnamese; write code,
code comments and docs in English, and reply to the owner in Vietnamese.

## Mission

Build a reusable, professional **multi-style motion graphics studio** on Remotion + Three.js (React Three
Fiber). The studio accumulates engine capabilities, Style Packs and assets so each new video reuses what
exists. **CELESTIAL** is the first Style Pack: an *original* celestial-fantasy identity inspired by the
mood of *Sky: Children of the Light* (luminous skies, soft stylized geometry, large scale, small explorer),
never a copy of it.

Architecture (ADR-001): `core/` = Layer A style-independent engine · `styles/<id>/` = Layer B Style Packs ·
`projects/<id>/` = Layer C video projects. `core/` never imports from `styles/` or `projects/`.

## Default video specification

| Setting | Value |
|---|---|
| Aspect ratio | 9:16 |
| Resolution | 1440 × 2560 (preview renders may be smaller) |
| Frame rate | 30 fps |
| Primary language | Vietnamese (full diacritics must render correctly) |
| Stack | Remotion 4.0.550 + Three.js 0.187 + React Three Fiber 9 |

The engine keeps formats configurable; do not hardcode platform (TikTok etc.) rules into `core/`.

## Non-negotiable rules

1. **Never fabricate** renders, generated assets, test results, benchmarks, external-tool usage or QA
   scores. Every claim needs evidence you produced (command output, a rendered file you inspected).
2. **Inspect real rendered output.** Code that compiles is not visual quality. Render stills and motion
   previews and look at them before claiming a visual result.
3. **Deterministic, frame-based animation only**: everything derives from `useCurrentFrame()`/fps and
   explicit seeds. No `Math.random()`, `Date.now()`, `performance.now()`, R3F `useFrame` clocks or
   `requestAnimationFrame` timing.
4. Do not copy existing game assets, characters, costumes, symbols or architecture. Do not use emoji as
   visual assets. Placeholder geometry is never final artwork. No generic slideshow animations.
5. Preserve Vietnamese typography support and scientific accuracy.
6. Report technical limitations honestly. Mark anything you did not verify as unverified.
7. Use external generation tools (image, 3D, audio, TTS) only when access exists and the owner authorized
   it. None is available today. Document the source and usage rights of every asset.
8. Prefer reusable components; run `npm run library:search -- "<words>" --style <id>` before writing something
   new, and record the decision in the project's `resources.json` (`docs/RESOURCE_LIBRARY.md`). Reuse must not
   make a scene weaker. No large refactors without a reason.
9. No destructive git operations (force-push to shared branches, history rewrites, branch deletion) without
   the owner's approval.

## Phase control (strict)

- Only the currently authorized phase may be worked on. **Phase 01 — CELESTIAL Art Direction & Visual
  Development** is **finished and approved by the owner (2026-12-22)**.
- The owner approved the **Phase 02 plan for photosynthesis** and authorized **Stage 1 only**.
  Scope: fact-checked script, storyboard, rough frames, grass profiling and optimization, a camera
  study and sound proposals. Use estimated timings. No generated voice, paid services or rented GPU.
- Stop for explicit owner review after each stage. A merge does not approve the storyboard or the next
  stage. Do not build production LUMI or science scenes, assemble a video preview, finalize sound,
  render the full film, build other worlds or promote resources during Stage 1.
- **REALISTIC** (`styles/realistic/`, Blender) is the second Style Pack, agreed with the owner on 2026-12-22 for
  entertainment clips. People with faces and
  lip sync were agreed on 2026-12-24, with faces like real people (`styles/realistic/docs/PEOPLE.md`); dress them always. Renders never go into this
  public repository, and `blender/dragon-raid` is a finished film: do not change it.
- **Fireworks film** (`blender/tia-lua-1200-nam/`, REALISTIC): asked for by the owner on 2026-12-30, to be built on this
  repository by several Codex accounts at the same time ("mình sẽ cho làm trên repo studio này"). The work is cut into
  cards. A prompt of the owner that names a card authorizes exactly that card, with its branch and its pull request:
  `blender/tia-lua-1200-nam/tasks/<CARD>.md`. Where the rules of that folder differ from this file (picture size
  1920 × 1080, wide, for example), they come first. Script and pictures are not approved yet, and merging does not approve them.
- Do not start other official Style Packs (FLOW, MICROCOSM, …) yet.

## Visual QA (Phase 01 acceptance)

Score real renders with this rubric and report the evidence for each line:

| Category | Max |
|---|---:|
| Art Direction Consistency | 15 |
| Original Visual Identity | 10 |
| Cinematic Composition | 15 |
| Lighting and Color | 15 |
| Environmental Depth | 10 |
| Geometry and Materials | 10 |
| Character Consistency | 5 |
| Motion Quality | 10 |
| Mobile Readability | 5 |
| Technical Feasibility | 5 |
| **Total** | **100** |

Thresholds: 90–100 excellent · **85–89 approved with minor improvements** · 75–84 revision required ·
below 75 rejected. **Minimum 85 for Phase 01 approval**; the owner has final authority.

Reject regardless of score if: art direction is inconsistent; copyrighted assets are reproduced; materials
look plastic; environments lack intentional composition; character proportions are inconsistent;
typography is unreadable; significant rendering artifacts; severe flicker or discontinuities in motion
tests; misleading scientific content; or quality claims are not backed by actual renders. If the 3D
prototypes look like a sparse low-poly game, Phase 01 is not acceptable.

Automated technical QA (`core/qa`, `docs/QA.md`) checks defects; it never replaces this artistic review.

## Video projects

- Follow `docs/PRODUCTION_WORKFLOW.md`. Start with `npm run project:new`, then do what
  `npm run project:status -- <id>` says.
- The owner approves the storyboard and the preview. Record an approval only with the owner's own words; never
  write one yourself. Artistic reviews are written after watching the render, with evidence.
- `purpose: "test"` is only for technical samples, never to get around an approval.

## Working conventions

- TypeScript strict, ESM, `moduleResolution: "bundler"`, relative extensionless imports, no path aliases.
- Tests: vitest, `*.test.ts` next to the source. Node-only code (`fs`, `child_process`,
  `@remotion/renderer`, `@remotion/bundler`) lives in `node/` folders or `scripts/`, never imported by a
  composition.
- Each module exports `compositions: CompositionDef[]` (`core/render/compositions.ts`); `src/Root.tsx`
  registers them. IDs: `Core-*`, `Style-<Id>-*`, `Project-<id>-*`.
- Three.js scenes use `StudioCanvas` (`core/render/components/StudioCanvas.tsx`).
- Large outputs go to `out/` (gitignored). Small curated evidence goes to `docs/evidence/<area>/`.
- Do not bump `three` past 0.187.x while `postprocessing` 6.x is used (it requires three < 0.188).
- Work on a feature branch, open a PR to `main`, and describe what you verified and how. CI must pass
  before merging.
- A new engine capability needs its id in `core/capabilities.ts`, a row in `docs/CAPABILITY_REGISTRY.md`
  and a minor bump of `core/version.ts`.

## Commands

```sh
npm ci
npm run typecheck        # tsc --noEmit
npm test                 # vitest run
npm run diagnose         # browser / WebGL / FFmpeg check
npm run render -- Core-Render-TestCard --quality preview
npm run effects:benchmark -- --only Water   # cost of an effect; docs/SHADER_RESEARCH.md has the results
npm run typography:verify  # text measurement, overflow and safe areas in the render browser
npm run audio -- mix audio.json --narration narration.json --root assets --seconds 30 --out out/mix.wav
npm run audio:verify     # word timings, beats, loudness, ducking, picture/sound sync
npm run styles:check
npm run library:check      # assets; library:search and library:candidates to look things up
npm run project:check      # video projects; project:new, project:status and project:render to work on one
npm run qa -- out/x.mp4 --expect 720x1280@30 --frames 120   # technical QA of a render
npm run qa:selftest      # ~2 min; also runs in CI
```

On a machine without a GPU, WebGL renders through ANGLE + SwiftShader (`STUDIO_GL=swangle`, default).
Details and gotchas: `docs/HANDOFF.md` §8 and `docs/RENDERING.md`.
