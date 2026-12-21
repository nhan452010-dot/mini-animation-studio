import type { CompositionDef } from "../render/compositions";
import { AssetDemo } from "./AssetDemo";

/** Technical demo of the shared model loader. Neutral by design; no Style Pack involved. */
export const assetCompositions: CompositionDef[] = [
  { id: "Core-Asset-Demo", component: AssetDemo, durationInFrames: 120, fps: 30, width: 720, height: 720 },
];
