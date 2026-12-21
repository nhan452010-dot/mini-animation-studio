// Template for a Style Pack module. Copy the folder to styles/<id>/, rename, then register the
// default export in styles/index.ts. The registry validates style.json when the pack is registered.
import { defineStylePack } from "../../core/style-registry";
import manifest from "./style.json";

export default defineStylePack({
  manifest,
  root: "styles/my-style",
  // tokens: tokensJson,
  resources: {
    // components: { "sky-dome": SkyDome },
    // lighting: { "golden-hour": goldenHourPreset },
  },
});
