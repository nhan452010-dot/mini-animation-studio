/**
 * Periodic and quasi-periodic signals driven by time in seconds.
 */
import { createNoise, fbm2 } from './noise';
import type { Seed } from './random';
import { mod, TAU } from './math/scalar';

export type WaveShape = 'sine' | 'triangle' | 'saw' | 'square';

export interface WaveOptions {
  /** Cycles per second (default 1). */
  frequency?: number;
  amplitude?: number;
  /** Phase offset in cycles (0..1). */
  phase?: number;
  shape?: WaveShape;
  /** Constant added to the output. */
  offset?: number;
}

/** Periodic wave in [-amplitude, amplitude] + offset. */
export const wave = (t: number, { frequency = 1, amplitude = 1, phase = 0, shape = 'sine', offset = 0 }: WaveOptions = {}): number => {
  const p = mod(t * frequency + phase, 1);
  let v: number;
  switch (shape) {
    case 'sine': v = Math.sin(p * TAU); break;
    case 'triangle': v = p < 0.25 ? 4 * p : p < 0.75 ? 2 - 4 * p : 4 * p - 4; break;
    case 'saw': v = 2 * p - 1; break;
    case 'square': v = p < 0.5 ? 1 : -1; break;
  }
  return offset + amplitude * v;
};

/** Exponentially decaying sine: A * e^(-decay * t) * sin(2*pi*f*t + phase). 0 for t < 0. */
export const dampedOscillation = (t: number, { amplitude = 1, frequency = 2, decay = 3, phase = 0 } = {}): number =>
  t < 0 ? 0 : amplitude * Math.exp(-decay * t) * Math.sin(TAU * frequency * t + phase * TAU);

/**
 * Smooth pseudo-random wiggle (like a "wiggle" expression), deterministic for a seed.
 * `frequency` is the approximate number of direction changes per second.
 */
export const wiggle = (
  t: number,
  { frequency = 1, amplitude = 1, seed = 0 as Seed, octaves = 2, channel = 0 } = {},
): number => amplitude * fbm2(createNoise(seed), t * frequency, channel * 13.37 + 0.5, { octaves });

/**
 * Pulse train: 1 during the first `duty` fraction of each period, 0 otherwise.
 * `softness` (fraction of the period) ramps the rising and falling edges linearly.
 */
export const pulse = (t: number, period: number, duty = 0.5, softness = 0): number => {
  const p = mod(t, period) / period;
  if (p >= duty) return 0;
  if (softness <= 0) return 1;
  return Math.min(1, p / softness, (duty - p) / softness);
};
