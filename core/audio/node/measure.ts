/** Node-only: loudness of source files, and filling it into a configuration. */
import path from "node:path";
import { spawnSync } from "node:child_process";
import { resolveBinary } from "../../render/node/environment";
import { probeMedia } from "../../render/node/ffprobe";
import { pcmSeconds } from "../pcm";
import { AudioMixSchema, NarrationSchema, type AudioMixConfig, type Narration, type SourceFacts } from "../schema";
import { decodeAudio } from "./decode";

export interface Loudness {
  /** null for silence. */
  lufs: number | null;
  truePeakDb: number | null;
}

/** EBU R128 loudness and true peak. Files under half a second are measured with silence appended. */
export function measureLoudness(file: string): Loudness {
  const bin = resolveBinary("ffmpeg");
  // A mono file is measured as it will sound: on both speakers.
  const mono = probeMedia(file).audio?.channels === 1 ? "pan=stereo|c0=c0|c1=c0," : "";
  const res = spawnSync(bin.path, ["-hide_banner", "-nostats", "-nostdin", "-i", file, "-vn", "-af", `${mono}apad=whole_dur=0.5,ebur128=peak=true:framelog=quiet`, "-f", "null", "-"], {
    env: { ...process.env, ...bin.env },
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
  });
  const summary = res.stderr.slice(res.stderr.lastIndexOf("Summary:"));
  if (res.status !== 0 || !summary.startsWith("Summary:")) throw new Error(`Cannot measure the loudness of ${file}: ${res.stderr.slice(-500)}`);
  const pick = (re: RegExp) => {
    const v = Number(re.exec(summary)?.[1]);
    return Number.isFinite(v) ? v : null;
  };
  const lufs = pick(/I:\s+(-?[\d.]+|-inf)\s+LUFS/);
  return { lufs: lufs !== null && lufs > -70 ? lufs : null, truePeakDb: pick(/Peak:\s+(-?[\d.]+|-inf)\s+dBFS/) };
}

/**
 * The duration is counted on decoded samples: MP3 headers include up to 50 ms of padding, enough to break a
 * loop. It is not rounded, because loops repeat after exactly this time: rounding opens gaps between them.
 */
export function sourceFacts(file: string): SourceFacts {
  return { duration: pcmSeconds(decodeAudio(file)), ...measureLoudness(file) };
}

/** Folder that the paths of a configuration are relative to, or a function that finds each file. */
export type AudioRoot = string | ((file: string) => string);
export const locateAudio = (root: AudioRoot, file: string): string => (typeof root === "string" ? path.join(root, file) : root(file));

/**
 * Copies of the configurations with `source` measured for every file under `root`. They are validated again,
 * because some rules (a crossfade longer than its loop) can only be checked once the length is known.
 */
export function measureSources<N extends Narration | undefined>(root: AudioRoot, mix: AudioMixConfig, narration: N): { mix: AudioMixConfig; narration: N } {
  const cache = new Map<string, SourceFacts>();
  const facts = (file: string) => {
    if (!cache.has(file)) cache.set(file, sourceFacts(locateAudio(root, file)));
    return cache.get(file)!;
  };
  return {
    mix: AudioMixSchema.parse({ ...mix, tracks: mix.tracks.map((t) => ({ ...t, source: facts(t.file) })) }),
    // The schema adds nothing and removes nothing, so placed lines stay placed.
    narration: narration && (NarrationSchema.parse({ ...narration, lines: narration.lines.map((l) => (l.file ? { ...l, source: facts(l.file) } : l)) }) as N),
  };
}
