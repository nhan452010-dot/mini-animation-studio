# Style Pack specification v1 and Style Registry (Workstream I)

A **Style Pack** (Layer B) owns every artistic decision of one visual style: art direction, tokens,
materials, shaders, characters, environments, presets, typography, sound identity, QA criteria and
demos. The Core Engine (Layer A) never hardcodes any of it. Video projects (Layer C) select a pack.

Code: `core/style-registry/`. Schema: `manifest-schema.ts` (zod) and the generated JSON Schema
`core/style-registry/style-pack.schema.json` (`npm run styles:schema`). Template: `styles/_template/`.

Status: **validated component** (unit tests, on-disk discovery tests, render demo
`Core-StyleRegistry-Demo`) using neutral fixtures only. CELESTIAL is the first real pack; it is not
registered yet (see "CELESTIAL migration").

## Directory layout of a pack

```
styles/<style-id>/
  style.json            manifest (this spec)
  index.ts              runtime module: defineStylePack({ manifest, tokens, resources })
  tokens/               design tokens (JSON)
  docs/                 ART_BIBLE, CHARACTER_BIBLE, VISUAL_QA, references, reports
  src/                  components, materials, shaders, presets
  compositions/         demonstration compositions (ids "Style-<Name>-...")
  assets/               style-specific assets, each with provenance metadata
  CHANGELOG.md
```

The directory name must equal the style id. Folders starting with `_` are ignored by discovery.

## Manifest (`style.json`)

| Field | Required | Meaning |
|---|---|---|
| `specVersion` | yes | Manifest format version. Must be `1`. A higher value is rejected with `SPEC_UNSUPPORTED`. |
| `id` | yes | kebab-case, 2–40 chars, starts with a letter. Unique across the studio. |
| `displayName`, `description` | yes | Human-readable name and one-line purpose. |
| `version` | yes | Pack version, full semver (`1.2.0`). |
| `status` | yes | `draft`, `experimental`, `approved` (owner-approved), `deprecated`. |
| `engine` | yes | Semver range of Core Engine versions supported (`core/version.ts`), e.g. `>=0.1.0 <1.0.0`. |
| `requires.capabilities` | no | Core capability ids the pack needs (`core/capabilities.ts`), e.g. `render.three`. |
| `extends` | no | `{ id, version }`: inherit all resources and tokens of another pack; own entries override by id. |
| `dependencies` | no | `{ "<id>": "<range>" }`: packs (normally shared libraries) to fall back to for resources. |
| `mixableWith` | no | Style ids (or `"*"`) this pack may share a video with. Both packs must allow it. |
| `tokens` | no | Path to the design-tokens JSON. |
| `sound` | no | Sound identity: levels, ducking, loudness, named cues (below). |
| `docs` | no | Free map of artistic documents, e.g. `{ "artBible": "docs/ART_BIBLE.md" }`. |
| `provides.<category>` | no | Resource entries per category (below). |
| `qa.visualQa`, `qa.minimumScore`, `qa.thresholds` | no | Artistic QA rubric, approval score (0–100), and technical QA thresholds keyed by check id, overriding core defaults. |
| `demos` | no | `[{ compositionId, description }]` demonstration compositions. |
| `provenance` | no | `{ origin, license, notes }` for the pack as a whole. |
| `changelog` | no | Path to the changelog. |

Unknown keys are rejected (strict schema). All paths are relative to the pack and may not contain `..`.

### Resource categories and entries

Categories: `assets`, `components`, `shaders`, `materials`, `environments`, `characters`, `lighting`,
`camera`, `motion`, `transitions`, `typography`, `audio`, `scenes`.

```json
{ "id": "sky-dome", "status": "experimental", "description": "Gradient sky", "file": "src/env/SkyDome.tsx",
  "since": "0.1.0", "replacedBy": "sky-dome-v2", "tags": ["sky"] }
```

`status` follows the studio maturity ladder: `research` → `experimental` → `implemented` → `validated`
→ `production` → `approved` (artistically approved by the owner), or `deprecated`.

Declared vs implemented (checked at registration):
- `implemented` and above with neither a runtime implementation nor a `file` → **error**.
- `experimental` without either → warning. `research` and `deprecated` → no check.
- Implemented in `index.ts` but not declared → warning (`RESOURCE_UNDECLARED`).
- `npm run styles:check` additionally verifies that every referenced file exists.

