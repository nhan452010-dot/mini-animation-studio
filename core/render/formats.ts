/**
 * Canvas formats: the size a composition is authored at.
 *
 * Formats are platform-neutral. Platform rules (UI overlays, safe zones of a specific app) belong
 * to the video project or delivery profile, never to the engine. The studio default is 9:16 at
 * 1440x2560, 30 fps, but every value here is configurable.
 */

export interface CanvasFormat {
  id: string;
  width: number;
  height: number;
  fps: number;
  description: string;
}

export const SUPPORTED_FPS = [24, 25, 30, 48, 50, 60] as const;

export const FORMATS = {
  "vertical-9x16": { id: "vertical-9x16", width: 1440, height: 2560, fps: 30, description: "9:16 vertical, 1440x2560 (studio default)" },
  "horizontal-16x9": { id: "horizontal-16x9", width: 2560, height: 1440, fps: 30, description: "16:9 horizontal, 2560x1440" },
  "hd-16x9": { id: "hd-16x9", width: 1920, height: 1080, fps: 30, description: "16:9 Full HD, 1920x1080" },
  "square-1x1": { id: "square-1x1", width: 1440, height: 1440, fps: 30, description: "1:1 square, 1440x1440" },
  "portrait-4x5": { id: "portrait-4x5", width: 1440, height: 1800, fps: 30, description: "4:5 portrait, 1440x1800" },
} as const satisfies Record<string, CanvasFormat>;

export type FormatId = keyof typeof FORMATS;
export const DEFAULT_FORMAT: FormatId = "vertical-9x16";

const gcd = (a: number, b: number): number => (b === 0 ? a : gcd(b, a % b));

/** Parses "9:16" (or "9x16") into [9, 16]. */
export function parseAspect(aspect: string): [number, number] {
  const m = /^\s*(\d+(?:\.\d+)?)\s*[:x/]\s*(\d+(?:\.\d+)?)\s*$/.exec(aspect);
  if (!m) throw new Error(`Invalid aspect ratio "${aspect}"; use "W:H", e.g. "9:16".`);
  const w = Number(m[1]);
  const h = Number(m[2]);
  if (!(w > 0 && h > 0)) throw new Error(`Invalid aspect ratio "${aspect}".`);
  return [w, h];
}

/** Rounds to the nearest even integer (H.264 with yuv420p needs even dimensions). */
export const toEven = (n: number): number => Math.max(2, Math.round(n / 2) * 2);

/**
 * Builds a custom format from an aspect ratio and the length of the long edge.
 * Example: makeFormat("4:5", 2000) -> 1600x2000.
 */
export function makeFormat(aspect: string, longEdge: number, fps = 30): CanvasFormat {
  const [aw, ah] = parseAspect(aspect);
  const portrait = ah >= aw;
  const width = portrait ? toEven((longEdge * aw) / ah) : toEven(longEdge);
  const height = portrait ? toEven(longEdge) : toEven((longEdge * ah) / aw);
  return { id: `custom-${aw}x${ah}-${longEdge}`, width, height, fps, description: `${aspect} at ${width}x${height}` };
}

/** "1440x2560" -> "9:16". */
export function aspectLabel(width: number, height: number): string {
  const d = gcd(width, height);
  return `${width / d}:${height / d}`;
}

/** Rectangle insets in pixels of the composition canvas. */
export interface SafeArea {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

/**
 * Generic, platform-neutral safe area as a fraction of each dimension
 * (broadcast convention: action-safe ~ 5 % margins, title-safe ~ 10 % margins).
 */
export function marginSafeArea(width: number, height: number, fraction: number): SafeArea {
  const x = Math.round(width * fraction);
  const y = Math.round(height * fraction);
  return { top: y, right: x, bottom: y, left: x };
}
