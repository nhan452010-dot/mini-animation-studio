import { StyleRegistry, type StylePackDefinition } from "../core/style-registry";

/**
 * Installed Style Packs (Layer B). Register a pack with one import and one array entry:
 *
 *   import celestial from "./celestial";
 *   export const installedStylePacks: StylePackDefinition[] = [celestial];
 *
 * `npm run styles:check` verifies that every pack directory under styles/ is listed here and
 * that every listed pack is valid. CELESTIAL is added by the Phase 01 thread once its manifest exists.
 */
export const installedStylePacks: StylePackDefinition[] = [];

/** Registry of the installed packs, checked against this engine's version and capabilities. */
export const createStudioRegistry = (): StyleRegistry => StyleRegistry.from(installedStylePacks);
