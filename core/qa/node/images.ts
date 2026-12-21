/** Node-only: QA image artefacts — contact sheets, scene thumbnails, waveform and diff images. */
import { spawnSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { resolveBinary } from "../../render/node/environment";
import { rawFrames } from "../../render/node/frames";
import { blit, createBitmap, drawText, fillRect, strokeRect, textHeight, type Bitmap, type Rgb } from "../bitmap";

/** Encodes a bitmap to PNG or JPEG (by extension) with FFmpeg. */
export function writeBitmap(img: Bitmap, file: string): string {
  mkdirSync(path.dirname(file), { recursive: true });
  const args = ["-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", `${img.width}x${img.height}`, "-i", "-"];
  if (/\.jpe?g$/i.test(file)) args.push("-q:v", "3");
  args.push("-frames:v", "1", file);
  const bin = resolveBinary("ffmpeg");
  const res = spawnSync(bin.path, args, { input: Buffer.from(img.data.buffer, img.data.byteOffset, img.data.byteLength), env: { ...process.env, ...bin.env } });
  if (res.status !== 0) throw new Error(`ffmpeg could not write ${file}: ${res.stderr?.toString().slice(-500)}`);
  return file;
}

export interface Thumbnail {
  frame: number;
  image: Bitmap;
}

/** Decodes the video once at thumbnail width and keeps the requested frames. */
export async function grabThumbnails(video: string, frames: number[], width = 240): Promise<Thumbnail[]> {
  const wanted = new Set(frames);
  const out: Thumbnail[] = [];
  for await (const f of rawFrames(video, { pixFmt: "rgb24", width })) {
    if (wanted.has(f.index)) out.push({ frame: f.index, image: { width: f.width, height: f.height, data: f.pixels } });
    if (out.length === wanted.size) break;
  }
  return out.sort((a, b) => a.frame - b.frame);
}

export interface SheetTileMark {
  frame: number;
  color: Rgb;
}

/**
 * Contact sheet: thumbnails in a grid, each labelled "f<frame> <seconds>s". Frames listed in
 * `marks` get a coloured border (e.g. red for frames with errors).
 */
export async function contactSheet(
  video: string,
  frames: number[],
  file: string,
  options: { fps: number; columns?: number; thumbWidth?: number; marks?: SheetTileMark[] },
): Promise<{ file: string; frames: number[] }> {
  const thumbs = await grabThumbnails(video, frames, options.thumbWidth ?? 240);
  if (!thumbs.length) throw new Error(`No frames could be read from ${video}.`);
  const cols = Math.min(options.columns ?? 6, thumbs.length);
  const rows = Math.ceil(thumbs.length / cols);
  const tw = thumbs[0]!.image.width;
  const th = thumbs[0]!.image.height;
  const pad = 8;
  const label = textHeight(2) + 8;
  const sheet = createBitmap(cols * (tw + pad) + pad, rows * (th + label + pad) + pad, [16, 16, 18]);
  thumbs.forEach((t, i) => {
    const x = pad + (i % cols) * (tw + pad);
    const y = pad + Math.floor(i / cols) * (th + label + pad);
    blit(sheet, t.image, x, y);
    const mark = options.marks?.find((m) => m.frame === t.frame);
    if (mark) strokeRect(sheet, x - 3, y - 3, tw + 6, th + 6, mark.color, 3);
    drawText(sheet, `f${t.frame} ${(t.frame / options.fps).toFixed(2)}s`, x, y + th + 5, [220, 220, 225], 2);
  });
  writeBitmap(sheet, file);
  return { file, frames: thumbs.map((t) => t.frame) };
}

/** Waveform summary: min/max envelope, silence shaded, clipping marked red. */
export function waveformImage(
  envelope: { min: number; max: number }[],
  durationSec: number,
  file: string,
  marks: { silence: [number, number][]; clips: number[] },
  size = { width: 1200, height: 220 },
): string {
  const img = createBitmap(size.width, size.height, [18, 18, 22]);
  const mid = size.height / 2;
  const scaleY = (size.height / 2) * 0.92;
  const toX = (sec: number) => (sec / Math.max(durationSec, 1e-6)) * size.width;
  for (const [a, b] of marks.silence) fillRect(img, toX(a), 0, Math.max(1, toX(b) - toX(a)), size.height, [70, 60, 20], 0.6);
  fillRect(img, 0, Math.round(mid), size.width, 1, [80, 80, 90]);
  for (let x = 0; x < size.width; x++) {
    const e = envelope[Math.floor((x / size.width) * envelope.length)];
    if (!e) continue;
    const y0 = mid - Math.min(1, e.max) * scaleY;
    const y1 = mid - Math.max(-1, e.min) * scaleY;
    fillRect(img, x, y0, 1, Math.max(1, y1 - y0), [120, 190, 240]);
  }
  for (const c of marks.clips) fillRect(img, toX(c) - 1, 0, 3, size.height, [235, 60, 60]);
  // Full-scale guide lines.
  fillRect(img, 0, Math.round(mid - scaleY), size.width, 1, [60, 60, 70]);
  fillRect(img, 0, Math.round(mid + scaleY), size.width, 1, [60, 60, 70]);
  drawText(img, `0s`, 6, 6, [200, 200, 205]);
  const end = `${durationSec.toFixed(2)}s`;
  drawText(img, end, size.width - end.length * 12 - 6, 6, [200, 200, 205]);
  return writeBitmap(img, file);
}

/** Side-by-side A | B | amplified absolute difference. */
export function diffImage(a: Bitmap, b: Bitmap, file: string, gain = 4): string {
  const w = a.width;
  const h = a.height;
  const out = createBitmap(w * 3 + 16, h + textHeight(2) + 12, [16, 16, 18]);
  blit(out, a, 0, 0);
  blit(out, b, w + 8, 0);
  const d = createBitmap(w, h);
  for (let i = 0; i < a.data.length; i++) d.data[i] = Math.min(255, Math.abs(a.data[i]! - b.data[i]!) * gain);
  blit(out, d, 2 * (w + 8), 0);
  drawText(out, `x${gain}`, 2 * (w + 8) + 4, h + 6, [220, 220, 225]);
  return writeBitmap(out, file);
}
