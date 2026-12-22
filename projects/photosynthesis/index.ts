import { LeafStudy } from "./scenes/LeafStudy";
import { defineVideoProject } from "../../core/workflow";
import { createStudioRegistry } from "../../styles";
import { DawnBoard, ReturnBoard } from "./scenes/MeadowBoards";
import { LightBoard, CarbonBoard } from "./scenes/ScienceBoards";
import audio from "./audio.json";
import narration from "./narration.json";
import project from "./project.json";
import script from "./script.json";
import storyboard from "./storyboard.json";

// Listed in projects/index.ts. Compositions: Project-photosynthesis-Main and one per scene.
export default defineVideoProject({
  project,
  script,
  storyboard,
  narration,
  audio,
  registry: createStudioRegistry(),
  // Stage 1 boards only. The leaf shot is a standalone camera study.
  scenes: { dawn: DawnBoard, leaf: LeafStudy, light: LightBoard, carbon: CarbonBoard, return: ReturnBoard },
});
