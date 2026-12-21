/**
 * Pure video detectors operating on per-frame statistics (computed in core/qa/node/analyze-video.ts).
 * Frame numbers are zero-based indices into the analysed video.
 */
import { coveredBy, inRanges, type QaContext, type QaThresholds } from "./config";
import type { QaIssue } from "./types";

export interface FrameStats {
  /** Mean luma 0-255 (full range). */
  meanLuma: number;
  /** Share of pixels with luma < 24. */
  darkRatio: number;
  /** Mean absolute difference to the previous frame (null for frame 0). */
  diffPrev: number | null;
  /** Mean absolute difference to the frame two back (null for frames 0-1). */
  diffPrev2: number | null;
}

/** Statistics of one grayscale frame against the previous ones. */
export function frameStats(gray: Uint8Array, prev?: Uint8Array, prev2?: Uint8Array): FrameStats {
  let sum = 0;
  let dark = 0;
  let d1 = 0;
  let d2 = 0;
  const n = gray.length;
  for (let i = 0; i < n; i++) {
    const v = gray[i]!;
    sum += v;
    if (v < 24) dark++;
    if (prev) d1 += Math.abs(v - prev[i]!);
    if (prev2) d2 += Math.abs(v - prev2[i]!);
  }
  return {
    meanLuma: sum / n,
    darkRatio: dark / n,
    diffPrev: prev ? d1 / n : null,
    diffPrev2: prev2 ? d2 / n : null,
  };
}

/** Tiles that flicker in each frame, with their largest jump; luma and chroma separately. */
export interface FlickerTiles {
  cols: number;
  rows: number;
  frames: { luma: Map<number, number>; chroma: Map<number, number> }[];
}

/** Side of a flicker tile in analysed pixels (1/16 of the default 240 px width). */
export const FLICKER_TILE = 15;

/**
 * A jump "brings the picture back" when the tile differs from the earlier picture by at most this
 * share of the jump itself. Measured on the core demos: at 0.5 fast camera moves are reported too.
 */
const MAX_RETURN_RATIO = 0.25;

/**
 * Finds tiles that blink in place, one frame at a time (only the last few frames are kept).
 *
 * A tile flickers when its mean jumps up and down at least `minReversals` times in a row and each jump
 * brings back the picture that was there before the previous one. The second condition separates
 * flicker from fast motion: objects crossing a tile also change its mean up and down, but the pixels
 * do not return to an earlier picture.
 */
export class LocalFlickerScan {
  readonly result: FlickerTiles;
  private readonly recent: Uint8Array[] = [];
  private means: Float32Array | null = null;
  /** Current run of alternating jumps per plane and tile. */
  private readonly runs = new Map<number, { first: number; last: number; sign: number; jumps: number; size: number }>();

  constructor(private readonly width: number, private readonly height: number, private readonly th: QaThresholds["flicker"]) {
    this.result = { cols: Math.ceil(width / FLICKER_TILE), rows: Math.ceil(height / FLICKER_TILE), frames: [] };
  }

  /** Adds the next frame as planar YCbCr 4:4:4 (three full planes). */
  push(planes: Uint8Array): void {
    const { cols, rows, frames } = this.result;
    const { minTileLumaDelta, minTileChromaDelta, windowFrames, minReversals } = this.th;
    const tiles = cols * rows;
    const maxGap = Math.max(1, Math.floor((windowFrames - 1) / minReversals));
    const f = frames.length;
    const means = this.tileMeans(planes);
    frames.push({ luma: new Map(), chroma: new Map() });
    this.recent.push(planes);
    if (this.recent.length > maxGap + 2) this.recent.shift();
    const at = (frame: number) => this.recent[this.recent.length - 1 - (f - frame)]!;

    if (this.means) {
      for (let key = 0; key < means.length; key++) {
        const d = means[key]! - this.means[key]!;
        const chroma = key >= tiles;
        if (Math.abs(d) < (chroma ? minTileChromaDelta : minTileLumaDelta)) continue;
        const run = this.runs.get(key);
        const sign = Math.sign(d);
        const returns =
          run !== undefined &&
          sign !== run.sign &&
          f - run.last <= maxGap &&
          this.tileDiff(planes, at(run.last - 1), key) <= MAX_RETURN_RATIO * this.tileDiff(planes, at(f - 1), key);
        const next = returns
          ? { first: run.first, last: f, sign, jumps: run.jumps + 1, size: Math.max(run.size, Math.abs(d)) }
          : { first: f, last: f, sign, jumps: 1, size: Math.abs(d) };
        this.runs.set(key, next);
        if (next.jumps <= minReversals) continue;
        const k = key % tiles;
        for (let i = next.first - 1; i <= f; i++) {
          const flagged = chroma ? frames[i]!.chroma : frames[i]!.luma;
          flagged.set(k, Math.max(next.size, flagged.get(k) ?? 0));
        }
      }
    }
    this.means = means;
  }

