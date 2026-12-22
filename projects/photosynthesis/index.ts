import { defineVideoProject } from "../../core/workflow";
import { createStudioRegistry } from "../../styles";
import { Opening } from "./scenes/Opening";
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
  // One component per scene id of storyboard.json.
  scenes: { dawn: Opening, leaf: Opening, light: Opening, carbon: Opening, return: Opening },
});
