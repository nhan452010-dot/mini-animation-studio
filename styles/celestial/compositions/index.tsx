import React from "react";
import { ProtoGoldenMeadow } from "./prototypes/ProtoGoldenMeadow";
import { ProtoCloudKingdom } from "./prototypes/ProtoCloudKingdom";
import { ProtoCelestialScience } from "./prototypes/ProtoCelestialScience";
import { LumiTurnaround } from "./boards/LumiTurnaround";
import { LumiPoseSheet } from "./boards/LumiPoseSheet";
import "../src/typography/fonts";

export type CompositionSpec = {
  id: string;
  component: React.FC<any>;
  durationInFrames: number;
  fps: number;
  width: number;
  height: number;
  defaultProps?: Record<string, unknown>;
};

const PREVIEW = { fps: 30, width: 720, height: 1280 };

/** All CELESTIAL Style Pack compositions (IDs follow `Style-Celestial-*`). */
export const compositions: CompositionSpec[] = [
  { id: "Style-Celestial-ProtoA-GoldenMeadow", component: ProtoGoldenMeadow, durationInFrames: 120, ...PREVIEW },
  { id: "Style-Celestial-ProtoB-CloudKingdom", component: ProtoCloudKingdom, durationInFrames: 120, ...PREVIEW },
  { id: "Style-Celestial-ProtoC-CelestialScience", component: ProtoCelestialScience, durationInFrames: 120, ...PREVIEW },
  { id: "Style-Celestial-Board-LumiTurnaround", component: LumiTurnaround, durationInFrames: 1, ...PREVIEW },
  { id: "Style-Celestial-Board-LumiPoseSheet", component: LumiPoseSheet, durationInFrames: 1, ...PREVIEW },
];