  private tileBounds(k: number) {
    const x0 = (k % this.result.cols) * FLICKER_TILE;
    const y0 = Math.floor(k / this.result.cols) * FLICKER_TILE;
    return { x0, y0, x1: Math.min(this.width, x0 + FLICKER_TILE), y1: Math.min(this.height, y0 + FLICKER_TILE) };
  }

  /** Mean of every tile, plane after plane (Y, Cb, Cr). */
  private tileMeans(planes: Uint8Array): Float32Array {
    const { width, height } = this;
    const { cols, rows } = this.result;
    const tiles = cols * rows;
    const means = new Float32Array(tiles * 3);
    for (let p = 0; p < 3; p++) {
      for (let y = 0; y < height; y++) {
        const row = p * tiles + Math.floor(y / FLICKER_TILE) * cols;
        const line = (p * height + y) * width;
        for (let x = 0; x < width; x++) means[row + Math.floor(x / FLICKER_TILE)]! += planes[line + x]!;
      }
      for (let k = 0; k < tiles; k++) {
        const { x0, y0, x1, y1 } = this.tileBounds(k);
        means[p * tiles + k]! /= (x1 - x0) * (y1 - y0);
      }
    }
    return means;
  }

  /** Sum of absolute pixel differences inside one tile of one plane. */
  private tileDiff(a: Uint8Array, b: Uint8Array, key: number): number {
    const tiles = this.result.cols * this.result.rows;
    const plane = Math.floor(key / tiles) * this.width * this.height;
    const { x0, y0, x1, y1 } = this.tileBounds(key % tiles);
    let sum = 0;
    for (let y = y0; y < y1; y++) {
      for (let i = plane + y * this.width + x0, end = i + x1 - x0; i < end; i++) sum += Math.abs(a[i]! - b[i]!);
    }
    return sum;
  }
}

/** Groups sorted frame numbers into inclusive runs. */
export function toRuns(frames: number[]): [number, number][] {
  const runs: [number, number][] = [];
  for (const f of frames) {
    const last = runs[runs.length - 1];
    if (last && f === last[1] + 1) last[1] = f;
    else runs.push([f, f]);
  }
  return runs;
}

const median = (values: number[]) => {
  if (!values.length) return 0;
  const s = [...values].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2;
};

const round = (n: number, d = 2) => Math.round(n * 10 ** d) / 10 ** d;

/** Identical runs up to this many frames (inside motion) are reported as duplicated frames. */
export const MAX_DUPLICATE_RUN = 4;

export function detectBlackFrames(stats: FrameStats[], th: QaThresholds, ctx: QaContext): QaIssue[] {
  const black = stats.flatMap((s, i) => (s.meanLuma <= th.black.maxMeanLuma && s.darkRatio >= th.black.minDarkRatio ? [i] : []));
  return toRuns(black)
    .filter(([a, b]) => b - a + 1 >= th.black.minRunFrames)
    .map(([a, b]) => {
      const intentional = coveredBy(a, b, ctx.intentional.black);
      return {
        check: "black-frames" as const,
        severity: intentional ? ("intentional" as const) : ("error" as const),
        frames: [a, b] as [number, number],
        message: `${b - a + 1} black frame(s)${intentional ? " (declared intentional)" : ""}.`,
        measured: { meanLuma: round(Math.max(...stats.slice(a, b + 1).map((s) => s.meanLuma))) },
      };
    });
}

/**
 * Frozen = consecutive frames that are (nearly) identical for at least `minRunSeconds`.
 * Undeclared runs are warnings, not errors: a static shot can be deliberate. Declare it in
 * `intentional.static` to mark it intentional. Short identical pairs inside motion are reported
 * separately as possible duplicated frames (stutter).
 */
