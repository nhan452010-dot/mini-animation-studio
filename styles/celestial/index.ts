// CELESTIAL Style Pack module (Layer B). Registered in styles/index.ts.
// Every resource is still `experimental`: the owner approved the Phase 01 direction (docs/PHASE_01_REPORT.md), not final assets.
//
// Runtime implementations are listed for everything that can be imported outside the browser.
// Typography resources (fonts.ts and the components that use it) import .woff2 files, which only the
// Remotion bundle can load, so they are declared in style.json with their `file` and imported directly
// by compositions instead of being resolved through the registry.
import { defineStylePack } from "../../core/style-registry";
import manifest from "./style.json";
import tokens from "./tokens/DESIGN_TOKENS.json";
import { CelestialWorld } from "./src/world";
import { CinematicPost } from "./src/post/CinematicPost";
import { CameraRig } from "./src/camera/CameraRig";
import { Molecule } from "./src/science/Molecule";
import { Chloroplast } from "./src/science/Chloroplast";
import { Leaf } from "./src/science/Leaf";
import { ATMOSPHERE_FUNCS_GLSL } from "./src/shaders/atmosphere.glsl";
import { NOISE_GLSL } from "./src/shaders/noise.glsl";
import { SkyDome } from "./src/env/SkyDome";
import { Terrain } from "./src/env/Terrain";
import { Grass } from "./src/env/Grass";
import { CloudField } from "./src/env/Clouds";
import { VolumetricClouds } from "./src/env/VolumetricClouds";
import { CumulusClouds } from "./src/env/CumulusClouds";
import { Ferns } from "./src/env/Ferns";
import { FloatingIsland } from "./src/env/FloatingIsland";
import { ForestTrees, LightShafts } from "./src/env/Trees";
import { Motes } from "./src/env/Motes";
import { Stones } from "./src/env/Stones";
import { Mountains } from "./src/env/Mountains";
import { Waterfall, MistPuffs } from "./src/env/Waterfall";
import { LightTrail } from "./src/env/LightTrail";
import { AstralWater } from "./src/env/AstralWater";
import { Crystals } from "./src/env/Crystals";
import { Sanctuary } from "./src/env/Sanctuary";
import { Lumi } from "./src/character/Lumi";
import { walkLegs } from "./src/character/locomotion";
import { CloudVeil } from "./src/transitions/CloudVeil";
import { makeMeadowHeight } from "./src/scenes/meadow";
import { ArchipelagoScene } from "./src/scenes/archipelago";
import { GoldenMeadowSet } from "./src/scenes/goldenMeadow";
import { AstralOceanSet } from "./src/scenes/astralOcean";

const L = tokens.lighting;
const M = tokens.materials;

export default defineStylePack({
  manifest,
  tokens,
  root: "styles/celestial",
  resources: {
    components: { "celestial-world": CelestialWorld, "cinematic-post": CinematicPost, molecule: Molecule, chloroplast: Chloroplast, leaf: Leaf },
    shaders: { "celestial-atmosphere": ATMOSPHERE_FUNCS_GLSL, "simplex-noise": NOISE_GLSL },
    materials: {
      "celestial-grass": M.celestialGrass,
      "soft-stone": M.softStone,
      "ancient-architecture": M.ancientArchitecture,
      "flowing-cloth": M.flowingCloth,
      "atmospheric-clouds": M.atmosphericClouds,
      "mystic-water": M.mysticWater,
      "luminous-crystal": M.luminousCrystal,
      "organic-translucency": M.organicTranslucency,
      "scientific-molecules": M.scientificMolecules,
      "living-energy": M.livingEnergy,
    },
    environments: {
      "sky-dome": SkyDome,
      terrain: Terrain,
      grass: Grass,
      "lobe-clouds": CloudField,
      "volumetric-clouds": VolumetricClouds,
      "cumulus-clouds": CumulusClouds,
      "floating-island": FloatingIsland,
      ferns: Ferns,
      "forest-trees": ForestTrees,
      "light-shafts": LightShafts,
      motes: Motes,
      stones: Stones,
      mountains: Mountains,
      waterfall: Waterfall,
      "mist-puffs": MistPuffs,
      "light-trail": LightTrail,
      "astral-water": AstralWater,
      crystals: Crystals,
      sanctuary: Sanctuary,
    },
    characters: { lumi: Lumi },
    lighting: {
      "golden-sunrise": L.goldenSunrise,
      "soft-daylight": L.softDaylight,
      "overcast-atmospheric": L.overcastAtmospheric,
      "forest-filtered": L.forestFiltered,
      sunset: L.sunset,
      moonlight: L.moonlight,
      "celestial-illumination": L.celestialIllumination,
      "scientific-macro": L.scientificMacro,
    },
    camera: { "camera-rig": CameraRig },
    motion: { "celestial-motion-tokens": tokens.motion, "lumi-locomotion": walkLegs },
    transitions: { "cloud-passage": CloudVeil },
    scenes: {
      "golden-meadow": makeMeadowHeight,
      "golden-meadow-set": GoldenMeadowSet,
      archipelago: ArchipelagoScene,
      "astral-ocean-set": AstralOceanSet,
    },
  },
});
