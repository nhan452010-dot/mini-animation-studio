// REALISTIC Style Pack module (Layer B). Registered in styles/index.ts.
// Most of the pack is the Blender library in blender/, which runs outside Remotion; style.json lists it with its files
// (written by blender/manifest.py). The text components import .woff2 files, which only the Remotion bundle can load, so
// compositions import them directly.
import { defineStylePack } from "../../core/style-registry";
import manifest from "./style.json";
import tokens from "./tokens/DESIGN_TOKENS.json";
import { Footage } from "./src/Footage";
import { REALISTIC_SOUND } from "./src/sound";

export default defineStylePack({
  manifest,
  tokens,
  root: "styles/realistic",
  resources: { components: { footage: Footage }, audio: { "realistic-sound": REALISTIC_SOUND } },
});
