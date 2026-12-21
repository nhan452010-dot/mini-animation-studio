import type { CompositionDef } from "../render/compositions";
import { FORMATS } from "../render/formats";
import { QaTestPattern, type QaTestPatternProps } from "./components/QaTestPattern";

const canvas = FORMATS["vertical-9x16"];

/** QA self-test composition. Defects are switched on through input props (see QaTestPatternProps). */
export const qaCompositions: CompositionDef[] = [
  {
    id: "Core-QA-TestPattern",
    component: QaTestPattern,
    durationInFrames: 120,
    fps: canvas.fps,
    width: canvas.width,
    height: canvas.height,
    defaultProps: {} satisfies QaTestPatternProps,
  },
];
