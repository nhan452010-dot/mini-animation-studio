/** Joins narration.json and audio.json with the timeline: one description for the Studio, the checks and the render. */
import type { PlacedNarration } from "../audio/plan";
import { AudioMixSchema, type AudioMixConfig, type Narration } from "../audio/schema";
import { placedNarration, type ProjectTimeline } from "./timeline";

export interface ProjectSound {
  mix: AudioMixConfig;
  narration?: PlacedNarration;
  /** False while nothing is recorded and no track is set: the video is then rendered without sound. */
  audible: boolean;
  /** Every file used, relative to the project's assets folder: "<asset id>/<file>". */
  files: string[];
}

export function projectSound(timeline: Pick<ProjectTimeline, "lines">, narration?: Narration, audio?: AudioMixConfig): ProjectSound {
  const mix = audio ?? AudioMixSchema.parse({ version: 1 });
  const placed = narration?.lines.length ? placedNarration(timeline, narration) : undefined;
  const files = [...new Set([...(placed?.lines ?? []), ...mix.tracks].flatMap((x) => x.file ?? []))];
  return { mix, narration: placed, audible: files.length > 0, files };
}
