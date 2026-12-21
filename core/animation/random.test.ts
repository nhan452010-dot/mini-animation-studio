import { describe, expect, it } from 'vitest';
import { createRandom, hash, hashRandom, hashRange, seedToInt } from './random';

describe('random', () => {
  it('same seed gives the same sequence; different seeds differ', () => {
    const a = createRandom(42), b = createRandom(42), c = createRandom(43);
    const sa = Array.from({ length: 20 }, () => a.next());
    const sb = Array.from({ length: 20 }, () => b.next());
    const sc = Array.from({ length: 20 }, () => c.next());
    expect(sa).toEqual(sb);
    expect(sa).not.toEqual(sc);
    expect(createRandom('hello').next()).toBe(createRandom('hello').next());
  });
  it('values are uniform-ish in [0,1)', () => {
    const r = createRandom(7);
    let sum = 0, min = 1, max = 0;
    const N = 20000;
    for (let i = 0; i < N; i++) { const v = r.next(); sum += v; min = Math.min(min, v); max = Math.max(max, v); }
    expect(sum / N).toBeCloseTo(0.5, 1);
    expect(min).toBeGreaterThanOrEqual(0);
    expect(max).toBeLessThan(1);
  });
  it('helpers respect their ranges', () => {
    const r = createRandom(1);
    for (let i = 0; i < 1000; i++) {
      const n = r.int(3, 5);
      expect(n >= 3 && n <= 5 && Number.isInteger(n)).toBe(true);
      const f = r.range(-2, 2);
      expect(f >= -2 && f < 2).toBe(true);
      const p = r.onSphere();
      expect(Math.hypot(...p)).toBeCloseTo(1, 9);
      expect(Math.hypot(...r.inDisc())).toBeLessThanOrEqual(1);
    }
    expect(r.shuffle([1, 2, 3, 4]).sort()).toEqual([1, 2, 3, 4]);
    expect(() => r.pick([])).toThrow();
    let g = 0;
    for (let i = 0; i < 5000; i++) g += r.gaussian(10, 2);
    expect(g / 5000).toBeCloseTo(10, 0);
  });
  it('fork is independent of how far the parent advanced', () => {
    const a = createRandom(5);
    const b = createRandom(5);
    b.next(); b.next();
    expect(a.fork('x').next()).toBe(b.fork('x').next());
  });
  it('hashRandom is stateless and order independent', () => {
    const forward = Array.from({ length: 50 }, (_, i) => hashRandom(9, i, 3));
    const backward = Array.from({ length: 50 }, (_, i) => hashRandom(9, 49 - i, 3)).reverse();
    expect(forward).toEqual(backward);
    expect(hashRandom(9, 1, 2)).not.toBe(hashRandom(9, 2, 1));
    expect(hash('a', 1)).toBe(hash('a', 1));
    expect(hashRange(5, 6, 1, 2)).toBeGreaterThanOrEqual(5);
    expect(seedToInt(1.5)).toBe(seedToInt(1.5));
    let s = 0;
    for (let i = 0; i < 10000; i++) s += hashRandom('dist', i);
    expect(s / 10000).toBeCloseTo(0.5, 1);
  });
});