export function detectFrozenFrames(stats: FrameStats[], fps: number, th: QaThresholds, ctx: QaContext): QaIssue[] {
  const same = stats.flatMap((s, i) => (s.diffPrev !== null && s.diffPrev <= th.frozen.maxMeanAbsDiff ? [i] : []));
  const issues: QaIssue[] = [];
  for (const [a, b] of toRuns(same)) {
    const start = a - 1; // frame a equals a-1, so the frozen picture starts at a-1
    const frames = b - start + 1;
    const seconds = frames / fps;
    if (seconds >= th.frozen.minRunSeconds) {
      const intentional = coveredBy(start, b, ctx.intentional.static);
      issues.push({
        check: "frozen-frames",
        severity: intentional ? "intentional" : "warning",
        frames: [start, b],
        message: intentional
          ? `Static for ${round(seconds)} s (declared intentional static shot).`
          : `Picture frozen for ${round(seconds)} s (${frames} frames). If this is a deliberate static shot, declare it in intentional.static.`,
        measured: { seconds: round(seconds), maxMeanAbsDiff: round(Math.max(...stats.slice(a, b + 1).map((s) => s.diffPrev ?? 0)), 3) },
      });
      continue;
    }
    if (inRanges(start, ctx.intentional.static)) continue;
    // A hold shorter than minRunSeconds but longer than a few frames is a brief pause, not a defect.
    if (frames > MAX_DUPLICATE_RUN) {
      issues.push({
        check: "frozen-frames",
        severity: "info",
        frames: [start, b],
        message: `Brief hold of ${round(seconds)} s (${frames} frames), below the ${th.frozen.minRunSeconds} s frozen threshold.`,
        measured: { seconds: round(seconds) },
      });
      continue;
    }
    // Short identical run: a duplicated frame is only suspicious when the picture moves around it.
    const before = stats[start]?.diffPrev ?? 0;
    const after = stats[b + 1]?.diffPrev ?? 0;
    if (before > th.frozen.maxMeanAbsDiff * 20 && after > th.frozen.maxMeanAbsDiff * 20) {
      issues.push({
        check: "missing-frames",
        severity: "warning",
        frames: [start, b],
        message: `Duplicated frame inside motion (possible stutter or dropped frame): frames ${start}-${b} are identical.`,
        measured: { motionBefore: round(before), motionAfter: round(after) },
      });
    }
  }
  return issues;
}

/** Flicker runs are padded by the detection window, so a declared range is widened by it. */
const flickerSeverity = (a: number, b: number, th: QaThresholds, ctx: QaContext) => {
  const w = th.flicker.windowFrames;
  return coveredBy(a, b, ctx.intentional.flicker.map(([x, y]) => [x - w, y + w] as const)) ? ("intentional" as const) : ("error" as const);
};

/** Rapid alternating brightness changes of the whole frame (strobing). */
export function detectFlicker(stats: FrameStats[], th: QaThresholds, ctx: QaContext): QaIssue[] {
  const { minLumaDelta, windowFrames, minReversals } = th.flicker;
  const delta = stats.map((s, i) => (i === 0 ? 0 : s.meanLuma - stats[i - 1]!.meanLuma));
  const flagged = new Set<number>();
  for (let start = 1; start + windowFrames - 1 < stats.length; start++) {
    let reversals = 0;
    let lastSign = 0;
    for (let i = start; i < start + windowFrames; i++) {
      const d = delta[i]!;
      if (Math.abs(d) < minLumaDelta) continue;
      const sign = Math.sign(d);
      if (lastSign !== 0 && sign !== lastSign) reversals++;
      lastSign = sign;
    }
    if (reversals >= minReversals) for (let i = start - 1; i < start + windowFrames; i++) flagged.add(i);
  }
  return toRuns([...flagged].sort((a, b) => a - b)).map(([a, b]) => {
    const amp = Math.max(...delta.slice(a + 1, b + 1).map(Math.abs));
    return {
      check: "flicker" as const,
      severity: flickerSeverity(a, b, th, ctx),
      frames: [a, b] as [number, number],
      message: `Brightness flicker over ${b - a + 1} frames (alternating jumps up to ${round(amp, 1)} luma levels).`,
      measured: { maxLumaJump: round(amp, 1) },
    };
  });
}

/**
 * Flicker that the whole-frame brightness hides: a part of the picture that blinks, or colours that
 * alternate at equal brightness. `tiles` comes from LocalFlickerScan. Frames in `skip` (already
 * reported as whole-frame flicker) are ignored. `visibleHeight` is the share of the frame height the
 * tiles cover (below 1 when the frame code band is cropped away).
 */
