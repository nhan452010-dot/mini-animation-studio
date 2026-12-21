import type { CompositionDef } from "../../../core/render/compositions";
import { FORMATS } from "../../../core/render/formats";
import { ProtoGoldenMeadow } from "./prototypes/ProtoGoldenMeadow";
import { ProtoCloudKingdom } from "./prototypes/ProtoCloudKingdom";
import { ProtoCelestialScience } from "./prototypes/ProtoCelestialScience";
import { LumiTurnaround } from "./boards/LumiTurnaround";
import { LumiPoseSheet } from "./boards/LumiPoseSheet";
import "../src/typography/fonts";

export type CompositionSpec = CompositionDef;

/** Authored at the studio canvas (ADR-007: 1440×2560); preview with `--scale=0.5`. */
const CANVAS = { fps: FORMATS["vertical-9x16"].fps, width: FORMATS["vertical-9x16"].width, height: FORMATS["vertical-9x16"].height };

/** All CELESTIAL Style Pack compositions (IDs follow `Style-Celestial-*`). */
export const compositions: CompositionSpec[] = [
  { id: "Style-Celestial-ProtoA-GoldenMeadow", component: ProtoGoldenMeadow, durationInFrames: 120, ...CANVAS },
  { id: "Style-Celestial-ProtoB-CloudKingdom", component: ProtoCloudKingdom, durationInFrames: 120, ...CANVAS },
  { id: "Style-Celestial-ProtoC-CelestialScience", component: ProtoCelestialScience, durationInFrames: 120, ...CANVAS },
  { id: "Style-Celestial-Board-LumiTurnaround", component: LumiTurnaround, durationInFrames: 1, ...CANVAS },
  { id: "Style-Celestial-Board-LumiPoseSheet", component: LumiPoseSheet, durationInFrames: 1, ...CANVAS },
];
