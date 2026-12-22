import type { CompositionDef } from "../../../core/render/compositions";
import { FORMATS } from "../../../core/render/formats";
import { ProtoGoldenMeadow } from "./prototypes/ProtoGoldenMeadow";
import { ProtoCloudKingdom } from "./prototypes/ProtoCloudKingdom";
import { ProtoCelestialScience } from "./prototypes/ProtoCelestialScience";
import { MotionLumiWalk } from "./motion/MotionLumiWalk";
import { MotionWorldPassage } from "./motion/MotionWorldPassage";
import { LumiTurnaround } from "./boards/LumiTurnaround";
import { SF02OceanOfClouds } from "./heroes/SF02OceanOfClouds";
import { SF03FloatingIslands } from "./heroes/SF03FloatingIslands";
import { SF04EnchantedForest } from "./heroes/SF04EnchantedForest";
import { SF05AncientSanctuary } from "./heroes/SF05AncientSanctuary";
import { SF06CelestialWaterfall } from "./heroes/SF06CelestialWaterfall";
import { SF07AstralOcean } from "./heroes/SF07AstralOcean";
import { SF08FlightThroughLight } from "./heroes/SF08FlightThroughLight";
import { SF10MicroscopicUniverse } from "./heroes/SF10MicroscopicUniverse";
import { SF11LivingEnergy } from "./heroes/SF11LivingEnergy";
import { SF12EditorialMotion } from "./heroes/SF12EditorialMotion";
import { LumiPoseSheet } from "./boards/LumiPoseSheet";
import { LightingBoard } from "./boards/LightingBoard";
import { MaterialBoard } from "./boards/MaterialBoard";
import { TypographyBoard } from "./boards/TypographyBoard";
import { WorldsBoard } from "./boards/WorldsBoard";
import "../src/typography/fonts";

export type CompositionSpec = CompositionDef;

/** Authored at the studio canvas (ADR-007: 1440×2560); preview with `--scale=0.5`. */
const CANVAS = { fps: FORMATS["vertical-9x16"].fps, width: FORMATS["vertical-9x16"].width, height: FORMATS["vertical-9x16"].height };

/** All CELESTIAL Style Pack compositions (IDs follow `Style-Celestial-*`). */
export const compositions: CompositionSpec[] = [
  { id: "Style-Celestial-ProtoA-GoldenMeadow", component: ProtoGoldenMeadow, durationInFrames: 120, ...CANVAS },
  { id: "Style-Celestial-ProtoB-CloudKingdom", component: ProtoCloudKingdom, durationInFrames: 120, ...CANVAS },
  { id: "Style-Celestial-ProtoC-CelestialScience", component: ProtoCelestialScience, durationInFrames: 120, ...CANVAS },
  // SF01 / SF09 hero frames are rendered from the Prototype A / C compositions (same scenes, aliased ids)
  { id: "Style-Celestial-SF01-GoldenMeadow", component: ProtoGoldenMeadow, durationInFrames: 120, ...CANVAS },
  { id: "Style-Celestial-SF02-OceanOfClouds", component: SF02OceanOfClouds, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF03-FloatingIslands", component: SF03FloatingIslands, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF04-EnchantedForest", component: SF04EnchantedForest, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF05-AncientSanctuary", component: SF05AncientSanctuary, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF06-CelestialWaterfall", component: SF06CelestialWaterfall, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF07-AstralOcean", component: SF07AstralOcean, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF08-FlightThroughLight", component: SF08FlightThroughLight, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF09-CelestialMolecule", component: ProtoCelestialScience, durationInFrames: 120, ...CANVAS },
  { id: "Style-Celestial-SF10-MicroscopicUniverse", component: SF10MicroscopicUniverse, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF11-LivingEnergy", component: SF11LivingEnergy, durationInFrames: 90, ...CANVAS },
  { id: "Style-Celestial-SF12-EditorialMotion", component: SF12EditorialMotion, durationInFrames: 150, ...CANVAS },
  // Motion studies beyond the hero frames: locomotion and world-to-world transition
  { id: "Style-Celestial-Motion-LumiWalk", component: MotionLumiWalk, durationInFrames: 120, ...CANVAS },
  { id: "Style-Celestial-Motion-WorldPassage", component: MotionWorldPassage, durationInFrames: 180, ...CANVAS },
  { id: "Style-Celestial-Board-LumiTurnaround", component: LumiTurnaround, durationInFrames: 1, ...CANVAS },
  { id: "Style-Celestial-Board-LumiPoseSheet", component: LumiPoseSheet, durationInFrames: 1, ...CANVAS },
  { id: "Style-Celestial-Board-Lighting", component: LightingBoard, durationInFrames: 1, ...CANVAS },
  { id: "Style-Celestial-Board-Materials", component: MaterialBoard, durationInFrames: 1, ...CANVAS },
  { id: "Style-Celestial-Board-Typography", component: TypographyBoard, durationInFrames: 1, ...CANVAS },
  { id: "Style-Celestial-Board-Worlds", component: WorldsBoard, durationInFrames: 1, ...CANVAS },
];