export function detectLocalFlicker(tiles: FlickerTiles, th: QaThresholds, ctx: QaContext, skip: Set<number> = new Set(), visibleHeight = 1): QaIssue[] {
  const { cols, rows, frames } = tiles;
  const count = cols * rows;
  const tilesAt = (f: number) => new Set([...frames[f]!.luma.keys(), ...frames[f]!.chroma.keys()]);
  const hit = frames.flatMap((_, f) => (!skip.has(f) && tilesAt(f).size >= th.flicker.minTiles ? [f] : []));
  return toRuns(hit).map(([a, b]) => {
    const region = new Set<number>();
    let maxLuma = 0;
    let maxChroma = 0;
    for (let f = a; f <= b; f++) {
      for (const k of tilesAt(f)) region.add(k);
      maxLuma = Math.max(maxLuma, ...frames[f]!.luma.values());
      maxChroma = Math.max(maxChroma, ...frames[f]!.chroma.values());
    }
    const xs = [...region].map((k) => k % cols);
    const ys = [...region].map((k) => Math.floor(k / cols));
    const pct = (n: number) => Math.round(n * 100);
    const share = (region.size / count) * visibleHeight;
    const where = `x ${pct(Math.min(...xs) / cols)}-${pct((Math.max(...xs) + 1) / cols)} %, y ${pct((Math.min(...ys) / rows) * visibleHeight)}-${pct(((Math.max(...ys) + 1) / rows) * visibleHeight)} %`;
    const size = [maxLuma ? `brightness by up to ${round(maxLuma, 1)}` : null, maxChroma ? `colour by up to ${round(maxChroma, 1)}` : null].filter(Boolean).join(", ");
    return {
      check: "flicker" as const,
      severity: flickerSeverity(a, b, th, ctx),
      frames: [a, b] as [number, number],
      message: `${maxLuma ? "Local flicker" : "Colour flicker"} over ${b - a + 1} frames in ${round(share * 100, 1)} % of the frame (${where}); alternating ${size} levels.`,
      measured: { areaPercent: round(share * 100, 1), maxLumaJump: round(maxLuma, 1), maxChromaJump: round(maxChroma, 1) },
    };
  });
}

/**
 * Sudden picture changes. A single-frame outlier (the frame differs from both neighbours, which
 * match each other) is a glitch → error. A lasting change is a cut: intentional when declared in
 * `intentional.cuts`, otherwise a warning. Frames in `skip` (already reported as black/flicker) are ignored.
 */
export function detectDiscontinuities(stats: FrameStats[], th: QaThresholds, ctx: QaContext, skip: Set<number> = new Set()): QaIssue[] {
  const { spikeFactor, minMeanAbsDiff, windowFrames } = th.discontinuity;
  const diffs = stats.map((s) => s.diffPrev);
  const isSpike = (i: number): boolean => {
    const d = diffs[i];
    if (d === null || d === undefined) return false;
    // Reference = median change of the *moving* neighbours: frozen frames (a hold before a jump)
    // would otherwise pull the median to zero.
    const local: number[] = [];
    for (let j = Math.max(1, i - windowFrames); j <= Math.min(stats.length - 1, i + windowFrames); j++) {
      if (j === i || j === i + 1) continue;
      const v = diffs[j];
      if (v !== null && v !== undefined && v > th.frozen.maxMeanAbsDiff) local.push(v);
    }
    return d >= minMeanAbsDiff && d >= spikeFactor * median(local);
  };
  const issues: QaIssue[] = [];
  for (let i = 1; i < stats.length; i++) {
    if (skip.has(i) || skip.has(i - 1) || !isSpike(i)) continue;
    const next = stats[i + 1];
    const returns = next?.diffPrev2 !== null && next?.diffPrev2 !== undefined && next.diffPrev2 < minMeanAbsDiff && isSpike(i + 1);
    if (returns) {
      issues.push({
        check: "discontinuity",
        severity: "error",
        frames: [i, i],
        message: `Single-frame glitch at frame ${i}: it differs from both neighbours, which match each other.`,
        measured: { diffPrev: round(diffs[i]!), diffNeighbours: round(next!.diffPrev2!) },
      });
      i++; // the jump back is part of the same glitch
      continue;
    }
    const declared = ctx.intentional.cuts.some((c) => Math.abs(c - i) <= 1);
    issues.push({
      check: "discontinuity",
      severity: declared ? "intentional" : "warning",
      frames: [i, i],
      message: declared ? `Hard cut at frame ${i} (declared).` : `Unexpected hard cut or jump at frame ${i}. Declare it in intentional.cuts if it is a deliberate cut.`,
      measured: { diffPrev: round(diffs[i]!) },
    });
  }
  return issues;
}
