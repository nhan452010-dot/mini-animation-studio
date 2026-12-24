import { SoundIdentitySchema, type SoundIdentity } from "../../../core/audio/schema";
import manifest from "../style.json";

/**
 * Sound of the REALISTIC style, from the field "sound" of style.json: the place is always heard (ambience is louder than
 * the studio's neutral level) and it only steps back a little for the voice. Video projects get it by themselves. Starting
 * values set by measurement; the owner has not judged them by ear.
 */
export const REALISTIC_SOUND: SoundIdentity = SoundIdentitySchema.parse(manifest.sound);
