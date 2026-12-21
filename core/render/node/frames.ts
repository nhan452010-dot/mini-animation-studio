/**
 * Node-only: frame extraction and frame-level analysis with FFmpeg.
 */
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { checkFrameSequence, decodeFrameCode, type FrameSequenceReport } from "../frame-code";
import { resolveBinary, runBinary } from "./environment";
import { probeMedia } from "./ffprobe";

/**
 * Seek time that lands exactly on frame `n`: FFmpeg returns the first frame whose timestamp is
 * >= the seek time, so seeking a quarter frame early is robust to timestamp rounding.
 */
export const seekTimeForFrame = (frame: number, fps: number): number => Math.max(0, (frame - 0.25) / fps);

/**
 * Extracts individual frames as images (PNG by default). Returns the written paths.
 * `frames` are zero-based frame numbers of the video.
 */
export function extractFrames(
  video: string,
  frames: number[],
  outDir: string,
  options: { format?: "png" | "jpg"; prefix?: string; width?: number } = {},
): string[] {
  const probe = probeMedia(video);
  if (!probe.video) throw new Error(`${video} has no video stream.`);
  const fps = probe.video.fps;
  const ffmpeg = resolveBinary("ffmpeg");
  mkdirSync(outDir, { recursive: true });
  const ext = options.format ?? "png";
  const prefix = options.prefix ?? path.parse(video).name;
  return frames.map((f) => {
    const out = path.join(outDir, `${prefix}-f${String(f).padStart(5, "0")}.${ext}`);
    const args = ["-v", "error", "-y", "-ss", seekTimeForFrame(f, fps).toFixed(6), "-i", video, "-frames:v", "1"];
    if (options.width) args.push("-vf", `scale=${options.width}:-2:flags=lanczos`);
    if (ext === "jpg") args.push("-q:v", "2");
    args.push(out);
    runBinary(ffmpeg, args);
    return out;
  });
}

/** Evenly spaced representative frames: first, last and `count - 2` in between. */
export function representativeFrames(totalFrames: number, count = 6): number[] {
  if (totalFrames <= count) return [...Array(totalFrames).keys()];
  const out = new Set<number>();
  for (let i = 0; i < count; i++) out.add(Math.round((i * (totalFrames - 1)) / (count - 1)));
  return [...out];
}

export interface RawFrameOptions {
  pixFmt: "gray" | "rgb24" | "yuvj444p";
  /** Downscale to this width (height keeps the aspect ratio, rounded to even). */
  width?: number;
  /** Crop before scaling, as fractions of the frame: keeps [top, top + height). Used to mask overlays. */
  cropY?: { top: number; height: number };
}

/**
 * Async iterator over every decoded frame of a video as raw pixels (one frame in memory at a time).
 * `pixFmt` "gray" gives 1 byte per pixel (full range), "rgb24" gives 3 interleaved bytes, "yuvj444p"
 * gives three full-range planes one after the other (Y, Cb, Cr); its Y plane equals "gray".
 */
export async function* rawFrames(
  video: string,
  options: RawFrameOptions,
): AsyncGenerator<{ pixels: Uint8Array; index: number; width: number; height: number }> {
  const probe = probeMedia(video);
  if (!probe.video) throw new Error(`${video} has no video stream.`);
  let { width, height } = probe.video;
  const filters: string[] = [];
  if (options.cropY) {
    const h = Math.round((height * options.cropY.height) / 2) * 2;
    const y = Math.round(height * options.cropY.top);
    filters.push(`crop=${width}:${h}:0:${y}`);
    height = h;
  }
  if (options.width && options.width !== width) {
    height = Math.max(2, Math.round((height * options.width) / width / 2) * 2);
    width = options.width;
    filters.push(`scale=${width}:${height}:flags=area`);
  }
  const bpp = options.pixFmt === "gray" ? 1 : 3;
  const frameBytes = width * height * bpp;
  const ffmpeg = resolveBinary("ffmpeg");
  const args = ["-v", "error", "-i", video, "-fps_mode", "passthrough", "-an"];
  if (filters.length) args.push("-vf", filters.join(","));
  args.push("-f", "rawvideo", "-pix_fmt", options.pixFmt, "-");
  const child = spawn(ffmpeg.path, args, { env: { ...process.env, ...ffmpeg.env } });
  let stderr = "";
  child.stderr.on("data", (d: Buffer) => (stderr += d.toString()));
  const closed = new Promise<number>((resolve, reject) => {
    child.on("error", reject);
    child.on("close", (code) => resolve(code ?? 1));
  });
  let buffer: Buffer = Buffer.alloc(0);
  let index = 0;
  try {
    for await (const chunk of child.stdout as AsyncIterable<Buffer>) {
      buffer = buffer.length ? Buffer.concat([buffer, chunk]) : chunk;
      while (buffer.length >= frameBytes) {
        yield { pixels: new Uint8Array(buffer.subarray(0, frameBytes)), index: index++, width, height };
        buffer = buffer.subarray(frameBytes);
      }
    }
  } finally {
    if (child.exitCode === null) child.kill();
  }
  const code = await closed;
  if (code !== 0 && stderr) throw new Error(`ffmpeg failed while decoding ${video}: ${stderr.slice(-1000)}`);
}

