import { defineVideoProject } from "../../core/workflow";
import { createStudioRegistry } from "../../styles";
import { realisticFonts } from "../../styles/realistic/src/fonts";
import { Assembly, ShotScene, withInputs } from "./Assembly";
import { cover } from "./Cover";
import narration from "./narration.json";
import project from "./project.json";
import script from "./script.json";
import storyboard from "./storyboard.json";

const video = defineVideoProject({
  project, script, storyboard, narration,
  registry: createStudioRegistry(),
  fonts: realisticFonts,
  scenes: Object.fromEntries(storyboard.scenes.map(({ id }) => [id, ShotScene])),
  overlay: Assembly,
});

export default {
  id: video.id,
  compositions: [...video.compositions.map((def) => ({ ...def, component: withInputs(def.component) })), cover],
};
