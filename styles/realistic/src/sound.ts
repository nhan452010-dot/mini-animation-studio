import type { SoundIdentity } from "../../../core/audio/schema";

/**
 * Sound of the REALISTIC style: the place is always heard (ambience is louder than the studio's neutral level) and it
 * only steps back a little for the voice. Starting values set by measurement; the owner has not judged them by ear.
 */
export const REALISTIC_SOUND: SoundIdentity = {
  levels: { narration: -16, music: -27, ambience: -26, sfx: -20 },
  duckedKinds: ["music", "ambience"],
  ducking: { amount: 5, attack: 0.3, hold: 0.4, release: 0.9 },
  master: { targetLufs: -14, maxTruePeakDb: -1 },
  cues: {},
};
