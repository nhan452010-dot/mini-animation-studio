/** Node-only: decodes a video once and computes per-frame statistics for the video detectors. */
import { rawFrames } from "../../render/node/frames";
import { frameStats, type FrameStats } from "../video-detectors";

/** Region the frame code occupies (bottom band); excluded from picture analysis when present. */
export const FRAME_CODE_BAND_TOP = 0.94;

export interface VideoAnalysis {
  stats: FrameStats[];
  analysedWidth: number;
  analysedHeight: number;
}

/**
 * Per-frame luma statistics and differences to the previous two frames, on a downscaled grayscale
 * copy (default 240 px wide: robust to encoder noise and fast). With `excludeFrameCode`, the bottom
 * band holding the frame code is cropped away so it does not count as motion.
 */
export async function analyzeVideoFrames(video: string, options: { width?: number; excludeFrameCode?: boolean } = {}): Promise<VideoAnalysis> {
  const stats: FrameStats[] = [];
  let prev: Uint8Array | undefined;
  let prev2: Uint8Array | undefined;
  let size = { width: 0, height: 0 };
  for await (const f of rawFrames(video, {
    pixFmt: "gray",
    width: options.width ?? 240,
    cropY: options.excludeFrameCode ? { top: 0, height: FRAME_CODE_BAND_TOP } : undefined,
  })) {
    stats.push(frameStats(f.pixels, prev, prev2));
    prev2 = prev;
    prev = f.pixels;
    size = { width: f.width, height: f.height };
  }
  return { stats, analysedWidth: size.width, analysedHeight: size.height };
}
