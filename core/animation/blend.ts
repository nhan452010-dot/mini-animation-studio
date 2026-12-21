/**
 * Animation blending: cross-fades and weighted mixes of animated values.
 */
import { type EasingFn, Easing } from './easing';
import { progress } from './time';

/** Weighted average of numbers. Weights are normalized; all-zero weights return the first value. */
export const blendNumbers = (values: readonly number[], weights: readonly number[]): number => {
  let sum = 0, wsum = 0;
  for (let i = 0; i < values.length; i++) {
    const w = weights[i] ?? 0;
    sum += values[i] * w;
    wsum += w;
  }
  return wsum === 0 ? values[0] ?? 0 : sum / wsum;
};

/** Component-wise weighted average of equal-length vectors. */
export const blendVectors = (values: readonly (readonly number[])[], weights: readonly number[]): number[] => {
  if (values.length === 0) return [];
  const dim = values[0].length;
  const out = new Array<number>(dim).fill(0);
  let wsum = 0;
  for (let i = 0; i < values.length; i++) {
    const w = weights[i] ?? 0;
    wsum += w;
    for (let c = 0; c < dim; c++) out[c] += values[i][c] * w;
  }
  if (wsum === 0) return values[0].slice();
  return out.map((v) => v / wsum);
};

/**
 * Cross-fade weight between animation A (weight 1 - w) and B (weight w) over a frame window.
 */
export const crossfadeWeight = (frame: number, start: number, duration: number, easing: EasingFn = Easing.sine.inOut): number =>
  progress(frame, start, duration, { easing });

/**
 * Cross-fades two frame-driven animations. Both are evaluated at the same frame,
 * so their own motion continues during the blend.
 */
export const crossfade = <T>(
  frame: number,
  a: (frame: number) => T,
  b: (frame: number) => T,
  start: number,
  duration: number,
  mix: (a: T, b: T, t: number) => T,
  easing: EasingFn = Easing.sine.inOut,
): T => {
  const w = crossfadeWeight(frame, start, duration, easing);
  if (w <= 0) return a(frame);
  if (w >= 1) return b(frame);
  return mix(a(frame), b(frame), w);
};

/** Additive layering: base + sum(layer * weight). */
export const additive = (base: number, layers: readonly number[], weights: readonly number[] = []): number =>
  layers.reduce((acc, v, i) => acc + v * (weights[i] ?? 1), base);
