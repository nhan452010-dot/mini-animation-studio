/**
 * Stagger helpers: compute per-item start delays for lists and grids.
 */
import { type EasingFn, linear } from './easing';
import { progress } from './time';
import { hashRandom, type Seed } from './random';

export type StaggerFrom = 'start' | 'end' | 'center' | 'edges' | 'random' | number;

export interface StaggerOptions {
  /** Frames between consecutive items (default 3). */
  each?: number;
  /** Where the wave starts (default 'start'). A number is an item index. */
  from?: StaggerFrom;
  /** Distributes delays non-linearly across the range. */
  easing?: EasingFn;
  /** For 2D layouts: [columns, rows]. Delay follows Euclidean distance from the origin cell. */
  grid?: readonly [number, number];
  /** Seed for from: 'random'. */
  seed?: Seed;
}

/** Delay in frames for item `index` out of `count`. */
export const staggerDelay = (index: number, count: number, opts: StaggerOptions = {}): number => {
  const { each = 3, from = 'start', easing = linear, grid, seed = 0 } = opts;
  if (count <= 1) return 0;
  if (from === 'random') {
    return easing(hashRandom(seed, index)) * each * (count - 1);
  }

  let distance: number;
  let maxDistance: number;
  if (grid) {
    const [cols, rows] = grid;
    const x = index % cols, y = Math.floor(index / cols);
    let ox: number, oy: number;
    if (typeof from === 'number') { ox = from % cols; oy = Math.floor(from / cols); }
    else if (from === 'end') { ox = cols - 1; oy = rows - 1; }
    else if (from === 'center' || from === 'edges') { ox = (cols - 1) / 2; oy = (rows - 1) / 2; }
    else { ox = 0; oy = 0; }
    const corners: [number, number][] = [[0, 0], [cols - 1, 0], [0, rows - 1], [cols - 1, rows - 1]];
    maxDistance = Math.max(...corners.map(([cx, cy]) => Math.hypot(cx - ox, cy - oy)));
    distance = Math.hypot(x - ox, y - oy);
    if (from === 'edges') distance = maxDistance - distance;
  } else {
    const last = count - 1;
    const origin =
      typeof from === 'number' ? from : from === 'end' ? last : from === 'center' || from === 'edges' ? last / 2 : 0;
    maxDistance = Math.max(origin, last - origin);
    distance = Math.abs(index - origin);
    if (from === 'edges') distance = maxDistance - distance;
  }
  if (maxDistance === 0) return 0;
  // Total spread equals each * maxDistance (in index units), shaped by easing.
  return easing(distance / maxDistance) * each * maxDistance;
};

/** Per-item progress for a staggered animation of `duration` frames starting at `start`. */
export const staggeredProgress = (
  frame: number,
  index: number,
  count: number,
  start: number,
  duration: number,
  opts: StaggerOptions & { itemEasing?: EasingFn } = {},
): number => progress(frame, start + staggerDelay(index, count, opts), duration, { easing: opts.itemEasing });

/** Total frames from the first item's start to the last item's end. */
export const staggerTotalDuration = (count: number, duration: number, opts: StaggerOptions = {}): number => {
  let max = 0;
  for (let i = 0; i < count; i++) max = Math.max(max, staggerDelay(i, count, opts));
  return max + duration;
};
