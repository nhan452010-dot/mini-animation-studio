/** Node-only: decodes a video once and computes per-frame statistics for the video detectors. */
import { rawFrames } from "../../render/node/frames";
import { DEFAULT_QA_THRESHOLDS, type QaThresholds } from "../config";
import { frameStats, LocalFlickerScan, type FlickerTiles, type FrameStats } from "../video-detectors";

/** Region the frame code occupies (bottom band); excluded from picture analysis when present. */
export const FRAME_CODE_BAND_TOP = 0.94;

export interface VideoAnalysis {
  stats: FrameStats[];
  flickerTiles: FlickerTiles;
  analysedWidth: number;
  analysedHeight: number;
}

/**
 * Per-frame luma statistics, differences to the previous two frames and tiles that flicker, on a
 * downscaled copy (default 240 px wide: robust to encoder noise and fast). With `excludeFrameCode`,
 * the bottom band holding the frame code is cropped away so it does not count as motion.
 */
export async function analyzeVideoFrames(
  video: string,
  options: { width?: number; excludeFrameCode?: boolean; flicker?: QaThresholds["flicker"] } = {},
): Promise<VideoAnalysis> {
  const stats: FrameStats[] = [];
  let scan: LocalFlickerScan | undefined;
  let prev: Uint8Array | undefined;
  let prev2: Uint8Array | undefined;
  let size = { width: 0, height: 0 };
  for await (const f of rawFrames(video, {
    pixFmt: "yuvj444p",
    width: options.width ?? 240,
    cropY: options.excludeFrameCode ? { top: 0, height: FRAME_CODE_BAND_TOP } : undefined,
  })) {
    const luma = f.pixels.subarray(0, f.width * f.height);
    stats.push(frameStats(luma, prev, prev2));
    scan ??= new LocalFlickerScan(f.width, f.height, options.flicker ?? DEFAULT_QA_THRESHOLDS.flicker);
    scan.push(f.pixels);
    prev2 = prev;
    prev = luma;
    size = { width: f.width, height: f.height };
  }
  return { stats, flickerTiles: scan?.result ?? { cols: 0, rows: 0, frames: [] }, analysedWidth: size.width, analysedHeight: size.height };
}
