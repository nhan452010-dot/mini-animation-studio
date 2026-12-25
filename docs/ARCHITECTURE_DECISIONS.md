# Architecture decision log

Status values: **Accepted** (in force), **Proposed** (needs coordination or owner input), **Superseded**.
Add new decisions at the end; never rewrite an accepted one, supersede it.

---

### ADR-001 — Three-layer repository layout · Accepted · 2026-12-21

```
src/                 Remotion entry (index.ts) and Root.tsx: registers compositions of all layers
core/                Layer A, style-independent engine (render/, style-registry/, animation/, camera/, …)
styles/<id>/         Layer B, Style Packs (CELESTIAL first); styles/index.ts lists installed packs
projects/<id>/       Layer C, video projects (brief, script, storyboard, scenes, project.json, qa/)
assets/shared/       shared reusable assets with metadata (Workstream D)
scripts/             Node CLIs (render, diagnose, benchmark, probe, styles:check)
docs/                coordination docs, specs, benchmarks, evidence
```

Dependency direction: `core` imports nothing from `styles/` or `projects/`; `styles` may import `core`;
`projects` may import both; only `src/Root.tsx` imports all three. Top-level folders (not `src/core`)
because Style Packs and projects hold docs and data, not only code. The existing scaffold (`src/`,
`styles/celestial/`) fits unchanged.

### ADR-002 — Node-only code lives in `node/` folders · Accepted

Anything using `fs`, `child_process`, `@remotion/renderer` or `@remotion/bundler` sits in a `node/`
sub-folder (`core/render/node/`, `core/style-registry/node/`) or in `scripts/`. Compositions must not
import it; it would break the browser bundle.

### ADR-003 — Style Pack = data manifest + runtime module · Accepted

`style.json` is pure data validated by a strict zod schema (spec v1, `docs/STYLE_PACK_SPEC.md`);
`index.ts` attaches implementations with `defineStylePack()`. Registration never throws: invalid packs
are rejected with issues so one broken pack cannot take down the studio. Runtime registration is an
explicit list (`styles/index.ts`) because the Remotion bundle cannot scan the filesystem; Node tooling
scans the disk and cross-checks the list.

### ADR-004 — Resource resolution precedence · Accepted

Own resources → `extends` chain → declared `dependencies` in order (non-transitive). Tokens deep-merge
along `extends`. Every resolution reports which pack supplied the value.

### ADR-005 — Semantic versioning and version locking · Accepted

Packs and the engine (`core/version.ts`, now 0.5.0) use semver. Packs declare an `engine` range and
required capabilities. Several versions of one pack can be registered. Projects should pin an exact
`styleVersion`; a range resolves to the highest match with a `VERSION_NOT_LOCKED` warning. Manifest
format changes bump `specVersion`.

### ADR-006 — Controlled multi-style composition · Accepted

A video may combine styles only if each pair lists the other (or `"*"`) in `mixableWith`. A scene can
switch style only to the project's primary or a declared secondary style (`StyleScope`).

### ADR-007 — Author at full canvas size; presets scale the output · Accepted

Compositions are authored at their canvas size (default 1440×2560). Presets (`draft`, `preview`,
`standard`, `production`) change Remotion's output `scale` and the encoder, never the layout. Formats
and fps are configurable per job; nothing platform-specific is hardcoded in the engine.

### ADR-008 — WebGL pixel ratio follows the render scale (`StudioCanvas`) · Accepted

R3F's default `dpr=[1,2]` renders previews at full size. `StudioCanvas` sets `dpr` to the render scale.
Measured 1.7× faster previews (7.33 vs 4.29 fps). Style Packs should use it.

### ADR-009 — Default render concurrency 50 % of cores · Accepted, superseded by ADR-025 for video projects

Measured on 4 vCPU / swangle: 2 tabs 10.9 fps, 1 tab 7.3 fps, 4 tabs 9.6 fps. Default `"50%"` in
presets and `remotion.config.ts`. Output is identical across concurrency levels (verified).

### ADR-010 — Capture format and color pipeline · Accepted

`production` captures PNG (avoids double compression of smooth gradients such as skies; ~15 % slower
than JPEG 92); `standard`/`preview` capture JPEG. All presets: H.264, yuv420p, bt709. Verified gray
levels within 1/255 after encoding.

### ADR-011 — Frame code in test compositions · Accepted

Test compositions draw a 16-bit frame code; tools decode it from outputs to prove frame completeness
independent of container timestamps. Production compositions do not draw it.

### ADR-012 — Browser and WebGL backend resolved in one place · Accepted

`core/render/node/environment.ts` resolves `STUDIO_GL` (default `swangle`), `STUDIO_BROWSER_EXECUTABLE`
(default: newest local `chrome-headless-shell`) and FFmpeg/FFprobe. `remotion.config.ts` and the
scripts both use it. Reason: the sandbox cannot reach `remotion.media`, so Remotion's automatic
browser download fails.

