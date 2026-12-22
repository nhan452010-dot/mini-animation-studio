/** Configuration of the audio demos, shared by the compositions and `npm run audio:verify`. */
import { AudioMixSchema, MusicAnalysisSchema, NarrationSchema, type AudioMixConfig } from "../schema";
import { placeInSequence } from "../plan";
import music from "./fixtures/music.json";
import narration from "./fixtures/narration.json";
import sources from "./fixtures/sources.json";

export const DEMO_FPS = 30;
export const DEMO_SECONDS = 16;
export const demoMusic = MusicAnalysisSchema.parse(music);
/** The narration starts after two bars' worth of music alone, so the ducking can be heard. */
export const demoNarration = placeInSequence(NarrationSchema.parse(narration), { start: 1.8, gap: 0.5 });
export const demoMix: AudioMixConfig = AudioMixSchema.parse({
  version: 1,
  tracks: [
    {
      id: "music", kind: "music", file: "music.mp3", loop: {}, source: sources["music.mp3"],
      fadeIn: { seconds: 0.6 }, fadeOut: { seconds: 1.2 },
    },
    { id: "tick", kind: "sfx", file: "tick.wav", start: 1.2, source: sources["tick.wav"] },
  ],
});

/** A tick on every whole second; the picture flashes on the same frames. */
export const SYNC_SECONDS = 5;
export const syncMix: AudioMixConfig = AudioMixSchema.parse({
  version: 1,
  tracks: Array.from({ length: SYNC_SECONDS - 1 }, (_, i) => ({
    id: `tick-${i + 1}`, kind: "sfx", file: "tick.wav", start: i + 1, level: -21, source: sources["tick.wav"],
  })),
});
