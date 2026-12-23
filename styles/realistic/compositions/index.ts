import type { CompositionDef } from "../../../core/render/compositions";
import { FORMATS } from "../../../core/render/formats";
import { Lakeside } from "./Lakeside";

const { fps, width, height } = FORMATS["vertical-9x16"];

/** Compositions of the REALISTIC Style Pack. Footage comes from Blender, so the default shows a notice instead. */
export const compositions: CompositionDef[] = [
  { id: "Style-Realistic-Lakeside", component: Lakeside, durationInFrames: 150, fps, width, height, defaultProps: { footage: null } },
];