### Sound identity

The optional field `sound` follows `SoundIdentitySchema` (`core/audio/schema.ts`): loudness per kind of track, what
ducks under the voice and how, delivery loudness, and `cues`, which give the style's own sounds a name:

```json
"sound": { "id": "my-style", "cues": { "transition": "sfx/whoosh.wav" } }
```

- A cue is a file under the pack's `assets/`; `npm run styles:check` reports a missing one. A video plays it as
  `"file": "@cue/transition"`.
- A pack that `extends` another inherits its sound identity until it declares its own (as a whole, not field by field).
- Without one, videos use the neutral identity, and `project:check` warns when a production video with sound does so.
- `StyleRegistry.resolveSound(pack)` returns the identity and the pack it came from.

## Runtime module

```ts
// styles/<id>/index.ts
import { defineStylePack } from "../../core/style-registry";
import manifest from "./style.json";
import tokens from "./tokens/design-tokens.json";
import { SkyDome } from "./src/env/SkyDome";

export default defineStylePack({
  manifest, tokens, root: "styles/<id>",
  resources: { components: { "sky-dome": SkyDome } },
});
```

Register it with one line in `styles/index.ts` (`installedStylePacks`). A broken manifest does not
crash the studio: the registry rejects that pack and reports why.

## Registry behaviour

`StyleRegistry` (`registry.ts`):

- **Discovery**: `discoverStylePacks(dir)` / `registryFromDisk(dir)` (Node only) scan `styles/*/style.json`.
  Runtime registration is explicit (`styles/index.ts`) because the Remotion bundle cannot scan the disk.
- **Validation**: zod schema, duplicate `id@version`, declared-vs-implemented resources, referenced files.
- **Versions**: several versions of one id can be installed; `resolve(id, range)` picks the highest
  matching version (prereleases included).
- **Compatibility**: `check(id, range)` reports `ENGINE_INCOMPATIBLE`, `CAPABILITY_MISSING`,
  `EXTENDS_MISSING`, `DEPENDENCY_MISSING`, `DEPENDENCY_CYCLE`, and returns a dependency-first load order.
- **Resource resolution** (`resolveResource(pack, category, id)`), first match wins:
  1. the pack itself, 2. its `extends` chain (parent, grandparent…), 3. its declared `dependencies` in
  order (each with its own `extends` chain). Dependencies are **not transitive**. The result names the
  pack that supplied the value and the search path; deprecated resources return a warning.
- **Tokens**: `resolveTokens(pack)` deep-merges tokens along the `extends` chain (child wins; arrays replace).
- **Missing capabilities**: errors and warnings are `StyleIssue { level, code, message, pack, path }`.

## Project and scene selection

A project (Layer C) selects styles like this:

```json
{ "primaryStyle": "celestial", "styleVersion": "1.0.0", "secondaryStyles": [] }
```

- `resolveSelection()` resolves the primary and secondary styles. An exact `styleVersion` **locks** the
  project; a range is accepted with `VERSION_NOT_LOCKED`. Secondary styles are `"id@range"` or `{ id, version }`.
- Multi-style videos are allowed only when every pair of selected packs allows each other in `mixableWith`.
- Scene-level selection: `resolveSceneStyle(selection, sceneStyleId)` returns the primary style or one of
  the declared secondary styles, never an undeclared one. In React: `<StyleProvider>` + `<StyleScope styleId>`
  + `useStyle()` (`react.tsx`), demonstrated by `Core-StyleRegistry-Demo`.

## Compatibility and evolution rules

- Pack versions follow semver: breaking a resource id or a token path that projects use is a major bump.
- The engine follows semver too (`core/version.ts`); a pack states the range it was tested with.
- Manifest format changes bump `specVersion`; the registry will migrate or reject older formats explicitly.
- Deprecate before removing: mark the entry `deprecated` with `replacedBy` for at least one minor version.
- Shared resources belong in a shared library pack (a pack other packs list in `dependencies`) only after review
  (Workstream K); never import another style's files directly.

## CELESTIAL migration (done)

CELESTIAL is registered (`styles/celestial/style.json`, `index.ts`) with every resource `experimental`; no file was moved.
Its private helpers (`src/lib/rng.ts`, `noise.ts`, `time.ts`) can later be swapped for `core/animation`. See ADR-013.
It has no sound identity yet: the owner decides that.
