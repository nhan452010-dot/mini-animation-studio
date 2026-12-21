/**
 * Frame-time helpers. All animation in this library is a pure function of
 * (frame, fps). Nothing reads a wall clock or depends on the browser frame rate.
 */
import { type EasingFn, linear } from './easing';
import { clamp01, lerp, mod } from './math/scalar';

export const secondsToFrames = (seconds: number, fps: number): number => Math.round(seconds * fps);
export const framesToSeconds = (frames: number, fps: number): number => frames / fps;
/** Time in seconds at `frame`. */
export const frameTime = (frame: number, fps: number): number => frame / fps;

export interface ProgressOptions {
  /** Easing applied to the normalized progress. Default linear. */
  easing?: EasingFn;
  /** Clamp progress to [0, 1] before easing (default true). */
  clamp?: boolean;
}

/**
 * Normalized progress of a window that starts at `start` and lasts `duration` frames.
 * Returns 0 before the window and 1 after it (unless clamp is false).
 */
export const progress = (
  frame: number,
  start: number,
  duration: number,
  { easing = linear, clamp = true }: ProgressOptions = {},
): number => {
  if (duration <= 0) return frame >= start ? 1 : 0;
  const raw = (frame - start) / duration;
  if (!clamp) return raw < 0 || raw > 1 ? raw : easing(raw);
  return easing(clamp01(raw));
};

/** Interpolates numbers between `from` and `to` over a frame window. */
export const tween = (
  frame: number,
  start: number,
  duration: number,
  from: number,
  to: number,
  easing: EasingFn = linear,
): number => lerp(from, to, progress(frame, start, duration, { easing }));

export interface Keyframe<T = number> {
  frame: number;
  value: T;
  /** Easing used for the segment that ends at this keyframe. */
  easing?: EasingFn;
}

/**
 * Evaluates a keyframe track at `frame`. Keyframes must be sorted by frame.
 * Values hold before the first and after the last keyframe.
 * Provide `mix` to interpolate non-numeric values (vectors, colors...).
 */
export function keyframes(frame: number, keys: readonly Keyframe<number>[]): number;
export function keyframes<T>(
  frame: number,
  keys: readonly Keyframe<T>[],
  mix: (a: T, b: T, t: number) => T,
): T;
export function keyframes<T>(
  frame: number,
  keys: readonly Keyframe<T>[],
  mix?: (a: T, b: T, t: number) => T,
): T {
  if (keys.length === 0) throw new Error('keyframes: at least one keyframe is required');
  const m = mix ?? ((a: T, b: T, t: number) => lerp(a as number, b as number, t) as T);
  if (frame <= keys[0].frame) return keys[0].value;
  const last = keys[keys.length - 1];
  if (frame >= last.frame) return last.value;
  // Binary search for the segment.
  let lo = 0, hi = keys.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (keys[mid].frame <= frame) lo = mid; else hi = mid;
  }
  const a = keys[lo], b = keys[hi];
  const t = (frame - a.frame) / (b.frame - a.frame);
  return m(a.value, b.value, (b.easing ?? linear)(t));
}

/** Frame within a loop of `period` frames (always in [0, period)). */
export const loopFrame = (frame: number, period: number): number => mod(frame, period);

/** Normalized loop phase in [0, 1). */
export const loopPhase = (frame: number, period: number): number => mod(frame, period) / period;

/** Ping-pong progress: 0 -> 1 -> 0 over `period` frames. */
export const pingPong = (frame: number, period: number, easing: EasingFn = linear): number => {
  const p = loopPhase(frame, period) * 2;
  return easing(p <= 1 ? p : 2 - p);
};

/** Time-remap: plays a sub-animation at `rate` speed starting at `offset` frames. */
export const remapFrame = (frame: number, offset = 0, rate = 1): number => (frame - offset) * rate;
