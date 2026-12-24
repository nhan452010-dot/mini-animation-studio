/**
 * Capability identifiers that the Core Engine provides.
 *
 * Style Packs list the capabilities they need in `style.json` (`requires.capabilities`), and the
 * Style Registry reports any that are missing. Add an id here in the same change that ships the
 * capability, and document it in docs/CAPABILITY_REGISTRY.md (core/capabilities.test.ts compares the
 * two). Ids are dotted, lower-case.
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
  "render.segments",
  // Style system (core/style-registry)
  "style.registry",
  "style.resource-resolution",
  "style.scene-selection",
  // Animation library (core/animation)
  "animation.easing",
  "animation.spring",
  "animation.random-noise",
  "animation.principles",
  "animation.timeline",
  "animation.path-morph",
  "animation.fields-particles",
  // Camera system (core/camera)
  "camera.moves",
  "camera.rig-modifiers",
  "camera.sequence",
  "camera.lens",
  "camera.validation",
  "camera.three",
  // Effects (core/effects)
  "effects.post",
  "effects.materials",
  "effects.elements",
  "effects.cloth",
  // Shared assets (core/assets)
  "assets.metadata",
  "assets.publish",
  "assets.gltf",
  // Resource library (core/library)
  "library.search",
  "library.promotion",
  // Video projects (core/workflow)
  "workflow.project",
  "workflow.timeline",
  "workflow.video",
  "workflow.status",
  "workflow.render",
  // Typography and subtitles (core/typography)
  "typography.fonts",
  "typography.layout",
  "typography.formulas",
  "typography.numbers",
  "typography.reveal",
  "typography.subtitles",
  // Audio (core/audio)
  "audio.config",
  "audio.mix",
  "audio.mixdown",
  "audio.narration-timing",
  "audio.analysis",
  "audio.sync",
  // Technical QA (core/qa)
  "qa.picture",
  "qa.audio",
  "qa.camera",
  "qa.layout",
  "qa.asset-references",
  "qa.compare",
] as const;

export type CoreCapability = (typeof CORE_CAPABILITIES)[number];

/** Returns true when `id` is a capability the Core Engine currently provides. */
export const hasCoreCapability = (id: string): boolean =>
  (CORE_CAPABILITIES as readonly string[]).includes(id);
