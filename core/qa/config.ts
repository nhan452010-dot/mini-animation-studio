import { z } from "zod";

/**
 * Technical QA configuration.
 *
 * Thresholds are merged in three layers: core defaults ← Style Pack (`qa.thresholds` in style.json,
 * dotted keys such as "frozen.minRunSeconds") ← project / render overrides. A Style Pack for slow,
 * contemplative motion can for example allow longer holds than a kinetic typography pack.
 *
 * Intentional artistic decisions (a deliberately static shot, a fade to black, a hard cut, a pause in
 * narration) are declared in the context so they are reported as "intentional" instead of defects.
 */
export const DEFAULT_QA_THRESHOLDS = {
  black: {
    /** Mean luma (0-255, full range) at or below which a frame counts as black. */
    maxMeanLuma: 12,
    /** Share of pixels darker than 24 required as well (0-1). */
    minDarkRatio: 0.97,
    /** Shortest black run reported, in frames. */
    minRunFrames: 1,
  },
  frozen: {
    /** Mean absolute pixel difference (0-255) below which consecutive frames count as identical. */
    maxMeanAbsDiff: 0.05,
    /** Shortest frozen run reported, in seconds. */
    minRunSeconds: 0.4,
  },
  flicker: {
    /** Frame-to-frame mean luma change that counts as a brightness jump. */
    minLumaDelta: 5,
    /** Sliding window, in frames. */
    windowFrames: 8,
    /** Direction reversals of large jumps inside the window needed to call it flicker. */
    minReversals: 3,
    /** Back-and-forth change of a tile's mean luma that counts as local flicker. */
    minTileLumaDelta: 5,
    /** The same for a tile's mean Cb or Cr (colour flicker). */
    minTileChromaDelta: 5,
    /** Tiles that must flicker in the same frame (a tile is 1/16 of the frame width, squared). */
    minTiles: 3,
  },
  discontinuity: {
    /** A frame change is a spike when it exceeds this multiple of the local median change… */
    spikeFactor: 6,
    /** …and this absolute mean difference (0-255, measured on a 240 px wide grayscale copy). */
    minMeanAbsDiff: 4,
    /** Frames on each side used for the local median. */
    windowFrames: 12,
  },
  audio: {
    /** Window RMS below this (dBFS) is silence. */
    silenceDb: -50,
    /** Shortest silence reported, in seconds. */
    minSilenceSeconds: 0.75,
    /** Sample magnitude counted as clipped (0-1). */
    clipLevel: 0.99,
    /** Consecutive clipped samples needed to count one clipping event. */
    minClipRunSamples: 3,
    /** Clipping events tolerated before failing. */
    maxClipEvents: 0,
    /** Maximum true peak (dBTP) when loudness measurement is available. */
    maxTruePeakDb: -1,
    /** How much quieter stereo sound may get when both channels are mixed to one speaker, dB. Unrelated channels lose 3. */
    maxMonoLossDb: 6,
    /** Allowed distance from `expected.lufs`, LU. */
    lufsTolerance: 1,
  },
  av: {
    /** Maximum allowed |audio duration − video duration|, seconds. */
    maxDriftSeconds: 0.1,
  },
  format: {
    /** Allowed |actual − expected| duration, in frames. */
    durationToleranceFrames: 1,
  },
  camera: {
    // Core camera limits in scene units and degrees per second (acceleration per second²).
    maxSpeed: 50,
    maxAngularSpeed: 180,
    maxAcceleration: 200,
    maxAngularAcceleration: 2000,
    popFactor: 6,
    popFloor: 0.002,
    popFloorDeg: 0.1,
    maxFovRate: 60,
  },
  layout: {
    /** Pixels a box may extend beyond the safe area before it is reported. */
    safeAreaTolerancePx: 2,
    /** Pixels of content overflow tolerated (scroll size − client size). */
    overflowTolerancePx: 1,
  },
} as const;

type Widen<T> = { -readonly [K in keyof T]: T[K] extends number ? number : Widen<T[K]> };
export type QaThresholds = Widen<typeof DEFAULT_QA_THRESHOLDS>;