### ADR-013 — CELESTIAL becomes the first registered Style Pack without moving files · Accepted

Phase 01 keeps its files in `styles/celestial/`. After Phase 01 approval (or earlier, with every
resource marked `research`/`experimental`), the Phase 01 thread adds `style.json` + `index.ts` and one
line in `styles/index.ts`. Its private helpers (seeded PRNG, noise, frame time) are replaced by
`core/animation` equivalents only after those are validated and only with Phase 01's agreement.
Phase 01's `DESIGN_TOKENS.json` contains `video.safeArea` (platform-oriented insets); proposal: keep it
as CELESTIAL's default composition guide and let projects/delivery profiles override it (ADR-007).

### ADR-014 — Tooling baseline · Accepted

TypeScript strict, ESM, `moduleResolution: "bundler"`, no path aliases (relative imports). Tests: vitest,
`*.test.ts` next to sources. Node scripts run with `tsx`. Validation: zod 4; versions: `semver`.
Dependency changes to root config go through the core thread (owner of `package.json`, `tsconfig.json`,
`remotion.config.ts`, `src/Root.tsx`).

### ADR-015 — Shared assets are published before every bundle · Accepted

Canonical shared models live in `assets/shared/<id>/`; `public/assets/shared/` is generated and
gitignored. `bundleStudio()` and `remotion.config.ts` call `syncAssets()`, so no command depends on a
manual sync. Reason: a fresh clone failed with a 404, and because git replaces files instead of editing
them, an updated model kept rendering from the old hard link. An npm `pre` hook was rejected because
`npx remotion …` and scripts started with `tsx` skip it. See [ASSETS.md](ASSETS.md).

### ADR-016 — CI runs the unit tests and the render self-test · Accepted

`.github/workflows/ci.yml` runs on every PR and on `main`: typecheck, unit tests and Style Pack checks,
plus a render of the asset demo and the full `qa:selftest` on software WebGL. It needs no secrets.

### ADR-017 — The engine lays out text itself · Accepted

`core/typography` measures text on a canvas with the loaded font, chooses the line breaks and positions
every word explicitly; the browser never wraps. Reasons: Vietnamese needs its own break rules (units,
function words, compound words), sub/superscripts and reaction arrows sit inside normal text, animated
units must not shift, and overflow has to be known before a frame is painted. Text that does not fit stops
the render with a message instead of being clipped. Cost: text must be inside `<FontGate>`.

### ADR-018 — The studio mixes its own sound track · Accepted

`core/audio/node/mixdown.ts` renders narration, music and effects to one mastered WAV, and the renderer puts that
file on a muted video. Remotion's mixer is used only for listening in the Studio. Reasons, measured with Remotion
4.0.550: it renders volume curves in steps of 1/97 of full scale held for a whole frame, which is coarse for quiet,
ducked music, and it mixes in 16 bit, so a loud sum clips before it could be limited. Loudness can only be set
once the whole mix exists. It also lets the sound change without rendering the pictures again. Both paths use the same plan
(`planAudio`), and `npm run audio:verify` checks picture and sound sync in both. Ducking follows the known word
times instead of a side-chain compressor, so it is deterministic and music is down before the first word.

### ADR-019 — A project's status is derived from its files · Accepted

`projects/<id>/` holds small JSON files with strict schemas (`core/workflow/schemas.ts`). The state of the
sixteen production steps is computed from them on every call and never stored, so it cannot claim more than
what exists. Renders and approvals carry a fingerprint of what they refer to; a later change makes them
outdated. Rejected: a status field per step, because it goes stale without anyone noticing.

Renders carry a second fingerprint of the engine and Style Pack code the project imports, its shared assets and the
package versions. A change there means a new preview and review, but only a warning on the owner's approval: most
engine changes are not visible, and asking again each time would make approvals meaningless. Delivered videos ignore
it; their records name the commit.

### ADR-020 — Two owner approvals per video · Accepted, the owner may change it

The storyboard (before building) and the preview (before the full-quality render). The production render is
refused until earlier steps are finished; everything else can continue while the owner decides. Projects with
`purpose: "test"` skip both approvals and the minimum score, and never count as artwork.

### ADR-021 — The storyboard and the narration set the timing · Accepted

Scene lengths come from line lengths and pauses, rounded to whole frames from absolute times, so rounding does
not add up. The same function serves the compositions, the subtitles, the sound mix, the checks and technical QA.
Lines that are not recorded yet use estimates, and every render record says which timings were used.

### ADR-022 — The library is an index, not a store · Accepted

`core/library` reads the capability registry document, the Style Pack manifests and the asset metadata, and
gives each entry one address. Nothing is described twice. The cost: `docs/CAPABILITY_REGISTRY.md` is now
parsed, so its table columns and maturity words are checked by tests. Promotion is a reviewed decision
recorded in the project that made the resource; files are moved in a normal pull request.