/** Callback form of rawFrames(). Returns the frame count and decoded size. */
export async function streamRawFrames(
  video: string,
  options: RawFrameOptions,
  onFrame: (pixels: Uint8Array, index: number, size: { width: number; height: number }) => void,
): Promise<{ frames: number; width: number; height: number }> {
  let frames = 0;
  let size = { width: 0, height: 0 };
  for await (const f of rawFrames(video, options)) {
    size = { width: f.width, height: f.height };
    onFrame(f.pixels, f.index, size);
    frames++;
  }
  return { frames, ...size };
}

/**
 * Reads the frame code (core/render/frame-code.ts) from every frame and checks that the video
 * contains exactly `expected` frames, in order, with none missing or duplicated.
 */
export async function verifyFrameCodes(video: string, expected: number[]): Promise<FrameSequenceReport & { minMargin: number }> {
  const codes: (number | null)[] = [];
  let minMargin = Infinity;
  await streamRawFrames(video, { pixFmt: "gray", width: 360 }, (px, _i, size) => {
    const d = decodeFrameCode(px, size.width, size.height);
    minMargin = Math.min(minMargin, d.margin);
    codes.push(d.frame);
  });
  return { ...checkFrameSequence(codes, expected), minMargin: Number.isFinite(minMargin) ? Math.round(minMargin) : 0 };
}

/** SHA-256 of every decoded frame (RGB24), for determinism checks between two renders. */
export async function hashFrames(video: string): Promise<string[]> {
  const hashes: string[] = [];
  await streamRawFrames(video, { pixFmt: "rgb24" }, (px) => {
    hashes.push(createHash("sha256").update(px).digest("hex"));
  });
  return hashes;
}

/** Decodes an image file (PNG/JPEG) to raw RGB24 pixels with FFmpeg. */
export function readImageRgb(file: string): { pixels: Buffer; width: number; height: number } {
  const probe = probeMedia(file);
  if (!probe.video) throw new Error(`${file} is not an image.`);
  const pixels = runBinary(resolveBinary("ffmpeg"), ["-v", "error", "-i", file, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]);
  return { pixels, width: probe.video.width, height: probe.video.height };
}

/** Pixel-level comparison of two equally sized RGB24 images. */
export function compareImages(a: Buffer, b: Buffer): { identical: boolean; differingPixels: number; maxChannelDiff: number; meanAbsDiff: number } {
  if (a.length !== b.length) throw new Error(`Image sizes differ (${a.length} vs ${b.length} bytes).`);
  let differing = 0;
  let maxDiff = 0;
  let sum = 0;
  for (let i = 0; i < a.length; i += 3) {
    const d0 = Math.abs(a[i]! - b[i]!);
    const d1 = Math.abs(a[i + 1]! - b[i + 1]!);
    const d2 = Math.abs(a[i + 2]! - b[i + 2]!);
    const m = Math.max(d0, d1, d2);
    if (m > 0) differing++;
    if (m > maxDiff) maxDiff = m;
    sum += d0 + d1 + d2;
  }
  return { identical: differing === 0, differingPixels: differing, maxChannelDiff: maxDiff, meanAbsDiff: sum / a.length };
}
