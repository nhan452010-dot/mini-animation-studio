/**
 * Capability identifiers that the Core Engine provides.
 *
 * Style Packs list the capabilities they need in `style.json` (`requires.capabilities`), and the
 * Style Registry reports any that are missing. Add an id here in the same change that ships the
 * capability, and document it in docs/CAPABILITY_REGISTRY.md. Ids are dotted, lower-case.
 */
export const CORE_CAPABILITIES = [
  // Rendering infrastructure (core/render)
  "render.presets",
  "render.formats",
  "render.three",
  "render.postprocessing",
  "render.test-card",
  "render.frame-code",
  "render.diagnostics",
  "render.ffprobe",
  // Style system (core/style-registry)
  "style.registry",
  "style.resource-resolution",
  "style.scene-selection",
] as const;

export type CoreCapability = (typeof CORE_CAPABILITIES)[number];

/** Returns true when `id` is a capability the Core Engine currently provides. */
export const hasCoreCapability = (id: string): boolean =>
  (CORE_CAPABILITIES as readonly string[]).includes(id);