### ADR-023 — Asset metadata format 2 covers all scopes and types · Accepted

Replaces format 1 (shared models only). Scope and status are separate fields. Shared, style and project assets
use the same schema and are published to `public/` by the same step (extends ADR-015), which now also removes
files of deleted assets. Style and project assets live in the folder of their owner.

### ADR-024 — Photoreal pictures are rendered in Blender and enter the studio as footage · Accepted

The REALISTIC Style Pack keeps its Blender library (`styles/realistic/blender/`, Python and C++) beside a small
Remotion part. Blender writes a silent video; titles, subtitles, sound and technical QA come from `core/`, as for every
other style. Reasons: path tracing does not fit into the browser renderer, both sides can change without the other,
and the text can be corrected without rendering the pictures again. Cost: two steps, and the footage lives outside git
(`public/footage/`, ignored), so its composition shows a notice until the file is there.

The library was copied from the finished dragon film (`blender/dragon-raid`), not shared with it: the film must stay
reproducible as delivered. `style.json` lists each library item, written by `blender/manifest.py`, so
`library:search` finds them. Python code is not run in CI, because one check would need Blender (about 1 GB).

### ADR-025 — Videos are rendered in segments that are kept · Accepted · 2026-12-24

`project:render` renders segments of at most 90 frames in several browsers with one tab each and joins them without
encoding again. Reasons: twice as fast on the CPU render box, a change of sound or of one scene does not render the
rest again, an interrupted render continues, and several machines can share the work through a folder. This replaces the
one-off scripts that split the dragon film. It supersedes ADR-009 for video projects; `npm run render` keeps it.

A segment is reused only when the digest of everything that can change its pictures is the same. The digest follows the
imports of each scene and counts what it cannot assign to a scene as shared, so a mistake costs time, not a wrong
picture. Cost: a key frame at every segment start, about 2.5 GB of memory per browser, and disk space for the segments.

### ADR-026 — The sound identity of a style lives in `style.json` · Accepted · 2026-12-24

It is data that must be checked and inherited like the rest of the manifest, and Node code reads it without loading
React. The whole identity is inherited through `extends`, not field by field, so that a pack's sound stays one decision.
Named cues let a video ask for "the transition sound of this style" and follow when the style changes it.

### ADR-027 — Effects are neutral, deterministic building blocks in `core/effects` · Accepted · 2026-12-24

Techniques that several styles can use have neutral defaults and take every colour, strength and size as a parameter;
the look belongs to the Style Pack. Time is a parameter, sizes are fractions of the picture height, and no effect reads a
clock or keeps a state between frames, because segments are rendered out of order by several browsers (ADR-025).
CELESTIAL keeps its own approved shaders: moving them would change an approved look for no gain.

### ADR-028 — People are assembled from open data and posed as arrays, not with Blender rigs · Accepted · 2026-12-24

A person of the REALISTIC style is a scanned-shape head (ICT-FaceKit, MIT) on a MakeHuman body (CC0), moved by CMU motion
capture (free use) and by our own code: skinning, planted feet, reaching, cloth, hair, lip sync are NumPy and Numba in
`styles/realistic/blender/realkit/people/`, and Blender only receives finished vertices. Reasons: every step is seeded and testable
without a Blender window, a performance is a function of time like everything else in the studio, and MakeHuman's GPL add-on is
not needed, only its CC0 data. Lip sync works from Vietnamese spelling and the word times of `core/audio`, so it needs no
speech model. Cost: no interactive rig to pose by hand, and about 200 MB of data on each machine (downloaded on first use, not stored in git).

### ADR-029 — A real place enters the realistic library as parts plus one ready-made setting · Accepted · 2026-12-24

Cai Rang is `styles/realistic/blender/realkit/delta/`: boats, goods, gear, houses and plants that any scene can place one by one, and
`market.py`, which arranges them into the market. A story then changes the arrangement and not the parts. A boat is a frame of its
own: cargo, sales pole and people are placed on it and ride the waves with it, so nothing needs to be animated twice. Each part is
listed in `style.json`. What was checked against photographs and what is a guess is written in `docs/FLOATING_MARKET.md`; the
photographs themselves are neither stored nor used as textures. The first version of the setting stays outside git as it was shown
to the owner.

### ADR-030 — What worked in a finished clip goes into the library as named, measured pieces · Accepted · 2026-12-25

Each clip was written with its own gestures, framings and tricks, which cost most of the work and hid in the code of that clip. Now
gestures (`realkit/people/moves.py`), moods, framings and camera moves (`realkit/shots.py`) and render presets are part of the realistic
library, taken from the first finished clip and shown on a picture sheet or in the sample scene `sale`. Gestures are placed from the
shoulders and grow with the arms, so they fit tall and short people. Faults that a small draft hides are looked for before the long render:
`check.py` measures what can be measured, `docs/CHECKLIST.md` lists the rest. Finished clips keep their own code and are not changed.
