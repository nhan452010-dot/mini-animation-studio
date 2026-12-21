/** Node-only: frame-by-frame comparison of two renders (regression checks between versions). */
import { rawFrames } from "../../render/node/frames";
import { diffImage } from "./images";

export interface FrameComparison {
  frame: number;
  meanAbsDiff: number;
  maxDiff: number;
  /** PSNR in dB (Infinity when identical). */
  psnr: number;
}

export interface CompareResult {
  framesA: number;
  framesB: number;
  compared: number;
  identical: number;
  meanPsnr: number;
  minPsnr: number;
  worst: FrameComparison[];
  diffImage?: string;
}

/**
 * Compares two videos frame by frame at `width` (default 360 px). Reports PSNR per frame and
 * writes a side-by-side difference image of the worst frame when `diffFile` is given.
 */
export async function compareRenders(a: string, b: string, options: { width?: number; diffFile?: string; worstCount?: number } = {}): Promise<CompareResult> {
  const width = options.width ?? 360;
  const itA = rawFrames(a, { pixFmt: "rgb24", width });
  const itB = rawFrames(b, { pixFmt: "rgb24", width });
  const results: FrameComparison[] = [];
  let worstPair: { a: Uint8Array; b: Uint8Array; w: number; h: number; psnr: number } | null = null;
  let framesA = 0;
  let framesB = 0;
  for (;;) {
    const [ra, rb] = await Promise.all([itA.next(), itB.next()]);
    if (!ra.done) framesA++;
    if (!rb.done) framesB++;
    if (ra.done || rb.done) {
      // Drain the longer one to count its frames.
      const rest = ra.done ? itB : itA;
      if (!(ra.done && rb.done)) for await (const _ of rest) ra.done ? framesB++ : framesA++;
      break;
    }
    const pa = ra.value.pixels;
    const pb = rb.value.pixels;
    if (pa.length !== pb.length) throw new Error("Videos have different sizes; compare at a fixed width with equal aspect ratios.");
    let sum = 0;
    let sq = 0;
    let max = 0;
    for (let i = 0; i < pa.length; i++) {
      const d = Math.abs(pa[i]! - pb[i]!);
      sum += d;
      sq += d * d;
      if (d > max) max = d;
    }
    const mse = sq / pa.length;
    const psnr = mse === 0 ? Infinity : 10 * Math.log10((255 * 255) / mse);
    results.push({ frame: ra.value.index, meanAbsDiff: sum / pa.length, maxDiff: max, psnr });
    if (!worstPair || psnr < worstPair.psnr) worstPair = { a: pa, b: pb, w: ra.value.width, h: ra.value.height, psnr };
  }
  const finite = results.map((r) => r.psnr).filter(Number.isFinite);
  const worst = [...results].sort((x, y) => x.psnr - y.psnr).slice(0, options.worstCount ?? 5);
  let diffPath: string | undefined;
  if (options.diffFile && worstPair && Number.isFinite(worstPair.psnr)) {
    diffPath = diffImage({ width: worstPair.w, height: worstPair.h, data: worstPair.a }, { width: worstPair.w, height: worstPair.h, data: worstPair.b }, options.diffFile);
  }
  return {
    framesA,
    framesB,
    compared: results.length,
    identical: results.filter((r) => r.maxDiff === 0).length,
    meanPsnr: finite.length ? finite.reduce((s, x) => s + x, 0) / finite.length : Infinity,
    minPsnr: finite.length ? Math.min(...finite) : Infinity,
    worst,
    diffImage: diffPath,
  };
}
