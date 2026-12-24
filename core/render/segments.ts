/** Cuts a render into pieces that can be rendered, kept and replaced on their own (node/segments.ts). */

export interface Segment {
  /** First and last frame, both included. */
  from: number;
  to: number;
}

/**
 * Three seconds at 30 fps: short enough to lose little when a render is stopped, long enough that starting
 * a browser for each segment (about a second) does not count.
 */
export const DEFAULT_SEGMENT_FRAMES = 90;

/**
 * Splits `frames` (first, last) into segments of at most `maxFrames`. A cut is always made at `boundaries`
 * (first frames of something new, such as a scene), so a change on one side leaves the other side alone.
 */
export function planSegments([first, last]: readonly [number, number], { boundaries = [], maxFrames = DEFAULT_SEGMENT_FRAMES }: { boundaries?: readonly number[]; maxFrames?: number } = {}): Segment[] {
  if (!Number.isInteger(maxFrames) || maxFrames < 1) throw new Error(`Segments need at least one frame; got ${maxFrames}.`);
  if (last < first) throw new Error(`No frames between ${first} and ${last}.`);
  const starts = [...new Set([first, ...boundaries.filter((b) => b > first && b <= last)])].sort((a, b) => a - b);
  return starts.flatMap((start, i) => {
    const end = (starts[i + 1] ?? last + 1) - 1;
    const length = end - start + 1;
    // Equal pieces instead of full ones and a short rest.
    const pieces = Math.ceil(length / maxFrames);
    return Array.from({ length: pieces }, (_, k): Segment => ({
      from: start + Math.floor((k * length) / pieces),
      to: start + Math.floor(((k + 1) * length) / pieces) - 1,
    }));
  });
}
