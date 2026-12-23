import { StyleRegistry, type StylePackDefinition } from "../core/style-registry";
import celestial from "./celestial";
import realistic from "./realistic";

/**
 * Installed Style Packs (Layer B). Register a pack with one import and one array entry:
 *
 *   import celestial from "./celestial";
 *   export const installedStylePacks: StylePackDefinition[] = [celestial];
 *
 * `npm run styles:check` verifies that every pack directory under styles/ is listed here and
 * that every listed pack is valid.
 */
export const installedStylePacks: StylePackDefinition[] = [celestial, realistic];

/** Registry of the installed packs, checked against this engine's version and capabilities. */
export const createStudioRegistry = (): StyleRegistry => StyleRegistry.from(installedStylePacks);
