import { defineVideoProject } from "../../core/workflow";
import { createStudioRegistry } from "../../styles";
import { Opening } from "./scenes/Opening";
import project from "./project.json";
import script from "./script.json";
import storyboard from "./storyboard.json";

// Listed in projects/index.ts. Compositions: Project-__PROJECT_ID__-Main and one per scene.
export default defineVideoProject({
  project,
  script,
  storyboard,
  registry: createStudioRegistry(),
  // One component per scene id of storyboard.json.
  scenes: { opening: Opening },
});
