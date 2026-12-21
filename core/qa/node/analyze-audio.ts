/** Node-only: decodes the audio track and computes windowed levels, clipping events and loudness. */
import { spawn, spawnSync } from "node:child_process";
import { resolveBinary } from "../../render/node/environment";
import { toDb, type AudioStats } from "../audio-detectors";

export interface AudioAnalysis extends AudioStats {
  /** Min/max envelope (about 2 000 buckets) for waveform images. */
  envelope: { min: number; max: number }[];
}

/** Decodes to mono float PCM at `sampleRate` and analyses it in `windowSeconds` windows. */
export async function analyzeAudio(
  file: string,
  options: { sampleRate?: number; windowSeconds?: number; clipLevel?: number; minClipRunSamples?: number; durationHint?: number } = {},
): Promise<AudioAnalysis> {
  const sampleRate = options.sampleRate ?? 48000;
  const windowSeconds = options.windowSeconds ?? 0.05;
  const clipLevel = options.clipLevel ?? 0.99;
  const minRun = options.minClipRunSamples ?? 3;
  const windowSize = Math.round(sampleRate * windowSeconds);
  const ffmpeg = resolveBinary("ffmpeg");
  const child = spawn(ffmpeg.path, ["-v", "error", "-i", file, "-vn", "-ac", "1", "-ar", String(sampleRate), "-f", "f32le", "-"], {
    env: { ...process.env, ...ffmpeg.env },
  });
  let stderr = "";
  child.stderr.on("data", (d: Buffer) => (stderr += d.toString()));

  const windows: AudioStats["windows"] = [];
  const clipEvents: AudioStats["clipEvents"] = [];
  const bucketSamples = Math.max(1, Math.round(((options.durationHint ?? 60) * sampleRate) / 2000));
  const envelope: { min: number; max: number }[] = [];
  let sumSq = 0;
  let totalSq = 0;
  let peak = 0;
  let winPeak = 0;
  let inWindow = 0;
  let n = 0;
  let clipRun = 0;
  let bucket = { min: 0, max: 0, count: 0 };
  let carry: Buffer = Buffer.alloc(0);

  const consume = (x: number) => {
    const a = Math.abs(x);
    sumSq += x * x;
    totalSq += x * x;
    if (a > winPeak) winPeak = a;
    if (a > peak) peak = a;
    if (a >= clipLevel) clipRun++;
    else {
      if (clipRun >= minRun) clipEvents.push({ atSec: (n - clipRun) / sampleRate, samples: clipRun });
      clipRun = 0;
    }
    bucket.min = Math.min(bucket.min, x);
    bucket.max = Math.max(bucket.max, x);
    if (++bucket.count >= bucketSamples) {
      envelope.push({ min: bucket.min, max: bucket.max });
      bucket = { min: 0, max: 0, count: 0 };
    }
    n++;
    if (++inWindow === windowSize) {
      windows.push({ rmsDb: toDb(Math.sqrt(sumSq / inWindow)), peak: winPeak });
      sumSq = 0;
      winPeak = 0;
      inWindow = 0;
    }
  };

  for await (const chunk of child.stdout as AsyncIterable<Buffer>) {
    const buf = carry.length ? Buffer.concat([carry, chunk]) : chunk;
    const usable = buf.length - (buf.length % 4);
    for (let i = 0; i < usable; i += 4) consume(buf.readFloatLE(i));
    carry = buf.subarray(usable);
  }
  const code: number = await new Promise((resolve) => child.on("close", (c) => resolve(c ?? 1)));
  if (code !== 0) throw new Error(`ffmpeg could not decode audio of ${file}: ${stderr.slice(-500)}`);
  if (inWindow > 0) windows.push({ rmsDb: toDb(Math.sqrt(sumSq / inWindow)), peak: winPeak });
  if (clipRun >= minRun) clipEvents.push({ atSec: (n - clipRun) / sampleRate, samples: clipRun });
  if (bucket.count) envelope.push({ min: bucket.min, max: bucket.max });

  return {
    sampleRate,
    windowSeconds,
    durationSec: n / sampleRate,
    windows,
    clipEvents,
    peak,
    rmsDb: toDb(Math.sqrt(totalSq / Math.max(1, n))),
    loudness: measureLoudness(file),
    envelope,
  };
}

/** EBU R128 integrated loudness, LRA and true peak via FFmpeg's ebur128 filter; null if unavailable. */
export function measureLoudness(file: string): AudioStats["loudness"] {
  const ffmpeg = resolveBinary("ffmpeg");
  const res = spawnSync(ffmpeg.path, ["-hide_banner", "-nostats", "-i", file, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], {
    env: { ...process.env, ...ffmpeg.env },
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
  });
  if (res.status !== 0) return null;
  const summary = res.stderr.slice(res.stderr.lastIndexOf("Summary:"));
  const pick = (re: RegExp) => {
    const m = re.exec(summary);
    return !m ? NaN : m[1] === "-inf" ? -Infinity : Number(m[1]);
  };
  const integratedLufs = pick(/I:\s+(-?[\d.]+|-inf)\s+LUFS/);
  const lra = pick(/LRA:\s+(-?[\d.]+)\s+LU/);
  const truePeakDb = pick(/Peak:\s+(-?[\d.]+|-inf)\s+dBFS/);
  if (!summary.includes("Summary:")) return null;
  return { integratedLufs, truePeakDb, lra };
}
