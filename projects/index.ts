import type { InstalledVideoProject } from "../core/workflow";
import sampleBlueSky from "./sample-blue-sky";
import photosynthesis from "./photosynthesis";

/**
 * Video projects (Layer C) shown in the Studio and available to the renderer. `npm run project:new` adds
 * the import and the entry; `npm run project:check` reports a project that is on disk but not here.
 */
export const installedProjects: InstalledVideoProject[] = [sampleBlueSky, photosynthesis];
