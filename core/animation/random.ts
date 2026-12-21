/**
 * Seeded, deterministic randomness.
 *
 * Two styles are provided:
 *  - `createRandom(seed)`: a sequential generator (mulberry32). Use it for one-off
 *    setup (scattering objects) where the call order is fixed.
 *  - `hashRandom(seed, ...keys)`: stateless, random-access values. Use it inside
 *    per-frame code: the value for (seed, particleIndex, frame) never depends on
 *    what was evaluated before, which keeps Remotion's parallel, out-of-order
 *    frame rendering deterministic.
 */

export type Seed = number | string;

/** 32-bit FNV-1a string hash. */
export const hashString = (s: string): number => {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
};

/** Normalizes a seed (number or string) to an unsigned 32-bit integer. */
export const seedToInt = (seed: Seed): number =>
  typeof seed === 'string' ? hashString(seed) : (Math.floor(seed) ^ Math.floor(seed / 0x100000000)) >>> 0;

/** Integer avalanche mix (lowbias32 by Chris Wellons). */
export const mix32 = (x: number): number => {
  x >>>= 0;
  x ^= x >>> 16;
  x = Math.imul(x, 0x7feb352d);
  x ^= x >>> 15;
  x = Math.imul(x, 0x846ca68b);
  x ^= x >>> 16;
  return x >>> 0;
};

/** Hashes a seed and any number of integer/float keys to a uint32. */
export const hash = (seed: Seed, ...keys: number[]): number => {
  let h = mix32(seedToInt(seed) ^ 0x9e3779b9);
  for (const k of keys) {
    // Floats are quantized to 1e-6 so equal inputs always hash equally.
    const ki = Number.isInteger(k) ? k : Math.round(k * 1e6);
    h = mix32(h ^ mix32((ki | 0) + 0x632be5ab) ^ mix32(Math.floor(ki / 0x100000000)));
  }
  return h;
};

/** Stateless uniform random in [0, 1) for (seed, ...keys). */
export const hashRandom = (seed: Seed, ...keys: number[]): number => hash(seed, ...keys) / 0x100000000;

/** Stateless uniform random in [min, max). */
export const hashRange = (min: number, max: number, seed: Seed, ...keys: number[]): number =>
  min + (max - min) * hashRandom(seed, ...keys);

export interface Random {
  /** Uniform float in [0, 1). */
  next(): number;
  /** Uniform float in [min, max). */
  range(min: number, max: number): number;
  /** Uniform integer in [min, max] (inclusive). */
  int(min: number, max: number): number;
  /** true with probability p. */
  chance(p?: number): boolean;
  /** -1 or 1. */
  sign(): number;
  pick<T>(items: readonly T[]): T;
  /** Fisher-Yates shuffled copy. */
  shuffle<T>(items: readonly T[]): T[];
  /** Normal distribution (Box-Muller). */
  gaussian(mean?: number, stdDev?: number): number;
  /** Uniform point on the unit sphere. */
  onSphere(): [number, number, number];
  /** Uniform point inside the unit disc. */
  inDisc(): [number, number];
  /** Independent child generator, e.g. per object. */
  fork(key: Seed): Random;
}

/** Sequential seeded generator (mulberry32). Same seed => same sequence. */
export const createRandom = (seed: Seed = 1): Random => {
  const baseSeed = seedToInt(seed);
  let state = baseSeed;
  const next = (): number => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 0x100000000;
  };
  const rng: Random = {
    next,
    range: (min, max) => min + (max - min) * next(),
    int: (min, max) => min + Math.floor(next() * (max - min + 1)),
    chance: (p = 0.5) => next() < p,
    sign: () => (next() < 0.5 ? -1 : 1),
    pick: (items) => {
      if (items.length === 0) throw new Error('pick: empty array');
      return items[Math.floor(next() * items.length)];
    },
    shuffle: (items) => {
      const a = items.slice();
      for (let i = a.length - 1; i > 0; i--) {
        const j = Math.floor(next() * (i + 1));
        [a[i], a[j]] = [a[j], a[i]];
      }
      return a;
    },
    gaussian: (mean = 0, stdDev = 1) => {
      const u = 1 - next();
      const v = next();
      return mean + stdDev * Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
    },
    onSphere: () => {
      const z = 2 * next() - 1;
      const a = 2 * Math.PI * next();
      const r = Math.sqrt(1 - z * z);
      return [r * Math.cos(a), r * Math.sin(a), z];
    },
    inDisc: () => {
      const r = Math.sqrt(next());
      const a = 2 * Math.PI * next();
      return [r * Math.cos(a), r * Math.sin(a)];
    },
    fork: (key) => createRandom(hash(baseSeed, seedToInt(key))),
  };
  return rng;
};
