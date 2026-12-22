/** Node-only: reading and writing audio files with FFmpeg. */
import { spawnSync } from "node:child_process";
import { mkdirSync, statSync } from "node:fs";
import path from "node:path";
import { probeMedia } from "../../render/node/ffprobe";
import { resolveBinary } from "../../render/node/environment";
import type { Pcm } from "../pcm";

/** Runs FFmpeg with raw audio on stdin or stdout. */
function ffmpeg(args: string[], input?: Buffer): Buffer {
  const bin = resolveBinary("ffmpeg");
  const res = spawnSync(bin.path, ["-v", "error", "-nostdin", ...args], { env: { ...process.env, ...bin.env }, input, maxBuffer: 2 ** 31 - 1 });
  if (res.error) throw res.error;
  if (res.status !== 0) throw new Error(`ffmpeg failed: ${res.stderr.toString().slice(-1000)}`);
  return res.stdout;
}

/** Decodes a file, keeping its channels (`mono` averages them). */
export function decodeAudio(file: string, { sampleRate = 48000, mono = false } = {}): Pcm {
  if (!statSync(file, { throwIfNoEntry: false })?.isFile()) throw new Error(`Audio file not found: ${file}`);
  const count = probeMedia(file).audio?.channels;
  if (!count) throw new Error(`No audio stream in ${file}`);
  const raw = ffmpeg(["-i", file, "-vn", "-ar", String(sampleRate), "-f", "f32le", "-"]);
  const all = new Float32Array(raw.buffer, raw.byteOffset, Math.floor(raw.byteLength / 4));
  const n = Math.floor(all.length / count);
  const channels = Array.from({ length: count }, (_, c) => {
    const x = new Float32Array(n);
    for (let i = 0; i < n; i++) x[i] = all[i * count + c]!;
    return x;
  });
  if (!mono || count === 1) return { sampleRate, channels };
  const sum = channels[0]!;
  for (let i = 0; i < n; i++) {
    for (let c = 1; c < count; c++) sum[i]! += channels[c]![i]!;
    sum[i]! /= count;
  }
  return { sampleRate, channels: [sum] };
}

/** Writes a 24-bit WAV file. */
export function writeWav(file: string, pcm: Pcm): void {
  const count = pcm.channels.length;
  const n = pcm.channels[0]!.length;
  const all = new Float32Array(n * count);
  pcm.channels.forEach((x, c) => {
    for (let i = 0; i < n; i++) all[i * count + c] = x[i]!;
  });
  mkdirSync(path.dirname(path.resolve(file)), { recursive: true });
  ffmpeg(["-y", "-f", "f32le", "-ar", String(pcm.sampleRate), "-ac", String(count), "-i", "-", "-c:a", "pcm_s24le", file], Buffer.from(all.buffer));
}