/** Every valid dotted threshold key, e.g. "frozen.minRunSeconds". */
export const THRESHOLD_KEYS: string[] = Object.entries(DEFAULT_QA_THRESHOLDS).flatMap(([group, values]) =>
  Object.keys(values).map((k) => `${group}.${k}`),
);

export interface ThresholdMergeResult {
  thresholds: QaThresholds;
  /** Keys that do not exist (typos); they are ignored. */
  unknownKeys: string[];
  /** Where each non-default value came from. */
  sources: Record<string, string>;
}

/**
 * Applies dotted-key overrides layer by layer. `layers` are applied in order, later wins.
 * Example: mergeThresholds([{ name: "style:celestial", values: { "frozen.minRunSeconds": 2 } }]).
 */
export function mergeThresholds(layers: { name: string; values?: Record<string, number> }[]): ThresholdMergeResult {
  const thresholds = structuredClone(DEFAULT_QA_THRESHOLDS) as unknown as QaThresholds;
  const unknownKeys: string[] = [];
  const sources: Record<string, string> = {};
  for (const layer of layers) {
    for (const [key, value] of Object.entries(layer.values ?? {})) {
      const [group, name] = key.split(".");
      const target = (thresholds as unknown as Record<string, Record<string, number>>)[group ?? ""];
      if (!THRESHOLD_KEYS.includes(key) || !target || name === undefined) {
        unknownKeys.push(`${layer.name}: ${key}`);
        continue;
      }
      if (typeof value !== "number" || !Number.isFinite(value)) {
        unknownKeys.push(`${layer.name}: ${key} (not a number)`);
        continue;
      }
      target[name] = value;
      sources[key] = layer.name;
    }
  }
  return { thresholds, unknownKeys, sources };
}

const FrameRange = z.tuple([z.number().int().min(0), z.number().int().min(0)]).refine(([a, b]) => b >= a, "range end before start");
const SecondRange = z.tuple([z.number().min(0), z.number().min(0)]).refine(([a, b]) => b >= a, "range end before start");

/** What the QA run knows about the video: expectations and intentional artistic decisions. */
export const QaContextSchema = z
  .object({
    label: z.string().optional(),
    expected: z
      .object({
        width: z.number().int().positive().optional(),
        height: z.number().int().positive().optional(),
        fps: z.number().positive().optional(),
        frames: z.number().int().positive().optional(),
        durationSec: z.number().positive().optional(),
        requireAudio: z.boolean().optional(),
        /** Integrated loudness the video is delivered at, e.g. `master.targetLufs` of its audio mix. */
        lufs: z.number().min(-70).max(0).optional(),
      })
      .strict()
      .prefault({}),
    intentional: z
      .object({
        /** Deliberately static shots (frame ranges, inclusive). */
        static: z.array(FrameRange).default([]),
        /** Deliberate black frames, e.g. fades (frame ranges, inclusive). */
        black: z.array(FrameRange).default([]),
        /** Frames that start a new shot (hard cuts); discontinuities there are expected. */
        cuts: z.array(z.number().int().min(0)).default([]),
        /** Deliberate strobing or blinking, e.g. lightning (frame ranges, inclusive). */
        flicker: z.array(FrameRange).default([]),
        /** Deliberate silences (seconds). */
        silence: z.array(SecondRange).default([]),
      })
      .strict()
      .prefault({}),
    /** The video draws the core frame code (test compositions): enables exact missing-frame checks. */
    frameCode: z.boolean().default(false),
    /** Style Pack thresholds (from style.json `qa.thresholds`) and project overrides. */
    styleThresholds: z.record(z.string(), z.number()).optional(),
    styleId: z.string().optional(),
    thresholds: z.record(z.string(), z.number()).optional(),
  })
  .strict();
export type QaContext = z.output<typeof QaContextSchema>;
export type QaContextInput = z.input<typeof QaContextSchema>;

export const inRanges = (frame: number, ranges: readonly (readonly [number, number])[]) =>
  ranges.some(([a, b]) => frame >= a && frame <= b);

/** True when [a, b] lies entirely inside one of the ranges. */
export const coveredBy = (a: number, b: number, ranges: readonly (readonly [number, number])[]) =>
  ranges.some(([x, y]) => a >= x && b <= y);
