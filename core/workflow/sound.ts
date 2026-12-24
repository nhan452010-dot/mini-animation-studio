/** Joins narration.json and audio.json with the timeline: one description for the Studio, the checks and the render. */
import type { PlacedNarration } from "../audio/plan";
import { AudioMixSchema, NEUTRAL_SOUND, type AudioMixConfig, type Narration, type SoundIdentity } from "../audio/schema";
import type { ResolvedSelection, StyleRegistry } from "../style-registry";
import { placedNarration, type ProjectTimeline } from "./timeline";

export interface ProjectSound {
  mix: AudioMixConfig;
  narration?: PlacedNarration;
  /** Levels, ducking and loudness of the primary style; the neutral ones while the style has not decided. */
  identity: SoundIdentity;
  /** Pack that decided the identity. */
  identityFrom?: string;
  /** False while nothing is recorded and no track is set: the video is then rendered without sound. */
  audible: boolean;
  /** Every file used, as written in the configuration, with cues replaced by the file they stand for. */
  files: string[];
  /** Tracks whose sound cannot be found by its name; they are left out. */
  problems: string[];
}

export function projectSound(timeline: Pick<ProjectTimeline, "lines">, narration?: Narration, audio?: AudioMixConfig, style?: ReturnType<StyleRegistry["resolveSound"]>): ProjectSound {
  const identity = style?.identity ?? NEUTRAL_SOUND;
  const problems: string[] = [];
  const config = audio ?? AudioMixSchema.parse({ version: 1 });
  const tracks = config.tracks.flatMap((t) => {
    const cue = /^@cue\/(.+)$/.exec(t.file)?.[1];
    if (cue === undefined) return [t];
    const file = Object.hasOwn(identity.cues, cue) ? identity.cues[cue] : undefined;
    if (file) return [{ ...t, file: `@style/${style!.from}/${file}` }];
    problems.push(`${t.id}: the style has no sound named "${cue}" (it has: ${Object.keys(identity.cues).join(", ") || "none"}).`);
    return [];
  });
  const known = tracks.filter((t) => {
    try {
      return soundFile(t.file);
    } catch (error) {
      problems.push(`${t.id}: ${(error as Error).message}`);
      return false;
    }
  });
  const mix = { ...config, tracks: known };
  const placed = narration?.lines.length ? placedNarration(timeline, narration) : undefined;
  const files = [...new Set([...(placed?.lines ?? []), ...mix.tracks].flatMap((x) => x.file ?? []))];
  return { mix, narration: placed, identity, identityFrom: style?.from, audible: files.length > 0, files, problems };
}

/** The sound identity a selection of styles leads to: that of the primary style. */
export const selectedSound = (registry: StyleRegistry, selection: ResolvedSelection) => registry.resolveSound(selection.primary);

export interface SoundFile {
  scope: "project" | "shared" | "style";
  /** Style Pack that owns the file. */
  owner?: string;
  /** "<asset id>/<file>" in the assets folder of the owner. */
  path: string;
}

/** Whose file a path of narration.json or audio.json is: the project's own unless it starts with "@shared" or "@style". */
export function soundFile(file: string): SoundFile {
  if (!file.startsWith("@")) return { scope: "project", path: file };
  const [, shared, owner, styled] = /^@(?:shared\/(.+)|style\/([^/]+)\/(.+))$/.exec(file) ?? [];
  if (shared) return { scope: "shared", path: shared };
  if (owner && styled) return { scope: "style", owner, path: styled };
  throw new Error(`"${file}" is not a sound file: use "<asset>/<file>", "@shared/<asset>/<file>", "@style/<pack>/<asset>/<file>" or "@cue/<name>".`);
}

/** Folder, relative to the repository, that holds the assets of a sound file's owner. */
export const soundAssetsDir = (f: SoundFile, projectId: string): string =>
  f.scope === "project" ? `projects/${projectId}/assets` : f.scope === "shared" ? "assets/shared" : `styles/${f.owner}/assets`;
