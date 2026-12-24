import { z } from "zod";
import { SUPPORTED_FPS } from "./formats";

/**
 * Quality presets. A composition is always authored at its full canvas size (e.g. 1440x2560);
 * presets change the output `scale`, encoder settings and frame capture format, so preview and
 * production renders share exactly the same layout.
 *
 * Values were chosen from measured benchmarks on the 4 vCPU / no-GPU render box
 * (docs/RENDERING.md, "Benchmarks").
 */

export const X264_PRESETS = [
  "ultrafast",
  "superfast",
  "veryfast",
  "faster",
  "fast",
  "medium",
  "slow",
  "slower",
  "veryslow",
  "placebo",
] as const;
export type X264Preset = (typeof X264_PRESETS)[number];

export const QualityPresetSchema = z
  .object({
    id: z.string(),
    description: z.string(),
    /** Output scale relative to the composition canvas (0.5 => 720x1280 for 1440x2560). */
    scale: z.number().positive().max(4),
    imageFormat: z.enum(["jpeg", "png"]),
    jpegQuality: z.number().int().min(1).max(100).optional(),
    codec: z.literal("h264"),
    crf: z.number().int().min(0).max(51),
    x264Preset: z.enum(X264_PRESETS),
    pixelFormat: z.literal("yuv420p"),
    colorSpace: z.literal("bt709"),
  })
  .strict();
export type QualityPreset = z.output<typeof QualityPresetSchema>;

export const QUALITY_PRESETS = {
  draft: {
    id: "draft",
    description: "Fast motion check at quarter size. Not for visual judgement.",
    scale: 0.25,
    imageFormat: "jpeg",
    jpegQuality: 70,
    codec: "h264",
    crf: 30,
    x264Preset: "veryfast",
    pixelFormat: "yuv420p",
    colorSpace: "bt709",
  },
  preview: {
    id: "preview",
    description: "Half-size development preview (720x1280 for the default canvas).",
    scale: 0.5,
    imageFormat: "jpeg",
    jpegQuality: 85,
    codec: "h264",
    crf: 23,
    x264Preset: "veryfast",
    pixelFormat: "yuv420p",
    colorSpace: "bt709",
  },
  standard: {
    id: "standard",
    description: "Full-size review render with good quality and moderate encode time.",
    scale: 1,
    imageFormat: "jpeg",
    jpegQuality: 92,
    codec: "h264",
    crf: 20,
    x264Preset: "medium",
    pixelFormat: "yuv420p",
    colorSpace: "bt709",
  },
  production: {
    id: "production",
    description: "Final delivery: full size, lossless frame capture (PNG) to avoid double compression of gradients.",
    scale: 1,
    imageFormat: "png",
    codec: "h264",
    crf: 16,
    x264Preset: "slow",
    pixelFormat: "yuv420p",
    colorSpace: "bt709",
  },
} as const satisfies Record<string, QualityPreset>;

export type QualityPresetId = keyof typeof QUALITY_PRESETS;

/**
 * Default number of parallel browser tabs. Measured on 4 vCPU without GPU (swangle): 2 tabs were
 * 1.5x faster than 1, and 4 tabs were slower than 2 (docs/benchmarks/2026-12-21-4cpu-vm.md).
 */
export const DEFAULT_CONCURRENCY = "50%";
export const QUALITY_PRESET_IDS = Object.keys(QUALITY_PRESETS) as QualityPresetId[];

/** Per-job overrides of preset and composition values. */
export const RenderOverridesSchema = z
  .object({
    width: z.number().int().positive().optional(),
    height: z.number().int().positive().optional(),
    fps: z
      .number()
      .positive()
      .refine((v) => (SUPPORTED_FPS as readonly number[]).includes(v), `fps must be one of ${SUPPORTED_FPS.join(", ")}`)
      .optional(),
    durationInFrames: z.number().int().positive().optional(),
    scale: z.number().positive().max(4).optional(),
    imageFormat: z.enum(["jpeg", "png"]).optional(),
    jpegQuality: z.number().int().min(1).max(100).optional(),
    crf: z.number().int().min(0).max(51).optional(),
    x264Preset: z.enum(X264_PRESETS).optional(),
    /** Parallel browser tabs. Number, or a percentage of CPU cores such as "50%". */
    concurrency: z.union([z.number().int().positive(), z.string().regex(/^\d{1,3}%$/)]).optional(),
  })
  .strict();
