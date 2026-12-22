import { StyleRegistry } from "../../core/style-registry";
import { healthyFixtures } from "../../core/style-registry/__fixtures__/packs";
import { neutralFonts } from "../../core/typography/fonts/neutral";
import { defineVideoProject } from "../../core/workflow";
import narration from "./narration.json";
import project from "./project.json";
import { Everywhere } from "./scenes/Everywhere";
import { Overlay } from "./scenes/Overlay";
import { Question } from "./scenes/Question";
import { ShortWaves } from "./scenes/ShortWaves";
import { WhiteLight } from "./scenes/WhiteLight";
import script from "./script.json";
import storyboard from "./storyboard.json";

// Test project: neutral fixture style instead of the installed Style Packs (project.json "purpose").
export default defineVideoProject({
  project,
  script,
  storyboard,
  narration,
  registry: StyleRegistry.from(healthyFixtures),
  scenes: { question: Question, "white-light": WhiteLight, "short-waves": ShortWaves, everywhere: Everywhere },
  overlay: Overlay,
  fonts: [neutralFonts],
});
