# Style Pack template

Copy this folder to `styles/<style-id>/` (kebab-case id, same as `id` in `style.json`), then:

1. Fill in `style.json` (spec: `docs/STYLE_PACK_SPEC.md`; editors validate it through `$schema`).
2. Put art direction in `docs/`, design tokens in `tokens/`, code in `src/`, demos in `compositions/`.
3. Export the pack from `index.ts` with `defineStylePack()` and add it to `styles/index.ts`.
4. Run `npm run styles:check` and `npm test`.

Folders starting with `_` are ignored by Style Pack discovery.