export type RenderOverrides = z.output<typeof RenderOverridesSchema>;

/** A render request, as accepted by `npm run render` (CLI flags or a JSON job file). */
export const RenderJobSchema = z
  .object({
    compositionId: z.string().regex(/^[A-Za-z0-9-]+$/),
    quality: z.enum(QUALITY_PRESET_IDS as [QualityPresetId, ...QualityPresetId[]]).default("preview"),
    /** Output file; defaults to out/renders/<compositionId>-<quality>.mp4. */
    output: z.string().optional(),
    /** Render a single still (PNG) at this frame instead of a video. */
    still: z.number().int().min(0).optional(),
    frameRange: z.union([z.number().int().min(0), z.tuple([z.number().int().min(0), z.number().int().min(0)])]).optional(),
    inputProps: z.record(z.string(), z.unknown()).default({}),
    /** Leave out the sound that the composition plays itself. A sound track in `audio` implies it. */
    muted: z.boolean().default(false),
    overrides: RenderOverridesSchema.prefault({}),
    /**
     * Sound track for a video, usually a mixdown (core/audio/node/mixdown.ts) that starts at the first
     * frame of the composition. It replaces any sound the composition plays itself.
     */
    audio: z.object({ file: z.string(), bitrate: z.string().regex(/^\d+k$/).default("256k") }).strict().optional(),
  })
  .strict();
export type RenderJob = z.output<typeof RenderJobSchema>;
export type RenderJobInput = z.input<typeof RenderJobSchema>;

export interface CompositionSize {
  width: number;
  height: number;
  fps: number;
  durationInFrames: number;
}

export interface ResolvedRenderSettings {
  preset: QualityPresetId;
  composition: CompositionSize;
  output: { width: number; height: number };
  scale: number;
  imageFormat: "jpeg" | "png";
  jpegQuality?: number;
  codec: "h264";
  crf: number;
  x264Preset: X264Preset;
  pixelFormat: "yuv420p";
  colorSpace: "bt709";
  concurrency: number | string;
  warnings: string[];
}

/**
 * Merges a quality preset, the composition's own metadata and per-job overrides into the
 * concrete settings passed to the renderer, and validates the output size for H.264 / yuv420p.
 */
export function resolveRenderSettings(
  quality: QualityPresetId,
  composition: CompositionSize,
  overrides: RenderOverrides = {},
): ResolvedRenderSettings {
  const preset: QualityPreset = QUALITY_PRESETS[quality];
  const comp: CompositionSize = {
    width: overrides.width ?? composition.width,
    height: overrides.height ?? composition.height,
    fps: overrides.fps ?? composition.fps,
    durationInFrames: overrides.durationInFrames ?? composition.durationInFrames,
  };
  const scale = overrides.scale ?? preset.scale;
  const outW = comp.width * scale;
  const outH = comp.height * scale;
  const warnings: string[] = [];
  if (!Number.isInteger(outW) || !Number.isInteger(outH)) {
    throw new Error(
      `Scale ${scale} turns ${comp.width}x${comp.height} into ${outW}x${outH}; output dimensions must be whole numbers.`,
    );
  }
  if (outW % 2 !== 0 || outH % 2 !== 0) {
    throw new Error(`Output ${outW}x${outH} has an odd dimension; H.264 yuv420p needs even width and height.`);
  }
  const imageFormat = overrides.imageFormat ?? preset.imageFormat;
  const jpegQuality = imageFormat === "jpeg" ? (overrides.jpegQuality ?? preset.jpegQuality ?? 90) : undefined;
  if (imageFormat === "png" && overrides.jpegQuality !== undefined) {
    warnings.push("jpegQuality is ignored because imageFormat is png.");
  }
  return {
    preset: quality,
    composition: comp,
    output: { width: outW, height: outH },
    scale,
    imageFormat,
    jpegQuality,
    codec: preset.codec,
    crf: overrides.crf ?? preset.crf,
    x264Preset: overrides.x264Preset ?? preset.x264Preset,
    pixelFormat: preset.pixelFormat,
    colorSpace: preset.colorSpace,
    concurrency: overrides.concurrency ?? DEFAULT_CONCURRENCY,
    warnings,
  };
}
