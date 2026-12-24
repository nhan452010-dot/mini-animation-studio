/**
 * Node-only: renders an audio plan to one mastered WAV file, and puts a sound track on a video.
 *
 * The mix is computed here instead of by Remotion so that gain curves are smooth (sample by sample,
 * 32-bit float), the bus cannot clip before the limiter, and the sound of a finished video can change
 * without rendering its pictures again.
 */
import { mkdirSync, renameSync, rmSync } from "node:fs";
import path from "node:path";
import { resolveBinary, runBinary } from "../../render/node/environment";
import { probeMedia } from "../../render/node/ffprobe";
import { dbToGain } from "../gain";
import { limit } from "../limiter";
import type { Pcm } from "../pcm";
import { planAudio, type AudioIssue, type PlacedNarration, type PlanOptions } from "../plan";
import type { AudioMixConfig } from "../schema";
import { decodeAudio, writeWav } from "./decode";
import { locateAudio, measureLoudness, measureSources, type AudioRoot, type Loudness } from "./measure";

export interface MixdownOptions extends PlanOptions {
  mix: AudioMixConfig;
  narration?: PlacedNarration;
  /** Folder that file paths in the configuration are relative to, or a function that finds each file. */
  root: AudioRoot;
  /** WAV file to write. */
  output: string;
  sampleRate?: number;
}

export interface MixdownResult extends Loudness {
  output: string;
  durationSec: number;
  clips: number;
  issues: AudioIssue[];
  /** How hard the limiter worked at most. Above about 6 dB the mix starts to sound squashed. */
  maxReductionDb: number;
}

const EDGE = 0.003; // seconds: a file cut in the middle would click without a short ramp
const STEP = 32; // samples between gain evaluations, interpolated

/** Sums the clips of a plan in stereo. */
function sumClips(o: MixdownOptions, plan: ReturnType<typeof planAudio>, sampleRate: number): Pcm {
  const total = Math.round((o.durationInFrames / o.fps) * sampleRate);
  const out = [new Float32Array(total), new Float32Array(total)];
  const cache = new Map<string, Pcm>();
  for (const clip of plan.clips) {
    let pcm = cache.get(clip.file);
    if (!pcm) {
      pcm = decodeAudio(locateAudio(o.root, clip.file), { sampleRate });
      if (pcm.channels.length > 2) throw new Error(`${clip.file} has ${pcm.channels.length} channels; only mono and stereo are supported.`);
      cache.set(clip.file, pcm);
    }
    const from = Math.round(clip.start * sampleRate);
    const skip = Math.round(clip.trim * sampleRate);
    const available = pcm.channels[0]!.length - skip;
    const n = Math.min(Math.round(clip.duration * sampleRate), available, total - from);
    const edge = EDGE * sampleRate;
    const cutsStart = skip > 0;
    const cutsEnd = n < available;
    let a = clip.gainAt(0);
    for (let block = 0; block < n; block += STEP) {
      const b = clip.gainAt((block + STEP) / sampleRate);
      for (let i = block; i < Math.min(n, block + STEP); i++) {
        let g = a + ((b - a) * (i - block)) / STEP;
        if (cutsStart && i < edge) g *= i / edge;
        if (cutsEnd && n - i < edge) g *= (n - i) / edge;
        for (let c = 0; c < 2; c++) out[c]![from + i]! += (pcm.channels[c] ?? pcm.channels[0]!)[skip + i]! * g;
      }
      a = b;
    }
  }
  return { sampleRate, channels: out };
}

/** Mixes, brings the result to the target loudness and limits its peaks. */
export function mixdown(options: MixdownOptions): MixdownResult {
  const { output, sampleRate = 48000 } = options;
  const o = { ...options, ...measureSources(options.root, options.mix, options.narration) };
  const plan = planAudio(o.mix, o.narration, o);
  const errors = plan.issues.filter((i) => i.severity === "error");
  if (errors.length) throw new Error(`Audio mix: ${errors.map((e) => `${e.id}: ${e.message}`).join(" ")}`);
  const bus = sumClips(o, plan, sampleRate);
  const result = (l: Loudness, maxReductionDb: number): MixdownResult => ({
    output,
    durationSec: bus.channels[0]!.length / sampleRate,
    clips: plan.clips.length,
    issues: plan.issues,
    maxReductionDb: Math.round(maxReductionDb * 10) / 10,
    ...l,
  });

  writeWav(output, bus);
  const raw = measureLoudness(output);
  if (raw.lufs === null) return result(raw, 0); // silence stays silence
  const { targetLufs, maxTruePeakDb } = plan.master;
  let gainDb = targetLufs - raw.lufs;
  // Limiting takes some loudness away; a few rounds are enough to win it back.
  for (let round = 1; ; round++) {
    // AAC encoding moves peaks a little, so the ceiling sits just below the limit.
    const limited = limit(bus, dbToGain(gainDb), dbToGain(maxTruePeakDb - 0.5));
    writeWav(output, limited.pcm);
    const now = measureLoudness(output);
    const miss = targetLufs - (now.lufs ?? targetLufs);
    if (Math.abs(miss) <= 0.1 || round === 5) {
      if (Math.abs(miss) > 0.5) plan.issues.push({ id: "master", severity: "warning", message: `Reached ${now.lufs} LUFS instead of ${targetLufs}: the peaks leave no more room.` });
      if (limited.maxReductionDb > 6) plan.issues.push({ id: "master", severity: "warning", message: `The limiter takes away up to ${limited.maxReductionDb.toFixed(1)} dB; loud moments may sound squashed.` });
      return result(now, limited.maxReductionDb);
    }
    gainDb += miss;
  }
}

/** Puts `audio` on `video` as AAC without touching the picture. The sound is padded or cut to the video's length. */
export function muxAudio(o: { video: string; audio: string; output: string; bitrate?: string; /** Seconds of the sound to skip, for a partial render. */ offset?: number }): void {
  const seconds = probeMedia(o.video).video?.durationSec;
  if (!seconds) throw new Error(`No video stream in ${o.video}`);
  const target = path.resolve(o.output);
  const tmp = `${target}.mux.mp4`;
  mkdirSync(path.dirname(target), { recursive: true });
  try {
    runBinary(resolveBinary("ffmpeg"), [
      "-y", "-v", "error", "-nostdin", "-i", o.video, "-i", o.audio, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
      "-af", `atrim=start=${o.offset ?? 0},asetpts=PTS-STARTPTS,apad,atrim=end=${seconds}`,
      "-c:a", "aac", "-b:a", o.bitrate ?? "256k", "-movflags", "+faststart", tmp,
    ]);
    renameSync(tmp, target);
  } finally {
    rmSync(tmp, { force: true });
  }
}
