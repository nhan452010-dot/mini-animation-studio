/**
 * Classic animation principles as deterministic, frame-driven building blocks:
 * anticipation, follow-through, overlapping action, inertia and smoothing.
 */
import { type EasingFn, Easing } from './easing';
import { clamp01 } from './math/scalar';
import { dampedOscillation } from './oscillate';

export interface AnticipationOptions {
  /** How far to pull back before the move, as a fraction of the travel (default 0.12). */
  amount?: number;
  /** Fraction of the duration spent winding up (default 0.3). */
  windUp?: number;
  /** Overshoot past the target as a fraction of the travel (default 0). */
  overshoot?: number;
  /** Fraction of the duration spent settling the overshoot (default 0.25). */
  settle?: number;
  /** Easing of the main action (default cubic.inOut). */
  easing?: EasingFn;
}

/**
 * Anticipation curve: 0 -> -amount (wind-up) -> 1 (+ optional overshoot -> 1).
 * Input and output are normalized; f(0) = 0 and f(1) = 1.
 */
export const anticipate = (t: number, opts: AnticipationOptions = {}): number => {
  const { amount = 0.12, windUp = 0.3, overshoot = 0, settle = 0.25, easing = Easing.cubic.inOut } = opts;
  const x = clamp01(t);
  const settleSpan = overshoot > 0 ? settle : 0;
  const actionEnd = 1 - settleSpan;
  if (x < windUp) return -amount * Easing.sine.inOut(x / windUp);
  if (x < actionEnd) {
    const p = easing((x - windUp) / (actionEnd - windUp));
    return -amount + (1 + overshoot + amount) * p;
  }
  if (settleSpan === 0) return 1;
  return 1 + overshoot * (1 - Easing.sine.inOut((x - actionEnd) / settleSpan));
};

/** Easing-shaped wrapper of `anticipate`, for APIs that take an EasingFn. */
export const anticipateEasing = (opts: AnticipationOptions = {}): EasingFn => (t) => anticipate(t, opts);

export interface FollowThroughOptions {
  /** Peak offset right after the stop (in the animated property's units). */
  amplitude?: number;
  /** Oscillation frequency in Hz (default 2.5). */
  frequency?: number;
  /** Exponential decay rate per second (default 4). */
  decay?: number;
}

/**
 * Follow-through: a decaying wobble that starts when the main motion stops at
 * `stopFrame`. Returns an additive offset (0 before the stop).
 */
export const followThrough = (
  frame: number,
  fps: number,
  stopFrame: number,
  { amplitude = 1, frequency = 2.5, decay = 4 }: FollowThroughOptions = {},
): number => dampedOscillation((frame - stopFrame) / fps, { amplitude, frequency, decay });

/**
 * Overlapping action: the local frame for part `index` of a chain where each part
 * lags the previous one by `lagFrames`. Feed the result into any frame-driven animation.
 */
export const overlapFrame = (frame: number, index: number, lagFrames: number): number => frame - index * lagFrames;

/**
 * Samples a frame-driven signal for every link of a chain (tails, ribbons, cloth strips):
 * link i sees the source `i * lagFrames` frames late, scaled by an optional falloff.
 */
export const dragChain = <T>(
  frame: number,
  links: number,
  lagFrames: number,
  source: (frame: number) => T,
): T[] => Array.from({ length: links }, (_, i) => source(frame - i * lagFrames));

/**
 * Inertia: position travelled after `t` seconds by an object launched at `velocity`
 * (units/second) and slowed by exponential friction `friction` (1/second).
 * Converges to velocity / friction.
 */
export const inertia = (t: number, velocity: number, friction = 3): number => {
  if (t <= 0) return 0;
  if (friction <= 0) return velocity * t;
  return (velocity / friction) * (1 - Math.exp(-friction * t));
};

/** Velocity under the same model as `inertia`. */
export const inertiaVelocity = (t: number, velocity: number, friction = 3): number =>
  t <= 0 ? velocity : velocity * Math.exp(-friction * t);

/**
 * Deterministic smoothing ("lag") of any frame-driven numeric signal: an exponential
 * moving average evaluated directly over a fixed window of past frames, so the result
 * at a frame never depends on which frames were rendered before.
 *
 * @param timeConstant seconds; larger = smoother and laggier.
 * @param windowSeconds how far back to look (default 5 time constants, error < 1%).
 */
export const smoothFollow = (
  source: (frame: number) => number,
  frame: number,
  fps: number,
  timeConstant: number,
  windowSeconds = timeConstant * 5,
): number => {
  if (timeConstant <= 0) return source(frame);
  const n = Math.max(1, Math.ceil(windowSeconds * fps));
  const alpha = 1 - Math.exp(-1 / (timeConstant * fps));
  // Start from the oldest sample and run the filter forward to `frame`.
  let y = source(frame - n);
  for (let i = n - 1; i >= 0; i--) y += alpha * (source(frame - i) - y);
  return y;
};

/** Vector variant of smoothFollow (component-wise). */
export const smoothFollowVec = (
  source: (frame: number) => readonly number[],
  frame: number,
  fps: number,
  timeConstant: number,
  windowSeconds = timeConstant * 5,
): number[] => {
  if (timeConstant <= 0) return source(frame).slice();
  const n = Math.max(1, Math.ceil(windowSeconds * fps));
  const alpha = 1 - Math.exp(-1 / (timeConstant * fps));
  const y = source(frame - n).slice();
  for (let i = n - 1; i >= 0; i--) {
    const s = source(frame - i);
    for (let c = 0; c < y.length; c++) y[c] += alpha * (s[c] - y[c]);
  }
  return y;
};
