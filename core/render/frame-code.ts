/**
 * Frame code: a strip of black/white cells that encodes the frame number into the picture itself.
 *
 * Test compositions draw it; Node tools decode it from rendered video to prove that every frame
 * is present exactly once and in order (no dropped, duplicated or reordered frames), independent
 * of container timestamps. Geometry is expressed as fractions of the frame, so the code survives
 * any output scale. Layout: [sync=1][16 data bits, MSB first][even parity][sync=0].
 */

export const FRAME_CODE_BITS = 16;
export const FRAME_CODE_CELLS = FRAME_CODE_BITS + 3;
export const FRAME_CODE_MAX = 2 ** FRAME_CODE_BITS - 1;

/** Strip position as fractions of the frame (x, y of the top-left corner, total width, height). */
export interface FrameCodeRegion {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Default region: bottom of the frame, inside a 5 % margin. */
export const DEFAULT_FRAME_CODE_REGION: FrameCodeRegion = { x: 0.05, y: 0.955, width: 0.9, height: 0.02 };

/** Cell values (true = white) for a frame number. */
export function encodeFrameCode(frame: number): boolean[] {
  if (!Number.isInteger(frame) || frame < 0 || frame > FRAME_CODE_MAX) {
    throw new Error(`Frame code supports 0..${FRAME_CODE_MAX}; got ${frame}.`);
  }
  const bits: boolean[] = [];
  for (let b = FRAME_CODE_BITS - 1; b >= 0; b--) bits.push(((frame >> b) & 1) === 1);
  const parity = bits.filter(Boolean).length % 2 === 1;
  return [true, ...bits, parity, false];
}

export interface DecodedFrameCode {
  /** Decoded frame number, or null when the strip is unreadable. */
  frame: number | null;
  /** Why decoding failed, when it did. */
  error?: "sync" | "parity" | "contrast";
  /** Smallest distance of any sampled cell from the black/white threshold (0-127). */
  margin: number;
}

/**
 * Decodes the frame code from an 8-bit grayscale image (one byte per pixel, row-major).
 * Each cell is sampled as the mean of its central 50 % box.
 */
export function decodeFrameCode(
  gray: Uint8Array,
  width: number,
  height: number,
  region: FrameCodeRegion = DEFAULT_FRAME_CODE_REGION,
): DecodedFrameCode {
  const cellW = (region.width * width) / FRAME_CODE_CELLS;
  const y0 = region.y * height;
  const h = region.height * height;
  const means: number[] = [];
  for (let c = 0; c < FRAME_CODE_CELLS; c++) {
    const x0 = region.x * width + c * cellW;
    const xa = Math.floor(x0 + cellW * 0.25);
    const xb = Math.max(xa + 1, Math.floor(x0 + cellW * 0.75));
    const ya = Math.floor(y0 + h * 0.25);
    const yb = Math.max(ya + 1, Math.floor(y0 + h * 0.75));
    let sum = 0;
    let n = 0;
    for (let y = ya; y < yb && y < height; y++) {
      for (let x = xa; x < xb && x < width; x++) {
        sum += gray[y * width + x]!;
        n++;
      }
    }
    means.push(n ? sum / n : 0);
  }
  const threshold = 127.5;
  const margin = Math.min(...means.map((m) => Math.abs(m - threshold)));
  if (margin < 40) return { frame: null, error: "contrast", margin };
  const cells = means.map((m) => m > threshold);
  if (!cells[0] || cells[FRAME_CODE_CELLS - 1]) return { frame: null, error: "sync", margin };
  const bits = cells.slice(1, 1 + FRAME_CODE_BITS);
  const parity = cells[1 + FRAME_CODE_BITS];
  if ((bits.filter(Boolean).length % 2 === 1) !== parity) return { frame: null, error: "parity", margin };
  const frame = bits.reduce((acc, bit) => (acc << 1) | (bit ? 1 : 0), 0);
  return { frame, margin };
}

export interface FrameSequenceReport {
  ok: boolean;
  decoded: number;
  unreadable: number[];
  missing: number[];
  duplicated: number[];
  outOfOrder: number[];
  first: number | null;
  last: number | null;
}

/**
 * Checks a decoded sequence against the expected frame numbers.
 * `codes[i]` is the frame number found in the i-th video frame (null = unreadable).
 */
export function checkFrameSequence(codes: (number | null)[], expected: number[]): FrameSequenceReport {
  const unreadable: number[] = [];
  const duplicated: number[] = [];
  const outOfOrder: number[] = [];
  const seen = new Set<number>();
  let prev = -1;
  codes.forEach((code, i) => {
    if (code === null) {
      unreadable.push(i);
      return;
    }
    if (seen.has(code)) duplicated.push(code);
    if (code < prev) outOfOrder.push(i);
    seen.add(code);
    prev = code;
  });
  const missing = expected.filter((f) => !seen.has(f));
  const readable = codes.filter((c): c is number => c !== null);
  return {
    ok: unreadable.length === 0 && missing.length === 0 && duplicated.length === 0 && outOfOrder.length === 0,
    decoded: readable.length,
    unreadable,
    missing,
    duplicated: [...new Set(duplicated)],
    outOfOrder,
    first: readable[0] ?? null,
    last: readable[readable.length - 1] ?? null,
  };
}
