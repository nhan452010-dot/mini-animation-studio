import type { CompositionDef } from "../../render/compositions";
import { FORMATS } from "../../render/formats";
import { MixDemo, SyncDemo } from "./AudioDemos";
import { DEMO_FPS, DEMO_SECONDS, SYNC_SECONDS } from "./config";

const { width, height } = FORMATS["vertical-9x16"];

/** Neutral technical previews and the fixtures of `npm run audio:verify`. */
export const compositions: CompositionDef[] = [
  { id: "Core-Audio-Mix", component: MixDemo, durationInFrames: DEMO_SECONDS * DEMO_FPS, fps: DEMO_FPS, width, height },
  { id: "Core-Audio-Sync", component: SyncDemo, durationInFrames: SYNC_SECONDS * DEMO_FPS, fps: DEMO_FPS, width: 360, height: 640 },
];
