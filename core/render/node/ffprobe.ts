/**
 * Node-only: FFprobe integration and output (encoding) validation.
 */
import { statSync } from "node:fs";
import { resolveBinary, runBinary } from "./environment";

export interface MediaProbe {
  path: string;
  sizeBytes: number;
  formatName: string;
  durationSec: number | null;
  bitRate: number | null;
  video: {
    codec: string;
    profile: string | null;
    width: number;
    height: number;
    /** Frame rate as a number (from r_frame_rate). */
    fps: number;
    fpsRational: string;
    frames: number | null;
    pixFmt: string | null;
    colorSpace: string | null;
    colorPrimaries: string | null;
    colorTransfer: string | null;
    colorRange: string | null;
    durationSec: number | null;
  } | null;
  audio: {
    codec: string;
    sampleRate: number | null;
    channels: number | null;
    durationSec: number | null;
  } | null;
}

const num = (v: unknown): number | null => {
  const n = typeof v === "string" ? Number(v) : typeof v === "number" ? v : NaN;
  return Number.isFinite(n) ? n : null;
};

const rational = (r: string | undefined): number => {
  if (!r) return NaN;
  const [a, b] = r.split("/").map(Number);
  return b ? a! / b : a!;
};

/**
 * Probes a media file. With `countFrames`, FFprobe decodes the stream to count frames exactly
 * (slower; use for validation, not for big batches).
 */
export function probeMedia(file: string, options: { countFrames?: boolean } = {}): MediaProbe {
  const bin = resolveBinary("ffprobe");
  const args = ["-v", "error", "-print_format", "json", "-show_format", "-show_streams"];
  if (options.countFrames) args.push("-count_frames");
  args.push(file);
  const json = JSON.parse(runBinary(bin, args).toString("utf8")) as {
    format: Record<string, unknown>;
    streams: Record<string, unknown>[];
  };
  const v = json.streams.find((s) => s.codec_type === "video");
  const a = json.streams.find((s) => s.codec_type === "audio");
  return {
    path: file,
    sizeBytes: statSync(file).size,
    formatName: String(json.format.format_name ?? ""),
    durationSec: num(json.format.duration),
    bitRate: num(json.format.bit_rate),
    video: v
      ? {
          codec: String(v.codec_name),
          profile: (v.profile as string) ?? null,
          width: Number(v.width),
          height: Number(v.height),
          fps: rational(v.r_frame_rate as string),
          fpsRational: String(v.r_frame_rate),
          frames: num(v.nb_read_frames) ?? num(v.nb_frames),
          pixFmt: (v.pix_fmt as string) ?? null,
          colorSpace: (v.color_space as string) ?? null,
          colorPrimaries: (v.color_primaries as string) ?? null,
          colorTransfer: (v.color_transfer as string) ?? null,
          colorRange: (v.color_range as string) ?? null,
          durationSec: num(v.duration),
        }
      : null,
    audio: a
      ? {
          codec: String(a.codec_name),
          sampleRate: num(a.sample_rate),
          channels: num(a.channels),
          durationSec: num(a.duration),
        }
      : null,
  };
}

export interface OutputExpectations {
  width?: number;
  height?: number;
  fps?: number;
  frames?: number;
  /** Expected duration; compared with `durationToleranceSec`. */
  durationSec?: number;
  durationToleranceSec?: number;
  codec?: string;
  pixFmt?: string;
  colorSpace?: string;
  requireAudio?: boolean;
  /** Maximum allowed |audio - video| duration difference in seconds. */
  maxAvDriftSec?: number;
}

export interface ValidationIssue {
  check: string;
  expected: unknown;
  actual: unknown;
  message: string;
}

/** Compares a probe against expectations. Returns an empty list when everything matches. */
export function validateOutput(probe: MediaProbe, exp: OutputExpectations): ValidationIssue[] {
  const issues: ValidationIssue[] = [];
  const add = (check: string, expected: unknown, actual: unknown, message: string) =>
    issues.push({ check, expected, actual, message });
  const v = probe.video;
  if (!v) {
    add("video-stream", "present", "missing", "No video stream in output.");
    return issues;
  }
  if (exp.width !== undefined && v.width !== exp.width) add("width", exp.width, v.width, `Width ${v.width}, expected ${exp.width}.`);
  if (exp.height !== undefined && v.height !== exp.height) add("height", exp.height, v.height, `Height ${v.height}, expected ${exp.height}.`);
  if (exp.fps !== undefined && Math.abs(v.fps - exp.fps) > 1e-3) add("fps", exp.fps, v.fps, `Frame rate ${v.fpsRational}, expected ${exp.fps}.`);
  if (exp.frames !== undefined && v.frames !== null && v.frames !== exp.frames) {
    add("frames", exp.frames, v.frames, `${v.frames} frames, expected ${exp.frames}.`);
  }
  const duration = v.durationSec ?? probe.durationSec;
  if (exp.durationSec !== undefined && duration !== null) {
    const tol = exp.durationToleranceSec ?? (exp.fps ? 1 / exp.fps : 0.05);
    if (Math.abs(duration - exp.durationSec) > tol + 1e-6) {
      add("duration", exp.durationSec, duration, `Duration ${duration.toFixed(3)} s, expected ${exp.durationSec.toFixed(3)} s ± ${tol.toFixed(3)}.`);
    }
  }
  if (exp.codec && v.codec !== exp.codec) add("codec", exp.codec, v.codec, `Codec ${v.codec}, expected ${exp.codec}.`);
  if (exp.pixFmt && v.pixFmt !== exp.pixFmt) add("pix_fmt", exp.pixFmt, v.pixFmt, `Pixel format ${v.pixFmt}, expected ${exp.pixFmt}.`);
  if (exp.colorSpace && v.colorSpace !== exp.colorSpace) {
    add("color_space", exp.colorSpace, v.colorSpace, `Color space ${v.colorSpace ?? "unset"}, expected ${exp.colorSpace}.`);
  }
  if (exp.requireAudio && !probe.audio) add("audio-stream", "present", "missing", "No audio stream in output.");
  if (exp.maxAvDriftSec !== undefined && probe.audio?.durationSec != null && v.durationSec !== null) {
    const drift = Math.abs(probe.audio.durationSec - v.durationSec);
    if (drift > exp.maxAvDriftSec) add("av-drift", `<= ${exp.maxAvDriftSec}`, drift, `Audio and video durations differ by ${drift.toFixed(3)} s.`);
  }
  return issues;
}
